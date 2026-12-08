# Compression, Serialization, and Codec Ordering

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we build asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; while practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. In the **Codecs and Framing** chapter, this lesson combines three concerns: **serialization**, **compression**, and **framing**.

An application turns a business object into bytes, compresses the bytes to shrink wire size, and frames them so the receiver knows where one message ends. All three steps must run **in the exact right order** in both directions. In Netty, inbound events move from the head of the pipeline toward the tail, whereas outbound writes flow in the opposite direction. Misordering codecs can cause decompressing an incomplete frame, deserializing still-compressed data, adding a length header at the wrong layer, or accidentally bypassing TLS.

This lesson uses an illustrative TCP protocol: **length-prefixed frame → gzip-compressed payload → serialized message**. The sender runs serialization, compression, then framing; the receiver reverses it. We build bounded codecs controlling expansion ratios, validating versions/payloads, and testing round-trips with `EmbeddedChannel`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish framing, serialization, and compression.
2. Explain inbound/outbound traversal in `ChannelPipeline` and why outbound codecs are registered in reverse order.
3. Use `LengthFieldBasedFrameDecoder` and `LengthFieldPrepender` for length-prefixed framing.
4. Serialize messages into bytes with version, request ID, and payload length.
5. Compress/decompress per frame with a GZIP codec enforcing decompressed size limits.
6. Detect oversized frames, invalid lengths, unsupported versions, and trailing garbage.
7. Distinguish independent per-message compression from continuous stream compression.
8. Position codecs accurately when `SslHandler` is present.
9. Manage `ByteBuf` ownership/reference counts across encoders and decoders.
10. Test codec ordering, partial TCP frames, malformed inputs, and round-trips using `EmbeddedChannel`.
11. Evaluate CPU, latency, memory, and bandwidth before enabling compression.

## 2. Three Separate Concerns: Framing, Serialization, Compression

These three concepts are often lumped together as "codecs", yet they answer different questions.

| Layer | Question | Examples |
|---|---|---|
| **Framing** | Where does a message start and end in the byte stream? | Length prefix, delimiter, fixed-length frame |
| **Serialization** | How are business objects/fields represented as bytes? | Protobuf, JSON, CBOR, custom binary |
| **Compression** | How can the same contents be represented in fewer bytes? | GZIP, zlib/DEFLATE, LZ4, Zstandard |

TCP provides a **byte stream**, not message boundaries. One `writeAndFlush()` on the client may arrive across multiple `channelRead()` calls, or multiple writes may coalesce into one read. Framing must therefore resolve boundaries before business logic handles messages.

Serialization needs an explicit schema: version, field types, lengths, encodings, and compatibility rules. Compression transforms bytes; the receiver must know the algorithm/wrapper and enforce resource limits when decompressing.

### Logical Processing Order

```text
Send path:
Object -> Serialization -> Compression -> Framing -> TLS -> TCP

Receive path:
TCP -> TLS -> Deframing -> Decompression -> Deserialization -> Object
```

In our illustrative protocol:

- Serialization produces a binary payload with version, request ID, and text.
- GZIP compresses the **entire serialized payload** of each individual message.
- The length prefix records the byte count of the **post-compression payload**.
- TLS (if enabled) encrypts the framed bytes.
- The receiver decrypts TLS, extracts frames, decompresses, and deserializes.

**The length prefix in this lesson is the compressed payload length**, not the pre-compression text length. That is part of the protocol contract; both sides must agree.

## 3. Two Directions in Netty's ChannelPipeline

Handlers are arranged from head to tail. Inbound events travel from head to tail; outbound operations travel backward toward head, starting from the write call site.

```mermaid
flowchart LR
    H["Head / transport"] --> S["SslHandler"] --> FD["Frame Decoder"] --> FE["Frame Encoder"] --> GD["GZIP Decoder"] --> GE["GZIP Encoder"] --> SD["Serializer Decoder"] --> SE["Serializer Encoder"] --> B["Business Handler"] --> T["Tail"]
    H -. "Inbound: left -> right" .-> B
    B -. "Outbound: right -> left" .-> H
```

Outbound business message:

1. `ChatMessageEncoder` turns the object into a ByteBuf.
2. `GzipFrameEncoder` compresses the serialized bytes.
3. `LengthFieldPrepender` prepends a length prefix for the compressed bytes.
4. `SslHandler` encrypts if TLS is enabled.
5. Transport writes to the socket.

Inbound:

1. `SslHandler` decrypts TLS records.
2. `LengthFieldBasedFrameDecoder` waits for a complete frame and strips the length header.
3. `GzipFrameDecoder` decompresses the compressed frame.
4. `ChatMessageDecoder` converts serialized bytes into an object.
5. Business handler processes the object.

A pipeline can be assembled in order:

```java
pipeline.addLast("ssl", sslHandler);
pipeline.addLast("frameDecoder", frameDecoder);
pipeline.addLast("frameEncoder", frameEncoder);
pipeline.addLast("gzipDecoder", gzipDecoder);
pipeline.addLast("gzipEncoder", gzipEncoder);
pipeline.addLast("messageDecoder", messageDecoder);
pipeline.addLast("messageEncoder", messageEncoder);
pipeline.addLast("business", businessHandler);
```

Inbound-only handlers are skipped during outbound traversal, and outbound-only handlers are skipped during inbound traversal. Therefore, **never order a pipeline solely by encoder/decoder names**; diagram both directions and check the data type at every handoff.

## 4. Example Protocol: Version + Request ID + Text

Serialized payload prior to compression:

```text
+---------+----------------+------------------+----------------+
| version | requestId      | textLength       | UTF-8 text     |
| 1 byte  | 8 bytes        | 4 bytes          | N bytes        |
+---------+----------------+------------------+----------------+

Then:
GZIP(serialized payload)

On TCP:
+----------------------+------------------------------+
| compressedLength     | GZIP(serialized payload)     |
| 4-byte big-endian    | compressedLength bytes       |
+----------------------+------------------------------+
```

| Field | Size | Rule |
|---|---:|---|
| `version` | 1 byte | Current example is 1; other versions should be rejected or handled per schema |
| `requestId` | 8 bytes | Request/response correlation, not authentication |
| `textLength` | 4 bytes | UTF-8 byte count, not Java character count |
| `text` | Variable | Bounded size and encoding validated |
| `compressedLength` | Outermost 4 bytes | Wire length of the GZIP payload |

Integers in this example use the default big-endian order of `writeInt/readInt` and `writeLong/readLong`. If a protocol selects little-endian, both sides must use matching APIs and conventions.

## 5. Length-Field Framing Before Decompression

TCP can split frames into arbitrary parts. The decoder must cumulate bytes until both length header and body have arrived.

```java
new LengthFieldBasedFrameDecoder(
    1_048_576, // maxFrameLength, including length header
    0,         // lengthFieldOffset
    4,         // lengthFieldLength
    0,         // lengthAdjustment
    4          // initialBytesToStrip
);

new LengthFieldPrepender(4);
```

Parameters:

- `maxFrameLength`: maximum total frame length, **including the 4-byte header**.
- `lengthFieldOffset=0`: length field starts at byte 0.
- `lengthFieldLength=4`: 4-byte field holding payload length.
- `lengthAdjustment=0`: length value equals payload byte count.
- `initialBytesToStrip=4`: strips header before passing compressed payload to the next decoder.
- `LengthFieldPrepender(4)` prepends a 4-byte length to each outbound message it receives.

**Framing must occur before decompression on inbound.** Feeding compressed bytes into a decompressor before confirming a complete compressed frame can break message boundaries or corrupt state in a per-message protocol.

Frame length is untrusted data. Enforce max frame limits, read/idle timeouts for partial frames, connection/cumulation quotas, and Channel closure policies on protocol violations. Never allocate straight from a peer-supplied length before validating.

## 6. Serialization: Explicit Format and Versioning

Serialization converts business messages into bytes. Treat the format as a **long-lived wire contract**, not an internal implementation detail of a Java class.

| Format | Pros | Watch Out For |
|---|---|---|
| Custom binary | Compact, exact control | Manual versioning, lengths, compatibility, and validation |
| Protocol Buffers | Explicit schema, evolution support | Managing field numbers and compatibility |
| JSON | Easy debugging, broad compatibility | Verbose; must validate numbers/types |
| CBOR/MessagePack | Binary representation, rich types | Align schemas and parser bounds |
| Java native serialization | Built into Java | Never use for data from untrusted peers |

**Never use Java native serialization as a protocol for untrusted clients.** Deserialization can trigger arbitrary class logic and gadget attacks. If maintaining legacy protocols, enforce strict type allowlists/filters, size limits, and security reviews. Prefer explicit schemas with bounded parsers.

Schemas should specify version, field widths, byte order, null/empty semantics, optional fields, encodings, and trailing-byte handling. Never treat request IDs as authentication proof. UTF-8 byte length differs from Unicode character count.

## 7. Serializer/Deserializer for ChatMessage

Define an immutable object:

```java
import java.util.Objects;

public final class ChatMessage {
    private final long requestId;
    private final String text;

    public ChatMessage(long requestId, String text) {
        this.requestId = requestId;
        this.text = Objects.requireNonNull(text, "text");
    }

    public long requestId() {
        return requestId;
    }

    public String text() {
        return text;
    }
}
```

The serializer writes version, request ID, text length, and UTF-8 bytes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.nio.charset.StandardCharsets;

public final class ChatMessageEncoder
        extends MessageToByteEncoder<ChatMessage> {

    static final int VERSION = 1;
    static final int MAX_TEXT_BYTES = 512 * 1024;

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ChatMessage message,
                          ByteBuf out) {
        byte[] text = message.text().getBytes(StandardCharsets.UTF_8);

        if (text.length > MAX_TEXT_BYTES) {
            throw new TooLongFrameException("Text field too large");
        }

        out.writeByte(VERSION);
        out.writeLong(message.requestId());
        out.writeInt(text.length);
        out.writeBytes(text);
    }
}
```

`MessageToByteEncoder` manages input messages if they are accepted `ReferenceCounted` objects. `ChatMessage` here is a plain object. Netty supplies ByteBuf `out`; never release it manually.

The deserializer checks version and length:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class ChatMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int HEADER_BYTES =
        1 + Long.BYTES + Integer.BYTES;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            throw new CorruptedFrameException(
                "Serialized message header is incomplete"
            );
        }

        int version = in.readUnsignedByte();
        if (version != ChatMessageEncoder.VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version
            );
        }

        long requestId = in.readLong();
        int textLength = in.readInt();

        if (textLength < 0 ||
                textLength > ChatMessageEncoder.MAX_TEXT_BYTES ||
                in.readableBytes() != textLength) {
            throw new CorruptedFrameException(
                "Invalid text length: " + textLength
            );
        }

        String text = in.toString(
            in.readerIndex(), textLength, StandardCharsets.UTF_8
        );
        in.skipBytes(textLength);

        out.add(new ChatMessage(requestId, text));
    }
}
```

In this lesson's pipeline, `LengthFieldBasedFrameDecoder` already guarantees a complete frame; `ChatMessageDecoder` validates the serialized payload layout. If the protocol must reject malformed UTF-8 instead of substituting replacement characters, use `CharsetDecoder` with `CodingErrorAction.REPORT`.

**Never read a length and allocate an array before validating bounds.** Network lengths are untrusted input. The example creates the String only after confirming remaining bytes match the field length.

## 8. Independent Per-Frame Compression

This lesson uses **per-frame compression**: each serialized message is compressed into its own standalone GZIP member, and then prefixed with length. On receive, the frame decoder isolates one compressed message and the GZIP decoder decompresses that single message.

```text
Outbound:
ChatMessage
 -> ChatMessageEncoder
 -> serialized ByteBuf
 -> GzipFrameEncoder
 -> compressed ByteBuf (one GZIP member)
 -> LengthFieldPrepender
 -> TCP

Inbound:
TCP
 -> LengthFieldBasedFrameDecoder
 -> compressed ByteBuf of one frame
 -> GzipFrameDecoder
 -> serialized ByteBuf
 -> ChatMessageDecoder
 -> ChatMessage
```

Benefits:

- Each message has independent boundaries; the decoder keeps no compression context across requests.
- Compressed length, decompressed length, and expansion ratios can be bounded per message.
- Easy to unit-test per frame.
- A bad frame can be rejected per policy without corrupting compression state for other frames.

Costs:

- Every message pays GZIP header/footer and stream initialization overhead.
- For tiny messages, compressed payloads can exceed original sizes.
- Compression consumes CPU and may add latency.
- Cannot share dictionary/state across multiple messages.

### Per-Message vs. Stream Compression

`JdkZlibEncoder`/`JdkZlibDecoder` and Netty compression codecs can maintain stream-level state depending on configuration/usage. Never drop in a stream compressor assuming it creates an independent compressed member per frame.

The protocol must choose one of these models:

- **Independent per-frame:** each frame decompresses standalone, context resets per frame.
- **Continuous stream:** a stateful compression stream spanning chunks/messages; must manage flushing, closing, truncation, and ordering.
- **Message-level compression:** application compresses payloads independently and sends ByteBufs.

Sender and receiver must agree on the exact same mode. If the sender resets context per message while the receiver keeps stream context, decoding fails or stalls.

## 9. Compression Bombs and Decompression Limits

A small compressed frame can expand into massive data:

```text
Compressed input:      8 KiB
Decompressed output:   hundreds of MiB
Wire frame:            still only 8 KiB + length header
```

A safe decoder must:

1. Cap compressed frame size before decompressing.
2. Cap absolute decompressed bytes per message.
3. Optionally cap expansion ratio to reject anomalous data.
4. Enforce deadlines/CPU budgets or quotas per connection and server-wide.
5. Never call `readAllBytes()` or `transferTo()` into unbounded memory for peer inputs.
6. Handle truncated gzip, bad CRC/footers, and trailing bytes per protocol.
7. Apply a Channel-closure policy on invalid payloads.

**Expansion ratio does not replace a hard cap.** A 1000:1 ratio can still yield 1 GiB if compressed input is large enough; always enforce an absolute cap matching your memory budget. Too low a ratio can reject valid highly compressible data, so tune per use case.

## 10. Per-Frame GZIP Codecs

We implement an encoder taking a serialized `ByteBuf` and emitting a compressed `ByteBuf`. The decoder receives **an already-framed chunk**, decompresses it, and emits a serialized `ByteBuf`.

### GzipFrameEncoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.zip.GZIPOutputStream;

public final class GzipFrameEncoder
        extends MessageToMessageEncoder<ByteBuf> {

    static final int MAX_WIRE_FRAME_LENGTH = 1_048_576;
    static final int MAX_COMPRESSED_PAYLOAD =
        MAX_WIRE_FRAME_LENGTH - Integer.BYTES;

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ByteBuf msg,
                          List<Object> out) throws IOException {
        byte[] plain = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), plain);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(bytes)) {
            gzip.write(plain);
        }

        byte[] compressed = bytes.toByteArray();
        if (compressed.length > MAX_COMPRESSED_PAYLOAD) {
            throw new TooLongFrameException(
                "Compressed payload exceeds wire frame limit"
            );
        }

        ByteBuf result = ctx.alloc().buffer(compressed.length);
        boolean transferred = false;
        try {
            result.writeBytes(compressed);
            out.add(result);
            transferred = true;
        } finally {
            if (!transferred) {
                result.release();
            }
        }
    }
}
```

The encoder copies the readable region into an array to keep the JDK GZIP API example simple, without altering the input's reader index. For high throughput, benchmark direct stream/ByteBuf integration to reduce copies. `MessageToMessageEncoder` auto-releases accepted input ByteBufs after encoding; the output transfers to the pipeline.

### GzipFrameDecoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.zip.GZIPInputStream;

public final class GzipFrameDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int MAX_DECOMPRESSED_BYTES = 1_048_576;
    private static final long MAX_EXPANSION_RATIO = 1_000L;
    private static final long RATIO_SLACK = 4_096L;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf msg,
                          List<Object> out) throws Exception {
        byte[] compressed = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), compressed);

        long ratioLimit =
            compressed.length * MAX_EXPANSION_RATIO + RATIO_SLACK;
        long maxAllowed = Math.min(
            MAX_DECOMPRESSED_BYTES, ratioLimit
        );

        byte[] plain;
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(compressed));
             ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {

            byte[] chunk = new byte[8192];
            long total = 0;
            int n;

            while ((n = gzip.read(chunk)) != -1) {
                total += n;
                if (total > maxAllowed) {
                    throw new IOException(
                        "Decompressed frame exceeds configured limit"
                    );
                }
                bytes.write(chunk, 0, n);
            }

            plain = bytes.toByteArray();
        } catch (IOException invalid) {
            throw new DecoderException(
                "Invalid or oversized GZIP frame", invalid
            );
        }

        ByteBuf result = ctx.alloc().buffer(plain.length);
        boolean transferred = false;
        try {
            result.writeBytes(plain);
            out.add(result);
            transferred = true;
        } finally {
            if (!transferred) {
                result.release();
            }
        }
    }
}
```

The decoder enforces a 1 MiB hard cap and 1000:1 expansion ratio plus 4 KiB slack. Numbers are **demo policies**, to be tuned per schema, payloads, and memory budget. `GZIPInputStream` checks gzip format/CRC while reading; if the protocol forbids trailing data or accepts only a single member, enforce stricter checks per parser and JDK version. Copying through byte arrays adds overhead; benchmarks will show when lower-copy streaming implementations are warranted.

## 11. Assembling the Pipeline in Proper Order

We combine the codecs above in an installer helper:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;

static final int MAX_WIRE_FRAME_LENGTH = 1_048_576;

static void installCodecs(SocketChannel ch,
                          SslContext sslContext,
                          ChannelHandler businessHandler) {
    if (sslContext != null) {
        ch.pipeline().addLast(
            "ssl", sslContext.newHandler(ch.alloc())
        );
    }

    ch.pipeline()
        .addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_WIRE_FRAME_LENGTH, 0, 4, 0, 4
            ))
        .addLast("frameEncoder", new LengthFieldPrepender(4))
        .addLast("gzipDecoder", new GzipFrameDecoder())
        .addLast("gzipEncoder", new GzipFrameEncoder())
        .addLast("messageDecoder", new ChatMessageDecoder())
        .addLast("messageEncoder", new ChatMessageEncoder())
        .addLast("business", businessHandler);
}
```

`sslContext` may be null in a plain TCP demo. With TLS, pass an `SslContext` configured with appropriate trust/certificates; each Channel creates a dedicated `SslHandler` via `newHandler(ch.alloc())`.

### Checking Inbound Order

| Step | Handler | Input | Output |
|---:|---|---|---|
| 1 | `SslHandler` | TLS records | Plaintext bytes |
| 2 | `LengthFieldBasedFrameDecoder` | TCP byte stream | One compressed frame |
| 3 | `GzipFrameDecoder` | GZIP member | Serialized payload |
| 4 | `ChatMessageDecoder` | Serialized payload | `ChatMessage` |
| 5 | Business handler | `ChatMessage` | Business result |

### Checking Outbound Order

Outbound flows backward from business:

| Step | Handler | Input | Output |
|---:|---|---|---|
| 1 | `ChatMessageEncoder` | `ChatMessage` | Serialized ByteBuf |
| 2 | `GzipFrameEncoder` | Serialized ByteBuf | Compressed ByteBuf |
| 3 | `LengthFieldPrepender` | Compressed ByteBuf | Length-prefixed frame |
| 4 | `SslHandler` | Plaintext frame | TLS records |
| 5 | Transport | TLS/plain bytes | Socket |

**Every encoder must accept the exact data type produced by the preceding outbound step.** For example, `GzipFrameEncoder` accepts a ByteBuf, so on outbound it follows `ChatMessageEncoder`. `LengthFieldPrepender` also accepts a ByteBuf, so it follows compression on the outbound traversal.

## 12. Why Wrong Codec Order Causes Failures

Common pitfalls:

### Decompressing Before Framing

If the inbound pipeline places `GzipFrameDecoder` ahead of `LengthFieldBasedFrameDecoder`, the GZIP decoder may receive an incomplete compressed stream or bytes spanning multiple concatenated messages. That violates the **one GZIP member per frame** contract.

### Deserializing Before Decompressing

`ChatMessageDecoder` reads the version byte at the start of the serialized payload. If input is still GZIP bytes, the leading byte is the gzip header rather than protocol version; the parser throws unsupported version or malformed data errors.

### Prepending Length Before Compression

If outbound traversal goes serializer → frame encoder → compressor, the length field describes the **pre-compression** size while the body gets compressed afterward. The receiver waits for the wrong byte count or slices frames off-boundary.

### Misplacing TLS

If outbound payloads hit the socket before `SslHandler` encrypts them, plaintext leaks onto the wire. In the pipeline above, outbound runs backward so `SslHandler` must sit **closer to head/transport than application encoders**; inbound TLS decryption runs before the frame decoder.

### Reusing Stateful Handler Instances Improperly

Stateful decoders (cumulation, compression context, parser state) generally require separate instances per Channel unless explicitly designed as sharable/stateless. Never attach a `ByteToMessageDecoder` or handler holding mutable state to multiple Channels. When using `@Sharable`, ensure all state is safe to share.

## 13. Per-Frame vs. Stream-Level Compression: Choosing the Contract

Per-frame GZIP in this lesson is an easy-to-follow way to combine compression with framing, though not the only option.

| Criterion | Per-frame GZIP | Continuous compression stream |
|---|---|---|
| Compression context | Reset every message | Maintained across chunks |
| Independent single-frame decode | Yes | Usually no |
| Random access / retryability | Better since frames are independent | More complex |
| Header/footer overhead | Every frame | Fewer times |
| Cross-message dictionary reuse | No | Possible |
| Recovery after corruption | Can be scoped to frame per protocol | Can desync until stream reset |
| Best for | Framed RPC/message protocols | Long streams, file streaming, continuous connections |

When using `JdkZlibEncoder`/`JdkZlibDecoder` or stateful compression codecs, specify clearly:

- When the compression stream begins.
- Whether each write flushes.
- Where the stream terminates.
- What happens when the Channel closes mid-stream.
- Whether one frame maps to one compression member.
- How multiplexed requests on one connection avoid mixing state.
- Whether mid-stream resume/replay is possible or requires restarting.

Never use "GZIP frame" and "TCP frame" interchangeably. TCP frames here are protocol frames defined by the length prefix; GZIP members are compression units. They nest, yet remain two distinct layers.

## 14. Does Enabling Compression Always Reduce Traffic?

No. For tiny messages or incompressible data (JPEG images, compressed video, ZIP archives, encrypted blobs), GZIP can increase size due to headers, footers, and metadata.

Compression also spends CPU, allocates intermediate arrays/ByteBufs, and adds processing time. A CPU-bound server can end up serving fewer requests after turning compression on, even if wire bytes drop.

| Data Kind | Compression Usually Helpful? | Notes |
|---|---|---|
| JSON / text / logs | Usually yes | High character repetition and field names |
| Protobuf / binary messages | Depends | Serialization is already compact |
| JPEG/PNG images, video codecs | Usually little | Already compressed |
| ZIP/GZIP archives | Usually little | Recompressing can increase bytes |
| TLS ciphertext | Never compress after encrypting | Content is already encrypted |
| Tiny payloads (dozens of bytes) | Usually not worth it | GZIP header can exceed payload |
| Large payloads with repeating patterns | Often substantial | Measure CPU and expansion ratio |

A practical policy may compress only payloads above a byte threshold, based on content type or negotiated capability. When skipping compression for small messages, the protocol needs an explicit header flag/metadata indicating compressed vs. raw; never force the receiver to guess from leading bytes.

### Never Compress Secrets Alongside Attacker-Controlled Data Arbitrarily

In certain security protocols, compression leaks length-based side channels when secrets share a compression context with attacker-controlled input. Evaluate CRIME/BREACH-style risks per protocol, particularly for HTTPS and secret-bearing traffic. Per-message isolation, avoiding mixing secrets with untrusted input, and disabling compression on sensitive flows can mitigate this.

## 15. Serialization and Compression Shift Size Limits

Limits at different layers are not identical:

```text
MAX_TEXT_BYTES              limits text field after decoding
MAX_DECOMPRESSED_BYTES      limits serialized payload after decompression
MAX_COMPRESSED_PAYLOAD      limits GZIP bytes before framing
MAX_WIRE_FRAME_LENGTH       limits compressed payload + length header
MAX_PENDING_BYTES           limits outbound application bytes queued
```

Setting `MAX_WIRE_FRAME_LENGTH` too high lets attackers pin memory with huge frames. Capping only wire size while omitting `MAX_DECOMPRESSED_BYTES` leaves you open to compression bombs. Capping per-frame size without capping frames/connections leaves total memory unbounded.

Enforce bounds across:

- Each field.
- Each serialized message.
- Each compressed frame.
- Total pending bytes per connection.
- Total pending bytes across the server/tenant.
- In-flight messages and concurrent decompression tasks.
- Time allowed to complete a frame.

## 16. TLS: Place SslHandler Before Framing on Inbound

With TLS, `SslHandler` receives encrypted bytes from the socket and emits plaintext inbound; outbound accepts plaintext and emits TLS records. Hence section 11's pipeline places `SslHandler` closer to transport than application codecs.

```text
Inbound:
socket -> SslHandler(decrypt) -> frame decoder
       -> gzip decoder -> serializer decoder -> business

Outbound:
business -> serializer encoder -> gzip encoder
         -> frame encoder -> SslHandler(encrypt) -> socket
```

Never place compression after `SslHandler` outbound, as payload is already TLS ciphertext there. Never bypass `SslHandler` to achieve sendfile/zero-copy. When TLS is enabled, compression runs on plaintext **before encryption**.

### Handshake Must Complete Before Sending Business Traffic

`channelActive` does not mean the TLS handshake has finished. When required, monitor `SslHandler.handshakeFuture()` or handshake events, permitting business traffic only after handshake and certificate verification succeed.

Illustrative example:

```java
SslHandler ssl = sslContext.newHandler(ctx.alloc());

ssl.handshakeFuture().addListener(handshake -> {
    if (handshake.isSuccess()) {
        enableApplicationTraffic(ctx);
    } else {
        ctx.close();
    }
});
```

`sslContext` must be properly configured; `enableApplicationTraffic` is an application function. Never call `sync()` waiting for the handshake on the EventLoop. Configure appropriate handshake timeouts, trust chains, and hostname verification.

## 17. Reference Counting Across Encoders and Decoders

The ByteBuf codecs in this lesson rely on Netty base classes to manage ownership:

- `MessageToByteEncoder` accepts an object and writes into a Netty-supplied ByteBuf.
- `MessageToMessageEncoder<ByteBuf>` accepts a ByteBuf, creates outputs, and releases accepted inputs per base-class contract.
- `MessageToMessageDecoder<ByteBuf>` processes inputs and auto-releases inputs after decoding.
- Outputs added to `out.add(...)` transfer ownership to the pipeline.

Therefore, do not add `msg.release()` at the end of `GzipFrameEncoder` or `GzipFrameDecoder` when the base class already manages input lifecycle. For newly allocated outputs, if an exception occurs before `out.add`, release the output on the failure path; the examples used a `transferred` flag.

### Business Handlers Retaining ByteBuf Beyond the Callback

If a business handler is `SimpleChannelInboundHandler<ByteBuf>`, input auto-releases after the callback by default. To retain it for an async worker, copy or retain before the callback finishes; the new task becomes responsible for releasing the extra reference.

In this lesson's protocol, the business handler receives `ChatMessage` (a plain object), holding no ByteBuf from the codecs. That is one advantage of separating serialization from business logic.

### Never Share Mutable ByteBufs Across Multiple Channels

Valid reference counts do not make a ByteBuf thread-safe. Avoid letting worker pools and EventLoops mutate reader/writer indices or backing bytes simultaneously. If offloading decompression/serialization, use a bounded executor, snapshots/copies, or explicit ownership handoff, then dispatch results back to the EventLoop via callback.

## 18. Business Handler and TCP Echo

A simple business handler echoing messages with the same request ID:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ChatEchoHandler
        extends SimpleChannelInboundHandler<ChatMessage> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ChatMessage message) {
        ChatMessage reply = new ChatMessage(
            message.requestId(),
            "echo: " + message.text()
        );

        // Outbound flows backward through pipeline:
        // serializer -> gzip -> length prefix -> TLS (if enabled).
        ctx.writeAndFlush(reply);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        System.err.println("Protocol/handler error: " + cause);
        ctx.close();
    }
}
```

Because `ChatMessage` is not reference-counted, no retain/release is needed on the object. Intermediate ByteBufs produced/consumed by codecs are managed by base classes per contract.

## 19. TCP Integration Demo With Compression + Serialization Pipeline

The demo below uses plain loopback TCP to demonstrate the full codec ordering. It starts an echo server and a client sending one message; the server returns another `ChatMessage`, and the client checks request ID and text.

`ChatMessage`, `ChatMessageEncoder`, `ChatMessageDecoder`, `GzipFrameEncoder`, `GzipFrameDecoder`, and `installCodecs` are the components from previous sections. Place them in the same package or separate public class files per Java rules.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.concurrent.Future;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class CompressionSerializationTcpDemo {
    private CompressionSerializationTcpDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        CountDownLatch replyReceived = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installCodecs(ch, null, new ChatEchoHandler());
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // Wait only on main.
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installCodecs(ch, null,
                            new SimpleChannelInboundHandler<ChatMessage>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ChatMessage reply) {
                                    if (reply.requestId() != 7L ||
                                            !"echo: hello netty".equals(
                                                reply.text())) {
                                        failure.compareAndSet(null,
                                            new IllegalStateException(
                                                "Unexpected reply"
                                            ));
                                    }
                                    replyReceived.countDown();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    failure.compareAndSet(null, cause);
                                    replyReceived.countDown();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            client.writeAndFlush(
                new ChatMessage(7L, "hello netty")
            );

            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Echo timed out");
            }

            if (failure.get() != null) {
                throw new IllegalStateException(
                    "Echo failed", failure.get()
                );
            }

            System.out.println("Compression/serialization round-trip OK");
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            clients.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

In the example, `installCodecs(ch,null,...)` skips adding `SslHandler` so it runs plain TCP. When enabling TLS, pass properly configured server/client `SslContext`s and wait for handshake completion before sending messages.

**`sync()` and `CountDownLatch.await` run only in `main`.** Never move them into `channelRead0` or EventLoop listeners.

## 20. EmbeddedChannel: Testing Round-Trips and Partial TCP Frames

`EmbeddedChannel` tests pipelines in memory, making it ideal for verifying codec ordering and ownership. It does not fully simulate TCP sockets, TLS handshakes, OS packetization, or real network performance.

We split the two halves of the pipeline to test:

- Outbound: `ChatMessageEncoder → GzipFrameEncoder → LengthFieldPrepender`.
- Inbound: `LengthFieldBasedFrameDecoder → GzipFrameDecoder → ChatMessageDecoder`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.Arrays;

public final class CodecRoundTripCheck {
    private CodecRoundTripCheck() {}

    public static void main(String[] args) {
        EmbeddedChannel outbound = new EmbeddedChannel(
            new ChatMessageEncoder(),
            new GzipFrameEncoder(),
            new LengthFieldPrepender(4)
        );

        EmbeddedChannel inbound = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                GzipFrameEncoder.MAX_WIRE_FRAME_LENGTH,
                0, 4, 0, 4
            ),
            new GzipFrameDecoder(),
            new ChatMessageDecoder()
        );

        try {
            ChatMessage original =
                new ChatMessage(99L, "embedded channel says hello");

            outbound.writeOutbound(original);

            ByteBuf wire = outbound.readOutbound();
            if (wire == null) {
                throw new AssertionError("No outbound frame");
            }

            byte[] bytes = new byte[wire.readableBytes()];
            wire.getBytes(wire.readerIndex(), bytes);
            wire.release(); // Test took ownership from readOutbound().

            // Split frame into two reads to simulate TCP fragmentation.
            int split = Math.max(1, bytes.length / 2);
            ByteBuf first = Unpooled.wrappedBuffer(
                Arrays.copyOfRange(bytes, 0, split)
            );
            ByteBuf second = Unpooled.wrappedBuffer(
                Arrays.copyOfRange(bytes, split, bytes.length)
            );

            inbound.writeInbound(first);
            if (inbound.readInbound() != null) {
                throw new AssertionError(
                    "Decoder emitted a partial frame"
                );
            }

            inbound.writeInbound(second);

            ChatMessage decoded = inbound.readInbound();
            if (decoded == null ||
                    decoded.requestId() != original.requestId() ||
                    !decoded.text().equals(original.text())) {
                throw new AssertionError("Round-trip mismatch");
            }

            if (inbound.readInbound() != null) {
                throw new AssertionError("Unexpected extra message");
            }

            System.out.println("EmbeddedChannel round-trip OK");
        } finally {
            outbound.finishAndReleaseAll();
            inbound.finishAndReleaseAll();
        }
    }
}
```

Ownership in the test:

- `outbound.writeOutbound` hands the object to the outbound pipeline.
- `outbound.readOutbound()` returns the ByteBuf to the test; the test copies bytes and releases it.
- `inbound.writeInbound(first/second)` transfers ownership of both ByteBufs to the inbound pipeline.
- Decoder cumulation holds the incomplete first portion; only once the rest arrives does it emit `ChatMessage`.
- `ChatMessage` is not reference-counted; intermediate ByteBufs are managed by codec base classes.
- `finishAndReleaseAll()` cleans up messages remaining in queues; it does not replace releasing messages retrieved by the test.

### Error Tests to Add

1. Send a length prefix larger than `MAX_WIRE_FRAME_LENGTH` and verify the frame decoder rejects it.
2. Send a compressed frame that is not valid GZIP.
3. Send a GZIP payload decompressing beyond `MAX_DECOMPRESSED_BYTES`.
4. Send a payload with an unsupported version.
5. Send negative text length, oversized text length, or length not matching remaining bytes.
6. Send a frame with trailing bytes outside the schema.
7. Send multiple consecutive frames in a single ByteBuf.
8. Close the Channel mid-frame; verify cumulation is cleaned up.
9. Verify exception handler closes connection per policy.
10. Verify no ByteBuf leaks when encoders/decoders throw exceptions.

## 21. Error Formatting and Handling Strategy

When input is invalid, never arbitrarily try to "repair" a frame. Identify which layer owns the error:

| Layer | Error Examples | Appropriate Reaction |
|---|---|---|
| Transport/TLS | Handshake failure, socket reset | Close Channel, log filtered cause |
| Framing | Negative/oversized length, incomplete frame past timeout | Reject/close per protocol |
| Compression | Bad GZIP header/CRC, output exceeds cap | Reject message and usually close connection |
| Serialization | Unknown version, bad field length, bad encoding | Protocol error, never dispatch to business |
| Business | Invalid request ID, unauthorized access | Return business error or reject |
| Resource policy | Too many pending messages, CPU quota exhausted | Backpressure, rate limit, or close |

If a decoder throws an exception, Netty propagates it through the pipeline. Business handlers should implement `exceptionCaught` properly; never swallow parser exceptions and continue reading a desynchronized stream.

### Should a Connection Continue After a Bad Frame?

Depends on the protocol. If framing length was corrupted, the decoder may not know where the next message starts; continuing risks desynchronization. If gzip/serialization fails inside an already-framed message, a protocol can specify rejecting that frame and continuing, provided the parser consumed the exact frame and state remains clean. For the simple protocol in this lesson, **closing the connection on malformed frames** is the easiest policy to reason about.

## 22. Backpressure and CPU Budgets for Compression

Compression can become a CPU bottleneck. If the EventLoop compresses/decompresses huge payloads, one handler can monopolize the thread and slow down every Channel on that EventLoop.

Mitigations:

- Cap compressed and decompressed frame sizes.
- Cap pending messages and total queued bytes.
- Compress only messages large/compressible enough to benefit.
- Choose codecs/compression levels matching CPU vs. bandwidth targets.
- Measure p95/p99 latency and EventLoop lag.
- Offload CPU-heavy transforms to a bounded executor when needed, returning results to the owner executor.
- Never use unbounded worker queues; task rejection/cancellation must release retained ByteBufs.
- Use `channel.isWritable()`, `channelWritabilityChanged`, and `WRITE_BUFFER_WATER_MARK` to throttle outbound.

**Never call `sync()`/`await()` on the EventLoop waiting for workers.** Async handoff needs clear ownership and timeout/cancellation policies. Proper reference counts do not cap memory if queues hold too many valid buffers.

## 23. Compression, TLS, and Protocol Security

Compression is not encryption. Decompressed content is still plaintext; to protect data on the wire, use TLS with proper certificates, trust stores, and hostname verification.

Principles:

1. TLS sits outside framing/compression logically: outbound compresses/frames then encrypts; inbound decrypts then deframes/decompresses.
2. Never bypass `SslHandler` for sendfile/zero-copy.
3. Bound compressed size, decompressed size, expansion ratio, message rate, and CPU time.
4. Avoid mixing secrets with attacker-controlled data in the same compression context when lengths can leak side channels.
5. Validate schema/version/field lengths before dispatching to business logic.
6. Never use Java native serialization with untrusted peers.
7. Never log sensitive payloads or full plaintext bytes.
8. Allow only negotiated/agreed compression algorithms; never let peers arbitrarily choose unsupported codecs.
9. Authenticate peers and authorize requests independently of compression/request ID.
10. On protocol errors, clean up buffers and close connections per state machine.

## 24. Measuring Performance and Deciding Whether to Compress

Never evaluate compression solely by compression ratio. Measure CPU cost and latency too.

| Metric | Question |
|---|---|
| Pre/post-compression bytes | How much bandwidth is saved? |
| Compression ratio | How compressible is real data? |
| Encode/decode CPU time | What is the CPU cost per message? |
| p50/p95/p99 latency | Does compression slow tail latencies? |
| Throughput | How do messages/bytes per second change? |
| Heap/direct allocations | Are intermediate arrays/ByteBufs churning? |
| EventLoop lag | Are codecs holding the EventLoop too long? |
| Rejected tasks / queue depth | Are offloaded workers saturating? |
| Invalid/oversized frame counts | Is there abuse or protocol mismatch? |
| TLS on/off | How does encryption alter total cost? |

Benchmarks should cover small, medium, and large messages; text/JSON, binary, and already-compressed payloads; plain TCP and TLS; varying concurrency; warm-up and sufficient run duration. Compare a no-compression baseline, per-frame GZIP, and alternative algorithms if supported.

**Never compress already-compressed payloads by default.** A content-type or size-threshold heuristic is often better than compressing every message. If the protocol supports uncompressed frames, add an explicit compression flag to the header and test both paths.

## 25. Common Anti-Patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Deserialize before decompress | Parser reads gzip header as schema | Frame → decompress → deserialize |
| Decompress before deframe in per-frame protocol | Lost boundaries, bad decoder state | Frame decoder comes first |
| Outbound adds length before compression | Length mismatches wire bytes | Serialize → compress → frame |
| Assuming inbound/outbound run in same direction | Encoders/decoders run backward | Diagram both traversals separately |
| Unbounded compressed frame | Memory/cumulation growth | Max frame length |
| Bounding only compressed bytes | Compression bomb | Hard cap decompressed bytes and ratio |
| Using only expansion ratio | Large payloads can still consume huge RAM | Absolute hard cap |
| Compressing tiny messages | Overhead exceeds payload | Size threshold / heuristic |
| Compressing JPEG/ZIP/ciphertext | Burns CPU with minimal savings | Skip or measure first |
| Using stream codec like per-message codec | Compression state desynchronizes | Specify stream vs. per-frame contract |
| Using Java native serialization for arbitrary clients | Deserialization attacks | Explicit schemas and bounded parsers |
| Missing schema version | Incompatible client/server upgrades | Versioning/compatibility policy |
| Assuming UTF-8 length equals character count | Wrong framing fields | Measure length in bytes |
| Accepting undefined trailing bytes | Parser ambiguity | Validate exact frame/schema |
| Running heavy compression on EventLoop | Starvation and latency | Bound payloads or bounded offload |
| Using unbounded worker queues | Memory growth | Bounded queues and backpressure |
| Double-releasing ByteBuf | IllegalReferenceCountException | Follow codec base-class ownership |
| Forgetting to release output on encode error | Leak | try/finally before out.add |
| Swallowing decoder errors | Desynchronized stream | exceptionCaught and protocol close |
| Enabling compression without checking TLS side channels | Length-based info leakage | Audit secret/attacker input mixing |
| Assuming EmbeddedChannel tests real TLS/sockets | Tests miss transport behavior | TCP/TLS integration tests |

## 26. Practice Exercises

### Exercise A — Diagram Both Pipeline Directions

Given `ssl → frameDecoder → frameEncoder → gzipDecoder → gzipEncoder → messageDecoder → messageEncoder → business`, list inbound and outbound traversals. Identify the data type at every step and explain why `frameDecoder` precedes `gzipDecoder`.

### Exercise B — Swap Serialization

Replace the custom `ChatMessage` binary format with Protocol Buffers or JSON while keeping framing and compression intact. Compare wire size, parse cost, schema evolution, and field-length validation.

### Exercise C — Per-Frame vs. Stream Compression

Build two client/server tests: one using independent GZIP members per frame, one using a continuous compression stream. Send multiple consecutive messages and close the Channel mid-stream. Observe differences in reset, flush, truncation, and resumability.

### Exercise D — Compression Bomb

Generate a highly compressible payload and verify the decoder rejects it once decompressed bytes exceed the cap. Vary expansion ratios while preserving the hard cap. Measure CPU and memory; never run huge payloads on production hosts.

### Exercise E — Partial Frames

Using `EmbeddedChannel`, split the length header into 1+3 bytes, then the body into multiple fragments. Confirm the decoder emits a message only once the entire compressed frame arrives.

### Exercise F — Malformed Serialization

Send an unsupported version, negative text length, length exceeding remaining bytes, and trailing garbage. Define expected exceptions, connection closure policy, and ByteBuf cleanup.

### Exercise G — TLS Pipeline

Enable `SslHandler` with test certificates and proper client trust. Verify the handshake completes before sending `ChatMessage`. Prove inbound decryption runs before frame decoding and outbound encryption runs after frame encoding.

### Exercise H — Backpressure

Create a slow-reading client while the server sends many large compressed messages. Monitor `channel.isWritable()`, outbound pending bytes, worker queues, EventLoop lag, and memory. Add bounded queues and pause/resume producers.

### Exercise I — Compression Threshold

Test thresholds of 128 B, 512 B, 2 KiB, and 8 KiB on text, JSON, PNG/JPEG, and random payloads; measure ratio/CPU/latency. Choose a heuristic and add a compression flag to the protocol if needed.

### Self-Check Questions

1. **What problem does framing solve?** Message boundaries in a TCP byte stream.
2. **What problem does serialization solve?** Representing objects/fields as bytes per a schema.
3. **What does compression do?** Reduces bytes by re-encoding contents.
4. **In which direction does outbound traversal run?** Backward from the write site toward head.
5. **What must inbound do before decompressing?** Extract a complete frame.
6. **What does the length prefix measure in this lesson?** Compressed payload bytes.
7. **Why serialize before compressing?** Compression requires input bytes.
8. **Why frame after compressing?** The length field describes the exact compressed payload.
9. **Where does TLS sit?** Outbound after frame encoder; inbound before frame decoder.
10. **Does a compression ratio replace a hard cap?** No.
11. **Is per-frame GZIP the same as stream compression?** No, state and lifecycle differ.
12. **Does one TCP read correspond to one message?** No.
13. **Is text length measured in characters?** No, in encoded bytes.
14. **Should Java native serialization be used for untrusted peers?** No.
15. **How does MessageToMessageDecoder handle input ByteBufs?** The base class manages releasing accepted inputs; outputs transfer to the pipeline.
16. **Should a business handler wait on a compression Future with sync?** Never on the EventLoop.
17. **Does compression always reduce bandwidth?** No.
18. **Does EmbeddedChannel prove TLS/real sockets work?** No, integration tests are required.
19. **Does a request ID authenticate the sender?** No.
20. **On a bad frame, can the connection always continue?** No; depends on whether the protocol can resynchronize.

## 27. Codec Review Checklist

- [ ] Framing, serialization, and compression are separated into distinct layers.
- [ ] Protocol defines explicit version, byte order, length field, and encoding.
- [ ] Length prefix specifies compressed vs. uncompressed payload per contract.
- [ ] Inbound pipeline: TLS decrypt → frame decode → decompress → deserialize.
- [ ] Outbound pipeline: serialize → compress → frame encode → TLS encrypt.
- [ ] `LengthFieldBasedFrameDecoder` has a sensible max frame length.
- [ ] Decompressed output has a hard cap and expansion-ratio policy.
- [ ] Field lengths are validated before reading or allocating.
- [ ] Compression mode (per-frame vs. stream) is agreed upon by both ends.
- [ ] Java native serialization is never used with untrusted peers.
- [ ] UTF-8 length is measured in bytes; malformed input has an explicit policy.
- [ ] Input/output ByteBuf ownership matches base encoder/decoder contracts.
- [ ] Exception paths release untransferred buffers.
- [ ] Stateful codecs are never shared across Channels unless thread-safe.
- [ ] TLS handshakes are verified before business traffic.
- [ ] Quotas exist for messages, pending bytes, worker queues, and CPU.
- [ ] Backpressure handles slow-reading clients.
- [ ] EmbeddedChannel tests cover round-trip, partial frames, invalid lengths, and malformed compression.
- [ ] TCP/TLS integration tests verify real transport behavior.
- [ ] Benchmarks measure CPU, bandwidth, p95/p99 latency, heap/direct memory, and EventLoop lag.

## 28. Summary

**Serialization turns objects into bytes; compression shrinks bytes; framing establishes message boundaries in a TCP stream.** All three layers must be ordered consistently: outbound **serialize → compress → frame → TLS**, inbound **TLS → deframe → decompress → deserialize**.

With per-frame GZIP, the length prefix must measure the compressed payload, the frame decoder must run before the decompressor, and the decompressor must enforce a hard cap against compression bombs. Schemas need explicit versions and lengths; ByteBuf ownership must be managed properly; TLS must never be bypassed; and worker queues and outbound pending bytes must be bounded. Combining pipeline diagrams, custom codecs, `EmbeddedChannel`, and TCP/TLS integration tests catches ordering bugs early and yields safer, easier-to-operate Netty protocols.
