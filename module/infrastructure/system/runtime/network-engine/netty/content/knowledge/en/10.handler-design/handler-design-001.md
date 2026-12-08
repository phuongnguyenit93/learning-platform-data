# ChannelInboundHandlerAdapter and ChannelDuplexHandler

In Netty, a **handler** is the application point that receives and forwards events of a `Channel`. Two classes commonly encountered when designing handlers are `ChannelInboundHandlerAdapter` and `ChannelDuplexHandler`. They share the role of receiving **inbound** events, but `ChannelDuplexHandler` also participates in the **outbound** path such as `write`, `flush`, `read`, or `close`. Choosing the wrong handler type or forgetting to forward events can cause the pipeline to stop reading, responses not to be sent, promises never to complete, or `ByteBuf` instances to leak.

This lesson belongs to the **Handler Design** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. Its goal is to build asynchronous clients/servers with Netty, understand `EventLoop`, `Channel`, and handler/codec pipelines for TCP/UDP, and manage `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing **without blocking the EventLoop**. This lesson focuses on the contract of the two adapters, how to choose between them, and how to use them safely in practice.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain the difference between an **inbound-only handler** and a **duplex handler**.
2. Identify the callbacks `channelActive`, `channelRead`, `channelReadComplete`, `channelWritabilityChanged`, `write`, `flush`, and `close`.
3. Trace event directions **inbound HEAD → TAIL** and **outbound TAIL → HEAD** accurately, and understand the difference between `ctx.writeAndFlush()` and `channel.writeAndFlush()`.
4. Design handlers that observe data while still forwarding properly; know when to use `fireChannelRead`, `ctx.write`, `ctx.flush`, and `promise`.
5. Determine which side owns a `ByteBuf` when consuming, forwarding, copying, or resending a buffer.
6. Choose a dedicated handler instance per connection; only use `@Sharable` when truly thread-safe and without mixing state across Channels.
7. Write a TCP line echo example with **inbound audit** and **duplex wire metrics**, tested with `EmbeddedChannel`.
8. Avoid blocking worker EventLoops and coordinate properly with backpressure, TLS, and UDP transport.

**Prerequisites:** Basic Java, TCP as a byte stream, `ChannelPipeline`, `ChannelInitializer`, `ChannelHandlerContext`, and `EventLoopGroup`. Examples use the Netty 4.x API.

## 2. A Pipeline Has Two Event Directions

Before choosing a superclass for a handler, you must understand **which direction** an event travels.

~~~mermaid
flowchart LR
    OS["TCP Socket"] --> Head["HEAD"]
    Head --> Wire["Duplex wire metrics"]
    Wire --> Frame["Frame decoder"]
    Frame --> Decode["String decoder"]
    Decode --> Audit["Inbound audit"]
    Audit --> Business["Business handler"]
    Business --> Tail["TAIL"]
~~~

The **inbound** path travels from HEAD to TAIL through handlers that process inbound events. The **outbound** path starts at the point where the event is emitted (usually TAIL when called from `Channel`, or a specific `ChannelHandlerContext`) and travels backward toward HEAD through handlers that process outbound events.

~~~mermaid
flowchart RL
    Business["Business handler<br/>ctx.writeAndFlush(String)"] --> Encoder["StringEncoder<br/>String → ByteBuf"]
    Encoder --> Duplex["Duplex wire metrics<br/>write(ByteBuf), flush()"]
    Duplex --> Head["HEAD / socket"]
~~~

Note: both diagrams describe **roles and event paths**, not that each box is a separate thread. Unless a separate executor is attached, callbacks of handlers on the same Channel typically run on that Channel's `EventLoop`.

### 2.1. Inbound, Outbound, and Heterogeneous Data Flows

| Concept | Example | What must not be inferred |
| --- | --- | --- |
| **Inbound event** | `channelRead(ctx, ByteBuf)` | A single read always contains a complete TCP request |
| **Outbound event** | `write(ctx, msg, promise)` | A successful write future means the client has processed the business operation |
| **Message in pipeline** | `ByteBuf`, `String`, `DatagramPacket`, request object | All handlers see the exact same message type |
| **Executor/thread** | `EventLoop`, `DefaultEventExecutorGroup` | Each handler has its own thread |

Callbacks are governed by the handler's position and the data type emitted by the preceding handler. A handler placed after `LineBasedFrameDecoder` may receive only complete frames, whereas a handler before the decoder sees raw byte chunks read by the transport.

## 3. Comparing ChannelInboundHandlerAdapter and ChannelDuplexHandler

Both classes belong to `io.netty.channel`. By design, `ChannelDuplexHandler` extends `ChannelInboundHandlerAdapter` and adds `ChannelOutboundHandler` handling capabilities.

| Criterion | `ChannelInboundHandlerAdapter` | `ChannelDuplexHandler` |
| --- | --- | --- |
| Receives inbound events | **Yes** | **Yes** |
| Overrides `channelRead`, `channelActive`, `channelReadComplete` | **Yes** | **Yes** |
| Overrides `channelWritabilityChanged` | **Yes** (this is an inbound event) | **Yes** |
| Overrides `exceptionCaught` | **Yes** | **Yes** |
| Overrides `write(ctx, msg, promise)` | **No** directly from this class | **Yes** |
| Overrides `flush(ctx)` | **No** | **Yes** |
| Overrides `read(ctx)`, `close(ctx, promise)` | **No** | **Yes** |
| Default event forwarding | Default adapter methods forward | Default inbound/outbound methods forward |
| Suitable scenarios | Inbound audit/validation, frame counting, lifecycle, idle checks | Observing both reads/writes, wire metrics, flush coordination, bidirectional I/O policy |
| Automatic reference-counting management for `channelRead`? | **No** | **No** |
| Inherently safe to share across all Channels? | **No** | **No** |

**An often overlooked detail:** To monitor `Channel.isWritable()` via `channelWritabilityChanged`, you do **not** need `ChannelDuplexHandler`, because the writability change event is an inbound event. Only choose duplex when you genuinely need to intercept or observe outbound operations such as `write` and `flush`.

### 3.1. When to Use Which Class?

Choose `ChannelInboundHandlerAdapter` when the handler only needs to:

- Track connection lifecycle: `channelActive`, `channelInactive`, `userEventTriggered`.
- Inspect/count inbound data and forward valid messages.
- Handle inbound exceptions, timeouts, or writability changes.
- Reject an invalid inbound message and **actively** reply or close the connection.

Choose `ChannelDuplexHandler` when you need to:

- Measure both bytes **read** and bytes **passed into the outbound pipeline**.
- Record per-Channel `flush`/`write` counts.
- Enforce outbound policies such as auditing, restricting sent data types, or coordinating read/flush.
- Monitor/adjust outbound lifecycle, such as `disconnect` or `close`, with clear permissions and policies.

**Do not choose duplex just because it feels "more powerful".** A broader interception scope also increases the risk of forgetting `ctx.write(...)`, `ctx.flush()`, or failing to complete a `ChannelPromise`.

## 4. Callback Table and Forwarding

| Event | Direction | Callback when overridden | Standard forwarding |
| --- | --- | --- | --- |
| Channel registered | Inbound | `channelRegistered(ctx)` | `ctx.fireChannelRegistered()` |
| Channel active | Inbound | `channelActive(ctx)` | `ctx.fireChannelActive()` |
| Message read | Inbound | `channelRead(ctx, msg)` | `ctx.fireChannelRead(msg)` |
| End of a read batch | Inbound | `channelReadComplete(ctx)` | `ctx.fireChannelReadComplete()` |
| Writable state changed | Inbound | `channelWritabilityChanged(ctx)` | `ctx.fireChannelWritabilityChanged()` |
| User event, idle, protocol event | Inbound | `userEventTriggered(ctx, event)` | `ctx.fireUserEventTriggered(event)` |
| Exception propagated | Inbound | `exceptionCaught(ctx, cause)` | `ctx.fireExceptionCaught(cause)` or handle/close |
| Request more reads | Outbound | `read(ctx)` | `ctx.read()` |
| Write message | Outbound | `write(ctx, msg, promise)` | `ctx.write(msg, promise)` |
| Flush pending writes | Outbound | `flush(ctx)` | `ctx.flush()` |
| Request Channel close | Outbound | `close(ctx, promise)` | `ctx.close(promise)` |

`ChannelDuplexHandler` also provides outbound callbacks such as `bind`, `connect`, `disconnect`, and `deregister`. Each callback has its own contract; use **the corresponding `ctx` method** and pass the exact arguments and promise.

You can call `super.channelRead(...)` or `super.write(...)` when not altering behavior, because the default adapter implementation forwards. However, when overriding to intercept, log, or modify messages, explicitly write the forward/consume action so reviewers can clearly see ownership.

### 4.1. Frequently Misunderstood Callback Pairs

- `channelRead` does **not** mean "a complete request has arrived." With TCP, a raw handler can receive half a frame. `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` should sit before business handlers.
- `channelReadComplete` only indicates that **an I/O read batch** has finished. It is not TCP EOF, not the end of a response, and not a "client finished business operation" event.
- `channelWritabilityChanged` notifies that the Channel's writable status has changed, usually due to outbound buffer watermarks. It does not confirm that a message has been read by the peer.
- `write` and `flush` are two distinct outbound events: calling `write` does not automatically request a flush, whereas `writeAndFlush` requests both.

## 5. ChannelInboundHandlerAdapter Pattern: Safe Inbound Auditing

An inbound audit handler should **read the needed metadata** and then forward the message without corrupting the reader index or releasing a forwarded buffer itself.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundAuditHandler extends ChannelInboundHandlerAdapter {
    // State belongs to a single Channel; create a new instance in initChannel().
    private long messages;
    private long readCycles;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Keep logging minimal; heavy synchronous logging blocks the EventLoop.
        System.out.println("active: " + ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages++;
        // Audit does not consume the message and does not mutate its content.
        ctx.fireChannelRead(msg); // Transfer ownership to the next handler.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        readCycles++;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.printf("inactive %s, messages=%d, readCycles=%d%n",
            ctx.channel().id().asShortText(), messages, readCycles);
        ctx.fireChannelInactive();
    }
}
~~~

This example uses `System.out` for readability, **not as a production logging pattern**. Synchronous console output can stall the EventLoop; use sampled logging, avoid logging sensitive payloads, and measure observability overhead.

**Key point:** If you place the audit **before the decoder**, `messages` counts raw `ByteBuf` chunks; if placed **after the decoder**, it may count `String` or request objects. When naming metrics, label them accurately as "`rawChunks`", "`frames`", or "`requests`" instead of calling everything "packets".

### 5.1. Inspecting a ByteBuf Without Changing the Reader Index

If you only need the number of readable bytes:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        ByteBuf buf = (ByteBuf) msg;
        int readable = buf.readableBytes(); // Does not change readerIndex.
        recordInboundBytes(readable);       // Must be very fast, non-blocking.
    }
    ctx.fireChannelRead(msg);
}
~~~

`recordInboundBytes` is an application-implemented metric function. Do not call `buf.readBytes(...)` just to "peek at the content" if you do not want downstream decoders to see an altered `readerIndex`. If a snapshot is needed, use non-mutating accessors with proper bounds and security policies.

## 6. ChannelDuplexHandler Pattern: Measuring Inbound and Outbound

A duplex handler can observe both incoming `ByteBuf`s and outgoing `ByteBuf`s, **if placed at the right position**. In the example below, the handler is placed near HEAD, before `LineBasedFrameDecoder` and `StringEncoder`. Because inbound flows from HEAD to TAIL and outbound flows in reverse, that position allows measuring bytes in the pipeline before/after codecs.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WireMetricsHandler extends ChannelDuplexHandler {
    private long inboundBytes;
    private long outboundBytes;
    private long inboundEvents;
    private long outboundWrites;
    private long flushEvents;
    private long readCompleteEvents;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        inboundEvents++;
        if (msg instanceof ByteBuf) {
            inboundBytes += ((ByteBuf) msg).readableBytes();
        }
        ctx.fireChannelRead(msg); // Do not release a forwarded message.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx)
            throws Exception {
        readCompleteEvents++;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        outboundWrites++;
        if (msg instanceof ByteBuf) {
            outboundBytes += ((ByteBuf) msg).readableBytes();
        }

        // Preserve both the message and the caller-provided promise.
        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        flushEvents++;
        ctx.flush(); // Do not swallow flush, otherwise writes may be held back.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        System.out.printf(
            "channel=%s in=%dB out=%dB inEvents=%d writes=%d "
                + "flushes=%d readComplete=%d%n",
            ctx.channel().id().asShortText(),
            inboundBytes, outboundBytes, inboundEvents, outboundWrites,
            flushEvents, readCompleteEvents
        );
        ctx.fireChannelInactive();
    }
}
~~~

Measurement caveats to note:

- `inboundBytes` measures **the `ByteBuf` passing through this position**; if an upstream transport/handler decrypts or transforms it, it is no longer literal wire bytes.
- `outboundBytes` is the number of bytes *requested to be written through this handler*, **not** the bytes confirmed sent by the OS or received by the client.
- `outboundWrites` differs from `flushEvents`. Multiple `write` calls can be batched into a single `flush`; a single `writeAndFlush` triggers both events.
- `readCompleteEvents` is not the TCP request count. A single read cycle may produce zero business messages or multiple messages.
- If `SslHandler` is present, the metrics handler's position determines whether you are measuring **plaintext** or **ciphertext**.
- `long` counters can overflow on very long-lived Channels; real observability systems should choose appropriate metric types and aggregation semantics.

### 6.1. Why Does write Require a ChannelPromise?

In `ChannelDuplexHandler.write(ctx, msg, promise)`, `promise` represents the ability to signal **completion or failure** of the asynchronous write operation. If you only log and skip calling `ctx.write(msg, promise)`, the promise may **never complete** and a reference-counted message may leak.

Correct pattern when no transformation is needed:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
}
~~~

**Incorrect** pattern:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    // Wrong: drops the message without releasing it or completing the promise.
    return;
}
~~~

If a handler actively **rejects** an outbound message (for example, protocol violation), it must complete the blocked path:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (!isAllowedOutbound(msg)) {
        ReferenceCountUtil.release(msg); // The rejecting side still owns msg.
        promise.tryFailure(
            new IllegalArgumentException("Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`isAllowedOutbound` is an application-defined policy function. You must import `io.netty.util.ReferenceCountUtil`. In production, do not expose sensitive data in error messages or silently block writes without signaling failure; if modifying a message, manage ownership of **both the original message and the replacement message**.

**Important:** A successful `write` in Netty **does not mean the remote application has processed the business logic**. If the system requires that guarantee, the protocol must include application-level ACKs/responses and correlation IDs.

### 6.2. Why Must flush Also Be Forwarded?

`write` usually only pushes a message into the outbound path, while `flush` pushes pending writes out. A duplex handler that overrides `flush(...)` without calling `ctx.flush()` can make connections look as though **requests were processed yet the client never receives a response**.

~~~java
@Override
public void flush(ChannelHandlerContext ctx) {
    recordFlushEvent(); // Lightweight metric, non-blocking.
    ctx.flush();
}
~~~

Coalescing multiple `write` calls followed by a single flush can be efficient for some workloads, but there must be a guaranteed flush point. `channelReadComplete` is a common place to flush responses produced during a read batch; responses from async callbacks that complete **after readComplete** require their own flush. Do not use busy loops or `Thread.sleep()` to wait for socket writability.

## 7. Complete Example: TCP Echo with Both Handler Types

The server example below creates a dedicated pipeline for each TCP connection:

~~~text
HEAD
  -> WireMetricsHandler         [ChannelDuplexHandler]
  -> LineBasedFrameDecoder      [inbound]
  -> StringDecoder              [inbound]
  -> StringEncoder              [outbound]
  -> InboundAuditHandler        [ChannelInboundHandlerAdapter]
  -> EchoHandler                [SimpleChannelInboundHandler<String>]
TAIL
~~~

**Inbound path:** TCP bytes → `WireMetricsHandler.channelRead(ByteBuf)` → frame decoder → String decoder → audit → business handler.

**Outbound path from EchoHandler:** `ctx.writeAndFlush(String)` → `StringEncoder` → `WireMetricsHandler.write(ByteBuf)` and `flush()` → socket.

### 7.1. Java Server

To make this snippet self-contained independently of the individual handler snippets shown earlier, the class below includes concise versions of both handlers and the business handler.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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

public final class InboundDuplexEchoServer {

    static final class WireMeter extends ChannelDuplexHandler {
        long bytesRead;
        long bytesWritten;
        int writes;
        int flushes;
        int readCompletes;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                bytesRead += ((ByteBuf) msg).readableBytes();
            }
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            readCompletes++;
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                Object msg, ChannelPromise promise) {
            writes++;
            if (msg instanceof ByteBuf) {
                bytesWritten += ((ByteBuf) msg).readableBytes();
            }
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            flushes++;
            ctx.flush();
        }
    }

    static final class InboundAudit extends ChannelInboundHandlerAdapter {
        int decodedMessages;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Placed after StringDecoder: msg is typically a complete String.
            decodedMessages++;
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.printf("channel=%s messages=%d%n",
                ctx.channel().id().asShortText(), decodedMessages);
            ctx.fireChannelInactive();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo only. Production needs error classification/safe logging.
            cause.printStackTrace();
            ctx.close();
        }
    }

    static void installHandlers(Channel ch) {
        ch.pipeline()
            .addLast("wireMeter", new WireMeter())
            .addLast("frame", new LineBasedFrameDecoder(1024))
            .addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("audit", new InboundAudit())
            .addLast("business", new EchoHandler());
    }

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installHandlers(ch);
                    }
                });

            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Echo server on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Testing and Interpreting State

Run in a Java project with a compatible Netty 4.x dependency. Use a line-based TCP client or netcat if available in your environment:

~~~text
nc 127.0.0.1 9000
HELLO
echo:HELLO
WORLD
echo:WORLD
~~~

This is an **illustrative** CLI session, not directly tested output here. When the client sends `HELLO\n`, `LineBasedFrameDecoder` emits one frame and `StringDecoder` converts it to the String `HELLO`; audit counts one message. `EchoHandler` writes the String `echo:HELLO\n`; `StringEncoder` creates a ByteBuf and then `WireMeter` sees the outbound bytes.

If the client sends `HE` and later sends `LLO\n`, `WireMeter` may record **multiple ByteBuf reads** while `InboundAudit` receives only one complete String. If the client sends two lines in the same read, audit may receive two Strings. **Raw read count does not equal TCP request count.**

## 8. ctx.write vs. channel.write: Handlers Can Be Bypassed

Suppose the pipeline order is:

~~~text
HEAD -> WireMeter -> StringEncoder -> Business -> OutboundAudit -> TAIL
~~~

When the Business handler calls:

~~~java
ctx.writeAndFlush("HELLO\n");
~~~

The outbound event starts **at Business's context** and travels toward HEAD. `OutboundAudit` sits after Business toward TAIL, so it is **not invoked** along this path.

If called externally via:

~~~java
channel.writeAndFlush("HELLO\n");
~~~

Outbound starts from **TAIL**, so it can pass through `OutboundAudit` before reaching `StringEncoder` and `WireMeter`.

Practical consequence: if you need to audit all outbound writes, enforce quotas, or require an encoding step, do not place the handler where important callsites can bypass it. Inspect **where writes originate** when reviewing a pipeline, not just the `addLast(...)` order.

## 9. ByteBuf and Reference Counting

`ChannelInboundHandlerAdapter` and `ChannelDuplexHandler` **do not automatically release** messages in `channelRead`. A reference-counted `ByteBuf` or `DatagramPacket` requires explicit ownership.

| Handling approach | Responsibility |
| --- | --- |
| Observe and forward via `ctx.fireChannelRead(msg)` | Transfer ownership to the next handler; **do not release** the handed-off message |
| Consume message in adapter without forwarding | Release the reference properly on both success and error paths |
| Echo `ByteBuf` in `SimpleChannelInboundHandler<ByteBuf>` | Usually requires `retain()` before passing the buffer outbound because the handler auto-releases inbound by default |
| Block outbound write in duplex handler | If not forwarding, release the held message and complete/fail the promise |
| Transform outbound `ByteBuf` | Manage both input and output buffers according to the ownership contract, including on exceptions |
| Pass `ByteBuf` to an async task | Bounded copy or `retain`/`release` with clear shutdown/cancellation handling |

### 9.1. Two Dangerous Mistakes

First mistake: forwarding and then releasing the same reference:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: ownership already transferred.
}
~~~

Second mistake: taking the buffer from `SimpleChannelInboundHandler<ByteBuf>` and passing it to `ctx.writeAndFlush(msg)` without retaining; the handler releases the inbound buffer by default after `channelRead0`, causing outbound to use an already-released object.

Correct echo pattern when the callback auto-releases:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

A new ownership count created by `retain()` is handed to the outbound pipeline. If the write is intercepted by a custom outbound handler, the intercepting handler must release the message according to ownership; it must not simply return and leave the promise hanging.

### 9.2. Do Not Hold a ByteBuf Past the Callback Lifetime

When a handler sends a `ByteBuf` to another thread, returning from the callback does not keep the buffer alive. If a handler auto-releases, a task reusing `msg` later risks accessing freed memory. For small, frame-bounded payloads, copying bytes into a new array before offloading is often easier to reason about. For large payloads, consider retaining a reference and establishing a release protocol across all completion, timeout, cancellation, and Channel close paths.

## 10. Stateful Handlers, @Sharable, and Serialization

A `ChannelPipeline` belongs to **each Channel**. A `ChannelHandler` instance can be attached to multiple pipelines **only if it is genuinely designed to be shared safely**.

| Case | Recommended action |
| --- | --- |
| Handler stores `messagesSeen`, `inboundBytes`, or session state in fields | **Create a dedicated instance per Channel** in `ChannelInitializer` |
| Handler holds no per-Channel state and is safe for concurrent calls | Can use `@ChannelHandler.Sharable` if it satisfies the contract |
| Handler uses a shared state object across multiple Channels | Isolate state per Channel or synchronize/design for concurrency properly |
| Handler has a dedicated `EventExecutorGroup` | Review state ownership and callback ordering per executor |
| Decoder has cumulation or protocol session state | Typically do not share an instance across Channels |

Do **not** mark `WireMetricsHandler` in the example as `@Sharable`, because its counters live in instance fields. Sharing an instance without per-Channel state design will mix metrics across connections, and callbacks may execute concurrently from multiple EventLoops.

Netty typically assigns a Channel to one EventLoop; I/O callbacks for that Channel are dispatched sequentially in that context when no special executor is attached. However, **this does not mean a handler shared across multiple Channels will never be invoked concurrently**: different Channels can belong to different EventLoops.

## 11. ChannelWritabilityChanged and Backpressure

An **inbound-only** handler can still receive `channelWritabilityChanged`:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Example: signal an external producer to pause/resume.
    onWritableChanged(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`onWritableChanged` is application logic and should be brief and non-blocking. `Channel.isWritable()` reflects outbound queue state and `WriteBufferWaterMark`. This status **does not replace** application queue limits, nor does it guarantee the client has finished receiving.

A practical backpressure policy requires:

1. Bounding in-flight requests and producer/outbound queues.
2. When a Channel becomes unwritable, pausing or throttling response generation.
3. When it becomes writable again, resuming in a bounded manner to avoid overload bursts.
4. If pausing inbound reads via `AUTO_READ=false`, having a condition to re-enable via `read()`/config; avoid stalling on incomplete TCP frames.
5. Never using busy loops or `Thread.sleep()` inside an EventLoop to wait.

### 11.1. A Duplex Handler Can Intercept read, With Care

`ChannelDuplexHandler` lets you override `read(ctx)`. This is an **outbound event requesting a read**, not the data-receiving callback `channelRead(ctx, msg)`.

~~~java
@Override
public void read(ChannelHandlerContext ctx) {
    // Can observe or apply a read policy.
    ctx.read(); // Pass-through pattern: still forwards read request to transport.
}
~~~

If you suppress `ctx.read()` without a clear resume mechanism, the Channel may stop reading as expected. This is especially sensitive under manual read configuration. To throttle inbound traffic, using `AUTO_READ` with an explicit policy and tests is generally preferable to arbitrarily swallowing `read` without state control.

## 12. How TLS and UDP Change What Handlers See

### 12.1. TLS

When TCP uses TLS, `SslHandler` sits near HEAD to decrypt inbound ciphertext and encrypt outbound plaintext:

~~~text
Inbound:
socket -> SslHandler -> (ByteBuf plaintext) -> FrameDecoder
       -> MessageDecoder -> Business

Outbound:
Business -> Encoder -> FrameEncoder -> SslHandler -> socket
~~~

If `WireMetricsHandler` is placed **before `SslHandler`** along inbound HEAD → TAIL, it observes ciphertext bytes on inbound; outbound traffic from business flows toward HEAD through `SslHandler` before reaching the metrics handler to measure ciphertext bytes. If placed **after `SslHandler`** and before application codecs, it observes plaintext bytes corresponding to that position.

TCP `channelActive` does not mean the TLS handshake has completed; use `SslHandler.handshakeFuture()` or the appropriate event. Audit/metrics handlers must also never log keys, tokens, or secret content.

### 12.2. UDP

`NioDatagramChannel` can emit `DatagramPacket`, rather than raw TCP `ByteBuf`s. `DatagramPacket` holds `content()` and sender/recipient, and is a reference-counted holder.

A duplex metrics handler that only checks `msg instanceof ByteBuf` **will miss `DatagramPacket` payload bytes**. For UDP, check `msg instanceof DatagramPacket` and read `packet.content().readableBytes()`, without releasing when forwarding the packet. Do not mechanically copy "TCP stream framing" rules to UDP, because each datagram already has its own boundary.

## 13. Testing with EmbeddedChannel

`EmbeddedChannel` creates a simulated pipeline without opening real sockets, making it ideal for verifying `ChannelInboundHandlerAdapter` and `ChannelDuplexHandler`. We verify:

- TCP data split across two `writeInbound` calls yields only a single complete `String` at the business handler.
- Inbound audit observes exactly one message after framing.
- Duplex handler records raw inbound bytes and outbound bytes after `StringEncoder`.
- `write/flush` are forwarded properly so outbound produces a valid `ByteBuf`.
- ByteBufs read by the test must be released.
- Two Channels have separate handler instances and independent state.

### 13.1. JUnit 5 Test Against the Server Pipeline

Assume `InboundDuplexEchoServer` from section 7 is in the same package as the test and `installHandlers(Channel)` is accessible. Use package-private fields as in the example to inspect counters.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class HandlerDesignTest {
    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                InboundDuplexEchoServer.installHandlers(ch);
            }
        });
    }

    private static ByteBuf bytes(String data) {
        return Unpooled.copiedBuffer(
            data, StandardCharsets.UTF_8);
    }

    @Test
    void duplexSeesWireBytesAuditSeesDecodedMessage() {
        EmbeddedChannel ch = newChannel();
        try {
            InboundDuplexEchoServer.WireMeter meter =
                ch.pipeline().get(InboundDuplexEchoServer.WireMeter.class);
            InboundDuplexEchoServer.InboundAudit audit =
                ch.pipeline().get(InboundDuplexEchoServer.InboundAudit.class);

            assertNotNull(meter);
            assertNotNull(audit);

            assertFalse(ch.writeInbound(bytes("HE")));
            assertEquals(2L, meter.bytesRead);
            assertEquals(0, audit.decodedMessages);
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(bytes("LLO\n")));
            assertEquals(6L, meter.bytesRead);
            assertEquals(1, audit.decodedMessages);

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo:HELLO\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }

            assertEquals(11L, meter.bytesWritten);
            assertEquals(1, meter.writes);
            assertTrue(meter.flushes >= 1);
            assertEquals(2, meter.readCompletes);
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void perChannelCountersAreIndependent() {
        EmbeddedChannel a = newChannel();
        EmbeddedChannel b = newChannel();

        try {
            assertFalse(a.writeInbound(bytes("A\n")));
            assertFalse(b.writeInbound(bytes("BC\n")));

            InboundDuplexEchoServer.WireMeter aMeter =
                a.pipeline().get(InboundDuplexEchoServer.WireMeter.class);
            InboundDuplexEchoServer.WireMeter bMeter =
                b.pipeline().get(InboundDuplexEchoServer.WireMeter.class);

            assertNotSame(aMeter, bMeter);
            assertEquals(2L, aMeter.bytesRead);
            assertEquals(3L, bMeter.bytesRead);

            ByteBuf aResponse = a.readOutbound();
            ByteBuf bResponse = b.readOutbound();
            assertNotNull(aResponse);
            assertNotNull(bResponse);
            try {
                assertEquals("echo:A\n",
                    aResponse.toString(StandardCharsets.UTF_8));
                assertEquals("echo:BC\n",
                    bResponse.toString(StandardCharsets.UTF_8));
            } finally {
                aResponse.release();
                bResponse.release();
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Why does `writeInbound` return `false` in these tests?** Because inbound messages are consumed by the business handler; they no longer sit in the EmbeddedChannel's inbound queue. A `false` result does **not** mean no outbound data was produced. You must call `readOutbound()` separately to verify responses.

**Distinguishing from a real transport:** `EmbeddedChannel` tests propagation, framing, outbound encoding, and ownership, but it does not prove how boss/worker threads are assigned, how the kernel splits TCP bytes, or what throughput a real socket achieves. Those require integration/performance tests with real sockets and workloads.

### 13.2. Testing to Catch Forgotten ctx.write or ctx.flush

Intentionally modify `WireMeter.write(...)` to increment counters **without** calling `ctx.write(msg, promise)`. Expect the `readOutbound()` assertion to fail because no response is emitted, and the message/promise may be stranded. Restore `ctx.write` and then intentionally omit `ctx.flush()` in `flush(...)`, observing that the response is not flushed out on time.

Do not leave those two intentional defects in the code after experimenting; add regression tests to ensure handlers always forward outbound events or **actively** handle promises and ownership when rejecting.

## 14. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Audit handler receives no messages | Wrong direction/position or upstream handler did not call `fireChannelRead` | Check inbound traversal and forwarding |
| Business handler receives incomplete requests | Receiving raw TCP `ByteBuf` directly without framing | Place a frame decoder before the business handler |
| `writeAndFlush` called but no response arrives | Duplex `write` or `flush` overridden and swallowing the event | Call `ctx.write(msg,promise)` and `ctx.flush()` |
| Write future never completes | Handler intercepts write without completing/failing the promise | Forward the promise properly or fail it explicitly |
| `IllegalReferenceCountException` | Forwarding and releasing, or using `ByteBuf` after auto-release | Control ownership, retain/release carefully |
| Measured outbound bytes always 0 | Duplex placed before/after encoder contrary to expectations or `msg` is not a `ByteBuf` | Check message types, outbound order, and placement |
| Metrics mixed across clients | One stateful handler instance attached to multiple Channels | Create per-Channel instances or safe per-Channel state |
| Other clients slow down during audit | Synchronous logging/blocking I/O inside EventLoop callbacks | Bound logging, use non-blocking metrics, offload when needed |
| Reordering handlers stops callbacks from arriving | `ctx.write`/`fireChannelRead` position causes handler to be bypassed | Trace event paths from HEAD/TAIL or specific `ctx` |
| UDP metrics miss payload | Counting only `ByteBuf`, forgetting `DatagramPacket.content()` | Handle each message type explicitly |
| Disabling auto-read causes stall | Duplex overrides `read` without forwarding/resuming | Define clear `read()`/backpressure policy |
| Write succeeded but peer says request was not processed | Confusing transport completion with business ACK | Add application ACKs, deadlines, and correlation IDs |

## 15. Practice Exercises

**Exercise A — Choose the superclass.** A handler only needs to count inbound requests and log `channelInactive`. Which class do you choose? If a requirement is added to measure `write` and `flush` counts, how does the choice change? Why does merely observing `channelWritabilityChanged` not require switching to Duplex?

**Exercise B — Trace both directions.** Given pipeline `WireMeter → FrameDecoder → StringDecoder → StringEncoder → Audit → Business`, write down the message type at each step for inbound and outbound events. Identify which handlers are bypassed in each direction.

**Exercise C — The context trap.** Add an outbound audit handler **after** business. Call `ctx.writeAndFlush` inside business and compare it with `channel.writeAndFlush` from outside. Does audit observe all writes? Adjust handler ordering so it is never bypassed.

**Exercise D — Promise practice.** Create a duplex handler that rejects outbound messages of an invalid type. Implement the rejection branch so any reference-counted message is released, the `ChannelPromise` fails, and callers do not hang indefinitely. Write an `EmbeddedChannel` test verifying the future fails.

**Exercise E — Per-Channel state.** Write a duplex handler that tracks inbound/outbound byte counts per connection; open two `EmbeddedChannel` instances, send payloads of different sizes, and prove the counters remain isolated.

**Exercise F — Backpressure.** Add `channelWritabilityChanged` to an inbound handler. Design a bounded producer queue that pauses/resumes; determine when to call `read()` under manual read mode and when to reject requests instead of enqueueing more.

**Exercise G — TLS and UDP.** Redraw the metrics handler placement when `SslHandler` is present. To measure plaintext bytes, on which side of TLS should metrics be placed? For UDP, which message type replaces `ByteBuf`, and where do you extract the payload?

## 16. Handler Review Checklist

- [ ] Chose `ChannelInboundHandlerAdapter` if only inbound is needed, `ChannelDuplexHandler` when outbound is required.
- [ ] Know which direction every overridden event callback receives and forwards.
- [ ] If not consuming a message, `ctx.fireChannelRead(msg)` is called properly without double-releasing.
- [ ] If overriding `channelReadComplete`, `channelWritabilityChanged`, or lifecycle events, forwarded as required.
- [ ] Duplex `write` forwards the exact `ChannelPromise` or fails it when blocking; never leaks messages.
- [ ] Duplex `flush` forwards properly; messages are flushed at the right time.
- [ ] Do not assume `ChannelFuture` write success equals an application ACK.
- [ ] `ByteBuf`/`DatagramPacket` ownership is clear, including across async executors.
- [ ] Do not share handlers with mutable per-Channel fields; use `@Sharable` only when genuinely safe.
- [ ] No synchronous DB/HTTP/logging or `Thread.sleep` on the EventLoop.
- [ ] Framing is present before business handlers on TCP streams.
- [ ] Metrics and audit account for their position relative to codecs and `SslHandler`.
- [ ] Backpressure, bounded queues, and pause/resume policies are clearly defined.
- [ ] `EmbeddedChannel` tests cover propagation, byte counts, outbound output, and cleanup.
- [ ] Integration tests exist when TLS, UDP, or EventLoop distribution across Channels must be verified.

## 17. References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — Channel, pipeline, handler, and EventLoop.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — inbound callbacks and default forwarding.
- [`ChannelDuplexHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — inbound and outbound callbacks in one handler.
- [`ChannelOutboundHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandler.html) — write, flush, read, connect, close, and promises.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — propagation from the current context.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — inbound/outbound directions and handler order.
- [`ChannelPromise` API](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html) — completion contract for outbound I/O.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit testing handlers and pipelines.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — managing `ByteBuf`/reference counting.

*Scope note:* This lesson and its examples use the Netty 4.x API family. Event counts, batching, thread scheduling, and writability semantics may vary by version, transport, or configuration. The tests illustrate logic and should be run within your project's test suite; thorough Content QA belongs to the next step of the workflow.
