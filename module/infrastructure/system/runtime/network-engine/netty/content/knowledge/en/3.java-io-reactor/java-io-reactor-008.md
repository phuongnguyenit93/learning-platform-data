# What Netty Does for You Compared to Direct Java NIO

When programming an asynchronous TCP server with plain Java NIO, you must manually manage `Selector`, `SelectionKey`, non-blocking `SocketChannel`s, buffers, write queues, and event-dispatch sequences. **Netty provides a built-in Reactor model along with an I/O processing infrastructure**, letting the application focus on protocol, data flow, and business logic. Yet Netty cannot decide on the application's behalf where a message ends, how errors are handled, or how much data may be accepted.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, distinguishing **what Netty handles** from **what the developer remains responsible for** is a crucial step in building asynchronous clients/servers properly—leveraging `EventLoop`, `Channel`, pipeline handlers, codecs, `ByteBuf`, backpressure, TLS, and `EmbeddedChannel` testing.

## 1. Recap: What Must Be Done with Plain Java NIO

Java NIO allows working with sockets in **non-blocking** mode:

- `ServerSocketChannel` opens a listening port and accepts connections.
- `SocketChannel` represents a TCP connection; `read()` and `write()` can process **partial** data, or temporarily transfer zero bytes.
- `Selector` monitors many channels on one thread and returns `SelectionKey`s with ready states: `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`.
- `ByteBuffer` holds read/write data. The developer must correctly track `position`, `limit`, `flip()`, `compact()`, and incomplete buffers for each connection.

An abbreviated Reactor loop can be visualized like this:

~~~java
// Pseudocode: illustrates responsibilities; handle... methods are written by the application.
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress(9000));
server.register(selector, SelectionKey.OP_ACCEPT);

while (running) {
    selector.select(); // Wait for channels with ready I/O events.

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove(); // Must remove from selectedKeys set.

        if (!key.isValid()) {
            continue;
        }
        if (key.isAcceptable()) {
            handleAcceptAndRegister(key, selector);
        } else {
            if (key.isReadable()) {
                handleReadAndDecode(key);
            }
            if (key.isValid() && key.isWritable()) {
                handlePendingWrites(key);
            }
        }
    }
}
~~~

The snippet above is only the **dispatch skeleton**. The `handle...` functions are left undefined because each real handler has tricky details to solve:

1. `accept()` can return `null` in non-blocking mode; the child socket must be configured and registered with the appropriate `Selector`.
2. `read()` returns bytes read, `0` if no data is currently available, or `-1` when the peer closes its send direction; each case needs its own handling.
3. TCP is a **byte stream**, so one read may contain half a message or multiple messages. The application must accumulate bytes and split frames before parsing.
4. `write()` may fail to write an entire `ByteBuffer`. The remainder must stay in a queue to continue when the channel becomes writable.
5. Enable `OP_WRITE` interest only while **data remains waiting to be written**: sockets are usually writable, so monitoring `OP_WRITE` continuously can wake `select` and spin CPU unnecessarily.
6. On errors or peer closure, cancel keys, close sockets, release resources, and avoid continuing to process an invalid key.
7. You may have to implement TLS manually with `SSLEngine`, managing `wrap/unwrap` cycles, handshakes, and appropriate buffers.
8. When the application uses multiple threads, updating `interestOps`/registering channels from another thread must coordinate with `selector.wakeup()` and thread-safe task management.

This is work a large network application easily ends up rewriting and debugging for hard-to-reproduce bugs. Netty supplies standard components to handle most of **transport plumbing, the event loop, and handler dispatch**.

## 2. Correspondence Map: Plain Java NIO vs. Netty

| Task | Direct Java NIO | Provided by Netty |
| --- | --- | --- |
| Creating client/server | Open `SocketChannel`, `ServerSocketChannel`, configure non-blocking, `bind()/connect()` | `Bootstrap`, `ServerBootstrap`, and channel options |
| Choosing transport | Use corresponding channels/sockets and `Selector` | `NioSocketChannel`, `NioServerSocketChannel`; other transports like epoll/kqueue selectable where supported |
| Monitoring readiness | Create `Selector`, register/cancel `SelectionKey`, adjust `interestOps` | `EventLoopGroup` and `EventLoop` coordinate registration, reads, writes, and events |
| Accepting connections | Handle `OP_ACCEPT` manually and create per-socket state | `ServerBootstrap` dispatches new connections into child `Channel`s and initializes pipelines |
| Dispatching events | Check `isReadable/isWritable` manually and call corresponding methods | Callbacks `channelActive`, `channelRead`, `channelInactive`, `channelWritabilityChanged`, etc. |
| Partial writes / outbound queue | Store unwritten `ByteBuffer` portions manually, register `OP_WRITE`, flush when possible | `Channel.write()/flush()/writeAndFlush()` with outbound buffer and transport I/O |
| Application buffers | Manage `ByteBuffer`, `flip/compact` states, and data lifecycle manually | `ByteBuf`, `ByteBufAllocator`, heap/direct/composite buffers, optional pooling |
| Attaching processors | Build dispatcher and request-processing chain manually | `ChannelPipeline`, `ChannelHandler`, `ChannelHandlerContext` |
| Splitting messages | Accumulate bytes and write framing state machine manually | Codecs such as `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, `ByteToMessageDecoder` |
| Asynchronous results | Track connect/write state and completion notifications manually | `ChannelFuture`, `ChannelPromise`, listeners |
| Load-based read and write | Implement pause/resume policies and buffer limits manually | `AUTO_READ`, `Channel.isWritable()`, `WriteBufferWaterMark`, and related events |
| SSL/TLS | Coordinate `SSLEngine` with non-blocking read/write manually | `SslHandler` and `SslContext` when application configures TLS |
| Testing handlers | Build mocks or run real sockets | `EmbeddedChannel` to test pipelines in memory |

**Scope of the table:** Netty provides **mechanisms**, not automatic **policies**. For example, Netty offers `LengthFieldBasedFrameDecoder`, yet the application must still specify length-field offset/width, byte order, frame limits, and how invalid input is rejected. Netty provides write-buffer watermarks, yet the application must still decide which data source to pause when a peer reads too slowly.

## 3. Reactor Managed by Netty: EventLoop, Channel, and Pipeline

With the NIO transport, each `NioEventLoop` uses one processing thread and one `Selector` to wait for I/O events, then feeds them into the `Channel` lifecycle. One `EventLoop` typically manages **many** connections; one `Channel` is typically bound to **one EventLoop** for its active lifetime.

~~~text
                      ServerBootstrap
                            |
                    listening Channel
                    (boss EventLoop)
                            |
                         accept()
                            |
                  register child Channel
                            |
                   worker EventLoopGroup
                       /           \
                EventLoop 1      EventLoop 2
                  /     \             |
             Channel A Channel B   Channel C
                |        |           |
           pipeline A pipeline B  pipeline C

     Each pipeline: decoder -> business handler -> encoder
~~~

The diagram illustrates **roles**, not implying that every connection must be assigned to a different EventLoop. Many `Channel`s can share a single worker EventLoop; a typical server has a boss group for accepting and a worker group for handling accepted connections.

- **`EventLoopGroup`** is a collection of event loops, managing worker threads and assigning channels.
- **`Channel`** is the abstraction for a socket/transport; on the server side there is a **listening channel**, and each client produces an **accepted child channel**.
- **`ChannelPipeline`** holds ordered handlers that perform decoding, authentication, business logic, encoding, logging, and other steps.
- **`ChannelHandlerContext`** lets handlers forward inbound events, write outbound data, access the `Channel`, and manipulate the pipeline.
- **`ChannelFuture`** represents the result of an asynchronous operation such as `connect()`, `bind()`, `writeAndFlush()`, or `close()`.

### Inbound and Outbound Flow

~~~text
TCP bytes
   |
[Netty transport / EventLoop]
   |
   v
[frame decoder] --> [text decoder] --> [business handler]
                                            |
                                            | ctx.writeAndFlush("ACK...\n")
                                            v
[Netty transport] <-- [text encoder] <------+
   |
TCP bytes outbound
~~~

The pipeline routes inbound and outbound handlers in their respective directions. Specifically, when the business handler calls `ctx.writeAndFlush(...)`, the outbound event starts from **that handler's position** and travels backward through outbound handlers placed **before it**. That is why `StringEncoder` is placed ahead of the business handler in the example below. Calling `channel.writeAndFlush(...)` starts outbound traversal from the tail of the pipeline.

An event loop processes callbacks for its managed channels sequentially, reducing the need to lock socket state across threads. However, **a handler that blocks the EventLoop also slows down other connections on that same event loop**. Synchronous database queries, sleeps, or waiting on `Future.sync()` must be moved to appropriate asynchronous mechanisms or executors.

Netty also offers other transports, such as Linux epoll or macOS/BSD kqueue where supported. When switching transports, abstractions like `Channel`, `EventLoop`, and pipeline keep the same core model, though you should not assume **every transport** underneath uses `java.nio.channels.Selector` itself.

## 4. Example: Line-Based TCP Server with Java Netty

Suppose a server receives text commands terminated by `\n` and replies `ACK: <command>\n`. With plain NIO, we would have to hold byte fragments, scan for newlines, buffer/write partial sends, and manage readiness manually. With Netty, we just pick handlers matching the line protocol and write the business logic.

Example using Netty 4.x, running on the main thread and using the NIO transport:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NettyLineServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
        NioEventLoopGroup workerGroup = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline pipeline = ch.pipeline();
                        pipeline.addLast("frame",
                                new LineBasedFrameDecoder(8192));
                        pipeline.addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8));
                        pipeline.addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8));
                        pipeline.addLast("application",
                                new LineReplyHandler());
                    }
                });

            // Only block the main thread to run server lifecycle.
            ChannelFuture bindFuture = bootstrap.bind(9000).sync();
            Channel serverChannel = bindFuture.channel();
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static final class LineReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            String response = "ACK: " + request + "\n";

            ctx.writeAndFlush(response).addListener(future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Real apps should log with context and control exposure.
            ctx.close();
        }
    }
}
~~~

What has Netty handled in this example?

1. `ServerBootstrap` creates the listening channel, accepts clients, assigns child channels to the worker group, and calls `initChannel()` per connection.
2. `NioEventLoopGroup` drives NIO readiness. We do not write `Selector.select()`, iterate `SelectionKey`s, or manually register `OP_READ/OP_WRITE`.
3. `LineBasedFrameDecoder` accumulates bytes until a full line arrives. If a client sends `"PI"` then `"NG\n"`, the business handler only receives `"PING"` once the delimiter arrives. If one read contains `"PING\nPONG\n"`, the handler is invoked for two messages.
4. `StringDecoder` turns a UTF-8 frame into a `String`. `StringEncoder` turns the response `String` into a `ByteBuf` for Netty to send over the socket.
5. `ctx.writeAndFlush()` writes into the pipeline, letting Netty manage the outbound buffer, partial writes, and writable readiness. `ChannelFuture` reports whether Netty's write operation succeeded/failed; it **does not prove the client processed the response**.
6. When shutting down, `shutdownGracefully()` lets Netty terminate its event loops; `sync()` is called on the **main thread**, not inside an EventLoop handler.

**Self-test the example:** Try sending two lines `HELLO\nWORLD\n` over one TCP connection. The server returns two separate lines thanks to `LineBasedFrameDecoder` and appending `\n` in the response. One `channelRead()` call does not mean a line is complete; the decoder handles reassembly and splitting.

**Note:** Here `LineBasedFrameDecoder(8192)` caps frame length so unbounded data is not buffered if a peer never sends a newline; handle oversized-frame errors per protocol policy. `StringDecoder` does not mean every protocol is valid UTF-8: binary protocols need different codecs.

## 5. Things Netty Still Requires the Application to Decide

Netty handles substantial I/O plumbing, but **does not automatically understand business semantics or protocol contracts**:

| Remaining work | Example application decisions |
| --- | --- |
| Message rules | Is each command newline-terminated, length-prefixed, or binary-header framed? |
| Payload validation | Does data match format, encoding, schema, version, permissions, and size limits? |
| Security | Is TLS used, where do certificates come from, how are peer authentication and authorization enforced? |
| Error policy | Should malformed syntax return an error response, drop the request, or close the connection? |
| Flow control | When a peer reads slowly, should reading pause, producers slow down, messages drop, or requests reject? |
| Business completion | When is a request considered successful in business terms, and is an application-layer ACK needed? |
| Heavy tasks | Offload slow CPU/DB work off the EventLoop; define timeouts, cancellation, and concurrency limits |
| Lifecycle | Idle timeouts, heartbeats, reconnects, graceful shutdown, peer half-close handling, and cleanup |

### ByteBuf: Netty Helps Allocate, Yet Ownership Still Matters

`ByteBuf` replaces `ByteBuffer` in many Netty APIs to offer separate reader/writer indices, convenient operations, pooling support, and reference counting for appropriate buffer types. Manual `flip()/compact()` is usually unnecessary when handlers read/write `ByteBuf`.

However, **never assume every `ByteBuf` frees itself automatically**:

- `SimpleChannelInboundHandler<ByteBuf>` by default auto-releases the message after `channelRead0()` finishes.
- If using `ChannelInboundHandlerAdapter` and receiving a `ByteBuf` without forwarding it, you must usually call `ReferenceCountUtil.release(msg)` when done.
- When retaining a `ByteBuf` beyond a callback for asynchronous work, manage ownership with balanced `retain()`/`release()`; copy data when appropriate.
- A buffer whose ownership has been transferred to `ctx.writeAndFlush(buf)` must not be manually `release()`d again immediately.

Netty improves **memory-management mechanisms**, yet cannot know which references the application holds past a lifecycle boundary. `ByteBuf` leaks can still grow direct memory and cause failures.

### Backpressure: Tools Exist, Yet Policy Is Still Needed

Outbound buffers cannot grow infinitely when a client reads slowly. Netty provides `WriteBufferWaterMark` and `Channel.isWritable()` to signal capacity to accept more outbound data relative to watermarks. Handlers can react inside `channelWritabilityChanged()`:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canSendMore = ctx.channel().isWritable();

    // Update the application's producer state:
    // canSendMore == false: pause or throttle generating more data.
    // canSendMore == true: may resume according to queue policy.
    updateApplicationProducer(canSendMore);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateApplicationProducer` here is an illustrative method written by the application. `isWritable()` does **not** confirm the socket can always write immediately, and watermarks do **not** automatically bound every application-layer queue. If inbound control is needed, consider `AUTO_READ` or `ChannelConfig.setAutoRead(false)`, then actively call `read()` when ready, paired with a safe mechanism to resume reading.

### TLS and Other Protocols

With plain Java NIO, non-blocking TLS typically requires coordinating `SSLEngine`, handshake state, and encrypted/decrypted byte buffers. Netty provides `SslContext` and `SslHandler` to integrate TLS into the pipeline; however, you must still configure certificates/trust, verification policies, and handshake error handling. **Without adding `SslHandler`, a normal Netty TCP server still transmits unencrypted data.**

For UDP, Netty provides `DatagramChannel` and datagram message types; however, transport semantics still differ from TCP (UDP preserves datagram boundaries, without automatic ordering or retransmission). Netty abstracts I/O operations without changing the underlying guarantees of TCP/UDP.

## 6. Testing Pipelines Without Opening Network Ports

`EmbeddedChannel` tests the sequence inbound → decoder → business handler → encoder → outbound directly in memory. With the `LineReplyHandler` above, you can test a line split across two writes and two lines arriving together:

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

class NettyLineServerTest {
    @Test
    void mergesFragmentAndSplitsTwoLines() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyLineServer.LineReplyHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // No newline yet.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nHELLO\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("ACK: PING\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK: HELLO\n",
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

This test verifies **framing and pipeline processing order**. It does not verify real TCP, `Selector`, network errors, TLS handshakes, or performance under load; those require integration tests with real clients/servers and proper measurement tools. In the example, the test explicitly calls `release()` on the `ByteBuf`s retrieved from `EmbeddedChannel` outbound to avoid leaks.

## 7. When to Use Netty vs. Plain NIO?

| Criterion | Plain Java NIO | Netty |
| --- | --- | --- |
| Learning readiness/Reactor mechanics | Very direct since you touch `Selector` and `SelectionKey` directly | Mechanics visible through `EventLoop` and abstractions |
| Tiny demo needing only basic read/write | Can suffice if you actively control the loop | Adds dependency/concepts to learn |
| Multi-connection server, multiple codecs | Build dispatcher, buffers, framing, error handling manually | Built-in bootstrap, pipeline, codecs, and futures |
| Needing TLS, idle timeouts, metrics, I/O logic testing | Integrate and maintain many parts yourself | Supporting handlers/tools available, still must configure properly |
| Needing stable performance | Depends heavily on implementation quality | Optimizations and transport choices available, still must measure on real workload |

Choosing Netty **is not** a guarantee that the application will always be faster than plain NIO; results depend on configuration, protocol, memory allocation, connection count, and business logic. Netty's major value is reducing the amount of I/O infrastructure a team must maintain itself while offering consistent extension points.

### Common Mistakes When Moving from NIO to Netty

1. **Rewriting `Selector.select()` inside handlers.** Netty already coordinates readiness; handlers just react to events and pass data along the pipeline.
2. **Thinking `channelRead()` = one TCP request.** TCP is still a byte stream. To receive messages, install a suitable framing decoder.
3. **Calling `sync()`/`await()` inside an EventLoop.** These can block or deadlock; use listeners or async callbacks. Calling `sync()` on the main thread to keep the server running is a different case.
4. **Running heavy business logic inside `channelRead()`.** One EventLoop may serve many connections, so blocking affects other connections.
5. **Forgetting frame and buffer limits.** Decoders help only when configured with proper thresholds; watermarks do not replace business quotas/timeouts.
6. **Forgetting `ByteBuf` reference counting.** Failing to release when owning causes leaks; releasing after Netty took ownership can cause use-after-free errors.
7. **Assuming Netty automatically enables TLS encryption, auth, or reconnect.** These features require adding specific handlers, configuration, and policies.
8. **Believing write future success means the peer processed it.** Build protocol-level ACKs/responses if business confirmation is needed.

## 8. Application Scenario and Self-Check Questions

A device-command ingestion system has 20,000 TCP connections, with binary packets having a 4-byte length header and up to 256 KiB payload. Using plain NIO, the team would manually manage `Selector`, partial reads, partial writes, timeouts, connection closes, and queues. Using Netty, the team can choose `ServerBootstrap` + a worker `EventLoopGroup`, add `LengthFieldBasedFrameDecoder`, and focus on payload validation, device authorization, and task dispatch. They must also define timeouts, in-flight request limits, backpressure mechanisms, and behavior when a peer sends an invalid header or disconnects mid-frame.

Question: *Netty already has `LengthFieldBasedFrameDecoder`, so do we still need to understand TCP streams and frame structure?* **Yes.** The decoder needs accurate header/length/limit parameters defined by **your protocol**; supplying wrong parameters can misread boundaries and hang waiting forever or reject valid frames.

Question: *Netty already has `ChannelFuture`, so do we still need application ACKs?* **Yes, if you need to know business processing finished.** The future reports asynchronous operation status inside Netty, whereas an application ACK confirms behavior at the protocol layer.

**Remember:** Netty handles bootstrapping, the Reactor/EventLoop model, Channel lifecycle, pipeline dispatch, outbound buffering, configurable codecs, and asynchronous APIs. The application remains responsible for framing, security, resource bounds, `ByteBuf` ownership, backpressure policies, and business logic. Understanding this boundary of responsibility helps use Netty to cut boilerplate I/O code while preserving correctness and operability.
