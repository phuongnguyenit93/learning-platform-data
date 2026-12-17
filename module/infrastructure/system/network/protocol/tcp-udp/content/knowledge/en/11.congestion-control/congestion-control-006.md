# TCP Tahoe, Reno, and NewReno

TCP must regulate its sending rate to utilize link capacity while avoiding network overload. When the network shows signs of congestion, such as a lost segment, the sender must reduce the amount of data it injects into the network and then scale back up cautiously as conditions stabilize. **Tahoe**, **Reno**, and **NewReno** are three classic TCP algorithms that explain this progression.

All three algorithms share concepts such as **Congestion Window (cwnd)**, **Slow Start Threshold (ssthresh)**, **Slow Start**, **Congestion Avoidance**, and **Fast Retransmit**. The key difference lies in how they handle recovery after detecting loss: Tahoe returns to Slow Start; Reno adds Fast Recovery upon receiving enough duplicate ACKs; NewReno improves recovery when multiple segments are lost within the same transmission window.

Within the NETWORK_PROTOCOL_TCP_UDP module, TCP is a reliable, ordered, congestion-controlled byte-stream protocol. Be sure to distinguish congestion control from flow control: cwnd protects the network, whereas the receive window (rwnd) protects the receiver's buffer. This lesson uses Tahoe, Reno, and NewReno to explain how TCP responds to packet loss, adjusts its windows, and recovers data.

## 1. Why Does TCP Need Congestion Control?

A sender can transmit multiple segments before receiving an ACK. If multiple senders push data onto a capacity-limited link simultaneously, queues at routers or intermediate devices can grow. When queues fill up, packets are dropped; RTT can also increase as packets wait longer in queues.

If senders did not adjust their rates, continued transmission would fill queues further and cause even more packet loss. TCP congestion control throttles in-flight data to share network capacity and reduce the risk of congestion collapse.

A classic guiding principle is **AIMD (Additive Increase, Multiplicative Decrease)**:

- When no congestion signal is observed, increase cwnd gradually to probe for more capacity.
- When packet loss is detected, reduce cwnd proportionally by a significant amount to shrink bytes in flight.

Tahoe, Reno, and NewReno are all built on this mindset, though they handle loss signals differently.

## 2. Key Variables

| Term | Meaning |
|---|---|
| **cwnd** (Congestion Window) | Congestion window maintained by the sender; caps unacknowledged data the sender permits on the network. |
| **rwnd** (Receive Window) | Receive window advertised by the receiver; caps data the receiver's buffer can accept. |
| **ssthresh** (Slow Start Threshold) | Threshold used to transition from Slow Start to Congestion Avoidance in threshold-based algorithms. |
| **FlightSize** | Amount of data already sent but not yet acknowledged at the instant under consideration. |
| **SMSS** (Sender Maximum Segment Size) | Maximum data bytes the sender normally places in one TCP segment. |
| **RTT** (Round-Trip Time) | Round-trip latency of data and ACK feedback between the two endpoints. |
| **RTO** (Retransmission Timeout) | Retransmission timer; if it expires while data remains unacknowledged, the sender retransmits per TCP rules. |
| **Duplicate ACK** | Repeated ACK with the same cumulative ACK number, typically indicating the receiver is still waiting for an earlier missing byte. |

The effective sending limit is governed by both cwnd and rwnd:

\[
SendWindow = \min(cwnd,\ rwnd)
\]

The sender must also account for bytes in flight. If FlightSize already equals the effective sending limit, the sender must wait for ACKs or a window update before sending new data onto the network.

**Congestion control** and **flow control** solve different problems. cwnd responds to network conditions; rwnd reflects the destination host's receiving capacity. Increasing rwnd does not automatically raise cwnd, and lowering cwnd does not mean the receiver is running out of memory.

## 3. Two Ways TCP Detects Packet Loss

Tahoe, Reno, and NewReno typically illustrate two primary recovery signals.

### Duplicate ACK

Cumulative ACKs indicate the next byte the receiver expects. If the receiver is waiting for byte 5000 yet receives a segment starting at byte 6000, it still ACKs 5000. As subsequent segments continue arriving, the receiver can send additional duplicate ACKs for the same position.

In classic algorithms, three consecutive duplicate ACKs signal the sender to suspect that the segment containing the first missing byte was lost. The sender can execute **Fast Retransmit** without waiting for RTO.

Duplicate ACKs do not prove packet loss with certainty. The missing segment might simply be delayed or segments might be reordered. Modern algorithms also use SACK, timestamps, and timing data to distinguish these cases better.

### Retransmission Timeout

If an appropriate ACK does not arrive before RTO expires, the sender retransmits unacknowledged data. Timeouts can happen when:

- A segment is lost and insufficient trailing data exists to generate duplicate ACKs.
- Multiple consecutive segments are lost, preventing the receiver from generating enough duplicate ACKs.
- ACKs are lost or the path temporarily stops responding.
- RTT rises sharply so the initial timer is no longer long enough.

A timeout is generally a stronger signal than duplicate ACKs because the sender received no needed feedback within the wait window. Tahoe, Reno, and NewReno all reduce their rates substantially when RTO occurs.

## 4. Slow Start and Congestion Avoidance

All three algorithms use two fundamental cwnd growth phases in the classic TCP model.

### Slow Start

At connection start or after certain timeout events, cwnd is initialized to a small value per algorithm rules and increases on ACKs. In the simplified model, cwnd can nearly double every RTT if ACKs arrive steadily and data is always ready to send.

Illustrative example with SMSS of 1,000 bytes:

| RTT | Approximate cwnd in Slow Start |
|---:|---:|
| Start | 1 SMSS |
| After 1 RTT | 2 SMSS |
| After 2 RTT | 4 SMSS |
| After 3 RTT | 8 SMSS |
| After 4 RTT | 16 SMSS |

This is an ACK-driven growth model under ideal conditions; delayed ACKs, receiver limits, application behavior, and real algorithms alter the actual curve. Slow Start does not mean growing slowly; the name simply reflects starting from a small window.

### Congestion Avoidance

Once cwnd reaches or exceeds ssthresh, the sender switches to Congestion Avoidance. In the classic AIMD model, cwnd grows by roughly one SMSS per RTT rather than exponentially.

Cautious growth lets TCP probe remaining capacity while causing fewer sudden swings. Upon a loss signal, the sender updates ssthresh and cwnd according to the active algorithm.

~~~mermaid
flowchart TD
    A["Startup or post-timeout recovery"] --> B["Slow Start<br/>cwnd grows rapidly"]
    B --> C{"cwnd reached ssthresh?"}
    C -->|No| B
    C -->|Yes| D["Congestion Avoidance<br/>cwnd grows linearly"]
    D --> E{"Packet loss detected?"}
    E -->|No| D
    E -->|Yes| F["Recovery algorithm<br/>reduce rate and retransmit"]
~~~

## 5. TCP Tahoe: Recovering by Returning to Slow Start

Tahoe is a classic TCP algorithm combining Slow Start, Congestion Avoidance, and Fast Retransmit. Its defining characteristic is that whenever loss is detected, Tahoe sets cwnd back to one SMSS and returns to Slow Start—even when loss was detected via duplicate ACKs.

### Upon Receiving Three Duplicate ACKs

Tahoe broadly follows these steps:

1. Estimate a new threshold at roughly half of FlightSize, but no lower than two SMSS.
2. Retransmit the presumed lost segment via Fast Retransmit.
3. Reset cwnd to one SMSS.
4. Resume Slow Start until cwnd reaches ssthresh, then transition to Congestion Avoidance.

### When RTO Expires

Tahoe also reduces ssthresh based on FlightSize, sets cwnd to one SMSS, and returns to Slow Start. Unacknowledged data is retransmitted via timeout recovery.

### Consequences

Tahoe reacts conservatively by slashing the window sharply after any loss signal. This can significantly reduce throughput when only one segment was lost while many trailing segments still reached the receiver. Tahoe lacks Fast Recovery to leverage the duplicate ACKs confirming trailing data is still arriving.

## 6. TCP Reno: Adding Fast Recovery

Reno retains Slow Start, Congestion Avoidance, and Fast Retransmit like Tahoe, but adds **Fast Recovery**. When the sender receives three duplicate ACKs, Reno does not immediately drop cwnd to one SMSS. It reduces the window to roughly half of FlightSize, then temporarily inflates cwnd to maintain transmission activity.

### Upon Receiving Three Duplicate ACKs

In the classic Reno model:

1. Set ssthresh = max(FlightSize / 2, 2 * SMSS).
2. Immediately retransmit the suspected lost segment via Fast Retransmit.
3. Set cwnd = ssthresh + 3 * SMSS upon entering Fast Recovery to account for the three duplicate ACKs received.
4. For each additional duplicate ACK in Fast Recovery, temporarily inflate cwnd by roughly one SMSS; if the window permits, the sender can transmit additional data.
5. When a new ACK confirms the recovered data, deflate cwnd back to ssthresh and exit Fast Recovery to resume Congestion Avoidance.

The temporary increase is called **cwnd inflation**; bringing the window back to the threshold at the end of recovery is called **deflation**. This is how Reno maintains the ACK clock while waiting for the lost segment to be acknowledged.

### When RTO Expires

Reno reacts more strongly: it updates ssthresh, resets cwnd to one SMSS per the classic model, and returns to Slow Start. Fast Recovery does not replace RTO; it only aids early recovery when enough duplicate ACKs arrive.

### Limitations of Reno

Reno works well when a single segment is lost in a window and subsequent segments still generate enough duplicate ACKs. However, when multiple segments are lost within the same window, Reno may exit Fast Recovery after a partial ACK even though other segments are still missing. The sender may have to wait for more duplicate ACKs or an RTO to recover the rest.

## 7. TCP NewReno: Handling Multiple Losses Better

NewReno improves Reno's Fast Recovery, especially when multiple segments are lost within a single transmission window. NewReno uses the concept of a **partial ACK** to recognize that a new ACK only acknowledges part of the data outstanding when recovery began.

In classic Reno, a partial ACK can cause the sender to exit Fast Recovery. NewReno interprets a partial ACK as a sign that more data remains missing within the recovery range:

1. The sender enters Fast Recovery after three duplicate ACKs and retransmits the first lost segment.
2. The receiver receives that segment and sends a new ACK, but the ACK does not yet cover all data outstanding at the start of recovery.
3. The sender receives the partial ACK, retransmits the next presumed missing segment, and stays in Fast Recovery.
4. This continues until a **full ACK** arrives covering all data outstanding when recovery began.
5. When the full ACK arrives, the sender sets cwnd to ssthresh and exits Fast Recovery to resume Congestion Avoidance.

~~~mermaid
sequenceDiagram
    participant S as NewReno Sender
    participant R as Receiver
    S->>R: Segment A
    S-xR: Segment B lost
    S->>R: Segment C
    S->>R: Segment D
    R-->>S: Duplicate ACK for start of B
    R-->>S: Duplicate ACK repeat
    R-->>S: Third duplicate ACK
    Note over S: Fast Retransmit B and enter Fast Recovery
    S->>R: Retransmit B
    R-->>S: Partial ACK (B received, C or D still missing)
    Note over S: Stay in Fast Recovery, retransmit next missing range
    S->>R: Retransmit next segment
    R-->>S: Full ACK for entire recovery range
    Note over S: Deflate cwnd and exit Fast Recovery
~~~

NewReno does not require SACK to process partial ACKs. It uses cumulative ACK information to continue recovering missing segments one by one within the current window. Consequently, NewReno can perform much better than Reno when multiple segments are lost, though in some cases it remains less efficient than SACK-based recovery.

## 8. Comparing Tahoe, Reno, and NewReno

| Feature | Tahoe | Reno | NewReno |
|---|---|---|---|
| Slow Start | Yes | Yes | Yes |
| Congestion Avoidance | Yes | Yes | Yes |
| Fast Retransmit | Yes | Yes | Yes |
| Fast Recovery | No | Yes | Yes, improved partial ACK handling |
| Three duplicate ACKs | Retransmit, set cwnd to 1 SMSS, return to Slow Start | Retransmit, reduce ssthresh, inflate cwnd in recovery | Similar to Reno on entry, but stays in recovery on partial ACKs |
| RTO | Set small cwnd and restart Slow Start | Set small cwnd and restart Slow Start | Set small cwnd and restart Slow Start |
| Multiple lost segments in one window | Conservative recovery, often must ramp from Slow Start | May need more duplicate ACKs or RTO after partial ACK | Continues recovering missing segments via partial ACKs |

Core differences:

- **Tahoe** prioritizes conservative reaction: after detecting loss, drop cwnd to one SMSS.
- **Reno** leverages duplicate ACKs to preserve part of the sending window during Fast Recovery.
- **NewReno** remains in Fast Recovery across partial ACKs to handle multiple losses in the same flight more effectively.

## 9. Numerical Example: Same Loss Event

Suppose the sender is transmitting with:

- SMSS = 1,000 bytes.
- FlightSize = 20 SMSS = 20,000 bytes.
- cwnd before loss detection is greater than 20 SMSS.
- The receiver sends three duplicate ACKs for the same ACK point.

New threshold in the classic model:

\[
ssthresh = \max(FlightSize/2,\ 2 \times SMSS)
\]

\[
ssthresh = \max(10,000,\ 2,000) = 10,000\ bytes
\]

Different reactions:

| Algorithm | Reaction after the third duplicate ACK |
|---|---|
| Tahoe | Retransmit segment; cwnd = 1,000 bytes; start Slow Start |
| Reno | Retransmit segment; cwnd = 10,000 + 3,000 = 13,000 bytes in Fast Recovery |
| NewReno | Enter Fast Recovery like Reno; if next ACK is a partial ACK, continue recovering missing segments and remain in recovery |

These values illustrate classic algorithms. FlightSize, ssthresh, and cwnd calculations in real implementations follow the specifications and active TCP algorithm. Do not take this example as an exact prediction for every modern kernel.

## 10. When Multiple Segments Are Lost in the Same Window

Suppose the sender transmits four consecutive segments A, B, C, D; B and D are lost while A and C reach the receiver. The receiver can send a cumulative ACK for A and a SACK block for C if SACK was negotiated.

- Tahoe retransmits missing data per received signals, then returns to Slow Start after loss.
- Reno can recover B upon receiving enough duplicate ACKs. When the ACK confirms B yet still does not cover D, classic Reno may exit Fast Recovery and then need additional signals to recover D.
- NewReno receives the partial ACK for B, remains in Fast Recovery, and retransmits the next missing segment such as D.
- SACK-based recovery can use the SACK scoreboard to see C arrived and pinpoint B and D as missing, recovering multiple losses more efficiently.

NewReno and SACK are not the same mechanism. NewReno improves interpretation of cumulative ACKs; SACK is a TCP option allowing the receiver to report received data blocks beyond the cumulative ACK point. An implementation can combine NewReno with SACK-based loss recovery.

## 11. Timeout Loss vs. Duplicate ACK Loss

All three algorithms must handle both duplicate ACKs and RTO, but the meanings of the two signals differ:

| Signal | Information received by sender | Typical reaction |
|---|---|---|
| Three duplicate ACKs | Receiver continues receiving data past a gap | Fast Retransmit; Reno/NewReno enter Fast Recovery, Tahoe returns to Slow Start |
| RTO expires | Required ACK did not arrive within wait interval | Retransmit; update ssthresh and cut cwnd sharply, typically to one SMSS in classic models |

If a segment is lost at the end of a flight with no trailing segments, the receiver has no out-of-order data to generate enough duplicate ACKs. In that case, the sender may have to wait for RTO or use modern loss detection mechanisms such as Tail Loss Probe (TLP) and RACK if supported.

## 12. Why Modern Algorithms Do Not Just Use Tahoe/Reno

Tahoe, Reno, and NewReno are important historical foundations, but modern networks feature high speeds, diverse RTTs, multipath routing, wireless loss, and varied queue behaviors. Newer congestion control algorithms seek better bandwidth utilization and latency control via different models.

Examples include:

- **CUBIC:** grows cwnd using a cubic function of elapsed time since the last congestion event; widespread in Linux.
- **BBR:** estimates bottleneck bandwidth and minimum RTT to pace sending rate and in-flight data.
- **RACK:** a loss detection mechanism based on ACK timestamps and transmission order, not a congestion control replacement for Tahoe/Reno.
- **TLP:** probes at the end of a flight to elicit ACK feedback when tail loss may have occurred.
- **SACK-based recovery:** uses SACK blocks to recover multiple missing ranges more efficiently.

Distinguish **congestion control algorithms** from **loss recovery algorithms**. CUBIC or BBR decide how to control sending rate/window; NewReno, SACK, RACK, and TLP deal with detecting and recovering lost data. They can be combined within one TCP stack.

## 13. Observing the Active Algorithm on Linux

On Linux, check the default congestion control:

~~~bash
sysctl net.ipv4.tcp_congestion_control
~~~

List congestion control algorithms currently supported by the kernel:

~~~bash
sysctl net.ipv4.tcp_available_congestion_control
~~~

Inspect TCP socket details:

~~~bash
ss -ti
~~~

Depending on kernel and iproute2, `ss -ti` can show RTT, congestion window, retransmissions, pacing rate, and the congestion control name. Not every field appears in all versions.

To capture packets:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-variants.pcap 'tcp'
~~~

Useful Wireshark display filters:

~~~text
tcp.analysis.duplicate_ack
tcp.analysis.fast_retransmission
tcp.analysis.retransmission
tcp.analysis.ack_rtt
tcp.options.sack
~~~

Packet captures reveal duplicate ACKs, retransmissions, and SACK blocks, though they do not necessarily reveal exact internal algorithm state. Combine captures with `ss -ti`, kernel TCP counters, and application logs. When comparing two algorithms, keep endpoints, path, payload size, and test conditions constant; vary one factor at a time so results can be interpreted.

## 14. Controlled Comparison Experiment

`iperf3` can generate a TCP flow between two test hosts. On the receiver:

~~~bash
iperf3 -s
~~~

On the sender:

~~~bash
iperf3 -c 198.51.100.10 -t 60
~~~

The address above is an example; substitute an authorized test server. Record throughput, retransmissions, RTT, and cwnd info. Then, if the kernel supports multiple algorithms, you can change the congestion control per your test environment's admin policy and repeat the measurement.

On Linux, congestion control selection can be set system-wide or per socket via kernel-supported mechanisms. System-wide changes affect many connections; perform them only in controlled environments and record baseline configuration first.

To simulate packet loss in a lab, a network emulator such as `tc netem` can be used on a test interface:

~~~bash
sudo tc qdisc add dev eth0 root netem loss 1%
~~~

This command randomly drops roughly 1% of packets on the specified interface and affects all traffic traversing that interface. Run it only on authorized lab hosts, never on production interfaces. After testing, remove the rule:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

A meaningful test should record:

- Active congestion control algorithm.
- Baseline RTT and loaded RTT.
- Simulated packet loss level and observed retransmission count.
- Average throughput and variance.
- cwnd/ssthresh if observable.
- RTO count versus Fast Retransmit/Fast Recovery count.

Do not declare one algorithm "best" from a single run. Results vary by RTT, bandwidth, competing flows, loss patterns, buffer sizes, and kernel versions.

## 15. Common Misconceptions

- **Tahoe lacks Fast Retransmit:** incorrect. Tahoe has Fast Retransmit; what it lacks compared to Reno is Fast Recovery.
- **Reno does not retransmit on timeout:** incorrect. RTO remains a mandatory recovery mechanism; Reno simply adds Fast Recovery on sufficient duplicate ACKs.
- **NewReno is an entirely different congestion control algorithm from Reno:** inaccurate. NewReno primarily improves how Reno handles partial ACKs and multiple lost segments in the same window.
- **Three duplicate ACKs prove network congestion with certainty:** incorrect. Reordering or delayed packets can also create duplicate ACKs.
- **ssthresh always equals half of cwnd:** classic formulas are generally based on FlightSize at loss detection with an SMSS-based floor; details depend on specs and algorithms.
- **Fast Recovery immediately restores cwnd to its previous level:** incorrect. Reno/NewReno reduce the window and only inflate it temporarily during recovery.
- **CUBIC, BBR, and NewReno are alternatives of the same kind:** incorrect. CUBIC/BBR are congestion control; NewReno is a loss recovery refinement to Reno.
- **All modern OSes run Tahoe, Reno, or NewReno:** incorrect. Many systems default to other algorithms, though classic ones remain useful for learning fundamentals.

## 16. Key Takeaways

- Tahoe, Reno, and NewReno all use cwnd, ssthresh, Slow Start, Congestion Avoidance, and Fast Retransmit in the classic model.
- Tahoe reacts to loss by retransmitting and resetting cwnd to one SMSS to re-enter Slow Start; it has no Fast Recovery.
- Reno adds Fast Recovery after three duplicate ACKs: lowers ssthresh, retransmits the segment, temporarily inflates cwnd, and deflates it once a new ACK confirms the data.
- Reno can handle multiple losses in one window poorly because a partial ACK can cause it to exit recovery prematurely.
- NewReno stays in Fast Recovery upon partial ACKs and retransmits subsequent missing segments until a full ACK arrives.
- RTO causes all three algorithms to cut cwnd sharply and return to Slow Start in the classic model.
- rwnd is flow control; cwnd is congestion control. The effective sending window is constrained by both.
- SACK adds received block info; NewReno handles partial ACKs without SACK. The two mechanisms can be combined.
- CUBIC and BBR are modern congestion control algorithms; RACK and TLP are loss detection/recovery mechanisms.
- When analyzing, determine the active algorithm, loss signal type, cwnd/ssthresh changes, and retransmission counts instead of inferring solely from throughput.

When comparing TCP Tahoe, Reno, and NewReno, focus on what happens after duplicate ACKs and partial ACKs. Tahoe returns to Slow Start, Reno maintains a Fast Recovery phase for a single simple loss, and NewReno continues recovering when multiple segments in the same window are lost. These differences illustrate how TCP balances reliability, throughput, and congestion response.