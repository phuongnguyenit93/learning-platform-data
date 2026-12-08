# MessageToMessageDecoder, Encoders, and Input Data Management

## 1. When a decoder creates a new message, who frees the old ByteBuf?

In a Netty TCP server, data typically flows through multiple layers: the socket receives bytes, a framing decoder determines message boundaries, a message decoder turns payloads into Java objects, and a business handler processes and responds. A pipeline might look like this:

```text
TCP socket
    ↓ raw ByteBuf, may contain partial or multiple frames
LengthFieldBasedFrameDecoder
    ↓ ByteBuf of one complete frame
MessageToMessageDecoder<ByteBuf>
    ↓ Command (business object)
BusinessHandler
    ↓ Response
MessageToMessageEncoder<Response>
    ↓ encoded ByteBuf
TCP socket
```

The questions arise: when `MessageToMessageDecoder<ByteBuf>` converts a buffer into a `Command`, **who releases the input buffer**? When a decoder wants to forward that exact buffer, can it write `out.add(msg)`? When an encoder receives a `ByteBuf` and creates a new buffer, must the encoder manually release the old buffer?

These questions relate directly to two bug classes:

- **Memory leak:** an input or output is no longer used yet no owner releases it.
- **Premature/double release:** an input or output is released before downstream finishes, leading to `IllegalReferenceCountException` or invalid data.

The lesson **"MessageToMessageDecoder, Encoders, and Input Data Management"** belongs to the **Reference Management** chapter in the `RUNTIME_NETWORK_ENGINE_NETTY` module. It clarifies ownership contracts when using Netty 4.x codecs, spanning TCP/UDP framing, `ByteBuf`, `ChannelPipeline`, `EventLoop`, TLS, backpressure, and `EmbeddedChannel` testing.

**Main takeaway:** `MessageToMessageDecoder` and `MessageToMessageEncoder` normally **auto-release the inputs they accept**, even when you do not call `release()` inside `decode/encode`. However, **outputs are your own responsibility**: outputs added to `out` are forwarded per the codec contract, while newly created objects not yet handed over must be cleaned up if an error occurs.

## 2. Distinguishing the two codec groups in Netty

The class names look similar, yet their input objects and processing boundaries differ.

| Codec | Typical input | Typical output | Primary responsibility |
| --- | --- | --- | --- |
| `ByteToMessageDecoder` | `ByteBuf` chunks from TCP | Complete frame or object message | **Cumulation**, handling partial reads, framing |
| `MessageToMessageDecoder<I>` | **An existing message** of type `I` | One or more new messages | Transforming messages, optionally filtering or splitting |
| `MessageToByteEncoder<I>` | Object message of type `I` | Bytes written into one output `ByteBuf` | Serializing object into bytes |
| `MessageToMessageEncoder<I>` | Object message of type `I` | One or more outbound objects | Transforming outbound messages |
| `MessageToMessageCodec<INBOUND_IN, OUTBOUND_IN>` | Inbound and outbound messages | Bidirectional | Combining both message-to-message roles |

**Do not use `MessageToMessageDecoder<ByteBuf>` as if it could reassemble partial TCP frames on its own.** When `channelRead` delivers half a frame, a message-to-message decoder receives that `ByteBuf` immediately. If the protocol requires complete length prefixes or delimiters, a framing layer or a cumulating decoder must precede it.

Example proper ordering for a length-prefixed protocol:

```java
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        4 + MAX_FRAME_PAYLOAD_BYTES, 0, 4, 0, 4),
    new CommandDecoder(),
    new CommandEncoder(),
    new CommandHandler()
);
```

Here `LengthFieldBasedFrameDecoder` receives the byte stream and emits exact payloads for each frame; `CommandDecoder` then turns each payload into an object. `CommandEncoder` sits **ahead of the business handler** so `ctx.writeAndFlush(command)` calls from business logic travel outbound in reverse through the encoder.

## 3. Input auto-release contract of MessageToMessageDecoder

`MessageToMessageDecoder<I>` is built on inbound handling. In Netty 4.x, a message **accepted** by the codec class is passed to `decode(ctx, msg, out)`. Afterward, the base class releases the input per contract via reference counting, even if you never call `msg.release()`.

Simple example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class Utf8FrameDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf msg,
            List<Object> out) {

        // Only valid if the prior stage emitted a complete frame.
        String value = msg.toString(StandardCharsets.UTF_8);
        out.add(value);

        // DO NOT call msg.release(): MessageToMessageDecoder
        // automatically frees the accepted input ByteBuf.
    }
}
```

If `msg.refCnt() == 1` before the decoder is called and no other owner exists, normally after `decode` finishes, the input reaches `refCnt() == 0`. The `String` output is a non-reference-counted Java object, so `ReferenceCountUtil.release(value)` has no effect on the ByteBuf region.

### 3.1. Auto-release applies to accepted messages

`MessageToMessageDecoder<I>` relies on an input message acceptance check, customizable via `acceptInboundMessage(msg)`.

- **Accepted input:** the decoder runs and the base class frees the input reference per contract.
- **Unaccepted input:** the decoder does not run on that object; it is forwarded for subsequent handlers to decide how to handle. Never assume every `Object` entering the pipeline will be released by this decoder.
- When the input is not `ReferenceCounted`, a contract utility release call does not turn it into a reference-counted object.

```java
// Decoder handles ByteBuf yet does not accept String:
new MessageToMessageDecoder<ByteBuf>() {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.copy());
    }
}
```

If an upstream handler unexpectedly emits a `String`, the non-matching input can continue downstream. Hence, a pipeline should document the exact **input/output types** of each codec, not merely the order of class names.

### 3.2. Do not call release again when already managed by the base class

**Wrong:**

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    try {
        out.add(msg.toString(StandardCharsets.UTF_8));
    } finally {
        msg.release(); // WRONG: base class will also auto-release input.
    }
}
```

If the input is freed here, the base class can release it a second time and throw `IllegalReferenceCountException`. To return the reference owned by the decoder, **simply let the method finish**; do not manually release an input owned by the codec.

## 4. out.add(...): transferring output ownership

Inside `decode(ctx, msg, out)`, the `out` list supplies the output messages the codec will forward to the next inbound handler.

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    String content = msg.toString(StandardCharsets.UTF_8);

    out.add(content); // Output is forwarded into the inbound pipeline.
}
```

An `out.add(output)` call is a **handoff point**. In typical codec logic:

1. The decoder processes the accepted input.
2. The decoder adds one or more outputs to `out`.
3. The base class fires each output in order through the inbound pipeline mechanism.
4. The receiving handler decides to consume/forward/release the output if it is reference-counted.

**Never add an output to `out` and also manually release it after the method returns.** If the output has a ref count, downstream may still need to use it.

### 4.1. No output: intentional message filtering

A decoder can filter or discard a message type:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    if (msg.readableBytes() == 0) {
        return; // Intentional drop: input is still auto-released.
    }

    out.add(msg.copy());
}
```

Here returning without `out.add` is intentional behavior: no message is forwarded. No extra release of input is needed. However, such filtering differs from **forgetting output due to a bug**; you need clear logging/metrics and protocol rules.

### 4.2. Multiple outputs from one input

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    // Example: a frame containing two distinct identifier bytes.
    if (msg.readableBytes() != 2) {
        throw new CorruptedFrameException("Expected exactly 2 bytes");
    }

    out.add(Integer.valueOf(msg.readUnsignedByte()));
    out.add(Integer.valueOf(msg.readUnsignedByte()));
}
```

One input can emit multiple messages downstream. That is why `out` is a list rather than a single object. If outputs are reference-counted, each entry must have **its own valid reference**; never add the same `ByteBuf` in two slots without additional ownership.

### 4.3. Do not manually call fireChannelRead for the same output

In a normal `MessageToMessageDecoder`, use `out.add(message)` to let the base class emit the message. Do not call both:

```java
out.add(message);
ctx.fireChannelRead(message); // WRONG: may emit the same message twice.
```

With a `ByteBuf`, two consumers could double-release the same reference; with commands having side effects, business handlers could execute twice.

## 5. Why is out.add(msg) dangerous?

In `MessageToMessageDecoder<ByteBuf>`, the following code is very bug-prone:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    out.add(msg); // WRONG if input is auto-released after decode().
}
```

The base class releases the input reference after `decode`. If you put **the input itself** into `out` without retaining an extra reference, downstream consumers can receive an object with a ref count of 0.

The right fix depends on your goal.

| Goal | How to do it | Cost and ownership |
| --- | --- | --- |
| Forward the input itself | `out.add(msg.retain())` | Retains an extra reference; downstream releases |
| Forward a slice of bytes | `out.add(msg.readRetainedSlice(n))` | No payload copy needed; has retained ownership |
| Forward a view sharing memory | `out.add(msg.retainedDuplicate())` | Aliases content; downstream releases |
| Create independent snapshot | `out.add(msg.copy())` | Copies data; new buffer has own owner |
| Decode into Java object | `out.add(new Command(...))` | Input auto-releases; output object need not be ByteBuf |
| Drop input | Add no output | Input auto-releases |

**Zero-copy forward example:**

```java
public final class RetainingPassThroughDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain());
    }
}
```

Reference sequence:

```text
Initial input ByteBuf:                 refCnt = 1
msg.retain():                          refCnt = 2
MessageToMessageDecoder auto-releases: refCnt = 1
Downstream receives output:            refCnt = 1
Downstream final release:              refCnt = 0
```

When using a memory-sharing view, reference counts preserve **lifetime** rather than guaranteeing immutable data. If the source could be compacted/modified while the consumer still uses it, copy or design synchronized ownership.

## 6. MessageToMessageEncoder: outbound input also has ownership

`MessageToMessageEncoder<I>` handles **outbound** events, converting a message of type `I` into one or more outbound outputs. Familiar pattern:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.util.List;

public final class CommandToTextEncoder
        extends MessageToMessageEncoder<Command> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            Command msg,
            List<Object> out) {

        out.add(msg.text()); // New Java object or immutable String.
    }
}
```

Suppose `Command` is a non-reference-counted application class. The encoder class handles releasing the input if it is reference-counted; for a plain `Command`, the release utility is a no-op.

Distinguish clearly:

- **Decoder:** inbound → `out.add(...)` → next inbound handler.
- **Encoder:** outbound → `out.add(...)` → next outbound handler toward transport.
- When an encoder transforms one `ByteBuf` into another `ByteBuf`, the encoder class **can also auto-release the accepted input**.
- An encoder must produce **at least one** valid output for an accepted input per standard Netty 4.x implementation contracts; do not use an encoder to arbitrarily drop messages. If outbound filtering is needed, design a proper handler and complete/fail the promise correctly.
- `ctx.writeAndFlush(msg)` from a business handler only traverses encoders positioned **ahead of the business context** on the outbound path.

### 6.1. Mistake when an encoder returns the same ByteBuf

```java
public final class BadByteBufEncoder
        extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg); // WRONG: input will be auto-released by encoder.
    }
}
```

Correct if you genuinely want to pass through the same bytes:

```java
public final class RetainedByteBufEncoder
        extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain()); // Output holds its own reference.
    }
}
```

Normally, if the goal is strictly pass-through, **there is no need to write a new encoder**. Remove unnecessary codecs to reduce overhead and opportunities for ownership mistakes.

### 6.2. Do not call ctx.write(...) and also out.add(...)

In `MessageToMessageEncoder`'s implementation, the base class writes outputs added to `out`. Calling `ctx.write(output)` manually for the same output and also calling `out.add(output)` can cause double writes, ordering issues, and double-release.

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command msg, List<Object> out) {
    ByteBuf encoded = encodeToByteBuf(ctx.alloc(), msg);
    out.add(encoded);             // Choose this path.
    // ctx.write(encoded);        // DO NOT write again.
    // ctx.flush();               // Do not arbitrarily interfere with flush.
}
```

Let the business layer decide `write/flush/writeAndFlush`, while the encoder focuses purely on serializing the message.

## 7. Real-world example: length-prefixed TCP protocol and Command

Design a simple protocol to illustrate each layer's responsibilities:

```text
| Length (4 bytes) | Version (1 byte) | Text length (2 bytes) | UTF-8 text |
|<-------------- frame length including prefix ------------------------------>|

Length: byte count from Version through end of UTF-8 text.
Version: 1.
Text length: actual UTF-8 byte count, not Java char count.
Max text: 4096 bytes.
```

Note that a single Unicode character can take multiple bytes in UTF-8. Length limits must be checked at the **byte** level, not merely via `String.length()`.

### 7.1. Business object containing no ByteBuf

```java
import java.util.Objects;

public final class Command {
    private final String text;

    public Command(String text) {
        this.text = Objects.requireNonNull(text, "text");
    }

    public String text() {
        return text;
    }
}
```

`Command` is a simple immutable object. It needs no `retain()/release()`, keeping business logic from holding onto inbound frame memory longer than necessary.

### 7.2. Decoder receiving one complete frame payload

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    public static final int MAX_TEXT_BYTES = 4096;
    public static final int MAX_PAYLOAD_BYTES = 1 + 2 + MAX_TEXT_BYTES;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {

        // ByteBuf already passed LengthFieldBasedFrameDecoder.
        // This is ONE payload, not an arbitrary TCP segment.
        if (frame.readableBytes() < 3) {
            throw new CorruptedFrameException("Incomplete command header");
        }

        int version = frame.readUnsignedByte();
        if (version != 1) {
            throw new CorruptedFrameException("Unsupported version");
        }

        int textLength = frame.readUnsignedShort();
        if (textLength > MAX_TEXT_BYTES
                || textLength != frame.readableBytes()) {
            throw new CorruptedFrameException("Invalid text length");
        }

        String text = frame.toString(
            frame.readerIndex(),
            textLength,
            StandardCharsets.UTF_8
        );

        out.add(new Command(text));

        // Do not call frame.release(): MessageToMessageDecoder
        // auto-releases input ByteBuf even when decoding fails.
    }
}
```

Workflow:

1. Framing decoder emits only a complete payload.
2. `CommandDecoder` reads the header and validates version/length.
3. It creates a new `Command` object and adds it to `out`.
4. `MessageToMessageDecoder` frees the accepted input `ByteBuf` reference.
5. Business handler receives `Command`, needing no awareness of the source frame's reference count.

**Example limitation:** `ByteBuf.toString(..., UTF_8)` may replace malformed UTF-8 byte sequences with replacement characters per charset decoder behavior. If the protocol requires rejecting invalid UTF-8 bytes, use a charset decoder with `CodingErrorAction.REPORT` or a dedicated validation step. Do not treat ordinary string decoding as strict UTF-8 validation.

### 7.3. Encoder producing a ByteBuf frame

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandEncoder
        extends MessageToMessageEncoder<Command> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command msg, List<Object> out) {

        byte[] textBytes = msg.text().getBytes(StandardCharsets.UTF_8);
        if (textBytes.length > CommandDecoder.MAX_TEXT_BYTES) {
            throw new EncoderException("Command text too long");
        }

        int payloadLength = 1 + 2 + textBytes.length;
        int totalLength = Integer.BYTES + payloadLength;

        ByteBuf frame = ctx.alloc().buffer(totalLength, totalLength);
        try {
            frame.writeInt(payloadLength);
            frame.writeByte(1);
            frame.writeShort(textBytes.length);
            frame.writeBytes(textBytes);

            out.add(frame); // Transfer frame ownership to codec.
        } catch (RuntimeException | Error error) {
            // If ownership not transferred due to encode error, free frame.
            frame.release();
            throw error;
        }
    }
}
```

In this example, `Command` is **not** reference-counted; `MessageToMessageEncoder` does not need to release an immutable Java object with its own backing array. The new output `ByteBuf` is allocated from the context's allocator, then ownership is transferred via `out.add(frame)` to the outbound path.

**Error path:** if writing the frame fails before `out.add` succeeds, we release the newly allocated frame. Placing `out.add` at the very end ensures no subsequent code can throw and cause the catch block to release an already-handed-over output. For complex encoders emitting multiple outputs, track each output already handed over instead of releasing everything in a single `finally`.

### 7.4. Full pipeline for a TCP server

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

public final class CommandInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            "frameDecoder",
            new LengthFieldBasedFrameDecoder(
                4 + CommandDecoder.MAX_PAYLOAD_BYTES,
                0, 4, 0, 4
            )
        );

        ch.pipeline().addLast("commandDecoder", new CommandDecoder());
        ch.pipeline().addLast("commandEncoder", new CommandEncoder());

        ch.pipeline().addLast("business",
            new SimpleChannelInboundHandler<Command>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, Command command) {
                    String reply = "PING".equals(command.text())
                        ? "PONG" : "ACK";

                    ctx.writeAndFlush(new Command(reply))
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx,
                        Throwable cause) {
                    cause.printStackTrace();
                    ctx.close();
                }
            }
        );
    }
}
```

Server bootstrap can use:

```java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

try {
    Channel server = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new CommandInitializer())
        .bind(9000)
        .sync() // Only in main thread, never in an event loop handler.
        .channel();

    server.closeFuture().sync();
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

The bootstrap snippet assumes the corresponding Netty imports and sits in `main` handling `InterruptedException`. The example set requires `Command`, `CommandDecoder`, `CommandEncoder`, and `CommandInitializer` on the classpath. Its purpose is to illustrate codec responsibility boundaries, not a complete production server.

Inbound and outbound flow:

```mermaid
sequenceDiagram
    participant N as TCP / Channel
    participant F as LengthFieldBasedFrameDecoder
    participant D as CommandDecoder
    participant B as Business Handler
    participant E as CommandEncoder
    N->>F: ByteBuf TCP fragments
    F->>D: Complete frame ByteBuf
    Note over D: validate + create Command<br/>input ByteBuf auto-releases
    D->>B: Command("PING")
    B->>E: ctx.writeAndFlush(Command("PONG"))
    E->>N: ByteBuf with length prefix
    Note over E: Command input processed<br/>Output ByteBuf transfers ownership outbound
```

### 7.5. Why does the encoder sit ahead of the business handler?

Outbound events from `ctx.writeAndFlush(...)` travel **backward toward HEAD** from the current context. If `CommandEncoder` is placed **after** the business handler in the pipeline, it can be bypassed; Netty may not know how to write a `Command` object straight to the socket.

Using `channel.writeAndFlush(...)` starts outbound from the tail; it can pass through more outbound handlers. Still, pipeline design should be right for the actual write call used, not rely on switching APIs to hide ordering bugs.

## 8. Direct comparison with ByteToMessageDecoder and MessageToByteEncoder

To avoid choosing the wrong class, ask three questions:

### 8.1. Is the input already a complete frame?

- **No:** you need `ByteToMessageDecoder` or a built-in framing decoder to cumulate bytes.
- **Yes:** `MessageToMessageDecoder<ByteBuf>` fits parsing the frame into an object.

A single TCP read may carry half a frame or multiple frames. You cannot merely look at `msg.readableBytes()` in one callback and assume it corresponds to one application-layer message.

### 8.2. Does outbound need to create a ByteBuf directly?

- `MessageToByteEncoder<Command>` lets `encode(ctx, Command, ByteBuf out)` write bytes directly into an output buffer managed by the framework per contract.
- `MessageToMessageEncoder<Command>` lets you create one or more outbound objects and add them to `List<Object> out`. If the output is a `ByteBuf`, the application creates and transfers ownership explicitly.
- For multiple outbound messages (such as splitting into multiple packets), message-to-message is more convenient.
- For a single simple byte layout, message-to-byte can be easier to read; choose based on contract and actual cost, not just names.

### 8.3. Want to combine both decoder and encoder into one class?

`MessageToMessageCodec<INBOUND_IN, OUTBOUND_IN>` can merge bidirectional logic when truly needed. Yet combining codecs **does not change** ownership rules: reference-counted inputs follow the auto-release contract, while outputs require valid references and clear lifecycles.

For newcomers, separating `CommandDecoder` and `CommandEncoder` usually makes debugging and testing easier, especially when pipelines involve TLS, compression, validation, or complex protocol message types.

## 9. Error handling: input auto-releases, but what about an unhanded output?

Suppose an encoder allocates a `ByteBuf`, begins writing a header, and then detects invalid data. The input is already managed by the framework, yet the newly created output not yet added to `out` must be freed.

**Wrong:**

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command input, List<Object> out) {
    ByteBuf frame = ctx.alloc().buffer();
    frame.writeInt(100);
    validate(input); // If this throws, frame loses its owner -> leak.
    out.add(frame);
}
```

**Correct:**

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command input, List<Object> out) {
    validate(input); // Validate before allocating if possible.

    ByteBuf frame = ctx.alloc().buffer();
    try {
        frame.writeInt(input.text().length());
        // Other writes per specific protocol...
        out.add(frame); // Ownership enters out at the final step.
    } catch (RuntimeException | Error error) {
        frame.release();
        throw error;
    }
}
```

`validate` here is a custom application function illustrating resource cleanup ordering. `String.length()` here is unsuitable as a real UTF-8 length prefix; in the full protocol example above, length is computed from UTF-8 byte count.

### 9.1. What happens to input if the decoder throws an exception?

For inputs accepted by `MessageToMessageDecoder`, **the base class still releases the input on its `finally` path**, even when `decode` throws an exception. Therefore, inside `decode` do not add `msg.release()` in a `catch` block "to make sure input is cleaned up."

However, self-allocated outputs **not yet** added to `out` remain the decoder's responsibility. For example, if you create `ByteBuf transformed = msg.copy()` and subsequent validation throws before `out.add(transformed)`, you must release `transformed` on the error branch.

### 9.2. Adding partial outputs then throwing

A decoder may emit multiple outputs. If after adding the first output to `out` it throws while building the second output, some codec mechanisms may still forward already-collected outputs or perform cleanup per the specific version's contract. **Do not assume all outputs are rolled back.**

Safe design:

1. Validate the entire structure whenever possible before emitting outputs.
2. With multi-output, track clearly which outputs have already been handed over.
3. If a newly created object has not been added to `out`, release it in the error branch.
4. Do not re-release an output already added to `out` just because a later step failed.
5. Test invalid-message cases and mid-conversion exception cases.

### 9.3. When input does not match the type

If a decoder/encoder **does not accept** a message under its type filter, the framework can forward the message intact rather than releasing it automatically. Thus, never treat `MessageToMessageDecoder<SpecificType>` as a "garbage collector" for arbitrary input types.

Type mismatches should be caught via pipeline contracts, tests, and a tail handler for unexpected types, rather than dropping reference-counted objects.

## 10. Ownership when passing a ByteBuf from a decoder through multiple handlers

In a multi-layer pipeline, reference counts must be tracked by **ownership**, not by handler count.

```text
[Framing Decoder]
   emits ByteBuf frame (refCnt=1, ownership transfers downstream)
        |
        v
[MessageToMessageDecoder<ByteBuf>]
   parses frame, out.add(new Command(...))
   auto-releases input ByteBuf -> refCnt=0
        |
        v
[BusinessHandler<Command>]
   processes Command; no ByteBuf to release
        |
        v
[MessageToMessageEncoder<Command>]
   creates response ByteBuf and out.add(response)
        |
        v
[Outbound/transport]
   receives response ByteBuf ownership
   releases when write finishes or is discarded
```

If the decoder produces a `retainedSlice` instead of a Java object, ownership differs:

```text
Input ByteBuf frame refCnt=1
    |
MessageToMessageDecoder:
    out.add(frame.retainedSlice(...)) -> refCnt=2
    |
framework auto-releases input         -> refCnt=1
    |
consumer receives slice               -> refCnt=1
    |
consumer releases slice               -> refCnt=0
```

**Note:** some view implementations share counters via an underlying reference or wrapper; do not inspect `refCnt()` on two wrappers to deduce they are two separate memory regions. `retain/release` calls must balance according to transferred ownership.

## 11. SimpleChannelInboundHandler at the end of the pipeline

After a `MessageToMessageDecoder<ByteBuf>`, the business handler usually receives a `Command` object. You can use:

```java
public final class CommandBusinessHandler
        extends SimpleChannelInboundHandler<Command> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Command command) {
        ctx.writeAndFlush(new Command("ACK"));
        // Command is not ReferenceCounted, no release needed.
    }
}
```

When output remains a `ByteBuf`, `SimpleChannelInboundHandler<ByteBuf>` defaults to **auto-releasing** accepted messages after `channelRead0`.

```java
public final class ConsumePayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf payload) {
        System.out.println("bytes=" + payload.readableBytes());
        // No manual release: handler auto-releases by default.
    }
}
```

If the business handler wants to keep the buffer across an async callback, it must `retain/copy` before the callback ends. Do not drop `payload` straight into a worker queue and let auto-release run as usual.

## 12. Async handoff: data crossing EventLoop and worker pool

Netty favors short callbacks that do not block the `EventLoop`. A message decoder can produce a small domain object to pass to a worker instead of keeping the `ByteBuf`. This is often the easiest option to manage:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
    // Convert payload to a small immutable String.
    String text = frame.toString(StandardCharsets.UTF_8);
    out.add(new Command(text));

    // Input is auto-released; ByteBuf is not passed to worker.
}
```

If a large byte region must be passed to another executor, define its owner and deadline.

### 12.1. Handing off a retained view to another consumer

```java
public final class PayloadViewDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        if (frame.readableBytes() < 4) {
            throw new CorruptedFrameException("Missing payload header");
        }

        int magic = frame.readInt();
        if (magic != 0x01020304) {
            throw new CorruptedFrameException("Invalid magic");
        }

        // Only the payload portion is forwarded.
        out.add(frame.readRetainedSlice(frame.readableBytes()));
    }
}
```

Here the output is a retained view; the decoder auto-releases the input, yet the view still holds a live reference. The consumer receiving the view must release it after processing. If the view enters a worker queue, it must be freed even if the task is cancelled or the executor rejects it.

### 12.2. Avoiding unbounded queues holding ByteBuf

A server can manage reference counts accurately and still run out of memory if `retainedSlice` instances sit in a queue longer than downstream can drain.

| Layer | What to limit |
| --- | --- |
| Frame decoder | `maxFrameLength` and frame arrival timeout |
| Message conversion | Output size, number of messages emitted from one input |
| Worker queue | Task count, total retained bytes, timeout/cancellation |
| Per channel | Pending request count and memory quota |
| Outbound | `isWritable()`, write-buffer watermarks, and quotas |
| JVM/container | Heap, direct memory, memory limits, and leak detection |

Never use `retain()` to "fix" backpressure. Retaining only extends valid lifetime; **it does not make downstream consume faster**.

### 12.3. Handoff and owner executor

If a worker thread gets a result and needs to update channel state:

```java
workerFuture.whenComplete((command, failure) -> {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (failure != null) {
                ctx.fireExceptionCaught(failure);
                return;
            }
            ctx.writeAndFlush(command);
        });
    } catch (RejectedExecutionException shuttingDown) {
        // Clean up result/resources still owned by worker.
    }
});
```

This is a workflow snippet; `workerFuture` is the future of an off-event-loop task, `command` must be valid for outbound encoders, and `RejectedExecutionException` must be imported. If the result contains a `ByteBuf`, the inactive-channel branch and executor-rejection branch must also release any reference not yet handed to outbound. Do not manually release a buffer already accepted by `ctx.writeAndFlush`.

## 13. UDP and ByteBufHolder: auto-release applies beyond ByteBuf

For UDP, Netty provides `io.netty.channel.socket.DatagramPacket`, which holds a `ByteBuf` payload alongside sender/recipient addresses. `DatagramPacket` is a reference-counted `ByteBufHolder`.

`MessageToMessageDecoder<DatagramPacket>` can transform datagrams into application objects:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.net.InetSocketAddress;
import java.util.List;

public final class DatagramTextDecoder
        extends MessageToMessageDecoder<DatagramPacket> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            DatagramPacket packet,
            List<Object> out) {

        int length = packet.content().readableBytes();
        if (length > 1400) {
            // Input holder is auto-released, even when throwing.
            throw new CorruptedFrameException("Oversized datagram");
        }

        byte[] copy = new byte[length];
        packet.content().getBytes(
            packet.content().readerIndex(), copy);

        out.add(new ReceivedDatagram(packet.sender(), copy));
    }
}

public final class ReceivedDatagram {
    private final InetSocketAddress sender;
    private final byte[] bytes;

    public ReceivedDatagram(InetSocketAddress sender, byte[] bytes) {
        this.sender = sender;
        this.bytes = bytes.clone(); // Keep data independent.
    }

    public InetSocketAddress sender() {
        return sender;
    }

    public byte[] bytes() {
        return bytes.clone(); // Avoid exposing internal mutable array.
    }
}
```

The two classes can live in separate Java files in a real project. The code illustrates ownership; imports for `CorruptedFrameException` and relevant Netty dependencies are required.

Here:

- `DatagramTextDecoder` receives the accepted packet.
- It copies content into an array so the output **does not depend on ByteBuf lifetime**.
- The base class auto-releases `DatagramPacket`, including its content per the holder contract.
- To forward the whole packet, you must call `out.add(packet.retain())` or use an appropriate retained duplicate/holder API.
- **Do not call `packet.content().release()` and then `packet.release()`** for the same ownership. That can be a double-release.

UDP preserves datagram boundaries, unlike a TCP byte stream, yet still requires payload limits and handling for loss/duplicates/reordering if the protocol demands it.

## 14. TLS, compression, and handler ordering affect input data

In a TLS pipeline, `SslHandler` processes ciphertext and decrypts it into application bytes before framing. A sensible configuration:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LengthFieldBasedFrameDecoder(
        4 + CommandDecoder.MAX_PAYLOAD_BYTES, 0, 4, 0, 4),
    new CommandDecoder(),
    new CommandEncoder(),
    new CommandBusinessHandler()
);
```

Inbound flow:

```text
TLS ciphertext
   → SslHandler decrypts
   → plaintext byte stream
   → framing into complete ByteBuf messages
   → MessageToMessageDecoder<ByteBuf>
   → Command object
   → business logic
```

Outbound flow goes in reverse:

```text
Command object
   → MessageToMessageEncoder<Command>
   → length-prefixed ByteBuf
   → SslHandler encrypts into TLS records
   → TCP transport
```

**Do not release `SslHandler`'s internal buffers** if the application does not own those references. The application only manages ownership of messages delivered to its handlers or outputs it creates per codec contracts.

TLS can add copy/transform steps, so using retained views in the application **does not mean end-to-end zero-copy**. Likewise, compression codecs typically convert an input into a new output with their own lifecycle; read each specific codec's contract rather than assuming every codec shares `MessageToMessageDecoder`'s exact rules.

## 15. Testing with EmbeddedChannel: input is auto-released

`EmbeddedChannel` runs a pipeline in memory and lets you inspect input/output/reference counts without opening real sockets. In the following tests, we intentionally use `ByteBuf` to verify ownership after a decoder or encoder runs.

### 15.1. Decoder converts ByteBuf into Command

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandDecoderTest {
    @Test
    void decoderReleasesAcceptedInputAndEmitsCommand() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandDecoder());

        ByteBuf input = Unpooled.buffer();
        input.writeByte(1);
        input.writeShort(4);
        input.writeBytes("PING".getBytes(StandardCharsets.UTF_8));

        try {
            assertTrue(channel.writeInbound(input));

            // Input ByteBuf belonged to codec; base class auto-released it.
            assertEquals(0, input.refCnt());

            Command output = channel.readInbound();
            assertNotNull(output);
            assertEquals("PING", output.text());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test invokes `CommandDecoder` directly, so the input is **the payload of one complete frame**, without the outer 4-byte length prefix. An end-to-end pipeline test needs the framing decoder and feeds the full frame.

### 15.2. RetainedSlice remains valid after input auto-release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageDecoder;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class RetainedSliceDecoderTest {
    @Test
    void downstreamOwnsRetainedSlice() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new MessageToMessageDecoder<ByteBuf>() {
                @Override
                protected void decode(
                        ChannelHandlerContext ctx,
                        ByteBuf msg,
                        List<Object> out) {
                    out.add(msg.readRetainedSlice(2));
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {7, 8, 9});

        try {
            assertTrue(channel.writeInbound(input));

            // Decoder class auto-released initial input ref;
            // retained slice still holds one reference.
            assertEquals(1, input.refCnt());

            ByteBuf slice = channel.readInbound();
            assertNotNull(slice);
            try {
                assertEquals(2, slice.readableBytes());
                assertEquals(7, slice.readUnsignedByte());
                assertEquals(8, slice.readUnsignedByte());
            } finally {
                slice.release();
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Do not manually release `input` in the test after passing it to `writeInbound()`, because initial ownership was handed over to the pipeline. The test only releases the retained output it retrieved from the inbound queue.

### 15.3. Encoder emits ByteBuf with length prefix

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandEncoderTest {
    @Test
    void encodesCommandIntoOneLengthPrefixedFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandEncoder());

        try {
            assertTrue(channel.writeOutbound(new Command("PING")));

            ByteBuf frame = channel.readOutbound();
            assertNotNull(frame);
            try {
                assertEquals(7, frame.readInt()); // 1 + 2 + 4
                assertEquals(1, frame.readUnsignedByte());
                assertEquals(4, frame.readUnsignedShort());
                assertEquals("PING",
                    frame.toString(
                        frame.readerIndex(), 4,
                        StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Because `EmbeddedChannel.writeOutbound(...)` is a helper that can perform write+flush, this test verifies encoder output and ownership after reading the message from the outbound queue. It does not prove how the kernel transmits TCP segments in production.

### 15.4. Testing that validation failure still releases input

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DecoderFailureOwnershipTest {
    @Test
    void invalidFrameDoesNotLeakInput() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandDecoder());

        ByteBuf invalid = Unpooled.buffer();
        invalid.writeByte(9);   // Unsupported version.
        invalid.writeShort(0);

        try {
            assertThrows(RuntimeException.class,
                () -> channel.writeInbound(invalid));
            assertEquals(0, invalid.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Netty typically wraps codec errors in `DecoderException` or throws a related exception type; the example test catches the superclass `RuntimeException` to focus on ownership, whereas diagnostic tests should verify the exact cause/frame validation for your application version.

### 15.5. Required test matrix

| Scenario | Expectation |
| --- | --- |
| Accepted `ByteBuf` → `Command` | Input is auto-released, `Command` proceeds |
| Type-mismatched input | Forwarded per contract, not wrongly auto-released |
| Decoder drops message | Input still released, no output |
| Decoder emits two outputs | Downstream receives in order; independent ownership |
| Decoder calls `out.add(msg)` without retain | Test catches invalid ref-count |
| Decoder uses `retainedSlice` | Output stays valid after input auto-release |
| Decoder uses `copy()` | Output independent when source changes |
| Encoder `ByteBuf` → `ByteBuf` | Input auto-releases, output has valid reference |
| Encoder emits protocol frame | Header, length, content correct |
| Validation error in decoder | Input released, no invalid output |
| Exception after allocating output | Unhanded output is released |
| Channel closes mid-async | Buffers in application queue cleaned up |
| Invalid `DatagramPacket` | Holder is auto-released |
| TCP fragmented across multiple reads | Framing decoder waits for full frame before message decode |
| Pipeline with TLS enabled | Codec only sees plaintext after TLS decryption |
| Outbound write fails | Future reflects failure, Netty manages accepted message |

## 16. Common mistakes and fixes

### Mistake 1 — Manually releasing input in decode/encode

```java
protected void decode(..., ByteBuf msg, List<Object> out) {
    ...
    msg.release(); // Wrong if codec class auto-releases accepted input.
}
```

**Fix:** remove the duplicate release; only release resources created by the method itself whose ownership has not been transferred.

### Mistake 2 — out.add(msg) without retain

```java
out.add(msg); // Input ByteBuf will be auto-released.
```

**Fix:** `out.add(msg.retain())` when forwarding the same input; or `out.add(msg.retainedSlice(...))` / `msg.copy()` depending on desired lifetime.

### Mistake 3 — Confusing framing with message decoding

A TCP read delivers half a frame, yet the codec tries to parse immediately and throws an error.

**Fix:** add `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder`, or a cumulating parser ahead of the message-to-message layer.

### Mistake 4 — Encoder allocates output then throws exception

The output `ByteBuf` has not entered `out`, leaving no owner to release it.

**Fix:** validate early, use `try/catch` to release unhanded objects, and put `out.add` at the end of the success branch.

### Mistake 5 — Releasing output after out.add

Downstream receives an invalidated buffer.

**Fix:** treat `out.add` as the ownership handoff point; do not release that output again.

### Mistake 6 — Forwarding output twice

The codec adds output to `out` and also manually calls `ctx.fireChannelRead` or `ctx.write` for the same object.

**Fix:** use the single forwarding mechanism managed by the codec; avoid duplicate messages/side effects.

### Mistake 7 — Keeping ByteBuf in an async task without retain

The callback finishes and the decoder auto-releases input; the worker later reads a `refCnt=0` buffer.

**Fix:** emit a decoded immutable object, or create a retained view/copy and release in the worker on every branch.

### Mistake 8 — No payload or output count limits

A malicious input can spawn too many messages, `ByteBuf`s, or tasks, overwhelming the executor.

**Fix:** set `maxFrameLength`, cap emitted message counts, timeouts, per-channel/global quotas, and backpressure.

### Mistake 9 — Using an encoder to drop messages without handling the promise

An input is accepted by the encoder yet emits no output, causing the write operation to fail per Netty's contract.

**Fix:** move outbound filtering into a dedicated handler with explicit promise and ownership handling; use encoders strictly to transform valid messages.

### Mistake 10 — Double-releasing DatagramPacket/content

Releasing `packet.content()` and then `packet`, or releasing `packet` after a codec already auto-released it.

**Fix:** follow the `ByteBufHolder` contract and only release references the handler truly owns.

### Mistake 11 — Placing the encoder on the wrong side in the pipeline

The business handler calls `ctx.writeAndFlush(Command)`, yet the encoder sits behind the business handler and is skipped.

**Fix:** place the encoder ahead of the business handler along the outbound direction, and verify with `EmbeddedChannel`.

### Mistake 12 — Blocking the EventLoop during message conversion

Calling synchronous JDBC or `Future.sync()` inside `decode/encode` stalls every channel sharing that loop.

**Fix:** keep codecs to fast parsing/serialization, offload heavy work with quotas, and dispatch results back to the owner executor.

## 17. Observing memory and reference counting in production

Do not wait for `OutOfDirectMemoryError` to discover ownership bugs. Key signals to watch:

| Signal | What to watch for |
| --- | --- |
| Netty resource leak warning | Was an accepted input or output forgotten without release? |
| Pooled/direct memory rising | Are buffers held too long in queues or retained views? |
| Pending request count | Is the producer throttled when downstream slows down? |
| Frame size distribution | Many frames near `maxFrameLength`? |
| Decoder exceptions | Invalid input, protocol desync, wrong version/length |
| Encoder exceptions | Invalid outbound data or unemitted output |
| EventLoop latency | Is codec parsing/copying doing too much work? |
| Outbound pending bytes | Are slow clients pinning encoded messages too long? |
| Handler/connection count | Are resources cleaned up on `channelInactive/handlerRemoved`? |

Netty provides `ResourceLeakDetector` with levels such as `SIMPLE`, `ADVANCED`, and `PARANOID`. Enable an appropriate level in test/staging, for example:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

The leak detector does not guarantee detecting every leak immediately. If a queue/static map still holds a `ByteBuf`, the wrapper remains reachable, so detection may be delayed or skipped under sampling. Therefore, you still need to monitor memory, queues, lifetimes, and write ownership tests.

## 18. An ownership-based codec review method

When reviewing a `MessageToMessageDecoder` or `MessageToMessageEncoder`, inspect in order:

1. **Input type:** does the codec receive `ByteBuf`, `DatagramPacket`, a Java object, or another type?
2. **Accepted input:** does the message pass `acceptInboundMessage/acceptOutboundMessage`? If not, who handles it next?
3. **Auto-release:** is accepted input already released by the base class? Is there a duplicate release inside `decode/encode`?
4. **Framing:** is the incoming message complete? Are TCP partial reads handled at an earlier stage?
5. **Validation:** are length, version, charset, and quotas checked before allocating/copying?
6. **Output ownership:** is every new `ByteBuf` added to `out` exactly once? If an error occurs before adding, is there cleanup?
7. **Retained views:** does the output share input storage? Are `retain()`/`retainedSlice()` used where required?
8. **Downstream:** who consumes and releases the final output? Is there an auto-releasing `SimpleChannelInboundHandler` or matching custom handler?
9. **Exception paths:** does failing mid-way leak or emit partial output that corrupts the protocol?
10. **Async boundary:** are reference-counted messages held across worker pools or timers? Who cleans up on cancellation/close?
11. **EventLoop:** does the codec perform unreasonable blocking/heavy CPU work?
12. **Tests:** do tests prove input `refCnt` is accurate, output is valid, error paths are clean, and fragmented TCP packets work?

### Design patterns to remember

```text
ByteBuf -> Command:
  out.add(new Command(...))
  (input ByteBuf is auto-released by codec)

ByteBuf -> retained view:
  out.add(msg.retainedSlice(...))
  (input auto-releases, output holds separate ref)

ByteBuf -> copy:
  out.add(msg.copy())
  (input auto-releases, copy has independent lifetime)

Command -> ByteBuf:
  create output; validate/write; out.add(output)
  (output ownership transfers outbound)

DatagramPacket -> object:
  copy/decode content + metadata; out.add(object)
  (accepted input holder is auto-released by codec)
```

## 19. Self-check questions and hands-on exercise

1. Does `MessageToMessageDecoder<ByteBuf>` auto-release accepted input? Who owns the output added to `out`?
2. Why is `out.add(msg)` usually wrong when `msg` is a `ByteBuf` auto-released by the decoder/encoder?
3. When should you choose `retain()`, `retainedSlice()`, or `copy()` to emit output?
4. Does `MessageToMessageDecoder` automatically assemble TCP frames split across multiple reads? Which class handles framing?
5. How do `MessageToMessageEncoder<Command>` and `MessageToByteEncoder<Command>` differ in output type and allocation responsibility?
6. If an encoder allocates a `ByteBuf` and validation fails before `out.add`, who must release that `ByteBuf`?
7. A decoder emits two outputs from one input. Why can't you add the same `ByteBuf` to `out` twice without retaining extra ownership?
8. If a decoder receives a message not matching its generic type, is that message always auto-released?
9. Why might a business handler calling `ctx.writeAndFlush(Command)` skip an encoder placed after it?
10. After `CommandDecoder` creates a Java object from `ByteBuf` and the input is released, does the Java object need releasing?
11. How does `DatagramPacket` differ from a plain `ByteBuf` in metadata and ownership?
12. Can `SimpleChannelInboundHandler<ByteBuf>` keep output across a worker thread? What must be done?
13. Why does `retainedSlice` preserve lifetime yet not guarantee data is an immutable snapshot?
14. In a TLS pipeline, should the application's `MessageToMessageDecoder<ByteBuf>` sit before or after `SslHandler`?
15. Why is accurate reference counting insufficient when a worker queue is unbounded?
16. What can `EmbeddedChannel` verify about auto-release and encode/decode, and what still requires TCP integration tests?

**Hands-on exercise:** implement a length-prefixed protocol with `CommandDecoder`/`CommandEncoder`. Write `EmbeddedChannel` tests verifying the input `ByteBuf` is released after the decoder emits an object, the encoder emits the exact prefix and content, error paths still release input, and `retainedSlice` survives auto-release. Intentionally try writing `out.add(msg)` without retain to observe the ref-count error. Next, attach a framing decoder and feed the same TCP frame in several inbound fragments; finally test with real TCP connections, TLS where appropriate, and a quota-limited producer to avoid overload.

## 20. Key takeaways

**`MessageToMessageDecoder` and `MessageToMessageEncoder` manage releasing the reference-counted inputs they accept; `decode/encode` manages output contents and ownership of newly created objects.** With `ByteBuf`, do not release input again inside the codec; to place the input itself or a view of it into `out`, retain a valid reference via `retain()/retainedSlice()/retainedDuplicate()`, while `copy()` creates independent data. Outputs already added to `out` must not be re-released by the producer. Separate TCP framing from message conversion, place encoders at the right outbound position, handle error/timeout/async cleanup, and test ref counts with `EmbeddedChannel`. Combining codecs with TLS, UDP, backpressure, and `EventLoop` discipline gives Netty applications clear ownership contracts that process data reliably without leaking or reading freed memory.
