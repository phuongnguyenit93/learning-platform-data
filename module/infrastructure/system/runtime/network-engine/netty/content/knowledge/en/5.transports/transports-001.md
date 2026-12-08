# Java NIO Transport and Portability

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we build asynchronous clients/servers with Netty and explore `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. In the **Transport** chapter, the first question is: by what mechanism does Netty move data from the program to the socket, and why can the same application run on multiple operating systems?

**Java NIO transport** is a common starting choice: it leverages Java's non-blocking APIs and the `Selector` mechanism, allowing a relatively small number of threads to handle many connections. Netty hides most of the underlying selector management, registration, and buffer operations behind `Channel` and `EventLoop`. However, **API portability does not mean every operating system has the same network characteristics, limits, and performance**.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain what a transport is in Netty, what primitives Java NIO provides, and the difference between **readiness-based I/O** and blocking I/O.
2. Identify the roles of `Selector`, `SelectionKey`, `EventLoop`, and `Channel` when a server handles many connections.
3. Choose the right `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel`, and `NioEventLoopGroup` for TCP/UDP.
4. Build a TCP Echo server/client using the Java NIO transport, a framing codec, and Netty's asynchronous API.
5. Understand portability boundaries: JDK, dependencies, socket options, IPv4/IPv6, container environments, TLS, and native transports.
6. Determine when practical testing on each OS is needed and how to measure meaningful differences.
7. Avoid blocking the event loop, confusing `OP_WRITE` with `Channel.isWritable()`, and holding `ByteBuf` instances with an incorrect lifecycle.

## 2. What Is a Transport in Netty?

A **transport** is the layer that performs the actual I/O operations for a `Channel`: accepting connections, reading/writing data, sending/receiving datagrams, registering event sources, and managing the corresponding resources.

From the application's perspective, business logic code typically works with:

- `Bootstrap` or `ServerBootstrap` to create and configure connections.
- `Channel` to represent a listener, a TCP connection, or a UDP endpoint.
- `ChannelPipeline` along with decoders, encoders, and handlers to process messages.
- `ChannelFuture` / `ChannelPromise` to track asynchronous operations.
- `EventLoop` to process I/O events and tasks.

The transport determines the **Channel type** and **how the Channel connects to the operating system**. For example, the same Echo logic can use the NIO channel group or the corresponding native transport group, as long as the application does not depend on features specific to a single transport.

```mermaid
flowchart TB
    App["Application: business handlers, codecs, TLS, backpressure"]
    Pip["ChannelPipeline"]
    Ch["Netty Channel + EventLoop"]
    T{"Transport"}
    NIO["Java NIO: Selector / SocketChannel / DatagramChannel"]
    Native["Native: epoll (Linux), kqueue (macOS/BSD)"]
    Other["Local / Embedded: specialized cases"]
    OS["Operating system and network stack"]
    App --> Pip --> Ch --> T
    T --> NIO --> OS
    T --> Native --> OS
    T --> Other
```

**Not every transport is a TCP/UDP socket:** `LocalChannel` transfers data within the JVM via Netty's local transport; `EmbeddedChannel` simulates a pipeline during testing. This lesson focuses on **Java NIO for IP networking**.

## 3. From Blocking Java I/O to Java NIO

### 3.1. Blocking reads are easy to understand but hard to scale by thread

A traditional Java server can use `ServerSocket.accept()` and a dedicated thread calling `InputStream.read()` for each client:

```text
Accept thread -> Client A -> Thread A waiting on read()
              -> Client B -> Thread B waiting on read()
              -> Client C -> Thread C waiting on read()
              ...
```

When a client does not send data, `read()` can block. With a large number of connections, the thread-per-connection model consumes resources for stacks, the scheduler, and context switching. This model **is not wrong for every application**; its scalability simply depends on thread count and workload characteristics.

### 3.2. Java NIO and Selector

Java NIO provides commonly used components:

| Java NIO Component | Role |
|---|---|
| `java.nio.channels.SocketChannel` | TCP channel for a single connection |
| `ServerSocketChannel` | TCP channel listening for new connections |
| `DatagramChannel` | Channel for sending/receiving UDP datagrams |
| `Selector` | Waits for and collects notifications on which channels are **ready** for registered I/O types |
| `SelectionKey` | Registration relationship between a `SelectableChannel` and a `Selector`, containing interest/ready operations |
| `ByteBuffer` | Byte region used by the Java NIO API for I/O |

A Java NIO `SocketChannel` in non-blocking mode is configured using `configureBlocking(false)`. After that, it can be registered with a `Selector` to monitor readiness.

Typical event bits:

- `SelectionKey.OP_ACCEPT`: the listener has a connection ready to be accepted.
- `SelectionKey.OP_CONNECT`: a non-blocking connection can complete the connect step (`finishConnect()` must be handled in raw Java NIO).
- `SelectionKey.OP_READ`: readable data is available or there is a read state to process.
- `SelectionKey.OP_WRITE`: data can be written to the transport given the current readiness state.

A conceptual event loop:

```text
while running:
    selector.select()
    for each ready selection key:
        if acceptable: accept new connections
        if connectable: finish connect
        if readable: read bytes
        if writable: continue pending writes
    run due tasks and scheduled tasks
```

This is **illustrative pseudocode**, not a complete reflection of Netty's internal sequence. Netty additionally handles registration, cancellation, wakeup, task queues, flushing, selector errors, and many race/edge cases.

### 3.3. Readiness differs from asynchronous completion

**Readiness-based** means the operating system notifies that an operation **can proceed without normal blocking**, not that the entire payload is already available or will be sent completely in one shot.

- `OP_READ` does not mean a complete request has arrived. TCP is a **byte stream**; only part of a message might be read, and EOF/error states also need to be handled.
- `OP_WRITE` does not mean an entire `ByteBuf` has been sent or that the peer has processed the data. A non-blocking write may write **only partially** or temporarily write zero bytes.
- Since a socket is frequently writable, registering `OP_WRITE` without control can cause the selector to wake up continuously; the transport must manage interest operations appropriately.
- Java NIO `Selector` is not the NIO.2 `AsynchronousSocketChannel` API. Netty's API remains asynchronous to the **caller**, but the underlying NIO transport is primarily **readiness-based**.

## 4. How Does Netty Wrap Java NIO into Channel and EventLoop?

Raw Java NIO forces the application to directly manage `Selector` and `SelectionKey`. Netty separates that from business handlers:

```mermaid
flowchart LR
    Client["TCP client"] --> Socket["OS TCP socket"]
    Socket --> Nio["Java NIO: Selector, SocketChannel"]
    Nio --> Loop["NioEventLoop"]
    Loop --> Ch["NioSocketChannel"]
    Ch --> In["Inbound: decoder / handler"]
    In --> Out["Outbound: encoder / flush"]
    Out --> Ch
```

Typical classes in Netty 4.1.x:

| Role | Netty NIO class | Meaning |
|---|---|---|
| Event loop group | `NioEventLoopGroup` | Manages NIO event loops, registration, and tasks |
| TCP listening channel | `NioServerSocketChannel` | Wraps the TCP connection acceptance endpoint |
| TCP established channel | `NioSocketChannel` | Wraps a client or server-child TCP connection endpoint |
| UDP endpoint | `NioDatagramChannel` | Sends and receives UDP datagrams |
| Server bootstrap | `ServerBootstrap` | Creates the listening channel, declares parent/child groups and child pipeline |
| Client/UDP bootstrap | `Bootstrap` | Creates a TCP client or UDP endpoint |

**Relationship to remember:** A registered channel has a corresponding **EventLoop**; one event loop can serve **multiple channels**. Each channel has its own pipeline. Event loop group size and channel distribution affect performance, but **one client does not mean one thread**.

### Boss and worker in a TCP server

```text
ServerBootstrap
    boss NioEventLoopGroup  ---> NioServerSocketChannel
                                  | accept
                                  v
    worker NioEventLoopGroup ---> NioSocketChannel #1 --> pipeline #1
                              ---> NioSocketChannel #2 --> pipeline #2
                              ---> NioSocketChannel #3 --> pipeline #3
```

- **Boss group** receives/registers new connection events on the listener.
- **Worker group** handles accepted connections: reading, writing, callbacks, and tasks attached to child channels.
- With `ServerBootstrap`, `handler(...)` belongs to the **listener** pipeline; `childHandler(...)` creates the pipeline for **each child**. Place business decoders in `childHandler`.
- Because one event loop thread can serve many connections, callbacks must be short and must not block on I/O.

The appropriate number of event loops depends on CPU, workload, handlers, and actual measurement; you cannot assume "more threads is always faster."

## 5. Choosing the Right NIO Channel for TCP and UDP

| Requirement | Bootstrap | Channel | Meaning |
|---|---|---|---|
| Listening TCP server | `ServerBootstrap` | `NioServerSocketChannel` | Accepts new connections |
| Server-side TCP connection | Created when listener accepts | `NioSocketChannel` | Child serving one peer |
| Actively connecting TCP client | `Bootstrap` | `NioSocketChannel` | Connects to a remote IP/port |
| UDP receiver/sender | `Bootstrap` | `NioDatagramChannel` | Binds/sends/receives datagrams; multiple senders on one channel |

**TCP:** Records are a byte stream with no message boundaries aligned to `write` or `read` calls. Framing/codecs (such as length-field or newline-delimited) are required.

**UDP:** Each `DatagramPacket` carries sender/recipient info and datagram content; there are no guarantees of delivery, ordering, or retransmission from raw UDP. `NioDatagramChannel` can bind while `remoteAddress()` remains `null`; to know the packet sender, read `packet.sender()`.

**Do not mismatch group and channel:** `NioEventLoopGroup` must be paired with NIO channel types. When using native epoll/kqueue, the event loop group and channel classes must also be switched to the corresponding pair, while ensuring valid native dependencies.

## 6. Complete Example: TCP Echo Server Using Java NIO Transport

The lab uses **Netty 4.1.x**; the project needs the appropriate Netty dependency, such as `io.netty:netty-all` (or the required Netty modules according to the project's dependency management). The Java code below demonstrates running on a JDK supporting the chosen Netty version.

**Test protocol:** each message is a UTF-8 line ending with `\n`. The server decodes it into a `String` and sends back `echo: <message>\n`. `LineBasedFrameDecoder` is used to avoid misinterpreting TCP boundaries.

Create `NioEchoServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

public final class NioEchoServer {
    private NioEchoServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            // Inbound: ByteBuf -> one line ByteBuf -> String.
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            // Outbound: String -> ByteBuf.
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            // Loopback IPv4: only accepts connections from the same network namespace.
            Channel listener = bootstrap.bind("127.0.0.1", 8080)
                .sync() // Wait on main, never inside an EventLoop handler.
                .channel();

            System.out.println("Echo server: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("Client connected: " +
                ctx.channel().remoteAddress());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            // Write through the outbound StringEncoder placed before this handler.
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener((ChannelFutureListener) result -> {
                    if (!result.isSuccess()) {
                        System.err.println(
                            "Write failed: " + result.cause()
                        );
                        result.channel().close();
                    }
                });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }
}
```

**Part-by-part analysis:**

1. `NioServerSocketChannel` creates the TCP listening endpoint. Port `8080` is just for demo; if already in use, `bind` will fail. You can replace it with port `0` and check `listener.localAddress()` to see the actual allocated port.
2. `NioEventLoopGroup(1)` is dedicated to the listener; the worker group serves accepted child channels. Each child has its own pipeline.
3. `LineBasedFrameDecoder(1024)` splits lines and limits frame length; `StringDecoder` decodes the content into a UTF-8 string.
4. `StringEncoder` turns outbound `String` into bytes. When `ctx.writeAndFlush(...)` is called **from `EchoHandler`**, outbound events travel backward toward the head of the pipeline, so they encounter the encoder placed before it.
5. `TCP_NODELAY` adjusts Nagle's algorithm for child TCP sockets where supported; it does not create an absolute latency guarantee.
6. `WRITE_BUFFER_WATER_MARK` provides a signal for later backpressure strategies; **this option alone does not automatically block every write**. This short echo example does not yet implement throttling for a continuous data producer.
7. `.sync()` is used **on the `main` startup thread**, never placed inside `channelRead0` or event loop callbacks.

This simple example does not yet implement authentication, connection limits, application timeouts, TLS, or a full overload policy; those are required when deploying to a real network.

## 7. NIO TCP Client Example Using the Same Protocol

Create `NioEchoClient.java`:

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
import io.netty.util.CharsetUtil;

public final class NioEchoClient {
    private NioEchoClient() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new ReplyHandler());
                    }
                });

            Channel channel = bootstrap.connect("127.0.0.1", 8080)
                .sync()
                .channel();

            channel.writeAndFlush("xin chao Netty\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Server response: " + response);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

Run the server first, then run the client in another process with the same Netty dependency. Sample output:

```text
Echo server: /127.0.0.1:8080
Client connected: /127.0.0.1:<ephemeral-port>
```

```text
Server response: echo: xin chao Netty
```

**Transport mental check:** most of the protocol logic resides in `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `EchoHandler`/`ReplyHandler`. The two places directly tied to the Java NIO transport are the **channel type** and the **event loop group**. This is the benefit of Netty separating transport and pipeline.

Note that the program will keep waiting if the server never sends a response and the connection never closes; `CONNECT_TIMEOUT_MILLIS` only limits **connection establishment time**, not the time spent waiting for a response. Real applications need separate response timeouts/idle detection and a way to close expired connections.

## 8. UDP via Java NIO: One Channel, Many Datagrams

Netty's Java NIO transport is not only for TCP. For UDP:

```java
// Illustrative snippet inside a startup method handling InterruptedException.
EventLoopGroup group = new NioEventLoopGroup(1);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioDatagramChannel.class)
        .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
            @Override
            protected void channelRead0(ChannelHandlerContext ctx,
                                        DatagramPacket packet) {
                System.out.println("From " + packet.sender() +
                    " to " + packet.recipient());

                ByteBuf reply = ctx.alloc().buffer(2);
                reply.writeByte('O');
                reply.writeByte('K');

                ctx.writeAndFlush(
                    new DatagramPacket(reply, packet.sender())
                );
                // Inbound packet is auto-released by the handler by default.
            }
        });

    Channel socket = bootstrap.bind("127.0.0.1", 0)
        .sync()
        .channel();

    // Logic is needed to determine when to stop the endpoint.
    socket.closeFuture().sync();
} finally {
    group.shutdownGracefully().sync();
}
```

This snippet is an **illustration that must be placed inside a Java class with imports**: `Bootstrap`, `NioDatagramChannel`, `NioEventLoopGroup`, `SimpleChannelInboundHandler`, `DatagramPacket`, `ByteBuf`, `Channel`, `ChannelHandlerContext`, `EventLoopGroup`. In a real implementation, you must add an error handler and define when to close the channel; `closeFuture().sync()` will wait until the channel is closed externally.

Characteristics to distinguish:

- `NioDatagramChannel` represents **a single local UDP endpoint**, receiving datagrams from multiple senders; it does not create an accepted child channel per peer.
- `packet.sender()` identifies the sender of a **specific datagram**, while `channel.remoteAddress()` may be `null` when UDP has not set a default peer.
- UDP **preserves datagram boundaries** but does not guarantee delivery, ordering, or uniqueness.
- Large datagrams may suffer IP fragmentation or transmission errors; payload size should be bounded to fit the target and measured against actual MTU.
- `isWritable()` and Netty write capability do not provide end-to-end network flow control like TCP. UDP requires rate limiting, pacing, or application-layer reliability/congestion control if needed.

## 9. What Is Portability of the NIO Transport?

**Portability** means Java code and Netty APIs **can be used across multiple JVM/Netty-supported environments** without writing separate epoll/kqueue logic or OS-specific system calls.

For example, the following two patterns represent **shared Netty APIs**:

```java
// Business logic using shared APIs.
Channel channel = ctx.channel();
boolean readyForMoreWrites = channel.isWritable();
channel.writeAndFlush(outboundMessage);
```

```java
// Selecting the NIO transport for TCP at bootstrap time.
EventLoopGroup workers = new NioEventLoopGroup();
Class<? extends Channel> tcpClientType = NioSocketChannel.class;
```

An NIO program can be deployed on Linux, Windows, or macOS **when** the JDK, Netty version, dependencies, and environment configuration are compatible. Java NIO itself abstracts OS-level poll/selector mechanisms. Still, the application remains subject to the network stack and how the JVM implements selectors on each platform.

Portability has at least **three layers**:

1. **Source-code portability:** the application's Netty NIO APIs remain the same when compiled with the right dependencies.
2. **Runtime portability:** the Java binary can run on supported JVMs, provided dependencies, architecture, and network environment are compatible.
3. **Behavioral portability:** the application preserves **correct semantics** across differences in IPv6, buffers, resource limits, DNS, timing, socket rules, and timeouts; this layer always requires testing.

The third layer is the hardest: **being able to run** does not mean **running with the same latency or event timing**.

## 10. Operating System Differences That Still Need Testing

| Issue | What can differ across environments | How to design/test |
|---|---|---|
| IPv4/IPv6 | `localhost` may resolve to `127.0.0.1` or `::1`; dual-stack and wildcard bind configs differ | Test both IP families separately; use explicit addresses when needed |
| Socket buffers | Defaults and limits for `SO_SNDBUF`, `SO_RCVBUF` may differ | Measure throughput/latency; set reasonable sizes and verify effective values |
| Ports and bind permissions | Port already in use, firewall policies, OS privileges | Handle `BindException`; use port `0` for demos/tests |
| TCP options | Behavior and support scope of `TCP_NODELAY`, `SO_KEEPALIVE`, and specialized options | Prefer standard options; test in practice, do not treat as a performance guarantee |
| Selector/wakeup | JDK selector implementation and event ordering may differ | Do not depend on callback ordering across channels/threads |
| Resource limits | Number of file descriptors/sockets, memory, threads, backlog, quotas | Load-test according to OS and deployment limits |
| DNS and routing | Hostname, interfaces, search paths, VPN, container namespaces | Log local/remote endpoints; inspect network paths |
| Latency/loss and TCP tuning | RTT, congestion control, retransmission, and send buffering | Benchmark with representative load instead of extrapolating from one machine |
| TLS/SSL | Providers and cipher/protocol/certificate configuration | Test handshake, policy, and trust in each environment |
| Native dependencies | JNI/native transport binaries require exact OS and architecture | Provide an NIO fallback path or package dependencies accurately |

For example, if the server binds to `127.0.0.1`, clients on other machines cannot connect even though NIO is working properly. If it binds to `0.0.0.0`, the server listens on appropriate IPv4 addresses within the **current network namespace**; firewalls and container port mappings still require separate configuration. `0.0.0.0` is used for **binding**, not as a remote destination for clients to connect to.

**Addresses and timing are not fixed:** `Channel.localAddress()`/`remoteAddress()` depend on the actual network and bind/connect timing; `ChannelFuture` completes at different times across machines. Do not write tests relying on a hardcoded ephemeral port or callback ordering across two different event loops.

## 11. NIO Transport vs. Native Transport: Which Should You Choose?

Netty has native transports that use OS-specific mechanisms. They can provide specialized features or performance differences when the software and environment match.

| Choice | Platform / requirement | Strengths | Trade-offs |
|---|---|---|---|
| Java NIO: `NioEventLoopGroup` + `Nio*Channel` | JVM with Java NIO and compatible Netty version | Easy cross-platform deployment; fewer native dependencies | Does not always expose OS-specific features |
| Linux epoll: `EpollEventLoopGroup` + `Epoll*Channel` | Linux and matching Netty native module | Can leverage Linux features and native I/O path | Depends on native library, OS, and architecture |
| kqueue: `KQueueEventLoopGroup` + `KQueue*Channel` | Netty-supported BSD/macOS platforms with native module | Accesses native event notification mechanism | Depends on native binary and specific environment |
| Local/Embedded transports | Intra-JVM context or testing | Suitable for testing, intra-Netty IPC | Cannot replace real TCP/UDP networking |

Typical pairings on Linux:

```text
NIO:    NioEventLoopGroup  + NioServerSocketChannel + NioSocketChannel
epoll:  EpollEventLoopGroup + EpollServerSocketChannel + EpollSocketChannel
```

On supported macOS/BSD:

```text
kqueue: KQueueEventLoopGroup + KQueueServerSocketChannel + KQueueSocketChannel
```

**Do not choose a transport based on the gut feeling that "native is definitely faster."** Results depend on workload, Netty/JDK version, OS, connection count, message rate, TLS, GC, codecs, and measurement methodology. For many ordinary systems, NIO meets all requirements.

When designing runtime selection, the application can check native transport availability (for example, `Epoll.isAvailable()` and `KQueue.isAvailable()` when the required dependencies are packaged), and then select **a compatible group/channel pair**. If native is unavailable, NIO is usually the most maintainable default. These checks should be isolated in a transport configuration module rather than scattering `if (OS == Linux)` throughout business handlers.

Features like `SO_REUSEPORT`, specialized native options, or certain file/zero-copy transfer techniques **are not a universal contract across all transports and operating systems**. Avoid turning them into implicit requirements of the business layer if portability is a goal.

## 12. Performance: What NIO Helps With and What It Does Not

**NIO solves managing many I/O sources with fewer threads**, but it does not eliminate hardware and network limits:

- **Connection count:** one `NioEventLoop` manages many channels instead of creating a thread per client.
- **CPU:** decoding, compression, encryption, TLS handshakes, or business logic processing still require CPU; long callbacks slow down all channels sharing the event loop.
- **Memory:** each connection still has metadata, buffers, and queues; using fewer threads does not mean memory stops growing with connection count.
- **Bandwidth:** sockets are still constrained by NIC, network link, TCP flow/congestion control, and the receiver.
- **Latency:** event-loop scheduling, queues, GC, syscalls, and the network all contribute; there is no absolute guarantee that "NIO is non-blocking so it is always fast."

Running a meaningful benchmark requires fixing:

1. JDK/Netty version, transport, TLS configuration, codecs, message size.
2. Connection count, message rate, read/write ratio, number of slow clients, and queue sizes.
3. Hardware/OS/container limits, CPU affinity if any, warmup, and sampling method.
4. **p50/p95/p99** latency metrics, throughput, CPU, GC, direct memory, errors, and tail latency under increasing load.

**Do not compare transports while accidentally changing handlers, codecs, or buffer configurations.** Those changes can mask the real cause.

## 13. Asynchronous Does Not Mean You Can Block the EventLoop

Inbound/outbound events in Netty usually run on the channel's `EventLoop`. One event loop serves many connections, so avoid:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Thread.sleep(2000);      // Bad idea: blocks the entire EventLoop.
    // syncDbQuery();        // Also causes blocking if run directly here.
    ctx.fireChannelRead(msg);
}
```

This is an **illustrative anti-pattern**; `Thread.sleep` also requires handling `InterruptedException`, so this snippet is not a complete Java handler to copy and run.

Instead, schedule non-blocking work:

```java
ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        // Perform a small, non-blocking task.
        ctx.writeAndFlush("heartbeat\n");
    }
}, 2, TimeUnit.SECONDS);
```

The snippet above is only safe with respect to **scheduling style** when the pipeline actually includes an encoder supporting `String`. You must import `TimeUnit` and place it inside a handler with an appropriate `ctx`.

If the work is blocking (calling legacy APIs, blocking I/O reads), offload it to a suitable executor **with bounded threads and queue**; upon completion, coordinate the result back to the event loop if channel state ordering must be preserved. Do not create millions of tasks just to "run asynchronously"; task queues can themselves become a bottleneck.

### DNS is also part of the connection path

When connecting by hostname, you must know where resolution happens. If synchronous resolution is used on the event loop, DNS lookup itself can slow it down. Netty provides asynchronous resolvers in appropriate configurations, but the application still must configure them properly and handle resolution timeouts/errors. Do not assume every API call accepting a hostname is completely non-blocking across all configurations.

## 14. Backpressure: The NIO Transport Does Not Automatically Throttle Producers

In TCP, a client may read slowly and the network may become congested. The operating system will throttle via TCP flow/congestion control, yet a server application can still call `writeAndFlush` faster than the transport can consume.

Netty provides:

- `channel.isWritable()`: writability state managed by Netty.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: low/high thresholds for pending outbound data.
- `channelWritabilityChanged(...)`: callback when writability state changes.
- Write `ChannelFuture`: tracks the outcome of a specific write.

Example configuration **on accepted TCP channels**:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Meaning: when pending outbound data exceeds the high watermark, the channel can become **not writable**; when it drops below the low watermark, writability can recover. This is a signal for the producer to **pause or slow down**, not a hard RAM cap. Continuing to call `write` repeatedly can still cause buffers to grow.

```text
Producer -> Netty outbound buffer -> OS socket send buffer -> network -> client
  |                  |
  |                  +-- pending grows -> isWritable() = false
  |
  +-- must stop/slow data generation, not push endlessly into another queue
```

Distinguish:

- Java NIO `OP_WRITE` indicates **whether the transport can write** at a given moment.
- Netty `Channel.isWritable()` is a signal managing **capacity to accept more outbound writes** based on watermarks and other writability factors. **Do not equate** the two values.
- `writeFuture.isSuccess()` does not mean the client has processed the message. If business logic requires confirmation, design an application-layer ACK.

For UDP, there is no TCP receive window to naturally throttle the sender. Pacing, rate limiting, and queue limits are required; if delivery guarantees are needed, an appropriate reliability mechanism or a different transport must be considered.

## 15. Java NIO Transport, ByteBuf, and Codecs

Java NIO APIs use `ByteBuffer`; Netty uses **`ByteBuf`** at the application layer. Netty handles the interaction between them according to the transport implementation and allocator. Ordinary handlers **do not need** to work directly with `Selector` or `ByteBuffer`.

Common pitfalls:

| Situation | What to do |
|---|---|
| `ChannelInboundHandlerAdapter.channelRead` receives `ByteBuf` | Forward the message or release it via `ReferenceCountUtil.release(...)` once consumed |
| `SimpleChannelInboundHandler<ByteBuf>` | Automatically releases inbound `ByteBuf` after `channelRead0` by default |
| Passed `ByteBuf` to `channel.writeAndFlush` | Do not `release` immediately yourself; ownership is typically transferred to the pipeline |
| Need to keep `ByteBuf` after callback or use concurrently | Consider copying or calling `retain()` before passing, and balance with `release()` when done |
| TCP data is split/coalesced across reads | Use a framing decoder such as `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` |
| Adding `SslHandler` to the pipeline | Account for buffer/overhead and configure TLS independently of transport |

**ByteBuf lifecycle depends on the actual handler and message.** Do not assume that just because the transport is NIO, buffers do not need to be released. Reference counting belongs to Netty's memory management layer and can lead to direct memory leaks or `IllegalReferenceCountException` if mishandled.

### Does using TLS break portability?

Not necessarily. `SslHandler` is part of the pipeline and can be used with NIO, while the specific `SSLEngine`/TLS provider determines the cryptographic implementation. However, TLS versions, cipher suites, certificate trust, SNI, and TLS handler memory must be tested in the actual deployment environments. A native TLS provider may introduce separate dependencies.

## 16. Portability in Testing: EmbeddedChannel and Real TCP

`EmbeddedChannel` is useful for testing handlers/codecs independently of real sockets or networks:

```java
EmbeddedChannel test = new EmbeddedChannel(
    new LineBasedFrameDecoder(64),
    new StringDecoder(CharsetUtil.UTF_8)
);

try {
    test.writeInbound(Unpooled.copiedBuffer("A\n", CharsetUtil.UTF_8));

    String frame = test.readInbound();
    if (!"A".equals(frame)) {
        throw new AssertionError("Expected A, actual " + frame);
    }
} finally {
    test.finishAndReleaseAll();
}
```

Required imports: `EmbeddedChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `Unpooled`, and `CharsetUtil`.

**Limitation:** `EmbeddedChannel` tests pipeline logic and message flow, but does not perform TCP connect/accept, socket buffering, selector readiness, or real OS behavior. Therefore, a good testing strategy uses **two tiers**:

1. **Unit tests with EmbeddedChannel:** framing, oversized-frame errors, exception propagation, decoders/encoders, ByteBuf lifetime.
2. **Integration tests with real NIO channels:** IPv4/IPv6 loopback, abrupt connection close, port binding, timeouts, slow-reading clients, TLS, and real socket errors.

If your organization deploys on Linux/Windows/macOS, run critical integration tests on **the actual supported environments**; a test passing on Linux cannot prove IPv6 configuration or native libraries on Windows are also correct.

## 17. Common Errors When Choosing or Using the NIO Transport

| Symptom | Cause to check | Approach |
|---|---|---|
| `BindException: Address already in use` | Port/IP already bound; duplicate bind configuration | Use another port or port `0` for tests; check listeners |
| Client `Connection refused` | No TCP listener at target address or connection rejected | Check IP/port, server status, container/firewall |
| Server runs but external clients cannot connect | Bound to loopback, network namespace, routing, firewall | Inspect `listener.localAddress()`, real IP, and port mapping |
| `localhost` works sometimes and fails other times | Differences in IPv4/IPv6 resolution | Use explicit `127.0.0.1`/`::1` when testing |
| Netty reports incompatible Channel/EventLoop type | Mixing NIO group with native channel or vice versa | Use matching group/channel pairs for the transport |
| NIO server has many connections but is very slow | Blocking handler, CPU overload, or queue buildup | Measure event loop delay, offload blocking tasks, control backpressure |
| `isWritable() == false` persists | Slow client, congested network, large pending writes | Throttle producer; monitor pending/queue/timeouts |
| TCP echo sends fine but receives "stuck" or partial strings | Missing framing/decoder | Use newline/length-field framing |
| `IllegalReferenceCountException` or direct memory leak | Incorrect release or buffers held too long | Audit `ByteBuf` ownership and handlers |
| Works on this OS but native transport fails on another OS | Missing native binary or unsupported environment | Check availability and fall back to NIO |
| Native benchmark is slower than NIO | Different load, JDK, options, tuning, or codecs | Re-benchmark with identical workload, avoid conclusions from isolated numbers |

## 18. Hands-On Labs and Self-Check Questions

### Lab 1 — Observe multiple TCP clients

Run `NioEchoServer`, open multiple `NioEchoClient` sessions nearly concurrently, or write a client that sends multiple lines. Record `Channel.id()`, the event-loop thread name, `localAddress()`, and `remoteAddress()` on each child. Prove that **multiple child channels can share a worker EventLoop**, while still keeping separate pipelines and connection states.

### Lab 2 — Change the bind address

Switch the server from `127.0.0.1:8080` to `0.0.0.0:8080` (only within an authorized test network). Use the server's real interface IP from another machine, configuring the firewall appropriately. Explain why `0.0.0.0` makes sense at `bind` time but is not a valid destination address for a client to connect to.

### Lab 3 — Verify framing

Send two consecutive lines in a single `writeAndFlush`, then send one line split across two `write` calls before flushing. Observe that `LineBasedFrameDecoder` still produces the proper logical lines; if you remove the decoder, a handler receiving raw bytes has no guarantee of one read per message.

### Lab 4 — Portability checklist

Try running the same demo on two environments with different OS/JDK combinations. Record JDK, Netty version, OS, bind/connect addresses, IPv4/IPv6 results, timeouts, and basic throughput. If differences appear, determine whether they stem from code, DNS, routing, firewall, TCP sockets, or the transport.

### Quick Questions with Answers

1. **What does Netty NIO use `Selector` for?** To monitor readiness of multiple I/O sources and dispatch non-blocking operations across a set of event loops.
2. **Does `OP_WRITE` mean the peer has finished reading all data?** No. It only relates to the transport's ability to write at the time of observation.
3. **Does every TCP client require one Java thread?** No. One NIO event loop can manage many channels.
4. **Does the NIO transport work on Windows/macOS/Linux?** Yes on supported JVMs/Netty versions, though environment and network behavior must be tested.
5. **Can `NioServerSocketChannel` be used for UDP?** No; UDP uses `NioDatagramChannel` with `Bootstrap`.
6. **Does switching from NIO to epoll only require changing one Channel class?** No. It requires the matching native event loop group/channel pair, dependencies, and suitable runtime conditions.
7. **Does a successful write `ChannelFuture` prove the message reached the receiving application logic?** No. An application-layer acknowledgment is needed if business logic requires it.
8. **Does `EmbeddedChannel` reproduce OS TCP retransmission/selectors?** No. It is for testing pipelines; real TCP tests are needed for those transport behaviors.

## 19. Principles to Carry Forward into Subsequent Netty Sections

**Java NIO transport** is a solid foundation for learning and deploying cross-platform Netty clients/servers: `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel`, and `NioDatagramChannel` let applications use Java NIO without directly managing `Selector`.

When designing systems, keep clear boundaries:

- **Transport** is responsible for I/O interaction with sockets/the OS.
- **Channel and EventLoop** provide lifecycle, execution context, and asynchronous APIs.
- **Pipeline and handlers** manage framing, codecs, TLS, messages, and business logic.
- **The application** must throttle producers, manage `ByteBuf`, and define timeout, retry, and backpressure policies.

Netty's portability enables code reuse across environments; **system correctness** also comes from testing assumptions about network addresses, schedulers, buffers, and OS limits. Mastering NIO before choosing epoll/kqueue helps you evaluate the right transport with measured evidence rather than just technology names.
