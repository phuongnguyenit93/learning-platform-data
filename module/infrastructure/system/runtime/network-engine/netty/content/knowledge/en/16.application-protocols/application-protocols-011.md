# Designing Timeouts, Request Cancellation, and Late Messages

Within the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, the **Application Protocols** chapter focuses on building asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding EventLoop blocking. In a real protocol, a request does not merely have a send moment and a response moment. It can also **expire, be canceled, complete on the server after the client gives up, or deliver a response after the request already timed out**.

This lesson focuses on three scenarios that must be designed together: **timeouts**, **cancellation**, and **late messages**. If you only set a timer on the client, delete the request from a map on timeout, and ignore the rest, the server can keep burning CPU/DB/disk on work nobody wants anymore. If you assume canceling a Future cancels remote work, the system can corrupt business state. If a late response arrives and the client does not check request IDs, data can get matched to the wrong request.

A sound design requires an explicit protocol contract: request IDs, a pending-request registry, deadlines, a CANCEL message if needed, rules for late responses, cleanup on Channel close, retry/idempotency rules, and resource limits. Per-Channel state mutations should be coordinated on the EventLoop to prevent races.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish connect timeout, TLS handshake timeout, write timeout, response timeout, idle timeout, and end-to-end request deadline.
2. Design request IDs / correlation IDs to match responses when multiplexing requests over one Channel.
3. Manage pending requests and timers on the EventLoop without sleep or blocking waits.
4. Handle races among responses, timeouts, cancellations, write failures, and Channel closes.
5. Distinguish local Promise/Future cancellation from sending a protocol CANCEL message to the server.
6. Handle late responses, duplicate responses, unknown IDs, and request ID reuse.
7. Design cooperative server-side cancellation for work running on a worker pool.
8. Propagate deadlines/budgets across multiple services without depending absolutely on synchronized machine clocks.
9. Decide safe retries using idempotency keys, deduplication, and business state checks.
10. Bound pending maps, timers, queues, in-flight work, and backpressure.
11. Test timeouts, cancellation, late responses, and closes using `EmbeddedChannel` and controllable clocks/schedulers.
12. Build a TCP request-response demo with explicit timeouts and cleanup.

## 2. Why must timeouts, cancellation, and late responses be designed together?

A network request passes through multiple stages:

```text
Client creates request
   |
   v
Outbound pipeline / socket write
   |
   v
Server receives and begins processing
   |
   +---- Client times out or cancels
   |          |
   |          +---- Server never received request
   |          +---- Server is still processing
   |          +---- Server finished, response not back yet
   |
   v
Server sends response
   |
   v
Client receives response on time or late
```

When a client times out, it only knows **it did not receive a response before its deadline**. The client cannot know whether the server never processed the request, partially processed it, or already committed it. Therefore:

- Timeout is a **local decision** about how long to wait.
- Cancellation is a **request to stop work**, potentially involving client, network, server, and worker coordination.
- A late response is a normal outcome that can happen after timeout or cancellation.
- Retrying can execute a business action multiple times without idempotency/deduplication.

Example: a client sends a payment command, the server commits the transaction, and the response is delayed. The client times out and retries with a new request. If the server fails to recognize both requests as the same business operation, the user may be charged twice.

**A timeout does not mean the server operation failed.** Systems must clearly represent "outcome unknown" when a client disconnects or times out before receiving confirmation.

## 3. Different kinds of timeouts

Do not collapse every timeout into a single number. Each timeout protects a distinct stage:

| Timeout | Start / end | What it protects |
|---|---|---|
| Connect timeout | Connect start until TCP connection succeeds or fails | Prevents waiting indefinitely to connect |
| TLS handshake timeout | TLS handshake start until auth/handshake finishes | Avoids holding connections in handshake too long |
| Write timeout | Outbound write start until transport write finishes | Detects sockets/peers not draining data fast enough |
| Response timeout | Request send/registration until valid response returns | Bounds wait time for one RPC |
| Read/idle timeout | Interval with no inbound data or activity | Detects silent connections per policy |
| Server processing timeout | Server receives request until work must finish | Caps server-side execution time |
| End-to-end deadline | Caller starts action until final result must arrive | Total time budget across multiple services |

Example request with an 800 ms budget:

```text
Client queue/encode:      30 ms
Network + server queue:   70 ms
Server processing:       450 ms
Response network/decode:  80 ms
Remaining slack:         170 ms
Total:                    630 ms
```

If each of 4 chained services resets its own 800 ms timeout upon arrival, the chain can drag on for seconds. **Deadlines should propagate as remaining budget**, not reset to a full timeout at every hop.

### Response timeout vs. write timeout

Write Future success only confirms the write completed under Netty/transport rules. It does not prove the server processed the request. Response timeout normally covers the full wait for the business reply, whereas write timeout covers only the outbound write step.

If writing fails, the client should fail the pending request with the write error. If writing succeeds yet no response returns, the response timer ends it with a timeout. Never treat these two states as identical.

## 4. Request IDs and correlation IDs

When one Channel carries multiple concurrent waiting requests, responses cannot be matched by send order if the protocol permits parallel execution or out-of-order replies. Each request needs a **request ID** unique within a defined scope, and responses must echo that exact ID.

Example message contract:

```text
REQUEST:
  type       = REQUEST
  requestId  = 64-bit ID
  deadlineMs = remaining budget (optional)
  payload    = serialized request

RESPONSE:
  type       = RESPONSE
  requestId  = same ID
  status     = OK | ERROR
  payload    = result or error details

CANCEL:
  type       = CANCEL
  requestId  = ID to cancel
```

`requestId` is a correlation key, not a credential, session secret, or authentication proof. An untrusted peer must never be able to cancel another user's request simply by guessing an ID; ID scope must be bound to an authenticated Channel/session/principal.

### Request IDs need a well-defined scope

Common design:

- IDs unique per Channel/session.
- Client increments a sequence number on the EventLoop.
- Server tracks maps per Channel/session rather than one unpartitioned global map.
- Never reuse an ID while an earlier request is still pending.
- On reconnect, a fresh session/epoch distinguishes responses belonging to old vs. new connections.
- If protocols multiplex across processes or persist long-lived requests, use wide IDs plus client/session epochs.

With an incrementing 64-bit ID, overflow is exceedingly rare, yet the contract should still address it. Skip ID `0`, check for collisions in the pending map, and use session epochs/UUIDs if stale responses can linger long-term. **Never rely on "it will probably never wrap" for correctness.**

## 5. Pending-request registry

The client typically maintains a map:

```text
Map<RequestId, PendingRequest>

PendingRequest:
  Promise<Response>
  scheduled timeout
  request metadata / trace context
  optional cancellation state
```

When sending a request:

1. Generate a request ID.
2. Create a Promise/Future for the caller.
3. Insert the pending entry into the map **before writing the request**.
4. Schedule the timer.
5. Write the request through the outbound pipeline.
6. If the write fails, remove pending, cancel timer, and fail the Promise.
7. If a matching response arrives, remove pending, cancel timer, and complete the Promise.
8. If the timer fires first, remove pending, fail the Promise with timeout, and optionally send CANCEL.
9. When the Channel closes, fail all pending requests and cancel all timers.

Registering pending **before writing** avoids a classic race: a fast server can reply right after bytes flush, before caller code reaches map insertion, causing a valid response to be dropped as unknown/late.

### State machine for a single request

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> WriteFailed: write failure
    Registered --> Waiting: write accepted
    Waiting --> Completed: matching response
    Waiting --> TimedOut: deadline reached
    Waiting --> Cancelled: caller cancels
    Registered --> Cancelled: cancel before write
    TimedOut --> LateResponse: response arrives later
    Cancelled --> LateResponse: response arrives later
    Completed --> [*]
    WriteFailed --> [*]
    TimedOut --> [*]
    Cancelled --> [*]
```

Terminal states must complete at most once. When the map is accessed exclusively on the EventLoop, conditional `remove(id, expectedEntry)` ensures racing callbacks cannot both process the same entry. Promises also offer `trySuccess`/`tryFailure` to complete safely when state has already changed.

## 6. EventLoop owns per-Channel state

Netty binds each Channel to a single EventLoop, dispatching inbound and outbound Channel callbacks there. That makes the EventLoop the natural owner of:

- Pending request maps.
- Per-Channel request sequences.
- Timers and timeout state.
- Cancellation state.
- Response correlation.
- Cleanup during `channelInactive`.

If every map mutation runs on the EventLoop, you can use a plain `HashMap` instead of `ConcurrentHashMap`. When public APIs are called from external threads, dispatch work onto the Channel's executor:

```java
ctx.executor().execute(() -> {
    // All pending state mutations run on the EventLoop.
    registerRequest();
});
```

Never call `Thread.sleep()`, `Future.sync()`, or `CountDownLatch.await()` inside an EventLoop. Blocking while waiting for a timeout or worker stalls responses, cancellations, I/O, and timers across all Channels sharing that EventLoop.

**Correct reference counting does not replace thread confinement.** If a worker thread mutates the pending map alongside the EventLoop, data races still occur even when every ByteBuf is retained and released properly.

## 7. Deadlines use monotonic clocks

To measure elapsed time, use a **monotonic clock** such as `System.nanoTime()` or Netty's scheduler, never wall-clock `System.currentTimeMillis()` as the sole timeout source.

Wall clocks can jump backward or forward due to NTP adjustments, admin changes, VM suspend/resume, or timezone shifts. Relative timeouts need elapsed duration, not calendar time.

Netty's EventLoop provides a scheduler:

```java
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> onTimeout(requestId),
    timeoutMillis,
    TimeUnit.MILLISECONDS
);
```

`ScheduledFuture` here is `io.netty.util.concurrent.ScheduledFuture`. When a response arrives before the deadline, cancel the timer:

```java
timeout.cancel(false);
```

`cancel(false)` requests cancellation if the task has not started; it does not interrupt a running EventLoop task. The timer callback must still verify the pending entry exists, in case a response won the race while the timer was already queued to run.

### Absolute deadlines and budgets across services

Never send `System.nanoTime()` raw from client to server, as its epoch is meaningful only within one machine/process clock domain.

Two common approaches:

1. **Pass remaining budget** (e.g., 450 ms remaining) in the request. The server starts a monotonic deadline on receipt and subtracts queue/processing time before calling downstream hops.
2. **Pass a UTC wall-clock deadline** when clocks are synchronized under an explicit clock-skew policy. The server must still clamp deadlines to its maximum allowed limit and account safely for skew.

Relative budgets are easy to implement, though network transit prior to server arrival is not automatically deducted if the client stamps the value before sending; for tighter end-to-end accuracy, use synchronized deadlines or have gateways update remaining budgets as elapsed time accrues.

Never allow a peer to send multi-day or multi-year budgets to pin resources indefinitely. Servers must **clamp** budgets to the service's maximum allowed timeout.

## 8. Implementing client-side PendingRequests

A handler can manage the pending map and Promises per Channel. This example assumes:

- `Request`, `Response`, and `CancelRequest` are non-reference-counted POJOs.
- Matching encoders/decoders sit **ahead of `PendingRequests`** in the pipeline.
- `PendingRequests` precedes business handlers: inbound `Response`s flow from decoders into the tracker; outbound `Request`s from the tracker flow backward through encoders.
- All map mutations run on the Channel's EventLoop.

### Minimal message model

```java
public final class Request {
    private final long requestId;
    private final String payload;
    private final long timeoutBudgetMillis;

    public Request(long requestId, String payload,
                   long timeoutBudgetMillis) {
        this.requestId = requestId;
        this.payload = payload;
        this.timeoutBudgetMillis = timeoutBudgetMillis;
    }

    public long requestId() { return requestId; }
    public String payload() { return payload; }
    public long timeoutBudgetMillis() { return timeoutBudgetMillis; }
}

public final class Response {
    private final long requestId;
    private final String payload;
    private final String error;

    public Response(long requestId, String payload, String error) {
        this.requestId = requestId;
        this.payload = payload;
        this.error = error;
    }

    public long requestId() { return requestId; }
    public String payload() { return payload; }
    public String error() { return error; }
}

public final class CancelRequest {
    private final long requestId;

    public CancelRequest(long requestId) {
        this.requestId = requestId;
    }

    public long requestId() { return requestId; }
}
```

In a real protocol, these classes require versioned serializers/deserializers, length limits, authentication context, and explicit status codes.

### PendingRequests handler

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingRequests extends ChannelInboundHandlerAdapter {
    private static final class Pending {
        final Promise<Response> promise;
        ScheduledFuture<?> timeout;

        Pending(Promise<Response> promise) {
            this.promise = promise;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private ChannelHandlerContext ctx;
    private long nextId = 1L;
    private long lateResponses;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Call this method on the Channel EventLoop.
    public io.netty.util.concurrent.Future<Response> send(
            String payload, long timeoutMillis) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "send must run on the Channel EventLoop"
            );
        }
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException(
                "timeoutMillis must be positive"
            );
        }

        Promise<Response> promise = ctx.executor().newPromise();

        if (!ctx.channel().isActive()) {
            promise.tryFailure(new ClosedChannelException());
            return promise;
        }

        long id = nextRequestId();
        Pending entry = new Pending(promise);

        // Register before writing so fast responses are never missed.
        pending.put(id, entry);

        entry.timeout = ctx.executor().schedule(
            () -> onTimeout(id, entry),
            timeoutMillis,
            TimeUnit.MILLISECONDS
        );

        promise.addListener(result -> {
            if (result.isCancelled()) {
                cancelLocal(id, entry, true);
            }
        });

        ChannelFuture write = ctx.writeAndFlush(
            new Request(id, payload, timeoutMillis)
        );

        write.addListener((ChannelFutureListener) result -> {
            if (!result.isSuccess() && pending.remove(id, entry)) {
                cancelTimer(entry);
                promise.tryFailure(result.cause());
            }
        });

        return promise;
    }

    private long nextRequestId() {
        for (;;) {
            long candidate = nextId++;
            if (candidate != 0L && !pending.containsKey(candidate)) {
                return candidate;
            }
        }
    }

    private void onTimeout(long id, Pending entry) {
        if (!pending.remove(id, entry)) {
            return;
        }

        entry.timeout = null;
        entry.promise.tryFailure(
            new TimeoutException("Request " + id + " timed out")
        );

        // CANCEL is best-effort; local timeout has already completed.
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(new CancelRequest(id));
        }
    }

    private void cancelLocal(long id, Pending entry,
                             boolean notifyPeer) {
        if (!pending.remove(id, entry)) {
            return;
        }

        cancelTimer(entry);

        if (notifyPeer && ctx.channel().isActive()) {
            ctx.writeAndFlush(new CancelRequest(id));
        }
    }

    private static void cancelTimer(Pending entry) {
        if (entry.timeout != null) {
            entry.timeout.cancel(false);
            entry.timeout = null;
        }
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (message instanceof Response) {
            Response response = (Response) message;
            Pending entry = pending.remove(response.requestId());

            if (entry == null) {
                // Unknown, duplicate, or late response.
                lateResponses++;
                return;
            }

            cancelTimer(entry);
            entry.promise.trySuccess(response);
            return;
        }

        ctx.fireChannelRead(message);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        failAll(new IllegalStateException(
            "PendingRequests handler removed"
        ));
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        failAll(cause);
        ctx.fireExceptionCaught(cause);
    }

    private void failAll(Throwable cause) {
        Map<Long, Pending> remaining = new HashMap<>(pending);
        pending.clear();

        for (Pending entry : remaining.values()) {
            cancelTimer(entry);
            entry.promise.tryFailure(cause);
        }
    }

    public int pendingCount() {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Read pending state on the EventLoop"
            );
        }
        return pending.size();
    }

    public long lateResponseCount() {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Read metrics on the EventLoop"
            );
        }
        return lateResponses;
    }
}
```

This example focuses on per-Channel ownership and state. Outbound encoders must support both `Request` and `CancelRequest`; inbound decoders must emit `Response`. If responses are reference-counted, the late/unknown branch must release them before dropping; here `Response` is a plain POJO so no release is required.

`send` requires invocation on the EventLoop. Public APIs callable from other threads must dispatch to `ctx.executor().execute(...)` before mutating the map; never access `HashMap` from multiple threads.

## 9. Why register before writing?

Suppose a client uses the wrong order:

```text
1. write request
2. server processes very quickly
3. response reaches client
4. client checks pending map -> entry not present yet
5. client drops response
6. client finally inserts entry and waits until timeout
```

This race happens even though TCP guarantees byte order on a connection. The response can arrive and be processed immediately after flushing the write, before the caller finishes registering the Promise.

Correct order:

```text
1. allocate ID + Promise
2. pending.put(ID, entry)
3. schedule timeout
4. write request
5. response/timeout/write-failure race on EventLoop
6. only the branch succeeding with remove(ID, sameEntry) completes the request
```

Scheduling the timer before writing also includes outbound queue wait time inside the response timeout. If a protocol intends the timer to start only after the write completes, schedule it inside the write listener—while adding a separate write deadline so requests cannot sit in the outbound queue forever.

## 10. Races among response, timeout, cancellation, and write failure

Four events can fire close together:

- Decoded response reaches the tracker.
- EventLoop executes the timer.
- Caller calls `Promise.cancel` from another thread.
- Write Future completes with failure.

The solution is not adding ad-hoc booleans everywhere. Establish **a single state owner** (the EventLoop) and use conditional removal.

| Winning event first | Action | Subsequent event |
|---|---|---|
| Response | Remove pending, cancel timer, `trySuccess` | Timeout/cancel/write failure finds entry gone, does nothing |
| Timeout | Remove pending, `tryFailure` timeout, send best-effort CANCEL | Response becomes late/unknown and is dropped |
| Caller cancel | Listener runs on EventLoop, removes pending, cancels timer, sends CANCEL | Late response is dropped |
| Write failure | Remove pending, cancel timer, `tryFailure` write cause | Timer/response finds no entry to complete |
| Channel close | Clear map, cancel timers, fail all Promises | Remaining callbacks find no entry |

Important detail: `Promise.cancel()` may be invoked from any thread; Netty Promises manage completion state safely and dispatch listeners onto the executor. All pending-map mutations must still execute on the EventLoop.

### Why require expected-entry removal?

If IDs are reused or an old callback lingers in the queue, a stale callback could remove a newer request sharing the same ID. `remove(id, entry)` guards against that bug. Because responses only carry IDs, also include session epochs/generations if the protocol allows ID reuse.

## 11. Local Future cancellation does not automatically cancel remote work

Three distinct actions exist:

1. **Caller cancels Future/Promise:** the caller no longer wants the local result.
2. **Client sends a CANCEL message:** the protocol asks the server to stop or discard the matching request's result.
3. **Server actually stops the work:** workers, databases, and external services must support cancellation and stop safely.

`promise.cancel(false)` affects only the local Promise. It **does not emit a TCP CANCEL packet** and cannot recall already-written bytes. Stopping server-side work requires an explicit protocol message.

Even when the server receives CANCEL, stopping immediately is never guaranteed:

- The request may not have reached the server yet.
- The server may have already finished and sent the response.
- The worker may be inside an API that ignores interrupts/cancellations.
- A transaction may have already committed and cannot roll back just because the client changed its mind.
- The cancel message may arrive after the response or after the connection closed.

**Cancellation is best-effort and cooperative.** APIs should distinguish outcomes like "cancel requested," "cancelled before commit," and "already completed" when business logic cares.

## 12. CancellationToken and safe stopping points on the server

The server passes a cancellation token through processing steps that can abort safely:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (isCancelled() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException();
        }
    }
}
```

Workers check the token at safe checkpoints:

```java
Result process(Request request, CancellationToken token) {
    token.throwIfCancelled();

    Data data = loadData(request.payload());

    token.throwIfCancelled();

    Result result = calculate(data);

    token.throwIfCancelled();
    return result;
}
```

`loadData` and `calculate` are illustrative domain functions. If a blocking call ignores interruption, cancellation takes effect only once it returns; configure timeouts on the underlying database, HTTP, or file I/O layers as well.

For transactions, define the **commit point**: before commit you can abort/rollback; after commit, return the completed result or provide a status query API. Never assume a token undoes already-committed side effects.

## 13. Server task registry and handling CANCEL

The server maintains a registry of active tasks, usually inside a per-Channel handler, paired with a shared bounded worker pool. The EventLoop owns the map; workers read immutable requests, check tokens, and dispatch results back to the EventLoop.

Simple structure:

```text
Map<RequestId, RunningRequest>

RunningRequest:
  CancellationToken token
  Future<?> workerFuture
  deadline / task metadata
```

Abbreviated handler example:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;

public final class ServerRequestHandler
        extends ChannelInboundHandlerAdapter {

    private static final class Running {
        final CancellationToken token = new CancellationToken();
        Future<?> workerFuture;

        void cancel() {
            token.cancel();
            if (workerFuture != null) {
                workerFuture.cancel(true);
            }
        }
    }

    private final ExecutorService workerPool;
    private final int maxInFlight;
    private final Map<Long, Running> running = new HashMap<>();

    public ServerRequestHandler(ExecutorService workerPool,
                                int maxInFlight) {
        this.workerPool = workerPool;
        this.maxInFlight = maxInFlight;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (message instanceof CancelRequest) {
            cancel(ctx, ((CancelRequest) message).requestId());
            return;
        }

        if (message instanceof Request) {
            start(ctx, (Request) message);
            return;
        }

        ctx.fireChannelRead(message);
    }

    private void start(ChannelHandlerContext ctx, Request request) {
        long id = request.requestId();

        if (running.containsKey(id)) {
            ctx.writeAndFlush(errorResponse(id, "DUPLICATE_REQUEST_ID"));
            return;
        }

        if (running.size() >= maxInFlight) {
            ctx.writeAndFlush(errorResponse(id, "OVERLOADED"));
            return;
        }

        Running task = new Running();
        running.put(id, task);

        try {
            task.workerFuture = workerPool.submit(() -> {
                Response response;

                try {
                    task.token.throwIfCancelled();

                    String value = processRequest(
                        request.payload(), task.token
                    );

                    task.token.throwIfCancelled();
                    response = successResponse(id, value);
                } catch (CancellationException cancelled) {
                    return;
                } catch (Exception failure) {
                    response = errorResponse(
                        id, safeErrorCode(failure)
                    );
                }

                Response completed = response;
                ctx.executor().execute(() -> {
                    boolean stillCurrent = running.remove(id, task);
                    if (stillCurrent &&
                            !task.token.isCancelled() &&
                            ctx.channel().isActive()) {
                        ctx.writeAndFlush(completed);
                    }
                });
            });
        } catch (RejectedExecutionException rejected) {
            running.remove(id, task);
            ctx.writeAndFlush(errorResponse(id, "OVERLOADED"));
        }
    }

    private void cancel(ChannelHandlerContext ctx, long id) {
        Running task = running.remove(id);
        if (task == null) {
            // CANCEL may arrive late after response was already sent.
            return;
        }

        task.cancel();
        // Future.cancel(true) does not guarantee all I/O or DB calls stop immediately.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelAll();
    }

    private void cancelAll() {
        for (Running task : running.values()) {
            task.cancel();
        }
        running.clear();
    }

    private String processRequest(String payload,
                                  CancellationToken token) {
        token.throwIfCancelled();
        return "processed:" + payload;
    }

    private Response successResponse(long id, String value) {
        return new Response(id, value, null);
    }

    private Response errorResponse(long id, String code) {
        return new Response(id, null, code);
    }

    private String safeErrorCode(Throwable failure) {
        return "PROCESSING_FAILED";
    }
}
```

`processRequest`, `successResponse`, `errorResponse`, and `safeErrorCode` are illustrative stubs to tailor to your protocol. `workerPool` must be a **bounded** executor; never use an unbounded queue for network requests.

### Why must worker completion return to the EventLoop?

Workers must never mutate `running` or invoke the business pipeline directly from worker threads. They return results via:

```java
ctx.executor().execute(() -> {
    // Verify task is still current and Channel is still active.
    // Only then write the response.
});
```

If CANCEL arrives before the completion callback, the task was removed and the response is discarded. If completion runs before CANCEL, the response may already be sent; the arriving CANCEL is simply a late message and cannot recall sent bytes.

## 14. Server-side deadlines and deadline propagation

Clients can include remaining budget in requests. The server:

1. Verifies the budget is valid and non-negative.
2. Clamps it to the service's maximum timeout.
3. Establishes a monotonic deadline upon receipt.
4. Computes remaining budget before calling dependencies.
5. Passes the reduced budget to the next downstream service.
6. Aborts or discards results if the deadline expires before committing or replying.

Example computing deadline during processing:

```java
long budgetMillis = Math.min(
    request.timeoutBudgetMillis(),
    MAX_SERVER_BUDGET_MILLIS
);

long budgetNanos = TimeUnit.MILLISECONDS.toNanos(budgetMillis);
long deadlineNanos = System.nanoTime() + budgetNanos;

// Before each processing step:
long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Server deadline exceeded");
}
```

This assumes `budget` was already validated and clamped; in production code, guard against overflow when converting units and adding deadlines using saturating arithmetic or sufficiently small maximum budgets.

When calling a downstream service, pass only the **remaining budget** rather than resetting to a default timeout:

```java
long remaining = deadlineNanos - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException();
}

downstreamClient.call(
    request,
    Math.max(1L, TimeUnit.NANOSECONDS.toMillis(remaining))
);
```

This illustrates a client API taking a relative timeout. Specify how sub-millisecond truncation is handled; clamping to at least 1 ms above must not be used to extend deadlines arbitrarily. Downstream services must still enforce their own maximum deadline policies.

### Deadlines and cancellation are related but distinct

An expired deadline is one reason to **request cancellation**; caller cancellation is another. A server can also reject a request for quota or policy reasons even with plenty of deadline left. Keep reason codes separate so metrics and error responses stay meaningful.

## 15. Handling late responses

A response arriving after its pending entry was removed is a **late or unknown response**. Never match it to another request and never push it to business handlers as a fresh response.

In `PendingRequests`, the missing-entry branch increments `lateResponses` and drops the response. In production protocols, you can classify further:

- **Late response:** ID belonged to a request that timed out or was canceled.
- **Duplicate response:** same ID already completed earlier.
- **Unknown ID:** ID was never registered on the current session.
- **Stale session:** response belongs to an older connection/epoch.
- **Malformed response:** ID/metadata violates schema or lacks required fields.

### Tombstones for expired requests

To distinguish late responses from unknown IDs, you can keep a **bounded tombstone cache with TTL**:

```text
recentlyExpired:
  requestId -> terminal reason + expiry time

On timeout/cancel:
  remove pending
  add bounded tombstone

On response:
  if pending exists: complete
  else if tombstone exists: count as late/duplicate
  else: count as unknown
```

Never retain tombstones indefinitely. At millions of requests per second, an unbounded cache becomes a memory leak. Use TTLs, maximum entry caps, eviction, and aggregate metrics; never store payloads or secrets in tombstones.

### Release reference-counted late responses when dropping

Here `Response` is a POJO. If the decoder emits reference-counted messages such as `ByteBuf`, `ByteBufHolder`, or custom wrappers with ownership, the tracker must release them when dropping late responses:

```java
ReferenceCountUtil.release(lateMessage);
```

For non-reference-counted objects, this helper does nothing. Never release a message whose ownership was already passed downstream, and never double-release after a base handler auto-releases.

## 16. Never reuse request IDs prematurely

Suppose request ID 42 times out and the client reuses ID 42 for a new request. A delayed response for the old request still carries ID 42; the client could match the stale response to the new request. This is a severe correctness bug.

Prevention:

- Monotonically increasing sequence IDs per session, never reused while the connection lives.
- Combine a session/connection epoch with the sequence ID.
- Use UUIDs / 128-bit correlation IDs when spanning multiple connections or processes.
- On wraparound, check for collisions and generations.
- Never use a plain request ID as a business idempotency key.

A protocol can encode correlation IDs as `(sessionEpoch, sequence)`. Responses echo both parts. Across reconnects, a new epoch prevents stale responses from older sessions from matching new requests.

## 17. CANCEL messages are best-effort and have their own races

Sending `CancelRequest(requestId)` does not guarantee the server receives it before finishing. Possible orderings:

```text
A. CANCEL reaches server before REQUEST
   - Server may not recognize the ID yet.
   - When REQUEST arrives later, unless the protocol remembers early cancels, the server runs it.

B. REQUEST arrives first; CANCEL arrives while worker runs
   - Server marks cancellation token.
   - Worker stops at a safe checkpoint.

C. Server finishes and sends RESPONSE before CANCEL
   - Response may already be at client or in transit.
   - CANCEL arrives late; server cannot recall sent results.

D. Channel closes before CANCEL flushes
   - No guarantee server receives cancel.
   - Server needs its own deadline so tasks do not run forever.
```

Within a single TCP connection, bytes arrive in send order, yet cancellation might travel over another connection, through a proxy, or via a separate control plane where ordering across paths is not preserved. If the protocol requires remembering a CANCEL arriving ahead of its REQUEST, the server needs bounded tombstone/sequence state; otherwise specify that CANCEL applies only to requests already admitted.

### Do you need CANCEL_ACK?

When business workflows need to know the cancellation outcome, define:

```text
CANCEL_ACK:
  requestId
  status = CANCEL_ACCEPTED
         | ALREADY_COMPLETED
         | UNKNOWN_REQUEST
         | CANNOT_CANCEL
```

`CANCEL_ACK` reports only what the server knew when replying. If the server returns `CANCEL_ACCEPTED`, document clearly whether that means "marked requested," "worker stopped," or "side effects rolled back." Never use an ambiguous "cancelled" status for all three stages.

## 18. Retries after timeout and idempotency

A timeout leaves the outcome **uncertain**, not proven unexecuted. Retries must therefore follow business semantics.

| Operation type | Retry after timeout |
|---|---|
| Idempotent data read | Usually safe to retry within deadline/load budgets |
| Idempotent state write setting same value | Safe if contract guarantees idempotency |
| Creating orders / payments / money transfers | Never retry blindly; require idempotency key and deduplication |
| Sending emails/notifications | Can duplicate side effects; require event ID/dedup |
| Incrementing counters or appending events | Non-idempotent without an operation key |
| Committed transaction whose response was lost | Query status by operation ID |

**Request IDs and idempotency keys are different:**

- Request ID correlates one request–response exchange on a connection/session.
- Idempotency key identifies **one logical business operation** across retries and reconnects.
- On retry, normally allocate a new request ID while preserving the same idempotency key.
- Server stores outcomes or state keyed by principal + idempotency key with appropriate retention.
- If the same key arrives with a different payload, reject as a conflict rather than executing a new operation.

Never promise "exactly-once delivery" purely from TCP, retries, or request IDs. Build **at-most-once execution effects** through deduplication and transactional state when required, and expose status-query APIs when clients face uncertain outcomes.

## 19. Channel close and cleaning up all pending state

When a Channel closes, pending requests on that Channel can never receive replies over that old connection. The handler must:

1. Clear the pending map.
2. Cancel all timers.
3. Fail all Promises with a connection/closed error.
4. Remove unnecessary cancellation callbacks/metadata.
5. Cancel or issue best-effort cancellations for locally owned tasks.
6. Release ByteBufs/holders sitting in application queues.
7. Never write new responses or requests onto a closed Channel.
8. Record metrics for impacted requests.

`PendingRequests.failAll(...)` clears the map before completing Promises so listener callbacks do not see stale entries and re-run cleanup.

### Reconnect creates a new session

Never automatically migrate old pending requests onto a new Channel. Per request:

- If guaranteed not yet written to the network, you may start a fresh attempt per policy.
- If written without a response, remote state is **unknown**.
- If the operation is idempotent, retry with the same idempotency key.
- If non-idempotent, query state before retrying.
- On reconnect, establish a new session epoch / request correlation space.

## 20. Timeout timers at scale

Scheduling one task per request is straightforward and works well for many applications. At millions of concurrent requests, however, timer tasks and cancellations consume noticeable memory and CPU.

Mitigations:

- Cap maximum in-flight requests per Channel and per service.
- Cancel timers immediately on response, write failure, cancel, or close.
- Never instantiate a new `HashedWheelTimer` per request or per Channel.
- Switch to a shared timer wheel/scheduler only when profiling proves EventLoop scheduled tasks are a bottleneck.
- For vast numbers of deadlines, bucket timers or use a bounded deadline heap.
- Never scan the entire pending map on every event loop tick.
- Emit metrics for pending count, scheduled timers, timeout rate, and late response rate.
- Under overload, reject early rather than buffering unbounded queues.

`IdleStateHandler` tracks Channel-level read/write inactivity; it **does not replace per-request response timeouts**, because traffic from other requests keeps the Channel active while one specific request hangs.

## 21. Backpressure and capping pending requests

A client can send requests faster than a server processes them. The pending map grows continuously, holding Promises, timers, trace contexts, and metadata—and even more memory if payloads/ByteBufs are retained.

Recommended bounds:

- `maxPendingRequestsPerChannel`.
- `maxPendingRequestsPerClient` or per tenant.
- `maxPendingBytes` for unwritten/pending requests.
- Bounded server-side worker queues.
- `channel.isWritable()` and write-buffer watermarks to throttle outbound writes.
- Request admission control rejecting with an overload status.
- Deadlines measured from submission time, including queue wait time.
- Timer cancellation and cleanup on rejection/cancellation.

Never let a request sit in a queue past its deadline and then send/run it anyway. Before a worker starts, check remaining budget; if expired, skip execution and return deadline-exceeded.

### Write watermarks are not hard memory caps

`Channel.isWritable()` reflects pending outbound bytes relative to Channel watermarks. It does not measure application queues, worker queues, or bytes held in business objects. Maintain explicit quotas on request counts and bytes.

When a Channel becomes unwritable, producers can pause, buffer in a bounded queue, or fail fast. When writability returns, `channelWritabilityChanged` is the hook to resume producers per policy. Never spawn unbounded timers or ByteBuf queues waiting for writability.

## 22. Netty timeouts and where to configure them

Built-in mechanisms:

| Mechanism | API | Scope |
|---|---|---|
| TCP connect timeout | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Connection establishment duration |
| TLS handshake timeout | `SslHandler.setHandshakeTimeoutMillis` | TLS handshake phase |
| Write timeout | `WriteTimeoutHandler` | Single incomplete outbound write |
| Idle timeout | `IdleStateHandler` | Channel inbound/read/write inactivity |
| Response timeout | Promise + `EventExecutor.schedule` | One specific request |
| End-to-end deadline | Application protocol | Total budget across hops |

Client configuration example:

```java
Bootstrap bootstrap = new Bootstrap()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(
                new WriteTimeoutHandler(5, TimeUnit.SECONDS)
            );
            ch.pipeline().addLast(
                new IdleStateHandler(
                    30, 0, 0, TimeUnit.SECONDS
                )
            );
            // Add TLS and protocol codecs in proper order.
        }
    });
```

These values are illustrative. `IdleStateHandler(30,0,0)` watches reader-idle; a Channel may remain active with other traffic while one request hangs, so per-request response timeouts are still necessary. Write timeouts do not confirm server processing.

For `SslHandler`, set an appropriate handshake timeout using your Netty version's API and close the connection when handshakes fail or expire. Never wait for handshakes with `sync()` inside the EventLoop.

## 23. EmbeddedChannel: testing responses and cancellation

`EmbeddedChannel` tests pending state and outbound messages without sockets. The test below omits encoders/decoders; `Request` and `CancelRequest` appear outbound as POJOs, and `Response` is injected directly into the pipeline.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;

public final class PendingRequestEmbeddedCheck {
    public static void main(String[] args) {
        PendingRequests tracker = new PendingRequests();
        EmbeddedChannel channel = new EmbeddedChannel(tracker);

        try {
            Future<Response> result =
                tracker.send("lookup", 10_000);

            Object outbound = channel.readOutbound();
            if (!(outbound instanceof Request)) {
                throw new AssertionError("Expected Request outbound");
            }

            Request request = (Request) outbound;

            channel.pipeline().fireChannelRead(
                new Response(request.requestId(), "found", null)
            );
            channel.runPendingTasks();

            if (!result.isSuccess() ||
                    !"found".equals(result.getNow().payload())) {
                throw new AssertionError("Response not correlated");
            }

            if (tracker.pendingCount() != 0) {
                throw new AssertionError("Pending entry remains");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

### Cancellation test

```java
PendingRequests tracker = new PendingRequests();
EmbeddedChannel channel = new EmbeddedChannel(tracker);

try {
    Future<Response> future =
        tracker.send("slow-operation", 10_000);

    Object request = channel.readOutbound();
    if (!(request instanceof Request)) {
        throw new AssertionError("Request missing");
    }

    future.cancel(false);
    channel.runPendingTasks();

    Object cancel = channel.readOutbound();
    if (!(cancel instanceof CancelRequest)) {
        throw new AssertionError("Expected protocol CANCEL");
    }

    if (tracker.pendingCount() != 0) {
        throw new AssertionError("Cancelled request still pending");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

This test verifies local state and outbound CANCEL emission; **it does not prove the server received it or stopped work**. In a real pipeline, the encoder serializes `CancelRequest` into bytes.

### Channel close test

Create one or more pending requests, close `EmbeddedChannel`, and verify:

- Promises fail with a connection-closed error.
- Pending map count drops to 0.
- Scheduled timeouts are canceled.
- No CANCEL/response is written onto the closed Channel unless policy defines a separate control channel.
- Any application-owned ByteBufs are released.

## 24. Testing timeouts and races deterministically

Do not rely on arbitrary `Thread.sleep` calls to test timeouts. Unit tests need deterministic time control.

One approach abstracts the scheduler:

```java
public interface TimeoutScheduler {
    Cancellable schedule(Runnable task, long delayNanos);
}

public interface Cancellable {
    boolean cancel();
}
```

Production code wraps `ctx.executor().schedule(...)`. Test implementations keep callbacks in a priority queue and run them only when the test invokes `advanceBy(...)`. This enables deterministic triggering of:

- Timeout before response.
- Response before timeout.
- Cancel before either.
- Write failure after timeout already won.
- Channel close while timers are pending.

`EmbeddedChannel.runScheduledPendingTasks()` executes scheduled tasks due according to the embedded loop's real clock; do not mistake it for an arbitrary virtual-time API unless the test controls the clock. Keep a short integration test to verify real wiring, while using a fake scheduler for race unit tests.

### Required race test matrix

| Race | Outcome to verify |
|---|---|
| Response and timeout ready together | Only one branch removes/completes successfully |
| Caller cancels right as response arrives | Promise gets exactly one terminal outcome |
| Write failure after timeout | Timeout is not overwritten by write error |
| Response after cancel | Late response dropped, Promise not revived |
| Channel close with multiple pending requests | All Promises fail, all timers canceled |
| CANCEL reaches server after response | Already-completed result unchanged |
| Worker finishes after server CANCEL | Callback checks task identity/token and drops |
| Worker submit rejected | Entry removed and overload/failure returned |
| Duplicate ID of active request | Duplicate rejected without overwriting active task |
| Retry with same idempotency key | No duplicate side effect |
| Reconnect followed by old session response | Never matches new session's pending map |
| Request times out in server queue | Task skipped before starting once deadline expires |

For hard-to-reproduce races, use fake schedulers/executors and controlled barriers rather than polling loops or long sleeps.

## 25. Observability and operations

Metrics and logs should distinguish timeouts, cancellations, and late responses:

| Metric | Purpose |
|---|---|
| Pending requests gauge | Detect requests held too long |
| Request timeout count/rate | Measure deadline breaches |
| Caller cancellation count | Measure client-initiated cancellations |
| Remote CANCEL sent/received/accepted | Compare cancel requests vs. server handling |
| Late/unknown/duplicate response count | Detect slow servers or protocol mismatches |
| Write failure count | Separate outbound errors from response timeouts |
| Channel-close pending count | Measure requests impacted by disconnects |
| Server task queue depth/rejections | Detect worker overload |
| Cancellation latency | Time from CANCEL until worker stops |
| Deadline remaining at each hop | Identify downstream hops exhausting budgets |
| Idempotency duplicate count | Track retries and deduplication |

Logs should include request ID, session epoch, operation name, timeout budget, terminal reason, and trace ID. Never log payloads, tokens, or sensitive data. Avoid high-cardinality labels like request ID or Channel ID in metrics; keep those in logs and traces.

When investigating a timeout, ask:

- Was the request written to the Channel?
- Did the write future succeed or fail?
- Did the server receive the request?
- When did the server queue/worker start and finish?
- Was CANCEL sent/received?
- Did the server commit side effects?
- Did the response arrive late or get lost?
- Did retries reuse the same idempotency key?

## 26. Common anti-patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Assuming timeout means server did not run | Retries can duplicate side effects | Unknown outcome, idempotency/status query |
| Canceling local Future only | Server keeps running | Protocol CANCEL + cooperative token |
| Assuming CANCEL stops worker immediately | Side effects may still complete | Cancellation checkpoints and transaction boundaries |
| Registering pending after write | Fast responses treated as unknown | Register before write |
| Matching responses by send order | Breaks on multiplexing/out-of-order replies | Correlation IDs |
| Reusing request IDs prematurely | Late response matches newer request | Session epoch / non-reused sequences |
| Using wall clock for elapsed timeouts | Clock jumps distort timeouts | Monotonic clocks/schedulers |
| Resetting timeout at every service | End-to-end latency exceeds budget | Propagate remaining deadline |
| Leaving timers uncanceled after response | Retains redundant tasks/metadata | Cancel timer on every terminal path |
| Failing to clean up on Channel close | Leaks Promises, timers, pending state | Fail all and cancel timers |
| Unbounded pending map / worker queue | OOM under overload | Admission control and bounded queues |
| Sending CANCEL and assuming completed | Confuses requested with accepted/completed | `CANCEL_ACK` with explicit semantics |
| Blindly retrying non-idempotent requests | Duplicate payments/orders/events | Idempotency key + deduplication |
| Calling `sync`/`await` in EventLoop | Stalls I/O across Channels | Listeners and scheduled callbacks |
| Worker mutating pending map directly | Data races | Dispatch completion back to EventLoop |
| Ignoring late responses | ByteBuf leaks or wrong handling | Drop with metrics and proper release |
| Retaining tombstones forever | Unbounded memory growth | TTL and bounded cache |
| Starting timeout after write with no write deadline | Requests stall in outbound queue forever | End-to-end deadline + write timeout |
| Using request ID as authentication | Peers can spoof/cancel requests | Bind session/principal and authorize |
| Treating `Future.cancel(true)` as DB rollback | Committed side effects persist | Transaction semantics and status queries |

## 27. Practice exercises

### Exercise A — Distinguishing timeouts

For an RPC over TLS, configure connect timeout, handshake timeout, write timeout, response timeout, and end-to-end deadline. Explain which timer starts first and which timers can expire while others remain active.

### Exercise B — Pending map

Implement `PendingRequests` with 100 concurrent requests on one Channel. Return responses in random order. Verify every Promise receives the matching response by request ID.

### Exercise C — Response/timeout race

Inject a fake scheduler to trigger timeout immediately before and immediately after injecting a response into the pipeline. Ensure a single terminal outcome and an empty map afterward.

### Exercise D — Local cancel and protocol CANCEL

Cancel a Promise from a thread outside the EventLoop. Verify the listener dispatches onto the EventLoop, removes the pending entry, and writes `CancelRequest` outbound. Explain why this still does not prove the server stopped.

### Exercise E — Cooperative server cancellation

Build a worker with multiple cancellation checkpoints. Send CANCEL before the worker starts, mid-computation, and after transaction commit. Define the protocol outcome for each case.

### Exercise F — Late response

Let a request time out, then inject a response with the same ID. Verify the client drops it, increments the late metric, and completes no other request. If the response holds a ByteBuf, verify proper release.

### Exercise G — Channel close

Create several pending requests and close `EmbeddedChannel`. Verify all Promises fail, scheduled tasks are canceled, and pending count drops to 0.

### Exercise H — Retry/idempotency

Simulate a server committing an operation whose response was dropped. The client retries with a new request ID and the same idempotency key. Verify the server returns the stored result instead of executing a second side effect.

### Exercise I — Deadline propagation

Chain services A → B → C. Have each service consume part of the budget and forward the remaining budget downstream. Verify total elapsed time does not reset to a fresh timeout at each hop.

### Quick Q&A

1. **Does a timeout prove the server never ran?** No.
2. **What is a Request ID used for?** Matching responses to requests.
3. **Can responses be matched by send order?** Only if the protocol enforces strict serialization; multiplexing generally requires IDs.
4. **Why register pending before writing?** To avoid fast responses arriving before the entry exists.
5. **Does local `Future.cancel` send CANCEL?** Not automatically.
6. **Does CANCEL guarantee immediate worker termination?** No; cancellation is cooperative.
7. **Which clock should timeouts use?** A monotonic clock.
8. **Should `System.nanoTime` be sent to another machine?** No; clock domains differ across machines.
9. **What does deadline propagation pass?** Remaining budget or a wall-clock deadline under a clock-skew policy.
10. **Is a successful write Future a business response?** No.
11. **How should responses arriving after timeout be handled?** Drop/record as late; never match to new requests.
12. **Can IDs be reused immediately after timeout?** Unsafe if late responses can still arrive.
13. **Must tombstones be bounded?** Yes, using TTL and max size.
14. **What must Channel close do?** Fail pending requests, cancel timers, and clean up tasks/resources.
15. **Does `Future.cancel(true)` roll back a DB?** No.
16. **Is retrying a payment after timeout safe?** Only with proper idempotency/deduplication semantics.
17. **What does `CANCEL_ACK` mean?** Defined by contract; distinguish accepted, stopped, and already completed.
18. **Can a worker mutate the pending map?** No; dispatch completion back to the EventLoop.
19. **Does `IdleStateHandler` replace response timeouts?** No; it monitors Channel-level inactivity.
20. **What happens if the pending map is unbounded?** Memory exhaustion; enforce admission control.
21. **What is the risk of starting timeouts only after write with no write deadline?** Outbound queues can stall requests indefinitely.
22. **Can response and timeout racing complete a request twice?** Not if state transitions/removals/Promise completions are properly guarded.
23. **Does `EmbeddedChannel` prove remote cancellation?** No; it tests local pipeline/state only.
24. **How should a timeout outcome be represented when side effects are uncertain?** Outcome unknown, requiring status query or idempotent retry.

## 28. Timeout and cancellation design checklist

- [ ] Distinguish connect, TLS handshake, write, response, idle, and end-to-end deadlines.
- [ ] Protocol includes request ID / correlation ID and clear session scope.
- [ ] Pending entries are registered before writing.
- [ ] Pending maps and timers are managed on the EventLoop.
- [ ] Timeouts use schedulers/monotonic time, never wall clocks for elapsed durations.
- [ ] Every terminal path removes the matching entry and completes the Promise once.
- [ ] Late/unknown/duplicate responses are dropped, metered, and released if reference-counted.
- [ ] Request IDs are never reused early; epochs/generations used where needed.
- [ ] Local cancellation is distinguished from protocol CANCEL and remote work cancellation.
- [ ] Servers maintain per-Channel/session task registries, bounded worker pools, and cooperative tokens.
- [ ] Worker completions return to the EventLoop and check task identity/Channel state.
- [ ] Deadlines/budgets are clamped and propagated downstream.
- [ ] Retries use idempotency keys/deduplication for non-idempotent side effects.
- [ ] Channel close fails pending promises, cancels timers, and cleans retained resources.
- [ ] Pending requests, worker queues, timers, and tombstones are all bounded.
- [ ] Backpressure and overload policies reject early rather than queuing indefinitely.
- [ ] Never block the EventLoop with sleep/sync/await.
- [ ] `EmbeddedChannel` tests cover responses, cancel, timeouts, late responses, and closes.
- [ ] Integration tests cover disconnects, retries, server cancellation, and deadline propagation.
- [ ] Metrics distinguish timeouts, write failures, cancellations, late responses, and server overload.

## 29. Summary

**Timeouts cap how long callers wait; cancellation requests stopping work; late responses are results arriving after callers already finished the request.** These three concepts need a unified protocol contract with request IDs, pending maps, deadlines, CANCEL semantics, cleanup, and idempotency.

In Netty, let the EventLoop own per-Channel state, register pending entries before writing, use monotonic schedulers, and guarantee only one terminal transition wins across response, timeout, cancel, write failure, and close. Local Future cancellation does not automatically stop remote work; servers need cooperative cancellation and their own deadlines. Late responses must be recognized and safely dropped. For side-effecting operations, timeouts can leave outcomes unknown, so retries need idempotency keys and status-query APIs. Combining in-flight bounds, backpressure, cleanup, and `EmbeddedChannel` race tests keeps Netty protocols reliable when networks lag, clients disconnect, or servers finish late.
