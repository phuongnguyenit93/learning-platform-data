# Epoll on Linux and kqueue on Supported Operating Systems

> **Chapter:** Transport  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Netty's native epoll/kqueue transports, event-driven I/O mechanisms, transport selection, compatibility, and TCP/UDP client/server implementation.

Netty enables asynchronous client/server programming through a relatively unified API: **EventLoopGroup**, **Channel**, **ChannelPipeline**, **ChannelFuture**, and handlers. Underneath these APIs, however, how the operating system notifies that a socket is ready for reading/writing can differ. On Linux, the key mechanism is **epoll**; on macOS and some BSD-family operating systems, the corresponding mechanism is **kqueue**.

Netty provides **native transports** for supported platforms. When an application selects the right transport and has a compatible native library, Netty can use epoll or kqueue instead of the standard Java NIO Selector. This lesson focuses on explaining their nature, how to choose and use them, potential benefits, and operational limits to keep in mind.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, transport knowledge is the foundation for building TCP/UDP clients/servers, organizing codec and handler pipelines, managing ByteBuf/reference counting, handling backpressure, integrating TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

**Expected outcome:** After this lesson, you will be able to distinguish epoll, kqueue, and Java NIO; configure a Netty server per operating system with fallback; explain why readiness does not mean data has been processed; and establish criteria to evaluate effectiveness and safety when using native transports.

## 1. The Problem: One Thread Serving Many Sockets

Suppose a server holds tens of thousands of TCP connections. Most of the time, those connections are waiting for data. A thread-per-connection model using blocking read calls would have to maintain a huge number of threads, driving up memory and context-switching costs.

The **Reactor** pattern is commonly used instead:

1. Register sockets with an I/O event monitoring mechanism.
2. An EventLoop thread waits for the operating system to notify which sockets **can proceed** with read/write operations.
3. The EventLoop processes ready sockets, dispatching events into the corresponding **ChannelPipeline**.
4. Handlers execute quickly, and then the EventLoop returns to serve other sockets.

~~~mermaid
flowchart LR
    A[Socket A] --> K[Kernel readiness API]
    B[Socket B] --> K
    C[Socket C] --> K
    K --> E[Netty EventLoop]
    E --> P1[Pipeline A]
    E --> P2[Pipeline B]
    E --> P3[Pipeline C]
    P1 --> H1[Handlers A]
    P2 --> H2[Handlers B]
    P3 --> H3[Handlers C]
~~~

**Readiness** means the required I/O condition is observed to be ready at a point in time: for instance, the socket has bytes to read, the socket has a close state to handle, or the write buffer has space. It does **not** mean an entire application message has arrived, that an arbitrary read/write operation will always complete immediately, or that the receiver has finished business processing.

This also explains why Netty returns a **ChannelFuture** for asynchronous operations. A succeeded write future is not an application-layer confirmation that the peer has read, saved, or committed the data.

## 2. How Does Epoll Work on Linux?

**epoll** is Linux's I/O multiplexing mechanism. An application registers file descriptors/sockets to monitor with an epoll instance and then waits for ready events. At the system level, the calls commonly mentioned are:

| Linux API | Conceptual function |
| --- | --- |
| **epoll_create1** | Creates an epoll instance to monitor descriptors |
| **epoll_ctl** | Adds, modifies, or removes descriptors and the event types to observe |
| **epoll_wait** | Waits for/retrieves ready I/O events |

Netty hides most of those system calls behind **EpollEventLoop**, **EpollEventLoopGroup**, and Channels such as **EpollServerSocketChannel** or **EpollSocketChannel**. Handler authors still receive events via **channelRead**, **channelActive**, **channelInactive**, and still write via **writeAndFlush**.

### Level-triggered and edge-triggered

Two notification modes are often compared:

- **Level-triggered (LT):** while the condition remains true, the next wait call can continue reporting the socket as ready. For example, unread bytes remain in the socket.
- **Edge-triggered (ET):** notifications focus on transitions in readiness state. If available data is not drained before stopping, the application may not receive a new notification as expected just because old data is still sitting there.

~~~text
Example: socket has 100 bytes ready

LT: read 30 bytes -> 70 bytes remain -> wait mechanism can continue reporting readable
ET: receives readable signal -> must read until socket temporarily runs out of data
    or non-blocking operation reports no more bytes yet (EAGAIN/EWOULDBLOCK)
~~~

At the Netty level, actual reading belongs to the transport and EventLoop, so ordinary handlers **do not call epoll_wait directly and do not write read loops up to EAGAIN**. Use Netty's APIs and avoid altering event-triggering options unless you understand the consequences. Native epoll may provide **EpollChannelOption.EPOLL_MODE** when supported by the version and Channel; this is an epoll-specific option, not a ChannelOption usable on NIO/kqueue.

**Latency note:** Epoll helps the EventLoop monitor many descriptors efficiently under suitable conditions, but it does not guarantee an application becomes faster simply by switching from NIO to epoll. Channel count, CPU, codecs, TLS, GC, memory, network configuration, and how handlers use the EventLoop can still be the primary bottlenecks.

## 3. Kqueue on macOS and Supported Operating Systems

**kqueue** provides an event monitoring mechanism on supported operating systems, typically **macOS** and several BSD variants. Calling **kqueue()** creates the monitoring queue; **kevent()** is typically used to register/modify event filters and retrieve occurred events.

Some basic concepts:

| kqueue Concept | Meaning |
| --- | --- |
| **kqueue()** | Creates an event queue object |
| **kevent()** | Registers/modifies monitoring and waits for/retrieves events |
| **EVFILT_READ** | Monitors readable conditions |
| **EVFILT_WRITE** | Monitors writable conditions |
| **EV_ADD / EV_DELETE** | Adds or removes filters |
| **EV_CLEAR** | A flag relevant to how event state is cleared/recorded |

Kernel-level details and trigger flags are not identical to epoll; do not assume **EV_CLEAR** is a 1:1 equivalent of every semantic of **EPOLLET**. Netty provides corresponding native classes such as **KQueueEventLoopGroup**, **KQueueServerSocketChannel**, and **KQueueSocketChannel** to keep the application interface unified.

Kqueue can support many filter types at the OS level. In the context of Netty network transport, the focus is **socket readiness and Channel lifecycle**; do not infer that every kqueue filter is exposed as a direct API by the Netty transport.

## 4. Comparing Java NIO, epoll, and kqueue

| Criterion | Java NIO transport | Native epoll transport | Native kqueue transport |
| --- | --- | --- | --- |
| EventLoopGroup class | **NioEventLoopGroup** | **EpollEventLoopGroup** | **KQueueEventLoopGroup** |
| TCP server Channel | **NioServerSocketChannel** | **EpollServerSocketChannel** | **KQueueServerSocketChannel** |
| TCP client Channel | **NioSocketChannel** | **EpollSocketChannel** | **KQueueSocketChannel** |
| UDP Channel | **NioDatagramChannel** | **EpollDatagramChannel** | **KQueueDatagramChannel** |
| Underlying mechanism | Java NIO Selector, implementation depends on JDK/OS | Native epoll on Linux | Native kqueue on compatible platforms |
| Bundled native library | Usually no separate native transport dependency needed | Requires compatible artifact/native library | Requires compatible artifact/native library |
| Specialized options | Standard ChannelOptions suited to Channel | Has epoll-specific options | Has kqueue-specific options |
| Portability | Usually most convenient when running cross-platform | Only selectable when native epoll is available | Only selectable when native kqueue is available |
| Performance | Depends on JDK, OS, workload, configuration | Must be measured in practice | Must be measured in practice |

**Both epoll and kqueue are readiness notification mechanisms.** They do not turn a TCP write command into an application confirmation that the message was received or processed. Nor do they automatically solve the problem of a handler doing too much work on the EventLoop.

### Java NIO may also use epoll/kqueue underneath

**NioEventLoopGroup** uses **Java NIO Selector** — an abstraction API provided by the JDK. On many JDK/Linux builds, the Selector implementation **may also use epoll**; on some JDK/macOS builds, it may rely on kqueue or another OS mechanism. Therefore, comparing native epoll with NIO on Linux **is not simply "epoll vs. classic select()"**.

The main difference is that Netty's native transport has its own integration path and specialized options, whereas NIO goes through the JDK's Selector abstraction. The actual kernel mechanism used by Java NIO varies by JDK and OS. To conclude when native is faster, you must benchmark with the same workload and environment.

### Platforms to watch out for

- **Linux:** epoll exists at the kernel level, but Netty native epoll is only available when there is a matching library bundle for the architecture, runtime environment, and Netty version.
- **macOS:** typically uses native kqueue when the right dependency for CPU/OS is present; if not, NIO is a reasonable fallback.
- **FreeBSD/BSD family:** the OS may have kqueue, but you must verify **whether Netty publishes compatible native binaries for the exact OS/CPU/version in use**. Having a kernel kqueue API does not mean Netty's native transport is ready.
- **Windows:** does not use Netty's native epoll or kqueue; for these examples, choose NIO.
- **Containers and WSL:** you must consider **the actual OS kernel, CPU, native libraries, libc, and runtime environment**, not just the developer machine's OS name. A Linux container running on a Linux kernel can use epoll when compatible native libraries are present.

Relying solely on **os.name** to decide whether to use a native transport is insufficient. In production code, use **Epoll.isAvailable()** and **KQueue.isAvailable()** and fall back if needed.

## 5. Preparing Native Transport Dependencies

Standard Netty classes like **Bootstrap**, **ServerBootstrap**, **ChannelPipeline**, codecs, and handlers are used similarly across all transports. To **compile Java code referencing both Epoll and KQueue**, the project must have the corresponding Java modules on the classpath. For native to actually work, the runtime also needs the native library with the **classifier** matching the OS and CPU architecture.

Maven example using a unified Netty version (replace **NETTY_VERSION** with the actual compatible version):

~~~xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>

    <!-- Contains Java API for the native epoll transport. -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>

    <!-- Contains Java API for the native kqueue transport. -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-kqueue</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>
</dependencies>
~~~

Add the native binary **per deployment environment**. For instance, a commonly used artifact for Linux x86-64:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <version>NETTY_VERSION</version>
    <classifier>linux-x86_64</classifier>
</dependency>
~~~

Example for macOS running on Apple Silicon:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-kqueue</artifactId>
    <version>NETTY_VERSION</version>
    <classifier>osx-aarch_64</classifier>
</dependency>
~~~

These classifiers are **common examples**, not an exhaustive support list or guarantee for every Netty release. Artifact names, available native binaries, and dependency relationships may differ across version lines. When building for production, verify the actual release repository for the exact **Netty version + OS + CPU**; for Linux ARM64 or macOS x86-64, select the corresponding classifier if provided by that release. If packaging for multiple platforms, use appropriate build profiles/conditions or distribute the required runtime artifacts.

**Rule:** Netty modules should use the same version and compatible branch. Mixing versions of **netty-common**, **netty-transport**, **netty-handler**, and native artifacts can cause class linkage errors, runtime errors, or native library loading failures.

## 6. Selecting Native Transport with Fallback in Java

The example below illustrates a **Netty TCP echo server**. It prefers epoll if available; otherwise it tries kqueue; finally it falls back to NIO. All three paths share the **same business pipeline**, so changing the transport requires no rewriting of decoders or handlers.

The example uses Netty APIs from the **4.1.x** branch; ensure the compile classpath has the corresponding native classes as shown in the dependency section above. Falling back via **isAvailable()** handles the case where the native binary fails to load; if even the Java module is missing from the compile/runtime classpath, you must add the dependency or use a platform-specific build structure.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ServerChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NativeTransportEchoServer {
    private static final class Selected {
        final String name;
        final EventLoopGroup boss;
        final EventLoopGroup workers;
        final Class<? extends ServerChannel> serverChannelType;

        Selected(String name, EventLoopGroup boss, EventLoopGroup workers,
                 Class<? extends ServerChannel> serverChannelType) {
            this.name = name;
            this.boss = boss;
            this.workers = workers;
            this.serverChannelType = serverChannelType;
        }
    }

    private static Selected chooseTransport() {
        if (Epoll.isAvailable()) {
            return new Selected("epoll",
                new EpollEventLoopGroup(1),
                new EpollEventLoopGroup(),
                EpollServerSocketChannel.class);
        }
        if (KQueue.isAvailable()) {
            return new Selected("kqueue",
                new KQueueEventLoopGroup(1),
                new KQueueEventLoopGroup(),
                KQueueServerSocketChannel.class);
        }
        return new Selected("nio",
            new NioEventLoopGroup(1),
            new NioEventLoopGroup(),
            NioServerSocketChannel.class);
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       future.cause().printStackTrace();
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Selected selected = chooseTransport();
        System.out.println("Transport: " + selected.name);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(selected.boss, selected.workers)
                .channel(selected.serverChannelType)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            // Wait only on main, never call sync() inside an EventLoop callback.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Listening on 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            selected.boss.shutdownGracefully().syncUninterruptibly();
            selected.workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

If you have the **netcat** tool, after starting the server, open another terminal and type:

~~~text
nc 127.0.0.1 8080
xin chao
echo: xin chao
~~~

You can also open multiple connections to the server and send different lines. The same application will print **Transport: epoll**, **Transport: kqueue**, or **Transport: nio** depending on the actual runtime capability.

### Why must EventLoopGroup and Channel belong to the same family?

Each EventLoop group has its own way of registering and handling I/O events for the corresponding Channel type:

~~~text
EpollEventLoopGroup  <-> EpollServerSocketChannel / EpollSocketChannel
KQueueEventLoopGroup <-> KQueueServerSocketChannel / KQueueSocketChannel
NioEventLoopGroup    <-> NioServerSocketChannel / NioSocketChannel
~~~

Do not mix **EpollEventLoopGroup** with **NioServerSocketChannel** or use **NioEventLoopGroup** for **KQueueSocketChannel**; these transport types are not designed for arbitrary cross-registration. The same principle applies to boss/worker groups: when a server uses a native transport, accepted child Channels must register into a compatible worker group.

**ChannelPipeline stays unchanged:** LineBasedFrameDecoder frames TCP byte lines; StringDecoder converts ByteBuf to String; EchoHandler handles business logic; StringEncoder encodes outbound Strings. ByteBuf ownership, handler ordering, and asynchronous write behavior must still be followed just as with NIO.

### Explicit selection or automatic?

In production environments, you can allow configuring **transport=nio|epoll|kqueue|auto**:

- **auto:** use native when possible, fall back to NIO; suited for tools and apps needing cross-platform execution.
- **mandatory epoll/kqueue:** if native is unavailable, fail startup with the cause to avoid silently running differently from operational requirements.
- **nio:** useful when a stable baseline is needed or when native transport has not yet been verified on the target platform.

When you need to know why native failed to load, inspect **Epoll.unavailabilityCause()** or **KQueue.unavailabilityCause()** in the unavailable branch and log the cause in a controlled way. There is no need to log a failure stack trace for a transport inapplicable to the OS every time the app starts successfully via fallback.

## 7. Does Native Transport Apply to Clients and UDP?

Yes. Transport selection is not only for TCP servers. With **Bootstrap** for a TCP client, you must select the appropriate EventLoopGroup and Channel:

| Scenario | Java NIO | Linux epoll | Compatible Kqueue |
| --- | --- | --- | --- |
| TCP client | **NioSocketChannel** | **EpollSocketChannel** | **KQueueSocketChannel** |
| Listening TCP server | **NioServerSocketChannel** | **EpollServerSocketChannel** | **KQueueServerSocketChannel** |
| UDP datagram | **NioDatagramChannel** | **EpollDatagramChannel** | **KQueueDatagramChannel** |

Example of a TCP client **using epoll on Linux only when native is available**. The client connects to the echo server from section 6, sends a line, prints the reply, and closes the channel:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class EpollEchoClient {
    public static void main(String[] args) throws InterruptedException {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Epoll native unavailable", Epoll.unavailabilityCause());
        }

        EventLoopGroup group = new EpollEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(EpollSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String reply) {
                                    System.out.println("Server: " + reply);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    error.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel channel = bootstrap.connect("127.0.0.1", 8080)
                                       .sync().channel();
            channel.writeAndFlush("xin chao\n").sync();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

The client uses the **EpollEventLoopGroup + EpollSocketChannel** pair. The **sync()** calls in the example only run on the **main** thread to simplify a one-shot program; the reply-receiving handler still runs asynchronously on the EventLoop without blocking. For long-lived clients, handle connect/write futures with listeners, manage retries, and only shut down the group when the application exits.

**UDP:** For datagrams, the pipeline usually receives **DatagramPacket** containing the sender address and ByteBuf content. UDP preserves datagram boundaries but does not guarantee delivery, ordering, or deduplication. Switching from NioDatagramChannel to EpollDatagramChannel/KQueueDatagramChannel does not add these guarantees. If the application requires acknowledgment, retries, deduplication, or sequencing, it must be designed at the protocol layer.

**Unix domain sockets:** Some Netty native transports support Channels for Unix domain sockets with dedicated APIs. Support depends on the transport, OS, and Netty version; do not automatically assume they are a drop-in replacement for TCP over IP addresses.

## 8. Native Options: Use Only When Justified

Epoll and kqueue may allow configuring certain socket/OS-level features that standard Java NIO transports do not expose in the same way. For example, some Netty epoll releases support **EpollChannelOption** for behaviors like **EPOLL_MODE** or Linux-specific socket options.

When using them:

1. Verify the **exact Channel type** and API of the chosen Netty version.
2. Verify that the **kernel/OS** executes that option as desired.
3. Apply to **ServerBootstrap.option(...)** for the listening socket or **childOption(...)** for newly accepted sockets, depending on purpose.
4. Keep a fallback or alternative configuration when running NIO/kqueue.
5. Measure effectiveness under the application's workload instead of turning on every optimization flag blindly.

An example of **SO_REUSEPORT** (when supported by the OS, Netty version, and Channel type) is allowing multiple compatible sockets to bind the same address/port according to kernel rules. This is not an option that can be arbitrarily enabled with a generic socket flag across all environments; when using it, verify bind conditions, permissions, and connection distribution.

**Caution:** Native transports often provide extra capabilities, but they do not automatically guarantee identical behavior across all kernels. Avoid treating similarly named options across transports as proof of identical semantics.

## 9. EventLoop, ByteBuf, and Backpressure Responsibilities Do Not Change

### EventLoop must still remain unblocked

An epoll or kqueue EventLoop can serve many Channels. If **channelRead** invokes synchronous SQL, waits on blocking HTTP, calls **Thread.sleep()**, or calls **Future.sync()**, the EventLoop waits instead of processing other connections. Native transport **does not make those blocking operations asynchronous**.

If blocking business logic is required, offload it to a bounded executor, monitor queue depth, and return results via ChannelFuture/pipeline. For CPU-heavy callbacks, consider worker count, processors, batching, and workload volume. Merely increasing EventLoop thread count can increase contention without fixing the slow part.

### ByteBuf still uses reference counting

Netty uses **ByteBuf** with an explicit ownership model; in many cases it is reference-counted. When a handler receives a ByteBuf:

- **Forward** with **ctx.fireChannelRead(msg)** to hand processing responsibility downstream.
- **Consume** the buffer without handing it off elsewhere, then release it at the right time.
- **Keep** it after the callback or pass it to another write path by calling retain or copying according to contract.
- With **SimpleChannelInboundHandler<ByteBuf>**, the handler auto-releases the message after **channelRead0** by default; do not use the buffer after auto-release without retaining it.

Native transports do not change these ownership rules. Direct/pooled ByteBuf leaks can exhaust application memory even when heap GC looks normal.

### Backpressure still needs control

When the receiver reads slowly, asynchronous **writeAndFlush** does not mean you can queue infinitely. A channel can transition to **not writable** when pending outbound bytes exceed configured thresholds; monitor **Channel.isWritable()**, **channelWritabilityChanged**, and **WriteBufferWaterMark**.

A common policy: bound the number of pending messages, temporarily throttle data producers, resume when the Channel becomes writable, and attach deadlines to requests. If the application uses **AUTO_READ=false** to reduce inbound load, it must design when to call **read()** or re-enable reading; otherwise, the connection can stall.

### TLS still belongs to the pipeline

TLS is typically handled via **SslHandler**. On inbound, encrypted bytes pass through SslHandler before application decoders; on outbound, responses go through application encoders and then SslHandler before reaching the socket.

**Channel active** does not necessarily mean the TLS handshake has succeeded. Monitor **handshakeFuture**, timeouts, peer verification, and TLS errors separately. Performance comparisons across NIO/epoll/kqueue must keep TLS settings equivalent, because encryption and handshake costs can outweigh differences between transports.

## 10. Diagnosing When Native Transport Is Unavailable

A server that runs fine on a dev machine but chooses NIO or fails to start native on another server may be caused by:

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| **Epoll.isAvailable() == false** on Linux | Missing native artifact, wrong CPU/classifier, library failed to load, restricted environment | Inspect **unavailabilityCause()**, dependencies, and runtime |
| **KQueue.isAvailable() == false** on macOS | Wrong-architecture native artifact, incompatible binary, missing dependency | Verify classifier, actual OS/CPU, and load cause |
| **UnsatisfiedLinkError** or JNI load error | Native binary absent/incompatible, blocked from loading, or temp directory issue | Inspect distribution and native loading environment |
| **NoClassDefFoundError / NoSuchMethodError** | Missing native Java module or Netty version conflict | Audit dependency tree and align versions |
| Server starts with NIO unexpectedly | Fallback ran because native was unavailable | Log selected transport, verify deployment target |
| **IllegalArgumentException** when registering Channel | Incompatible EventLoopGroup and Channel, or unsupported option | Pair matching transport family and Channel type |
| Throughput drops after switching to native | Different workload/memory/CPU/TLS/backpressure or configuration | Run controlled benchmarks, find bottleneck via metrics |

When fallback succeeds, the application should log the **selected transport** and the reason native was not used at an appropriate log level. If native is mandatory, configure strict mode so the app fails clearly at startup.

### Challenges specific to container deployments

Do not only look at the CPU architecture of the build machine. The runtime image may be based on a different **libc** family, or deployed onto a different CPU than the CI runner. JNI/native libraries, library loading permissions, and temporary file extraction mechanisms can affect native transport usability. Call **isAvailable()** in the actual runtime environment and check the root cause log before assuming epoll/kqueue has a kernel bug.

## 11. Evaluating Performance Properly

Epoll and kqueue have the potential to reduce certain I/O overheads on suitable platforms, but there is no formula stating **native is always faster than NIO**. When benchmarking, keep conditions equivalent:

| Metric Group | What to measure |
| --- | --- |
| Volume | Concurrent connections, requests/sec, bytes/sec, message size |
| Latency | End-to-end p50/p95/p99, connect latency, and read/write times |
| Resources | Process and kernel CPU, heap/direct RAM, GC, thread count |
| Stability | Timeouts, connection resets, read/write errors, outbound queue |
| EventLoop | Callback duration, scheduled task delay, load per EventLoop |
| Operations | Reproducibility, how native libraries are built and deployed, fallback |

Run sequentially on the same machine/JDK, with the same codecs, thread count, TCP/TLS settings, client generator, and duration. Generate enough load to observe the saturation point; if the load-generating client is the bottleneck, server measurements will be misleading. Observe both tail latency and overload errors, not just average throughput.

Factors often more important than transport choice: handlers blocking the EventLoop, frame decoders handling overly large data, retained ByteBuf memory, unthrottled writes, kernel/socket limits, TLS, or database latency.

## 12. Testing Transports and Pipelines

### OS-independent pipeline unit tests

To verify framing and codecs, use **EmbeddedChannel**. JUnit 5 example:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TransportIndependentPipelineTest {
    @Test
    void decodesOnlyWhenLineIsComplete() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertTrue(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));
            assertEquals("xin chao", channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test above verifies the decoder/pipeline contract: a TCP line split into multiple chunks must still be reassembled properly. **EmbeddedChannel does not use real epoll/kqueue** and does not prove that native transport can load or run on the deployment machine.

### Integration tests to run on the target OS

1. **Linux with native:** verify **Epoll.isAvailable()**, start **EpollEventLoopGroup + EpollServerSocketChannel**, connect a real client, send split frames, and verify responses.
2. **macOS or compatible OS:** similarly with **KQueue.isAvailable()**, KQueueEventLoopGroup, and KQueueServerSocketChannel.
3. **Fallback:** run when the native library is absent/unavailable while the Java module still exists, confirming NIO starts and the protocol remains unchanged.
4. **Connection errors and socket close:** test connect timeout, unexpected server close, writing to a slow-reading peer, TLS handshake failures; check futures and pending request cleanup.
5. **Leaks and backpressure:** run under load long enough, monitoring direct memory, ByteBuf leak detector, writable state, and pending outbound bytes.
6. **UDP:** if using DatagramChannel, test oversized/malformed datagrams, dropped/duplicated/reordered packets artificially introduced in the test environment, and application-level retry behavior.

If the CI environment lacks the corresponding OS/native setup, you may **intentionally skip** OS-specific integration tests, but they must be run on the target environment before claiming compatibility. Unit tests with EmbeddedChannel should still run on all platforms.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Epoll is asynchronous, whereas kqueue is synchronous." | Both are event readiness mechanisms; Netty exposes asynchronous APIs on top of them. |
| "Running on Linux guarantees Epoll.isAvailable() is always true." | Netty also needs matching native binary/classifier/runtime. |
| "Choosing epoll makes every handler automatically run in parallel." | Callbacks on a single EventLoop still share a thread and must stay fast. |
| "Native transport changes TCP framing logic." | TCP is still a byte stream; framing and codecs are still required as usual. |
| "writeFuture succeeding means the client processed it." | The future reflects Netty's I/O operation, not remote business confirmation. |
| "Kqueue works on any OS that has the kqueue API." | Native transport also depends on Netty binaries supporting the specific OS/CPU. |
| "Switching to native automatically solves backpressure." | The application must still bound outbound queues and throttle load. |
| "All native options are portable across epoll, kqueue, and NIO." | Each transport has its own supported set of options and semantics. |
| "EmbeddedChannel already tests epoll/kqueue." | EmbeddedChannel tests the pipeline in memory; native needs integration tests on a real OS. |

## 14. Practice Exercises and Self-Assessment Questions

1. Trace the data path from a Linux socket through **epoll → EpollEventLoop → ChannelPipeline** to the business handler. Where is the **readiness** notification, and where is the application response?
2. Explain the difference between **level-triggered** and **edge-triggered**. Why must a non-blocking read loop pay attention to draining available data when using edge-triggering?
3. List valid pairs of **EventLoopGroup** and **Channel class** for TCP server/client on Linux, macOS, and NIO.
4. Modify the server example so that when **transport=epoll** is configured but native is unavailable, the application fails with **Epoll.unavailabilityCause()** instead of falling back.
5. Run the example with NIO and native on the same Linux machine, measuring p95 latency, CPU, and throughput with many idle connections; then repeat under heavy load and compare.
6. Build a UDP echo using **NioDatagramChannel** and swap in the corresponding native datagram transport; explain which delivery guarantees **do not** change.
7. Introduce a 2-second blocking task into a handler and observe the impact on multiple connections sharing the EventLoop. Where must the architecture be fixed?
8. An application runs on Linux ARM64 but only packages the native classifier for Linux x86-64. Predict the result of **Epoll.isAvailable()**, the diagnostic steps, and the safe fallback behavior.

**Key takeaway:** Epoll on Linux and kqueue on compatible operating systems allow Netty to receive I/O events using the OS's native mechanisms. Applications still use familiar Channels, EventLoops, and pipelines; what changes is the **EventLoopGroup/Channel pair**, native libraries, and environment-appropriate configuration. Choose the transport based on **actual runtime availability**, verify with integration tests and controlled benchmarks, and always uphold the rules of not blocking the EventLoop, managing ByteBuf, and handling backpressure.
