# Slow Start and the ssthresh Threshold

TCP must ramp up the amount of data in flight quickly enough to utilize available bandwidth, while avoiding sending too much before the path can absorb it. The **Slow Start** mechanism starts from a relatively small congestion window (`cwnd`) and grows it rapidly as new ACKs arrive. Once `cwnd` reaches the **slow start threshold** (`ssthresh`), TCP transitions to **Congestion Avoidance**, where the window grows more cautiously.

Slow Start is part of sender-side congestion control. It differs from flow control: `cwnd` reflects the limit set by the sender to avoid network congestion, whereas the receive window (`rwnd`) is advertised by the receiver to protect its receive buffer. The amount of unacknowledged data a sender can keep in flight is generally bounded by the smaller of the two windows.

After this lesson, you will be able to:

- Explain the roles of `cwnd`, `ssthresh`, and FlightSize.
- Describe how Slow Start increases `cwnd` on ACKs and why growth roughly doubles every RTT under ideal conditions.
- Identify when TCP transitions from Slow Start to Congestion Avoidance.
- Explain how packet loss alters `ssthresh` and `cwnd` in the classic TCP Reno model.
- Distinguish the reaction when loss is detected via duplicate ACKs versus when RTO expires.
- Read congestion window, retransmission, and RTT signals using OS tools and Wireshark.

## 1. Why Does TCP Need Slow Start?

When a new TCP connection starts, the sender does not yet know the available bandwidth, congestion level, or queue capacity along the path. Sending a huge burst immediately could overwhelm intermediate routers or links, causing packet loss and higher latency.

Slow Start solves this startup problem by beginning with a small `cwnd` and increasing permitted in-flight data as ACKs acknowledge new data. ACKs provide a feedback cadence from the receiver; the sender uses that cadence to open its window. Upon reaching `ssthresh`, TCP switches to Congestion Avoidance to grow more slowly.

The name "Slow Start" is easily misunderstood. The window actually grows quite rapidly, often nearly doubling every RTT if the receiver ACKs steadily and the sender has enough data to send. "Slow" here emphasizes starting from a small window rather than injecting a massive burst immediately.

## 2. Three Concepts to Distinguish

**Congestion window (`cwnd`)** is the limit on unacknowledged data the sender allows into the network for congestion control. It is internal state on the TCP sender, not a field directly advertised in the TCP header.

**Slow start threshold (`ssthresh`)** is the threshold separating the two window-growth phases. When `cwnd` is below the threshold, the sender uses Slow Start. Once the window reaches the threshold, the sender transitions to Congestion Avoidance. `ssthresh` is not a maximum cap on `cwnd`; after crossing the threshold, the window can keep growing under the congestion avoidance algorithm.

**FlightSize** is the amount of data sent but not yet acknowledged at a given instant. FlightSize can be smaller than `cwnd` if the application does not have enough data to send or is constrained by `rwnd`.

In the simplified model:

\[
\text{FlightSize} \leq \min(cwnd, rwnd)
\]

For example, if `cwnd` is 64 KB but the receiver only advertises an `rwnd` of 16 KB, the sender cannot keep 64 KB of unacknowledged data in flight. `rwnd` is the smaller limit. Conversely, if `rwnd` is large while `cwnd` is only 8 KB, congestion control caps in-flight data at the lower value.

## 3. How Slow Start Increases cwnd

In Slow Start, the sender increases `cwnd` upon receiving ACKs that acknowledge new data. In standard TCP models, the increase corresponds to the amount of newly acknowledged data, typically up to about one SMSS per ACK. SMSS (Sender Maximum Segment Size) is the maximum TCP payload size the sender puts into a single segment, excluding IP/TCP headers.

When each SMSS-sized segment is ACKed individually and the sender always has data ready to transmit, `cwnd` increases by roughly one SMSS per ACK. One RTT generally brings back a number of ACKs matching the data in the window, so the total window can nearly double after one RTT.

Idealized example with an initial `cwnd` of 1 MSS:

| Time | Approximate cwnd | Meaning |
|---|---:|---|
| Start | 1 MSS | Initial window |
| After 1 RTT | 2 MSS | ACKs for initial data allow the window to grow |
| After 2 RTT | 4 MSS | Window continues scaling with ACKs |
| After 3 RTT | 8 MSS | Permitted in-flight data increases rapidly |
| After 4 RTT | 16 MSS | May reach `ssthresh` if threshold is 16 MSS |

```mermaid
xychart-beta
    x-axis [Start, RTT1, RTT2, RTT3, RTT4]
    y-axis "cwnd (MSS)" 0 --> 16
    line [1, 2, 4, 8, 16]
```

This is an idealized model to illustrate the trend, not a fixed schedule for every connection. ACKs may be delayed, coalesced, or compressed; the application may not send enough data; the receiver may limit via `rwnd`; and TCP stacks vary in initial window and growth rules within standards.

### 3.1. ACK Clocking

ACK clocking is the principle of using returning ACKs from the receiver as the pacing trigger for the sender to transmit more data. When an ACK acknowledges a portion of data, equivalent window space is freed and the sender can push new data onto the network, provided neither `cwnd` nor `rwnd` is exceeded.

ACK clocking helps the sender match its sending cadence to the capacity demonstrated by the path. If ACKs arrive slowly or stop arriving, the sender cannot keep expanding in-flight data indefinitely. However, ACK timing can also be affected by delayed ACKs, ACK compression, asymmetric return paths, and receiver processing.

## 4. Role of ssthresh

`ssthresh` tells the sender when to stop growing in Slow Start mode. While `cwnd` is below the threshold, the sender uses Slow Start. Once `cwnd` reaches or exceeds the threshold, the sender transitions to Congestion Avoidance according to its active algorithm.

For example, suppose `cwnd` starts at 1 MSS and `ssthresh` is 8 MSS:

```text
Slow Start:          1 -> 2 -> 4 -> 8 MSS
                                      |
                                      +-- reached ssthresh
                                          phase transition
Congestion Avoidance: 8 -> 9 -> 10 -> 11 MSS (approx.)
```

In Slow Start, the window grows rapidly with ACKs. In Congestion Avoidance, the ideal increase is close to one MSS per RTT—linear growth rather than doubling. Exact growth behavior depends on the congestion control algorithm such as Reno, CUBIC, or BBR; not every modern algorithm uses `cwnd`/`ssthresh` in the classic Reno manner.

`ssthresh` is updated when the sender detects congestion. It is not a static constant for the entire lifetime of a connection. Following a loss event, the sender can set a new threshold based on in-flight data and adjust `cwnd` according to the severity of the signal.

## 5. How Packet Loss Changes cwnd and ssthresh

Packet loss is a key congestion signal in traditional TCP. The sender can detect loss via duplicate ACKs/SACK or when a retransmission timeout (RTO) expires. These two scenarios generally lead to different levels of response.

### 5.1. Detecting Loss via Duplicate ACKs

In classic TCP Reno, upon receiving three duplicate ACKs, the sender performs fast retransmit to resend the presumed lost segment without waiting for RTO. Fast recovery then adjusts the window and continues transmitting.

Typical rules in the Reno model:

1. Compute new `ssthresh` as roughly half of FlightSize, but no lower than 2 SMSS.
2. Retransmit the missing segment.
3. Temporarily set `cwnd` per fast recovery rules, typically `ssthresh + 3 * SMSS` upon entering fast recovery after three duplicate ACKs.
4. When a new ACK acknowledges the lost data, set `cwnd` to `ssthresh` and continue in Congestion Avoidance.

Three duplicate ACKs is not the sole rule in modern TCP stacks. SACK, RACK, and other recovery mechanisms can detect many loss patterns without relying strictly on a three-ACK threshold.

### 5.2. Detecting Loss via RTO

If insufficient ACKs arrive to trigger fast retransmit, the sender may have to wait for RTO. A timeout indicates the sender received no acknowledgment within the expected interval and is generally treated as a stronger congestion signal.

In the classic TCP Reno model, when RTO expires, the sender:

1. Sets a new `ssthresh` based on roughly half of FlightSize, subject to the standard minimum.
2. Retransmits unacknowledged segments.
3. Resets `cwnd` to a small initial window per timeout recovery rules.
4. Restarts Slow Start as ACKs resume arriving.

RTO also triggers timer backoff to avoid retransmitting too aggressively before the path recovers. Exact calculations and post-timeout window values depend on the TCP version and congestion control algorithm.

### 5.3. Example of Calculating New ssthresh

Suppose at the time loss is detected, FlightSize is 40 MSS. Under classic Reno rules, the new threshold is approximately:

\[
ssthresh = \max(FlightSize / 2, 2 \times SMSS)
\]

\[
ssthresh = \max(20\ MSS, 2\ MSS) = 20\ MSS
\]

The sender uses this new threshold during recovery. If loss was detected by timeout, `cwnd` is typically reduced more sharply than in fast recovery; if detected by duplicate ACKs, Reno can maintain higher in-flight data during fast recovery.

These numbers illustrate the traditional Reno algorithm. CUBIC, BBR, and other algorithms have their own adjustment rules; do not use this formula to predict exact behavior across every operating system.

## 6. Slow Start, Congestion Avoidance, and Recovery

Three phases are commonly used to explain classic TCP behavior:

| Phase | Primary behavior | Goal |
|---|---|---|
| Slow Start | Rapidly increases `cwnd` on ACKs | Probe initial path capacity |
| Congestion Avoidance | Cautiously increases `cwnd`, roughly linear in Reno | Keep probing while reducing overload risk |
| Loss recovery | Retransmits lost data and adjusts window | Restore byte stream, react to congestion signals |

```mermaid
flowchart TD
    A[Connection startup: small cwnd] --> B[Slow Start]
    B --> C{cwnd reached ssthresh?}
    C -->|No| B
    C -->|Yes| D[Congestion Avoidance]
    D --> E{Packet loss detected?}
    E -->|No| D
    E -->|Yes| F[Fast Recovery or timeout recovery]
    F --> G[Update ssthresh and cwnd]
    G --> B
```

This diagram is a generalized model. A modern TCP stack may employ more sophisticated loss detection and congestion control algorithms, yet tracking `cwnd`, ACK signals, RTT, and retransmissions remains useful for understanding behavior.

## 7. Initial cwnd and Implementation Differences

TCP needs an initial `cwnd` to start sending data. This value is called the Initial Window (IW). It is not necessarily equal to one MSS and may be chosen according to standards, OS versions, configuration, or the active algorithm.

Therefore, when reading captures or operational metrics:

- Do not assume every operating system starts with the exact same segment count.
- Do not infer `cwnd` precisely from the very first burst without knowing whether the application had enough data or whether the receiver limited `rwnd`.
- Check the documentation and parameters of the running TCP stack.
- Distinguish `cwnd` from the advertised receive window in the TCP header.

In some Linux implementations, `ss -ti` can show a connection's `cwnd`. However, display formatting and the congestion control algorithm depend on the kernel.

## 8. Slow Start and Flow Control Do Not Replace Each Other

Flow control protects the receiver from buffer overflow. Congestion control protects the network from overload. Both operate concurrently and constrain how much data the sender can put onto the network.

Example:

| Scenario | `rwnd` | `cwnd` | Limiting factor |
|---|---:|---:|---|
| Receiving app reads slowly | 8 KB | 64 KB | Flow control: receiver has little free space |
| Network experiences packet loss | 128 KB | 16 KB | Congestion control: sender shrinks window |
| Both are fairly large | 256 KB | 128 KB | `cwnd` is still the smaller limit |

If the receiver advertises a zero window, Slow Start cannot force the receiver to accept more data. If `rwnd` is large while `cwnd` is small, enlarging receive buffers will not fix congestion. Identify which window is governing before changing configuration.

## 9. Observing cwnd and Slow Start on Linux

On Linux, `ss` can display internal TCP connection info:

```bash
# Show TCP sockets along with timer and congestion info
ss -ti

# Filter connections with local or remote port 443
ss -ti '( sport = :443 or dport = :443 )'
```

Depending on kernel/iproute2 versions, output may include:

- `cwnd`: congestion window, usually shown in segment count.
- `ssthresh`: slow start threshold if exposed by the kernel.
- `rtt` and `rttvar`: smoothed round-trip latency and variance estimates.
- `retrans`: retransmission info.
- `bytes_acked`, `bytes_sent`, or related counters depending on version.

Abbreviated sample output:

```text
ESTAB 0 0 192.0.2.10:443 198.51.100.25:53000
 cubic wscale:8,7 rto:204 rtt:12/2.5 ato:40
 cwnd:10 ssthresh:20 bytes_acked:120000 bytes_sent:140000
```

These values only illustrate formatting, not actual measurements. `cwnd:10` is typically expressed in segments/MSS in this output; check the `ss` documentation for your system before interpreting units.

You can check the default congestion control algorithm and available algorithms on Linux:

```bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
```

Do not change algorithms or sysctls just to test an unverified hypothesis. Record baseline values, test changes in a lab environment, and measure impact before deploying.

## 10. Observing in Wireshark and tcpdump

`cwnd` and `ssthresh` are internal state on the sender, not directly carried in the TCP header. Captures only expose signals used for inference, such as ACKs, sequence numbers, RTT, retransmissions, SACKs, and sending rate. Some tools can estimate or plot congestion window behavior if supplemented with OS telemetry.

Useful Wireshark display filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.rto
tcp.options.sack
```

In a TCP stream graph or I/O graph, observe:

- Time spacing between segments and ACKs.
- Amount of data sent per RTT.
- Bursts of duplicate ACKs and retransmissions.
- Throughput changes after a loss event.
- Intervals where the sender pauses or shrinks bursts.

On Linux, you can save a capture with tcpdump:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.40 and tcp port 443' -s 0 -w congestion-window.pcap
```

Replace the example address and port with the connection under investigation. To track exact `cwnd` over time, combine captures with `ss -ti`, kernel telemetry, or application metrics. `ssthresh` cannot be read directly from a TCP header field.

## 11. Example: Investigating Throughput Rising Then Dropping

A client downloads a large dataset from a server. Initially throughput rises rapidly, then drops abruptly and climbs back more slowly.

One plausible interpretation is:

1. The connection starts with a small `cwnd`.
2. During Slow Start, steady ACKs cause `cwnd` to grow rapidly.
3. `cwnd` reaches `ssthresh`, and the sender transitions to Congestion Avoidance.
4. Some segments are lost or marked lost; the sender retransmits and adjusts its window.
5. If loss was detected via RTO, `cwnd` may drop sharply and Slow Start restarts.
6. If loss was detected via duplicate ACKs, fast recovery may retain more in-flight data than timeout recovery.

To verify, inspect the capture for retransmissions, duplicate ACKs, or RTOs; correlate RTT and sender `cwnd` metrics. Also rule out small `rwnd`, bursty/intermittent application writes, CPU limits, or network shaping.

## 12. Isolation Workflow When TCP Ramps Up Slowly

1. **Identify the congestion control algorithm:** check sender OS and configuration.
2. **Collect socket state:** observe `cwnd`, `ssthresh`, RTT, retransmissions, and bytes in flight if provided by tools.
3. **Check the receive window:** determine whether `rwnd` is smaller than `cwnd`.
4. **Capture the TCP stream:** examine ACK clocking, duplicate ACKs, SACKs, retransmissions, and RTOs.
5. **Identify the phase:** compare rapid Slow Start window growth against cautious growth in Congestion Avoidance.
6. **Locate congestion events:** look for packet loss, ECN if present, RTT spikes, and retransmission timeouts.
7. **Correlate the application:** confirm the sender has enough data to send and the receiver is reading fast enough.
8. **Test controlled changes:** only adjust algorithms or parameters once metrics prove the root cause.

| Symptom | Possibility | Next check |
|---|---|---|
| `cwnd` grows rapidly on ACKs then slows down | Transition from Slow Start to Congestion Avoidance | Compare `cwnd` against `ssthresh` |
| `cwnd` drops sharply after RTO | Sender reacted to a timeout | Check lost ACKs, RTT, and packet loss |
| `cwnd` drops after duplicate ACKs | Fast retransmit/recovery or equivalent algorithm | Inspect sequence ranges, SACKs, and retransmissions |
| `rwnd` is smaller than `cwnd` | Receiver is limiting the sender | Check socket read rate and zero window |
| `cwnd` is low without clear retransmissions | May be algorithm-limited, app-limited, or incomplete observation | Check kernel state, pacing, app data, and dual-sided captures |

## 13. Common Misconceptions

- **"Slow Start grows the window slowly and linearly."** In the ideal model, `cwnd` roughly doubles each RTT; linear growth typically describes Reno's Congestion Avoidance.
- **"ssthresh is the maximum limit of cwnd."** It is a phase-transition threshold, not a hard ceiling.
- **"cwnd is transmitted in the TCP header."** `cwnd` is internal sender state; the Window field in the header is the advertised receive window.
- **"rwnd and cwnd serve the same purpose."** `rwnd` protects the receiver buffer; `cwnd` controls network congestion.
- **"All TCP stacks follow the exact same Reno rules."** CUBIC, BBR, and other algorithms have distinct adjustment rules.
- **"Loss via duplicate ACKs and RTO triggers the exact same reaction."** Timeouts generally provoke a more conservative response; fast recovery can keep more data in flight.
- **"A single packet capture is enough to read exact ssthresh."** Captures show on-wire behavior; kernel state or telemetry is needed to view internal variables.

## 14. Key Takeaways

Slow Start grows `cwnd` with ACKs to probe path capacity starting from a small initial window. Under ideal conditions, the window roughly doubles every RTT. Upon reaching `ssthresh`, TCP transitions to Congestion Avoidance and grows more cautiously. `ssthresh` is a phase-transition threshold, not a maximum window cap.

When packet loss is detected, TCP adjusts `ssthresh` and `cwnd`. Fast retransmit/fast recovery after duplicate ACKs typically differs from the stronger reduction when RTO expires. Distinguish `cwnd` from `rwnd`, inspect sender-side metrics, and correlate ACK/retransmission captures to understand why throughput changes. Classic Reno formulas build intuition; actual behavior depends on the TCP stack and active congestion control algorithm.