# Congestion Control, Slow Start, and Congestion Window Dynamics

TCP does not merely split data into segments and transmit them to the receiver. The sender must also regulate how much data it injects into the network to avoid overloading routers and links. This mechanism is called **congestion control**. TCP monitors network signals such as ACKs, lost segments, and ECN to adjust its **congestion window** (`cwnd`).

When starting a connection or after a period without enough information about path capacity, TCP normally uses **slow start** to ramp up in-flight data rapidly from an initial level. Once reaching a threshold or observing signs of congestion, the sender transitions to more cautious growth during **congestion avoidance**. Upon detecting data loss, TCP reduces its sending rate and performs recovery according to the algorithm in use.

This lesson belongs to the **TCP and UDP** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects TCP ACKs, retransmission, flow control, router queues, RTT, and bandwidth to explain how a TCP connection adapts to a network path. Understanding `cwnd` and congestion control phases helps analyze throughput, latency, packet loss, and the behavior of multiple flows sharing a network.

After this lesson, you can:

- Distinguish congestion control from flow control.
- Explain `cwnd`, `rwnd`, MSS, flight size, and the effective send window.
- Describe ACK clocking and how ACKs allow the sender to increase sendable data.
- Explain slow start, `ssthresh`, and congestion avoidance.
- Distinguish duplicate ACK, fast retransmit, fast recovery, and retransmission timeout.
- Describe how TCP reduces `cwnd` when congestion is detected.
- Compare the high-level behavior of Tahoe, Reno, NewReno, CUBIC, and BBR.
- Explain ECN and factors affecting throughput.
- Read examples of `cwnd` changes and diagnose TCP performance issues.

## 1. Why Does TCP Need Congestion Control?

A network path has finite capacity. Many machines can simultaneously send data through the same routers, switches, WAN links, or bottlenecks. If the total incoming data rate exceeds the rate a device can forward over a period of time, queues inside the network will grow.

When queues fill up, devices may drop packets. Even before packets are dropped, long queues increase latency. If senders keep increasing their rates despite these signs, many packets can be lost, require retransmission, and consume even more bandwidth.

### 1.1. Congestion and Congestion Collapse

**Congestion** occurs when the load injected into a part of the network exceeds that part's processing or forwarding capacity. Common consequences include:

- Router queues grow and RTT increases.
- Packets are dropped when queues are full.
- Senders retransmit lost segments.
- Retransmission packets consume even more network capacity.
- Useful throughput (goodput) can drop even as total transmitted packet volume rises.

In severe situations, a network can degrade into **congestion collapse**: most resources are spent on dropped or retransmitted packets while useful new data reaching destinations plunges.

### 1.2. Congestion Control Is an Adaptive Mechanism

A TCP sender does not know the exact available bandwidth of the entire path in advance. It must estimate network capacity from the feedback it receives. ACKs show that data reached the receiver; packet loss or ECN can indicate the network is experiencing heavy load.

Congestion control is therefore a feedback loop:

```mermaid
flowchart LR
    A["TCP sender<br/>cwnd governs data sent"] --> B["Network path<br/>router queues and links"]
    B --> C["TCP receiver<br/>ACK / ECN feedback"]
    C --> D["Sender updates cwnd"]
    D --> A
    B -. "packet loss / delay" .-> D
```

The goal is to utilize network capacity well while still reacting when the path shows signs of overload.

## 2. Congestion Control Differs from Flow Control

TCP has two mechanisms regulating the amount of data in flight on the network:

- **Flow control:** prevents the sender from transmitting faster than the receiver can accept and buffer data.
- **Congestion control:** prevents the sender from pushing too much data into the network relative to path capacity.

The two mechanisms address two different bottlenecks. A receiver may have plenty of free buffer space while routers along the path are congested. Conversely, the network may be very fast while the receiver has a small buffer or an application reading the socket slowly.

### 2.1. Receive Window (`rwnd`)

The receiver advertises a receive window in the TCP header to tell the sender how much additional data it can accept. `rwnd` depends on available receive buffer space and how the receiver manages received data not yet read by the application.

If the receiver advertises `rwnd = 0`, the sender must stop sending normal data and use persist/zero-window probing per TCP rules to check when the receiver reopens the window.

### 2.2. Congestion Window (`cwnd`)

`cwnd` is a limit maintained by the sender to control how much unacknowledged data can reside in the network. It reflects the sender's estimate of the load the path can sustain.

Unlike `rwnd`, `cwnd` is not advertised by the receiver. The sender updates it independently based on ACKs and congestion signals.

### 2.3. Effective Send Window

In the standard TCP model, the amount of unACKed data a sender can keep in flight is limited by both windows:

```text
effective send window = min(cwnd, rwnd)
```

The sender must also account for data already sent but not yet ACKed (*FlightSize*). If FlightSize equals the effective window, the sender must wait for ACKs or an event that expands the window before transmitting more data.

| Case | `cwnd` | `rwnd` | Governing Limit |
| --- | ---: | ---: | --- |
| Network limited | 32 MSS | 8 MSS | `rwnd` |
| Receiver limited | 8 MSS | 32 MSS | `cwnd` |
| Both large | 32 MSS | 48 MSS | `cwnd` |
| Both small | 4 MSS | 3 MSS | `rwnd` |

For example: if `cwnd` is 32 MSS but the receiver advertises only 8 MSS, the sender is not allowed to keep 32 MSS of unACKed data based solely on `cwnd`; `rwnd` limits what the receiver can accept.

## 3. Key Quantities to Know

### 3.1. MSS — Maximum Segment Size

**MSS** is the maximum TCP payload data in one segment based on the value negotiated by both endpoints and path constraints. MSS excludes TCP and IP headers. MSS is typically advertised in SYN; the appropriate value depends on MTU and associated headers.

In examples, we use MSS units for readability. When converting to bytes, assuming MSS equals 1,460 bytes is merely to illustrate a TCP/IPv4 connection over 1,500-byte Ethernet MTU without extra IP/TCP options.

### 3.2. FlightSize

**FlightSize** is the amount of data sent but not yet acknowledged. This is the actual outstanding bytes as counted by TCP, not the total application buffer size.

`cwnd` is a limit; FlightSize is the amount of data currently using that limit. The two values can differ if the sender lacks sufficient application data, is constrained by `rwnd`, or has no segments ready to send.

### 3.3. RTT and Bandwidth-Delay Product

**RTT (Round-Trip Time)** is the time for a signal to travel from sender to receiver and for the response to return to the sender. To keep a path busy, the sender needs enough data in flight.

**Bandwidth-delay product (BDP)** approximates the amount of data that can be in transit on the path during one RTT:

$$
BDP = Bandwidth \times RTT
$$

For example, a 100 Mbit/s path with a 40 ms RTT:

$$
BDP = 100\times 10^6 \times 0.04 / 8
     = 500,000\text{ bytes}
$$

To fill the path under ideal conditions, the send window may need roughly 500 KB of in-flight data. If `cwnd` is too small relative to BDP, the sender cannot supply enough data to utilize the bandwidth.

### 3.4. ACK Clocking

When the receiver receives segments and sends ACKs, returning ACKs signal to the sender that some data has left the network and the window can be reused. The sender uses the pace of ACKs (*ACK clocking*) to regulate emitting new data.

ACK clocking does not mean each ACK always corresponds to exactly one segment: delayed ACKs, ACK aggregation, SACK, retransmissions, and other mechanisms can alter ACK pacing. Thus, the "one ACK opens space for one segment" model is only a basic explanation.

## 4. `cwnd` Adapts to Network Feedback

The sender adjusts `cwnd` according to connection state. Conceptually:

- When receiving ACKs without signs of congestion, the sender can increase `cwnd`.
- When detecting data loss or receiving an ECN signal, the sender reduces its sending level according to the algorithm.
- When a retransmission timeout (RTO) expires, the sender treats this as a strong signal of possible congestion and typically slows down substantially.

`cwnd` is usually tracked in bytes, though documentation and diagrams often express it in MSS for readability. Initial values and exact algorithms depend on the RFC, operating system, configuration, and active congestion-control algorithm.

### 4.1. Slow Start Threshold (`ssthresh`)

`ssthresh` is the threshold used in classic Reno-style TCP algorithms to separate the slow start phase from congestion avoidance:

- When `cwnd` is below `ssthresh`, the sender grows via slow start.
- When `cwnd` reaches or exceeds the threshold, the sender transitions to congestion avoidance.

`ssthresh` is not a router's physical capacity or a global network constant. It is sender state updated on congestion events per algorithm rules.

### 4.2. Congestion Signals

TCP can recognize congestion via:

- **Duplicate ACK:** the receiver keeps ACKing the same next expected byte, often because a segment before later arrivals is missing.
- **Retransmission timeout:** the sender receives no needed ACK within the timeout interval.
- **ECN:** the network marks packets to signal congestion instead of relying solely on drops, if both endpoints and the path support ECN.
- **Increasing RTT:** may reflect queuing delay, though an RTT increase alone is not necessarily a loss event signal in every algorithm.

Packet loss is not always caused by congestion; link errors or other faults can also cause drops. Still, many traditional TCP algorithms use loss as a congestion signal because it is a common and end-to-end observable indicator.

## 5. Slow Start

When a new TCP connection starts, the sender does not yet know the path's available capacity. Sending a large burst immediately can grow queues or cause drops. Increasing too slowly wastes many RTTs before utilizing available bandwidth.

**Slow start** solves this by starting from an initial `cwnd` and ramping up rapidly via ACKs. The name "slow start" can be misleading: the window grows roughly exponentially per RTT, faster than the congestion avoidance phase.

### 5.1. Basic Growth Rule

In a simple model, each ACK confirming a new segment can increase `cwnd` by about one MSS during slow start. Actual total growth depends on newly ACKed bytes and the TCP stack's update rules; delayed ACKs can confirm multiple segments in one ACK. If the sender receives ACKs for all segments sent in one RTT, `cwnd` can roughly double after each RTT.

```text
Start of RTT    End of RTT (approx.)
  1 MSS    ->    2 MSS
  2 MSS    ->    4 MSS
  4 MSS    ->    8 MSS
  8 MSS    ->   16 MSS
 16 MSS    ->   32 MSS
```

This is an idealized model with steady ACKs and no packet loss. Delayed ACKs, ACK compression, receiver limits, pacing, application-limited sending, and implementation details can make actual growth differ.

### 5.2. Example of Growth per ACK

Suppose `cwnd = 4 MSS` and the sender transmits four segments. If the receiver ACKs the new segments one by one, in the basic model:

| Event | Approximate `cwnd` |
| --- | ---: |
| Before sending | 4 MSS |
| Receive 1st new ACK | 5 MSS |
| Receive 2nd new ACK | 6 MSS |
| Receive 3rd new ACK | 7 MSS |
| Receive 4th new ACK | 8 MSS |

Thus, after one RTT with four individual ACKs, the window grows from 4 to roughly 8 MSS.

### 5.3. When Does Slow Start End?

Slow start typically ends when:

- `cwnd` reaches `ssthresh`, after which the sender switches to congestion avoidance.
- The sender detects packet loss or another congestion event and must reduce the window / recover.
- The receive window or application data supply limits sending, preventing the window from continuing to grow with ACK pacing.

Slow start does not necessarily run until the network drops a packet. If the sender hits `ssthresh` first, it transitions to the more cautious growth phase.

### 5.4. Initial Window

The initial window (IW) is the `cwnd` value when initializing a connection or starting transmission per corresponding rules. Specific values have evolved across RFCs and implementations; many modern systems use larger initial windows than older TCP stacks.

Do not memorize a single value as a universal rule for all TCP stacks. In real analysis, know the operating system, version, configuration, and congestion control algorithm.

## 6. Congestion Avoidance — Cautious Growth

Once `cwnd` is sufficiently large or reaches `ssthresh`, doubling every RTT can ramp load up too aggressively. **Congestion avoidance** normally grows `cwnd` roughly linearly: about one MSS per RTT in the classic AIMD model.

### 6.1. Additive Increase

In classic TCP Reno, one way to describe the approximate update per new ACK is:

```text
cwnd = cwnd + MSS * MSS / cwnd
```

If roughly `cwnd / MSS` ACKs arrive in one RTT, the total increase is approximately one MSS per RTT.

Example:

| Start of RTT | Approx. End of RTT |
| ---: | ---: |
| 10 MSS | 11 MSS |
| 11 MSS | 12 MSS |
| 12 MSS | 13 MSS |
| 13 MSS | 14 MSS |

This is linear growth rather than doubling. Modern algorithms may use different rules; this formula describes Reno-style AIMD.

### 6.2. Multiplicative Decrease

Upon detecting congestion, classic Reno shrinks the window multiplicatively. A classic rule is:

```text
ssthresh = max(FlightSize / 2, 2 * MSS)
```

FlightSize is the outstanding data at the moment congestion is detected. The minimum threshold of 2 MSS in Reno avoids setting the threshold too small; exact details and variants depend on the TCP specification applied.

```text
Before loss:  cwnd ≈ 20 MSS
After drop:   ssthresh ≈ 10 MSS
```

After recovering from loss, the sender normally continues in congestion avoidance around the reduced window level rather than resuming exponential growth.

### 6.3. AIMD

**AIMD (Additive Increase, Multiplicative Decrease)** combines:

- Gradual increase when the network appears able to handle more load.
- Proportional decrease when signs of congestion are detected.

This adjustment yields a relatively stable feedback mechanism and promotes fair sharing under certain conditions. Actual fairness also depends on RTT, algorithms, bottlenecks, number of flows, and network policies.

## 7. Packet Loss: Duplicate ACKs and Retransmission Timeout

TCP must distinguish early packet loss from delayed ACKs or paths with fluctuating RTT. Two common signals are duplicate ACKs and RTO.

### 7.1. Duplicate ACK

The receiver normally ACKs the next expected byte. If it receives a segment with a higher sequence number while an earlier segment is missing, it can resend an ACK for the same expected byte.

Example:

```text
Sender transmits: [1] [2] [3] [4] [5]
Receiver gets:    [1] [2] [4] [5]

Receiver ACKs:
  ACK 2
  ACK 2  (duplicate)
  ACK 2  (duplicate)
```

Repeated ACKs inform the sender that the receiver received later data yet is still missing the segment starting at byte 2. Duplicate ACKs do not always prove a segment was lost; network reordering can also produce duplicate ACKs.

### 7.2. Fast Retransmit

In classic TCP Reno, when the sender receives three consecutive duplicate ACKs meeting the algorithm's conditions, it infers a segment was lost and retransmits that segment without waiting for RTO. This mechanism is called **fast retransmit**.

The three-duplicate-ACK threshold is Reno's classic rule, not the only way all modern algorithms detect loss. SACK, RACK, and other algorithms can use extra block info or timestamps to identify lost segments.

### 7.3. Retransmission Timeout (RTO)

If the sender does not receive the needed ACK before the retransmission timer expires, it executes a retransmission timeout. RTO is usually a more severe signal than duplicate ACKs because the sender saw no forward progress within the expected waiting period.

TCP estimates RTT and RTT variation to compute RTO; RTO is not a constant shared by all connections. When a timeout occurs, the sender retransmits the required data and reduces its sending rate according to the algorithm.

### 7.4. Fast Recovery

Fast recovery lets the sender continue transmitting at a reduced rate after fast retransmit rather than dropping all the way back to initial startup in every case. Handling depends on the TCP variant:

- Tahoe generally resets `cwnd` to the initial window after loss.
- Reno uses fast recovery to keep some data in flight and then sets `cwnd` to `ssthresh` when the recovery ACK arrives.
- NewReno improves handling multiple lost segments within one window via partial ACKs.

Exact details are compared in the next section. Remember that fast retransmit detects and resends lost data; fast recovery adjusts window state during the recovery phase.

## 8. Tahoe, Reno, and NewReno

Tahoe, Reno, and NewReno are classic TCP congestion control variants that are useful for understanding how `cwnd` evolves during loss. Modern operating systems may use other algorithms; do not assume every TCP connection today runs Reno.

### 8.1. TCP Tahoe

Tahoe combines slow start, congestion avoidance, and fast retransmit. When loss is detected via duplicate ACKs or RTO, Tahoe:

1. Sets `ssthresh` using the reduction rule, typically max(FlightSize / 2, 2 MSS) in classic Reno-like models.
2. Resets `cwnd` to a low restart level. In the classic Tahoe model this is usually 1 MSS; specific initial window rules depend on specification and implementation.
3. Retransmits the lost data.
4. Runs slow start again until reaching `ssthresh`, then switches to congestion avoidance.

Tahoe reacts conservatively, but returning to slow start even after fast retransmit can reduce throughput substantially.

### 8.2. TCP Reno

Reno adds fast recovery for the fast retransmit case:

1. Upon receiving enough duplicate ACKs per Reno rules, retransmit the lost segment.
2. Set `ssthresh` per the reduction rule, typically max(FlightSize / 2, 2 MSS).
3. Temporarily set `cwnd` to `ssthresh + 3 MSS` to reflect the three duplicate ACKs; each additional duplicate ACK can inflate `cwnd` by one more MSS in classic fast recovery.
4. When a new ACK arrives confirming the retransmitted data, exit fast recovery and set `cwnd` to `ssthresh`.

If an RTO occurs, Reno still cuts back sharply and typically returns to slow start. Classic Reno handles one loss per window well, but can recover inefficiently when multiple segments in the same window are lost.

### 8.3. NewReno

NewReno improves fast recovery when multiple segments are lost within the same window. It uses **partial ACKs** to recognize that more lost data remains to be retransmitted, continuing recovery without exiting fast recovery prematurely after the first ACK that confirms only part of the data.

### 8.4. High-Level Comparison

| Characteristic | Tahoe | Reno | NewReno |
| --- | --- | --- | --- |
| Slow start | Yes | Yes | Yes |
| Congestion avoidance | Yes | Yes | Yes |
| Fast retransmit | Yes | Yes | Yes |
| Fast recovery | No (not Reno-style) | Yes | Yes, handles partial ACKs better |
| Multiple losses in one window | Often restarts slow start | May recover suboptimally | Improved via partial ACKs |

The descriptions above are textbook models. Real-world behavior also depends on SACK, RTO, ECN, implementation, and the selected congestion control algorithm.

## 9. SACK and Loss Detection Mechanisms

Normal TCP ACKs confirm contiguous bytes received in order. When later segments arrive while an intermediate piece is missing, cumulative ACKs cannot yet confirm the data beyond the gap.

**SACK (Selective Acknowledgment)** allows the receiver to report blocks of data received beyond the contiguous region, letting the sender know more precisely which parts arrived and which remain missing.

### 9.1. Why Is SACK Useful?

For example, the receiver has received bytes:

```text
Contiguously received:  0 - 999
Missing:                1000 - 1999
Also received:          2000 - 2999
Also received:          4000 - 4999
```

Cumulative ACK may still only confirm up to byte 1000, yet SACK can report that blocks 2000–2999 and 4000–4999 arrived. The sender avoids retransmitting data that already arrived and focuses on missing regions.

### 9.2. SACK Does Not Replace Congestion Control

SACK makes loss detection and recovery more efficient, yet the sender must still slow down when loss indicates congestion. SACK supplies information about data reception state; the congestion-control algorithm decides how to adjust `cwnd`.

### 9.3. RACK and Time-Based Loss Detection

**RACK (Recent ACKnowledgment)** is a modern loss detection mechanism based on when segments are acknowledged. It can detect a lost segment when later-sent segments are ACKed and a sufficient reordering time interval has elapsed, rather than relying solely on a fixed number of duplicate ACKs.

RACK is a loss detection mechanism; it works alongside recovery and congestion control in the TCP stack. Do not equate RACK with a `cwnd` control algorithm.

## 10. ECN — Signaling Congestion Without Dropping Packets

**Explicit Congestion Notification (ECN)** allows network devices to mark packets when queue congestion develops instead of having to drop packets to notify the sender. For ECN to work, both TCP endpoints and intermediate devices along the path must support it and must not strip or corrupt ECN fields.

### 10.1. High-Level Flow

1. Both TCP endpoints negotiate ECN support during the handshake.
2. An ECN-capable router marks packets with the Congestion Experienced (CE) state when its queue reaches congestion conditions.
3. The receiver echoes the CE mark via the ECE flag in TCP ACKs.
4. The sender reduces its rate/`cwnd` per the algorithm and sends a CWR signal to indicate it has reacted to the congestion notification.

ECN can signal congestion before packets are dropped, thereby reducing retransmissions. ECE/CWR flags and ECN state are managed per TCP rules; the receiver may continue echoing ECE until the sender signals CWR. ECN does not eliminate the need for congestion control and does not guarantee every network has ECN enabled.

### 10.2. ECN and Loss-Based Congestion Control

Loss-based algorithms typically use packet loss as the primary signal to reduce `cwnd`. ECN provides an additional congestion signal without drops. The specific algorithm determines the reduction amount and how to avoid reacting multiple times to the same congestion episode.

## 11. Modern Algorithms: CUBIC and BBR

TCP congestion control has evolved beyond the classic Reno model. Different algorithms use different models to ramp up speed and respond to congestion.

### 11.1. CUBIC

**CUBIC** is a loss-based algorithm designed to perform well on high-speed, high-RTT paths. Instead of simple linear growth like Reno, CUBIC adjusts the window according to a cubic function of the time elapsed since the last congestion event.

Idea:

- After loss, reduce the window by the algorithm's multiplicative factor.
- Grow quickly while still far below the pre-loss window size.
- Grow more slowly as it nears the pre-loss level to probe stably.
- Continue growing past the old level in a controlled manner if the network still has capacity.

CUBIC is widely used in many Linux systems, though the default algorithm can vary by OS, configuration, and environment.

### 11.2. BBR

**BBR (Bottleneck Bandwidth and Round-trip propagation time)** builds an estimation model of bottleneck bandwidth and minimum propagation RTT to regulate sending rate and in-flight data.

BBR does not merely grow/shrink `cwnd` based on loss like Reno/CUBIC. It estimates:

- Bottleneck bandwidth (BtlBw): useful delivery rate at the bottleneck.
- Round-trip propagation time (RTprop): baseline RTT when queuing delay is low.

From this model, BBR adjusts pacing rate and in-flight data to utilize the path without persistently keeping large queues filled. Different BBR versions have different mechanisms and traits; do not treat all BBR implementations as identical.

### 11.3. Comparing the Models

| Algorithm | Primary Signal / Model | High-Level Adjustment |
| --- | --- | --- |
| Reno | Loss, ACK clocking | AIMD, linear increase and multiplicative decrease |
| CUBIC | Loss and time since congestion event | Window grows via a cubic function |
| BBR | Estimated bottleneck bandwidth and propagation RTT | Adjusts pacing rate and in-flight data via model |

There is no single best algorithm for every network. Effectiveness depends on RTT, loss, queue management, competing flows, pacing, ECN, and latency/throughput goals.

## 12. Throughput, RTT, and Fairness

### 12.1. Window and Throughput

When the sender always has data, the receive window is sufficiently large, and no other bottlenecks apply, throughput can be approximated by:

$$
Throughput \approx \frac{cwnd}{RTT}
$$

If `cwnd` is in bytes and RTT is in seconds, the result is in bytes per second. For example, `cwnd = 500 KB`, RTT = 50 ms:

$$
Throughput \approx 500,000 / 0.05
               = 10,000,000\text{ bytes/s}
$$

That is roughly 10 MB/s in decimal units, assuming no other limits. This is an estimate, not a guaranteed application throughput; header overhead, ACKs, loss, pacing, receive windows, and CPU limits all affect the result.

### 12.2. Fairness Among Flows

When multiple TCP flows share the same bottleneck, each flow adjusts its `cwnd` based on the signals it observes. Reno-style AIMD exhibits certain fairness properties under idealized assumptions, yet in practice:

- Flows with lower RTT can grow their windows faster over time.
- Different algorithms may compete unevenly.
- An application opening multiple connections can claim more resources than an application opening one connection.
- Queue management and pacing affect latency and sharing proportions.

Fairness is not solely dividing bytes/second equally. You may need to consider fairness per user, application, tenant, or service priority.

### 12.3. Bufferbloat

**Bufferbloat** is the phenomenon where network buffers are overly large and hold packets too long, inflating RTT even before packet loss occurs. Loss-based senders may keep increasing `cwnd` when they see no loss, prolonging queuing delay.

Active Queue Management (AQM) such as CoDel or PIE and ECN can help control queue delay by intentionally marking or dropping packets as queues start growing too long. Sender congestion control and network queue management complement each other.

## 13. Example Tracing `cwnd` Over Multiple RTTs

Suppose a connection uses Reno-style slow start and congestion avoidance, with illustrative values:

- Initial `cwnd = 4 MSS`.
- `ssthresh = 16 MSS`.
- No receiver-window limit.
- ACKs arrive steadily and each new segment is ACKed individually.

| RTT | Start-of-RTT `cwnd` | Phase | Approx. End-of-RTT `cwnd` |
| ---: | ---: | --- | ---: |
| 1 | 4 MSS | Slow start | 8 MSS |
| 2 | 8 MSS | Slow start | 16 MSS |
| 3 | 16 MSS | Congestion avoidance | 17 MSS |
| 4 | 17 MSS | Congestion avoidance | 18 MSS |

Suppose after RTT 4 the sender detects loss while FlightSize is around 18 MSS. Under the simple Reno model, the new `ssthresh` is approximately 9 MSS. The sender retransmits the lost data and passes through fast recovery; once recovery finishes, `cwnd` returns to the `ssthresh` region per Reno rules.

```text
cwnd (MSS)
 18 |                         *
 16 |              *
 14 |
 12 |
 10 |                           loss -> drop
  8 |       *
  4 | *
    +-------------------------------- RTT
      1      2      3      4
```

The chart only illustrates the trend. In real connections, ACKs may arrive in bursts, and delayed ACKs, multi-segment losses, RTOs, or ECN can alter the curve substantially.

### 13.1. Computing the Window in Bytes

If the illustrative MSS is 1,460 bytes:

- 4 MSS = 5,840 bytes.
- 8 MSS = 11,680 bytes.
- 16 MSS = 23,360 bytes.
- 18 MSS = 26,280 bytes.

If RTT is 40 ms and `cwnd` is 16 MSS:

$$
cwnd = 16 \times 1,460 = 23,360\text{ bytes}
$$

$$
Throughput \approx 23,360 / 0.04
               = 584,000\text{ bytes/s}
$$

This estimate holds only under the stated assumptions and when not constrained by `rwnd`, the application, pacing, or actual path bandwidth.

## 14. Reading Congestion Control Clues in Practice

When a connection is slow, do not assume the cause is a small `cwnd`. Check whether the sender is constrained by congestion window, receive window, application data, RTT, loss, or CPU.

### 14.1. Common Observations

| Observation | Possibilities to Check |
| --- | --- |
| Small `cwnd`, frequent retransmissions | Loss, RTO, congestion event, or faulty link |
| Small `rwnd` / zero window | Receiver buffer full or receiving app reading slowly |
| RTT rises without loss | Queuing delay, bufferbloat, or path change |
| Low throughput, both `cwnd` and `rwnd` large | Sender application-limited, CPU-limited, or another bottleneck |
| Many duplicate ACKs | Lost segment or packet reordering |
| Repeated RTOs | ACKs not returning in time, heavy loss, or unstable RTT estimation/path |
| Rising ECN markings | Routers signaling congestion before necessarily dropping packets |

### 14.2. Observation Tools

On Linux, you can use:

```bash
# View TCP sockets and overall timer/window info
ss -ti

# View system-wide TCP statistics
nstat -az

# Capture packets to inspect ACKs, retransmissions, and ECN
tcpdump -i eth0 -nn 'tcp'
```

Available output and fields depend on the kernel, iproute2, permissions, and configuration. Packet captures can be affected by offloads; verify the capture point before drawing conclusions about segment sizes or checksums.

### 14.3. Analysis Procedure

1. Identify sender, receiver, RTT, and network path.
2. Check `cwnd`, `rwnd`, and in-flight data if tools report them.
3. Check retransmissions, duplicate ACKs, RTOs, and SACKs.
4. Check whether RTT is rising due to queuing delay.
5. Inspect ECN, interface packet loss, and network device statistics.
6. Verify whether the application supplies data continuously or is application-limited.
7. Compare results across different times and loads.

A single measurement is insufficient to pinpoint root cause. Combine TCP statistics, packet captures, application metrics, and network device metrics.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Congestion control and flow control are the same." | Congestion control protects the network; flow control protects the receiver's reception capacity. |
| "`cwnd` is sent back by the receiver." | The receiver advertises `rwnd`; the sender maintains `cwnd` itself. |
| "Slow start grows slowly byte by byte." | In the basic model, `cwnd` roughly doubles each RTT when ACKs arrive steadily. |
| "Slow start always runs until packet loss." | It can stop upon reaching `ssthresh` or due to other conditions/limits. |
| "Congestion avoidance continues doubling each RTT." | Classic Reno increases by roughly one MSS per RTT under AIMD. |
| "Three duplicate ACKs always mean a packet was lost." | It could be reordering; three duplicate ACKs is Reno's classic loss-detection rule. |
| "Fast retransmit and fast recovery are the same." | Fast retransmit resends the suspected lost segment; fast recovery adjusts the window during the recovery phase. |
| "All modern TCP uses Reno." | CUBIC, BBR, and other algorithms may be configured or used by default depending on the system. |
| "ECN eliminates packet loss completely." | ECN can signal congestion via markings, but cannot prevent every cause of packet loss. |
| "`cwnd / RTT` always equals application throughput." | It is an estimate assuming no other bottlenecks dominate; overhead, `rwnd`, pacing, and application behavior affect results. |
| "SACK automatically reduces `cwnd`." | SACK reports received blocks; the congestion-control algorithm decides how to adjust `cwnd`. |

## 16. Self-Check Questions

**Question 1.** What problem does congestion control solve?

**Answer:** Regulating how much data a sender injects into the network to avoid overloading links and router queues.

**Question 2.** Distinguish `cwnd` and `rwnd`.

**Answer:** `cwnd` is a sender-side limit based on congestion estimates; `rwnd` is the window advertised by the receiver to protect its data reception capacity.

**Question 3.** If `cwnd = 20 MSS` and `rwnd = 8 MSS`, which value limits the effective send window?

**Answer:** `min(cwnd, rwnd) = 8 MSS`, so the receive window is the limiting factor.

**Question 4.** Why can slow start roughly double `cwnd` after each RTT?

**Answer:** In the basic model, each ACK for a new segment increases `cwnd` by roughly one MSS; one RTT yields roughly one ACK per segment in flight.

**Question 5.** What is the role of `ssthresh`?

**Answer:** It is the threshold for transitioning from slow start to congestion avoidance in classic Reno-style algorithms.

**Question 6.** What does AIMD stand for?

**Answer:** Additive Increase, Multiplicative Decrease: growing gradually when no congestion is observed and decreasing multiplicatively when congestion is detected.

**Question 7.** How does fast retransmit differ from RTO?

**Answer:** Fast retransmit typically relies on duplicate ACKs to resend early; RTO occurs when a timer expires before the needed ACK arrives.

**Question 8.** How does SACK help the sender?

**Answer:** It reveals which data blocks beyond the contiguous ACK prefix were received, letting the sender retransmit only the missing portions.

**Question 9.** How does ECN signal congestion?

**Answer:** Network devices mark packets; the receiver echoes that mark so the sender can slow down without necessarily dropping packets.

**Question 10.** Why is `cwnd / RTT` only an estimate of throughput?

**Answer:** Because the sender is also constrained by `rwnd`, application data supply, pacing, loss, protocol overhead, CPU, and actual bandwidth.

## Key Takeaways

TCP congestion control regulates how much unACKed data may reside in the network through `cwnd`. Simultaneously, the sender must obey `rwnd` advertised by the receiver; the effective send window is bounded by the smaller of the two windows. ACKs provide pacing feedback, while duplicate ACKs, RTOs, and ECN provide signals about network state.

Slow start ramps `cwnd` rapidly via ACKs, roughly doubling each RTT in an idealized model. Upon reaching `ssthresh`, Reno-style congestion avoidance grows linearly at roughly one MSS per RTT. When loss is detected, the sender retransmits and reduces its window; Tahoe, Reno, and NewReno differ in fast recovery. SACK helps identify received data ranges, ECN signals congestion via markings, and CUBIC and BBR use different modern control models. When analyzing throughput, examine `cwnd`, `rwnd`, RTT, BDP, loss, queuing delay, and application data supply together.
