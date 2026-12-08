# ChannelInboundHandler and ChannelOutboundHandler

> **Chapter:** Pipeline  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients/servers with Netty using EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

In Netty, `ChannelPipeline` is the processing chain attached to a `Channel`. Data read from the socket flows **into** the pipeline; operations that send data or control the socket flow **out** of the pipeline. The two core interfaces representing these two directions are **`ChannelInboundHandler`** and **`ChannelOutboundHandler`**.

Properly distinguishing them does more than tell you where to place a decoder or encoder. It also determines **which handler gets invoked, when an event needs forwarding, who owns a `ByteBuf`, how write and flush differ**, why certain callbacks stall the EventLoop, and how to test these scenarios without opening network connections.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the difference between **inbound** events and **outbound** operations, along with their traversal directions in `ChannelPipeline`.
2. Identify the main callbacks of `ChannelInboundHandler`: `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelWritabilityChanged`, `userEventTriggered`, and `channelInactive`.
3. Identify the operations of `ChannelOutboundHandler`: `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write`, and `flush`.
4. Distinguish `ChannelInboundHandlerAdapter`, `ChannelOutboundHandlerAdapter`, `ChannelDuplexHandler`, and `SimpleChannelInboundHandler<I>`.
5. Use `ChannelHandlerContext` to forward events properly, and understand the difference between `ctx.writeAndFlush(...)` and `channel.writeAndFlush(...)`.
6. Safely transfer `ByteBuf` ownership, handle `ChannelPromise`, asynchronous writes, and backpressure.
7. Build a pipeline with framing, decoders, encoders, and business handlers, and test it with `EmbeddedChannel`.

## 2. Two Directions in One Pipeline

Suppose handlers are added in the following order:

~~~text
HEAD -> [FrameDecoder] -> [StringDecoder] -> [StringEncoder]
     -> [OutboundDecorator] -> [BusinessHandler] -> TAIL
~~~

- **Inbound:** data read by the transport from the socket travels from **HEAD to TAIL**; Netty finds contexts capable of handling inbound. In the example, `FrameDecoder` handles framing, `StringDecoder` converts bytes to strings, and `BusinessHandler` receives strings; `StringEncoder` and `OutboundDecorator` do not handle inbound merely because they sit in between.
- **Outbound:** an operation initiated from a pipeline position travels from **TAIL back toward HEAD**. If `ctx.writeAndFlush(String)` is called in `BusinessHandler`, Netty traverses backward through `OutboundDecorator` and then `StringEncoder` before sending data to the socket.

~~~mermaid
flowchart TB
    SOCKET["Socket / Transport"]
    FRAME["FrameDecoder (inbound)"]
    DECODE["StringDecoder (inbound)"]
    ENCODE["StringEncoder (outbound)"]
    DECORATE["OutboundDecorator (outbound)"]
    BUSINESS["BusinessHandler (inbound)"]
    SOCKET -->|ByteBuf inbound| FRAME
    FRAME -->|Frame ByteBuf| DECODE
    DECODE -->|String| BUSINESS
    BUSINESS -->|ctx.writeAndFlush String| DECORATE
    DECORATE -->|Transformed String| ENCODE
    ENCODE -->|ByteBuf outbound| SOCKET
~~~

**Not every event passes through every handler.** A pipeline can contain inbound-only, outbound-only, or **duplex** (both) handlers; Netty selects contexts matching the type of operation being propagated.

### Inbound and Outbound Do Not Mean Synchronous Read or Write

| Direction | Example | Meaning |
| --- | --- | --- |
| Inbound | `channelRead(ctx, msg)` | A message arrived from the transport or a previous handler; the callback is executing in the pipeline. |
| Inbound | `channelActive(ctx)` | The Channel is reported active; does not mean the TLS handshake has finished. |
| Inbound | `channelWritabilityChanged(ctx)` | Netty notifies a change in writability, even though this event relates to outbound data. |
| Outbound | `write(ctx, msg, promise)` | Requests writing a message; may not yet be flushed or pushed down to the kernel. |
| Outbound | `flush(ctx)` | Requests pushing accumulated writes through outbound handlers down to the transport. |
| Outbound | `connect(ctx, address, local, promise)` | Requests establishing a connection; the **result** is notified via a future. |
| Outbound | `read(ctx)` | Requests performing a read through the pipeline; despite the name “read”, this is an **outbound operation**. |

A common point of confusion is that `channelRead` is an **inbound event**, whereas `ctx.read()` initiates an **outbound operation** asking the transport to read more. Likewise, `channelWritabilityChanged` is an **inbound notification**, whereas `write` is an outbound operation.

## 3. ChannelInboundHandler: What Does It React To?

`ChannelInboundHandler` extends `ChannelHandler` to handle events delivered by Netty from I/O sources or prior handlers.

| Callback | When it appears / purpose | Notes when overriding |
| --- | --- | --- |
| `channelRegistered(ctx)` | Channel is registered to an EventLoop. | Do not assume the socket is connected; usually forward. |
| `channelUnregistered(ctx)` | Channel is no longer registered to an EventLoop. | Does not mean all connections closed or the group shut down. |
| `channelActive(ctx)` | Channel becomes active per transport. | Usually starts connection work; with TLS, wait for handshake if security is required. |
| `channelInactive(ctx)` | Channel becomes inactive. | Clean up per-connection state; cancel/handle tasks in a controlled manner. |
| `channelRead(ctx, msg)` | Receives an inbound message. | **Must decide whether to forward, consume, or release the message.** |
| `channelReadComplete(ctx)` | Netty finishes a read batch. | **Does not mean** the end of a business TCP message. |
| `channelWritabilityChanged(ctx)` | `Channel.isWritable()` changes. | Used to track backpressure; should forward by default. |
| `userEventTriggered(ctx, evt)` | Receives custom events, such as `IdleStateEvent` or TLS events. | Decide whether to handle locally or forward. |
| `exceptionCaught(ctx, cause)` | Error notification propagated in the pipeline; belongs to the shared `ChannelHandler` contract. | Handle errors intentionally; do not swallow and abandon resources. |

Although callback names contain the word "channel", that does not mean you should put all operational logic inside the callback. **Handlers should stay short** and avoid blocking API calls, because they typically run on an EventLoop serving multiple Channels.

### Example Inbound Handler That Only Observes Without Consuming

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundLoggingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Channel active: " + ctx.channel().id());
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            System.out.println("Inbound bytes: " + bytes.readableBytes());
        }
        ctx.fireChannelRead(msg); // Transfer processing ownership toward tail.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.fireExceptionCaught(cause);
    }
}
~~~

In this example, the handler **does not call `release()`** because it forwarded the message to the next context. Adapter callbacks generally forward by default; when overriding, you may call `super.channelRead(ctx, msg)` **or** `ctx.fireChannelRead(msg)`, **not both**, unless you intend to emit the same message twice.

## 4. ChannelOutboundHandler: Intercepting Send Operations

`ChannelOutboundHandler` does not receive messages from the socket along the inbound path. It intercepts outbound commands to encode, modify, record metrics, reject, or forward them.

| Method | Role | Principle |
| --- | --- | --- |
| `bind(ctx, localAddress, promise)` | Requests binding a local address. | Forward `ctx.bind(localAddress, promise)` if not handling directly. |
| `connect(ctx, remote, local, promise)` | Requests TCP connect. | Forward all parameters/promise; connection can fail asynchronously. |
| `disconnect(ctx, promise)` | Requests disconnecting a Channel that supports it. | Semantics vary by transport. |
| `close(ctx, promise)` | Requests closing the Channel. | Do not block the event loop waiting for completion. |
| `deregister(ctx, promise)` | Requests deregistering from EventLoop. | Different from `close()` and inbound `channelUnregistered`. |
| `read(ctx)` | Requests transport to read; useful in manual-read mode. | Forward when the handler has no reason to control reads. |
| `write(ctx, msg, promise)` | Receives outbound message; can transform or block it. | **Do not lose the message or leave the promise hanging.** |
| `flush(ctx)` | Pushes queued writes through handlers. | Forgetting to forward can prevent data from reaching the socket. |

`ChannelOutboundHandlerAdapter` already provides default forwarding implementations. You usually only override `write`, `flush`, or `connect` as needed, rather than implementing every callback from scratch.

### Example Outbound Handler Observing Write/Flush

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundMetricsHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        System.out.println("Write: " + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Preserve both message and promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        System.out.println("Flush");
        ctx.flush();
    }
}
~~~

If you override `write(...)`, only log, and **forget `ctx.write(msg, promise)`**, the write request stalls at that handler. For reference-counted messages, this can cause a leak; for promises, callers can wait indefinitely. If intentionally rejecting a write, you must **release the message if still owned** and **fail the promise**.

## 5. Adapters, SimpleChannelInboundHandler, and ChannelDuplexHandler

| Handler type | When to use | Notable rule |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | Need to observe/process inbound callbacks and manage message ownership manually. | `channelRead` forwards by default; overrides must choose forward or release. |
| `ChannelOutboundHandlerAdapter` | Need to intercept outbound `write/flush/connect/close`. | Forwards by default; overrides must preserve `promise` and ownership. |
| `SimpleChannelInboundHandler<I>` | Need to **consume** messages of a specific type, e.g., `String` or `ByteBuf`. | By default **auto-releases** accepted messages after `channelRead0`. |
| `ChannelDuplexHandler` | Same handler needs to observe or coordinate both inbound **and** outbound. | Must still forward in the right direction and scope state properly. |
| `ByteToMessageDecoder`, `MessageToByteEncoder`, `MessageToMessageCodec` | Protocol conversion and framing. | Specialized handlers; read buffer ownership contracts before manually releasing. |

For example, a duplex handler measuring bidirectional traffic can override `channelRead` and `write` in the same class. However, **duplex is not mandatory**: separating logging, framing, TLS, authentication, and business logic into separate handlers is often easier to test, reorder, and reuse.

### Handler Is Behavior, Context Is Position

A `ChannelHandler` instance is the processing code; `ChannelHandlerContext` (`ctx`) represents **a specific position** of that instance in one Channel's pipeline. Even when the same handler object is shared across multiple Channels when genuinely `@Sharable`, each position still has its own context. Thus, `ctx.write(...)` starts outbound traversal from the current context, not from the whole pipeline.

## 6. Event Propagation Paths and the Difference Between ctx and channel

Consider a pipeline with contexts in order:

~~~text
HEAD -> A: inbound -> B: outbound -> C: inbound
     -> D: outbound -> E: inbound -> TAIL
~~~

**Inbound from the socket** traverses `A → C → E`. **Outbound starting from Channel/pipeline (tail)** traverses `D → B`.

If `C` calls `ctx.writeAndFlush(response)`, outbound only goes **backward from C** through `B` to head: `D` **is not invoked**.

If `E` calls `ctx.writeAndFlush(response)`, outbound passes through `D → B`. If `ctx.channel().writeAndFlush(response)` is called, Netty starts at the tail and passes through `D → B` regardless of whether the call originated in C or E.

| Call | Starting direction | When to use |
| --- | --- | --- |
| `ctx.fireChannelRead(msg)` | Inbound handler **after current context**. | Forwarding data into the pipeline. |
| `ctx.fireChannelActive()` | Inbound handler **after current context**. | Forwarding active event. |
| `ctx.fireUserEventTriggered(evt)` | Inbound handler **after current context**. | Forwarding custom event when not consumed. |
| `ctx.writeAndFlush(msg)` | Outbound handler **before current context**. | Response from business handler placed after encoders. |
| `ctx.channel().writeAndFlush(msg)` | Starts from pipeline tail. | Intentionally traversing the entire outbound chain. |
| `ctx.pipeline().writeAndFlush(msg)` | Starts from pipeline tail. | Similar at the pipeline level. |
| `ctx.read()` | Outbound read request from current context. | Manual reading or inbound throttling. |

**Do not use `ctx.pipeline().fireChannelRead(msg)` inside `channelRead` for normal forwarding.** It restarts from the head of the pipeline; the current handler may receive the same message again and create a loop. Use `ctx.fireChannelRead(msg)`.

## 7. Codec Ordering: Why Are Encoders Usually Placed Before the Business Handler?

A line-based TCP pipeline can be configured as:

~~~java
channel.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(4096))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

Input from the socket is `ByteBuf`, `LineBasedFrameDecoder` splits frames by `\n`, `StringDecoder` produces `String`, and `BusinessHandler` processes the string. When `BusinessHandler` calls `ctx.writeAndFlush("OK\n")`, outbound traversal goes backward through `StringEncoder` to turn `String` into `ByteBuf`, and then to the transport.

If `StringEncoder` is placed **after** `BusinessHandler`, calling `ctx.writeAndFlush(String)` in business will **skip the encoder**, because outbound only moves backward toward head. The result may be an outbound message of the wrong type. You could intentionally call `channel.writeAndFlush(...)` to start from tail, but pipeline design should keep handler positions and data paths clear instead of mixing two conventions.

### TCP Has No Message Boundaries

TCP is a byte stream. One `channelRead` can receive half a request, multiple coalesced requests, or part of a long frame. `channelReadComplete` only signals the end of **one read batch**, not that a business message has finished. Therefore:

- Line-based protocols use `LineBasedFrameDecoder` with a length limit.
- Length-field protocols use `LengthFieldBasedFrameDecoder` with a reasonable max frame length.
- HTTP protocols use appropriate HTTP codecs; do not split based on socket read count.
- UDP uses `DatagramPacket` with packet semantics; do not apply TCP stream frame decoders to datagrams.

## 8. ByteBuf Ownership: Forward, Consume, and Release

`ByteBuf` is an object that commonly uses **reference counting**. In a pipeline, every handler must have a clear ownership contract.

| Scenario | What the handler should do | What not to do |
| --- | --- | --- |
| Observe inbound only, then forward | `ctx.fireChannelRead(msg)`. | Do not `release(msg)` after forwarding. |
| Consume `ByteBuf`, do not forward | Use the data, then `release()` in `finally`. | Do not let the buffer lose references without releasing. |
| Use `SimpleChannelInboundHandler<ByteBuf>` to echo the same buffer | `ctx.writeAndFlush(msg.retain())`. | Do not add manual `msg.release()` inside `channelRead0` when auto-release is enabled. |
| Pass message to another handler/async task | Copy or `retain` first; release properly once no longer used. | Do not use a `ByteBuf` that was auto-released after the callback. |
| Outbound handler intercepts `write`, does not forward | Release owned message and fail `ChannelPromise`. | Do not silently return leaving the promise hanging. |

### Consuming Adapter: Manual Release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ConsumingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg); // Forward unhandled types.
            return;
        }

        ByteBuf data = (ByteBuf) msg;
        try {
            System.out.println("Received " + data.readableBytes() + " bytes");
            // Handle fully here; do not forward ByteBuf.
        } finally {
            data.release();
        }
    }
}
~~~

### SimpleChannelInboundHandler: Auto-Release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // After the callback, SimpleChannelInboundHandler auto-releases msg.
        // Outbound needs to hold a reference until writing completes.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

With an initial `refCnt=1`, `retain()` increments it to 2; auto-release after the callback decrements it to 1; the outbound path owns the remaining reference and releases it per Netty's contract. If passing the message to a custom component, verify whether it releases properly. For `SimpleChannelInboundHandler<String>`, `String` is not reference-counted so auto-release does not free native memory, but understanding ownership still matters when changing message types.

### Outbound Handler Rejecting a Message

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectLargeBuffers extends ChannelOutboundHandlerAdapter {
    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            ReferenceCountUtil.release(msg); // No longer forwarding.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound buffer exceeds " + MAX_BYTES + " bytes"));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

This is an example of **limiting the size of a single message** passing through the handler, **not a replacement** for limiting the total outbound queue. In real decoders/encoders, messages may change type before or after the handler; choose the placement matching the expected data type, and do not re-release a buffer whose ownership has already been transferred.

## 9. Write, Flush, and ChannelPromise

`write` enqueues a write operation onto the outbound path; `flush` pushes pending data onward. `writeAndFlush` combines both. These operations return a `ChannelFuture` to observe the **asynchronous outcome**, not confirmation that the peer has processed the request.

~~~java
// Inside a handler or Channel management code:
ctx.write(part1);
ctx.write(part2);

ChannelFuture future = ctx.writeAndFlush(part3);
future.addListener(result -> {
    if (!result.isSuccess()) {
        System.err.println("Write failed: " + result.cause());
        result.channel().close();
    }
});
~~~

This code assumes `part1`, `part2`, and `part3` are valid messages for the outbound pipeline, such as `String` when `StringEncoder` is in the proper position. Data written before `writeAndFlush(part3)` is also flushed according to the order enforced by the pipeline/transport.

`ChannelPromise` is a future that **can be completed** by the pipeline or transport, passed into outbound callbacks:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    ctx.write(msg, promise); // Pass through the caller's original promise.
}
~~~

**Two important cases:**

1. **Successful forwarding:** pass `msg` and `promise` onward to the preceding outbound handler. Do not call `promise.setSuccess()` yourself while data is still being written.
2. **Intentional rejection:** release the message whose ownership has not been transferred and call `promise.tryFailure(cause)` so the caller can observe the failure.

Do not use `future.sync()`, `future.await()`, or `Thread.sleep(...)` inside handlers on the EventLoop itself; waiting can stall other Channels and even cause deadlocks or `BlockingOperationException`.

### Transforming Messages in an Outbound Handler

When an outbound handler turns a `String` into a new `String`, such as adding a prefix, it can forward the new object with the same promise without releasing the old `String`. When transforming reference-counted `ByteBuf` or `DatagramPacket` objects, carefully read the encoder contract and handle the old buffer properly to avoid leaks or double-release.

## 10. Handlers Receiving Events and Proactively Firing Events

`ChannelInboundHandlerAdapter` normally auto-forwards callbacks when not overridden. When overriding, it is the author's responsibility to **continue**, **consume**, or **validly block**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWrite = ctx.channel().isWritable();
    System.out.println("Writable = " + canWrite);
    ctx.fireChannelWritabilityChanged();
}

@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
    // Example: IdleStateEvent, SslHandshakeCompletionEvent, custom protocol event.
    ctx.fireUserEventTriggered(evt);
}

@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    ctx.fireExceptionCaught(cause);
}
~~~

The three methods above are **illustrative snippets inside a handler**, not a standalone Java class. When an error has been completely handled by one handler (e.g., sending an error response and closing), there may be no need to forward further. If not handled, forward it so a dedicated error-management handler downstream has a chance to react.

**Do not call `ctx.pipeline().fireExceptionCaught(...)` for normal forwarding from a handler currently handling an error.** Use `ctx.fireExceptionCaught(...)` to avoid restarting the event from head and repeating the error chain unintentionally.

## 11. An End-to-End Example with EmbeddedChannel

The example below tests **both directions** without binding a TCP port:

- Inbound: combines two halves `"pi"` and `"ng\n"`, frame decoder extracts one line, StringDecoder produces `"ping"`.
- Business handler produces `"OK:PING\n"`.
- Outbound decorator prepends `"[netty] "`, StringEncoder produces `ByteBuf`.
- The test reads the outbound `ByteBuf`, compares its content, and then releases it.

### Java Demonstration Code (Netty 4.x)

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class InboundOutboundPipelineDemo {
    static final class ReplyHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            String response = "OK:" + line.toUpperCase(Locale.ROOT) + "\n";
            ctx.writeAndFlush(response);
        }
    }

    static final class OutboundDecorator extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(
                ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
            if (msg instanceof String) {
                ctx.write("[netty] " + msg, promise);
            } else {
                ctx.write(msg, promise); // Forward unhandled types.
            }
        }
    }

    static void expectOutbound(EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        if (out == null) {
            throw new AssertionError("No outbound response");
        }
        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
            }
        } finally {
            out.release(); // Caller of readOutbound() receives ownership.
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new OutboundDecorator(),
            new ReplyHandler()
        );

        try {
            // TCP can split a message into multiple parts.
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            Object early = ch.readOutbound();
            if (early != null) {
                ReferenceCountUtil.release(early);
                throw new AssertionError("Responded too early before frame completed");
            }

            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));
            expectOutbound(ch, "[netty] OK:PING\n");

            // One read can contain multiple frames.
            ch.writeInbound(Unpooled.copiedBuffer(
                "hello\nworld\n", StandardCharsets.UTF_8));
            expectOutbound(ch, "[netty] OK:HELLO\n");
            expectOutbound(ch, "[netty] OK:WORLD\n");

            Object unexpected = ch.readOutbound();
            if (unexpected != null) {
                ReferenceCountUtil.release(unexpected);
                throw new AssertionError("Unexpected outbound response");
            }
            System.out.println("Pipeline inbound/outbound PASS");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**How to read the handler order in the example:** `StringEncoder` **stands before** `OutboundDecorator` and `ReplyHandler`. When `ReplyHandler` calls `ctx.writeAndFlush(String)`, outbound traversal goes backward through the decorator to add the prefix, then the encoder converts the String into a `ByteBuf`. If you swap the encoder/decorator order, the decorator may receive a `ByteBuf` instead of a `String` and fail to add the prefix.

The code is written to illustrate the pipeline without needing to import `ServerBootstrap` or initialize a network EventLoopGroup. `EmbeddedChannel` still must be closed and remaining messages released when the test finishes. Calling `readOutbound()` makes the test the owner of the retrieved `ByteBuf`, so `release()` must be called even when assertions fail.

### What to Check When the Test Fails?

1. **No response:** check whether the business handler received a `String`; whether codecs are in the right order and frames end with `\n`.
2. **Response not encoded:** check whether `StringEncoder` is **before** the context calling `ctx.writeAndFlush`.
3. **Wrong prefix:** check the position of the outbound decorator relative to the encoder and business handler.
4. **Buffer leak:** check that every message retrieved from `readOutbound()` is released; do not retain `ByteBuf` from callbacks after auto-release.
5. **Two responses missing/lost:** check frame decoder logic and outbound message count; do not assume one socket read equals one message.

## 12. Moving the Pipeline into a Real TCP Server

When moving an `EmbeddedChannel` pipeline into a TCP application, place the handlers inside `ChannelInitializer<SocketChannel>` at `ServerBootstrap.childHandler(...)`. Example:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frame", new LineBasedFrameDecoder(4096))
            .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
            .addLast("decorate",
                new InboundOutboundPipelineDemo.OutboundDecorator())
            .addLast("business",
                new InboundOutboundPipelineDemo.ReplyHandler())
            .addLast("errors", new CloseOnExceptionHandler());
    }
};
~~~

`CloseOnExceptionHandler` is an application-written handler, e.g., extending `ChannelInboundHandlerAdapter`, logging errors at an appropriate level and calling `ctx.close()`. On a real TCP server you also need to pick the proper `EventLoopGroup`, transport (NIO/epoll/kqueue/io_uring), bind port, and graceful group shutdown. **Those parts do not change the inbound/outbound contract** of the pipeline.

### Where to Attach TLS?

If using TLS, `SslHandler` must participate in **encrypting before bytes go out to the socket**, and **decrypting before encrypted data reaches application codecs**. Normally `SslHandler` is placed near the head of the pipeline, before application framing/codecs. TLS handshake steps, SNI, ALPN, and hostname verification have their own policies; TCP `channelActive` does not prove TLS has completed.

~~~text
HEAD -> [SslHandler] -> [FrameDecoder] -> [StringDecoder]
     -> [StringEncoder] -> [BusinessHandler] -> TAIL
~~~

The diagram assumes the line protocol runs *inside TLS*. When sending a response, outbound from business passes through StringEncoder and then SslHandler to encrypt before the transport. Similarly, inbound encrypted bytes reach SslHandler before being decrypted into data that the frame decoder understands.

## 13. Backpressure and Not Blocking the EventLoop

Netty can receive data faster than the peer reads or faster than the business layer processes it. In this situation, simply adding more handlers does not solve the problem. Two useful signals:

- `Channel.isWritable()`: writability state based on pending outbound bytes/watermarks and other control factors.
- `channelWritabilityChanged(ctx)`: **inbound event** when writable state changes; handlers can pause producers or slow down reading.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    if (!writable) {
        pauseUpstream(ctx.channel()); // Application-implemented function.
    } else {
        resumeUpstream(ctx.channel()); // Application-implemented function.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

This snippet is an illustration inside a handler; `pauseUpstream` and `resumeUpstream` are not Netty APIs. You may consider `Channel.config().setAutoRead(false)` to pause automatic reads and re-enable them when congestion eases, but consider the protocol: if pausing all reads prevents receiving necessary ACK/control messages, the application can deadlock itself. Netty watermarks **do not cap** custom queues created by the application.

### Do Not Do Blocking Work in channelRead or write

The following operations should be avoided on the EventLoop:

~~~java
// Anti-pattern inside an I/O handler:
Thread.sleep(2_000);
blockingDatabaseCall();
blockingHttpClient.send(request);
ctx.writeAndFlush(response).sync();  // Waiting for result right inside EventLoop.
~~~

Replace them with asynchronous APIs or a dedicated executor with bounded task/queue capacity. If you need to process a `ByteBuf` after the callback finishes, copy or deliberately `retain` a reference; the worker must release in every branch (success, error, cancellation). When sending results back to the Channel, use `ctx.executor()`/`channel.eventLoop()` to ensure per-handler/Channel state is handled in proper order.

## 14. When to Use ChannelDuplexHandler?

`ChannelDuplexHandler` combines inbound and outbound callbacks into one handler. It fits logic that needs to observe **both directions for the same Channel**, such as counting messages read and written:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class PerChannelTrafficMetrics extends ChannelDuplexHandler {
    private long inboundMessages;
    private long outboundMessages;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundMessages++;
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        outboundMessages++;
        ctx.write(msg, promise);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.printf("Read=%d, write=%d%n",
            inboundMessages, outboundMessages);
        ctx.fireChannelInactive();
    }
}
~~~

This handler has per-Channel mutable state, so **create a separate instance for each Channel**; do not mark it `@Sharable` and reuse it across multiple EventLoops. For metrics shared across multiple Channels, use a shared stateless handler with thread-safe counters (such as `LongAdder`), or store state on `Channel.attr(...)`.

**Do not confuse write count with bytes sent onto the wire.** `write(...)` is an operation in the pipeline that may be split into multiple buffers by an encoder or blocked before transport. To measure true throughput, pick an appropriate observation point and combine with transport metrics.

## 15. Handler Lifecycle, Exceptions, and Cleanup

`handlerAdded(ctx)` and `handlerRemoved(ctx)` belong to the lifecycle of **a handler's position in the pipeline**. They differ from `channelRegistered`, `channelUnregistered`, `channelActive`, and `channelInactive`, which belong to Channel states.

Example:

~~~text
Create Channel + pipeline
  |
  +-- addLast(handler)        → handlerAdded
  +-- register EventLoop     → channelRegistered
  +-- TCP connect / bind     → channelActive
  +-- read/write data        → channelRead / write / flush
  +-- remove(handler)        → handlerRemoved (possible while Channel is still active)
  +-- Channel inactive       → channelInactive
  +-- deregister EventLoop   → channelUnregistered
~~~

This is a **typical progression**, not an invariant order in all cases (for instance, a handler added after the connection is active, connect fails, or Channel closes before becoming active).

If a handler holds accumulated buffers, timers, subscriptions, or asynchronous tasks, cleanup should be clearly organized in `channelInactive`, `handlerRemoved`, or both according to ownership, and must be **idempotent** (calling twice does not release a buffer twice). `channelUnregistered` alone does not prove all outbound messages have reached the peer.

### Handling Errors in the Pipeline

~~~java
final class CloseOnExceptionHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Pipeline error: " + cause);
        ctx.close();
    }
}
~~~

Place the error-handling handler at an appropriate downstream position to receive errors forwarded to it. A handler may resolve a specific error type locally, or call `ctx.fireExceptionCaught(cause)` to pass it on. Do not assume `exceptionCaught` alone automatically completes outbound futures as desired; write/connect operations still need listeners to handle failures.

## 16. Common Errors

| Symptom | Common cause | How to inspect and fix |
| --- | --- | --- |
| No outbound response after business calls `ctx.writeAndFlush(String)` | Encoder placed **after** business context and therefore skipped. | Print `pipeline.names()`; place encoder before business or deliberately write from tail. |
| Downstream handler does not receive `channelRead` | Upstream handler overrode it and forgot `ctx.fireChannelRead(msg)`. | Forward or intentionally consume/release. |
| Inbound callback runs twice | Called both `super.channelRead(...)` and `ctx.fireChannelRead(...)`. | Pick only one way to forward. |
| `IllegalReferenceCountException` | Auto-release in `SimpleChannelInboundHandler` while still using `ByteBuf` after callback, or duplicate release. | Determine ownership, copy/retain at the right time, test refCnt. |
| ByteBuf leak warning | Handler intercepted message without forwarding/releasing; async task leaked buffer. | Call `ReferenceCountUtil.release(...)` when not forwarding; clean up all branches. |
| Outbound future never completes | Overrode `write(...)` without forwarding or failing promise. | Forward `ctx.write(msg, promise)` or release and `promise.tryFailure(...)`. |
| Write appears successful but peer does not receive | Might not be flushed, peer is slow/closed, or application-level ACK missing. | Check flush, future, timeouts, TCP peer, and protocol ACK. |
| Cannot decode a long message | Assumed one `channelRead` equals one complete TCP message. | Use a size-bounded frame decoder and protocol-appropriate codec. |
| High CPU / abnormal latency | Blocking calls in handler, busy loop, or uncontrolled outbound queue. | Measure callback duration, offload work, bound queues, and apply backpressure. |
| TLS fails after moving handler positions | `SslHandler` is no longer in the right spot before application codecs. | Diagram inbound/outbound, verify TLS handshake and encrypted data. |
| Handler receives wrong outbound type | Placed decorator after/before encoder mismatching expected message type. | Identify type at each position; test with EmbeddedChannel. |
| One connection corrupts another connection's state | Reused handler with mutable state and unsafely marked `@Sharable`. | Create handler per Channel or use intentional thread-safe shared state. |
| Closing child stops entire service | Handler shut down shared `EventLoopGroup`. | Close only current Channel; application owner shuts down the group. |

## 17. Practice Exercises and Application Scenarios

**Exercise 1 — Trace propagation directions.** Given pipeline `A: inbound → B: outbound → C: inbound → D: outbound → E: inbound`, identify which handlers receive (a) inbound data, (b) `channel.writeAndFlush(...)`, (c) `ctx.writeAndFlush(...)` called from C, and (d) `ctx.fireChannelRead(...)` called from A. Explain why D does not receive case (c).

**Exercise 2 — Change codec order.** Run `InboundOutboundPipelineDemo`, then place `StringEncoder` **after** `ReplyHandler`. Observe the outbound message type or error; explain the cause and restore the correct order.

**Exercise 3 — ByteBuf ownership.** Write a `SimpleChannelInboundHandler<ByteBuf>` that echoes the same buffer; try removing `retain()` and use the leak detector/`EmbeddedChannel` to catch the bug. Restore the correct version, ensuring the outbound buffer is released in every branch.

**Exercise 4 — Write promise.** Add `RejectLargeBuffers` to the pipeline at a position receiving outbound `ByteBuf`s. Send an oversized message, use a listener to verify the future fails, and verify the buffer was released.

**Exercise 5 — Backpressure.** Create a handler observing `channelWritabilityChanged`; configure an appropriate `WRITE_BUFFER_WATER_MARK` and simulate a slow-reading client over real TCP. When `isWritable` turns false, pause the upstream producer. Do not rely on `EmbeddedChannel` to conclude kernel send buffers are full.

**Exercise 6 — UDP/TLS protocols.** Compare receiving `DatagramPacket` against TCP `ByteBuf` through a decoder; explain why UDP does not need length-field framing for datagram boundaries yet still needs length/protocol validation. Diagram a TLS pipeline in the right direction from `SslHandler` to application decoders and back through encoders/TLS.

### Quick Review Questions

1. **Which direction does inbound travel?** HEAD → TAIL, through contexts supporting inbound.
2. **Which direction does outbound travel?** Backward from the operation's origin toward HEAD, through contexts supporting outbound.
3. **Which direction does `channelWritabilityChanged` belong to?** It is an inbound event, even though it reports writability.
4. **Which direction does `ctx.read()` belong to?** An outbound operation requesting reads.
5. **How do `ctx.writeAndFlush` and `channel.writeAndFlush` differ?** In where the search for outbound handlers starts: the current context vs. the tail.
6. **Why must you call `ctx.fireChannelRead(msg)`?** When a handler does not consume the message, it must continue the inbound chain so downstream handlers process it.
7. **In `SimpleChannelInboundHandler<ByteBuf>`, what must you do when echoing the same buffer?** Call `retain()` before writing, because inbound is auto-released after the callback by default.
8. **What must you do when overriding `write(...)` without forwarding?** Release any message you still own and fail the promise.
9. **Does a successful write `ChannelFuture` guarantee the peer processed the request?** No; an application-level confirmation is required if confirmation is needed.
10. **Should you run blocking JDBC/HTTP inside `channelRead`?** No; offload or use asynchronous APIs, managing queue limits and ownership.

**Completion criteria:** You can accurately trace inbound/outbound paths on any pipeline, install an observing handler and an outbound transforming handler per contract, interpret write/flush futures, know who releases `ByteBuf`, and have `EmbeddedChannel` tests covering fragmented input and outbound encoding.

## 18. References

- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html): inbound callbacks and event-forwarding contracts.
- [Netty 4.2 — `ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html): outbound operations, `write`, and `ChannelPromise`.
- [Netty 4.2 — `ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): inbound/outbound direction and invoking from contexts.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `fireChannelRead`, `write`, `flush`, `read`, and invocation entry points.
- [Netty 4.2 — `ChannelInboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandlerAdapter.html), [`ChannelOutboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandlerAdapter.html), and [`ChannelDuplexHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelDuplexHandler.html).
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html), and [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html).
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html) and [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): pipeline testing and handler examples.

> **Conclusion:** `ChannelInboundHandler` receives and processes events flowing from the transport into the application; `ChannelOutboundHandler` controls operations flowing from the application out to the transport. Picking the right handler type, keeping sensible codec order, forwarding/releasing messages properly, and never blocking the EventLoop form the foundation for safe, testable, and scalable Netty TCP/UDP systems.

