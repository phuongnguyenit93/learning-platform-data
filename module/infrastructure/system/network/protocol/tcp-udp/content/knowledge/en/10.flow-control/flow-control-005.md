# Window Scale and High Bandwidth–Delay Product Connections

TCP uses the **Window** field in its header so the receiver can announce how much more data it can accept. This field is 16 bits wide, so without an extension mechanism, the maximum advertised value is only 65,535 bytes. On a connection with a large RTT and high-speed link, 65,535 bytes can be far too small to keep the path full of data.

TCP solves this limit with the **Window Scale** option. Both endpoints negotiate a scaling factor during the handshake; afterward, the 16-bit Window value is interpreted according to the agreed factor. As a result, the receiver can advertise much larger windows suited for paths with a high **Bandwidth-Delay Product (BDP)**.

Within the NETWORK_PROTOCOL_TCP_UDP module, you must distinguish TCP's receive window from the sender-managed congestion window. Window Scale expands the representable range of the receive window (rwnd); it does not automatically increase the congestion window (cwnd), does not increase link speed, and does not automatically allocate additional memory. Real performance still depends on RTT, buffers, applications, congestion control, and the capabilities of both endpoints.

## 1. What Role Does the Receive Window Play?

TCP is a reliable byte-stream protocol. The receiver must have a buffer to store received data before the application reads it. If the sender transmits faster than the application reads, the buffer can fill up. To prevent this, the receiver advertises a **Receive Window (rwnd)** in the TCP header.

rwnd tells the sender how many additional bytes the receiver can accept in sequence space. When the application reads data from the socket, more buffer space becomes free and the receiver can advertise a larger window. If the buffer is nearly full, the receiver advertises a smaller window; if no space remains, it can advertise a window of 0.

The sender must obey both flow control and congestion control. A general model of the limit on unacknowledged data in flight on the network is:

\[
SendLimit = \min(rwnd,\ cwnd)
\]

Where:

- **rwnd** is advertised by the receiver, protecting the receiving host's buffer.
- **cwnd** is maintained by the sender, regulating data volume on the network path to curb congestion.
- **FlightSize** is the amount of data sent but not yet acknowledged; new data can only be sent when room remains within the effective limit.

If rwnd is smaller than cwnd, flow control limits the sending rate. If cwnd is smaller than rwnd, congestion control limits the sending rate. Therefore, increasing rwnd via Window Scale only helps when the receive window is truly the bottleneck.

## 2. What Is the Bandwidth-Delay Product (BDP)?

The **Bandwidth-Delay Product (BDP)** is the product of a path's bandwidth and its round-trip time (RTT). It represents the amount of data that needs to be in transit on the path to fully utilize the bandwidth during one RTT cycle.

When bandwidth is in bits/second and RTT is in seconds, the result is in bits. Divide by 8 to convert to bytes:

\[
BDP\ (bytes) = \frac{Bandwidth\ (bits/s)\times RTT\ (s)}{8}
\]

For example, a path with 10 Gbit/s bandwidth and 80 ms RTT:

\[
BDP = \frac{10,000,000,000 \times 0.08}{8}
     = 100,000,000\ bytes
\]

That is roughly 100 MB in decimal units. You can picture the path as a pipe: bandwidth determines how much data can flow past per second, while RTT determines how long data takes to complete one round trip. The faster the link and the larger the RTT, the more data must be in flight on the path simultaneously.

~~~text
Sender                                      Receiver
  |                                            |
  |--------- data in transit on network ------>|
  |                                            |
  |<---------------- ACK ----------------------|
  |                                            |
  <----------------- one RTT ------------------>

BDP = amount of data that needs to be "on the wire"
      to keep the link busy during one RTT.
~~~

To achieve throughput close to path bandwidth, TCP typically needs sufficient data in flight, with both receive and congestion windows large enough relative to BDP. This is a necessary condition in the simplified model; the application must still have data to send, the receiver must read fast enough, and the network must not be constrained by other bottlenecks.

## 3. Why Can a 65,535-Byte Window Be Too Small?

The basic Window field in the TCP header is 16 bits. The largest representable value is:

\[
2^{16}-1 = 65,535\ bytes
\]

If Window Scale is not negotiated, rwnd cannot advertise beyond this level. With an 80 ms RTT, the theoretical throughput limit imposed by the receive window can be estimated as:

\[
Throughput \approx \frac{65,535 \times 8}{0.08}
               \approx 6.55\ Mbit/s
\]

This is an approximate upper bound assuming one RTT of data in flight and rwnd as the bottleneck; actual throughput can be lower due to headers, ACKs, congestion window, application behavior, packet loss, and other limits.

Compare this with the 10 Gbit/s, 80 ms RTT example having a BDP of roughly 100 MB. A 65,535-byte window is more than a thousand times smaller than the BDP. The sender would have to wait for ACKs to free space in the receive window before sending more data, even though the physical link has massive unused capacity.

This phenomenon is common on high-speed links, intercontinental WANs, satellite links, or routes with long RTTs. Even data-center networks can have a notable BDP if link speeds are very high.

## 4. How Does Window Scale Expand the Window Field?

TCP Window Scale is defined in RFC 7323. It is a TCP option exchanged in the SYN segments of the handshake. The option consists of:

- Kind = 3.
- Length = 3 bytes.
- Shift count (S) with a value from 0 to 14.

After successful negotiation, the 16-bit value in the Window field of non-SYN segments is multiplied by a factor of \(2^S\) to derive the actual receive window:

\[
rwnd = WindowField \times 2^S
\]

For example, if the Window field has a value of 50,000 and the shift count is 11:

\[
rwnd = 50,000 \times 2^{11}
     = 102,400,000\ bytes
\]

The advertised value is then approximately 102.4 MB, far larger than the 65,535-byte limit of the basic field.

The maximum shift count is 14. Hence, the largest 16-bit Window value can format-wise represent a maximum window of:

\[
65,535 \times 2^{14}
= 1,073,725,440\ bytes
\]

That is nearly 1 GiB. This is the theoretical representation limit of the option; it does not mean the OS automatically allocates nearly 1 GiB of buffer per connection.

## 5. Both Endpoints Must Negotiate Window Scale

Window Scale is negotiated during the handshake because each endpoint must announce how to interpret the Window field that it itself sends to the peer.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + Window Scale (shift C)
    S-->>C: SYN-ACK + Window Scale (shift S)
    C->>S: ACK
    Note over C,S: If both sides sent the option,<br/>Window Scale is used for the connection
    S-->>C: ACK + Window field interpreted using shift S
    C->>S: Data + Window field interpreted using shift C
~~~

Key rules:

1. Each endpoint sends a shift count in the SYN it originates. That shift count applies to Window values advertised by that endpoint later.
2. Both endpoints must send the Window Scale option in their respective SYN segments for scaling to be enabled on the connection.
3. If one endpoint omits the option, the connection does not use Window Scale and the receive window is limited by the basic 16-bit field.
4. The Window field in the SYN segments themselves is not scaled. Multiplication by the scale factor applies only to non-SYN segments after negotiation.
5. Each direction can have a different shift count because the two endpoints' buffers and receive window policies do not have to match.

Window Scale is not a value repeated in every packet. Both endpoints store the negotiated shift count and use it to interpret the Window field in subsequent segments.

If a connection is already established without negotiating Window Scale, this option cannot be enabled mid-stream for that connection. To use scaling, a new TCP connection must be established with the option sent in the handshake.

## 6. Calculating the Needed Shift Count from BDP

Suppose a receiver wants to advertise a window at least equal to the BDP. We need to pick a shift count S such that:

\[
65,535 \times 2^S \ge BDP
\]

For a BDP of 100,000,000 bytes:

- Shift 10 yields a maximum window of \(65,535 \times 1,024 = 67,107,840\) bytes, which is not enough.
- Shift 11 yields a maximum window of \(65,535 \times 2,048 = 134,215,680\) bytes, which can represent 100 MB.

Thus, a shift count of 11 is the smallest level capable of representing a window at least equal to BDP in this example. The receiver must still have a sufficiently large buffer and actually advertise a corresponding Window value.

Some other BDP examples:

| Bandwidth | RTT | Approximate BDP |
|---:|---:|---:|
| 100 Mbit/s | 40 ms | 0.5 MB |
| 1 Gbit/s | 80 ms | 10 MB |
| 10 Gbit/s | 80 ms | 100 MB |
| 10 Gbit/s | 150 ms | 187.5 MB |

BDP grows linearly with bandwidth and RTT. If RTT doubles while bandwidth stays constant, the amount of data needed in flight also doubles. If bandwidth increases tenfold while RTT stays constant, BDP increases tenfold.

## 7. Window Scale Does Not Automatically Create More Memory

Window Scale only extends how the rwnd value is represented in the TCP header. The actual receive window remains bounded by socket buffers, OS memory, and the application's read rate.

For example, two endpoints negotiated a shift count of 11, so the format allows advertising large windows. Yet if the receiver only has 8 MB of free buffer, it cannot advertise 100 MB of receivable space. Depending on the OS, buffers may be autotuned within configured limits or explicitly set by the application.

If the application reads the socket slowly, the receive buffer can fill up and rwnd decreases. If the application stops reading completely, the receiver can advertise zero window. The sender then pauses sending new data until the receiver sends a window update indicating room is available.

Large windows also consume resources. If a server handles tens of thousands of concurrent connections, allowing each connection to hold huge buffers can create severe memory pressure. Configuration must balance per-connection throughput against total connection count.

## 8. Linux: Checking Window Scale and Receive Buffers

On Linux, you can check Window Scale support status:

~~~bash
sysctl net.ipv4.tcp_window_scaling
~~~

An enabled value indicates the kernel permits using Window Scale. The option must be enabled when the connection handshakes to take effect; changing the setting does not cause an already established connection to renegotiate.

View TCP receive buffer limits:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

On Linux, tcp_rmem typically displays three values corresponding to minimum, default, and maximum TCP receive buffer sizes. tcp_moderate_rcvbuf controls receive buffer autotuning where supported. How the kernel uses buffers also depends on kernel version, memory pressure, application behavior, and other socket limits.

You can inspect TCP socket info:

~~~bash
ss -ti
ss -tinm
~~~

Displayed fields depend on kernel and iproute2 versions. Info such as RTT, congestion window, receive space, or socket memory helps assess whether the limit lies in the receive buffer, congestion control, or elsewhere.

Do not blindly crank buffers up to the maximum. Measure BDP, observe throughput and RTT, and tune incrementally in a representative environment. For systems with many connections, measure total memory usage under increasing load.

## 9. Measuring Throughput on High-BDP Connections

iperf3 can generate test TCP streams between two hosts. Run the server on the receiving end:

~~~bash
iperf3 -s
~~~

From the sending side, run the test:

~~~bash
iperf3 -c 198.51.100.10 -t 30
~~~

Replace the example address with your test host's address. You can compare a single stream against multiple parallel streams:

~~~bash
iperf3 -c 198.51.100.10 -t 30 -P 4
~~~

If multiple streams achieve significantly higher aggregate throughput than one stream, a single connection may not be fully saturating the path. Causes can involve cwnd, rwnd, BDP, CPU, pacing, packet loss, or buffer configuration. Faster parallel streams do not prove Window Scale is disabled; inspect the handshake and advertised windows directly.

To test using a specific socket buffer request, iperf3 supports the -w option on applicable versions:

~~~bash
iperf3 -c 198.51.100.10 -t 30 -w 16M
~~~

This option requests a socket buffer as supported by iperf3 and the OS; the system may still enforce limits. Do not run tests on production links without authorization, as they generate heavy traffic load.

## 10. Reading Window Scale in Wireshark

When capturing packets, check both the client's SYN and the server's SYN-ACK. Under TCP Options, locate **Window Scale** and note the shift count each endpoint advertises.

Some useful display filters:

~~~text
tcp.options.wscale.shift
tcp.window_size_value
tcp.window_size
tcp.analysis.window_full
tcp.analysis.zero_window
tcp.analysis.window_update
~~~

In Wireshark, tcp.window_size_value typically represents the raw value in the Window field; tcp.window_size is the calculated window value after scaling when negotiation info is available. Inspect packet details to confirm the shift count advertised by the specific endpoint sending the ACK.

A capture reading workflow:

1. Find the initial SYN and check whether the Window Scale option is present.
2. Find the SYN-ACK and check whether the other side also sent the Window Scale option.
3. Record each side's shift count; each shift count applies to the Window field sent by that side.
4. Pick an ACK after the handshake and read both the raw and scaled Window values.
5. Track window updates, zero windows, and intervals where the receiver is not reading data.
6. Compare rwnd against cwnd and FlightSize if tools or endpoints provide them.

If the capture started after the handshake, there may not be enough information to determine whether scaling was negotiated. In that case, recapture from connection setup or inspect socket info on the endpoint.

## 11. Distinguishing Receive Window Limits from Congestion Window Limits

A high-BDP connection can still transfer slowly even when Window Scale has been negotiated. Several causes:

- **Small rwnd:** low receiver buffer, slow-reading application, or the OS does not grow the receive buffer large enough.
- **Small cwnd:** congestion control has not grown the window enough, or recently shrank due to packet loss.
- **High RTT:** the same data window yields lower throughput as RTT increases.
- **Packet loss:** retransmissions and congestion control can lower the sending rate.
- **Application does not supply enough data:** the sender lacks new data to fill the pipe.
- **CPU or NIC limit:** the sender/receiver cannot process packets at the required rate.
- **Intermediate device limits:** firewalls, proxies, shaping, or tunnels can cap throughput.

Simplified throughput model:

\[
Throughput \lesssim \frac{\min(cwnd,\ rwnd)}{RTT}
\]

This expression assumes data is always ready to send and ignores overhead, pacing, packet loss, processing time, and other limits. It helps check whether the effective window is large enough relative to BDP, though it does not replace real measurements.

Window Scale only addresses the representation limit of rwnd. If cwnd remains smaller than BDP, increasing rwnd will not by itself bring throughput up to link bandwidth. Conversely, if cwnd is large enough but rwnd is small, receiver flow control is the bottleneck.

## 12. Zero Window and Window Update

When the receive buffer fills, the receiver may advertise Window equal to 0. The sender stops transmitting new data on the normal stream and waits for the receiver to announce the window has reopened. When the application reads data and frees buffer space, the receiver sends a **Window Update** advertising new capacity.

If the receiver fails to send a window update promptly, the sender may have to use **zero-window probes** per TCP rules to check whether the window has reopened. This mechanism differs from retransmission due to lost data.

Window Scale also applies to advertised window values after negotiation. A Window field value of 0 still represents a window of 0 after scaling. A scaling factor cannot turn a full buffer into an empty one.

In Wireshark, indicators such as zero window, window update, and zero-window probe help identify that the receiver is not consuming data fast enough. You should also inspect application logs, socket read rates, memory, and CPU on the receiver.

## 13. Oversized Buffers and Latency

Increasing the receive buffer may be necessary to utilize high-BDP paths, but large buffers are not always beneficial. If the application reads slowly and data queues for long durations in sockets or network queues, wait times can climb. In networks with overly deep queues, this phenomenon is associated with **bufferbloat**.

Some principles:

- Choose buffers large enough to meet target BDP and reasonable load fluctuations.
- Monitor RTT when idle and under load; sharply rising RTT under load can signal queue buildup.
- Use appropriate congestion control and queue management in the network to curb buffer-induced latency.
- Avoid setting huge maximum buffers for every socket when concurrent connection counts are high.
- Verify that the application reads sockets frequently and processes data at the required rate.

A large receive buffer does not directly force TCP to send that entire capacity immediately. The sender remains bounded by cwnd and available data. However, it allows more data to be received and queued if the sender can transmit; therefore, both latency and throughput must be monitored.

## 14. Common Mistakes

- **Thinking Window Scale makes the Window field wider than 16 bits:** incorrect. The field stays 16 bits; the value is multiplied by the negotiated factor.
- **Only one endpoint needs to send Window Scale:** incorrect. Both endpoints must send the option in their respective SYNs for scaling to be used.
- **Applying scaling to the Window field in SYN:** incorrect. Window values in SYN are not scaled.
- **Thinking the shift count is the allocated buffer size:** incorrect. The shift count only sets the interpretation factor; actual buffers depend on the OS and application.
- **Increasing rwnd means increasing cwnd:** incorrect. rwnd is flow control, cwnd is congestion control.
- **Thinking BDP equals link speed:** incorrect. BDP is bandwidth multiplied by RTT and represents the amount of data needed in flight.
- **Increasing buffers without limit to raise throughput:** can cause memory pressure and increase latency as queues build up.
- **Not seeing Window Scale in a mid-session capture and concluding scaling is absent:** the capture may have started after the handshake; inspect SYN/SYN-ACK or the endpoint.
- **Seeing one stream slow and four streams faster and blaming Window Scale:** many other factors such as cwnd, CPU, pacing, loss, and application behavior also affect results; check window negotiation and socket stats directly.

## 15. Key Takeaways

- BDP equals bandwidth multiplied by RTT; it represents the amount of data needed on the wire to keep a high-speed path busy during one RTT.
- The basic TCP Window field is 16 bits, capping at 65,535 bytes unless Window Scale is negotiated.
- Window Scale uses a TCP option in SYN to expand interpretation of the Window field by a factor of \(2^S\), with S from 0 to 14.
- Each endpoint advertises the shift count for the receive window it sends; both sides must negotiate it for scaling to take effect.
- The Window field in SYN is not scaled; post-handshake non-SYN segments use the negotiated factor.
- Window Scale expands rwnd; it does not increase cwnd or automatically allocate buffers.
- To utilize high-BDP paths, both rwnd and cwnd must be large enough, and the applications must supply/consume data fast enough.
- Large buffers must be balanced against memory and latency; monitor RTT, zero windows, and window updates to detect receiver bottlenecks.
- When troubleshooting, inspect Window Scale in SYN/SYN-ACK, raw and scaled Window values, socket buffers, cwnd, RTT, and measured throughput.

When a high-speed, long-RTT connection fails to reach expected throughput, calculate BDP first, then determine whether the limit lies in rwnd, cwnd, or endpoint processing capacity. Window Scale allows TCP to represent a sufficiently large receive window; real gains only appear when buffers, applications, and congestion control also meet the path's demands.
