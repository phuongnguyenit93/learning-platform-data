# Impact of Long-Running Processing on Channels Sharing an EventLoop

Netty uses an **event-driven I/O** model: a single `EventLoop` can serve many `Channel`s instead of dedicating a blocking thread per connection. This organization is efficient when callbacks return quickly. If one callback occupies the EventLoop for too long, other Channels **sharing the same EventLoop** must wait for their turn, even when their data is already ready at the socket. This phenomenon is commonly called **execution-schedule head-of-line blocking** or **EventLoop starvation**.

This lesson belongs to the **EventLoop** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. Understanding the impact of long callbacks is essential for building asynchronous network clients and servers with Netty, organizing `ChannelPipeline` and codecs, managing `ByteBuf` and reference counting, mastering backpressure/TLS, testing with `EmbeddedChannel`, and most importantly, **avoiding accidentally turning a worker EventLoop into a bottleneck for many connections**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why a long-running callback on an EventLoop causes **other Channels assigned to the same EventLoop** to slow down.
2. Distinguish a **blocking callback** from an **EventLoop continuously busy due to many short callbacks**; both can increase latency.
3. Trace read, write, timeout, and task events over time; identify work delayed behind a long callback.
4. Reproduce the phenomenon with a Netty TCP server having **one worker EventLoop** and two connections; measure responses before and after removing `Thread.sleep()`.
5. Choose the right fix: non-blocking delays via `schedule()`, moving blocking/heavy-CPU work to an appropriate executor, applying load bounds, and returning to the state-owning executor.
6. Avoid `ByteBuf` leaks, out-of-order responses, unbounded queues, and misfiring timeouts when splitting asynchronous processing.

**Prerequisites:** Java threads/executors, TCP streams, `Channel`, `ChannelPipeline`, `EventLoopGroup`, and the `channelRead()` callback. Examples use the Netty 4.x API.

## 2. Why Do Channels Affect Each Other?

In a standard Netty configuration, a Channel is registered with **one EventLoop**. The EventLoop runs I/O and scheduled tasks on its thread; **multiple Channels can be registered on the same EventLoop**. Inbound/outbound callbacks run on the executor assigned to the handler; if no separate executor is specified, they typically run on the Channel's EventLoop.

~~~mermaid
flowchart TB
    subgraph Loop["Worker EventLoop E1 — single execution thread"]
        Q["Task queue + I/O events"] --> Run["Process callbacks sequentially"]
    end
    A["Channel A"] --> Q
    B["Channel B"] --> Q
    C["Channel C"] --> Q
    Run --> HA["A's handler"]
    Run --> HB["B's handler"]
    Run --> HC["C's handler"]
    X["Worker EventLoop E2 — another thread"] --- D["Channel D"]
~~~

Two critical points:

- **An EventLoop does not have a dedicated thread per Channel.** When A's handler executes on E1, Channel B's handler needing E1 cannot run concurrently on that same thread.
- **The blast radius depends on Channel and executor assignment.** Channel D on E2 can keep making progress, though it may still be affected indirectly through CPU, GC, databases, locks, or shared resources. Do not assume a slow callback freezes the *entire* server in every configuration.

### 2.1. Timeline for Two Channels

Suppose Channels A and B are assigned to **E1**; A's handler runs for **2,000 ms**, while B only needs **3 ms** to reply to PING. B sends PING right after A starts processing SLOW.

~~~text
Time                  0 ms                      2000 ms  2003 ms
                         |                           |       |
Worker E1:        [  handler A: SLOW 2 seconds      ][ B: 3ms ]
Channel A:        SLOW request -> run callback ------ response
Channel B:          PING request -> waits in socket/queue
                                                      -> PONG
Worker E2:        [ other Channels can still make progress ... ]
~~~

In this illustrative scenario, B may suffer **roughly 2 seconds of additional delay**, even though B's own handler takes only 3 ms. This is time **waiting to run**, distinct from B's direct execution time.

**Do not read this diagram as a hard timing guarantee.** I/O scheduling, kernel buffers, event arrival order, and task queues can alter real measurements; if A finishes before B's request arrives, B will not wait 2 seconds.

### 2.2. Four Checkpoints to Distinguish When Measuring Latency

| Checkpoint | Question | Who can affect it? |
| --- | --- | --- |
| Data **arrives at kernel** | Has the TCP segment reached the host? | Network, TCP, kernel |
| Data **read by Netty** | Has the EventLoop had a chance to perform the read I/O? | Busy EventLoop, I/O scheduling |
| Handler **starts processing** | Has the request passed framing/decoding to the business handler? | EventLoop/task queue, codecs, assigned executor |
| Response **written and processed by peer** | Did the write finish? Did the client receive and handle it? | Outbound queue, network, client, application ACK |

Delay can accumulate across multiple checkpoints. Never treat `channelReadComplete()` as "the entire TCP request is complete": that callback marks one read cycle, while TCP preserves no request boundaries.

## 3. Cascading Effects of One Long Callback

An EventLoop callback can stretch due to `Thread.sleep()`, synchronous I/O, lock contention, heavy CPU computation, decoding anomalous payloads, blocking logging, or unbounded loops. When that happens:

| Component | Observable consequence |
| --- | --- |
| **Other Channels on the same EventLoop** | `channelRead()` and `channelActive()` arrive late; pending requests are not processed on time |
| **Channels waiting to write** | Pending write/flush operations and listeners stall; write futures may complete late |
| **Timers/scheduled tasks on the EventLoop** | Timeout, heartbeat, or scheduled callbacks may fire late |
| **Pipeline** | Framing, codecs, TLS, and inbound/outbound handlers all wait for execution turns |
| **Backpressure** | Application outbound/inbound queues back up; slow responses can trigger extra retries |
| **Clients** | p95/p99 latency spikes, timeouts, reconnects, or errors even when the request's own handler CPU is tiny |
| **Server** | Connections stay open, yet responses arrive in bursts; once the EventLoop clears, a catch-up wave occurs |

Not everything freezes: the kernel can keep buffering incoming data in the TCP receive buffer, and other EventLoops can proceed. Yet the blocked callback prevents dispatching subsequent steps for **all Channels it manages**.

### 3.1. Common Production Scenario

Consider a Netty gateway with 2,000 connections and only 4 worker EventLoops. Each worker serves hundreds of Channels.

- Request A calls a synchronous HTTP client to query an auxiliary API inside `channelRead0()`, waiting 700 ms.
- During that time, connections B, C, and D on the same worker receive no normal EventLoop I/O callbacks.
- Several clients time out and retry, adding even more requests.
- Once the gateway returns from the synchronous call, the EventLoop faces a deep backlog of I/O and tasks, sustaining high tail latency.

**The root issue is where the long operation runs.** Adding workers may shrink the number of Channels affected per worker, but does not fix the fact that an EventLoop can still be monopolized by a blocking callback. If every worker eventually blocks, the problem resurfaces at full scale.

## 4. Distinguishing Three Forms of "Slow EventLoop"

| Form | Examples | Symptoms | Primary fix |
| --- | --- | --- | --- |
| **Thread blocking** | `Thread.sleep`, sync JDBC/HTTP, `Future.get()`, lock waiting | EventLoop stops returning to process new events during the block | Remove waits, switch to async APIs, or move blocking work to an executor |
| **Long CPU-bound work** | Compressing/decompressing large payloads, heavy hashing, parsing huge blobs | One callback runs long and pegs CPU | Cap payload/work sizes; move heavy compute to an appropriate pool |
| **Too many short tasks** | Millions of callbacks, logging, unbounded task queues | No single "culprit" callback, yet queues and latency climb | Rate limiting, backpressure, reduce task churn, cap concurrency, and measure workload |

`Thread.sleep(2000)` **puts the thread to sleep**; sleeping uses negligible CPU yet still holds the EventLoop thread, forcing other Channels to wait. Conversely, 2 seconds of CPU compute pegs a core at 100%, yet the outcome for other callbacks on the same EventLoop is still starvation.

Subtle traps that are easy to miss:

- `CompletableFuture.join()`, `CountDownLatch.await()`, `synchronized`/lock waits on the I/O thread.
- Calling `ChannelFuture.sync()`/`await()` inside a callback: this blocks; if the future needs that same EventLoop to finish, it deadlocks or triggers Netty's blocking operation guard.
- `InputStream.read()`, synchronous file I/O, synchronous DNS resolution, or ORM/JDBC.
- Synchronous console/log writes inside high-volume message loops.
- Excessive object allocation causing GC pressure; GC pauses affect more than a single EventLoop.
- Parsing frames without size bounds; looping over untrusted client-declared lengths without validation.

## 5. Experiment: Intentionally Blocking One Worker EventLoop

This is a **deliberately buggy** demo to show the impact—**run only in a learning environment**. Create one boss and **one worker** so all TCP child Channels register on the same worker. Two clients A and B connect: A sends `SLOW`, and B sends `PING` while A is processing.

### 5.1. Netty Java Server with a Slow Handler

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Instant;

public final class SharedEventLoopStallDemo {

    private static void trace(ChannelHandlerContext ctx, String event) {
        System.out.printf(
            "%s thread=%s channel=%s event=%s%n",
            Instant.now(),
            Thread.currentThread().getName(),
            ctx.channel().id().asShortText(),
            event
        );
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String command)
                throws Exception {
            trace(ctx, "start " + command);

            if ("SLOW".equals(command)) {
                // ANTI-PATTERN: blocks the worker EventLoop for 2 seconds.
                // NEVER put code like this in a real application.
                Thread.sleep(2000);
                ctx.writeAndFlush("DONE\n");
            } else if ("PING".equals(command)) {
                ctx.writeAndFlush("PONG\n");
            } else {
                ctx.writeAndFlush("UNKNOWN\n");
            }

            trace(ctx, "end " + command);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            trace(ctx, "error " + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(1); // Intentional: 1 worker.

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("command", new CommandHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Wait on main; not in an I/O callback.

            System.out.println("Demo server on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }
}
~~~

**Code explanation:**

- `new NioEventLoopGroup(1)` gives the worker group exactly **one EventLoop**. All child Channels of this server share that worker EventLoop by design.
- `LineBasedFrameDecoder` waits for a newline so both `SLOW` and `PING` are framed by line rather than assuming every raw `channelRead()` holds one request.
- `StringDecoder` turns frames into `String`; `StringEncoder` encodes outbound `String` replies, and `CommandHandler` implements the application logic.
- `Thread.sleep(2000)` is called **inside `channelRead0()` on the worker**; all other callbacks needing that worker are delayed.
- `sync()` in `main` is only for waiting on server startup/shutdown; `sync()` inside an I/O handler is a different matter.
- `System.out.printf()` can also block under real load; here it serves only for observation.

### 5.2. How to Produce Clear Results

You can use two line-oriented TCP client windows (e.g., netcat if installed) or two other Netty/Java clients. Procedure:

1. Connect **both A and B** to `127.0.0.1:9000` before sending commands. Both sit on the same worker due to the demo setup.
2. A sends `SLOW\n`. Confirm the log shows `start SLOW` on the worker.
3. While A is sleeping, B sends `PING\n` and measures the time from sending until receiving `PONG`.
4. Repeat with only client B sending `PING` while the server is not processing `SLOW`.
5. Compare thread names, Channel IDs, and wait times; do not use simulated logs as real measurement evidence.

Sample **expected behavior**, not an actually executed trace:

~~~text
12:00:00.000  worker-1  ch-A  start SLOW
12:00:00.100  client B sends PING
12:00:02.002  worker-1  ch-A  end SLOW
12:00:02.003  worker-1  ch-B  start PING
12:00:02.004  worker-1  ch-B  end PING
12:00:02.005  client B receives PONG
~~~

Exact milliseconds and ordering may vary. What to observe is that **B waits a long time even though the PING branch does almost no work**, because it has to wait for the EventLoop to exit A's callback.

### 5.3. Analyzing the Experiment's Limitations

To prove the impact of **sharing the same EventLoop**, we deliberately used one worker. If changed to two workers assigning A and B to **two different EventLoops**, B may not suffer the delay caused directly by A blocking its thread. Still, adding workers does not guarantee all requests stay fast: Channels on the same worker still share processing time, and pools, CPU, GC, or downstream dependencies can become shared bottlenecks.

`EmbeddedChannel` is very useful for testing decoders and handlers, yet **does not replace real TCP socket tests** for measuring how a worker EventLoop shares time across multiple Channels.

## 6. Fix 1: Wait Over Time Using `schedule`, Not `sleep`

If the business requirement is "reply after 2 seconds," that is a **scheduled timer**, not a task needing to hold a thread for 2 seconds. Use `ctx.executor().schedule(...)` to yield control back to the EventLoop immediately.

Replace the `SLOW` branch in `channelRead0()` with:

~~~java
if ("SLOW".equals(command)) {
    // Schedule a future callback instead of holding the EventLoop to wait.
    ctx.executor().schedule(() -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("DONE\n");
        }
    }, 2, TimeUnit.SECONDS);
    return;
}
~~~

Import `java.util.concurrent.TimeUnit`. After scheduling the task, the current callback returns quickly; the EventLoop can handle PING from B during the 2-second wait.

**Note:** `schedule()` only **defers when a callback runs**. If the scheduled callback itself performs 2 seconds of heavy CPU or synchronous I/O, it still blocks the EventLoop when its turn comes. Scheduled tasks on an EventLoop can also run late if the EventLoop is busy; timers offer no hard real-time guarantee.

If the Channel closes before the task triggers, the snippet checks `isActive()` to avoid writing to an inactive connection. In real systems, if many scheduled tasks exist, retain handles to cancel them when no longer needed, bound task counts, and handle errors.

## 7. Fix 2: Move Blocking or Heavy CPU Tasks Off the I/O EventLoop

When you must call synchronous JDBC, a blocking SDK, or heavy computation, timers do not solve it. Execute the work on an appropriate executor so the EventLoop **enqueues and moves on** instead of waiting for the result.

~~~mermaid
sequenceDiagram
    participant A as Channel A
    participant Loop as Worker EventLoop
    participant Pool as Business executor
    participant B as Channel B
    A->>Loop: Receive request A
    Loop->>Pool: Submit A's blocking work
    Note over Loop: Yield control immediately
    B->>Loop: PING on Channel B
    Loop-->>B: PONG (without waiting for A)
    Pool-->>Loop: A's result / error
    Loop-->>A: Reply to A if Channel is active
~~~

### 7.1. Example: Executor with a Bounded Queue

The snippets below illustrate logic inside a service. Create the pool **once at the service level** and share it across handlers; never create a thread pool per Channel.

~~~java
// Imports:
// java.util.concurrent.ArrayBlockingQueue;
// java.util.concurrent.ThreadPoolExecutor;
// java.util.concurrent.TimeUnit;
// java.util.concurrent.RejectedExecutionException;
// java.util.concurrent.CompletableFuture;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Handler receiving a `String` after a framing decoder and returning results asynchronously:

~~~java
// Example inside channelRead0(ctx, request).
// blockingLookup(String) is an application-defined business method.
// businessPool is created at service level with its own lifecycle.

final String requestCopy = request; // Immutable String, safe to pass across threads.
try {
    CompletableFuture
        .supplyAsync(() -> blockingLookup(requestCopy), businessPool)
        .whenComplete((reply, error) -> {
            // Usually completes on a businessPool thread.
            // Return to handler's executor to handle Channel/state sequentially.
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return; // Client closed, do not send anymore.
                }
                if (error != null) {
                    ctx.writeAndFlush("ERROR\n");
                } else {
                    ctx.writeAndFlush(reply + "\n");
                }
            });
        });
} catch (RejectedExecutionException overloaded) {
    // Pool/queue reached limit: controlled rejection.
    ctx.writeAndFlush("BUSY\n");
}
~~~

**Remaining limits and responsibilities:**

- `ArrayBlockingQueue<>(128)` is only an **illustrative queue limit**, not optimal for every application. Choose it based on memory budget, service times, request rate, and rejection policy.
- `RejectedExecutionException` on submission must be handled. If shutdown causes `ctx.executor().execute(...)` to reject the task, the completion step also needs a handling policy; the snippet above focuses on the main path.
- You need timeouts/deadlines, cancellation, resource cleanup when the client closes, and protection against requests sitting in the queue too long.
- `CompletableFuture` does not turn `blockingLookup` into non-blocking work; the call **still blocks a business pool thread**, just not an I/O EventLoop.
- Using `ctx.executor()` is intentional: if the handler has its own executor, handler state should stay on that executor. If you only need Channel operations on the I/O EventLoop, consider `ctx.channel().eventLoop().execute(...)` per your design.
- Do not share mutable collections between the EventLoop and the pool without explicit synchronization/ownership rules.

### 7.2. Another Option: `DefaultEventExecutorGroup`

Netty allows binding a handler to a `DefaultEventExecutorGroup`:

~~~java
// Create and manage lifecycle at server level, not per connection.
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// When initializing child Channels:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessExecutors, "business", new BlockingBusinessHandler());

// On shutdown: businessExecutors.shutdownGracefully().
~~~

Main imports: `io.netty.util.concurrent.EventExecutorGroup` and `DefaultEventExecutorGroup` along with the respective handler classes. `BlockingBusinessHandler` is an application-provided handler.

With this setup, Netty schedules callbacks of the business handler on the assigned executor group. Earlier codecs in the pipeline still run on the worker EventLoop unless assigned otherwise.

**There is no magic:** Channels or handlers sharing a single event executor inside `DefaultEventExecutorGroup` can still affect each other if callbacks block. The pool only **moves the point of contention** from the I/O EventLoop to the business executor group; size, bound, and monitor it accordingly.

### 7.3. Truly Async APIs Are Often Better Than Offloading Blocking Calls

If a database driver, HTTP client, or downstream service provides a genuinely asynchronous API, the handler can register a callback and yield the EventLoop without occupying a business pool thread during I/O wait. However, completion callbacks may run on another thread; you must still manage state, ordering, errors, timeouts, and Channel lifetimes.

**Never call `join()`/`get()` right after creating a `CompletableFuture` on the EventLoop**, as that turns the call right back into synchronous blocking.

## 8. Two Pitfalls After Fixing: Result Ordering and `ByteBuf` Ownership

### 8.1. Requests Enter in Order, but Responses Can Leave Out of Order

Suppose Channel A sends `R1` then `R2`. The EventLoop reads R1 before R2, yet when both are dispatched to the executor:

~~~text
Inbound Channel A:     R1 --------------------> R2
Business executor:     R1 [slow 500ms]
                       R2 [fast 20ms] -> sends R2 first
Outbound Channel A:                  response R2 -> response R1
~~~

If the protocol **requires responses in request order**, adopt one of these strategies:

- **Serialize processing** per Channel, bounding pending requests.
- **Assign sequence or request IDs**, allowing out-of-order responses if the client understands correlation.
- **Bounded reorder buffer** holding early completions until prior requests finish; set deadlines and failure handling.

`ChannelPipeline` and `EventLoop` ensure callback order within their respective contexts, **not** that work offloaded to external executors completes in order.

### 8.2. A `ByteBuf` Does Not Live Longer Just Because It Entered an Executor

A `SimpleChannelInboundHandler<ByteBuf>` **auto-releases the processed message** by default after `channelRead0()`. If you pass the `ByteBuf` to a task running after the callback without incrementing its reference count, the task may read freed memory.

A controllable approach when payloads are small and bounded is **copying bytes before offloading**:

~~~java
// Inside SimpleChannelInboundHandler<ByteBuf>.channelRead0()
int size = msg.readableBytes();
// max frame size has already been bounded before entering this handler.
byte[] requestData = new byte[size];
msg.readBytes(requestData); // Copy data into an independent array.

// Safe to pass requestData to the executor. msg auto-releases after the callback.
businessPool.execute(() -> processCopiedRequest(requestData));
~~~

For large payloads, copying incurs memory and CPU overhead. If transferring ownership directly, call `retain()` when needed and **`release()` exactly once for the new reference** along every completion, error, cancellation, or submission-rejection path. Never let two sides assume the other will release.

### 8.3. Asynchronous Writes Also Need Backpressure

`ctx.writeAndFlush(reply)` does not mean the client has read the response. A successful write future reflects Netty's write status, not a business ACK. When clients read slowly:

- Monitor `Channel.isWritable()`, `channelWritabilityChanged()`, and `WriteBufferWaterMark`.
- Use **bounded** application queues so results from the business pool do not accumulate unboundedly while the Channel is not writable.
- Pause or throttle the data producer; inbound reads can be throttled with `AUTO_READ` provided a path exists to re-enable reading.
- Never block the EventLoop with `while (!channel.isWritable())` or `Thread.sleep()` to "wait for writability."

**Distinguish:** `ByteBuf.isWritable()` refers to remaining writable space inside a byte buffer; `Channel.isWritable()` refers to the Channel's writability and outbound queue thresholds. They are not interchangeable.

## 9. Timeouts, Heartbeats, and TLS Are Also Affected

An EventLoop does more than process application data. It also runs scheduled tasks and pipeline handler callbacks. If held too long:

- **Timeouts and heartbeats:** `IdleStateHandler` callbacks, application timers, or scheduled tasks on the same EventLoop execute late. Many tasks may burst together once the EventLoop frees up, causing a load spike.
- **TLS:** pipelines with `SslHandler` must process encrypted/decrypted bytes and handshake events. Callbacks/tasks on the same EventLoop can be delayed, slowing observed TLS progress; error/timeout timestamps may diverge from what the client perceives.
- **TCP read/write:** data may sit ready in OS buffers while the application has not yet run to decode it, stretching the gap between packet arrival and `channelRead()`.
- **UDP:** a `NioDatagramChannel` shared across datagram sources can also be delayed by heavy callbacks; UDP packets can be dropped when kernel buffers fill up. There is no automatic retransmission like TCP.

**Do not explain away late timeouts as just "slow network."** Measure EventLoop lag, callback durations, task queues, GC, and downstream service timings together. A timeout sharing a thread with blocked work may not fire when expected.

## 10. Observing and Diagnosing EventLoop Starvation

Looking only at overall CPU or connection count is rarely enough. A worker stuck in `Thread.sleep` uses almost no CPU while driving up latency across hundreds of connections.

| Metric / sign | Diagnostic meaning | What to inspect |
| --- | --- | --- |
| **EventLoop lag** | Scheduled tasks start late | Long callbacks, queues, GC, CPU contention |
| **Per-callback duration** | A specific handler holds the thread too long | Profiling, sampled logs, tracing |
| **p95/p99 request latency** | Tail latency climbs while averages look normal | Shared EventLoop, blocking dependencies, retries |
| **Pending task / queue depth** | Work is enqueued faster than processed | Executor limits, task sources, backpressure |
| **Channel writability** | Outbound queue may be congested | `isWritable()`, watermarks, slow clients |
| **Anomalous timeouts/heartbeats** | Scheduled tasks do not run on time | Check EventLoop lag before blaming the network |
| **GC pauses, thread dumps** | Distinguish GC, locks, sleeps, CPU loops, and blocking I/O | Stack traces of `NioEventLoop` threads |

### 10.1. Measuring EventLoop Delay with a Scheduled Task

Idea: on each EventLoop, schedule a lightweight callback after an interval and measure **the difference between expected and actual execution time**. Sustained large deltas indicate the EventLoop is not getting turns on time.

Logic illustration:

~~~java
long target = System.nanoTime()
    + TimeUnit.MILLISECONDS.toNanos(100);

eventLoop.schedule(() -> {
    long lagNanos = Math.max(0L, System.nanoTime() - target);
    recordLagNanos(lagNanos); // Must not block inside the metric callback.
}, 100, TimeUnit.MILLISECONDS);
~~~

This measures **once**; continuous metrics require controlled rescheduling, histograms, and limiting instrumentation impact. `eventLoop` is the obtained/assigned EventLoop; `recordLagNanos` is an application-supplied non-blocking metric collector. Lag can be affected by scheduling jitter, clock resolution, CPU scheduling, or GC pauses, so not every spike can be attributed to a single handler.

### 10.2. Investigation Order When Latency Spikes

1. Separate **time inside business handlers** from **time waiting for the handler to run** and time writing responses.
2. Check whether slow Channels share the same EventLoop; log `channel.id()` and `eventLoop()`/thread name with sampling, avoiding heavy logging on the EventLoop.
3. Capture thread dumps/profilers during the incident to see if threads are in `sleep`, lock waits, blocking I/O, or CPU-bound loops.
4. Inspect database/HTTP dependency latency, executor queues, retries, and rate limits.
5. Check `ByteBuf` ownership, frame lengths, outbound buffers, backpressure, and GC.
6. Only after identifying the bottleneck should you tune EventLoop counts, executor sizes, timeouts, or processing architecture.

**Measurement note:** Do not use continuous `System.out.println` in production handlers to measure latency, because synchronous console/logging I/O itself can become a cause of EventLoop slowdowns.

## 11. Wrong Fixes and Their Consequences

| Approach | Problem | Better alternative |
| --- | --- | --- |
| Raising workers from 4 to 64 while keeping sync JDBC in handlers | Workers can still block; context switching and contention increase | Offload/async I/O, then measure to choose worker counts |
| Using `Thread.sleep` to wait for bytes/frames | Blocks every Channel sharing the EventLoop | Let frame decoders accumulate bytes and yield the EventLoop |
| Calling `future.sync()` directly inside a handler | Blocks the EventLoop, can deadlock | `addListener()` or async callbacks |
| Spawning `new Thread()` per request | Unbounded concurrency, high thread overhead | Managed executor with bounded queue and limits |
| Pushing all requests to an unbounded pool queue | Merely moves memory backlog elsewhere | Bounded queue, backpressure, timeouts, and rejection |
| Using `DefaultEventExecutorGroup` and ignoring slow callbacks | Handlers sharing an executor still affect each other | Measure executor load; split/bound workloads |
| Keeping `ByteBuf` for a task past the callback without `retain` | Risks use-after-release | Bounded copy or explicit ownership/retain/release |
| Returning async results immediately without checking order | Responses can invert order | Correlation IDs, serial processing, or reorder buffers |
| Assuming successful `ChannelFuture` = client processed it | Future reflects I/O operation, not business ACK | Application-layer ACK, timeouts, and idempotency as needed |

## 12. Testing to Prove the Fix

### 12.1. Integration Test: Two Real Connections on One Worker

Reuse the Section 5 demo. Measure at least three rounds; never draw conclusions from a single run:

| Case | Client A | Client B | Qualitative expectation |
| --- | --- | --- | --- |
| **Control** | Does not send `SLOW` | Sends `PING` | B replies quickly per system load |
| **Blocking** | Sends `SLOW` (sleeps 2s) | Sends `PING` while A sleeps | B is delayed due to shared EventLoop |
| **Scheduled** | Sends `SLOW` (schedules reply in 2s) | Sends `PING` while A waits for timer | B does not wait 2 seconds because of A |
| **Offload** | Sends `SLOW` (blocking I/O on business pool) | Sends `PING` while A waits on backend | Worker can still process B, absent other shared bottlenecks |

To keep tests accurate, ensure both connections are established **before** the test and `PING` genuinely arrives **during** the `SLOW` callback in the blocking case. Use start/end timestamps or test synchronization; compare latency distributions rather than asserting an exact 2,000 ms delta.

### 12.2. Unit Testing the Pipeline with `EmbeddedChannel`

`EmbeddedChannel` tests framing, codecs, handlers, and message management **without opening real sockets**. Example verifying two byte chunks of one frame do not trigger business handling until the full line arrives:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PipelineFragmentTest {
    @Test
    void onlyEmitsMessageAfterNewline() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8)));
            assertEquals("PING", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test proves **framing logic**, not multi-Channel performance on a `NioEventLoop`. To measure blocking-callback impact on other Channels, use real-socket integration tests or controlled scheduling environments.

### 12.3. Testing Failure Modes of the Offload Approach

Beyond "PING is not blocked," verify:

- When the business pool is **full**, the app rejects/signals overload rather than queuing unboundedly.
- Client closes the Channel while backend is running: completing task does not write to the closed Channel and does not leak resources.
- Two requests complete out of order: the protocol preserves expected semantics.
- Tasks fail, time out, or cancel: required responses are not lost and `ByteBuf`/promises do not leak.
- Client reads slowly: outbound queues and memory remain bounded; pause/resume works.
- Graceful shutdown: pools and EventLoopGroups stop in proper order without callbacks holding threads forever.

## 13. Self-Check Questions

1. With **1 worker EventLoop** and **500 Channels**, if one Channel's handler sleeps for 3 seconds, how can other Channels be affected?
2. Why does adding `LineBasedFrameDecoder` spare the business handler from **waiting for a full frame**, yet fails to fix synchronous JDBC inside the handler?
3. What type of "waiting" does `schedule()` solve? Why is it not an offload mechanism for heavy CPU math?
4. Why does `CompletableFuture.supplyAsync(...).join()` right inside `channelRead0()` still cause stalls?
5. Which handler/executor is permitted to mutate EventLoop-scoped state when work is pushed to another executor?
6. A connection sends R1 then R2, and the backend returns R2 first: how must you handle it if the protocol requires response ordering?
7. Why are `Channel.isWritable()` and bounded queues still necessary after offloading?
8. Which parts of this lesson can `EmbeddedChannel` verify, and which parts require real-socket tests?
9. Does low CPU rule out EventLoop blocking? Why or why not?
10. Which metrics help distinguish EventLoop lag from backend or GC latency?

**Guided answers:** Long waits on an EventLoop delay other callbacks on that loop; framing decoders buffer byte fragments and yield control; timers are non-blocking delays; blocking/CPU work needs executors or async APIs; state and ownership must return to the right executor; off-loop work can complete out of order; load bounds, observability, and cleanup remain mandatory.

## 14. Checklist for Reviewing a Netty Handler

- [ ] Callbacks do not call `sleep`, `get`, `join`, sync JDBC/HTTP, or potentially long lock waits.
- [ ] Framing/codecs bound request size and never parse incomplete messages.
- [ ] CPU work stays within budget; heavy work is offloaded.
- [ ] Executors have clear thread counts, queue bounds, timeouts, cancellation, and overload policies.
- [ ] After offloading, completion callbacks return to the executor owning Channel/handler state.
- [ ] `ByteBuf` ownership, `retain()/release()`, or copying is explicit.
- [ ] Where required by protocol, responses preserve order or correlation IDs.
- [ ] Backpressure is enforced via `Channel.isWritable()`, bounded queues, or producer throttling.
- [ ] EventLoop lag, handler duration, and p95/p99 latency are monitored.
- [ ] Tests prove client B is not blocked by A after fixes; performance is never inferred from `EmbeddedChannel` alone.
- [ ] Shutdown cleans up Channels, executors, and tasks according to lifecycle.

## 15. References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): server model, `EventLoopGroup`, Channels, and pipelines.
- [`EventLoop` API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html): relationship among EventLoop, task scheduling, and Channel.
- [`NioEventLoopGroup` API](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html): NIO transport worker EventLoops.
- [`ChannelFuture` API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): asynchrony, listeners, and blocking-wait caveats.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html): inbound/outbound ordering and handler executors.
- [`DefaultEventExecutorGroup` API](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultEventExecutorGroup.html): executor group for handlers.
- [`IdleStateHandler` API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html): timeout/idle events in pipelines.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): `ByteBuf` lifecycle during ownership transfer.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): testing pipeline logic.

*Version note:* Examples use Netty 4.x and Java APIs. Thread scheduling, latency, and event ordering can depend on transport, version, and system load; verify with measurements in your real deployment environment.
