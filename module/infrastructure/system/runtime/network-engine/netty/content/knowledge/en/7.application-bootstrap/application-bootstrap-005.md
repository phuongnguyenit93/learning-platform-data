# ChannelInitializer and Building Pipelines for New Connections

In Netty, when a TCP server accepts a connection, that connection needs its own `ChannelPipeline` to receive bytes, frame messages, decode, run business logic, and encode responses. `ChannelInitializer` is the standard place to **install the initial handlers for a new Channel**. Understanding it helps prevent subtle bugs: placing decoders on the wrong Channel, sharing stateful handlers across clients, ordering outbound encoders on the wrong side, double-releasing `ByteBuf`s, or running blocking tasks directly on an `EventLoop`.

This lesson belongs to the **Application Bootstrap** chapter in the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module's goal is building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, and codecs over TCP/UDP, managing `ByteBuf`/reference counting and backpressure, integrating TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop. This lesson focuses on **wiring those components onto each new connection**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `NioServerSocketChannel` (listening) from `NioSocketChannel` (a single TCP connection); place `handler(...)` and `childHandler(...)` correctly in `ServerBootstrap`.
2. Describe when `ChannelInitializer.initChannel(...)` is invoked and why every Channel needs its own pipeline.
3. Trace inbound and outbound order across a pipeline; explain the difference between `ctx.writeAndFlush(...)` and `channel.writeAndFlush(...)`.
4. Write a TCP echo server with `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and a business handler.
5. Distinguish sharable handlers from handlers holding per-connection state; manage reference counting when passing data between handlers.
6. Test pipeline initialization and TCP framing with `EmbeddedChannel` without opening sockets.
7. Know where to add TLS, timeouts, authentication, backpressure, and where to offload blocking work from the EventLoop.

**Prerequisites:** Basic Java (generics, anonymous classes, interfaces, threads), TCP as a byte stream, `Channel`, `EventLoopGroup`, and inbound/outbound callbacks. Examples use Netty 4.x APIs; a compatible Netty dependency is required in your project to compile.

## 2. Where Does ChannelInitializer Fit in Connection Acceptance?

Separate a server into a **listening Channel** and **per-client Channels**:

- **Server Channel** (typically `NioServerSocketChannel`): created/registered by `ServerBootstrap.bind(...)` to listen. It accepts new connections and does not carry each client's business stream.
- **Child Channel** (typically `NioSocketChannel`): created after TCP accept, registered to a worker `EventLoop`, and given its own pipeline. Client request reads/writes happen here.
- **`ChannelInitializer<C extends Channel>`**: a specialized `ChannelInboundHandlerAdapter` used to configure a Channel when added/registered. You override `initChannel(C ch)` and add handlers to `ch.pipeline()`. After initialization, Netty removes the initializer from the pipeline.

In a typical TCP configuration, `ServerBootstrap.childHandler(initializer)` provides the initializer that sets up the pipeline for **each accepted child Channel**, while `ServerBootstrap.handler(handler)` attaches a handler to the **listening server Channel**.

~~~mermaid
flowchart TB
    Main["Main thread<br/>new ServerBootstrap().bind(port)"] --> Listen["NioServerSocketChannel<br/>server listening Channel"]
    Listen --> Boss["Boss EventLoop<br/>accept TCP connection"]
    Boss --> Child["New NioSocketChannel<br/>child Channel #A"]
    Child --> Worker["Worker EventLoop<br/>register child Channel"]
    Worker --> Init["ChannelInitializer.initChannel(ch)"]
    Init --> Pipe["Pipeline of #A<br/>frame → decode → encode → business"]
    Pipe --> Active["channelActive / channelRead ..."]
    Boss --> ChildB["Another NioSocketChannel<br/>child Channel #B"]
    ChildB --> WorkerB["Worker EventLoop<br/>same or different worker"]
    WorkerB --> InitB["Initializer installs handlers for #B"]
    InitB --> PipeB["Pipeline of #B<br/>separate handler instances / state"]
~~~

Arrows indicate **responsibilities and logical sequence**, not that each box is a separate thread. In Netty, multiple Channels can share a single worker EventLoop, while each Channel still maintains its own pipeline.

### 2.1. Typical Lifecycle of a Child Channel

1. `ServerBootstrap` is configured with boss group, worker group, server Channel type, and `childHandler(...)`.
2. The Boss EventLoop receives a new connection; Netty creates the child Channel.
3. The child Channel enters registration with a worker EventLoop. The initializer is placed in the pipeline to prepare the handlers.
4. `ChannelInitializer.initChannel(child)` adds the required handlers in order. Once initialized, the initializer is removed from the pipeline.
5. Lifecycle callbacks (`channelRegistered`, `channelActive`) and I/O events (`channelRead`, `write`, `flush`, `channelInactive`) flow through the appropriate handlers.
6. When the connection closes, handlers clean up resources and state belonging to **that connection**. Closing one child Channel does not automatically stop the server Channel or the worker group.

**Important detail:** `ChannelInitializer` may trigger initialization from `handlerAdded(...)` if the Channel is already registered, or during `channelRegistered(...)`. Do not hardcode assumptions about exact execution ordering among constructors, `handlerAdded`, `initChannel`, and all callbacks across every version/configuration. What you can rely on is that **the pipeline is installed on the initialized Channel before application processing uses those handlers**.

### 2.2. Why Should the Initializer Only Configure?

`initChannel(...)` should focus on creating and attaching handlers. It is **not** the place for database queries, synchronous application handshakes, `Thread.sleep()`, or waiting for client data with blocking `read()`. Such work delays Channel registration and stalls the EventLoop, impacting other connections sharing that EventLoop.

Appropriate initialization tasks include:

- Creating protocol decoders/encoders and configuring frame size limits.
- Adding `SslHandler` when TLS is needed, then tracking the handshake via events/futures.
- Adding idle management, authentication, rate limiting, and business logic handlers.
- Attaching per-Channel state via fresh handler instances or Channel attributes.
- Configuring Channel options at the bootstrap level, or updating settings later per application policy.

## 3. Pipelines Are Per-Channel, While Handlers May Be Conditionally Shared

`ChannelPipeline` is a chain of `ChannelHandler`s. A Channel owns **one pipeline**, and each added handler receives a `ChannelHandlerContext` representing its position in the chain. Two clients A and B pass through the same codec and business logic, yet their pipelines and in-flight data are **never mixed**.

| Component | Typical Scope | Responsibility |
| --- | --- | --- |
| `ServerBootstrap` | Server initialization | Creates/configures server and child Channels |
| `ChannelInitializer` | Used when Channel is registered/initialized | Installs the initial pipeline for a Channel |
| `ChannelPipeline` | **One pipeline per Channel** | Routes events across handlers |
| `ChannelHandlerContext` | **One per handler slot in pipeline** | Forwards events, writes, schedules tasks |
| Stateful decoder/encoder | **One instance per Channel** | Frames bytes, decodes and encodes data |
| Stateful business handler | **One instance per Channel** | In-flight requests, session state, timeouts |
| Handler marked `@Sharable` | Reusable **only if truly safe** | Stateless logic or properly synchronized shared state |

Wrong example:

~~~java
// Wrong if SessionHandler stores per-client state:
// One instance attached to multiple pipelines without guaranteeing @Sharable.
SessionHandler sharedSession = new SessionHandler();
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(sharedSession);
    }
});
~~~

Consequences include runtime errors when adding a non-`@Sharable` handler to multiple pipelines, or leaked/corrupted session state if `@Sharable` is added without thread-safe design.

Correct example for stateful handlers:

~~~java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        // Each child Channel receives its own handler instance.
        ch.pipeline().addLast("session", new SessionHandler());
    }
});
~~~

These snippets illustrate the pattern; `SessionHandler` is an application-defined class. A `@Sharable` handler is appropriate only when it keeps no per-connection instance fields, or when shared state is safely coordinated. Decoders such as `ByteToMessageDecoder` normally prohibit sharing because they accumulate stream-specific partial data.

## 4. Inbound and Outbound Ordering: Reading a Pipeline Correctly

Suppose we configure:

~~~java
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new EchoHandler());
~~~

Data flow is not simply "left-to-right" for both reading and writing:

~~~mermaid
flowchart TD
    Raw["Socket receives TCP bytes"] --> Head["PIPELINE HEAD"]
    Head --> Frame["Inbound: LineBasedFrameDecoder"]
    Frame --> Decode["Inbound: StringDecoder"]
    Decode --> Business["Inbound: EchoHandler"]
    Business -->|"ctx.writeAndFlush(String)"| Encode["Outbound: StringEncoder"]
    Encode --> Head
    Head --> SocketOut["Socket sends UTF-8 bytes"]
~~~

In an actual pipeline, inbound events travel **from head toward tail** through matching inbound handlers; outbound events typically travel **from tail toward head** through matching outbound handlers. Inbound-only handlers do not intercept outbound `write`s, and vice versa.

**Reading both directions:**

- **Inbound:** socket → `LineBasedFrameDecoder` (reassembles one full line) → `StringDecoder` (converts `ByteBuf` to `String`) → `EchoHandler` (business logic). `StringEncoder` is an outbound handler and is skipped on inbound flow.
- **Outbound from `EchoHandler` via `ctx.writeAndFlush(...)`:** starts at `EchoHandler`'s context and walks **backward toward head**, passing through `StringEncoder` and then the transport. If the encoder is placed **after** the business handler in the list, it can be bypassed on this path.
- **Outbound from `channel.writeAndFlush(...)`:** starts from the tail, so it traverses outbound handlers placed further toward the end of the pipeline. Do not treat the two write methods as interchangeable when handler position matters.

### 4.1. Why Framing Must Precede Message Decoders

TCP is a **byte stream**. Two `write()` calls do not guarantee two `channelRead()` calls. For instance, a client sending `"HELLO\n"` may be read by Netty as `"HE"` then `"LLO\n"`, or one read may deliver `"HELLO\nWORLD\n"`.

- `LineBasedFrameDecoder(1024)` buffers incomplete bytes until a newline and emits **each complete line**; delimiters are stripped by default.
- `StringDecoder` receives a `ByteBuf` containing one line and converts it to a `String` using UTF-8.
- `EchoHandler` therefore receives `String`s aligned to line-based protocol boundaries.
- `StringEncoder` does the reverse on outbound; for the client to also read line-by-line, the application must append `"\n"` to responses.

The **1024-byte frame limit** is a resource-control bound, not a Java character count limit. With multi-byte UTF-8 text, the byte length of a frame can exceed its character count.

### 4.2. Naming Handlers for Debugging and Dynamic Modification

Naming handlers in `addLast("frame", handler)` makes it easy to look up handlers in the pipeline, read logs, and perform targeted operations such as:

~~~java
ChannelPipeline pipeline = ch.pipeline();
pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
pipeline.addAfter("frame", "decode",
    new StringDecoder(StandardCharsets.UTF_8));

// Controlled protocol switch at runtime:
pipeline.replace("frame", "new-frame", new AnotherFrameDecoder());
~~~

`AnotherFrameDecoder` is a placeholder for a real application-defined decoder. Modifying a pipeline while I/O is active requires planning for buffered bytes in the old decoder, in-flight callbacks, `channelReadComplete` signals, and message ownership. Perform modifications consistently on the executor suited to the Channel and protocol; never swap a decoder casually in the middle of a partial frame.

## 5. Complete Example: TCP Server Creating a Pipeline per Connection

This example uses a TCP line protocol. Each client sends a UTF-8 line and the server replies `echo:<line>\n`. The server supports multiple clients without manually creating a thread per connection.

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

public final class PerConnectionPipelineServer {

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("Connected: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // String has already been processed by frame decoder and StringDecoder.
            ctx.writeAndFlush("echo:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo: simple logging. Production should use bounded logging.
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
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
                            .addLast("business", new EchoHandler());
                    }
                });

            // sync() in main: await server startup without blocking I/O callbacks.
            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("TCP echo listening on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 5.1. Analyzing Choices in the Code

| Line(s) | Meaning |
| --- | --- |
| `group(boss, workers)` | Boss accepts new connections; workers handle child Channel I/O. |
| `channel(NioServerSocketChannel.class)` | Selects the **TCP server socket** implementation, not the individual client Channel type. |
| `option(SO_BACKLOG, 128)` | **Server Channel** option related to the pending accept queue (exact semantics depend on OS). |
| `childOption(SO_KEEPALIVE, true)` | TCP socket option for **child Channels**. TCP keepalive does not replace application-protocol heartbeats. |
| `childHandler(ChannelInitializer<SocketChannel>)` | For each accepted Channel, configures its pipeline via `initChannel`. |
| `new LineBasedFrameDecoder(1024)` | Holds frame accumulation state **isolated per connection**; limits line length in bytes. |
| `new StringDecoder(...)`, `new StringEncoder(...)` | Converts between `ByteBuf` and `String` using UTF-8. |
| `new EchoHandler()` | Creates a separate handler per child Channel, making it easy to add per-session state later. |
| `ctx.writeAndFlush(...)` | Sends outbound from the business handler's context, passing through the preceding `StringEncoder`. |
| `ChannelFutureListener.CLOSE_ON_FAILURE` | Closes the Channel if the write fails; a simple demo policy. |
| `shutdownGracefully()` | Stops EventLoopGroups cleanly when leaving the server lifecycle. |

`System.out.println` inside callbacks is only for demo purposes; synchronous or excessive logging on an EventLoop can slow down **other Channels sharing that worker**. In real applications, use appropriate asynchronous/bounded logging and rate-limit log output.

### 5.2. Trying a Connection

After compiling with a compatible Netty 4.x release and running the server, open a TCP client (e.g., netcat if installed):

~~~text
nc 127.0.0.1 9000
xin chao
echo:xin chao
hello
echo:hello
~~~

This illustrates a sample CLI session, not live verified console output run here. Try opening two clients simultaneously, typing different lines, and observing that each connection's replies go strictly back to that client.

If you send `abc` **without a newline**, the business handler does not yet have a complete frame. Once `\n` arrives, the decoder emits the frame to the handler. Sending two lines in a single write causes the decoder to emit two separate messages.

### 5.3. Sequence Diagram of Initialization and Data Processing

~~~mermaid
sequenceDiagram
    autonumber
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Worker as Worker EventLoop
    participant Init as ChannelInitializer
    participant Pipe as Child pipeline
    participant Client as TCP client
    Main->>Boss: bind(server port) / server Channel
    Boss-->>Main: bind future completes
    Client->>Boss: TCP connection ready for accept
    Boss->>Worker: Create and register child Channel
    Worker->>Init: initChannel(child)
    Init->>Pipe: addLast(frame, decoder, encoder, business)
    Init-->>Pipe: Initializer is removed after installing handlers
    Worker->>Pipe: channelRegistered / channelActive
    Client->>Worker: sends bytes "hi\n"
    Worker->>Pipe: channelRead(ByteBuf)
    Pipe->>Pipe: frame + StringDecoder -> "hi"
    Pipe->>Worker: business calls ctx.writeAndFlush("echo:hi\n")
    Worker-->>Client: response bytes
~~~

This diagram shows only the **typical logical sequence**. Exact callback timings may vary depending on Channel registration state, executor, and transport. Never use this diagram to infer that "each arrow is one TCP packet" or "each handler is one thread."

## 6. Rules for Designing a Maintainable Pipeline

Beyond the minimal example, a real server typically adds extra functional layers. Place them according to **data flow and dependency order**, not by name:

| Component | Typical Position | Rationale |
| --- | --- | --- |
| `SslHandler` (TLS TCP) | Near the head of the pipeline so inbound/outbound bytes pass through TLS | Decrypts ciphertext before parsers read plaintext; encrypts outbound |
| `IdleStateHandler` | Before handlers consuming idle events and per protocol policy | Tracks inactivity/timeouts without sleeping on the EventLoop |
| Frame decoder | Before message decoder | Establishes frame boundaries and enforces size limits |
| Message decoder | After frame decoder | Converts bytes/frames into request objects |
| Authentication/validation | Before business handler | Rejects invalid messages, verifies session/permissions |
| Message encoder | Early enough on outbound so writes from business handler pass through it | Serializes responses to bytes |
| Business handler | After required decoding/validation layers | Runs business logic and writes responses/ACKs |

**Example TCP pipeline protected by TLS:**

~~~java
// sslContext must be built with valid cert/key configuration.
// Inside child TCP Channel initChannel:
ch.pipeline()
    .addLast("tls", sslContext.newHandler(ch.alloc()))
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new EchoHandler());
~~~

With TLS, TCP `channelActive()` **does not prove the TLS handshake is finished**. Observe `SslHandler.handshakeFuture()`, and allow application data only once security is established per system policy. Production deployments must manage certificates, peer verification where applicable, allowed ciphers/protocols, handshake errors, and timeouts. Never use test certificates or bypass peer verification in production.

### 6.1. Do Not Mix TCP and UDP Semantics

The `ServerBootstrap.childHandler(ChannelInitializer<SocketChannel>)` example above applies to **TCP**. For Netty UDP, you normally use `Bootstrap` with `NioDatagramChannel` and a pipeline directly on that datagram Channel; each inbound message is typically a `DatagramPacket` holding payload plus sender/recipient addresses. UDP **does not accept and spawn a child TCP Channel per sender**, and datagram boundaries are already preserved by the transport.

If a protocol runs over Unix domain **stream** sockets, framing is still needed just like a TCP stream, and you must select the Channel/EventLoopGroup classes suited to that transport and platform. Do not configure `NioServerSocketChannel` for Unix domain sockets merely by substituting a file path.

## 7. Handler Lifecycle, Exceptions, and Resource Cleanup

Commonly used callbacks when building pipelines:

| Callback / API | When Useful? |
| --- | --- |
| `handlerAdded(ctx)` | A handler is added to the pipeline; can prepare context-bound resources, mindful of executor timing |
| `channelRegistered(ctx)` | Child Channel is registered with an EventLoop |
| `channelActive(ctx)` | Channel is active at the transport layer |
| `channelRead(ctx, msg)` | Receives a message from the preceding handler (may be `ByteBuf`, frame, or decoded object) |
| `channelReadComplete(ctx)` | A read batch cycle finished; **does not mean a complete TCP request finished** |
| `exceptionCaught(ctx, cause)` | Catch point for errors propagated along the pipeline; log, clean up, and close Channel if appropriate |
| `channelInactive(ctx)` | Channel is no longer active; clean up per-connection state |
| `handlerRemoved(ctx)` | Handler is removed from the pipeline; release resources owned by the handler |

**Be careful:** when overriding `ChannelInboundHandlerAdapter` methods such as `channelActive` or `channelRead`, know when to call `ctx.fireChannelActive()`/`ctx.fireChannelRead(msg)` to forward events to the next handler. Failing to forward can stall the rest of the pipeline; forwarding and also releasing the message causes reference-counting errors.

### 7.1. ByteBuf Ownership When Chaining Handlers

`ByteBuf` is a reference-counted buffer. Common ownership scenarios:

| Scenario | Correct Ownership |
| --- | --- |
| `ChannelInboundHandlerAdapter` inspects then forwards `ByteBuf` | Call `ctx.fireChannelRead(msg)`; **do not** release after transferring ownership |
| Handler consumes `ByteBuf` without forwarding | Release along every exit path including errors, typically via `ReferenceCountUtil.release(msg)` |
| `SimpleChannelInboundHandler<ByteBuf>` | Auto-releases the message after `channelRead0()` by default |
| Echoing the inbound `ByteBuf` inside `SimpleChannelInboundHandler` | Usually requires `msg.retain()` before passing buffer ownership to outbound write |
| Keeping `ByteBuf` beyond the callback or across executors | Must copy or `retain()`/`release()` strictly per ownership transfer |

Example echoing a `ByteBuf` inside an auto-releasing handler:

~~~java
// Inside SimpleChannelInboundHandler<ByteBuf>:
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // A new reference is transferred to the outbound pipeline.
    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Because the handler auto-releases the inbound reference when the callback returns, `retain()` gives outbound its own valid reference. If a custom queue or async task holds a buffer past the callback, **the recipient must release its transferred ownership** on completion, including on error paths. Never store a `ByteBuf` in a handler field shared across clients without strict ownership rules.

### 7.2. What If Handler Initialization Fails?

`initChannel(...)` can throw an exception due to misconfiguration, failing handler constructors, or unavailable resources. Netty handles exceptions in `ChannelInitializer` and closes the Channel on initialization failure paths; the application must still log properly and never assume a Channel is ready just because TCP connect completed.

The rule is **never let a child Channel with a half-built pipeline accept requests normally**. For non-Netty resources created inside `initChannel(...)`, ensure closing/releasing on error paths. Never treat a setup failure as "success" and let arbitrary bytes pass through a pipeline missing its decoders.

## 8. Decoupling Blocking Work from the EventLoop in Pipeline Design

A valid `ChannelInitializer` can still yield poor performance if the business handler runs synchronous JDBC, `Thread.sleep()`, `Future.get()`, `join()`, or heavy CPU calculations. One worker EventLoop may serve many Channels; one slow callback delays all other Channels.

Pattern using a dedicated executor for a handler:

~~~java
// Create once at server level and manage lifecycle with the application.
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// Inside initChannel:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessExecutors, "business", new BusinessHandler());

// On shutdown, call businessExecutors.shutdownGracefully().
// Imports from io.netty.util.concurrent.* and related handler classes.
~~~

`BusinessHandler` is an application-defined class. When registered with an `EventExecutorGroup` overload, that handler's callbacks are dispatched on the dedicated executor. Upstream codecs still run on their assigned executor (normally the Channel's EventLoop).

**Offloading limits:** executors also have finite threads, queues, and CPU; head-of-line blocking can still occur in the business pool. Configure bounded concurrency, bounded queues, timeouts, overload policies, and cancellation. With genuinely non-blocking APIs, you can keep handlers lean and handle results via callbacks instead of pushing blocking calls onto a pool.

When an asynchronous result arrives from an external thread, if you must update Channel/handler state, dispatch the update back to **the executor owning that state** (e.g., `ctx.executor().execute(...)`), verify the Channel is still active, and avoid touching released `ByteBuf`s. If two requests on the same Channel complete out of order, the application must enforce correlation IDs or response reordering as required by the protocol.

## 9. How Backpressure and Limits Must Fit into the Pipeline

A pipeline with proper encoders/decoders can still exhaust memory if clients send too fast or read replies too slowly.

- **Inbound framing:** configure `maxFrameLength`, message limits, timeouts, validation, and concurrent in-flight request caps.
- **Outbound:** monitor `Channel.isWritable()` along with `channelWritabilityChanged()`; `WriteBufferWaterMark` signals Netty queue status, but does not automatically cap all memory the application allocates.
- **Pause the source:** when a Channel becomes unwritable, slow down the producer or pause reading per policy. If using `AUTO_READ` to throttle inbound traffic, ensure a path exists to re-enable it.
- **Never block:** do not write `while (!ctx.channel().isWritable())`, `Thread.sleep()`, or `future.sync()` inside callbacks to "wait on the network."
- **Per-channel state:** handlers or Channel attributes can track pending request counts for throttling; with `@Sharable` handlers, per-Channel state must never live in shared instance fields.

Example configuration in `ServerBootstrap`:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
// Thresholds are illustrative; measure real workloads to choose values.
// import io.netty.channel.WriteBufferWaterMark;
~~~

Here, when pending outbound bytes exceed the high watermark, the Channel transitions to `isWritable() == false`; when they drop below the low watermark, it becomes writable again. **Writable state does not mean the client has processed the response.** For protocols requiring business completion confirmation, implement ACKs, request IDs, and timeouts at the application layer.

## 10. Testing ChannelInitializer with EmbeddedChannel

`EmbeddedChannel` runs handlers and codecs in a test harness **without opening real TCP sockets**. This lets you test pipeline setup order, fragmented framing, encoded responses, and `ByteBuf` cleanup.

The example below uses JUnit 5 and Netty 4.x. Instead of binding port 9000, we feed bytes into a simulated Channel and inspect outbound `ByteBuf`s.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConnectionPipelineTest {

    private EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                ch.pipeline()
                    .addLast("frame", new LineBasedFrameDecoder(64))
                    .addLast("decoder", new StringDecoder(
                        StandardCharsets.UTF_8))
                    .addLast("encoder", new StringEncoder(
                        StandardCharsets.UTF_8))
                    .addLast("business",
                        new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                ctx.writeAndFlush("echo:" + line + "\n");
                            }
                        });
            }
        });
    }

    @Test
    void oneFrameAcrossTwoReadsProducesOneEncodedReply() {
        EmbeddedChannel ch = newChannel();
        try {
            assertNotNull(ch.pipeline().get("frame"));
            assertNotNull(ch.pipeline().get("business"));

            // No newline yet: decoder buffers it, handler emits no reply.
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "hel", StandardCharsets.UTF_8)));
            assertNull(ch.readOutbound());

            // Completes frame, handler produces String, encoder emits ByteBuf.
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "lo\n", StandardCharsets.UTF_8)));
            ByteBuf reply = ch.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("echo:hello\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void differentChannelsKeepTheirPipelineStateIndependent() {
        EmbeddedChannel a = newChannel();
        EmbeddedChannel b = newChannel();
        try {
            // A still has a partial frame; B has a complete frame.
            assertFalse(a.writeInbound(Unpooled.copiedBuffer(
                "A-", StandardCharsets.UTF_8)));
            assertFalse(b.writeInbound(Unpooled.copiedBuffer(
                "B\n", StandardCharsets.UTF_8)));

            assertNull(a.readOutbound());
            ByteBuf bReply = b.readOutbound();
            assertNotNull(bReply);
            try {
                assertEquals("echo:B\n",
                    bReply.toString(StandardCharsets.UTF_8));
            } finally {
                bReply.release();
            }

            assertFalse(a.writeInbound(Unpooled.copiedBuffer(
                "ok\n", StandardCharsets.UTF_8)));
            ByteBuf aReply = a.readOutbound();
            assertNotNull(aReply);
            try {
                assertEquals("echo:A-ok\n",
                    aReply.toString(StandardCharsets.UTF_8));
            } finally {
                aReply.release();
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Interpreting test behavior:**

- `writeInbound(...)` returns `false` in this test because no messages **remain waiting in `EmbeddedChannel`'s inbound queue**: the business handler consumed the string. It does **not** mean no outbound reply was generated.
- `readOutbound()` returns a `ByteBuf` produced by `StringEncoder`. The test must `release()` the read buffer to prevent leaks.
- Two `EmbeddedChannel` instances initialize separately with independent frame-accumulating decoders. A only emits its line once its own newline arrives, never taking bytes from B.
- `finishAndReleaseAll()` cleans up remaining queued messages when the test ends.

`EmbeddedChannel` verifies **pipeline/codec/ownership logic**, not integration aspects like real bind, accept, boss/worker dispatch, network TLS handshakes, multi-socket throughput, or OS limits.

### 10.1. Additional Tests to Include

| Scenario | Expected Outcome |
| --- | --- |
| Send two lines in one `writeInbound` | Two corresponding replies, in order |
| Line exceeds `maxFrameLength` | Decoder raises error per policy, refuses unbounded message |
| Handler throws exception | Error observed / Channel closed per policy, resources released |
| Misconfigured Channel initialization | Pipeline missing components is not treated as ready for requests |
| Client disconnects during async work | Does not write to closed Channel, does not leak reference-counted messages |
| Slow consumer | Bounded queue, pause/resume on writability per policy |
| Pipeline with TLS | Correct TLS/codec ordering, handshake and certs verified in integration tests |

## 11. Real-World Mistakes When Using ChannelInitializer

| Symptom | Root Mistake | Remedy |
| --- | --- | --- |
| TCP server binds successfully but requests skip decoders | Put codecs in `bootstrap.handler(...)` instead of `childHandler(...)` | Attach business pipeline to **child Channels** |
| Two clients share data or state | Reused stateful handler instance across Channels | Create fresh handler instances or design safe `@Sharable` |
| Calling `ctx.writeAndFlush(String)` causes outbound type error | `StringEncoder` misplaced or omitted | Check outbound path and handler order |
| `StringDecoder` receives partial requests | Missing framing decoder for TCP stream | Place `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` earlier |
| No message ever arrives | Client missing delimiter, wrong length prefix, or exceeds max frame | Check sender/receiver framing and error handling |
| Heavy handler slows down other clients | Blocking JDBC/HTTP or heavy CPU on worker EventLoop | Offload / use async APIs and bound queues |
| `IllegalReferenceCountException` | Released message after forwarding, or used buffer after auto-release | Audit ownership, retain/release in the right spots |
| Server TLS behaves unpredictably | `SslHandler` placed after message decoder, or processed before handshake | Position TLS first and monitor handshake |
| Memory grows with slow-reading clients | Missing backpressure / outbound queue bounds | Use `isWritable()`, watermarks, pause/resume producer |
| Adding handlers mid-stream yields unpredictable state | Swapping decoders mid-frame without managing cumulation | Switch protocols only at well-defined boundaries |

## 12. Self-Practice Exercises

**Exercise A — Attach in the right place.** Given a TCP server with `bootstrap.handler(new LoggingHandler(...))` and `bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {...})`, draw the server Channel and two child Channels. Mark which handlers belong to the server Channel and which read each client's request bytes. Explain why putting a frame decoder on the server Channel is wrong.

**Exercise B — Reverse handler order.** Move `StringEncoder` after `EchoHandler` while keeping `ctx.writeAndFlush(String)`. Predict whether outbound passes through the encoder and why. Then try `channel.writeAndFlush(...)` and compare where the outbound event starts. Restore the correct order and write an `EmbeddedChannel` test to prevent regression.

**Exercise C — TCP fragmentation.** Feed `"he"`, `"llo"`, and `"\n"` sequentially into the pipeline. Record when the business handler runs and how many replies are emitted. Feed a single buffer containing `"one\ntwo\n"`; the handler must receive **two** messages.

**Exercise D — Per-connection isolated state.** Write a `SessionHandler` keeping an `int requestsSeen` field per client. Open two Channels; A sends three lines, B sends one line. Verify results A=3 and B=1. Test what goes wrong if the same handler instance is shared, and how to fix it.

**Exercise E — Security and operations.** Add `SslHandler` at the start of the pipeline, add `IdleStateHandler` before the business handler, and configure frame/backpressure limits. Redraw both inbound and outbound flows; specify the order of TLS handshake, decoding, authentication, and writing responses. Never treat TCP `channelActive` as proof that TLS is complete.

**Exercise F — Measure blocking.** In a demo with one worker EventLoop, add `Thread.sleep(2000)` to client A's business handler, then send PING from client B assigned to the same worker. Measure B's latency; then remove the sleep or offload the work. This test requires real sockets—do not rely on `EmbeddedChannel` to reason about thread assignment.

## 13. Checklist for Reviewing a New Pipeline

- [ ] `ServerBootstrap.handler` and `childHandler` target the proper Channels.
- [ ] `initChannel` only configures and never waits on blocking calls.
- [ ] Each child Channel has its own pipeline; stateful handlers are instantiated per Channel.
- [ ] If a handler is shared, `@Sharable`, thread-safety, and per-Channel state are verified.
- [ ] Frame decoder precedes message decoder with a bounded max frame length.
- [ ] Inbound/outbound encoders sit on the right side relative to how the business handler writes.
- [ ] `SslHandler` and authentication are ordered consistently with the protocol.
- [ ] Exceptions, inactive, handler removal, and shutdown release all resources cleanly.
- [ ] `ByteBuf` ownership is clear—never both forwarded and released.
- [ ] Business handlers avoid blocking EventLoops; executors have bounded queues and timeouts.
- [ ] Backpressure protects against slow clients without unbounded queue growth.
- [ ] `EmbeddedChannel` tests cover split/coalesced frames, outbound replies, and independent Channels.
- [ ] Integration tests verify bind/accept, TLS, timeouts, and real limits.

## 14. References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — server bootstrap examples, `ChannelInitializer`, and pipelines.
- [`ChannelInitializer` API](https://netty.io/4.1/api/io/netty/channel/ChannelInitializer.html) — initialization mechanism and lifecycle.
- [`ServerBootstrap` API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — `handler`, `childHandler`, channel options.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — inbound/outbound events and pipeline mutation.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — event propagation and writing via context.
- [`LineBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — line-based framing.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing handlers and codecs.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — managing `ByteBuf` lifecycle.

*Scope of applicability:* APIs and examples target Netty 4.x; verify exact dependency versions, executors, and transports before deploying in production. Deep content QA and integration testing belong to the next validation stage of the workflow.*
