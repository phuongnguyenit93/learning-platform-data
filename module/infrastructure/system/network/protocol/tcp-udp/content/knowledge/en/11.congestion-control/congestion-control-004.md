# Congestion Avoidance and the AIMD Principle

TCP must regulate how much data is in transit to avoid pushing too much traffic into the network. If the sending rate exceeds the forwarding capacity of intermediate routers, links, or queues, queues can grow long, latency rises, and packets are dropped. **Congestion avoidance** is the phase where TCP ramps up its sending rate cautiously after initially probing path capacity. A classic principle of this phase is **AIMD** (*Additive Increase, Multiplicative Decrease*): increasing the window in small increments when the network is stable and reducing the window proportionally when congestion signals are detected.

AIMD enables TCP to utilize network capacity efficiently while still reacting when load exceeds service capacity. To understand it accurately, you must distinguish `cwnd` from the receive window `rwnd`, recognize `ssthresh`, understand how ACKs pace window growth, and differentiate reactions to packet loss or ECN.

## 1. What Problem Does Congestion Avoidance Solve?

A network path has finite capacity. Multiple TCP flows, UDP flows, and other traffic types may share routers and links. If the total data arriving at a node exceeds its forwarding rate, packets must wait in queues. When queues approach full capacity, new packets may be dropped. Common consequences include:

- RTT increases because packets wait longer in queues.
- Packet loss increases when queues or buffers fill up.
- TCP must retransmit lost data, reducing goodput.
- Competing flows sharing a link can interfere with each other.

TCP congestion control limits how much data is permitted in transit across the network. The sender maintains a **congestion window** (`cwnd`) to estimate an appropriate *flight size* for current network conditions. `cwnd` is adjusted based on observed feedback such as ACKs, packet loss, or ECN notifications.

Congestion avoidance is a phase in the congestion control algorithm. It typically starts when `cwnd` reaches the `ssthresh` threshold after the slow start phase. During congestion avoidance, TCP grows the window more slowly to probe for additional capacity without exponential expansion.

## 2. Distinguishing `cwnd`, `rwnd`, and `ssthresh`

Three values appear frequently in TCP analysis but serve distinct roles:

| Value | Maintained or advertised by? | Meaning |
|---|---|---|
| `cwnd` | Maintained by TCP sender | Limits in-flight data according to estimated network capacity |
| `rwnd` | Advertised by receiver in TCP Window | Limits data based on buffer space the receiver is ready to accept |
| `ssthresh` | Maintained by TCP sender | Threshold separating slow start from congestion avoidance in Reno-style algorithms |

The amount of unacknowledged data the sender can maintain is typically bounded by the smaller of `cwnd` and `rwnd`:

\[
\text{FlightSize} \leq \min(\text{cwnd},\text{rwnd})
\]

`rwnd` protects the receiver from buffer overflow; `cwnd` protects the network from excessive traffic. A connection can be limited by either window or both. If `rwnd` is small, raising `cwnd` will not increase throughput. If `cwnd` is small due to congestion, plenty of free buffer space at the receiver will not allow the sender to exceed the network limit.

`ssthresh` is internal state on the sender, not a field advertised in the TCP header. Nor is it the receive buffer size. In classic TCP Reno algorithms, `ssthresh` is typically updated when congestion is detected so subsequent growth is more cautious.

## 3. Slow Start Transitions to Congestion Avoidance

When starting a connection or restarting after certain loss events, TCP typically uses **slow start** to probe available capacity. In slow start, `cwnd` grows quickly with received ACKs. When the window nearly doubles each RTT, the probing rate exhibits exponential growth in the ideal model.

Once `cwnd` reaches or exceeds `ssthresh`, the algorithm transitions to congestion avoidance. Instead of continuing rapid expansion, the sender grows `cwnd` more slowly—roughly one MSS per RTT in classic TCP Reno when the window is fully utilized and ACKs arrive steadily.

```mermaid
stateDiagram-v2
    [*] --> SlowStart: Connection starts
    SlowStart --> CongestionAvoidance: cwnd reaches ssthresh
    CongestionAvoidance --> FastRecovery: Loss detected via duplicate ACKs
    FastRecovery --> CongestionAvoidance: Recovery per algorithm
    SlowStart --> SlowStart: Timeout / cwnd reduced to initial level
    CongestionAvoidance --> SlowStart: Timeout / cwnd sharply reduced
```

This diagram outlines a generalized Reno-style algorithm. Exact states and recovery mechanics vary by TCP version, congestion signal type, and the algorithm used by the operating system.

## 4. What Is AIMD?

AIMD combines two rules:

- **Additive Increase (AI):** when no congestion signal is observed, increase `cwnd` by a roughly fixed additive amount per RTT.
- **Multiplicative Decrease (MD):** when congestion is detected, multiply `cwnd` by a factor less than 1 to reduce load quickly.

In classic TCP Reno, a standard description is increasing by roughly one MSS per RTT and cutting the window by roughly half upon detecting loss via fast retransmit. The reduction factor `β = 0.5` is a classic example of AIMD, not a mandatory rule for every modern TCP algorithm.

The principle can be expressed in simplified form:

\[
\text{If no congestion signal: } cwnd \leftarrow cwnd + \alpha
\]

\[
\text{If congestion detected: } cwnd \leftarrow \beta \cdot cwnd,
\quad 0 < \beta < 1
\]

In the classic AIMD model, `α` is the additive increment over an interval, typically normalized to roughly one MSS per RTT; `β` is the decrease factor. TCP Reno typically uses a reduction of roughly half when reacting to certain loss events. Other algorithms may use different growth/reduction functions.

## 5. Additive Increase: Growing in Small Steps

In Reno-style congestion avoidance, TCP uses ACKs to adjust `cwnd`. One per-ACK description increases the window by approximately:

\[
\Delta cwnd \approx \frac{MSS^2}{cwnd}
\]

When a full window of data is acknowledged over one RTT, the sum of these small increments equals roughly one MSS. As a result, `cwnd` grows linearly over time rather than doubling as in slow start.

For example, assuming an MSS of 1,000 bytes and a window at 10 MSS, TCP Reno can increase the window by a total of roughly 1 MSS over one RTT. If ACKs arrive steadily and the path signals no congestion, the window can progress from 10 MSS to about 11 MSS after one RTT.

Actual growth speed depends on ACK count, ACK aggregation, delayed ACKs, whether the application keeps the pipe full, and algorithmic details. Thus, "one MSS per RTT" is a helpful explanatory model for Reno, not a guarantee that every connection grows by that exact amount in every interval.

## 6. Multiplicative Decrease: Proportional Reduction Under Congestion

When TCP detects a congestion signal, the sender reduces `cwnd` to decrease the volume of data pushed into the network. In classic TCP Reno, if segment loss is detected via three duplicate ACKs (*triple duplicate ACK*), the sender performs fast retransmit and lowers `ssthresh`, typically to roughly half of `FlightSize` while respecting the specified minimum. The window is adjusted through fast recovery before returning to congestion avoidance.

Illustrative example with `cwnd = 16 MSS` and reduction factor `β = 0.5`:

\[
16\ MSS \times 0.5 = 8\ MSS
\]

After shrinking, TCP resumes growing in small steps if ACKs continue arriving without new congestion signals. This gives queues room to drain, reducing the likelihood of ongoing packet loss.

**Timeout** is generally a more severe signal than triple duplicate ACKs because the sender received no advancing ACK within the timeout window. In TCP Reno, a timeout typically lowers `ssthresh` based on `FlightSize` and resets `cwnd` to the initial window to restart slow start. Exact details depend on the algorithm and implementation.

## 7. AIMD Produces Linear Growth and Sharp Drops

Plotting `cwnd` over time, classic AIMD forms a sawtooth pattern: the window climbs steadily while the network is stable, drops sharply on a congestion signal, and then climbs again.

```text
cwnd
  |
16|                    /|                  /|
14|                 /  |               /  |
12|              /     |            /     |
10|           /        |         /        |
 8|        /           |      /           |
 6|     /              |   /              |
 4|  /                 | /                 |
  +-------------------+--------------------+----> time
                 packet loss          packet loss
```

This diagram illustrates the principle, not a real-world measurement graph. The window rises linearly in congestion avoidance, then drops proportionally after a congestion signal. In real networks, RTT, ACKs, application behavior, and the active algorithm can make the curve irregular.

## 8. Step-by-Step Example with AIMD

Suppose a TCP Reno flow has an MSS of 1,000 bytes, is in congestion avoidance, and starts at `cwnd = 8 MSS`. The network signals no congestion over the next several RTTs:

| Hypothetical RTT | Starting `cwnd` | Change during RTT | Ending `cwnd` |
|---:|---:|---:|---:|
| 1 | 8 MSS | +1 MSS | 9 MSS |
| 2 | 9 MSS | +1 MSS | 10 MSS |
| 3 | 10 MSS | +1 MSS | 11 MSS |
| 4 | 11 MSS | +1 MSS | 12 MSS |
| 5 | 12 MSS | +1 MSS | 13 MSS |

Suppose the sender then detects packet loss via fast retransmit and applies a 0.5 reduction factor. Under the simple model, the target window drops from roughly 13 MSS to about 6.5 MSS; rounding and fast recovery state depend on the algorithm. After recovery, TCP continues growing gradually in congestion avoidance.

This example assumes a steady ACK clock, no `rwnd` constraint, and an application that always has data to send. If the application sends small bursts and pauses, `cwnd` may not be fully utilized and observed growth will differ.

## 9. Why AIMD Can Help Flows Share Fairly

AIMD has two useful properties when multiple flows share a link:

- Additive increase gives lower-rate flows an opportunity to ramp up gradually when capacity is available.
- Multiplicative decrease causes flows consuming more capacity to shed a larger absolute amount when the same reduction ratio is applied.

In an idealized model where flows have comparable RTTs and receive congestion signals together, AIMD tends to converge toward a relatively fair share of capacity. This is an intuition about fairness and convergence, not a guarantee that all Internet flows achieve equal throughput.

Different RTTs, different bottlenecks, intermittent application traffic, differing congestion control algorithms, and queueing policies can skew real-world sharing substantially. A flow with a shorter RTT can receive ACKs faster and grow its window faster over wall-clock time in some models.

## 10. Congestion Signals: Packet Loss and ECN

TCP needs signals to know when to reduce `cwnd`. Two commonly cited signal types are packet loss and ECN.

### Packet Loss

Segment loss can be inferred from duplicate ACKs or retransmission timeouts:

- **Three duplicate ACKs in classic TCP Reno:** suggests one segment was lost while subsequent segments still arrived. TCP can fast retransmit the missing segment and enter fast recovery.
- **Retransmission timeout:** no advancing ACK arrived within the wait period. TCP retransmits data and generally cuts its rate more sharply than in fast recovery.

Packet loss is used as a congestion signal in traditional TCP, though not every loss comes from full network queues. Link errors or wireless interference can also drop segments. TCP algorithms may react to packet loss per their rules regardless of the underlying physical cause.

### Explicit Congestion Notification (ECN)

ECN lets network devices signal congestion by marking packets instead of dropping them. When both TCP endpoints and the path support it, a router can set the CE (*Congestion Experienced*) mark in the IP header's ECN field. The receiver echoes that signal back to the sender via the ECE flag in a TCP ACK. The sender reduces its congestion window and transmits a segment with the CWR flag to confirm it reacted.

```mermaid
sequenceDiagram
    participant S as TCP Sender
    participant R as Router
    participant D as TCP Receiver
    S->>R: ECN-capable IP packet
    Note over R: Queue shows signs of congestion
    R->>D: Packet marked CE
    D-->>S: TCP ACK with ECE
    Note over S: Reduce cwnd per algorithm
    S->>D: Segment with CWR
```

ECN does not eliminate all possibility of packet loss and does not replace congestion control. It adds an early signal allowing the sender to react before the queue has to drop packets. Exact negotiation and response details depend on the TCP stack and congestion control algorithm.

## 11. AIMD Is Not the Only Modern TCP Algorithm

AIMD is the foundational model for understanding TCP congestion avoidance, particularly classic TCP Reno. Modern algorithms may adjust the window using other functions, leverage bandwidth and RTT estimates, or model delay rather than simply adding one MSS per RTT.

| Algorithm | High-level idea | Notes when compared to classic AIMD |
|---|---|---|
| TCP Reno | Linear growth in congestion avoidance; reduces window on loss detection | Classic example for learning AIMD |
| CUBIC | Grows window via a cubic function based on time since last congestion event | Does not grow linearly at exactly one MSS per RTT like Reno |
| BBR | Estimates bottleneck bandwidth and minimum RTT to pace sending rate and in-flight data | Model-based path control, not pure Reno AIMD |

Do not assume every operating system, kernel version, or application uses the exact same algorithm. On Linux, system tools can inspect the default and supported algorithms; permissions and configuration can affect results.

## 12. Observing Congestion Avoidance in Practice

### Using `ss` on Linux

```bash
# View detailed TCP info for sockets
ss -ti

# View the default congestion control algorithm
sysctl net.ipv4.tcp_congestion_control

# View congestion control algorithms supported by the kernel
sysctl net.ipv4.tcp_available_congestion_control
```

`ss -ti` can display metrics such as RTT, retransmissions, `cwnd`, `ssthresh`, and the algorithm depending on the kernel. It is a snapshot at query time; not every field appears on every system.

### Using Wireshark

Wireshark helps observe congestion-control-related signals:

- Sequence numbers and ACKs to track acknowledgment progress.
- Duplicate ACKs and retransmissions to spot signs of segment loss.
- RTT and inter-packet timing to observe latency changes.
- ECE/CWR flags and the IP header ECN field if the connection uses ECN.
- Advertised Window to separate flow control from congestion control.

Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.flags.ece == 1
tcp.flags.cwr == 1
ip.dsfield.ecn != 0
ipv6.tclass.ecn != 0
```

Filter field names can differ across Wireshark versions. Correlate packets in both directions whenever possible. A single-sided capture may miss ACKs or packets dropped on the return path.

### Controlled Throughput Testing with `iperf3`

`iperf3` can generate a test TCP stream to measure throughput between two hosts. Example:

```bash
# Receiver: start server
iperf3 -s

# Sender: run TCP test for 20 seconds
iperf3 -c 192.0.2.20 -t 20
```

Replace the example address with an authorized test host. This test generates real network load, so run it only in permitted environments and timeframes. Measured throughput is the combined outcome of many factors—`cwnd`, `rwnd`, RTT, MSS, application speed, CPU, and competing flows; a throughput number alone does not prove AIMD is functioning properly or improperly.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Congestion avoidance is all of congestion control | It is one phase in the congestion control algorithm, typically following slow start. |
| `cwnd` is the receive window advertised by the server | `cwnd` is maintained by the sender; `rwnd` is the advertised receive window. |
| `ssthresh` is the receive buffer capacity | It is the transition threshold between slow start and congestion avoidance in Reno-style algorithms. |
| AIMD doubles the window every RTT | Exponential doubling characterizes slow start; AIMD congestion avoidance grows additively and slower. |
| Every TCP algorithm cuts `cwnd` by exactly half | A 0.5 reduction factor is the classic Reno model; modern algorithms use different rules. |
| Every packet loss is caused by congestion | Link errors and interference can also drop packets; traditional TCP may still react to the loss. |
| Advancing ACKs mean the network has spare capacity | ACKs acknowledge data; `cwnd` decisions still depend on the algorithm and congestion signals. |
| ECN is a type of retransmission | ECN is a congestion marking signal that can enable load reduction without dropping packets. |

## 14. Self-Check

1. **`cwnd` grows by roughly one MSS per RTT in TCP Reno congestion avoidance.** This is additive increase; actual growth depends on ACKs and whether the flow keeps the pipe full.
2. **`cwnd = 16 MSS`, illustrative reduction factor 0.5.** After multiplicative decrease, the target window is roughly 8 MSS.
3. **`rwnd` is smaller than `cwnd`.** The sender is constrained by the receiver's capacity, even if the network has spare capacity.
4. **TCP receives three duplicate ACKs in the Reno model.** This can signal segment loss and trigger fast retransmit/fast recovery.
5. **TCP hits an RTO.** This signals no advancing ACK arrived within the wait window; Reno typically cuts `cwnd` more sharply and restarts slow start.
6. **ACK carries ECE after a packet was marked CE.** This is an ECN congestion signal; the sender reacts by slowing down and may set CWR.
7. **Wireshark shows many retransmissions.** This is evidence of loss or unobserved ACKs for some segments; correlate RTT, dual-sided captures, ECN, and network state before concluding the cause.

Congestion avoidance uses additive increase to probe remaining capacity and multiplicative decrease when the network signals congestion. AIMD explains TCP Reno's intuition: steady growth as ACKs advance, sharp reduction when loss is detected. When analyzing real systems, inspect `cwnd`, `rwnd`, `ssthresh`, RTT, retransmissions, and ECN together to determine whether the bottleneck comes from the network or from receiver capacity.