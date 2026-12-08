# channelActive and channelInactive

> **Chapter: Channel and Lifecycle**  
> Lesson in the `RUNTIME_NETWORK_ENGINE_NETTY` module. The goal is to accurately understand the two lifecycle events `channelActive` and `channelInactive`, how they appear on TCP clients/servers, how to manage per-connection resources, and their relationship with `EventLoop`, `ChannelPipeline`, TLS, `ByteBuf`, backpressure, and `EmbeddedChannel` testing.

## 1. What Problems Do the Two Callbacks Solve?

In a Netty TCP server, each accepted connection typically has its own `SocketChannel` and `ChannelPipeline`. Connections do not last forever: they can be newly opened, exchanging data, encountering errors, closed locally, or disconnected by the peer.

`ChannelInboundHandler` provides two important callbacks for the application to react to those state transitions:

- **`channelActive(ChannelHandlerContext ctx)`:** Netty notifies that the `Channel` **has transitioned to the active state**. For a standard TCP client/server socket, this is when the TCP connection is live for I/O communication.
- **`channelInactive(ChannelHandlerContext ctx)`:** Netty notifies that the `Channel` **has transitioned to the inactive state**. For a standard TCP socket, that connection is no longer active as before; the application must clean up state and stop processing on that channel.

These are **Channel lifecycle** events, not "user logged in" or "protocol completed security handshake" events.

Device gateway example:

1. When a child TCP Channel becomes active, the application records a new connection and starts tracking uptime.
2. The client sends binary frames. Decoders and business handlers process them on the worker `EventLoop`.
3. The device disconnects. The handler receives `channelInactive` and removes the session, cancels timeouts, and updates counters.
4. If the device reconnects, Netty creates **a new child Channel** with a new lifecycle; an already-closed Channel is not reopened.

**Core rule:** `channelActive` is suitable for **initializing per-connection state**, and `channelInactive` is suitable for **cleaning up per-connection state**. Logic must handle cases where the connection closes very early and cases where TCP was never established.

## 2. Channel Active Differs from Registered, TLS-Ready, and Authenticated

### 2.1. Concepts Often Lumped Together

| State / event | Question it answers | What is **not** guaranteed yet |
|---|---|---|
| `channelRegistered` | Has the Channel been registered with an `EventLoop`? | TCP connected, TLS completed |
| `channelActive` | Has the Channel become active per transport? | TLS succeeded, application authenticated |
| Successful `SslHandshakeCompletionEvent` or successful `SslHandler.handshakeFuture()` | Did the TLS handshake succeed? | Token/device authorized by the application |
| Business authentication handler reports success | Are conditions met for business processing? | Connection will stay alive forever or encounter no errors |
| `channelInactive` | Has the Channel lost its active state? | Specific cause was a graceful peer close |
| `channelUnregistered` | Is the Channel still registered with an EventLoop? | Disconnect cause is known |

A connection can be viewed as passing through **multiple readiness layers**:

~~~text
Channel created
   ↓
Channel registered with EventLoop
   ↓
TCP Channel active
   ↓
TLS handshake succeeded           [if using TLS]
   ↓
Login / authentication succeeded  [if protocol requires]
   ↓
Ready to handle business requests
~~~

Do not use a single boolean variable `connected` to replace all these states. An active TCP Channel might be waiting for the client to send credentials, might have just failed authentication, or might already be marked draining ahead of shutdown.

### 2.2. Typical Progression on a TCP Server

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant B as Boss EventLoop
    participant W as Worker EventLoop
    participant P as Child ChannelPipeline

    C->>B: TCP connect
    B->>B: Accept child SocketChannel
    B->>W: Register child Channel
    W->>P: channelRegistered
    W->>P: channelActive
    Note over P: TCP is active; TLS/auth may not be done
    C->>W: Bytes from socket
    W->>P: channelRead / channelReadComplete
    P-->>C: writeAndFlush (asynchronous)
    C->>W: FIN or disconnect detected
    W->>P: channelInactive
    W->>P: channelUnregistered (on deregister)
~~~

This is the **common flow** of a child TCP Channel. Detailed ordering of certain callbacks also depends on how handlers are added, the transport, and the close reason; the application should not assume every Channel must pass through every milestone.

Specifically, if a TCP client's **connect fails before becoming active**, there will be no successful `channelActive` for the application to "undo" in `channelInactive`. Handle connect failure using the `ChannelFuture`/`ChannelFutureListener` of the connect operation itself and clean up any created resources.

### 2.3. TCP Listeners and UDP Also Have an Active State

- `ServerChannel` (listener) can emit `channelActive` after binding succeeds. This indicates the listener is ready to accept connections, **not** that any client has connected.
- A TCP **child Channel** emits `channelActive` during its own connection lifecycle. To count clients, place the handler in `ServerBootstrap.childHandler(...)`.
- For a UDP `DatagramChannel`, active is usually tied to the datagram channel's bound/operational state. One Channel can serve many peers; `channelActive` does not mean there is a new UDP peer. To track UDP devices, manage state by address/protocol identifier.

Therefore, place the same callback on the right **Channel type** before interpreting its business meaning.

## 3. Reading Callbacks Accurately in ChannelPipeline

Callbacks can be implemented using `ChannelInboundHandlerAdapter`, `ChannelDuplexHandler`, or an appropriate inbound handler:

~~~java
public final class LifecycleHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Invoked when the channel becomes active.
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Invoked when the channel is no longer active.
        ctx.fireChannelInactive();
    }
}
~~~

The two calls `ctx.fireChannelActive()` and `ctx.fireChannelInactive()` **forward inbound events** to the next handlers in the pipeline. With `ChannelInboundHandlerAdapter`, overriding a callback without calling `fire...` can accidentally block downstream handlers from receiving lifecycle notifications.

Example pipeline:

~~~text
HEAD
  ↓ inbound
ConnectionMetricHandler
  ↓
SslHandler (if TLS is used)
  ↓
FrameDecoder
  ↓
AuthenticationHandler
  ↓
BusinessHandler
  ↓
TAIL
~~~

If `ConnectionMetricHandler.channelActive()` omits `ctx.fireChannelActive()`, downstream handlers may never see the event. A handler may occasionally stop propagation intentionally by design, but that should be a deliberate decision, not a forgotten call.

**Note:** Netty has different handler implementations with different default behaviors. When overriding callbacks, check the superclass contract. With `ChannelInboundHandlerAdapter`, calling `ctx.fire...` is an observable and safe rule for event forwarding.

### 3.1. Do Not Confuse `channelActive` with `channelRead`

`channelActive` is a **lifecycle event** and carries no inbound message. Data arrives via `channelRead(ctx, msg)`, which may be a `ByteBuf`, a decoded frame, or a codec-produced object.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // Can initialize session/timeout or send a greeting
    // if the protocol permits sending right when TCP is active.
    ctx.fireChannelActive();
}

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Process or forward the received message.
    ctx.fireChannelRead(msg);
}
~~~

If a `ByteBuf` is consumed in `channelRead`, the handler must obey ownership/release rules; if merely forwarding, do not release a message handed over to the next handler. These two lifecycle callbacks **do not** automatically allocate or release all `ByteBuf`s for you.

### 3.2. `channelInactive` Differs from `exceptionCaught`

`exceptionCaught(ctx, cause)` indicates an exception propagated through the pipeline; `channelInactive` reports that the Channel is no longer active. An exception **does not necessarily** close the Channel immediately; a normal connection close may **produce no exception**.

A common handling pattern:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Log/record metrics in a controlled way, then close if error is fatal.
    ctx.close(); // Asynchronous; channelInactive will occur upon closing.
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    // Shared cleanup across multiple close causes.
    cleanupSession(ctx.channel());
    ctx.fireChannelInactive();
}
~~~

Do not put **all** cleanup solely inside `exceptionCaught`: a peer can close a TCP connection normally without sending any exception to the handler. Conversely, an operation failing before the Channel becomes active may need cleanup in the future/initialization path. `cleanupSession` in the snippet above is an application-defined method.

## 4. When Does channelActive Run?

### 4.1. TCP Client Connect Succeeds

For a client using `Bootstrap`:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new LifecycleHandler());
        }
    });

ChannelFuture connection = bootstrap.connect("127.0.0.1", 9000);
connection.addListener((ChannelFuture future) -> {
    if (future.isSuccess()) {
        // TCP connect succeeded; do not infer TLS/auth is finished.
        Channel connected = future.channel();
        onConnected(connected);
    } else {
        // Failed connect path might not fire channelActive.
        onConnectFailed(future.cause());
    }
});
~~~

`onConnected` and `onConnectFailed` are illustrative application callbacks that must be defined in actual code. Registration and connection mechanics are asynchronous; future callbacks do not replace designing pipeline lifecycle handling.

**Practice:** do not create an "authenticated session" right inside `onConnected` if the application still requires a TLS handshake or token. Use explicit states like `TCP_ACTIVE`, `TLS_READY`, `AUTHENTICATED`.

### 4.2. TCP Server Accepts a Child

For a server:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LifecycleHandler())
                .addLast(new ApplicationHandler());
        }
    });
~~~

The listener uses the boss EventLoop; children are normally registered onto worker EventLoops. Only `LifecycleHandler.channelActive` in the **child pipeline** means "this TCP client is active."

Putting the handler in `ServerBootstrap.handler(...)` instead of `childHandler(...)` observes the parent listener's lifecycle, not each client's lifecycle. This is a very common reason why a program logs active only once despite multiple connections.

### 4.3. What Should You Not Do in channelActive?

This callback typically runs on an I/O EventLoop; each loop can serve many Channels. Avoid:

- Synchronous JDBC queries or blocking HTTP client calls.
- `Thread.sleep(...)`, `Future.get()`, `ChannelFuture.sync()` directly on the loop.
- Heavy synchronous logging, blocking file reads, or large data compression.
- Spawning a new `Thread` per connection without justification and bounds.
- Retaining a `ByteBuf` past the callback without clarifying ownership.

Appropriate work: lightweight state initialization, incrementing counters, registering a timeout, recording metrics, setting read/write conditions, or sending an application-level handshake **per the protocol**.

## 5. When Does channelInactive Run?

For TCP, common situations leading to inactive include:

| Situation | Example | Reaction |
|---|---|---|
| Peer closes connection normally | Client sends FIN and closes socket | Reclaim session, cancel timers, decrement counter |
| Server proactively closes | `ctx.close()`, connection limit, shutdown | Clean up just like any other close path |
| I/O error closes Channel | Connection reset / socket error | Record error if present, clean up |
| Read timeout / idle policy closes proactively | Handler handles idle event and calls `close()` | Classify reason, cancel tasks |
| TLS handshake fails and pipeline closes Channel | Certificate or handshake error | Do not mark connection authenticated |
| Client reconnects | Old Channel closes, new Channel created | Session and state do not transfer automatically |

**Do not conclude "the client sent a logout command" solely from `channelInactive`.** The disconnect cause could be server-initiated close, network failure, timeout, or normal close. If business logic needs to distinguish them, record a **close reason** whenever the application initiates closing and combine it with observed errors/timeouts. Not every TCP failure reveals its exact root cause at the application layer.

### 5.1. Asynchronous Close and closeFuture

~~~java
ChannelFuture closeOperation = channel.close();

closeOperation.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        // Analyze close operation error if any.
    }
});
~~~

`channel.close()` is a future-returning operation. `channel.closeFuture()` is the future notifying when the Channel has closed, useful for management code waiting on shutdown. In standard designs, the `channelInactive` callback is processed by the pipeline when the Channel turns inactive; do not write business logic relying on an exact relative ordering among all listeners/futures/callbacks in every case.

Do not call `closeFuture().sync()` from the very event loop required to complete the close: that can deadlock the process or be flagged by Netty. Use a listener or await on a management thread outside the I/O loop when genuinely needed.

### 5.2. TCP Half-Close Is an Exception Worth Understanding

TCP supports **half-close**: the sender stops sending (FIN for outbound) while the other side can still send data for a while. On a Netty TCP Channel, if a policy allowing half-closure is enabled (e.g., `ChannelOption.ALLOW_HALF_CLOSURE` when the transport supports it), the peer closing its input direction may emit a user event like `ChannelInputShutdownEvent` in `userEventTriggered` instead of immediately closing the whole Channel.

Conceptual handling example:

~~~java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof ChannelInputShutdownEvent) {
        // Peer stopped sending; remaining outbound data can be flushed.
        // Decide when to close the whole Channel per protocol.
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Do not treat every FIN as an immediate `channelInactive` if the system explicitly enabled half-close. **`channelInactive` indicates the Channel is no longer active**, whereas the input-shutdown event indicates only one half of the TCP connection has ended. With TLS, half-close requires reviewing security session close conventions separately; do not mechanically apply plain TCP examples.

## 6. Designing Clean and Safe Connection State

A TCP session may need:

- The `channelActive` timestamp to measure connection duration;
- Session identifier and device/client info after authentication;
- Message/byte counters and last-activity timestamp;
- Timers for heartbeats/authentication timeouts;
- In-flight business tasks or response queues;
- Draining flag / close reason to manage shutdown.

**Avoid placing mutable state for all clients in fields of a `@Sharable` handler** without concurrency protection. The same handler instance can be invoked across multiple EventLoops.

For state belonging solely to one Channel, `Channel.attr(AttributeKey<T>)` is an option:

~~~java
private static final AttributeKey<Session> SESSION =
    AttributeKey.valueOf("demo.lifecycle.session");

// Initialize when active:
ctx.channel().attr(SESSION).set(new Session(System.nanoTime()));

// Reclaim when inactive:
Session removed = ctx.channel().attr(SESSION).getAndSet(null);
if (removed != null) {
    removed.cancelTimers();
}
~~~

This is a modeling example: `Session` and `cancelTimers()` are application classes/methods. `getAndSet(null)` atomically retrieves and clears the reference to avoid double cleanup from other application branches, though cleanup components must still be **safe under repeated invocation**.

### 6.1. Cleaning Up Resources in the Right Order

A sensible sequence when a Channel becomes inactive:

1. Mark the connection as no longer accepting new work.
2. Cancel timers, heartbeats, and periodic tasks attached to the Channel.
3. Mark late asynchronous results as invalid; decrement pending task counts if a cancellation contract exists.
4. Reclaim session state and references, removing from registries/groups appropriately.
5. Update active connection count and duration metrics.
6. Forward `channelInactive` to the rest of the pipeline.

Do not wait synchronously for a database reply inside `channelInactive`. If session history must be persisted, enqueue work to a bounded executor/service; local state cleanup must not depend on slow external network I/O.

### 6.2. Cleanup Must Be Idempotent

If code proactively calls `close()` across multiple error branches, a connection might simultaneously experience a timeout, a write failure, and a peer disconnect. Do not let multiple branches decrement a counter without checking whether it was already decremented.

A good pattern is attaching a dedicated marker/session onto the Channel and, during cleanup, **fetching and clearing** that marker:

~~~java
Session session = ctx.channel().attr(SESSION).getAndSet(null);
if (session != null) {
    activeConnectionCount.decrementAndGet();
    session.cleanup();
}
~~~

If a session was never recorded as active, `activeConnectionCount` must not be decremented. This naturally occurs for rejected connections or when `connect()` fails before becoming active.

## 7. Practical Example: Server Counting Active Connections

The example below uses Netty 4.1.x, Java 11+, and Java NIO transport. It runs a line-based TCP echo server for easy testing, featuring a handler that:

- Creates session state in `channelActive`;
- Tracks active Channels with `AtomicInteger`;
- Records duration on `channelInactive`;
- Clears state with `getAndSet(null)` so cleanup does not repeat;
- Uses `ChannelGroup` to hold the registry of child Channels and close them on shutdown;
- Keeps read/write logic short on the worker EventLoop.

Save the code as `LifecycleEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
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
import io.netty.util.AttributeKey;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class LifecycleEchoServer {
    private static final int PORT = 9000;
    private static final AtomicInteger ACTIVE_CLIENTS = new AtomicInteger();
    private static final LongAdder CLOSED_CLIENTS = new LongAdder();

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final AttributeKey<Long> ACTIVE_SINCE =
        AttributeKey.valueOf("lifecycle.demo.activeSinceNanos");

    private static final class ClientLifecycleHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel client = ctx.channel();

            // Monotonic timestamp for duration, not wall-clock time.
            client.attr(ACTIVE_SINCE).set(System.nanoTime());
            ACTIVE_CLIENTS.incrementAndGet();

            // ChannelGroup automatically removes the reference when Channel closes.
            CHILDREN.add(client);

            // Downstream inbound handlers still need to see the lifecycle event.
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            try {
                Long startedAt = ctx.channel()
                    .attr(ACTIVE_SINCE).getAndSet(null);

                if (startedAt != null) {
                    long livedNanos = System.nanoTime() - startedAt;
                    ACTIVE_CLIENTS.decrementAndGet();
                    CLOSED_CLIENTS.increment();

                    // Production: push metrics to a non-blocking collector.
                    // livedNanos can feed a lifetime histogram.
                    if (livedNanos < 0) {
                        // Extremely rare case: do not use negative duration.
                        livedNanos = 0;
                    }
                }
            } finally {
                ctx.fireChannelInactive();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable error) {
            // Production: record metrics/logs by error type, avoid logging sensitive payloads.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel serverChannel = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("lifecycle",
                                new ClientLifecycleHandler())
                            .addLast("framing",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String line) {
                                        ctx.writeAndFlush(
                                            "echo: " + line + "\n"
                                        ).addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE
                                        );
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        ctx.close();
                                    }
                                });
                    }
                });

            serverChannel = server.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println(
                "Listening: " + serverChannel.localAddress()
            );
            serverChannel.closeFuture().sync();
        } finally {
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }

            // Clean up active clients before shutting down worker loops.
            CHILDREN.close().awaitUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Print on main thread after shutdown, without blocking I/O handlers.
            System.out.println(
                "active=" + ACTIVE_CLIENTS.get()
                + ", closed=" + CLOSED_CLIENTS.sum()
            );
        }
    }
}
~~~

### 7.1. Key Takeaways in the Code

- `ClientLifecycleHandler` is created **fresh per child**; `ACTIVE_CLIENTS` and `CLOSED_CLIENTS` use thread-safe types because multiple worker loops update them concurrently.
- `ACTIVE_SINCE` is an attribute belonging to **each individual Channel**, not a shared timestamp across clients.
- In `channelActive`, increment the counter and add the child to `CHILDREN`. Another accepted client receives its own callback on its own child.
- In `channelInactive`, `getAndSet(null)` ensures the counter only decrements when an active marker exists, preventing another cleanup branch from decrementing after the marker is already cleared.
- `ctx.fireChannelActive()` and `ctx.fireChannelInactive()` pass events to subsequent handlers. Without them, events would be blocked at this handler.
- `LineBasedFrameDecoder` protects frame size; one TCP read does not equal a complete message.
- `writeAndFlush` returns a future, and `CLOSE_ON_FAILURE` handles write errors by closing the connection. It does not mean the remote application processed the response.
- `CHILDREN.close()` is an **immediate close** cleanup for demo purposes; production systems need a drain window and request-completion policy.
- `System.out.println` only runs from `main` after bind/shutdown; no synchronous logging I/O is created on each lifecycle callback.

Limitations: the example does not yet configure TLS, authentication, idle timeouts, connection quotas, or a metrics exporter. The active counter can return to 0 upon shutdown completion; do not assume values from reading the code without running actual tests.

### 7.2. Testing Connect and Disconnect

Run the server, then open a simple TCP client:

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LifecycleClientProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            OutputStreamWriter out = new OutputStreamWriter(
                socket.getOutputStream(), StandardCharsets.UTF_8);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("hello\n");
            out.flush();

            String reply = in.readLine();
            if (!"echo: hello".equals(reply)) {
                throw new AssertionError("Wrong echo: " + reply);
            }
            System.out.println("response=" + reply);
        } // Socket.close() causes the server to observe the client leaving.
    }
}
~~~

Run multiple clients and try closing them at different times. In a real application, use a metric/gauge for `ACTIVE_CLIENTS` and a counter for `CLOSED_CLIENTS` to observe rather than logging per client from the EventLoop.

**Logical expectation:** when a child becomes active, the gauge increases; when the child becomes inactive and its marker is reclaimed, the gauge decreases. This is the behavior designed in code; run an integration test with real sockets to verify in your specific environment.

### 7.3. Why Use ChannelGroup?

`ChannelGroup` helps manage a set of multiple child Channels. A `DefaultChannelGroup` automatically removes closed channels from its set; thus when the server shuts down, you can close all remaining children. This is a connection-management utility, not a comprehensive overload-protection mechanism.

Do not assume closing the parent listener suffices to stop children. In production, for graceful shutdown:

1. Close the listener to stop accepting;
2. Stop accepting new requests and finish already-received responses within a defined time limit;
3. Close any still-open children;
4. Cancel timeouts/worker tasks and shut down boss/worker EventLoopGroups.

## 8. TLS: TCP Active Does Not Mean Handshake Succeeded

When using TLS, the pipeline typically places `SslHandler` before application protocol decoders:

~~~java
child.pipeline()
    .addLast("tls", sslContext.newHandler(child.alloc()))
    .addLast("lifecycle", new LifecycleHandler())
    .addLast("protocol", new MyProtocolDecoder())
    .addLast("business", new ApplicationHandler());
~~~

`sslContext` is an `SslContext` configured with certificates/trust; `MyProtocolDecoder` and `ApplicationHandler` are application-defined classes. With TLS connections, business data processing must respect handshake and authentication prerequisites.

A handler can monitor the event:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent handshake =
            (SslHandshakeCompletionEvent) evt;

        if (handshake.isSuccess()) {
            // TLS is ready; proceed to application authentication.
        } else {
            // TLS failed; do not treat the session as logged in.
            ctx.close();
        }
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

`SslHandshakeCompletionEvent` must be imported. Alternatively, monitor `SslHandler.handshakeFuture()`; both approaches express security state separately from TCP active. **`channelInactive` can occur before the TLS handshake finishes**, for instance if the client disconnects early; cleanup must tolerate an unauthenticated session.

Do not send confidential data merely because `channelActive` was invoked. Design explicit **TCP_ACTIVE -> TLS_READY -> AUTHENTICATED** milestones and block any application data path that bypasses the corresponding check.

## 9. Idle Timeout Does Not Mean Inactive

An application may want to close TCP connections that neither send nor receive data over a given duration. Netty provides `IdleStateHandler` to emit `IdleStateEvent` events via `userEventTriggered`, but **this handler alone does not necessarily close the channel**.

Example:

~~~java
ch.pipeline()
    .addLast("idle", new IdleStateHandler(60, 0, 0))
    .addLast("idleClose", new ChannelInboundHandlerAdapter() {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) evt;
                if (idle.state() == IdleState.READER_IDLE) {
                    ctx.close(); // Application policy: close on read idle.
                }
            }
            ctx.fireUserEventTriggered(evt);
        }
    });
~~~

Relevant imports come from `io.netty.handler.timeout`. Once `ctx.close()` finishes and the Channel becomes inactive, `channelInactive` handles cleanup like other close cases. Do not decrement counters directly in both the idle callback **and** the inactive callback if both handle the same session.

**Note the distinction:** simply receiving no inbound data for 60 seconds does not guarantee the client is dead. For WebSockets or IoT protocols with their own heartbeats, base timeout policies on SLAs, heartbeats, and actual protocol behavior.

## 10. Handling Asynchronous Tasks Completing After channelInactive

A subtle bug occurs when a handler receives a request, dispatches work to a business executor, and the client closes the connection before the work finishes:

~~~text
T0  channelActive: Session A created
T1  channelRead: request 42 → dispatched to worker pool
T2  channelInactive: Session A cleaned up
T3  worker pool returns result for request 42
T4  callback attempts to write to closed Channel
~~~

If the callback holds an already-released `ByteBuf` or session state, there is also a risk of memory leak or use-after-release. Apply these conventions:

- Copy the payload or `retain()` in a controlled way before offloading; release cleanly across completion/cancellation/error paths.
- Use request IDs/correlation IDs and track in-flight requests; cancel or discard late results if the session has already ended.
- When updating Channel state is required, hop back to the event loop bound to the Channel and check current conditions before writing.
- Bound the worker pool's queue and concurrency to prevent overload when clients connect/disconnect rapidly.
- Do not block the event loop waiting on the worker pool inside `channelInactive`.

Conceptual code (business APIs here are undefined):

~~~java
String requestCopy = request;
Channel channel = ctx.channel();

businessPool.submit(() -> {
    Result result = blockingLookup(requestCopy);

    // Return to the event loop if the loop still accepts tasks.
    channel.eventLoop().execute(() -> {
        if (!channel.isActive()) {
            return; // Old session is already inactive.
        }
        if (!isCurrentSession(channel, requestCopy)) {
            return; // Request/session is no longer valid.
        }

        channel.writeAndFlush(encode(result));
    });
});
~~~

`businessPool`, `Result`, `blockingLookup`, `isCurrentSession`, and `encode` are illustrative components. In production, handle executor/event loop task rejection during shutdown, callback errors, cancellation, and response ordering (different workers can finish out of request order). Checking `isActive()` is a **necessary condition**, not sufficient if multiple business sessions share the same Channel.

## 11. Reconnect: Never Reuse a Closed Channel

In TCP clients, many applications need automatic reconnection. When `channelInactive` signals that the old Channel lost connection, you can consider scheduling a connection on **a new Channel**. However:

- Do not call `connect()` again on the same already-closed Channel.
- Do not put blocking retry logic or `while (!connected)` loops on the event loop.
- Avoid scheduling reconnection **twice** from both `channelInactive` and a connect-failure listener.
- Use exponential backoff, jitter, retry limits, and a policy for extended server downtime.
- Do not retry when the application is proactively shutting down.
- Each reconnection requires fresh protocol handshake/authentication/session setup; do not automatically treat old sessions as still valid.

A decision flow:

~~~mermaid
flowchart TD
    A["TCP client wants to connect"] --> B["Bootstrap.connect()"]
    B --> C{"Connect future succeeded?"}
    C -->|Yes| D["Channel active → TLS/auth → business logic"]
    C -->|No| E["Log error, schedule retry if allowed"]
    D --> F["Channel inactive"]
    F --> G{"App shutting down?"}
    G -->|Yes| H["Stop retry, clean up"]
    G -->|No| E
    E --> I["Create new Channel after backoff"]
    I --> B
~~~

A single coordinator should own the states `CONNECTING`, `CONNECTED`, `BACKING_OFF`, `STOPPING` and the authority to create new attempts. Inside a Channel-bound pipeline, `channelInactive` only reports the lifecycle of **one specific connection**; it should not shoulder the entire application's reconnect policy by itself.

## 12. Testing channelActive and channelInactive

### 12.1. Testing Handlers with EmbeddedChannel

`EmbeddedChannel` lets you verify handler callbacks and state without opening real sockets. Example using JUnit 5:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class LifecycleHandlerTest {
    private static final class Probe extends ChannelInboundHandlerAdapter {
        int activeCalls;
        int inactiveCalls;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            activeCalls++;
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            inactiveCalls++;
            ctx.fireChannelInactive();
        }
    }

    @Test
    void activeThenInactive() {
        Probe probe = new Probe();
        EmbeddedChannel channel = new EmbeddedChannel(probe);

        try {
            // EmbeddedChannel registers/activates by default on construction.
            assertTrue(channel.isActive());
            assertEquals(1, probe.activeCalls);
            assertEquals(0, probe.inactiveCalls);

            channel.close();
            channel.runPendingTasks();

            assertEquals(1, probe.inactiveCalls);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test illustrates the **EmbeddedChannel lifecycle**, suitable for verifying that a handler records lifecycle changes and forwards events. It does not reproduce all real TCP situations, TLS handshakes, half-close, kernel socket states, or connect failures.

To test idempotent cleanup, you can place a mock session inside `Channel.attr(...)` and verify the release count across close paths. To test framing/codecs, add `LengthFieldBasedFrameDecoder` or `LineBasedFrameDecoder` to `EmbeddedChannel` and verify inbound messages along with reference counting.

### 12.2. Real Testing with TCP Sockets

A complementary integration test should:

1. Bind a server on `127.0.0.1` with port `0` so the OS picks a free port.
2. Attach a lifecycle handler to the **child pipeline**, counting `channelActive`/`channelInactive`.
3. Create a real TCP client, connect successfully, send a frame, and receive a response.
4. Close the client socket and wait for the inactive event via a `CountDownLatch` or future on the **test thread**, without blocking the event loop.
5. Verify the session/connection counter is cleaned up exactly once.
6. Also test server-initiated close, client connect failure, malformed frames, idle timeouts, and TLS handshake failures if applicable.

Do not use fixed `Thread.sleep` calls and claim the test is stable: slow CI machines can produce false failures. Use timeout-bounded wait mechanisms outside the event loop to verify events actually arrive.

### 12.3. Error Paths to Test Explicitly

| Scenario | What to verify |
|---|---|
| TCP client connect fails upfront | Connect future reports failure; do not expect active to have fired |
| Client closes immediately after connect | Active/inactive may fire nearly back-to-back; cleanup does not depend on minimum lifetime |
| Server proactively calls `close()` | `channelInactive` handles cleanup, no exception required |
| Decode error causes handler to close Channel | Session is freed, counter is not decremented twice |
| TLS handshake failure | Not marked authenticated; incomplete state is cleaned up |
| TCP half-close enabled | Input-shutdown event differs from whole-Channel inactive |
| Multiple Channels on same worker | Per-Channel state stays isolated |
| Worker pool finishes task late | Does not write response to an already-inactive session |
| Multiple shutdowns / overlapping timeouts | No Channel/ByteBuf/timer leaks, counters do not go negative |

## 13. Observability and Operations Troubleshooting

Collect metrics cheaply on the EventLoop and perform heavy aggregation in the monitoring system:

| Metric / Log | Suggested use |
|---|---|
| Active TCP child Channels (gauge) | Increment in `channelActive`, decrement in `channelInactive` when marker present |
| Channel opens/closes (counter) | Detect connection churn and reconnect storms |
| Connection lifetime (histogram) | Detect clients closing too quickly or hanging connections |
| TLS handshake success/failure | Separate TCP active from security-ready |
| Authentication success/fail/timeout | Track application-level sessions |
| Exception/close reason | Understand decoder errors, timeouts, resets, and server shutdowns |
| Pending outbound bytes / `isWritable()` | Identify slow-reading clients and backpressure |
| EventLoop lag / callback duration | Detect blocking on the loop |

Avoid metric labels with excessively high cardinality, such as creating a separate time series per `ChannelId` or IP address. Connection identifiers can go into controlled logs, while metrics should aggregate by transport, connection type, or error category.

Moreover, `channelInactive` **does not allow inferring an exact network error** without additional signals. Logging "client lost network" for every inactive event produces misleading data when the server itself closed the connection.

## 14. Common Misunderstandings

| Misunderstanding | Accurate understanding |
|---|---|
| "`channelActive` means the client is logged in." | It only says the Channel is active at the transport layer; TLS and authentication have separate milestones. |
| "Having `channelRegistered` means TCP is connected." | Registered and active are two distinct states. |
| "A reconnecting TCP client reuses the old Channel." | A new connection normally needs a new Channel and new state. |
| "`channelInactive` is always accompanied by an exception." | Normal closing can occur without throwing an exception. |
| "Every connect failure goes through active then inactive." | Connect can fail before the Channel ever becomes active. |
| "`channelInactive` proves the peer proactively logged out." | It could be server close, timeout, I/O error, or many other reasons. |
| "Closing TCP input half always makes the Channel inactive immediately." | When half-close is allowed, it emits a separate input-shutdown event. |
| "Forgetting `fireChannelInactive` is harmless." | Downstream handlers may miss the lifecycle event needed for cleanup. |
| "Once `close()` is called, you can decrement the active count anywhere." | Manage one idempotent cleanup path to avoid double-counting. |
| "Lifecycle callbacks run on arbitrary threads." | Normally run on the handler's EventLoop/executor; shared state still requires thread safety. |
| "`channelInactive` is a fine place for synchronous database writes." | Blocking cleanup slows down other Channels sharing the EventLoop. |
| "Native transport automatically frees sessions/ByteBufs." | Ownership of state and ByteBufs remains the application's responsibility. |

## 15. Practice Exercises

### Exercise 1 — Identify Callbacks by Scenario

List the events that may occur, explaining which are guaranteed and which depend on configuration:

1. A TCP client connects successfully, sends one frame, then closes the connection itself.
2. A TCP client connects to a port with no listening server.
3. A child Channel is active, the client sends no data, and the server closes it due to idle timeout.
4. A TCP Channel has half-closure enabled, and the client sends FIN on the input direction.
5. TCP handshake succeeds, but TLS handshake fails.

**Requirement:** do not equate `channelActive` with authenticated; do not assume every connection emits every callback.

### Exercise 2 — Fix Double-Cleanup Bug

The following code has problems:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable error) {
    activeCount.decrementAndGet();
    ctx.close();
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    activeCount.decrementAndGet();
    ctx.fireChannelInactive();
}
~~~

Identify the case where the counter is decremented twice and the case where it is decremented without ever being incremented. Fix it using a per-Channel marker, centralizing cleanup in `channelInactive`, and handling connect failure on the separate future path.

### Exercise 3 — Add TLS and Authentication

A TCP client connects, completes the TLS handshake, and then sends an invalid login token. Describe the state progression:

~~~text
TCP_REGISTERED → TCP_ACTIVE → TLS_READY → AUTH_REJECTED → INACTIVE
~~~

State the corresponding callback or future for each stage, how to prevent business handlers from reading requests before authentication succeeds, and what resources need cleanup upon closing.

### Exercise 4 — Measure Connection Count

Starting from `LifecycleEchoServer`, create 10 concurrent clients. Have five close first and the remaining five stay connected. State the expected active gauge, total close counter, and how to verify via integration tests rather than guessing execution order across multiple EventLoops.

### Exercise 5 — Handle Late Results

Request A triggers a blocking database query in a worker pool; the client closes TCP before the query returns. Design:

- A mechanism to detect that the connection/session is already inactive;
- A contract to cancel or discard late results;
- `ByteBuf` payload management during offload;
- Worker pool queue bounds;
- Retry conditions, if the application is a TCP client.

## 16. Self-Assessment Checklist

- [ ] Distinguish `channelRegistered` and `channelActive`, `channelInactive` and `channelUnregistered`.
- [ ] Understand that TCP listeners, TCP children, TCP clients, and UDP channels have different active semantics.
- [ ] Do not equate TCP active with TLS-ready or authenticated.
- [ ] Forward lifecycle events with `ctx.fireChannelActive()` / `ctx.fireChannelInactive()` when overriding handler adapters.
- [ ] Initialize per-Channel state; avoid unprotected mutable shared state.
- [ ] Clean up sessions/timers/queues via a single idempotent path.
- [ ] Handle connect failures before active via the connect future.
- [ ] Do not invoke blocking database/API calls or waits inside lifecycle callbacks.
- [ ] Have policies for half-close, timeouts, reconnect, close reasons, and late asynchronous tasks.
- [ ] Manage `ByteBuf` ownership, reference counting, and backpressure separately from lifecycle.
- [ ] Unit-test handlers with `EmbeddedChannel` and test real TCP lifecycle with integration tests.

**Key Takeaway:** `channelActive` and `channelInactive` are two key milestones in the **Channel lifecycle at the transport layer**. They are very useful for counting connections and managing per-session resources, yet they do not replace TLS handshakes, authentication, data framing, or root-cause disconnect diagnostics. In Netty, keep callbacks brief on the `EventLoop`, forward events properly, make cleanup idempotent, and test both success and failure paths.
