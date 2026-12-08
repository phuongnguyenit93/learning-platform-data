# Starting, Sharing, and Shutting Down EventLoopGroups

> **Chapter:** EventLoop  
> **Module scope:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients and servers with Netty, managing EventLoops, Channels, and pipeline handlers for TCP/UDP; avoiding blocking EventLoops, handling ByteBuf/reference counting, backpressure, TLS, and testing with EmbeddedChannel.

`EventLoopGroup` is a foundational resource of any Netty application. It manages the `EventLoop`s used to register Channels, execute I/O operations, invoke handlers, and run short scheduled tasks. How you **create**, **share**, and **shut down** groups determines the application's thread count, degree of load isolation, service redeployment time, and ability to release resources cleanly on exit.

Three common mistakes stem from misunderstanding group lifecycles: creating an `EventLoopGroup` per client so thread counts grow out of control; one component calling `shutdownGracefully()` on a group still used by another component, disrupting active connections; and closing only the listening socket while forgetting to terminate the group, leaving the JVM running. This lesson establishes lifecycle management from group creation until all Channels, tasks, and threads are reclaimed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `EventLoopGroup`, `EventLoop`, `Channel`, and `EventExecutorGroup`, knowing what each is responsible for.
2. Create groups for TCP servers/clients or UDP using the appropriate Netty 4.2 initialization APIs and recognize Netty 4.1 patterns.
3. Explain the **boss** and **worker** roles; choose EventLoop counts based on load and resource limits.
4. Share a group sensibly across multiple Channels, servers/clients, or components in the same application.
5. Establish **resource ownership**: which object creates, borrows, and shuts down a group.
6. Perform ordered shutdown: **stop accepting work → process/close connections → shut down EventLoopGroups → await termination**.
7. Use `shutdownGracefully(quietPeriod, timeout, unit)`, `terminationFuture()`, and `ChannelFuture` properly without blocking EventLoops.
8. Identify how to test for thread leaks, forgotten tasks, and shutdown failures under real load.

## 2. Resource Model: Groups, Loops, and Channels

A group typically contains multiple EventLoops. In standard configurations, each EventLoop has one dedicated thread; one EventLoop can serve **many Channels**. Once a Channel is registered, its I/O callbacks are normally processed sequentially on the chosen EventLoop, reducing the need for locks in handlers holding per-Channel state.

~~~mermaid
flowchart TB
    A["Application / Lifecycle owner"] --> G["EventLoopGroup"]
    G --> E1["EventLoop 1<br/>I/O + tasks"]
    G --> E2["EventLoop 2<br/>I/O + tasks"]
    G --> E3["EventLoop N<br/>I/O + tasks"]
    E1 --> C1["Channel A<br/>Pipeline"]
    E1 --> C2["Channel B<br/>Pipeline"]
    E2 --> C3["Channel C<br/>Pipeline"]
    E3 --> C4["Channel D<br/>Pipeline"]
    E3 --> C5["Channel E<br/>Pipeline"]
~~~

| Object | Role | Lifecycle and scope |
| --- | --- | --- |
| `EventLoopGroup` | Collection/coordinator of EventLoops; provides `next()`, `register(...)`, `shutdownGracefully(...)`. | Typically lives for the **lifetime of the application or a subsystem**. |
| `EventLoop` | Executes I/O events and tasks bound to registered Channels. | Belongs to a group; a Channel normally stays bound to one EventLoop for its registration lifetime. |
| `Channel` | TCP client connection, listening socket, UDP socket, or other transport. | Individual Channels can close **without stopping** the EventLoopGroup. |
| `ChannelPipeline` | Chain of codecs, TLS, handlers, and business logic for one Channel. | Bound to a Channel; may consume `ByteBuf` and issue async outbound writes. |
| `EventExecutorGroup` | Interface managing multiple executors and their lifecycles. | `EventLoopGroup` is a specialized subtype for Channel I/O. |
| `DefaultEventExecutorGroup` | Executor group usable for handlers not tied to transport I/O. | If created by the app, must be shut down **separately**; does not replace `EventLoopGroup` for Channels. |

**One Channel does not correspond to one thread.** The standard model is *N Channels sharing M EventLoops*, with `M` typically far smaller than `N`. Creating a new group per request or connection defeats the purpose of asynchronous networking.

## 3. Lifecycle States to Distinguish

~~~mermaid
flowchart LR
    A["CREATED<br/>initialized"] --> B["RUNNING<br/>register Channels / accept tasks"]
    B --> C["DRAINING<br/>app stops accepting work"]
    C --> D["SHUTTING_DOWN<br/>shutdownGracefully()"]
    D --> E["TERMINATED<br/>terminationFuture completes"]
~~~

This is an **application-organized state machine**, not the exact names of all internal Netty states. `DRAINING` is a phase you must implement yourself: stop accepting new connections, stop generating new tasks, wait for existing requests or close connections per policy. Calling `shutdownGracefully()` alone does not understand what constitutes a completed business request.

Signals to keep separate:

| Check | What it actually says | What it does not guarantee |
| --- | --- | --- |
| `Channel.isActive()` | Current active state of the Channel. | That the app finished all requests or the peer received responses. |
| `Channel.closeFuture()` | Future completing when the Channel closes. | That other Channels and the EventLoopGroup have stopped. |
| `EventLoopGroup.isShuttingDown()` | The group is shutting down or already shut down. | That all threads have exited immediately. |
| `EventLoopGroup.isShutdown()` | The group is in shutdown state per executor contract. | That every business operation was acknowledged by clients. |
| `EventLoopGroup.isTerminated()` / `terminationFuture()` | Executors managed by the group have terminated. | That other executors, custom schedulers, JDBC pools, or HTTP clients also closed. |

An important detail: most I/O and task execution starts only when EventLoops run. Constructing a group builds management structures; exact thread creation/startup timing can depend on implementation and when Channels/tasks appear. Do not inspect `Thread.activeCount()` right after the constructor to claim Netty lacks threads.

## 4. Creating Groups: Netty 4.2 vs. Netty 4.1

In **Netty 4.2**, the recommended way is constructing `MultiThreadIoEventLoopGroup` with the transport's `IoHandlerFactory`:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;

EventLoopGroup bossGroup =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workerGroup =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
~~~

The constructor taking `int nThreads` specifies the desired EventLoop count; omitting it lets Netty choose the **implementation default**. Many Netty releases also let you supply a `ThreadFactory`, `Executor`, or EventLoop chooser strategy, though you should not alter defaults before gathering metrics.

When deploying on other transports, pair the factory and Channel class properly:

| Transport | IoHandlerFactory in Netty 4.2 | TCP server Channel | Platform |
| --- | --- | --- | --- |
| Java NIO | `NioIoHandler.newFactory()` | `NioServerSocketChannel.class` | Cross-platform Java/JVM. |
| Linux epoll | `EpollIoHandler.newFactory()` | `EpollServerSocketChannel.class` | Linux, matching native library and classifier. |
| macOS/BSD kqueue | `KQueueIoHandler.newFactory()` | `KQueueServerSocketChannel.class` | Supported OS and native binary. |
| Linux io_uring | `IoUringIoHandler.newFactory()` | `IoUringServerSocketChannel.class` | Netty 4.2, Java 9+, and kernel/native support. |

**Do not mix transports**: an EventLoopGroup with `NioIoHandler` must be paired with compatible NIO Channels; never create an `EpollSocketChannel` and try registering it with an NIO group. Before using native transports, check `Epoll.isAvailable()`, `KQueue.isAvailable()`, or `IoUring.isAvailable()` and inspect unavailability causes on the target host.

In many **Netty 4.1** examples you will see:

~~~java
// Common in Netty 4.1:
EventLoopGroup workerGroup = new NioEventLoopGroup();

// Netty 4.2 recommends migrating to:
EventLoopGroup workerGroup42 =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
~~~

`NioEventLoopGroup` and legacy transport-specific groups are **deprecated in Netty 4.2**. When learning from various sources, always check your actual dependency versions; the new examples in this lesson use the **Netty 4.2** API.

## 5. TCP Servers: Boss Group and Worker Group

A TCP server typically has two stages:

- **Boss group** manages the listening `ServerSocketChannel` and handles accept events.
- **Worker group** receives accepted Channels and handles reads, writes, and pipeline callbacks per connection.

~~~mermaid
flowchart TB
    X["Clients 1...N"] --> L["Listening Channel :9000"]
    B["Boss EventLoopGroup<br/>typically 1 EventLoop for simple examples"] -->|OP_ACCEPT| L
    L -->|accepted Channel| W["Worker EventLoopGroup"]
    W --> W1["EventLoop A → TCP Channels"]
    W --> W2["EventLoop B → TCP Channels"]
    W --> W3["EventLoop C → TCP Channels"]
    W1 --> P["ChannelPipeline: frame / TLS / handlers"]
    W2 --> P
    W3 --> P
~~~

Configuration example:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyInboundHandler());
        }
    });

ChannelFuture bindFuture = server.bind(9000);
bindFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Server bound successfully");
    } else {
        System.err.println("Bind failed: " + future.cause());
    }
});
~~~

This is an illustrative setup: imports and `MyInboundHandler` must be supplied by the application. `bind(...)` returns a future because binding can complete asynchronously. Do not equate creating the group with **the server being ready to take requests**; service readiness should only be announced after the listening Channel binds successfully and required dependencies have started.

### When Can One Group Serve Both Boss and Worker?

`ServerBootstrap.group(group)` lets a single EventLoopGroup serve both roles. That fits demos, simple services, or small workloads. However, boss and workers then **share the same thread budget**; a slow handler can affect accept throughput. For production services with notable load, two separate groups are easier to measure and isolate.

Not every server needs boss threads equal to CPU count: with few listening sockets, **one boss EventLoop** can suffice, while the worker group handles many connections and its sizing should be benchmarked.

## 6. How Do TCP Clients and UDP Use EventLoopGroups?

TCP clients have no inbound accept step. `Bootstrap.group(workerGroup)` needs only a group serving client-created Channels:

~~~java
Bootstrap client = new Bootstrap()
    .group(workerGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyClientHandler());
        }
    });

ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);
connectFuture.addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("TCP connect failed: " + future.cause());
    }
});
~~~

A single group can manage **many TCP client Channels**; there is no need to create a new group on every `connect()`. When Channels close, the group remains usable for subsequent clients.

For UDP, use `Bootstrap.group(...)` with `NioDatagramChannel` (or the matching native transport's DatagramChannel). The UDP socket binds to an EventLoop handling incoming and outgoing datagrams; no new child Channel is created per datagram. Each datagram received through the pipeline carries a sender address, and the application must still manage packet sizes, `ByteBuf` reference counting, and processing rates.

## 7. Sharing an `EventLoopGroup`: Benefits and Limits

**Sharing a group** means multiple `Bootstrap`/`ServerBootstrap`/Channel instances use **the same EventLoopGroup object**. Those Channels do not share pipeline contents; they share executors, threads, and I/O processing capacity.

Common scenarios:

| Sharing pattern | When appropriate | Caveats |
| --- | --- | --- |
| Many TCP Channels in one client pool | Same transport, shared lifecycle. | Never create thread groups per connection; manage reconnects, timeouts, and outbound queues per Channel. |
| Two TCP server listeners sharing one worker group | Same application, shared I/O thread budget. | Can also share boss; split worker groups if load isolation is needed. |
| Server and outbound TCP client sharing worker group | Gateways/proxies doing inbound and outbound on the same transport. | Slow downstream load can affect upstream; requires backpressure and monitoring. |
| TCP + UDP sharing one NIO group | All Channel types compatible with NIO IoHandler and lifecycle policy. | Watch fairness if bursty UDP datagrams contend with TCP. |
| One group shared across components/libraries | Clear app-level **lifecycle owner** and usage contract. | Components only borrow the group; they must never shut it down themselves. |
| NIO mixed with epoll/io_uring | **Never share** an IoHandlerGroup across different-transport Channels. | Use separate groups per transport; natives have separate OS/kernel/JAR requirements. |

Sharing saves threads, memory, and startup overhead, while creating a **shared blast radius**: a callback blocking an EventLoop can delay unrelated connections in the group. Therefore do not minimize group counts at all costs; balance sharing against isolation, QoS, and observability.

### Example: One Worker Group Serving Two Services

~~~java
// bossGroup and workerGroup are created ONCE.
ServerBootstrap apiServer = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ApiChannelInitializer());

ServerBootstrap adminServer = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new AdminChannelInitializer());

Channel apiListener = apiServer.bind(9000).sync().channel();
Channel adminListener = adminServer.bind(9001).sync().channel();
~~~

`ApiChannelInitializer` and `AdminChannelInitializer` are example classes you must implement; pipelines remain separate per accepted Channel. `bossGroup` and `workerGroup` in both Bootstraps are **the exact same references**. When stopping the admin server, call only `adminListener.close()`; calling `workerGroup.shutdownGracefully()` there would disrupt the API server still using the group.

## 8. Ownership Rules: Who Creates It, Shuts It Down

A clean architecture places EventLoopGroup creation and shutdown at the **composition root** (`main`, a lifecycle bean, or an application runtime manager). Other components receive the group via constructors or dependency injection:

~~~mermaid
flowchart LR
    O["ApplicationRuntime<br/>owns groups"] --> B["Boss group"]
    O --> W["Shared I/O worker group"]
    W --> A["ApiServer<br/>borrows"]
    W --> C["OutboundClient<br/>borrows"]
    W --> D["TelemetryDatagram<br/>borrows"]
    A --> CA["Channels / pipelines"]
    C --> CC["Channels / pipelines"]
    D --> CD["UDP Channel"]
~~~

Responsibility split:

- **Owner** creates the group, chooses transport, thread count, thread naming, monitoring strategy, and shutdown timing. The owner tracks every component borrowing the group.
- **Consumer** receives the group, registers Channels, and manages only the Channels it owns; it never shuts down an externally supplied group.
- **Shared service** closes its own Channels/listeners when stopping, while the owner shuts down the group only after **all** consumers have finished or stopped accepting new work.
- If a component **creates an internal group** without sharing it, that component must expose `close()/stop()` to shut down the group at the end of its lifecycle.

Never rely on `finalize()` or the Garbage Collector to reclaim Netty threads. With Spring Boot or other DI frameworks, configure lifecycle/destroy hooks in proper order; in unit tests, always perform explicit cleanup.

## 9. Choosing EventLoop Counts and `ThreadFactory`

`new MultiThreadIoEventLoopGroup(1, factory)` requests one EventLoop; `new MultiThreadIoEventLoopGroup(4, factory)` requests four. Omitting `nThreads` uses Netty's default, depending on runtime and relevant settings. Choosing thread counts is a load-measurement problem; **you cannot simply multiply socket count by a constant**.

| Workload | Initial hint | What to re-measure |
| --- | --- | --- |
| Single TCP listener, a few test connections | Boss 1, few worker threads. | Do not allocate more threads than actually needed. |
| Many long-lived connections, short I/O callbacks | Workers sized to CPU capacity; measure p95/p99 and I/O throughput. | Adding threads does not automatically speed up the network. |
| High-burst UDP receiver | Control processing rate and per-EventLoop quotas. | Datagram drops, CPU saturation, and queue depths. |
| Proxy/gateway acting as both server and client | Share group if lifecycle matches and isolation suffices. | Cross-direction latency propagation, backpressure. |
| Multiple services with independent QoS | Consider separate groups for resource isolation. | Trade-off of extra threads, context switching, and memory. |

Name threads for easier observability:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.util.concurrent.DefaultThreadFactory;

EventLoopGroup workerGroup = new MultiThreadIoEventLoopGroup(
    4,
    new DefaultThreadFactory("netty-io-workers"),
    NioIoHandler.newFactory()
);
~~~

Thread names appear in thread dumps and logs; they do not affect scheduling behavior or I/O priority. Before tuning, measure CPU usage, latency, active channel counts, callback durations, task queues, and GC/direct memory.

## 10. Scheduling Tasks on the Right EventLoop

An `EventLoop` can run short tasks such as updating Channel state, triggering replies, or scheduling timeouts. Every Channel exposes `channel.eventLoop()`. Inside a handler, `ctx.executor()` is the executor bound to that handler's position; normally it is the EventLoop, though it can differ if the handler was assigned a custom `EventExecutorGroup`.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            System.out.println("Ready to handle Channel " + ctx.channel().id());
        }
    });
    ctx.fireChannelActive();
}
~~~

Submitting tasks via `ctx.executor()` updates handler state in the right context without sprawling `synchronized` blocks. Note that even if the callback is already running on that executor, calling `execute` alters **execution timing** (it enters the queue), so never assume the task runs synchronously inside the call.

### Scheduling Timeouts and Cancelling with Lifecycle

~~~java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Inside handler when starting a processing step:
ScheduledFuture<?> timeoutTask = ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        ctx.close();
    }
}, 30, TimeUnit.SECONDS);

// When the operation completes before the timeout:
timeoutTask.cancel(false);
~~~

This illustrates a simple timeout; in real apps, store the future in per-Channel state and cancel it on completion, `channelInactive`, or `handlerRemoved`. Do not spawn separate scheduler threads per connection when EventLoop already provides scheduled tasks. During group shutdown, new tasks may be rejected and pending tasks may become moot; handle cancellation and errors cleanly.

### Avoiding Blocking the EventLoop

The following operations can delay many Channels:

~~~java
// Never execute inside channelRead()/EventLoop handler callbacks:
Thread.sleep(1_000);
someBlockingHttpClient.execute(request);
someJdbcQuery();
channelFuture.sync();       // Synchronous wait directly on EventLoop.
channelFuture.await();
~~~

Use async APIs and listeners; for genuinely blocking work, offload to a suitable executor with **bounded concurrency/queues**, then post replies back via the EventLoop or `ctx.executor()`. `DefaultEventExecutorGroup` and application thread pools are **separate** resources; the owner must shut them down after stopping related tasks.

## 11. How Does Graceful Shutdown Work?

Two main APIs:

~~~java
// Ask Netty to stop the group with default policy:
io.netty.util.concurrent.Future<?> finished =
    workerGroup.shutdownGracefully();

// Explicit configuration:
io.netty.util.concurrent.Future<?> controlled =
    workerGroup.shutdownGracefully(2, 15, TimeUnit.SECONDS);
~~~

`shutdownGracefully(...)` **initiates shutdown and returns a future**; it does not mean all threads have stopped before the call returns. The returned future tracks group termination; you can also observe `terminationFuture()`.

Parameter meanings:

| Parameter | Explanation | Notes |
| --- | --- | --- |
| `quietPeriod` | Duration the group must stay **quiet with no new tasks** before proceeding to graceful exit. | If a task arrives and is accepted during the quiet period, the quiet period restarts. |
| `timeout` | Upper bound Netty waits for graceful shutdown per executor mechanics even if tasks keep arriving during quiet period. | **Not an instant hard kill** of a Java task blocked forever. |
| `unit` | Time unit for both `quietPeriod` and `timeout`. | Choose values aligned with app processing times and latency. |

Both parameters must be valid; the practical rule is `0 <= quietPeriod <= timeout`. Never set timeout smaller than quietPeriod or assume timeout guarantees threads are forcibly killed if a callback deliberately blocks forever.

If background code keeps submitting tasks during shutdown, the quiet period keeps resetting until the timeout limit triggers. This shows why **application draining must stop new task sources before shutting down the group**.

### Waiting for Termination: Right and Wrong

~~~java
// Right when on main thread / lifecycle thread (outside EventLoop):
io.netty.util.concurrent.Future<?> done =
    workerGroup.shutdownGracefully(2, 15, TimeUnit.SECONDS);
done.syncUninterruptibly();
System.out.println("Worker group stopped");
~~~

~~~java
// Wrong when running inside a handler of the same group being shut down:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Never wait for this EventLoop to stop inside its own callback.
    ctx.executor().shutdownGracefully().syncUninterruptibly();
}
~~~

The "wrong" snippet illustrates an anti-pattern—**never use** it in a real app. Waiting on a future that depends on the currently running EventLoop progressing can deadlock or fail due to Netty's EventLoop blocking guards. Likewise, never call `closeFuture().sync()` or `writeAndFlush(...).sync()` inside a handler of that same Channel.

To get a **non-blocking** signal, attach a listener:

~~~java
workerGroup.terminationFuture().addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Netty worker group terminated");
    } else {
        System.err.println("Shutdown failed: " + future.cause());
    }
});
workerGroup.shutdownGracefully();
~~~

Listeners support asynchronous observation; avoid putting blocking operations or long cleanup inside the thread invoking the listener. The component awaiting overall exit is usually the main/lifecycle thread, not a handler.

## 12. Safe Shutdown Order for TCP/UDP

~~~mermaid
flowchart TD
    S["Stop signal received / deploy prep"] --> G["Stop new work: readiness off, stop producers"]
    G --> L["Close listening Channel(s)<br/>stop accepting new connections"]
    L --> D{"Pending requests / outbound left?"}
    D -->|Yes, budget left| Q["Drain requests; flush replies; bounded timeout"]
    Q --> D
    D -->|No or deadline hit| C["Close/clean up TCP + UDP Channels"]
    C --> W["shutdownGracefully worker I/O groups"]
    C --> B["shutdownGracefully boss I/O groups"]
    W --> T["Await terminationFuture of all groups"]
    B --> T
    T --> O["Stop other executors / finish lifecycle"]
~~~

This sequence is an **application-level operational strategy**, not a single Netty call that handles everything automatically:

1. **Stop generating new work.** Mark the app draining, remove from load balancers/readiness endpoints, and stop unneeded schedulers or reconnect loops. Otherwise, business threads keep creating new tasks and Channels.
2. **Close listening Channels.** Calling `serverChannel.close()` stops accepting new connections on that listener; already-accepted child Channels remain separate Channels. Wait on the listener's close future if you need assurance the port stopped listening.
3. **Drain in-flight traffic.** Give received requests time to finish, stop reading new requests where appropriate, send final responses, and monitor write futures. With TLS, follow protocol close and `close_notify` requirements; never assume closing a socket immediately preserves all trailing bytes.
4. **Close remaining connections.** Use a `ChannelGroup` to track service Channels and close them when the drain budget expires, ensuring handlers run `channelInactive` and release resources.
5. **Shut down all application-owned EventLoopGroups.** You can initiate shutdown for boss and workers close together, then await termination of all of them. If multiple services share a worker group, verify all have finished before shutting it down.
6. **Stop remaining executors and resources.** Such as `DefaultEventExecutorGroup`, application thread pools, custom timers, client/DB pools, and telemetry pipelines; order depends on what draining tasks still need. Never shut down a dependency while draining tasks still need it.

**Important:** `Channel.closeFuture()` only confirms the Channel closed; `writeFuture` only confirms Netty's write outcome, **not that the peer processed it successfully**. Protocols needing processing guarantees must use ACKs or business state checks.

## 13. Runnable Example: Two TCP Listeners Sharing Groups with Explicit Shutdown

The following example uses **Java 17 + Netty 4.2 + NIO**. Two TCP ports share one boss group and one worker group. `ChannelGroup` tracks accepted Channels so active connections are closed at shutdown. The demo **closes existing clients on stop** without implementing a deadline-based request drain; add that according to protocol requirements.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SharedGroupsDemo {
    public static void main(String[] args) throws IOException {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            4, NioIoHandler.newFactory());

        // DefaultChannelGroup automatically removes Channels when they close.
        ChannelGroup clients = new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listenerA = null;
        Channel listenerB = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        clients.add(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Inbound auto-releases when callback ends.
                                    // Outbound must hold its own reference to msg.
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                    System.err.println(cause);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // Two listeners created from ONE ServerBootstrap, ONE pair of groups.
            listenerA = server.bind(9000).syncUninterruptibly().channel();
            listenerB = server.bind(9001).syncUninterruptibly().channel();
            System.out.println("Echo TCP :9000 and :9001. Press Enter to stop.");

            // Only main thread waits for input; never block EventLoops.
            System.in.read();
        } finally {
            try {
                // 1. Stop accepting additional connections.
                if (listenerA != null) {
                    listenerA.close().syncUninterruptibly();
                }
                if (listenerB != null) {
                    listenerB.close().syncUninterruptibly();
                }

                // 2. Close accepted Channels; wait for them to close.
                clients.close().awaitUninterruptibly();
            } finally {
                // 3. Even if close failed, request shutdown of both groups.
                io.netty.util.concurrent.Future<?> workerDone =
                    workers.shutdownGracefully(2, 15, TimeUnit.SECONDS);
                io.netty.util.concurrent.Future<?> bossDone =
                    boss.shutdownGracefully(2, 15, TimeUnit.SECONDS);

                // 4. Wait on main thread, even if one future fails.
                try {
                    workerDone.syncUninterruptibly();
                } finally {
                    bossDone.syncUninterruptibly();
                }
            }
        }
    }
}
~~~

**Testing:** compile with appropriate Netty BOM/artifacts and run `SharedGroupsDemo`; from two other terminals run `nc 127.0.0.1 9000` and `nc 127.0.0.1 9001`. Send bytes on both connections and observe echoes; press Enter in the server terminal to close listeners, child Channels, and then shut down boss/workers. The demo's I/O is a TCP **byte stream** without framing, so do not infer that each `channelRead0` is one application message.

**Key takeaways from the example:**

- `ServerBootstrap.bind(...)` can reuse the same configuration to create multiple listeners. The two listeners have separate Channels while **borrowing the same groups**.
- `clients.add(ch)` tracks only accepted Channels; listeners are held separately to stop accepting before closing active connections.
- `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound after the callback; `msg.retain()` increments the reference count before handing that buffer to outbound. Shutting down groups does not replace the application's release contract.
- If binding the second port fails, `finally` still closes the already-bound listener, closes clients, and shuts down groups. Never skip cleanup simply because startup only half-succeeded.
- Any code generating **new requests** while the demo stops must be halted in real applications; the demo omits load balancers, readiness probes, and request draining.
- When applying TLS, add `SslHandler` to the pipeline and handle close handshakes/timeouts. `shutdownGracefully` does not prove TLS `close_notify` reached the peer.

## 14. Sharing a Worker Group with an Outbound Client

A TCP gateway both accepting client connections and opening TCP connections to backends can use:

~~~java
// workers is the NIO EventLoopGroup created by the application owner.
ServerBootstrap inboundServer = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class)
    .childHandler(new FrontendInitializer());

Bootstrap outboundClient = new Bootstrap()
    .group(workers) // Borrow the exact same group; do not create a new one.
    .channel(NioSocketChannel.class)
    .handler(new BackendInitializer());
~~~

With this design, **one worker group** manages both frontend and backend Channels. `FrontendInitializer` and `BackendInitializer` are application components. Each connection keeps its own pipeline, timeouts, and outbound buffers; Channels share the thread pool rather than sharing request/response contents.

If a backend slows down, frontend requests can build large outbound queues. Monitor `Channel.isWritable()`, `channelWritabilityChanged()`, and apply backpressure in both directions rather than simply raising EventLoop counts. Normally the group handles short tasks; if bridge handlers call blocking APIs or run heavy codecs, the entire shared domain is impacted.

**Ownership:** the outbound component closes only **the Channels it created**. When disabled or reloaded, it must **not** call `workers.shutdownGracefully()`, because the frontend server still depends on `workers`. The application owner shuts down the group only after frontend, outbound, and all other components have stopped.

## 15. Lifecycle Bugs and Anti-Patterns to Avoid

| Symptom | Cause | Fix |
| --- | --- | --- |
| JVM does not exit after stopping server | Closed only the listener while worker/boss groups or other executors remained running. | Owner calls `shutdownGracefully()` on all groups and awaits `terminationFuture()`. |
| Thread count grows with client count | Calling `new EventLoopGroup()` per connection or request. | Create groups per application/subsystem lifecycle and reuse across Channels. |
| API server suddenly stops working when admin server shuts down | Admin server shut down a shared group. | Consumers close only their own Channels; the app owner shuts down the group. |
| Shutdown called yet threads stay alive | `shutdownGracefully()` is async, quiet period keeps resetting on new tasks, callbacks block, or other resources remain. | Stop new task sources, track the future and await from lifecycle thread; investigate blocking callbacks. |
| `RejectedExecutionException` on reconnect/deploy | Code submits tasks or creates Channels after the group started shutting down. | Use lifecycle state to stop producers/reconnects before shutdown; never reuse a terminated group. |
| `BlockingOperationException` or hang on stop | Calling `sync()/await()` on a future depending on the same waiting EventLoop. | Use listeners; perform blocking waits only on management threads outside EventLoops. |
| Trailing session data lost | Closing Channels immediately with pending outbound writes or without waiting for protocol ACKs. | Drain requests, flush/await write futures via callbacks, close per timeout and protocol. |
| `ByteBuf` leaks spike during shutdown | Handlers keep buffers or offloaded tasks abort without releasing. | Define ownership, handle `finally`/cancellations, run leak detectors in tests. |
| Epoll Channel fails to register on NIO group | IoHandler and Channel class belong to different transports. | Match group/factory/channel/native dependencies properly. |
| Stopping/loading one service raises latency for another | Services share an EventLoopGroup and one callback runs too long. | Monitor per-loop latency, offload blocking work, or split groups for isolation. |
| Slow shutdown even with zero connections | Scheduled tasks/reconnect loops keep submitting work during the quiet period. | Cancel or stop schedulers/producers before calling shutdown. |
| Individual tests pass yet test suite hangs | Each test creates its own group and skips cleanup on exception. | Use `try/finally` or lifecycle fixtures; await termination outside EventLoops. |

**Correctness note:** increasing worker threads or setting quietPeriod to 0 may shorten shutdown time in one scenario, yet fails to fix backlogs, blocking callbacks, or missing drain policies. Tuning must rest on operational conditions and real measurements.

## 16. Testing Lifecycles and Shutdown Behavior

`EmbeddedChannel` is useful for testing handler order, framing/codecs, `channelInactive` events, and `ByteBuf` reference counting without opening sockets. However, it **does not prove** a real I/O thread group shut down or a `ServerBootstrap` stopped accepting.

A minimal integration test suite should cover:

1. **Start:** bind one or more ports (prefer OS-assigned ephemeral ports in tests), assert the bind future succeeds, and verify real clients connect.
2. **Sharing:** launch two servers sharing a worker group, stop server A, and verify server B continues serving requests.
3. **Stop under load:** while clients stream data, enable draining, stop accepting, wait for replies within a deadline, close child Channels, and shut down groups.
4. **Failure halfway:** attempt to bind an already-occupied port, verify the previously bound listener and all owner groups still clean up.
5. **No new work after stop:** confirm no reconnects or scheduled tasks continue opening connections on a shutting-down group.
6. **Termination:** verify `terminationFuture()` completes for boss, workers, and other executors; compare thread dumps before and after start-stop cycles to catch thread leaks.

Example checking shutdown completion outside the EventLoop:

~~~java
// Test/lifecycle thread code:
io.netty.util.concurrent.Future<?> done =
    group.shutdownGracefully(1, 10, TimeUnit.SECONDS);
boolean terminated = done.awaitUninterruptibly(20, TimeUnit.SECONDS);
if (!terminated || !group.isTerminated()) {
    throw new AssertionError("EventLoopGroup did not terminate in time");
}
if (!done.isSuccess()) {
    throw new AssertionError("EventLoopGroup shutdown failed", done.cause());
}
~~~

Wait times here are **test** bounds; Netty's `timeout` and real JVM exit time are separate concepts. If the test fails, capture thread dumps, Channel states, task queues, and active handlers before concluding Netty leaked.

### Runtime Observability

| Signal | Why it helps |
| --- | --- |
| `bind()` / `connect()` durations | Confirms startup latency and real I/O capability. |
| Active Channel count, listener count | Shows whether accepting stopped and connections drained. |
| p95/p99 handler execution duration | Detects handlers holding the EventLoop too long. |
| EventLoop pending tasks / scheduled tasks | Spots queue buildup, reconnect loops, and slow-shutdown causes. |
| `Channel.isWritable()`, pending outbound bytes | Identifies backpressure and queued data during draining. |
| `isShuttingDown()` and `terminationFuture()` | Distinguishes stop requested from shutdown completed. |
| Living Netty-named thread count | Helps detect forgotten groups or custom executors. |

Never rely on a single metric alone. For example, active Channel count hitting 0 does not guarantee all group tasks have finished running; conversely, group termination does not confirm a peer processed a message at the business layer.

## 17. Real-World Scenarios and Self-Check Questions

**Scenario A — HTTP/TCP gateway with API and admin listeners.** Both servers run in the same process over the NIO transport. Share one boss group and one worker group if load allows. When the admin listener needs a restart, close/rebind only the admin Channel; never shut down the worker group still serving API server requests.

**Scenario B — Application with 20,000 long-lived TCP connections.** Do not spawn 20,000 threads or 20,000 groups. Use one or a few worker groups with EventLoop counts measured against CPU/network, keep callbacks short, and monitor pending bytes and per-Channel latency. If heavy work exists, offload with bounds.

**Scenario C — Container receives SIGTERM with 30 seconds to stop.** Turn off readiness, close listeners, drain requests with a deadline shorter than the container's grace period, close remaining connections, then `shutdownGracefully` each group and await termination. Never set quiet periods/timeouts whose sum exceeds the process shutdown budget; always plan for forced termination if drain expires.

**Scenario D — Client library that can create its own group or accept one from the host.** If the host passes in a group, the library only **borrows** it and must not shut it down in `client.close()`. If the library creates its own because the host omitted one, the library is the **owner** and must shut it down when closed. Make this policy explicit in APIs and docs.

**Hands-on exercises:**

1. Starting from `SharedGroupsDemo`, switch both TCP servers to OS-selected ports, print `localAddress()`, and verify closing listener A still allows clients to send/receive via listener B.
2. Add a TCP client using `Bootstrap.group(workers)` to share the worker group with the server. Close the client and verify the server still runs; then let the runtime owner shut down everything.
3. Add a per-Channel `ScheduledFuture` timeout, cancel it on Channel close, and observe `shutdownGracefully` duration before vs. after adding cancellation.
4. Intentionally trigger a `bind()` failure on the second listener and ensure `finally` still closes the first listener and shuts down all groups.
5. Use a slow-reading client to create pending outbound bytes; implement a drain deadline, track write futures, and prevent new data generation during shutdown.
6. Compare two setups: one shared group for two listeners vs. two separate groups. Measure thread counts, latency, and behavior when a handler on one listener intentionally blocks (only in a test environment).

**Quick check questions:**

1. **Does an EventLoopGroup have one thread per Channel?** No. One EventLoop typically handles many Channels.
2. **Does closing a `Channel` automatically shut down its `EventLoopGroup`?** No; the group can keep serving other Channels.
3. **Should you create a new group on every `Bootstrap.connect()`?** No, unless dedicated lifecycle/isolation is genuinely required and shutdown is explicitly managed.
4. **If two services borrow the same group, which one shuts it down?** The application-level owner, after all consumers have stopped.
5. **Does `shutdownGracefully()` returning mean shutdown is complete?** No; track the returned future/`terminationFuture()`.
6. **What is the quiet period for?** Waiting for an interval with no new tasks before proceeding to graceful exit, bounded by the timeout.
7. **Can you call `shutdownGracefully().sync()` from `channelRead(...)` of the same group?** No; blocking waits can deadlock or prevent the EventLoop from processing needed work.
8. **Does stopping the group guarantee the peer received every `ByteBuf`?** No; handle write futures, application ACKs, and buffer ownership per protocol.

**Completion criteria:** You can identify the owner of each group, pair transport–IoHandler–Channel classes correctly, run two listeners sharing groups, stop one listener without impacting the other, and execute shutdown from a lifecycle thread while checking `terminationFuture()`/`isTerminated()`.

## 18. Official References

- [Netty 4.2 — `EventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/EventLoopGroup.html) and [`EventLoop`](https://netty.io/4.2/api/io/netty/channel/EventLoop.html): Channel registration, EventLoop selection, and scopes.
- [Netty 4.2 — `MultiThreadIoEventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/MultiThreadIoEventLoopGroup.html): constructors, EventLoop counts, and transport `IoHandlerFactory`.
- [Netty 4.2 — `EventExecutorGroup`](https://netty.io/4.2/api/io/netty/util/concurrent/EventExecutorGroup.html): `shutdownGracefully`, quiet period, timeout, and termination future.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html), [`ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html), [`ChannelGroup`](https://netty.io/4.2/api/io/netty/channel/group/ChannelGroup.html): closing Channels, tracking futures, and managing multiple connections.
- [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): `MultiThreadIoEventLoopGroup` API replacing transport-specific groups deprecated in 4.2.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): `ServerBootstrap`, `Bootstrap`, EventLoopGroup, and shutdown sequence in server/client examples.

> **Guiding rule:** An `EventLoopGroup` is a resource **with an owner and a lifecycle**, not a utility to spin up arbitrarily per Channel. Construct per transport, share with control, stop work sources first, close Channels per protocol, and confirm shutdown only when termination futures finish.
