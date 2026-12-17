# Translating Business Requirements into Transport Criteria

Choosing TCP or UDP should start from what the application must guarantee for users and the system, and only then translate into measurable technical criteria. A requirement such as "fast response", "no data loss", or "support many devices" is not enough to choose a transport. You need to clarify deadlines, acceptable data loss, message ordering, size, send rate, behavior during network interruptions, security, and operations.

TCP provides a connection-oriented byte stream, retransmits lost data, and delivers bytes in order. UDP sends independent datagrams and does not automatically guarantee delivery, ordering, or duplicate suppression. QUIC runs over UDP while providing reliable streams, encryption, and transport control mechanisms; therefore, you should not equate "runs over UDP" with "the application must build everything itself."

This lesson presents a process for turning business goals into measurable criteria, building a traffic profile, choosing a transport, defining application-layer mechanisms, and testing with realistic scenarios. The outcome should be a reasoned decision with clear boundaries and verifiable acceptance criteria.

## 1. Start from Business Behavior

A product team often describes requirements in user-facing language:

- "Control commands must arrive immediately."
- "Transactions must not be lost."
- "Video must be smooth."
- "Devices send status continuously."
- "The system must keep working when the network is unstable."
- "It must handle sending millions of messages per minute."

These statements mix several different properties. "Arrive immediately" may refer to latency, or it may refer to server processing time. "Transactions must not be lost" is a requirement about business outcome, not merely TCP retransmission. "Smooth video" involves bitrate, jitter, frame deadlines, and the ability to drop stale frames.

Before choosing a transport, ask:

1. What data does the message carry, and who needs to receive it?
2. Does the receiver need the latest data or every message?
3. Is out-of-order message delivery acceptable?
4. Does receiving a duplicate message cause side effects?
5. After how long does the data become useless?
6. When connectivity drops, should the application wait, retry, buffer, or discard data?
7. What are the normal load, peak load, and largest burst?
8. Is the data sensitive, or does the sender identity need authentication?

A sound decision records the answers clearly along with who is responsible for confirming them.

## 2. Distinguish Business Requirements from Transport Properties

| Business requirement | Technical properties to define | Example measurable criteria |
|---|---|---|
| Users see fast results | End-to-end latency, connect time, server processing time | p95 completes under 300 ms |
| Transactions are not executed twice | Idempotency, deduplication, durable state | Same operation ID produces only one outcome |
| Event data is not dropped | Delivery guarantee, retry, persistence | Every acknowledged event is durably stored |
| Device state must be fresh | Freshness, age of information | Displayed update is no older than 2 seconds |
| Video does not stutter | Jitter, packet loss, playout deadline | Jitter buffer keeps delay below the agreed threshold |
| Support many devices | Concurrent connections, packet rate, fan-in | 50,000 active devices concurrently |
| Works across corporate networks | NAT/firewall traversal, port reachability | Connections succeed through supported proxies/firewalls |
| Data must remain private | Encryption, peer authentication, key lifecycle | TLS/DTLS/QUIC per security policy |

The numbers in the example column only illustrate how to write acceptance criteria. Actual values must be validated against users, product requirements, infrastructure, and operational cost.

## 3. Turn Vague Words into Quantitative Thresholds

### "Fast"

Latency should be measured by percentiles, not just averages:

- p50: typical experience.
- p95: the vast majority of slower requests must still stay within this bound.
- p99: tail latency, important for systems with high request volume or fan-out.
- Maximum/timeout: the deadline after which the result is no longer useful.

Example criterion: "At 2,000 requests/second and a 1 KB payload, p95 from client send to receiving the response does not exceed 250 ms, and p99 does not exceed 700 ms."

State clearly whether latency is one-way or round-trip. A TCP handshake typically requires one RTT before normal application data is sent; TLS may add handshake steps. Reusing persistent connections can avoid setup overhead per request. Do not lump DNS, connect, TLS, and server processing times into a single number if you need to diagnose them separately.

### "Reliable"

Ask precisely what must not be lost:

- A packet?
- A datagram?
- A business message?
- An event already acknowledged by the server?
- A transaction already committed to the database?

TCP retransmission protects byte delivery over a single connection. It does not guarantee that the server has committed the business operation, nor does it let the client know the outcome if the connection breaks after the server finishes processing but before the response reaches the client.

A business criterion could be: "Every command carrying an operation ID acknowledged by the server must have a durable outcome; retrying the same operation ID must not create additional side effects."

### "In Order"

Define the scope of ordering:

- Within a single connection?
- Across multiple connections?
- Per device?
- Per account or partition?
- By emission time or by processing order?

TCP preserves byte order within a single connection. It does not automatically order messages across multiple connections or multiple clients. UDP provides no ordering; the application needs sequence numbers, timestamps, or a reorder buffer if business requirements demand it.

### "Tolerant of Packet Loss"

Packet loss rate is not the same as message loss rate. A UDP datagram can be lost entirely; a lost TCP segment can be retransmitted and not appear as missing bytes to the application, yet it increases latency and can reduce throughput.

Set criteria for the end-user experience: dropped message rate, retry count, deadline misses, data staleness, or the rate of transactions with an indeterminate outcome.

## 4. Build a Traffic Profile

Before selecting a transport, describe the traffic using a consistent set of fields:

| Field | Questions |
|---|---|
| Direction | Client-server, server-client, peer-to-peer, or fan-out? |
| Message size | What are the average, p95, and maximum sizes? |
| Message rate | Messages/second per sender and system-wide? |
| Burst | Are there sudden spikes; how long do they last? |
| Payload rate | Total bytes/second in each direction? |
| Packet rate | Packets/second, especially for small messages? |
| Concurrency | How many sockets/connections are active simultaneously? |
| Lifetime | Do connections live for seconds, minutes, or days? |
| Fan-out | Is a message sent to one, a group, or millions of receivers? |
| Freshness | After how long does old data lose value? |
| Ordering | Is ordering required, and what is the ordering scope? |
| Reliability | Does it require retries, business ACK, persistence, or can it be dropped? |

Example: 10,000 devices each sending one 200-byte datagram per second generate roughly 2 MB of payload/second before overhead, yet already generate 10,000 messages/second. For small messages, packet rate and socket processing cost can matter more than total bandwidth.

You must distinguish average load from peak load. A system averaging 5,000 messages/second with a 1-second burst of 100,000 messages requires different queues, rate controls, and buffers than a steady 5,000 messages/second load.

## 5. Classify Data by Value and Deadline

A helpful approach is grouping messages by the consequences of arriving late or being lost:

| Data type | If lost | If late | If out of order |
|---|---|---|---|
| Payment / safety control commands | Usually unacceptable | May be dangerous or useless | May alter the outcome |
| Audit events | Unacceptable | Acceptable with bounded delay | Needs ordering per aggregate or partition |
| Periodic status telemetry | Can drop a sample | Old samples quickly lose value | Usually pick the latest sample |
| Real-time audio/video | Can be partially concealed | Past-deadline packets are usually dropped | Short reorder buffer may be needed |
| Game state position | Can drop some updates | Old updates are usually useless | Use sequence/timestamp to pick the latest state |
| Files / configuration | Unacceptable | Can wait | Needs exact bytes in order |

Not every message in an application must use the same transport or policy. The control plane, bulk transfers, and real-time updates may need separate transport paths or logical channels.

## 6. What Does TCP Provide and What Does It Not Provide?

TCP is a connection-oriented transport that provides a reliable, ordered byte stream within a connection:

- Handshake establishes connection state and synchronizes sequence numbers.
- ACK confirms received bytes according to TCP mechanics.
- Retransmission recovers lost segments.
- Receive window supports flow control so the sender does not overwhelm the peer's receive capacity.
- Congestion control adjusts the sending rate based on network conditions.
- Bytes are delivered to the application in order.

TCP does not preserve message boundaries. If the application calls `send()` twice, the receiver may read the data in one or more `recv()` calls. The application must implement framing such as length-prefixing, delimiters, or fixed-size formats.

TCP also does not guarantee:

- Exactly-once execution of a business operation.
- A fixed completion time when the network fails.
- Ordering across different connections.
- That data is committed to a database just because the client wrote it to a socket.
- That the peer is a trusted identity without authentication such as TLS/mTLS or an application-layer mechanism.

When a segment is lost, subsequent bytes may have to wait because TCP must deliver the stream in order. This is head-of-line blocking within a single TCP stream.

## 7. What Does UDP Provide and What Does It Not Provide?

UDP is a connectionless transport at the transport layer. Each send creates a separate datagram, preserving message boundaries:

- No TCP three-way handshake is needed.
- No built-in transport retransmission or ACK.
- No ordering guarantee.
- No guarantee against duplicate datagrams.
- No general-purpose flow control or congestion control provided by UDP for the application.
- Can send one datagram to multiple receivers via appropriate network mechanisms, though multicast/broadcast depends on infrastructure and policy.

UDP can be a good fit when the application prioritizes latency, messages are independent, stale data loses value quickly, or the application already has its own reliability mechanisms. If the application needs ACKs, retries, sequencing, congestion control, authentication, or reassembly, those mechanisms must be designed and tested at the application layer or provided via a standardized protocol.

UDP does not mean packets always arrive faster than TCP. Packet loss, queueing, Wi-Fi contention, congestion, NAT timeouts, and application processing can still cause high latency or data loss.

## 8. QUIC as an Additional Option

QUIC runs over UDP while providing high-level transport capabilities:

- Integrated TLS 1.3 to protect the connection.
- Reliable, ordered streams within each individual stream.
- Multiple streams over a single connection.
- Congestion control and loss recovery.
- Connection migration under supported conditions.
- Can use QUIC DATAGRAM for data that does not require per-stream reliability, if the implementation and peer support the corresponding extension.

QUIC can reduce inter-stream head-of-line blocking compared to multiplexing multiple messages on a single TCP stream, though each stream still maintains its own ordering. Packet loss still affects data requiring retransmission and can slow streams depending on congestion and packet scheduling conditions.

QUIC is not "unreliable UDP." It is a transport protocol running over UDP with its own state, security, and recovery mechanisms. Choosing QUIC requires evaluating library support, client/server deployment readiness, observability, firewall/NAT behavior, and network policies.

## 9. Initial Transport Selection Matrix

| Need | Commonly suitable option | Rationale and items to verify |
|---|---|---|
| Standard API request/response | TCP + TLS or HTTP/3 over QUIC | Needs reliability, framing, and authentication; measure connection reuse and tail latency |
| File transfer, backup, database stream | TCP + TLS or TCP-based protocol | Needs exact bytes, ordering, and application-layer retries |
| Periodic telemetry, stale samples droppable | UDP with an explicit application protocol | Independent messages, freshness prioritized; needs sequencing, authentication, and rate control if needed |
| Real-time audio/video | RTP/UDP with appropriate mechanisms, WebRTC, or standard solutions | Deadlines/jitter matter; use concealment, jitter buffer, congestion control |
| Continuously updated game state | UDP or QUIC DATAGRAM depending on architecture | Old updates droppable; needs sequencing, snapshot/resync, and anti-spoofing |
| Business commands needing durable results | TCP/TLS, QUIC stream, or reliable messaging protocol | Needs business ACK, idempotency, persistence, and audit |
| Multiple traffic types with different requirements | Multiple channels/streams or transports | Separate control, bulk, and real-time; measure total operational cost |

This is a starting point, not a rigid rule. A well-designed application protocol over UDP can be reliable for a given workload; a TCP application can still suffer business-logic errors if retries are unsafe.

## 10. Turn Reliability into a Delivery Contract

Do not write "use TCP so data is not lost" and stop there. Define the lifecycle states of a message:

1. Sender creates the message.
2. Message is placed into a socket or local queue.
3. Peer transport receives the bytes/datagram.
4. Peer application parses and authenticates the message.
5. Business operation is accepted.
6. Side effect is durably committed.
7. Sender receives the business acknowledgement.

Each step has a distinct meaning. A successful `send()` usually only means the data was accepted into the local send buffer, not that the peer received or processed it. A TCP ACK confirms bytes at the transport layer, not a committed transaction.

A delivery contract must specify:

- When the sender is allowed to treat a message as accepted.
- Whether ACK means transport receipt, application receipt, or durable commit.
- How long to wait without an ACK before retrying.
- Whether retries reuse the same message ID or use a new ID.
- How long the receiver deduplicates messages.
- When the outcome is indeterminate, how the client queries the status.
- Whether expired messages are discarded or routed to a dead-letter queue.

## 11. Exactly-Once and Idempotency

Transport does not automatically provide exactly-once business execution. For example:

1. Client sends a charge 100 command.
2. Server processes and commits the transaction.
3. The response is lost on the return path.
4. Client times out and resends the command.

If the server does not recognize this as the same operation, the transaction may be executed twice even though TCP delivered bytes reliably within each connection.

A common solution is an idempotency key or operation ID:

~~~text
operation_id = "order-842-charge-attempt-1"

handle(request):
    if operation_id already has a result:
        return the stored result
    else:
        execute side effect
        store result bound to operation_id
        return result
~~~

Recording the operation ID and executing the side effect must be protected by a transaction or an appropriate atomic mechanism. If deduplication state lives only in RAM, a server restart can wipe that state and allow duplicate execution.

With UDP, retries and duplicates require even closer attention because the transport does not suppress duplicate datagrams. Use sequence/message IDs, replay windows, or idempotency keys aligned with business semantics.

## 12. Turn Ordering into an Explicit Scope

The requirement "messages must be in order" must state the order of what:

- Byte order within a single TCP stream.
- Message order for a single device.
- Event order for a single account/order.
- Global order across all senders.

Global ordering typically incurs high synchronization cost and limits scalability. If ordering is only needed per entity, a partition key or per-entity sequence number is usually a better fit.

With UDP, the receiver can:

- Accept out-of-order messages and process them independently.
- Discard messages with a sequence lower than the latest state.
- Maintain a short-lived reorder buffer.
- Request retransmission for a missing range.
- Request a fresh snapshot if the gap is too large.

Choose the policy based on the value of the data. For game positions, dropping old updates may be better than waiting for full ordering. For ledger events, dropping events or reordering them may be unacceptable.

## 13. Deadlines, Timeouts, and Retry Budgets

Each operation should have an overall deadline with a budget allocated across steps:

~~~text
Total deadline: 2,000 ms
  DNS:              200 ms
  TCP connect:      400 ms
  TLS handshake:    400 ms
  Request/response: 800 ms
  Reserve:          200 ms
~~~

These numbers are only examples. In a real system, timeouts must be grounded in the latency distribution, user network conditions, retry policy, and product goals.

Principles:

- Do not let each layer retry independently without a shared budget; nested retries can multiply load.
- Retry only when the error is likely transient and the operation is safe to re-run.
- Use exponential backoff with jitter to prevent many clients from retrying simultaneously.
- Bound both the retry count and total retry duration.
- Cancel work once the deadline expires; stop generating load for a request that no longer has value.
- Distinguish connect timeout, TLS timeout, request timeout, and business processing timeout.

For real-time UDP, retransmissions may arrive too late. If a message has passed its deadline, dropping it is usually better than resending it. For critical commands, retries must be paired with message IDs, deduplication, and business acknowledgements.

## 14. Flow Control, Congestion Control, and Backpressure

TCP has flow control via the receive window and congestion control to pace the sender according to receiver capacity and network conditions. UDP has no equivalent automatic general-purpose mechanisms for applications.

If a UDP application sends faster than the receiver can process:

- The socket receive queue grows.
- The kernel may drop datagrams when the buffer fills.
- CPU and memory pressure increase.
- Loss can spike in bursts.

High-load UDP applications need an appropriate rate control/congestion control mechanism, or should adopt a standardized protocol such as QUIC or an appropriate RTP profile. Do not keep ramping up send rates simply because the sender is not receiving ACKs.

At the application layer, backpressure can be expressed through:

- Queue depth and high-water marks.
- Limiting the number of pending messages.
- Limiting in-flight bytes.
- Receiver-granted credits/windows.
- Pausing the producer or reducing the sampling rate.
- Dropping stale data according to an agreed policy.

With TCP, flow control does not replace business-level backpressure. The server can still accept bytes into the kernel while downstream application worker queues or databases become overloaded.

## 15. Message Size and MTU

If a UDP datagram exceeds the Path MTU, IP may fragment it or packets may be dropped depending on policy and IP version. Losing a single fragment prevents the entire datagram from being reassembled. With IPv6, routers do not fragment forwarded packets; they send ICMPv6 Packet Too Big so the sender can adjust.

Therefore, UDP design criteria should specify:

- Maximum datagram size.
- Expected PMTU and tunnel/VPN overhead.
- How ICMP Fragmentation Needed / Packet Too Big is handled.
- Whether fragmentation is permitted, and why.
- How large payloads are chunked at the application layer.
- Memory, chunk count, and timeout limits for reassembly.

With an IP MTU of 1500 and standard headers, the maximum unfragmented UDP payload is approximately 1472 bytes for IPv4 and 1452 bytes for IPv6. These are examples only; actual PMTU and additional headers can make the limit lower.

TCP automatically segments the byte stream to match MSS/PMTU via transport mechanisms, yet the application still must frame messages and enforce deadlines. TCP does not turn a large request into an atomic application-layer message.

## 16. Security as a Transport Selection Criterion

Do not use an IP address or source port as a sole identity. NAT, proxies, and spoofing can change or forge the tuple.

Common options:

- TCP: TLS for encryption, integrity protection, and peer authentication; mTLS when client certificate authentication is required.
- UDP: DTLS for datagram security, or a standard protocol such as QUIC.
- Application messages: HMAC/digital signatures/AEAD when independent message authenticity is required across multiple hops or long-term storage; must include key management and replay protection.

If building a custom protocol over UDP, decide how to prevent spoofing, replay, amplification, key rotation issues, and implement rate limiting. Do not invent cryptographic primitives. A datagram with a valid HMAC can still be replayed; you need a nonce, sequence number, or freshness mechanism.

Authorization remains an application-layer decision. An authenticated TLS peer is not automatically authorized to perform every action on every resource.

## 17. Traversing NAT, Firewalls, and Enterprise Networks

A transport may be technically suitable yet fail to work in the user's environment:

- Some firewalls only allow TCP to specific ports.
- UDP may be restricted, rate-limited, or have its NAT mappings time out faster.
- NAT may evict a UDP mapping after an idle period with no traffic.
- Load balancers may support TCP but not yet support UDP or QUIC.
- HTTP proxies may only support specific versions or protocols.
- Cellular and Wi-Fi networks may change addresses or paths when devices roam.

Deployment requirements must specify ports, protocols, NAT behavior, keepalives, fallbacks, and how unsupported paths are detected. QUIC may require falling back to TCP/TLS in environments that block UDP, depending on the product.

Do not send keepalives excessively without reason. Keepalives consume battery, bandwidth, and NAT state resources. Choose the interval based on real NAT timeouts, disconnect-detection requirements, and device cost.

## 18. Sample Transport Profiles for Workloads

### Order Management API

| Property | Requirement |
|---|---|
| Semantics | Request/response; business outcome must be deterministic |
| Reliability | No loss of acknowledged requests; safe retries via idempotency key |
| Ordering | Per order ID if there is a sequence of updates |
| Latency | p95/p99 defined around checkout experience |
| Message size | Small to medium JSON; request body limit enforced |
| Security | TLS, token/certificate, per-tenant authorization |
| Candidate | TCP + TLS or QUIC stream |

### Periodic Temperature Telemetry

| Property | Requirement |
|---|---|
| Semantics | Each sample includes device ID, sequence, and timestamp |
| Reliability | Some sample loss acceptable; latest sample is what matters |
| Ordering | No need to preserve every sample in order; detect stale/duplicate |
| Latency | Fresh samples should arrive within a few seconds |
| Message size | Small datagram, safely below PMTU |
| Security | Device authentication, replay protection, per-device quota |
| Candidate | UDP with an application protocol; TCP may also fit if a steady stream is needed |

### Interactive Audio/Video

| Property | Requirement |
|---|---|
| Semantics | Media has a playout deadline; overly stale frames can be dropped |
| Reliability | Bounded loss acceptable; codec-level concealment/FEC/recovery |
| Ordering | Reorder within a jitter buffer window |
| Latency | One-way latency and jitter must stay within thresholds |
| Message size | Packetized media sized to MTU |
| Security | DTLS-SRTP/QUIC or the standard profile of the solution |
| Candidate | RTP/UDP, WebRTC, or a standard real-time solution |

### Configuration File Download

| Property | Requirement |
|---|---|
| Semantics | Content must be exact and complete |
| Reliability | Missing bytes unacceptable; support resume/checksum |
| Ordering | Byte stream or offset-based chunks |
| Latency | Throughput matters more than per-chunk latency |
| Message size | Large, transferred as a stream |
| Security | TLS, authentication, and read/write permissions |
| Candidate | TCP + TLS or QUIC stream |

## 19. Example: Turning a Requirement into Acceptance Criteria

Initial requirement: "Devices send alerts quickly, and the server must never drop an alert."

Analysis:

1. Are alerts different from periodic telemetry? Yes: an alert is an actionable event.
2. How late before it loses value? For example, 5 seconds.
3. Are duplicates allowed? Transport may retry; business logic must deduplicate.
4. When does the server acknowledge? After durably writing to the event store.
5. What does the device do when connectivity drops? Store in a bounded local queue and retry after reconnecting.
6. What ordering is needed? Per-device sequence; global ordering is not required.

The criteria can be written as:

- Each alert carries `event_id`, `device_id`, `sequence`, and `created_at`.
- The server returns an application ACK only after the event is durably stored.
- Resending the same `event_id` does not create another event.
- The device stores unacknowledged alerts in a bounded durable queue.
- Alerts have a 5-second deadline; overdue events are marked stale per policy.
- p95 from server packet receipt to event store write is below the agreed threshold.
- The system tracks queue depth, retry count, duplicate count, stale count, and delivery latency.

With this contract, TCP/TLS is the simpler choice if devices maintain connections and the network permits it. UDP should only be chosen if specific datagram/latency characteristics are required and the team is prepared to implement business ACKs, retries, deduplication, security, and congestion handling. Choosing the transport is one part of the design; durable storage semantics are what actually fulfill "never drop an alert."

## 20. Example: Position Updates in a Game

The requirement "every position must reach the server" can produce poor outcomes if TCP is applied mechanically. An older position update is usually useless once a newer update has been generated.

A better-suited profile:

- Each update carries player ID, sequence number, and timestamp.
- Receiver retains the latest state per player.
- Updates with a sequence lower than the current state are discarded.
- Some packet loss is tolerated; periodic snapshots resynchronize state.
- Critical commands such as item purchases use a reliable channel and idempotency keys.
- UDP traffic must have congestion control/rate limits, authentication, and replay protection.

Within the same game, state updates and purchase transactions can have different semantics. You do not need to force them into a single transport policy.

## 21. Writing Acceptance Criteria and SLOs

Good transport criteria can be tested automatically or measured in staging/production. They should include:

- Workload: message types, payload sizes, packet/message rates, and concurrency.
- Network profile: RTT, jitter, loss, MTU, bandwidth, and NAT/firewall conditions.
- Metric: latency percentiles, delivery rate, stale rate, duplicate rate, throughput, and resource usage.
- Threshold: clear pass/fail bounds.
- Observation point: measured at the sender, receiver, proxy, or business commit point.
- Time window: test run duration and aggregation window.
- Failure behavior: expected outcome during network loss, timeouts, retries, or server restarts.

Example:

~~~text
Workload:
  20,000 devices
  1 telemetry message/device/second
  payload p95 = 180 bytes

Network:
  RTT p95 = 120 ms
  random loss test = 1%
  device reconnect burst = 2,000 devices/minute

Acceptance:
  p95 ingestion latency < 500 ms
  latest-state age p95 < 2 seconds
  duplicate update does not regress device sequence
  server CPU < agreed capacity threshold
  receive queue drops = 0 at target load
~~~

Example figures must be replaced with real requirements. Document whether the test used TCP, UDP, or QUIC, along with library versions, kernel, cipher suites, and socket configuration so results are reproducible.

## 22. Measure at the Right Layer

To avoid confusing transport with business logic, measure multiple milestones:

~~~text
Client create
    |
    v
Socket send
    |
    v
Peer transport receive
    |
    v
Application parse/authenticate
    |
    v
Business accepted
    |
    v
Durable commit
    |
    v
Application ACK
    |
    v
Client observes result
~~~

A TCP ACK sits near the transport receive stage, not at durable commit. A UDP datagram appearing in a packet capture likewise does not prove the application read it. An HTTP 200 may only mean the request was received or processed per the API contract; define this clearly.

Propagate a correlation ID or operation ID across all steps. With proxies, log separate connection IDs for the client-facing leg and upstream leg to pinpoint where timeouts occur.

## 23. Testing Before Locking In a Transport

A minimum test plan should cover:

1. Baseline on a healthy network.
2. Elevated RTT and jitter.
3. Random packet loss and burst loss.
4. Reordering and duplicate datagrams.
5. Low bandwidth and congestion.
6. Low MTU/PMTU and ICMP Packet Too Big filtered in the lab.
7. Thundering-herd client reconnects after an outage.
8. Server restart while messages are in flight.
9. Proxy/NAT idle timeouts and asymmetric paths.
10. Retries after the server commits while the response is lost.
11. Large payloads, small socket buffers, and queue overflows.
12. Verification of authentication, authorization, replay protection, and rate limits.

Compare TCP, UDP, or QUIC under the exact same workload and network profile. Keep client count, payload, bitrate, concurrency, and measurement points identical. Measuring throughput only on a clean LAN may not reflect cellular or VPN behavior.

## 24. Transport Decision Template

Record the decision in a concise document:

~~~text
Use case:
Business outcome:
Message semantics:
  - loss tolerance:
  - ordering scope:
  - duplicate behavior:
  - freshness/deadline:
Traffic profile:
  - payload size p50/p95/max:
  - messages/sec average/peak:
  - concurrency:
  - direction/fan-out:
Network assumptions:
  - RTT/jitter/loss:
  - MTU/PMTU:
  - NAT/firewall/proxy:
Security:
Candidate transport:
Application mechanisms:
  - framing:
  - ACK/retry:
  - idempotency/dedup:
  - congestion/backpressure:
  - authentication:
Failure behavior:
Observability:
Acceptance criteria:
Rejected alternatives and reason:
~~~

If a field is unknown, mark it explicitly as an assumption and create a test or question to verify it. Do not turn unverified network assumptions into hard requirements without evidence.

## 25. Common Misconceptions

- **TCP guarantees exactly-once:** false. TCP delivers bytes reliably within a connection; the application still needs idempotency and business state tracking.
- **UDP is always faster than TCP:** false. Results depend on handshakes, RTT, congestion, packet loss, processing, and workload.
- **Using UDP means no reliability is needed:** false if the business requires guaranteed delivery; in that case, application-layer ACK/retry/persistence or a suitable protocol is required.
- **TCP preserves the order of all system messages:** false. It preserves byte order within each individual connection.
- **UDP is only for video/games:** false. UDP is also used for telemetry, discovery, DNS, and many other protocols; semantics determine the fit.
- **QUIC is just unencrypted UDP:** false. QUIC integrates TLS 1.3, streams, loss recovery, and congestion control.
- **TCP ACK means the server saved the data:** false. ACK confirms transport-level byte receipt, not business commit.
- **Increasing retries makes the system more reliable:** not always. Retries without budgets, backoff, and idempotency can cause overload or duplicate side effects.
- **One transport fits every message type in an application:** not necessarily. Control, bulk, and real-time traffic can have different requirements.
- **Average latency is enough to describe user experience:** false. p95/p99 and deadline misses usually matter much more to users.

## 26. Key Takeaways

- Start from business behavior and the consequences of lost, duplicate, late, or out-of-order messages.
- Translate words like "fast", "reliable", and "high scale" into latency percentiles, deadlines, delivery semantics, message rates, and concurrency.
- Build a traffic profile covering payload size, packet rate, bursts, fan-out, connection lifetime, and freshness.
- TCP provides a reliable, ordered byte stream within a connection; the application must frame messages.
- UDP preserves datagram boundaries but does not automatically guarantee delivery, ordering, duplicate suppression, flow control, or congestion control.
- QUIC runs over UDP while providing reliable streams, TLS 1.3, loss recovery, and congestion control.
- A TCP ACK is not an application ACK and does not prove a transaction was committed.
- Business-level exactly-once requires operation IDs/idempotency, deduplication, and durable state.
- Ordering needs an explicit scope; global ordering is typically far more expensive than per-entity/partition ordering.
- Deadlines, timeouts, retries, and backoff must share a common budget; discard expired data once it has no value.
- UDP requires rate/congestion control, authentication, replay protection, and appropriate PMTU sizing when the workload demands them.
- Verify NAT, firewall, proxy, IPv4/IPv6, and deployment feasibility before locking in a protocol.
- Measure at both the transport layer and business commit point; use identical workloads and network profiles when comparing options.
- Document assumptions, acceptance criteria, failure behavior, and why alternatives were rejected.

A transport decision is defensible when every choice maps to a measurable requirement: what data may be lost, what the deadline is, within what scope ordering is needed, whether retries are safe, what peak load looks like, and what the network environment supports. Use those criteria to choose TCP, UDP, or QUIC, then test both normal and failure cases before putting the design into operation.
