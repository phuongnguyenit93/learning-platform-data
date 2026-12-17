# Reading CRC, Receive, Transmit, and Dropped Packet Counters

## Learning Objectives

During network troubleshooting, a switch port may still report **link up, 1 Gbit/s**, yet users experience slow transfers, intermittent connectivity, or TCP retransmissions. Error counters on the NIC and switch port help uncover frame loss or corruption that raw link status alone does not reflect.

This lesson belongs to the **Physical Layer** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to read network interface evidence to isolate fault points and connect observations to IP, routing, DNS, TCP, TLS, and HTTP diagnostic steps rather than replacing cables, disabling NICs, or altering configs by guesswork.

After completing this lesson, you will be able to:

- Distinguish the meanings of **CRC/FCS**, **RX errors**, **TX errors**, **RX drops**, and **TX drops**, even when vendors use different terminology.
- Interpret the **receive/transmit direction** of counters relative to the specific device being observed and avoid summing overlapping counters.
- Calculate **growth rates over time intervals**, place them in context with traffic volume and symptoms, and determine whether counters are actively rising or merely old errors.
- Cross-check both ends of a transmission path, link parameters, NIC/driver, optical modules, FEC, switches, and OS behavior.
- Choose the next verification test and write scoped conclusions without equating every packet drop with a physical cable failure.

> **Principle:** A counter is evidence of conditions observed by a single device over time. It **does not directly name the root cause** and **does not replace** reproducing/testing the actual affected service.

## 1. Getting Counter Direction Right

Suppose server **H** connects to port **S** on a switch:

~~~text
       H (NIC)                          S (switch port)
     ┌──────────┐                    ┌─────────────┐
     │  TX  ────┼──── frame H → S ───►│ RX          │
     │  RX  ◄───┼──── frame S → H ─────┤ TX          │
     └──────────┘     copper/fiber   └─────────────┘
~~~

**RX and TX are always interpreted from the perspective of the device holding the counter:**

- **RX on switch S** measures frames/packets **received by the switch port** from H. CRC/FCS errors in S's RX suggest an issue along **H → S**, involving H's transmitter, cabling/optics, or S's receiving module.
- **RX on host H** measures frames/packets received by H's NIC from S—that is, direction **S → H**.
- **TX errors/drops on H** relate to transmission **from H**. They do not guarantee switch S counted the same errors on RX.
- When traversing intermediate components, identify whether the counter sits on a **physical port**, **logical interface**, **VLAN**, **bond/LAG**, **tunnel**, or **software queue**. Each measures a different scope.

Do not write "switch-side cable is faulty" solely because a switch port shows high CRC: the **transmitting** end, the media path, connectors, and the **receiving** end can all contribute to corrupted frames.

## 2. Definitions and Limitations of Each Counter Group

Exact names depend on OS, driver, ASIC, and switch vendor. The table below describes common meanings and **does not** guarantee every system uses identical aggregation rules.

| Common Counter | What Does It Reflect? | Priority Hypothesis Group | Interpretation Limitations |
| --- | --- | --- | --- |
| **CRC/FCS errors**; `rx_crc_errors` | Received Ethernet frames that failed the FCS/CRC check, if reported by hardware | Noise/poor copper path, connectors, optical modules, TX/RX faults, PHY compatibility, signal issues | Does not pinpoint the exact broken part; many NICs do not pass bad-FCS frames to OS packet captures |
| **RX errors**; `rx_errors` | Aggregate receive error counter as defined by the system | CRC, frame/length errors, overruns, driver/NIC | Often **includes** sub-error buckets; do not add CRC + RX errors together |
| **TX errors**; `tx_errors` | Errors during frame transmission or transmit processing | Carrier, aborted/timeout, hardware/driver, link faults; half-duplex environments may see collisions | Does not imply the receiver sees CRC; inspect sub-counters and logs |
| **RX dropped/discards**; `rx_dropped` | Packets/frames dropped in the receive path for some reason depending on measurement point | Insufficient buffers/rings, filtering policies, unsupported packet types, overload | **Drops do not automatically mean FCS/CRC**; may also reflect expected policy |
| **TX dropped/discards**; `tx_dropped` | Packets dropped in the outbound path at queues, driver, NIC, or device | Queue full, local congestion, QoS/policer, speed mismatch, TX resource exhaustion | Can occur in the transmit path before frames ever hit the wire |
| **RX overrun/missed/no buffer** | Unable to receive/process incoming frames quickly enough or out of receive buffers | RX ring/buffer, CPU/interrupts, driver, burst traffic | Not necessarily caused by cable attenuation; sub-meanings depend on hardware |
| **Frame/alignment/length errors** | Frames with invalid format/length, misalignment, or outside allowed bounds | PHY/duplex on legacy systems, MTU/frame-size config, hardware | Distinguish valid oversized (jumbo) frames from genuinely malformed frames |
| **Carrier, late collisions** | Carrier signal issues or collisions on applicable Ethernet modes | Half duplex/mismatch, PHY, legacy gear | Modern full-duplex Ethernet does not normally use collisions for transmission |
| **FEC corrected/uncorrected** | Bit errors in the forward error correction layer that were corrected or uncorrectable, on FEC-capable links | Optical/PHY signal quality, FEC mode/mismatch | Rising corrected counts **do not equal packet loss**; correlate uncorrected with CRC, symbol errors, link flaps |

### Why Might Numbers Not "Add Up"?

A single received frame with a bad CRC may increment **both** `rx_crc_errors` and `rx_errors`. A packet dropped before reaching the stack may increment discards without incrementing CRC. Drivers may tally counters at the **PHY**, **MAC**, **NIC queues**, or **OS stack**, with differing rules on whether errored frames count toward `rx_packets`.

Therefore:

1. Never calculate "total errors = RX errors + CRC + drops" unless you know they are mutually exclusive.
2. Never directly compare two counters at different layers without knowing their definitions and measurement points.
3. When the same metric has different names across two devices, check driver/vendor documentation before interpreting.
4. A zero counter **does not prove** a completely clean path: hardware or drivers may not expose granular stats, or errors may be occurring on another interface.

## 3. Reading Counters on Linux, Windows, and Switches

### 3.1. Linux: Start from the Interface Carrying Traffic

The commands below are read-only and do not alter configurations. Replace `enp1s0` with the actual NIC, physical interface, or LAG member under investigation.

~~~bash
# Link state and addresses
ip -br link show dev enp1s0

# Basic RX/TX stats; -s -s may show error sub-counters
ip -s -s link show dev enp1s0

# Driver-reported PHY/link state: speed, duplex, auto-negotiation
ethtool enp1s0

# NIC/driver-specific counters; names vary
ethtool -S enp1s0

# Filter lines most likely to be relevant
ethtool -S enp1s0 | grep -Ei 'crc|fcs|error|drop|discard|miss|over|fifo|carrier|fec'

# Standard Linux kernel stats (when sysfs exposes them)
cat /sys/class/net/enp1s0/statistics/rx_errors
cat /sys/class/net/enp1s0/statistics/tx_errors
cat /sys/class/net/enp1s0/statistics/rx_dropped
cat /sys/class/net/enp1s0/statistics/tx_dropped
cat /sys/class/net/enp1s0/statistics/rx_crc_errors
~~~

Standard `/sys/class/net/.../statistics/` metrics are not always populated in full detail by hardware drivers. `ethtool -S` can report per-RX/TX-queue, port-level, PHY, or driver counters; naming is entirely device-dependent. Gather evidence from the **physical port carrying the actual flow** if the host uses bonds, bridges, VLANs, SR-IOV, or virtual interfaces.

When suspecting link flaps, driver resets, or firmware issues:

~~~bash
# Search kernel messages near the user-reported incident time
journalctl -k --since '2026-12-08 09:00:00' | grep -Ei 'link|carrier|reset|firmware|watchdog|timeout'

# Identify driver and firmware (read-only)
ethtool -i enp1s0
~~~

Timestamps in examples are illustrative; use the time and time zone matching the incident. Commands may require appropriate privileges depending on the environment; if `ethtool` is not installed, use available OS tools and monitoring sources.

### 3.2. Windows: Cross-Checking Adapter Statistics and Status

~~~powershell
# Locate the exact adapter and OS-reported link speed
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# Inspect packet/byte, error, and discard counters
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Adapter, driver, and connection properties
Get-NetAdapter -Name "Ethernet" | Format-List *
~~~

The adapter name may be `Ethernet 2`, a Wi-Fi adapter, or a custom name; use `Get-NetAdapter` output to select the right interface. Common properties include `ReceivedPacketErrors`, `OutboundPacketErrors`, `ReceivedDiscardedPackets`, and `OutboundDiscardedPackets`. Depending on NIC/driver, PowerShell may not expose dedicated CRC counters; check NIC vendor utilities, switch/AP telemetry, or monitoring systems.

When an adapter runs inside a VM, **vNIC** counters may reflect only the virtual path; cable, optical module, or switch port errors reside on the **hypervisor pNIC** or physical switch. Do not use clean vNIC stats to rule out faults on the physical uplink.

### 3.3. Switch: Which Port to Read, What Questions to Ask?

On some Cisco IOS/IOS XE devices, examples include:

~~~text
show interfaces GigabitEthernet1/0/24
show interfaces counters errors
~~~

Commands, port naming, and output formats vary by platform. On other platforms, use equivalent commands to inspect **port status, speed/duplex, CRC/FCS, input errors, output errors, input/output drops, discards, link flaps, and optical diagnostics**. Record exact device names, slots/ports, and interface IDs from cabling diagrams or monitoring.

**What to align on the switch:** Over the same time window, compare switch port RX against the connected host's TX, and switch TX against host RX. For LAG/port-channels, inspect **each member**; aggregate interface counters can mask a failing branch.

### 3.4. Optics and High-Speed Links

For optical or high-speed Ethernet links, inspect **DOM/DDM** (optical RX/TX power, temperature, voltage if supported), PHY/PCS errors, **FEC corrected/uncorrected**, loss-of-signal states, and module compatibility. On Linux:

~~~bash
# Only when NIC, driver, and module support EEPROM/DOM reads
ethtool -m enp1s0
~~~

Missing optical readings due to lack of driver support **do not prove** a module is healthy or faulty. Power readings are meaningful only relative to the specific module's specifications, span attenuation, and vendor thresholds. Do not change FEC modes or speeds during production hours simply because corrected counters are rising.

## 4. More Important Than Totals: Growth Rate Within a Time Window

Counters accumulate as long as an interface or device runs. Seeing `CRC=2,400` tells you **nothing about whether** those 2,400 errors occurred in the last minute or accumulated over many months.

Capture two snapshots separated by a fixed interval, such as **5 minutes**, at both ends of the link and align timestamps:

| Switch Port S Counters (RX direction from Host H) | 10:00 | 10:05 | Increase over 5 min |
| --- | ---: | ---: | ---: |
| RX packets | 1,000,000 | 1,400,000 | +400,000 |
| RX errors (total) | 150 | 245 | +95 |
| RX CRC/FCS errors (a subset of RX errors) | 120 | 200 | +80 |
| RX dropped | 20 | 20 | +0 |
| TX packets | 900,000 | 1,230,000 | +330,000 |
| TX dropped | 100 | 640 | +540 |

From this example:

- **CRC increased by 80 frames in 5 minutes**, averaging `80 / 300 = 0.267` errored frames/second.
- Using RX packet delta as a reference denominator gives a CRC ratio of roughly `80 / 400,000 × 100% = 0.02%`. This is a **reference ratio**, since some NICs count valid and errored packets differently; the true denominator of all received frames may not match `RX packets`.
- **TX dropped increased by 540 packets in 5 minutes**, alongside 330,000 additional TX packets; the reference ratio is roughly `0.16%`, though drop location and counting rules must be checked before direct comparison.
- Never add `+95 RX errors` and `+80 CRC` to get `175` errors: CRC may already be **included inside** the 95 RX errors.
- Co-occurrence of CRC and TX drops **does not prove** a single shared cause. Check timing, traffic direction, and logs.

### Formulas and Usage

For a cumulative counter `C`:

~~~text
ΔC = C(t2) − C(t1)
Error rate (errors/s) = ΔC / (t2 − t1 in seconds)
Reference ratio (%) ≈ Δ errors / Δ relevant total frames or packets × 100
~~~

**Note on choosing the denominator:** For receive errors, if a system's `rx_packets` counts only valid frames, using `Δrx_packets + Δerrored_frames` (when known not to double-count) may better approximate total received frames. When driver/ASIC documentation is unclear, label it "reference ratio" and prioritize **absolute increase + traffic load + business impact**.

To avoid faulty conclusions, also check:

1. **Non-incrementing counters**: high historical values do not necessarily explain a current outage.
2. **Different traffic volumes**: 100 errors over 100,000 frames vs. 100 million frames carry very different operational significance.
3. **Interval mismatches**: do not compare a 5-minute window on port A with a 1-hour window on port B.
4. **Resets or wraps**: decreasing numbers may reflect reboots, driver reloads, port resets, cleared counters, or counter bit-width wrap; never treat a negative delta as an error rate.
5. **Bursts**: a 5-minute average can mask a 2-second burst causing timeouts. If monitoring allows, use shorter intervals and inspect peaks/timestamps without overloading polling infrastructure.
6. **Topology changes**: if a cable/module/port was swapped or LAG failed over, separate observations before and after the change.

There is no need to clear counters to obtain fresh measurements. Capturing `t1` and `t2` suffices to compute deltas while preserving diagnostic history.

## 5. Interpreting by Symptom Group

### 5.1. Rising CRC/FCS: Prioritize Receive-Path Signal Checks

In Ethernet, frames use a **Frame Check Sequence (FCS)** so the receiver can detect bit errors within a frame. If a port's CRC/FCS rises steadily while traffic flows, that is evidence that frames arriving at the **receiving port** are corrupted at the link level.

Areas to examine:

- Faulty copper cables, poor terminations, intermittent contact, exceeded length/category specs, or electromagnetic interference.
- Optical modules, dirty/degraded connectors, high attenuation, received optical power outside recommended range, faulty fiber patch cords, or optical/PHY hardware faults.
- Sending or receiving PHY/NIC, related driver/firmware, or speed/duplex incompatibilities where mismatch is possible.
- Link flaps, retrains, or uncorrectable FEC if applicable technologies are in use.

**Observation point dictates investigation direction:** If **switch RX** CRC increases while host RX does not, prioritize the **host TX → switch RX** direction. However, even if host TX errors equal 0, frames can become corrupted after leaving the host; "clean host TX" cannot rule out faults in that direction.

If only one of four LAG members sees rising CRC, identify which traffic hashes onto that member and inspect that specific member's physical path before touching the overall bond configuration.

### 5.2. RX Errors Rising While CRC Does Not

Inspect detailed counters such as `rx_length_errors`, `rx_frame_errors`, `rx_over_errors`, `rx_missed_errors`, or device equivalents. For example:

- **Length/frame**: malformed or out-of-bounds frames at the observation point; check MTU, jumbo frame configuration, actual frame corruption, and ASIC definitions.
- **Overrun/missed/no buffer**: NIC or software cannot keep up with incoming rates; check RX rings, queues, CPU/interrupts, drivers, and bursty traffic.
- **Driver/PHY-specific errors**: consult NIC counter documentation, reset logs, or firmware errors.

"Rising RX errors" **does not independently confirm** a faulty cable. If CRC/FCS is 0 and missed/no-buffer counters climb under high load, receive resource exhaustion is often more plausible.

### 5.3. RX Dropped Rising Without CRC

This typically indicates checking **drop location** and **receive resources**:

- Insufficient NIC ring space at bursts, slow interrupt/CPU processing, kernel backlog, or application not reading fast enough.
- Hardware/software frame filtering or unhandled packet types; some discards may be intended behavior.
- Discrepancies across NIC, driver, kernel, and logical interface counters: systems can record "dropped" at multiple stages with different counting rules.

Focus on **when it increments**: spikes during peak bursts vs. steady growth when idle. Correlate CPU load, per-queue NIC counters, kernel logs, and application metrics. When capturing at the kernel layer, frames dropped by the NIC **before** reaching the kernel will not appear in pcap files.

### 5.4. Rising TX Errors and TX Dropped

**TX errors** may reflect carrier loss, aborted transmissions, timeouts, driver, or PHY issues depending on platform. Check sub-counters and link/reset logs. **TX dropped** can arise in software queues, qdiscs, NIC rings, or switch egress queues when transmit capacity is exceeded, especially during **microbursts**.

On Linux, when inspecting software queue drops:

~~~bash
# Read qdisc statistics on the interface
tc -s qdisc show dev enp1s0
~~~

This command does not necessarily capture drops inside the switch ASIC or NIC hardware. On the switch, inspect **egress queue drops/discards, QoS/policers, port utilization, and uplink/downlink speeds** over time. A 10 Gbit/s RX port forwarding to a 1 Gbit/s egress port can produce congestion drops even with zero CRC on both ports.

**Guidance:** If TX dropped rises during high upload load with zero CRC, inspect congestion/queues first. If TX errors indicate carrier/timeouts accompanied by PHY link flaps, inspect the physical link and driver first.

### 5.5. FEC: Corrected vs. Uncorrected

On optical/high-speed links using **Forward Error Correction (FEC)**, bit errors can be corrected before frames reach the MAC layer.

- **Rising corrected codewords**: the PHY successfully corrected errors within FEC capability. It is a signal-quality indicator, **not automatically packet loss**.
- **Rising uncorrected codewords**: FEC could not repair some error blocks; correlate with CRC/FCS, link flaps, packet loss, and device alarm thresholds.
- Never compare codeword counts 1:1 with packet counts, as codewords and Ethernet frames are different units.

If corrected counts rise rapidly or approach vendor-recommended thresholds, monitor signal quality even before users report issues. Do not apply one fixed "acceptable CRC/FEC" threshold across all speeds, interfaces, and service requirements.

## 6. Connecting with IP, TCP, and HTTP Tools: Avoiding Misattribution

Physical counters ask **where and when frame errors or drops occur**. Higher-layer tools reveal **which sessions or operations are affected**:

| Co-occurring Observations | Helpful Distinguishing Step |
| --- | --- |
| Switch RX CRC rises during file-transfer errors; TCP retransmissions rise simultaneously | Compare timestamps/flow direction, capture at both ends to confirm corrupted direction; target physical checks |
| CRC and errors/drops flat; DNS returns SERVFAIL | Investigate resolver/DNS path; do not assume a bad cable |
| RX missed/dropped rises during high CPU and traffic bursts; zero CRC | Read NIC queues/driver/CPU, compare load and drops; check receive-path saturation |
| Switch egress dropped rises when uplink saturates; clean CRC | Inspect queues, microbursts, rate limits/QoS, traffic, and oversubscription |
| TCP probes connect, TLS certificate fails | Check SNI, SAN, CA, certificate chain, system time; do not treat zero CRC as proof TLS is healthy |
| HTTP 503 after TCP/TLS completes; physical errors flat | Check reverse proxy/backend and request IDs; fault may sit at the application layer |
| Link flaps align with dropped TCP streams, zero CRC | Check carrier/PHY logs, power/module/port, and link state changes; link down can occur without CRC |

**Ping is not a CRC meter.** Ping timeouts can stem from ICMP blocking/rate limiting; successful pings do not rule out intermittent frame errors. Likewise, load-generating throughput tests on production networks can worsen incidents; execute only under approved plans with safe traffic levels.

**Packet captures have limits too:** NICs normally drop Ethernet frames with invalid FCS before passing them to the OS, so host-side tcpdump/Wireshark **may not see** CRC-errored frames. Even when TCP retransmissions appear, they do not prove a physical-layer fault: congestion, filtering, queue drops, or return-path issues can also trigger retransmissions. Correlate NIC stats, switch stats, and captures from independent vantage points.

## 7. Counter-Based Isolation Workflow

Instead of running random commands, follow these steps:

1. **Define symptoms and scope.** Record affected users/apps, URL or IP:port, location, VLAN/path, timestamps, and a healthy control source. Distinguish single host, single port, single branch, or multiple independent points.
2. **Sketch minimal flow direction.** Identify source host, NIC, switch port, uplink/LAG, intermediate hops, and destination. Map **whose RX/TX** corresponds to the failing traffic direction.
3. **Capture initial baseline.** Record real interface name, link state, speed/duplex/FEC (if present), rx_packets, tx_packets, CRC/FCS, RX/TX errors, RX/TX drops, and link-flap logs using a unified time zone.
4. **Take a second measurement during reproduction.** After a defined interval, capture the same metrics at **both ends**; compute deltas and compare against packet/frame growth. If a device rebooted or counters cleared, establish a new baseline and document the discontinuity.
5. **Categorize signals.** CRC/FCS → inspect physical direction; missed/overrun → receive resources; TX drops → queues/egress; link flaps → carrier/PHY; no rising errors → check IP/DNS/TCP/TLS/HTTP and other interfaces.
6. **Verify via a second source.** Correlate switch logs, NIC/driver logs, optics/FEC, telemetry, appropriate packet captures, and a healthy control. Never rely on a single isolated counter.
7. **State hypotheses with boundaries.** Specify device/port/direction, which errors grew over what window, how they relate to symptoms, and what remains unverified.
8. **Propose changes only after gathering evidence.** Inspecting cables, cleaning optical connectors, moving ports, swapping modules, changing speed/FEC, updating drivers, or tuning queues can all disrupt connectivity; apply under operational change control with risk mitigation.

### Diagnostic Branching Diagram

~~~text
Link up yet application slow / losing packets?
       |
       +-- Link flaps / carrier down matching failure timestamps?
       |       +-- Yes → check link, module, port, power, driver
       |
       +-- CRC/FCS rising on port RX?
       |       +-- Yes → check peer TX → port RX; cable/optics/PHY/FEC
       |
       +-- RX errors rising, CRC flat?
       |       +-- Yes → inspect sub-errors: length/frame/overrun/missed/driver
       |
       +-- RX/TX drops rising?
       |       +-- Yes → isolate queue/buffer/policy/egress congestion
       |
       +-- No rising errors on inspected port?
               +-- Check other ports, LAG members, IP/DNS/TCP/
                   TLS/HTTP path, and app logs; do not conclude network is flawless
~~~

## 8. Worked Scenarios

### Scenario A: One Cable Branch Shows Steadily Rising CRC

**Hypothetical context:** Barcode scanner H connects via Ethernet to warehouse switch port S. Users report data synchronization occasionally disconnects. On-call staff gather these metrics:

| Observations from 14:00 to 14:05 | Value |
| --- | --- |
| Switch S: link | Up 1 Gbit/s, full duplex |
| Switch S: RX CRC/FCS | 12 → 322 (**+310**) |
| Switch S: RX errors | 20 → 334 (**+314**) |
| Switch S: TX errors / TX drops | Not incrementing |
| Host H: RX CRC | Not incrementing |
| TCP on H | Rising retransmissions during symptom window |
| Similar port for adjacent host | Zero CRC growth over same window |

**Assessment:** There is evidence of **frame corruption in the H TX → switch S RX direction**, consistent with intermittent disruption symptoms. The exact failing physical component **is not yet isolated**: H's transmitting NIC, connectors, cabling, S's receiving port/module, or environmental factors are all candidates.

**Verification steps:** Check link-flap logs, host/switch error sub-counters, cable/connector condition, and recent events; if an approved cable/port test is performed, re-measure over **comparable traffic and the same time window** before/after to see which change stops CRC growth. Never declare "fixed" simply because the port came back up or a single ping succeeded.

### Scenario B: RX Dropped Rises While CRC Remains Zero

**Hypothetical context:** An event-processing server has a 10 Gbit/s NIC. During peak hours, incoming traffic surges and the application reports losing a portion of UDP messages.

| Counter / Observation | Over 10 minutes |
| --- | --- |
| RX CRC/FCS | +0 |
| RX missed/no buffer | +8,500 |
| RX dropped | +8,600 |
| CPU or processing queues | Spikes coinciding with failure times |
| Link flaps | None recorded |

**Assessment:** Data points toward **insufficient receive processing resources or overly fast bursts**, with no evidence of cable failure. However, verify driver documentation to confirm whether `missed` is included inside `dropped`.

**Verification steps:** Read `ethtool -S` per RX queue, inspect CPU/interrupts/driver, socket receive buffers, and application logs. Conduct controlled measurements to pinpoint which queue saturates; do not blindly enlarge every buffer or replace cables just because "packet loss" was reported.

### Scenario C: Egress Queue Drops on an Uplink Port

**Hypothetical context:** Four servers send data into a switch over 10 Gbit/s ports, yet the outbound uplink is only 1 Gbit/s. On the uplink, **TX dropped spikes during bursts**, while CRC/FCS and RX errors across all ports stay flat.

**Assessment:** **Transmit/egress queue congestion** is the priority hypothesis; this does not require physical frames to suffer CRC errors. Inspect uplink utilization, short-interval byte/packet rates, QoS, policers, and application traffic patterns; identify which traffic classes are dropped. If oversubscription is confirmed, remediation may include bandwidth allocation or burst pacing under change management.

### Scenario D: All Counters Clean Yet HTTPS Still Fails

**Hypothetical context:** NIC and switch show no significant growth in CRC, RX/TX errors, or drops while users access `https://app.example.com`. Browsers report TLS certificate errors; on the same network and target IP, `curl -v` confirms the certificate name mismatches the hostname.

**Assessment:** Focus on **TLS/SNI/certificates**, with no evidence in this test of physical-layer faults. Even so, clean counters do not prove all network branches are healthy; state findings strictly for the measured interface and window. Next steps are checking hostname, certificate, reverse proxy/CDN, and virtual host configuration.

## 9. Incident Handover Note Template

~~~text
Timestamp and time zone: ...
User symptom + verification action: ...
Scope: single host / port / VLAN / site / path / multiple independent points
Traffic flow diagram: host NIC TX ↔ switch port RX, ...
Device, physical interface, speed/duplex, FEC: ...
Data sources: ip/ethtool, PowerShell, switch, monitoring, logs

Snapshot t1: ...
Snapshot t2: ...
Delta RX packets / TX packets: ...
Delta CRC/FCS: ...
Delta RX errors and sub-errors: ...
Delta TX errors and sub-errors: ...
Delta RX/TX dropped/discards: ...
Link flaps / optical RX-TX / FEC: ...
Healthy control point: ...

Co-occurring events (TCP retransmissions, DNS, HTTP, application): ...
Evidence-supported assessment: ...
Limitations: unsupported counters, unmeasured direction, missing logs
Priority hypothesis and next distinguishing test: ...
Owning team and next update timestamp: ...
~~~

When sending reports, avoid attaching customer PII, tokens, cookies, passwords, or packet captures containing sensitive payloads. Retain necessary metrics, timestamps, measurement units, and device context. If verification requires touching production ports, prepare a change plan with clear before/after evaluation criteria.

## 10. Self-Check Questions

**Question 1.** A switch shows `CRC = 3,500`, yet that number does not change over 30 minutes of application errors. Can you conclude the cable is faulty?

**Suggested answer:** Not yet. It may be old errors; check growth rate on that exact port during the window, link-flap logs, flow direction, and other sources. If no signs of current link errors appear, investigate the layers matching the symptoms.

**Question 2.** RX errors grew by 120 and RX CRC grew by 100 in the same minute. Can you report "220 errored packets"?

**Suggested answer:** No. CRC may be a subset of RX errors; verify definitions before summing. You may state "RX errors +120, including CRC +100 per device statistics" if counter definitions confirm an inclusive relationship.

**Question 3.** Switch RX CRC is increasing while server RX CRC is flat. Which direction do you investigate first?

**Suggested answer:** The **server transmit → switch receive** direction, with candidates including the transmitting NIC, cable/module, connectors, and receiving switch port. Correlate logs/metrics on both ends and re-measure after a controlled verification test.

**Question 4.** TX dropped increases on an uplink when traffic surges, while CRC/FCS equals 0. Should you replace the cable first?

**Suggested answer:** There is no evidence prioritizing cable replacement. Check congestion, egress queues/QoS, port utilization, bursts, and ingress vs. egress speeds.

**Question 5.** FEC corrected counts rise while FEC uncorrected and CRC remain 0. Can corrected counts be treated as packet loss?

**Suggested answer:** No. Corrected counts represent bit/codeword errors repaired within FEC capability and do not map 1:1 to lost packets. Track the trend and compare against vendor thresholds, uncorrected counts, CRC, optical quality, and actual symptoms.

**End-of-lesson exercise:** Select an authorized link, identify both ends and traffic direction; capture RX/TX/CRC/dropped counters on the **exact interface** twice over the same interval. Calculate the deltas, record a control point, pick at least one testable hypothesis, and design **one distinguishing test** without disrupting production. Your conclusion must clearly state **observed evidence**, **unverified factors**, and **why you chose the next step**.
