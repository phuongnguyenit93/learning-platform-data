# Head-of-Line Blocking, Small Packet Coalescing, and Latency Impact

An application sending multiple requests over a network may have to wait even though some data has already arrived. A TCP connection may receive later segments while the application still cannot read them because an earlier segment was lost. In another situation, an application performs many writes of very small data chunks; the operating system or protocol may delay or coalesce them to reduce processing overhead, increasing wait time before the data is transmitted.

Both phenomena relate to how data is queued, encapsulated, transmitted, acknowledged, and delivered to applications. Head-of-line blocking (abbreviated HOL) forces a unit of data to wait behind a preceding unit. Coalescing data or small packets can reduce overhead and raise throughput, but it can also introduce latency. Understanding where these phenomena occur helps design protocols, network applications, and distributed systems aligned with response-time requirements.

## 1. Network Latency Accumulates Across Multiple Layers

End-to-end latency is the sum of many time intervals. A request may wait in an application queue, wait for the OS to pass data to the NIC, wait for link transmission, wait for intermediate network devices to forward it, and wait for the receiving machine to process and respond.

Common components include:

- **Processing delay:** time spent by the application, kernel, NIC, or intermediate devices processing data.
- **Queuing delay:** time data waits behind other packets or tasks.
- **Transmission delay:** time to push a packet's bits onto the link, depending on packet size and link speed.
- **Propagation delay:** time for a signal to cross the physical medium, depending on distance and medium.
- **Protocol delay:** time spent waiting for acknowledgments, retransmissions, reordering, timeouts, or handshake completion.

The path can be outlined conceptually as:

~~~mermaid
flowchart LR
    A["Sending application"] --> B["Socket and kernel queues"]
    B --> C["Sending NIC"]
    C --> D["Intermediate network"]
    D --> E["Receiving NIC"]
    E --> F["TCP/UDP and socket"]
    F --> G["Receiving application"]
~~~

A send call returning success usually only means data was accepted at one layer on the sending machine. It does not prove data hit the wire, reached the receiver, or was processed by the remote application. When measuring latency, clearly define the measurement start and end points.

## 2. What Is Head-of-Line Blocking?

Head-of-line blocking occurs when a later unit of data or work cannot proceed even though it is ready, because an earlier unit has not finished. This phenomenon can happen at several layers:

1. **Application queue:** a slow task at the head of a queue makes subsequent independent tasks wait.
2. **Transport protocol:** later-arriving data is held back to guarantee stream order or integrity.
3. **Application protocol:** responses or messages must be processed in a specified order.
4. **Network queue:** a large packet or high-rate flow occupies queue space, delaying other packets.

Not all latency is HOL. If all data slows down together due to a busy link or an overloaded server, that may be network congestion or processing saturation. HOL specifically describes a unit being blocked by a specific preceding unit.

## 3. HOL in TCP: Byte Stream Ordering

TCP provides a reliable, ordered byte stream. The application writes bytes to a socket; TCP divides the stream into segments for transmission. At the receiver, TCP orders data by sequence number and delivers only a contiguous in-order byte range to the application.

Suppose the sender transmits three consecutive data chunks:

~~~text
Send order:          [A] [B] [C]
Arrived at receiver: [A] [ ] [C]
                           ^
                    B lost in transit
~~~

The receiver may have received C and buffered it temporarily. However, until B is recovered, the byte stream still has a gap. TCP will not deliver C's bytes to the application before the missing bytes arrive and the byte range becomes contiguous.

This is TCP head-of-line blocking. It stems from TCP's ordered byte-stream contract, not from an inability of TCP to receive or buffer out-of-order segments.

### 3.1. ACK, Retransmission, and SACK

TCP uses sequence numbers and ACKs to track received data. Cumulative ACKs normally confirm that all bytes before the reported sequence number were contiguously received. When a chunk is missing, the receiver can keep ACKing the expected sequence number, telling the sender a gap remains.

Selective Acknowledgment (SACK), when supported and negotiated by both sides, lets the receiver report non-contiguous ranges received. This helps the sender pinpoint what to retransmit and avoid resending data that already arrived. However, SACK does not alter the ordered byte-delivery contract to the application: data after the gap still cannot be delivered past that gap.

The sender can detect loss via duplicate ACKs or retransmission timeout (RTO). Detection and recovery mechanisms depend on connection state, TCP algorithm, and network conditions. While waiting for recovery, the receiving application can be blocked even though later bytes have arrived.

### 3.2. Why Does TCP HOL Affect Multiple Requests on One Connection?

One TCP connection provides only a single ordered byte stream. If an application protocol multiplexes multiple messages or logical streams onto one connection, losing one segment can delay reading later data in that TCP stream.

For example, a browser or client may send multiple logical requests over one connection. If responses are serialized into the same TCP stream, data loss in one part of the stream can delay delivery of subsequent data, even if that later data belongs to a different request.

Opening separate TCP connections can narrow the blast radius of a gap, but adds connection overhead, handshakes, memory, sockets, and bandwidth competition. Opening many connections also does not eliminate congestion on shared links or at the server.

## 4. HOL in Application Protocols and HTTP Variants

HOL does not occur only in TCP. Application protocols can impose their own response or processing order.

### 4.1. HTTP/1.1

With a single-request-then-wait-for-response model on one connection, later requests must normally wait for earlier requests to complete. HTTP/1.1 supports pipelining under certain conditions, allowing multiple requests to be sent without waiting for each response, yet responses must still be returned in request order. A slow response at the head of the line holds back later responses.

In practice, pipelining support across clients, servers, and proxies is uneven. Browsers historically opened multiple connections to increase parallelism rather than relying on pipelining over one connection.

### 4.2. HTTP/2

HTTP/2 places multiple logical streams inside a single TCP connection. Frames from different streams can be interleaved on the connection, allowing many requests to progress concurrently at the HTTP layer. This reduces the HTTP/1.1-style HOL caused by waiting for one response before starting the next.

However, all HTTP/2 frames still travel through a single ordered TCP byte stream. If a TCP segment is lost, data past the gap cannot be delivered up to HTTP/2 until TCP recovers the missing piece. Thus, TCP-layer packet loss can stall multiple HTTP/2 streams at once. This is why HTTP/2 multiplexing does not eliminate TCP HOL.

### 4.3. HTTP/3 and QUIC

HTTP/3 runs over QUIC, a transport protocol implemented in user space and typically layered over UDP. QUIC provides reliable transport, encryption, and independently ordered streams.

Each QUIC stream has its own byte order. If data belonging to one stream is lost, subsequent data within that same stream must wait for gap recovery. Yet data belonging to other streams can be delivered to the application once ready, without waiting on the gap in the affected stream. Thus, QUIC reduces inter-stream HOL compared to multiplexing everything over one TCP byte stream.

QUIC still has connection-level congestion control, and lost packets still require handling. If multiple streams share one connection, they still share the congestion window and link resources. QUIC mitigates one specific form of inter-stream HOL; it does not eliminate all latency, packet loss, or network congestion.

| Mechanism | Data Organization | Impact on Data Loss |
|---|---|---|
| TCP | One ordered byte stream per connection | A gap can block delivery of later bytes in the whole stream |
| HTTP/2 over TCP | Multiple HTTP/2 streams multiplexed on one TCP connection | A lost TCP segment can block data across many streams |
| QUIC | Multiple independently ordered streams in one connection | A gap typically blocks only the affected stream; others can proceed |
| Raw UDP | Independent datagrams, no ordering or retransmission guarantees | Losing one datagram does not automatically block later datagrams at UDP layer |

## 5. UDP and HOL

UDP provides a datagram service. Each send creates a separate datagram message; UDP does not guarantee reliable delivery, ordering, or automatic retransmission of lost datagrams.

If the second datagram is lost while the third arrives, UDP can deliver the third datagram to the application without waiting for the second. In that sense, UDP has no transport-layer byte-stream-ordering HOL like TCP.

However, an application using UDP can still introduce HOL itself:

- The application attaches sequence numbers and processes messages only when all prior numbers arrive.
- A reliable protocol built on UDP buffers later messages while waiting for a lost message to be retransmitted.
- A worker processes datagrams sequentially; one long-running task stalls subsequent tasks.
- The application waits for all fragments of a large message before processing, so losing one fragment stalls the whole message.

UDP does not automatically make an application faster than TCP. The application must decide how to handle packet loss, duplicates, ordering, congestion control, and overload protection. Ignoring those issues can degrade reliability or harm the network.

## 6. Small Packets and Transmission Overhead

An application may perform many sends with tiny payloads, such as sending one character, one field, or one record at a time. Every network packet carries headers from protocol layers. When payload is tiny, header overhead relative to useful data can be high.

Illustrative example:

| Payload | Assumed Header Overhead | Header Ratio of Total Bytes |
|---:|---:|---:|
| 20 bytes | 40 bytes | 66.7% |
| 100 bytes | 40 bytes | 28.6% |
| 1,000 bytes | 40 bytes | 3.8% |

This table merely illustrates the arithmetic with a fixed 40-byte header assumption; reality also involves Ethernet, TCP options, IP version, VLANs, tunnels, and other encapsulation layers. You cannot apply these exact percentages as universal numbers across all networks.

Many small packets can increase:

- The number of headers transmitted and processed.
- Packet processing calls in the kernel, NIC, and intermediate devices.
- Interrupt or receive-processing costs, though many systems use batching, interrupt moderation, and mechanisms like NAPI to reduce this cost.
- Pressure on state tables, queues, and buffers.
- System call or context-switch counts if the application sends tiny chunks separately.

Small packets are not always bad. For real-time interaction, sending a small message immediately can be better than waiting to fill a batch. For bulk data, batching usually lowers overhead and improves CPU efficiency, though it must be balanced against wait latency.

## 7. Where Does Coalescing Happen?

The phrase "packet coalescing" can describe several distinct mechanisms. Distinguish application-level batching, kernel send coalescing, and NIC offload techniques.

### 7.1. Application-Layer Batching

An application can batch multiple small records into one buffer and send once. For instance, rather than sending each field of a record separately, the application serializes the whole message into a buffer and calls send().

This reduces system calls and lower-layer processing calls. However, if the application waits for a buffer to reach a fixed size before sending, the first record in the buffer must wait for later records. Possible policies include:

- Flush when the buffer hits a size threshold.
- Flush when a maximum time interval expires.
- Flush immediately upon encountering a high-priority message.
- Flush immediately when the application enters a wait-for-reply state.

Combining a size threshold with a timeout typically bounds maximum wait latency while still benefiting from batching.

### 7.2. TCP Coalescing: Nagle

Nagle's algorithm is designed to limit sending many very small TCP segments. Broadly, when data smaller than MSS needs to be sent while earlier sent data remains unacknowledged, TCP may hold the small data back. It transmits when the outstanding data is ACKed or when enough data accumulates to form a larger segment under the algorithm's rules.

Nagle can cut down small segments and network overhead. Yet for interactive apps that send a small chunk and wait for a reply, waiting for ACKs can increase latency.

Nagle does not mean TCP always merges every write() into a single segment. write()/send() boundaries are not preserved as message boundaries in TCP. TCP is a byte stream; the stack decides segmentation based on state, MSS, windows, available data, and system policies.

### 7.3. Delayed ACK and Interaction with Nagle

Delayed ACK is a technique where the receiver briefly delays an ACK to potentially acknowledge more data or piggyback the ACK onto reverse-direction traffic. It reduces ACK counts in certain cases.

If Nagle at the sender holds a small piece of data awaiting ACK of prior data while the receiver delays the ACK, certain exchange patterns can incur noticeable stalls. This is commonly called the Nagle/delayed-ACK interaction.

There is no single fixed delay interval applying across all operating systems. Timers, ACK conditions, kernel versions, and connection state all matter. When analyzing latency, measure on the target platform rather than assuming every ACK is delayed by the exact same interval.

### 7.4. TCP_NODELAY

On many Unix-like systems, applications can set the TCP_NODELAY option to disable Nagle's algorithm on a TCP socket. Example:

~~~c
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>

int enabled = 1;
if (setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
               &enabled, sizeof(enabled)) == -1) {
    /* Handle setsockopt error. */
}
~~~

TCP_NODELAY suits latency-sensitive interactive applications, such as protocols sending small requests that need immediate responses. However:

- It does not turn TCP into a message-oriented protocol.
- It does not guarantee each send() produces exactly one segment or one IP packet.
- It does not disable delayed ACKs at the receiver.
- It does not solve HOL caused by lost segments.
- It can increase small segments, overhead, and processing load if applied indiscriminately.

Enable it per application or socket type after benchmarking, rather than enabling it blindly for every connection.

### 7.5. TCP_CORK and MSG_MORE on Linux

Linux provides specific mechanisms to control TCP data pushing:

- TCP_CORK holds data back to form fuller segments in certain scenarios until the application uncorks or system conditions require sending.
- MSG_MORE hints on a send call that the application has more data coming soon, letting the kernel delay pushing data in certain cases.

These are Linux-specific interfaces, not portable POSIX APIs. They help in patterns like sending headers followed by a body or consecutive pieces, yet can add latency if the application forgets to uncork or fails to send the next piece as expected. Read platform documentation and apply appropriate timeouts.

### 7.6. Coalescing in the Kernel and NIC

Kernels and NICs can use mechanisms such as TCP Segmentation Offload (TSO), Generic Segmentation Offload (GSO), Generic Receive Offload (GRO), or Large Receive Offload (LRO). These reduce CPU cost by processing larger data blocks at one layer and segmenting or coalescing at the appropriate boundary.

These offloads do not mean the wire protocol changed. For instance, with TSO active, the kernel can hand a large chunk to the NIC; the NIC splits it into MTU-sized frames when transmitting. On receive, GRO can merge multiple incoming packets into a larger block before passing it up.

Consequently, a packet capture on a host may show units larger than actual wire frames. Capture location and offload state affect what analysis tools observe. When confirming actual on-the-wire packet sizes, capture at a suitable point or inspect offload settings.

## 8. MSS, MTU, and Fragmentation

MTU is the maximum packet size on a Layer 2 link per that link's configuration. For TCP, MSS is the maximum TCP payload in one segment, excluding TCP and IP headers. Both endpoints typically exchange MSS during the TCP handshake; the effective value must also suit the path.

MSS is not synonymous with MTU. With a 1500-byte Ethernet MTU and IPv4 without IP options, TCP MSS is typically 1460 bytes because basic IPv4 and TCP headers occupy 40 bytes. With basic IPv6, basic IPv6 and TCP headers occupy 60 bytes, so MSS is typically 1440 bytes under the same 1500-byte MTU assumption. TCP options, tunnels, and other mechanisms can alter actual payload space.

Sending an oversized payload does not mean TCP creates an IP packet exceeding MTU. TCP normally segments the stream per MSS and path conditions. IP fragmentation is an IP-layer mechanism with its own traits and risks; in many modern network designs, Path MTU Discovery is used to avoid fragmentation along the path.

When coalescing data, avoid crafting huge application messages assuming they map to a single packet. TCP can split messages across multiple segments; large UDP datagrams can suffer IP fragmentation or be dropped if exceeding path limits. With UDP, applications should generally avoid large datagrams prone to fragmentation, especially over uncontrolled paths.

## 9. Examples: Choosing Sending Strategies for Two Application Types

### 9.1. Interactive Application Sending Short Messages

A control service sends a short command and needs a fast reply. If the application sends a command and waits for a reply, buffering commands into a large buffer can add unnecessary wait time. After measuring and confirming Nagle contributes delay, the application can consider TCP_NODELAY for that socket.

This does not eliminate latency from RTT, server processing, packet loss, or network queues. Measure total time from request creation to reply receipt, while also logging timestamps on both sender and receiver.

### 9.2. Application Sending Many Small Telemetry Records

A service emitting thousands of telemetry records per second can batch multiple records into one buffer bounded by a size threshold or short timeout. This cuts send() calls and usually cuts small segments.

However, waiting for a large buffer delays the earliest records. Choose thresholds to meet latency percentiles such as p95 or p99 while measuring throughput and CPU. If certain records require high priority, separate their stream or flush immediately per clear policy.

## 10. How to Measure and Diagnose HOL and Small Packets

To identify root cause, observe both application timings and protocol behavior. Looking only at packet counts or ping times is rarely enough.

### 10.1. Measuring at the Application Layer

Record timestamps at milestones:

- When the application creates the message.
- Before and after send()/write() calls.
- When the receiver reads the data.
- When the receiver finishes processing the request.
- When the sender receives the response and finishes handling it.

Use a monotonic clock for durations on the same machine. Do not subtract raw timestamps from two different machines without clock synchronization and accounting for clock skew. For end-to-end checks between two hosts, RTT measured from a single host is usually easier to interpret.

Track multiple percentiles rather than averages alone. HOL often creates long latency tails when a few packets are lost or one head-of-line task stalls.

### 10.2. Observing TCP and Sockets on Linux

Useful tools:

~~~sh
ss -ti
sudo tcpdump -nn -ttt -i eth0 'tcp'
~~~

- ss -ti displays extended TCP socket info, which may include estimated RTT, retransmissions, and congestion control state depending on the kernel.
- tcpdump helps inspect sequence numbers, ACKs, retransmissions, segment sizes, and packet arrival deltas at the capture point.

When reading captures, remember duplicate ACKs do not always prove a segment was lost; path shifts or out-of-order arrivals can also trigger them. Correlate retransmissions with sequence numbers and timestamps. Host captures can be affected by TSO/GSO/GRO and may not reflect exact wire frames.

### 10.3. Comparing Before and After Changes

When testing TCP_NODELAY or changing batching, hold other variables as steady as possible. Compare:

- p50, p95, and p99 latency.
- Throughput and messages per second.
- Segments/packets per unit of useful data.
- Retransmission rate and timeouts.
- CPU on client, server, and kernel.
- Number of send()/write() calls and size per write.
- Buffer and queue utilization.

If latency drops while CPU and packet rates jump sharply, evaluate the trade-off against service goals. If the change does not improve latency, the cause may lie in RTT, app processing, queuing, packet loss, or HOL at another layer.

## 11. Ways to Reduce HOL and Control Latency

There is no single fix for every case. First identify which layer introduces HOL.

### 11.1. Reducing HOL at the Application Layer

- Avoid letting one worker process independent tasks sequentially if safe parallelism is possible.
- Use separate queues for tasks with different priorities or timing profiles.
- Set timeouts and cap queued task counts.
- Prevent one malformed or oversized message from stalling the entire pipeline.
- Isolate independent workstreams when fault and latency isolation is needed.

Parallelization must preserve order where business logic requires it, prevent race conditions, and bound CPU and memory usage.

### 11.2. Reducing TCP HOL Impact

- Prevent packet loss by fixing congestion causes, link faults, and overloaded queues.
- Choose a multiplexing protocol suited to your needs; recognize that HTTP/2 still suffers TCP HOL.
- Consider HTTP/3/QUIC when client, server, and infrastructure support it, and measure actual gains on real paths.
- Avoid opening excessive TCP connections as a cure-all for HOL, as it increases overhead and resource contention.
- Do not view SACK as eliminating HOL; it makes recovering lost data more efficient.

### 11.3. Choosing Appropriate Batching Policies

- For large data streams, size-based batching can lower overhead.
- For interactive apps, use short time thresholds or send latency-sensitive messages immediately.
- Cap the maximum time a record waits in a buffer.
- Separate high-priority data from background batches if latency targets differ.
- Measure p95/p99 after changes, not just throughput.

### 11.4. Choosing TCP Options Based on Evidence

TCP_NODELAY can help small, latency-sensitive messages. TCP_CORK or MSG_MORE can help when the application explicitly writes consecutive chunks and wants the kernel to coalesce them. Options have different trade-offs and some are platform-specific. Enable them only where metrics justify them and after load testing.

## 12. Common Misconceptions

- **TCP discards all subsequent out-of-order data:** inaccurate. TCP can buffer out-of-order segments, though it holds back delivering bytes past a gap to the application.
- **SACK eliminates TCP HOL:** incorrect. SACK aids loss detection and recovery; TCP still delivers an ordered byte stream.
- **HTTP/2 has no HOL:** HTTP/2 reduces HTTP-layer HOL compared to sequential responses, yet still suffers single-TCP-connection HOL.
- **UDP never has HOL:** UDP introduces no transport byte-stream HOL; applications or protocols built on UDP can still create HOL.
- **Each write() corresponds to one TCP packet:** incorrect. TCP provides a byte stream and may coalesce or split data regardless of call boundaries.
- **TCP_NODELAY forces one packet immediately per send():** incorrect. It disables Nagle, yet does not guarantee a one-to-one mapping between application calls and network packets.
- **Coalescing data is always better:** incorrect. Coalescing cuts overhead but can raise wait latency and create bursts.
- **Small packets always slow down the network:** incorrect. Small packets may be necessary for interactivity; impact depends on packet rate, link speed, CPU load, and latency targets.
- **Host captures always show exact wire frames:** incorrect when offloads alter how data is observed on the host.

## 13. Design and Operations Checklist

When analyzing a high-latency application, check:

- [ ] Identified whether HOL occurs in application queues, transport layer, application protocol, or network queues.
- [ ] Identified whether the protocol uses TCP, raw UDP, or another protocol built over UDP.
- [ ] Checked packet loss, retransmissions, RTT, ACKs, and TCP window state.
- [ ] Examined whether multiple logical streams share a single TCP stream.
- [ ] Checked application-layer batching and maximum buffer wait time.
- [ ] Determined whether Nagle, delayed ACK, and socket options affect the real workload.
- [ ] Distinguished TCP_NODELAY from Linux-specific mechanisms like TCP_CORK and MSG_MORE.
- [ ] Accounted for MTU, MSS, tunnels, and potential fragmentation.
- [ ] Accounted for TSO, GSO, GRO, or LRO when analyzing packet captures.
- [ ] Measured p50, p95, p99 latency alongside throughput, packet rate, and CPU.
- [ ] Tested under load, packet loss, and path conditions close to deployment environments.

## 14. Summary

HOL occurs when a unit of data or work must wait behind an earlier unit, and can appear in applications, TCP, application protocols, or network queues. Because TCP guarantees an ordered byte stream, a gap from a lost segment can stall subsequent data. UDP imposes no transport-layer ordering, though applications can introduce ordering waits themselves. QUIC reduces inter-stream HOL by maintaining independent ordering per stream, even though streams still share connection resources and congestion control.

Data coalescing and small packets represent a trade-off. Batching, Nagle, and offloads can reduce packet counts, overhead, and CPU cost; conversely, waiting to coalesce can increase latency. Good design pinpoints the exact layer causing waiting, selects sending policies matched to workload characteristics, and measures latency, throughput, packet rate, and processing load together.
