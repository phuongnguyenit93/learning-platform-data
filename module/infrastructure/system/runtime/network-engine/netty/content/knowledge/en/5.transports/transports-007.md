# Configuring Socket Options by Transport Support Scope

> **Chapter:** Transport  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, working with EventLoop, Channel, pipeline handlers, codecs, TCP/UDP, ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing.

When migrating a Netty server from Java NIO to Linux epoll or macOS kqueue, replacing only `Channel` and `EventLoop` classes is not enough. Options such as `SO_BACKLOG`, `TCP_NODELAY`, `SO_REUSEPORT`, `TCP_CORK`, or `IP_MULTICAST_TTL` have **different scopes of applicability**: some belong to the listening socket, some to established TCP connections, some to UDP sockets, and some solely to native transports. Certain option constants exist in `ChannelOption` yet **are not supported by every Channel type**.

Making the right choice requires answering four questions simultaneously: **Are you using TCP or UDP? Is this the server socket, accepted socket, or client socket? Are you using NIO, epoll, kqueue, or io_uring? Do the actual running OS and Netty version support that feature?**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ServerBootstrap.option(...)`, `ServerBootstrap.childOption(...)`, and `Bootstrap.option(...)`.
2. Choose appropriate TCP/UDP socket configurations for `Nio*Channel`, `Epoll*Channel`, `KQueue*Channel`, and `IoUring*Channel`.
3. Understand the function and limits of `SO_BACKLOG`, `SO_REUSEADDR`, `SO_REUSEPORT`, `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `AUTO_READ`, and `WRITE_BUFFER_WATER_MARK`.
4. Conditionally use native options such as `TCP_CORK`, `TCP_QUICKACK`, `TCP_NOPUSH`, and `io_uring` features.
5. Verify applied options on a Channel and tune based on test results instead of assuming all kernels behave identically.

## 2. Four Layers of Configuration Decisions

~~~mermaid
flowchart TD
    A["Application requirements"] --> B{"Protocol?"}
    B -->|TCP| C["Listening socket / accepted child / client"]
    B -->|UDP| D["DatagramChannel"]
    C --> E{"Transport?"}
    D --> E
    E -->|Java NIO| F["Nio*Channel + JDK/OS socket options"]
    E -->|Linux epoll| G["Epoll*Channel + Linux native options"]
    E -->|BSD/macOS kqueue| H["KQueue*Channel + BSD native options"]
    E -->|Linux io_uring| I["IoUring*Channel + kernel/native features"]
    F --> J["Apply matching ChannelOption / ChannelConfig"]
    G --> J
    H --> J
    I --> J
    J --> K["Read back config and test behavior"]
~~~

A `ChannelOption<T>` is a **typed configuration key**; the object deciding whether to accept that key is the Channel's actual `ChannelConfig`. `ChannelOption.SO_KEEPALIVE` exists in the API but is meaningless on a listening socket that has no TCP connection; conversely, `SO_BACKLOG` only relates to the listening socket and does not control a client's write queue.

Distinguish three layers below:

| Layer | Examples | What to understand |
| --- | --- | --- |
| **Socket/kernel** | `SO_SNDBUF`, `SO_RCVBUF`, `TCP_NODELAY`, `SO_KEEPALIVE` | Configures TCP/IP mechanisms and OS-level buffers. |
| **Netty Channel** | `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`, `CONNECT_TIMEOUT_MILLIS` | Configures I/O lifecycle, Netty queues, and read/write invocation behavior. Does not necessarily correspond directly to a `setsockopt`. |
| **Application/protocol** | Frame sizes, heartbeats, read timeouts, TLS handshake timeouts, business queues | Must be implemented with handlers/codecs/application policies; cannot be replaced by a socket option. |

**Important rule:** An option being declared in a class does not mean **every** socket of that transport accepts it. You must check both the **Channel type** and **kernel support**.

## 3. Distinguishing option, childOption, and Bootstrap

### TCP server: two distinct Channel types

When using `ServerBootstrap`, Netty manages a **parent Channel** for `bind/listen/accept` and **child Channels** created after each accept:

~~~mermaid
flowchart LR
    SB["ServerBootstrap"] --> P["Parent: NioServerSocketChannel<br/>bind/listen/accept"]
    P --> C1["Child: NioSocketChannel<br/>TCP connection A"]
    P --> C2["Child: NioSocketChannel<br/>TCP connection B"]
    P --> C3["Child: NioSocketChannel<br/>TCP connection C"]
    O["option(...)"] -.-> P
    CO["childOption(...)"] -.-> C1
    CO -.-> C2
    CO -.-> C3
~~~

| Method | Applies to | Examples |
| --- | --- | --- |
| `ServerBootstrap.option(...)` | **Parent/listening Channel**, before bind. | `SO_BACKLOG`, `SO_REUSEADDR`, `SO_RCVBUF`; some native options for listener sockets. |
| `ServerBootstrap.childOption(...)` | **Each accepted TCP Channel**. | `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`. |
| `Bootstrap.option(...)` | **The Channel created by Bootstrap**, such as a TCP client or UDP socket. | TCP client: `CONNECT_TIMEOUT_MILLIS`, `TCP_NODELAY`. UDP: `SO_BROADCAST`, `SO_RCVBUF`. |

**Common mistake example:**

~~~java
// Wrong scope: SO_BACKLOG belongs to listening socket, not TCP child.
server.childOption(ChannelOption.SO_BACKLOG, 512);

// Correct: applied before parent binds.
server.option(ChannelOption.SO_BACKLOG, 512);

// TCP_NODELAY applies to each accepted connection.
server.childOption(ChannelOption.TCP_NODELAY, true);
~~~

When an option is inappropriate, Netty may log an unsupported-option warning, ignore it, or fail during setup depending on the Channel/transport/Netty version. **Do not rely on the absence of an exception to conclude an option took effect.**

### TCP client

~~~java
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ClientInitializer());
~~~

This is an illustrative configuration snippet; `group` and `ClientInitializer` are provided by the application. `CONNECT_TIMEOUT_MILLIS` is a connection-establishment timeout tracked by Netty, **not** a data-read timeout after connecting. To control idle reading/writing or business timeouts, use appropriate handlers such as `ReadTimeoutHandler`, `IdleStateHandler`, and application timeout logic.

## 4. Matrix of Common Options by Socket Type

| Option | TCP listener (parent) | TCP accepted/client | UDP socket | Meaning / limits |
| --- | --- | --- | --- | --- |
| `SO_BACKLOG` | **Yes** | No | No | Pending connection queue length on listening socket, capped by kernel. Not maximum concurrent connections. |
| `SO_REUSEADDR` | Yes | Applicable depending on socket/OS | Yes | Adjusts OS address bind/reuse rules. **Does not replace `SO_REUSEPORT`**. |
| `SO_REUSEPORT` | Yes when supported by transport/OS | Not a default choice for connected sockets | Yes when supported by transport/OS | Allows multiple sockets to bind the same address/port per OS rules. Verify native or specific NIO/JDK support. |
| `SO_RCVBUF` | Yes | Yes | Yes | Socket receive buffer size; kernel may adjust/cap. |
| `SO_SNDBUF` | Not a typical listener option | Yes | Yes | Socket send buffer size; **distinct** from Netty's outbound queue. |
| `TCP_NODELAY` | No | Yes | No | Disables Nagle's algorithm to lower latency of small writes; may increase segment count. |
| `SO_KEEPALIVE` | No | Yes | No | Enables OS TCP keepalive; does not replace business heartbeats. |
| `ALLOW_HALF_CLOSURE` | No | Yes | No | Netty policy when peer closes its sending side of TCP while the other direction stays active. |
| `CONNECT_TIMEOUT_MILLIS` | Not used for accept | **TCP client before connect** | Usually inapplicable for connectionless UDP | Netty connect operation timeout, not a read timeout. |
| `SO_BROADCAST` | No | No | Yes | Allows sending IPv4 broadcasts; OS and network may restrict. |
| `IP_MULTICAST_TTL`, `IP_MULTICAST_IF`, `IP_MULTICAST_LOOP_DISABLED` | No | No | Yes, when stack supports | Multicast options; separate group join/leave operations required. |
| `AUTO_READ` | Yes but consider accept impact | Yes | Yes | Netty automatically continues reading; disable to throttle input. |
| `WRITE_BUFFER_WATER_MARK` | Little meaning for listener | Yes | Yes for Channels with matching outbound buffer | Thresholds reflecting writability of **Netty outbound buffer**; does not cap all app queues automatically. |

"Yes" means **appropriate intended target**, not a guarantee that the feature is supported by every kernel, JDK, and ChannelConfig version. For instance, `SO_REUSEADDR` exists on TCP clients at the socket level, yet rarely needs tuning; TCP listeners and UDP binds are the typical cases.

### SO_BACKLOG does not cap active connections

~~~java
server.option(ChannelOption.SO_BACKLOG, 512);
~~~

This option affects the queue of connections not yet accepted, whereas accepted connections become separate child Channels. The effective value may be capped by kernel system settings (such as `somaxconn` on Linux). If the application cannot keep up with `accept`, increasing backlog can absorb short connection bursts, yet will not fix a blocked EventLoop or sustained overload.

### SO_REUSEADDR differs from SO_REUSEPORT

- `SO_REUSEADDR` primarily governs bind rules and reusing an address when a socket closes/reopens; behavior depends on the OS.
- `SO_REUSEPORT` (when supported) allows multiple sockets to bind the same address/port under OS rules; used in some multi-listener architectures to distribute traffic.
- Do not enable `SO_REUSEPORT` by default merely wanting faster server restarts. You must verify how the kernel distributes connections, permissions/process ownership, and monitoring across multiple sockets.

## 5. Netty Transports and Option Support

| Transport | Typical platform | TCP/UDP channels | Option extensions |
| --- | --- | --- | --- |
| **Java NIO** | JVM on Windows, Linux, macOS, and supported OSes | `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel` | Common `ChannelOption`; `NioChannelOption.of(SocketOption)` if supported by actual JDK/`NetworkChannel`. |
| **epoll** | Linux, with native JAR matching OS/CPU/libc | `EpollServerSocketChannel`, `EpollSocketChannel`, `EpollDatagramChannel` | `EpollChannelOption` / `UnixChannelOption`: e.g., `SO_REUSEPORT`, `TCP_CORK`, `TCP_QUICKACK`, `TCP_KEEPIDLE`. |
| **kqueue** | Compatible macOS/BSD, with native JAR | `KQueueServerSocketChannel`, `KQueueSocketChannel`, `KQueueDatagramChannel` | `KQueueChannelOption` / `UnixChannelOption`: e.g., `TCP_NOPUSH`, `SO_SNDLOWAT`, `SO_REUSEPORT` when supported by OS. |
| **io_uring** | Compatible Linux/kernel, **Java 9+**, Netty **4.2** native transport | `IoUringServerSocketChannel`, `IoUringSocketChannel`, `IoUringDatagramChannel` | `IoUringChannelOption`: e.g., write zero-copy threshold, buffer groups, plus implemented Linux options; not 1:1 equivalent with epoll. |

Netty 4.2 introduces the `MultiThreadIoEventLoopGroup` API combined with `NioIoHandler`, `EpollIoHandler`, `KQueueIoHandler`, or `IoUringIoHandler`. Classes like `NioEventLoopGroup` / `EpollEventLoopGroup` appear in many Netty 4.1 examples, but with Netty 4.2 you should consult the current API and migration recommendations.

**The triad must match:** **native library** + **IoHandler/EventLoopGroup** + **Channel class**. Never use `EpollServerSocketChannel` with an NIO IoHandler expecting it to auto-switch to NIO. A native transport can be unavailable due to wrong CPU classifier, incompatible libc, restricted kernel/features in containers, or library loading failures.

### Checking availability before creating Channels

~~~java
boolean linuxEpollReady = Epoll.isAvailable();
if (!linuxEpollReady) {
    System.err.println("epoll unavailable: " + Epoll.unavailabilityCause());
}

// Similarly:
// KQueue.isAvailable(), KQueue.unavailabilityCause()
// IoUring.isAvailable(), IoUring.unavailabilityCause()  [Netty 4.2]
~~~

Having the `Epoll` class on the classpath only proves the dependency is present; it **does not prove** the native transport is usable. Verify on the actual OS/container deployed. For io_uring, `IoUring.featureString()` helps inspect available features; do not assume every Linux system supports zero-copy or multishot identically.

## 6. Netty 4.2 Example: Configuring a TCP Server with NIO

This example runs on Java 17 and Netty 4.2, using Java NIO as the transport for cross-platform portability. Socket options target **parent** and **child** accurately; the handler simply echoes bytes to observe behavior:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class NioConfiguredTcpServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Parent: listener, set before bind().
                .option(ChannelOption.SO_BACKLOG, 256)
                .option(ChannelOption.SO_REUSEADDR, true)

                // Child: applied individually to each accepted TCP connection.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.SO_RCVBUF, 64 * 1024)
                .childOption(ChannelOption.SO_SNDBUF, 64 * 1024)
                .childOption(ChannelOption.AUTO_READ, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Inbound auto-releases after callback.
                                    // Outbound keeps an extra reference via retain().
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("TCP listening on port 9000");
            server.closeFuture().sync(); // Wait only on main thread.
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
~~~

**Important observations:**

- `SO_BACKLOG` belongs to parent; `TCP_NODELAY`/`SO_KEEPALIVE` belong to child. Moving an option to the wrong side can make it ineffective.
- `SO_RCVBUF` and `SO_SNDBUF` sizes are **suggestions to the OS**: the kernel may alter or cap them; after bind/accept, read back the values if configuration affects performance.
- `WRITE_BUFFER_WATER_MARK` 32/64 KiB reflects pending data inside Netty: when exceeding the high watermark, `Channel.isWritable()` can turn `false`; when dropping below the low watermark, it can turn `true` again. This **does not make the kernel send buffer 64 KiB**.
- A raw `ByteBuf` echo server is a **byte stream** with no framing. In message-based protocols, add a codec (such as `LengthFieldBasedFrameDecoder`) before business handlers.
- Using `SimpleChannelInboundHandler<ByteBuf>` has auto-release; `retain()` is required when passing `msg` itself outbound. Failing to manage reference counts properly causes leaks or `IllegalReferenceCountException`.

**Quick check:** run the server, use a TCP client (e.g., `nc 127.0.0.1 9000`) to send a line, and observe echoed bytes. Do not use successful echo alone to conclude kernel settings reached exact requested values; perform readback verification and load experiments accordingly.

## 7. Native-Only Options: Linux epoll

Linux epoll provides options absent from standard `ChannelOption` or lacking equivalent semantics on NIO:

| Option | Set on Channel | Purpose / notes |
| --- | --- | --- |
| `EpollChannelOption.SO_REUSEPORT` (inherited from `UnixChannelOption`) | Usually **parent/listener**, can apply to UDP sockets depending on env | Allows multiple sockets to bind the same port; must be applied **before bind**. |
| `EpollChannelOption.TCP_CORK` | TCP client/child | Delays sending some small segments to coalesce data; interacts with `TCP_NODELAY` and flush, latency must be measured. |
| `EpollChannelOption.TCP_QUICKACK` | TCP client/child | Adjusts Linux ACK policy; kernel may reset it after certain events. |
| `EpollChannelOption.TCP_KEEPIDLE`, `TCP_KEEPINTVL`, `TCP_KEEPCNT` | TCP client/child | Tunes Linux keepalive; only meaningful when `SO_KEEPALIVE` is enabled. |
| `EpollChannelOption.TCP_USER_TIMEOUT` | TCP client/child | Bounds time unacknowledged data stays per TCP/kernel; **does not replace** business deadlines. |
| `EpollChannelOption.TCP_DEFER_ACCEPT` | Parent/listener | Linux option affecting when connections are accepted until data/conditions arrive. |
| `EpollChannelOption.UDP_GRO` and `MAX_DATAGRAM_PAYLOAD_SIZE` | UDP epoll when feature available | Optimizes datagram receive; requires handling sizes and packet coalescing properly. |

Example enabling native options solely on **Linux epoll**:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.epoll.EpollChannelOption;

ServerBootstrap linuxServer = new ServerBootstrap()
    .group(epollBoss, epollWorkers)
    .channel(EpollServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)
    .option(EpollChannelOption.SO_REUSEPORT, true) // Only when truly needed.
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(EpollChannelOption.TCP_KEEPIDLE, 60)
    .childHandler(childInitializer);
~~~

This snippet uses variables created elsewhere: `epollBoss` and `epollWorkers` are `MultiThreadIoEventLoopGroup` instances using `EpollIoHandler.newFactory()`, and `childInitializer` is the app's `ChannelInitializer`. You need the native epoll dependency with matching Linux/CPU classifier and must check `Epoll.isAvailable()` **before** selecting this branch. `SO_REUSEPORT` only helps when multiple listeners coordinate to bind a port under OS conditions; a single listener rarely needs it.

**Do not equate every option with flags in Linux `man 7 tcp`.** Netty may expose different subsets across versions, and some flags like `EPOLL_MODE` in Netty 4.2 are deprecated/no-op per Javadoc. Always check the actual `EpollChannelOption` class you package.

## 8. Native-Only Options: macOS/BSD kqueue

With kqueue, selecting Channel and EventLoop is similar, yet **never use `EpollChannelOption`**:

~~~java
// Assumes KQueue.isAvailable() == true and kqueue event loop groups are created.
ServerBootstrap macServer = new ServerBootstrap()
    .group(kqueueBoss, kqueueWorkers)
    .channel(KQueueServerSocketChannel.class)
    .option(ChannelOption.SO_REUSEADDR, true)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childHandler(childInitializer);
~~~

`kqueueBoss`/`kqueueWorkers` must use `KQueueIoHandler.newFactory()`. When genuinely needed and supported by the kernel, kqueue provides settings such as `KQueueChannelOption.TCP_NOPUSH`, `SO_SNDLOWAT`, `SO_ACCEPTFILTER`, and `SO_REUSEPORT` from `UnixChannelOption`. `TCP_NOPUSH` is similar in spirit to coalescing packets, though you should not assume identical semantics to Linux `TCP_CORK`.

If an option exists on epoll and not on kqueue, design **per-transport configuration profiles** instead of trying to force the same option into every pipeline. Having the same name `SO_REUSEPORT` does not mean connection-distribution rules are identical between Linux and macOS; test behavior on the actual deployment platform.

## 9. io_uring on Netty 4.2: Check Features Before Using

`netty-transport-native-io_uring` is an official native transport of **Netty 4.2**; do not reuse old incubator `IOUring*` classes. It requires **Java 9+**, Linux/kernel with io_uring, and the matching native library. Select:

~~~java
// Once IoUring.isAvailable() is confirmed:
EventLoopGroup uringGroup = new MultiThreadIoEventLoopGroup(
    IoUringIoHandler.newFactory());

// TCP client:  IoUringSocketChannel.class
// TCP server:  IoUringServerSocketChannel.class
// UDP:         IoUringDatagramChannel.class
~~~

Specific options may include `IoUringChannelOption.IO_URING_WRITE_ZERO_COPY_THRESHOLD` or `IO_URING_BUFFER_GROUP_ID`. These directly affect how io_uring handles buffers/zero-copy, carrying kernel feature and buffer-management requirements. **Do not set values simply because you saw an option name in Javadoc**; prove the app benefits and handle fallback properly when the kernel lacks support.

`IoUring.featureString()` can provide information about features detected by the transport. Verify `IoUring.isAvailable()`, `unavailabilityCause()`, kernel/container environment, and options actually accepted by ChannelConfig; do not assume every Linux machine supports the exact same options as epoll.

## 10. NIO and JDK SocketOption

Netty NIO provides `NioChannelOption.of(SocketOption)` to map certain `java.net.SocketOption` values supported by Java NIO channels:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.nio.NioChannelOption;
import java.net.StandardSocketOptions;

ChannelOption<Boolean> jdkReusePort =
    NioChannelOption.of(StandardSocketOptions.SO_REUSEPORT);

// Apply only on NIO Channels and JDK/OS that actually support it.
// Listening socket example; must be configured before bind:
ServerBootstrap nioServer = new ServerBootstrap()
    .group(nioBoss, nioWorkers)
    .channel(NioServerSocketChannel.class)
    .option(jdkReusePort, true)
    .childHandler(childInitializer);
~~~

Because `StandardSocketOptions.SO_REUSEPORT` is not guaranteed to work on every platform/JDK, this is a **conditional example**, not a portable configuration. If `SO_REUSEPORT` is not strictly required, keep the NIO profile simple with standard options. When applying options via JDK, final support still depends on `NetworkChannel.supportedOptions()` and the operating system.

Do not use class names as the sole condition. **A sufficiently strict rule** is: matching Channel type + option accepted by config + kernel/JDK actually supports it + application behavior tested.

## 11. UDP: Datagram Configuration Differs from TCP Streams

UDP has no `ServerSocketChannel.accept()`, no Nagle, and no TCP keepalive. Netty uses a `DatagramChannel` to bind a port for sending/receiving datagrams. Each inbound `DatagramPacket` carries payload and peer address; the app must handle timeouts, retries, reordering, or packet loss according to its own protocol.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class NioUdpEcho {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .option(ChannelOption.SO_REUSEADDR, true)
                .option(ChannelOption.SO_BROADCAST, false)
                .option(ChannelOption.SO_RCVBUF, 256 * 1024)
                .option(ChannelOption.SO_SNDBUF, 256 * 1024)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx, DatagramPacket packet) {
                        // packet auto-releases after callback.
                        // Retain content to transfer ownership outbound.
                        ByteBuf response = packet.content().retain();
                        ctx.writeAndFlush(
                            new DatagramPacket(response, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        cause.printStackTrace();
                    }
                });

            Channel channel = bootstrap.bind(9002).sync().channel();
            System.out.println("UDP listening on port 9002");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
~~~

**Meaning:**

- `SO_BROADCAST` only needs enabling when the app **sends broadcasts** and the network permits it; normal UDP unicast does not need it.
- `SO_RCVBUF` partially determines how many datagrams the kernel can buffer when the app falls behind reading; it **does not** dictate the business message size limit.
- Datagrams preserve **packet boundaries**, unlike TCP. Oversized datagrams can be IP-fragmented or truncated/dropped depending on receive setup; test MTU, payload sizes, and packet-loss policies.
- `SO_KEEPALIVE`, `TCP_NODELAY`, `SO_BACKLOG`, and `TCP_FASTOPEN` are TCP concepts, not UDP options.
- If using multicast, configure interface/multicast TTL, enable/disable loopback as needed, and **join/leave groups** via the `DatagramChannel` API; setting `IP_MULTICAST_IF` alone does not join a group.

### UDP multicast and native UDP

For multicast, verify `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP_DISABLED`, and `DatagramChannel.joinGroup(...)` on the specific transport. When switching to epoll/kqueue/io_uring, test **multicast, broadcast, datagram sizes, and GRO/GSO** on that exact transport; do not assume features existing in NIO have identical behavior and APIs on native transports.

## 12. Distinguishing Kernel Buffers, Netty Buffers, and Backpressure

Three buffer layers are often confused:

~~~text
Application / codecs / business queues
                |
                v
Netty outbound buffer
  -> WRITE_BUFFER_WATER_MARK / Channel.isWritable()
                |
                v
Kernel socket send buffer
  -> SO_SNDBUF
                |
                v
Network / peer

Receive path: Network -> SO_RCVBUF (kernel) -> Netty ByteBuf
              -> decoder/pipeline -> application
~~~

| Config | Controls | Does not control |
| --- | --- | --- |
| `SO_SNDBUF` | Socket send buffer capacity per OS rules. | Total bytes the app holds in its own queues, peer processing speed. |
| `SO_RCVBUF` | Socket receive buffer; may be capped or adjusted by kernel. | Decoder frame limits, memory retained by handlers. |
| `WRITE_BUFFER_WATER_MARK` | High/low thresholds marking Netty Channel writability. | Kernel TCP buffer capacity, external queues outside Netty. |
| `AUTO_READ` | Netty automatically issuing reads when ready; can pause input. | Bytes already in socket before disabling read, data peer already sent. |

Example handler throttling reads based on writability:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWrite = ctx.channel().isWritable();
    ctx.channel().config().setAutoRead(canWrite);
    ctx.fireChannelWritabilityChanged();
}
~~~

This is a **bounded sample policy**: if the protocol still needs to receive ACKs/control messages to clear congestion, disabling all reads can cause an application-level deadlock. Production systems typically define clear high/low thresholds, bound business queues, set timeouts, and prioritize control frames. Also handle the case where the Channel closes while `AUTO_READ` is off.

`WRITE_SPIN_COUNT` only affects how many write loop iterations Netty tries before yielding back to the transport's I/O mechanism; increasing it does not automatically increase throughput. Measure CPU, latency, and fairness across Channels before tuning it.

## 13. TCP_NODELAY, TLS, and Timeout Settings

### When is TCP_NODELAY appropriate?

`TCP_NODELAY=true` disables Nagle's algorithm, generally fitting small request/response interactions, real-time messaging, and low-latency protocols. In exchange, the network may transmit more small TCP segments. For bulk transfers or batching, benchmark rather than toggling blindly.

**`TCP_CORK`/`TCP_NOPUSH` are native/OS-specific optimizations** that affect coalescing or delaying segment transmission. They do not replace Netty's `flush()` and must be evaluated alongside `TCP_NODELAY`. Avoid enabling overlapping/conflicting options without understanding OS semantics.

### Keepalive, idle timeout, and TLS are distinct

| Goal | Mechanism |
| --- | --- |
| Detect unresponsive TCP peer at kernel level | `SO_KEEPALIVE`, combined with OS-specific thresholds if needed. |
| Close application connections with no send/receive activity for a period | `IdleStateHandler`/`ReadTimeoutHandler` and application logic. |
| Prevent TCP connect from hanging too long | `CONNECT_TIMEOUT_MILLIS` on client. |
| Bound TLS handshake duration | `SslHandler.setHandshakeTimeoutMillis(...)` or equivalent TLS handler setting. |
| Verify certificates, SNI, ALPN, and security protocol | `SslContext`, `SslHandler`, and TLS/JDK/native provider config. |

TLS settings live on the **pipeline/security layer**, not as TCP socket options. When switching transports, `SslHandler` still requires testing handshakes, ciphers, hostname verification, and ALPN; native epoll does not automatically make a TCP socket into a TLS socket.

## 14. Verifying an Option Was Actually Applied

After a Channel is created, options can be read back via `Channel.config()`:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;

static void logTcpOptions(Channel ch) {
    Integer sndBuf = ch.config().getOption(ChannelOption.SO_SNDBUF);
    Integer rcvBuf = ch.config().getOption(ChannelOption.SO_RCVBUF);
    Boolean noDelay = ch.config().getOption(ChannelOption.TCP_NODELAY);

    System.out.println("channel = " + ch.getClass().getSimpleName());
    System.out.println("SO_SNDBUF = " + sndBuf);
    System.out.println("SO_RCVBUF = " + rcvBuf);
    System.out.println("TCP_NODELAY = " + noDelay);
}
~~~

This function is only meaningful for **TCP child/client Channels**; on a listener or UDP socket, some values may be `null` because they are unsupported. Do not cast or assume them to be non-null.

In Channel-creation code or a dedicated control handler:

~~~java
boolean accepted = ch.config().setOption(ChannelOption.AUTO_READ, false);
if (!accepted) {
    throw new IllegalStateException("Channel does not support AUTO_READ");
}
Boolean actual = ch.config().getOption(ChannelOption.AUTO_READ);
if (!Boolean.FALSE.equals(actual)) {
    throw new IllegalStateException("AUTO_READ did not reach requested value");
}
~~~

`ChannelConfig.setOption(...)` returns a `boolean` indicating whether the config accepted the option. **Yet reading back the desired value is still insufficient to guarantee kernel performance and behavior**: some settings have OS preconditions, must be set before bind, or are capped/adjusted by the kernel. Settings like `TCP_FASTOPEN` must be tested over real connections with matching server/client setup.

### Repeatable verification procedure

1. **Identify the Channel:** log actual class (NIO/epoll/kqueue/io_uring), Netty version, Java version, and kernel/OS/architecture.
2. **Check availability:** native `isAvailable()` and cause if `false`; verify dependencies/classifier match the environment.
3. **Set at the right time:** listener options before `bind()`; TCP client options before `connect()`; child options when accepted Channels are created.
4. **Read back:** call `Channel.config().getOption(...)` on the proper parent/child/client; record effective values rather than inferring from config files.
5. **Measure behavior:** test restarts/binds, concurrent connections, timeouts, small TCP writes, UDP drops, TLS handshakes, and queue growth.
6. **Verify fallback:** when native transport is unavailable, select NIO **with matching EventLoop group and Channel**, and omit native-only options.

**On Linux**, you can complement this with `ss -tin`/`ss -lun` and kernel observation tools to cross-check TCP/UDP state. On Windows/macOS, use equivalent network tools. This is operational verification, not a replacement for Netty readback.

## 15. Designing Per-Transport Configuration Profiles

Instead of scattering OS conditionals across multiple bootstrap classes, group choices into profiles:

~~~text
TCP_PORTABLE_NIO:
  parent: SO_BACKLOG, SO_REUSEADDR
  child:  TCP_NODELAY, SO_KEEPALIVE, WRITE_BUFFER_WATER_MARK

TCP_LINUX_EPOLL:
  base:   compatible goals from TCP_PORTABLE_NIO
  extra:  SO_REUSEPORT (only when multiple listeners are needed)
          TCP_KEEPIDLE/TCP_KEEPINTVL/TCP_KEEPCNT (when SO_KEEPALIVE=true)

TCP_MACOS_KQUEUE:
  base:   compatible goals from TCP_PORTABLE_NIO
  extra:  TCP_NOPUSH (only after verification)

TCP_LINUX_IO_URING:
  base:   compatible goals from TCP_PORTABLE_NIO
  extra:  io_uring features only when feature checks pass

UDP_PORTABLE:
  socket: SO_REUSEADDR, SO_RCVBUF, SO_SNDBUF
  extra:  SO_BROADCAST or MULTICAST only as protocol requires
~~~

**A profile is a policy**, not copying epoll `ChannelOption` objects blindly to NIO or io_uring. Use a builder function for `Bootstrap/ServerBootstrap` that picks the IoHandler/Channel and applies only options supported by that config.

### Pseudocode for fallback strategy

~~~java
// Conceptual example choosing TCP server transport on Netty 4.2.
// Boss/workers creation and cleanup are implemented in the real application.
if (preferEpoll && Epoll.isAvailable()) {
    boss = new MultiThreadIoEventLoopGroup(1, EpollIoHandler.newFactory());
    workers = new MultiThreadIoEventLoopGroup(EpollIoHandler.newFactory());
    serverChannelClass = EpollServerSocketChannel.class;
    // Only in this branch add EpollChannelOption.*
} else {
    boss = new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
    workers = new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
    serverChannelClass = NioServerSocketChannel.class;
    // Only use portable options supported by NIO ChannelConfig.
}
~~~

When using multiple transports in the same process, you can also maintain separate EventLoop groups, but you must clearly design ownership and shut down every group properly on exit. Never retain a hidden `Channel` variable tied to the old transport after falling back.

## 16. Common Errors and Investigation Guide

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Warning of unsupported option, setting has no effect | Option placed on wrong parent/child or rejected by transport/ChannelConfig. | Check `ServerBootstrap.option` vs `childOption`, read back with `getOption`. |
| `SO_BACKLOG=1024` yet connections are rejected under load | Kernel caps backlog, listener cannot accept fast enough, EventLoop blocked, or resources exhausted. | Check accept rate, OS limits, callback durations, and actual load. |
| Two processes cannot bind same port despite `SO_REUSEADDR=true` | Confusing `SO_REUSEADDR` with `SO_REUSEPORT`, or OS lacks support. | Use matching socket/transport/OS; only configure `SO_REUSEPORT` intentionally. |
| `UnsatisfiedLinkError` or native `isAvailable()==false` | Wrong classifier/CPU, missing glibc, incompatible kernel or native library. | Inspect cause, target image, and test NIO fallback. |
| `TCP_NODELAY` set on UDP config with no effect | TCP-only option applied to `DatagramChannel`. | Remove option; use required UDP options. |
| Idle client disconnected despite `SO_KEEPALIVE=true` | Kernel keepalive defaults differ from requirements, proxies, or app timeouts. | Use explicit heartbeat/idle policy, verify OS settings. |
| Outbound queue grows endlessly despite large `SO_SNDBUF` | Slow receiver, missing app backpressure, producer faster than send path. | Monitor `isWritable()`, watermarks, bound business queues. |
| UDP drops packets under high load | Small receive buffer, slow app reads, datagram size/MTU, or OS drops. | Measure OS UDP drops, check `SO_RCVBUF` and EventLoop speed. |
| Fails only when switching NIO → epoll | Channel class/IoHandler mismatch; native-only option semantics differ. | Check all three: native JAR, group/IoHandler, and Channel; test on real Linux. |
| Latency increases after enabling `TCP_CORK` | Coalescing delays emission or interacts poorly with Nagle/flush. | Change one variable at a time, measure latency/throughput under workload. |
| TLS handshake fails after switching transport | Pipeline, certificate, SNI, or ALPN config differs at runtime. | Check `SslHandler`, TLS provider, and integration tests; socket options do not fix TLS. |

## 17. Practical Scenarios

**Scenario A — Cross-platform TCP gateway.** Service developed on Windows and deployed on Linux. Choose NIO as baseline, configure `SO_BACKLOG` for listener, `TCP_NODELAY`/`SO_KEEPALIVE` for accepted channels, and `WRITE_BUFFER_WATER_MARK` for backpressure. After benchmarking, add a Linux-specific epoll profile and guarantee fallback never includes any `EpollChannelOption`.

**Scenario B — multiple Linux TCP listeners on the same port.** Verify the OS permits `SO_REUSEPORT` and how the kernel distributes accepts. Only set the option on **parent `EpollServerSocketChannel`** before bind; measure distribution, session stickiness, and shutdown/rolling deploy behavior.

**Scenario C — UDP telemetry dropping under bursts.** Inspect `SO_RCVBUF`, datagram limits, read speed, and EventLoop processing. Offload heavy processing to a suitable executor while bounding the queue; merely raising the kernel receive buffer only delays when drops begin if arrival rate perpetually exceeds processing rate.

**Scenario D — Java 17/Linux testing io_uring.** Before switching, verify Netty 4.2, `IoUring.isAvailable()`, kernel/container capabilities, and intended `IO_URING` options. Measure end-to-end latency, CPU, p99, and memory under the same workload; be ready to revert to NIO or epoll via a clean profile if deployment conditions are not met.

### Exercises

1. **Classify options:** create a parent/child/client/UDP table for `SO_BACKLOG`, `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_BROADCAST`, `AUTO_READ`, `SO_RCVBUF`, and `SO_REUSEPORT`, and explain at least two options that fail when placed in the wrong scope.
2. **Readback:** modify `NioConfiguredTcpServer` to log `SO_RCVBUF` and `TCP_NODELAY` from the **accepted Channel**. Compare requested values with readback values on Windows/Linux/macOS if available.
3. **Native availability:** on Linux, check `Epoll.isAvailable()` and `unavailabilityCause()`. Use two NIO/epoll bootstrap configs with matching IoHandler/Channel pairs, without adding native options to the NIO branch.
4. **UDP:** run `NioUdpEcho` and verify identical payloads are echoed, then send large datagrams to observe payload limits, errors, or packet loss in the environment.
5. **Backpressure:** set small write-buffer watermarks, create a slow-reading client, and observe `channelWritabilityChanged()`; explain why increasing `SO_SNDBUF` cannot replace bounding application queues.

### Quiz Questions

1. **Why is `ServerBootstrap.option(TCP_NODELAY, true)` usually wrong?** Because `option` applies to the parent listening Channel, whereas `TCP_NODELAY` is a property of a TCP connection; use `childOption`.
2. **Does `SO_REUSEADDR` guarantee running multiple TCP listeners on the same port?** No; `SO_REUSEPORT` and compatible OS/transport are required if the design calls for multiple listeners.
3. **Does `WRITE_BUFFER_WATER_MARK` cap kernel `SO_SNDBUF`?** No; it reflects pending bytes in Netty's outbound buffer and must be paired with backpressure.
4. **Why is `Epoll.isAvailable()` important?** Because dependency presence alone does not prove the native library/kernel/container can use epoll.
5. **Is setting an io_uring option on an epoll Channel valid?** No; you must use the matching ChannelConfig and features corresponding to io_uring.
6. **Is `IP_MULTICAST_IF` alone enough for UDP multicast?** No; you also must configure address/interface per protocol and call `joinGroup(...)` on a supporting Channel.
7. **Does `SO_KEEPALIVE` replace application-level ping/pong?** No; it is OS TCP keepalive with timing thresholds distinct from application policies.

**Completion criterion:** You can select the full combination of **protocol + Channel + IoHandler/EventLoopGroup + ChannelOption + OS/kernel**, explain parent/child/client/UDP scoping accurately, read back options after Channel creation, and have at least one real test confirming behavior rather than relying on config files.

## 18. Official References

- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html), [`ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html): configuration keys and support conditions per ChannelConfig.
- [Netty 4.2 — `ServerBootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/ServerBootstrap.html): `option` for parent, `childOption` for accepted Channels.
- [Netty 4.2 — `EpollChannelOption`](https://netty.io/4.2/api/io/netty/channel/epoll/EpollChannelOption.html), [`KQueueChannelOption`](https://netty.io/4.2/api/io/netty/channel/kqueue/KQueueChannelOption.html), [`IoUringChannelOption`](https://netty.io/4.2/api/io/netty/channel/uring/IoUringChannelOption.html).
- [Netty 4.2 — `NioChannelOption`](https://netty.io/4.2/api/io/netty/channel/socket/nio/NioChannelOption.html) and [`DatagramChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/DatagramChannelConfig.html).
- [Netty — Native Transports](https://netty.io/wiki/native-transports.html): dependencies/classifiers per platform; [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): io_uring and API changes.
- [Linux `socket(7)`](https://man7.org/linux/man-pages/man7/socket.7.html), [`tcp(7)`](https://man7.org/linux/man-pages/man7/tcp.7.html), [`udp(7)`](https://man7.org/linux/man-pages/man7/udp.7.html): kernel semantics of Linux socket options.

> **Long-term guiding principle:** Before changing transports or upgrading Netty, read the Javadoc for **the exact version in use**, verify the actual ChannelConfig class, test on the target OS, and re-measure results. Only adjust socket options when you understand their function, timing of application, and impact on application correctness.
