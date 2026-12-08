# MessageToMessageDecoder and Object Transformation

## 1. Why Do We Need a Message Transformation Layer?

A Netty application typically processes data through multiple layers. TCP provides only a byte stream; the framing decoder establishes message boundaries; the next step converts a frame into a string, command, or DTO so the business layer does not have to parse individual bytes.

Example of a text protocol:

~~~text
TCP byte stream
   |
   v
LineBasedFrameDecoder
   |  ByteBuf: "PING"
   v
StringDecoder
   |  String: "PING"
   v
MessageToMessageDecoder<String>
   |  Command(kind=PING)
   v
BusinessHandler
   |  business logic, produces response
   v
StringEncoder -> TCP
~~~

`MessageToMessageDecoder<I>` is a Netty abstraction that **accepts a message of type I and produces zero, one, or more different messages**. It decouples message interpretation from business logic while providing reference-counted input management per the decoder contract.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this layer connects codecs/framing with `ChannelPipeline`, `EventLoop`, `ByteBuf`, reference counting, TCP/UDP, TLS, backpressure, and `EmbeddedChannel` testing. The goal is clear data transformation with accurate ownership and without blocking the `EventLoop`.

### Three Outcomes `decode()` Can Produce

~~~text
Input message
     |
     v
decode(ctx, input, out)
     |
     +---- out has no elements ------> Consume / drop per protocol
     |
     +---- out has one element ------> Transform 1 -> 1
     |
     +---- out has many elements ----> Transform 1 -> N
~~~

Examples:

- `"PING"` → `Command(PING)`: transforms one message into one object.
- `"BATCH"` → two commands: one message produces multiple objects.
- `"NOOP"` → no output: the decoder consumes the message without forwarding.
- Input does not match the decoder's accepted type: the framework forwards that message untouched without calling `decode()`.

**Key distinction:** `MessageToMessageDecoder` transforms a *message already delivered to the handler*. It does not assemble TCP fragments into a complete frame on its own. Framing must be handled beforehand, typically by a `ByteToMessageDecoder` or built-in framing decoder.

## 2. How Does MessageToMessageDecoder Work in a Pipeline?

An inbound pipeline flows from HEAD to TAIL:

~~~text
HEAD
  |
  v
[LineBasedFrameDecoder]
  |
  v
[StringDecoder]
  |
  v
[TextCommandDecoder: MessageToMessageDecoder<String>]
  |
  v
[BusinessHandler: ChannelInboundHandler]
  |
  v
TAIL
~~~

Each handler receives events from the preceding context. For `MessageToMessageDecoder`:

1. Netty checks whether the incoming message is accepted by the decoder.
2. If the type does not match, the message is forwarded to the next handler.
3. If accepted, Netty calls `decode(ctx, msg, out)`.
4. The decoder adds outputs to `List<Object> out`.
5. The framework forwards those outputs down the pipeline.
6. With default settings, the input is auto-released once the decoder finishes processing it.

**Never call `ctx.fireChannelRead(msg)` inside `decode()` to emit normal outputs.** Use `out.add(...)`. `MessageToMessageDecoder`'s framework takes care of forwarding output elements to the next handler.

### Differences From ChannelInboundHandlerAdapter

| Handling Aspect | `ChannelInboundHandlerAdapter` | `MessageToMessageDecoder<I>` |
| --- | --- | --- |
| Primary callback | `channelRead(ctx, msg)` | `decode(ctx, msg, out)` |
| Input type filtering | Manual check/cast | Default matcher for type I |
| Forwarding original message | Call `ctx.fireChannelRead(msg)` | Can call `out.add(msg.retain())` if re-emitting a ref-counted input |
| Transformation | Manually create output and call fire | Add outputs to `out` |
| Consuming | Do not forward; release manually if owned | Add no output; input is auto-released by default |
| Output count | Managed by handler manually | 0..N elements in `out` |
| Input auto-release | Not automatic per Adapter contract | Enabled by default for accepted messages |

### MessageToMessageDecoder Is Not ByteToMessageDecoder

| | `ByteToMessageDecoder` | `MessageToMessageDecoder<I>` |
| --- | --- | --- |
| Input | Byte stream in `ByteBuf` | A message already delivered by the pipeline |
| Cumulates TCP fragments | Yes, has cumulation | Does not cumulate byte streams |
| Primary purpose | Split frames / decode byte streams | Transform messages into other objects/messages |
| Per-channel state | Has internal cumulation | Depends on subclass state |
| Examples | Length-prefix, delimiter framing | String → Command, frame ByteBuf → DTO |

A `MessageToMessageDecoder<ByteBuf>` can still receive a `ByteBuf` holding an **incomplete frame** if no upstream framing handler is present. The generic type does not guarantee the content is complete. Proper design places this decoder after an appropriate framing step.

## 3. Class Structure and Key APIs

A basic decoder:

~~~java
public final class MyDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String message,
            List<Object> out) throws Exception {

        // Parse message and add outputs to out.
    }
}
~~~

| API | Role |
| --- | --- |
| `MessageToMessageDecoder<I>` | Base class for decoders accepting type I |
| `decode(ctx, msg, out)` | Subclass method defining how input is transformed |
| `acceptInboundMessage(msg)` | Decides whether the decoder accepts this message |
| `out.add(value)` | Adds one output message |
| `out.addAll(values)` | Adds multiple output messages |
| `super(false)` | Disables input auto-release; use only when managing ownership manually |
| `ReferenceCountUtil.release(msg)` | Decrements reference when code holds ownership |
| `CorruptedFrameException` | Signals malformed data/frame format |
| `DecoderException` | Wraps decode errors per Netty's codec mechanism |

### How Is Generic Type I Checked at Runtime?

Java generics undergo type erasure, yet Netty uses a type matcher to resolve the type parameter I declared by the subclass. For example:

~~~java
final class TextDecoder
        extends MessageToMessageDecoder<String> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String msg,
            List<Object> out) {
        out.add(new Command(msg));
    }
}
~~~

By default, this decoder accepts only messages matching `String`. A `ByteBuf` arriving at this stage will not be passed to `decode()`; it is forwarded untouched to the next handler.

If finer filtering rules are needed, override `acceptInboundMessage(Object)`. Ensure any rejected messages are expected to be handled downstream; if no downstream handler handles them, they may reach TAIL without a business consumer.

## 4. Converting String to DTO: Basic Example

Suppose a line-based protocol receives commands:

~~~text
PING
ECHO hello
NOOP
~~~

The business layer should not compare raw strings itself. We convert each line into a command:

~~~java
import java.util.Objects;

public final class Command {
    public enum Type {
        PING, ECHO
    }

    private final Type type;
    private final String argument;

    public Command(Type type, String argument) {
        this.type = Objects.requireNonNull(type);
        this.argument = argument == null ? "" : argument;
    }

    public Type type() {
        return type;
    }

    public String argument() {
        return argument;
    }
}
~~~

Decoder:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class TextCommandDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String line,
            List<Object> out) {

        if ("NOOP".equals(line)) {
            return; // Consume: emit no output.
        }

        if ("PING".equals(line)) {
            out.add(new Command(Command.Type.PING, ""));
            return;
        }

        if (line.startsWith("ECHO ")) {
            String argument = line.substring(5);
            out.add(new Command(Command.Type.ECHO, argument));
            return;
        }

        throw new CorruptedFrameException(
            "Unsupported command: " + line);
    }
}
~~~

Here:

- `PING` produces a `Command` DTO.
- `ECHO hello` produces a DTO with argument `hello`.
- `NOOP` is consumed by the decoder without emitting output.
- Invalid commands raise a decode error; closure/error-response policies are handled by the appropriate handler.

`Command` is a plain Java object, not reference-counted. Therefore, this output does not require `release()`.

### Why Should DTOs Be Immutable?

Immutable DTOs reduce risks when messages pass across multiple handlers or are offloaded to worker executors:

- Downstream handlers cannot accidentally mutate data still used by upstream handlers.
- No synchronization is needed on mutable fields when callbacks run on another executor.
- Controlled logging/tracing is possible without holding the original `ByteBuf`.
- The DTO's lifetime does not pin pooled direct memory.

Not every payload should be converted to a String; large/binary data may need a DTO holding metadata plus an ownership-managed view or copy.

## 5. One Input Producing Multiple Outputs: 1 → N Decoding

An envelope message may contain multiple sub-commands. For example, `BATCH` in the demo protocol expands into two commands:

~~~text
Input frame: "BATCH"
       |
       v
MessageToMessageDecoder<String>
       |
       +--> Command(PING)
       |
       +--> Command(ECHO, "batch")
~~~

Code:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        String message,
        List<Object> out) {

    if ("BATCH".equals(message)) {
        out.add(new Command(Command.Type.PING, ""));
        out.add(new Command(Command.Type.ECHO, "batch"));
        return;
    }

    // Other branches...
}
~~~

The framework forwards each output to the next handler in the order added to `out`. This is a major benefit of `MessageToMessageDecoder`: a parser can turn one transport-level message into multiple application-level events/commands.

**Always cap the output count.** If a tiny frame can generate millions of DTOs, the decoder can saturate the EventLoop's CPU and heap. Limit sub-command counts, batch sizes, and total work triggered by one input.

### 0 Outputs vs. Unaccepted Input

Two cases that are easy to confuse:

- Decoder **accepts** the input and `decode()` adds no output: the input is consumed and auto-released by default.
- Decoder **rejects** the input via `acceptInboundMessage()`: the framework forwards the message itself without calling `decode()`.

If you want to drop invalid messages, accept the type and explicitly add no output or throw a protocol error. Do not reject the input type expecting Netty to drop it automatically.

## 6. acceptInboundMessage(): Filtering by Content or Type

By default, the matcher checks generic type I. You can override it to accept only strings in a specific namespace:

~~~java
@Override
public boolean acceptInboundMessage(Object msg) {
    return msg instanceof String
        && ((String) msg).startsWith("CMD:");
}
~~~

If input is `"METRIC:..."`, this decoder skips `decode()` and forwards the input to the next handler. Therefore, the pipeline needs a handler capable of handling non-matching messages.

**Never put heavy business logic inside acceptInboundMessage().** This method must be fast, non-blocking, non-mutating, and must not retain buffers. It exists solely to decide whether the decoder accepts an input.

### Separating Type Filtering From Validity Checking

- `acceptInboundMessage()`: does this message belong to the kind this decoder handles?
- `decode()`: once accepted, is its content valid and how should it be transformed?

For instance, a decoder accepts `String` yet only understands commands starting with `CMD:`. A string lacking that prefix belongs to another handler; whereas `CMD:???` has the right prefix but invalid command syntax and should fail inside `decode()`.

## 7. MessageToMessageDecoder and Input Auto-Release

This is the most critical detail when input is a `ByteBuf` or a reference-counted holder.

By default, `MessageToMessageDecoder<I>` enables auto-release. For accepted messages, Netty invokes `decode()` and then releases the input reference per the class contract.

~~~text
Input ByteBuf (refCnt = 1)
          |
          v
MessageToMessageDecoder.decode(input, out)
          |
          +-- creates new output DTO
          |
          +-- framework auto-releases input
          |
          v
Output forwarded downstream
~~~

If the decoder turns a `ByteBuf` into a `String` or a DTO that copies data, the input can be auto-released after decoding while the output remains independent.

Example:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {

    byte[] bytes = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), bytes);

    String text = new String(bytes, StandardCharsets.UTF_8);
    out.add(new TextMessage(text));
    // Output shares no memory with input.
}
~~~

`TextMessage` is an application-defined DTO. Since the bytes were copied into a fresh array, the input can be safely auto-released after the callback.

### Do Not Release Input Again Inside decode()

Broken example:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    out.add(parse(input));
    input.release(); // WRONG while default autoRelease is enabled.
}
~~~

The framework will auto-release input after the callback. Calling `release()` again can drop refCnt to 0 early or cause a double release. With default decoders, **never manually release inputs accepted by the framework**.

## 8. When Output Shares Memory With Input

To avoid copying payloads, output can be a view of input. However, input will be auto-released after `decode()`, so output must hold an independent valid reference.

Wrong:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    ByteBuf payload = input.readSlice(input.readableBytes());
    out.add(payload); // Dangerous: unretained view, input is about to be released.
}
~~~

Correct:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    int index = input.readerIndex();
    int length = input.readableBytes();

    ByteBuf payload = input.retainedSlice(index, length);
    out.add(payload);
    // Framework releases input; retained output keeps its own reference.
}
~~~

The retained output passes downstream; the downstream handler must consume/forward/release per its ownership contract. If downstream is a default `SimpleChannelInboundHandler<ByteBuf>`, it auto-releases the output after the callback.

`retainedDuplicate()` can also be used when you need a view over the whole buffer with independent `readerIndex`/`writerIndex`. It shares backing bytes with input while retaining a reference; having separate indices **does not** copy byte contents or make them thread-safe.

### Multiple Outputs Sharing One Input

If one input is split into two regions:

~~~java
int start = input.readerIndex();
int firstLength = 4;
int secondLength = input.readableBytes() - firstLength;

out.add(input.retainedSlice(start, firstLength));
out.add(input.retainedSlice(start + firstLength, secondLength));
~~~

Each retained slice acquires a valid reference for its corresponding output. Downstream must release each output. Never retain only once and emit two independent views without verifying reference-counting semantics for both views.

### Use copy When Lifetimes Are Complex

`copy()` creates independent backing storage, simplifying ownership and cross-thread access at the cost of allocation and copying. When payloads are small or kept long-term in caches, copying just the needed bytes is often safer and cheaper than pinning a large direct allocation.

## 9. Allocating New Outputs and Handling Mid-Way Errors

If a decoder allocates a new `ByteBuf`, it must track buffer ownership before adding to `out`.

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        String input,
        List<Object> out) {

    ByteBuf encoded = ctx.alloc().buffer();
    boolean transferred = false;

    try {
        encoded.writeCharSequence(
            input, StandardCharsets.UTF_8);

        out.add(encoded);
        transferred = true; // Output was added to list handed to pipeline.
    } finally {
        if (!transferred) {
            encoded.release(); // Error before handoff.
        }
    }
}
~~~

This is an illustrative skeleton. If adding to `out` or earlier logic throws, the untransferred buffer must be freed. Once added to the output list per codec contract, never release that same reference again.

**A newly created output is not automatically protected just because it was allocated inside decode.** Ownership still needs an explicit handoff point.

### Multiple Outputs With an Error on the Second Output

If a decoder builds output A, adds it to `out`, then builds output B and fails before adding B, it must clean up untransferred B. Output A has already been handed over to the decoder's output emission mechanism. A clean design creates and hands off each output with explicit ownership tracking, or builds non-reference-counted DTOs before adding them.

For non-reference-counted DTOs, cleanup is simply dropping references; for `ByteBuf`/holders, the exact reference must be released.

## 10. Disabling Auto-Release: Only When Manual Ownership Is Truly Needed

You can call `super(false)` to disable auto-release:

~~~java
public final class ManualOwnershipDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    public ManualOwnershipDecoder() {
        super(false);
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf input,
            List<Object> out) {
        try {
            // Parse and create outputs.
        } finally {
            ReferenceCountUtil.release(input);
        }
    }
}
~~~

This is a skeleton: with auto-release disabled, the decoder is responsible for releasing accepted inputs on **every path**, including exceptions. Do not release input if you transferred that very reference elsewhere, because ownership has moved.

Unless there is a special requirement, keep the default `autoRelease=true`. Manual management multiplies error paths that require testing.

## 11. Proper Pipeline Order: Framing First, Object Transformation Second

For a line-based TCP protocol, an example pipeline:

~~~java
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("string", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("command", new TextCommandDecoder())
    .addLast("business", new CommandHandler());
~~~

Data flow:

1. `LineBasedFrameDecoder` receives the byte stream, waits for newline, and emits a complete frame.
2. `StringDecoder` converts the frame `ByteBuf` into a `String`.
3. `TextCommandDecoder` converts the String into a `Command`.
4. `CommandHandler` handles only the DTO without knowing byte framing.

Placing `TextCommandDecoder` before `StringDecoder` prevents it from receiving Strings; depending on the matcher, inputs may pass straight through untransformed. Omitting the frame decoder lets a TCP read hold half a line or multiple concatenated lines; StringDecoder does not establish message boundaries.

### Outbound Flows Backward

If the business handler writes a `String`:

~~~text
Inbound:
HEAD -> frame -> StringDecoder -> CommandDecoder -> Business

Outbound:
Business -> StringEncoder -> transport
~~~

`StringEncoder` must sit closer to HEAD than the write-initiating context. `MessageToMessageDecoder` is an **inbound** decoder; to convert DTOs into ByteBufs outbound, use `MessageToMessageEncoder` or another appropriate encoder.

## 12. Complete Testing Example With EmbeddedChannel

The test suite below demonstrates:

- A `PING` line yields one Command.
- `ECHO` yields one Command with payload.
- `BATCH` yields two Commands.
- `NOOP` yields zero outputs.
- Fragmented TCP input emits no command before newline.

`Command` and `TextCommandDecoder` come from section 4.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class MessageToMessageDecoderCheck {

    private static void expectCommand(
            EmbeddedChannel channel,
            Command.Type type,
            String argument) {

        Command command = channel.readInbound();
        if (command == null) {
            throw new AssertionError("Missing command " + type);
        }
        if (command.type() != type ||
                !command.argument().equals(argument)) {
            throw new AssertionError("Unexpected command output");
        }
    }

    private static void expectNoCommand(EmbeddedChannel channel) {
        Object extra = channel.readInbound();
        if (extra != null) {
            throw new AssertionError("Unexpected output: " + extra);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new TextCommandDecoder()
        );

        try {
            // Incomplete line; framing has not emitted yet.
            boolean emitted = channel.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));

            if (emitted) {
                throw new AssertionError("Incomplete line emitted output");
            }
            expectNoCommand(channel);

            // Finish PING, plus additional lines.
            channel.writeInbound(Unpooled.copiedBuffer(
                "NG\nECHO hello\nBATCH\nNOOP\n",
                StandardCharsets.UTF_8));

            expectCommand(channel, Command.Type.PING, "");
            expectCommand(channel, Command.Type.ECHO, "hello");
            expectCommand(channel, Command.Type.PING, "");
            expectCommand(channel, Command.Type.ECHO, "batch");
            expectNoCommand(channel);

            System.out.println("PASS: 0..N object transformation");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`Command` is a plain Java object, so the test does not release each Command. `finishAndReleaseAll()` cleans up any remaining reference-counted messages inside EmbeddedChannel. If a test reads a `ByteBuf` via `readInbound()`, the test takes ownership and must release it.

### Dedicated Test for Retained ByteBuf Outputs

For a decoder producing `retainedSlice()`, verify downstream can read the output after input is auto-released:

~~~java
ByteBuf frame = Unpooled.copiedBuffer(
    "DATA", StandardCharsets.US_ASCII);

EmbeddedChannel ch = new EmbeddedChannel(
    new MessageToMessageDecoder<ByteBuf>() {
        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf input,
                List<Object> out) {
            out.add(input.retainedSlice(
                input.readerIndex(), input.readableBytes()));
        }
    });

try {
    ch.writeInbound(frame);

    ByteBuf output = ch.readInbound();
    if (output == null) {
        throw new AssertionError("Missing retained output");
    }
    try {
        if (!"DATA".equals(
                output.toString(StandardCharsets.US_ASCII))) {
            throw new AssertionError("Wrong payload");
        }
    } finally {
        output.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
~~~

This illustrative test needs imports for `ByteBuf`, `ChannelHandlerContext`, `MessageToMessageDecoder`, and `List`. After `writeInbound()` finishes, the input has been auto-released; the retained output remains alive until the test releases it.

## 13. Decode Errors and Handling

Common errors inside `decode()`:

- Incorrect prefix or syntax.
- Unsupported enum/command value.
- Payload exceeds size or violates schema.
- Invalid charset per protocol.
- Missing required field.
- Input converted to wrong type by an upstream handler or misplaced in pipeline.

Example:

~~~java
if (!message.startsWith("CMD:")) {
    throw new CorruptedFrameException("Missing CMD prefix");
}
~~~

Exceptions thrown by decoders may be wrapped by Netty in `DecoderException` per codec machinery. Downstream handlers or the pipeline's `exceptionCaught()` must decide whether to:

- Send a protocol error and keep the connection if synchronization remains intact.
- Close the channel when boundaries/formats can no longer be trusted.
- Record metrics and log metadata in a controlled manner.
- Never log tokens, PII, or sensitive payloads.

**Do not turn every error into zero output.** If a decoder silently drops malformed messages, the client may never learn the request was rejected and wait indefinitely for a response. Use zero output only when the protocol explicitly defines an ignorable message type, like `NOOP` in the example.

## 14. MessageToMessageDecoder With Binary Protocols

A `ByteBuf` input can be transformed into a binary DTO. Suppose after framing a frame looks like:

~~~text
+-------------+---------------------+
| type: 1 byte| payload: remaining  |
+-------------+---------------------+
  0x01 = TEXT
  0x02 = HEARTBEAT
~~~

The decoder can build an independent DTO by copying:

~~~java
public final class BinaryMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (!frame.isReadable()) {
            throw new CorruptedFrameException("Missing message type");
        }

        int start = frame.readerIndex();
        int type = frame.getUnsignedByte(start);
        int payloadLength = frame.readableBytes() - 1;

        if (type == 1) {
            byte[] payload = new byte[payloadLength];
            frame.getBytes(start + 1, payload);
            out.add(new TextMessage(
                new String(payload, StandardCharsets.UTF_8)));
            return;
        }

        if (type == 2) {
            if (payloadLength != 0) {
                throw new CorruptedFrameException(
                    "Heartbeat must not contain payload");
            }
            out.add(new HeartbeatMessage());
            return;
        }

        throw new CorruptedFrameException(
            "Unknown message type: " + type);
    }
}
~~~

`TextMessage` and `HeartbeatMessage` are application DTOs. The decoder uses `getUnsignedByte/getBytes` so it does not mutate input's reader index; input is auto-released after decode. If the protocol includes a checksum or internal length field, validate them before constructing DTOs.

### Avoiding Copies for Large Payloads

You can emit a retained slice instead of copying, though the DTO must then implement an explicit buffer ownership contract. For example:

~~~java
public final class BinaryPayload implements ReferenceCounted {
    private final int type;
    private final ByteBuf content;

    // retain/release/refCnt methods delegated
    // to content or using a suitable Netty holder.
}
~~~

This is a design sketch, not a full implementation. When writing a custom reference-counted holder, implement the entire `ReferenceCounted` contract properly, including retain/release/touch and deallocation. If you prefer not to carry buffer ownership into the business layer, copying into a plain DTO is usually simpler.

## 15. How Are Non-Matching Input Types Forwarded?

Suppose the pipeline is:

~~~text
HEAD -> StringToCommandDecoder -> MetricsHandler -> TAIL
~~~

The decoder's generic I is String. When an input is a `ByteBuf`, the matcher rejects it, so the framework forwards the message untouched to `MetricsHandler`. `decode()` is not called and the input is not auto-released by that decoder.

Consequences:

- Do not assume a decoder receives every inbound message type.
- Do not write cleanup code for rejected inputs as if the decoder owned them.
- Place handlers for non-matching message types at appropriate spots.
- If the pipeline ends with no consuming handler, ensure a clear drop/release point to avoid leaks for reference-counted messages.

### Custom acceptInboundMessage

You can accept multiple types or filter by conditions:

~~~java
@Override
public boolean acceptInboundMessage(Object msg) {
    return msg instanceof String
        && ((String) msg).startsWith("CMD:");
}
~~~

Strings not starting with `CMD:` are forwarded untouched. This provides type/prefix-based dispatch, though it should not replace an overly complex business router. Splitting separate decoders per message kind can be easier to test.

## 16. Relationship With MessageToMessageEncoder

Decoders handle inbound; encoders handle outbound:

| | Decoder | Encoder |
| --- | --- | --- |
| Class | `MessageToMessageDecoder<I>` | `MessageToMessageEncoder<I>` |
| Direction | Inbound HEAD → TAIL | Outbound TAIL → HEAD |
| Key method | `decode(ctx, msg, out)` | `encode(ctx, msg, out)` |
| Example | String → Command | Command → ByteBuf |
| Default input auto-release | Yes for accepted messages | Yes for accepted messages |
| Output | Next inbound messages | Next outbound messages |

An encoder can accept a `Command` and produce a `ByteBuf` frame containing header + payload. When creating reference-counted outputs, transfer ownership into the output list properly and clean up on errors before handoff. If an output shares input memory, retain or copy per the auto-release contract.

**Never call `ctx.writeAndFlush()` inside `encode()` instead of adding to the output list.** Like the decoder, the encoder relies on framework-managed output forwarding; add results to `out`.

## 17. Performance, Allocations, and the EventLoop

Every decode from String → DTO allocates new objects. This is an intentional cost of layering, yet must be bounded:

- **Input size:** cap frames before decoding.
- **Output count:** cap batch/command counts spawned from one message.
- **String allocations:** avoid re-decoding the same payload across handlers.
- **Parsing CPU:** never run heavy work on the I/O EventLoop.
- **Worker queues:** when offloading, use bounded queues and handle rejections.
- **Reference counting:** avoid retaining large buffers when DTOs need only a few small fields.
- **Backpressure:** control inbound reads, in-flight requests, and outbound writability.

`MessageToMessageDecoder` normally runs on the handler/channel's executor. If `decode()` runs heavy regexes, large decompressions, or complex parsing, the EventLoop can stall. Bound input length/depth, measure latency, and offload appropriate tasks after producing data with clear ownership.

### Offloading Input to a Worker and Handling Queue Rejection

If a decoder needs to offload work to a worker, the retained view must have an explicit owner. The example below consumes input, retains a dedicated reference for the worker, and lets the worker release it in `finally`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncInspectDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    private final Executor workerPool;

    public AsyncInspectDecoder(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf input,
            List<Object> out) {

        ByteBuf retained = input.retainedDuplicate();
        try {
            workerPool.execute(() -> {
                try {
                    inspectPayload(retained);
                } finally {
                    retained.release();
                }
            });
            // No output added: input is consumed by async work.
            // Framework still auto-releases original input reference.
        } catch (RejectedExecutionException rejected) {
            // Task never took ownership; decoder stays responsible.
            retained.release();
            throw rejected;
        }
    }

    private static void inspectPayload(ByteBuf payload) {
        // Read payload only while worker owns the retained view.
    }
}
~~~

This is a skeleton; the executor needs a bounded queue and explicit rejection policy. Avoid `CallerRunsPolicy` when tasks can be submitted from the I/O EventLoop, as an overloaded worker pool would force the calling thread to run heavy work. When a worker needs to send a response, schedule the short write back onto the channel's executor and check whether the channel is still active; never use the retained view after the worker releases it.

### Can Stateful Handlers Be Shared?

A decoder using only constants and holding no per-channel state can be designed thread-safe. However, never annotate with `@Sharable` merely because a class extends `MessageToMessageDecoder`. If mutable counters, temporary caches, parser state, or pending messages sit in fields, analyze concurrency carefully. Stateful per-connection decoders are normally instantiated separately in `ChannelInitializer`.

## 18. Testing and Diagnostics

Beyond happy-path tests, verify:

| Scenario | What to Verify |
| --- | --- |
| Valid input of matching type | Decoder emits expected DTO |
| Matching type, NOOP | Zero outputs emitted, input auto-released |
| Matching type, invalid syntax | Clear exception/policy |
| Non-matching input type | Forwarded untouched |
| One input yielding multiple outputs | Exact count and ordering |
| Output is a retained ByteBuf | Survives input auto-release |
| Decoder allocates output then errors | No leak of untransferred output |
| Worker executor rejects task | Retained buffer is released |
| Fragmented TCP frame | Only framing decoder waits; object decoder sees no fragments |
| Coalesced frames | Each frame turns into exact objects |
| Channel closes during async work | No late response writes; ownership cleaned up |
| Oversized payload | Rejected before creating many objects |

### Using EmbeddedChannel

`EmbeddedChannel` is ideal for verifying pipeline wiring, output types, output counts, and refcounts. When reading a `ByteBuf` via `readInbound()` or `readOutbound()`, the test takes ownership and must release it. Plain DTOs need no release.

For protocol errors, assert either the thrown exception or what arrives at `exceptionCaught()` depending on test setup; do not rely solely on `writeInbound()` returning true/false, since that flag merely reflects whether inbound messages entered the queue, not full decoder semantics.

### Leak Detector

Netty includes `ResourceLeakDetector` to help track unreleased buffers. Enable an appropriate level in test environments and use `touch("decoder output")` to add hints. Absence of leak warnings does not prove all ownership paths are bug-free; test failure/cancel/close paths and verify refcounts directly.

## 19. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Using `MessageToMessageDecoder` to cumulate TCP fragments | Parser receives partial frames | Place ByteToMessageDecoder/framing ahead |
| Calling `ctx.fireChannelRead()` inside decode instead of `out.add()` | Broken output flow or duplicate handling | Add outputs to `out` list |
| Releasing input manually while autoRelease is enabled | Double release | Let framework release input |
| Adding input ByteBuf to `out` without retaining | Output dies after callback | Use retained slice/duplicate or copy |
| Forgetting to release new output on error before handoff | Leak | Track temporary output ownership |
| Thinking non-matching inputs are dropped | Message passes onward potentially unhandled | Understand acceptInboundMessage and downstream pipeline |
| Returning zero outputs on bad message without replying | Client hangs waiting forever | Emit protocol error or drop intentionally |
| Creating unbounded DTOs from a batch | EventLoop/heap overload | Cap output count and batch size |
| Parsing huge JSON/XML on EventLoop | Latency spikes across other channels | Bound inputs, offload CPU-heavy work |
| Sharing decoder with mutable state | Cross-connection race conditions | Per-channel instance or proven thread-safe sharable |
| Treating StringDecoder as a framing decoder | TCP fragments misparsed | Frame first, then decode Strings |
| Holding ByteBuf inside DTO without ownership contract | Leak or use-after-release | Copy or build proper reference-counted holder |
| Testing only single-output cases | Misses 0..N behavior | Test zero, one, and multiple outputs |
| Not testing rejected input types | Reference-counted messages can hit TAIL | Verify downstream handles/drops properly |

## 20. Practice Exercises

**Scenario:** A TCP server receives UTF-8 lines via `LineBasedFrameDecoder`, converts them to String, and then uses `MessageToMessageDecoder<String>` to construct commands. A `"BATCH"` line may generate up to 10 commands; `"NOOP"` emits zero outputs.

1. **If a client sends half a line, should MessageToMessageDecoder buffer partial Strings itself?** No. The framing decoder must cumulate bytes up to the delimiter; the String/object layer receives only complete frames.
2. **What must happen when one input generates two commands?** Add both to `out` in order; the framework forwards each output individually.
3. **Why not call `ctx.fireChannelRead(command)` inside decode?** Use `out.add(command)` so the framework manages the output list and ownership.
4. **If the decoder receives a ByteBuf and creates a retainedSlice, who releases?** The decoder auto-releases the input; downstream receives the retained output and must release per handler contract.
5. **What happens if the decoder receives a ByteBuf not matching its generic type I?** The matcher skips `decode`; the message is forwarded untouched.
6. **If NOOP produces no output, must you manually release the String?** Not needed; String is not reference-counted. If the input were a ByteBuf, the framework auto-releases it by default.
7. **If the parser allocates an output ByteBuf and throws before adding it to `out`, what must it do?** Release the temporary output still owned by the decoder.
8. **If a batch expands to 100,000 commands, what can happen?** Allocation and CPU spike on the EventLoop; cap batch/output counts and apply backpressure.
9. **Can you annotate a decoder with `@Sharable` just because it extends MessageToMessageDecoder?** No. You must prove the subclass is stateless/thread-safe and holds no per-channel data.
10. **Can MessageToMessageDecoder replace ByteToMessageDecoder on a TCP stream?** Not when cumulating and framing a byte stream; a framing decoder is still required beforehand.

### MessageToMessageDecoder Design Checklist

- [ ] Define input type I and exact decoder placement in pipeline.
- [ ] Ensure proper upstream framing over TCP.
- [ ] Distinguish accepted inputs from non-matching inputs forwarded onward.
- [ ] Emit 0..N outputs inside `decode` using `out.add()` / `out.addAll()`.
- [ ] Never call `ctx.fireChannelRead()` manually for normal outputs inside `decode`.
- [ ] Understand default auto-release on accepted inputs.
- [ ] When outputs share input ByteBuf memory, use retained views or copies.
- [ ] Release temporary reference-counted outputs if errors happen before handoff.
- [ ] Bound input size and maximum output count per message.
- [ ] Avoid blocking or unbounded CPU-heavy work on the EventLoop.
- [ ] Test zero/one/many outputs, invalid inputs, rejected types, and refcounts.
- [ ] For stateful handlers, share only if thread safety is proven.

**Takeaway:** `MessageToMessageDecoder<I>` transforms **an input message already delivered by the pipeline** into **0..N output messages**. Use `out.add()` to emit outputs, understand default input auto-release, and retain valid references if outputs share memory. Place TCP framing ahead of it, bound work per message, and test zero-output, multi-output, error, and ownership paths so your Netty pipeline runs reliably.
