# What QUIC Adds Beyond Raw UDP

## Lesson Objectives

After this lesson, you will be able to:

- Explain why QUIC runs over UDP while providing many features of a modern transport.
- Distinguish UDP datagrams, QUIC packets, QUIC streams, and QUIC DATAGRAM frames.
- Describe the roles of TLS 1.3, ACKs, loss recovery, flow control, and congestion control in QUIC.
- Explain multi-stream multiplexing and the limits of avoiding head-of-line blocking.
- Describe Connection IDs, path validation, and network path switching while a connection remains active.
- Compare QUIC against TCP and raw UDP, and recognize when QUIC fits.
- Inspect a QUIC session in Wireshark and understand the visibility limits of encrypted captures.

## 1. What Does Raw UDP Provide and What Is Missing?

UDP provides datagram transmission with a minimal header. An application can send a datagram to a destination IP address and UDP port without establishing a UDP-layer connection. Each datagram is independent; UDP does not guarantee delivery, ordering, deduplication, retransmission, flow control, or congestion control.

This simplicity works well for DNS, short queries, real-time media, and protocols that manage transmission behavior themselves. However, if an application needs reliable byte streams, multiple independent streams, encryption, and congestion control, it must implement them itself or adopt an upper-layer protocol.

**QUIC** is a transport protocol running over UDP. QUIC uses UDP as its underlying datagram carrier and adds functions such as:

- Connection setup and security negotiation based on TLS 1.3.
- Reliable, ordered data transfer inside streams.
- ACKs, packet-loss detection, and recovery by retransmitting needed data.
- Per-stream and connection-wide flow control.
- Congestion control and pacing to regulate network load.
- Multiplexing multiple streams over a single connection.
- Connection IDs and path validation to support network address changes.
- Unreliable datagram delivery via the QUIC DATAGRAM extension when negotiated.

~~~mermaid
flowchart TD
    A[Application] --> Q[QUIC transport]
    Q --> T[TLS 1.3: authentication and encryption]
    Q --> R[Streams: reliable byte streams]
    Q --> D[QUIC DATAGRAM: non-retransmitted data]
    Q --> C[ACK, loss recovery, flow control, congestion control]
    R --> U[UDP]
    D --> U
    T --> U
    U --> I[IP network]
~~~

QUIC does not make raw UDP itself reliable. The added features belong to QUIC and operate above UDP. An application sending raw UDP datagrams does not gain ACKs, streams, encryption, or congestion control merely because the network also carries QUIC.

## 2. Distinguishing UDP Datagrams, QUIC Packets, and QUIC Streams

These three concepts operate at different layers:

| Concept | Meaning | Characteristics |
|---|---|---|
| UDP datagram | UDP's unit of transmission | Carries UDP addresses/ports; UDP offers no delivery or ordering guarantees. |
| QUIC packet | QUIC protocol unit carried inside a UDP datagram | Carries a packet number, header, and frames; may be cryptographically protected. |
| QUIC stream | Logical byte stream inside a QUIC connection | Ordered and reliable within the stream; many streams can run concurrently. |

One UDP datagram can carry one or more coalesced QUIC packets per QUIC rules. One QUIC packet can carry multiple frames, such as `STREAM`, `ACK`, `CRYPTO`, `MAX_DATA`, or `DATAGRAM`. Do not treat UDP datagram, QUIC packet, and QUIC stream boundaries as identical.

A QUIC connection can hold multiple bidirectional and unidirectional streams, each with its own stream ID. Applications can dedicate separate streams to independent pieces of data rather than funneling everything into one byte stream like TCP.

## 3. TLS 1.3 Is Integrated Into QUIC

TCP is commonly paired with TLS in a two-layer stack: establish TCP first, then run the TLS handshake on top of the TCP connection. QUIC integrates TLS 1.3 directly into transport setup. TLS handles authentication, key negotiation, and encryption; QUIC uses the resulting keys to protect packets and transport data.

In a typical QUIC connection:

1. The client sends a QUIC Initial packet carrying the start of the TLS handshake, normally including `ClientHello`.
2. The server replies with QUIC packets carrying subsequent TLS messages.
3. Both sides authenticate and finish TLS 1.3 key negotiation.
4. Once appropriate keys are ready, application data flows inside encrypted QUIC packets.

QUIC does not run a separate TLS record layer inside UDP the way TLS runs over TCP. The TLS handshake maps onto QUIC `CRYPTO` frames; QUIC formats packets and protects transport payloads according to its own specification.

For HTTP/3, ALPN negotiates the application protocol `h3`. HTTP/3 is the HTTP protocol running over QUIC; QUIC itself is not synonymous with HTTP/3 and can carry other application protocols.

## 4. Connection Setup and Reduced RTTs

With TCP plus TLS 1.3, a new client typically completes the TCP handshake and then runs the TLS handshake. QUIC combines transport and TLS setup, so a fresh full connection can often become ready for application data in roughly one RTT, depending on network conditions and authentication steps.

QUIC also supports **0-RTT data** when a client resumes an earlier session with valid resumption credentials. The client can send early data alongside its Initial flight before the new handshake finishes. The server may accept or reject early data according to policy and protocol limits.

0-RTT carries replay risk: an early-data request can be replayed under certain conditions. Applications should send 0-RTT data only when the operation is safe under repeated execution or backed by proper idempotency/deduplication. 0-RTT does not mean the server handshake is fully verified or that every operation is safe to run immediately.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: QUIC Initial + TLS ClientHello
    S-->>C: QUIC Initial/Handshake + TLS response
    C->>S: QUIC Handshake/ACK
    Note over C,S: Keys and handshake complete per TLS progress
    C->>S: Application data in QUIC stream
~~~

Exact packet counts and timing depend on QUIC version, TLS, RTT, certificate size, client authentication, resumption, and path conditions. Never treat a high-level handshake diagram as a fixed packet count for all connections.

## 5. Reliable Streams and Multiplexing

A QUIC stream provides a reliable, ordered byte stream within that stream. If part of a stream's data is lost, QUIC recovers it; the application reads the stream in exact sent byte order.

The major difference from multiplexing over a single TCP connection is that **data loss on one QUIC stream does not force complete data already received on another stream to wait before delivery to the application**. QUIC continues processing and delivering independent streams while one stream recovers.

~~~mermaid
flowchart TD
    A[QUIC connection] --> B[Stream 0: request]
    A --> C[Stream 4: response metadata]
    A --> D[Stream 8: payload]
    B --> E[Ordered bytes in stream 0]
    C --> F[Ordered bytes in stream 4]
    D --> G[Ordered bytes in stream 8]
    H[Packet carrying stream 0 data lost] -.-> B
    H -.->|Does not block transport delivery of independent streams| C
    H -.->|Does not block transport delivery of independent streams| D
~~~

This reduces **transport-level head-of-line blocking across streams**. However:

- Data within a single stream must still be delivered in order; a lost segment stalls later data in that same stream.
- Streams still share congestion control and resources of the same connection. Path congestion slows all streams.
- Applications can create logical dependencies across streams, causing later streams to wait on earlier ones by design.
- Multiple QUIC connections sharing a bottleneck still compete for network capacity.

Thus, QUIC eliminates a major form of head-of-line blocking compared to TCP multiplexing, yet does not eliminate every source of waiting.

## 6. ACKs, Loss Detection, and Retransmission

Raw UDP has no built-in ACK or retransmission. QUIC adds `ACK` frames so endpoints report received packet numbers. ACKs can express packet-number ranges, telling the sender which packets arrived and which are likely lost.

QUIC detects loss using packet thresholds, time thresholds, and recovery timers. When reliable data is lost, QUIC resends the **data needing recovery** inside a new packet. A fresh packet number is assigned; QUIC does not resend the same packet number like a duplicate TCP segment.

This matters because a single QUIC packet can carry multiple frame types. If a packet drops, some frames need retransmission while `ACK` or control frames do not repeat identically. Recovery targets only the data needed to preserve reliable streams and transport state.

QUIC does not guarantee every packet reaches the destination. It provides recovery mechanisms for reliable data; if the connection closes or timers expire, the application can still encounter transfer errors.

## 7. Flow Control and Congestion Control in QUIC

QUIC enforces two distinct throttling layers:

### Flow Control

Flow control protects an endpoint's receive capacity. QUIC supports limits at two levels:

- **Per-stream flow control:** caps how much data can be sent on an individual stream via frames such as `MAX_STREAM_DATA`.
- **Connection-level flow control:** caps total stream data a peer can send across the connection via `MAX_DATA`.

Receivers raise limits as the application reads data and frees buffers, providing backpressure so senders do not overrun receive memory.

### Congestion Control

Congestion control protects network paths from overload. QUIC implements a congestion controller and loss recovery similar in goal to TCP, defined and executed inside the QUIC stack. The controller tracks ACKs, loss, RTT, and relevant signals to adjust the congestion window and pacing.

~~~mermaid
flowchart TD
    A[QUIC sender] --> B{Flow-control credit available?}
    B -->|No| C[Wait for MAX_STREAM_DATA / MAX_DATA]
    B -->|Yes| D{Congestion allowance available?}
    D -->|No| E[Wait for ACK / congestion controller]
    D -->|Yes| F[Send QUIC packet over UDP]
    C --> B
    E --> D
    F --> G[Receiver reads stream, sends ACK, updates credit]
~~~

The underlying UDP layer provides none of these bounds. They belong to QUIC. If an application sends raw UDP directly, it needs its own rate control or a congestion-controlled transport.

## 8. QUIC DATAGRAM: Unreliable Data Within QUIC

QUIC is not limited to reliable streams. The **QUIC DATAGRAM** extension lets applications send datagram frames that are not retransmitted. This suits data where the application tolerates loss or handles recovery itself, such as real-time state updates.

How QUIC DATAGRAM differs from QUIC streams:

| Feature | QUIC stream | QUIC DATAGRAM |
|---|---|---|
| Delivery | Reliable, ordered within stream | Unreliable; may be lost and is not retransmitted by QUIC |
| Per-stream flow control | Yes | `DATAGRAM` frames do not use stream flow control like `STREAM` data |
| Congestion control | Yes | Still governed by QUIC connection congestion control |
| Data boundaries | Byte stream; app defines framing | Preserves frame datagram boundary |
| Use cases | Content needing completeness and order | Expiring updates, media/game state, or best-effort data |

QUIC DATAGRAM remains protected by QUIC packet protection and shares connection congestion control. It is neither standalone raw UDP nor a way to transmit unbounded traffic onto the network.

To use QUIC DATAGRAM, both peers must negotiate support for the extension. The application must size datagrams within transport/path limits and handle loss itself if recovery is required.

## 9. Connection IDs and Network Path Migration

TCP typically identifies a connection by the 4-tuple of local and remote IP addresses and ports. If a client switches from Wi-Fi to cellular and its source IP/port changes, a standard TCP connection cannot continue as-is under the old tuple.

QUIC uses **Connection IDs (CIDs)** to identify connections at the QUIC layer, decoupled from any single IP/port tuple. This enables QUIC to keep a connection alive across endpoint address changes when both sides support it and policy allows.

When a new path appears, the endpoint must validate it before full use. QUIC uses `PATH_CHALLENGE` and `PATH_RESPONSE` frames to verify send/receive reachability over the new path. Connection IDs do not guarantee every network transition succeeds: NATs, firewalls, load balancers, CID rotation, timeouts, or policies can still affect migration.

~~~mermaid
flowchart LR
    A[Client on Wi-Fi<br/>old IP/port] --> Q[QUIC connection ID]
    Q --> S[Server]
    B[Client switches to cellular<br/>new IP/port] --> V[Path validation]
    V --> Q
    Q --> S
~~~

Connection IDs also help servers route packets to the right connection across tuple changes or multi-homed interfaces. A CID is not a secret credential; QUIC enforces rules on length, unpredictability, and CID rotation to limit endpoint tracking.

## 10. Comparing TCP, Raw UDP, and QUIC

| Criterion | TCP | Raw UDP | QUIC |
|---|---|---|---|
| Data model | Reliable, ordered byte stream | Independent, unguaranteed datagrams | Reliable streams; optional unreliable DATAGRAMs |
| Connection setup | TCP handshake | No UDP-layer handshake | QUIC handshake combining TLS 1.3 |
| Encryption | Not built in; commonly layered with TLS | Not built in | TLS 1.3 integrated into transport |
| ACKs and loss recovery | Yes | No | Yes for reliable data; DATAGRAMs not retransmitted |
| Flow control | Receive Window | Not built in | Per-stream and connection-wide |
| Congestion control | Yes | Not built in | Built into QUIC stack |
| Multiplexing | One byte stream per TCP connection; upper protocols can multiplex yet face transport HOL | App designs its own | Multiple independent streams over one connection |
| Migration on IP/port change | Standard TCP connection cannot keep old tuple | Datagrams can originate from new endpoint, but no standard connection migration | Connection IDs and path validation support migration |
| Deployment | Universally supported | Universally supported | Needs QUIC stacks on both ends and suitable UDP infrastructure |

QUIC combines reliable transport properties with deployment over UDP. It does not replace TCP or UDP in all situations: the choice depends on application requirements, endpoint support, network environment, and operational cost.

## 11. When Should You Choose QUIC?

QUIC fits when an application benefits from one or more of the following:

- Multiple independent streams on one connection while avoiding transport-level head-of-line blocking across streams.
- TLS 1.3 security integrated with transport setup.
- 0-RTT capability for replay-safe requests on resumed connections.
- Connection continuity across certain network changes, such as Wi-Fi-to-cellular handoffs.
- Transport-provided flow control, congestion control, and loss recovery.
- Mixing reliable streams and unreliable datagrams inside one connection when the extension is supported.

TCP remains a strong fit for many services, especially where existing infrastructure and libraries are heavily optimized for TCP or where a single reliable byte stream suffices. Raw UDP fits when an application needs simple datagrams and explicitly manages reliability, pacing, security, and framing itself.

QUIC has trade-offs too: implementation is more complex than raw UDP, encryption makes packet captures harder to inspect, user-space processing can raise CPU cost, and some networks block or rate-limit UDP. Applications need an appropriate fallback if QUIC cannot connect.

## 12. HTTP/3 and QUIC Are Not the Same Concept

HTTP/3 is the HTTP version built on top of QUIC as its transport. HTTP/3 maps requests and responses onto QUIC streams and uses QPACK for header compression. QUIC itself is a general transport; it is not restricted to carrying HTTP.

In a browser, an origin may be served over HTTP/3 via QUIC when client and server negotiate it successfully, typically via ALPN `h3`. If QUIC is unavailable due to blocked UDP or lack of server support, the client can fall back to HTTP/2 over TCP depending on capability and policy.

Do not say “HTTP/3 is UDP.” HTTP/3 runs over QUIC; QUIC runs over UDP; UDP is the underlying datagram layer.

## 13. Inspecting QUIC in Wireshark

QUIC packets are typically identified by UDP and QUIC header/version fields. Wireshark can dissect QUIC handshakes, packet numbers, and headers to a degree depending on version, though most transport and application payloads are encrypted.

Inspection steps:

1. Filter UDP and identify candidate QUIC flows; UDP port 443 is common, though QUIC can run on other ports.
2. Inspect QUIC Initial packets for version, Destination Connection ID, and visible handshake metadata.
3. Follow Version Negotiation, Retry, or Handshake packets if present.
4. Observe inter-packet timing, UDP datagram sizes, inferred loss/retransmissions, and path changes.
5. To decrypt frames, configure authorized TLS key logging from a supported application and load secrets into Wireshark per your test environment's security procedures.
6. Once decrypted, inspect `STREAM`, `ACK` ranges, flow-control, or `DATAGRAM` frames.

Useful display filters:

| Filter | Purpose |
|---|---|
| `quic` | Display packets recognized by Wireshark as QUIC. |
| `udp.port == 443` | Find UDP traffic with source or destination port 443; not every match is guaranteed to be QUIC. |
| `quic.long.packet_type` | Filter/inspect long-header packet types if supported by your Wireshark version. |
| `udp` | View all UDP traffic to locate QUIC on non-default ports. |

Exact QUIC display filter field names may vary across Wireshark versions. If a specific filter is unrecognized, expand packet details and select the field directly. Without TLS secrets, encrypted frames cannot be read purely from a packet capture.

### Command to Check HTTP/3 Support

If your installed `curl` build supports HTTP/3, you can test:

~~~bash
curl --http3-only -I https://example.com
~~~

This forces HTTP/3 without falling back to other HTTP versions. If `curl` reports HTTP/3 is unsupported, it may lack a QUIC backend; if the connection fails, the cause may also be the server, DNS, firewall, or UDP path. This is a controlled probe and does not prove every app on the machine uses QUIC.

## 14. Common Misconceptions

- **“QUIC is just UDP with encryption.”** QUIC also adds streams, ACKs, loss recovery, flow control, congestion control, pacing, and connection migration.
- **“The UDP underneath QUIC already guarantees reliability.”** UDP remains unreliable; QUIC implements stream reliability itself.
- **“Every piece of QUIC data is retransmitted.”** Reliable stream data is recovered; QUIC `DATAGRAM` frames are not retransmitted.
- **“Losing one QUIC packet blocks every stream.”** Loss on one stream does not necessarily block delivery on independent streams, though congestion and app dependencies can still affect multiple streams.
- **“QUIC skips congestion control because it runs over UDP.”** QUIC enforces congestion control; raw UDP has none built in.
- **“Connection IDs make QUIC survive every network switch.”** Migration requires path validation and can be constrained by NATs, firewalls, timeouts, or policies.
- **“QUIC and HTTP/3 are identical.”** QUIC is the transport; HTTP/3 is the HTTP protocol layered on QUIC.
- **“Capturing UDP/443 lets you read all HTTP/3 traffic.”** QUIC encrypts most payloads; decryption in Wireshark requires authorized TLS secrets.
- **“0-RTT is safe for every request.”** Early data carries replay risks; restrict it to replay-safe operations or enforce deduplication.

## Key Takeaways

Raw UDP offers only datagrams without built-in reliability, flow control, or congestion control. QUIC runs over UDP while adding TLS 1.3, reliable streams, ACKs/loss recovery, flow control, congestion control, multiplexing, and connection migration. Each stream has independent ordering, avoiding head-of-line blocking across independent streams; congestion control remains shared at the connection level and bytes within a single stream remain strictly ordered. QUIC DATAGRAM provides non-retransmitted datagrams while still honoring congestion control. When selecting a transport, weigh reliability, latency, security, deployability, and network UDP constraints.
