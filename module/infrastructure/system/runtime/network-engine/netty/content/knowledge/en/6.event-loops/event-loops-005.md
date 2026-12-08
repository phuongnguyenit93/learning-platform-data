# Accepting Connections and Handling Child Connections

> **Chapter: EventLoop**  
> This lesson belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module and focuses on the path of a TCP connection: from when the server listens on a port, through **the boss EventLoop accepting the connection**, to **a worker EventLoop registering and handling the child Channel**. The content helps you build asynchronous network clients and servers with Netty, understand pipeline and codec placement, manage `ByteBuf`, backpressure, TLS, and avoid blocking the event loop.

## 1. The Problem to Solve

A TCP server typically has one listening port and many clients connecting to that port. Each client can send data at different rates, drop the network unexpectedly, wait a long time for responses, or close the connection mid-stream.

Looking only at raw sockets, it is easy to confuse **the listening server** with **each accepted connection** as the same object. In Netty, you must distinguish clearly:

- **Parent/server Channel:** represents the listening socket, e.g. `NioServerSocketChannel`. Its primary duty is accepting new connections.
- **Child Channel:** represents an individual accepted TCP socket, e.g. `NioSocketChannel`. Its duty is reading/writing data with one client.
- **Boss EventLoopGroup:** the group of loops responsible for the parent Channel's I/O, especially accept events.
- **Worker EventLoopGroup:** the group of loops that register and process I/O for child Channels.
- **ChannelPipeline:** an individual chain of handlers attached to each Channel. Parent and child pipelines serve different responsibilities.

One server can use one boss EventLoop and a few worker EventLoops to serve thousands of child Channels. There is no rule saying "one connection must have its own thread."

Example: a gateway receiving data from 5,000 TCP sensors. The parent Channel needs only one listener. Once each connection is accepted, the child Channel is handed to a worker EventLoop to receive binary frames, authenticate the device, handle heartbeats, and send responses. Synchronous database queries or heavy computation must be separated from the I/O thread so other sensors are not slowed down.

## 2. Diagram of a Connection's Path

~~~mermaid
flowchart TB
    C1["TCP client A"] --> L["ServerSocket: listening TCP port"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> P["Parent Channel: NioServerSocketChannel"]
    P --> B["Boss EventLoop: receives ACCEPT event"]
    B --> A["accept() creates child NioSocketChannel"]
    A --> G["Worker EventLoopGroup: selects EventLoop"]
    G --> W1["Worker EventLoop 1"]
    G --> W2["Worker EventLoop 2"]
    W1 --> K1["Child Channel A"]
    W1 --> K3["Child Channel C"]
    W2 --> K2["Child Channel B"]
    K1 --> X1["Pipeline A: codec → handler"]
    K2 --> X2["Pipeline B: codec → handler"]
    K3 --> X3["Pipeline C: codec → handler"]
~~~

General steps:

1. The application creates a `ServerBootstrap` with a boss group and a worker group.
2. `ServerBootstrap.bind(...)` initializes and registers the parent Channel, then binds the address/port.
3. When the OS reports pending incoming connections, the boss EventLoop triggers accept handling on the parent Channel.
4. Netty accepts one or more child Channels and applies the handlers and options configured for child connections.
5. The worker group selects an EventLoop to register the child Channel. Registration is an asynchronous operation that can succeed or fail.
6. When the child Channel becomes operational, its pipeline receives `channelActive`, `channelRead`, `channelReadComplete`, and other events following the actual lifecycle.
7. When the peer closes the connection, an error occurs, or the server closes proactively, the child Channel emits the appropriate events and is released from I/O registration.

**Note:** the diagram is a conceptual model. The exact order of callbacks such as `handlerAdded`, handler initialization, `channelRegistered`, and `channelActive` depends on when handlers are added and how Netty performs registration. When writing logic, follow each callback's contract rather than assuming a rigid detailed sequence across all transports.

## 3. What Are the Responsibilities of Parent and Child Channels?

| Criterion | Parent Channel | Child Channel |
|---|---|---|
| Role | Listens on a port and accepts clients | Exchanges data with a single TCP connection |
| Typical NIO class | `NioServerSocketChannel` | `NioSocketChannel` |
| EventLoop | Typically belongs to the boss group | Belongs to the worker group |
| Primary I/O events | Accepting new connections | Read/write, EOF, connection close, errors |
| Handler configuration | `ServerBootstrap.handler(...)` | `ServerBootstrap.childHandler(...)` |
| Socket options | `ServerBootstrap.option(...)` | `ServerBootstrap.childOption(...)` |
| Count | Typically one per listener/bound address | Many, matching connection count |
| Business pipeline | Typically does not decode client payloads | Hosts framing, codecs, TLS, authentication, handlers |
| On close | Stops accepting new connections on that listener | Stops I/O for that specific client |

### 3.1. Parent Does Not Directly Decode Client Payloads

A common design mistake is attaching `LineBasedFrameDecoder` or a business message-reading handler to `ServerBootstrap.handler(...)` and expecting it to receive TCP data from clients. On a TCP server, application data for accepted connections is processed on the **child Channel**.

In typical usage:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO))  // Parent pipeline
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LineBasedFrameDecoder(4096))
                .addLast(new StringDecoder(StandardCharsets.UTF_8))
                .addLast(new StringEncoder(StandardCharsets.UTF_8))
                .addLast(new MyBusinessHandler());
        }
    });
~~~

This snippet illustrates separation of concerns; `MyBusinessHandler` is an application-defined class. `LoggingHandler` belongs to handlers that process or observe parent events. Framing, decoding, and business logic live in the child's pipeline.

### 3.2. Each Client Has Its Own Pipeline

`ChannelPipeline` belongs to the **Channel**, not directly to the `EventLoopGroup`. Therefore:

- Client A has its own child Channel and pipeline;
- Client B has its own child Channel and pipeline;
- Both may run on the same worker EventLoop while still maintaining distinct channel state.

Typically, a `ChannelInitializer<SocketChannel>` adds **new handler instances per connection**. If a handler has mutable fields, this avoids accidentally sharing state across clients.

Handlers designed to be shared across multiple channels and annotated with `@Sharable` have different requirements: if they hold mutable shared state, they must ensure thread safety across EventLoops.

## 4. `ServerBootstrap` Determines How Connections Are Accepted

`ServerBootstrap` is the configuration builder for TCP servers. Key configuration groups to remember:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .handler(new LoggingHandler(LogLevel.INFO))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            // Set up the pipeline for the new connection.
        }
    });
~~~

| API | Effect | Example |
|---|---|---|
| `group(parentGroup, childGroup)` | Group handling the listener and group handling children | Boss NIO + worker NIO |
| `channel(ServerChannelClass)` | Type of listener to instantiate | `NioServerSocketChannel.class` |
| `option(key, value)` | **Parent** options | `SO_BACKLOG` |
| `childOption(key, value)` | Options applied to **children** | `TCP_NODELAY`, `SO_KEEPALIVE` |
| `handler(handler)` | Handler for the **parent** pipeline | Logging/diagnostics on the listener |
| `childHandler(handler)` | Handler/initializer for **child** pipelines | Framing, decoding, TLS, business logic |
| `bind(address)` | Binds the listener asynchronously | Returns `ChannelFuture` |

### 4.1. `SO_BACKLOG` Does Not Limit Total Served Clients

`SO_BACKLOG` relates to the OS queue of connections waiting to be accepted and may be clamped by kernel limits. It is **not** a cap on the maximum number of open accepted child Channels.

For instance, setting `SO_BACKLOG=128` does not mean the server can only serve 128 clients. A server can keep many connections open after accepting them. Limiting open clients requires a separate mechanism such as a quota/connection limiter, file descriptor limits, timeouts, and overload rejection policies.

### 4.2. Child Options Apply to Accepted Connections

`TCP_NODELAY` relates to Nagle's algorithm and TCP packet coalescing behavior. `SO_KEEPALIVE` enables socket-level TCP keepalive if supported by the OS; the interval for detecting dead connections depends on OS configuration or specific options, and is usually insufficient to replace application heartbeats/idle timeouts.

For backpressure, applications can also consider:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

`WriteBufferWaterMark` must be imported. This watermark adjusts the child Channel's writable signal based on pending outbound bytes. It **does not** automatically bound custom application queues.

### 4.3. Listener Channel and Accepted Channels Must Be Transport-Compatible

For example, NIO uses:

~~~text
NioEventLoopGroup
  ↳ NioServerSocketChannel (parent)
  ↳ NioSocketChannel (child)
~~~

On supported environments, epoll or kqueue can be selected with their matching event loop and channel classes. When doing so, verify that the native transport is actually available at runtime rather than just checking the OS name. Never mix `EpollEventLoopGroup` with `NioServerSocketChannel`, because channels and event loops have compatibility requirements.

## 5. Bind, Accept, and Child Registration Are Distinct Steps

### 5.1. Binding the Listener

~~~java
ChannelFuture bindFuture = bootstrap.bind("127.0.0.1", 9000);

// Listener to handle bind completion without blocking the I/O EventLoop.
bindFuture.addListener((ChannelFuture future) -> {
    if (future.isSuccess()) {
        System.out.println("Listening on " + future.channel().localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
    }
});
~~~

`bind(...)` returns a `ChannelFuture` because the operation can complete asynchronously. Once bind succeeds, the parent Channel has an active listener on the chosen address/port. If the port is in use, permissions are insufficient, or the transport fails, the future fails; never announce "server ready" merely because `bind()` was called.

`bindFuture.sync()` can be used in the program's **main thread** to wait for startup; do not wait like this inside a callback running on an event loop.

### 5.2. Accepting a Child Channel

When the listener has pending connections, the parent Channel receives an I/O event and Netty performs accept at the transport layer. In NIO, this corresponds to Java `Selector`'s `OP_ACCEPT` event and `ServerSocketChannel.accept()`. Netty hides the selector/accept loop, delivering child Channels via internal server bootstrap logic.

In a typical TCP architecture:

~~~text
Operating System: new connection arrives
       ↓
Boss EventLoop: parent channel ready for ACCEPT
       ↓
Netty transport accepts connection
       ↓
Create child Channel + apply child options/pipeline
       ↓
Register child Channel with worker EventLoopGroup
       ↓
Worker EventLoop processes child Channel I/O
~~~

Applications **normally do not have to** write `while (serverSocket.accept() != null)` or manually call `register()` on each socket like raw Java NIO. That belongs to Netty's infrastructure. However, the application must still decide connection limits, error behavior, timeouts, TLS, and message-processing logic.

### 5.3. Registering a Child with the Worker Group

The worker group selects an EventLoop for the new child Channel, performs I/O registration, and triggers lifecycle callbacks. In common implementations, child Channels are distributed across the group's EventLoops according to a selection strategy; business logic should not depend on a specific distribution algorithm or ordering.

A registered child Channel normally continues using the same EventLoop for I/O for the duration of that registration. For example, with three worker EventLoops and six child Channels:

| Child Channel | Illustrative EventLoop | Meaning |
|---|---|---|
| A | W1 | A has its own pipeline and state |
| B | W2 | B has its own pipeline and state |
| C | W3 | C has its own pipeline and state |
| D | W1 | A and D share W1's CPU time |
| E | W2 | B and E share W2 |
| F | W3 | C and F share W3 |

The table illustrates one possible distribution, not a strict round-robin promise for every configuration. A child generating heavy CPU load can slow down other children **on the same EventLoop**. The worker group does not automatically migrate an active channel to another loop for load balancing.

## 6. Key Callbacks in the Child Channel Lifecycle

A handler can observe multiple events:

| Callback | Meaning in normal usage | Common work |
|---|---|---|
| `handlerAdded(ctx)` | Handler was added to the pipeline | Initialize handler resources, if needed |
| `channelRegistered(ctx)` | Channel was registered with an EventLoop | Observe event loop, attach registration state |
| `channelActive(ctx)` | Channel transitioned to active state | Initialize session, track new connection |
| `channelRead(ctx, msg)` | Inbound message propagated through pipeline | Decode/validate/process or forward |
| `channelReadComplete(ctx)` | An inbound read turn completed through the pipeline | Flush/batch or continue processing |
| `channelWritabilityChanged(ctx)` | Writable state changed | Throttle producer / backpressure |
| `userEventTriggered(ctx, evt)` | Event emitted by another handler or the app | Idle timeouts, handshake events |
| `exceptionCaught(ctx, cause)` | Exception propagated through the pipeline | Controlled logging, close/recover per policy |
| `channelInactive(ctx)` | Channel is no longer active | End session, clean up state, metrics |
| `channelUnregistered(ctx)` | Channel is no longer registered with an EventLoop | Cleanup if related state remains |
| `handlerRemoved(ctx)` | Handler was removed from the pipeline | Clean up handler-managed resources |

### 6.1. Registered and Active Are Not Synonymous

`channelRegistered` indicates the channel is bound to an event loop; `channelActive` indicates the channel became active per the transport. For accepted TCP children in common implementations, both typically happen during connection registration, yet the two callbacks **express two distinct states**.

Do not assume that `handlerAdded` means the socket is ready to send/receive. An initializer may add handlers to the pipeline **before** the channel is registered, so in some contexts `ctx.executor()` or `channel.eventLoop()` is not yet appropriate for assuming I/O operations are active.

### 6.2. `channelActive` Should Stay Short

Example tracking connections through the pipeline:

~~~java
public final class SessionLifecycleHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("active: " + ctx.channel().id());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.println("inactive: " + ctx.channel().id());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

This is a learning handler: `System.out.println` can perform blocking I/O, so do not log every message this way in production. In handler adapters, calling `ctx.fireChannelActive()` / `ctx.fireChannelInactive()` passes events to downstream inbound handlers. In real applications, ensure cleanup runs even if an exception occurs inside callbacks.

### 6.3. `ChannelInitializer` Is Used to Build Child Pipelines

~~~java
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel child) {
        ChannelPipeline p = child.pipeline();

        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("business", new LineRequestHandler());
    }
});
~~~

In this example, `LineRequestHandler` is an application-implemented handler, typically instantiated fresh inside each `initChannel`. `ChannelInitializer` standardizes configuration for every child and removes itself from the pipeline after initialization.

**Handler ordering matters:** inbound travels from frame decoder to string decoder to business handler; outbound travels backward from business handler through string encoder to socket. If `SslHandler` is present, it is normally placed at the front of the pipeline, before application protocol decoding.

## 7. Complete TCP Server Example: Accepting Children and Replying Line-by-Line

This example uses Netty 4.1.x, Java 11+, and the NIO transport. The server listens on loopback `127.0.0.1:9000`, accepts multiple concurrent clients, and echoes back each newline-terminated line.

Each child Channel has its own pipeline. The server tracks the set of children using a `ChannelGroup` so it can close them when stopping. The goal is to clearly see **boss accepting connections**, **workers handling children**, and **closing the listener does not automatically close all children**.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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
import io.netty.util.concurrent.GlobalEventExecutor;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ChildConnectionServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    // ChannelGroup helps track multiple Channels concurrently.
    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("trackChild",
                                new ChannelInboundHandlerAdapter() {
                                    @Override
                                    public void channelActive(
                                            ChannelHandlerContext ctx) {
                                        CHILDREN.add(ctx.channel());
                                        ctx.fireChannelActive();
                                    }

                                    @Override
                                    public void channelInactive(
                                            ChannelHandlerContext ctx) {
                                        // ChannelGroup automatically removes closed Channels.
                                        ctx.fireChannelInactive();
                                    }
                                })
                            .addLast("framing",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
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
                                        // Very short path on the worker loop.
                                        ctx.writeAndFlush("echo: " + line + "\n")
                                           .addListener(
                                               ChannelFutureListener
                                                   .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Production: controlled error logging/metrics.
                                        ctx.close();
                                    }
                                });
                    }
                });

            listener = bootstrap
                .bind(new InetSocketAddress("127.0.0.1", PORT))
                .sync()
                .channel();

            System.out.println("Listening: " + listener.localAddress());

            // Wait for listener close request from another thread or admin action.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            // Close remaining open clients; example prioritizes cleanup over draining.
            CHILDREN.close().awaitUninterruptibly();

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 7.1. Reading the Code Across Three Scopes

**Parent scope:**

~~~java
.group(boss, workers)
.channel(NioServerSocketChannel.class)
.option(ChannelOption.SO_BACKLOG, 128)
~~~

The parent listens for TCP on loopback. One boss EventLoop manages the listener in the example configuration; a worker group with two loops can manage many clients.

**Child scope:**

~~~java
.childOption(ChannelOption.TCP_NODELAY, true)
.childOption(ChannelOption.SO_KEEPALIVE, true)
.childHandler(new ChannelInitializer<SocketChannel>() { ... })
~~~

Each accepted socket has its own options and pipeline. `ChannelInitializer` sets up framing, codecs, session tracking, and echo logic.

**Lifecycle scope:**

~~~java
listener.closeFuture().sync();
// ...
CHILDREN.close().awaitUninterruptibly();
boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

The listener's `closeFuture()` only reports that the parent channel closed. Open accepted child Channels have independent lifecycles; therefore the example uses `CHILDREN` to close them proactively before shutting down the groups. Netty's `ChannelGroup` automatically removes closed channels from the set, preventing stale references from accumulating.

This is a simple example: clients are added to the group at `channelActive`. In production, enforce connection limits and rejection policies **early during accept/registration** to avoid flooding new connections while the server is draining.

### 7.2. Why Not Handle Business Logic in the Boss?

The boss thread should keep accept cost low. Putting database queries or payload processing into a parent handler delays the loop accepting new connections, potentially filling the backlog and causing client timeouts.

Child workers are also not the right place for synchronous JDBC or `Thread.sleep()`. One worker EventLoop serves many children; blocking on one child slows down all children sharing that loop.

### 7.3. Writing Responses via `ChannelFuture`

`ctx.writeAndFlush(...)` is asynchronous and returns a `ChannelFuture`. `ChannelFutureListener.CLOSE_ON_FAILURE` in the example closes the child if the write operation fails.

When the future succeeds, that **does not confirm** the remote application processed the response. If the protocol requires business-level confirmation, design explicit ACKs, timeouts, or retries.

### 7.4. Why Does the Decoder Limit Lines to 4096 Bytes?

TCP is a byte stream: a single `channelRead` does not necessarily equal one complete request. `LineBasedFrameDecoder` buffers bytes until a line delimiter is seen and bounds the byte count to prevent clients from sending overly long lines that cause unbounded memory growth.

In the example, the echo handler receives a `String` and does not hold a `ByteBuf` past the callback. If you write a handler receiving `ByteBuf`, manage ownership/reference counting carefully: a handler keeping a buffer past the callback must `retain()` and `release()` at the right time; a handler forwarding the message must respect ownership transfer contracts.

### 7.5. Manual Testing on Localhost

Run the server in one terminal, then use a simple Java program as a client; blocking calls in the **test program** do not affect the server's event loop model:

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.BufferedWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoClientProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            BufferedWriter writer = new BufferedWriter(
                new OutputStreamWriter(
                    socket.getOutputStream(), StandardCharsets.UTF_8));
            BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            writer.write("ping\n");
            writer.flush();

            String response = reader.readLine();
            if (!"echo: ping".equals(response)) {
                throw new AssertionError("Unexpected: " + response);
            }

            System.out.println("OK: " + response);
        }
    }
}
~~~

Expected output: `OK: echo: ping`. Use multiple concurrent clients to observe multiple child Channels. If one client closes its socket, other clients keep their connections and the server can still accept new clients.

**Note:** this is illustrative code for learning; actual execution requires configuring the appropriate Netty dependency version. No benchmarks or experimental measurements are assumed to have been run in this lesson.

## 8. Common Failures Between Accept and Child Processing

### 8.1. Bind Failure

Causes: port already in use, insufficient port permissions, nonexistent bind address, or invalid transport configuration.

Handling: inspect `ChannelFuture.cause()`, fail startup with a clear error message, and shut down any created groups; never log "ready" while the future is still pending or failed.

### 8.2. Accept Succeeds but Child Registration Fails

Creating an accepted socket and registering it with a worker loop are **separate steps**. Failures can happen because the worker group already shut down, resources are exhausted, or transport errors occurred. Netty typically cleans up when registration fails, yet the application must still monitor errors, cap load, and ensure resources allocated inside initializers are reclaimed.

Do not assume "the client is TCP-connected, so all child handlers are definitely active and ready for business processing."

### 8.3. Many Concurrent Clients Exhausting Resources

Being able to accept many connections does not mean the server can keep all of them indefinitely:

- Each child consumes a socket/file descriptor;
- Handlers hold per-connection state, inbound/outbound buffers, and timers;
- With TLS, handshakes and contexts add further overhead;
- Many idle connections or reconnect storms can occur.

You need caps on open clients, idle timeouts, frame size limits, handshake capacity limits, memory budgets, and overload rejection policies. `SO_BACKLOG` does not replace connection quotas.

### 8.4. An Error in a Child Does Not Mean Closing the Listener

A client sending a malformed frame or disconnecting abruptly should primarily affect **that child Channel**. The child's handler can log/emit metrics appropriately and call `ctx.close()`. Do not shut down the server listener simply because one client sent a bad message, unless the event reflects a severe system-wide failure or explicit shutdown policy.

### 8.5. Closing the Parent Does Not Automatically Close All Children

If you only call:

~~~java
listener.close();
~~~

the listener stops accepting new connections, yet already-accepted TCP children may remain active. During shutdown, explicitly design three phases:

1. **Stop accepting:** close the parent listener and block new client registrations.
2. **Drain/close children:** finish in-flight responses or force-close after a timeout.
3. **Release resources:** close children, cancel timers, stop business executors, and shut down boss/worker groups.

In the sample code, `CHILDREN.close()` directly closes remaining clients, which suits simple cleanup rather than guaranteeing completion of all pending requests. Production needs a drain deadline and handling for in-flight requests.

## 9. Throttling Load When Handling Many Child Connections

When a client reads slowly, pending responses in the child's outbound buffer grow. If the application keeps generating responses unboundedly, memory can climb even though the boss continues accepting normally.

Tools to coordinate:

- `Channel.isWritable()` and `channelWritabilityChanged(...)` signal capacity to accept further writes relative to thresholds.
- `ChannelOption.WRITE_BUFFER_WATER_MARK` configures low/high thresholds for each child's outbound buffer.
- `ChannelConfig.setAutoRead(false)` or controlling `read()` allows pausing inbound reads when a resume mechanism is designed.
- Bounded queues, timeouts, rate limits, and system-wide protection must be implemented at the application layer.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Illustrative policy: notify this channel's producer.
    notifyProducer(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`notifyProducer` is an application-defined API, **not** a Netty method. Do not blindly write `setAutoRead(false)` in every scenario: if the protocol needs to keep reading to receive flow-control or progress signals, unconditionally stopping reads can stall progress. Always define the condition to re-enable reading and bound total pending data.

### 9.1. Offloading Blocking Tasks to a Dedicated Executor

A child handler running blocking JDBC for 500 ms on a worker EventLoop can delay hundreds of other children sharing that loop. Move that work to a bounded pool:

~~~java
// Pseudocode: businessPool has a bounded queue and managed lifecycle.
try {
    businessPool.execute(() -> {
        Result result = blockingDatabaseCall(requestData);

        channel.eventLoop().execute(() -> {
            if (channel.isActive()) {
                channel.writeAndFlush(encodeResponse(result));
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Reject or shed load per policy; never queue unboundedly.
}
~~~

`businessPool`, `Result`, `requestData`, and `encodeResponse` are application-defined components. If `requestData` originates from a `ByteBuf`, copy it or manage retain/release before leaving the callback. Moreover, independent tasks may finish out of request order; add sequence/correlation IDs or per-channel concurrency limits if the protocol requires strict order.

Offloading prevents blocking the event loop, but does not by itself reduce load on the database; you still need queue capacity limits, timeouts, cancellation, metrics, and cleanup.

## 10. Where to Place TLS and Authentication

If the TCP server must encrypt connections, place `SslHandler` at the front of the **child pipeline**, before application codecs:

~~~java
SslHandler sslHandler = sslContext.newHandler(child.alloc());

child.pipeline()
    .addLast("tls", sslHandler)
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("decoder", new CustomProtocolDecoder())
    .addLast("auth", new AuthenticationHandler())
    .addLast("business", new ApplicationHandler());
~~~

This example is a conceptual structure: `sslContext` must be configured with proper certificates/trust stores, and the remaining handlers must be built by the application. Frame length, TLS versions, client authentication, handshake timeouts, and buffer sizes must all be considered. The TLS handshake takes place on the child, **not on the parent listener processing client payloads**.

Do not treat `channelActive` as meaning the TLS handshake succeeded. With `SslHandler`, observe the result of `handshakeFuture()` or related handshake events before treating the connection as authenticated and ready for business traffic.

### 10.1. When Should Authentication Run?

There are multiple layers of authentication:

1. **Transport/TLS:** verifying server certificates and, if needed, mTLS for clients.
2. **Application protocol:** tokens, device credentials, accounts, or session identifiers.
3. **Per-request authorization:** deciding whether the device/client is permitted to run a specific command.

Do not create an authenticated session merely because a child was accepted. For TCP devices sending custom frames, perform authentication after TLS completes and the frame parses validly. Set timeouts/limits so clients cannot hold connections open indefinitely in an unauthenticated state.

## 11. Observing Parent and Children at Runtime

In production, you need to tell whether a bottleneck is at **accept**, **child registration**, **I/O processing**, or **downstream**:

| Metric / event | Meaning |
|---|---|
| Bind/accept errors, new connection rate | Listener issues, kernel backlog, bind configuration |
| Active child Channel count | Scale of currently served connections |
| Child registration duration / errors | Worker group or resource pressure during initialization |
| Child count per EventLoop | Connection distribution (does not equate to CPU load) |
| Event loop lag, task queue, handler duration | Slow callbacks or blocking |
| Pending bytes / `isWritable` state | Slow clients, outbound pressure |
| TLS handshake failures / latency | Certificate errors, cipher issues, invalid clients |
| Decode/frame errors, read timeouts, disconnects | Data quality and network health |
| Direct memory / heap / GC, file descriptors | Leaks or resource exhaustion |

You can log `ctx.channel().id()`, peer address, and event loop name in controlled diagnostics, while avoiding logging sensitive data or doing heavy synchronous logging from the event loop. Each event loop can serve many children; an even child count does not guarantee balanced throughput or CPU.

In Netty, `EmbeddedChannel` helps test pipeline logic, framing, handlers, and reference counting without a TCP socket. However, **`EmbeddedChannel` does not replace real tests of `ServerBootstrap.bind()`, accept, registration, TLS handshakes over the network, or multi-connection behavior**.

## 12. Hands-on Scenarios and Testing

### Exercise 1 — Predicting Behavior of Two Clients

A server has one boss EventLoop and two worker EventLoops. Clients A and B have been accepted; both have separate echo pipelines.

Explain:

1. Why might A be handled on the same worker as B?
2. When A closes its connection, must B close too?
3. When the parent listener closes, is B guaranteed to close immediately?
4. Why can a blocking callback in A slow down B if they share a worker?

**Hint:** children have independent lifecycles, whereas the event loop is a shared I/O processing resource.

### Exercise 2 — Distinguishing `handler` and `childHandler`

Given the configuration:

~~~java
bootstrap
    .handler(new LoggingHandler(LogLevel.INFO))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new MyDecoder());
            channel.pipeline().addLast(new MyHandler());
        }
    });
~~~

Answer: which handler sees accept events from the parent? Which handlers process child payloads? If you want to add per-client TLS, where should it be placed? Why not put the application decoder directly in the parent pipeline?

### Exercise 3 — Testing Multiple Clients

Start `ChildConnectionServer`, then:

- Open three TCP clients simultaneously and send short lines from each.
- Close the first client and verify the remaining two clients still receive replies.
- Send a line exceeding 4096 bytes and observe how the decoder emits an error.
- Connect a client and leave it idle without sending data; explain why an idle timeout is needed.
- Try closing the listener while clients are still connected, and observe their state under your shutdown policy.

Record what you actually observe. For production, add an active connection counter, metrics, and load limits before running high-scale tests.

### Exercise 4 — Handling Errors When Workers Overload

A gateway surges from 1,000 to 20,000 clients in a few seconds. Children simultaneously send authentication requests requiring synchronous database queries.

Design mechanisms for: limiting new connection rates and total open connections, authentication timeouts, a bounded-queue business pool, overload rejection policies, and closing offending children without impacting the global listener. Explain why increasing `SO_BACKLOG` or worker EventLoop count alone does not solve the database bottleneck.

### Exercise 5 — Testing the Pipeline with `EmbeddedChannel`

Suppose the child pipeline has `LineBasedFrameDecoder` and `StringDecoder`. Verify that the byte sequence `hello\nworld\n` is split into two distinct messages, and that frames exceeding the threshold are rejected.

Example framing test using the `EmbeddedChannel` API:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(64),
    new StringDecoder(StandardCharsets.UTF_8)
);

try {
    channel.writeInbound(
        Unpooled.copiedBuffer("hello\nworld\n", StandardCharsets.UTF_8)
    );

    String first = channel.readInbound();
    String second = channel.readInbound();

    assertEquals("hello", first);
    assertEquals("world", second);
} finally {
    channel.finishAndReleaseAll();
}
~~~

You must import `EmbeddedChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `Unpooled`, `StandardCharsets`, and the appropriate JUnit assertions. The snippet demonstrates the handler works properly when two frames arrive in one buffer; also add cases for a single frame arriving in multiple fragments and for an oversized frame.

To verify **accept and worker registration**, write an integration test using a real TCP client connecting to a listener on loopback (you can bind port 0 so the OS assigns an ephemeral port), then verify `channelActive`, frame exchange, and cleanup. `EmbeddedChannel` only tests the pipeline with simulated events.

## 13. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "One TCP connection is one server Channel." | The listener is the parent; each accepted connection has its own child Channel. |
| "Boss processes every byte of client payloads." | Boss normally handles accept; children are registered with workers for read/write. |
| "`handler(...)` and `childHandler(...)` are equivalent." | The former applies to the parent, the latter applies to children. |
| "`option(...)` and `childOption(...)` are the same." | Parent options differ from socket options on accepted children. |
| "Successful bind means all children are active." | Bind only means the listener is active; children have separate lifecycles once accepted. |
| "More worker threads mean infinitely more clients can be served." | Resources, CPU, buffers, downstream systems, and workload still impose limits. |
| "`channelActive` means both TLS and authentication succeeded." | TCP active is distinct from higher-layer handshakes/authentication. |
| "Closing the listener automatically closes all children." | You must have a policy to manage and close remaining open children. |
| "`writeAndFlush` delivered the data to the client application." | The future only reports the status of the write operation within Netty. |
| "One failing client requires stopping the whole server." | Typically close the failing child while keeping the listener and other children running. |
| "Blocking in a child handler affects only one client." | One worker EventLoop can serve many children. |

## 14. Checklist for Designing a Netty TCP Server

- [ ] Choose the right `ServerBootstrap`, parent/child groups, and Channel classes for the transport in use.
- [ ] Distinguish `handler`/`childHandler` and `option`/`childOption` clearly.
- [ ] Announce readiness only after the bind future succeeds.
- [ ] Place codecs, framing, TLS, and authentication in the **child pipeline** in the right order.
- [ ] Separate blocking/heavy operations from worker event loops.
- [ ] Handle EOF, decode errors, timeouts, and disconnects per child.
- [ ] Use `ChannelFuture`/listeners to handle asynchronous write operations.
- [ ] Bound active connections, frame sizes, outbound buffers, and task queues.
- [ ] When retaining `ByteBuf` past a callback, manage reference counting with clear ownership.
- [ ] Monitor accept errors, active child counts, event-loop latency, TLS failures, and backpressure.
- [ ] On shutdown, stop accepting, drain/close children, and shut down boss/worker groups.
- [ ] Test pipelines with `EmbeddedChannel` and accept/registration paths with real-socket integration tests.

**Key takeaway:** `ServerBootstrap` organizes two lines of responsibility: **the parent Channel handled by the boss EventLoop accepts connections**, while **child Channels are registered to worker EventLoops to process data**. Each child has its own pipeline, state, and lifecycle, while sharing I/O resources with other children. Understanding this boundary is fundamental to designing Netty servers that scale, control memory, isolate errors locally, and shut down cleanly.
