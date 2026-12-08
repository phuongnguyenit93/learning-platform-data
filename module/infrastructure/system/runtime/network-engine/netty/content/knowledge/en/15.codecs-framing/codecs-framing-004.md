# Handling Multiple Frames in a Single Read

> **Chapter: Codecs and Framing**  
> A lesson in the `RUNTIME_NETWORK_ENGINE_NETTY` module: building asynchronous TCP/UDP clients and servers, understanding `EventLoop`, `ChannelPipeline`, codecs, `ByteBuf`, reference counting, backpressure, and TLS. This topic focuses on how Netty handles **multiple frames in a single byte read**, including when the tail holds only an incomplete frame; how to test properly with `EmbeddedChannel`; and how to avoid lost, duplicated, or corrupted data.

## 1. The Problem: One channelRead Does Not Correspond to One Message

TCP is a **byte stream** that preserves neither application message boundaries nor the sender's `write` call boundaries. The kernel and Netty may hand a handler a `ByteBuf` containing:

- Part of one frame;
- Exactly one frame;
- Multiple consecutive frames;
- The tail of a previous frame, multiple complete frames, and the start of the next frame.

Consider a protocol using a 4-byte payload length (big-endian) + UTF-8 content. The sender sequentially sends `"A"`, `"BC"`, and `"DEF"`:

~~~text
Frame A:    00 00 00 01 | 41
Frame BC:   00 00 00 02 | 42 43
Frame DEF:  00 00 00 03 | 44 45 46
~~~

Netty may receive all three in a **single** `channelRead`:

~~~text
00 00 00 01 41 00 00 00 02 42 43 00 00 00 03 44 45 46
|---frame 1--| |-----frame 2----| |------frame 3------|
~~~

Or in different chunks:

~~~text
channelRead #1: 00 00
channelRead #2: 00 01 41 00 00 00 02 42
channelRead #3: 43 00 00 00 03 44 45 46
~~~

Both cases are completely valid. The informal term "TCP sticky packet" is sometimes misleading: TCP inherently has no application message boundaries. Separating messages is the job of the **framing protocol/decoder**.

**Correct requirement:** one inbound buffer can yield **0, 1, or N complete frames**. Incomplete data of the trailing frame must be retained for subsequent reads. Never assume "one client write = one server channelRead = one frame".

## 2. Distinguishing Fragmentation and Coalescing

| Scenario | Example | What the Decoder Must Do |
|---|---|---|
| Fragmentation | 4-byte header arrives as 2+2 bytes | Wait for complete header, do not read early |
| Incomplete payload | Header declares 10 bytes, only 3 arrived | Preserve state to wait for remaining 7 bytes |
| Coalesced frames | One chunk holds three complete frames | Emit three separate messages in order |
| Coalesced and fragmented | Two complete frames + 2 header bytes of third frame | Emit two frames, keep 2 trailing bytes |
| Cross-read frames | Tail of A + full B + head of C | Finish A, emit B, retain C |
| Invalid input | Length exceeds max, bad header | Reject/close per policy, never allocate unboundedly |

~~~mermaid
flowchart LR
    T["TCP: arbitrary byte chunks"] --> C["Cumulation ByteBuf"]
    C --> D["Framing Decoder"]
    D --> F1["Frame 1"]
    D --> F2["Frame 2"]
    D --> F3["Frame 3"]
    F1 --> P["Payload Decoder"]
    F2 --> P
    F3 --> P
    P --> H["Business Handler"]
~~~

A decoder does not just solve "coalesced frames"; it also solves "a frame split across multiple reads". Therefore, all multi-frame examples and tests should exercise both phenomena together.

## 3. Pipeline Layers

~~~text
TCP Socket
   ↓ inbound ByteBuf (chunks without message boundaries)
Frame decoder (length-prefix / delimiter / fixed-length)
   ↓ 0..N ByteBufs, each containing exactly one payload/frame
Message decoder (String / JSON / protobuf)
   ↓ 0..N business objects
Business handler
~~~

- **Framing decoder** determines boundaries based on a defined protocol.
- **Message decoder** interprets the content **inside a single frame**.
- **Business handler** receives complete messages without having to stitch TCP fragments.

Do not place `StringDecoder` directly after the transport expecting it to understand frames. If one chunk contains two strings along with binary headers, StringDecoder may produce a single string containing both headers and both payloads instead of two messages.

### 3.1. Common Framing Approaches

| Protocol | Netty Codec | Best For | Risks |
|---|---|---|---|
| Fixed length | `FixedLengthFrameDecoder` | Fixed n-byte records | Does not support variable lengths without extra rules |
| Line / delimiter | `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder` | Text commands/logs | Delimiter inside payload, escaping, max length |
| Length-prefix | `LengthFieldBasedFrameDecoder` | RPC, binary records, framed TCP text | Offset, byte order, length adjustment, max frame |
| Stateful protocol | Custom `ByteToMessageDecoder` | Complex headers, multiple states | Forgetting reset, non-advancing index, buffer leaks |

For standard length-prefix protocols, **prefer built-in codecs**. Write a custom decoder when logic cannot be cleanly expressed with standard codecs.

## 4. ByteBuf and Invariants to Remember

`ByteBuf` has two crucial indices:

~~~text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

readableBytes() = writerIndex() - readerIndex()
~~~

- `readerIndex`: position of the next byte to read.
- `writerIndex`: position just after the last validly written byte.
- `readableBytes`: actual number of bytes available for parsing.
- `capacity`: currently allocated space, **not** the amount of data received.

For example, if capacity=1024 and writerIndex=2, the decoder only has **2 readable bytes** when readerIndex=0; it cannot call `readInt()` for 4 bytes just because capacity is large enough.

### 4.1. Multiple Frames in One Readable Window

~~~text
readerIndex = 0
  |
  v
[Length 1][A][Length 2][B C][Length 3][D E F]
                                          ^
                                          writerIndex

Decode pass 1: readerIndex advances from 0 to 5
Decode pass 2: readerIndex advances from 5 to 11
Decode pass 3: readerIndex advances from 11 to 18
~~~

Each consumed frame means `readerIndex` must advance by **the exact byte count of that frame**. Never jump past the next frame's header, and never backtrack to re-read an already-emitted frame.

### 4.2. Why Must Incomplete Trailing Bytes Be Preserved?

Suppose:

~~~text
[Length=1][A][Length=2][B C][00 00]
                            └── only first 2 bytes of next header
~~~

The decoder must emit A and BC, while **retaining 00 00**, neither discarding nor emitting it. When `00 02 4F 4B` arrives, the two fragments combine into header `00 00 00 02` and payload `"OK"`.

## 5. ByteToMessageDecoder Loops Decoding Automatically

Netty's `ByteToMessageDecoder` manages **cumulation** — newly arrived bytes combined with unconsumed bytes from earlier reads. During one inbound pass, it can invoke `decode(ctx,in,out)` **multiple times** to extract all complete frames.

A conceptual model:

~~~text
channelRead(inputBuffer)
    │
    ├─ Cumulate input and previously leftover bytes
    │
    ├─ callDecode(cumulation, output)
    │     ├─ decode() → frame A, index advances
    │     ├─ decode() → frame B, index advances
    │     ├─ decode() → frame C, index advances
    │     └─ decode() → insufficient bytes or end of input → stop
    │
    └─ Forward each produced frame to the next inbound handler
~~~

The diagram is conceptual, not a strict guarantee of every internal step; the essential outcome is that **a single inbound event can produce multiple output messages**.

### 5.1. Emitting One Frame per decode Call Is Sufficient

Usually you should write `decode` like this:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    if (in.readableBytes() < 4) {
        return;
    }

    in.markReaderIndex();
    int length = in.readInt();

    if (length <= 0 || length > MAX_PAYLOAD_BYTES) {
        throw new CorruptedFrameException("Invalid length");
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex();
        return;
    }

    out.add(in.readRetainedSlice(length));
}
~~~

This code produces **one frame per decode invocation**; `ByteToMessageDecoder` keeps calling decode as long as progress is made and bytes remain, so there is no need to add a hard-to-control `while` loop yourself.

### 5.2. The Progress Rule

| What One decode Pass Does | Evaluation |
|---|---|
| Consumes no bytes, emits nothing | Correct when header/payload is incomplete: return and wait |
| Consumes one frame, emits one output | Correct, makes progress |
| Consumes bytes without emitting | Can be valid when skipping protocol headers/bytes; must have a clear reason |
| Emits an output **without consuming bytes** | Wrong; can loop/duplicate the same message; Netty checks for progress |
| Spins/polls until bytes appear | Wrong; can lock the very EventLoop needed to read the socket |

### 5.3. Why Avoid Writing an Unbounded `while(true)` Loop?

~~~java
while (true) {
    out.add(parseWithoutMovingReaderIndex(in)); // Wrong: infinite loop.
}
~~~

A custom loop must guarantee **advancing the index or returning** on every branch. When already using `ByteToMessageDecoder`, leveraging its built-in decode loop is much easier to test.

`setSingleDecode(true)` on `ByteToMessageDecoder` can be useful in certain cases that switch pipelines or protocols after the first frame, but is not a normal setting for multi-frame protocols: remaining bytes may wait until the next decode cycle and add unwanted latency.

## 6. Custom Bounded Length-Prefix Decoder

Example protocol:

~~~text
[4-byte unsigned length, big-endian][UTF-8 payload]

The length field counts payload bytes, excluding header.
Accepts length from 1 to maxPayloadBytes.
Length 0 is invalid in this example.
~~~

Use `readUnsignedInt()` because the length field is an unsigned 32-bit integer; its return type is `long`. Validate bounds **before casting to int**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class BoundedLengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;

    private final int maxPayloadBytes;

    public BoundedLengthFrameDecoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0) {
            throw new IllegalArgumentException(
                "maxPayloadBytes must be positive"
            );
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Incomplete header: leave existing bytes untouched.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        // Mark before header so we can retry reading later.
        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        // Reject empty and oversized frames before allocating.
        if (payloadLength == 0
                || payloadLength > maxPayloadBytes) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength
            );
        }

        // Partial payload only: restore header as well.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Complete frame available. Reader advances by payloadLength.
        // Retain so frame stays valid when decoder releases cumulation.
        ByteBuf frame =
            in.readRetainedSlice((int) payloadLength);

        // Hand frame off to the next inbound pipeline stage.
        out.add(frame);
    }
}
~~~

### 6.1. Why Is mark/reset Important?

Suppose the input receives:

~~~text
00 00 00 05 | 48 45
length=5      H  E
~~~

After `readUnsignedInt()`, `readerIndex` sits right before H, leaving only 2 readable bytes when 5 are needed. You must call `resetReaderIndex()` to go back to the **start of the header**, not merely the start of the payload.

Without resetting, the next invocation could interpret the initial payload bytes as a new length, causing frame misalignment and risking false rejections or bloated cumulation.

**Correct:**

~~~text
Before parse:        readerIndex → 00 00 00 05 H E
Read header:                       readerIndex → H E
Incomplete payload:  readerIndex → 00 00 00 05 H E
Wait for new bytes; then re-parse the same header.
~~~

### 6.2. Why Use readRetainedSlice?

`ByteToMessageDecoder` manages `in` and cumulation. If the decoder needs an emitted frame added to `out` to outlive the decode pass, the output must hold a valid reference. `readRetainedSlice` creates a view sharing the underlying bytes while incrementing the reference count appropriately for downstream.

After `out.add(frame)`, the decoder must not call `frame.release()` immediately, because ownership has been transferred. The final consumer handles/releases it per contract; `StringDecoder` normally auto-releases the input `ByteBuf` it processes, and `SimpleChannelInboundHandler<ByteBuf>` auto-releases after its callback by default.

### 6.3. Are Empty Frames Valid?

The example protocol rejects length 0. Another protocol might use empty frames as keepalives; in that case, define behavior explicitly and still **consume the header** so the decoder makes progress. Never emit outputs repeatedly over the same bytes without advancing readerIndex.

### 6.4. Limiting One Frame Is Not Enough to Prevent Overload

A 1024-byte max payload only blocks **one** oversized frame. A client can still send 100,000 tiny frames, keep the server busy, or open many connections. You also need limits on connections, inbound cumulation, CPU, business queues, timeouts, and outbound backpressure.

## 7. Tracing Three Frames and a Partial Next Frame

Data in a single inbound `ByteBuf`:

~~~text
00 00 00 01 41 00 00 00 02 42 43 00 00 00 03 44 45 46
              A                  B  C                 D  E  F
~~~

Total 18 bytes: 5-byte frame A, 6-byte frame BC, and 7-byte frame DEF.

| Decode Pass | Initial readerIndex | Length | Output | Subsequent readerIndex |
|---|---:|---:|---|---:|
| 1 | 0 | 1 | A | 5 |
| 2 | 5 | 2 | BC | 11 |
| 3 | 11 | 3 | DEF | 18 |
| 4 | 18 | No header left | None | 18 |

The business handler receives sequentially:

~~~text
business.channelRead("A")
business.channelRead("BC")
business.channelRead("DEF")
~~~

If frame DEF is followed by two initial bytes of the next header `00 00`, the decoder must **retain them** and not emit a fourth frame. When `00 02 4F 4B` arrives, it combines into `00 00 00 02 4F 4B` and emits `"OK"`.

Key takeaway: **one input buffer does not equal one business.channelRead call** once a framing decoder is in place.

## 8. Prefer LengthFieldBasedFrameDecoder When the Format Is Simple

For the `[4-byte length][payload]` protocol, use the built-in codec:

~~~java
channel.pipeline().addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        1024 + 4, // maxFrameLength includes header and payload
        0,        // lengthFieldOffset
        4,        // lengthFieldLength
        0,        // lengthAdjustment
        4         // initialBytesToStrip: strip header
    )
);
~~~

### 8.1. Parameter Meanings

| Parameter | Meaning | Value in Example |
|---|---|---:|
| `maxFrameLength` | Whole-frame limit as computed by the codec | 1028 |
| `lengthFieldOffset` | Position of the length field within the frame | 0 |
| `lengthFieldLength` | Length of the length field | 4 |
| `lengthAdjustment` | Adjustment when length is not simply the payload size | 0 |
| `initialBytesToStrip` | Number of leading bytes stripped from output | 4 |

If the header includes magic/version before the length or the length includes the header, the configuration differs. Never copy parameters blindly just because another protocol also has a length field.

### 8.2. The Built-In Decoder Also Handles Multiple Frames

`LengthFieldBasedFrameDecoder` builds on `ByteToMessageDecoder`: when bytes for frame 1 are ready it emits frame 1, continues to frame 2, and stops when bytes for the next frame are insufficient.

~~~java
channel.pipeline()
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4))
    .addLast("textIn",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business",
        new MyStringHandler());
~~~

`MyStringHandler` is written by the application. A single TCP `ByteBuf` containing multiple frames can trigger multiple separate `String` deliveries to the business handler in the same inbound pass.

### 8.3. Oversized and Invalid Data

`LengthFieldBasedFrameDecoder` throws `TooLongFrameException` and has mechanisms for handling oversized frames. If a peer intentionally sends a length beyond limits or malformed data, apply policies to reject/close the child connection and record metrics. Never cumulate bytes unboundedly waiting for a huge length declared by the client.

## 9. Complete Example: Multiple Requests in One Read → Multiple Responses

The server below uses Netty 4.1.x and Java 11+. Clients send length-prefixed UTF-8 requests. Business logic replies `"ack:<sequence>:<request>"`. If one inbound buffer holds three complete frames, the business handler executes three times and produces three responses.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class MultiFrameTcpServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int PORT = 9000;

    private static final class BusinessHandler
            extends SimpleChannelInboundHandler<String> {

        private long sequenceForThisChannel;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            sequenceForThisChannel++;
            String response = "ack:" + sequenceForThisChannel
                + ":" + request;

            // Write each frame's response; do not flush individually yet.
            ctx.write(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            ctx.flush(); // Batch writes from this read cycle.
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: classify error, do not log sensitive payloads.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new BusinessHandler());
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 9.1. Tracing Inbound and Outbound

Inbound flows from head toward tail:

~~~text
TCP ByteBuf
 → LengthFieldBasedFrameDecoder: 0..N payload ByteBufs
 → StringDecoder: each payload ByteBuf → String
 → BusinessHandler: each String → one response
~~~

Outbound from `ctx.write(response)` flows toward head:

~~~text
BusinessHandler context
 → StringEncoder: String → UTF-8 ByteBuf
 → LengthFieldPrepender: prepends 4-byte length
 → transport: awaits flush
~~~

Registering `LengthFieldPrepender` **before** `StringEncoder` is necessary because outbound runs from tail toward head. Reversing them would cause the prepender to see a `String` before it was encoded, resulting in missing length prefixes on the client.

### 9.2. Why Not writeAndFlush for Each Frame?

Business calls `ctx.write` per response and `ctx.flush` in `channelReadComplete`. Batching can reduce the overhead of many small flushes when one inbound pass yields multiple frames.

However, `channelReadComplete` is **not** a client-defined message batch boundary; it marks the completion of a Netty read cycle. If responses are generated asynchronously in a worker pool, the flush in readComplete may happen **before** responses are written, requiring explicit flushes or deadlines. For latency-sensitive apps without batching, call `ctx.writeAndFlush` per response.

### 9.3. Per-Channel State

Each child receives `new BusinessHandler()`, so `sequenceForThisChannel` belongs to one Channel. When callbacks run on the owner EventLoop and no other thread touches the field, incrementing the variable is safe. Never share one mutable handler across all Channels just to save allocations without designing proper state/thread safety.

### 9.4. Limitations of the Demo

This example teaches framing and is not a production server: it lacks TLS, authentication, connection quotas, idle timeouts, graceful child channel draining, metrics, and comprehensive backpressure. When adding TLS, place `SslHandler` near head so it decrypts before framing and encrypts after outbound framing.

## 10. EmbeddedChannel Testing: Three Frames From One Inbound Buffer

`EmbeddedChannel` is the tool for testing handler/codec paths without opening sockets. JUnit 5 + Netty 4.1.x.

### 10.1. Test 1 — N Separate Outputs Emitted in Order

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class MultipleFramesTest {
    @Test
    void oneBufferProducesThreeStrings() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(1);
        wire.writeCharSequence("A", StandardCharsets.UTF_8);
        wire.writeInt(2);
        wire.writeCharSequence("BC", StandardCharsets.UTF_8);
        wire.writeInt(3);
        wire.writeCharSequence("DEF", StandardCharsets.UTF_8);

        try {
            assertTrue(channel.writeInbound(wire));
            assertEquals("A", channel.readInbound());
            assertEquals("BC", channel.readInbound());
            assertEquals("DEF", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            // Ownership of wire was transferred to EmbeddedChannel.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

A single `writeInbound(wire)` produced three `String` outputs. `StringDecoder` consumes and releases the input `ByteBuf` per codec rules; the test simply pulls Strings from the inbound queue.

### 10.2. Test 2 — Next Chunk Completes A and Contains B

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentAndCoalesceTest {
    @Test
    void waitsThenEmitsTwoFramesAfterSecondChunk() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            // Length=3, but only one payload byte 'A'.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 3, 65}
                )
            ));
            assertNull(channel.readInbound());

            // Completes 'ABC', followed by frame 'Z'.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {66, 67, 0, 0, 0, 1, 90}
                )
            ));

            assertEquals("ABC", channel.readInbound());
            assertEquals("Z", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This demonstrates that cumulation both holds the missing portion of A and processes B present in the same new inbound chunk.

### 10.3. Test 3 — Built-In Decoder Also Handles Multiple Frames

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class BuiltInDecoderTest {
    @Test
    void twoConcatenatedFramesYieldTwoMessages() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(2);
        wire.writeCharSequence("hi", StandardCharsets.UTF_8);
        wire.writeInt(3);
        wire.writeCharSequence("bye", StandardCharsets.UTF_8);

        try {
            assertTrue(channel.writeInbound(wire));
            assertEquals("hi", channel.readInbound());
            assertEquals("bye", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### 10.4. Test 4 — Oversized Length Rejected at Header

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OversizedLengthTest {
    @Test
    void rejectsLengthBeyondLimit() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(1024));

        try {
            // Header length = 1025; no need to wait for payload.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 4, 1})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The decoder's `CorruptedFrameException` is a subtype of `DecoderException`. Close the child connection per policy when receiving an invalid length; do not wait for an oversized declared payload.

### 10.5. Test 5 — Business Handler Consumes All Messages

If a business handler consumes Strings immediately, `EmbeddedChannel.readInbound()` will be empty even though the business handler received all N callbacks. Assert on separate state:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class BusinessReceiveCountTest {
    @Test
    void oneChunkCallsBusinessThreeTimes() {
        List<String> seen = new ArrayList<>();

        SimpleChannelInboundHandler<String> business =
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    seen.add(msg);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            business
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(1);
        wire.writeByte('X');
        wire.writeInt(1);
        wire.writeByte('Y');
        wire.writeInt(1);
        wire.writeByte('Z');

        try {
            channel.writeInbound(wire);
            assertEquals(List.of("X", "Y", "Z"), seen);
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel.writeInbound(...)` reports whether messages remain in the **test's inbound queue**; when the business handler consumes everything, an empty queue does not mean the decoder failed.

## 11. Testing Outbound: Header and Payload Are One Logical Byte Sequence

The protocol's response format is:

~~~text
String response → UTF-8 bytes → 4-byte length-prefix → TCP
~~~

In the pipeline, register `LengthFieldPrepender` before `StringEncoder` because outbound flows backward:

~~~java
p.addLast("frameOut", new LengthFieldPrepender(4));
p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
~~~

`LengthFieldPrepender` may put **header and payload into two separate ByteBufs** on the outbound queue. TCP can also split or coalesce bytes arbitrarily. Tests must never assert "one response = one ByteBuf = one packet".

### 11.1. Test Merging ByteBufs to Verify Wire Format

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundFrameFormatTest {
    @Test
    void outputContainsLengthThenUtf8() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        ByteBuf combined = Unpooled.buffer();

        try {
            assertTrue(channel.writeOutbound("ABC"));

            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    combined.writeBytes(
                        part, part.readerIndex(), part.readableBytes()
                    );
                } finally {
                    part.release();
                }
            }

            assertEquals(3, combined.readInt());
            assertEquals(
                "ABC", combined.toString(StandardCharsets.UTF_8)
            );
            assertEquals(3, combined.readableBytes());
        } finally {
            combined.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Each `readOutbound` hands `ByteBuf` ownership to the test, so the test must release each part. `combined` is allocated by the test and also needs releasing.

## 12. Complete Frames + Partial Tail Scenario

Suppose a single input contains:

~~~text
[Complete Frame A][Complete Frame B][Complete Header C][Only 2/5 bytes of Payload C]
~~~

A correct decoder must:

1. Emit A;
2. Emit B;
3. Speculatively read header C;
4. See payload C is incomplete and `resetReaderIndex` back before header C;
5. Return; retain incomplete bytes in cumulation;
6. On the next read, parse C, then process any subsequent frames if bytes remain.

Incorrect behaviors:

- Returning permanently after frame A and dropping B;
- Calling `clear()` on input after emitting A/B;
- Reading header C then returning **without resetting**;
- Treating `capacity>=payloadLength` as sufficient bytes;
- Releasing `in` owned by `ByteToMessageDecoder`;
- Opening an unbounded custom queue to store all leftovers.

### 12.1. When a Specialized Parser Is Needed

A state-machine decoder may also choose to **consume the header**, save the length in a per-Channel field, and wait for the payload without resetting. That approach is valid if the state machine accurately tracks state. Never mix "already consumed header" with parsing logic that "always expects a new header next time".

For simple protocols, mark/reset keeps code easier to understand and test.

## 13. Reference Counting When One Input Produces N Outputs

An inbound buffer containing N frames can produce N retained slices:

~~~text
ByteToMessageDecoder cumulation
   ├─ readRetainedSlice(frame A) → downstream A
   ├─ readRetainedSlice(frame B) → downstream B
   ├─ readRetainedSlice(frame C) → downstream C
   └─ partial tail               → retained by decoder
~~~

Ownership rules:

- `ByteToMessageDecoder` manages input/cumulation; custom decoders do not release `in`.
- `out.add(frame)` transfers output ownership downstream; the decoder does not release it right away.
- `readRetainedSlice` gives the view a valid lifetime when the decoder releases or discards cumulation.
- `MessageToMessageDecoder` normally auto-releases inputs it handles, e.g., `StringDecoder` takes a ByteBuf and returns a String.
- `SimpleChannelInboundHandler<ByteBuf>` auto-releases after the callback by default; do not double-release.
- `ctx.writeAndFlush(buf)` transfers outbound ownership; the caller must not release buf after writing.

### 13.1. Wrong: Retaining an Unretained Slice Past the Callback

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf frameA = msg.readSlice(5);
    ByteBuf frameB = msg.readSlice(5);

    // WRONG if the queue uses frames after the callback auto-releases msg.
    workQueue.add(frameA);
    workQueue.add(frameB);
}
~~~

`readSlice` does not increment refCnt. If you must send frames to another executor, create a `readRetainedSlice` with explicit lifecycle and cleanup, or copy into a `byte[]`/immutable object. Bounded queues and cancellation policies are mandatory to avoid pinning pooled/direct memory indefinitely.

### 13.2. One Chunk With Many Frames Should Not Drive Unbounded Queues

A peer can send thousands of tiny frames. Emitting them all is right at the **protocol** level, yet the business layer needs limits: pending requests per Channel, global queue bytes, timeouts, scheduler fairness, and backpressure. Never spawn a thread per frame.

## 14. Backpressure and Avoiding EventLoop Blocking

| Layer | Risk | Solution |
|---|---|---|
| Cumulation | Client sends header but never finishes frame | Max length, idle/read timeouts, connection limits |
| Decoder | Many frames in one input | Short callbacks, avoid heavy parsing, metrics |
| Business | N requests need blocking JDBC/HTTP | Offload to bounded worker pool, timeouts |
| Worker queue | N tasks produced faster than consumed | Per-Channel and system-wide quotas |
| Outbound | Slow-reading client, pending writes grow | `Channel.isWritable()`, `channelWritabilityChanged()`, watermarks |
| Memory | Holding many retained `ByteBuf`s | Ownership/cancel cleanup, frame limits, bounded queues |

### 14.1. Never Sleep/Poll Waiting for Enough Bytes

Wrong inside `decode`:

~~~java
while (in.readableBytes() < requiredBytes) {
    Thread.sleep(1);
}
~~~

That blocks the very `EventLoop` responsible for reading more bytes from the socket, stalling many Channels. The right approach is to **return when data is insufficient**; Netty invokes it again when new input arrives.

### 14.2. channelReadComplete Does Not End a Message Batch

`channelReadComplete` fires after one read cycle in the pipeline, not because the peer finished sending all business messages. If batching responses, you may flush here, though you need a separate strategy for async responses and must avoid leaving data stranded when an upstream handler does not forward the event.

### 14.3. Do Not Use setSingleDecode to Mask Overload

`setSingleDecode(true)` helps in certain protocol-switch situations, yet does not solve backpressure on its own. Decoding fewer frames per pass leaves remaining bytes sitting in cumulation awaiting the next turn. For regular streams, prefer bounding queues/producer rates and keeping EventLoop handlers lightweight.

## 15. Distinguishing TCP, TLS, and UDP

**TCP:** An ordered byte stream with no message boundaries. Even if the sender writes one frame per call, the receiver may get multiple frames in one read.

**TLS:** `SslHandler` decrypts TLS records before application framing. TLS records also do not equate to application frames. Correct pipeline:

~~~text
TCP → SslHandler (decrypt)
    → LengthFieldBasedFrameDecoder
    → StringDecoder / business
~~~

Outbound flows in reverse: business → StringEncoder → LengthFieldPrepender → SslHandler → TCP. TCP being active does not prove the TLS handshake or authentication succeeded.

**UDP:** Datagram boundaries are preserved by the transport, yet **one datagram can carry multiple internal records** if the protocol defines it so. A UDP parser must split records within that datagram; never blindly cumulate bytes across datagrams/peers like TCP. UDP can also drop, duplicate, or reorder datagrams.

## 16. Diagnosing Common Errors

| Symptom | Cause | Check / Fix |
|---|---|---|
| Three frames in one chunk, business sees only one | Parsed one frame and dropped trailing bytes | Use `ByteToMessageDecoder`/standard codec, verify decode loop |
| Next frame header gets misparsed | Forgot reset when payload was incomplete | Use mark/reset or per-Channel state machine |
| `IndexOutOfBoundsException` | Used `capacity` instead of `readableBytes` | Check sufficient header/payload bytes |
| Strings contain weird header bytes | Placed StringDecoder before frame decoder | Frame first, decode payload second |
| Decoder infinite loop | Emitted without consuming; missing return | Verify progress invariant |
| Partial tail lost | Wrongly called `clear()` or released input | Let cumulation hold leftovers |
| Huge frames spike memory | Unbounded length | Max frame, timeouts, and memory quotas |
| `IllegalReferenceCountException` | Unretained view, double release, use-after-handoff | Audit input/output ownership |
| EmbeddedChannel returns false even though business got N messages | Business consumed all messages, inbound queue empty | Assert on callback list/state |
| Responses lack length prefix | Outbound encoders in wrong order | StringEncoder must run before prepender from tail to head |
| EventLoop lag | Heavy business/blocking or excessive decode CPU | Offload heavy work with bounds |
| TLS succeeds but app framing fails | Confused TLS record with application frame | Still need a framing decoder after TLS |

### 16.1. Recommended Debugging Process

1. Write out the protocol bytes of three frames, including headers.
2. Push them with a **single** `EmbeddedChannel.writeInbound`.
3. Assert all three outputs in exact order.
4. Split the first frame into multiple chunks and check the decoder does not emit early.
5. Test a chunk with the tail of frame A plus complete frame B.
6. Add StringDecoder/protocol codec and check business callback count.
7. Verify outbound length-prefixing by concatenating output ByteBufs.
8. Test length 0, over-max, incomplete frame, EOF, and mid-stream disconnects.
9. Verify ownership and run the leak detector in dev/CI.
10. Add loopback TCP integration tests and TLS tests if TLS is used.

## 17. Practice Exercises

### Exercise 1 — Calculate readerIndex

A `ByteBuf` holds a 2-byte frame `AB`, a 1-byte frame `C`, and a 3-byte frame `DEF`. Compute the total byte count, `readerIndex` after each frame, and the number of business callbacks for a correct decoder.

### Exercise 2 — Two Frames and a Partial Tail

The input contains two complete frames followed by the first three bytes of the third frame's header. Describe the outputs, `readerIndex` after the decoder finishes, and the retained bytes awaiting the next read.

### Exercise 3 — Fix a Broken Decoder

A `ChannelInboundHandlerAdapter` calls `readInt`, reads the payload, and returns. Rewrite it as a `ByteToMessageDecoder` emitting one frame per decode call with max length, mark/reset, and `readRetainedSlice`.

### Exercise 4 — Progress Invariant

A decoder calls `out.add(in.slice(in.readerIndex(), 1))` without advancing `readerIndex`. Why is this dangerous? Does replacing `slice` with `retainedSlice` fix it?

### Exercise 5 — Different Header Layout

A frame has 2 magic bytes, 1 version byte, 4 length bytes, and payload. Length counts only the payload. Verify `lengthFieldOffset=3`, `lengthFieldLength=4`, `lengthAdjustment=0`, and `initialBytesToStrip=7` if output should contain only the payload. Compute `maxFrameLength` when max payload is 1024 bytes.

### Exercise 6 — Response Batching

One inbound batch produces 50 responses. Write a business handler using `ctx.write` in `channelRead0` and `ctx.flush` in `channelReadComplete`. Why does this approach need adjustment when responses are generated asynchronously after a worker pool completes?

### Exercise 7 — ByteBuf Ownership

After `out.add(in.readRetainedSlice(length))`, who releases the frame? If business receives the ByteBuf via `SimpleChannelInboundHandler`, how does auto-release behave? If offloading to an executor, should you copy or retain, and how should cleanup work on task rejection/cancellation?

### Exercise 8 — Resource Limits

One client sends a header with length=2 GiB and goes silent; another client sends 100,000 1-byte frames. Design max frame limits, timeouts, CPU/queue quotas, backpressure, and connection-closing policies.

### Exercise 9 — TCP vs. UDP

A UDP datagram contains three TLV records. Contrast splitting those three records with cumulating frames over TCP. Explain why sender checks and sequence numbers are needed if the application requires reliability.

### Exercise 10 — Complete Test Suite

Write `EmbeddedChannel` tests for N frames in one read, fragmented frame, tail-of-A + B chunk, bad header, over-max length, length 0 per policy, two frames + partial tail, outbound framing, and ByteBuf release. Then test over real TCP on loopback.

## 18. Design Checklist and Conclusion

- [ ] Never treat one `channelRead` as one application message.
- [ ] Distinguish TCP fragmentation from coalescing.
- [ ] Place framing decoders **before** String/JSON/protocol decoders.
- [ ] One chunk may yield **0..N** frames.
- [ ] Decoders emit all complete frames and keep incomplete leftovers.
- [ ] Use `readableBytes` rather than capacity to check headers/payloads.
- [ ] Use mark/reset or a proper state machine when the header is read but the payload is missing.
- [ ] Maintain decode progress: emitting must accompany consuming bytes.
- [ ] Never spin or block the `EventLoop` waiting for input.
- [ ] Enforce max frame sizes, timeouts, and queue/memory limits.
- [ ] Use retained slices or copies per ownership rules, releasing properly downstream.
- [ ] Never share stateful/cumulating decoders across Channels.
- [ ] Keep outbound StringEncoder/LengthFieldPrepender in the proper order.
- [ ] Have explicit policies for batching/flush and backpressure.
- [ ] Test with `EmbeddedChannel` for coalescing, fragmentation, partial tails, invalid lengths, and errors.
- [ ] Add TCP/TLS integration tests before production.

**Conclusion:** A single Netty read can contain multiple complete frames along with part of an incomplete frame. The framing decoder must **emit each frame in order**, advance `readerIndex` by the consumed bytes, and retain any remainder until the next read. `ByteToMessageDecoder` handles cumulation and repeated decode calls; combining length validation, `ByteBuf` ownership, `EmbeddedChannel` tests, timeouts, and backpressure safely handles both split and coalesced TCP messages.
