# Byte Streams, TCP Segments, UDP Packets, and IP Packets

When an application sends data over a network, the data traverses multiple layers. Each layer views the data as a different unit: the application has its own messages or data streams, TCP provides a byte stream and encapsulates bytes into TCP segments, UDP sends individual datagrams, and IP transports packets between hosts. Distinguishing these units accurately helps in designing application protocols and reading network captures correctly.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, focusing on the differences between TCP's connection-oriented byte stream delivery and UDP's lightweight datagram delivery. This forms the foundation for understanding ordering, reliability, latency, sockets, and packet-capture diagnostics.

## Objectives

After this lesson, you will be able to:

- Distinguish application data, TCP byte streams, TCP segments, UDP datagrams, IP packets, and data link frames.
- Explain why a single `send` boundary does not necessarily match a single `recv` on TCP.
- Describe how TCP segments data, numbers bytes, acknowledges, and retransmits data.
- Explain the characteristics of UDP datagrams and the limits of relying on UDP for reliability guarantees.
- Read basic fields in Wireshark or tcpdump to identify whether data belongs to TCP or UDP and what IP is carrying.

## 1. Which Layers Does Data Pass Through?

An application may generate a message such as an HTTP request, a DNS query, or game state data. The transport-layer protocol delivers data from a process on the sending host to a process on the receiving host using port numbers. IP moves data across networks to the destination IP address. The data link layer transfers each IP packet across a specific network hop.

| Unit | Layer | Meaning |
|---|---|---|
| Application message or data | Application | Content structured according to the application protocol, e.g., an HTTP request or a DNS query |
| Byte stream | TCP | An ordered sequence of bytes that the application reads and writes over a TCP connection; has no built-in message boundaries |
| TCP segment | Transport | TCP header and a portion of bytes from the TCP stream |
| UDP datagram | Transport | UDP header and the data of a single UDP send |
| IP packet / datagram | Network | IP header and payload; the payload typically carries a TCP segment or a UDP datagram |
| Frame | Data Link | Unit transmitted over a specific link, typically containing an IP packet |

These units are nested. For example, an Ethernet frame may carry an IPv4 packet; the IPv4 packet's payload may be a TCP segment; the TCP payload contains application-protocol bytes.

The term "packet" is sometimes used loosely in everyday conversation to refer to any network data unit. In technical analysis, be specific about whether it is a **TCP segment**, **UDP datagram**, **IP packet**, or **Ethernet frame**.

## 2. TCP Provides a Byte Stream

TCP (Transmission Control Protocol) creates a logical connection between two sockets. Before regular data transfer, both ends perform a three-way handshake:

1. The client sends `SYN` to request opening a connection and announce its initial sequence number.
2. The server responds with `SYN-ACK`, acknowledging the request and announcing the server's sequence number.
3. The client sends `ACK`; both sides can begin exchanging data.

The handshake synchronizes connection state and initial sequence numbers between the two ends. It does not mean every application message requires a new handshake: many reads and writes occur within the same connection.

### TCP Does Not Preserve Message Boundaries

The most important point when programming with TCP is that TCP provides a **continuous, ordered byte stream**, not a list of discrete messages. Suppose an application sends twice:

- Send 1: `HELLO`
- Send 2: `WORLD`

The receiver might read `HELLOWORLD` in a single read, or read `HEL` followed by `LOWORLD`, or receive it in several other chunks. How reads are split depends on buffers, process scheduling, data size, and network behavior. It does not reflect the boundaries between writes on the sender side.

Similarly, a `send` call may only write part of the data into the buffer. APIs like `sendall` in some libraries keep writing until all data is sent or an error occurs, yet they still do not create message boundaries at the receiver.

If the application protocol requires distinct messages, the application must define its own framing. Two common approaches:

- **Length prefix:** send a fixed-size length field before the payload, such as 4 bytes representing the number of following bytes. The receiver reads the length field, decodes `N`, and then reads exactly `N` bytes.
- **Delimiter:** terminate a message with a special sequence, such as a newline character. This is only safe when the protocol defines how to escape or encode cases where the data itself contains that delimiter.

Another option is fixed-size messages. Whichever approach is used, receiving code must handle partial arrivals and never assume a single `recv` returns an entire message.

### TCP Segments, Sequence Numbers, and ACKs

TCP divides the byte stream into segments for transmission. Each segment has a TCP header and a portion of data. The header contains source/destination ports, sequence number, acknowledgment number, control flags, and window information.

- **Sequence number** identifies the byte position in the stream. TCP sequence numbers apply to bytes, not application messages.
- **ACK** indicates the next byte the receiver expects. Cumulative ACKs confirm that all bytes before that position have been received contiguously.
- **Retransmission** occurs when TCP infers data has not arrived, such as from a timeout or duplicate ACK signals. TCP resends the necessary data.
- **SACK (Selective Acknowledgment)**, if supported and negotiated by both ends, lets the sender know which out-of-order data blocks have arrived, enabling more efficient retransmission of missing parts.

The network may drop or reorder packets. TCP reorders the data and delivers the byte stream to the application in exact order. This provides reliability, but can create **head-of-line blocking**: bytes after a lost segment must wait for the missing piece to be retransmitted before the application can read further in that stream.

### Flow Control and Congestion Control

TCP has two throttling mechanisms with different purposes:

- **Flow control** protects the receiver from buffer overflow. The receiver advertises a receive window (`rwnd`) indicating how much data not yet read by the application it can still accept.
- **Congestion control** helps the sender regulate the amount of data in transit to avoid overloading the network. The congestion control algorithm maintains a congestion window (`cwnd`) and adjusts sending speed based on network signals.

The amount of unacknowledged data TCP can send is limited by both the receive window and the congestion window. Thus, TCP does not merely acknowledge data; it also regulates transmission based on receiver capacity and network conditions.

## 3. UDP Sends Individual Datagrams

UDP (User Datagram Protocol) is a transport protocol that does not establish a connection via a TCP-style handshake. Each UDP send creates a separate **datagram**. The UDP header is short, consisting of source port, destination port, length, and checksum.

UDP preserves datagram boundaries at the transport layer: one send creates one datagram, and one receive retrieves the data of one datagram. If the receive buffer is too small, the datagram may be truncated depending on the API/OS; the application should allocate a sufficiently large buffer and check the receive result.

UDP does not natively provide:

- Guarantees that a datagram will reach the destination.
- Retransmission when data is lost.
- Ordering between datagrams.
- Duplicate suppression at the transport layer.
- Built-in flow control or congestion control like TCP.

Datagrams may arrive late, arrive out of order, be lost, or be duplicated. If an application needs those guarantees, it must build suitable mechanisms at the application layer or use another protocol running over UDP. For example, an application can add sequence numbers, ACKs, timeouts, and retransmission; however, doing so also requires designing rate control to avoid congesting the network.

UDP is suitable when an application needs to preserve message boundaries, can tolerate or handle loss itself, or needs to control transmission behavior at the application layer. DNS typically uses UDP for appropriately sized queries; real-time voice and online games also commonly use UDP to avoid waiting for retransmissions that increase latency. These systems must still handle packet loss, jitter, and congestion in their own way.

**One should not conclude UDP is always faster than TCP.** UDP has fewer built-in features and a smaller base header, but actual latency depends on data size, the network path, application processing, packet loss, and added mechanisms. A UDP application that retransmits excessively may perform worse than a well-tuned TCP connection.

## 4. IP Transports Segments and Datagrams

IP (Internet Protocol) is responsible for addressing and forwarding packets between networks. The IP header contains source address, destination address, and a field identifying the upper-layer protocol. In IPv4, the Protocol field typically holds the value corresponding to TCP or UDP; in IPv6, the Next Header field identifies the next header.

IP provides a **best-effort** service: it attempts to deliver packets to the destination but does not inherently guarantee delivery, ordering, or retransmission. An IP packet may be lost, duplicated, or arrive out of order. TCP handles part of these issues at the transport layer; UDP leaves it to the application to decide whether handling is needed.

### MTU, MSS, and Fragmentation

Each link has a frame transmission size limit called the MTU. If an IP packet exceeds a hop's MTU, transmission may fail or require fragmentation handling depending on IP version and path configuration.

With TCP, **MSS (Maximum Segment Size)** is the maximum amount of TCP payload in a segment, excluding TCP and IP headers. MSS is typically exchanged by both ends during the handshake and chosen so segments fit the path MTU. MSS is not synonymous with MTU: MTU measures the IP packet size on the link, while MSS measures the TCP payload.

With UDP, a large datagram may require fragmentation at the IP layer or be dropped if its size exceeds limits along the path. When an IP datagram is fragmented, losing a single fragment makes the entire datagram impossible to reassemble. Therefore, UDP applications should generally keep datagrams small and consider Path MTU Discovery (PMTUD) or equivalent techniques.

One key difference to remember: IPv4 can fragment packets at the source or at routers if flags and conditions allow; IPv6 routers do not fragment packets—IPv6 fragmentation (when needed) is performed by the source node using a Fragment extension header.

## 5. Comparison as Data Traverses the Network

| Characteristic | TCP | UDP |
|---|---|---|
| Model | Connection-oriented, maintains state | No connection setup handshake |
| Transport-layer data unit | Segment carrying part of a byte stream | Distinct datagram |
| Message boundaries | Not preserved; application handles framing | Preserved across datagram sends/receives |
| Ordering | Delivers bytes in order | No datagram ordering guarantee |
| Data loss | Has ACKs and retransmission | No automatic retransmission |
| Throttling | Has flow control and congestion control | Application handles as needed |
| Base header | Minimum 20 bytes | 8 bytes |
| Usage examples | HTTP/1.1, SSH, file transfer | DNS, RTP/real-time voice, some game protocols |

For example, suppose an application sends 3,000 bytes over TCP. TCP may split the byte stream into multiple segments based on MSS and transmission conditions. Each segment is placed inside an IP packet and encapsulated into the current link's frame. At the receiver, TCP reorders and reassembles the bytes into a stream; the application reads the stream and finds message boundaries according to its own protocol.

If an application sends a 1,200-byte UDP datagram, UDP creates a single datagram with that header and payload. The datagram is placed inside an IP packet. If the size fits the path MTU, it can usually be transmitted in one IP packet; otherwise, fragmentation or errors may occur depending on the path and configuration. Thus, "one UDP datagram" should not be equated with "always exactly one IP packet."

## 6. Connection to Sockets

A socket is the interface processes use to access network services. With TCP, a server typically calls `socket`, `bind`, `listen`, and then `accept`; a client calls `socket` and `connect`. Once the connection is established, both sides read and write the byte stream using operations like `recv` and `send`.

With UDP, an application typically calls `socket` with a datagram socket type, then uses `sendto` and `recvfrom` to send/receive datagrams along with the peer's address. UDP can also call `connect` on a socket to associate a default peer and filter incoming/outgoing addresses according to OS behavior. This call does not perform a handshake or create a reliable connection like TCP.

When choosing a socket, start from the requirements of the application protocol:

- If a reliable, ordered byte stream is needed and you want TCP to manage retransmissions, use TCP and design application-layer framing.
- If distinct datagrams are needed and the application can handle loss, ordering, or data expiration, consider UDP.
- If running on UDP while needing reliability or congestion control, use an application protocol that thoroughly implements those mechanisms.

## 7. Observing with Wireshark and tcpdump

Packet capture shows units at each layer, but you must read the right layer and keep the capture point in mind.

In Wireshark, try these display filters:

- `tcp` — display only TCP packets.
- `udp` — display only UDP packets.
- `tcp.port == 443` — filter TCP with port 443 at either end.
- `udp.port == 53` — filter UDP with port 53.
- `ip.addr == 192.0.2.10` — filter IPv4 packets with that address as source or destination; this address belongs to a range reserved for documentation examples.

When selecting a TCP packet, check these fields:

- `tcp.seq` and `tcp.ack`: byte position and the next acknowledged byte.
- `tcp.len`: number of TCP payload bytes in the segment.
- `tcp.flags`: flags such as SYN, ACK, FIN, and RST.
- Analyses such as retransmission, duplicate ACK, and out-of-order: indicators for investigating packet loss or reordering.

For UDP, check `udp.srcport`, `udp.dstport`, and `udp.length`. For IP, check source/destination addresses, packet length, and fragmentation fields if present.

You can use tcpdump to save TCP/UDP traffic:

~~~bash
tcpdump -ni eth0 'tcp or udp'
~~~

Then open the capture file in Wireshark to inspect details. When analyzing TCP, the **Follow TCP Stream** feature lets you view the reassembled byte stream in order. Application content may still be unreadable if encrypted with TLS; TCP/IP metadata remains useful for diagnosing connections, retransmissions, and data sizes.

Note that captures on the sender or receiver host may be affected by checksum offload, segmentation offload, or packet coalescing mechanisms of the NIC and OS. Therefore, a local capture may sometimes show oversized segments or seemingly invalid checksums even though data on the wire is segmented and handled differently. When results look unusual, compare captures at multiple points or check offload settings before concluding the network is sending malformed packets.

## 8. Common Misconceptions

- **"One TCP write corresponds to one segment."** False. TCP handles a byte stream and segments data itself; application write/read boundaries are not segment boundaries.
- **"One TCP segment is one IP packet."** Typically one segment is carried in the payload of one IP packet, but the terms refer to two different layers; IP fragmentation and offload mechanisms can complicate observations.
- **"One UDP datagram is always one IP packet."** False when the datagram is fragmented at IP; it can also be dropped before reaching the application.
- **"UDP is connectionless so state does not matter."** Applications may still need to track peers, sessions, timeouts, sequence numbers, or security state.
- **"TCP guarantees data arrives on time."** TCP guarantees a reliable byte stream according to its mechanisms while the connection remains active, but makes no deadline guarantees. Retransmissions can increase latency.
- **"UDP always has lower latency."** Latency depends on both the network path and application design; UDP does not eliminate congestion or packet loss on its own.

## 9. Self-Check

**Scenario 1:** A TCP program calls `send` twice, 10 bytes each time. The receiver calls `recv` once and receives 20 bytes. Is this a protocol error?

**Answer:** No. TCP provides a byte stream so two writes can be read in a single receive. If the application needs to separate two messages, it must use framing such as a length prefix or delimiter.

**Scenario 2:** A UDP application sends three datagrams in order A, B, C. The receiver observes A, C, B. Did UDP violate a guarantee?

**Answer:** No. UDP does not guarantee datagram ordering. If order matters, the application must attach sequence numbers and handle reordering or discarding late data itself.

**Scenario 3:** Wireshark shows TCP retransmissions. Can we conclude for certain that the server is faulty?

**Answer:** No. Retransmission indicates TCP had to resend data, usually due to packet loss or lost/delayed ACKs. Causes may lie at various points along the path, overload, interference, or intermediate devices. You must correlate sequence/ACK numbers, timing, both traffic directions, and the capture point.

## Key Takeaways

A TCP segment is how TCP carries chunks of a **reliable, ordered byte stream**; the application defines message boundaries itself. A UDP datagram is a **distinct message unit**, but UDP does not inherently guarantee delivery or ordering. Both are carried by IP inside IP packets, which are then encapsulated into frames on each link. Keeping layer boundaries clear is key to designing sockets properly and reading packet captures without confusing data units.
