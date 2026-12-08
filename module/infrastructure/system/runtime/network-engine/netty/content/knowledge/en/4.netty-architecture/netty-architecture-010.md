# Component Relationships from Bind to Message Processing

## 1. Viewing Netty as a Chain of Responsibilities

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, the goal is not merely calling `bind(9000)` to open a network port. We need to understand which component accepts connections afterward, which component detects incoming data, who decodes bytes, who executes business logic, and how replies travel back to the socket.

With **Netty 4.x** and a TCP server, the common processing chain is:

~~~text
Application startup
    |
    v
ServerBootstrap
    |-- configures connection-accepting group (boss EventLoopGroup)
    |-- configures child connection I/O group (worker EventLoopGroup)
    |-- configures NioServerSocketChannel
    |-- attaches ChannelInitializer as childHandler
    |
    v
bind(host, port) ---> Server Channel is registered and listening on TCP
    |
    v
Boss EventLoop receives ACCEPT event
    |
    v
Create / obtain SocketChannel for client
    |
    +--> childOption applied to child connection
    +--> ChannelInitializer builds pipeline for child connection
    +--> Worker EventLoop registers and serves Channel
                  |
                  v
       ChannelPipeline receives inbound events
                  |
       FrameDecoder -> MessageDecoder -> BusinessHandler
                                             |
                                         process request
                                             |
                                        write / flush
                                             |
       TCP socket <-- Encoder <--- outbound event
~~~

This is a conceptual map; it does not mean each arrow corresponds to a new thread. Netty uses `EventLoop` instances to drive many `Channel` instances; normally there is **no dedicated I/O thread per connection**.

Three layers of responsibility should be separated:

- **Transport lifecycle:** initialization, bind/connect, accept, register, read/write, close. Main components are `Bootstrap`, `Channel`, `EventLoopGroup`, and `EventLoop`.
- **Message processing flow:** events traversing `ChannelPipeline` and `ChannelHandler` instances, optionally framed/decoded/encoded by codecs.
- **Application rules:** request meaning, authentication, permissions, responses, errors, timeouts, and load limits defined by the application.

Netty supplies the architecture for the first two layers and many built-in codecs; it does not understand a custom binary protocol or execute business rules on its own.

## 2. Component Map and Ownership Relationships

| Component | Role in the Server | Relationship with Other Components |
| --- | --- | --- |
| `ServerBootstrap` | Configures and launches the TCP server | Takes `bossGroup`, `workerGroup`, server `Channel` class, and `childHandler` |
| `NioServerSocketChannel` | Channel listening for TCP connections on the bound address/port | Registered with a boss event loop |
| `NioSocketChannel` | Channel for **one accepted TCP client connection** | Registered with a worker event loop, owns a dedicated pipeline |
| `EventLoopGroup` | Pool of event loops performing I/O and tasks | `ServerBootstrap.group(boss, worker)` assigns roles |
| `EventLoop` | Drives events and tasks for registered channels | One event loop can manage many channels |
| `ChannelInitializer` | Sets up the pipeline for a new channel | Used as `childHandler` to populate handlers on each child connection |
| `ChannelPipeline` | Ordered chain of handlers bound to a channel | Propagates inbound/outbound events and handles exceptions |
| `ChannelHandlerContext` | Context of one handler at one position in a pipeline | Supports forwarding events, writing, closing, and accessing executor/channel |
| Frame decoder / codec | Converts byte streams into frames/messages and vice versa | Lives in the pipeline, before or around business handlers |
| Business handler | Determines responses upon receiving valid messages | Receives decoded messages, issues outbound writes, handles errors |
| `ChannelFuture` | Tracks the result of an asynchronous operation | Returned by bind, connect, write, close; listeners can be attached |

One `Channel` has one `ChannelPipeline` attached to it. However, the **server channel's pipeline** and **each child channel's pipeline** are distinct pipelines. This distinction is especially critical when choosing between `handler()` and `childHandler()` on `ServerBootstrap`.

## 3. Startup Sequence: From ServerBootstrap to Bind

### 3.1. Creating EventLoopGroup Instances

A Netty NIO TCP server setup commonly begins with:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();
~~~

- **Boss group** handles incoming connection-acceptance events on the server channel. One boss event loop can serve one or more server channels.
- **Worker group** handles I/O for accepted child connections. One worker event loop can serve many TCP clients.
- Appropriate thread counts depend on listening port count, connections, workload characteristics, and tasks on the event loop. You cannot assume "one worker thread per client."

Groups are typically created during server startup and **reused**, rather than created per client or per request.

### 3.2. Configuring ServerBootstrap

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Declare handlers for EACH client connection.
        }
    });
~~~

Distinguish the methods:

- `channel(NioServerSocketChannel.class)` chooses the **server channel** class for listening to TCP over the NIO transport.
- `option(...)` applies options to the **server channel**; here `SO_BACKLOG` relates to the OS pending-connection queue, subject to OS limits.
- `childOption(...)` applies options to **accepted child channels**; `SO_KEEPALIVE` relates to socket-level TCP keepalive.
- `handler(...)` configures handlers for the **server channel** (e.g., observing listening socket events).
- `childHandler(...)` attaches a handler initializer for **each child channel**. Decoders reading client data and TCP business handlers normally live here.

If you add `StringDecoder` only inside `ServerBootstrap.handler(...)`, that decoder will not automatically appear in child connection pipelines.

### 3.3. Bind Does Not Directly Process Messages

~~~java
ChannelFuture bindFuture = bootstrap.bind(9000);
bindFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Bind succeeded");
    } else {
        future.cause().printStackTrace();
    }
});
~~~

`bind()` initiates an asynchronous operation and returns a `ChannelFuture`. In the standard startup path, Netty creates the server channel, registers it with an event loop, and binds it to the address/port. Once successful, the server channel is ready to listen for connections; **it does not yet represent a client sending requests**.

You can call `bootstrap.bind(9000).sync()` on the **`main` thread** to wait for initialization to finish before serving traffic. Never call `sync()` or `await()` waiting on event-loop futures from inside a handler running on an event loop.

Common causes of bind failure: port already used by another process, nonexistent/invalid bind address, OS permissions, or mismatched transport configuration. Inspect the outcome via `ChannelFuture`; never assume `bind()` succeeded instantaneously.

## 4. Which Components Does a New TCP Connection Pass Through?

After binding succeeds:

1. **Client opens a TCP connection** to the server's listening IP address and port.
2. The OS and Netty transport detect that a new connection is ready to be accepted.
3. **Boss EventLoop** processes the accept event on the server channel; Netty creates/obtains a child channel, such as `NioSocketChannel`.
4. Netty applies child options to the child channel and attaches the `ChannelInitializer` supplied via `childHandler`.
5. **Worker EventLoopGroup** registers the child channel onto a worker event loop.
6. `ChannelInitializer` builds the child channel's pipeline; those handlers then participate in reading/writing data and lifecycle events.
7. As the channel progresses, appropriate callbacks such as `channelRegistered()`, `channelActive()`, and `channelRead()` fire according to channel state.

The exact timing of `initChannel()` depends on the registration path and `ChannelInitializer` mechanics; architecturally, what matters is that the child's pipeline is prepared before connection events are handled.

### Server Channel and Child Channels Are Not the Same

~~~text
Server Channel: 0.0.0.0:9000
    |                   [listen + accept]
    |
    +--> Child Channel A: client 192.0.2.10:51001
    |        +-- Pipeline A
    |        +-- Worker EventLoop #1
    |
    +--> Child Channel B: client 192.0.2.11:51002
    |        +-- Pipeline B
    |        +-- Worker EventLoop #2
    |
    +--> Child Channel C: client 192.0.2.12:51003
             +-- Pipeline C
             +-- Worker EventLoop #1
~~~

Addresses above are illustrative. Child A and C may share an event loop, yet they **do not share the same pipeline**. Modifying A's pipeline does not automatically alter C's pipeline.

Handler state must also be designed cleanly: instantiating a new handler inside `initChannel()` normally fits per-connection state. Reuse the **same handler instance** across pipelines only when designed for safe sharing and marked `@ChannelHandler.Sharable` where appropriate; never arbitrarily share handlers holding per-client mutable state.

## 5. Inbound Data Travels from Socket to Business Logic

With TCP, the transport delivers an **ordered byte stream** without preserving boundaries between sender `write()` calls. Netty reads bytes into `ByteBuf`; before invoking business logic, the pipeline typically performs **framing** and **decoding**.

For example, a client sends `PING\n`, yet bytes arrive across two reads:

~~~text
Read 1: "PI"
Read 2: "NG\n"
~~~

An appropriate pipeline:

~~~text
             Inbound events (flowing from HEAD toward TAIL)
Socket -> ByteBuf
           |
           v
  LineBasedFrameDecoder
  - waits until '\n' arrives
  - rejects oversized frames
           |
           v
       StringDecoder
  - ByteBuf -> UTF-8 String
           |
           v
      BusinessHandler
  - receives String "PING"
  - decides reply "PONG\n"
~~~

`LineBasedFrameDecoder` is an inbound handler performing framing; `StringDecoder` decodes the frame content into a `String`; the business handler receives the complete request. While the decoder lacks a full frame, it holds/accumulates needed bytes until subsequent reads and **does not emit a complete message** to downstream handlers.

Similarly, for length-prefixed binary protocols, use `LengthFieldBasedFrameDecoder` with exact offset, field length, and max frame limit. **Using Netty does not solve framing automatically:** the pipeline must select the right decoder.

### Which Events Can a Handler Receive?

A `ChannelInboundHandler` can participate in:

| Event | Practical Meaning |
| --- | --- |
| `channelRegistered` | Channel registered with an EventLoop |
| `channelActive` | Channel became active; for TCP, connected and ready to communicate |
| `channelRead` | Inbound data/message emitted into the pipeline |
| `channelReadComplete` | Current read batch finished per Netty's mechanism |
| `userEventTriggered` | Event emitted by a handler/framework (e.g., idle detector) |
| `exceptionCaught` | Exception propagating through the pipeline |
| `channelInactive` | Channel is no longer active |
| `channelUnregistered` | Channel detached from EventLoop |

Handler events depend on channel type and actual pipeline. `channelReadComplete()` does **not** mean an application request or transaction finished; it simply marks one Netty I/O read batch.

## 6. How Does Outbound Data Travel Backward Through the Pipeline?

Inbound and outbound have **opposite propagation directions**:

~~~text
Pipeline:
[HEAD] -> [FrameDecoder] -> [StringDecoder] -> [StringEncoder] -> [BusinessHandler] -> [TAIL]
           inbound -->       inbound -->        <-- outbound

Inbound (channelRead): HEAD -> ... -> BusinessHandler -> TAIL
Outbound (ctx.writeAndFlush inside BusinessHandler):
                       BusinessHandler -> StringEncoder -> HEAD -> socket
~~~

Points to remember:

- `ctx.fireChannelRead(msg)` forwards inbound events to the **next** inbound handler after the current context.
- `ctx.writeAndFlush(msg)` searches for outbound handlers toward the **pipeline head**, starting from the calling context's position.
- `channel.writeAndFlush(msg)` starts from **TAIL** and walks backward toward HEAD.
- `write()` enqueues data into Netty's write path; `flush()` requests pushing previously written data out. `writeAndFlush()` combines both.

Therefore, **both encoder placement and write invocation point matter**. In the sample pipeline, `StringEncoder` must appear before `BusinessHandler` if the business handler calls `ctx.writeAndFlush("PONG\n")`, ensuring outbound data passes through the encoder before reaching the transport.

Asynchronous writes return a `ChannelFuture`. A succeeded future does not mean the client has read, decoded, or persisted business data. When business confirmation is needed, the protocol must provide an application-level response/acknowledgment.

## 7. TCP Server Example: Complete from Bind to Reply

The snippet below uses **Netty 4.x** APIs, assuming required Netty modules are on the classpath. The server speaks a line protocol: clients sending `PING\n` receive `PONG\n`; any other message receives `UNKNOWN\n`.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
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
import java.nio.charset.StandardCharsets;

public final class NettyLineServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new PingHandler());
                    }
                });

            // Only the main thread waits on bind/server shutdown.
            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println("Listening on port 9000");

            // Wait until the server channel closes.
            bound.channel().closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class PingHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            String response = "PING".equals(request)
                ? "PONG\n" : "UNKNOWN\n";

            // String travels through StringEncoder along the outbound path.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
~~~

This server **illustrates the architecture** and omits TLS, authentication, timeouts, rate limits, business-level backpressure, and graceful connection draining.

### Tracing One Request

Suppose a client sends `PING\n`:

1. `ServerBootstrap.bind(9000)` created and bound the server channel. The server is listening.
2. Client connects; boss loop processes accept; Netty creates child `NioSocketChannel` and registers it with a worker loop.
3. `ChannelInitializer.initChannel()` inserts four handlers into that child's pipeline.
4. Transport receives TCP bytes and dispatches an inbound `ByteBuf` event to the pipeline.
5. `LineBasedFrameDecoder` buffers a complete line while capping frame size; `StringDecoder` creates a `String` via UTF-8.
6. `PingHandler.channelRead0()` receives `"PING"`, without manual `Selector` handling or byte reassembly.
7. `ctx.writeAndFlush("PONG\n")` triggers outbound traversal: `StringEncoder` converts `String` to `ByteBuf`, and the transport hands data to the OS to send.
8. `ChannelFutureListener.CLOSE_ON_FAILURE` closes the channel if the write fails. When the client or admin closes the connection, Netty fires the corresponding inactive/close events.

**The server channel** continues listening for other clients. **The child channel** and this client's pipeline live independently until closed.

### Why Does the Code Not Call read() Manually?

Netty's NIO transport and pipeline trigger reads automatically when `autoRead` is enabled (normally the default). `LineBasedFrameDecoder` emits messages only after gathering enough data; business handlers are invoked via event flow. When stricter backpressure is needed, applications can toggle `autoRead` and control intake policies, while ensuring reads resume once ready.

## 8. Verifying the Pipeline Without Opening a Port: EmbeddedChannel

`EmbeddedChannel` lets you push data into an in-memory pipeline and inspect outbound messages without binding ports or opening sockets. This is an effective way to verify **framing, decoding, handlers, encoding, and ownership** working together.

The example below can run in a separate Java program sharing the classpath with the server:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class PipelineCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyLineServer.PingHandler()
        );

        try {
            // TCP may deliver bytes across fragmented reads.
            ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)
            );

            if (ch.readOutbound() != null) {
                throw new AssertionError("Replied too early");
            }

            ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8)
            );

            ByteBuf reply = ch.readOutbound();
            if (reply == null) {
                throw new AssertionError("Missing reply");
            }
            try {
                String actual = reply.toString(StandardCharsets.UTF_8);
                if (!"PONG\n".equals(actual)) {
                    throw new AssertionError(actual);
                }
                System.out.println("PASS: " + actual.trim());
            } finally {
                reply.release(); // Test owns the extracted outbound ByteBuf.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Expectation: after `"PI"` there is no reply; after `"NG\n"`, the decoder emits a complete frame, the handler generates `"PONG\n"`, and the encoder produces an outbound `ByteBuf`. This verifies pipeline logic; it **does not** prove the server binds a port, TLS handshakes work, or p99 latency holds up under thousands of real connections.

For integration tests, bind a server to an OS-assigned ephemeral port, connect a real client, send data, and ensure channels/groups shut down cleanly afterward.

## 9. EventLoop and ChannelPipeline Determine the Threading Model

A `Channel` is normally bound to one `EventLoop` for the duration of its registration with that event loop. For standard handlers, callbacks for a single channel execute sequentially on the handler's executor—typically the I/O event loop.

This lets handlers maintain per-connection state without acquiring locks on every callback. Yet it **does not mean the entire system is single-threaded**: other channels may run on different event loops, and specific handlers may be offloaded to another executor.

### Blocking the Event Loop Affects Multiple Connections

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    Thread.sleep(1000);  // Avoid on I/O EventLoop!
    ctx.writeAndFlush("DONE\n");
}
~~~

For one second, the event loop running this cannot process other events assigned to it. Synchronous JDBC calls, blocking HTTP clients, `Future.get()`, `join()`, or CPU-intensive work cause the exact same effect.

Two standard approaches:

- Assign handlers requiring blocking I/O to a `DefaultEventExecutorGroup` or suitable worker executor, with concurrency limits, bounded queues, and timeouts.
- Use truly asynchronous I/O APIs, attach completion callbacks, and **never call `get()`/`join()`** on the event loop.

Example configuring pipeline offloading directly:

~~~java
DefaultEventExecutorGroup businessWorkers =
    new DefaultEventExecutorGroup(8);

// When initializing the child pipeline:
pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
pipeline.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast(businessWorkers, "business", new BlockingHandler());
~~~

This is an **illustrative snippet**: you must declare `pipeline`, `BlockingHandler`, imports, and call `businessWorkers.shutdownGracefully()` when stopping the server. Offloading avoids holding the I/O loop with blocking handlers, though it does not remove capacity limits on workers and downstream services.

## 10. ByteBuf, Message Ownership, and Reference Counting

Netty's TCP transport reads bytes into `ByteBuf`. Some `ByteBuf` implementations use **reference counting**, making pipeline architecture also a **data ownership transfer** architecture.

| Scenario | Responsibility |
| --- | --- |
| `SimpleChannelInboundHandler<String>` receives `String` from decoder | No manual `release()` needed because `String` is not reference-counted |
| `SimpleChannelInboundHandler<ByteBuf>` receives `ByteBuf` with `autoRelease=true` (default) | Handler must not retain buffer past callback without `retain()` or copy |
| `ChannelInboundHandlerAdapter.channelRead()` finishes with a `ByteBuf` and does **not** forward | Handler must release while still holding ownership, e.g., `ReferenceCountUtil.release(msg)` |
| Handler forwards inbound message via `ctx.fireChannelRead(msg)` | Transfers handling to the next handler; do not also release the same reference |
| Handler keeps data for an async worker | Convert to immutable data or use balanced `retain()`/`release()`, avoiding unsafe concurrent access |
| Test pulls outbound `ByteBuf` from `EmbeddedChannel.readOutbound()` | Test owns and must release the retrieved buffer |

In the TCP example, `LineBasedFrameDecoder` and `StringDecoder` operate on `ByteBuf` before the business handler receives `String`; the pipeline/codecs manage buffers according to each handler's contract.

If a handler allocates a `ByteBuf` and calls `writeAndFlush(buf)`, ownership normally transfers to the outbound path. Do not call `release()` on that same buffer right after writing unless an explicit ownership scheme dictates it.

## 11. Relationships with Backpressure, TLS, and TCP/UDP Transports

### 11.1. Backpressure Connects Socket Layer and Business Layer

Netty provides `Channel.isWritable()`, `channelWritabilityChanged()`, and write-buffer watermarks to signal **outbound** pressure on a channel. When a receiver is slow, the write queue can grow; writing endlessly risks memory exhaustion.

This is **distinct** from queues of requests waiting on business processing. If decoders emit messages faster than handlers/DBs process them, add in-flight request caps, timeouts, admission control, or read-throttling/pausing mechanisms.

You can consider `channel.config().setAutoRead(false)` and re-enabling once pressure subsides. However, disabling `autoRead` does not discard already-decoded messages or queued tasks, so it cannot be the sole in-flight bound.

### 11.2. Where Does TLS Appear in the Pipeline?

For a TCP server using TLS, `SslHandler` is normally added **before** the frame decoder in the inbound direction:

~~~text
Socket/TCP ByteBuf
       |
       v
    SslHandler   (TLS handshake + decrypt inbound)
       |
       v
 FrameDecoder -> MessageDecoder -> BusinessHandler

BusinessHandler -> Encoder -> SslHandler (encrypt outbound) -> Socket
~~~

When using TLS, build/configure `SslContext`, certificates, trust policies, and monitor the handshake. Adding `SslHandler` does not automatically handle user authentication or business authorization. Never process HTTP or custom protocol bytes prior to TLS decryption on a TLS-enabled channel.

### 11.3. UDP Has Bind Without TCP Accept

`Bootstrap` with `NioDatagramChannel` can `bind()` a UDP address/port and receive `DatagramPacket` messages. There is **no** `NioServerSocketChannel` accepting TCP connections, and no accept step spawning a child channel per datagram:

~~~text
Bootstrap + NioDatagramChannel
     |
   bind(UDP port)
     |
 DatagramPacket(sender, recipient, content)
     |
 Datagram handler / application protocol
     |
 outbound DatagramPacket
~~~

Because UDP preserves datagram boundaries, message-handling rules differ from TCP byte streams. UDP does not guarantee ordering or retransmission of lost datagrams. Choosing `NioDatagramChannel` does not enable TCP mechanics or turn datagrams into reliable request/response exchanges.

## 12. Common Misconceptions When Reading Netty Architecture

| Misconception | Accurate Explanation |
| --- | --- |
| "`bind()` returning means clients are connected" | Binds server channel to port; clients must connect and be accepted separately |
| "`ServerBootstrap` uses one Channel for all clients" | Server channel listens; each TCP connection gets its own child channel |
| "One Channel has its own Java thread" | Multiple channels can share a single EventLoop |
| "`handler()` and `childHandler()` are equivalent" | Server channel's handlers differ from child channels' pipelines |
| "Receiving one `channelRead` on TCP means one message" | TCP is a byte stream; application decoders define message boundaries |
| "Handlers run in declaration order in both directions" | Inbound and outbound run in opposite directions; `ctx.write` starts from context position |
| "`writeAndFlush()` means the client processed it" | Future only indicates Netty write completion, not peer business confirmation |
| "Using EventLoop means no blocking worries" | Code running on the loop can still block or burn CPU too long |
| "StringDecoder is enough for any TCP protocol" | Framing and appropriate message size limits are mandatory |
| "`EmbeddedChannel` proves real throughput" | It tests the pipeline in memory; real sockets and load tests are needed for network behavior |

## 13. Self-Check Exercise Following the Processing Flow

**Scenario:** A TCP server called `bootstrap.bind(9000)` successfully. Three clients A, B, and C connect. A sends `PING\n`; B sends `PI` and then `NG\n`; C sends a line exceeding the frame limit.

1. **Who listens on the port and who represents B's connection?** The server `NioServerSocketChannel` listens; B has its own child `NioSocketChannel`.
2. **How do boss group and worker group divide work?** Boss handles accept; workers handle child channel I/O and events.
3. **Can B trigger `channelRead` twice yet only trigger `channelRead0(String)` once?** Yes. The frame decoder waits until the line is complete before forwarding a message.
4. **What happens to C on an oversized frame?** Depending on decoder and pipeline configuration, an exception such as `TooLongFrameException` may fire; handlers need an appropriate error/close policy. Unbounded frames must never be allowed by default.
5. **Why does `PingHandler` need an encoder when returning a string?** The TCP transport ultimately needs bytes, and `StringEncoder` converts outbound `String` to `ByteBuf`; in the sample pipeline, `ctx.writeAndFlush()` passes through the encoder.
6. **If B runs a 2-second JDBC call on the EventLoop, can A slow down?** Yes, if A and B share that event loop; offload blocking work or use genuinely non-blocking APIs.
7. **After B disconnects, does the server stop listening?** No. B's child channel closes; the server channel keeps accepting other clients until the server channel itself is closed.

## 14. Summary Diagram of the Complete Journey

~~~text
CONFIG / START
ServerBootstrap
    |-- bossGroup  ------> ServerChannel EventLoop
    |-- workerGroup -----> ChildChannel EventLoop(s)
    |-- channel(NioServerSocketChannel)
    |-- childHandler(ChannelInitializer)
    +-- bind(port) -------> listening server channel

CONNECTION
Client connects
    --> ServerChannel accept
    --> NioSocketChannel created
    --> child pipeline configured
    --> child Channel registered on worker EventLoop

INBOUND
TCP bytes
    --> ByteBuf
    --> FrameDecoder
    --> MessageDecoder
    --> BusinessHandler (meaningful message)

OUTBOUND
BusinessHandler
    --> ctx.writeAndFlush(response)
    --> MessageEncoder
    --> transport write / flush
    --> TCP peer

LIFECYCLE / OPERATIONS
ChannelFuture, channelInactive, closeFuture, shutdownGracefully
TLS: SslHandler before application codecs
Backpressure: outbound watermarks + inbound/in-flight limits
Tests: EmbeddedChannel for pipeline; integration/load tests for real sockets
~~~

**Key takeaway:** `ServerBootstrap` creates the entry point, `EventLoopGroup` supplies execution loops for events, `Channel` represents the server socket or a connection, `ChannelPipeline` turns raw I/O events into messages and business processing, and `ChannelFuture` tracks asynchronous completion. By tracing **bind → accept → child channel → pipeline → decoder → handler → encoder → write/flush**, you can pinpoint misconfigurations, framing bugs, stalled event loops, `ByteBuf` leaks, and misplaced handlers accurately.
