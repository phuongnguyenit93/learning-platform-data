# TCP Sockets, Datagram Sockets, and Unix Domain Sockets

Netty helps build asynchronous network applications, yet before choosing `Channel` and `EventLoopGroup`, you must know **which communication model the socket follows**. TCP provides a **connection-oriented byte stream**, UDP transmits **independent datagrams**, and Unix domain sockets use an OS-local address for processes on the same host to communicate. These differences determine how servers/clients are bootstrapped, what message types are received, framing mechanisms, reliability, and deployment patterns.

This lesson belongs to the **Transport** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The focus is on reading socket types accurately, mapping them into Netty, and combining them with `ChannelPipeline`, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel`, while keeping I/O callbacks short so the event loop is never blocked.

## 1. Objectives and Foundational Terminology

After this lesson, you will be able to:

1. Distinguish **transport protocol** from **socket address family** and avoid mistaking Unix domain sockets for a third IP protocol.
2. Explain that TCP is a byte stream, UDP preserves datagram boundaries, and Unix domain sockets typically serve same-host IPC.
3. Choose the right `Bootstrap`/`ServerBootstrap`, `Channel`, `SocketAddress`, and `EventLoopGroup` for each case.
4. Write line-based TCP echo, datagram-based UDP echo, and Unix domain stream echo on Linux with Netty.
5. Describe common mistakes: "one read = one request", UDP receiving no reply, occupied Unix socket pathnames, mismanaging `ByteBuf` ownership, and lacking backpressure.
6. Select a communication approach based on real requirements: across-network connections, independent messages, or same-host IPC.

**Basic concepts:**

- **Socket** is an I/O endpoint provided by the OS. In Netty, an endpoint is abstracted as a `Channel`.
- **Address family** defines how addresses are represented: `AF_INET`/`AF_INET6` for IP addresses; `AF_UNIX` for local Unix addresses.
- **Socket type** specifies how data is transferred: `SOCK_STREAM` is a byte stream, `SOCK_DGRAM` is datagrams; other types may exist depending on the OS.
- **Transport implementation** is the I/O implementation layer: Java NIO, native Linux epoll, BSD/macOS kqueue, etc. This is Netty's implementation choice, not synonymous with TCP/UDP.

Key point to remember: **TCP and UDP are transport protocols over IP**, whereas **Unix domain sockets belong to a local address family**. Unix domain sockets can also be stream or datagram types; in Netty, support for each variant depends on the transport and version.

## 2. Comparison Table of the Three Communication Forms

| Criterion | TCP socket | UDP datagram socket | Stream Unix domain socket |
| --- | --- | --- | --- |
| Common address family | IPv4/IPv6 | IPv4/IPv6 | Unix domain (`AF_UNIX`) |
| Address | IP/hostname + port | IP/hostname + port | Socket path, e.g., `/run/app/worker.sock` |
| Data model | **Byte stream** | **Datagrams** preserving packet boundaries | **Byte stream** when using stream |
| Connection step | TCP handshake before data transfer | No UDP handshake required | Connect/accept operations for local stream |
| Transport reliability | Ordered byte delivery while connection stays active; connection errors can still occur | No guarantees of delivery, ordering, or deduplication | Ordered local stream; app must still handle errors/close |
| Request boundaries | **Must design framing** | Typically each datagram is one framing unit | **Must design framing** for streams |
| Scope | Over IP networks, subject to routing/firewalls | Over IP networks, subject to routing/firewalls | Typically between processes on the same host/kernel |
| Typical use cases | Binary APIs, chat, RPC, long-lived connections | Telemetry, real-time games, service discovery, DNS | Internal IPC services, sidecars, local daemons |
| Common challenges | Framing, half-close, timeouts, slow clients | Packet loss, duplication, reordering, MTU, source verification | Filesystem permissions, existing pathname, platform/namespace limits |

The table refers to **stream UDS**, since that variant is compared directly with TCP in Netty examples. Datagram UDS also exists in the OS and has support in some Netty native transports/versions; do not assume every UDS Channel receives `DatagramPacket` or that every platform supports them equally.

An example of choosing an approach: if service A calls service B **across different machines** and needs an ordered stream, choose TCP; if sensors send **independent samples** where loss is acceptable, UDP can be used; if an API process and worker run **on the same machine** and need a dedicated IPC channel, Unix domain stream is worth considering.

## 3. Data Paths and Key Differences

~~~mermaid
flowchart TB
    subgraph TCP["TCP: connection + byte stream"]
      T0["TCP client"] --> T1["TCP connect / accept"]
      T1 --> T2["Accepted SocketChannel"]
      T2 --> T3["ByteBuf"]
      T3 --> T4["Frame decoder"]
      T4 --> T5["Business handler"]
    end
    subgraph UDP["UDP: individual datagram"]
      U0["UDP sender"] --> U1["DatagramChannel bind"]
      U1 --> U2["DatagramPacket<br/>payload + sender"]
      U2 --> U3["Validation / business handler"]
    end
    subgraph UDS["Unix domain stream: local IPC"]
      D0["Local process"] --> D1["DomainSocketAddress pathname"]
      D1 --> D2["Accepted DomainSocketChannel"]
      D2 --> D3["ByteBuf"]
      D3 --> D4["Frame decoder"]
      D4 --> D5["Business handler"]
    end
~~~

**Reading the diagram:**

- A TCP server has a **server Channel accepting connections** and **a child Channel per connection**. Child Channel bytes flow through the inbound pipeline.
- A UDP server typically has **one bound datagram Channel** receiving many `DatagramPacket`s from multiple sources. There is no accept step creating a TCP child Channel per client.
- Unix domain **stream** resembles TCP in byte-stream handling and pipeline structure: it also uses accept/connect and needs framing, but the address is a local pathname rather than IP:port.

All three can run asynchronously on an EventLoop. Remember that `EventLoop` is an I/O scheduling model; **one Channel does not correspond to a dedicated thread**, nor does each handler in a pipeline spawn a thread.

## 4. TCP Sockets: Stateful Connections, Byte-Stream Data

### 4.1. What TCP guarantees and does not guarantee

TCP concatenates sent bytes in order into a stream at the receiver. It **does not** preserve boundaries between `write()` calls. For instance, if a client sends two messages `"ONE\n"` and `"TWO\n"`:

~~~text
Sent at application side:
  write("ONE\n")
  write("TWO\n")

Some valid ways to receive:
  read #1: "O"       read #2: "NE\nTWO\n"
  read #1: "ONE\n"   read #2: "TWO\n"
  read #1: "ONE\nTWO\n"
~~~

Therefore, parsers must never rely on the number of `channelRead()` invocations. **Framing** is required: newline-delimited, length-prefixed, fixed-length, or protocol-defined format. Netty provides `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, and other codecs to help.

TCP guarantees byte order on an active connection, but does not tell the application whether **the peer finished business processing**. A succeeded Netty write future only reflects the outcome of the write operation per API contract; confirming the receiver processed it requires an ACK/request ID if the protocol demands it.

### 4.2. Mapping to Netty

| Role | Netty class / API |
| --- | --- |
| TCP server | `ServerBootstrap` with `NioServerSocketChannel` |
| Each TCP connection | `NioSocketChannel`, a child Channel of the server |
| TCP client | `Bootstrap` with `NioSocketChannel` and `connect(InetSocketAddress)` |
| I/O threads | `NioEventLoopGroup` (boss and worker on server) |
| Address | `InetSocketAddress` |
| Receive raw bytes | `channelRead(ctx, ByteBuf)` after transport reads socket |
| Split frames | e.g., `LineBasedFrameDecoder` |
| Convert bytes to string | `StringDecoder`; return path uses `StringEncoder` |

The Java snippet below is a **TCP line echo server** using Netty 4.x APIs. Imports and class are complete to drop into a project configured with matching Netty dependencies.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class TcpLineEcho {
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
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // Outbound String goes backward through StringEncoder.
                                    ctx.writeAndFlush(line + "\n");
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Example: production must log in a controlled way.
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel server = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync().channel(); // Wait on main, not in an I/O callback.
            System.out.println("TCP echo at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Test with a line-oriented TCP client or netcat if available: `nc 127.0.0.1 9000`, type `xin chao` and press Enter. The server replies `xin chao`. If the client sends more than 1,024 bytes without a newline, `LineBasedFrameDecoder` detects the oversized frame per decoder policy; this prevents unbounded buffering.

**Points to read closely:**

- `ServerBootstrap` configures the server Channel; `childHandler(...)` is the pipeline for each accepted socket. The server Channel does not read business requests directly.
- `StringDecoder` receives a complete frame from `LineBasedFrameDecoder`; the handler receives `String`, not arbitrary TCP fragments.
- `ctx.writeAndFlush(line + "\n")` is called at the end of the pipeline, traveling backward through `StringEncoder`. The trailing newline in the reply is necessary if the client also reads line-by-line.
- `sync()` is used on **`main`** to manage the demo lifecycle. Never call `sync()`, `await()`, or `Thread.sleep()` inside a worker EventLoop callback.

## 5. UDP Datagram Sockets: Each Packet Has a Source Address and Content

UDP sends and receives **datagrams**. Each datagram has its own length and boundary in the receive API, unlike a TCP stream; however, datagrams can be **lost**, **duplicated**, **delivered out of order**, or **dropped/truncated** if exceeding processing/buffer limits. A succeeded send does not tell you whether the peer actually received the packet.

UDP typically needs no handshake with the peer. Calling `connect()` on a UDP socket (where supported by API/transport) mainly sets a default peer address and restricts sending/receiving to that peer; it **does not turn UDP into TCP** and adds no delivery guarantees.

### 5.1. Mapping to Netty

| Role | Netty class / API |
| --- | --- |
| UDP server/client | `Bootstrap` with `NioDatagramChannel` |
| Bind receiving socket | `bind(InetSocketAddress)` or `bind(port)` |
| Inbound/outbound unit | `DatagramPacket` containing `ByteBuf` and address info |
| Sender address | `packet.sender()` |
| Recipient address when sending | `new DatagramPacket(payload, recipient)` |
| I/O threads | `NioEventLoopGroup` |
| Reliable protocol if needed | Add request ID, sequence, timeouts, ACK/retry, idempotency yourself |

Unlike TCP, a `NioDatagramChannel` does not create a separate child Channel for each sending IP. If application logic needs session tracking, you must manage state by address/ID and bound resources for those sessions.

### 5.2. Complete UDP echo server

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class UdpEcho {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup();
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket packet) {
                        // Inbound packet auto-releases after channelRead0().
                        // Convert to String inside callback before using.
                        String text = packet.content().toString(
                            StandardCharsets.UTF_8);

                        ByteBuf reply = Unpooled.copiedBuffer(
                            "echo:" + text, StandardCharsets.UTF_8);
                        // Hand off reply to outbound DatagramPacket.
                        ctx.writeAndFlush(
                            new DatagramPacket(reply, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        // A decoder or handler error should be classified;
                        // this demo only logs minimal details.
                        cause.printStackTrace();
                    }
                });

            Channel socket = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9001))
                .sync().channel();
            System.out.println("UDP echo at 127.0.0.1:9001");
            socket.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

With `packet.sender()`, the server sends the reply back to the exact source address of the received datagram. `DatagramPacket` is a reference-counted `ByteBufHolder`; `SimpleChannelInboundHandler<DatagramPacket>` auto-releases the inbound packet after `channelRead0()` by default. Do not retain `packet.content()` in an async task past the callback without transferring ownership properly. `reply` is newly allocated and handed to the outbound `DatagramPacket`; let the outbound pipeline/transport manage its lifecycle after transferring ownership.

A client UDP send snippet after creating and binding `NioDatagramChannel` (a handler for replies is needed if you want to read responses):

~~~java
ByteBuf body = Unpooled.copiedBuffer(
    "ping", StandardCharsets.UTF_8);
channel.writeAndFlush(new DatagramPacket(
    body, new InetSocketAddress("127.0.0.1", 9001)));
~~~

To test with a CLI tool (if available), use a UDP client program or `nc -u 127.0.0.1 9001`; netcat flag behavior differs across OSes. Do not infer that no reply means `writeAndFlush` definitely failed: UDP has no transport-layer ACK.

### 5.3. MTU, packet size, and risks

IP packets traverse links with an **MTU**. Large UDP datagrams may suffer IP fragmentation, drops, or require size reduction; Internet applications should usually keep payloads small enough to avoid fragmentation depending on path and protocol. Do not enforce a single MTU number for all networks.

Safe practices: bound payload sizes, validate versions and fields, do not trust source addresses as authentication proof, rate-limit packets, and bound per-session state kept in RAM. If exact delivery, ordering, replay protection, or encryption are needed, design them at the application layer or choose a transport/protocol meeting those requirements.

**TLS for TCP does not mean TLS for UDP**: do not directly attach a stream-oriented TLS `SslHandler` onto `NioDatagramChannel` and treat it as DTLS. UDP requires an appropriate security mechanism such as DTLS or a dedicated protocol.

## 6. Unix Domain Sockets: Local Channels Between Processes

Unix domain sockets use **local addresses**, typically a pathname such as `/run/my-app/api.sock` or `/tmp/demo.sock`. With stream UDS, an app also calls bind, accept/connect, read, and write on a byte stream like TCP, yet **without IP addresses or ports**. Data flows through the kernel's IPC mechanism and cannot be directly routed to another machine by hostname.

Common benefits: separating admin sockets from public network ports, bypassing the IP network stack for local communication, and using filesystem permissions/OS features to restrict access. However, **a socket path does not automatically authenticate every caller**; you must still design authentication/authorization appropriate to requirements.

### 6.1. Distinguishing "Unix domain" and "native transport"

In Netty, **native epoll/kqueue** is an OS-specific I/O implementation; **Unix domain socket** is an endpoint/address type. They often go together, but they are not the same concept.

| Environment/API group | Server Channel | Accepted/client Channel | Notes |
| --- | --- | --- | --- |
| Linux native epoll | `EpollServerDomainSocketChannel` | `EpollDomainSocketChannel` | `EpollEventLoopGroup`, `DomainSocketAddress`; needs matching native epoll library |
| macOS/BSD native kqueue | `KQueueServerDomainSocketChannel` | `KQueueDomainSocketChannel` | `KQueueEventLoopGroup`, depends on native kqueue |
| Java NIO in Netty 4.1 releases supporting UDS | `NioServerDomainSocketChannel` | `NioDomainSocketChannel` | Netty API docs note **Java 16+** requirement; check JDK/OS/Netty and corresponding `SocketAddress` type |

Specifically, older Netty 4.1 releases only offered native options for Unix domain sockets; newer releases added NIO classes built on Java 16+. Thus **do not conclude Netty always needs a native library for UDS**, nor assume every Netty 4.x project has the modern NIO UDS classes.

The next example chooses **native epoll on Linux** to focus on one concrete configuration with an availability check. Dependencies must include `netty-transport-native-epoll` with the right CPU/OS classifier and a version compatible with the other Netty dependencies. Never combine `NioEventLoopGroup` with `EpollServerDomainSocketChannel`.

### 6.2. Unix domain stream echo server on Linux

The code uses a dedicated temp directory to avoid colliding with another application's pathname. It applies newline framing **just like TCP** because stream UDS is still a byte stream.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollDomainSocketChannel;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerDomainSocketChannel;
import io.netty.channel.unix.DomainSocketAddress;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class UnixStreamEcho {
    public static void main(String[] args) throws Exception {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Native epoll unavailable", Epoll.unavailabilityCause());
        }

        Path dir = Files.createTempDirectory("netty-uds-");
        Path socketPath = dir.resolve("echo.sock");
        EventLoopGroup boss = new EpollEventLoopGroup(1);
        EventLoopGroup workers = new EpollEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(EpollServerDomainSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<EpollDomainSocketChannel>() {
                        @Override
                        protected void initChannel(
                                EpollDomainSocketChannel ch) {
                            ch.pipeline()
                                .addLast(new LineBasedFrameDecoder(1024))
                                .addLast(new StringDecoder(
                                    StandardCharsets.UTF_8))
                                .addLast(new StringEncoder(
                                    StandardCharsets.UTF_8))
                                .addLast(
                                    new SimpleChannelInboundHandler<String>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                String line) {
                                            ctx.writeAndFlush(line + "\n");
                                        }

                                        @Override
                                        public void exceptionCaught(
                                                ChannelHandlerContext ctx,
                                                Throwable cause) {
                                            ctx.close();
                                        }
                                    });
                        }
                    });

            Channel server = bootstrap.bind(
                new DomainSocketAddress(socketPath.toString()))
                .sync().channel();
            System.out.println("Unix domain socket: " + socketPath);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
            // Demo only deletes the path it created in the temp directory.
            Files.deleteIfExists(socketPath);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

On Linux with `socat`, a test client can connect to the pathname printed by the server:

~~~bash
socat - UNIX-CONNECT:/tmp/netty-uds-XXXXXX/echo.sock
~~~

Replace the illustrative pathname with **the actual path** just printed by the program. When you send a line, the server echoes that line back. In real applications, pick a directory with proper permissions, limit client counts, verify socket file permissions, check same-host processes, and handle shutdown/cleanup without affecting sockets owned by other apps. Peer credential verification mechanisms may depend on the OS and native transport.

**Differences from TCP:** the address is a pathname instead of `InetSocketAddress`; Channel/EventLoop classes change according to the UDS implementation; there is no TCP/IP routing across machines. **Similarities to TCP stream:** it is still a byte stream, still requires a frame decoder, still has an outbound queue, and still must avoid blocking callbacks.

### 6.3. Do Unix domain datagrams exist?

Yes. Unix operating systems can support `SOCK_DGRAM` UDS, and some Netty native transports/versions provide implementations for domain datagrams. However, the example above is a **Unix domain stream**, so you cannot simply swap the address and assume it receives an IP `DatagramPacket` like `NioDatagramChannel`. Check the actual Channel class and message types in the Netty version you use before selecting it.

## 7. Differences in Bootstrap and Lifecycle

~~~mermaid
flowchart TD
    Start["Identify communication need"] --> Across{"Need across machines?"}
    Across -->|"Yes"| Need{"Need reliable,<br/>ordered byte stream?"}
    Need -->|"Yes"| TCP["TCP + ServerBootstrap / Bootstrap"]
    Need -->|"Datagrams acceptable,<br/>handle reliability if needed"| UDP["UDP + Bootstrap / DatagramChannel"]
    Across -->|"No, same-host IPC"| Local{"Need stream or datagram?"}
    Local -->|"Stream"| UDS["Unix domain stream<br/>with framing"]
    Local -->|"Datagram"| UDGD["Unix domain datagram<br/>check OS and Netty API"]
~~~

| Deployment question | TCP | UDP | Unix domain stream |
| --- | --- | --- | --- |
| How is the server started? | `ServerBootstrap` | Usually `Bootstrap` | `ServerBootstrap` |
| Does server create child Channels? | Yes, after accept | No | Yes, after accept |
| Data typically passed to handler? | `ByteBuf` after transport, then frames/objects after decoder | `DatagramPacket` containing `ByteBuf`, sender/recipient | `ByteBuf` and frames/objects after decoder |
| Does sending need a peer specified? | Write on the connection's Channel | Specify `recipient` per datagram, unless a default peer is set | Write on the local connection's Channel |
| What does server bind to? | IP/port | IP/port | Unix socket pathname |
| Can it reuse TCP line codecs? | Yes | Usually no stream framing needed; each packet already has boundaries | Yes, if UDS is stream |
| Shutdown? | Close server/child Channels, shut down groups | Close datagram Channel, shut down group | Close server/child Channels, shut down groups; clean up owned path |

**Lifecycle to remember:** `ChannelFuture` from `bind()`/`connect()` can fail; check `isSuccess()` or call `sync()` on an appropriate coordinating thread. Once asynchronous operations are started, **never block the EventLoop** with `await()`/`sync()`. Shut down groups with `shutdownGracefully()` and ensure error/timeout handling.

## 8. ByteBuf, Ownership, and Backpressure on Each Socket Type

### 8.1. Reference counting

`ByteBuf` is used extensively in Netty and is typically managed by **reference counting**. When a handler receives a `ByteBuf`/`DatagramPacket` message, you must know who releases it.

| Situation | Ownership rule |
| --- | --- |
| `ChannelInboundHandlerAdapter` receives `ByteBuf` and finishes processing | Release message per contract, usually with `ReferenceCountUtil.release(msg)` in `finally` |
| Handler forwards message to next handler | `ctx.fireChannelRead(msg)` transfers ownership; do not release the forwarded reference |
| `SimpleChannelInboundHandler<DatagramPacket>` | Auto-releases inbound packet after `channelRead0()` by default; do not keep `content()` past callback without `retain()` |
| Creating new payload for outbound `DatagramPacket` | Transfer buffer ownership to the outbound packet; do not also release it yourself once write takes ownership |
| Passing `ByteBuf` to async executor/task for later use | Must transfer ownership explicitly; use `retain()` when keeping an extra reference and `release()` on every completion path, including errors/cancellations |

**No exceptions for UDP or UDS:** whenever a message is a reference-counted object, retain/release rules remain in effect. Common bugs include using `packet.content()` after `SimpleChannelInboundHandler` has auto-released it, or holding a `ByteBuf` in a queue without a cleanup policy when the connection closes.

### 8.2. Backpressure differs by transport

- **TCP/Unix stream:** a sender may produce data faster than the receiver consumes it. Monitor `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark`, and bounded application queues. When appropriate, throttle reads with `AUTO_READ`, but re-enable them in a controlled manner.
- **UDP:** there is no TCP-style flow control from the receiver. Applications must apply **rate limiting**, cap outstanding datagrams, manage outbound queues, and handle loss/retry if the protocol requires it; `Channel.isWritable()` does not guarantee datagrams reach the destination.
- **All three:** avoid heavy synchronous logging, blocking DB queries, or heavy CPU work directly inside I/O callbacks. If offloading, bound queues/concurrency and track data ownership across threads.

### 8.3. Appropriate security

- **TCP:** add `SslHandler` and configure `SslContext` when TLS is needed. Manage peer verification, certificates, handshake timeouts, and frame limits.
- **UDP:** use appropriate datagram security mechanisms such as DTLS or a protocol designed for UDP; stream-oriented TLS `SslHandler` is not a drop-in replacement for DTLS.
- **Unix domain:** place the socket in a directory with proper permissions, control which users/processes may open the path, consider OS-supported peer credentials, and add application-layer authentication when needed. Never treat "same host" as automatic proof of trust.

## 9. Testing at the Right Abstraction Level

`EmbeddedChannel` tests **handlers and codecs** without real sockets. For TCP and Unix domain **streams**, an important test checks that a frame split across multiple reads still works:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StreamFramingTest {
    @Test
    void splitFrameOnlyProducesOneMessage() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "HEL", StandardCharsets.UTF_8)));
            assertTrue(ch.writeInbound(Unpooled.copiedBuffer(
                "LO\n", StandardCharsets.UTF_8)));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

For UDP, inject inbound `DatagramPacket` instances into `EmbeddedChannel` and verify the handler preserves sender addresses, enforces payload limits, releases inbound packets, and constructs valid outbound `DatagramPacket`s. Cases checking **packet loss, delay, or reordering** can be simulated at the application layer. `EmbeddedChannel` **does not prove real transport socket acceptance, UDP routing, or Unix pathname permissions**; real-socket integration tests are required for those.

| Test category | TCP | UDP | Unix domain |
| --- | --- | --- | --- |
| Codec/handler unit tests | Split/coalesced framing, max frame, error handling | Payload, packet boundaries, sender/recipient, validation | Framing just like TCP stream |
| Socket integration tests | Bind/connect, multiple clients, slow consumer, TLS | Datagram echo, timeouts/loss, oversized packets | Bind path, access permissions, same-host connect, cleanup |
| Resource tests | `ByteBuf` leaks, outbound queues | Packet/`ByteBuf` leaks, queues/rate limits | `ByteBuf` leaks, file paths, descriptors, shutdown |
| Platform tests | NIO/native per config | IPv4/IPv6, multicast if used | Native epoll/kqueue or NIO UDS per version/JDK/OS |

## 10. Common Errors When Switching Transports

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| TCP handler receives half a JSON object | Assuming each `channelRead` is one request | Add a framing decoder, enforce max frame limits |
| TCP writes heavily to slow-reading client, RAM grows | No queue/backpressure control | Bound queues, use `Channel.isWritable()`, pause/resume |
| UDP sends successfully but receives no response | UDP has no ACK; wrong port, firewall, packet loss, server not running | Verify bind/recipient, timeouts, and retry protocol |
| UDP sends two packets and receives them out of order | UDP does not guarantee ordering | Sequence numbers, window/order policy, or choose TCP |
| UDP server fails processing payload after callback | Holding auto-released `DatagramPacket.content()` | Copy needed data or retain/release properly |
| UDS bind reports "address already in use" | Old path still exists or another server holds it | Check process/ownership; never blindly delete pathnames |
| UDS works on Linux but fails on other platforms | Missing native binary, different Channel class, or unsupported JDK/version | Check `Epoll.isAvailable()`/`KQueue.isAvailable()` and NIO UDS APIs |
| UDS rejected even though path exists | Directory/socket permissions or different namespace | Check permissions and mounts/namespaces |
| Added TLS to UDP but handshake fails | Confusing stream TLS with DTLS | Pick the right datagram security library/protocol |
| Write future succeeded yet peer did not process request | Confusing I/O completion with application ACK | Design replies carrying request IDs and timeouts |

**Operational observability:** record TCP/UDS connection counts, datagrams received/sent/dropped (if measurable by the protocol), queue depth, handler latency, bind/connect errors, decoder errors, TLS handshakes, and memory usage. Do not treat a single "write succeeded" metric as a business-level conclusion.

## 11. Exercises with Verifiable Outputs

1. **Compare the same payload:** deploy both the TCP line echo and UDP echo above, sending `xin chao` twice. Document that TCP receives via `StringDecoder` after `LineBasedFrameDecoder`, while UDP receives via `DatagramPacket` with a sender. Why does UDP not need a newline to delimit packet boundaries?
2. **Switch framing:** change TCP from newline to `[4-byte length][payload]`. Use `LengthFieldBasedFrameDecoder` and an outbound encoder. Test one frame split across three reads, then two frames arriving in a single read.
3. **Simulate a slow client:** with TCP, generate many replies while the client does not read; monitor `Channel.isWritable()` and bound queues. Contrast with UDP: which behaviors can rely on Channel state, and which require sending rates/application ACKs?
4. **Same-host IPC:** run `UnixStreamEcho` on Linux with compatible native epoll; use `socat` to connect to the exact path. Stop the server and verify the demo's socket path is cleaned up; try changing directory permissions to observe access errors in a test environment.
5. **Compare dependencies:** list the EventLoopGroup/Channel/SocketAddress classes used for NIO TCP, NIO UDP, and epoll UDS. Explain why `NioEventLoopGroup` should not be paired with `EpollServerDomainSocketChannel`.
6. **Design scenario:** a worker running on the same host as an API gateway, a game sending periodic position updates, and an API requiring ordered replies across multiple machines. Choose transports and list the ordering, authentication, load-limiting, and timeout mechanisms to add.

Answer yourself before moving on: **Does a Unix domain stream socket need a frame decoder?** (Yes, if the application protocol needs message boundaries.) **Can you call UDP `connect()` and assume it guarantees delivery?** (No.) **Do you need to call `release()` on inbound `DatagramPacket` in `SimpleChannelInboundHandler` by default?** (Usually the handler auto-releases it; releasing again can error.)

## 12. Official References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — how to use Bootstrap, Channel, EventLoop, and pipelines.
- [Netty NIO socket package](https://netty.io/4.1/api/io/netty/channel/socket/nio/package-summary.html) — `NioSocketChannel`, `NioDatagramChannel`, and NIO UDS classes in supported releases.
- [Netty `DatagramPacket` API](https://netty.io/4.1/api/io/netty/channel/socket/DatagramPacket.html) — content, sender, and recipient.
- [Netty native transports](https://netty.io/wiki/native-transports.html) — epoll/kqueue and platform native dependencies.
- [Netty `EpollServerDomainSocketChannel` API](https://netty.io/4.1/api/io/netty/channel/epoll/EpollServerDomainSocketChannel.html) — Unix domain socket server using epoll.
- [Netty `DomainSocketAddress` API](https://netty.io/4.1/api/io/netty/channel/unix/DomainSocketAddress.html) — native Unix socket pathname.
- [Netty `NioServerDomainSocketChannel` API](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerDomainSocketChannel.html) — Java 16+-based UDS capability in Netty versions that include this class.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — how to transfer `ByteBuf` ownership properly.

*Scope of applicability:* examples are written for Netty 4.x APIs and present supported classes documented in Netty 4.1; **actual availability depends on artifact version, JDK, operating system, and native dependencies**. Run tests on the real deployment environment before production use.
