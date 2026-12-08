# Forwarding, Replacing, or Consuming Messages

## 1. Three Core Decisions of a ChannelHandler

In Netty, a message traveling through a `ChannelPipeline` does not have to be handled identically by every handler. Each handler receiving a message must make a clear decision:

1. **Forward:** the message remains useful to the next handler, so pass **the same message** down the pipeline.
2. **Transform/replace:** the handler interprets the current message, creates **another message** (changing type or content), and passes the result down the pipeline.
3. **Consume/drop:** the handler finishes processing or actively rejects the message; it does **not** pass that message to the next handler.

This is central to **Handler Design** in module **RUNTIME_NETWORK_ENGINE_NETTY**. When building asynchronous TCP/UDP servers and clients, this decision directly affects framing, codecs, authentication, business processing, `ByteBuf` lifetimes, reference counting, backpressure, and `EmbeddedChannel` testing.

For reference-counted messages, every decision also carries **ownership**: who is responsible for releasing the object after processing? Forwarding and releasing early triggers `IllegalReferenceCountException`; consuming without releasing causes memory leaks.

### Mental Map

~~~text
TCP bytes -> FrameDecoder -> MessageDecoder -> Gate -> BusinessHandler
                                               |
                                               +-- Forward:
                                               |       ctx.fireChannelRead(msg)
                                               |
                                               +-- Transform:
                                               |       create new message
                                               |       forward new message
                                               |       manage old message ownership
                                               |
                                               +-- Consume:
                                                       do not forward
                                                       release if needed

                        Outbound response:
BusinessHandler -> Encoder -> Transport -> Client
~~~

For example: a pipeline receives `PING\n`, a decoder converts bytes into a `String`, a validator confirms validity and **forwards** it, a parser turns the string into a `Command` and **replaces** it, and a business handler accepts the `Command` and **consumes** it to emit `PONG\n`.

**Terminology distinction:** "replacing a message" means transforming the *message* being processed, unlike `pipeline.replace(...)` which **swaps a handler inside the pipeline structure**. This lesson focuses on message-processing decisions; some scenarios also swap handlers, yet the two operations are not synonymous.

## 2. Message Flow and Per-Handler Contracts

`ChannelPipeline` is a chain of `ChannelHandlerContext` nodes associated with a `Channel`. For **inbound** events like `channelRead`:

~~~text
HEAD -> frame -> stringDecoder -> audit -> parser -> business -> TAIL
          |          |            |        |         |
        ByteBuf     String      String   Command    consume
                   transform    forward  transform   + write
~~~

Each handler should be responsible for a single testable task:

| Handler | Expected input | Decision | Inbound output |
| --- | --- | --- | --- |
| Frame decoder | Byte stream in `ByteBuf` | Accumulate/frame | Single-frame `ByteBuf` |
| String decoder | Single-frame `ByteBuf` | Transform | UTF-8 `String` |
| Lightweight audit/filter | `String` | Forward or consume per rule | Same `String` or none |
| Command parser | `String` | Transform or consume | `Command` or none |
| Business handler | `Command` | Consume; emit outbound reply | Does not forward command |
| String encoder | Outbound `String` | Transform | Outbound `ByteBuf` |

**A pipeline has two directions:** inbound flows from HEAD to TAIL, while outbound flows backward from TAIL toward HEAD. A business handler calling `ctx.writeAndFlush(response)` initiates an **outbound event**, not a new `channelRead` event.

### ChannelHandlerContext vs. ChannelPipeline

- `ctx.fireChannelRead(msg)` starts at **the next inbound handler after the current context**.
- `pipeline.fireChannelRead(msg)` fires inbound from the **head of the pipeline**. Never use it for normal forwarding, because it can re-run decoders or validators not meant for the already-transformed message type.
- `ctx.writeAndFlush(msg)` travels backward toward HEAD **from the current context**.
- `channel.writeAndFlush(msg)` originates from TAIL, suitable when you want to traverse all currently installed outbound handlers.

Therefore, once a handler receives a `String` from a decoder, never call `pipeline.fireChannelRead(string)` to pass it downstream: it may hit a decoder expecting `ByteBuf` or loop through filters that already ran.

## 3. Decision 1 — Forwarding the Original Message

An observer, lightweight validator, or metrics handler can leave the message unchanged, perform its work, and forward it:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ForwardingAuditHandler
        extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Lightweight observation: do not keep msg for later worker processing.
        countObservedMessage();
        ctx.fireChannelRead(msg); // Pass the exact object to the next handler.
    }

    private void countObservedMessage() {
        // Lightweight counter implementation; never block EventLoop.
    }
}
~~~

With `ChannelInboundHandlerAdapter`, Netty **does not auto-release messages** the way `SimpleChannelInboundHandler` does. When calling `ctx.fireChannelRead(msg)`, the handler normally transfers responsibility for the message downstream. **Never** call `ReferenceCountUtil.release(msg)` immediately afterward just because this handler is "done."

### Conditional Forwarding

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg); // Not the type I handle.
        return;
    }

    ByteBuf buf = (ByteBuf) msg;
    if (!buf.isReadable()) {
        // Choose to consume empty buffer: release ourselves since not forwarding.
        buf.release();
        return;
    }

    ctx.fireChannelRead(buf); // Transfer ownership onward.
}
~~~

This illustrates filtering `ByteBuf`s (with corresponding Netty imports); in real protocols, **an empty buffer can carry valid meaning**, so drop only when the protocol permits.

**Forwarding contract:** once a handler passes a reference-counted object downstream, never retain it for async access, never release the handed-off reference, and never forward it a second time without explicitly calling `retain()`.

### Forwarding Other Events vs. Forwarding Messages

A handler extending `ChannelInboundHandlerAdapter` can rely on superclass defaults to forward lifecycle events. When overriding them, check whether you must call:

~~~java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    // Perform brief work.
    ctx.fireChannelReadComplete();
}

@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.fireChannelActive();
}
~~~

Never call `ctx.fireChannelReadComplete()` **instead of** `ctx.fireChannelRead(msg)`. The former signals the end of a read batch without carrying a message. Conversely, swallowing `channelReadComplete` or lifecycle events can break downstream handlers that rely on them.

## 4. Decision 2 — Consuming Messages

A handler **consumes** when it is the terminal endpoint for the message at its layer, or when a protocol condition allows dropping or rejecting it.

Example handler accepting a parsed request:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PingHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {
        if ("PING".equals(request)) {
            ctx.writeAndFlush("PONG\n");
        } else {
            ctx.writeAndFlush("ERROR\n");
        }
        // Do not call fireChannelRead(request):
        // request is completely handled at this terminal point.
    }
}
~~~

This handler snippet requires an outbound `StringEncoder` before it if emitting `String` via `ctx.writeAndFlush`.

In Netty 4.x, `SimpleChannelInboundHandler<I>` has **`autoRelease` enabled by default** for accepted inbound messages of type `I`. When the message is a `String` or ordinary non-reference-counted Java object, release does nothing. When the message is a `ByteBuf`, it directly affects the refcount.

### Consuming Does Not Mean Silently Ignoring Errors

A validator may deliberately withhold a message from downstream upon detecting invalid input. The application must still decide:

- Return an error code or rejection reply?
- Close the channel?
- Emit safe metrics/logs to track bad inputs?
- Enforce violation limits or message size caps?
- Who releases the dropped inbound message?

Example with `ChannelInboundHandlerAdapter`:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isRejected(msg)) {
        ReferenceCountUtil.release(msg); // Not forwarding => release.
        ctx.writeAndFlush("REJECTED\n");
        return;
    }
    ctx.fireChannelRead(msg);            // Forwarding => do not release here.
}
~~~

`isRejected(...)` is application logic; `ReferenceCountUtil.release` is safe on non-reference-counted objects (no-op), while outbound `String` requires an appropriate encoder. Design exception paths clearly so messages are handled and released properly even when validation or processing throws.

### Do Not Accidentally Consume by Omitting Forward

With `ChannelInboundHandlerAdapter`, overriding `channelRead` and forgetting `ctx.fireChannelRead(msg)` makes messages disappear from the pipeline. If `msg` is a `ByteBuf` and you also forgot `release()`, that is simultaneously a logic bug and a memory leak.

**Verification rule:** once a handler receives a message, there must be exactly one clear owner: downstream, the current handler, or a worker holding a valid retained reference. "Doing nothing" is not an ownership strategy.

## 5. Decision 3 — Replacing/Transforming Messages

A transforming handler receives message `A`, constructs message `B`, and forwards **`B`** downstream. It does not alter the pipeline structure itself:

~~~text
ByteBuf containing line "ECHO hello"
    |
    v
StringDecoder -> "ECHO hello"
    |
    v
CommandParser -> Command(type=ECHO, payload="hello")
    |
    v
CommandHandler -> outbound "ECHO:hello\n"
~~~

Transformation keeps layers clean:

- Framing: TCP byte stream into individual frames.
- Decoding: frame bytes into `String`/DTOs.
- Parsing: text or binary payloads into meaningful commands.
- Normalization: standardizing formats and schema compliance.
- Routing: turning generic messages into specialized commands/events.

### MessageToMessageDecoder: Consistent Transformation

Netty provides `MessageToMessageDecoder<I>`, where the handler adds output messages into list `out`. The framework then forwards each output element to the next handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class CommandParser extends MessageToMessageDecoder<String> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String text,
            List<Object> out) {
        if ("DROP".equals(text)) {
            return; // Consume: emit no output.
        }
        if ("PING".equals(text)) {
            out.add(new Command("PING", ""));
            return;
        }
        if (text.startsWith("ECHO ")) {
            out.add(new Command("ECHO", text.substring(5)));
            return;
        }
        out.add(new Command("INVALID", text));
    }
}
~~~

In this example, `Command` is an application-defined value object. With `MessageToMessageDecoder`, adding objects to `out` is the standard way to emit **new messages**. One input can produce **0, 1, or multiple** outputs; 0 outputs represents consuming at the decoder layer. Those outputs continue down the inbound path from the current context.

**Resource note:** `MessageToMessageDecoder` releases accepted inbound messages by default under its class contract. For `String` this is a no-op; for `ByteBuf`, account for reference counting whenever outputs reuse input backing memory.

### When Output Is a Slice of the Input ByteBuf

For a frame already cleanly isolated by an upstream framing decoder, you can use `MessageToMessageDecoder<ByteBuf>` to inspect the type byte and forward the remaining payload slice downstream:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class PayloadSelector
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {
        if (!frame.isReadable()) {
            return; // Empty input frame consumed.
        }

        int type = frame.readUnsignedByte();
        if (type == 0) {
            return; // Protocol-permitted ignored message type.
        }
        if (type != 1) {
            throw new CorruptedFrameException("Unknown frame type");
        }

        // Still shares memory with frame; retain a new reference for output.
        ByteBuf payload = frame.readRetainedSlice(frame.readableBytes());
        out.add(payload);
        // Superclass releases the original frame when decode finishes.
        // Downstream now owns payload's reference.
    }
}
~~~

**Prerequisite:** `frame` must already be a **message with clear boundaries**. Placing this selector directly after a raw TCP transport without framing means a single `channelRead` may hold part of a frame or multiple frames; reading the first byte as command type will break.

Never call `frame.readSlice(...)` (which does not increment refcount) and add it directly to `out` if the superclass will release the input before downstream accesses the slice. `readRetainedSlice(...)` retains an appropriate reference; downstream is responsible for releasing it when consumed.

## 6. Ownership Table: What Does +1 / -1 Reference Mean?

For `ByteBuf`, `refCnt()` normally tracks active references to the backing memory. Views such as `slice()` and `duplicate()` can share backing memory with the original buffer; *retained* variants increment the reference count accordingly.

| Handler/API | When forwarding | When consuming | When producing new output |
| --- | --- | --- | --- |
| `ChannelInboundHandlerAdapter` | `ctx.fireChannelRead(msg)`, do not release again | `ReferenceCountUtil.release(msg)` if still owned | Build B, forward B, release A per ownership |
| `SimpleChannelInboundHandler<ByteBuf>`, default autoRelease | If forwarding same buffer: `ctx.fireChannelRead(msg.retain())` | Do not manually release in `channelRead0` (base releases after callback) | Build valid B, forward B; base releases input |
| `SimpleChannelInboundHandler<String>` | Can forward `String` knowing handler accepted that type | Finish callback; no String release needed | Forward new object; Strings have no refcount |
| `MessageToMessageDecoder<ByteBuf>` | To re-emit input: `out.add(msg.retain())` | Add no output; base releases input | `out.add(newValue)` and let base release input; retained views if slicing |
| `MessageToMessageDecoder<String>` | `out.add(text)` to pass through unchanged | Add no output | `out.add(new Command(...))` |
| Handler offloading to worker | Transfer ownership under explicit contract | Canceled tasks must release owned buffers | Copy to immutable or balance retain/release |

**Never tweak refcounts by guesswork.** Read the contract of the exact handler base class you extend. Two opposite errors:

~~~java
// WRONG: Adapter forwards and then releases the same reference.
// Downstream may see an already-freed ByteBuf.
ctx.fireChannelRead(buf);
buf.release();
~~~

~~~java
// WRONG: SimpleChannelInboundHandler<ByteBuf> auto-releases,
// yet forwards directly without retaining.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.fireChannelRead(buf);
    // Superclass will release buf right after callback returns.
}
~~~

The valid version of the second snippet is:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.fireChannelRead(buf.retain());
    // Auto-release decrements this handler's reference;
    // downstream keeps one valid reference.
}
~~~

If downstream stores the message for async processing, it must acquire proper ownership rather than holding a pointer to a buffer released right after the callback.

### Never Duplicate Message Ownership Unconditionally

When sending the same `ByteBuf` to **two consumer branches** (e.g., an async audit branch and a business handler), increment the reference count or copy separately for each owner. `ByteBuf` holds mutable reader/writer indices and is normally unsafe for two threads reading/writing concurrently without coordination. Using immutable DTOs or copies is often simpler, especially for small payloads.

## 7. Complete Example: forward → transform → consume in One EmbeddedChannel

The following Netty 4.x example implements a line-based TCP pipeline running entirely in memory via `EmbeddedChannel`:

1. `LineBasedFrameDecoder` delimits a TCP line.
2. `StringDecoder` turns each frame into a UTF-8 `String`.
3. `AuditHandler` **forwards** the `String` intact and increments a counter.
4. `CommandParser` **transforms** `String` into `Command`; for `DROP` it **consumes** (emits nothing).
5. `CommandHandler` **consumes** `Command` and writes an outbound `String` through `StringEncoder`.
6. The test reads outbound `ByteBuf`s, asserts values, and calls `release()` on them.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class HandlerDecisionExample {

    // Command is a non-reference-counted value object.
    static final class Command {
        final String kind;
        final String data;

        Command(String kind, String data) {
            this.kind = kind;
            this.data = data;
        }
    }

    // FORWARD: observe without taking ownership of handling String.
    static final class AuditHandler
            extends ChannelInboundHandlerAdapter {
        private final AtomicInteger observed;

        AuditHandler(AtomicInteger observed) {
            this.observed = observed;
        }

        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            observed.incrementAndGet();
            ctx.fireChannelRead(msg);
        }
    }

    // TRANSFORM: String -> Command, or CONSUME on DROP.
    static final class CommandParser
            extends MessageToMessageDecoder<String> {
        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                String text,
                List<Object> out) {

            if ("DROP".equals(text)) {
                return; // Forward nothing.
            }
            if ("PING".equals(text)) {
                out.add(new Command("PING", ""));
            } else if (text.startsWith("ECHO ")) {
                out.add(new Command("ECHO", text.substring(5)));
            } else {
                out.add(new Command("INVALID", ""));
            }
        }
    }

    // CONSUME: Command stops here without advancing to TAIL.
    static final class CommandHandler
            extends SimpleChannelInboundHandler<Command> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Command command) {
            String response;
            switch (command.kind) {
                case "PING":
                    response = "PONG\n";
                    break;
                case "ECHO":
                    response = "ECHO:" + command.data + "\n";
                    break;
                default:
                    response = "ERROR\n";
                    break;
            }
            ctx.writeAndFlush(response);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    static void install(
            ChannelPipeline pipeline, AtomicInteger observed) {
        pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
        pipeline.addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("audit", new AuditHandler(observed));
        pipeline.addLast("parse", new CommandParser());
        pipeline.addLast("business", new CommandHandler());
    }

    static void assertResponse(EmbeddedChannel channel, String expected) {
        ByteBuf buf = channel.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing response: " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected=" + expected + ", actual=" + actual);
            }
        } finally {
            buf.release(); // Test owns ByteBuf from readOutbound().
        }
    }

    public static void main(String[] args) {
        AtomicInteger observed = new AtomicInteger();
        EmbeddedChannel channel = new EmbeddedChannel();
        install(channel.pipeline(), observed);

        try {
            // No newline yet => frame decoder emits no message.
            channel.writeInbound(Unpooled.copiedBuffer(
                "PI", StandardCharsets.UTF_8));

            if (channel.readOutbound() != null) {
                throw new AssertionError("Response before complete frame");
            }

            // Split frame completed plus coalesced frames in next read.
            channel.writeInbound(Unpooled.copiedBuffer(
                "NG\nECHO hello\nDROP\nBOGUS\n",
                StandardCharsets.UTF_8));

            assertResponse(channel, "PONG\n");
            assertResponse(channel, "ECHO:hello\n");
            assertResponse(channel, "ERROR\n");

            if (channel.readOutbound() != null) {
                throw new AssertionError("DROP must produce no response");
            }
            if (observed.get() != 4) {
                throw new AssertionError(
                    "Audit should see four complete text messages");
            }

            System.out.println("PASS: forward / transform / consume");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Why Does the Test Expect Three Replies Instead of Four?

The complete lines reaching audit are:

| Input after decoder | Parser decision | Business handler | Outbound |
| --- | --- | --- | --- |
| `PING` | Transform to `Command(PING)` | Consume | `PONG\n` |
| `ECHO hello` | Transform to `Command(ECHO, hello)` | Consume | `ECHO:hello\n` |
| `DROP` | Consume, add nothing to `out` | Receives nothing | None |
| `BOGUS` | Transform to `Command(INVALID)` | Consume | `ERROR\n` |

Thus audit observes **4 complete messages**, business receives **3 Commands**, and outbound contains **3 replies**. Sending `"PI"` before `"NG\n"` tests that framing never emits an incomplete request.

**Limitations:** `EmbeddedChannel` opens no sockets and does not fully simulate I/O `EventLoop` scheduling, TCP kernel behavior, TLS handshakes, concurrent clients, or real send backpressure. Full-system verification still requires integration tests with real sockets.

### Moving the Same Pipeline into a TCP Server

In a normal Netty server, you can reuse the exact same pipeline installer inside `ChannelInitializer`:

~~~java
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        // Each connection gets its own pipeline and handler instances.
        HandlerDecisionExample.install(
            ch.pipeline(), new AtomicInteger());
    }
});
~~~

This snippet sits inside `ServerBootstrap` configuration; import `ChannelInitializer`, `SocketChannel`, and `AtomicInteger`. In production, metrics are usually collected centrally via an observability library rather than unexported per-channel counters. Never attach `StringDecoder` directly onto a TCP byte stream without an appropriate frame decoder.

## 8. Differences Between Inbound and Outbound Decisions

The same three decisions apply to outbound processing, with different APIs.

Inbound:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);     // Forward inbound.
}
~~~

Outbound via `ChannelOutboundHandlerAdapter`:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) throws Exception {
    ctx.write(msg, promise);      // Forward outbound with the same promise.
}
~~~

On outbound, messages travel toward HEAD toward the transport. When forwarding a write, you must **forward the exact `ChannelPromise`** or settle the promise appropriately if actively blocking/rejecting the write. Silently dropping both message and promise leaves callers waiting on a future that never completes.

### Consuming or Rejecting Outbound Messages

Example blocking an invalid outbound message type:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {
    if (!isAllowedOutbound(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`isAllowedOutbound()` is application logic and `ReferenceCountUtil` requires the proper import. This illustrates **not forwarding an outbound write** and signaling failure explicitly. Never call `promise.setSuccess()` to pretend a dropped message was sent if callers need to know the write was rejected.

### Replacing Outbound Messages

Netty provides `MessageToMessageEncoder<I>` to turn DTOs/`String`s into outbound `ByteBuf`s. If you write a custom `ChannelOutboundHandlerAdapter.write()` that replaces `msg` with a new object, release the old message per ownership and pass **the new message along with the promise** to the next handler.

For example, `StringEncoder` turns outbound `String` into `ByteBuf` before transport writes. If `CommandHandler` calls `ctx.writeAndFlush(String)`, the encoder must sit **closer to HEAD** than the business handler's context. With `channel.writeAndFlush(String)`, outbound starts from TAIL and traverses encoders upstream of TAIL.

**Flush vs. write:** `write()` submits messages into Netty's outbound pipeline, while `flush()` requests pushing pending writes out. `writeAndFlush()` combines both; a successful write future is not proof that the peer completed business processing.

## 9. How Handler Base Classes Directly Affect Ownership

| Netty 4.x class | Scope | Notable default to remember |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | Arbitrary inbound event handling | Overriding `channelRead` requires explicitly forwarding or releasing |
| `SimpleChannelInboundHandler<I>` | Accepts messages matching type `I` | Auto-releases accepted messages after `channelRead0` by default |
| `MessageToMessageDecoder<I>` | Turns input `I` into 0..n outputs | Forwards `out` items and normally auto-releases input |
| `ByteToMessageDecoder` | Reassembles TCP byte stream into 0..n messages | Maintains cumulation; do not manually release inbound `ByteBuf` outside contract |
| `MessageToMessageEncoder<I>` | Turns outbound `I` into target messages | Manage input/output per encoder and promise contract |
| `ChannelOutboundHandlerAdapter` | Intercepts/transforms outbound events | On `write()` must forward or settle the promise and handle ownership |
| `ChannelDuplexHandler` | Both inbound and outbound | Must account for both directions and every overridden method |

### SimpleChannelInboundHandler Filters by Type

`SimpleChannelInboundHandler<I>` calls `channelRead0` only for messages matching its accepted type. Unmatched messages are automatically forwarded by Netty's base implementation instead of forcing casts to type `I`. Still, in a well-organized pipeline each stage receives expected types, preventing situations where a handler expects a DTO yet unexpectedly receives a `ByteBuf` that passes all the way to TAIL unconsumed.

### MessageToMessageDecoder vs. ByteToMessageDecoder

- `MessageToMessageDecoder<ByteBuf>` generally assumes input already represents **a complete message unit**, such as a frame emitted by an upstream decoder.
- `ByteToMessageDecoder` is built for TCP byte streams, accumulating bytes across partial frames; take care when replacing or removing it mid-frame.
- `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` should be chosen per protocol framing rules.

Never assume each `channelRead()` equals one TCP request. Misframed boundaries cause downstream handlers to consume partial messages and trigger hard-to-trace bugs.

## 10. Offloading to Workers: Who Owns the Message After Callback Returns?

In asynchronous networking, pipelines usually run on I/O `EventLoop`s. When business work needs synchronous JDBC, blocking HTTP, or heavy CPU compute, do not stall the event loop waiting. Offloading to another executor changes **the required lifetime of the message**.

Unsafe snippet:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    workerPool.execute(() -> process(buf));
    // SimpleChannelInboundHandler auto-releases buf when returning.
    // The worker may run after refCnt has already dropped to 0.
}
~~~

A cleaner option for small payloads is copying data into an immutable structure:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    byte[] payload = new byte[buf.readableBytes()];
    buf.getBytes(buf.readerIndex(), payload);

    try {
        workerPool.execute(() -> {
            String result = processBlocking(payload);
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY\n");
    }
}
~~~

This code sits inside `SimpleChannelInboundHandler<ByteBuf>`; `workerPool`, `processBlocking`, and executor shutdown error handling are application-defined. Because `payload` is a fresh array, the worker no longer depends on the original `ByteBuf`'s lifetime. However, if workers mutate and share that array across threads, synchronization is still required.

For large payloads, use `buf.retainedDuplicate()` or `buf.retain()` and ensure the worker calls `release()` in `finally`, while controlling concurrent access and memory.

### Offloading Alone Does Not Fix Overload

If a business executor has an unbounded queue, inbound can accept fast and pile up thousands of unprocessed messages. Bound:

- In-flight requests per connection and server-wide.
- Worker queue capacity and rejection/load-shedding policies.
- Max frame size and total retained buffer memory.
- Timeouts, task cancellation, and cleanup when a channel closes.
- Outbound pressure via `Channel.isWritable()` and write-buffer watermarks.

`ChannelConfig.setAutoRead(false)` can pause Netty from reading further from the transport during overload, yet **does not cancel** already-decoded frames or queued tasks. It is a supporting control, not a substitute for in-flight limits.

## 11. Error Handling: Do Not Lose Messages or Mask Pipeline Errors

Errors inside a handler can happen before, during, or after deciding to forward, transform, or consume. Your design must preserve clear ownership even along exception paths.

Example when validation throws before forwarding:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean transferred = false;
    try {
        validate(msg);
        transferred = true; // From here on, ownership moves downstream.
        ctx.fireChannelRead(msg);
    } finally {
        if (!transferred) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

This is an **illustrative ownership pattern**: `validate(...)` is application-defined. Setting `transferred=true` right before `fireChannelRead` marks the ownership handoff at event emission; if downstream handles the event and synchronously throws, upstream must not blindly re-release an already-transferred message. Production designs must also handle downstream exceptions and protocol-appropriate close/error policies.

### Exceptions and Error Responses

- On schema errors, you can either transform into `InvalidCommand` so the business handler chooses the error code, or consume and reply directly. Avoid **both** replying to the same input.
- On oversized frames or untrusted input, closing the channel per protocol and resource limits is often safer than trying to keep parsing.
- On outbound write failures, attach a `ChannelFuture` listener and close/retry appropriately; never equate write success with business success.
- When overriding `exceptionCaught(...)`, decide explicitly whether to log, forward, or close; never block the error path with JDBC or heavy synchronous logging.
- In TLS pipelines, `SslHandler` must decrypt ciphertext before plaintext codecs. Never feed undecrypted TLS bytes into business decoders.

### Logging and Sensitive Data

Never log entire messages, tokens, or sensitive payloads merely to prove a handler forwarded them. Instead measure counters, message type names, byte counts, rejection reasons, and bounded connection/trace IDs while avoiding high-cardinality metric labels.

## 12. Do TCP and UDP Share the Same Message-Decision Model?

At the **handler role** level, forward/transform/consume apply equally to TCP and UDP. However, input units and framing differ:

| | TCP | UDP |
| --- | --- | --- |
| Unit received from transport | Byte stream, possibly split or coalesced | `DatagramPacket` carrying a single datagram |
| Typical preparation step | Frame decoder then message decoder | Decode datagram content; inspect sender/recipient |
| Forward decision | Forward one decoded frame/message | Forward datagram or corresponding DTO |
| Transform | `ByteBuf` → `String`/`Command` | `DatagramPacket`/content → DTO + peer metadata |
| Consume | Process command or drop frame | Process or drop datagram |
| Ownership | Reference-counted `ByteBuf` | `DatagramPacket` and its content also carry refcount responsibilities |
| Delivery guarantees | TCP guarantees ordered bytes per connection | UDP does not guarantee delivery or ordering |

In UDP, never discard sender metadata when transforming a datagram into a DTO if downstream handlers must reply to the right peer. Construct a type like `ReceivedCommand(sender, command)` instead of keeping only the `String` body.

Example UDP handler:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    // Illustrative: read and consume one datagram, then reply to sender.
    ByteBuf data = packet.content();
    String command = data.toString(StandardCharsets.UTF_8);

    if ("PING".equals(command)) {
        ByteBuf reply = Unpooled.copiedBuffer(
            "PONG", StandardCharsets.UTF_8);
        ctx.writeAndFlush(new DatagramPacket(reply, packet.sender()));
    }
    // SimpleChannelInboundHandler<DatagramPacket> auto-releases
    // packet after the callback by default.
}
~~~

This snippet lives inside `SimpleChannelInboundHandler<DatagramPacket>` with appropriate imports. If dropping a message, do not manually call `release()` while auto-release is enabled. If passing `packet` or `packet.content()` to a worker for later processing, retain/copy according to lifecycle.

**Never equate** consuming a datagram with delivering a reply. UDP gives no business delivery confirmation; design retries, timeouts, anti-replay, and authentication at the application layer as needed.

## 13. Testing the Decisions Most Often Overlooked

`EmbeddedChannel` is great for verifying pipeline logic. However, a single "PING → PONG" test does not prove all ownership paths.

| Test case | Outcome to verify |
| --- | --- |
| Input split into fragments before delimiter | No command emitted until frame is complete |
| Two messages arrive in one inbound chunk | Exactly two corresponding messages reach downstream |
| Audit handler forwards | Downstream still processes message without duplication |
| Parser transforms | Downstream receives `Command`, never raw `String` again |
| Parser consumes DROP | No command emitted and no response written |
| Invalid message | Single consistent error policy, zero leaks |
| Forwarding `ByteBuf` from adapter | Downstream reads and releases properly |
| Forwarding `ByteBuf` from auto-releasing `SimpleChannelInboundHandler` | Proper `retain`, no use-after-release |
| `MessageToMessageDecoder` emits retained slice | Slice stays alive after input is released |
| Worker pool rejects task | Buffer does not leak; sends BUSY or closes per policy |
| Channel closes while worker is running | Late callback never writes to dead channel; resources cleaned up |
| Outbound blocked by handler | `ChannelPromise` marked failed/canceled properly; message released |
| Pipeline uses TLS | Decrypt/encrypt in proper order; never parse ciphertext as plaintext |

### Using the Leak Detector Deliberately

Netty includes leak detection for reference-counted objects. In suitable test environments, enable stricter leak-detection levels during investigation alongside `refCnt` checks and release-path assertions. Never treat **the absence of leak logs** as proof that every path is bug-free; some bugs surface only under load or late async completions.

### Limitations of EmbeddedChannel

`EmbeddedChannel` validates frame decoders, handlers, outbound messages, and memory releases in-memory. It **does not** replace real-socket integration tests for verifying OS-level TCP splitting/coalescing, real TLS handshakes with peers, true backpressure, or event-loop performance.

## 14. Misconceptions That Break Pipelines

| Misconception | Consequence | Correct approach |
| --- | --- | --- |
| "Not calling `fireChannelRead` means Netty cleans up everything automatically." | Leaks in adapters receiving `ByteBuf` | Consuming requires releasing if you own it |
| "Forwarding and then releasing is safe." | Downstream can read freed buffers | Transfer ownership once; never release the same reference |
| "`SimpleChannelInboundHandler` behaves like Adapter for auto-release." | Double release or use-after-release | Know `SimpleChannelInboundHandler`'s default `autoRelease` |
| "Adding input `ByteBuf` to decoder `out` needs no retain." | Decoder releases input before downstream reads it | `out.add(buf.retain())` or emit a retained slice |
| "Every TCP `channelRead` is one message." | Parser sees partial or coalesced frames | Place framing before application decoders |
| "Transforming a message and replacing a handler are the same." | Alters pipeline structure unintentionally | Distinguish data transformation from `pipeline.replace()` |
| "`ctx.writeAndFlush` also forwards inbound." | No command downstream, wrong event direction | Use `fireChannelRead` for inbound; `write`/`flush` for outbound |
| "You can ignore `ChannelPromise` when rejecting outbound." | Callers hang waiting on futures or miss errors | Fail promise explicitly and release message |
| "`MessageToMessageDecoder` can return only one output." | Artificially constrained parser design | `out` can accept 0..n outputs |
| "Workers can hold `ByteBuf` without retaining." | Buffer dies when callback returns | Copy or retain/release with explicit ownership |
| "`Channel.isWritable` measures pending business requests." | Backpressure fails to bound worker queues | Measure in-flight work, queues, and outbound watermarks separately |
| "One handler can forward the same mutable `msg` to multiple threads." | Races and unbalanced refcounts | Isolate data/ownership; never share mutable buffers |
| "Using async means handlers can call `join()`." | Blocks I/O EventLoop | Use callbacks/composition; never block |
| "Once decoding to `String`, inbound byte limits aren't needed." | Huge frames can accumulate in memory | Enforce frame length limits before decoding |

## 15. Reasoning Exercises

**Scenario:** A Netty TCP server has pipeline `LineBasedFrameDecoder → StringDecoder → AuditHandler → CommandParser → CommandHandler`. A client sends `"PING\nDROP\nECHO hi\n"`, arriving as one or more chunks. The parser produces `Command` for `PING` and `ECHO`, while dropping `DROP`.

1. **What should `AuditHandler` do so commands still reach the parser?** Observe briefly and call `ctx.fireChannelRead(msg)` exactly once. Do not release `msg` once ownership passes downstream.
2. **When the parser consumes `DROP`, does downstream receive `Command(DROP)`?** No. The parser adds nothing to `out`.
3. **If the parser takes `String` and returns `Command`, must you replace a handler in the pipeline?** No. That is message transformation via `MessageToMessageDecoder`, not `pipeline.replace()`.
4. **Should the terminal handler forward `Command` after handling it?** Normally no. It consumes the command and produces an outbound response instead of re-emitting the inbound command.
5. **If a `SimpleChannelInboundHandler<ByteBuf>` calls `ctx.fireChannelRead(buf)` directly, what bug can occur?** Handler auto-release can drop `refCnt` to 0 while downstream still needs it. Retain appropriately or adjust the ownership model.
6. **If a TCP client sends `PING` in two `write` calls, will the decoder emit two Commands?** No. The frame decoder accumulates until the newline, so a single `PING` frame produces one command.
7. **If an `OutboundHandler` blocks a write, what must it do besides skipping `ctx.write`?** Release the message per ownership and fail the `ChannelPromise` (or settle per contract) so futures never hang.
8. **If a worker receives a retained `ByteBuf` and the connection closes mid-task, who releases it?** The worker or whichever owner holds that retained reference must release it in cleanup/`finally`.
9. **To reply with an error `"DROP is not allowed"`, where should that happen?** Either the validator consumes and writes the error, or the parser emits `InvalidCommand` so the business handler replies. Pick one consistent contract to avoid duplicate responses.
10. **Why are integration tests still needed?** Because `EmbeddedChannel` does not measure real transport, TLS, OS socket scheduling, or event-loop lag under many live connections.

### Per-Handler Checklist

- [ ] I know whether the handler's input type is `ByteBuf`, `String`, `DatagramPacket`, or a DTO.
- [ ] In every conditional branch, messages are explicitly **forwarded, transformed, or consumed**.
- [ ] Never forward a message twice or both forward and release the same reference.
- [ ] Reviewed the exact auto-release contract of the handler base class used.
- [ ] When transforming a `ByteBuf` into a view, `retain`/`release` matches ownership.
- [ ] Outbound writes occur at the right position relative to encoders, with promises always completed.
- [ ] TCP framing, size limits, and invalid-schema handling are in place.
- [ ] No blocking work runs on I/O EventLoops; worker handoffs are bounded with cleanup.
- [ ] Tests cover forward, transform, consume, invalid input, timeouts, and closed channels.
- [ ] For UDP, sender/recipient addresses are preserved when transforming datagrams.

**Takeaway:** a well-designed Netty handler does not merely "receive a message"—it **explicitly decides its fate**. Forwarding hands ownership to the next handler; transforming produces a message suited for the next layer; consuming ends processing at the current layer. In all three cases, enforce proper event direction, clear ownership/refcount rules, a non-blocking `EventLoop`, and tests for easily overlooked paths.
