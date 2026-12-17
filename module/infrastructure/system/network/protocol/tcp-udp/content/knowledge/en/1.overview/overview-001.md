# What Are TCP and UDP, and What Data Transmission Problems Do They Solve?

When two applications running on different hosts need to exchange data, they must know how data reaches the right host and the right program, what units it is divided into, and how to handle packets if the network drops or reorders them. IP handles addressing and forwarding packets between hosts. At the transport layer, **TCP** and **UDP** provide two different communication models for applications to use over IP.

TCP prioritizes a reliable, ordered byte stream between the two ends of a connection. UDP sends independent datagrams with minimal control overhead. Neither protocol is always better: the choice depends on whether the application needs reliability, message boundaries, packet loss tolerance, latency, and control at the application level.

## 1. The Transport Layer Problem

IP enables packets to travel from one host to another, but a single host can run many services simultaneously. The transport layer adds **port numbers** so the operating system can deliver data to the right process or socket. For example, a server can simultaneously serve web traffic over port 443 and DNS queries over port 53.

An IP address combined with a port number identifies a transport-layer communication endpoint. With TCP, a connection is typically identified by a 4-tuple: source IP, source port, destination IP, and destination port, along with the TCP protocol. This allows a client to open multiple connections to the same server.

A **socket** is the interface provided by the operating system for programs to send and receive data over the network. Depending on the socket type, an application can work with a TCP byte stream or UDP datagrams. A socket is not synonymous with a TCP connection: UDP sockets also exist without establishing a transport-layer connection.

## 2. TCP: Connections and Reliable Byte Streams

**TCP (Transmission Control Protocol)** is a connection-oriented protocol. Before exchanging regular data, both endpoints establish connection state. Throughout the connection, TCP provides a bidirectional, ordered byte stream and recovery mechanisms when data is lost in transit.

### Connection Establishment: Three-Way Handshake

TCP typically starts with a three-way handshake:

1. The client sends `SYN` to request opening a connection and announce its initial sequence number.
2. The server replies with `SYN-ACK`: acknowledging the client's request and announcing the server's initial sequence number.
3. The client sends `ACK` to acknowledge back. Both sides can then begin exchanging data.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, seq = x
    S->>C: SYN-ACK, seq = y, ack = x + 1
    C->>S: ACK, ack = y + 1
    C->>S: Application data
    S-->>C: ACK / data
```

The handshake synchronizes state and sequence numbers between both endpoints. It also means a new TCP connection requires exchanging packets before application data can be sent in the standard way. Applications can reduce this cost by reusing connections when appropriate.

### ACK, Sequence Numbers, and Retransmission

TCP numbers every byte in the stream. The `Sequence Number` field indicates the byte position in the outgoing data; `Acknowledgment Number` typically confirms the next byte the receiver is expecting. Cumulative ACKs can therefore confirm that all bytes before that position have been received in order.

If a data segment is lost, the sender may not receive advancing ACKs as expected. TCP uses a retransmission timeout (RTO) timer, and in some situations can retransmit early upon receiving multiple duplicate ACKs. Mechanisms such as Selective Acknowledgment (SACK), when supported by both sides, inform the sender which data ranges have arrived so that only the missing parts are retransmitted.

Using sequence numbers, ACKs, and retransmission, TCP delivers data to the application in exact byte order. If segments arrive out of order, TCP buffers them and waits for the missing portion before providing a continuous stream to the application. This can cause data behind a lost segment to wait, commonly known as head-of-line blocking within a TCP stream.

### Flow Control and Congestion Control

TCP has two distinct throttling mechanisms:

- **Flow control** protects the receiver from having its buffer overwhelmed by the sender. The receiver advertises a receive window (`rwnd`) to indicate how much unacknowledged data it can still accept.
- **Congestion control** helps limit the amount of data injected into the network when the path shows signs of overload. The sender maintains a congestion window (`cwnd`) and adjusts the sending rate according to a congestion control algorithm.

The amount of data in flight on the network is bounded by both the receive window and the congestion window. Therefore, an application may experience slow sending even with high available bandwidth if the receiver cannot read data fast enough or if the network is congested.

### Connection Termination

When one side finishes sending, it typically sends `FIN` to signal that no more bytes will be sent in that direction. Both directions of TCP can be closed independently; each side acknowledges with `ACK` and can send `FIN` when finished with its direction. `RST` is used to reset the connection in abnormal situations or when an endpoint refuses a connection. The `TIME_WAIT` state at an endpoint after closing is a normal part of TCP that helps handle stale packets still lingering on the network.

TCP is suitable when an application needs data to arrive completely and in order, such as loading web pages, transferring files, accessing databases, or exchanging commands. However, TCP only guarantees a byte stream at the transport layer; the application must still define its own message structure.

## 3. UDP: Lightweight Datagram Delivery

**UDP (User Datagram Protocol)** is a connectionless transport-layer protocol. The application sends a datagram to a destination IP address and port; UDP encapsulates the datagram for IP to deliver. UDP does not perform a handshake before sending and does not natively provide ACKs, retransmission, data reordering, or flow control like TCP.

Each UDP send produces a **datagram** with its own boundary. The receiver reads one datagram at a time rather than reading a continuous byte stream. If a datagram is lost, duplicated, or arrives out of order, UDP does not automatically recover or reorder it. The application can tolerate this, discard stale data, or implement its own acknowledgment and retransmission mechanisms if required by the use case.

UDP includes a checksum field to detect errors in the payload and certain header fields. The checksum does not repair corrupted data. The UDP checksum is optional in IPv4 according to protocol rules; in IPv6, the UDP checksum is normally mandatory, with narrow exceptions defined specifically for tunneling mechanisms.

Because there is less transport-layer control overhead, UDP is often suited for applications that need independent messages, want to decide how to handle packet loss themselves, or need to avoid waiting for retransmissions. Examples include standard DNS queries, real-time voice and video, online games, telemetry, and local network service discovery.

UDP itself does not provide congestion control. Applications sending UDP over the Internet must behave responsibly with respect to network conditions and remain fair to other traffic; bypassing TCP's mechanisms should not be treated as a safe shortcut for higher speed.

## 4. Comparing TCP and UDP

| Criterion | TCP | UDP |
|---|---|---|
| Model | Connection-oriented, maintains connection state | No transport-layer connection setup required |
| Data unit received by application | Continuous byte stream | Individual datagrams with boundaries |
| Reliability | ACKs and retransmission to provide a reliable byte stream | No built-in ACKs or retransmission |
| Ordering | Delivers bytes in order | No datagram ordering guarantee |
| Rate regulation | Has flow control and congestion control | Application handles throttling needs itself |
| Initial overhead | Typically requires a handshake | Can send immediately once destination is known |
| Best suited for | Files, web, transactions, and data requiring completeness | Real-time voice/video, short queries, independent messages |

One should not conclude that UDP is always faster than TCP. UDP avoids some of TCP's mechanisms and state, but the application may have to build its own acknowledgments, retransmissions, ordering, and rate control. TCP can perform efficiently thanks to optimized algorithms, large windows, and connection reuse. Actual latency also depends on RTT, packet loss, congestion, data size, and how the application processes data.

### Protocol Selection Examples

- **File transfers or transactions requiring complete data:** TCP is usually the right choice because lost bytes are retransmitted and data is delivered in order.
- **Voice calls or real-time games:** overly stale data may no longer be valuable. Applications can use UDP to prioritize fresh information and decide how to handle packet loss themselves.
- **DNS:** regular queries commonly use UDP because messages are short and do not require opening a connection beforehand. DNS also uses TCP in cases such as zone transfers, or when falling back to TCP according to DNS rules.
- **HTTP:** HTTP/1.1 and HTTP/2 typically run over TCP. HTTP/3 uses QUIC running over UDP; QUIC implements reliability, congestion control, and security at its own protocol layer. Therefore, seeing UDP in an HTTP/3 packet capture does not mean HTTP/3 data is transmitted in the "unreliable" manner of raw UDP.

## 5. Sockets and How Applications Use TCP/UDP

Programs typically create a socket by selecting an address family, socket type, and protocol. On POSIX-like systems, the common types are `SOCK_STREAM` for TCP and `SOCK_DGRAM` for UDP.

With TCP, a server typically executes the sequence `socket` → `bind` → `listen` → `accept`. The `accept` call returns a dedicated socket for each client connection; the listening socket continues waiting for new connections. The client typically calls `socket` and then `connect`, after which both sides use `send`/`recv` or equivalent APIs to exchange the byte stream.

With UDP, a program can create a datagram socket, `bind` to the receiving port, and use `sendto`/`recvfrom` to send or receive datagrams along with the peer's address. There is no `listen` operation or TCP handshake. A UDP socket can call `connect` to associate a default peer address at the OS API level; this operation does not create a handshake or turn UDP into TCP.

A server typically listens on a well-known port, while a client typically uses an ephemeral source port assigned by the OS. When troubleshooting, verify the exact IP address, protocol, and port: TCP port 53 and UDP port 53 are two different endpoints, even though both share port number 53.

## 6. Packet Analysis for Troubleshooting

When a connection fails, first determine whether the application uses TCP or UDP, the source and destination hosts, the ports, and the time of failure, then correlate socket state with packet captures. A basic workflow:

1. **Check name resolution:** verify that the hostname resolves to the expected IP address. Use `dig example.com` on Linux/macOS or `Resolve-DnsName example.com` on Windows.
2. **Check listening sockets:** on Linux, use `ss -lntp` to inspect listening TCP sockets and `ss -lunp` for UDP; `ss -ntp` displays TCP connections. On Windows, use `Get-NetTCPConnection -State Listen` or `netstat -ano`.
3. **Test TCP reachability:** `nc -vz example.com 443` on systems with netcat, or `Test-NetConnection example.com -Port 443` in PowerShell. Then use `curl -v https://example.com/` to observe the HTTP/TLS exchange further.
4. **Capture packets on the right interface:** on Linux, you can use `sudo tcpdump -nn -i any 'host 203.0.113.10 and tcp port 443'`. Replace the example address with the actual destination IP. On Windows, Wireshark with Npcap is commonly used for packet capture.
5. **Compare both ends when possible:** capturing on both client and server helps determine whether packets left one end, reached the other, or were dropped in transit.

In Wireshark, several useful display filters include:

| Filter | Purpose |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Find TCP connection-initiating SYN packets |
| `tcp.analysis.retransmission` | Find TCP segments identified by Wireshark as retransmissions |
| `tcp.analysis.zero_window` | Find zero receive window advertisements |
| `udp.port == 53` | Filter UDP traffic using port 53 |

### Interpreting Common Symptoms

- **Repeated SYN packets without SYN-ACK:** the client is attempting to open a connection without receiving a response. Causes may include an unreachable server, an unresponsive service, a firewall, or the network path dropping packets. Inspect both ends to isolate the issue.
- **RST received immediately after SYN:** the destination host may have received the request with no service accepting connections on that port, or an intermediary device actively rejected it.
- **Handshake completes but the application still fails:** TCP has connected; inspect TLS, HTTP, authentication, proxies, and application logic next.
- **Many retransmissions:** there may be packet loss, congestion, or lost ACKs. A packet capture on one side only shows the observed symptom and does not always pinpoint the failure location.
- **Zero window:** the receiver announces there is no room left in its TCP buffer. The receiving application may be reading slowly, hung, or the host may lack resources.
- **UDP sent with no response seen:** UDP has no handshake to prove the peer is alive. The service may not be replying, the port may be wrong, packets may be filtered, the reply may be lost, or the application may deliberately ignore the query. Check application logs and capture on both ends.

`ping` tests ICMP Echo and does not prove that a TCP or UDP port is open. Similarly, traceroute reveals part of the path based on the probing method the tool uses; results can differ across ICMP, UDP, and TCP modes. A successful connection test also does not prove that the entire application works properly.

## 7. Misconceptions to Avoid

**TCP preserves message boundaries.** False. TCP provides a byte stream. If an application calls `send` twice, the receiver might read the data in one call or multiple calls depending on segmentation and buffering. The application protocol must define its own message framing, such as fixed length, delimiters, or a length prefix at the start of the message.

**A TCP ACK means the target application has processed the data.** False. An ACK confirms that the data was accepted by the receiving TCP stack according to TCP rules. It does not prove that the application process has read it, written it to disk, or completed the transaction. If business-level confirmation is required, the application must provide an application-layer response.

**UDP always has lower latency and is always suitable for real-time data.** False. UDP reduces protocol overhead, but packet loss can degrade call or game quality. Applications must still account for jitter, buffering, sending rate, and congestion response.

**Reliability is impossible over UDP.** False. Applications or protocols built on top of UDP can implement their own ACKs, retransmissions, ordering, encryption, and congestion control. QUIC is a widely used example of a protocol built over UDP that provides reliable delivery features for its streams.

**TCP/UDP automatically encrypts data.** False. TCP and UDP do not inherently provide encryption or application authentication. HTTPS typically uses TLS over TCP; QUIC integrates TLS; DTLS provides security mechanisms for datagrams where appropriate. Applications must select security mechanisms that fit their threat model.

## 8. How to Decide

Choose TCP when the application needs a complete, ordered byte stream and wants to rely on TCP's built-in retransmission and congestion control. Choose UDP when per-datagram boundaries matter, the application needs to decide how to react to packet loss itself, or a higher-level protocol already provides the necessary mechanisms. In either case, measure latency and behavior under realistic network conditions, and clearly define which responsibilities belong to the application.

When troubleshooting, always trace layer by layer: does DNS resolve correctly, is the socket bound and listening on the right address and port, do packets leave the source and reach the destination, does the TCP handshake complete, and finally does the application respond properly? This layered approach avoids blaming "the network" when the actual issue lies in ports, TLS, or application handling.
