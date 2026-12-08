# Choosing a Transport-Compatible Channel Class

> **Chapter: Application Bootstrap**  
> **Scope:** Selecting the right `Channel` and `EventLoopGroup` when bootstrapping a TCP server, TCP client, or UDP endpoint with Netty. This lesson belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module, where asynchronous network applications must run reliably on Java NIO or native transports while properly using pipelines, codecs, `ByteBuf`, TLS, and backpressure.

## 1. The Problem: Choosing a Channel Alone Is Not Enough—You Must Choose the Matching EventLoopGroup

In Netty, a `Channel` represents an I/O endpoint, while an `EventLoop` handles registering and dispatching I/O events for channels. An `EventLoopGroup` manages a set of event loops. Different transport families interact with the operating system differently:

- **Java NIO:** built on the JDK's NIO/`Selector` API;
- **epoll:** native transport using the epoll mechanism on supported Linux systems;
- **kqueue:** native transport using the kqueue mechanism on supported macOS/BSD systems.

When configuring `ServerBootstrap` or `Bootstrap`, you cannot arbitrarily pick a `Channel` class while ignoring the event loop group. A `NioSocketChannel` must be registered with an event loop that supports NIO; an `EpollSocketChannel` requires the corresponding epoll group.

Conceptually wrong example:

~~~java
EventLoopGroup group = new NioEventLoopGroup();
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(EpollSocketChannel.class); // Mismatched transport pair.
~~~

This pair can compile because of the shared `Channel` and `EventLoopGroup` interfaces, but when Netty initializes/registers the channel, it can fail because the event loop is incompatible with the channel. That is an **initialization error**, not a TCP client running on NIO that switches itself over to epoll.

A valid example:

~~~java
EventLoopGroup group = new NioEventLoopGroup();
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class);
~~~

**Rule:** check the **socket role needed** (TCP listener, TCP connection, or UDP datagram) and the **transport used** (NIO/epoll/kqueue), then pick matching classes for both.

## 2. Channel Class Matrix for TCP Server, TCP Client, and UDP

The table below gives the common selection matrix for Netty 4.1.x when the corresponding modules are on the classpath and native transport availability is confirmed.

| Transport | EventLoopGroup | TCP server listener | TCP client/accepted child | UDP endpoint |
|---|---|---|---|---|
| Java NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` | `NioDatagramChannel` |
| Linux epoll | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` | `EpollDatagramChannel` |
| macOS/BSD kqueue | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` | `KQueueDatagramChannel` |

### 2.1. Choose by Role First

A **TCP server listener** is responsible for binding a port and accepting incoming sockets. Its type typically implements `ServerChannel`:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class);
~~~

A **TCP client** uses `Bootstrap` with a class implementing TCP communication, not a server channel:

~~~java
Bootstrap client = new Bootstrap()
    .group(workers)
    .channel(NioSocketChannel.class);
~~~

**UDP** typically uses `Bootstrap` with a datagram channel:

~~~java
Bootstrap udp = new Bootstrap()
    .group(workers)
    .channel(NioDatagramChannel.class);
~~~

Do not use `ServerBootstrap` just because UDP also "receives packets from many clients": UDP datagrams do not perform TCP `accept`, and a single `DatagramChannel` can receive datagrams from many addresses without creating a separate child channel per peer.

### 2.2. ServerBootstrap Has No Independent "Child Channel Class" to Swap Arbitrarily

In a TCP server, configure:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Pipeline for the accepted TCP connection.
        }
    });
~~~

`channel(...)` chooses the **parent listener's** class. Upon accepting a connection, Netty/the transport creates the **appropriate child channel** for that listener. `childHandler(...)` configures the child's pipeline; it is **not** where you pick a child channel class with `channel(...)`.

For example, with `NioServerSocketChannel`, accepted connections are `NioSocketChannel`. With `EpollServerSocketChannel`, TCP children are normally `EpollSocketChannel`. The worker group must be compatible with the actual child class.

### 2.3. An EventLoopGroup Can Contain Multiple EventLoops

~~~java
EventLoopGroup workers = new NioEventLoopGroup(4);
~~~

This group provides four event loops for I/O in a typical configuration; it does **not** limit the server to four connections. Each loop can serve many channels; the open channel count does not fully represent loop load because read/write rates, TLS, codecs, and business processing times vary.

## 3. Distinguishing Bootstrap and ServerBootstrap by Scenario

| Scenario | API | Class passed to `channel(...)` | Startup operation |
|---|---|---|---|
| TCP server | `ServerBootstrap` | `NioServerSocketChannel` or matching native server channel | `bind(...)` |
| TCP client | `Bootstrap` | `NioSocketChannel` or matching native socket channel | `connect(...)` |
| UDP server receiving datagrams | `Bootstrap` | `NioDatagramChannel` or matching native datagram channel | `bind(...)` |
| Unconnected UDP client | `Bootstrap` | Datagram channel | `bind(...)` then `writeAndFlush(DatagramPacket)` |
| UDP channel logically connected to one peer | `Bootstrap` | Datagram channel | `connect(...)` if required |

With UDP, calling `connect()` on a datagram socket **does not establish a reliable connection like TCP**. It sets a default peer/communication filter per socket semantics; UDP still does not guarantee datagram delivery, ordering, or deduplication.

### 3.1. Classes Share Interfaces but Are Not Arbitrarily Interchangeable

`NioSocketChannel`, `EpollSocketChannel`, and `KQueueSocketChannel` all support TCP client programming through Netty's interfaces. Sharing `ChannelHandler`, `ChannelPipeline`, and `ChannelFuture` does not mean the channel's runtime class works with any event loop.

You can program against interfaces in **business code**:

~~~java
void sendGreeting(Channel channel) {
    channel.writeAndFlush("hello\n");
}
~~~

However, the **bootstrap/configuration** layer must decide the concrete runtime-compatible classes. Separating transport selection from business handlers allows one codebase to run across NIO and native transports with minimal protocol logic changes.

## 4. Native Transport Must Be Available on the Running JVM

For epoll and kqueue, select those classes only after checking native transport availability:

~~~java
boolean epollAvailable = Epoll.isAvailable();
boolean kqueueAvailable = KQueue.isAvailable();

if (!epollAvailable) {
    Throwable reason = Epoll.unavailabilityCause();
    // Log error with context; avoid exposing sensitive info.
}
if (!kqueueAvailable) {
    Throwable reason = KQueue.unavailabilityCause();
}
~~~

`isAvailable()` checks whether native transport can be used in the current environment. The result depends on the OS, CPU architecture, Netty modules, JNI libraries/classifiers, packaging, and runtime conditions.

**Do not infer solely from the OS name:**

~~~java
// Insufficient to conclude that epoll can be used:
boolean looksLikeLinux =
    System.getProperty("os.name").toLowerCase().contains("linux");
~~~

Linux on a developer laptop might support epoll while a deployment image lacks the proper native classifier. Likewise, kqueue should only be used when `KQueue.isAvailable()` actually returns `true`.

A startup policy should offer three modes:

- **`auto`:** prefer native when available and valid; otherwise select NIO and log the fallback.
- **`nio`:** explicitly choose NIO, convenient for cross-platform portability, testing, or troubleshooting.
- **`epoll` / `kqueue`:** require the specific native transport and fail startup with the root cause if unavailable.

Do not **swallow every initialization/bind exception** and fall back to NIO: occupied-port errors, misconfigurations, or application bugs are unrelated to native availability and must be surfaced accurately.

### 4.1. Is the Classpath Enough to Use Native Transport?

No. Even if code compiles against `EpollSocketChannel.class`, the JVM may still lack the native library file or fail to load JNI for the running architecture.

Relevant artifacts in Netty 4.1.x can include:

~~~text
netty-transport
netty-transport-classes-epoll
netty-transport-native-epoll + classifier such as linux-x86_64
netty-transport-classes-kqueue
netty-transport-native-kqueue + classifier such as osx-aarch_64
~~~

Verify module splits and classifiers against your **exact Netty version**; keep all Netty module versions aligned to avoid compatibility issues. On Linux ARM64, pick the architecture-matched artifact rather than forcing `linux-x86_64`. For multi-arch images, test each variant on the real runtime.

**Important limitation of the code example below:** the code directly references epoll/kqueue classes, so the **Java classes** for those transports must exist on the classpath, even when native JNI binaries are only present in certain environments. If a transport's Java module/library is not packaged at all, `NoClassDefFoundError` can occur; place probes/selection in an optional integration module or use an appropriate class-loading mechanism. `isAvailable()` cannot resolve missing Java classes required by the program to run.

## 5. Designing Consistent Transport Selection

Instead of choosing `EventLoopGroup` and `Channel` separately in many places, centralize them in a **single** configuration helper that knows:

1. The name of the chosen transport;
2. Which class instantiates boss and worker groups;
3. Which class serves as the TCP listener;
4. Which class serves as the TCP client;
5. Which class serves for UDP datagrams.

The example below uses Netty 4.1.x and Java 11+, illustrating the three main transports. This class **does not open connections itself**; it only picks consistent class pairs for bootstrap.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;

import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.socket.nio.NioDatagramChannel;

import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.epoll.EpollDatagramChannel;

import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.kqueue.KQueueSocketChannel;
import io.netty.channel.kqueue.KQueueDatagramChannel;

import java.util.Locale;

public final class TransportChoice {
    public enum Kind { NIO, EPOLL, KQUEUE }

    private final Kind kind;

    private TransportChoice(Kind kind) {
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }

    public static TransportChoice select(String requestedMode) {
        String mode = requestedMode.trim().toLowerCase(Locale.ROOT);

        switch (mode) {
            case "nio":
                return new TransportChoice(Kind.NIO);

            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "Epoll is required but unavailable",
                        Epoll.unavailabilityCause()
                    );
                }
                return new TransportChoice(Kind.EPOLL);

            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "KQueue is required but unavailable",
                        KQueue.unavailabilityCause()
                    );
                }
                return new TransportChoice(Kind.KQUEUE);

            case "auto":
                if (Epoll.isAvailable()) {
                    return new TransportChoice(Kind.EPOLL);
                }
                if (KQueue.isAvailable()) {
                    return new TransportChoice(Kind.KQUEUE);
                }

                // Production: use a logger and record the appropriate cause.
                System.err.println(
                    "Native transport unavailable; using Java NIO. "
                    + "epoll=" + Epoll.unavailabilityCause()
                    + ", kqueue=" + KQueue.unavailabilityCause()
                );
                return new TransportChoice(Kind.NIO);

            default:
                throw new IllegalArgumentException(
                    "Unknown transport mode: " + requestedMode
                );
        }
    }

    public EventLoopGroup newGroup(int numberOfThreads) {
        switch (kind) {
            case EPOLL:
                return new EpollEventLoopGroup(numberOfThreads);
            case KQUEUE:
                return new KQueueEventLoopGroup(numberOfThreads);
            case NIO:
                return new NioEventLoopGroup(numberOfThreads);
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends ServerChannel> tcpServerChannel() {
        switch (kind) {
            case EPOLL:
                return EpollServerSocketChannel.class;
            case KQUEUE:
                return KQueueServerSocketChannel.class;
            case NIO:
                return NioServerSocketChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends Channel> tcpClientChannel() {
        switch (kind) {
            case EPOLL:
                return EpollSocketChannel.class;
            case KQUEUE:
                return KQueueSocketChannel.class;
            case NIO:
                return NioSocketChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends Channel> udpChannel() {
        switch (kind) {
            case EPOLL:
                return EpollDatagramChannel.class;
            case KQUEUE:
                return KQueueDatagramChannel.class;
            case NIO:
                return NioDatagramChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }
}
~~~

### 5.1. Why Does This Design Prevent Mixing Transports?

Suppose `TransportChoice.select("epoll")` is chosen. `newGroup(...)`, `tcpServerChannel()`, `tcpClientChannel()`, and `udpChannel()` all return epoll-family classes. If `isAvailable()` fails under a mandatory mode, the program halts **before** creating an incompatible group.

In `auto` mode, the code selects an available native transport and pairs consistent classes. That is an **application policy**, not a Netty mechanism that auto-switches transports for every `Bootstrap`.

Checking `Epoll.isAvailable()` or `KQueue.isAvailable()` verifies native loader capability. It does not guarantee the listener can bind a port or a client can connect. You must still test real I/O operations.

### 5.2. Do Not Rely on Internal Channel Distribution Algorithms Within a Group

An `EventLoopGroup` distributes multiple channels across its member event loops, commonly in a round-robin fashion in standard implementations. You should not try to predict "which exact event loop the fifth Channel lands on" and rely on it for business logic.

Once registered, a channel typically remains pinned to its event loop. One event loop can serve many channels; a blocking handler on one channel will slow down other channels on the same loop regardless of whether the transport is NIO or epoll/kqueue.

## 6. Using TransportChoice with a TCP Server

A TCP server needs two event loop groups: **boss** for listener/accept and **workers** for child connections. Pick the same transport configuration for both groups and the parent channel.

~~~java
TransportChoice selected = TransportChoice.select(
    System.getProperty("app.transport", "auto")
);

EventLoopGroup boss = selected.newGroup(1);
EventLoopGroup workers = selected.newGroup(4);
Channel serverChannel = null;

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(selected.tcpServerChannel())
        .option(ChannelOption.SO_BACKLOG, 128)
        .childOption(ChannelOption.TCP_NODELAY, true)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline()
                    .addLast(new LineBasedFrameDecoder(4096))
                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                    .addLast(new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String request) {
                            // Fast processing on the worker EventLoop.
                            ctx.writeAndFlush("echo: " + request + "\n")
                               .addListener(
                                   ChannelFutureListener.CLOSE_ON_FAILURE);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable cause) {
                            ctx.close();
                        }
                    });
            }
        });

    serverChannel = bootstrap.bind("127.0.0.1", 9000)
        .sync().channel();

    System.out.println(
        "transport=" + selected.kind()
        + ", listenerClass=" + serverChannel.getClass().getName()
        + ", listenerLoop=" + serverChannel.eventLoop()
            .getClass().getName()
    );

    serverChannel.closeFuture().sync();
} finally {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }

    boss.shutdownGracefully().syncUninterruptibly();
    workers.shutdownGracefully().syncUninterruptibly();
}
~~~

This snippet is the bootstrap portion of a program, assumed to live in a method declaring `InterruptedException`, with imports from `io.netty.bootstrap`, `io.netty.channel`, `io.netty.channel.socket`, `io.netty.handler.codec`, and `java.nio.charset.StandardCharsets`; `TransportChoice` is the class from Section 5.

**Points to observe:**

- `ServerBootstrap.channel(...)` selects the parent class; accepted children are created by the transport compatible with the listener class.
- `ChannelInitializer<SocketChannel>` receives the child socket via a common interface, so handlers/codecs remain largely unchanged when switching NIO ↔ native.
- `option(SO_BACKLOG)` applies to the parent; `childOption(TCP_NODELAY)` applies to child TCP sockets.
- The listener binds to loopback for testing rather than exposing itself directly to external networks.
- `bind(...).sync()` is a blocking call from the startup management thread. **Never** call `sync()` on a future tied to an event loop from a callback running on that loop.
- `shutdownGracefully()` releases the groups. A production application must still track and drain/close active child connections when shutting down; closing the listener does not automatically finish all child work.

The example only echoes lines and caps frame length at 4096 bytes so **TCP byte streams** are not confused with messages. When changing transports, requirements around codecs, `ByteBuf`, backpressure, TLS, authentication, and resource management **remain unchanged**.

## 7. Using TransportChoice with a TCP Client

A TCP client must also choose a compatible event loop group and socket channel. Unlike a server listener, a client starts with `Bootstrap` and `connect()`:

~~~java
TransportChoice selected = TransportChoice.select("auto");
EventLoopGroup group = selected.newGroup(2);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(selected.tcpClientChannel())
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .handler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline()
                    .addLast(new LineBasedFrameDecoder(4096))
                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                    .addLast(new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String response) {
                            // No blocking processing here.
                            System.out.println("response=" + response);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable error) {
                            ctx.close();
                        }
                    });
            }
        });

    Channel channel = bootstrap.connect("127.0.0.1", 9000)
        .sync().channel();

    System.out.println(
        "clientClass=" + channel.getClass().getName()
        + ", eventLoop=" + channel.eventLoop().getClass().getName()
    );

    channel.writeAndFlush("hello\n")
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

    // In a real app, manage lifecycle according to the protocol.
    channel.closeFuture().sync();
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
~~~

Like the server example, this is a method body with appropriate imports meant primarily to illustrate bootstrapping. `System.out.println` inside the callback is only for learning observation; synchronous logging in handlers can block the event loop. For the test program to exit, either client or server must close the channel per protocol; `closeFuture().sync()` on the main thread waits as long as the connection remains open.

### 7.1. A Client Must Not Use a Server Channel

A misconfiguration:

~~~java
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(NioServerSocketChannel.class); // Wrong role.
~~~

`NioServerSocketChannel` is for listeners, not a normal TCP client socket for `connect()`. Choose `NioSocketChannel`, `EpollSocketChannel`, or `KQueueSocketChannel` for clients.

### 7.2. Both Ends of the Network Can Use Different Transports

A TCP client using NIO can connect to a TCP server using epoll, kqueue, or another networking stack. Client and server **do not need the same internal transport**; what must match are the TCP protocol, address/port, framing/codec, TLS, and message conventions.

**The "matching pair" rule applies only inside each application**: an application's `EventLoopGroup` and `Channel` must be compatible. Do not confuse this with two different machines needing to use the same Java classes.

## 8. Using TransportChoice with UDP

For UDP, choose `Bootstrap` with a transport-compatible datagram channel. Datagram handlers receive `DatagramPacket` with sender address and content:

~~~java
TransportChoice selected = TransportChoice.select("auto");
EventLoopGroup group = selected.newGroup(1);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(selected.udpChannel())
        .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, DatagramPacket packet) {
                ByteBuf request = packet.content();

                // Brief read on the EventLoop.
                // Must enforce datagram limits and validate input.
                String text = request.toString(StandardCharsets.UTF_8);

                ByteBuf response = Unpooled.copiedBuffer(
                    "echo: " + text, StandardCharsets.UTF_8
                );

                ctx.writeAndFlush(
                    new DatagramPacket(response, packet.sender())
                ).addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }

            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                ctx.close();
            }
        });

    Channel channel = bootstrap.bind("127.0.0.1", 9001)
        .sync().channel();

    System.out.println(
        "udpChannelClass=" + channel.getClass().getName()
    );

    channel.closeFuture().sync();
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
~~~

Required imports: `Bootstrap`, `Channel`, `EventLoopGroup`, `SimpleChannelInboundHandler`, `ChannelHandlerContext`, `ChannelFutureListener`, `DatagramPacket`, `ByteBuf`, `Unpooled`, and `StandardCharsets`; `TransportChoice` is the class from Section 5.

**Important rules:**

- UDP has no listener/accepted children like TCP. A single datagram channel can receive from many peers.
- The handler sends replies to `packet.sender()`; if using `packet.recipient()`, understand that it is the destination address of the received datagram, not the peer to echo to.
- `SimpleChannelInboundHandler<DatagramPacket>` releases the inbound message automatically after the callback by default. Do not store `packet.content()` for asynchronous use after the callback without `retain()` or copying.
- The `response` buffer is passed into the outbound `DatagramPacket`; do not release the same buffer yourself right after `writeAndFlush` once Netty has taken ownership of the outbound message.
- UDP can drop, duplicate, or reorder datagrams. Native transport does not add delivery guarantees like TCP.
- In real environments, avoid echoing unauthenticated traffic on the public Internet due to traffic amplification risks; this example binds to loopback for learning purposes only.

## 9. Verifying Which Channel Class Actually Runs

An `auto` config might print `Epoll.isAvailable() == true` while initialization code picks NIO on another branch. Therefore, verify **after bind/connect succeeds**:

~~~java
Channel channel = ...;

System.out.println("Channel=" + channel.getClass().getName());
System.out.println(
    "EventLoop=" + channel.eventLoop().getClass().getName()
);
System.out.println(
    "local=" + channel.localAddress()
    + ", remote=" + channel.remoteAddress()
);
~~~

For a TCP server, the listener is the parent channel; to verify the **actual child class**, temporarily print once in `ChannelInitializer<SocketChannel>` or a test handler:

~~~java
@Override
protected void initChannel(SocketChannel child) {
    System.out.println(
        "child=" + child.getClass().getName()
        + ", loop=" + child.eventLoop().getClass().getName()
    );
    // Continue configuring pipeline.
}
~~~

At very early initialization moments, the channel may not yet be registered. When you need to be sure `eventLoop()` is ready, observe it in `channelRegistered` or `channelActive`; do not assume every initializer always executes after registration on all startup paths.

**Do not use `System.out.println` as production logging per connection/request.** In real applications, use controlled loggers/metrics, avoid blocking I/O, and avoid logging sensitive addresses or payloads unnecessarily.

### 9.1. Smoke Tests for the Three Bootstrap Types

| Bootstrap Type | Operations to Test | Evidence to Collect |
|---|---|---|
| TCP server | Bind port, client connects, send/receive a frame | Listener class, child class, valid response |
| TCP client | Connect to test listener, send frame, receive response | Client class, `connectFuture` outcome, response |
| UDP | Bind datagram channel, send/receive at least one datagram | Datagram channel class, matching sender/recipient |
| NIO fallback | Re-run the same protocol in `nio` mode | NIO group/channel and tests still pass |
| Mandatory native | Run `epoll`/`kqueue` mode on supported OS | Probe succeeds, native class used, and I/O test PASSes |

Initial runs can use `127.0.0.1` and an ephemeral port (bind port `0` in integration tests so the OS chooses a free port). In CI/containers, run inside the **exact runtime image** intended for deployment; the same binary can behave differently across CPU architectures or missing native libraries.

### 9.2. Testing Failures When Choosing the Wrong Transport Class

A thorough smoke test should verify **failure paths**:

1. Intentionally run `epoll` mode on an unsupported environment; startup must fail clearly rather than silently falling back to NIO.
2. Run `nio` mode when native is available; the channel must still be NIO.
3. Run `auto` in an environment without native support; verify NIO fallback is chosen and the reason is logged.
4. Intentionally pair `EpollEventLoopGroup` with `NioSocketChannel` in an isolated test; verify a registration error is reported and resources are closed.
5. Switch transports while keeping framing/codecs unchanged; test TCP split frames, UDP datagrams, and TLS handshakes if used.

Do not depend on exact exception message wording across Netty versions. Verify error semantics, selected transport class, and cleanup; diagnostics should preserve the cause chain.

## 10. Common Pitfalls When Choosing Channel Classes

| Symptom | Common Cause | Fix |
|---|---|---|
| `IllegalStateException` or Channel registration error | `NioSocketChannel` paired with `EpollEventLoopGroup` or vice versa | Match the group/channel pair and test bind/connect |
| `NoClassDefFoundError` for epoll/kqueue classes | Missing transport Java module on runtime classpath | Check dependency tree and deployment artifacts |
| `UnsatisfiedLinkError` using native | Missing/wrong JNI library, classifier, or ABI | Inspect `unavailabilityCause()` and OS/CPU/libc architecture |
| `isAvailable() == true` yet `NioSocketChannel` still appears | Bootstrap logic selects NIO or mode config is overridden | Log selected mode and actual channel class |
| `ClassCastException` handling accepted child | Casting child to a transport-specific subclass | Use `io.netty.channel.socket.SocketChannel` as the interface |
| TCP client fails to connect | Using server channel or wrong address/port | Use client socket channel, inspect connect future cause |
| UDP receives no datagrams | Using TCP channel, wrong bind address, or wrong message type in handler | Use matching DatagramChannel and handle `DatagramPacket` |
| Fails only on ARM64/container | Wrong native classifier or stripped resources during packaging | Build/test on target image/architecture and inspect classpath |
| Bind succeeds but frames aren't read | Pipeline/codec/framing error, unrelated to transport | Check input decoder, frame bounds, handlers, and TLS |
| Memory grows when clients read slowly | Unbounded outbound queue, `ByteBuf` retained too long | Apply watermarks, backpressure, proper reference counting |
| Loop lags | Blocking handler or heavy computation | Offload work, throttle load, measure event loop latency |

### 10.1. Do Not Catch Everything and Fall Back

A pattern that easily hides real bugs:

~~~java
try {
    // Any error when binding with native...
} catch (Throwable ignored) {
    // ...falls back to NIO.
}
~~~

This can mask an occupied port, missing bind permissions, race conditions, or severe system errors. A better policy:

- When **the native probe is unavailable** in `auto` mode, pick NIO before initializing groups.
- When `epoll`/`kqueue` mode is mandatory, fail startup with the cause.
- Once a transport is chosen and bind/connect fails, return the error with context for operators; retry/fallback only under an explicit policy tailored to that error class.

### 10.2. Event Loop Count Does Not Fix Transport Mismatches

Changing `new NioEventLoopGroup(2)` to `new NioEventLoopGroup(8)` alters I/O thread count, but still will not let `EpollSocketChannel` register validly with an NIO group. Choosing compatible classes is a **configuration requirement**, while thread sizing is a separate performance decision.

## 11. Connection to EventLoop, Codecs, ByteBuf, and TLS

The transport selection decision usually sits at the **application initialization boundary**, while the business pipeline should use Netty's abstract APIs.

~~~mermaid
flowchart TB
    A["Mode config: auto/nio/epoll/kqueue"] --> B["Probe native availability"]
    B --> C["Select TransportChoice"]
    C --> D{"Endpoint type"}
    D -->|"TCP server"| E["ServerBootstrap + matching ServerChannel"]
    D -->|"TCP client"| F["Bootstrap + matching SocketChannel"]
    D -->|"UDP"| G["Bootstrap + matching DatagramChannel"]
    E --> H["Same-transport EventLoopGroup"]
    F --> H
    G --> H
    H --> I["Pipeline: TLS/codec/handler"]
    I --> J["I/O: ChannelFuture, ByteBuf, backpressure"]
~~~

### 11.1. Pipelines Are Largely Independent of Transport Classes

Handlers like `LengthFieldBasedFrameDecoder`, `StringDecoder`, `SslHandler`, custom codecs, and business handlers typically build on the `ChannelHandler` interfaces. Hence, a semantically sound TCP pipeline can be reused between NIO and native for the same protocol, aside from transport-specific APIs or socket options.

**Changing transport does not replace framing:** TCP remains a byte stream, where one read is not guaranteed to be one message. For UDP, handlers still receive datagrams and must validate message length/structure properly.

### 11.2. ByteBuf Still Requires Ownership and Reference Counting

Netty uses `ByteBuf` across I/O paths. If a handler keeps a buffer after the callback ends, it must use `retain()`/`release()` or make a copy per ownership rules. `SimpleChannelInboundHandler<ByteBuf>` auto-releases received messages by default; forwarding a message without lifecycle management leads to leaks or use-after-release errors.

Native transports do not "automatically fix" reference-count leaks. You must test handlers, codecs, and error paths, where `EmbeddedChannel` helps test the pipeline independently of real sockets.

### 11.3. TLS Does Not Enable Automatically When Switching to Native

`SslHandler` works in a TCP channel pipeline when properly configured regardless of whether the transport is NIO or native. Native epoll/kqueue does not mean TLS is automatically encrypted by a native SSL engine; those are separate concerns.

The application must configure certificates/trust, require mTLS if needed, set handshake timeouts, and define error policies. TCP `channelActive` does not mean the TLS handshake has finished and the client is authenticated.

### 11.4. Avoid Blocking the Event Loop and Design Backpressure

One worker `EventLoop` can serve many child channels. Whether using NIO or epoll/kqueue, callbacks blocking on JDBC, `Thread.sleep()`, or slow synchronous service calls slow down all connections on that loop.

`Channel.isWritable()`, `channelWritabilityChanged()`, `WRITE_BUFFER_WATER_MARK`, bounded queues, and load-shedding strategies remain essential. Choosing native transport may shift I/O performance characteristics, but it does not replace application-layer backpressure.

## 12. Practical Selection Guide Across Deployment Environments

| Environment | Starting Point | What to Verify |
|---|---|---|
| Windows laptop, simple TCP/UDP app | NIO | Bind/connect behavior, codecs, TLS |
| Linux x86-64, version-matched native JNI | Probe epoll, select epoll or NIO per policy | `Epoll.isAvailable()` and actual listener/client classes |
| Linux ARM64/container | Probe epoll after packaging matching architecture | ARM64 native classifier, image, runtime smoke test |
| macOS on developer machine | Probe kqueue | `KQueue.isAvailable()`, classifier, channel classes |
| Multi-OS CI | `auto` mode and separate `nio` tests | Clear fallback, identical protocol logic |
| Production requiring native per measured SLA | Mandatory mode | Fail startup if unmet, monitor selected transport |

Do not claim native is always faster than Java NIO. To compare, measure under an equivalent workload: connection count, message rate, frame size, TLS mode, CPU/memory limits, direct-memory pressure, queues, p95/p99 latency, and throughput. An accurate transport class configuration is a prerequisite for valid testing, **not a benchmark result**.

## 13. Practice Exercises

### Exercise 1 — Match the Pair

Fill in the missing class for each scenario:

1. TCP server on Java NIO: `NioEventLoopGroup` + __________.
2. TCP client on Linux epoll (available): `EpollEventLoopGroup` + __________.
3. UDP endpoint on macOS kqueue (available): `KQueueEventLoopGroup` + __________.
4. NIO TCP server using boss/worker: listener __________, accepted child usually __________.
5. Windows TCP client without epoll/kqueue: `Bootstrap` + __________ + __________.

**Hint:** use the table in Section 2; distinguish server listener, client socket, and datagram channel.

### Exercise 2 — Fix a Misconfiguration

Code snippet:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(EpollSocketChannel.class)
    .handler(myHandler);

bootstrap.connect("127.0.0.1", 9000);
~~~

State: (a) the root cause of the error, (b) two valid fixes if the environment supports native transport, (c) how to observe the actual class after connect succeeds, (d) where to shut down the group and why not to call `sync()` on an event loop.

### Exercise 3 — Design `auto` and Mandatory Modes

A TCP service deploys on Linux x86-64, Linux ARM64, and Windows. Write the rules for:

- When should epoll be selected?
- When must NIO be selected?
- What must mandatory `epoll` mode do when unavailable?
- How do you avoid hardcoding an incompatible native classifier?
- What information should be logged to prove native transport is actually running?

### Exercise 4 — TCP and UDP in the Same Application

A gateway needs a TCP server for receiving commands and a UDP receiver for collecting telemetry. List the bootstrap, channel class, and group needed for each endpoint when runtime selects Java NIO. If runtime selects epoll, indicate which classes must change. Explain why a UDP peer does not get its own accepted child channel.

### Exercise 5 — Write a Smoke Test

Design an integration test that opens a TCP listener on an ephemeral port, creates a real client, and sends a length-prefixed or newline-delimited frame. The test must:

1. Confirm bind future and connect future succeed;
2. Verify parent/child/client classes match the profile;
3. Confirm the decoder and reply behave properly;
4. Close connections/groups in `finally`;
5. Repeat using NIO and an available native transport on the test platform.

**Distinction:** `EmbeddedChannel` is great for testing pipeline logic, but it does not prove an `EventLoopGroup`–`Channel` combination can register with real sockets; that requires an integration test.

## 14. Pre-Deployment Checklist

- [ ] Identified whether the endpoint is a TCP listener, TCP client, or UDP datagram.
- [ ] Selected `ServerBootstrap` or `Bootstrap` according to the role.
- [ ] Paired `EventLoopGroup` and `Channel` from the same transport; for TCP servers, both boss and worker match parent/child.
- [ ] Verified `Epoll.isAvailable()`/`KQueue.isAvailable()` at runtime when selecting native.
- [ ] Matched OS/CPU, JNI classifier, classpath, and Netty version in the deployment artifact.
- [ ] Established clear `auto`, `nio`, and mandatory native policies without masking bind/connect errors.
- [ ] Logged the mode and actual `Channel`/`EventLoop` classes after bind/connect.
- [ ] Tested TCP/UDP with real sockets, NIO fallback, and native-unavailable failure paths.
- [ ] Implemented framing, codecs, TLS, and authentication at the appropriate protocol layers.
- [ ] Managed `ByteBuf`/reference counting, backpressure, timeouts, and queue limits.
- [ ] Avoided blocking calls on the event loop; planned shutdown of groups and child channels.

**Key takeaway:** **Transport, EventLoopGroup, and Channel class must be selected as a compatible set**. Use `ServerBootstrap` with a server channel for TCP listeners, `Bootstrap` with a socket channel for TCP clients, and a datagram channel for UDP; verify native availability before choosing epoll/kqueue and inspect the actual runtime classes after startup. Once the bootstrap layer is sound, the pipeline/codec layer can focus on protocol logic, security, and resource management rather than debugging Channel registration failures caused by misconfiguration.
