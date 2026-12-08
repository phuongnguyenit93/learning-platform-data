# When Blocking Business Tasks Still Stall a Non-blocking System

## 1. Non-blocking I/O Does Not Mean the Whole System Is Non-blocking

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we learn to build asynchronous clients/servers with `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP transports, and `ByteBuf` management. A common misconception is: *“We already use Netty or non-blocking Java NIO, so why does the server stall when a database query is slow?”*

The reason is that **non-blocking I/O only describes how the thread performs I/O calls**, and does not automatically ensure that all business code running on that thread is non-blocking. If a handler invokes a blocking function for 500 ms, the thread running that handler cannot continue dispatching other I/O events during those 500 ms. When multiple `Channel`s share the same `EventLoop`, that latency can spill over to connections completely unrelated to the blocking request.

Distinguish three characteristics:

| Concept | What it describes | What it does **not** guarantee |
| --- | --- | --- |
| **Non-blocking I/O** | A read/write call on an appropriately configured channel can return immediately, even if no data is ready or not all bytes were written | That callbacks processing data avoid blocking calls |
| **Asynchronous API** | An operation may return immediately with a future, callback, or completion signal later | That all work underneath uses no waiting threads; that it cannot bottleneck |
| **Event-driven / Reactor** | One loop receives I/O events and dispatches them to handlers | That handlers always finish fast; that tasks automatically move to other threads |

**Core question:** *Which thread is executing this line of code, and while waiting for a result, can that thread do any other work?*

## 2. How Do Reactor and EventLoop Actually Operate?

In Java NIO, a `Selector` can monitor many `SocketChannel`s in non-blocking mode. It reports readiness conditions such as `OP_ACCEPT`, `OP_READ`, and `OP_WRITE`. In the Reactor pattern, the application handles reported events by invoking the matching handler.

Netty implements this model with `EventLoopGroup`, `EventLoop`, `Channel`, and `ChannelPipeline`. In the common configuration, a registered `Channel` is bound to one `EventLoop`; each `EventLoop` handles I/O and queued tasks for multiple channels. Default handlers run on the executor attached to the pipeline context—typically the I/O `EventLoop` itself unless the application specifies another executor.

~~~text
                         NioEventLoopGroup
                                  |
                   +--------------+--------------+
                   |                             |
               EventLoop-1                   EventLoop-2
                   |                             |
             +-----+-----+                 +-----+-----+
             |     |     |                 |           |
         Channel A B     C             Channel D    Channel E
                   |
              inbound event
                   |
             decoder / handler
                   |
              business logic
~~~

The diagram illustrates that **many channels can share one event loop**, rather than having a dedicated thread per connection. One loop typically receives events, runs scheduled tasks, triggers the pipeline, and returns to process subsequent items. It cannot execute different Java code paths concurrently on that same single thread.

Worth noting: `select()` may **wait** for I/O events by design; this waiting is fundamentally different from a handler accidentally calling `Thread.sleep()`, synchronous JDBC, or `Future.get()`. The latter holds the thread while data/events for other channels may already be ready.

### Timeline of a Stalling Bug

Suppose Channels A and B both run on EventLoop-1:

~~~text
Time            0 ms         10 ms                       310 ms
                |-----------|----------------------------|
EventLoop-1     process A   Handler A: JDBC waits 300 ms  process B
Channel B       data arrives at 20 ms   ...must wait...   gets read
~~~

Even though socket B was readable at 20 ms, the event-loop thread is held by request A so B is not processed promptly. The timing numbers only illustrate the mechanism; real latency depends on load, EventLoop count, task scheduling, and configuration.

One blocking request can delay:

- Inbound data of other channels assigned to the same event loop.
- Flushing or outbound tasks queued on that event loop.
- Timers, callbacks, and tasks scheduled on that executor.
- Subsequent reads, leading to growing socket buffers and resource pressure.

**Thus, “non-blocking at the socket layer” does not mean “non-blocking at the request-processing layer.”**

## 3. Which Business Tasks Can Block?

`Thread.sleep()` is not the only culprit. In Java/Netty systems, common sources include:

| Task | Examples | Why dangerous on the EventLoop |
| --- | --- | --- |
| Synchronous database I/O | JDBC `executeQuery()`, `executeUpdate()` | Thread waits on DB results or connection pool |
| Synchronous service calls | HTTP client `send()`, blocking RPC stubs | Thread waits on network/external service |
| Waiting on futures/latches | `CompletableFuture.join()`, `Future.get()`, `CountDownLatch.await()` | Turns an async operation into a synchronous wait |
| Locks and contention | Long `synchronized` blocks, contended `Lock.lock()` | Thread waits to acquire lock ownership |
| File I/O or synchronous logging | Reading large files, fsync, slow log appenders | Thread waits on storage device or logger |
| Heavy CPU processing | Large compression/decompression, millions of hash rounds, huge payload parsing | Does not wait on I/O, yet hogs the thread too long |
| Intentional waiting | `Thread.sleep()`, synchronous retry loops | Thread cannot process other events |
| Hidden inside libraries | Connection initialization, resource loading, APIs hiding blocking calls | Handler looks short, yet internal call blocks |

The last two categories deserve distinction: heavy CPU work is not necessarily "blocking I/O," yet still causes **event-loop starvation** by not yielding the thread. Any long-running code on the event loop can raise latency for other channels.

### Problems Can Happen in Any Callback

`channelRead0()` is not the only place that can stall. Callbacks such as `channelActive()`, `userEventTriggered()`, `exceptionCaught()`, timers, `ChannelFutureListener`, or a `CompletableFuture` callback running directly on the event loop can also block it.

An API named “async” does not automatically help if `join()` is called right afterward:

~~~java
// WRONG when running on an I/O EventLoop:
CompletableFuture<Order> future = orderService.fetchAsync(orderId);
Order order = future.join(); // Blocks until a result is available.
ctx.writeAndFlush(encode(order));
~~~

The snippet above is illustrative code: `orderService` and `encode` are application functions. `fetchAsync()` may truly be asynchronous, yet `join()` still occupies the current thread while the future is incomplete.

## 4. Bug Example in a Netty Handler

Suppose a TCP server receives single-line commands. The pipeline uses `LineBasedFrameDecoder` and `StringDecoder` to convert the byte stream into `String`. The handler below intentionally blocks:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class BlockingOrderHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) throws Exception {
        // Illustrates synchronous JDBC/HTTP waiting 300 ms.
        Thread.sleep(300);

        // Async write does not make up for 300 ms spent blocking the event loop.
        ctx.writeAndFlush("DONE:" + request + "\n");
    }
}
~~~

If this handler is added normally:

~~~java
pipeline.addLast(new BlockingOrderHandler());
~~~

then under default settings, the callback runs on `ChannelHandlerContext`'s executor, typically the I/O `EventLoop`. Having `ctx.writeAndFlush()` return a `ChannelFuture` **cannot recover** the time the thread was already blocked beforehand.

The situation worsens when:

1. Some connections send commands causing slow processing.
2. The corresponding event loops are occupied by the handler.
3. Many other channels experience slow reads, timeouts, or queuing.
4. Clients retry; incoming traffic rises further.
5. Work queues and buffers keep growing, adding CPU/memory pressure.

This bug is sometimes misdiagnosed as “Netty is slow,” “Selector has issues,” or “TCP isn't fast enough.” The real root cause is **business work occupying the I/O thread**.

## 5. Solution 1: Offload Blocking Sections to Another Executor

When business libraries **require** blocking APIs (e.g., synchronous JDBC), you can keep I/O on `NioEventLoopGroup` and run the business handler on a separate `EventExecutorGroup`.

In Netty 4.x, `ChannelPipeline.addLast(EventExecutorGroup, String, ChannelHandler)` lets you specify an executor group for a handler. Netty dispatches that handler's callbacks to the group's executor; the event loop serving sockets is freed from blocking calls in that handler.

### Illustrative Server with DefaultEventExecutorGroup

~~~java
import io.netty.bootstrap.ServerBootstrap;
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
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import java.nio.charset.StandardCharsets;

public final class OffloadedNettyServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup acceptLoops = new NioEventLoopGroup(1);
        EventLoopGroup ioLoops = new NioEventLoopGroup();
        DefaultEventExecutorGroup businessWorkers =
            new DefaultEventExecutorGroup(8);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(acceptLoops, ioLoops)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            // Only the business handler uses a separate executor.
                            .addLast(
                                businessWorkers,
                                "blockingBusiness",
                                new BlockingBusinessHandler()
                            );
                    }
                });

            bootstrap.bind(9000).sync()
                .channel().closeFuture().sync();
        } finally {
            businessWorkers.shutdownGracefully().sync();
            ioLoops.shutdownGracefully().sync();
            acceptLoops.shutdownGracefully().sync();
        }
    }

    private static final class BlockingBusinessHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request)
                throws Exception {
            // Only to simulate blocking work (e.g., synchronous JDBC).
            // Runs on businessWorkers, not on the I/O EventLoop.
            Thread.sleep(300);
            ctx.writeAndFlush("DONE:" + request + "\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
~~~

This is a **Netty 4.x** example processing a line protocol, simulating blocking with `Thread.sleep()`. It may require the appropriate Netty modules on the classpath. The server lacks TLS, authentication, timeouts, pending-work caps, or operational graceful shutdown; **do not use it as-is in production**.

Note three details:

- `bind(9000).sync()` and `closeFuture().sync()` are called on the `main` thread during startup/shutdown waiting. **Do not** place `sync()` or `await()` waiting on a future tied to the same event loop inside a handler running on that event loop.
- The decoders still run on the I/O event loop and must stay fast. Only the handler passed with `businessWorkers` is moved to the separate group.
- Calling `ctx.writeAndFlush()` from the handler's executor is coordinated in a thread-safe way by Netty. However, completing a transport-layer write does **not** prove the receiver succeeded at the business layer.

### Is This Solution Enough?

**No.** Moving blocking work off the I/O EventLoop keeps connections responsive for I/O events. Yet **worker threads are still blocked**, so total business throughput is bounded by worker count and per-request duration.

Suppose one request holds a worker for 200 ms on average:

- 8 workers have an ideal capacity of around 8 / 0.2 = **40 requests/second** if each worker handles one request at a time ignoring overhead.
- Under a steady arrival rate of **100 requests/second**, queued requests can grow by around 60 requests every second if no throttling is applied.
- After one minute, the backlog can become huge even while the I/O event loop responds rapidly to socket events.

This is only an illustrative calculation, not a benchmark or throughput guarantee. Without bounded worker pools/queues, the system simply shifts from "stalled event loop" to "waiting for workers, memory exhaustion, and widespread timeouts."

## 6. Solution 2: Use Truly Asynchronous APIs and Complete via Callbacks

If the database driver, HTTP client, or RPC client **genuinely supports non-blocking I/O** and fits the architecture, the handler can initiate the request and yield control immediately. When a result arrives, a callback sends the response.

Conceptual skeleton (`service.fetchAsync()` and `Response` are hypothetical application APIs):

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    // Returns CompletionStage immediately, without waiting on this thread.
    CompletionStage<Response> stage = service.fetchAsync(request);

    stage.whenComplete((response, error) -> {
        // Run lightweight result handling on the handler's executor.
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(encode(response) + "\n");
            }
        });
    });
}
~~~

The snippet above is Java pseudocode inside a `SimpleChannelInboundHandler<String>`, needing real imports, service, and encoder to compile. This pattern ensures channel-updating callbacks run on the handler's executor. **It is truly effective only if `fetchAsync()` does not secretly perform blocking I/O on the calling thread** and `encode()` is lightweight enough.

Comparison:

~~~text
Blocking approach:
I/O EventLoop -> send request -> WAIT for result -> write response
                                 ^ holds event loop

Truly async approach:
I/O EventLoop -> send request -> yield control to event loop
                     |
                 completes later
                     |
                callback -> write response
~~~

**Do not confuse an API returning `CompletableFuture` with using zero threads:** `CompletableFuture.supplyAsync(() -> blockingCall(), executor)` still runs the blocking call on a worker thread. That can offload work, yet still needs bounded workers and queues. By contrast, truly non-blocking clients can drive I/O without holding a sleeping thread per pending request.

## 7. Backpressure: Why Unbounded Offloading Can Still Crash?

A healthy architecture must bound **active work in flight** and **queued pending work**, in addition to keeping the I/O EventLoop unobstructed.

Common pressure categories:

| Pressure type | Symptoms | Handling at the appropriate layer |
| --- | --- | --- |
| **Inbound too fast** | Requests arrive faster than processed | Bound per-channel/global in-flight counts; consider pausing reads, rejecting/throttling per protocol |
| **Workers saturated** | Active threads and queue grow; wait times lengthen | Executor with controlled capacity and queue; timeouts, rejection, load shedding |
| **Outbound slow** | Send buffers grow, `Channel.isWritable() == false` | Watermarks, pause/throttle message generation, react to `channelWritabilityChanged()` |
| **Slow dependency** | JDBC pool exhausted, external API timeouts | Explicit timeouts, circuit breaker/bulkhead where appropriate; concurrency limits |
| **CPU-bound** | CPU cores saturated despite little blocking I/O | Limit task sizes, optimize algorithms, isolate on controlled executor |

### Inbound and Outbound Are Two Different Concerns

In Netty:

- `Channel.isWritable()` and **write-buffer watermarks** reflect pressure on the channel's **outbound write queue**. They **do not directly measure** the length of a JDBC/worker processing queue.
- `ChannelConfig.setAutoRead(false)` can pause Netty from automatically reading more from the transport on a channel. When ready, you can re-enable `setAutoRead(true)` or call `read()` explicitly per strategy.
- Disabling `autoRead` **does not cancel** already-decoded messages, active callbacks, or queued tasks. If one read contained multiple frames, those frames can still be delivered down the pipeline. To strictly bound concurrent requests, add an in-flight counter/queue per channel.

For instance, if at most one in-flight business request is allowed per connection, manage state/buffers for already-arrived frames and decide when to read again after processing completes. Do not just toggle `autoRead` assuming it automatically enforces one request per channel.

### An Explicit Work-Bounding Mechanism

When offloading manually, you can use a `ThreadPoolExecutor` with a bounded queue and a rejection policy when full. Illustrative Java example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8,                          // corePoolSize
    8,                          // maximumPoolSize
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When calling `businessPool.execute(task)`, handle `RejectedExecutionException`; **never** let a policy force the event loop to run long `task`s when the pool is full (e.g., using `CallerRunsPolicy` carelessly). Also shut down the pool properly during server shutdown.

Worker count, queue bounds, and timeouts must be measured under real workloads. A fixed-capacity queue keeps resource usage bounded, yet does not itself resolve overload when demand exceeds capacity: the system needs policies to report busy, shed load, or wait under bounds.

## 8. Pitfalls When Handing Off Work to Other Threads

### 8.1. ByteBuf Management and Reference Counting

An inbound `ByteBuf` may be managed by Netty via **reference counting**. If a handler receives a `ByteBuf` and hands it to a worker to process after the callback returns, ensure the buffer stays alive long enough.

Conceptual example with `SimpleChannelInboundHandler<ByteBuf>`:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf incoming) {
    // SimpleChannelInboundHandler auto-releases incoming by default
    // after this callback ends.
    ByteBuf retained = incoming.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                // Read retained on worker; do not mutate it concurrently
                // from another thread.
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException e) {
        retained.release();
        ctx.close(); // Example overload policy; real protocols vary by design.
    }
}
~~~

This is a code skeleton where `workerPool` and `process()` are application-defined. `retainedDuplicate()` shares backing storage, so it is **unsafe if another thread concurrently modifies the same data region without coordination**. For small payloads, copying into an immutable object (such as `byte[]`) is sometimes easier to manage for ownership.

If the pipeline has already decoded into an immutable `String`, as in the server example above, handing data to a worker is simpler because no `ByteBuf` ownership is transferred.

### 8.2. Response Ordering Across Requests

TCP preserves **byte** order in one direction, yet does not force business tasks to finish in arrival order:

~~~text
Request #1 -> slow DB call 400 ms
Request #2 -> cache read 5 ms

If processed in parallel:
Response #2 may be written before Response #1.
~~~

If the application protocol requires responses in strict order, queue work, number and reorder results, or allow only one in-flight request per channel. With request IDs / correlation IDs, protocols can allow out-of-order processing and replies. This is an **application-protocol** decision; you cannot rely on TCP to "auto-sort" by request arrival time.

### 8.3. Connection Closes Before Worker Completes

When an executor callback runs later, the `Channel` may have already closed or timed out. Never assume the client is still connected. Check `channel.isActive()` at the right point, cancel or drop stale results, and ensure buffers/request state are released.

### 8.4. Easy Deadlocks with get(), join(), sync(), await()

Never synchronously wait for a result that requires the current event-loop thread itself to execute callbacks in order to complete. For example:

~~~java
// Do NOT do this inside an EventLoop handler:
ChannelFuture future = ctx.writeAndFlush(response);
future.sync(); // Can cause BlockingOperationException or thread deadlock.
~~~

Use a listener instead:

~~~java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        // Log error / apply connection-close policy if needed.
        future.cause().printStackTrace();
    }
});
~~~

In the example, `response` is a valid outbound message for the pipeline. The listener must not perform long blocking work. Future completion reflects the Netty/transport-layer operation, not business confirmation from the peer.

### 8.5. Do Not Arbitrarily Move the Entire Pipeline to a Blocking Executor

Lightweight decoders usually stay on the event loop; if a codec is CPU-expensive or complex, measure before deciding. Over-offloading can increase context switching, queuing latency, thread contention, and ownership complexity. Prefer identifying **which work actually causes stalls** and isolating it at a clean boundary.

## 9. Observing and Verifying Issues in Practice

When a server shows low throughput or rising p95/p99 latency, checking CPU or connection count alone is not enough. Combine signals:

1. **Event loop delay:** measure lag between when a task is scheduled and when it actually runs. High lag points to handlers or tasks hogging the event loop.
2. **Thread dumps / stack traces:** inspect whether event-loop threads sit in JDBC, blocking HTTP, `Thread.sleep()`, `LockSupport.park()`, or long CPU loops.
3. **Per-handler processing time:** track latencies of decoders and business handlers, separating run time from queue wait time.
4. **Worker pools:** monitor active thread count, queue length, rejected tasks, and queue wait time.
5. **Connections and backpressure:** active channels, pending outbound bytes, `isWritable()` state, socket/transport errors, and in-flight requests.
6. **Downstream dependencies:** DB latency, connection pool wait time, HTTP/RPC timeouts, retry rates, and error codes.
7. **Realistic load:** test with many concurrent connections, slow clients, mixed long and short requests, and overload conditions.

A useful multi-connection test: send a "slow" request from client A and a "fast" request from client B sharing the same EventLoop. If handler A blocks on the event loop, B will be delayed even though it shares no business data. After proper offloading and bounded queues, interference between the two connections should drop sharply.

**`EmbeddedChannel`** is well suited for testing handlers/codecs—especially frame decoders, error handling, and `ByteBuf` ownership. However, it **does not** fully simulate NIO event-loop performance, real sockets, thread scheduling, or network congestion. Proving latency improvements across connections requires integration or load tests.

## 10. Choosing a Strategy by Workload Type

| Workload | Reasonable starting approach | Notes |
| --- | --- | --- |
| Small frame parsing, simple header checks | Run quickly on I/O EventLoop | Cap frame lengths, avoid huge allocations |
| Synchronous JDBC, blocking-only SDKs | Offload to bounded worker pool | Bound queue/concurrency, set timeouts, monitor rejections |
| HTTP/RPC with truly non-blocking APIs | Use completion callbacks/async composition | Never call `join()` in handlers; bound in-flight work |
| Heavy CPU computation | Use dedicated CPU executor when needed | Size to CPU capacity, avoid starving I/O workers |
| Potentially blocking file I/O or logging | Isolate off event loop or use async infrastructure | Slow logging can still stall callbacks |
| Very slow client responses | Control outbound buffers and `isWritable()` | Do not just add more worker threads |
| Bursty/highly variable request volume | Admission control, quotas, timeouts, backpressure | Traffic beyond capacity must be bounded/shed gracefully |

A practical rule of thumb: **keep the I/O EventLoop dedicated to fast I/O reactions; move blocking parts behind explicit capacity and queue bounds; and where truly non-blocking APIs exist, use them properly.**

## 11. Reasoning Exercise

**Scenario:** A Netty TCP gateway has 4 I/O event loops, 12,000 connections, and a handler calling synchronous JDBC. When the database begins taking 800 ms to respond, even connections sending only `PING` see sharp latency spikes.

- **Q1. Why is `PING` slow?** Channels can share event loops while the JDBC handler blocks the I/O dispatch thread. Latency of unrelated requests gets affected.
- **Q2. Will increasing event-loop count permanently solve it?** No. It may spread load slightly but does not remove blocking calls and adds overhead. With enough blocking requests, the new event loops get occupied too.
- **Q3. What does moving JDBC to `DefaultEventExecutorGroup` achieve?** It frees I/O threads from DB wait times, letting channels be dispatched promptly. Still, worker counts, queues, and connection pools must be bounded.
- **Q4. If the worker queue grows nonstop, what must be done?** Limit accepted load, apply timeouts and rejection/load-shedding policies, size capacity from measurements, and address the slow database root cause.
- **Q5. If switching to an async DB client, can all limits be removed?** No. In-flight requests and DB/client queues can still blow up; concurrency limits, timeouts, backpressure, and resource bounds remain necessary.
- **Q6. Should `EmbeddedChannel` be used to verify p99 under 12,000 sockets?** Not sufficient. `EmbeddedChannel` tests pipeline logic; real-socket load/integration tests measuring event-loop delay and tail latency are required.

**Remember:** Netty ensures **I/O does not have to hold a thread waiting on a socket**, yet it **cannot protect the event loop if business code running on it blocks or hogs the CPU**. System quality depends together on executor assignment, queue bounds, `ByteBuf` management, backpressure, timeouts, and load testing.
