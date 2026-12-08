# Restoring Authentication, Subscriptions, and Session State

## 1. Reconnecting Does Not Mean the Business Session Is Back

Netty organizes asynchronous I/O using **EventLoop, Channel, pipeline handlers, and codecs**. After a network outage, a client can open a new Channel and complete a TCP/WebSocket connection. However, the new Channel does not automatically inherit the authenticated identity, data subscriptions, or event-processing position of the old Channel.

For example: an order-tracking app subscribes to the update stream **orders/customer-42**. The network drops for 20 seconds. If the client merely observes `channelActive()` and reports "Connected," the server may not yet have accepted the user, restored the subscription, and may have missed numerous order updates.

In the **Connections and Recovery** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`, the goal is restoring **business serving capability** rather than merely restoring a socket. In this lesson, "subscription" means re-subscribing to topics, streams, message groups, or event channels (`SUBSCRIBE/JOIN`) after reconnecting—not initial user account registration.

Recovery succeeds when you can clearly answer:

1. Has the new Channel completed the TLS handshake and verified the right server?
2. Has the principal/tenant on the new Channel been authenticated and authorized?
3. Does the server allow resuming the old session, or require creating a new session?
4. Has every desired subscription been acknowledged by the server?
5. Have missed events been replayed, backfilled, or full-resynced?
6. Can any delayed callback from the old Channel mutate the state of the new Channel?

A single `connected` boolean cannot express all of those conditions.

## 2. Three Distinct State Layers

| Layer | Typical Data | Handling on Reconnect |
| --- | --- | --- |
| **Transport** | TCP socket, Channel, TLS, idle timers, decoders, outbound buffers | Create fresh per connection lifecycle; never reuse old decoder state |
| **Identity and Permissions** | Principal, tenant, access token, topic access rights | Authenticate on the new connection and verify current permissions |
| **Business Session** | Desired subscriptions, processed cursor, request idempotency, resume ticket | Store outside the Channel and restore conditionally |

A Channel has a different lifecycle from a business session. One user may open multiple Channels; one session may outlive a single TCP connection or be revoked upon logout, expiration, permission changes, or node migration.

An **access token** proves access rights according to auth policy. A **resume ticket** is a server-issued session token, usually opaque with a TTL, used to request session resumption; it must never implicitly bypass authentication. **Desired subscriptions** are the list the client wants; **confirmed subscriptions** are the list the server has ACKed **on the new connection generation**. An **acked cursor** is the durably processed data position, not merely bytes received on the socket.

Never log access tokens, cookies, credentials, resume tickets, or sensitive auth data. When persisting tickets long-term, apply secret protection, TTLs, and delete them on user logout.

## 3. Recovery Sequence

~~~mermaid
sequenceDiagram
    participant C as Netty Client
    participant S as Netty Server
    participant A as Auth / Session Store
    participant B as Broker / Event Store
    C->>S: TCP connect
    C<->>S: TLS handshake + verify server
    C->>S: AUTH (valid credential)
    S->>A: Verify principal, tenant, expiry, revocation
    A-->>S: Identity + current permissions
    S-->>C: AUTH_OK / AUTH_DENIED
    C->>S: RESUME (ticket, durable cursors)
    S->>A: Verify ticket, TTL, owner, generation
    alt Can resume
        S-->>C: RESUME_OK (new ticket, generation)
    else Cannot resume
        S-->>C: RESUME_REJECTED
        C->>S: FULL_SYNC per protocol
    end
    C->>S: SUBSCRIBE (topic, cursor, request id)
    S->>A: Re-authorize each topic
    S->>B: Attach stream / replay
    S-->>C: SUB_OK / SUB_DENIED
    B-->>C: Missed EVENTs
    S-->>C: SYNC_COMPLETE + watermarks
    C->>C: READY when conditions met
~~~

Typical sequence: **connect → TLS → authenticate → resume → resubscribe → catch-up → READY**. A protocol may combine steps or have resume automatically restore subscriptions, but each ACK's meaning must be clearly defined. Do not send duplicate `SUBSCRIBE` frames if the protocol does not support idempotency.

The **READY** state should be emitted to business logic only after mandatory subscriptions are confirmed and the client knows up to which watermark data is synchronized. If an optional topic fails to recover, the app needs a state such as **DEGRADED**; if a mandatory topic is denied, never silently report READY.

## 4. Client State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: start / retry
    CONNECTING --> TLS_HANDSHAKE: TCP connected
    CONNECTING --> WAIT_RETRY: network error
    TLS_HANDSHAKE --> AUTHENTICATING: TLS OK
    TLS_HANDSHAKE --> STOPPED: untrusted certificate
    AUTHENTICATING --> RESUMING: AUTH_OK
    AUTHENTICATING --> REAUTH_REQUIRED: token invalid/expired
    RESUMING --> RESTORING: RESUME_OK
    RESUMING --> FULL_SYNC: resume rejected
    FULL_SYNC --> RESTORING: valid snapshot
    RESTORING --> READY: SUB ACK + catch-up done
    RESTORING --> DEGRADED: optional topic failed
    READY --> WAIT_RETRY: channelInactive
    DEGRADED --> WAIT_RETRY: channelInactive
    WAIT_RETRY --> CONNECTING: backoff + jitter
    REAUTH_REQUIRED --> AUTHENTICATING: new credential
    READY --> STOPPED: stop / logout
~~~

Every state awaiting an ACK needs a **deadline**; on expiration, cancel the request and follow the retry or resync policy. Certificate, hostname, or trust-config errors must never be "fixed" by disabling TLS verification or falling back to plaintext.

Three error categories require distinct handling:

| Category | Examples | Appropriate Reaction |
| --- | --- | --- |
| **Transient** | Network drop, transient DNS failure, overloaded server | Retry with exponential backoff and jitter |
| **Re-authentication required** | Token expired, refresh failed, session revoked | Refresh credentials via proper flow or prompt login; never retry endlessly with the same token |
| **Cannot preserve old state** | Resume ticket expired, replay history purged, subscribe permission revoked | Perform full resync or report feature unavailable; never guess data completeness |

## 5. Designing the Protocol Contract

Before writing Netty handlers, define application-layer command/ACK semantics. The messages below are **examples only**, not built-in Netty frames:

| Message | Minimum Contract |
| --- | --- |
| **AUTH(token, clientInstanceId)** | Server verifies token, returns `AUTH_OK(sessionId)` or `AUTH_DENIED(reason)` |
| **RESUME(ticket, ackedOffsets)** | Server checks TTL, principal, tenant, generation; returns `RESUME_OK` or `RESUME_REJECTED` |
| **SUBSCRIBE(topic, afterOffset, requestId)** | Server checks permissions, attaches stream; returns `SUB_OK` or `SUB_DENIED` |
| **EVENT(topic, offset, eventId, payload)** | Carries ID/offset sufficient to detect duplicates and determine ordering |
| **ACK(topic, offset)** | Client confirms processed milestone per agreement |
| **SYNC_COMPLETE(watermarks)** | Server announces the replay/snapshot milestone reached on each stream |
| **PING/PONG** | Detects unresponsive transport; does not replace AUTH or SYNC |

A business ACK differs from a `ChannelFuture` completing after `writeAndFlush()`. A write future reports Netty write status; it **does not prove** the server processed AUTH or applied SUBSCRIBE. The client transitions state only upon receiving the matching protocol response and request ID belonging to the current generation.

**SUBSCRIBE must be idempotent** or have clear replacement rules: retrying after a lost `SUB_OK` must not create two logical subscribers for one request. The server can deduplicate using `requestId` bound to principal/topic/generation.

Example post-recovery snapshot:

~~~json
{
  "generation": 18,
  "desiredTopics": ["orders", "billing"],
  "confirmedTopics": ["orders", "billing"],
  "lastCommittedOffsets": {"orders": 184, "billing": 92},
  "replayWatermarks": {"orders": 201, "billing": 98},
  "ready": true
}
~~~

This JSON is illustrative; `ready` is true only if the client actually caught up to the respective watermarks as defined by the system.

## 6. Which State Must Live Outside `Channel`?

~~~text
ConnectionState (per Channel / per generation)
  phase
  inFlightAuth
  pendingSubscribeAcks
  handshakeDeadlines
  activeChannel

SessionSnapshot (outside Channel; can be durably stored)
  principalOrTenantKey
  desiredTopics
  lastDurablyCommittedOffsetByTopic
  resumeTicket + expiry
  schemaVersion

ServerSessionState (session store with TTL)
  authenticatedIdentity
  sessionId, activeGeneration, currentOwner
  subscriptionMetadata
  replayCursor
  revoked / expired
~~~

A client recovering only from TCP resets may keep `SessionSnapshot` in RAM, whereas surviving a full process crash requires durably storing topics and cursors. Multi-node servers generally need a shared store/broker or an owner/affinity strategy with failover. Sticky sessions reduce state-migration overhead, but cannot resolve crashes when the old node vanishes.

**The cursor must reflect committed work.** Safe workflow:

1. Receive EVENT with `eventId` and `offset`.
2. Process idempotently or write via transaction/unique key to avoid duplicating side effects.
3. Commit business changes alongside a reliable checkpoint.
4. Only after commit succeeds, emit ACK and update the durable cursor.

If you ACK immediately upon decoding the frame and crash before processing, reconnecting skips an unapplied event. Conversely, if you commit and the ACK drops on the network, the server may replay the old event: the client must tolerate duplicate delivery. Cursors + replay usually implement **at-least-once**, not automatic end-to-end exactly-once.

If events span multiple topics/partitions, manage offsets **per stream**; a single global counter can miss out-of-order data. When workers process in parallel, never ACK past a **gap**: if offsets 101 and 103 committed while 102 is still pending, continuous progress can only be reported up to 101.

## 7. Handling TLS → AUTH → RESUME → SUBSCRIBE in Netty

The handler below illustrates client-side orchestration. Types **ServerFrame, Auth, AuthOk, Resume, ResumeOk, ResumeRejected, Subscribe, SubOk, SyncDone, AuthDenied, SubDenied, EventData** are application-defined protocol DTOs with pipeline codecs. **Snapshot** is loaded before creating the Channel; **CredentialProvider** supplies tokens asynchronously; **Lifecycle** manages generation, retries, and business state transitions. This is a lifecycle skeleton, not a standalone runnable server.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import java.util.HashSet;
import java.util.Set;

public final class RestoreHandler
        extends SimpleChannelInboundHandler<ServerFrame> {

    private enum Phase {
        WAIT_TLS, AUTH, RESUME, SUBSCRIBE, WAIT_SYNC,
        READY, RESYNC_REQUIRED, CLOSED
    }

    private final long generation;
    private final Snapshot snapshot;
    private final CredentialProvider credentials;
    private final Lifecycle lifecycle;
    private final Set<String> pendingTopics = new HashSet<>();
    private Phase phase = Phase.WAIT_TLS;

    public RestoreHandler(long generation, Snapshot snapshot,
            CredentialProvider credentials, Lifecycle lifecycle) {
        this.generation = generation;
        this.snapshot = snapshot;
        this.credentials = credentials;
        this.lifecycle = lifecycle;
    }

    private boolean current(ChannelHandlerContext ctx) {
        return ctx.channel().isActive()
            && lifecycle.isCurrent(generation, ctx.channel());
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SslHandler ssl = ctx.pipeline().get(SslHandler.class);
        if (ssl == null) {
            lifecycle.onSecurityFailure("TLS required");
            ctx.close();
            return;
        }
        ssl.handshakeFuture().addListener(future -> {
            if (!current(ctx)) return;
            if (!future.isSuccess()) {
                lifecycle.onHandshakeFailure(future.cause());
                ctx.close();
                return;
            }
            phase = Phase.AUTH;
            credentials.accessTokenAsync().whenComplete((token, error) -> {
                // Completion may run off the EventLoop.
                try {
                    ctx.channel().eventLoop().execute(() -> {
                        if (!current(ctx) || phase != Phase.AUTH) return;
                        if (error != null || token == null) {
                            lifecycle.onCredentialRequired();
                            ctx.close();
                        } else {
                            ctx.writeAndFlush(new Auth(token));
                        }
                    });
                } catch (java.util.concurrent.RejectedExecutionException ignored) {
                    // EventLoop shutdown: coordinator handles cleanup.
                }
            });
        });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ServerFrame msg) {
        if (!current(ctx)) return;

        if (phase == Phase.AUTH && msg instanceof AuthOk) {
            phase = Phase.RESUME;
            ctx.writeAndFlush(new Resume(
                snapshot.resumeTicket(), snapshot.committedOffsets()));
            return;
        }
        if (msg instanceof AuthDenied) {
            phase = Phase.CLOSED;
            lifecycle.onCredentialRequired();
            ctx.close();
            return;
        }
        if (phase == Phase.RESUME && msg instanceof ResumeOk) {
            ResumeOk ok = (ResumeOk) msg;
            // Ticket persisted via secret protection, avoiding synchronous
            // disk I/O on EventLoop and avoiding overwrites from old attempts.
            lifecycle.onResumeTicket(generation, ok.newTicket());
            pendingTopics.clear();
            pendingTopics.addAll(snapshot.desiredTopics());
            phase = Phase.SUBSCRIBE;
            for (String topic : pendingTopics) {
                long cursor = snapshot.committedOffsets()
                    .getOrDefault(topic, -1L);
                ctx.writeAndFlush(new Subscribe(topic, cursor));
            }
            if (pendingTopics.isEmpty()) phase = Phase.WAIT_SYNC;
            return;
        }
        if (phase == Phase.RESUME && msg instanceof ResumeRejected) {
            phase = Phase.RESYNC_REQUIRED;
            lifecycle.onFullResyncRequired(generation);
            ctx.close();
            return;
        }
        if (phase == Phase.SUBSCRIBE && msg instanceof SubOk) {
            String topic = ((SubOk) msg).topic();
            if (!pendingTopics.remove(topic)) {
                lifecycle.onProtocolViolation("Unexpected SUB_OK");
                ctx.close();
                return;
            }
            if (pendingTopics.isEmpty()) phase = Phase.WAIT_SYNC;
            return;
        }
        if (phase == Phase.WAIT_SYNC && msg instanceof SyncDone) {
            // Production: verify watermarks and checkpoints before READY.
            phase = Phase.READY;
            lifecycle.onReady(generation, ctx.channel());
            return;
        }
        if (msg instanceof SubDenied) {
            lifecycle.onSubscriptionDenied(generation,
                ((SubDenied) msg).topic());
            ctx.close();
            return;
        }
        if (phase == Phase.READY && msg instanceof EventData) {
            // Offload blocking work, commit before sending ACK.
            lifecycle.onEvent(generation, (EventData) msg);
            return;
        }
        lifecycle.onProtocolViolation("Unexpected frame in " + phase);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        phase = Phase.CLOSED;
        lifecycle.onDisconnected(generation, ctx.channel());
        ctx.fireChannelInactive();
    }
}
~~~

**Assumptions** of the skeleton: the server emits `SyncDone` only after valid `SUB_OK` responses and completing catch-up to the watermark; `SUBSCRIBE` is idempotent; all handler state is accessed strictly on the EventLoop; codecs already validate frame sizes and structure. The `ResumeRejected` branch hands off to the coordinator to build a fresh snapshot and decide whether to retry; blindly reconnecting with the stale ticket causes an infinite loop.

Production requires adding per-phase deadlines for AUTH/RESUME/SUB, write failure listeners, real watermark checks, handling replayed events arriving during `RESTORING`, managing tasks/credential futures during shutdown, and policies for optional subscriptions. If data arrives before `SyncDone`, the handler needs a bounded buffer or catch-up processor rather than treating it as a malformed frame. Never allow any blocking operation on the EventLoop—especially `Future.get()`, `join()`, synchronous JDBC, or `Thread.sleep()`.

### 7.1. Why Must Generation Be Checked?

Each new connection receives a monotonically increasing **generation**: 7, 8, 9... Once generation 8 becomes the current owner, an AUTH callback, timeout, token refresh, or worker result from generation 7 must never:

- Mark session 8 as READY;
- Overwrite the new resume ticket/cursor with stale data;
- Re-subscribe topics or send ACKs on the current Channel;
- Close Channel 8 due to a failure on Channel 7.

The handler checks `lifecycle.isCurrent(generation, channel)` before accepting callbacks. On multi-Channel servers across multiple EventLoops, generation/ownership must be controlled via **CAS or fencing in the session store**, not via unsynchronized mutable fields.

### 7.2. Keeping Callbacks and TLS Boundaries Clean

Never send credentials immediately in `channelActive()` before the TLS handshake completes. Place `SslHandler` properly in the pipeline, enable trust/hostname verification, and wait on `handshakeFuture()` before starting AUTH. The EventLoop manages Channel state; token providers may run on a dedicated executor and dispatch results via `eventLoop.execute(...)`. Across every async boundary, recheck that the Channel is still active and generation is still current.

`writeAndFlush()` returns a `ChannelFuture` representing the write process, not a business ACK. Attach listeners for write failures and enforce deadlines awaiting `AUTH_OK`, `RESUME_OK`, and `SUB_OK`. When the server rejects credentials, the coordinator must distinguish that from a network disconnect so it does not keep retrying forever with bad credentials.

## 8. The Server Must Re-Verify Identity, Session, and Every Subscription

Server flow after TLS handshake:

1. **AUTH:** verify token, tenant, expiry, revocation, and auth policy; if blocking DB/HTTP calls are required, offload to a bounded executor instead of stalling the EventLoop.
2. **Bind identity:** attach the verified principal to per-Channel state (e.g., `Channel` `AttributeKey`). Never trust client-declared `userId`/`tenantId` directly.
3. **RESUME:** verify ticket validity, non-revocation, binding to the right principal/tenant/client/protocol, and generation/ownership. Rotate tickets on success per policy.
4. **Fencing:** atomically elect the current session owner. Requests or callbacks from an old owner become invalid, even if tasks are still running in workers.
5. **SUBSCRIBE:** authorize **each topic** against current permissions. Idempotency or replacement prevents duplicate subscriptions if ACKs drop.
6. **Replay/Full Sync:** stream data from the verified cursor; if the cursor falls outside replay retention, return an explicit gap/resync status.
7. **SYNC_COMPLETE:** emit once the server satisfies the protocol's watermark guarantee, not merely after enqueuing data into the outbound buffer.

A valid resume ticket **does not mean** old subscriptions remain authorized. Permissions may have been revoked while disconnected. Topics that lost authorization must return `SUB_DENIED` or appear in a clear partial-restore list; never stream sensitive data using stale authorization.

A classic race: an old auth callback finishes after the client disconnects and opens a new Channel. Capture specific references to the Channel and epoch at submission time:

~~~java
Channel target = ctx.channel();
long attemptedEpoch = sessionEpoch;
authVerifier.verifyAsync(token).whenComplete((identity, error) -> {
    try {
        target.eventLoop().execute(() -> {
            if (!target.isActive()) return;
            if (!sessionStore.isCurrent(attemptedEpoch, target)) return;
            if (error != null) {
                rejectAuthentication(ctx);
            } else {
                bindVerifiedIdentity(ctx, identity);
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException ignored) {
        // Shutdown: cleanup per server lifecycle.
    }
});
~~~

Method names in the snippet represent application components; `sessionStore` must ensure synchronization when resolving owners across multiple EventLoops and nodes. A closed old Channel does not guarantee all of its async tasks have finished.

## 9. Replay, Snapshots, and Ensuring Zero Event Loss

| Mechanism | Suitable When | Limitations |
| --- | --- | --- |
| **Offset replay** | Broker retains history per topic/partition | Must check retention, gaps, duplicates, checkpoints |
| **Snapshot + event stream** | Latest state needed plus continuous updates | Requires a consistent watermark between snapshot and stream |
| **Full refresh** | Only current state matters, not intermediate events | Unsuitable when every event drives business side effects |

When combining snapshots with streams, the server needs a watermark **W** consistently aligned with the snapshot:

1. Create/load a snapshot reflecting state up to W.
2. Client applies the snapshot and records checkpoint W per procedure.
3. Subscribe to the stream **after W** or buffer events while the snapshot loads.
4. Discard events already included in the snapshot; apply events after W in order.
5. Report synced only upon catching up to the announced watermark.

If database snapshots lack a consistent tie to the event store, a **gap between snapshot and subscription** can emerge. Reliable snapshot/cursor primitives or reconciliation/full-sync procedures are needed; wall-clock timestamps alone cannot reliably guess offsets.

Even though Netty preserves callback order on one Channel, tasks offloaded to thread pools can complete out of order. Committing offset 103 before 102 does not permit ACKing up to 103 if the server treats ACKs as a contiguous milestone. Track committed gaps per topic, update checkpoints post-transaction, and replay `eventId` idempotently.

## 10. Backoff, Backpressure, and Overload During Mass Recovery

When a server restarts or a regional network outage clears, tens of thousands of clients reconnecting simultaneously can trigger a **reconnect storm**: auth services, session stores, and brokers get hammered at once.

A common policy:

~~~text
baseDelay = 500 ms
capDelay  = 30 s
maxDelay(attempt) = min(capDelay, baseDelay * 2^attempt)
retryDelay = random(0, maxDelay(attempt))  // full jitter
~~~

This formula is illustrative; real code must prevent multiplication overflow. Use an active `EventLoopGroup` scheduler to schedule retries, never `Thread.sleep()` on the EventLoop. Each logical client has **one retry timer and one active connection attempt**, with a generation to invalidate old timers. On logout/stop, cancel the timer and stop retrying. Reset backoff counters only after staying stably READY for long enough.

Recovery also strains the application layer:

- Cap concurrent pending `AUTH/RESUME/SUB` operations, with per-step timeouts and an overall deadline.
- Do not queue replay unboundedly; limit unACKed events and pending write bytes.
- Monitor `Channel.isWritable()` and outbound buffer watermarks; throttle replay speed if the client reads slowly.
- Protect against subscribe floods and apply rate limits by principal/IP/tenant as appropriate.
- If replay history is gone, return a gap/resync code instead of silently streaming from "now".
- Never let `CallerRunsPolicy` push blocking tasks from a full executor back onto the EventLoop.

Key metrics: disconnect-to-READY time, AUTH/RESUME success rate, full resync count, denied subscriptions, replay lag, gaps and duplicates, pending retries, per-topic backlog, `channelInactive` count, and EventLoop lag. Measure "TCP connected" separately from "business ready" to observe true recovery latency.

## 11. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| UI shows online yet no data arrives | Treating `channelActive()` alone as READY | Wait for AUTH + SUB ACK + SYNC_COMPLETE |
| Endless reconnects with the same bad token | Not classifying `AUTH_DENIED` | Controlled refresh or prompt re-login |
| Events missed after 20-second disconnect | Subscribing from current offset | Replay from durable cursor or full resync |
| An EVENT triggers side effects twice | Lost ACK causes server replay | Dedupe/idempotency via `eventId` |
| Old session overwrites new session ticket | Late callback ignores generation | Fence by Channel + generation |
| Auth service flooded after deployment | All clients retry immediately | Exponential backoff + jitter + admission control |
| User with revoked permissions still receives topic | Resume trusts stale permissions | Re-authorize on every SUBSCRIBE |
| READY emitted while events remain uncommitted | Trusting `SYNC_COMPLETE` frame alone | Verify watermarks and committed cursors |
| `ByteBuf` refcount errors | Reusing old Channel payloads/decoders, missing retain/release | Copy to owned DTOs; fresh pipeline, proper refcounting |
| ACK skips a gap in the stream | Workers commit out of order | Checkpoint contiguous offset segments per partition |

## 12. Testing with `EmbeddedChannel` and Real Integration

**EmbeddedChannel** works well for testing handlers/state machines with fake codecs, fake credential providers, controlled event executors, and fake session stores. Real TLS/hostname verification and actual reconnects still require integration tests on real transports; `EmbeddedChannel` alone cannot substitute for real socket/TLS conditions.

Essential test cases:

1. **Strict ordering:** never send AUTH before TLS; never RESUME before `AUTH_OK`; never SUBSCRIBE before `RESUME_OK`; never READY before all ACKs and catch-up finish.
2. **Expired token:** receive `AUTH_DENIED`, do not spam reconnects with the old token, emit reauth-required signal.
3. **Expired ticket:** `RESUME_REJECTED` triggers full sync; old ticket is not reused.
4. **Two topics:** second topic's `SUB_OK` arrives late; not READY yet; `SUB_DENIED` is never treated as success.
5. **Duplicate event:** commit offset 10 then receive 10 and 11 again; offset 10 causes no duplicate side effect.
6. **Out-of-order workers:** offset 21 commits before 20; checkpoint does not jump past 20.
7. **Late old Channel:** generation 7 callback arrives after generation 8 is active; does not mark new session READY or overwrite the new ticket.
8. **Disconnect during replay:** clean up promises, timers, buffers, `ByteBuf`; reconnect from the right checkpoint.
9. **Permission change:** previously allowed topic now returns `SUB_DENIED`; no further sensitive data emitted.
10. **Reconnect storm:** simulate many logical clients and verify attempt limits, jitter, queues, and retry timers.

Avoid tests relying purely on `Thread.sleep()`. Use fake clocks, controllable Promises/Futures, and assert outbound messages/state transitions at deterministic checkpoints. For production systems, add load tests to verify the session store and broker under simultaneous recovery load.

### Scenario Exercise

Build a Netty client receiving updates from two topics, **inventory/warehouse-A** and **inventory/warehouse-B**, each with an independent cursor. The client writes to a database via an executor before sending ACKs. Connectivity drops for 15 seconds while the token expires and the server fails over to another node. Upon reconnecting, the client must fetch a fresh token off the EventLoop, run AUTH, RESUME, SUBSCRIBE, and catch-up; if the broker purged history, download a consistent snapshot. Meanwhile, one `SUB_OK` arrives late, one event is replayed twice, and an old Channel callback finishes.

**Passing criteria:** never report READY before both topics reach their watermarks; never ACK past committed data; no duplicate side effects; old callbacks do not affect the new Channel; no leaked tokens, `ByteBuf`, or timers; finite retries and explicit shutdown policy.

## 13. Implementation Checklist

- Does every new connection get a fresh pipeline/decoder and valid TLS before sending credentials?
- Are `CONNECTED`, `AUTHENTICATED`, `RESTORING`, `READY`, `DEGRADED`, and `REAUTH_REQUIRED` separated?
- Do resume tickets have TTLs, principal/tenant bindings, generations, and revocation?
- Is each subscription confirmed via ACK, with idempotency and fresh authorization?
- Do cursors advance only after durable commit, per topic/partition?
- Are replay, gap detection, and full resync supported when history is lost?
- Are all callbacks/timers fenced by Channel and generation?
- Are backoff + jitter, per-phase timeouts, backpressure, and queue bounds implemented?
- Do logs/traces carry correlation IDs without leaking credentials?
- Have network drops, auth errors, expired tickets, permission changes, duplicate events, out-of-order commits, reconnect storms, and shutdown been tested?

A properly recovering Netty client/server guarantees that **the new connection holds a valid identity, required subscriptions are confirmed, and data has caught up to the sync milestone**. Keeping business sessions separate from Channels, managing reliable checkpoints, and using generations to isolate stale callbacks form the foundation to achieve this.
