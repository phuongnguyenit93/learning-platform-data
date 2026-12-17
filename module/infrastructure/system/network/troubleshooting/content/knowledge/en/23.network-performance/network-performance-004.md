# Measuring Packet Loss, Jitter, and Impact by Application Type

Users report that video meetings "freeze intermittently", while a download speed test still hits several hundred Mb/s. An engineer runs `ping` 10 times, receives all 10 replies, and concludes the network has no faults. In another case, `mtr` displays 60% "loss" at an intermediate router while the destination hop loses zero packets; operations prepares to replace that router. **Both conclusions lack sufficient evidence:** throughput, packet loss, jitter, latency, retransmissions, request error rates, and individual application behavior represent distinct perspectives.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. The objective is to measure and explain **packet loss**, **delay variation (jitter/packet delay variation)**, and **impact by application type**, connecting them to the diagnostic workflow across DNS, IP/routing, TCP/UDP/QUIC, TLS, HTTP, and application logs. We will define scope and measurement points, compare both transmission directions, collect packets/metrics, isolate the troubled boundary, and **never change configurations by guesswork**.

> **Environment and safety:** addresses `192.0.2.10`, `198.51.100.20`, `203.0.113.10`, `2001:db8::/32` below are for documentation only. Names like `voice.demo.example` or `api.demo.example` are example hostnames, not guaranteed to exist. Test only against authorized endpoints and paths. Load/UDP tests can consume bandwidth and disrupt production traffic; prefer passive measurement and low-load active probes with proper limits on rate, duration, destination, and approval.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **packet loss**, **reordering**, **duplication**, **corruption**, **delay**, **RTT**, **one-way delay**, **jitter**, **throughput**, and **application error rate**.
2. Compute packet loss ratio over a window with matched sent/received counts, explaining **sample size, interval, error margins, directionality, and loss bursts**.
3. Distinguish **RTT variation in ping** from **IP packet delay variation (IPDV/PDV)** and **RTP interarrival jitter**; avoid directly comparing values with differing definitions.
4. Design measurements matching the **protocol, packet size, bitrate, direction, QoS class, interface, path, workload, and timing** of the real application.
5. Use common tools such as `ping`, `mtr`/`traceroute`, `iperf3`, `tcpdump`, Wireshark/TShark, RTP/RTCP, WebRTC stats, TCP/QUIC metrics, and HTTP/gRPC logs within authorized scope.
6. Explain the impact of loss/jitter on **VoIP/RTP, video conferencing, live streaming, real-time gaming, TCP file transfer, HTTP/APIs, gRPC streaming, and QUIC**.
7. Separate on-path loss, missing ACKs, local capture drops, ICMP rate limiting, TCP retransmissions, bufferbloat, MTU/PMTUD, and application stalls.
8. Build a comparative timeline tying user experience to network/host/application metrics; recognize when data supports a hypothesis without yet proving cause.
9. Write a report stating problem boundaries, confidence levels, owners, and post-fix verification for approved changes.

## 2. There Is No Single "Good Network" Number for Every Application

A link with high throughput yet **high jitter** may still perform well for buffered, TCP-acknowledged file downloads, while making real-time voice choppy or inflating talk delay. A path with 0.1% loss over several hours may go unnoticed in web browsing, yet a **15-packet consecutive burst** right during a video call can freeze video. Conversely, a router that does not reply to pings promptly can show "loss" at an intermediate hop while forwarding transit packets normally.

| Metric | What It Measures | Does Not Automatically Prove |
| --- | --- | --- |
| **Loss ratio** | Fraction of expected packets not reaching receiver in window/definition | Exact hop where packets vanished; app failure |
| **RTT** | Round-trip time of a probe/ACK | One-way delay; server processing time |
| **Jitter/PDV** | Variation in **packet delay** per a specific definition | Average latency; packet loss rate |
| **Throughput/goodput** | Rate of bits/bytes or useful data delivered | Real-time quality or queue-free network |
| **Reordering** | Packets arriving out of send order | Permanent packet loss; guaranteed app failure |
| **TCP retransmissions** | Sender resending TCP byte ranges | Original segment definitely lost on wire |
| **HTTP/gRPC error/latency** | Outcome and duration of an application transaction | Network is the sole cause |
| **RTP/RTCP reports** | Observed gaps, jitter, fraction/cumulative loss per RTP | Identical to IP-link loss; absolute end-to-end audio quality |
| **WebRTC freeze/glitches** | Quality at media/application pipeline | Caused by packet loss rather than decode/CPU/frame pacing |

**Principle:** start from real SLOs/symptoms, then pick metrics suited to the application type. Never apply one fixed jitter/loss threshold across all networks, codecs, playback buffers, or devices.

## 3. Foundational Terms: Delay, Packet Loss, and Continuity

### 3.1. Packet Loss

A packet is considered lost in a **given measurement** when sent by the sender and **not recorded by the receiver** within the defined timeout/window. This definition must specify:

- **Send and receive points:** app socket, NIC egress, router queue, WAN capture, receiver NIC, or app decoder can yield different counts.
- **Protocol:** ICMP Echo Reply, sequenced UDP test datagram, RTP packet sequence, TCP byte stream/ACK, QUIC packet numbers.
- **Direction:** client→server and server→client may take different paths, policies, and loads.
- **Deadline:** packets arriving **too late** may be received by the network yet discarded as unusable by an RTP jitter buffer/application.
- **Observability:** a packet missing from a PCAP may result from capture/filter/offload/dropped capture rather than transit loss.

Packet loss can arise from **queue overflow under congestion**, weak Wi-Fi radio/interference, interface errors, firmware/driver bugs, policing, policy drops, NAT/conntrack, ECMP paths, PMTU, or overloaded devices/OSes. Never assign a cause solely from a `loss%` figure.

### 3.2. Latency and RTT

**One-way delay** from A→B is the time a packet takes to travel from send point A to receive point B. It includes propagation, serialization, queueing, processing, and potentially scheduling delay depending on measurement hooks. Measuring with two independent clocks requires **time synchronization and clock error accounting**.

**Round-trip time (RTT)** is the time from A emitting a probe/segment until A receives the corresponding reply. `ping` typically measures ICMP Echo Request→Reply, not "HTTP request time", and **cannot determine one-way delay** if forward and return paths are asymmetric.

For example, an 80 ms RTT may consist of 20 ms forward + 60 ms return; **do not divide by two** into 40 ms each way in diagnostic reports unless symmetry is known.

### 3.3. Packet Delay Variation (Jitter)

"Jitter" is widely used yet has **multiple definitions**:

- **IPDV (IP Packet Delay Variation):** difference in one-way delay between two selected packets, such as consecutive packets; can be **negative, positive, or zero** depending on subtraction order.
- **PDV:** delay variation relative to a reference (such as minimum observed delay) per standard/measurement definition.
- **RTP interarrival jitter:** smoothed estimate of arrival-time variation relative to send timestamps of RTP packets, per RFC 3550; measured in **RTP timestamp ticks**, requiring conversion to seconds/ms via clock rate.
- **Ping RTT variation:** spread of RTT probes (range, stddev/mdev, interquartile range, or consecutive differences); a proxy for round-trip time stability, **not directly one-way/RTP jitter**.

If two dashboards both report "jitter=12 ms" while one measures **p95 RTT deviation** and the other measures **RTP RFC 3550**, do not compare them directly or combine them into one SLA figure.

### 3.4. Reordering, Duplication, and Corruption

- **Reordering:** packet 103 arrives before packet 102; packet 102 may still arrive afterward. Counting a gap the instant 103 arrives and declaring 102 lost creates false loss.
- **Duplication:** one packet received twice due to retransmissions, path duplication, or double capture; must not be counted twice in **unique packets delivered**.
- **Corruption:** data fails an integrity check at some layer; usually dropped at L2/IP/TCP/UDP/application. Requires counters/checksum evidence rather than trusting a "bad TCP checksum" on a host capture caused by checksum offload.
- **Late arrival:** valid packet arriving after its playback deadline; in media, this may be treated as **effective loss** by the jitter buffer.

## 4. Basic Math: Measuring Loss on the Right Sample

For a test stream with unique packet sequences and a clear end window:

\[
\text{Loss rate}=\frac{N_{\text{sent}}-N_{\text{unique received}}}{N_{\text{sent}}}\times100\%.
\]

For example, 10,000 sequenced UDP datagrams sent, receiver logs **9,930 unique sequence numbers** after waiting long enough for late packets and deduplicating:

\[
N_{\text{lost}}=10\,000-9\,930=70;\qquad
\text{Loss}=70/10\,000\times100\%=0.7\%.
\]

This is the **UDP probe loss from sender to receiver in that exact window**, not automatically return loss, ICMP loss, or loss across all applications.

### 4.1. Why Not Simply Count Packets Seen by Wireshark?

Sender captures may include **retransmissions** or duplicate packets from interfaces/veths; receiver captures may miss packets due to capture drops. With TCP, "TCP segments missing at receiver" does not automatically equal packet loss: TCP retransmits the same **byte sequence** in differently sized segments, TSO/GRO alters segment boundaries, and ACKs can cover multiple segments. For UDP tests, use the **tool/app sequence field** to count unique datagrams.

### 4.2. 0/10 Differs from 0/10,000

Pinging 10 times and receiving all 10 yields an observed loss rate of **0% over 10 trials**, not proof that true long-term loss is 0. Assuming independent Bernoulli trials, the rough "rule of three" for 0 failures gives a **~95% one-sided upper bound \(\approx 3/n\)**:

| Lossless Trials | Rough 95% One-Sided Loss Upper Bound (if Independent) |
| ---: | ---: |
| 10 | ~30% (rough approximation, inaccurate at small n) |
| 100 | ~3% |
| 1,000 | ~0.3% |
| 10,000 | ~0.03% |

For small n, use **exact binomial confidence intervals** rather than relying on approximations. In real networks, loss often **correlates in bursts**, so probes are not independent; bounds built on Bernoulli assumptions can mislead. Better practice is sampling across **sufficient duration and peak hours**, stating conditions, and examining burst structure.

### 4.3. Distinguishing Loss Ratio from Loss Bursts

Two streams both lose 10/1,000 packets (1%), yet:

```text
Stream A:
  ... x ... x ... x ... x ... x ... (ten scattered losses)

Stream B:
  ... xxxxxxxxxx ...              (one burst of 10 consecutive packets)
```

RTP audio packetized every 20 ms loses **roughly 200 ms of consecutive audio** during a 10-packet burst (assuming 20 ms payload per packet and no recovery), usually perceived far worse than 10 scattered losses partially masked by PLC/FEC. **200 ms is an example**, not universal across codecs/packetization intervals. Report **maximum consecutive loss**, burst durations, and timing relative to the app rather than average loss alone.

### 4.4. Sliding Windows and Percentiles

0.1% loss across a day can hide a 10-second window that was nearly unusable. Report:

1. Total packets/samples, direction, protocol, size, send rate.
2. Interval duration (e.g., 1 s/10 s/1 min) and lost count **per window**.
3. Burst count, maximum burst length, and p95/p99 interval loss if windows suffice.
4. Separate late/reordered/duplicate ratios.
5. Application events matching the exact timestamps (RTP jitter buffer discard, WebRTC freeze, TCP RTO, HTTP timeout).

**Percentiles of per-window loss rates** differ from **overall pooled packet loss**. If windows vary widely in packet count, never take an unweighted mean of window loss rates and call it total packet loss.

## 5. Time-Series Jitter: Arithmetic Examples

### 5.1. One-Way IPDV with Evenly Spaced Sends

Suppose a sender emits 5 packets every 20 ms, with measured one-way delays at reception (clocks calibrated in this example):

| Packet | Send Time (ms) | Receive Time (ms) | One-Way Delay (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 40 | 40 |
| 2 | 20 | 62 | 42 |
| 3 | 40 | 78 | 38 |
| 4 | 60 | 109 | 49 |
| 5 | 80 | 123 | 43 |

Consecutive **delay differences** \(d_i-d_{i-1}\) are **+2, −4, +11, −6 ms**. This is the signed IPDV series choosing consecutive packets. Taking absolute values gives **2, 4, 11, 6 ms**; **mean absolute difference** is \((2+4+11+6)/4=5.75\) ms.

**Specify the exact definition:** "mean absolute adjacent IPDV = 5.75 ms across 5 simulated packets" differs from "RTP interarrival jitter = 5.75 ms", sample standard deviation of delays, and p95 RTT. A 5-packet sample is strictly pedagogical, insufficient for production statistics.

### 5.2. RTP Interarrival Jitter (per RFC 3550)

RTP uses media-clock timestamps and arrival times converted to the same clock units. For two packets \(i,j\), let \(S\) be sender RTP timestamp and \(R\) be receiver arrival timestamp in identical units:

\[
D(i,j)=(R_j-R_i)-(S_j-S_i).
\]

The receiver updates the estimated jitter value (algorithmic summary from RFC 3550):

\[
J\leftarrow J+\frac{|D(i-1,i)|-J}{16}.
\]

This smooths differences between **interarrival spacing** and send-time spacing; it is **not a simple arithmetic mean**. RTP jitter in RTCP Receiver Reports is typically stored in **RTP timestamp units**; for example, at an audio clock rate of 48,000 Hz, J=480 ticks converts to **10 ms** via \(480/48\,000\times 1000\). Codecs/clock rates vary; do not blindly divide by 48,000.

**Important note:** if packets are lost, reordered, or sent irregularly, receiver stats/algorithms must follow valid RTP handling; RTP timestamps do not always match wall-clock time directly. Never read RTCP's jitter field as "ms" without knowing the clock rate and tool definition.

### 5.3. Ping RTT Variation Is Not RTP Jitter

Example of 5 ping RTTs: **20, 22, 19, 75, 21 ms**. Average RTT is \(157/5=31.4\) ms, while the 75 ms spike stands out. Range is \(75-19=56\) ms. Some `ping` implementations report `mdev`/stddev of RTT via specific formulas; Windows typically outputs only min/max/avg in summaries without the same `mdev` field.

These figures describe **ICMP probe RTT**. They identify neither which direction varied nor UDP media stream RTP jitter, particularly if ICMP is rate-limited or media gets distinct DSCP priority.

## 6. Measure by Direction, Point, and Time

A real-time app may send audio/video media **uplink** from client to SFU/edge while receiving multiple streams **downlink**. Wi-Fi uplinks face contention, ISP downlinks face shapers, or return routes are asymmetric; a client→gateway ping cannot describe the full picture.

```mermaid
flowchart LR
    C["Client / endpoint"] --> W["Wi-Fi / LAN"]
    W --> R["CPE / VPN / NAT"]
    R --> I["ISP / WAN"]
    I --> E["Edge / SFU / API"]
    E -. "Return path may differ" .-> I
    I -.-> R
    R -.-> W
    W -.-> C
```

| Measurement Point | What You Know for Certain | Avoid Over-Inferring |
| --- | --- | --- |
| Client sender app log | How many messages app enqueued/sent (API-dependent) | NIC definitely put every packet on wire |
| Client NIC egress PCAP | Packet appeared at capture hook pre/post OS stack | Packet crossed next router |
| AP/router ingress | Device received frame/packet | ISP received it |
| WAN egress NAT/VPN | Packet reached observed WAN hop | Remote endpoint actually received it |
| Remote NIC ingress PCAP | Packet reached server capture interface | Application read/decoded it properly |
| Receiver app/RTP stats | App received usable media/messages per definition | Separating wire loss from late discard without details |
| Server response egress | Response was emitted at that point | Client received the response |

**Isolation rule:** find the last point **confirmed to have the packet** and the first next point **missing it after verifying filters/capture coverage**, rather than calling one tool's `loss%` the root cause.

### 6.1. Timestamps Must Align with Events

Record ISO 8601 timestamps with timezone alongside milestones: **call started, user hears glitch, RTP lost packets, jitter-buffer drops, Wi-Fi retries, interface queue drops, WAN utilization, TCP RTO, API error**. Clocks must be synchronized to correlate devices. If clocks drift 2 seconds apart, a 300 ms spike easily gets matched to an unrelated event.

### 6.2. One Clean Snapshot Does Not Prove Zero Loss Earlier That Day

If a call glitched at 09:05 yet `ping` ran at 11:00, 0 loss/100 pings applies only to **conditions at 11:00**, not disproving the 09:05 incident. Schedule authorized active probes during fault windows or leverage existing passive telemetry: RTCP XR, WebRTC `getStats`, WAN queue counters, and TCP/QUIC endpoint logs.

## 7. Designing Measurements: Four Non-Negotiable Axes

### 7.1. Choose the Right Protocol

- **ICMP ping:** good for reachability/RTT probes and basic loss, yet ICMP may be firewalled/rate-limited and handled differently than app traffic.
- **UDP probes/iperf3 UDP:** useful for one-way UDP datagram loss/jitter to a test server, yet does not automatically share QoS/path with RTP/QUIC.
- **RTP/RTCP/WebRTC metrics:** closest to voice/video experience; shows jitter, lost packets, jitter buffers, concealed samples, and freezes depending on API.
- **TCP transfers/metrics:** measures retransmissions, RTT, RTO, receive window, cwnd/goodput; TCP hides packet loss via retransmissions so apps may not directly see "packet lost".
- **QUIC/HTTP/3:** recovery and ACK/loss at QUIC transport are encrypted; use `qlog`/endpoint metrics rather than TCP retransmission filters.
- **HTTP/gRPC client metrics:** request/stream latency, deadlines, retry attempts, status; failures may stem from DNS/TLS/app rather than packet loss.

### 7.2. Choose Packet Size, Send Rate, and Payload Pattern

A 64-byte packet pinged once per second **does not represent** ~1,200-byte video UDP packets at hundreds of packets/second or large HTTP responses. Packet size affects serialization/PMTU, queue behavior, and Wi-Fi airtime. Burstiness and bitrate also shape congestion: a smooth 2 Mbps stream differs from a stream averaging 2 Mbps via 20 Mbps bursts.

For fair comparisons, record **IPv4/IPv6, byte layer (IP packet/UDP payload/RTP payload), DF/PMTU, DSCP/ECN, send interval/bitrate**, and encapsulation overhead (VPN/VXLAN) as needed.

### 7.3. Choose the Exact Path and Endpoint

Testing to a LAN router checks one segment, not the ISP/edge. Testing to a public test server in another region may traverse a completely different route than the real service. With split tunnels/proxies/VPNs, **ICMP probes may bypass the VPN** while voice/app traffic traverses the tunnel, or vice versa. Inspect source interface, route, DNS-selected IP, NAT egress, proxy path, target region, and whether the app uses multiple media relays.

### 7.4. Choose Duration and Sample Size

A 5-second test can miss periodic Wi-Fi power-save or peak-hour queues. An hour-long average can mask bursts. Design with **short windows** (1–10 s per cadence), **long trends** (5–60 min per symptom), baseline vs. incident comparisons, and adequate packet counts. There is no universal statistical threshold without knowing distribution, packet spacing, and SLO.

## 8. Ping: Useful Measurements and Limits

### 8.1. Linux/macOS Low-Traffic Read-Only Examples

```bash
# ICMP Echo to authorized lab endpoint; 100 probes, 0.2 s interval
ping -c 100 -i 0.2 198.51.100.20

# Select IPv6 when the authorized test endpoint has real IPv6
ping -6 -c 100 -i 0.2 2001:db8::20

# If route/source matters: check source/egress without sending probes
ip route get 198.51.100.20
ip -6 route get 2001:db8::20
```

Example addresses are TEST-NET; **replace with an authorized endpoint** before running. `-c` and `-i` are standard Linux flags; macOS/BSD differ in syntax and privileges for intervals. Some networks restrict ICMP, so **ICMP loss does not prove media/app loss**. `ping` can also suffer OS/VM scheduling delays, especially at very short intervals.

### 8.2. Windows Examples

```powershell
# 50 ICMP Echo probes, only with authorization for target
ping -n 50 198.51.100.20

# Check IPv6 if real test endpoint replaces documentation address
ping -6 -n 50 2001:db8::20

# TCP connect is a separate test; does not measure packet loss
Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed
```

Windows `ping -n` sets Echo Request count; summary prints sent/received/lost and min/max/average RTT. `Test-NetConnection` success confirms only TCP connect at that instant; it provides no "TCP/443 loss rate" and does not verify TLS/HTTP.

### 8.3. Interpreting Results from 100 Probes

Hypothetical summary:

```text
100 packets transmitted, 98 received, 2% packet loss
rtt min/avg/max/mdev = 18.0/25.0/110.0/15.0 ms
```

We only know **2/100 Echo Replies were not received during that test** and received RTT varied. We do not know whether Echo Requests or Echo Replies dropped, nor whether the 110 ms peak came from uplink or downlink queueing. ICMP rate limiting, host scheduling, middleboxes, or remote ICMP control planes can also affect results.

**Do not equate `mdev=15 ms` with "RTP jitter=15 ms".** That is the RTT sample dispersion metric for that specific tool.

### 8.4. Large Pings Can Probe MTU Yet Require Care

If small packets succeed while large ones fail, consider MTU/PMTUD, packet fragmentation policy, or tunnel overhead. Do not send aggressive large/DF payloads to production without authorization. Size/DF flags **differ across Linux/Windows/IPv4/IPv6**; verify payload vs. total IP packet size, ICMP Fragmentation Needed/IPv6 Packet Too Big, and remote policy beforehand. **Packet loss occurring only at one size** is not general congestion loss.

## 9. MTR, Traceroute, and the ICMP Rate-Limiting Trap

`mtr`/`traceroute` send probes with controlled TTL/Hop Limit to elicit ICMP Time Exceeded from routers. These results show **how routers answer control-plane probes**, not necessarily how they forward data-plane traffic.

### 9.1. Linux Examples

```bash
# 100-round report; requires mtr installed and authorized target
mtr -r -c 100 198.51.100.20

# TCP SYN probes to service port, if mtr build supports it
mtr --tcp -P 443 -r -c 100 198.51.100.20

# traceroute using ICMP or TCP depending on version, not guaranteed universally
traceroute -I 198.51.100.20
traceroute -T -p 443 198.51.100.20
```

`--tcp` or `-T` probes outside ICMP/UDP, yet **TCP traceroute does not replace real application checks** (TLS, HTTP, proxy routing). Across VPNs/overlays, hops may be hidden or reply from outside the tunnel.

### 9.2. When Hop 4 Shows "60% Loss" Yet Destination Is 0%

```text
Hop 1:  0% loss   2 ms
Hop 2:  0% loss   5 ms
Hop 3: 60% loss  7 ms   <-- router rate-limits TTL-expired replies
Hop 4:  0% loss  9 ms
Dest:   0% loss 12 ms
```

**Do not conclude hop 3 drops 60% of transit packets**: the router may prioritize forwarding while rate-limiting ICMP TTL-expired responses to its CPU; downstream hops and destination still answer cleanly. If packet loss **begins at hop 3 and persists through all subsequent hops and the destination** in the same test, that warrants investigating that segment—while still checking load balancing/return paths, ICMP priorities, and packet sampling.

### 9.3. Destination ICMP Loss Also Needs Verification

If destination ping shows 10% loss while real UDP/TCP apps and logs show zero loss/timeouts, the target may rate-limit ICMP Echo. Conversely, rising TCP retransmissions paired with RTP jitter buffer discards signals a multi-protocol issue. Use **multiple independent sources**: app metrics, server captures, interface counters, and active probes to authorized endpoints.

## 10. iPerf3 UDP: Loss, Jitter, and Test Limits

`iperf3` can transmit sequenced/timed UDP datagrams so the receiver reports **lost/total datagrams** and **jitter** per tool mechanics. **Active UDP testing can cause congestion**; never run high-rate UDP on production links without authorization and a traffic budget.

### 10.1. Lab Setup

On an authorized server (default `iperf3` port is TCP/UDP 5201 depending on mode):

```bash
# Lab / admin-approved test server only
iperf3 -s -p 5201
```

On the client:

```bash
# Send 2 Mbit/s UDP for 20 seconds, 1200-byte payload
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -i 1 -p 5201

# JSON output for automated collection within approved test scope
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -i 1 -J

# Reverse data direction (server sends UDP to client), only after checking firewall/route
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -R
```

Addresses above are documentation examples; substitute real lab servers. Server/client versions and feature support affect output. An `iperf3` session uses a **TCP control connection** to coordinate the test even when the data stream is UDP. If a firewall blocks TCP control or UDP data/reverse, results will not be representative.

### 10.2. Reading Sender vs. Receiver

Sender reporting "sent N datagrams" does not mean receiver got N. Loss/jitter figures generally require inspecting the **receiver report**, not just sender throughput. Hypothetical report:

```text
Receiver:
  Transfer 4.8 MBytes
  Bitrate 2.0 Mbits/sec
  Jitter 6.3 ms
  Lost/Total Datagrams 45/4200 (1.1%)
```

**Do not assume this 1.1% loss equals RTP/QUIC loss:** it is the loss of **that `iperf3` UDP test** at that data rate, packet size, path, and time. A 2 Mbps rate may not fill queues like 12 Mbps video or concurrent clients; **do not keep raising `-b` until the link saturates** on production just to find a breaking point.

### 10.3. Stepping Load Gradually to Avoid Incidents

In a lab or approved maintenance window, test incremental levels **within an agreed traffic budget**, recording warmup, duration, receiver loss/jitter, and utilization counters at each step—e.g., 0.5→1→2 Mbps on an ample lab link. If metrics degrade sharply with rate, suspect queueing/congestion/shaping; still isolate test workload from live traffic, Wi-Fi interference, and CPU saturation.

**Never run `iperf3 -P` multi-stream or uncapped `-b 0`** on production without approval; a bandwidth test can itself cause packet loss and jitter for other users.

### 10.4. Reverse UDP Is Not Simply an Inverted Exact Path

`-R` reverses the **data stream** between server and client, yet routes, NAT mappings, DSCP, firewall state, and network load may differ; verify which interface handles **server→client**. If the server sits behind NAT, reverse UDP may be blocked by return mapping/policy rather than physical loss. Record ACLs and two-sided PCAPs if zero packets arrive.

## 11. TCP Bulk Transfers: Loss Is Not Observed Like UDP Media

TCP delivers an **ordered reliable byte stream** via ACKs, retransmissions, congestion control, and receive windows. A file-transfer app can finish transferring all content even if the network drops some TCP segments, yet loss increases **effective RTT, RTO, recovery overhead, congestion window cuts, and completion time**.

### 11.1. Why Throughput Alone Does Not Prove Zero Loss

Suppose a 1 Gbit/s link has a TCP flow reaching 200 Mbit/s yet retransmissions rise; that can reflect congestion, wireless loss, or endpoint receive-window limits. Conversely, a TCP flow achieving only 40 Mbit/s on a 1 Gbit/s link **is not necessarily packet loss**: server disk, CPU, application pacing, RTT/cwnd, single-stream limits, TLS proxy, rate limiting, or path MTU could be responsible.

### 11.2. Read-Only Linux Commands

```bash
# Read TCP sockets and stack metrics (kernel-dependent)
ss -tin

# Aggregate TCP counters, general indicators only
netstat -s -t 2>/dev/null

# NIC counters: drops/errors/overruns, device/driver-dependent
ip -s link show

# Read queue discipline stats if authorized, read-only
tc -s qdisc show dev eth0
```

**Note:** `netstat -s -t` flags vary and `netstat` may not be installed; `nstat` or `/proc/net/netstat` are alternatives where authorized, always matching the platform. Aggregate kernel counters spanning **all flows** do not prove a specific connection lost packets; correlate `ss` by socket, PCAP TCP stream, and application failure timestamps.

### 11.3. TCP Reordering and Retransmissions in Wireshark

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.ack_rtt
```

These are **capture-based heuristics**, not definitive logs of which device dropped a packet. A TCP sender may retransmit because data dropped or because return ACKs dropped; **server capture + client capture** separates the two. TCP ACKs for request bytes also do not prove the app sent an HTTP response.

## 12. RTP/RTCP: Measuring Close to Voice/Video Quality

**RTP** commonly carries real-time media over UDP; **RTCP** provides receiver reports and control/feedback per profile. An RTP packet typically carries **sequence number, timestamp, and SSRC** to track the exact media stream, though RTP payloads may be **encrypted via SRTP** and media may traverse relays/SFUs.

### 12.1. Minimum Fields to Capture Per Stream

| Field/Metric | Meaning |
| --- | --- |
| **SSRC** | Identifies RTP source within session scope |
| **RTP sequence number** | Detects unique packets, gaps, reordering, and duplicates |
| **RTP timestamp** | Media time per clock rate, not always wall clock |
| **Arrival timestamp** | Time receiver received packet, tied to local clock |
| **RTCP fraction lost/cumulative lost** | Receiver-reported loss per reporting intervals/sequence tracking |
| **RTCP interarrival jitter** | Smoothed arrival-spacing variation estimate in timestamp units |
| **Jitter-buffer delay/discard** | Buffering delay and packets discarded for arriving late |
| **Concealed samples / PLC / FEC recovered** | Media masked/recovered at decoder |
| **Audio interruptions/video freezes** | Output experience post-decoder/render |

A **receiver report** measures from the receiver's vantage; if reports fail to reach the sender due to blocked RTCP or sampling, sender dashboards may miss data. Never take "loss=0" at the sender as proof the media receiver had zero lost/late frames.

### 12.2. Jitter Buffer: Trading Delay for Effective Loss

```mermaid
flowchart LR
    A["RTP packets arrive unevenly"] --> B["Jitter buffer"]
    B --> C["Decoder / playback"]
    B --> D["Packets too late → discard"]
    C --> E["Audio/video output"]
    D --> F["PLC/FEC/quality degradation"]
```

A jitter buffer holds early/on-time packets to feed frames to the decoder smoothly. Growing the buffer absorbs larger jitter yet **increases playback latency**; shrinking the buffer lowers delay yet drops more late arrivals. Apps dynamically adapt buffer depth; "jitter=20 ms" alone cannot tell if speech is intelligible without knowing packetization, codec, FEC/PLC, and buffering.

### 12.3. Late Discard Differs from Network Loss

For example, 1,000 RTP packets sent, receiver NIC gets 995, yet 25 arrive past the decoder deadline; **IP-level missing=5** (0.5%), while **usable media packets are only 970** if all 25 are discarded without recovery—meaning 30 unusable (3%). In practice, ensure accounting avoids double-counting (a lost packet cannot also arrive late) and remember FEC/PLC may mask perceived loss; thus **loss and output quality have different definitions**.

## 13. WebRTC: Sender, Receiver, Transport, and Media Stats

WebRTC browsers/SDKs typically expose stats for **inbound/outbound RTP, remote-inbound, candidate pairs, jitter buffers, decoded/frozen frames, and RTT**. Field names, semantics, and availability depend on the WebRTC API/implementation; note whether stats come from a **local endpoint or SFU/remote**.

### 13.1. Metric Groups to Inspect

- **Outbound RTP:** `packetsSent`, `bytesSent`, `framesEncoded`, `qualityLimitationReason`, retransmissions/FEC per implementation.
- **Inbound RTP:** `packetsReceived`, `packetsLost`, `jitter`, `jitterBufferDelay`, `jitterBufferEmittedCount`, `framesDecoded`, `freezeCount`/`totalFreezesDuration` or video freeze metrics (if available).
- **Remote inbound RTP:** receiver reports regarding the stream sent by the local endpoint (distinguish remote estimates from local counters).
- **Transport/candidate pair:** `currentRoundTripTime`, `availableOutgoingBitrate`, local/remote candidate addresses/relay path when authorized.
- **Media processing:** decode time, CPU usage, frame drops, audio concealed samples; never blame every freeze on the network.

An inbound browser metric `jitter=0.020` seconds per WebRTC stats spec equals **20 ms** if reported in seconds; **RTCP jitter in ticks** uses different units. Always verify API/schema/version and sampling times.

### 13.2. When Video Freezes Yet RTP Packet Loss Is Low

Causes can include **CPU decode overload, encoder bitrate shifts, keyframe requests/delays, WebRTC jitter buffer starvation, or render scheduling**, not just packet loss. Compare `packetsLost`/`jitter`/`jitterBufferDelay`/`framesDecoded`/`droppedFrames` and app logs within the **exact 5–10 seconds around the freeze**. If receiver loss rises alongside Wi-Fi retries and WAN queue drops, network evidence is stronger.

## 14. VoIP/Interactive Voice: Jitter Can Matter More Than Throughput

A voice call consumes little bitrate, yet media packets must arrive **on time**. With audio payloads of 20 ms per RTP packet in this example, if consecutive packets arrive 20, 20, 60, 5, 15 ms apart instead of evenly, the jitter buffer must adapt; late packets get dropped despite zero IP loss.

### 14.1. Separating Symptoms and Causes

| What Users Hear/See | Metrics to Check | Competing Hypotheses |
| --- | --- | --- |
| Choppy audio, missing syllables | RTP lost/late, concealed samples, PLC, packet-loss bursts | Uplink radio, congested WAN, codec/encoder, CPU |
| Stretched/stuttering speech | Interarrival jitter, jitterBufferDelay, late discard | Queueing, Wi-Fi power-save, DSP scheduling |
| Talk-over / people speaking over each other | One-way audio latency, jitter-buffer latency | WAN distance, VPN, oversized buffer, app audio pipeline |
| One-way audio only | Media RTP directions, ICE path, NAT, firewall | One-way UDP blocked, microphone/device state |
| Mic/cam glitches during Wi-Fi roam | AP reassociation, RSSI/SNR, retries, RTP gaps | L2 roaming, DHCP/route changes, endpoint CPU |

A **large jitter buffer** smooths playback yet inflates **mouth-to-ear delay**. There is no universal rule that "raising the jitter buffer" is always right: interactive calls prioritize low delay, while other media tolerate more buffering.

### 14.2. One-Way Audio Is Not Necessarily Loss

If client→server RTP arrives intact yet server→client never arrives, check return UDP mapping, firewall direction, SFU relay, Wi-Fi downlink, and receiver stats. If both RTP directions reach receiver NICs yet one party hears silence, inspect microphone/speaker, audio pipeline, codec negotiation, permissions, and app logs. **Never assert network loss solely from one-way silence.**

## 15. Video Calls/Conferencing: Packet Loss, Bitrate, and Frame Dependencies

Video frames depend on one another. Losing a packet in a **keyframe or critical reference frame** can corrupt many subsequent frames, whereas losing a packet in a well-concealable frame may barely show. Applications adapt using retransmissions, FEC, NACK/PLI, and bitrate/resolution scaling.

### 15.1. Separating Transport Loss from Visual Freezes

```mermaid
flowchart LR
    U["UDP/RTP path: loss/jitter/RTT"] --> B["Jitter/reorder buffer"]
    B --> D["Video decoder"]
    D --> R["Renderer"]
    U --> Q["Congestion controller / bitrate adaptation"]
    Q --> E["Encoder settings"]
    E --> U
    D --> F["Freeze / dropped frames metrics"]
    R --> F
```

A freeze can result from lost RTP packets, jitter-buffer underflow, waiting on a keyframe, decoder CPU overload, video frame timing, or blocked browser rendering. Compare `packetsLost`, jitter, RTT, NACK/PLI, `framesDecoded`, freeze duration, CPU/GPU, and bitrate over the **same time window**.

### 15.2. NACK/FEC Can Mask Packet Loss Yet Add Delay

If NACK/retransmission recovers a packet before its deadline, users may see no artifact at the cost of extra delay. If the packet arrives too late, the retransmission **still counts as valid network bytes** yet cannot save the skipped frame. FEC recovers some loss patterns at the cost of overhead; never assume "1% loss" always equals "1% lost frames".

### 15.3. SFUs and Multi-Relay Paths

In group conferences, a client may send one upstream stream to an SFU while receiving multiple downstream streams from participants. "Good uplink" does not guarantee every downlink is good; the SFU may switch simulcast/SVC layers per bandwidth estimates. Inspect stats per SSRC and per direction on the exact SFU region/relay instead of averaging all participants into one "overall jitter".

## 16. Live Streaming, HLS/DASH, and Buffered Video Playback

**Buffered** video behaves differently from real-time video calls. With segmented streaming (HLS/DASH), players fetch segments over HTTPS/TCP or QUIC using Adaptive Bitrate (ABR), pre-buffering several seconds to tens of seconds by design.

| Scenario | What Viewers See | Meaning of Loss/Jitter |
| --- | --- | --- |
| Minor loss while throughput exceeds video bitrate | Smooth playback via buffer and TCP/QUIC recovery | Does not mean zero loss |
| Queue spikes, segment download p95 rises | Player may step down resolution | Network latency/throughput variation; server/CDN may also contribute |
| Long bursts deplete buffer | Rebuffer/spinner/freeze | Check segment download times, buffer length, ABR |
| CDN 5xx or expired auth token | Playback error despite low packet loss | HTTP/CDN/app cause |
| Low-latency live mode with short buffer | More sensitive to jitter/loss | Low-latency vs. resilience tradeoff |

**Do not assume every video stream uses RTP/UDP**: WebRTC calls, RTP multicast, HLS/DASH over HTTP, and low-latency live protocols have distinct mechanics. Identify the actual protocol, endpoint/CDN, buffering level, and QoE metrics such as rebuffer ratio, dropped frames, and bitrate switches.

### 16.1. Example: Same 1% Loss, Different Impact

- A VOD video file downloaded over HTTP ahead of playback: TCP recovery masks packet loss; viewer sees zero issues.
- A low-latency live stream with a 300 ms buffer: 500 ms of burst loss/reordering can miss deadlines for multiple video frames.
- A live video call sending RTP: losing a packet inside a keyframe with delayed PLI can trigger a >500 ms freeze.

Buffer and duration figures above are illustrative, not universal SLO recommendations.

## 17. Real-Time Gaming and Remote Control

Many action games and real-time control systems use UDP or custom transports with state updates, input commands, prediction/interpolation, and deadlines. **Late packets** can be nearly as useless as lost packets because the game state has already moved forward.

### 17.1. A Flow Can Discard Old Updates by Design

Suppose a sender emits sequence updates 101, 102, 103, 104 every 16 ms; the receiver gets 101, 103, 104, and then 102 arrives after 104. The game may **drop stale update 102** instead of stalling everyone; that is an application-level discard from reordering, not necessarily "packet 102 vanished from the network".

Useful metrics:

- RTT to the game server, **p95/p99 variation** and spikes, not just mean.
- UDP packet sequence gaps, late/reordered/discarded updates.
- Input-to-action latency, frame time/CPU/GPU scheduling, and server tick rate.
- Connection region, server load, queueing/Wi-Fi airtime, VPN/route selection.
- Voice chat (if in-game) **may use a different transport/relay** than gameplay traffic.

**Jitter impact:** makes client interpolation buffers struggle to stay smooth; enlarging buffers reduces stutter yet increases input latency. Never use ping loss to a local gateway as a reliable proxy for UDP game traffic to another region's server.

## 18. TCP File Transfer, Backups, and Data Sync

For data that tolerates waiting and retransmissions, **completion time and integrity** usually matter more than every packet arriving on the first try. TCP or reliable QUIC streams guarantee byte-level delivery if the transfer completes, yet sustained loss degrades throughput or triggers session timeouts.

### 18.1. Why Same Loss% Yields Different Throughput

TCP throughput depends on **RTT, congestion-control algorithm, path capacity, receive window, pacing, flow count, loss pattern**, and application read/write speed. Burst loss triggering RTO can stall a flow for long intervals; isolated losses with SACK/modern recovery heal faster.

Avoid naive rules like "1% loss → throughput becomes X Mbps" without knowing TCP variant, RTT, bottleneck bandwidth, queueing, and sender/receiver windows. Theoretical TCP throughput formulas using loss probability are **assumption-laden models**, not measurements of real link capability.

### 18.2. Fair Verification

Record file size, transfer duration, byte-level success/hash, TCP retransmissions/cwnd/RTT, server disk I/O, CPU, flow count, TLS overhead, and rate limits. A backup app may be **disk-bound** despite a clean network, or achieve high throughput using many flows while inducing queueing/jitter for VoIP sharing the link.

## 19. Short HTTP/API Calls, DNS/TLS, and Deadline Sensitivity

Transactional APIs transfer few bytes yet must finish inside a **deadline**, e.g., a request with a 500 ms client timeout (illustrative). A burst loss during TCP SYN, TLS handshake, or small request/response segments can cause TCP/QUIC recovery to dominate request latency.

### 19.1. Separating Phases of a Transaction

```text
DNS name resolution
  → TCP SYN/SYN-ACK/ACK (or QUIC handshake)
  → TLS handshake (if used)
  → HTTP request bytes
  → server queue / application processing
  → HTTP response bytes
  → client decode / business result
```

If TCP SYN drops and retransmits, clients see **connect time jump**. If TCP establishes quickly yet HTTP responses lag due to DB work, never call that "1-second network RTT". If HTTP returns 503 from a gateway with a request ID, inspect proxy/backend instead of guessing from ICMP jitter.

### 19.2. Time-Bounded curl Command

```bash
# Safe GET against an authorized endpoint; hostname is illustrative
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} code=%{http_code} ver=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`time_*` values are **cumulative timestamps from transfer start**. Do not add them to get total, and do not call `time_starttransfer - time_connect` server processing if TLS, proxies, or queues sit in between. With connection reuse, DNS/TCP/TLS phases can be skipped/0. `http_code=000` usually means **no HTTP status received yet**; check curl exit code and stderr.

### 19.3. p99 Latency and Loss Bursts

An API with 99% of requests at 50 ms and 1% at 2 s shows an unremarkable average while **tail latency** hurts experience. Compute p95/p99 over **sufficient requests within the same time/route/method**, logging sample count and semantics. A p99 over 20 requests is statistically unstable; gather sufficient events and compare baselines instead of staring at a single dashboard point.

## 20. gRPC Unary vs. Streaming

**gRPC unary** carries one logical request/response, typically over HTTP/2/TCP. **gRPC streaming** can hold an HTTP/2 stream open for minutes or hours, making it sensitive to packet loss/flow-control stalls, proxy idle timeouts, and deadlines.

| Scenario | Diagnostic Clue |
| --- | --- |
| Unary p99 rises while connect/TLS stay good | App handler, upstream retries, TCP retransmissions, queues |
| Streaming flakes while fresh unary calls stay healthy | Long-lived TCP state/conntrack/proxy idle timeout, HTTP/2 stream flow control |
| HTTP/2 `:status=200` yet RPC fails | Inspect **`grpc-status`** trailers and deadline/cancellation |
| Client retries after deadline | Check idempotency and retry count; do not claim "network didn't send ACK" |
| One stream slows and peer streams on same TCP connection slow too | TCP-level loss/head-of-line may affect the shared connection |
| One HTTP/2 stream gets `RST_STREAM`, others stay fine | Stream-level cancellation/error, not necessarily TCP RST |

**Never treat a TCP ACK as confirmation of RPC success.** Correlate request ID/trace ID, gRPC method/status/deadline, HTTP/2 stream ID, TCP socket/source, and two-sided metrics. For server streams, separate **time to first message, inter-message gaps, and completion status**.

### 20.1. Retries Can Amplify Load Under Packet Loss

When some RPCs time out, clients may retry, increasing concurrent requests, growing queues, and compounding latency/loss. Without idempotency or retry budgets, "raising retries" can worsen the outage or create side effects. Before altering retry policy, inspect upstream errors, request IDs, attempt counts, and impact on the bottleneck.

## 21. QUIC/HTTP/3: Loss Recovery Differs from TCP

QUIC runs on UDP with its own ACK/loss/PTO mechanisms and congestion control, allowing HTTP/3 streams to proceed concurrently. QUIC avoids **transport-level head-of-line blocking between streams** caused by TCP byte-stream ordering, yet **does not eliminate the impact of congestion/loss on bandwidth, RTT, or applications**.

### 21.1. Do Not Infer QUIC Loss Using TCP Filters

`tcp.analysis.retransmission` and `tcp.stream` do not apply to QUIC/UDP. ACK frames, packet numbers, and HTTP/3 streams inside 1-RTT QUIC are encrypted; passive PCAPs typically expose only IP/UDP, limited QUIC header metadata, and packet timings/sizes. To inspect lost packets/ACKs/PTO, use **`qlog` or QUIC endpoint metrics** correlated with UDP captures at intermediate hops.

### 21.2. Packet Loss Does Not Automatically Fail HTTP/3 Requests

A QUIC connection can recover packet loss at transport so the request succeeds with higher latency; real-time audio/video over WebTransport or similar apps may choose different delivery/expiry semantics. For HTTP/3, verify the **actual HTTP version** and endpoint logs—otherwise browsers falling back to HTTP/2/TCP can trick dashboards into labeling "QUIC healthy".

### 21.3. UDP/QUIC NAT Rebinding and PMTU

UDP source ports can change when NAT mappings shift; QUIC supports connection migration/rebinding under specific conditions, yet path validation/policy can introduce delays or failures. Some VPNs/tunnels shrink MTU and block ICMP Packet Too Big; small requests succeed while large responses fail, not from random packet loss. Inspect pre/post-NAT UDP 5-tuples, path changes, `qlog`, ICMP, tunnel overhead, and server logs.

## 22. QoS, DSCP, ECN, Policing, and Queues

### 22.1. DSCP Is Not an End-to-End Guarantee

DSCP marks a class-of-service field in the IP header. Devices may use it for queue classification, priority, or shaping; middleboxes/ISPs/VPNs may **remark, bleach, tunnel-map, or ignore** DSCP. Therefore "client sets DSCP EF" does not prove every hop prioritizes voice. Compare **DSCP at client NIC, router ingress/egress, and WAN/tunnel**, reviewing actual QoS configs/class-maps and counters.

### 22.2. Policing, Shaping, and Bufferbloat Differ

| Mechanism | Characteristics | Metrics to Correlate |
| --- | --- | --- |
| **Policing** | Drops/remarks traffic exceeding policy rate/burst | Class drops/violations, rate, matched DSCP |
| **Shaping** | Buffers packets in queue to smooth output rate | Queue depth/delay, backlog, shaper rate |
| **Tail drop/queue overflow** | Full queue drops arriving packets | Interface/qdisc drop counters, burst utilization |
| **AQM (e.g., CoDel/PIE)** | Proactively drops/marks to bound queue delay | ECN marks/drops, latency trends, qdisc config |
| **ECN** | ECN-capable packets can be marked for congestion instead of dropped | IP ECN bits, TCP/QUIC endpoint ECN counters |
| **Priority scheduling** | One traffic class gets preferential service | Class-based queues/drops, fairness, and starvation |

**Bufferbloat:** when a queue is overly deep, latency and jitter surge **even when loss is low**, especially under upload/download saturation. If idle ping is 10 ms yet ping during saturated upload hits 300 ms, suspect queueing/host/CPE shaping—still inspect path/traffic class and endpoint scheduling before blaming the router.

### 22.3. Measuring RTT Under Load: Isolate Test Impact

In an authorized lab, run a low-rate RTT probe while stepping load in a controlled manner. Record idle baseline, loaded p50/p95/p99 RTT, packet loss, queue depth, utilization, and TCP throughput. **Never saturate an organizational link just to observe jitter**; leverage existing traffic or staging environments first.

## 23. Wi-Fi: Strong RSSI Can Still Have High Retries and Jitter

Wi-Fi relies on a shared radio medium, contention, airtime, 802.11 MAC-layer retransmissions, roaming, and power-save. A client with strong RSSI can still suffer **channel congestion, hidden nodes, interference, low MCS/rate adaptation, roaming, or AP buffer queues** driving delay variation.

### 23.1. Collect Metric Groups in the Same Window

- RSSI/SNR and **changes over time** during glitches, not a single screenshot.
- Channel/band/width, channel utilization, airtime occupancy, AP/client counts.
- Retries, failed frames, PHY rate/MCS, roaming/reassociation events.
- Wi-Fi driver/OS power saving, latency/packet scheduling.
- AP uplink counters, VLAN/tunnel routes, wired WAN utilization.
- RTP/WebRTC/audio concealment and user-observed timestamps.

**802.11 MAC retransmission** differs from **TCP retransmission** and **RTP packet loss**. A Wi-Fi frame can be retried successfully at L2, making the IP packet arrive late without dropping at IP; RTP may still discard it as late. Read each layer before declaring "10% packet loss".

### 23.2. Comparing Wired vs. Wireless Properly

Test the same laptop/site/remote endpoint over authorized **Ethernet** with the same protocol, bitrate, IP family, and close time window or side-by-side if appropriate. If Wi-Fi fails while Ethernet passes, radio/AP evidence strengthens; still check that the two paths do not hit different VLANs, firewalls, DNS/proxies, or WANs before concluding.

## 24. Interface Errors, Drops, CPU, and Host Bottlenecks

Some drops happen **right inside the host**, not across the WAN:

- NIC RX ring overflow, queue drops, driver errors, checksum/frame errors.
- Softirq CPU overload preventing kernel/app from draining packets promptly.
- VM vNIC scheduler pauses, noisy neighbors, vSwitch queue congestion.
- Host firewall/NAT conntrack drops or eBPF policies.
- Full application receive queues, UDP socket receive-buffer overflows.
- Capture tool drops when unable to keep up.

### 24.1. Linux Read-Only Counter Examples

```bash
# Interface counters; exact names/drivers vary by host
ip -s link show dev eth0

# Extended NIC counters if ethtool and privileges are available
sudo ethtool -S eth0

# qdisc queues/drops, read-only
tc -s qdisc show dev eth0

# Socket state, TCP RTT/RTO/cwnd/wmem/rmem depending on kernel
ss -tin
ss -uan

# Kernel protocol counters (aggregate view, not per-flow)
netstat -s 2>/dev/null
```

**Counters aggregate across flows/interfaces** and driver names differ; rising `rx_dropped` does not prove a specific RTP packet dropped. Take **before-and-after counter snapshots across the exact incident window**, correlating app/socket/PCAP timestamps and the right interface. If `tcpdump` reports packets dropped by kernel, that is **capture loss**, not necessarily live traffic loss.

### 24.2. Windows Host Inspection

```powershell
# Read-only interface statistics
Get-NetAdapterStatistics

# TCP connections + PID; does not measure loss rate from one socket row
Get-NetTCPConnection |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

# Ping is an ICMP probe, not UDP/RTP loss
ping -n 50 198.51.100.20
```

On Windows, NIC counters, perf counters, and ETW/network traces require checking the right adapter and privileges; aggregate counters do not tell which app's traffic dropped. Never disable NICs/offloads/firewalls during an incident without approval and rollback.

## 25. MTU/PMTUD: Packet-Size-Dependent Failure Is Not Random Loss

A VPN adding encapsulation overhead can push **large IP packets past the path MTU**. With IPv4 DF set, a router may send **ICMP Destination Unreachable: Fragmentation Needed (Type 3/Code 4)**; on IPv6, routers send **ICMPv6 Packet Too Big (Type 2/Code 0)**. If ICMP errors are blocked by a firewall, the sender never learns the smaller MTU and large packets drop repeatedly (*PMTU black hole*).

### 25.1. Typical Signs

| Observation | Hypothesis |
| --- | --- |
| Small pings pass, large DF pings fail | PMTU, firewall/ICMP policy, fragmentation, not necessarily congestion |
| TCP SYN/small TLS records pass, large HTTP responses stall | PMTUD, MSS, VPN overhead, or app stall |
| 1,200-byte UDP passes, larger UDP fails | Tunnel MTU/fragmentation policy, receive buffer |
| IPv6 fails on some endpoints while IPv4 passes | Different IPv6 route/PTB/firewall/PMTU |
| Drops occur only on one path/VPN | Encapsulation overhead or site-specific policy |

**Never assume "lowering MTU to 1,200 is always right"**: evaluate link MTU, IPv6 minimum MTU, tunneling protocol, TCP MSS, and applications. Changing MTU/MSS can affect the whole host/subnet; only owners should deploy per design and re-verify **both small and large packets**.

### 25.2. Fragmentation Differs from Burst Loss

A fragmented IP packet fails completely if a single fragment drops because the receiver cannot reassemble the full packet. Never use a "bad TCP checksum" in a host capture as proof of a PMTU black hole. Gather the ICMP-quoted original packet, sizes/DF, route/tunnel metadata, and captures on both sides of the gateway.

## 26. Packet Capture: Verifying Loss and Missing Evidence Gaps

A PCAP shows only **packets recorded by the tool at one point**. If a packet is missing, it may have dropped in transit, taken another interface, been excluded by a filter, been coalesced by offload, or been dropped by the capture tool. To locate **which segment dropped it**, match the same packet/byte range/sequence at **two points** alongside counters/logs.

### 26.1. Authorized Client and Server Captures

```bash
# Client, scoped to one peer and TCP/UDP/ICMP
sudo tcpdump -i eth0 -nn -s 0 -w client-path.pcap \
  'host 198.51.100.20 and (tcp or udp or icmp)'

# Server/edge, may see source translated to public NAT IP
sudo tcpdump -i eth0 -nn -s 0 -w server-path.pcap \
  'host 203.0.113.10 and (tcp or udp or icmp)'

# IPv6: capture both TCP/UDP and ICMPv6 PTB when needed
sudo tcpdump -i eth0 -nn -s 0 -w ipv6-path.pcap \
  'ip6 and (tcp or udp or icmp6)'
```

These are **BPF capture filters**; replace TEST-NET addresses and interfaces with authorized measurement points. With a TCP proxy, backend captures see the proxy IP/port instead of the client. Where tunnels have outer/inner headers, verify capture hooks sit pre- or post-encapsulation. `-s 0` captures full payloads, which may contain secrets/PII; restrict capture windows, retention, and access.

### 26.2. Wireshark Display Filters

```text
# Pick one individual expression in Wireshark
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.ack_rtt
tcp.stream == 7
udp
rtp
rtcp
quic
icmp
icmpv6
ip.dsfield.dscp
```

`rtp`/`rtcp` depend on dissector detection, and SRTP encrypts media; `quic` cannot inspect 1-RTT QUIC ACKs/loss without authorized decryption. `tcp.stream == 7` is an index **local to one capture file**, never directly comparable across client and server PCAPs.

### 26.3. Offline Retransmission Inspection with TShark

```bash
tshark -r client-path.pcap \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.seq -e tcp.ack -e tcp.len
```

`tcp.analysis.*` are **heuristics over captured packets**, not proof of drop location. For TCP, correlate **byte sequences + ACKs in both directions**; for UDP, rely on RTP/tool/app sequence numbers since UDP headers **contain no universal sequence field**. If a PCAP misses packets, check capture drop counters, snaplen, TSO/GSO/GRO offload, and clock offset.

### 26.4. Matching Across NAT/Proxies at the Right Layer

- Pure NAT rewrites source/destination IP/port while TCP byte sequences generally align across both sides (watch SYN/SEQ, timestamps, offload); use NAT original/reply tuples and two-hop captures.
- TCP/L7 proxies **terminate connections** and open fresh upstream sockets: SEQ/ACK need not match, so use request IDs/traces/proxy logs.
- RTP uses SSRC+RTP sequence and timestamps; media through an SFU must be matched per-stream and per-direction.
- QUIC CIDs/packet numbers and ACK tracking require endpoint `qlog` if encrypted; **never** treat UDP packet length alone as proof of loss.

## 27. Boundary-Based Diagnostic Workflow

```mermaid
flowchart TD
    A["App stutters/stalls/slows"] --> B["Confirm user, time, protocol, peer, direction"]
    B --> C{"App/media metrics abnormal?"}
    C -->|No yet| D["Check DNS/TLS/CPU/decoder/backend"]
    C -->|Yes| E["Select test matching route, rate, size, DSCP, time"]
    E --> F{"Did sender emit packets/bytes?"}
    F -->|Unclear| G["App logs, socket, sender NIC capture"]
    F -->|Yes| H{"Did receiver NIC receive packet/sequence?"}
    H -->|Yes| I["Jitter buffer/late discard, app, decode, ACK/response"]
    H -->|No| J["Compare client, AP, router, WAN, remote captures"]
    J --> K{"Evidence of queue drops/policy/route/MTU?"}
    K -->|Yes| L["Isolate boundary/owner; change with rollback"]
    K -->|No| M["Check capture coverage, NAT/proxy, clocks, alternate paths"]
    D --> N["Report confidence level and re-measure"]
    G --> N
    I --> N
    L --> N
    M --> N
```

**Repeatable steps:**

1. Log the **application symptom**: audio glitch, video freeze, game RTT spike, HTTP p99, or RPC deadline; record service, user/site, IPv4/IPv6, VPN/proxy, and timestamps.
2. Map the **actual path**: DNS/peer IP, source interface, Wi-Fi AP, NAT/CPE, VPN/ISP, CDN/SFU/backend, including return path.
3. Choose **transport/app-matched metrics**: RTP/RTCP, WebRTC, UDP sequence, TCP retransmissions/RTT/window, QUIC `qlog`, HTTP/gRPC status.
4. Measure within the **fault window**, capturing sample count, packet size, rate, send interval, direction, DSCP, and capture coverage.
5. Separate **true packet loss, reordering, late discards, retransmitted packets, ACK loss, and capture loss**.
6. Compare adjacent vantage points (client→AP→gateway→WAN→server) and return path to pinpoint the first boundary where packets disappear.
7. Inspect **counters and logs**: Wi-Fi retries, qdisc drops, policing/ECN, host NIC/UDP socket receive buffers, NAT, ICMP PMTU, and app CPU/decoder.
8. Check competing hypotheses: DNS/TLS, backend overload, WAF/ACL, app retries, source IP/route, or codec/renderer.
9. Write a **qualified conclusion**, separating observations, hypotheses, and missing data.
10. Only authorized owners apply changes with rollback; **re-measure under the exact same workload and timing** before declaring resolution.

### 27.1. Symptom and Verification Matrix

| Symptom | Sources to Correlate | Avoid Inferring from One Metric |
| --- | --- | --- |
| 200 ms audio dropout | RTP burst gaps, late discards, jitter buffer, concealed samples | 0% gateway ping loss means all is well |
| Video freezes on one participant | Per-SSRC/WebRTC, SFU, PLI/keyframes, decode CPU | Meeting-wide average loss |
| Game p99 RTT spikes | UDP update sequence/deadlines, route, CPU frame time | Average ping |
| Slow backup | TCP cwnd/retrans, disk I/O, receive window, shaping | Nominal link speed |
| High API p99 | TCP SYN/RTO, curl phases, app spans, proxy upstream retries | Bulk throughput |
| HTTP/3 timeouts while HTTP/2 passes | UDP/QUIC `qlog`, NAT, PMTU, fallback | TCP ACK |
| High RTT under upload, low loss | Queue depth, shaper, WAN utilization, app jitter | `loss%` alone |
| Full RTP arrives yet audio glitches | Late discards, PLC, CPU/audio pipeline | NIC `packetsReceived` |
| Mid-hop ping loses 60%, dest 0% | ICMP rate-limiting, app flows, router counters | Control-plane hop loss |
| Large packets fail over VPN | PMTU, ICMP PTB, MSS, encapsulation | Temporarily opening extra ports |

## 28. Scenario A — MTR Reports 60% Loss at Router Yet 0% at Destination

**Hypothetical evidence:** 100-round `mtr` shows 60% reply loss at hop 3, while subsequent hops and destination show 0%; API traffic is normal and remote service logs show zero matching timeouts.

**Assessment:** pattern matches **ICMP Time Exceeded rate limiting at an intermediate router**, not proof of 60% transit packet loss. If the router actually dropped 60% of transit forwarding traffic on that path, downstream hops and the destination would normally show impact—though ECMP and ICMP return paths can complicate the view.

**Next measurements:** ping/probe the real endpoint using the right protocol, TCP `mtr` if authorized, interface counters, and app metrics. Never replace a router over a single MTR row.

## 29. Scenario B — 0% Ping Loss Yet Voice Breaks Up

**Facts:** 20 ICMP Echo probes to the LAN gateway show zero loss; during 5 seconds, a WebRTC receiver logs rising RTP sequence gaps, jitter-buffer late discards, and concealed audio samples.

**Assessment:** The ICMP test had too few samples, targeted the wrong destination, and used a different protocol than media. Determine whether RTP packets truly vanished or **arrived past the playback deadline**, and which segment of the media path struggled. Do not jump from an RTP gap straight to permanent packet loss while reordering remains possible.

**Next measurements:** RTCP reports, sender `packetsSent`, receiver `packetsReceived`/`lost`, RTP sequence/SSRC, Wi-Fi retries, WAN drops, and participant/SFU region. If the receiver NIC received everything yet the decoder discarded packets, focus on jitter buffer/CPU rather than WAN packet loss.

## 30. Scenario C — 1% Average Loss Yet One Burst Ruins Audio

**Facts:** 1,000 RTP packets sent, receiver misses 10; all 10 consecutive packets dropped right during an audio glitch. Assumed packetization interval is 20 ms/packet.

**Assessment:** A **1% overall loss** hides a burst equivalent to **200 ms of audio** if FEC/PLC cannot recover it. Ten scattered losses behave very differently. Do not state exact 200 ms silence if codecs/PLC alter the timeline.

**Next measurements:** max consecutive loss, burst length, RTP timestamp/sequence, PLC/FEC recovered counts, jitter-buffer late discards, and Wi-Fi/queue counters in the exact same window.

## 31. Scenario D — Bufferbloat During Backup Uploads

**Facts:** Idle ping p50=12 ms/p95=20 ms; when backup uploads saturate the uplink, p50=180 ms/p95=450 ms while loss is only 0/100 probes. VoIP lags; CPE qdisc backlog rises.

**Assessment:** Consistent with **queueing delay under load**, without requiring high loss. This can be bufferbloat/shaper queueing or traffic classification forcing voice behind backups.

**Next measurements:** class-based qdisc counters, real link rate, ingress/egress DSCP, utilization, RTT time series, and RTP `jitterBufferDelay`. Avoid running more saturating tests on production; adjust queues/QoS only with approval.

## 32. Scenario E — High Wi-Fi Retries Yet Low IP Loss

**Facts:** As a device roams between APs, L2 802.11 retries spike, client roams, and most RTP packets still arrive—yet interarrival spacing fluctuates wildly and the jitter buffer drops late packets. A wired client at the site works fine.

**Assessment:** **MAC-layer retransmissions delaying IP packet arrival** can break audio despite low IP loss. Never read "15% L2 retries" as "15% IP packet loss".

**Next measurements:** RSSI/SNR, AP channel/airtime, MCS, retries, roam events, receiver RTP late/discard counters, and route/VLAN equivalence with the wired client.

## 33. Scenario F — TCP Retransmissions Due to Missing Return ACKs

**Facts:** Client sends TCP `SEQ=1001 Len=1000` and retransmits it. Server PCAP shows the original arrived and ACK=2001 was sent, yet the client never sees that ACK in its PCAP.

**Assessment:** **Data reached the server**, while ACKs dropped on the reverse path or were missed by the client capture; never claim "the request never reached the server". Inspect NAT/firewall state, return routing, and capture coverage.

**Next measurements:** ACKs at server WAN egress, NAT WAN/LAN, and client NIC ingress; TCP time/SEQ/ACK, capture drop counts, and route asymmetry.

## 34. Scenario G — UDP Loss Climbs When Test Exceeds Shaper

**Lab facts:** UDP tests at identical 1,200-byte packets: `-b 0.5M` yields 0% loss; `-b 2M` yields 0.3% loss; `-b 8M` yields 12% loss; the path has a 5 Mbps shaper and drop counters climb at 8 Mbps.

**Assessment:** An offered load of 8 Mbps exceeds the 5 Mbps shaper, supported by lab queue/policing drops; do not blame bad cabling or broken hardware. Check class/policer profiles, bursts, and competing traffic.

**Next measurements:** per-class drops, queue depth, sender/receiver `iperf3` reports, and app baselines; step progressively within the traffic budget rather than raising `-b` in production to force errors.

## 35. Scenario H — Small Packets Pass, Large Responses Stall Over VPN

**Facts:** HTTPS TCP/443 handshake succeeds; small GET returns 200; large response download stalls while the server retransmits byte ranges matching large segments. The tunnel router logs **ICMPv6 Packet Too Big** or IPv4 **Fragmentation Needed**, yet a return-path firewall drops the ICMP error.

**Assessment:** Matches a **PMTU black hole** involving tunnel overhead and ICMP policy, not random packet loss or an HTTP app bug. Never conclude from "1,400-byte ping fails" alone: calculate IP/UDP/ICMP overhead and per-protocol DF/MTU.

**Next measurements:** TCP MSS in SYN, route MTU, tunnel encapsulation, actual sizes, ICMP Type/Code, quoted original packet, and two-ended PCAPs. Only the owner should adjust tunnel MTU/MSS/ICMP policy; re-test small/large packets and apps afterward.

## 36. Scenario I — Video Freezes Yet RTP Loss Is Low

**Facts:** WebRTC inbound `packetsLost` is near 0 and jitter is low during the window, yet `framesDecoded` drops and `totalFreezesDuration` climbs. Client CPU hits 100%, browser logs show decoder overload, and SFU sender reports normal `packetsSent`.

**Assessment:** Suspect a **decode/render/CPU bottleneck** rather than jumping to network packet loss. Video freezes when the receiver cannot decode fast enough despite full RTP arrival, or when keyframes are missing even with briefly low packet loss counters. Sync timestamps to verify CPU spikes coincide with freezes.

**Next measurements:** `framesReceived`/`Decoded`/`Dropped`, average decode time, GPU/CPU, keyframes/PLI, `jitterBufferDelay`, packet arrivals, and SFU metrics. Do not swap ISPs/Wi-Fi just because users say "the network is lagging".

## 37. Scenario J — Game RTT Spikes Because UDP Updates Arrive Late

**Facts:** A game sends UDP updates every 16 ms. Receiver gets sequences 1101, 1103, 1104, and 1102 arrives 70 ms later; the app discards 1102 because state is already newer. Average ping is 25 ms yet p99 RTT reaches 160 ms during high AP airtime.

**Assessment:** **Reordering and jitter/latency tails** caused the game to discard a late update; packet 1102 was not permanently lost on the IP path. Separate **IP loss**, **late/obsolete update discards**, and **render stutter**. In gaming, enlarging buffers smooths motion yet worsens input latency.

**Next measurements:** per-update sequence/arrival times, local frame time, server tick, WAN/Wi-Fi queues, game server region, DSCP if used; compare wired vs. Wi-Fi on an equivalent route. Never describe UDP gaming using gateway ping `loss%`.

## 38. Scenario K — High API p99 Yet Zero TCP Packet Loss

**Facts:** Client HTTP GET has p99=1.8 s while TCP handshake p95=25 ms, retransmissions stay flat, and RTT is steady. Proxy access logs by request ID show 700 ms upstream queue wait and backend spans show 900 ms DB queries; full HTTP 200 responses reach the client.

**Assessment:** There is no evidence that network packet loss caused the high p99; metrics point to **proxy/backend queues and database latency**. Early TCP ACKs for the request do not prove the handler finished, yet backend spans provide stronger clues.

**Next measurements:** p99 sample count, per-method/request ID breakdown, upstream waits/attempts, backend CPU/DB metrics, and time window. Do not tweak QoS/routers or add retries when server queues are already overloaded.

## 39. Scenario L — HTTP/3 Fails at One Site Only While HTTP/2 Works

**Facts:** Clients at site A hitting an HTTP/3-only endpoint over UDP/443 time out frequently; HTTP/2/TCP/443 to the same hostname works fine. Site B uses HTTP/3 normally. Site A's router has short NAT/UDP idle timeouts and different VPN overhead; no QUIC `qlog` is in the PCAP.

**Assessment:** The difference between the **UDP/QUIC path** and the **TCP path** is real under controlled comparison, yet UDP/443 timing alone cannot prove which packets dropped. Suspect UDP firewall/NAT/PMTU, QUIC path validation, or endpoint policy; HTTP/2 fallback hides QUIC failures.

**Next measurements:** verify actual client HTTP version, pre/post-NAT UDP 5-tuples, PCAPs on both sides of VPN, ICMP PTB, `qlog`/QUIC endpoint loss/ACK/PTO metrics, and app status. Never apply Wireshark TCP retransmission filters to QUIC.

## 40. Scenario M — Receiver UDP Socket Drops While WAN Delivers All Packets

**Facts:** A lab UDP probe sender transmits sequences 1..10,000. Receiver NIC capture sees all unique UDP packets, yet the application reads only 9,500 in the same window; OS UDP receive-buffer overflow counters climb and receiver CPU saturates.

**Assessment:** From the **application's perspective**, 5% of datagrams never reached processing; yet evidence shows packets reached the receiver NIC, so it must not be labeled "5% WAN packet loss". Loss likely occurred in the **socket receive queue/OS scheduling** or capture/app measurement path; verify whether the capture hook sits before or after firewall/stack.

**Next measurements:** UDP socket drops/receive buffer counters, process read rate, CPU/softirq, NIC RX drops, capture drops, and app sequence logs. Only tune buffers after profiling receiver workload with owner consent, and verify the app still processes datagrams before deadlines.

### 40.1. Summary of Scenarios A–M

| Group | Core Observation | Do Not Conclude |
| --- | --- | --- |
| A | ICMP mid-hop loss yet healthy destination | Router drops 60% of transit traffic |
| B–C | RTP late/loss and bursts in audio | 0% ping proves media is healthy |
| D | RTT variation jumps under load, low loss | Bufferbloat requires packet loss |
| E | Wi-Fi retries and late media | MAC retries = IP loss |
| F | TCP data reached server, return ACK missing | Request data definitely lost |
| G | UDP offered load exceeds shaper | Broken physical link |
| H | Large payloads fail, ICMP PTB blocked | All packets suffer congestion loss |
| I | Video freeze with decoder overload | Every freeze is network |
| J | Game reordering/late updates | Late arrival equals permanent packet loss |
| K | API p99 matches backend spans | Network RTT explains everything |
| L | HTTP/3 UDP differs from HTTP/2 TCP | TCP success proves QUIC is fine |
| M | Receiver UDP socket drops | WAN dropped individual datagrams |

## 41. Integrated Lab: Measuring Loss, Jitter, and Impact Across Three Apps

### 41.1. Lab Objective and Topology

A test site has client **C**, Wi-Fi AP/switch, router/VPN gateway **G**, WAN, and test server **S**, plus an audio/RTP/WebRTC service **M**. Learners have permission to read metrics and capture packets at C, G, and S, and to generate **low-rate active lab traffic** at approved bitrates. All IPs/hostnames in this lesson are documentation examples and must be replaced with authorized test targets.

```mermaid
flowchart LR
    C["Client C<br/>Wi-Fi / Ethernet"] --> A["AP/Switch"]
    A --> G["Gateway/VPN G<br/>NAT + queue"]
    G --> W["WAN"]
    W --> S["iPerf3 server / HTTP API"]
    W --> M["RTP/WebRTC relay"]
```

**Three independent objectives:** (1) measure baseline latency/ICMP, (2) measure UDP probe loss/jitter at safe non-saturating load, and (3) collect media/application stats to see whether loss/jitter affects users.

**Never run tests that risk heavy load on live networks.** Even in labs, agree on bitrate budget, duration, schedule, and endpoints; never leave infinite test loops running.

### 41.2. Step 1 — Document Path Context

```text
Client interface, Wi-Fi AP/channel or Ethernet VLAN:
Client IPv4/IPv6 source and peer destination:
DNS answer and actual IP/region of server/SFU:
VPN/NAT and egress interface/public IP if present:
Route (client→server), reverse path if available:
Test start/end timestamps and time zone:
Clock sync/offset, protocol, DSCP/ECN:
Offered packet size, bitrate, interval, target host:
CPU/OS/network stats collection permissions:
```

You can use `ip route get`/`ip -6 route get` and `ss -tin` on Linux, or `Get-NetTCPConnection`/`Test-NetConnection` on Windows; these show routes/sockets yet **do not measure end-to-end packet loss**.

### 41.3. Step 2 — Non-Saturating Baseline

Run a bounded ICMP Echo series to an **authorized endpoint** and read-only HTTP GET checks while recording CPU, link utilization, and Wi-Fi/queue counters. Never call ping RTT equal to RTP jitter; the goal is establishing a baseline and spotting spikes.

```bash
# Replace TEST-NET IP with real test server
ping -c 100 -i 0.2 198.51.100.20

# GET against safe endpoint, recording DNS/TCP/TLS/HTTP milestones
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'code=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

If HTTP GET returns an error status, check DNS/peer, server logs, and TLS/HTTP policy before blaming packet loss. If ICMP ping drops while the app succeeds, check ICMP rate limiting/priority.

### 41.4. Step 3 — iPerf3 UDP Within Traffic Budget

In the lab, suppose up to 2 Mbps UDP testing to the server is approved:

```bash
# Authorized lab server
iperf3 -s -p 5201

# Client: 1 Mbit/s for 30s, 1200-byte UDP payload datagrams
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 30 -i 1 -p 5201

# When authorized to test server→client direction
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 30 -R -p 5201
```

Record **both sender and receiver reports**, specifically total/lost datagrams, jitter, actual bitrate, out-of-order if reported, and per-interval lines. Step up rates only with approval. Reverse `-R` uses the same control channel while reversing data flow; firewalls/NAT/routes may fail reverse tests despite clean forward paths. If a test fails immediately, separate missing TCP control connectivity from blocked UDP data/replies.

### 41.5. Step 4 — Example Loss Calculation from Receiver Data

Assuming cleaned output:

| Attribute | Client→Server | Server→Client |
| --- | ---: | ---: |
| Datagrams sent (unique) | 5,000 | 5,000 |
| Unique datagrams received within window | 4,960 | 4,900 |
| Datagrams lost in window | 40 | 100 |
| Loss ratio | 0.8% | 2.0% |
| Tool-reported jitter | 4.5 ms | 13.2 ms |
| Late/delayed packets counted **separately** in app | 12 | 36 |
| Receiver duplicate packets (counted separately) | 8 | 5 |

Verify math:

\[
L_{\rightarrow}=\frac{5\,000-4\,960}{5\,000}\times100\%=0.8\%,\qquad
L_{\leftarrow}=\frac{5\,000-4\,900}{5\,000}\times100\%=2.0\%.
\]

Interpretation: **C→S loss = 0.8%** and **S→C loss = 2.0%**. Late/duplicate rows **are not added** to lost when "unique packets received" is already defined; if packets arrive past the wait window, state how the tool classifies them. Do not call `iperf3`'s 13.2 ms jitter the voice RTP jitter.

**Assessment:** in this hypothetical lab, S→C has higher loss and jitter than C→S **at identical offered rate/payload**. This isolates a **directional measurement asymmetry**, without yet pinpointing which hop caused it. Inspect NAT return mappings, directional WAN queues, Wi-Fi downlink, receiver CPU, and captures.

### 41.6. Step 5 — RTP/WebRTC Media and Real Experience

During an authorized/voluntary test call, collect over the same 30–60 seconds:

- RTP SSRC, packet counts, lost/late/duplicate/reordered per receiver.
- RTCP reported jitter and **clock rate** to convert ticks→ms if needed.
- WebRTC inbound/outbound/remote-inbound stats (exact endpoint), `jitterBufferDelay`/discards, concealed samples.
- Video freezes/`framesDecoded`, codec/FEC/NACK, and CPU.
- SSID/AP channel/airtime/retries, gateway queue drops, WAN utilization.
- User-observed timestamps for audio glitches/video freezes.

Never post raw SRTP keys, audio/video media content, secret headers, or identifiable user data to tickets. Use authorized summaries/packet metadata; encrypted unreadable parts are a documented measurement limitation.

### 41.7. Step 6 — Qualified Conclusion

Example:

> "From 10:05:00 to 10:05:30 on synchronized clocks, `iPerf3` UDP 1 Mbps/1,200-byte datagram tests to S showed receiver loss of 0.8% C→S and 2.0% S→C, with reported receiver jitter of 4.5/13.2 ms per `iperf3` definitions. Simultaneously, the WebRTC receiver at C logged rising RTP late discards and audio interruptions; AP Wi-Fi downlink retries climbed in the same window. Data supports an anomaly on the return/site-downlink path, without proving whether drops occurred at the AP or WAN; captures before/after the AP/gateway and receiver socket counters are needed."

Never write "ISP dropped 2% of packets" from one receiver report, nor "network is fine because ping is 0%" when app/media stats are degraded.

## 42. Practice Exercises with Answers

### Exercise 1 — Computing Packet Loss Rate

Sender sends 8,000 unique UDP datagrams; receiver gets 7,936 unique before deadline. **Answer:** 64 lost; `64/8000×100 = 0.8%` in that window. Do not extrapolate to the return path.

### Exercise 2 — What Does Zero Loss in 10 Pings Prove?

All 10 Echo Replies return. **Answer:** 0/10 **observed** loss, not proof the path never drops packets. Sample size is tiny and ICMP differs from app transport; gather proper samples/duration/protocol.

### Exercise 3 — Burst Loss vs. Scattered Loss

Two RTP streams lose 20/2,000 packets; A is scattered, B loses 20 consecutive packets. **Answer:** same 1% total loss, **B will likely degrade worse** relative to playback deadlines; report max consecutive loss, jitter buffer, and codec/PLC.

### Exercise 4 — What One-Way Delay Does a 60 ms RTT Give?

An ICMP probe RTT=60 ms, path symmetry unknown. **Answer:** cannot reliably infer 30 ms each way; measure one-way with clock sync/endpoint support or analyze definitions and return paths.

### Exercise 5 — Signed IPDV

Consecutive delays 30, 36, 31, 45 ms. **Answer:** consecutive IPDV +6, −5, +14 ms; mean absolute adjacent variation = `(6+5+14)/3 = 8.33 ms`. This is not default RTP jitter.

### Exercise 6 — RTCP Jitter in RTP Ticks

RTCP jitter is 960 ticks, RTP clock rate 48 kHz. **Answer:** `960/48000×1000 = 20 ms`. Do not apply 48 kHz to codecs/streams with different clock rates.

### Exercise 7 — What Is Ping `mdev`?

Linux ping RTT avg=30 ms, mdev=12 ms. Can you report RTP jitter=12 ms? **Answer:** no; `mdev` reflects ICMP RTT variation per the tool, distinct from RTP interarrival jitter.

### Exercise 8 — MTR Mid-Hop 70% Loss, Destination 0%

**Answer:** suspect the hop rate-limits ICMP TTL-expired/control-plane traffic; do not infer 70% transit loss. Check downstream/destination and application protocols.

### Exercise 9 — iPerf3 Sender Loss vs. Receiver Loss

Sender logs all 10,000 UDP datagrams sent; receiver gets only 9,900 unique. **Answer:** receiver-side loss is **1%** per window/definition if capture/tool accuracy holds. Sender throughput never proves packets arrived.

### Exercise 10 — Asymmetric Loss Across Directions

UDP C→S 0.2%, S→C 4%. **Answer:** directional loss asymmetry in the test; do not declare uplink good/downlink physically broken if the return traverses different NAT/VPN/ACLs; collect two-sided counters/captures.

### Exercise 11 — High Throughput Yet Audio Glitches

File download hits 300 Mbps yet WebRTC burst loss/jitter-buffer discards spike. **Answer:** TCP file transfer uses buffering/recovery and a different path/protocol; it never proves voice quality. Inspect RTP/RTCP, QoS, route/DSCP, and app stats.

### Exercise 12 — Is a Late Packet Lost?

An RTP packet arrives at receiver NIC yet decoder discards it past deadline. **Answer:** not IP transit loss since NIC received it, yet it is **effective media loss/late discard**. Report network missing separately from app discards to avoid double-counting.

### Exercise 13 — Does 15% Wi-Fi Retry Mean 15% IP Loss?

**Answer:** no. L2 MAC retries can succeed on retransmission, adding jitter without dropping the IP packet. Check receiver RTP/UDP sequences and late discards.

### Exercise 14 — Does TCP Retransmission Mean Forward Packet Dropped?

Client resends byte range yet server already received the original and sent ACK, which client never saw. **Answer:** suspect return ACK loss or capture miss; do not blame forward data loss.

### Exercise 15 — Zero Window vs. Congestion

Server advertises receive window=0; client pauses sending large body. **Answer:** suspect receiver flow control/backpressure, not necessarily packet loss. Check app read rate, buffers, window scaling, and CPU.

### Exercise 16 — RTT Spike Under Upload, Low Loss

Idle RTT 10 ms, saturated upload RTT 250 ms, 0/100 packet loss. **Answer:** suspect queueing/bufferbloat/shaper; check qdisc backlog, WAN utilization, DSCP, and media jitter instead of waiting for loss to diagnose.

### Exercise 17 — How to Measure QUIC Packet Loss?

`tcp.analysis.retransmission` shows nothing yet HTTP/3 is slow. **Answer:** TCP filters do not apply to QUIC; inspect `qlog`/endpoint QUIC loss/ACK/PTO metrics, UDP path, and actual app HTTP version.

### Exercise 18 — API p99 Rises with Zero Retransmissions

Proxy trace logs a 1 s DB query on slow requests while TCP RTT stays 20 ms. **Answer:** app/backend latency has stronger evidence than network; do not claim network loss. Verify spans/request IDs and sample counts.

### Exercise 19 — MTU vs. Congestion Loss

TCP handshake/small GET work, large response over tunnel times out; ICMP PTB blocked. **Answer:** suspect PMTU black hole rather than generic packet loss. Check MSS/tunnel MTU, packet sizes, and ICMP.

### Exercise 20 — 1% UDP Loss Yet Player Never Rebuffers

HLS/DASH player holds a 20 s buffer and segment downloads keep up. **Answer:** buffering and TCP/QUIC recovery mask the impact; monitor segment download times, rebuffer ratio, and ABR rather than declaring loss harmless for real-time media.

### Exercise 21 — 100% UDP App Loss Yet NIC Capture Shows All Packets

**Answer:** inspect UDP socket receive queues, process read/CPU, firewall hooks/capture points, and app parsing/sequencing; no evidence of WAN drops. Distinguish NIC packet receipt from application message delivery.

### Exercise 22 — Choosing the Right Test

User video call glitches over VPN while LAN gateway ping and public speed test look clean. **Answer:** inspect actual WebRTC media path, VPN/source/relay region, RTP/RTCP and jitter buffers, Wi-Fi/AP/route; probe matching protocol/size/rate/class and timing with authorization.

### Exercise 23 — Is p99 of 20 Samples Reliable?

**Answer:** p99 across only 20 requests is heavily sensitive to a single outlier and percentile interpolation method. Report sample count, window, method/route, and compare trends/baselines rather than treating it as firm system SLO proof.

### Exercise 24 — Does Setting DSCP Guarantee Priority?

Client marks DSCP EF yet ISP/VPN may remark or ignore it. **Answer:** no. Inspect ingress/egress DSCP at every boundary, QoS mapping, queue counters, and app media quality rather than reading only client markings.

### Exercise 25 — One Line "packet dropped" in `tcpdump`

`tcpdump` prints 100 packets dropped by kernel while the app runs fine. **Answer:** that is **capture loss in the capture tool/kernel ring**, not automatically transit packet loss. Check capture stats/tuning/other vantage points and app sequence counters.

## 43. Technical Report Template and Phrasing Conclusions

```text
Incident ID / ISO 8601 timestamp + timezone:
User/application/symptom and start time:
Source/destination/site/region/IPv4 or IPv6/VPN path:
Traffic model: VoIP RTP, WebRTC, UDP game, TCP transfer,
  HTTP/2-gRPC, QUIC-HTTP/3, HLS/DASH, etc.:
Metric definition: one-way loss / ICMP echo loss /
  RTP receiver loss / TCP retransmission / UDP app loss:
Measurement direction client→server or server→client:
Send rate, packet size (IP vs UDP payload), DSCP/ECN:
Sampling duration, packet count, interval length:
N sent / N unique received / late / duplicate / reordered:
Loss ratio by window and max consecutive lost:
Jitter definition (IPDV, RTP RFC3550, iperf3, RTT mdev):
Clock sync/offset, one-way vs RTT methodology:
p50/p95/p99 and sample counts, baseline vs incident:
Active probes/tool versions and permissions/traffic budget:
Client/server RTP/RTCP/WebRTC/QUIC/TCP counters:
NIC/AP Wi-Fi/MAC retries/CPU/socket drops/queue utilization:
NAT/route/firewall/VPN/PMTU/ICMP metadata:
PCAP points/filter, capture drops, offload, trace IDs:
HTTP/gRPC/voice/video QoE and error/latency metrics:
Last point packet confirmed present:
First point packet missing (after verifying capture coverage):
Supported hypotheses and open hypotheses:
Owner/change authorization, rollback and verification plan:
Post-change result under same direction/protocol/size/window/app:
```

### 43.1. Example of an Evidence-Backed Conclusion

> "From 10:05:00 to 10:05:30 on synchronized clocks, `iPerf3` UDP 1 Mbps/1,200-byte datagram receiver at site A recorded 2% loss in server→client direction vs. 0.2% in client→server under identical conditions. Simultaneously, the client WebRTC receiver saw rising RTP late discards and audio interruptions; AP downlink queue/retry counters rose, though full captures on both sides of the AP are not yet collected. Current evidence supports an anomaly on the downlink toward site A; insufficient to conclude the ISP dropped packets. Compare packet sequences and counters across AP/WAN/client before altering policies."

### 43.2. Example Lacking Sufficient Basis

> "10 pings lost zero packets, so the network has no faults. Ping jitter is 15 ms so the network handles all meetings. MTR hop 3 lost 60% so the router must be replaced."

This phrasing confuses **protocols, sample sizes, and jitter definitions**, ignores **application impact and directionality**, and infers root cause from ICMP control-plane behavior.

## 44. Handover Checklist and Conclusion

An investigation of **packet loss, jitter, and application impact** meets quality standards when:

1. **Right problem:** clearly states app type, symptom, user/site, timing, transport, IPv4/IPv6, VPN/actual peer, and SLO/QoE to protect.
2. **Right metric:** separates UDP/RTP/ICMP loss, TCP retransmissions, QUIC endpoint loss, late media discards, RTT variation, IPDV/PDV, and RTP interarrival jitter.
3. **Right units/definitions:** unique packets sent/received; timestamp clocks, RTT vs. one-way, RTP ticks vs. milliseconds, bitrate, and packet size.
4. **Right sample size:** logs N, duration, intervals, burst lengths, and percentiles alongside sample count; 0/10 probes never proves 0% long-term loss.
5. **Right bidirectionality:** client→server and server→client, source interface/route, NAT/VPN/firewall/DSCP; never splits RTT blindly across both ways.
6. **Right vantage points:** sender/receiver app, NIC, AP, gateway, WAN, backend; verifies capture coverage/clocks/offload before declaring a drop boundary.
7. **Right app context:** RTP/VoIP checks deadlines/buffers; video calls check decode/SFUs; games check jitter tails; TCP checks recovery/goodput; HTTP/gRPC check request phases/deadlines; QUIC uses `qlog`.
8. **Ruled out competing hypotheses:** ICMP rate limiting, Wi-Fi MAC retries, host socket buffer overflows, CPU/decoder, queueing, PMTU, DNS/TLS, backend latency, and proxy retries.
9. **Safe:** prefers passive metrics, bounds active probes/`iperf3` to approved bitrate and windows, never saturates production links, never changes QoS/MTU/firewalls randomly.
10. **Repeatable verification:** re-measures identical protocol, rate/size, direction, endpoint, window, and app metrics post-fix with owner, rollback, and acceptance checks.

**Core principle:** **packet loss means nothing until you know which packets, where, in which direction, and over what window; jitter means nothing without an exact metric and unit; application impact depends on deadlines, buffering, recovery, and traffic type.** Since the same path can transfer files smoothly while breaking voice or inflating API p99 at the backend, accurate diagnosis correlates **time, packet sequences/ACKs, app metrics, and logs across multiple points** instead of judging the entire network by a single ping or throughput figure.
