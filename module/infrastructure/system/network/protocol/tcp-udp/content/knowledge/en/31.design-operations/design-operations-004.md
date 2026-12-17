# Designing Heartbeats, Reconnects, and Session Recovery

A TCP connection can vanish without the application noticing immediately. A cable may be unplugged, Wi-Fi may roam between networks, a NAT or firewall may evict idle state, the peer process may hang, or a mobile device may go to sleep. On the application side, the socket can still remain open for some time even though the network path is no longer usable. With UDP, the transport has no concept of a connection or session state; the application must define how to verify that a peer is still alive and how to bind datagrams to a logical session.

Heartbeats detect an unresponsive peer according to a timing policy. Reconnect creates a new transport path once the old connection is no longer usable. Session recovery restores application context after the transport changes: identity, subscriptions, offsets, in-flight requests, and business state. These three mechanisms are related, yet none can substitute for another. A heartbeat does not guarantee requests were processed; reconnecting does not automatically restore a session; a session ID is not proof of authentication.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, chapter **Design and Operations**. It covers designing state machines, timers, retries, and session recovery for TCP/UDP services while avoiding reconnect storms, duplicate operations, and false positives when the network is merely slow temporarily.

## Objectives

After this lesson, you will be able to:

- Distinguish a TCP connection, a UDP endpoint, and an application session.
- Explain why a socket can remain open even after the peer is gone.
- Choose application-layer heartbeats instead of relying solely on TCP keepalive.
- Design timeouts, missed-heartbeat thresholds, and deadlines based on real latency.
- Use exponential backoff, jitter, and retry budgets for safe reconnects.
- Recover sessions using tokens, versions, offsets, and reconstructible state.
- Avoid processing a request twice when responses or ACKs are lost.
- Distinguish liveness, readiness, and business health.
- Test disconnects, network partitions, NAT expiry, server restarts, and reconnect storms.

## 1. Three Concepts to Keep Separate

### Transport Connection

A TCP connection is transport state between two endpoints, identified by the source/destination address and port tuple and TCP state. TCP provides an ordered byte stream, ACKs, retransmissions, flow control, and congestion control. Once a connection is closed or reset, that socket cannot resume as the old TCP connection.

UDP does not establish a transport connection via handshake. A UDP socket can bind to a local port and send/receive datagrams. Calling `connect()` on a UDP socket only sets a default peer and filters traffic per OS semantics; it does not create a TCP-like session.

### Application Session

An application session is logical context defined by the application. It can contain:

- Authenticated identity of a user, device, or service.
- Permissions and tenant.
- Active subscriptions or channels.
- Processed sequence number, offset, or cursor.
- In-flight requests and committed results.
- Negotiated protocol version and capabilities.
- State that must be restored after transport changes.

An application session can outlive a single TCP connection. After reconnecting, the client can re-authenticate and resume the logical session if the server still holds state or the client can reconstruct it.

### Heartbeat

A heartbeat is a periodic or on-demand message checking communication reachability between two peers at a specific layer.

A successful heartbeat confirms that the peer received and replied to the heartbeat message. It does not necessarily confirm that:

- All prior business requests were processed.
- Databases or downstream services are healthy.
- The connection has sufficient bandwidth for the workload.
- Every stream or channel is still functioning.
- The peer is capable of executing a specific operation.

Define explicitly what a heartbeat verifies. Heartbeats at the TCP layer, application layer, and business health checks have different scopes.

## 2. Why Are Heartbeats Needed?

TCP detects some path failures via retransmissions, timeouts, and resets. However, an idle connection may send no traffic for long periods. Without traffic, the application may not realize the peer has disappeared or an intermediate device has deleted its mapping.

Common scenarios:

- A laptop switches from Wi-Fi to cellular.
- A device sleeps and wakes up with a new IP address.
- A NAT expires an idle UDP or TCP mapping.
- A firewall closes an idle connection per policy.
- The server process hangs while the kernel keeps the socket alive.
- The peer powers off abruptly without sending FIN/RST.
- The network partitions: neither side can communicate while both processes keep running.
- UDP datagrams are dropped for a period of time.

Heartbeats help detect failures within a chosen time bound. Still, no timeout can infallibly distinguish a dead peer from a severely congested network. This is time-based failure detection, not absolute proof of process state.

### Liveness, Readiness, and Health

| Concept | Question | Example |
|---|---|---|
| Liveness | Is the process still minimally responsive? | Event loop still handles heartbeats |
| Readiness | Can the service accept new workload? | Required dependencies are ready |
| Health | Are business functions working properly? | Able to read/write required data |
| Session liveness | Can the peer/session still exchange messages? | Heartbeat with valid session ID is ACKed |

Do not use a single heartbeat to represent all types of health. If the heartbeat handler runs on a separate thread while business workers are deadlocked, heartbeats may keep succeeding even though the service is processing no real requests.

## 3. TCP Keepalive vs. Application Heartbeat

TCP has a transport-layer keepalive option. When enabled, the OS can send probes after an idle interval to check whether the peer or path still responds.

TCP keepalive is useful for detecting some half-open connections, but has limitations:

- Often disabled by default or configured with long default timers.
- Timers and probe counts depend on the OS.
- May not match the application's failure-detection deadline.
- Only checks the TCP peer/path at the transport level, without verifying business logic.
- A peer process may be hung while its kernel still ACKs TCP traffic.
- Keepalive does not automatically recover an application session.

An application heartbeat is a message defined by the application protocol. It can carry a session ID, nonce, sequence number, and processing status. The server can send the heartbeat response only after the event loop or a critical component has processed the message.

### When to Use Which?

| Mechanism | Suitable when | Limitations |
|---|---|---|
| TCP keepalive | Detecting some idle/half-open TCP connections | OS-controlled timers; does not check business logic |
| Application heartbeat over TCP | Protocol-defined deadlines and peer state are needed | Generates extra traffic and requires timer management |
| Heartbeat datagram over UDP | Tracking logical endpoint/session over datagrams | Datagrams can be lost, reordered, or spoofed |
| Load balancer health check | Checking whether a service can accept new traffic | May differ from the state of individual client sessions |

You can combine TCP keepalive with application heartbeats, but understand that the two timers are independent and avoid stacking overly aggressive probe layers.

## 4. Designing Heartbeat Messages

A heartbeat should be small, clearly structured, and cheap to process. Common fields:

- Protocol version.
- Message type: PING or PONG.
- Session ID or connection ID.
- Monotonically increasing sequence number.
- Nonce or challenge to match response to request.
- Sender-generated timestamp if measuring elapsed time.
- Minimal state such as last committed offset or capabilities.
- Authentication tag if the protocol requires anti-spoofing/tamper protection.

Illustrative example:

~~~text
PING {
  version: 1,
  session_id: "session-7f2a",
  sequence: 1042,
  nonce: "random-challenge"
}

PONG {
  version: 1,
  session_id: "session-7f2a",
  sequence: 1042,
  nonce: "random-challenge",
  server_state: "ready"
}
~~~

Do not treat a predictable session ID as authentication proof. If heartbeats can arrive over untrusted networks, authenticate messages using TLS, DTLS, QUIC, or an appropriate standard mechanism. A UDP source IP/port does not prove peer identity.

### Matching Responses to Pending Heartbeats

The client should record the sequence or nonce of the pending heartbeat. Only a matching response updates the corresponding heartbeat state.

When receiving a stale or duplicate PONG:

- Do not count it as the response for a newer heartbeat.
- Do not extend the session indefinitely from replayed packets.
- Record duplicates/reordering if useful for operations.
- Verify authentication and replay windows when the protocol requires anti-spoofing.

Over a TCP stream, message framing must be explicit because TCP does not preserve send boundaries. Over UDP, each datagram is one message, yet length, version, and authentication must still be validated.

## 5. Choosing Intervals and Timeouts

The heartbeat interval is the time between sending probes. The timeout is how long to wait for a response. The miss threshold is the number of consecutive timeouts before transitioning the peer to suspected or disconnected.

Illustrative configuration:

- Heartbeat interval: 15 seconds.
- Response timeout: 5 seconds.
- Miss threshold: 3 misses.
- Reconnect backoff: start at 1 second, increase progressively with a cap.

These values are not universal defaults. Real-time interactive apps may need faster detection; mobile devices or satellite links may need longer intervals.

### Base Choices on Real Latency

Measure RTT under normal conditions and under high load. The timeout should exceed normal latency at a suitable percentile plus headroom for scheduling, jitter, and peer processing.

Never choose a timeout solely from average RTT. A system whose p99 RTT is much higher than p50 will suffer false positives if the timeout sits too close to the median.

### Miss Threshold and False Positives

A single missed heartbeat does not necessarily mean the peer is dead. A datagram might have been dropped, the response delayed, or the event loop busy.

Using multiple consecutive misses reduces false positives, at the cost of slower failure detection. Balance:

- Maximum acceptable detection time.
- Network packet loss and jitter rates.
- Heartbeat overhead.
- Consequence of mistakenly dropping a live session.
- Cost of reconnecting and restoring state.

### Jittered Timers

If thousands of clients send heartbeats every 15 seconds in lockstep, they can synchronize and create bursts. Add random jitter to the interval to spread load.

For example, with a nominal 15-second interval, pick a small variation around that value per policy. Do not let jitter push past the maximum session deadline.

## 6. State Machine for Heartbeats and Connections

Do not drive reconnects with a simple boolean like `connected=true/false`. Using an explicit state machine prevents races between timeouts, responses, closes, and reconnects.

Suggested states:

| State | Meaning | Primary action |
|---|---|---|
| CONNECTING | Establishing transport | Wait for connect/handshake deadline |
| AUTHENTICATING | Authenticating peer | Wait for authentication result |
| ACTIVE | Transport and session active | Process requests, send heartbeats |
| SUSPECT | Heartbeat overdue, not yet declared lost | Throttle workload or probe again |
| DISCONNECTED | Transport no longer usable | Stop sending on old socket |
| RECONNECTING | Attempting new connection | Backoff, jitter, retry budget |
| RECOVERING | New transport ready, restoring session | Authenticate, resume, reconcile |
| CLOSED | Session intentionally terminated | Do not auto-reconnect |

~~~text
CONNECTING
    |
    v
AUTHENTICATING
    |
    v
ACTIVE <----------------------+
    |                         |
    | heartbeat timeout       | valid PONG / traffic
    v                         |
SUSPECT ----------------------+
    |
    | threshold exceeded / transport error
    v
DISCONNECTED
    |
    v
RECONNECTING
    |
    | connect + authenticate
    v
RECOVERING
    |
    | session resume succeeds
    v
ACTIVE

CLOSED: intentional close, do not auto-reconnect
~~~

### State Transition Rules

- Only one connection lifecycle manager may trigger reconnects.
- Each connection carries a generation/epoch to ignore stale callbacks.
- Once the old socket is closed, all writes on that socket must stop.
- A late PONG from an old connection must not revive an old session.
- Each reconnect attempt must have its own deadline.
- Failed session resume must have a fallback: create a new session, require re-login, or surface a clear error.
- Intentional close must be distinguished from network failure to prevent unwanted reconnects.

## 7. Detecting Half-Open Connections and Network Partitions

A half-open connection occurs when one side still believes a connection exists while the other side or path is no longer active. For example, the server loses power without sending FIN/RST; the client retains the socket until traffic or a timer detects the failure.

A network partition occurs when two network regions cannot communicate even though processes on both sides keep running. A timeout cannot tell for certain whether the peer crashed or is merely partitioned.

### Policy While the Peer Is in SUSPECT

Depending on the application, you can:

- Pause sending non-idempotent requests.
- Continue receiving data that arrives.
- Hold new requests in a bounded short-lived queue.
- Refrain from confirming completion of uncommitted operations.
- Send an extra probe if the deadline allows.
- Display a degraded status to the user.

Never maintain an unbounded queue while disconnected. Bound message count, bytes, and wait duration; once exceeded, reject, drop per policy, or persist to a durable queue.

### Avoiding False Failures

If a service slows down due to CPU overload, heartbeats can also be delayed. Reconnecting all clients while a server is overloaded makes the situation worse.

The heartbeat handler should reflect the component the application intends to check. If the main event loop stalls, the heartbeat should be able to detect that; if probes run independently, clearly document that they only check basic process/transport reachability.

## 8. Reconnecting with Exponential Backoff and Jitter

Reconnecting immediately in a tight loop can generate thousands of connection attempts per second. When a server restarts, all clients reconnecting at once can trigger a reconnect storm, keeping the server overloaded.

Exponential backoff increases the delay after each failure. Jitter adds randomness so clients do not synchronize.

An illustrative policy:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Then apply jitter:

\[
wait_n \sim U(\alpha d_n,\ d_n)
\]

Where `d0` is the initial wait, `dmax` is the cap, `n` is the consecutive failure count, and `alpha` is a lower-bound factor chosen per policy.

Example:

| Attempt | Backoff before jitter |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | Max 30 seconds |

Values are illustrative only. Select `d0`, `dmax`, and jitter based on SLA, server capacity, and client type.

### Retry Budget

Set a limit on attempts or total reconnect time. When the budget is exhausted:

- Transition to a state requiring intervention or a longer retry cadence.
- Report the error to the caller.
- Stop aggressive indefinite retries.
- Preserve session state safely if possible.
- Allow the user or a supervisor to re-trigger per policy.

If a service has multiple retry layers (client, SDK, proxy, service mesh), total attempts can multiply. Agree on one retry owner and budget across the entire request path.

### When to Reset Backoff?

Do not reset backoff merely because TCP connect succeeds. If the server accepts the connection while authentication or session resume keeps failing, the client can still generate heavy load.

Reset backoff only after the session reaches a stable ACTIVE state or per an explicit policy. You can require a minimum stable duration before resetting.

## 9. TCP Reconnect: New Transport, Old State Does Not Return Automatically

When a TCP connection is lost, the client must open a new socket and perform a new handshake. Sequence numbers, congestion state, and socket buffers from the old connection do not carry over to the new connection.

Typical flow:

1. Detect the old connection is no longer usable.
2. Stop writing and cancel timers/callbacks bound to the old generation.
3. Create a new socket.
4. Connect to an appropriate endpoint.
5. Perform TLS handshake if using TLS.
6. Re-authenticate identity or refresh credentials per policy.
7. Send a session resume request.
8. Server verifies session, permissions, and resume position.
9. Both sides reconcile pending requests and committed state.
10. Transition to ACTIVE only once recovery conditions are met.

### TCP Keepalive Is Not Reconnect

Keepalive only helps detect certain unresponsive peers or paths. The application must still close the old connection, open a new socket, and recover the application session.

### DNS and Endpoint Changes

After a reconnect, DNS may resolve to a different address or the service may route to another node. Session state must be accessible from the new node or routed to the right owner. Never assume reconnects always land on the same IP.

## 10. UDP Reconnect: Sessions Are Application Logic

UDP has no TCP connection to reconnect. Applications typically need to:

- Continue sending datagrams to a known or updated endpoint.
- Re-authenticate the peer when required.
- Issue or refresh a session token.
- Identify which datagrams belong to an older session.
- Detect duplicates, reordering, and replays.
- Restore subscriptions or logical state.

If a client changes IP/port due to roaming or NAT rebinding, the server sees a new endpoint. Never automatically trust the new endpoint just because it sends the same session ID. Require proof of session ownership via an authenticated token or challenge.

### UDP Session Timeout

Servers typically enforce an idle timeout on sessions. The timeout must account for heartbeat interval, jitter, packet loss, and NAT behavior. Too short a timeout drops valid mobile sessions; too long holds state for vanished clients.

Use an explicit session lease or expiry with authenticated refreshes. Cap session count and memory to prevent state exhaustion.

## 11. Designing Session Recovery

Reconnecting only creates a new transport. Recovery must determine where the client can resume and what data needs to be resent.

### Session Token

A resume token should:

- Have sufficient entropy or be protected using standard cryptography.
- Be bound to a specific identity and permissions.
- Have an expiry and support revocation/rotation.
- Avoid containing plaintext secrets where avoidable.
- Be transmitted only over an authenticated/secured channel.
- Never allow privilege escalation or cross-tenant access.

Tokens are credentials. Do not log tokens or place them in public URLs; protect client-side storage.

### Session ID and Epoch

The Session ID identifies the logical session; the epoch/generation distinguishes connection or recovery instances.

Example:

~~~text
session_id = S-83F1
epoch = 12
connection_id = C-901
last_committed_sequence = 450
~~~

On reconnect, the server can issue a new epoch. Messages arriving from an old epoch must be rejected or handled by explicit rules so two connections cannot control one session concurrently.

### Resume Request

A resume request can include:

- Session ID.
- Resume token.
- Client protocol version.
- Current epoch/generation.
- Last committed sequence or offset.
- Capabilities to restore.
- Nonce for replay protection.

The server validates the token, permissions, expiry, session state, and resumability, then returns resume accepted or requires a full resynchronization.

### Resume Response

The response can specify:

- New epoch.
- Server committed offset.
- Which sequence the client should resend from.
- Restored subscriptions.
- Requests in an unknown state.
- Whether a fresh snapshot is required.

Do not return a bare success flag if the two sides have not agreed on data position.

## 12. Exactly-Once Does Not Come Free from Reconnect

Suppose a client sends a money transfer or order creation command. The server executes the operation, but the response is lost before reaching the client. The client reconnects and resends. If the server does not detect duplicates, the operation may execute twice.

TCP guarantees byte order within a single connection, not that a business operation runs once across multiple connections. UDP provides even fewer guarantees.

### Use Request IDs and Idempotency Keys

Every side-effecting operation should carry a unique ID or idempotency key:

~~~text
REQUEST {
  session_id: "S-83F1",
  request_id: "R-10028",
  operation: "create-order",
  payload: ...
}
~~~

The server stores results keyed by identity and request ID. Upon receiving the same ID again:

- If committed, return the stored result.
- If in progress, return an in-progress status or synchronize with the worker.
- If unseen, execute inside an appropriate transaction.
- If the same ID arrives with a different payload, reject as a conflict.

Storing the idempotency record and applying the business effect must be coordinated transactionally or via an equivalent durable mechanism. If recording and side effects are separated, a crash in between can still cause duplicates or lost outcomes.

### Delivery Semantics Levels

| Semantics | Meaning |
|---|---|
| At-most-once | Never processes twice, but operations can be lost |
| At-least-once | Retries until acknowledged, duplicates possible |
| Effectively-once | Combines retries with deduplication/idempotency so business effects occur once within the design boundary |
| Exactly-once | Very strong requirement needing explicit scope and transactions; never inferred from TCP/UDP |

In distributed systems, define exactly-once at a specific business boundary and prove it via transactions, deduplication, and recovery logic. Never claim it merely because the transport has ACKs.

## 13. Recovering Subscriptions, Streams, and Offsets

For streaming or telemetry apps, a session may track a processed cursor/offset. After reconnect, the client needs to know where to resume.

Common workflow:

1. Client durably persists `last_committed_offset`.
2. On reconnect, client sends the offset with the resume token.
3. Server checks whether the offset still lies within the retention window.
4. If valid, server streams from the next offset onward.
5. Client deduplicates any messages possibly received before disconnect.
6. Client commits the offset after durable processing.
7. If the offset is too old, server requests a snapshot/resync.

Do not advance the offset merely upon receiving bytes or datagrams. Update it at the milestone where the application has processed and stored state per workload semantics.

### Snapshots and Deltas

If session state is small, the full state can be sent on resume. If state is large, use snapshots and deltas:

- Snapshot defines state at version N.
- Deltas carry changes after N.
- Client applies deltas in order and verifies versions.
- If deltas are missing or versions mismatch, fetch a fresh snapshot.

Use versioning to detect state divergence rather than relying only on connection timestamps.

## 14. Heartbeats and Reconnects over UDP

UDP datagrams can be lost or delayed. A heartbeat request without a response can be caused by:

- Request lost in transit.
- Response lost.
- Server overloaded.
- NAT mapping expired.
- Client endpoint changed.
- Server no longer holds the session.
- Firewall blocking inbound or outbound traffic.

### Challenge-Response

For UDP over untrusted networks, the server can use a small challenge to verify the endpoint can receive replies. Still, a challenge does not replace authentication. Session resume requires an authenticated token or proof.

### Anti-Replay and Endpoint Spoofing Protection

- Use nonces or sequence numbers protected by MAC/AEAD.
- Maintain a replay window and expiry.
- Never trust a bare session ID.
- Do not allocate large state before verification.
- Bound response size before verification to limit amplification.
- Bind sessions to identity, not just IP/port.

### NAT Keepalive

Some applications send periodic datagrams to keep NAT mappings alive. Choose the interval based on real NAT environments and network policies. Sending too frequently drains battery/bandwidth; sending too rarely lets mappings expire.

NAT keepalive only attempts to keep a mapping open. It does not prove the peer is processing requests or that the session remains valid.

## 15. Avoiding Reconnect Storms and Thundering Herds

After a server restart or network outage, many clients may reconnect simultaneously. If all use the same fixed backoff, the server gets hit by a fresh burst right after startup.

Mitigations:

- Exponential backoff with jitter.
- Per-client and system-wide retry budgets.
- Cap concurrent handshakes and session recoveries.
- Admission control and load shedding.
- Shard/tenant-based reconnect staggering.
- Controlled caching or optimization of authentication steps.
- Health/readiness gates before clients send heavy workloads.
- Server returns `retry-after` or overload signals when supported by the protocol.
- Avoid resetting backoff too early.

If the server just booted while its database is not ready yet, readiness must reflect that. Accepting TCP connections does not mean the application is ready to recover sessions.

## 16. Managing Queues While Disconnected

When a peer is offline, an application may queue requests awaiting reconnect. Queues must bound:

- Message count.
- Total bytes.
- Maximum message age.
- Number of side-effecting operations.
- Business deadlines.
- Retry counts.
- Priority and drop policies.

Not all data should be queued. Newer telemetry can supersede older samples; control commands can expire; financial transactions require a dedicated durable workflow.

### Message Classification

| Data type | Behavior during disconnect |
|---|---|
| Presence/heartbeat | Discard older messages, keep only latest state |
| Telemetry snapshots | Coalesce or drop old samples per policy |
| Auditable events | Durable queue with sequence/offset |
| Side-effecting commands | Request ID, expiry, idempotency, and outcome state |
| Ephemeral UI updates | Resync from fresh snapshot |
| Subscription state | Recover by version or re-subscribe |

Upon reconnect, do not flush the entire queue unboundedly. Apply rate limits and prioritize by deadline.

## 17. Security of Heartbeats and Session Recovery

Heartbeat and resume endpoints can be abused to exhaust CPU/memory or hijack sessions.

Required controls:

- Authenticate messages and session tokens.
- Authorize every action after reconnect.
- Enforce token expiry, rotation, and revocation.
- Anti-replay nonces/sequences.
- Rate-limit heartbeats and resume requests.
- Cap sessions per identity and concurrent recoveries.
- Keep pre-authentication responses small.
- Log correlation IDs without logging tokens.
- Prevent old epochs from controlling new sessions.
- TLS for TCP; DTLS or QUIC where appropriate for UDP-based transports.

Do not treat source IP as identity. Mobile or NATed clients can legitimately change endpoints; conversely, a familiar source IP does not prove a client is authorized to resume a session.

## 18. Design Example: TCP Client Reconnect

An API client keeps a long-lived TCP connection. The server may restart while the client is idle.

Flow:

1. Client sends an application heartbeat at the configured interval.
2. Client records send timestamp, sequence, and nonce.
3. If PONG does not arrive before timeout, transition ACTIVE to SUSPECT.
4. After the miss threshold or socket error, transition to DISCONNECTED.
5. Stop writes on the old socket and increment connection generation.
6. Wait backoff with jitter.
7. Open a new TCP socket and perform TLS/authentication.
8. Send resume request with session token, epoch, and last committed request ID.
9. Server validates session and returns committed state.
10. Client reconciles unknown requests using idempotency keys.
11. Transition to ACTIVE only once session recovery completes.
12. Reset backoff after stable operation per policy.

~~~text
Client                         Server
  |                               |
  |---- TCP + TLS connect ------->|
  |---- authenticate ------------>|
  |<--- session established ------|
  |                               |
  |---- PING seq=10 ------------->|
  |<--- PONG seq=10 ---------------|
  |                               |
  |       network interruption   |
  |                               |
  |---- PING seq=11 ----X         |
  |       timeout                 |
  |       SUSPECT                 |
  |       DISCONNECTED            |
  |       backoff + jitter        |
  |                               |
  |---- new TCP + TLS ----------->|
  |---- RESUME token, offset ---->|
  |<--- RESUME accepted, epoch ---|
  |---- reconcile pending IDs --->|
  |<--- results ------------------|
  |       ACTIVE                  |
~~~

Heartbeats only detect unresponsiveness; the resume protocol is what restores logical state.

## 19. Design Example: Roaming UDP Device

A device sends UDP telemetry over Wi-Fi. When switching access points, source IP/port may change and the old NAT mapping stops working.

Possible design:

1. Every datagram carries a device identity reference, session ID, sequence, and authentication tag.
2. Server tracks last-seen time and session lease.
3. Client sends heartbeats with nonces at a jittered interval.
4. If no ACK arrives within the threshold, client transitions to SUSPECT.
5. Client sends a resume challenge from the new endpoint.
6. Server verifies token and challenge, checking expiry and replay.
7. Server updates the endpoint only after authentication succeeds.
8. Server returns last accepted sequence or requests a snapshot.
9. Client resumes from the agreed sequence/offset.
10. Duplicate datagrams are deduplicated; stale data is dropped per policy.

Never update the endpoint solely from a datagram carrying a session ID. An attacker could try to hijack the session or trick the server into sending responses to a victim.

## 20. Observability and Operations

Track these metrics:

| Metric | Meaning |
|---|---|
| `heartbeat_sent_total` | Heartbeats sent |
| `heartbeat_timeout_total` | Timed-out heartbeats |
| `heartbeat_rtt` | RTT of heartbeat responses |
| `peer_suspect_sessions` | Sessions currently in SUSPECT state |
| `reconnect_attempts_total` | Total reconnect attempts |
| `reconnect_success_total` | Successful reconnects |
| `reconnect_duration` | Time from disconnect to ACTIVE |
| `resume_success/failure` | Session recovery outcomes |
| `duplicate_request_total` | Deduplicated requests |
| `session_expired_total` | Expired sessions |
| `recovery_queue_depth` | Pending request count/bytes |
| `recovery_overload_total` | Recoveries rejected due to overload |

Use histograms for RTT and reconnect duration; analyze p50/p95/p99. Avoid metric labels with arbitrary session IDs or IPs because cardinality can grow without bound. Use structured logs with correlation IDs and appropriate sampling.

### What Logs Should Include

- Masked or hashed session ID per policy.
- Connection generation/epoch.
- State transitions and reasons.
- Heartbeat sequence and elapsed time.
- Reconnect attempt and backoff.
- Resume offset/version.
- Counts of pending/committed/unknown requests.
- Authentication/authorization results.
- Error codes and transport endpoints as needed.

Never log resume tokens, secrets, or sensitive payloads.

## 21. Testing Failure Modes

Design controlled tests to verify the state machine:

1. Graceful TCP close via FIN.
2. TCP reset via RST.
3. Temporary packet drops.
4. One-way and two-way network partitions.
5. Hanging server process while kernel remains alive.
6. Server restart while client is idle.
7. Expiring NAT mappings or firewall idle state.
8. Changing client IP/port.
9. Dropping PONG while letting PING pass.
10. Dropping ACK after server commits a request.
11. Sending a delayed PONG from an old connection generation.
12. Simulating many clients reconnecting simultaneously.
13. Leaving the database unready after the listener opens.
14. Expiring or revoking a resume token.
15. Sending duplicate/reordered UDP heartbeats and requests.

Measure detection time, reconnect time, false-positive rate, duplicate operations, queue growth, and server load. Every test must have a stop condition and load cap.

## 22. Common Misconceptions

- **"TCP connection ESTABLISHED means the peer process is healthy."** False. The kernel can hold state even if the peer process is hung or the path is partitioned.
- **"TCP keepalive replaces application heartbeats."** False. Keepalive does not check business logic and timers can be far too long.
- **"Heartbeat PONG means all requests committed."** False. PONG only confirms the heartbeat under its defined semantics.
- **"Reconnect resumes the old socket."** False. TCP reconnect creates a new connection with fresh transport state.
- **"UDP `connect()` is a handshake."** False. It sets a default peer without creating a connection handshake.
- **"If a client changes IP, trust the old session ID."** False. Resume and endpoint migration must be authenticated.
- **"Infinite retries guarantee eventual success."** False. They can trigger reconnect storms and sustained overload.
- **"Fixed backoff is enough."** False. Clients can synchronize retries; jitter is required.
- **"Reset backoff right after TCP connect."** Can be wrong. Authentication or recovery can still fail and generate load.
- **"One timeout proves the peer is dead."** False. The peer may be slow or the network partitioned.
- **"Resending requests after reconnect is always safe."** False. The server may have committed before the response was lost; idempotency/deduplication is required.
- **"Keep all requests in memory while offline."** False. Unbounded queues cause OOM and process expired data.
- **"Session ID is a credential."** False. Sessions require authenticated tokens/proofs and proper authorization.
- **"The shorter the heartbeat interval, the better."** False. It increases traffic, battery drain, CPU, and false-positive risk.

## 23. Self-Check

**Question 1:** How do TCP keepalive and application heartbeats differ?

**Answer:** TCP keepalive is a transport-layer probe detecting certain unresponsive peers/paths; application heartbeats are protocol messages that can check session or application health. Neither automatically confirms that all business operations committed.

**Question 2:** Why does a heartbeat timeout not prove a peer is dead?

**Answer:** Packets or responses may be lost/delayed, event loops may suffer scheduling delays, or the network may partition. A timeout is a policy- and time-based decision, not absolute proof.

**Question 3:** Why does a TCP reconnect require separate session recovery?

**Answer:** A new TCP connection has fresh sequence/transport state. Subscriptions, identity, committed requests, and offsets are application state and must be verified and restored via a dedicated protocol.

**Question 4:** Why does exponential backoff need jitter?

**Answer:** Jitter spreads out retry timing across many clients so they do not synchronize and trigger a reconnect storm after an outage or server restart.

**Question 5:** How do you avoid processing a request twice after reconnecting?

**Answer:** Use request IDs/idempotency keys, persist outcomes durably, and deduplicate retries. Clients must distinguish unsent, in-flight, committed-with-lost-response, and unknown-outcome requests.

**Question 6:** With UDP, can you update a session endpoint based solely on a new source IP/port?

**Answer:** No. IP/port can change due to NAT or roaming and can also be spoofed. Require an authenticated challenge or proof bound to the session identity, with expiry and replay protection.

## Key Takeaways

Heartbeats detect peer unresponsiveness according to a timeout policy; reconnects establish a new transport; session recovery restores application context. TCP keepalive does not replace application heartbeats, and UDP has no transport connection to reconnect in the TCP sense. Use an explicit state machine, timers grounded in real latency, missed-heartbeat thresholds, exponential backoff with jitter, and retry budgets. During recovery, re-authenticate identity/tokens, use epochs and offsets, reconcile pending requests, deduplicate with idempotency keys, and bound queues. Never treat a timeout as proof of peer death, PONG as business confirmation, or reconnect as an exactly-once guarantee. Measure liveness, recovery duration, false positives, and reconnect load in controlled failure tests.
