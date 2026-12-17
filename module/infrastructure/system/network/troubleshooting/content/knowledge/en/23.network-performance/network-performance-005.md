# Relationship Between Bandwidth, RTT, and Concurrently In-Flight Data

A WAN link is committed by the provider at **1 Gbit/s**, yet an application transferring a large file achieves only around **50 Mbit/s**. A `speedtest` inside another internal network reads high, routers report no down links, and the path shows no obvious packet loss. Operations proposes upgrading bandwidth to 10 Gbit/s. However, if the TCP connection can only keep a small amount of **sent-but-unacknowledged** data at a 100 ms RTT, upgrading capacity will not necessarily improve single-stream throughput.

The issue lies in three tightly coupled variables: **available path bandwidth**, **round-trip time (RTT)**, and **in-flight data volume**. To utilize a high-capacity yet high-RTT path, the sender must be able to keep enough bytes "on the wire" so the link does not sit idle waiting for ACKs. This relationship is approximated by the **bandwidth–delay product (BDP)**, yet BDP is neither a direct throughput measurement nor a buffer setting to inflate endlessly.

This lesson belongs to the **Network Performance** chapter in the `NETWORK_TROUBLESHOOTING` module. The goal is analyzing issues from symptoms and blast radius through DNS, IP/routing, TCP, TLS, and HTTP; using measurements, packet captures, and logs to isolate causes instead of guessing configuration changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **link rate, bottleneck capacity, available bandwidth, measured throughput, and application goodput**.
2. Explain **RTT, minimum/base RTT, queueing delay, and one-way delay**, and why RTT changes under load.
3. Calculate **BDP = bandwidth × RTT** with accurate units; relate BDP to in-flight bytes/packets.
4. Understand the approximate ceiling `Throughput ≤ min(B, W/RTT)` and prerequisites to saturate a bottleneck.
5. Distinguish **TCP send window, receive window (rwnd), congestion window (cwnd), flight size, window scaling, and SACK**.
6. Recognize impacts of **slow start, congestion avoidance, packet loss, ECN, receiver backpressure, buffering, and bufferbloat**.
7. Understand why **single stream, multiple streams, and HTTP/2/gRPC/QUIC** produce different results over the same network path.
8. Design controlled measurements using `ping`, `ss`, `iperf3`, `tcpdump`/Wireshark, interface counters, and HTTP timings.
9. Analyze scenarios of high-speed WAN with low throughput, high throughput with poor latency, or asymmetric results between directions.
10. Write an evidence-based investigation report, formulate falsifiable hypotheses, and deploy narrow changes with rollback.

Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` below are documentation examples; they **are not real Internet addresses for live testing**. Load-generating commands must run only on approved lab/test endpoints with rate, duration, and operational limits.

## 2. Before Calculating: Align on Terminology

| Term | Unit | Interpretation | Must Not Infer |
| --- | --- | --- | --- |
| Link rate | bit/s | Nominal or negotiated speed of one link | End-to-end throughput will equal link rate |
| Bottleneck capacity (`B`) | bit/s | Capacity of the slowest rate-limiting hop along the path/direction | Always free bandwidth solely for this flow |
| Available bandwidth | bit/s | Remaining capacity after competing traffic, policy/shaping, and real limits | Equal to physical capacity |
| Network throughput | bit/s or byte/s | Actual data passing a measurement point per unit time | Equal to application goodput |
| Goodput | byte/s | Useful payload received/completed by app over measurement duration | Equal to wire rate; excludes overhead/retries |
| RTT | ms or s | Time for a signal to reach peer and reply to return to measurement point | Exactly twice one-way latency |
| Bytes in flight | byte | Bytes sent yet unacknowledged from sender/trace view | Equal to bytes physically inside fiber at any instant |
| `rwnd` | byte | Receiver-advertised window for unacknowledged data | Sender's congestion window |
| `cwnd` | byte | Sender's congestion window per TCP congestion control | Carried directly in TCP Window header field |
| BDP | bit or byte | Product of assumed capacity and RTT | Setting buffers to BDP automatically yields max bandwidth |

**Two notes:** An ISP contract rate is typically link/access plan capacity, while application throughput also faces shared load, TCP/TLS/IP overhead, shaping, retransmissions, proxies, and CPU/disk. Paths can be **asymmetric**: upload and download may have similar or distinct bottlenecks/RTTs; never collapse both directions into one number.

## 3. Units: Keep Bits, Bytes, MB, and MiB Distinct

- `1 byte (B) = 8 bits (b)`.
- `1 Mbit/s = 10^6 bit/s`, `1 Gbit/s = 10^9 bit/s` (decimal network rate units).
- `1 MB = 10^6 B`; `1 MiB = 2^20 B ≈ 1,048,576 B`.
- `1 ms = 0.001 s`; `80 ms = 0.080 s`.
- Measuring 80 MB of application payload in 10 s gives 8 MB/s or 64 Mbit/s goodput; this need not equal on-wire bytes due to protocol overhead.

**Unit conversion example:** A `100 Mbit/s` link can carry at most a nominal `100/8 = 12.5 MB/s` at an ideal data layer before overhead. Not 100 MB/s, and not 12.5 MiB/s. `12.5 MB/s ≈ 11.92 MiB/s`.

In tickets, always specify **bps/Bps**, base, and interval. Comparing `iperf3`, `curl`, cloud dashboards, and Wireshark without normalizing units easily creates 8× errors or MB/MiB confusion.

## 4. "Pipe" Thinking and BDP

### 4.1. A Path Can Be Wide Yet Long

Picture a stream of data crossing multiple routers. The bottleneck link can clock bytes quickly, yet ACKs from the receiver return only after one RTT. If the sender emits only a small burst and waits for confirmation, the link sits **idle for the remainder of the RTT**.

~~~mermaid
flowchart LR
    S["TCP sender\nLimited bytes in-flight"] -->|"B bottleneck"| P["WAN path\nLong RTT"]
    P --> R["TCP receiver\nACK + receive window"]
    R -->|"ACK after one RTT"| S
~~~

In an ideal model, the data volume needed to keep a bottleneck link busy for **one RTT** is:

\[
\boxed{\mathrm{BDP}_{\mathrm{bits}} = B_{\mathrm{bits/s}} \times RTT_{\mathrm{s}}}
\]

\[
\boxed{\mathrm{BDP}_{\mathrm{bytes}} = \frac{B_{\mathrm{bits/s}}\times RTT_{\mathrm{s}}}{8}}
\]

These formulas describe **concurrent data on the wire under assumed capacity and RTT**. With multi-flow traffic, per-flow bandwidth share and operating RTT vary with queueing. This is an analytical starting point, not proof of an app's throughput.

### 4.2. Example: 100 Mbit/s with 80 ms RTT

\[
\mathrm{BDP} = \frac{100\,000\,000 \times 0.080}{8}
= 1\,000\,000 \ \mathrm{bytes}
= 1\ \mathrm{MB} \approx 0.954\ \mathrm{MiB}.
\]

If the sender can keep only **64 KiB** unacknowledged, in a single stream with no other limits:

\[
T_{\text{window}} \approx \frac{65\,536\times 8}{0.080}
= 6\,553\,600\ \mathrm{bit/s}
\approx 6.55\ \mathrm{Mbit/s}.
\]

Even though the bottleneck allows 100 Mbit/s, a **64 KiB window** and 80 ms RTT can cap the stream around 6.55 Mbit/s. Real runs may differ: slow start, loss, pacing, CPU, receive window, and the application all affect outcome.

### 4.3. Example: 1 Gbit/s with 100 ms RTT

\[
\mathrm{BDP}=\frac{1\,000\,000\,000 \times 0.100}{8}
=12\,500\,000\ \mathrm{bytes}
=12.5\ \mathrm{MB}\approx 11.92\ \mathrm{MiB}.
\]

In ideal steady state, the sender needs capability to keep roughly **12.5 MB of bytes in-flight** to utilize the full 1 Gbit/s at 100 ms RTT. A TCP socket with a 1 MB effective window hits a window-based ceiling of:

\[
T_{\text{window}}\approx \frac{1\,000\,000 \times 8}{0.100}
=80\ \mathrm{Mbit/s}.
\]

Upgrading the link to 10 Gbit/s **without lifting window/RTT/CPU/loss limits** will not remove that 80 Mbit/s ceiling. That is why in-flight data must be measured before recommending capacity upgrades.

### 4.4. BDP Does Not Guarantee Full Throughput

A sender with ample `cwnd` and a receiver with ample `rwnd` still may not reach capacity if:

- The application does not generate enough data or uses sequential request/response protocols;
- CPU, TLS, disk, memory copies, NIC offloads, or socket buffers are bottlenecks;
- Network shaping/policing or competing traffic lowers available bandwidth;
- Packet loss, reordering, or ECN causes the congestion controller to cut rate;
- RTT rises due to queueing or path changes;
- The sender has pacing, rate limits, or a different TCP implementation;
- The server reads the socket slowly, continually advertising zero/small receive windows.

Always verify **necessary conditions** and **bottleneck evidence**, rather than treating BDP as a one-command "speed boost".

## 5. Window, RTT, and Throughput Formulas

### 5.1. Approximate Single-TCP-Stream Limit

If a connection allows at most `W` bytes outstanding and ACKs take `RTT`:

\[
T_{\text{window, bytes/s}} \lesssim \frac{W}{RTT}
\]

or:

\[
T_{\text{window, bits/s}} \lesssim \frac{8W}{RTT}.
\]

If usable bottleneck capacity is `B`:

\[
T_{\text{achievable}} \lesssim \min \left(B,\frac{8W}{RTT}\right)
\]

In practice, `W` means what the sender **can actually keep in flight**, constrained by **`cwnd`, receive window, application data, and rate/pacing controls**. This is a **simple upper-bound estimate**, not an exact theorem covering all TCP/QUIC congestion controllers and topologies.

### 5.2. Example: 256 KiB and 80 ms

\[
T_{\max}\approx\frac{262\,144\times8}{0.080}
=26\,214\,400\ \mathrm{bit/s}=26.2144\ \mathrm{Mbit/s}.
\]

If a host sits on a 1 Gbit/s path yet a single TCP stream plateaus at 25–27 Mbit/s over ~80 ms RTT, that is a **window-limited hypothesis worth checking**. It **does not prove** a window limit by itself: inspect `cwnd`, `rwnd`, `bytes_acked`, `bytes_in_flight`, app writes, retransmissions, and traffic shaping.

### 5.3. Enlarging the Window Can Raise the Ceiling Yet Does Not Cure Packet Loss

Increasing effective window from 256 KiB to 2 MiB at the same 80 ms RTT:

\[
T_{\max}\approx\frac{2\,097\,152 \times8}{0.080}
=209.7152\ \mathrm{Mbit/s}.
\]

This is a window-based ceiling, still bounded by the real bottleneck and not guaranteed. If packet loss knocks actual `cwnd` down to 128 KiB, raising the receiver buffer to 2 MiB may **yield zero throughput gain** because the bottleneck is congestion/loss, not receive window.

### 5.4. Why Lowering RTT Helps Latency-Sensitive Workloads

Holding a 1 MB window while RTT drops from 100 ms to 20 ms:

\[
T_{\text{window}}: 80\ \mathrm{Mbit/s} \rightarrow 400\ \mathrm{Mbit/s}.
\]

Sequential request/response round trips also shrink with RTT. **Yet lower RTT creates no extra capacity**: if the bottleneck is 50 Mbit/s, throughput remains capped there. Distinguish **latency optimization** from **capacity upgrades**.

## 6. Quick BDP Estimation Reference Table

Values below use SI units and assume steady RTT:

| Bottleneck `B` | RTT | BDP (bytes) | BDP (approx. MiB) | Meaning |
| ---: | ---: | ---: | ---: | --- |
| 10 Mbit/s | 50 ms | 62,500 B | 0.060 MiB | One flow needs ~61 KiB outstanding |
| 100 Mbit/s | 80 ms | 1,000,000 B | 0.954 MiB | ~1 MB needed in flight |
| 250 Mbit/s | 40 ms | 1,250,000 B | 1.192 MiB | 1.25 MB for 250 Mbit/s |
| 1 Gbit/s | 20 ms | 2,500,000 B | 2.384 MiB | Fast link, short path |
| 1 Gbit/s | 100 ms | 12,500,000 B | 11.921 MiB | Fast link, long path |
| 10 Gbit/s | 20 ms | 25,000,000 B | 23.842 MiB | Requires many concurrent bytes |
| 10 Gbit/s | 100 ms | 125,000,000 B | 119.209 MiB | Cannot assume every TCP flow hits this immediately |

Note: table BDP uses `B` as the assumed **bottleneck rate**. If a 10 Gbit/s link is shaped to 200 Mbit/s for an app, the BDP of the **flow's usable rate** at 100 ms RTT is ~2.5 MB, not 125 MB. Never plug a 10 Gbit/s NIC port speed into end-to-end BDP without evidence.

## 7. What Exactly Is "Data in Flight"?

### 7.1. Sent, ACKed, and Flight Size

In one TCP direction, unacknowledged bytes are approximately:

\[
\mathrm{FlightSize} \approx \mathrm{SND.NXT}-\mathrm{SND.UNA}
\]

using proper sequence arithmetic rather than naive subtraction across wraparound. `SND.NXT` is the next sequence number to send, `SND.UNA` is the lowest unacknowledged sequence number. Bytes sitting in application memory or kernel send queues **not yet transmitted** are not all in flight. SYN/FIN consume sequence space too, though throughput focuses on data bytes.

**In-flight data** in operational terms means bytes sent but not yet ACKed, including bytes already sitting in the receiver's buffer whose ACK has not returned yet. It does not mean every single one of those bytes is literally mid-flight inside the fiber at that instant.

### 7.2. Three Simultaneous Limits

~~~mermaid
flowchart TD
    A["App has bytes to send"] --> S["TCP sender / pacing"]
    C["Congestion window cwnd"] --> S
    R["Receiver window rwnd"] --> S
    S --> N["Flight size & ACKed bytes"]
    N --> B["Observed throughput"]
~~~

When the sender has plenty of data:

\[
\mathrm{FlightSize} \lesssim \min(\mathrm{cwnd},\mathrm{rwnd}_{\text{usable}})
\]

This is a useful intuition, **not the complete TCP state machine**. `rwnd` depends on outstanding bytes and the latest receiver advertisement; pacing and burst limits also apply. Use kernel telemetry (e.g., `ss -ti`) and trace analysis rather than trying to compute `cwnd` directly from one Wireshark column.

### 7.3. ACK Clocking and Continuous Transfer

As the receiver ACKs data, the sender injects fresh data onto the wire, maintaining an **ACK clock**. Gaps where the sender must wait for a small batch to be ACKed before sending more cap throughput by RTT. Keeping enough segments outstanding keeps the path busy; blasting bursts too rapidly into queues causes drops and inflates RTT. You need **enough bytes in flight with appropriate rate/pacing**.

## 8. Receive Window, Congestion Window, and Window Scaling

### 8.1. Receive Window (`rwnd`): Is the Receiver Reading Fast Enough?

The TCP receiver advertises its receive window via the TCP Window field (scaled if negotiated). If the server app reads the socket slowly, the receive buffer fills, advertised window shrinks or sends **Zero Window**, and the sender must pause/throttle even if the WAN has huge capacity.

Common pattern:

~~~text
Server -> Client: ACK, advertised window=0
Client -> Server: Zero Window Probe (stack-dependent)
Server -> Client: Window Update, window>0
Client -> Server: Data resumed
~~~

This is **receiver backpressure**, not proof that the WAN link lacks bandwidth. Inspect receive queues, app read loops, CPU/disk/DB, TLS processing, and socket buffer policy. Merely enlarging buffers when the app fails to read turns an early stall into a delayed stall.

### 8.2. Congestion Window (`cwnd`): Sender's Estimate of Network Capacity

`cwnd` is maintained by the sender's congestion control based on ACKs, loss, ECN, and algorithm logic. Under CUBIC, BBR, or other controllers, window growth/reduction and pacing differ. Do not assume "losing one packet always halves `cwnd`" on every modern TCP stack.

Wireshark sees the receive window in headers and estimates **bytes in flight**, yet **no TCP header field carries the sender's `cwnd`**. Linux `ss -ti` can show `cwnd`, `rtt`, `rto`, `mss`, `retrans`, and other fields depending on kernel/protocol/socket.

### 8.3. Window Scaling Is Negotiated During SYN

The original TCP Window field is 16 bits wide, maxing at 65,535. The TCP Window Scale option in SYN/SYN-ACK allows advertising larger receive windows when both sides support it, applying a shift count per TCP rules. Thus:

~~~text
Raw TCP Window = 32768
Window scale factor = 2^4 = 16
Effective advertised window ≈ 524288 bytes
~~~

This is an illustrative example when scaling applies. If a PCAP starts mid-stream without SYN/SYN-ACK, Wireshark **may not know the scaling factor**; never conclude the receive window is only 32 KiB from a single unscaled raw field. Window scaling is **receive-window signaling**, not a direct increase to `cwnd`.

### 8.4. BDP Does Not Mean "Just Set `tcp_rmem` Equal to BDP"

TCP autotuning dynamically grows receive/send buffers under load, yet kernel limits, per-socket policies, app `SO_RCVBUF`/`SO_SNDBUF`, and memory pressure alter outcomes. Never apply a global host-wide `sysctl` from a BDP formula on production: first identify **which limit is actually being hit**, expected memory usage, connection counts, and regression risks. 20,000 concurrent sockets with huge buffers can trigger severe RAM exhaustion.

## 9. RTT: Baseline, Under Load, and Queueing Time

RTT reflects propagation, packet serialization, queueing, host/device processing, and **both forward and return paths**. Half of RTT is not guaranteed to equal one-way latency due to asymmetric routing. RTTs from ICMP `ping`, TCP ACKs, TLS handshakes, and HTTP latency **are not identical**: measurement points, queues, QoS, server processing, and protocols differ.

Suppose:

~~~text
Idle:   min=18 ms, median=20 ms, p95=24 ms
Loaded: min=19 ms, median=130 ms, p95=430 ms
~~~

A sharp rise in p95 under load while min stays nearly flat points toward **queueing/bufferbloat** or slow device processing, not a longer physical route. Ten lossless pings also do not rule out TCP retransmissions in real workloads.

### 9.1. Base BDP vs. Loaded BDP

At a 100 Mbit/s bottleneck:

\[
BDP_{20ms} =100\,000\,000\times0.020/8=250\,000\ \mathrm{B}.
\]

When loaded RTT climbs to 120 ms:

\[
BDP_{120ms}=1\,500\,000\ \mathrm{B}.
\]

**The 1.25 MB difference may simply sit inside queues**, not bytes you "need to inject" to improve performance. Base/min RTT BDP serves as the reference to keep the bottleneck busy without creating excess queues. Loaded RTT reflects standing queues; pushing more uncontrolled in-flight bytes worsens p95.

### 9.2. HTTP Latency Is Not TCP RTT

`curl time_total` can include DNS, TCP, TLS, server wait, upload/download, and proxies. Never treat HTTP p95=400 ms as RTT when the app spends 350 ms querying a DB. Separate network RTT from application/queue timings using the right stage milestones.

## 10. Queueing Delay, Bufferbloat, and Rate Mismatches

If a FIFO bottleneck drains at `B` bit/s with `Q` bytes queued, extra delay is approximately:

\[
D_\mathrm{queue} \approx \frac{8Q}{B}.
\]

For a 1.25 MB queue at 100 Mbit/s:

\[
8\times1\,250\,000/100\,000\,000=0.1\ \mathrm{s}=100\ \mathrm{ms}.
\]

If a source pushes 130 Mbit/s into a 100 Mbit/s hop for 0.5 s, the queue ideally accumulates:

\[
(130-100)\times 10^6\times0.5/8=1\,875\,000\ \mathrm{B}.
\]

This ignores drops, scheduling, competing traffic, and ACK clocking, so do not use it as an exact predictor for every router. Still, it explains **high throughput alongside high latency** without continuous packet loss.

Too little buffer drops bursts; too much buffer inflates tail latency. AQM/QoS like FQ-CoDel/CoDel/RED/ECN can help manage queues in some environments, yet you must first locate the true bottleneck and inspect queue stats/counters; never enable or resize queues in production over a single BDP calculation.

## 11. Packet Loss, SACK, and Congestion Recovery on Long Paths

A TCP sender keeps many bytes outstanding; if a sequence range drops, cumulative ACKs stall at the missing byte while SACK reports out-of-order ranges received beyond it. The sender retransmits/recovers, and the controller adjusts `cwnd`/pacing per ACK, loss, ECN, or rate estimates.

- `TCP Retransmission` and `Duplicate ACK` in Wireshark are heuristics, not proof of bad cabling. Compare Seq/Ack/SACK on sender and receiver, checking capture drops/offloads.
- Long RTT stretches feedback/recovery loops; throughput can suffer even with large receive windows if **`cwnd` fails to sustain near BDP**.
- CUBIC, BBR, and other congestion-control variants respond differently to loss/ECN/rate; never apply the textbook `MSS/(RTT×√loss)` formula as a universal law across all TCP/QUIC flows.

| Limit Type | Indicators | What to Investigate |
| --- | --- | --- |
| Receiver-limited | Small advertised window, prolonged Zero Window | App reading, buffers, DB/disk |
| Congestion-limited | Low `cwnd`/`delivery_rate`, retrans, ECN, queue drops | Bottleneck, policing, congestion |
| Application-limited | No bytes queued to send, CPU/disk/server processing | Pipeline, serialization, request concurrency |
| Shaper/policer | Rate plateaus near policy cap, qdisc/flow counters | QoS, service cap, traffic class |
| Host resource | High CPU/softirq/TLS/IRQ/storage | Host profiling and NIC telemetry |

One stream can transition between these states over time; a single snapshot cannot diagnose sustained throughput.

## 12. Little's Law: Request Concurrency Is Not TCP Bytes in Flight

In a stable system with consistent units and windows:

\[
L=\lambda W.
\]

Here `L` is average requests in the system, `λ` is requests/s, and `W` is average time a request spends in the system (s).

For example, 500 requests/s at 120 ms average response time:

\[
L=500\times0.120=60\ \text{concurrent in-flight requests}.
\]

This is **application concurrency**, not BDP. Do not translate 60 requests into 60 TCP packets without knowing payloads and socket mappings.

A client sending the next request only after the previous finishes at 100 ms per request reaches roughly **10 requests/s** sequentially, even on a 1 Gbit/s link. Batching, caching, or bounded parallelism may help where business contracts allow; yet raising concurrency unboundedly can overload backends, build queues, and wreck p95.

| Problem | Formula and Units |
| --- | --- |
| Bytes on the wire to keep bottleneck busy | `B × RTT / 8` (bytes) |
| Rate capped by window `W` | `8W/RTT` (bit/s) |
| Average requests in progress | `RPS × response time` (requests) |
| Ideal 1 MB transfer at 100 Mbit/s | `1,000,000×8/100,000,000=80 ms` |

The 80 ms serialization time omits RTT, TLS, server work, and overhead. Components can overlap, so never blindly add timing diagrams.

## 13. RTT in TCP/TLS/HTTP/gRPC

A fresh TCP connection typically requires ~1 RTT for the three-way handshake. A full TLS 1.3 handshake typically adds another ~1 RTT (excluding processing, resumption, 0-RTT, TFO, and QUIC). HTTP request/response adds exchanges, serialization, and server work. Never claim every HTTPS connection always has exactly "2 RTT" of overhead.

A page waiting sequentially on **5 dependent API requests**, each taking one 100 ms RTT, spends roughly 500 ms on round-trip dependencies alone. Buying bandwidth will not erase serial dependencies. Reducing round trips, caching, coalescing, colocating backends, or parallelizing independent calls makes more sense—while preserving auth and consistency.

HTTP/2/gRPC multiplexes many logical streams onto **one TCP connection**. They share that connection's congestion window and receive window; 100 gRPC RPCs do not mean 100 TCP congestion windows. HTTP/3/QUIC over UDP has independent stream flow/congestion control and avoids certain cross-stream head-of-line blocking, yet remains bound by bandwidth/RTT/loss/CPU.

- Interactive APIs: prioritize p95/p99, round-trip count, queueing, and server work.
- Bulk transfers: track sustained goodput, bytes in flight, cwnd/rwnd, loss, and CPU/storage.
- Streaming and gaming: prioritize jitter, deadlines, loss, and stability rather than saturating the link.

## 14. What Do Single-Flow vs. Multi-Flow Tests Measure?

Suppose over the same WAN, one TCP flow gets 100 Mbit/s while four concurrent flows get 380 Mbit/s total on a ~500 Mbit/s bottleneck. That **suggests aggregate capacity was not fully tapped by one flow**, yet does not prove the single flow was receive-window limited. Other possibilities include `cwnd` growth, per-flow policers, ECMP path hashing, single CPU cores, server resources, or app serialization.

Each TCP connection normally maintains its own congestion state. N flows raise aggregate in-flight bytes while also competing for queues, triggering congestion, and affecting fairness. Likewise, 100 HTTP/2 streams on one TCP connection **are not equivalent** to `iperf3 -P 100` connections. When comparing results, record:

~~~text
number of TCP sockets
number of HTTP2/gRPC streams
number of concurrent app requests
traffic cap, duration, source/dest/route
CPU / TLS / disk / memory metrics
per-socket RTT/cwnd/rwnd/retrans
~~~

A multi-flow test hitting full capacity does not mean a real single-connection app will achieve that rate.

## 15. Baseline Measurements Before Optimizing

~~~text
SERVICE: file-upload-api, approved test workload
CLIENT / SERVER: OS, CPU, NIC, IP/port, interface, namespace
PATH: client -> ISP/VPN -> edge -> backend, NAT/proxy present?
UTC WINDOW: idle, under-load, post-change
CAPACITY: link plan, true bottleneck, shaping/QoS, per direction
RTT: idle and loaded min/median/p95, adequate sampling
TCP: RTT/RTO/MSS/cwnd/rwnd/in-flight, retrans, ACK, pacing
NETWORK: interface drops, qdisc/queue metrics, ECN, MTU/PMTU
APP: useful payload, goodput, duration, p95/p99, error rate
TEST: source, target/port, duration, concurrency, traffic cap
SECURITY: permission, blast radius, rollback, owner
~~~

Do not mix `ping` RTT to an office router, a speedtest to an ISP server, and HTTPS throughput over VPN into the same BDP equation. Where a reverse proxy/CDN/LB terminates TCP, analyze each **TCP leg** separately (client→proxy and proxy→origin): each leg has its own RTT, congestion state, receive window, and bottleneck.

## 16. Linux: Observing Routes, Sockets, Interfaces, and Queues

~~~bash
date -u +%FT%TZ

# Check route in the workload's actual network namespace.
ip route get 203.0.113.20
ip -6 route get 2001:db8::20

# Reference ICMP RTT if endpoint allows; does not replace TCP RTT.
ping -c 10 -i 1 203.0.113.20

# Socket metrics and connection states.
ss -tinm
ss -tan state established

# Read-only counters for actual interface, adjust eth0 as needed.
ip -s link show dev eth0
tc -s qdisc show dev eth0

# If available and authorized.
sudo ethtool -S eth0
~~~

Depending on kernel, `ss -tinm` can show `rtt`, `rto`, `cwnd`, `ssthresh`, `mss`, `delivery_rate`, `pacing_rate`, `retrans`, `bytes_acked`, `rcv_space`, and `skmem`. `cwnd` is typically printed in **MSS-sized segments**, not bytes. Never infer `cwnd` from Wireshark's Window field: that is the advertised receive window.

Interface counters include background traffic and offloads, so byte deltas are not automatically goodput for a specific socket. `tc -s qdisc` sees only Linux-managed queues; queues inside switches, modems, or ISPs do not appear there. A 1-second snapshot also cannot describe a 10-minute transfer: collect metrics by **timeline, direction, and 5-tuple**.

## 17. Measuring Throughput with iperf3 Without Congesting Production

**`iperf3` is an active load-generating tool.** Run it only on authorized test machines with an owner and rate/duration caps. Firing load tests at unauthorized public IPs, saturating shared links, or probing out-of-scope servers is improper. Deploy test servers on approved lab/test hosts with tightly scoped firewall rules.

~~~bash
# On authorized test receiver only.
iperf3 -s -B 192.0.2.20 -p 5201

# On test sender (replace with real test IP):
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -O 2

# Reverse test server -> client; -R does not bypass security policies.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -O 2 -R

# Multiple TCP flows only when owner approves and headroom exists.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 4 -O 2

# Low-rate capped UDP pacing; understand impact before running.
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -t 10
~~~

Documentation addresses will not connect on the real Internet; substitute lab IPs. `-O 2` omits warm-up from the reported summary per `iperf3` implementation; it does not make TCP "skip slow start" operationally. TCP `-P 4` opens four streams/connections, distinct from HTTP/2 streams. UDP `-b 5M` is the tool's target send rate, not guaranteed 5 Mbit/s reception; check receiver reports/loss/jitter.

**Reading output:** inspect both sender and receiver rates, bytes, retransmission counts, test direction, measured interval, CPU utilization, and warnings. `iperf3`'s TCP `Retr` count depends on kernel/API support and does not equal all network packet drops. `iperf3` measures transport traffic, not full HTTP/TLS/app goodput; if the real app uses proxies/TLS/DB, measure at the application layer too.

If a target link is only 20 Mbit/s carrying critical services, **do not default to a 10-second saturating run**. Use a lab, reduced rate, or separate cohort; step load gradually with monitoring and stop criteria.

## 18. Wireshark: Observing ACKs, In-Flight Bytes, and Receive Window

### 18.1. Selecting the Right TCP Stream and Vantage Point

To inspect BDP/flight size from PCAPs, you need the exact 5-tuple, post-NAT source/destination, both data and ACK directions, the initial handshake for window scaling, and checks for capture drops/offloads. Wireshark's `tcp.stream` is a per-file index, not an on-wire ID. If a proxy terminates TCP, client→proxy and proxy→origin are **two separate TCP legs** with distinct Seq/Ack/`cwnd`.

~~~wireshark
tcp.stream == 7
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.zero_window
~~~

These are **display filters**, not capture BPF filters. Before filtering `tcp.stream == 7`, locate the right flow and its actual index in the capture. For capture filters, use e.g. `tcp and host 198.51.100.20 and port 443` when targeting an authorized test host.

### 18.2. Bytes in Flight Equals Unacknowledged Data

~~~text
C -> S Seq=1001 Len=1000  (bytes 1001..2000)
C -> S Seq=2001 Len=1000  (bytes 2001..3000)
S -> C Ack=1001           (has not acknowledged data 1001..3000)
Outstanding data ~2000 bytes
S -> C Ack=3001           (cumulatively confirms through byte 3000)
Outstanding data ~0 if nothing else emitted
~~~

This is simplified logic; ACKs can be delayed/lost, SACK can confirm non-contiguous ranges, and captures can drop frames. `tcp.analysis.bytes_in_flight` (if available in your Wireshark version) **is an estimate from the capture**, not kernel `cwnd`. The TCP header Window field is the **receiver-advertised window**, not sender `cwnd`.

### 18.3. ACK RTT and Capture Effects

`tcp.analysis.ack_rtt`, when matched to the right ACK, helps estimate RTT from one vantage, yet retransmission ambiguity, delayed ACKs, capture drops, timestamp offsets, and NIC offloads introduce error. Never derive exact one-way latency from one frame's RTT.

If a capture misses SYN/SYN-ACK, Wireshark may not know the window scale. A raw Window=32768 cannot prove an effective window of 32 KiB. If the receiver emits `Zero Window`, inspect app read queues rather than equating it with low `cwnd` from loss.

## 19. Measuring Application Goodput, DNS/TCP/TLS, and Server Time

Use a read-only HTTP GET or an approved test object:

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 30 \
  -sS -o /dev/null \
  -w 'ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s downloaded=%{size_download}B speed=%{speed_download}Bps\n' \
  https://files.example.com/test-object
printf 'curl_exit=%s\n' "$?"
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative milestones**; never sum them into another total. `speed_download` in bytes/s is computed by curl, not full wire rate. `remote_ip` may be a CDN/VIP/forward proxy; verify path if measuring origin.

For example, downloading 100 MB of useful data in 12.5 s:

\[
G=\frac{100\,000\,000\times8}{12.5}=64\ \mathrm{Mbit/s}.
\]

This is only average goodput over the test interval, not proof bottleneck capacity is 64 Mbit/s if setup, server wait, or cache misses took most of the time. Isolate the transfer phase and test a sufficiently large object alongside CPU/proxy/DB telemetry.

Never use `-k` to skip TLS certificate verification and declare the app healthy. `http_code=000` requires inspecting stderr/exit code; curl defaults to exit 0 on HTTP 503 unless fail flags are enabled, so capture both HTTP status and request outcome.

## 20. Windows: Observing Adapters and TCP Policy with Read-Only Commands

~~~powershell
ping -n 10 198.51.100.20
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
Get-NetAdapterStatistics
netsh interface tcp show global
curl.exe --retry 0 --connect-timeout 3 --max-time 30 -sS -o NUL -w "code=%{http_code} total=%{time_total}s speed=%{speed_download}Bps\n" https://files.example.com/test-object
~~~

`Test-NetConnection` checks TCP connectivity at test time, **not TLS/HTTP goodput**. `Get-NetAdapterStatistics` reports adapter-wide counters, not app-specific metrics. `netsh interface tcp show global` reads settings without altering them. Call `curl.exe` explicitly to avoid the `curl` alias in older PowerShell versions. `NUL` is the Windows null sink; commands and counters vary across builds.

Do not change TCP autotuning/receive windows across an entire Windows fleet over one low `speedtest`.

## 21. Controlled Comparisons: Single Flow, Multi-Flow, and Per Direction

Before running `iperf3` or HTTP load tests, lock down:

| Variable | Settings to Record |
| --- | --- |
| Test source/destination | Real IP, exact namespace, port, region, and route |
| Protocol | `iperf3` TCP, `iperf3` UDP, or real HTTPS; do not mix |
| Duration / warm-up | Sufficient window approved by owner |
| Parallelism | 1 TCP socket, then 2 or 4 if authorized |
| Direction | Client→server upload and download/reverse separately |
| Rate cap | Cap preventing impact to co-tenants on shared links |
| Metrics | Idle/loaded RTT, bytes/time, retrans/queue, CPU/disk |
| Stop criteria | p95/loss/drops breaching threshold, user traffic impacted |

**Hypothetical data example:**

~~~text
Test A: 1 TCP connection, 10s -> 95 Mbit/s
Test B: 4 TCP connections, 10s -> 365 Mbit/s aggregate
Test C: HTTPS app upload, 1 connection -> 68 Mbit/s
Min RTT ~85 ms, server NIC negotiated 1 Gbit/s
~~~

This shows multiple flows utilize higher aggregate capacity than one flow, yet **does not automatically prove** the single flow hit a receive-window limit. Per-flow policers, `cwnd` growth, packet loss, TLS CPU, app serialization, or disk can also explain it. Measure `cwnd`, `rwnd`, retrans, CPU, and app metrics before making changes.

If upload and download have differing QoS or paths, compare `iperf3 -R` against normal runs on authorized lab endpoints. An `iperf3` result does not reflect a full HTTPS path through CDN, WAF, TLS, and backend.

## 22. Ten-Step Diagnostic Workflow

1. **Identify workload:** large file transfer or interactive API? Record goodput/latency/p95/p99 SLOs, error counts, and exact symptoms.
2. **Scope blast radius:** client, ISP, region, source/target, upload/download direction, proxy/VPN/CDN, protocol, and UTC window.
3. **Check DNS/route:** actual A/AAAA destination, path, MTU/tunnel/QoS, forward/return NAT/routes, and endpoints.
4. **Measure RTT and capacity:** idle min RTT, loaded RTT, bottleneck/shaping rates on the exact path; never assume 10 Gbit/s NIC equals end-to-end capacity.
5. **Compute BDP with units:** `B×RTT/8`, using base RTT and grounded rate; write both bytes and MiB.
6. **Read TCP state over time:** app send data, `cwnd`, advertised receive window, socket queues, bytes in flight, loss/ECN, pacing, delivery.
7. **Test single vs. parallel within limits:** compare 1 flow and 2/4 flows in lab, test reverse, without unapproved saturation.
8. **Separate app from network:** TLS CPU, app read/write/DB, HTTP timings, receive backpressure, queue/packet drops, separate proxy TCP legs.
9. **Change one variable where possible:** fix loss/route/PMTU/QoS, scoped buffer policy, batching/concurrency, or upgrade capacity only when proven.
10. **Canary/rollback and accept:** re-measure same-source/same-load goodput, loaded RTT, retrans, CPU/RAM, HTTP/gRPC errors, and p95/p99 latency.

A change might raise goodput while worsening p99 and queueing. Acceptance must rely on **user goals**, not just one test's speed number.

## 23. Symptom and Hypothesis Matrix

| Symptom | Hypothesis to Test | Distinguishing Evidence |
| --- | --- | --- |
| 1 Gbit/s link, single TCP ~25 Mbit/s, 80 ms RTT | Effective flight size ~256 KiB | cwnd/rwnd/flight, sender backlog, no-loss evidence |
| 4 TCP flows several times faster than 1 flow | Per-flow limit or cwnd/congestion dynamics | Socket state, flow shaping, CPU, path |
| Loaded RTT climbs 20→300 ms as traffic rises | Bufferbloat/queueing | Qdisc/router queues, ECN, ingress/egress rates |
| Prolonged TCP receive Zero Window | Slow receiver app reads | Socket queues, disk/DB/CPU |
| Data retrans/SACK gaps | Loss/reordering/recovery | Two-sided PCAP, NIC/switch drops |
| Fast TCP ACK of request, slow response | App/backend wait | Traces, DB/worker queues, HTTP TTFB |
| Fast TCP `iperf3`, slow HTTPS | TLS/app/proxy/disk or different path | Same endpoint/route, CPU, HTTP timings |
| Fast one direction, slow reverse | QoS/path/host asymmetry | Reverse test, per-direction counters |
| Slow DNS, fast post-connect transfer | DNS/cache/DoH/CNAME path | Resolver logs, TTL, reused connections |
| HTTP/2/gRPC timeout despite healthy TCP | L7 stream flow control, backend/timeouts | `grpc-status`, upstream/sidecar logs |
| Upgraded capacity yet app stays slow | Bottleneck is not link rate | Flight/window/loss/CPU/app concurrency |
| Enlarged buffers yet p99 degraded | Queueing/backpressure stretched longer | Loaded RTT, queue delay, resource counters |

## 24. Scenario A — 1 Gbit/s WAN, 100 ms RTT, Single TCP Only ~40 Mbit/s

**Hypothetical context:** An app transfers large objects between two DCs. The carrier provides 1 Gbit/s and aggregate tests approach capacity, yet a continuous stream reaches only 40–45 Mbit/s.

~~~text
WAN bottleneck capacity: ~1 Gbit/s (measured on same path)
Idle/base RTT: 100 ms
Application: continuous data streaming, no major app pauses
Single TCP goodput: 42 Mbit/s
Sender cwnd: sufficiently large per telemetry
Effective receiver-advertised window: ~512 KiB
Retransmissions: low during measurement window
~~~

**Calculation:**

\[
BDP = 1\,000\,000\,000 \times0.100/8
=12\,500\,000\ \mathrm{B}=12.5\ \mathrm{MB}.
\]

512 KiB window:

\[
T_\mathrm{window}\approx \frac{524\,288\times8}{0.100}
=41.94304\ \mathrm{Mbit/s}.
\]

42 Mbit/s **matches** the receive-window-limited hypothesis. Yet arithmetic alignment alone is not proof: verify the socket actually hits the receive-window cap rather than `cwnd`, shaping, or CPU also sitting around that rate.

**Investigation:** capture SYN to verify Window Scale, kernel socket `rcv_space`/receive queue, app read speed, autotuning/`SO_RCVBUF`, free host memory, and single-flow steady-load tests. When raising receive windows for **that exact app cohort**, monitor per-socket RAM, retrans, p95, and host pressure.

**Controlled remediation:** only after proving a receive-window bottleneck, make scoped app/socket/kernel policy adjustments with owner/rollback. Never allocate 125 MB per socket host-wide just because a 10 Gbit/s link exists unmeasured. **Verify:** flight/throughput rise without memory exhaustion or latency regressions.

## 25. Scenario B — Long RTT and Unstable Congestion Window Growth

**Hypothetical context:** A branch downloads files over a 500 Mbit/s path with 40 ms idle RTT. Receive window is ample, yet a single stream runs at 60–90 Mbit/s with clusters of TCP retransmissions when competing traffic rises.

**Calculation:**

\[
BDP=\frac{500\,000\,000\times0.040}{8}
=2\,500\,000\ \mathrm{B}=2.5\ \mathrm{MB}.
\]

Suppose sender `cwnd` stabilizes around 200 KiB during one phase:

\[
T_{\text{cwnd estimate}}\approx
\frac{204\,800\times8}{0.040}=40.96\ \mathrm{Mbit/s}.
\]

This is the window ceiling at **one instant**; 60–90 Mbit/s average goodput occurs when `cwnd` climbs higher in other phases. Never use one 200 KiB snapshot to explain an entire 10-minute transfer without a timeline.

**Indicators:** `ss -ti` shows fluctuating `cwnd`/`delivery_rate`, receive window is not the limit, PCAP shows SACK gaps/retransmissions, and router queue drops/policer events coincide in time.

**Qualified conclusion:** likely congestion/loss/policer; do not rush to raise TCP receive buffers. **Verify:** inspect the hop with loss/ECN/policing, re-measure single-flow, loaded RTT, retransmissions, and app goodput under equivalent load; adjust QoS/routing only with proof.

## 26. Scenario C — 100 Mbit/s Link Achieves Full Throughput Yet Terrible p99

**Hypothetical context:** An office uploads backups near 100 Mbit/s while video calls suffer heavy lag. Retransmissions are low, yet loaded ping p95 climbs from 20 to 250 ms.

Suppose the queue reaches ~2 MB at the 100 Mbit/s hop:

\[
D_{\mathrm{queue}}\approx\frac{2\,000\,000\times8}{100\,000\,000}
=0.16\ \mathrm{s}=160\ \mathrm{ms}.
\]

**Interpretation:** the bottleneck is saturated with a deep queue, so throughput need not drop. Looking only at download speed tempts declaring "the network is fine", yet interactive SLOs are broken. The 2 MB queue figure is illustrative; check qdisc/router/ISP telemetry or estimate via loaded RTT and path.

**Remediation:** identify the bottleneck/traffic classes, evaluate shaping just below true capacity, fair queueing/AQM, or backup scheduling as appropriate. Never "enlarge TCP buffers to go faster" when queueing delay is the fault. **Post-check:** backups still hit adequate goodput, video/HTTP p95/p99 drop, and queue drops/ECN/fairness are monitored.

## 27. Scenario D — Path Has Headroom Yet Application Sends Insufficient Data

**Hypothetical context:** An HTTPS upload API runs over a measured 200 Mbit/s, 15 ms RTT path, yet app uploads reach only 8 Mbit/s. TCP `iperf3` from the same source to an authorized test receiver approaches 180 Mbit/s; server app logs show slow disk/DB reads and socket send queues stay nearly empty.

**Evidence:** sender rarely has bytes outstanding, CPU/serialization/disk waits are high, while network queues/drops and TCP retransmissions are low. `iperf3`'s path may bypass TLS proxies; verify the route before ruling out the network completely.

**Inference:** upgrading link speed helps nothing if the app supplies only 1 MB/s. BDP cannot manufacture application bytes; large `cwnd` paired with tiny flight size signals **application-limited** sending.

**Remediation:** profile the producer/streaming app, avoid synchronous disk reads or DB stalls on the upload path where architecture permits, and consider controlled batching. **Verify:** app emits steady data, goodput and error rates improve on the exact HTTPS workflow, without dangerous CPU/RAM or backpressure spikes.

## 28. Scenario E — Sequential API RTTs Unimproved by Extra Bandwidth

**Hypothetical context:** A UI must make five sequential API calls to render a screen. Each request is a few KiB over a 500 Mbit/s WAN at 100 ms RTT. The page takes over 0.5 s despite low CPU and network utilization.

**Model:** each request depends on the prior response, so **five network request-response round trips** take at least ~5×100 ms = 500 ms in assumed RTTs alone. Payloads are tiny, making serialization on 500 Mbit/s negligible compared to RTT.

**Do not conclude:** "the server needs 10 Gbit/s", since latency/dependencies dominate. Use browser waterfalls/APM traces/HTTP connection reuse to count round trips, server work, and truly serial calls.

**Improvement path:** trim serial dependencies, aggregate APIs, add CDN caching, colocate services, or parallelize independent calls within concurrency limits. At high request rates, use `L=RPS×response time` to size concurrency while watching server queues and p95/p99.

**Post-check:** end-user page time improves without downstream amplification, preserving auth, tracing, and consistency.

## 29. Scenario F — Four TCP Flows Outperform One Flow

**Hypothetical context:** Single-flow `iperf3` gets 90 Mbit/s while `-P 4` gets 340 Mbit/s on a path measured near a 400 Mbit/s bottleneck. CPU is not visibly saturated.

**Known:** aggregate flows utilize more capacity than one flow. **Unknown:** whether the limit is a per-flow policer, `cwnd` growth, ECMP path hashing, receive window, TCP algorithm, packet loss, server app concurrency, or a different NIC path.

**Verification:** test 1 flow in both directions, `ss -ti`/receive window, retrans/RTT, route hashes, and policer/QoS counters from the same source/dest/vantage. If multi-flow spikes loaded RTT and pushes co-tenants into queues, increasing parallelism may be the wrong fix.

**Decision:** do not rewrite the app to "open 100 TCP sockets" just because a multi-flow test ran faster; address per-flow policy, congestion/loss, or app pipelining with a canary.

## 30. Scenario G — Good Download Speed Yet Poor Upload Speed

**Hypothetical context:** A site on a 500/50 Mbit/s Internet plan downloads at 450 Mbit/s and uploads at 40 Mbit/s; users report choppy voice/video uploads during backup hours.

**Evidence needed:** 50 Mbit/s uplink contract, reverse `iperf3` from authorized test hosts, interface/qdisc upload utilization, loaded RTT, queue delays, packet drops, and upstream policing. Never cite the 450 Mbit/s download to argue upload "should also be 450".

**Inference:** the true uplink bottleneck sits near 50 Mbit/s while competing apps build queues and inflate latency. If only one client uploads far slower, check `cwnd`/`rwnd`/CPU/application for that specific flow.

**Remediation:** schedule/throttle backups, apply egress QoS/AQM, or plan uplink capacity upgrades if sustained saturation is proven; avoid pointless download upgrades. **Verify:** real-time p95 latency and upload completion times meet SLO.

## 31. Scenario H — VPN/PMTU Slows Large Transfers Despite Clean Ping

**Hypothetical context:** TCP handshake/TLS usually succeed and small HTTP GETs return 200, yet large object transfers over VPN stall or hit heavy retransmissions. The VPN/tunnel lowers MTU while ICMP Packet Too Big/Fragmentation Needed may be blocked from reaching the sender.

**Why ping misleads:** small ICMP echo payloads do not test large TCP segments, TLS records, or tunnel encapsulation. A host negotiates MSS from its local interface while the tunnel adds overhead downstream, creating a PMTU issue mid-path.

**Investigation:** SYN MSS, actual packet sizes and DF/IPv6 PMTU, ICMP/ICMPv6 errors, retransmitted Seq ranges, two-end tunnel captures, and network policies. Never infer a path handles all packet sizes from "ping OK".

**Remediation:** fix PMTUD/ICMP policy or apply MSS clamping/tunnel MTU per approved architecture, rather than lowering every host MTU arbitrarily. **Post-check:** large transfers finish steadily, RTT/retrans drop, and other traffic/security policies show no regressions.

## 32. Practice Exercises with Answers

### Exercise 1 — Convert bit/s to byte/s

What is the ideal data rate in MB/s of a 100 Mbit/s link?

**Answer:** `100/8=12.5 MB/s` (decimal) or ~11.92 MiB/s. This is an ideal rate before overhead and competing traffic.

### Exercise 2 — BDP of 100 Mbit/s and 80 ms

Calculate ideal in-flight bytes to keep the bottleneck busy.

**Answer:** `100,000,000×0.08/8=1,000,000 B` = 1 MB ≈ 0.954 MiB.

### Exercise 3 — BDP of 1 Gbit/s and 100 ms

What is the result in MB and MiB?

**Answer:** `1,000,000,000×0.1/8=12,500,000 B=12.5 MB≈11.92 MiB`. This is not a rule to blindly assign 12.5 MB buffers to every connection.

### Exercise 4 — BDP of a 10 Mbit/s Link at 50 ms RTT

Are tens of MB in flight required?

**Answer:** `10,000,000×0.05/8=62,500 B≈61.0 KiB`, so tens of MB are unnecessary in an ideal model.

### Exercise 5 — 64 KiB Window at 80 ms RTT

What is the approximate throughput ceiling in Mbit/s?

**Answer:** `65,536×8/0.08=6,553,600 bit/s=6.5536 Mbit/s`, assuming a window-limited stream with continuous data.

### Exercise 6 — 256 KiB Window at 80 ms RTT

Exact answer using KiB?

**Answer:** `262,144×8/0.08=26,214,400 bit/s=26.2144 Mbit/s`. Not 256 Mbit/s.

### Exercise 7 — Increasing Bandwidth While Keeping Window Fixed

A TCP flow limited by a 1 MB window at 100 ms RTT is capped at 80 Mbit/s. Does upgrading the link 1→10 Gbit/s raise this ceiling to 800 Mbit/s?

**Answer:** No. `1,000,000×8/0.1=80 Mbit/s` stays unchanged if W and RTT stay fixed, before other limits.

### Exercise 8 — Lowering RTT

With a 1 MB window, RTT drops from 100 ms to 20 ms; how does the window-limited ceiling change?

**Answer:** From `80` to `400 Mbit/s`. Yet if the bottleneck is only 50 Mbit/s, actual throughput remains capped by the bottleneck.

### Exercise 9 — Raw Window and Scaling

Wireshark shows raw TCP Window 32768 with validly negotiated 2^4 scaling. Effective window?

**Answer:** `32768×16=524288 B=512 KiB`. If the PCAP lacks SYN, the scaling factor cannot be safely assumed.

### Exercise 10 — `cwnd` in MSS

Kernel reports `cwnd=100` MSS-sized segments, MSS=1460 B, RTT=50 ms. Estimated rate if `cwnd` is the main limit?

**Answer:** `W≈146,000 B`; `146,000×8/0.05=23,360,000 bit/s=23.36 Mbit/s`. Estimate only, omitting pacing/retrans/app.

### Exercise 11 — `cwnd` or `rwnd`?

A TCP packet sent from the server carries `Window=2048`. Is that the server sender's congestion window?

**Answer:** No. Window is the receive window advertised by the server for **client→server** data, potentially scaled. `cwnd` is sender congestion-control state requiring sender telemetry.

### Exercise 12 — ACKs and In-Flight Data

Client sends two segments `Seq=1001 Len=1000` and `Seq=2001 Len=1000`; latest server ACK is 1001. How many data bytes remain unACKed in the simple model?

**Answer:** ~2000 B sent unacknowledged; when ACK=3001 arrives, all 2000 B are confirmed.

### Exercise 13 — Little's Law

A system handles 500 req/s at 120 ms average latency. Average requests in flight?

**Answer:** `500×0.12=60 requests`. Not 60 TCP packets/bytes.

### Exercise 14 — Concurrency Needed for Request Throughput

To sustain ~250 req/s at 80 ms average response time, how many outstanding requests are needed on average per Little's Law?

**Answer:** `L=250×0.08=20 requests`, under steady-state conditions and consistent timing/request definitions.

### Exercise 15 — Sequential APIs and RTT

A UI makes five dependent API calls; each requires roughly one 100 ms RTT with negligible processing. Estimated minimum network wait?

**Answer:** Roughly `5×100=500 ms`, excluding overhead or server time. Adding bandwidth does not remove dependencies.

### Exercise 16 — 1 MB Queue Delay at 200 Mbit/s

If a FIFO queue holds 1,000,000 B draining at 200 Mbit/s, what is the approximate queue delay?

**Answer:** `1,000,000×8/200,000,000=0.04 s=40 ms`.

### Exercise 17 — 2 MB Queue Delay at 100 Mbit/s

Result?

**Answer:** `2,000,000×8/100,000,000=0.16 s=160 ms`. This is a latency component, not base network RTT.

### Exercise 18 — Queue Growth When Arrival > Service

Traffic arrives at 130 Mbit/s and drains at 100 Mbit/s for 0.5 s; assuming no drops, how much does the queue grow?

**Answer:** `30,000,000×0.5/8=1,875,000 B=1.875 MB`. Do not apply verbatim when queues have QoS/drops/flow feedback.

### Exercise 19 — Base BDP vs. Loaded BDP

100 Mbit/s bottleneck, 20 ms idle RTT, 120 ms loaded RTT. Should you force 1.25 MB more in flight because loaded BDP is higher?

**Answer:** Not by default. The gap can represent bytes sitting in queues; pushing more only worsens bufferbloat. Check congestion/queues and target SLOs.

### Exercise 20 — Single Flow vs. Multiple Flows

One TCP flow hits 90 Mbit/s; four flows hit 350 Mbit/s total. Is an undersized single-flow receive window proven?

**Answer:** No. Per-flow QoS, path hashing, `cwnd`/congestion, CPU, or application could explain it. Inspect `cwnd`/`rwnd`/flight/retrans and controlled tests.

### Exercise 21 — Do HTTP/2 Streams Add `cwnd`s?

One HTTP/2 connection carries 100 logical streams. Are there 100 TCP congestion windows?

**Answer:** No. Streams share a single TCP connection and TCP congestion/receive state, while HTTP/2 adds its own flow control.

### Exercise 22 — Receiver Zero Window

A TCP receiver continually advertises `window=0`. What should you check first?

**Answer:** Socket receive buffers, app read speed, CPU/disk/DB/backpressure; do not default to upgrading WAN bandwidth or blaming packet loss.

### Exercise 23 — TCP Retransmission Heuristic

Wireshark labels a retransmission. Did a router definitely drop a data packet?

**Answer:** No. Could be real loss, ACK loss, reordering, capture dropped frames/offload; verify Seq/Ack/SACK and multi-vantage captures/counters.

### Exercise 24 — HTTP vs. iperf3

`iperf3` TCP in the same region reaches 800 Mbit/s while an HTTPS app hits only 80 Mbit/s. Does that prove the HTTPS path is fine?

**Answer:** No. `iperf3` may bypass TLS/WAF/proxy/cache/DB; check identical source/route/target, app CPU/storage, and HTTP timings.

### Exercise 25 — What Makes High-Rate UDP Testing Dangerous?

Why avoid running `iperf3 -u` at high bitrate on shared production links to "measure max bandwidth"?

**Answer:** A UDP sender can flood queues, cause drops, and disrupt user traffic without TCP-style congestion backoff. Run only in labs with rate caps/stop criteria and receiver permission.

### Exercise 26 — Asymmetric Directions

40 Mbit/s upload, 450 Mbit/s download on a 500/50 plan. Should 450 be your expected upload?

**Answer:** No. Up/down have different capacities and QoS. Check egress shaping/upload link and loaded RTT rather than combining directions.

### Exercise 27 — 1 GB File over 200 Mbit/s Link

During continuous transfer over a 200 Mbit/s bottleneck, what is the ideal minimum serialization time for 1 GB (decimal)?

**Answer:** `1,000,000,000×8/200,000,000=40 s`, excluding RTT/setup, TCP/IP overhead, loss, and app processing.

### Exercise 28 — High Loaded RTT Without Ping Loss

Idle RTT 20 ms, loaded p95 300 ms, 0% loss across 10 pings. Can you conclude zero congestion?

**Answer:** No. Queueing/bufferbloat inflates delay before dropping; small ping samples/same QoS do not represent TCP. Measure queues/ECN/retrans/loaded latency.

### Exercise 29 — TTFB and Cumulative curl Milestones

`time_connect=0.030s`, `time_appconnect=0.080s`, `time_starttransfer=0.300s`, `time_total=0.500s`. Should you add them all to 0.910s?

**Answer:** No. Cumulative milestones from transfer start include prior phases; total is 0.500 s. Post-first-byte to completion is ~0.200 s under consistent transfer semantics.

### Exercise 30 — Conclusion and Action

A 1 Gbit/s path has high RTT, no `cwnd`/`rwnd`/loss telemetry yet, and the app is slow. Should you immediately set all TCP buffers to 100 MB?

**Answer:** No. Gather baseline, BDP for true bottleneck/RTT, per-socket state, receiver/app/CPU, loss/queues, and controlled tests first. Tune only the proven bottleneck with owner, canary, rollback, and p95/memory regression checks.

## 33. Network Performance Investigation Report Template

~~~text
INCIDENT / WORKLOAD:
Ticket, owner, UTC window, and impact:
Source network/client OS/app, destination hostname/IP:
Path DNS -> IP/routing -> TCP/TLS/HTTP/gRPC:
Business SLO: p95/p99, transfer completion, error rate:
Traffic direction, payload size, request concurrency:
Does app use TCP, HTTP/2/gRPC, or QUIC? Forward proxy/CDN present?

NETWORK PATH:
Contracted link tier, bottleneck/available bandwidth evidence:
WAN/VPN/tunnel, MTU/MSS, QoS/shaping/policer, NAT:
Forward/return routes, interface counters, queue drops/ECN:
Idle RTT min/p50/p95; loaded RTT min/p50/p95:
Do loss/retrans and measurement methods (ICMP/TCP/iperf3) differ?
Address families (IPv4/IPv6), endpoint cache/route selection:

BDP:
Bottleneck B (bit/s) and data source:
Selected RTT (s), minimum/base or loaded:
BDP = B × RTT / 8 (bytes), converted clearly to MB/MiB:
If W=... bytes, window ceiling=8W/RTT:
Other limits that could keep actual lower:
Do not treat BDP as a mandatory host-wide buffer value:

TCP / APPLICATION EVIDENCE:
TCP 5-tuple, proxy leg, socket/stream count:
Kernel rtt/rto/cwnd/mss/retrans/pacing_rate/delivery_rate:
Receiver advertised window/window scaling, zero window:
Wireshark Seq/Ack/SACK, estimated flight, capture vantage:
CPU/softirq, memory, TLS, disk/DB, app send/read:
HTTP timing, server wait, gRPC status, cache hit/miss:
Single/multi/reverse iperf3 with authorization and caps:
Wire throughput vs. application goodput, units and interval:

HYPOTHESIS / CHANGE:
Which metrics prove the bottleneck?
Which hypotheses still lack data?
Minimal change, blast radius, owner/approval:
Cohort/canary, traffic cap, rollback/stop criteria:
Expected outcome: goodput, loaded RTT, p95, resources:
Risks: memory pressure, queueing, fairness, security:

POST CHANGE:
Same source/dest/path/load and equivalent window?
Sustained goodput / p95/p99 / error rate:
Idle + loaded RTT, loss/retrans, queue metrics:
Do TCP cwnd/rwnd/in-flight or app bottlenecks remain?
CPU/RAM/NIC/DB/backpressure regressions?
Business SLO met without impacting other flows?
Post-rollout monitoring schedule, owner, and rollback decision:
~~~

**Example of a well-grounded conclusion:** "Between 09:00–09:15 UTC, single-stream TCP download between site A and site B achieved 42 Mbit/s despite a measured bottleneck near 1 Gbit/s and ~100 ms idle RTT. Base BDP ≈ 12.5 MB; effective receiver window in SYN-negotiated traces/host telemetry hovered around 512 KiB, matching a ~41.94 Mbit/s window ceiling. Sender had continuous data, `cwnd` exceeded the receiver cap, and retransmissions were low; evidence supports a receive-window limit on the measured flow. Next steps: inspect socket/app read limits and test a scoped adjustment while tracking RAM, app p95, and SLO; do not generalize this bottleneck to all other clients yet."

## 34. Verification Checklist

- [ ] Clearly separated contracted link rate, bottleneck capacity, available bandwidth, throughput, and application goodput.
- [ ] Used accurate bps/Bps/MB/MiB and RTT ms→s; BDP formula carries valid units.
- [ ] Calculated BDP using the bottleneck **of the actual path/direction**, not just NIC port speed.
- [ ] Compared base RTT vs. loaded RTT; avoided treating rising queueing delay as a reason to force more bytes in flight indefinitely.
- [ ] Checked app data, `cwnd`, `rwnd`, Window Scale, flight size, and loss/retrans before calling a flow window-limited.
- [ ] Avoided reading the TCP header advertised Window as congestion window, or treating `cwnd=100` as 100 bytes.
- [ ] Separated receiver flow control/Zero Window from congestion control and app-limited sockets.
- [ ] Collected loaded RTT/p95, queue/qdisc/ECN/drops when suspecting bufferbloat rather than relying on one average throughput.
- [ ] Verified packet loss with Seq/Ack/SACK and capture completeness rather than one Wireshark heuristic label.
- [ ] Distinguished TCP bytes in flight from Little's Law request concurrency.
- [ ] Separated TCP/TLS/HTTP/gRPC/QUIC, serial API RTTs, and backend processing.
- [ ] For HTTP/2/gRPC, avoided equating logical streams with multiple TCP congestion windows.
- [ ] Documented exact client/route/IP/namespace/VPN/proxy and recognized separate TCP legs across LBs.
- [ ] Kept single-flow and multi-flow/directional tests separate when safe and authorized.
- [ ] Never ran unbounded `iperf3` UDP/TCP to saturate shared production links.
- [ ] Analyzed HTTP timings under matching URL/method/source/traffic without summing cumulative milestones.
- [ ] Checked NIC interface/queue counters, CPU, TLS, disk, and DB instead of assuming all slowness is bandwidth.
- [ ] Used read-only Windows/Linux telemetry first; avoided changing host-wide autotuning/socket buffers.
- [ ] Assessed RAM risk across concurrent TCP sockets if proposing higher buffer limits.
- [ ] Ensured every change has approval, canary, stop criteria, rollback, and post-checks on unrelated traffic classes.
- [ ] Verified post-change outcomes against business SLOs, p95/p99, goodput, retrans/loaded RTT, and fairness at equal load.
- [ ] Distinguished proven evidence, hypotheses, measurement limits, and follow-up monitoring in the report.

**Core takeaway:** **Bandwidth is transport capacity, RTT is feedback latency, and bytes in flight is the data kept on the wire awaiting ACKs.** BDP links these three quantities, revealing when a single stream fails to utilize a long pipe due to `rwnd`/`cwnd` or insufficient app data. Yet pushing excessive bytes builds queues and degrades p95. Only conclude after measuring **the exact flow, path, direction, and units**, separating throughput, app concurrency, TCP flow control, and congestion; then apply narrow changes verified at the application layer rather than upgrading bandwidth or enlarging buffers by guesswork.
