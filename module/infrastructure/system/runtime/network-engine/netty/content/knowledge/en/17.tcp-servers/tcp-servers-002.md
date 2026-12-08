# Dedicated Pipeline per Accepted Connection

## 1. Why Does Each TCP Connection Need Its Own Pipeline?

A Netty TCP server typically opens one listening socket to accept connections from many clients. Each accepted connection creates a **child Channel** with its own state, request stream, timeouts, codec, and lifecycle.

For example, a server serving three clients simultaneously:

- Client A is sending a DATA request and awaiting a response.
- Client B is sending PING.
- Client C has connected but has not sent data yet, requiring an idle timeout.

The three clients must not share a mutable variable like `currentRequest`, a decoder accumulating bytes, or a handler storing per-connection session state. Each child Channel has its own **ChannelPipeline**, initialized when the connection is accepted. Handlers can be instantiated separately per Channel; some stateless and thread-safe handlers can be intentionally shared.

The lesson **"Dedicated Pipeline per Accepted Connection"** belongs to the **TCP server** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module focuses on building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, `ChannelPipeline`, handlers, codecs, TCP/UDP transports, managing `ByteBuf`/reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

After this lesson, you can:

- Distinguish the listening Channel (parent) from an accepted connection Channel (child).
- Use `ServerBootstrap.childHandler()` and `ChannelInitializer` to install a pipeline per connection.
- Understand inbound/outbound pipelines and handler ordering.
- Decide which handlers must be instantiated per Channel and which can be shared using `@Sharable`.
- Store session/connection state on the right Channel and clean up according to lifecycle.
- Understand how an EventLoop handles multiple Channels and avoid race conditions when offloading.
- Integrate TLS, framing, encoder/decoder, and business handlers.
- Apply backpressure, timeouts, graceful shutdown, and test pipeline isolation.

## 2. Parent Channel and Child Channel in a Netty Server

### 2.1. One Listening Socket Accepts Many Connections

```mermaid
flowchart TD
    C1["TCP client A"] --> L["Listening ServerChannel<br/>parent"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> A["Accepted child Channel A"]
    L --> B["Accepted child Channel B"]
    L --> C["Accepted child Channel C"]
    A --> PA["Pipeline A<br/>decoder A → handler A"]
    B --> PB["Pipeline B<br/>decoder B → handler B"]
    C --> PC["Pipeline C<br/>decoder C → handler C"]
```

The server has one parent Channel representing the listening socket. When the OS signals a new connection, Netty accepts that socket and creates a child Channel. Each child Channel represents a specific TCP connection and has:

- Its own `ChannelPipeline`.
- Its own `ChannelConfig`, including child options.
- Its own `Channel` lifecycle: active, inactive, close.
- An assigned `EventLoop` to process I/O and callbacks.
- Its own decoder buffer/cumulation and connection state.
- Its own remote/local addresses.

A server can have thousands of child Channels without creating a Java thread for each connection. Multiple child Channels are typically registered on the same EventLoop in the worker group.

### 2.2. `handler()` and `childHandler()` Are Different

`ServerBootstrap` provides two easily confused configuration points:

| API | Applies to | Use when |
| --- | --- | --- |
| `handler(...)` | Parent listening Channel. | Observing/controlling the server socket, accept lifecycle, or server-side logging. |
| `childHandler(...)` | Each accepted child Channel. | Installing TLS, codecs, idle handlers, authentication, and the client business pipeline. |
| `option(...)` | Parent Channel options. | E.g., `SO_BACKLOG` for the accept queue. |
| `childOption(...)` | Child Channel options. | E.g., `TCP_NODELAY`, `SO_KEEPALIVE`, write watermark. |

Do not put an application decoder into the parent pipeline and expect it to process bytes from all clients. Application bytes travel on child Channels. The parent mainly receives accept events and manages the listening socket.

### 2.3. Boss Group and Worker Group

A NIO server typically has two EventLoop groups:

- **Boss EventLoopGroup:** receives/accepts connections on the parent listening Channel.
- **Worker EventLoopGroup:** registers and handles I/O for accepted child Channels.

The boss group usually has fewer threads than the worker group. The worker group is not thread-per-connection; a single worker EventLoop can serve many Channels. Optimal thread count depends on CPU, workload, blocking behavior, and transport.

## 3. `childHandler` and ChannelInitializer

### 3.1. ChannelInitializer Is the Pipeline Assembly Point for Each Child

`ChannelInitializer<SocketChannel>` is passed to `ServerBootstrap.childHandler(...)`. When a child Channel is registered, Netty invokes `initChannel(ch)` to install the required handlers into that child's pipeline.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new ConnectionHandler());
    }
}
```

`ChannelInitializer` can be attached to the bootstrap and used to initialize many child Channels. It is a shared bootstrap mechanism; **handlers with per-connection state should be newly created inside each `initChannel` call**.

The same `ChannelInitializer` instance can be used on the bootstrap because the initializer is designed to initialize each Channel once. That rule does not apply to every handler in the pipeline: handlers generally must have separate instances unless designed to be thread-safe and annotated with `@Sharable`.

### 3.2. Pipeline Is Created Automatically with the Channel

There is no need to `new ChannelPipeline()` manually or store a global pipeline. Each Channel owns its pipeline; calling `ch.pipeline()` retrieves the pipeline belonging to that Channel.

```mermaid
sequenceDiagram
    participant OS as OS listen socket
    participant S as Netty parent Channel
    participant I as ChannelInitializer
    participant P as Child ChannelPipeline
    participant H as ConnectionHandler

    OS->>S: New connection arrives
    S->>S: accept socket
    S->>I: Initialize accepted child Channel
    I->>P: initChannel(child)
    I->>P: addLast(handler instances)
    P->>H: Register handler
    Note over P,H: Channel has its own pipeline and state
    P->>H: channelActive / channelRead
```

The initializer runs once for each Channel it initializes; Netty manages completing initialization and removing the initializer from the pipeline after setup. Handlers added to the pipeline receive lifecycle and I/O events in pipeline order.

### 3.3. Do Not Initialize the Pipeline per Request

A TCP connection can send thousands of requests before closing. The pipeline is typically installed **once for the lifetime of the connection**, not recreated for each request. Each request is a message flowing through the existing handlers.

If the protocol requires changing state after authentication, handlers can be purposefully added/removed using `pipeline.addAfter()`, `pipeline.remove()`, or state transitions; ensure mutations happen on the right EventLoop and avoid creating duplicate handler copies unnecessarily.

## 4. Implementing a TCP Server with Parent and Child Pipelines

### 4.1. Basic Complete Bootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void main(String[] args) throws InterruptedException {
        int port = 9000;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 256)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new TcpChildInitializer());

            ChannelFuture bindFuture = bootstrap.bind(port).sync();
            Channel serverChannel = bindFuture.channel();

            // Wait for server socket closure on the main thread.
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully();
            workerGroup.shutdownGracefully();
        }
    }
}
```

The `sync()` calls here run on the main thread coordinating the server. Do not call `sync()` or `await()` from the EventLoop handling the Channel itself, as it can block the I/O thread and cause deadlock.

`SO_BACKLOG` is a parent listening socket option. `TCP_NODELAY`, `SO_KEEPALIVE`, and write watermark are example child options; specific values should be based on workload and OS.

### 4.2. Child Initializer Creating Fresh Handlers

```java
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.timeout.IdleStateHandler;

import java.util.concurrent.TimeUnit;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("idle", new IdleStateHandler(
            60, 0, 0, TimeUnit.SECONDS));

        p.addLast("frameDecoder", new RequestFrameDecoder());
        p.addLast("messageDecoder", new RequestDecoder());
        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
        p.addLast("messageEncoder", new ResponseEncoder());

        // Stateful connection handler: create a new instance for this child.
        p.addLast("connection", createConnectionHandler());
        p.addLast("protocolErrors", new ProtocolErrorHandler());
    }

    static ConnectionHandler createConnectionHandler() {
        return new ConnectionHandler();
    }
}
```

This is an illustrative pipeline. `RequestFrameDecoder`, `RequestDecoder`, `ResponseEncoder`, and `ConnectionHandler` are project-provided protocol/application classes; ensure the frame decoder enforces size limits and the encoder matches the exact wire format. `LengthFieldPrepender(4)` is placed before `ResponseEncoder` in the pipeline so outbound traversal from `ConnectionHandler` passes through the encoder first, and then prepends the length.

### 4.3. Child Pipelines Can Be Customized per Configuration

If the server supports multiple protocols/profiles, the initializer can select a pipeline based on the listener or known configuration. Do not trust a single peer-sent byte to arbitrarily enable dangerous handlers or alter security policies. Protocol selection needs explicit negotiation, timeout bounds, and must never leave the parser in an ambiguous state.

## 5. Inbound and Outbound Flow in Opposite Directions

### 5.1. Inbound Events: HEAD to TAIL

When a child Channel receives bytes:

1. Transport reads bytes into a buffer.
2. Inbound handlers receive events sequentially from HEAD to TAIL.
3. The frame decoder accumulates and emits complete frames.
4. The message decoder produces domain objects.
5. The business handler processes the message.

An inbound handler wanting to pass the message to the next handler calls `ctx.fireChannelRead(msg)`. If a handler consumes the message, it must follow the ownership rules of the handler base class used.

### 5.2. Outbound Operations: Flow Backward Toward HEAD

When the business handler calls `ctx.writeAndFlush(response)`, outbound traversal starts from that context and moves toward HEAD. Given the pipeline:

```text
HEAD
  SslHandler
  LengthFieldPrepender
  ResponseEncoder
  ConnectionHandler
TAIL
```

Outbound from `ConnectionHandler` flows in order:

1. `ResponseEncoder`: response object → ByteBuf.
2. `LengthFieldPrepender`: adds the length header.
3. `SslHandler`: encrypts plaintext into TLS records.
4. Transport writes bytes.

If outbound handlers are added in the wrong position, writes can bypass the encoder or TLS. Inbound handlers and outbound handlers can coexist in one pipeline; each type only processes events in its corresponding direction.

### 5.3. `ctx.write()` and `channel.write()` Have Different Starting Points

- `ctx.writeAndFlush(msg)` starts outbound traversal from the current context, moving toward handlers on the HEAD side.
- `channel.writeAndFlush(msg)` starts from the tail of the pipeline, moving backward toward HEAD.

Therefore, an encoder placed before the business handler is traversed when `ctx.writeAndFlush()` is called from the business handler. With `channel.writeAndFlush()`, the entire outbound pipeline is traversed from the tail. Draw the traversal direction and test pipeline order rather than relying on handler names.

```mermaid
flowchart LR
    subgraph Inbound["Inbound: HEAD → TAIL"]
      A["TLS decrypt"] --> B["Frame decoder"] --> C["Message decoder"] --> D["Business handler"]
    end
    subgraph Outbound["Outbound: TAIL → HEAD"]
      E["Business write"] --> F["Message encoder"] --> G["Length prepender"] --> H["TLS encrypt"] --> I["Socket"]
    end
```

## 6. Which Handlers Must Be Created Fresh, Which Can Be Shared?

### 6.1. Handlers with Per-Connection State Must Have Separate Instances

For example, a handler keeping a connection's request count:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ConnectionHandler
        extends SimpleChannelInboundHandler<Request> {

    private long requestsSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Request request) {
        requestsSeen++;

        Response response = handle(request);
        ctx.writeAndFlush(response);
    }

    private Response handle(Request request) {
        return new Response(request.id(), "OK");
    }
}
```

`requestsSeen` is mutable state of a single connection. If the same `ConnectionHandler` instance is used across multiple child Channels, connections will write to the same variable; they can execute concurrently on multiple EventLoop threads and cause a race condition. The right approach is `new ConnectionHandler()` inside `initChannel()`.

### 6.2. Why Re-adding the Same Non-Sharable Handler Throws an Error

Netty handlers by default cannot be shared across pipelines. If the same non-sharable instance has already been added to pipeline A and is then added to pipeline B, Netty typically throws `ChannelPipelineException`. This rule prevents a handler with internal state from being attached simultaneously to multiple Channels.

Do not work around the error by adding custom flags or swallowing exceptions. Create a separate instance per Channel or only share a handler when it is genuinely safe.

### 6.3. `@Sharable` Is for Stateless/Thread-Safe Handlers

A handler can be annotated with `@ChannelHandler.Sharable` when the same instance is designed to be added to multiple pipelines. Practical conditions:

- Holds no per-connection mutable state in fields.
- If shared counters exist, uses appropriate atomic/concurrent primitives.
- Does not store the latest `ChannelHandlerContext` in a shared field.
- Does not retain inbound `ByteBuf` across callbacks without proper ownership transfer.
- Shared dependencies must also be thread-safe.

Example of a stateless metrics handler:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedMetricsHandler
        extends ChannelInboundHandlerAdapter {

    private final LongAdder inboundEvents = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundEvents.increment();
        ctx.fireChannelRead(msg);
    }

    public long inboundEvents() {
        return inboundEvents.sum();
    }
}
```

Such an instance can be shared as long as no per-channel state is added to fields. `LongAdder` suits high-contention counters; it does not provide transactions or an exact instantaneous snapshot across multiple updates.

### 6.4. Do Not Add `@Sharable` Just to Avoid Object Allocation

The annotation does not automatically make a handler thread-safe, serialize callbacks, or isolate state. It only declares that the instance may be shared. If a handler holds decoder state, its own pending request map, per-connection timeouts, or buffer references, re-evaluate the design before sharing.

## 7. Dedicated State per Connection

### 7.1. Use Channel Attributes for State Tied to a Channel

One option is `AttributeKey`:

```java
import io.netty.util.AttributeKey;

public final class ConnectionAttributes {
    private ConnectionAttributes() {}

    public static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("netty.connection.state");
}
```

In the initializer:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.attr(ConnectionAttributes.STATE)
      .set(new ConnectionState());

    ch.pipeline().addLast(new ConnectionHandler());
}
```

In the handler:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) throws Exception {
    ConnectionState state =
        ctx.channel().attr(ConnectionAttributes.STATE).get();

    state.markConnected();
    ctx.fireChannelActive();
}
```

Attributes belong to the Channel so A and B have separate values. `AttributeKey` is the shared identifier; the **state value** is the object created per child.

### 7.2. Handler Fields or Channel Attributes?

| Storage approach | When appropriate | Notes |
| --- | --- | --- |
| Field in a per-Channel handler instance | The handler owns the state and its lifecycle. | Handler must be created fresh for each child. |
| Channel attribute | State needs to be accessed by multiple handlers or code holding the Channel. | Use static keys; manage cleanup explicitly. |
| External session store | State needs to be shared across services/replicas or survive disconnects. | Requires TTL, consistency, ownership, and security. |
| Static mutable map keyed by Channel ID | Only with clear justification and solid lifecycle/eviction. | Prone to leaks, races, and stale entries; prefer Channel attributes for connection-only state. |

Do not store everything in attributes just because you can. Small state tied to a single handler and not needed elsewhere can live directly in a field of a per-Channel handler instance.

### 7.3. Do Not Store ByteBuf Long-Term as Session State

If state needs to hold a payload across callbacks, copy it into domain data or retain the ByteBuf with an explicit cleanup path. A Channel attribute holding a ByteBuf does not automatically release when the Channel closes. Clean up references in `channelInactive()`/`handlerRemoved()` and on timeout/cancel.

## 8. Child Channel and Handler Lifecycle

### 8.1. Important Events

| Event/callback | Meaning | Typical action |
| --- | --- | --- |
| `handlerAdded()` | Handler is added to the pipeline. | Initialize resources needed by the handler. |
| `channelRegistered()` | Channel is registered with an EventLoop. | Forward event if overridden. |
| `channelActive()` | Connection is active. | Initialize session, start handshake/ready state. |
| `channelRead()` / `channelRead0()` | Inbound message arrives. | Parse/dispatch quickly, do not block. |
| `channelReadComplete()` | A read batch finishes. | Can flush/coordinate read policy. |
| `channelWritabilityChanged()` | Writable status changed. | Pause/resume producer. |
| `userEventTriggered()` | User-defined event, e.g., idle event. | Handle timeout/heartbeat. |
| `channelInactive()` | Connection is no longer active. | Clean up session, pending tasks/references. |
| `handlerRemoved()` | Handler leaves the pipeline. | Clean up handler-owned resources. |
| `exceptionCaught()` | Exception travels through the pipeline. | Controlled logging, fail requests, or close. |

A handler overriding an event must call `ctx.fire...()` if it wants to forward it to subsequent handlers. Omitting forwarding can intentionally consume the event, but must be an explicit decision.

### 8.2. Cleanup Should Be Idempotent

A connection can close due to peer disconnect, idle timeout, TLS failure, protocol error, or server shutdown. Multiple branches may race to finish cleanup. Design cleanup to be idempotent:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    try {
        cleanupConnectionState(ctx.channel());
    } finally {
        ctx.fireChannelInactive();
    }
}

private void cleanupConnectionState(Channel channel) {
    ConnectionState state =
        channel.attr(ConnectionAttributes.STATE).getAndSet(null);

    if (state != null) {
        state.closeOnce();
    }
}
```

`closeOnce()` must be designed so it never frees the same resource twice. If a worker thread may concurrently complete a request, use appropriate concurrency primitives/state transitions or dispatch cleanup back to the Channel's EventLoop.

### 8.3. Cancel Timers and Tasks

If a connection has a scheduled heartbeat or request deadline, keep the scheduled future handle in the state and cancel it on close. Worker tasks need a timeout/cancellation policy; a callback arriving after `channelInactive()` must check that the Channel is still active and the request is still valid before writing.

Do not keep Channels/ConnectionStates in a global map indefinitely after disconnect. If historical metrics are needed, move the necessary data into aggregate counters and delete the session state.
# Dedicated Pipeline per Accepted Connection

## 1. Why Does Each TCP Connection Need Its Own Pipeline?

A Netty TCP server typically opens one listening socket to accept connections from many clients. Each accepted connection creates a **child Channel** with its own state, request stream, timeouts, codec, and lifecycle.

For example, a server serving three clients simultaneously:

- Client A is sending a DATA request and awaiting a response.
- Client B is sending PING.
- Client C has connected but has not sent data yet, requiring an idle timeout.

The three clients must not share a mutable variable like `currentRequest`, a decoder accumulating bytes, or a handler storing per-connection session state. Each child Channel has its own **ChannelPipeline**, initialized when the connection is accepted. Handlers can be instantiated separately per Channel; some stateless and thread-safe handlers can be intentionally shared.

The lesson **"Dedicated Pipeline per Accepted Connection"** belongs to the **TCP server** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module focuses on building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, `ChannelPipeline`, handlers, codecs, TCP/UDP transports, managing `ByteBuf`/reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

After this lesson, you can:

- Distinguish the listening Channel (parent) from an accepted connection Channel (child).
- Use `ServerBootstrap.childHandler()` and `ChannelInitializer` to install a pipeline per connection.
- Understand inbound/outbound pipelines and handler ordering.
- Decide which handlers must be instantiated per Channel and which can be shared using `@Sharable`.
- Store session/connection state on the right Channel and clean up according to lifecycle.
- Understand how an EventLoop handles multiple Channels and avoid race conditions when offloading.
- Integrate TLS, framing, encoder/decoder, and business handlers.
- Apply backpressure, timeouts, graceful shutdown, and test pipeline isolation.

## 2. Parent Channel and Child Channel in a Netty Server

### 2.1. One Listening Socket Accepts Many Connections

```mermaid
flowchart TD
    C1["TCP client A"] --> L["Listening ServerChannel<br/>parent"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> A["Accepted child Channel A"]
    L --> B["Accepted child Channel B"]
    L --> C["Accepted child Channel C"]
    A --> PA["Pipeline A<br/>decoder A → handler A"]
    B --> PB["Pipeline B<br/>decoder B → handler B"]
    C --> PC["Pipeline C<br/>decoder C → handler C"]
```

The server has one parent Channel representing the listening socket. When the OS signals a new connection, Netty accepts that socket and creates a child Channel. Each child Channel represents a specific TCP connection and has:

- Its own `ChannelPipeline`.
- Its own `ChannelConfig`, including child options.
- Its own `Channel` lifecycle: active, inactive, close.
- An assigned `EventLoop` to process I/O and callbacks.
- Its own decoder buffer/cumulation and connection state.
- Its own remote/local addresses.

A server can have thousands of child Channels without creating a Java thread for each connection. Multiple child Channels are typically registered on the same EventLoop in the worker group.

### 2.2. `handler()` and `childHandler()` Are Different

`ServerBootstrap` provides two easily confused configuration points:

| API | Applies to | Use when |
| --- | --- | --- |
| `handler(...)` | Parent listening Channel. | Observing/controlling the server socket, accept lifecycle, or server-side logging. |
| `childHandler(...)` | Each accepted child Channel. | Installing TLS, codecs, idle handlers, authentication, and the client business pipeline. |
| `option(...)` | Parent Channel options. | E.g., `SO_BACKLOG` for the accept queue. |
| `childOption(...)` | Child Channel options. | E.g., `TCP_NODELAY`, `SO_KEEPALIVE`, write watermark. |

Do not put an application decoder into the parent pipeline and expect it to process bytes from all clients. Application bytes travel on child Channels. The parent mainly receives accept events and manages the listening socket.

### 2.3. Boss Group and Worker Group

A NIO server typically has two EventLoop groups:

- **Boss EventLoopGroup:** receives/accepts connections on the parent listening Channel.
- **Worker EventLoopGroup:** registers and handles I/O for accepted child Channels.

The boss group usually has fewer threads than the worker group. The worker group is not thread-per-connection; a single worker EventLoop can serve many Channels. Optimal thread count depends on CPU, workload, blocking behavior, and transport.

## 3. `childHandler` and ChannelInitializer

### 3.1. ChannelInitializer Is the Pipeline Assembly Point for Each Child

`ChannelInitializer<SocketChannel>` is passed to `ServerBootstrap.childHandler(...)`. When a child Channel is registered, Netty invokes `initChannel(ch)` to install the required handlers into that child's pipeline.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new ConnectionHandler());
    }
}
```

`ChannelInitializer` can be attached to the bootstrap and used to initialize many child Channels. It is a shared bootstrap mechanism; **handlers with per-connection state should be newly created inside each `initChannel` call**.

### 3.2. Pipeline Is Created Automatically with the Channel

There is no need to `new ChannelPipeline()` manually or store a global pipeline. Each Channel owns its pipeline; calling `ch.pipeline()` retrieves the pipeline belonging to that Channel.

```mermaid
sequenceDiagram
    participant OS as OS listen socket
    participant S as Netty parent Channel
    participant I as ChannelInitializer
    participant P as Child ChannelPipeline
    participant H as ConnectionHandler

    OS->>S: New connection arrives
    S->>S: accept socket
    S->>I: Initialize accepted child Channel
    I->>P: initChannel(child)
    I->>P: addLast(handler instances)
    P->>H: Register handler
    Note over P,H: Channel has its own pipeline and state
    P->>H: channelActive / channelRead
```

The initializer runs once for each Channel it initializes; Netty manages completing initialization and removing the initializer from the pipeline after setup. Handlers added to the pipeline receive lifecycle and I/O events in pipeline order.

### 3.3. Do Not Initialize the Pipeline per Request

A TCP connection can send thousands of requests before closing. The pipeline is typically installed **once for the lifetime of the connection**, not recreated for each request. Each request is a message flowing through the existing handlers.

If the protocol requires changing state after authentication, handlers can be purposefully added/removed using `pipeline.addAfter()`, `pipeline.remove()`, or state transitions; ensure mutations happen on the right EventLoop and avoid creating duplicate handler copies unnecessarily.

## 4. Implementing a TCP Server with Parent and Child Pipelines

### 4.1. Basic Complete Bootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void main(String[] args) throws InterruptedException {
        int port = 9000;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 256)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new TcpChildInitializer());

            ChannelFuture bindFuture = bootstrap.bind(port).sync();
            Channel serverChannel = bindFuture.channel();

            // Wait for server socket closure on the main thread.
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully();
            workerGroup.shutdownGracefully();
        }
    }
}
```

The `sync()` calls here run on the main thread coordinating the server. Do not call `sync()` or `await()` from the EventLoop handling the Channel itself, as it can block the I/O thread and cause deadlock.

`SO_BACKLOG` is a parent listening socket option. `TCP_NODELAY`, `SO_KEEPALIVE`, and write watermark are example child options; specific values should be based on workload and OS.

### 4.2. Child Initializer Creating Fresh Handlers

```java
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.timeout.IdleStateHandler;

import java.util.concurrent.TimeUnit;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("idle", new IdleStateHandler(
            60, 0, 0, TimeUnit.SECONDS));

        p.addLast("frameDecoder", new RequestFrameDecoder());
        p.addLast("messageDecoder", new RequestDecoder());
        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
        p.addLast("messageEncoder", new ResponseEncoder());

        // Stateful connection handler: create a new instance for this child.
        p.addLast("connection", new ConnectionHandler());
        p.addLast("protocolErrors", new ProtocolErrorHandler());
    }
}
```

This is an illustrative pipeline. `RequestFrameDecoder`, `RequestDecoder`, `ResponseEncoder`, and `ConnectionHandler` are project-provided protocol/application classes; ensure the frame decoder enforces size limits and the encoder matches the exact wire format. `LengthFieldPrepender(4)` is placed before `ResponseEncoder` in the pipeline so outbound traversal from `ConnectionHandler` passes through the encoder first, and then prepends the length.

### 4.3. Child Pipelines Can Be Customized per Configuration

If the server supports multiple protocols/profiles, the initializer can select a pipeline based on the listener or known configuration. Do not trust a single peer-sent byte to arbitrarily enable dangerous handlers or alter security policies. Protocol selection needs explicit negotiation, timeout bounds, and must never leave the parser in an ambiguous state.

## 5. Inbound and Outbound Flow in Opposite Directions

### 5.1. Inbound Events: HEAD to TAIL

When a child Channel receives bytes:

1. Transport reads bytes into a buffer.
2. Inbound handlers receive events sequentially from HEAD to TAIL.
3. The frame decoder accumulates and emits complete frames.
4. The message decoder produces domain objects.
5. The business handler processes the message.

An inbound handler wanting to pass the message to the next handler calls `ctx.fireChannelRead(msg)`. If a handler consumes the message, it must follow the ownership rules of the handler base class used.

### 5.2. Outbound Operations: Flow Backward Toward HEAD

When the business handler calls `ctx.writeAndFlush(response)`, outbound traversal starts from that context and moves toward HEAD. Given the pipeline:

```text
HEAD
  SslHandler
  LengthFieldPrepender
  ResponseEncoder
  ConnectionHandler
TAIL
```

Outbound from `ConnectionHandler` flows in order:

1. `ResponseEncoder`: response object → ByteBuf.
2. `LengthFieldPrepender`: adds the length header.
3. `SslHandler`: encrypts plaintext into TLS records.
4. Transport writes bytes.

If outbound handlers are added in the wrong position, writes can bypass the encoder or TLS. Inbound handlers and outbound handlers can coexist in one pipeline; each type only processes events in its corresponding direction.

### 5.3. `ctx.write()` and `channel.write()` Have Different Starting Points

- `ctx.writeAndFlush(msg)` starts outbound traversal from the current context, moving toward handlers on the HEAD side.
- `channel.writeAndFlush(msg)` starts from the tail of the pipeline, moving backward toward HEAD.

Therefore, an encoder placed before the business handler is traversed when `ctx.writeAndFlush()` is called from the business handler. With `channel.writeAndFlush()`, the entire outbound pipeline is traversed from the tail. Draw the traversal direction and test pipeline order rather than relying on handler names.

```mermaid
flowchart LR
    subgraph Inbound["Inbound: HEAD → TAIL"]
      A["TLS decrypt"] --> B["Frame decoder"] --> C["Message decoder"] --> D["Business handler"]
    end
    subgraph Outbound["Outbound: TAIL → HEAD"]
      E["Business write"] --> F["Message encoder"] --> G["Length prepender"] --> H["TLS encrypt"] --> I["Socket"]
    end
```

## 6. Which Handlers Must Be Created Fresh, Which Can Be Shared?

### 6.1. Handlers with Per-Connection State Must Have Separate Instances

For example, a handler keeping a connection's request count:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ConnectionHandler
        extends SimpleChannelInboundHandler<Request> {

    private long requestsSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Request request) {
        requestsSeen++;

        Response response = handle(request);
        ctx.writeAndFlush(response);
    }

    private Response handle(Request request) {
        return new Response(request.id(), "OK");
    }
}
```

`requestsSeen` is mutable state of a single connection. If the same `ConnectionHandler` instance is used across multiple child Channels, connections will write to the same variable; they can execute concurrently on multiple EventLoop threads and cause a race condition. The right approach is `new ConnectionHandler()` inside `initChannel()`.

### 6.2. Why Re-adding the Same Non-Sharable Handler Throws an Error

Netty handlers by default cannot be shared across pipelines. If the same non-sharable instance has already been added to pipeline A and is then added to pipeline B, Netty typically throws `ChannelPipelineException`. This rule prevents a handler with internal state from being attached simultaneously to multiple Channels.

Do not work around the error by adding custom flags or swallowing exceptions. Create a separate instance per Channel or only share a handler when it is genuinely safe.

### 6.3. `@Sharable` Is for Stateless/Thread-Safe Handlers

A handler can be annotated with `@ChannelHandler.Sharable` when the same instance is designed to be added to multiple pipelines. Practical conditions:

- Holds no per-connection mutable state in fields.
- If shared counters exist, uses appropriate atomic/concurrent primitives.
- Does not store the latest `ChannelHandlerContext` in a shared field.
- Does not retain inbound `ByteBuf` across callbacks without proper ownership transfer.
- Shared dependencies must also be thread-safe.

Example of a stateless metrics handler:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedMetricsHandler
        extends ChannelInboundHandlerAdapter {

    private final LongAdder inboundEvents = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundEvents.increment();
        ctx.fireChannelRead(msg);
    }

    public long inboundEvents() {
        return inboundEvents.sum();
    }
}
```

Such an instance can be shared as long as no per-channel state is added to fields. `LongAdder` suits high-contention counters; it does not provide transactions or an exact instantaneous snapshot across multiple updates.

### 6.4. Do Not Add `@Sharable` Just to Avoid Object Allocation

The annotation does not automatically make a handler thread-safe, serialize callbacks, or isolate state. It only declares that the instance may be shared. If a handler holds decoder state, its own pending request map, per-connection timeouts, or buffer references, re-evaluate the design before sharing.

## 7. Dedicated State per Connection

### 7.1. Use Channel Attributes for State Tied to a Channel

One option is `AttributeKey`:

```java
import io.netty.util.AttributeKey;

public final class ConnectionAttributes {
    private ConnectionAttributes() {}

    public static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("netty.connection.state");
}
```

In the initializer:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.attr(ConnectionAttributes.STATE)
      .set(new ConnectionState());

    ch.pipeline().addLast(new ConnectionHandler());
}
```

In the handler:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) throws Exception {
    ConnectionState state =
        ctx.channel().attr(ConnectionAttributes.STATE).get();

    state.markConnected();
    ctx.fireChannelActive();
}
```

Attributes belong to the Channel so A and B have separate values. `AttributeKey` is the shared identifier; the **state value** is the object created per child.

### 7.2. Handler Fields or Channel Attributes?

| Storage approach | When appropriate | Notes |
| --- | --- | --- |
| Field in a per-Channel handler instance | The handler owns the state and its lifecycle. | Handler must be created fresh for each child. |
| Channel attribute | State needs to be accessed by multiple handlers or code holding the Channel. | Use static keys; manage cleanup explicitly. |
| External session store | State needs to be shared across services/replicas or survive disconnects. | Requires TTL, consistency, ownership, and security. |
| Static mutable map keyed by Channel ID | Only with clear justification and solid lifecycle/eviction. | Prone to leaks, races, and stale entries; prefer Channel attributes for connection-only state. |

Do not store everything in attributes just because you can. Small state tied to a single handler and not needed elsewhere can live directly in a field of a per-Channel handler instance.

### 7.3. Do Not Store ByteBuf Long-Term as Session State

If state needs to hold a payload across callbacks, copy it into domain data or retain the ByteBuf with an explicit cleanup path. A Channel attribute holding a ByteBuf does not automatically release when the Channel closes. Clean up references in `channelInactive()`/`handlerRemoved()` and on timeout/cancel.

## 8. Child Channel and Handler Lifecycle

### 8.1. Important Events

| Event/callback | Meaning | Typical action |
| --- | --- | --- |
| `handlerAdded()` | Handler is added to the pipeline. | Initialize resources needed by the handler. |
| `channelRegistered()` | Channel is registered with an EventLoop. | Forward event if overridden. |
| `channelActive()` | Connection is active. | Initialize session, start handshake/ready state. |
| `channelRead()` / `channelRead0()` | Inbound message arrives. | Parse/dispatch quickly, do not block. |
| `channelReadComplete()` | A read batch finishes. | Can flush/coordinate read policy. |
| `channelWritabilityChanged()` | Writable status changed. | Pause/resume producer. |
| `userEventTriggered()` | User-defined event, e.g., idle event. | Handle timeout/heartbeat. |
| `channelInactive()` | Connection is no longer active. | Clean up session, pending tasks/references. |
| `handlerRemoved()` | Handler leaves the pipeline. | Clean up handler-owned resources. |
| `exceptionCaught()` | Exception travels through the pipeline. | Controlled logging, fail requests, or close. |

A handler overriding an event must call `ctx.fire...()` if it wants to forward it to subsequent handlers. Omitting forwarding can intentionally consume the event, but must be an explicit decision.

### 8.2. Cleanup Should Be Idempotent

A connection can close due to peer disconnect, idle timeout, TLS failure, protocol error, or server shutdown. Multiple branches may race to finish cleanup. Design cleanup to be idempotent:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    try {
        cleanupConnectionState(ctx.channel());
    } finally {
        ctx.fireChannelInactive();
    }
}

private void cleanupConnectionState(Channel channel) {
    ConnectionState state =
        channel.attr(ConnectionAttributes.STATE).getAndSet(null);

    if (state != null) {
        state.closeOnce();
    }
}
```

`closeOnce()` must be designed so it never frees the same resource twice. If a worker thread may concurrently complete a request, use appropriate concurrency primitives/state transitions or dispatch cleanup back to the Channel's EventLoop.

### 8.3. Cancel Timers and Tasks

If a connection has a scheduled heartbeat or request deadline, keep the scheduled future handle in the state and cancel it on close. Worker tasks need a timeout/cancellation policy; a callback arriving after `channelInactive()` must check that the Channel is still active and the request is still valid before writing.

Do not keep Channels/ConnectionStates in a global map indefinitely after disconnect. If historical metrics are needed, move the necessary data into aggregate counters and delete the session state.

## 9. EventLoop, Thread-Safety, and Sharing Handlers

### 9.1. One Channel Is Typically Bound to One EventLoop

When a child Channel is registered, Netty selects an EventLoop from the worker group. I/O events and handler callbacks of the Channel are typically executed sequentially on that EventLoop. Therefore, mutable state belonging solely to the Channel can be updated sequentially if all accesses occur on the right EventLoop.

This does **not** mean every Channel uses the same thread. Channel A and Channel B can reside on two different EventLoop threads.

### 9.2. Shared Handlers Can Receive Concurrent Callbacks

If a `@Sharable` handler instance is added to multiple Channels, callbacks for Channel A and B can run concurrently on different EventLoops. Hence, shared fields must be thread-safe or immutable.

Conversely, a per-channel handler does not need to synchronize every field if all state accesses happen solely on that Channel's EventLoop. If offloading to worker threads or accessing from a management thread, this assumption no longer holds.

### 9.3. Offload Blocking Work

Do not run blocking JDBC/HTTP, slow file I/O, long lock waits, or `Future.get()` in the EventLoop. Offload to a bounded executor and return to the EventLoop when updating connection state/writing:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Request request) {

    try {
        businessExecutor.execute(() -> {
            Response response;
            try {
                response = blockingService.handle(request);
            } catch (Exception error) {
                response = Response.failure(request.id());
            }

            Response completed = response;
            try {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(completed);
                    }
                });
            } catch (java.util.concurrent.RejectedExecutionException shuttingDown) {
                // EventLoop is shutting down; drop the result per policy.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        ctx.close(); // Simple overload policy example.
    }
}
```

This is an illustrative snippet: `businessExecutor` must be bounded, `blockingService` is provided by the application, `request` must be immutable or safely copied, and deadlines/cancellation must be handled. Do not retain an inbound ByteBuf for worker use without defined ownership; if the request is already decoded into an immutable POJO, offloading is simpler.

### 9.4. Use EventExecutorGroup Deliberately

Netty allows binding a handler to an `EventExecutorGroup` when adding it to the pipeline. This mechanism can move the handler's callbacks onto another executor, but does not automatically make code safe:

- An executor may be chosen per Channel for the handler; understand the semantics of the version in use.
- Callback ordering and interactions with other handlers must be verified.
- A handler shared across multiple Channels must still handle concurrency per contract.
- The executor needs resource limits and a shutdown policy.
- Heavy blocking work still needs a bounded worker pool; do not hand unbounded tasks to an unbounded executor.

Offloading is an architectural decision; merely adding an executor to the pipeline does not solve ByteBuf ownership, timeouts, or backpressure.

## 10. TLS and Codecs in Child Pipelines

### 10.1. Create a Separate SslHandler for Each Channel

`SslContext` is usually built/configured once and can be shared per Netty's contract. However, each connection needs its own `SslHandler`, created from the context:

```java
SslHandler sslHandler = sslContext.newHandler(ch.alloc());
ch.pipeline().addLast("tls", sslHandler);
```

Do not create a single `SslHandler` and attach it to multiple child pipelines. The TLS handler holds handshake/session state tied to the connection.

### 10.2. Typical TCP+TLS Pipeline

```java
ChannelPipeline p = ch.pipeline();

p.addLast("tls", sslContext.newHandler(ch.alloc()));
p.addLast("idle", new IdleStateHandler(60, 0, 0, TimeUnit.SECONDS));
p.addLast("frameDecoder", new RequestFrameDecoder());
p.addLast("messageDecoder", new RequestDecoder());
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("messageEncoder", new ResponseEncoder());
p.addLast("connection", new ConnectionHandler());
p.addLast("errors", new ProtocolErrorHandler());
```

Inbound: TLS decrypt → idle/frame/message decoder → business handler. Outbound from connection handler: response encoder → length prepender → TLS encrypt → socket. Codec class names here represent application implementations.

### 10.3. Handshake and Application Readiness

A child Channel can become active before the TLS handshake finishes. If the protocol only permits business messages after the handshake, track `sslHandler.handshakeFuture()` and authentication state. Handle handshake timeout/failure, client-side certificate/hostname validation, and do not treat `channelActive()` alone as peer authentication.

### 10.4. Pipelines Can Add Handlers in Stages

Some servers only enable application decoders after completing protocol negotiation or authentication. Pipelines can be mutated based on state, provided you:

- Only mutate the pipeline on the Channel's EventLoop.
- Define which bytes belong to negotiation and which belong to the application protocol.
- Do not discard bytes already waiting in decoder cumulation.
- Avoid adding decoders twice or leaving old handlers holding references/sessions.
- Have a timeout if the peer does not finish negotiation.

Do not arbitrarily mutate the pipeline from a worker thread while inbound events are flowing.

## 11. Backpressure and Read Control per Child Channel

### 11.1. Write Watermarks Apply per Child Channel

Each child has its own outbound buffer and writable state. Watermarks can be configured via `childOption` or the appropriate ChannelConfig. When `channelWritabilityChanged()` reports non-writable, the producer for **that connection** needs to slow down, pause, or bound response generation.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        pauseResponsesFor(ctx.channel());
    } else {
        resumeResponsesFor(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

`pauseResponsesFor()` and `resumeResponsesFor()` are application policy. Watermarks are signals based on pending outbound bytes, not a hard cap on total heap/direct memory; code can still write further if it ignores this state.

### 11.2. AUTO_READ and Bounded Queues

When a connection's worker queue exceeds a threshold, the server can temporarily call `channel.config().setAutoRead(false)` and re-enable via `channel.config().setAutoRead(true)` when backlog subsides. Perform changes on the Channel's EventLoop and ensure a resume path exists; turning off reading without a condition to re-enable it will stall the connection.

Illustrative example when the queue drains:

```java
ctx.executor().execute(() -> {
    if (connectionQueueBelowLowWatermark(ctx.channel())) {
        ctx.channel().config().setAutoRead(true);
    }
});
```

`connectionQueueBelowLowWatermark` is application policy; avoid re-enabling reads when global quotas or server-wide queues are still overloaded.

A straightforward design:

- Limit in-flight requests per Channel and server-wide.
- Use a bounded executor queue.
- Reject or close on overload per policy.
- Bound frame size and frame reception time.
- Slow/pause responses when the child Channel is non-writable.
- Reclaim session state on close.

### 11.3. Do Not Let One Slow Client Stall Every Connection

Each child pipeline helps track separate writable/queue/timeout states. If an unbounded global queue accepts requests from all children, one slow client can still exhaust server-wide memory. Both per-connection quotas and process-wide quotas are needed.

### 11.4. Do Not Block the EventLoop Waiting for Writability

Do not use `Thread.sleep()`, `Future.get()`, or `ChannelFuture.sync()` inside a handler to wait for the outbound buffer to shrink. When a Channel is non-writable, pause the producer and resume upon receiving the writability event or when a queue-drain callback signals available capacity. Busy-waiting on an EventLoop delays every Channel sharing that thread.

## 12. Errors, Close, and Graceful Shutdown

### 12.1. Pipeline Exception Policy

A handler can catch protocol errors and close the child Channel:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ProtocolErrorHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Controlled logging, do not log sensitive payloads.
        ctx.close();
    }
}
```

In a real system, errors can be categorized into TLS, malformed frames, authentication, and business exceptions. Do not send internal stack traces or untrusted payloads directly to the peer. If a handler has handled the exception, do not forward it; if unhandled, call `ctx.fireExceptionCaught(cause)`.

### 12.2. Closing One Child Does Not Close the Server Listener

`childChannel.close()` only closes the corresponding connection. The parent listening Channel continues accepting new clients. Closing the parent Channel stops accepting; existing children may still need to be drained/closed per shutdown policy.

### 12.3. Managing the Set of Child Channels

If all connections need to be drained/closed, `ChannelGroup` can be used to track child Channels:

```java
import io.netty.channel.Channel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

private final ChannelGroup children =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

public void onChildAccepted(Channel child) {
    children.add(child);
}

// During server shutdown:
public void closeChildren() {
    children.close();
}
```

This is a conceptual example; integrate `children.add(child)` into the child's proper lifecycle and coordinate with removing closed Channels. ChannelGroup holds references to Channels for management purposes, so it does not replace connection state cleanup and should not be used as an unbounded session store.

### 12.4. Graceful Shutdown

A typical sequence:

1. Stop accepting new connections by closing the parent listening Channel.
2. Track active child Channels via `ChannelGroup` if centralized management is needed.
3. Allow in-flight requests to complete within a deadline.
4. Reject new work, cancel timers, and clean up state/references.
5. Close remaining child Channels.
6. Call `shutdownGracefully()` on boss/worker groups and the business executor.
7. Observe close futures and log timed-out requests.

Do not block an EventLoop while waiting to drain. Shutdown orchestration should run on a coordinating thread; Channel operations are scheduled onto the proper executors.

## 13. Testing Pipeline Isolation with EmbeddedChannel

`EmbeddedChannel` allows verifying handler instances, state, and event ordering without opening real sockets. Examples use JUnit 5 and Netty 4.1.x; application classes like `ConnectionHandler`/`ConnectionState` are illustrative types defined in the module.

### 13.1. Test 1 — Each Channel Receives Its Own Handler Instance

The test uses the same handler factory as the child initializer to prove each Channel gets a separate object:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelPipeline;

static void installConnectionHandlers(Channel ch) {
    ChannelPipeline p = ch.pipeline();
    p.addLast("connection", TcpChildInitializer.createConnectionHandler());
}
```

Test:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChildPipelineIsolationTest {
    @Test
    void eachChildGetsItsOwnStatefulHandler() {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            installConnectionHandlers(a);
            installConnectionHandlers(b);

            ConnectionHandler handlerA =
                a.pipeline().get(ConnectionHandler.class);
            ConnectionHandler handlerB =
                b.pipeline().get(ConnectionHandler.class);

            assertNotNull(handlerA);
            assertNotNull(handlerB);
            assertNotSame(handlerA, handlerB);
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

If the test shows the same instance, the factory/initializer is improperly sharing a stateful handler.

### 13.2. Test 2 — Independent Channel Attributes

```java
import io.netty.channel.Channel;
import io.netty.util.AttributeKey;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionAttributeTest {
    private static final AttributeKey<String> USER =
        AttributeKey.valueOf("test.user");

    @Test
    void attributesBelongToTheirOwnChannel() {
        Channel a = new EmbeddedChannel();
        Channel b = new EmbeddedChannel();

        try {
            a.attr(USER).set("alice");
            b.attr(USER).set("bob");

            assertEquals("alice", a.attr(USER).get());
            assertEquals("bob", b.attr(USER).get());
        } finally {
            a.close();
            b.close();
        }
    }
}
```

The key is shared, but each Channel holds its own value. Do not use the same mutable `ConnectionState` object as the value for all Channels.

### 13.3. Test 3 — Inbound HEAD-to-TAIL, Outbound TAIL-to-HEAD

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PipelineDirectionTest {
    @Test
    void inboundAndOutboundUseOppositeDirections() {
        List<String> events = new ArrayList<>();

        ChannelDuplexHandler head = new ChannelDuplexHandler() {
            @Override
            public void channelRead(
                    ChannelHandlerContext ctx, Object msg) {
                events.add("in-head");
                ctx.fireChannelRead(msg);
            }

            @Override
            public void write(
                    ChannelHandlerContext ctx, Object msg,
                    io.netty.channel.ChannelPromise promise) {
                events.add("out-head");
                ctx.write(msg, promise);
            }
        };

        ChannelDuplexHandler tail = new ChannelDuplexHandler() {
            @Override
            public void channelRead(
                    ChannelHandlerContext ctx, Object msg) {
                events.add("in-tail");
                ctx.fireChannelRead(msg);
            }

            @Override
            public void write(
                    ChannelHandlerContext ctx, Object msg,
                    io.netty.channel.ChannelPromise promise) {
                events.add("out-tail");
                ctx.write(msg, promise);
            }
        };

        EmbeddedChannel ch = new EmbeddedChannel(head, tail);
        try {
            ch.writeInbound("request");
            assertEquals("request", ch.readInbound());

            ch.writeOutbound("response");
            assertEquals("response", ch.readOutbound());

            assertEquals(
                Arrays.asList("in-head", "in-tail", "out-tail", "out-head"),
                events);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Inbound runs in the order handlers were added; outbound starts from TAIL and travels backward. This is why encoder/TLS placement should be verified with tests.

### 13.4. Test 4 — Closing Channel Triggers Cleanup

Create a handler with a `closed` flag or `AtomicBoolean` and override `channelInactive()`. Close the EmbeddedChannel and assert cleanup is invoked exactly once. If cleanup can be triggered from multiple paths such as timeout and disconnect, test idempotency rather than only testing a single callback.

Example testing the cleanup callback:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelCleanupTest {
    @Test
    void channelCloseTriggersCleanupOnce() {
        AtomicInteger cleanupCalls = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelInactive(ChannelHandlerContext ctx) {
                    cleanupCalls.incrementAndGet();
                    ctx.fireChannelInactive();
                }
            }
        );

        try {
            ch.close();
            assertEquals(1, cleanupCalls.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### 13.5. Limitations of EmbeddedChannel

EmbeddedChannel does not simulate socket acceptance, kernel TCP, real TLS handshakes, packet loss, or network congestion. Use it to test pipeline structure, handler ordering, state isolation, and reference counting. Use loopback/integration/load tests to verify bootstrap, multiple concurrent clients, TLS, timeouts, and real backpressure.

## 14. Common Pitfalls When Creating TCP Server Pipelines

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Clients can connect but do not receive decoded messages | Codec placed in parent `handler()`. | Use `childHandler()` for accepted Channels. |
| Client A sees Client B's state | Shared stateful handler or static mutable field. | Create fresh handler/state per child. |
| `ChannelPipelineException` when accepting second client | Adding the same non-sharable handler instance to another pipeline. | Create a new instance or prove handler is sharable. |
| Shared handler counter is wrong | `@Sharable` handler has non-thread-safe mutable fields. | Atomic/concurrent primitives or per-channel state. |
| Outbound message is not encoded | Encoder sits on the wrong side relative to write context, or missing encoder. | Check outbound traversal from context toward HEAD. |
| TLS does not encrypt response | Outbound write bypasses `SslHandler`. | Place TLS on the mandatory outbound path. |
| Idle connection leaks timers/state | Not canceling scheduled tasks on inactive. | Clean up in `channelInactive()`/`handlerRemoved()`. |
| EventLoop blocked during DB call | Blocking code runs in handler. | Offload to a bounded executor. |
| One slow client exhausts server memory | Unbounded global/per-channel queues. | Watermarks, bounded queues, quotas, timeouts. |
| Closing child stops server from accepting | Confusing child close with parent close. | Manage parent and child lifecycles separately. |
| Server shutdown hangs | Waiting on future inside EventLoop or failing to drain/cancel tasks. | Coordinate shutdown from a thread outside the EventLoop. |

## 15. Practical Exercises and Self-Check Questions

### 15.1. Exercise A — Multi-Client Bootstrap

Write a TCP server using boss/worker groups, `NioServerSocketChannel`, parent `SO_BACKLOG`, and child `TCP_NODELAY`. Use `childHandler(new ChannelInitializer<SocketChannel>...)` so each connection gets its own idle handler, frame decoder, message decoder/encoder, and business handler.

### 15.2. Exercise B — Proving Pipeline Isolation

Open at least three `EmbeddedChannel`s or three TCP clients. Give each connection its own state: request count, authenticated user, and last activity. Interleave messages from the clients and verify no state is mixed.

### 15.3. Exercise C — Classifying Sharable Handlers

Write two handlers: a stateless metrics handler using `@Sharable`, and a connection handler with a mutable counter. Prove the metrics handler can be safely shared and the connection handler must be instantiated fresh. Deliberately try adding the same non-sharable instance to two pipelines to observe the error in an isolated test.

### 15.4. Exercise D — Checking Pipeline Direction

Use `EmbeddedChannel` to record inbound/outbound order. Place an encoder, length prepender, and TLS mock/stub in order; verify responses from the business handler pass through the right encoder before reaching TLS/transport.

### 15.5. Exercise E — Per-Connection Backpressure

Create two clients: A reads responses fast, B reads slowly. Observe `isWritable()`, pending outbound bytes, and separate queues. Verify the server slows down or bounds B's responses without affecting A's state/queue.

### 15.6. Self-Check Questions

1. How do the responsibilities of the parent listening Channel differ from accepted child Channels?
2. Which Channels do `ServerBootstrap.handler()` and `childHandler()` apply to?
3. Why do application codecs typically live in the child pipeline?
4. When and for which object is `ChannelInitializer.initChannel()` called?
5. Does each child Channel have its own pipeline or share a server-wide pipeline?
6. Why does Netty not create a dedicated thread per TCP connection?
7. Which handlers require a separate instance for each connection?
8. What conditions allow a handler to be annotated with `@Sharable`?
9. Why can a shared handler be invoked concurrently from multiple EventLoop threads?
10. How is `Channel AttributeKey` shared, and where do the values belong?
11. When should handler fields be used instead of Channel attributes?
12. Which lifecycle events require cleaning up connection state?
13. Why must cleanup be idempotent?
14. In which directions do inbound events and outbound writes travel?
15. Where do `ctx.writeAndFlush()` and `channel.writeAndFlush()` differ in starting point?
16. Why must `SslHandler` be positioned properly on the outbound path?
17. When should business work be offloaded off the EventLoop?
18. Why are bounded executor queues important for multiple child Channels?
19. Does `WriteBufferWaterMark` automatically prevent all writes exceeding the threshold?
20. What resume condition is required when disabling `AUTO_READ`?
21. Does closing a child Channel close the parent listening Channel?
22. Which child connections and worker tasks must graceful shutdown handle?
23. What pipeline isolation aspects can `EmbeddedChannel` verify, and what aspects of real sockets can it not verify?

**Conclusion:** `ServerBootstrap.childHandler()` and `ChannelInitializer` are the starting points for creating a **dedicated pipeline for each accepted child Channel**. Each connection has its own handlers/state/lifecycle; only share a handler when the instance is genuinely stateless or thread-safe and properly annotated with `@Sharable`. Understanding parent/child, inbound/outbound directions, EventLoop, cleanup, TLS, and backpressure enables a TCP server to serve many concurrent clients without mixing state or stalling the entire system.
