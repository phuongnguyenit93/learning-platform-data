# Bandwidth–Delay Product and Required Window Size

A link with very high bandwidth can still deliver low TCP speed if latency is high and the amount of data allowed in transit concurrently is too small. The cause is often related to the **Bandwidth–Delay Product (BDP)**: the amount of data that can be in transit on the link during one round-trip time (RTT).

TCP must keep enough bytes in flight so the pipe does not go empty while waiting for ACKs to return. If the send window is smaller than the BDP, the sender may have to wait for ACKs before sending more data, leaving part of the bandwidth unused. Therefore, when optimizing TCP over high-RTT networks, you must examine the receive window size, congestion window, TCP window scaling, and socket buffers.

In the NETWORK_PROTOCOL_TCP_UDP module, this lesson explains the relationship between bandwidth, RTT, and throughput; how to calculate BDP; the difference between the receive window (rwnd) and congestion window (cwnd); and how to inspect windows in the operating system and Wireshark. After this lesson, you will be able to estimate the amount of data needed in flight on a link, recognize the 64 KiB window limit, and diagnose when TCP is not fully utilizing available bandwidth.

## 1. What is BDP?

**Bandwidth–Delay Product** is the product of a link's bandwidth and the delay along that path. In TCP, we commonly use RTT (Round-Trip Time) to estimate the amount of data that needs to be allowed in transit concurrently on the link:

~~~text
BDP (bits)  = bandwidth (bits/second) × RTT (seconds)
BDP (bytes) = bandwidth (bits/second) × RTT (seconds) ÷ 8
~~~

For example, a link with 1 Gbit/s bandwidth and 40 ms RTT:

~~~text
BDP = 1,000,000,000 bit/s × 0.040 s
    = 40,000,000 bits
    = 5,000,000 bytes
    = 5 MB (approximately 4.77 MiB)
~~~

This means around 5 MB of data can be in transit or waiting for ACKs to return within one RTT when the link is fully utilized. BDP is not the size of a single packet or TCP segment; it is the amount of data in flight needed to keep the link continuously busy.

### BDP Examples by Bandwidth and RTT

| Bandwidth | RTT | Approximate BDP |
|---:|---:|---:|
| 100 Mbit/s | 50 ms | 625 KB |
| 1 Gbit/s | 40 ms | 5 MB |
| 10 Gbit/s | 80 ms | 100 MB |

The KB/MB values in the table use decimal units. When configuring buffers, operating systems often display bytes or KiB/MiB; always check the units to avoid confusion.

## 2. Why Does a Small Window Reduce Throughput?

TCP sends data as a byte stream. The sender can transmit a certain number of bytes before needing further ACKs. The number of bytes allowed in transit on the link is bounded by the windows and transmission state.

If the effective window allows only 64 KiB of data in flight while the link's BDP is 5 MB, the sender cannot fill the pipe. After sending 64 KiB, the sender must wait for ACKs to advance before sending more.

A simple estimate for maximum window-limited throughput:

~~~text
Throughput ≈ window_bytes ÷ RTT_seconds
~~~

With a 65,535-byte window and a 40 ms RTT:

~~~text
Throughput ≈ 65,535 ÷ 0.040
           ≈ 1,638,375 bytes/s
           ≈ 13.1 Mbit/s
~~~

A 1 Gbit/s link can be capped around 13 Mbit/s in this example if the effective window cannot exceed 65,535 bytes. Actual speed also depends on congestion control, packet loss, the application, and protocol overhead.

~~~text
Link BDP:                   [-------------------------- 5 MB --------------------------]
64 KiB TCP window:          [-- 64 KiB --]

Most of the link capacity remains unfilled.
~~~

If the effective window reaches at least the BDP, the sender can keep enough data in flight to utilize the link continuously, provided congestion control and other components allow it.

## 3. Which Windows Limit the Amount of Data in Flight?

Two key TCP limits are:

- **Receive window (rwnd):** advertised by the receiver in the TCP header. It tells the sender how many bytes the receiver can still accept without overflowing its receive buffer. This is flow control.
- **Congestion window (cwnd):** state maintained by the sender according to the congestion control algorithm. It limits the amount of data in flight to avoid overloading the network. Cwnd is not transmitted directly in the TCP header.

Conceptually, the amount of data the sender can keep outstanding is typically bounded by the smaller of rwnd and cwnd:

~~~text
Effective send window ≈ min(rwnd, cwnd)
~~~

The sender also needs data from the application, sufficient send buffer space, pacing, and other constraints. The formula above describes the primary window limit, not a complete model of every TCP algorithm.

| Scenario | Primary Limit | What to Check |
|---|---|---|
| Small rwnd, large cwnd | Receiver-side flow control | Whether the receiving app reads fast enough and whether the receive buffer is large enough |
| Small cwnd, large rwnd | Sender-side congestion control | Loss, RTT, ECN, congestion control algorithm |
| Both are large but speed is low | Possibly another limit | CPU, disk, application, pacing, packet loss, or the link |
| Application does not supply data continuously | Application-limited | Data generation rate and application send queue |

You should not increase the receive buffer to solve an issue actually caused by a small congestion window. Conversely, changing congestion control will not fix a receiver advertising zero window because the application is not reading data.

## 4. How Does the Receive Window Protect the Receiver?

A TCP receiver advertises a receive window to indicate how much buffer space remains available. The sender must not send beyond this limit. As the receiving application reads data from the socket, buffer space is freed and the receiver can advertise a larger window.

~~~text
Sender                              Receiver
  |                                    |
  |------ TCP data ------------------->|
  |                                    | receive buffer fills
  |<----- ACK + advertised window -----|
  |                                    |
  |------ data within rwnd ----------->|
  |                                    | app reads from socket
  |<----- ACK + window update ---------|
  |                                    |
~~~

If the receiving application processes data slowly, the receive buffer can fill up. The receiver advertises progressively smaller windows and may eventually advertise a **zero window**. The sender pauses sending new data until the receiver signals that more space is available.

TCP has a persist mechanism so the sender probes when the receive window is 0, preventing a lost window update from causing the connection to wait indefinitely. A zero-window probe is not a retransmission caused by data loss, nor does it mean the congestion window is 0.

## 5. How Does the Congestion Window Protect the Network?

Cwnd is controlled by the sender and changes according to the congestion control algorithm. When starting to send, the sender is not necessarily allowed to put the entire BDP onto the network immediately. It increases the amount of data in flight according to the algorithm's rules, while reducing its sending rate when congestion is detected.

Signals that can affect cwnd:

- Packet loss or retransmission.
- Advancing ACKs and acknowledged data.
- ECN markings if used and negotiated.
- RTT and congestion signals tracked by the algorithm.

BDP indicates the window size needed to utilize a link with a given bandwidth and RTT. It does not mean the sender should force cwnd up to BDP regardless of network state. Congestion control still determines the safe sending level.

A connection with a 16 MB rwnd but a cwnd of only 500 KB will be limited by cwnd. A connection with a 16 MB cwnd but an rwnd of 500 KB will be limited by the receiver window. You must inspect both sides before drawing conclusions.

## 6. The TCP Window Field and the 65,535-Byte Limit

The TCP header has a 16-bit Window field. Without the Window Scale option, the largest advertised value is 65,535 bytes. On links with a much larger BDP, this limit reduces the maximum achievable throughput.

For example, at 1 Gbit/s and 40 ms RTT, BDP is about 5 MB. A 65,535-byte window is only about 1.3% of the BDP. The connection struggles to utilize the full bandwidth even though both the NIC and the link support 1 Gbit/s.

### Window Scaling

The TCP Window Scale option is defined to allow advertising a receive window larger than 65,535 bytes:

- Both endpoints negotiate the Window Scale option in the SYN segments of the handshake.
- Each endpoint advertises its own shift count.
- After negotiation, the 16-bit Window field in non-SYN segments is interpreted with a factor of 2 raised to the shift count.
- The maximum shift count is 14, allowing an advertised window of approximately 1 GiB.
- If the two endpoints do not negotiate Window Scale, the Window field remains capped at 65,535 bytes.

Example with a shift count of 7:

~~~text
Window field = 65,535
Scale factor = 2^7 = 128
Advertised window = 65,535 × 128
                  = 8,388,480 bytes
                  ≈ 8 MiB
~~~

Window Scale does not change the size of an individual TCP segment. It only expands how the advertised receive window value is interpreted. The option is negotiated independently in each direction of the connection.

An important detail: the Window value in SYN is not scaled; the negotiated shift count applies to subsequent segments according to TCP rules. Therefore, when reading a packet capture, do not multiply the Window value in SYN as if scaling were already in effect.

## 7. MSS, MTU, and BDP Are Three Different Concepts

These concepts are frequently confused:

- **MTU:** the network-layer packet size limit on a link.
- **MSS (Maximum Segment Size):** the maximum TCP data payload in a segment, excluding TCP/IP headers.
- **BDP:** the total amount of data that needs to be allowed in transit on the link within one RTT.
- **TCP window:** the limit on unacknowledged data that can be outstanding.

For example, if MSS is 1460 bytes and BDP is 5,000,000 bytes:

~~~text
Approximate equivalent segments needed in flight
≈ 5,000,000 ÷ 1,460
≈ 3,425 segments
~~~

This is only an estimate. Actual segments may be smaller than MSS, and segment count also depends on ACKs, loss, congestion control, pacing, and packet structure.

Increasing MSS does not replace increasing the window. Increasing the TCP window also does not allow exceeding the path MTU without appropriate fragmentation handling.

## 8. Calculating BDP in Practice

Use the achievable bottleneck bandwidth on the path and the measured RTT between the two endpoints. Convert units before multiplying:

1. Convert bandwidth to bits/second.
2. Convert RTT from milliseconds to seconds.
3. Multiply to get bits.
4. Divide by 8 to get bytes.
5. If needed, divide further by 1024 or 1,000,000 depending on the desired display unit.

### Example: 10 Gbit/s Connection, 80 ms RTT

~~~text
Bandwidth = 10,000,000,000 bit/s
RTT       = 0.080 s

BDP       = 10,000,000,000 × 0.080
          = 800,000,000 bits
          = 100,000,000 bytes
          = 100 MB (approximately 95.4 MiB)
~~~

For a single TCP flow to have a chance of filling this pipe, outstanding data must be able to approach 100 MB, unless limited by congestion control or another component. That may require sufficiently large receive buffers and memory limits on both ends.

### Example: Increasing RTT with Constant Bandwidth

On a 1 Gbit/s link:

| RTT | BDP |
|---:|---:|
| 5 ms | 625 KB |
| 20 ms | 2.5 MB |
| 40 ms | 5 MB |
| 100 ms | 12.5 MB |

The higher the RTT, the more outstanding bytes are needed to sustain the same speed. This is why data transfers over intercontinental or satellite links may require large windows even when nominal access speed is very high.

## 9. How Large Should Socket Buffers Be Set?

To utilize a high-BDP path, the receive window must be able to advertise enough space and the sender must be able to maintain enough outstanding data. Socket buffers are one of the related resources:

- The receive buffer holds arrived data that the application has not yet read.
- The send buffer holds data written by the application that the kernel has not finished sending or cannot yet free.
- The TCP stack can dynamically adjust buffers based on RTT, rate, and application behavior.

An initial rule of thumb is to ensure buffers can support at least the BDP for a bulk transfer flow, then measure in practice. However, not every OS needs manual configuration to match a single BDP number. Some stacks use autotuning and dynamic buffer allocation.

Do not set excessively large buffers for every socket without evaluating connection count. If 10,000 connections can each hold tens of MB, potential total memory usage becomes huge. You must balance throughput, connection count, memory pressure, and how fast the application actually consumes data.

## 10. Operating System Configuration and Autotuning

### Linux

Linux provides TCP buffer parameters and window scaling support. You can inspect the current configuration:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_window_scaling
~~~

`tcp_rmem` and `tcp_wmem` describe the minimum, default, and maximum TCP buffer levels configured in the kernel. They interact with autotuning and system memory limits. The actual value for an individual socket may differ from these defaults.

Do not copy a set of sysctl values from another server without measuring. Check the kernel version, concurrent connection count, memory limits, workload, and autotuning behavior before making changes.

### Windows

Windows supports TCP receive window autotuning. You can view global TCP state:

~~~powershell
netsh interface tcp show global
~~~

The output can show the receive window auto-tuning level and other TCP features. Do not disable autotuning just to "fix" the window; measure throughput, RTT, advertised window, and application state first.

### SO_RCVBUF and SO_SNDBUF

Applications can use `setsockopt()` with `SO_RCVBUF` and `SO_SNDBUF` to request socket buffer changes. How the OS applies the value, enforces maximum limits, and reports it can vary. On some platforms, the reported value may be adjusted or include internal overhead.

Increasing `SO_RCVBUF` does not directly increase cwnd. Increasing `SO_SNDBUF` also does not force congestion control to allow faster sending. A larger buffer only removes a resource limit if the buffer is the actual bottleneck.

## 11. Measuring Throughput and Observing Windows

### Using iperf3

`iperf3` measures TCP throughput between two endpoints. First, run a single stream to see the performance of one TCP connection:

~~~bash
# On the receiving machine
iperf3 -s

# On the sending machine: one TCP stream for 30 seconds
iperf3 -c 192.0.2.20 -t 30 -P 1

# Measure the reverse direction
iperf3 -c 192.0.2.20 -t 30 -P 1 -R
~~~

Then you can test multiple streams with `-P` to see how aggregate throughput changes. Multiple streams can mask a per-flow limit, but do not prove a single stream is optimized. They can also increase CPU load and congestion control contention.

The `-w` option in `iperf3` requests a socket buffer/window size for the test. This is a test variable; results still depend on the OS and autotuning. Do not use a large `-w` value as proof that BDP has been satisfied without checking the actual window.

### Observing TCP on Linux with ss

~~~bash
# View detailed TCP info for sockets
ss -ti

# Filter by peer address (adjust address for your environment)
ss -ti dst 192.0.2.20
~~~

Depending on the kernel and `iproute2` version, `ss -ti` can display RTT, congestion window, retransmissions, pacing rate, delivery rate, and other TCP details. Use the actual fields present on your system version; do not assume every distribution displays the exact same output.

### Wireshark

When capturing packets, inspect:

- The TCP Window field in each direction.
- The Window Scale option in SYN and SYN/ACK.
- The calculated window after applying scaling.
- Zero Window and Window Update.
- Bytes in flight.
- Retransmissions, duplicate ACKs, and RTT.

Commonly useful display filters:

~~~text
# A single TCP connection
tcp.stream eq N

# SYN to inspect the Window Scale option
tcp.flags.syn == 1

# Zero Window
tcp.analysis.zero_window

# Window Update
tcp.analysis.window_update

# Retransmission
tcp.analysis.retransmission
~~~

Analysis field names and display depend on the Wireshark version. When viewing the Window field in SYN, remember that the value in SYN is not scaled. For segments after both sides have negotiated Window Scale, inspect the calculated window or apply the shift count of the advertising direction.

## 12. Diagnosing Lower-Than-Expected Throughput

Suppose a link is 1 Gbit/s with 40 ms RTT, giving a BDP of about 5 MB, yet a single TCP flow achieves only 15 Mbit/s.

An investigation workflow:

1. Measure RTT under load and while idle.
2. Calculate BDP from bottleneck bandwidth and RTT.
3. Check whether Window Scale was negotiated during the handshake.
4. Inspect the advertised receive window in the data direction.
5. Inspect cwnd and bytes in flight at the sender if tools provide them.
6. Check whether the receiver advertises zero window or a persistently small window.
7. Check retransmissions, duplicate ACKs, loss, and ECN.
8. Confirm the application continuously supplies data to the socket.
9. Check CPU, disk, TLS, pacing, and VM/container limits.
10. Compare single-stream vs. multi-stream, and send vs. receive directions.

Symptom patterns:

| Symptom | Investigation Direction |
|---|---|
| Throughput near window / RTT | Likely window-limited |
| Small advertised window or zero window | Receiver buffer or slow-reading application |
| Large rwnd but small cwnd | Congestion control, loss, or RTT |
| Both cwnd and rwnd large but low throughput | Application, CPU, disk, pacing, or another bottleneck |
| Single stream slow, multi-stream much faster | Per-flow limit, congestion control, or window; investigate further |
| Throughput drops as RTT increases | Likely insufficient outstanding data relative to BDP |

Do not draw conclusions from a rate graph alone. Cross-reference windows, RTT, loss, bytes in flight, and the application's ability to produce/consume data.

## 13. Example: Transferring Data Over a WAN Link

A server sends backups over a 2 Gbit/s WAN with 60 ms RTT:

~~~text
BDP = 2,000,000,000 × 0.060 ÷ 8
    = 15,000,000 bytes
    = 15 MB
~~~

If the effective window is only 1 MB:

~~~text
Approximate limited throughput
= 1,000,000 ÷ 0.060
= 16,666,667 bytes/s
≈ 133 Mbit/s
~~~

To approach 2 Gbit/s, the connection must be able to keep around 15 MB of data outstanding, while congestion control must permit it, the receiver must read fast enough, and the path must have no other bottlenecks.

In production deployments:

- Verify Window Scaling is active.
- Measure both receive window and congestion window.
- Check autotuning and socket buffer limits.
- Monitor retransmissions and RTT during backup transfers.
- Avoid increasing system-wide buffers if only one workload requires a large BDP.
- Test with a single stream first before evaluating parallel streams.

## 14. BDP and UDP Performance

BDP is a property of the path, not exclusive to TCP. A UDP application also needs to keep enough datagrams in flight to utilize bandwidth, but UDP lacks built-in rwnd/cwnd like TCP.

If an application sends UDP request by request and waits for a response before sending the next request, speed can be bounded by RTT:

~~~text
Throughput ≈ message_size ÷ RTT
~~~

To increase throughput, the application can allow multiple datagrams outstanding concurrently. However, it must manage pacing, queues, and responses to packet loss or congestion on its own. BDP must not be treated as a reason to blast an unbounded number of datagrams.

TCP self-regulates outstanding data via flow control and congestion control. Raw UDP does not do this for the application.

## 15. Common Misconceptions

- **BDP is not MTU.** MTU limits individual packet size; BDP is the amount of data that needs to be in flight within one RTT.
- **BDP is not the size of one TCP segment.** It can correspond to thousands of outstanding segments.
- **rwnd and cwnd serve different roles.** Rwnd protects the receiver; cwnd controls load on the network.
- **Increasing SO_RCVBUF does not automatically increase cwnd.** Buffers only resolve a receive limit if that is the bottleneck.
- **Window Scale does not change MSS.** It expands how the 16-bit receive window is interpreted.
- **Window Scale must be negotiated in the handshake.** You cannot assume an older connection or an unsupported peer is using scaling.
- **The Window field in SYN is not scaled.** Scaling applies to segments after the option has been negotiated.
- **A large window does not guarantee high throughput.** Loss, congestion control, CPU, and the application can still limit it.
- **Multiple iperf3 streams do not prove a single stream is optimal.** Measure per-flow and aggregate throughput separately.
- **Zero window is not the same as congestion.** Zero window reflects that the receiver has no space for more data.

## Self-Check

1. A link has 1 Gbit/s bandwidth and 40 ms RTT. Approximately how many bytes is the BDP?
2. With an effective window of 65,535 bytes and a 40 ms RTT, approximately what is the window-limited throughput in Mbit/s?
3. How do rwnd and cwnd differ?
4. The TCP Window Scale shift count is 7. If the Window field is 65,535, approximately how many bytes is the scaled advertised window?
5. Why doesn't increasing SO_RCVBUF solve every case of low throughput?
6. Wireshark shows the receiver advertising zero window. Which component should you check first?
7. A UDP application wants to keep the link continuously busy. What must it manage on its own that TCP already provides?

**Answer Hints:** (1) 1,000,000,000 × 0.040 ÷ 8 = 5,000,000 bytes, or about 5 MB. (2) 65,535 ÷ 0.040 ≈ 1.64 MB/s, equivalent to about 13.1 Mbit/s. (3) Rwnd is advertised by the receiver to protect its receive buffer; cwnd is maintained by the sender for congestion control. (4) 65,535 × 128 = 8,388,480 bytes, about 8 MiB. (5) Throughput can be limited by cwnd, loss, RTT, CPU, the application, or the link; SO_RCVBUF only affects part of flow control. (6) Check whether the receiving application is reading the socket fast enough, along with the receive queue/buffer and processing time. (7) The application must manage outstanding datagram count, pacing, queue limits, reaction to loss/RTT, and appropriate congestion control.
