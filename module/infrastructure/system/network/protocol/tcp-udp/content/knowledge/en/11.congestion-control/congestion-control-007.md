# CUBIC and Time-Based Window Growth

TCP must adjust its sending rate so it does not overload the network. The sender maintains a **congestion window (cwnd)** that caps the amount of sent but unacknowledged data allowed on the path. When the network shows signs of congestion, TCP decreases cwnd; when the network runs stably, TCP increases cwnd to utilize spare capacity.

**CUBIC** is a TCP congestion control algorithm designed to effectively utilize high-bandwidth, high-RTT paths. Instead of growing the window linearly like Reno throughout the entire congestion avoidance phase, CUBIC uses a cubic function of elapsed time since the most recent congestion event. The window grows rapidly right after reduction, slows down as it approaches the window size prior to the last congestion event, and then accelerates again once it passes that level.

After this lesson, you will be able to:

- Explain cwnd, ssthresh, and the role of congestion avoidance.
- Describe how CUBIC uses elapsed time to adjust cwnd.
- Read and compute basic values of the CUBIC window function.
- Explain the roles of `W_max`, `K`, constant `C`, and decrease factor `beta`.
- Distinguish CUBIC from TCP Reno and from flow control.
- Observe congestion window, RTT, retransmissions, and transmission rate using OS tools and packet captures.

## 1. Why Does TCP Need Congestion Control?

### 1.1. The Congestion Window Limits Bytes in Flight

TCP can transmit multiple segments before receiving an ACK. The amount of data already sent but not yet acknowledged is commonly called **FlightSize**. The congestion window caps how much data the sender may inject into the network to prevent router, switch, or intermediate queues from growing excessively.

Broadly speaking, bytes in flight are bounded by both the congestion window and the receive window:

\[
FlightSize \leq \min(cwnd, rwnd)
\]

Where:

- `cwnd` is the congestion window adjusted by the sender.
- `rwnd` is the receive window advertised by the receiver to protect its receive buffer.
- `FlightSize` is the amount of data sent but not yet acknowledged by ACKs.

If `rwnd` is smaller than `cwnd`, the receiver is the limiting factor. If `cwnd` is smaller than `rwnd`, congestion control limits how much data can remain in flight on the path.

### 1.2. How Does Congestion Arise?

When multiple flows transmit across a link simultaneously, total arrival rate can exceed the link's forwarding capacity. Packets must wait in queues; when queues fill up, packets may be dropped. Deep queues raise RTT, and packet loss causes TCP to infer network congestion.

If every sender kept accelerating while the network was already overloaded, queueing and loss would worsen. Congestion control adjusts cwnd so senders respond to network conditions and share resources more appropriately.

### 1.3. Congestion Signals

TCP can recognize congestion through several signals:

- **Packet loss:** the sender detects missing data needing retransmission via duplicate ACKs, SACK, RACK, or RTO.
- **ECN (Explicit Congestion Notification):** if both endpoints and the network support it, routers can mark packets to signal congestion without dropping them.
- **Rising RTT:** can reflect growing queues, though rising RTT alone does not always trigger the same congestion control response across all algorithms.

CUBIC is a sender-side congestion control algorithm. Loss detection mechanisms such as RACK or duplicate ACKs supply signals for recovery; they are not the CUBIC window-growth function itself.

## 2. CUBIC at a High Level

### 2.1. From Pre-Congestion Window to New Window

When TCP detects a congestion event, CUBIC records the window size immediately prior to that event. This value is called **`W_max`**. The sender reduces cwnd by a multiplicative factor to shed load, then starts a new window-growth epoch.

During congestion avoidance, CUBIC calculates a target window based on time elapsed since the epoch began. This function forms an S-curve around `W_max`:

- After reduction, cwnd grows relatively quickly to return toward the previously working operating region.
- Near `W_max`, growth slows down to probe cautiously around the window size that previously triggered congestion.
- Once past `W_max`, growth accelerates again to probe for newly available capacity.

### 2.2. Why Is It Named CUBIC?

CUBIC uses a cubic function of time, so growth depends on the cube of the time distance from a reference point `K`. This growth law lets the algorithm scale the window by elapsed time rather than adding a fixed amount per RTT.

This is helpful on high **Bandwidth-Delay Product (BDP)** paths. With high bandwidth and large RTT, a large volume of data must be in flight to utilize full capacity. An algorithm that only grows linearly per RTT can take a very long time to recover a large window after packet loss.

### 2.3. CUBIC Is Not a Loss Detection Algorithm

Three responsibilities should be separated:

1. **Loss detection:** identifying packets or byte ranges likely lost, e.g., via duplicate ACKs, SACK, or RACK.
2. **Loss recovery:** retransmitting missing data and handling ACKs during recovery.
3. **Congestion control:** adjusting cwnd and sending rate in response to congestion signals.

CUBIC primarily defines how cwnd grows and shrinks during congestion control. It relies on congestion signals detected by the TCP stack; it does not replace sequence numbers, ACKs, retransmissions, or RACK.

## 3. CUBIC's Window Growth Function

### 3.1. Basic Formula

The CUBIC window function is commonly written as:

\[
W_{cubic}(t) = C(t-K)^3 + W_{max}
\]

Where:

- `W_cubic(t)` is the target window given by the CUBIC function at time `t`.
- `t` is elapsed time since the start of the current epoch, typically in seconds.
- `W_max` is cwnd right before the most recent congestion event.
- `C` is a scaling constant controlling the curve's steepness.
- `K` is the time from the start of the epoch until the function reaches `W_max`.

In common CUBIC configurations per specification, `C` is typically `0.4` and the decrease factor `beta_cubic` is typically `0.7`. Actual values can depend on the TCP stack implementation and configuration.

### 3.2. Computing K

`K` is chosen so that the CUBIC function starts at the reduced window after the congestion event and reaches `W_max` again at `t = K`:

\[
K = \sqrt[3]{\frac{W_{max}(1-\beta_{cubic})}{C}}
\]

With `beta_cubic = 0.7`, the post-reduction window is approximately `0.7 × W_max`—a 30% reduction relative to before the congestion event. At `t = 0`:

\[
W_{cubic}(0) = W_{max} - C K^3 = \beta_{cubic} W_{max}
\]

At `t = K`:

\[
W_{cubic}(K) = W_{max}
\]

Thus, `K` is the time point where the curve returns to the pre-congestion window level.

### 3.3. Meaning of the Beta Factor

`beta_cubic` is the multiplicative factor applied to cwnd after congestion is detected. With the typical value `0.7`:

\[
cwnd_{after} = 0.7 \times cwnd_{before}
\]

For example, if cwnd before loss is 1,000 MSS-sized segments, the window after reduction is approximately 700 segments. This reduction frees headroom for the network to drain overload.

`beta_cubic` is neither the packet loss rate nor the retransmission ratio. It is the multiplicative reduction factor for the congestion window in the congestion control response.

### 3.4. Units of the Variables

In illustrative calculations, `W_max` and `W_cubic` are expressed in MSS-equivalent packets/segments; `t` is in seconds; and `C` is chosen to match those units. An implementation may represent cwnd internally in bytes or another unit and convert accordingly.

When computing by hand, keep units consistent throughout. Do not plug `W_max` in bytes directly into the formula as though it were a segment count without converting.

## 4. Curve Shape and Time-Based Interpretation

### 4.1. Before Reaching W_max

Over the interval `0 < t < K`, the CUBIC function rises from the reduced window up toward `W_max`. The slope decreases as `t` approaches `K`. This means the sender expands the window faster initially, then grows more cautiously as it nears the level that previously caused congestion.

This is the region of probing the prior operating point. If the network remains stable, the sender approaches `W_max` without overshooting rapidly around that point.

### 4.2. At W_max

At `t = K`, the function reaches `W_max`. The derivative of the cubic term is 0 at this point, so the curve flattens around the pre-congestion window size.

This plateau lets CUBIC probe the region that previously caused congestion in smaller increments, reducing the chance of blowing past the old threshold too aggressively.

### 4.3. Beyond W_max

When `t > K`, the function keeps increasing and its slope grows steeper. The sender probes for additional path capacity because network conditions may have changed since the earlier congestion event.

If a new congestion signal arrives, CUBIC records the new `W_max`, reduces cwnd, and begins another epoch.

### 4.4. Illustrative Table

Suppose `W_max = 1,000` segments, `beta_cubic = 0.7`, `C = 0.4`. Then:

\[
K = \sqrt[3]{\frac{1000 \times 0.3}{0.4}} \approx 9.09\ seconds
\]

Several points along the curve:

| Time `t` | Calculation | Approximate `W_cubic(t)` |
|---:|---|---:|
| 0 s | `1000 + 0.4(0 - 9.09)^3` | 700 segments |
| 5 s | `1000 + 0.4(5 - 9.09)^3` | 973 segments |
| 9.09 s | `1000 + 0.4(9.09 - 9.09)^3` | 1,000 segments |
| 11.09 s | `1000 + 0.4(11.09 - 9.09)^3` | 1,003 segments |
| 14.09 s | `1000 + 0.4(14.09 - 9.09)^3` | 1,050 segments |

Results are rounded. These are target values from the basic formula, not a guarantee that cwnd observed in a live TCP stack will match every point. CUBIC also applies TCP-friendly rules, window clamping/rounding, ACK processing, slow start, and other implementation conditions.

## 5. Epochs and Congestion Response

### 5.1. An Epoch Starts After a Congestion Event

An **epoch** is the period during which CUBIC computes target windows from a time origin following a congestion event. At the start of an epoch, the algorithm saves `W_max`, applies the cwnd reduction, and computes `K`. Afterward, `t` advances with wall-clock time and the cubic function yields new targets.

If a new congestion event occurs, the current epoch ends and the algorithm updates state for the next epoch. Thus, the curve is not a fixed schedule extending forever; it resets upon each congestion event.

### 5.2. Multiplicative Decrease

Upon receiving a congestion signal, CUBIC reduces cwnd multiplicatively. With `beta_cubic = 0.7`, the typical reduction is roughly 30%:

```text
Before congestion: cwnd = 1000 segments
After congestion:  cwnd ≈ 700 segments
W_max:             1000 segments
```

After cutting, CUBIC ramps back up as a function of time. The quick cut reduces new data injected into the network; the subsequent ramp probes for available capacity.

### 5.3. Fast Convergence

Some CUBIC implementations use **fast convergence** to avoid multiple CUBIC flows converging around an outdated `W_max` when congestion recurs repeatedly. If a new congestion event occurs at a lower window than the previous `W_max`, the algorithm can scale the recorded reference downward to converge faster toward the new available share.

Fast convergence is an algorithmic refinement, not a packet retransmission operation. Exact application depends on the CUBIC version and TCP stack.

## 6. CUBIC, TCP Reno, and TCP-Friendly Behavior

### 6.1. Reno Grows Linearly Per RTT

In classic TCP Reno congestion avoidance, cwnd generally increases by roughly one MSS per RTT without congestion. Because growth is tied to RTT, a flow with a shorter RTT can expand its window faster than a flow with a longer RTT sharing the same bottleneck.

CUBIC uses elapsed time since the congestion event to determine window growth targets. Consequently, its growth rate is not tightly bound to linear per-RTT steps like Reno, helping it perform better on high-BDP paths.

### 6.2. TCP-Friendly Region

CUBIC still needs to coexist fairly with TCP flows running Reno or other algorithms. The algorithm maintains a Reno-friendly growth estimate, often denoted `W_est`, and combines it with the cubic target. At a high level, cwnd is not dictated solely by a point on the cubic curve; TCP-friendly behavior can govern when it yields a higher/appropriate growth rate.

This helps keep CUBIC from starving competing TCP Reno flows under certain conditions. However, real-world fairness still depends on RTT, flow counts, queueing policies, loss, ECN, and the algorithms used by participants.

### 6.3. Not Every TCP Stack Uses CUBIC

CUBIC is widely used, such as in many Linux configurations, yet it is not the default in every operating system, device, or application. A TCP stack may use Reno, BBR, or another algorithm; administrators can also change the choice where supported by the platform.

When analyzing performance, verify which congestion control algorithm is actually active on the sender. Do not look at a window growth curve and assume it is CUBIC without checking TCP stack configuration or metrics.

## 7. CUBIC on High-BDP Paths

### 7.1. Bandwidth-Delay Product

BDP estimates how much data must be in flight on a path to fill a link at a given rate over one RTT:

\[
BDP = Bandwidth \times RTT
\]

For example, a 1 Gb/s path with an 80 ms RTT has:

\[
1,000,000,000 \times 0.08 = 80,000,000\ bits
\]

That equals roughly 10 MB of data in flight in decimal units. If the TCP window is much smaller than this, the sender may underutilize bandwidth even when the link has spare capacity.

### 7.2. Why Is CUBIC Useful?

After a loss event, a high-BDP connection may need to recover cwnd to thousands or tens of thousands of segments. CUBIC uses a time-based growth function and can accelerate faster once past `W_max`, helping reclaim large capacity more efficiently than slow linear per-RTT growth in many cases.

However, CUBIC does not remove limits imposed by RTT, packet loss, receive window, CPU, pacing, NICs, or servers. If the receiver advertises a small `rwnd`, expanding cwnd will not let the sender exceed the flow control limit.

### 7.3. Trade-Offs

- Rapid window growth helps utilize capacity, but can build queues if the network has no remaining headroom.
- Cutting the window on congestion helps stabilize the network, but temporarily lowers throughput.
- Time-based window growth reduces direct dependence on RTT compared to classic Reno, yet still relies on ACKs and network feedback.
- Multiple concurrent flows create complex interactions; a single flow does not represent network-wide fairness.

## 8. Reading CUBIC Metrics in Practice

### 8.1. Linux: Identifying the Congestion Control Algorithm

On Linux, check the selected default algorithm and available algorithms:

```bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
```

The first command shows the system default congestion control choice for new TCP connections. The second lists algorithms currently supported by the kernel. An established connection may use a different per-socket choice set by the application.

### 8.2. Inspecting Sockets with `ss`

Inspect detailed TCP info:

```bash
ss -tin
```

Depending on kernel and iproute2, output may show fields such as:

- `cubic`: socket congestion control algorithm name.
- `cwnd`: congestion window, usually expressed in segments.
- `ssthresh`: threshold between slow start and congestion avoidance.
- `rtt` and `rttvar`: estimated RTT and variation.
- `retrans`: retransmission info.
- `pacing_rate` or `delivery_rate`: paced sending rate or estimated delivery rate.

Field names and granularity vary by version. `ss -ti` is a point-in-time snapshot; to understand the cwnd curve, sample over time and correlate with ACK/loss events.

### 8.3. Measuring Throughput with `iperf3`

`iperf3` can run between two test hosts to observe TCP throughput:

On the server:

```bash
iperf3 -s
```

On the client:

```bash
iperf3 -c 192.0.2.40 -t 30
```

Measure in the reverse direction:

```bash
iperf3 -c 192.0.2.40 -R -t 30
```

Replace the address with an authorized test server. Throughput results alone do not tell you what cwnd CUBIC used; combine them with `ss -ti`, retransmission counters, and packet captures. Do not run heavy load tests on production networks without permission.

### 8.4. Wireshark and tcpdump

Wireshark helps inspect ACKs, sequence numbers, retransmissions, duplicate ACKs, SACKs, and ECN if present. Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.flags.ece == 1
tcp.flags.cwr == 1
```

Capture packets with:

```bash
sudo tcpdump -ni eth0 -s 0 -w cubic-test.pcap 'tcp and host 192.0.2.40'
```

Packet captures do not directly show all internal CUBIC variables such as `W_max`, `K`, or `cwnd` at every moment. Use captures to observe on-wire signals, then correlate with socket and kernel metrics to understand how the algorithm reacted.

## 9. Workflow for Investigating Fluctuating TCP Throughput

When throughput climbs and drops cyclically or falls short of expectations, check in order:

1. Identify the congestion control algorithm active on the sender; do not assume CUBIC.
2. Measure RTT, RTT variation, throughput, and packet loss over the same interval.
3. Observe `cwnd`, `ssthresh`, retransmissions, and delivery rate via OS tools if available.
4. Correlate packet captures for duplicate ACKs, SACKs, retransmissions, ECN, or out-of-order segments.
5. Identify which congestion event caused cwnd to drop and when the new epoch began.
6. If using CUBIC, track `cwnd` after loss: reduction magnitude, time to return near `W_max`, and behavior beyond that mark.
7. Check `rwnd` to rule out receiver limits; Zero Window is a flow control issue, not CUBIC shrinking cwnd on its own.
8. Check BDP, MSS, pacing, CPU, NIC, host limits, and competing flows on the same link.
9. Repeat measurements with representative load and direction; avoid concluding from a single speed test.

A cwnd drop coinciding with retransmissions is a clue worth investigating, yet a packet capture alone cannot always confirm internal algorithmic state. Combine sender telemetry with on-wire observations.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| CUBIC increases cwnd by one MSS per RTT | That is classic Reno's linear model; CUBIC uses a cubic function of time with TCP-friendly behavior. |
| `W_max` is the window size after reduction | `W_max` is the window prior to the latest congestion event; post-reduction cwnd is roughly `beta_cubic × W_max`. |
| `beta=0.7` means a 70% reduction | With a multiplier of 0.7, about 70% of the window remains, meaning a ~30% reduction. |
| `K` is the RTT | `K` is the time from epoch start until the cubic function reaches `W_max`; it is not RTT. |
| CUBIC replaces ACKs and retransmissions | CUBIC adjusts cwnd; TCP still relies on sequence numbers, ACKs, and loss recovery. |
| CUBIC controls the receiver buffer | Receive window (`rwnd`) does that; CUBIC controls the congestion window (`cwnd`). |
| CUBIC guarantees maximum throughput | Performance also depends on RTT, loss, BDP, rwnd, pacing, endpoints, and competing flows. |
| Wireshark directly displays the full CUBIC curve | Captures show packets and signals; TCP stack telemetry is needed to inspect cwnd and internal state. |

## 11. Self-Check

**Scenario 1:** cwnd before a congestion event is 800 segments. With `beta_cubic = 0.7`, approximately what is the window after reduction?

**Hint:** `0.7 × 800 = 560 segments`. The window shrinks by roughly 30%.

**Scenario 2:** `W_max = 1,000`, `C = 0.4`, `beta_cubic = 0.7`. What is the formula for `K` and its approximate value?

**Hint:** `K = cuberoot(W_max × (1 - beta_cubic) / C) = cuberoot(750)`, approximately 9.09 seconds under the example's unit convention.

**Scenario 3:** At `t = K`, what does `W_cubic(t)` equal?

**Hint:** The `C(t-K)^3` term equals 0, so `W_cubic(K) = W_max`.

**Scenario 4:** A connection has a large `cwnd` yet the receiver advertises a small `rwnd`. Can the sender exceed rwnd because CUBIC grows rapidly?

**Hint:** No. In-flight data is bounded by the smaller of cwnd and rwnd, alongside other TCP rules.

**Scenario 5:** Throughput drops and Wireshark reports retransmissions. Can you immediately conclude CUBIC is in use?

**Hint:** No. Retransmissions are a loss recovery signal; check congestion control settings or socket info to determine the actual algorithm.

## Conclusion

CUBIC adjusts the congestion window based on elapsed time since the last congestion event. Its cubic function brings cwnd from its reduced level back to `W_max`, slows down around that mark, and then accelerates while probing for new capacity. `beta_cubic` defines the multiplicative cut, `K` determines when the curve reaches `W_max` again, and `C` shapes the curvature. CUBIC is well suited for high-BDP paths and still works alongside ACKs, SACK, loss recovery, TCP-friendly behavior, and the receive window. When diagnosing issues, combine throughput, RTT, cwnd, retransmissions, rwnd, and packet captures to pinpoint whether the bottleneck lies in the network or at an endpoint.