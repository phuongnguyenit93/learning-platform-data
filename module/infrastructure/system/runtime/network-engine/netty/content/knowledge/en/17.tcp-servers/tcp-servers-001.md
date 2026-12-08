# Building a Minimal TCP Server from Bind to Shutdown

> **Chapter:** TCP server  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; manage ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoid blocking the EventLoop.

A minimal Netty TCP server needs to execute a complete lifecycle: **create EventLoopGroups → configure ServerBootstrap → bind an address → accept connections → install a pipeline for each client → process data asynchronously → close the server and clients → shut down the EventLoopGroups**.

The hard part does not lie in a single `bind()` call. What matters is understanding the two different EventLoop groups, knowing which options apply to the listening socket and which apply to each client's socket, keeping the main thread waiting on the right Future, and closing resources in the proper order. If you skip the shutdown step or invoke blocking operations on an EventLoop, a small server can hang, leak threads, or stop accepting new requests.

This lesson builds a TCP echo server using Netty 4.2 NIO, walking from initialization to shutdown, and then explains each step, bind errors, child Channel lifecycle, testing, and the decisions needed before putting a server into operation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `ServerBootstrap`, the listening `Channel`, and the child `Channel` created for each TCP connection.
2. Explain the roles of the boss group and worker group.
3. Configure `NioServerSocketChannel`, parent options, child options, and `ChannelInitializer`.
4. Understand that `bind()` is an asynchronous operation and use `ChannelFuture` properly.
5. Build a pipeline with framing, decoder, encoder, and business handler.
6. Track `closeFuture()` and distinguish closing the listener from closing client connections.
7. Design idempotent shutdown, close child channels, and call `shutdownGracefully()`.
8. Avoid calling `sync()`, `await()`, or blocking I/O on the EventLoop.
9. Test handler logic with `EmbeddedChannel` and verify bind/accept with an integration test.
10. Identify the limitations of an echo server and the parts that must be added for production.

## 2. TCP Server Architecture in Netty

`ServerBootstrap` creates and configures a listening Channel. The listening Channel binds to an address/port and waits for new TCP connections. When accepting a connection, Netty creates a **child Channel** to exchange data with that client.

~~~mermaid
flowchart TB
    C1["TCP client A"] --> L["Listening Channel<br/>NioServerSocketChannel"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> B["Boss EventLoopGroup<br/>accept connections"]
    B --> W["Worker EventLoopGroup"]
    W --> A["Child Channel A<br/>pipeline A"]
    W --> D["Child Channel B<br/>pipeline B"]
    W --> E["Child Channel C<br/>pipeline C"]
    A --> H1["Decoder → Handler → Encoder"]
    D --> H2["Decoder → Handler → Encoder"]
    E --> H3["Decoder → Handler → Encoder"]
~~~

Two types of Channel to distinguish:

| Component | Function | Example |
| --- | --- | --- |
| Parent/listening Channel | Binds the server address and accepts connections. | `NioServerSocketChannel` |
| Child/client Channel | Reads and writes data for an accepted connection. | `NioSocketChannel` |
| Boss EventLoop | Monitors accept events of the listening Channel. | One or more event loops as configured. |
| Worker EventLoop | Handles read/write events for child Channels. | A group of EventLoops shared across many child Channels. |

**Do not create one worker thread per client.** One EventLoop can serve many Channels; Netty distributes Channels across the EventLoops in the group. Each Channel is typically bound to one EventLoop for its lifetime to process I/O and callbacks in proper order.

## 3. Boss Group and Worker Group

In the TCP server model:

- **Boss group** receives accept events from the listening socket.
- **Worker group** handles I/O on child sockets after a connection is accepted.

The boss group usually has fewer threads than the worker group because accepting is typically lightweight. The worker group serves many connections and bears the load of reads/writes, codecs, and handler callbacks. The default thread count depends on configuration and version; do not assume each group always has one thread or always equals the CPU count.

With Netty 4.2 NIO, the example uses `MultiThreadIoEventLoopGroup` and `NioIoHandler.newFactory()`:

~~~java
EventLoopGroup bossGroup = new MultiThreadIoEventLoopGroup(
    1, NioIoHandler.newFactory());

EventLoopGroup workerGroup = new MultiThreadIoEventLoopGroup(
    NioIoHandler.newFactory());
~~~

These are **long-lived EventLoop groups for the lifetime of the server**. Do not create them inside every `channelRead`, every request, or every client connection. Creating new groups repeatedly can cause threads, selectors, and native resources to grow uncontrollably.

### If Using Netty 4.1

Netty 4.1 typically uses transport-specific APIs such as `NioEventLoopGroup`. Examples in this lesson use Netty 4.2 NIO APIs as the baseline; when a project runs 4.1, use the constructors and APIs matching your locked dependency version, and do not mix classes from two API generations in the same project.

## 4. ServerBootstrap: Where the Server Is Declared

`ServerBootstrap` is the server configuration builder. Important components:

| API | Role |
| --- | --- |
| `group(bossGroup, workerGroup)` | Attaches the accept and child I/O groups. |
| `channel(NioServerSocketChannel.class)` | Selects the listening Channel type. |
| `option(...)` | Configures options for the parent/listening Channel. |
| `childOption(...)` | Configures options for each child Channel after accept. |
| `handler(...)` | Installs handlers on the parent Channel if needed. |
| `childHandler(...)` | Installs the pipeline for each child Channel. |
| `bind(address)` | Starts binding and returns a `ChannelFuture`. |

Example:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new EchoHandler());
        }
    });
~~~

`SO_BACKLOG` is an option of the listening socket, controlling the accept queue hint/limit according to OS semantics. `TCP_NODELAY` and `SO_KEEPALIVE` are typically configured for client-connected sockets, hence using `childOption`. The actual backlog value is also subject to OS limits; setting 128 does not mean the server is guaranteed to hold exactly 128 pending connections awaiting accept in every environment.

## 5. Parent Options and Child Options

Confusing `option` with `childOption` is a common configuration mistake:

| Option | Usually placed on | Meaning |
| --- | --- | --- |
| `SO_BACKLOG` | `.option(...)` | OS-managed accept backlog size. |
| `SO_REUSEADDR` | Parent socket (depends on OS/deployment) | Affects the ability to rebind an address in certain socket states. |
| `SO_RCVBUF` | Parent or child depending on which socket needs configuration | Socket receive buffer size. |
| `SO_SNDBUF` | Parent or child depending on which socket needs configuration | Socket send buffer size. |
| `TCP_NODELAY` | `.childOption(...)` | Disables Nagle on each TCP connection. |
| `SO_KEEPALIVE` | `.childOption(...)` | Enables OS-level TCP keepalive. |
| `AUTO_READ` | Usually child | Controls automatic read requests; can be used for backpressure if carefully managed. |
| `ALLOCATOR` | Parent/child as needed | Selects `ByteBufAllocator` for the corresponding Channel. |
| `WRITE_BUFFER_WATER_MARK` | Usually child | Thresholds reporting whether a Channel is writable/unwritable based on pending outbound bytes. |

Options may depend on the transport and operating system. Not every option takes effect on every Channel type; check the Javadoc of `ChannelOption` and the transport in use.

`TCP_NODELAY=true` disables Nagle's algorithm to send small chunks of data without waiting to coalesce them under that mechanism; this can reduce latency but increase packet count. `SO_KEEPALIVE=true` enables OS-implemented TCP keepalive; probe intervals and detection thresholds are usually OS-configured, so it **does not replace application-level protocol heartbeats/timeouts**.

## 6. ChannelInitializer and Per-Client Pipeline

`childHandler(new ChannelInitializer<SocketChannel>() { ... })` is invoked when a child Channel is created. This is where handlers **specific to each connection** are installed.

A text protocol pipeline typically looks like:

~~~text
Inbound:
socket → LineBasedFrameDecoder → StringDecoder → EchoHandler

Outbound:
EchoHandler → StringEncoder → socket
~~~

TCP is a byte stream. A single `channelRead` may contain half a line or multiple lines; therefore, the example uses `LineBasedFrameDecoder` to split frames before converting bytes to String. `StringEncoder` only encodes String to bytes; it does not automatically append a newline, so the handler must explicitly write `\n` when responding.

`ChannelInitializer` is a special handler that completes initialization and is removed from the pipeline after setup. Do not create a single shared `LineBasedFrameDecoder` instance for all Channels: the decoder accumulates bytes and holds per-connection state. Each child Channel needs its own decoder.

`LineBasedFrameDecoder` accepts LF and CRLF; with default configuration, the delimiter is stripped from the frame. The echo handler in this lesson appends LF to the response, so responses are normalized to LF even if the client sends CRLF. If the protocol strictly requires CRLF, configure the delimiter/validation accordingly rather than using a lenient line decoder.

## 7. TCP Echo Handler

A minimal handler receives a line, then sends back the same content with LF:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoHandler extends SimpleChannelInboundHandler<String> {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Client connected: " + ctx.channel().remoteAddress());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        ctx.writeAndFlush(line + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.println("Client disconnected: " + ctx.channel().remoteAddress());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Client pipeline error: " + cause);
        ctx.close();
    }
}
~~~

This handler does not retain a `ByteBuf`: `StringDecoder` has already converted the frame into a String, so `channelRead0` only works with Java objects. `SimpleChannelInboundHandler` manages received inbound messages via the base class auto-release mechanism; if a handler receives a `ByteBuf` and wants to keep it beyond the callback, it must copy/retain according to the ownership contract.

`System.out.println` in the example is suitable for demos. For high-load servers, use an asynchronous logger or appropriate metrics, avoiding excessive synchronous logging inside the EventLoop.

## 8. Complete Program: Bind, Serve, Close, and Shutdown

The example below uses **Java 17 and Netty 4.2 NIO**. It:

- Creates boss and worker groups.
- Configures `ServerBootstrap`.
- Binds the wildcard address `0.0.0.0:8080`.
- Tracks the listener and child Channels.
- Waits for the listener to close on the main thread.
- Closes the listener, closes child Channels, and shuts down the worker/boss groups.
- Uses `AtomicBoolean` so shutdown can be called repeatedly without executing cleanup twice.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MinimalTcpServer implements AutoCloseable {
    private final EventLoopGroup bossGroup =
        new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
    private final EventLoopGroup workerGroup =
        new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

    // Tracks accepted client sockets; the listener is kept separate.
    private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
    private final AtomicBoolean stopping = new AtomicBoolean();
    private volatile Channel serverChannel;

    public synchronized void start(InetSocketAddress address)
            throws InterruptedException {
        if (stopping.get()) {
            throw new IllegalStateException("Server already shut down");
        }
        if (serverChannel != null) {
            throw new IllegalStateException("Server already bound");
        }

        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    childChannels.add(ch);
                    ch.pipeline()
                        .addLast("frameDecoder",
                            new LineBasedFrameDecoder(8192))
                        .addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8))
                        .addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8))
                        .addLast("echo", new EchoHandler());
                }
            });

        // bind() returns ChannelFuture; sync() waits on the thread calling start().
        ChannelFuture bindFuture = bootstrap.bind(address).sync();
        serverChannel = bindFuture.channel();
    }

    public void awaitClose() throws InterruptedException {
        Channel listener = serverChannel;
        if (listener == null) {
            throw new IllegalStateException("Server not bound");
        }
        listener.closeFuture().sync();
    }

    @Override
    public synchronized void close() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // 1. Stop accepting new connections.
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close().syncUninterruptibly();
        }

        // 2. Close accepted connections.
        childChannels.close().awaitUninterruptibly();

        // 3. Stop EventLoops after Channels have closed.
        workerGroup.shutdownGracefully().syncUninterruptibly();
        bossGroup.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) {
        MinimalTcpServer server = new MinimalTcpServer();
        Thread shutdownHook = new Thread(server::close, "tcp-server-shutdown");
        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try {
            server.start(new InetSocketAddress("0.0.0.0", 8080));
            System.out.println("TCP echo server listening on 0.0.0.0:8080");
            server.awaitClose();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            server.close();
            try {
                Runtime.getRuntime().removeShutdownHook(shutdownHook);
            } catch (IllegalStateException shuttingDown) {
                // JVM has already started shutting down and the hook is running.
            }
        }
    }
}
~~~

`EchoHandler` is the class from the previous section and resides in the same package as the server. The code can be placed in a Maven/Gradle project with compatible Netty 4.2 artifacts; do not mix Netty 4.1 and 4.2 NIO APIs.

### Why Use ChannelGroup?

Closing the listening Channel only stops accepting new connections. Already-accepted child Channels are independent sockets; they may still be reading/writing. `ChannelGroup` holds child Channels so shutdown can close them before stopping the worker group.

If the application wants to **drain** requests rather than closing immediately, replace `childChannels.close()` with a dedicated policy: stop accepting new requests, wait for pending requests to complete up to a deadline, then close the remaining children. The current example chooses simple shutdown: closing existing connections.

## 9. Step-by-Step Startup Explanation

### Step 1 — Create EventLoopGroups

`bossGroup` receives accept events; `workerGroup` handles child I/O. Both groups have a lifetime as long as the server, not the lifetime of a request.

### Step 2 — Configure Bootstrap

`group`, `channel`, `option`, `childOption`, and `childHandler` determine how the server creates the listener and child Channels. You can additionally configure the allocator, receive buffers, write watermarks, and child `AUTO_READ` when specific requirements arise.

### Step 3 — Bind

`bootstrap.bind(address)` starts opening/binding the server socket and returns a `ChannelFuture`. This operation is asynchronous; calling `.sync()` waits for the Future to complete. If binding succeeds, retrieve the listening Channel via `bindFuture.channel()`.

### Step 4 — Await Close

`serverChannel.closeFuture()` completes when the listening Channel closes. The main thread waits on this Future so the process keeps running while the EventLoops handle I/O. Only wait on main/lifecycle threads; never wait inside `channelRead`, `channelActive`, or EventLoop callbacks.

### Step 5 — Shutdown

When close is requested:

1. Close the listening Channel to stop accepting.
2. Close the tracked child Channels.
3. Call `shutdownGracefully()` on the worker group.
4. Call `shutdownGracefully()` on the boss group.
5. Wait on the shutdown Futures on the lifecycle thread if you need to guarantee the process has finished cleanup.

## 10. Bind Is Asynchronous: Understanding ChannelFuture

`bind()` does not immediately return a ready `Channel`; it returns a `ChannelFuture`. There are three common approaches:

~~~java
// Approach A: wait for bind to complete on the main/lifecycle thread.
ChannelFuture bind = bootstrap.bind(address).sync();
Channel serverChannel = bind.channel();

// Approach B: callback when bind completes.
bootstrap.bind(address).addListener(future -> {
    if (future.isSuccess()) {
        Channel channel = ((ChannelFuture) future).channel();
        System.out.println("Bound: " + channel.localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
    }
});

// Approach C: keep the future to manage lifecycle in another service.
ChannelFuture bindFuture = bootstrap.bind(address);
~~~

Choose an approach that fits your application's lifecycle. Approach A is easy to follow for small server programs. Approach B is useful during asynchronous service startup. Approach C only makes sense when another component genuinely manages bind state and cleanup.

**Do not call `.sync()` inside an EventLoop.** If a listener runs on an EventLoop and waits for an operation that requires that same EventLoop to complete, the system can deadlock or throw `BlockingOperationException`.

### Bind Failures

Bind can fail because:

- The port is already used by another process.
- Insufficient permissions to bind a privileged port on the OS.
- The IP address does not exist on the host.
- Socket or system resources cannot be allocated.
- Incompatible transport/Channel configuration.

When bind fails, `sync()` throws an error and `finally` must still shut down the created groups. In a startup framework, only mark the service **READY** after the bind Future succeeds; do not report a successful health check beforehand.

## 11. Binding Address and Port

| Address | Meaning |
| --- | --- |
| `127.0.0.1:8080` | Accepts IPv4 loopback connections on the host only. |
| `0.0.0.0:8080` | Listens on suitable IPv4 interfaces. |
| `localhost:8080` | Depends on host name resolution and loopback configuration. |
| `new InetSocketAddress(0)` | Asks the OS to pick an ephemeral free port; read the actual port from `serverChannel.localAddress()`. |
| A specific interface address | Binds only that interface/address if owned by the host. |

In container/cloud environments, binding `0.0.0.0` is often necessary so the service can be reached via network namespaces or port mapping. On a laptop for local testing only, binding `127.0.0.1` reduces exposure. Firewalls, security groups, and port mappings remain separate configuration layers.

If binding port `0`, do not hardcode-print the configured port; retrieve the actual address:

~~~java
InetSocketAddress actual =
    (InetSocketAddress) serverChannel.localAddress();
System.out.println("Listening port = " + actual.getPort());
~~~

## 12. Listening Channel and Child Channels Have Separate Lifecycles

Closing the listener does not mean all client connections are closed:

~~~text
ServerChannel.close()
       |
       +--> stops accepting new connections
       |
       +--> child Channel A may remain open
       +--> child Channel B may remain open
       +--> child Channel C may remain open

Child ChannelGroup.close()
       |
       +--> closes accepted connections
       |
       +--> worker EventLoopGroup can shut down afterward
~~~

Without tracking child Channels, an application can hardly tell how many connections remain and cannot perform controlled shutdown/draining. `ChannelGroup` can also be used to broadcast, collect stats, or close all connections under a common policy.

Do not put the listening Channel into the child group if lifecycle code needs to distinguish the two types. The listener closes first; the child group closes afterward.

## 13. Graceful Shutdown and Shutdown Hook

`shutdownGracefully()` asks the EventLoopGroup to stop accepting new work, handle tasks according to shutdown policy, and terminate threads. It returns a Future; calling `syncUninterruptibly()` on the lifecycle thread waits for shutdown to complete.

**Order matters:**

| Order | Action | Goal |
| ---: | --- | --- |
| 1 | Mark server as stopping | Prevent repeated start/close or accepting new requests per policy. |
| 2 | Close listening Channel | Stop accepting new connections. |
| 3 | Drain or close child Channels | Finish/close existing connections. |
| 4 | Shut down worker group | Stop EventLoops handling child I/O. |
| 5 | Shut down boss group | Stop accept EventLoops. |
| 6 | Wait for shutdown Futures | Ensure threads have terminated before the process/service reports stopped. |

Example using a shutdown hook:

~~~java
Thread hook = new Thread(server::close, "tcp-server-shutdown");
Runtime.getRuntime().addShutdownHook(hook);
~~~

A shutdown hook runs on its own JVM thread. Do not perform blocking operations inside an EventLoop; the shutdown hook/main thread is the proper place to await close/shutdown Futures. Cleanup needs to be idempotent because `close()` can be called from both the shutdown hook and `finally`.

**Operational note:** a shutdown hook does not replace orchestrator mechanisms. In Kubernetes or a service manager, you must configure a grace period long enough for draining/closing; if the process is forcibly killed before the deadline, asynchronous cleanup may not finish.

## 14. Do Not Block the EventLoop

An EventLoop serves multiple Channels. A handler that blocks for 2 seconds can delay reads/writes and callbacks for every Channel assigned to that EventLoop.

Do not do this:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ChannelFuture future = ctx.writeAndFlush(msg);
    future.sync(); // WRONG: blocking wait inside the EventLoop.
}
~~~

Replace with a listener:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg).addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
~~~

If processing requires JDBC, blocking filesystem access, blocking HTTP client calls, or heavy computation, offload to a bounded executor. When the worker finishes, dispatch the result back to the EventLoop using `ctx.executor().execute(...)` and check that the Channel is still active before writing.

**Do not use an unbounded cached thread pool** for every request. A peer could send many requests and cause worker count/memory to grow without bound; use bounded queues, admission control, and backpressure.

## 15. Backpressure and Common Options

TCP has transport-level flow control, yet applications can still create unbounded queues. When a client reads slowly, outbound pending bytes grow and the Channel can become unwritable.

Useful options/APIs:

| Option / API | Meaning |
| --- | --- |
| `WRITE_BUFFER_WATER_MARK` | Low/high watermark thresholds for pending outbound bytes. |
| `channel.isWritable()` | Indicates whether the Channel is writable according to the watermarks. |
| `channelWritabilityChanged()` | Callback when writable state changes. |
| `AUTO_READ` | Toggles automatic read requests; requires careful management to re-enable at the right time. |
| `SO_RCVBUF` | OS-level socket receive buffer. |
| `SO_SNDBUF` | OS-level socket send buffer. |

Example reacting when a Channel becomes unwritable:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

`pauseProducerFor` and `resumeProducerFor` are application logic. They must operate per Channel, be thread-safe, and have bounded queues. Do not use `isWritable()` as proof that the next write will definitely succeed; state can change immediately after checking.

## 16. Testing Handlers with EmbeddedChannel

`EmbeddedChannel` tests pipelines and handlers without opening a TCP socket. Example testing the echo handler:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class EchoHandlerTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new EchoHandler()
        );

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));
            channel.flushOutbound();

            Object outbound = channel.readOutbound();
            if (!(outbound instanceof io.netty.buffer.ByteBuf)) {
                throw new AssertionError("Outbound must be ByteBuf");
            }
            io.netty.buffer.ByteBuf bytes =
                (io.netty.buffer.ByteBuf) outbound;
            try {
                String actual = bytes.toString(StandardCharsets.UTF_8);
                if (!"PING\n".equals(actual)) {
                    throw new AssertionError("Wrong echo: " + actual);
                }
            } finally {
                bytes.release(); // Test took ownership from the outbound queue.
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Echo handler: PASS");
    }
}
~~~

This test verifies that the pipeline splits lines, decodes String, the handler produces the echo, and the encoder emits a ByteBuf. It does not verify bind, accept, firewalls, or OS socket options.

### Integration Test for Real Bind and Connections

An end-to-end smoke test should:

1. Start the server on port `0`.
2. Retrieve the actual port from `serverChannel.localAddress()`.
3. Create a Netty client `Bootstrap` with `NioSocketChannel`.
4. Connect, send a line with LF, and read the response.
5. Close the client and verify the child Channel becomes inactive.
6. Close the listener and server, and verify `closeFuture()`/shutdown Futures complete.

Integration tests should have explicit timeouts to avoid hanging builds if bind or connect fails.

## 17. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `Address already in use` | Port is already bound by another process. | Use another port or identify the process holding the port. |
| Server reports started but clients cannot connect | Bound wrong interface, firewall, container port mapping, or server not READY yet. | Check `localAddress`, interface, firewall, and startup Future. |
| Client sends one line but handler receives multiple fragments | TCP stream does not preserve message boundaries. | Install a frame decoder before the business handler. |
| Multiple lines in one read but only one processed | Handler assumes one `channelRead` = one message. | Use a decoder that supports emitting multiple frames from one input. |
| `SO_BACKLOG` does not behave as expected | OS has its own limits; backlog is only a socket parameter. | Check kernel settings and load-test accept bursts. |
| `TCP_NODELAY` set via `.option()` but client sockets do not receive it | Placed on parent option by mistake. | Use `.childOption(ChannelOption.TCP_NODELAY, true)`. |
| Process does not exit after server closes | EventLoopGroup or worker threads still alive. | Close Channels and shut down all service-owned groups/executors. |
| Only listener closed while client connections remain open | Listening Channel and child Channels have separate lifecycles. | Track children with `ChannelGroup`, drain or close them. |
| Server hangs while handling requests | Calling `sync()/await()` or blocking I/O on the EventLoop. | Use listeners and offload blocking work. |
| Memory grows with client count | Retaining state/ByteBuf, unbounded queues, or missing releases. | Check ownership, frame size, pending queues, and leak detector. |
| Shutdown hook and `finally` run cleanup twice | Cleanup is not idempotent. | Use atomic state or a lifecycle manager that closes once. |
| Bind fails yet thread groups keep running | Groups not shut down on startup failure branch. | Manage groups in a lifecycle with `finally` and close on bind failure. |
| Connection logging hurts throughput | Synchronous logging inside I/O callbacks. | Use non-blocking logger/metrics and reduce hot-path logging. |
| Server accepts connections but responses are slow | Worker EventLoop blocked or outbound backpressure. | Profile EventLoop, queues, and write watermarks. |

## 18. Pre-Run Server Checklist

- Locked Netty version and using matching transport APIs.
- Boss and worker groups created once for the server lifetime.
- `ServerBootstrap` uses `NioServerSocketChannel`.
- Parent options and child options placed in the right locations.
- `ChannelInitializer` builds a separate pipeline for each child Channel.
- TCP framing is defined; frame limits fit the protocol.
- Charset is specified explicitly.
- Business handler does not block the EventLoop.
- Bind `ChannelFuture` is checked for success before reporting READY.
- Listening Channel and child Channels are managed separately.
- Shutdown closes listener, drains/closes child Channels, and stops both groups.
- Shutdown hook or lifecycle manager invokes idempotent cleanup.
- Queues, frame sizes, write watermarks, and timeouts are bounded.
- Unit tests cover pipeline and integration tests cover bind/connect.
- Metrics exist for active connections, bind failures, exceptions, pending writes, and shutdown duration.

## 19. Practical Exercises

1. **Start the echo server:** run `MinimalTcpServer`, connect with `nc 127.0.0.1 8080`, send `PING`, and verify `PING` is received back.
2. **Multiple clients:** open 20 concurrent connections, send independent lines, and observe that each child Channel has its own pipeline.
3. **Ephemeral port:** change bind port to `0`, print the actual port from `localAddress()`, and connect a client to that port.
4. **Parent/child options:** tweak `SO_BACKLOG`, `TCP_NODELAY`, and `SO_KEEPALIVE`; explain which option applies to the listening socket and which applies to children.
5. **Bind failure:** start two servers on the same port. Verify the second server does not report READY and still shuts down its groups.
6. **Child lifecycle:** keep one client connected, close the listener, and observe the child remains open; then use `ChannelGroup` to close all children.
7. **Frame fragmentation:** send `HELLO\n` across multiple writes; verify the business handler receives only one complete String.
8. **Backpressure:** create a slow-reading client, observe `isWritable()`, and write a producer with a bounded queue.
9. **Do not block EventLoop:** intentionally add `Thread.sleep` in the handler to observe latency; then offload to a bounded worker pool.
10. **Shutdown:** send SIGINT or call `close()` from a lifecycle manager; measure how long the listener, child Channels, and EventLoopGroups take to stop.
11. **TLS:** add `SslHandler` before the frame decoder, test handshake and echo over a TLS connection.
12. **Integration test:** bind port `0`, create a Netty client, send request/response, then close both client and server.

## 20. Self-Assessment Questions

1. **What kind of Channel does `ServerBootstrap` create to bind?** A listening Channel, such as `NioServerSocketChannel`.
2. **What is a child Channel?** A socket Channel representing an accepted TCP connection, such as `NioSocketChannel`.
3. **What does the boss group do?** Monitors accept events of the listening Channel.
4. **What does the worker group do?** Handles I/O for child Channels.
5. **How does `option()` differ from `childOption()`?** `option()` configures the parent/listener; `childOption()` configures each client's socket.
6. **Does `bind()` return the Channel immediately?** It returns a `ChannelFuture`; retrieve the Channel after the bind Future completes.
7. **How does `closeFuture()` differ from the bind Future?** The bind Future reports the bind result; the close Future completes when the Channel closes.
8. **Does closing the listener close all child Channels?** No; children must be managed separately or via an appropriate lifecycle policy.
9. **Should `sync()` be called inside `channelRead()`?** No; it can block/deadlock the EventLoop.
10. **Why is a frame decoder needed?** TCP does not preserve message boundaries.
11. **Does `StringEncoder` automatically add a newline?** No; the application must write the delimiter or add a dedicated encoder.
12. **Does `shutdownGracefully()` replace `ByteBuf.release()`?** No; buffers held by the application must still be released according to ownership.
13. **Why does shutdown need to be idempotent?** Multiple lifecycle paths may simultaneously request stopping the server.
14. **When should the service be reported READY?** After the bind Future succeeds and the listener is ready to accept connections.
15. **Can `EmbeddedChannel` test real socket binding?** No; an integration test with a NIO client/server is required.

**Completion criteria:** You can run a Netty TCP server from bind to shutdown, explain parent/child Channels and boss/worker groups, handle a framed protocol, manage child connections, and shut down safely without blocking the EventLoop.

## 21. Official References

- [Netty 4.2 — `ServerBootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/ServerBootstrap.html): configuring parent/child Channels, binding, and bootstrapping a server.
- [Netty 4.2 — `Bootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/Bootstrap.html): configuring a Netty client for integration tests.
- [Netty 4.2 — `MultiThreadIoEventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/MultiThreadIoEventLoopGroup.html): EventLoopGroup for an I/O handler factory.
- [Netty 4.2 — `NioIoHandler`](https://netty.io/4.2/api/io/netty/channel/nio/NioIoHandler.html): NIO I/O handler factory.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html) and [`Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): bind, close, and lifecycle.
- [Netty 4.2 — `ChannelGroup`](https://netty.io/4.2/api/io/netty/channel/group/ChannelGroup.html): managing multiple child Channels.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): socket options, allocator, and write watermarks.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html), [`StringDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringDecoder.html), and [`StringEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringEncoder.html): framing and text codecs.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): testing handlers/pipelines in memory.

> **Remember:** The server lifecycle has four milestones that must not be confused: **successful bind → accept and serve child Channels → close listener/child Channels → shut down EventLoopGroups**. Use `ChannelFuture` to track operations, `closeFuture()` to await Channel closure, and only wait blockingly on lifecycle threads, never inside an EventLoop.
