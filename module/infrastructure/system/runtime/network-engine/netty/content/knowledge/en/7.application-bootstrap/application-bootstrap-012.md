# Cleaning Up Resources After Partial Initialization

> **Chapter:** Application Bootstrap  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Reclaiming allocated resources properly when any step of Netty client/server bootstrap fails, while preventing leaked sockets, threads, and memory.

When bootstrapping a Netty application, several steps happen sequentially or asynchronously: creating `EventLoopGroup`s, creating business executors, configuring `ChannelPipeline`s, registering Channels, binding TCP/UDP ports, connecting to remote servers, performing TLS handshakes, and finally advertising service readiness. If just one intermediate step fails, earlier steps **may already have allocated real resources**.

For example, a server may have created 2 EventLoop groups and 1 thread pool, only for the TCP port to be held by another process. Merely catching the exception and returning without shutting down the thread groups leaves background threads alive. Conversely, if the server successfully binds a first port and fails configuring a second port, shutting down executors while forgetting to close the first port leaves the service **half-initialized**.

This lesson covers handling **partial initialization** in the **RUNTIME_NETWORK_ENGINE_NETTY** module: asynchronous apps built with `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; the same principles apply to `ByteBuf`/reference counting, backpressure, TLS, and `EmbeddedChannel` testing. Content prioritizes initialization and cleanup mechanics; deeper academic QA belongs to the next stage.

After this lesson, you should be able to:

1. List which resources were created at each startup step and determine **who owns closing responsibility**.
2. Distinguish failures occurring **before bind**, **during bind**, and **after bind succeeds**.
3. Write startup code with **`try/finally`** so rollback executes even if exceptions occur mid-step.
4. Clean up resources in order: **stop accepting connections → close Channels → settle child connections → stop executors/`EventLoopGroup`s**.
5. Handle asynchronous initialization without calling **`sync()/await()`** inside EventLoop callbacks, while deliberately testing fault-injection points.

## 1. What Is Partial Initialization and Why Is It Tricky?

**Partial initialization** occurs when at least one resource or startup step succeeded, yet the application failed to satisfy all conditions required to serve normally.

A Netty server typically follows this startup flow:

~~~mermaid
flowchart TD
    A[Load and validate config] --> B[Create boss EventLoopGroup]
    B --> C[Create worker EventLoopGroup]
    C --> D[Create executors and auxiliary resources]
    D --> E[Prepare ServerBootstrap and pipeline]
    E --> F{TCP bind succeeds?}
    F -- No --> R[Roll back created resources]
    F -- Yes --> G[Verify extra readiness or bind other ports]
    G --> H{All conditions met?}
    H -- No --> R
    H -- Yes --> I[Mark READY]
    I --> J[Serve and accept requests]
    J --> K[Controlled shutdown]
~~~

Failure events arrive from two directions:

- **Synchronous errors:** constructors throw exceptions, invalid config, unreadable certificate files, executor allocation failure, or an API fails immediately on call.
- **Asynchronous errors:** **`bootstrap.bind(...)`**, **`bootstrap.connect(...)`**, **`SslHandler.handshakeFuture()`**, or registration/write calls return a **Future** that fails later.

Wrapping **`bootstrap.bind()`** in `try/catch` without checking the Future can miss asynchronous failures. Handling only the Future listener while ignoring resources allocated **before** the Future appeared can still leak executors on early failure.

**Rule:** Every successfully allocated resource must immediately attach to an owner with a guaranteed cleanup path, even if the very next step throws an exception.

## 2. Which Resources Actually Need Cleanup?

| Resource | When Created? | Who Cleans Up? | Cleanup Action |
| --- | --- | --- | --- |
| **Boss EventLoopGroup** | Server created to accept TCP | Server manager | **`shutdownGracefully()`**, await termination per policy |
| **Worker EventLoopGroup** | Handles child Channel I/O | Server manager | Stop after served Channels have closed |
| **Business executor / `DefaultEventExecutorGroup`** | Offloads blocking or CPU-heavy handlers | Component that created the executor | Stop accepting work, drain/cancel tasks, shut down per policy |
| **Server Channel** | Bootstrap begins bind/listen | Owner of server socket | **`close()`**, monitor close **`ChannelFuture`** |
| **Accepted child Channels** | Server accepted TCP connections | Server / session per contract | Proactively close or drain during rollback/shutdown |
| **Client Channel** | Bootstrap connect; a Channel may exist even on failed connect | Client/session manager | Close Channel, cancel pending requests/timers |
| **`DatagramChannel`** | Bootstrap binds UDP | UDP endpoint owner | Close channel and clean up handlers |
| **`SslContext` and TLS state** | Preparing SSL context, creating `SslHandler` | TLS manager/creator | Release per provider/reference-count contract after active sessions stop |
| **Resolvers, schedulers, file handles, or auxiliary pools** | Created specifically at startup | Creating component unless ownership transferred | Call close/shutdown and handle pending work |
| **Reference-counted `ByteBuf`** | Created in codecs/handlers or queued to send | Handler/path owning the reference | **`release()`** balanced number of times; avoid double release |

**Not every resource belongs to the current startup unit.** For instance, if an `EventLoopGroup` is passed in from a shared parent manager, a child server failing to bind **must not shut down that shared group**. Before cleaning up, classify each resource:

- **Owned:** allocated by this startup unit; must be closed on rollback.
- **Borrowed/shared:** lifecycle managed elsewhere; only release local usage or deregister self.
- **Transferred:** ownership explicitly handed off; the recipient becomes responsible for closing.

This is why you must never blindly drop **`group.shutdownGracefully()`** into every error handler: you could accidentally kill unrelated services sharing that `EventLoopGroup`.

## 3. Tracking Startup State and Potential Failure Points

A safe mindset tracks **which resources have already been acquired**, rather than guessing from which step should come next.

| Failure Point | State Possibly Reached | What Must Be Reclaimed |
| --- | --- | --- |
| Config validation fails | No runtime resources created | No Netty groups to clean up |
| Worker group creation fails after boss created | Boss exists; worker may not | Shut down boss; shut down worker only if allocated |
| TLS/executor init fails | `EventLoopGroup`s exist | Release newly built resources and shut down owned groups |
| Bootstrap/handler config fails before bind | Groups and auxiliaries exist | Shut down groups, executors, and auxiliaries |
| **`bindFuture`** fails | Server Channel may be created/registered or already auto-closed | Close Channel if present; clean up auxiliaries and EventLoop groups |
| First TCP bind succeeds, second port bind fails | First TCP port is actively listening | Close **all** successfully bound Channels before shutdown |
| Startup binds cleanly yet health/readiness fails | Child connections may already be accepted | Stop accepting, close/drain child Channels, then shut down groups |
| One child Channel's TLS handshake fails | Overall server can stay healthy | Normally clean up **only that session**; roll back full server only if policy demands |
| App asked to stop while bind is pending | Bind Future not yet resolved | Handle STARTING/STOPPING race; close Channel if late bind succeeds |

Never equate **Channel active** with **service READY**. On a TCP server, a successful bind Future means the socket bound/listened per transport contract; it does not prove TLS, databases, codecs, downstreams, or all readiness gates are healthy.

### State Structure for Lifecycle Management

~~~text
NEW -> STARTING -> READY -> STOPPING -> STOPPED
         |           |
         +--> FAILED +--> FAILED/STOPPING

At all times:
  - Every acquired resource has a clear owner
  - STOPPING rejects new startup requests
  - Stale errors or late callbacks never revert state back to READY
  - cleanup can be invoked multiple times safely (idempotent)
~~~

If using asynchronous startup with concurrent start/stop triggers, serialize state transitions on **one lifecycle-coordination executor** or clear synchronization. A single boolean **`started`** flag is insufficient for races where bind finishes late right after stop was requested.

## 4. Rollback and Shutdown Order

For a TCP server with live connections, a sound cleanup order is:

1. **Withdraw READY / block new work.** Transition to stopping and remove the endpoint from readiness/discovery if applicable.
2. **Close listening Channels.** Stop accepting new connections on those sockets.
3. **Close or drain child Channels.** For in-flight requests, apply completion policies, deadlines, and cancellation for pending replies.
4. **Stop server-owned auxiliary executors/handlers.** Await or cancel remaining tasks; release buffers held by tasks.
5. **Shut down worker then boss `EventLoopGroup`** (or per actual dependency order), monitoring termination Futures.
6. **Report shutdown outcome clearly.** If termination exceeds timeout, log what stayed open rather than falsely claiming full cleanup.

~~~mermaid
flowchart LR
  A[Mark STOPPING] --> B[Close listening Channel]
  B --> C[Close/drain child Channels]
  C --> D[Stop handler executor]
  D --> E[Shut down worker group]
  E --> F[Shut down boss group]
  F --> G[Observe termination]
~~~

Order can adjust if the system uses custom protocol draining or shared executors. The core rule is **never shut down an executor that Channels still need to run `channelInactive`, `handlerRemoved`, or handshake/cleanup callbacks**. Likewise, avoid leaving a server socket accepting connections after workers have stopped.

### Safe Resource Cleanup When Cleanup Itself Throws

One cleanup failure must not skip remaining cleanup steps. For example, if closing the server Channel fails or times out, still attempt to shut down groups and record the error. Write a **`closeBestEffort`** helper with timeouts that aggregates or logs errors for lifecycle reporting.

**Critical thread note:** **`ChannelFuture.sync()/await()`** and **`shutdownFuture.syncUninterruptibly()`** block. Call them only on a **lifecycle coordination thread permitted to wait**, such as `main` in a demo. Never wait on Futures tied to an EventLoop inside **`channelRead`**, **`channelActive`**, bind Future listeners, or TLS handshake callbacks.

## 5. Java Example: TCP Server Cleaning Up on Mid-Startup Failure

This example uses **Netty 4.1.x** APIs with matching Netty dependencies on the classpath (for practice exercises, **`io.netty:netty-all`** on 4.1.x works). The server reads UTF-8 lines and replies **`echo:`**. It allocates 3 owned resource groups:

- **`bossGroup`** for accept.
- **`workerGroup`** for I/O.
- **`businessGroup`** (`DefaultEventExecutorGroup`) as a dedicated executor for the business handler.

Resource references start as **`null` before `try`** and are assigned only once their constructors return. Thus if any constructor or bind throws, **`finally` sees and cleans up everything allocated up to that point**. The server also tracks child Channels in a **`DefaultChannelGroup`** so they can be closed during post-bind rollback.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;
import io.netty.util.concurrent.GlobalEventExecutor;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PartialBootstrapCleanupServer {
    private static final long CLOSE_WAIT_MS = 5_000;

    static final class EchoHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println("Write failed: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable error) {
            System.err.println("Handler error: " + error);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = null;
        EventLoopGroup workerGroup = null;
        DefaultEventExecutorGroup businessGroup = null;
        Channel serverChannel = null;

        // Child group is only a tracking container; it does not create
        // an EventLoopGroup tied to the server's lifecycle.
        ChannelGroup children =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        AtomicBoolean stopping = new AtomicBoolean(false);

        try {
            bossGroup = new NioEventLoopGroup(1);
            workerGroup = new NioEventLoopGroup();
            businessGroup = new DefaultEventExecutorGroup(4);
            final DefaultEventExecutorGroup handlerExecutor = businessGroup;

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // May race with shutdown.
                        if (stopping.get()) {
                            child.close();
                            return;
                        }
                        children.add(child);
                        // If STOPPING occurred between these two steps,
                        // child is still closed even if the group snapshot
                        // was already taken prior to adding child.
                        if (stopping.get()) {
                            child.close();
                            return;
                        }
                        child.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(handlerExecutor, "business",
                                new EchoHandler());
                    }
                });

            // bind() can return a pending future or throw synchronously.
            ChannelFuture bindFuture =
                bootstrap.bind("127.0.0.1", 8080);

            // Capture Channel reference BEFORE awaiting future completion.
            // That way finally still handles bind failure cases.
            serverChannel = bindFuture.channel();

            // sync() only on main (thread allowed to wait), never in EventLoop.
            bindFuture.sync();
            System.out.println("READY on 127.0.0.1:8080");
            serverChannel.closeFuture().sync();
        } finally {
            // Rollback also executes if constructors, config, or bind fail.
            stopping.set(true);
            closeBestEffort(serverChannel);
            closeChildrenBestEffort(children);
            shutdownBestEffort(businessGroup, "business");
            shutdownBestEffort(workerGroup, "workers");
            shutdownBestEffort(bossGroup, "boss");
        }
    }

    private static void closeBestEffort(Channel channel) {
        if (channel == null) return;
        try {
            if (!channel.close().awaitUninterruptibly(CLOSE_WAIT_MS)) {
                System.err.println("Server Channel did not close before timeout");
            }
        } catch (RuntimeException error) {
            System.err.println("Failed closing Server Channel: " + error);
        }
    }

    private static void closeChildrenBestEffort(ChannelGroup children) {
        try {
            if (!children.close().awaitUninterruptibly(CLOSE_WAIT_MS)) {
                System.err.println("Some child Channels did not close in time");
            }
        } catch (RuntimeException error) {
            System.err.println("Failed closing all child Channels: " + error);
        }
    }

    private static void shutdownBestEffort(
            EventExecutorGroup group, String name) {
        if (group == null) return;
        try {
            // Quiet period = 0 so rollback doesn't wait for idle window;
            // timeoutGraceful = 5s; await up to 6s on main.
            boolean done = group.shutdownGracefully(
                0, 5, TimeUnit.SECONDS
            ).awaitUninterruptibly(6, TimeUnit.SECONDS);
            if (!done) {
                System.err.println(name + " did not terminate before timeout");
            }
        } catch (RuntimeException error) {
            System.err.println("Shutdown group " + name + ": " + error);
        }
    }
}
~~~

Run the server and use **`nc 127.0.0.1 8080`** (if netcat is installed), type a line like **`xin chao`**; expected reply is **`echo: xin chao`**. To observe a bind failure, intentionally hold port 8080 with another process and launch the server again.

**Analysis of key design decisions:**

1. **`try/finally` wraps group creation.** If **`workerGroup`** or **`businessGroup`** throws during construction, previously allocated groups still shut down.
2. **Channel captured immediately after `bind()`.** When **`bindFuture.sync()`** fails, **`finally`** can still close the returned Channel even if Netty already closed it; calling close multiple times is designed to be safe at the Channel layer.
3. **Close listening Channel first.** The server stops accepting new connections before closing accepted child Channels.
4. **`ChannelGroup`** tracks child Channels. When a Channel closes, Netty removes it from the group; during rollback, **`children.close()`** closes any Channels still remaining in the group.
5. **`stopping` flag prevents shutdown races.** If a Channel is accepted right as cleanup begins, **`initChannel`** checks the flag before and after adding to the group; late arrivals are closed rather than slipping past the group-close snapshot.
6. **Never stop handler executors before closing child Channels.** Handler lifecycle callbacks still have an executor to run on during closure.
7. **Cleanup uses timeouts and best effort.** If one step fails, code logs the error and proceeds with remaining steps, avoiding skipping full cleanup over one unexpected exception.
8. **Never block the EventLoop.** Waiting on bind, close, and shutdown occurs only on `main`. **`EchoHandler`** uses a write Future listener.

**Limitations:** This is an echo demo server without multi-condition readiness, TLS, authentication, protocol-level graceful draining, shutdown observability metrics, or app policies for in-flight requests. Check which resources are shared before bringing this pattern into a larger system: **shut down only groups created by the server component itself**.

## 6. Key Point: The Bind Future Can Complete After the API Call Returns

In Netty, **`bootstrap.bind(...)`** normally returns a **`ChannelFuture`** representing an asynchronous operation. The code below is insufficient to confirm the server started cleanly:

~~~java
// WRONG if concluding "READY" immediately after calling bind.
ChannelFuture bindFuture = bootstrap.bind(8080);
System.out.println("Server READY"); // bindFuture may still be pending.
~~~

At that instant, the Future may still be pending or already failed. Never assume the port is bound merely because **`bind(...)`** returned a Future object. Act on the Future's result:

~~~java
// Valid on the main thread of an initialization program:
ChannelFuture bindFuture = bootstrap.bind(8080);
Channel listeningChannel = bindFuture.channel();
try {
    bindFuture.sync();  // Rethrows the proper cause if bind failed.
    System.out.println("Bind succeeded");
} finally {
    listeningChannel.close().syncUninterruptibly();
}
~~~

This is a local Channel-lifecycle snippet; `EventLoopGroup`s and other resources must still be cleaned up in an outer **`finally`** as in Section 5. If **`bind()` throws synchronously before returning a Future**, the Channel variable remains unassigned while the outer `finally` still shuts down the groups.

### What If You Cannot Block the Coordinating Thread?

You can use **`bindFuture.addListener`** instead of **`sync`**. However, a Channel Future listener may run on an EventLoop. Thus **never perform blocking cleanup directly inside the listener**.

~~~java
// Integration sketch for a lifecycle manager; objects pre-created.
ChannelFuture bindFuture = bootstrap.bind(address);
Channel candidate = bindFuture.channel();

bindFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        candidate.close();  // Do not block inside the listener.
        // Report error and schedule rollback on lifecycle coordinator executor.
        lifecycleCoordinator.execute(() -> rollbackOnce(result.cause()));
    } else if (stopping.get()) {
        // Stop signal may have arrived before bind finished.
        candidate.close();
        lifecycleCoordinator.execute(() -> rollbackOnce(null));
    } else {
        lifecycleCoordinator.execute(() -> validateThenPublishReady(candidate));
    }
});
~~~

Names like **`address`**, **`lifecycleCoordinator`**, **`stopping`**, **`rollbackOnce`**, and **`validateThenPublishReady`** represent application-implemented components; this sketch focuses on event dispatch and is **not a runnable standalone class**. In a full lifecycle manager, final readiness checks and start/stop commands must serialize on the coordinator to avoid a race where **`STOPPING`** already happened yet a late callback publishes READY.

Operational prerequisite for the coordinator: it must remain alive long enough to execute rollback; if the coordinator itself already shut down and rejects tasks, provide a fallback path and clear error logging. Never drop resources because a rollback task could not be enqueued.

### Distinguishing Local Errors from Peer Outcomes

With **`Bootstrap.connect(...)`**, a failed connect Future means that connection attempt failed to establish. With **`writeAndFlush(...)`**, a write Future failure can happen after part of the data already reached the OS or peer. If a business request was transmitted, server execution state may be **unknown**. Channel cleanup does not turn a timeout into proof of business failure; use correlation IDs, idempotency, and protocol reconciliation.

## 7. Step One Succeeds, Step Two Fails: Multi-Port Rollback

A system might start an API port, an admin port, and a UDP endpoint. If the rule is **every endpoint must be ready before advertising READY**, binding the first port is only tentative success.

~~~java
// Snippet inside a try/finally wrapping all EventLoopGroups.
List<Channel> listeners = new ArrayList<>();
try {
    ChannelFuture api = bootstrap.bind(9000);
    listeners.add(api.channel());
    api.sync();

    ChannelFuture admin = bootstrap.bind(9001);
    listeners.add(admin.channel());
    admin.sync();

    // Publish READY only once all required endpoints succeed.
    System.out.println("READY: API + ADMIN");
} finally {
    // Roll back earlier bound endpoints if a later endpoint fails.
    for (Channel channel : listeners) {
        channel.close().syncUninterruptibly();
    }
}
~~~

This illustrates **multi-Channel lifecycle**, assuming **`bootstrap`**, **`List`**, **`ArrayList`**, and outer groups exist. In production, separate **initialization** from the **serving phase** so endpoints do not close right after marking READY; during normal runs, serving lasts until a stop request arrives. While the simple snippet uses `try/finally`, practical rules are:

- Track the reference **immediately after each `bind()` returns**, before awaiting completion.
- If the second bind fails, close both the first Channel and the second (if created).
- If multiple bind Futures run in parallel, await/observe all involved Futures, close endpoints that succeeded yet are no longer needed, and handle late completions.
- Never mark the whole service READY when only a subset of endpoints came up, unless an explicit **degraded mode** is designed.

For UDP, use **`Bootstrap` + `NioDatagramChannel`/`EpollDatagramChannel`/`KQueueDatagramChannel`** as appropriate, with the same rollback logic: record the Channel, check bind Future, close the endpoint, and shut down allocated `EventLoopGroup`s. A `DatagramChannel` has no separate set of TCP child Channels like a TCP server.

## 8. What If Initializing a Child Connection's Pipeline Fails?

A server can be READY and accepting valid clients while **`ChannelInitializer.initChannel`** for one specific connection throws an exception: missing codec component, invalid handler option, or failure creating session state.

You should not shut down the entire server for every such error. Normally:

1. Log the **child Channel** failure and close the affected Channel.
2. Release any objects allocated by session setup prior to the failure point.
3. Cancel timers, pending tasks, and listeners tied to that session.
4. Ensure any created `ByteBuf`s **not yet transferred to Netty ownership** are released.
5. If failure rates spike, transition the system to unhealthy or stop the server per **operational policy**, rather than letting one handler shut down a shared `EventLoopGroup`.

Netty catches exceptions inside **`ChannelInitializer`** and normally closes the Channel when pipeline initialization fails. Even so, Netty **knows nothing** about non-Netty resources your code created—such as file handles, custom timers, session repositories, or auxiliary connections. Those must be cleaned up at the session scope.

### Example Handler Owning a Timer

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class SessionTimeoutHandler extends ChannelInboundHandlerAdapter {
    private ScheduledFuture<?> timeout;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        timeout = ctx.executor().schedule(
            ctx::close, 10, TimeUnit.SECONDS);
        ctx.fireChannelActive();
    }

    private void cancelTimeout() {
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTimeout();  // Also handles removing the handler directly.
    }
}
~~~

The timer is scheduled on the context's executor, so the timeout callback runs on that executor too rather than spawning a new thread per connection. This example timer closes the connection 10 seconds after activation; to implement a **true idle timeout**, reschedule on activity or use **`IdleStateHandler`**. Calling **`cancelTimeout()`** from multiple callbacks safely cancels an active timer at most once, illustrating idempotent cleanup.

If a handler holds a **`retain()`ed `ByteBuf`**, it must **`release()`** its owned references across every completion, timeout, and Channel-close path. Never release buffers whose ownership has already been transferred downstream or outbound.

## 9. TLS, Shared Executors, and Ownership-Based Cleanup

### TLS Handshake Failures

**`SslHandler`** normally sits near the head of the pipeline, instantiated per Channel from **`SslContext`**. Socket **`channelActive`** does not guarantee TLS handshaking finished; the handshake exposes its own Future. If one client's handshake fails, policy usually closes **that client's Channel** and cleans up session state. Do not automatically roll back the entire TCP listener while other connections remain healthy.

If **building the shared `SslContext`** fails at startup because certificate files are missing or TLS config is invalid, the server should not bind or go READY. Roll back previously created `EventLoopGroup`s and executors.

**Note on `SslContext`:** Certain Netty native/OpenSSL implementations use **reference counting**. When the application owns such a context, release it per the API contract **after all Channels/`SslHandler`s using it have stopped**. Avoid releasing contexts managed by external libraries or shared with other servers.

### Shared Executors and Resource Pools

Two servers running in the same process may share a worker `EventLoopGroup` or business executor. If Server B fails startup, reclaim only the Channels and resources **owned by Server B**. Shutting down the shared executor would bring down Server A.

A simple ownership table prevents errors:

| Component | Owner | When Server B Startup Fails |
| --- | --- | --- |
| Server B listening Channel | Server B | Close |
| Server B child Channels | Server B / session | Close or drain per policy |
| Worker `EventLoopGroup` created by B | Server B | Shut down |
| `EventLoopGroup` shared from parent app | Application lifecycle manager | B **must not** shut down |
| B's dedicated business executor | Server B | Shut down |
| `SslContext` shared by A+B | TLS lifecycle manager | B only drops usage; manager decides when to release |

**Each resource closed once by its owner** is the design target. Cleanup functions may be invoked multiple times, yet must remain idempotent, never double-release `ByteBuf`s, and never publish READY once STOPPING has been entered.

## 10. Testing Partial Startup with Fault Injection

Testing only the **happy path** is insufficient. For cleanup, the highest value comes from intentionally injecting faults after each allocation milestone and verifying no resources remain alive:

| Fault Injection Scenario | How to Simulate | Expected Outcome |
| --- | --- | --- |
| Invalid config | Bad port, missing required params | No groups created; early failure reported |
| Error after boss creation | Throw test exception before worker creation | Boss shut down; no lingering threads keep process alive |
| Error after both groups created | Throw exception during business executor or TLS setup | All app-owned groups cleaned up |
| Occupied TCP port | Hold port 8080 with another socket/process before bind | Bind Future fails; listening Channel and groups closed |
| Occupied second admin port | Bind first port cleanly then force second port error | Closes already-bound first endpoint too |
| `initChannel` error | Handler constructor/`handlerAdded` throws controlled exception | Child Channel closed; session timers/buffers cleaned up |
| Stop while bind pending | Trigger stop before bind Future resolves | Late-succeeding Channel still closed; READY never published |
| Child accepted during shutdown | Connect clients continuously during stop | No newly accepted Channels escape group cleanup |
| Handler holding `ByteBuf` | Create payload and cancel session before sending | Reference count released cleanly; no leak or double release |
| Executor fails to terminate on time | Simulate task blocking longer than shutdown timeout | Logs incomplete shutdown clearly; does not falsely report clean stop |
| TLS handshake failure | Client sends bad handshake or invalid cert | Closes failing session; other listeners stay up per policy |

**At which test levels?**

- **Unit tests**: decouple lifecycle manager with fake factories to inject failures at each stage; assert cleanup ran on the right resources, right count, and right order.
- **`EmbeddedChannel`**: ideal for testing **`ChannelHandler`/`ChannelInitializer`**, timer cleanup, inbound/outbound, and `ByteBuf` ownership; cannot substitute for real port binds.
- **Integration tests**: use real TCP/UDP sockets to test bind failures, closing listening Channels, child Channels, TLS handshakes, and group termination.
- **Load/shutdown tests**: run with many active clients, in-flight requests, or buffered outbound writes; verify thread counts, Channel counts, and memory after shutdown.

When testing, do not merely assert **`shutdownGracefully()`** was called. The **termination Future** must complete as expected; if it times out or fails, the test must catch it.

## 11. Common Implementation Mistakes

| Mistake | Why Dangerous? | Fix |
| --- | --- | --- |
| Creating groups before `try/finally` | Exception between constructors skips cleanup | Move every acquisition inside `finally`-guarded scope using `null`-initialized variables |
| Shutting down only when bind succeeded | Failed bind leaks `EventLoopGroup`s | Clean up regardless of Future success or failure |
| Marking READY right after `bind()` | Future may still be pending or later steps unready | Mark READY only once all mandatory prerequisites pass |
| Stopping worker group before closing Channels | Handlers and close callbacks lose executor to finish | Stop accepts, close Channels, then shut down groups |
| Cleanup calls `sync()` inside Future listener | Listener may run on EventLoop causing block/deadlock | Use non-blocking Future chains or external lifecycle coordinator |
| One cleanup exception skips remaining resources | Leaks unrelated resources | Run each cleanup independently, aggregating/logging errors |
| Shutting down shared `EventLoopGroup` | Disrupts other services | Strictly separate owned vs. borrowed resources |
| Forgetting to close first bound port when second fails | Process remains listening on partial ports | Track created Channels in a list |
| Ignoring bind/stop races | Late callback flips server back to READY | Use STOPPING flag + state machine serialized on coordinator |
| Forgetting to cancel timers or release `ByteBuf` | Leaks tasks and off-heap memory | Clean up per session lifecycle and ownership |
| Waiting indefinitely on shutdown | Process exit hangs unpredictably | Use timeouts, observe non-terminated state, escalate cleanly |

## 12. Self-Assessment Questions and Practice Exercises

1. A server creates **`bossGroup`** cleanly then throws an exception creating **`workerGroup`**. Why must **`finally`** wrap the entire resource-creation block?
2. If **`bootstrap.bind(...)`** returns a Future yet **`bindFuture.sync()`** fails, when should **`serverChannel`** be assigned so cleanup can handle it?
3. Why must listening Channels close before shutting down `EventLoopGroup`s? How should existing child Channels be handled?
4. Server B uses a worker group shared from a parent app. Server B fails to bind. Which resources may B shut down itself, and which must remain managed by the parent app?
5. Both endpoints 9000 and 9001 are mandatory. Endpoint 9000 succeeds and 9001 fails. How should READY status and rollback behave?
6. A **`bindFuture.addListener`** callback receives a failure. Why shouldn't you call **`group.shutdownGracefully().syncUninterruptibly()`** directly inside that listener?
7. How do you prevent races when a child Channel is accepted right as the server begins shutting down?
8. A handler creates a timer and is removed before the connection closes. Which callback must cancel the timer to avoid retaining unnecessary state?
9. When one client's **`SslHandler.handshakeFuture()`** fails, why do you normally close only that session rather than shutting down the whole server?
10. Design a test that intentionally throws an exception after each allocation step and inspects shutdown Futures to verify zero leaked threads, Channels, or `ByteBuf`s.

**Remember:** Partial initialization still imposes full cleanup responsibility. Identify **each resource's owner**, record resources immediately upon successful acquisition, evaluate asynchronous results via **Futures**, roll back acquired resources in dependency order, and keep cleanup **idempotent, time-bounded, and non-blocking on EventLoops**. A service should advertise READY only once every mandatory prerequisite succeeds; if startup fails, leave zero orphaned listening sockets, child Channels, `EventLoopGroup`s, timers, or `ByteBuf`s.
