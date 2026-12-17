# Boundaries Between Building a Custom Protocol and Using an Existing Protocol

UDP provides only sending and receiving of datagrams. It does not guarantee datagram arrival, eliminate duplicates, reorder data, retransmit on loss, or provide flow control or congestion control for the application. When a system requires these properties, the engineering team must decide whether to adopt an existing protocol or build mechanisms at the application layer.

The decision is not simply choosing TCP vs. UDP. You must specify which data must be reliable, which data can expire, where ordering matters, what maximum latency is acceptable, and whether the team can sustain operating a custom protocol. Building a custom protocol can make sense when specific transport semantics cannot be met by existing protocols. However, it creates long-term responsibility for loss recovery, congestion control, security, compatibility, and observability.

In the NETWORK_PROTOCOL_TCP_UDP module, this lesson establishes the boundary between plain UDP, application-implemented reliability, and proven standard protocols. After this lesson, you will be able to translate business requirements into transport properties, compare TCP, QUIC, and UDP, recognize when custom reliability is justified, and list the engineering obligations required before building one.

## 1. Start from the data requirements

Not all data requires the same kind of reliability. A money transfer command, a position update, and a video frame have vastly different consequences if a datagram is lost or delayed.

Characterize each data type using these questions:

- **Is data loss acceptable?** If one measurement sample drops, can the application skip it and use the next sample?
- **Does order matter?** Does newer data invalidate older data, or must every record be processed sequentially?
- **Does the data have a deadline?** Is a message arriving past its deadline still valuable?
- **Is acknowledgment needed?** Do you only need to know the peer received the packet, or that the application processed and persisted the outcome?
- **Is retransmission needed?** Resending improves delivery reliability at the cost of latency and network load.
- **Can load spike abruptly?** How must the system bound sending rate, queues, and in-flight data?
- **Are there multiple receivers?** Multicast or broadcast can cause individual ACKs from every receiver to trigger feedback implosion.
- **What security is required?** What level of peer authentication, encryption, anti-spoofing, and anti-replay is needed?

A concise requirements table often avoids generic debates like “UDP is faster” vs. “TCP is more reliable”:

| Data type | Losing one unit | Ordering | Deadline | Typically suitable design |
|---|---|---|---|---|
| Account update command | Unacceptable | Per business rules | Can wait for confirmation | Reliable protocol, business confirmation, and idempotency |
| Periodic telemetry | Can drop a sample | Newer sample may replace older | Short | UDP or rate-limited datagram protocol |
| Configuration file | Unacceptable | Must be ordered or offset-based | Usually not ultra-tight | TCP, QUIC stream, or existing file-transfer protocol |
| Real-time audio | Can tolerate some frame loss | Order and timestamps matter | Very short | RTP/UDP with jitter buffer, concealment, and load control |
| Latest control state | Old updates expire fast | Only latest state matters | Very short | Datagrams with sequence/version and stale-drop policy |

Never choose a protocol based solely on the name of the data. A telemetry system might carry audit events that must not be lost alongside periodic sensor readings that can be dropped. Classify per message type.

## 2. What does UDP provide and what does it leave to the application?

UDP provides message-bounded datagrams, ports for socket demultiplexing, and checksums per UDP/IP rules. Each send is an independent datagram. UDP establishes no stateful connection like TCP and includes no built-in reliable transport mechanisms.

Applications using raw UDP must accept or handle these scenarios themselves:

- Datagrams dropped with no direct notification from UDP.
- Datagrams arriving out of order.
- Duplicated datagrams.
- Oversized datagrams or truncation in receive buffers.
- Kernel dropping datagrams when the socket receive queue fills.
- Peer going down without the application noticing immediately.
- Network congestion if the application sends too quickly.

Having no UDP handshake does not mean the application needs no session setup. If the application requires version negotiation, authentication, key exchange, session ID allocation, or state sync, it must design those steps itself or choose a protocol that already provides them.

A key principle: **do not add reliability blindly just because UDP lacks ACKs**. First ask whether the business truly needs every datagram retransmitted. For real-time data, a message arriving past deadline can cause more harm than dropping it.

## 3. What problems do existing protocols solve?

### TCP

TCP provides a reliable, ordered byte stream. It handles sequence numbers, ACKs, retransmissions, flow control, and congestion control. Applications still must define framing to mark message boundaries and handle connection errors or ambiguous business outcomes when connections drop.

TCP fits when every byte must arrive in order and waiting for retransmissions is acceptable. One drawback is head-of-line blocking within the single byte stream: losing a chunk of bytes blocks delivery of subsequent bytes.

### QUIC

QUIC runs over UDP while providing security, reliability, and congestion control for streams. Multiple streams carry independent ordering, reducing the impact of packet loss in one stream blocking data in another. QUIC also offers a `DATAGRAM` extension for data not needing stream reliability, where supported by applications and libraries.

QUIC fits when you need multiple logical streams, modern built-in security, and transport control that TCP's single-stream architecture handles poorly. Applications still choose between reliable streams and unreliable datagrams, handle deadlines, and design business semantics.

### RTP and real-time protocols

RTP is widely used to carry real-time media, typically over UDP. RTP provides sequence numbers and timestamps so applications can detect loss, reorder packets, and synchronize media. RTP does not guarantee retransmission of every packet; applications use jitter buffers, packet loss concealment, FEC, or deadline-aware feedback.

### DTLS

DTLS secures datagrams, providing authentication and encryption per protocol version configuration. DTLS does not turn UDP into a reliable, ordered stream like TCP. Datagrams can still be lost or arrive out of order; the application still decides reliability.

| Technology | Reliability/ordering | Security | When to consider |
|---|---|---|---|
| Raw UDP | No delivery or ordering guarantees | No built-in encryption | Loss is acceptable or application supplies custom logic |
| TCP | Reliable, ordered byte stream | Needs TLS or other mechanism | Delivering complete ordered data |
| QUIC stream | Reliable streams, independent ordering | Built-in security in QUIC | Multiple independent streams needing reliability and security |
| QUIC DATAGRAM | Unreliable datagrams with datagram semantics | Secured by QUIC connection | Deadline-sensitive data not needing stream retransmission |
| RTP/UDP | Sequence/timestamps; reliability up to app | Can use SRTP | Real-time audio/video |
| DTLS/UDP | Secures datagrams; adds no TCP-style reliability | Yes | Need datagram security while preserving datagram semantics |

Never confuse a security protocol with a reliability protocol. DTLS solves datagram security; it does not supply TCP-style retransmissions or byte ordering.

## 4. When to use an existing protocol?

Prefer an existing protocol when:

- The requirement is complete ordered delivery and TCP meets it.
- The application needs multiple independent streams and QUIC meets it.
- The problem belongs to an established domain with standard protocols, like real-time media or time synchronization.
- The team lacks deep expertise in designing congestion control, protocol security, and protocol operations.
- Interoperability with external devices, libraries, or partners is required.
- The system needs fast delivery and observability/debugging using standard tools.

Existing protocols bring value beyond code: documentation, libraries, interoperability, diagnostic tooling, operational maturity, and community-vetted security fixes.

However, “existing” does not automatically mean “suitable.” Check semantics, size limits, target-platform support, proxy/firewall traversal, deployability, latency requirements, and operational overhead.

## 5. When is building custom reliability over UDP justified?

Building custom reliability should only be considered when specific requirements cannot be reasonably met by existing protocols or proven libraries. Justifiable cases can include:

- **Partial reliability:** only certain message types need retransmission; expired data is dropped.
- **Latest-value semantics:** only the newest state matters; obsolete updates can be discarded.
- **Deadline-aware recovery:** retransmission helps only if it beats the deadline.
- **Selective repair:** repairing only critical pieces rather than resending everything.
- **FEC:** adding redundant data to recover some losses without waiting for retransmission.
- **Specialized multicast or fan-out:** one source sending to many receivers where individual ACKs from every peer are infeasible.
- **Integrating with specialized hardware or legacy protocols:** devices requiring a specific custom wire format unsupported by standard stacks.

These are semantic and architectural reasons—not simplistic rationales like “UDP has smaller headers” or “we want it faster.” A custom protocol can introduce handshakes, ACKs, retransmissions, and security layers that raise total latency and complexity beyond an existing solution.

## 6. The true cost of custom reliability

When adding reliability atop UDP, a team must design and test at least the following components:

| Component | Design questions |
|---|---|
| Message ID / sequence | How to identify messages, detect duplicates, and handle wraparound? |
| ACK semantics | Does an ACK confirm packet receipt, message acceptance, or business commit? |
| Retransmission | When to resend, what parts to resend, and when to give up? |
| RTT/RTO | How to estimate latency and set timeouts to avoid premature or sluggish retries? |
| Reordering | How long to buffer out-of-order data and when to skip gaps? |
| Duplicate suppression | How long to retain ID history and how to respond to repeated messages? |
| Flow control | How to avoid overflowing the peer's buffers? |
| Congestion control | How to back off under network congestion and share fairly with other traffic? |
| Fragmentation/reassembly | How to bound size, fragment counts, memory, and assembly timeouts? |
| Session lifecycle | How to detect peer loss, reconnect, and expire stale state? |
| Security | How to authenticate peers, encrypt, and prevent replay and spoofing? |
| Versioning | How do software versions negotiate features and maintain compatibility? |
| Observability | How to measure loss, retries, RTT, queue depth, and protocol errors? |

An implementation with ACKs and retransmissions but no congestion control can worsen network congestion during packet loss. An implementation with retransmissions but unbounded queues can hold unacknowledged data until memory runs out. An implementation with sequence numbers but no anti-replay can re-execute stale messages.

Reliability is not a toggle switch. It is a coherent set of rules spanning wire format through application lifecycle.

## 7. ACKs must explicitly state what they confirm

ACKs are easily misunderstood in custom protocols. There are at least three confirmation levels:

1. **Packet/datagram received:** datagram reached the stack or receiving application.
2. **Message accepted:** application parsed and accepted the message.
3. **Operation committed:** business action completed and state was durably persisted.

These three levels are not equivalent. If the server sends an ACK upon receiving a datagram and crashes before saving data, the client may falsely believe the operation succeeded.

Example of a create-order command:

~~~text
Client                     Server
  |                          |
  | CREATE order_id=abc      |
  |------------------------->|
  |                          | receive datagram
  | ACK received             |
  |<-------------------------|
  |                          | DB write fails
  |                          |
~~~

The client received an ACK, yet the order was never created. When business confirmation is required, the server must return the outcome after committing or provide a status-lookup API.

Even after the server commits, if the ACK is lost, the client may retransmit the request. Thus non-idempotent commands need a request ID or idempotency key so the server recognizes retries and avoids executing the business action twice.

## 8. Retransmissions require deadlines, backoff, and bounds

If building retransmission yourself, never retry immediately or indefinitely. A basic strategy requires:

- Setting initial timeout from measured RTT or calibrated defaults.
- Applying backoff on consecutive missing ACKs, typically capped exponential backoff.
- Adding jitter so multiple clients do not synchronize retries.
- Capping attempt counts or total message lifetime.
- Dropping messages past their deadline when data is no longer useful.
- Using ACK/SACK or bitmaps to indicate received portions, avoiding redundant full resends.

Illustrative example:

~~~text
Send message 42
  |
  +-- wait 100 ms -> no ACK
  |
  +-- retransmit, wait 200 ms -> no ACK
  |
  +-- retransmit, wait 400 ms -> no ACK
  |
  +-- deadline expired -> mark failed, notify application
~~~

These figures merely illustrate backoff, not universal defaults. Real RTO needs RTT and RTT variance estimation; overly low static timeouts trigger spurious retransmissions on normal delays.

For real-time data, retransmitting a packet past its deadline wastes bandwidth and delays fresh data. Applications should classify which messages warrant repair and which should be dropped.

## 9. Flow control and congestion control cannot be skipped

Raw UDP has no receive window or congestion window like TCP. If an application builds reliability, it must enforce policies bounding queued data and sending rates.

**Flow control** protects the receiving peer: limit in-flight messages or bytes, advertise credits or windows, and apply backpressure when the peer falls behind.

**Congestion control** protects the network: back off when congestion appears, avoid uncontrolled bursts, share fairly with competing traffic, and never retransmit indefinitely during loss.

Minimum requirements:

- Cap in-flight bytes/packets.
- Bound send and receive queues.
- Pace transmissions or prevent large bursts.
- React explicitly to rising loss/ECN/RTT.
- Enforce retry budgets and backoff.
- Test with multiple concurrent clients.

Do not invent a custom congestion control algorithm in an ordinary project when TCP, QUIC, or proven protocol libraries can be used. High-rate UDP without proper congestion control can starve other flows on the same network path.

## 10. Security and interoperability are part of the protocol

A custom UDP protocol must address:

- **Authentication:** how to verify datagrams come from a legitimate peer?
- **Integrity:** how to detect tampered payloads?
- **Confidentiality:** does data require encryption?
- **Replay protection:** what happens if old packets are replayed?
- **Amplification:** can small requests cause the server to send large responses to spoofed source addresses?
- **Resource limits:** can an attacker create many session IDs, fragments, or incomplete requests to exhaust memory?
- **Key lifecycle:** how are keys established, rotated, and revoked?

UDP checksums only catch certain bit-transmission errors; they neither authenticate senders nor prevent spoofing. When datagram security is needed, evaluate DTLS or QUIC instead of rolling custom encryption and authentication.

Wire formats also need versions, lengths, message types, field bounds, and rules for skipping unknown extensions. Without versioning, a client update can send messages that older servers misparse.

## 11. Decision example: sensor telemetry

A system ingests temperature readings from thousands of sensors every second. Each sample includes sensor ID, sequence number, timestamp, and measurement value. Newer samples supersede older ones; data delayed more than 2 seconds is no longer useful.

A simple UDP design can make sense if:

- Dropping occasional samples causes no severe impact.
- Each datagram is self-describing with sequence number/timestamp.
- The server discards duplicates and stale samples.
- Sending rate and queues are bounded.
- Loss statistics and threshold alerts are monitored.

Retransmitting every lost sample is unnecessary because newer readings supersede older ones. However, sensor configuration messages or control commands may require separate reliability and business confirmation.

Such a system can use two channels: UDP for periodic samples, and an established reliable protocol for configuration and commands. Not every data type needs to be forced into one uniform semantics.

## 12. Decision example: transferring a configuration file

A device receives a 2 MB configuration file and must apply it only once received completely, in exact order, and integrity-checked.

Building reliability over UDP would require:

- Chunking the file and numbering byte offsets.
- ACKs or bitmaps confirming received chunks.
- Retransmitting missing chunks.
- Bounding in-flight chunks and sending rate.
- Verifying a full-file hash.
- Handling resume, timeouts, versioning, and authentication.
- Preventing duplicate writes or applying stale versions.

TCP or QUIC streams already provide reliable ordered delivery, eliminating much of the custom protocol burden. The application still handles framing, hash verification, file authentication, atomic commit, and mid-transfer disconnects.

Absent special requirements giving UDP a decisive edge, TCP or QUIC is usually simpler and easier to operate.

## 13. Practical decision workflow

Use this checklist before approving a new transport protocol:

1. **Catalog message types:** separate real-time data, droppable data, business commands, and bulk storage transfers.
2. **State exact semantics:** specify requirements for loss, order, duplicates, deadlines, and business confirmation.
3. **Evaluate existing protocols:** test TCP, QUIC stream/datagram, RTP, DTLS, or domain-standard protocols.
4. **Benchmark in representative environments:** measure RTT, loss, throughput, tail latency, CPU, memory, and network transitions.
5. **Document exact gaps:** record specific requirements existing protocols fail to meet.
6. **Estimate custom costs:** budget implementation, testing, security, compatibility, docs, and long-term operations.
7. **Define failure behavior:** specify timeouts, retry budgets, queue limits, backpressure, and peer-restart behavior.
8. **Run adverse tests:** inject loss, duplication, reordering, delay, bursts, low MTU, and peer crashes.
9. **Set stop criteria:** if the custom protocol misses latency, loss, or operational targets, revert to an existing option.

A sound decision accounts for both benefits and newly assumed obligations. “UDP is faster” is not evidence; compare the full system including handshakes, retries, ACKs, congestion control, encryption, and error handling.

## 14. Quick selection matrix

| Primary requirement | Evaluate first | Reason |
|---|---|---|
| Every byte must arrive in order | TCP | Built-in reliability and ordering |
| Multiple independent reliable streams | QUIC streams | Reduces HOL blocking across streams |
| Real-time media where old packets expire | RTP/UDP or existing media stack | Timestamps, sequences, and deadline handling |
| Secured datagrams without TCP-style reliability | DTLS/UDP or QUIC DATAGRAM | Security while keeping datagram semantics |
| Latest state matters more than older state | UDP with sequence/timestamp or suitable protocol | Drop stale data instead of retransmitting |
| Multicast to many receivers | UDP/multicast with suitable control protocol | Avoids per-receiver ACK implosion |
| Specialized device protocol with custom semantics | Evaluate existing first; custom only if needed | May require custom wire format or partial reliability |

This matrix is a starting point, not a substitute for measuring and checking security, deployment, network compatibility, and operational needs.

## 15. Common misconceptions

- **UDP lacks built-in reliability, yet applications do not always need to build reliability.** Loss can be tolerated or an existing protocol chosen.
- **TCP is reliable at the byte layer, not as confirmation of business commit.** Applications still need explicit responses and idempotency.
- **QUIC is not raw UDP.** QUIC adds streams, reliability, congestion control, and security atop UDP.
- **DTLS provides datagram security, not TCP-style ordering and retransmission.**
- **ACK does not equal processed.** Define whether ACKs confirm receipt, acceptance, or commit.
- **Retransmission is not always beneficial.** Expired data should often be dropped.
- **Custom reliability must still include congestion control.** Never retransmit blindly during network congestion.
- **UDP checksums are not authentication.** They do not stop source spoofing or replay.
- **Custom protocols carry long-term operational costs.** They require versioning, logging, metrics, compatibility, and adverse-network testing.

## Self-check

1. An application sends telemetry samples every 100 ms; newer samples supersede older ones and samples older than 1 second lose value. Must every lost datagram be retransmitted? Why or why not?
2. A configuration file must be received completely and in order. Why are TCP or QUIC streams usually the first options to evaluate?
3. A server sends an ACK immediately upon receiving an order-creation datagram, before committing to the database. What does that ACK prove and what does it not prove?
4. Why is adding ACKs and retransmissions over UDP without congestion control dangerous?
5. What does DTLS solve, and what does it leave unsolved?
6. Name at least three reasons that could justify a custom reliability protocol over UDP.

**Suggested answers:** (1) No; stale samples expire and are superseded by newer samples, so retransmitting adds load without adding value. (2) TCP and QUIC streams already provide reliable ordered delivery, reducing custom protocol code; the application still needs authentication, framing, and integrity checks. (3) The ACK only proves receipt up to the protocol's defined confirmation level; it does not prove the business transaction committed. (4) Retransmissions inject more traffic when the network may already be congested, worsening packet loss and harming other flows. (5) DTLS secures datagrams; it does not turn UDP into a reliable, ordered byte stream. (6) Examples: deadline-based partial reliability, latest-value semantics, selective repair/FEC, specialized multicast, or integrating with hardware requiring a custom wire protocol.
