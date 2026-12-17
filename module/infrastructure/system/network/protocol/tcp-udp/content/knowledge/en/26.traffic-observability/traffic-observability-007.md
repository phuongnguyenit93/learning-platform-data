# Analyzing Receive Window, Zero Window, and RTT

TCP uses the **receive window** so the receiver can inform the sender how many bytes it can accept without overflowing its receive buffer. If the receiving application reads from the socket slowly, the buffer can fill up and the receiver advertises a window of 0 (**zero window**). The sender must pause sending new data until the receiver announces available space again. Meanwhile, **round-trip time (RTT)** measures how long it takes a segment to reach the peer and its corresponding ACK to return; RTT fluctuations affect timeouts and data-transfer capacity.

When analyzing slow TCP connections, distinguish receiver limits (`rwnd`), network limits (`cwnd`/congestion control), and path delay (RTT). A connection with low RTT can still stall due to zero window; a receiver with a huge window can still be throttled by the congestion window or packet loss.

## 1. What Is the Receive Window?

TCP is a reliable byte stream. The receiver has a receive buffer to hold bytes that have reached the TCP stack but have not yet been read by the application. In each TCP segment, the receiver advertises a **Window** value telling the sender the limit of unacknowledged data it can still accept.

The receive window is commonly denoted `rwnd` (receiver window). It is a **flow control** mechanism designed to protect the receiver's buffer. When the application reads data from the socket, free space returns to the receive buffer and the TCP stack can advertise a larger window in the next ACK or a window update.

Example:

```text
Receiver receive buffer: 64 KiB
Bytes waiting for application read: 48 KiB
Approximate free space: 16 KiB

Receiver advertises rwnd ~ 16 KiB
Sender limits outstanding data to the advertised window
```

These numbers are illustrative. Actual receive windows also depend on OS buffer management, autotuning, memory pressure, TCP options, and connection state.

## 2. How Does TCP Limit In-Flight Data?

The sender must respect at least two critical bounds:

- **Receive window (`rwnd`):** limit advertised by the receiver to protect its receive buffer.
- **Congestion window (`cwnd`):** limit maintained by the sender to control how much data is injected into the network.

The amount of data sent but not yet ACKed (flight size) must not exceed the effective limit of either window. Simplified model:

\[
\text{FlightSize} \leq \min(rwnd, cwnd)
\]

Accordingly, a TCP flow's throughput can be limited by either the receiver or the network. If `rwnd` is smaller than `cwnd`, the flow may be receiver-window-limited. If `cwnd` is smaller than `rwnd`, the flow may be congestion-window-limited.

| Observation | Possible interpretation |
| --- | --- |
| Small `rwnd`, large `cwnd` | Receiver or receive buffer is throttling speed |
| Large `rwnd`, small `cwnd` | Congestion control is limiting outstanding data |
| Both large yet throughput is low | Possibly RTT, loss, application pacing, CPU, disk, or another bottleneck |
| `rwnd = 0` | Receiver currently advertises no room for new data |

Do not conclude the cause from a single window value. Examine trends over time and correlate with packet loss, RTT, application read/write rates, and endpoint state.

## 3. The Window Field and TCP Window Scale

The TCP header has a 16-bit Window field. Using this raw value alone limits the maximum advertised window to 65,535 bytes. On links with a large bandwidth-delay product, that limit may be too small to keep the pipe full.

The TCP Window Scale option (RFC 7323) allows both endpoints to negotiate a scale factor during SYN and SYN-ACK. Once negotiated, the advertised window in subsequent segments is interpreted by left-shifting the 16-bit value by the advertiser's scale shift count:

\[
\text{Effective Window} = \text{Window Field} \times 2^{\text{Scale}}
\]

For example, if the Window field is `16,000` and the scale is `4`, the effective window is `16,000 × 16 = 256,000` bytes. This interpretation applies after the scale option is negotiated; SYN segments themselves are not scaled using the data-segment scale calculation.

Each side advertises the scale factor it will apply when advertising its own receive window. The two directions of a connection can have different scale factors. If Window Scale was not negotiated in the handshake, you cannot scale the Window field as shown above.

## 4. When Does Zero Window Occur?

Zero window occurs when the receiver advertises `rwnd = 0`. Common scenarios are a full TCP receive buffer or the OS temporarily unable to allocate more receive memory. The root cause usually lies in the application not reading the socket fast enough:

- The event loop is blocked by CPU work or other I/O.
- The worker pool is exhausted or requests take too long to process.
- The application reads from the socket in overly infrequent batches.
- A parser or downstream queue stalls, halting the read loop.
- The process is paused, CPU-starved, or under memory pressure.

When the receiver advertises zero window, the sender must stop sending new data bytes beyond the window. Bytes already in transit or previously accepted by the receiver may still be processed; zero window does not mean the connection is closed.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as TCP receiver
    participant A as Receiving application
    S->>R: Data segments
    R->>A: Bytes placed in receive buffer
    Note over A: Application reads slowly; buffer fills
    R-->>S: ACK, advertised window = 0
    Note over S: Pause sending new data
    A->>R: Read bytes from socket buffer
    R-->>S: Window update, window > 0
    S->>R: Resume sending data
```

Zero window is a flow-control signal from the receiver. It does not indicate network congestion; the network can be completely healthy while the receiving application fails to drain data fast enough.

## 5. Persist Timer and Zero-Window Probe

If the receiver advertises zero window, the sender stops sending new data. However, a window update from the receiver could be lost. If both sides simply waited on each other, the sender might never know when the window reopened.

TCP uses a persist mechanism to prevent this deadlock. The sender periodically sends a **zero-window probe** while the window stays at 0. The probe elicits an ACK so the receiver re-advertises its current window state. Once the receiver has space, the ACK can carry a window greater than 0 and the sender resumes transmitting.

Persist probes differ from ordinary retransmissions and TCP keepalive:

| Mechanism | Purpose |
| --- | --- |
| Zero-window/persist probe | Checks whether the receiver has reopened its receive window |
| Retransmission | Resends lost or unacknowledged data per TCP rules |
| TCP keepalive | Checks whether the peer is still responsive on an idle connection after a configured keepalive interval |

Do not conclude packet loss merely from seeing zero-window probes. They can be normal TCP behavior while a receiver advertises zero window. Check whether a window update follows once the application reads data.

## 6. Distinguishing Zero Window from Congestion

Both zero window and congestion can lower throughput, but their causes differ:

| Indicator | Receiver flow control | Network congestion |
| --- | --- | --- |
| Primary limit | `rwnd` | `cwnd` and congestion control algorithm |
| Clear signal | Advertised window drops to 0 | Packet loss, ECN, or congestion signals per algorithm |
| Common cause | Peer application reads slowly, receive buffer full | Full router queues, overloaded path, or link loss |
| Sender reaction | Pauses new data until window update | Adjusts rate/congestion window per algorithm |
| Where to inspect | Receive queue, socket-reading app, CPU/workers | RTT, retransmissions, ECN, loss, and interface queue drops |

Both conditions can occur simultaneously. For example, a slow-reading receiver shrinks `rwnd` while an uplink is also dropping packets. Analyze both window values and congestion signals.

## 7. What Is RTT?

**Round-trip time (RTT)** is the elapsed time from sending a packet/segment until its corresponding response returns. In TCP, an RTT sample is typically taken by measuring the time from sending a segment to receiving the ACK acknowledging that data.

RTT reflects the total round-trip path time, including propagation delay, serialization delay, queueing delay, and processing involved in generating the TCP response. RTT is not the same as server application business processing time: TCP ACKs are usually sent by the kernel without waiting for the application to finish handling the request.

Example:

```text
10:00:00.000  Sender transmits data segment
10:00:00.042  Sender receives ACK confirming those bytes

RTT sample approx 42 ms
```

This is a simplified example. When a packet is retransmitted, associating an ACK with the first transmission versus the retransmission can be ambiguous; TCP follows measurement rules to avoid unreliable samples in such cases.

## 8. RTT, SRTT, RTTVAR, and RTO

RTT changes over time. TCP should not rely on a single sample as a fixed timeout. TCP estimates smoothed RTT (**SRTT**) and RTT variance (**RTTVAR**) to compute the retransmission timeout (**RTO**).

Concepts:

- **RTT sample:** a specific round-trip measurement.
- **SRTT:** smoothed running average of RTT reflecting recent trends.
- **RTTVAR:** estimated variation of RTT samples around SRTT.
- **RTO:** duration the sender waits for an ACK before retransmitting unacknowledged data, subject to TCP algorithms and bounds.

RFC 6298 describes the algorithm for computing RTO from SRTT and RTTVAR. Before enough samples exist, TCP uses initial values; afterward it updates estimates and applies minimum/maximum bounds per specification. When an RTO triggers, TCP typically applies exponential backoff to avoid adding load onto a troubled path.

Do not equate RTT with RTO. RTT is a latency measurement/estimate; RTO is a timeout computed from the estimate and its variance, and can be much larger than a single RTT sample.

## 9. RTT Differs from Application Request Latency

An HTTP request can take 200 ms even when TCP RTT is only 20 ms. The difference can come from server queues, application processing, database queries, downstream service calls, or transferring a large response.

| Metric | What does it measure? | Observation source |
| --- | --- | --- |
| TCP RTT | Segment-and-ACK round-trip time | TCP stack, packet capture, `ss -ti` |
| Application request latency | Request-to-response time at the application protocol layer | Client/server tracing and logs |
| TTFB | Time from client starting request to first response byte | Browser/client instrumentation |
| Queueing delay | Time data waits in queues | Application metrics, qdisc/interface metrics, telemetry |

If RTT is low while request latency is high, investigate server/application queues and dependencies. If RTT is high or highly variable, inspect routing, path queueing, wireless/mobile links, loss, and congestion.

## 10. Bandwidth-Delay Product and TCP Windows

On paths with high bandwidth and large RTT, the sender needs plenty of outstanding bytes in flight to keep the link busy. The volume of data that can be in flight along the path is estimated by the **bandwidth-delay product (BDP)**:

\[
\text{BDP} = \text{Bandwidth} \times \text{RTT}
\]

For example, a 100 Mbit/s path with an 80 ms RTT has a BDP of:

\[
100\times10^6\ \text{bit/s} \times 0.08\ \text{s} = 8\times10^6\ \text{bit}
\]

That equals roughly 1 MB of in-flight data (in decimal units). If the effective window is much smaller than BDP, the sender cannot keep enough data outstanding to fill the pipe.

Window-limited throughput can be roughly approximated by:

\[
\text{Throughput} \lesssim \frac{\min(rwnd,cwnd)}{RTT}
\]

This is an approximate model for a single flow under simple conditions; real throughput also depends on loss, protocol overhead, pacing, CPU, application behavior, and other factors. Window scaling allows TCP to advertise receive windows larger than 65,535 bytes when both sides negotiate the option.

## 11. Reading the Receive Window in Wireshark

In Packet Details, expand **Transmission Control Protocol** and inspect:

- `Window`: window field value advertised in the segment.
- `Window size value`: raw 16-bit value.
- `Calculated window size`: value after applying Window Scale if the scale option was negotiated.
- `Window scale`: scale factor advertised in SYN/SYN-ACK.
- `Acknowledgment Number`: next byte expected by the sender of the ACK.

Useful Wireshark display filters:

```text
# Packets advertising zero window
tcp.analysis.zero_window

# Zero-window probe
tcp.analysis.zero_window_probe

# Window update
tcp.analysis.window_update

# TCP retransmission
tcp.analysis.retransmission

# Duplicate ACK
tcp.analysis.duplicate_ack

# A specific TCP stream
tcp.stream eq 0
```

Analysis field names can depend on Wireshark version. If a filter is unrecognized, select a packet and inspect TCP analysis flags and the Window field in Packet Details.

### Zero-Window Analysis Sequence

1. Filter `tcp.stream eq N` to view only the connection under investigation.
2. Find packets from the receiver advertising a window of 0.
3. Inspect how the receive window shrank beforehand and the sender's data rate.
4. Look for `ZeroWindowProbe` from the sender and ACK/window updates from the receiver.
5. Determine whether the receiver reopens the window or stays at zero window for an extended period.
6. Correlate timestamps with application logs and CPU/worker status on the receiving host.

A capture at the sender shows ACKs from the receiver, but cannot tell whether the receiving application is actively processing requests. Server-side telemetry is needed to inspect the read loop and workers.

## 12. Measuring RTT with Packet Captures

Within a TCP stream, RTT can be estimated from the elapsed time between a data-carrying segment and the ACK confirming those bytes. Wireshark normally runs TCP analysis and can display ACK RTT in Packet Details when it can correlate segment and ACK.

When measuring manually from a capture, be careful:

- Match the exact sequence range with the ACK number confirming the next byte.
- An ACK can confirm multiple segments at once (cumulative ACK).
- Delayed ACKs can make samples larger than true network round-trip time.
- Retransmissions create ambiguity about which transmission an ACK confirms; do not take samples blindly.
- Capture offloads (TSO/GSO/GRO/LRO) can make host-captured packets differ from actual wire segmentation.
- Capture clocks and capture points affect measurements; cross-machine captures require synchronized clocks when comparing timestamps between two hosts.

RTT from captures indicates transport-path latency and does not replace distributed tracing for measuring business processing time.

## 13. Observing TCP RTT and Window on Linux

The `ss -ti` command displays internal TCP state maintained by the kernel per socket:

```bash
# Inspect detailed TCP socket info
ss -ti

# Filter by endpoint/port as needed (filter syntax varies by iproute2 version)
ss -tin '( dport = :443 )'

# View aggregate TCP statistics
nstat -az | grep '^Tcp'
```

Depending on kernel and iproute2 versions, output may contain fields such as `rtt`, `rto`, `cwnd`, `mss`, `unacked`, `retrans`, `delivery_rate`, `rwnd_limited`, or `sndbuf_limited`. Not every version displays all fields. These values reflect local socket state and do not replace captures or telemetry on the peer.

In Linux applications, `TCP_INFO` via `getsockopt()` can provide TCP metrics such as estimated RTT, RTO, retransmissions, and congestion state. Struct layout and fields can vary across kernels; code should check struct length and version compatibility.

## 14. Distinguishing Common Root Causes

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| Receiver advertises zero window for a long time | Receiving application is not reading socket or buffer remains full | Read loop, worker pool, downstream queues, CPU, and memory |
| Window shrinks then reopens periodically | Receiver reads in batches or processes periodically | Correlate window updates with processing schedule and queue depth |
| RTT rises alongside rising retransmissions | Congestion, loss, or route/path change | Interface drops, queues, routes, ECN, and both-end packet captures |
| RTT stays low and stable yet requests are slow | Server-side application processing or queueing | Distributed tracing, server logs, database/dependency latency |
| Large `rwnd` yet throughput remains low | `cwnd`, pacing, loss, CPU, or app rate limits | `ss -ti`, retransmissions, delivery rate, and app metrics |
| Zero-window probes appear | Sender is probing receiver window via persist mechanism | Look for window updates and check if receiver resumed reading |
| Small raw Window field yet large calculated window | Window Scale was negotiated | Check SYN/SYN-ACK and scale factors in both directions |

## 15. Workflow for Investigating a Slow TCP Connection

1. Identify the exact 5-tuple and TCP stream; note when symptoms began.
2. Measure RTT over time rather than a single sample; compare against a baseline.
3. Observe advertised receive windows and check for zero window or repeated window updates.
4. Check whether Window Scale was negotiated; read calculated window rather than only the raw 16-bit field.
5. Check retransmissions, duplicate ACKs, SACK, and congestion indicators.
6. Use `ss -ti` or `TCP_INFO` to inspect RTT/RTO/cwnd and local socket limits.
7. Check whether the receiving application reads from the socket steadily; inspect event loops, workers, queues, and downstream dependencies.
8. Compare TCP RTT against application latency to tell whether time is spent on the network or in application processing.
9. Make controlled changes and re-measure; never enlarge receive buffers or tweak timers based on a single packet.

## 16. Key Points to Remember

- Receive window (`rwnd`) is advertised by the receiver to protect its receive buffer; it is flow control.
- Congestion window (`cwnd`) is managed by the sender to control network load; it differs from `rwnd`.
- Flight size is bounded by both windows; the effective window is generally the smaller limit.
- Window Scale is negotiated during the handshake to interpret receive windows larger than the raw 16-bit limit.
- Zero window usually indicates the receiver has no room for new data; persist probes detect lost window updates.
- Zero-window probes differ from retransmissions and TCP keepalives.
- RTT measures transport round-trip time; it is not application request processing time.
- SRTT and RTTVAR are used to calculate RTO; RTT samples and RTO are distinct concepts.
- BDP estimates how much outstanding data is needed to utilize a link of given bandwidth and RTT.
- Combine Wireshark, `ss -ti`, `TCP_INFO`, and application tracing to distinguish receiver-limited, congestion-limited, and application-limited bottlenecks.
