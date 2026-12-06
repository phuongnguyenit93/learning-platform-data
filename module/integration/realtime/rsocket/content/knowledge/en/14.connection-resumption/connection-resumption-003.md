# Resumption: resume token and state retained on both sides

A realtime connection can be interrupted when a mobile network roams, Wi-Fi flickers, a proxy closes a socket, or a process restarts. In conventional communication, the client opens a new connection and then calls APIs again or re-subscribes to streams. This creates a new session; active streams, demand, and frames not yet exchanged may be lost.

RSocket provides a **session resumption** mechanism so both sides can try continuing an established session after a transport interruption. When resumption is enabled and the required state is still retained on both the client and the server, a new transport connection can be used to restore the old session and retransmit missing frames. The `resume token` helps both sides identify the resumable session; the replay buffer and frame positions determine which data needs to be retransmitted.

Resumption is neither a simple reconnect nor a durable message-storage mechanism. It relies on both sides retaining the proper session state for a period of time, keeping enough frames to replay, and being able to verify the session requesting continuation. This lesson explains the token, the state required on each side, the `RESUME`/`RESUME_OK` sequence, recovery limits, and how to design Java/Spring Boot applications around that mechanism.

## 1. How do reconnect and resumption differ?

**Reconnect** re-establishes the transport after the old connection is lost. When reconnecting in the conventional way, the client creates a new RSocket session via `SETUP`; the application usually has to re-subscribe to streams, load a fresh snapshot, or restore business state.

**Resumption** continues the old RSocket session over a new transport. Both endpoints use session identification information and exchanged frame positions to restore protocol state, then replay missing data. If resumption succeeds, streams that existed before the disconnection can continue without the application reopening each stream from scratch.

| Aspect | Conventional reconnect | RSocket session resumption |
|---|---|---|
| Transport | Creates a new connection | Creates a new connection |
| RSocket session | Creates a new session via `SETUP` | Continues the old session if state remains |
| Active streams | Usually must be reopened at the application layer | Can continue according to retained stream state |
| Pending frames | Application decides whether to resend | Protocol can replay missing frames from buffer |
| Demand and stream lifecycle | Application usually re-initializes | Protocol state is restored within implementation retention |
| Success conditions | Server accepts the new session | Valid token, session unexpired, and both sides hold enough state/frames |

Resumption can only work if both client and server support it, are configured for it, and maintain compatible state. Enabling reconnect or TCP keepalive does not automatically enable RSocket resumption.

## 2. What is a resume token?

A `resume token` is an opaque value used to identify a resumable RSocket session. Opaque means the recipient treats the token as an identifier without relying on its internal structure or interpreting any business meaning from it.

When initializing a resumption-enabled session, the token is exchanged during session setup. When the transport drops and the client opens a new transport, the client sends a resume request along with the old session's token. The server looks up the corresponding resumption state and decides whether the session can continue.

The token needs the following properties:

- **Unique within the required scope:** prevent two different sessions from accidentally sharing a token.
- **Unpredictable:** if a third party can guess or steal the token, they could attempt to hijack the client's session.
- **Time-bounded:** the token is valid only within the configured resumption window.
- **Session-bound:** the token must point to the exact state, frame positions, and policies of that session.
- **Protected:** do not write the token into public logs, URLs, metric labels, or error messages.

A resume token is not an OAuth access token, an API key, or standalone proof for granting business permissions. It identifies protocol session state. The server still needs to authenticate the new connection's identity and verify access permissions according to the system's security policy. If an implementation treats the token like a bearer secret, protect it as a credential capable of enabling session takeover.

## 3. Session setup and continuation sequence

In the initial session, the client sends `SETUP` with RSocket setup details. If resumption is enabled, the setup includes the resume flag and token. Both sides create session state, then exchange frames and track received data positions.

When the transport is interrupted:

1. The client detects that the connection is no longer active via a transport error or keepalive timeout.
2. The client retains the token and session state within the resumption window.
3. The client opens a new transport to the peer and sends a `RESUME` frame with the token and exchanged position info.
4. The server locates the corresponding session, checks expiration, and verifies replay capability.
5. If continuation is possible, the server responds with `RESUME_OK` containing its last received position.
6. Both sides replay missing frames in protocol order; once replay catches up, streams continue exchanging new frames.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (resume enabled, token T)
    S-->>C: RSocket session established
    C->>S: PAYLOAD / REQUEST_N / stream frames
    S-->>C: PAYLOAD / stream frames
    Note over C,S: Transport interrupted; both sides keep state in resume window
    C->>S: Open new transport
    C->>S: RESUME (token T, frame positions)
    S-->>C: RESUME_OK (received position)
    Note over C,S: Replay missing frames in order
    C->>S: New frames after replay catches up
    S-->>C: New frames; old streams continue
```

If the server cannot find the token, the session has expired, or one side no longer holds enough frames for replay, the server may reject resumption. In that case, the client must transition to application-layer recovery: create a new session, load a snapshot, re-subscribe to streams, and reconcile data.

## 4. Two critical types of state: frame positions and replay buffer

Resumption requires both sides to know which frames the peer has received and which frames still need to be kept for possible retransmission. Therefore, each side tracks progress per direction and holds sent frames that cannot yet be safely discarded.

### 4.1. Sent and received frame positions

RSocket uses cumulative positions to represent frame progress on a connection. These positions allow a peer to determine what data has already been received and what data is missing when resuming. This is protocol-level information, not an application-assigned business sequence number.

Conceptually, each side needs to know:

- The last position it has sent.
- The last position it knows the peer has received.
- The last position it has received from the peer.
- The replay buffer boundary indicating from which position data is still retained.

These positions are updated during frame exchange and keepalive. Do not manually construct or modify these positions at the application layer; the RSocket runtime manages them.

### 4.2. Replay buffer

Each side must retain frames it has sent that the peer has not yet acknowledged receiving, so they can be replayed if the transport drops. When the peer reports having received up to a new position, frames older than that position can be released from the buffer according to protocol rules.

The replay buffer needs limits on:

- **Byte capacity:** total frame data retained.
- **Retention duration:** maximum time to keep the session and frames after transport loss.
- **Stream/connection count:** number of concurrent sessions requiring buffers.
- **Frame size:** payload limits so a single large frame does not consume the entire buffer.
- **Overflow behavior:** when space is insufficient to retain necessary frames, resumption may no longer be viable.

If one side no longer holds frames starting from the position the peer needs, the session cannot be replayed completely. Consequently, the resume window and the replay buffer must be designed together. A long session retention window paired with a tiny buffer can cause resumption to fail under high traffic.

## 5. State to retain on the client and server

Successful resumption requires both sides to retain corresponding state. The minimum state can be grouped as follows:

| State group | Client must retain | Server must retain |
|---|---|---|
| Session identity | Resume token, session identifier, and peer details | Lookup table from token to retained session |
| Protocol positions | Sent/received frame positions per direction | Sent/received frame positions per direction |
| Replay buffer | Frames sent by client not yet acknowledged by peer | Frames sent by server not yet acknowledged by peer |
| Stream registry | Stream IDs, interaction types, and lifecycle state | Stream IDs, corresponding handlers/sessions, and lifecycle state |
| Demand/flow control | Remaining response demand and client-side subscription state | Remaining request demand and server-side subscription state |
| Expiration | Disconnect start time, resume expiration | Session expiration time and cleanup policy |
| Security | Client identity, protected token, and connection info | Binding of token to session/principal, permissions, and auth policy |

This is a conceptual model. Actual state details are managed by the RSocket implementation; the application should not manually store individual frames or calculate stream IDs to replace the runtime.

### 5.1. Client side

The client must keep the active session's token, know whether the session is still within its resume window, and preserve the replay state managed by the RSocket runtime. If the client process exits completely and in-memory state is lost, keeping only the token in a file or database is usually not enough to resume: the replay buffer, frame positions, and stream state must also remain intact and compatible.

The client also needs to know how to handle running publishers/subscribers when the transport drops. Rather than creating new subscriptions immediately, the runtime can keep streams waiting for resumption. The application should distinguish `temporarily disconnected/resuming` from `session lost` so the UI does not blindly re-subscribe to the same streams.

### 5.2. Server side

The server must look up the resume token to find the old session and retain the outbound replay buffer, frame positions, stream registry, and session expiration. When the client resumes, the server must attach the new transport to the right old session, confirm positions, and continue replay.

In multi-instance systems, token lookup and state must align with where the new connection is routed. If the session resides in instance A's memory but the reconnect lands on instance B with no access to A's state, resume can fail. Sticky routing can direct the new connection to the right instance in some architectures; a shared session store or replication mechanism must be carefully evaluated against the implementation's capabilities. Never assume RSocket automatically synchronizes replay buffers across nodes.

### 5.3. Protocol state does not replace business state

The RSocket runtime keeps state to continue exchanging frames and streams. It does not persist database transactions, order status, Kafka offsets, batch processing progress, or external side effects.

If the server wrote to the database but the client did not receive the confirmation event before disconnecting, the application still needs event IDs, business sequences, idempotency keys, or status-query APIs to reconcile. Resumption restores the protocol communication channel; the application remains responsible for preserving business semantics.

## 6. How do resume token, replay buffer, and resumption window work together?

These three elements must all hold simultaneously:

1. **Valid token:** accurately identifies the old session on both sides.
2. **Live state:** the session and stream registry have not been evicted from memory or storage.
3. **Sufficient replay data:** frames not yet received by the peer remain in the buffer.

The resumption window is how long a session is retained after transport loss. If the client returns after this window, the server may have cleaned up the session and the token is no longer usable. The replay buffer capacity determines how much unacknowledged data can be kept during that window.

Estimating the required buffer capacity can start from:

\[
B \approx R \times T \times S
\]

Where:

- \(B\) is the estimated replay buffer byte capacity for one direction.
- \(R\) is the average frame rate (frames/second).
- \(T\) is the duration without acknowledgements / replay window to tolerate (seconds).
- \(S\) is the average frame size (bytes).

For example, if one side sends an average of 200 frames/second, with an average frame size of 1 KiB, and wants to buffer roughly 30 seconds of unacknowledged data, the raw estimate is:

\[
200 \times 30 \times 1\text{ KiB} = 6,000\text{ KiB} \approx 5.86\text{ MiB}
\]

This is only an initial estimate. You must account for overhead, bursts, both directions, concurrent session count, and actual implementation limits. With 1,000 sessions at this buffer level, total memory budgets could reach multiple GiB. Therefore, limits must be configured per session and server-wide.

## 7. What happens when resumption fails?

Not every connection failure can be resumed. Common cases:

| Cause | Why resumption cannot proceed | How the application recovers |
|---|---|---|
| Nonexistent or wrong token | Server cannot locate the corresponding session | Re-authenticate and create a new session |
| Session expired | State has been evicted from server/client | Open a new session, load a snapshot, and resubscribe |
| Replay buffer overflow | Needed frames were evicted or insufficient | Re-initialize streams and reconcile data |
| Server instance lost state | Reconnected to a node without the old session | Route to the right node if state remains; otherwise create a new session |
| Client process restarted | Runtime's local state may have been lost | Initialize a new session; recover business state from a separate store |
| Incompatible version/transport | Both sides cannot continue the same protocol state | Use a new connection and compatible version |
| Peer rejects resume due to security policy | Token/principal or session conditions are invalid | Re-authenticate; do not retry infinitely with the same token |

When resume fails, do not loop resume requests indefinitely. Use bounded retries with backoff; once it is determined that the session cannot continue, switch to a full reconnect and business synchronization flow.

## 8. Configuring resumption in Java and Spring

In `rsocket-java`, resumption is enabled in the `RSocketConnector`/transport configuration. Alongside resume, configure keepalive, session retention duration, and frame storage limits using the API of the library version in use. Method names and builder chaining can vary across `rsocket-java` versions, so check your actual dependency before copying configuration into an application.

A conceptual configuration needs these components:

```java
Duration keepAliveInterval = Duration.ofSeconds(20);
Duration keepAliveMaxLifetime = Duration.ofMinutes(2);
Duration resumeWindow = Duration.ofMinutes(3);

// Illustrates the parameters to configure in RSocketConnector:
// - enable resume support on both client and server
// - retain session state for resumeWindow
// - configure replay storage/limits for unacknowledged frames
// - configure keepaliveInterval and keepAliveMaxLifetime
// - provide a secure, session-scoped resume token
```

The snippet above represents configuration policy rather than a complete builder API. Use the exact resumption and replay store APIs of your project's `rsocket-java` version; do not invent a `resumeToken` inside a business payload and assume protocol resumption is enabled.

Example of a standard transport-level TCP connection:

```java
Mono<RSocket> connection = connector.connect(
    TcpClientTransport.create("rsocket.internal", 7000)
);
```

In this example, `connector` must be configured for resumption before calling `connect`. For RSocket over WebSocket, substitute the corresponding WebSocket transport; the principles of token, replay buffer, and session state remain the same. A successful WebSocket reconnect at the transport layer does not prove the RSocket session was resumed.

### 8.1. Server-side configuration

The server must accept setup requests with resumption enabled and be capable of retaining/looking up sessions by token. Beyond per-session limits, set a global cap on sessions awaiting resume to prevent clients from spawning numerous sessions and abandoning connections.

In multi-node deployments, choose a routing and state-storage strategy. If the implementation keeps state only in a single instance's memory, ensure reconnects reach that exact instance within the session window. If shared storage is needed, verify that the implementation supports that store type; you cannot simply put tokens into Redis and assume the replay buffer is replicated.

### 8.2. Token and session security

Tokens must be generated unpredictably, transmitted over a secure transport, and bound to the session/principal. When the client reconnects, the server must verify identity and permissions per system policy to prevent a leaked token from becoming an avenue for session hijacking. Do not log tokens into access logs or metrics. When a session expires or is revoked, delete the token mapping and corresponding state.

## 9. Resumption and keepalive

Keepalive and resumption work together, though they serve distinct roles:

- Keepalive detects when a peer or connection becomes unresponsive at the RSocket level.
- Resumption uses state and the replay buffer to continue the session over a new transport after the old connection drops.

When resumption is supported, received frame position information can be exchanged alongside keepalive frames so the peer knows what has been received and can evict it from the replay buffer. Keepalive does not replay frames itself; it assists in maintaining and tracking connection health and protocol progress.

If max lifetime is too short relative to network jitter, connections may be declared dead prematurely. If the resume window is too short, clients may fail to reconnect in time. If the window is too long, the server must hold more state and buffers longer. Choose values based on the network outage durations the product needs to tolerate, memory limits, and proxy/load-balancer timeouts.

## 10. Resumption does not guarantee business exactly-once

Resumption can replay frames unacknowledged by the peer at the protocol layer, but it should not be treated as an exactly-once guarantee for business side effects. For instance, the server receives a command, commits to the database successfully, and then the connection drops before the client receives the result event. The client might not know whether the operation finished.

To handle this safely:

1. Attach a stable `commandId` or idempotency key to the business payload.
2. Persist processing state and outcome by ID in the database.
3. When reconnect/resume fails, the client queries status before resending the command.
4. Consumers use unique constraints or idempotent operations to avoid applying side effects twice.
5. For event streams, use business sequence numbers/offsets to detect gaps and resynchronize.

Protocol positions and stream IDs exist to continue frame exchange. They do not replace domain-level order, transaction, event, or command IDs.

## 11. Observing sessions and controlling resources

Resumption improves outage tolerance at the cost of increased retained state. Monitor at least the following:

| Metric | Meaning |
|---|---|
| `rsocket_resume_attempt_total` | Total client resume attempts |
| `rsocket_resume_success_total` | Count of successful resumes |
| `rsocket_resume_rejected_total` | Count of resumes rejected by peer |
| `rsocket_resume_expired_total` | Count of sessions exceeding the resume window |
| `rsocket_resume_buffer_bytes` | Replay buffer bytes currently in use |
| `rsocket_resume_buffer_overflow_total` | Count of times the buffer exceeded limits |
| `rsocket_resumable_sessions` | Count of sessions currently retained for potential resume |
| `rsocket_replay_frames_total` | Count of replayed frames |
| `rsocket_resume_duration` | Time elapsed from disconnect until resume completes |

Structured logs should contain an obfuscated internal session ID, transport type, resume outcome, replayed byte/frame counts, and failure reason. Do not log resume tokens. Avoid using tokens or unique session IDs as metric labels due to high cardinality and potential exposure of sensitive data.

Set limits on:

- Maximum replay buffer size per session.
- Total replay buffer size across the server.
- Number of sessions awaiting resume.
- Retention duration after transport loss.
- Maximum payload/frame size.
- Resume retry count and backoff duration.

When limits are reached, the system must have well-defined behavior: reject new sessions, terminate old sessions, or force clients into a full reconnect. Do not allow resume-pending state to grow unbounded.

## 12. Testing resumption

An integration test should run a real RSocket client and server with resumption enabled on both sides and actively disrupt the transport. Scenarios to include:

1. **Normal resume:** open a stream, exchange frames, briefly sever the transport, and reconnect within the resume window; verify the session and streams continue.
2. **Unacknowledged frames:** generate bidirectional traffic, cut the connection while frames remain in the replay buffer; verify required frames are replayed in order.
3. **Invalid resume token:** send a mismatched token; verify the peer rejects it and does not attach to the wrong session.
4. **Expired session:** wait past the resume window and try resuming; verify fallback to a new session.
5. **Full replay buffer:** generate traffic exceeding capacity while disconnected; verify resume fails gracefully.
6. **Server restart:** restart the instance, wiping in-memory state; verify the system does not assume the old token alone suffices to recover.
7. **Multi-instance:** reconnect to a different node; verify sticky routing/shared state works properly or fallback is handled.
8. **Security:** tokens are not logged; revoked tokens or invalid principals cannot resume a session.
9. **Business idempotency:** disconnect around commit time; verify `commandId` prevents duplicate side effects.
10. **Resource cleanup:** after session expiration, verify replay buffers and stream registries are cleaned up promptly.

During testing, record business-layer sequence/command IDs alongside protocol-layer frame positions. This helps distinguish successful frame replay from correct business processing.

## 13. Resumption design workflow

Before enabling resumption in production, answer:

1. What is the maximum network outage duration across which the application wants to continue the same session?
2. How are tokens generated, exchanged, protected, revoked, and expired?
3. How do client and server bound the replay buffer by bytes, time, and session?
4. How are sent/received frame positions stored and updated by the runtime?
5. How are the stream registry and demand preserved during transport loss?
6. Does the server run multiple instances; how are reconnects routed to where the session is held?
7. What happens on wrong token, buffer overflow, or session expiration?
8. When resumption fails, how does the client load snapshots and resubscribe to streams?
9. Which commands/events require idempotency or business sequence numbers?
10. Which metrics alert on buffer growth, sessions waiting too long, or failed resumes?

Start with a short resume window and small buffer limits in a test environment, then increase load and outage durations in a controlled way. Measure resume success rate, replay data volume, memory per session, and latency impact before finalizing production settings.

## 14. Conclusion

RSocket resumption allows an old session to continue over a new transport if both sides still hold the required token, protocol state, frame positions, and replay buffer. The resume token identifies the session; frame positions determine received progress; the replay buffer holds unacknowledged frames; the resumption window defines how long a session is kept.

Both client and server must maintain corresponding state. The server must locate the right session by token and hold enough frames to replay; the client must keep local state to request resume and continue streams. If either side loses state, overflows its buffer, or expires the session, a full reconnect and application-layer resynchronization are required. Ultimately, resumption restores protocol communication, while transaction correctness, idempotency, and business data integrity must still be designed explicitly by the application.
