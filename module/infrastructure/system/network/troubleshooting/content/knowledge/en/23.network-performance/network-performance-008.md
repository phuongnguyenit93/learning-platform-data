# Identifying Queue Congestion, Bufferbloat, and Latency Spikes Under Load

An office has an Internet circuit advertised at 100 Mb/s. When no one is transferring bulk data, video calls, SSH, and apps feel snappy. Yet whenever a backup machine pushes data to the cloud, voice calls stutter and SSH keystrokes lag for seconds, even while a throughput test still reads near contracted speed. Is it DNS, the server, the router, or "not enough bandwidth"? A key possibility is **queues at the bottleneck holding too many packets**, causing latency to surge **under load**: a phenomenon commonly called **bufferbloat**.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. The purpose is systematic diagnosis from symptoms and blast radius down to IP/routing, TCP/UDP, and TLS/HTTP; using measurements, packet captures, and logs to isolate the cause, **without changing MTU, QoS, or swapping devices by guesswork**.

> **Illustrative environment:** IPs `192.0.2.10`, `198.51.100.20`, `203.0.113.50`, and hostname `app.lab.test` are documentation placeholders, not real test hosts. Metrics and logs in this lesson are **simulated**. Performance tests can consume bandwidth or raise latency for other users: inspect only authorized hosts, enforce load/time caps, and use suitable maintenance windows; observation commands are read-only, while load-generating commands belong strictly to labs or approved test plans.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **throughput, goodput, latency, RTT, jitter, packet loss**, serialization delay, and **queueing delay**; understand why "high speed" does not guarantee "snappy responsiveness".
2. Describe **bottlenecks**, queues, **bufferbloat**, buffer underruns, **tail drop**, head-of-line delay, active queue management (AQM), and scheduling/fairness.
3. Calculate the time required to serialize a packet or drain queued data at egress; use **bandwidth-delay product (BDP)** to see why overly deep buffers can hold seconds of data.
4. Design a **baseline vs. loaded latency matrix** across upload/download directions, multiple sources/destinations, and matching DNS, VPN, Wi-Fi, and TCP/QUIC/HTTP conditions.
5. Use `ping`, `mtr`/`traceroute`, authorized `iperf3`, `ss -ti`, `tc -s qdisc`, `ip -s link`, `ethtool -S`, Windows PowerShell, and Wireshark to gather evidence.
6. Separate queueing/bufferbloat from **link loss, Wi-Fi airtime contention, CPU saturation, shaping/policing, PMTU issues, server backpressure, TLS/HTTP/backend**, and ICMP rate limiting.
7. Interpret AQM stats such as **fq_codel, CAKE, and ECN** properly without treating every drop as a fault; propose fixes only after confirming bottleneck location and assessing real service impact.

## 2. Latency Is Not a Single Quantity

### 2.1. Four Common Components

The time a packet takes from A to B is typically broken down approximately as:

```text
One-way delay ≈ processing delay
              + queueing delay
              + serialization/transmission delay
              + propagation delay
              (+ tunnel, medium access, other device overhead)

RTT ≈ one-way A→B + peer reply generation time + one-way B→A
```

- **Propagation delay:** time for the signal to travel across the physical medium, governed by distance, material, and topology; higher load does not lengthen the cable.
- **Serialization/transmission delay:** time to clock a packet's bits onto the link at a given rate. On slow links or with large frames, a packet waits behind the frame currently transmitting.
- **Processing delay:** host, router, firewall, proxy, crypto, or NIC handling; high CPU can inflate it.
- **Queueing delay:** packets wait in line whenever arrival rate briefly exceeds egress service rate. This component can jump from a few milliseconds to hundreds of milliseconds or seconds when large buffers sit full.

**RTT does not measure the queue in isolation**; it also captures peer reply generation (ICMP, TCP ACK, HTTP) and the **return path**. When RTT rises under load, rule out endpoint CPU, ICMP deprioritization, route shifts, Wi-Fi retries, and differing endpoints before concluding bufferbloat.

### 2.2. Non-Interchangeable Metrics

| Metric | Meaning | Pitfall to Avoid |
|---|---|---|
| **Throughput** | Data passing a segment per unit time, depending on measurement layer | 95 Mb/s ≠ low app RTT |
| **Goodput** | Useful app data delivered per unit time, excluding overhead/retries | iperf TCP bitrate ≠ HTTP business rate |
| **Latency/RTT** | Response time of one probe or request | ICMP RTT ≠ HTTP TTFB |
| **Jitter / delay variation** | Delay variation across samples/packets; state exact definition | p95−p50 RTT ≠ RFC-style RTP interarrival jitter |
| **Packet loss** | Packets missing at a verified comparison point | TCP retransmission rate ≠ absolute loss rate |
| **Queue backlog** | Bytes/packets queued at measurement instant | Zero in one snapshot ≠ never had bursts |
| **Queue drops/marks** | Packets dropped or congestion-marked | An AQM drop may be intended control signaling |

Check **p50, p95, p99, max**, and sample counts. A 30 ms average RTT can conceal 800 ms spikes that break voice calls. A handful of samples cannot yield reliable p99; state window and sampling method.

### 2.3. Baseline vs. Latency Under Load

Suppose the same client tests the same path to the same target:

| Condition (Simulated) | RTT p50 | RTT p95 | Max RTT | Ping Loss |
|---|---:|---:|---:|---:|
| Negligible load | 18 ms | 26 ms | 31 ms | 0/60 |
| Controlled upload | 210 ms | 590 ms | 850 ms | 1/60 |
| Controlled download | 42 ms | 90 ms | 150 ms | 0/60 |

These figures suggest **latency is heavily sensitive to upload**. Upload p50 delta is `210 − 18 = 192 ms`, yet you cannot state all 192 ms definitely came from one queue until checking routes, ICMP policy, and load-generating devices. The direction exhibiting the highest loaded latency delta is normally the first place to inspect **corresponding egress queues**.

## 3. Queue Congestion, Bufferbloat, and Packet Loss

### 3.1. How Does a Queue Form?

```text
                Arrival rate temporarily > Service rate
                                |
Clients/servers --> [Router/firewall: QUEUE] --> 20 Mb/s egress link --> Internet
                          |
                 Packets wait turn
                 /              \
        Queue delay rises        Buffer full -> drop/mark
```

When incoming traffic briefly outpaces egress capacity, packets wait. Short, shallow queues **are not a bug**: they absorb normal bursts. However, if a buffer is allowed to stay **very deep** under continuous sending, real-time interactive packets queue behind bulk data and latency climbs sharply.

### 3.2. Bufferbloat Is More Specific Than "Busy Link"

**Bufferbloat** is excessive queueing delay, typically occurring when large buffers/queues stay heavily filled under load without active delay control or fair scheduling. It can accompany high throughput with little visible packet loss. It contrasts with **a usefully busy link whose queue latency remains low** thanks to scheduling/AQM.

- **Congestion:** offered demand meets or exceeds service capacity; can cause queueing, drops/marks, or lower throughput.
- **Queueing:** waiting mechanism from arrival/service rate mismatch; small amounts are normal.
- **Bufferbloat:** needlessly large and sustained queueing delay, ruining interactivity even while bulk traffic flows.
- **Tail drop:** when a queue fills completely, newly arriving packets drop; TCP retransmits, adding latency and hurting goodput.
- **AQM:** proactively ECN-marks or drops select packets before buffers bloat deeply, signaling senders to back off and keeping queueing delay low.

**Never declare bufferbloat just because latency rose 20 ms.** Impact depends on baseline, path, app needs, sample size, load level, and hardware. There is no single RTT threshold covering all WAN, LTE, Wi-Fi, data center, or VPN environments.

### 3.3. Queue Location Is the Core Question

A bulk flow can queue inside: a home router, DOCSIS/DSL/PON modem, egress switch, VPN tunnel, firewall, upstream ISP, cloud gateway, Wi-Fi AP, or kernel/NIC. `tc -s qdisc show` on a Linux client sees **only that host's qdisc**, blind to queues inside modems or ISPs.

Therefore the task is not just confirming **loaded RTT rises**, but finding **which hop/layer holds the queue**, naming a specific device only when telemetry/captures confirm it.

## 4. Simple Calculations to Visualize Bufferbloat

### 4.1. Serialization Delay of One Frame

On a 10 Mb/s service link, suppose a 1,500-byte packet clocks onto the wire at nominal speed:

```text
1500 B × 8 bit/B ÷ 10,000,000 bit/s = 0.0012 s = 1.2 ms

At 100 Mb/s:
1500 × 8 ÷ 100,000,000 = 0.00012 s = 0.12 ms
```

This counts only **IP-equivalent payload bits** in a simple model, omitting Ethernet framing/preamble/inter-frame gap, tunnels, wireless airtime, FEC, and intermediate gear. Never treat `1.2 ms` as the exact minimum RTT of the entire path.

### 4.2. Queue Drain Time

```text
1 MB queue (1,000,000 B) at 10 Mb/s:
1,000,000 × 8 ÷ 10,000,000 = 0.8 seconds

500 KB queue at 20 Mb/s:
500,000 × 8 ÷ 20,000,000 = 0.2 seconds
```

Even when the link achieves nominal line rate, a tiny voice packet queued behind 1 MB of bulk data waits hundreds of milliseconds inside a shared FIFO without scheduling priority. **That is the intuitive picture of bufferbloat.** Real wait times shift with arrivals, scheduling, concurrent flows, and changing rates.

### 4.3. Bandwidth-Delay Product Is Not Optimal Buffer Size

BDP approximates data needed "on the wire" to keep bandwidth full at a given RTT:

```text
BDP = rate × RTT / 8

20 Mb/s × 50 ms / 8 = 125,000 bytes ≈ 125 KB (decimal)
```

BDP helps analyze TCP in-flight/flow control, **not router queue sizing**, and never means "set buffers to BDP for faster speed". TCP needs in-flight bytes to bridge RTT; however, **bytes in flight across the path and bytes stacked inside one bottleneck queue** are different quantities. Proper buffer sizing depends on load, flow count, AQM, scheduling, link aggregation, and RTT—never one multiplication alone.

## 5. Distinguishing Loaded Latency Spikes from Other Phenomena

| Indicator | Could Bufferbloat/Queueing Fit? | Must Rule Out |
|---|---|---|
| Low baseline RTT, upload near capacity spikes p95 RTT | Yes | Wi-Fi contention, encryption CPU, differing ICMP QoS |
| RTT rises only during heavy downloads | Yes | ISP→WAN downstream queue, AP downstream, client RX path |
| Sudden packet loss while link is unsaturated | Non-specific | CRC/FCS, Wi-Fi retries, faulty cable, firewall/policer |
| High HTTP p95 yet low ICMP RTT | Possibly distinct QoS class queues | Backend/app/DB, TCP/TLS/HTTP queues |
| Traceroute mid-hop replies 800 ms yet final hop 18 ms | Usually **not** forward-path congestion | Control-plane ICMP deprioritization |
| RTT/latency rises when firewall CPU hits 100%, link 15% | Possible queue in software dataplane | CPU/interrupts/crypto, session table, offload |
| TCP retransmissions rise with load | Possible congestion/drops; **insufficient** to prove bufferbloat | Random loss, packet reordering, capture artifact |
| AQM queue drops/ECN marks yet latency stays low | Likely normal AQM operation | Link QoS policy, app impact |
| Slow transfer speed yet baseline RTT high all day | Not bufferbloat alone | Long geographic path, satellite, VPN, DNS, remote RTT |
| Only one URL/endpoint slow, probes on same path fast | Does not prove network queue | TLS cert/backend pool, cache, auth, rate-limit |

**Rule:** measure the same **source–destination–IP family–VPN/proxy–timestamp** both idle and under load, correlating with device queue/counter telemetry. Differing paths or backends invalidate comparisons.

## 6. Measuring Baseline vs. Loaded Latency with Controls

### 6.1. Safety Principles When Generating Load

**Never run production-saturating tests without approval.** A max-throughput test on a live user link can cause an outage. Specify: authorized source/dest, test window, bandwidth cap, duration, monitor operator, abort criteria, and logging. If generating load is disallowed, **observe an actual scheduled bulk workload** while measuring latency/queues concurrently.

Core steps:

1. Record client source, VLAN/SSID/VPN, actual target IP, DNS A/AAAA, protocol/port, proxy, route, and time.
2. Measure **idle** baseline: enough RTT, HTTP request timings, bitrate, and counter samples to estimate p50/p95—never just one ping.
3. Under **controlled upload load**, re-measure the exact same RTT/HTTP probes, traffic rate, drops/ECN/backlog, and CPU.
4. Under **controlled download load**, measure separately; paths and bottlenecks may differ from upload.
5. When load stops, confirm RTT returns to baseline and watch queue drain time; do not declare resolution if caches/policies shifted instead.
6. Repeat from **Ethernet vs. Wi-Fi**, or across subnets/ISPs as needed, to separate access media from shared bottlenecks.

Simulated table:

| Source/Destination | Idle p50 RTT | Loaded Upload p50 | Loaded Download p50 |
|---|---:|---:|---:|
| C1 Ethernet → LAN gateway | 1 ms | 1 ms | 1 ms |
| C1 Ethernet → WAN endpoint | 20 ms | 180 ms | 28 ms |
| C2 Wi-Fi → WAN endpoint | 25 ms | 250 ms | 110 ms |

This pattern **suggests** inspecting WAN upload egress queues for C1, while C2 may add Wi-Fi contention. Still, if routers rate-limit ICMP under load, ping can exaggerate delay; add a **lightweight concurrent TCP/HTTP probe** plus queue telemetry.

### 6.2. Do Not Equate One Ping Direction with the Congested Direction

Ping RTT spans two ways: Echo Request outbound, Echo Reply inbound. If upload queues at client/router egress, requests wait; if download queues downstream, replies wait. **Total RTT alone cannot pinpoint which queue delayed it.** Inspect per-direction rates, bottleneck egress ports, qdisc queue delays, or captures at relevant points.

Comparing local gateway, VPN gateway, and WAN endpoints helps segment the path, yet **router control planes handle ICMP differently from forwarding**. High RTT at a traceroute mid-hop is not a bottleneck if the final hop stays low. Document sample count, ECMP paths, and probe type.

## 7. Load-Generating and App-Probing Tools: Bounded Usage

### 7.1. Linux Ping Alongside an Authorized `iperf3` Test

```bash
# Small ICMP probes only, 0.5 s spacing, 30 samples
ping -4 -n -i 0.5 -c 30 198.51.100.20

# In another terminal, strictly in a lab with approved iperf3 server:
# TCP upload capped at 5 Mb/s target, 10 seconds, 1 stream
iperf3 -c 198.51.100.20 -t 10 -P 1 -b 5M

# Download comparison, kept separate from upload test
iperf3 -c 198.51.100.20 -R -t 10 -P 1 -b 5M
```

`-b` for TCP in supporting `iperf3` versions sets **target application pacing**, not guaranteed 5 Mb/s on wire; overhead, CPU, pacing, OS, and version vary results. Check actual measured bitrate and interface stats. Never omit `-b`, raise `-P` streams, or run uncapped capacity tests on production links.

`iperf3` does not guarantee matching HTTPS paths: ports, QoS, firewalls, ECMP hashes, proxies, or backends differ. When the app takes another path, `iperf` is only an **approximate control**. Never expose public `iperf` ports without security approval.

### 7.2. Lightweight HTTP/TLS Probes to Separate Queues from Backend

```bash
# GET against authorized endpoint, keeping TLS verification enabled
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 10 \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://app.lab.test/health
```

`time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative milestones** from transfer start; never sum all four. TTFB includes DNS, TCP/TLS, proxy/backend, and network. Hold source/IP/SNI/backend/cache consistent and record request IDs; avoid hammering health endpoints.

If upload spikes ICMP RTT while concurrent TCP connect/TLS/HTTP probes stay fast, suspect **ICMP QoS/rate limiting** instead of assuming app bufferbloat. When TCP RTT/TTFB and ICMP climb together, network queueing is a stronger hypothesis—still requiring queue logs/telemetry.

### 7.3. UDP Tests Differ from TCP

```bash
# Lab and approved only: UDP at 1 Mb/s target bitrate, 10 seconds
iperf3 -c 198.51.100.20 -u -b 1M -t 10
```

UDP generators **do not back off under congestion like TCP**, risking heavy packet loss if misconfigured. `iperf3`-reported jitter/loss depends on pacing, receiver load, UDP path, and duration, and cannot directly predict real QUIC/VoIP quality. If UDP is blocked by policy, test failure does not prove bufferbloat.

## 8. Linux: Read-Only Queue, Interface, and TCP Sender Inspection

### 8.1. Checking Interfaces/Paths and Counters (Read-Only)

```bash
ip -br addr
ip -s link show
ip -4 route get 198.51.100.20

# qdisc on host or authorized Linux network device
tc -s qdisc show
tc -s qdisc show dev eth0

# Driver/NIC counters when available
ethtool -S eth0

# TCP socket state and aggregate stats; read-only
ss -tin
nstat -az
```

Replace `eth0` with the actual interface. `ip -s link`, `ethtool -S`, and `nstat -az` are usually **cumulative counters**: compute deltas across the exact fault window and verify counter semantics per driver/kernel rather than trusting numbers since boot. `ss -ti` shows RTT, `cwnd`, retrans, pacing, and sender-limited state for **one TCP socket**; it cannot directly see ISP queues.

### 8.2. Interpreting `qdisc` Output Accurately

| Field That May Appear | Indication | Limitation |
|---|---|---|
| `backlog ...b ...p` | Snapshot of bytes/packets currently queued in qdisc | Zero in one snapshot does not rule out bursts |
| `dropped` | Packets dropped at qdisc per implementation | AQM intentionally drops to cap delay |
| `overlimits` | Hit shaping/rate/scheduling limit | Not synonymous with packet loss |
| `requeues` | Packets re-queued for retry | Does not locate an ISP bottleneck |
| `ecn_mark` (if present) | AQM congestion mark on ECN-capable traffic | ECN effectiveness depends on endpoints and policy |
| `tx_dropped`/driver drops | Local NIC/driver reported drops | May differ in layer/semantics from qdisc drops |

Linux `qdisc` sees **queues on that host only**; it cannot see FIFOs inside modems, ISPs, Wi-Fi firmware, vSwitches/hardware switches, or cloud LBs. Zero backlog on a Linux client **does not rule out** bufferbloat queues on the WAN. Conversely, rising backlog paired with RTT spikes supports queueing yet does not identify which user request suffered.

If qdisc backlog holds 250 KB at a steady 10 Mb/s service rate, draining that backlog in an **ideal FIFO** takes ~`250,000 × 8 / 10,000,000 = 0.2 s`. Under `fq_codel`/CAKE, priority scheduling, and AQM, interactive packets wait far less or behave differently; never treat this as exact per-flow latency.

## 9. Windows: Latency, Interface Statistics, and Applications

### 9.1. Safe Observation Commands

```powershell
# Active IP, gateway, route, and interface
Get-NetIPConfiguration
Get-NetAdapter
Get-NetRoute

# Interface stats at measurement instants (take deltas)
Get-NetAdapterStatistics

# TCP connectivity check, not a loaded-latency test
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Finite ping, OS-default interval
ping -n 20 198.51.100.20

# HTTP/TLS check when curl.exe exists and endpoint is authorized
curl.exe -4 -sS -o NUL --connect-timeout 4 --max-time 10 -w "remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n" https://app.lab.test/health
```

In older Windows PowerShell, `curl` may be an alias; call `curl.exe` explicitly. `Get-NetAdapterStatistics` provides aggregate interface counters only; Windows does not expose **ISP/modem/router queue occupancy**. Pair with performance counters, authorized packet captures, and switch/router telemetry where needed.

### 9.2. Windows TCP Latency Differs from ICMP Latency

`Test-NetConnection -Port` reports whether TCP connect **succeeded**, not loaded RTT distribution or TLS/HTTP health. Passing between spikes does not rule out bufferbloat. When users report "video freezes while ping looks fine", log **application jitter/loss/media timestamps** and measure during active load. Not all ICMP targets reply with the same priority as TCP/video.

### 9.3. Wi-Fi and VPNs Can Switch Interfaces Mid-Test

Enabling VPN, switching Wi-Fi to Ethernet, or roaming APs changes source IP, route, DNS/proxy, MTU, and bottleneck. Hold conditions constant when comparing p95. If unavoidable, log the switch as a **confounding variable** instead of pooling samples across paths.

## 10. Wireshark/`tcpdump`: Indirectly Observing Queueing and Retransmissions

### 10.1. PCAPs Do Not Directly Show Router Buffers

Packet captures at client/server record **when packets passed that point**. They expose inter-packet gaps, RTT estimates, TCP retransmissions, duplicate ACKs/SACK, zero-window, ECN bits, and pacing shifts; yet they **cannot directly measure how long a packet sat inside a router's queue**. Proving queueing at router R requires device telemetry, ingress-egress timings, or synchronized captures straddling R.

```bash
# Short two-way capture for authorized endpoint, replace eth0/interface
sudo tcpdump -ni eth0 -tttt -c 200 \
  'tcp and host 198.51.100.20 and port 443'

# When authorized to capture UDP/ICMP too
sudo tcpdump -ni eth0 -tttt -c 200 \
  'host 198.51.100.20 and (tcp or udp or icmp or icmp6)'
```

Never leave unbounded captures/snaplens running on production traffic; PCAPs risk exposing sensitive data. Even with encrypted TLS, TCP RTT/SEQ/ACK remain analyzable while HTTP request IDs/paths come from app logs. Behind an LB proxy, there are **two TCP connections** (client→LB and LB→backend); first-leg RTT does not measure second-leg queues.

### 10.2. Supporting Display Filters

```text
tcp.stream == 3
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.ack_rtt
tcp.analysis.bytes_in_flight
tcp.flags.ecn == 1
tcp.flags.cwr == 1
ip.dsfield.ecn
ipv6.tclass.ecn
```

Field/filter names vary slightly by Wireshark version; verify via Display Filter Expression and Packet Details. Each line is an **individual expression** (do not paste all lines at once). TCP ECN negotiation/ECE/CWR sits at one layer while IP ECN codepoints sit at another; never treat `tcp.analysis.retransmission` as synonymous with "router queue overflow".

### 10.3. TCP Retransmission and Receive Window Traps

- **Rising retransmissions:** consistent with loss/congestion, yet also caused by Wi-Fi retries, reordering, ACK loss, middleboxes, or capture drops.
- **Dup ACK/SACK:** receiver reports non-contiguous data; does not name which hop dropped packets.
- **ZeroWindow:** receiver reports full receive buffer; slow app reads throttle throughput even on uncongested links.
- **Window Full:** heuristic regarding receive window; not a congestion-window field.
- **Rising ACK RTT:** includes delayed ACKs, bidirectional queues, capture points, and offloads; alone does not prove bufferbloat.
- **TSO/GSO/GRO/LRO:** makes host PCAPs see oversized segments with timings/boundaries differing from wire packets.

Inspect **both data and ACK directions**, not a single display filter. Sender `cwnd` comes from kernel telemetry like `ss -ti`; Wireshark cannot reliably calculate congestion-control state from a few frames.

## 11. Queue Management: FIFO, Shaper, FQ-CoDel, CAKE, and ECN

### 11.1. Deep FIFOs and Why Queues Inflate RTT

FIFO (first in, first out) transmits packets strictly in arrival order. When one bulk flow builds a deep queue, DNS, TCP ACK, VoIP, or interactive packets in the same queue wait behind megabytes of bulk data. The router keeps transmitting at full speed; **good bulk goodput never rules out poor latency**.

A deep queue absorbs bursts and lowers packet drops, yet creates **huge sustained delay when kept full**. Shrinking queues excessively can increase drops or starve throughput on high-RTT/aggregated links. Proper design fits queue discipline, rate, traffic mix, and underlay traits.

### 11.2. Shaping Differs from Policing

| Mechanism | Principle | Likely Symptoms |
|---|---|---|
| **Shaper** | Buffers packets in queue, releasing at target rate | Shows backlog/overlimits; inflates delay if queue is overly deep |
| **Policer** | Meters rate and typically drops/remarks excess packets | Burst drops, TCP retransmits; queue at policer stays small |
| **AQM** | Tracks delay/queue and proactively drops/ECN-marks | Shows drops/marks while keeping queueing delay low |
| **Flow queueing** | Separates flows/scheduling so bulk flows rarely block peers | Interactive flows keep low latency even while bulk transfers continue |
| **Priority/DSCP QoS** | Classifies and prioritizes per policy | Misconfigured mapping/trust causes unfairness or starvation |

**Shaping can intentionally place the bottleneck inside a device you control**, upstream of deep buffers in modems/ISPs. Yet shaping rates must reflect **actual usable path capacity**, encapsulation overhead, direction, and rate variability. Setting it too low wastes goodput; setting it above true capacity lets queues form downstream again.

### 11.3. What Problems Do FQ-CoDel and CAKE Solve?

**FQ-CoDel** pairs *flow queueing* with CoDel's **sojourn time** control (how long packets sit in queue) to prevent one bulk flow from bloating delay for others. **CAKE** integrates shaping, fair queueing, AQM, and configurable overhead/host isolation. Both are widely cited under **Smart Queue Management (SQM)** at controlled bottlenecks.

- AQM **drops early** or **ECN-marks** so endpoints slow down before buffers bloat; some drops/marks are expected design behavior, not faults.
- Fair queueing shields interactive flows from bulk flows, yet **adds zero physical capacity**.
- CAKE overhead/rate settings must match real Ethernet/DSL/DOCSIS/tunnel traits; "copy-pasted blog configs" can cut throughput or fail to prevent ISP buffering.
- ECN requires **end-to-end protocol/network negotiation and support**; seeing IP ECN bits/marks does not prove senders responded as desired.
- Not all devices run Linux qdiscs; hardware switches/routers, ISP CPEs, and cloud gateways use vendor-specific AQM/schedulers.

### 11.4. Why Never Run QoS-Modifying Commands as a First Diagnostic Step?

Commands like `tc qdisc replace`, altering CAKE bandwidth, changing DSCP trust, toggling ECN, resizing `txqueuelen`, or rebooting modems **alter live network behavior**. They can drop active sessions, shift throughput, and erase baselines. This lesson provides **read-only commands** only; changes require owner approval, before-and-after queue/latency metrics, security review, rollback scope, and checks on unaffected flows.

## 12. Wi-Fi: Airtime Contention Can Imitate Bufferbloat

On Wi-Fi, clients share **radio airtime**, CSMA/CA contention, retries, and dynamic PHY rates driven by signal, interference, and distance. A tiny packet can wait a long time for **airtime** even while the AP's wired Ethernet uplink sits idle. One weak client on low modulation or heavy retries consumes far more airtime than its byte share suggests.

### 12.1. Separating Radio Access Latency from WAN Latency

| Measured from Same Laptop | Idle | Loaded Download | Investigation Clue |
|---|---:|---:|---|
| Wi-Fi → LAN default gateway | RTT p95 4 ms | RTT p95 180 ms | RF contention, AP queue/driver, local processing |
| Ethernet → same gateway | RTT p95 1 ms | RTT p95 2 ms | WAN is not the sole cause |
| Wi-Fi → WAN endpoint | RTT p95 35 ms | RTT p95 240 ms | Latency surge already appears at access layer |
| Ethernet → WAN endpoint | RTT p95 22 ms | RTT p95 55 ms | WAN may add minor separate delay increase |

Numbers are illustrative. If Wi-Fi gateway RTT jumps while Ethernet gateway RTT stays flat, prioritize **RSSI/SNR, MCS/PHY rate, channel utilization, retries, airtime fairness, AP queues, and WMM**. Never label Wi-Fi latency "FIFO bufferbloat" from one latency column—radio contention/collisions cause waits too.

### 12.2. DSCP/WMM and Class-Based Queues

Wi-Fi Multimedia (WMM) defines access categories with differing priority. Properly classified voice gets served faster than bulk downloads sharing the AP; mis-mapped DSCP drops voice into best effort. Never judge policy by SSID name or theoretical DSCP: inspect **actual mappings**, QoS trust boundaries, packet marks, admission policy, and AP/controller captures.

Changing channels, bands, WMM, or fairness **impacts all connected clients**; require telemetry and approval, never a knee-jerk response to one high ping.

## 13. Cellular, Satellite, Variable-Rate Links, and Loaded RTT

LTE/5G, fixed wireless, and last-mile radio links vary service rates with signal quality, scheduling, and backhaul. A static shaper set to peak advertised bitrate can **exceed true instantaneous capacity**, shifting queues back into the modem/radio and spiking loaded RTT.

- If throughput drops while RTT p95 spikes as a client moves or signal weakens, suspect **wireless rate adaptation/retransmissions**, not just buffer size.
- On satellite or long geographic paths, high **baseline propagation RTT** is normal; track **loaded delta**, jitter, and matching SLOs instead of applying LAN thresholds.
- During cellular handovers, devices switch paths/RATs, buffer briefly, and shift IP/NAT state; align spikes with handover timelines.
- A shaper sized for 100 Mb/s yesterday fails to keep queues locally when today's capacity drops to 20 Mb/s; track **capacity variation** and modem/ISP telemetry.

Never boost radio power, swap technologies, or enable QoS site-wide from one ping. Measure peak vs. off-peak across controlled sessions on equivalent endpoints.

## 14. VPNs, Tunnels, Firewalls, and Queues Invisible to the Client

### 14.1. Encapsulation and Bottlenecks Behind VPNs

```text
Client C -- 1 Gb/s LAN -- VPN gateway G
                               |
                      encryption/encapsulation
                               |
                        20 Mb/s WAN egress
                               |
                           ISP tunnel path
                               |
                         Cloud endpoint
```

A laptop reporting a 1 Gb/s Ethernet link does not mean 1 Gb/s VPN throughput. The bottleneck may be **20 Mb/s WAN egress**, gateway crypto CPU, or tunnel overhead. If G runs its own qdisc/hardware queues, `tc` on the laptop cannot see queues on G.

Under load, small TCP ACKs from unrelated apps queue behind uploads on VPN egress; rising latency does not automatically mean the TCP server slowed. Inspect **CPU/interrupts/crypto, queue backlog, interface/underlay utilization, packet drops, VPN session logs, and per-flow QoS** on G.

### 14.2. Shaping Before or After Encapsulation?

Rate calculations must account for outer IP/UDP/ESP/VXLAN/GRE headers and actual L2 framing. If a shaper enforces 20 Mb/s on inner payloads, **on-wire** traffic exceeds 20 Mb/s once headers wrap it, pushing queues downstream into the modem/ISP. Properly configured CAKE or overhead-aware shapers address this. Yet VPN overhead is not a single constant; measure or consult approved vendor docs instead of guessing.

### 14.3. CPU Bottlenecks Create Queueing Even on Underutilized Links

If firewall encryption CPU hits 100%, software dataplane packet forwarding stalls, growing input/output queues even while interface link utilization remains low. This is **processing resource contention**, causing queueing delay distinct from a "WAN FIFO bufferbloat". Check per-core CPU/IRQs, session processing, offload/fast-path counters, and logs; buying more ISP bandwidth solves nothing when CPU is the bottleneck.

## 15. Distinguishing Bufferbloat, Policer Drops, and True Congestion

### 15.1. Diagnostic Comparison Patterns

| Observed Pattern | Priority Hypothesis | Distinguishing Measurement |
|---|---|---|
| Loaded RTT rises 20→300 ms, throughput stays high, deep backlog | Queueing/bufferbloat | Queue latency/backlog and WAN egress rate |
| Exceeding 10 Mb/s raises drops yet policer backlog stays tiny, RTT barely rises | Policing/rate enforcement | Policer counters, egress marks, traffic profile |
| High RTT and retransmissions alongside rising NIC CRC/FCS errors | Physical link fault | PHY/FCS counters, duplex, media/cabling |
| High RTT mainly on weak Wi-Fi clients, wired stays clean | Airtime/driver retries | AP radio stats, channel utilization/retries |
| HTTP TTFB rises, TCP RTT steady, high DB CPU | Application/backend queue | Request tracing, backend thread/queue metrics |
| Prolonged TCP `ZeroWindow`, sender pauses, WAN idle | Receiver backpressure | Socket receive buffers, app read rate |
| VPN upload pins gateway CPU at 100%, WAN at 30% | Processing/crypto bottleneck | Gateway CPU/IRQ/crypto session stats |
| High ICMP probe RTT yet low TCP connect/HTTP and low queues | ICMP deprioritization | Data-plane tests/queue telemetry |

Sometimes **two mechanisms coexist**: modem bufferbloat plus Wi-Fi retries, or AQM capping queue delay while an ISP policer drops bursts. Prioritize causes explaining **the right direction, path, and timing**; one drop log never explains every symptom automatically.

### 15.2. Never Apply One Loss Rate Across TCP, UDP, and ICMP

TCP uses retransmissions and congestion control; UDP apps (VoIP/QUIC) use app-specific feedback, coding/recovery; ICMP Echo may be rate-limited. "2% ping loss" does not mean "HTTP loses 2%" or "RTP loses 2%" on the same path if QoS/flow hashing differs. Measure **representative traffic**, preserve sample counts/intervals, and corroborate with data-plane captures.

## 16. Assessing Impact on Real-Time Applications

### 16.1. Why p95/p99 Matters More Than Mean Throughput

Voice calls need steady packet arrivals; a 500 ms RTT spike empties jitter buffers and chops audio even with excess average throughput. Interactive SSH needs snappy keystroke feedback; behind a deep queue, tens of kilobytes wait behind megabytes of bulk traffic. Short HTTP/TLS exchanges also compound queue delays across round trips.

**Jitter has multiple definitions:** `p95(RTT) − p50(RTT)` measures distribution spread, not RFC 3550 RTP interarrival jitter. State exact formula, sample count, and one-way vs. RTT. For voice/video, prioritize **packet loss, jitter buffer, and one-way/network delay** telemetry directly from the application where available.

### 16.2. Sample Business Impact Table

| Window (Simulated) | WAN Uplink Mbps | RTT p95 | VoIP Jitter Buffer Events | HTTP p95 Total |
|---|---:|---:|---:|---:|
| 10:00–10:05, idle | 2 | 25 ms | 0 | 220 ms |
| 10:05–10:10, backup upload | 19/20 | 480 ms | 14 | 1,120 ms |
| 10:10–10:15, backup stopped | 3 | 28 ms | 1 | 230 ms |

Three-way correlation is **strong investigative evidence**, yet does not prove bufferbloat alone: backups might overload gateway CPU or DSCP policy might fail to prioritize VoIP. Add queue telemetry, CPU, packet path, and app logs for certainty.

## 17. Case Study A — Backup Uploads Fill the WAN Queue

**Simulated context:** An office has ~20 Mb/s effective WAN uplink. Whenever backups push data, Internet voice calls and SSH lag; when backups stop, they recover. A speed test still reads ~20 Mb/s upload, misleading users into thinking the link "is plenty fast".

### 17.1. Controlled Comparison Before Hypothesizing

| Condition | WAN Uplink | Backup TCP Throughput | WAN p95 RTT | LAN Gateway p95 RTT |
|---|---:|---:|---:|---:|
| No backup | ~2 Mb/s | N/A | 28 ms | 1 ms |
| Backup uploading | ~19 Mb/s | ~18 Mb/s | 520 ms | 1 ms |
| Backup stopped | ~3 Mb/s | N/A | 30 ms | 1 ms |

Simulated data places the bottleneck **beyond the LAN gateway**, not on local Wi-Fi. At the WAN gateway, queue backlog grows during backups and qdisc/telemetry shows elevated sojourn delay or large queued byte counts; gateway CPU remains low and WAN shows zero CRC errors. Simultaneously, voice logs record jitter buffer underflows.

### 17.2. Evidence-Based Conclusion

Evidence supports bulk uploads maintaining a deep queue at **WAN egress**, inflating latency for interactive traffic—a pattern consistent with bufferbloat. Still, one ping does not suffice: strong proof pairs **time-aligned** queue telemetry, rising RTT/HTTP latency to the same destination, near-saturated upload, and recovery once load stops.

**Options to evaluate (never apply blindly):** proper traffic classification QoS, shaping/AQM/fair queueing at a controlled bottleneck sized for real capacity/overhead, plus reviewing backup schedules/flow counts or upgrading capacity if demand chronically exceeds supply. Never copy a reference CAKE config onto every router without checking CPU/drivers and true bandwidth.

**Post-check:** while backups run within limits, RTT p50/p95 and voice jitter fall, backup goodput still meets requirements, TCP retransmission/ECN/drop metrics behave as expected, and other VLANs/traffic show no degradation.

## 18. Case Study B — Downloads Queue at Modem/ISP While Linux `qdisc` Is Empty

**Simulated context:** When staff download large updates, HTTP/SSH to the Internet lags; `tc -s qdisc show` on a laptop reports backlog 0. An engineer declares "no bufferbloat because qdisc is empty".

### 18.1. Locating Where the Queue Actually Forms

```text
Internet server -- ISP downstream scheduler / modem queue -- CPE -- LAN -- Client
                       ^ deep downstream queue
Client local qdisc backlog: 0 (cannot see ISP)
```

Under load, CPE/ISP telemetry reports climbing downstream queue latency; TCP downloads near capacity; ping to the LAN gateway stays steady while ping to external WAN targets climbs; lightweight GETs and video streams spike concurrently. Another wired Ethernet client on the same WAN sees the identical symptom.

**Bounded conclusion:** Rising RTT during downloads paired with downstream telemetry supports **deep queueing at the ISP/modem**, outside the laptop's qdisc. Without ISP telemetry, state only "suspected downstream queueing" and escalate to the modem/ISP owner rather than claiming certainty from the laptop.

**Design option:** consider ingress shaping/SQM on the CPE slightly below true downstream rate so queueing moves onto controlled hardware (accounting for overhead, NAT, and CPU), or work with the ISP on scheduler tuning. Weigh rate variability and throughput impacts before changing anything.

## 19. Case Study C — Wi-Fi Airtime Contention, Not a WAN Queue

**Simulated context:** A Wi-Fi laptop's video call stutters whenever a colleague downloads files over Wi-Fi; a wired Ethernet host on the same VLAN stays smooth.

### 19.1. Controlled Comparison

```text
Ethernet client -> LAN gateway: RTT p95 2 ms, even while downloads active
Wi-Fi client    -> LAN gateway: RTT p95 200 ms while downloads active
Ethernet client -> WAN endpoint: RTT p95 45 ms
Wi-Fi client    -> WAN endpoint: RTT p95 260 ms

AP radio:
  very high channel utilization
  retries rising for low-PHY-rate clients
WAN egress:
  bitrate only ~40% capacity, low backlog
```

Simulated data shows most latency appears **right on the Wi-Fi access link**. Variables to check: airtime fairness, client signal/SNR, MCS, channel, retries, WMM, roaming, and AP driver/firmware; do not automatically call Wi-Fi latency FIFO bufferbloat since physical radio contention also induces waiting.

### 19.2. Conclusion and Post-Check

Specific root cause is finalized only once radio telemetry ties airtime/retry queues to the exact clients and timestamps while peer APs remain healthy. The Wi-Fi team can optimize channel/capacity/QoS design per procedure; **never** prioritize every packet or buy more ISP bandwidth to fix radio contention.

Verify afterward using live video calls, UDP jitter/loss, Wi-Fi gateway RTT p95, weak vs. strong clients, wired controls, and user impact.

## 20. Case Study D — Firewall CPU Bottleneck Disguised as WAN Bufferbloat

**Simulated context:** When VPN encryption runs under heavy load, cloud ping jumps from 30 to 300 ms while WAN uplink utilization sits at only ~35%. One team suspects insufficient ISP uplink capacity.

### 20.1. Device Evidence

| VPN Gateway Metric | Idle | VPN Peak |
|---|---:|---:|
| Crypto-processing CPU core | 25% | 100% |
| WAN link utilization | 10% | 35% |
| Software queue / input backlog | Low | Clearly rising |
| RTT over VPN p95 | 40 ms | 380 ms |
| Non-VPN RTT from control net | 35 ms | 37 ms |

Queues form **ahead of crypto processing or inside the software dataplane**, not in a deep WAN-port buffer. Faster interface links cannot resolve processing bottlenecks. Check per-core CPU, interrupts, VPN tunnel status, offload counters, and logs; never let 40% system-wide CPU hide one 100%-pinned core.

**Conclusion:** if full telemetry confirms crypto/CPU queueing is the slow hop, owners should evaluate gateway capacity, HA/load distribution, supported offloads, and VPN policy. Never tweak MTU/DSCP or reboot a live firewall without a plan.

## 21. Case Study E — Policer Drops Packets Without Deep Queues

**Simulated context:** Cloud traffic exceeding a 10 Mb/s commitment triggers rising TCP retransmissions and capped throughput, yet loaded RTT climbs minimally. Device F enforces a WAN-zone policer whose `conform`/`exceed`/`drop` counters rise.

```text
Rate offered: 14 Mb/s
Policy rate:  10 Mb/s
Policer:      drops burst traffic above policy
RTT p95:      28 ms idle -> 38 ms loaded
TCP:          more retransmissions / variable goodput
Queue backlog: not necessarily large at policer
```

This fits **policer enforcement/packet loss**, not clear **bufferbloat** (deep queueing delay). Confirm counters and packet drops on the exact hop/flow; physical/link or receiver issues can also drop packets.

Remediation may involve shaping **ahead of** the policer, renegotiating capacity/QoS, or smoothing traffic bursts—always owner-approved. **Never** bypass carrier rate limits or treat every policer drop as misconfiguration.

## 22. Case Study F — ICMP Deprioritized While Applications Remain Un-Delayed

**Simulated context:** A dashboard pinging router R shows 900 ms RTT under load, yet direct voice calls and HTTPS stay normal and the final traceroute hop maintains 25 ms RTT.

### 22.1. Distinguishing Evidence

- Router R rate-limits/deprioritizes **ICMP Echo/TTL exceeded to its control plane** during high CPU/load.
- TCP connect to servers past R and HTTPS TTFB do not climb meaningfully in the same window.
- Data-plane queue delays/counters at R and the edge show no sustained user-traffic backlog.
- Traceroute hops past R show no matching RTT jump.

Concluding "R is causing network-wide bufferbloat because pinging R is slow" is unsupported. **ICMP control-plane delay** exists while data-plane forwarding stays healthy. Verify ICMP response policies and monitor real endpoints rather than turning intermediate traceroute hops into transit SLAs.

## 23. Case Study G — AQM Marks ECN/Drops Yet Latency Improves

**Simulated context:** After an approved SQM change on a lab router, qdisc `ecn_mark`/`dropped` counters rise during bulk uploads while loaded RTT p95 drops from 400 to 55 ms and throughput dips only slightly. A legacy dashboard alerts: "drops mean unhealthy network".

### 23.1. Reading Metrics Properly

| Simulated Metric, Same Load | Before AQM/SQM | After AQM/SQM |
|---|---:|---:|
| Idle RTT p50 | 18 ms | 19 ms |
| Loaded upload RTT p95 | 400 ms | 55 ms |
| Backup TCP goodput | 18.9 Mb/s | 18.1 Mb/s |
| Intentional qdisc marks/drops | Very few (huge queue) | Present (early AQM feedback) |
| VoIP jitter buffer underruns | 12 | 1 |

When endpoints negotiate/support ECN, AQM **marks congestion** instead of dropping eligible packets. For non-ECN traffic, AQM drops early to signal backoff. Thus "higher drops/marks" **does not automatically** mean worse health; inspect **sojourn delay, p95 latency, goodput, user experience, and router resources**.

**Do not overgeneralize:** an AQM config tuned for a steady 20 Mb/s link can cut throughput or bottleneck CPU on another device. Test mixed loads, multiple flows, varied packet sizes, upload/download, VPN overhead, and non-approved edge cases before declaring safety.

## 24. Case Study H — Backend Queue Slows HTTP While Network RTT Stays Flat

**Simulated context:** Users report `/reports` lags during heavy reporting. Wireshark shows a few TCP Retransmissions and the network team plans qdisc tweaks. However:

```text
TCP connect (to same LB):    ~20 ms steady
TCP RTT estimate:            ~18-24 ms idle and under load
TLS handshake:               stable
HTTP /health:                ~100 ms
HTTP /reports:               ~4.5 seconds at load
Backend thread pool queue:   grows at peak
Database worker utilization: ~100%
WAN utilization:             ~20% of link capacity
Router qdisc backlog:        low
```

HTTP response times track the **backend application queue**, not TCP RTT or WAN queues. A few TCP retransmissions may be background noise or unrelated flows. Correlate request IDs, API/LB/backend logs, and DB metrics instead of upgrading bandwidth or enabling CAKE to fix a thread pool.

If a frontend reverse proxy spans multiple IPs/IPv4-IPv6 paths, preserve backend affinity and hostname; otherwise HTTP discrepancies may reflect differing backend pools.

## 25. Decision Workflow from "Slow Under Load" to Bottleneck

### 25.1. Ten Evidence-First Steps

1. **Log business symptoms:** VoIP dropouts, SSH lag, high HTTP TTFB, or low TCP throughput? What are source, dest, VLAN/VPN, IP family, and timestamps?
2. **Idle baseline:** are DNS, TCP, TLS, HTTP normal? Collect idle RTT p50/p95, packet loss, background throughput, and request latencies.
3. **Loaded comparison:** what load, which direction, what rate, sampled concurrently? Do faults appear only near link saturation?
4. **Separate directions:** upload or download causing delay; check WAN egress/downstream, Wi-Fi AP, tunnel, cellular rate, and ACK return path.
5. **Validate probes:** is ICMP rate-limited/deprioritized, do paths/ECMP match the app, do IPv4/v6/proxies differ?
6. **Inspect queues/counters at suspected hops:** backlog/sojourn time, qdisc drops/ECN marks/overlimits, link utilization/bursts, driver errors.
7. **Check compute resources:** CPU/IRQs/crypto, modem/AP radio stats, server receive window, and backend queues.
8. **Correlate packets:** TCP RTT/retransmissions/ACK/SACK/zero window, request IDs, and app latency; avoid capture artifacts.
9. **Narrow hypotheses:** FIFO bufferbloat, policing loss, wireless contention, CPU queues, server queues, or control-plane ICMP?
10. **Approved action, post-check:** minimal scope with rollback; re-measure loaded p95, goodput, user impact, and healthy baseline cohorts.

### 25.2. Decision Flowchart

```mermaid
flowchart TD
  A["App is slow or stutters under load"] --> B["Confirm source/dest, VPN, FQDN/IP, TCP/UDP, time"]
  B --> C["Measure idle and loaded latency on same flow/path"]
  C --> D{"Does loaded RTT/TTFB rise clearly?"}
  D -->|"No"| E["Check app/backend queue, server CPU, client"]
  D -->|"Yes"| F{"Does ICMP reflect data-plane?"}
  F -->|"Uncertain"| G["Correlate TCP/HTTP probes and queue counters"]
  F -->|"Yes"| H["Separate upload/download, gateway/WAN/Wi-Fi"]
  G --> H
  H --> I{"Where is queue or resource bottleneck?"}
  I -->|"WAN/modem"| J["Inspect backlog/sojourn, shaper/AQM, capacity"]
  I -->|"Wi-Fi"| K["Inspect airtime, retries, WMM, radio"]
  I -->|"VPN/firewall"| L["Inspect crypto CPU, queues, policy/offload"]
  I -->|"Backend"| M["Inspect app/DB queues, receive window"]
  I -->|"Unclear"| N["Multi-point captures, counters, path/ECMP"]
  E --> O["Document evidence, limits, open hypotheses"]
  J --> O
  K --> O
  L --> O
  M --> O
  N --> O
  O --> P["Approved change and re-test full control matrix"]
```

This is a **question-framing diagram**. Loaded RTT alone never self-diagnoses; bufferbloat and Wi-Fi airtime contention—or app queues and policer drops—can occur simultaneously. Strong conclusions identify **the specific hop, direction, exact flow, and concurrent evidence**.

### 25.3. Stating Certainty Clearly in Conclusions

- **Observed:** "Upload reached 18.9 Mb/s, RTT p95 climbed from 25 to 480 ms, WAN egress queue backlog grew large in the same window."
- **Supported inference:** "Latency spikes under load are likely driven by queueing at WAN egress."
- **Undetermined:** "Modem/ISP queue telemetry is unavailable and gateway CPU has not been ruled out; FIFO bufferbloat policy is not yet proven root cause."
- **Proven conclusion:** "Paired captures/queue sojourn on device R and counters/link rates show interactive packets waiting extensively at R egress when bulk flows fill the queue; after an approved change on R, loaded p95 improved and control traffic did not degrade."

Never slap **bufferbloat** onto every network jitter event, nor call **one AQM drop** "data loss" for an unrelated app failure.

## 26. Practice Exercises with Answers

**Exercise 1.** 10 Mb/s link, 1,500 B packet. What is serialization time excluding L2 overhead?

*Answer:* `1500 × 8 ÷ 10,000,000 = 0.0012 s = 1.2 ms`. This is not path RTT and excludes framing/queueing/propagation.

**Exercise 2.** A FIFO queue holds 1,000,000 B waiting at a 10 Mb/s egress. How long does draining those bits take uninterrupted?

*Answer:* `1,000,000 × 8 ÷ 10,000,000 = 0.8 s`. Individual packets may not wait exactly 0.8 s when multiple classes/flows schedule or new arrivals continue.

**Exercise 3.** A 20 Mb/s link has 50 ms baseline RTT. Roughly what is BDP in decimal?

*Answer:* `20,000,000 bit/s × 0.05 s ÷ 8 = 125,000 B ≈ 125 KB`. BDP is ideal path in-flight data, **not optimal router queue size**.

**Exercise 4.** RTT p50 jumps from 20 ms idle to 250 ms during upload. Can you immediately conclude "bufferbloat at the ISP uplink"?

*Answer:* Not yet. The large loaded delta fits queueing, yet you must rule out ICMP rate-limiting, Wi-Fi, VPN CPU, route shifts, and inspect queue telemetry at the exact bottleneck/direction.

**Exercise 5.** Ping to the LAN gateway over Wi-Fi jumps to 200 ms during downloads while Ethernet to the gateway stays 1 ms. Next checks?

*Answer:* Check AP airtime utilization, RSSI/SNR, retries, channel, MCS, WMM/firmware, and compare Wi-Fi vs. Ethernet. Never assume WAN bufferbloat is the sole cause.

**Exercise 6.** Pinging router R at hop 3 spikes to 900 ms while the final hop stays 25 ms. Does that prove R slows transit traffic?

*Answer:* No. The router may rate-limit ICMP TTL Exceeded replies on its control plane while transit data forwarding runs cleanly. Compare real-destination RTT, synthetic TCP/HTTP, and queue counters.

**Exercise 7.** `tc -s qdisc show dev eth0` on a laptop shows backlog 0, yet downloads spike WAN RTT. Are all queues ruled out?

*Answer:* No. Queues may sit in the downstream ISP/modem, AP firmware, another gateway, or hardware rings invisible to local qdisc. Measure on the right device/path.

**Exercise 8.** An AQM qdisc logs `dropped=100` and `ecn_mark=300` during a loaded window while RTT p95 drops sharply. Is the path failing worse?

*Answer:* Not necessarily. AQM proactively drops/marks to signal congestion and bound queue delay; evaluate user experience, TCP goodput, flow ECN support, and concurrent counters.

**Exercise 9.** A 10 Mb/s policer drops bursts when offered 14 Mb/s; RTT climbs only 10 ms. Is bufferbloat the best hypothesis?

*Answer:* No. This fits **policer-induced loss**; check matching rules/counters and byte/packet drops, and consider shaping ahead of the policer per design.

**Exercise 10.** WAN link sits at 35%, VPN gateway crypto CPU hits 100% on one core, and software queues grow. Will upgrading the ISP uplink fix it?

*Answer:* No. The current bottleneck looks like CPU/crypto processing; inspect per-core CPU, offload, tunnel telemetry, and gateway capacity planning.

**Exercise 11.** TCP download is slow and Wireshark shows repeated `ZeroWindow` from the client. What does that indicate?

*Answer:* The client is advertising a zero receive window, throttling the sender. Inspect app read paths, buffers, CPU/disk/backpressure rather than blaming WAN packet loss.

**Exercise 12.** TCP throughput nears link capacity yet SSH RTT rises by 600 ms. What refutes "network is healthy because throughput is good"?

*Answer:* High throughput shows only that the link is busy moving bulk data; deep FIFO queues can create **bufferbloat** delaying interactive traffic. Always measure loaded latency and real apps.

**Exercise 13.** On the same network, TCP `iperf3` on port 5201 shows steady RTT while HTTPS port 443 is very slow. Can you conclude HTTP server queues are slow?

*Answer:* Not yet. Ports/QoS/routes/ECMP/LBs/proxies/TLS backends can differ. Pin endpoint, SNI, and route/5-tuple where feasible, inspecting HTTP request IDs and counters.

**Exercise 14.** Which direction is `iperf3 -c ... -R`?

*Answer:* In `iperf3` TCP reverse mode, **the server sends bulk data toward the client** (download from client view); still inspect output/version and remember ACKs travel the reverse way. Run only with authorization.

**Exercise 15.** How do shaping and policing differ?

*Answer:* Shapers generally **queue and pace packets** to a target rate; policers generally **drop/remark traffic** exceeding rate/burst profiles. Both impact throughput/loss depending on implementation; mis-sized or deep-queued shapers raise delay, while policers tend to burst-drop.

**Exercise 16.** Do FQ-CoDel/CAKE increase an ISP's physical speed?

*Answer:* No. They manage queues/fairness and can shape to keep the bottleneck under local control, lowering loaded delay; they consume CPU and reduce throughput if configured too low.

**Exercise 17.** Ping RTT `p95−p50` is 80 ms. Can you call that 80 ms RTP jitter?

*Answer:* No. That is the spread between two RTT percentiles; RTP jitter measures interarrival spacing variation using a different formula and direction. State metric type and formula clearly.

**Exercise 18.** After enabling SQM in a lab, HTTP p95 drops from 1.5 s to 0.35 s while backup throughput drops from 20 to 15 Mb/s. Can you declare optimization complete?

*Answer:* Not yet. Weigh required backup speed, overhead, router CPU, QoS fairness, UDP/VoIP, all sources, and load rights; the shaper rate might be set too low, wasting capacity. Decide against business SLOs and change criteria.

**Exercise 19.** A sender host PCAP shows a 64 KB TCP packet on a 1500 MTU NIC. Does this prove bottleneck queues hold 64 KB frames?

*Answer:* No. TSO/GSO lets pre-segmentation captures see large buffers; inspect wire packets or account for offloads. Nor can you calculate queueing delay directly from large `tcp.len` in a host PCAP.

**Exercise 20.** During uploads, `mtr` shows 30% loss at one hop yet 0% at the destination; blame packet loss at that hop?

*Answer:* No. Intermediate hops can rate-limit ICMP TTL Exceeded replies while forwarding transit traffic normally. Check end-to-end probes, live app flows, and device counters.

**Exercise 21.** Loaded RTT rises from 30 to 350 ms and WAN queue backlog climbs, yet VPN gateway CPU is also 100%. Blame WAN queue bufferbloat alone?

*Answer:* No. **Both processing bottlenecks and WAN queues** could be active. Measure queues pre/post-crypto, per-core CPU, egress rate, and packet timings to separate directional mechanisms.

**Exercise 22.** An FQDN has both A and AAAA, and client IPv6 takes a different ISP route than IPv4. Pool IPv4 and IPv6 latency samples into one p95?

*Answer:* No, if isolating path-specific causes. Group by address family, IP, path/source, proxy, and load conditions; pooling hides differences.

**Exercise 23.** Backup uploads hurt voice, and pings return to baseline once backups stop. Is WAN queueing proven as the sole cause?

*Answer:* Not yet. Load correlation is valuable, yet check AP/WAN queues, gateway CPU, traffic classes, app metrics, and wired/other-site controls. It becomes highly probable if queue sojourn climbs and recovers in sync.

**Exercise 24.** On a CAKE qdisc, `overlimits` climbs while `dropped` stays low. Is `overlimits` packet loss?

*Answer:* No. Shaping generates `overlimits` whenever packets are **delayed** to obey the rate cap, not necessarily dropped. Check exact qdisc/driver counter definitions.

**Exercise 25.** If allowed only to observe without generating load, how can you still test for bufferbloat?

*Answer:* Collect latency and queue/counter metrics concurrently during a **legitimate scheduled backup or live workload**, logging timestamps, rates, and directions, comparing before/after and app metrics. No active traffic generation is required when outside test scope.

## 27. Loaded Latency Incident Report Template

The template below illustrates documenting **symptoms, methodology, evidence, limits, and post-checks**—not results from a live environment.

| Field | Illustrative Simulated Data |
|---|---|
| Ticket/owner | INC-NETPERF-008, Network Operations |
| Time/timezone | 2026-12-08T10:00:00+07:00 to 10:15 |
| Business symptom | VoIP stutters, SSH lags during backup uploads |
| Scope | Multiple Ethernet hosts at site; another site unaffected |
| Source | C1 `192.0.2.10`, VLAN20, no VPN |
| Destination | WAN test host `198.51.100.20`, identical IPv4/path and test |
| DNS/proxy | Target IP pinned, no proxy in RTT checks |
| Assumed bottleneck link | Gateway G WAN uplink, 20 Mb/s usable |
| Baseline RTT | 60 samples, p50 20 ms, p95 28 ms |
| Loaded RTT | 60 samples, p50 210 ms, p95 520 ms |
| Loaded delta p50 | +190 ms over baseline (RTT delta only) |
| Load during fault | Backup upload ~19 Mb/s, near capacity |
| Local LAN RTT | C1→G ~1 ms both idle and loaded |
| HTTP/VoIP telemetry | TTFB climbs, VoIP jitter buffer events align in time |
| Queue telemetry | G WAN egress backlog/sojourn rises sharply; timestamped |
| NIC/physical | No significant CRC/FCS error deltas in window |
| Gateway CPU | Nowhere near saturation; per-core verified |
| TCP | Some retransmissions, not treated as absolute loss rate |
| ICMP policy | Data-plane control probes match; no severe rate-limit seen |
| Isolated cause | Deep queueing at WAN egress while backups saturate uplink |
| Ruled-out hypotheses | Local Wi-Fi, gateway CPU, backend-only |
| Limitations | ISP modem queue and IPv6 flows not measured |
| Proposed action | Owner to evaluate shaping/AQM/fairness or backup scheduling |
| Approval/rollback | Change ID and rollback criteria confirmed by owner |
| Post-check | Loaded p95 down, VoIP clean, backup goodput acceptable, controls OK |
| Security/ops | No firewalls opened or QoS policies disabled out of scope |

### 27.1. Phrasing Conclusions by Certainty Level

**When only loaded RTT rise is observed:**

> "During backup uploads, RTT p95 from C1 to the same endpoint climbed from 28 to 520 ms and returned near baseline once load stopped. Behavior matches **latency spikes under load**, yet queue location has not been identified and ICMP control-plane, VPN/CPU, or non-equivalent sources remain unexcluded. Add WAN egress queue telemetry, same-path TCP/HTTP RTT, and CPU/modem counters."

**When queue-hop evidence exists:**

> "Between 10:05–10:10, G WAN egress ran near full capacity while queue backlog/sojourn delay climbed alongside RTT p95 and VoIP jitter buffer events, whereas LAN RTT and gateway CPU stayed flat. Correlated application and queue telemetry **supports concluding that WAN egress queueing delay slows interactive traffic at this site**. Any approved AQM/shaping change will be verified under mixed load with post-change throughput and latency criteria."

Never generalize one flow's test to claim **all sites suffer bufferbloat**. With only client captures and zero qdisc/modem counters, write "suspected queueing" instead of entering root cause "FQ-CoDel disabled".

### 27.2. Post-Change Acceptance Criteria

- **Latency:** compare identical RTT p50/p95/p99 and sample counts under equivalent load—never cherry-pick one clean ping.
- **Applications:** VoIP jitter/loss, SSH responsiveness, or HTTP TTFB/total improves for the exact affected requests/sources.
- **Throughput/goodput:** bulk uploads/downloads still meet business targets; never sacrifice excessive throughput just for a pretty RTT graph.
- **Fairness/QoS:** verify interactive vs. bulk, prioritized vs. unprioritized traffic, ensuring peer sources/SSIDs/VLANs do not starve.
- **Bottleneck state:** confirm bottleneck backlog/sojourn/counters behave cleanly; evaluate ECN marks/AQM drops as intended.
- **Stability:** verify idle, peak, post-load recovery, VPN reconnect/failover, or Wi-Fi roaming if relevant; retain before/after baselines and rollback.

### 27.3. When to Stop Blaming the Network

If TCP connect/RTT/queues look normal while app logs show DB/thread pool latency spikes, stop forcing a qdisc explanation. If mid-hop ICMP lags while data-plane endpoints stay fast, leave the router alone. If issues vanish off Wi-Fi, hand off to the wireless team. Every pivot in hypothesis must follow **new evidence**, not "this tool found nothing so try another tool".

## 28. Bufferbloat Verification Checklist and Summary

- [ ] Documented specific business symptoms, source/dest/IP family, VPN/proxy, timing, and blast radius.
- [ ] Identified **path and load direction** (upload/download), suspected bottleneck, usable capacity, and overhead.
- [ ] Collected **idle baseline** and **loaded** stats on identical source–dest, probe type, and close timestamps.
- [ ] Recorded sample counts and **p50/p95/p99/max/loss**, never a single ping or mean.
- [ ] Remembered RTT covers both directions + responder processing, never splitting one-way queues from ping alone.
- [ ] Correlated ICMP latency with TCP connect/HTTPS TTFB or real apps, accounting for ICMP rate limiting.
- [ ] Distinguished normal busy-link **queueing** from **bufferbloat** and short burst-absorbing queues.
- [ ] Applied serialization delay and queue-drain math with proper byte/rate units without confusing BDP with optimal queue depth.
- [ ] Inspected **qdisc backlog/sojourn**, drops/marks/overlimits on the exact device where authorized.
- [ ] Avoided assuming "zero queues" from a local qdisc when bottlenecks sit in modems, ISPs, Wi-Fi APs, or clouds.
- [ ] Checked link utilization, FCS/CRC errors, TCP retransmissions, drops/ECN marks, and exact timestamps in the same window.
- [ ] Checked **CPU/IRQs/crypto**, NIC offloads, software queues, and variable link rates—especially over VPNs.
- [ ] Compared Wi-Fi vs. Ethernet when suspecting airtime contention/retries.
- [ ] Distinguished **shapers** (buffer/pace) from **policers** (drop/remark) and AQM (proactive mark/drop).
- [ ] Remembered FQ-CoDel/CAKE cut queueing latency without **increasing physical capacity**.
- [ ] Never called a single AQM drop, rising `overlimits`, or one PCAP TCP Retransmission a network fault alone.
- [ ] Checked QoS/DSCP/WMM policies and verified whether app flows receive intended priority.
- [ ] Restricted `iperf3`/UDP load tests to **authorized scope, rate, and duration**; never flooded production links arbitrarily.
- [ ] Remembered TCP/TLS/HTTP/backend queues can cause lag unrelated to WAN bufferbloat.
- [ ] Separated **observations, hypotheses, proven causes, and measurement limits** in conclusions.
- [ ] Ensured approved changes have **rollback**, checking user experience and goodput in both the offending and peer directions.
- [ ] Re-verified previously healthy cohorts, Wi-Fi/WAN/VPN paths, and monitored as peak load returned.

### Key Takeaways

A link can **run near full capacity while lagging by hundreds of milliseconds**. Whenever packets enter a bottleneck faster than it drains, queues build; if buffers are deep and stay full, **bufferbloat** forces interactive traffic to wait behind bulk transfers. Conversely, proactive AQM drops/ECN marks can signal **healthy active queue management** rather than degraded links.

Proper diagnosis **holds source–destination and apps consistent, compares idle vs. loaded latency across upload/download, inspects queues at the bottleneck, correlates packets/counters with CPU and business logs, separates Wi-Fi/ISP/policer/CPU/backend causes, and then applies approved changes**. Never conclude from a raw speed test, one mid-hop ping, or an isolated RTT chart; verify recovery using both **latency under load** and **goodput plus real user experience**.
