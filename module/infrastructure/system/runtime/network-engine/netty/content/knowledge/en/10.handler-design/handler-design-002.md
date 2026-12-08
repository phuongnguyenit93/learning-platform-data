# SimpleChannelInboundHandler and Accepted Message Types

## 1. Why Does Message Type Shape Handler Design?

In the **Handler Design** chapter, a very practical question when building a Netty server is: *"If the handler only processes `String`, why is `ByteBuf` on the wire? Does the handler decode it automatically? And who releases the data once processing finishes?"*

`SimpleChannelInboundHandler<I>` is a base class for **an inbound handler that only cares about messages of type `I`**. It provides two important behaviors:

1. **Inbound type filtering:** messages matching type `I` are routed to `channelRead0(ctx, I msg)`; messages **not matching** are forwarded to the next inbound handler.
2. **Lifecycle management for accepted input:** by default, after `channelRead0` completes, the handler automatically invokes release for the input message it handled.

In module **RUNTIME_NETWORK_ENGINE_NETTY**, this ties directly to `EventLoop`, `Channel`, `ChannelPipeline`, TCP/UDP codecs, `ByteBuf`, reference counting, TLS, backpressure, and `EmbeddedChannel` testing. A handler that picks the right type and manages ownership properly avoids *undecoded message*, *memory leak*, and *use-after-release* bugs.

After this lesson, you should be able to:

- Explain accurately what `SimpleChannelInboundHandler<String>` receives and what it does **not** receive.
- Distinguish `SimpleChannelInboundHandler<I>` from `ChannelInboundHandlerAdapter`.
- Predict `channelRead` behavior when a message matches or does not match the type.
- Use `autoRelease`, `retain()`, `copy()`, and `ReferenceCountUtil.release()` with proper lifecycle ownership.
- Design TCP, UDP, HTTP, and WebSocket pipelines with clear message types at each layer.
- Test dispatch, forwarding, and reference counts using `EmbeddedChannel`.

## 2. At Which Layer Does `SimpleChannelInboundHandler<I>` Operate?

### 2.1. The Java Message Type Differs from Wire Bytes

TCP provides only a **byte stream**. When Netty receives data, the initial message is typically a `ByteBuf`. For business logic to receive a `String`, a decoder must sit before the handler:

```mermaid
flowchart LR
    A["TCP socket<br/>byte stream"] --> B["Raw ByteBuf"]
    B --> C["LineBasedFrameDecoder"]
    C --> D["Single-frame ByteBuf"]
    D --> E["StringDecoder UTF-8"]
    E --> F["String"]
    F --> G["SimpleChannelInboundHandler<String>"]
    G --> H["Business processing and response"]
```

`SimpleChannelInboundHandler<String>` **does not automatically convert a `ByteBuf` into a `String`**. It only inspects **the Java object arriving at its position**. If the pipeline lacks `StringDecoder` or orders handlers incorrectly, the message may still be a `ByteBuf` and will **not be handled** by `channelRead0(ctx, String)`.

For UDP, the message can be a `DatagramPacket`. For HTTP, after codecs/aggregators, the message can be `HttpRequest`, `HttpContent`, or `FullHttpRequest`. For WebSocket, it can be `TextWebSocketFrame` or `BinaryWebSocketFrame`. **The generic type must match the type emitted by upstream handlers.**

### 2.2. Syntax and Role

Example handler that only processes strings:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoStringHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        ctx.writeAndFlush("ECHO:" + message + "\n");
    }
}
```

Here:

- `<String>` is **the message type accepted by the handler**, not the Channel type.
- `channelRead0(...)` runs only when the input is accepted by `acceptInboundMessage(...)`.
- Because the handler processes `String` (which does not implement `ReferenceCounted`), auto-release on `String` effectively has nothing to release.
- `ctx.writeAndFlush(String)` requires an **outbound encoder** such as `StringEncoder` closer to HEAD relative to this handler's context when writing to a real TCP socket.
- The handler runs on the executor attached to its context; when no separate executor is assigned, on an NIO server this is typically the Channel's `EventLoop`. Do not invoke blocking JDBC, `Thread.sleep()`, or `Future.get()` here.

### 2.3. Characteristics of Type `I`

Type `I` defines **the handler's acceptance scope**:

| Handler | Accepted message examples | Non-matching messages |
| --- | --- | --- |
| `SimpleChannelInboundHandler<String>` | `String` | `ByteBuf`, `Integer`, `DatagramPacket` |
| `SimpleChannelInboundHandler<ByteBuf>` | Objects implementing `ByteBuf` | `String`, `FullHttpRequest` |
| `SimpleChannelInboundHandler<FullHttpRequest>` | `FullHttpRequest` and conforming implementations | Plain `HttpRequest`, standalone `HttpContent` |
| `SimpleChannelInboundHandler<DatagramPacket>` | Conforming `DatagramPacket` | Raw `ByteBuf`, `String` |
| `SimpleChannelInboundHandler<WebSocketFrame>` | Subtypes of `WebSocketFrame` | `HttpRequest`, `String` |
| `SimpleChannelInboundHandler<TextWebSocketFrame>` | `TextWebSocketFrame` | `BinaryWebSocketFrame` |

Netty checks **type relationships at runtime**, not by matching class names as strings. When `I` is an interface or superclass, objects of a matching subtype are still accepted. For example, a handler accepting `WebSocketFrame` can receive multiple frame types; one accepting specifically `TextWebSocketFrame` will not implicitly receive binary frames.

## 3. Dispatch Mechanism: `channelRead`, `acceptInboundMessage`, and `channelRead0`

### 3.1. Processing Flow in the Base Class

Conceptually, `SimpleChannelInboundHandler<I>` performs logic equivalent to:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    boolean release = true;
    try {
        if (acceptInboundMessage(msg)) {
            // Cast matching msg to I and invoke the business callback.
            channelRead0(ctx, (I) msg);
        } else {
            // This handler does not accept it: pass to next inbound handler.
            release = false;
            ctx.fireChannelRead(msg);
        }
    } finally {
        if (autoRelease && release) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

This is **conceptual code illustrating the principle**, not a verbatim copy of a specific Netty version's implementation. Key mechanics to remember:

1. Netty invokes `channelRead(ctx, Object msg)` along the inbound path.
2. `acceptInboundMessage(msg)` checks whether the handler accepts the object's type.
3. **If matched:** runs `channelRead0(ctx, I msg)`.
4. **If unmatched:** calls `ctx.fireChannelRead(msg)` so downstream handlers have a chance to process it; this handler **does not release** the forwarded message.
5. **If matched and auto-release is enabled:** after the callback (even on the exception path), releases the input reference according to `ReferenceCountUtil.release` semantics.

**Most common misconception:** an unmatched message is **not automatically dropped or released by `SimpleChannelInboundHandler`**. It is forwarded. If it reaches the end of the pipeline unhandled, Netty may log an unhandled message and release it if reference-counted under pipeline mechanics; that still represents a data-flow design bug if the application expected the handler to process it.

### 3.2. Decision Diagram

```mermaid
flowchart TD
    A["channelRead(ctx, Object msg)"] --> B{"acceptInboundMessage(msg)?"}
    B -->|Yes| C["channelRead0(ctx, I msg)"]
    C --> D{"autoRelease?"}
    D -->|true, default| E["ReferenceCountUtil.release(msg)"]
    D -->|false| F["Handler/consumer manages ownership itself"]
    B -->|No| G["ctx.fireChannelRead(msg)"]
    G --> H["Next inbound handler"]
```

Do not infer from a handler declaring `<String>` that **every message flowing through the pipeline is a String**. `Object` is the common input signature of `channelRead`; the handler simply selects a specific subset of messages.

### 3.3. When Should You Override `acceptInboundMessage`?

In most cases you **do not need to override it**: generic `I` already expresses the type to handle. If a handler needs to filter by an additional application condition, you can override it and combine with the original type check:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    public boolean acceptInboundMessage(Object msg) throws Exception {
        return super.acceptInboundMessage(msg)
                && ((String) msg).startsWith("CMD:");
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String cmd) {
        ctx.writeAndFlush("ACCEPTED:" + cmd + "\n");
    }
}
```

If the input is a `String` that does **not** start with `CMD:`, the handler forwards it as an unaccepted message. Therefore, there must **be a downstream handler that processes remaining messages** or intentionally terminates handling at a defined point. If you want to **reject and discard** a malformed request, choose an explicit strategy to consume, report an error, and release; merely returning `false` does not send an error to the client.

Do not override `acceptInboundMessage` to always return true without checking the type, because `channelRead0(ctx, String)` could receive a non-String object via casting, causing a `ClassCastException`. Filtering must uphold the contract of type `I`.

### 3.4. Runtime Generics: Things to Watch Out For

Netty uses a type matcher mechanism to resolve the generic parameter of a concrete handler. The simplest and most predictable approach is declaring a **concrete subclass**:

```java
public final class PingHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String msg) {
        // Accepts String only.
    }
}
```

Using an anonymous class with a concrete generic type is also clear:

```java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Processes ByteBuf.
    }
};
```

Conversely, a structure like `class GenericHandler<T> extends SimpleChannelInboundHandler<T>` instantiated via `new GenericHandler<String>()` can prevent runtime inference of `T` from working as expected due to **type erasure**. Use concrete closed-type subclasses or a Netty-API-compatible constructor/matcher when deeper generic designs are needed. Do not use the raw type `SimpleChannelInboundHandler`, as it forfeits type safety.

## 4. Distinguishing from `ChannelInboundHandlerAdapter`

These two classes are both common, but **are not mechanically interchangeable**.

| Criterion | `SimpleChannelInboundHandler<I>` | `ChannelInboundHandlerAdapter` |
| --- | --- | --- |
| How messages are received | Filters by type `I` and invokes `channelRead0`. | Receives `Object` in `channelRead`. |
| On type mismatch | Automatically forwards via `fireChannelRead`. | Handler decides logic; adapter default forwards. |
| When accepted and handled | Can auto-release input (default true). | Does **not** auto-release input once overridden and consumed. |
| Forwarding messages | Must pay attention to `retain()` if accepted reference-counted input auto-releases. | If forwarding ownership via `fireChannelRead(msg)`, do not release again. |
| Best suited for | Terminal consumer of a specific message type, protocol handlers. | General logging/filtering, handlers managing multiple types and ownership directly. |
| Typical risk | Use-after-release when passing `ByteBuf` to async tasks. | Memory leak when consuming `ByteBuf` and forgetting to release. |

Example observer that only records metrics and forwards:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class MessageCountHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Lightweight counting/instrumentation, do not retain a reference to msg.
        ctx.fireChannelRead(msg); // Transfer ownership, do not release again.
    }
}
```

Example handler that intentionally consumes every input without forwarding:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeAndDropHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Illustrative policy: do not forward msg.
            // Lightweight processing or counting discarded message types.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

If you forget `ReferenceCountUtil.release(msg)` in the second example, reference-counted data can leak. If you add a release in the first example after `fireChannelRead`, the downstream consumer can receive an already-released buffer.

## 5. TCP Server Example: From ByteBuf to String and Typed Processing

### 5.1. Pipeline Model

With a TCP line protocol, each message is terminated by a newline `\n`:

```text
HEAD
  LineBasedFrameDecoder(8192)       ByteBuf -> single-line ByteBuf
  StringDecoder(UTF-8)             ByteBuf -> String
  StringEncoder(UTF-8)             String  -> ByteBuf (outbound)
  EchoStringHandler                receives String, replies String
TAIL
```

**Inbound** travels from HEAD to TAIL; **outbound** travels from the write location backward toward HEAD. Here `StringEncoder` sits before `EchoStringHandler`, so `ctx.writeAndFlush(String)` from the handler hits the encoder as it travels back up the pipeline.

### 5.2. Complete TCP Echo Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TypedEchoServer {

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            ctx.writeAndFlush("ACK:" + message + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192)
                        );
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(new EchoHandler());
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()               // Only on main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:8080");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) listener.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

When a TCP client sends UTF-8 bytes `hi\n`, the pipeline produces `String "hi"` for `EchoHandler`, which sends `ACK:hi\n`. If the client sends `h` and then `i\n` in two TCP chunks, `LineBasedFrameDecoder` waits for the full delimiter before `StringDecoder` emits the string.

**Demo limitations:** runs on loopback only, with no TLS, authentication, in-flight request limits, idle timeouts, or overload protection for slow producers/consumers. `LineBasedFrameDecoder(8192)` caps frame size per codec configuration, but does not replace connection, queue, and memory quotas. Do not place blocking JDBC, `Thread.sleep()`, or `ChannelFuture.sync()` inside `EchoHandler`.

### 5.3. What Happens When StringDecoder Is Missing?

Remove `StringDecoder` while keeping `EchoHandler extends SimpleChannelInboundHandler<String>`:

```text
TCP bytes -> LineBasedFrameDecoder -> ByteBuf
                                    |
                                    +-> EchoHandler<String>
                                            Type mismatch.
                                            Forwards to next handler.
```

Then `channelRead0(ctx, String)` **never runs**. This is neither a UTF-8 error nor evidence that TCP failed to receive bytes; it is a **Java type mismatch at the handler entry point**. If there is no handler downstream, the pipeline tail handles the unconsumed message according to Netty policy. You must **add the decoder or change the generic type and handler logic**, never force-cast `(String) msg`.

## 6. Auto-release and ReferenceCounted: Input Ownership Rules

### 6.1. Default `autoRelease = true`

The standard constructor of `SimpleChannelInboundHandler<I>` enables auto-release. Once the handler **accepts** a message and `channelRead0` finishes, Netty executes the equivalent of `ReferenceCountUtil.release(msg)`.

- For `String`, the release call has no effect because `String` does not implement `ReferenceCounted`.
- For `ByteBuf`, if no other valid references are held, `refCnt` drops to 0 and the buffer **must no longer be accessed**.
- For `DatagramPacket`, `FullHttpRequest`, or `WebSocketFrame` with reference-counted contents, releasing the wrapper can release the underlying byte content per the message type's contract.
- If `channelRead0` throws an exception, auto-release of the accepted input still executes via the base class's `finally` path.

Thus, **auto-release applies to the accepted input object**; it does not close the Channel, close the TCP connection, or release all application-allocated buffers.

### 6.2. Ownership Sequence Diagram

```mermaid
sequenceDiagram
    participant P as Pipeline
    participant H as SimpleChannelInboundHandler<ByteBuf>
    participant N as Next handler / outbound
    P->>H: channelRead(ByteBuf refCnt=1)
    H->>H: acceptInboundMessage = true
    H->>H: channelRead0(ctx, msg)
    alt consumed only at H
        H->>H: process within callback
        Note over H: Callback finishes
        H->>H: autoRelease -> refCnt=0
    else forward msg to N
        H->>H: msg.retain() -> refCnt=2
        H->>N: fireChannelRead(msg) or writeAndFlush(msg)
        Note over H: Callback finishes
        H->>H: autoRelease -> refCnt=1
        Note over N: N is responsible for forwarding/releasing the remaining reference
    end
```

**A Java variable holding a `ByteBuf` does not hold a new reference count.** `ByteBuf other = msg` does not increment `refCnt`; if the message must outlive the callback, you must copy or retain according to your ownership design.

### 6.3. Ownership Contract by Case

| Handler & message received | Action | Who releases? |
| --- | --- | --- |
| `SimpleChannelInboundHandler<String>` accepts String | Reads string and replies | Auto-release is a no-op for String. |
| `SimpleChannelInboundHandler<ByteBuf>` accepts ByteBuf, reads only in callback | Does not forward | Base class auto-releases input after callback. |
| `SimpleChannelInboundHandler<ByteBuf>` accepts and forwards same buffer | `ctx.fireChannelRead(msg.retain())` | Base class releases original reference; downstream consumer releases retained reference. |
| `SimpleChannelInboundHandler<ByteBuf>` accepts and echoes same buffer | `ctx.writeAndFlush(msg.retain())` | Base class releases inbound; outbound pipeline/receiver takes over remaining reference. |
| `SimpleChannelInboundHandler<String>` receives mismatched ByteBuf | Auto-forwards without calling `channelRead0` | Downstream handler or tail owns it; current handler does **not** release. |
| `ChannelInboundHandlerAdapter` consumes ByteBuf without forwarding | Processes and drops | Current handler must release via `ReferenceCountUtil.release`. |
| `SimpleChannelInboundHandler<ByteBuf>(false)` consumes ByteBuf | Auto-release disabled | Handler itself must release or transfer ownership per contract. |

### 6.4. Disabling autoRelease When Actually Needed

The constructor allows passing `false`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ManuallyReleasingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManuallyReleasingHandler() {
        super(false); // Do not auto-release accepted input.
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            int size = msg.readableBytes();
            // Process ByteBuf completely inside the callback.
        } finally {
            msg.release();
        }
    }
}
```

Disabling auto-release **does not make a ByteBuf live forever**; it transfers full release responsibility to application code. When using `super(false)`, you must account for every success, exception, task rejection, and forwarding branch. Do not disable this mode merely because you do not understand why a buffer was freed: clarify ownership first.

## 7. Forwarding Messages from `channelRead0`: When Is retain Needed?

A `SimpleChannelInboundHandler<I>` is typically a terminal consumer. Sometimes, however, a handler wants to inspect and pass an accepted message to the next handler.

### 7.1. Incorrect Forwarding: Message May Be Released After Callback

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    // WRONG: base class will auto-release input when callback returns.
    ctx.fireChannelRead(msg);
}
```

If a downstream handler processes the message asynchronously, it may hit a buffer already at `refCnt=0`. Even if it appears to work in simple tests, this **violates the ownership contract** and creates schedule-dependent bugs.

### 7.2. Correct Forwarding: Retain a Reference for the Next Receiver

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
}
```

- `retain()` increments `refCnt` from 1 to 2 in the normal case.
- `fireChannelRead(...)` transfers ownership of the additional reference to the next inbound handler.
- After the callback, the base class auto-releases the input reference, bringing `refCnt` back to 1.
- The receiving handler must forward, consume and release, or validly transfer ownership; otherwise it leaks.

**Important distinction:** when a message **does not match `I`**, `SimpleChannelInboundHandler` forwards it automatically **without auto-releasing it**; thus you do not need to retain manually just to "fix" this default forwarding path.

### 7.3. Echoing a ByteBuf Outbound

```java
public final class EchoBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {
        // Keep one reference alive for outbound.
        ctx.writeAndFlush(inbound.retain());
    }
}
```

Here `ctx.writeAndFlush` sends data from the current context **toward HEAD** through upstream outbound encoders. If encoders or `SslHandler` are needed, ensure they sit along that outbound path; `ctx.channel().writeAndFlush` starts from TAIL and may pass through additional outbound handlers behind the context.

Do not call `inbound.release()` an extra time in the default callback, because the base class automatically releases the inbound reference. With `EmbeddedChannel`, when a test retrieves an outbound buffer via `readOutbound()`, the test itself must release that buffer after use.

## 8. Retaining Messages for Asynchronous Work: Copy or Retain

This is where `IllegalReferenceCountException` appears most frequently.

### 8.1. Anti-Pattern: Submitting Input to an Executor Without Retaining Ownership

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> parseAndStore(msg)); // WRONG!
}
```

The callback returns quickly and the base class releases the accepted message. The worker may run later and touch memory it no longer owns.

### 8.2. Simple Approach: Copy Data with an Independent Lifetime

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot); // Does not advance readerIndex.

    try {
        workers.execute(() -> {
            // Snapshot is independent of the inbound ByteBuf lifecycle.
            // This work runs on a bounded worker executor.
            try {
                String result = blockingLookup(snapshot);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(result + "\n");
                    }
                });
            } catch (Exception error) {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush("ERROR\n");
                    }
                });
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        ctx.close();
    }
}
```

This is a **methodological snippet**: `workers` is a **bounded-queue** executor, and `blockingLookup(byte[])` plus the `String` response encoder must be supplied by the application. Production code must also handle executor shutdown, request deadlines, timeouts, out-of-order completions, per-client queue caps, and write failures. Calls to `ctx.executor().execute` should be guarded when the executor is shutting down. Never use `Thread.sleep()` or `Future.get()` inside `channelRead0`.

Pros: no need to hold `ByteBuf` across callbacks; cons: heap allocation and copy cost. Enforce a **frame size limit** before copying.

### 8.3. Retaining to Avoid Copies When Ownership Is Clear

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release();
        ctx.close();
    }
}
```

`retainedDuplicate()` creates a view with independent indices that **shares the underlying memory** and increments the reference count. It does not guarantee safety if multiple threads concurrently mutate the shared bytes. The receiver must release exactly once per owned reference, including on failure paths. If multiple requests on one connection are processed in parallel by an executor, **response ordering** must be handled when required by the protocol.

### 8.4. Do Not Use Auto-release as a Backpressure Mechanism

Auto-release only frees **the input the handler just processed**; it does not limit task queues, pending messages, outbound bytes, or application-copied memory. When producers outpace consumers, you need admission control, bounded queues, in-flight limits, timeouts, and reactions to `Channel.isWritable()`.

## 9. Specific Message Types in TCP, UDP, HTTP, and WebSocket

### 9.1. TCP: ByteBuf and Message Framing

In a TCP pipeline:

```text
TCP socket
  -> ByteBuf from transport
  -> LengthFieldBasedFrameDecoder
  -> Single-frame ByteBuf (header stripped if configured)
  -> MessageToMessageDecoder<ByteBuf> or StringDecoder
  -> String / Request object
  -> SimpleChannelInboundHandler<Request>
```

TCP **does not preserve message boundaries**. A single `channelRead` can receive half a frame or two concatenated frames; therefore `String` or `Request` handlers must not infer boundaries from raw byte chunks alone. An upstream decoder prevents short header reads, reading past `readableBytes`, and unbounded allocations.

For a binary protocol, you can write a `MessageToMessageDecoder<ByteBuf>` that turns a frame into a `Request`, followed by `SimpleChannelInboundHandler<Request>`. If `Request` retains a `ByteBuf` rather than copying the payload, the decoder must transfer ownership properly; avoid letting the decoder release the input while `Request` points to freed memory.

### 9.2. UDP: Receiving DatagramPacket, Not Automatic Strings

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpEchoHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        String message = packet.content()
            .toString(StandardCharsets.UTF_8);

        // Response uses an INDEPENDENT buffer so input auto-releases safely.
        ByteBuf response = ctx.alloc().buffer();
        response.writeCharSequence("ACK:" + message,
                                   StandardCharsets.UTF_8);
        ctx.writeAndFlush(
            new DatagramPacket(response, packet.sender())
        );
    }
}
```

`DatagramPacket` contains `content(): ByteBuf` and an address. The input packet is auto-released by the default handler after the callback; the response allocates a new buffer and transfers ownership outbound. UDP has no TCP accept or stream framing; datagrams carry their own boundaries but **do not guarantee delivery, ordering, or deduplication**.

Simply declaring `SimpleChannelInboundHandler<String>` on a UDP channel without an appropriate decoder will not automatically extract strings from `DatagramPacket`.

### 9.3. HTTP: FullHttpRequest Requires an Appropriate Codec/Aggregator

```text
TCP socket -> HttpServerCodec -> HttpRequest + HttpContent chunks
           -> HttpObjectAggregator(maxContentLength)
           -> FullHttpRequest
           -> SimpleChannelInboundHandler<FullHttpRequest>
```

A `SimpleChannelInboundHandler<FullHttpRequest>` receives a **full request** only when the pipeline produces that type; it does not aggregate chunks on its own. `HttpObjectAggregator` simplifies the API but can increase per-connection buffered memory; set a sensible `maxContentLength`. For large bodies or streaming, design handlers that process `HttpContent` chunk by chunk and manage reference counts accordingly.

`FullHttpRequest` is a reference-counted message. The code below reads the body **only inside the callback**, so no retain is required:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    int bodyBytes = request.content().readableBytes();
    // Parse and validate with bounds; build an independent FullHttpResponse.
    // Do not keep request.content() beyond the callback without retaining/copying.
}
```

When creating a new `FullHttpResponse` with a `ByteBuf` body, the response transfers ownership to the outbound pipeline via `writeAndFlush`. If offloading request content, manage the lifetime of `request` or `request.content()` before the callback ends.

### 9.4. WebSocket: Frame Subtypes Determine Handler Matching

After an HTTP upgrade, the pipeline can emit `WebSocketFrame` subtypes:

- `TextWebSocketFrame` carries text payloads.
- `BinaryWebSocketFrame` carries binary bytes.
- `PingWebSocketFrame`, `PongWebSocketFrame`, and `CloseWebSocketFrame` carry control semantics.
- Certain Netty WebSocket handlers handle control frames or fragmentation in the pipeline; the application must obey protocol contracts rather than assuming every frame is text.

Example handler for text only:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class TextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        // frame.text() accesses the frame content within the callback.
        ctx.writeAndFlush(new TextWebSocketFrame(
            "ACK:" + frame.text()
        ));
        // Input frame is auto-released after the callback.
    }
}
```

This handler does not directly process `BinaryWebSocketFrame`; unmatched messages are forwarded down the pipeline. Do not leave control frames without a proper handling path. If keeping `frame.content()` for an async task, retain/copy and release properly.

### 9.5. TLS Does Not Make a Handler Receive the Wrong Type on Its Own

`SslHandler` decrypts TLS and passes plaintext bytes downstream on inbound, but **does not turn application bytes into `String` or `FullHttpRequest`**. You still need the corresponding protocol decoders. `channelActive` reflects transport lifecycle, not proof that the TLS handshake succeeded; if you need to send data after handshake completion, handle `SslHandler.handshakeFuture()` or application state appropriately.

## 10. Pipeline Layout to Avoid Mismatched Types

### 10.1. Codec Order Is Part of the Type Contract

A length-prefixed TCP pipeline can be laid out as follows:

```java
// Assume ch is a SocketChannel being initialized.
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        65_540, 0, 4, 0, 4
    )
);
ch.pipeline().addLast(
    new StringDecoder(StandardCharsets.UTF_8)
);
ch.pipeline().addLast(
    new LengthFieldPrepender(4)
);
ch.pipeline().addLast(
    new StringEncoder(StandardCharsets.UTF_8)
);
ch.pipeline().addLast(
    new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            ctx.writeAndFlush("ACK:" + request);
        }
    }
);
```

Inbound: `ByteBuf` → `LengthFieldBasedFrameDecoder` → payload `ByteBuf` → `StringDecoder` → `String`.

Outbound from the handler context: `String` → `StringEncoder` → `ByteBuf` → `LengthFieldPrepender` → header-prefixed bytes → socket.

**Note two independent facts:**

1. `SimpleChannelInboundHandler<String>` filters inbound types; it does **not** decide whether an outbound encoder accepts `String`.
2. `ctx.writeAndFlush` travels **backward toward HEAD from the current context**; outbound handlers placed toward TAIL relative to the context are skipped. `channel.writeAndFlush` starts from TAIL and may traverse a different set of handlers.

The `65_540` limit in the example equals a 4-byte header + up to 65,536 bytes of payload; outbound payload checks must also be added so the protocol policy is not violated when sending.

### 10.2. A Pipeline Can Have Multiple Typed Handlers

```text
HEAD
  ProtocolFrameDecoder                  ByteBuf -> Command / Event
  SimpleChannelInboundHandler<Command>  handles Command
  SimpleChannelInboundHandler<Event>    handles Event
  FallbackInboundHandler                handles/returns error for unsupported types
TAIL
```

If the input is a `Command`, the first handler accepts and consumes it by default; the `Event` handler **does not receive it** unless the `Command` handler explicitly forwards it. If it is an `Event`, the `Command` handler forwards and the `Event` handler receives it.

**Ordering matters.** A broad handler like `SimpleChannelInboundHandler<Object>` placed before specialized handlers can accept almost every message and consume them, preventing downstream handlers from ever being invoked. Place **specialized handlers first**, fallback last, and clearly define which messages are consumed vs. forwarded.

### 10.3. Do Not Cast Directly When Netty Already Filters Types

Do not do this:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    String request = (String) msg; // Prone to ClassCastException.
}
```

Instead use a typed handler, or `instanceof` with `ChannelInboundHandlerAdapter` when multiple types must be handled with manual ownership control. Overriding `channelRead` in a subclass of `SimpleChannelInboundHandler` can **bypass the base class's entire type-filtering and auto-release logic**; do not override it unless you fully understand the contract, and if truly needed, call/preserve `super.channelRead` behavior.

## 11. EventLoop-Safe Handler Design and Shared State

### 11.1. Typed Handlers Do Not Create Dedicated Threads

`SimpleChannelInboundHandler<String>` only filters messages; it **does not allocate a thread per message**. Callbacks usually run on the Channel's `EventLoop`. One EventLoop can serve hundreds or thousands of Channels, so callbacks must be short and non-blocking.

Avoid:

- `Thread.sleep()`, `Future.get()`, `CompletableFuture.join()`, or `ChannelFuture.sync()` inside callbacks.
- Synchronous JDBC/HTTP clients or slow file I/O on the EventLoop.
- Long CPU loops, excessive synchronous logging, or contended locks.
- Unbounded queues for workers or outbound traffic when downstream is slow.

Use genuinely asynchronous APIs or a **bounded** executor for unavoidable blocking work, with deadlines, admission control, and result dispatching back to the proper context when maintaining per-channel state.

### 11.2. Can One Handler Instance Be Used by Multiple Channels?

Each `Channel` has its own `ChannelPipeline`. Typically, creating a fresh handler in `ChannelInitializer.initChannel` keeps per-connection state isolated:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(new SessionHandler());
}
```

If a handler holds mutable per-session state (e.g., `StringBuilder`, per-client request count, pending request map), **do not share the same instance** across multiple pipelines.

Netty supports `@ChannelHandler.Sharable` for handlers genuinely designed to be shared; this annotation **does not make code thread-safe by itself**. When marked sharable, a handler must hold no mutable per-channel state or must manage shared state safely. Multiple Channels can execute on multiple EventLoop threads. Generic type matching and auto-release do **not** prevent race conditions in fields.

### 11.3. Ordering When Offloading

If requests A and B on the same TCP Channel are executed in parallel on a worker pool, B may finish before A. When the protocol requires ordering, use request IDs, a per-channel sequential queue, or a bounded reorder buffer. Adding an executor does not preserve result ordering, even when inbound `channelRead0` on the EventLoop was originally ordered.

## 12. Backpressure, Resource Limits, and Error Handling

### 12.1. Auto-Release Is Not a Memory Limit

A handler can auto-release `ByteBuf` immediately after a callback yet still allocate tens of thousands of `String`s, copy payloads into `byte[]`, or enqueue outbound `ByteBuf`s in pending queues. You still need:

- Limits on frames/HTTP bodies and in-flight request counts.
- Bounded executors when offloading business work.
- `WriteBufferWaterMark`, `isWritable()`, and `channelWritabilityChanged()` for slow peers.
- Timeouts/idle handling and per-channel cleanup, including on error paths.
- Monitoring heap/direct memory, pending writes, event loop lag, p95/p99 latency, and error rates.

```mermaid
flowchart LR
    A["Inbound ByteBuf"] --> B["Frame / codec"]
    B --> C["Typed handler"]
    C --> D{"Worker/producer capacity available?"}
    D -->|Yes| E["Process and build response"]
    D -->|No| F["Throttle reads / reject / timeout"]
    E --> G["Outbound Buffer"]
    G --> H{"Channel writable?"}
    H -->|Yes| I["Flush / socket"]
    H -->|No| J["Throttle producer, bounded queue"]
```

`WriteBufferWaterMark` only signals pending outbound volume; it **does not automatically block writes or cap total direct memory**. If using `AUTO_READ=false` to throttle inbound TCP, ensure a safe re-enable mechanism. For UDP, enforce rate limiting/dropping/feedback at the protocol layer since TCP flow control does not exist.

### 12.2. Exceptions in `channelRead0`

If business logic throws an exception:

- Accepted input is still normally auto-released via the base class's `finally` path.
- The exception propagates through the pipeline's exception handling mechanism and can reach `exceptionCaught`.
- **Netty does not automatically close a Channel on every exception**; the application must define a policy: error response, close, bounded retry, or metric emission.
- Do not retain references to already-released input in error callbacks or async logging without copying the data to keep.

Simple policy example:

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    // Log safely with rate/size control; do not expose internal details to clients.
    cause.printStackTrace();
    ctx.close(); // Demo policy: terminate the failing connection.
}
```

When serving a public API, bound log volume and client-triggered errors (oversized frames, malformed input) to prevent log flooding. Do not conflate protocol parsing/framing errors with downstream infrastructure failures indiscriminately.

## 13. Testing Message Types and Auto-Release with EmbeddedChannel

`EmbeddedChannel` runs a pipeline in-memory, allowing you to push inbound messages and read outbound/inbound outputs at the ends of the pipeline without opening network ports. This is ideal for verifying **which handler accepts a message** and **`refCnt` before/after callbacks**.

### 13.1. Testing That String Is Handled and ByteBuf Is Forwarded

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;

public class TypedHandlerTest {
    @Test
    void stringIsHandledButByteBufIsForwarded() {
        AtomicInteger accepted = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String value) {
                    accepted.incrementAndGet();
                    ctx.writeAndFlush("ACK:" + value);
                }
            }
        );

        ByteBuf raw = Unpooled.copiedBuffer(
            "raw", StandardCharsets.UTF_8
        );

        try {
            channel.writeInbound("hello");
            assertEquals(1, accepted.get());
            assertEquals("ACK:hello", channel.readOutbound());
            assertNull(channel.readInbound()); // String was consumed.

            channel.writeInbound(raw); // Does not match <String>.
            assertEquals(1, accepted.get()); // channelRead0 did not increment.
            ByteBuf forwarded = channel.readInbound(); // Reached TAIL.
            try {
                assertSame(raw, forwarded); // Not auto-transformed by a decoder.
                assertEquals(1, forwarded.refCnt());
            } finally {
                forwarded.release(); // Test owns the object from readInbound().
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Explanation:

- `String` matches the type, so it is handled by `channelRead0` and the response goes into the outbound queue.
- `ByteBuf` does not match, so `SimpleChannelInboundHandler<String>` calls `fireChannelRead`; ultimately the test reads the `ByteBuf` from the inbound queue.
- The input `ByteBuf` was **not auto-released by `SimpleChannelInboundHandler`**, because the handler forwarded it. The test must release the reference retrieved via `readInbound()`.
- Without a socket or codec, `EmbeddedChannel` lets the outbound `String` remain as an object; over real TCP, `StringEncoder` is required.

### 13.2. Testing Auto-Release on Accepted ByteBuf

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ByteBufAutoReleaseTest {
    @Test
    void acceptedByteBufIsAutoReleasedAfterCallback() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    // Read only within callback, do not forward.
                    assertEquals(3, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] { 1, 2, 3 }
        );

        try {
            channel.writeInbound(input);
            assertNull(channel.readInbound());
            assertEquals(0, input.refCnt()); // Auto-released.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test does not release `input` again, because after the callback `refCnt=0`. With `SimpleChannelInboundHandler<ByteBuf>(false)`, the test must release manually or verify the handler released it to avoid leaks.

### 13.3. Testing Safe Retained Forwarding

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class RetainForwardTest {
    @Test
    void retainedReferenceSurvivesFirstHandlerAutoRelease() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] { 4, 5 });
        try {
            channel.writeInbound(input);
            ByteBuf forwarded = channel.readInbound();
            try {
                assertSame(input, forwarded);
                assertEquals(1, forwarded.refCnt());
                assertEquals(2, forwarded.readableBytes());
            } finally {
                forwarded.release();
            }
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

If the test omits `retain()` in the first handler, the remaining reference count may drop to 0 before the consumer receives the message. If the test omits `forwarded.release()`, it leaves a dangling reference that leaks.

### 13.4. Additional Tests Worth Adding

| Test case | What it verifies |
| --- | --- |
| Pipeline receives two TCP chunks of the same frame | Framing decoder accumulates until complete before emitting the typed message. |
| Single chunk contains two frames | Typed handler is invoked twice with two messages. |
| Wrong input type with a downstream handler present | Message is forwarded without loss or premature release. |
| Wrong input type with no handler accepting it | Observe tail warning/behavior to prevent leaks and mismatched assumptions. |
| Accepted input with `autoRelease` true/false | Reference counts follow the intended contract. |
| Handler receives `FullHttpRequest`/`DatagramPacket` | Wrapper and `content()` are released appropriately. |
| Async executor rejects/times out | Retained/copied buffers do not remain alive indefinitely. |
| Outbound encoder placed in wrong position | Detect write failures or unencoded messages. |
| Channel closes before async result completes | Does not emit invalid responses and cleanup is idempotent. |
| EventLoop under load | No blocking callbacks; p99 latency and pending queues measured. |

`EmbeddedChannel` does not replace socket integration tests: it does not fully simulate NIO selectors, real OS TCP packet fragmentation, retransmissions, UDP packet loss, TLS handshakes, or NIC-level backpressure. When verifying correctness over real networks, add loopback/integration tests and load tests.

## 14. Common Design Mistakes and Diagnostics

| Symptom | Possible cause | Fix direction |
| --- | --- | --- |
| `channelRead0(String)` never runs | Actual input is `ByteBuf`, missing `StringDecoder` or wrong decoder order. | Trace message types at each handler; add proper framing + decoder. |
| Broad handler swallows specialized messages | `SimpleChannelInboundHandler<Object>` placed before narrower handlers. | Put specialized handlers first or forward intentionally. |
| Input `ByteBuf` leaks | Adapter consumes without releasing or `super(false)` forgets to release. | Use `ReferenceCountUtil.release` matching ownership. |
| `IllegalReferenceCountException` after callback | Stored `ByteBuf` in async task or forwarded without `retain`/copy. | Retain a valid reference or copy before callback ends. |
| Double-release | Auto-released and manually released again in `channelRead0`. | Exactly one owner releases each reference; never release twice. |
| HTTP/UDP wrapper data corrupted after callback | Kept `request.content()` or `packet.content()` without retaining/copying. | Copy/retain first, release in consumer. |
| No response sent even though handler ran | Missing outbound encoder; `ctx.write` skipped TAIL-side encoder; forgot flush. | Check pipeline HEAD/TAIL, outbound types, and write future failures. |
| Exception occurs, Channel stays open | No `exceptionCaught`/close policy defined. | Handle errors per protocol, timeouts, and metrics. |
| Shared handler mixes sessions | Instance has mutable state shared across Channels. | Create per-channel instances or make sharable/thread-safe. |
| High p99 latency | Typed handler performs blocking I/O, heavy CPU work, or unbounded queuing. | Profile EventLoop lag, offload boundedly, add backpressure. |
| Responses arrive out of order after offload | Worker tasks complete out of arrival order. | Use request IDs, per-channel sequencing/bounded reordering. |
| UDP string handler receives no packets | Input is `DatagramPacket`, not `String`. | Use matching handler type or explicit UDP decoder. |

A short but effective debugging checklist:

1. Print/observe the **Java type** of messages entering the pipeline (with bounded logging).
2. Verify inbound decoder placement before `SimpleChannelInboundHandler<I>`.
3. Check `acceptInboundMessage` and the concrete generic `I`.
4. Observe whether messages are forwarded or consumed by handlers.
5. For reference-counted types, inspect `refCnt()` at receive, handoff, and release points.
6. Check offload code, exceptions, shutdown, and Channel closure timing.
7. Check outbound types, `ctx.write` paths, encoders, TLS, and futures.
8. Write a minimal `EmbeddedChannel` test to reproduce the behavior, then benchmark over real sockets.

## 15. Practice Exercises and Self-Check Questions

### 15.1. Exercise A — Routing Multiple Message Types

Suppose a decoder emits two object types: `Command` and `Event`. Build a pipeline:

```text
HEAD
  ProtocolDecoder
  SimpleChannelInboundHandler<Command>
  SimpleChannelInboundHandler<Event>
  FallbackHandler
TAIL
```

Requirements:

1. When the decoder emits `Command`, only the Command handler increments a counter and consumes the message.
2. When the decoder emits `Event`, the Command handler automatically forwards; the Event handler receives it.
3. When the decoder emits an unsupported type, the fallback decides to reply with an error or drop with proper cleanup.
4. Try reversing the order and adding an `Object` handler at the front of the pipeline; explain why narrower downstream handlers may never receive messages.

### 15.2. Exercise B — Proving Reference Counting

Create a `SimpleChannelInboundHandler<ByteBuf>` in three modes:

- Mode 1: read and do not forward — observe `refCnt=0` after the callback.
- Mode 2: `ctx.fireChannelRead(msg.retain())` — downstream handler receives a live reference.
- Mode 3: `super(false)` with manual release — verify no double-release.

Try adding an async task receiving the buffer. Compare the wrong case (no retain/copy) with the correct case using `retainedDuplicate()` or `copy()`. **Run intentional bugs in unit tests only**; never deploy leaks to production.

### 15.3. Exercise C — TCP, HTTP, and UDP

Design a handler accepting `String` for a TCP line protocol, one accepting `FullHttpRequest` for small-body HTTP requests, and one accepting `DatagramPacket` for UDP. For each handler, document the **preceding decoder/aggregator, Java input type, outbound type, where input is released, and payload size limits**. Use `EmbeddedChannel` to test each type and integration tests where real sockets are required.

### 15.4. Exercise D — Overload and EventLoop

Create a server accepting multiple connections where each request calls a service with simulated latency. Compare:

1. Handler blocking the EventLoop with `Thread.sleep()` (experiment only).
2. Handler copying data, submitting to a bounded executor, and handling results asynchronously.
3. Adding an in-flight request limit, timeout, and reaction to `isWritable()`.

Measure success throughput, p50/p95/p99 latency, EventLoop lag, queue depth, memory, and error rate. Explain why **choosing the right generic `I` and auto-release still do not replace backpressure**.

### 15.5. Self-Check Questions

1. Does `SimpleChannelInboundHandler<String>` automatically decode `ByteBuf` into `String`?
2. Does the handler invoke `channelRead0` on an incompatible type? Where does that message go?
3. What role does `acceptInboundMessage` play? What bugs can an incorrect override cause?
4. Why does `SimpleChannelInboundHandler<ByteBuf>` auto-release input after the callback by default?
5. When input is `String`, does auto-release free String memory the same way it does for `ByteBuf`?
6. If `ChannelInboundHandlerAdapter` consumes a `ByteBuf` without forwarding, who releases it?
7. Why is `ctx.fireChannelRead(msg)` from `channelRead0` unsafe for `ByteBuf` when auto-release is enabled?
8. How do `retain()` and `copy()` differ in memory usage, cost, and ownership?
9. Why must you not keep `FullHttpRequest.content()` past the callback without retaining/copying?
10. What data and metadata does a `DatagramPacket` contain? Is it a `String`?
11. Why does `SimpleChannelInboundHandler<TextWebSocketFrame>` not handle `BinaryWebSocketFrame` automatically?
12. Does `@Sharable` automatically make a handler's mutable state thread-safe?
13. Why does `ctx.writeAndFlush(String)` still depend on the outbound placement of `StringEncoder`?
14. If a decoder emits `Command` and `Event`, how does the order of typed handlers affect behavior?
15. Why is `EmbeddedChannel` great for testing reference counts yet unable to prove real TCP latency?

**Conclusion:** `SimpleChannelInboundHandler<I>` simplifies design by **accepting only messages matching type `I`** and running `channelRead0`. However, that simplicity relies on an important contract: **messages must be decoded to the right type first, accepted inputs are normally auto-released, mismatched inputs are forwarded, and any retained reference must have a clear owner/releaser**. Combining typed handlers with properly ordered pipelines, non-blocking EventLoops, and bounded backpressure is the foundation for safe, testable, and stable Netty services.
