# Choosing EventLoopGroup and Channel Class from the Same Transport

In the **Transport** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, transport configuration is one of the first decisions when writing an asynchronous client/server. Netty decouples network-handling APIs (`Channel`, `EventLoop`, `ChannelPipeline`, `ChannelHandler`) from how the operating system performs I/O. Thus, the same TCP decoding pipeline can run on Java NIO or a native transport, but **`EventLoopGroup` and the `Channel` class must be compatible with each other**.

Core practical rule:

> **Choose the transport first, then take EventLoopGroup and Channel classes from the same transport family for each role: server, client, or UDP.** Do not pair an `EpollEventLoopGroup` with `NioSocketChannel`, or a `NioEventLoopGroup` with `KQueueServerSocketChannel`.

This lesson focuses on how to pair them properly, how to make decisions, and how to detect misconfigurations. Topics such as TCP framing, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` remain crucial regardless of the chosen transport.

## 1. Understanding the Word "Transport" in Netty

Here, **transport** means how Netty interacts with Java and OS I/O mechanisms. For example, **NIO** is based on Java NIO/`Selector`, while **epoll** and **kqueue** are native transports integrating with the corresponding I/O mechanisms on supported operating systems.

Distinguish three axes of choice:

| Axis | Question to answer | Examples |
| --- | --- | --- |
| **Transport implementation** | Through which mechanism does Netty manage readiness/I/O? | NIO, epoll, kqueue |
| **Channel/socket type** | What kind of communication does the application use? | TCP server, TCP client, UDP datagram |
| **Application protocol and pipeline** | How are bytes framed, decoded, secured, and processed? | HTTP, length-prefixed TCP, line-based TCP, TLS |

**TCP is not the name of an EventLoopGroup.** TCP is a data transport protocol; to use TCP in Netty, the application must still pick an implementation, such as `NioSocketChannel` or `EpollSocketChannel`.

Similarly, **UDP does not inherently mean non-blocking**. In Netty, UDP is represented by a `DatagramChannel` matching the chosen transport. Decoding payloads, validating lengths, authenticating, and replying to datagrams belong to pipeline/application logic.

## 2. Pairing Matrix for EventLoopGroup and Channel Classes

Common pairs in **Netty 4.1.x**:

| Transport | EventLoopGroup | TCP server | TCP client / accepted connection | UDP |
| --- | --- | --- | --- | --- |
| **Java NIO** | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` | `NioDatagramChannel` |
| **Linux epoll** | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` | `EpollDatagramChannel` |
| **kqueue** (supported macOS/BSD) | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` | `KQueueDatagramChannel` |

Remember them in triads:

```text
NIO:
  NioEventLoopGroup
    ├── NioServerSocketChannel   (TCP listener)
    ├── NioSocketChannel         (TCP client / child socket)
    └── NioDatagramChannel       (UDP)

epoll:
  EpollEventLoopGroup
    ├── EpollServerSocketChannel
    ├── EpollSocketChannel
    └── EpollDatagramChannel

kqueue:
  KQueueEventLoopGroup
    ├── KQueueServerSocketChannel
    ├── KQueueSocketChannel
    └── KQueueDatagramChannel
```

Do not pair things just because "their names look similar." For I/O, each transport requires an EventLoop capable of registering and serving the exact Channel type it manages. If mismatched, `register()`/`bind()`/`connect()` operations can fail when Netty checks compatibility between the EventLoop and Channel.

### 2.1. A TCP server has two distinct sides

In `ServerBootstrap`, `.channel(...)` specifies the **Channel used to listen for connections**; it is not the Channel for each accepted client.

```mermaid
flowchart LR
    B["ServerBootstrap<br/>.channel(NioServerSocketChannel.class)"] --> S["Server Channel<br/>registered on boss NioEventLoopGroup"]
    S -->|"accept()"| C["Accepted child Channel<br/>NioSocketChannel"]
    C --> W["worker NioEventLoopGroup"]
    W --> P["childHandler<br/>Client's ChannelPipeline"]
```

Example:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(childInitializer);
```

When a server uses `NioServerSocketChannel`, TCP child Channels are created via the server socket's NIO mechanism, usually `NioSocketChannel`. `childHandler` installs the pipeline for child Channels; do not pass `.channel(NioSocketChannel.class)` to configure a TCP server.

**Both the boss group and the worker group must match the Channels each group will register.** The simplest and clearest configuration is choosing the same transport for both groups. Boss handles accept; worker handles I/O on accepted connections. The two groups can have different thread counts, but thread count does not determine the transport family.

### 2.2. TCP client uses Bootstrap

A client actively initiates connections, so it uses `Bootstrap` with one group and the socket Channel type of the chosen transport:

```java
Bootstrap bootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(clientInitializer);
```

Here, `NioSocketChannel` is the Channel connecting to the server. A TCP client **does not** use `NioServerSocketChannel`. Server and client can use **different transports on different machines** (for example, an NIO client on Windows and an epoll server on Linux): they still communicate over TCP. Compatibility rules apply **between the EventLoopGroup and Channel class within the same process**, not requiring both network endpoints to use the same Netty APIs.

### 2.3. UDP uses Bootstrap and DatagramChannel

UDP does not need `ServerBootstrap`/accept like TCP. Applications typically use `Bootstrap`, attach a `DatagramChannel` matching the group, and call `bind(...)` to receive datagrams:

```java
Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(datagramHandler);

Channel channel = udp.bind("127.0.0.1", 9002).sync().channel();
```

`channel` represents the UDP socket. Each inbound datagram has a sender address (`sender()`) and content (`content()`); there is no new TCP child Channel per sender.

## 3. Quick Selection Table by Platform and Goal

| Environment / requirement | Starting choice | What to check |
| --- | --- | --- |
| Learning Netty, cross-platform execution, first example | **NIO** | Appropriate JDK and Netty NIO components; correct Channel setup |
| Linux server needing to test native transport | **epoll** | Native dependency matching OS/architecture; `Epoll.isAvailable()` |
| macOS or supported BSD server needing native transport | **kqueue** | Native dependency matching OS/architecture; `KQueue.isAvailable()` |
| Running across multiple OSes or single shared package | **NIO default or fallback when native unavailable** | Do not reference native classes if dependencies are actually absent |
| Need Linux-specific native socket features | **epoll** if feature is supported by Netty/version | Option compatibility, kernel, OS privileges, native library |
| No real sockets needed in handler/codec unit tests | **EmbeddedChannel** | Verifies pipeline/ownership; not for measuring real transport |

Native transports **are not always faster than NIO on every workload**. Gains depend on OS, Netty version, connection count, message size, read/write pattern, TLS, handlers, allocator, configuration, and machine resources. Measure throughput, tail latency, CPU, connection count, I/O errors, and memory under realistic workloads.

If you only need to build an initial TCP echo server, **NIO is a sensible starting point** because it reduces native library dependencies and makes learning EventLoop, Channel, and pipeline easier.

## 4. Complete Example: TCP Echo Server Using NIO

The example uses Netty 4.x with line framing: one line received from the client is one message; the server replies `echo: <message>`. This section intentionally uses common Netty APIs so swapping transports later is straightforward.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NioEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(2);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String message) {
                                        ctx.writeAndFlush(
                                            "echo: " + message + "\n");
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

            Channel server = bootstrap.bind("127.0.0.1", 9001)
                .sync()
                .channel();
            System.out.println("TCP listening: 127.0.0.1:9001");

            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

If `nc` is available in your environment, run:

```bash
nc 127.0.0.1 9001
xin chao
```

Response from the server: `echo: xin chao`. The pipeline includes `LineBasedFrameDecoder` so a single TCP read is never mistaken for a complete message. `StringDecoder`/`StringEncoder` convert between bytes and UTF-8 text. The handler receives `String`, so it does not have to manually `release()` a `ByteBuf` in this code.

In the example, `bind(...).sync()` and `closeFuture().sync()` run only on the **`main` thread**; you must never call `sync()`/`await()` to wait for I/O operations inside a callback running on the EventLoop.

**Key point about transport:** `boss` and `worker` are both `NioEventLoopGroup`, and the server Channel is `NioServerSocketChannel`. Handlers do not need to know whether the group is NIO, epoll, or kqueue as long as application logic and message types stay the same.

**Example limitations:** The code only binds loopback for learning purposes; it does not yet implement TLS, connection quotas, timeouts, backpressure for slow clients, metrics, or OS signal shutdown handling.

## 5. Switching to epoll or kqueue at the Right Configuration Point

To keep the echo pipeline but run on **Linux epoll**, change **both the groups and the server Channel class**:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;

// Only use this snippet when the app has matching native epoll dependencies.
if (!Epoll.isAvailable()) {
    throw new IllegalStateException(
        "epoll unavailable", Epoll.unavailabilityCause());
}

EventLoopGroup boss = new EpollEventLoopGroup(1);
EventLoopGroup worker = new EpollEventLoopGroup(2);
try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, worker)
        .channel(EpollServerSocketChannel.class)
        .childHandler(echoChildInitializer);

    // bind, run server, and close server...
} finally {
    worker.shutdownGracefully().sync();
    boss.shutdownGracefully().sync();
}
```

This is an **illustrative configuration snippet**, assuming `echoChildInitializer` is defined as in section 4, `ServerBootstrap` is imported, and bind/server lifecycle logic is filled in accordingly. Do not treat it as a standalone runnable example.

For **kqueue** on macOS or supported BSD, choose the corresponding set:

```java
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;

if (!KQueue.isAvailable()) {
    throw new IllegalStateException(
        "kqueue unavailable", KQueue.unavailabilityCause());
}

EventLoopGroup boss = new KQueueEventLoopGroup(1);
EventLoopGroup worker = new KQueueEventLoopGroup(2);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(boss, worker)
    .channel(KQueueServerSocketChannel.class)
    .childHandler(echoChildInitializer);

// In a real app, bind and shut down both groups in finally.
```

In a real program, you must manage `shutdownGracefully()` for all created groups. Do not copy the snippet above and reuse the NIO groups created in the previous section, as that mixes transport families.

### 5.1. TCP client and UDP must also switch consistently

| Case | NIO | epoll | kqueue |
| --- | --- | --- | --- |
| TCP client | `NioEventLoopGroup` + `NioSocketChannel` | `EpollEventLoopGroup` + `EpollSocketChannel` | `KQueueEventLoopGroup` + `KQueueSocketChannel` |
| TCP server | `NioEventLoopGroup` + `NioServerSocketChannel` | `EpollEventLoopGroup` + `EpollServerSocketChannel` | `KQueueEventLoopGroup` + `KQueueServerSocketChannel` |
| UDP endpoint | `NioEventLoopGroup` + `NioDatagramChannel` | `EpollEventLoopGroup` + `EpollDatagramChannel` | `KQueueEventLoopGroup` + `KQueueDatagramChannel` |

`Bootstrap.channel(...)` takes the class of the Channel type the application wants to instantiate. When changing transport, review **simultaneously** the EventLoop group, Channel class, dependencies, and any native-specific options.

**Do not** use `DefaultEventExecutorGroup` or `DefaultEventLoopGroup` to directly replace a `NioEventLoopGroup` for NIO sockets. Those executors/groups serve other purposes, such as executing tasks, offloading handlers, or serving specific local/embedded Channel types; they do not automatically support registering NIO/epoll/kqueue sockets.

## 6. Choosing Native Transport Safely with Fallback

There are two separate issues:

1. **Are the libraries/classes present on the classpath?** Code importing `Epoll`/`KQueue` needs the corresponding modules to compile and run.
2. **Is the native transport actually usable on the current machine?** OS, CPU architecture, native libraries, and system conditions affect `isAvailable()`.

If the project **has the appropriate epoll module on the classpath**, the following check is meaningful:

```java
if (Epoll.isAvailable()) {
    System.out.println("Can use epoll transport");
} else {
    System.out.println("Fallback to NIO: "
        + Epoll.unavailabilityCause());
}
```

However, if the application completely lacks `io.netty.channel.epoll.Epoll`, a Java branch referencing that class risks class-loading errors even if the intent is "check and fall back." Design packaging/build profiles properly: **an NIO-only build does not depend on native classes**, while builds supporting native either reference native APIs or use an isolated transport selection mechanism.

### 6.1. A factory helps avoid mismatching group and Channel classes

One way to reduce mistakes is to bundle transport selection into a unified configuration:

```java
// Java 17+: illustrative immutable configuration pattern.
// Native classes require corresponding dependencies if referenced.
record TcpTransport(
        String name,
        java.util.function.IntFunction<EventLoopGroup> createLoops,
        Class<? extends io.netty.channel.ServerChannel> serverChannel,
        Class<? extends io.netty.channel.Channel> clientChannel) {
}

TcpTransport nio = new TcpTransport(
    "nio",
    NioEventLoopGroup::new,
    NioServerSocketChannel.class,
    NioSocketChannel.class);

// At bootstrap time: use the same nio configuration.
EventLoopGroup boss = nio.createLoops().apply(1);
EventLoopGroup worker = nio.createLoops().apply(2);
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(boss, worker)
    .channel(nio.serverChannel())
    .childHandler(echoChildInitializer);
```

This is a **configuration-design example**; you must import the Netty classes and define `echoChildInitializer` as in section 4 to turn it into a complete program. When implementing a full factory for epoll/kqueue, return matching pairs from the same selection branch. Using a factory avoids passing one transport's `EventLoopGroup` with another transport's `Channel` across many code locations.

You do not have to use a Java record; on Java 8/11 a regular configuration class works fine. What matters is **not separating the group and Channel decisions into independently chosen values without checking compatibility**.

### 6.2. An implementable selection flow

```mermaid
flowchart TD
    A["Start transport configuration"] --> B{"Need native feature<br/>or measured native gain?"}
    B -->|No| N["Choose NIO:<br/>NioEventLoopGroup + Nio...Channel"]
    B -->|Yes| C{"OS/native dependencies match?"}
    C -->|No| N
    C -->|Yes| D{"Native isAvailable()?"}
    D -->|No| N
    D -->|Yes, Linux| E["epoll group + Epoll...Channel"]
    D -->|Yes, kqueue platform| K["kqueue group + KQueue...Channel"]
    N --> T["Initialize, bind/connect, and test"]
    E --> T
    K --> T
```

These checks should occur **before bind/connect**. Once decided, use the consistent configuration for that endpoint's entire lifecycle. If the environment does not support native, NIO fallback is the typical choice; a native-only feature may require **failing fast** instead of silently degrading functionality.

## 7. UDP Experiment: Choosing DatagramChannel for the Right Transport

A UDP application in Netty can receive `DatagramPacket` via `SimpleChannelInboundHandler`. Example UDP echo running NIO at `127.0.0.1:9002`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class NioUdpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket request) {
                        // Create an independent buffer before inbound packet is released.
                        ByteBuf responseBytes = request.content().copy();
                        ctx.writeAndFlush(
                            new DatagramPacket(responseBytes,
                                request.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx,
                            Throwable cause) {
                        cause.printStackTrace();
                        ctx.close();
                    }
                });

            Channel channel = bootstrap.bind("127.0.0.1", 9002)
                .sync()
                .channel();
            System.out.println("UDP listening: 127.0.0.1:9002");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Difference from TCP: there is no `accept()` and no child Channel per sender. Datagrams carry source/destination addresses. `SimpleChannelInboundHandler<DatagramPacket>` releases the inbound packet after the callback by default; the code makes an independent `copy()` for outbound. When `writeAndFlush` accepts the response packet, ownership of the outbound message transfers to the pipeline; the application must not `release()` the response buffer immediately after writing.

To switch to Linux native, change **both** `NioEventLoopGroup` → `EpollEventLoopGroup` and `NioDatagramChannel` → `EpollDatagramChannel`. For kqueue, replace with the two kqueue-family classes. Do not confuse `DatagramPacket` in the example (a **message holding a datagram**) with `DatagramChannel` (an **I/O object representing a UDP socket**).

**UDP note:** Packets can be lost, duplicated, reordered, or exceed size limits; applications must determine max payload and account for MTU/fragmentation, rate limits, timeouts, and idempotency. Transport selection does not give UDP TCP-like reliability.

## 8. Real Errors When Pairing the Wrong Transport

The example below is **wrong**:

```java
EventLoopGroup group = new EpollEventLoopGroup();
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class);  // Wrong family: NIO Channel + epoll group.
```

When `connect()` attempts to register the Channel, Netty may report an error similar to `IllegalStateException: incompatible event loop type`. The system has not even reached HTTP routing or `channelRead()`; the root cause is in I/O configuration.

Similarly:

```java
ServerBootstrap wrong = new ServerBootstrap()
    .group(new NioEventLoopGroup(1), new EpollEventLoopGroup())
    .channel(NioServerSocketChannel.class)
    .childHandler(childInitializer);
```

This snippet is a subtle trap: the server Channel uses NIO with an NIO boss, so the child Channel accepted by the NIO server is NIO, while the worker is epoll. Thus, this configuration may bind successfully and then **fail when registering the first child connection**. Group shutdown is also omitted here because the snippet is shown to recognize errors, **not** to copy and run in production.

Other scenarios:

| Symptom | What to check first | How to fix |
| --- | --- | --- |
| `incompatible event loop type` on register/bind/connect | Are the group and Channel class from the same transport family? | Use NIO–NIO, epoll–epoll, or kqueue–kqueue |
| Server binds but accepted clients fail | Does the worker group support the child Channel type created by the server Channel? | Use a worker group compatible with the child Channel |
| `NoClassDefFoundError` for `Epoll`/`KQueue` | Is the native API module on the classpath? | Fix dependencies/build profile or use NIO-only |
| Native transport unavailable | What do `isAvailable()` and `unavailabilityCause()` return? | Use native library/classifier matching OS/CPU or fall back |
| Native option cannot be applied | Does the option belong to the selected Channel/transport? | Only set options supported by that channel and Netty version |
| Low throughput despite choosing epoll | Is a handler blocking the EventLoop, or are buffers/timers/queues growing? | Profile and load-test before changing transport |
| UDP server "does not accept TCP clients" | Are you using `DatagramChannel` or `SocketChannel`? | Pick the right protocol and bootstrap |

**Note on errors:** exact messages depend on the Netty version and where the failure occurs. Do not match a single exception string as the sole proof; inspect the actual EventLoop and Channel types created.

## 9. Why Changing Transport Does Not Mean Changing the Pipeline

Netty strives to keep pipeline APIs largely uniform across transports of the same I/O kind. For instance, the TCP echo server from section 4 can reuse:

- `LineBasedFrameDecoder` to delimit lines on a TCP stream.
- `StringDecoder`/`StringEncoder` to convert data.
- `ChannelInboundHandler` to inspect requests and build responses.
- `SslHandler` if setting up TLS over TCP, along with proper TLS/key/certificate configuration.
- `IdleStateHandler` to detect idle conditions when appropriate.
- Outbound control via `Channel.isWritable()`, `channelWritabilityChanged()`, and `WriteBufferWaterMark`.

These layers operate **above** the Channel provided by the transport. When switching from NIO to epoll, the pipeline still processes application messages under the same rules, though **there is no guarantee** that all OS-level channel options/behaviors are identical. Features such as Unix domain sockets, native socket options, or specialized configs may require dedicated Channel classes and options.

### 9.1. Switching transport does not fix blocking handlers

An `EpollEventLoopGroup` is still an EventLoop group serving many Channels; it does not turn synchronous work into asynchronous work. If `channelRead()` contains `Thread.sleep()`, waits on `Future.get()`, performs blocking JDBC calls, or runs long CPU computations, the callback can still hold the EventLoop thread and delay other Channels.

```text
Client A ─┐
Client B ─┼─> EventLoop ──> pipeline handler ──> fast I/O processing
Client C ─┘                      │
                                └── long blocking call
                                        │
                                 EventLoop is held
                                        │
                                 B and C are delayed too
```

Move blocking/long CPU tasks to a **bounded** business executor or use appropriate non-blocking APIs rather than changing transport and expecting bottlenecks to vanish.

### 9.2. ByteBuf/reference counting does not depend on transport family

`ByteBuf` may be allocated off-heap or on-heap depending on the allocator/configuration. Buffer ownership rules must still be respected:

- Avoid holding references to an inbound `ByteBuf` after `SimpleChannelInboundHandler` has auto-released it.
- If passing a buffer to an async task or keeping it past the callback, explicitly handle `retain()`, `copy()`, and `release()` on every completion/error/cancellation path.
- If message ownership has been transferred to the outbound pipeline, do not release it early.
- Enforce appropriate frame limits and backpressure to prevent unbounded queue/buffer growth.

Native transports do not automatically fix leaks or double-releases; on the contrary, off-heap leaks can be harder to spot if you only monitor the Java heap.

## 10. Testing Transport Decisions

### 10.1. Test at the right layer

**Handler/codec unit tests:** Use `EmbeddedChannel` to push inbound messages, inspect outbound messages, and release remaining `ByteBuf` instances. `EmbeddedChannel` mainly tests pipeline logic; **it does not represent real epoll/kqueue/NIO behavior on OS sockets**.

**Transport integration tests:** Use `Bootstrap`/`ServerBootstrap` with the right pair, bind loopback/OS-assigned ephemeral ports where appropriate, perform connect/read/write, and verify connection close, timeouts, backpressure, and lifecycle. If native transport is used, run the corresponding cases only when the test machine supports it and the dependency is present.

Example initialization check:

```java
// In a configuration branch that includes the epoll module:
if (Epoll.isAvailable()) {
    // Create EpollEventLoopGroup and Epoll...Channel,
    // actually bind/connect, and test data exchange.
} else {
    // Log clearly why native tests were skipped;
    // separate NIO tests must still be executed.
    System.out.println(Epoll.unavailabilityCause());
}
```

This is test-orientation code; it does not replace a full socket test.

### 10.2. Configuration review checklist

| Question | Why is it important? |
| --- | --- |
| Do the group and server/client/datagram Channel belong to the same transport family? | Prevents register/bind/connect errors |
| Do boss and worker register matching server/child Channel types? | Prevents errors that only surface on the first client |
| Are `isAvailable()` and OS/CPU-matching native dependencies checked? | Prevents "works on my machine" issues |
| Should it fail fast or fall back to NIO when native is unavailable? | Keeps deployment behavior predictable |
| Is `shutdownGracefully()` called on all created groups? | Prevents thread/I/O resource leaks |
| Is the EventLoop protected from blocking tasks? | Preserves latency across multiple Channels |
| Are buffers, frames, quotas, and timeouts bounded? | Prevents uncontrolled resource growth |
| Are there real tests on the intended deployment transport? | Catches environment or native-option differences |

## 11. Practice Exercises

**Exercise 1 — Pick the right pair.** Inspect the following configurations and identify the wrong line, why it is wrong, and how to fix it:

```java
// A — correct
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(NioSocketChannel.class);

// B — wrong
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(EpollSocketChannel.class);

// C — correct in a valid kqueue environment
new Bootstrap()
    .group(new KQueueEventLoopGroup())
    .channel(KQueueDatagramChannel.class);
```

These snippets are for analysis; a real program must still attach handlers, connect/bind, and shut down the groups. For C, kqueue classes require the matching dependency and OS.

**Exercise 2 — Switch the TCP server.** Take the echo pipeline in section 4 and switch the EventLoop groups and server Channel to epoll on Linux with the right dependencies. Before binding, call `Epoll.isAvailable()`; when unavailable, explain the cause and fall back to the matching NIO configuration.

**Exercise 3 — TCP client.** Write a `Bootstrap` client using `NioSocketChannel` to send `ping\n` to the echo server. Try replacing it with `EpollSocketChannel` while keeping `NioEventLoopGroup`, record the error in an environment with native dependencies present, and then fix it with a consistent transport pair.

**Exercise 4 — UDP.** Run the UDP echo example, sending multiple datagrams with payloads of varying lengths. Verify each reply preserves the content. Explain why there is no `accept()` or `childHandler`.

**Exercise 5 — Design a factory.** Create `TransportConfig` returning together the group factory and server/client/datagram classes for NIO, epoll, and kqueue. Explain how to handle missing native classes on the classpath and `isAvailable() == false`. Do not use separate unvalidated `eventLoopType` and `channelType` settings.

**Exercise 6 — Measure before optimizing.** On the same machine and pipeline, measure NIO and native transport with valid workloads: concurrent connections, throughput, p50/p95/p99 latency, CPU, memory, and errors. Clearly report JVM/Netty version, OS, architecture, and whether handlers block; draw conclusions only if supported by the measured data.

## 12. Self-Check

1. Why is `EpollEventLoopGroup` not the right pair for `NioSocketChannel`?
2. How do `NioServerSocketChannel` and `NioSocketChannel` differ in role?
3. Why can a Windows TCP client using NIO still connect to a Linux TCP server using epoll?
4. Should a UDP echo server use `Bootstrap` or `ServerBootstrap`, and which Channel class if the transport is NIO?
5. If epoll classes are present but `Epoll.isAvailable()` returns false, what should be checked first?
6. Does switching from NIO to epoll automatically make `Thread.sleep()` inside `channelRead()` safe?
7. Why is `EmbeddedChannel` insufficient to conclude that a native transport works on a production OS?
8. Who is responsible for releasing a `ByteBuf` after passing it into the outbound pipeline?

**Must-remember point:** for every TCP/UDP endpoint in Netty, transport selection always includes **both the I/O management layer (`EventLoopGroup`) and the matching Channel class**. NIO–NIO, epoll–epoll, and kqueue–kqueue are the standard pairings; protocol handling lives in the pipeline, while keeping the EventLoop unblocked and managing `ByteBuf` properly remain the application's responsibility.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty — Native transports](https://netty.io/wiki/native-transports.html)
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 API — NioServerSocketChannel](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html)
- [Netty 4.1 API — Epoll](https://netty.io/4.1/api/io/netty/channel/epoll/Epoll.html)
- [Netty 4.1 API — KQueue](https://netty.io/4.1/api/io/netty/channel/kqueue/KQueue.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
