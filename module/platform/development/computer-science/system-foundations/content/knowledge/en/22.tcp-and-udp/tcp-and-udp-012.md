# QUIC: Connections Over UDP, Multiple Streams, and Fundamental Differences from TCP

TCP and UDP are the two familiar transport protocols in IP networks. TCP provides a reliable, ordered byte stream; UDP provides independent datagrams with minimal machinery. QUIC was designed to provide a modern transport service on top of UDP: featuring logical connections, built-in encryption, flow control, congestion control, packet loss recovery, and multiple independent data streams within a single connection.

QUIC is frequently mentioned alongside HTTP/3, yet the two concepts are not identical. QUIC is the transport protocol; HTTP/3 is the application protocol that uses QUIC to carry HTTP requests and responses. The most important difference compared to how HTTP/2 commonly runs over TCP is that QUIC manages multiple streams directly at the transport layer. Consequently, losing a packet carrying data for one stream does not necessarily block delivering already-received data for other streams.

## 1. Where Does QUIC Sit in the Network Stack?

In the traditional TCP model, applications commonly use TCP for a reliable byte stream and then layer TLS on top to encrypt the connection. With QUIC, the transport protocol runs over UDP and integrates the TLS 1.3 handshake into connection setup:

```mermaid
flowchart TB
    subgraph A[Applications over TCP]
        A1[HTTP / application protocol]
        A2[TLS]
        A3[TCP]
        A4[IP]
        A1 --> A2 --> A3 --> A4
    end
    subgraph B[Applications over QUIC]
        B1[HTTP/3 / application protocol]
        B2[QUIC and TLS 1.3]
        B3[UDP]
        B4[IP]
        B1 --> B2 --> B3 --> B4
    end
```

UDP provides the ability to send and receive datagrams across ports. UDP itself does not establish connections, number bytes, acknowledge data, retransmit lost packets, or perform congestion control. QUIC adds those required capabilities on top of UDP.

QUIC is predominantly implemented in *user space* within applications or networking libraries. Thus, developers can update loss-recovery algorithms, security, and flow control without waiting for OS kernel TCP stack updates. However, that also places implementation, testing, and resource management responsibilities onto the QUIC library.

QUIC is not simply "TCP wrapped in UDP." It has its own connection model, packets, packet numbering, streams, security handshake, and recovery mechanisms. These features are designed cohesively to support multiple streams and protect application data.

## 2. Connection Setup and TLS 1.3

QUIC uses TLS 1.3 to authenticate the server, negotiate keys, and protect data. TLS is not placed as a separate record layer underneath HTTP as TLS commonly runs over TCP; instead, TLS handshake messages are carried inside QUIC frames, and the handshake derives keys protecting QUIC packets.

For a new connection, the high-level flow is:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: QUIC Initial + TLS ClientHello
    S->>C: Initial / Handshake + TLS ServerHello and auth messages
    C->>S: Handshake + remaining TLS messages
    Note over C,S: Both sides establish keys and transport parameters
    C->>S: 1-RTT application data
    S->>C: 1-RTT application data
```

This is a simplified diagram omitting many details about keys, packet acknowledgments, addressing, and versions. In the typical case, QUIC can complete security setup and start exchanging application data after one network round-trip (*1-RTT handshake*). It avoids completing a full TCP handshake before starting a TLS handshake as in traditional TCP-plus-TLS.

Key points:

- TLS 1.3 provides authentication and key derivation; QUIC uses those keys to protect packets and transport data.
- Encryption is a mandatory part of QUIC. Application data is not sent in cleartext like an arbitrary UDP stream.
- QUIC transport parameters, such as stream data limits and idle timeouts, are negotiated during the handshake.
- QUIC includes version negotiation and client address validation mechanisms to support compatibility and limit certain forms of resource abuse.

### 0-RTT on Reconnection

When a client has connected previously and holds valid session information, QUIC can permit sending early data (*0-RTT data*) directly during the reconnection handshake. This lowers latency for suitable operations because the client does not wait for the handshake to finish before sending initial data.

However, 0-RTT data carries *replay* risks. An attacker could attempt to cause early data to be processed multiple times by the server under certain conditions. Therefore, applications should only enable 0-RTT for operations safe to repeat, or enforce suitable anti-replay mechanisms at the application layer. State-mutating operations such as money transfers, order creation, or incrementing counters should not be allowed over 0-RTT by default.

0-RTT does not mean the entire connection is instantly authenticated and finalized. It is an ability to send early data based on prior session state; the server can still reject early data and require the client to resend after the handshake finishes.

## 3. QUIC Connections and Connection IDs

TCP typically identifies a connection by the four-tuple of source IP address, source port, destination IP address, and destination port. If a mobile device switches from Wi-Fi to a cellular network and its IP address or port changes, the existing TCP connection no longer matches the old connection state.

QUIC uses a **Connection ID (CID)** to identify a logical connection. A CID lets an endpoint continue recognizing a connection even when path IP addresses or ports change, provided connection conditions and policies allow. A connection can use multiple CIDs; CIDs also help servers route packets to the right connection state across multi-server or multi-process deployments.

Network handoff example:

```mermaid
flowchart LR
    A[Wi-Fi Client: IP A, port 51000] -->|Connection ID X| S[QUIC Server]
    B[Cellular Client: IP B, port 62000] -->|Connection ID X / new CID| S
```

The new network address is not trusted automatically. QUIC has a *path validation* mechanism, commonly using `PATH_CHALLENGE` and `PATH_RESPONSE` frames, to verify that the endpoint can actually receive packets on that path. This limits address-spoofing attacks where an attacker tries to make a server flood a victim with large traffic.

Keeping a connection alive across path changes is commonly called *connection migration*. It helps phones, laptops, and devices moving between networks. However, migration does not guarantee every network switchover is seamless: prolonged signal loss, network policy changes, NATs, firewalls, or lost server connection state can still cause the connection to fail.

## 4. Stream Multiplexing: Multiple Streams in One Connection

A QUIC connection can contain many independent *streams*. Each stream is an ordered sequence of bytes within that stream's scope. Applications can read and write across multiple streams without opening a separate UDP/QUIC connection per stream.

QUIC supports two stream types:

- **Bidirectional stream:** both the stream initiator and the peer can send data on the same stream.
- **Unidirectional stream:** only the stream initiator sends data; the other side only receives.

Streams can be opened by either the client or the server. Stream IDs distinguish the initiator and stream type; applications do not need to manage separate transport connections per stream. Opening streams and sending data are subject to limits advertised by the peer, preventing an endpoint from creating unbounded streams to exhaust the other side's resources.

### Example: Multiple HTTP/3 Requests

A browser can fetch HTML, images, CSS, and JavaScript from the same server. HTTP/3 typically maps each required request/exchange onto its own QUIC stream:

```mermaid
flowchart TB
    C[Single QUIC connection] --> S1[Stream 0: HTML]
    C --> S2[Stream 4: CSS]
    C --> S3[Stream 8: Image]
    C --> S4[Stream 12: JavaScript]
    S1 --> R1[Ordered HTML data]
    S2 --> R2[Ordered CSS data]
    S3 --> R3[Ordered image data]
    S4 --> R4[Ordered JavaScript data]
```

Stream IDs in the diagram are illustrative. Each stream preserves its own byte order, while data from different streams can be interleaved in QUIC packets. The application does not have to wait for all image stream data before receiving ready CSS data.

QUIC does not define HTTP semantics itself. HTTP/3 specifies how to use streams, HTTP frames, headers, and HTTP control mechanisms over QUIC. Other applications can use QUIC streams for their own custom protocols.

## 5. Head-of-Line Blocking and How QUIC Reduces Packet Loss Impact

**Head-of-line blocking (HOL blocking)** occurs when trailing data cannot be delivered to the application because preceding data is not yet ready. TCP provides a single ordered byte stream. If a slice of bytes is lost, TCP must wait to retransmit that slice before delivering later bytes to the application, even if those later bytes have arrived.

This impacts HTTP/2 when multiple requests are multiplexed onto a single TCP connection. HTTP/2 has multiple streams at the application layer, yet their data sits inside a single TCP byte stream. One lost TCP packet can delay data delivery across all HTTP/2 streams on that connection.

QUIC maintains independent ordering per stream. If a packet carrying stream A's data is lost, fully received data for stream B can still be delivered to the application, provided B does not depend on the missing data and shared resource limits have not been reached.

```mermaid
flowchart TB
    subgraph T[TCP with multiple app streams]
        T1[Single TCP byte stream]
        T2[Lost byte slice]
        T3[Later data must wait]
        T1 --> T2 --> T3
    end
    subgraph Q[QUIC with multiple streams]
        Q1[Stream A: packet lost]
        Q2[Stream B: data fully received]
        Q3[Stream C: data fully received]
        Q2 --> Q4[Can deliver B]
        Q3 --> Q5[Can deliver C]
    end
```

This property is often described as QUIC avoiding inter-stream HOL blocking at the transport layer. Be precise about its limits: QUIC still enforces ordering within each individual stream, so losing part of stream A can still block later parts of A itself. Streams also share connection resources and congestion control; if the path is overloaded, all streams can still slow down.

Applications can also introduce dependencies themselves. For instance, stream B might hold data needed to decode stream A. Even though QUIC can deliver B early, the application must still wait on that logical dependency. QUIC removes a block caused by connection-wide byte ordering, not all task dependencies.

## 6. Flow Control and Congestion Control

These two mechanisms are frequently confused yet solve two different problems.

**Flow control** protects the receiver from being sent more data than it can accept or buffer. QUIC enforces data limits at both the stream level and connection level:

- Stream-level limits control how much data can be sent on each individual stream.
- Connection-level limits control total data sent across all streams within one connection.
- The receiver can update limits as the application consumes data and frees buffer space.

**Congestion control** protects the network from overload. QUIC tracks transmissions, acknowledgments, packet losses, and round-trip times to adjust in-flight data on the path. One QUIC connection typically shares congestion control state across its streams.

| Criterion | Flow Control | Congestion Control |
|---|---|---|
| Protects whom? | Receiver's buffers and processing capacity | The network and traffic flows sharing the path |
| Scope in QUIC | Per stream and whole connection | Primarily per connection / path |
| Key signals | Data limits advertised by peer | ACKs, packet loss, RTT, and path state |
| When limit is hit | Sender must not exceed data limits | Sender reduces or adjusts sending rate |

Because flow control exists at both stream and connection levels, one stream read slowly by an application can exhaust that stream's own limit. If total unconsumed data hits the connection limit, sending on other streams can also be restricted. Similarly, shared congestion control means packet loss and congestion on a connection can slow down multiple streams simultaneously.

## 7. Packet Numbering, ACKs, and Loss Recovery

QUIC numbers packets in separate *packet number spaces* for Initial, Handshake, and Application Data phases. ACKs can confirm received ranges of packet numbers, letting the sender know which packets arrived. ACK info, send timestamps, and RTT are used to detect packet loss and pace data transmission.

A common misconception is that QUIC simply resends the exact same packet with the same sequence number. When data is lost, QUIC creates a new packet with a new packet number and places frames containing the needed data inside it. Assigning new packet numbers avoids ambiguity between original transmissions and retransmissions, supporting cleaner timing measurements and ACK handling.

High-level process:

1. The sender builds a QUIC packet with one or more frames, such as stream data frames.
2. The receiver receives the packet and sends ACKs for received packet numbers.
3. The sender uses ACKs, RTT, and timers to detect likely lost packets.
4. Needed data from lost packets is scheduled for retransmission inside new packets, if still required.
5. The congestion control algorithm adjusts sending rate based on network signals.

Not all frames have identical retransmission semantics. Control frames may need to be resent to preserve protocol state; application data frames may no longer matter if the stream was canceled or the app no longer needs that data. QUIC handles recovery at the frame and protocol-state level rather than treating an entire UDP datagram as a monolithic block to repeat verbatim.

QUIC also has a PTO (*Probe Timeout*) mechanism to probe when expected ACKs have not arrived in time. Exact loss detection and congestion control algorithms can differ across implementations, while adhering to protocol rules for safe interoperability.

## 8. Connection Closing, Timeouts, and Resource Management

QUIC includes connection closing mechanisms and *idle timeouts*. If no activity occurs within the negotiated duration, endpoints can close the connection to free state. Applications can send keepalive signals or generate appropriate traffic if a session must stay open, though holding connections open indefinitely consumes memory and state on both sides.

When an application no longer needs a stream, it can finish its sending direction or reset/cancel the stream via QUIC mechanisms. Canceling a stream does not necessarily close the entire connection; other streams can continue. Decoupling stream lifecycles from connection lifecycles is an important advantage.

Servers must bound connection counts, stream counts, buffers, and unconsumed data. Transport limits and application policies work together to prevent a peer from consuming unbounded resources. Encryption and CIDs do not remove the need for load control, abuse prevention, and application-layer authentication.

## 9. Comparing QUIC and TCP

| Characteristic | TCP | QUIC |
|---|---|---|
| Foundation | Runs directly on IP | Runs over UDP |
| Data model | One ordered byte stream per connection | Multiple independently ordered byte streams in one connection |
| Security setup | TLS usually layered on top of TCP | TLS 1.3 integrated into the QUIC handshake |
| Encryption | TCP itself does not encrypt | Protecting application data is mandatory |
| Multiplexing | Application multiplexes over the TCP stream | Transport-layer stream multiplexing built in |
| Packet loss impact | Can block later bytes across the entire TCP stream | Data loss on one stream does not necessarily block other streams |
| Flow control | Per TCP byte stream | Per stream and whole connection |
| Congestion control | Per TCP connection | Per QUIC connection; shared across streams |
| Connection identification | Usually tied to address/port tuple | Uses Connection ID, supporting connection persistence across path changes |
| Deployment updates | Usually tied to kernel stacks and OS releases | Often implemented in user space, easier to update flexibly |
| Ecosystem | Very mature, broad support | Depends on UDP support, QUIC libraries, and network devices |

QUIC does not render TCP obsolete. TCP remains well-suited for many applications, legacy protocols, environments with strong TCP support, or cases where adopting QUIC yields insufficient benefit. QUIC shines when applications need multiplexing, reduced inter-stream HOL, integrated security, and path mobility.

## 10. HTTP/3 and QUIC's Role in Practice

HTTP/3 uses QUIC instead of TCP as its transport protocol. Each HTTP request/exchange maps to appropriate streams; HTTP frames and headers are carried inside those streams. HTTP/3 uses QPACK for header compression, with its own control mechanism to reduce cross-stream dependencies during header decoding.

This combination yields several traits:

- One QUIC connection can serve many concurrent HTTP/3 requests.
- Packet loss directly affects the data requiring retransmission, without forcing all streams to wait on a global TCP byte stream.
- TLS 1.3 and data protection are integrated inside QUIC.
- Connections can survive certain network address changes if CIDs, path validation, and endpoint policies allow.

QUIC can also carry protocols beyond HTTP/3. Besides streams, QUIC has a DATAGRAM extension for applications needing to send unreliable datagram-style messages inside a QUIC connection. DATAGRAM carries no retransmission or ordering guarantees like streams; the application must decide how to handle lost messages. This is an optional extension and should not be confused with default reliable stream data.

## 11. Costs and Limitations of Using QUIC

QUIC's capabilities come with costs and deployment constraints:

- Because QUIC runs over UDP, some enterprise networks, firewalls, or middleboxes may block, rate-limit, or handle UDP worse than TCP. Applications may need appropriate fallback mechanisms.
- Encrypting most protocol metadata makes packet inspection harder with traditional network tools. Administrators may need endpoint logs, qlog, or QUIC-aware analysis tools.
- Implementing congestion control, loss recovery, TLS, and stream management in user space requires high-quality libraries and frequent security updates.
- Encryption and packet processing in user space can increase CPU usage or data-copy overhead on some systems; actual performance depends on implementation, hardware, and workload.
- QUIC reduces inter-stream HOL blocking, but does not eliminate packet loss, congestion, propagation delay, or application logic dependencies.
- Connection migration assists path changes, yet cannot guarantee a connection survives every network change or server state loss.
- 0-RTT reduces latency yet requires replay consideration; not every application operation is suitable.

When evaluating QUIC, measure on real networks and workloads: handshake time, time to first byte, throughput, percentile latency, packet loss rate, CPU utilization, fallback rate, and connection drop counts. A protocol with more features is not automatically faster in every environment.

## 12. Scenarios and Self-Check

**Scenario 1:** An application using HTTP/2 over TCP has multiple requests in flight. One TCP packet is lost. Why might data for the other requests also slow down?

Because data for all HTTP/2 requests on that connection is multiplexed into the same ordered TCP byte stream. TCP must recover the lost byte slice before delivering subsequent bytes to the application, so packet loss can cause connection-wide HOL blocking.

**Scenario 2:** A QUIC packet carrying data for stream A is lost, while stream B has received all its data. Must B wait for A to be retransmitted?

Not necessarily. QUIC maintains order per stream, so complete data for B can be delivered even while A awaits retransmission. However, shared congestion control and connection-level flow control limits can still affect overall speed.

**Scenario 3:** A phone switches from Wi-Fi to cellular and its IP address changes. Why can QUIC keep the connection alive whereas ordinary TCP struggles to continue?

QUIC uses a Connection ID to identify the logical connection rather than relying solely on the old address/port tuple. Endpoints must validate the new path and meet CID, NAT, server state, and network policy conditions; thus migration is supported though not guaranteed in every situation.

**Scenario 4:** An application wants to use 0-RTT to send an order-creation command immediately upon reconnecting. Should this be enabled by default?

No. 0-RTT data can be replayed. An order-creation command mutates state and could create duplicate orders if processed multiple times. Only use it if the application layer has anti-replay defenses or ensures repeated execution is safe.

**Scenario 5:** One QUIC stream hits flow control limits. Does that mean the entire connection has hit congestion control?

No. Flow control limits how much data the sender may deliver to the receiver; congestion control regulates in-flight data to avoid network overload. These are two distinct mechanisms that can be triggered independently.

**Scenario 6:** QUIC runs over UDP. Can we conclude QUIC is unreliable because UDP does not retransmit packets?

No. UDP is only the underlying datagram layer. QUIC builds ACKs, loss detection, retransmission of needed frames, flow control, and congestion control to provide reliable transport for streams. The DATAGRAM extension is an optional case where applications can choose unreliable messages.

## Summary

QUIC builds a transport protocol over UDP, integrating TLS 1.3 and providing multiple independently ordered streams within a single connection. Compared to TCP, QUIC reduces inter-stream HOL blocking, supports per-stream and per-connection flow control, manages loss at the packet/frame level, and uses Connection IDs to support migration. These benefits come with implementation, observability, and security management costs; congestion control remains shared across streams and 0-RTT requires anti-replay design. Understanding these boundaries helps you choose between QUIC and TCP based on actual application requirements and network environments.
