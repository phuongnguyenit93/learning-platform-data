# ByteToMessageDecoder and Cumulating Incomplete Data

> **Chapter:** Codecs and Framing  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, TCP/UDP; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

A TCP client sends a four-byte `PING` message. On the server side, the application has no guarantee that all four bytes will arrive together in a single `channelRead` invocation. The kernel or transport might deliver `PI` first, then `NG` later; or multiple distinct messages might arrive in the same chunk of data. If a handler tries to decode a command when **not enough bytes are available**, it will produce invalid requests, corrupt framing alignment, or lose the missing portion of data.

In Netty, `ByteToMessageDecoder` is the base class for **turning a stream of inbound ByteBufs into complete messages** by **cumulating incomplete data** across multiple reads. It serves as a critical bridge between the TCP byte stream and the application protocol: leftover bytes are kept in a *cumulation buffer*; when new data arrives, `decode(...)` is retried; only frames with sufficient data are added to `out` and forwarded to downstream handlers.

The challenge is not merely "concatenating two ByteBufs": you must maintain `readerIndex` properly, avoid reading past available bytes, limit frame sizes to prevent memory exhaustion, and manage the `refCnt` of emitted ByteBufs. This lesson covers the mechanism, Netty 4.x examples, `EmbeddedChannel` testing, and common real-world pitfalls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP does not preserve message boundaries and when a framing decoder is needed.
2. Describe the roles of `ByteToMessageDecoder`, `decode(ctx,in,out)`, and *cumulation*.
3. Distinguish between **incomplete header**, **complete header with missing payload**, **one complete frame**, and **multiple concatenated frames**.
4. Write a safe length-prefix decoder that leaves `readerIndex` unchanged when a frame is incomplete.
5. Use `getInt`, `markReaderIndex/resetReaderIndex`, `skipBytes`, and `readRetainedSlice` in the right contexts.
6. Understand the relationship between the decoder's cumulation buffer and reference counting of emitted frames.
7. Avoid emitting messages without consuming bytes, non-advancing decode loops, and out-of-bounds access errors.
8. Choose between a custom decoder and `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder`, or `DelimiterBasedFrameDecoder`.
9. Bound frames, connections, and timeouts to mitigate memory retention, slow clients, and backpressure.
10. Test partial headers/payloads, multi-frame buffers, invalid lengths, and responses through a bidirectional pipeline.
11. Understand how `AUTO_READ`, TLS, UDP, and offloading work to another executor affect cumulation.

## 2. TCP Is a Byte Stream, Not a Message Queue

Suppose the protocol specifies that each message starts with the payload byte length. A client sends two frames in succession:

```text
Frame 1: [00 00 00 04] [50 49 4E 47]          = length 4, "PING"
Frame 2: [00 00 00 05] [48 45 4C 4C 4F]       = length 5, "HELLO"
```

TCP preserves byte order, not the sender's "write calls". The server may receive:

| Netty Byte Read | Possible Arriving Content | What the Decoder Must Do |
| --- | --- | --- |
| Read 1 | `00 00` | Retain it because the 4-byte header is incomplete |
| Read 2 | `00 04 50 49` | Length=4 is known, but only 2 payload bytes have arrived |
| Read 3 | `4E 47 00 00 00 05 48` | Finish PING; retain the start of the next frame |
| Read 4 | `45 4C 4C 4F` | Finish HELLO |
| Another run | Both frames at once | Emit both messages |

```mermaid
flowchart TB
    R1["TCP inbound: chunk 1"] --> C["Cumulation ByteBuf"]
    R2["TCP inbound: chunk 2"] --> C
    R3["TCP inbound: chunk 3"] --> C
    C --> D{"Header and payload complete?"}
    D -->|No| W["Keep incomplete bytes; wait for new bytes"]
    D -->|Yes| F["Emit one frame ByteBuf to out"]
    F --> N{"Enough bytes for another frame?"}
    N -->|Yes| D
    N -->|No| W
```

**One `channelRead` call does not correspond to one frame.** A single I/O cycle may deliver multiple `ByteBuf`s; one `ByteBuf` may hold multiple frames; one frame may span multiple reads. A decoder must rely on **wire format lengths and syntax**, not callback counts.

For a line-based protocol, `\n` can mark frame termination. For a binary protocol, a length prefix can be used. For a complex multi-phase protocol, the decoder can maintain state and transition between states, while still handling data arriving in fragments.

## 3. What Does `ByteToMessageDecoder` Handle?

`ByteToMessageDecoder` is a Netty 4.x `ChannelInboundHandler` used by subclassing and overriding:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) throws Exception {
    // Only read enough bytes to identify a complete message.
    // Add complete messages to out.
}
```

Key responsibilities:

- **Receive inbound bytes:** the transport or an upstream handler passes a `ByteBuf` into the decoder via the pipeline.
- **Cumulation:** the decoder combines unprocessed data with newly arrived bytes as needed; incomplete data can persist across multiple `channelRead` calls.
- **Invoke `decode` when data is available:** your code decides whether a frame is complete. When complete, it consumes the exact bytes of that frame.
- **Emit messages:** objects added to `out` are forwarded to the next inbound handler per the decoder contract.
- **Manage cumulation:** the base class tracks unconsumed bytes and releases internal buffers when appropriate.

**You do not need to build your own `ByteArrayOutputStream`, byte concatenation arrays, or a secondary byte queue just for framing.** The base class handles cumulation; what you must write are the **rules for recognizing and consuming frames**.

### Syntax Does Not Mean Business Semantics

A framing decoder typically only returns a `ByteBuf` containing the complete payload. A `StringDecoder`, Protobuf decoder, or other codec can then convert the frame into a `String` or DTO. Business handlers should only see complete requests without needing to know how many chunks TCP split the payload into.

```text
TCP bytes → ByteToMessageDecoder → framed ByteBuf
          → protocol decoder     → Request
          → business handler     → Response
          → protocol/frame encoders → TCP bytes
```

These stages still execute on the EventLoop unless a separate executor is configured; splitting a pipeline into multiple handlers **does not automatically create additional threads**.

## 4. Cumulation: The Buffer Holding Unprocessed Bytes

Cumulation is inbound data **not yet completely consumed by the decoder**. It may hold:

1. A new header with only 1–3 bytes;
2. A complete header with an incomplete payload;
3. One complete frame plus part of the next frame;
4. Multiple consecutive frames.

Whenever new bytes arrive, `ByteToMessageDecoder` appends or merges them with any remaining data. `decode(...)` receives a `ByteBuf` representing available bytes; **never assume it is the exact `ByteBuf` instance just emitted by the transport**. The base class may merge, copy, compose, or compact data depending on configuration and buffer state.

### What to Do When Bytes Are Insufficient?

Under the simplest design: **do not consume any bytes belonging to the incomplete frame**, do not add anything to `out`, and `return`.

```java
if (in.readableBytes() < HEADER_SIZE) {
    return; // Missing header; decoder retains the bytes.
}

int bodyLength = in.getInt(in.readerIndex());
// ... validate bodyLength ...
if (in.readableBytes() < HEADER_SIZE + bodyLength) {
    return; // Length known, but payload is still incomplete.
}
```

`getInt(index)` reads by **absolute index** without modifying `readerIndex`. Therefore, the next `decode` call still sees the full header and payload waiting from earlier.

If you call `readInt()` before checking the payload, it advances `readerIndex` past the header. If the payload is insufficient and you simply `return`, the next call will **lose the original header position**. This can be fixed using `markReaderIndex/resetReaderIndex` or properly maintaining explicit state; both strategies are covered in section 7.

### Cumulation Is Not an Infinite Safe Queue

If a client sends a header specifying a huge payload, or stalls mid-frame for a long time, the decoder could end up holding large amounts of bytes. You must enforce:

- **Max frame length** as soon as the header is complete.
- Timeout/idle policies when a peer sends headers/payloads slowly.
- Limits on connections, rates, and total memory.
- Never cumulate indefinitely "waiting for more data" once the protocol is clearly invalid.

## 5. Key Contract of `decode(...)`

A correct decoder typically upholds:

| Scenario | `readerIndex` | `out` | Result |
| --- | --- | --- | --- |
| Incomplete header | Unchanged | Nothing added | Wait for more inbound data |
| Complete header, missing payload | Unchanged, or properly restored | Nothing added | Wait for more inbound data |
| Complete frame | Advances by **exact header + body** | Add complete frame/DTO | Message passed to next handler |
| Another complete frame remains | Continue consuming in decode loop | Add next message | No frames skipped |
| Invalid / oversized length | Fail immediately without waiting for huge body | Emit no invalid frame | Exception / closure policy |
| Connection closes mid-frame | Handle via `decodeLast`/lifecycle and protocol | Emit no fake frame | Detect or handle truncated frame |

**Never emit a message via `out` without consuming input in a progressing decode pass.** `ByteToMessageDecoder` detects some violations, because non-advancing code can cause infinite loops or repeated duplicate messages.

Dangerous example:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) {
    if (in.readableBytes() >= 4) {
        // Wrong: adds output without advancing readerIndex,
        // so the same frame can be emitted repeatedly.
        out.add(in.copy(0, 4));
    }
}
```

Even with copying, the decode rule is wrong. An emitted frame must correspond to bytes actually **consumed** from the cumulation buffer, or a state machine that validly progressed.

### Emitting Multiple Frames in One Read

`ByteToMessageDecoder` invokes the decoder repeatedly as long as sufficient input remains to continue. Usually you only need to decode **at most one frame per `decode(...)` call** and let the base class invoke it again for the next frame.

You do not need an unbounded `while(true)` loop inside `decode` to drain every frame; if you write your own loop, ensure every iteration makes progress, handles insufficient-bytes cases, and does not mix ownership across outputs.

## 6. Designing a Length-Prefix Protocol for Practice

We define a simple TCP protocol:

```text
+---------------------------+-------------------------------+
| 4-byte signed int (BE)    | payload (length bytes)        |
+---------------------------+-------------------------------+
          length                      body
```

Rules:

- The header is **4 bytes** long in big-endian byte order.
- The `length` field indicates the payload byte count, **excluding the header**.
- Payloads with length from **1 to 8192 bytes** are accepted.
- Length 0, negative, or greater than 8192 is a **framing error**: close the connection in this example.
- The payload is UTF-8 containing a command, such as `PING` or `HELLO`.
- The server replies `PONG` for `PING`; otherwise it replies `ACK:<command>`.
- Responses are UTF-8 encoded with the same 4-byte length prefix rule.

Examples:

```text
[00 00 00 04] [50 49 4E 47]
      4           P I N G

[00 00 00 05] [48 45 4C 4C 4F]
      5            H E L L O
```

### Why Must the 8192-Byte Limit Be Applied Early?

Once the four header bytes arrive, the decoder knows the length; it must reject out-of-bounds values **before cumulating the entire body**. Do not wait for a client to send a 1 GiB payload before reporting that the frame is too long.

The number above is a training example. Production systems must calculate limits based on the largest valid message, connection count, memory budget, timeouts, and transport characteristics.

## 7. Two Ways to Avoid Losing the Header When Payload Is Incomplete

### Approach A — Inspect Using Absolute Getters Before Advancing Index

This is the preferred approach for the example:

```java
if (in.readableBytes() < 4) {
    return;
}

int length = in.getInt(in.readerIndex());
if (length <= 0 || length > 8192) {
    throw new CorruptedFrameException("Invalid length");
}

if (in.readableBytes() < 4 + length) {
    return;
}

in.skipBytes(4);
out.add(in.readRetainedSlice(length));
```

What happens:

- Incomplete header or body: **`readerIndex` does not change**.
- Complete frame: skip 4 header bytes with `skipBytes(4)`, emit body with `readRetainedSlice(length)`.
- After emitting the frame, `readerIndex` advances by exactly `4 + length` bytes.
- If a second frame remains in the input, the decode loop can process it next.

This implementation **does not** "copy" the entire body: `readRetainedSlice` creates a view that retains a reference to the existing data. It ensures the output's reference survives while the decoder continues managing/releasing cumulation.

### Approach B — `markReaderIndex()` Then `resetReaderIndex()`

Some parsers are easier to read when temporarily reading the header:

```java
if (in.readableBytes() < 4) {
    return;
}

in.markReaderIndex();
int length = in.readInt();

if (length <= 0 || length > 8192) {
    throw new CorruptedFrameException("Invalid length");
}

if (in.readableBytes() < length) {
    in.resetReaderIndex(); // Restore to start of header before returning.
    return;
}

out.add(in.readRetainedSlice(length));
```

If you forget `resetReaderIndex` on the incomplete-payload branch, the decoder has consumed the header without storing state elsewhere. The next inbound batch could treat four payload bytes as a new length, desynchronizing the stream.

### Can You Read the Header First and Store `pendingLength`?

Yes. A state-machine decoder can consume the header and store `pendingLength` in a **per-Channel instance** field. It then waits for the exact body byte count; once finished, it resets state back to reading a new header. This suits multi-phase protocols, though it is more complex and error-prone when:

- A buffer contains multiple frames;
- The header arrives fragmented;
- An error occurs mid-frame;
- The Channel closes before the body completes;
- The handler is removed or reused during its lifecycle.

For simple length-prefixing, inspecting the header by index before consuming keeps the code concise and easy to prove correct.

## 8. Writing a Safe `ByteToMessageDecoder` in Netty 4.x Java

Our main example is `BoundedLengthFrameDecoder`: it receives a byte stream and emits **one payload frame `ByteBuf`** once sufficient data arrives. It does not parse business commands, query databases, or block the EventLoop.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class BoundedLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = 4;
    private final int maxBodyBytes;

    public BoundedLengthFrameDecoder(int maxBodyBytes) {
        if (maxBodyBytes < 1
                || maxBodyBytes > Integer.MAX_VALUE - HEADER_BYTES) {
            throw new IllegalArgumentException("Invalid maxBodyBytes");
        }
        this.maxBodyBytes = maxBodyBytes;
    }

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) {
        // 1) Less than 4 header bytes: leave all input untouched.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        final int head = in.readerIndex();
        final int bodyLength = in.getInt(head); // Does not advance readerIndex.

        // 2) Validate length before waiting for or reading body.
        if (bodyLength <= 0) {
            throw new CorruptedFrameException(
                "Body length must be positive: " + bodyLength);
        }
        if (bodyLength > maxBodyBytes) {
            throw new TooLongFrameException(
                "Body length " + bodyLength
                    + " exceeds " + maxBodyBytes);
        }

        // bodyLength is within [1, maxBodyBytes].
        // maxBodyBytes is bounded to avoid integer overflow on addition.
        int totalLength = HEADER_BYTES + bodyLength;

        // 3) Incomplete body: leave readerIndex unchanged.
        if (in.readableBytes() < totalLength) {
            return;
        }

        // 4) Complete frame: consume header and transfer ownership
        // of a retained payload slice to the next handler.
        in.skipBytes(HEADER_BYTES);
        ByteBuf frame = in.readRetainedSlice(bodyLength);
        out.add(frame);
    }
}
```

### Code Guarantees

- Never calls `readInt` before the header is complete.
- Never changes `readerIndex` on any insufficient-bytes branch.
- Rejects zero, negative, or out-of-bounds lengths.
- Once a full frame is present, consumes **exactly** the header and payload.
- Emits a `ByteBuf` with `readableBytes() == bodyLength` and without the header.
- With multiple frames in cumulation, the base class can continue invoking `decode`.
- Never calls `in.release()` or `ctx.fireChannelRead(frame)` manually inside `decode`; emits via `out` per contract.

**An incomplete frame is not an exception.** It is the normal state of a TCP stream; `decode` simply returns and waits for more data. Exceptions are reserved for data that can already be determined to be **invalid**.

### Why Use `readRetainedSlice` Instead of `readSlice`?

`readSlice(length)` creates a view without incrementing the reference count to keep the backing buffer alive for a new owner. The decoder may continue consuming, compacting, or releasing cumulation while a downstream handler or async task is still using the frame. `readRetainedSlice(length)` is recommended when emitting a view of cumulation downstream because it retains a reference for the output.

If you want output that **does not share bytes** with the original region, you can use `readBytes(length)` (allocates a new buffer) or `copy(index,length)` and advance the index properly, weighing copy and release overhead. With a retained slice, **lifetime is preserved**, though aliases can still observe byte mutations if another party writes to the backing storage.

### Ownership After `out.add(frame)`

From the moment `out.add(frame)` is called, the output is forwarded down the pipeline. The decoder must not release `frame` again. Downstream handlers receiving the frame hold ownership by contract:

- If `SimpleChannelInboundHandler<ByteBuf>` consumes the frame, it normally auto-releases when `channelRead0` returns.
- If `MessageToMessageDecoder<ByteBuf>` converts the frame into a DTO, the base class manages releasing the accepted input.
- If a `ChannelInboundHandlerAdapter` consumes the frame, it must release (or forward) it to avoid leaks.
- If passing the frame to a worker after the callback, copy/retain/transfer ownership explicitly.

## 9. `readerIndex` and `writerIndex` Across Reads

A `ByteBuf` has:

- `readerIndex()`: next byte available for sequential reading;
- `writerIndex()`: end of bytes considered written;
- `readableBytes() = writerIndex() - readerIndex()`.

Suppose cumulation initially holds only 2 header bytes:

```text
in: [00 00]
readerIndex = 0
writerIndex = 2
readableBytes = 2
decode → return, indices unchanged
```

When more bytes arrive:

```text
in: [00 00 00 04 50 49]
readerIndex = 0
writerIndex = 6
readableBytes = 6
header = 4, only 2 payload bytes → return, indices unchanged
```

When enough bytes arrive:

```text
in: [00 00 00 04 50 49 4E 47]
readerIndex = 0
writerIndex = 8
skipBytes(4)         → readerIndex = 4
readRetainedSlice(4) → readerIndex = 8
out: ByteBuf("PING")
```

After bytes are consumed, the decoder may release or compact the cumulation buffer depending on implementation. **Never write code that depends on the object identity of `in` or assumes a specific instance's index remains constant across subsequent `decode` calls.** What must stay invariant are the protocol's consume and output rules.

### Absolute-Index Read Pitfalls

`ByteBuf.getInt(i)` reads bytes at position `i` **without** advancing `readerIndex`. Ensure enough readable bytes exist from that position before calling it. With network byte order formats, examples use the buffer's default big-endian order; if a protocol uses little-endian, use `getIntLE(...)` and a symmetric encoder.

Never use `capacity()` to confirm a full frame has arrived: a buffer can have a large capacity while `writerIndex` covers only a partial segment. Reading bytes outside the received region can fabricate commands or read stale data.

## 10. Custom vs. Built-In Decoder?

Netty provides many built-in framing decoders. **Prefer built-in decoders when the wire format matches**, as they already handle numerous edge cases:

| Wire Protocol | Suitable Handler | Notes |
| --- | --- | --- |
| 4-byte length-prefix | `LengthFieldBasedFrameDecoder` | Offset/length/adjustment/bytesToStrip and maxFrameLength |
| Line terminated by `\n` | `LineBasedFrameDecoder` | Max line length, `\r\n` and delimiter handling |
| Custom delimiter | `DelimiterBasedFrameDecoder` | Delimiter escaping, long frames, split delimiters |
| Fixed N-byte frames | `FixedLengthFrameDecoder` | Only suitable when every frame is exactly N bytes |
| Multi-phase binary structures | Custom `ByteToMessageDecoder` | State machine, partial reads, max length |
| Complex protocols with multiple body types | Custom decoder or specialized codec | Preserve ownership contract and error policy |

For the wire format in section 6, the framing-equivalent built-in decoder is:

```java
new LengthFieldBasedFrameDecoder(
    8192 + 4, // maxFrameLength: including 4-byte header
    0,        // lengthFieldOffset
    4,        // lengthFieldLength
    0,        // lengthAdjustment: header counts only body
    4         // initialBytesToStrip: strip header
);
```

Note: built-in decoders have their own policies for zero length, oversized lengths, and discarded bytes. The custom example in this lesson **deliberately rejects bodyLength=0**, so the two configurations are not automatically identical in domain/validation rules. Never swap handlers without writing tests for edge cases.

### When Should You Write a Custom Decoder?

For example:

- Header includes magic number, version, flags, and length;
- Frames require checksums or carry multiple payload types;
- A handshake protocol with multiple states;
- Variable-length headers;
- A state machine requiring waiting for data in stages.

When writing your own, first enumerate **exactly when to return due to missing bytes**, **when to consume**, and **who releases the output**. Test boundaries at every byte offset, not just a complete payload.

## 11. Complete Netty 4.x Server With a Custom Decoder

Below is the `LengthPrefixDemoServer` TCP server using `BoundedLengthFrameDecoder` from section 8. Both classes can be placed as two Java files in the same package in a Netty 4.x project; the example focuses on `ChannelPipeline` configuration and frame lifecycle.

Protocol: each request has a 4-byte length followed by a UTF-8 payload. The server replies `PONG` for `PING`, otherwise `ACK:` plus the payload. String encoding uses UTF-8. For data that may not be valid text, production requires strict charset validation rules (see section 17).

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixDemoServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Length-prefix server on TCP :9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installChildPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder", new BoundedLengthFrameDecoder(8192))
         .addLast("utf8Decoder",
             new StringDecoder(StandardCharsets.UTF_8))
         .addLast("lengthPrefixEncoder",
             new LengthFieldPrepender(4))
         .addLast("utf8Encoder",
             new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business", new CommandHandler());
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            String reply = command.equals("PING")
                ? "PONG"
                : "ACK:" + command;

            // Outbound flows backward through StringEncoder then
            // LengthFieldPrepender to produce 4-byte length + payload.
            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: framing/protocol error -> close that child connection.
            System.err.println("Invalid client stream: " + cause);
            ctx.close();
        }
    }
}
```

### Inbound and Outbound Paths

```mermaid
flowchart LR
    I["TCP stream ByteBuf"] --> F["BoundedLengthFrameDecoder"]
    F --> D["StringDecoder"]
    D --> B["CommandHandler"]
    B --> E["StringEncoder"]
    E --> P["LengthFieldPrepender"]
    P --> O["TCP outbound"]
```

`StringDecoder` turns the frame `ByteBuf` into a `String`; `CommandHandler` does not need to know about prefix lengths or ByteBuf cumulation. The outbound path begins at `ctx.writeAndFlush(reply)` in the business handler; to flow through `StringEncoder` before `LengthFieldPrepender`, **the pipeline registration order must be `lengthPrefixEncoder` then `utf8Encoder`** (outbound searches handlers toward HEAD).

Do not add business handlers to `ServerBootstrap.handler(...)` on the parent listening Channel; client TCP requests arrive on the **child pipeline** via `childHandler(...)`. Each child needs its own stateful decoder instance.

### Why Might a Response Consist of Multiple Outbound ByteBufs?

An encoder like `LengthFieldPrepender` may emit the **header ByteBuf and payload ByteBuf separately** depending on its implementation. Do not write tests assuming a response is always in **one** outbound ByteBuf after `writeAndFlush`. Gather outbound chunks in order to verify wire bytes; section 13 provides concrete code.

## 12. Step-by-Step When a Client Sends an Incomplete Frame

Suppose the client needs to send `PING`:

```text
00 00 00 04 50 49 4E 47
```

Simulate three inbound reads:

1. **Chunk A:** `00 00`. `in.readableBytes()==2`, decoder does not read header, returns, emits no message.
2. **Chunk B:** `00 04 50`. Cumulation now holds `00 00 00 04 50`; length=4, but body has only 1 byte, returns without advancing readerIndex.
3. **Chunk C:** `49 4E 47`. Cumulation has all 8 bytes; decoder skips the 4-byte header and emits a retained slice containing `PING`.
4. `StringDecoder` reads the frame and emits `String("PING")`.
5. `CommandHandler` builds response `"PONG"`.
6. `StringEncoder` generates UTF-8 bytes `50 4F 4E 47`.
7. `LengthFieldPrepender` prepends `00 00 00 04`. The client receives a valid wire response.

Key point: before chunk C, **no application message exists** for the business handler to process. This is required behavior, not latency from a "broken" decoder.

### Two Frames Coalesced in One Input

```text
00 00 00 04 50 49 4E 47
00 00 00 05 48 45 4C 4C 4F
```

The decoder emits `PING` and `HELLO` in order, whether the client sent them in one call or Netty read them together in one `ByteBuf`. The business handler receives two separate callbacks per output frame, not a single request containing thirteen mixed payload bytes.

## 13. Testing With `EmbeddedChannel`: Partial Header, Partial Body, Multiple Frames

`EmbeddedChannel` runs a decoder/pipeline in memory to simulate arbitrary fragmentation. Every `ByteBuf` retrieved from `readInbound()` or `readOutbound()` must be released by the test after use.

### 13.1. Unit Testing Only the Decoder

Place the JUnit Jupiter test in the same package as `BoundedLengthFrameDecoder`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BoundedLengthFrameDecoderTest {
    @Test
    void waitsForPartialHeaderAndBody() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0}));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 4, 'P'}));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'}));

            ByteBuf frame = ch.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(4, frame.readableBytes());
                assertEquals("PING",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void emitsTwoFramesFromOneCumulation() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ByteBuf combined = Unpooled.buffer();
            combined.writeInt(4);
            combined.writeBytes(new byte[] {'P', 'I', 'N', 'G'});
            combined.writeInt(5);
            combined.writeBytes(new byte[] {
                'H', 'E', 'L', 'L', 'O'
            });
            ch.writeInbound(combined);

            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("PING",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("HELLO",
                    second.toString(StandardCharsets.UTF_8));
                assertNull(ch.readInbound());
            } finally {
                if (first != null) first.release();
                if (second != null) second.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsOversizeBodyFromHeaderAlone() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ByteBuf badHeader = Unpooled.buffer(4);
            badHeader.writeInt(8193);

            assertThrows(DecoderException.class,
                () -> ch.writeInbound(badHeader));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

These tests verify:

- **Partial header chunks** do not emit a frame.
- **Complete header with incomplete body** still emits no frame.
- Once enough data arrives, the decoder emits the body without duplicating the message.
- **Two concatenated frames** yield two outputs without sticking together.
- An out-of-bounds header is rejected **as soon as 4 bytes arrive**, without waiting for the body.
- Output frames are properly released per ownership after `readInbound()`.

In the oversized length test, `TooLongFrameException` is a subclass of `DecoderException`. Asserting the supertype keeps the test focused on input rejection; you can add specific assertions on the cause and `channelInactive` when testing error policies.

### 13.2. Testing the Full Pipeline and Collecting Outbound Chunks

For `LengthPrefixDemoServer` in section 11, do not assume a response is a single outbound buffer. The test below gathers all chunks returned by `EmbeddedChannel` in order:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthPrefixDemoServerTest {
    @Test
    void fragmentedPingIsRepliedWithValidLengthPrefix() {
        EmbeddedChannel ch = new EmbeddedChannel();
        LengthPrefixDemoServer.installChildPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 4, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'}));

            // Encoder may emit multiple outbound ByteBufs.
            // Combine them solely to inspect wire format in the test.
            ByteBuf wire = Unpooled.buffer();
            try {
                ByteBuf chunk;
                while ((chunk = ch.readOutbound()) != null) {
                    try {
                        wire.writeBytes(chunk);
                    } finally {
                        chunk.release();
                    }
                }

                assertEquals(4, wire.readInt());
                assertEquals(4, wire.readableBytes());
                assertEquals("PONG",
                    wire.toString(StandardCharsets.UTF_8));
            } finally {
                wire.release();
            }

            assertNull(ch.readInbound()); // Business handler consumed it.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

After `wire.readInt()`, `readerIndex` has advanced four bytes; `toString(charset)` does not move `readerIndex`. The assertion `wire.readableBytes()==4` confirms the payload length matches the header, and `toString` verifies the `PONG` content. For a protocol handling multiple responses, tests should loop by `length` and read each payload individually rather than merging all responses into a single string.

**Limitations of `EmbeddedChannel`:** `writeInbound(...)` pushes data straight into the pipeline and does not simulate the kernel TCP receive window, packet loss, NIO selectors, epoll/kqueue, or real EventLoop timing. To verify network interactions, backpressure, and TLS, run integration tests over real sockets.

## 14. Emitting Frames With `readRetainedSlice` and Managing refCnt

`ByteToMessageDecoder` maintains an internal buffer for cumulation. If you emit a `ByteBuf` view pointing into that same backing memory, you must ensure the view retains a **lifetime** after the decoder finishes.

Comparison:

```java
// Recommended when emitting a view from cumulation:
out.add(in.readRetainedSlice(length));

// Prone to ownership errors without a specific retain plan:
out.add(in.readSlice(length));

// Produces independent data at the cost of copying:
out.add(in.readBytes(length));
```

All three forms advance `readerIndex` by `length`, yet differ in memory management.

| Method | Copies Payload? | Output Lifetime | Key Note |
| --- | --- | --- | --- |
| `readRetainedSlice(length)` | No | Retains a reference to shared backing data | Consuming handler must release output |
| `readSlice(length)` | No | Holds no extra reference | Unsafe if cumulation is released while output is still in use |
| `readBytes(length)` | Yes | Independent output buffer | Copy overhead; output still requires release |
| `copy(index,length)` | Yes | Independent buffer, does not advance source index | Must advance source index accurately if frame is consumed |

Do not release `in` manually inside `decode`. `ByteToMessageDecoder` is responsible for managing cumulation. If you call `out.add(frame)`, **do not release `frame` right afterward**: ownership has been transferred down the pipeline.

### What Happens in the Next Decoder?

`StringDecoder` receives the frame `ByteBuf` and converts it into a `String`. It belongs to message-to-message decoding and handles releasing its accepted input according to Netty's contract. Thus:

```text
Framing decoder holds cumulation
    └─ out.add(retainedSlice)
             └─ StringDecoder reads frame
                      └─ releases frame after decode
                               └─ Business receives String
```

If a business handler receives `ByteBuf` directly, a `SimpleChannelInboundHandler<ByteBuf>` auto-releases after `channelRead0` by default; a `ChannelInboundHandlerAdapter` consuming the buffer must release it explicitly. If a handler merely observes and calls `fireChannelRead(msg)`, it does not release.

### Offloading Frames to a Worker Thread

`readRetainedSlice` protects the output frame from being freed immediately when the decoder manages cumulation, **but does not keep the frame alive after the business handler auto-releases it**. Before offloading:

- `retain()` to add a reference and have the worker release in `finally`, provided the data is read-only with no concurrent mutation.
- `copy()` to create an independent snapshot, with the worker releasing the copy.
- A newly allocated `byte[]` via `getBytes` works well for standard Java services.
- On executor rejection, cancellation, or Channel closure branches, clean up the transferred reference.

Never pass a `ByteBuf` directly into a deferred lambda and let `SimpleChannelInboundHandler` auto-release it without retaining or copying.

## 15. Tuning Cumulation: `MERGE_CUMULATOR` and `COMPOSITE_CUMULATOR`

`ByteToMessageDecoder` exposes a cumulator mechanism with two familiar options:

- `MERGE_CUMULATOR`: merges bytes into cumulation; may allocate/copy when needed to ensure contiguous space.
- `COMPOSITE_CUMULATOR`: leverages `CompositeByteBuf` to link components, reducing byte copies in certain scenarios.

Configuration illustration (once profiling confirms a benefit):

```java
BoundedLengthFrameDecoder decoder =
    new BoundedLengthFrameDecoder(8192);
decoder.setCumulator(ByteToMessageDecoder.COMPOSITE_CUMULATOR);
pipeline.addLast("frame", decoder);
```

Other imports/objects belong to the real pipeline. Never share one decoder instance across multiple Channels.

| Aspect | Merge | Composite |
| --- | --- | --- |
| Approach | Tends to accumulate in a contiguously accessible region | May hold multiple ByteBuf components |
| Byte copying | Can occur | Can be reduced, not guaranteed to be zero |
| `getInt` / reading across component boundaries | Reads are generally simpler | May incur extra cost crossing components |
| Memory regions / references | Fewer components in many cases | Multiple components may retain backing memory longer |
| Wire protocol correctness | Unchanged | Unchanged |
| Choice | Common default | Choose only when supported by workload/profiler data |

**Do not treat COMPOSITE as system-wide zero-copy.** TLS, codecs, allocators, pooling, compaction, and outbound encoding can still copy elsewhere. To optimize, measure CPU, memory bandwidth, direct memory, GC, and p95/p99 latency on real data rather than just counting `copy()` calls in source code.

### Cleaning Up Consumed Bytes

`ByteToMessageDecoder` includes logic to manage/compact cumulation so consumed bytes are not held forever. It provides tuning options such as `setDiscardAfterReads(...)` and choosing the cumulator. These settings affect compaction/copy cost and memory retention, and do not replace frame size validation, timeouts, or proper output release.

A custom decoder should not repeatedly call `discardReadBytes` inside `decode` without understanding cumulation lifecycle; buffer cleanup should normally be left to the base class's default contract unless there is a clear reason.

## 16. When a Channel Closes Mid-Frame: `decodeLast` and Lifecycle

A connection can close after sending a header and half a payload. In that case, you cannot keep waiting forever for more TCP bytes.

`ByteToMessageDecoder` provides an end-of-lifecycle hook where `decodeLast(ctx,in,out)` is called when the inbound side finishes per the decoder's mechanism. For a strict protocol, you can define a policy treating "EOF with remaining bytes insufficient for a frame" as a protocol error.

Illustrative extension pattern:

```java
@Override
protected void decodeLast(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) throws Exception {
    // Last chance to decode any complete frames.
    decode(ctx, in, out);

    if (in.isReadable()) {
        throw new CorruptedFrameException(
            "Connection ended with incomplete frame: "
                + in.readableBytes() + " buffered byte(s)");
    }
}
```

**This is an illustrative policy**, not a mandatory default for every protocol. If the Channel closes when the length header arrived but payload is missing, `in.isReadable()` remains true under section 8's decoder because the header was not consumed. If the protocol allows EOF to terminate a message, the decoder needs different logic. If input was already transferred into state fields, checking `in.isReadable()` alone may not suffice to detect unfinished state.

Notes when using `decodeLast`:

- Do not release `in` manually; the base class owns cumulation.
- Do not emit fake messages from partial bytes just to "finish".
- Exceptions may trigger `exceptionCaught` or close the Channel depending on policy; test explicitly.
- When a handler is removed mid-stream, understand how Netty transfers or releases remaining data so bytes are neither lost nor double-released.

### `channelInactive` Does Not Automatically Finish Business Work

A closed connection does not guarantee that already-decoded requests have finished processing, responses have been sent, or workers have released buffers. If a business handler offloads work, it must continue managing its own references after the Channel becomes inactive and safely discard late responses.

## 17. Framing, Protocol Validation, and Error Categories

Framing only identifies **a complete byte body**. UTF-8 decoding, command syntax, authentication, and business validation belong to other layers.

| Error Type | Example | Handling Layer |
| --- | --- | --- |
| Header has 2/4 bytes | Incomplete header | Normal: retain cumulation, wait for more |
| Header complete, body has 2/8 bytes | Incomplete payload | Normal: wait for more |
| Length = 0 or negative | Invalid for example protocol | Framing decoder raises error |
| Length = 1 GiB | Exceeds 8192 bytes | Framing decoder rejects immediately |
| Body bytes complete but malformed UTF-8 | Invalid bytes for charset | Protocol decoder fails or replaces per policy |
| Body valid UTF-8 but unsupported command | `"UNKNOWN"` | Protocol/business returns typed error |
| Unauthenticated user | Valid command but unauthorized | Authentication/business |
| Worker overloaded | Out of processing quota | Overload/backpressure |
| TCP disconnect while processing | Connection state changed | Lifecycle, cleanup, cancellation |

For instance, `StringDecoder(StandardCharsets.UTF_8)` simplifies text protocols, **but is not automatically strict UTF-8** for every input. If the protocol requires rejecting malformed sequences, use a dedicated decoder configured with `CharsetDecoder` and `CodingErrorAction.REPORT`, and write tests for invalid byte inputs.

### Should You Close the Connection on a Bad Frame?

For a corrupted length prefix, **closing the child Channel** is typically a safe policy in this example: if boundaries can no longer be trusted, continuing to read can misalign every subsequent message. Protocols with explicit resynchronization may continue after error handling; never swallow exceptions and attempt to randomly read subsequent bytes.

Never close the **parent ServerChannel** just because one child sent a bad frame, unless the system has a specific policy. Parent bind/accept and child framing are separate scopes.

## 18. `AUTO_READ=false` and a Decoder Waiting for Data

Some systems disable `ChannelOption.AUTO_READ` to read more only when business logic has capacity:

```java
bootstrap.childOption(ChannelOption.AUTO_READ, false);
```

When controlling reads manually, remember:

- `Channel.read()` / `ctx.read()` only **requests one asynchronous read cycle**, not a guaranteed complete message.
- The decoder may receive half a frame; if nothing requests another read, the rest may sit in the kernel receive buffer while the application has no message to process.
- If `read()` is only called after **business finishes a request**, and business never receives a request because the frame is incomplete, progress can stall.
- `ByteToMessageDecoder` proactively requests another read in certain cases when `AUTO_READ=false` and no message was emitted on the previous pass; do not treat this as a general backpressure policy for every custom pipeline.
- One read cycle can emit **multiple frames**, so do not assume one read bounds the number of requests.
- When the business queue fills up, enforce rejection/backpressure at **message boundaries**, not just by disabling reads after many requests have already entered the pipeline.

```mermaid
flowchart TB
    K["Kernel socket receive buffer"] --> D["ByteToMessageDecoder cumulation"]
    D -->|Complete frame| B["Business handler"]
    D -->|Incomplete frame| W["Need more bytes to complete"]
    B --> Q["Bounded business executor"]
    Q --> P["Capacity / completion"]
    P --> R["Decide to resume read on EventLoop"]
    R --> K
```

### Avoiding Deadlocks in Multi-Phase Protocols

A handshake protocol might require the client to send more bytes to finish, while the server stops reading waiting for a "valid request" that is never emitted. Separate **progress for framing/handshake** from **business processing quotas**. Combine frame-size limits, timeouts, and reserved capacity for control messages where needed.

## 19. Backpressure, Memory Retention, and Mitigating Slow Clients

`ByteToMessageDecoder` assembles bytes in the right format, but it does not automatically cap total server load.

| Accumulation Point | Potentially Held Data | Control Mechanism |
| --- | --- | --- |
| Kernel TCP receive buffer | Bytes not yet read into Netty | TCP flow control, kernel buffer tuning |
| Decoder cumulation | Incomplete header/body | Max frame, timeouts, close on malformed |
| Decoded messages awaiting business | Emitted DTOs/ByteBufs | Per-Channel in-flight limits, bounded queues |
| Business worker queue | Tasks, references/DTOs | Queue + memory budget + reject/cancel |
| Netty outbound buffer | Responses queued to send | `WRITE_BUFFER_WATER_MARK`, `isWritable()` |
| Kernel send buffer | Bytes waiting for peer to read | TCP flow control, peer read rate |

**Max frame only bounds a single frame.** Ten thousand valid 8 KiB frames can still create substantial data load. Production requires limits on total connections, in-flight requests, queue depth, pending bytes, timeouts, and rates.

### Byte-by-Byte Slowloris Frames

A client may send a valid length of 8192 and then drip one body byte every few seconds. The decoder retains partial cumulation and waits. Frame size limits alone do not address **how long the connection and buffer are held**.

You can add:

- `ReadTimeoutHandler` / `IdleStateHandler` suited to the protocol;
- A maximum time limit to complete a single frame (frame deadline);
- Caps on the number of connections holding partial frames;
- Policies to close offending peers, timeout metrics, and memory retention tracking.

`IdleStateHandler` monitors idle time, whereas a **frame completion deadline** may require custom logic. A peer steadily sending one byte below the idle threshold can evade a naive idle timeout; do not treat it as a complete solution.

### Do Slow Responses Affect Inbound?

A peer reading responses slowly grows the outbound buffer; this is **separate** from inbound decoder cumulation. You can use `Channel.isWritable()` and watermarks to throttle producers/reads per design, though do not assume disabling inbound is always safe: some protocols need incoming control messages to make progress.

## 20. TLS, UDP, and Other Transport Cases

### TLS

When running TLS over TCP, `SslHandler` decrypts TLS records and emits **plaintext bytes** to application handlers. The framing decoder must sit **after `SslHandler`** on inbound:

```text
TCP encrypted bytes
    → SslHandler
    → Application ByteToMessageDecoder
    → StringDecoder/RequestDecoder
    → Business
```

TLS records do not equate to application frames. One frame may span multiple TLS records, or one TLS record may contain multiple frames, depending on data and writes. Therefore cumulation is still necessary even with TLS enabled.

`AUTO_READ=false` must also coordinate with the TLS handshake, since handshaking requires multiple reads/writes before business messages exist. Never halt reads indefinitely waiting for an application command while the handshake has not progressed.

### UDP

UDP preserves datagram boundaries at the transport layer, unlike a TCP byte stream. `DatagramChannel` typically delivers inbound `DatagramPacket`s containing a `ByteBuf` and address metadata. Do not concatenate payloads from **two independent UDP datagrams** using a TCP-style `ByteToMessageDecoder` assuming they are halves of one datagram.

If a UDP protocol requires application-level fragmentation and reassembly across datagrams, you need a dedicated mechanism with message IDs, sequences, timeouts, limits, and handling for loss/duplication/reordering. That is not the default cumulation of TCP's `ByteToMessageDecoder`.

### Native Transports

NIO, epoll, and kqueue may differ in readiness notification and I/O batch sizes. Yet for a framing decoder, the contract remains: **never assume one read equals one frame; emit messages only when wire bytes are complete and valid**.

## 21. Diagnosing Decoder Bugs in Practice

| Symptom | Common Cause | Investigation Direction |
| --- | --- | --- |
| Request decoded incorrectly after partial arrival | `readInt` consumed header then returned on missing body | Use `getInt` or mark/reset |
| Client sent full message but gets no response | Header/length endian mismatch, missing bytes, business didn't receive frame | Log bounded length/readableBytes |
| One message processed multiple times | Emitting output without consuming bytes | Re-check `readerIndex` every cycle |
| Multiple messages glued together | Not looping/parsing each frame properly | Test coalesced two-frame input |
| `IndexOutOfBoundsException` in `readInt/getInt` | Not checking header length before reading | Guard with `readableBytes` |
| Direct memory grows on long-lived connections | Partial cumulation/retained slices pinning backing buffers | Max frame, timeouts, audit refCnt |
| `IllegalReferenceCountException` downstream | Emitted unretained `readSlice`, or wrong ownership release | Use `readRetainedSlice`/copy and proper release |
| Memory retained even after message parsed | Decoder state or worker queue holding buffers | Inspect cumulation, executor queue, releases |
| Decoder receives no new frames with `AUTO_READ=false` | Missing read-resumption path | Manage read requests on incomplete frames/capacity |
| Errors only under TLS | Wrong `SslHandler` placement or stalled handshake reads | Diagram pipeline and test handshake |
| Corrupted Unicode requests | Mismatched charset/byte length, text decoder | Consistent UTF-8, strict validation |
| Client sends huge length and hangs | Missing early length limit | Reject as soon as header is complete |
| Full-buffer tests pass, production fails | Missing tests for fragmentation/mid-frame close | EmbeddedChannel + TCP integration |
| `@Sharable` decoder causes corruption | Reusing one decoder with per-Channel cumulation | Create a new instance per Channel |

### Systematic Debugging Steps

1. Write down the wire bytes of three frames, including headers.
2. Push them through a **single** `EmbeddedChannel.writeInbound`.
3. Assert all three outputs in exact order.
4. Split the first frame into multiple chunks and verify the decoder does not emit early.
5. Test a chunk containing the tail of frame A followed by a complete frame B.
6. Add StringDecoder/protocol codec and verify business callback counts.
7. Verify outbound length-prefixing by combining output ByteBufs.
8. Test length 0, over-max, incomplete frame, EOF, and mid-stream client disconnect.
9. Verify ownership and run the leak detector in dev/CI.
10. Add loopback TCP socket integration tests and TLS tests if applicable.

Do not enable payload dumps on every EventLoop read in production: synchronous logging and sensitive data can become bottlenecks or security holes. Use metrics, sampling, and time-bounded debugging.

## 22. Practice Exercises

### Exercise A — Cumulation Progress Table

A client sends `00 00`, then `00 05 48 45`, then `4C 4C 4F`.

Fill in each step: cumulated byte count, `readerIndex`, expected body length, whether output is emitted, and final frame content. Explain why `readerIndex` must not advance after the first two chunks.

### Exercise B — Spot the Bugs in the Decoder

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) {
    if (in.readableBytes() < 4) return;
    int size = in.readInt();

    if (in.readableBytes() < size) return;

    out.add(in.readSlice(size));
}
```

Identify at least four issues: header consumed before body is complete, unvalidated length, unretained output view, missing frame limit. Fix using `getInt` + `readRetainedSlice` or mark/reset; write a test for partial payloads.

### Exercise C — Two Frames in One Buffer

Create a `ByteBuf` containing two frames `PING` and `HELLO`, then call `writeInbound` once on an `EmbeddedChannel` containing only `BoundedLengthFrameDecoder`. Verify two outputs in order, no third output, and release both.

### Exercise D — Add Another Message Type

Change the protocol to:

```text
4-byte length + 1-byte opcode + payload
```

Separate frame reading from opcode parsing. If opcode=1 is PING and opcode=2 is ECHO, the business handler should only receive a typed `Request`. Write tests where the header and opcode are split across multiple inbound reads.

### Exercise E — Test Mid-Frame EOF

A client sends a `length=10` header and only 3 body bytes before closing. Write a strict `decodeLast` policy reporting a truncated frame. Test exceptions/cleanup using `EmbeddedChannel.finish()` or appropriate simulation callbacks without double-releasing cumulation.

### Exercise F — Cumulator Options

Test `MERGE_CUMULATOR` and `COMPOSITE_CUMULATOR` on small/large payloads split into many fragments. Verify identical output bytes; then measure throughput, allocations, direct memory, and backing buffer retention. Only choose an optimization after proper benchmarking.

### Exercise G — Slow Client Protection

Test a client sending a valid length header followed by payload bytes one at a time with long pauses. Add a frame deadline, connection limits, and partial-frame metrics; verify the server closes offending clients while continuing to serve other connections.

### Self-Assessment Questions

1. Why does one `channelRead` call not equal one TCP message?
2. Where does `ByteToMessageDecoder` cumulate data, and who manages the cumulation buffer?
3. When the header is incomplete, what should `decode` do?
4. Why is `getInt(readerIndex)` safer than `readInt()` before knowing the body is complete?
5. When using `markReaderIndex`, on which branch is `resetReaderIndex` mandatory?
6. How does `readableBytes` differ from `capacity` when verifying a complete frame?
7. Why must `out.add(...)` correspond to consuming bytes or making valid state progress?
8. How does `readRetainedSlice` differ from `readSlice` in reference counting?
9. Why should a decoder not call `in.release()` manually?
10. In the example, does the 4-byte length prefix count itself in the body length?
11. How do you reject an oversized frame before receiving the whole body?
12. If a buffer contains two frames, do you need to call `fireChannelRead` twice manually?
13. What cases does `LengthFieldBasedFrameDecoder` solve that you shouldn't reimplement unnecessarily?
14. Why should a stateful `ByteToMessageDecoder` not be shared across multiple Channels?
15. When a Channel closes with a partial frame, what `decodeLast` policy is needed?
16. Does `COMPOSITE_CUMULATOR` guarantee zero byte copying everywhere?
17. Does `AUTO_READ=false` cause the decoder to complete frames automatically?
18. Do TLS record boundaries replace application framing?
19. Should UDP datagrams be arbitrarily concatenated across reads like a TCP stream?
20. Which test proves that an incomplete payload does not lose the header?

## 23. Takeaways

**`ByteToMessageDecoder` turns an inbound ByteBuf stream into complete messages by holding incomplete bytes in cumulation across reads.** When **the header or body is incomplete**, the decoder must preserve the bytes of the unfinished frame (or store valid state) and emit nothing. When **a frame is complete**, it consumes the exact bytes, emits the output via `out.add(...)`, and the base class continues processing any remaining data.

For simple length-prefixing, the safe pattern is **check `readableBytes` → peek length with `getInt(readerIndex)` → validate bounds → only when complete call `skipBytes` and `readRetainedSlice`**. The decoder manages cumulation; downstream handlers manage output frames via reference counting. Combining max-frame bounds, timeouts, backpressure, properly ordered TLS pipelines, per-Channel decoder instances, and `EmbeddedChannel` tests covering every split/coalesced pattern prevents data loss, leaks, and decode bugs that only surface under load.
