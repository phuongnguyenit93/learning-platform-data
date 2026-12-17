# Congestion Window, Receive Window, and Bytes in Flight

TCP cannot transmit data continuously while ignoring the receiver's capacity or network conditions. It uses two independent window limits: the **Receive Window (rwnd)** advertised by the receiver to protect its own buffer, and the **Congestion Window (cwnd)** maintained by the sender to avoid overloading the network path. The amount of data already sent but not yet acknowledged also governs how much new data can be put onto the wire.

In a TCP connection, the amount of data awaiting acknowledgment is commonly called **FlightSize** or bytes in flight. At a high level, the sender must respect the smaller of cwnd and rwnd. Only the remaining space after subtracting bytes in flight can be used to transmit additional data.

After this lesson, you will be able to distinguish flow control from congestion control, calculate the effective sending limit, interpret cwnd/rwnd/FlightSize examples, explain ACK clocking and the bandwidth-delay product, and use network tools to determine whether a connection is limited by the receiver or by the network path.

## 1. Three Quantities to Track

### Congestion Window (cwnd)

**cwnd** is the limit maintained by TCP on the sender side for the amount of unacknowledged data allowed on the network path. It is internal sender state; TCP does not send a field named cwnd in the header to the peer.

cwnd reflects the congestion control algorithm's estimate of how much data the network can safely handle. It can increase upon successful transmission and ACK arrival, or decrease when TCP detects congestion signals such as packet loss or ECN congestion marking.

### Receive Window (rwnd)

**rwnd** is the receive window advertised by the receiver in the Window field of the TCP header. It indicates how much additional data the receiver can accept into its buffer at the time of advertisement, relative to the next byte the receiver expects.

rwnd changes based on available buffer space and how fast the application reads data. When the application reads quickly, buffer space is freed and the receiver can advertise a larger window. When the application reads slowly or stops reading, the window can shrink, even down to 0.

### FlightSize (Bytes in Flight)

**FlightSize** is the amount of data that has been sent but not yet cumulatively acknowledged. In a simplified model, it can be viewed as the total TCP bytes awaiting ACK. It is not the number of bytes the application just passed to a single write() call, nor is it necessarily the exact number of bytes physically between two routers at the moment of observation.

In recovery algorithms with SACK, the sender may maintain an additional estimate such as Pipe to track data still considered in transit on the network. Thus, FlightSize and Pipe play related roles but are not always the exact same quantity.

| Quantity | Maintained/advertised by? | Purpose |
|---|---|---|
| cwnd | Sender, internal TCP state | Limits unacknowledged data to control congestion |
| rwnd | Receiver advertised via TCP Window | Protects receive buffer, provides flow control |
| FlightSize | Sender estimate from unacknowledged data | Shows how much window capacity is currently used |

## 2. Effective Sending Limit

At a basic level, TCP limits unacknowledged data to the smaller of cwnd and rwnd:

~~~text
EffectiveWindow = min(cwnd, rwnd)
~~~

The amount of additional new data that can be sent is estimated by:

~~~text
SendableData = max(0, min(cwnd, rwnd) - FlightSize)
~~~

This formula is a practical model for understanding the two window limits. In real implementations, how many bytes can be sent also depends on available application data, sequence numbers, segment sizing, pacing, recovery algorithms, and other TCP rules.

### Example 1: Congestion Window Is the Smaller Limit

Suppose:

- cwnd = 48 KiB
- rwnd = 64 KiB
- FlightSize = 32 KiB

The effective limit is:

~~~text
min(48 KiB, 64 KiB) = 48 KiB
~~~

Amount of additional data that can be sent:

~~~text
48 KiB - 32 KiB = 16 KiB
~~~

The receiver can accept another 64 KiB, but the sender is only allowed 48 KiB unacknowledged under cwnd. Therefore, at this moment, congestion control is the tighter limit.

### Example 2: Receive Window Is the Smaller Limit

Suppose:

- cwnd = 80 KiB
- rwnd = 24 KiB
- FlightSize = 20 KiB

The effective limit is 24 KiB. Amount of additional data that can be sent:

~~~text
24 KiB - 20 KiB = 4 KiB
~~~

The network path could handle more data according to cwnd, but the receiver only advertises 24 KiB. Here, flow control is the tighter limit.

### Example 3: No Space Left in Receive Window

If rwnd = 24 KiB and FlightSize is already 24 KiB, the sender cannot put more new data into the receive window until it receives an ACK or an appropriate window update. This does not automatically mean the network is congested; the receiver may simply have not read data from its buffer yet.

## 3. Flow Control and Congestion Control Solve Different Problems

**Flow control** protects the receiver. It prevents the sender from pushing too much data and overflowing the receive buffer. rwnd is the direct signal of this mechanism.

**Congestion control** protects the network along the path. Multiple concurrent flows can cause router queues to grow, latency to rise, and packets to be dropped. cwnd helps the sender adjust unacknowledged data according to signals observed by TCP.

| Question | Flow control | Congestion control |
|---|---|---|
| Protects whom/what? | Receiver's buffer | Links and queues along the network path |
| Primary limit | rwnd | cwnd |
| Key signals | Window advertised by peer | ACKs, packet loss, ECN, and sender algorithm |
| Bottleneck example | Receiving application reads socket too slowly | Overloaded router or link experiencing congestion loss |

Both mechanisms operate simultaneously. A connection can have a very large rwnd yet a small cwnd because the network is showing signs of congestion. Conversely, cwnd can be large while rwnd is small because the receiving application has not consumed data.

Do not conclude "the network is slow" solely because the sender stops transmitting segments. Determine whether the blocking limit is rwnd, cwnd, lack of application data to send, or another factor.

## 4. ACKs Free Capacity and Drive Transmission Pacing

As the sender transmits data, FlightSize increases. When the cumulative ACK advances, a portion of data is acknowledged and no longer occupies space in the unacknowledged data count. The sender can inject more data into the window if both cwnd and rwnd allow it.

~~~text
Before ACK:
cwnd = 40 KiB
rwnd = 64 KiB
FlightSize = 40 KiB
SendableData = 0 KiB

After ACK acknowledges 12 KiB:
FlightSize = 28 KiB
SendableData = min(40, 64) - 28 = 12 KiB
~~~

ACKs therefore serve two related roles:

- Confirming contiguous data arrival, allowing the sender to update FlightSize.
- Providing a feedback clock so the sender can pace its transmission rate.

The idea of the sender transmitting data, receiving ACKs, and transmitting more data in response is called **ACK clocking**. It ties the rate of data injected into the network to the rate at which acknowledgments return. Pacing can further spread transmissions more evenly over time rather than sending an entire burst at once.

ACK clocking does not mean one ACK always triggers exactly one segment. A single ACK can acknowledge multiple segments; delayed ACKs, SACK, pacing, and the congestion control algorithm make actual sending cadence more complex.

## 5. cwnd Changes Under Congestion Control

cwnd is not a constant. TCP adjusts it based on network feedback. Different algorithms have different growth and reduction rules; below is the classic model for understanding the principles.

### Slow Start

At connection startup or after certain timeout events, cwnd is initialized according to the TCP implementation's rules. During slow start, cwnd grows rapidly on ACKs that acknowledge new data. In the classic model, it increases by roughly one MSS per new ACK, leading to roughly doubling every RTT when sufficient ACKs arrive.

Slow start does not mean sending immediately at maximum speed. cwnd still caps unacknowledged data and scales up with feedback.

### Congestion Avoidance

Once cwnd reaches the slow start threshold (ssthresh), the classic algorithm transitions to congestion avoidance, increasing cwnd more conservatively—typically about one MSS per RTT in TCP Reno's AIMD model.

### When Packet Loss Is Detected

Packet loss may be detected via duplicate ACKs, SACK, or a retransmission timeout. In classic TCP Reno:

- Fast retransmit may trigger after enough duplicate ACKs.
- Fast recovery reduces the congestion window according to Reno's rules and continues transmitting at a lower rate.
- RTO usually triggers a stronger reaction, resetting cwnd to a small initial level and restarting slow start.

Modern algorithms such as CUBIC or BBR adjust differently. Some use time-based growth curves or bandwidth/RTT estimation rather than following Reno's exact rules. Therefore, cwnd values and curves in textbook examples do not describe every operating system.

### ECN

If both endpoints and network devices support Explicit Congestion Notification (ECN), routers can mark packets to signal congestion rather than only dropping them. TCP can react to ECN signals by reducing its rate or cwnd according to its algorithm. ECN does not replace flow control; it supplies an additional signal for congestion control.

## 6. Bandwidth-Delay Product Shows How Much Data Must Be on the Wire

The **Bandwidth-Delay Product (BDP)** is the product of bandwidth and round-trip time (RTT) or path delay under the path model. For typical TCP window calculations, multiply bandwidth in bits/second by RTT in seconds and divide by 8 to convert to bytes:

~~~text
BDP (bytes) = Bandwidth (bits/s) × RTT (s) / 8
~~~

BDP estimates how much data needs to be in flight to fully utilize a link's capacity under ideal conditions.

For example, a path with 100 Mbit/s bandwidth and 40 ms RTT:

~~~text
BDP = 100,000,000 × 0.040 / 8
    = 500,000 bytes
    ≈ 488.3 KiB
~~~

If the effective window is much smaller than the BDP, the sender cannot keep enough data in flight to keep the pipe continuously busy. If both cwnd and rwnd are large enough yet throughput stays low, examine packet loss, pacing, the application, CPU, server limits, and link quality.

To utilize a path, the effective window generally needs to be large enough relative to BDP. However, enlarging the window does not automatically increase throughput indefinitely; it still depends on congestion control, receive capacity, packet loss, and other bottlenecks.

## 7. Window Scaling and the 16-Bit Limit

The Window field in the TCP header is 16 bits wide, so its maximum raw value is 65,535 bytes. On high-BDP paths, a 64 KiB window can be far too small to keep enough data in flight.

The TCP Window Scale option lets both ends negotiate a scaling shift count in the SYN segments of the handshake. After negotiation, the window field in regular segments is interpreted as:

~~~text
Effective receive window = Window field × 2^scale
~~~

The scale factor is negotiated independently for each direction. The Window field inside the SYN segments themselves is not scaled; scaled values apply after the handshake according to TCP rules.

Window scaling allows receive windows much larger than 65,535 bytes, suited for high-bandwidth, long-RTT connections. If one endpoint does not advertise or support this option during the handshake, the connection is restricted to an unscaled window.

When analyzing in Wireshark, distinguish the raw Window field value in the header from the scaled window. Seeing a small raw value does not prove the actual rwnd is small if Window Scale was negotiated.

## 8. Zero Window and Persist Behavior

If the receive buffer has no room left, the receiver can advertise **rwnd = 0**. This is a flow control notice telling the sender to temporarily stop sending normal data into the receive buffer.

This typically happens when:

- The receiving application stops reading from the socket.
- The application processes data slower than it arrives.
- Socket buffers are small or a large amount of data awaits application consumption.
- The receiving process is hung or overloaded.

Upon receiving a zero window, the sender pauses sending new data per the receive window and may send **zero-window probes** via the persist mechanism to check when the window reopens. The persist timer prevents both ends from deadlocking indefinitely if a window update is lost.

Zero window differs from packet loss:

- Zero window is an explicit signal from the peer that its receive buffer currently has no space.
- Packet loss means data or ACKs failed to reach their destination; the sender typically infers it from ACKs, retransmissions, or timeouts.
- Zero window primarily reflects flow control; congestion loss primarily drives congestion control.

Once the receiving application reads data and frees buffer space, it can advertise a window update greater than 0. The sender can then resume transmitting.

## 9. Combined Example: Identifying Which Limit Is Blocking

A client transfers a file to a server. At a given moment, estimated values are:

| Quantity | Value |
|---|---:|
| cwnd | 96 KiB |
| rwnd | 32 KiB |
| FlightSize | 28 KiB |
| EffectiveWindow | 32 KiB |
| SendableData | 4 KiB |

The receiver is the tighter limit. Even though the congestion window allows up to 96 KiB unacknowledged, the sender is only allowed 32 KiB in the receive window. FlightSize already occupies 28 KiB, leaving only 4 KiB of sendable capacity.

If the server application reads the socket slowly, rwnd may shrink further. When rwnd hits 0, the sender stops sending new data and may transmit zero-window probes. In this case, increasing cwnd will not solve the problem; you must investigate why the receiving application is not consuming data.

Conversely, if rwnd is 128 KiB, cwnd is 24 KiB, and FlightSize is 24 KiB, the congestion window is the limit. Inspect RTT, ACKs, retransmissions, ECN, and the congestion control algorithm instead of focusing on receive buffers.

## 10. Observing on Linux

The `ss` command can display internal TCP socket state, depending on kernel version and permissions:

~~~bash
# Inspect detailed TCP connection information
ss -tin

# Filter connections to a specific peer address
ss -tin dst 203.0.113.20

# View overall TCP statistics
nstat -az
~~~

Detailed `ss` output may include metrics such as RTT, cwnd, retransmissions, delivery rate, and buffer details. Not all kernel/`ss` versions display the exact same fields. This reflects the view from the host running the command; to inspect peer state, observe on the peer or via packet captures.

## 11. Observing on Windows and Wireshark

Windows can display TCP endpoints and state via PowerShell:

~~~powershell
# View established TCP connections
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# View overall TCP statistics
Get-NetTCPStatistics
~~~

These commands are useful for identifying connections and checking aggregate counters. They do not directly expose per-socket cwnd the way some Linux tools can; use packet captures or deeper diagnostic tools for further analysis.

In Wireshark, helpful display filters include:

~~~text
# Window equals 0
tcp.window_size_value == 0

# Wireshark detected zero window
tcp.analysis.zero_window

# Receive window update
tcp.analysis.window_update

# Segment filling the window per Wireshark analysis
tcp.analysis.window_full

# Bytes in flight estimated by Wireshark
tcp.analysis.bytes_in_flight

# Identified retransmissions
tcp.analysis.retransmission
~~~

Filter names may vary across Wireshark versions. Use autocomplete or expand TCP details to verify field names. In particular, `bytes_in_flight` is inferred by Wireshark from the trace; it is not a direct measurement of the sender's internal cwnd.

## 12. Diagnostic Workflow When TCP Sends Slowly

When a TCP flow has low throughput, analyze in order:

1. **Identify endpoints and data direction:** select the exact TCP stream, source/destination IPs and ports.
2. **Check the receive window:** is rwnd shrinking or hitting 0? Are there subsequent window updates?
3. **Check bytes in flight:** is bytes in flight consistently hitting a ceiling?
4. **Look for packet loss:** are there duplicate ACKs, SACKs, retransmissions, or RTOs?
5. **Check RTT and ACK clocking:** are ACKs arriving steadily, or is RTT spiking abnormally?
6. **Check cwnd if possible:** on Linux use `ss -ti`; remember cwnd is internal sender state.
7. **Check the receiving application:** is the process reading the socket fast enough, or are CPU/buffers overloaded?
8. **Check the network path:** inspect bandwidth, RTT, ECN, queues, and intermediate devices.

Common interpretations:

- rwnd drops to 0 with zero-window probes: focus on the receiving application and socket buffers.
- rwnd is large while bytes in flight and cwnd are small: the sender may be limited by congestion control or the application is not supplying data fast enough.
- Retransmissions rise and ACKs advance slowly: investigate packet loss, congestion, and path issues.
- cwnd is large and rwnd is large yet throughput is low: inspect RTT/BDP, pacing, application behavior, CPU, and non-TCP limits.

Do not conclude a root cause from a single metric. Correlate timestamps, both directions of traffic, and metrics from both ends.

## 13. Common Misconceptions

- **cwnd is not rwnd.** cwnd protects the network; rwnd protects the receive buffer.
- **cwnd is not a field in the TCP header.** It is internal sender state.
- **FlightSize is not the total application data sent over the whole session.** It only describes data currently awaiting acknowledgment under the TCP model.
- **The sending limit is min(cwnd, rwnd).** Enlarging one window does not help if the other window is smaller.
- **An advancing ACK does not mean the application has processed the data.** An ACK confirms arrival at the receiving TCP stack.
- **Zero window is not the same as packet loss.** Zero window is a flow control signal from the peer.
- **The raw Window field may be scaled.** Always check the Window Scale option in the handshake.
- **BDP is an estimation tool, not a guaranteed actual rate.** Packet loss, pacing, application behavior, and congestion control still affect throughput.

## Self-Check

1. cwnd = 64 KiB, rwnd = 48 KiB, and FlightSize = 32 KiB. Under the basic model, how much more data can the sender put into the window?
2. A connection has a large cwnd, yet rwnd is 0. Why must the sender still stop sending new data?
3. Why does an ACK free space in FlightSize and pace subsequent data?
4. A path has 200 Mbit/s bandwidth and 20 ms RTT. Approximately how many bytes is the BDP?
5. Wireshark shows zero window. Which component should you inspect before adjusting congestion control?

**Answer hints:** (1) EffectiveWindow = min(64, 48) = 48 KiB; SendableData = 48 - 32 = 16 KiB. (2) rwnd is advertised by the receiver to protect its buffer; a zero receive window forbids sending additional normal data regardless of how large cwnd is. (3) ACKs confirm received bytes, reducing unacknowledged data; the sender can transmit more if cwnd and rwnd have room. (4) 200,000,000 × 0.020 / 8 = 500,000 bytes, approximately 488.3 KiB. (5) Inspect the receiving application, socket read rate, and receive buffers; zero window is a flow control signal.