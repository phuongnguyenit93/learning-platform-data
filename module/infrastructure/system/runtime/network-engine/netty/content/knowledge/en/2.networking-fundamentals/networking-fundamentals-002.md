# TCP Provides a Byte Stream Rather Than Message Boundaries

When building asynchronous clients/servers with Netty, a common mistake that leads to bugs is assuming each `writeAndFlush()` call on the sender side corresponds to exactly one `channelRead()` on the receiver side. **TCP makes no such guarantee.** TCP provides an **ordered, reliable stream of bytes** between the two ends of a connection; the notion of a "message" must be defined by the application protocol itself.

This is the foundation for understanding why a Netty pipeline usually needs a **frame decoder** before business-logic handlers, why message sizes must be bounded, and why you cannot infer a complete request from the byte count of a received `ByteBuf`.

## 1. What Does TCP Guarantee, and What Does It Not?

In a normally functioning TCP connection, bytes are delivered to the receiving application in the exact **byte order** in which the sending application wrote them into the stream. TCP handles retransmission of lost data, deduplication, and segment reordering when needed. This does **not** mean TCP guarantees fixed latency, that a successful send means the receiver has already processed it, or that the connection will never drop.

The core point: TCP does not preserve boundaries between application write calls. For example, the sender writes two strings `HELLO` and `WORLD` in sequence:

```text
Sender:         write("HELLO")       write("WORLD")
TCP stream:     H E L L O W O R L D

The receiver may observe channelRead invocations such as:
  Case A: [HELLOWORLD]
  Case B: [HELLO] [WORLD]
  Case C: [HE] [LLOW] [ORLD]
  Case D: [H] [E] [L] [L] [O] [WORLD]

In all cases, the final byte sequence is still HELLOWORLD.
```

These patterns can appear even when the sender uses two separate `writeAndFlush()` calls. Nor does the number of `channelRead()` calls necessarily equal the number of TCP segments on the network; the OS, socket buffers, EventLoop scheduling, and data coalescing/reading mechanisms all influence how bytes are delivered up to the application.

The two phenomena commonly called **message fragmentation on read** (one message arrives across multiple reads) and **message coalescing on read** (multiple messages appear together in one read) are normal consequences of a TCP stream. The popular phrase "TCP sticky packets" can mislead people into thinking TCP did something wrong; in reality, the application protocol is responsible for defining message boundaries.

> `ByteBuf.readableBytes()` only tells you how many bytes are currently readable in the buffer at that moment. It is not automatically the length of an application message.

## 2. Why Can't `channelRead()` Understand Messages on Its Own?

Suppose a custom protocol defines three commands: `PING`, `DATA`, and `QUIT`. The sender writes all three commands in sequence, but the receiver may receive the string `PINGDATAQUIT` in a single `ByteBuf`. The handler cannot know where to split unless the protocol defines a rule. Conversely, when receiving `PI` followed by `NG`, treating `PI` as a complete command causes an error.

The following handler is **protocol-incorrect** if the application assumes each `channelRead0()` contains one complete command:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf chunk) {
    String command = chunk.toString(StandardCharsets.UTF_8);
    processCommand(command); // Wrong if chunk is only part of a command or multiple commands
}
```

Beyond boundary bugs, decoding UTF-8 on each individual chunk can corrupt multi-byte characters when a character is split across two reads. You should only convert bytes to a string **after determining that all bytes of a message have arrived** (or use a stateful character decoder if the protocol requires streaming processing).

Enabling `TCP_NODELAY`, changing buffer sizes, or calling `flush()` multiple times **does not create message boundaries**. Those settings may affect latency and how bytes are transmitted, but they do not alter TCP's contract.

## 3. Framing: Rules for Splitting Messages at the Application Layer

**Framing** is the technique of adding recognizable boundaries on top of a continuous byte stream. Both client and server must agree on the wire format.

| Framing approach | Splitting rule | Usage examples and notes |
| --- | --- | --- |
| Fixed length | Each message is exactly `N` bytes | Simple, but wasteful when data varies in length; Netty has `FixedLengthFrameDecoder`. |
| Delimiter | Ends at `\n`, `\r\n`, or another delimiter | Suitable for line-based protocols; must specify escaping/encoding and a length limit; Netty has `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder`. |
| Length prefix | Header records the byte count of the following payload | Suitable for binary or UTF-8 data; Netty has `LengthFieldBasedFrameDecoder` and `LengthFieldPrepender`. |
| Protocol syntax | Header, length field, message type, etc. per a custom spec | Suitable for complex protocols; can combine decoders and structural validation. |
| Close connection to end data | Read until EOF | Only suitable for certain one-shot transfer protocols; unsuitable for multiple requests on a long-lived connection. |

For example, choose a **4-byte prefix representing the payload length** in big-endian byte order, followed immediately by that exact number of payload bytes:

```text
Frame = [length: 4 bytes][payload: length bytes]

Message "Hi" (UTF-8):
  00 00 00 02 | 48 69
  └── length ─┘ └text┘

Two messages "Hi" and "OK" concatenated on the same stream:
  00 00 00 02 48 69 00 00 00 02 4F 4B
  └──── frame 1 ────┘ └──── frame 2 ────┘
```

The decoder retains incomplete data: if only 2 bytes of the 4-byte header have arrived, it waits; once the header is read but payload bytes are still missing, it keeps waiting; when a full frame is available, it emits **one** payload. If two complete frames are already present in the same read, the decoder can emit two independent payloads.

**Units and limits must be agreed upon explicitly:** `length` in the example is the **number of payload bytes, excluding the 4-byte header**. For UTF-8, you must not use `String.length()` as the byte count because a Unicode character can occupy multiple bytes. Byte order must also be agreed upon, and invalid, negative, or oversized lengths must be handled.

## 4. Handling Framing with a Netty Pipeline

With the 4-byte length-prefix protocol above, you can use built-in handlers instead of manually stitching `ByteBuf` chunks:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.nio.charset.StandardCharsets;

public final class FramedChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;
    private static final int LENGTH_FIELD_BYTES = Integer.BYTES;

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        // Inbound: TCP bytes -> each ByteBuf contains exactly one payload.
        pipeline.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_FIELD_BYTES, // max total frame size
                0,                  // starting offset of length field
                LENGTH_FIELD_BYTES, // 4 bytes representing length
                0,                  // length counts payload only, excluding header
                LENGTH_FIELD_BYTES  // strip 4 header bytes from output
        ));

        // Outbound: ByteBuf payload -> [4-byte length][payload].
        pipeline.addLast("frameEncoder",
                new LengthFieldPrepender(LENGTH_FIELD_BYTES));

        pipeline.addLast("business", new SimpleChannelInboundHandler<ByteBuf>() {
            @Override
            protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
                String command = payload.toString(StandardCharsets.UTF_8);
                String reply = "PING".equals(command) ? "PONG" : "UNKNOWN";

                // ctx.writeAndFlush() goes through frameEncoder on the outbound path.
                ctx.writeAndFlush(Unpooled.copiedBuffer(
                        reply, StandardCharsets.UTF_8));
            }

            @Override
            public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                // Minimal example: close connection when decoding/handling fails.
                ctx.close();
            }
        });
    }
}
```

On the **inbound** path, `LengthFieldBasedFrameDecoder` accumulates bytes and only forwards once a full frame is present; `business` receives the payload with its header stripped, regardless of how TCP split or coalesced the data. On the **outbound** path, `LengthFieldPrepender` automatically writes the length equal to the actual number of bytes in the `ByteBuf` being sent.

The parameters of `LengthFieldBasedFrameDecoder` have decisive meanings:

| Parameter | Value | Meaning in this format |
| --- | --- | --- |
| `maxFrameLength` | `1_048_576 + 4` | Maximum total size **including** the header; the decoder rejects oversized frames. |
| `lengthFieldOffset` | `0` | Length starts at the first byte. |
| `lengthFieldLength` | `4` | Length header is 4 bytes wide. |
| `lengthAdjustment` | `0` | Length counts only the payload after the header. |
| `initialBytesToStrip` | `4` | Business handler does not have to re-read the length. |

Memory management note: `SimpleChannelInboundHandler<ByteBuf>` by default **automatically releases** the payload after `channelRead0()` finishes. If you need to use the buffer asynchronously outside the handler's scope, you must explicitly manage ownership, such as balanced `retain()` and `release()`. A newly created buffer passed to `writeAndFlush()` is taken over by Netty for outbound processing; you must not manually release it right after sending.

In real applications, the decoder only determines **boundaries**. Subsequent handlers still need to validate message contents: whether the command is valid, protocol version, authentication, empty payload, encoding, schema, and per-command limits.

## 5. Testing Partial Chunks and Multiple Frames with `EmbeddedChannel`

You do not need to spin up a real TCP server to test framing. `EmbeddedChannel` lets you feed byte chunks into the decoder and inspect the resulting payloads. The following example uses JUnit 5 and Netty 4.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TcpFramingTest {
    @Test
    void tachDuocFrameBiChiaNhoVaHaiFrameBiGop() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4));

        try {
            // Frame "HELLO": 00 00 00 05 48 45 4C 4C 4F.
            // 1st write lacks full header, 2nd write has only part of payload.
            assertFalse(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0})));
            assertFalse(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 5, 'H', 'E'})));
            assertTrue(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {'L', 'L', 'O'})));

            ByteBuf hello = channel.readInbound();
            assertNotNull(hello);
            try {
                assertEquals("HELLO", hello.toString(StandardCharsets.UTF_8));
            } finally {
                hello.release();
            }

            // A single writeInbound containing two independent frames.
            ByteBuf combined = Unpooled.buffer()
                    .writeInt(2).writeBytes(new byte[] {'O', 'K'})
                    .writeInt(2).writeBytes(new byte[] {'N', 'O'});
            assertTrue(channel.writeInbound(combined));

            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("OK", first.toString(StandardCharsets.UTF_8));
                assertEquals("NO", second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies two rules of the application protocol: **when bytes are insufficient, no message is emitted**, and **when multiple complete messages arrive, each is emitted cleanly**. It does not depend on how real TCP splits segments.

Additional cases you can add: header split across four reads; length exceeding `maxFrameLength` (expecting the decoder to throw an error); strings containing multi-byte UTF-8 characters; connection closed while payload is incomplete; multiple frames combined with a partial frame at the end of the buffer. These scenarios have far higher testing value than sending only a single intact frame.

## 6. Design Mistakes to Avoid

1. **Treating one `channelRead` as one request.** Place a frame decoder before business handlers and write tests for split/coalesced data.
2. **Using `String.length()` as the UTF-8 payload length.** The length header must count **encoded bytes**; `LengthFieldPrepender` works directly with `ByteBuf.readableBytes()`.
3. **Not bounding frame size.** A peer could declare a huge length, forcing the decoder to buffer excessive data or throw `TooLongFrameException`. Set a well-reasoned limit, handle the error, and close the connection per protocol policy.
4. **Decoding/copying all data too early.** Avoid repeatedly concatenating `String`s or allocating large buffers in every `channelRead`; Netty's decoders already handle byte accumulation for common framing styles.
5. **Confusing message boundaries with backpressure.** Framing answers "is one complete message ready?", while backpressure answers "should we keep receiving/sending at this rate?". When outbound accumulates, observe `Channel.isWritable()`, configure write-buffer watermarks, and avoid blocking work on the EventLoop.
6. **Assuming TLS or `flush()` replaces framing.** In Netty with TLS, `SslHandler` typically sits before the frame decoder on the inbound side: decrypt TLS first, then still reassemble application messages. TLS record boundaries are not custom protocol message boundaries.
7. **Forgetting `ByteBuf` release mechanisms.** Handlers manually managing reference counts can leak or double-release when passing buffers across asynchronous steps; clearly define which handler owns each buffer.

A useful distinction: **UDP** transfers data in datagrams and preserves datagram boundaries in the receive API; **TCP** transfers a continuous byte stream. However, UDP does not provide TCP's reliability or ordering guarantees, so transport selection must be based on overall protocol requirements.

## 7. Applied Scenario: Event Streaming Protocol Over a Long-Lived Connection

Suppose a Netty server receives JSON events from many clients over long-lived TCP connections. Each event may contain Vietnamese text and range in size from tens of bytes to hundreds of kilobytes. If the server parses JSON directly from each `ByteBuf`, it may encounter incomplete JSON or two JSON objects concatenated together.

A sound solution is to specify `4-byte length + UTF-8 JSON`, place `LengthFieldBasedFrameDecoder` before the JSON decoder and business handler, and place `LengthFieldPrepender` on the outbound response path. Enforce payload limits, validate schemas, and monitor frame lengths as well as connection counts to prevent excessive resource consumption. When business logic requires querying a database or calling a slow API, offload that work from the EventLoop so it does not stall byte reception for other connections.

**Self-check question:** A client calls `writeAndFlush()` three times to send three JSON payloads; the server receives only one `ByteBuf`. Does that prove TCP lost packet boundaries? No. TCP is still behaving according to its byte-stream contract; the length header is what enables the Netty decoder to emit three separate JSON messages for processing.

**Key takeaway:** TCP guarantees byte order within a connection, not that each send or read corresponds to one message. To get messages, define framing at the application protocol layer, implement it via the Netty pipeline, and test both split chunks and coalesced frames.
