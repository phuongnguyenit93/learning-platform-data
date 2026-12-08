# StringEncoder, StringDecoder, and Explicit Charset Selection

> **Chapter: Codecs and Framing**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding `EventLoop`, `ChannelPipeline`, handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, and `EmbeddedChannel`.  
> This lesson explains the roles of `StringEncoder`/`StringDecoder`, making charset selection part of the protocol contract, combining them with framing, and testing Unicode text data through a pipeline.

## 1. Why Must You Choose a Charset Explicitly?

A Java `String` is a sequence of characters represented as UTF-16 code units. Networks transmit **bytes**. When sending a string, the application must encode characters into bytes; when receiving, it must decode bytes back into characters using the **exact same charset**.

For example, the string:

~~~text
Xin chào, tiếng Việt! 🙂
~~~

encodes to different byte sequences depending on the charset. If the client encodes in UTF-8 while the server decodes with another charset, the received string may suffer corrupted diacritics, replacement characters, or mojibake.

Charset is therefore part of the **protocol contract**, not an optional machine-local detail.

Principles to uphold:

- Pick an explicit charset, typically `StandardCharsets.UTF_8` for new protocols.
- Use the same charset for both encoding and decoding.
- Never rely on the host/OS default charset.
- Define framing separately: a charset only converts bytes ↔ text and never splits messages on its own.
- Define a policy for invalid byte sequences if the protocol requires strict validation.

## 2. What Do StringEncoder and StringDecoder Do?

Netty provides both codecs in package `io.netty.handler.codec.string`:

| Codec | Direction | Input | Output | Responsibility |
|---|---|---|---|---|
| `StringEncoder` | Outbound | `CharSequence` (e.g., `String`) | `ByteBuf` | Encodes characters into bytes per charset |
| `StringDecoder` | Inbound | `ByteBuf` | `String` | Decodes bytes into characters per charset |

### 2.1. StringEncoder

Example:

~~~java
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

pipeline.addLast(
    "stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8)
);
~~~

When the outbound pipeline receives a `String`, `StringEncoder` encodes its contents into a UTF-8 `ByteBuf`. It **does not automatically add**:

- A length header;
- Delimiters such as `\n` or `\r\n`;
- Magic bytes, versions, or checksums;
- A dedicated TCP packet for the string.

If the protocol requires a length prefix, add a framing encoder like `LengthFieldPrepender`. If the protocol is line-oriented, the application must append the delimiter or use a dedicated delimiter encoder.

### 2.2. StringDecoder

~~~java
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

pipeline.addLast(
    "stringDecoder",
    new StringDecoder(StandardCharsets.UTF_8)
);
~~~

`StringDecoder` accepts a `ByteBuf` from the inbound pipeline and creates a `String` using the chosen charset.

It **is not a framing decoder**. Feeding a buffer containing two concatenated text messages into `StringDecoder` yields a single `String` containing all those bytes. Feeding half a message means it has no awareness that the rest will arrive on a later read.

### 2.3. Always Use Constructors With an Explicit Charset

Write:

~~~java
new StringEncoder(StandardCharsets.UTF_8);
new StringDecoder(StandardCharsets.UTF_8);
~~~

This makes the protocol obvious right at pipeline configuration. Never rely on no-arg constructors even if a Netty version provides a default charset; explicit declaration makes it clear during code review that client and server must agree on the charset.

## 3. Common Charsets and How to Choose

| Charset | Characteristics | Recommendation |
|---|---|---|
| `UTF-8` | Unicode, variable length 1 to 4 bytes per code point | Strong default for new protocols |
| `UTF-16BE` | Unicode, big-endian byte order, usually larger than UTF-8 for Latin text | Use only if explicitly mandated by protocol |
| `UTF-16LE` | Unicode, little-endian | Use only if explicitly mandated by protocol |
| `ISO-8859-1` | Single byte per character in Latin-1 set | Use only for legacy systems with explicit contracts |
| JVM default charset | Depends on environment/runtime configuration | Never use as a wire format |

### 3.1. UTF-8 Fits New Protocols

UTF-8 supports Vietnamese, English, emojis, and numerous scripts. It is ASCII-compatible for standard ASCII characters: `A` is byte `0x41` in both ASCII and UTF-8.

However, not every character takes one byte. Accented Vietnamese letters and emojis commonly require multiple bytes. Therefore, never measure UTF-8 payload sizes with `String.length()`.

### 3.2. Never Use Charset.defaultCharset()

Code to avoid:

~~~java
byte[] bytes = text.getBytes();
String decoded = new String(bytes);
~~~

Both calls use the JVM default charset. Two machines with different configurations can produce different outputs from the exact same source code.

Write instead:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

Similarly, pass the exact same charset to both Netty's `StringEncoder` and `StringDecoder`.

### 3.3. Charsets Do Not Normalize Unicode Automatically

Two strings can look identical yet have different Unicode representations (e.g., a precomposed character vs. a base character plus combining mark). UTF-8 encoding/decoding does not normalize them into the same canonical form.

If the protocol requires comparing or signing text in a canonical form, define Unicode normalization (such as NFC) explicitly at the application layer. Never assume picking UTF-8 resolves normalization, case folding, or comparison rules.

## 4. String Length Differs From Byte Length

This is a common bug with length-prefixing:

~~~java
String text = "Tiếng Việt 🙂";

int wrongLength = text.length();
int actualBytes = text.getBytes(StandardCharsets.UTF_8).length;
~~~

`String.length()` counts UTF-16 code units, not UTF-8 bytes. A non-BMP character such as an emoji can take two UTF-16 code units and four UTF-8 bytes. Accented Vietnamese characters also take multiple bytes.

When a protocol defines length as **payload byte count**, measure after encoding:

~~~java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
int payloadLength = payload.length;
~~~

In a Netty pipeline, place `StringEncoder` ahead of `LengthFieldPrepender` on the outbound path so the prepender measures the encoded `ByteBuf`, which is the true byte count.

### 4.1. Byte Length Is What the Wire Protocol Needs

| Quantity | Unit | Purpose |
|---|---|---|
| `String.length()` | UTF-16 code units | Certain Java String operations |
| `codePointCount(...)` | Unicode code points | Counting code points |
| `getBytes(UTF_8).length` | Bytes | Wire protocol length field |
| `ByteBuf.readableBytes()` | Bytes | Currently available payload byte count |

Never write `String.length()` into a header when the header specifies payload length in bytes. If the server allocates or reads using the wrong count, subsequent frames will lose alignment.

## 5. String Codecs Do Not Replace Framing

TCP is a byte stream. A single `channelRead` may contain:

- Part of a UTF-8 sequence;
- Part of a message;
- Multiple concatenated text messages;
- One complete message plus part of the next message.

`StringDecoder` simply decodes the **`ByteBuf` it receives**. It has no knowledge of application message boundaries.

### 5.1. Wrong Pipeline: Decoding Text Before Framing

~~~text
TCP ByteBuf
    ↓
StringDecoder(UTF_8)
    ↓
Business
~~~

Suppose the protocol uses `[4-byte length][UTF-8 payload]`. Putting StringDecoder straight after TCP makes it decode the 4 header bytes into characters alongside the payload; business receives mixed binary headers and text. If TCP splits a multi-byte UTF-8 character across two reads, decoding chunks independently can also produce replacement characters.

### 5.2. Correct Pipeline: Framing First, StringDecoder Second

~~~text
TCP bytes
   ↓
LengthFieldBasedFrameDecoder
   ↓
ByteBuf holding exactly one complete payload
   ↓
StringDecoder(UTF_8)
   ↓
One String per frame
   ↓
Business
~~~

Example:

~~~java
pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_BYTES + 4,
        0,
        4,
        0,
        4
    )
);
pipeline.addLast(
    "stringIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
pipeline.addLast("business", new TextHandler());
~~~

`LengthFieldBasedFrameDecoder` handles cumulation and frame extraction. `StringDecoder` receives only complete payloads.

### 5.3. Why Is This Especially Important for UTF-8?

A UTF-8 code point can span multiple bytes. If a read ends mid-sequence—for example, holding only the leading byte of a multi-byte character—a text decoder running directly on raw chunks lacks enough bytes to decode that character.

The framing decoder retains bytes until the full payload frame arrives. Afterward `StringDecoder` receives the whole payload, so TCP chunk boundaries no longer interfere with per-frame decoding.

This assumes the protocol specifies that each frame contains valid text. If a protocol uses an unframed text stream and must preserve decoder state across chunks, use a stateful streaming decoder (e.g., a `CharsetDecoder` retained across chunks), rather than calling `new String` independently per `channelRead`.

## 6. Correctly Ordering a Bidirectional Pipeline

Example protocol:

~~~text
Inbound:
[4-byte big-endian payload length][UTF-8 bytes]

Outbound:
[4-byte big-endian payload length][UTF-8 bytes]
~~~

Pipeline:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

static void configureTextProtocol(
        ChannelPipeline pipeline,
        int maxPayloadBytes) {

    pipeline.addLast(
        "frameIn",
        new LengthFieldBasedFrameDecoder(
            maxPayloadBytes + 4, 0, 4, 0, 4
        )
    );

    pipeline.addLast(
        "textIn",
        new StringDecoder(StandardCharsets.UTF_8)
    );

    // Outbound goes from business toward head:
    // StringEncoder first, LengthFieldPrepender second.
    pipeline.addLast(
        "frameOut",
        new LengthFieldPrepender(4)
    );

    pipeline.addLast(
        "textOut",
        new StringEncoder(StandardCharsets.UTF_8)
    );
}
~~~

Handler registration order must be understood in **both directions**.

### 6.1. Inbound Flows From Head to Tail

~~~text
Socket
  → frameIn
  → textIn
  → business
~~~

- `frameIn` extracts frames from bytes.
- `textIn` converts each payload `ByteBuf` into a `String`.
- Business receives each String.

### 6.2. Outbound Flows From Tail Toward Head

~~~text
Business
  → textOut
  → frameOut
  → Socket
~~~

When the business handler calls `ctx.writeAndFlush("Xin chào")`, the outbound event travels backward up the pipeline:

1. `StringEncoder` encodes the String into a UTF-8 ByteBuf;
2. `LengthFieldPrepender` prepends a 4-byte length field based on payload byte count;
3. Transport writes the byte sequence.

Because outbound runs backward, `frameOut` is registered before `textOut` in the pipeline list. Swapping them makes the prepender see a `String` instead of a ByteBuf and fail to frame properly.

### 6.3. Scope of writeAndFlush From a Handler Context

`ctx.writeAndFlush(msg)` travels outbound from the current context toward head; only outbound handlers **preceding** that context are traversed. Therefore, encoders generally must be added ahead of the business handler. Calling `channel.writeAndFlush(msg)` starts from tail and takes a different path; design and test according to how the app actually writes.

## 7. StringEncoder Does Not Add Delimiters

In a line-based protocol, `StringEncoder` only encodes characters. It does not append `\n` or `\r\n`.

For example, the handler must explicitly supply the delimiter:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {
    String response = "ACK:" + request + "\r\n";
    ctx.writeAndFlush(response);
}
~~~

Inbound pipeline can use:

~~~java
pipeline.addLast(
    "lineFrame",
    new LineBasedFrameDecoder(4096)
);
pipeline.addLast(
    "stringIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
pipeline.addLast(
    "stringOut",
    new StringEncoder(StandardCharsets.UTF_8)
);
pipeline.addLast("business", new LineBusinessHandler());
~~~

`LineBasedFrameDecoder` accepts LF-terminated frames and strips delimiters by default; it also handles CRLF. Outbound must append delimiters matching the convention. If delimiters can appear in payloads, escape them or choose length-prefix/binary framing.

### 7.1. Never Mix Line Protocols and Length-Prefixing

A protocol must clearly specify one framing method. Never send length prefixes to a `LineBasedFrameDecoder`, or append newlines while assuming newlines are payload contents unless both peers share that convention.

## 8. Java Example: UTF-8 Length-Prefixed TCP Server

This example uses Netty 4.1.x and Java 11+. The server binds loopback `127.0.0.1:9000`, receives each UTF-8 frame as a String, and replies `"ACK:"` plus content. The same charset is used both inbound and outbound.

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

public final class Utf8TextServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 16 * 1024;

    private static final class TextHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            String response = "ACK:" + request;

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: controlled metrics/logs, never log payloads.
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
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4,
                                    0, 4, 0, 4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new TextHandler());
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

### 8.1. Flow of One Request

Suppose the client sends `"Tiếng Việt 🙂"`:

1. Client encodes the string into UTF-8 bytes.
2. Client adds a length header equal to the **UTF-8 byte count**, not `String.length()`.
3. TCP transfers bytes; the server may receive one or more chunks.
4. `LengthFieldBasedFrameDecoder` cumulates the full payload and strips the header.
5. `StringDecoder(UTF_8)` builds the String.
6. `TextHandler` creates the response String.
7. `StringEncoder(UTF_8)` builds UTF-8 bytes.
8. `LengthFieldPrepender(4)` prepends the byte-counted length.
9. Transport writes outbound bytes.

### 8.2. Protecting Size and the EventLoop

`MAX_PAYLOAD_BYTES` is the protocol's byte limit. A String with few characters can still take many bytes after UTF-8 encoding. Do not check only `request.length()` when validating outbound sizes; check encoded byte count or let the framing layer enforce limits after encoding.

`StringEncoder` performs encoding on the outbound pipeline. For huge strings or heavy payload preparation, cap sizes and avoid prolonged CPU/blocking work on the EventLoop. Never use `Thread.sleep` or synchronous Future waits inside handlers.

### 8.3. Client Charset Must Match Server Charset

A client encoding in UTF-8 while the server decodes in ISO-8859-1 can still produce a String without throwing exceptions, yet yield wrong contents. A charset mismatch does not always cause a transport error; it can be a **protocol semantic error**.

## 9. Strict Decoding When Invalid Byte Sequences Must Be Rejected

`StringDecoder` is convenient for ordinary text protocols. However, some protocols require a strict policy: invalid byte sequences must fail the frame rather than being replaced with replacement characters.

When you need to control `CodingErrorAction`, write a custom decoder using `CharsetDecoder`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.DecoderException;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class StrictUtf8Decoder
        extends MessageToMessageDecoder<ByteBuf> {

    // CharsetDecoder is stateful and not thread-safe.
    // Instantiate one handler per Channel; not @Sharable.
    private final java.nio.charset.CharsetDecoder decoder =
        StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf msg,
            List<Object> out) throws Exception {

        ByteBuffer nio = msg.nioBuffer(
            msg.readerIndex(), msg.readableBytes()
        );

        try {
            decoder.reset();
            String value = decoder.decode(nio).toString();
            out.add(value);
        } catch (CharacterCodingException malformed) {
            throw new DecoderException(
                "Invalid UTF-8 payload", malformed
            );
        }
        // MessageToMessageDecoder manages releasing input ByteBuf.
    }
}
~~~

This is a decoder example for a complete text frame. `ByteBuf.nioBuffer(index,length)` returns an NIO view over the data region; implementations may construct a view matching buffer layout. `CharsetDecoder` is reset per frame and must still never be shared concurrently across Channels.

### 9.1. When Is Strict Decoding Needed?

- Protocol mandates rejecting malformed text instead of substituting characters;
- Contents are used for signatures, canonicalization, or identifiers;
- Data could be exploited to bypass validation across systems;
- Consistent behavior across different languages/runtimes is needed.

Not every protocol needs a custom strict decoder. For ordinary internal protocols, `StringDecoder(StandardCharsets.UTF_8)` is usually simple and sufficient; document the malformed-input policy explicitly in the spec.

### 9.2. Charset Validation Does Not Replace Business Validation

Valid UTF-8 does not mean a valid string. The application still must validate length, format, control characters, schema, authorization, and domain rules. Never treat "successfully decoded to String" as the sole validation.

## 10. Length-Field Byte Order and Charset Are Two Separate Concerns

A frame may use:

~~~text
[4-byte length, big-endian][UTF-8 payload]
~~~

Two independent choices:

- **Byte order** defines how the numeric length in the header is encoded;
- **Charset** defines how characters in the payload are encoded.

`LengthFieldPrepender(4)` and matching defaults of `LengthFieldBasedFrameDecoder` typically use big-endian. UTF-8 charset says nothing about the header's byte order.

Example length=5 in big-endian:

~~~text
00 00 00 05
~~~

If a peer sends little-endian `05 00 00 00` while the server reads big-endian, length will be completely wrong. Never try changing charset to fix a header byte-order mismatch.

### 10.1. Length Must Count Encoded Bytes

An explicit manual example:

~~~java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);

ByteBuf frame = ctx.alloc().buffer(4 + payload.length);
frame.writeInt(payload.length);
frame.writeBytes(payload);

ctx.writeAndFlush(frame);
~~~

After `writeAndFlush(frame)`, the outbound pipeline owns `frame`; the caller must not release or modify it afterward. In pipelines using StringEncoder + LengthFieldPrepender, those handlers perform these steps for the application.

## 11. Testing StringEncoder and StringDecoder With EmbeddedChannel

`EmbeddedChannel` tests codecs without opening real sockets. Examples use JUnit 5 and Netty 4.1.x.

### 11.1. Unit Testing UTF-8 Encode/Decode Separately

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class StringCodecTest {
    @Test
    void encodesAndDecodesVietnameseAndSupplementaryCharacters() {
        String original = "Tiếng Việt 🙂";

        EmbeddedChannel encoder = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8)
        );

        EmbeddedChannel decoder = new EmbeddedChannel(
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(encoder.writeOutbound(original));

            ByteBuf encoded = encoder.readOutbound();
            byte[] bytes;
            try {
                bytes = new byte[encoded.readableBytes()];
                encoded.readBytes(bytes);
            } finally {
                encoded.release();
            }

            assertArrayEquals(
                original.getBytes(StandardCharsets.UTF_8), bytes
            );

            assertTrue(decoder.writeInbound(
                Unpooled.wrappedBuffer(bytes)
            ));

            assertEquals(original, decoder.readInbound());
            assertNull(decoder.readInbound());
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

The test verifies Unicode contents and exact UTF-8 wire bytes. `readOutbound()` gives the `ByteBuf` to the test, so the test releases it after copying bytes. `writeInbound()` transfers buffer ownership into the decoder pipeline.

### 11.2. Testing a Length-Prefixed Pipeline

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class Utf8LengthPrefixedCodecTest {
    @Test
    void roundTripsUtf8PayloadWithByteLengthHeader() {
        int maxPayload = 4096;
        EmbeddedChannel outbound = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        EmbeddedChannel inbound = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                maxPayload + 4, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();

        try {
            String expected = "Xin chào, Netty 🙂";
            byte[] payload = expected.getBytes(StandardCharsets.UTF_8);

            assertTrue(outbound.writeOutbound(expected));

            ByteBuf part;
            while ((part = outbound.readOutbound()) != null) {
                try {
                    wire.writeBytes(
                        part, part.readerIndex(), part.readableBytes()
                    );
                } finally {
                    part.release();
                }
            }

            assertEquals(payload.length, wire.getInt(0));

            // Hand framed bytes over to the inbound pipeline.
            assertTrue(inbound.writeInbound(wire));
            assertEquals(expected, inbound.readInbound());
            assertNull(inbound.readInbound());
        } finally {
            // wire was transferred into inbound pipeline; do not release again.
            outbound.finishAndReleaseAll();
            inbound.finishAndReleaseAll();
        }
    }
}
~~~

The test peeks the length header with `getInt(0)` without altering readerIndex, confirming it equals the UTF-8 byte count. Header length is computed from the encoded ByteBuf, not Java character count.

### 11.3. Testing Framing Before Decoder When a UTF-8 Sequence Is Split Across Chunks

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class Utf8FragmentedPayloadTest {
    @Test
    void waitsForCompleteFrameBeforeDecodingUtf8() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4096 + 4, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            byte[] payload =
                "🙂".getBytes(StandardCharsets.UTF_8);

            // Header length=4, only 2/4 bytes of UTF-8 sequence arrived.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {
                    0, 0, 0, 4, payload[0], payload[1]
                })
            ));
            assertNull(channel.readInbound());

            // Remaining two bytes complete the payload.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {payload[2], payload[3]}
                )
            ));

            assertEquals("🙂", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Crucial point: StringDecoder runs only after the framing decoder has **all payload bytes**. TCP can split between any two bytes of a UTF-8 character; cumulation retains the incomplete portion.

### 11.4. Testing That StringDecoder Does Not Split Two Messages

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class StringDecoderIsNotFramerTest {
    @Test
    void oneByteBufBecomesOneStringWithoutFraming() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "firstsecond", StandardCharsets.UTF_8
                )
            ));

            // Without a framing decoder, this stays one String.
            assertEquals("firstsecond", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test intentionally omits a frame decoder. It demonstrates that `StringDecoder` cannot infer message boundaries from text contents on its own.

## 12. Common Charset Mismatches and Unicode Bugs

| Symptom | Cause | Fix |
|---|---|---|
| Corrupted Vietnamese diacritics | Encoder/decoder use different charsets | Standardize UTF-8 at both ends |
| Works on dev machine, fails on server | Used JVM default charset | Use `StandardCharsets.UTF_8` explicitly |
| Length header too short | Used `String.length()` | Measure byte count after encoding |
| Emoji turns into question marks | Charset cannot represent character or substitution occurred | Use UTF-8 and inspect source data |
| Character corrupted when TCP splits chunks | Decoded each chunk before framing | Cumulate/frame before StringDecoder |
| Two messages merge into one String | Missing framing | Add length-prefix/delimiter/fixed-length |
| String contains weird header chars | StringDecoder placed before frame decoder | Fix pipeline order |
| Response missing newline | Assumed StringEncoder adds delimiters | Append delimiter in protocol encoder/handler |
| Visually identical text fails comparison | Different Unicode normalization forms | Define normalization in business layer |
| Malformed UTF-8 replaced by strange glyph | Non-strict decoder policy | Use CharsetDecoder with REPORT if protocol requires |

### 12.1. Replacement Characters Do Not Always Throw Exceptions

A text decoding API may apply replacement behavior for malformed input. Therefore, "decoding did not throw" does not prove the payload was valid UTF-8 per your protocol's rules. When strict validation is a security/business requirement, validate using a decoder with `CodingErrorAction.REPORT`.

### 12.2. Do Not Arbitrarily Normalize at the Transport Layer

Transport codecs should encode/decode per charset. Rules like trimming whitespace, lowercasing, Unicode NFC/NFKC, or normalizing identifiers belong to the protocol/application layer and must be specified explicitly. Silently altering strings inside StringEncoder/StringDecoder can break signatures, hashes, comparisons, or original data.

## 13. Performance, Memory, and EventLoop Safety

`StringEncoder` allocates bytes for outbound strings; `StringDecoder` allocates inbound Strings. This is convenient, yet not zero-copy. For large payloads or high message rates, consider:

- Capping max frame bytes and String sizes;
- Avoiding unnecessary extra copies;
- Never holding ByteBufs/retained slices long-term in queues;
- Offloading blocking/heavy work to a bounded executor;
- Keeping EventLoop callbacks short;
- Applying watermarks and throttling producers when Channel is not writable.

### 13.1. Do Not Compute Byte Length by Encoding Repeatedly

If you need length and then need to send those exact bytes, encode once and reuse that buffer to add the header, or place `LengthFieldPrepender` after `StringEncoder`. Avoid calling `text.getBytes(UTF_8)` repeatedly just to measure size and then encoding again unnecessarily.

### 13.2. Outbound Limits Matter Too

A multi-megabyte String can cause the encoder to allocate a huge ByteBuf. Max inbound frame limits do not automatically bound outbound Strings. Validate payloads by byte length or apply domain limits before writing; if the Channel is not writable, enforce bounded queues or reject/defer per protocol.

### 13.3. String Is Immutable, While ByteBuf Is Not Inherently Immutable

Once `StringEncoder` creates a ByteBuf and transfers ownership to the pipeline, the caller must not touch that buffer. At the business layer, Strings are immutable; passing a String to a worker holds no inbound reference-counted buffer. Still, queues of large Strings consume heap and must be bounded.

## 14. TLS and Codec Ordering

When TLS is enabled, `SslHandler` decrypts data before application framing runs. A typical pipeline:

~~~text
Inbound:
TCP → SslHandler → LengthFieldBasedFrameDecoder
    → StringDecoder(UTF-8) → Business

Outbound:
Business → StringEncoder(UTF-8) → LengthFieldPrepender
    → SslHandler → TCP
~~~

In the handler list, `SslHandler` is normally added near head, before framing/text codecs. Outbound traverses backward, so encoded and framed bytes flow through `SslHandler` for encryption.

TLS record boundaries are not application message boundaries. Even after a successful TLS handshake, length-prefixing or delimiters are still needed to split Strings. Process sensitive data only after the handshake and peer verification complete per application policy.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| StringEncoder adds length automatically | It encodes CharSequence into ByteBuf; needs separate framing encoder |
| StringDecoder splits TCP messages automatically | It decodes one ByteBuf into String; does not frame |
| String.length() is payload byte length | Counts UTF-16 code units |
| Every UTF-8 character is one byte | Unicode characters can take 1–4 bytes |
| Same charset name covers the whole protocol | Also need framing, byte order, malformed policy, normalization |
| Default charset is identical across machines | Never assume this |
| Decoding each TCP chunk independently is safe | Chunks can split mid-UTF-8 sequence |
| StringEncoder adds newlines | Delimiters must be added by protocol/handler |
| LengthFieldPrepender measures String.length | It operates on already-encoded outbound ByteBufs |
| One TLS record equals one String | TLS and application framing are separate layers |
| StringDecoder never releases input ByteBufs | Codec decoder manages inputs per MessageToMessageDecoder contract |
| Valid UTF-8 means valid content | Business validation is still required |

## 16. Practice Exercises

### Exercise 1 — Choose a Charset for a Protocol

Design a new text protocol. Pick a charset, document it in the wire format spec, and explain why JVM default charset must not be used. State how both sides confirm identical configuration.

### Exercise 2 — Compute Exact Length

For strings `"A"`, `"Tiếng Việt"`, and `"🙂"`, compare `String.length()`, `codePointCount`, and `getBytes(StandardCharsets.UTF_8).length`. Explain why length prefixes must count bytes.

### Exercise 3 — Fix a Broken Pipeline

Current pipeline:

~~~java
pipeline.addLast(new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast(new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4));
~~~

Explain why it is wrong and reorder it for inbound/outbound. Trace event flow through each handler.

### Exercise 4 — StringDecoder Is Not a Framer

A client sends `"one"` and `"two"` in two writes. The server receives `"onetwo"` in one String. Explain why that is valid over TCP and add length-prefix framing so the server receives two separate Strings.

### Exercise 5 — UTF-8 Split Across Chunks

A payload contains a four-byte UTF-8 emoji. TCP delivers header + first two bytes on read 1, and the remaining two bytes on read 2. Describe why the framing decoder must wait for the full payload before StringDecoder, and write an EmbeddedChannel test.

### Exercise 6 — Strict Malformed Input

Write a decoder using `CharsetDecoder` with `CodingErrorAction.REPORT`. Explain how to handle `CharacterCodingException`, why CharsetDecoder must not be shared across Channels concurrently, and when to close the connection.

### Exercise 7 — Line Protocol

Use `LineBasedFrameDecoder` and `StringDecoder` inbound. Write responses appending `\r\n` before `StringEncoder`. Explain what happens if a payload contains a newline and the protocol defines no escaping.

### Exercise 8 — LengthFieldPrepender

For `"Tiếng Việt 🙂"`, produce the UTF-8 payload and verify the length header equals the byte count. Write a test merging outbound ByteBufs from `EmbeddedChannel` and re-parsing header/payload.

### Exercise 9 — TLS Pipeline

Diagram the inbound/outbound pipeline with `SslHandler`, framing decoder, StringDecoder, StringEncoder, and LengthFieldPrepender. Explain why TLS records do not replace application framing.

### Exercise 10 — Bounded Processing

A client sends many long Strings while workers run slowly and the outbound Channel becomes non-writable. Design frame byte limits, bounded queues, timeouts, request rejection/deferral, and metrics without blocking the EventLoop.

## 17. Pre-Deployment Checklist

- [ ] Choose an explicit charset, preferring UTF-8 for new protocols.
- [ ] Configure the exact same charset in StringEncoder and StringDecoder.
- [ ] Never rely on `Charset.defaultCharset()` or charset-less overloads.
- [ ] Compute length by encoded byte count, not `String.length()`.
- [ ] Place framing decoder before StringDecoder on inbound.
- [ ] Place StringEncoder before LengthFieldPrepender on the outbound path.
- [ ] Remember StringEncoder does not add delimiters or length fields.
- [ ] Never use StringDecoder as a TCP message framer.
- [ ] Retain complete UTF-8 payloads before decoding; never decode raw TCP chunks arbitrarily.
- [ ] Define a malformed-input policy; use a strict CharsetDecoder when required.
- [ ] Keep charset, byte order, framing, and Unicode normalization distinct.
- [ ] Cap payload bytes both inbound and outbound.
- [ ] Understand StringEncoder/StringDecoder allocate new data and are not zero-copy.
- [ ] Never block the EventLoop; bound queues and apply backpressure.
- [ ] Test Unicode, multi-byte splits, frame concatenation, charset mismatches, and wire bytes with EmbeddedChannel.
- [ ] Add real TCP/TLS integration tests.

**Conclusion:** `StringEncoder` and `StringDecoder` solely convert between text and bytes per a charset; they do not establish TCP message boundaries. Choose an explicit charset—usually UTF-8—and configure both ends identically. For length-prefixed or delimiter-based protocols, **frame first then decode text** inbound; outbound, encode Strings into bytes before prepending headers. Always measure length in bytes, test multi-byte characters, and enforce resource bounds so text codecs run reliably in asynchronous Netty.
