# Sliding Window, Receive Buffer, and Flow Control

## 1. Why Does TCP Need a Sliding Window?

TCP provides a reliable byte stream between two endpoints. An application can write data to a socket and receive data at the other end in the exact byte order, even if segments are lost, duplicated, or arrive out of order. To achieve this, TCP must track which bytes have been sent, which bytes have been acknowledged, and how much more data can continue to be transmitted.

If the sender only transmitted one segment and waited for an ACK before sending the next segment, the network path would generally be underutilized. While one segment is traversing the network, the sender can continue transmitting other bytes if the receiver still has sufficient buffer space and the network has capacity.

A **sliding window** allows the sender to have multiple bytes in flight on the network at once. As ACKs confirm older bytes, the window boundaries slide forward and the sender can transmit new bytes. This mechanism increases throughput while bounding the amount of unacknowledged data.

**Flow control** protects the receiver from being sent data faster than it can receive and consume it. In TCP, the receiver advertises how much usable receive buffer remains via the Window field in the TCP header. The sender must honor this limit.

This topic belongs to the TCP and UDP chapter of Computer Science System Foundations. It connects the TCP byte stream, sequence numbers, ACKs, socket buffers, congestion control, and the differences between TCP and UDP to explain how data flows across a network without overflowing the receiving buffer.

## 2. Sequence Numbers and ACKs in TCP

TCP numbers by **byte**, not by segment. Every byte in the data stream has a sequence number. The initial sequence number of a connection is chosen from the Initial Sequence Number (ISN) and does not necessarily start at 0.

The receiver normally sends cumulative ACKs. The ACK value indicates the sequence number of the next byte the receiver is waiting for in order. For example:

- **ACK = 1001** means the receiver has contiguously received all bytes up to 1000 and is waiting for byte 1001.
- If the segment containing bytes 1001–1500 is lost, the receiver can continue receiving and storing later bytes, yet the cumulative ACK remains 1001 until the gap is filled.
- When bytes 1001–1500 are retransmitted and received successfully, the ACK can jump to 2001 if all subsequent bytes are already available in order.

### 2.1. Why Are Cumulative ACKs Useful?

Cumulative ACKs let the sender know that a contiguous prefix of the byte stream has been received by the receiver. The sender can release or reuse the corresponding portion of its send buffer once data is acknowledged, depending on implementation mechanisms.

Cumulative ACKs do not fully describe every out-of-order segment that has arrived. TCP can use **Selective Acknowledgment (SACK)** so the receiver can additionally report blocks of bytes received outside the contiguous interval. This lets the sender retransmit only the missing ranges more efficiently instead of resending data that already arrived.

### 2.2. ACK and Receive Window Appear Together in the TCP Header

A single TCP segment can carry both:

- Acknowledgment Number: the next byte the receiver expects.
- Window: the amount of additional data the receiver can currently accept, in bytes after applying Window Scale if negotiated.

ACK reports in-order reception progress; Window reports remaining reception capacity. The two fields serve different roles even though they are often updated together.

## 3. Send Buffer and Receive Buffer

TCP uses buffers at both ends of a connection. Distinguish socket buffers from protocol windows.

### 3.1. Send Buffer on the Sending Side

When an application calls send() or write() on a TCP socket, data is typically placed into the kernel's send buffer. TCP can split the byte stream into segments and transmit them according to window limits and network conditions.

The send buffer can hold:

- Data the application has written but that has not yet been transmitted.
- Data already transmitted but not yet ACKed, kept so it can be retransmitted if needed.
- Metadata for managing sequence numbers and retransmissions.

A successful write to a socket does not mean all data has reached the receiver. It usually only means the kernel accepted an amount of data into the send queue.

### 3.2. Receive Buffer on the Receiving Side

The receiver's kernel stores incoming TCP data in the socket's receive buffer until the application calls recv() or an equivalent operation to read it.

The receive buffer may contain:

- Bytes received in order waiting for the application to read.
- Bytes received out of order waiting for an earlier gap to be filled.
- Stream management state and related metadata.

As the application reads data, buffer space is gradually freed. The receiver can advertise a larger window so the sender can continue sending.

### 3.3. Buffers Are Not Synonymous with Windows

The receive buffer is kernel memory allocated to the socket. The receive window is the protocol limit the receiver advertises to the sender. In a simple model, the advertised window reflects available receive capacity; in real implementations, the calculation also depends on memory accounting, out-of-order data, memory management policies, and OS TCP algorithms.

Similarly, the send buffer is not the send window. The send buffer is where the kernel holds data; the send window is the range of sequence numbers the sender is permitted to put onto the network under flow control and congestion control limits.

~~~mermaid
flowchart LR
    A["Sending application"] --> B["TCP send buffer"]
    B --> C["Send window and segment transmission"]
    C --> D["IP network"]
    D --> E["TCP receive buffer"]
    E --> F["Receiving application"]
    F -->|"recv() frees bytes"| E
    E -->|"ACK + advertised window"| C
~~~

## 4. How the Sliding Window Works

The sender tracks sequence number milestones:

- **SND.UNA**: the lowest sequence number sent but not yet ACKed.
- **SND.NXT**: the next sequence number to be sent.
- **SND.WND**: the send window advertised by the receiver, after applying Window Scale if any.

The receiver tracks:

- **RCV.NXT**: the next expected sequence number in order.
- **RCV.WND**: the number of additional bytes the receiver advertises it can accept.

You can picture the receive window starting at RCV.NXT and spanning RCV.WND bytes. As the receiver contiguously receives more bytes, RCV.NXT advances forward. As the application reads data and frees buffer space, RCV.WND can increase.

### 4.1. Step-by-Step Example

For illustration, suppose the receiver is waiting for byte 1001 and advertises a 4000-byte window:

~~~text
ACK = 1001
Advertised window = 4000
Acceptable range: bytes 1001 through 5000
~~~

The sender can transmit segments within that range if the congestion window and other limits also permit. Suppose the receiver contiguously receives bytes 1001–2000:

~~~text
New ACK = 2001
Acceptable range starts at byte 2001
~~~

If free receive capacity remains 4000 bytes, the new window can end at byte 6000. Both the left edge and right edge of the window shift forward together; hence the name sliding window.

### 4.2. The Send Window from the Sender's Perspective

The sender can partition the byte stream into regions:

1. Already ACKed: can be removed from retransmission retention.
2. Sent but not yet ACKed: currently in flight on the network.
3. Permitted to send but not yet sent: inside the available send window.
4. Not yet permitted to send: beyond the current window limit.

Each advancing ACK can open room for new bytes. If an ACK is lost, a later cumulative ACK can confirm multiple bytes at once. If data is lost, the sender must retransmit per TCP mechanisms.

~~~mermaid
flowchart LR
    A["ACKed"] --> B["Sent, awaiting ACK"]
    B --> C["Allowed to send next"]
    C --> D["Beyond current window"]
    B -. "ACK advances" .-> A
    C -. "window slides" .-> B
~~~

## 5. Advertised Receive Window and Flow Control

The receiver advertises **receive window** (rwnd) in the Window field of the TCP header. This field tells the sender how many bytes the receiver is willing to accept starting from the next expected byte.

In a simple model:

~~~text
rwnd = usable remaining receive buffer capacity
~~~

The sender must not have unacknowledged data exceeding the receive window limit. This prevents the sender from filling the receiver's buffer faster than the receiver can absorb it.

### 5.1. Slow Receiver Example

Suppose the receiving application reads only 10 KiB per second while the sender can transmit 100 KiB per second. Data will accumulate in the receive buffer.

~~~text
Sender transmits:      100 KiB/s
Receiving app reads:    10 KiB/s
Buffer growth rate:    approx. 90 KiB/s
~~~

As the buffer nears capacity, the receiver advertises progressively smaller rwnd values. The sender must reduce its unacknowledged bytes in flight to stay within what the receiver allows. When the application reads more data and frees buffer space, the receiver can advertise a larger window.

Flow control does not force the application to read at a particular rate. It provides feedback so the sender does not overwhelm the receiver's resources.

### 5.2. Zero Window

If the receive buffer has no suitable space to accept additional data, the receiver can advertise a **zero window** (rwnd equal to 0). The sender stops sending new normal stream data until the receiver reopens the window, yet still needs a probing mechanism to avoid deadlock if the window-opening update is lost.

Zero window is a flow control signal, not necessarily a sign that the connection is broken. The receiving application may simply be busy, stalled, not reading the socket, or the buffer may be full of already-received data.

## 6. Flow Control Differs from Congestion Control

TCP has two crucial limits solving two different problems:

- **Receive window (rwnd)**: limit advertised by the receiver to protect the receive buffer.
- **Congestion window (cwnd)**: limit maintained by the sender to control the amount of in-flight data in the network, avoiding network overload.

Unacknowledged data in flight (FlightSize) is bounded by both. A simple model commonly uses:

~~~text
effective send window = min(rwnd, cwnd)
usable bytes now = max(0, min(rwnd, cwnd) - FlightSize)
~~~

Where:

- rwnd is the limit from the receiver.
- cwnd is the limit from the congestion control algorithm.
- FlightSize is the amount of bytes sent but not yet acknowledged.

Real-world details also depend on sequence numbers, recovery state, pacing, and the active TCP algorithm, yet the formula above expresses the two independent constraints.

### 6.1. Comparison Examples

| Scenario | rwnd | cwnd | Governing Limit |
|---|---:|---:|---|
| Receiver has small buffer | 32 KiB | 512 KiB | Flow control |
| Network is congested | 1 MiB | 24 KiB | Congestion control |
| Both receiver and network allow plenty | 1 MiB | 512 KiB | Smaller window is 512 KiB |
| Receiver advertises zero window | 0 | 512 KiB | Flow control stops new data |

If rwnd is large but cwnd is small, the sender must still cap data because the network risks congestion. If cwnd is large but rwnd is small, the sender must respect the receiver.

### 6.2. Two Mechanisms Responding to Two Kinds of Pressure

Flow control observes the reception capacity of one endpoint. Congestion control infers the carrying capacity of the network path based on signals such as packet loss, ACKs, RTT, and ECN when supported.

Increasing the receive buffer can reduce how often the receiver advertises small windows, but it cannot fix network congestion. Increasing the congestion window also will not help if the receiver has already advertised a zero window.

## 7. ACKs, Window Updates, and When the Window Slides

TCP normally carries window information inside segments containing ACKs. The receiver can update its ACK and advertised window when:

- New data is received.
- Out-of-order segments are received.
- The application reads data and frees the receive buffer.
- Buffer state changes in a way that allows the window to expand.

Not every tiny buffer change generates a separate window update. The operating system may delay or coalesce updates to avoid sending too many small segments.

### 7.1. Shrinking the Window

In TCP, a receiver should not arbitrarily shrink an already-advertised window in a way that leaves data the sender already sent outside the new limit. TCP has rules for handling window updates, and the sender must track the advertised limit.

In practice, receivers generally try not to move the right edge of the window backward. Retracting an advertised window creates complexity for the sender and is usually avoided through proper buffer policies.

### 7.2. Delayed ACK

The receiver may delay an ACK for a short period to combine acknowledgments, rather than sending a separate ACK for every segment. This reduces packet count, though it can affect latency if the sender waits for an ACK to proceed.

A delayed ACK does not mean the receiver did not receive the data; data may already sit in the receive buffer while the ACK has not yet been sent.

### 7.3. Window Updates Do Not Have to Carry Application Data

When an application reads from the socket and frees buffer space, the receiver can send an ACK/window update solely to announce the new window. That segment may carry no payload. The sender uses the new information to decide how many additional bytes it can send.

## 8. Zero Window and Persist Timer

When the receiver advertises a window of 0, the sender must stop sending new normal data. However, if the subsequent window update is lost, the sender could wait indefinitely even though the receiver now has space. To prevent deadlock, TCP uses a **persist timer**.

When the persist timer expires, the sender transmits a **zero-window probe** to check the receiver's window state. The receiver replies with an ACK and current Window information. If the window is still 0, the sender keeps waiting; if the window has reopened, the sender can resume transmitting within current limits.

The persist timer differs from the retransmission timer:

- The retransmission timer tracks data already sent but not yet ACKed.
- The persist timer handles the case where the receiver advertised zero window and the sender needs to know when the window reopens.

Probing is not a way to push normal data past the receiver's limit. It is a small probing mechanism giving both ends a chance to resynchronize window state.

### 8.1. Zero-Window Example

~~~text
1. Receiver buffer nears full.
2. Receiver sends ACK with Window = 0.
3. Sender stops sending new data.
4. Receiving application reads data, freeing buffer space.
5. Receiver sends Window Update, but this segment is lost.
6. Persist timer on sender expires.
7. Sender sends zero-window probe.
8. Receiver replies with ACK where Window > 0.
9. Sender resumes transmitting within the new limit.
~~~

In packet captures, prolonged zero-window periods usually indicate that the receiving application reads data too slowly, is stalled, or has a receive buffer too small for the incoming data rate. Check both the application and socket configuration before concluding the network is faulty.

## 9. Silly Window Syndrome and Tiny Segments

**Silly Window Syndrome (SWS)** is a condition where TCP transmits or advertises very small amounts of data, increasing the header-to-payload ratio and degrading transmission efficiency.

SWS can arise from either direction:

- The receiver advertises tiny window increments when the application reads only a few bytes at a time.
- The sender transmits many small segments when the application writes small chunks, even when data could be coalesced.

Small segments increase packet processing overhead, headers, interrupts, or CPU cost, without a corresponding increase in useful throughput.

### 9.1. Clark's Solution on the Receiving Side

One way to keep the receiver from advertising tiny window increases is **Clark's solution**: the receiver delays expanding the advertised window until sufficient free space is available, such as enough for one MSS or a significant fraction of the receive buffer, depending on the algorithm.

The goal is to avoid notifying the sender of a window so small it only permits sending a few bytes. Once enough buffer space is free, the receiver advertises a more useful expansion at once.

### 9.2. Nagle's Algorithm on the Sending Side

**Nagle's algorithm** helps reduce small segments by:

- If no unACKed data is outstanding, the sender can send the small amount of data available.
- If previously sent data is still unACKed, the sender coalesces small writes and waits for more data or an ACK before sending again, subject to the algorithm's conditions.

Nagle aims to reduce the number of small segments. It is not flow control and does not replace congestion control.

Nagle can interact with delayed ACKs to increase latency in certain small request-response protocols: the sender waits for an ACK to send the next piece of data, while the receiver delays the ACK to coalesce acknowledgments. For latency-sensitive applications, measure in practice and consider TCP_NODELAY to disable Nagle on appropriate sockets. Disabling Nagle does not mean every byte should be sent as a separate packet; the application should still batch data sensibly.

### 9.3. Comparing the Mechanisms

| Mechanism | Side Applied | Goal |
|---|---|---|
| Clark's solution | Receiver | Avoid advertising tiny window increments |
| Nagle's algorithm | Sender | Avoid sending many tiny segments while unACKed data remains |
| Delayed ACK | Receiver | Coalesce acknowledgments, reduce ACK count |
| Flow control | Receiver and sender together | Avoid overflowing the receive buffer |
| Congestion control | Sender | Regulate load placed onto the network |

## 10. Window Scale and Large Windows

The base Window field in the TCP header is 16 bits wide, so without extensions, the maximum advertised value is 65,535 bytes. On high-speed paths with high RTT, this limit can be too small to keep enough data in flight on the network.

The **TCP Window Scale option** allows both ends to negotiate a window shift factor during connection handshake:

- Each endpoint sends the Window Scale option in SYN.
- The shift count sent by an endpoint applies to the Window field in segments that same endpoint sends after the handshake.
- The shift count ranges from 0 to 14.
- Window Scale is not applied to the Window field in SYN segments themselves.

The actual window value is calculated by left-shifting the 16-bit Window field by the negotiated bit count. With the maximum shift count of 14, the window can reach roughly 1 GiB, far larger than 65,535 bytes.

### 10.1. Window Scale Example

Suppose the Window field in an ACK has value 30,000 and the ACK sender's shift count is 7:

~~~text
Advertised window = 30,000 × 2^7
                  = 3,840,000 bytes
~~~

The sender must interpret the Window field using the negotiated shift count for that advertising direction. The two directions of a connection can have different shift counts because each endpoint advertises its own receive window.

Window Scale only expands how the receive window is represented. It does not automatically increase buffer memory, make the network faster, or replace congestion control. If the actual receive buffer is small, the receiver still advertises a small window even when Window Scale is negotiated.

## 11. Bandwidth-Delay Product and Window Sizing

To fully utilize a network path, TCP generally needs enough data in flight on the network. The **Bandwidth-Delay Product (BDP)** estimates the amount of data needed on the path:

\[
BDP = Bandwidth \times RTT
\]

Where:

- Bandwidth is the transmission rate of the network path, in bits per second.
- RTT is the round-trip time, in seconds.
- BDP is an amount of data, typically converted to bytes for comparison with TCP windows.

If the effective window is smaller than the BDP, the sender may have to wait for ACKs before putting more data onto the network, leaving the path underutilized.

### 11.1. BDP Calculation Example

Suppose a path has a speed of 100 Mbit/s and an RTT of 80 ms:

~~~text
BDP = 100,000,000 bit/s × 0.08 s
    = 8,000,000 bits
    = 1,000,000 bytes
    ≈ 1 MB
~~~

To keep the path operating near maximum capacity under ideal conditions, roughly 1 MB of in-flight data is needed. If the effective window is only 64 KiB:

~~~text
Approximate maximum throughput
    = 65,536 bytes × 8 / 0.08 s
    ≈ 6.55 Mbit/s
~~~

This is a simplified estimate ignoring headers, packet loss, processing time, and other constraints. It shows that an overly small window can cap throughput even on a high-bandwidth network.

### 11.2. Throughput Is Limited by the Smaller Window

In a simple model, maximum throughput can be estimated as:

\[
Throughput \lesssim \frac{\min(rwnd, cwnd)}{RTT}
\]

The right-hand side is in bytes per second if the windows are in bytes. The formula emphasizes that both flow control and congestion control can limit in-flight data.

Increasing the receive window far beyond the BDP does not necessarily make a connection faster. It only creates capacity to hold more data; the sender still requires congestion control, pacing, and sufficient network capacity.

## 12. Tuning Socket Buffers and Autotuning

Operating systems typically allow configuring a socket's send buffer and receive buffer using options like SO_SNDBUF and SO_RCVBUF. Applications or administrators can tune them for special throughput, RTT, or data-consumption patterns.

### 12.1. Receive Buffer Too Small

If the receive buffer is too small relative to the incoming data rate and network latency:

- The receiver may frequently advertise a small rwnd.
- The sender cannot keep enough data in flight to fill the BDP.
- Throughput can remain low even though network bandwidth is still available.
- The receiver may advertise zero window when the application reads slowly.

### 12.2. Receive Buffer Too Large

A larger buffer can absorb data bursts, but it also has costs:

- High RAM consumption when many sockets exist.
- Can hold data waiting for the application longer, increasing queuing delay.
- Can mask the fact that the receiving application is processing slowly.
- Does not solve network congestion or application bugs.

The goal is not to set the largest possible buffer, but one large enough to support the BDP and reasonable bursts within machine memory limits.

### 12.3. TCP Receive Buffer Autotuning

Many modern operating systems feature automatic TCP receive buffer sizing based on connection conditions and application behavior. Autotuning avoids picking one fixed size suited for all RTTs and bandwidths.

However, autotuning remains subject to system limits, socket configurations, memory management policies, and application behavior. When diagnosing issues, check the actual buffer granted by the OS and the advertised window in packet captures, not just the configured value requested by the application.

## 13. UDP Has No Transport-Layer Flow Control

UDP is a connectionless datagram protocol. Each send creates a separate datagram; UDP does not maintain sequence numbers, cumulative ACKs, a receive window, or reliable retransmission like TCP.

Therefore, UDP **does not provide transport-layer flow control**. A sender can transmit datagrams faster than the receiving application can process them. If the socket's receive queue fills up, new datagrams may be dropped.

### 13.1. Comparing TCP and UDP

| Characteristic | TCP | UDP |
|---|---|---|
| Data model | Byte stream | Datagrams |
| Transport-layer ACK | Yes | No |
| Sequence numbers | Yes, byte-numbered | No equivalent ordering mechanism |
| Receive window | Yes, advertised by receiver | No |
| Flow control | Yes | No |
| Congestion control | TCP has congestion control | Application/protocol over UDP must handle if needed |
| When receiving app is slow | rwnd can drop to 0 to throttle sender | Receive queue can fill and datagrams get dropped |

### 13.2. UDP Applications Can Build Their Own Backpressure

If an application uses UDP yet needs to avoid overflowing the receive buffer, it can implement an application-layer protocol:

- The receiver sends credit messages or reports how many datagrams/bytes it can still accept.
- The sender limits its send rate according to credits.
- The receiver acknowledges important messages if the application requires reliability.
- Both endpoints use application-layer sequence numbers to detect lost, duplicate, or out-of-order messages.
- The sender uses rate limiting, pacing, and congestion control appropriate for the path.

These mechanisms are application-protocol logic, not built-in guarantees from UDP.

### 13.3. QUIC Runs Over UDP Yet Has Flow Control

QUIC uses UDP as a datagram transport medium, while implementing transport features such as streams, ACKs, retransmission, congestion control, and flow control at the QUIC layer. Thus, saying UDP has no flow control does not mean no protocol running on UDP can regulate flow; the protocol running on top can provide that mechanism.

## 14. Observing and Diagnosing TCP Windows

When a connection is slow, you must identify whether the bottleneck comes from the receiver, congestion control, packet loss, or the application. Observing low throughput alone is not enough to draw a conclusion.

### 14.1. Clues in Packet Captures

Wireshark or packet analysis tools can help identify:

- **Window size / calculated window size**: the window advertised by the receiver after applying Window Scale.
- **Zero Window**: the receiver reports no remaining receive window.
- **Window Update**: the receiver announces that the window has expanded.
- **Window Full**: the sender has used up the entire window advertised by the receiver.
- **Duplicate ACK / SACK**: may indicate out-of-order segments or lost data.
- **Retransmission**: the sender retransmits unacknowledged data.

A prolonged zero window usually directs investigation toward the receiving application or receive buffer. Frequent retransmissions and rising RTT may point to network issues or congestion control; do not blame everything on flow control.

### 14.2. System Tools

On Linux, the following command shows detailed TCP information for sockets:

~~~bash
ss -tin
~~~

Depending on the kernel and iproute2 version, output may include fields such as RTT, congestion window, retransmission counts, and receive space info. Field names and detail levels vary by platform.

You can combine:

- Socket statistics and connection states.
- Application metrics for recv/send call rates and queue depths.
- CPU, memory pressure, and GC history if the application uses a managed runtime.
- Packet captures at both ends or at appropriate network points.

### 14.3. Investigation Sequence

1. Identify which connection direction is slow and which application is sender/receiver.
2. Check whether the receiver's advertised window is frequently small or 0.
3. Check whether the receiving application reads the socket steadily or is blocked on downstream processing.
4. Compare rwnd with cwnd and FlightSize if telemetry is available.
5. Check RTT, retransmissions, duplicate ACKs, SACK, and signs of congestion.
6. Cross-check actual receive buffers, memory limits, and BDP.
7. Adjust buffer sizes or reading patterns incrementally and measure again.

## 15. Common Misconceptions and Design Mistakes

| Misconception or Mistake | Consequence | Improvement |
|---|---|---|
| Equating receive buffer with receive window | Misunderstanding memory capacity and protocol limits | Distinguish socket buffer from advertised rwnd |
| Thinking ACK confirms only one segment | Ignoring cumulative ACKs and byte-level sequence numbers | Read ACK as the next expected byte |
| Thinking a larger window always makes the network faster | May increase RAM usage and queuing without increasing path capacity | Compare effective window against BDP and cwnd |
| Confusing flow control with congestion control | Increasing buffers while network stays congested, or raising cwnd when receiver is full | Identify whether rwnd or cwnd is limiting |
| Treating zero window as a dead connection | Misdiagnosing a busy receiver or app not reading the socket | Check receiving app and persist/window updates |
| Assuming UDP throttles itself when receiver is slow | Datagrams may be dropped when queue fills | Build backpressure, pacing, and congestion control at app layer |
| Disabling Nagle on every socket | May increase tiny segments and overhead | Disable only when latency benefit is measured; coalesce in app |
| Configuring SO_RCVBUF without measuring | May consume excess RAM without fixing bottleneck | Measure rwnd, BDP, read rate, and memory pressure |

## 16. Flow Control Design and Verification Checklist

When designing a TCP or UDP application, answer:

1. Does the application read data from the socket continuously, or can it be blocked by other work?
2. Is the receive buffer large enough for bursts and the BDP at the target RTT?
3. Does the window frequently drop to 0 or smaller than MSS?
4. Is the sender constrained by rwnd or cwnd?
5. Does the application need business-layer backpressure?
6. If using UDP, what mechanism limits sending rate and handles lost datagrams?
7. Is Window Scale needed to support large windows?
8. Are SACK or other loss recovery mechanisms needed?
9. What telemetry shows whether the receiver is slow, the network is congested, or the app is processing slowly?
10. Does increasing buffer size increase queuing and latency?

With TCP, let flow control and congestion control operate together; do not view them as interchangeable options. With UDP, if sender speed can exceed receiver capacity, the application protocol must include rate regulation or an explicit datagram-drop policy.

## 17. Self-Check

1. Does TCP number bytes or segments?
2. What does a cumulative ACK tell you?
3. How does the send buffer differ from the send window?
4. How does the receive buffer differ from the advertised receive window?
5. Why does a sliding window help increase throughput?
6. How do rwnd and cwnd differ in origin and goal?
7. How many new bytes can a sender transmit given an existing FlightSize?
8. Does a zero window mean the connection is broken?
9. What scenario does the persist timer solve?
10. Which side do Clark's solution and Nagle's algorithm address for SWS?
11. When is Window Scale negotiated and what does it expand?
12. How does BDP help choose window sizes?
13. Why does an overly large receive buffer not automatically increase throughput?
14. How does UDP behave when the receiving application is slow?
15. How does QUIC achieve flow control despite running on UDP?

**Answer Hints:** TCP numbers bytes; ACK is the next expected byte; send buffer stores data waiting to send or be ACKed whereas send window is the permitted sequence range; receive buffer is kernel memory whereas rwnd is the advertised protocol limit; sliding window allows multiple bytes in flight; rwnd protects the receiver while cwnd protects the network; new bytes are limited by effective window minus FlightSize; zero window does not necessarily indicate a broken connection; persist timer probes when window is 0; Clark's solution is on the receiver and Nagle is on the sender; Window Scale is negotiated in SYN to extend the 16-bit Window field; BDP estimates the amount of data needed in flight; overly large buffers consume RAM and can add latency; UDP may drop datagrams when the receive queue fills; QUIC implements ACKs, flow control, and congestion control on top of UDP.

## 18. Summary

A sliding window allows TCP to transmit multiple bytes before receiving ACKs, while sequence numbers and cumulative ACKs preserve the order of the byte stream. The receive buffer holds data in the kernel; the advertised receive window (rwnd) announces how much more data the receiver can accept. Simultaneously, the sender must respect the congestion window (cwnd), so in-flight data is capped by the smaller window. Zero windows, the persist timer, Window Scale, and techniques to avoid tiny segments help TCP operate effectively across diverse conditions. UDP has no transport-layer flow control, so applications using UDP must build backpressure or rate regulation themselves when protecting the receiver is required. Sound design considers buffers, BDP, RTT, application speed, and congestion signals together.
