# Core Terminology and Netty Learning Roadmap

Netty is an asynchronous network framework for Java that helps build **clients/servers** capable of handling many connections without manually managing every detail of socket lifecycles, I/O loops, buffers, and protocols. When learning Netty, the goal is not merely making a server receive and send data; more importantly, it is understanding event flows, memory ownership, resource limits, and safe connection operations.

This lesson lays the foundation for module **`RUNTIME_NETWORK_ENGINE_NETTY`**: building asynchronous clients/servers with Netty; understanding `EventLoop`, `Channel`, handler pipelines, codecs, and TCP/UDP; managing `ByteBuf` with reference counting; handling backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of `Bootstrap`, `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, and `ChannelHandler` in a Netty server.
2. Trace a message arriving from the socket through inbound handlers, being decoded, processed, and sent out via outbound handlers.
3. Distinguish **bytes**, **message frames**, and **application messages**; know why TCP requires framing mechanisms.
4. Describe when to `release()` a `ByteBuf`, when to `retain()`, and why an asynchronous operation uses a `ChannelFuture`.
5. Follow a sensible learning progression: run TCP echo → pipelines/codecs → memory → load and backpressure → TLS/UDP → testing and operations.

**Prerequisites:** core Java, exceptions, interfaces, threads, and executors; TCP/UDP sockets; bytes, UTF-8, and non-blocking I/O concepts. Familiarity with Java NIO (`Selector`, `ByteBuffer`) is helpful, though mastery is not yet required.

## 2. Mental Map: From Socket to Handler

With traditional Java sockets, applications typically have to organize connection waiting, reads/writes, byte-to-business-data conversion, and resource cleanup themselves. Netty organizes those responsibilities into cooperating components:

~~~mermaid
flowchart LR
    Client["TCP Client"] --> Socket["Channel / socket"]
    Loop["EventLoop<br/>handles I/O events"] -. "dispatches" .-> Socket
    Socket --> Frame["Frame decoder<br/>splits messages"]
    Frame --> Decode["Message decoder<br/>bytes → object"]
    Decode --> Logic["Business handler"]
    Logic -->|"writeAndFlush"| Encode["Message encoder<br/>object → bytes"]
    Encode --> Socket
    Socket --> Client
~~~

The diagram depicts **data flow**, not a separate thread per box. One `EventLoop` normally serves **multiple Channels**; handlers on a single Channel usually run on its assigned event loop unless you explicitly configure a different executor. Handler ordering and the write call site determine which outbound components receive the write event.

Responsibility groups to remember:

| Group | Key Components | Question It Answers |
| --- | --- | --- |
| Initialization | `ServerBootstrap`, `Bootstrap` | How are the server/client created and configured? |
| I/O and execution scheduling | `EventLoopGroup`, `EventLoop` | Who receives socket events and runs callbacks? |
| Connection | `Channel`, `ChannelOption` | Which socket is reading/writing, and with what options? |
| Processing | `ChannelPipeline`, `ChannelHandler`, `ChannelHandlerContext` | Which steps does data pass through? |
| Data | `ByteBuf`, decoders, encoders | How are bytes stored, framed, and converted? |
| Async outcome | `ChannelFuture`, listeners | How do we know when bind, connect, write, or close finishes? |
| Load capacity | `Channel.isWritable()`, `WriteBufferWaterMark` | When the receiver is slow, how does the sender slow down? |

## 3. Core Glossary

### 3.1. Connection and Execution Foundations

| Term | Practical Meaning |
| --- | --- |
| **Reactor / event-driven I/O** | Model that receives "readable/writable" events and invokes matching callbacks; reduces the need to hold a blocking read thread per socket. |
| **`EventLoopGroup`** | Group of event loops; created at startup and shut down via `shutdownGracefully()`. |
| **`EventLoop`** | Loop processing I/O events and tasks. One Channel is registered onto one EventLoop, and multiple Channels can share the same EventLoop. |
| **Boss / worker group** | Common TCP server layout: boss accepts new connections, worker handles I/O on accepted sockets; not mandatory for every transport. |
| **`Channel`** | Abstraction of an I/O endpoint: e.g., `NioServerSocketChannel` (listening socket), `NioSocketChannel` (TCP connection), `NioDatagramChannel` (UDP). |
| **`ServerBootstrap` / `Bootstrap`** | Server/client configurator and launcher: sets groups, Channel type, handlers, and options; `bind()` or `connect()` returns a future. |
| **`ChannelOption`** | Options on a Channel, such as `SO_BACKLOG`, `SO_KEEPALIVE`, `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`; pick options valid for the Channel type. |
| **`ChannelFuture`** | *Eventual* outcome of an I/O operation (bind, connect, write, close). Use `addListener(...)` to observe success/failure; `sync()` blocks and is not meant for event-loop callbacks. |
| **`ChannelPromise`** | Writable future marked succeeded or failed by the component executing an operation, commonly seen when writing custom outbound handlers. |

### 3.2. Pipeline and Event Flow

| Term | Practical Meaning |
| --- | --- |
| **`ChannelPipeline`** | Chain of handlers attached to each Channel; where framing, decoding, auth, processing, and encoding steps are configured. |
| **`ChannelHandler`** | Component reacting to events or transforming messages; can be inbound, outbound, or both. |
| **`ChannelHandlerContext` (ctx)** | Context of a **specific handler** in the pipeline; lets you forward events to the next suitable handler and perform Channel operations. |
| **Inbound event** | Incoming events: `channelActive()`, `channelRead()`, `channelInactive()`, `exceptionCaught()`, etc., typically propagating head-to-tail in the pipeline. |
| **Outbound event** | Outgoing operations like `write()`, `flush()`, `connect()`, `close()`; typically searched backward through the pipeline. |
| **`ChannelInboundHandlerAdapter`** | Base inbound handler: when **consuming** a reference-counted message, you usually call `release()` manually; when forwarding, call `ctx.fireChannelRead(msg)` and hand ownership to the next step. |
| **`SimpleChannelInboundHandler<T>`** | Handler reading messages of type `T`; auto-releases handled messages after `channelRead0()` by default, so you must `retain()` if passing that message to an async write. |
| **`ByteToMessageDecoder` / encoder** | Helper classes converting byte streams to messages or vice versa; place in the right order to avoid handling raw bytes in business logic. |

An easily confused distinction: `ctx.writeAndFlush(x)` emits an outbound event from the **current handler's position** toward the head of the pipeline, whereas `channel.writeAndFlush(x)` starts from the tail of the pipeline. When writing custom handlers, know where encoders sit so write events flow through them.

### 3.3. Buffers, Protocols, and Operations

| Term | Practical Meaning |
| --- | --- |
| **`ByteBuf`** | Netty byte buffer with separate `readerIndex` and `writerIndex`; `readableBytes()` is the number of readable bytes, not `capacity()`. |
| **`ByteBufAllocator`** | Buffer allocator (commonly accessed via `ctx.alloc()`), capable of using pooled/direct buffers to reduce allocation costs in I/O apps. |
| **Reference counting** | Ownership tracking count: `refCnt()`, `retain()`, `release()`; when the count reaches 0, the memory region can be returned to the allocator. |
| **Frame / framing** | An application-level message unit. TCP is a **byte stream**: one read may yield half a frame or multiple frames; requires delimiters, length fields, or clear framing rules. |
| **Codec** | Decoder/encoder pair converting between bytes and application objects or formats; e.g., `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`. |
| **Datagram (UDP)** | UDP packets have their own boundaries; Netty uses `DatagramPacket` with source/destination addresses. UDP does not guarantee ordering, delivery, or deduplication. |
| **Backpressure** | Feedback when the receiver/link is slower than data generation; monitor queues, `Channel.isWritable()`, and adjust write/read rates. |
| **`WriteBufferWaterMark`** | Low/high thresholds on the outbound queue; exceeding high turns `Channel.isWritable()` false, dropping below low turns it back to true. |
| **TLS / `SslHandler`** | Encryption, verification, and TLS handshake layer for a Channel; typically placed near the front of the pipeline so inbound/outbound bytes pass through TLS before application protocol logic. |
| **`EmbeddedChannel`** | In-memory test Channel allowing you to feed inbound/outbound messages and inspect handlers/codecs without opening real sockets. |

**Three mistakes to avoid:**

- `ByteBuf.isWritable()` indicates whether the buffer **has room to write bytes**, whereas `Channel.isWritable()` indicates writability status based on the outbound queue and Channel conditions. They serve two different purposes.
- `write()` submits a write request down the outbound path; `flush()` requests pushing pending writes. `writeAndFlush()` combines both, yet calling it **does not prove data has reached the remote application**.
- A `ChannelFuture` completing successfully means the corresponding Netty operation finished per its contract; it does not automatically mean the peer processed the business data. Knowing that requires an application-protocol ACK.

## 4. Tracing the Lifecycle of a TCP Connection

1. Create boss/worker `EventLoopGroup`s and configure `ServerBootstrap` with `NioServerSocketChannel`.
2. Call `bind(port)` to open the listening port. The bind future reports success or failure.
3. When a client connects, the server creates a child Channel; `ChannelInitializer` attaches a pipeline to this Channel.
4. When the socket activates, Netty fires `channelActive()`; as bytes arrive, `channelRead()` events propagate through inbound handlers.
5. Frame decoders split/reassemble the byte stream; message decoders convert frames into application data; business handlers validate and process it.
6. When writing a response, data passes through outbound handlers/encoders and enters the send queue. Listeners on write futures handle async errors.
7. When the connection closes, `channelInactive()` and related cleanup run; when stopping the server, close Channels and call `shutdownGracefully()` on groups.

Core rule: **callbacks running on an event loop must finish fast**. Blocking inside `channelRead()` with `Thread.sleep()`, synchronous JDBC queries, synchronous HTTP, or `future.sync()` can slow down **every Channel** sharing that event loop. Offload blocking or CPU-heavy work to a suitable executor, and when returning results, re-check Channel state and data ownership.

## 5. First Example: TCP Line-Echo Server

The server below receives newline-terminated UTF-8 lines and sends each line back. It uses Netty 4.x components and appropriate Netty project dependencies; this example focuses on pipeline organization.

~~~java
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

public final class LineEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush(line + "\n");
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

            Channel listening = bootstrap.bind(9000).sync().channel();
            listening.closeFuture().sync(); // Wait only on the main thread.
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }
}
~~~

**Reading the code along the data path:**

- `LineBasedFrameDecoder(1024)` emits a frame only after encountering a line terminator; the 1,024-byte limit prevents accumulating overly long lines. By default, the delimiter is stripped from the frame.
- `StringDecoder` converts byte frames into `String`, and `StringEncoder` converts outbound `String`s into UTF-8 bytes. Thus, the business handler does not touch `ByteBuf` directly.
- `ctx.writeAndFlush(line + "\n")` generates a newline-terminated reply; the outbound event flows backward to `StringEncoder`. Without the newline, a line-reading client may keep waiting.
- `bootstrap.bind(...).sync()` and `closeFuture().sync()` block the **main thread to start/keep the server running**; they must not be called from event-loop callbacks.
- This is a concept-training example. Real applications need logging, port/config management, controlled server shutdown, error handling, and appropriate load limits.

**Short practice:** use a line-oriented TCP tool like `nc`/netcat or a custom client to connect to port 9000, send `xin chao` followed by a newline, and observe the response. Then send a line exceeding 1,024 bytes to observe what happens with the frame limit.

## 6. ByteBuf: Ownership Matters More Than Syntax

A `ByteBuf` has two index markers:

~~~text
0                 readerIndex      writerIndex          capacity
| bytes read   | readable bytes    | writable region      |
~~~

Calling `readBytes(...)` normally advances `readerIndex`; `writeBytes(...)` normally advances `writerIndex`. When a `ByteBuf` is managed by reference counting, **every ownership must have a clear conclusion**:

| Scenario | Appropriate Handling |
| --- | --- |
| Handler receives and finishes processing a message with `ChannelInboundHandlerAdapter` | Proactively release the reference-counted message, typically via `ReferenceCountUtil.release(msg)` in `finally`. |
| Handler simply forwards inbound message to next step | Call `ctx.fireChannelRead(msg)`; do not also release the ownership you just transferred. |
| `SimpleChannelInboundHandler<ByteBuf>` receives and echoes the same buffer | Call `retain()` before handing the buffer to outbound write, since the handler auto-releases after `channelRead0()` finishes by default. |
| Creating `slice()` or `duplicate()` for downstream async use | Views normally share the reference count; consider `retainedSlice()`/`retainedDuplicate()` and release responsibility on the receiving side. |
| Finished using a buffer manually allocated via `ctx.alloc()` | Release on every branch, including exceptions; never access buffer after `refCnt()` drops to 0. |

Small example of transferring ownership when echoing a `ByteBuf`:

~~~java
// Inside SimpleChannelInboundHandler<ByteBuf> (default autoRelease = true):
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain()).addListener(future -> {
        if (!future.isSuccess()) {
            future.cause().printStackTrace();
        }
    });
}
~~~

Here `retain()` increments the reference count for the write operation; the handler auto-releases the reference it received. Netty manages the lifecycle of messages successfully handed to the outbound pipeline. If holding buffers outside callbacks or writing via custom queues, explicitly design ownership transfer and release. Missing `release()` can leak memory; double-releasing or accessing after release can trigger `IllegalReferenceCountException`.

**Practice rule:** On every line creating/receiving a `ByteBuf`, ask yourself: "Who currently owns it? Who takes it next? Who releases it? Could an exception or async task extend its ownership?" This question comes up more often and matters more than memorizing every `ByteBuf` method.

## 7. Next Topics the Roadmap Must Cover

### 7.1. TCP Framing and Codecs

TCP guarantees only an **ordered byte stream** within a connection, not a 1:1 correspondence between `write()` and `channelRead()`. For instance, sending two messages `ABC` and `DEF` may arrive as `AB` + `CDEF` or `ABCDEF`. Therefore, protocol design must pick a framing rule:

- **Line-based:** newline delimiter, `LineBasedFrameDecoder`; easy to test, must limit line length and define escaping if payloads can contain the delimiter.
- **Length-based:** prefix indicating byte count, `LengthFieldBasedFrameDecoder`; suits binary protocols, requires max frame validation and agreed byte order.
- **Fixed-length:** `FixedLengthFrameDecoder`; simple, though wasteful if message sizes vary widely.

Distinguish a **frame decoder** (identifies message boundaries) from a **message decoder** (interprets content/format), e.g., extracting a binary frame and converting it into a domain object.

### 7.2. Backpressure and Resource Limits

An asynchronous server can still run out of RAM when producing responses faster than clients read them. `Channel.isWritable()` is not "permission to write forever"; when it returns false, the application should **pause or throttle message producers**, maintain bounded queues, and wait for `channelWritabilityChanged()` before resuming. `WriteBufferWaterMark` marks state transitions; some cases can use `AUTO_READ` to throttle inbound reads, provided a mechanism exists to re-enable reading.

Do not confuse slow responses with network failure: identify whether the bottleneck is CPU, event loop, downstream services, outbound queues, or the client. Monitor connection counts, queued bytes, latency, decode errors, non-writable transitions, and abnormal closes.

### 7.3. TLS and UDP

When TLS is required, place `SslHandler` at an appropriate position in the pipeline, configure `SslContext`, certificates, identity verification, and handle handshake errors. TLS encrypts the **transport channel**; it does not replace application-protocol authentication/authorization and does not waive frame size limits.

For UDP, use `Bootstrap` + `NioDatagramChannel`, handling `DatagramPacket` with source/destination addresses. Datagrams have boundaries yet **can be lost, reordered, or duplicated**; applications must add reliability mechanisms themselves if needed. When handling reference-counted payloads, release rules still apply.

### 7.4. Standalone Handler Testing

`EmbeddedChannel` helps verify handler ordering, frame boundaries, decode/encode outputs, and release bugs without running a real socket server. Example testing one line split across two inbound receives (JUnit 5 illustration):

~~~java
@Test
void ghepHaiLanNhanThanhMotDong() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(64),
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
~~~

`EmbeddedChannel`, `Unpooled`, `LineBasedFrameDecoder`, `StringDecoder`, and `StandardCharsets` are imported accordingly; `@Test` and `assertFalse/assertTrue/assertEquals` come from JUnit 5. This test is important because it enforces **never assuming one read equals one message**.

## 8. Learning Roadmap: 8 Stages with Verifiable Outputs

Proceed in the order below, advancing only once you have produced the deliverable and can explain the data path. Pace depends on Java/NIO background; allow 1–3 sessions per stage, with testing and load stages typically taking longer.

| Stage | Core Focus | Hands-On Exercise | Sign of Mastery |
| --- | --- | --- | --- |
| **1. I/O Foundations** | TCP streams, UDP datagrams, blocking vs. non-blocking, selectors, executors. | Write a simple Java TCP client or dissect an existing TCP echo. | Can explain why TCP coalesces and splits reads. |
| **2. Netty Skeleton** | Bootstrap, boss/worker, EventLoop, Channel, ChannelFuture, shutdown. | Run a line-echo server and a Netty client. | Can point out where callbacks execute and how bind/connect failures are handled. |
| **3. Pipeline and Codecs** | Inbound/outbound, ctx, framing, decoders/encoders, length limits. | Add a length-prefixed protocol for request/response. | Can test split, coalesced, invalid-length, and oversized frames. |
| **4. Memory and Ownership** | ByteBuf indices, pooled buffers, refCnt, release/retain, derived buffers. | Write a `ByteBuf` handler; intentionally trigger a leak in a learning setup, then fix it. | Zero double-releases or retained buffers after connection close. |
| **5. Async and Load Resilience** | Future listeners, offloading blocking work, timeouts, writability, watermarks. | Throttle response rate for a slow-reading client; load-test many connections. | Queues stay bounded; event loop remains responsive to other clients. |
| **6. Transport Security** | SslContext/SslHandler, certificates, handshakes, limits, safe logging. | Enable TLS on a TCP service using appropriate test certificates. | Distinguishes handshake errors from app errors; rejects invalid configs/connections. |
| **7. Transports and Reliability** | TCP vs. UDP, source/dest addresses, application-layer retransmission if needed. | Build UDP echo and simulate packet loss/reordering in tests. | Can articulate reliability requirements before choosing a transport. |
| **8. Testing and Operations** | EmbeddedChannel, error tests, leak detection, metrics, graceful shutdown. | Write codec/handler test suites and run overload/disconnect scenarios. | Has edge-case tests, an observability plan, and clean server shutdown flow. |

**Three mini-projects of increasing difficulty:**

1. **1-to-1 Line Chat:** TCP server passing line-delimited UTF-8 strings with size limits and error reporting; goal is mastering startup, pipelines, and handlers.
2. **Binary Request/Response:** length-prefix + request ID + timeout + custom decoder/encoder; goal is framing, ByteBuf ownership, and ChannelFuture.
3. **Load-Resilient TLS Service:** message limits, channel writability, slow-reading simulation, EmbeddedChannel unit tests, and latency measurement; goal is near-production design.

To properly evaluate competence, save an **inbound/outbound diagram**, tested error cases, who owns `ByteBuf` at each step, and why callback code does not block the event loop for each project.

## 9. Self-Check Question Bank

1. If 100 connections are registered to the same `EventLoop`, what happens when one handler calls `Thread.sleep(5000)`?
2. A client calls `writeAndFlush()` twice; is the server guaranteed to receive two `channelRead()` calls? Name at least two framing strategies.
3. A handler uses `SimpleChannelInboundHandler<ByteBuf>` and passes that same `ByteBuf` to an outbound write; why must `retain()` be considered?
4. When `Channel.isWritable()` is false, why can continuing to generate and send messages cause unbounded memory growth?
5. How does the difference between `ctx.writeAndFlush()` and `channel.writeAndFlush()` affect outbound encoders?
6. How can you use `EmbeddedChannel` to prove that "a frame split across two receives still decodes properly"?
7. Why does UDP have datagram boundaries yet still fail to fit tasks requiring exact delivery by default?

**Self-evaluation standard:** if you can explain with an event-flow diagram, run a frame-limited echo server, and write a test for fragmented data, you have sufficient foundation to dive deep into ByteBuf, backpressure, and TLS.

## 10. Official References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): Channel basics, pipelines, EventLoop, handlers, and echo server.
- [Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): ByteBuf lifecycle, ownership transfer, and avoiding memory leaks.
- [Netty 4.x ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): read/write indices, slicing, retain, and release.
- [Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html): futures, writability, and connection states.
- [EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): how to test pipelines.
- [Netty example index](https://netty.io/wiki/index.html): references for Echo, Discard, Telnet, UDP, and SecureChat examples.

*Practical note:* Exact APIs and dependencies must match the Netty version line your project uses. This lesson uses Netty 4.x concepts and examples to build foundations without prescribing a specific patch version.
