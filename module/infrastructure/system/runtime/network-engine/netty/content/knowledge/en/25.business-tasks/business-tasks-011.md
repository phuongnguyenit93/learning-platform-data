# Bounding Downstream Dependencies with Semaphores or Finite Pools in Netty

## 1. Why Netty should not send unbounded tasks to downstream dependencies

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous clients/servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, and practice managing `ByteBuf`, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`. A crucial aspect of business tasks is: **a server receiving requests very fast does not mean the database, payment API, or internal backend service can process them just as fast**.

For example, a WebSocket server receives 2,000 requests/second, while an external lookup API can sustain only ~80 concurrent requests while meeting its latency SLA. If every request goes straight into an `ExecutorService` with an unbounded queue, pending tasks pile up rapidly. The consequences are:

- Consuming large amounts of heap/direct memory to hold requests, buffers, callbacks, and queued objects.
- Rising p95/p99 latency because requests wait in queues before actually starting.
- When downstream slows down further, the server keeps accepting more requests, prolonging recovery time.
- Synchronized retries can overload downstream even harder.
- One client group or one business workload starves the capacity of other services.

The foundational solution is placing a **controlled resource limit (bulkhead/concurrency limit)** right before accessing a downstream dependency:

1. With asynchronous APIs: use `Semaphore.tryAcquire()` to bound the number of actually active calls.
2. With blocking SDKs: offload work to a **bounded pool** with explicit thread counts, queue capacity, and rejection policy.
3. For every approach: enforce per-channel/global quotas, timeouts, cleanup, overload signals, and metrics.

**Lesson goal:** establish invariants and implementations so that when downstream slows down, Netty **throttles or rejects load promptly**, rather than letting buffers/tasks grow unboundedly or blocking the `EventLoop`.

## 2. Distinguishing concurrency limit, queue limit, and rate limit

Three limits solve different problems:

| Mechanism | What it bounds | Example | What it does not solve alone |
| --- | --- | --- | --- |
| **Concurrency limit** | Number of operations actively occupying downstream resources | Max 16 concurrent DB calls | Request creation rate/s and queuing before the semaphore |
| **Queue limit** | Number of accepted requests not yet executing | Allow at most 64 waiting tasks | Total data volume if each request is huge |
| **Rate limit** | Number of request starts within a time window | 200 requests/second | Concurrent in-flight calls when latency rises |
| **Per-client/tenant quota** | Load from one specific source | Max 4 in-flight requests per channel | Aggregate load across many channels |
| **Deadline/timeout** | Maximum lifetime permitted per contract | 2 seconds to respond | Whether the backend work actually stopped |

Example: downstream processes 100 requests/second in steady state. If processing latency climbs from 100 ms to 1 second, the same arrival rate produces far more concurrent requests. **Rate limiting alone does not protect concurrency** when latency fluctuates.

Approximation from Little's Law in steady state:

```text
L ≈ λ × W

L = average requests in the system
λ = completion throughput (requests/second)
W = average time in the system (seconds)

Example: 150 req/s × 0.20 s ≈ 30 concurrent requests.
```

This is a capacity reasoning tool, **not a reason to set the semaphore equal to the exact calculated value**. Leave headroom for traffic bursts, long-tail latency distributions, downstream saturation, and internal quotas. Always measure under realistic workloads.

## 3. Path of a business request through Netty

```mermaid
flowchart LR
    C["TCP/WSS Client"] --> N["Netty decoder<br/>Channel EventLoop"]
    N --> A{"Check quota<br/>and admission"}
    A -->|"No capacity"| R["BUSY / retry-later<br/>or reject"]
    A -->|"Admitted"| B["Downstream task<br/>async client / worker pool"]
    B --> D["DB / REST API / cache"]
    D --> B
    B --> E["Callback to EventLoop<br/>complete response"]
    E --> W{"Channel active<br/>and writable?"}
    W -->|Yes| O["Send response"]
    W -->|No| X["Close / discard response<br/>per policy"]
```

The critical boundary is **admission**: do not allocate thousands of futures, tasks, or `ByteBuf`s first and check the semaphore afterward. When load exceeds budget, reject or shed demand **before** allocating expensive resources.

For request-response over one TCP connection, decide whether the protocol requires responses **in request order** or permits out-of-order completion paired by request ID. The pattern in this lesson demonstrates independent requests correlated via application IDs if needed; it **does not preserve response order automatically** when downstream runs in parallel.

## 4. Things you must never do on the EventLoop

An `EventLoop` serves I/O and handlers for many channels. Blocking one callback inflicts latency on every channel sharing that EventLoop.

```java
// WRONG: blocks EventLoop waiting for a permit.
semaphore.acquire();
try {
    String response = blockingDatabase.fetch(request);
    ctx.writeAndFlush(encode(response));
} finally {
    semaphore.release();
}
```

The snippet above has **two severe bugs**:

- `Semaphore.acquire()` blocks when no permit is free: if called on the EventLoop, other channels cannot be served on time.
- `blockingDatabase.fetch()` executes right on the EventLoop: even after acquiring a permit, the database operation can block for hundreds of milliseconds or several seconds.

Another frequently overlooked bug:

```java
// WRONG on EventLoop if executor uses CallerRunsPolicy:
blockingPool.execute(() -> blockingDatabase.fetch(request));
// When pool queue is full, CallerRunsPolicy can run the task right on
// the thread calling execute() — which is the EventLoop!
```

**Rules:**

- Inside Netty handlers perform only fast operations: validate, `tryAcquire()`, bounded enqueue, attach listeners.
- Use non-blocking async APIs when available; for blocking SDKs, use a dedicated bounded pool.
- When quota is exhausted, **never block waiting on the semaphore on the EventLoop**. Return an overload error, pause the source, or place into a genuinely bounded queue.
- Never call `future.get()`, `await()`, or `sync()` to wait for business logic from the EventLoop.

## 5. Semaphore: bounding truly concurrent calls

`java.util.concurrent.Semaphore` manages a count of **permits**. With N permits, at most N operations can hold permits concurrently provided every path obeys the acquire/release contract.

Example:

```java
import java.util.concurrent.Semaphore;

// A shared limiter for Channels calling the same downstream.
Semaphore paymentSlots = new Semaphore(16);

if (!paymentSlots.tryAcquire()) {
    // Do not wait; reject immediately or signal server overload.
    return;
}

try {
    // Start one call to the payment service.
} finally {
    // Only release after the call has genuinely ended.
    paymentSlots.release();
}
```

This is a **conceptual pattern**, not a complete asynchronous example: placing `release()` directly in `finally` right after initiating an async request returns the permit prematurely while backend I/O is still running.

### 5.1. Clearly defining "a permit is held"

A proper contract for async downstream calls:

```text
tryAcquire() succeeds
  → initiate or admit exactly one downstream operation
  → hold permit for the entire duration the operation remains active
  → completion/failure is confirmed
  → release() exactly once
```

If a request times out at the application layer after 1 second while the SDK keeps running for another 8 seconds, **do not prematurely release the permit at timeout** and admit the (N+1)th call. Actual concurrency would exceed the N cap. There are two choices:

1. Hold the permit until the call truly finishes, while configuring **independent transport/backend timeouts** guaranteeing a terminal outcome.
2. Cancel the call using the client's API and release the permit only once cancellation confirms the task no longer occupies the bounded resource.

Calling `CompletableFuture.cancel(true)` alone does not always terminate an underlying HTTP connection, SQL statement, or running task. Verify the downstream library's cancellation contract first.

### 5.2. Fair vs. non-fair semaphores

`new Semaphore(16)` is non-fair by default. `new Semaphore(16, true)` enables fair ordering for waiting threads **per API rules**; however:

- For zero-timeout `tryAcquire()`, Java permits barging ahead of queued waiters even when fairness is enabled. Thus the fairness flag creates no application request queue for `tryAcquire()`.
- Never use fairness as an excuse to call blocking `acquire()` on the EventLoop.
- Fairness across tenants, channels, or task types requires a dedicated scheduler/quota, not merely a boolean flag on `Semaphore`.

With a **fail-fast admission** model, a default semaphore with `tryAcquire()` is usually straightforward; what matters most is permit count and the rejection policy.

## 6. Complete example: Netty WebSocket calling an async downstream

Suppose clients send a `TextWebSocketFrame` containing a lookup key. The server calls an internal HTTP client that already has an asynchronous API. We want to:

- Limit the entire server to at most 16 active calls to this API.
- Limit each Channel to at most 4 accepted requests not yet finished downstream.
- Enforce a business response deadline so clients do not wait forever.
- Never block `EventLoop` and never hold `WebSocketFrame` across callbacks.
- Return the permit **exactly once** when the call genuinely finishes.
- If the client disconnects, drop the response while still managing the permit per downstream lifetime.

The example uses `CompletionStage<String>`. The contract of `AsyncCatalogClient.lookup(key)` is: **the stage completes only when the underlying downstream call actually ends**, not merely when a wrapper timeout fires while underlying I/O keeps running.

### 6.1. Downstream dependency interface

```java
import java.util.concurrent.CompletionStage;

public interface AsyncCatalogClient {

    // Must enforce connection/read/request timeouts on the HTTP/DB client itself.
    // CompletionStage completes when the request actually stops holding resources.
    CompletionStage<String> lookup(String key);
}
```

### 6.2. Handler with semaphore and per-Channel limit

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedCatalogHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private static final int MAX_REQUEST_BYTES = 1024;
    private static final int MAX_RESPONSE_CHARS = 4096;
    private static final int PER_CHANNEL_LIMIT = 4;
    private static final long RESPONSE_DEADLINE_MS = 2500;

    // Shared server-wide across Channels using the same downstream.
    private final Semaphore globalSlots;
    private final AsyncCatalogClient backend;

    // Mutable fields accessed only from this Channel's EventLoop.
    private final Set<Call> active = new HashSet<>();
    private boolean stopped;

    private static final class Call {
        ScheduledFuture<?> deadline;
        boolean replied;
    }

    public LimitedCatalogHandler(
            Semaphore globalSlots, AsyncCatalogClient backend) {
        this.globalSlots = Objects.requireNonNull(globalSlots);
        this.backend = Objects.requireNonNull(backend);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        // Check before creating String or starting downstream call.
        if (frame.content().readableBytes() > MAX_REQUEST_BYTES) {
            respond(ctx, "ERROR|request_too_large");
            return;
        }

        if (active.size() >= PER_CHANNEL_LIMIT) {
            respond(ctx, "BUSY|channel_limit");
            return;
        }

        // Never block waiting for permit on EventLoop.
        if (!globalSlots.tryAcquire()) {
            respond(ctx, "BUSY|downstream_limit");
            return;
        }

        // Text below is independent of inbound ByteBuf.
        // SimpleChannelInboundHandler auto-releases frame.
        String key = frame.text();
        Call call = new Call();
        active.add(call);

        try {
            call.deadline = ctx.executor().schedule(
                    () -> onResponseDeadline(ctx, call),
                    RESPONSE_DEADLINE_MS, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException shuttingDown) {
            active.remove(call);
            globalSlots.release();
            ctx.close();
            return;
        }

        CompletionStage<String> stage;
        try {
            stage = Objects.requireNonNull(
                    backend.lookup(key), "backend stage");
        } catch (RuntimeException failure) {
            globalSlots.release();
            completeOnEventLoop(ctx, call, null, failure);
            return;
        }

        stage.whenComplete((value, failure) -> {
            // Actual downstream completion is the point to release permit.
            // Callback runs exactly once for this stage.
            globalSlots.release();

            // Stage may complete on another I/O thread/worker.
            // Per-channel state is mutated only on EventLoop.
            try {
                ctx.executor().execute(
                        () -> completeOnEventLoop(
                                ctx, call, value, failure));
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop no longer accepting tasks: send no response.
                // Permit already released; no ByteBuf retained.
                // channelInactive/handlerRemoved handles state cleanup.
            }
        });
    }

    // EventLoop: response deadline expired, does not assert backend stopped.
    private void onResponseDeadline(
            ChannelHandlerContext ctx, Call call) {
        if (!stopped && active.contains(call) && !call.replied) {
            call.replied = true;
            respond(ctx, "ERROR|downstream_timeout");
        }
        // Do NOT remove call and do NOT release global permit here:
        // downstream may still be running.
    }

    // Runs on EventLoop, never directly inside worker callback.
    private void completeOnEventLoop(
            ChannelHandlerContext ctx, Call call,
            String value, Throwable failure) {

        if (!active.remove(call)) {
            return; // Channel cleaned up, or response already handled.
        }
        if (call.deadline != null) {
            call.deadline.cancel(false);
        }
        if (stopped || call.replied || !ctx.channel().isActive()) {
            return; // Response already timed out or Channel closed.
        }

        call.replied = true;
        if (failure != null) {
            respond(ctx, "ERROR|downstream_failed");
        } else if (value == null || value.length() > MAX_RESPONSE_CHARS) {
            respond(ctx, "ERROR|invalid_response");
        } else {
            respond(ctx, "OK|" + value);
        }
    }

    private void respond(ChannelHandlerContext ctx, String text) {
        if (!ctx.channel().isActive()) {
            return;
        }

        // Do not buffer unbounded error replies when transport is saturated.
        // Example chooses to close if unwritable.
        if (!ctx.channel().isWritable()) {
            ctx.close();
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame(text))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private void stop() {
        stopped = true;
        for (Call call : active) {
            if (call.deadline != null) {
                call.deadline.cancel(false);
            }
        }
        active.clear();
        // Do NOT release globalSlots here. Calls actually started
        // on backend will return their permits when stages finish.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.handlerRemoved(ctx);
    }
}
```

When building pipelines, share one `Semaphore` across all Channels hitting the same dependency; **do not create a new semaphore inside each `channelRead0`**. Creating 16 permits per Channel allows 1,000 Channels to launch 16,000 concurrent calls, failing completely to protect downstream.

An important implementation detail: the pattern uses `active.size()` as the Channel's count of **not-yet-finished calls**, even after the response deadline has elapsed. That prevents request timeouts from letting a Channel launch new backend calls while earlier ones still occupy capacity. Once the final callback arrives, the entry is removed.

Real applications also need correlation IDs, authentication/authorization, protocol parsing, total encoded response byte caps, failure monitoring, circuit breakers, and shutdown policies. Returning plain-text `BUSY/ERROR` is for demo purposes; production systems need a consistent error schema.

### 6.3. Timeout limits: do not confuse client response SLA with actual backend timeout

The example uses `RESPONSE_DEADLINE_MS = 2500`. This is the **client response deadline**, which does not automatically cancel the HTTP/DB request. Operational contracts must add backend deadlines, e.g.:

```text
Client-facing response deadline   : 2.5 seconds
Backend connection/read deadline  : appropriate limit per infrastructure
Global semaphore occupancy        : until backend truly completes
Per-channel in-flight slot        : until backend truly completes
```

If a downstream SDK can **hang forever without completing its stage**, permits can also remain held forever. That is a downstream client contract/lifecycle bug to fix via I/O-level timeouts, confirmed cancellation, or client re-initialization when needed; do not "patch" it by releasing permits upon sending a timeout response.

To avoid synchronous-error races, the pattern acquires the permit only after quota checks; if `backend.lookup(key)` throws `RuntimeException` before returning a stage, the catch block releases immediately. If the backend can throw fatal errors or return stages violating completion contracts, build dedicated adapters/tests instead of guessing I/O state.

## 7. When the client disconnects: how long must the permit live?

An easily misimplemented sequence:

```text
t=0 ms   Client A sends request; server acquires permit.
t=10 ms  Backend starts query.
t=50 ms  Client A closes WebSocket.
t=70 ms  Handler channelInactive runs.
t=900 ms Backend actually replies / finishes.
```

**Never release the permit in both `channelInactive()` and `whenComplete()`.** Doing so returns two permits for one call, tricking the semaphore into allowing more concurrency than real capacity. Conversely, releasing only inside an EventLoop-scheduled callback leaks permits if the EventLoop rejects callbacks during shutdown.

The Section 6 pattern separates responsibilities:

| Moment | Per-channel handler | Global permit |
| --- | --- | --- |
| Admission succeeds | Add `Call` to `active` | Decrement 1 permit |
| Response deadline | Mark timed-out reply sent; keep tracking call | **Still held** |
| Client disconnects | Cancel timer, drop reply state | **Still held if backend is still running** |
| Backend truly completes | No response needed if closed | Increment 1 permit **right inside completion callback** |
| EventLoop shuts down, callback cannot schedule | No response sent | Permit already returned before scheduling step |

To stop wasting resources on departed clients, use the SDK's request cancellation API, deadlines, or token cancellation. Yet understand when cancellation takes effect: marking a future cancelled **does not necessarily** mean the SQL query or HTTP request stopped on the remote server.

## 8. Bounded ThreadPoolExecutor for blocking libraries

Not every library supports asynchronous I/O. A synchronous JDBC driver or legacy SDK may block threads waiting for responses. In that case, isolate it from `EventLoop` using a **bounded pool**.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
        8,                     // corePoolSize
        8,                     // maximumPoolSize
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());
```

Meaning:

- At most 8 worker threads dedicated to blocking libraries.
- At most 32 tasks **waiting in the pool's queue**.
- When no thread/queue slot remains, `execute()` throws `RejectedExecutionException`, enabling **fail-fast rejection**.
- `AbortPolicy` avoids turning the EventLoop into a worker. **Never use `CallerRunsPolicy`** on paths where the submitting thread can be the EventLoop.

**Important distinction:** 8 running threads + 32 queued tasks means up to ~40 tasks accepted by the executor. If each task retains large payloads, 32 queued tasks can still be too heavy. Bounded pools must pair with per-request byte/size limits and per-channel quotas.

### 8.1. Pattern for safely submitting blocking tasks from EventLoop

Example helper for synchronous JDBC/SDK calls. This illustrates permit and thread lifecycles; `blockingClient.query()` is a hypothetical application API:

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BlockingCallBridge {
    public interface BlockingClient {
        String query(String key) throws Exception;
    }

    private final ExecutorService blockingPool;
    private final Semaphore admittedSlots;
    private final BlockingClient blockingClient;

    public BlockingCallBridge(
            ExecutorService blockingPool,
            Semaphore admittedSlots,
            BlockingClient blockingClient) {
        this.blockingPool = blockingPool;
        this.admittedSlots = admittedSlots;
        this.blockingClient = blockingClient;
    }

    // Called from Channel EventLoop after WebSocket handshake succeeds.
    public void submit(ChannelHandlerContext ctx, String key) {
        if (!admittedSlots.tryAcquire()) {
            reject(ctx);
            return;
        }

        try {
            blockingPool.execute(() -> {
                try {
                    String answer = blockingClient.query(key);
                    postBack(ctx, "OK|" + answer);
                } catch (Exception error) {
                    postBack(ctx, "ERROR|backend_failed");
                } finally {
                    // Task genuinely finished occupying resources.
                    admittedSlots.release();
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool rejected task so worker cannot release for us.
            admittedSlots.release();
            reject(ctx);
        }
    }

    private static void postBack(
            ChannelHandlerContext ctx, String response) {
        try {
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()
                        && ctx.channel().isWritable()) {
                    ctx.writeAndFlush(new TextWebSocketFrame(response))
                            .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE);
                } else {
                    ctx.close();
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop stopped; cannot enqueue response.
            // Permit is released by worker's finally block.
        }
    }

    private static void reject(ChannelHandlerContext ctx) {
        if (ctx.channel().isActive() && ctx.channel().isWritable()) {
            ctx.writeAndFlush(new TextWebSocketFrame("BUSY|backend_limit"))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } else {
            ctx.close();
        }
    }
}
```

In this pattern, `admittedSlots` can be configured to limit **total running or queued tasks**. It acts as an accepted-work budget rather than strictly active downstream calls. For example, a pool with 8 threads + 32 queue slots and a 16-permit semaphore admits at most 16 tasks total across connections using this bridge; queued tasks hold permits while waiting. That bounds memory safely, though it may utilize less queue capacity than expected.

To limit **strictly concurrent downstream calls** while letting a queue wait under a separate quota, acquire the semaphore on the **worker right before calling the backend**. Never block the `EventLoop` there, and manage a bounded queue with deadlines, task counts, and pre-execution cancellation rules. Do not invent two conflicting quota mechanisms and assume capacity optimizes itself.

**Pattern limitations:** a worker can finish querying and schedule an EventLoop callback before the callback writes the response; the semaphore protects the backend, not the outbound response queue. Add backpressure and callback/outbound limits if response payloads are large or peers are slow. The snippet catches `Exception`, not swallowing fatal JVM `Error`s.

### 8.2. Timeouts and cancelling tasks queued in the pool

A finite pool can also make requests wait long in its queue. Distinguish:

1. **Queue wait timeout:** request expired before starting the backend call.
2. **Execution timeout:** running, but backend responds slowly.
3. **Client deadline:** client waited past SLA; return error and discard later result.

Configure actual JDBC/HTTP client timeouts and connection-pool acquisition timeouts; do not rely solely on Netty response timers.

When cancelling a queued task, ensure the queue/caller releases resources held by that task; when cancelling a running task, verify whether the backend/driver supports interruption. Avoid releasing in both the cancel path and the worker's `finally`, which causes double-release.

## 9. How do semaphores, thread pools, and connection pools differ?

| Component | What it protects | Where waiting can happen |
| --- | --- | --- |
| Downstream `Semaphore` | Number of admitted calls/resource units | Threads wait if using `acquire()`; in Netty use fail-fast `tryAcquire()` |
| Bounded `ThreadPoolExecutor` | Number of blocking threads and queued tasks | Bounded executor queue |
| HTTP connection pool | Number of sockets/connections to backend | Queue waiting to borrow a connection inside HTTP client |
| JDBC connection pool | Number of available DB connections | Waiting to borrow a connection, often blocking worker threads |
| Netty outbound watermark | Pending bytes waiting for transport write | `ChannelOutboundBuffer` and pipeline layers |
| Circuit breaker | Stops calling dependency when errors/latency spike | Open/closed breaker state; not a capacity limit |

They complement one another rather than replacing each other. For instance, if a JDBC pool allows at most 8 connections and a worker pool has 64 threads, without throttling many workers simply sit idle waiting for DB connections, wasting threads and inflating latency. Align semaphore or admission capacity near DB pool capacity to avoid useless queuing.

Avoid dumping requests for unrelated dependencies into **one shared pool** when fault isolation is needed. A slow reporting API can occupy every worker and stall fast health/status queries. Use **separate bulkheads by dependency/task type** when SLAs and priorities differ.

## 10. Concurrency budgets and memory budgets must be calculated together

Example node limits:

```text
Max active Channels: 10,000
Per Channel: max 4 requests calling downstream
Global downstream semaphore: 32 permits
Max request payload: 8 KiB
Max response payload: 32 KiB
Worker pool: 8 threads + 32 queued tasks
```

These values are **illustrative examples**, not default settings to copy blindly to every service.

When the server receives a burst of concurrent requests:

- Per-channel quotas keep one client from monopolizing resources.
- Global semaphore bounds total downstream concurrency.
- Bounded executor caps waiting tasks and blocking workers.
- Payload size caps prevent one message from consuming huge memory.
- Outbound backpressure protects against clients that stop reading responses.

However, **producer queues** and **EventLoop task queues** remain. If another thread keeps calling:

```java
// Dangerous without bounded admission on the caller side:
channel.eventLoop().execute(() -> submitBusinessRequest(message));
```

millions of callbacks can queue up before `submitBusinessRequest()` runs and checks quotas. Control input **before crossing the thread boundary**, or use a bounded mailbox/per-session credits.

A quota only works if enforced on **every mandatory path** from all load sources. If another code path calls the backend bypassing the semaphore, the global limit breaks.

## 11. Integrating into Netty, HTTP, and WebSocket pipelines

A typical WSS pipeline:

```java
pipeline.addLast("tls", sslContext.newHandler(ch.alloc()));
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("httpAggregator", new HttpObjectAggregator(65536));
pipeline.addLast("ws", new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast("catalog", new LimitedCatalogHandler(globalSlots, backend));
```

This snippet illustrates assembly inside `ChannelInitializer`; `pipeline`, `ch`, `sslContext`, `globalSlots`, and `backend` must be provided by the application. Configure `WebSocketServerProtocolHandler` properly and send business frames only after HTTP Upgrade finishes.

Rules to preserve:

- `SslHandler` and WebSocket codecs precede the business handler inbound.
- `LimitedCatalogHandler` holds **per-channel state**, so instantiate a fresh one per Channel and never mark it `@Sharable`.
- Share the semaphore and async backend client at the appropriate **dependency scope**; giving each Channel its own semaphore destroys the global limit.
- When returning overload errors, error payloads still traverse TLS/WebSocket encoders and outbound buffers; check writability before emitting bursts of errors.
- Across multiple processes/nodes, an in-JVM semaphore bounds only **one process**, not cluster-wide capacity. Split budgets per node, autoscale, or use centralized admission control when cluster-wide limits are required.

In raw Netty TCP, replace `TextWebSocketFrame` with messages decoded by length-field/frame codecs. Never process raw `ByteBuf` inside async callbacks if `SimpleChannelInboundHandler` has auto-released the frame.

## 12. ByteBuf ownership and retention cost while waiting downstream

`TextWebSocketFrame` contains a reference-counted `ByteBuf`. `SimpleChannelInboundHandler<TextWebSocketFrame>` auto-releases the inbound frame once `channelRead0()` ends under default settings.

**Preferred approach:** validate size and convert payload into an independent object before leaving the callback:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    if (frame.content().readableBytes() > 1024) {
        return;
    }
    String key = frame.text();
    startAsyncLookup(key); // Does not retain original frame.
}
```

If you truly must use `ByteBuf` directly on a worker:

```java
frame.retain();
try {
    workerPool.execute(() -> {
        try {
            process(frame.content());
        } finally {
            frame.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    frame.release(); // Task rejected; return extra reference.
    throw rejected;
}
// SimpleChannelInboundHandler auto-releases original reference.
```

This frame-retention snippet illustrates lifecycle mechanics, **not a default recommendation**: you must handle pre-execution task cancellation, timeouts, Channel close, multi-thread ownership, and pending buffer caps. If tasks can be cancelled before running, releasing solely in the task's `finally` is insufficient; design an exactly-once cleanup hook for that queued entry.

**Critical bug:** bounding concurrency to 16 calls via a semaphore while buffering 100,000 inbound `ByteBuf`s in a queue waiting for the semaphore. Concurrency is bounded, yet memory grows without limit. Never enqueue without quota, or enqueue only into genuinely bounded queues with explicit cleanup.

## 13. Testing with EmbeddedChannel: proving permits are never exceeded

A unit test can dictate completion order deterministically without real sockets. Mock the backend to return test-controlled `CompletableFuture`s:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import java.util.ArrayDeque;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;

import static org.junit.jupiter.api.Assertions.*;

class LimitedCatalogHandlerTest {

    @Test
    void semaphoreRejectsExcessRequestsAndIsReleasedOnCompletion() {
        Semaphore slots = new Semaphore(1);
        ArrayDeque<CompletableFuture<String>> calls = new ArrayDeque<>();

        AsyncCatalogClient fakeBackend = key -> {
            CompletableFuture<String> future = new CompletableFuture<>();
            calls.addLast(future);
            return future;
        };

        EmbeddedChannel ch = new EmbeddedChannel(
                new LimitedCatalogHandler(slots, fakeBackend));

        ch.writeInbound(new TextWebSocketFrame("item-1"));
        assertEquals(0, slots.availablePermits());
        assertEquals(1, calls.size());

        ch.writeInbound(new TextWebSocketFrame("item-2"));
        assertEquals(1, calls.size()); // Backend did not receive another call.

        TextWebSocketFrame busy = ch.readOutbound();
        assertNotNull(busy);
        assertEquals("BUSY|downstream_limit", busy.text());
        busy.release();

        calls.removeFirst().complete("FOUND");
        ch.runPendingTasks();

        TextWebSocketFrame response = ch.readOutbound();
        assertNotNull(response);
        assertEquals("OK|FOUND", response.text());
        response.release();

        assertEquals(1, slots.availablePermits());
        ch.finishAndReleaseAll();
    }
}
```

The test verifies two critical invariants:

1. While an actual call remains incomplete, a second request **does not reach the backend** when no permit is available.
2. After completion, the permit is returned exactly once and the response is emitted via the EventLoop.

`EmbeddedChannel` does not replace real integration testing with databases, HTTP clients, or TLS. In production systems, test I/O-level timeouts and verify permits are not released early when wrapper futures time out while HTTP/DB I/O continues running.

### 13.1. Required test matrix

| Scenario | Expected invariant |
| --- | --- |
| Permit available, backend succeeds | Result received; permit returned once |
| No permit available | Rejected early; backend not invoked |
| Per-channel quota exceeded | One Channel cannot consume beyond its share |
| `backend.lookup` throws synchronously | Permit returned; state not stuck |
| Backend stage completes exceptionally | Permit returned; controlled error reply |
| Client deadline expires while backend runs | Client receives timeout; permit **remains held** |
| Backend completes after client timeout | Permit returned; no second response emitted |
| Client closes while backend running | Timer/state cleaned up; permit held until true completion |
| EventLoop shuts down before completion callback | No permit lost even without sending response |
| Bounded pool rejects task | Admission/permit returned in reject path |
| One worker blocks long | EventLoop unblocked; thread pool stays bounded |
| Multiple Channels | Share global semaphore, independent per-Channel state |
| Outbound Channel unwritable | Netty does not buffer responses unboundedly |
| Backend library fails to complete stage | Detected via metrics/real timeout, with cancel/recovery path |

### 13.2. Testing timeouts when calls have not stopped

Use a fake backend returning an incomplete future and advance the handler's response timer past its deadline in a clock-controlled test or short-deadline integration test. After timeout, assert:

```text
availablePermits() == 0   // Fake backend still incomplete.
Timeout responses sent = 1

After future completes:
availablePermits() == 1   // Permit returned.
No second success/failed response emitted.
```

This test clearly distinguishes **client-facing timeout** from **actual downstream lifetime**. Releasing permits as soon as the timeout timer fires indicates a risk of oversubscribing the backend in production.

## 14. Observability, alerting, and operations

A good limiter needs matching telemetry:

| Suggested metric | Question it answers |
| --- | --- |
| `downstream_inflight{dependency}` | How many calls are currently occupying capacity? |
| `downstream_permits_available{dependency}` | How much room remains for new calls? |
| `downstream_rejected_total{reason}` | How many requests were rejected due to global/per-channel/pool limits? |
| `downstream_call_duration_seconds` | Is downstream actually fast or slow? |
| `downstream_response_deadline_total` | How many clients exceeded response deadlines? |
| `downstream_late_completion_total` | How many calls finished after client timeout? |
| `worker_pool_active_threads` | How many workers is the blocking pool occupying? |
| `worker_pool_queue_depth` | How many tasks await workers? |
| `event_loop_lag_seconds` | Did any blocking slip onto the EventLoop? |
| `channel_unwritable_duration_seconds` | Are receivers causing outbound backpressure? |

Keep labels low-cardinality: dependency name, business type, error code. Never turn arbitrary request IDs, session IDs, or IP addresses into high-cardinality labels on every metric.

When `BUSY` rates climb, do not rush to raise the permit count. Investigate:

- Is downstream slow due to network, database locks, connection limits, or CPU?
- Is time spent inside the backend or just waiting in queues?
- Is there a retry storm or one tenant group sending excessive traffic?
- Are permits pinned past deadlines because the backend client lacks real timeouts?
- Is the EventLoop blocked, delaying completion callbacks?
- Can load be shed, cached, batched, circuit-broken, or isolated into separate bulkheads instead of raising concurrency?

**Setting permits too high can crash downstream faster**, triggering cascades of timeouts and retries. Tune limits to sustainable backend throughput and SLOs, not just Netty server CPU headroom.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Semaphore.acquire()` on EventLoop | Blocks I/O for many Channels | Use `tryAcquire()` and fail-fast admission |
| Creating a new semaphore per request | No real global limit | Share limiter per dependency |
| Releasing permit immediately after calling async API | Downstream still running while capacity is "freed" | Release at true completion |
| Releasing on both timeout and completion | Double-release, exceeds concurrency cap | Define a single permit ownership |
| Releasing in `channelInactive` while backend still runs | Calls still occupy backend capacity | Wait for completion or confirmed cancellation |
| Using `Executors.newFixedThreadPool()` blindly | Factory default queue is unbounded | Construct `ThreadPoolExecutor` with bounded queue |
| Using `CallerRunsPolicy` to "shed load" | Blocking tasks execute right on EventLoop | Use `AbortPolicy` or controlled rejection |
| Bounding pool only, not payloads | A few tasks consume excessive RAM | Per-message/response byte quotas |
| Limiting per-channel only | Aggregate Channels overwhelm backend | Add global/per-dependency budgets |
| Limiting permits while queueing requests unboundedly | Memory is no longer bounded | Enforce admission before queues; bound queues |
| Setting response timeout without backend timeout | Permits held indefinitely | Real I/O timeouts on client/driver |
| Treating `ChannelFuture` success as downstream success | Confuses outbound transport with business completion | Track backend completion separately |
| One shared pool for all dependencies | Slow dependency stalls healthy ones | Separate bulkheads per SLA/task type |
| Retrying immediately on `BUSY` | Amplifies overload | Exponential backoff, jitter, retry budgets |

## 16. Workflow for choosing deployment parameters

A practical starting process:

1. **Measure baseline:** downstream throughput and latency, especially p95/p99 and error rates under load.
2. **Pick initial concurrency budgets** from real downstream capacity, connection pools, and safe load headroom. Never pick huge numbers just because "Netty is fast."
3. **Choose per-channel/per-tenant quotas** so no single source monopolizes global permits.
4. **Set request/response size limits**, deadlines, and bounded queues (if waiting is allowed).
5. **Define overload policy:** return `BUSY`, HTTP 429/503 for HTTP apps, or protocol-level WebSocket signals; specify retry/backoff rules.
6. **Test failure modes:** slow downstream, timeouts, disconnects, pool rejections, shutdown, event-loop lag, and permit races.
7. **Monitor and tune** based on latency, rejection rate, CPU, queue depth, successful throughput, and dependency load.

For HTTP/REST, consider returning `503 Service Unavailable` with `Retry-After` when policy fits. Over an upgraded WebSocket, you cannot send an HTTP status code per message like regular HTTP requests; define a message-level error response or close the connection per protocol.

### 16.1. When should you use both a semaphore and a pool?

- **Async non-blocking client:** a semaphore alone may suffice to bound active calls alongside admission and timeouts; adding a large thread pool brings no benefit when merely waiting on async I/O.
- **Blocking client:** a bounded worker pool is mandatory so EventLoop stays unblocked; a semaphore can complement it to cap accepted/active calls for one dependency, especially when multiple task types share a worker pool.
- **Downstream connection pool:** the pool already hard-caps connections, yet check its queue wait policy. A front-facing semaphore fails fast instead of wasting workers waiting for connections.
- **Multiple dependency types:** isolate limits per dependency and stop uncontrolled producers from pushing pressure across the system.

There is no universal "16 permits and 8 threads" formula. Async I/O systems can sustain many concurrent requests without one thread per request, yet still must respect downstream capacity and rate limits.

## 17. Practice exercises

**Exercise 1 — Async semaphore.** Using `EmbeddedChannel` and a fake backend returning `CompletableFuture`, configure 2 global permits and send 5 requests across 3 Channels. Verify only 2 downstream calls start, the remaining ones are rejected per policy, and permits return properly upon completion.

**Exercise 2 — Timeout/disconnect race.** A request hits its response timeout at 2 s, client disconnects at 2.2 s, and backend completes at 3 s. Build an ownership table for `Call`, timer, response, and permit. Prove no double-release and no reply after Channel close.

**Exercise 3 — Blocking pool.** Use a `ThreadPoolExecutor` with 4 workers, queue 8, `AbortPolicy`. Send 100 concurrent requests and measure accepted vs. rejected counts. Verify blocking work never executes on `EventLoop`.

**Exercise 4 — Multiple dependencies.** One server calls a fast payment API and a slow reporting API. Design two independent bulkheads, timeouts, and metrics. Simulate reporting hanging and prove the payment path keeps its capacity.

**Exercise 5 — Byte and request quotas.** Each request may hold 64 KiB of payload and each client gets 4 in-flight requests. With 10,000 clients, estimate total memory risk even when a global limit is configured. Design pre-task admission so excess requests are never buffered.

**Exercise 6 — Correctness guarantees.** A `debit(account)` request times out client-side while the backend may commit late. Explain why retries need idempotency keys and distinguish concurrency limiting from business exactly-once guarantees.

### Self-assessment questions

1. Why is `tryAcquire()` safer than `acquire()` on the EventLoop?
2. Why might an `ExecutorService` with 8 threads still fail to keep memory bounded?
3. Once a client deadline passes, when may the semaphore permit be released?
4. Why is a `CompletableFuture` timeout not always equivalent to a socket/database timeout?
5. Why bound per dependency instead of creating a fresh limiter per request?
6. When a pool uses `CallerRunsPolicy` and its queue fills, what can happen to Netty?
7. If code releases a permit in the worker's `finally` and once more in `channelInactive`, what bug occurs?
8. Why must you consider inbound admission, worker queues, and outbound writability together?

**Hints:** (1) non-blocking; (2) queue may be unbounded; (3) when the downstream operation truly ends or cancellation is confirmed; (4) wrapper future can complete while underlying I/O continues; (5) shared budget needed; (6) blocking runs on EventLoop; (7) double-release; (8) prevent piling data/tasks in an unbounded layer.

## 18. Conclusion

Bounding downstream dependencies in Netty is more than creating a thread pool or adding timeouts. The essence is **deciding whether to accept work before building a backlog**, defining clearly when a call still occupies resources, and returning capacity exactly once when the call truly ends.

For async clients, `Semaphore.tryAcquire()` and completion callbacks protect active call counts without blocking the `EventLoop`. For blocking libraries, use a `ThreadPoolExecutor` with bounded workers/queues, explicit rejection policies, and backend-level timeouts. Combining per-channel and per-dependency quotas, byte limits, backpressure, `ByteBuf` cleanup, and failure-mode tests helps Netty servers handle heavy load without letting one dependency failure bring down the entire platform.

### References

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Java SE 17 — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html).
- [Java SE 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
- [Java SE 17 — CompletionStage](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletionStage.html).
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html).
