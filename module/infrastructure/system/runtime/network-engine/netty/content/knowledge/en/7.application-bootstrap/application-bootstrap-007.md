# `handler` and `childHandler` in ServerBootstrap

> **Chapter:** Application Bootstrap  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the EventLoop.

When bootstrapping a TCP server in Netty, two of the most easily confused calls are `ServerBootstrap.handler(...)` and `ServerBootstrap.childHandler(...)`. Both take a `ChannelHandler`, yet they **attach handlers to two different Channel types**. One is the **server/listening Channel** responsible for accepting connections; the other is the **child SocketChannel** representing each accepted TCP connection.

Mixing up these two APIs can cause a server to bind successfully yet fail to decode client messages, fail to respond, or mismanage connection lifecycles. This lesson explains the exact responsibility of each, initialization ordering, interaction with boss/worker EventLoops, configuration, and practical testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **parent/server Channel** from **child/accepted Channel** in a Netty TCP server.
2. Explain which pipeline `ServerBootstrap.handler(...)` attaches to and which pipeline `ServerBootstrap.childHandler(...)` attaches to.
3. Describe the flow `bind → accept → create child Channel → register EventLoop → run child pipeline`.
4. Choose `option(...)` vs. `childOption(...)` correctly for typical socket options.
5. Configure `ServerBootstrap` with boss/worker `EventLoopGroup`s, a parent handler, and a child pipeline to build a Netty 4.x TCP echo server.
6. Understand why business handlers, decoders/encoders, `SslHandler`, and backpressure mechanisms typically belong in the **child pipeline**.
7. Avoid sharing a `ChannelHandler` with mutable state across multiple connections, blocking the EventLoop, or holding `ByteBuf`s with broken lifetimes.
8. Use `EmbeddedChannel` to test the child pipeline and know when an integration test opening real TCP sockets is required.

## 2. The Model: One Listening Socket, Many Connected Sockets

A TCP server has **one listening socket** on an address/port. When a client connects, the OS and Netty **accept** the connection, creating a new connected socket to exchange data exclusively with that client.

```mermaid
flowchart TB
    B["ServerBootstrap"] --> P["Parent: NioServerSocketChannel<br/>listening TCP :9000"]
    B --> PH["handler(...)"]
    PH --> PP["Parent ChannelPipeline"]
    P --> A["accept connection"]
    A --> C1["Child SocketChannel A"]
    A --> C2["Child SocketChannel B"]
    A --> C3["Child SocketChannel C"]
    CH["childHandler(...)<br/>usually ChannelInitializer"] --> C1
    CH --> C2
    CH --> C3
    C1 --> PL1["Pipeline A: codec → business"]
    C2 --> PL2["Pipeline B: codec → business"]
    C3 --> PL3["Pipeline C: codec → business"]
```

Each child Channel has its own `ChannelPipeline`. `childHandler(...)` supplies the logic to **initialize the pipeline for new connections**, rather than creating a single shared pipeline across all clients.

| Component | Represents | Events of Interest | Suitable Handler Examples |
| --- | --- | --- | --- |
| **Parent `NioServerSocketChannel`** | Listening socket accepting new connections | Bind/active, accept, server socket errors | `LoggingHandler`, parent-level connection metrics |
| **Child `NioSocketChannel`** | An accepted TCP connection | Active/inactive, byte read/write, protocol/connection errors | Frame decoder, `StringDecoder`, `StringEncoder`, `SslHandler`, business handler |
| **`ServerBootstrap`** | Configuration object for initializing server and children | Configured prior to bind | `group`, `channel`, `handler`, `childHandler`, `option`, `childOption` |
| **`ChannelInitializer<SocketChannel>`** | Special handler constructing each child's pipeline | One-time Channel initialization | `pipeline.addLast(...)` for codecs and business logic |

**Key point:** Parent and child are two distinct `Channel`s with potentially separate pipelines, lifecycles, socket options, and EventLoops. A client sends `PING\n` to the child SocketChannel, **not** directly to the parent server channel as an application TCP payload.

## 3. `handler(...)` Operates on the Parent Server Channel

On `ServerBootstrap`:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO));
```

`handler(...)` attaches a `ChannelHandler` to the **parent/server Channel's pipeline** created when the server binds. This handler pertains to the listening channel. Over TCP, the parent does not carry an application `PING/PONG` data exchange like a child SocketChannel does.

Appropriate uses include:

- Monitoring when the server Channel is registered, active/inactive, bound, or closed.
- Recording metrics and logs tied to the listening socket's lifecycle or accept events passing through the parent pipeline.
- Observing and diagnosing issues at the connection-acceptance layer, depending on handler position in the pipeline.

**`ServerBootstrap.handler(...)` is optional for a typical TCP server.** If you have no parent logging or customization needs, you can omit it. Netty still installs the internal mechanism needed to accept connections when `ServerBootstrap` is properly configured.

### What Can an Inbound Event on the Parent Carry?

For standard TCP server transports, when a client is accepted, the parent pipeline can receive an inbound `channelRead` event carrying **the newly accepted child `Channel`**, not a `ByteBuf` containing client command lines.

Example parent handler observing accept events:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof Channel) {
        Channel accepted = (Channel) msg;
        System.out.println("Accepted: " + accepted.remoteAddress());
    }
    // Crucial: forward so Netty's internal acceptor handler
    // continues registering and initializing the child Channel.
    ctx.fireChannelRead(msg);
}
```

This handler **must not retain, drop, or arbitrarily release** the accept event unless it assumes full responsibility for the child's lifecycle. If merely observing, always forward the event. Details of Netty's internal acceptor are library implementation details; do not write business logic depending on internal library classes.

Note: `ctx.fireChannelRead(msg)` continues propagating the inbound event from the current context. A downstream handler in the parent pipeline may be the internal component handling accept; swallowing the event prevents the child from being registered properly.

## 4. `childHandler(...)` Operates on Each Accepted Child Channel

This is the required configuration for a TCP server that processes client data:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame", new LineBasedFrameDecoder(8192))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("business", new EchoHandler());
        }
    });
```

In this example:

1. `ServerBootstrap` configures **a child pipeline initialization rule** via `childHandler`.
2. Each newly accepted connection gets its **own SocketChannel**.
3. `ChannelInitializer` installs handlers into **that child SocketChannel's own pipeline**.
4. `LineBasedFrameDecoder` handles message boundaries over the TCP byte stream; `StringDecoder` converts `ByteBuf` to `String`; `EchoHandler` receives complete lines and writes responses.
5. `StringEncoder` converts responses back to UTF-8 so the transport sends bytes over the child socket.

**`childHandler(...)` must be configured for `ServerBootstrap` to initialize child channels.** It does not require creating a new `ChannelInitializer` instance per child; the initializer itself can instantiate fresh handlers/codecs as needed for each Channel. Note that any reused handler must obey thread-safety and state rules.

### Why Use `ChannelInitializer`?

`ChannelInitializer` is a special `ChannelInboundHandler` meant to configure a pipeline when a Channel is brought into service. It normally adds handlers and then removes itself from the pipeline after initialization; subsequent message processing is performed by the handlers it installed.

In this example, **you cannot simply use `childHandler(new EchoHandler())`** if `EchoHandler` expects `String` without decoders: the TCP transport normally delivers raw inbound `ByteBuf`s. Without `LineBasedFrameDecoder`/`StringDecoder`, message types mismatch and protocol framing goes unhandled.

## 5. Channel Creation Flow: From `bind` to Business Handler

```mermaid
sequenceDiagram
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Parent as Parent ServerChannel
    participant Worker as Worker EventLoop
    participant Child as Child SocketChannel
    participant Client as TCP client

    Main->>Parent: ServerBootstrap.bind(:9000)
    Parent->>Boss: Register server channel
    Main-->>Main: Bind future completes
    Client->>Parent: TCP connect
    Boss->>Parent: Readiness / accept
    Parent-->>Boss: A new child Channel
    Boss->>Child: Attach childHandler / child options
    Boss->>Worker: Register child Channel
    Worker->>Child: Initialize / activate pipeline
    Client->>Child: Send TCP bytes
    Child->>Worker: I/O event
    Worker->>Child: Frame decoder → business handler
    Child-->>Client: Reply via outbound pipeline
```

This diagram is a general conceptual model for common Netty 4.x TCP servers, not a strict contract on exact callback order across all transports. In particular, **attaching the initializer**, **registering the child**, and **invoking `initChannel`** involve asynchronous steps; do not write logic relying on specific thread/timing guarantees beyond what the API specifies.

### Distinguishing Lifecycle Moments

| Moment | Which Channel? | What Is Happening |
| --- | --- | --- |
| `ServerBootstrap.bind(port)` | Parent | Creates, registers, and binds the server socket |
| Parent `channelActive` | Parent | The listening channel becomes active |
| Parent handles accept | Parent | A new connection arrives from the kernel/transport |
| Child created | Child | A dedicated channel appears for the TCP peer |
| `childHandler` initializes | Child | Installs frame decoder, message codec, and business logic |
| Child `channelActive` | Child | Connection is active; data exchange can usually begin |
| Child `channelRead` / `channelRead0` | Child | Data for that exact connection enters the pipeline |
| Child `channelInactive` | Child | Connection closed / no longer active |
| Parent `channelInactive` | Parent | Listening socket is no longer active; remaining connections must be handled per ops policy |

**Never treat parent `channelActive` as "a new client just connected."** It reflects the state of the server listening Channel. To track *per-client* lifecycles, place callbacks in handlers inside the child pipeline.

## 6. Relation to Boss/Worker EventLoopGroups

Typical setup:

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class);
```

- **Boss group:** typically handles accept I/O for the parent listening Channel; one EventLoop may suffice in simple examples.
- **Worker group:** manages many accepted child SocketChannels; EventLoops handle reads/writes and callbacks for their assigned Channels.
- **One EventLoop can serve many Channels.** Netty does not require a dedicated thread per client.
- **`handler`/`childHandler` configure pipelines; they do not spawn threads themselves.** If a handler blocks, it can stall many Channels sharing that EventLoop.

You can configure `group(singleGroup)` for certain purposes; Netty then shares that group per configuration, while **the concepts of parent and child Channels remain distinct**.

### Thread Ownership and State

In standard configurations, child handler callbacks execute on the child's EventLoop. A handler holding fields like `lastRequestId` or `sessionState` should belong to a single Channel/session, or properly guard shared state. When offloading business work to another executor, do not mutate those fields directly from worker pool threads; post completions back to the executor owning that state before updating.

`channel.eventLoop()` returns the registered Channel's EventLoop; `ctx.executor()` is normally the executor of the current handler callback. They can differ if the handler was registered with a dedicated `EventExecutorGroup`.

**Never use `bossGroup.next()` to send a response for an arbitrary child Channel.** To manipulate child state on its owning loop, use `child.eventLoop()` or `ctx.executor()` according to how you wired the handler.

## 7. `option(...)` and `childOption(...)` Also Split Parent/Child

Alongside `handler`/`childHandler`, `ServerBootstrap` provides two option methods:

```java
bootstrap
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(64 * 1024, 128 * 1024));
```

| API | Applies To | Appropriate Examples | Meaning |
| --- | --- | --- | --- |
| `option(...)` | **Parent/listening Channel** | `SO_BACKLOG`, server listen options | Configures the server socket |
| `childOption(...)` | **Accepted child Channels** | `TCP_NODELAY`, `SO_KEEPALIVE`, `WRITE_BUFFER_WATER_MARK` | Configures each client's connected socket and outbound behavior |
| `handler(...)` | **Parent** pipeline | Monitoring accept/listening lifecycle | Receives parent events |
| `childHandler(...)` | **Child** pipeline | Decoders, TLS, business handler | Receives/sends application messages |

**Do not confuse backlog with active connection capacity.** `SO_BACKLOG` requests a queue length for connections waiting to be accepted per kernel semantics and may be adjusted by the OS; it does not cap total accepted clients or business task queue depth.

**Do not confuse `SO_KEEPALIVE` with application-protocol heartbeats.** TCP keepalive is a kernel mechanism with platform-dependent intervals/options; applications may still need separate idle timeouts and heartbeats.

**`WRITE_BUFFER_WATER_MARK`** controls thresholds for Netty's outbound pending bytes, signaling state through `Channel.isWritable()`; it neither auto-pauses producers nor acts as kernel `SO_SNDBUF`.

## 8. Complete Example: Parent Observes Accept, Child Processes Echo

The example below uses **Netty 4.x and Java**, running a TCP server on port 9000. Save as `BootstrapHandlerDemo.java` in a project with the Netty dependency. A parent handler merely logs listening/accept events; each accepted child builds a pipeline processing UTF-8 lines and replying `ACK: <line>\n`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class BootstrapHandlerDemo {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)

                // Parent: listening and connection-accepting channel.
                .handler(new ParentTraceHandler())
                .option(ChannelOption.SO_BACKLOG, 128)

                // Child: each accepted TCP connection.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 128 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configureChildPipeline(ch.pipeline());
                    }
                });

            Channel listeningChannel =
                bootstrap.bind(9000).sync().channel();

            System.out.println("Listening on TCP port 9000");
            listeningChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    // Shared configuration helper between child initializer and unit tests.
    // Creates fresh handlers each time for the passed-in pipeline.
    static void configureChildPipeline(ChannelPipeline pipeline) {
        pipeline
            .addLast("framing", new LineBasedFrameDecoder(8192))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new EchoHandler());
    }

    private static final class ParentTraceHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("[parent] listening channel active");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof Channel) {
                Channel child = (Channel) msg;
                System.out.println("[parent] accepted "
                    + child.remoteAddress());
            }

            // Do not swallow accept event: forward to downstream handlers.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("[parent] " + cause);
            // Let downstream pipeline decide error policy.
            ctx.fireExceptionCaught(cause);
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("[child] active "
                + ctx.channel().remoteAddress());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // String has already been framed and decoded as UTF-8.
            ctx.writeAndFlush("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("[child] inactive "
                + ctx.channel().remoteAddress());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("[child] " + cause);
            ctx.close(); // Close the child, not the server listening socket.
        }
    }
}
```

### 8.1. Why Are These Two Different Handlers?

`ParentTraceHandler`:

- Lives in the **parent pipeline** via `ServerBootstrap.handler(...)`.
- Observes the server channel lifecycle and can inspect accepted children.
- Forwards `channelRead(msg)` so acceptance proceeds; does not decode `PING`.
- Does not shut down the entire server whenever a single client fails. Parent error policies must be decided separately.

`EchoHandler`:

- Added to the **child pipeline** via `childHandler(...)`.
- Receives decoded `String`s from **one connection**.
- Sends replies back through `StringEncoder` in the same child pipeline.
- On a per-connection error, can close **that child Channel** while other connections and the listening socket continue operating.

### 8.2. Why Have `configureChildPipeline(...)`?

This centralizes pipeline wiring for every child and makes testing convenient. Every invocation creates a fresh `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `EchoHandler`.

Certain handlers are **stateful**—for example, `ByteToMessageDecoder` accumulates bytes across reads. You must never reuse a stateful decoder instance across multiple Channels. Creating fresh handlers on each `initChannel` keeps connections isolated.

### 8.3. Testing with a TCP Client

On an environment with a command-line TCP client like `nc`, once the server is running, connect to port 9000 and send lines:

```text
Client sends: ping\n
Server replies: ACK: ping\n

Client sends: hello\n
Server replies: ACK: hello\n
```

Here `\n` stands for an **actual newline character**, not a literal backslash and `n`. When a client connects, parent logs accept; child logs active, then processes lines; when the client disconnects, child logs inactive. **Parent does not emit a new `channelActive` per client**.

Commands like `nc 127.0.0.1 9000` work on OSes with netcat installed. Exact execution, listening port, and output depend on your environment.

## 9. Inbound/Outbound Direction of the Child Pipeline

For the example child pipeline:

```text
HEAD
   │ inbound from transport
   ▼
[LineBasedFrameDecoder]    ByteBuf → frame ByteBuf
   ▼
[StringDecoder]            frame ByteBuf → String
   ▼
[StringEncoder]            outbound handler, skipped on inbound
   ▼
[EchoHandler]              receives String, produces "ACK: ..."
   ▼
TAIL
```

Outbound from `EchoHandler` via `ctx.writeAndFlush(String)` walks **backward from the handler's context**:

```mermaid
flowchart LR
    B["EchoHandler: String ACK: ping"] --> E["StringEncoder: UTF-8 bytes"]
    E --> T["Child SocketChannel transport"]
    T --> C["TCP client"]
```

Therefore `StringEncoder` must sit **before EchoHandler** in pipeline order when the handler calls `ctx.writeAndFlush`. Placing the encoder after `EchoHandler` causes context-initiated outbound writes to skip that encoder.

Also distinguish:

- `ctx.writeAndFlush(msg)` starts outbound propagation **before the current context**.
- `ctx.channel().writeAndFlush(msg)` starts from the **tail of the pipeline**.
- `ctx.fireChannelRead(msg)` forwards **inbound** from the current context.
- Inbound and outbound handlers can be combined inside a single pipeline; there is no requirement to maintain two separate pipelines.

**The parent pipeline never enters the child's codec path.** Adding `StringDecoder` to parent `handler(...)` does not propagate it to children and will not decode child TCP payloads.

## 10. Common Configuration Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Putting business handler in `ServerBootstrap.handler(...)` | Handler sits on listening Channel, never receives client request payloads | Add business handler inside `childHandler(...)` |
| Setting only `handler(...)`, forgetting `childHandler(...)` | `ServerBootstrap` lacks the required child initializer | Provide `childHandler` with a connection-handling pipeline |
| Using `childHandler(new Handler())` when codecs and framing are needed | Handler receives unexpected types or unframed stream chunks | Use `ChannelInitializer` to install the full pipeline |
| Placing `StringEncoder` after business handler while calling `ctx.writeAndFlush(String)` | Outbound skips encoder, causing write type errors | Place encoder before business handler |
| Swallowing `channelRead` in parent handler | Accept event never reaches internal registration handler | Always forward if merely observing |
| Putting `SO_BACKLOG` in `childOption` | Option inappropriate for accepted children | Set via parent `option(...)` |
| Putting `TCP_NODELAY` in `option` for listening server socket | Option may not apply to the right socket object | Use `childOption(...)` |
| Sharing a stateful decoder across children | Cross-connection data corruption; non-`@Sharable` error | Instantiate fresh decoders per child |
| Closing parent when a child hits a protocol error | Loses ability to accept new clients | Close only the affected child; handle parent errors separately |
| Blocking DB calls or `Thread.sleep` in child callbacks | Slows all Channels on that worker EventLoop | Use async APIs or a bounded business executor |
| Unbounded frame sizes | Slow/buggy clients can exhaust memory | Bound decoders, timeouts, and resource limits |
| Treating successful `writeAndFlush` as a business ACK | Reports success before client processes the message | Define application-level ACKs if needed |

### Does a Failing Connection Affect the Parent?

Issues such as a client sending an oversized frame, disconnecting abruptly, or failing a TLS handshake are normally handled within the **child pipeline / child lifecycle**. Closing one child **does not close the listening parent**.

Conversely, parent bind failures, closed server sockets, or accept failures affect the server's ability to receive new clients. When investigating incidents, distinguish **server listening Channel** logs from **child SocketChannel** logs.

## 11. Handler Instances, `@Sharable`, and Per-Connection State

A dangerous mistake is creating **one stateful handler** and sharing it across all child channels:

```java
// WRONG if StatefulHandler holds per-client mutable state:
StatefulHandler shared = new StatefulHandler();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(shared); // Do not do this.
    }
});
```

Reusing stateful handlers causes problems:

- Netty forbids adding the same non-`@Sharable` handler instance to multiple pipelines.
- Forcing shared mutable state without synchronization mixes client data.
- Handlers cannot track per-session state such as message counters, login status, or partial frames.

Standard approach:

```java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new StatefulHandler());
    }
});
```

Use `@ChannelHandler.Sharable` only when a handler **genuinely satisfies the sharing contract**; never slap `@Sharable` on a class just to silence a configuration error. For session state, use fresh handler instances, `Channel.attr(AttributeKey<T>)`, or a session object tied to the Channel.

**Specifically:** byte-accumulating decoders such as `ByteToMessageDecoder` or `LineBasedFrameDecoder` depend on per-stream state and must be instantiated anew for every child pipeline.

### Can a `ChannelInitializer` Instance Be Reused?

Yes. A `ChannelInitializer` holding no per-session state can normally be configured once via `childHandler` and initialize many children. What matters is **which handlers the initializer adds**, not creating a new initializer object each time.

## 12. TLS and Security: Usually Placed in `childHandler`

For a TCP service requiring TLS, each connection has its own handshake and cipher state. Thus `SslHandler` is normally created **per child Channel** and placed ahead of application codecs:

```java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("tls", sslContext.newHandler(ch.alloc()))
            .addLast("frame", new LineBasedFrameDecoder(8192))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new SecureCommandHandler());
    }
});
```

This is a **handler-placement illustration**, assuming `sslContext` is a validly configured `SslContext` and `SecureCommandHandler` is defined. It is not a standalone program.

Inbound flow: **encrypted TCP bytes → `SslHandler` decrypts → frame decoder → message decoder → business**. Outbound reverses: **business → encoder → `SslHandler` encrypts → transport**.

Never add **a single shared `SslHandler` instance** across all clients. Each child needs its own SSL engine and handshake state. On handshake failure, close the **child** per policy; never close the parent listening Channel because one client failed security checks.

Production also requires certificate policies, trust stores, hostname verification (for clients), TLS version/cipher restrictions, handshake timeouts, and clean closure handling. Those details lie beyond the plain echo example in Section 8.

## 13. Which Connection Owns Backpressure and `ByteBuf`s?

Over TCP, inbound `ByteBuf`s are delivered to the **child pipeline**, not the parent. Codecs and business handlers receive and release buffers per Netty's reference-counting rules.

- If `SimpleChannelInboundHandler<ByteBuf>` consumes the message by default, it auto-releases after `channelRead0`; do not retain that buffer for later use without calling `retain` or copying.
- If a `ChannelInboundHandlerAdapter` consumes a `ByteBuf` without forwarding, it must release it per handler ownership.
- If a handler calls `ctx.fireChannelRead(msg)`, it passes ownership downstream and must not release early.
- Each decoder buffers bytes per **child**; frame limits must apply **per connection**.
- `ChannelOption.WRITE_BUFFER_WATER_MARK` in `childOption` governs outbound pending bytes per **child Channel**; `isWritable()` and `channelWritabilityChanged` signal when to throttle producers.

Example when a child stream generates data faster than the peer reads:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeBoundedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

This is **pseudocode**: `producer` is application-defined and must genuinely honor pause/resume. Watermarks only signal status—they do not throttle producers automatically. Nor should one child reaching `isWritable()==false` pause **the entire parent server** unless policy requires it; other clients may still be healthy.

**When using TLS**, the encryption layer maintains its own buffers and state; application `ByteBuf` sizes can differ from encrypted bytes written to the kernel.

## 14. How Does a Client's `Bootstrap.handler(...)` Differ from `ServerBootstrap`?

Netty has two similarly named bootstrap classes:

| Role | API | Target |
| --- | --- | --- |
| TCP server | `ServerBootstrap` | Creates a **parent server Channel** accepting connections and many **child SocketChannels** |
| TCP client | `Bootstrap` | Initializes **one outbound Channel** (or transport-appropriate Channel) |

On a TCP client:

```java
Bootstrap client = new Bootstrap()
    .group(clientEventLoopGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ClientProtocolHandler());
        }
    });
```

`Bootstrap.handler(...)` on a client sets the **handler for the outbound Channel itself**; there is no parent-accept/`childHandler` model like a TCP server. So never assume calling `handler(...)` always means "server listening handler"—check whether the target is **`ServerBootstrap` or `Bootstrap`**.

For UDP, a server typically uses `Bootstrap` with `NioDatagramChannel` because UDP sends/receives datagrams without spawning accepted child SocketChannels per sender like TCP. Do not blindly apply TCP's `ServerBootstrap.childHandler` pattern to a UDP service.

## 15. Testing with `EmbeddedChannel`

`EmbeddedChannel` lets you test codecs and handlers of a **child pipeline** without binding a TCP socket. The example below reuses `configureChildPipeline(...)` directly from the server in Section 8, so the test verifies the exact handler chain wired for connections.

Requires Netty 4.x and JUnit Jupiter; place the test in the same package as `BootstrapHandlerDemo` to access the package-private helper.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BootstrapHandlerDemoTest {
    @Test
    void childPipelineDecodesFragmentedLineAndEncodesResponse() {
        EmbeddedChannel ch = new EmbeddedChannel();
        BootstrapHandlerDemo.configureChildPipeline(ch.pipeline());

        try {
            // First chunk lacks newline: decoder emits no String yet.
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Next chunk ends the line: business handler runs.
            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ACK: ping\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test verifies **framing + decoding + business + encoding**: TCP bytes split into two chunks still produce a valid reply. The outbound buffer read by the test is released to avoid reference-count leaks.

**Important limitation:** `EmbeddedChannel` does not run `ServerBootstrap.bind/accept`, opens no listening server socket, and does not test the distinction between `handler`/`childHandler` during real Channel registration. To confirm parent/child wiring, write an **integration test** with real TCP sockets.

### Integration Test Scenarios to Cover

1. Bind the server to an available port, preferring ephemeral port `0` in tests; read the actual bound address from the listening Channel.
2. Create two separate TCP clients, connect, and send `"a\n"` / `"b\n"`.
3. Verify each client receives `"ACK: a\n"` / `"ACK: b\n"` without cross-talk.
4. Verify the parent handler records accepts while the business handler is instantiated per child.
5. Close client A; verify client B can still send/receive and parent stays listening.
6. Send a line exceeding the decoder limit on one child; verify the error policy affects only that child.
7. Close the listening Channel and shut down EventLoopGroups after the test, verifying no threads or buffers leak.

Additional tests should simulate slow-reading clients (backpressure), TLS handshakes, timeouts, decode failures, and planned shutdown.

## 16. How to Debug When Server Binds Successfully Yet Clients Receive No Response

Split diagnosis into three layers:

| Symptom | Where to Check | Meaning |
| --- | --- | --- |
| Bind fails | Parent, port, `SO_BACKLOG`, permissions, and address | Server is not listening yet |
| Bind succeeds but no accept | Network/firewall, listener, boss EventLoop, parent pipeline | Client never reaches child creation |
| Accept logged yet child never activates | Child registration, worker EventLoop, `childHandler`, init exceptions | Child failed to enter normal I/O lifecycle |
| Child active yet `channelRead0` never runs | Child framing/codec and message types | TCP bytes haven't become a `String`/message |
| `channelRead0` runs yet client gets wrong bytes | Outbound encoder, handler position, flush | Outbound path is misconfigured |
| One bad client stalls all clients | Accidentally closing parent or blocking boss/workers | Separate parent vs. child error scopes |
| Slow only under high load | Blocking handlers, outbound backlog, worker saturation | Measure EventLoop/task latency, `isWritable()`, and queues |
| Breaks only when TLS enabled | `SslHandler` order, handshake, certs, plaintext codec order | Inspect child pipeline and TLS policy |

In practice, an effective investigation order is: **bound? → accepted? → child active? → frame decoder emitted message? → handler generated response? → outbound encoder converted bytes properly?**

Avoid per-byte logging or `System.out.println` on the EventLoop under high load; synchronous logging itself can become the bottleneck causing the slowdown you are diagnosing.

## 17. Practice Exercises

### Exercise A — Identify the Right Pipeline

Given two configuration calls:

```java
.handler(new MyHandler())
.childHandler(new ChannelInitializer<SocketChannel>() { /* ... */ })
```

Answer: Which handler attaches to the listening Channel? Which builds codecs for each connection? When a client sends `PING`, which handler actually reads the application data?

### Exercise B — Add Child Connection Metrics

Add a handler to the child pipeline that updates an active-connection count using a thread-safe counter. Ensure increments/decrements do not double-count on abnormal disconnects. Compare against an "accept events count" metric observed on the parent and explain why the two numbers can differ at any point in time.

### Exercise C — Add TLS per Child

Using a valid `SslContext`, add `SslHandler` at the head of the child pipeline. Trace the new inbound/outbound order and test both a valid TLS client and a failing TLS handshake. Verify that a single client's TLS failure does not close the listening Channel.

### Exercise D — Fix Shared Handler Bugs

Create a `StatefulHandler` with a per-connection request counter. Try installing a single instance into multiple child pipelines and observe the error or race condition. Then fix it by creating a fresh handler in `initChannel`; verify each client maintains an independent count.

### Exercise E — Test Accept Tracking and Replies

Write an integration test listening on port `0`, launching two TCP clients sending different lines. Use a latch/metric on the parent to verify accepted connection counts and track child lifecycles. Remember to close each child, parent, and both EventLoopGroups when the test ends.

### Self-Assessment Questions

1. Which Channels do `ServerBootstrap.handler(...)` and `childHandler(...)` attach to?
2. Why must `LineBasedFrameDecoder` live in the child pipeline?
3. Is parent `channelActive` invoked every time a new client connects?
4. Why must a parent `channelRead` handler that only observes accepts forward the message?
5. Which two socket types do `option(SO_BACKLOG)` and `childOption(TCP_NODELAY)` configure?
6. Does `ChannelInitializer` remain in the pipeline permanently?
7. Can a single `ByteToMessageDecoder` instance be attached to multiple child pipelines?
8. When a handler calls `ctx.writeAndFlush(String)`, why must the encoder precede it?
9. When a child throws an exception and is closed, must the parent also close?
10. Does `Bootstrap.handler(...)` on a client mean the same thing as `ServerBootstrap.handler(...)` on a server?
11. Why can't `EmbeddedChannel` test `ServerBootstrap`'s accept wiring?
12. If a child business handler executes synchronous JDBC, which other clients can be impacted?

## 18. Key Takeaways

**`ServerBootstrap.handler(...)` configures handlers for the parent listening Channel; `ServerBootstrap.childHandler(...)` configures handlers/initializers for each accepted child SocketChannel.** The parent normally handles bind/accept on the boss EventLoop; children exchange bytes, decode messages, run business handlers, and emit replies on worker EventLoops. `option` maps to parent, `childOption` maps to children. Cleanly separating these two pipelines lets you control per-connection lifecycles, isolate errors to the right scope, place TLS/codecs/backpressure accurately, manage `ByteBuf` safely, and test effectively using `EmbeddedChannel` paired with real TCP integration tests.
