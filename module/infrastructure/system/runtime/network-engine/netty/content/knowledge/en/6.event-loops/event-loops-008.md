# Blocking with Sleep, Synchronous I/O, or Waiting on Futures on an EventLoop

## 1. The Core Problem: One Blocking Call Can Slow Down Many Connections

In the **EventLoop** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients and servers with Netty and learn how to avoid blocking the `EventLoop`. This is especially critical when an application simultaneously handles TCP/UDP, decodes data in a `ChannelPipeline`, uses `ByteBuf`, TLS, backpressure, and other business operations.

An **EventLoop** is a loop that processes I/O events and assigned tasks for a set of `Channel`s. In the common NIO transport, an `EventLoop` is bound to a single thread during its active operation; **many channels can share that same thread**. If a handler performs a blocking operation, the thread cannot return to handle reads/writes, timers, and callbacks for the other channels waiting on it.

This lesson focuses on three error categories:

1. **Sleeping on the EventLoop:** `Thread.sleep()`, `TimeUnit.sleep()`, or idle waits inside a callback.
2. **Synchronous I/O on the EventLoop:** blocking JDBC, `InputStream.read()`, synchronous HTTP clients, file operations, or any dependency that waits for results.
3. **Waiting on Futures on the EventLoop:** `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()`, or `ChannelFuture.sync()/await()` when the result is not yet complete.

Common consequences: rising p99 latency, slow responses across sibling channels on the same loop, spurious timeouts, swelling outbound queues, delayed TLS handshakes and heartbeats—often misdiagnosed as "a slow network."

> **Rule:** Handlers running on an I/O EventLoop must be fast and must never wait on incomplete work. Use callbacks/listeners or offload blocking work to a bounded executor, then handle results asynchronously.

## 2. What Work Does an EventLoop Process?

### 2.1. An EventLoop Is Not a Dedicated Thread per Client

In a typical Netty TCP server:

- `ServerBootstrap` uses a **boss EventLoopGroup** to manage the listening channel and accept connections.
- The **worker EventLoopGroup** processes I/O on accepted TCP child channels.
- Each channel is normally registered to **one** worker `EventLoop` for its active lifetime.
- One worker EventLoop can serve **many** channels.
- `ChannelPipeline` holds handlers; most handler callbacks execute on the channel's EventLoop **unless** a handler is configured with a different executor.

```mermaid
flowchart TB
    C1["TCP Channel A"] --> L["Worker EventLoop #1"]
    C2["TCP Channel B"] --> L
    C3["TCP Channel C"] --> L
    C4["TCP Channel D"] --> R["Worker EventLoop #2"]
    C5["TCP Channel E"] --> R
    L --> P["I/O readiness + task queue + scheduled tasks"]
    R --> Q["I/O readiness + task queue + scheduled tasks"]
    P --> H["Pipeline callbacks"]
    Q --> H2["Other pipeline callbacks"]
```

If `Channel A` makes `EventLoop #1` sleep for 500 ms, channels B and C must normally wait for the loop to resume, even though they are **completely unrelated in business logic**. Channels D and E can keep running on EventLoop #2, though shared resources like CPU, DB, allocators, or executors can still widen the impact.

### 2.2. How Does the Loop Execute Work?

A conceptual model:

```text
loop:
  select sockets with ready events (read/write/accept)
  process I/O and dispatch callbacks through ChannelPipeline
  run submitted tasks and due scheduled tasks
  repeat loop
```

Actual Netty versions use time-allocation strategies between I/O and tasks that can vary by transport, version, and configuration. The diagram simply illustrates that callbacks and tasks **must yield control back** so the loop can continue.

Example of a TCP read handler:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message) {
    // This method normally runs on the Channel's EventLoop.
    // Netty does not allocate a separate thread per message.
    handle(message);
}
```

If `handle()` consumes 20 ms of CPU per callback, an event loop handling many consecutive messages will suffer high latency even without calling `sleep`. Thus both **blocking I/O** and **excessively long CPU-bound work** can hold an EventLoop too long; their mitigations differ, though.

## 3. What Happens When a Handler Calls `sleep`?

Suppose 1,000 TCP connections are distributed roughly evenly across 4 worker EventLoops. One handler on one loop executes:

```java
Thread.sleep(200); // Wrong if the callback runs on the EventLoop.
```

For 200 ms, that loop cannot service any other callbacks. If roughly 250 connections are assigned to that loop, even connections that never sleep may experience delayed I/O or callback handling.

```mermaid
sequenceDiagram
    participant A as Channel A
    participant EL as EventLoop #1
    participant B as Channel B
    participant T as Timer/heartbeat
    A->>EL: channelRead("A")
    Note over EL: Thread.sleep(200 ms): thread is blocked
    B->>EL: READ ready (must wait)
    T->>EL: Timer due (must wait)
    Note over EL: 200 ms later the thread resumes
    EL-->>B: channelRead("B")
    EL-->>T: Run delayed timer task
```

That is **event-loop-level head-of-line blocking**: an earlier callback holds the shared execution path, forcing subsequent events to wait.

Cascading effects:

- **p95/p99 latency climbs:** fast requests pay the loop-waiting penalty.
- **Heartbeats and timeouts skew:** scheduled tasks become due without running; idle detection or ping transmission lags.
- **TLS handshakes slow down:** TLS I/O callbacks and related timeouts may miss timely execution.
- **Pending writes accumulate:** other producers or the app enqueue writes while the loop stalls flushing to sockets.
- **Backpressure triggers:** watermarks may be exceeded, `isWritable()` turns false; if app queues are unbounded, memory grows.
- **Load snowballs:** timeout retries generate even more incoming work, creating an overload feedback loop.

Do not conclude "every request increases by exactly 200 ms." Actual delay depends on queue position, channel-to-loop distribution, the scheduler, and other work. However, **sleeping in a callback never releases the I/O thread for other channels**—that is a guaranteed consequence of a blocking call.

## 4. Three Anti-Patterns: Sleep, Sync I/O, and Waiting on Futures

The following examples assume a `SimpleChannelInboundHandler<String>` added after a framing decoder and `StringDecoder`. They are **anti-patterns for error recognition**, not code to use in a server:

### 4.1. Sleeping Inside a Callback

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    Thread.sleep(500); // EventLoop handles no other channels for 500 ms.
    ctx.writeAndFlush("ACK:" + request + "\n");
}
```

Even if the intent is "simulating delay" or "retrying after 500 ms," sleeping is still wrong because it stalls the entire EventLoop.

### 4.2. Synchronous Database or HTTP Calls

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    String result = jdbcService.querySynchronously(request); // May wait on DB.
    ctx.writeAndFlush("RESULT:" + result + "\n");
}
```

A sync call may take 5 ms normally yet stall for 3 seconds when the DB is congested, pools exhaust, or packets drop. What matters is not that the library is "fast in most cases," but that **the EventLoop cannot bound worst-case wait time**.

### 4.3. Creating a Future and Immediately Waiting on the EventLoop

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> blockingService(request));

    String result = future.get(); // Wrong: waiting directly on the EventLoop.
    ctx.writeAndFlush(result + "\n");
}
```

`supplyAsync()` moved the work to another executor, yet `future.get()` brought **the waiting** right back onto the EventLoop. Without an explicit executor, `CompletableFuture.supplyAsync` typically uses the common pool, which is also unsuitable for network-service load control without dedicated bounds.

Variants to avoid inside I/O callbacks: `future.join()`, `latch.await()`, blocking `Semaphore.acquire()`, contended `Lock.lock()`, synchronous driver/SDK I/O, and `ChannelFuture.sync()` / `await()` when the future is incomplete.

| Call | Nature | Risk on the EventLoop |
| --- | --- | --- |
| `Thread.sleep(500)` | Puts the thread to sleep for at least the requested interval. | Every callback on the same loop must wait. |
| Synchronous `JDBC executeQuery()` | Waits on DB/network results or connection pool. | Unbounded latency tied to downstream health. |
| Synchronous `HttpClient.send()` | Waits for HTTP response. | Blocks I/O of all other Netty Channels on the loop. |
| `Future.get()` / `join()` | Waits for another task's result. | Can stall or deadlock; adding a timeout does not make waiting non-blocking. |
| `ChannelFuture.sync()` / `await()` | Waits on a Netty future. | Netty may detect and throw `BlockingOperationException` if waited on the future's executor; otherwise still blocks. |
| 200 ms CPU loop | Not an API "block," yet monopolizes the thread. | Same consequence of delaying sibling callbacks. |

**Important distinction:** `ChannelFuture.sync()` is valid in startup/CLI threads **outside** the EventLoop when deliberately waiting for server bind or close. The method itself is not "always wrong"; the **calling context** decides.

## 5. The Right Way When You Need to Wait a Duration

If the application wants to send a reply after 500 ms, **register a scheduled task** and return immediately from the callback:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.TimeUnit;

public final class DelayedReplyHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // String is immutable and safe to capture past the callback.
        ctx.executor().schedule(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("ACK:" + request + "\n");
            }
        }, 500, TimeUnit.MILLISECONDS);

        // Do not wait 500 ms here: the callback returns immediately.
    }
}
```

Explanation:

- `ctx.executor()` returns the executor bound to the context; for standard I/O handlers, that is the channel's EventLoop.
- `schedule()` schedules the task for the future and **does not sleep the EventLoop thread** while waiting.
- When due, the scheduled callback **still runs on that executor**; it must remain lightweight and non-blocking.
- "After 500 ms" is the **earliest eligible run time**, not an exact hard guarantee: if the EventLoop is busy, the task can run late.
- If the channel closes before the timer fires, the example checks `isActive()` and skips writing. With many timers, manage cancellation when requests expire or channels close.

For retries, use retry policies with backoff, jitter, attempt caps, and cancellation. Never schedule unbounded tasks that let backlog grow with load.

### 5.1. When to Put Scheduled Tasks on the EventLoop vs. Another Executor?

Suitable on the EventLoop: quick timeout checks, triggering small writes, updating channel state, sending small protocol heartbeats. Unsuitable: long computations, DB calls, blocking file reads, active busy-wait loops.

A scheduled task **does not make heavy work safe**. `ctx.executor().schedule(() -> blockingJdbcCall(), 500, ...)` merely **defers the stall by 500 ms**; it is still blocking on the EventLoop.

## 6. The Right Way When You Need a `ChannelFuture` Result

Netty operations like `bind()`, `connect()`, `writeAndFlush()`, and `close()` return a `ChannelFuture`. The future represents an asynchronous outcome; to react on completion, **register a listener** rather than waiting inside an I/O callback.

### 6.1. Writing Data and Handling Errors Asynchronously

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    ctx.writeAndFlush("ACK:" + request + "\n")
       .addListener(future -> {
           if (!future.isSuccess()) {
               Throwable cause = future.cause();
               // Log per policy; do not log unboundedly on the EventLoop.
               ctx.close();
           }
       });

    // Callback returns before the socket has necessarily finished sending.
}
```

A successful `ChannelFuture` means Netty's write operation completed per contract; **it is not proof the peer received, validated, or committed the business work**. If confirmation of remote processing is needed, the protocol must provide ACKs/responses with timeouts and request IDs.

### 6.2. Non-Blocking TCP Client Connect

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;

Bootstrap client = /* configure EventLoopGroup, NioSocketChannel, pipeline */;
ChannelFuture connecting = client.connect("127.0.0.1", 9000);

connecting.addListener(future -> {
    if (future.isSuccess()) {
        ChannelFuture cf = (ChannelFuture) future;
        cf.channel().writeAndFlush("HELLO\n");
    } else {
        // Route failed connect into error/retry workflow.
        Throwable cause = future.cause();
    }
});
```

This snippet illustrates only `connect()`: you must configure `Bootstrap` and suitable encoders beforehand. If connection fails, schedule retries with backoff and limits; never run a `while (!connected) { connect().sync(); }` loop inside a handler.

### 6.3. Avoid Creating a Dependency Cycle Between a Callback and Its Own EventLoop

Suppose a handler waits on `future.sync()` while that future needs the current EventLoop to execute I/O callbacks to complete. The dependency cycle becomes:

```text
EventLoop held inside sync()
             │
             └── waiting for Future to finish
                         │
                         └── Future needs EventLoop to keep running
```

Netty includes protection on some `await/sync` paths and may throw `BlockingOperationException` instead of hanging forever. Plain Java futures or other blocking calls may **lack this protection**. The right fix is structuring the flow as callbacks, listeners, or asynchronous pipelines.

## 7. The Right Way When Business Logic Must Use Synchronous I/O

Not every library has a non-blocking API. Traditional JDBC or blocking SDKs may still be a project requirement. The solution is **offloading blocking work to a separate executor** and bounding active and queued tasks.

### 7.1. Separating I/O EventLoops from the Business Executor

```mermaid
flowchart LR
    N["Socket / Channel"] --> E["Netty EventLoop"]
    E --> D["Fast framing / decode"]
    D --> Q["Bounded queue / admission control"]
    Q --> W["Worker threads: blocking JDBC/SDK"]
    W --> R["Result or error"]
    R --> E2["EventLoop: check channel, encode, write"]
    E2 --> N
    Q -. "overloaded" .-> X["Reject / throttle / timeout"]
```

**Two rules must hold simultaneously:**

- The EventLoop **never waits on workers**. The callback only enqueues work or rejects immediately when capacity is full.
- The worker pool and queue **are bounded**, so a slow downstream never accumulates unbounded queued requests that exhaust heap/direct memory.

Use genuinely async libraries (such as async HTTP APIs or async database drivers) where suitable. However, "returning a `CompletableFuture`" alone does not prove everything underneath is non-blocking: inspect the implementation and which executor it runs on.

### 7.2. Example of a Proper Offload Handler with a Bounded Queue

This example uses `SimpleChannelInboundHandler<String>` to avoid `ByteBuf` complexity while focusing on the EventLoop. Assume the pipeline already has message-framing decoders and a `StringEncoder` for responses. `BlockingLookup` is an application interface doing synchronous I/O, **invoked only on worker threads**.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedBlockingHandler
        extends SimpleChannelInboundHandler<String> {

    public interface BlockingLookup {
        String load(String key) throws Exception; // e.g., blocking JDBC/SDK.
    }

    // Executor should be created SHARED across server lifecycle and shut down cleanly.
    private final ThreadPoolExecutor workers;
    private final BlockingLookup lookup;

    public BoundedBlockingHandler(ThreadPoolExecutor workers,
                                  BlockingLookup lookup) {
        this.workers = workers;
        this.lookup = lookup;
    }

    public static ThreadPoolExecutor newBoundedWorkers() {
        return new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // Runs on EventLoop: only create task and enqueue quickly.
        try {
            workers.execute(() -> {
                String answer;
                try {
                    answer = lookup.load(request); // Blocks only this worker.
                } catch (Exception failure) {
                    // Handle per protocol rather than waiting or throwing onto EventLoop.
                    answer = "ERROR";
                }

                final String response = answer;
                // Dispatch result handling back to the Channel context's executor.
                // No sync() and no join().
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return; // Client closed before DB replied.
                        }
                        ctx.writeAndFlush(response + "\n")
                           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop may be shutting down; no buffer to release
                    // since response is a String. Record metrics in production.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool and queue are full. Illustrative policy: close connection.
            // Production might send an overload error then close, apply timeouts, etc.
            ctx.close();
        }
    }
}
```

**Wiring into a server:** create **one** shared `ThreadPoolExecutor` at startup; add this handler after framing + `StringDecoder` with a matching outbound `StringEncoder`. When stopping the server, stop accepting connections, allow needed requests to finish with a timeout, and shut down the worker pool cleanly; never call `awaitTermination()` inside an EventLoop.

The example illustrates non-blocking dispatch, **not** a complete production design:

- Because independent requests run on workers, result order **can differ** from receive order. For ordered protocols, use request IDs, per-channel serialization, or a bounded sequence-reorder buffer.
- `lookup.load()` errors are collapsed into `"ERROR"` for clarity; production should distinguish error types/timeouts and follow standard response formats.
- A 256-task queue is a **global limit**, without per-client quotas; one flooding client can starve others.
- Besides the worker queue, bound **in-flight requests**, outbound bytes, and wait times. In large `ChannelPipeline` setups, creating objects/decoders before queuing also consumes memory.
- Workers still need real I/O timeouts in the driver/SDK. Cancelling a task may not immediately interrupt a blocked socket call.
- `Channel.isActive()` is a useful pre-write check, **not a guarantee** the connection cannot close right afterward; write-failure listeners remain necessary.

### 7.3. Does `DefaultEventExecutorGroup` Help?

Netty lets you bind a handler to another `EventExecutorGroup`:

```java
import io.netty.util.concurrent.DefaultEventExecutorGroup;

DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

// Inside ChannelInitializer:
// Lightweight framing and codecs still run on the I/O EventLoop.
ch.pipeline().addLast(businessGroup, new BusinessHandler());
```

This routes `BusinessHandler`'s callbacks to executors managed by `businessGroup`, avoiding running that work on the I/O EventLoop. However, **do not assume this provides a bounded queue or admission control**. If the handler blocks and requests arrive faster than workers finish, queues can still grow unboundedly. You still need concurrency/queue caps, timeouts, overload responses, and `businessGroup.shutdownGracefully()`.

Furthermore, once a handler runs on a business executor, it no longer runs on the I/O thread like sibling handlers; shared state and callback ordering must respect the actual executor/context.

## 8. `CompletableFuture`: Use Callbacks Instead of `join`

With an API that genuinely returns `CompletionStage`/`CompletableFuture`, chain results with callbacks:

```java
import java.util.concurrent.CompletionStage;

@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    CompletionStage<String> stage = asyncService.fetch(request);

    stage.whenComplete((value, error) -> {
        // CompletableFuture does not guarantee this callback runs on the EventLoop.
        // Return to the context's executor to operate on per-channel state.
        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) return;

                if (error != null) {
                    ctx.writeAndFlush("ERROR\n");
                } else {
                    ctx.writeAndFlush("OK:" + value + "\n");
                }
            });
        } catch (java.util.concurrent.RejectedExecutionException ignored) {
            // Channel/executor may be shutting down.
        }
    });
}
```

This snippet assumes `asyncService.fetch(request)` exists, returns `CompletionStage<String>`, and the outbound pipeline has a `String` encoder.

**Why return to the context executor?** Non-`Async` `whenComplete` may run on whichever thread completes the future or immediately on the calling thread if already complete. Therefore do not assume the callback runs on the `Channel`'s thread. Accessing per-channel state and emitting responses on the right executor makes ordering and execution timing easier to reason about. Still, `ctx.writeAndFlush(...)` itself is dispatched by Netty from other threads as needed; returning to the executor is a design choice to centralize state mutations, not a claim that "calling Netty from another thread is always wrong."

**Note:** `whenComplete` executes callback code; if that callback blocks, it can block the future-completing thread (sometimes the EventLoop itself if the future completes there). When heavy CPU transformation is needed, specify an appropriate executor or offload explicitly; every executor needs load bounds.

## 9. `ByteBuf` and Reference Counting When Processing Off the EventLoop

In a TCP pipeline, inbound messages after decoders may still be `ByteBuf`s. These have critical lifetimes: `SimpleChannelInboundHandler<ByteBuf>` **auto-releases the input after `channelRead0` returns** by default.

**Incorrect** snippet:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> process(msg)); // Wrong: msg may already be released.
}
```

The task can run after the handler returns; Netty decrements the input's ref count, causing `process(msg)` to hit `IllegalReferenceCountException` or read invalid memory.

### 9.1. Simple Option: Copy to a Type with an Independent Lifetime

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;

@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    byte[] snapshot = ByteBufUtil.getBytes(
        input, input.readerIndex(), input.readableBytes(), true
    );

    try {
        workers.execute(() -> {
            // snapshot belongs to this task; no ByteBuf release needed.
            byte[] result = blockingService(snapshot);

            try {
                ctx.executor().execute(() -> {
                    if (!ctx.channel().isActive()) return;
                    ByteBuf response = ctx.alloc().buffer(result.length);
                    response.writeBytes(result);
                    ctx.writeAndFlush(response);
                    // Outbound buffer ownership transfers to the pipeline.
                });
            } catch (java.util.concurrent.RejectedExecutionException ignored) {
                // Do not allocate response ByteBuf if executor rejects the task.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close(); // Illustrative overload policy.
    }
}
```

The example assumes `workers` is a bounded executor, `blockingService(byte[])` computes synchronously, and the pipeline has encoders/framing compatible with `ByteBuf`. Real applications must handle errors from `blockingService`, adhere to outbound protocol rules, cap `snapshot` sizes, and manage shutdown. Copying costs CPU and memory, so it does not fit every workload.

### 9.2. Alternative: `retain` and `release` with Clear Ownership

If avoiding copies for large payloads, increment the reference count before handoff and decrement it once when the consumer finishes:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate(); // Separate ref, shared backing data.
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release(); // Task was not accepted.
        ctx.close();
    }
}
```

`retainedDuplicate()` shares the backing byte storage; concurrent writes from multiple sides corrupt data. Along every exception, timeout, cancellation, and executor-rejection branch, define who calls `release`. When sending a `ByteBuf` outbound, **never both transfer ownership to the pipeline and manually release the same reference**.

### 9.3. Defending Against Unbounded Payloads

Never read a TCP stream without a frame limit and copy unbounded data onto the heap. Use framing such as `LengthFieldBasedFrameDecoder` or `LineBasedFrameDecoder` with protocol-appropriate limits, rejecting oversized frames before creating business tasks. High throughput can expand direct memory, heap, pooled allocators, and queues simultaneously; bounding one layer does not replace bounding the others.

## 10. Backpressure: Avoiding Turning Offloading into an Unbounded Queue

Suppose a service receives 12,000 requests/s while its blocking pool handles only 8,000 requests/s. A gap of roughly **4,000 requests/s** accumulates without rejection or throttling. After 30 seconds, the idealized backlog adds around **120,000 requests**, excluding timeouts or retries. Even without blocking the EventLoop, the server can hit **out-of-memory** due to an oversized queue.

Use defense in depth:

| Layer | Mechanism | Purpose |
| --- | --- | --- |
| Inbound protocol | Frame/body limits, receive rate caps, in-flight caps | Reject payloads or request volumes exceeding capacity. |
| Worker executor | Finite workers, **bounded queue**, rejection policy | Prevent unbounded backlog growth. |
| Downstream | Connection pool/timeouts, circuit breakers, bulkheads | Limit blast radius when DB/APIs slow down. |
| Outbound Channel | `WriteBufferWaterMark`, `isWritable()`, `channelWritabilityChanged()` | Slow response generation when peer reads slowly. |
| TCP read control | `ChannelConfig.setAutoRead(false/true)` | Throttle socket reads when re-enable conditions exist. |
| Monitoring | In-flight count, queue depth, EventLoop lag, p99, errors/timeouts | Detect congestion and pinpoint the responsible layer. |

```mermaid
flowchart LR
    C["Client requests"] --> F["Bounded framing"]
    F --> E["Short EventLoop callback"]
    E --> B{"Room in bounded queue?"}
    B -->|Yes| W["Worker / async downstream"]
    B -->|No| O["Throttling / overload response"]
    W --> P{"Channel writable?"}
    P -->|Yes| R["Response → outbound"]
    P -->|No| T["Throttle / cap pending"]
```

`WriteBufferWaterMark` is only a **signal threshold for pending outbound bytes**, not a hard cap on total memory. A successful `ctx.writeAndFlush()` also does not guarantee the peer processed the response. With TCP, `AUTO_READ=false` can slow incoming data via flow control, provided a resume policy exists. With UDP, there is no reliable flow control like TCP: consider dropping, rate limiting, or application-level feedback.

**Never handle overload by calling `sleep`** on the I/O thread. If waiting on capacity, make admission control non-blocking or reject early under an explicit policy.

## 11. Deadlines, Timeouts, Cancellation, and Channel Lifecycles

Offloading work does not keep a server safe if requests wait too long. Every request should have an appropriate deadline or timeout, especially when calling external DBs or HTTP services.

Example flow:

1. Receive a request with a `requestId` and deadline.
2. Check the in-flight quota, then submit the task.
3. Schedule a lightweight timeout via `ctx.executor().schedule(...)`.
4. When the result arrives, process it only if the request is still valid and the channel is still active.
5. If the timeout fires first, mark the request failed, release the quota, and ignore late completions.
6. Cancel timers or tasks where appropriate; cleanup must run **only once** even when timeout, disconnect, and success race.

A real implementation needs a state machine or atomic guard for races: task finishes right at timeout, connection closes mid-flight, callback rejected by executor, or write fails. Checking `ctx.channel().isActive()` alone **does not replace** deadline and in-flight quota management.

Netty handlers and utilities that help:

- `IdleStateHandler`: emits events when a channel is idle under configured read/write conditions; does not generate business responses itself.
- `ReadTimeoutHandler` / `WriteTimeoutHandler`: enforce I/O timeout policies; do not bound JDBC/SDK time in an executor.
- `ChannelOption.CONNECT_TIMEOUT_MILLIS`: controls TCP connection establishment time.
- `SslHandler` and configured handshake future/timeout: control the TLS setup phase.
- Application deadlines: bound **the entire request** across workers, downstream, responses, and cleanup.

Timers still need an EventLoop or executor turn to fire on time. If the EventLoop is already blocked, timeout timers on that loop are delayed too. That is why timeouts **do not replace** removing blocking I/O from the EventLoop.

## 12. TLS, TCP/UDP, and Easy Places to Accidentally Block the EventLoop

### 12.1. TLS

`SslHandler` transforms encrypted/decrypted `ByteBuf`s in the pipeline. TLS handshakes have CPU and I/O cost, and should never be delayed by handlers waiting on JDBC or sleeping. Never call `SslHandler.handshakeFuture().sync()` inside a callback; attach a listener to react to handshake success/failure. TLS clients must verify certificates and hostnames per policy—never disable TLS to mask handler-blocking latency.

### 12.2. TCP

TCP is a byte stream that can split or coalesce messages. Framing codecs like `LengthFieldBasedFrameDecoder` should assemble bytes into frames **before** handing business logic to workers. Sending every raw chunk straight to workers creates excessive tasks, breaks message boundaries, and floods queues.

A Channel using one EventLoop does not mean parallel requests on one connection stay ordered automatically. When offloading, workers can finish out of order; if the protocol requires order, use request IDs or serialize/reorder.

### 12.3. UDP

`NioDatagramChannel` can receive `DatagramPacket`s from many peers on a single channel. There is no per-client TCP accept, and UDP guarantees neither delivery nor order. If a datagram handler calls a blocking SDK, all other datagrams passing through that EventLoop are delayed or dropped when OS buffers fill up.

With `SimpleChannelInboundHandler<DatagramPacket>`, input packets are usually auto-released after the callback. If handing payloads off-loop, **copy/retain** and release according to lifetime. Alongside timeouts, account for datagram size, packet loss, rate limiting, and dropping under overload.

## 13. How to Tell If an EventLoop Is Blocked

You cannot rely on CPU alone: a thread in `Thread.sleep()` or waiting on a socket uses negligible CPU while slowing down every channel sharing that loop.

### 13.1. Diagnostic Signals

| Symptom | Likely cause | How to confirm |
| --- | --- | --- |
| p99 rises while CPU is not saturated | Blocking calls, lock contention, or downstream waits on the EventLoop. | Thread dumps, wall-clock profiler, EventLoop thread stack traces. |
| Many channels stall in waves | A worker EventLoop is held too long. | Per-EventLoop metrics, callback durations, and task delays. |
| `channelRead()` is fast yet responses are slow | Wait occurs before the callback or in queues/outbound. | Measure end-to-end, queue latency, and write completion separately. |
| Heartbeats/idle timeouts fire late | Scheduled tasks are not dispatched on time. | Measure scheduler lag against scheduled deadlines. |
| Business queues and in-flight counts climb | Downstream is slower than incoming rate. | Queue depth, active workers, DB latency, rejection rate. |
| `isWritable()` is frequently false | Peer reads slowly or producer generates responses too fast. | Pending outbound bytes, NIC stats, client read rate. |
| Leak detector alerts or direct memory climbs | Incorrect `ByteBuf` ownership or queues holding data too long. | Audit retain/release and pool/allocator metrics. |

### 13.2. Quick Check of the Current Thread

```java
boolean onEventLoop = ctx.channel().eventLoop().inEventLoop();
String thread = Thread.currentThread().getName();

// Log only with rate control; avoid blocking loggers on hot paths.
System.out.println("onEventLoop=" + onEventLoop + ", thread=" + thread);
```

`inEventLoop()` indicates whether the current thread is the channel's EventLoop. If a handler sits on a `DefaultEventExecutorGroup`, callbacks may execute on a business executor so this returns `false`, even though the callback still belongs to that channel's pipeline.

Never benchmark performance by calling `System.out.println()` on every message: synchronous console/logging I/O can **become** the bottleneck itself.

### 13.3. Measuring Scheduling Delay

To detect loops held too long, periodically schedule a lightweight task and measure the delta between actual run time and expected run time using `System.nanoTime()` (in-process monotonic clock). Focus on the p95/p99 histogram of task scheduling delay.

Distinguish EventLoop lag from **request latency**: lag is a loop health indicator, whereas request latency includes network, queues, downstream calls, encoding, writing, and client handling. Never substitute one metric for the other.

Capture thread dumps when p99 spikes to look for stacks like `Thread.sleep`, `SocketInputStream.read`, `java.sql`, `CompletableFuture.waitingGet`, or lock waits on EventLoop threads; match thread names to the corresponding code. A single dump is only a point-in-time snapshot, so intermittent stalls require multiple samples or continuous profiling.

## 14. Testing Asynchrony with `EmbeddedChannel`

`EmbeddedChannel` tests handlers, propagation, framing, and responses without opening network ports. Testing "emit response when a future completes" can be isolated from real I/O. The following example uses a test-controlled `CompletableFuture`: the handler **does not block on the future** inside the callback.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

public class AsyncHandlerTest {
    @Test
    void respondsOnlyAfterAsyncCompletion() {
        CompletableFuture<String> remoteResult = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    remoteResult.whenComplete((value, failure) -> {
                        // Keep state-handling callback on the context executor.
                        ctx.executor().execute(() -> {
                            if (!ctx.channel().isActive()) return;
                            if (failure == null) {
                                ctx.writeAndFlush("ACK:" + value);
                            } else {
                                ctx.writeAndFlush("ERROR");
                            }
                        });
                    });
                }
            }
        );

        channel.writeInbound("request");
        assertNull(channel.readOutbound()); // Did not block waiting for result.

        remoteResult.complete("done");
        channel.runPendingTasks(); // Run task enqueued in test.
        assertEquals("ACK:done", channel.readOutbound());
        channel.finishAndReleaseAll();
    }
}
```

The test verifies the async contract, not delays or OS parallelism. In real implementations, also test:

1. Future completing with an error.
2. Channel closing **before** the result arrives.
3. Worker queue full and tasks rejected.
4. Two requests completing **out of order**, matching protocol rules.
5. Timeout racing with success, ensuring the in-flight quota is released only once.
6. `ByteBuf` remaining valid across callbacks and released properly.
7. Handlers never performing blocking waits on the EventLoop.

**`EmbeddedChannel` limitations:** it does not faithfully reproduce selectors, TCP retransmissions, OS schedulers, real TLS handshakes, or behavior at 10,000 connections. Real-socket **integration tests** and benchmarks are needed to measure EventLoop starvation and tail latency under real load.

## 15. Hands-on Lab: Induce, Measure, and Fix

Build a Netty 4.1.x TCP echo server structured as:

```text
ServerBootstrap
  ├── bossGroup: NioEventLoopGroup(1)
  └── workerGroup: NioEventLoopGroup(2)
        └── child ChannelPipeline:
            LengthFieldBasedFrameDecoder (64 KiB limit)
            LengthFieldPrepender
            ByteBuf handler / business handler
```

Proceed sequentially:

1. **Baseline:** handler merely echoes payloads; measure valid messages/s, client p50/p95/p99 latency, errors, EventLoop lag, CPU, and direct memory.
2. **Controlled stall in test environment:** add `Thread.sleep(100)` inside the callback for a subset of requests. Use multiple TCP connections and observe non-sleeping requests on the same EventLoop getting delayed.
3. **Replace with schedule:** if the delay is purely waiting over time, replace sleep with `ctx.executor().schedule()`. Verify sibling channel latency drops and timer replies do not block.
4. **Simulate blocking JDBC:** replace the blocking operation with a bounded-queue worker pool. Measure queue depth, rejection rate, and p99; avoid calling `get()/join()/sync()` inside callbacks.
5. **Two requests on one connection:** make request A intentionally slower than B; decide whether the protocol allows B's response before A's. If not, add request IDs/reordering or sequential processing.
6. **Measure backpressure:** make a client read responses slowly. Observe `isWritable()`, pending writes, and memory; enforce in-flight/queue limits.
7. **Add timers/timeouts:** cancel expired requests and ensure single-execution cleanup even if the channel closes before the result arrives.
8. **Test buffer lifetimes:** use `EmbeddedChannel` for handlers/codecs and deliberately test holding `ByteBuf` past a callback (in tests), then fix via copying or retain/release.

When comparing results, keep workload, payload sizes, connection counts, hardware, JVM/Netty versions, thread counts, and load generation identical. A p99 improvement only counts when **error/timeout rates do not worsen** and the load generator still delivers the full offered traffic.

### Self-Check Questions

1. Why can a `Thread.sleep(200)` in one handler slow down many other TCP connections?
2. How does `ctx.executor().schedule()` differ from `Thread.sleep()`? Is a scheduled task allowed to call blocking JDBC?
3. Why is `CompletableFuture.supplyAsync(...).get()` still wrong if `get()` is called from an EventLoop?
4. When is `ChannelFuture.sync()` a valid choice?
5. Why may Netty throw `BlockingOperationException` when waiting on a future on the event loop?
6. Does `whenComplete()` guarantee the callback runs on the EventLoop? How must threads be coordinated when mutating channel state?
7. When passing a `ByteBuf` to a worker task, what error occurs if `SimpleChannelInboundHandler` auto-releases before the worker reads it?
8. Why is adding a worker pool with an unbounded queue still dangerous?
9. Which metrics prove p99 climbed due to EventLoop starvation rather than network or DB?
10. Why can timeout timers also fire late if the EventLoop is blocked?
11. How does `Channel.isWritable() == false` relate to the outbound buffer, and what does it **not** guarantee?
12. Why must `EmbeddedChannel` tests be complemented by real-socket integration tests and benchmarks?

**Conclusion:** Netty lets many connections share a few EventLoop threads efficiently **when every callback yields control quickly**. Sleeping, synchronous I/O, and waiting on Futures directly on the EventLoop destroy that advantage. Use scheduling for time delays, listeners/callbacks for futures, bounded executors for blocking APIs, explicit `ByteBuf` ownership, and backpressure controls to preserve latency, throughput, and stability in network clients and servers.
