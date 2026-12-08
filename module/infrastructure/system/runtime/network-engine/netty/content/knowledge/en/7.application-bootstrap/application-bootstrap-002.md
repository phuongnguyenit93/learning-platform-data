# Configuring ServerBootstrap for Servers

`ServerBootstrap` is the starting point for building an **asynchronous TCP server with Netty**. It wires together the components required for a server to listen on a port, accept incoming connections, assign connections to an `EventLoop`, and initialize a `ChannelPipeline` to process data. When configured properly, the application does not have to write `Selector` loops directly or manually manage read/write threads for each socket.

This lesson belongs to the **Application Bootstrap** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. Its goal is to know **where to place configuration, which object each option affects**, and how a server operates cleanly from `bind` to `shutdown` alongside `Channel`, `EventLoop`, codecs, `ByteBuf`, backpressure, and TLS.

## 1. What Does ServerBootstrap Create and Organize?

A TCP server has two distinct Channel roles:

- **Listening/parent channel:** represents the listening server socket, such as `NioServerSocketChannel`. It receives notifications of incoming connections and performs `accept`.
- **Accepted/child channel:** represents **one** accepted TCP connection, typically `NioSocketChannel`. Each child has its own pipeline and connection state for reading/writing data.

Under the common boss/worker organization:

~~~text
                         ServerBootstrap
                               |
              .group(bossGroup, workerGroup)
                               |
                    Listening Channel
                  NioServerSocketChannel
                               |
                         boss EventLoop
                          accept()
                               |
                     +---------+---------+
                     |                   |
                 Child A              Child B       ...
                TCP Channel          TCP Channel
                     |                   |
                worker EventLoopGroup assigns
                     |                   |
                 EventLoop X         EventLoop Y
                     |                   |
                 pipeline A          pipeline B
                     |                   |
              decode → handler    decode → handler
                     |                   |
                    outbound response via Channel
~~~

The diagram illustrates roles, not a requirement that A and B use two different workers. **A single `EventLoop` manages multiple child `Channel`s**; by default, I/O callbacks on each child run on the EventLoop it is registered to. Therefore, handlers must run quickly and avoid blocking the I/O thread.

A common point of confusion: **`ServerBootstrap` primarily configures how the server and child channels are initialized; it is not an object representing a connection**. After `bind()`, the result is a `ChannelFuture` pointing to the **listening channel**. Each incoming client gets its own child channel.

## 2. Required and Optional Components

The four core parts to start an NIO TCP server are **`group(...)`, `channel(...)`, `childHandler(...)`, and `bind(...)`**. Other methods mainly tune behavior.

| Configuration Component | Effect | Notes |
| --- | --- | --- |
| `group(bossGroup, workerGroup)` | Boss handles accept; worker handles I/O on child channels | Both groups have independent lifecycles; they are usually shut down together |
| `channel(NioServerSocketChannel.class)` | Selects the listening channel class for NIO transport | Must be compatible with `EventLoopGroup` and the OS |
| `childHandler(ChannelInitializer<SocketChannel>)` | Initializes the pipeline for each child on new connection | Place codecs, auth, and business handlers here |
| `bind(address/port)` | Requests opening the listening port asynchronously | Returns `ChannelFuture`; must check for success or failure |
| `option(ChannelOption, value)` | Configures the **parent/listening channel** | For example `SO_BACKLOG` on the listening socket |
| `childOption(ChannelOption, value)` | Configures **each accepted child channel** | For example `TCP_NODELAY`, `SO_KEEPALIVE`, and write-buffer watermark |
| `handler(parentHandler)` | Handler for the **parent/listening channel** pipeline | Often used for logging/observing server lifecycle; does not process individual clients |
| `localAddress(...)` | Sets the default bind address for the bootstrap | Lets you call zero-arg `bind()` afterward; unnecessary if `bind(address)` specifies it |

Let's examine three easily confused groups via an example:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)          // parent
    .childOption(ChannelOption.TCP_NODELAY, true)   // child
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new BusinessHandler());
        }
    });

// bind() creates the listening channel; BusinessHandler sits on each child.
// Variables and classes omitted in this snippet are declared in a real server.
~~~

**`option(...)` differs from `childOption(...)`:** using `childOption(ChannelOption.SO_BACKLOG, ...)` targets the wrong object because backlog belongs to the listening socket. Similarly, placing `TCP_NODELAY` in `option(...)` does not configure all client connections; that is a TCP property of child sockets.

**`handler(...)` differs from `childHandler(...)`:** a handler set via `handler(...)` receives events from the listening channel; when you need to receive bytes from each client, use `childHandler(...)`.

## 3. Choosing EventLoopGroup and Transport

### Boss Group and Worker Group

A common setup:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

// bossGroup: 1 event-loop thread serving the listening channel.
// workerGroup: Netty chooses the default thread count per environment/config.
~~~

You can specify an explicit worker count with `new NioEventLoopGroup(n)` based on measurements. Thread counts should be based on workload and CPU resources, not directly on client count: 5,000 idle connections do not require 5,000 worker threads.

With the NIO transport, consistently pair **`NioEventLoopGroup`** and **`NioServerSocketChannel`**. If using native epoll/kqueue in a supported environment, you must select the **matching pair** of EventLoopGroup and ServerChannel class; do not arbitrarily mix an NIO group with an epoll channel. In cross-platform deployments, check transport availability before selecting.

### Why Not Block the EventLoop?

Boss must accept quickly. Workers handle reads/writes and pipeline execution across many connections. Placing blocking JDBC, `Thread.sleep()`, slow file reads, or `Future.sync()` inside `channelRead0()` allows one client to hold the worker thread and slow down all other clients.

The solution is to decode/validate quickly on the EventLoop, offload heavy work to a bounded executor or async API, and bring the response back to the channel upon completion. Choosing `EventLoopGroup` thread counts does not replace application-level concurrency and backpressure design.

## 4. Complete ServerBootstrap: A Line-Based Command Server

The example below creates a TCP server on **`127.0.0.1:9000`** with a minimal protocol: each UTF-8 command ends with `\n`. On receiving `PING`, the server replies `PONG\n`; for any other command, it replies `ERR:UNKNOWN_COMMAND\n`. Binding to loopback is chosen for local testing; real deployments must configure an appropriate listen address.

A pipeline sufficient to handle two common issues: TCP can split/coalesce bytes, and outbound `String` data must be encoded into bytes.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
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

public final class LineCommandServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 8 * 1024;

    private LineCommandServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)

                    // Options for the listening channel (parent).
                    .option(ChannelOption.SO_BACKLOG, 256)

                    // Options for each accepted TCP connection (child).
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))

                    // Dedicated pipeline per child Channel.
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ChannelPipeline p = ch.pipeline();

                            // TCP bytes -> one frame per line.
                            p.addLast("frame",
                                    new LineBasedFrameDecoder(MAX_LINE_BYTES));
                            p.addLast("textDecoder",
                                    new StringDecoder(StandardCharsets.UTF_8));

                            // Outbound: String -> UTF-8 bytes.
                            p.addLast("textEncoder",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            p.addLast("command", new CommandHandler());
                        }
                    });

            // Wait for bind on the main thread; never call sync() inside an EventLoop.
            ChannelFuture bound = bootstrap.bind("127.0.0.1", PORT).sync();
            Channel listeningChannel = bound.channel();

            System.out.println("Listening on 127.0.0.1:" + PORT);
            // Demo keeps the server alive until the listening channel closes.
            listeningChannel.closeFuture().sync();
        } finally {
            // Release event-loop threads even if bind fails.
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            String reply = "PING".equals(command)
                    ? "PONG\n"
                    : "ERR:UNKNOWN_COMMAND\n";

            ctx.writeAndFlush(reply).addListener(
                    (ChannelFutureListener) future -> {
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production requires contextual logging and proper error handling.
            ctx.close();
        }
    }
}
~~~

**How to run and observe:** use a TCP client program or network tool to connect to `127.0.0.1:9000` and send `PING\n`. The server replies `PONG\n`. Sending `PING\nNOPE\n` in a single write produces **two** separate responses. Do not expect one TCP `read` to equal one line; `LineBasedFrameDecoder` is what determines boundaries.

### Breaking Down Each Key Part

1. **`group(bossGroup, workerGroup)`:** boss monitors the listening channel, workers dispatch accepted connections. Different children can share the same worker thread.
2. **`channel(NioServerSocketChannel.class)`:** selects the listening channel class; Netty creates the appropriate child socket channel upon accept.
3. **`option(SO_BACKLOG, 256)`:** requests the pending connection queue size on the listening socket; **not a limit on total active connections**. The OS may adjust or cap the effective value.
4. **`childOption(TCP_NODELAY, true)`:** controls TCP Nagle's algorithm for each child. It does not replace framing and does not guarantee one `write` equals one `read`.
5. **`childOption(SO_KEEPALIVE, true)`:** enables OS-level TCP keepalive. Failure detection intervals depend on OS configuration; if application heartbeats/idle timeouts are needed, design them separately.
6. **`childOption(WRITE_BUFFER_WATER_MARK, ...)`:** configures low/high thresholds for child pending outbound bytes. When `isWritable()` changes state, the application must still control its own producers and queues.
7. **`childHandler(ChannelInitializer)`:** initializes handlers on each child channel. Here a fresh `CommandHandler` is created per connection; do not accidentally reuse a stateful handler across multiple clients.
8. **`LineBasedFrameDecoder`:** receives TCP bytes, accumulates up to `\n`/`\r\n`, splits each frame, and enforces a max size. `StringDecoder` receives only complete frames, avoiding splitting multi-byte UTF-8 characters.
9. **`StringEncoder`:** converts response strings into `ByteBuf` on outbound. Because the business handler calls `ctx.writeAndFlush(reply)`, outbound travels backward through outbound handlers placed **before** it in the pipeline.
10. **`bind().sync()`:** waits for bind completion on the example program's **main thread**. Inside EventLoop handlers, use listeners/callbacks instead of blocking with `sync()`.
11. **`closeFuture().sync()` and `shutdownGracefully()`:** keep the demo alive until the listening channel closes, then release groups. When building active shutdown, the application must call `listeningChannel.close()` and coordinate draining child connections per business requirements.

## 5. `option`, `childOption`, and Easily Misunderstood Options

| Setting | Target Object | Purpose / Notes |
| --- | --- | --- |
| `SO_BACKLOG` | Listening channel, via `option` | Hints length of pending accept queue; OS-dependent |
| `SO_REUSEADDR` | Typically listening channel, via `option` | Controls certain socket address reuse rules; semantics vary by OS |
| `TCP_NODELAY` | Child TCP socket, via `childOption` | Controls Nagle; choose based on small-packet/latency characteristics |
| `SO_KEEPALIVE` | Child TCP socket, via `childOption` | Enables kernel keepalive mechanism; does not replace application heartbeat |
| `SO_RCVBUF` / `SO_SNDBUF` | Child socket, via `childOption` if needed | Hints socket buffer sizes; OS may adjust |
| `AUTO_READ` | Child channel, via `childOption` | When false, application is responsible for triggering reads when ready |
| `WRITE_BUFFER_WATER_MARK` | Child channel, via `childOption` | Thresholds controlling writable state of pending writes; does not cap business queues |
| `ALLOW_HALF_CLOSURE` | Child socket, via `childOption` when protocol requires | Keeps the write side open after the peer closes its send side |

**Do not configure every option simply because it exists.** Some socket options depend on transport or OS. Measure actual behavior and handle warnings if an option is unsupported. For instance, changing `SO_RCVBUF` does not fix an EventLoop blocked by synchronous queries.

`AUTO_READ=false` can be used for inbound backpressure, but disabling it without logic to call `read()` or re-enable it stops the channel from automatically receiving new data. For basic servers, the default auto-read is usually sufficient.

### `SO_BACKLOG` Is Not a Connection Limit

The backlog value only relates to waiting for accept at the listening socket. It does not answer questions like: "How many child channels may exist at most?", "How many connections can one user open?", or "How many requests are queued for processing?". Those limits must be designed separately in the application or system layer using connection counters, admission control, rate limits, and quotas.

## 6. `handler` or `childHandler`? Placing Pipelines at the Right Level

If you need to observe the parent channel, you can add an auxiliary handler:

~~~java
// The bootstrap variable is created during server initialization.
bootstrap.handler(new LoggingHandler(LogLevel.INFO));
~~~

This illustration requires importing `io.netty.handler.logging.LoggingHandler` and `LogLevel`. A handler added via `handler` belongs to the **listening channel** and must not be used to parse individual TCP requests. To log/parse each child, add `LoggingHandler` or codecs inside `childHandler(new ChannelInitializer<SocketChannel>() {...})`.

For handlers with **per-connection state** (e.g., login attempts, request accumulation, authentication state), create a **new instance per child**. Only reuse a handler across channels when it is genuinely thread-safe, satisfies the `@ChannelHandler.Sharable` contract, and holds no per-channel state that causes races.

~~~text
Parent listening Channel:
  pipeline: [parent logging / accept-related handling]

Child A:
  pipeline: [frame decoder A] -> [auth A] -> [business A]

Child B:
  pipeline: [frame decoder B] -> [auth B] -> [business B]
~~~

In particular, `ByteToMessageDecoder` and frame decoders that accumulate received state **must not be casually shared** across channels. Each connection may receive an incomplete frame independently.

## 7. Bind Is Asynchronous: Knowing When the Server Is Ready

`ServerBootstrap.bind(...)` returns a `ChannelFuture`. If bind fails due to an occupied port, non-existent address, insufficient permissions, or bad transport config, the application must not proceed to advertise that the server is ready.

There are two common patterns:

**Waiting on the startup thread:**

~~~java
// Only use sync() on the startup thread, never inside an EventLoop callback.
ChannelFuture bindFuture = bootstrap.bind(port).sync();
Channel listening = bindFuture.channel();
// Here bind has succeeded, or sync() threw an exception.
~~~

**Reacting with an asynchronous listener:**

~~~java
bootstrap.bind(port).addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        System.out.println("Server bound: "
                + future.channel().localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
        // The application must trigger startup cleanup/failure handling.
    }
});
~~~

The second snippet only illustrates observing the outcome; real code must tie startup failure to the application lifecycle and shut down groups according to resource ownership. A listener does not make the server ready before `future.isSuccess()` is confirmed.

**Distinguish bind from accept:** a successful bind means the listening channel is open and listening; it does **not** prove any client has connected, TLS handshakes succeed, authentication is working, or downstream business services are ready. Production health/readiness checks must evaluate those additional application conditions.

## 8. Lifecycle Handling and Graceful Shutdown

Netty lets you shut down an EventLoopGroup asynchronously via `shutdownGracefully()`. However, "graceful" at the thread-pool layer **does not automatically mean** all application requests have finished processing.

A TCP server shutdown procedure typically includes:

1. **Stop accepting new connections:** close the listening channel with `close()` and monitor its future.
2. **Stop/shed new traffic:** signal shutdown to the application, stop accepting new requests, or send protocol-level session-close notices if needed.
3. **Finish in-flight requests:** let active tasks complete within a deadline; close or cancel tasks exceeding the deadline.
4. **Close child channels:** track open channels, e.g., with a `ChannelGroup` if the application needs to track and close them in bulk.
5. **Stop boss/worker groups:** call `shutdownGracefully()` and await completion on a shutdown-coordination thread, avoiding blocking an EventLoop.

~~~text
Startup                                 Shutdown
  |
  +-- create boss/worker                 close(parent)
  +-- configure bootstrap                     |
  +-- bind() succeeds                    stop accepting
  +-- accept child Channels                   |
  +-- process I/O                        drain/close children
                                              |
                                       shutdownGracefully()
                                              |
                                       release threads
~~~

The lifecycle example in Section 4 uses `try/finally` so groups are released even when bind fails. However, if a program runs as a managed background service, you need dedicated signal/stop hooks and readiness state; you cannot rely solely on `closeFuture().sync()` to shut down the server cleanly.

### Closing a Child Channel Differs from Closing the Parent

When a child client disconnects, Netty closes that **child Channel** and fires `channelInactive()` into that connection's pipeline; the server can still accept other clients. When closing the parent listening channel, new accepts stop, but **existing child channels do not necessarily close immediately**. Thus, you need a strategy to track and clean up child connections during shutdown.

If a protocol needs TCP half-closure (`shutdownOutput()`) to finish sending requests while still reading responses, configure `ALLOW_HALF_CLOSURE` and appropriate EOF handling events. `Channel.close()` is an application-side Channel close action; do not treat a `channelReadComplete()` read event as EOF.

## 9. Extending Configuration: TLS, Resource Limits, and Backpressure

### TLS: Initializing in the Child Pipeline

In TLS-enabled applications, `SslHandler` must appear **before frame decoders** on the inbound path so bytes are decrypted by TLS before entering protocol decoders. Concept:

~~~java
// sslContext is preconfigured from the server's valid certificate/key.
protected void initChannel(SocketChannel ch) {
    ChannelPipeline p = ch.pipeline();
    p.addLast("tls", sslContext.newHandler(ch.alloc()));
    p.addLast("frame", new LineBasedFrameDecoder(8192));
    p.addLast("text", new StringDecoder(StandardCharsets.UTF_8));
    p.addLast("business", new ApplicationHandler());
}
~~~

`sslContext` and `ApplicationHandler` are components prepared by the application; this snippet **only illustrates handler placement**, not a complete program. When client/server use TLS, you must configure keys/trust, track handshake results, enforce authentication/authorization, and disallow requests that fail security checks from reaching business logic. With TLS, if returning strings, the pipeline still needs an outbound encoder matching the message type.

### Backpressure: Watermark Configuration Is Step One

`WRITE_BUFFER_WATER_MARK` lets Netty mark a child channel non-writable when pending outbound bytes hit the high threshold, and writable again once they drop below the low threshold. The application must **react** to `channelWritabilityChanged()`, such as pausing a business producer or throttling new requests:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canWriteMore = ctx.channel().isWritable();

    // The following method is application-defined.
    adjustUpstreamProducer(ctx.channel(), canWriteMore);

    super.channelWritabilityChanged(ctx);
}
~~~

This is an example handler; `adjustUpstreamProducer(...)` is not implemented here. Changing watermarks **does not** automatically stop a Kafka consumer queue, database stream, or application executor from growing unboundedly.

### Other Limits to Consider

- **Frame limit:** `LineBasedFrameDecoder(8192)` prevents accumulating an overly large line. Binary protocols should use bounded frame decoders with properly configured length fields.
- **Connection/handshake limit:** `SO_BACKLOG` is not a quota; account for connection limits, accept rate, TLS/auth timeouts, and in-flight request limits.
- **Idle:** `IdleStateHandler` can emit idle events, but the application itself must decide whether to send a heartbeat or close.
- **Buffer ownership:** `SimpleChannelInboundHandler<String>` already operates at the string layer. With `SimpleChannelInboundHandler<ByteBuf>`, Netty releases the inbound message after the callback by default; when passing buffers to async tasks, balance `retain()/release()`.
- **Do not block the EventLoop:** TLS, codecs, and writes all consume EventLoop time; do not run heavy synchronous tasks or call `sync()` inside callbacks.

## 10. Testing the Pipeline Configured by `childHandler`

`EmbeddedChannel` tests a handler chain in memory **without binding a port**. You can construct a pipeline matching the server's `childHandler` and feed chunked data to inspect results.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LineCommandServerTest {

    @Test
    void nhanMotDongBiChiaVaHaiDongLienTiep() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new LineCommandServer.CommandHandler());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // No delimiter yet.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nOTHER\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("PONG\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("ERR:UNKNOWN_COMMAND\n",
                        second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies **framing, pipeline ordering, and business responses**, not `ServerBootstrap.bind`, socket options, boss/worker dispatch, TLS, or real network I/O. For those, add **integration tests** using a real Netty server/client pair, checking bind failure when a port is occupied, multiple concurrent clients, shutdown with active connections, TLS handshake, and backpressure flows.

`EmbeddedChannel.readOutbound()` transfers ownership of the `ByteBuf` to the test; you must release it after asserting. If a test fails mid-way, ensure no unreleased buffers remain; `finishAndReleaseAll()` cleans up remaining messages in the EmbeddedChannel.

## 11. Common Configuration Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Server bind fails | Port already in use, invalid bind address, permissions, or wrong transport | Inspect `ChannelFuture.cause()`, address, port, and OS settings |
| Client connects but handler never sees traffic | Used `handler` on parent only; missing `childHandler` or wrong child pipeline | Put business handlers in `childHandler(ChannelInitializer)` |
| `TCP_NODELAY` enabled but data arrives split/coalesced | Misunderstanding TCP stream boundaries | Use frame decoders and protocol contracts |
| Cannot send response strings | Missing outbound `StringEncoder` or handler misplaced | Place encoder before business handler when calling `ctx.writeAndFlush` |
| Handler receives garbled decoded data | Wrong codec order, charset, or framing | Place framing before text decoder and test split byte chunks |
| One slow client slows down others | Handler blocks worker EventLoop | Offload blocking DB/CPU work; bound queues and track latency |
| Memory grows when peer reads slowly | Outbound buffer/app queue lacks backpressure policy | Monitor `isWritable()` and pause producer when needed |
| `ByteBuf` leak | Ownership/ref counting mishandled | Follow release contracts, test decoders, and enable leak detection |
| Server stops but process does not exit | EventLoopGroup or application resources not shut down | Ensure `shutdownGracefully()` runs on both success and failure paths |
| `SO_KEEPALIVE` enabled but hung app not detected promptly | Kernel keepalive is not an application heartbeat | Add idle/heartbeat handling with appropriate timeouts |

## 12. Design Scenario and Self-Check Questions

**Scenario:** A Netty server for 8,000 IoT devices transmitting binary frames. Each frame has a 4-byte length prefix; it needs TLS authentication, returns an ACK after data is durably written to storage, and must tolerate slow-reading clients.

A viable configuration starts with `ServerBootstrap` using a boss group for accepting connections, a worker group for reads/writes, `NioServerSocketChannel` or compatible transport, measured backlog, and appropriate `childOption`s. In `childHandler`, the pipeline includes `SslHandler`, `LengthFieldBasedFrameDecoder` (with frame limit), codecs, auth, and business handler. The application offloads storage writes off the EventLoop, sends the ACK only after storage confirms per contract, caps in-flight requests, and pauses producers when a child becomes unwritable. Shutdown stops accepting, drains work, and closes children before releasing groups.

**Self-check:**

1. *Does `childOption(TCP_NODELAY, true)` apply to the listening channel?* No. It configures accepted **child TCP channels**.
2. *Does `handler(new MyBusinessHandler())` ensure every client passes through the business handler?* No. For a TCP server, per-client business handlers must go in **`childHandler`**.
3. *Does a successful `bind().sync()` mean users are logged in or TLS handshakes are complete?* No. It only confirms the listening channel's bind operation succeeded.
4. *Must each child channel own a dedicated thread?* No. Multiple children can share a single worker EventLoop.
5. *Does `SO_BACKLOG = 256` cap active clients at 256?* No. It relates to the queue of connections waiting to be accepted, not an active-connection quota.
6. *Does enabling watermarks automatically stop every producer generating responses?* No. The application must implement the backpressure policy.
7. *Can you await `bind().sync()` inside `channelRead0()`?* No. Waiting/blocking on an EventLoop can stall all channels belonging to that EventLoop.

**Remember:** When configuring `ServerBootstrap`, place **groups, channel, parent options, child options, and child pipeline** in the right spots; mark the server ready only after `bind` succeeds; and manage the lifecycle and shutdown of EventLoopGroups. Netty provides the asynchronous foundation; the application remains responsible for protocol design, security, resource limits, business logic, and observability.
