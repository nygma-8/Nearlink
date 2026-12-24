# Nearlink

A consent-based web application to monitor your connected phones, laptops and tablets
in real time, with permission-based nearby Bluetooth gadget discovery.

**Status:** design v3 complete · implementation pending (4 open decisions — see
[`design/DESIGN.md`](design/DESIGN.md) §8). This repo currently holds the design
artifacts, the design doc and the BLE bridge seed.

## Access

| Where | What |
|---|---|
| **Live page** | https://nygma-8.github.io/Nearlink/ (GitHub Pages) |
| Interactive mockup (v4, latest) | [`design/nearlink-mockup-v4.html`](design/nearlink-mockup-v4.html) |
| v3 — nRF-style Bluetooth tab | [`design/nearlink-mockup-v3.html`](design/nearlink-mockup-v3.html) |
| v2 — Find Hub structure | [`design/nearlink-mockup-v2.html`](design/nearlink-mockup-v2.html) |
| v1 — original dashboard | [`design/nearlink-mockup.html`](design/nearlink-mockup.html) |
| Design doc (architecture, SQL, protocol, milestones) | [`design/DESIGN.md`](design/DESIGN.md) |

Open any mockup directly in a browser — they are self-contained (fonts from Google
Fonts CDN; everything else inline). The intro consent screen is the entry point:
**Enter Nearlink** accepts the shown toggles, **Skip intro** enters minimal-sharing mode.

## Repository layout

```
Nearlink/
├── index.html                  # landing page (what Pages serves)
├── README.md
├── assets/
│   ├── cover-nearlink.png      # Dola AI cover art (2048×1000) — landing hero
│   └── og-cover.png            # 16:9 crop (1280×720) for social/OG previews
├── design/
│   ├── DESIGN.md               # architecture, data model, WS protocol, milestones, decision register
│   ├── nearlink-mockup.html    # v1 — three-tab workspace (Devices / Bluetooth / Check-In)
│   ├── nearlink-mockup-v2.html # v2 — Find Hub structure: icon rail + list/map split + empty states
│   ├── nearlink-mockup-v4.html # v4 — room-radar Scanner (SCAN orb, room sweep, Enable Distance)
│   ├── templates-gallery.html # Canva-process template gallery (5 code stages)
│   ├── nearlink-mockup-v3.html # v3 — nRF Connect-style Bluetooth tab (RSSI graph, GATT inspector)
│   ├── qa-v2-workspace.png     # QA captures
│   └── qa-v3-inspector.png
└── bridge/
    └── finder.py               # BLE bridge seed — scans nearby advertisers via bleak
```

## The BLE bridge (`bridge/finder.py`)

Nearlink's Bluetooth tab runs on Web Bluetooth (Chromium/Edge). The bridge is the
fallback path for Safari/Firefox and for capabilities Web Bluetooth lacks
(DFU, peripheral mode, simultaneous connections): a local Python process that
scans nearby BLE advertisers and reports `{name, rssi}` to the room.

```bash
pip install bleak
python bridge/finder.py        # then open http://localhost:8000
```

Edit `MY_DEVICES` inside it with your real device IPs / Bluetooth name fragments.

## Design highlights

- **Monitor surface, not a marketing page** — dense, glanceable device table; the
  intro is the only "Learn" surface, and it is skippable.
- **Consent-based by construction** — five opt-in rows (online status locked on;
  battery, location, Bluetooth, phone number opt-in); a live chip shows "N of 5 on".
- **Honest `—` states** — every metric column degrades visibly when a browser API
  is missing (Battery Status API, Web Bluetooth, location).
- **Distance with a margin** — Haversine on opt-in location samples, always rendered
  `1.4 km ± 120 m`; RSSI buckets are labelled ± one room, never fake metres.

## Open decisions (gate implementation)

1. **OI1 hosting** — Cloudflare Workers + Durable Objects + D1 (recommended) vs
   FastAPI + SQLite vs local-first.
2. **OI2 BLE fallback** — Web Bluetooth only vs + the `bleak` bridge.
3. **L2 accounts** — room codes + device tokens (proposed default).
4. **OI3 front-end** — React + Vite + TS + Tailwind vs vanilla.
