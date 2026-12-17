# Identifying Channel Interference, Medium Contention, and Excessive Client Density

When Wi-Fi shows "full bars" yet network access is slow, causes are often lumped together as **Wi-Fi interference** or **too many devices**. Neither description is enough to pinpoint the fault. In a shared radio medium, devices may have to wait because other networks are using the channel; signals may be affected by non-Wi-Fi devices; some clients may transmit at very low PHY rates, consuming excessive *airtime*; or the real fault may lie behind the access point (AP)—such as DHCP, DNS, uplink, routing, TLS, or the application.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The focus is **identifying and distinguishing three problem groups**: channel interference, medium contention, and active device counts exceeding actual service capacity. The method relies on timestamped measurements, comparing affected groups against controls, analyzing logs and packets, and only then testing one controlled variable change.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **co-channel contention**, **adjacent/overlapping-channel interference**, and **non-Wi-Fi interference**, understanding that they do not always exhibit identical symptoms.
2. Explain 802.11 shared **airtime** via CSMA/CA, and the impact of retransmissions, weak signal, low PHY rates, and hidden nodes.
3. Analyze **associated** clients, **active** clients, traffic, airtime, retries, channel utilization, and error rates per AP/radio/band.
4. Collect evidence on Linux, Windows, Wi-Fi controllers, spectrum analyzers, or monitor-mode captures where authorized.
5. Separate **radio link** issues from DHCP/DNS/IP/TCP/TLS/HTTP errors or uplink bottlenecks behind the AP.
6. Design controlled changes (channel, channel width, placement, band, or client distribution), evaluate before/after states, and state conclusion boundaries.

## 2. Understanding the Wi-Fi Transmission Medium

### 2.1. Wi-Fi Shares Radio Resources

Full-duplex switched Ethernet and Wi-Fi operate differently. On a Wi-Fi radio/channel, devices share transmission time; at any instant, overlapping transmissions can collide or fail to decode. 802.11 uses carrier sensing, waiting, and backoff so multiple devices can share a channel.

A simplified transmission cycle:

~~~mermaid
flowchart TD
    A["Frame ready to send"] --> B{"Channel sensed idle?"}
    B -- "No" --> C["Wait for idle channel, backoff per MAC rules"]
    C --> B
    B -- "Yes" --> D["Transmit frame / TXOP as permitted"]
    D --> E{"Valid ACK or Block ACK received?"}
    E -- "Yes" --> F["Completed at MAC layer"]
    E -- "No" --> G["May retry, adjust rate, or report error"]
    G --> A
~~~

This diagram omits many details such as interframe spaces, contention windows, QoS access categories, aggregation, Block ACK, OFDMA, and MU-MIMO. The key point is: **a radio's nominal bandwidth is not dedicated to each client**. Every wait, backoff, beacon/management frame, retry, or low-rate transmission consumes a share of channel time.

### 2.2. "Many Devices" Differs from "Many Devices Consuming Airtime"

The count of **associated clients** only tells you how many devices are linked to an AP/BSS, not how many are actively transferring significant data.

For example:

- 80 sensors connected that mostly send one tiny message every few minutes may use very little airtime.
- 15 computers continuously streaming video or backups at low PHY rates can consume nearly all airtime.
- One device at the coverage edge with heavy retries and low transmit rates can consume excessive airtime per MB of data.
- Multiple SSIDs with heavy beacon/management overhead also consume airtime even when application traffic is modest.

Therefore, do not use a threshold like "30 devices/AP" or "100 devices/AP" as a universal conclusion. Real capacity depends on the Wi-Fi standard, radio, band, channel width, MCS, spatial streams, client distribution, QoS, application type, interference, roaming, and uplink/AP processing.

### 2.3. Airtime Can Matter More Than Mbps

Consider just a 1,500-byte payload, excluding MAC/PHY overhead:

~~~text
Payload transmit time ≈ number of bits / PHY rate
1,500 bytes × 8 = 12,000 bits

At 6 Mbit/s:   12,000 / 6,000,000 ≈ 2.00 ms
At 150 Mbit/s: 12,000 / 150,000,000 ≈ 0.08 ms
~~~

This **only illustrates bit transmission rate**, not the actual duration of a Wi-Fi frame. Real transmissions also involve preambles, interframe spaces, ACKs, contention, aggregation, and other radio mechanisms. Still, the example shows that for the same amount of data, slower-transmitting clients occupy far more time. Never infer application throughput from displayed PHY rate.

## 3. Three Cause Groups to Separate

| Phenomenon group | Mechanism | Common signs | Discriminating evidence |
| --- | --- | --- | --- |
| **Co-channel / shared airtime** | APs/clients on the same channel hear each other and must wait; collisions can occur if they cannot hear each other. | High channel busy, low throughput when multiple BSSs share a channel, latency rises with load windows. | Neighbor BSSIDs/channels, CCA busy, airtime distribution, active client count, retries, load history. |
| **Overlapping / adjacent channel** | Signals of two channel configurations partially overlap in spectrum; devices can interfere without cleanly decoding each other like co-channel. | Retries/FCS/PHY errors or SNR degradation in certain spots, especially 2.4 GHz with poor channel selection. | Channel and channel width survey, spectral profile, controlled before/after measurements. |
| **Non-Wi-Fi interference** | Other RF sources occupying spectrum in the band, e.g., certain Bluetooth, industrial, or consumer pulsed devices. | Channel busy/CCA rises without being explained by decoded 802.11 traffic; errors tied to area or schedule. | Spectrum analysis, RF waterfall, event logs, simultaneous CCA, retry, and signal measurements. |
| **Actual client/AP overload** | Excessive traffic, many low-rate frames, queuing, or AP/CPU/uplink limits. | High airtime, rising queue/latency, a group of clients slow, uplink or AP resources may saturate. | Per-radio/client airtime, active clients, throughput, queue drops, CPU, uplink utilization, and app traces. |

This table lists **observational hypotheses**, not a formula to reverse-engineer root cause from one metric. For instance, **high CCA busy** may include transmissions from the AP itself, neighboring BSSs, and non-Wi-Fi RF signals; it does not identify the source alone. **High retries** can stem from poor SNR, interference, hidden nodes, mobility, or driver/rate adaptation; controls are required.

### 3.1. Co-Channel: Hearing Each Other Can Be Normal Behavior

Multiple BSSs on the same channel do not automatically "break the signal." If devices detect one another, they must **yield airtime**. That is valid 802.11 medium contention, reducing usable transmit time as density or load increases. It becomes a service issue only when total airtime demand, latency, or jitter exceeds application requirements.

Co-channel environments are also prone to **hidden nodes**: two clients cannot hear each other due to distance or barriers, yet both reach the AP. They may transmit simultaneously to the AP, causing collisions at the receiver. In that case, neighbor counts in a scan cannot measure collision levels; inspect per-station/location retries and appropriate radio captures.

### 3.2. Adjacent Channel: Avoiding Uncontrolled Spectral Overlap

At 2.4 GHz, channel centers are spaced only 5 MHz apart while signals occupy a much wider band. In regulatory domains permitting it, a **20 MHz plan with channels 1/6/11** is a common layout to minimize overlap between nearby cells. However, permitted channels and power limits must follow **regional regulations**, device capabilities, and site surveys; do not assume these three channels are the only valid option in every country.

Using 40 MHz on 2.4 GHz in dense networks generally increases overlap and contention while reducing reusable channel configurations. On 5 GHz and 6 GHz, wider 80/160 MHz channels can increase peak speed for some clients but consume more spectrum; in dense environments, **20 or 40 MHz** sometimes yields better stability and channel reuse. There is no single optimal width for all sites.

### 3.3. Non-Wi-Fi Interference: SSID Scan Tools Usually Cannot See the Source

`iw scan`, `nmcli device wifi list`, or `netsh wlan show networks` only list Wi-Fi BSSs decoded/observed under scan conditions. They are not **spectrum analyzers**. If a non-802.11 emitter is active, an SSID scanner may not show it even while CCA busy, retries, or physical-layer errors rise.

Possible examples include periodic interference near electrical gear, industrial radio equipment, or other protocols in the same band. **Do not name a specific culprit** (such as a microwave oven) purely from midday timeouts; spectral evidence and time/location correlation are required.

## 4. Metrics to Observe Together

### 4.1. Radio and Environmental Metrics

| Metric | Operational meaning | Pitfalls to avoid |
| --- | --- | --- |
| **Band, channel, channel width** | Identifies 2.4/5/6 GHz radio, spectral position, and occupied width. | The same SSID may have multiple BSSIDs on different channels. |
| **RSSI / signal (dBm)** | Signal power client receives from AP or AP receives from client at measurement point. | A "good" RSSI does not prove the channel is idle or interference-free. |
| **Noise floor (dBm)** | Chipset/spectrum tool estimate of background noise. | Many cards do not report it or only estimate; compare across vendors cautiously. |
| **SNR (dB)** | Difference between signal level and noise level per matching method. | Never mix two metrics from different devices/methods and call it an exact measurement. |
| **Channel utilization / CCA busy** | Fraction of time the radio considers the channel busy in the window. | May include own AP/client traffic, other BSSs, and non-Wi-Fi signals. |
| **Airtime per BSS/client** | Who is consuming transmit/receive time on the radio. | Total/airtime definitions vary by vendor; may differ from CCA busy. |
| **Neighbor BSSID, channel, RSSI** | Wi-Fi networks that may contend or overlap at the measurement point. | Many visible BSSIDs do not mean all of them have significant impact. |
| **PHY/MCS, NSS, channel width** | Rate and transmission mode selected for a station. | PHY rate is not application throughput; changes frame by frame. |
| **Retries, failed frames, FCS/PHY errors** | Signs of retransmissions or failed decoding. | Drivers count differently; lost frames may not appear in host captures. |
| **Roaming/association/auth events** | Detects clients leaving/switching APs or authentication errors. | Roaming is not always due to interference; client policy and coverage design matter too. |

### 4.2. Load and Experience Metrics

Alongside RF metrics, record **active clients**, clients per radio/BSSID/band, transmit/receive bitrates, actual throughput, latency-sensitive applications, queue drops, AP CPU/memory, Ethernet uplink errors, DHCP/DNS timeouts, TCP retransmissions, RTT/p95, TLS errors, and HTTP status.

Segment by time windows: normal, onset of slowdown, and recovery. Having only "AP has 80 clients" without **active device count, airtime, retries, channel utilization, and throughput** does not justify saying the AP is overloaded by client count.

### 4.3. RSSI and SNR Must Be Tied to the Application

RSSI is usually negative; e.g., `-50 dBm` is stronger than `-75 dBm`. However, adequate thresholds depend on device, band, modulation, noise, environment, and application. Some voice deployment guides use around `-67 dBm` as an **illustrative design target**, not a guarantee that voice or Internet will work. Latency and retries matter just as much.

If a device reports noise floor `-92 dBm` and signal `-62 dBm` **at the same point under the same definition**, SNR is roughly `30 dB`. That suggests reasonable signal margin, yet if the medium is 90% busy or experiencing pulsed interference, user experience can still be poor.

## 5. Computing Channel Busy and Retry Rates with the Right Denominator

### 5.1. Channel Busy Over a Measurement Window

Some Linux cards return counters:

- `channel active time`: time the card monitored/operated on that channel (usually in ms).
- `channel busy time`: time the card assessed the channel as busy via CCA.
- `channel receive time`, `channel transmit time`: RX/TX times supported by the driver, if available.

When counters **increase monotonically**, on the same radio and channel over a measurement interval:

`channel_busy_percent = (busy_t1 - busy_t0) / (active_t1 - active_t0) × 100%`

Hypothetical example:

| Timestamp | Active time (ms) | Busy time (ms) |
| --- | ---: | ---: |
| 09:00:00 | 180,000 | 60,000 |
| 09:01:00 | 240,000 | 110,000 |

In 60 seconds: `delta_active = 60,000 ms`, `delta_busy = 50,000 ms`. The busy percentage in that window is `50,000 / 60,000 × 100 ≈ 83.3%`.

**Do not divide** `110,000 / 240,000` and report it as "busy in the last minute": that is a cumulative ratio spanning earlier periods. If counters reset on channel change/reboot, if the radio scans multiple channels, or if the driver lacks reliable stats, subtraction may be invalid. Record channel, radio, timestamp, duration, counter discontinuities, and polling resolution.

`83.3%` means **a high share of channel time was assessed busy**, but does not by itself prove non-Wi-Fi interference or an overloaded AP. Correlate self-traffic, neighbor BSSs, airtime, and spectrum.

### 5.2. MAC Retries Differ from Packet Loss and TCP Retransmissions

MAC-layer retries typically happen when the sender receives no valid ACK/Block ACK or the transmit mechanism decides to resend. They can remain hidden from the application if frames succeed after a few attempts. TCP retransmissions occur at the transport layer and can have many non-Wi-Fi causes.

`Retry` rates also require knowing the vendor's **denominator**:

- Some devices report `retries / transmitted frames`;
- Some report `retry attempts / total transmission attempts`;
- Some count frames requiring retries or total retry attempts, sometimes separated by unicast and queue.

Different definitions produce different percentages. Never divide `tx retries` by `tx packets` and claim a universal rate without reading driver/controller documentation. It is better to record **deltas of each counter** and state the definition clearly before comparing APs; among identical hardware, a vendor's consistently defined retry metric can be compared.

### 5.3. Client Load Also Requires Normalization

Comparing off-peak vs peak hours:

| Metric | 09:00 low load | 14:00 high load | Meaning |
| --- | ---: | ---: | --- |
| Associated clients | 60 | 88 | Increased associations, says nothing about airtime yet. |
| Active clients in 1 minute | 12 | 54 | Clients actively sending/receiving substantial data rose. |
| Channel busy | 24% | 87% | Radio resource is heavily occupied. |
| Total radio throughput | 32 Mbit/s | 46 Mbit/s | Throughput rose little relative to active client growth. |
| p95 RTT to gateway | 12 ms | 140 ms | Path latency to gateway increased. |
| Controller retry rate | 6% | 22% | More retransmissions per controller measurement. |
| Uplink utilization | 18% | 26% | Uplink shows no sign of hitting limits at these values. |

These numbers are **illustrative**. The pattern supports an airtime/contending-clients bottleneck during peak hours, though you must still rule out other interference sources appearing at the same hour and check AP/queue settings. Never conclude "88 devices exceeds capacity" from the table alone.

## 6. Layer-by-Layer Isolation Workflow

### Step 1 — Define Symptoms and Scope

Record:

- One or multiple users affected? Only one floor/building, one zone, one SSID, one radio, or one band?
- Has the client **seen the SSID and completed association/authentication**? Does it have valid IP from DHCP, gateway, and DNS?
- When do errors happen—under load or periodically? Do they align with classes, crowded meetings, RF equipment operation, DFS channel switches, or roaming?
- Only certain legacy clients failing or all clients? Are IPv6-only devices, VPNs, or captive portal policies involved?
- Are users saying "weak signal" or "slow", or are there actual timestamps of HTTP/TCP timeouts?

A DHCP, DNS, or captive portal fault can occur even with very strong RSSI. Conversely, Wi-Fi packet loss can trigger DNS timeouts or TLS handshake failures. Identify the **first failing phase** rather than blaming application symptoms directly on channel interference.

### Step 2 — Record Connection Identity and Conditions

On both client and AP, capture **SSID, BSSID, band, channel, width, channel plan, PHY mode, RSSI/SNR, noise floor (if available), MCS, active clients, and AP radio**. One SSID broadcast by multiple APs does not mean every client talks to the same BSSID. When clients roam, mark pre-/post-roam BSSIDs to avoid comparing the wrong radios.

Draw a minimal topology map:

~~~text
Client C1 -----\
Client C2 ------> AP-1 5 GHz radio / BSSID X ----- Ethernet uplink ----- Gateway
Client C3 -----/             |
                         SSID: Office
                            |
             AP-2 5 GHz radio / BSSID Y (channel may differ)
                            |
             Neighbor AP / external organization BSS
~~~

Record measurement locations/points, and avoid publishing personal data or user MACs in shared documentation.

### Step 3 — Build a Time-Aligned Baseline

Collect per-radio metrics across a window long enough to capture the issue—for example **3–5 minutes** for brief spikes and **15–30 minutes** for crowded sessions, depending on the environment. Capture these groups:

- Link quality: RSSI/SNR, noise, MCS, retries, failed frames, PHY errors, roaming/disassociation.
- Environment: channel, width, CCA busy, airtime usage, neighbor BSSs, non-Wi-Fi spectrum events.
- Load: associated/active client counts, up/down traffic, pps, per-station airtime, queues/CPU, uplink.
- Experience: p95 DNS, TCP connect, TLS handshake, HTTP response, RTT to gateway and application, packet loss across test points.

If a device does not supply a metric, record **unsupported/unavailable**—do not enter 0.

### Step 4 — Establish Controls

Keep the same application, test source, and time window where feasible; change one variable at a time:

1. Client near AP vs client far from AP, same BSSID and same application.
2. Another radio/band (2.4 vs 5 GHz) on a capable client, noting that propagation path and client count may change simultaneously.
3. AP-1 vs AP-2 in a similar area with recorded radio type/channel and load.
4. Low-load hours vs high-load hours, keeping device and measurement point identical.
5. A known internal IP/TCP endpoint vs an Internet endpoint, helping separate RF from uplink/ISP/server.
6. Active client counts, retries, busy, and logs when suspected RF events start and end.

Do not use a single "high speedtest" result to dismiss voice jitter or short packet drops. Tests must match service requirements.

### Step 5 — Form Testable Hypotheses

A brief decision tree:

~~~mermaid
flowchart TD
    A["Confirm association, DHCP/IP, and first failure"] --> B{"Client fails to associate/authenticate?"}
    B -- "Yes" --> C["Check RSSI, auth, 802.1X/PSK, roaming, and AP logs"]
    B -- "No" --> D{"Channel busy rises with errors?"}
    D -- "Yes" --> E{"Does own BSS/client airtime explain most busy time?"}
    E -- "Yes" --> F["Check active clients, MCS, retries, queues, app load"]
    E -- "Unclear/No" --> G["Check neighbor BSSs and RF spectrum"]
    G --> H{"Co-channel/overlapping Wi-Fi present?"}
    H -- "Yes" --> I["Inspect contention, channel plan, and width"]
    H -- "None seen" --> J["Inspect non-Wi-Fi interference, monitor/spectrum"]
    D -- "No" --> K["Inspect RSSI/SNR, roaming, uplink, DHCP/DNS/TCP/TLS/HTTP"]
~~~

The branch "None seen" **does not guarantee non-Wi-Fi interference**: the adapter may fail to decode neighbors or data may be incomplete. Multiple observation points and proper spectral measurements are needed before concluding.

### Step 6 — Controlled Change and Re-Measurement

When data supports a hypothesis, change **one factor per pass**: radio channel, channel width, client/AP placement, band steering, application throttling, AP density layout, etc. Record the change, affected radios/clients, rollback plan, and start/stabilization timestamps. Re-measure the same metrics over an **equivalent window** at comparable load.

Do not recklessly change channels or crank up transmit power on multiple APs simultaneously; changing channels can drop clients, shift RF paths, and impact adjacent channels. For 5 GHz DFS channels, comply with radar detection and regional rules; a DFS channel switch can cause a legally mandated interruption, so correlate logs before calling it a "faulty AP."

## 7. Using Measurement Tools on Linux

Examples target Linux with `iw` and/or NetworkManager; the interface name `wlan0` is illustrative. Run only on authorized devices and environments. Some scan operations can briefly disrupt data transfers or expose nearby SSID/BSSID info; limit scope and avoid overly frequent repeated scans.

### 7.1. Inspecting Current Connection: BSSID, Frequency, RSSI, PHY Rate

~~~bash
# Find Wi-Fi interface names on the machine.
iw dev

# View BSSID, frequency, signal, TX bitrate of current link (if supported).
iw dev wlan0 link

# Check IP addresses and link state; does not replace RF measurement.
ip -br address show dev wlan0
~~~

From `iw dev wlan0 link`, note:

- `Connected to <BSSID>`: MAC of the AP radio the client is attached to.
- `freq`: active channel frequency, helping distinguish 2.4/5/6 GHz.
- `signal`: RSSI level as reported by the adapter; client-side metric, not necessarily equal to AP-side RSSI.
- `tx bitrate`: PHY rate reported by the driver at an instant; it fluctuates and is not throughput.

If a client repeatedly switches BSSIDs alongside disconnects, investigate roaming, coverage, power levels, and client/AP policies; do not immediately call it "interference."

### 7.2. Surveying Neighbor BSSs

~~~bash
# NetworkManager: view BSSs/SSIDs visible to the machine.
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY \
  device wifi list ifname wlan0

# On Linux with iw, scanning may briefly impact connectivity.
sudo iw dev wlan0 scan
~~~

`nmcli` and `iw scan` show decodable **neighbor Wi-Fi**, channels, and signals at the **client's location**. Absence of a BSSID in output **does not prove** there is no co-channel signal in the area, and a scan list cannot accurately measure every radio's airtime. Results also depend on scan permissions, supported adapter bands, caching, instantaneous RF conditions, and OS behavior.

Never judge contention solely by BSSID count. A weak, idle neighbor AP behaves differently from a strong neighbor transmitting continuously.

### 7.3. Reading Channel and Station Statistics

~~~bash
# Survey statistics if driver supports them (active/busy/RX/TX time...).
sudo iw dev wlan0 survey dump

# Station stats per client/AP mode provided by driver.
sudo iw dev wlan0 station dump
~~~

To compute `channel busy%`, read results twice separated by a timestamped interval on the same channel and compute deltas as in Section 5. Drivers may omit `channel busy time` or `noise`, or return hardware-specific values; **never assume missing means 0**.

On a client machine, `station dump` may show only the peer AP; on Linux AP mode it can list multiple clients. Counters such as `tx retries`, `tx failed`, `tx packets`, `rx bitrate`, `tx bitrate`, and `signal avg` are driver-dependent. `station dump` on a laptop cannot replace full AP controller client telemetry.

### 7.4. Isolating Network Faults Behind Association

~~~bash
# Check IP address/gateway and expected routes.
ip address show dev wlan0
ip route

# DNS: bounded test (depends on whether dig is installed).
dig +time=2 +tries=1 app.example.com A

# HTTP: record TCP, TLS, and total times.
curl --retry 0 -sS --connect-timeout 3 --max-time 15 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

With `curl`, timings are **cumulative** from the start of the request—do not sum them directly to derive total; HTTP 4xx/5xx can also exit cURL with code 0 unless fail flags are enabled. Separate DNS/TCP/TLS timeouts from HTTP responses and application logs; never blame Wi-Fi automatically upon seeing HTTP 503.

## 8. Using Tools on Windows and Wi-Fi Controllers

### 8.1. Windows Client

Run appropriate Command Prompt/PowerShell commands:

~~~powershell
# Connected WLAN interface info: SSID/BSSID/radio/channel/signal...
netsh wlan show interfaces

# Visible Wi-Fi list by BSSID and channel.
netsh wlan show networks mode=bssid

# Current IP/DNS status.
ipconfig /all

# Test TCP 443 to service; does not fully validate TLS/HTTP.
Test-NetConnection app.example.com -Port 443
~~~

`Signal` in `netsh` is usually expressed as a Windows percentage/label and is **not directly equivalent** to dBm RSSI across all chipsets. `Test-NetConnection` only indicates whether TCP succeeded or failed during the test; success does not prove TLS/HTTP service health. To analyze TLS/HTTP, add `curl.exe` or application tools and verify exact hostname/SNI where needed.

### 8.2. AP/Controller: Often the Highest-Value Data

Depending on vendor, look for dashboard/CLI metrics:

| Group | Metrics to record | Questions answered |
| --- | --- | --- |
| Radio | Channel, width, transmit power, channel utilization, noise/airtime | Where and when is the channel busy, and under what config? |
| Client | Associated/active clients per radio, RSSI/SNR, PHY rate/MCS, TX/RX traffic | Are many clients active, and are slow clients hogging airtime? |
| MAC quality | Retry %, failed TX/RX, CRC/PHY errors, disassociations, roaming | Is there radio instability by client, zone, or time? |
| Queues/resources | Airtime fairness, queue drops, AP CPU/memory, uplink status | Is the radio saturated or is the AP/uplink bottlenecked? |
| Events | Channel change, DFS radar event, AP reboot, RRM change, auth/DHCP failures | Did any change coincide with user errors? |
| RF visibility | Neighbor APs, rogue AP alerts, spectrum/non-Wi-Fi detections | Where is interference/co-channel coming from per device telemetry? |

Vendor metrics like "interference %", "channel health", and "Wi-Fi experience score" may be **composite scores** with undisclosed formulas or differing versions. Do not compare them like standard physical units unless you understand their definitions; preserve raw metrics and formulas.

Pay attention to **channel, band, and direction**: the RSSI an AP receives from a client differs from the RSSI a client receives from the AP. Strong AP transmit signal does not prove the AP hears uplink from a low-power client; uplink and downlink can be asymmetric.

## 9. When Packet Capture or a Spectrum Analyzer Is Needed

### 9.1. Monitor-Mode Capture for 802.11

True 802.11-layer capture requires a card/driver supporting monitor mode tuned to the exact channel and width; use a dedicated monitor interface or separate capture device when feasible. **Never switch a production radio serving clients into monitor mode arbitrarily**, as it can drop active connections.

In Wireshark, useful display filters include:

~~~text
wlan.fc.retry == 1
wlan.bssid == aa:bb:cc:dd:ee:ff
wlan.fc.type == 0
~~~

- `wlan.fc.retry == 1`: 802.11 frames with retry bit set; results depend on frame type and capture capability.
- `wlan.bssid`: narrows to a specific BSSID when headers expose the field.
- `wlan.fc.type == 0`: filters management frames; inspect beacon/probe/auth/association/disassociation as needed.

Captures must include proper **802.11/radiotap headers**. A TCP/IP capture on a managed-mode Wi-Fi interface is typically de-encapsulated by the driver and may **lack** 802.11 frames, retries, or backoff timing. Always know which layer your capture point sees.

Some chipsets do not pass CRC-error frames, control frames, or non-Wi-Fi energy to the host; not seeing a frame type **does not prove** it is absent. When using captures for before/after comparisons, record channel, bandwidth, radio, timestamps, tool packet drops, and sample duration.

### 9.2. Spectrum Analyzer for Non-Wi-Fi Interference

A spectrum analyzer or AP spectrum telemetry can show:

- Power across frequency and time (*spectrum waterfall*);
- Wideband/narrowband signals, pulsed/periodic emissions, and duty cycle;
- RF signatures not decodable as standard Wi-Fi frames.

A spectral spike coinciding with elevated CCA busy and retries is **supporting evidence** for RF interference, though source confirmation still requires location and operational checks. Only test powering off or moving suspected equipment when authorized and safe; never interfere with third-party equipment.

### 9.3. Safety and Data Protection Notes

BSSIDs, MACs, SSIDs, PCAPs, and association logs may contain identifying data or reveal internal network topology. Sample only the necessary time range and points, restricting access and retention per policy. Do not capture unnecessary payloads, keys, or user data; do not publish neighbor network lists or PCAPs outside authorized scope.

## 10. Diagnosing Hidden Nodes, Weak Clients, and Roaming

### 10.1. Hidden Nodes Do Not Mean Weak Coverage

Suppose clients A and B both hear the AP clearly, yet an obstacle blocks them from **hearing each other's signals**:

~~~text
Client A ---------> AP <--------- Client B
     \                              /
      \-- cannot detect each other -/
~~~

Both may sense the channel as idle and transmit to the AP simultaneously, colliding at the receiver. Symptoms may include high uplink retries/failed TX, erratic latency, or location-dependent degradation when both clients are active together.

To distinguish:

1. Compare per-client retries and PHY rates from the AP side, along with uplink and downlink RSSI if available.
2. Observe when client A or B temporarily reduces traffic under authorized testing; see if the other client's errors change.
3. Use captures near the AP and clients or RF analysis tools to examine frame timing and overlaps. A single capture unable to hear both clients can miss the collision.
4. Review coverage design, AP placement, airtime, and appropriate protection mechanisms; do not blindly enable RTS/CTS network-wide without knowing overhead and device support.

There is no standardized universal "hidden node detected" counter across all vendors. It is normally a **hypothesis inferred from multiple measurements**, not a single retry metric.

### 10.2. Edge-of-Coverage Clients and Sticky Clients

A client holding onto a distant AP (*sticky client*) instead of moving to a closer AP can show low RSSI, low MCS, high retries, and heavy airtime consumption. Causes may also include client roaming policy, AP power design, coverage gaps, or unsuitable roaming thresholds.

Do not force all clients to roam by raising **minimum RSSI** or lowering power unconditionally; that policy can create dead zones, especially for low-power IoT devices. First survey RSSI/SNR at work locations, which BSSIDs clients pick, and roaming logs. Validate across a representative group of clients and monitor application continuity (such as VoIP).

### 10.3. Wi-Fi 6/6E/7 Does Not Eliminate Contention

OFDMA, MU-MIMO, BSS coloring, and newer-generation features can improve radio efficiency under compatible conditions, but they do not create infinite spectrum or remove strong interferers. Gains still depend on AP, client, firmware, configuration, band, and traffic profile. Legacy devices sharing the same radio must still be accounted for in airtime and roaming analysis.

## 11. Identifying Excessive Device Counts by Real Capacity

An AP advertised as supporting a large client count does not mean every client can stream video or hold high-quality voice calls simultaneously. Treat "too many" as **exceeding service targets under current load**, not merely passing a datasheet number.

### 11.1. Causal Model

~~~mermaid
flowchart LR
    A["Many active clients"] --> D["Increased airtime demand"]
    B["Low PHY rate/MCS"] --> D
    C["Retries and management overhead"] --> D
    D --> E["CCA busy / queues / delay rise"]
    E --> F["RTT, jitter, app timeouts increase"]
    G["Uplink/AP CPU or policy"] --> F
~~~

From this model, when RTT increases, determine whether **airtime saturation** or **uplink/AP/application** is introducing delay. Both groups can coexist. If airtime is low while p95 HTTP latency is high and the WAN/uplink is full, prioritize investigating the path behind the AP.

### 11.2. Indicators More Reliable Than Associated Client Count

- **Active clients per radio** in the measurement window, not just associated count.
- **Airtime per station** and total radio airtime: which devices consume the most TX/RX time?
- **Traffic class:** jitter-sensitive voice/video differs from bulk traffic; inspect queues/QoS and delay.
- **Per-station retries and PHY rate:** is a cluster of weak clients inflating airtime per byte?
- **CCA busy and neighboring BSS usage:** is busy time driven by your own devices or the shared environment?
- **AP CPU/memory and wired uplink:** are non-radio limits appearing simultaneously?
- **Experience metrics:** RTT to gateway, DNS/TCP/TLS/HTTP, packet loss, and application continuity.

A radio with 90 clients at 25% busy may serve the current workload cleanly; another with 20 clients at 95% busy may be overloaded. Look at **actual utilization**, not just total count.

### 11.3. Remedies Must Match the Cause

When airtime congestion is real, options to consider include:

- Steering capable clients to 5/6 GHz where design and policy permit; review band steering and client capabilities.
- Optimizing channels, channel width, and AP placement per an RF survey to cut contention and improve reuse.
- Adding capacity via additional APs or layout changes, **alongside redesigning the channel plan and power**, because adding APs on the same channel can worsen contention.
- Reducing unnecessary background traffic, optimizing applications, multicast/broadcast, and SSID count if management overhead is genuinely significant.
- Addressing coverage gaps and low-rate clients; fixing sources of retries/hidden nodes rather than masking signal issues with load balancing.
- Checking whether QoS/airtime fairness suits application needs, without treating controller toggles as silver bullets.

Every change requires before/after observation and rollback conditions. Do not enforce aggressive RSSI kick thresholds or disable 2.4 GHz without checking IoT devices, voice, safety, and coverage reach.

## 12. Three Practical Diagnostic Scenarios

### Scenario A — 2.4 GHz Co-Channel in a Crowded Office

**Hypothetical symptom:** users on one floor experience slow Internet during meetings. Machines on 5 GHz are less affected, while fixed devices on 2.4 GHz are noticeably slow. Three APs on the same floor broadcast 2.4 GHz, all set to channel 1, and multiple neighboring BSSs are also strong on channel 1.

**Observations over 10 minutes:**

| 2.4 GHz radio metric | Low-load hour | Meeting hour |
| --- | ---: | ---: |
| CCA busy | 28% | 88% |
| Active clients | 8 | 34 |
| Controller retries | 7% | 19% |
| p95 RTT to gateway | 14 ms | 155 ms |
| Uplink Ethernet utilization | 12% | 21% |

**Analysis:** active load and busy time rise together while uplink is not saturated per these figures. The co-channel layout likely creates heavy contention, though you must still check channel width, neighbor BSS airtime, client MCS, and non-Wi-Fi RF sources; do not conclude from "three APs on the same channel" alone.

**Controlled test:** survey the floor's channel plan, change the channel on **one radio** during a maintenance window using permitted channels/widths, log the change, and re-measure CCA busy, retries, and RTT at the original test points. Coordinate to avoid creating new overlap with adjacent APs. If supported, test a group of clients on 5 GHz as a control, recording differences in coverage and client count.

**Hypothetical outcome:** in the test zone, busy dropped from 88% to 49%, and retries and p95 RTT improved at comparable load; adjacent zones showed no error increase. The supported conclusion is that **adjusting channel allocation reduced airtime contention** under measured conditions, with continued monitoring needed during peak hours.

### Scenario B — High Channel Busy Without Much Decoded Wi-Fi Traffic

**Hypothetical symptom:** near an equipment room, 2.4 GHz Wi-Fi degrades on a fixed schedule. The controller logs CCA busy jumping from 20% to 85%; the organization's BSS traffic remains low and client count barely changes.

**Evidence collection:**

1. Measure CCA busy, retries, and SNR/RSSI along the same timeline.
2. Capture a spectrum waterfall in the affected area; check power and anomalous signal shapes matching the timing.
3. Survey neighboring BSSIDs and Wi-Fi activity to avoid mistaking a busy neighbor sending lots of frames.
4. Compare a device far from the area against one near the suspected source.
5. If justified, coordinate with staff managing the suspected equipment for an **authorized and safe** toggle or relocation test; never tamper with third-party equipment.

**Hypothetical evidence:** spectrum shows pulsed signals undecodable as Wi-Fi in the exact band coinciding with elevated retries; when the test equipment is turned off per procedure, the signal and CCA busy drop.

**Conclusion:** there is evidence supporting **RF interference outside decoded Wi-Fi traffic**. Exact equipment name and source should be recorded only when verified by testing, location, and proper instrumentation. Solutions may include addressing the emitter, moving to a valid band/channel, or relocating gear after a survey.

### Scenario C — High Client Count Where the Bottleneck Is Airtime of Slow Clients

**Hypothetical symptom:** an AP serves 95 connected devices, 70 of which are tablets active simultaneously during training sessions. The network suffers high jitter even though the wired uplink has plenty of capacity.

**Illustrative metrics:**

| Metric | Before optimization |
| --- | ---: |
| Associated clients | 95 |
| Active clients | 72 |
| Radio channel busy | 91% |
| Total radio throughput | 52 Mbit/s |
| Group of 12 distant clients | ~48% of BSS airtime |
| Distant client retry rate | Clearly higher than nearby group |
| Wired uplink | ~24% of link capacity |

**Analysis:** you cannot say "95 clients exceeds hardware limits" purely from the count. Evidence points to high airtime demand and a distant group at the coverage edge consuming disproportionate transmit/retry time while the uplink is uncongested.

**Experiment:** survey coverage, log MCS/RSSI, and airtime; test moving the 12 clients closer to the AP **without simultaneously changing AP config**, or steer compatible clients to another radio per a verified plan. Compare during a session with similar workload and active client count.

**Hypothetical outcome:** the relocated clients achieve better MCS, retries/airtime drop, and p95 RTT and jitter improve even though associated count barely dropped. This evidences that **client distribution, link quality, and airtime** mattered more than the standalone number 95.

## 13. Common Reasoning Errors

| Rushed conclusion | Issue | Proper verification |
| --- | --- | --- |
| "Signal is strong so Wi-Fi cannot be the cause." | RSSI ignores channel busy time, retries, noise bursts, and roaming. | Measure CCA busy, SNR, retries, and active airtime per radio/client. |
| "Seeing 20 SSIDs means heavy interference." | Scans only count decodable networks, missing airtime, signal level, and load. | Measure BSSID/channel/RSSI, utilization, airtime, and spectrum if needed. |
| "Multiple APs on the same channel is always wrong." | Co-channel can be a valid reuse plan; load and contention are what matter. | Check CCA busy, BSS distribution, error rates, and coverage. |
| "High client count means overload." | Associated differs from active; workload and PHY rate determine airtime. | Record active count, per-client airtime, queues, uplink, and user experience. |
| "High retries mean the transmitter hardware is broken." | Retries also stem from SNR, hidden nodes, interference, congestion, and roaming. | Group by client/location, measure RF, correlate logs/captures. |
| "90% channel busy is non-Wi-Fi interference." | Busy includes your own transmissions and other Wi-Fi BSSs. | Correlate own/neighbor airtime, spectrum, and throughput. |
| "Switching to 5 GHz worked, so 2.4 GHz was interfered." | Switching bands also changes radio, coverage, client count, and channel width. | Record all changed factors and test 2.4 GHz causes with data. |
| "Adding an AP will eliminate congestion." | Unplanned APs can raise co-channel contention and beacon overhead. | RF survey, channel reuse, power, and active client density. |
| "Maxing TX power will improve performance." | Stronger downlink can oversize the cell; weak client uplinks still fail and roaming degrades. | Measure bidirectional RSSI/SNR, coverage, and per-client retries. |
| "One good ping or speedtest means it's fixed." | Peak-load or intermittent errors may not appear in a single sample. | Sample across peak hours with the same app and pre-fault conditions. |
| "CURL timeout proves Wi-Fi failed." | Timeouts also stem from DNS, WAN, TCP, TLS, upstream, HTTP/app. | Record the first failing phase, check gateway/uplink, and inspect logs. |
| "Changing three channels at once fixed it, so we know the cause." | Cannot isolate which variable helped or how neighbors were affected. | One change with baseline, control, rollback, and post-change check. |

## 14. Sample Diagnostic Report

This template helps the next shift verify what was measured instead of just reading "weak Wi-Fi":

~~~text
INCIDENT / OBJECTIVE:
Start time, measurement time, and timezone:
User group, area, application, impact level:
Timestamped symptoms (auth, DHCP, DNS, TCP, TLS, HTTP, jitter...):
Measurement point / device / OS / driver:

CONNECTION IDENTITY:
SSID, BSSID, AP/radio, band, channel, channel width:
Client interface and position, roaming/association events:
Client-side RSSI, AP-side RSSI, noise/SNR (if available):
PHY rate/MCS, NSS, client capabilities if available:

BASELINE WINDOW:
t0, t1, and duration:
Channel active time delta, busy time delta, busy %:
AP/neighbor/client airtime (metric definition):
Associated clients / active clients:
Up/down throughput, radio/AP CPU, wired uplink:
TX retries/failed frames and denominator definition:
RTT/p95, packet loss, app timeouts, and related logs:
Neighbor BSSID/channel list; non-Wi-Fi spectrum if available:
Counter resets/missing data/driver limitations:

HYPOTHESES AND CONTROLS:
Co-channel / overlapping / non-Wi-Fi / airtime / uplink:
Supporting signs and conflicting signs:
Single test variable and prediction if hypothesis holds:
Control group, measurement method, change risk:

POST-CHANGE:
Change, operator, timestamp, rollback plan:
t2, t3, busy/airtime/retry/client/throughput:
Were load and conditions comparable to pre-change?
Were other user groups and nearby APs affected?
Were DNS/TCP/TLS/HTTP and the application verified successfully?
Monitoring duration across peak hours or error cycles:

CONCLUSION:
Proven root cause / remaining hypotheses:
Missing data, measurement limitations:
Follow-up monitoring plan and closure criteria:
~~~

Good concluding statement: **"From 14:00–14:10, AP-1's 2.4 GHz radio had 87% CCA busy, 54 active clients, and controller retries rising to 22%; the wired uplink was at only 26% utilization. Data supports an airtime contention hypothesis, though contributions from neighboring BSSs and low-rate client groups must be separated before changing channels."**

## 15. Self-Check Exercises

### Exercise 1 — Computing Channel Busy in the Right Window

A radio has `active=100,000 ms, busy=25,000 ms` at `t0`, and `active=160,000 ms, busy=73,000 ms` at `t1`. Compute busy% in the window and explain its meaning.

**Suggested answer:**

~~~text
Delta active = 60,000 ms
Delta busy   = 48,000 ms
Channel busy = 48,000 / 60,000 × 100% = 80%
~~~

This means the radio observed the channel as busy 80% of the monitored window. Without additional metrics, you cannot determine whether busyness came from your own BSS, neighbor Wi-Fi, or non-Wi-Fi RF devices.

### Exercise 2 — Counting SSIDs or Counting Airtime?

Both APs report 50 clients. AP A has 8 active, 22% busy; AP B has 43 active, 89% busy, and rising retries. Which AP shows more concerning RF load?

**Suggested answer:** AP B. However, you still need to inspect busy sources, PHY/MCS, per-station airtime, neighbor BSSs, uplink, and user experience before concluding specifically whether the AP is overloaded or experiencing interference.

### Exercise 3 — How Does Co-Channel Differ from Adjacent-Channel?

Two BSSs transmit on the same channel and can hear each other; two other BSSs have partially overlapping spectrum and struggle to decode each other's signals. What is the typical difference in impact?

**Suggested answer:** In co-channel when devices hear each other, CCA/backoff shares airtime, increasing wait times and cutting usable capacity under load. With overlapping spectrum, signals can cause interference while coordination fails, leading to more retries/errors depending on position and power. Both must be measured because they can coexist.

### Exercise 4 — "No SSIDs Seen Yet High Channel Busy"

An engineer uses an SSID scanner app and sees few networks, yet the AP reports 85% CCA busy. Can we confirm the source is a non-Wi-Fi device?

**Suggested answer:** Not yet. Scans can miss BSSs, and CCA includes your own AP/client transmissions plus neighbor Wi-Fi. Inspect BSS traffic and airtime, a spectrum analyzer or RF telemetry, and test controls by time and location.

### Exercise 5 — Why Is VoIP Choppy Despite Strong RSSI?

A client reports `-54 dBm` RSSI, yet p95 RTT and jitter spike when class starts; busy jumps from 20% to 93% and retries also rise. What is a reasonable conclusion?

**Suggested answer:** Strong signal does not rule out channel contention, interference, hidden nodes, or heavy load. Data supports a peak-hour airtime issue; inspect active clients, MCS/airtime, queues, and uplink, and compare VoIP before and after under comparable load.

### Exercise 6 — Retry Rates Across Two Vendors

Controller X displays "20% retries"; device Y reports `tx retries=3,000` and `tx packets=20,000`. Can you declare Y better than X because "15% < 20%"?

**Suggested answer:** No. X and Y's denominators and retry definitions are unknown and may differ (frame retries, attempts, aggregated data, unicast, etc.). You need vendor definitions, matched observation windows, load conditions, and comparable PHY/MCS before comparing.

### Exercise 7 — What Else Changes When Changing Channel Width?

A team narrows 2.4 GHz width from 40 to 20 MHz and moves many clients to 5 GHz at the same time. Applications become faster. Can you state for certain it was solely due to narrowing width?

**Suggested answer:** No. At least two variables changed (width and client distribution), and possibly CCA/coverage as well. Record the improvement from the combined change; to isolate each factor's effect, test step-by-step with controls and identical metrics.

### Exercise 8 — Uplink or Radio?

AP radio busy is only 18% and RSSI/retries look steady, yet all clients slow down when the wired uplink hits 98% and output drops climb. Where do you check first?

**Suggested answer:** Prioritize the Ethernet uplink, queues/QoS, gateway, and related traffic; the radio shows no sign of saturation. Full diagnosis still requires verifying IP/TCP/applications and not assuming a single counter tells the whole story.

## 16. Post-Remediation Verification Checklist

- [ ] Recorded exact SSID/BSSID, radio, band, channel, channel width, and client group at the measurement point.
- [ ] Have a timestamped baseline: active client count, CCA busy, airtime, retries/failed frames, RSSI/SNR, throughput, queues/uplink, and application performance.
- [ ] Understood each vendor's metric definitions; did not confuse channel busy with non-Wi-Fi interference, or associated with active clients.
- [ ] Changed only the identified variable or explicitly documented unavoidable multi-factor changes, with approval and a rollback plan.
- [ ] Re-observed over a window **comparable in time, location, active client count, and load**, accounting for counter resets/new channels and measurement limits.
- [ ] Verified no new issues were introduced on nearby radios/APs, especially when changing channels, power, adding APs, or steering bands.
- [ ] Verified actual experience: association/auth, DHCP/DNS, IP/TCP, TLS/HTTP, and latency/jitter/packet loss for the previously affected user group.
- [ ] If errors are periodic or load-dependent, monitored across the exact error cycle/load before closing the ticket.
- [ ] Report clearly states proven causes, remaining hypotheses, missing data, and ongoing monitoring plan.

**Final rule:** "Many networks," "many clients," and "full bars" are only **descriptions**. A diagnostic conclusion must rest on **who is using airtime, why the channel is busy, what signal/link quality looks like, when errors rise, and which layer impacts the application**. When every hypothesis is paired with a controlled measurement, you can improve Wi-Fi without guessing channels, boosting power, or adding APs blindly.
