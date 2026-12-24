"""My Device Finder. Run: python finder.py  then open http://localhost:8000
For Bluetooth, first run: pip install bleak
"""
import asyncio
import html
import platform
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# EDIT THIS: your own devices. "ip" is the Wi-Fi address, "bt" is part of the Bluetooth name.
MY_DEVICES = [
    {"name": "My phone", "ip": "192.168.1.20", "bt": "My Phone"},
    {"name": "My laptop", "ip": "192.168.1.30", "bt": ""},
]


def on_wifi(ip):
    if not ip:
        return "not set"
    windows = platform.system() == "Windows"
    try:
        r = subprocess.run(["ping", "-n" if windows else "-c", "1", ip],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return "no reply"
    ok = r.returncode == 0 and (not windows or "TTL=" in r.stdout)
    return "online" if ok else "no reply"


def bluetooth_scan():
    """Return {name: signal strength}, or None if Bluetooth can't be used."""
    try:
        from bleak import BleakScanner

        async def scan():
            found = await BleakScanner.discover(timeout=5, return_adv=True)
            return {(adv.local_name or dev.name or ""): adv.rssi for dev, adv in found.values()}

        return asyncio.run(scan())
    except Exception:
        return None


def on_bluetooth(wanted, seen):
    if not wanted:
        return "not set"
    if seen is None:
        return "unavailable"
    for name, rssi in seen.items():
        if wanted.lower() in name.lower():
            distance = "close" if rssi > -60 else "in range"
            return f"{distance} ({rssi} dBm)"
    return "not seen"


class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        seen = bluetooth_scan()
        rows = ""
        for d in MY_DEVICES:
            cells = [d["name"], on_wifi(d["ip"]), on_bluetooth(d["bt"], seen)]
            rows += "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in cells) + "</tr>"
        body = ('<!doctype html><meta charset="utf-8">'
                '<meta http-equiv="refresh" content="15"><title>My Device Finder</title>'
                '<style>body{font-family:system-ui;padding:16px}td,th{padding:8px 16px;text-align:left}</style>'
                '<h1>My Device Finder</h1><table><tr><th>Device</th><th>Wi-Fi</th><th>Bluetooth</th></tr>'
                f'{rows}</table>').encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("Open http://localhost:8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), Page).serve_forever()
