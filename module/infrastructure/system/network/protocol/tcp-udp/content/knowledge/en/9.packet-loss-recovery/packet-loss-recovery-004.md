# Fast Recovery and Its Relationship with the Congestion Window

TCP must react when it detects that data may have been lost in transit. Waiting until the retransmission timer expires can force the connection to stop sending for a considerable period. **Fast Retransmit** allows the sender to resend the suspected lost segment upon receiving sufficient repeated ACKs. Immediately afterward, **Fast Recovery** adjusts the sending rate and congestion window so the connection can keep utilizing the path during recovery.

Fast Recovery is directly tied to the **Congestion Window (cwnd)**, a state variable maintained by the TCP sender to limit the amount of unacknowledged data circulating on the network. In the classic TCP Reno algorithm, when packet loss is detected via three duplicate ACKs, the sender lowers the slow start threshold, retransmits the missing data, and temporarily adjusts cwnd. Once an ACK confirming newly recovered data arrives, cwnd is brought back to an appropriate level to resume congestion avoidance.

Within the NETWORK_PROTOCOL_TCP_UDP module, TCP provides a reliable byte stream and congestion control to avoid overloading the network. This lesson explains Fast Retransmit, Fast Recovery, and how cwnd changes upon packet loss. Modern TCP algorithms may use different detection and recovery mechanisms; the Reno example builds a foundation for understanding the principles, rather than serving as the sole description for every operating system.

## 1. Why Does TCP Need Fast Recovery?

When transmitting data, TCP can send multiple segments before receiving an ACK. The amount of data sent but not yet acknowledged is called **FlightSize**, or data in flight. The congestion window cwnd limits how much data the sender is allowed to inject into the network; the receive window rwnd limits how much data the receiver can accept.

The effective sending limit is governed by both windows:

\[
SendWindow \approx \min(cwnd,\ rwnd)
\]

How much new data can still be sent also depends on FlightSize:

\[
Available \approx \max(0,\ \min(cwnd,\ rwnd)-FlightSize)
\]

These expressions represent a high-level model. Actual sending also depends on pending application data, pacing, ACK rules, and the active TCP algorithm.

If one segment is lost while subsequent segments arrive, the receiver continues sending ACKs for the first missing byte. Multiple ACKs repeating the same value inform the sender that later data is arriving, yet there is a gap in the stream.

Fast Retransmit leverages that signal to resend the suspected lost data without waiting for RTO. Fast Recovery adjusts cwnd so TCP does not have to drop back to its minimum sending state on every packet loss event. It helps keep some data in flight and continues taking advantage of incoming ACKs from the receiver.

## 2. Distinguishing cwnd, rwnd, ssthresh, and FlightSize

These concepts frequently appear together in TCP analysis, yet each has a distinct role:

| Variable | Who Decides? | Role |
|---|---|---|
| **cwnd** (Congestion Window) | TCP sender, per congestion control algorithm | Limits the amount of unacknowledged data the sender is permitted to keep in the network |
| **rwnd** (Receive Window) | Receiver, advertised in the TCP header | Limits the amount of data the receiver can accept without overflowing its buffer |
| **ssthresh** (Slow Start Threshold) | Updated by the sender when changing congestion control phases | Threshold separating Slow Start and Congestion Avoidance in algorithms that use this threshold |
| **FlightSize** | Calculated by the sender from sent-but-unacknowledged data | Actual amount of data currently awaiting acknowledgment |
| **SMSS** (Sender Maximum Segment Size) | Derived from MSS and sender configuration | Maximum data payload size the sender typically places in a segment |

**Flow control** and **congestion control** are not the same mechanism. rwnd protects the receiving host's buffer; cwnd regulates the amount of data on the network path to mitigate congestion. If rwnd is smaller than cwnd, the sender is constrained by receiver capacity. If cwnd is smaller than rwnd, the sender is constrained by congestion control.

ssthresh is also not the current send window. It is a threshold used in certain algorithms to transition from Slow Start to Congestion Avoidance. In classic Fast Recovery, ssthresh is typically updated upon detecting packet loss, and cwnd is adjusted around this threshold.

## 3. From Duplicate ACKs to Fast Retransmit

TCP's cumulative ACK indicates the next byte the receiver is waiting for. Suppose the receiver has contiguously received up to byte 4999, so it sends an ACK of 5000. If a segment starting at byte 6000 arrives first, the receiver is still missing bytes 5000 through 5999. It can resend ACK 5000 to report the gap.

If more subsequent segments continue arriving, the receiver can generate additional duplicate ACKs:

~~~text
Sender transmits:
  Seq=4000, Len=1000
  Seq=5000, Len=1000   <- this segment is lost
  Seq=6000, Len=1000
  Seq=7000, Len=1000
  Seq=8000, Len=1000

Receiver observes:
  Receives [4000,5000)   -> ACK=5000
  Receives [6000,7000)   -> ACK=5000 (duplicate ACK)
  Receives [7000,8000)   -> ACK=5000 (duplicate ACK)
  Receives [8000,9000)   -> ACK=5000 (duplicate ACK)
~~~

In traditional TCP Reno, when the sender receives three qualifying duplicate ACKs for the same ACK point, it performs **Fast Retransmit**: retransmitting the segment believed to contain the first missing byte. The sender does not have to wait for the retransmission timeout.

Three duplicate ACKs is the well-known threshold of the classic algorithm, not the sole rule across every TCP implementation. Modern algorithms can combine SACK, timestamps, ACK arrival timing, and timers to identify packet loss differently.

Duplicate ACKs also do not prove with absolute certainty that a segment was lost. A segment might simply be delayed or reordered. If the original segment arrives right after the sender retransmits, the receiver may see duplicate data. TCP uses the Sequence Number to avoid delivering the same bytes twice to the application.

## 4. Fast Recovery in Classic TCP Reno

In classic Reno, Fast Recovery typically begins right after Fast Retransmit is triggered. The goal is to react to the congestion signal by reducing cwnd significantly while still keeping data flowing across the path.

Upon receiving the third duplicate ACK, the sender performs these high-level steps:

1. Compute the new threshold: set ssthresh to roughly half of FlightSize, but no less than 2 * SMSS.
2. Retransmit the suspected lost segment.
3. Set cwnd = ssthresh + 3 * SMSS in the classic Reno algorithm to account for the three duplicate ACKs indicating that trailing segments have left the network and been received out of order.
4. For each additional duplicate ACK during Fast Recovery, increase cwnd by roughly one SMSS; if the send limit permits, the sender can transmit additional data.
5. When an ACK arrives acknowledging new data including the retransmitted range, reduce cwnd back to ssthresh and exit Fast Recovery to resume Congestion Avoidance.

This describes Reno-style Fast Recovery under the classic model. Variants such as NewReno and SACK-based recovery handle partial ACKs and multiple lost segments differently. Modern congestion control algorithms may also compute thresholds and cwnd using their own rules.

### Why Is 3 SMSS Added to cwnd?

When the sender receives three duplicate ACKs, that indicates the receiver has received at least a portion of data past the gap. Those segments are no longer in transit in the sense of waiting for initial arrival; they have arrived and are held out of order at the receiver. Reno temporarily increases cwnd to reflect the data that has left the network and to maintain sending cadence during recovery.

This addition is **cwnd inflation** during Fast Recovery. It does not mean the network suddenly became less congested or that the receiver gained more buffer space. Once an ACK acknowledging new data arrives, cwnd is deflated back to the appropriate threshold.

## 5. Example of Calculating cwnd and ssthresh

Suppose a TCP Reno connection has:

- SMSS = 1000 bytes.
- FlightSize = 20 SMSS = 20,000 bytes at the moment loss is detected.
- cwnd prior to loss is greater than 20 SMSS.
- The sender receives three duplicate ACKs.

By the classic Reno formula:

\[
ssthresh = \max(FlightSize/2,\ 2 \times SMSS)
\]

Substituting values:

\[
ssthresh = \max(10,000,\ 2,000) = 10,000\text{ bytes}
\]

Upon entering Fast Recovery:

\[
cwnd = ssthresh + 3 \times SMSS
\]

\[
cwnd = 10,000 + 3,000 = 13,000\text{ bytes}
\]

If one more qualifying duplicate ACK arrives, cwnd can temporarily increase by one SMSS under Reno. When an ACK confirming new data arrives and recovery completes, cwnd is reduced to roughly 10,000 bytes to resume Congestion Avoidance.

| Moment | ssthresh | cwnd in Classic Reno | Interpretation |
|---|---:|---:|---|
| Before loss detection | Unchanged | e.g., 20,000 bytes | 20 SMSS of data currently in flight |
| Third duplicate ACK received | 10,000 bytes | 13,000 bytes | Retransmit segment, enter Fast Recovery |
| Additional duplicate ACK received | 10,000 bytes | Possibly 14,000 bytes | Temporary cwnd inflation |
| New ACK confirms recovered data | 10,000 bytes | 10,000 bytes | Deflate cwnd, exit Fast Recovery |

These values illustrate classic Reno. FlightSize must be calculated at the time of reaction per the algorithm's rules; in other implementations, ssthresh values or cwnd calculations may differ.

## 6. How Does cwnd Change Across TCP Phases?

In the TCP model using Slow Start Threshold, cwnd typically evolves across phases:

- **Slow Start:** cwnd grows rapidly per received ACK, roughly doubling each RTT when the window is still small and ACKs arrive steadily.
- **Congestion Avoidance:** cwnd grows more conservatively, roughly one SMSS per RTT in the classic AIMD model.
- **Fast Recovery:** after a packet-loss signal via duplicate ACKs, cwnd drops to around ssthresh but receives temporary inflation to sustain sending activity.
- **Timeout recovery:** if RTO expires, TCP reacts more aggressively; in the classic Reno model, cwnd is typically set to one SMSS and TCP returns to Slow Start.

~~~mermaid
flowchart TD
    A["Slow Start<br/>cwnd grows rapidly"] --> B["Reaches ssthresh"]
    B --> C["Congestion Avoidance<br/>cwnd grows conservatively"]
    C --> D{"Packet loss detected?"}
    D -->|Three duplicate ACKs| E["Fast Retransmit"]
    E --> F["Fast Recovery<br/>reduce cwnd, temporary inflation"]
    F --> G["New ACK confirms recovered data"]
    G --> C
    D -->|RTO expires| H["Timeout recovery<br/>cwnd drops sharply"]
    H --> A
~~~

The cwnd graph typically shows a pattern of rising, dropping upon congestion signals, then rising again. Fast Recovery avoids resetting to the minimum cwnd just because of a loss event with sufficient duplicate ACKs. A timeout usually indicates the sender did not receive enough feedback for fast recovery and leads to a more conservative response.

Not every modern algorithm uses the exact Reno phases and formulas. For example, CUBIC uses its own window growth function; BBR estimates bandwidth and RTT to control pacing rate. Nevertheless, all algorithms must react to packet loss and may use data recovery mechanisms such as retransmission, SACK, or RACK.

## 7. Fast Recovery When Multiple Segments Are Lost

A single loss event may affect just one segment, or multiple segments may be lost within the same transmission window. Handling partial ACKs is a key difference between Reno and NewReno.

### Reno

In classic Reno, an ACK acknowledging part of the pending data can cause the sender to exit Fast Recovery prematurely. If another segment is still missing within the same window, the sender may have to wait for more duplicate ACKs or even RTO to detect and recover the next gap.

### NewReno

NewReno improves recovery for multiple lost segments within a single window. Upon receiving a partial ACK during Fast Recovery, the sender understands that unacknowledged data remains within the recovery range. It can retransmit the next missing segment and remain in Fast Recovery until an ACK acknowledges all data that was pending when recovery began.

### SACK-Based Recovery

When both ends have negotiated SACK, the receiver can report byte blocks received beyond the cumulative ACK range. The sender builds a **SACK scoreboard** to know which ranges have arrived and which remain missing. Recovery algorithms use the scoreboard and an estimate of data still in flight (Pipe) to decide which data to retransmit and how much more can be sent.

| Mechanism | Handling Multiple Losses Within One Window |
|---|---|
| Reno | May exit recovery after a partial ACK and miss other losses until further signals arrive |
| NewReno | Uses partial ACKs to continue recovering the next missing segment within the same recovery episode |
| SACK-based recovery | Uses SACK blocks and a scoreboard to identify multiple received and missing ranges |

SACK does not alter the meaning of cumulative ACKs; it supplements information so the sender can recover more efficiently. SACK-based recovery also needs to handle retransmitted data, evolving SACK blocks, and algorithm-imposed send window limits.

## 8. How Do Fast Recovery and Retransmission Timeout Differ?

Fast Recovery is normally triggered when the sender receives enough repeated ACKs to infer a gap. RTO triggers when the retransmission timer expires without a qualifying ACK.

| Aspect | Fast Retransmit / Fast Recovery | Retransmission Timeout |
|---|---|---|
| Signal | Multiple duplicate ACKs or equivalent loss-detection signal | Wait timer expires waiting for ACK |
| Typical condition | Subsequent segments still arrive and generate repeated ACKs | Insufficient return ACKs, possibly due to heavy loss or unresponsive link |
| Recovery | Retransmits early, adjusts cwnd around ssthresh | Retransmits when timer expires; congestion control response is usually stronger |
| Send window | Reno keeps reduced cwnd with temporary inflation during recovery | Classic Reno usually sets cwnd very small and restarts Slow Start |
| Impact | Can sustain smoother transmission cadence | Often causes a larger pause and higher latency |

Fast Recovery does not eliminate RTO. If there are not enough duplicate ACKs, if all segments after the loss point are also lost, or if the path stops responding, RTO remains an essential mechanism for detection and recovery.

## 9. Why Reduce cwnd on Packet Loss?

TCP treats packet loss as a signal that the network may be congested. When queues on routers or intermediate devices fill up, packets can be dropped. If the sender keeps pushing data at the old rate, queues may stay full and more packets will continue dropping.

TCP congestion control commonly follows the **Additive Increase, Multiplicative Decrease (AIMD)** principle:

- When the network operates steadily, cwnd increases gradually to probe for more capacity.
- When congestion signals occur, cwnd is reduced by a factor to decrease in-flight data.

In classic Reno, ssthresh is typically set to roughly half of FlightSize when loss is detected via duplicate ACKs. This reduction reflects TCP backing off its share of network capacity and slowly probing upward afterward.

Packet loss is not always caused by congestion. Noisy Wi-Fi, cable faults, NIC errors, or traffic policing can drop packets. However, many traditional TCP algorithms still treat packet loss as a congestion signal because TCP cannot always determine the exact root cause. Some newer algorithms incorporate additional timing, RTT, and path-modeling information to distinguish better.

## 10. Relationship Between ACK Clocking and the Congestion Window

ACKs do more than confirm data arrival. The arrival cadence of ACKs also helps the sender pace subsequent transmissions. This mechanism is commonly known as **ACK clocking**.

When an ACK acknowledges data, the corresponding bytes are no longer part of FlightSize. If cwnd and rwnd still permit, the sender can transmit additional data. Thus, steady ACK arrivals keep data flowing across the network.

During Fast Recovery, duplicate ACKs indicate that some data past the gap has reached the receiver. Reno temporarily increases cwnd per duplicate ACK to maintain sending cadence while keeping ssthresh lower than before the loss. When a new ACK confirms the recovered data, cwnd is brought back to the threshold and resumes growing under Congestion Avoidance.

If the receiver advertises rwnd equal to 0 or very small, a large cwnd will not let the sender transmit more application data. Conversely, a large rwnd does not let the sender exceed cwnd when congestion control is the bottleneck. Both windows jointly govern the actual sending limit.

## 11. Modern Packet-Loss Detection Algorithms

Reno's threshold of three duplicate ACKs is easy to understand but has limitations. If a segment is lost near the end of a window and no trailing data remains to trigger repeated ACKs, the sender may have to wait for RTO. If the network reorders heavily, duplicate ACKs can arrive even when no segment was lost.

Several modern mechanisms supplement packet-loss detection:

- **SACK-based loss recovery:** uses SACK blocks to identify which byte ranges arrived and locate gaps.
- **RACK (Recent ACK):** uses ACK timing and transmission order to detect older unacknowledged segments while newer data has already been ACKed.
- **TLP (Tail Loss Probe):** sends a probe when tail loss is likely at the end of a flight, helping generate additional ACK signals rather than waiting solely for RTO.
- **NewReno:** uses partial ACKs to continue recovering multiple lost segments within the same window.

These mechanisms can be combined with the operating system's specific congestion control algorithm. The name Fast Recovery often describes a window-control phase in classic algorithms; when analyzing a modern system, identify the actual TCP algorithm and configuration rather than assuming every connection runs Reno.

## 12. Observing cwnd and Fast Recovery on Linux

On Linux, the `ss -ti` command can display TCP information for sockets, including RTT, retransmissions, congestion window, and internal fields depending on kernel/iproute2 version:

~~~bash
ss -ti
~~~

To view overall TCP statistics:

~~~bash
nstat -az
~~~

Retransmission-related counters can help spot packet-loss trends. Counter names and visibility vary by OS version. Record values over time and compare deltas rather than drawing conclusions from a single cumulative counter.

Packets can be captured using `tcpdump`:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-recovery.pcap 'tcp'
~~~

In Wireshark, useful display filters include:

~~~text
tcp.analysis.duplicate_ack
tcp.analysis.fast_retransmission
tcp.analysis.retransmission
tcp.options.sack
~~~

When inspecting a stream, track:

1. Sequence Number and payload length of the suspected lost segment.
2. Repeated ACKs and SACK blocks from the receiver.
3. Timestamp when the sender retransmits the segment.
4. New ACK confirming the recovered range.
5. Changes in cwnd, ssthresh, and FlightSize if provided by tools or the OS.

A packet capture shows segments and ACKs on the wire at the capture point, but does not always reveal exact internal cwnd values. Combine `ss -ti`, kernel counters, and application logs. Offloading such as TSO, GSO, or GRO can also make packets in a capture look different from actual packets on the wire.

## 13. Practical Scenarios

### One Segment Lost While Trailing Segments Arrive

The sender transmits multiple segments. A middle segment is lost, while later segments reach the receiver and generate duplicate ACKs. After the third duplicate ACK, Reno retransmits the missing segment, reduces ssthresh, and enters Fast Recovery. When a new ACK confirms the recovered data, cwnd is deflated to ssthresh and Congestion Avoidance resumes. The application receives the complete byte stream in proper order.

### Multiple Segments Lost in the Same Window

Reno may exit Fast Recovery upon receiving a partial ACK and require additional signals to detect the next loss. NewReno uses partial ACKs to continue retransmitting the next missing segment. If SACK is negotiated, the scoreboard tells the sender about multiple arrived ranges so it can select missing ranges more efficiently.

### Packet Loss at the Tail of a Flight

The sender transmits a group of segments, but the last segment is lost. With no trailing segments for the receiver to generate duplicate ACKs, Fast Retransmit may not trigger. The sender may have to wait for RTO, or TLP/RACK mechanisms may generate an earlier detection signal depending on implementation.

### Wi-Fi with Reordering and Retransmissions

A capture shows duplicate ACKs and segment retransmissions over a Wi-Fi connection. The cause could be link-layer frame retransmissions, genuine packet loss, or latency variations across paths. Compare dual-end captures, NIC retransmission metrics, and RTT before concluding congestion control reduced cwnd due to network congestion.

## 14. Common Misunderstandings

- **Fast Recovery resends the entire window:** incorrect. TCP focuses on recovering missing data; SACK and modern algorithms help pinpoint ranges needing retransmission.
- **Three duplicate ACKs always prove packet loss:** incorrect. Segments may simply be reordered or delayed.
- **cwnd equals rwnd:** incorrect. cwnd is sender-side congestion control; rwnd is receiver-advertised to protect its buffer.
- **ssthresh is the current send window:** incorrect. It is a phase-transition threshold in algorithms using Slow Start Threshold.
- **Fast Recovery immediately restores cwnd to its pre-loss level:** incorrect. cwnd is reduced in response to congestion; Reno's inflation is only temporary to sustain the ACK clock.
- **RTO and Fast Recovery are the same:** incorrect. Fast Recovery typically relies on duplicate ACKs or equivalent loss signals; RTO occurs when the timer expires.
- **Every OS uses Reno with identical cwnd formulas:** incorrect. CUBIC, BBR, and other algorithms have distinct control rules; NewReno, SACK, RACK, and TLP also alter detection/recovery behavior.
- **Packet loss always means network congestion:** incorrect. Link errors, Wi-Fi, or traffic policing can also cause drops; traditional TCP still commonly treats packet loss as a congestion signal.

## 15. Summary

- Fast Retransmit uses duplicate ACKs to resend a suspected lost segment before RTO expires.
- Fast Recovery adjusts cwnd after detecting packet loss to ease network load while maintaining transmission activity.
- In classic Reno, ssthresh is typically set to roughly half of FlightSize, minimum 2 * SMSS; cwnd is temporarily inflated during recovery.
- When a new ACK confirms the recovered data, Reno deflates cwnd to ssthresh and resumes Congestion Avoidance.
- FlightSize is sent-but-unacknowledged data; cwnd and rwnd jointly bound how much data can remain in flight.
- NewReno and SACK-based recovery handle multiple lost segments in one window better than basic Reno.
- RTO remains necessary when duplicate ACKs are insufficient or the path stops responding.
- Modern algorithms such as CUBIC, BBR, RACK, and TLP can alter window control and loss detection.
- When diagnosing, combine ACKs, SACK, retransmissions, cwnd, RTT, FlightSize, and dual-end captures; never conclude root cause from a single duplicate ACK.

When observing TCP recover from packet loss, identify the loss-detection signal, the active congestion control algorithm, and how cwnd evolves across Fast Recovery. Properly distinguishing cwnd from rwnd and FlightSize explains why TCP slows down, when the sender can transmit more data, and why a connection can keep transmitting without starting over from scratch after every loss event.
