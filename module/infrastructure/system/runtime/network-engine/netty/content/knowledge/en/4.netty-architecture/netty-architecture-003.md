# EventLoopGroup and Distributing Multiple Channels

> **Chapter: Netty Architecture**  
> **Scope:** How `EventLoopGroup` organizes `EventLoop` instances, assigns TCP/UDP `Channel` instances to event loops, and coordinates boss/worker groups in Netty. This forms the foundation for building asynchronous network clients/servers, structuring `ChannelPipeline`, codecs, TLS, `ByteBuf` management, backpressure, and avoiding blocking the event loop in the `RUNTIME_NETWORK_ENGINE_NETTY` module.

## 1. The Problem: Many Connections, Limited Threads

A server may need to maintain thousands of concurrent TCP connections. Many connections stay idle, occasionally receiving a few bytes; some continuously send or receive large payloads. Creating a dedicated Java thread per connection forces the system to deal with memory overhead, active thread counts, and OS scheduling costs.

Netty solves I/O organization using an **event-driven model**. Events such as new connections, incoming bytes, socket writability, connection closures, and asynchronous operation completions are handled on event loops.

Core points:

- **One `EventLoopGroup` contains multiple `EventLoop` instances** (in common implementations like `NioEventLoopGroup`).
- **One `EventLoop` can manage multiple `Channel` instances.**
- **Once registered, a `Channel` normally stays bound to a single `EventLoop` for the duration of that registration.**
- Default I/O handlers of a channel typically execute on the channel's assigned event loop; there is no new thread per connection.
- There is no guarantee that every channel carries equal load. Distributing channels is **I/O ownership assignment**, not automatic rebalancing of per-connection CPU usage.

Therefore, think of Netty as **a pool of I/O threads serving many connections**, rather than a "one Thread per Channel" model.

~~~mermaid
flowchart TB
    S["TCP ServerSocketChannel"] --> B["Boss EventLoop"]
    B -->|"accept new connection"| W["Worker EventLoopGroup"]
    W --> E1["EventLoop 1"]
    W --> E2["EventLoop 2"]
    W --> E3["EventLoop 3"]
    E1 --> C1["Channel A"]
    E1 --> C2["Channel D"]
    E2 --> C3["Channel B"]
    E2 --> C4["Channel E"]
    E3 --> C5["Channel C"]
    E3 --> C6["Channel F"]
~~~

In the diagram, six channels are handled by three event loops. Handlers for Channel A and Channel D may run sequentially on EventLoop 1's thread. A slow handler in A can force D to wait.

## 2. Distinguishing Channel, EventLoop, and EventLoopGroup

| Component | Responsibility | Usage Example |
|---|---|---|
| `Channel` | Abstracts an I/O endpoint/path, tracks open/closed state, and provides asynchronous operations | `NioSocketChannel`, `NioServerSocketChannel`, `NioDatagramChannel` |
| `EventLoop` | Monitors I/O events and executes tasks/callbacks for a set of channels | `channel.eventLoop().execute(...)`, `schedule(...)` |
| `EventLoopGroup` | Manages a pool of event loops, assigns an appropriate event loop upon channel registration, and manages group lifecycle | `new NioEventLoopGroup(4)` |
| `ChannelPipeline` | Chain of `ChannelHandler` instances handling inbound/outbound events for a channel | Framing decoder → codec → business logic |
| `ChannelFuture` / `ChannelPromise` | Tracks results of asynchronous operations, notifies success/failure | `bind()`, `connect()`, `writeAndFlush()`, `close()` |

### 2.1. Channel Does Not Equal Connection Across All Transports

In TCP, each accepted socket is typically represented by its own `SocketChannel`; the listening server has its own `ServerSocketChannel`. In UDP, a single `DatagramChannel` can send/receive datagrams from **many peer addresses** without creating a new channel per device.

Thus, "one Channel is bound to one EventLoop" must not be read as "each UDP client has one EventLoop." A Channel is the unit of I/O registration and pipeline processing, not necessarily a user or a request.

### 2.2. An EventLoop Both Handles I/O and Runs Tasks

An `EventLoop` typically has one dedicated thread. In Netty NIO, that loop coordinates work such as:

1. Selecting channels with ready I/O;
2. Dispatching events through the corresponding pipeline/handlers;
3. Running queued tasks or due scheduled tasks;
4. Looping again while work remains or waiting for the next event.

Internal implementation varies by transport/version and is not an API for applications to assume exact micro-ordering. What the application must remember is that **the event loop's CPU time is shared among all channels on that loop**.

In addition to I/O callbacks, tasks can be submitted to the loop:

~~~java
EventLoop ioLoop = channel.eventLoop();

ioLoop.execute(() -> {
    // Short operation on the channel's EventLoop thread.
    if (channel.isActive()) {
        channel.writeAndFlush(responseBuffer);
    }
});
~~~

This snippet assumes `channel` and `responseBuffer` exist and buffer ownership is managed properly. When submitted from another thread, the task is **scheduled**, not executed immediately on the calling thread. Do not hold onto a `ByteBuf` already released by an earlier handler; to use it after a callback, apply `retain()`/`release()` or copy appropriately.

### 2.3. EventLoopGroup Is Not a Connection List

Example:

~~~java
EventLoopGroup workers = new NioEventLoopGroup(4);
~~~

In this illustrative configuration, the group has four I/O threads/event loops. It **does not** mean it can only accept four connections. Each loop can serve many channels. Conversely, creating more loops than CPU cores does not guarantee higher speed.

The default thread count of the no-arg constructor depends on version, configuration, and runtime resources; when analyzing performance, record the **actual thread count**, rather than guessing from class names or numbers in old articles.

## 3. How Do Boss Group and Worker Group Work?

In a typical TCP server setup, Netty separates two roles:

- **Boss/parent group:** monitors the `ServerChannel` and accepts incoming connections.
- **Worker/child group:** registers accepted `SocketChannel` instances and processes data on each connection.

The names "boss" and "worker" are architectural conventions for explaining roles, not two special Java thread types.

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant B as Boss EventLoop
    participant W as Worker EventLoopGroup
    participant E as Chosen EventLoop
    participant P as ChannelPipeline

    C->>B: Establish TCP connection
    B->>B: Accept SocketChannel
    B->>W: Register child Channel
    W->>E: Select EventLoop and register
    E->>P: channelRegistered / channelActive
    C->>E: Send bytes
    E->>P: channelRead...
    P->>E: writeAndFlush(reply)
    E-->>C: Send reply bytes
    C-->>E: Close or error
    E->>P: channelInactive / cleanup
~~~

Flow to understand:

1. The server uses `ServerBootstrap` to configure parent and child groups.
2. The parent channel binds to an address/port and registers with a boss event loop.
3. When the kernel has an incoming connection to accept, the boss handles it and hands the child channel to the worker group.
4. The worker group selects an event loop to register the child channel.
5. Read/write and pipeline events for the child channel are subsequently processed primarily on that worker event loop.
6. When the connection closes, the channel is deregistered/closed and connection-associated resources must be cleaned up.

### 3.1. Why Use One Boss Thread for a Port?

Accepting connections is usually brief work; a single boss event loop can suffice for many systems. However, this is not automatically true at every scale: having many server channels, multiple ports, very high connection arrival rates, or resource-heavy handshakes requires measurement and tuning.

Configuring `new NioEventLoopGroup(1)` for the boss is a **common starting point**, not a mandatory performance rule. Serving capacity depends on workload, socket backlog, worker load, TLS, and OS limits.

### 3.2. Can One Group Handle Both Accept and I/O?

Netty provides API overloads allowing a single shared group in some bootstrap setups. However, when separating accept load from client processing, the clearest illustration is:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup(4);

ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.group(bossGroup, workerGroup);
~~~

Both groups must be shut down according to their lifecycle; they do not shut down automatically just because the server channel closed.

## 4. How Does Netty Distribute Multiple Channels Across EventLoops?

### 4.1. Distributed at Registration, No New Thread Created on Read

In many Netty event loop group implementations, choosing a loop from the group commonly uses a sequential/round-robin strategy or an appropriate `EventExecutorChooser`. However, this is an **implementation detail**, not a guarantee that every group/transport or version always uses the exact same algorithm.

Illustrative example with four worker event loops:

| Registered Child Channel | Selected Loop (Illustrative) | Consequence |
|---|---|---|
| C1 | E1 | C1 handles I/O on E1 |
| C2 | E2 | C2 handles I/O on E2 |
| C3 | E3 | C3 handles I/O on E3 |
| C4 | E4 | C4 handles I/O on E4 |
| C5 | E1 | C5 shares E1 with C1 |
| C6 | E2 | C6 shares E2 with C2 |

**Note:** the table only illustrates a possible even distribution; never write business logic relying on sequence numbers or predicting which loop the next channel will land on.

### 4.2. Stable Per-Channel Assignment

In normal usage, once a `Channel` is registered to an event loop, its I/O callbacks are processed on that event loop until the channel closes/deregisters. This offers benefits:

- State logic for a single connection can be **serialized** on the event loop.
- Fewer locks are needed to protect data **accessed only on that loop**.
- Ordering of multiple events on the same channel is easier to maintain.

However, **multiple channels on the same loop do not safely share state by default**. A `@Sharable` handler attached to multiple channels can be called from different loops and must protect shared state. In addition, a handler added with its own `EventExecutorGroup` may run on a different executor than the I/O loop.

### 4.3. No Automatic Rebalancing When One Channel Overloads

Suppose E1 holds 100 idle connections plus one connection sending huge amounts of data; E2 holds 101 nearly idle connections. Both loops have similar channel counts, yet vastly different CPU loads.

Netty does not automatically migrate an active TCP channel to a less busy event loop to balance CPU. Channel count is only **one signal**, not fully reflecting:

- Bytes/second and frames/second;
- Processing time in handlers, codecs, and TLS;
- Pending callbacks/tasks;
- Write stalls and queued outbound byte volume.

When one connection creates heavy load, solutions typically include optimizing codecs/handlers, offloading heavy work to an appropriate executor, rate limiting, or partitioning workload at the application level. Increasing worker threads may help but must be measured; it will not fix a blocking handler or a single channel hogging CPU.

## 5. Ordering Guarantees and Thread Safety

### 5.1. Helpful Per-Channel Serialization

Consider this handler snippet:

~~~java
public final class CounterHandler
        extends ChannelInboundHandlerAdapter {

    private long messages;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ++messages; // Handler-private state inside one channel's pipeline.
            // Very short processing.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

**Assumptions:** create **a fresh `CounterHandler` instance per channel**, the handler executes on the default event loop, and `messages` is never read/written from another thread. Under those conditions, callback serialization on the loop prevents contention on the handler's internal state.

This example **actively consumes** the message and calls `release`; if a handler needs to forward to downstream handlers, it must call `ctx.fireChannelRead(msg)` and obey the ownership contract (never releasing a message it just handed off). Not every handler receives reference-counted messages; `ReferenceCountUtil.release()` handles objects supporting `ReferenceCounted` appropriately.

### 5.2. Shared ChannelHandlers Need Concurrency Rules

For a `@Sharable` handler attached across multiple channels, callbacks can be invoked concurrently on **different event loops**. You cannot rely on "single-channel serialization" to protect a shared counter or `HashMap` inside that handler.

Options:

1. Keep per-channel state via a new handler instance or `Channel.attr(AttributeKey)` where appropriate.
2. For shared state, use proper concurrent data structures or dispatch updates to an executor owning the state.
3. Avoid long synchronized/blocking operations directly on the I/O loop.

### 5.3. Off-Thread Tasks Need a State Ownership Contract

`Channel.writeAndFlush(...)` can be called from external threads; Netty provides the mechanism to dispatch I/O through the proper event loop. Yet **that does not make arbitrary application state thread-safe**.

A clean pattern is submitting state updates back to the right loop:

~~~java
Channel ch = ...;

// Callback from a worker thread:
ch.eventLoop().execute(() -> {
    if (!ch.isActive()) {
        return;
    }

    SessionState state = ch.attr(SESSION_KEY).get();
    if (state != null) {
        state.markReady();
        ch.writeAndFlush("READY\n");
    }
});
~~~

This snippet illustrates the structure; `SessionState` and `SESSION_KEY` are application-defined. That state must follow the same thread ownership rules, including during channel closure.

**Do not call `future.sync()`, `await()`, or `get()` to wait on the same event loop from inside a handler.** The task needing that event loop may not have run yet; waiting on it from the loop thread itself causes deadlock or rejection by Netty. Use `ChannelFuture.addListener(...)` to handle results asynchronously.

## 6. Complete Example: TCP Server Using Boss and Multiple Workers

This lab uses `ServerBootstrap`, one boss loop, and four worker loops to serve multiple TCP clients. Each client uses a pipeline consisting of:

1. `LineBasedFrameDecoder`: splits newline-terminated frames and caps frame size;
2. `StringDecoder`: converts bytes to UTF-8 strings;
3. `StringEncoder`: converts response strings to bytes;
4. `SimpleChannelInboundHandler<String>`: very brief echo logic.

This is a **line-based TCP echo** intended to highlight how groups distribute channels; it is not a production service. The example uses Netty 4.1.x APIs.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class MultiLoopEchoServer {
    private static final int PORT = 9000;
    private static final int WORKER_THREADS = 4;
    private static final int MAX_LINE_BYTES = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(WORKER_THREADS);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    // Callback runs on a worker EventLoop.
                                    // Do not call JDBC, sleep, or blocking I/O here.
                                    ctx.writeAndFlush("echo: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Production: record error type in a controlled way.
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listening = bootstrap.bind(PORT).sync().channel();
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 6.1. Reading the Architecture from the Code

- `boss = new NioEventLoopGroup(1)`: event loop group monitoring the parent/listener channel.
- `workers = new NioEventLoopGroup(4)`: event loops where child `SocketChannel` instances are registered upon connection.
- `group(boss, workers)`: binds parent and child groups to `ServerBootstrap`.
- `channel(NioServerSocketChannel.class)`: chooses the NIO TCP channel class for the listener; `childHandler(...)` applies to accepted **child connections**.
- `ChannelInitializer<SocketChannel>`: sets up an individual pipeline for each child channel.
- `new SimpleChannelInboundHandler<String>()` inside the initializer: each child gets its own handler instance, avoiding accidental sharing of mutable state across channels.
- `LineBasedFrameDecoder`: avoids treating a single TCP read as a complete message; overly long input exceeding the threshold is rejected per decoder policy.
- `writeAndFlush(...)` is asynchronous; `CLOSE_ON_FAILURE` closes the channel if the write fails. Writing a reply does not implicitly confirm the peer processed it.
- `bind(...).sync()` and `closeFuture().sync()` are called from the **main thread** to start up and wait for shutdown; never perform synchronous waiting inside I/O handlers.
- `shutdownGracefully()` closes event loop resources when the server stops. In production, implement a graceful drain policy for active requests/connections.

### 6.2. Observing Which Worker Loop Receives Which Connections

You can temporarily insert a diagnostic handler into the pipeline for learning purposes:

~~~java
.addLast(new ChannelInboundHandlerAdapter() {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        EventLoop loop = ctx.channel().eventLoop();
        // Illustrative only; replace with metrics/async logger in production.
        System.out.println(
            "channel=" + ctx.channel().id().asShortText()
            + " eventLoop=" + System.identityHashCode(loop)
            + " thread=" + Thread.currentThread().getName()
        );
        ctx.fireChannelActive();
    }
})
~~~

Place this handler **before the codecs** while experimenting. Import `ChannelInboundHandlerAdapter` and `EventLoop`. When connecting multiple clients concurrently, you will observe some channels sharing the same event loop identity. Thread names and identity values are observational data, **not a contract** for logic.

**Production warning:** `System.out.println` can cause blocking I/O and stall the event loop; do not use it as per-message logging in production. Collect metrics and bounded logs while avoiding sensitive data.

### 6.3. Trying It Yourself

Start the server on `127.0.0.1` or an appropriate bind address and use a TCP client to send:

~~~text
hello\n
another line\n
~~~

Actual payload must contain newline bytes after each line. The server returns:

~~~text
echo: hello
echo: another line
~~~

To verify channel distribution, connect multiple TCP clients concurrently and inspect event loop identities using Section 6.2. To test overload safety, simulate a slow-reading client, send an oversized line, and disconnect while the server is replying.

Do not conclude from one small run with a few connections that the distribution algorithm will always behave identically across all configurations/transports.

## 7. How Does a Heavy Handler Affect Other Channels?

Suppose E1 serves Channels A, D, and F. Channel A sends a request causing its handler to perform a blocking operation taking 3 seconds:

~~~text
EventLoop E1
A: channelRead ── [ 3-second sync JDBC ] ── returns
D:                        must wait
F:                        must wait

EventLoop E2
B, C: continue processing independently
~~~

While E1 is held in A's callback, the loop cannot promptly serve D and F; p95/p99 latency for those connections rises. Not every channel across the entire server stops—other loops continue—but localized starvation is still dangerous.

Operations to consider moving off the I/O loop:

- **Synchronous** JDBC or HTTP clients;
- `Thread.sleep(...)`, `Future.get()`, `CountDownLatch.await()`;
- Blocking file reads/writes or library calls without non-blocking guarantees;
- Heavy CPU parsing/compression/encryption/transformation on large data in a single callback;
- Excessive synchronous logging.

Conversely, small tasks like header checks, short decoders, local counter updates, and enqueueing replies are usually fine on the I/O loop.

### 7.1. Offloading with a Dedicated Executor

One approach is using a separate bounded-queue worker pool and dispatching state/result updates back to the original event loop.

~~~java
ExecutorService blockingPool = new ThreadPoolExecutor(
    4, 4, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(256),
    new ThreadPoolExecutor.AbortPolicy()
);

// Inside channelRead0; input has already been decoded to String:
try {
    blockingPool.execute(() -> {
        String reply;
        try {
            reply = slowBlockingLookup(request);
        } catch (Exception error) {
            reply = "ERROR";
        }

        final String completedReply = reply;
        ctx.channel().eventLoop().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(completedReply + "\n");
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Queue is full; application must enforce an overload policy.
    ctx.writeAndFlush("BUSY\n");
}
~~~

This snippet illustrates handler processing; it assumes `slowBlockingLookup` is an application-provided API, `request` has been safely copied/decoded, and the pool is shut down on server exit. Pool classes come from `java.util.concurrent`. Note that this example **does not guarantee response ordering** if two tasks for one channel finish out of arrival order; the application must enforce sequence/ordering or allow only one in-flight request per channel if the protocol requires it.

Important caveats:

- Offloading **does not eliminate the cost of work**; CPU or downstream services remain the limit.
- Bounded queues can reject tasks. Handle `RejectedExecutionException` and establish close/error/load-shedding policies.
- Do not hold onto a `ByteBuf` already released by the handler. If needed after the callback, copy the payload or manage reference counts carefully.
- Timeouts, cancellations, errors, and response ordering remain the application's responsibility.
- The pool must shut down with the server; never create a new pool per channel or per message.

### 7.2. DefaultEventExecutorGroup and Differences from EventLoop

Netty also allows binding a handler to a `DefaultEventExecutorGroup`:

~~~java
EventExecutorGroup businessExecutors = new DefaultEventExecutorGroup(8);

// During pipeline setup:
ch.pipeline().addLast(
    businessExecutors,
    "blockingBusinessHandler",
    new BusinessHandler()
);
~~~

With this setup, callbacks of the specified handler run on an executor from the provided group, avoiding directly blocking the I/O event loop. **Other** handlers in the pipeline continue running on the event loop or other executors depending on configuration.

However, this does not exempt the system from limits: you must monitor queue/backlog, cap load, understand handler callback ordering, avoid cross-executor state access, and close `businessExecutors` on application shutdown. Use it when offloading a specific pipeline segment; a custom bounded pool with explicit error strategies may fit heavy blocking workloads better.

## 8. Backpressure When Multiple Channels Share an EventLoop

An event loop may have healthy CPU headroom while remote TCP clients read very slowly. The application then generates responses faster than the socket sends them; data builds up in outbound buffers and application-level queues.

Netty provides the **`Channel.isWritable()`** signal and **`channelWritabilityChanged()`** callback. High/low watermarks reflect the channel's write-buffer status:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Import `io.netty.channel.WriteBufferWaterMark`. This sample sets a low watermark of 32 KiB and a high watermark of 64 KiB; these are **example thresholds**, not universal optimal defaults. A writable signal does not mean the peer has finished reading or that all application queues are empty.

A handler can observe state transitions:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWriteMore = ctx.channel().isWritable();

    // Update producer throttling flag; do not keep generating unbounded responses
    // when the channel is non-writable. Enforce bounds on custom queues.
    updateProducerPermission(ctx.channel(), canWriteMore);

    ctx.fireChannelWritabilityChanged();
}
~~~

Here `updateProducerPermission` is application-defined policy. If the data source is the TCP client itself, you might consider pausing reads with `channel.config().setAutoRead(false)` and re-enabling when safe. **Do not apply mechanically**: some protocols need continuous reads to make progress; blocking reads while waiting for the client to drain responses can cause protocol-level deadlocks. Account for resume paths, system-wide limits, and impacts on other clients.

### 8.1. Three Levels of Limits to Distinguish

| Level | What Is Being Bounded | Example |
|---|---|---|
| Per channel | Pending outbound bytes, per-connection queue | Watermarks, max-capacity queue |
| Per EventLoop | CPU time, events/tasks processed per tick | Short handlers, no blocking, batching control |
| Server-wide | Total sockets, heap/direct memory, TLS, bandwidth, downstream | Connection quotas, rate limits, circuit breakers, overload protection |

Merely increasing worker event loop count **will not** resolve slow-reading clients, unbounded queues, or insufficient memory budgets.

### 8.2. ByteBuf and Reference Counting in the Pipeline

Network data usually flows through `ByteBuf`. Netty uses reference counting; if a handler retains a `ByteBuf` past its callback, ownership must be managed:

- `SimpleChannelInboundHandler<ByteBuf>` normally auto-releases the message after `channelRead0` finishes (default `autoRelease=true`).
- If passing the buffer to an asynchronous task and using it after the callback, call `retain()` first and `release()` along both completion and error paths; or copy the data into an independent object.
- With `ChannelInboundHandlerAdapter`, a consuming handler must release the message itself or forward it to the next handler. Never both forward and release the same message without appropriate retain/ownership handling.

Conceptual example:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        someAsyncService.enqueue(retained, result -> {
            try {
                // Use retained per the service's contract.
                consume(result);
            } finally {
                retained.release();
            }
        });
    } catch (RuntimeException error) {
        retained.release();
        throw error;
    }
    // Original msg is auto-released by SimpleChannelInboundHandler.
}
~~~

**Note:** this is ownership pseudocode; `someAsyncService` and `consume` are not Netty APIs. Make clear which callback releases if enqueue fails, is cancelled, or throws an exception; never run the release callback twice. `retainedDuplicate()` shares the underlying storage and increments the reference count—it is not an independent data copy.

## 9. Other Details of EventLoopGroup

### 9.1. Timers and Scheduled Tasks

Since `EventLoop` is also a scheduler, small tasks can be scheduled:

~~~java
ScheduledFuture<?> timeout = channel.eventLoop().schedule(() -> {
    if (channel.isActive()) {
        channel.close();
    }
}, 30, TimeUnit.SECONDS);
~~~

`TimeUnit` comes from `java.util.concurrent`; `ScheduledFuture` is the appropriate Netty/Java type depending on import, illustrating a simple timeout. In practice, **cancel the timer** when the request completes or the channel closes, otherwise you may erroneously close an active channel. Netty provides timeout handlers such as `IdleStateHandler` for many idle-detection scenarios.

Scheduled tasks **run on the event loop**, so they must stay short and non-blocking. Many timers across many channels also incur memory/scheduling costs that should be measured.

### 9.2. ChannelFuture and Listeners

Many I/O operations return a `ChannelFuture` immediately rather than blocking for final send/receive completion:

~~~java
ChannelFuture future = channel.writeAndFlush(message);

future.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        Throwable error = f.cause();
        // Record metrics, handle failure per policy.
        f.channel().close();
    }
});
~~~

When using the matching lambda overload, import `io.netty.channel.ChannelFuture`. Do not treat a `writeAndFlush` call as a guarantee that the remote application has processed the data. If business guarantees are needed, design application-layer ACKs, timeouts, and retries.

### 9.3. NIO, epoll, kqueue, and Transports

The examples above use `NioEventLoopGroup` and `NioServerSocketChannel`, suitable for general Java NIO learning. On supported environments, Netty can use native transports like epoll (Linux) or kqueue (BSD/macOS) with their matching event loop groups and channel classes.

Never mix incompatible transport channel classes and event loops. Choose transports based on target OS/runtime and measurements; native transports can benefit some workloads but are not guaranteed faster in every scenario.

### 9.4. EventLoopGroup Does Not Replace Every Thread Pool

Do not use worker event loops as the execution venue for CPU-heavy or blocking requests. A large application may have:

~~~text
Netty boss EventLoopGroup        → TCP accept
Netty worker EventLoopGroup      → read/write, framing, short codecs
Business executor/worker pool    → blocking or CPU-heavy processing
Timer / scheduler / maintenance  → housekeeping with dedicated policies
Database/client libraries        → internal driver threads and pools
~~~

Thus, the actual JVM thread count can exceed the number passed to `NioEventLoopGroup`. Inspect thread dumps, metrics, and executor queues to understand total overhead.

## 10. Operating and Tuning EventLoop Counts

There is no universal worker thread count for every system. When choosing, evaluate:

- **Available CPU cores:** actual CPU limits, especially inside containers; do not use physical host cores if the process is only allocated a fraction.
- **Workload:** small frames/many connections differ from heavy TLS or CPU-intensive codecs.
- **Connection count and connection rate:** affects accept, event volume, timeouts, and TLS.
- **Handler duration:** blocking or CPU-burning handlers stall other channels on the loop.
- **Memory footprint:** channel count multiplied by session state, inbound/outbound buffers, and TLS state.
- **Off-I/O executors:** when using business pools, measure queue depth and concurrency limits.
- **Deployment stack:** Netty version, NIO/native transport, OS, and socket tuning.

An empirical process:

1. Define SLAs (e.g., p99 latency, bytes/second, concurrent connections, error thresholds).
2. Start with a worker configuration grounded in actual CPU allocated to the application; record the exact thread count.
3. Run representative traffic: idle clients, steady senders, slow readers, reconnect bursts, malformed frames.
4. Measure p50/p95/p99 latency, throughput, per-thread CPU, event-loop/task queues, heap and direct memory, pending bytes, GC, and errors.
5. Change one parameter at a time while keeping the workload equivalent and compare. If the bottleneck is mainly DB or downstream, adding worker threads usually just shifts congestion elsewhere.

### 10.1. Which Metrics Should Be Tracked?

| Metric | What It Reveals |
|---|---|
| Event loop execution time or queued task lag | Loop saturated by CPU or blocking callbacks |
| Open channel count per loop | Connection distribution, though not full load |
| Bytes/sec, messages/sec by connection type | Hot channels and skewed workloads |
| `isWritable()` and non-writable duration | Outbound buffer congestion signals |
| Business queues, task rejections, downstream wait time | Backpressure outside the transport |
| Heap, direct memory, GC, TLS memory | Buffer accumulation or memory exhaustion risks |
| Framing errors, timeouts, disconnects, reconnects | Client/network/protocol behavior |

Some metrics must be instrumented by the application; Netty does not provide a complete out-of-the-box dashboard. Never automatically assume the event loop with the most channels is the most heavily loaded.

### 10.2. Shutting Down EventLoopGroup Properly

Stop accepting new connections, finish or cancel in-flight requests per policy, close channels, and shut down the groups:

~~~java
Channel server = ...;
EventLoopGroup boss = ...;
EventLoopGroup workers = ...;

// On an admin/shutdown thread, never blocking an EventLoop:
server.close().syncUninterruptibly();
// If independent client channels remain, close/drain per policy.
boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

This snippet shows basic shutdown steps. `server.close()` closes the listener; it **does not automatically guarantee** all accepted child channels are closed or pending replies are flushed. Real systems should maintain a `ChannelGroup` or registry to actively drain/close clients, cancel timers, shut down business pools, and verify shutdown completion.

Calling `syncUninterruptibly()` is only appropriate on a shutdown controller thread, never on an event loop needed to complete that very future.

## 11. Common Misconceptions

| Misconception | What Actually Happens |
|---|---|
| "One Channel equals one thread." | Multiple Channels can share a single EventLoop/thread. |
| "Four worker threads can only serve four clients." | One worker can serve many Channels. |
| "Boss processes every TCP message." | Boss typically accepts connections; workers process child channel I/O. |
| "More worker threads always make a server faster." | Depends on CPU, blocking, memory, downstream, and benchmark data. |
| "Round-robin means CPU load across EventLoops is always balanced." | Channel distribution does not balance actual processing cost. |
| "State in every ChannelHandler is automatically thread-safe." | Serialization only applies within the matching handler/channel/executor scope; shared state still needs synchronization. |
| "`writeAndFlush` is done when the method returns." | The asynchronous result is tracked by `ChannelFuture`. |
| "`isWritable` alone provides system-wide backpressure." | It is one signal; custom queues and memory bounds still must be designed. |
| "Using EventLoops lets you call blocking APIs freely." | Blocking callbacks can stall all channels on that loop. |
| "Closing the server channel closes every socket and thread." | Child channels must be managed and groups/executors shut down explicitly. |

## 12. Applied Exercises

### Exercise 1 — Channel Distribution

A server has **two worker event loops**, E1 and E2. E1 serves C1, C3, C5; E2 serves C2, C4, C6. C3 has a handler that blocks for 2 seconds on receiving a message.

Answer:

1. Which channels can be directly affected by the blocking handler on E1?
2. Why can C2 continue responding normally?
3. If worker count is raised to four, does C3 automatically move to another loop?
4. What options exist to prevent the blocking handler from stalling E1?

**Solution hint:** E1 is delayed so C1/C5 can slow down; E2 runs independently; registered channels do not migrate automatically; solutions involve handlers, executors, load limits, and workload measurement.

### Exercise 2 — Choosing Where Tasks Run

Classify these tasks into **I/O EventLoop** or **business executor/appropriate thread**:

- Checking a 4-byte frame length and rejecting frames exceeding the limit;
- Calling synchronous JDBC to query a large table;
- Updating a small per-channel counter;
- Compressing a 50 MiB payload using a CPU-heavy algorithm;
- Sending a prepared response via `writeAndFlush`;
- Waiting on `Future.get()` for a synchronous HTTP client.

Also explain why "running off the loop" does not automatically solve response ordering and queue backlogs.

### Exercise 3 — Multi-Connection Experiment

Vary `WORKER_THREADS` in the example between 1, 2, and 4. Connect many TCP clients sending short lines at a steady rate along with a few slow readers. Observe:

- Each channel's event loop identity upon connection;
- p95/p99 response latency at the same load;
- CPU, connection count, and pending data volume;
- Behavior as client count increases and when sending lines exceeding `MAX_LINE_BYTES`.

Write conclusions based on measured numbers rather than picking a configuration simply because it has more threads.

### Exercise 4 — Fixing a Shared Handler

A `@Sharable` handler has a field `int totalMessages` and increments `totalMessages++` in each `channelRead`. Explain why multiple event loops can cause a race condition. Propose two fixes: using a thread-safe metric/counter if global stats are needed, or keeping a per-channel counter if only per-connection stats matter.

### Exercise 5 — Designing a TCP/UDP Gateway

A gateway receives TCP data from many sensors while also receiving UDP telemetry. Sketch the architecture:

- Which groups are assigned to the TCP listener and accepted child channels?
- Does a UDP `DatagramChannel` need to spawn a channel per sensor?
- Where should codecs, TLS for TCP (if required), authentication, and business logic live?
- How do you protect I/O loops from slow downstreams and overly fast incoming data?

Include limits on connection count, frame length, queues, timeouts, direct memory, and testing strategies.

## 13. Quick Self-Check

After this lesson, you should be able to answer:

1. How does `EventLoopGroup` differ from `EventLoop`?
2. Why can the number of `Channel` instances be many times larger than the number of worker threads?
3. What does boss handle and what do workers handle in a TCP server?
4. Why is a channel typically pinned to one event loop yet a shared handler can still race?
5. Why can one overloaded channel slow down other channels on the same loop?
6. When do you use `channel.eventLoop().execute(...)` versus an executor outside the I/O loop?
7. What problems do `ChannelFuture`, `isWritable()`, and `shutdownGracefully()` help solve?
8. Why are policies for `ByteBuf` and backpressure necessary at high connection counts?

**Key takeaway:** `EventLoopGroup` distributes **I/O processing ownership** of many `Channel` instances across a set of `EventLoop` instances. This architecture enables serving many connections with a controlled thread count, but requires keeping handlers short, managing buffers and queues, handling asynchronous operations properly, measuring actual load, and shutting down resources intentionally.
