# Comparing Connection, Ordering, Reliability, and Message Boundaries

Both TCP and UDP are transport-layer protocols that use ports to deliver data to applications, yet they provide two different communication models. **TCP** establishes a connection and provides a reliable, ordered byte stream; **UDP** sends independent datagrams, preserving message boundaries without built-in guarantees for delivery, ordering, or duplicate elimination.

You cannot choose a protocol simply by saying “TCP is reliable, UDP is faster.” TCP includes built-in handshake, ACK, retransmission, flow control, and congestion control. UDP has a small header and does not enforce recovery steps at the transport layer, meaning the application must handle requirements such as acknowledgment, retries, ordering, rate limiting, or tolerating data loss itself. Actual latency also depends on RTT, data size, network conditions, application behavior, and higher-layer protocols.

## 1. Two Different Communication Models

### TCP: Connection and Byte Stream

TCP (Transmission Control Protocol) is a connection-oriented protocol. Before exchanging regular data, both endpoints perform a three-way handshake to synchronize state and initial sequence numbers. Afterward, each side can send and receive data over a full-duplex connection.

TCP presents data to the application as a **continuous byte stream**. An application writing 100 bytes followed by another 200 bytes does not mean the receiver will perform two corresponding reads. TCP may split or coalesce data into segments depending on MSS, windows, send timing, and network conditions. The boundaries of individual `send()` or `write()` calls are not preserved on the receiving side.

TCP guarantees that data is delivered in byte order if the connection completes normally. When a segment is lost, TCP detects it via duplicate ACKs, SACK/RACK, or timeouts and retransmits the unacknowledged data. The receiver delivers only contiguous, in-order bytes up to the application's read stream.

### UDP: Independent Datagrams

UDP (User Datagram Protocol) is a connectionless protocol. Each send operation creates an independent **datagram** carrying a payload and destination address. There is no transport handshake before sending the first datagram.

UDP preserves **message boundaries**: one send operation corresponds to one datagram at the UDP layer. If the receiver receives the datagram and has a sufficiently large buffer, one receive call returns that message. UDP does not merge datagrams into a continuous byte stream.

UDP has no built-in ACK, sequence number, retransmission, flow control, or congestion control in the base protocol itself. Datagrams may be lost, duplicated, or arrive out of order. An application can either accept these characteristics or build additional mechanisms on top.

## 2. Quick Comparison of TCP and UDP

| Criterion | TCP | UDP |
|---|---|---|
| Model | Connection-oriented | Connectionless |
| Setup before sending | Standard three-way handshake | No UDP handshake |
| Application data unit | Byte stream | Datagram/message |
| Send boundaries | Not preserved | Preserved per datagram |
| Ordering | Delivers bytes in order | Does not guarantee datagram order |
| Data loss | ACK, retransmission, and timeout for recovery | No automatic retransmission |
| Duplicates | TCP deduplicates data at the transport layer | Application may receive duplicate datagrams |
| Flow control | Receive window | None in base UDP |
| Congestion control | Built-in TCP congestion control | None in base UDP; upper application/protocol must handle when needed |
| Transport-layer header | Minimum 20 bytes, can be longer due to options | Fixed 8 bytes |
| Endpoint state | Maintains connection state | No UDP connection state required at transport layer |
| Common fits | Web, APIs, SSH, file transfer, databases | DNS, real-time voice/video, telemetry, gaming, custom protocols |

The characteristics in this table describe base TCP and UDP. A higher-layer protocol such as QUIC can run over UDP while providing its own reliability, congestion control, and many other transport functions.

## 3. Connection: TCP Handshake vs. No UDP Handshake

### TCP Three-Way Handshake

TCP uses three segments to establish a connection:

1. The client sends SYN, proposing an initial sequence number and optionally advertising TCP options such as MSS, Window Scale, SACK Permitted, and Timestamp.
2. The server replies with SYN-ACK, acknowledging the client's SYN and advertising the server's parameters.
3. The client sends ACK acknowledging the server's SYN. The connection can now begin exchanging regular data.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    C->>S: Application data
    S-->>C: ACK
```

The handshake creates state on both endpoints and traditionally incurs at least one network round-trip before regular application data is sent. TCP Fast Open may allow data to accompany SYN under supported conditions, though it does not change TCP's stateful model.

### UDP Sends Datagrams Immediately

UDP has no SYN, SYN-ACK, or ACK at the transport layer. An application can call `sendto()` to send the first datagram as soon as the socket and destination address are ready. Skipping a handshake avoids a separate setup round-trip, but the sender receives no default confirmation that the datagram reached the receiver.

```mermaid
sequenceDiagram
    participant C as UDP sender
    participant S as UDP receiver
    C->>S: First datagram
    Note over S: If it reaches the right socket, the datagram is delivered to the application
    Note over C,S: UDP does not automatically send an ACK confirming the datagram
```

Having no handshake does not mean UDP is always faster in every scenario. If a UDP application needs acknowledgment, session negotiation, security, or retries, it may have to exchange multiple additional application-layer messages. A protocol over UDP can incur setup overhead equal to or greater than TCP.

## 4. Data Ordering and Message Boundaries

This is a critical distinction when designing APIs and processing data.

### TCP Preserves Byte Order but Not Message Boundaries

Suppose the sender writes:

```text
write("HELLO")
write("WORLD")
```

The receiver might read:

```text
read() -> "HELLOWORLD"
```

or:

```text
read() -> "HEL"
read() -> "LOWOR"
read() -> "LD"
```

All of these outcomes are valid because TCP provides only a byte stream. The application must define its own framing, such as:

- **Length prefix:** place the message length before the payload.
- **Delimiter:** terminate messages with a properly escaped delimiter.
- **Fixed-size record:** each record has a fixed length.
- **Application protocol framing:** use a defined format such as HTTP/2 frames or a custom binary protocol.

Without framing, the receiver cannot tell whether a single `read()` corresponds to one or multiple `write()` calls from the sender.

### UDP Preserves Individual Datagram Boundaries

Suppose the sender calls `sendto()` twice with payloads `HELLO` and `WORLD`. The receiver reading datagrams will read two separate messages if both arrive and the buffer is adequate. UDP does not concatenate payloads into a byte stream.

However, datagrams can arrive in the order `WORLD` then `HELLO`. If the receive buffer is smaller than the datagram, some APIs may truncate the excess and discard the truncated remainder; the application cannot simply call `recvfrom()` again to read the rest of the same datagram. You must allocate an appropriate buffer and check truncation flags according to the API.

| Scenario | TCP | UDP |
|---|---|---|
| Sender writes/sends A then B | Receiver reads byte stream AB in order; A/B boundary is not kept | Receiver receives datagrams A and B separately if both arrive |
| B arrives before A on the network | TCP still delivers bytes in order, possibly waiting for A | Application may receive B before A |
| Part of the data is lost | TCP recovers missing bytes before continuing the contiguous stream | Lost datagram is not recovered automatically by UDP |
| A read smaller than the message | May read only part of the stream; read again to get remaining bytes | Datagram may be truncated if the buffer is too small |

## 5. Reliability: TCP Recovers at Transport Layer, UDP Leaves It to Application

### TCP ACK and Retransmission

TCP numbers bytes using sequence numbers. The receiver sends cumulative ACKs to acknowledge the next expected byte. When data is lost, the sender can detect it via Duplicate ACKs, SACK/RACK, or Retransmission Timeout (RTO), and retransmit the unacknowledged portion.

TCP eliminates duplicate data at the transport layer and delivers bytes to the application strictly in order. This allows applications to work with a reliable stream without writing per-segment ACK and retry logic themselves.

This reliability has limits: TCP guarantees byte-stream delivery only while the connection remains active and errors are recoverable within protocol limits. It does not automatically guarantee that a business transaction has committed, an email has been processed, or a command has executed exactly once. Applications still need business-level confirmation when required.

### UDP Does Not Automatically Acknowledge or Retransmit

The UDP checksum can detect certain data errors, but it does not prove a datagram reached the application. UDP has no standard sequence number or ACK to detect gaps, and it does not automatically retransmit lost datagrams.

If reliability is needed, the application can add:

1. Message IDs or sequence numbers to identify messages and detect gaps.
2. Application-layer ACKs with explicit confirmation semantics.
3. Bounded timeouts and retries.
4. Deduplication and idempotency to avoid repeated operations when ACKs are lost.
5. A reorder buffer if in-order processing is required.
6. Deadlines to discard data that is no longer useful.

These mechanisms introduce additional state, complexity, and traffic. When building over UDP, the application must also handle retry storms, packet duplication, reordering, replay, and peer restarts.

## 6. Flow Control and Congestion Control

These two mechanisms serve different goals:

- **Flow control** protects the receiver from being sent data faster than it can consume. TCP uses a receive window (`rwnd`) advertised by the receiver.
- **Congestion control** adjusts the sending rate to avoid overloading the network. TCP uses a congestion window (`cwnd`) and congestion control algorithms.

In TCP, the amount of unacknowledged data in flight is typically limited by the smaller of `rwnd` and `cwnd`. When a receiver advertises a zero window, the sender pauses sending new data and uses a Persist Timer / zero-window probe to check when the window reopens. When congestion or loss is detected, TCP adjusts `cwnd`.

Base UDP has no receive window or congestion window. An application sending UDP at high rates can fill queues, causing packet loss for itself and other flows. UDP applications running on public networks need rate control or congestion control appropriate to the protocol and environment. The absence of built-in congestion control should not be treated as a license to send without limit.

Protocols over UDP such as QUIC implement their own flow/congestion control and loss recovery at their protocol layer. When observing QUIC, distinguish UDP as the underlying transport from the functions QUIC provides above it.

## 7. Latency and Overhead: Situational Trade-offs

UDP has a fixed 8-byte header; a basic TCP header is at least 20 bytes and can be longer with options. UDP requires no transport handshake and does not wait for UDP-layer retransmission. These traits can reduce overhead or wait times in suitable applications.

However, you cannot conclude that UDP is always faster:

- TCP can stream data continuously, use congestion control, and optimize windows; long-lived connections amortize handshake cost across many exchanges.
- TCP retransmission and single-stream head-of-line blocking can force subsequent data to wait for missing bytes.
- UDP can reduce wait time if the application tolerates datagram loss or discards expired data.
- If a UDP application must implement ACKs, retries, reordering, encryption, and congestion avoidance, the added overhead can be significant.
- Network conditions, RTT, packet size, CPU, socket queues, and application processing time often matter far more than a few bytes of header difference.

| Factor | TCP | UDP |
|---|---|---|
| Startup cost | Standard handshake | No UDP handshake |
| Base header | 20 bytes | 8 bytes |
| Waiting for missing data | Byte stream after a gap must wait for recovery to preserve order | Application decides whether to wait, drop, or process later datagrams |
| Retries | Built into TCP | Application/upper protocol implements if needed |
| Optimization for tight deadlines | Can suffer from head-of-line and retransmission delay | Can drop expired datagrams if business logic allows |

## 8. Socket API and How Applications View Both Protocols

On POSIX-like systems, TCP typically uses `SOCK_STREAM` and UDP uses `SOCK_DGRAM`:

```c
int tcp_fd = socket(AF_INET, SOCK_STREAM, 0);
int udp_fd = socket(AF_INET, SOCK_DGRAM, 0);
```

A TCP server typically calls `bind()`, `listen()`, and `accept()`. A client calls `connect()` to establish the connection. Afterward, both sides use `send()`/`recv()` or `read()`/`write()` to exchange the byte stream.

A UDP server typically calls `bind()` and then uses `recvfrom()` to receive datagrams along with the source address. The sender uses `sendto()` to send datagrams to the destination address. A UDP socket can also call `connect()` to associate a default peer at the OS API level, but that operation **does not create a UDP handshake** and does not prove the peer is active.

A practical difference is that TCP has a separate connected socket per peer after `accept()`, whereas a single UDP socket can receive datagrams from multiple peers on the same bound endpoint, depending on how the application manages sockets.

## 9. Example: The Same Request Using TCP or UDP

Suppose an application needs to send a small request to a server and receive a response.

### Using TCP

1. The client establishes a connection via the handshake.
2. The client sends the request over the byte stream; the application protocol must use framing so the server knows where the request ends.
3. TCP acknowledges and recovers lost data.
4. The server sends the response on the same connection.
5. The application can keep the connection open to send more requests, avoiding repeated handshakes.

### Using UDP

1. The client sends a datagram containing the request and destination address.
2. The server receives the datagram if the packet reaches the right socket and is not dropped.
3. The server sends a response datagram.
4. The client needs a timeout to detect when no response arrives.
5. When retrying, the client should keep the same Request ID; the server must deduplicate or handle idempotently to avoid executing the request twice.

UDP can avoid the initial handshake, but business reliability requires additional logic. TCP has built-in transport recovery, yet still needs protocol framing and business-level acknowledgment when confirming completion of an operation.

## 10. Choosing a Protocol Based on Application Requirements

Start from data semantics and the impact of packet loss, then consider overhead or latency.

### TCP Is Typically Suitable When

- The application needs a complete, ordered byte stream.
- Missing data must be recovered before processing subsequent data.
- You want built-in ACK, retransmission, flow control, and congestion control.
- The application protocol already has suitable stream framing.
- Connections can be kept open and reused across multiple exchanges.

Common examples: HTTP/1.1, HTTP/2, SSH, SMTP, file transfer, database access, and many client/server protocols.

### UDP Is Typically Suitable When

- Each message is independent and datagram boundaries are meaningful.
- The application can tolerate losing some datagrams or handles loss itself.
- Newer data is more valuable than stale, expired data.
- Multicast/broadcast is needed in a supported environment.
- An upper-layer protocol provides the needed mechanisms, or best-effort datagrams suffice.

Common examples: traditional DNS, DHCP, NTP, RTP media, telemetry, real-time games, and certain service discovery protocols. These examples may layer extra application mechanisms or security protocols on top; not all UDP flows tolerate data loss equally.

### Do Not Choose Based Only on Application Name

An application may use both TCP and UDP for different purposes. Traditional DNS uses UDP for standard queries and can fall back to TCP for cases like truncated responses or zone transfers. HTTP/3 uses QUIC over UDP, whereas HTTP/1.1 and HTTP/2 typically use TCP. Therefore, identify the specific protocol, version, and operational requirements rather than inferring from a product name.

## 11. Decision Questions Before Choosing

| Question | If Answer Is “Yes” | Evaluation Direction |
|---|---|---|
| Must every byte arrive completely and in order? | Yes | TCP or a protocol with equivalent reliability |
| Are individual message boundaries important? | Yes | UDP naturally preserves datagram boundaries; TCP needs framing |
| Does old data expire quickly? | Yes | UDP with a deadline/loss policy may fit |
| Can the application handle loss, retries, duplicates, and reordering itself? | No | Prefer TCP or a transport that already provides these mechanisms |
| Does the receiver need protection from a fast sender? | Yes | Use TCP flow control or an equivalent mechanism above UDP |
| Could traffic cause congestion on shared networks? | Yes | Appropriate congestion control is needed whether using TCP or UDP |
| Are there many small messages in the same session? | Yes | Compare handshake cost, connection reuse, and transport design |

If you choose UDP for critical data, design upfront how to handle loss, duplicates, out-of-order delivery, late arrival, peer restarts, and retries. If you choose TCP, design framing, message length limits, application timeouts, and error handling when connections reset.

## 12. Transport Reliability Does Not Mean Business Completion

TCP confirms that bytes have been received in-stream by the remote TCP stack. That does not prove the application has read the bytes, authenticated the user, written to the database, or committed the transaction. A connection can break after the server receives the request but before the client receives the response.

UDP can also achieve application-layer reliability if the protocol defines ACKs, Request IDs, retries, deduplication, and processing state. However, these mechanisms must be properly designed and operated; merely adding an ACK does not automatically solve duplicates or mid-processing crashes.

For example, a client sends a “create order” command over TCP or UDP and times out. In both cases, the client cannot conclude that the server did not create the order. The client needs a Request ID and a status query API or idempotency mechanism to retry safely. TCP delivers bytes reliably; it does not provide exactly-once execution for business operations.

## 13. Security and Authentication

TCP does not automatically encrypt payloads or authenticate applications. UDP does not automatically provide encryption or authentication either. Mechanisms like TLS typically run over TCP; DTLS or higher-layer protocol security can be used with UDP. QUIC integrates TLS 1.3 into its connection setup despite running over UDP.

When using UDP, applications must guard against source address spoofing, amplification/reflection, replay, and attackers sending datagrams that exhaust CPU/memory. When using TCP, you still need protection against SYN floods, connection exhaustion, application-layer injection, and other security risks. Choosing TCP or UDP does not replace proper design for authentication, authorization, encryption, and resource limits.

## 14. Observing TCP and UDP in Packet Captures

When investigating, start with IP addresses, protocol numbers, and ports. Then inspect characteristic fields:

| Capture Indicator | TCP | UDP |
|---|---|---|
| IP Protocol | TCP (6) | UDP (17) |
| Header | Source/Destination Port, Sequence, ACK, flags, Window, Checksum, options | Source/Destination Port, Length, Checksum |
| Session start | SYN, SYN-ACK, ACK | No UDP handshake |
| Transport-layer feedback | ACK and TCP flags | No standard UDP ACK |
| Data loss | May show Duplicate ACK, retransmission, RTO | Needs application sequence IDs or telemetry to detect |
| Ordering | TCP sequence/ACK and byte stream | Relies on application sequence IDs if present |

Useful Wireshark display filters:

```text
tcp
udp
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
udp.port == 53
```

Analysis filter names may vary by Wireshark version. `tcp.analysis.*` labels are inferred by the tool from the packet capture; UDP lacks standard sequence numbers for Wireshark to automatically detect loss or reordering across arbitrary applications.

On Linux, you can capture each protocol separately:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-session.pcap 'tcp and host 192.0.2.10'
sudo tcpdump -nn -i any -s 0 -w udp-session.pcap 'udp and host 192.0.2.10'
```

Replace the example address with the actual endpoint. When comparing both sides, capture at both sender and receiver if possible. Capturing at a single point only shows packets observed at that point; it does not by itself prove the destination application processed the data.

## 15. Common Misconceptions

**“TCP preserves the boundary of each `send()` call.”** False. TCP provides a byte stream; the application needs framing to recover message boundaries.

**“UDP is always faster than TCP.”** False. UDP has less transport-layer overhead and no UDP handshake, but actual latency depends on the network, application, and extra mechanisms. UDP retries or reordering logic can take longer than TCP.

**“UDP is unreliable, so it cannot be used for critical applications.”** Not necessarily. UDP can serve as the foundation for higher-layer protocols with ACKs, retries, congestion control, and security; QUIC is an example of a modern transport running over UDP.

**“TCP guarantees the server has finished executing the request.”** False. TCP acknowledges data at the transport layer, not business commits.

**“UDP is stateless in all cases.”** Base UDP does not maintain connection state like TCP, yet applications and operating systems may still keep socket state, connected peer defaults, session IDs, retry windows, or higher-layer protocol state.

**“Having no congestion control is a free advantage of UDP.”** False. Sending too fast can increase packet loss and degrade other flows. UDP applications need appropriate rate control.

## 16. Decision and Verification Workflow

Before choosing a transport for a feature:

1. Determine whether the data is a byte stream or independent messages.
2. Specify requirements for delivery, ordering, duplicates, and deadlines.
3. Clarify who is responsible for retries, ACKs, deduplication, and recovery upon peer restart.
4. Evaluate flow control, congestion control, buffer limits, and sending rates.
5. Measure RTT, throughput, loss, reordering, and tail latency under representative network conditions.
6. Verify framing if using TCP, or datagram size/MTU if using UDP.
7. Define security, authentication, and anti-replay at the transport or application layer.
8. Test scenarios involving packet loss, lost ACKs, duplicate packets, out-of-order delivery, timeouts, and overloaded receivers.

Do not select a protocol based solely on a benchmark over a clean LAN. Behavior over Wi-Fi, cellular networks, VPNs, high-RTT links, or lossy paths can differ substantially. Measure with a workload and environment close to production deployment.

TCP fits when an application needs a reliable, ordered byte stream and wants built-in recovery and control mechanisms. UDP fits when an application needs independent datagrams, values message boundaries, or wants full control over handling loss and expired data. The right decision is grounded in data semantics, deadlines, and recovery responsibility—not the assumption that one protocol is universally faster than the other.
