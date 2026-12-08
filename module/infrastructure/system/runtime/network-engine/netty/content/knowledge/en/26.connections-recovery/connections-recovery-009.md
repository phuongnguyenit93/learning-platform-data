# Handling In-Flight Requests and Old-Session Responses in Netty

> **Chapter:** Connections and Recovery  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Asynchronous client/server with Netty, using `Channel`, `EventLoop`, pipeline handlers, codecs, `ChannelFuture`, `ByteBuf`, backpressure, and TLS when a connection drops and is re-established.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **TCP connection**, **application connection session**, **pending request**, **request ID**, and **idempotency key**.
2. Understand why upon connection loss, a client **cannot deduce with certainty** whether the server processed a request solely from write/close status.
3. Design the pending request lifecycle: create, send, await response, timeout, write error, Channel close, reconnect, and resource cleanup.
4. Detect and discard **late responses from an old session**, even when request IDs are reused in the new session.
5. Isolate pending requests per `Channel` or connection epoch; guarantee a request completes at most once.
6. Select retry policies based on business idempotency and server-side deduplication capability.
7. Write Netty handlers without blocking the EventLoop, bound pending counts, and test race, timeout, reconnect, TLS, and `ByteBuf` scenarios.

## 2. The Problem: Request Sent, Connection Lost

Suppose a Netty client sends a payment command and awaits a reply:

```text
Client                       Server
  | ---- request #42 -------> |
  |                           | business processing
  |      TCP disconnect       X
  | <--- response #42? -------?  (unseen by client)
  |
  | ---- reconnect ---------> |  (new Channel)
```

At the moment of disconnection, at least three possibilities exist:

- The server **never received** the complete request.
- The server **received and processed** it, but had not created or sent the response yet.
- The server **processed and sent the response**, yet the client never received it or never delivered it to the application.

Even if `channel.writeAndFlush(request)` succeeds its future, that **does not mean** the server executed and committed the business operation. Nor does an unreceived response prove the operation never ran.

Recovery must solve simultaneously:

- What happens to pending `CompletableFuture`/promises on the **old Channel**.
- How to stop old callbacks or responses from affecting the **new Channel**.
- How the application decides whether to retry, replay, or query status from the authoritative system.

## 3. Essential Concepts to Distinguish

| Concept | Scope | Role |
| --- | --- | --- |
| `Channel` | One specific Netty transport connection | I/O object, pipeline, EventLoop, and close lifecycle |
| **Connection epoch/generation** | One activated logical connection instance | Distinguishes old and new sessions even to the same remote endpoint |
| **Request ID** | Unique within defined correlation scope | Matches a response to a pending request |
| **Pending map** | Should belong to one session/Channel | Holds result promises, timers, metadata |
| **Idempotency key** | One business operation across attempts | Enables the server to recognize repeated attempts |
| **Application session** | Auth/business session potentially spanning multiple connections | Not identical to a TCP Channel |
| **Response/ACK** | Application protocol reply | Specifies received, processed, or committed meaning per contract |

**Request ID and idempotency key serve different purposes.** After reconnecting, the client may resend an operation with a new request ID to correlate the response, while keeping the **same idempotency key** so the server recognizes it as the same business action.

### 3.1. Why Is an Epoch Needed?

Suppose every connection starts counting request IDs from 1:

```text
Session epoch=7, Channel A: requestId=1 → timeout/disconnect
Session epoch=8, Channel B: requestId=1 → awaiting response

Late callback from session A: response requestId=1
```

If the client keeps **a single global pending map keyed only by requestId**, the old response can wrongly complete the new request. Safe approaches are:

- Each session keeps its own pending map; a session's response handler looks up only its own map.
- Or use a properly scoped correlation key, such as `(epoch, requestId)`, while verifying the source Channel's epoch.
- For callbacks that may run after reconnect, compare **exact session identity** before mutating current connection state.

Epoch is application-controlled data. Do not blindly trust an epoch value sent over the network by an untrusted client as authentication evidence.

## 4. Lifecycle of a Pending Request

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Registered: Quota ok, store pending + timer
    Registered --> Sending: async writeAndFlush
    Sending --> Awaiting: Write succeeds
    Registered --> Failed: Cannot send
    Sending --> Failed: Write error
    Awaiting --> Completed: Valid response from same session
    Awaiting --> TimedOut: Deadline exceeded
    Registered --> Disconnected: Channel closed
    Sending --> Disconnected: Channel closed
    Awaiting --> Disconnected: Channel closed
    Completed --> [*]
    Failed --> [*]
    TimedOut --> [*]
    Disconnected --> [*]
```

In practice, a response can arrive so fast that the write future listener and response-receive callback interleave unexpectedly. Therefore, a pending entry must be **registered before the write operation**. Every termination path needs one uniform "remove pending then complete" operation.

### 4.1. Terminal States

| Event | Promise Handling | Safe to Auto-Retry? |
| --- | --- | --- |
| Valid response from right session | Complete with success, cancel timeout | Not needed |
| Business error response | Complete with business error | Per API contract |
| Write future fails | Complete exceptionally, clean pending | Not necessarily safe if protocol/transport sent partial data |
| Deadline expires | Complete with timeout, clean pending | Does not mean the remote task stopped |
| `channelInactive()` | Fail all pending on that Channel | Retry only with a business policy |
| Session replaced by new epoch | Retire old session, fail/clean pending | Decided by application policy |
| Response with no pending entry | Ignore, increment controlled metric | Never create a new pending entry to process it |
| Response from old epoch | Ignore or handle on closed old state | Must not affect new epoch state |

A completed request **must never complete a second time** when timeout and disconnect occur close together. Running all map/timer mutations on the Channel's single EventLoop makes `remove()` logic simpler and less race-prone.

## 5. Layered Responsibility Design

```mermaid
flowchart TD
    U[Business Caller] --> G[Request Gateway]
    G --> A{Current Active Session}
    A --> S[Session epoch=N / Channel N]
    S --> P[Private Pending Map of N]
    P --> W[Netty write + timeout]
    W --> R[Response Handler of Channel N]
    R --> P
    S --> X[disconnect / retire]
    X --> F[Fail and clean pending N]
    G --> N[Reconnect Controller]
    N --> A2[Session epoch=N+1 / New Channel]
    A2 --> P2[New Pending Map]
```

Split responsibilities as follows:

1. **Reconnect controller:** async connect, backoff/jitter, TLS handshake, deciding which connection is "current".
2. **Connection session:** one Channel, epoch, pending map, timers, cap on pending requests.
3. **Inbound response handler:** parses frames, hands responses strictly to the session of the Channel that received them.
4. **Business caller:** knows whether the action is retryable, idempotency key, overall deadline, and where to query final status.
5. **Observability:** records pending counts, timeouts, reconnects, stale responses, failed writes, and latencies by epoch.

Do not mechanically copy the old pending map into the new map. Those requests already have uncertain delivery states; terminate the old session and re-decide at the business layer.

## 6. Bind State to the Right `Channel`, Never Use `ThreadLocal`

A Netty `EventLoop` can serve many Channels. `ThreadLocal` or `FastThreadLocal` is bound to a thread, not a connection. Storing a pending map in a ThreadLocal lets Channels sharing an EventLoop see each other's maps, while callbacks on other executors will not see the old map.

Proper options:

- Create a dedicated `ConnectionSession` per Channel held by that Channel's response handler.
- Use `Channel.attr(AttributeKey<ConnectionSession>)` when multiple handlers on the same Channel need the session.
- Store fields in a **per-Channel handler instance**; never mark `@Sharable` if holding per-connection state.

For mutable maps, standardize on the **EventLoop owning additions, removals, and pending completions**. When callers run off the EventLoop, dispatch via `channel.eventLoop().execute(...)`. `AttributeKey` or `ConcurrentHashMap` does not replace proper request lifecycle design.

## 7. Java Netty Example: Session with Its Own Pending Map

The example below uses a line-based TCP protocol to focus on semantics. Each request/response looks like:

```text
requestId|payload\n
```

`LineBasedFrameDecoder` extracts complete frames and `StringDecoder` converts them to `String`. Payloads must not contain newlines, and the code assumes the server echoes/replies keeping `requestId`. Production must cap byte sizes and validate formats rather than accepting arbitrary strings unboundedly.

### 7.1. Gateway Managing the Current Session

```java
import io.netty.channel.Channel;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

final class RequestGateway {
    private final AtomicLong epochs = new AtomicLong();
    private final AtomicReference<ConnectionSession> active =
        new AtomicReference<>();

    // Attach only a Channel that is active and finished required handshakes.
    ConnectionSession attach(Channel channel) {
        ConnectionSession next = new ConnectionSession(
            this, channel, epochs.incrementAndGet());

        ConnectionSession previous = active.getAndSet(next);
        if (previous != null) {
            previous.retire(); // Fail old pending and close old Channel.
        }
        return next;
    }

    CompletableFuture<String> request(String payload) {
        ConnectionSession snapshot = active.get();
        if (snapshot == null) {
            CompletableFuture<String> failed = new CompletableFuture<>();
            failed.completeExceptionally(
                new IOException("No active connection"));
            return failed;
        }
        return snapshot.send(payload);
    }

    boolean isCurrent(ConnectionSession session) {
        return active.get() == session;
    }

    void onSessionClosed(ConnectionSession session) {
        // An old session's callback must not clear a newer session.
        active.compareAndSet(session, null);
    }
}
```

`active.compareAndSet(session, null)` is crucial: if Channel A closes **after** Channel B has already been installed as the current session, A's close callback cannot erase B from the gateway.

When multiple connection attempts run concurrently, the reconnect controller must issue an **attempt token** and install only the winning attempt's session. `attach` illustrates replacing an already-decided session; it does not itself manage races among `Bootstrap.connect()` attempts.

### 7.2. Pending Requests and Timeouts

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class ConnectionSession {
    private static final int MAX_PENDING = 128;
    private static final int MAX_BODY_BYTES = 4 * 1024;
    private static final long REQUEST_TIMEOUT_MS = 5_000;

    private final RequestGateway gateway;
    private final Channel channel;
    private final long epoch;

    // Accessed only on channel's EventLoop.
    private final Map<Long, Pending> pending = new HashMap<>();
    private long nextRequestId;
    private boolean closed;

    private static final class Pending {
        final CompletableFuture<String> result;
        final ScheduledFuture<?> timeout;

        Pending(CompletableFuture<String> result,
                ScheduledFuture<?> timeout) {
            this.result = result;
            this.timeout = timeout;
        }
    }

    ConnectionSession(RequestGateway gateway, Channel channel, long epoch) {
        this.gateway = gateway;
        this.channel = channel;
        this.epoch = epoch;
    }

    CompletableFuture<String> send(String payload) {
        CompletableFuture<String> result = new CompletableFuture<>();
        try {
            channel.eventLoop().execute(() -> beginSend(payload, result));
        } catch (RejectedExecutionException rejected) {
            result.completeExceptionally(rejected);
        }
        return result;
    }

    private void beginSend(
            String payload, CompletableFuture<String> result) {

        if (closed || !channel.isActive() || !gateway.isCurrent(this)) {
            result.completeExceptionally(
                new IOException("Connection is no longer current"));
            return;
        }
        if (payload == null || payload.indexOf('\n') >= 0
                || payload.indexOf('\r') >= 0
                || payload.getBytes(StandardCharsets.UTF_8).length
                        > MAX_BODY_BYTES) {
            result.completeExceptionally(
                new IllegalArgumentException("Invalid request payload"));
            return;
        }
        if (pending.size() >= MAX_PENDING || !channel.isWritable()) {
            result.completeExceptionally(
                new IOException("Too many pending requests"));
            return;
        }

        long id = ++nextRequestId;
        if (id <= 0) {
            // Do not reuse IDs within the same session if counter overflows.
            result.completeExceptionally(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        ScheduledFuture<?> timer = channel.eventLoop().schedule(
            () -> fail(id, new TimeoutException(
                "Request timed out, epoch=" + epoch + ", id=" + id)),
            REQUEST_TIMEOUT_MS, TimeUnit.MILLISECONDS
        );

        // Register before writing so fast responses always find a match.
        pending.put(id, new Pending(result, timer));

        channel.writeAndFlush(id + "|" + payload + "\n")
            .addListener((ChannelFutureListener) f -> {
                if (!f.isSuccess()) {
                    fail(id, f.cause());
                }
            });
    }

    // Called only on the matching Channel's EventLoop after decoding.
    void onResponse(String wire) {
        if (closed || !gateway.isCurrent(this)) {
            return; // Response from a superseded Channel.
        }

        int separator = wire.indexOf('|');
        if (separator <= 0) {
            channel.close(); // Framing/protocol error.
            return;
        }

        final long id;
        try {
            id = Long.parseLong(wire.substring(0, separator));
        } catch (NumberFormatException invalidId) {
            channel.close();
            return;
        }

        Pending p = pending.remove(id);
        if (p == null) {
            // Late, duplicate, or unknown request response.
            // Only increment metric/sampled log; NEVER match into new session.
            return;
        }

        p.timeout.cancel(false);
        p.result.complete(wire.substring(separator + 1));
    }

    // A request leaves the map once even if error and timeout collide.
    private void fail(long id, Throwable cause) {
        Pending p = pending.remove(id);
        if (p == null) return;
        p.timeout.cancel(false);
        p.result.completeExceptionally(cause);
    }

    // Called only on the matching Channel's EventLoop.
    void onInactive(Throwable reason) {
        if (closed) return;
        closed = true;

        ArrayList<Pending> abandoned =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending p : abandoned) {
            p.timeout.cancel(false);
            p.result.completeExceptionally(reason);
        }
        gateway.onSessionClosed(this);
    }

    void retire() {
        try {
            channel.eventLoop().execute(() -> {
                onInactive(new IOException(
                    "Connection epoch " + epoch + " replaced"));
                channel.close();
            });
        } catch (RejectedExecutionException rejected) {
            channel.close();
            // In production, ensure shutdown also completes all promises
            // via a controlled lifecycle mechanism.
        }
    }
}
```

**Key points of the snippet:**

- Each `ConnectionSession` owns a separate `Map<Long, Pending>` so request IDs can restart on a new Channel without colliding in a shared pending map.
- `send` can be called from any application thread; map access is dispatched to the Channel's EventLoop.
- Limits **128 pending requests**, checks `channel.isWritable()`, limits payload to 4 KiB, and sets a timeout. `isWritable()` is a throttling signal, **not a hard cap** on the entire outbound buffer.
- Timeout is registered before `writeAndFlush`; response, timeout, write failure, and disconnect all remove from the map to avoid double completion.
- `onInactive()` clears the map, cancels timers, and fails remaining requests; the code uses `CompletableFuture` so it holds no inbound `ByteBuf`.
- `retire()` closes the old Channel after failing pending entries. The old Channel's close callback only calls `compareAndSet` on the old session; it never deletes the new session.

**Limits to add for production:** overall business timeout, proactive request cancellation, total pending payload/bytes cap, `ScheduledFuture` handling on executor shutdown, logging/metrics, TLS state checks, policy for caller `CompletableFuture.cancel(...)`, and keeping heavy callbacks off the EventLoop. Cancelling a future on the caller does not automatically cancel server work; the example keeps the entry until timeout or close.

### 7.3. Inbound Handler Binding the Right Session to the Right Channel

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.channels.ClosedChannelException;

final class ClientResponseHandler
        extends SimpleChannelInboundHandler<String> {

    private final RequestGateway gateway;
    private ConnectionSession session;

    ClientResponseHandler(RequestGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        // Raw TCP example: Channel active means transport is connected.
        session = gateway.attach(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String frame) {

        if (session == null) {
            ctx.close();
            return;
        }
        session.onResponse(frame);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (session != null) {
            session.onInactive(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }
}
```

This handler **must not be `@Sharable`**, as it holds the per-Channel `session` field. When Channel A closes, it calls `onInactive` on session A; Channel B has a separate handler/session.

With TLS connections, `channelActive()` only confirms TCP connected; it **does not guarantee the TLS handshake succeeded**. Replace `gateway.attach` in `channelActive()` with attaching after `SslHandler.handshakeFuture()` succeeds or after the pipeline's handshake-success event. mTLS/ALPN/connection authorization require additional checks before accepting requests.

### 7.4. Configuring Framing in the Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class ClientInitializer extends ChannelInitializer<SocketChannel> {
    private final RequestGateway gateway;

    ClientInitializer(RequestGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new ClientResponseHandler(gateway));
    }
}
```

`LineBasedFrameDecoder` resolves message boundaries; TCP can split a frame across multiple reads or coalesce multiple frames into one read. Never match responses by counting `channelRead()` calls or pairing "write #1" with "read #1".

The example above is a **line-based TCP client**, not a WebSocket pipeline. For WebSocket, substitute appropriate codecs/handlers (`WebSocketFrame`, fragmentation, Ping/Pong, Close), while **session-scoped** correlation rules stay identical.

## 8. Where Can Old-Session Responses "Arrive Late"?

After reconnecting, several old events may still complete:

1. An old inbound handler decoded a response and was mid-callback before closing.
2. A worker processing Channel A's request returns a result late, after the Gateway selected Channel B.
3. An old `ChannelFuture` callback or timer fires after the active session was replaced.
4. An old connect/handshake attempt finishes after a newer attempt.
5. A business event from the old session was dispatched through an uncancelled intermediate queue.

**How to handle:** bind every task and callback to a **specific session identity**. Before touching current state or writing outbound, verify the session is still authorized; old callbacks merely clean up their own resources or increment a "stale" metric.

### 8.1. Typical Race Diagram

```mermaid
sequenceDiagram
    participant A as Channel A / epoch 3
    participant G as RequestGateway
    participant B as Channel B / epoch 4
    participant W as Business Worker
    A->>W: request id=9
    A--xG: disconnect
    G->>B: select new session epoch 4
    B->>G: request id=9 (new)
    W-->>A: complete response id=9 (old)
    A-->>G: old-session callback
    Note over G: Must ignore epoch 3 callback
    B-->>G: response id=9 of epoch 4
    Note over G: Complete only epoch 4 pending
```

If an old response reaches the old Channel's handler, per-session map isolation plus checking `gateway.isCurrent(this)` discards it. If responses arrive via a shared message bus, events must carry a backend-attached **trusted session identity**, not merely a request ID.

### 8.2. Do Not "Forward" Old Responses to the New Channel

A developer might notice matching request IDs and think of forwarding the response to the active session. That is valid only if **the business protocol explicitly defines stable cross-reconnect correlation** with proper verification. For per-Channel local request IDs, doing so is incorrect.

A response from an old connection **is not the response to a new request** merely because they share the same ID number.

## 9. Distinguishing Timeout, Disconnect, and Cancel

| Event | Does It Mean Remote Task Stopped? | What to Do? |
| --- | --- | --- |
| Pending request timeout | **No** | Complete with timeout, clean timer/map, apply retry/status policy |
| Caller calls `future.cancel(true)` | **No** | Cancel local wait, send cancel command if protocol supports it |
| Channel closes | **No** | Fail pending, close transport resources, optionally query business outcome |
| `writeAndFlush()` succeeds | **Does not** prove task ran | Continue waiting for ACK/result per protocol |
| Successful response per contract | Depends on response semantics | Distinguish "accepted", "processed", and "committed" |
| Server supports idempotency and status query | Can determine/look up | Use a stable operation ID across attempts |

Distinguish **per-attempt deadline** (e.g., 5 seconds) from **overall business request deadline** (e.g., 30 seconds across all reconnects/retries). Granting another 30 seconds on every retry without bounding attempt count can stretch hangs indefinitely.

When a request hits its deadline, verify that any subsequent response is properly ignored; never let an uncancelled timer "wake up" a reused request ID.

## 10. Safe Retries: Idempotency Is a Business Condition

Netty handles only transport. Whether to resend a request must depend on **operation semantics**.

| Operation Type | Example | Post-Disconnect Policy |
| --- | --- | --- |
| Side-effect-free read | Query device status | May retry boundedly if policy allows |
| Idempotent update | `PUT` setting deterministic state | May retry when business preconditions still hold |
| Non-idempotent state change | Transfer money, create order, increment counter | Never retry blindly; use idempotency keys and transaction status |
| Offset-based streaming | Consume events | Replay from confirmed offset/checkpoint |
| Fire-and-forget | Best-effort telemetry | Dropping may be acceptable; measure against SLA |

Order creation send example:

```text
logicalOperationId = "order-c573"     // Stable across retries

Attempt 1, epoch 20, requestId 6:
    create-order(operationId="order-c573", data=...)
    Connection drops before response arrives.

Attempt 2, epoch 21, requestId 1:
    create-order(operationId="order-c573", data=...)
    Server queries dedup store, returns result of same operation.
```

The server must store results/state by idempotency key durably with reasonable retention; verify caller permissions/tenant; handle concurrency races; and define rules for same key with different payloads. **Sending the same key from the client does not create an exactly-once guarantee** without server support.

Without idempotency or a status endpoint, losing the response to a side-effecting operation leaves the state **unknown**; look up/reconcile or use business workflows before retrying.

## 11. Server-Side: Worker Finishes After the Old Channel Closes

This problem does not occur only on the client. A Netty server may offload requests to a business executor. By the time the worker finishes, the client has reconnected on a new Channel.

Never send the result by looking up `currentChannelByUserId` and writing to the new connection if the response belongs to a **transport request on the old Channel** and the protocol does not support session migration.

Principle example:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;

void handleBusinessAsync(ChannelHandlerContext ctx,
                         RequestContext request,
                         BusinessExecutor business) {

    Channel origin = ctx.channel();
    ConnectionState sessionAtReceive = request.connectionState();

    business.execute(() -> {
        // Worker only computes; does not mutate Channel state.
        BusinessResult outcome = process(request);

        origin.eventLoop().execute(() -> {
            ConnectionState stillAttached =
                origin.attr(ConnectionState.KEY).get();

            if (!origin.isActive()
                    || stillAttached != sessionAtReceive) {
                // Result belongs to old session: clean up and record metric.
                return;
            }

            // Build outbound frame only after verifying owner.
            origin.writeAndFlush(
                encodeResponse(request.requestId(), outcome));
        });
    });
}
```

`RequestContext`, `ConnectionState`, `BusinessExecutor`, and `BusinessResult` are illustrative application components. Production requires bounding executor queues and in-flight tasks, timeouts/cancellation, rejected-task handling, business errors, and async cleanup when the Channel closes.

More importantly, **do not discard committed business results** just because the original Channel closed. Side-effect outcomes must reside in reliable business storage and be queryable/replayable by operation ID if the product requires cross-reconnect recovery.

## 12. `ByteBuf` and Resource Management with Late Callbacks

With `SimpleChannelInboundHandler<ByteBuf>` or handlers receiving `WebSocketFrame`, inbound messages are typically reference-counted. When offloading a task out of the callback:

- `retain()` or copy before the callback exits if the data must outlive it.
- Release once along every completion path: success, error, timeout, cancel, stale epoch, shutdown.
- Do not retain references to old `ChannelHandlerContext`/Channels in unbounded queues.
- If an outbound `ByteBuf`/frame was built and then not sent because the Channel closed, release that object; simpler yet, **check epoch and Channel state before building the frame**.
- Once ownership is handed to Netty via `write()`, do not release a second time.

Example discarding a pre-built stale frame:

```java
import io.netty.buffer.ByteBuf;
import io.netty.util.ReferenceCountUtil;

void dropStalePayload(ByteBuf payload) {
    try {
        // Do not use payload if epoch/Channel is no longer valid.
        recordStaleDrop();
    } finally {
        ReferenceCountUtil.release(payload);
    }
}
```

This is a brief ownership snippet. Never attempt to "reuse" an old session's `ByteBuf` on a new Channel without an explicit protocol contract, resource bounds, and clear reference-counting strategy.

### 12.1. Note on Listeners and `CompletableFuture`

`CompletableFuture.complete(...)` can execute dependent non-async callbacks **directly on the thread calling complete**, which here is the EventLoop. Callers should therefore keep callbacks lightweight or use `thenApplyAsync/whenCompleteAsync` with a bounded executor for slow work. Never block with `join()`/`get()` on the EventLoop.

`ChannelFutureListener` must also avoid blocking I/O or long CPU work; only perform brief state/metric updates and offload heavy work to an appropriate executor.

## 13. Pending Limits and Backpressure Protection

Pending requests hold promises, timers, metadata, and sometimes payloads. During disconnects or unresponsive servers, unbounded pending requests leak resources.

Recommended bounds:

| Item | Policy |
| --- | --- |
| Pending count per Channel | Explicit cap, e.g., 128 |
| Total pending across node | Additional cap so many Channels cannot exhaust RAM |
| Request/response size | Bounded in **bytes**, enforced at decoder |
| Deadlines | Per-attempt and overall request timeouts |
| Reconnect/retry queue | Bounded, with backoff/jitter and max attempts |
| Outbound pressure | Honor `isWritable()` and `WriteBufferWaterMark` |
| Worker pool | Bounded executor, no blocking calls on EventLoop |
| Metrics | Pending count, oldest age, stale responses, failed writes, reconnects |

`setAutoRead(false)` throttles inbound reads; it does not resolve outbound pending queues of outgoing requests. `Channel.isWritable() == false` does not mean Netty rejects `write()` automatically; the application must stop accepting new requests itself.

During continuous reconnects, do not create unbounded pending futures and connection-waiting tasks. Design the gateway to **fail fast** when no active session exists or use a bounded offline queue with explicit deadlines/semantics.

## 14. Testing with `EmbeddedChannel`

`EmbeddedChannel` allows testing pending logic, handlers, and close lifecycles without opening real sockets. Because the example uses `Channel.eventLoop().execute` and scheduled timeouts, tests must drive pending/scheduled tasks per `EmbeddedChannel` capabilities and control time deterministically.

### 14.1. Key Test Matrix

| Scenario | Verification Target |
| --- | --- |
| Send and matching request ID response | Promise completes once; timer cancelled |
| Fast response before write listener is observed | Pending registered before write; response not lost |
| Two responses arrive out of order | Matched accurately by request ID |
| Response without pending entry | Ignored and counted as stale/unknown response |
| Timeout followed by late response | Future stays timed out; never completes again |
| Disconnect with multiple pending requests | All old-session futures fail; map/timers cleared |
| Reconnect, new request ID equals old ID | Old Channel's response does not complete new request |
| Close callback of A arrives after B is active | `compareAndSet(A, null)` does not erase B |
| Old connection attempt finishes late | Does not take over active role from newer attempt |
| `writeAndFlush()` fails | Pending fails, no timer retained |
| 129th request under cap of 128 | Excess request rejected; queue stays bounded |
| Client cancels future | Clear local cleanup and remote cancellation policy |
| Worker finishes after client disconnect | Does not write to new Channel; no `ByteBuf` retained |
| TLS handshake fails | Session not activated for sending requests |
| Multiple Channels share an EventLoop | Pending maps remain isolated |
| Server executes op yet response is lost | Retry with idempotency key does not duplicate side effect |

### 14.2. Sequence for Simulating Reconnect

```text
1. Create EmbeddedChannel A and install response handler with gateway.
2. Send request id=1 via A, keep pending future F_A.
3. Create EmbeddedChannel B and install the same gateway.
4. Gateway selects B: A is retired, F_A must fail per policy.
5. Send new request via B, also with id=1, keep F_B.
6. Inject "1|old-result" into Channel A.
7. Verify F_B is still incomplete.
8. Inject "1|new-result" into Channel B.
9. Verify F_B = new-result; no pending entries/timers retained.
10. Close both A/B with finishAndReleaseAll(), cleaning remaining tasks.
```

In practice, once `retire` closes A, `EmbeddedChannel.writeInbound` on a closed Channel may no longer behave as expected. To test **stale callbacks** deterministically, you can invoke the old session's response-handling method in a test harness, or capture a callback prior to close and release it after B becomes active. The test goal is proving the **session identity guard**, not whether a new frame can traverse a closed TCP socket.

### 14.3. Additional Integration Tests Needed

Beyond unit tests, establish real TCP/TLS connections and simulate:

- Pulling the network after the server processed a request but before the client received the response.
- Very slow server processing causing client timeout then reconnect.
- Client sending a burst of requests with most still pending.
- TLS handshake failure or invalid certificate.
- Abrupt server TCP reset without graceful close.
- Packet loss and high RTT, reconnection backoff/jitter.
- Old connection dropping just as the new connection is selected.

Also inspect server-side business results to verify retries never accidentally execute side effects twice.

## 15. Metrics and Logging for Investigation

| Metric | What to Know |
| --- | --- |
| `active_connection_epoch` per client logical group | Which session is active (keep cardinality reasonable) |
| `pending_requests` per session / distribution | Whether requests are getting stuck |
| `pending_request_age_ms` p95/p99 | Waiting latency |
| `request_timeout_total` | Frequency of requests exceeding deadlines |
| `pending_failed_disconnect_total` | Requests failed due to disconnects |
| `stale_response_total` | Responses from non-active sessions |
| `unknown_response_id_total` | Responses without a valid pending entry |
| `write_failure_total` | Outbound errors |
| `reconnect_attempt_total`, `reconnect_success_total` | Reconnect quality |
| `idempotency_hit_total` on server | Duplicate retries deduplicated |
| `eventloop_lag_ms`, direct memory, heap | Load and resource risks |

Logs should carry correlation: `connectionEpoch`, `channelId` (only in appropriate logs/traces), `requestId`, `operationId`, and termination cause. Never log tokens, private keys, sensitive payment info, or confidential payloads.

Caution: attaching every `connectionEpoch`/`requestId` as a **metric label** causes high cardinality. Use aggregated metrics; keep detailed IDs in controlled logs/tracing.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Single global pending map keyed only by request ID | Old response completes new request | Map per session or `(epoch, id)` key |
| Reconnecting while keeping the old pending map | Mixed states and timers | Fail/clean old session; application decides retries |
| Using `ThreadLocal` for pending session | Multiple Channels may share one EventLoop | Session per Channel or `Channel.attr` |
| Concluding processed because write future succeeded | Confusing transport with business commit | Require ACK/result/status endpoint |
| Auto-retrying non-idempotent operations | Double orders or double transfers | Idempotency key and server dedup |
| Old callback calls `active.set(null)` | Wrongly clears new session | Use `compareAndSet(old, null)` |
| Matching responses by arrival order | Breaks with multiple in-flight requests | Correlate by ID and session |
| Not cancelling timer when response finishes | Late timeout and retained references | Remove pending, cancel timer |
| `CompletableFuture.complete` from multiple places unsynchronized | Race/inconsistent cleanup | Mutate map only on EventLoop and remove-once |
| Unbounded pending or offline queues | Out of memory during outages | Explicit quotas and deadlines |
| Old business callback writes to new Channel by userId | Response sent to wrong session | Verify owner/epoch before writing |
| Passing `ByteBuf` to worker without retain/copy | Use-after-release | Clear ownership and proper release |
| Blocking EventLoop waiting for reconnect | Stalls all Channels | Async `Bootstrap.connect`, no `sync()` in handlers |
| Installing session before TLS handshake finishes | Sending app data on unauthenticated session | Attach after handshake succeeds |

## 17. Checklist for Production Adoption

1. **Define semantics:** what a response confirms; whether idempotency keys, status queries, or replay offsets exist.
2. **Design correlation:** request IDs, connection epoch, and uniqueness scope; separate cross-reconnect operation IDs.
3. **Isolate state:** one session and pending map per Channel; callbacks update only the right owner.
4. **Bound resources:** max pending count/bytes, request deadlines, executors, and offline/retry queues.
5. **Handle termination:** success, business error, timeout, write failure, close, and retire all clean timers/maps/promises.
6. **Recover:** async reconnect with backoff/jitter, pick latest attempt, attach once handshakes complete.
7. **Conditional retry:** evaluate uncertain business state; retry only when required guarantees hold.
8. **Test races:** late replies, reused request IDs, old callbacks after reconnect, network cuts, and duplicates.
9. **Monitor operations:** track long-pending requests, stale responses, retry storms, write failures, and duplicated side effects.

## 18. Self-Check Questions

1. Why does a successful `writeAndFlush()` not prove the server committed the request?
2. When Channels A and B both use `requestId=1`, what information prevents A's response from completing B's future?
3. Why should the old Channel's close callback call `compareAndSet(oldSession, null)`?
4. When a request times out, can you assert the server never processed that request?
5. When resending an order-creation operation, how do the new `requestId` and old `idempotencyKey` differ?
6. Why should the pending map be updated on the Channel's EventLoop?
7. After `channelInactive()`, how must pending timers and promises be handled?
8. What happens if an old connect attempt finishes after a newer attempt?
9. Does `CompletableFuture.cancel(true)` automatically send a cancel command to the server?
10. Why should a worker result from Channel A not be moved to Channel B simply by looking up user ID?
11. When must you `retain()` or copy a `ByteBuf` in asynchronous business callbacks?
12. Which test would you use to reproduce late responses arriving after reconnect?

## 19. References

- **Netty 4.1 API:** `Channel`, `ChannelFuture`, `ChannelFutureListener`, `ChannelInboundHandler.channelInactive`, `EventLoop`, `Channel.attr`.
- **Netty 4.1 API:** `Bootstrap.connect`, `SslHandler.handshakeFuture`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `EmbeddedChannel`.
- **Java SE:** `CompletableFuture`, `ScheduledFuture`, `AtomicReference.compareAndSet`, `TimeoutException`, `RejectedExecutionException`.
- **Application protocols:** principles of correlation IDs, idempotency keys, deduplication, deadlines, and replay when handling requests over unstable connections.

> **Key takeaway:** When a connection drops, pending requests have **uncertain outcomes**, and old-session callbacks can still arrive late. Isolate pending entries per Channel/epoch, finish promises once, discard stale responses, and let the **business layer** decide retry/replay via idempotency instead of relying on TCP state.
