# Evaluating TCP Windows, Congestion Control, and Congestion Signals

## Lesson Objectives

In the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module, this lesson teaches how to read TCP performance signals accurately to distinguish **receive window limits (`rwnd`), congestion control (`cwnd`), slow applications, path propagation delay, packet loss, and queue congestion**. The goal is not just spotting retransmission counts and declaring "network congestion", but building evidence from packet send/receive timings, ACKs/SACKs, windows, RTT, socket state, bandwidth limits, and application logs.

A TCP connection can transfer slowly with zero packet loss—for instance, when the receiver advertises a tiny window or the app writes data sparsely. Conversely, TCP can retransmit without network congestion due to wireless link errors, reordering, ACK loss, or stateful middleboxes. High **RTT** can stem from long physical paths or growing queues; separate baseline latency from latency rising under load.

After this lesson, learners can:

- Distinguish **`rwnd`** (receive window), **`cwnd`** (congestion window), **flight size**, **socket buffers**, **sender pacing**, and application-limited traffic.
- Read TCP advertised windows, **window scaling**, SYN options, zero-window, window updates, and window probes; determine which side is failing to drain data promptly.
- Understand principles of **slow start, congestion avoidance, recovery**, `ssthresh`, and algorithm families like Reno, CUBIC, and BBR without applying one algorithm's formula to every TCP stack.
- Calculate **bandwidth–delay product (BDP)**, estimate window/RTT-capped throughput, and catch unit-conversion errors.
- Correlate RTT/min RTT, ACKs/SACKs, retransmissions, RTO, ECN, queue length/drops, throughput, and CPU against real symptoms.
- Use `ss -ti`, `nstat`, `ip -s link`, `tc -s qdisc`, `ethtool -S`, `tcpdump`, Wireshark/`tshark`, and `iperf3` **within authorized scope**.
- Design controlled single-flow TCP tests across both directions, multiple load levels, and multiple vantage points without stressing production or changing TCP `sysctl`s by guesswork.
- Write reports separating **Observed / Inferred / Unknown** and propose verification steps before tuning.

> **Principle:** Low TCP throughput does not mean "Internet bandwidth is low". Before altering buffers, congestion algorithms, or QoS, identify **which side is limited by what, during which phase of the flow, and based on what evidence**.

## 1. Opening Scenario: 1 Gbit/s Link Yet a Single TCP Flow Hits Only 11 Mbit/s

An operations team sees an advertised **1 Gbit/s** link between two sites, yet a file transfer over VPN reaches only ~**11 Mbit/s**. Ping RTT is ~**100 ms** with no obvious loss. They propose upgrading circuit bandwidth or switching congestion control from CUBIC to BBR.

Suppose the receiver truly allows only ~**128 KiB** of unacknowledged data on one TCP connection during the test. The approximate receive-window limit when the sender always has data is:

```text
rwnd      = 128 KiB = 131,072 bytes
RTT       = 0.100 s
rwnd/RTT  = 1,310,720 bytes/s
          ≈ 10.49 Mbit/s
```

This figure sits very close to the ~11 Mbit/s measurement; it is a **receive-window-limit hypothesis worth checking**. Yet the same rate could result from small `cwnd`, a 10 Mbit/s rate shaper, slow sender app writes, saturated VPN CPU, or a shrinking receive window under load.

**Change nothing from arithmetic alone.** Inspect actual scaled advertised windows, sender/receiver `ss -ti`, bytes in flight, application throughput, loaded RTT, drop/queue counters, and controlled tests on the same path with different windows/flows.

### 1.1. Three Questions to Isolate Causes

1. **Does the sender want to send continuously?** Does the app supply enough data, socket send queue, and pipeline?
2. **How many bytes in flight is the sender allowed to keep?** Is it capped by `rwnd`, `cwnd`, pacing, or something else?
3. **Can the path carry the traffic?** What do link capacity, queueing, packet drops, ECN marks, MTU, and device CPU evidence show?

A quick "speedtest" answers none of those three questions, as speedtests typically open multiple flows, hit different servers, or run different logic.

## 2. Performance Reading Framework: Six Limits Never to Merge

### 2.1. TCP Data Rate Results from Multiple Layers

```text
Does application have data to send?
          |
          v
Socket send buffer / pacing
          |
          v
TCP sender: cwnd and loss/ECN feedback
          |
          v
TCP receiver: advertised rwnd
          |
          v
Route / NIC / firewall / VPN / qdisc / link capacity
          |
          v
Receiver socket buffer + application read()
```

A path can throttle at **one or more points**:

| Limit Group | Typical Manifestation | Evidence to Seek |
|---|---|---|
| **Application-limited** | Sender writes sporadically; network sits idle | App timestamps, bytes sent, socket queues |
| **Receive-window limited** | Advertised window small/zero; sender pauses awaiting updates | TCP window field + scale, receiver `ss` |
| **Congestion-window limited** | Bytes in flight near `cwnd`, sender waits on ACKs; loss/ECN/RTT feedback | Sender `TCP_INFO`/`ss -ti`, ACK/SACK |
| **Pacing/shaping/policing limited** | Rate hits a ceiling; queues/drops/marks at qdisc/LB | `tc -s qdisc`, policer/LB metrics |
| **Physical/virtual capacity limited** | Link/NIC/tunnel/CPU saturation; deep queues | Interface counters, VPN CPU, NIC throughput |
| **Protocol/application-level limited** | HTTP/2 stream flow control, slow backend, TLS/serialization | Stream-level windows, proxy/app logs |

**No single metric separates all groups.** One flow can simultaneously face `cwnd` reduction from loss and proxy rate limiting or app-limited gaps between chunks.

### 2.2. Throughput Estimate in an Ideal Model

For a sender always having data, a steady path, and a normal TCP flow, the simple window ceiling is:

```text
Approximate throughput ≤ min(cwnd_bytes, rwnd_bytes) / RTT_seconds

Actual throughput is further constrained by:
  available path capacity,
  sender pacing / qdisc / policing,
  application / CPU / memory / disk,
  packet loss / recovery and protocol overhead.
```

This is a **hypothesis-forming model**, not an exact prediction across all algorithms, pacing modes, or ramp-up phases. Both `cwnd` and `rwnd` vary dynamically, and RTT fluctuates. Never compare one point-in-time snapshot against a 10-minute average throughput and jump to conclusions.

## 3. TCP Receive Window: How Much Data May Reach the Receiver?

### 3.1. Flow Control Protects the Receiver

In TCP, the receiver advertises a **receive window** so the sender knows how much new data fits without overflowing receive buffers. Arrived bytes not yet read by the app occupy buffer space; the window shrinks if the receiver reads slowly.

```text
Sender A                             Receiver B
   |-- data 1 ----------------------->| app B reads fast
   |<------------ ACK, window=65535 --|
   |-- data 2 ----------------------->| app B reads slowly
   |<------------ ACK, window=8192 ---|
   |-- data 3 ----------------------->| app B stops reading
   |<------------ ACK, window=0 ------|
   |     sender awaits window update  |
```

If a **B → A** packet carries advertised window 0, **B is reporting its receive window is full**. Never call that "A lacks receive bandwidth". Inspect whether B drains its socket promptly, receiver buffers, and when Window Updates arrive.

### 3.2. Advertised Window Is Not "Total Free Host RAM"

The TCP receive window is a **per-connection flow-control value** managed by the TCP stack, not total free host RAM. It reflects socket receive buffers, autotuning, unconsumed app data, memory pressure, and TCP implementation policy.

A host with 32 GiB RAM can still advertise a small window on one socket. Conversely, configuring huge max socket buffers does not guarantee a receiver will always advertise large windows.

### 3.3. Wire Window Size Is a 16-Bit Field

The TCP header holds a **16-bit Window Size** field. Never cite its 65,535-byte raw maximum to claim "TCP cannot fill multi-Gbit/s pipes" when the **Window Scaling option** is negotiated.

Window advertisements and window scaling belong to **TCP receive flow control**, **not `cwnd`**. `cwnd` is sender-internal state never carried inside TCP headers.

## 4. Window Scaling: Read SYN Before Calculating True Window

### 4.1. Why Is TCP Window Scale Needed?

A TCP connection over high-RTT, high-bandwidth paths may need megabytes of unacknowledged data in flight. The native 16-bit window cannot express that without scaling.

The Window Scale option is exchanged in **SYN and SYN-ACK** per TCP extensions. Each side advertises the shift count for **windows that side itself will subsequently advertise**.

Example:

```text
Client SYN:
  Window Size Value = 64240
  Window Scale      = 7

Server SYN,ACK:
  Window Size Value = 65535
  Window Scale      = 8

Post-handshake, in server -> client packet:
  TCP Window Size Value = 1024
  Server's scale factor = 8
  Calculated receive window ≈ 1024 × 2^8 = 262144 bytes
```

Because the **server** advertises its window in server→client packets, apply the **scale factor announced by the server in SYN-ACK**, not the client's scale. **Window fields inside SYN/SYN-ACK themselves are unscaled.**

### 4.2. Another Calculation

```text
TCP header raw window = 4096
Negotiated window scale = 7
Effective advertised window = 4096 × 128
                            = 524,288 bytes = 512 KiB
```

With 80 ms RTT and continuous sender data:

```text
Window-limited rate ≈ 524,288 / 0.080
                    = 6,553,600 bytes/s
                    ≈ 52.43 Mbit/s
```

**Do not** assert the entire flow can never exceed 52.43 Mbit/s if windows fluctuate, the app is unsaturated, or measurements span different intervals. This is an **estimate under that advertised window**.

### 4.3. Wireshark Warning When SYN Is Missing

If capture starts mid-connection, Wireshark may not know the negotiated scale factor. Fields:

```text
tcp.window_size_value     # 16-bit value on wire
tcp.window_size_scalefactor
tcp.window_size           # calculated window (when known)
```

may show missing or mis-inferred scaled values. Never take "Window Size Value: 4096" in a late capture to declare a 4 KiB window when scaling is unknown.

**Better check:** capture starting before TCP SYN or read sender/receiver socket metrics concurrently, cross-checking Wireshark against effective config.

### 4.4. Window Updates and Zero-Window Probes

When the receiver advertises window 0, the sender may emit **persist/zero-window probes** to check if space reopened. "TCP ZeroWindowProbe" in Expert Information does not automatically mean loss or a bug: flow control may be working as designed. If zero window persists and requests miss deadlines, check **receiver read paths, memory pressure, and backpressure** before blaming routers.

## 5. Congestion Window: Sender Self-Limiting to Avoid Congestion

### 5.1. Congestion Control Differs from Flow Control

**Flow control (`rwnd`):** receiver announces how much more it can accept.

**Congestion control (`cwnd`):** sender decides how much unACKed data to keep in the network based on algorithms and path feedback.

```text
Sender A:
   Application data queued
           |
           v
   +------------------+
   | Flow control     |  rwnd: receiver advertised
   +------------------+
           |
           v
   +------------------+
   | Congestion       |  cwnd: sender maintained
   | control          |
   +------------------+
           |
           v
   Pacing / actual NIC queue --> Network --> Receiver B
```

In a simple model, the sender keeps **bytes in flight** within the smaller of `cwnd` and `rwnd` (subject to other TCP rules). **Bytes in flight** is sent-but-unACKed data as measured, not `cwnd` itself; packet presence in a capture also does not mean the application is saturating its pipe.

### 5.2. No Direct `cwnd` Field Exists Inside TCP Packets

A TCP packet carries the advertised window announced by **that packet's sender** for **its own receive direction**. It **never carries the sender's congestion window**. Wireshark can **estimate bytes in flight** and performance flags, yet cannot read exact `cwnd` from TCP headers.

To read Linux TCP sender `cwnd`, use `ss -ti` or kernel `TCP_INFO` where authorized. Other OSes/tools have equivalents; never treat a Wireshark estimate as confirmed `cwnd`.

### 5.3. `cwnd` Is Typically Expressed in MSS Units

On Linux, `ss -ti` may print:

```text
cubic ... rtt:80.0/12.0 ... mss:1448 ... cwnd:40 ... ssthresh:22
```

This is a simulated example. `cwnd:40` usually means **~40 segments/MSS units** per kernel reporting, not 40 bytes. With 1,448-byte MSS:

```text
cwnd_capacity ≈ 40 × 1448 = 57,920 bytes
```

Distinguish **congestion window capacity** from actual `bytes_in_flight` at read time. If the application is idle, `cwnd` may sit high while throughput is near 0.

## 6. Slow Start, `ssthresh`, Congestion Avoidance, and Recovery

### 6.1. Slow Start Is a Ramp-Up Phase, Not "Slow Network"

TCP typically begins with an **initial congestion window** per implementation/config, ramping in-flight data as ACKs succeed. In **slow start**, `cwnd` grows rapidly while data is available until reaching a threshold or hitting a transition signal.

```text
Abstract illustration (not a specific kernel default):
  RTT 1: cwnd 10 MSS
  RTT 2: cwnd 20 MSS
  RTT 3: cwnd 40 MSS
  RTT 4: loss signal / state transition
```

Never assume **initial `cwnd` is always 10 MSS** on every stack, version, or connection. Doubling per RTT is an idealized slow-start intuition, altered in practice by ACK aggregation, pacing, delayed ACKs, Limited Slow Start, or alternative algorithms.

### 6.2. `ssthresh` and Congestion Avoidance

`ssthresh` (slow-start threshold) is an internal TCP state variable used by many algorithms to separate slow start from post-loss/recovery growth. **It is not a global network bandwidth cap imposed by gear**, and not every algorithm uses `ssthresh` identically.

In congestion avoidance:

- **Reno** follows classic AIMD: controlled `cwnd` growth on clean ACKs and sharp cuts on congestion signals.
- **CUBIC** uses a time-based cubic window growth function designed to perform better across high-BDP paths.
- **BBR** models delivery rate and round-trip propagation time to control pacing/inflight, differing substantially from loss-based Reno/CUBIC.

Never assume "one packet loss cuts `cwnd` by exactly 50%" across all Linux kernels/congestion algorithms. RACK/TLP, PRR, ECN feedback, pacing, and version-specific recovery policies all matter.

### 6.3. Fast Recovery vs. Retransmission Timeout (RTO)

When a sender receives sufficient feedback about missing data (e.g., duplicate ACKs/SACK), many TCP stacks retransmit and recover **without waiting for RTO**. Without adequate feedback, the sender hits a **retransmission timeout**.

RTO causes longer pauses with backoff on consecutive timeouts. However, a packet flagged "TCP Retransmission" by Wireshark **does not prove RTO** vs. fast retransmit; check timestamps, ACKs/SACKs, and sender telemetry. Modern stacks also emit probes prior to RTO.

## 7. BDP: Linking Bandwidth, RTT, and Window

### 7.1. Formulas and Units

**Bandwidth–delay product** approximates how much data must sit "in the pipe" to fully utilize capacity at a given RTT in an ideal model.

```text
BDP_bytes = bandwidth_bits_per_second × RTT_seconds / 8

BDP_segments ≈ BDP_bytes / MSS_bytes
```

Multiply **bits/s** by **seconds**, then divide by 8 for **bytes**. Remember decimal MB differs from binary MiB. Use **round-trip time**, not one-way delay, in the RTT formula.

### 7.2. Example A: 100 Mbit/s, 80 ms RTT

```text
Capacity = 100,000,000 bit/s
RTT      = 0.080 s

BDP      = 100,000,000 × 0.080 / 8
         = 1,000,000 bytes
         ≈ 0.954 MiB

If MSS ≈ 1460 bytes:
BDP      ≈ 1,000,000 / 1460 ≈ 685 MSS
```

If effective window holds around 64 KiB, ideal bound:

```text
65,536 bytes / 0.080 s = 819,200 bytes/s
                         ≈ 6.55 Mbit/s
```

A 64 KiB window cannot sustain a single flow at 100 Mbit/s across 80 ms RTT without enlarging the window or changing other factors.

### 7.3. Example B: 1 Gbit/s, 100 ms RTT

```text
Capacity = 1,000,000,000 bit/s
RTT      = 0.100 s

BDP      = 12,500,000 bytes
         ≈ 11.92 MiB

With MSS ≈ 1460 bytes:
BDP      ≈ 8,562 MSS
```

A connection stuck at `cwnd` 50 MSS or `rwnd` 256 KiB in steady state cannot fill a 1 Gbit/s link at 100 ms RTT. Yet that **does not mean** setting socket buffers to BDP automatically yields 1 Gbit/s: CPU, path shaping, loss, pacing, storage, and receiver load all govern reality.

### 7.4. BDP Is a Diagnostic Tool, Not a Mandatory Configuration Value

- **Which capacity?** Link speed need not equal available bandwidth under competing load.
- **Which RTT?** Min RTT approximates propagation; loaded RTT includes queueing.
- **Which MSS?** IPv4/IPv6/TCP options/tunnels/PMTU change payload per segment.
- **Which window?** Actual `cwnd`/`rwnd` fluctuate; never use raw socket memory limits blindly.
- **Single or multi-flow?** Multiple flows raise aggregate throughput without fixing single-flow caps.

Applying BDP to explain speed requires **measurements from the exact same time and path**, not just circuit specs.

## 8. RTT and Queues: Separating Long Paths from Congestion

### 8.1. RTT Is More Than Propagation

Observed TCP RTT includes:

- Physical path propagation delay.
- Link transmission/serialization delays.
- Processing and scheduling at endpoints/middleboxes.
- Queueing delay at busy routers/NICs/vSwitches/tunnels.
- ACK behavior (delayed ACK), pacing, or timestamping mechanics.

Never use `ping` RTT as guaranteed TCP RTT for every connection: ICMP can take different routes/QoS classes or hit rate limits, while TCP uses port-hashed ECMP and different queues.

### 8.2. Min RTT, Smoothed RTT, and Loaded RTT

| Value | Meaning | Caveat |
|---|---|---|
| **Min RTT** in window | Approximate unqueued baseline | Routes can shift; not guaranteed pure propagation |
| **SRTT/smoothed RTT** | Sender's smoothed timer/adaptation estimate | Depends on sample/timing, not every packet's RTT |
| **RTT variation** | Sample spread per measurement method | Can reflect queues, ACK scheduling, jitter, or path changes |
| **Loaded RTT** | Latency while links/queues carry traffic | Sustained rise points toward queueing/bufferbloat |
| **RTO** | Retransmission timeout from TCP estimators and safety bounds | Not equivalent to RTT or ping latency |

Example: min RTT 20 ms, RTT under upload jumps to 180 ms while throughput stays ~90 Mbit/s. The ~**160 ms** jump suggests queueing, yet verify same route, traffic class, endpoint CPU, and qdisc/counters before declaring bufferbloat.

### 8.3. Queueing Delay and Bufferbloat

**Bufferbloat** describes oversized queues holding packets under load, causing high latency despite strong throughput. Signs:

- Idle: low RTT.
- Saturated upload/download: RTT surges and stays high.
- Interactive RPC/SSH/VoIP lags while bulk transfers stay fast.
- Queue backlog/drops or ECN marks align if telemetry exists.

**Not all high RTT is bufferbloat.** Transcontinental links carry high propagation RTT; reroutes shift baselines; busy VPN CPUs delay packets pre/post-network. Always **compare idle vs. loaded RTT on the exact same flow/path** alongside queue/backpressure telemetry at the true bottleneck.

## 9. Packet Loss, Retransmissions, SACK, and RTO: Which Signals Prove Congestion?

### 9.1. "Retransmission" Does Not Locate the Cause

A sender resends a sequence range when expected feedback fails to arrive. The original packet may have:

1. Dropped in transit from queue overflow/policing.
2. Dropped from wireless link errors.
3. Reached the receiver, while the return ACK dropped.
4. Arrived late or reordered, fooling the sender.
5. Already been ACKed, yet capture missed the ACK/history.
6. Been logged twice by capturing across multiple interfaces.

Never declare "network congested" solely from `tcp.analysis.retransmission` counts. Inspect **the affected stream, ACKs/SACKs, recovery timing, and independent counters**.

### 9.2. Example Separating Data Loss from ACK Loss

```text
Case 1 — initial data packet lost:
A --> seq=2000 len=1000 -------X----> B
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 ---------------------- B

Case 2 — data arrives, ACK lost:
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 --------------X------- B
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 ---------------------- B
```

In sender A's capture, both look like retransmissions. **Only a receiver-side or return-path capture separates them.**

### 9.3. Duplicate ACKs and SACK

A receiver emits duplicate ACKs with the same cumulative ACK number when segments arrive past a sequence gap. When SACK is negotiated, SACK blocks report non-contiguous ranges received beyond the gap.

```text
A sends seq=1000 len=1000; B ACKs=2000
A sends seq=2000 len=1000; lost in transit
A sends seq=3000 len=1000; B receives
B sends ACK=2000 + SACK 3000..4000
A sends seq=4000 len=1000; B receives
B sends ACK=2000 + SACK 3000..5000
```

This is a **clue of missing data in A→B direction**, not proof that "B→A ACKs are dropping". Inspect original segments, SACK ranges, and timing before fast recovery.

### 9.4. Why Packet Loss Does Not Always Equal Congestion

- Wireless interference drops frames even when queues are empty.
- Policers drop above a rate threshold, giving senders congestion signals without physical link saturation.
- MTU/PMTUD black holes drop large packets selectively.
- Firewall state timeouts drop idle connections.
- ECMP asymmetry sends return traffic through a stateful firewall lacking session state.
- Endpoint CPU/NIC ring overflows drop packets locally.

Combine packet evidence with **device queue/drop counters, timing, error conditions, and tests on the exact same path**.

### 9.5. RTO and Fast Recovery Have Different Impacts

When senders lack enough ACK/SACK feedback, RTO causes long stalls compounded by exponential backoff. This generates severe tail latency for RPCs. Still, do not blame "RTO on congestion" blindly; inspect data/ACK paths, timeouts/failovers, and receiver state.

## 10. ECN, AQM, and Queue Management

### 10.1. Explicit Congestion Notification (ECN)

**ECN** lets capable network devices **mark congestion signals** instead of merely dropping packets when endpoints and path negotiate it. Classic TCP ECN involves:

- ECN-capable transport codepoints in the IP ECN field.
- **CE (Congestion Experienced)** marked by network nodes on eligible packets.
- TCP feedback flags such as **ECE/CWR** in classic ECN and protocol-specific extensions.

Not every path or TCP session enables ECN; NATs, tunnels, QoS, or legacy gear can alter or clear signaling. Beyond classic TCP ECN exist newer variants/deployments; never treat one flag as describing every algorithm.

### 10.2. Separating ECN Marking from Drops

| Observation | What May Be Inferred | What Needs Verification |
|---|---|---|
| IP packet marked CE | A path node signaled experienced congestion | Path enables ECN, exact packet/point, queue telemetry |
| TCP sender gets ECN feedback | Sender may throttle rate/inflight per algorithm | Endpoint algorithm and counters |
| Queue drop counter rises | Queue/policer/QoS dropped packets | Same class/flow/window? |
| Zero packet loss | No loss observed in that metric | Queueing delay or ECN marks may still exist |
| RTT climbs under load | Likely queueing/scheduling/path variation | Compare min RTT, qdisc, endpoint CPU, routes |

ECN **does not prove** packets dropped, nor does it replace measuring latency or throughput.

### 10.3. AQM and QoS Require Layer-Accurate Metrics

Mechanisms like **CoDel, FQ-CoDel, RED, CAKE**, and other qdiscs manage delay/drops/marks differently. Never assume all Linux systems share identical default qdiscs or queue management.

Read:

```bash
# Read queues on the relevant interface only.
tc -s qdisc show dev eth0

# Read interface counters.
ip -s link show dev eth0
```

Collect counters **before and after the test window**. A large cumulative drop count from weeks ago does not prove the target flow dropped; the qdisc inspected might not even sit at the real bottleneck (e.g., ISP or hypervisor queues).

## 11. Congestion-Control Algorithms: Reno, CUBIC, and BBR

### 11.1. Reno — Conceptual Foundation of AIMD

Reno embodies **Additive Increase, Multiplicative Decrease**: growing the window conservatively on clean ACKs in congestion avoidance and cutting sharply on congestion events before recovering. It illuminates the link between loss, `cwnd`, and throughput.

**Never** use Reno rates to predict CUBIC/BBR, or apply simplified loss-rate formulas to connections with SACK, pacing, and receiver caps.

### 11.2. CUBIC — A Common Loss-Based Choice

CUBIC grows the congestion window using a time-based cubic function designed to scale better on high-BDP paths. On congestion events, the sender adjusts `cwnd` and enters recovery per implementation.

CUBIC can:

- Achieve strong throughput on high-capacity, high-RTT paths.
- Suffer under loss/reordering/queueing and competing flows.
- Still be capped by `rwnd`, apps, NIC/VPN CPU, or policers even with healthy `cwnd`.

Linux defaults to CUBIC on many systems, **yet never assume every host uses CUBIC**. Check actual kernel/socket settings.

### 11.3. BBR — Delivery Rate and Min-RTT Modeling

BBR estimates **bottleneck bandwidth** and **round-trip propagation time** to pace transmissions and bound inflight data rather than treating packet loss as the sole congestion signal. However:

- BBR is **not immune** to packet loss, fairness issues, queueing, or receive-window bottlenecks.
- **BBR v1/v2/v3** differ materially and are not present on all kernels.
- BBR throughput still depends on sender/receiver buffers, ACK pacing, implementation, CPU, and path policies.
- Never switch production algorithms based on one retransmission chart.

### 11.4. Checking the Active Algorithm

```bash
# Inspect default TCP congestion control setting on Linux.
sysctl net.ipv4.tcp_congestion_control

# List algorithms the kernel reports as available.
sysctl net.ipv4.tcp_available_congestion_control

# Inspect per-socket state/algorithm where kernel/tool supports it.
ss -tin
```

Both `sysctl` commands are **read-only**, making zero changes. Host defaults **do not guarantee** every socket uses that algorithm if apps/namespaces override it. In `ss -ti`, the algorithm name prints beside sockets when exported by the kernel.

**Never** run `sysctl -w` or swap `tcp_congestion_control` as a first experiment. Testing requires baselines, rollback, host/socket scoping, and approval.

## 12. Reading `ss -ti` and `TCP_INFO` at the Exact Endpoint

### 12.1. Why Socket Telemetry Matters

Wireshark sees packets; `ss -ti` queries the **kernel TCP stack** for internal socket state: congestion algorithm, RTT, RTO, MSS, `cwnd`, `ssthresh`, retransmits, delivery rate, and pacing rate when supported. Combining both avoids guessing `cwnd` from raw TCP headers.

```bash
# Read all TCP connections with extended internal info.
ss -tin

# Process info may require privileges; omit if unnecessary.
ss -tinp

# Filter by remote IP in supporting ss versions:
ss -tin 'dst 203.0.113.80'

# Inspect sockets in LISTEN/ESTABLISHED as needed:
ss -tn state established
```

**Run where the socket actually lives**: for Pods, query inside the **Pod's network namespace**; behind a terminating TCP proxy, inspect the upstream socket on the **proxy**, not the client socket to infer backend state.

### 12.2. Simulated Output Example

```text
ESTAB 0 0 10.10.1.15:51500 203.0.113.80:443
   cubic wscale:7,8 rto:310 rtt:80.0/10.0 mss:1448
   cwnd:80 ssthresh:60 bytes_acked:8500000
   delivery_rate 48Mbps pacing_rate 70Mbps
```

`ss` output varies by kernel/iproute2; fields may be absent or renamed. Values above are illustrative:

- `wscale:7,8`: negotiated scaling factors for both sides per tool format; check socket direction/field semantics before applying to packets.
- `rtt:80.0/10.0`: typically smoothed RTT/variation per tool format, not "80 ms forward + 10 ms return".
- `rto:310`: current RTO, **not RTT**.
- `mss:1448`: effective MSS for this socket, shaped by tunnels/PMTU.
- `cwnd:80`: congestion window in kernel units, typically MSS segments.
- `ssthresh:60`: algorithm threshold, not link bandwidth.
- `delivery_rate`: sender's estimated delivery rate from ACK feedback.
- `pacing_rate`: sender's chosen/estimated pacing rate; not equal to receiver-measured throughput.

### 12.3. A Snapshot Hides Trajectory

Running `ss -ti` **after a flow goes idle** may show a still-large `cwnd` or an idle-reduced `cwnd` depending on kernel/algorithm. One post-hoc snapshot cannot prove "at timeout `cwnd=80`".

Collect multiple snapshots over a **controlled time window**, or use authorized `TCP_INFO`/eBPF telemetry logging `rtt`/`cwnd`/`retrans`/delivery rate alongside packet captures. Avoid logging all multi-tenant sockets when only one flow is needed.

### 12.4. Caveats When Interpreting Kernel Counters

- `bytes_acked` differs from application bytes delivered when retransmissions/overhead exist.
- `retrans` or `total_retrans` follows kernel/tool semantics and does not replace raw packet evidence.
- `delivery_rate` is not an Internet speedtest.
- `pacing_rate` can exceed actual throughput when the sender is application-limited.
- `send/receive queue` growth can mean the app fails to read/write fast enough, not just network delay.
- Kernels may omit desired fields or BBR-specific metrics.

## 13. Wireshark: Reading TCP Window, Bytes in Flight, RTT, and Loss Signals

### 13.1. Pick One TCP Stream First

In Wireshark, identify the flow by 5-tuple, timestamp, and request/connection ID. Use **Follow TCP Stream** only when authorized to inspect payloads, or filter:

```text
tcp.stream == 7
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.zero_window
tcp.stream == 7 && tcp.analysis.window_full
tcp.stream == 7 && tcp.analysis.ack_rtt
```

`tcp.stream` is an ID local to the opened file; it will differ in a receiver-side PCAP. Display filters do not delete data from files, and TLS traffic stays encrypted even though TCP flags remain readable.

### 13.2. Useful Fields

```text
tcp.seq
tcp.ack
tcp.len
tcp.flags
tcp.window_size_value
tcp.window_size_scalefactor
tcp.window_size
tcp.analysis.bytes_in_flight
tcp.analysis.ack_rtt
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.analysis.window_full
tcp.analysis.out_of_order
```

These are common field names; **visibility/classification depends on version and capture completeness**. Without SYN, scaled window fields are unreliable. Without both directions, `tcp.analysis.ack_rtt` may fail to compute on ACKs.

### 13.3. Graphs That Prompt Good Questions

- **Time–Sequence Graph:** sequence progression, retransmissions/gaps, stalls.
- **RTT Graph:** RTT sample trends along the flow if data permits.
- **Throughput Graph:** bytes/s variation over time intervals.
- **Window Scaling / TCP Window Graph** (names/availability vary by version): advertised window and associated flight size.
- **I/O Graphs:** compare throughput, RTT, and retransmissions in the same window with proper filters.

**Never equate Wireshark's inferred "bytes in flight" with true `cwnd`.** Capture-based graphs skew whenever packets drop during capture, multiple interfaces duplicate packets, or ACK paths are incomplete.

### 13.4. Expert Information Provides Leads Only

| Expert Label | Possible Causes | Verification Step |
|---|---|---|
| TCP Retransmission | Loss, ACK loss, reordering, capture artifact | Seq/ACK/SACK and receiver capture |
| TCP Dup ACK | Missing data in reverse/peer direction, reordered packets | Cumulative ACK + SACK ranges |
| TCP Window Full | Inflight nears advertised `rwnd` | Scale, sender buffers, receiver reads |
| TCP ZeroWindow | Receiver has zero advertised space at that instant | Who sent `window=0`, when update arrived |
| TCP Previous segment not captured | Capture missing frames / network gap | Capture start, drop counters, two-point check |
| TCP Out-Of-Order | True reordering or wrong capture hook | Compare sender/receiver order |
| Bad checksum | NIC offload or genuine corrupted packet | Peer capture, NIC counters, offload settings |

One expert item never proves "network congested". Always tie to **TCP state, timestamps, and request outcomes**.

### 13.5. `tshark` Commands to Summarize One Stream

```bash
# Export TCP metadata only; avoid printing plaintext bodies unnecessarily.
tshark -r tcp-flow.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.window_size -e tcp.analysis.bytes_in_flight \
  -e tcp.analysis.ack_rtt

# Packets with retransmissions or receiver zero window.
tshark -r tcp-flow.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.zero_window)' \
  -T fields -e frame.number -e frame.time_epoch \
  -e tcp.seq -e tcp.ack -e tcp.len
```

Never treat an empty field in `tshark` as proof an event did not happen: Wireshark may fail to compute it if ACKs, SYNs, or dissector prefs differ. Document version/preferences when comparing runs.

## 14. Two-Sided Packet Capture: Validating Path Throughput and Loss

### 14.1. Vantage Points to Consider

```mermaid
flowchart LR
    A["Application sender<br/>ss + PCAP A"] --> F["Firewall / VPN / LB<br/>PCAP FI / FO"]
    F --> B["Receiver<br/>PCAP B + app read"]
    B -. "ACK / SACK / window update" .-> A
```

Logical diagram; actual return paths can be asymmetric, and terminating proxies create a **separate TCP leg**. Capturing the same connection at both sender and receiver is usually the strongest way to separate data loss, ACK loss, and capture artifacts.

### 14.2. Collecting TCP Metadata in a Controlled Window

```bash
# Documentation IP examples; replace with authorized endpoints.
# Sender-side capture on exact egress interface:
sudo tcpdump -ni eth0 -s 160 \
  -w /secure/incident/tcp-sender.pcap \
  'host 203.0.113.80 and tcp port 443'

# Receiver-side capture on actual interface reaching the application:
sudo tcpdump -ni eth1 -s 160 \
  -w /secure/incident/tcp-receiver.pcap \
  'host 10.10.1.15 and tcp port 443'
```

Path `/secure/incident` is illustrative. Capture with approval, time limits, access control, and metadata protection. With NAT/forward proxies, receiver filters **cannot keep the private client IP** if SNAT rewrites it or if the connection terminates at a proxy upstream.

**Synchronize clocks** and log capture drops. With NIC offload, host PCAPs see huge segments (TSO/GRO) differing from wire packets; match TCP sequence ranges rather than raw frame counts.

### 14.3. Missing Packets at B Do Not Immediately Prove Network Loss

Check:

- Did B capture on the **right interface, network namespace, and IP family**?
- Does the flow traverse VPN inner/outer, VxLAN, veth, or proxy?
- Did SNAT/DNAT, load balancers, or ECMP rewrite tuples?
- Did BPF filters exclude segments, ACKs, or ICMP?
- Did capture start before the flow, with zero capture drops?
- Do router/firewall logs show denies/drops for matching tuples/timestamps?
- Did the packet stop before B or take a different path?

Upgrade "not seen" to "lost between two points" only after verifying capture validity and path hops.

### 14.4. Reading the ACK Timeline

If A sends a sequence range and B receives it while A retransmits, check **whether B's ACK reached A**. If both A and B saw the initial data yet A missed the ACK, investigate the **return path or ACK handling**. Never enlarge receive buffers to fix an ACK dropped by a firewall.

## 15. `nstat`, `qdisc`, NIC, and CPU: Finding Evidence Outside PCAPs

### 15.1. Linux TCP Counters

```bash
# Read kernel-exported network protocol counters.
nstat -az

# Select TCP counters; exact names vary by kernel/iproute2.
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpExtTCPSynRetrans'

# Read interface statistics.
ip -s link show dev eth0

# Read qdisc on relevant interface.
tc -s qdisc show dev eth0

# Read driver/NIC counters if ethtool is supported.
ethtool -S eth0
```

These are **read-only** examples. Never run `tc qdisc replace` or modify sysctl socket buffers or congestion algorithms without approval and baselines.

### 15.2. Which Counter Answers Which Question?

| Source | Example Signals | Limitations |
|---|---|---|
| `nstat` TCP counters | Cumulative host/netns retransmissions/timeouts | Aggregates many flows; resets/formats vary |
| `ip -s link` | RX/TX packets, errors, drops | Interface-wide aggregate; isolates no single flow |
| `ethtool -S` | NIC ring/driver queue drops, errors, interrupts | Driver-specific names; semantics vary across NICs |
| `tc -s qdisc` | Queue backlog, drops, ECN marks per qdisc | Only queried qdisc; bottleneck may sit elsewhere |
| Host CPU/load | Softirq, vCPU steal, VPN crypto CPU saturation | Does not prove TCP network congestion by itself |
| Proxy/HTTP metrics | Requests, retries, upstream status, per-attempt latency | Separate connections; HTTP layer ≠ raw TCP |

### 15.3. Counters Need Before/After Timestamps

Seeing `dropped: 103838` accumulated over weeks proves nothing about today's incident. Capture numbers **before and after testing**, take deltas over the exact window, and check background load. If thousands of flows share that interface, a delta remains **correlative evidence**, not proof your target flow's packets dropped.

### 15.4. Endpoint CPU and Queues

Receiver CPU/GC pauses can stop the app from reading sockets, shrinking `rwnd` to zero window. Slow sender encryption CPU or disk reads starve output, keeping throughput low **despite large `cwnd` and `rwnd`**. Virtual NICs/hosts can face CPU steal, interrupt coalescing, or queue lock contention.

If throughput rises when bypassing encryption in a lab (never production) or swapping source hosts, CPU/tunnel processing is implicated. Still hold flow/path/load equal and avoid jumping to conclusions across differently sized hosts.

## 16. Measuring Throughput with `iperf3`: Authorized Endpoints Only

### 16.1. `iperf3` Generates Active Load

`iperf3` transmits bulk traffic to measure network throughput. It **can generate heavy load**, disrupting peer flows—especially on production WAN/VPN links. Run strictly in **labs, maintenance windows, or owner-approved test hosts**, with bounded duration/rate and active supervision.

Example with a **dedicated authorized `iperf3` server**:

```bash
# Single TCP stream, 10 seconds; server must already run iperf3 on IP/port.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1

# Reverse server -> client data test, control initiated by client.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -R

# IPv6 when both ends have connectivity and iperf3 support.
iperf3 -6 -c 2001:db8:20::20 -p 5201 -t 10 -P 1
```

Never run documentation IPs outside authorized labs. Never open port 5201 on production firewalls/hosts just to "check speed" without owner authorization.

### 16.2. Why Start with `-P 1`?

One TCP stream exposes per-flow limits (`cwnd`, `rwnd`, RTT, pacing). Adding parallel streams can boost aggregate throughput via independent windows, yet hides why a single app connection is slow.

```text
Single flow:     ~20 Mbit/s
8 flows total:   ~130 Mbit/s
Link capacity:   200 Mbit/s
```

This result **does not prove** "just open more connections to fix it". Single flows could suffer loss-based congestion, window caps, or per-flow policers while extra flows grab unfair share. Inspect `ss`/PCAP/BDP, qdisc/counters, and whether the real app legitimately supports multi-flow.

### 16.3. Measure Both Directions Independently

Upload (client→server) and download (`-R`, server→client) differ due to:

- Return paths and asymmetric routing.
- Directional firewall/QoS/policer rules.
- Differing endpoint receive windows/CPUs.
- NAT/VPN encryption overhead or uplink asymmetry.
- Asymmetric access circuit bandwidth.

**Never infer "downstream 10 Mbit/s" from an upstream 100 Mbit/s test alone.** Measure the exact direction, vantage point, and traffic class.

### 16.4. Comparing `iperf3` to HTTP Application Transfers

`iperf3` sends an optimized bulk stream; HTTPS apps handle small requests/responses, TLS overhead, HTTP/2 stream flow control, rate limits, backend disks/DBs, or retries. Clean `iperf3` **never proves** HTTP health. Slow HTTP alongside fast `iperf3` points toward app/backpressure rather than raw path bandwidth.

## 17. Application and Proxy Flow Control Can Mask TCP

### 17.1. HTTP/2 Has Independent Stream Flow Control

HTTP/2 enforces **per-stream and connection-level flow control** on DATA frames. A gRPC stream can stall even with a wide-open TCP receive window if the HTTP/2 peer withholds credits or the app stops consuming messages.

```text
TCP rwnd = plenty of space
TCP cwnd = ample
HTTP/2 stream window = 0 or throttled
App/gRPC message delivery = stalled
```

Looking only at TCP `cwnd`/`rwnd` and declaring network congestion misses **per-stream flow control**. Inspect HTTP/2 `WINDOW_UPDATE`, stream IDs, gRPC deadlines, logs, and app consumption.

### 17.2. Proxies Split Connections into Two TCP Legs

```text
Client -- TCP A --> Reverse proxy -- TCP B --> Backend
           |                           |
           | frontend cwnd/rwnd        | upstream cwnd/rwnd
           | RTT_A                     | RTT_B
```

TCP A and TCP B have **independent `cwnd`/`rwnd`, RTT, and congestion algorithms**. HTTP 502/504 from a proxy can come from upstream TCP B timeouts or backend apps rather than TCP A congestion. Run `ss -ti` and captures on **the exact leg**; never use browser client `cwnd` as evidence of backend receive windows.

### 17.3. Idle Keepalives and Stale Sockets

A connection reused after sitting idle can hit expired NAT/firewall state. Retransmissions on the first post-idle request do not imply bandwidth/path congestion. Check:

- TCP socket reuse and idle age.
- Whether FIN/RST already occurred before reuse.
- Stateful middlebox idle timeouts.
- Whether a fresh connection succeeds.
- Proxy logs for `upstream prematurely closed`/resets/timeouts.

Never raise socket buffers, enable BBR, or inflate `cwnd` to fix a **NAT state timeout** when evidence points to stale connections.

## 18. MTU, MSS, and Tunnels: Size-Based Loss Is Not Necessarily Congestion

### 18.1. How Lower MTU Affects Performance

Across VPNs/overlays, tunnel headers shrink payload capacity below physical Ethernet MTU. TCP MSS is negotiated in SYN and may be clamped by middleboxes. Smaller MSS raises packet rates/CPU overhead for identical throughput. If PMTU discovery fails, large packets drop without any full queues.

```text
Client --- TCP data ---> VPN tunnel --- low MTU hop ---> Server
                |
                +-- If PTB/fragmentation feedback cannot return to sender:
                    large packets retransmit/time out
```

IPv6 routers never fragment forwarded packets; ICMPv6 Packet Too Big is vital for PMTUD. In IPv4, DF/ICMP Fragmentation Needed drives path MTU discovery. Never "block all ICMPv6" as a security fix.

### 18.2. Distinguishing from Congestion

| Symptom | Hypothesis | Evidence Needed |
|---|---|---|
| Only large packets fail, small packets pass | MTU/PMTUD/encapsulation | Sizes, TCP seq/ACK, PTB, tunnel path |
| Throughput drops under load, RTT climbs clearly | Possible queueing/bufferbloat | Loaded RTT, qdisc backlog, drops/ECN |
| RST after idle, fresh TCP works | Conntrack/NAT idle expiry or stale FIN race | FIN/RST, session logs, old/new flow |
| Prolonged Zero Window | Receiver/app buffer | Advertised window, reader metrics |
| High loss paired with interface CRC/errors | Link/NIC fault | Peer PCAP, NIC/switch counters |
| Flat near 10 Mbit/s across all RTTs | Possible shaping/policer/per-flow cap | QoS config/rate metrics, authorized testing |

All entries are **starting clues**; route changes, app pacing, and CPU can mimic them.

## 19. Diagnostic Framework: Deciding from Observed Behavior

```text
Low TCP throughput / high tail latency
               |
               v
Is live traffic actually a continuous data-sending TCP flow?
               |
    No --------+----> Application-limited, socket reuse,
               |      HTTP/2 flow control, proxy upstream
               |
              Yes
               v
Is receiver advertised window continuously small/zero?
               |
    Yes -------+----> Flow-control / receiver read path / buffers
               |
              No
               v
Are sender bytes in flight limited by cwnd/pacing?
               |
    Yes -------+----> Congestion control, ACK feedback,
               |      loss/ECN/RTT, route/queue/counters
               |
       Unclear / No
               v
QoS/policer, NIC link, VPN CPU, disk, app rate limit,
TCP/IP path, or capture artifact?
               |
               v
Measure sender + receiver + midpoint if needed
               |
               v
Falsify hypotheses with controlled tests and logs
               |
               v
Propose scoped changes only with approval/rollback
```

**Do not treat the decision tree as automated proof.** If receive window is small while the sender also hits packet loss, **two limits coexist**. Document timestamps and flows for each signal to see which mechanism accounts for the symptom.

## 20. Controlled 12-Step Diagnostic Workflow

### Step 1 — Document Symptoms and SLOs

Example: "Single TCP upload site A→B gets 12 Mbit/s vs. 100 Mbit/s target; idle RTT 80 ms, loaded RTT rises to 140 ms; 5 runs in same hour." Log protocol, client/receiver, window, IP:port, app versions, and user impact—never just "slow network".

### Step 2 — Identify the Actual Flow

Direct or via proxy, NAT, VPN, LB? TCP vs. QUIC? IPv4 vs. IPv6? Single connection or multiple? HTTP/2 multiplexed? Identify socket owner and namespace. Never merge frontend and upstream TCP legs.

### Step 3 — Establish Idle Baseline

Log route, interface, min or idle sample RTT, NIC link rate, QoS class, and CPU. If ECMP changes paths, record actual remote tuples; ping may diverge from TCP flows.

### Step 4 — Build a Time Series of Throughput and RTT

Log timestamps, bytes/s, RTT, RTT variation, retrans, ACKs/SACKs, advertised `rwnd`, sender `cwnd`/pacing, and app send/receive rates inside the exact same window.

### Step 5 — Check Receive Window and Window Scaling

Were SYN and WS options captured? Is calculated window ample for BDP? Are there prolonged zero-windows/window updates? Does the receiver drain/process data fast enough?

### Step 6 — Check Congestion Algorithm and Sender State

Query `ss -ti` or `TCP_INFO` on sender: `cwnd`, `ssthresh`, `rtt`/`rto`, `retrans`, delivery/pacing rate. Never infer `cwnd` from receiver window headers.

### Step 7 — Align ACKs/SACKs/Retransmissions by Direction

Where does data go, where do ACKs return? Did a retransmitted segment reach the receiver the first time? Are there out-of-order packets or capture-loss artifacts? Capture both ends of the same flow when needed.

### Step 8 — Read Queue/NIC/Host Counters

Check `tc -s qdisc`, `ip -s link`, `ethtool -S`, `nstat`, VPN/CPU counters, and QoS/policer metrics for the matching interval. Never blame one request using an un-differenced cumulative counter.

### Step 9 — Compare Idle vs. Under-Load Latency

How much does RTT rise under load? Does app tail latency spike simultaneously? Which bottleneck shows router queueing/drops/ECN marks? Never label every high RTT as bufferbloat.

### Step 10 — Run Low-Variable Controls

In labs/approved windows: single TCP flow, reverse direction, comparable flow with matched app/config, or receiver-side vantage. Never crank `-P` or `iperf` rates arbitrarily on production.

### Step 11 — Formulate a Falsifiable Hypothesis

Example: "Receive window limits throughput to 12 Mbit/s at 100 ms RTT." Prediction: effective window stays near 150 KiB during steady state, sender has queued data, and `cwnd` does not constrain. If measured `rwnd` far exceeds BDP while sender app writes trickle slowly, that hypothesis is **falsified**.

### Step 12 — Apply Only Approved Changes and Verify Afterward

Buffer tuning, queue management, congestion algorithms, and proxy retries affect peer hosts/flows. Confirm scope, owner, rollback, security, and fairness; re-measure throughput, RTT, retrans, queues, app latency, and business SLOs post-change.

## 21. Seven Practical Analysis Scenarios

### Scenario A — Receive Window Caps a Single WAN Flow

**Symptom:** TCP upload on a 100 Mbit/s, 80 ms RTT path achieves only ~6 Mbit/s with almost zero retransmissions. Receiver `ss` shows slow app reads and advertised window hovering near ~64 KiB.

**Quick math:**

```text
64 KiB window / 0.080 s ≈ 6.55 Mbit/s
BDP for 100 Mbit/s, 80 ms ≈ 1,000,000 bytes
```

**Interpretation:** Numbers align with a receive-window limit while the receiver reads slowly. Still verify continuous sender data, ample `cwnd`, correctly parsed window scaling, and absence of a 6 Mbit/s policer.

**Test:** track receive window over time alongside app read throughput, sender `TCP_INFO`, TCP ACK pacing, and receiver CPU/GC. Tuning app consumption speed in a lab verifies causality; avoid jumping straight to editing host-wide `tcp_rmem` in production.

### Scenario B — Congestion Window Drops on Loss/ECN Under Load

**Symptom:** Single TCP download hits 85 Mbit/s then drops to 30 Mbit/s when backups run; RTT climbs from 25 to 130 ms, `ss -ti` shows `cwnd`/retrans shifts, and `qdisc` drop counters climb simultaneously.

**Hypothesis:** Link/qdisc experiences queueing and congestion drops, prompting sender backoff per congestion control.

**Needs proving:** traffic sharing and which interface is the true bottleneck, whether TCP shares the QoS class, drops on that exact qdisc, and whether receive window stays ample. ECN marks (if supported) add context; never infer packet loss from high RTT alone.

**Remediation path:** after pinpointing the bottleneck, evaluate capacity/QoS/AQM/pacing or traffic scheduling with owner and policy; do not blindly switch BBR/CUBIC to ignore congestion.

### Scenario C — Zero Window Because Client Stops Reading Stream

**Symptom:** Server pushes a large gRPC stream; Expert Information flags TCP ZeroWindow from **client sending ACK `window=0`**. Server stalls and HTTP/2 stream deadlines expire.

**Evidence:** client CPU/GC pauses and slow message consumption; `ss` shows growing receive queues; TCP Window Updates appear as soon as the client resumes reading.

**Conclusion:** Bottleneck sits in receiver flow control/application, not lost WAN bandwidth. Check HTTP/2 stream windows alongside, since TCP and HTTP/2 run independent flow controls.

**Remediation path:** optimize consumer/backpressure/buffers in controlled testing; never open firewall rules to fix zero window.

### Scenario D — High RTT from Queueing Despite Good Throughput

**Symptom:** Uploads saturate a 50 Mbit/s link; idle RTT is 18 ms yet loaded RTT hits 230 ms. Interactive RPC p99 spikes while bulk file transfers do not time out.

**Hypothesis:** deep bottleneck queues, likely bufferbloat.

**Test:** measure idle/loaded RTT and RPC latency, qdisc queue backlog/AQM, drops/ECN, CPU/VPN load, routes, and traffic classes. If one-way delay rose solely due to rerouting or proxy schedulers, revise the conclusion.

**Remediation path:** evaluate QoS/AQM or controlled rate management while tracking fairness and co-tenant loads.

### Scenario E — Retransmissions from Return ACK Path, Not Forward Data Path

**Symptom:** Sender PCAP shows retransmissions. Receiver PCAP shows original segments arrived and ACKs were emitted, yet sender never sees those ACKs. Path crosses two stateful firewalls with asymmetric return routing through another device.

**Analysis:** forward data did not necessarily drop. ACKs may drop at firewall B or due to asymmetric return routing/conntrack. Check FW session logs, NAT mappings, ACK captures before/after FW, and timestamps. Never enlarge receive windows or swap congestion algorithms before proving return-path behavior.

**Right-sized conclusion:** "Receiver received the initial segments; sender missed corresponding ACKs; suspect ACK loss on return path"—attribute to the firewall only with matching flow policy/session drop logs.

### Scenario F — 1 Gbit/s Link Yet VPN CPU Bottlenecks

**Symptom:** Underlay link is 1 Gbit/s with 10 ms RTT, ample `rwnd` and `cwnd`, zero loss; `iperf3` over WireGuard between two VMs gets only ~180 Mbit/s. VPN VM pins one vCPU while unencrypted lab traffic runs far faster.

**Hypothesis:** encryption/virtual CPU processing is the bottleneck, not TCP congestion windows.

**Checks:** CPU/softirq/steal metrics, WireGuard endpoint throughput, packet rates, `app_limited` sockets, qdisc/driver drops, and exact paths. Hold host/policy equal in authorized tests. Never disable production VPN encryption for speed.

**Remediation path:** plan VPN CPU/core/NIC/VM capacity upgrades after gathering measurements; never assume "large `cwnd`" guarantees 1 Gbit/s over encrypted tunnels.

### Scenario G — HTTP/2 Stream Window Differs from TCP Window

**Symptom:** HTTPS TCP connection to a gateway shows low RTT, large `rwnd`, and ample sender `cwnd`; one gRPC stream stalls while sibling streams run normally. Wireshark shows negligible TCP retransmissions.

**Explanation:** HTTP/2 per-stream flow control, proxy per-stream throttling, or backend app backpressure can throttle a logical request **while TCP stays completely healthy**.

**Test:** inspect HTTP/2 `WINDOW_UPDATE`, stream IDs, RPC deadlines, gateway upstream logs, receiver app consumption rates, and TCP metrics on both legs. If the upstream proxy opens a separate connection, check `cwnd`/`rwnd` upstream instead of using frontend TCP to diagnose backend congestion.

**Conclusion:** zero basis to tune Linux TCP `rmem`/`wmem` when the actual cap is HTTP/2 stream flow control or app throttling.

## 22. Quick Identification Table: Same Symptom, Different Evidence

| Dominant Observation | Priority Suspect | Cross-Check Needed | Avoid Jumping To |
|---|---|---|---|
| Small advertised window, known scale, low loss | Receiver/window limit | Receiver read rate, sender `cwnd`/inflight | Contracted bandwidth too low |
| Prolonged `Window=0` with Window Updates | Receiver backpressure | Client/app CPU, receive queues | Router drops |
| Sender `cwnd` drops with retrans/ECN | Congestion feedback or non-congestion loss | RTT, queues/drops/marks, peer capture | Target host definitely broken |
| RTT climbs sharply only under load | Possible queueing/bufferbloat | Baseline/min RTT, qdisc, app p99 | All high RTT is congestion |
| TCP retrans yet receiver got data | Return ACK loss/reordering | Receiver ACK, sender ACK capture, stateful FW | Forward data dropped |
| Bad checksum on outbound host capture only | Checksum offload | Peer capture/NIC settings | Bad cabling |
| Fresh TCP OK, idle reused flow times out | Conntrack/NAT expiry, FIN race | Session logs, FIN/RST, timers | Congestion |
| Large TLS responses stall, small requests pass | PMTUD/MTU, loss, inspection | Packet sizes/PTB, two-sided capture | Broken certificate |
| `iperf3` fast, HTTP slow | App/backend/proxy/HTTP2 flow control | Request traces, upstream metrics | Weak network bandwidth |
| 1 flow slow, 8 flows fast | Possible per-flow window/`cwnd`/policer | `ss`, route, QoS config, RTT | Just raise parallelism |
| Healthy TCP yet gRPC deadlines expire | App/stream/backpressure | gRPC trailers, service logs | Broken TCP |

## 23. Field Report Template

All numbers below are purely illustrative:

```text
INCIDENT           : PERF-DEMO-009
Service            : file-transfer gateway / TCP 443
Time               : 2026-12-08 09:00–09:15 ICT (+07:00)
Source             : 10.10.1.15:51500, process upload-worker
Destination        : 203.0.113.80:443, IPv4
Network namespace  : Verified source host namespace
Network path       : Site A -> FW-A -> VPN -> Site B -> receiver
Nominal bandwidth  : 100 Mbit/s (not equal to available bandwidth)
Single-flow result : 6.2 Mbit/s average in controlled test
Idle RTT           : 80 ms
Under-load RTT     : 85–95 ms, no major climb
TCP SYN captured   : Yes, window scaling negotiated
Advertised rwnd    : ~64 KiB across most steady-state intervals
Sender cwnd        : ~500 MSS per TCP_INFO in same window
Sender inflight    : Near receiver-limited window during transfer
Retransmissions    : Minimal on this flow, verified with endpoint
Receiver status    : Slow application read loop, elevated recv queue
BDP estimate       : 100 Mbit/s × 0.080 s / 8 = 1,000,000 bytes
rwnd/RTT estimate  : 65,536 / 0.080 × 8 ≈ 6.55 Mbit/s
Observed           : Throughput near window/RTT ceiling, rwnd stays small
Inferred           : Receive-window/app-read caps single flow
Unknown            : Specific receiver buffer tuning policy; impact on peer flows
Next test          : Measure receiver read throughput and TCP rwnd concurrently
Untouched          : No sysctl/BBR/qdisc/firewall changes without approval
After-fix verify   : Single-flow goodput, rwnd/cwnd, RTT, errors, CPU, app SLO
PCAP handling      : Short metadata capture, IP/timing protected per policy
```

### 23.1. Three Levels of Statements

- **Observed:** "Over a 30-second test, the receiver advertised ~64 KiB effective window in most intervals while the sender had queued data."
- **Supported inference:** "The window/RTT cap can explain ~6 Mbit/s at 80 ms RTT."
- **Not yet warranted:** "Definitely caused by too-low Linux default `tcp_rmem`" before inspecting socket buffers, app reads, and actual policy.

### 23.2. Questions Peer Teams Typically Ask

| Team | Questions to Answer |
|---|---|
| Application | Do sender/receiver show backpressure, buffering, or disk/DB bottlenecks? |
| OS / Platform | What are `cwnd`/`rwnd`, window scaling, congestion algorithm, pacing, and `TCP_INFO`? |
| Network | Which bottleneck link/queue/QoS/routing exists, and do loss/ECN/RTT rise? |
| Proxy / LB | Is frontend or upstream TCP limited, and are rate limits or retries firing? |
| Security | Are stateful firewall/NAT timeouts, policers, path asymmetry, or test scope involved? |
| Operations | Which KPIs must improve, what is rollback, and will peer traffic suffer? |

## 24. Common Mistakes

- **"There is only one kind of TCP window."** Always separate `rwnd` and `cwnd`; advertised window is not `cwnd`.
- **"Window Size Value 4096 means 4096 bytes allowed."** If Window Scaling negotiated, apply the right shift for that direction and phase.
- **"Window scaling applies to the SYN window field too."** SYN/SYN-ACK follow special rules; do not multiply blindly.
- **"Missing SYN still lets you deduce exact window scale."** Mid-stream captures lack crucial options.
- **"Small receive window means network congestion."** The receiving app may simply read too slowly.
- **"ZeroWindow means the sender stopped reading data."** Whoever advertises `window=0` is reporting full receive space.
- **"TCP Window Full proves receiver RAM is exhausted."** It only signals capture-estimated flight size nearing advertised `rwnd`.
- **"`cwnd` comes directly from TCP headers."** No on-wire `cwnd` field exists; use sender telemetry.
- **"`cwnd=40` means 40 bytes."** On Linux it usually counts MSS segments; check tool units.
- **"Large `cwnd` guarantees high throughput."** Apps, `rwnd`, pacing, CPU, routes, and QoS can still throttle.
- **"Calculating BDP from 100 Mb/s × 80 without converting ms to seconds."** Unit errors skew results 1,000×.
- **"1 Gbit/s link means one TCP flow must hit 1 Gbit/s."** RTT/window/CPU/loss/app all matter.
- **"Adding parallel flows fixes single-flow issues."** It can mask bottlenecks and hurt fairness.
- **"Every retransmission means router congestion."** ACK loss, wireless errors, reordering, and capture artifacts also trigger retrans.
- **"Duplicate ACKs mean the ACK direction is dropping packets."** They usually signal non-contiguous data gaps in the opposite data direction.
- **"Previous segment not captured means wire packet loss."** Captures drop frames, filter narrowly, or start late.
- **"High RTT equals bufferbloat."** Could be propagation/path/CPU; check baseline vs. loaded behavior.
- **"Low packet loss means zero congestion."** ECN, AQM, and queueing delay signal congestion before drops.
- **"ECN CE means the packet was dropped."** CE marks congestion on a forwarded packet, not a drop.
- **"BBR always beats CUBIC and ignores loss."** Depends on version, path, and fairness; both face physical and stack limits.
- **"Switching congestion algorithms is the first troubleshooting step."** That mutates behavior across flows/sockets system-wide.
- **"`ss -ti` after a request finishes shows its state at timeout."** Post-hoc snapshots rarely represent peak/fault state.
- **"`delivery_rate` proves ISP bandwidth."** It is a sender-side estimate from ACK delivery, still affected by app pacing.
- **"Rising aggregate qdisc drops prove this request dropped."** Need deltas for that exact queue, flow, and time window.
- **"Bad outbound checksum means wire corruption."** Checksum offload causes false warnings on sender-side captures.
- **"`ip route get` guarantees packets take that interface."** Process/VRF/policy/NAT/proxies can alter paths.
- **"Fast `iperf3` proves HTTP works fine."** HTTP/backends/stream flow control live at higher layers.
- **"HTTP/2 stream window is the same as TCP `rwnd`."** They are independent mechanisms.
- **"Proxy frontend `cwnd` equals upstream `cwnd`."** Proxies maintain two distinct TCP connections.
- **"Idle reused TCP failure equals congestion."** Can be NAT expiry or FIN races.
- **"Fix PMTUD by enlarging TCP receive windows."** Window size cannot cure oversized packets dropping on MTU.
- **"Run full PCAPs across all production to hunt loss."** Risks resource exhaustion and privacy; minimize flow/snaplen/duration.
- **"One test justifies changing QoS across the whole network."** Require baselines, multiple sources/directions, impact analysis, approval, and rollback.

## 25. Self-Assessment Exercises

### Exercise 1 — Separating `rwnd` and `cwnd`

A TCP packet from server to client advertises raw Window Size=2048 with server scale factor 7 negotiated. Can you say server `cwnd` equals 262,144 bytes?

**Answer:** No. The **server's** effective advertised receive window in that packet is ~2048 × 128 = 262,144 bytes, whereas **server `cwnd`** is separate congestion-control state absent from TCP headers.

### Exercise 2 — Which Direction's Window Scaling Applies?

Client SYN announces scale=6; server SYN-ACK announces scale=8. Post-handshake packet from server→client has raw window=1024. Which factor applies?

**Answer:** Use **server scale=8** for windows advertised by the server, yielding effective window ~1024×256 = 262,144 bytes. Never use client scale or multiply SYN window fields blindly.

### Exercise 3 — Window/RTT Throughput Bound

Effective receive window holds steady around 128 KiB at 100 ms RTT. Sender always has data and network adds no other cap. Roughly what is the `rwnd`-bounded rate?

**Answer:**

```text
128 KiB = 131,072 bytes
131,072 / 0.100 = 1,310,720 bytes/s
1,310,720 × 8 ≈ 10.49 Mbit/s
```

This is an ideal window/RTT ceiling, not a guaranteed live measurement.

### Exercise 4 — WAN BDP

A 100 Mbit/s link with 80 ms RTT needs roughly how much in-flight data?

**Answer:** `100,000,000 × 0.080 / 8 = 1,000,000 bytes` ≈ 0.954 MiB, or ~685 MSS if MSS ≈ 1460. Both `rwnd`/`cwnd` and other limits must allow it to fill bandwidth.

### Exercise 5 — `cwnd=50` at MSS 1460

`ss -ti` reports `cwnd:50`, `mss:1460`. Roughly how many bytes is the `cwnd` cap?

**Answer:** `50 × 1460 = 73,000 bytes`. This is approximate congestion-window capacity as reported by Linux, not live bytes in flight or instantaneous throughput.

### Exercise 6 — Whose Zero Window Is It?

**Client→server** packets show sustained advertised `window=0`. Which side refuses more data?

**Answer:** **The client**; windows advertised by the client reflect the client's receive buffer. Check client read loops/GC/receive queues/window updates and app flow control before blaming network congestion.

### Exercise 7 — Do Retransmissions Prove Data Loss?

Sender retransmits `seq 2000..2999`. Receiver capture shows original arrived and ACK was sent, yet sender missed the ACK. Did original data drop in transit?

**Answer:** No; receiver received the original. Inspect return ACK path, firewall/NAT state, capture drops, or sender timing. Retransmissions cannot automatically separate data loss from ACK loss.

### Exercise 8 — SACK and Duplicate ACKs

Receiver repeatedly emits `ACK=2000`, SACK ranges `3000..5000`. Which byte range and direction should you inspect?

**Answer:** Bytes `2000..2999` in the **sender-data→receiver direction**; receiver awaits byte 2000 despite holding subsequent ranges. Check original transmissions, retransmissions, and reordering rather than assuming ACKs dropped.

### Exercise 9 — Rising RTT Without Loss

Idle RTT 20 ms, saturated upload RTT 200 ms; no obvious packet drops. Can you declare zero congestion because retransmissions are absent?

**Answer:** No. Queueing/bufferbloat and ECN/AQM inflate latency without forcing heavy loss. Measure loaded RTT, qdisc backlog/drops/marks, path, and endpoint CPU; still insufficient to blame one router blindly.

### Exercise 10 — ECN Marking

An IPv4 TCP data packet carries CE; sender gets congestion feedback. Was that packet necessarily dropped?

**Answer:** No. CE marks congestion on a forwarded packet, not a drop. Check ECN negotiation, feedback, queue metrics, and sender control behavior.

### Exercise 11 — CUBIC vs. BBR

Two Linux hosts share the same link—one runs CUBIC, one runs BBR. Should you switch production to BBR after a single 10-second test runs faster?

**Answer:** No. Verify kernel/BBR version, other bottlenecks, fairness, RTT/queues/loss, multiple intervals/flows, and cross-system effects; change only inside approved tests with rollback.

### Exercise 12 — Single Flow Slow, Eight Flows Fast

`iperf3 -P 1` gets 20 Mbit/s while `-P 8` gets 140 Mbit/s in the lab. Will raising `-P` fix the HTTP backend immediately?

**Answer:** No. Separate flows gain independent `cwnd`/`rwnd` and can bypass per-flow caps, yet app HTTP, rate limits, fairness, and paths differ. Inspect windows, RTT, sender state, QoS, and HTTP architecture first.

### Exercise 13 — Good TCP Yet Slow gRPC

TCP `cwnd`/`rwnd` are ample with minimal retransmissions, yet an HTTP/2 gRPC stream pauses waiting for `WINDOW_UPDATE`. Which layer comes first?

**Answer:** **HTTP/2 per-stream/connection flow control and app consumption path**, not raising Linux `tcp_rmem`. Inspect stream IDs, `WINDOW_UPDATE`, gRPC deadlines, and proxy/backend logs.

### Exercise 14 — "Bad" Outbound Checksum

Host capture flags many bad TCP checksums while peer receives and ACKs normally. Is wire corruption proven?

**Answer:** No. Sender checksum offload leaves incomplete checksums at host capture hooks. Verify peer captures and NIC settings rather than disabling production offloads by guesswork.

### Exercise 15 — Large TLS Payloads Fail Over VPN

SYN/SYN-ACK succeed and small requests work, yet large TLS responses retransmit; unclear if ICMPv6 Packet Too Big returns to sender. Is `cwnd` definitely too small?

**Answer:** No. MTU/PMTUD black holes or tunnel overhead cause size-dependent loss. Capture data/ACKs/ICMPv6 on both sides, inspect MSS/PMTU and routes before evaluating congestion windows.

### Exercise 16 — `ss` Snapshot After the Incident

App timed out at 09:10:00; you run `ss -ti` at 09:11:00 and see `cwnd=100`. Can you conclude `cwnd=100` at timeout?

**Answer:** No. `cwnd`/RTT/retrans change continuously and connections may idle or reconnect. Capture telemetry during the exact fault window or trace the next occurrence.

---

**Key takeaways:** To **evaluate TCP windows, congestion control, and congestion signals**, trace **app data generation → receiver-advertised receive window (properly scaled) → sender congestion window/pacing → bytes in flight and ACKs/SACKs → idle vs. loaded RTT → queues/drops/ECN and CPU/NIC/VPN → HTTP/gRPC outcomes**. BDP checks whether speeds make sense yet never identifies the bottleneck alone. Retransmissions, zero-window, rising RTT, and qdisc drops must always be tied to **the exact flow, direction, and time**. Only after evidence proves the limiting layer should you propose targeted tuning instead of guessing configurations.
