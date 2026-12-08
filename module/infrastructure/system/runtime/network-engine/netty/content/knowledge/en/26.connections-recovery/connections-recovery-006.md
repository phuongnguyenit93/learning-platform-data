# Distinguishing Connection Retries from Business Request Retries

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, clients/servers use Netty to transfer data asynchronously via `Channel`, `EventLoop`, and pipeline handlers. When the network is flaky, two distinct actions are easily lumped together as "retry": **reconnecting to restore the transport path** and **resending a request to achieve a business outcome**. They operate on different state, carry different safety conditions, and must be designed as two independent policies.

For example, a client sends an **order creation** request over TCP. After `writeAndFlush()` reports success, the connection closes before the client receives a response. Reconnecting gives the client a new `Channel`; that action **does not prove** whether the previous order was created or not. Resending the request could create two orders if the server lacks deduplication.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish connection state (transport) from operation execution state (business operation).
- Decide when to only reconnect, when to retry a request, and when to query status or escalate to manual handling.
- Design asynchronous reconnects using `EventLoop.schedule(...)`, backoff limits, and jitter; avoid launching multiple concurrent connects.
- Apply `requestId`, idempotency keys, deadlines, and deduplication result storage for safe business retries.
- Test disconnect, timeout, slow response, backpressure, and shutdown scenarios in Netty systems.

## 2. Two Layers with Different Responsibilities

| Aspect | Connection Retry (Reconnect) | Business Request Retry (Request Retry) |
| --- | --- | --- |
| Goal | Regain a usable transport channel | Obtain the result for a logical operation |
| Subject | `Bootstrap.connect(...)`, `Channel`, TLS/session setup | Business command and request identifier |
| Trigger signal | Connect failure, `closeFuture` completion, channel disconnect | Response timeout, transient error, retryable error code |
| Success condition | Channel connected **and** required readiness steps completed | Receipt/response confirming business outcome |
| State to maintain | Target address, failed attempts, current channel, timer | `requestId`, payload, deadline, attempt count, reply state |
| Primary risk | Continuous connect loop, connection storm, resource exhaustion | Duplicate execution, double billing, double writes |
| Protection mechanism | Single-flight connect, exponential backoff + jitter, resource limits | Idempotency/deduplication, error classification, retry budget, deadline |
| Meaning on success | Ready to exchange new messages | Logical operation reached a confirmed outcome |

**Core rule:** `ChannelFuture` success on `connect` means the transport connection was established. `ChannelFuture` success from `writeAndFlush` only tells you Netty completed the outbound write according to pipeline/transport semantics; it **does not mean** the server processed and committed the business command.

If the protocol requires TLS, authentication, session negotiation, or subscription registration, distinguish:

1. **TCP_CONNECTED:** connect succeeded, but protocol initialization remains.
2. **APP_READY:** TLS handshake, authentication, and mandatory steps finished; business traffic is now allowed.
3. **BUSINESS_CONFIRMED:** business response/ACK matching `requestId` was received, or status was queried and outcome verified.

You can have `APP_READY` without any `BUSINESS_CONFIRMED` yet. Losing `APP_READY` does not automatically alter business outcomes already committed on the server.

## 3. Why Disconnection Does Not Tell You Whether a Command Ran

Look at the event sequence below. The exact same "timeout" symptom on the client can correspond to two different histories: the server never received the command, or the server committed it and the response was lost.

~~~mermaid
sequenceDiagram
    participant C as Netty client
    participant N as Network / Channel
    participant S as Business server
    C->>N: Request(id=R42, create order)
    N->>S: Deliver request R42
    S->>S: Check idempotency, commit order
    S-->>N: Response(R42, created)
    Note over N,C: Network drops before response reaches client
    N--xC: Channel closed / request timeout
    C->>N: Reconnect (new Channel)
    Note over C: Outcome of R42 is still UNKNOWN
    C->>S: Retry R42 if safety guarantees exist
    S-->>C: Return stored result of R42
~~~

Distinguish three frequently confused concepts:

- **Write succeeded:** Netty completed the outbound write's `ChannelPromise`. That does not confirm application processing at the peer.
- **Sent without ACK:** the command is in an **ambiguous outcome** state. Never deduce "it did not run."
- **Business ACK:** the server confirms the command per the specific protocol and contract. An ACK meaning "enqueued" still differs from an ACK meaning "committed"; know the exact confirmation level.

For operations with side effects, an "unknown" state typically requires **querying status by request ID** or **retrying with a server-enforced idempotency key**. If the server supports neither, resending cannot be assumed safe.

## 4. Reconnect Policy at the Netty Layer

A client can manage states: `DISCONNECTED → CONNECTING → INITIALIZING → READY → DISCONNECTED`; plus `STOPPED` when the application intentionally stops. Backoff is a waiting interval when transitioning from a failure or closed connection to the next `CONNECTING` attempt.

### 4.1. Operational Rules

1. At any moment, each logical destination has **at most one** active connect or pending reconnect schedule (single-flight). `channelInactive`, `closeFuture`, and connect errors can all report the same failure; pick one coordination point to avoid scheduling duplicates.
2. Use **exponential backoff with jitter**. For example, max wait 30 seconds, base 1 second: `cap = min(30s, 1s × 2^(n-1))` and pick random `delay ∈ [0, cap]`. Reset the failure counter only after reaching stable `READY`.
3. Use `EventLoop.schedule(...)` or a non-blocking scheduler; **never** call `Thread.sleep()`, `Future.sync()`, or perform blocking I/O inside the EventLoop.
4. Configure `ChannelOption.CONNECT_TIMEOUT_MILLIS` so a single connect does not hang too long; connect timeout is **distinct** from business response timeout.
5. A new channel needs pipeline handlers, codecs, TLS, authentication, and session setup per application contract. Emit `READY` only after completion.
6. On intentional stop, cancel timers, prevent further connects, close the channel, and release `EventLoopGroup` per application lifecycle. Avoid infinite retries while the service is shutting down.
7. Bound connections, buffers, and pending messages. Prolonged network outages must not cause queues to grow without limit.

### 4.2. Asynchronous Reconnect Coordination Pattern

The Java/Netty example below focuses on the **connection layer**. `Bootstrap` must already be configured with `group(...)`, `channel(...)`, `handler(...)`, and connect timeout. All mutable state lives on one `controlLoop`. In this example, `markReady(...)` is called by the handler once TLS/auth/session setup completes; TCP connect success alone is not treated as application readiness.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoop;
import java.net.SocketAddress;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class ReconnectingTransport {
    private final Bootstrap bootstrap;    // Pre-configured group/channel/handler
    private final EventLoop controlLoop;   // Same event loop group as Bootstrap
    private final SocketAddress remote;
    private ScheduledFuture<?> timer;
    private Channel current;
    private boolean connecting;
    private boolean stopped;
    private int failures;

    public ReconnectingTransport(
            Bootstrap bootstrap, EventLoop controlLoop, SocketAddress remote) {
        this.bootstrap = bootstrap;
        this.controlLoop = controlLoop;
        this.remote = remote;
    }

    public void start() {
        controlLoop.execute(() -> scheduleConnect(0));
    }

    private void scheduleConnect(long delayMs) {
        // Variables below are read/written only on controlLoop.
        if (stopped || connecting || current != null || timer != null) return;
        timer = controlLoop.schedule(() -> {
            timer = null;
            if (stopped || connecting || current != null) return;
            connecting = true;

            bootstrap.connect(remote).addListener((ChannelFuture f) ->
                controlLoop.execute(() -> {
                    connecting = false;
                    if (stopped) {
                        if (f.isSuccess()) f.channel().close();
                        return;
                    }
                    if (!f.isSuccess()) {
                        failures++;
                        scheduleConnect(backoffMillis(failures));
                        return;
                    }

                    current = f.channel(); // TCP connected; NOT yet APP_READY
                    Channel opened = current;
                    opened.closeFuture().addListener(ignored ->
                        controlLoop.execute(() -> {
                            if (current != opened) return;
                            current = null;
                            failures++;
                            scheduleConnect(backoffMillis(failures));
                        }));
                }));
        }, delayMs, TimeUnit.MILLISECONDS);
    }

    // Handler calls this once TLS, auth, and session init succeed.
    public void markReady(Channel readyChannel) {
        controlLoop.execute(() -> {
            if (!stopped && current == readyChannel && readyChannel.isActive()) {
                failures = 0;
                // Emit APP_READY signal to request manager layer here.
            }
        });
    }

    private static long backoffMillis(int failures) {
        int exponent = Math.min(Math.max(failures - 1, 0), 5);
        long capMs = Math.min(30_000L, 1_000L << exponent);
        return ThreadLocalRandom.current().nextLong(capMs + 1);
    }

    public void stop() {
        controlLoop.execute(() -> {
            stopped = true;
            if (timer != null) {
                timer.cancel(false);
                timer = null;
            }
            if (current != null) current.close();
        });
    }
}
~~~

This snippet illustrates how to **serialize** coordination and single-shot scheduling; real applications need extra policies for permanent TLS/auth errors, session initialization deadlines, `EventLoopGroup` lifecycle management, and signaling `APP_READY` to the request manager. If handshake or auth fails, the handler must handle it and close the channel, or report a non-retryable error (such as an invalid certificate). Never treat every TLS error or bad credential as a transient network error.

**Do not use reconnect to replay a command queue blindly.** You may keep an outbound queue waiting for connection readiness, but it must have bounded item count, total bytes, and deadlines. For requests already sent over an old channel, deciding whether to resend belongs to the business policy below.

## 5. Business Request Retry Policy

The unit of retry is **one logical operation**, with a stable identifier across attempts: `requestId = R42`, along with the same business intent and payload. Each network send may carry `attempt = 1, 2, 3`, yet must still link to the same `requestId`.

### 5.1. Classify Errors Before Retrying

| Situation | What Should Be Done? | Reason |
| --- | --- | --- |
| TCP not yet connected | Reconnect per policy; new requests wait boundedly or fail fast | No transport path yet; cannot assume any request ran |
| Channel lost after send, no business ACK | Mark outcome **unknown**; query status or safely retry with idempotency key | Server may have committed |
| Server reports overload/temporary unavailability (e.g., HTTP 429, 503) | Retry with backoff and deadline; honor `Retry-After` if present | Likely to recover after waiting |
| Validation error, malformed payload, unmet business condition | Return error to caller, fix data before retrying | Resending the same data will usually keep failing |
| Permanent credential/certificate/authorization error | Fix configuration or run valid credential refresh flow | Repeatedly reconnecting will not fix root cause |
| Business conflict code (e.g., 409) | Follow API contract: read state, reconcile, or reject | Cannot assume every conflict is transient |
| Caller cancelled or deadline exceeded | Stop retry schedule, release state and pending promise | Late results may no longer be useful |

HTTP codes are merely **classification examples**. If the application uses a custom binary protocol over TCP/UDP, define equivalent error codes, ACKs, and retry contracts directly in the protocol.

### 5.2. Distinguish Three Operation Safety Levels

- **Side-effect-free reads:** generally safe to retry, provided the contract allows it and the caller accepts data consistency semantics.
- **Idempotent operations:** calling multiple times with the same intent yields the same desired effect, e.g., setting a config flag to `enabled=true`. Check preconditions and versions under concurrent updates.
- **Non-idempotent operations:** e.g., "add 100", "create new order", or "debit funds". Retry automatically only if the server supports reliable **idempotency keys/deduplication**, or has a strong status-checking mechanism.

For a non-idempotent operation, the **same `requestId`** is safe only when the **server genuinely binds `requestId` to execute-once semantics**. The client attaching an ID that the server ignores provides no deduplication guarantee.

### 5.3. Designing a Business Retry Engine

At a minimum, a business retry engine should store:

- `requestId`, operation type, payload/payload hash, and replay policy.
- Overall `deadline` for the operation, not just per-attempt timeout; finite `maxAttempts`.
- Last error code, attempt count, backoff/jitter, and state `PENDING / SUCCEEDED / FAILED / UNKNOWN / CANCELLED`.
- `requestId → promise/callback` to correlate inbound replies by ID; late replies must be recognized rather than completing a different request.
- Policy when `APP_READY` is absent: fail fast or wait in a queue with bounded capacity and deadline.

The example below is **pseudocode for the business layer**; `sendOnce` is an async function that must send the request over an `APP_READY` channel. `isRetrySafe` depends on the API/server contract and must never be inferred solely from having a new connection.

~~~text
execute(command):
    requestId = command.requestId      # Kept identical across attempts
    deadline  = now + overallTimeout
    attempt   = 1

    sendAttempt():
        if cancelled or now >= deadline:
            finishWithTimeoutOrUnknown()
            return
        if not appReady:
            waitBoundedUntilReadyOrFail() # never wait unboundedly
            return

        sendOnce(command, requestId).whenComplete(reply, error):
            if reply confirms committed:
                completeSuccess(reply)
                return
            if non-retryable error:
                completeFailure(error/reply)
                return
            if not isRetrySafe(command, serverContract):
                finishAsUnknownIfOutcomeAmbiguous()
                return
            if attempt >= maxAttempts:
                finishWithLastResultOrUnknown()
                return

            attempt = attempt + 1
            delay = backoffWithJitter(attempt, reply.retryAfter)
            if now + delay >= deadline:
                finishWithTimeoutOrUnknown()
            else:
                eventLoop.schedule(sendAttempt, delay)

    sendAttempt()
~~~

Note: `whenComplete` may run on the thread that completes the future. When it updates counters, request maps, or timers owned by the EventLoop, dispatch the work via `eventLoop.execute(...)` to maintain strict serialization. Waiting for channel readiness must also be non-blocking; strictly avoid `sync()`, `await()`, or `sleep()` in handlers.

**Bound retries by an overall budget.** For example, a 5-second deadline, max 3 sends, each attempt capped at the remaining time. After the deadline, a request may end in `UNKNOWN` if the outcome is ambiguous; do not report "not executed" merely because the client timed out. Retry storms from many clients can overload a server further, so apply jitter, circuit breakers, or service-level concurrency caps as needed.

## 6. Making Business Retries Safe: Idempotency and Status Lookup

For a "pay order" operation, a protocol might specify:

~~~text
Request:
  requestId: "pay-order-9384-v1"
  operation: "capture-payment"
  orderId: "9384"
  amount: 125000
  currency: "VND"

Response:
  requestId: "pay-order-9384-v1"
  result: "COMMITTED"
  transactionId: "txn-20481"
~~~

The client keeps the same `requestId` and logical content across retries. The server processes atomically using a deduplication key scoped to the right tenant/customer/operation type:

1. Look up record `(tenant, requestId)` in a store with a unique constraint.
2. If already completed and the payload matches, return the **stored result** without repeating side effects.
3. If the same key has a different payload, return a conflict error; never reuse one key for a different operation.
4. If this is the first time, claim execution atomically, run the operation, and store state/result consistently.
5. If still `IN_PROGRESS`, clearly define whether to wait, return "in progress," or query later; do not execute a second time concurrently.

**Transaction boundaries are critical.** If the business operation and dedup record live in the same database, a transaction and unique constraint can bind them together. If side effects occur in an external system (such as a payment gateway), propagate the idempotency key down to that system or use an outbox/inbox pattern and appropriate reconciliation; storing keys only in memory or Redis without coordinating side effects can still duplicate actions after a crash.

Establish a **key retention/TTL policy longer** than the client's full retry and reconciliation window, including prolonged offline periods. Once TTL expires and the record is purged, an old request could be treated as new and re-executed. For money, orders, permissions, or high-impact actions, design longer retention and business keys, possibly preserving audit records long-term. TTL is not an absolute safety guarantee if clients can send unexpectedly late retries.

Common delivery terms:

| Term | Practical Meaning |
| --- | --- |
| **At-most-once** | Does not proactively resend on ambiguous outcomes; operations may be lost or have unknown outcomes |
| **At-least-once** | Resends until confirmed or budget exhausted; operations may be received multiple times |
| **Effectively-once** | Allows duplicate deliveries while the server deduplicates so observable side effects happen only once within the guaranteed scope |
| **Exactly-once end-to-end** | Requires very strong transactional/coordination guarantees; does not arise automatically from TCP, Netty, reconnect, or a requestId |

In many real systems, **at-least-once delivery + idempotent processing** is the right combination, though the deduplication scope and retention duration must be documented in the API contract.

## 7. How Reconnecting and Business Retries Coordinate

The two layers communicate via a readiness signal without sharing authority over request resending:

~~~mermaid
flowchart TD
    A[Channel closed / Connect failed] --> B[Transport: schedule reconnect]
    B --> C{TCP, TLS, auth ready?}
    C -->|No| B
    C -->|Yes| D[Emit APP_READY]
    D --> E[Request manager inspects pending]
    E --> F{Old request outcome known?}
    F -->|Confirmed success| G[Complete, do not resend]
    F -->|Non-retryable error| H[Return error]
    F -->|Unknown| I{Safe replay guarantee exists?}
    I -->|No| J[Query status / handle UNKNOWN]
    I -->|Yes| K{Deadline and retry budget left?}
    K -->|No| J
    K -->|Yes| L[Resend with same requestId]
    L --> M[Match ACK by requestId]
~~~

A clean separation of responsibilities:

- **Transport manager:** creates/closes channels, reconnects, handles TLS/auth, emits `APP_READY`, manages `STOPPED` state. Never replays business payloads itself.
- **Request manager:** allocates and tracks `requestId`, timeouts, correlation, attempt counts, cancellation, and `retry/UNKNOWN` decisions. Sends only over a ready channel.
- **Server business handler:** authenticates requests, enforces idempotency, stores results/receipts, returns unambiguous ACKs.
- **Observability:** logs and records metrics for both layers under separate names to tell connection problems apart from business processing issues.

If using a queue while disconnected, distinguish **requests never sent** from **requests written but unconfirmed**. The former can be sent once `APP_READY` fires, while the latter must pass through the ambiguous-outcome policy; you cannot simply "flush all pending items" onto a new channel.

## 8. Common Netty Traps

**1. Retrying inside `channelInactive()` for all pending requests.** This event only reports transport closure; requests may have already committed on the server. Proper approach: emit a disconnect signal and let the request manager evaluate replay safety and each request's state.

**2. Using `writeAndFlush().addListener(...)` as a business ACK.** That listener only tracks the write future. For request–response protocols, an inbound handler must decode `requestId` and the result to complete the logical promise. A request timeout does not prove the server failed to execute the operation.

**3. Calling `Bootstrap.connect(...)` from multiple disconnect callbacks.** Connect errors, `channelInactive`, and `closeFuture` can fire together. Coordinate through a single-flight state machine, rely on one trusted lifecycle hook, and prevent duplicate timers.

**4. `Thread.sleep` or `while`-loop retries on the EventLoop.** This blocks all other channels sharing that event loop, increases latency, and triggers cascading timeouts. Use `schedule(...)` and async callbacks.

**5. Unbounded command buffering while offline.** Long outages inflate heap/direct memory; for `ByteBuf`, respect reference counting and release by owner. Buffer payloads only with justification, bounded bytes/count/deadlines; for longer retention, store owned data structures instead of holding unreleased `ByteBuf` instances.

**6. Continuing to send when the channel is not writable.** When `Channel.isWritable()` returns false, apply backpressure (throttle producers, queue boundedly, or fail fast per contract); reconnecting does not solve outbound overload. Observe `channelWritabilityChanged` and appropriate watermarks.

**7. Sending business traffic as soon as TCP connects.** `SslHandler.handshakeFuture()` and auth/session setup must finish before marking `APP_READY`. If the server holds in-memory session state, clarify whether a new session can resume previous subscriptions or requests.

**8. Failing to cancel retries after caller cancellation or completion.** Late responses may arrive after timeouts, or multiple attempts may answer. Use single-completion state, ID correlation, cancel leftover timers, and avoid double completion.

## 9. Test Scenarios and Observability Criteria

Use `EmbeddedChannel` to test handlers/correlation/`ByteBuf` release, paired with a controllable scheduler or fake transport to verify state machines and retry policies. Real TCP/TLS behavior, connect timeouts, and network errors require integration tests with mock servers or fault-injecting proxies.

| Test Scenario | Expectation |
| --- | --- |
| Connect fails repeatedly | Only one active connect, attempt count rises, delays are bounded with jitter, EventLoop unblocked |
| TCP connects but TLS/auth fails | Does not emit `APP_READY`; classifies error to stop or retry per policy |
| Channel closes with no active requests | Reconnects with backoff; generates no new business requests |
| Server commits command then loses ACK | Client marks `UNKNOWN`; if retried with same idempotency key, server returns old result without committing twice |
| Server returns validation error | Does not retry; propagates error to caller |
| Reply arrives after timeout | Does not wrongly complete a new request; records late result per contract |
| Channel not ready and queue reaches limit | Fails fast or applies controlled backpressure; memory stays bounded |
| Shutdown while timer is pending | Timer cancelled; no new connect started |

Separate metrics such as `connect_attempt_total`, `reconnect_delay_ms`, `channel_ready`, `request_attempt_total{operation}`, `request_timeout_total`, `request_unknown_total`, `idempotency_dedup_hit_total`. Logs can link `channelId`, `requestId`, `attempt`, and trace IDs, without logging credentials, tokens, or sensitive payloads. Monitoring retry rates reveals network instability; dedup hit rates reveal lost ACKs or excessive client retries.

## 10. Practice Scenario: Creating an Order Over an Interrupted Network

Suppose a mobile gateway uses Netty to send `CreateOrder(id=O-317, requestId=R-317)` to an Order Service. The API guarantees idempotency by `(tenantId, requestId)` for 24 hours. The client sets an 8-second deadline, max 3 send attempts, and a per-attempt response timeout.

1. `APP_READY` on channel A. Client sends command R-317, attempt 1.
2. `writeAndFlush` succeeds, server commits the order; channel A closes before the ACK reaches the client. Request manager marks the outcome unknown.
3. Transport manager schedules reconnect with jitter, creates channel B, and waits for TLS + auth before emitting `APP_READY`.
4. Request manager checks deadline, budget, and idempotency contract. If still valid, sends **the same R-317 and same payload** on B as attempt 2. If deadline expired, finishes as `UNKNOWN` and provides a lookup path.
5. Server sees R-317 already committed and returns the stored `orderId`; no duplicate order is created. Client completes the promise once and cancels leftover timers.

Change just one assumption: **the server does not deduplicate and provides no lookup**. Then step 4 cannot safely retry automatically, even after a successful reconnect. The system must return an uncertain outcome and hand off to business reconciliation; "retrying until a response arrives" risks duplicate orders.

**Self-check:** if a write `ChannelFuture` completes successfully yet the business ACK times out, what do you know for sure? You know the outbound write finished at the Netty layer; you **do not** yet know whether the command ran/committed. Next actions depend on the idempotency contract, status query capability, and operation deadline—not merely on whether reconnecting succeeded.
