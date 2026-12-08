# channelRegistered and channelUnregistered

> **Chapter:** Channel and Lifecycle  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, using EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding EventLoop blocking.

In Netty, a `Channel` being **registered with an EventLoop** is different from a TCP connection being established or a socket being closed. The two callbacks `channelRegistered(ChannelHandlerContext)` and `channelUnregistered(ChannelHandlerContext)` mark **changes in the relationship between the Channel and the EventLoop**. Confusing them with `channelActive` and `channelInactive` can cause an application to send data before the connection is ready, release resources too early, or miss canceling tasks tied to a single registration.

This lesson focuses specifically on these two registration/deregistration callbacks. The examples apply to Netty 4.2 with Java NIO, while also explaining equivalent meanings across other TCP/UDP transports.

## 1. Learning Objectives

After this lesson, you can:

1. State precisely the conditions that trigger `channelRegistered` and `channelUnregistered`.
2. Distinguish the states `isRegistered()`, `isActive()`, and `isOpen()`.
3. Read the lifecycle progression of a TCP client, TCP server listener, accepted child Channel, and UDP Channel.
4. Forward both inbound events using `ctx.fireChannelRegistered()` and `ctx.fireChannelUnregistered()`.
5. Distinguish `register`, `deregister`, `close`, `disconnect`, and `EventLoopGroup` shutdown; understand the meaning of `ChannelFuture`.
6. Place initialization, monitoring, cleanup, and error-handling work in the appropriate callbacks, avoiding EventLoop blocking or corrupting `ByteBuf` reference counting.
7. Write tests with `EmbeddedChannel` to verify both events and the minimal lifecycle order.

## 2. What Do the Two Callbacks Actually Report?

`ChannelInboundHandler` defines:

~~~java
void channelRegistered(ChannelHandlerContext ctx) throws Exception;
void channelUnregistered(ChannelHandlerContext ctx) throws Exception;
~~~

| Callback | Exact meaning | What is **not** guaranteed |
| --- | --- | --- |
| `channelRegistered(ctx)` | The Channel has registered with an `EventLoop` and can have appropriate I/O/tasks managed by that EventLoop. | TCP has connected, listener has bound, TLS handshake finished, or ready to handle requests. |
| `channelUnregistered(ctx)` | The Channel has been deregistered from the `EventLoop`. | The socket is definitely closed, all ByteBufs are released, the app flushed all data, or the group has shut down. |

Netty invokes these callbacks along the **inbound event path** of the `ChannelPipeline`. `ChannelHandlerContext` provides `ctx.channel()` to retrieve the Channel, `ctx.executor()` to retrieve the context's executor, and `fire...` methods to forward events.

~~~mermaid
flowchart LR
    A["Channel created"] --> B["Registered onto EventLoop"]
    B --> C["channelRegistered"]
    C --> D["Can bind/connect and perform I/O"]
    D --> E["Deregistered from EventLoop"]
    E --> F["channelUnregistered"]
    F -. "May re-register if Channel/transport allows" .-> B
~~~

The diagram presents the **registration lifecycle**. During normal connection closing, `channelInactive` may appear before `channelUnregistered`. However, you should not assume every Channel or error path traverses a fixed sequence of callbacks.

## 3. isRegistered, isActive, and isOpen Are Three Different States

Three methods on `Channel` answer three independent questions:

- `isRegistered()`: Is the Channel **currently registered** with an EventLoop?
- `isActive()`: Is the Channel **active** according to its transport? For example, a TCP client is usually active once connected; a TCP listener/UDP socket is usually active after binding.
- `isOpen()`: Is the Channel still **open** and capable of future operation? This is not a flag confirming the connection is ready.

| Common scenario | `isOpen()` | `isRegistered()` | `isActive()` |
| --- | --- | --- | --- |
| Newly created TCP socket, unregistered/unconnected | `true` | `false` | `false` |
| TCP client registered with EventLoop, not yet connected | `true` | `true` | `false` |
| TCP client connected and still registered | `true` | `true` | `true` |
| TCP listener bound and still registered | `true` | `true` | `true` |
| Active Channel **deregistered** separately, transport allows keeping socket open | Possibly `true` | `false` | Possibly `true` |
| Channel fully closed and deregistration finished | `false` | `false` | `false` |

The rows show **typical state snapshots**, not every valid combination. For instance, during asynchronous closing, intermediate states may briefly appear; native transports or local Channels may also have active rules different from TCP.

**Important example:** A TCP client can receive `channelRegistered` once Netty has assigned the socket to an EventLoop while the `connect(...)` call has not yet completed. Sending an application request directly inside this callback can lead to `NotYetConnectedException`, delayed writes, or errors depending on the execution path. Wait for `channelActive`, a successful `Bootstrap.connect(...)` future, and—if using TLS—the handshake result before sending data requiring security.

## 4. Common Lifecycle Sequences

### Successful TCP Client Connection and Normal Close

~~~text
Create Channel and pipeline
    |
    v
handlerAdded(...)                 (handler added to pipeline)
    |
    v
channelRegistered(...)           (registered with EventLoop)
    |
    v
channelActive(...)               (TCP connect succeeded)
    |
    v
channelRead(...) / write(...)    (data transfer)
    |
    v
channelInactive(...)             (connection no longer active)
    |
    v
channelUnregistered(...)         (no longer registered with EventLoop)
    |
    v
handlerRemoved(...)              (if handler is removed from pipeline)
~~~

This is a **common illustrative sequence**. `handlerAdded`/`handlerRemoved` describe the **handler's lifecycle in the pipeline**, not the socket's lifecycle. A handler can be added after a Channel is already active or removed while the Channel is still running; its callbacks do not necessarily appear at every point in the diagram.

### Failed TCP Connection

When Netty registers a socket with an EventLoop and the `connect` operation fails, `channelRegistered` **may have already fired** even though `channelActive` never occurs. Depending on the error path, the Channel may close and emit `channelUnregistered` and a related `exceptionCaught`. Do not require the application to count a matching `channelActive/channelInactive` pair before allowing cleanup of a registration.

### TCP Server: Parent and Child Have Separate Lifecycles

~~~mermaid
flowchart TB
    SB["ServerBootstrap"] --> P["Parent listener<br/>NioServerSocketChannel"]
    P --> PR["parent: channelRegistered"]
    PR --> PA["parent: channelActive after bind"]
    PA --> AC["accept connections"]
    AC --> CH["Child TCP Channel"]
    CH --> CR["child: channelRegistered"]
    CR --> CA["child: channelActive"]
    CA --> CI["child: channelInactive on connection close"]
    CI --> CU["child: channelUnregistered"]
    PA --> PI["parent: channelInactive when listener closes"]
    PI --> PU["parent: channelUnregistered"]
~~~

The parent listener is normally registered with the **boss EventLoopGroup**, whereas accepted child Channels are registered with the **worker EventLoopGroup**. A `channelUnregistered` event on one child **does not mean** the listener or other children have stopped operating.

### UDP Channel

UDP has no TCP handshake and no child Channel per datagram. `NioDatagramChannel` can be registered with an EventLoop before binding; after binding it is typically active and then receives multiple `DatagramPacket` instances over the same Channel. A peer stopping UDP transmissions **does not** automatically trigger `channelUnregistered`. Deregistration pertains to the UDP Channel and EventLoop, not to a logical peer timing out.

## 5. Registration Does Not Mean Connection: Bootstrap.register()

`Bootstrap.register()` is the most direct illustration. It creates and **registers** a Channel according to the Bootstrap configuration, yet **does not connect** to any server.

Netty 4.2, Java 17 example:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.nio.NioSocketChannel;

public final class RegistrationOnlyDemo {
    static final class TraceHandler extends ChannelInboundHandlerAdapter {
        private void log(String name, ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            System.out.printf(
                "%s: id=%s, open=%s, registered=%s, active=%s, inExecutor=%s%n",
                name,
                ch.id().asShortText(),
                ch.isOpen(),
                ch.isRegistered(),
                ch.isActive(),
                ctx.executor().inEventLoop()
            );
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            log("channelRegistered", ctx);
            ctx.fireChannelRegistered(); // Forward inbound event.
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            log("channelActive", ctx);
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            log("channelInactive", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            log("channelUnregistered", ctx);
            ctx.fireChannelUnregistered(); // Do not swallow the event.
        }
    }

    public static void main(String[] args) {
        EventLoopGroup group = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new TraceHandler());

            // Wait on main thread, not inside a handler/EventLoop.
            ChannelFuture registered = client.register().syncUninterruptibly();
            Channel ch = registered.channel();

            System.out.println("Registered: " + ch.isRegistered());
            System.out.println("Connected: " + ch.isActive());

            // connect(...) was never called; Channel is still inactive.
            ch.close().syncUninterruptibly();
        } finally {
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Expected observations: `channelRegistered` occurs, `isRegistered()==true` inside the callback; `channelActive` does not occur because the example **never connects**. Upon closing the Channel, `channelUnregistered` is emitted with `isRegistered()==false`. A Channel that was never active does not need to emit `channelInactive` like a previously active TCP connection.

This is an example of the **registration lifecycle**, not a complete TCP client; no running server or open network port is needed. For a real client, call `Bootstrap.connect(host, port)` and use `ChannelFuture` to learn the connect result.

## 6. Propagating Events Properly in ChannelPipeline

Both events belong to the **inbound direction**, propagating from head to tail of the pipeline. When overriding `ChannelInboundHandlerAdapter`, unless there is an intentional reason to block, forward them:

~~~java
final class RegistrationObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRegistered(ChannelHandlerContext ctx) throws Exception {
        System.out.println("registered: " + ctx.channel().id());
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelUnregistered(ChannelHandlerContext ctx) throws Exception {
        System.out.println("unregistered: " + ctx.channel().id());
        ctx.fireChannelUnregistered();
    }
}
~~~

Suppose the pipeline has three inbound handlers:

~~~text
HEAD → [A: metrics] → [B: authentication] → [C: business] → TAIL

channelRegistered:   HEAD → A → B → C → TAIL
channelUnregistered: HEAD → A → B → C → TAIL
~~~

If A overrides `channelRegistered` and forgets `ctx.fireChannelRegistered()`, B and C will not receive that event. This can cause missing initialization steps, inaccurate metrics, or background tasks not getting properly flagged.

`ChannelInboundHandlerAdapter` **forwards** `channelRegistered` and `channelUnregistered` by default; override only when you actually have additional logic. Do not call both `super.channelRegistered(ctx)` **and** `ctx.fireChannelRegistered()`, because the default adapter already calls fire: doing so can emit **duplicate** events to downstream handlers.

**Do not call `ctx.pipeline().fireChannelRegistered()` from the middle of a handler** for normal forwarding. Calling at the pipeline level starts from the head and risks running handler A again, creating loops or counting events multiple times. Use `ctx.fireChannelRegistered()` to continue from the current context. The same rule applies to `channelUnregistered`.

### Difference Between Events and Outbound Operations

| API | Direction / effect | Notes |
| --- | --- | --- |
| `ctx.fireChannelRegistered()` | Continues the **inbound** registration event to downstream handlers. | Call while handling `channelRegistered` to inform downstream handlers. |
| `ctx.fireChannelUnregistered()` | Continues the **inbound** deregistration event. | Does not deregister the Channel; only **propagates the event**. |
| `channel.deregister()` or `ctx.deregister()` | Requests deregistering the Channel from its EventLoop via the **outbound path**. | Returns a `ChannelFuture`; a different operation from firing an event. |
| `channel.close()` or `ctx.close()` | Requests closing the Channel. | Once closed, the Channel cannot be reused; typically leads to deregistration. |
| `EventLoopGroup.shutdownGracefully()` | Requests stopping **the entire group**. | Affects multiple Channels and tasks; not an operation to close a single client. |

## 7. Deregister Differs from Close and Disconnect

`Channel.deregister()` requests removing the association between the Channel and its current EventLoop. `Channel.close()` requests closing the Channel. `Channel.disconnect()` only makes sense for transports supporting separate disconnection; on some transports, disconnect may be equivalent to close.

~~~java
// Example observing the asynchronous operation:
channel.deregister().addListener(future -> {
    if (future.isSuccess()) {
        System.out.println(
            "Deregistered, registered=" + future.channel().isRegistered());
    } else {
        System.err.println("Deregister error: " + future.cause());
    }
});
~~~

A Channel **can remain open or active** after deregistering on transports that permit it. In Netty 4.2, when a Channel is deregistered and then validly re-registered, `channelRegistered` can occur **multiple times** for the same Channel, while `channelActive` does not necessarily re-fire if the Channel was already active. Therefore:

- Do not use the count of `channelRegistered` events as the **number of new TCP connections**.
- Do not rely on `channelUnregistered` to conclude that a peer left the network.
- Do not use `deregister()` as a normal backpressure mechanism. Use `AUTO_READ`, `ctx.read()`, or a pending-work limit policy if you need to pause receiving data.
- Do not re-register a Channel onto another EventLoop in application code unless you have verified transport support for switching, task ordering, and thread-safety rules.

To know when a Channel is **truly closed**, monitor `closeFuture()`; to know whether a deregister operation succeeded, monitor the future from `deregister()`. The two futures reflect **two different contracts**.

## 8. What Should Be Done in channelRegistered?

`channelRegistered` is a reasonable place for work that **depends on the existence of an EventLoop registration**, such as:

1. Recording metrics of registered Channels, logging ID and transport.
2. Creating or activating a **registration-scoped** monitoring task that can be canceled on `channelUnregistered`.
3. Setting up state tracking EventLoop/Channel registration, if that state can be re-initialized or reset upon re-registration.
4. Forwarding the event so other handlers observe the same lifecycle change.

Tasks that **should not automatically start just because it is registered**:

- Sending business TCP requests when the connection is not yet active.
- Writing data requiring TLS while the handshake is incomplete.
- Marking a client authenticated, subscribing to topics, or joining a cluster before protocol negotiation completes.
- Executing JDBC, blocking HTTP, reading large files, `Thread.sleep`, or waiting on `ChannelFuture.sync()` inside the callback.

For operations requiring a real connection, use `channelActive` or the corresponding connect future. For TLS, use `SslHandshakeCompletionEvent`/`SslHandler.handshakeFuture()` and verify success before sending sensitive data.

### Task Tied to a Single Registration

Example of a handler that runs periodic monitoring **only while the Channel is registered**, canceling cleanly on deregistration:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

final class RegistrationHeartbeat extends ChannelInboundHandlerAdapter {
    // This handler must be instantiated per Channel.
    private ScheduledFuture<?> observationTask;

    @Override
    public void channelRegistered(ChannelHandlerContext ctx) {
        cancelTask();
        observationTask = ctx.executor().scheduleAtFixedRate(() -> {
            if (ctx.channel().isRegistered()) {
                System.out.println("Watching " + ctx.channel().id());
            }
        }, 5, 5, TimeUnit.SECONDS);
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelUnregistered(ChannelHandlerContext ctx) {
        cancelTask();
        ctx.fireChannelUnregistered();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTask();
    }

    private void cancelTask() {
        if (observationTask != null) {
            observationTask.cancel(false);
            observationTask = null;
        }
    }
}
~~~

This is an **illustration of scheduled task lifecycle management**, not a real TCP heartbeat. A protocol-level heartbeat should only run when the connection is active and, if required, TLS has completed its handshake. In large applications, avoid scheduling a periodic logging task per Channel when connection counts are very high; consider metrics aggregators and control scheduling overhead.

The handler above keeps state in a field, so **do not** add the same instance to multiple Channels. If you want to use `@Sharable`, per-connection state must be moved to `Channel.attr(AttributeKey)` or an equivalent safe structure.

## 9. What Should Be Done in channelUnregistered?

This is the proper point to **terminate all work valid only while registered**:

- Cancel `ScheduledFuture` instances, polling/retry tasks, and subscriptions tied to that registration.
- Stop collecting I/O info for the old registration; update metrics/tracing.
- Reset state so a subsequent registration (if the transport permits) does not use stale state.
- Forward the event with `ctx.fireChannelUnregistered()` so downstream handlers can also clean up their work.

Do not assume you can always write a final response inside this callback; the Channel is no longer bound to the EventLoop as before, and I/O operations may no longer be scheduled normally. If the application needs to flush a reply, do so while the Channel is still active and prior to close/deregister under a designed **drain procedure**.

### Which Callback Should Cleanup Go Into?

| Work needed | Appropriate callback/future | Why |
| --- | --- | --- |
| Initialize state depending on **one registration** | `channelRegistered` | Does not require TCP connect yet. |
| Initialize business tasks needing a TCP connection | `channelActive`, successful connect future | Only now can the Channel be used for that protocol. |
| Start exchanging data requiring TLS | `SslHandshakeCompletionEvent` / successful handshake future | TCP active is not enough to guarantee TLS is ready. |
| Release state when connection is **no longer active** | `channelInactive` | Reflects connection/transport state change. |
| Cancel tasks meaningful only while **registered** | `channelUnregistered` | Allows clean re-registration without leaving old tasks running. |
| Clean up state tied to a removed **handler instance** | `handlerRemoved` | A handler can be removed while the Channel remains active. |
| Confirm socket closing completed | `Channel.closeFuture()` | This is the future dedicated to closing the Channel. |
| Stop shared threads/event loops | Owner calls `EventLoopGroup.shutdownGracefully()` | Prevents a single handler from shutting down a group serving other Channels. |

Error paths may not traverse all callbacks like the success path. Resource cleanup must be **idempotent**: calling cancel multiple times remains safe; never release the same `ByteBuf` twice. If a resource might be freed across `channelInactive`, `channelUnregistered`, and `handlerRemoved`, use one unified cleanup method guarded by state.

## 10. How Does ChannelInitializer Relate?

`ChannelInitializer<C>` is typically used in `Bootstrap.handler(...)` or `ServerBootstrap.childHandler(...)` to add codecs, TLS handlers, and business handlers for a new Channel. It has special logic to install the pipeline right at registration time, and normally **removes itself from the pipeline after initialization**.

~~~java
// Illustrating installing dedicated handlers for each accepted TCP Channel.
new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("lifecycle", new RegistrationHeartbeat())
            .addLast("business", new BusinessHandler());
    }
}
~~~

`BusinessHandler` here is an application-written class. `ChannelInitializer` may already have been removed from the pipeline after finishing handler setup, so do not use the initializer's `handlerRemoved` event to infer that the Channel closed or deregistered. Handlers installed in time will receive the appropriate lifecycle events as the Channel is registered and operates.

When you need to observe both listener and children on a TCP server, place appropriate handlers in **both positions**:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LifecycleTrace("parent-listener"))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LifecycleTrace("accepted-child"));
        }
    });
~~~

`bossGroup`, `workerGroup`, and `LifecycleTrace` must be created by the application; this snippet shows handler placement in the bootstrap. If you only put a handler in `childHandler`, you will **not** observe parent listener callbacks. If you only use `handler`, you will miss callbacks specific to accepted child Channels.

## 11. EventLoop-Scoped Events, Thread Safety, and Backpressure

Most Netty handlers run on the Channel's EventLoop. When `channelRegistered`/`channelUnregistered` are dispatched through the pipeline, handlers should execute briefly and return quickly so the EventLoop can serve other Channels. For handlers added with a separate `EventExecutorGroup`, `ctx.executor()` may **differ** from `ctx.channel().eventLoop()`, so choose the executor according to the state being protected.

~~~java
@Override
public void channelRegistered(ChannelHandlerContext ctx) {
    System.out.println("Callback in executor = " + ctx.executor().inEventLoop());
    ctx.fireChannelRegistered();
}
~~~

Do not use this callback for heavy CPU work, loading certificates with blocking I/O, or reading configuration synchronously from a database. Prepare configuration before creating Channels or offload bounded work to a dedicated executor, then reply back to the context when needed. Tasks submitted right as a Channel is deregistering/shutting down may be rejected; handle lifecycle changes instead of assuming tasks will always run.

**Backpressure does not mean deregister.** To reduce inbound reads when the outbound buffer fills up, the application can use `Channel.config().setAutoRead(false)`, `ctx.read()`, and `channelWritabilityChanged` appropriately. Using `deregister` to pause receiving data alters lifecycle, task scheduling, and transport handling, leading to hard-to-recover failures.

**Reference counting is also independent of registration.** `ByteBuf` is owned along the pipeline path; if a handler forwarded a buffer it must not release it again, if it consumed it directly it releases per contract, and if handing off to an async task it copies/retains and releases at the right time. `channelUnregistered` **does not** by itself prove all application-held buffers have been released.

## 12. Testing with EmbeddedChannel

`EmbeddedChannel` lets you verify lifecycle callbacks in memory. The constructor accepting a `register` parameter allows **not registering immediately**, then calling `register()` manually to observe the exact moment `channelRegistered` fires.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.ArrayList;
import java.util.List;

public final class RegistrationLifecycleTest {
    static final class Collector extends ChannelInboundHandlerAdapter {
        private final List<String> events;

        Collector(List<String> events) {
            this.events = events;
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            events.add("registered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            events.add("unregistered");
            ctx.fireChannelUnregistered();
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> events = new ArrayList<>();
        // register=false, hasDisconnect=false.
        EmbeddedChannel ch = new EmbeddedChannel(
            false, false, new Collector(events));

        if (ch.isRegistered()) {
            throw new AssertionError("Not yet registered");
        }

        try {
            ch.register(); // Explicitly trigger the registration process.
            ch.runPendingTasks();
            if (!ch.isRegistered()) {
                throw new AssertionError("Registration failed");
            }
            if (!events.contains("registered")) {
                throw new AssertionError("Did not see channelRegistered");
            }
        } finally {
            // Close Channel and release messages remaining in test.
            ch.finishAndReleaseAll();
            ch.runPendingTasks();
        }

        int first = events.indexOf("registered");
        int last = events.indexOf("unregistered");
        if (first < 0 || last <= first) {
            throw new AssertionError("Invalid lifecycle: " + events);
        }
        if (ch.isRegistered()) {
            throw new AssertionError("Channel still registered");
        }
        System.out.println(events);
    }
}
~~~

The test verifies **important and stable** conditions: unregistered before `register()`; `channelRegistered` present after registration; once closed, `channelUnregistered` follows afterward. It does not need to assume the number of `channelActive` events or the presence of TCP messages. Use `finishAndReleaseAll()` so no test `ByteBuf` messages remain in inbound/outbound queues.

**Limitation:** `EmbeddedChannel` simulates the pipeline and EventLoop in memory and **does not test** real Java NIO Selectors, epoll/kqueue/io_uring, TCP handshakes, TLS handshakes, or kernel errors. For integration tests, bind/connect real sockets and check callbacks on both listener and children, while also checking close/deregister futures.

### Additional Test Cases to Add

1. Two consecutive inbound handlers: each logs `registered/unregistered`; verify events forward to both.
2. Intentionally omit `ctx.fireChannelRegistered()` in the first handler: prove the next handler receives no event; then fix and rerun.
3. Initialize an unconnected Channel with `Bootstrap.register()`: verify it is registered but not yet active.
4. Close one child TCP Channel: listener stays registered and other children are unaffected.
5. Register/deregister per API/transport support: measure callbacks and verify registration-scoped resources cancel properly; do not require `channelActive` to fire again.
6. Cancel a scheduled task on `channelUnregistered` and confirm it does not continue producing background work.

## 13. Common Troubleshooting Table

| Symptom | Possible cause | Investigation / fix |
| --- | --- | --- |
| `channelRegistered` logs appear yet client cannot send requests | Channel is registered but TCP is not active yet, or TLS handshake has not run. | Track `channelActive`, connect future, and TLS handshake future. |
| Last handler does not receive `channelRegistered` | Upstream handler did not forward `ctx.fireChannelRegistered()`. | Check pipeline ordering, inbound handler overrides, and fire calls. |
| A single registration is counted multiple times | Called both `super.channelRegistered(ctx)` and `ctx.fireChannelRegistered()`, or re-fired from `pipeline`. | Forward only **once** from the handling context. |
| Counters increase when a Channel deregisters/re-registers | Counting registrations as new TCP connections. | Track Channel ID and state transitions; separate registration counts from active connections. |
| Stopping one client breaks many clients | Handler shut down the shared `EventLoopGroup`. | Close only the client's Channel; only the application-level owner shuts down the group. |
| Task leaks after Channel is no longer registered | `ScheduledFuture` was not canceled in `channelUnregistered`/`handlerRemoved`. | Scope tasks to registration and use idempotent cleanup. |
| `RejectedExecutionException` after closing group | Tasks still submitted after shutdown or code tries re-registering on a stopped group. | Stop task sources before shutdown, track lifecycle, and use a live group. |
| `channelUnregistered` fires while socket stays open | `deregister` ran independently of `close` or transport keeps Channel open. | Check `isOpen`, `isActive`, and `closeFuture` before concluding the connection ended. |
| Running TCP business logic directly inside `channelRegistered` fails | No TCP connection yet, or state/codec/TLS is not ready. | Move to `channelActive` or after TLS handshake. |
| `IllegalReferenceCountException` during cleanup | Releasing the same `ByteBuf` across multiple callbacks or tasks. | Define ownership, use an idempotent cleanup flag, and test for leaks. |
| Handler removed yet `channelUnregistered` not seen | Removing a handler from a pipeline is a **handler** lifecycle event; Channel remains registered. | Clean up handler state in `handlerRemoved` and track registration separately. |
| `EmbeddedChannel` test callback order differs slightly from real socket | Transport or registration/close timing differs; callbacks do not cover identical conditions. | Assert only published invariants and add integration tests on the target transport. |

## 14. Practical Application Scenarios

**Scenario A — TCP client pool:** A pool has many Channels registered onto a shared `EventLoopGroup`. When a client Channel closes, its `channelUnregistered` callback helps cancel registration-scoped tasks, but must never shut down the whole group. The pool can open a new Channel for reconnection; that is a **different Channel** with its own ID/lifecycle.

**Scenario B — TCP proxy with TLS:** A Channel can be registered before becoming active, and active before the TLS handshake succeeds. Only add the Channel to the **security-ready** backend list after the handshake finishes; use `channelUnregistered` to stop registration-monitoring tasks and `channelInactive` to clean up connection state.

**Scenario C — UDP telemetry:** A bound and active UDP socket may receive no datagrams for minutes; that does not mean it needs to be deregistered. Monitor idleness and queue limits with application logic. On shutdown, close the socket, await futures, and shut down groups according to ownership.

**Scenario D — Re-deploying a listener:** You can close a listening Channel while accepted child Channels continue serving connections on the worker group. The listener's `channelUnregistered` **does not** mean all children are done; the application must track and drain them separately.

**Scenario E — Moving a Channel between EventLoops:** A specialized system wants to deregister and re-register a Channel onto a different executor. Before trying, verify the transport itself supports it and understand that `channelRegistered` may fire again while `channelActive` may not. Handle state, scheduled tasks, and ownership; never use this merely to pause reading.

## 15. Exercises and Self-Check Questions

**Practice Exercises:**

1. Run `RegistrationOnlyDemo`, write down the log sequence, and explain why `channelActive` does not appear despite `channelRegistered` firing.
2. Write a `ChannelInboundHandlerAdapter` printing ID, `isRegistered`, `isActive`, `isOpen` across all four callbacks `channelRegistered`, `channelActive`, `channelInactive`, `channelUnregistered`. Test a successful TCP client connection, a connect failure, and an active close.
3. Add the same trace handler style to `ServerBootstrap.handler(...)` and `childHandler(...)`; demonstrate that closing child A does not affect the parent listener or child B.
4. Add `RegistrationHeartbeat` and verify the scheduled task cancels after `channelUnregistered`; test removing the handler while the Channel stays active and confirm `handlerRemoved` cleans up independently.
5. Use `EmbeddedChannel` to build a chain of two handlers. Try omitting the forward in the first handler, then fix it; explain why the final handler receives or misses the event.
6. Design a drain plan when stopping a TCP/TLS service: distinguish when to stop accepting requests, flush outbound, close Channels, deregister, and shut down EventLoopGroups.

**Quick Check Questions:**

1. **Does `channelRegistered` guarantee TCP is connected?** No; it only reports that the Channel registered with an EventLoop.
2. **Does `channelUnregistered` mean the socket is closed?** No; standalone deregistration can happen while the socket stays open.
3. **Is `channelUnregistered` an inbound or outbound event?** The callback is **inbound**; the `deregister()` request operation travels along the **outbound** path.
4. **Why use `ctx.fireChannelRegistered()` instead of `pipeline.fireChannelRegistered()` inside a handler?** Because it continues from the current context rather than restarting from the beginning of the pipeline.
5. **Why is calling both `super.channelUnregistered(ctx)` and `ctx.fireChannelUnregistered()` wrong?** The default adapter already forwards; calling it again creates duplicate events.
6. **Can a Channel receive `channelRegistered` multiple times?** Yes, if it is deregistered and re-registered as permitted by the transport.
7. **Does re-registering a Channel force `channelActive` to fire again?** No; registration and active are two separate states.
8. **When should requests start after TLS?** After the connection is active **and** the TLS handshake succeeds.
9. **Does an accepted child Channel becoming unregistered stop the boss group?** No; EventLoopGroups are shared resources with separate owners.
10. **What does `EmbeddedChannel` prove?** Pipeline lifecycle and propagation in memory; it does not replace testing real sockets and kernel behavior.

**Completion Criteria:** You explain both callbacks accurately without confusing them with connect/close, read all three Channel states, distinguish listeners from accepted children, write handlers that forward events once, manage registration-scoped tasks, and demonstrate the progression with `EmbeddedChannel`.

## 16. Official References

- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html): definitions of `channelRegistered` and `channelUnregistered`.
- [Netty 4.2 — `ChannelInboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandlerAdapter.html): default callbacks and event-forwarding rules.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): `isRegistered`, `isOpen`, `isActive`, `deregister`, and `closeFuture`.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html) and [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): event propagation direction and handler lifecycle.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html): timing of installing handlers into the pipeline.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): in-memory testing of Channel registration and closing.
- [Netty 4.2 — `AbstractChannel` source](https://netty.io/4.2/xref/io/netty/channel/AbstractChannel.html): execution logic for registration, deregistration, and emitting lifecycle events.

> **Key Takeaway:** `channelRegistered`/`channelUnregistered` describe **EventLoop registration**, whereas `channelActive`/`channelInactive` describe **active status**. Each callback has a distinct responsibility; accurate event forwarding and clear ownership separation are key to keeping Netty clients/servers stable during reconnect, scaling, and shutdown.
