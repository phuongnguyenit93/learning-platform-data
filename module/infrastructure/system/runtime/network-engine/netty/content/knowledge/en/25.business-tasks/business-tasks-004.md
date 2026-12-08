# Application Executors and Queue-Bounding Responsibility in Netty

> **Chapter:** Business Tasks  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Building asynchronous network clients/servers with Netty; separating `EventLoop` I/O work from business tasks, protecting `Channel`, pipeline, `ByteBuf`, memory, and latency as load increases.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why **blocking or CPU-heavy business tasks must not run on Netty's EventLoop**.
2. Distinguish `EventLoopGroup`, `EventExecutorGroup`, `ThreadPoolExecutor`, and external services such as databases/brokers.
3. Identify where work can accumulate: pending inbound, EventLoop task queue, executor queue, running tasks, outbound buffer, and requests awaiting results.
4. Design an executor with **bounded workers, queue, and in-flight work**, along with an overload policy.
5. Use `RejectedExecutionException`, `AUTO_READ`, `Channel.isWritable()`, and per-Channel quotas appropriately.
6. Hand off data from Netty handlers to workers safely with `ByteBuf`, without blocking the EventLoop, and return results to the right context.
7. Test saturation, recovery, response ordering, task cancellation, connection close, and resource usage when many clients send data concurrently.

## 2. Problem: Netty is asynchronous, but business logic can be slow

`EventLoop` is the core component enabling Netty to handle many connections with a finite number of threads. Callbacks such as `channelRead()`, `channelRead0()`, or `channelWritabilityChanged()` normally run on the EventLoop bound to the Channel, unless the handler is assigned another executor.

Suppose a TCP server processes commands:

1. Client sends a request.
2. Decoder produces a message.
3. Handler performs a synchronous database query taking 200 ms.
4. Handler returns the result.

If step 3 runs directly on the EventLoop, other Channels sharing that EventLoop must wait, even though they are unrelated to the command being processed.

```mermaid
flowchart LR
    A[Channel A] --> E[Shared EventLoop]
    B[Channel B] --> E
    C[Channel C] --> E
    E --> H[Handler calls blocking business logic]
    H --> W[Wait on DB 200 ms]
    W --> R[Callbacks of other Channels finally run]
```

Moving business logic to a dedicated executor lets the EventLoop keep handling I/O. However, this raises a new question:

> When clients send 10,000 requests per second, but the executor only completes 2,000 requests per second, **where do the remaining 8,000 requests go?**

If the answer is "kept in an unbounded queue," the system can still run out of memory and suffer rising latency even though the EventLoop is no longer blocked.

## 3. Distinguishing execution groups in Netty

| Component | Primary role | Key considerations |
| --- | --- | --- |
| `EventLoopGroup` | Manages EventLoops handling Channel I/O | Do not run long blocking tasks on I/O threads |
| Channel's `EventLoop` | Executes I/O callbacks and scheduled tasks per Channel | One EventLoop can serve many Channels |
| `EventExecutorGroup` | Allows pipeline handlers to run on a different executor than I/O EventLoop | Must bound pending tasks and understand callback ordering |
| Application `ThreadPoolExecutor` | Runs CPU or blocking business tasks under custom policies | Needs bounded workers, bounded queue, rejection, and lifecycle |
| External library async executor | Executes HTTP/DB/broker I/O or callbacks | Even when non-blocking, still must bound in-flight count |
| `ChannelOutboundBuffer` | Holds written data not yet flushed to the socket | Regulate with writability/watermarks and upstream quotas |

A common layered separation:

```mermaid
flowchart TD
    I[TCP bytes] --> C[Netty decoder on EventLoop]
    C --> A[Admission: per-channel and service-wide quota]
    A -->|Accepted| P[Bounded business executor]
    A -->|Overloaded| X[Reject or throttle reads per protocol]
    P --> D[Business service, DB, CPU]
    D --> O[Return result to Channel's EventLoop]
    O --> W[async write/flush]
    W --> N[Network]
```

**Critical boundary:** offloading work from the EventLoop does not automatically create backpressure. The application designer must decide **how much work is accepted** and **what happens when capacity is full**.

## 4. Where work and data accumulate

Between receiving a request and sending a response, several distinct backlogs can exist:

| Accumulation point | Example | Protection mechanism |
| --- | --- | --- |
| TCP receive buffer | Client sends faster than server reads | TCP flow control and read policy |
| Decoder/cumulation | Waiting for enough bytes to form a frame | Frame length limit, timeout |
| EventLoop task queue | Handler or producer submits too many `execute()` calls | Admission before scheduling, avoid blocking |
| Executor work queue | Submitted tasks waiting for a free worker | Bounded `ArrayBlockingQueue`, rejection |
| Running workers | Tasks waiting on DB/file/CPU | Concurrency limit, deadline, circuit breaker |
| In-flight async requests | Thousands of incomplete HTTP/DB futures | Semaphore/credit/quota, cancellation |
| Callback/response queue | Computed results waiting for EventLoop to run callback | Count toward in-flight budget until callback finishes |
| Channel outbound | Writing faster than client reads | `WriteBufferWaterMark`, `isWritable()` |
| Other resource pools | Direct `ByteBuf`, TLS buffers, DB connections | Memory accounting, lifecycle, and separate quotas |

A `queueCapacity=1000` limit is **not enough** if the system also has 10,000 callbacks or 10,000 HTTP requests in flight outside that executor.

### 4.1. Backlog growth formula

Suppose an executor receives `λ=2,500` requests/second and processes `μ=1,600` requests/second.

```text
Approximate backlog growth = λ - μ
                           = 900 requests/second

Queue can hold 1,800 requests:
Approximate time to fill from empty
= 1,800 / 900 = 2 seconds
```

This is an approximation under steady rates. In practice, bursts, variable processing times, retries, GC, and dependency latency cause load fluctuations.

By Little's Law in steady state:

\[
L = \lambda W
\]

Where `L` is the average number of items in the system, `λ` is average throughput, and `W` is average time each item spends in the system. If throughput is 500 requests/second and average total system time is 2 seconds, about 1,000 requests are present on average. Do not use this formula to justify unbounded queues: growing queue latency will make things worse.

## 5. Why default ThreadPoolExecutor setups can surprise you

In Java, `ThreadPoolExecutor` schedules tasks according to `corePoolSize`, `maximumPoolSize`, `workQueue`, and `RejectedExecutionHandler`.

Common traps:

- `Executors.newFixedThreadPool(n)` uses a queue with unbounded capacity by default at the application level (`LinkedBlockingQueue` without capacity), which can accumulate huge backlogs.
- `Executors.newCachedThreadPool()` can spawn very large numbers of workers as load rises, causing thread count and memory to grow unpredictably.
- `ThreadPoolExecutor` with an unbounded `LinkedBlockingQueue` queues tasks once core threads are busy; `maximumPoolSize` may have less effect than expected.
- `ThreadPoolExecutor.CallerRunsPolicy` can execute business logic right on **the submitting EventLoop** when the queue is full, inadvertently causing blocking/latency spikes across all Channels.
- `DiscardPolicy` and `DiscardOldestPolicy` silently drop tasks, which is unsuitable for business correctness requirements.

With Netty, an easy-to-control choice is **bounded queue + AbortPolicy + explicit rejection handling in the handler**. The rejection policy can respond with "busy", pause reading, shed load, or close the connection, chosen based on the protocol.

## 6. Creating an explicitly bounded executor

Java 8+/Netty 4.1 example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessExecutionGate implements AutoCloseable {
    private static final int WORKERS = 8;
    private static final int WAITING_CAPACITY = 120;

    // Total running + waiting in executor + completion callbacks
    // not yet processed on EventLoop, server-wide.
    private static final int GLOBAL_IN_FLIGHT_CAPACITY = 128;

    private final Semaphore globalSlots =
        new Semaphore(GLOBAL_IN_FLIGHT_CAPACITY);

    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(
        WORKERS,
        WORKERS,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(WAITING_CAPACITY),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
    );

    boolean tryReserve() {
        // Never call blocking acquire() on EventLoop.
        return globalSlots.tryAcquire();
    }

    void submit(Runnable task) {
        // May throw RejectedExecutionException.
        pool.execute(task);
    }

    void release() {
        globalSlots.release();
    }

    int activeWorkers() {
        return pool.getActiveCount();
    }

    int queuedTasks() {
        return pool.getQueue().size();
    }

    @Override
    public void close() {
        pool.shutdown();
        // Perform shutdown with deadline at lifecycle layer,
        // never call awaitTermination() on EventLoop.
    }
}
```

Explanation:

- There are **8 workers**, at most **120 queued tasks**, and **128 in-flight slots** including tasks whose completion callback has not yet finished. These are illustrative numbers, not optimal settings for every server.
- `tryReserve()` happens **before** submitting: this bounds accepted tasks even while completions await processing on the EventLoop.
- `AbortPolicy` turns saturation into `RejectedExecutionException`. Callers must release the quota and handle overload; never swallow the exception.
- `pool.getQueue().size()` is for observability and may change between reads; **do not** use separate `size()` then `offer()` checks as a concurrent quota mechanism.
- On server shutdown, do not shut down the executor per client. The pool is typically a server-level resource closed when the entire server stops accepting work and completes its shutdown policy.

**Byte-based limits are still needed:** `GLOBAL_IN_FLIGHT_CAPACITY` bounds item count, not total bytes. If each task holds at most 4 KiB of request payload, 128 tasks hold about 512 KiB of request payloads, though objects, results, and buffers consume more. For widely varying payload sizes, add a separate byte quota or account by payload size at admission.

## 7. TCP server example: safely offloading business tasks to workers

We build an illustrative TCP protocol: each request is **one UTF-8 line**, max 4 KiB before decoding completes; each line has the format:

```text
requestId|command\n
```

The business service produces a response line `requestId|result\n`. Clients must use `requestId` to match responses to requests because multiple tasks may complete **out of receive order**.

Pipeline setup:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class BusinessInitializer extends ChannelInitializer<SocketChannel> {
    private final BusinessExecutionGate gate;
    private final BusinessService service;

    BusinessInitializer(BusinessExecutionGate gate,
                        BusinessService service) {
        this.gate = gate;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast(new LineBasedFrameDecoder(4096));
        p.addLast(new StringDecoder(StandardCharsets.UTF_8));
        p.addLast(new StringEncoder(StandardCharsets.UTF_8));

        // This handler runs on the Channel's EventLoop.
        p.addLast(new BoundedBusinessHandler(gate, service));
    }
}
```

`LineBasedFrameDecoder` establishes message boundaries, preventing TCP packet boundaries from being confused with business requests. In production, clearly specify encoding, format, size limits, timeouts, and error reporting when frames exceed limits.

The business processing service is defined by an interface:

```java
interface BusinessService {
    // Runs on a business worker, not on EventLoop.
    // Input and output are complete business messages.
    String process(String request) throws Exception;
}
```

### 7.1. Handler with per-channel and server-wide quotas

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;

final class BoundedBusinessHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int PER_CHANNEL_MAX_IN_FLIGHT = 4;

    private final BusinessExecutionGate gate;
    private final BusinessService business;

    // Access these fields only on the Channel's EventLoop.
    private int channelInFlight;
    private boolean closing;

    BoundedBusinessHandler(BusinessExecutionGate gate,
                           BusinessService business) {
        this.gate = gate;
        this.business = business;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        if (closing || !ctx.channel().isActive()) {
            return;
        }

        // AUTO_READ=false does not retract messages already emitted by
        // the decoder in the same read loop; keep a hard cap at admission.
        if (channelInFlight >= PER_CHANNEL_MAX_IN_FLIGHT) {
            rejectAndClose(ctx);
            return;
        }

        if (!gate.tryReserve()) {
            rejectAndClose(ctx);
            return;
        }

        channelInFlight++;
        if (channelInFlight >= PER_CHANNEL_MAX_IN_FLIGHT) {
            ctx.channel().config().setAutoRead(false);
        }

        try {
            gate.submit(() -> runBusinessAndReport(ctx, command));
        } catch (RejectedExecutionException rejected) {
            // Pool saturated or shutting down.
            channelInFlight--;
            gate.release();
            rejectAndClose(ctx);
        }
    }

    private void runBusinessAndReport(
            ChannelHandlerContext ctx, String command) {
        boolean completionScheduled = false;
        try {
            String reply;
            try {
                reply = business.process(command);
            } catch (Exception businessError) {
                // Record controlled metrics/logs in real systems.
                reply = "ERR|PROCESSING";
            }

            // Validate reply size and format in real applications:
            // prevent business logic from injecting extra protocol lines.
            final String completedReply = reply;

            ctx.executor().execute(() -> {
                try {
                    channelInFlight--;

                    if (!closing && ctx.channel().isActive()) {
                        ctx.writeAndFlush(completedReply + "\n")
                           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

                        if (channelInFlight < PER_CHANNEL_MAX_IN_FLIGHT) {
                            ctx.channel().config().setAutoRead(true);
                        }
                    }
                } finally {
                    // Release slot only after the callback has been processed.
                    gate.release();
                }
            });
            completionScheduled = true;
        } finally {
            if (!completionScheduled) {
                // EventLoop rejected callback or worker failed fatally:
                // do not leak quota; close Channel to avoid stale local state.
                gate.release();
                ctx.close();
            }
        }
    }

    private void rejectAndClose(ChannelHandlerContext ctx) {
        if (closing) return;
        closing = true;
        ctx.channel().config().setAutoRead(false);

        // Example protocol signals overload then closes connection.
        ctx.writeAndFlush("ERR|BUSY\n")
           .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        closing = true;
        // Accepted tasks may still be running; when finished,
        // the callback will not write to the closed Channel
        // and will still release global quota.
        ctx.fireChannelInactive();
    }
}
```

**What does the example guarantee?**

- `channelRead0()` performs only minimal validation, quota checks, and submission; business work runs in the worker pool.
- There are **at most 4 accepted in-flight requests per Channel**. Upon reaching the threshold, auto-read is disabled to slow inbound traffic.
- The **server-wide 128 in-flight** quota covers tasks waiting for workers, running tasks, and result callbacks not yet executed on the EventLoop.
- When business logic finishes, the callback returns to `ctx.executor()` to update `channelInFlight` and decide whether to re-enable `AUTO_READ` on the EventLoop.
- If the pool rejects `submit()`, the reserved quota is released immediately. If the Channel disconnects after a task is accepted, the worker can still finish and release quota without writing to a closed Channel.
- If business results complete **out of order**, responses may be out of request order; the protocol must carry `requestId`, or the architecture must switch to sequential processing or a bounded reordering buffer.

**What the example omits:** `requestId` parsing/validation, concrete response byte limits, cancelling business work when the client closes, DB query timeouts, controlled logging, and graceful shutdown. This is a skeleton for learning admission/queue mechanics; production code must add those features.

### 7.2. Why must quota be released in the EventLoop callback?

Suppose workers process 100 requests very quickly, while the EventLoop is slowed down by another handler. If workers released quota right after computing, producers could keep admitting unbounded numbers of results **waiting in callbacks to write responses**.

Holding quota until the callback runs accounts for backlog on the completion path too. Still, this quota does not cover the entire Netty outbound buffer and TCP send buffer; that requires `isWritable()`/watermarks and an independent outbound budget.

### 7.3. When a decoder emits multiple messages in a single read

`setAutoRead(false)` can prevent **new reads**, but multiple lines already present in the cumulation buffer may be emitted by the decoder within the same read loop. When quota is reached, the example handler chooses to **reject and close** the connection instead of buffering excess requests.

For protocols that allow clients to pipeline many commands continuously, another solution is a **bounded per-channel queue** with an explicit parser; pause reading at a high watermark, accept only up to a hard cap, and apply an error policy if exceeded. Never assume "disabling auto-read ⇒ zero further `channelRead` callbacks".

## 8. Do not use CallerRunsPolicy with EventLoop

Consider this configuration:

```java
new ThreadPoolExecutor(
    8, 8, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(120),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

When all 8 workers are busy and the queue is full, `CallerRunsPolicy` executes the task directly on the thread that called `execute()`. In our example, that thread is the **Netty EventLoop**.

If the business task waits on the database for 2 seconds, the EventLoop stalls for 2 seconds. Other clients sharing that EventLoop suffer latency spikes, heartbeats/timeouts are delayed, and outbound writes can back up.

Common policies:

| Policy | Behavior when full | Assessment with Netty |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Easy to actively signal overload or pause/close; usually appropriate |
| `CallerRunsPolicy` | Caller executes the task | Easily blocks EventLoop accidentally; avoid when tasks can be slow |
| `DiscardPolicy` | Silently drops task without clear error | Dangerous for requests needing responses/consistency |
| `DiscardOldestPolicy` | Drops oldest queued task and retries | Can break business ordering/semantics |
| Custom rejection handler | Custom policy | Must be non-blocking and must not maintain another unbounded queue |

You can write a custom rejection handler to emit metrics, but do not manipulate the Channel arbitrarily from another thread; route responses back to the EventLoop or use thread-safe Channel APIs properly.

## 9. Throttling inbound before dispatching work to the executor

Three backpressure layers must coordinate:

1. **Admission:** upon receiving a message, try to reserve per-Channel and service-wide quotas; if unsuccessful, reject or stop accepting more.
2. **Read control:** when pending requests on a Channel approach the limit, call `channel.config().setAutoRead(false)` to throttle input; re-enable upon recovery.
3. **Downstream control:** when a database/HTTP service slows down, use dependency-specific semaphores/credits, deadlines, and circuit breakers; avoid spawning unbounded async requests simply because the executor has space.

```mermaid
flowchart TD
    R[Inbound message] --> L{Per-channel quota left?}
    L -->|No| P[Pause / reject per protocol]
    L -->|Yes| G{Global quota left?}
    G -->|No| P
    G -->|Yes| E{Executor accepts task?}
    E -->|No| Q[Release quota + overload]
    E -->|Yes| B[Business work]
    B --> F[Completion on EventLoop]
    F --> U[Release quota / resume read]
```

### 9.1. Avoid blocking during admission

**Do not** use the following operations on the EventLoop:

```java
// Wrong: can block EventLoop when queue is full.
blockingQueue.put(task);

// Wrong: waits for a permit without time limit.
semaphore.acquire();

// Wrong: blocks waiting for business completion.
future.get();
```

Use `tryAcquire()`, non-blocking `offer()`, or `ThreadPoolExecutor.execute()` with a bounded queue and rejection instead. If retries are needed, do not spin-retry on the EventLoop; schedule retries with a budget, deadline, and cancellation.

### 9.2. Inbound limits differ from outbound limits

`AUTO_READ=false` reduces inbound reading from the client; it **does not** stop other handlers from continuing to call `writeAndFlush()` toward a slow client. Outbound requires `Channel.isWritable()`, `WriteBufferWaterMark`, and response quotas.

A system with fast business processing but slow-reading clients can still fill `ChannelOutboundBuffer`. Conversely, fast-sending clients with slow business logic require admission and inbound control, even when the outbound buffer is always empty.

## 10. ByteBuf ownership when offloading to workers

If a handler receives a reference-counted `ByteBuf` or `FullHttpRequest`, handing off to an executor introduces an additional ownership boundary.

### 10.1. Rules

- `SimpleChannelInboundHandler<T>` by default **auto-releases** the inbound message after `channelRead0()` finishes, if the message is reference-counted.
- If the worker needs data after the callback, **copy the needed data** into an independent object, or call `retain()` before handing it off.
- If `retain()` is called, `release()` must be called **exactly once** on every path: normal completion, rejection, timeout, cancellation, and error.
- When passing a `ByteBuf` or `WebSocketFrame` via `write()`, ownership transfers to the outbound pipeline; do not release a second time after successful handoff.
- Quotas should account for **payload size in bytes**, not just Runnable count.

### 10.2. Retain/release example when work is accepted

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

final class ByteBufWorkHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final ThreadPoolExecutor pool;

    ByteBufWorkHandler(ThreadPoolExecutor pool) {
        this.pool = pool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        ByteBuf retained = input.retainedDuplicate();
        try {
            pool.execute(() -> {
                try {
                    int length = retained.readableBytes();
                    // Process data on worker, do not mutate
                    // underlying bytes when multiple owners exist.
                    inspect(length);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // No worker took ownership.
            retained.release();
            ctx.close();
        }
    }

    private void inspect(int length) {
        // Example logic, replaceable with a business service.
    }
}
```

This only demonstrates ownership: before real use, add **bounded admission**, frame/message size limits, task cancellation, shutdown handling, and an overload policy. `retainedDuplicate()` creates an independent reference count but **shares the underlying physical bytes**; if data may be mutated, use an independent copy.

In the `BoundedBusinessHandler` example in Section 7, `StringDecoder` converts frames into independent `String`s, so workers never hold `ByteBuf`s. Even so, **String/message memory** must still be accounted for in quotas.

## 11. Response ordering, idempotency, and timeouts

Dispatching requests to parallel workers can cause them to complete **out of order**. For protocols requiring strict ordering, choose one of these approaches:

- Sequential per-Channel processing (only 1 executing task per Channel), with a bounded queue.
- Parallel execution with request/response numbering, keeping a bounded reorder buffer and timeout.
- Protocol design with `requestId` so clients correlate replies by ID; completion order need not match send order if semantics allow.

**Do not assume TCP preserves business response order when the executor produces responses out of order.** TCP preserves the order of bytes **written**, but if task B finishes before task A and is written first, the client still receives B before A.

### 11.1. Timeouts and cancellation

Distinguish clearly:

| Concept | Meaning |
| --- | --- |
| Request deadline | Latest point in time the work remains meaningful to the business |
| Executor wait timeout | Maximum time a task may wait in queue before running |
| Business processing timeout | Time limit for DB/service calls or computation |
| Channel write timeout | Limit waiting for outbound writes to make progress |
| Client disconnect | Nobody remains to receive the response; pending work may be cancelled |
| Shutdown | Stop accepting new tasks, drain/cancel tasks per policy |

`Future.cancel(true)` only **requests** interruption if the task supports interruption; it does not guarantee a DB query or I/O operation stops immediately. Late results past the deadline must be discarded or routed to an appropriate business workflow, and quota must not be released **twice** if cancel and complete race.

If a request has side effects (recording a transaction, sending email, updating state), client disconnect does not automatically roll back the business action. Define an application-level contract for **idempotency keys**, commit/rollback, and safe retries.

## 12. Fairness: preventing one client from starving the executor

A **global 128-task** limit can still be monopolized by a single spamming client if there is no per-Channel quota.

For example:

```text
Client A: 100 pending tasks
Client B:   1 task
Client C:   1 task
...
```

If A's tasks take a long time, B and C suffer higher latency even though total tasks have not exceeded the limit.

Solutions:

- Use **per-channel quotas** to stop one connection from taking all slots.
- When serving multiple users or tenants, add per-tenant/priority quotas.
- For workloads with distinct profiles (CPU-heavy, blocking DB, fast tasks), consider **separate executors** to avoid head-of-line blocking.
- Avoid a single global lock wrapping all of `business.process()`; a lock can negate the benefits of an executor.
- When using priorities, enforce anti-starvation mechanisms and clearly define priority classes.

Having too many pools also carries overhead (thread counts, scheduling, operational complexity). Choose pools according to real bottleneck resources and isolation needs.

## 13. CPU-bound and I/O-bound workloads need different sizing

| Task type | Characteristics | Policy recommendation |
| --- | --- | --- |
| CPU-bound (large JSON encoding, computation) | Occupies CPU while running | Workers near available CPU limit, short queue, reasonable batching |
| Blocking I/O (sync JDBC, filesystem) | Threads frequently wait | Workers depend on latency and downstream pools; needs timeouts and concurrency limits |
| Async I/O (non-blocking HTTP/DB client) | No worker needed to wait throughout | Focus on bounding in-flight/futures and callbacks |
| Very long-running tasks | May hold resources for minutes | Offload to a dedicated job queue/broker with its own lifecycle; return a job ID if protocol permits |
| Streaming | Multiple chunks over time | Byte/credit-based backpressure and end-to-end flow control |

For example, if a database pool allows at most 16 concurrent queries, raising the executor to 200 workers will not make the database process 200 queries simultaneously. Bound **in-flight queries** appropriately and place bounded queues/timeouts in front of the database.

Similarly, virtual threads (on supporting JDKs) reduce the waiting cost of certain blocking tasks, yet **do not eliminate** the need to bound concurrent requests, database connections, RAM, or downstream throughput.

## 14. Queue sizing and memory budgets

Never pick `queueCapacity` as an arbitrary convenient number. Determine:

1. Average/peak request rates and payload size distributions.
2. Average, p95/p99 execution times, and timeouts.
3. Worker count, CPU, DB connections, and downstream dependency capacity.
4. Acceptable queuing latency.
5. Channel count, slow-client ratio, and heap/direct memory budgets.
6. Overload semantics: reject, retry, pause, drop, or store-and-forward.

Example:

```text
Executor: 8 workers, average 50 ms per task.
Theoretical capacity (if CPU/downstream suffice): 8 / 0.05 = 160 tasks/s.

Arrival rate: steady 200 tasks/s.
Backlog grows by ~40 tasks/s.

Max queue: 120 tasks.
Without throttling, queue fills in ~3 seconds.
```

This is a simplified model; real execution time distributions often have long tails. Larger queue capacity is not automatically better: it can make users wait a long time only to **time out after consuming substantial resources**.

### 14.1. Total budget

Suppose there are 20,000 connections, each allowing up to 4 in-flight requests, and a node-wide limit of 128 requests. The node-wide cap (128) actually bounds total accepted requests; the per-channel quota (4) enforces fairness. Separate limits are needed for outbound responses and kernel/Netty buffers.

For requests with large `ByteBuf` payloads, you can enforce a `GlobalByteBudget` via CAS or a weighted semaphore—for instance, reserving `readableBytes()` before handoff and releasing upon completion. Do not try to represent multiple GiB in a `Semaphore` with permits exceeding `int` range; choose appropriate data types and overflow handling.

## 15. Metrics and system observability

Measure capacity, latency, and rejection signals:

| Metric | Meaning |
| --- | --- |
| `executor_active_threads` | Busy workers |
| `executor_queue_depth` | Tasks waiting for workers |
| `executor_rejected_total` | Count of rejected tasks |
| `business_inflight_global` | Accepted requests whose completion callback has not finished |
| `business_inflight_per_channel` (distribution, not labeled per channel) | Per-client fairness |
| `business_queue_wait_ms` | Time from submission to execution start |
| `business_execution_ms` | Business execution duration |
| `business_end_to_end_ms` | From receipt until response is placed in outbound |
| `eventloop_lag_ms` | EventLoop stall level |
| `channels_auto_read_disabled` | Channels currently throttling inbound reads |
| `channels_unwritable` | Channels experiencing outbound backpressure |
| `direct_memory_used`, heap, RSS, GC | Memory pressure |
| DB pool saturation, HTTP in-flight, timeouts | Downstream bottlenecks |

When `executor_queue_depth` rises, determine whether arrival rate increased, tasks slowed down, or a dependency bottlenecked. If `EventLoop` lag increases alongside `CallerRunsPolicy`, the EventLoop itself may be forced to run business work.

Avoid putting per-request or per-Channel IDs in metric labels, as that causes high cardinality. Use sampled logs or tracing when deep investigation is needed.

## 16. Testing with EmbeddedChannel and load testing

### 16.1. Unit testing

`EmbeddedChannel` is useful for testing handlers, pipelines, responses, and rejection policies. When tasks are offloaded to real workers, tests must coordinate worker completion and run `EmbeddedChannel` pending tasks deterministically, avoiding flaky timing/sleep-based assertions.

Test matrix:

| Scenario | Expected verification |
| --- | --- |
| 1 valid request, idle executor | Task runs on worker, reply has matching ID |
| 4 running requests on one Channel | Channel pauses auto-read per policy |
| Multiple messages decoded in one read | Hard cap is never exceeded, overload handled cleanly |
| Executor queue full | Rejects, releases quota properly, replies/notifies per protocol |
| 1 spamming client, many normal clients | Per-channel limit stops spammer from taking all slots |
| Business finishes out of order | Response still carries `requestId` for correlation |
| Client closes while task runs | Does not write to closed Channel, global quota released |
| Worker throws error | `inFlight` not leaked, returns appropriate error |
| EventLoop shuts down before callback | Held quota not leaked |
| Worker holds `ByteBuf` for a while | Balanced `retain`/`release`, no `IllegalReferenceCountException` |
| Long run with producer > consumer | Memory and queues do not grow unboundedly |
| Large responses / slow receiver | Outbound writability/quotas handled separately |

### 16.2. Integration testing

Use real sockets and a business service simulating latency controllably **inside workers**, not on the EventLoop. Vary client count, latency distributions, and request sizes to check:

- Sustainable throughput, p95/p99 latency, overload rate.
- Whether pending tasks ever exceed queue capacity.
- Whether any request hangs forever due to a leaked permit.
- When load stops, queue drains to low levels and auto-read resumes.
- Whether client retries themselves cause a retry storm.
- Whether slow or non-reading connections cause outbound RAM to grow without bound.

Testing **post-saturation recovery** is just as important as testing during saturation: a channel whose reads were paused without a resume path looks "idle" while actually wedged.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling synchronous JDBC right inside `channelRead0()` | Blocks EventLoop, raises latency across many Channels | Offload to executor or true async driver |
| `newFixedThreadPool()` without checking queue | Pending work grows huge | Construct `ThreadPoolExecutor` with bounded queue |
| `CallerRunsPolicy` in a Netty handler | Slow tasks run on EventLoop | `AbortPolicy` + overload handling |
| Calling `execute()` before checking quota | Task queue already piles up | Admission before submit/schedule |
| Bounding queue only, not in-flight count | Async callbacks/downstream still balloon | Full-request-lifecycle quota |
| Global quota only | Spamming client consumes shared capacity | Add per-channel/per-tenant quotas |
| Treating `AUTO_READ=false` as a hard cap | Decoder can still emit already-read messages | Enforce quota check on every request |
| Ignoring `RejectedExecutionException` | Lost tasks, leaked permits, or no reply | Release and reject explicitly |
| Releasing permit as soon as business finishes | Callbacks waiting on EventLoop still accumulate | Hold permit until callback completes |
| Worker keeps `ByteBuf` without `retain` | Use-after-release | Copy or proper `retain`/`release` |
| Keeping references after request cancellation | Direct memory leak | Clean up on all cancel/error paths |
| Out-of-order responses without `requestId` | Mismatched request-response pairing | Correlation ID or sequential queue |
| Shared executor for all heavy/light jobs | Light tasks queue behind slow tasks | Isolate by bottleneck class when needed |
| Waiting on `Future.get()` on EventLoop | Blocking or deadlock | Asynchronous listeners/callbacks |
| Not shutting down pool on service stop | Surviving threads/tasks, leaked resources | Lifecycle shutdown with deadline |

## 18. Production executor design workflow

1. **Measure workload:** CPU/IO profile, request rates and sizes, latency distribution, latency targets.
2. **Choose execution boundaries:** keep decoders and brief Channel operations on EventLoop; run potentially blocking business work on an appropriate executor.
3. **Define quotas:** per-channel, per-tenant (if needed), global count/byte budgets, and dependency in-flight limits.
4. **Configure bounded pools:** verified worker/queue sizes and `RejectedExecutionHandler` behavior.
5. **Design overload behavior:** busy responses/connection close, inbound pause/resume, backoff retries, and idempotency.
6. **Manage ownership:** copy/retain `ByteBuf`, handle cancel/timeout, release permits on every exit path.
7. **Preserve business semantics:** result ordering, `requestId`, timeouts, side effects, and exactly-once where supported by system mechanisms.
8. **Observe & test:** saturation, recovery, multi-client fairness, long load tests, slow receivers, and shutdown.
9. **Update using data:** choose worker counts, quotas, and latency budgets from metrics rather than guesswork.

## 19. Review questions

1. Why does adding 32 threads to an executor not guarantee the server can handle more requests if the database pool has only 8 connections?
2. Where can `Executors.newFixedThreadPool(8)` accumulate work when clients send too fast?
3. Why is `CallerRunsPolicy` dangerous when `execute()` is called from a Netty EventLoop?
4. When a worker has finished computing but the callback on the EventLoop has not yet run, does the request still occupy quota?
5. Does `setAutoRead(false)` guarantee that a single read will produce only one `channelRead0()`?
6. When receiving a `ByteBuf` via `SimpleChannelInboundHandler` and offloading to an executor, who is responsible for releasing it?
7. Why do server-wide quotas and per-Channel quotas need to coexist?
8. If response B completes before response A, does TCP automatically reorder them into the original request order?
9. Why can an executor with zero queued tasks still overload the system if it launches thousands of HTTP futures?
10. When a client disconnects mid-data-update, where is the boundary between cancelling network handling and cancelling the business transaction?

## 20. References

- **Netty 4.1 API:** `EventLoopGroup`, `EventExecutorGroup`, `ChannelHandlerContext`, `SimpleChannelInboundHandler`, `ByteBuf`, `ChannelConfig`, and `EmbeddedChannel`.
- **Java Concurrency API:** `ThreadPoolExecutor`, `ArrayBlockingQueue`, `Semaphore`, `RejectedExecutionException`, `RejectedExecutionHandler`, and `Future`.
- **Netty pipeline:** attaching handlers with `EventExecutorGroup` and the impact of offloading on callbacks, ordering, and buffers.
- **Queueing theory:** Little's Law and the relationship between throughput, wait time, and in-flight request count.

> **Remember:** An application executor frees the EventLoop from slow work **only when** it enforces bounded admission and saturation handling. Every queue, worker, callback, and in-flight request consumes resources; it is the application's responsibility to bound accepted work, signal overload promptly, and preserve data ownership.
