import tkinter as tk
import requests
import matplotlib
matplotlib.use("TkAgg")

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# =========================
# PROMETHEUS CONFIG
# =========================
PROM_URL = "http://192.168.100.196:9090/api/v1/query"

SERVERS = {
    "Server 1": "192.168.100.196:9100",
    "Server 2": "192.168.100.226:9100",
}

COLORS = {
    "cpu": "#2de1c2",
    "ram": "#f5b82e",
    "disk": "#ff5c5c",
    "net": "#4da3ff",
}

# =========================
# QUERY HELPER
# =========================
def query(q):
    try:
        r = requests.get(PROM_URL, params={"query": q}, timeout=3)
        res = r.json()["data"]["result"]
        if not res:
            return 0.0
        return float(res[0]["value"][1])
    except:
        return 0.0

def metrics(instance):
    cpu = query(
        f'100 - (avg(rate(node_cpu_seconds_total{{mode="idle",instance="{instance}"}}[1m])) * 100)'
    )

    ram = query(
        f'100 * (node_memory_MemTotal_bytes{{instance="{instance}"}} '
        f'- node_memory_MemFree_bytes{{instance="{instance}"}} '
        f'- node_memory_Buffers_bytes{{instance="{instance}"}} '
        f'- node_memory_Cached_bytes{{instance="{instance}"}}) '
        f'/ node_memory_MemTotal_bytes{{instance="{instance}"}}'
    )

    disk = query(
        f'100 * ('
        f'node_filesystem_size_bytes{{instance="{instance}",mountpoint="/",fstype!~"tmpfs|overlay"}} '
        f'- node_filesystem_avail_bytes{{instance="{instance}",mountpoint="/",fstype!~"tmpfs|overlay"}}'
        f') / node_filesystem_size_bytes{{instance="{instance}",mountpoint="/",fstype!~"tmpfs|overlay"}}'
    )

    net = (
        query(
            f'rate(node_network_receive_bytes_total{{instance="{instance}",device!~"lo"}}[1m])'
        ) +
        query(
            f'rate(node_network_transmit_bytes_total{{instance="{instance}",device!~"lo"}}[1m])'
        )
    ) / 1024

    return cpu, ram, disk, net

# =========================
# DASHBOARD
# =========================
class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Server Monitoring Dashboard")
        self.geometry("1500x900")
        self.configure(bg="#0f0f0f")

        tk.Label(
            self,
            text="SERVER MONITORING DASHBOARD",
            font=("Segoe UI", 18, "bold"),
            fg="white",
            bg="#0f0f0f"
        ).pack(pady=12)

        # INFO CARDS
        self.cards = {}
        card_frame = tk.Frame(self, bg="#0f0f0f")
        card_frame.pack(fill=tk.X, pady=10)

        for name in SERVERS:
            frame = tk.LabelFrame(
                card_frame,
                text=name,
                font=("Segoe UI", 12, "bold"),
                fg="#4da3ff",
                bg="#1b1b1b",
                padx=18,
                pady=12
            )
            frame.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=30)

            labels = []
            for _ in range(4):
                lbl = tk.Label(
                    frame,
                    bg="#1b1b1b",
                    fg="white",
                    font=("Segoe UI", 11)
                )
                lbl.pack(anchor="w", pady=2)
                labels.append(lbl)

            self.cards[name] = labels

        # FIGURE
        self.fig = Figure(figsize=(13.5, 6.5), dpi=90)
        self.fig.patch.set_facecolor("#0f0f0f")
        self.fig.subplots_adjust(hspace=0.45, wspace=0.30)

        self.axes = {
            "cpu1": self.fig.add_subplot(241),
            "ram1": self.fig.add_subplot(242),
            "disk1": self.fig.add_subplot(243),
            "net1": self.fig.add_subplot(244),
            "cpu2": self.fig.add_subplot(245),
            "ram2": self.fig.add_subplot(246),
            "disk2": self.fig.add_subplot(247),
            "net2": self.fig.add_subplot(248),
        }

        self.canvas = FigureCanvasTkAgg(self.fig, self)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=15, pady=15)

        # HISTORY (DISK DITAMBAHKAN)
        self.history = {
            name: {"cpu": [], "ram": [], "disk": [], "net": []}
            for name in SERVERS
        }

        self.update_data()

    def update_data(self):
        for ax in self.axes.values():
            ax.clear()
            ax.set_facecolor("#111111")
            ax.tick_params(colors="white")
            ax.grid(color="#333333", linestyle="--", linewidth=0.5)

        for i, (name, instance) in enumerate(SERVERS.items()):
            cpu, ram, disk, net = metrics(instance)

            # UPDATE CARD
            lbl = self.cards[name]
            lbl[0].config(text=f"CPU Usage   : {cpu:.1f} %")
            lbl[1].config(text=f"RAM Usage   : {ram:.1f} %")
            lbl[2].config(text=f"Disk Usage  : {disk:.1f} %")
            lbl[3].config(text=f"Net Traffic : {net:.1f} KB/s")

            # SAVE HISTORY
            self.history[name]["cpu"].append(cpu)
            self.history[name]["ram"].append(ram)
            self.history[name]["disk"].append(disk)
            self.history[name]["net"].append(net)

            for k in self.history[name]:
                self.history[name][k] = self.history[name][k][-25:]

            s = "1" if i == 0 else "2"
            x = list(range(len(self.history[name]["cpu"])))

            # CPU (LINE + AREA)
            ax = self.axes[f"cpu{s}"]
            y = self.history[name]["cpu"]
            ax.plot(x, y, color=COLORS["cpu"], linewidth=2)
            ax.fill_between(x, y, color=COLORS["cpu"], alpha=0.25)
            ax.set_ylim(0, 100)
            ax.set_title(f"CPU - {name} ({cpu:.1f}%)", color="white")

            # RAM (LINE + AREA)
            ax = self.axes[f"ram{s}"]
            y = self.history[name]["ram"]
            ax.plot(x, y, color=COLORS["ram"], linewidth=2)
            ax.fill_between(x, y, color=COLORS["ram"], alpha=0.25)
            ax.set_ylim(0, 100)
            ax.set_title(f"RAM - {name} ({ram:.1f}%)", color="white")

            # DISK (LINE + AREA — DISAMAKAN)
            ax = self.axes[f"disk{s}"]
            y = self.history[name]["disk"]
            ax.plot(x, y, color=COLORS["disk"], linewidth=2)
            ax.fill_between(x, y, color=COLORS["disk"], alpha=0.25)
            ax.set_ylim(0, 100)
            ax.set_title(f"Disk - {name} ({disk:.1f}%)", color="white")

            # NETWORK (HISTOGRAM)
            ax = self.axes[f"net{s}"]
            ax.hist(
                self.history[name]["net"],
                bins=5,
                color=COLORS["net"],
                alpha=0.85,
                edgecolor="white"
            )
            ax.set_title(
                f"Network Traffic - {name} ({net:.1f} KB/s)",
                color="white"
            )

        self.canvas.draw_idle()
        self.after(3000, self.update_data)

# =========================
# RUN
# =========================
if __name__ == "__main__":
    Dashboard().mainloop()
