# Bootstrap, ServerBootstrap, and ChannelInitializer

## 1. Three Components That Appear Before the Application Processes a Single Message

A TCP server written with Netty typically starts with statements like these:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(/* codecs and business handlers */);
        }
    });

ChannelFuture bindFuture = server.bind(9000);
```

Here, `ServerBootstrap` is not the listening socket itself; `ChannelInitializer` is not the sole place handling data; and `bind()` is not a call guaranteeing the server is immediately ready. This code is simply **configuring how Netty creates channels, registers them with event loops, attaches pipelines, and starts I/O**.

To build asynchronous clients/servers in the `RUNTIME_NETWORK_ENGINE_NETTY` module, we must clearly distinguish the roles of these three components:

- **`Bootstrap`:** configures and initializes a client-side channel or a general-purpose channel type such as UDP.
- **`ServerBootstrap`:** configures and initializes a server's listening channel, while also specifying how accepted child channels from client connections are configured.
- **`ChannelInitializer`:** provides logic to set up the `ChannelPipeline` for each channel when it is initialized/registered. It ensures every connection receives the appropriate chain of codecs and handlers.

This belongs to the **Netty Architecture** chapter. The relationship between bootstrap, event loop, channel, and pipeline governs how an application implements TCP/UDP, protects event loops from blocking tasks, manages `ByteBuf` and reference counting, applies backpressure/TLS, and tests with `EmbeddedChannel`.

## 2. Visualizing the Server and Client Startup Journey

```mermaid
flowchart TD
    SB["ServerBootstrap<br/>group(boss, workers), channel(), childHandler()"]
    B["Bootstrap<br/>group(clientGroup), channel(), handler()"]
    SL["Server Channel<br/>listening on TCP port"]
    AC["Accepted connection<br/>dedicated Child Channel for client"]
    CC["Client Channel<br/>connecting to server"]
    EL["Boss EventLoop<br/>monitors listen/accept"]
    EW["Worker EventLoop<br/>monitors child Channel"]
    EC["Client EventLoop"]
    P1["Child ChannelPipeline<br/>decoder → handler → encoder"]
    P2["Client ChannelPipeline<br/>decoder → handler → encoder"]
    SB -->|bind| SL
    SL --> EL
    EL -->|accept| AC
    AC --> EW
    EW --> P1
    B -->|connect| CC
    CC --> EC
    EC --> P2
    CC <-->|TCP| AC
```

**Key takeaway:** a server has two kinds of channels to distinguish:

1. **Server channel** (e.g., `NioServerSocketChannel`): represents the listening socket; accepts new connections; normally attached to the boss event loop.
2. **Child channel** (e.g., `NioSocketChannel`): represents one accepted TCP connection; has its own pipeline and lifecycle, typically registered on a worker event loop.

A client using `Bootstrap` creates a channel representing an **outbound connection**. For TCP, this channel is typically `NioSocketChannel`. For UDP, a `Bootstrap` can create a `NioDatagramChannel`; there is no accept step spawning child channels like a TCP server.

Note: the diagram illustrates a typical architecture using Java NIO and does not imply every environment only has one boss/worker or that each connection gets its own thread.

## 3. What Is Bootstrap and When Is It Used?

`Bootstrap`, in package `io.netty.bootstrap`, provides configuration to create and register **one channel** serving a connection/I/O endpoint purpose. Common operations:

```java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(/* client handlers */);
        }
    });

ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);
```

Each method plays a distinct role:

| Call | Purpose |
| --- | --- |
| `group(EventLoopGroup)` | Provides the event loop group to register and handle the created channel |
| `channel(ChannelClass)` or `channelFactory(...)` | Selects the channel/transport type to instantiate |
| `option(ChannelOption, value)` | Sets options for the created channel, such as connection timeout |
| `handler(ChannelHandler)` | Registers the initial handler, usually a `ChannelInitializer` to set up the pipeline |
| `remoteAddress(...)` | Can preconfigure the destination address for connect operations |
| `connect(...)` | Creates/registers the channel and initiates an outbound connection, returning `ChannelFuture` |
| `bind(...)` | Binds the channel to a local address, commonly used for endpoints like UDP |

**Not every `Bootstrap` has to call `connect()`.** With UDP, an application can `bind()` to a local port to receive datagrams without establishing a TCP session. For a TCP client, `connect()` is the typical operation.

`Bootstrap` holds configuration for channel initialization. Runtime data-processing code lives in **the channel's pipeline**, not inside the bootstrap object itself.

## 4. How Does ServerBootstrap Differ from Bootstrap?

`ServerBootstrap` is designed for **connection-accepting** servers. A TCP server must manage both the listening channel and accepted channels; therefore it offers separate configuration for both sides:

| Aspect | `Bootstrap` | `ServerBootstrap` |
| --- | --- | --- |
| Typical purpose | TCP client, UDP endpoint, outbound connection channel | TCP server and servers with a listening socket |
| Primary channel | Typically `NioSocketChannel` or `NioDatagramChannel` | Typically `NioServerSocketChannel` |
| Event loops | `group(group)` | `group(bossGroup, workerGroup)` |
| Handler for created channel | `handler(...)` | `handler(...)` for the **server channel** |
| Handler for accepted connections | No child-accept concept | `childHandler(...)` for **each child channel** |
| Channel options | `option(...)` | `option(...)` for server channel, `childOption(...)` for child |
| Startup | `connect(...)` or `bind(...)` | `bind(...)` to listen on an address/port |

### 4.1. What Does `group(bossGroup, workerGroup)` Do?

- **Boss event loop group** receives events to accept new connections on the server channel.
- **Worker event loop group** is used to register accepted child channels and then process their read/write events.
- One worker event loop **can manage many connections**. There is no rule of "one child channel = one thread."
- A server can be configured with a single group for both roles when appropriate, though separating boss/worker clarifies responsibilities and is the common setup.

At high connection counts, increasing event loop counts does not automatically scale throughput linearly. Bottlenecks may arise from thread-blocking handlers, CPU, direct memory, TLS, databases, or client read speeds.

### 4.2. `handler(...)` Versus `childHandler(...)`

This is the most common architectural mistake when starting out with `ServerBootstrap`.

```java
ServerBootstrap b = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO))       // Server Channel
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new EchoHandler()
            );                                        // Child Channel
        }
    });
```

In this excerpt, the `LoggingHandler` in `handler(...)` belongs to the **server channel** pipeline; the decoders and `EchoHandler` belong to each **client socket** pipeline. To handle `channelRead` containing application data from each client, configure it in `childHandler(...)`.

If you place TCP business decoders inside `ServerBootstrap.handler(...)`, those decoders will not receive the byte streams of client connections as expected.

## 5. ChannelInitializer: Building Pipelines at the Right Time for the Right Channel

`ChannelInitializer<C extends Channel>` is a specialized `ChannelInboundHandler` for pipeline setup. You implement:

```java
@Override
protected void initChannel(SocketChannel channel) {
    channel.pipeline()
        .addLast("frameDecoder", new LineBasedFrameDecoder(8192))
        .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
        .addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8))
        .addLast("business", new EchoHandler());
}
```

Netty runs this initialization logic when the channel is prepared/registered, so the handlers actually process events for that channel. Once setup finishes, `ChannelInitializer` is removed from the pipeline; the added handlers remain active.

Properties to understand:

- **Each channel has its own pipeline.** A TCP server accepting 1,000 connections normally has 1,000 child channels and 1,000 separate pipelines.
- **Do not store per-connection state in shared fields of the initializer.** Instantiate stateful handlers per channel inside `initChannel`, or use `Channel.attr(...)` to attach state to each channel.
- **Do not share a handler that does not support sharing.** Stateful handlers, such as decoders accumulating bytes, generally must be instantiated fresh for each channel.
- **Handler insertion order matters.** Frame decoders, payload decoders, authentication, and business handlers must be arranged per protocol; outbound encoders must also sit in positions traversed by write operations.
- **Do not run long blocking work inside `initChannel`.** Pipeline initialization is a brief step in the I/O lifecycle; running database queries or synchronous HTTP calls here delays connection registration.

### 5.1. Why Not Create One Decoder and Attach It to Multiple Pipelines?

The following example is **wrong** for stateful decoders:

```java
// Do not share ByteToMessageDecoder across connections.
LineBasedFrameDecoder sharedDecoder = new LineBasedFrameDecoder(8192);

new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(sharedDecoder); // WRONG.
    }
};
```

`LineBasedFrameDecoder` is stateful and is not designed to share one instance across multiple channels. Reusing it can be rejected by Netty or cause severe state corruption, depending on handler type. The right way is:

```java
new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
    }
};
```

Truly stateless handlers annotated `@ChannelHandler.Sharable` can be reused **when the developer guarantees thread-safe logic and proper sharing rules**. The initializer itself can be reused by the bootstrap across many channels; it is the handlers created inside that must be chosen according to their actual statefulness.

### 5.2. ChannelInitializer Is Not a Data Decoder

`ChannelInitializer` only **sets up the pipeline**, whereas `LineBasedFrameDecoder`, `StringDecoder`, `SslHandler`, and business handlers run when data arrives. To mutate a pipeline dynamically after connecting (for example after a handshake or protocol negotiation), code can operate directly on `ChannelPipeline`; you do not re-run `initChannel` per message.

## 6. Complete Example: TCP Echo Server

The following server receives UTF-8 text lines and replies `ECHO: <content>`. Each connection has its own pipeline. The example uses **Netty 4.x** APIs; the Java project needs compatible Netty dependencies and a matching Java version.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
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
import io.netty.handler.logging.LogLevel;
import io.netty.handler.logging.LoggingHandler;

import java.nio.charset.StandardCharsets;

public final class EchoServer {
    private static final int PORT = 9000;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)

                // handler() applies to the connection-accepting server channel.
                .handler(new LoggingHandler(LogLevel.INFO))

                // childHandler() applies to each TCP client channel.
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ChannelFuture writeFuture =
                                        ctx.writeAndFlush("ECHO: " + line + "\n");
                                    writeFuture.addListener(
                                        ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // bind() is asynchronous; sync() on main waits for bind success.
            Channel serverChannel =
                bootstrap.bind(PORT).sync().channel();
            System.out.println("Server listening on " + PORT);

            // Wait on the main thread for server channel closure.
            serverChannel.closeFuture().sync();
        } finally {
            // Trigger shutdown of both groups even if bind fails.
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

### Server Timeline

1. Create two `NioEventLoopGroup` instances. They provide event loops for the server channel and child channels.
2. Create `ServerBootstrap`, choosing `NioServerSocketChannel` for the TCP listening socket.
3. Set `SO_BACKLOG` on the server channel and `SO_KEEPALIVE` on accepted client sockets.
4. Register a handler observing server channel events; configure the child initializer for every new connection.
5. `bind(PORT)` starts creating, registering, and binding the server channel. `ChannelFuture` reports completion.
6. When a client connects, Netty creates a child channel and executes pipeline initialization for that channel.
7. `LineBasedFrameDecoder` accumulates bytes until a full line; `StringDecoder` turns the frame into `String`; the business handler writes a reply; `StringEncoder` encodes the outbound `String` into bytes.
8. When stopping the server, close the server channel and shut down both event loop groups to release resources.

Run the server in a Java process. With a TCP client able to send lines, e.g. `nc 127.0.0.1 9000` if `netcat` is installed, type `hello` and press Enter. The server responds:

```text
ECHO: hello
```

`LineBasedFrameDecoder` is required because **TCP does not preserve write boundaries**. One read may contain half a line or multiple lines; the decoder accumulates bytes so the handler only receives complete delimiter-terminated messages. That is an application-defined protocol boundary.

### Why Does the Code Use `sync()` While Still Being Asynchronous?

`bootstrap.bind(...)` returns a `ChannelFuture`. In the program above, `sync()` is called on the **`main` thread** to orchestrate server lifecycle: proceeding only once bind succeeds. This wait style fits CLI-launched processes.

**Never call `sync()` or `await()` inside event loop callbacks** (e.g., `channelRead0`, `channelActive`, or `initChannel`) to wait on I/O: that can stall or deadlock because the same event loop must process the result being awaited. Inside handlers, attach a listener to the future:

```java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        ctx.close();
    }
});
```

A succeeded write future reports that the write finished locally per Netty's API; **it is not confirmation that the client application processed the message**.

## 7. Complete Example: TCP Client Using Bootstrap

The client connects to the server above, sends one line, reads one reply line, and closes the connection.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    ctx.writeAndFlush("xin chao Netty\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String reply) {
                                    System.out.println("Server: " + reply);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel ch = bootstrap.connect("127.0.0.1", 9000)
                                  .sync()
                                  .channel();
            ch.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

When running the client with the server already started, expected output is:

```text
Server: ECHO: xin chao Netty
```

The client has **one** group to execute I/O for the connected channel. There is no boss group because this TCP client does not listen for or accept incoming connections.

On the client, `channelActive()` fires when the channel becomes active; the code sends a line ending with `\n`. The server decodes and replies; the client receives the line via its decoder and closes the connection. If the server is not running, `connect(...).sync()` fails and the `finally` block still initiates group shutdown.

Both client and server add `StringEncoder` into the pipeline **before the business handler**. When the handler calls `ctx.writeAndFlush(...)`, outbound events walk backward through the matching encoder, so the string is encoded into bytes before sending.

## 8. Configuring ChannelOption in the Right Place

Netty supports configuring options on the bootstrap to apply to newly created channels. However, **parent channel** and **child channel** are two distinct objects.

| Method | Configured Target | Example |
| --- | --- | --- |
| `ServerBootstrap.option(...)` | Listening server channel | `SO_BACKLOG` |
| `ServerBootstrap.childOption(...)` | Accepted child channel | `SO_KEEPALIVE`, `TCP_NODELAY`, `WRITE_BUFFER_WATER_MARK` |
| `Bootstrap.option(...)` | Created client or endpoint channel | `CONNECT_TIMEOUT_MILLIS`, `TCP_NODELAY` |
| `Channel.config().setOption(...)` | Existing specific channel, if option is supported | Changing an option at runtime |

### Commonly Seen Options

- `SO_BACKLOG` is the requested backlog size for the listening socket, though the OS may cap how it is applied. It is **not** an application business queue length.
- `SO_KEEPALIVE` enables OS-configured TCP keepalive; it **does not replace** application heartbeats or session validation logic.
- `TCP_NODELAY` affects TCP's Nagle algorithm; it **does not turn TCP into a message transport**.
- `CONNECT_TIMEOUT_MILLIS` controls how long Netty waits for connect completion.
- `WRITE_BUFFER_WATER_MARK` defines pending write-byte thresholds controlling `Channel.isWritable()`. This signal helps backpressure, but does not automatically stop a producer from generating data.
- `AUTO_READ` adjusts whether the channel automatically continues reading. When disabled, the application must have a resume-reading strategy and understand protocol implications.

Sample configuration for TCP child channels in `ServerBootstrap`:

```java
bootstrap
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
```

Import `io.netty.channel.WriteBufferWaterMark` when using the configuration above. Example values must be tuned for throughput, payloads, memory, and client speed. Merely raising watermarks without throttling producers can make the server buffer even more data.

## 9. ChannelInitializer Pipeline: Inbound, Outbound, and TLS

Initializing the pipeline in the right order matters more than merely "having all the handlers."

Example server receiving line-based frames over TLS:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(
        sslContext.newHandler(ch.alloc()),   // TLS for the connection.
        new LineBasedFrameDecoder(8192),    // Restore line boundaries.
        new StringDecoder(StandardCharsets.UTF_8),
        new StringEncoder(StandardCharsets.UTF_8),
        new AuthHandler(),                   // Application-written handler.
        new BusinessHandler()                // Application-written handler.
    );
}
```

In this example `sslContext` must be created/configured beforehand; `AuthHandler` and `BusinessHandler` are illustrative classes implemented by the application.

```mermaid
flowchart LR
    I["Encrypted TCP bytes"] --> T["SslHandler<br/>TLS decryption"]
    T --> F["Frame decoder"]
    F --> D["Data decoder"]
    D --> A["AuthHandler"]
    A --> H["BusinessHandler"]
    H --> E["Data encoder<br/>outbound"]
    E --> O["SslHandler<br/>outbound TLS encryption"]
    O --> W["Write bytes to TCP"]
```

The diagram shows the **logical processing flow**. In a real pipeline, inbound events travel head-to-tail through inbound handlers; outbound operations walk backward toward the pipeline head through matching outbound handlers. Thus, encoder placement and calling `ctx.writeAndFlush(...)` determine which outbound handlers are visited.

### Reference Counting and Sharing Handlers

- Inbound `ByteBuf` instances may be released by decoders or auto-releasing handlers, depending on class and configuration. When handing buffers to async tasks, copy or `retain()` then `release()` with matching ownership.
- A `SimpleChannelInboundHandler<ByteBuf>` normally auto-releases the message after `channelRead0` in default mode. Do not keep references to the buffer after the callback without managing reference counts.
- Stateful decoders should not be shared across channels. Stateless handlers can consider `@Sharable` if genuinely safe.
- Always create `SslHandler` per connection; a TLS session carries its own state, so a single handler instance must never be shared across sockets.

## 10. Lifecycle: From Bootstrap to ChannelFuture and Shutdown

Ensuring a server operates properly requires more than "being able to call `bind()`." You must observe initialization, I/O, and shutdown lifecycles.

```mermaid
sequenceDiagram
    participant M as Main thread
    participant B as ServerBootstrap
    participant G as EventLoopGroup
    participant S as Server Channel
    participant C as Child Channel
    participant P as Child ChannelPipeline
    M->>B: group + channel + childHandler
    M->>B: bind(port)
    B->>G: Create/register server channel
    G->>S: Bind and listen
    S-->>M: bind ChannelFuture completes
    Note over M: Wait with sync() only in main if needed
    C->>S: TCP connection arrives at server
    S->>G: Accept new connection
    G->>C: Register child channel
    C->>P: ChannelInitializer configures pipeline
    C->>P: channelActive / channelRead / write ...
    C-->>P: channelInactive / close
    M->>S: close() on server stop
    M->>G: shutdownGracefully()
```

Exact internal sequencing of initializer calls, channel registration, and pipeline events can depend on channel type and transport. What matters for application programming is that **the pipeline is ready when I/O events requiring handling begin**, and each channel has an independent lifecycle.

### Understanding the Futures

| Future | What Result Does It Represent? | Common Usage |
| --- | --- | --- |
| `bootstrap.bind(...).sync()` | Server channel bind outcome | In `main`, check whether the server opened the port successfully |
| `bootstrap.connect(...).sync()` | Client connect outcome | In `main` or orchestration code, confirm client connection succeeded |
| `channel.writeAndFlush(msg)` | Local write operation outcome | Attach a listener to handle errors; do not block the event loop |
| `channel.closeFuture()` | Channel closed event | Track lifecycle or await shutdown in `main` |
| `group.shutdownGracefully()` | Event loop group shutdown progress | Stop accepting tasks and free resources via graceful shutdown |

**Never shut down `EventLoopGroup` immediately after sending one request expecting pending I/O to finish.** Decide when channels are closed and pending reads/writes are drained per policy. In a server, groups typically live for the entire lifetime of the process or service.

### Do Not Accidentally Recreate Groups per Connection

The following pattern is inappropriate for normal servers:

```java
// Anti-pattern: creating a new EventLoopGroup on every accept.
EventLoopGroup perClientGroup = new NioEventLoopGroup();
// Spawns excessive threads, overhead, and unmanageable resources.
```

Create properly sized groups, reuse them to drive many channels, and shut them down in a controlled way. Each channel still gets its own pipeline and handlers to hold per-connection state.

## 11. Common Configuration Mistakes

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Server binds fine but receives no business data | Placed TCP read handlers in `ServerBootstrap.handler(...)` | Move decoders/handlers into `childHandler(...)` |
| `IllegalStateException` when accepting multiple connections | Reused a non-sharable handler across multiple pipelines | Instantiate new handlers inside `initChannel` |
| Server bind fails with "address already in use" | Port already taken by another process or invalid bind config | Pick an available port/address; inspect listening sockets |
| Client connection times out | Wrong host/port, firewall, or server not ready | Check `connect` future, address, timeout, and network |
| Server handling one client slows down other clients | Blocking or heavy CPU handler on worker event loop | Offload blocking/heavy CPU work to an appropriate executor |
| Client sends `String` but outbound pipeline fails | Missing `StringEncoder` or misplaced encoder | Place encoder on the outbound path reached by the write call |
| Messages arrive coalesced or split | Missing framing decoder, assuming one read equals one message | Use `LineBasedFrameDecoder` or length-field decoder |
| Memory grows with connections/traffic | Long-lived handlers/buffers, missing release, unbounded outbound queue | Audit `ByteBuf` ownership, cap pending writes |
| TLS handshake fails to complete | Wrong cert, trust, protocol, `SslHandler` position, or non-TLS peer | Check handshake future, certificates, and pipelines at both ends |
| Calling `.sync()` inside handler hangs | Waiting on a result from the very event loop being blocked | Attach a listener or use asynchronous handling |

### Real-World Scenario: Gateway with Many Device Connections

A TCP gateway receives telemetry from 20,000 devices. An appropriate setup typically has **one `ServerBootstrap`**, one boss group, and one worker group reused across many child channels. Each child channel has a binary frame decoder, device-identity handler, message handler, and ACK encoder.

Having 20,000 connections does not require creating 20,000 worker threads, yet each connection still consumes kernel and JVM resources. The application must enforce limits on connection count, frame size, timeouts, queue capacities, and concurrent business tasks. If the storage backend is slow, worker event loops must not block on synchronous JDBC; offload work to an appropriate executor while enforcing backpressure.

## 12. Testing and Observability

You can test **the pipeline configured by your initializer** using `EmbeddedChannel` without opening TCP sockets. The example below feeds line-based data into the pipeline and verifies replies:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EchoPipelineTest {
    @Test
    void repliesToCompleteLineOnly() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    ctx.writeAndFlush("ECHO: " + line + "\n");
                }
            }
        );

        try {
            // No \n yet, decoder has not emitted a message.
            ch.writeInbound(
                Unpooled.copiedBuffer("hel", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Remaining bytes complete frame "hello\n".
            ch.writeInbound(
                Unpooled.copiedBuffer("lo\n", StandardCharsets.UTF_8));

            ByteBuf reply = ch.readOutbound();
            try {
                assertNotNull(reply);
                assertEquals(
                    "ECHO: hello\n",
                    reply.toString(StandardCharsets.UTF_8));
                assertNull(ch.readOutbound());
            } finally {
                if (reply != null) {
                    reply.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test verifies codecs and handlers matching an initializer's pipeline; it **does not directly test `bind()`, `connect()`, backlog, or socket accept**. To verify bootstrap behavior for real, add integration tests that bind a server on an OS-assigned ephemeral port, connect a real client, send frames, and verify responses, timeouts, and connection closure.

Also monitor:

- Bind/connect outcomes via `ChannelFuture`, active channel count, and accept rate.
- Event loop lag and handler execution durations.
- Frame sizes, decoder error counts, `ByteBuf` leaks, and direct memory.
- Pending write bytes, `isWritable()`, and backpressure trigger counts.
- TLS handshake success/failure when deploying encrypted connections.

Logging metadata such as channel ID, remote address, connection timestamp, and error codes aids debugging; avoid logging raw sensitive payloads unnecessarily.

## 13. Self-Check Questions

1. Why does a TCP server need `ServerBootstrap`, while a TCP client can use `Bootstrap`?
2. Which two channel types do `ServerBootstrap.handler(...)` and `ServerBootstrap.childHandler(...)` apply to?
3. Can a single worker `EventLoop` handle 100 TCP connections? Why is that different from "one thread per socket"?
4. When is `ChannelInitializer` invoked, and does the pipeline still need the initializer present to read messages after setup?
5. Why should you not share one `LineBasedFrameDecoder` across multiple connections? When is `@Sharable` appropriate?
6. When `bootstrap.connect()` returns a `ChannelFuture`, can you immediately conclude the connection succeeded?
7. Why does calling `ctx.writeAndFlush(String)` require an appropriate encoder along the outbound path?
8. Should `SO_BACKLOG`, `TCP_NODELAY`, and `WRITE_BUFFER_WATER_MARK` be set via `option` or `childOption` on a server? Explain.
9. In a TLS + length-prefix + JSON setup, in what logical order should the pipeline decrypt TLS, split frames, decode JSON, and run business logic?
10. When a client reads slowly, does `ServerBootstrap` automatically stop write queues from growing? What policies must the application add?

**Practice lab:** implement the server and client from the two complete examples. Add `channelActive`/`channelInactive` logging in the child handler to observe each connection's independent lifecycle; connect multiple clients concurrently; replace `LineBasedFrameDecoder` with `LengthFieldBasedFrameDecoder` and its matching length encoder; finally configure watermarks and observe `isWritable()` when a client fails to keep up reading.

## 14. Key Takeaways

`Bootstrap` configures creation of a single client/endpoint channel; `ServerBootstrap` configures a server channel along with how child channels are created; `ChannelInitializer` sets up the pipeline for each initialized channel. `EventLoopGroup` orchestrates asynchronous I/O, `ChannelPipeline` chains codecs/handlers, and `ChannelFuture` represents the status of connect, bind, or write operations. When using these three components, identify parent/child boundaries accurately, avoid sharing stateful handlers, manage group lifecycles, never block the event loop, and add framing, TLS, backpressure, and `ByteBuf` ownership according to real protocol needs.
