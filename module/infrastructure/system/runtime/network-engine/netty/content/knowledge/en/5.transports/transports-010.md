# Falling Back to Another Transport and Verifying Behavior

## 1. The Problem: Keeping Running When Native Transport Is Unavailable

Netty supports multiple ways to execute I/O operations. A TCP server can use **Java NIO** for cross-platform execution; on matching operating systems, Netty also provides **native transports** such as **epoll** (Linux) or **kqueue** (supported macOS/BSD). Native transports can offer useful options or performance characteristics, yet loading and using them depends on OS, CPU architecture, dependencies, native libraries, and deployment environment.

**Transport fallback** is the mechanism of selecting an alternative transport when the preferred transport fails to meet usability requirements. For example:

> The service prefers epoll on Linux; if native epoll is unavailable at startup, it selects Netty NIO to still serve TCP connections under the same application protocol.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this problem ties directly to building asynchronous clients/servers, choosing `EventLoopGroup`, `Channel`, pipelines, codecs, TCP/UDP, `ByteBuf`, backpressure, TLS, and `EmbeddedChannel` testing. The goal is to understand **which components must change together when switching transports** and **prove application behavior remains correct**, rather than just seeing a "fell back" log line.

Distinguish three concepts:

- **Fallback between compatible Netty transports:** replacing `EpollEventLoopGroup` + `EpollServerSocketChannel` with `NioEventLoopGroup` + `NioServerSocketChannel` to keep serving **TCP**.
- **Changing transport protocol:** switching from **TCP to UDP** changes communication semantics. UDP lacks a reliable byte stream and TCP connections; it requires redesigning the application and cannot be treated as a transparent fallback.
- **Service or connection failover:** switching target servers, reopening connections, restoring sessions, or replaying requests are application/system-level problems. Selecting a transport at startup **does not** automatically provide such failover.

## 2. Netty Transports Compared

| Netty transport | Typical environment | EventLoopGroup | TCP server channel | TCP client/accepted channel |
| --- | --- | --- | --- | --- |
| Java NIO | Cross-platform with Java NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| Native epoll | Linux with compatible native dependencies | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| Native kqueue | Netty-supported macOS/BSD with native dependencies | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

For UDP, the corresponding channels are typically `NioDatagramChannel`, `EpollDatagramChannel`, and `KQueueDatagramChannel`. Never pass TCP channels into a UDP bootstrap just because both implement Netty `Channel`.

### Why is NIO a reasonable fallback choice?

Netty NIO uses the underlying Java NIO API, is broadly implemented, and provides cross-platform execution. When a native transport cannot load or is unsupported on the runtime environment, **NIO is usually the practical fallback** for the same TCP/UDP communication model.

However, do not assume NIO has identical performance or every **native-only feature** of epoll/kqueue. Options such as kernel-specific socket options, Unix domain sockets, or specialized modes must be evaluated separately; falling back may require disabling an optional feature, or **refusing to start** if that feature is mandatory.

**Netty EventLoop and transport are not the same thing:** `EventLoop` is the event execution model; epoll, kqueue, and NIO are the I/O mechanisms/implementations Netty uses. Business handlers usually do not need to know whether a socket uses epoll or NIO, yet `EventLoopGroup` and `Channel` configurations must be compatible.

## 3. Determining What Counts as "Unavailable"

In Netty 4.x, native transports expose check methods:

~~~java
boolean linuxNativeReady = Epoll.isAvailable();
boolean bsdNativeReady   = KQueue.isAvailable();
~~~

When the corresponding Java classes are present, `Epoll.unavailabilityCause()` and `KQueue.unavailabilityCause()` help diagnose why the native transport cannot be used.

Typical situations include:

- Running a native transport on an unsupported operating system.
- Missing the native library artifact matching the OS and CPU architecture.
- Native library failing to load due to incompatible version or runtime environment.
- Library restricted by packaging, permissions, or deployment policies.

**Two levels of missing dependencies must be distinguished:**

1. **Native transport Java classes exist, but the native library fails to load:** `isAvailable()` normally returns `false`, and the application can choose NIO.
2. **Even Java classes like `io.netty.channel.epoll.Epoll` are absent from the runtime classpath:** code directly referencing them can fail with `NoClassDefFoundError`. The example with direct imports below **assumes the referenced native transport Java classes are packaged**. For a distribution completely omitting those modules, arrange optional providers/adapters or safe class-loading design rather than expecting `isAvailable()` to handle missing classes.

Specifically, native artifact classifiers may differ between Linux x86-64, Linux ARM64, or other supported platforms. Choose dependencies matching **the Netty version and actual runtime environment**, ensuring all Netty modules share a unified version.

### Do not lump every startup error into "transport unavailable"

`bind()` failures from an occupied port, invalid address, or OS permissions **do not prove epoll failed**. If you automatically retry with NIO after any `BindException`, the process will usually fail again on the same address/port while logs obscure the real cause.

Therefore, separate:

- **Determining transport availability** before creating the server.
- **Creating event loops/channels and binding.**
- **Configuration, permission, port, TLS, and business errors** — handled according to their actual causes.

Do not use an undifferentiated `catch (Throwable) { fallbackToNio(); }`: it can swallow logic bugs, out-of-memory errors, or unsafe startup states.

## 4. Transport Selection Workflow at Startup

A simple strategy for a TCP server prefers native transports if available, otherwise picking NIO:

~~~text
Start application
        |
        v
Identify requirements: TCP, mandatory options, TLS, framing
        |
        v
Native epoll available? ---- Yes ---> pick EPOLL (compatible Linux)
        |
        No
        |
        v
Native kqueue available? --- Yes ---> pick KQUEUE (compatible OS)
        |
        No
        |
        v
Pick NIO
        |
        v
Create EventLoopGroup + ServerChannel **of the same transport**
        |
        v
Attach child pipeline (framing, codecs, business logic, TLS if any)
        |
        v
bind(host, port) / await future result
        |
   +----+---------------------+
   |                          |
Success                    Failure
   |                          |
Serve                      Classify error, clean up resources
   |
Log selected transport + test behavior
~~~

On a typical Linux host, kqueue will be unavailable; on a typical macOS host, epoll will be unavailable. Both native branches in the diagram primarily allow a single codebase to run across multiple platforms.

### Three configuration rules

1. **Choose the transport first, then create matching groups and channels.** Never mix `NioServerSocketChannel` with `EpollEventLoopGroup` or `EpollServerSocketChannel` with `NioEventLoopGroup`.
2. **Keep the application pipeline the same** when transports provide the same TCP stream. A `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` must work equivalently over the byte stream.
3. **Separate portable socket options from native-transport-specific options.** Only apply native options when the choice is genuinely native and support is verified.

Created groups usually live for the server's entire lifetime. Never create a new `EventLoopGroup` per connection.

## 5. Netty 4.x Example: Auto-Selecting epoll, kqueue, or NIO

The example below is a line-oriented TCP server: sending `PING\n` yields `PONG\n`. It selects transport at startup, creates **matching EventLoopGroup and ServerChannel pairs**, and attaches a shared pipeline.

**Runtime requirements:** source compiles with Netty 4.x epoll and kqueue Java classes; to use native transports, package the matching compatible native libraries. If a project includes only Netty NIO without epoll/kqueue classes, use pure NIO configuration or isolate native providers into optional modules. The example does not use reflection to handle missing classes.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class TransportFallbackServer {

    enum TransportKind { EPOLL, KQUEUE, NIO }

    static TransportKind chooseTransport() {
        if (Epoll.isAvailable()) {
            return TransportKind.EPOLL;
        }
        if (KQueue.isAvailable()) {
            return TransportKind.KQUEUE;
        }
        return TransportKind.NIO;
    }

    static EventLoopGroup newGroup(TransportKind kind, int threads) {
        switch (kind) {
            case EPOLL:
                return new EpollEventLoopGroup(threads);
            case KQUEUE:
                return new KQueueEventLoopGroup(threads);
            case NIO:
                return new NioEventLoopGroup(threads);
            default:
                throw new IllegalArgumentException("Unknown transport");
        }
    }

    static Class<? extends ServerChannel> serverChannelClass(
            TransportKind kind) {
        switch (kind) {
            case EPOLL:
                return EpollServerSocketChannel.class;
            case KQUEUE:
                return KQueueServerSocketChannel.class;
            case NIO:
                return NioServerSocketChannel.class;
            default:
                throw new IllegalArgumentException("Unknown transport");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        TransportKind selected = chooseTransport();
        System.out.println("Selected transport: " + selected);

        EventLoopGroup boss = null;
        EventLoopGroup workers = null;

        try {
            boss = newGroup(selected, 1);
            workers = newGroup(selected, 0); // 0: Netty's default thread count.

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(serverChannelClass(selected))
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String message) {
                                        String reply = "PING".equals(message)
                                            ? "PONG\n" : "UNKNOWN\n";
                                        ctx.writeAndFlush(reply)
                                            .addListener(
                                                ChannelFutureListener
                                                    .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        cause.printStackTrace();
                                        ctx.close();
                                    }
                                });
                    }
                });

            // sync() awaited on main thread, never in an I/O handler.
            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening: " + server.localAddress());
            server.closeFuture().sync();
        } finally {
            if (workers != null) {
                workers.shutdownGracefully().sync();
            }
            if (boss != null) {
                boss.shutdownGracefully().sync();
            }
        }
    }
}
~~~

### Why does this structure fall back cleanly?

- `chooseTransport()` decides **one** consistent transport kind for the server.
- `newGroup()` and `serverChannelClass()` select according to the same `TransportKind`, preventing mismatched group/channel pairs.
- `ChannelInitializer<SocketChannel>` operates on the TCP socket channel abstraction: accepted `NioSocketChannel`, `EpollSocketChannel`, or `KQueueSocketChannel` all pass through a pipeline with the same decoders and handlers.
- `LineBasedFrameDecoder` does not assume each socket read is one message. Even if Netty splits bytes into different `ByteBuf` chunks across transports, the handler only receives a message upon seeing a line delimiter.
- `StringEncoder` sits ahead of the business handler in the pipeline so outbound `ctx.writeAndFlush(String)` goes through the encoder in the right direction.
- Boss/worker groups are shut down after the server terminates, even if bind throws an error inside the `try` block.

**Limitation:** this is a *single startup-time* transport selection example; it does not implement hot migration while serving, TLS, authentication, request limits, or production observability. `bind(9000)` may fail due to an occupied port; that is not a signal to automatically retry with NIO.

### Checking why native is unavailable

Diagnostic logging can be added during transport selection:

~~~java
if (!Epoll.isAvailable()) {
    System.out.println("epoll unavailable: " + Epoll.unavailabilityCause());
}
if (!KQueue.isAvailable()) {
    System.out.println("kqueue unavailable: " + KQueue.unavailabilityCause());
}
~~~

Run this when **native transport Java classes are present**. Logs should serve diagnostics only; do not treat kqueue being unavailable on Linux as an error.

## 6. Startup Fallback and Runtime Transport Switching Are Two Different Problems

### 6.1. Startup fallback

You can decide to use NIO **before opening the server socket** if native transport is unavailable. At this stage, there are no client connections and no connection state to migrate.

If a native transport reports available yet initializing a native-specific resource actually fails, the system can follow a **classified retry flow**:

1. Log the preferred transport and why it could not be used.
2. Shut down any already-created groups/channels and release resources.
3. Verify the error qualifies for fallback and functional requirements are still met.
4. Build **a new compatible group/channel set** for the fallback transport.
5. Perform a fresh bind and verify; if an error persists, fail startup.

Never retry endlessly. Errors from occupied ports, invalid TLS config, or incompatible protocols should not be masked by switching transports.

### 6.2. Runtime transport failure

An active `NioSocketChannel` holding a TCP connection cannot simply morph into an `EpollSocketChannel` by changing a config field on `ServerBootstrap`. `Bootstrap` configures creating **new channels**; it does not swap the transport implementation of active channels.

If a running service must move from epoll to NIO:

- You may need to start a **new listener** and close the old listener per deployment workflow; simultaneous binding on the same port depends on OS, socket options, and deployment architecture.
- Existing connections must follow proper lifecycle handling: drain to completion, close cleanly, or ask clients to reconnect.
- Requests already sent without business confirmation need retry policies, request IDs, and idempotency where appropriate.
- New TCP connections must be established and handshaked again; with TLS, corresponding security sessions must also be re-established as supported by the system.

Falling back from native to NIO **does not automatically preserve TCP sessions, TLS state, or `ByteBuf`s sitting in the old pipeline**. Zero-downtime deployment or service failover requires routing, load balancing, and session management architectures beyond picking an `EventLoopGroup`.

## 7. Which Behaviors Must Stay Identical After Fallback?

The goal is **equivalence of the application protocol contract**, not identical internal details.

| Behavior group | Must verify | Must NOT assume |
| --- | --- | --- |
| **Bind/connect** | Binds right address/port, accepts clients, closes/shuts down cleanly | Same thread count or identical event timing order |
| **TCP framing** | Split/coalesced bytes still decode into proper messages | One `channelRead()` = one request |
| **Codecs** | Encoding, frame lengths, endianness, size limits identical | Native transport fixes schema bugs automatically |
| **Inbound/outbound** | TCP byte order, valid protocol responses, sensible exceptions | Callbacks invoked the exact same number of times |
| **ByteBuf** | Proper ownership and releases; no leaks or early releases | Identical direct/heap allocations or allocation counts |
| **TLS** | Handshakes and encrypted request/response remain valid | Native transport configures TLS automatically |
| **Backpressure** | Server bounds queues on slow clients, replies or sheds load appropriately | Watermark flips state at the exact same instant |
| **Socket options** | Mandatory options present or startup explicitly fails | Native-only options always exist on NIO |
| **UDP if supported** | Preserves datagram boundaries, sender/recipient addresses, and message rules | UDP suddenly gains TCP reliability/ordering |
| **Performance** | Meets defined SLAs under real load measurement | NIO and epoll/kqueue share identical p99 latency |

Netty gives callers the same `Channel` abstraction, yet kernel details, readiness timing, buffer sizes, and flush scheduling may differ. Durable tests focus on **observable outputs and invariants**, rather than depending on how many times `channelRead` fires or the `ByteBuf` size per turn.

### Typical invariants of a line-oriented TCP protocol

Suppose the protocol specifies each request ends with `\n`:

1. Given `PING\n`, the server returns exactly `PONG\n`.
2. Given data arriving as `PI` then `NG\n`, the server processes only one complete message.
3. Given two lines in one send, the server processes two messages as specified.
4. Given a frame exceeding the limit, the server does not allocate/retain data indefinitely; it applies an error or connection-close policy.
5. When a client closes the connection, handlers release resources properly and the server keeps serving other clients.
6. Under overload, queues, concurrent requests, and live `ByteBuf` counts remain within design bounds.

## 8. Layered Testing: Pipeline Unit, Socket Integration, and Load Tests

### 8.1. Pipeline unit tests with EmbeddedChannel

`EmbeddedChannel` is ideal for testing framing and handlers without a real network. Because it is not tied to NIO/epoll/kqueue sockets, these tests ensure application logic **does not accidentally depend on transport**.

The example below reuses the `PING/PONG` handler idea from `TransportFallbackServer`, constructing an equivalent pipeline to verify:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TransportNeutralPipelineCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String message) {
                    ctx.writeAndFlush(
                        "PING".equals(message) ? "PONG\n" : "UNKNOWN\n");
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));
            if (ch.readOutbound() != null) {
                throw new AssertionError("Response before complete frame");
            }

            ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            if (response == null) {
                throw new AssertionError("Missing response");
            }
            try {
                String decoded =
                    response.toString(StandardCharsets.UTF_8);
                if (!"PONG\n".equals(decoded)) {
                    throw new AssertionError(decoded);
                }
                System.out.println("PASS: PING -> PONG");
            } finally {
                response.release();  // Test owns the outbound ByteBuf.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test proves the decoder can reassemble two test-injected fragments and the encoder produces the right reply. It **does not prove** `EpollEventLoopGroup` loads successfully, `bind()` works on the host, TLS handshakes succeed, or latency under load is acceptable.

### 8.2. Integration tests with real sockets

To verify an actual transport, each test must **start a server using that specific transport**, bind a port, connect with a real socket, exchange data, and close resources.

In tests, bind `127.0.0.1:0` so the OS picks an ephemeral port, avoiding fixed-port conflicts:

~~~java
// Skeleton snippet inside an integration test with ServerBootstrap
// configured for the transport under test.
Channel server = bootstrap.bind("127.0.0.1", 0).sync().channel();

try {
    int port = ((java.net.InetSocketAddress)
        server.localAddress()).getPort();

    try (java.net.Socket client = new java.net.Socket(
            "127.0.0.1", port)) {
        client.setSoTimeout(3000);

        java.io.OutputStream out = client.getOutputStream();
        out.write("PI".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();
        out.write("NG\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();

        java.io.BufferedReader reader = new java.io.BufferedReader(
            new java.io.InputStreamReader(
                client.getInputStream(),
                java.nio.charset.StandardCharsets.UTF_8));

        if (!"PONG".equals(reader.readLine())) {
            throw new AssertionError("Unexpected response");
        }
    }
} finally {
    server.close().sync();
    // Test must also shut down the EventLoopGroups it created.
}
~~~

**Note:** this is a test snippet requiring a `bootstrap` variable and corresponding `EventLoopGroup` management. Splitting `"PI"` and `"NG\n"` into two writes **does not guarantee** the server receives two separate `channelRead` calls: TCP may coalesce or split bytes. For deterministic frame-splitting tests, use `EmbeddedChannel`; integration tests confirm real sockets and protocol behavior work.

Testing with JDK `Socket` is a good interoperability check: the client does not use the same Netty transport, yet still communicates accurately over **standard TCP**. If you also want to verify a Netty native client, create `Bootstrap` with **a client EventLoopGroup and client Channel class from the same selected transport**, such as `EpollSocketChannel` with `EpollEventLoopGroup`.

### 8.3. Test matrix by environment

| Environment | Transport selection test | Expected result |
| --- | --- | --- |
| NIO-only machine | Run NIO distribution/provider | Server uses `NioServerSocketChannel`, TCP request/response PASS |
| Linux with compatible epoll | `Epoll.isAvailable() == true` | Picks epoll; real-socket TCP/TLS/backpressure tests PASS |
| Linux missing right classifier native lib but Java classes present | `Epoll.isAvailable() == false` | Picks NIO; logs exact cause; same protocol tests PASS |
| Netty-supported macOS/BSD with kqueue | `KQueue.isAvailable() == true` | Picks kqueue; TCP/TLS/backpressure tests PASS |
| Platform without epoll/kqueue | Both unavailable | Picks NIO if requirements satisfied |
| Native feature mandatory and unsupported on NIO | Native unavailable | Startup fails intentionally; **never silently drop requirement** |

This table is a **test plan**, not executed results. In CI, if a native transport is absent, mark native tests as **skipped with reason**; only report PASS for transports that actually initialized and ran.

## 9. Verifying with Edge Cases

A test suite that merely sends one short string over localhost is not enough. Cover:

### 9.1. Framing and message processing

- One frame split across multiple reads; multiple frames arriving in one read.
- Multi-byte Unicode/UTF-8 characters split across a `ByteBuf` boundary.
- Frames right at the limit and exceeding the limit; invalid data; client sending a length prefix without enough payload.
- Many concurrent connections; an error on one channel must not close all channels.

### 9.2. Connection lifecycle

- Bind failure due to occupied port: report accurate error, shut down groups, no infinite retries.
- Client closing normally; client closing while server is writing.
- Socket timeouts, idle timeouts, TLS handshake failures, and `exceptionCaught` handling.
- Shutdown with active connections; verify no lingering worker groups, channels, or buffers remain.

**TCP half-closure** and certain socket options can differ across transports/configurations. If the application requires half-close, enable and test it explicitly per transport rather than assuming identical callbacks.

### 9.3. Memory, TLS, and slow data streams

- `SimpleChannelInboundHandler<ByteBuf>` with `autoRelease=true` must never have its buffer used after the callback without `retain()`.
- `ByteBuf` passed to async workers must ensure ownership and balanced `release()`.
- `SslHandler` placed before application codecs in the inbound direction; verify handshakes, request/response, and certificate policies.
- Very slow-reading client: measure write queues, `Channel.isWritable()`, `channelWritabilityChanged()`, and throttling response.
- Handlers must never run synchronous JDBC, `Thread.sleep()`, or prolonged `Future.get()` on the I/O EventLoop.

Transport fallback does not fix `ByteBuf` leaks, EventLoop-blocking callbacks, or missing backpressure. Those bugs will recur on both NIO and native transports.

## 10. With UDP, What Falls Back and What Does Not?

Netty has matching DatagramChannels for NIO/native:

~~~text
UDP server (keeps datagram protocol)
    |
    +-- Linux epoll available -> EpollDatagramChannel
    |
    +-- Compatible macOS/BSD kqueue -> KQueueDatagramChannel
    |
    +-- otherwise -> NioDatagramChannel
~~~

To fall back across **UDP transports**, you must still swap the matching group/channel pair. Business handlers can continue receiving `DatagramPacket` and decoding `packet.content()` if the application protocol stays unchanged. Tests must verify sender/recipient, datagram boundaries, sizes, errors, and application retry rules.

**You cannot replace** `NioDatagramChannel` with `NioSocketChannel` and expect the same message semantics:

- UDP does not guarantee packet arrival or ordering.
- TCP is a byte stream needing framing; UDP is datagram-based, preserving datagram boundaries in the API.
- Connection state, error handling, per-peer state, and send/receive policies differ.

If a product must switch protocols from TCP to UDP when a network blocks TCP, that is **multi-protocol design**: you must redefine reliability, ordering, authentication, framing, replay protection, timeouts, and interoperability tests. It cannot be treated as a simple Netty configuration change.

## 11. Socket Options, TLS, and Conditional Capabilities

A native transport may support options only available on that platform's kernel. Configuration design should classify options into:

- **Mandatory:** if missing, **fail fast** with a clear message because protocol or SLA requirements can no longer be met.
- **Optional:** when falling back, disable or substitute an equivalent verified mechanism.
- **Cross-transport common:** set on matching bootstrap/channel and verify per environment conditions.

For example, epoll-specific features are exposed via `EpollChannelOption` rather than generic `ChannelOption`. Never pass them unconditionally into the NIO initialization path expecting Netty to emulate them.

**TLS does not depend on NIO/epoll/kqueue at the application-rule level.** Pipelines can use `SslHandler` across compatible TCP channels, yet you must still verify certificates, trust, server names, protocol/cipher policies, and handshakes on **both** native and fallback paths. If one environment supports specialized TLS features or offloading, do not assume the other transport shares that same fast path.

## 12. Observability to Confirm Fallback Actually Works

Every time the server starts, record at minimum:

1. Requested (preferred) transport and actually **selected** transport.
2. Operating system, runtime architecture, and Netty info helpful for compatibility diagnostics.
3. `isAvailable()` status and `unavailabilityCause()` when native modules are present.
4. Actual server `Channel` / `EventLoopGroup` classes; successfully bound address/port.
5. Any native-only features disabled and why.
6. Startup outcomes and metrics: connections, errors, queues, event-loop delay, CPU, direct memory, throughput, and p95/p99 latency.

Specifically, logging `Selected transport: NIO` only proves **the decision to pick NIO**; it does not prove NIO bound successfully or handles requests properly. Monitor `bindFuture` results and run real TCP/UDP functional tests.

### Comparing performance properly

Never conclude "epoll is faster than NIO in all cases." Benchmarks should hold constant:

- Same machine/OS/CPU, JVM, Netty version, buffer settings, and TLS.
- Same codecs, payload sizes, connection counts, concurrency, and request/response pattern.
- Same measurements for CPU, memory/direct memory, GC, p50/p95/p99, throughput, and packet loss/timeouts.
- Proper warm-up, multiple repeated runs, and saturation testing.

If NIO behaves correctly yet fails SLAs, you must still address deployment capacity, measurements, and operational requirements. "Having fallback" does not mean "losing native has zero performance impact."

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing `EpollServerSocketChannel` while creating `NioEventLoopGroup` | Channel and event loop incompatible | Pick both group/channel from one transport |
| Calling `Epoll.isAvailable()` without `Epoll` class on runtime classpath | May throw `NoClassDefFoundError` before checking | Package full Java classes or use optional provider/NIO-only |
| Falling back to NIO on any `bind()` failure | Masks occupied port/permission/config errors | Classify errors; only fall back on genuine native unavailability |
| Disabling mandatory options just so server "starts anyway" | Violates functional/security requirements | Fail fast with a clear message |
| Swapping Channel class on an already serving listener | Cannot migrate existing TCP connections | Create new listener and handle reconnect/draining |
| Running only `EmbeddedChannel` tests | Unknown whether native module loads/binds | Add real-socket integration tests per transport |
| Comparing `channelRead` call counts across NIO and epoll | Brittle tests because I/O event chunking differs | Verify messages and protocol invariants |
| Assuming TCP can fall back transparently to UDP | Loses ordering, reliability, and framing | Build a multi-protocol design if genuinely needed |
| Falling back yet keeping blocking handler code | EventLoop remains blocked | Offload blocking work and bound queues |
| Not testing `ByteBuf` releases | Leaks or use-after-release on every transport | Test ownership, balance retain/release |

## 14. Scenario Exercises

**Scenario 1.** A Netty service runs on Linux. The build includes epoll Java classes, yet lacks the right native library so `Epoll.isAvailable() == false`. The service only uses TCP, codecs, and common socket options.

**Approach:** choose `NioEventLoopGroup` + `NioServerSocketChannel`, log the missing native library cause, bind, and run TCP integration tests. There is no reason to alter the business protocol.

**Scenario 2.** A service uses epoll, but port `9000` is held by another process. Should it retry with NIO?

**No.** This is an address/port bind failure. NIO on the same port will also fail; resolve the occupied port rather than hiding errors behind a fallback label.

**Scenario 3.** `EmbeddedChannel` tests show the decoder works on all machines. Can we declare "kqueue fallback PASSED on macOS"?

**Not yet.** Pipeline unit tests are transport-independent; verify kqueue availability, group/channel initialization, real-socket communication, and clean closing/resource cleanup.

**Scenario 4.** After falling back to NIO, handlers process `PING\n` properly, yet p99 latency spikes at 20,000 concurrent connections.

**Approach:** protocol correctness is met, while performance requirements need further measurement. Inspect thread counts, event-loop delay, TLS, buffers, slow clients, memory, and service dependencies. Never infer root cause from transport name alone.

**Scenario 5.** A TCP connection is running on epoll. Operators want to "hot-swap" it to NIO while keeping the connection alive.

**Not possible** simply by swapping channel classes or `EventLoopGroup` on an existing socket. You need listener lifecycle design, draining or closing connections, client reconnects, and application-layer state preservation/retries/idempotency if needed.

**Scenario 6.** An app uses `EpollDatagramChannel` and falls back to `NioDatagramChannel`. Must the UDP message schema change?

**Usually no**, if both transports support the needed UDP features. Still test datagrams, sender/recipient addresses, sizes, and error handling. This **differs** from switching UDP to TCP.

## 15. Checklist Before Declaring Fallback Support Ready

- [ ] Defined clearly whether fallback is **between transports of the same protocol** or across transport protocols.
- [ ] Explicitly specified preferred transport, fallback transport, selection criteria, and mandatory features.
- [ ] Packaged matching Java classes/native libraries; logged unavailability cause.
- [ ] `EventLoopGroup` and `Channel` always share the same transport family.
- [ ] Bind/connect checks `ChannelFuture`; resources are cleaned up on startup failure.
- [ ] Codecs, TLS, `ByteBuf` ownership, and backpressure have been tested.
- [ ] `EmbeddedChannel` unit tests PASS for framing/handler logic.
- [ ] Real-socket integration tests PASS for every actually available transport.
- [ ] Unavailable native transports are recorded as skipped/fallen back, never falsely reported as native PASS.
- [ ] Load/latency metrics meet SLAs, with a connection-recovery plan for redeployments.

**Key takeaway:** successful Netty transport fallback requires **selecting the right transport, building matching EventLoopGroup + Channel pairs, preserving the application contract, and verifying with real I/O**. NIO is a useful fallback for epoll/kqueue when requirements are satisfied, yet changing transports does not migrate open TCP connections, does not alter TCP/UDP semantics, and does not replace testing TLS, framing, backpressure, or `ByteBuf` management.
