# Choosing Protocols, Message Types, and Connection Models

## Lesson Objectives

After this lesson, you will be able to:

- Choose TCP or UDP based on reliability, ordering, latency, throughput, and data size requirements.
- Distinguish TCP's byte stream from UDP's boundary-preserving datagrams.
- Design framing and message formats for application protocols running over TCP or UDP.
- Choose request-response, streaming, pub/sub, or continuous bidirectional communication models.
- Decide when to use short-lived connections, persistent connections, connection pools, or application-layer session logic.
- Recognize the implications of NAT, firewalls, load balancers, reconnects, and server state management.
- Identify when to use a higher-level protocol such as QUIC instead of building reliability mechanisms from scratch over UDP.
- Document trade-offs and test the design under realistic workloads.

## 1. Start from Application Requirements

Choosing a transport protocol is an architectural decision. Do not start by asking "Is TCP or UDP faster?" because real-world performance depends on workload, network conditions, implementation, and application goals. First define the data to transmit, what happens if data is lost or arrives out of order, allowable response times, and how endpoints manage sessions.

Key questions:

1. **Must the data arrive completely?** A payment transaction or configuration update usually cannot drop part of its payload.
2. **Does ordering matter?** A command stream or state updates may require ordered processing; independent telemetry samples may tolerate loss or reordering.
3. **Can the data be retransmitted?** For real-time audio/video, a packet arriving too late may no longer have value.
4. **Are messages small and independent?** Datagrams fit discrete messages with bounded size.
5. **Does the application need continuous streaming or request-response?** TCP provides a stream; UDP provides datagrams; the application layer decides how messages are packaged.
6. **Are multiple logical streams needed over a single connection?** A multiplexing protocol can reduce connection count but must address flow control and head-of-line blocking.
7. **What NATs, firewalls, or proxies exist in the network environment?** Network policies can affect the ability to keep TCP connections or UDP mappings alive.
8. **Who owns retries, deduplication, authentication, and congestion control?** These responsibilities must never be left ambiguous between client and server.

A good decision describes both functional requirements and failure behavior. For example: "Telemetry is sent every 100 ms; each sample is independent, old samples do not need retransmission, but the receiver must detect sequence gaps and discard stale data." That requirement leads to a different design than "Control commands must be acknowledged and executed exactly once at the business level."

## 2. Comparing TCP and UDP at the Transport Layer

| Characteristic | TCP | UDP |
|---|---|---|
| Model | Connection-oriented byte stream | Connectionless datagram |
| Setup | Three-way handshake | No mandatory transport handshake |
| Message boundaries | Does not preserve application message boundaries | Each datagram preserves its own boundary |
| Reliability | ACK, retransmission, and loss recovery within the connection | No default transport ACK or retransmission |
| Ordering | Delivers an ordered byte stream | Datagrams may be lost, duplicated, or arrive out of order |
| Flow control | Receive window | Application designs its own if needed |
| Congestion control | TCP stack adjusts via congestion control algorithms | Application/protocol above must implement an appropriate mechanism; must not send unboundedly |
| Overhead | Minimum 20-byte base header, excluding options | 8-byte header |
| Best suited for | File transfers, APIs, databases, SSH, most transactions requiring complete bytes | DNS, telemetry, real-time media, discovery, and independent messages |

TCP gives the application an ordered byte stream and handles much of the transport machinery that the application would otherwise have to build over UDP. However, TCP is unaware of request or transaction boundaries. The application still must define framing and handle timeouts at its own layer.

UDP preserves datagram boundaries but does not guarantee delivery. A successful `sendto()` only indicates that the OS accepted the datagram for sending; it does not confirm the receiver received or processed it. If the application needs reliability, ordering, or congestion control, it must use a protocol designed and tested for those requirements.

## 3. Choose TCP When You Need a Reliable Byte Stream

TCP is usually the right choice when:

- Data must arrive completely and in order.
- The application transfers files, documents, configurations, or large payloads.
- The protocol follows request-response and the server must respond based on the full request.
- Retransmissions and added delay during packet loss are acceptable.
- You want to leverage TCP flow control, congestion control, retransmission, and standard socket APIs.

For example, a client sends a multi-field configuration update command. If a chunk of bytes is lost, TCP retransmits and delivers a continuous byte stream to the application. The application still must validate the request, verify permissions, handle idempotency, and return the business result.

TCP does not guarantee that the server executed an operation simply because the client received an ACK. A TCP ACK confirms bytes were received by the receiving TCP stack per transport semantics; it is not an acknowledgement of a database commit or business action.

### Note on Head-of-Line Blocking

TCP delivers an ordered byte stream. If a segment is lost, newer data may already have arrived at the receiver, yet the application typically cannot receive bytes past the missing gap until the gap is recovered. This is stream-level head-of-line blocking.

For a file transfer application, waiting for lost bytes is usually correct because the file must be complete and in order. For multiple media streams or independent low-latency messages, having one stream stall on retransmission can delay unrelated data if everything shares a single TCP stream.

## 4. Choose UDP When Datagrams Are the Natural Data Unit

UDP is often suitable when:

- Each message is small, independent, and can be processed on its own.
- Stale data loses value quickly; resending it can be worse than skipping it.
- The application needs control over send timing and tolerates bounded loss.
- A small request needs a fast response without a separate transport handshake per exchange.
- The protocol provides sequence numbers, timeouts, authentication, and congestion control tailored to the workload.

For example, a client sends device position every 100 ms. If one sample is lost, a newer sample supersedes it. Resending an old sample could cause the receiver to process outdated information. The application can include sequence numbers and timestamps to detect gaps, duplicates, and expired data.

UDP is not automatically faster than TCP. It avoids certain transport mechanisms such as handshakes, retransmissions, and an ordered byte stream, yet the application may have to implement reliability, congestion control, pacing, security, and session management itself. A poorly designed UDP protocol can cause more packet loss, congestion, or amplification than TCP.

### UDP Needs Congestion Control

Do not treat UDP as a way to bypass congestion control. Applications sending UDP must pace their rate, react to congestion/loss, and respect path limits. For real-time media, bitrate adaptation, pacing, and receiver feedback can be used. For new protocols, build on standards and reviewed implementations rather than inventing unbounded sending loops.

## 5. Designing Message Types: Stream vs. Datagram

The transport protocol does not define the full message structure. The application needs to specify message type, version, length, identifier, payload, and error handling.

### TCP: Framing for a Byte Stream

TCP can split a single `write()` into multiple segments or coalesce multiple writes during transmission. A single `read()` may also return fewer bytes than requested. Therefore, never assume one write corresponds to one read.

Common framing styles:

| Framing style | How it works | Best suited for | Notes |
|---|---|---|---|
| Fixed-size | Every message has a fixed byte count | Simple records, fixed structure | Hard to evolve when payload sizes vary. |
| Delimiter-based | Ends with a separating character/sequence | Text lines, command protocols | Requires delimiter escaping or line length limits. |
| Length-prefixed | Header carries payload length | Binary protocols and variable-size messages | Validate length before allocating; handle partial headers/bodies. |
| Self-describing format | Structured format such as CBOR/Protobuf with explicit framing | Complex schemas and versioning | Still needs rules to delimit messages on the stream. |

Example length-prefixed frame:

~~~text
+----------------------+------------------------------+
| Length: 4 bytes      | Payload: Length bytes        |
+----------------------+------------------------------+
~~~

Frame-reading pseudocode must loop until both header and payload are complete:

~~~text
read_exactly(4 bytes) -> header
length = decode_length(header)
if length > MAX_FRAME_SIZE:
    reject_connection()
else:
    read_exactly(length bytes) -> payload
    parse_message(payload)
~~~

`read_exactly` is a logical operation; it does not mean a single `recv()` call will always return enough bytes. The implementation must handle partial reads, EOF, timeouts, and connection teardown. Check for integer overflow when adding header length to payload length.

### UDP: One Datagram Is One Receive Unit

UDP preserves datagram boundaries. If an application sends one datagram, the receiver reads one corresponding datagram. However, if the receive buffer is smaller than the datagram, data may be truncated depending on the API; the receiver must detect truncation or enforce appropriate payload limits.

A UDP message might carry:

~~~text
+---------+---------+-----------+----------------+---------+
| Version | Type    | Message ID| Sequence/Time  | Payload |
+---------+---------+-----------+----------------+---------+
~~~

The fields above are design examples. Only add sequence numbers, timestamps, message IDs, or flags when the application clearly needs them. Enforce a maximum datagram size and avoid IP fragmentation; across the Internet, payloads smaller than the effective MTU are usually much easier to operate.

## 6. Versioning, Message Types, and Compatibility

An application protocol should specify how client and server interpret message versions. A header might include:

| Field | Purpose |
|---|---|
| Version | Identifies the schema/protocol version. |
| Type | Distinguishes request, response, event, error, or control messages. |
| Length | Specifies payload length when framing needs it. |
| Request ID | Correlates a response with its matching request. |
| Sequence number | Detects gaps, duplicates, or reordering if needed. |
| Flags | Options such as compression, fragmentation, or priority if defined by the protocol. |
| Payload | Business content. |

Do not use a version field to silently change semantics that older clients cannot understand. Define compatibility rules: whether new fields are optional, whether unknown message types are ignored or return an error, and how client and server negotiate capabilities.

With TCP, a request ID is useful when a single connection has multiple in-flight requests or responses may complete out of order at the application layer. With UDP, a message ID/sequence number helps identify duplicate, lost, or out-of-order datagrams. Avoid reusing IDs too quickly if the receiver may still hold old state.

## 7. Choosing an Application Communication Model

### Request-Response

The client sends a request and waits for a response. This is common for APIs, RPCs, and queries. TCP fits when requests/responses need complete bytes; UDP can fit small queries if the protocol handles timeouts, retries, response matching, and amplification risk.

A request-response protocol should define:

- Request ID or correlation ID.
- Deadline/timeout per request.
- Error codes and retry rules.
- Idempotency or idempotency keys for state-changing operations.
- Maximum request/response sizes.
- How connections are closed or reused.

### Streaming

Streaming transfers continuous data or sequences of chunks. TCP usually fits file transfers, log streams, and content requiring completeness. UDP can fit real-time audio/video when expired frames do not need retransmission; the protocol typically needs timestamps, sequence numbers, a jitter buffer, and feedback.

### Publish-Subscribe

Publishers send events to one or more subscribers via a broker or appropriate multicast. TCP is commonly used between clients and brokers to ensure a reliable byte stream; UDP multicast can fit managed networks when one datagram must reach many receivers, though delivery, membership, and loss recovery must be designed explicitly.

### Continuous Bidirectional

A bidirectional connection allows both client and server to send events at any time. Persistent TCP connections work well for control channels, WebSockets, or custom protocols. With UDP, both endpoints send independent datagrams and the application must define peer/session tracking, authentication, and state timeouts.

## 8. Choosing Connection Models and Lifecycles

### Short-Lived Connections

The client opens a connection, sends one or a batch of requests, receives responses, and closes. This model is easy to reason about and limits long-lived state, but adds repeated handshakes, TLS setups, and connection churn. For many small requests, opening a new connection per request increases latency and resource usage.

### Persistent Connections

The client keeps a connection open to send multiple requests or stream data. Benefits include avoiding repeated handshakes and supporting bidirectional exchange. In return, the system must manage idle timeouts, keepalives, reconnects, server restarts, connection draining, and connection limits.

### Connection Pools

A pool maintains a set of TCP connections for reuse. You must configure max connections, max idle count/time, max lifetime, validation, queue timeout, and retry policy. Connections can be closed by the server or middleboxes while idle; the pool must evict stale connections and retry only safe operations.

### UDP Peer/Session

UDP has no transport-layer connection handshake. Still, the application can maintain logical sessions based on peer address, tokens, connection IDs, or protocol state. UDP sessions need idle timeouts, session count caps, authentication, and handling for NAT rebinding if endpoints can change.

| Model | Advantages | Costs / Risks |
|---|---|---|
| Short-lived TCP | Simple lifecycle, short-lived state | Repeated handshakes and TLS setups, connection churn. |
| Persistent TCP | Fewer handshakes, supports bidirectional streams | Idle timeouts, reconnects, state and resource management. |
| TCP connection pool | Reuses connections, bounds concurrency | Stale connections, pool exhaustion, fairness, and multi-layer timeouts. |
| UDP stateless request | Minimal transport state, fits small datagrams | No delivery guarantee; needs timeouts, IDs, and anti-spoofing. |
| UDP session logic | Supports peer state and real-time protocols | Must manage state, expiry, security, congestion, and NAT rebinding. |

## 9. Multiplexing and Head-of-Line Blocking

Multiplexing allows multiple logical requests or streams to share a single transport connection. It reduces connection counts and can improve resource management, though its semantics depend on the protocol.

If multiple requests share a single TCP byte stream, losing one segment can block delivering subsequent bytes to that stream's parser. A protocol can multiplex many requests yet still suffer TCP head-of-line blocking at the transport layer.

QUIC runs over UDP and provides multiple independent streams with reliability, encryption, and congestion control built into QUIC. Losing data on one stream does not necessarily block delivering ready data on other streams, though packet loss still affects congestion and retransmission of needed frames. HTTP/3 uses QUIC. This is an example of using UDP as a substrate for a higher-level transport protocol, not evidence that raw UDP is reliable on its own.

Choose multiplexing only when the application needs concurrency or stream independence. Evaluate stream limits, flow control, fairness, cancellation, and behavior when one request stalls.

## 10. Security and Protocol Protection

Neither TCP nor UDP authenticates users or encrypts payloads on its own. Protection relies on upper-layer protocols:

- TLS is commonly used over TCP for server authentication, encryption, and integrity protection; mTLS when client certificate authentication is needed.
- DTLS provides TLS-like security for suitable datagram protocols.
- QUIC integrates TLS 1.3 into its handshake and protects packets per the QUIC design.
- Application tokens or message authentication may also be needed per session, tenant, or device.

Design principles:

- Authenticate before allocating large session resources or sending large UDP responses.
- Cap message size, request rate, byte rate, and session count.
- Enforce timeouts on handshakes, requests, and idle connections.
- Protect against replays when messages can be resent or replayed.
- Do not trust a UDP source IP/port as an authenticated identity.
- Avoid response amplification for unverified small UDP requests.
- Do not roll your own cryptography or congestion control algorithms.

## 11. NAT, Firewalls, and Operability

TCP connections usually create state on NATs and stateful firewalls. If a connection stays idle longer than the timeout, mappings/state may be evicted while endpoints still believe the socket is open. Persistent connection applications need appropriate keepalives or heartbeats, idle eviction, and reconnects.

UDP mappings are typically created or refreshed when a NAT observes datagrams. Mappings can expire after an idle period; the public port may change when a mapping is recreated. Real-time or peer-to-peer applications must account for NAT traversal, endpoint discovery, and NAT rebinding.

Some environments block UDP or allow UDP only on specific ports. When choosing UDP, verify firewall policies and fallback strategies if the protocol supports them. Do not assume UDP can pass simply because the corresponding TCP port is allowed.

With L7 load balancers, client-to-proxy and proxy-to-backend are two separate connections. You must manage timeouts, connection pools, health checks, and backend draining on both sides.

## 12. Protocol Selection Examples by Workload

| Workload | Commonly suitable option | Rationale and conditions |
|---|---|---|
| REST APIs and web services | TCP with TLS; HTTP/1.1 or HTTP/2 | Needs complete request/response, broad ecosystem and tooling. HTTP/3 uses QUIC over UDP when supported by client/server. |
| File transfers or backups | TCP or a high-level reliable protocol | Bytes must be complete and ordered; app-layer retry/resume may still be needed. |
| Database connections | Typically TCP | Protocol needs ordered command/response exchanges and session state. |
| Standard DNS queries | UDP commonly used; TCP also supported when needed | Small datagrams and query-response; TCP used for certain large responses, zone transfers, or protocol fallback. |
| Real-time voice/video | UDP with RTP/RTCP or suitable transport | Past-deadline packets can be dropped; needs jitter buffer, pacing, congestion feedback, and security. |
| Independent telemetry samples | UDP with sequence/timestamp, or TCP if loss is unacceptable | Decision depends on whether loss is tolerated, buffering requirements, and retry cost. |
| SSH / remote shell | TCP | Needs a reliable byte stream and ordered interactive traffic. |
| Real-time game state | UDP or QUIC/specialized transport | Can prioritize latest state, but must design selective reliability, authentication, and congestion handling. |

These are common choices, not rigid rules. A single system can use multiple transports for different traffic classes: TCP for control/configuration and UDP for real-time media or telemetry.

## 13. Message Design Examples for Two Transports

### TCP Control Protocol

A client sends commands requiring explicit responses:

~~~text
Frame = Length(4 bytes) + Version(1) + Type(1) + RequestID(8) + Payload
~~~

Rules:

1. Server reads the full 4-byte length.
2. Reject frames exceeding `MAX_FRAME_SIZE` before allocating memory.
3. Read the full header and payload, handling partial reads.
4. Validate message type/version and request authorization.
5. Send a response carrying the matching `RequestID`.
6. Client enforces a deadline and distinguishes transport ACKs from application responses.
7. Upon reconnect, the client does not blindly resend non-idempotent operations if the prior outcome is unknown.

### UDP Telemetry Protocol

A device sends independent samples:

~~~text
Datagram = Version(1) + Type(1) + DeviceID(8) + Sequence(4) + Timestamp(8) + Payload
~~~

Rules:

1. Keep datagrams below the chosen size limit to reduce fragmentation risk.
2. Receiver validates version, type, device identity/token, and length.
3. Use sequence numbers to detect gaps, duplicates, and reordering.
4. Discard expired samples if newer data has superseded them.
5. Cap send rate and react to congestion/loss.
6. Do not allocate large session state before authenticating the source per protocol design.

Field sizes in these examples are illustrative. Real protocols must specify byte order, alignment, maximum payload, version negotiation, authentication, and malformed-packet handling.

## 14. Retries, Timeouts, and Idempotency

TCP retransmission guarantees byte retransmission at the transport layer as long as the connection remains recoverable. It does not replace application-layer request retries. If a connection resets after the server executed an operation but the response was lost, the client cannot know whether the operation succeeded.

For operations with side effects, use durable idempotency keys or request IDs so the server can recognize duplicate retries. Set an overall request deadline; do not let individual retries extend indefinitely.

UDP request-response requires application-managed timeouts and retries if reliability is desired. Retries must include backoff and jitter, a retry cap, server-side deduplication, and congestion control. Resending immediately upon missing a response can worsen congestion.

| Decision | Question |
|---|---|
| Connect timeout | How long to wait to establish a transport connection? |
| Handshake timeout | What is the deadline for TLS or application negotiation? |
| Request deadline | How long may the entire operation take? |
| Read/write timeout | How long does the application wait for data or send progress? |
| Retry policy | Which errors are retried, up to how many attempts, and with what backoff? |
| Idempotency | If a request is sent twice, will it cause duplicate side effects? |

## 15. Decision Process

Follow this sequence when designing a protocol:

1. List message types, sizes, frequencies, and directions.
2. Classify messages by whether they need reliable delivery, ordering, or freshness.
3. Set target latency/deadlines and throughput.
4. Choose TCP if an ordered reliable byte stream is required and head-of-line behavior is acceptable.
5. Choose UDP if datagrams are independent, loss is acceptable, or a higher-level protocol provides appropriate mechanisms.
6. If multiple reliable streams are needed with better latency when one stream loses a packet, evaluate QUIC rather than building a transport over UDP.
7. Choose framing/message schema, versioning, request IDs, and error semantics.
8. Choose connection lifecycle: short-lived, persistent, pool, or session logic.
9. Design timeouts, retries, idempotency, authentication, rate limits, and congestion control.
10. Verify NAT/firewall/load balancer behavior and implement fallbacks when a transport is unavailable.
11. Benchmark under realistic workloads with packet captures at appropriate observation points.
12. Document rationale, trade-offs, failure modes, and operational procedures.

## 16. Pre-Deployment Test Matrix

| Scenario | What to verify |
|---|---|
| Packet loss | TCP retransmission; UDP sequence gaps and feedback. |
| High RTT/jitter | Deadlines, timeouts, buffering, and user experience. |
| Reordering/duplicates | UDP deduplication and ordering logic; TCP stream semantics. |
| Large payloads | TCP framing/flow control; UDP size limits and fragmentation. |
| Server restart | Reconnects, session recovery, and request outcome ambiguity. |
| NAT idle timeout | Keepalives, heartbeats, stale mappings, and reconnects. |
| Bursts/concurrency | Rate limits, queues, backpressure, and resource caps. |
| UDP blocked | Fallback or clear error reporting if supported by protocol. |
| Malformed messages | Parser bounds, validation, and connection teardown handling. |
| Duplicate retries | Idempotency keys, duplicate suppression, and consistency. |

## 17. Common Misconceptions

- **"UDP is always faster than TCP."** UDP skips some transport behaviors, yet latency and throughput also depend on workload, network, and implementation.
- **"TCP sends one message and the receiver reads one message."** TCP is a byte stream; framing and partial read/write handling are required.
- **"UDP does not need congestion control."** Applications/protocols using UDP still must pace traffic and respond to congestion.
- **"TCP ACK means the transaction committed."** ACK is transport-only; application acknowledgement is needed for business outcomes.
- **"UDP socket `connect()` creates a TCP-style connection."** UDP `connect()` usually just sets a default peer and filters endpoints in the socket API; there is no UDP three-way handshake.
- **"Persistent connections are always better."** They reduce handshakes but increase state, timeout, reconnect, and connection management complexity.
- **"Adding ACK/retry to UDP is enough for a reliable transport."** You also need ordering, deduplication, congestion control, flow control, security, and edge-case handling; prefer standard protocols where appropriate.
- **"QUIC is no different from UDP."** QUIC builds reliable, encrypted, multiplexed streams on top of UDP; its semantics differ from raw UDP.
- **"NAT mappings and application sessions are the same thing."** NAT state on a middlebox is distinct from application-managed session state.
- **"Source IP is the client's identity."** NAT, proxies, and spoofing mean IP addresses cannot replace authentication.

## Key Takeaways

Choose TCP when the application needs an ordered reliable byte stream and can tolerate retransmissions and head-of-line blocking. Choose UDP when messages are independent datagrams, expired data can be dropped, or a higher-level protocol already defines reliability, ordering, security, and congestion behavior. TCP requires framing because streams do not preserve message boundaries; UDP preserves datagram boundaries, yet the application must bound sizes and handle loss, duplicates, and reordering. Choose request-response, streaming, pub/sub, or continuous bidirectional exchange based on how data flows; choose short-lived, persistent, pooled, or session logic based on latency and state cost. Define versions, message IDs, timeouts, retries, idempotency, authentication, and rate limits. Verify NATs, firewalls, and load balancers, measure with realistic workloads, and document trade-offs before deployment.
