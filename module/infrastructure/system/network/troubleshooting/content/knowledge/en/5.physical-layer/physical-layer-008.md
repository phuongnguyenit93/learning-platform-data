# Controlled Cable or Port Swaps and Before/After Counter Comparisons

An intermittent network path can cause user timeouts, slow file transfers, or frequent TCP retransmissions. Yet those symptoms **are not enough to conclude a faulty cable or switch port**: the cause might also be queue congestion, VLAN configuration, NIC faults, routing, firewalls, or the application itself. A sound way to test a physical link is collecting **interface counters before making a change**, changing only **one element**—a cable or a port—and comparing error generation rates under equivalent conditions.

This lesson belongs to the **Physical Layer** chapter of the **NETWORK_TROUBLESHOOTING** module. The consistent methodology is defining symptoms, impact scope, and packet path; checking DNS, IP, routing, TCP, TLS, and HTTP as needed; and combining tools, logs, and port telemetry to **isolate root cause with evidence** rather than altering configurations or hardware by guesswork.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Describe every component of a physical link, from NIC, patch cord, wall jack/patch panel to transceiver and switch port.
2. Recognize key counters: link flaps, FCS/CRC, symbol/code errors, alignment, input/output errors, discards, collisions, drops, and optical parameters.
3. Capture snapshots containing **timestamp, interface identity, measurement units, and observation window**, computing deltas and normalizing by packet count/time to avoid false conclusions from cumulative counters.
4. Design a controlled swap of **one cable** or **one port** with verification controls, rollback conditions, and documented configuration parity.
5. Interpret before/after results alongside counters on **both ends of the link**, distinguishing signal faults from congestion or upper-layer issues.
6. Write incident reports with measurements and recovery verification matching the load, timing, and previously affected user groups.

## 2. Seeing the True Scope of a Physical Link

### 2.1. "A Cable" in Production Is Often an Entire Chain

For copper Ethernet across a building, the physical path may look like:

~~~text
Host NIC
  |
Workstation patch cord
  |
Wall jack / keystone
  |
In-wall horizontal cable / bundle
  |
Patch panel
  |
Closet patch cord
  |
Switch port
~~~

For fiber optics:

~~~text
Switch A -- Transceiver A -- Patch/trunk fiber -- Transceiver B -- Switch B
~~~

Consequently:

- Replacing **the closet patch cord** tests only one segment. If the fault sits in the in-wall run, patch panel, termination, or NIC, errors may persist.
- "Swapping ports" can simultaneously change **PHY/ASIC, optical module, port config, cabling path, or termination points** if uncontrolled. The more variables changed together, the harder root-cause attribution becomes.
- A switch port's counters see **the link segment adjacent to it**. If two devices communicate across multiple switches, separate each hop; counters on the final port do not evaluate every intermediate link.
- An application traverses multiple links; physical-link investigation is just one part of the path from physical layer through DNS/IP/routing/TCP/TLS/HTTP.

### 2.2. Selecting the Right Link to Measure

Suppose `client-01` plugs into switch `SW-A`, interface `Gi1/0/12`, while the server sits on another network. If only `client-01` has issues and the switch sees rising FCS on `Gi1/0/12`, you have a **lead** to inspect the `client–SW-A` link. If multiple hosts across different ports fail together with zero FCS growth, look toward uplinks, congestion, power, routing, or shared services.

Build a compact map before intervening:

| Field | Illustrative Value | Where to Verify |
| --- | --- | --- |
| Host / NIC | `client-01 / eno1` | Host inventory, `ip link`, LLDP if present |
| Switch / port | `SW-A / Gi1/0/12` | LLDP/CDP, MAC table, cable/rack labels |
| Link endpoints | Copper NIC ↔ copper switch | Devices, cable labels, patch diagram |
| Speed/duplex | 1 Gbit/s, full-duplex, auto-negotiation | Status at both ends |
| VLAN and policies | Access VLAN 120, 802.1X | Running configuration / admin access |
| Normal traffic load | 20–80 Mbit/s | Interface telemetry |
| Error symptoms | Rising RX FCS and link flaps | Counters, syslog/kernel logs |
| Timestamp | `2026-12-08T02:00:00Z` | Synchronized clocks |

`Gi1/0/12` is a common switch port naming example, not a universal name across all hardware. Confirm the **exact physical port** via LLDP, MAC tables, and physical labels; moving the wrong port belonging to another system can cause a new outage.

## 3. Understanding Counters Before Reading Numbers

Counters on NICs/switches are typically **cumulative since the last counter reset or device boot**, not errors from the current minute. Names, definitions, and counting points vary by OS, NIC driver, switch model, and vendor. Always check device documentation when interpreting a specific metric.

| Metric Group | Indicator | Possible Suggestion | What Not to Infer |
| --- | --- | --- | --- |
| **Link state / flaps** | `up/down`, link transitions, carrier lost | Physical interruptions, power, transceiver, autoneg, device restarts | Does not automatically identify which cable or port failed |
| **FCS/CRC errors** | Received frames with invalid frame check sequence | Physical signal fault, connectors, PHY, noise, duplex (in relevant contexts) | Do not conclude "bad cable" immediately from CRC growth |
| **Symbol/code/PCS errors** | Invalid line code or symbols | Link quality, optics, PHY/transceiver | Meaning and visibility depend on speed/driver |
| **Alignment / frame errors** | Malformed frames in certain modes | Signal/duplex errors on legacy tech, abnormal framing | Do not assume every full-duplex NIC exposes this counter |
| **Input errors / rx_errors** | Aggregate receive errors per device definition | Receive-path/adapter issue | May include multiple sub-groups; avoid double-counting with CRC |
| **Output errors / tx_errors** | Transmit errors from the port side | NIC/PHY/driver, failed frame transmission | Does not equate to receive-side CRC errors |
| **Discards / drops** | Frames dropped without necessarily having bit errors | Queue congestion, buffer shortage, policer, storm control, policy | Do not assume cabling is at fault |
| **Collisions / late collisions** | Collisions (legacy half-duplex environments) | Duplex mismatch or half-duplex link | On modern switched full-duplex Ethernet, collisions are not normal operation |
| **Overrun / missed packets** | Receiver cannot keep up with incoming rate | Driver, queue/ring, CPU, or NIC saturation | Does not prove cable attenuation |
| **Optical DOM** | Rx/Tx power, temperature, voltage, bias current | Optical power margins, transceiver, or fiber/connectors | No single dBm threshold applies across all optics |

**FCS/CRC errors are detected on receive:** a corrupted frame is normally flagged at the **receiver**. Thus if `SW-A` shows rising `input CRC`, inspect transmission **from the peer toward SW-A**, including the transmitter, cable/connectors, and SW-A's receiver. Do not assert the transmitter is broken; either end or the medium can introduce errors.

**Discards differ from errors:** `ifInDiscards` can rise due to insufficient buffers or filtering policies while `ifInErrors` stays flat. In that case, swapping cables is rarely a priority hypothesis. Conversely, rising FCS alongside link flaps at low traffic aligns far better with a signal/link fault.

**Counters may overlap:** `rx_errors`, `input errors`, and `CRC` can overlap depending on vendor reporting. Never sum them all into "total errors" and claim triple the error rate; compare the same single metric consistently before and after.

## 4. Building Proper Before/After Measurements

### 4.1. Collecting a Context-Rich Snapshot

Every snapshot should include:

- Time-zoned timestamp, e.g., UTC ISO 8601; synchronize clocks across host, switch, NMS, and logs.
- Device, interface name, VLAN/LAG membership, speed, duplex, autoneg, link status, and interface uptime.
- **RX/TX packets**, RX/TX bytes, CRC/FCS, input/output errors, discards, and flaps at **both ends**.
- Bandwidth, packets/s, queue drops, CPU if available; add optical Rx/Tx power for fiber ports.
- Driver/firmware versions, optical modules, config changes, syslog, and PoE/LACP/STP events if relevant.
- User-observed errors: end-to-end packet loss, TCP retransmissions, operation duration, application error codes.

Never compare one **pre-change snapshot** against one **post-change snapshot** and say "errors dropped" simply because the later total is smaller: the new port may have unaccumulated counters or the port may have just reset.

### 4.2. Measuring Deltas Within Each Window

For the same monotonically increasing counter between two non-reset readings:

`delta_errors = errors(t1) - errors(t0)`

`delta_packets = rx_packets(t1) - rx_packets(t0)`

`error_rate_ppm = delta_errors / delta_packets × 1,000,000`

`errors_per_minute = delta_errors / window_minutes`

Here `ppm` is errored frames per million **received** frames; ensure numerator and denominator share direction and compatible definitions (e.g., RX FCS over RX frames). Under low traffic, small sample sizes create volatile ratios; include raw counts so readers can judge volume.

Hypothetical example on **the same link** across two 15-minute windows under comparable traffic:

| Metric | Before Change (15 min) | After Change (15 min) |
| --- | ---: | ---: |
| RX frames in window | 1,200,000 | 1,300,000 |
| New FCS errors | 960 | 4 |
| FCS per million RX frames | 800 ppm | ~3.08 ppm |
| FCS errors/minute | 64 | ~0.27 |
| Link flaps in window | 3 | 0 |
| Average RX load | ~45 Mbit/s | ~48 Mbit/s |

Calculation:

~~~text
Before: 960 / 1,200,000 × 1,000,000 = 800 ppm
After:    4 / 1,300,000 × 1,000,000 ≈ 3.08 ppm
Relative reduction ≈ (800 - 3.08) / 800 × 100% ≈ 99.62%
~~~

**Proper interpretation:** In this hypothetical example, FCS errors dropped sharply under nearly identical load. This **supports** the hypothesis that the replaced component was involved. To confirm remediation, monitor across a sufficient window, check link flaps, other metrics, and user experience. If the fault previously occurred twice a day, 15 minutes does not prove it is eliminated.

### 4.3. Common Data Pitfalls

1. **Counter resets or wraparound.** Moving ports, rebooting switches, restarting drivers, or clearing counters can shrink totals; a negative `errors(t1) - errors(t0)` represents **mismatched epochs**, not "negative errors." Record uptime, `ifCounterDiscontinuityTime` if available, and establish a fresh baseline after resets.
2. **Mismatched traffic load across windows.** Measuring before at 90% utilization and after with near-zero traffic makes absolute error drops unconvincing. Compare packets/s, Mbps, traffic profile, and ppm; if errors depend on load, re-test at comparable load within authorized bounds.
3. **Differing counter granularity/update intervals.** Five-minute NMS polling vs. instant CLI reads can skew timestamps; pick sufficiently long windows and stick to consistent metric sources or note discrepancies.
4. **Different ports do not share history.** When moving from port A to port B, never subtract A's cumulative FCS from B's. Measure separate `deltas` on each port before/after and preserve port identities.
5. **Error counters live on the receive side.** Some errors show only on the switch, not the peer NIC; check RX on both ends and map the failing transmission direction.
6. **Do not add overlapping counters.** `ifInErrors` and specific CRC counters may overlap; never add them into an unsupported denominator or error total.
7. **Do not equate every counter with physical damage.** Congestion and policy drops still require queue/buffer analysis and are not solved by replacing cables.

If reliable RX frame counts are missing, compare at least **errors/minute at comparable load** and note the limitation. Never divide by 0 packets; without sufficient traffic, data is inconclusive.

## 5. Practical Measurement Tools on Host and Switch

Commands are illustrative; use on authorized devices and check exact syntax for OS, driver, and firmware. Read-only/monitoring commands are not configuration changes. Before physical intervention, confirm exact interfaces to avoid dropping unrelated links.

### 5.1. Linux: Status, Speed, Counters, Logs

~~~bash
# View interfaces and addresses; confirm actual names.
ip -br link

# General RX/TX counters for the interface (e.g., eno1).
ip -s link show dev eno1

# Link info, speed, duplex, and autoneg if supported by driver.
ethtool eno1

# Granular counters; field names depend on NIC/driver.
ethtool -S eno1

# Kernel logs in the target time window (OS- and privilege-dependent).
journalctl -k --since '2026-12-08 08:00:00' \
  --until '2026-12-08 09:00:00'
~~~

Common `ethtool -S` items: `rx_crc_errors`, `rx_errors`, `rx_dropped`, `tx_errors`, `rx_missed_errors`, `link_down_events`. Names are not uniform across drivers; some NICs report per-queue or separate aggregate counters. Not seeing a field **does not prove zero errors**.

`ip -s link` provides RX/TX bytes, packets, errors, and drops. `ethtool eno1` checks link detected, supported/advertised modes, speed, and duplex. If 1 Gbit/s full duplex negotiates down to 100 Mbit/s, record cabling/port state, autoneg, and logs; never manually force `speed`/`duplex` as a default troubleshooting step, as it can introduce mismatch and worsen outages.

If fiber is suspected and the driver supports reading EEPROM/DOM:

~~~bash
ethtool -m enp2s0
~~~

Evaluate optical power against exact transceiver specifications (wavelength, fiber type, reach, alarm thresholds). Never use `-10 dBm` as a universal benchmark. Multimode, single-mode, and different optics have different link budgets.

### 5.2. Switch: Locating the Right Port and Relevant Counters

Examples in **Cisco IOS-style syntax**, adjust to actual hardware:

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 counters errors
show logging
show interfaces description
show lldp neighbors detail
~~~

On some platforms, equivalent commands or counters have different names; when transceiver diagnostics exist, read Rx/Tx optical power and alarm states for that exact module. Cross-check LAG ports, VLANs, LLDP neighbors, and link transitions in syslog.

Special observations:

- Rising `CRC/input errors` on the switch in the **RX direction from the host**.
- Rising `output drops` while FCS remains flat: points to queue congestion or QoS; inspect queue/utilization data before blaming cabling.
- Rising `interface resets/carrier transitions`: check occurrence times and logs at both ends.
- `late collisions` on legacy half-duplex tech: check autoneg/duplex mismatch. Normal full-duplex does not use collision detection.
- `link down` coinciding with PoE power cycling or device restarts: investigate power and remote hardware as well.

**Avoid arbitrarily running counter-clear commands** (such as `clear counters`) just to measure "more easily": doing so disrupts NMS telemetry and other investigators. Prefer saving t0/t1 snapshots and computing deltas. If policy permits clearing counters, document exact timestamp and impact beforehand.

### 5.3. NMS/SNMP and Long-Term Monitoring

An NMS can collect:

- `ifOperStatus`, state transitions, and interface speed;
- `ifInErrors`, `ifOutErrors`, `ifInDiscards`, `ifOutDiscards`;
- `ifHCInOctets`, `ifHCOutOctets`, and appropriate packet counters to normalize load;
- Ethernet-specific counters such as FCS/physical coding errors when exposed via MIB/telemetry.

Prefer 64-bit high-capacity counters for high-throughput links and watch for **counter discontinuities**. Slow polling can miss short bursts; correlate syslog/events and high-resolution metrics when needed.

Note that `ifInErrors` counts errored packets per interface definition whereas `ifHCInOctets` counts bytes: never divide "errors/bytes" and call it "errors per million frames." Match packet/frame counters in the same direction or state units explicitly.

## 6. Designing a Controlled Cable Swap

Replacing a cable is a rational test when evidence points to link quality such as CRC/FCS, symbol errors, or link flaps. The goal is testing **the cable/connectors within the swapped segment** while preserving equivalent configurations and endpoints.

### 6.1. Pre-Change: Preparation and Baseline

1. **Confirm the target.** Use labels, LLDP, MAC/port maps, and photos/diagrams to verify the exact patch cord. Never rely solely on cable color or rack position.
2. **Document impact.** Dropping link can interrupt TCP sessions, VoIP, PoE, storage, LAG, or critical systems; select an authorized window, notify stakeholders, and prepare rollback.
3. **Verify replacement cable.** Use the proper standard for the application: Category/length compatible with copper Ethernet speed; for fiber, matching fiber type, connector, polish, reach, and module specs. A "new" cable does not automatically mean "known good"; use properly tested/certified cords.
4. **Record current state.** Port IDs at both ends; speed, duplex, autoneg, optical levels (if fiber), VLAN/LACP/PoE status, counters, and logs; mark baseline start/end timestamps.
5. **Take at least two snapshots.** Sample `t0` and `t1` far enough apart to capture errors under representative traffic. Compute error deltas, RX packets, flaps, packet loss, and app behavior.
6. **Set abort/rollback criteria.** For example, link failing to come up within max allowed time, LACP/STP failing to converge, VLAN/802.1X/PoE failures, unexpected packet loss, or failed health checks.

### 6.2. Execution: Swap Only the Intended Cable Segment

- Keep **host/NIC, both ports, SFPs/transceivers, and configuration** constant; unplug only the old cord and plug in the verified compatible cord where topology allows.
- Never replace a cable, move switch ports, and change VLANs at once; doing so prevents isolating which variable helped.
- For fiber, follow connector cleaning procedures, verify polarity, and confirm optics specs. **Never look directly into live fiber ends or optical transceivers**; manage ESD/dust caps and bend radius properly.
- For copper with PoE, remember unplugging reboots powered endpoints. Link up is insufficient: confirm the powered device boots and restores services.
- Log exact unplug/plug times, link down/up, convergence duration, and any alerts. If the wrong cable was pulled or health checks fail, roll back per plan.

### 6.3. Post-Change: Re-Measure an Equivalent Window

Once the link stabilizes:

1. Capture a new snapshot `t2`—the **post-change baseline**. If counters reset during link down/up, note the epoch boundary.
2. Observe through `t3` over a duration and traffic profile as close to baseline as possible.
3. Compute `FCS_delta_after`, `RX_frames_delta_after`, `FCS_ppm_after`, and `flaps_after`.
4. Compare logs, ping/TCP retransmissions, throughput, and application transactions from the **previously affected source**.
5. If errors only surface under load, observe under appropriate safe/authorized load levels. Avoid blasting unscheduled heavy traffic in production.
6. Monitor longer if the failure is periodic or intermittent.

**Reportable conclusion:** "RX FCS on port X fell from 800 ppm to 3 ppm with zero flaps over a 15-minute window under comparable load after swapping the patch cord between the same two ports." This is evidence of **improvement following cable replacement**; proving absolute root cause still requires considering remaining path segments, extended monitoring, and additional tests.

## 7. Designing a Controlled Port Move

Moving to a spare port tests the hypothesis of a **port/PHY or port-bound config issue**, though it easily introduces confounding variables. Port moves require verifying more equivalence conditions than swapping patch cords.

### 7.1. Checking Equivalence Before Moving

| Attribute | Old Port | Target Port to Verify |
| --- | --- | --- |
| Media/PHY/speed | Copper/fiber, 1G/10G/25G... | Verified identical technology and capabilities |
| Speed/duplex/autoneg | Active operating values | Matching policy; do not arbitrarily force settings |
| VLAN/trunk | Access VLAN or allowed VLAN list | Exact VLAN and tagging/native VLAN—do not "open extra VLANs for convenience" |
| LAG/MLAG | Yes/no, LACP actor/port key | Matching LAG design, safe convergence |
| STP/edge | PortFast, BPDU Guard, related policies | Verify because moving ports can trigger blocking or err-disable |
| NAC/security | 802.1X, MAB, port-security, DHCP snooping | Matching permissions and identity; never disable security to pass a test |
| QoS/storm control | Trust, shaping, policing, thresholds | Equivalent policy |
| PoE | Class/budget/power role | Adequate power and matching policy |
| MTU | MTU/L2 profile | Equivalent; check jumbo frames if used |
| Counters/history | Save old port baseline | Record historical state and **new port** baseline |

Also confirm **the target port is not serving another device**, does not belong to critical management/HA, and has change authorization. A physically "empty" panel port is not necessarily unused in config.

### 7.2. Change Strictly One Variable per Turn

Strongest experimental design:

- Keep the exact host/NIC, optic type, and cabling unchanged where feasible; move the connection from **switch port A** to **switch port B** with standardized config.
- If physical reach forces changing the patch cord too, explicitly label it a **combined port + patch cord test**; do not credit the port alone if errors vanish.
- Moving from port A + transceiver A to port B + transceiver B is a **port + optic bundle test**. To separate them, plan a cross-swap in an authorized environment.
- Changing VLAN/MTU/duplex on the same port may clear failures **without proving physical port hardware failure**. Record that as a config change, not a port-swap test.

Recommended sequence:

~~~mermaid
flowchart TD
    A["Identify exact link, capture old port baseline"] --> B{"Is new port ready with equivalent config?"}
    B -- "No" --> C["Standardize config per change plan; re-verify"]
    C --> B
    B -- "Yes" --> D["Record t0/t1 and pre-change error rates"]
    D --> E["Move cable/optic per planned variable, log timestamp"]
    E --> F{"Do link, VLAN/LAG, PoE, and services pass health checks?"}
    F -- "No" --> G["Roll back and gather failure logs"]
    F -- "Yes" --> H["Capture new baseline and observe equivalent window"]
    H --> I["Compare deltas: FCS, drops, flaps, RX frames, and app"]
    I --> J["Evaluate hypothesis, continue monitoring"]
~~~

**Operational note:** Moving a port naturally triggers link down/up and brief disruption; treat that as a **test-induced event**, never counting it as spontaneous flapping in the "post-change" window. Separate initial convergence from the steady-state observation window while still documenting actual downtime impact.

### 7.3. Port Moves Are Meaningful Only With Proper Metric Comparison

Suppose port A had 12,500 cumulative FCS errors while port B had only 20 prior to the move. You cannot conclude B is healthier from those two totals. You must:

- For A: capture `A_t0` and `A_t1` while port A carries the failing traffic.
- Post-move/convergence: capture `B_t2` and `B_t3` while B carries **comparable traffic**.
- Compare `delta_FCS_A / delta_RX_A` and `delta_FCS_B / delta_RX_B` in the same units.
- Verify port A now carries zero user traffic and port B actually carries the intended flow (MAC/LLDP and telemetry).
- Check hardware and path differences: does port B sit on a different ASIC, traverse a different cable path, or apply different QoS? Document any differences as limits on conclusions.

If both ports A and B exhibit similar errors under equivalent conditions, suspicion against port A specifically weakens; examine the remote NIC, patch cord, patch panel, power/noise, and any components **shared** across both tests.

## 8. Post-Swap Interpretation Matrix

| Before Change | Single Variable Changed | After Change | Cautious Interpretation and Next Step |
| --- | --- | --- | --- |
| Rising CRC/FCS, flaps | Swap patch cord, keep port | FCS drops sharply, zero flaps under equivalent load | Swapped patch cord/connectors are primary suspect; monitor adequately, test old cord |
| Rising CRC/FCS | Swap patch cord, keep port | FCS does not drop | Patch cord is not the sole cause; check patch panel, permanent link, NIC/PHY, port |
| Rising CRC/FCS | Move port, keep cable/host & equivalent config | FCS drops sharply | Port A/PHY or conditions tied to A may be involved; inspect A's history, logs, diagnostics |
| Rising CRC/FCS | Move port | FCS does not drop | Port A sole fault less likely; check shared components and transmit direction |
| Zero FCS; rising output discards | Swap cable | Drops still rise under high load | Prioritize queues/congestion/QoS/buffers; cable swap proves nothing about congestion |
| Link flaps; low errors | Swap patch cord | Flaps still align with PoE cycling | Inspect power/PoE budget, endpoint reboots, and logs |
| Unidirectional RX CRC | Controlled cable/port swap | Errors shift vantage point or vanish | Compare receivers on both ends, PHY, and counter mapping; do not assume "sender faulty" |
| App unreachable after port move | Port B has different policy | Link stays up | Check VLAN, 802.1X, STP, ACL, DHCP snooping/LAG; link up does not equal reachability |
| Fault used to occur every few hours | Monitored 5 min post-swap | No errors seen | **Insufficient evidence**; extend monitoring across full cycle before closing incident |

**Limited "cross-swap" testing:** In a lab or authorized maintenance window, you can cross-test cables A/B and ports A/B to see **which component the fault follows**. However, cross-swapping across production gear risks disrupting multiple systems. Execute only with approval, clear sequencing, rollback, and awareness of cascading faults; do not treat it as mandatory in live production.

## 9. Copper and Fiber Signals: Special Indicators to Watch

### 9.1. Copper Ethernet

Factors capable of affecting the link:

- Poor RJ45/keystone contact, kinked/broken cable, substandard connectors.
- Wrong cable category or exceeded length/spec for the Ethernet standard in use.
- Electromagnetic interference, routing near power/noise sources, improper grounding/shielding for the design.
- Broken wire pair or wrong pinout, causing down-negotiation to lower speeds or errors under load.
- Faulty NIC or PHY at one end, autoneg incompatibility, or improper forced speed/duplex config.

Different Ethernet standards impose different requirements. Rules like "100 meters" or "Cat6 supports 10 Gbit/s" cannot be applied unconditionally to every cable grade, frequency, and installation environment. Check exact deployment standards and cable certification results.

For troubled copper links, cable diagnostics/TDR can be used if supported by switch/NIC and **authorized**. TDR estimates open/short distance per pair; accuracy depends on cable and device, and some tests require dropping the link. Never run link-disrupting tests without knowing impact.

### 9.2. Fiber Ethernet

Beyond FCS/symbol errors and link flaps, inspect:

- **Rx optical power** at **both ends**, measuring incoming light; **Tx power** at transmitters.
- Module temperature, laser bias current, voltage; alarms/warnings against transceiver thresholds.
- Matching fiber type (single-mode/multimode), wavelength, speed, reach, connector, polarity, and vendor-supported transceiver type.
- Dirty patch cords/ODFs, scratched endfaces, fiber bent tighter than minimum bend radius; span loss vs. optical budget.
- With breakouts or multi-lane optics, faults may affect a single lane; read per-lane telemetry.

Never declare `Rx = -12 dBm` good or bad without knowing the exact optic. Thresholds differ across modules; consult datasheet/DOM alarms and optical link budget. Receive power near the low margin aligns with high attenuation, though CRC errors must still be correlated with counters and logs.

**Safety:** Only trained personnel should handle fiber/optics; never look into live fiber ends, protect against contamination and ESD, and avoid tight bends. Connector cleaning and port moves must follow maintenance procedures.

### 9.3. PoE: Link Drops Caused by Power

A camera, Wi-Fi AP, or IP phone carries both data and power over the same cable. Insufficient PoE budget, fluctuating power, or endpoint reboots can cause repeated link down/up events even with low FCS.

Before replacing cables, inspect `PoE delivered power`, class, faults/overloads, power-deny logs, and remote device reboot timestamps. Swapping cables may improve power contact, yet assign root cause only when proven by electrical/PoE metrics and reproducibility.

## 10. Separating Link Faults from Upper-Layer Issues

Additional checks prevent fixing the wrong layer:

| User Symptom | Physical Metrics to Inspect | Upper-Layer Comparison |
| --- | --- | --- |
| Intermittent web timeouts | CRC/FCS, flaps, link speed, RX drops | DNS resolver, TCP SYN/retransmissions, TLS handshake, HTTP timeouts |
| Ping packet loss | Carrier, errors, congestion drops | ICMP rate limiting; TCP/HTTP probes to actual service |
| Slow file transfers | FCS, link speed/duplex, utilization | TCP RTT/retransmissions, server disk, shaping, congestion |
| Access fails after port move | Link state, errors, LLDP | VLAN/trunk, STP, 802.1X/NAC, routing, DHCP |
| 502/503/504 | Physical errors on links carrying relevant traffic | Gateway/upstream logs, traces, backend saturation |
| Link up yet application fails | Are link counters steady? | IP/gateway, ARP/ND, ACL, TCP, TLS/HTTP |
| Fails only under load | Load-correlated CRC/ppm, queue drops, optics | PPS/RPS/concurrency, buffers, CPU, retransmissions |

Note: successful `ping` does not prove HTTP/HTTPS works, and `ping` timeouts may reflect ICMP blocking. Likewise, an interface showing "UP" means only that the link layer reports active status—it **does not guarantee** valid VLAN, IP, routing, ACLs, or applications.

Useful host-level observation commands:

~~~bash
# View interface counters and related errors in context.
ip -s link show dev eno1

# Determine the IP path the host intends to take toward a real target.
ip route get 198.51.100.25

# Measure TCP/TLS and HTTPS timings.
curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

`198.51.100.0/24` is documentation-reserved IP space and must not be used as a production target. On live systems, choose authorized targets and inspect HTTP status, latency, and business payload. cURL's `time_connect` and `time_appconnect` are cumulative timings and must not be summed together.

If TCP retransmissions climb simultaneously with FCS on a link, both signs are **consistent** with packet loss impacting TCP, yet actual traffic and forward/return paths must still be separated. TCP retransmissions can also arise from congestion, middleboxes, server overload, or return-path loss.

## 11. Three Practice Scenarios

### Scenario A — Faulty Patch Cord Causing Rising CRC

**Hypothetical context:** Operations workstation `ops-01` connects to `SW-A Gi1/0/12`. Users report random SSH drops and rising TCP retransmissions. Other hosts on the same VLAN are mostly unaffected.

**Pre-change (15 minutes):**

| Measurement Point | RX packets | New FCS errors | Link flaps |
| --- | ---: | ---: | ---: |
| SW-A Gi1/0/12 | 1,200,000 | 960 | 3 |
| NIC ops-01 | 1,150,000 | 11 | 3 |

Assessment: The switch receives many corrupted frames from host→switch; the transmission path or involved PHY is suspect. Numbers alone do not pinpoint whether the fault sits in cabling, port, or NIC.

**Action:** Confirm both link ends, keep host, port, and config constant; replace **only the patch cord from patch panel to switch port** with a tested compliant cord. Record the intervention-induced link down/up, then begin the post-change window once link and services stabilize.

**Post-change (15 minutes with comparable traffic):**

| Measurement Point | RX packets | New FCS errors | Spontaneous link flaps |
| --- | ---: | ---: | ---: |
| SW-A Gi1/0/12 | 1,300,000 | 4 | 0 |
| NIC ops-01 | 1,250,000 | 2 | 0 |

Rate at SW-A dropped from **800 ppm** to ~**3.08 ppm**. SSH sessions and TCP traffic remained stable throughout monitoring. This **strongly supports** the hypothesis involving the swapped cord/connector seating, though if the fault previously surfaced only at certain hours, monitoring must span at least the historical failure hours.

**Important note:** If only the switch-side patch cord changed while the permanent link stayed untouched, conclude "the replaced patch cord or connector seating during re-plugging was an involved factor," rather than claiming every cable along the entire path is healthy.

### Scenario B — Port Moved Yet Errors Persist

**Hypothetical context:** A server-to-switch uplink shows continuously rising `rx_crc_errors`. A spare switch port of matching speed/design exists, with VLAN, LACP, MTU, policies, and optics verified equivalent.

**Test:** Engineer captures baselines on port A and host NIC; moves cable to port B during a change window while keeping NIC and compatible media unchanged; re-measures for 20 minutes after LACP/STP settle. No speed/duplex, SFP, or cable changes are added; if physical reach forces any extra change, note the limitation.

**Hypothetical result:** Port A previously showed 250 ppm; port B now shows 245 ppm at nearly identical speeds/packet counts. The server NIC logs corresponding transmitter/link-state errors.

**Analysis:** Data **does not support port A alone as the root cause**. Inspect shared elements: host NIC, cabling/patch panel, optical module (if kept), power/EMI, or span. If port B actually shares the same switch ASIC/line card as A, shared switch hardware is still not ruled out.

**Next step:** Conduct controlled inspection of NIC/driver/PHY and cabling using approved hardware diagnostics. Never declare fixed simply because the new port shows "UP."

### Scenario C — Interface Drops Rising Without CRC

**Hypothetical context:** The application slows during every traffic surge. The switch uplink shows zero CRC/FCS or link flaps, yet `output discards` spike precisely when traffic hits egress capacity.

**Data:** Egress load reaches ~95–100% of port capacity in short bursts; output queue drops climb; TCP retransmissions rise; swapping a patch cord yields no significant change in speed or discards.

**Analysis:** No evidence points directly to cabling faults; data fits **egress/queue/QoS congestion**. Inspect time-series utilization, queues, traffic bursts, uplink sizing, and priority policies. Swapping more cables or bouncing ports repeatedly will disrupt services without resolving the observed cause.

**Validating remediation:** After evidence-backed infrastructure/traffic-policy adjustments, verify drops decrease under equivalent load and app transactions recover; with FCS still at 0, do not classify this as a CRC incident.

## 12. Handover-Ready Cable/Port Swap Record Template

~~~text
INCIDENT:
Ticket ID / owner:
Measurement timestamps, time zone, NTP sync status:
User / application / TCP-layer symptoms:
Blast radius (host, VLAN, subnet, site, uplink path):

LINK:
End A device, interface, address/MAC:
End B device, interface, address/MAC:
Media type (copper/fiber), speed, duplex, autoneg:
VLAN/trunk, LAG, STP, NAC, PoE, and related policies:
Cabling structure: patch cord / patch panel / permanent link / optics:
Photos/labels and physical port verification:

PRE-CHANGE:
Measurement window t0..t1 and duration:
RX packets delta A/B:
FCS/CRC delta A/B:
Input/output errors and discards delta A/B:
FCS ppm and errors/minute:
Link flaps outside intentional actions:
Optical levels / power/temperature if applicable:
Link utilization, pps, queue drops, TCP retransmissions:
Application service status:

PLAN:
Testable hypothesis:
Single variable changed: cable ... / port ...:
Spare material / port and compatibility verification:
Configurations required to remain equivalent:
Impact, maintenance window, rollback, and abort criteria:
Actual intervention timestamps:

POST-CHANGE:
Stabilized window t2..t3, duration, and load level:
RX packets delta on exact port/epoch:
FCS/CRC delta and ppm:
New discards/errors/flaps:
Verified application and TCP/TLS/HTTP path:
Quantitative before/after comparison:
Did counter reset/discontinuity or port change occur?:
Non-equivalent conditions or missing data:

CONCLUSION:
Hypothesis supported / refuted / inconclusive:
Root cause proven or service merely restored:
Continued monitoring duration and ticket closure criteria:
Approver / links to metrics, logs, and change record:
~~~

## 13. Comprehension Check Exercises

### Exercise 1 — Calculating Error Rate per Frame

Over 10 minutes before swapping a cable, a switch receives 500,000 frames and detects 125 CRC errors. Over 10 minutes after swapping, it receives 750,000 frames and detects 6 CRC errors. Calculate CRC per million frames for each phase and interpret.

**Suggested answer:**

~~~text
Before: 125 / 500,000 × 1,000,000 = 250 ppm
After:    6 / 750,000 × 1,000,000 = 8 ppm
Reduction: (250 - 8) / 250 × 100% = 96.8%
~~~

The result supports link improvement following the cable swap; still check load, periodic fault behavior, link flaps, and unchanged components before locking down root cause.

### Exercise 2 — Misleading Cumulative Counters

Port A had `CRC=23,000` before moving to port B, and port B shows `CRC=12` after the move. Can you conclude B is 1,900 times better?

**Suggested answer:** No. Both values are cumulative totals over different durations and traffic volumes. Compute A's delta in the pre-change window and B's delta in the post-change window, normalize by RX frames, and check resets plus config/traffic parity.

### Exercise 3 — Which Metric Points More Toward Physical Layer?

Two links carry identical throughput: link X has `CRC=0`, `output discards=8,000` when egress saturates; link Y has `rx_crc_errors=900`, `link flaps=5` even at low traffic. Which link should test a cable/port swap first?

**Suggested answer:** Y has evidence aligning better with physical link or PHY quality. X prioritizes checking congestion, queues, shaping/QoS, and buffers; both still need verification of measurement points and two-end counters.

### Exercise 4 — Why Not Swap Cable and Move Port Simultaneously?

An engineering team swaps the old cable for a new one **and** moves to a different switch port, and the errors vanish. What failed component can be concluded?

**Suggested answer:** You can only say connectivity improved after a **combined change**; you cannot isolate the effect of cable, connectors, port, optics, or configuration. Separating them requires follow-up single-variable testing where authorized without causing unnecessary disruption.

### Exercise 5 — Link Up Yet Users Lose Network

After moving ports, `ethtool` reports 1 Gbit/s full-duplex and FCS is 0, yet the client fails to get DHCP and API calls fail. What must be checked?

**Suggested answer:** Check VLAN/access/trunk, 802.1X/MAB/NAC, port-security, DHCP snooping, STP, MAC table, LACP, gateway, and IP addressing. An active physical link does not guarantee equivalent logical path or policy.

### Exercise 6 — Abnormal Optical Rx Power

An optical module displays `Rx=-14 dBm`. An operator claims "below -10 dBm means the cable is bad." Comment?

**Suggested answer:** A single threshold cannot apply universally. Check the datasheet and DOM warning/alarm levels for that exact optic, opposite-end Tx, fiber type/core, length, connectors, expected attenuation, FCS errors, and flaps. One isolated Rx reading does not prove root cause.

### Exercise 7 — Concluding After Too Brief a Monitoring Window

A link flaps every 2–3 hours. After replacing a patch cord, a technician watches for 3 minutes, sees zero CRC, and declares the issue resolved. What is missing?

**Suggested answer:** Observation must span long enough to cover the previous failure cycle under comparable load; record frame counts, CRC ppm, link flaps, logs on both ends, and application results. Three error-free minutes may simply be a normal quiet interval.

## 14. Post-Change Acceptance Checklist

Before closing the ticket, verify all items:

- [ ] Exact host, port, and cable segment are documented; strictly one variable changed or simultaneous changes clearly disclosed.
- [ ] Windowed baseline and post-change metrics exist with timestamps, consistent units, matching RX/TX direction, and comparable load.
- [ ] Checked for **counter resets/discontinuities** across link down/up, reboots, or port moves; never directly compared raw cumulative totals across ports.
- [ ] Checked FCS/CRC, input/output errors, drops/discards, link flaps, and where applicable optical/PoE diagnostics **on both ends**.
- [ ] Verified speed/duplex/autoneg, VLAN/trunk/LAG/STP/NAC/PoE, and downtime/convergence impact post-action.
- [ ] Real TCP/TLS/HTTP or business application transactions for the affected user group recovered—not merely checking link "UP."
- [ ] Monitored long enough to catch prior intermittent/load-triggered faults; otherwise documented interim conclusion and ongoing monitoring plan.
- [ ] Rollback plan, before/after logs/counters, and proven vs. unproven root cause recorded in the ticket.

**Core principle:** Swapping a cable or port is **a controlled hypothesis test**, not a default cure-all for every packet-loss symptom. A trustworthy conclusion pinpoints the exact link, error direction, single variable changed, errors per unit of traffic before/after, and real impact on the service.
