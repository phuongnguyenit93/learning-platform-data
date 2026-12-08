# ChannelHandler and ChannelHandlerContext

> **Chapter:** Netty Architecture  
> **Module scope:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, TCP/UDP; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

In Netty, `Channel` represents an I/O endpoint, while `ChannelPipeline` is the processing chain bound to that Channel. **`ChannelHandler` defines processing behavior** (reading data, encoding, authentication, writing data, handling errors); **`ChannelHandlerContext` is the context of *one handler position within a pipeline***. Distinguishing these two components helps route events accurately, avoid losing messages, avoid releasing `ByteBuf` incorrectly, and avoid blocking the I/O thread.

A business handler can be very short:

~~~java
final class EchoHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        ctx.writeAndFlush(msg + "\n");
    }
}
~~~

Yet this snippet only works properly when we understand: how `msg` was decoded by preceding handlers, which outbound handlers `ctx.writeAndFlush(...)` passes through, who is responsible for releasing the message, and which executor runs the callback.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `Channel`, `ChannelPipeline`, `ChannelHandler`, and `ChannelHandlerContext`.
2. Explain **inbound (head → tail)** and **outbound (tail → head)** event flows, as well as how `ctx` changes the propagation starting point.
3. Use `ChannelInboundHandler`, `ChannelOutboundHandler`, `ChannelDuplexHandler`, and adapter classes for their intended purposes.
4. Know when to call `ctx.fireChannelRead(msg)`, `ctx.write(...)`, `ctx.writeAndFlush(...)`, and `ctx.close()`.
5. Manage handler lifecycles, per-connection state, `@Sharable`, and `ByteBuf` ownership.
6. Handle asynchronous writes, errors, and backpressure; test pipelines using `EmbeddedChannel`.

## 2. Four Objects in the Pipeline Architecture

| Object | Function | Scope / Notes |
| --- | --- | --- |
| `Channel` | Represents a TCP connection, listening socket, UDP socket, or other transport channel; provides `id()`, `eventLoop()`, `config()`, and `pipeline()`. | A Channel typically owns **one** pipeline. |
| `ChannelPipeline` | Ordered chain of handler positions; coordinates inbound/outbound events. | Supports `addFirst`, `addLast`, `addBefore`, `replace`, `remove`. |
| `ChannelHandler` | Component processing data, events, or I/O operations. | A handler instance may serve only one Channel, or be shared if safely designed. |
| `ChannelHandlerContext` (abbreviated `ctx`) | Context bound to **one addition of a handler into a pipeline**; knows the handler, Channel, pipeline, and associated executor. | Serves as the routing point for events and outbound operations **from the current position**. |

Think of `ChannelPipeline` as an assembly line, `ChannelHandler` as a processing station, and `ChannelHandlerContext` as **the slot where that station is installed** on the line. One `ChannelHandler` can be reused across multiple pipelines if designed for sharing; each slot still gets its own `ctx`.

~~~mermaid
flowchart LR
    S["Socket / Transport"] --> HEAD["Head context"]
    HEAD --> F["FrameDecoder<br/>inbound"]
    F --> D["StringDecoder<br/>inbound"]
    D --> B["BusinessHandler<br/>inbound"]
    B --> TAIL["Tail context"]
    TAIL -. "Outbound from tail" .-> E["StringEncoder<br/>outbound"]
    E -. "Write to transport" .-> HEAD
~~~

The diagram illustrates **two handler-lookup directions**; it does not imply data always passes through every drawn node in sequence. Netty skips handlers that do not handle the corresponding event type. Inbound, outbound, and duplex handlers can coexist in the same pipeline.

### Distinguishing Handler and Context by Example

~~~java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast("decoder", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new BusinessHandler());

ChannelHandlerContext businessCtx = pipeline.context("business");
ChannelHandler installedHandler = businessCtx.handler();
Channel owner = businessCtx.channel();
~~~

`businessCtx` is bound to the slot named `business` in this pipeline; `businessCtx.channel()` returns the Channel owning the pipeline. `ctx.handler()` returns the handler at that position; `ctx.name()` returns the slot name. Once a handler is removed from the pipeline, do not continue treating its old `ctx` as an active processing point.

## 3. ChannelHandler: Inbound, Outbound, and Duplex

`ChannelHandler` is the root interface; the most convenient approach is extending the corresponding adapters or Netty's specialized handlers.

| Type | Role | Common Callbacks |
| --- | --- | --- |
| `ChannelInboundHandler` | Receives events from transport or preceding inbound handlers. | `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelInactive`, `channelWritabilityChanged`, `userEventTriggered`. |
| `ChannelOutboundHandler` | Intercepts/processes outbound operations before they reach the transport. | `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write`, `flush`. |
| `ChannelDuplexHandler` | Receives inbound events and participates in outbound operations. | Useful for bidirectional logging, flow control, or message transformation. |
| `ChannelInboundHandlerAdapter` | Base adapter for inbound handlers; default callbacks forward events. | Ideal when handling multiple inbound event types or managing message release manually. |
| `ChannelOutboundHandlerAdapter` | Base adapter for outbound handlers; default methods forward operations. | Useful for inspecting, modifying, blocking, or measuring outbound writes. |
| `SimpleChannelInboundHandler<I>` | Processes messages of type `I` and **auto-releases the received message by default** after the callback. | Well suited for message-consuming handlers, especially after codecs. |
| `ChannelInitializer<C>` | Configures a new Channel's pipeline and then removes itself from the pipeline. | Typically placed in `ServerBootstrap.childHandler(...)` or `Bootstrap.handler(...)`. |

**Note:** `ChannelHandlerContext` does not alter handler types. When a context sits next to an outbound handler, calling `ctx.fireChannelRead(...)` still searches for the **next inbound handler**, rather than forcing an outbound handler to receive an inbound event.

### Where Do Inbound Events Come From?

- `channelRegistered`: Channel is registered with an EventLoop; not synonymous with TCP being connected.
- `channelActive`: Channel transitions to active state; typically corresponds to an established TCP connection.
- `channelRead`: an inbound data object arrived, such as `ByteBuf`, `DatagramPacket`, `HttpRequest`, or a POJO from a codec.
- `channelReadComplete`: end of a read batch emitted by transport/handler; does not mean a complete business message was received.
- `userEventTriggered`: custom event, such as an `IdleStateEvent` from `IdleStateHandler`.
- `channelWritabilityChanged`: `Channel.isWritable()` state changed, typically tied to write-queue limits.
- `channelInactive` and `channelUnregistered`: Channel stopped being active or is no longer registered with the EventLoop; cleanup logic should tolerate callbacks arriving under various close/error scenarios.
- `exceptionCaught`: handles errors propagated in the pipeline; decide whether to log, send an error reply, forward, or close the connection.

For outbound, `ctx.write(msg)` **enqueues data onto the write path**, whereas `flush()` asks to push written data down through handlers/transport. `writeAndFlush(msg)` combines both. Writes return a `ChannelFuture` for asynchronous tracking; it does not guarantee the peer processed the message.

## 4. Two Event Propagation Directions: Inbound and Outbound

A simple pipeline has this order:

~~~text
HEAD -> [A: inbound] -> [B: outbound] -> [C: inbound] -> [D: outbound] -> TAIL

Inbound channelRead event from transport:
HEAD  --->  A  --------->  C  ----------------------->  TAIL

Outbound channel.write(...) starting at TAIL:
HEAD  <--------------  B  <----------------  D  <---  TAIL

Outbound ctx.write(...) called inside handler C:
HEAD  <--------------  B  <----------------  C
                                        (D is skipped)
~~~

**Rules to remember:**

1. **Inbound** moves from **head toward tail**. An inbound handler receiving `channelRead` that wants to forward must call `ctx.fireChannelRead(msg)` (or let the adapter do so by default).
2. **Outbound** moves from **tail toward head**. Calling `channel.writeAndFlush(msg)` or `pipeline.writeAndFlush(msg)` starts searching for outbound handlers from the tail.
3. Calling **`ctx.writeAndFlush(msg)`** starts searching for outbound handlers from the **current context**, moving backward toward head. Outbound handlers **after** the current context are skipped.
4. `ctx.fireExceptionCaught(cause)` sends errors to the matching handler **after** the current context (inbound direction); `ctx.fireUserEventTriggered(...)` also travels in the inbound direction.

Distinguishing the two write styles is crucial when placing encoders:

~~~java
// Inside an inbound handler "business":
ctx.writeAndFlush(response);           // Outbound walks backward from "business" toward head.
ctx.channel().writeAndFlush(response); // Outbound starts from tail.
~~~

With a `frame → decode → encode → business` pipeline, placing the encoder **before business** ensures `ctx.writeAndFlush` inside business passes through the encoder. If the encoder is placed **after business**, `ctx.writeAndFlush` bypasses the encoder and a `String` may reach the transport as an unsupported message type, causing errors like `UnsupportedOperationException` or outbound failures.

### Detailed Model for a TCP Protocol

~~~mermaid
flowchart TB
    IO["TCP Socket / EventLoop"] --> FD["LineBasedFrameDecoder<br/>ByteBuf -> frame ByteBuf"]
    FD --> SD["StringDecoder<br/>ByteBuf -> String"]
    SD --> APP["BusinessHandler<br/>channelRead0(ctx, String)"]
    APP --> |"ctx.writeAndFlush(String)"| SE["StringEncoder<br/>String -> ByteBuf"]
    SE --> IO
~~~

In this example, the frame decoder and string decoder handle inbound; the string encoder handles outbound. The business handler receives `String` so it does not need to decode UTF-8 bytes manually, though it still decides reply framing (e.g., appending `\n`).

## 5. What Does ChannelHandlerContext Provide?

`ctx` is the primary API inside handler callbacks. Its methods can be grouped by purpose:

| API | Purpose | Common Pitfalls |
| --- | --- | --- |
| `ctx.channel()` | Gets the Channel being handled. | Use Channel for full-pipeline-starting operations only when genuinely needed. |
| `ctx.pipeline()` | Accesses the pipeline and modifies handlers at runtime. | Changing handler order can alter processing paths/encoding routes. |
| `ctx.name()` / `ctx.handler()` | Gets the context name and corresponding handler. | A handler instance does not uniquely define a context across pipelines. |
| `ctx.executor()` | Gets the `EventExecutor` bound to the context. | May be a separately assigned executor, not necessarily the I/O EventLoop. |
| `ctx.alloc()` | Gets a `ByteBufAllocator` suited for the Channel. | Allocated buffers must have a `release`/ownership strategy. |
| `ctx.fireChannelRead(msg)` | Continues propagating inbound message to the next handler. | Never both forward and `release()` as if you still owned the buffer. |
| `ctx.fireChannelActive()` / `ctx.fireUserEventTriggered(evt)` | Propagates inbound events to the next handler. | Forgetting to forward can prevent downstream handlers from receiving the event. |
| `ctx.write(msg)` | Starts an outbound operation from the current context, without flushing. | Data may stay in the outbound queue until flushed. |
| `ctx.flush()` / `ctx.writeAndFlush(msg)` | Flushes outbound data or writes then flushes. | Do not infer that the remote peer processed the data. |
| `ctx.read()` | Requests a read along the outbound path, useful for manual read control. | Does not mean calling `SocketChannel.read` synchronously inside the handler. |
| `ctx.close()` / `ctx.disconnect()` | Sends a close/disconnect operation along the outbound path. | Check results via future and preserve proper flush/close ordering. |

**About executors:** normally a non-offloaded handler runs on the Channel's EventLoop. If added with a separate `EventExecutorGroup`, `ctx.executor()` returns an executor from that group. To update handler-bound state, submit work to `ctx.executor()`; when specifically targeting the I/O EventLoop, explicitly use `ctx.channel().eventLoop()`. Never assume they are always the same thread.

## 6. Writing an Inbound Handler Properly

Here is an adapter that logs message size and then **forwards** it so downstream decoders or business handlers can continue processing:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundMetricsHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            System.out.println("Received " + bytes + " bytes");
        }
        ctx.fireChannelRead(msg); // Transfer handling to the next handler.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.fireExceptionCaught(cause); // Let downstream error handler handle it.
    }
}
~~~

Here **`ReferenceCountUtil.release(msg)` is not called**, because the message is forwarded. Subsequent handlers (or the pipeline tail if no handler consumes it) take responsibility next. If actively **consuming** a `ByteBuf` message without forwarding, the handler must release it:

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        inspectAndConsume(msg); // Process locally, do not forward.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

The second snippet illustrates **replacing** the `channelRead` method in another handler, not putting two `channelRead` methods in the same class. `ReferenceCountUtil.release` is safe for non-reference-counted messages (no-op) and releases reference-counted messages when owned. If keeping the message for asynchronous processing, copy the data or intentionally `retain()` and then `release()` once after finishing.

## 7. SimpleChannelInboundHandler and ByteBuf Ownership

`SimpleChannelInboundHandler<I>` is handy for handlers that only process type `I`. By default it **calls release automatically after `channelRead0`** for matching messages. For `String`, release is a no-op; for `ByteBuf`, this is a critical rule.

### Safe Example: Echoing with ByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Handler auto-releases msg after callback.
        // Retain an extra reference for the async write path.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

Ownership flow in the example:

~~~text
Initial inbound ByteBuf: refCnt = 1
            |
            | msg.retain()
            v
            refCnt = 2
            |
            +--> SimpleChannelInboundHandler auto-release: -1
            |
            +--> outbound transport/handler consumes and releases: -1
            v
          refCnt = 0
~~~

**Do not call `msg.release()` manually inside `channelRead0`** in this example. If using `ChannelInboundHandlerAdapter` instead of `SimpleChannelInboundHandler`, ownership transfer differs: after `ctx.writeAndFlush(msg)`, the outbound transport/handler manages the message, and the adapter does not auto-release.

### Asynchronous Processing: Copy or Retain

If you want to compute over a `ByteBuf` on a worker pool, do not keep a reference to `msg` and use it after `channelRead0` returns:

~~~java
// Inside channelRead0(ctx, ByteBuf msg):
byte[] bytes = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), bytes); // Independent copy; does not alter readerIndex.

workerExecutor.execute(() -> {
    String result = doCpuIntensiveWork(bytes);
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(result);
        }
    });
});
~~~

This snippet **illustrates logic inside a handler**: `workerExecutor`, `doCpuIntensiveWork`, and a `String` encoder must be provided by the application. Copying keeps the worker from holding a reference-counted `ByteBuf`; in return, you must bound queued work and copy sizes.

If you prefer not to copy, you can call `retain()` before handing off to another thread and `release()` inside the worker's `finally` block, while also handling task rejection, error callbacks, and channel closure. For sensitive data, consider buffer-wiping policies and avoid logging payloads.

## 8. Outbound Handlers: Handling Write and ChannelPromise

In `ChannelOutboundHandlerAdapter`, overriding `write(...)` requires **forwarding both the message and the promise**. The promise completes when the corresponding outbound operation succeeds or fails. Do not arbitrarily create a new promise and drop the original one.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundMetricsHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        System.out.println("Outbound type = " + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Forward the exact message/promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Do not swallow flush.
    }
}
~~~

When a handler must **reject** an outbound message, do not just return:

~~~java
if (rejected) {
    ReferenceCountUtil.release(msg);
    promise.tryFailure(new IllegalArgumentException("Message rejected"));
    return;
}
ctx.write(msg, promise);
~~~

This branch illustrates logic inside `write(...)`, with `rejected` decided by application policy. Handle **both** the message resource and the promise state; otherwise callers above may wait on the future forever or leak `ByteBuf` instances. If an encoder creates a new `ByteBuf` from an input message, understand how the codec owns and releases the old message before adding manual releases.

### Write Is Not Flush, Future Is Not ACK

~~~java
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

This example batches three writes before a single flush. `ChannelFuture` reports the outcome of the Netty-side write operation; it **does not prove** the peer received, decoded, or successfully processed the business logic. If application-level delivery guarantees are needed, design responses/ACKs, timeouts, and retries—and account for duplicate deliveries on retry.

Never call `future.sync()`, `future.await()`, or `Thread.sleep(...)` inside EventLoop callbacks; these waits can block I/O for many Channels.

## 9. Handler, Context, and Channel Lifecycle

Key callbacks:

~~~text
pipeline.addLast(handler)
    |
    v
handlerAdded(ctx)
    |
    v
channelRegistered(ctx) / channelActive(ctx)
    |
    v
channelRead(ctx, msg) / channelReadComplete(ctx) / ...
    |
    v
channelInactive(ctx) / channelUnregistered(ctx)
    |
    v
handlerRemoved(ctx) when handler is detached
~~~

This diagram shows the **typical progression**, not an immutable order across all error paths, post-active handler additions, or dynamic replacements. `handlerAdded` is called when the context is added to the pipeline per Netty's registration/executor rules; `handlerRemoved` when the context is removed. Handlers can be added, replaced, or removed while a Channel is active.

Example of adding a decoder after protocol detection:

~~~java
// Illustrative only once the connection is known to use a line-based protocol.
ChannelPipeline p = ctx.pipeline();
if (p.get("lineDecoder") == null) {
    p.addBefore(ctx.name(), "lineDecoder", new LineBasedFrameDecoder(4096));
}
~~~

In real systems, ensure no bytes were already read before installing the decoder and left unprocessed, and avoid mutating the pipeline mid-flight between interdependent callbacks. Do not treat `handlerAdded` as equivalent to the connection being active: to send data once connected, handle `channelActive`.

### handlerRemoved and Cleanup

Per-Channel resources (temporary buffers, counters, auth progress, subscriptions) should be cleaned up when the connection closes or the handler is removed, using **idempotent** logic (safe if called multiple times). Calling `ctx.close()` requests closing the Channel asynchronously; it does not necessarily free all resources immediately on that same line.

## 10. @Sharable and Per-Connection State

Example of a handler with mutable state:

~~~java
final class BadSharedCounter extends ChannelInboundHandlerAdapter {
    private int bytesReceived; // Becomes shared data if the instance is reused!
}
~~~

If the same instance is placed in multiple pipelines, `bytesReceived` is no longer tracked **per** connection; concurrent updates from multiple EventLoops also risk race conditions.

Only annotate `@ChannelHandler.Sharable` on handlers that are truly safe to share across multiple Channels. The annotation itself **does not create thread safety**:

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
final class SharedMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder messages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages.increment();
        ctx.fireChannelRead(msg);
    }

    long totalMessages() {
        return messages.sum();
    }
}
~~~

The example counts **total messages across all Channels** and uses `LongAdder`, which is safe across multiple EventLoops. For per-connection state (authenticated status, incomplete frames, pending bytes), you can:

- Create a **new handler instance for each child Channel** inside `ChannelInitializer`.
- Use `Channel.attr(AttributeKey<T>)` to attach state to the Channel if a shared handler needs to look it up.
- Use built-in handlers/codecs that already manage per-Channel state, reading `@Sharable` contracts before reusing.

Never arbitrarily share a stateful accumulating `ByteToMessageDecoder` across multiple connections. A decoder holding incomplete frame data belongs to a single byte stream; mixing state causes protocol corruption, leaks, or data exposure between clients.

## 11. Practical Example: TCP Line Server with Decoder, Encoder, and Business Handler

The snippet below demonstrates a server running Netty **4.2** with the Java NIO transport: clients send lines terminated by `\n`, and the server replies with uppercase lines. `LineBasedFrameDecoder` avoids assuming TCP reads match message boundaries, `StringDecoder` converts `ByteBuf` to `String`, and `StringEncoder` handles outbound writes. `ChannelInitializer` installs dedicated handlers for each connection.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class LineServer {
    static final class UppercaseHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush(line.toUpperCase(Locale.ROOT) + "\n");
        }
    }

    static final class ErrorHandler extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss =
            new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
        EventLoopGroup workers =
            new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

        try {
            ServerBootstrap server = new ServerBootstrap()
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
                            .addLast("business", new UppercaseHandler())
                            .addLast("errors", new ErrorHandler());
                    }
                });

            // sync() on main thread; never call inside EventLoop callbacks.
            Channel serverChannel = server.bind(9001).sync().channel();
            System.out.println("Line server listening on :9001");
            serverChannel.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
~~~

**Dependency requirement:** at minimum the Netty artifacts for transport, handlers, and string/line codecs; configure via `netty-bom` and explicit artifacts, avoiding mixing Netty 4.1/4.2 on the same runtime classpath. The sample uses Netty 4.2's `MultiThreadIoEventLoopGroup` / `NioIoHandler`; in Netty 4.1, `EventLoopGroup` instantiation differs, while `ChannelHandler` and `ChannelHandlerContext` concepts remain the same.

Try sending from another terminal (when `nc` is available):

~~~bash
printf 'hello world\n' | nc 127.0.0.1 9001
~~~

Expected output on the TCP stream is `HELLO WORLD\n`. Depending on the netcat variant, the command may stay open after displaying the response; you can close the connection using the flag appropriate for your `nc` variant.

### Execution Flow of a Message

1. Socket receives bytes `hello world\n`; inbound `ByteBuf` reaches `LineBasedFrameDecoder`.
2. Frame decoder emits a frame without `\n` (default configuration strips delimiters).
3. `StringDecoder` converts the frame to `"hello world"`.
4. `UppercaseHandler.channelRead0(...)` receives the `String` and calls `ctx.writeAndFlush("HELLO WORLD\n")`.
5. Outbound traversal starts from the `business` context, walks backward to `StringEncoder`, produces a `ByteBuf`, and passes it to the transport.
6. `ErrorHandler` afterward receives error events forwarded to it; if logging at multiple points is desired, configure handler placement clearly.

Placing `StringEncoder` **after** `business` while still calling `ctx.writeAndFlush(String)` is a common mistake: the outbound event skips that encoder.

## 12. EmbeddedChannel: Testing Both Directions Without Opening Sockets

`EmbeddedChannel` runs handlers in memory, letting you push inbound/outbound messages and read outputs to verify framing, codecs, business logic, and `ByteBuf` ownership. You can reuse `UppercaseHandler` from `LineServer`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class PipelineSmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new LineServer.UppercaseHandler()
        );

        try {
            // Inbound ByteBuf ownership transfers to the pipeline on writeInbound().
            ch.writeInbound(Unpooled.copiedBuffer(
                "hello world\n", StandardCharsets.UTF_8));

            ByteBuf out = ch.readOutbound();
            if (out == null) {
                throw new AssertionError("Missing outbound reply");
            }
            try {
                String actual = out.toString(StandardCharsets.UTF_8);
                if (!"HELLO WORLD\n".equals(actual)) {
                    throw new AssertionError("Unexpected: " + actual);
                }
                System.out.println("Pipeline OK: " + actual.trim());
            } finally {
                out.release(); // Reader of outbound owns this ByteBuf.
            }
        } finally {
            ch.finishAndReleaseAll(); // Reclaim remaining messages in EmbeddedChannel.
        }
    }
}
~~~

The example does not assert that `writeInbound(...)` returns `true`: the business handler **consumed** the inbound message and placed the result into the outbound queue, so the inbound queue can be empty. What matters is checking that `readOutbound()` returns the exact expected frame.

**Recommended follow-up tests:**

- Push two halves of a line, e.g., `"hel"` and `"lo\n"`, and verify only one complete reply is produced.
- Push two lines in one buffer, verifying two replies.
- Push a frame exceeding `LineBasedFrameDecoder(4096)`, verifying the error path and Channel closure.
- Pass a reference-counted `ByteBuf` as input, verifying no unreleased buffers remain afterward.
- Insert `OutboundMetricsHandler` at different positions, comparing `ctx.writeAndFlush` with `channel.writeAndFlush`.

`EmbeddedChannel` does not prove real TCP behavior, TLS handshakes, or kernel send-buffer backpressure. Those require integration tests on real transports.

## 13. Coordinating EventLoop, Heavy Work, and Backpressure

### Do Not Block the EventLoop

By default, handler callbacks run on the Channel's EventLoop. If `channelRead(...)` executes blocking JDBC, synchronous HTTP calls, heavy computations, `Thread.sleep(...)`, or `future.sync()`, other Channels sharing that EventLoop experience delayed reads/writes. Netty does not automatically offload those tasks to another thread.

You can assign a handler performing expensive tasks to a `DefaultEventExecutorGroup`:

~~~java
// Illustrative configuration snippet; executorGroup lifecycle must be managed:
EventExecutorGroup executorGroup = new DefaultEventExecutorGroup(4);
pipeline.addLast(executorGroup, "heavyBusiness", new HeavyBusinessHandler());
~~~

This group isolates `HeavyBusinessHandler` callbacks from the I/O EventLoop, yet it has **its own queues and resource limits**. If processing is slow and messages arrive endlessly, queues can still grow unbounded; limit concurrency, enforce timeouts, measure latency, and pause intake via backpressure. On application shutdown, call `executorGroup.shutdownGracefully()`.

### Backpressure with ChannelHandlerContext

`Channel.isWritable()` reflects write-buffer state relative to configured watermarks and other pending factors. `channelWritabilityChanged(...)` is an inbound event allowing the application to slow down outbound production:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseUpstreamProducer(ctx.channel()); // Application API.
    } else {
        resumeUpstreamProducer(ctx.channel()); // Application API.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

This snippet illustrates handler logic, where the two upstream control methods are implemented by the application. If there is no separate upstream, you can consider `ctx.channel().config().setAutoRead(false)` to pause reads and re-enable once congestion clears; test per transport type and do not forget to restore reading. `isWritable()` is **not** a guarantee that bytes have been transmitted to the peer.

With `ByteBuf`, always respect asynchronous writes: once ownership is passed to `ctx.write(...)`, do not reuse or release the buffer arbitrarily. With UDP, handlers typically receive `DatagramPacket` rather than stream `ByteBuf` instances; inbound/outbound routing still follows the pipeline, while sender addresses, datagram limits, and releases must match that message type.

## 14. Handling Errors and Propagating Events Responsibly

An error in a decoder, TLS handler, or business handler can trigger `exceptionCaught(...)` at the appropriate context. A handler can handle the error locally or propagate it:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        // Consider sending a protocol error reply if connection is still valid.
        ctx.close();
    } else {
        ctx.fireExceptionCaught(cause); // Downstream error handler decides.
    }
}
~~~

Never swallow errors and keep processing as if protocol state remained valid. Also avoid logging full payloads, auth tokens, or decrypted TLS content to prevent leaking sensitive data.

When overriding adapter callbacks, explicitly decide whether an event needs forwarding. For instance, handling initialization in `channelActive` while **forgetting `ctx.fireChannelActive()`** can starve downstream handlers of the event. Conversely, calling `ctx.pipeline().fireChannelRead(msg)` inside `channelRead` restarts propagation from head, feeding the message back to the same handler and causing an infinite loop. Use `ctx.fireChannelRead(msg)` to continue forward from the current context.

### When Is Stopping Propagation Intentional?

- An authentication handler receives an invalid message and **consumes** it (following release rules) before it reaches business logic.
- A protocol control handler consumes a user event meant solely for it.
- A business handler receives a decoded `String` and produces a reply, with no need to push the message further.
- An error handler closes the connection per policy without propagating an already-handled error.

Stopping propagation intentionally is valid; stopping due to forgetting to forward causes lost events or leaked messages.

## 15. Diagnostic Table of Common Errors

| Symptom | Likely Cause | How to Inspect and Fix |
| --- | --- | --- |
| `UnsupportedMessageTypeException` or nothing written out | `ctx.write(...)` bypassed an encoder placed after business; outbound message was not converted to `ByteBuf`. | Inspect pipeline order; place encoder before the handler calling `ctx.write`, or intentionally write from `channel.write`. |
| Inbound never reaches later handlers | Handler overrode `channelRead` without calling `ctx.fireChannelRead(msg)`. | Add forwarding or intentionally consume/release the message. |
| `IllegalReferenceCountException` | Double release, using `ByteBuf` after auto-release, or passing async without `retain()`. | Check `SimpleChannelInboundHandler`, reference counts, and buffer ownership. |
| Warning `LEAK: ByteBuf.release() was not called` | Handler received and held `ByteBuf` without forwarding/releasing; async task abandoned. | Trace the pipeline, use `finally`, or enforce clear cleanup contracts. |
| Client closed yet future never completes | Outbound handler swallowed `write` without forwarding or failing the promise. | Forward `ctx.write(msg, promise)` or release message and fail the promise. |
| Client A's handler state affects Client B | Shared handler with unsafe mutable state. | Instantiate handler per Channel or use `@Sharable` properly with thread-safe state. |
| Low CPU yet all connections respond slowly | Handler blocking the EventLoop waiting on external I/O or long work. | Measure callback durations, offload blocking work, bound queues, and throttle reads. |
| `channelActive` never reaches business | Preceding handler swallowed the event. | Verify `ctx.fireChannelActive()` forwarding and handler placement. |
| Bug appears only after reordering pipeline | Inbound/outbound traverse a different subset of handlers; codec missing or wrong direction. | Print actual order via `pipeline.names()` and trace from the event origin. |
| No reply even though inbound test succeeded | `EmbeddedChannel` read the wrong queue or forgot to flush. | Check `readOutbound()`, `writeAndFlush()`, and encoder handlers. |

## 16. Practice and Self-Assessment Questions

**Scenario A — Two encoder positions:** A pipeline has the order `decoder → business → encoder`. Inside business, calling `ctx.writeAndFlush("ok\n")` fails trying to send a `String`. Explain why, fix the order to `decoder → encoder → business`, and use `EmbeddedChannel` to prove the outbound item is a `ByteBuf` containing `ok\n`.

**Scenario B — Broadcasting ByteBuf:** An inbound message must be sent to 3 Channels. You cannot reuse a `ByteBuf` with `refCnt=1` without clear ownership rules. Choose appropriate allocation/copying or `retainedDuplicate()`/`retain()` per write, and verify every reference is released even if one Channel closes early.

**Scenario C — Stateful authentication handler:** Each connection maintains an `authenticated` flag, timeout deadline, and client ID. Design creating a fresh handler per Channel or storing state on `Channel.attr`, forwarding `channelRead` to business only after authentication succeeds. Blocked messages must be released if reference-counted.

**Scenario D — Writability notification:** The server receives `channelWritabilityChanged` with `isWritable()==false`. Describe how to pause the producer or pause reads, cap the business queue, and re-enable once the write buffer drains, without losing events by forgetting `ctx.fireChannelWritabilityChanged()`.

**Review questions:**

1. **How does `ChannelHandler` differ from `ChannelHandlerContext`?** Handler is the processing behavior; context is a specific slot of a handler in a pipeline, carrying Channel, executor, and event propagation APIs.
2. **Why can `ctx.writeAndFlush(...)` differ from `ctx.channel().writeAndFlush(...)`?** Because they start outbound traversal from different positions.
3. **When an inbound handler forwards a `ByteBuf`, who releases it?** The handler that finally receives and consumes it, or the appropriate codec/tail mechanism; the forwarding handler must not release it again.
4. **Why does `SimpleChannelInboundHandler<ByteBuf>` typically need `retain()` when echoing the same message?** Because it auto-releases the inbound message after the callback while outbound still needs a reference.
5. **Does `@Sharable` automatically make a handler thread-safe?** No; the author must ensure mutable state and shared resources are thread-safe.
6. **Should you call `ChannelFuture.sync()` inside `channelRead`?** No; it can block or error on the EventLoop—use listeners/callbacks instead.
7. **What does `EmbeddedChannel` verify?** Pipeline logic, codecs, handlers, and ownership without opening sockets; it does not replace transport, TLS, or real load integration tests.

**Completion criteria:** You can draw both inbound/outbound paths accurately, identify which handlers receive a `ctx.writeAndFlush(...)` call, build a pipeline with codecs, verify results via `EmbeddedChannel`, and clearly explain who is responsible for releasing data at each step.

## 17. References

- [Netty — `ChannelHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.html): handler contracts, lifecycle callbacks, and sharing rules.
- [Netty — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): context accessors, event propagation, and outbound operations.
- [Netty — `ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): inbound/outbound ordering, `addLast`, `replace`, and `remove`.
- [Netty — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html) and [`ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html): event types.
- [Netty — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html): auto-release and reference counting.
- [Netty — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): pipeline testing without network connections.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): pipeline, handler, and TCP server examples.

Understanding `ChannelHandler` and `ChannelHandlerContext` is the foundation for extending Netty safely: codecs guarantee message boundaries, pipelines route processing, contexts determine propagation direction, EventLoops drive I/O progress, and the application owns state, resources, TLS, and backpressure.
