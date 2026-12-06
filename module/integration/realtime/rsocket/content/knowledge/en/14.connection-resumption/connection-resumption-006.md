# Conditions for successful resume and REJECTED_RESUME scenarios

RSocket can maintain a logical session when a network connection is temporarily interrupted. Once the transport is re-established, the requester can ask to continue the previous session using the **connection resumption** mechanism. If both sides still retain the proper session state and data needed for retransmission, active interactions can continue without re-initializing the entire RSocket session.

Resume is not as simple as opening a new TCP connection and resending requests. Both sides must identify the exact session, reconcile received data positions, and still hold enough frames for replay. If the token is invalid, the session has been evicted, or the replay buffer no longer contains the necessary data, the responder can return **REJECTED_RESUME**. At that point, the client must switch to a new session and handle operations with uncertain outcomes according to business policy.

This lesson focuses on the conditions for successful resume, the role of tokens and positions, the replay buffer lifecycle, causes of `REJECTED_RESUME`, and how to design safe fallback in Java/Spring RSocket.

## Learning objectives

After this lesson, you will be able to:

- Distinguish transport reconnect from resuming an RSocket session.
- Explain the roles of the resume token, position, and replay buffer.
- Describe the `RESUME` and `RESUME_OK` handshake across both data directions.
- Identify the conditions required for the server to accept resume.
- Recognize the causes leading to `REJECTED_RESUME`.
- Design session retention duration, replay buffer capacity, and reconnect routing.
- Handle fallback to a new session without assuming business requests executed exactly once.

## 1. Reconnect and resume are two different things

When TCP or WebSocket drops, the old transport connection is no longer usable. The application can open a new transport connection, but that alone does not mean the old RSocket session has been restored.

There are two paths:

| Path | What happens? | Old interaction state |
|---|---|---|
| Conventional reconnect | Establishes a new RSocket session via `SETUP` | Old session and old streams are not automatically restored |
| Resume | Establishes a new transport then asks the peer to continue the retained session | Can continue interactions and replay missing frames if state still exists |

Resume is useful for long-lived realtime connections such as dashboards, telemetry, notifications, or bidirectional channels. It reduces the need to re-initialize sessions after a brief network outage. However, resume succeeds only when protocol and state conditions on both sides are still met.

### 1.1. Resume must be enabled from the initial session

Both requester and responder must support the resumption extension. During initial `SETUP`, the requester advertises resume capability and supplies a resume token. The peer retains the necessary state to validate this session if the transport drops.

If the initial session was not established in resume mode, a conventional reconnect cannot turn it into a resumable session. To have resume, this capability must be configured and negotiated from the start.

### 1.2. Resume preserves the protocol session, not everything in the application

Resume restores RSocket protocol state and continues exchanging missing frames. It does not automatically restore:

- Database transactions that rolled back or committed.
- State held in another service's memory that is not managed per session.
- Background jobs killed when a process terminated.
- Data expired in a cache or message broker.
- Idempotency rules for business commands.

The application remains responsible for business lifecycle management, data durability, and idempotency of operations with side effects.

## 2. Components required for resume

A resumable session must retain several kinds of state:

| Component | Role |
|---|---|
| Resume token | Identifies the session to continue |
| Resume position | Defines the boundary of received data in each direction |
| Replay buffer | Stores sent frames that the peer may not have received yet |
| Receive position | Tracks data received from the peer |
| Session state | Holds active interactions and protocol state |
| Retention policy | Governs how long the session and replay data are kept |

Resume can succeed only if the peer locates the matching session and holds enough data to resynchronize both directions.

### 2.1. Resume token

The resume token is the session identifier. On reconnect, the requester sends the token back so the peer can locate the stored session.

Tokens must be generated and managed by the implementation's resumption mechanism. Never manually use a user ID, a predictable connection ID, or a static string as a resume token. A token does not replace authentication credentials; the server must still enforce appropriate security and authorization on the new connection.

Tokens should be treated as sensitive data:

- Do not log the raw token.
- Do not transmit the token over unprotected channels.
- Do not reuse tokens across unrelated sessions.
- Delete state and tokens when sessions expire or close per policy.

### 2.2. Position and replay buffer

The resume protocol tracks data position in the frame stream of each transmission direction. Position represents a cumulative byte offset of frame data in the session—not a request count or payload count.

For instance, suppose a peer has emitted frames totaling 4,000 bytes. The peer still retains a replay buffer starting from position 2,500. If the other side has acknowledged receiving up to position 3,000, the peer can replay data after the received position because the buffer still covers the missing range.

The replay buffer must hold sent frames not yet acknowledged by the peer. When the peer receives the resume position, the implementation determines which frames need replay and which have already been received. Acknowledged data can be evicted from the buffer according to the implementation's policy.

Crucially, the resume position is not a business event sequence number. It is a position in the RSocket session's frame stream. If the application needs to detect missing or duplicate business records, it should still have a domain-level event ID or sequence number.

## 3. The RESUME and RESUME_OK handshake

When a new transport opens, the requester sends a `RESUME` frame instead of starting a new session with a normal `SETUP`. This frame carries version info, the resume token, and data positions to synchronize.

Conceptually, `RESUME` carries:

- Protocol version.
- Resume token to identify the session.
- Last received server position: the last position the requester received from the server.
- First available client position: the earliest client-side data position still available for replay to the server.

If the responder verifies the session and sufficient data remains, it returns `RESUME_OK` with the last position received from the client. Both sides then replay missing frames and resume exchanging frames over the new transport.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    Note over C,S: Old transport interrupted, session state still retained
    C->>S: Open new transport
    C->>S: RESUME (token, last server position, first client position)
    S->>S: Locate session and check replay range
    S-->>C: RESUME_OK (last received client position)
    S-->>C: Replay missing server frames
    C->>S: Replay missing client frames
    Note over C,S: Continue interactions on old session
~~~

The diagram illustrates the logical sequence. Actual replay frame transmission order is managed by the RSocket implementation; the application does not manually synthesize `RESUME` or `RESUME_OK` using business payloads.

### 3.1. Why are positions needed in both directions?

RSocket is a bidirectional protocol. During a connection outage, both the requester and the responder may have sent frames the peer has not yet received.

- The requester needs to tell the responder how far it received in the server-sent stream.
- The requester must also state the earliest frame it still holds so the responder can request replay of client-sent data.
- The responder replies with the last position it received from the requester.

This lets both sides determine the data range needing replay in each direction. If either side already evicted frames the peer still has not received, that data range cannot be recovered from the replay buffer and resume may be rejected.

### 3.2. Resume is not resending every request

The requester does not recreate individual business requests by re-invoking client APIs. RSocket resumption operates at the frame/session layer: frames not yet received by the peer are replayed by position.

This differs from application-layer retries. Retry creates a new operation and can cause duplicate side effects if the previous request reached the server while the response failed to reach the client. Resume continues the old session if state remains intact.

## 4. Conditions for successful resume

Successful resume requires satisfying these primary conditions simultaneously:

1. The initial session enabled and negotiated resumption.
2. The requester still holds the resume token matching the old session.
3. The responder recognizes the token and has not evicted the session.
4. Protocol version and required extensions are compatible.
5. Each side's replay buffer still covers frames not yet received by the peer.
6. Positions sent in `RESUME` are consistent with retained state.
7. The new transport connects successfully to the peer holding session state, or to a node able to access that state.
8. The session has not exceeded the retention duration permitted by the implementation.

Merely reopening TCP/WebSocket is insufficient. If the new transport connects to a different node without session state, that peer may fail to recognize the token and reject resume.

### 4.1. Same session token and right peer

The requester must send the token of the session being restored. If the token is altered, truncated, or belongs to a different session, the responder cannot find the right state.

In multi-node environments, one of the following is needed:

- Sticky routing to reconnect to the exact node holding the session.
- A mechanism to store/share resumable session state supported by the implementation.
- A coordination layer ensuring the session is restored on a node with complete replay state.

Sharing only the resume token across nodes is not enough. The target node also needs the replay buffer, positions, and state of active interactions.

### 4.2. Replay buffer holds enough data

Suppose the requester reports receiving from the server up to position 8,000. The responder must still retain necessary frames after this position. If the replay buffer was trimmed and only keeps data from position 9,500 onward, the responder cannot resend the 8,000 to 9,500 segment.

Similarly, the responder may need the requester to replay client-sent data. If the requester no longer holds frames from the position the responder needs, the session cannot synchronize completely either.

Thus, resume success depends on storage capacity on both sides. Increasing retention time without increasing the replay buffer may not help resume if traffic causes the buffer to overflow before the timeout expires.

### 4.3. Resuming while the session is still retained

When the transport drops, the implementation retains session state for a configurable window. If the requester reconnects within this window and all other conditions hold, resume can succeed.

If the network is down longer than the retention duration, the server may have released the session and replay buffer. The requester can no longer continue the old session.

Retention duration should be chosen based on the network outage durations the system aims to tolerate, memory capacity, and average frame rate. Do not set retention excessively long without memory budgets and cleanup policies.

## 5. What is REJECTED_RESUME?

**REJECTED_RESUME** is an RSocket error code indicating the peer rejected a resume request. This is a connection/session-scoped error, not a business error for an individual stream.

A peer can reject resume when it cannot safely continue the session. Common causes:

| Cause | Why can't resume continue? |
|---|---|
| Unrecognized resume token | No matching session found |
| Session retention expired | State and replay buffer were released |
| Replay buffer missing frames | Cannot completely replay data unreceived by peer |
| Position outside replay range | Peer requests data older than what remains retained |
| Reconnected to node without session | New node lacks state to restore |
| Resume extension disabled or incompatible | Both sides cannot complete the handshake properly |
| Session closed or invalidated | State is no longer valid to continue |

Upon receiving `REJECTED_RESUME`, the requester must consider the old session unresumable via that attempt. Opening a new transport with `SETUP` can create a new session, but it will not restore lost interactions and frame state from the old session.

### 5.1. REJECTED_RESUME differs from transport errors

Not every failed resume returns `REJECTED_RESUME`:

- DNS, TCP connect, or TLS handshake failure: the new transport was never established.
- Timeout while sending `RESUME` or awaiting response: unknown how far the peer received or processed the frame.
- `REJECTED_RESUME`: the peer processed the resume request and explicitly rejected the old session.
- Application error on a stream: a specific interaction failed, without necessarily rejecting session resumption.

Classifying errors accurately helps the client decide whether to retry the transport, retry resume within the retention window, or switch to a new session.

### 5.2. Do not retry resume infinitely

If the token was rejected or the replay range was lost, resending the exact same `RESUME` with the same state usually will not fix the cause. The client should:

1. Mark the old session as no longer resumable.
2. Stop the resume retry loop for that session.
3. Execute new-session creation flow if business logic allows.
4. Resynchronize application state from authoritative data sources.
5. Handle operations with unknown outcomes via idempotency or status queries.

If the cause is a transient transport error and the session still lives, retrying resume with backoff can be appropriate. Transport timeouts must be clearly distinguished from `REJECTED_RESUME`.

## 6. Session lifecycle example

Suppose a dashboard opens a request-stream to receive device status. The connection drops while the server is sending data:

~~~text
T0  Client opens resumable RSocket session.
T1  Server sends events A, B, C.
T2  Client acknowledges receipt up to the position containing A and B.
T3  Network disconnects before C is acknowledged.
T4  Both sides retain session state and replay buffer.
T5  Client opens a new transport and sends RESUME.
T6  Server checks token, positions, and replay range.
T7  If valid: RESUME_OK, replay C, then continue stream.
~~~

If the client returns after the server has released the session or frame C is no longer in the replay buffer, the server may return `REJECTED_RESUME`. The client must open a new session and retrieve state from an API/query or a sync-capable event store.

### 6.1. Successful resume

~~~mermaid
flowchart TD
    A["Transport interrupted"] --> B["Retain session and replay buffer"]
    B --> C["Requester reconnects within retention"]
    C --> D["Send RESUME with token and positions"]
    D --> E{"Token and replay range valid?"}
    E -- Yes --> F["RESUME_OK"]
    F --> G["Replay missing frames"]
    G --> H["Continue old session"]
    E -- No --> I["REJECTED_RESUME"]
~~~

### 6.2. Rejected resume

When resume is rejected, never assume prior events were either fully processed or not processed at all. The client might not know whether the server received the last frame before the transport broke.

For data-reading streams, the client can open a new session and query from a saved business checkpoint. For commands with side effects, send an idempotency key or query command status before deciding to resend.

## 7. Configuring retention and replay buffer

Resume is a trade-off between resilience and storage resources. The longer sessions are kept and the higher the frame rate, the more memory the replay buffer can consume.

### 7.1. Retention duration

Retention duration governs how long session state is kept after transport loss. When choosing a value, consider:

- Typical network outage durations and target outage tolerance.
- Number of concurrent sessions.
- Average and peak frame emission rates.
- Memory allocated for sessions.
- Cleanup policies during server overload or restarts.

Too short a retention causes resume to fail on longer outages. Too long a retention retains state for clients that never return and increases memory pressure.

### 7.2. Replay buffer capacity

The replay buffer must be large enough to hold unacknowledged frames across the outage duration the system aims to support. Rough estimate:

<math block value="B \\approx R \\times T"/>

Where:

- B is the byte capacity needed for one direction of the session.
- R is the data emission rate in bytes/second.
- T is the target outage duration in seconds.

For example, if one direction emits an average of 200 KB/s and needs to tolerate a 15-second outage:

<math block value="B \\approx 200\\ \\text{KB/s} \\times 15\\ \\text{s} = 3\\ \\text{MB}"/>

This is a simple single-direction estimate and does not account for overhead, bursts, metadata, or a safety factor. Both directions may require separate buffers. Measure actual p95/p99 throughput and bursts rather than relying solely on averages.

### 7.3. Buffer overflow and retention

If the buffer fills before the session's retention expires, the implementation may no longer hold enough frames to resume. Increasing retention duration without addressing buffer capacity does not eliminate this risk.

Ways to mitigate risk:

- Rate-limit emission or cap payload sizes.
- Allocate buffers by service tier or session type.
- Reduce unnecessary interactions and streams.
- Monitor replay buffer bytes in use.
- Clean up expired sessions promptly.
- Define a fallback strategy when a session cannot resume.

Never use an unbounded buffer for all sessions. A massive simultaneous loss of connections can rapidly spike memory usage if state is held without quotas.

## 8. Java and Spring RSocket example

Resumption is implemented at the RSocket connection layer, not inside individual `@MessageMapping` methods. Handlers still return `Mono` or `Flux` normally; the connector and server transport manage the resume token, positions, and replay buffer.

### 8.1. Configuration by role

On the client side, configure the RSocket connector to:

- Enable resumption.
- Set session retention time and replay state limits per the implementation's API.
- Configure retry/backoff for establishing a new transport.
- Preserve the necessary connector/session context across transport reconnects.

On the server side, you need to:

- Enable resume capability in the RSocket server.
- Retain session state and replay buffers per connection.
- Enforce memory and retention limits.
- Ensure reconnects route to the node holding state or use compatible state sharing.

Exact builder method names and overloads vary by `rsocket-java` and Spring RSocket version. Check the API of your actual dependency instead of copying configuration from a different version. Do not write a custom TCP reconnect loop and treat it as resumption.

### 8.2. Handlers do not manually replay frames

Stream handler example:

~~~java
@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.state")
    public Flux<DeviceState> states(
            @Payload DeviceQuery query,
            Principal principal) {

        return deviceService.watchAuthorized(
                principal.getName(),
                query.deviceId());
    }
}
~~~

The handler returns a publisher in the usual way. When a session resumes successfully, the RSocket protocol layer handles replaying the needed frames. The application does not resend all state by re-invoking the handler method on the same session.

### 8.3. Fallback after REJECTED_RESUME

When the peer returns `REJECTED_RESUME`, the client can tear down the old session state and establish a new session. The application must decide how to resynchronize:

~~~java
public Flux<DeviceEvent> resyncDevice(
        String deviceId,
        long lastProcessedSequence) {

    return deviceService.eventsAfter(
            deviceId,
            lastProcessedSequence);
}
~~~

This example illustrates synchronizing by business sequence. `lastProcessedSequence` and the event store's sequence belong to the domain; they are not RSocket resume positions. If the checkpoint is older than event retention, the application can load a fresh snapshot and then continue receiving events from the snapshot's sequence to avoid missing changes during the disconnection.

## 9. Resume and business correctness

Resume helps continue frame exchange within a session that still holds sufficient state. However, the application should not infer that every command executed exactly once solely because of resume.

Situations arise where the client does not know the outcome:

- The request reached the server and the server executed the side effect, but the response never reached the client.
- The transport dropped before the client received an acknowledgement.
- The session failed to resume and the client had to create a new session.
- The client retried the command in the new session while the old command had already been processed.

### 9.1. Idempotency key

For operations with side effects, attach a unique idempotency key for the business intent. The server stores the key along with processing status and outcome within the appropriate user/tenant scope. When the client retries after `REJECTED_RESUME`, the server can return the previous result instead of executing the side effect again.

Idempotency keys must be stored durably long enough relative to the retry window. Do not store them only in connection memory because the new connection might be established on another node.

### 9.2. Business sequence for data streams

For event streams, each event can carry a monotonically increasing sequence from the source:

~~~java
public record DeviceEvent(
        String deviceId,
        long sequence,
        DeviceState state,
        Instant occurredAt) {
}
~~~

When resume succeeds, RSocket recovers frames by protocol position. When a new session must be created, the client uses the business sequence to request events after the last processed checkpoint. The two position types address two distinct layers:

| Position | Scope | Purpose |
|---|---|---|
| RSocket resume position | A session's frame stream | Replay frames not yet received by peer |
| Business sequence/event ID | Business event stream | Synchronize data after the old session cannot be recovered |

Never use the resume position as an event cursor, as it carries no business-order semantics.

## 10. Security and operations

Resume tokens and session state can allow continuation of previously authenticated interactions. Therefore, resumption must tie into connection security policies:

- Protect the transport with TLS.
- Verify identity upon connection creation and enforce appropriate authentication rules upon resume.
- Do not log tokens or sensitive data from `RESUME` frames.
- Bound the number of resumable sessions and total replay buffer bytes.
- Delete state on logout, revocation, or policy-driven session closure.
- Do not allow tokens to bypass authorization or tenant boundaries.

In multi-node environments, protect both shared state and the session-routing channel. A node lacking full state must never pretend resume succeeded.

### 10.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| Resume attempts | Number of times clients requested resume |
| Resume accepted | Number of times the server returned `RESUME_OK` |
| Resume rejected | Number of `REJECTED_RESUME` responses received |
| Rejection reason | Missing token, expired session, replay gap, node mismatch, etc., if exposed by implementation |
| Resume latency | Time from reconnect until the session is active again |
| Session retention age | Age of session when resumed or cleaned up |
| Replay buffer bytes | Current buffer capacity in use |
| Replay bytes | Bytes replayed |
| Buffer eviction/overflow | Count of times needed frames were no longer retained |
| New-session fallback | Count of times clients had to create a new session |

Monitor resume success rate alongside outage duration and replay bytes. A rising failure rate can point to overly short retention, undersized buffers, reconnects routed to wrong nodes, or misaligned token lifecycles.

### 10.2. Logs and traces

Logs should contain an internal session correlation ID, handling node, disconnect timestamp, resume timestamp, and outcome. Do not log raw resume tokens. If token correlation is needed, use a non-reversible fingerprint generated securely.

Business request traces should continue across new sessions via proper tracing context. RSocket resume positions do not replace trace IDs or correlation IDs.

## 11. Common pitfalls

### Reconnecting the transport and expecting the old session to return automatically

A normal reconnect creates a new session. To resume, the initial session must enable resumption and the client must send `RESUME` with the right token/positions.

### Resuming to a node without session state

The token might be valid on the old node, but the new node has no replay buffer. Use sticky routing or an implementation-supported state-sharing mechanism.

### Long retention with an undersized replay buffer

The session still exists, but frames needing replay were evicted from the buffer. Size the buffer according to throughput, outage duration, and bursts.

### Treating REJECTED_RESUME as an in-place retryable stream error

`REJECTED_RESUME` rejects the old session at the connection level. Stop retrying with the same session state and fall back to a new session where appropriate.

### Using RSocket position as a business sequence

Resume position counts frame offsets. Use domain event IDs or sequences to synchronize data after opening a new session.

### Retrying commands without idempotency

When a response is lost, the client may not know whether the old command ran. Check status or use an idempotency key before resending.

### Keeping sessions indefinitely

Sessions and replay buffers consume memory. Clear retention, quotas, eviction policies, and metrics are required.

## 12. Test scenarios

Test resume with the following cases:

1. Successful resume after a brief transport break while session state remains intact.
2. Wrong resume token or session not found.
3. Resume after retention duration has expired.
4. Replay buffer no longer covers the position requested by the peer.
5. Client reconnects to a different node without session state.
6. Transport reconnect fails before `RESUME` is sent.
7. Resume handshake timeout or connection loss between `RESUME` and `RESUME_OK`.
8. Long-lived stream continues after `RESUME_OK` and missing frames are replayed.
9. Client falls back to a new session after `REJECTED_RESUME` and syncs by business sequence.
10. Command with side effects is retried using an idempotency key without producing duplicate outcomes.
11. Multiple sessions disconnect simultaneously to test replay buffer quotas and cleanup.
12. Logout or credential revocation while a session is in a resumable state.

During testing, record both protocol outcomes and business results. A `RESUME_OK` proves the protocol session continued—it does not prove application data was persisted durably as intended.

## 13. Implementation checklist

Before enabling resumption in production, confirm:

1. Resumption is enabled in the initial `SETUP` on both sides.
2. Resume tokens are generated, stored, and protected across their lifecycle.
3. Resume positions are managed by the protocol in both directions.
4. Replay buffers are large enough for target outage duration and actual throughput.
5. Retention duration is bounded with clear cleanup.
6. Reconnects route to the node holding session state or use compatible state sharing.
7. `REJECTED_RESUME` is distinguished from transport errors and stream errors.
8. Clients stop retrying resume once a session has been rejected.
9. New-session fallback includes snapshot/replay flow by business sequence.
10. Commands with side effects are protected by idempotency or status checks.
11. Tokens are never logged and session state respects authorization.
12. Metrics cover resume success/rejection, replay bytes, buffer usage, and fallback.

## 14. Summary

Resume succeeds when the initial session enabled resumption, the token accurately identifies the session, the peer still holds session state, the replay buffer covers unreceived frames, and the requester reconnects within the retention window. `RESUME` and `RESUME_OK` let both sides reconcile received positions and replay missing frames in each direction.

`REJECTED_RESUME` indicates the peer cannot continue the old session—commonly due to an invalid token, expired session, insufficient replay buffer, or reconnecting to a stateless node. At that point, the client must establish a new session and resynchronize business data via snapshots, sequences, or idempotency. Proper design of retention, replay capacity, routing, and fallback lets RSocket recover connections while preserving application correctness.
