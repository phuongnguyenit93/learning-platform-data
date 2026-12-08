# Offloading Blocking I/O and Long Computations to a Dedicated Executor

## 1. Why must business tasks be separated from the EventLoop?

Netty builds asynchronous network clients/servers around the **EventLoop**. A single EventLoop typically serves many Channels: receiving read events, running handlers in the pipeline, writing data, completing I/O operations, and executing queued callbacks. Within a Channel, regular handlers are invoked sequentially on the EventLoop bound to that Channel. Therefore, a long-running business task can slow down **every other Channel sharing the same EventLoop**, not just the current request.

For example, a handler receives an account lookup command and calls synchronous JDBC taking 800 ms. If that call runs directly inside `channelRead0` on the EventLoop, that thread cannot serve other connections promptly during the wait. Similarly, a heavy computation occupying the CPU continuously for 800 ms also causes the EventLoop to miss many I/O cycles.

The goal of this lesson is to design the processing flow:

1. **EventLoop** decodes, validates input, and hands heavy work off to an appropriate executor.
2. **Worker/executor** runs blocking calls or long computations; concurrent and queued task counts are controlled.
3. **EventLoop** receives the result, updates Channel-bound state, and sends the response.

This is a core skill when organizing **business tasks** in the Netty module: protecting network responsiveness while retaining control over timeouts, backpressure, memory, and connection lifecycle.

## 2. Identifying work types accurately

| Work in handler | Characteristics | Handling approach to consider |
| --- | --- | --- |
| Header checks, small in-memory config lookup, simple routing | Short, non-blocking, predictable cost | Run on EventLoop |
| Synchronous JDBC, synchronous HTTP calls, blocking file reads, lock/condition waits | Thread may wait on external resources | Offload to an executor for blocking I/O; set timeouts at the I/O library level |
| Encrypting or processing large data, bulk compression, reporting, complex calculations | Holds CPU long even without I/O | Offload to a CPU executor; limit thread count and input size |
| Netty non-blocking APIs or async clients returning Future/callback | No need to hold a thread waiting for result | Use async APIs and callbacks; only offload truly heavy processing |

**Distinguishing blocking from asynchronous:** an API returning a `Future` is not guaranteed to be non-blocking internally; conversely, calling `get()`, `join()`, `await()`, `Thread.sleep()`, or waiting on locks on the EventLoop turns a `Future`-based flow into thread blocking. Inspect **what code actually executes** inside the handler.

Offloading work to a pool does not make the task itself run faster in absolute terms. It lets the EventLoop return quickly to I/O, while request latency still includes **queue wait time, execution time, and time to return to the EventLoop**.

## 3. Recommended processing flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant P as Business executor
    participant S as Blocking/CPU service
    C->>E: Request
    E->>E: Decode, validate, bound input
    E->>P: Submit(task)
    E-->>E: Continue handling other Channels' I/O
    P->>S: Execute business logic
    S-->>P: Result or error
    P->>E: eventLoop.execute(callback)
    E->>E: Check Channel, timeout, ordering
    E-->>C: writeAndFlush(response)
~~~

Define the **admission threshold** clearly before submitting. If 50,000 connections send slow commands simultaneously, an executor with eight workers could still hold tens of thousands of tasks, increasing memory usage and wait times. Therefore, thread separation must be paired with queue limits and an overload policy.

## 4. Approach 1: Attaching DefaultEventExecutorGroup to a business handler

Netty allows specifying an `EventExecutorGroup` when adding a handler to the pipeline. Calls to that handler are dispatched to the executor group instead of running on the Channel's EventLoop.

Example server receiving UTF-8 lines terminated by a newline character. Assume `repository.findByKeyBlocking(key)` is a synchronous API with a database-side timeout, returning a string and potentially throwing `RuntimeException`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import java.nio.charset.StandardCharsets;

// Created once at application level, shared across Channels.
EventExecutorGroup blockingGroup = new DefaultEventExecutorGroup(8);

// Inside initChannel() of ChannelInitializer:
ChannelPipeline p = ch.pipeline();
p.addLast("frame", new LineBasedFrameDecoder(4096));
p.addLast("decoder", new StringDecoder(StandardCharsets.UTF_8));
p.addLast("encoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast(blockingGroup, "business", new SimpleChannelInboundHandler<String>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) {
        try {
            // Runs on blockingGroup, not on the I/O EventLoop.
            String value = repository.findByKeyBlocking(key);
            ctx.writeAndFlush("OK " + value + "\n");
        } catch (RuntimeException ex) {
            // Log error with request ID server-side; do not expose internals to client.
            ctx.writeAndFlush("ERR processing\n");
        }
    }
});

// When the application actually stops, release group per server lifecycle:
// blockingGroup.shutdownGracefully().sync();
~~~

Key points explained:

- Frame/decoder handlers still execute via the normal pipeline. The `business` handler is registered with `blockingGroup`, so blocking work in `channelRead0` does not occupy the I/O EventLoop.
- Create **a separate handler instance per Channel** in the example; do not share a `SimpleChannelInboundHandler` with mutable state across connections unless thread safety is explicitly designed.
- Netty ensures Channel writes from another thread are scheduled through the pipeline properly. However, when manipulating **application state owned by the EventLoop**, dispatch a callback back to the right EventLoop via `ctx.channel().eventLoop().execute(...)`.
- Do not create a new group per connection or per request. Create and manage the group at the server level; call `shutdownGracefully` on service stop after in-flight tasks are handled.
- `ExecutorGroup` manages event dispatch, but its default configuration **does not replace** explicit policies for queue bounds, pending work limits, and load shedding. Check queue settings for your Netty version if hard limits are needed.

This approach is concise when **the entire handler** performs blocking business logic and per-handler event ordering should be preserved by Netty's ordered executor selection. When per-request deadlines, admission control, or separating independent task groups are needed, explicit submission shown next is usually easier to govern.

## 5. Approach 2: Submitting to a ThreadPoolExecutor with a bounded queue

In this approach, the handler still receives data on the EventLoop. It performs only lightweight work, submits the task to a pool, and immediately returns control to Netty. The example uses two parts: a shared pool and a handler that does not retain `ByteBuf` after `channelRead0` returns.

**Pool initialization at application level:**

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8,                             // corePoolSize
    8,                             // maximumPoolSize
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128), // bounded waiting tasks
    new ThreadPoolExecutor.AbortPolicy()
);

// In initChannel(), after decoder and encoder:
// pipeline.addLast("business", new BusinessTaskHandler(
//     businessPool, key -> repository.findByKeyBlocking(key)));
//
// On server close: stop accepting new requests, apply
// draining/cancel policy, then shut down pool at application level.
~~~

**Handler making the blocking call asynchronous:**

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

public final class BusinessTaskHandler
        extends SimpleChannelInboundHandler<String> {

    private final Executor businessPool;
    private final Function<String, String> blockingService;

    public BusinessTaskHandler(
            Executor businessPool,
            Function<String, String> blockingService) {
        this.businessPool = businessPool;
        this.blockingService = blockingService;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        try {
            CompletableFuture
                .supplyAsync(() -> blockingService.apply(request), businessPool)
                .whenComplete((result, failure) -> {
                    // Callback may run on a worker or another thread;
                    // marshal Channel updates back to the I/O EventLoop.
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return; // client already disconnected
                        }
                        if (failure != null) {
                            ctx.writeAndFlush("ERR processing\n");
                        } else {
                            ctx.writeAndFlush("OK " + result + "\n");
                        }
                    });
                });
        } catch (RejectedExecutionException overloaded) {
            // AbortPolicy rejects when all workers and queue are full.
            // For production protocols, return a structured overload error code.
            ctx.writeAndFlush("ERR busy\n");
        }
    }
}
~~~

In the example, the inbound `String` is already decoded, length-bounded, and immutable. Thus, passing `String` to a worker is safer than passing a `ByteBuf` subject to auto-release. In a real system, validate access permissions on input, bound request sizes, log with request IDs, and avoid exposing raw exceptions to clients.

Here `ThreadPoolExecutor` has at most **8 running tasks** and **128 queued tasks**, excluding requests not yet read at the socket layer. When both workers and queue are full, `AbortPolicy` throws `RejectedExecutionException` so the handler responds with overload. Do not use `CallerRunsPolicy` on a pool submitted from the EventLoop: when full, the EventLoop itself would execute the blocking task, defeating thread separation. `DiscardPolicy` is also dangerous because it drops tasks without notifying the client.

**Note on ordering:** multiple requests on the same Channel running on the pool may complete out of receive order. Marshaling callbacks back to the same EventLoop only serializes **when the callbacks run**; it does not automatically restore original request order. For concurrent request/response protocols, include a request ID in responses and correlate by ID; for strictly ordered protocols, use per-Channel queuing or a bounded buffering/reordering mechanism.

## 6. Data lifecycle, thread safety, and reference counting

Separating threads exposes three classes of bugs often hidden when everything runs sequentially on the EventLoop.

### 6.1. ByteBuf and reference-counted objects

Netty uses `ReferenceCounted` for many objects, most notably `ByteBuf`. `SimpleChannelInboundHandler` automatically releases the message after `channelRead0` finishes by default. If you pass **the `ByteBuf` itself** to a worker without keeping an extra reference, the worker may read already-freed memory.

Two valid ways to handle this:

1. On the EventLoop, copy/decode the needed data into an independently owned object (such as an immutable DTO, copied `byte[]`, or `String`) before submitting. This is usually the simplest approach.
2. If passing `ByteBuf` is truly necessary, call `retain()` before handing off the work and ensure `release()` is called **exactly once** on every worker exit path, including errors, rejections, cancellations, and shutdown. Clearly define who owns the reference; avoid using the `ByteBuf` concurrently across threads if `readerIndex`/`writerIndex` are mutated.

Example ownership skeleton when retaining a `ByteBuf`:

~~~java
ByteBuf retained = input.retain();
try {
    pool.execute(() -> {
        try {
            processReadOnly(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException ex) {
    // Task was not accepted so the worker cannot release it for us.
    retained.release();
    onOverloaded();
}
~~~

This skeleton assumes `input` remains owned by the handler until `channelRead0` ends and `processReadOnly` does not write to the data; releasing the initial reference remains the responsibility of the owning handler/codec. If tasks are accepted but never run due to `shutdownNow()`, the architecture must drain and release pending tasks. That is why passing decoded DTOs is preferred over keeping `ByteBuf`s across queues.

### 6.2. Channel-bound state

Counters, login session maps, response queues, or handler fields are usually designed assuming only the EventLoop touches them. If workers mutate that state directly, race conditions can occur. Establish a consistent rule: **workers compute or call blocking services; the EventLoop owns Channel state and emits responses**.

In Approach 2, `ctx.channel().eventLoop().execute(...)` always returns callbacks to the Channel's I/O EventLoop. Note that `ctx.executor()` is not always the EventLoop: if the handler is attached to a separate `EventExecutorGroup` like in Approach 1, `ctx.executor()` may point to the handler's executor.

### 6.3. Connection close and task cancellation

A client may close the Channel while JDBC is still running. Before writing, check `channel.isActive()` on the EventLoop; also bound task lifetime and release all held slots/memory. `Future.cancel(true)` or `CompletableFuture` timeouts do not guarantee terminating a blocking I/O call; HTTP/database connections need their own timeouts and compatible client cancellation mechanisms.

## 7. Timeouts, late results, and overload

A complete design must treat **timeouts and task rejections** as normal states of a resource-bounded system.

**Lifecycle of a request with a deadline:**

1. The EventLoop assigns a request ID, records the deadline, and schedules a timeout via `eventLoop.schedule(...)`.
2. Attempt to acquire an admission slot and submit to the executor. If over capacity, return a protocol-appropriate busy/retryable code; do not queue unboundedly.
3. The worker executes the task; the JDBC/HTTP library must have appropriate connect/read/query timeouts, potentially shorter than the total deadline.
4. When the result returns to the EventLoop, verify the Channel is still active and the request is still pending. If so, mark completed, cancel the timeout, and send **one** response.
5. If the timeout fires first, mark completed and send the timeout response; late results are discarded. Release slots and resources along a single path, even if the task finishes after the timeout.

Marking completion should happen on the same EventLoop when both timeout and completion callbacks return there. You can then use per-request state owned by the EventLoop instead of contended updates from multiple workers. If cross-thread updates are unavoidable, use proper synchronization or atomic state.

**Multi-layer backpressure:**

- **Admission:** bound running plus queued tasks, server-wide and/or per client; reject controllably when full.
- **Inbound:** for suitable protocols, pause reads via `ChannelConfig.setAutoRead(false)` when exceeding thresholds and resume when load drops. Do this on the EventLoop and design high/low watermarks to avoid flapping. Pausing reads does not immediately clear data already buffered in kernel/Netty buffers.
- **Outbound:** watch `channel.isWritable()` and write queue watermarks; do not keep generating unbounded responses for a slow-reading client. `channelWritabilityChanged` events help regulate emission rate.
- **Downstream:** thread pools must not exceed the capacity of the database connection pool, internal services, and CPU/RAM limits. Adding workers cannot fix an already saturated database.

When a pending response can no longer be held safely, the protocol should define an overload error code and bounded retry guidance; avoid processing a timed-out request and still emitting a late result.

## 8. Selecting and operating executors

| Decision | Practical guideline | Risk if ignored |
| --- | --- | --- |
| Separate pools by work type | Blocking I/O pool and CPU pool should usually be independent; for very slow business work, consider a separate bulkhead | One slow request group starves workers of another group |
| CPU worker count | Start near allocated effective CPU cores, then measure and tune | Too many threads cause CPU contention and context switching |
| Blocking I/O worker count | Measure wait time, downstream latency, connection pool size, and system limits | Too small causes long waits; too large exhausts downstream resources |
| Queue | Use bounded queues and per-client limits if needed | Request accumulation, rising latency, OOM risk |
| Rejection | Detect immediately, reply busy or throttle intake per protocol contract | Silent request drops or EventLoop forced to run tasks |
| Shutdown | Stop accepting new work, decide drain/cancel, reclaim resources, shut down pool per lifecycle | Lost responses, resource leaks, non-exiting threads |

With Java 21+, virtual threads can make writing blocking APIs easier, but you still need to bound concurrent requests and downstream connections. Virtual threads do not make CPU-heavy computations free of CPU cost, nor do they eliminate timeouts, backpressure, or `ByteBuf` management.

**Metrics to observe together:** I/O event-loop lag; executor queue depth; active worker count; rejected task count; queue wait and execution time; deadline exceeded rate; percentile response times; downstream connection pool usage; bytes pending write; and mid-flight disconnect rate. Looking only at CPU utilization misses I/O waiting or continuously growing queues.

## 9. Common bugs and verification

| Symptom | Common cause | Verification/fix |
| --- | --- | --- |
| Multiple Channels see latency spikes when one request is slow | JDBC, `sleep`, `get`/`join`, or large computation on EventLoop | Identify executing thread, offload blocking path, measure event-loop lag |
| Executor queue grows endlessly, mass request timeouts | Unbounded intake; workers slower than arrival rate | Bound queue/in-flight, rejection, inbound backpressure |
| Response for request B arrives before A | Two tasks finished out of order | Use correlation ID or preserve per-Channel ordering |
| `IllegalReferenceCountException` or corrupted payload | `ByteBuf` auto-released before worker used it; unsafe concurrent access | Decode/copy before submit or `retain`/`release` with clear ownership |
| Timed out yet still sends another response | Missing shared terminal request state between timeout and callback | Coordinate all state transitions on EventLoop and send only once |
| EventLoop still stalls despite using a pool | `CallerRunsPolicy`, heavy callback returning to EventLoop, or blocking work before submit | Log thread names, profile code paths, avoid business logic in callbacks |
| Increased workers but throughput dropped | Downstream database/HTTP saturated, pool contention | Measure downstream concurrency, connection pool, queue wait, apply bulkheads |

**Recommended practice scenario:** build an echo server with a simulated 500 ms slow lookup and many concurrent Channels. First try calling the task directly on the EventLoop; then use an 8-worker pool with a 128-task queue, send load exceeding processing capacity, and compare short request latency against rejected task counts. Next, disconnect clients mid-flight, trigger task failures, and let results arrive after the deadline. Verify at most one response per request, rejected tasks do not block the EventLoop, the queue stays within bounds, and no resources leak.

With `EmbeddedChannel`, you can test handler and callback logic using a controllable fake executor/service; when combining with a real executor, coordinate using `CountDownLatch` or `Future` and run `EmbeddedChannel`'s pending tasks at the right moments. Avoid tests relying primarily on `Thread.sleep`, which flake depending on machine speed. Final performance testing still requires a real server, many connections, and monitoring threads/queues/latency.

## 10. Checklist when adding to a new handler

- Is pre-submit work genuinely small and non-blocking on the EventLoop?
- Is input size-bounded, properly decoded, and given clear memory ownership?
- Does the pool have adequate resources, proper lifecycle sharing, and bounded queue/in-flight limits?
- Are there overload policies, downstream timeouts, and an overall request deadline?
- Does the callback verify request/Channel state, guarantee one response, and respect protocol ordering?
- Are there inbound/outbound throttling mechanisms and metrics for queue wait, rejections, and latency?
- Have errors, disconnects, shutdown, and late-result scenarios been tested?

When these points are met, Netty handlers can integrate synchronous business tasks or long computations while maintaining the responsiveness of the EventLoop architecture. The key is **clear execution boundaries** and **controlling the amount of in-flight work in the system** at all times.
