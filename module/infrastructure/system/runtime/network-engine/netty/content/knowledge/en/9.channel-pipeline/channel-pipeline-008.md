# Consuming Handlers vs. Observing Handlers

> **Chapter:** Pipeline  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

In Netty, multiple handlers can participate in processing an event on a single `Channel`. However, **being invoked earlier does not mean a handler must stop the event**. Some handlers simply record information and **forward**; some consume the message, generate a response, and **intentionally stop propagating that event**; others transform the message into another form and pass the new message onward.

The difference lies in **the decision whether to call the event-forwarding method**, not in class names or the number of overridden callbacks. For inbound `channelRead`, the most critical call is `ctx.fireChannelRead(msg)`. Omitting it in an observing handler can prevent downstream business handlers from ever seeing requests. Yet forwarding an already-released `ByteBuf` can cause serious failures too.

This lesson guides you through designing both handler roles, how different event types propagate in `ChannelPipeline`, data ownership, and how to test each processing contract.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **consuming/terminal handlers** from **observing/pass-through handlers**.
2. Explain the propagation direction of **inbound** events, **outbound** operations, and exceptions in `ChannelPipeline`.
3. Properly use `ctx.fireChannelRead(msg)`, `ctx.fireChannelActive()`, `ctx.fireChannelReadComplete()`, `ctx.fireExceptionCaught(cause)`, and corresponding forwarding methods.
4. Know when **not** to call `fireChannelRead` because the message was already consumed or released by the handler.
5. Manage `ByteBuf` reference counting when observing, forwarding, transforming, retaining, or consuming.
6. Understand why `SimpleChannelInboundHandler<T>` has different auto-release behavior from `ChannelInboundHandlerAdapter`.
7. Write a Netty 4.x server with observers, decoders/encoders, and a terminal handler; write `EmbeddedChannel` tests proving observation does not swallow messages.
8. Recognize design pitfalls when handlers block lifecycle events, exceptions, user events, or use blocking loggers on the EventLoop.

## 2. ChannelPipeline: Chain of Event-Processing Points

A `Channel` has one `ChannelPipeline`. The pipeline holds `ChannelHandlerContext` instances linked to handlers added via `addFirst`, `addLast`, `addBefore`, `addAfter`, `replace`, etc. Contexts enable Netty to locate positions when propagating events.

Example:

```text
                           INBOUND (HEAD → TAIL)
HEAD ─→ [Raw observer] ─→ [Frame decoder] ─→ [String decoder]
                                              │
                                      [Audit observer]
                                              │
                                      [Business consumer] ─→ TAIL

                            OUTBOUND (TAIL → HEAD)
HEAD ←─ [Raw observer] ←─ [Frame decoder] ←─ [String encoder]
                                              ↑
                                      [Audit observer]
                                              ↑
                                      [Business consumer]
```

This is a conceptual diagram: **a handler only receives callbacks for the direction(s) it supports**. For instance, `StringDecoder` handles inbound and `StringEncoder` handles outbound; an inbound-only handler is skipped when searching for the next outbound handler.

### Three Different Things a Handler Can Do

| Role | Upon receiving event | What moves onward | Examples |
| --- | --- | --- | --- |
| **Observe** | Read metadata, count requests, record metrics | **The exact same event/message** | Audit, telemetry, tracing, lightweight logging |
| **Transform** | Decode/encode/normalize | **The transformed message**, possibly multiple messages | `LineBasedFrameDecoder`, `StringDecoder` |
| **Consume / terminal** | Fully handle; persist, reply, or drop per policy | **Do not forward the consumed message** | Protocol business handler, message sink |

One handler may observe one event type while consuming another. “Consumer” and “observer” here are **design roles for a specific event**, not two mandatory Netty interfaces or fixed labels.

**Specifically:** Stopping a single `channelRead` does not automatically stop every `channelReadComplete`, `channelInactive`, or `exceptionCaught`. Each event type has its own propagation path and forwarding decision.

## 3. Inbound: Receiving Messages and Forwarding with fire

Inbound includes events such as:

- `channelRegistered` / `channelUnregistered`: Channel registered to or removed from an EventLoop.
- `channelActive` / `channelInactive`: Channel transitions active state.
- `channelRead`: An inbound message is delivered to the handler.
- `channelReadComplete`: End of a read processing batch.
- `userEventTriggered`: Events emitted by applications or handlers, such as idle or TLS handshake events.
- `channelWritabilityChanged`: Writability state changed; despite mentioning writable, this callback belongs to the **inbound event** path.
- `exceptionCaught`: Exception propagated through the pipeline for handlers to process.

For `channelRead`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Observe only; do not consume msg:
    inspectWithoutModifying(msg);
    ctx.fireChannelRead(msg);
}
```

`ctx.fireChannelRead(msg)` delivers the message to the **next matching inbound handler** after the current context. It does not “re-invoke the current handler,” does not automatically spawn a new thread, and does not ask the transport to read more.

### 3.1. When Should You Forward?

If a handler is designed as a **pure observer**, it should normally forward the message after observing. If a handler only performs telemetry, stopping the message breaks business processing.

If a handler is a **terminal consumer**, it may stop forwarding because it has finished handling the message:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        processAndConsume(msg); // Do not pass message to downstream handlers.
    } finally {
        ReferenceCountUtil.release(msg); // Only if this handler owns msg.
    }
}
```

This snippet is **illustrative**, assuming `processAndConsume` is defined by the application. Apply ownership principles: when a handler consumes a reference-counted message, release it after handling; when transferring ownership elsewhere, that component becomes responsible. Do not manually release a `String` since it does not use reference counting.

### 3.2. ChannelInboundHandlerAdapter Default Behavior

`ChannelInboundHandlerAdapter` has default callbacks that forward corresponding events. However, when you **override `channelRead` and forget to call `ctx.fireChannelRead(msg)`**, that callback's default forwarding behavior no longer executes:

```java
// WRONG if the goal is merely observation:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    logMetadata(msg);
    // Missing ctx.fireChannelRead(msg) → downstream handlers receive nothing.
}
```

This is not a syntax error or bind failure. The server still accepts connections, the decoder still reads frames, and the observer still logs everything; only the **downstream consumer is starved of messages**. That is why pipeline tests are essential, rather than relying solely on observer logs.

### 3.3. Do Not Replay from the Head of the Pipeline

`ctx.fireChannelRead(msg)` continues **from the current context**. `ctx.pipeline().fireChannelRead(msg)` starts from the **head of the pipeline**, which is usually not what an observer wants. Misusing it can cause a message to be reprocessed, double-counted, trigger call loops, or corrupt ownership.

```text
Correct: observer.ctx.fireChannelRead(msg) → next decoder/handler
Wrong:   observer.ctx.pipeline().fireChannelRead(msg) → HEAD → observer again...
```

Only intentionally re-fire events from HEAD when designing a specialized mechanism with full understanding of reentrancy.

## 4. Observing-Only Handlers: Read-Only, Minimal Side Effects, Flow-Preserving

A good observer usually has three properties:

1. **Does not mutate payload content or `readerIndex`**, unless the observation contract explicitly permits it.
2. **Does not take ownership to retain the message**; if retaining data for async work, copy or retain/release properly.
3. **Forwards the received event properly**, unless security or access-control policy intentionally rejects it (in which case it is no longer a pure observer).

### 4.1. Observing Messages After the Decoder

Handler observing decoded strings:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingObserver extends ChannelInboundHandlerAdapter {
    private final AtomicInteger seen;

    public CountingObserver(AtomicInteger seen) {
        this.seen = seen;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof String) {
            seen.incrementAndGet();
        }
        // Forward the exact msg; do not create a new String/ByteBuf.
        ctx.fireChannelRead(msg);
    }
}
```

Here `CountingObserver` does not know what `PING` means; it simply counts `String` messages and forwards them. `AtomicInteger` allows a single metric to be safely incremented across multiple EventLoops; still consider contention under very high call rates.

Note that **counting messages differs from counting bytes**. Placing an observer before `LineBasedFrameDecoder` observes TCP `ByteBuf` chunks, not complete commands. Placing it after `StringDecoder` counts framed/decoded messages.

### 4.2. Observing ByteBuf Without Consuming Bytes

`ByteBuf` maintains `readerIndex()` and `writerIndex()`. Methods such as `readByte()` and `readBytes(...)` **advance `readerIndex`**, causing downstream decoders to see truncated data.

To observe without corrupting data:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        ByteBuf buf = (ByteBuf) msg;
        int start = buf.readerIndex();
        int count = Math.min(buf.readableBytes(), 8);

        for (int i = 0; i < count; i++) {
            int unsignedByte = buf.getUnsignedByte(start + i);
            sample(unsignedByte); // Collect bounded telemetry.
        }
    }
    ctx.fireChannelRead(msg);
}
```

This snippet assumes `ByteBuf`, `ChannelHandlerContext` imports, and an application-defined `sample(int)` function. `getUnsignedByte(index)` does not advance `readerIndex`, unlike `readUnsignedByte()`. Do not log large payloads in full or feed buffers containing sensitive data into telemetry.

### 4.3. Do Not Naively Use SimpleChannelInboundHandler as an Observer

`SimpleChannelInboundHandler<I>` **auto-releases** accepted messages by default. Thus the following is dangerous for `ByteBuf`:

```java
// DANGEROUS: forwarding message while autoRelease remains true.
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.fireChannelRead(msg);
        // After callback, SimpleChannelInboundHandler may release msg.
    }
};
```

If a downstream handler needs to read `msg`, the buffer may already be released. For observers, using `ChannelInboundHandlerAdapter` and forwarding **without releasing** is usually clearer.

You can configure `SimpleChannelInboundHandler` with `autoRelease=false` or retain/copy per contract, but ownership must remain consistent throughout. Never turn off auto-release and then forget to release messages the handler actually consumes.

## 5. Consuming Handlers: When to Stop Propagation?

In a request/response model, the final handler in a pipeline receives a decoded command, processes it, and writes a response. Because the inbound message has been consumed, it **does not need to call `fireChannelRead`**:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String command) {
    final String response;
    if ("PING".equals(command)) {
        response = "PONG";
    } else if (command.startsWith("ECHO ")) {
        response = command.substring(5);
    } else {
        response = "ERR unknown_command";
    }

    ctx.writeAndFlush(response + "\n");
    // Do not call ctx.fireChannelRead(command): command is already handled.
}
```

This handler consumes framed messages. It **does not block outbound**: `ctx.writeAndFlush` is an outbound operation traveling toward HEAD through encoders.

### “Fully Handling” Does Not Mean Swallowing Every Event Type

If you only consume `channelRead`, other events remain meaningful:

- `channelActive`: downstream handlers may need it to start sessions or metrics.
- `channelReadComplete`: downstream handlers may need it to flush, measure duration, or call `ctx.read()` when `AUTO_READ=false`.
- `channelInactive`: downstream handlers may need it to clean up resources.
- `channelWritabilityChanged`: downstream may rely on it to resume producers.
- `userEventTriggered`: downstream handlers may use idle, handshake, or protocol warning events.
- `exceptionCaught`: a centralized error handler downstream may be needed.

When overriding those callbacks, decide **whether to forward or terminally handle intentionally**. Stopping a message does not imply stopping lifecycle events.

### Not Forwarding Messages Outside a Handler's Responsibility?

If a handler receives `Object` and only supports `String`, it should not silently discard an unexpected `ByteBuf` without a policy. It can:

- Forward to the appropriate handler (`ctx.fireChannelRead(msg)`);
- Reject per protocol, release consumed data, and close the Channel if needed;
- Transform into the appropriate message type and forward the new message.

When using `SimpleChannelInboundHandler<String>`, messages **not matching the type** are normally forwarded by base-class logic. Accepted `String` messages enter `channelRead0` and are not forwarded automatically unless you do so explicitly.

## 6. Transforming Messages: The Case Between Observer and Consumer

A decoder does more than observe, yet does not merely stop all messages. It **consumes the input representation** and **emits the output representation**.

Example:

```text
Transport → ByteBuf("PI")
          → ByteBuf("NG\n")
          → LineBasedFrameDecoder
          → ByteBuf("PING")
          → StringDecoder
          → String("PING")
          → Business handler processes and stops inbound String
```

Here:

1. `LineBasedFrameDecoder` accumulates bytes until a full line arrives, then emits the frame.
2. `StringDecoder` creates a `String` from the frame; it does not forward the undecoded `ByteBuf`.
3. The business handler receives the `String` and consumes the command, optionally producing an outbound response.

A transformer must have a clear **input/output ownership contract**. `ByteToMessageDecoder` manages its cumulation buffer and internal lifecycle via its API; when writing custom decoders, never release memory Netty still uses or forward the same buffer and then release improperly.

**Do not mechanically apply “every handler must call `fireChannelRead(msg)`”**: for decoders/transformers, emitting a **new message** through the decoder mechanism is correct, rather than forwarding raw byte fragments.

## 7. Decision Table for Each Inbound Callback

| Callback | What an observer typically does | What a consumer/business handler typically does |
| --- | --- | --- |
| `channelRegistered` | Count/trace then `fireChannelRegistered()` | Stop only if intentionally altering lifecycle |
| `channelActive` | Observe then `fireChannelActive()` | Initialize session; usually forward so others know |
| `channelRead(msg)` | Read-only inspect then `fireChannelRead(msg)` | Process/transform or reject; **do not forward consumed messages** |
| `channelReadComplete` | Observe then `fireChannelReadComplete()` | May flush/resume read; usually forward |
| `channelWritabilityChanged` | Record metric then `fireChannelWritabilityChanged()` | Throttle producer; forward if downstream still needs it |
| `userEventTriggered(evt)` | Observe then `fireUserEventTriggered(evt)` | Handle known events, forward remaining events per policy |
| `exceptionCaught(cause)` | Record, `fireExceptionCaught(cause)` | Centralized handling: log/close Channel or forward for elsewhere to decide |
| `channelInactive` | Count connections then `fireChannelInactive()` | Per-Channel cleanup; forward so other handlers clean up |

When overriding an event like `channelActive` in `ChannelInboundHandlerAdapter`, you may call `super.channelActive(ctx)` to use default forwarding behavior. However, `ctx.fireChannelActive()` is clearer when demonstrating propagation rules; never call both `super` and `fire`, as that can emit the event twice.

**Observing an exception does not mean “handled the exception.”** If an observer only logs without forwarding, a centralized downstream error handler loses its chance to close the Channel. Conversely, if already completely handled and the connection closed, avoid forwarding the same exception again to prevent duplicate logs.

## 8. Outbound: Observers Must Also Forward write, flush, and read Properly

Inbound and outbound travel in opposite directions. When a handler calls `ctx.writeAndFlush(response)`, Netty searches for **outbound handlers placed before that context**. Calling `ctx.channel().writeAndFlush(response)` starts the search from the **TAIL** of the pipeline.

Outbound operations include `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write`, and `flush`. These methods are not inbound events merely because they contain the words “read” or “write.”

### Observer Using ChannelDuplexHandler

When needing to monitor both inbound and outbound, you can use `ChannelDuplexHandler`:

```java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

public final class DuplexObserver extends ChannelDuplexHandler {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        recordInbound(msg);
        ctx.fireChannelRead(msg); // Inbound: toward downstream handlers.
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        recordOutbound(msg);
        ctx.write(msg, promise); // Outbound: toward preceding handlers.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush(); // Observation must not swallow flush.
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        recordFailure(cause);
        ctx.fireExceptionCaught(cause);
    }
}
```

`recordInbound`, `recordOutbound`, and `recordFailure` are illustrative hooks to be defined against your real metrics system. Never retain `msg` for post-callback use without an explicit ownership design.

**Why preserve `ChannelPromise`?** `write(ctx, msg, promise)` binds the write operation to the promise Netty will complete or fail. A passive observer must call `ctx.write(msg, promise)` with the **same message and promise**, without inventing a new promise or dropping the message into a void.

**Flush pitfall:** If an observer overrides `flush` without calling `ctx.flush()`, outbound data can stay buffered indefinitely. If overriding `read` without forwarding `ctx.read()`, manual reads may fail even when requested by the application.

### Encoder Position Is Critical

Suppose a pipeline has the order:

```text
HEAD → [OutboundWireObserver] → [StringEncoder]
     → [ReadObserver] → [CommandConsumer] → TAIL
```

When `CommandConsumer` calls `ctx.writeAndFlush("PONG\n")`:

```text
CommandConsumer
    ← ReadObserver (inbound-only, skipped on outbound)
    ← StringEncoder (String into UTF-8 ByteBuf)
    ← OutboundWireObserver (observes bytes)
    ← Transport
```

If `StringEncoder` sits **after** `CommandConsumer`, outbound from `ctx` can skip the encoder. That is a pipeline placement bug, not an inbound message propagation bug.

## 9. Netty 4.x TCP Server Example: Observer and Consumer with Proper Responsibilities

Problem: client sends a UTF-8 TCP line; server replies:

- `PING` → `PONG\n`;
- `ECHO hello` → `hello\n`;
- any other command → `ERR unknown_command\n`.

The server installs an observer to count **post-codec messages**, and a business handler to **consume messages**. The server does not share stateful decoders across connections.

You can place the following in `PipelineObserverConsumerServer.java` in a Java project using Netty 4.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class PipelineObserverConsumerServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // Shared thread-safe counters across multiple Channels/EventLoops.
        AtomicInteger observed = new AtomicInteger();
        AtomicInteger handled = new AtomicInteger();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        configureChildPipeline(
                            channel.pipeline(), observed, handled);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Each child Channel gets its own stateful codecs/handler instances.
    // This method is also reusable for EmbeddedChannel tests.
    static void configureChildPipeline(ChannelPipeline pipeline,
                                       AtomicInteger observed,
                                       AtomicInteger handled) {
        pipeline
            .addLast("frame", new LineBasedFrameDecoder(8192))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("observer", new MessageObserver(observed))
            .addLast("consumer", new CommandConsumer(handled));
    }

    static final class MessageObserver
            extends ChannelInboundHandlerAdapter {
        private final AtomicInteger seen;

        MessageObserver(AtomicInteger seen) {
            this.seen = seen;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Observer does not decide business semantics.
            if (msg instanceof String) {
                seen.incrementAndGet();
            }

            // Must forward message so consumer receives it.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // If merely observing lifecycle, must forward.
            ctx.fireChannelActive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Observer does not make final error-handling decisions.
            ctx.fireExceptionCaught(cause);
        }
    }

    static final class CommandConsumer
            extends SimpleChannelInboundHandler<String> {
        private final AtomicInteger handled;

        CommandConsumer(AtomicInteger handled) {
            this.handled = handled;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            handled.incrementAndGet();

            final String reply;
            if ("PING".equals(command)) {
                reply = "PONG";
            } else if (command.startsWith("ECHO ")) {
                reply = command.substring("ECHO ".length());
            } else {
                reply = "ERR unknown_command";
            }

            // Inbound message is consumed: DO NOT fireChannelRead.
            // Response is outbound and must pass through StringEncoder.
            ctx.writeAndFlush(reply + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Terminal error handler: do not forward exception again.
            // In production: classify errors, controlled metrics/logging.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### 9.1. Event Flow for One Request

When a client sends bytes `PING\n`:

```mermaid
flowchart TD
    T["Transport: ByteBuf PING + newline"] --> F["LineBasedFrameDecoder"]
    F --> S["StringDecoder: String PING"]
    S --> O["MessageObserver: observed++"]
    O -->|fireChannelRead| B["CommandConsumer: handled++"]
    B --> C["Create response PONG; do not forward inbound PING"]
    C --> E["StringEncoder: PONG + newline into ByteBuf"]
    E --> N["Transport writes response"]
```

**Expected outcomes:**

- `observed` counter increments by 1.
- `handled` counter increments by 1.
- Consumer receives only the decoded `"PING"`.
- Consumer does not `fireChannelRead("PING")`, yet outbound `ctx.writeAndFlush("PONG\n")` still runs.
- Client receives the line `PONG` terminated by a newline.

With `ECHO hello`, the reply is `hello\n`. If a client sends two lines in one TCP write, the decoder emits **two** messages and the observer must forward both.

### 9.2. Why Is StringEncoder Before Observer and Consumer?

`StringEncoder` belongs to the outbound direction and is placed ahead of the consumer context so `ctx.writeAndFlush(String)` travels backward through it. Inbound passing `StringEncoder` skips it and continues to `MessageObserver`/`CommandConsumer`.

Putting the encoder “near business” matters less than **getting the direction right**. When modifying a pipeline with `addBefore`/`addAfter`, redraw inbound/outbound paths and check **from which context** `write` is invoked.

### 9.3. Why Not Make MessageObserver Act as CommandConsumer?

An observer should not reply or mutate protocol state when its goal is independent measurement. Keeping them separate enables:

- Testing that messages still flow through the observer.
- Swapping loggers/metrics without touching PING handling logic.
- Limiting side effects and observation overhead on the EventLoop.
- Clearly controlling where messages are consumed and where exceptions terminate.

## 10. EmbeddedChannel: Proving the Observer Does Not Swallow Events

`EmbeddedChannel` runs a pipeline in memory, isolating propagation logic testing from real TCP sockets. The JUnit Jupiter example below reuses the server's `configureChildPipeline(...)`, testing two lines in the same inbound buffer.

Place the test in the same package as the server class to call the package-private configuration method.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class PipelineObserverConsumerServerTest {
    @Test
    void observerForwardsBothMessagesToConsumer() {
        AtomicInteger observed = new AtomicInteger();
        AtomicInteger handled = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel();
        PipelineObserverConsumerServer.configureChildPipeline(
            ch.pipeline(), observed, handled);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\nECHO hello\n", StandardCharsets.UTF_8));

            // No leftover inbound Strings at pipeline end: consumer handled them.
            assertNull(ch.readInbound());
            assertEquals(2, observed.get());
            assertEquals(2, handled.get());

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("PONG\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("hello\n",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                if (first != null) {
                    first.release();
                }
                if (second != null) {
                    second.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

What the test proves:

1. `LineBasedFrameDecoder` splits two frames; `StringDecoder` produces two strings.
2. The observer is invoked twice and **does not drop messages**.
3. The consumer receives two messages and creates two outbound responses.
4. The consumer stops inbound propagation after processing, so no extra `String` remains in `EmbeddedChannel`'s inbound queue.
5. The test releases the `ByteBuf`s whose ownership was transferred to the test by `readOutbound`.

If `ctx.fireChannelRead(msg)` were accidentally deleted from `MessageObserver`, the expected outcome would be `observed == 2` but `handled == 0`, with zero outbound responses. That is a concrete example of “logs show data arrived, yet business never ran.”

### 10.1. Testing That an Observer Leaves ByteBuf Intact

Another test uses `ChannelInboundHandlerAdapter` to verify that the **same buffer** passes through the handler without altering `readerIndex`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ReadOnlyByteBufObserverTest {
    @Test
    void passThroughDoesNotConsumeOrReleaseBuffer() {
        ChannelInboundHandlerAdapter observer =
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx,
                                        Object msg) {
                    ByteBuf b = (ByteBuf) msg;
                    assertEquals(65, b.getUnsignedByte(b.readerIndex()));
                    // getUnsignedByte does not advance readerIndex.
                    ctx.fireChannelRead(msg);
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(observer);
        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.UTF_8);

        try {
            ch.writeInbound(input);
            ByteBuf passed = ch.readInbound();

            try {
                assertNotNull(passed);
                assertSame(input, passed);
                assertEquals(0, passed.readerIndex());
                assertEquals(1, passed.refCnt());
                assertEquals("ABC",
                    passed.toString(StandardCharsets.UTF_8));
            } finally {
                if (passed != null) {
                    passed.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test verifies **not touching `readerIndex`** and **not releasing the buffer before forwarding**. If a test handles an error branch before retrieving `input` back, ensure buffers not handed over or still queued are released once; never unconditionally call `input.release()` after transferring ownership into the pipeline.

### 10.2. A Separate Test for a Terminal Consumer

Example of a sink-only handler that emits no response:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class DiscardingConsumer extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Intentionally drop message, e.g., rejected by protocol.
        } finally {
            ReferenceCountUtil.release(msg);
        }
        // No fireChannelRead: event has been consumed.
    }
}
```

This snippet illustrates **intentional discarding** and resource release, not a recommendation to silently drop requests in real systems. For production protocols, decide whether to return an error, record metrics, or close the connection. If `msg` is a `String`, `ReferenceCountUtil.release(msg)` has no effect on reference counts since `String` is not `ReferenceCounted`.

### Limitations of EmbeddedChannel

`EmbeddedChannel` does not verify real TCP packet splitting/coalescing, `Selector`/epoll/kqueue events, kernel send/receive buffers, or TLS handshakes over the network. Nor does it prove an observer won't slow down the EventLoop under production load. Real TCP client/server integration tests and performance measurements are still required.

## 11. Propagation of Lifecycle, readComplete, and Exceptions

A pipeline is a chain of handlers, so focusing solely on `channelRead` is insufficient.

### 11.1. `channelActive`

Observer:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    activeConnections.incrementAndGet();
    ctx.fireChannelActive();
}
```

If you forget `fireChannelActive()`, downstream handlers may never learn the Channel became active to initialize sessions or trigger `read()` when `AUTO_READ=false`. `activeConnections` is an application-defined thread-safe counter; decrement it correspondingly in `channelInactive` when lifecycle matches.

### 11.2. `channelReadComplete`

A transport read batch may fire multiple `channelRead` events followed by one `channelReadComplete`. Downstream handlers can use `readComplete` to flush batched `write` responses or issue `ctx.read()` under manual-read mode.

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    recordBatchEnd();
    ctx.fireChannelReadComplete();
}
```

`recordBatchEnd` is an illustrative hook. If merely observing, forward this callback. A terminal consumer stopping a **message** does not require stopping **readComplete**.

### 11.3. `exceptionCaught`

An observer can record metrics and forward the exception:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    failureCounter.increment();
    ctx.fireExceptionCaught(cause);
}
```

A terminal error handler can decide to **close the Channel**, **return a protocol error**, or **clean up the session**. Once it has handled the exception completely, it does not need to forward it. Avoid logging the same exception repeatedly across the pipeline.

### 11.4. `userEventTriggered` and Special Events

Netty handlers may emit user events such as idle timeouts or TLS handshake completion; observers should forward them unless intentionally handling them. A handler processing `SslHandshakeCompletionEvent` can inspect success/failure and either continue or close the child Channel per policy; do not blindly swallow all other user events.

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event instanceof IdleStateEvent) {
        recordIdle((IdleStateEvent) event);
    }
    ctx.fireUserEventTriggered(event);
}
```

Import `io.netty.handler.timeout.IdleStateEvent` and define `recordIdle(...)` in the real application. Observation does not turn an event into a timeout policy without a business decision.

## 12. Pipeline and ByteBuf Ownership

The trickiest part of distinguishing consumers and observers is usually **reference counting**. Netty's `ByteBuf` normally implements `ReferenceCounted`.

### Ownership Rules

| Action | Correct ownership |
| --- | --- |
| Observer reads metadata then calls `fireChannelRead(msg)` | **Do not release**; forward the same message |
| Consumer finishes with `ByteBuf` and does not forward | Release when done; or use an auto-releasing handler |
| Handler creates a new buffer and forwards it | Clearly determine whether to release input and who owns output |
| Handler keeps buffer across async callback | `retain()`/`retainedDuplicate()` or copy; release at end of usage |
| Handler calls `ctx.writeAndFlush(ByteBuf)` | Outbound ownership transfers per Netty contract; do not release again after successful handoff |
| Handler must drop message on error branch | `ReferenceCountUtil.release(msg)` if still owned |
| Handler forwarded and then called `release` | Can cause **use-after-release** in downstream handlers |

### Incorrect and Correct Examples

**Wrong — observer releases after forwarding:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: ownership was transferred.
}
```

**Correct — observer forwards:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    recordMetadata(msg);
    ctx.fireChannelRead(msg);
}
```

**Correct — consumer receives ByteBuf and does not forward:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            consumeSynchronously(buf);
        }
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

`consumeSynchronously`/`recordMetadata` are application-defined. If a consumer does not handle messages of other types, decide whether to **forward** or report an error instead of silently dropping them.

### Async Observers Are Harder Than Synchronous Observers

An observer must not hand a `ByteBuf` off to another worker for reading after the callback without holding ownership:

```java
// Data must be independent before handing to a worker.
ByteBuf bytes = (ByteBuf) msg;
byte[] snapshot = new byte[Math.min(bytes.readableBytes(), 64)];
bytes.getBytes(bytes.readerIndex(), snapshot);

auditExecutor.execute(() -> audit(snapshot));
ctx.fireChannelRead(msg);
```

This is an illustrative snippet and does not yet handle `RejectedExecutionException`. A production observer needs a **bounded audit queue**, bounded captured data, submission-failure handling, and avoiding logging secrets; never let auditing create an unbounded request backlog.

If zero-copy is required, retain the buffer properly, ensuring it is released even when enqueueing is rejected or the Channel closes. Observation must not arbitrarily extend the lifetime of every buffer indefinitely.

## 13. When Is Intentionally Blocking an Event Valid?

Not forwarding **can be the right decision**, not always a bug.

Examples:

1. **Business terminal handler:** Request is processed and no further inbound handler needs that message.
2. **Access control / protocol validation:** Request is rejected; handler releases the message, sends an error, or closes the Channel per policy.
3. **Protocol decoder:** Consumes raw data and emits only valid decoded messages.
4. **Rate limiter:** May temporarily hold messages in a **bounded queue**, take ownership into the regulator, and forward later.
5. **Application sink:** An endpoint purely ingesting telemetry/fire-and-forget messages may store them and not forward.

In these cases, explicitly document:

- **Which event** is blocked: `channelRead`, `userEventTriggered`, `write`, or a specific event?
- **How data is handled**: consumed, rejected, queued, transformed, released?
- **Must an error/reply be returned** per protocol?
- **Who owns the reference count after stopping propagation?**
- **Does it affect other events** like `channelReadComplete`, `channelWritabilityChanged`, `channelInactive`?

If you cannot answer those questions, suspect that omitting `fireChannelRead` is simply an oversight bug.

## 14. Observation Can Slow the System Even When Forwarding

An observer is not necessarily “free.” If it serializes full payloads, runs complex regexes, allocates large Strings, or performs synchronous logging, it still runs on the EventLoop hot path and impacts other Channels sharing that EventLoop.

Recommendations:

- Collect simple metrics/counters and minimize allocations on the hot path.
- Sample payloads instead of logging full bytes; never log sensitive data.
- Use bounded telemetry queues if processing off-EventLoop; have a valid drop strategy for metrics/audits when full, per business and compliance needs.
- Never keep the original `ByteBuf` in async callbacks without copying or retaining.
- Never call `Thread.sleep()`, blocking JDBC, or `Future.get()` inside an observer.
- Measure p95/p99 latency, CPU, and allocation rates before and after enabling the observer.

Netty's `LoggingHandler` helps debug pipelines, but configure its log level and limit its scope under high load. **Logs showing data do not prove messages reached the consumer**; check actual propagation and counters.

## 15. TCP/UDP, TLS, and Backpressure in Propagation

### TCP and Decoders

TCP is a byte stream that preserves no message boundaries. An observer before a decoder sees byte fragments, while an observer after the decoder sees split frames/messages. Never assume one `channelRead` represents one TCP request; place an appropriate framing decoder before business logic.

### TLS

With `SslHandler` at the start of the child pipeline:

```text
TCP encrypted bytes
    → SslHandler (decrypt)
    → Frame decoder
    → Message decoder
    → Plaintext observer / business consumer
```

An observer **before** `SslHandler` sees encrypted bytes; an observer **after** `SslHandler` can access decrypted data. This affects both metric semantics and security. **Never log plaintext containing tokens/passwords** just because a handler can observe it.

`SslHandler` transforms data rather than merely observing it. Do not let an observer swallow user events related to the TLS handshake if downstream handlers need to know when the handshake completes.

### UDP

With `DatagramChannel` and `DatagramPacket`, an inbound event contains a bounded datagram plus source/destination addresses. An observer can measure size/sender and forward the same `DatagramPacket`. Consumers handling a datagram must release its payload/reference count per rules. Do not mistakenly apply TCP framing or TCP ACKs to UDP.

### Backpressure

`channelWritabilityChanged` is an inbound callback reporting Channel writability status. If an observer records metrics yet **fails to forward**, a downstream producer handler may miss `isWritable()` returning to true and remain stalled forever. If an upstream throttling handler intentionally consumes this event, design that explicitly.

Similarly, in `AUTO_READ=false` mode, if an observer forgets to forward `channelActive` or `channelReadComplete` to a downstream handler managing `ctx.read()`, demand-driven reading can stall.

## 16. Debugging Procedure When Messages Vanish Mid-Pipeline

When the server logs inbound arrivals yet the terminal handler never responds, check in order:

1. **Verify the right Channel:** parent listening Channel or child SocketChannel? Application TCP messages flow in the child pipeline.
2. **Diagram handler order** using `addLast`, `addBefore`, `addAfter` configuration; trace inbound HEAD→TAIL.
3. **Check framing:** Have newlines/length-prefixes arrived? Has the decoder emitted a message?
4. **Insert lightweight observers at two points**: before and after the suspected handler; count messages without mutating `readerIndex`.
5. **Inspect every `channelRead` override:** If observing only, does it call `ctx.fireChannelRead(msg)` properly?
6. **Check message types:** Does `SimpleChannelInboundHandler<String>` receive an actual `String` after the decoder?
7. **Check ownership:** Was it released after forwarding? Did an auto-releasing handler forward the message without retaining?
8. **Check errors/lifecycle:** Were exceptions or user events swallowed? Was the Channel closed? Was `AUTO_READ` disabled and never resumed?
9. **Check outbound:** Did the consumer call `ctx.writeAndFlush`? Is the encoder ahead of that context? Was `flush` swallowed?
10. **Test with `EmbeddedChannel`:** Verify observer and consumer counts, leftover inbound messages in the queue, and outbound responses.

### Symptom Table

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Observer logs PING, consumer never runs | Missing `fireChannelRead` | Forward if pure observer |
| Decoder emits String, handler expects ByteBuf | Wrong type/handler order | Fix pipeline and type sequence |
| Consumer runs, client receives no bytes | Encoder after context, missing flush, write error | Check outbound direction/promise |
| `IllegalReferenceCountException` | Forward then release, or bad auto-release | Audit ownership |
| Direct memory grows | Consumer forgot release or observer kept async buffer | Release/copy/retain and bound queues |
| Decoder error lost without log/close | Observer swallowed `exceptionCaught` | Forward to error handler |
| Manual read stops after one batch | Observer swallowed `readComplete` or `active` | Forward lifecycle events |
| Producer fails to resume when writable | Swallowed `channelWritabilityChanged` | Forward event or centralize throttling |
| Slowdown when logging enabled | Observer blocks EventLoop / allocates heavily | Sampling, bounded async audit, profiler |
| Two clients mix state | Shared non-thread-safe mutable handler | Per-Channel state or synchronized design |

## 17. Common Pitfalls and How to Avoid Them

1. **“Every handler must call `fireChannelRead`.”** False: a finished consumer can stop; a transformer emits its converted output.
2. **“An observer only logs, so skipping fire is fine.”** False: downstream handlers are never invoked for that message.
3. **“`ctx.fireChannelRead(msg)` and `ctx.pipeline().fireChannelRead(msg)` are the same.”** False: one continues after the context, the other starts from HEAD.
4. **“Swallowing `channelRead` stops all other events too.”** False: lifecycle, completion, and exception events propagate independently.
5. **“`SimpleChannelInboundHandler<ByteBuf>` won't release after forwarding.”** False under default auto-release settings.
6. **“Call `ReferenceCountUtil.release(msg)` after forwarding just to be safe.”** False: causes downstream handlers to touch released messages.
7. **“An observer calling `readByte()` doesn't alter data.”** False: `readerIndex` advances, starving downstream decoders of bytes.
8. **“Having `StringEncoder` in the pipeline is enough.”** False: it must sit on the outbound path starting from the write call's context.
9. **“Swallowing `flush` is harmless since write already ran.”** False: bytes can remain buffered waiting to flush.
10. **“Swallowing `exceptionCaught` only loses logs.”** It can skip cleanup or connection close policies.
11. **“Observers consume no CPU.”** False: tracing/logging/copying payloads still affects the EventLoop and memory.
12. **“One TCP read equals one command.”** False: framing is required; one read can span multiple or partial frames.
13. **“Passing `EmbeddedChannel` proves real sockets are right.”** False: integration tests for real I/O, TLS, and backpressure are still needed.
14. **“Annotate every handler `@Sharable` to save allocations.”** False: stateful handlers must not be shared unless thread-safe and meeting contract.

## 18. Practice Exercises

### Exercise A — Read a Pipeline and Predict Event Flow

Given pipeline:

```text
HEAD → RawObserver → LineBasedFrameDecoder
     → StringDecoder → MessageObserver → CommandConsumer → TAIL
```

A client sends `"PING\nECHO hi\n"` in a single TCP write. Answer:

1. Does RawObserver see `ByteBuf` or `String`?
2. How many messages does MessageObserver receive once the decoder splits both frames?
3. Does CommandConsumer need to call `fireChannelRead` after processing?
4. If MessageObserver omits `fireChannelRead`, how do counters in each handler change?
5. If RawObserver uses `readByte()` to log and then forwards, why can the decoder break?

### Exercise B — Design a Typed-Message Observer

Replace `String` with a `Request` object produced by a decoder. Write an observer that records metrics by request type without retaining mutable `Request` references past the callback, and forwards the exact message. Write tests ensuring the business handler receives the expected object and processing count is not duplicated.

### Exercise C — Terminal Consumer and Memory Ownership

Use `EmbeddedChannel` with a terminal handler accepting `ByteBuf`. Test:

- Consumer processes and releases without forwarding.
- Observer before consumer forwards the untouched `ByteBuf`.
- A simulated bug: observer releases after forwarding. Observe how ownership breaks.
- Error path when consumer throws an exception: use `try/finally` or appropriate auto-release so no leak occurs.

Run the release-bug experiment only in tests; fix the code properly before deployment.

### Exercise D — Observing Errors and Lifecycle Events

Add a `LifecycleObserver` recording metrics for `channelActive`, `channelInactive`, `channelWritabilityChanged`, and `exceptionCaught`. Place a downstream handler counting received callbacks. Remove each `ctx.fire...` call in tests and observe the impact; restore proper propagation.

### Exercise E — Inbound and Outbound Tracing with TLS

Design the pipeline `SslHandler → frame decoder → message decoder → observer → business`. Add a raw-bytes observer before `SslHandler` and a plaintext observer after the decoder. Specify which fields are safe to log in production, how to sample, and why tokens/secrets must never be logged.

### Review Questions

1. How do an observer and a consumer differ if both override `channelRead`?
2. How does `ChannelInboundHandlerAdapter` forward events by default? What must you do when overriding `channelRead` if you want events to continue?
3. Does `ctx.fireChannelRead(msg)` re-invoke the current context?
4. Why can `SimpleChannelInboundHandler<ByteBuf>` be dangerous when used as an observer?
5. If a consumer stops forwarding messages, does `channelReadComplete` automatically stop too?
6. When an observer catches an exception, when should it call `fireExceptionCaught` and when should it perform terminal handling?
7. When is a decoder allowed to consume its input without forwarding the original input?
8. On outbound, how does `ctx.write(msg, promise)` differ in direction from `ctx.fireChannelRead(msg)`?
9. Why must `flush` inside `ChannelDuplexHandler` be forwarded when only observing?
10. How can you tell whether an observer is counting byte-stream fragments or application messages?
11. What conditions are required to use `@Sharable` on an observer with a shared counter?
12. Which test proves MessageObserver does not swallow two requests packed into a single inbound buffer?
13. Why can an observer increase p99 latency even when it always forwards?
14. After forwarding a Netty `ByteBuf`, who holds the right to release it?

## 19. Key Takeaway

**Observing handlers** must leave data/events intact and **forward** them to the next appropriate handler, typically via `ctx.fireChannelRead(msg)` for inbound or `ctx.write(msg, promise)` for outbound. **Consuming handlers** may intentionally **stop forwarding** consumed messages, while still respecting protocol, lifecycle, and **releasing owned resources**. **Transforming handlers** consume an input representation to emit an output representation; they should not forward raw bytes after decoding them into another message type. Distinguishing these three roles—alongside controlling pipeline order, event direction, `ByteBuf` reference counting, and bounding observation overhead on the EventLoop—keeps Netty systems correct, debuggable, and safe to scale.
