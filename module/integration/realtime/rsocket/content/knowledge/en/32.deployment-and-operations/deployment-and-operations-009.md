# Setting Recovery Policies After Restarts and Session State Loss

An RSocket connection can carry many requests and streams over a long duration. When the transport disconnects, an application may want to resume running interactions without reopening every request. RSocket supports Session Resumption for this scenario, though the mechanism relies on session state and buffered frames retained on both ends.

Process restarts or failover to another server instance are harder problems. If the server loses its session registry, frame buffer, or handler state, the client may send `RESUME` while the server no longer recognizes the old token. In that case, a new session must be opened and work recovered from persisted business state, such as an event offset, cursor, or checkpoint.

Operational policy should have two layers:

- **Protocol-layer Resume** when the transport drops and both peers still hold sufficient session state.
- **Application-layer Reconnect and Replay** when a process restarts, a session expires, frame buffers lose continuity, or failover lands on a node without the old session.

This lesson covers choosing policies, configuring RSocket Java/Spring, persisting business checkpoints, handling replayed data safely, and testing restart recovery.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish transport loss from session state loss caused by restarts or failovers.
- Explain `SETUP`, `RESUME`, `RESUME_OK`, and resume identification tokens.
- Describe the role of frame positions and resumable frame stores.
- Enable Session Resumption on both RSocket clients and servers.
- Select session duration, retry policies, keepalive, and frame buffer limits.
- Explain why in-memory session state does not survive process restarts.
- Distinguish frame stores from session managers and business state.
- Design fresh reconnects with cursors/checkpoints when `RESUME` is rejected.
- Protect retried operations with idempotency keys, event IDs, and durable outboxes.
- Build tests for network interruptions, process restarts, failovers, and rolling deployments.

## 1. Identifying the Failure Type Before Choosing Recovery

Not every disconnection requires creating a new session. Determine what state still exists after the failure.

| Failure | Protocol State | Recovery Approach |
|---|---|---|
| Brief network loss, both processes alive | Client and server may still hold session and frame buffers | Try RSocket Resume |
| Wi-Fi network switch or TCP/WebSocket reset | Session may remain valid within resume duration | Open new transport and send `RESUME` |
| Server process restart | In-memory session registry and frame buffer may be gone | Create new `SETUP`, recover from business checkpoint |
| Client process restart | Client lost in-memory session, frame buffer, and stream handles | Create new `SETUP`, restore subscriptions from durable checkpoint |
| Failover to another server | New node may not own the old session token | Resume only if state is fully shared/restored; otherwise open new session |
| Session duration expired or frame buffer has a gap | Cannot re-establish continuous position | Reject resume and restart interactions |
| Rolling deploy changes MIME type or protocol config | Old connection parameters may be incompatible | End old session and reconnect under new contract |

~~~mermaid
flowchart TD
    A[Transport disconnected] --> B{Do client and server still hold session state?}
    B -->|Yes| C{Are continuous frames still in buffer?}
    C -->|Yes| D[Attempt RESUME]
    D --> E{Server returns RESUME_OK?}
    E -->|Yes| F[Continue current interactions]
    E -->|No| G[REJECTED_RESUME]
    C -->|No| G
    B -->|No| G
    G --> H[New SETUP]
    H --> I[Load business checkpoint]
    I --> J[Reopen stream/channel from cursor]
    J --> K[Deduplicate and save new checkpoint]
~~~

The deciding factor is whether session state remains intact. A server reopening on the same port or DNS name does not mean the old session was restored.

## 2. What Does RSocket Resume Preserve?

RSocket Resumption is the ability to continue a connection after transport loss. Client and server track sent/received frame positions and keep necessary frames for replay once a new transport is established.

Key components:

- **Resume identification token:** token identifying the original connection. The client resends this token in the `RESUME` frame.
- **Implied frame positions:** cumulative position of frames relevant to interactions on the connection.
- **Resumable frame store:** holds frames not yet acknowledged by the peer so they can be replayed.
- **Session registry/manager:** maps the resume token to the session and state needed to continue the connection.
- **Resume session duration:** how long the server retains the session after transport loss.
- **Retry policy:** how the client attempts transport reconnection within the resume window.

Certain frames such as `REQUEST`, `REQUEST_N`, `CANCEL`, `ERROR`, and `PAYLOAD` participate in protocol position tracking. When a new connection opens, the client sends `RESUME` with the token and last received position. The server accepts only if it locates the session and holds enough frames to continue without a gap.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (resume enabled + token)
    S-->>C: Connection established
    C->>S: REQUEST_STREAM / PAYLOAD
    S-->>C: PAYLOAD frames
    Note over C,S: Transport drops; both sides retain session and frame buffer
    C->>S: Open new transport
    C->>S: RESUME (token + last received position)
    S-->>C: RESUME_OK (server position)
    Note over C,S: Replay missing frames and continue stream
~~~

`RESUME` replaces `SETUP` when establishing a new transport for an old session. After sending `RESUME`, the client must wait for `RESUME_OK` or an appropriate `ERROR` before sending other frames on that connection.

## 3. Limitations of Session Resumption

The protocol specifies that Resume is optional and optimistic. Neither peer may assume every disconnection is recoverable.

Resume is designed for connectivity drops while both peers' state stays intact. It does not inherently solve a killed process, a server restart, or an arbitrary node receiving a resume request.

Key limitations:

- Both client and server must enable Resume support.
- The client initiates `RESUME`; the server has the right to accept or reject it.
- The client must use the exact token from the initial `SETUP`.
- The server must find the session matching the token.
- The frame buffer must still hold all frames needed for replay, contiguous in protocol position.
- The session must still be within its retention duration.
- Upon receiving `REJECTED_RESUME`, the client must stop retrying `RESUME` for that session and switch to a new-session policy.
- Resume does not guarantee whether business transactions committed, nor does it provide exactly-once delivery by itself.
- Connection parameters such as protocol version, data MIME type, and metadata MIME type must match the original session.
- Lease state does not carry over automatically across a new transport; if the connection uses `LEASE`, the responder must reissue leases after resuming per protocol.

Resume is a connection frame-stream continuation mechanism. It does not replace database transactions, event stores, message brokers, or business checkpointing.

## 4. Distinguishing Frame State, Session State, and Application State

When planning restart recovery, separate three state tiers.

| State Tier | Example Data | Purpose | Recoverable via RSocket Resume? |
|---|---|---|---|
| Protocol/frame state | Resume token, frame position, frame buffer, stream ID, demand | Continue connection and replay frames | Yes, if both sides retain sufficient state |
| Session/connection state | Principal, `SETUP` metadata, acceptor context, session registry, connection ownership | Identify old session and restore handlers | Must be retained or restored by the implementation |
| Application/business state | Subscription ID, last committed offset, order state, idempotency key, event cursor | Continue business work after reconnect | Not automatic; application must store and recover it |

A durable frame store does not automatically restore the session manager. If the token no longer maps to a session, the server can return `RejectedResumeException: unknown resume token` even if frame bytes still sit in Redis.

In `rsocket-java`, the `io.rsocket.resume` package provides `ResumableFramesStore` and `InMemoryResumableFramesStore`. This store manages frames and their positions. It does not automatically replace restoring the session registry, `SETUP` context, responders, or business state.

An `rsocket-java` issue opened in January 2025 noted a case where using a persistent `ResumableFramesStore` still resulted in `unknown resume token` after killing/restarting the server because the session manager was not persisted/restored. Thus, when designing HA, verify your exact library version and session manager extensibility; do not assume swapping the frame store for Redis alone enables restart resume.

## 5. Enabling Resume in rsocket-java

In `rsocket-java`, `RSocketServer.resume(Resume)` enables Resume for the server. The client uses `RSocketConnector.resume(Resume)`. This feature is disabled by default.

Server example:

~~~java
import io.rsocket.core.Resume;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;

import java.time.Duration;

Resume serverResume = new Resume()
        .sessionDuration(Duration.ofMinutes(2));

var server = RSocketServer.create(socketAcceptor)
        .resume(serverResume)
        .bind(TcpServerTransport.create("0.0.0.0", 7000))
        .block();
~~~

`socketAcceptor` is the configured `SocketAcceptor` handling application requests. The example enables Resume and retains sessions for two minutes after transport loss. Choose this duration based on expected outages and memory budgets for retained frames.

Client example:

~~~java
import io.rsocket.core.Resume;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;
import reactor.util.retry.Retry;

import java.time.Duration;

Resume clientResume = new Resume()
        .sessionDuration(Duration.ofMinutes(2))
        .retry(Retry.fixedDelay(
                10,
                Duration.ofSeconds(1)));

var rsocketMono = RSocketConnector.create()
        .keepAlive(
                Duration.ofSeconds(20),
                Duration.ofSeconds(90))
        .resume(clientResume)
        .connect(TcpClientTransport.create(
                "rsocket.internal", 7000));
~~~

In the example, the client attempts transport reconnection using the configured retry policy. Attempt count and delay must fit within the server's session retention window. In unstable networks, use backoff and jitter to avoid simultaneous client reconnect storms.

Do not configure both `resume(...)` and `reconnect(...)` on the same connector. These two modes are mutually exclusive:

- `resume(...)` attempts to continue the session and running interactions.
- `reconnect(...)` creates a new RSocket connection when needed; the application decides which requests to retry and which subscriptions to reopen.

Use `reconnect` when the server does not support Resume or when the application intentionally wants a fresh session.

## 6. Configuring Resume via Spring

Spring's `RSocketRequester.Builder` exposes `RSocketConnector` via the `rsocketConnector(...)` callback. Resume can be configured there:

~~~java
import io.rsocket.core.Resume;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.util.retry.Retry;

import java.time.Duration;

Resume clientResume = new Resume()
        .sessionDuration(Duration.ofMinutes(2))
        .retry(Retry.fixedDelay(10, Duration.ofSeconds(1)));

RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(connector -> connector
                .keepAlive(
                        Duration.ofSeconds(20),
                        Duration.ofSeconds(90))
                .resume(clientResume))
        .tcp("rsocket.internal", 7000);
~~~

On the Spring Boot server side, attach Resume configuration to the auto-configured RSocket server using `RSocketServerCustomizer`:

~~~java
import io.rsocket.core.Resume;
import org.springframework.boot.rsocket.server.RSocketServerCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
public class RSocketResumeConfiguration {

    @Bean
    RSocketServerCustomizer resumeServer() {
        return server -> server.resume(
                new Resume().sessionDuration(Duration.ofMinutes(2)));
    }
}
~~~

These examples configure Resume for live connections across transport glitches. They do not create a persistent session manager or restore sessions after JVM/server process restarts.

## 7. Selecting Session Duration and Retry Policy

`sessionDuration` governs how long the server retains a session for `Resume` attempts after transport loss. If too short, clients cannot reconnect before the session expires. If too long, the server retains many sessions and frame buffers for extended periods, increasing memory and resource usage.

| Parameter / Policy | Considerations | Consequence if Misconfigured |
|---|---|---|
| Session duration | Max outage to tolerate, retry delay, and failure detection time | Session expires before client reconnects |
| Client retry | Retry count, backoff, jitter, retryable errors | Retrying too long or causing a retry storm |
| Keepalive interval | Time to detect lost peer | Slow detection or false positives |
| Keepalive max lifetime | Missed heartbeats tolerated | Premature disconnect or holding dead connections |
| Frame store capacity | Frame volume during outage window | Buffer fills up or loses frames needed for replay |
| Session cleanup | TTL, cleanup on session end, session cap | Session leaks or prolonged memory retention |

A selection workflow:

1. Measure client transport failure detection time.
2. Estimate reconnect duration in the actual deployment environment.
3. Choose a retry window smaller than session duration, leaving margin for jitter and handshakes.
4. Estimate frame volume generated during the outage window.
5. Cap memory per session and per node.
6. Test full buffers and outages exceeding session duration.

Do not size `sessionDuration` solely on average retry time. Use recovery time percentiles and test simultaneous disconnections across many clients.

## 8. Frame Buffers and Resume Limits

`ResumableFramesStore` stores frames needed for replay and tracks frame positions. The interface provides operations such as:

- `saveFrames(...)`: persist outbound frames.
- `resumeStream()`: read stored frames for replay.
- `releaseFrames(...)`: release frames acknowledged by the peer.
- `framePosition()` and `frameImpliedPosition()`: track local positions.
- `resumableFrameReceived(...)`: update position upon receiving relevant frames.

The frame store must hold an unbroken sequence of frames starting from the position the peer needs. If any segment is missing, the server cannot guess missing content and must reject Resume.

### Capacity Estimation

Required storage depends on frame emission rate, frame size, and how long peers may disconnect.

Rough estimate:

~~~text
bufferBytesPerSession
    ~= averageOutboundBytesPerSecond
       * maximumExpectedDisconnectSeconds
       + safetyMargin
~~~

Total memory budget:

~~~text
totalResumeBuffer
    ~= activeResumableSessions
       * bufferBytesPerSession
~~~

This is a budgeting estimate, not a final sizing formula. Measure actual frame rates, payload sizes, keepalive trimming, store overhead, and session counts. With an in-memory store, bounds must fit within process heap and direct memory limits.

### In-Memory vs. Persistent Stores

| Store Type | Advantages | Limitations |
|---|---|---|
| In-memory | Low latency, simple setup, fits network glitches while process stays alive | Lost on process restart or killed node |
| Persistent frame store | Can preserve frames across some process failures if storage survives | Insufficient if session manager and recovery state are not saved |
| Distributed store | Can share data across nodes | Requires synchronizing positions, frame order, ownership, atomic updates, and cleanup |

Never write frame buffers to Redis or a database without designing serialization, ordering, continuity, and atomicity. RSocket Java frames can wrap Netty `ByteBuf`; custom implementations must manage reference counting, proper buffer copying/releasing, and write ordering.

## 9. Why Do Restarts Usually Require a New Session?

Suppose a server is running session A:

1. Client and server exchange frames.
2. Server stores replayable frames in RAM.
3. Session manager maps token T-A to session A.
4. JVM is killed.
5. Server restarts with a fresh session manager.
6. Client reconnects presenting token T-A.
7. Server finds no matching token or frame state and returns `REJECTED_RESUME`.

Even if the frame store lives in Redis, the server still needs to know which session owns the token, which stream/handler state to restore, and which frame positions remain valid. Missing any piece prevents Resume from continuing the old session.

In `rsocket-java`, `InMemoryResumableFramesStore` stores frames in memory. A persistent `ResumableFramesStore` may be one piece of a solution, yet you must also verify session manager persistence/restoration in your exact library version. `rsocket-java` Issue #1116 shows that swapping only the frame store to Redis can still yield `unknown resume token` after a restart.

A safe policy for typical applications:

- Use Resume for transport interruptions while processes retain sessions.
- After a restart or `REJECTED_RESUME`, issue a new `SETUP`.
- Re-authenticate the principal and restore subscriptions from business checkpoints.
- Use event IDs/idempotency keys to safely handle replayed data.

## 10. Designing Business Checkpoints

A checkpoint is the last position the application processed and persisted durably. For event streams, checkpoints are typically sequence numbers, offsets, or cursors.

Example client consuming order events:

~~~java
public Flux<OrderEvent> consumeOrderEvents() {
    return checkpointStore.load("order-events")
            .flatMapMany(lastCommitted ->
                    requester.route("orders.events")
                            .data(new EventQuery(lastCommitted))
                            .retrieveFlux(OrderEvent.class))
            .concatMap(event ->
                    orderProcessor.processIdempotently(event)
                            .then(checkpointStore.save(
                                    "order-events", event.sequence()))
                            .thenReturn(event));
}
~~~

`checkpointStore`, `orderProcessor`, and `OrderEvent` are application-defined components. The example highlights the critical order:

1. Load the saved checkpoint.
2. Open the stream from the position after that checkpoint per API contract.
3. Process the event.
4. Save the checkpoint after durable processing succeeds.
5. Only then proceed to the next event.

Saving the checkpoint immediately upon reading from the socket, before committing business processing, risks losing events on restart. Committing processing before saving the checkpoint risks redelivery. Hence handlers must be idempotent or deduplicate.

### Server Replaying from a Durable Source

The server should serve streams from an event log, ordered database, or offset-capable message broker. Example:

~~~java
@MessageMapping("orders.events")
public Flux<OrderEvent> events(@Payload EventQuery query) {
    return eventStore.readAfter(query.lastCommittedSequence());
}
~~~

`readAfter(...)` must have unambiguous semantics: emit events with sequences greater than the checkpoint, preserve stable ordering, and allow clients to continue after reconnects. Without durable storage, the application cannot recover events lost during a process restart.

## 11. Deduplication and Handling Side Effects

Resume can replay frames not yet acknowledged by the peer. Fresh reconnects can also re-read events from the latest checkpoint. Applications must tolerate seeing the same message more than once.

Common patterns:

- Events carry stable IDs such as `eventId` or `commandId`.
- Databases enforce unique constraints on idempotency keys.
- Consumers record processed event IDs in the same transaction as side effects.
- Producers use a transactional outbox to emit events after committing business data.
- Clients update checkpoints only after processing commits.
- For request-response commands with side effects, clients reuse a stable idempotency key across all retries.

Example idempotency table:

~~~sql
CREATE TABLE processed_command (
    command_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

A command-processing transaction can perform:

1. Insert `command_id` into the table.
2. If the key already exists, return the prior result or ignore the duplicate.
3. If the insert succeeds, update business data.
4. Commit both the marker and side effects in the same transaction.

This achieves safe repeat handling at the application layer. RSocket Resume itself does not provide exactly-once database transactions.

### Fire-and-Forget Requires Special Attention

Fire-and-forget has no business response letting the client verify whether the server committed. If the transport drops right after sending, the client may not know whether the command was processed.

For commands with side effects, attach a `commandId`/idempotency key and build consumer deduplication. When execution confirmation is required, consider request-response or a separate acknowledgement/event rather than relying on client-side `Mono<Void>` completion alone.

## 12. Recovering Request-Stream and Request-Channel on a New Session

When Resume succeeds, running interactions continue from retained frame state. When a new session is required, the application must open new interactions.

### Request-Stream

The client sends the last committed cursor:

~~~java
Mono<Long> checkpoint = checkpointStore.load("telemetry");

Flux<TelemetryEvent> stream =
        checkpoint.flatMapMany(sequence ->
                requester.route("telemetry.stream")
                        .data(new TelemetryQuery(sequence))
                        .retrieveFlux(TelemetryEvent.class));
~~~

The server reads data after that sequence. For long-lived streams, include business heartbeats, explicit cursors, and a policy when a cursor falls behind event store retention.

### Request-Channel

Bidirectional channels need checkpoints for both directions:

- Last sequence sent by client and committed by server.
- Last sequence sent by server and committed by client.

When opening a new channel, both sides use those cursors to continue. Never use raw socket payload counts as business checkpoints, because payloads can reach the transport without being processed/committed.

Every command sent over a channel needs a stable ID so the server can deduplicate if the client is uncertain whether an earlier send was processed.

## 13. Reconnect and Fallback After REJECTED_RESUME

A production client should have an explicit state machine:

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> TRANSPORT_LOST: keepalive timeout / transport close
    TRANSPORT_LOST --> RESUMING: open new transport and send RESUME
    RESUMING --> CONNECTED: RESUME_OK
    RESUMING --> SESSION_REJECTED: REJECTED_RESUME
    RESUMING --> RESUMING: transient transport error, within retry window
    SESSION_REJECTED --> NEW_SETUP: stop Resume retries
    NEW_SETUP --> RESTORING: SETUP succeeded
    RESTORING --> CONNECTED: load checkpoint and open new interactions
    RESTORING --> FAILED: unable to recover application state
    FAILED --> [*]
~~~

When the server returns `REJECTED_RESUME`, the client must stop attempting Resume for the old session. Next:

1. Record why the session could not resume.
2. Terminate/release state of the old RSocket session.
3. Establish a new connection via `SETUP`.
4. Re-authenticate the principal and send required metadata.
5. Load checkpoints or subscription state from durable storage.
6. Reopen request-streams/channels from cursors.
7. Apply idempotency/deduplication for potentially replayed events.

Never infinitely retry a token already rejected by the server. Doing so only causes repeated failed connections and can obscure the real cause.

## 14. Sticky Routing and Multi-Node Failover

If session state lives in node A's RAM, every `RESUME` for that session must route back to node A. A load balancer randomly sending `RESUME` to node B usually yields `unknown resume token`.

Deployment options:

| Strategy | How It Works | Limitations |
|---|---|---|
| Sticky/session affinity | Token or client ID routes to the node owning the session | Cannot save sessions when the owner node is killed |
| Single owner node per session | Registry maps token -> node | Must handle dead nodes and stale ownership |
| Shared frame store + shared session manager | Nodes restore sessions from shared state | Requires full library support, synchronization, and fencing |
| Application reconnect | New node creates fresh session, replays events from checkpoint | Streams are recreated; requires replay and deduplication |

With sticky routing, treat the token as opaque; do not try to decode tokens to infer nodes if the implementation does not define that format. Use a separate application-managed routing key instead.

In active-active setups, prevent two nodes from owning the same session token simultaneously. Use leases/locks or fencing tokens in the session registry so two owners cannot emit frames for the same session. If your library version lacks a suitable persistent session manager, choose application reconnect instead of assuming cross-node Resume works.

## 15. Rolling Deployments and Contract Changes

Resume depends on the original connection's configuration. When deploying a new version, check:

- Is the protocol version still compatible?
- Do data MIME type and metadata MIME type stay identical?
- Can codecs still decode old frames?
- Are routes and schemas still compatible?
- Is authentication/setup metadata still accepted?
- Do new nodes recognize old session tokens and state?

Never change MIME types, data encodings, or protocol assumptions mid-session across Resume. When making incompatible contract changes, actively close old sessions and require clients to open a new `SETUP` under the new version.

A deployment strategy:

1. Retain the ability to read old schemas during rollout.
2. Stop assigning new connections to nodes scheduled for replacement.
3. Drain streams or emit an application signal so clients save checkpoints.
4. Let in-flight interactions complete within the grace period.
5. Close old sessions and restart nodes.
6. Clients open new sessions and continue from checkpoints.
7. Retire old schemas after the compatibility window closes.

During rolling deployments, a controlled full reconnect is usually more predictable than trying to Resume sessions across two different server versions.

### Preparing a Controlled Restart

When the application knows a restart is coming, give clients a chance to checkpoint before the process stops:

1. Mark the node unready to stop accepting new connections and update readiness/service discovery.
2. Send an application-level maintenance signal to active sessions.
3. Clients finish or cancel interactions at a checkpoint and persist committed cursors.
4. Server waits for in-flight request-responses and channel batches to finish within the grace period.
5. Close connections and stop the process.
6. After restart, clients open a fresh `SETUP` and replay from checkpoints.

If your system has a version-verified persistent session manager and frame store, you can design a post-restart Resume path. Still, session ownership, setup context, responder state, and frame positions must all be restored. If any piece is missing, follow the fresh `SETUP` workflow above.

## 16. Protecting Resume Tokens and Session State

A resume token identifies a live connection. Treat tokens as sensitive data:

- Tokens must be unique and unpredictable.
- Never log tokens or place them in metric labels or URLs.
- Bound tokens by session lifetime.
- Bind sessions to the authenticated principal/tenant.
- Re-check permissions and account status before resuming sessions per security policy.
- Use TLS to protect tokens and frames on the transport.
- Purge sessions and frame stores on logout, revocation, or expiration.
- Never reuse an old token for a new `SETUP`.

If a token leaks, an attacker could attempt to hijack or resume the corresponding connection. The session registry must enforce ownership checks and replay protection.

## 17. Monitoring and Alerting Recovery

Measure both Resume outcomes and application-layer fallbacks.

| Metric | Meaning |
|---|---|
| `rsocket_resume_attempt_total` | Total client Resume attempts |
| `rsocket_resume_success_total` | Sessions receiving `RESUME_OK` |
| `rsocket_resume_rejected_total` | Sessions receiving `REJECTED_RESUME` |
| `rsocket_resume_duration_seconds` | Time from transport loss to successful resume |
| `rsocket_resume_sessions_active` | Retained sessions |
| `rsocket_resume_buffer_bytes` | Frame buffer memory currently in use |
| `rsocket_resume_buffer_overflow_total` | Times the buffer could not hold enough frames |
| `rsocket_full_reconnect_total` | Times a fresh `SETUP` was required |
| `application_replay_events_total` | Events replayed from checkpoints |
| `application_duplicate_events_total` | Events/commands deduplicated |
| `application_checkpoint_lag` | Gap between latest event and committed checkpoint |

Logs should include hashed connection/session ID, node ID, non-sensitive principal ID, resume outcome, and rejection reason. Never log raw resume tokens or payloads containing sensitive data.

Useful alerts:

- Sudden spike in `REJECTED_RESUME` rate after deployment.
- Many sessions expiring before clients reconnect.
- Frame buffer growing rapidly or filling frequently.
- Clients reconnecting repeatedly, causing a retry storm.
- Checkpoint lag climbing after server restarts.
- Abnormal spike in duplicate commands.

## 18. Testing Disconnection and Restart Recovery Policies

Tests must cover both successful Resume and fallback paths. Do not test only by severing the network while both processes remain alive.

| Test Case | Action | Expected Result |
|---|---|---|
| Short network interruption | Cut TCP/WebSocket and restore within session duration | `RESUME_OK`, stream continues |
| Outage longer than session duration | Keep client offline until session expires | `REJECTED_RESUME`, fresh `SETUP` opened |
| Server restart with in-memory store | Kill process and restart | Old resume rejected; client recovers from checkpoint |
| Client process restart | Start new client without old protocol state | Fresh `SETUP`, loads durable checkpoint |
| Failover to another node | Route `RESUME` to a non-owner node | Resume rejected or routing lands on owner |
| Persistent frame store with lost session registry | Restart session manager | Verify `unknown resume token` handling |
| Frame buffer gap | Overflow buffer or evict frames | Resume rejected, application replay triggers |
| Response lost after commit | Drop connection right after commit | Retry produces no duplicate side effects |
| Bidirectional request-channel | Drop connection while both sides emit | Resumes or opens fresh channel from both checkpoints |
| Rolling deploy changing MIME/schema | Deploy node incompatible with old session | Old session closes; fresh `SETUP` under new version |
| Logout/revocation | Revoke principal then attempt old resume token | Server rejects per security policy |
| Retry storm | Disconnect many clients simultaneously | Backoff/jitter caps reconnect load |

In restart tests, verify both the database/event store and the session store. A test passes when the stream continues with no gaps or duplicates per business contract, not merely when the TCP socket reopens.

## 19. Operational Policy Checklist

- [ ] Distinguish network interruptions, process restarts, and node failovers.
- [ ] Enable Resume on both client and server if continuing old interactions is required.
- [ ] Size session duration and retry windows from outage budgets.
- [ ] Align keepalives with the transport and deployment environment.
- [ ] Frame store has capacity limits, TTLs, and metrics.
- [ ] Session manager and frame store are evaluated separately.
- [ ] Never assume in-memory stores survive restarts.
- [ ] Clients persist business checkpoints durably.
- [ ] Servers have event/log sources with sufficient retention to replay from cursors.
- [ ] Side effects have idempotency keys or deduplication.
- [ ] Fire-and-forget commands have event IDs and policies for unknown outcomes.
- [ ] Clients stop Resume upon `REJECTED_RESUME` and fall back to fresh `SETUP`.
- [ ] Multi-node setups have explicit sticky routing or application reconnect.
- [ ] Rolling deployments preserve schema compatibility or proactively open fresh sessions.
- [ ] Resume tokens are never logged and are bound to principals.
- [ ] Integration tests cover network loss, restarts, failovers, and duplicate events.

## Conclusion

RSocket Resume helps continue a connection when transport drops while both peers retain sufficient session state and frame buffers. It does not automatically restore state lost during a JVM restart or when `RESUME` routes to a node that does not own the session. For restarts and failovers, applications need a fallback path: open a fresh `SETUP`, load checkpoints from durable storage, reopen streams/channels from cursors, and handle replays with idempotency keys. A sound policy pairs Resume for brief network glitches with application-level replay for lost session state, while tracking metrics on resume successes, rejections, and full reconnects.

## References

- [RSocket Protocol – Resuming Operation](https://rsocket.io/about/protocol/)
- [RSocket Java 1.1.5 – RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 – RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 – Resume Package](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/package-summary.html)
- [RSocket Java 1.1.5 – ResumableFramesStore](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/ResumableFramesStore.html)
- [RSocket Java 1.1.5 – InMemoryResumableFramesStore](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/InMemoryResumableFramesStore.html)
- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [rsocket-java Issue #1116 – Persistent frame store and unknown resume token after restart](https://github.com/rsocket/rsocket-java/issues/1116)
- [rsocket-java Issue #766 – Resume mechanism and session recreation](https://github.com/rsocket/rsocket-java/issues/766)
