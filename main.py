import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import time
import random
import json
import math
from datetime import datetime


# Simulador IoT con Tkinter


DEFAULT_TELEMETRY_INTERVAL = 3.0  # segundos

VLAN_COLORS = {
    10: "#4CAF50",  # Administración
    20: "#2196F3",  # Logística
    30: "#FF9800",  # IoT
    40: "#9C27B0",  # Invitados
}

class IoTDevice:
    def __init__(self, device_id, name, vlan=30, interval=DEFAULT_TELEMETRY_INTERVAL):
        self.device_id = device_id
        self.name = name
        self.vlan = vlan
        self.interval = interval
        self.running = False
        self.last_sent = None

    def generate_telemetry(self):
        # Simula datos sensoriales simples
        temp = round(random.uniform(2.0, 10.0), 2)  # ejemplo cámaras frías
        hum = round(random.uniform(60.0, 95.0), 1)
        battery = round(random.uniform(20.0, 100.0), 1)
        ts = datetime.utcnow().isoformat() + "Z"
        payload = {
            "device_id": self.device_id,
            "name": self.name,
            "vlan": self.vlan,
            "timestamp": ts,
            "temperature_C": temp,
            "humidity_pct": hum,
            "battery_pct": battery
        }
        return payload

class NetworkSimulator:
    def __init__(self, log_callback):
        self.devices = {}
        self.next_id = 1
        self.running = False
        self.lock = threading.Lock()
        self.log = []
        self.log_callback = log_callback
        # parámetros de red
        self.mean_latency_ms = 50.0
        self.jitter_ms = 20.0
        self.packet_loss_pct = 2.0
        self.vlan_isolation = True  # si True, VLANs no comunican entre sí

    def add_device(self, name, vlan=30, interval=DEFAULT_TELEMETRY_INTERVAL):
        with self.lock:
            device_id = self.next_id
            self.next_id += 1
            dev = IoTDevice(device_id, name, vlan, interval)
            self.devices[device_id] = dev
            self._log(f"Device added: id={device_id}, name={name}, vlan={vlan}, interval={interval}s")
            return dev

    def remove_device(self, device_id):
        with self.lock:
            if device_id in self.devices:
                name = self.devices[device_id].name
                del self.devices[device_id]
                self._log(f"Device removed: id={device_id}, name={name}")

    def start(self):
        if self.running:
            return
        self.running = True
        self._log("Network simulation started")
        # comenzar hilos para cada dispositivo
        for dev in list(self.devices.values()):
            self._start_device_thread(dev)

    def stop(self):
        self.running = False
        with self.lock:
            for dev in self.devices.values():
                dev.running = False
        self._log("Network simulation stopped")

    def _start_device_thread(self, device):
        if device.running:
            return
        device.running = True
        t = threading.Thread(target=self._device_loop, args=(device,), daemon=True)
        t.start()

    def _device_loop(self, device: IoTDevice):
        while self.running and device.running:
            payload = device.generate_telemetry()
            device.last_sent = datetime.utcnow()
            self.send_packet(payload)
            time.sleep(device.interval)

    def send_packet(self, payload):
        # decidir si el paquete se pierde
        loss_roll = random.uniform(0, 100)
        if loss_roll < self.packet_loss_pct:
            # paquete perdido
            self._log_packet(payload, status="DROPPED")
            return
        # simular latencia
        latency = max(0.0, random.gauss(self.mean_latency_ms, self.jitter_ms))
        threading.Timer(latency / 1000.0, self._deliver_packet, args=(payload, latency)).start()
        self._log_packet(payload, status="SENT", latency_ms=latency)

    def _deliver_packet(self, payload, latency):
        if self.vlan_isolation:
            delivered_to = "collector"
        else:
            delivered_to = "collector"
        self._log_packet(payload, status="DELIVERED", latency_ms=latency, delivered_to=delivered_to)

    def _log(self, message):
        entry = {"ts": datetime.utcnow().isoformat() + "Z", "msg": message}
        self.log.append(entry)
        if self.log_callback:
            self.log_callback(entry)

    def _log_packet(self, payload, status="SENT", latency_ms=None, delivered_to=None):
        entry = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "type": "packet",
            "device_id": payload.get("device_id"),
            "name": payload.get("name"),
            "vlan": payload.get("vlan"),
            "status": status,
            "latency_ms": None if latency_ms is None else round(latency_ms, 2),
            "delivered_to": delivered_to,
            "payload": payload if status != "DROPPED" else None
        }
        self.log.append(entry)
        if self.log_callback:
            self.log_callback(entry)

    def export_log(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.log, f, ensure_ascii=False, indent=2)
        self._log(f"Log exported to {path}")

#Interfaz gráfica con Tkinter
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Simulador IoT - Frutilogística (Simulación de red)")
        self.geometry("1000x650")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.sim = NetworkSimulator(log_callback=self.on_new_log_entry)

        self._build_ui()
        self._populate_default_devices()
        self.after(500, self._ui_refresh_loop)

    def _build_ui(self):
        left = ttk.Frame(self)
        left.pack(side="left", fill="y", padx=8, pady=8)

        lbl = ttk.Label(left, text="Controles de simulación", font=("Segoe UI", 11, "bold"))
        lbl.pack(anchor="w", pady=(0,6))

        btn_start = ttk.Button(left, text="Iniciar simulación", command=self._start_sim)
        btn_stop = ttk.Button(left, text="Detener simulación", command=self._stop_sim)
        btn_start.pack(fill="x")
        btn_stop.pack(fill="x", pady=(4,8))

        params_frame = ttk.LabelFrame(left, text="Parámetros de red")
        params_frame.pack(fill="x", pady=6)

        ttk.Label(params_frame, text="Latencia media (ms)").pack(anchor="w")
        self.latency_var = tk.DoubleVar(value=self.sim.mean_latency_ms)
        latency_s = ttk.Scale(params_frame, from_=0, to=1000, variable=self.latency_var, command=self._on_latency_change)
        latency_s.pack(fill="x")
        self.latency_label = ttk.Label(params_frame, text=f"{self.sim.mean_latency_ms} ms")
        self.latency_label.pack(anchor="e")

        ttk.Label(params_frame, text="Jitter (ms)").pack(anchor="w")
        self.jitter_var = tk.DoubleVar(value=self.sim.jitter_ms)
        jitter_s = ttk.Scale(params_frame, from_=0, to=300, variable=self.jitter_var, command=self._on_jitter_change)
        jitter_s.pack(fill="x")
        self.jitter_label = ttk.Label(params_frame, text=f"{self.sim.jitter_ms} ms")
        self.jitter_label.pack(anchor="e")

        ttk.Label(params_frame, text="Pérdida de paquetes (%)").pack(anchor="w")
        self.loss_var = tk.DoubleVar(value=self.sim.packet_loss_pct)
        loss_s = ttk.Scale(params_frame, from_=0, to=100, variable=self.loss_var, command=self._on_loss_change)
        loss_s.pack(fill="x")
        self.loss_label = ttk.Label(params_frame, text=f"{self.sim.packet_loss_pct} %")
        self.loss_label.pack(anchor="e")

        self.vlan_iso_var = tk.BooleanVar(value=self.sim.vlan_isolation)
        vlan_chk = ttk.Checkbutton(params_frame, text="Aislamiento VLAN (IoT separado)", variable=self.vlan_iso_var, command=self._on_vlan_iso_change)
        vlan_chk.pack(anchor="w", pady=(6,0))

        dev_frame = ttk.LabelFrame(left, text="Dispositivos IoT")
        dev_frame.pack(fill="both", expand=True, pady=6)

        add_row = ttk.Frame(dev_frame)
        add_row.pack(fill="x", pady=4)
        ttk.Label(add_row, text="Nombre:").pack(side="left")
        self.new_name = tk.StringVar(value="sensor_")
        ttk.Entry(add_row, textvariable=self.new_name, width=14).pack(side="left", padx=4)
        ttk.Label(add_row, text="VLAN:").pack(side="left")
        self.new_vlan = tk.IntVar(value=30)
        ttk.Combobox(add_row, values=[10,20,30,40], textvariable=self.new_vlan, width=4, state="readonly").pack(side="left", padx=4)
        ttk.Button(add_row, text="Agregar", command=self._add_device_from_ui).pack(side="left", padx=4)

        self.device_listbox = tk.Listbox(dev_frame, height=10)
        self.device_listbox.pack(fill="both", expand=True)
        dev_controls = ttk.Frame(dev_frame)
        dev_controls.pack(fill="x")
        ttk.Button(dev_controls, text="Eliminar seleccionado", command=self._remove_selected_device).pack(side="left", padx=4, pady=4)
        ttk.Button(dev_controls, text="Forzar envío (selected)", command=self._force_send_selected).pack(side="left", padx=4, pady=4)

        ttk.Button(left, text="Exportar log", command=self._export_log).pack(fill="x", pady=(12,0))

        right = ttk.Frame(self)
        right.pack(side="right", fill="both", expand=True, padx=8, pady=8)

        map_frame = ttk.LabelFrame(right, text="Mapa de red (visualización)")
        map_frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(map_frame, bg="#ffffff")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._redraw_canvas)

        log_frame = ttk.LabelFrame(right, text="Registro (log)")
        log_frame.pack(fill="both", expand=True, pady=(6,0))
        self.log_text = tk.Text(log_frame, height=10, state="disabled")
        self.log_text.pack(fill="both", expand=True)

    def _populate_default_devices(self):
        self.sim.add_device("camara_frio_1", vlan=30, interval=3.0)
        self.sim.add_device("camara_frio_2", vlan=30, interval=4.0)
        self.sim.add_device("etiquetadora_1", vlan=20, interval=5.0)
        self.sim.add_device("inventario_terminal_1", vlan=20, interval=6.0)
        self._refresh_device_list()

#callbacks de interfaz
    def _start_sim(self):
        self.sim.start()
        with self.sim.lock:
            for d in self.sim.devices.values():
                self.sim._start_device_thread(d)

    def _stop_sim(self):
        self.sim.stop()
        self._refresh_device_list()

    def _on_latency_change(self, val):
        v = round(float(val), 1)
        self.sim.mean_latency_ms = v
        self.latency_label.config(text=f"{v} ms")

    def _on_jitter_change(self, val):
        v = round(float(val), 1)
        self.sim.jitter_ms = v
        self.jitter_label.config(text=f"{v} ms")

    def _on_loss_change(self, val):
        v = round(float(val), 2)
        self.sim.packet_loss_pct = v
        self.loss_label.config(text=f"{v} %")

    def _on_vlan_iso_change(self):
        v = self.vlan_iso_var.get()
        self.sim.vlan_isolation = v

    def _add_device_from_ui(self):
        name = self.new_name.get().strip()
        if not name:
            messagebox.showwarning("Nombre requerido", "Proporcione un nombre para el dispositivo.")
            return
        vlan = int(self.new_vlan.get())
        name_with_id = f"{name}{self.sim.next_id}"
        dev = self.sim.add_device(name_with_id, vlan=vlan, interval=DEFAULT_TELEMETRY_INTERVAL)
        if self.sim.running:
            self.sim._start_device_thread(dev)
        self._refresh_device_list()

    def _remove_selected_device(self):
        sel = self.device_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        device_id = int(self.device_listbox.get(idx).split(":")[0])
        self.sim.remove_device(device_id)
        self._refresh_device_list()

    def _force_send_selected(self):
        sel = self.device_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        device_id = int(self.device_listbox.get(idx).split(":")[0])
        with self.sim.lock:
            dev = self.sim.devices.get(device_id)
            if dev:
                payload = dev.generate_telemetry()
                self.sim.send_packet(payload)

    def _export_log(self):
        path = filedialog.asksaveasfilename(title="Guardar log como JSON", defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            self.sim.export_log(path)
            messagebox.showinfo("Exportado", f"Log exportado a:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

#refrescar UI
    def _refresh_device_list(self):
        self.device_listbox.delete(0, tk.END)
        with self.sim.lock:
            for dev_id, dev in sorted(self.sim.devices.items()):
                status = "▶" if dev.running else "■"
                last = dev.last_sent.isoformat() if dev.last_sent else "-"
                self.device_listbox.insert(tk.END, f"{dev_id}: {dev.name} [{dev.vlan}] int={dev.interval}s last={last}")

    def _ui_refresh_loop(self):
        self._refresh_device_list()
        self._redraw_canvas()
        self.after(500, self._ui_refresh_loop)

    def _redraw_canvas(self, event=None):
        self.canvas.delete("all")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        margin = 20
        cols = 2
        vlan_list = sorted(set([10,20,30,40]))
        box_w = (w - margin*2) // cols
        box_h = max(120, (h - margin*2) // math.ceil(len(vlan_list)/cols))
        positions = {}
        for idx, vlan in enumerate(vlan_list):
            col = idx % cols
            row = idx // cols
            x = margin + col * box_w
            y = margin + row * box_h
            self.canvas.create_rectangle(x+6, y+6, x + box_w - 6, y + box_h - 6, outline="#333", width=1)
            self.canvas.create_text(x + 10, y + 10, anchor="nw", text=f"VLAN {vlan}", font=("Segoe UI", 10, "bold"))
            positions[vlan] = (x + box_w//2, y + box_h//2)
            with self.sim.lock:
                vlan_devices = [d for d in self.sim.devices.values() if d.vlan == vlan]
            n = len(vlan_devices)
            for i, dev in enumerate(vlan_devices):
                angle = (i / max(1,n)) * 2*math.pi
                radius = min(box_w, box_h) // 4
                cx = positions[vlan][0] + (radius * math.cos(angle)) * 0.8
                cy = positions[vlan][1] + (radius * math.sin(angle)) * 0.6
                color = VLAN_COLORS.get(vlan, "#777777")
                recent = False
                if dev.last_sent:
                    delta = (datetime.utcnow() - dev.last_sent).total_seconds()
                    recent = delta < max(1.5 * dev.interval, 5.0)
                fill = color if recent else self._darker(color, 0.6)
                r = 12
                oval = self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r, fill=fill, outline="#222")
                self.canvas.create_text(cx + r + 6, cy, anchor="w", text=f"{dev.name}", font=("Segoe UI", 8))

    def _darker(self, hex_color, factor=0.7):
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        r = int(r * factor)
        g = int(g * factor)
        b = int(b * factor)
        return f"#{r:02x}{g:02x}{b:02x}"

#Manejo de log
    def on_new_log_entry(self, entry):
        self.after(0, self._append_log_text, entry)

    def _append_log_text(self, entry):
        self.log_text.configure(state="normal")
        if entry.get("type") == "packet":
            line = f"[{entry['ts']}] PKT dev={entry['device_id']} name={entry['name']} vlan={entry['vlan']} status={entry['status']}"
            if entry.get("latency_ms") is not None:
                line += f" latency={entry['latency_ms']}ms"
            if entry.get("delivered_to"):
                line += f" -> {entry['delivered_to']}"
            line += "\n"
        else:
            line = f"[{entry['ts']}] {entry['msg']}\n"
        self.log_text.insert("end", line)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _on_close(self):
        if messagebox.askokcancel("Salir", "Cerrar simulador?"):
            try:
                self.sim.stop()
            except:
                pass
            self.destroy()

if __name__ == "__main__":
    app = App()
    app.mainloop()
