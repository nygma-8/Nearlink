# Nearlink — Design v1 (for approval)

Status: **READY FOR APPROVAL** — no implementation files written yet.
Design artifact: `design/nearlink-mockup.html` (clickable, sample data).

## 1. Surface commit

- Primary surface: **Monitor** — glanceable device state, density over decoration, no hero in the workspace.
- Secondary: **Operate** — Check-In actions (messages, warnings, ring, Call/SMS).
- Intro/consent: one ambient **Decide/Learn** screen, skippable, consent toggles are its only job.

## 2. Architecture

| Criterion | A. Cloudflare Workers + Durable Objects + D1 **(recommended)** | B. FastAPI + SQLite + WebSockets | C. Local-only first |
|---|---|---|---|
| Shareable room link + QR | native public URL | needs tunnel/VPS | no |
| Dynamic OG previews (per room) | native, edge-rendered | native | needs host |
| WebSocket rooms | Durable Objects (hibernation, cheap) | native | native |
| Stack fit | wrangler already proven (portfolio deploys) | FastAPI+JWT proven (ai-records-engine) | finder.py pattern |
| Ops | zero servers | needs a host | localhost |

**Recommendation: A.** The spec's core promise is a *shared link* with polished previews — that needs a stable public URL from day one. Reversal note: choosing B later changes only transport/hosting; the data model, protocol and screens below are identical.

Front-end: Vite + React + TS + Tailwind (matches the Patranacy pattern) — OI3 if you prefer vanilla.

## 3. Data model (SQLite / D1)

```sql
CREATE TABLE rooms (
  id          INTEGER PRIMARY KEY,
  code       TEXT NOT NULL UNIQUE,            -- e.g. NL-7K2C
  name       TEXT NOT NULL DEFAULT 'My room',
  owner_token TEXT NOT NULL,
  cover_style TEXT NOT NULL DEFAULT 'sunset'
             CHECK (cover_style IN ('sunset','slate')),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE devices (
  id        INTEGER PRIMARY KEY,
  room_id   INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
  label     TEXT NOT NULL,
  kind      TEXT NOT NULL CHECK (kind IN ('phone','laptop','tablet','other')),
  token     TEXT NOT NULL UNIQUE,
  os        TEXT,
  browser   TEXT,
  phone_e164 TEXT,                           -- NULL unless owner opts in
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE presence (                      -- upserted latest state per device
  device_id    INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
  online       INTEGER NOT NULL DEFAULT 0,
  last_seen_at TEXT,
  quality      TEXT CHECK (quality IN ('good','fair','poor') OR quality IS NULL),
  battery_pct  INTEGER CHECK (battery_pct IS NULL OR battery_pct BETWEEN 0 AND 100),
  charging     INTEGER,
  latency_ms   INTEGER
);

CREATE TABLE samples (                        -- history, pruned weekly
  id          INTEGER PRIMARY KEY,
  device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
  ts          TEXT NOT NULL DEFAULT (datetime('now')),
  battery_pct INTEGER, latency_ms INTEGER, quality TEXT
);

CREATE TABLE location_samples (
  id         INTEGER PRIMARY KEY,
  device_id  INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
  ts         TEXT NOT NULL DEFAULT (datetime('now')),
  lat REAL NOT NULL, lng REAL NOT NULL, accuracy_m REAL NOT NULL
);

CREATE TABLE messages (
  id              INTEGER PRIMARY KEY,
  room_id         INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
  from_device_id  INTEGER REFERENCES devices(id),   -- NULL = owner dashboard
  to_device_id    INTEGER REFERENCES devices(id),   -- NULL = everyone
  kind            TEXT NOT NULL CHECK (kind IN ('message','warning','ring')),
  body            TEXT,
  ts              TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE message_acks (
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  device_id  INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
  ack_at     TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (message_id, device_id)
);

CREATE INDEX idx_devices_room   ON devices(room_id);
CREATE INDEX idx_samples_dev_ts ON samples(device_id, ts DESC);
CREATE INDEX idx_loc_dev_ts     ON location_samples(device_id, ts DESC);
CREATE INDEX idx_msg_room_ts   ON messages(room_id, ts DESC);
```

## 4. Real-time protocol (WebSocket)

Heartbeat every **15 s**; offline after **45 s** of silence (3 missed beats).
Latency = WebSocket round-trip; buckets: good < 80 ms, fair < 200 ms, poor ≥ 200 ms.

| Dir | Type | Payload | Purpose |
|---|---|---|---|
| → | `hello` | `{token, label?, os?, browser?}` | pair / re-attach a device |
| → | `rtt` | `{t0}` | server echoes `t0` → client computes ms |
| → | `location` | `{lat, lng, accuracy_m}` | opt-in only |
| → | `battery` | `{pct, charging}` | Battery Status API where available |
| → | `ack` | `{msg_id}` | acknowledge a message/ring |
| ← | `presence` | `{device_id, online, last_seen}` | live status fan-out |
| ← | `msg` | `{kind, body, from}` | message / warning / ring |
| ← | `room_state` | `{devices[], messages[]}` | initial snapshot on connect |

## 5. Feature → implementation map

| Feature | Implementation | Honest flag |
|---|---|---|
| Online status | WS heartbeat + `presence` table | — |
| Connection quality | RTT buckets (good/fair/poor) | needs round-trips, degrades to `—` offline |
| Battery | `navigator.getBattery()` | absent in Firefox/Safari → shows `—` |
| Distance + margin | Haversine on latest `location_samples`; margin = ±(acc₁+acc₂) | needs location opt-in on **both** devices |
| BLE discovery | Web Bluetooth `requestDevice` + advertisement RSSI | Safari/Firefox unsupported → optional local `bleak` bridge (finder.py lineage) feeds the tab |
| Ring alert | Web Audio 3-pulse beep + Notification API | needs tab focus/notification permission |
| Call / SMS | `tel:` / `sms:` links from `phone_e164` | only when owner adds a number |
| QR | client-side QR from room URL | — |
| OG previews | per-room metadata + 16:9 cover (Coastal Sunset / Minimal Slate), 1200×675 | rendered server-side per `cover_style` |

Haversine: `a = sin²(Δφ/2) + cosφ₁·cosφ₂·sin²(Δλ/2)`, `d = 2R·atan2(√a, √(1−a))`, R = 6371 km.

## 6. Screens

1. **Intro / consent** — ambient skippable screen; 5 consent rows (online = locked, battery, location, Bluetooth, phone number).
2. **Devices tab** — Monitor table: device · status · link quality · battery · latency · distance±margin. Footer states heartbeat/offline rules.
3. **Bluetooth tab** — consent card + Start scanning; advertiser rows (name, RSSI, range chip, last seen); buckets Close > −60 / In range −60…−85 / Far < −85 dBm; unsupported-browser note.
4. **Check-In tab** — composer (target, message/warning/ring) + acknowledgement log; contacts card with Call/SMS for opted-in numbers.
5. **Share modal** — room link + QR + cover picker (the two 16:9 covers).

## 7. Milestones (estimates, part-time)

| # | Scope | Acceptance | Est. |
|---|---|---|---|
| M0 | Scaffold: repo, Vite+TS+Tailwind, wrangler config, design tokens | `npm run dev` shows tokenised shell | 0.5 d |
| M1 | Rooms, pairing (QR/link/token), presence heartbeat, Devices tab | 2 devices join a room; status flips live | 1–1.5 d |
| M2 | Check-In: messages, warnings, ring, acks, tel/sms | ack state persists across refresh | 1 d |
| M3 | Bluetooth tab (Web Bluetooth + graceful fallback) | Chrome scan lists advertisers w/ RSSI buckets | 0.5–1 d |
| M4 | Location opt-in + Haversine distance ± margin | distance renders when both opted in | 0.5 d |
| M5 | Intro/consent polish, OG covers + metadata, share modal, deploy | shared link renders correct OG card | 1 d |

## 8. Decision register

| # | Decision | Status |
|---|---|---|
| L1 | Workspace = Monitor surface; intro = single Learn screen | resolved (this doc) |
| L2 | No accounts — room codes + device tokens (consent-first, minimal PII) | proposed default |
| L3 | SQLite (D1 or local) as the store | proposed default |
| OI1 | Hosting: A (Workers+DO+D1) / B (FastAPI) / C (local-first) | **open** |
| OI2 | BLE fallback: Web Bluetooth only vs + local bleak bridge | **open** |
| OI3 | Front-end: React+Vite+TS+Tailwind vs vanilla | **open** |
| OI4 | Domain/subpath for public URL (nearlink.app vs *.workers.dev) | **open** |

## 9. Honesty flags

- Battery & Web Bluetooth are best-effort browser APIs — every metric column has a defined `—` state.
- Distance is approximate by construction; the UI always shows the ± margin next to it.
- RSSI range labels are estimates (± one room), labelled as such in the UI.

## 10. Find Hub structure adoption (v2)

Reference: `https://www.google.com/android/find/people` (teardown: top bar 64px, left icon rail with active pill `#D3E3FD`-style, white content card + right map panel, empty state = illustration → heading → manage-link).

| Find Hub pattern | Nearlink v2 adoption |
|---|---|
| Left icon rail (icon-over-label, active = soft pill) | Replaces top tabs: Devices / Bluetooth / Check-In rail, 84px, teal-soft active pill, badge on Check-In |
| Top bar: logo left, utility actions right (Remote Lock…) | Wordmark + room/consent chips left; **Ring room** (≈ Remote Lock), intro replay, Share room right — one `.top-actions` cluster, no orphan wrap |
| White card + map panel split | Devices tab = list card + **Location room** map card: pins with distance rings, ± margin rings, grey dashed ring for location-off devices, "you" marker, Map/Satellite toggle, locate + zoom, scale bar, attribution |
| Empty state: illustration → one-sentence heading → manage link | "Demo: empty room" toggle shows it in-workspace: illustration + "You'll see your devices here when they join this room" + Pair CTA + Manage sharing ↗ |
| Intro = calm, illustrative, skippable | Intro keeps consent rows but gains the Find Hub art→heading→action order (SVG pin/avatar cluster) |

Design language stays Nearlink (light slate `#eef2f6`, deep teal `#0e6f66`, Bricolage/DM Sans/JetBrains Mono) — Find Hub contributes *structure*, not colour/type.

Verified: rail switching, empty-state toggle, Map/Satellite filter toggle (inverted-logic bug found & fixed), header single-row at ≤920px chip collapse, intro Enter CTA teal (ghost-rule override fixed), rail 84px, map card 615×420 at 1280px.

## 11. nRF Connect for Mobile parity (v3)

Reference: `nordicsemi.com/Products/Development-tools/nRF-Connect-for-Mobile`. nRF Connect is a **native app** — not embeddable; what transfers is its *feature model* and the RSSI-graph idiom, rebuilt in Nearlink's Bluetooth tab.

| nRF Connect feature | v3 status | Mechanism |
|---|---|---|
| Scan BLE devices | ✓ | Web Bluetooth (Chromium) / bridge (bleak) |
| Parse advertisement data | ✓ Inspector → "Advertisement data (parsed)" | flags, TX power, manufacturer, 16/128-bit UUIDs |
| RSSI graph | ✓ Row sparklines + inspector graph | client-side from RSSI history |
| Connect to connectable device | ✓ Connect button | `requestDevice` → connect (Web Bluetooth) |
| Discover services & characteristics | ✓ GATT tree panel | `discoverAllServices` |
| Read / write characteristics | ✓ Values + Write button | GATT read / write |
| Enable / disable notifications | ✓ Notify ✓ toggle | `startNotifications` |
| Eddystone / iBeacon parsing | ✓ Inside adv parsing | manufacturer-data decode |
| Event & method log | ✗ deferred (M3+ candidate) | console-style log panel |
| DFU OTA | ✗ bridge-only | non-standard over Web Bluetooth; bleak path |
| Peripheral / advertising mode | ✗ bridge-only | native role |
| Simultaneous scan + multiple connections | ✗ bridge-only | Web Bluetooth = one connection |

Honest limits surfaced in the UI itself: classic-BT profiles (A2DP/HFP) noted on the XM5 row; advertising-only devices get "not connectable" instead of a fake GATT tree; edge-of-range RSSI noise explained on the Tile row.

Verified: 5 rows + 5 sparklines render after scan; TempSensor inspector shows 5 adv rows, 4 services, 6 characteristics; Connect → "connected · GATT attached"; Notify toggle flips; unnamed device → "advertising only · not connectable" + note.

## 12. Scanner tab — room radar (v4)

Added from the user's AI Studio build screenshot (room TMYYFC, Scanner tab): big teal
SCAN orb, tap-to-scan states, room summary line, "Last checked" clock, Enable Distance
+ Add Device actions. Adoption in Nearlink's language:

- Scanner = **room-level sweep** (paired devices online + advertiser count + RSSI span);
  gadget-level detail stays in the Bluetooth tab ("Gadget detail →" cross-link).
- Orb states: idle → scanning (expanding pulse rings, reduced-motion safe) → complete
  with result chips + ticking "Last checked Xs ago".
- Enable Distance flips the intro's location consent row live (consent chip 3→4 of 5).
- Add Device opens the share modal (QR / room link).

Verified: rail order devices/scanner/bluetooth/checkin; full orb state machine; consent
chip updates on Enable Distance; share modal opens; cross-link activates Bluetooth tab.
