# Assessing Signal Strength, Signal-to-Noise Ratio, and Link Quality

"Full bars" Wi-Fi can still be slow, drop connections, or fail to open applications. Conversely, a machine reporting an average signal can still run stably when the radio environment has low interference and bandwidth demand is low. To diagnose accurately, you need to distinguish **received signal level**, **signal relative to noise**, **channel contention level**, **retransmission errors**, and **actual service quality**. Each measurement answers a different question.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is to practice a workflow of identifying symptoms and impact scope, then checking the radio layer, IP, DNS, TCP, TLS, and HTTP to isolate the root cause using evidence rather than changing channels or increasing transmit power by guesswork.

After this lesson, you can:

- Interpret RSSI/received power level, noise floor, SNR, channel utilization, PHY rate, packet retries, and roaming.
- Calculate SNR in the correct dB unit and understand why looking only at RSSI or signal bar count is insufficient.
- Collect the same set of metrics over time from the client, access point (AP), and a control endpoint.
- Distinguish weak signal from interference, airtime congestion, uplink issues, roaming, and IP/DNS/TCP/TLS/HTTP failures.
- Design a reproducible test, write a bounded conclusion, and verify effectiveness after remediation.

> **Principle:** A single RSSI or SNR value is evidence of reception conditions at **one point in time, in one direction, and on one device**. Diagnosing Wi-Fi quality must correlate that value with packet delivery results and service experience during the same time window.

## 1. Path Model and Wi-Fi Failure Scope

An HTTPS request over Wi-Fi typically traverses the following boundaries:

```text
Application on laptop
    │  DNS, TCP/TLS, HTTP
    ▼
Client Wi-Fi adapter
    │  Radio: RSSI, SNR, MCS, retransmission, airtime, roaming
    ▼
Access Point (AP) / radio
    │  Ethernet uplink or wireless backhaul (architecture-dependent)
    ▼
Switch / gateway / DHCP / DNS / firewall / VPN
    │
    ▼
Internal service or Internet
```

A "lost Wi-Fi" symptom can belong to different stages:

| Symptom | Area to inspect first | Example hypotheses |
|---|---|---|
| Machine does not see expected SSID | Radio signal, scan, band/channel, transmitter | Client does not support the band/channel; AP stopped broadcasting or is out of coverage |
| Sees SSID but cannot connect | Association, authentication, security | Wrong credentials, 802.1X/RADIUS, incompatible WPA/PMF requirements |
| Connected to Wi-Fi but has no valid IP | DHCP, VLAN, addressing, and gateway | DHCP pool exhausted, broken relay, incorrect VLAN assignment |
| Has IP/gateway, gateway ping works intermittently | Radio link, airtime, AP/uplink | Weak RSSI, interference, high retries, overloaded AP, or failing uplink |
| Wi-Fi and gateway access are good but DNS fails | DNS resolver and path to resolver | DNS timeout or split DNS over VPN |
| TCP connects but HTTPS reports an error | TLS/HTTP/application | Certificate, proxy, authentication, or upstream error |

**Do not blame Wi-Fi just because the machine is using Wi-Fi.** First determine the scope: one machine or many, one SSID or all SSIDs, one AP/BSSID or many APs, one band or all, moving or stationary, peak-hour only or continuous. Use an Ethernet-connected machine on the same network as a control if deployment conditions permit.

## 2. Properly Understanding RSSI, dBm, Noise Floor, and SNR

### 2.1. Received Signal Power and RSSI

`RSSI` (*Received Signal Strength Indicator*) is the received signal level indicator of a radio device. In practice, many tools display `signal: -65 dBm` to represent received power; some APIs return **driver-specific RSSI scales** or an unstandardized "Signal" percentage. Therefore, you must record the tool name and unit before comparing.

`dBm` is a logarithmic unit of power referenced to 1 mW:

```text
P(dBm) = 10 × log10(P(mW) / 1 mW)
P(mW)  = 10^(P(dBm)/10)
```

For typical Wi-Fi signals, values are usually negative numbers:

- `-50 dBm` is stronger than `-60 dBm`.
- `-60 dBm` is stronger than `-70 dBm`.
- A **10 dB** difference corresponds to a **10x** power ratio, but does **not** mean Wi-Fi speed increases 10x.
- When a device shows "75% signal", you cannot convert it directly to `-65 dBm` using a single universal formula across all vendors.

A simple rule of thumb: for negative numbers, **the closer the value is to 0 dBm, the higher the received signal power**. However, stronger does not necessarily mean better if the channel is congested or many frames must be retransmitted.

### 2.2. What Is Noise Floor?

**Noise floor** is the background power level estimated by the radio/driver in the observed band/channel. It is affected by thermal noise, other radio devices, and chipset measurement mechanisms. For example, a driver reports `noise: -92 dBm` or `-88 dBm`.

- `-92 dBm` is a lower (quieter) noise floor than `-82 dBm` if the two measurements are comparable.
- Not all clients/drivers report noise floor, and different devices may compute it differently.
- **Contention-causing interference does not always raise the noise floor**: a neighboring Wi-Fi network transmitting valid frames can keep the channel busy via CSMA/CA even if the noise reading barely changes.

Therefore, you must also measure **channel utilization/airtime busy** and **retries**, especially when RSSI/SNR still look good.

### 2.3. SNR: Signal-to-Noise Ratio

`SNR` (*Signal-to-Noise Ratio*) is the ratio of desired signal power to noise power. When **both are expressed in dBm** using the same measurement method, the difference is a value in dB:

```text
SNR (dB) = signal power (dBm) - noise power (dBm)
```

**Example 1:**

```text
Signal = -62 dBm
Noise  = -92 dBm
SNR    = -62 - (-92) = 30 dB
```

**Example 2:**

```text
Signal = -67 dBm
Noise  = -83 dBm
SNR    = -67 - (-83) = 16 dB
```

The two machines have fairly close RSSI values, but the second machine has a much higher noise floor, resulting in a lower SNR. Under comparable conditions and radios, lower SNR reduces the ability to sustain higher-order modulation, easily lowering PHY rate or increasing retries.

**Technical notes:**

1. `dBm` measures absolute power relative to 1 mW; `dB` expresses a ratio. Do not write "SNR = 30 dBm".
2. The subtraction formula for two dBm numbers is valid only when signal and noise data are compatible power quantities. Never subtract "-92 dBm noise" from "80% signal".
3. Some AP dashboards display `SNR` already computed by the driver; prefer that figure when its definition is clear, rather than subtracting a client-measured RSSI from noise measured at a different AP.
4. `SINR` is the ratio of signal to total noise **and interference**; it is not strictly synonymous with SNR. Devices may use different display labels, so check the metric documentation for the system in use.

### 2.4. Reference Thresholds: Use for Triage, Not as Absolute Standards

The benchmarks below are **rules of thumb for prioritizing checks**, not guaranteed thresholds for every Wi-Fi standard, client, AP, band, traffic type, and environment.

| Metric | Reference value | Cautious interpretation |
|---|---|---|
| RSSI around `-50` to `-60 dBm` | Relatively strong received signal | Channel congestion, packet loss, or uplink errors can still occur |
| RSSI around `-65 dBm` | Common design target in many environments needing voice/latency-sensitive apps | Must measure SNR, retries, throughput, and actual demand |
| RSSI around `-70` to `-75 dBm` | Begins requiring attention when apps demand high stability | Some low-throughput apps still function well |
| RSSI weaker than around `-80 dBm` | Risk of PHY rate drops, roaming/instability depending on device | Do not assert certain disconnection |
| SNR around `25–30 dB` or higher | Usually provides good margin for many transmission modes | Does not guarantee maximum speed or free airtime |
| SNR around `15–20 dB` | May suffice for some modulation levels and apps | Must measure MCS, PER/retries, and actual latency |
| SNR below around `10 dB` | Higher risk of degraded link quality, depending on radio/standard | Do not use this threshold as a rigid criterion for all devices |

A good operator relies on **site-specific baselines and service requirements**—for example, voice needs low jitter/loss while moving, whereas a sensor sending a few bytes per minute tolerates different radio conditions. Coverage targets must be designed and measured at positions, heights, and device orientations matching real users.

## 3. Link Quality Is More Than RSSI/SNR

### 3.1. PHY Rate, MCS, and Application Throughput

**PHY rate** or link rate is the nominal transmission rate negotiated at the physical layer. It depends on the Wi-Fi standard, channel width, number of spatial streams, MCS (modulation and coding scheme), guard interval, device capability, and radio conditions.

**Actual throughput** is lower than PHY rate because airtime is needed for preambles, MAC framing, ACKs, contention, retransmissions, management traffic, and other overhead. In addition, an AP shares the radio medium with multiple clients.

For example, a machine showing `tx bitrate: 866.7 Mbit/s` does **not** mean the application can transfer 866.7 Mb/s to the Internet. The path also depends on the AP uplink, router, test server, protocol, TCP congestion control, and shared load.

### 3.2. Retries, Packet Errors, and Frame Loss

Wi-Fi uses MAC-layer ACKs and retransmissions for many unicast frame types. If the receiver fails to receive or ACK, the transmitter may retry within standard/driver limits.

A **high retry rate** can indicate frames struggle to succeed on the first attempt due to weak RSSI/SNR, interference, hidden nodes, contention, or configuration/driver issues. However, you must check:

- Does the counter report **number of retries**, **number of retried frames**, or a **percentage**? Those definitions are not equivalent.
- Which **transmit side** is the counter on: client TX or AP TX?
- Is it cumulative since radio startup, or a rate measured over a sampling interval?
- During that same interval, how many frames, bytes, errors, and how much application traffic occurred?

A 30% retry rate over 60 seconds means something very different from 30 cumulative retries over a week. Measure deltas over aligned timestamps.

### 3.3. Channel Utilization, Airtime, and Interference

A Wi-Fi channel shares transmission time over the radio medium. **Channel utilization** is the fraction of time the channel is considered busy as measured by the radio/AP; high values increase wait times before transmitting, even when RSSI is good.

Three situations must be distinguished:

| Observation | Plausible explanation to verify |
|---|---|
| Strong RSSI, good SNR, high channel utilization, and rising latency at peak hours | Airtime congestion from many stations/APs/traffic or signals causing CCA busy |
| Moderate RSSI, high noise floor, low MCS, and high retries | Background noise/interference degrading decoding quality |
| Good RSSI and low channel utilization, yet slow applications | Possible uplink issue, DHCP/DNS/TLS/HTTP fault, server, proxy, or policy; check upper layers next |

**Co-channel interference (CCI)**, where multiple networks on the same channel must share airtime, is not necessarily RF noise corrupting the signal; in many cases it is contention for transmit time. **Adjacent-channel interference (ACI)** or non-Wi-Fi sources can make decoding harder. Adjusting channels or channel width must be based on an actual survey and local regulatory band rules.

### 3.4. Bidirectional Quality and Asymmetry

The RSSI reported by a **client** is typically the signal level received from the AP; the RSSI reported by an **AP** for a station reflects the signal the AP receives from the client. The two directions can differ due to transmit power, antennas, path, position, radio hardware, and measurement method.

A high-power AP can make a laptop see a very strong signal while the AP struggles to hear packets sent by the laptop. When the symptom is **upload slower than download** or a client fails to authenticate despite "full bars", compare metrics on both the client and AP sides.

### 3.5. BSSID, SSID, Band, Channel, and Roaming

- **SSID** is the network name visible to users; multiple APs can broadcast the same SSID.
- **BSSID** typically identifies a specific radio/BSS; modern technologies may also use multi-BSSID or multi-link structures, so verify against device telemetry.
- **Band/channel** identifies the radio medium in use: 2.4, 5, or 6 GHz where devices and regulations permit.
- **Roaming** is when a client transitions its association to another AP/BSSID, which may introduce a brief gap in authentication or data exchange.

Moving through a building and seeing the same SSID name does **not** prove the device stayed attached to the same AP. A client clinging to a distant AP (*sticky client*) may sustain low RSSI and high retries even when a closer AP exists; conversely, overly frequent roaming also causes instability.

## 4. Symptom → Hypothesis → Test Matrix

| Symptom | Priority hypothesis | Discriminating test | What cannot yet be concluded |
|---|---|---|---|
| RSSI drops from -58 to -78 dBm walking to a meeting room | Coverage attenuation, obstacles, antenna orientation | Repeat measurements at the same spot, record BSSID/band; compare nearby AP vs current AP | That the AP definitely lacks power |
| RSSI -55 dBm but choppy voice, high channel busy | Airtime congestion / contending stations | Measure channel utilization, retries, jitter in the same hour; compare off-peak | That raising Tx power will fix it |
| Client RSSI -60 dBm, AP sees client at -82 dBm | Weak/asymmetric uplink | Compare AP RX RSSI, client TX retries, Tx power, position, and adapter | That the client has immediate hardware failure |
| Only Wi-Fi fails; Ethernet works for the same service | Isolate radio / AP / Wi-Fi uplink / VLAN / SSID | Test same DNS, gateway, HTTPS from both paths; compare DHCP/VLAN | That the fault is 100% RF |
| Wi-Fi link good, DHCP gets `169.254.x.x` | DHCP unable to issue lease or DHCP path broken | Inspect DHCP exchange, VLAN, relay, AP/gateway logs | That AP power must be increased |
| Connection drops while moving between two APs | Roaming / auth / coverage gap | Timeline of BSSID + RSSI + roam events + ping/TCP | That distance alone is the cause |
| Only download is slow, upload is fine | Possible downlink airtime/retries, AP queue, or server/path | Compare bidirectional retries, AP radio busy, internal/wired test | That client RSSI is the sole cause |
| Low gateway latency, Internet slow on both Wi-Fi and Ethernet | WAN, DNS, proxy, or target service | Check route, DNS, TCP/TLS/HTTP beyond gateway | That Wi-Fi signal is weak |
| High link rate but low throughput | Overhead, contention, retries, CPU, uplink, or server | Check channel busy/retries and bounded internal iperf3 | That advertised link rate equals actual performance |

A good test must have distinct expected outcomes per hypothesis. If all hypotheses predict "slow ping", add a suitable measurement to distinguish where the slowdown originates.

## 5. Preparing a Comparable Measurement

### 5.1. Record Context Before Reading Numbers

Minimum template for a measurement pass:

1. **Time and location:** timestamp with timezone, floor/room, position relative to AP; client stationary or moving.
2. **Device:** client type, driver/OS, adapter, and power-saving mode if relevant.
3. **Network:** SSID, BSSID, band, channel, channel width, standard/PHY, security, and serving AP.
4. **RF:** RSSI/signal level and unit, noise/SNR if available, TX/RX PHY, retries, utilization; record the source of every metric.
5. **Service outcome:** local-hop packet loss/RTT/jitter, internal speed, DNS, TCP, TLS/HTTP, and attempt count.
6. **Control:** same client in a known-good spot, another client in the same spot, or an equivalent Ethernet connection.

Treat AP labels/BSSIDs as controlled operational data and avoid sharing internal SSID lists or personal user MAC addresses outside authorized channels. Do not rely on a single "signal bars" screenshot lacking time and location as sole evidence.

### 5.2. Avoid Changing Multiple Variables at Once

To learn how location affects performance, keep the same client, SSID, configuration, and AP/BSSID if possible, changing only **location**. To learn how roaming affects behavior, keep the walking path and test application consistent and record BSSID over time. If you simultaneously change client, band, AP, and DNS server, it is hard to tell which factor caused the difference.

Some clients automatically switch bands or roam according to their own algorithms; do not pretend BSSID is always fixed. Record such transitions as an observed variable, or use controlled testing with administrative privileges.

## 6. Linux: Measuring RSSI, BSSID, Rate, and Radio Activity

The interface name `wlan0` below is an example; many systems use `wlp2s0` or another name.

### 6.1. Identify the Interface and Current Link

```bash
# Available network interfaces
ip -br link

# List Wi-Fi radios / interfaces when iw is installed
iw dev

# Current link used by wlan0
iw dev wlan0 link
```

**Illustrative** sample output:

```text
Connected to 02:11:22:33:44:55 (on wlan0)
        SSID: Office-WiFi
        freq: 5180
        RX: 492018 bytes (1550 packets)
        TX: 176344 bytes (880 packets)
        signal: -64 dBm
        rx bitrate: 433.3 MBit/s
        tx bitrate: 390.0 MBit/s
```

Interpretation:

- `signal: -64 dBm` is the signal level reported by the tool for the current link; there is no `noise` field in this output, so **SNR cannot yet be calculated** from it.
- `freq: 5180` is the frequency in MHz in the 5 GHz band.
- `rx bitrate` and `tx bitrate` are receive/transmit PHY rates reported by the kernel/driver, **not application throughput**.
- BSSID is the point to which the client is attached, useful for logging AP transitions while moving.

If it shows `Not connected.`, check association/authentication events, SSID configuration, and scan environment first—do not assume RSSI is 0 dBm.

### 6.2. Reading Output from NetworkManager (if Present)

```bash
# Adapter details managed by NetworkManager
nmcli device status
nmcli device show wlan0

# Networks observed as reported by nmcli
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY \
  device wifi list ifname wlan0
```

The `SIGNAL` field in `nmcli` is a NetworkManager percentage/score display; it **must not be treated as dBm** and must not be subtracted from noise floor to compute SNR. Scan lists may be cached, omit BSSIDs, or be restricted depending on driver/permissions. If forcing a rescan, consider the impact on active connections and use appropriate management mechanisms.

### 6.3. Station Statistics, Channel Survey, and Counters

In environments with driver support:

```bash
# Station/peer info and related statistics
sudo iw dev wlan0 station dump

# Channel survey results (availability depends on driver and mode)
sudo iw dev wlan0 survey dump

# Interface counters exposed by the kernel
ip -s link show dev wlan0
```

In `station dump`, fields may include `signal`, `signal avg`, `tx bitrate`, `rx bitrate`, `tx retries`, and `tx failed` depending on driver, interface type, and version. Know **which peer is the station and which TX/RX direction is shown**. Not every device in client mode exposes full statistics comparable to an AP.

`survey dump` may provide `noise`, `channel active time`, `channel busy time`, `channel receive time`, and `channel transmit time` per channel. Not every driver populates valid values. To calculate busy level over an interval, take the **delta of two snapshots** on the same channel rather than dividing cumulative totals across periods:

```text
utilization ≈ 100% × Δchannel_busy_time / Δchannel_active_time
```

Compute this only when both counters increase validly and share the same unit; the busy value may include TX/RX time or CCA conditions as defined by the driver. Do not add overlapping counters as independent components.

### 6.4. Finding Disconnect and Roaming Events

```bash
# NetworkManager logs in the investigation window (if service is used)
journalctl -u NetworkManager --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager

# Kernel radio/driver logs in the same window
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

The date and time in the example are illustrative. If the system uses `wpa_supplicant`, `iwd`, or another manager, correlate the corresponding logs. Look for link loss timestamps, deauth/disassoc events, BSSID changes, authentication retries, and driver resets. A deauthentication reason in a log **does not by itself prove** the AP actively "kicked" the client; you need the sender, reason code, scope, and AP-side logs.

## 7. Windows, macOS, and AP Dashboards

### 7.1. Windows: Checking the Current Network

Run from Command Prompt or PowerShell:

```powershell
# SSID, BSSID, radio type, channel, Signal (%) if supported by the system
netsh wlan show interfaces

# Observable networks/BSSIDs
netsh wlan show networks mode=bssid

# OS-level adapter info and counters
Get-NetAdapter -Name "Wi-Fi"
Get-NetAdapterStatistics -Name "Wi-Fi"
```

The adapter name may not be `Wi-Fi` on every machine. Windows `Signal : 78%` is a normalized UI indicator; there is **no** exact universal formula converting it to dBm/SNR across chipsets. `Receive rate`/`Transmit rate` are driver-reported link/PHY rates. Some Windows versions require Location Services or appropriate permissions to display full scan/SSID info; note any data limitations if present.

### 7.2. macOS: Choosing Tools by Version

On macOS versions that include the corresponding tools:

```bash
# Wi-Fi diagnostic utility on certain macOS versions
sudo wdutil info

# System Wi-Fi details; output can be very long
system_profiler SPAirPortDataType

# Inspect corresponding Wi-Fi interface if identified as en0
networksetup -getairportnetwork en0
```

`wdutil` and the level of displayed detail depend on the macOS version and permissions; `networksetup` shows the SSID but does not guarantee RSSI/SNR. On older versions, the `airport -I` utility was used, but it may have been removed or replaced, so do not rely on the legacy path as the sole method. When macOS does not expose noise floor, record "no reliable SNR data" instead of filling in an assumed value.

### 7.3. AP/Controller Dashboards

When administrative access is available, many APs/controllers report:

- Client RSSI/SNR seen **from the AP**, client band/channel, BSSID/radio, and association duration.
- Retry rate, MCS, TX/RX PHY, channel utilization, noise/interference, and airtime consumption.
- Roam history and authentication/deauthentication events; per-radio load and client count.
- Uplink port status, PoE, mesh backhaul, and Ethernet errors if present in the deployment.

Always record the **measurement source name**, RX/TX direction, and aggregation interval. A controller may display multi-minute averages, so a laptop snapshot at 09:10:30 may not match an aggregated AP chart at 09:10.

## 8. Field Experiment Workflow

### Step 1 — Choose Locations and Control Samples

Pick at least three meaningful spots: near the AP in good conditions, the spot where the user reports issues, and a transition/corridor spot if roaming is suspected. Note a sketch of locations, obstacles, open/closed doors, measurement time, and device orientation. Measure at the same height and orientation as real usage—avoid holding a laptop tight against your body and comparing it to a desk-mounted machine elsewhere without noting the difference.

### Step 2 — Collect RF and Link Parameters

At each spot, take several appropriately spaced samples:

```text
time | location | SSID | BSSID | band/channel | RSSI dBm | noise dBm | SNR dB
TX/RX PHY | retries delta | channel busy delta | roam event | source/tool
```

If noise is unavailable, leave SNR blank or use **SNR reported by a device capable of reliable measurement**, noting which side measured it. Never subtract client RSSI attached to AP B from noise measured on AP A to infer client SNR.

### Step 3 — Check Internal Connectivity First

If an internal gateway exists and the test point is authorized:

```bash
# Linux: observe ICMP to active gateway; replace IP with actual network
ping -c 30 -i 1 10.20.0.1

# Test internal service TCP with timeout
nc -vz -w 3 10.20.0.50 443
```

On Windows:

```powershell
ping -n 30 10.20.0.1
Test-NetConnection 10.20.0.50 -Port 443 -InformationLevel Detailed
```

`ping` helps track RTT/loss if ICMP is allowed, but ICMP can be filtered or prioritized differently from TCP, so it is **not sufficient to conclude** HTTPS health. If gateway loss is high only at a distant spot, investigate RF/AP next; if the gateway is healthy while the internal server has loss, inspect uplink, switch, firewall, and server.

### Step 4 — Controlled Application-Layer Measurement

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health
```

`curl` timings are **cumulative** milestones from the start of the request, not independent durations. Record stderr on `code=000`; never disable TLS verification just to "make the test pass." If a proxy/VPN is active, verify the exact connection endpoint and comparison conditions.

When internal throughput testing is needed, `iperf3` may be used **only against an authorized server**, for a short duration and bounded load:

```bash
# Example to an internal test host; run only when approved by operations
iperf3 -c 10.20.0.50 -t 10 -P 1
```

A single TCP stream does not measure total radio capacity, and heavy load tests can impact other users. Always compare results against Ethernet to the same server to rule out server/uplink bottlenecks.

### Step 5 — Find Correlation, Never Confuse Correlation with Causation

Plot or tabulate over the same interval: RSSI/SNR, retries, channel busy, BSSID, and ping/TCP/HTTP. For example:

| Timestamp | RSSI | SNR | Channel busy | TX retry | Gateway RTT | Notes |
|---|---:|---:|---:|---:|---:|---|
| 09:00, near AP | -53 dBm | 36 dB | 18% | 4% | 3–8 ms | No errors |
| 09:05, meeting room | -77 dBm | 12 dB | 22% | 36% | 15–250 ms | Timeouts observed |
| 09:10, near AP, peak hour | -54 dBm | 35 dB | 86% | 25% | 9–180 ms | Jitter observed |

*Values in this table are purely hypothetical and for reading practice only.* The 09:05 row prioritizes a coverage/poor-SNR hypothesis; the 09:10 row prioritizes checking contention or a busy-channel source despite strong signal. Both still require AP-side measurements and a control test.

## 9. Practice Scenario A: Weak Signal at the End of a Corridor

**Hypothetical context:** A 5 GHz AP broadcasts SSID `Office-WiFi`. Users at the far end of the corridor report occasional voice call drops; near the AP it is stable.

Dataset on the exact client machine over two 3-minute intervals:

| Location | RSSI | Noise | SNR | Observed avg TX PHY | TX retry delta in interval | Gateway ping rate |
|---|---:|---:|---:|---:|---:|---|
| Near AP | -55 dBm | -92 dBm | 37 dB | 650 Mb/s | 5% | 60/60 received |
| Corridor end | -79 dBm | -90 dBm | 11 dB | 65 Mb/s | 39% | 52/60 received |

These are illustrative results; the PHY and retry numbers are not universal standard thresholds.

### 9.1. Forming Hypotheses and Tests

**H1:** Attenuation at the distant location lowers SNR, forcing the radio to use lower PHY rates and more retransmissions. **Prediction:** moving the same laptop closer to the AP improves RSSI/SNR and retries; at the corridor end, another client should show a similar pattern.

**H2:** AP uplink or server fault. **Prediction:** users near the AP and/or Ethernet machines accessing the same service are also affected, independent of RSSI.

**H3:** Roaming causes disruption. **Prediction:** BSSID changes near the time of call drops, accompanied by authentication/association/roam logs.

### 9.2. Evidence and Conclusion

If the same laptop recovers near the AP and another machine in the corridor also exhibits low SNR/high retries, H1 is supported. If the BSSID stays unchanged with no roam events, H3 drops in priority for this test window. If Ethernet and a near-AP client reach the same service cleanly, H2 drops in priority.

**Bounded conclusion:** at the corridor end, radio link quality degrades alongside low RSSI/SNR, increased retries, and packet loss to the gateway; coverage at that location needs evaluation. There is not enough evidence to say merely "raise AP transmit power": you may need AP placement changes, cell-size tuning, band/channel adjustments, obstacle review, or a controlled survey-based coverage redesign. Raising power on one side alone can cause uplink/downlink asymmetry and increase CCI.

### 9.3. Post-Remediation Verification

Repeat the test at the same spot, under comparable time/load, with the same client type and application. Record RSSI/SNR, retries, RTT/loss, roaming, and failed call rate over a sufficiently long window. Do not close the incident simply because signal bars increased while voice remains choppy.

## 10. Practice Scenario B: Strong Signal but Very Slow Network

**Hypothetical context:** In a crowded work area, a client reports `RSSI=-53 dBm`, the AP measures `SNR=36 dB`, PHY rate is high, yet video meetings stutter from 10:00 to 11:00. Before 08:00 and after 18:00 there are no errors.

From the AP/controller during the same peak hour:

```text
Radio: 5 GHz, channel 36, width 80 MHz
Client RSSI: -53 dBm
Client SNR (AP-side): 36 dB
Channel utilization: 88% (AP metric)
TX retry rate: sharply elevated over baseline
App: RTT/jitter elevated, occasional TCP retransmissions
```

### 10.1. What Is Proven?

We have **strong received signal**, **good AP-side SNR**, and **high channel busy** at the exact time applications slow down. This does not point to a specific faulty cable or device; it prioritizes hypotheses of airtime contention, load, and interference over "weak signal."

### 10.2. Next Tests

1. Compare radio client count/traffic/airtime by hour and against neighboring APs; look for trends matching the error hours.
2. Observe neighboring AP channels and sources of busy/interference using an appropriate survey tool. Check channel/DFS rules and overall design.
3. Measure concurrently from an Ethernet machine to the same service server to separate RF congestion from WAN/uplink.
4. Check the AP uplink: speed/duplex, errors, PoE, switch port, and mesh backhaul if used; do not assume channel busy is the sole cause.
5. If an adjustment is approved, test changing one factor (such as appropriate channel width, channel plan, or designed power) and re-record the exact same metric set.

**Provisional conclusion:** radio load/airtime consumption aligns with peak-hour slowness. Do not increase Tx power across the board or widen channel width to "boost speed" without measuring channel density; wider channels can increase contention in high-AP-density environments.

## 11. Practice Scenario C: Dropped Calls Moving Between Two APs

**Hypothetical context:** The same SSID `Office-WiFi` is broadcast on two APs at opposite ends of a corridor. Walking past a glass door, VoIP audio drops for about 1 second, sometimes 3 seconds.

Illustrative timeline:

```text
09:31:10  BSSID=A, RSSI=-67 dBm, gateway RTT 6 ms
09:31:12  BSSID=A, RSSI=-76 dBm, retries rising
09:31:13  client log: roaming / authentication event
09:31:14  BSSID=B, RSSI=-61 dBm, gateway RTT returns to normal
09:31:15  application resumes receiving full data
```

**Priority hypothesis:** the AP handoff zone or the roaming/authentication process causes a gap while RSSI on the old AP drops low.

**How to verify:** correlate the client BSSID timeline with AP/controller events, association/reassociation timestamps, 802.1X/RADIUS if used, application packet loss/rate, and IP/gateway before and after roaming. Check whether AP A and B share security policies, VLANs, and proper overlapping coverage, and whether 802.11k/v/r are supported and compatibly configured between client and AP.

**Do not over-infer:** seeing a BSSID change does not prove roaming is the *sole cause*. Post-roam failures can stem from DHCP, VLAN changes, ACLs, a different gateway, or slow application session recovery. Tests must prove the boundary where data stops and resumes.

## 12. Common Pitfalls

| Rushed claim | What is wrong? | Sound way to verify |
|---|---|---|
| "100% signal so Wi-Fi must be good" | Percentage/bars are unstandardized and exclude channel busy/retries | Measure RSSI in dBm, SNR if available, channel load, and application behavior |
| "RSSI -80 dBm means the device definitely cannot connect" | Thresholds depend on radio, MCS, demand, and interference | Test real traffic, check retries/PHY, and compare against baseline |
| "SNR 25 dBm" | SNR is a ratio in dB | Record signal/noise in dBm and subtract properly |
| "Client RSSI minus AP noise gives client SNR" | Different locations, directions, and measurement definitions | Use two compatible quantities from the same measurement source |
| "1.2 Gb/s link rate means speed test must hit 1.2 Gb/s" | PHY rate includes overhead, shared airtime, and downstream path limits | Measure internal throughput, compare wired, monitor retries/utilization |
| "Raising AP power fixes weak coverage" | Client uplink may not keep up, causing sticky clients and CCI | Compare bidirectional RSSI, review cell layout |
| "One lost ping proves Wi-Fi interference" | ICMP can be filtered/deprioritized or lost at gateway/uplink | Use repeated samples, logs/captures, and an Ethernet control |
| "High channel busy must be a neighbor transmitting too strongly" | Includes own clients, non-Wi-Fi CCA, and differing metrics | Analyze airtime, client load, and run an RF survey |
| "BSSID changed so the network dropped" | Normal roaming may have no noticeable impact | Correlate roam timestamps with packet/app errors |
| "Got an IP so Wi-Fi is completely fine" | DHCP success does not prove a stable link or working DNS/HTTPS | Check layer by layer and over time |
| "Rebooting the AP fixed it so the AP was definitely faulty" | Restart alters state, channel, load, and observation window | Keep before/after logs, find root cause, and verify reproducibility |

## 13. Sample Diagnostic Log

A report template should allow RF, LAN, and application teams to correlate the same event:

```text
Incident: intermittent video-call jitter
Time: 2026-12-08T10:05:30+07:00
Location: meeting-room-3, client stationary
Client: laptop-17 | adapter: Wi-Fi | driver/OS: [record actual version]
SSID: Office-WiFi | BSSID: [redacted] | band: 5 GHz | channel: 36
Client RSSI: -54 dBm (iw link)
Client noise: unavailable -> do not calculate client SNR
AP-side RSSI/SNR: -56 dBm / 35 dB (controller)
AP channel utilization: 87% (sample interval 10:00-10:10)
AP TX retry rate: 27% (definition: retransmitted frames / sent frames)
Gateway ICMP: 27/30 replies, RTT 5-170 ms
HTTPS: 2/10 requests exceeded 5 s; request IDs recorded securely
Wired control: 10/10 HTTPS under 200 ms in same period
Assessment: strong signal, contention/retries correlate with Wi-Fi delay
Not confirmed: specific interferer or final root cause
Next: compare busy-time and airtime on nearby radios, uplink and clients
```

All figures above are **hypothetical**. In actual reports, specify the device's retry definition, measurement window, method for determining AP-side RSSI/SNR, and control conditions. If the AP does not report noise or you lack access to measure it, leave that field blank rather than "guessing from experience." Never include Wi-Fi passwords, tokens, personal packet payloads, or customer device lists in uncontrolled shared reports.

## 14. Self-Check Exercises with Answers

### Exercise 1 — Calculating SNR

Machine A reports signal `-68 dBm`, noise `-91 dBm`. Machine B reports signal `-60 dBm`, noise `-75 dBm`. Values are measured the same way on each machine.

**Question:** What is each machine's SNR? Can we say B is better because its RSSI is stronger?

**Answer:** A has `SNR = -68 - (-91) = 23 dB`; B has `SNR = -60 - (-75) = 15 dB`. B has a stronger received signal but a higher noise floor, so B's SNR is lower. Application performance cannot be concluded from these two metrics alone because airtime, retries, MCS, band, and the uplink path also matter.

### Exercise 2 — Identifying Non-RF Failures

A laptop has RSSI `-52 dBm`, AP-reported SNR `34 dB`, low retries; gateway ping gets 30/30 replies in 3–5 ms. `curl https://intranet.example.net` returns an expired TLS certificate error.

**Question:** Should you change the Wi-Fi channel?

**Answer:** No. Current evidence shows RF and the path to the gateway are not the direct source of the **TLS certificate verification** error in this test. Check hostname, SNI, system date, certificate chain, and the TLS termination point; never use `curl -k` as a fix.

### Exercise 3 — Same SSID, Different Quality

Two machines stand in the same room on the same SSID. Machine 1 connects to BSSID A on 2.4 GHz, RSSI -55 dBm, high channel busy; Machine 2 connects to BSSID B on 5 GHz, RSSI -65 dBm, and its application is faster.

**Question:** Why can't we say Machine 1 "must be faster" based on RSSI?

**Answer:** The two machines use different radios/bands/channels/APs. RSSI does not measure channel contention, PHY capabilities, or upstream load. Record BSSID/band/width, retries, and utilization, and test the same application to compare under equivalent conditions.

### Exercise 4 — Roaming or DHCP?

While moving, a client changes BSSID at 09:00:02; immediately afterward it loses its old IP and waits 8 seconds for a new IP before HTTPS works again.

**Question:** Which conclusion has stronger evidence?

**Answer:** A roam event coincided with an IP change and DHCP wait time. Narrow investigation further to L2/L3 continuity during roaming, per-AP VLAN assignment, DHCP/relay, leases, and policy. We cannot assert that weak RSSI/SNR alone caused the 8-second interruption.

### Exercise 5 — Channel Utilization from Survey Counters

On the same channel, `channel active time` increases from 100,000 to 120,000 ms; `channel busy time` increases from 32,000 to 47,000 ms.

**Question:** What is the busy level during the **measurement interval**, assuming valid counter definitions?

**Answer:**

```text
Δactive = 120,000 - 100,000 = 20,000 ms
Δbusy   = 47,000 - 32,000 = 15,000 ms
Utilization ≈ 15,000 / 20,000 × 100% = 75%
```

Do not divide 47,000 by 120,000 when describing the new measurement interval. This value indicates the channel is busy per the driver's definition, without by itself identifying which device caused the busyness.

### Exercise 6 — AP→Client vs. Client→AP Signal

A client reports receiving the AP signal at `-51 dBm`. The AP reports receiving the client signal at `-80 dBm` with many uplink retries.

**Question:** What should be verified before increasing AP Tx power?

**Answer:** Check uplink RSSI/SNR at the AP, client Tx capability, antennas, location, obstacles, client driver, and channel contention. Raising AP Tx power can only improve one direction and may even keep the client clinging to a distant AP longer. Compare measurements of the same client moved closer to the AP and AP radio logs before changing the design.

## 15. Field Checklist

- [ ] Record exact symptoms, impact scope, location, time range, and control devices/networks.
- [ ] Identify SSID **and** BSSID, band, channel, width, and current AP; track changes while moving.
- [ ] Record RSSI with **unit and source**; do not treat % signal as dBm.
- [ ] Compute SNR only when signal and noise are compatible; record result in dB.
- [ ] Inspect data from both client and AP if uplink/downlink asymmetry is suspected.
- [ ] Capture channel utilization, retries, TX/RX PHY, and counter deltas if supported by devices.
- [ ] Distinguish weak coverage, background noise, busy channel, roaming, and AP uplink faults.
- [ ] Test actual services: gateway, DNS, TCP, TLS/HTTP; include Ethernet/same-AP controls where reasonable.
- [ ] Save timestamps, measurement windows, sample counts, errors, and request IDs; state what can and cannot be proven.
- [ ] Do not change multiple settings at once; any load survey, capture, or radio change in production must be authorized.
- [ ] After remediation, re-measure at the **same spot with the real application**, comparing RSSI/SNR/retries/airtime and error rates against baseline.

The value of Wi-Fi measurement lies not in finding a "nice" RSSI number, but in explaining **why a data flow succeeds or fails under specific conditions**. When signal levels, SNR, channel busy, retransmissions, and roaming are correlated with TCP/TLS/HTTP and controls, you can isolate issues more accurately, intervene with evidence, and verify recovery with data.
