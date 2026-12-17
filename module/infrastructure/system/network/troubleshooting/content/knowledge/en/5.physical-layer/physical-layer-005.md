# Detecting Link Flapping, Faulty Optical Modules, and Unstable Power

In the **NETWORK_TROUBLESHOOTING** module, an incident described as "the network randomly drops for a few seconds" is easily misattributed to DNS, routing, or application services. In reality, the root cause may start right at the **physical link**: poor cable/port contact, optical path attenuation, an overheating SFP module, a momentary device power loss, or insufficient PoE power. This lesson in the **Physical Layer** chapter teaches how to gather traces, inspect both ends of the link, and test hypotheses systematically instead of replacing cables, swapping modules, shutting ports, or editing configurations by guesswork.

Key principle: **link up/down events, frame errors, optical alarms, and power events are distinct types of evidence**. They may occur simultaneously without sharing the same root cause. Correlate them by timestamp, exact port, and transmission direction before deciding on action.

## 1. Learning Objectives and Scope

After this lesson, you will be able to:

1. Distinguish between **link flap** (repeated up/down transitions of the link state), **a link remaining up with transmission errors**, switching/routing faults, and upper-layer service issues.
2. Identify the actual connected port pair and collect **administrative/operational** states, state-change timestamps, error counters, device logs, and power status at **both ends**.
3. Read optical module **DOM/DDM** parameters such as Rx/Tx optical power, temperature, supply voltage, and bias current, comparing them against the **specific module's** thresholds rather than applying a universal dBm rule.
4. Distinguish signs of optical attenuation, cable/connector faults, module/speed/FEC mismatches, and power/PoE failures.
5. Formulate hypotheses, execute an isolated single-variable change within an authorized maintenance window, and re-measure using the exact same metrics.
6. Write incident reports containing timelines, evidence, confidence levels, and diagnostic limitations for coordination with hardware or network owners.

The primary focus is **copper and fiber Ethernet** in enterprise/data center networks, plus **PoE-powered** devices. Many concepts also apply to other link technologies, though specific commands and thresholds depend on vendor, device model, firmware, and link standard.

## 2. Visualizing the Physical Chain Before Troubleshooting

A connection that looks simple on a logical diagram may traverse multiple physical components in practice:

```mermaid
flowchart LR
    A[Device A / NIC / switch port] --> B[Transceiver or copper port A]
    B --> C[Patch cord / DAC / AOC]
    C --> D[ODF / patch panel / cable trunk]
    D --> E[Patch cord / connector]
    E --> F[Transceiver or copper port B]
    F --> G[Device B / switch port]
    P1[Power / PSU / UPS A] -. supplies power .-> A
    P2[Power / PSU / UPS B] -. supplies power .-> G
```

With dual-strand fiber, each direction runs from **Tx on one end to Rx on the other**. With single-strand BiDi, both directions use matching paired wavelengths and modules must be paired properly. With DAC (Direct Attach Copper), AOC (Active Optical Cable), or RJ45 copper Ethernet, module and optical attenuation checks differ accordingly.

**Distinguishing observation layers:**

| Observation Layer / Point | Question | Evidence to Look For |
| --- | --- | --- |
| Power and hardware | Do the device and port have sufficient, stable power? | PSU/UPS, PoE, temperature, reboot logs, port/ASIC resets |
| PHY and medium | Are signal/link, speed, and duplex/FEC properly established? | Carrier/LOS, negotiated speed, autoneg, PCS/FEC, link transitions |
| Ethernet frame | Are frames corrupted or discarded? | CRC/FCS, symbol/alignment, errored frames, drops/discards with context |
| Switching/VLAN/LACP | Is the physical link up yet traffic blocked from forwarding? | STP, LACP, VLAN, MAC learning, policies, logs |
| IP through HTTP | Are routes and service responses intact? | Routes, TCP handshake, TLS, HTTP, application logs |

**Physical link up does not prove the entire path is healthy.** Conversely, an HTTP timeout does not prove the link went down. A host can lose routing or DNS while carrier stays continuously up; a faulty cable can cause TCP retransmissions and application timeouts even without the OS logging a link down event.

## 3. Identifying Symptoms Properly Before Touching Cables

### 3.1. What Is Link Flap Actually?

Link flap is when the **operational state** (physical operating state) transitions from up to down and back up, potentially repeating multiple times. Typical indicators:

- Port logs show `link down` followed by `link up` or `carrier lost`/`carrier acquired`.
- The `link transitions` counter increases over time, or `last link change`/`last flapped` timestamps update.
- The port loses connectivity for a few seconds; upper layers simultaneously re-establish LACP, STP, routing adjacencies, or application connections.
- Down/up events appear on one or both ends; discrepancies are a clue and do not by themselves pinpoint which end failed.

**Do not confuse with:**

- `administratively down`: port disabled by configuration or administrative command; check audit/config change logs.
- `err-disabled`/shutdown by a protection mechanism: may be triggered by optical faults, BPDU guard, port security, or other reasons; the "reason" log identifies the trigger.
- `line protocol down` or LACP member detached while PHY remains up: suspect link-layer/policy issues rather than guaranteed signal loss.
- Stable link up with rising **CRC/FCS/FEC uncorrectable**: link quality is degraded even without flapping.
- Ping/traceroute "packet loss": ICMP may be rate-limited/blocked, so correlate with physical logs/counters and real service probes.

### 3.2. Symptom Patterns and Initial Hypotheses

| Observation | Priority Possibilities | Distinguishing Evidence |
| --- | --- | --- |
| Both ends show repeated down/up | Cable/module/port, PHY change, power loss on one end | Timestamps on both sides, DOM, PSU/PoE, module reset logs |
| Only one end logs link down; the other stays unchanged | Logging differences, unidirectional fault, PHY/driver/port | Check counters and status on both ends; synchronize clocks |
| Stable link up, rising CRC/FCS | Noise or signal/medium fault, module/port, duplex mismatch where applicable | Which errors increase, receive direction, negotiated speed/duplex, DOM/PCS/FEC |
| Rx optical power low/near threshold at one end | Attenuation in the optical direction arriving at that end, dirty connector, bend, weak TX | Opposite end's Tx, this end's Rx, optical meter and span check |
| Module temperature rises, then errors appear | Overheating, poor airflow, degrading module | DOM trend, port/chassis thermal sensors, alarms, and traffic load |
| Multiple ports flap simultaneously | PSU, PDU/UPS, PoE budget, line card reboot, shared fault | Power/chassis logs, reset reasons, aligned timestamps across ports |
| Only PoE device flickers; switch stays up | Insufficient PoE power, wire pair/connector, PD rebooting | PoE power draw/budget, PD disconnect events, PD uptime, port counters |
| Errors appear after replacing module/changing speed | Optics incompatibility, autoneg, FEC, link config, wrong cable type | Part number, speed, wavelength, media, firmware, alarms |

A single abnormal reading usually suffices only to **form a hypothesis**. For instance, an `input errors` counter may aggregate multiple error classes depending on the platform; consult the device's documentation or break down component counters.

## 4. Ordered Isolation Workflow

### Step 0 — Lock Down Symptoms, Scope, and Timing

Record precisely: source port and peer port; device and serial/asset numbers where appropriate; when the issue began; any module swaps, cable movement, firmware updates, maintenance windows, power events, or traffic shifts; and what users observe at TCP/TLS/HTTP. Record timestamps **with time zones**, e.g., `2026-12-08T09:27:14+07:00`, and verify NTP synchronization across devices.

If multiple ports drop together, list whether they share **a switch, line card, PSU, UPS, PDU, or PoE domain** before troubleshooting ports individually. If only one branch fails, prioritize that port/cable pair.

### Step 1 — Verify the Physical Path and Both Endpoints

Check inventory/port descriptions/LLDP and verify against authorized cabling paths. LLDP is an **identification aid**, not sole proof: LLDP may be disabled, invisible across passive patch panels, or stale after cable moves. Confirm the exact port pair `switch-A Ethernet1/17 ↔ switch-B Ethernet1/5` and patch panel path, never substituting logical service names for physical ports.

### Step 2 — Capture State Snapshots **Before Any Changes**

At both ends, collect:

1. Administrative state and operational/carrier state; `last change` timestamp and link transition count.
2. Speed/duplex/autoneg, FEC/PCS status, and lane details if exposed by the device.
3. CRC/FCS, symbol errors, input/output errors, discards, and FEC corrected/uncorrectable counters; **record counters with timestamps and uptime**.
4. Media/transceiver type, part number, serial number, fiber type, wavelength, supported reach, and DOM/DDM readings if available.
5. Port logs, module resets, temperature, power/PSU/UPS, PoE budget, and reboot reasons; logs before and after the incident.

If counters only show cumulative totals since boot, never call `CRC = 1000` "errors that just happened." Measure the **delta over the same time window** after verifying counters did not reset or wrap.

### Step 3 — Correlate by Timestamp and Shared Components

Build a timeline table like this (hypothetical):

| Time (ICT) | Switch A / port 17 | Switch B / port 5 | Shared / Notes |
| --- | --- | --- | --- |
| 09:10:02 | Rx optical alarm low | Normal Rx | Check transmit direction **B → A** |
| 09:10:03 | Link down | Link down | Both ends lose carrier |
| 09:10:05 | Link up | Link up | Path recovers |
| 09:10:06 | CRC rising on A | Not rising on B | Errors may occur on A's receive direction |
| 09:10:06 | App starts timing out | — | Upper-layer consequence, not the root cause |

If devices A and B differ in NTP time by a few seconds, raw log ordering can mislead; adjust for verified offsets or document clock skew. Also distinguish **when the event occurred** from **when the log collector ingested it**.

### Step 4 — Choose the Cheapest, Lowest-Impact Verification Check

Check whether DOM Rx/Tx sits near thresholds, whether cables/connectors were recently moved, whether PSU/UPS logged events, whether PoE exceeded budget, or whether a device rebooted. When isolation requires swapping parts, state a hypothesis and change **one variable at a time** within approved scope, measuring before and after.

### Step 5 — Validate Across Layers

Once PHY and power stabilize, also check LACP/STP, VLANs, MAC tables, routing, DNS, TCP, TLS, and HTTP for the affected service. Link logs stopping flaps does not guarantee application recovery; re-run service probes with matching timeout/hostname/path/vantage point.

```mermaid
flowchart TD
    A[App intermittent / suspected link loss] --> B[Record port, timestamp, scope]
    B --> C{Did PHY carrier go down/up?}
    C -->|Yes| D[Compare logs on both ends + power / PSU / PoE]
    C -->|No| E[Compare deltas: CRC/FCS, PCS/FEC, discards]
    D --> F{Multiple ports affected together?}
    F -->|Yes| G[Prioritize shared cause: power, line card, thermal]
    F -->|No| H[Prioritize per-link cable, connector, optic, port]
    E --> I{Signal error counters rising?}
    I -->|Yes| H
    I -->|No| J[Check L2, IP, DNS, TCP/TLS/HTTP]
    G --> K[Verify single-variable change + re-measure]
    H --> K
    J --> K
```

The flowchart guides inspection priority; it **does not replace evidence**. A power fault can affect just one port, and an optical issue can trigger alarms on multiple ports sharing a disturbed patch panel.

## 5. Inspection Commands from Linux/Windows Hosts

The commands below are **read-only** or passive monitoring and require proper authorization. Interface name `ens3f0` and outputs are examples only; never run config-modifying commands on production ports just to reproduce a fault.

### 5.1. Linux: Link, Negotiation, Counters, Logs

```bash
# Interface state and addresses; replace ens3f0 with the real NIC
ip -details link show dev ens3f0
ip -s link show dev ens3f0

# Driver, link detected, speed, duplex, autoneg (driver-dependent)
ethtool ens3f0
ethtool -i ens3f0

# Driver-provided detailed stats: CRC, PHY, resets, FEC...
ethtool -S ens3f0

# Monitor netlink link changes during reproduction
ip monitor link

# Kernel logs related to NIC within inspection window
journalctl -k --since "2026-12-08 09:00:00" --until "2026-12-08 10:00:00"
```

`ip monitor link` runs continuously until stopped with Ctrl+C. It observes netlink notifications and does not guarantee reporting every PHY event if the driver omits them. `ethtool -S` counters **differ in name and meaning across drivers**; consult NIC documentation so you do not confuse `rx_errors` with `rx_crc_errors`. Non-systemd distributions may lack `journalctl`; use the equivalent syslog facility.

If the NIC uses SFP/QSFP modules and the driver supports it:

```bash
# Read EEPROM/DOM; available only if NIC and module expose it
ethtool -m ens3f0

# FEC status if supported: identify PHY/NIC configuration and errors
ethtool --show-fec ens3f0
```

Not seeing DOM via `ethtool -m` **does not prove the module lacks DOM**: the driver or NIC may simply not support querying it. Some NICs report FEC counters via `ethtool -S` rather than `--show-fec`.

### 5.2. Windows PowerShell: Status, Counters, Events

```powershell
# Confirm interface name and status
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed

# High-level stats; not every card exposes all PHY counters
Get-NetAdapterStatistics -Name "Ethernet"

# Driver and device details; depth depends on NIC
Get-NetAdapter -Name "Ethernet" | Format-List *

# Filter System log by time window; inspect NIC driver message/source
$start = Get-Date "2026-12-08 09:00:00"
$end = Get-Date "2026-12-08 10:00:00"
Get-WinEvent -FilterHashtable @{
    LogName = "System"
    StartTime = $start
    EndTime = $end
} | Where-Object {
    $_.ProviderName -match "network|ethernet|ndis" -or
    $_.Message -match "link|disconnect|adapter"
} | Select-Object TimeCreated, ProviderName, Id, Message
```

`Get-NetAdapterStatistics` shows aggregate counters exposed by Windows/driver; optical DOM/FEC details are not guaranteed. Text-filtering `Get-WinEvent` can miss vendor events named differently: if nothing matches, inspect the exact driver provider source and event IDs rather than claiming zero link flaps occurred.

### 5.3. Switches/Routers: Vendor-Specific Command Patterns

Network devices have varying CLIs. Below are **illustrative command categories**; look up exact syntax for the managed platform:

```text
show interfaces <port>                       # state, speed, duplex, last change
show interfaces <port> counters errors       # CRC/FCS, symbol/errors, discards
show interfaces <port> transceiver details   # DOM/DDM Tx/Rx, alarms if supported
show logging                                 # link flaps, LOS, module, PSU, reboots
show environment                             # PSU, temperature, fans, line cards
show power inline <port>                     # PoE budget, power draw, faults
show lldp neighbors detail                   # identify peer; verify carefully
```

Actual commands can differ completely (`show interfaces transceiver`, `show interfaces diagnostics optics`, API/SNMP/telemetry, etc.). Never paste unverified syntax onto a device. The aim is collecting the same **types of evidence at both ends**, independent of network OS.

## 6. Reading and Interpreting Counters to Spot Physical Faults

| Metric / Signature | When Increasing, May Suggest | Caveats |
| --- | --- | --- |
| `link transitions` / `carrier_changes` | PHY lost/recovered carrier | Counters may reset on driver reload or device reboot |
| `CRC/FCS errors` | Received Ethernet frames had invalid FCS | Measured at the **receiving** side; locate the matching direction/fiber pair/port |
| `symbol/alignment/PCS errors` | Unstable PHY/encoding signal | Meaning depends on speed/PHY; know the port type |
| `FEC corrected` | PHY is repairing some transmission bit errors | Rising corrected counts do not equal a broken link; check baseline, rate, thresholds |
| `FEC uncorrectable` | FEC could not repair some error blocks | Can indicate frame loss/degradation before link drops |
| `rx_errors` / `input errors` | Receive errors per vendor/driver definition | May aggregate multiple sub-counters |
| `drops/discards` | Packets/frames dropped; may be queue/policy/congestion | Do not automatically blame cables since drops can stem from buffer exhaustion |
| `tx_errors` | Transmit side encountered errors per driver definition | Separate driver queues, DMA, and PHY before concluding |
| `interface resets` / module resets | Port or software/ASIC reset | Find the reset reason in logs; do not assume cabling |

**Measure time-windowed deltas.** Suppose on port A, `rx_crc_errors` is 1,200 at 09:00 and 1,245 at 09:10. Over ten minutes there are **45 new errors**, provided the counter did not reset or wrap. Cumulative 1,245 alone does not tell whether errors are ongoing or happened months ago.

You can estimate error rate per received frame if intervals match and metrics are reliable. For instance, 45 errors over 10 million observed frames ≈ 4.5 parts per million frames; this does not replace optical BER or SLA metrics. Never mix byte, frame, bit, and FEC block counters as if sharing one denominator.

For intermittent faults, collect two or more snapshots **with timestamps and uptime**, plus event logs. Never clear counters to "start clean" before saving baseline evidence. If clearing counters is permitted by operational workflow, back up the baseline, record operator and exact time, since clearing alters measurement context.

## 7. Optical Modules: DOM/DDM, Tx/Rx Power, and Thresholds

This section is especially useful when links are unstable over fiber. SFP/SFP+/QSFP modules commonly provide Digital Optical Monitoring (**DOM/DDM**) depending on model and platform support. Common parameters:

| Parameter | Practical Meaning | Signs to Verify |
| --- | --- | --- |
| **Tx optical power** (dBm) | Optical power transmitted by the inspected module | Below/above module thresholds; compare against remote end's Rx |
| **Rx optical power** (dBm) | Optical power **received** by the module | Approaching or crossing low/high warning/alarm thresholds |
| **Temperature** (°C) | Module temperature | Heating over time, exceeding thresholds, accompanied by errors/thermal alarms |
| **Supply voltage** (V) | Voltage supplied to the module at that slot | Abnormal or fluctuating alongside power logs or module resets |
| **Tx bias current** (mA) | Optical transmitter laser bias current | Out of range, rising abnormally with heat/aging; interpret alongside Tx power |
| **Alarm/warning flags** | Alerts raised by module/platform | Distinguish warning vs. alarm thresholds and trigger rules for the exact part number |

### 7.1. Reading dBm Correctly

- **dBm** measures absolute optical power referenced to 1 mW; **dB** is a ratio/difference. `0 dBm` equals 1 mW; negative values represent power below 1 mW.
- `-8 dBm` is **stronger** than `-13 dBm`, because `-8` is greater than `-13` on the log scale. A **5 dB** difference is a power ratio difference, not "5 dBm of cable length."
- Good/bad values depend on **optical standard, wavelength, speed, fiber type, receiver sensitivity, and module thresholds**. No single Rx dBm range fits all gear.
- **Low warning** flags proximity to limits needing inspection; **low alarm** indicates crossing a more severe module threshold. Also check high thresholds, because **excessive** Rx power can overload/saturate a receiver.

**Hypothetical example—do not use as universal thresholds:** A module lists Rx low warning at `-11 dBm` and low alarm at `-13 dBm`. If Rx measures `-12.6 dBm`, it is weaker than warning yet has not crossed low alarm; monitor trends, link errors, and vendor specs. At `-13.5 dBm`, it falls below the alarm threshold in this example, strongly justifying receive-path inspection. If another module specifies `-18 dBm`, do not apply `-13 dBm` to it.

### 7.2. Comparing **Matching Directions** Between Ends

For a direct two-strand fiber span:

```text
Direction A -> B: module A Tx  ===fiber/patch===  module B Rx
Direction B -> A: module B Tx  ===fiber/patch===  module A Rx
```

A basic cross-check is:

```text
Apparent loss A -> B (dB) ~= Tx_A (dBm) - Rx_B (dBm)
Apparent loss B -> A (dB) ~= Tx_B (dBm) - Rx_A (dBm)
```

**Illustrative** example: `Tx_A = -2 dBm` and `Rx_B = -8 dBm` → apparent loss A→B ≈ **6 dB**. This holds only when measuring the same optical span, matching wavelength/conditions, and reliable module readings. Across splitters, amplifiers, DWDM, BiDi, active intermediate gear, or multi-lane transceivers, simple subtraction may **no longer represent passive span loss**.

**Common mistake:** Comparing `Tx_A` with `Rx_A` as if they were two ends of one direction. Those two values belong to **opposite directions** of a duplex link and do not directly measure one-way loss.

### 7.3. Warning Signs Worth Cross-Checking

- **Low Rx at A while Tx at B is normal:** Prioritize B→A path: connectors, fiber strand, patch panel, tight bends, attenuation, mispatching, or A's receiver. Do not rule out DOM calibration tolerance.
- **Low Tx at B and low Rx at A:** B's transmitter may be weak or degraded by power/heat, while still checking cables and connectors.
- **Rx fluctuates over time before LOS/link down:** Correlate timestamps with physical handling, heat, vibration, cable tension, power events, and logs.
- **Low Rx in both directions:** Could be a shared path issue, connectors, optics/wavelength/media mismatch, or distributed loss; do not immediately blame one module.
- **Normal Rx yet rising FEC uncorrectable/PCS errors:** Could be BER issues, FEC/configuration, cabling, or module hardware; verify physical specs and counters rather than declaring "optics are definitely fine."
- **No DOM data:** Device, driver, or module may not support or expose DOM; use logs, counters, and specialized optical test equipment.

Do not conclude a transceiver is "broken" merely because it reports **unsupported transceiver**. Unsupported status may relate to vendor whitelisting/policy, firmware compatibility, EEPROM coding, media type, or actual capability; verify against device specs and operational policy.

### 7.4. Module Types, Fiber Types, and Compatibility

When replacing or evaluating optics, record: part number, speed, form factor (SFP/SFP+/QSFP), lane count, wavelength, Ethernet standard, **single-mode/multimode** fiber type, connector type, rated distance, FEC/autoneg, and BiDi pairing requirements. For example, 10GBASE-SR typically uses multimode fiber around 850 nm; 10GBASE-LR typically uses single-mode fiber around 1310 nm. Actual reach also depends on the standard, fiber grade, and deployment.

Never treat two modules as interchangeable merely because "both take LC connectors." **Mixing SR/LR, single-mode/multimode, identical BiDi wavelengths on both ends, multi-lane optics, or mismatched FEC** can prevent link-up or cause instability. Consult the device's compatibility matrix and optical standards.

### 7.5. Safe Optical Path Inspection

Only authorized, trained personnel should handle active optical spans. **Never look directly into fiber endfaces or optical transmitter ports**, as optical radiation may be invisible. Avoid touching ferrule endfaces; use approved inspection/cleaning tools and procedures. When measurement is needed:

1. Record baseline Tx/Rx and alarms at both ends.
2. Confirm topology, exact strand/direction, and maintenance plan if disconnecting links.
3. Use a safety-compliant inspection scope and standard cleaning supplies; clean and re-measure rather than repeatedly plugging/unplugging.
4. For quantitative testing, technicians may use an optical power meter/light source or appropriate OTDR; **OTDR** locates span loss/reflections but requires proper wavelength, pulse width, launch/receive fibers, and interpretation.
5. Verify post-action: DOM, counter deltas, link transitions, and upper-layer services.

Never rely on "seeing light with the naked eye" as a test. Never repeatedly unplug/re-plug production fiber links without authorization and a change window.

## 8. Unstable Power: PSU, UPS, PoE, and Thermal Conditions

Power incidents can cause **simultaneous link flaps across multiple ports**, device reboots, unpowered optical modules, or PoE endpoints losing power. It is essential to distinguish power for the **network device** from power delivered to **PoE-powered endpoints**.

### 8.1. PSU/PDU/UPS and Reboots

Key signs to watch:

- Logs showing `power supply failed`, PSU input lost/restored, `brownout`, UPS transfer/on battery, PDU outlet events, or backup power alarms.
- Multiple ports or an entire line card lose link at the exact same timestamp; device uptime is **shorter** than the time since the incident began.
- Gaps in logs followed by a boot sequence; restarts can stem from power, firmware, crashes, or administrative actions.
- Chassis/module temperature exceeding thresholds or fan failures; ports resetting under thermal protection.
- One of redundant A/B PSUs fails while the device stays up: a risk requiring remediation, not proof of an outage if load remains supported.

**Verification:** Correlate event logs and telemetry from switches, chassis, PSUs, UPS, and PDUs over the same timeline. If both redundant PSU feeds plug into a single PDU, "dual PSU" does not guarantee independent power redundancy.

Never open PSUs, touch mains power connectors, or swap power cords on live systems without authorization and electrical safety procedures. Voltage/power-quality issues require electrical teams using proper instruments.

### 8.2. PoE: Power from Switch to Endpoint Devices

PoE delivers power over Ethernet cables to APs, cameras, IP phones, and many IoT devices. Inspect:

| Component | Data to Collect | Question |
| --- | --- | --- |
| PSE (power-sourcing switch) | Per-port PoE state, total budget, allocated/actual power, overload/denied/faults | Is the port delivering sufficient power under the negotiated standard? |
| PD (powered device) | Uptime, reboot/brownout logs, draw under peak load | Is the PD rebooting due to power starvation or internal faults? |
| Copper cable / RJ45 plugs | Pair integrity, length, cable category, connectors, abnormal heating if any | Is loss or a damaged pair starving the PD or degrading data? |
| Intermediate gear | PoE injectors, splitters, patch panels, or converters | Is an intermediate component blocking power delivery or negotiation? |

Power delivery depends on the PoE standard (e.g., IEEE 802.3af/at/bt), available power budget, cabling, and operating mode. **Never use nominal switch wattage alone as proof the PD receives adequate power**, since power allocation, cable losses, and total budget limits apply. Example: an AP stays stable while idle but reboots when radios transmit heavily, while switch PoE logs report power denied/overload on that port → strong basis to inspect budget, class, and cabling.

A switch uplink does not necessarily go down when a **PD loses PoE power**: the copper access port to the PD drops, while uplinks and the switch chassis remain healthy. Therefore inspect **port scope** and endpoint logs.

### 8.3. One Event Can Manifest in Multiple Ways

Hypothetical sequence:

```text
09:00:00  UPS alerts transfer to battery/source change
09:00:01  Switch logs PSU input lost
09:00:02  Several ports log link down
09:00:08  Switch/line card completes recovery, ports link up
09:00:10  LACP and routing reconverge; application timeouts stop
```

This sequence supports power as the **initiating cause**, with lost adjacencies/TCP timeouts as **consequences**. If UPS logs are unavailable or ordering cannot be confirmed, write "time-correlated with PSU event" rather than "UPS definitely failed."

## 9. Separating Physical Link Issues from Upper-Layer Faults

Before swapping modules, check whether data already rules out or deprioritizes physical hypotheses.

| Symptom | Priority Focus | Next Verification Check |
| --- | --- | --- |
| Carrier down/up coinciding with service outage | PHY, cable, optics, PSU/PoE | Logs on both ends, DOM, counters, power events |
| Carrier up, CRC/FEC uncorrectable rising during errors | PHY/signal quality | Counter deltas, Rx/Tx, cabling and FEC config check |
| Carrier up, physical counters clean, LACP member flaps | LACP/config parity/peer, sometimes PHY-related | LACP state, actor/partner, speed/MTU, peer logs |
| Carrier up, STP blocking/topology shifts | L2/STP | Root bridge, topology changes, BPDU logs |
| L2 stable yet routes/BFD flap | IP routing, keepalives/timers, CPU, path/packet loss | Adjacency logs, routes, metrics, pcap at right point |
| DNS fails while link is up and TCP to other IPs works | DNS/resolver, policy | Resolver, split DNS, DNS timeouts, and proxy |
| TCP to IP succeeds, TLS fails | TLS, certificates, SNI, middleboxes | `curl -v`, TLS logs/cert validation |
| HTTP `5xx` with explicit response | Proxy/gateway/backend, app dependencies | Request ID, upstream logs, timings |

**Note on pcaps:** NICs/ASICs often drop bad-FCS frames before handing packets to tcpdump/Wireshark, so a host capture **showing zero CRC errors** does not disprove switch CRC counters. TCP retransmissions also have many causes (congestion, packet loss, slow endpoints); never use retransmissions alone to blame a fiber cable.

An end-to-end probe can record timings via:

```bash
# Example only on an authorized endpoint; illustrative domain does not resolve in reality
curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`curl -w` timings are **cumulative timestamps from request start**, not independent phase durations. Comparing probe results during link flaps vs. after stabilization helps verify user impact, though `curl` itself does not measure optical power or power quality.

## 10. Worked Scenarios: Same Symptom, Different Root Causes

### Scenario A — Unidirectional Optical Connector Attenuation

**Hypothetical description:** A fiber link between switches A and B flaps whenever the patch-panel area is disturbed. A logs Rx low warning, then Rx low alarm and link down; B has no Rx alarms. `rx_crc` on A jumps 17 times in 15 minutes, while B barely increments. B's Tx is within module limits.

**Reasoning:** The **B Tx → A Rx** path needs investigation, covering B's transmitter, fiber/connectors/patch panel, and A's receiver. Correlation with physical handling increases suspicion on connectors/cabling without yet proving it. B lacking Rx alarms does not clear B from being a weak transmitter; inspect **Tx_B**.

**Authorized verification:** Save DOM/counters/logs at both ends, confirm strand direction, and check cabling records and operating conditions. During a maintenance window, a technician inspects/cleans connectors and tests optical power, then re-runs the same checks on link transitions, DOM, CRC deltas, and live traffic. If fixing one connector eliminates errors across an adequate window, "attenuated connector linked to incident" is strongly supported. If errors persist, revisit modules/ports/other segments.

### Scenario B — Overheating or Aging Optical Module

**Hypothetical description:** No physical handling occurred; DOM temperature on a transceiver rises near its warning threshold during peak traffic hours. Bias current also shifts, Tx power dips intermittently, and both ends log carrier lost. PSU/chassis report no power loss and other links on the same switch remain stable.

**Reasoning:** Suspect that port's module or localized thermal/cooling conditions. Do not conclude solely from temperature, because internal sensors have tolerances and host port faults can affect modules.

**Verification:** Track DOM metrics over time, chassis temperature, speed/FEC, fans, airflow, labels, and module specs. If approved, swap **only the suspect module** with a verified compatible unit, keeping cable and port constant to compare; maintain a rollback plan and monitor long enough to reproduce the prior window. If swapping the module clears heat/alarms, that supports module fault without completely ruling out hardware interaction.

### Scenario C — Shared Power Loss Causing Mass Link Flaps

**Hypothetical description:** At 09:30, six uplinks on the same line card drop simultaneously; switch logs show PSU input failure with normal temperature. The UPS logs an input event in the same window; after a few seconds uplinks return and routing adjacencies recover.

**Reasoning:** The links share hardware/power, giving far stronger correlation than "six fiber cords failed simultaneously." Verify whether the PSU actually lost input at that moment, or if PDU events, line card reboots, or firmware resets occurred.

**Verification:** Align timestamps, reboot reasons, uptime, PSU A/B, UPS/PDU telemetry, and dependent network elements. Power/hardware owners remediate power cleanly; confirm stability over an adequate monitoring window with zero rising link transitions and normal application traffic.

### Scenario D — PoE Camera Rebooting When Power Draw Increases

**Hypothetical description:** A camera runs fine during the day, yet repeatedly disconnects at night when IR LEDs engage; the PoE switch logs power overload/denied and camera uptime resets. The switch uplink stays up.

**Reasoning:** Issues may involve power budget, negotiated PoE class, injector/splitter, copper cabling, or PD fault under higher load; camera HTTP timeouts are a downstream symptom.

**Verification:** Inspect allocated/actual port power draw, total switch budget, camera PoE standard, cable/connector condition, and PD logs. When authorized, test on a sufficiently rated PoE port with compatible gear/cabling, changing **one factor**. Never attempt to "force" PoE past limits or ignore power budgets.

## 11. Isolating Root Cause Without Destroying Evidence

With intermittent physical faults, physical interventions can disrupt services. Perform them only in a lab or under authorized change management in production:

| Hypothesis | Controlled Test | Kept Constant | Expected Result if Hypothesis Holds |
| --- | --- | --- | --- |
| Faulty patch cord | Replace **one** compatible patch cord during maintenance | Port, transceiver, config, endpoints | Link transitions/CRC drop; DOM/attenuation improves if related |
| Faulty transceiver | Swap **one** verified standard-compliant module | Cable, port, speed/FEC, opposite end | Alarms/CRC/flaps disappear over observation window |
| Faulty port PHY | Move to an **authorized** equivalent port with matching policy/link config | Planned module/cable, service endpoint | Errors either disappear or follow the port, per hypothesis |
| One-way Rx attenuation | Measure/clean exact fiber/connector per procedure | Transmitter/receiver and other ports | Rx improves, alarms clear, error deltas drop |
| Insufficient PoE budget | Verify class/allocated/actual, test adequate rated power source per plan | PD, firmware, equivalent test load | PD stops rebooting under higher load |
| Unstable PSU/PDU/UPS | Correlate events and recover per electrical plan | Link configs and monitored load | Power alarms clear simultaneously with grouped link flaps |

**Why not change everything at once?** If you swap cable, optic, port, and PSU together and the link recovers, you cannot identify which component failed. Still, "change one variable" must remain practical: moving ports may require config matching, and swapping modules intentionally induces a flap. Document any unavoidable secondary effects caused by the procedure.

### Separating Component Faults from Location/Port Faults

In a lab, when authorized to cross-swap **module A with a known-good compatible module**, build a before/after matrix:

| State | Port 1 | Port 2 | What to Observe |
| --- | --- | --- | --- |
| Before change | Suspect module X, CRC on port 1 | Good module Y, port 2 normal | Baseline for both ports |
| After swapping **one module pair**, keeping other factors per plan | Port 1 + Y | Port 2 + X | Do errors follow X or stay on port 1? |

If errors follow X, suspect module X; if they remain on port 1, suspect the cabling/port or port 1's environment. **However**, swapping modules also alters connector seating, temperature, and contact; treat it as conditional evidence, compare DOM/counters, and avoid placing a suspect module onto a critical production link.

## 12. Monitoring Workflow for Rare, Non-Reproducible Incidents

Intermittent link issues may occur only a few times daily. Instead of checking once and declaring everything normal, configure **authorized passive monitoring**:

1. Collect port up/down events from syslog/event streams with timestamps and device/port IDs, not just GUI screenshots.
2. Sample DOM metrics (Tx/Rx, temperature, voltage, bias) and alarms at an appropriate polling interval; record **measurement time and vantage point**.
3. Compute counter deltas at both ends: CRC/FCS, PCS/FEC, link transitions, and uptime to detect resets.
4. Monitor chassis PSUs, PDU/UPS, PoE power draw/budget, and thermal sensors for relevant hardware.
5. Correlate with service metrics (latency, packet loss from proper probes, TCP failures, HTTP errors) to confirm user impact.
6. Alert on **combined conditions**: repeated link flaps; Rx crossing thresholds of that exact module; rapidly rising CRC/uncorrectable counts; multiple ports dropping together; PoE denied or PSU failure.

**Never copy threshold templates from a different system onto your gear.** For optical power, use the module's warning/alarm specs and span engineering budget; for counters, build baselines by speed, load, and history; for power, use manufacturer limits and operational policies.

When using SNMP/telemetry, metrics like `ifAdminStatus`, `ifOperStatus`, `ifLastChange`, `ifInErrors`, `ifInDiscards`, and vendor counters are useful. `ifOperStatus` changes do not automatically prove a bad cable; corroborate with other evidence layers. If a device loses pre-crash logs upon reboot, rely on centralized logging or UPS/PDU telemetry to fill the gap.

## 13. Sample Incident Record and Handover Checklist

Use this template to avoid unsubstantiated reports like "swapped SFP, fixed":

```text
Incident ID:
Affected scope / service:
Timestamps and time zone:
Physical endpoint A: device / port / module PN-SN / medium:
Physical endpoint B: device / port / module PN-SN / medium:
Cabling path / ODF / patch panels involved:
Admin/oper state on both ends before/after:
Speed / duplex / autoneg / FEC:
Link down/up logs on both ends + event times:
Baseline and delta counters over measurement window:
  link transitions:
  rx CRC/FCS:
  PCS/FEC corrected/uncorrectable:
  input/output discards:
DOM on both ends (if applicable):
  A: Tx, Rx, temp, voltage, bias, thresholds/alarms:
  B: Tx, Rx, temp, voltage, bias, thresholds/alarms:
Power/PSU/UPS/PDU and PoE (if relevant):
Timestamps of reboots/module/line-card resets:
Hypotheses evaluated and supporting/refuting data:
Authorized test / change (single variable) and rollback:
PHY results after change, observation duration:
L2/L3/DNS/TCP/TLS/HTTP checks after remediation:
Remaining unverified limits:
Owner and follow-up steps:
```

## 14. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Distinguishing Cumulative Counters from New Errors

Port A shows `rx_crc_errors = 8,000` at 09:00 and `8,012` at 09:10; over the same period `rx_packets` grows from 3,000,000 to 5,000,000. Port B shows zero CRC growth. Tasks:

1. Compute new CRC errors and the ratio per **received frame during the interval**, assuming consistent non-reset counters.
2. State one hypothesis about error direction and one follow-up check.
3. Name at least two cases where `rx_crc` alone cannot identify the failing component.

**Suggested answer:** CRC delta = **12**; frame delta = **2,000,000**; reference ratio ≈ **6 parts per million frames** per the given counters. A is the **receiving end observing errors**, so inspect the B→A path and end A; do not conclude module B is faulty. Errors may come from cable/connectors, module, PHY, interference, or platform counting differences.

### Exercise 2 — Reading Optical Power by Direction

Suppose both ends of a direct fiber link report (in dBm, illustrative data):

| Metric | End A | End B |
| --- | ---: | ---: |
| Tx | -2.0 | -3.0 |
| Rx | -10.5 | -8.0 |
| Module Rx low warning | -10.0 | -10.0 |
| Module Rx low alarm | -12.0 | -12.0 |

Task: Identify which direction has Rx below low warning and compute apparent loss in each direction.

**Suggested answer:** A's Rx = `-10.5 dBm` is below low warning `-10.0 dBm`, yet above low alarm `-12.0 dBm`. Direction **B→A** has apparent loss `-3.0 - (-10.5) = 7.5 dB`. Direction **A→B** is `-2.0 - (-8.0) = 6.0 dB`. Do not declare the span in/out of spec solely from hypothetical numbers: compare against optical budget, module/fiber type, measurement tolerance, and error events.

### Exercise 3 — Multiple Ports Flapping Together

Within 2 seconds, 12 ports on one switch drop and recover, while the switch logs a PSU alarm and several PoE cameras reboot. What do you collect first?

**Suggested answer:** Power logs from switch/UPS/PDU, reboot/line-card reset reasons, uptime, port mapping across PSU/PoE domains, and synchronized timestamps. Keep power/chassis as the working hypothesis, yet do not declare a PSU faulty before reviewing actual logs and event sequence.

### Exercise 4 — Separating Link Loss from HTTP Timeout

An API times out on a laptop, yet switch port and NIC show zero flaps and zero CRC/FEC growth during the outage. The laptop's DNS resolver returns `SERVFAIL`. What is your next step?

**Suggested answer:** Prioritize resolver/DNS, VPN/split DNS, and DNS query paths; **do not rush to replace fiber cables**. Still note counter limitations if telemetry granularity is uncertain.

### Exercise 5 — PoE Scenario

An AP randomly reboots when transmitting at high power; switch `power denied` increments while the switch uplink remains steady. Describe a controlled verification test and two things to avoid.

**Suggested answer:** Check allocated/actual power, total budget, supported PoE standard, AP logs, and cabling quality; if authorized, test with a compliant power port/source under equivalent settings. Avoid forcing PoE past limits or swapping AP, cable, injector, and port all at once.

## 15. Completion Criteria for a Link-Flap Investigation

A thorough investigation must answer:

1. **Did the physical link actually flap?** Which state, from which logs/counters, at what timestamps, on which port, and at which end?
2. **Were errors present while the link remained up?** Which CRC/FCS/PCS/FEC counters incremented during the exact window and on which receive direction?
3. **Were optical conditions abnormal?** How do Tx/Rx/temperature/voltage/bias on **both ends** compare against module thresholds, and which optical direction is implicated?
4. **Is power a shared root cause?** Are there PSU/UPS/PoE/thermal events matching the timeline and port scope?
5. **Which hypothesis was tested?** How many variables changed, what were before/after metrics, was observation long enough for intermittent faults, and what is the rollback plan?
6. **Have users actually recovered?** Do L2/IP/DNS/TCP/TLS/HTTP probes from the same vantage point and conditions succeed stably?

A valid conclusion may simply be **"port A logged link flaps, Rx optical alarm in direction B→A, and rising CRC; the specific fault lies in this direction's optical path or hardware, not yet isolated between connector and module"** when optical meters or swaps have not yet run. Recording it this way guides the next action; labeling a module "bad" without evidence can lead to swapping the wrong part and recurring outages.

In **NETWORK_TROUBLESHOOTING**, diagnostic rigor is built from these steps: **define scope → align two-end timeline → check PHY/DOM/counters/power → verify under control → re-verify the service**. That turns "the link keeps bouncing" into a measurable, isolatable, and safely resolvable problem.
