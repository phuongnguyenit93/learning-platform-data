# Distinguishing Receiver Bottlenecks from Network Congestion

When a TCP connection transfers slowly, the cause may lie on the receiving host or along the network path. If the receiving application reads data slowly, the receive buffer gradually fills and TCP lowers the **receive window (`rwnd`)** to protect the receiver. If the network lacks capacity to carry the data, TCP's congestion control algorithm adjusts the **congestion window (`cwnd`)** on the sender side. Both can reduce transfer speed, yet their signals and remedies differ.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, focusing on differences between connection-oriented TCP byte streams and lightweight UDP datagrams, along with trade-offs in ordering, reliability, and latency. This material helps you read ACKs, receive windows, retransmissions, ECN, and packet captures to pinpoint the bottleneck before tuning buffers or network settings.

## Objectives

After this lesson, you will be able to:

- Distinguish flow control protecting the receiver from congestion control protecting the network.
- Explain the roles of `rwnd`, `cwnd`, ACKs, zero windows, and retransmissions.
- Recognize signs of a slow-reading receiving application versus signs of network congestion.
- Understand why low throughput alone or a single retransmission is insufficient to conclude a root cause.
- Use Wireshark and OS tools to gather evidence at both endpoints.
- Analyze receiver bottleneck, network bottleneck, and concurrent dual-bottleneck scenarios.
- Select remediation steps matched to the identified cause.

## 1. Two Kinds of Limits That Slow Down TCP Sending

TCP bounds the amount of unacknowledged data permitted on the path using two primary windows:

- **Receive window (`rwnd`)** advertised by the receiver. It expresses the receiving TCP's capacity to accept more data, based on buffer space and OS memory management.
- **Congestion window (`cwnd`)** managed by the sender. It limits in-flight data to avoid overloading links and routers.

You can think of the unacknowledged data TCP is allowed to send as bounded by the smaller window:

\[
\text{send allowance} \approx \min(rwnd, cwnd)
\]

This is a conceptual model. TCP also accounts for already sent data, ACKed bytes, application limits, pacing, congestion control algorithms, and other conditions.

~~~text
Sending app
    |
    v
 TCP sender
    |
    +---- rwnd: how much more can the receiver accept?
    |
    +---- cwnd: how much does the network currently allow?
    |
    v
 Permitted data (bounded by the smaller window)
    |
    v
 Network -------------------------> TCP receiver
                                       |
                                       v
                                Receive buffer
                                       |
                                       v
                                 Receiving app
~~~

If `rwnd` is smaller than `cwnd`, the receiver's intake capacity limits the data volume. If `cwnd` is smaller than `rwnd`, the limit primarily comes from congestion control. In a live connection, both limits can fluctuate and take turns becoming the governing constraint.

## 2. Receiver Bottleneck: Application Cannot Consume Data Fast Enough

A receiver-side bottleneck happens when data arrives faster than the receiving application reads and processes it. Data accumulates in the kernel's receive buffer. As free space shrinks, the receiving TCP advertises a smaller `rwnd` so the sender does not exceed its intake capacity.

A typical sequence of events:

1. The sending application transmits data steadily.
2. The receiving application processes slowly, hangs, is CPU-busy, or does not call `recv()` often enough.
3. Received bytes accumulate in the receive buffer.
4. The receiver advertises a shrinking receive window.
5. If no space remains in the buffer, the receiver may advertise zero window.
6. The sender reduces or pauses sending new data until the receiver reopens the window.

### Zero window

Zero window means the receiver advertises that it currently has no window space to accept additional normal data bytes. The sender must obey this notice. TCP still has persist/zero-window probing to check whether the window has reopened, preventing both ends from waiting forever if a window update is lost.

When the receiving application reads data, the kernel frees space and can send an ACK/window update with a positive window value. The sender resumes transmitting under the new window, provided `cwnd` and other conditions also allow it.

Zero window is a strong indicator of a receiver-side limit at the time of capture. It does not by itself tell you whether the root cause is CPU, application logic, thread pools, internal queues, or buffer configuration.

### Common causes

- Receiving worker is blocked in CPU processing or waiting on a downstream service.
- Application reads the socket in large batches too infrequently.
- Internal processing queue is full, so the application pauses reading.
- A thread hits lock contention or a deadlock.
- Concurrent connection count exceeds processing capacity.
- Receive buffer is small or socket memory limit is low.
- Application reads data, yet the downstream consumer cannot process fast enough.

Increasing `SO_RCVBUF` can extend the time before the window hits zero, but cannot fix a slow consumer. Larger buffers may hold more data waiting longer and raise RAM usage.

## 3. Network Congestion: Path Cannot Carry Data Fast Enough

Network congestion happens when total traffic competing for path resources exceeds service capacity at one or more points. Routers or links may queue packets deeply, mark ECN, or drop packets.

The TCP sender uses congestion control to regulate speed. `cwnd` changes according to algorithms and network signals such as packet loss or ECN markings. When congestion signs are detected, the sender typically reduces data in flight and then ramps back up per algorithm rules.

### Common signs

- RTT rises or fluctuates sharply as load increases.
- Retransmissions, duplicate ACKs, or SACKs appear, indicating missing bytes in the stream.
- Sender hits retransmission timeout (RTO) and resends segments.
- ECN signals appear: IP packets marked Congestion Experienced (CE), reflected by the receiver via TCP ECE on ECN-negotiated connections.
- Throughput drops even while the receiver continues advertising a sufficiently large receive window.
- Sender's `cwnd` shrinks or grows slowly under congestion control.

Packet loss is an important signal, though not always caused by congestion. Packets can be dropped due to link errors, interference, faulty hardware, firewall policies, or routing problems. Always correlate with RTT, ECN, loss location, and path load before concluding.

### ECN signaling congestion

If both TCP endpoints negotiate ECN and network devices support ECN, a router can mark IP packets with CE when experiencing congestion instead of dropping them. The receiver reflects this mark back to the sender using the ECE flag in ACKs. The sender adjusts its congestion window and acknowledges having reacted using CWR.

ECN allows congestion signaling without necessarily waiting for packets to be dropped. However, not all network paths support ECN, and the appearance of ECE must be read alongside ECN negotiation and IP header ECN fields.

## 4. Comparing Signals of Receiver Bottleneck vs. Network Congestion

| Signal | Receiver Bottleneck | Network Congestion |
|---|---|---|
| Receive window (`rwnd`) | Often shrinks noticeably; may hit zero | May remain large |
| Congestion window (`cwnd`) | May not be the primary limit | Often scaled down or grows slowly |
| Zero window | Direct sign receiver temporarily ran out of intake room | Not a typical sign of network congestion |
| Retransmissions | Not a mandatory symptom | Often appear due to packet loss |
| Duplicate ACK/SACK | May occur if data arrives out of order or is lost, but does not prove receiver buffer exhaustion | Can indicate lost or out-of-order segments |
| RTT | May be normal; can rise due to app queuing or receiver host load | Often rises as network queues build up |
| ECN/CE/ECE | Not a signal of a full receive buffer | Can signal network congestion |
| Application evidence | Consumer reads slowly, queue full, busy workers | Apps may look healthy while path shows loss/queueing |

No single metric always classifies every scenario cleanly. For instance, an overloaded receiver can delay ACK processing; a congested router can delay ACKs; an incomplete capture can cause Wireshark to infer false retransmissions. Read multiple signals across the same time window.

## 5. Analysis with Window Examples

Suppose a sender can sustain `cwnd = 128 KiB`.

**Case A: receiver-limited**

The receiver advertises only `rwnd = 16 KiB`.

\[
\min(16\text{ KiB}, 128\text{ KiB}) = 16\text{ KiB}
\]

The sender is constrained by the receiver. Even though the network could carry more data, the sender may only have unacknowledged bytes within the receive window limit.

**Case B: network-limited**

The receiver advertises `rwnd = 256 KiB`, while congestion control allows only `cwnd = 24 KiB`.

\[
\min(256\text{ KiB}, 24\text{ KiB}) = 24\text{ KiB}
\]

The sender is constrained by the congestion window. The receiver has plenty of room, yet the sender is not allowed to raise in-flight data above the congestion control limit.

**Case C: both constraining**

The receiver advertises `rwnd = 32 KiB` while the sender has `cwnd = 20 KiB`. Currently `cwnd` is the tighter limit. If the receiver pauses reading and lowers `rwnd` to 8 KiB, the constraint shifts to the receiver. The same connection can alternate between both bottlenecks.

Note: `cwnd` is usually internal sender state and is not transmitted directly in the TCP header. Packet captures help infer congestion control behavior, whereas exact values require checking statistics or diagnostic tools on the sending host.

## 6. Real-World Scenario: Slow-Reading Receiving Application

A server receives a data stream from a client. A server worker must process each message using a time-consuming CPU operation. While the worker processes, it does not read the socket. New bytes continue arriving and accumulate in the receive buffer.

You can observe:

1. Server sends ACKs with progressively smaller receive windows.
2. When the buffer fills, the server advertises zero window.
3. Client pauses sending new data and may emit zero-window probes.
4. Worker finishes processing and reads more data from the socket.
5. Server sends a window update with a positive receive window.
6. Client resumes sending if congestion window allows.

Investigation steps:

- Inspect logs for message processing duration and intervals between `recv()` calls.
- Check server CPU, thread pools, event loop, and internal queues.
- Inspect the receive window in a server-side capture.
- Check `SO_RCVBUF` and socket memory to see whether buffers are unusually constrained.
- Evaluate decoupling socket reads from business processing using bounded queues and worker pools.

A common architecture reads data rapidly from the socket into a bounded internal queue, then lets workers process items. When the queue reaches a threshold, the application can pause reading so backpressure propagates back to the sender via TCP. The queue must be bounded; otherwise, the application merely moves buffer bloat from kernel memory into the process heap.

## 7. Real-World Scenario: Congestion on the Path

A client sends data to a server across a WAN link. The server reads data steadily and the receive window stays large. As multiple flows run concurrently, RTT climbs, some segments are dropped, and the sender must retransmit.

You can observe:

- Receive window does not drop to zero.
- Duplicate ACKs or SACKs point to missing byte ranges.
- Retransmissions appear following loss signals or RTO.
- RTT increases with load.
- Sender reduces congestion window or pacing rate.
- If ECN is supported, CE packets and ECE ACKs may appear before packet loss occurs.

Investigation steps:

- Compare idle RTT versus RTT under heavy load.
- Compare captures from both ends to determine where segments are lost.
- Check interface drops, queue drops, physical errors, and link utilization.
- Inspect `cwnd`, `rtt`, retransmissions, and pacing stats at the sender.
- Verify whether ECN was negotiated and whether intermediate devices preserve ECN markings.
- Check whether multiple flows compete over the same bottleneck.

Do not simply increase `SO_RCVBUF` to treat network congestion. If `rwnd` is already large enough and `cwnd` is the limit, raising the receive buffer adds zero capacity to the network.

## 8. When Both Issues Appear Together

An overloaded receiver and a congested network path can occur simultaneously. For example, a slow-reading server shrinks `rwnd`, while competing traffic raises RTT and causes packet loss on the path.

Captures may then show both zero-window/window-update events and retransmissions/ECN. Do not pick a single cause simply because one symptom stands out.

To separate the two issues:

1. Identify which direction is constrained: examine the receive window advertised by the endpoint receiving the data.
2. Check whether the sender is constrained by `cwnd`, loss, or ECN.
3. Inspect receiving application performance: socket read rate, queue depth, CPU, and processing time.
4. Compare captures at both endpoints to distinguish packets that never arrived from packets that arrived but were not consumed by the application.
5. Change one variable at a time in a test environment and re-measure.

You can use a diagnostic table:

| Observation | Hypothesis to Check Next |
|---|---|
| Repeated zero windows, receiver rarely reads socket | Receiving app or worker is the bottleneck |
| Large `rwnd`, rising retransmissions, and RTT rising with load | Congestion or queueing on the network path |
| Shrinking `rwnd` alongside loss/ECN | Both receiver bottleneck and network congestion may exist |
| Low throughput with no clear zero window or loss | Check CPU, disk, app limits, RTT, pacing, and window size |
| Single-end capture shows missing ACKs | Insufficient to locate packet drop; capture both ends |

## 9. Using Wireshark to Distinguish Them

Select the relevant TCP stream and inspect packets over time. Useful display filters:

- `tcp.analysis.zero_window` — receiver advertises window equal to 0.
- `tcp.analysis.window_update` — receiver updates window.
- `tcp.analysis.zero_window_probe` — probe when window equals 0.
- `tcp.analysis.retransmission` — segment identified by Wireshark as a retransmission.
- `tcp.analysis.fast_retransmission` — retransmission analyzed as fast retransmission.
- `tcp.analysis.duplicate_ack` — duplicate ACK.
- `tcp.analysis.lost_segment` — Wireshark infers a segment is missing from the capture/stream.
- `tcp.window_size_value` — raw window value in the TCP header.
- `tcp.window_size` — window accounting for window scaling if decoded.
- `tcp.analysis.ack_rtt` — ACK round-trip time per Wireshark's analysis.

Field names may vary by version. Select fields in Packet Details to build filters rather than relying on memorized names.

When inspecting zero windows, identify which endpoint advertises the window and which data direction is being throttled. When inspecting retransmissions, check sequence numbers, ACK/SACKs, and timing before/after. If ECN is present, check ECN fields in the IPv4 DS field or IPv6 Traffic Class alongside TCP ECE/CWR.

Wireshark only analyzes packets that were captured. If a capture drops packets, begins mid-session, or sits at a vantage point that misses one direction, analysis labels may not accurately reflect true conditions.

## 10. Tools on Sender and Receiver Hosts

### Linux

`ss -ti` displays detailed TCP info for sockets, potentially including RTT, retransmissions, congestion window, pacing, and other kernel-dependent details. `ss -m` shows socket memory statistics such as memory currently in use and limits.

Examples:

~~~bash
# View TCP sockets and internal TCP info
ss -ti

# View socket memory
ss -tm

# View TCP/IP protocol statistics
nstat
~~~

Run on both sender and receiver to compare. Appropriate privileges are required to see details for all processes. Field names and detail level depend on kernel and iproute2 versions.

### Windows

You can use:

~~~powershell
# View connections and socket states
Get-NetTCPConnection

# View TCP/IP statistics
netstat -s
~~~

Windows Performance Monitor, ETW, and network diagnostic tools can supply additional data on TCP, retransmissions, interfaces, and process performance. Counter names and granularity depend on Windows version.

### Capturing at both ends

To isolate accurately, synchronize clocks on both hosts and capture the same stream at both sender and receiver. If the sender logs transmitting a segment yet the receiver never sees it, investigate the network path. If the receiver sees segments and ACKs them yet the application reads slowly, focus on socket buffers and the receiving process.

When NAT, proxies, or load balancers are present, a client-side capture and a server-side capture may observe two separate TCP connections. Identify each TCP leg rather than assuming all addresses and sequence numbers belong to one end-to-end connection.

## 11. Remedies by Root Cause

### If the receiver is the bottleneck

- Decouple socket reading from long business processing using bounded queues.
- Optimize parsers, CPU work, and consumer I/O operations.
- Adjust concurrency or worker count based on actual capacity.
- Check for deadlocks, lock contention, and thread-pool starvation.
- Measure receive buffers and increase them only when evidence shows the buffer is too small for the workload.
- Use application-layer backpressure to throttle producer rates.
- Monitor zero-window events and intervals where the application pauses reading.

### If the network is the bottleneck

- Identify links/routers experiencing queue drops or physical errors.
- Check RTT, loss, retransmissions, and ECN under load.
- Review congestion control, pacing, and appropriate QoS policies.
- Reduce load or distribute traffic if multiple flows compete over the same bottleneck.
- Ensure MTU/PMTUD and firewalls are not causing silent packet drops.
- Do not disable congestion control to force higher send rates.

### If the cause is not yet clear

Before changing buffers or sysctl settings, collect a baseline covering throughput, RTT, receive window, retransmissions, CPU, socket memory, and queue depth. Change one variable at a time, reproduce the same workload, and compare metrics. This prevents changes that temporarily mask symptoms while worsening latency or memory consumption.

## 12. Common Misconceptions

- **"Zero window means the network is congested."** False. Zero window is the receiver reporting no space left to accept data; inspect the application and receive buffer.
- **"Retransmissions definitely mean a router is overloaded."** False. Loss can come from link errors, hardware faults, firewalls, routing, or incomplete captures.
- **"rwnd and cwnd are the same window."** False. `rwnd` is advertised by the receiver to protect its buffer; `cwnd` is adjusted by the sender to protect the network.
- **"Increasing the receive buffer always fixes low throughput."** False. If `cwnd` or path bandwidth is the limit, raising `SO_RCVBUF` does not remove the bottleneck.
- **"Seeing no zero window means the receiver is definitely healthy."** False. The receiver can still be slow due to CPU, disk, application logic, or a small window that has not reached zero.
- **"Rising RTT proves congestion."** Not sufficient. RTT can increase due to queueing on the path, host-level processing, or other factors.
- **"ECE always appears when congestion occurs."** False. ECN must be negotiated and intermediate path devices must support/preserve the marking.
- **"Capturing on one side is enough to locate packet loss."** False. Dual-end captures with synchronized clocks are often needed to isolate drops.
- **"Receiver bottlenecks and network congestion are mutually exclusive."** False. Both issues can constrain a connection simultaneously.

## 13. Self-Check

**Question 1:** The receiver advertises zero window. What should you check first?

**Answer:** Check whether the receiving application reads the socket regularly, whether the receive buffer is full, and whether workers/CPU/internal queues are blocked. Zero window directly points to an intake limit on the receiving side at that moment.

**Question 2:** The receive window stays large, yet RTT and retransmissions rise sharply under network load. Which hypothesis is worth testing?

**Answer:** Network congestion or queueing along the path. Inspect RTT, loss, ECN, interface drops, and the sender's congestion window.

**Question 3:** Why is a single retransmission insufficient to conclude the network is congested?

**Answer:** A segment can be dropped due to link errors, intermediate devices, routing, or capture loss. Combine retransmissions with RTT, duplicate ACK/SACK, ECN, and dual-end statistics.

**Question 4:** `rwnd = 8 KiB`, `cwnd = 64 KiB`. Which limit governs unacknowledged data?

**Answer:** Receive window. The sender is limited to roughly 8 KiB because the receiver only advertises that amount of intake capacity.

**Question 5:** `rwnd = 256 KiB`, `cwnd = 24 KiB`. Which limit governs?

**Answer:** Congestion window. The network/congestion control limits data in flight to around 24 KiB.

**Question 6:** Zero window and retransmissions appear in the same capture. Can you conclude only the receiver is the cause?

**Answer:** No. The receiver may be reading slowly while the path also experiences loss or congestion. Separate `rwnd` signals from `cwnd`/loss/ECN and inspect both endpoints.

## Key Takeaways

Receiver bottlenecks and network congestion both slow down TCP, yet are governed by different mechanisms. `rwnd` reflects receiver intake capacity; zero window typically causes the sender to pause new data. `cwnd` reflects the congestion-control send limit; loss, rising RTT, and ECN can cause the sender to throttle back. Combine packet captures, sender TCP state, socket read rates, and receiver system metrics. Only after identifying which window constrains the connection should you modify buffers, applications, or network configuration.
