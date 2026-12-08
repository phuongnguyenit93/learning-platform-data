# fireChannelRead and Inbound Forwarding Responsibility

## 1. Problem: Handler Reads Data, Yet Downstream Handlers Never Run

In a Netty TCP server, you configure a pipeline:

```text
FrameDecoder → StringDecoder → LoggingHandler → BusinessHandler
```

The server receives data; logs in `LoggingHandler` show a valid message, yet `BusinessHandler` is never invoked. The observing handler's code might look like this:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("Received message: " + msg);
    // Forgot to forward the message.
}
```

This is not necessarily a socket, `EventLoop`, TCP framing, or decoder bug. **When overriding `channelRead`, the handler is responsible for deciding whether the inbound message should be forwarded to downstream handlers.** If it is not forwarded, the event stops at the current handler.

Proper fix:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("Received message: " + msg);
    ctx.fireChannelRead(msg); // Forward to the next inbound handler.
}
```

Although it adds just one line, this change ties into critical architectural decisions: `ByteBuf` ownership, dropping invalid messages, propagating inbound events, and avoiding duplicate delivery of the same reference.

In module `RUNTIME_NETWORK_ENGINE_NETTY`, the topic **“fireChannelRead and Inbound Forwarding Responsibility”** belongs to the **Pipeline** chapter. You will apply this knowledge when building asynchronous clients/servers, arranging `ChannelHandler`s, implementing codecs, TLS, TCP/UDP, managing reference counting and backpressure, and testing behavior with `EmbeddedChannel` without blocking the event loop.

## 2. Basic Model: ChannelPipeline and ChannelHandlerContext

Each `Channel` has one `ChannelPipeline`. The pipeline contains `ChannelHandlerContext` instances in registration order; each context links to a handler and enables Netty to dispatch events.

Concepts to distinguish:

| Component | Responsibility |
| --- | --- |
| `Channel` | Represents a TCP connection, UDP endpoint, or an I/O channel |
| `ChannelPipeline` | Maintains the chain of handlers and event propagation paths |
| `ChannelHandler` | Component handling inbound events, outbound operations, or both |
| `ChannelHandlerContext` | Positional context of a handler inside the pipeline; enables event forwarding, writing responses, and accessing the executor/channel |
| `channelRead(ctx, msg)` | Inbound callback invoked when a message is delivered to the handler |
| `ctx.fireChannelRead(msg)` | Passes the message to the **next inbound handler after the current context** |

### 2.1. Inbound and Outbound Travel in Opposite Directions

```mermaid
flowchart LR
    H["HEAD<br/>transport"] --> D["FrameDecoder<br/>inbound"]
    D --> S["StringDecoder<br/>inbound"]
    S --> L["LoggingHandler<br/>inbound"]
    L --> B["BusinessHandler<br/>inbound"]
    B --> T["TAIL"]

    T -. "outbound write / flush" .-> B
    B -.-> E["StringEncoder<br/>outbound"]
    E -.-> H
```

The diagram shows the logical flow. When the application writes a response via `ctx.writeAndFlush(...)`, the starting point and traversed outbound handlers depend on **the context's position** in the pipeline, not merely the method name.

**Inbound:** normally travels from **HEAD to TAIL**. When a handler calls `ctx.fireChannelRead(msg)`, Netty locates the next inbound handler toward TAIL.

**Outbound:** travels from **TAIL to HEAD**, or starts from the current context and moves toward HEAD, depending on whether it is called on `Channel`/`ChannelPipeline` or `ChannelHandlerContext`.

Therefore, `fireChannelRead` **does not send a message over the network**. It forwards a received event **inside the pipeline of the same channel**.

### 2.2. Example Order of Message Reception

Pipeline:

```text
HEAD
  → A: FrameDecoder
  → B: AuthenticationHandler
  → C: MetricsHandler
  → D: BusinessHandler
TAIL
```

When `A` emits a frame:

1. `A` invokes the mechanism to pass the message to the next handler, typically via `ctx.fireChannelRead(frame)` or a built-in decoder mechanism.
2. `B` receives the message and checks authentication status.
3. If valid, `B` calls `ctx.fireChannelRead(frame)`.
4. `C` records metrics and calls `ctx.fireChannelRead(frame)`.
5. `D` receives the complete message and executes business logic.

If `B` decides not to allow the message further, it can **intentionally block the message**, provided it handles the message's resource ownership properly. Accidentally forgetting to forward and intentionally blocking under control are two very different scenarios.

## 3. What Exactly Does `fireChannelRead` Do?

When calling:

```java
ctx.fireChannelRead(msg);
```

Netty passes `msg` to the **next inbound handler starting from context `ctx`**. If handlers along the way do not implement inbound, Netty skips them to find the appropriate handler.

Key points to remember:

- **Does not read more from the socket.** `fireChannelRead` forwards data *already received*, unlike `ctx.read()`, which requests further reading per channel configuration.
- **Does not send data to the peer.** To send a response, use `ctx.write(...)`, `ctx.flush()`, or `ctx.writeAndFlush(...)`.
- **Does not copy data automatically.** Typically, the exact same `msg` object is passed to the next handler. For `ByteBuf`, it may be the exact same reference-counted object.
- **Does not release `msg` at the call site.** After transferring processing ownership, the sending handler must avoid releasing or mutating the data as if it still had exclusive ownership.
- **Does not necessarily reach the final handler.** Any downstream inbound handler may process, transform, forward, or consume the message.
- **Does not guarantee each socket read yields exactly one `channelRead` in the business handler.** Codecs may accumulate bytes, emit multiple frames, or emit none.

A clear way to write an observer:

```java
public final class TraceInboundHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Observe without retaining ownership of the message.
        recordMetric(msg);
        ctx.fireChannelRead(msg);
    }

    private void recordMetric(Object msg) {
        // Avoid logging entire payloads containing sensitive data.
        System.out.println("Inbound type = " + msg.getClass().getSimpleName());
    }
}
```

Here `TraceInboundHandler` has the responsibility to *observe and forward*. It **does not** take responsibility for releasing the message, because it handed the message off to the downstream pipeline.

## 4. Three Decisions When Receiving an Inbound Message

For a handler receiving `msg`, there are three main design choices:

| Choice | Action | Resource responsibility |
| --- | --- | --- |
| **Forward** | `ctx.fireChannelRead(msg)` | Transfers ownership downstream; do not release in the sending handler |
| **Consume** | Handle message in current handler without forwarding | If reference-counted, must release per handler contract |
| **Transform** | Create a new message and forward the new message | Release input if owned; transfer output ownership appropriately |

### 4.1. Forward: Keep the Message Intact

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Example: record timestamp without keeping msg.
    lastSeenNanos = System.nanoTime();
    ctx.fireChannelRead(msg);
}
```

When using `ChannelInboundHandlerAdapter`, overriding `channelRead` like this requires **forwarding explicitly**, because the adapter's default forwarding implementation is no longer invoked once overridden.

### 4.2. Consume: Intentionally Intercept a Message

For example, a gate receives a pre-decoder `ByteBuf` and rejects oversized chunks:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class RawPayloadGate extends ChannelInboundHandlerAdapter {
    private static final int MAX_CHUNK_BYTES = 8192;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_CHUNK_BYTES) {
            ReferenceCountUtil.release(msg); // Not forwarding: must release.
            ctx.close();
            return;
        }

        ctx.fireChannelRead(msg); // Proper ownership: forward only.
    }
}
```

**Limitation of this example:** this only caps **a single inbound message delivered to the gate**, not total TCP frame size across multiple reads. To bound real frames, use a framing decoder with `maxFrameLength`, plus timeout and memory policies. The code illustrates **releasing when not forwarding**.

### 4.3. Transform: Produce a New Object

For example, a handler receives a `ByteBuf`, reads its contents, and creates a new `String` to forward:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    ByteBuf bytes = (ByteBuf) msg;
    try {
        String text = bytes.toString(StandardCharsets.UTF_8);
        ctx.fireChannelRead(text);
    } finally {
        bytes.release(); // Input consumed; output is a new String.
    }
}
```

This illustrates ownership, **not a proper UTF-8 decoder for TCP streams**. If a UTF-8 character is split across two reads, converting each `ByteBuf` to a `String` before framing can decode incorrectly. In real systems, use `ByteToMessageDecoder`/`StringDecoder` after a suitable framing decoder.

## 5. Differences Between ChannelInboundHandlerAdapter and SimpleChannelInboundHandler

The two classes differ in ownership behavior, especially for `ByteBuf`.

| Aspect | `ChannelInboundHandlerAdapter` | `SimpleChannelInboundHandler<I>` |
| --- | --- | --- |
| Commonly overridden callback | `channelRead(ctx, Object msg)` | `channelRead0(ctx, I msg)` |
| Message type filtering | Developer checks manually | Only processes messages matching type/`acceptInboundMessage` |
| Auto-release accepted messages | **No** | **Yes by default** with `autoRelease=true` |
| Forward message | `ctx.fireChannelRead(msg)` | When forwarding reference-counted input, usually needs `retain()` first |
| Suitable for | Observing, forwarding, or manual ownership handlers | Terminal handlers consuming a message once with automatic ownership cleanup |

### 5.1. ChannelInboundHandlerAdapter: Does Not Auto-Release

```java
public final class PassThrough extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg);
    }
}
```

A `ByteBuf` reaching this handler passes onward without being released here. If not forwarded, the handler must release, copy, or manage it according to contract.

### 5.2. SimpleChannelInboundHandler: Usually Auto-Releases After channelRead0

```java
public final class DiscardBytes
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        System.out.println("Consumed " + msg.readableBytes() + " bytes");
        // Default autoRelease=true: no manual msg.release() needed.
    }
}
```

After `channelRead0` returns, the base class auto-releases the accepted message. If you manually call `msg.release()` inside that callback while leaving auto-release enabled, you risk a **double release**.

### 5.3. Forwarding from SimpleChannelInboundHandler: Needs an Extra Reference

**Wrong for reference-counted messages:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
    // After callback, SimpleChannelInboundHandler may auto-release msg,
    // while downstream handlers assume they own it.
}
```

**Correct when keeping default autoRelease:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // retain(): +1 ref; auto-release in current handler: -1 ref.
    // Downstream pipeline still holds one valid reference.
}
```

You may use `retainedDuplicate()` or `retainedSlice()` when passing a suitable view, but keep in mind they **share backing memory** with the original buffer. If downstream mutates content while upstream still uses it, create an independent copy when needed.

When the message is a `String` or an object not implementing `ReferenceCounted`, auto-release normally has no effect on that object's memory. Still, the discipline of forwarding once and not mutating objects after handing off ownership remains useful.

### 5.4. What If SimpleChannelInboundHandler Does Not Match the Type?

A handler of type `SimpleChannelInboundHandler<String>` does not receive every object in `channelRead0`. By the base class's filtering logic, unaccepted messages are forwarded to the next handler. This detail matters when a pipeline carries multiple message types such as HTTP requests/chunks or a protocol with both control and data frames.

Do not use `SimpleChannelInboundHandler<T>` under the false assumption that every object passing through the pipeline is automatically released by it.

## 6. Inbound Traversal Through Decoders and Pipeline

In TCP, received bytes can be split or coalesced independently of message boundaries. `ByteToMessageDecoder` and subclasses built on it accumulate inbound bytes and emit complete messages; each message is typically dispatched downstream via a mechanism equivalent to `fireChannelRead`.

Example pipeline:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new InboundMetricsHandler(),
    new CommandGateHandler(),
    new ReplyHandler(),
    new StringEncoder(StandardCharsets.UTF_8)
);
```

**Ordering note:** if `ReplyHandler` calls `ctx.writeAndFlush(String)`, `StringEncoder` must sit **ahead of ReplyHandler on the outbound path** to be visited. The snippet above places the encoder after ReplyHandler, so it will be skipped when called via context; that layout is **incorrect**. Correct pipeline:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),            // Inbound: ByteBuf -> frame
    new StringDecoder(StandardCharsets.UTF_8),  // Inbound: frame -> String
    new StringEncoder(StandardCharsets.UTF_8),  // Outbound: String -> ByteBuf
    new InboundMetricsHandler(),                 // Inbound: observe and forward
    new CommandGateHandler(),                    // Inbound: block/forward
    new ReplyHandler()                           // Inbound: consume and reply
);
```

With this arrangement, the logical flows are:

```mermaid
sequenceDiagram
    participant S as TCP Socket
    participant F as LineBasedFrameDecoder
    participant D as StringDecoder
    participant M as MetricsHandler
    participant G as CommandGate
    participant B as ReplyHandler
    participant E as StringEncoder
    S->>F: ByteBuf "PING\\n"
    F->>D: ByteBuf frame "PING"
    D->>M: String "PING"
    M->>G: ctx.fireChannelRead("PING")
    G->>B: ctx.fireChannelRead("PING")
    B->>E: ctx.writeAndFlush("PONG\\n") - outbound
    E-->>S: ByteBuf bytes to socket
```

`LineBasedFrameDecoder` handles frame boundaries; `StringDecoder` handles UTF-8 **after framing**; subsequent handlers operate on `String`, independent of socket `channelRead` counts.

### Handler Order Reflects Type Contracts

If `CommandGateHandler` expects `String` yet is placed **before `StringDecoder`**, the actual message may be a `ByteBuf`. Unchecked casts can throw `ClassCastException` or misbehave.

Good pipeline design should document:

- What input type does the handler accept?
- What output type does it emit?
- Does it keep buffer ownership or forward it?
- Under what conditions may it drop/block a message?
- Who handles `exceptionCaught`, `channelReadComplete`, and closing the connection?

## 7. Netty 4.x Example: Observe, Filter Commands, Then Handle

This is a complete example of a TCP server using a **one UTF-8 command per line** protocol. The filter accepts only `PING` and `ECHO <text>`. Valid messages are forwarded to the business handler; other messages are consumed to return an error without reaching the business handler.

### 7.1. InboundMetricsHandler: Observe and Forward

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class InboundMetricsHandler
        extends ChannelInboundHandlerAdapter {
    private long forwardedMessages; // Each channel has its own instance.

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        forwardedMessages++;
        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Do not swallow the read-batch completion event.
        ctx.fireChannelReadComplete();
    }

    public long count() {
        return forwardedMessages;
    }
}
```

When `ChannelInitializer` creates a fresh handler per channel, `forwardedMessages` is not mixed across connections. Because the handler runs on its event loop, incrementing inside the callback does not require `AtomicLong` on that thread; if another thread reads/writes the field, thread-safety rules are required.

### 7.2. CommandGateHandler: Filter and Decide Whether to Forward

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandGateHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        boolean accepted =
            "PING".equals(line) || line.startsWith("ECHO ");

        if (!accepted) {
            // Intentionally consume a String; do not forward to business.
            ctx.writeAndFlush("ERR: unsupported command\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        ctx.fireChannelRead(line); // String is not ReferenceCounted.
    }
}
```

In this snippet, `line` is a `String`. Using `SimpleChannelInboundHandler<String>` and forwarding `String` is safe because `String` is not a reference-counted `ByteBuf`. **If `line` were replaced with `ByteBuf`, ownership handling must change**, e.g., `ctx.fireChannelRead(msg.retain())`.

### 7.3. ReplyHandler: Terminal Consumer

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ReplyHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        String reply;
        if ("PING".equals(line)) {
            reply = "PONG\n";
        } else {
            reply = line.substring("ECHO ".length()) + "\n";
        }

        ctx.writeAndFlush(reply)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // Consumed: do not call fireChannelRead(line).
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Example policy: log and close the connection.
        cause.printStackTrace();
        ctx.close();
    }
}
```

The final handler processes the command and **stops forwarding the inbound message**. That differs from InboundMetricsHandler and CommandGateHandler.

### 7.4. Installing the Handlers into the Server

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class CommandServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new InboundMetricsHandler(),
                            new CommandGateHandler(),
                            new ReplyHandler()
                        );
                    }
                });

            Channel listener = server.bind(9000).sync().channel();
            System.out.println("Server listening on port 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

This runs with a compatible Netty 4.x version when the project declares the required `netty-transport`, `netty-codec`, and `netty-handler` dependencies for the classes used.

For example, when a TCP client sends three consecutive lines:

```text
PING
ECHO hello
DELETE everything
```

Expected server replies:

```text
PONG
hello
ERR: unsupported command
```

The decoder may emit three `String` messages from **one** socket read or from several separate reads. Logic in the gate and business handler still operates on each complete message emitted by the decoder.

**Scope of example:** command filtering here only illustrates forwarding/consuming responsibility; it is not real authentication or authorization. For sensitive commands, use authentication, authorization, TLS, and proper input validation.

## 8. Do Not Call fireChannelRead Twice for the Same Message

A common bug when overriding `ChannelInboundHandlerAdapter.channelRead`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    ctx.fireChannelRead(msg);
    super.channelRead(ctx, msg); // WRONG: default implementation forwards again.
}
```

In `ChannelInboundHandlerAdapter`, the default implementation of `channelRead` forwards the event. Therefore the code above can send the **exact same message twice** downstream.

Consequences can include:

- The business handler executes business logic twice.
- The same `ByteBuf` is consumed/released twice downstream, causing `IllegalReferenceCountException`.
- Requests with side effects such as payments, business audit logs, or device state updates get duplicated.
- Observed `channelRead` counts are inflated, complicating diagnostics.

The right way is to **pick one of the two**:

```java
// Option 1: forward explicitly.
ctx.fireChannelRead(msg);

// Option 2: delegate to superclass default implementation.
super.channelRead(ctx, msg);
```

Never call both for the same event. Nor should you call both `ctx.fireChannelRead(msg)` and `ctx.pipeline().fireChannelRead(msg)`.

### Why Does pipeline.fireChannelRead Differ from ctx.fireChannelRead?

- `ctx.fireChannelRead(msg)` continues from the **current context** to the next inbound handler.
- `ctx.pipeline().fireChannelRead(msg)` re-triggers the inbound event **from the start of the pipeline**.

Calling the latter inside a handler currently processing `channelRead` can cause that handler itself to receive the message again, creating loops/recursion or duplicate processing. `pipeline.fireChannelRead` is useful when an external component needs to **proactively fire an inbound event from HEAD**, such as in special tests or integrations; it is not the normal way to forward inside a handler.

## 9. Who Releases ByteBuf When a Message Stops Mid-Pipeline?

This question is vital because Netty uses reference-counted `ByteBuf`s across many transports and codecs.

### 9.1. Responsibility Table

| What does the handler do? | With `ChannelInboundHandlerAdapter` | With default `SimpleChannelInboundHandler<ByteBuf>` |
| --- | --- | --- |
| Inspects and forwards | `ctx.fireChannelRead(msg)`; do not release | `ctx.fireChannelRead(msg.retain())` to balance auto-release |
| Consumes and drops message | `ReferenceCountUtil.release(msg)` | Usually no manual release |
| Returns new payload | Release owned input; forward output | Retain input if forwarding itself; or create new output |
| Holds message for async processing | Retain/copy if lifetime exceeds current callback, with a clear release path | Retain/copy before callback ends; release when task finishes |

**Do not adopt a blanket rule of “always call release in finally in every handler.”** If a handler properly forwards the same `ByteBuf` downstream, releasing upstream causes downstream to receive an already-freed buffer.

### 9.2. Blocking and Closing the Connection

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
```

`shouldReject` is an application-defined policy method. If the handler receives unframed `ByteBuf`s, rejecting based on a single `channelRead` byte count is insufficient for security; you need a decoder limiting total frame size and timeouts.

### 9.3. Passing a Message to Asynchronous Processing

If a `ByteBuf` must be processed on another thread pool:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    ByteBuf inbound = (ByteBuf) msg;
    // This handler owns inbound since it is not forwarding.
    // Transfer ownership to another task and guarantee release there.
    executor.execute(() -> {
        try {
            processWithoutBlockingEventLoop(inbound);
        } finally {
            inbound.release();
        }
    });
}
```

This snippet illustrates **transferring ownership** rather than holding for reading within the callback. You must handle `RejectedExecutionException` from `executor.execute(...)`: if the task is rejected, the handler must still release `inbound`. Also never access a `ByteBuf` from two threads concurrently without controlling synchronization and reader/writer indices.

In production systems, do not offload every message to an unbounded executor. Use bounded queues with quotas, overload policies, and deliver results back to the event loop properly to avoid racing with channel lifecycle.

## 10. fireChannelReadComplete Is a Separate Event

Netty provides the `channelReadComplete` callback for a read processing batch on a channel. It is **a separate inbound event**, not a message and not a TCP frame delimiter.

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    recordReadBatchCompleted();
    ctx.fireChannelReadComplete();
}
```

If you override it and forget `ctx.fireChannelReadComplete()`, downstream handlers may miss read-batch completion events. An application that calls `write(...)` during `channelRead` and only calls `flush()` in `channelReadComplete` could see responses delayed unexpectedly.

### Some Other Inbound Events

| Callback | Corresponding forwarding method |
| --- | --- |
| `channelRegistered` | `ctx.fireChannelRegistered()` |
| `channelActive` | `ctx.fireChannelActive()` |
| `channelRead` | `ctx.fireChannelRead(msg)` |
| `channelReadComplete` | `ctx.fireChannelReadComplete()` |
| `userEventTriggered` | `ctx.fireUserEventTriggered(evt)` |
| `channelWritabilityChanged` | `ctx.fireChannelWritabilityChanged()` |
| `channelInactive` | `ctx.fireChannelInactive()` |
| `channelUnregistered` | `ctx.fireChannelUnregistered()` |
| `exceptionCaught` | `ctx.fireExceptionCaught(cause)` if forwarding error |

`ChannelInboundHandlerAdapter` forwards many of these inbound events by default. When overriding a callback, decide explicitly whether to forward or intentionally consume it.

Not every event must be forwarded in every design. For instance, a handler may deliberately handle an error and close the channel; however, its responsibility and impact on downstream handlers must be clearly stated.

## 11. exceptionCaught and Multi-Handler Pipelines

A pipeline with decoders, authentication, metrics, and business logic can raise errors at multiple layers. A handler may handle an error where it occurs or forward it downstream:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Log with context; do not silently swallow the error.
    logFailure(cause);
    ctx.fireExceptionCaught(cause);
}
```

Or if this is the terminal error handler:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    cause.printStackTrace();
    ctx.close(); // Actively handle instead of forwarding.
}
```

Both approaches are valid when aligned with policy. The key is not forwarding the same error multiple times or swallowing it with no action or visibility.

**Exceptions and ownership:** if a handler received a `ByteBuf` and decides to drop the message upon detecting an error, it must still release the buffer if not transferring ownership. Calling `ctx.fireExceptionCaught(cause)` does not automatically replace handling ownership of the inbound `msg`.

### Special Decoder Errors

`LineBasedFrameDecoder` can throw an error when a line exceeds the limit, and `LengthFieldBasedFrameDecoder` can reject invalid lengths. Framing errors should be handled near the protocol boundary, usually with a policy to log concisely, close the channel, or return a bounded error reply.

Never resolve an error by swallowing the exception and continuing to pass a misparsed frame to the business handler.

## 12. TLS and Handler Placement in the Inbound Pipeline

When clients connect over TLS, `SslHandler` usually needs to sit at the start of the inbound path to turn ciphertext into application data before framing/decoding:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new InboundMetricsHandler(),
    new CommandGateHandler(),
    new ReplyHandler()
);
```

On the inbound side, the logical diagram is:

```text
TCP encrypted bytes
    ↓
SslHandler (TLS decryption)
    ↓
LineBasedFrameDecoder (assembles one full line)
    ↓
StringDecoder (UTF-8 frame into String)
    ↓
Metrics/Gate (observe and forward if valid)
    ↓
Business (consume message)
```

On the outbound side, `String` replies travel backward through `StringEncoder` and `SslHandler` to be encrypted.

Never read undecrypted TLS byte chunks and forward them directly to the business handler. Conversely, do not treat TLS record boundaries as application message boundaries; framing is still required.

`SslHandler` maintains per-channel session state. When adding handlers dynamically after handshake or upgrading protocols, ensure the pipeline is configured before relevant messages arrive; do not use `pipeline.fireChannelRead` to arbitrarily “replay” ciphertext.

## 13. TCP, UDP, and Differences in Inbound Messages

### With TCP

- A transport-level `channelRead` may contain a partial message, one message, or multiple logical messages.
- The framing decoder accumulates or splits bytes, then dispatches each message down the pipeline.
- Business handlers should receive decoded messages rather than relying on individual TCP reads.

### With UDP

- `DatagramChannel` normally emits `DatagramPacket` into the pipeline.
- Each datagram has its own boundary; `DatagramPacket` holds a `ByteBuf` payload and address metadata.
- Handlers can forward the entire `DatagramPacket` via `ctx.fireChannelRead(packet)` or consume and release it properly.
- UDP does not guarantee delivery, ordering, or deduplication. `fireChannelRead` does not add those guarantees.

Example handler observing UDP senders:

```java
public final class UdpTraceHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof DatagramPacket) {
            DatagramPacket p = (DatagramPacket) msg;
            System.out.println("Datagram from " + p.sender());
        }
        ctx.fireChannelRead(msg); // Forward both DatagramPacket and ownership.
    }
}
```

`DatagramPacket` here is `io.netty.channel.socket.DatagramPacket`. If switching to `SimpleChannelInboundHandler<DatagramPacket>`, watch `DatagramPacket` auto-release and retain before forwarding if passing the same packet downstream.

## 14. EventLoop, Thread-Safety, and Backpressure

### 14.1. fireChannelRead Does Not Spawn a New Thread

When an inbound handler calls `ctx.fireChannelRead(msg)` on an event loop, forwarding normally continues according to the context executors configured in the pipeline. For a standard single-event-loop pipeline, these callbacks are sequential and must remain fast.

If a handler is attached to a different `EventExecutorGroup`, Netty may dispatch the event to that executor, affecting scheduling and ownership requirements. Do not assume all callbacks in every context always run on the exact same thread once offloading is configured.

**Never call `Thread.sleep()`, synchronous JDBC, or heavy CPU loops inside `channelRead`.** Doing so slows down other channels on the event loop and hurts latency, timeouts, TLS handshakes, and backpressure.

### 14.2. Not Forwarding Differs from Pausing Reads

When a handler **consumes** a message by not calling `fireChannelRead`, it only stops the current message from going downstream. That does **not** instruct the socket to stop receiving more data.

To throttle inbound when downstream is slow, consider:

- Monitoring application queues, pending bytes, and active tasks.
- Configuring `ChannelConfig.setAutoRead(false)` on the channel and explicitly resuming reads via `ctx.read()`/`channel.read()` per policy.
- Enforcing frame size limits, request rates, and timeouts.
- When writing replies, monitoring `isWritable()` and write buffer watermarks so you do not push unbounded bytes into a slow channel.

**`ctx.fireChannelRead` and `ctx.read()` are two different operations.** One forwards an already-received message; the other requests more I/O reads. When `AUTO_READ=false`, design clearly when to call `read()` again; otherwise the connection can stall.

### 14.3. Do Not Turn the Pipeline into an Unbounded Queue

If a handler holds thousands of `ByteBuf`s waiting for processing without bounds, simply withholding forwarding does not eliminate memory pressure. Every retained message must have an owner, quota, timeout, and release mechanism when the channel closes.

When a connection has many pending requests, do not call `fireChannelRead` to re-emit the same message repeatedly just because downstream is busy. Design an explicit stateful flow-control/queue mechanism instead.

## 15. Testing fireChannelRead with EmbeddedChannel

`EmbeddedChannel` lets you push inbound messages through a pipeline **without a real socket**, useful for checking handler order, forwarding counts, and reference counts.

### 15.1. Verifying One Frame Is Forwarded Exactly Once

The JUnit 5 example below sends a line split across two inbound writes. `LineBasedFrameDecoder` emits a `String` only when the delimiter arrives; the metrics handler forwards once; the terminal consumer receives exactly one command.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class InboundForwardingTest {
    @Test
    void forwardsOneDecodedMessageExactlyOnce() {
        AtomicInteger forwarded = new AtomicInteger();
        List<String> received = new ArrayList<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    forwarded.incrementAndGet();
                    ctx.fireChannelRead(msg);
                }
            },
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    received.add(msg); // Consume; do not forward further.
                }
            }
        );

        try {
            channel.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));
            assertTrue(received.isEmpty());

            channel.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));

            assertEquals(1, forwarded.get());
            assertEquals(1, received.size());
            assertEquals("PING", received.get(0));

            // Terminal handler consumed it; no leftover inbound messages.
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

In the test, `writeInbound()` is called **twice**, while business receives **one** logical message. `fireChannelRead` is not called twice by the metrics handler and does not emit partial bytes before the frame completes.

### 15.2. Testing ByteBuf Forwarding Under autoRelease

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardingTest {
    @Test
    void retainedForwardIsValidAfterChannelRead0() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        try {
            ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});
            assertTrue(channel.writeInbound(input));

            ByteBuf forwarded = channel.readInbound();
            try {
                assertNotNull(forwarded);
                assertEquals(1, forwarded.refCnt());
                assertEquals(3, forwarded.readableBytes());
                assertEquals(1, forwarded.readUnsignedByte());
                assertNull(channel.readInbound());
            } finally {
                if (forwarded != null) {
                    forwarded.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Reference count explanation:

1. `input` initially has a reference count of 1.
2. `msg.retain()` increments the reference count to 2 before forwarding.
3. `SimpleChannelInboundHandler` auto-releases one reference when `channelRead0` exits; 1 reference remains.
4. The test reads the message from the inbound queue, inspects it, and releases the final reference.

If `retain()` is omitted, the `ByteBuf` passed to the inbound queue may be auto-released before the test accesses it.

**Testing limitations:** `EmbeddedChannel` tests the pipeline, not real TCP packetization, DNS, real TLS handshakes, socket-level backpressure, or event loop execution times under many concurrent connections. Those scenarios require integration and load testing.

### 15.3. Recommended Scenario Table

| Scenario | Expected outcome |
| --- | --- |
| Observer handler calls `fireChannelRead` exactly once | Terminal handler receives exactly one message |
| Handler does not forward | Downstream is not invoked; if consuming `ByteBuf`, properly released |
| Handler calls both `fireChannelRead` and `super.channelRead` | Test catches duplicate processing so it is fixed before deployment |
| SimpleChannelInboundHandler<ByteBuf> forwards without retain | Test exposes ref-count/ownership error |
| SimpleChannelInboundHandler<ByteBuf> forwards with retain | Valid ref count reaches final consumer |
| One TCP line split across two inbound chunks | Decoder emits message only after delimiter arrives |
| Two lines in one TCP chunk | Handler receives two messages in order |
| Handler converts `ByteBuf` to `String` | Input released, output forwarded properly |
| Handler swallows `channelReadComplete` | Test shows downstream misses read-complete event |
| Handler throws exception | Error handler receives or handles error per policy |
| Channel closes before async task finishes | Retained buffer is released and promise completed |
| UDP inbound `DatagramPacket` | Sender/recipient metadata preserved on forward |

## 16. Common Bugs and Fixes

**Bug 1 — Overriding `channelRead` without forwarding.** Downstream does not receive the message. If merely observing, call `ctx.fireChannelRead(msg)` once.

**Bug 2 — Forwarding twice.** Calling both `ctx.fireChannelRead(msg)` and `super.channelRead(ctx, msg)` creates duplicate processing. Pick one.

**Bug 3 — Calling `pipeline.fireChannelRead` inside a handler.** The event starts from HEAD and can loop back into the same handler. Use `ctx.fireChannelRead` to move forward.

**Bug 4 — Releasing `ByteBuf` right after forwarding.** Downstream can receive an already-invalid buffer. Forwarding transfers ownership; do not release upstream.

**Bug 5 — Forwarding `ByteBuf` from SimpleChannelInboundHandler without retaining.** Auto-release runs when the callback ends. Retain or use another ownership design.

**Bug 6 — Consuming `ByteBuf` in ChannelInboundHandlerAdapter without releasing.** Direct/heap buffers accumulate, causing leaks. If consuming, release per contract.

**Bug 7 — Handler receives the wrong message type.** Cast errors caused by placing a handler before a decoder or misordering codecs. Clearly define input/output types per stage.

**Bug 8 — Forgetting to forward `channelReadComplete`.** Downstream handlers miss read-batch completion, potentially delaying batched writes/flushes. Forward the event unless intentionally consuming.

**Bug 9 — Swallowing exceptions without logging or handling.** Decoder/auth errors never reach the error handler. Design explicit exception policies and close conditions.

**Bug 10 — Thinking `fireChannelRead` reads more from the socket.** It only dispatches messages inside the pipeline. To read more, use `read`/`AUTO_READ` appropriately.

**Bug 11 — Doing blocking work inside a handler.** Blocking the event loop stalls other channels, delays timers, and increases timeouts. Offload properly with bounded queues.

**Bug 12 — Sharing a handler with mutable per-connection state.** Connections accidentally share counters or auth state. Instantiate per channel or enforce strict `@Sharable` discipline.

**Bug 13 — Retaining `ByteBuf` for an async task without releasing on executor rejection.** Must handle queue-full and channel-close branches.

**Bug 14 — Relying on each `ByteBuf` size to bound TCP messages.** One frame can span multiple reads; limits must live in the decoder/framing layer.

## 17. Self-Check Questions

1. Which handler does `ctx.fireChannelRead(msg)` search for, and where in the pipeline does it start?
2. What are the core differences among `ctx.fireChannelRead(msg)`, `ctx.read()`, and `ctx.writeAndFlush(msg)`?
3. Why might a handler log a message while the downstream business handler never sees it?
4. When is **intentionally** not calling `fireChannelRead` correct? What must be done with `ByteBuf` in that case?
5. Why does calling `super.channelRead(ctx, msg)` after `ctx.fireChannelRead(msg)` risk duplicate processing?
6. With default `SimpleChannelInboundHandler<ByteBuf>`, why is `retain()` needed when forwarding `msg` itself?
7. Why is placing `StringDecoder` after a handler that only accepts `String` usually wrong?
8. In a pipeline with `SslHandler` and `LineBasedFrameDecoder`, how should they be ordered for inbound?
9. Is `channelReadComplete` the end marker of a TCP message? Why can it still matter for outbound batching?
10. If an inbound handler hands a message off to a separate executor, what must be guaranteed regarding ownership and thread-safety?
11. What metadata does an inbound UDP `DatagramPacket` carry when forwarded through the pipeline?
12. Why does `EmbeddedChannel` catch forward/release bugs yet not verify TCP/UDP packet loss on a real network?
13. If a handler consumed a `ByteBuf` and wants to report an error, why doesn't `fireExceptionCaught` replace `release()`?
14. When a handler calls `ctx.pipeline().fireChannelRead(msg)` instead of `ctx.fireChannelRead(msg)`, what is the biggest risk?

**Practice exercise:** use `EmbeddedChannel` to build a pipeline with `LineBasedFrameDecoder`, `StringDecoder`, a counting handler, a gate accepting `PING`/`ECHO`, and a business handler. Write a test proving a message split across multiple `writeInbound` calls is processed exactly once. Try intentionally removing `ctx.fireChannelRead` and watch the test fail; fix it. Then switch input to `ByteBuf`, comparing `ChannelInboundHandlerAdapter` against `SimpleChannelInboundHandler<ByteBuf>` to verify reference counts before and after `retain()` and `release()`. Finally, deploy a real TCP server and verify the pipeline works across multiple concurrent connections.

## 18. Key Takeaway

**`ctx.fireChannelRead(msg)` forwards an inbound message to the next inbound handler after the current context.** When overriding `channelRead`, each handler must choose clearly: forward, consume, or transform. If forwarding a `ByteBuf`, do not release upstream; if consuming, release per contract. `ChannelInboundHandlerAdapter` does not auto-release, whereas `SimpleChannelInboundHandler` auto-releases accepted messages by default and requires `retain()` when forwarding the same reference-counted message. Never forward twice, never use `pipeline.fireChannelRead` to “move to the next handler,” and never confuse `fireChannelRead` with reading from a socket or writing outbound. Testing with `EmbeddedChannel` verifies handler order, invocation counts, and ownership before running real TCP/UDP servers.
