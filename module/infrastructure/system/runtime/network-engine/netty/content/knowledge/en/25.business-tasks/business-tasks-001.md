# Determining Work Suitable to Run on the EventLoop

## 1. Problem: a single business operation can slow down thousands of connections

Netty is an asynchronous networking framework: a small number of EventLoop threads can manage very many Channels. Each Channel is bound to an EventLoop to handle I/O events and pipeline tasks. **A single EventLoop can serve multiple Channels**, so the duration a handler holds the thread will also slow down other Channels waiting on the same EventLoop.

Suppose a server receives an order lookup request:

1. Receive and decode the TCP frame into a request.
2. Validate length, command code, and preliminary access permissions.
3. Query JDBC to retrieve the order status.
4. Encode and send the response.

Steps 1, 2, and small response encoding can usually execute quickly right on the EventLoop. Step 3 uses synchronous JDBC, which may wait for a connection, wait on the database, or be stalled by the network. If JDBC is called directly inside `channelRead`, the EventLoop thread is held for the entire wait duration and cannot continue serving other Channels normally.

The goal of this lesson in the **RUNTIME_NETWORK_ENGINE_NETTY** module is to choose the right place to run each business task when building asynchronous clients/servers with Netty, maintaining EventLoop responsiveness and controlling load. Both risk categories must be understood: **waiting/blocking** and **continuous computation that occupies CPU for too long**.

## 2. What does the EventLoop actually have to do?

A typical Netty event loop coordinates handling socket events, running callbacks in `ChannelPipeline`, executing tasks submitted to the executor, and running scheduled tasks. In a standard pipeline configuration, callbacks such as `channelRead`, `channelActive`, and `handlerAdded` run on the Channel's EventLoop, unless the handler is attached to a separate `EventExecutorGroup`.

Work that the EventLoop handles well has three characteristics:

- **Does not wait on external resources**: does not wait on a database, filesystem, blocking HTTP client, contended lock, or an incomplete Future.
- **Short and bounded**: the number of operations and amount of data to process are predictable; the task finishes quickly so the EventLoop returns to serving other Channels.
- **Tied to I/O and pipeline state**: updating protocol state, selecting handlers, adjusting `autoRead`, enqueuing writes, and running callbacks of completed tasks.

Not all Java code inside a handler belongs on the EventLoop. A method name like `channelRead0` or using Netty APIs does not automatically make a task asynchronous. For example, calling a synchronous DAO inside `channelRead0` is still blocking even if the server uses `NioEventLoopGroup`.

### Classification by example

| Task | Should it run directly on the EventLoop? | Condition or handling approach |
|---|---|---|
| Checking frame length, magic number, protocol version | Usually yes | Short check, does not traverse huge data |
| Command routing, looking up small in-memory configuration | Usually yes | Data already available; avoid contended locks |
| Updating Channel state, calling write/flush | Yes | Do not call `sync`/`await` to wait for the result |
| Parsing small JSON with bounded size and depth | Conditionally | Measure actual cost; large payload parsing needs separate handling |
| Synchronous JDBC/JPA queries | No | Offload to a pool for blocking I/O, or use a truly asynchronous client |
| Calling REST via synchronous client, synchronous file read/write | No | Use non-blocking APIs or an appropriate executor |
| Password hashing, large data compression, optimization algorithms | Usually no | CPU-intensive; offload to a bounded CPU pool |
| Generating reports, exporting large CSVs, processing millions of records | No | Run as background job/worker; return result later |
| Synchronous disk logging at high volume | No | Configure asynchronous logging or limit work on the I/O thread |

**Note:** There is no absolute threshold like "under 10 ms is safe". A task taking 2 ms can cause severe problems if invoked thousands of times per second on the same EventLoop.

## 3. How to decide where to execute a task

### Question 1: Can it wait outside the CPU?

Inspect the actual code path, including underlying libraries:

- Does it call `Thread.sleep`, `Future.get`, `CompletableFuture.join`, `CountDownLatch.await`, `BlockingQueue.take`, or a synchronous I/O method?
- Can it wait on a connection pool, semaphore, `synchronized`/lock, a cache miss requiring a remote query, or synchronous DNS?
- Does it wait on the EventLoop's own callback using `sync`/`await`? That case also carries a deadlock risk.

As long as there is **a possibility of unbounded waiting**, treat that task as a candidate to move off the EventLoop. Wrapping a blocking call in a lambda does not make it asynchronous; only when the lambda runs on another executor and the EventLoop does not wait for the result is the EventLoop freed from that work.

### Question 2: Does the task occupy CPU too long or scale with data size?

An algorithm that does not wait on I/O can still starve the EventLoop of time:

- Parsing a few hundred bytes of JSON is different from parsing a document of tens of MB.
- Validating a few fields is different from validating millions of elements.
- Computing a small header checksum is different from hashing an entire large file.
- Regex can execute very slowly on certain inputs; untrusted payloads need length and complexity limits.

Look at the **worst case**, not just the average duration. A task that occasionally takes 100 ms can cause p99 latency across many connections to spike even when the average looks fine.

### Question 3: Does cost multiplied by frequency fit the EventLoop budget?

Rough estimate:

~~~text
CPU consumed per second ≈ operations/second × CPU time per operation

Example: 2,000 messages/second × 0.4 ms/message = 800 ms CPU/second
~~~

That is already around 80% of **a single thread's** time just for this task; the EventLoop still has to read/write sockets and serve other Channels. The numbers are only an example for reasoning; in practice you need to measure throughput, latency, and Channel distribution across EventLoops.

### Question 4: Does the task depend on ordering and Channel state?

Updating session state, protocol state, backpressure flags, and response sending order are usually easiest to manage on the EventLoop. When dispatching multiple tasks to a worker pool, results may return **out of receive order**. Therefore, you must clearly decide whether the protocol allows out-of-order responses or requires attaching a sequence/request ID and reordering before writing.

### Question 5: When load increases, where does the system bound queues?

Offloading does not mean the system has infinite capacity. If it accepts 10,000 tasks/second while workers only complete 2,000 tasks/second, queues will grow, memory will be held longer, and latency will still degrade. Before going to production, you must bound queues, concurrent tasks, wait timeouts, and have an overload policy.

~~~mermaid
flowchart TD
    A[Receive request on EventLoop] --> B{Can it block or wait?}
    B -->|Yes| W[Worker / async I/O client]
    B -->|No| C{Short CPU, bounded data?}
    C -->|No| W
    C -->|Yes| D[Fast validation / state update on EventLoop]
    W --> E[Result completes]
    E --> F[Dispatch callback back to Channel EventLoop]
    D --> G[Write response / control read-write]
    F --> G
~~~

## 4. Bad example: calling blocking business logic from channelRead0

Suppose a decoder has already converted each request into a `String`. The following handler is easy to write but causes bottlenecks:

~~~java
final class BadBusinessHandler extends SimpleChannelInboundHandler<String> {
    private final BusinessService service;

    BadBusinessHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) throws Exception {
        // lookupBlocking() calls synchronous JDBC; can wait tens/hundreds of ms.
        String value = service.lookupBlocking(key);
        ctx.writeAndFlush("OK " + value + "\n");
    }
}
~~~

While `lookupBlocking` is waiting, the EventLoop cannot run subsequent I/O callbacks on that same thread. Increasing the number of EventLoops can only spread the load somewhat; it does not fix blocking inside the callback.

**Incorrect fixes to also avoid:** calling `Future.get` after submitting to a pool; using `CompletableFuture.supplyAsync` without specifying an executor for blocking tasks (which can pile up on the common pool); or calling `Thread.sleep` to "wait until idle" inside a handler.

## 5. Right-direction example: bounded worker pool and returning to the EventLoop

The following example illustrates the pattern for **synchronous query business logic**. The pipeline configuration assumes a decoder converts frames into `String` and an encoder converts response `String`s into bytes. `BusinessService` is a business interface that may call a database; database initialization/connection setup is outside the example.

~~~java
interface BusinessService {
    String lookupBlocking(String key) throws Exception;
}

// Create ONE shared pool at the application level, not one pool per Channel.
ExecutorService blockingPool = new ThreadPoolExecutor(
    8, 8, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);

final class BusinessHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService blockingPool;
    private final BusinessService service;

    BusinessHandler(ExecutorService blockingPool, BusinessService service) {
        this.blockingPool = blockingPool;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        // Cheap and bounded check: keep on EventLoop.
        if (command.length() > 256) {
            ctx.writeAndFlush("ERR too long\n");
            return;
        }

        final String key = command.trim(); // String is immutable data.

        try {
            blockingPool.execute(() -> {
                try {
                    // The part that may wait on JDBC runs on a worker, not holding EventLoop.
                    final String value = service.lookupBlocking(key);

                    ctx.executor().execute(() -> {
                        // Synchronize response handling with the Channel's EventLoop.
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("OK " + value + "\n");
                        }
                    });
                } catch (Exception failure) {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("ERR internal\n");
                        }
                        ctx.fireExceptionCaught(failure);
                    });
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool/queue is full: signal overload immediately on EventLoop.
            ctx.writeAndFlush("ERR busy\n");
        }
    }
}
~~~

Key takeaways from the example:

1. The EventLoop only validates the small request and submits the work, after which it can handle other I/O.
2. Blocking JDBC runs on a dedicated pool with **8 workers and a queue of at most 256 tasks** (illustrative values, must be measured and tuned).
3. The result is dispatched back to `ctx.executor()` before further Channel state manipulation and writing the response; `get`/`join` is never called to wait.
4. When the pool is full, the handler returns `ERR busy` instead of pushing unbounded work into memory.
5. Because the inbound type is `String`, the example does not need to transfer `ByteBuf` ownership across threads.

This is a **minimal skeleton**, not yet a full production implementation: multiple requests on the same Channel can complete out of order; you need to add **per-Channel** in-flight limits, timeouts, cancellation of tasks no longer needed, safe error response selection, retry policy, and handling when the executor/EventLoop is shutting down. If the protocol requires ordered responses, a bounded reordering buffer or sequential per-Channel processing is needed.

### Another option: attaching a DefaultEventExecutorGroup to a handler

Netty allows adding a handler with a separate `EventExecutorGroup`, for example:

~~~java
EventExecutorGroup businessExecutors = new DefaultEventExecutorGroup(8);
pipeline.addLast(businessExecutors, "businessHandler", businessHandler);
~~~

Callbacks of that handler run on the assigned executor instead of the Channel's I/O thread. This approach is suitable when you want to move an entire handler's work to a separate executor group; it also preserves callback sequentiality within the corresponding context. However, **that executor is still a finite resource**. If the handler waits too long on JDBC, Channels sharing that executor group can still be affected. You need to manage the group lifecycle, monitor queue depth, and choose an appropriate load-limiting strategy. Avoid scattering arbitrary thread groups without a resource budget.

## 6. Distinguishing three business processing models

| Model | Characteristics | When to choose |
|---|---|---|
| Process directly on EventLoop | Minimal context switching, keeps protocol logic on one thread | Short, non-blocking work with measured cost |
| Worker pool for blocking I/O | EventLoop submits and receives result later; worker may wait | Must integrate synchronous JDBC/SDK/API that cannot be replaced yet |
| Truly asynchronous I/O client | Does not occupy a worker while waiting on external resources; callback completes when result is ready | High load and a reliable async driver/client exists |

A client returning a `Future`/`CompletionStage` is **not guaranteed** to be internally non-blocking. You must check how the driver performs I/O. Additionally, CPU-heavy tasks (such as decryption/signature verification on large payloads) should use a **separate CPU pool** sized to CPU cores, rather than mixing them into the pool waiting on JDBC. Mixing them makes network waiting and computation contend for resources unpredictably.

Operations like `SslHandler`, codecs, and writing to `ChannelPipeline` are part of the network data path. Do not blindly offload everything just because it "looks complex"; measure actual cost, pay attention to frame sizes, and understand the execution mechanism of each handler. A TLS callback or decoding huge data can still become a CPU bottleneck requiring redesign.

## 7. Preserving ordering and data integrity across thread boundaries

### 7.1. Worker results can return out of order

For two requests A then B on the same Channel, the pool may execute:

~~~text
EventLoop:  recv A ---- recv B ---------------------- write B ---- write A
Worker 1:          [A: slow DB wait ----------------- complete]
Worker 2:                    [B: fast DB reply -- complete]
~~~

If the protocol has a request ID and allows out-of-order replies, the client can correlate results by ID. If the protocol requires ordering, use an incrementing sequence and a bounded result buffer, or execute requests sequentially on the same Channel. Ordering must be paired with an in-flight limit to prevent unbounded retention of B's result while A is too slow.

### 7.2. ByteBuf ownership and reference counting

Netty's `ByteBuf` can use reference counting and is generally **not safe if multiple threads access it, modify `readerIndex`/`writerIndex`, or mutate memory concurrently**. In particular, `SimpleChannelInboundHandler` automatically releases reference-counted messages by default after `channelRead0` returns.

When offloading processing to a worker:

- If the message is small and bounded, you can parse/copy it on the EventLoop into an immutable DTO or privately owned `byte[]`; the worker uses that DTO/`byte[]`. Factor in the copy cost.
- If passing a `ByteBuf` is unavoidable, clearly define who retains and who releases it, avoiding use-after-free; limit the number of buffers held by pending tasks.
- Do not read/modify the same `ByteBuf` concurrently from EventLoop and worker. `retain` only extends memory lifetime; it does **not** make `ByteBuf` thread-safe.
- When the Channel closes or a task is cancelled, retained data must still be released in the right place; late results must be appropriately discarded.

Choosing how to pass data is part of the offload decision, because copying large payloads on the EventLoop can also cause a CPU bottleneck.

### 7.3. Returning results to the state-owning thread

Netty's write APIs support calls from other threads via appropriate scheduling, but centralizing business state mutations tied to a Channel on the EventLoop helps prevent race conditions and makes ordering easier to reason about. In the example, `ctx.executor().execute(...)` is the explicit handoff back to the owning thread. The callback must check that the Channel is still usable and consider whether the task has expired before writing.

## 8. Backpressure: offloading must come with load limits

A resilient design usually has **two tiers of limits**:

1. **System-wide:** worker count, queue capacity, queue wait timeout, rejection policy, and downstream resource limits (DB connection pool, rate limit).
2. **Per-Channel/tenant:** number of in-flight requests, amount of unsent data, number of responses awaiting ordering, quotas, and timeouts.

With TCP, when per-Channel backlog grows, you can temporarily disable `autoRead` on the Channel and re-enable it once in-flight count drops below a low threshold. This is a slowdown signal toward the receiving source. However, **`setAutoRead(false)` does not clear frames already read or decoded**, and toggling the flag does not replace internal queue limits. Updates to `autoRead` and in-flight counters should be controlled on the EventLoop; avoid rapid toggling using high/low watermarks.

On the outbound side, monitor `channel.isWritable()` and `WriteBufferWaterMark` to avoid piling up more data when the write buffer is already too full. An unwritable Channel needs a policy for bounded response buffering, delaying data generation, or closing overly slow connections; do not accumulate results in RAM without bound.

Overload behaviors can be chosen per business requirements: returning a protocol-level busy/retry-after error, throttling reads, timing out, rejecting new requests, or disconnecting quota violators. Blind retries inside workers can amplify load on downstream systems.

## 9. Measure instead of guessing

When evaluating whether a task is short enough to stay on the EventLoop, measure at least:

| Metric | Interpretation hint |
|---|---|
| Callback/handler execution time (p50, p95, p99, max) | Spot spikes from large payloads, GC, locks, or CPU work |
| EventLoop lag / scheduled task delay | Sharp increases indicate the EventLoop is being held or overloaded |
| Worker queue size, queue wait time, rejection count | Determine whether the bottleneck moved from EventLoop to pool |
| Per-Channel in-flight and responses awaiting ordering | Detect a single connection holding excessive resources |
| Write buffer, channel writability, end-to-end response latency | Observe backpressure and client impact |
| Per-thread CPU, thread dumps, JFR/profiler | Find blocking JDBC, lock contention, heavy parsing/hashing |

You can measure handler duration with `System.nanoTime()` on critical paths and export histograms. Do not synchronously log every message on the hot path because logging itself can slow down the EventLoop. For asynchronous processing, separate **EventLoop execution time**, **queue wait time**, **worker execution time**, and **total response time**; a single aggregate number hides the bottleneck.

A useful experiment: run many Channels sending short heartbeats while one Channel continuously sends slow lookup requests. If the lookup runs directly on the EventLoop, heartbeat latency on Channels sharing that EventLoop will increase noticeably. After offloading and load limiting, heartbeats should remain stable, while the worker queue and busy responses reflect true downstream capacity.

## 10. Common implementation pitfalls

| Symptom | Common cause | Fix |
|---|---|---|
| One slow DB request delays many sockets | Blocking JDBC/HTTP inside `channelRead` | Move blocking work to a worker or async client |
| EventLoop at 100% CPU without blocking API calls | Heavy parse, serialize, compress, encrypt, or long loops | Profile hotspots; bound payloads; offload CPU-heavy work |
| Thread count grows with connection count | Creating `new Thread`/new pool per Channel | Use an application-managed shared pool |
| Low CPU but rising latency and RAM | Unbounded worker queue or responses awaiting ordering | Bounded queue, per-Channel limits, timeouts |
| Client sometimes receives out-of-order results | Multiple jobs finishing at different times | Request ID, resequencing, or sequential processing |
| `IllegalReferenceCountException` after offload | `ByteBuf` auto-released before worker used it | Copy to DTO or manage `retain`/`release` explicitly |
| Handler waits on Future and app hangs | `await`/`sync`/`get`/`join` on EventLoop | Async callbacks; never wait synchronously |
| Connection closes but job still holds memory | Missing cancellation/timeout and cleanup | Bind request lifecycle, release data promptly |

## 11. Practical workflow to classify a new feature

Suppose you need to add a `CALCULATE_PRICE` command with steps: validate product code, fetch price from in-memory cache, call promotion service over HTTP, compute total, and return response. Implement and review in order:

1. **Map the request path:** mark every I/O operation, lock, CPU step, and max data size. Verify whether the HTTP client is blocking or non-blocking.
2. **Keep cheap parts on EventLoop:** framing checks, length limits, command validation, reading immutable in-RAM cache, and updating protocol state.
3. **Move waiting parts off:** use truly async HTTP if suitable; if only a blocking client is available, use a dedicated bounded pool.
4. **Define results and ordering:** attach request ID, timeout/cancellation, and late-result rules when the Channel has closed.
5. **Apply load limits:** max in-flight, bounded queue, busy policy, `channel.isWritable` checks, and read throttling under overload.
6. **Verify behavior:** test handler with `EmbeddedChannel` for validation and error replies; test worker with a controllable executor to verify EventLoop never waits, errors are handled, results follow contract order, and buffers do not leak.
7. **Measure under load:** compare p99 EventLoop lag, end-to-end latency, rejection counts, and memory when downstream is fast/slow/failing.

### Self-check questions

1. A price calculation takes only 30 microseconds, always uses in-RAM data, and needs no contended lock. Must it be offloaded? **No**: usually keep it on the EventLoop if frequency and total CPU budget allow.
2. A library returns `CompletableFuture` but runs blocking JDBC internally. Is it truly non-blocking? **Not necessarily**: inspect the implementation and executor used.
3. JDBC is offloaded, but the queue can hold 100,000 requests. Is backpressure solved? **No**: the EventLoop is blocked less, but backlog, memory, and latency can still grow unboundedly.
4. Is it safe to retain a `ByteBuf` and let EventLoop and worker mutate indices concurrently? **No**: `retain` manages lifetime, not thread-safe concurrent access.
5. When the worker returns B before A, can B be written first? **Depends on the protocol contract**: if sequential order is required, reorder or process serially; if request IDs are supported, out-of-order responses may be allowed.

## 12. Guiding principle

The EventLoop should handle **I/O and fast, bounded coordination**. Work that waits on external resources or consumes CPU for a long time must be decomposed, use an asynchronous client, or move to a dedicated executor. After offloading, you still must manage ordering, data ownership, timeouts, queues, backpressure, and Channel lifecycle. The final decision relies on each task's characteristics **and measurements under realistic load**, because even a short code snippet can become the bottleneck of an entire Netty server.
