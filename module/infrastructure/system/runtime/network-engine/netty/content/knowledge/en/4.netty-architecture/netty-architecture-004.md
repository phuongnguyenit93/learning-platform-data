# ChannelPipeline and the Processing Chain of Each Channel

> **Chapter:** Netty Architecture  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Topic:** How to organize, route, and control events across the handlers belonging to a Channel.

In Netty, a **Channel** represents an I/O endpoint such as a TCP connection, listening socket, or UDP channel. Each Channel comes with a **ChannelPipeline** — a chain of **ChannelHandler** instances handling read, write, connection state, and error events. The pipeline separates network work into clear steps: message framing, decoding, authentication, business processing, encoding, and writing to the network.

This is the central component of Netty's architecture. When building asynchronous network clients/servers, learners need to connect `ChannelPipeline` knowledge with **EventLoop**, **ByteBuf**, **reference counting**, **backpressure**, **TLS**, and testing with **EmbeddedChannel**. In particular, understanding event propagation directions and handler placement helps avoid subtle bugs like bypassed encoders, leaked `ByteBuf` instances, or accidentally blocking the EventLoop.

**Learning objectives:**

1. Explain why each Channel has its own pipeline and which handlers can be shared.
2. Describe the exact traversal paths of **inbound** and **outbound** events.
3. Distinguish between **Channel**, **ChannelPipeline**, and **ChannelHandlerContext** when firing events or writing data.
4. Design a TCP pipeline with framing, codecs, business logic, and response writes.
5. Handle handler lifecycle, exceptions, `ByteBuf`, and test pipelines without real sockets.

## 1. From Socket to Processing Chain

A TCP Channel receives **bytes** from the socket. Those bytes do not necessarily constitute a complete application message: TCP can split a message across multiple reads or coalesce multiple messages into one read. Normally an application should not force a business handler to do framing, decoding, authentication, and database access all by itself.

Instead, the pipeline divides responsibilities:

~~~text
TCP socket
  |
  v  inbound (received from network)
[FrameDecoder] -> [StringDecoder] -> [AuditHandler] -> [BusinessHandler]
                                                           |
                                                           | produce response
                                                           v
TCP socket <- [StringEncoder] <- [AuditHandler] <-----------+
                 outbound (sent back to network)
~~~

For a chat connection, the pipeline might contain a frame decoder, JSON decoder, authentication handler, business handler, and reply encoder. For binary connections, corresponding components might use **LengthFieldBasedFrameDecoder**, **ByteToMessageDecoder**, and **MessageToByteEncoder**. With TLS, **SslHandler** decrypts inbound data before it reaches application codecs and encrypts outbound data before writing to the socket.

### Dedicated Pipeline per Channel

Netty automatically binds a **ChannelPipeline** to each Channel. When a TCP server accepts 1,000 connections, there are normally 1,000 child Channels with 1,000 corresponding pipelines:

~~~mermaid
flowchart TB
    EL[Worker EventLoop]
    EL --> A[Channel A]
    EL --> B[Channel B]
    EL --> C[Channel C]
    A --> PA[Pipeline A: decoder / auth / logic]
    B --> PB[Pipeline B: decoder / auth / logic]
    C --> PC[Pipeline C: decoder / auth / logic]
~~~

**One EventLoop can serve many Channels**, yet each Channel has its own pipeline and connection state. This does not mean every handler object automatically gets copied per Channel: **if a developer inserts the same handler instance into multiple pipelines, that instance is shared**. Most stateful handlers should be instantiated anew inside **ChannelInitializer.initChannel**; a handler annotated **@Sharable** is only appropriate if it is genuinely safe when used concurrently across Channels.

## 2. What Roles Do the Objects Play?

| Component | Responsibility | Example |
| --- | --- | --- |
| **Channel** | Represents a connection/I/O endpoint, supporting async operations like write, flush, close | **NioSocketChannel** for a TCP connection |
| **ChannelPipeline** | Maintains handler order; coordinates inbound/outbound event flow | **ch.pipeline().addLast(...)** |
| **ChannelHandler** | Executes a processing step | Decoder, encoder, business logic, logging |
| **ChannelHandlerContext** | Link node of **one handler inside one pipeline**; gives access to Channel, executor, and event propagation operations | **ctx.fireChannelRead(msg)**, **ctx.writeAndFlush(msg)** |
| **EventLoop** | Runs the Channel's I/O callbacks and scheduled tasks | Reading socket, invoking handlers, running listeners/timers |
| **ChannelFuture / ChannelPromise** | Represents the result of an async I/O operation | Future of **writeAndFlush**, promise forwarded by outbound handlers |

Structurally, a pipeline is a **doubly-linked chain of ChannelHandlerContext nodes**. Each context wraps a handler along with its name/position in that pipeline, and holds links to preceding/succeeding contexts. Two internal components are **HeadContext** (transport side) and **TailContext** (end of the inbound chain). You do not need to create them manually.

A handler can perform multiple related tasks, though it should keep a clear responsibility. For example, a **ByteToMessageDecoder** specializes in accumulating and decoding bytes, while a business handler only receives already-decoded objects.

## 3. Two Event Directions: Inbound and Outbound

### 3.1. Inbound: From Head to Tail

**Inbound** events originate from the I/O layer or are forwarded by a handler, then search for the **next inbound handler toward Tail**. Common events include:

- **channelRegistered**: Channel is registered with an EventLoop.
- **channelActive**: Channel transitions to active state.
- **channelRead**: incoming data or message enters the pipeline.
- **channelReadComplete**: end of a read batch.
- **channelWritabilityChanged**: Channel's writable status changed.
- **channelInactive**: Channel is no longer active.
- **userEventTriggered**: custom event such as **IdleStateEvent**.

With **ChannelInboundHandlerAdapter**, if not consuming the message, the handler usually forwards it:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Record metric or quick check...
    ctx.fireChannelRead(msg); // Forward to the next inbound handler.
}
~~~

When a handler **has completely processed** a message and intentionally consumes it, forwarding is unnecessary. For example, **SimpleChannelInboundHandler<String>** typically receives a `String` and writes a reply; the message does not continue further unless **fireChannelRead** is called.

If an inbound event reaches the end of the pipeline with no handler consuming it, Netty may note the unhandled event; for **ByteBuf** or reference-counted objects, the pipeline tail mechanism may also release the discarded message. However, **never rely on TailContext to mask memory management bugs in custom handlers**.

### 3.2. Outbound: From Tail toward Head

**Outbound** events travel in the opposite direction: from the invocation point through outbound handlers **toward Head/transport**. Outbound operations include **bind**, **connect**, **write**, **flush**, **read** (requesting a read), **disconnect**, **close**, and **deregister**.

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    // Example: measure byte count, inspect message type name...
    ctx.write(msg, promise); // Continue searching for outbound handlers toward Head.
}
~~~

Outbound **write** and **flush** are two separable operations. **ctx.write(msg)** puts data onto the write path; **ctx.flush()** requests pushing queued writes out. **writeAndFlush** combines both. Avoid calling flush after every single message if protocol/load permits reasonable batching, yet do not forget to flush and leave replies sitting in the queue too long.

### 3.3. A Pipeline with Both Inbound and Outbound Handlers

Suppose handlers are added in this order:

~~~text
HEAD
  -> frameDecoder      (inbound)
  -> stringDecoder     (inbound)
  -> stringEncoder     (outbound)
  -> auditHandler      (duplex: inbound + outbound)
  -> businessHandler   (inbound)
TAIL
~~~

When data **hello\n** arrives:

1. Head receives bytes and locates **frameDecoder**.
2. FrameDecoder accumulates bytes into a frame, then passes it to **stringDecoder**.
3. StringDecoder creates a **String**. **stringEncoder** does not handle inbound events so it is skipped.
4. **auditHandler.channelRead** observes the String and forwards it to **businessHandler**.
5. **businessHandler** processes the String, then calls **ctx.writeAndFlush("echo: hello\\n")**.
6. From businessHandler's context, outbound traversal finds **auditHandler.write**, then **stringEncoder.write**, and finally reaches Head to write the `ByteBuf` to the socket.

~~~mermaid
sequenceDiagram
    participant Socket as TCP socket / Head
    participant Frame as FrameDecoder
    participant Decode as StringDecoder
    participant Audit as AuditHandler
    participant Logic as BusinessHandler
    participant Encode as StringEncoder
    Socket->>Frame: ByteBuf "hello\n"
    Frame->>Decode: ByteBuf "hello"
    Decode->>Audit: String "hello"
    Audit->>Logic: fireChannelRead("hello")
    Logic->>Audit: ctx.writeAndFlush("echo: hello\n")
    Audit->>Encode: ctx.write(String, promise)
    Encode->>Socket: Outbound ByteBuf
~~~

**Rule to remember:** inbound travels **head → tail**, outbound travels **tail → head**, and **only handlers implementing the matching interface receive the event**. This describes pipeline ordering, not a single-thread guarantee if you attach separate executors to certain handlers.

## 4. Differences Between ctx, channel, and pipeline When Firing Events

A common mistake is placing an encoder properly in the pipeline, yet sending data from a **position that does not pass through the encoder**.

| Call | Starting Point of Traversal | Consequence |
| --- | --- | --- |
| **ctx.fireChannelRead(msg)** | Immediately after the current context, inbound direction | Only **subsequent** inbound handlers can receive it |
| **ctx.writeAndFlush(msg)** | From the current context, looking for outbound handlers **preceding** it | Skips outbound handlers located after the current context |
| **ctx.channel().writeAndFlush(msg)** | From the pipeline Tail, looking backward toward Head | Can traverse all relevant outbound handlers |
| **ctx.pipeline().writeAndFlush(msg)** | From Tail, same outbound path as Channel | Suitable when starting from the full pipeline |
| **ctx.pipeline().fireChannelRead(msg)** | From Head, inbound direction | Used when genuinely wanting to emit an inbound event from the start, e.g., special event sources/tests |

**Error example:** pipeline is **Head → business → encoder → Tail**. From **business**, calling **ctx.writeAndFlush(String)** walks backward toward Head and **misses the encoder** placed after it. Netty will not know how to write a `String` as a `ByteBuf` to the socket. The fix is placing **encoder before business**, or firing writes from **channel.writeAndFlush** when wanting to traverse the full pipeline. In typical designs, placing the encoder before business and writing via `ctx` is clear and predictable.

**ChannelHandlerContext** is not a second Channel object: it is **the handler's position** in the pipeline. That positional difference is why identically named methods traverse different paths.

## 5. Complete Example: Multi-Layer TCP Echo Server Pipeline

The example below uses **Netty 4.1.x** on Java. For lab practice, you can declare **io.netty:netty-all** from the 4.1.x branch along with JUnit 5 for testing. In real projects, choose a maintained version, align dependencies, and apply security patches.

The server receives **newline-terminated** messages, logs inbound/outbound events, and replies **echo: ...**. Each connection gets its own decoders and handlers.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class PipelineEchoServer {
    // Duplex handler: observes events without altering messages.
    static final class AuditHandler extends ChannelDuplexHandler {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            System.out.println("INBOUND: " + msg);
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            System.out.println("OUTBOUND: " + msg);
            ctx.write(msg, promise); // Preserve promise and msg ownership.
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Write travels backward from current context:
            // Echo -> Audit -> StringEncoder -> Head.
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
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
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
                            .addLast("audit", new AuditHandler())
                            .addLast("echo", new EchoHandler());
                    }
                });

            // sync() on startup main thread, never inside I/O callbacks.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Echo server at 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

If **netcat** is installed, open another terminal and run **nc 127.0.0.1 8080**. Type **xin chao** and press Enter; you will receive **echo: xin chao**. Logs will show **INBOUND** and **OUTBOUND** events. When `auditHandler` observes the outbound item, the data is still a `String`; after **StringEncoder**, data reaches the transport as a `ByteBuf`.

### Why Is Each Handler Needed?

| Handler | Input/Output Types | Role |
| --- | --- | --- |
| **LineBasedFrameDecoder(4096)** | ByteBuf → framed ByteBuf | Prevents misreading TCP boundaries; rejects oversized frames |
| **StringDecoder(UTF-8)** | Framed ByteBuf → String | Decodes text; manages ByteBuf input per decoder contract |
| **StringEncoder(UTF-8)** | String → outbound ByteBuf | Encodes reply before socket write |
| **AuditHandler** | Observes inbound/outbound Objects | Demonstrates a bidirectional handler and event forwarding |
| **EchoHandler** | Receives String, writes String | Business logic and async write result handling |

Because **LineBasedFrameDecoder** emits one frame per line, the application does not depend on how TCP splits or coalesces packets. The encoder does not automatically append newlines, so the business handler explicitly adds **"\n"** to the reply.

**Example limitations:** synchronous **System.out.println** inside handlers is a simple learning observation tool; under heavy load, replace with bounded-cost logging/metrics. The code does not include TLS, authentication, connection limits, read timeouts, or write-rate controls. Those must be added per system requirements.

## 6. Handler Lifecycle and Error Events

Each handler has a lifecycle tied to a **ChannelHandlerContext** in the pipeline:

| Callback or Operation | Meaning | Note |
| --- | --- | --- |
| **handlerAdded** | Handler added to pipeline | Can initialize context-bound state |
| **channelRegistered** | Channel registered with EventLoop | Usually happens before connection processes traffic |
| **channelActive** | Channel enters active state | Can start handshake/application protocol |
| **channelRead** / **channelReadComplete** | Data arrives and a read batch finishes | Does not mean one callback equals one request |
| **channelWritabilityChanged** | Signal that outbound queue crossed thresholds | Basis for backpressure |
| **channelInactive** | Channel stops being active | Clean up pending request state |
| **handlerRemoved** | Handler leaves pipeline | Release handler-held resources |
| **exceptionCaught** | Receives exceptions propagated to handler position | Classify errors, log, decide to close/continue |

Do not rely on absolute ordering across all callbacks when the pipeline is modified dynamically or tasks run on different executors. However, with a fixed pipeline and handlers all running on the Channel's EventLoop, callbacks execute sequentially in event order.

### Exception Propagation

**exceptionCaught** is the callback that observes errors propagating through the pipeline. A handler can:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Record metrics/logs and hand off to downstream error handler.
    ctx.fireExceptionCaught(cause);
}
~~~

Or if this is the point deciding to end the session, it can call **ctx.close()**. Never both forward an already-handled error and handle it repeatedly across multiple handlers, causing duplicate logs and repeated Channel closes.

**Not all errors arrive solely via exceptionCaught**: a **write** error requires checking the **ChannelFuture** or promise; connect errors require checking the connect future; application-scheduled request timeouts have their own handling paths. **ChannelFuture.isSuccess()** on a write only confirms the outbound operation succeeded at Netty's layer, not that the peer processed the business result.

## 7. Organizing Handlers Safely: State, Threads, and ByteBuf

### 7.1. Per-Channel State and @Sharable

**ChannelInitializer** is used to assemble the pipeline for each new Channel. Stateful handlers such as byte-accumulating decoders, auth sessions, pending request maps, or per-connection counters should generally be instantiated **fresh for each Channel**:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast(new LineBasedFrameDecoder(4096))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new BusinessSessionHandler()); // Per-Channel state.
}
~~~

A handler shared across pipelines should only be annotated **@ChannelHandler.Sharable** if its code is safe when invoked concurrently by multiple Channels. For instance, a stateless logging handler with no mutable state can be shared; a handler holding a shared **StringBuilder** or **HashMap** without synchronization will break. Accumulating decoders like **ByteToMessageDecoder** carry internal state and **must not be shared across Channels**.

### 7.2. The EventLoop Is for Dispatching, Not Waiting

By default, I/O handler callbacks run on the Channel's assigned **EventLoop**. One EventLoop can serve many connections, so do not run **Thread.sleep()**, blocking SQL queries, synchronous HTTP calls, **Future.sync()/await()**, or long computations in callbacks.

When business processing can block, consider attaching a **DefaultEventExecutorGroup** to the offloaded handler, or using a bounded-work executor and dispatching results back. Example:

~~~java
// Create group for server lifetime and shut down on server stop;
// do not recreate a group per connection.
// DefaultEventExecutorGroup offloadGroup = new DefaultEventExecutorGroup(8);
// ch.pipeline().addLast(offloadGroup, "blockingBusiness", handler);
~~~

A handler attached to an `EventExecutorGroup` can run off the I/O EventLoop thread. Therefore, never assume every handler in the pipeline executes on the exact same thread; sharing data across handlers, callbacks, and executors requires thread-safety rules. Offloading does not handle overload by itself: queue limits and admission control remain necessary.

### 7.3. ByteBuf Has Ownership

Netty frequently uses **reference-counted ByteBuf** instances. A message passing through the pipeline does not grant permission to arbitrarily keep and reuse the buffer after the callback. There are three cases:

1. **Forward:** handler does not consume data, calls **ctx.fireChannelRead(msg)**, and hands ownership to the next handler; never release the same reference yourself.
2. **Consume:** handler receives and finishes processing the `ByteBuf`, does not forward or write it elsewhere, and must call **ReferenceCountUtil.release(msg)** when responsible for releasing. With **SimpleChannelInboundHandler<ByteBuf>**, by default it auto-releases the message after **channelRead0** completes.
3. **Retain for later / outbound:** if data must outlive a handler's auto-release, obtain an extra valid reference with **retain()** or **retainedDuplicate()** and ensure the receiving branch releases that reference.

Example of echoing raw bytes using an auto-releasing handler:

~~~java
new SimpleChannelInboundHandler<io.netty.buffer.ByteBuf>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, io.netty.buffer.ByteBuf msg) {
        // Handler's autoRelease will release msg after callback ends.
        // Outbound branch owns this retained extra reference.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }
};
~~~

**Do not** call **msg.release()** again here: releasing twice can cause Netty to throw **IllegalReferenceCountException**. Conversely, if a handler holds onto a buffer and never releases it, pooled/direct memory can leak. With **ByteToMessageDecoder**, obey the decoder API contract: Netty manages the input cumulation and releases buffers owned by the decoder; do not release the same buffer outside that contract.

## 8. How Pipelines Interact with Codecs, TLS, and Backpressure

### Codecs and Handler Order

**Inbound decoders** must run before business handlers expecting the decoded message type. **Outbound encoders** must sit on the outbound path from the write call site back toward Head. For TCP, always solve **framing** before processing a complete message.

A protocol using a 4-byte length prefix can use **LengthFieldBasedFrameDecoder** and a matching encoder. If the payload is JSON, JSON parsing should come after framing; never assume each **channelRead** callback contains exactly one JSON object.

### TLS with SslHandler

A TCP pipeline with TLS typically follows this structure:

~~~text
HEAD (socket)
  -> SslHandler
  -> FrameDecoder
  -> MessageDecoder
  -> MessageEncoder
  -> BusinessHandler
TAIL

Inbound: ciphertext -> SslHandler -> plaintext -> decoder -> business
Outbound: business -> MessageEncoder -> SslHandler -> ciphertext -> socket
~~~

In real implementations, place **MessageEncoder** before business so replies are encoded into bytes before reaching **SslHandler**. Remember to track **handshakeFuture**, handshake timeouts, certificate validation, and TLS errors. A Channel becoming active does not necessarily mean TLS has finished or the application protocol is ready.

### Backpressure and Writability

If the application produces data faster than the network/client consumes it, outbound queues can grow even though all write methods are asynchronous. Netty provides **WriteBufferWaterMark**, **Channel.isWritable()**, and **channelWritabilityChanged**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    // Adjust data production rate based on writable.
    // If toggling AUTO_READ, define a clear resume policy.
    ctx.fireChannelWritabilityChanged();
}
~~~

**isWritable() == false** signals that the channel is under pressure per Netty's outbound buffer management, not proof that the peer disconnected. Do not keep pushing unbounded data. The application must bound in-flight requests, buffered/queued work, and consider throttling **AUTO_READ** where appropriate; if pausing reads, ensure there is a way to re-enable them so the pipeline does not stall.

## 9. Modifying the Pipeline While a Channel Is Active

Netty allows adding, removing, and replacing handlers with **addFirst**, **addLast**, **addBefore**, **addAfter**, **remove**, and **replace**. This helps when transitioning from handshake to application protocol, swapping codecs after negotiation, or attaching handlers based on login state.

~~~java
ChannelPipeline p = ctx.pipeline();
p.addAfter("decode", "auth", new AuthHandler());
// Once a protocol phase completes:
p.remove("auth");
~~~

This snippet illustrates the API: **AuthHandler** must be implemented for the protocol and the name **decode** must exist. When modifying a pipeline, verify outbound/inbound positions, ordering of pending events, **handlerAdded/handlerRemoved** lifecycles, and buffers held by handlers. If code outside the EventLoop mutates the pipeline, Netty dispatches to the appropriate handler executor; do not write logic assuming a change takes effect instantaneously between two lines from an arbitrary thread.

**Do not mutate the pipeline just to hand off responsibility between handlers per request** when a simple state condition works, because unnecessary dynamic changes make event flow harder to reason about and test.

## 10. Testing with EmbeddedChannel

**EmbeddedChannel** runs a pipeline in memory, making it ideal for verifying inbound/outbound data paths, codecs, handler logic, and reference count management. The JUnit 5 example below uses the same pipeline structure as the echo server: a line may arrive across multiple TCP fragments, yet a reply is produced only when the decoder has a complete frame.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PipelineEchoTest {
    @Test
    void waitsForCompleteLineThenEncodesOutboundResponse() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    ctx.writeAndFlush("echo: " + line + "\n");
                }
            });

        try {
            // First fragment has no newline => incomplete frame.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertNull((Object) channel.readOutbound());

            // Business handler consumes String; leaves no inbound msg.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));

            ByteBuf reply = channel.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("echo: xin chao\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release(); // Test takes ownership of outbound ByteBuf.
            }
            assertNull((Object) channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Analysis:** **writeInbound** returns false because the final inbound message was consumed by the business handler instead of remaining in `EmbeddedChannel`'s inbound queue. The result appears in the **outbound** queue as a `ByteBuf` produced by **StringEncoder** traveling back toward Head. The test releases the read `ByteBuf`; **finishAndReleaseAll** cleans up remaining messages/tasks per `EmbeddedChannel`'s mechanism.

Additional useful test cases:

| Scenario | What to Check |
| --- | --- |
| Encoder omitted or misplaced | Wrong outbound data type or failed write; test should catch it |
| Sending oversized frame | Decoder rejects frame; pipeline handles exception/closes connection per policy |
| Handler uses `ctx.fireChannelRead` | Downstream inbound handler receives exactly one message |
| Handler attempts to keep `ByteBuf` past callback | Catch reference count errors or verify exact retain/release |
| One request processes slowly | Observe EventLoop latency and backpressure in integration tests |
| TLS or real socket errors | Integration tests outside `EmbeddedChannel` to verify handshake, timeouts, and connection lifecycle |

`EmbeddedChannel` does not simulate every property of real sockets or transport scheduling. It excels at testing **pipeline logic**, yet real TCP/UDP integration tests are still required to evaluate timeouts, TLS, kernel buffers, and slow-reading clients.

## 11. Common Design Mistakes

| Symptom | Possible Cause | How to Inspect/Fix |
| --- | --- | --- |
| Outbound type error when sending `String` | Encoder placed on the wrong side relative to **ctx.write** call site | Check handler order and test write path with `EmbeddedChannel` |
| Downstream handler receives no events | Preceding handler forgot **ctx.fireChannelRead** | Confirm whether it should consume or forward |
| Truncated or coalesced messages | Missing frame decoder for TCP byte stream | Design framing and cap frame size |
| **IllegalReferenceCountException** | Use-after-release or double release | Document `ByteBuf` ownership, check auto-release |
| Unexplained direct memory growth | Retained `ByteBuf` never released, unbounded queues | Check leak detector, queues, reference counts |
| Multiple connections slow down together | Handler blocking EventLoop | Move blocking work off loop and bound work |
| Per-connection handler state mixes across clients | Same stateful instance shared | Create handler per Channel or design `@Sharable` properly |
| Slow replies despite calling write | Missing flush, deep queues, or slow downstream | Check flush, `isWritable`, timers, outbound futures |
| Unrecorded exceptions | Only watching **exceptionCaught**, ignoring failed futures | Attach listeners to connect/write futures |
| TLS fails to decrypt properly | `SslHandler`/codecs ordered incorrectly | Verify inbound/outbound paths and `handshakeFuture` |

## 12. Applied Exercises

1. Trace the inbound/outbound paths for a pipeline with **SslHandler → LengthFieldBasedFrameDecoder → JSONDecoder → JSONEncoder → AuthHandler → BusinessHandler**. From **BusinessHandler**, which handlers does **ctx.writeAndFlush(response)** pass through, and in what order?
2. Keep all handlers from question 1 but place **JSONEncoder** after **BusinessHandler**. Explain precisely why **ctx.writeAndFlush** skips the encoder, and propose two fixes.
3. Open two connections to the echo server, each sending multiple lines split into small chunks. Explain why each Channel maintains independent decoder state without mixing bytes.
4. Write an inbound handler that counts messages and forwards with **fireChannelRead**. Then intentionally omit the forwarding call and observe the change in **EmbeddedChannel**.
5. Write a **ChannelDuplexHandler** collecting counts of read, write, and flush events. Compare callback counts with business message counts; explain why they can differ.
6. Add **WriteBufferWaterMark** and a handler observing **channelWritabilityChanged**. When a client reads slowly, define a policy to throttle sending and cap memory.
7. Use **EmbeddedChannel** to test a **ByteBuf** echo handler with **retainedDuplicate()**; verify that after reading and releasing the output, no retained references remain.

**Remember:** Each Channel has its own pipeline, and each context identifies a handler's position within that pipeline. **Inbound travels toward Tail, outbound travels toward Head**; thus handler order and choosing **ctx** versus **channel** determine which decoders, encoders, TLS, and business layers data actually passes through. Good pipeline design requires clear `ByteBuf` ownership, short callbacks, error handling via futures, and testing both event directions.
