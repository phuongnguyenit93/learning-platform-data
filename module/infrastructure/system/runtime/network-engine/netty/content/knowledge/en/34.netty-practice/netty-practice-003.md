# Designing a Binary Protocol with Length Field and Version

## Context and Objectives

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients and servers with Netty, working with `EventLoop`, `Channel`, pipelines, handlers, codecs, and TCP/UDP transports. This practice focuses on a foundational task of TCP communication: determining individual message boundaries when data arrives as a continuous byte stream.

We will design a binary protocol with a fixed header, a payload length field, and a version field; then implement the decoder, encoder, `ByteBuf` lifecycle management, and tests using `EmbeddedChannel`. The design must handle partial data arrival, multiple frames arriving together, malformed payloads, and clients using unsupported protocol versions.

After this lesson, you can:

- Explain why a single TCP read does not correspond to a single application message.
- Design a header containing magic, version, message type, flags, request ID, and payload length.
- Write safe Netty codecs using `ByteToMessageDecoder` and `MessageToByteEncoder`.
- Control frame sizes, byte order, and payload memory ownership.
- Define version compatibility rules and handle invalid messages.
- Test fragmented frames, coalesced frames, and edge cases using `EmbeddedChannel`.

## 1. TCP Transmits a Byte Stream, Not Messages

TCP guarantees byte ordering and reliable delivery, but does not preserve the boundaries of `write()` calls on the sender side. Suppose a client performs three writes:

```text
write(frame A)
write(frame B)
write(frame C)
```

The server may receive the data in any valid split:

```text
Read 1: [part of A]
Read 2: [rest of A + all of B + part of C]
Read 3: [rest of C]
```

A single read may also contain multiple complete frames. Therefore, all of the following assumptions are false:

- Each `channelRead` corresponds to one message.
- One `writeAndFlush` on the client produces exactly one read on the server.
- If the header has been read, the full payload has definitely arrived as well.

The application must define *framing* itself: how to determine which bytes belong to a frame and when that frame is complete. With this protocol, the header contains the payload length. The decoder reads the header, validates the length, waits for enough payload bytes, and only then emits a frame to the downstream handler.

## 2. Frame Format

We use a fixed 16-byte header in network byte order (big-endian). The length field counts only the payload, excluding the header.

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 2 bytes | Magic | Fixed value `0x4E54` (ASCII `NT`) to identify the protocol |
| 2 | 1 byte | Version | Protocol version; this practice supports version `1` |
| 3 | 1 byte | Message type | Message kind, e.g., PING, DATA, or ERROR |
| 4 | 2 bytes | Flags | Defined optional flags |
| 6 | 2 bytes | Reserved | Must be 0 in version 1 |
| 8 | 4 bytes | Request ID | Request/response correlation ID, unsigned integer |
| 12 | 4 bytes | Payload length | Number of payload bytes, unsigned integer |
| 16 | N bytes | Payload | Message content |

**Rules for version 1:**

- Header is always 16 bytes long.
- All multi-byte integers use big-endian.
- Payload length does not include the 16-byte header.
- Maximum payload is 1 MiB (`1_048_576` bytes); hence maximum frame size is 1 MiB + 16 bytes.
- Request ID ranges from 0 to `4_294_967_295`.
- Reserved must be 0. Flags may only contain bits published by version 1.
- Invalid magic, version, or header is a protocol error. The server may return an error if enough reliable information exists to do so, then close the connection.

Example of a frame with version 1, message type 2, flags 1, request ID 42, and a 3-byte payload `01 02 03`:

```text
4E 54 | 01 | 02 | 00 01 | 00 00 | 00 00 00 2A | 00 00 00 03 | 01 02 03
magic  version type flags  reserved request ID     payload length  payload
```

Total frame length is 16 + 3 = 19 bytes. The decoder only emits the frame when all 19 bytes are available. If only the 16-byte header and one payload byte are currently available, the decoder must retain the data and wait for the remaining two bytes.

### Choosing Data Types and Byte Order

The payload length field is a 32-bit unsigned integer. In Java, `int` is signed, so read this field using `readUnsignedInt()`, obtain a `long` result, check bounds, and then cast to `int`. Do not cast before checking: a large value can unexpectedly become negative or a small value.

Netty uses big-endian by default for `readShort()`, `readInt()`, `writeShort()`, and `writeInt()`. The protocol specification must still explicitly state byte order so clients written in other languages can implement it identically. Do not leave byte order choice up to individual implementations.

### Message Type and Payload Conventions

We can start with a small set of message types:

| Message Type | Name | Payload |
|---:|---|---|
| `0x01` | PING | Empty |
| `0x02` | DATA | Application data following an agreed schema |
| `0x7F` | ERROR | Error code and error details per schema |

The header only indicates message type and size. It does not replace the payload schema. For example, if a DATA payload contains a UTF-8 string, the schema must specify how the string is encoded, whether it has its own length field, byte count limits, and how invalid strings are handled. Do not use Java character length in place of UTF-8 byte length.

## 3. Frame Representation and ByteBuf Ownership

The decoder will create a slice of the input buffer to avoid copying the payload. This slice needs an independent reference to the underlying memory, so we use `readRetainedSlice()`. The frame object should participate in Netty's reference counting mechanism.

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.DefaultByteBufHolder;

public final class ProtocolFrame extends DefaultByteBufHolder {
    private final int version;
    private final int messageType;
    private final int flags;
    private final long requestId;

    public ProtocolFrame(
            int version,
            int messageType,
            int flags,
            long requestId,
            ByteBuf payload) {
        super(payload);
        this.version = version;
        this.messageType = messageType;
        this.flags = flags;
        this.requestId = requestId;
    }

    public int version() {
        return version;
    }

    public int messageType() {
        return messageType;
    }

    public int flags() {
        return flags;
    }

    public long requestId() {
        return requestId;
    }

    @Override
    public ProtocolFrame replace(ByteBuf content) {
        return new ProtocolFrame(
                version, messageType, flags, requestId, content);
    }
}
```

`DefaultByteBufHolder` delegates reference counting operations to the payload. When the frame is retained, released, or duplicated, the content lifecycle is managed along with the frame. This is preferable to wrapping a `ByteBuf` inside a POJO without a clear release mechanism.

## 4. Writing the Decoder with ByteToMessageDecoder

`ByteToMessageDecoder` manages the cumulation buffer when data arrives across multiple reads. The decoder only needs to describe how to turn accumulated bytes into complete frames.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0x4E54;
    static final int VERSION_1 = 1;
    static final int HEADER_SIZE = 16;
    static final long MAX_PAYLOAD_LENGTH = 1_048_576L;
    static final int KNOWN_FLAGS = 0x0003;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Not enough bytes for the header yet: wait for the next read.
        if (in.readableBytes() < HEADER_SIZE) {
            return;
        }

        in.markReaderIndex();

        int magic = in.readUnsignedShort();
        int version = in.readUnsignedByte();
        int messageType = in.readUnsignedByte();
        int flags = in.readUnsignedShort();
        int reserved = in.readUnsignedShort();
        long requestId = in.readUnsignedInt();
        long payloadLength = in.readUnsignedInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid protocol magic");
        }
        if (version != VERSION_1) {
            throw new CorruptedFrameException(
                    "Unsupported protocol version: " + version);
        }
        if ((flags & ~KNOWN_FLAGS) != 0) {
            throw new CorruptedFrameException("Unknown flag bits");
        }
        if (reserved != 0) {
            throw new CorruptedFrameException("Reserved field must be zero");
        }
        if (payloadLength > MAX_PAYLOAD_LENGTH) {
            throw new CorruptedFrameException("Payload is too large");
        }

        // After reading the header, readableBytes() only represents the remaining payload bytes.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // The slice is retained so the frame owns an independent reference.
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);
        out.add(new ProtocolFrame(
                version, messageType, flags, requestId, payload));
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        // When the connection closes, process all remaining complete frames.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            // Bytes remain but no frame can be produced: the end of the stream
            // is a truncated header or payload.
            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                        "Connection closed with an incomplete frame");
            }
        }
    }
}
```

Four points to note:

1. **Do not read anything if the header is incomplete.** The decoder returns so Netty can accumulate more bytes.
2. **Mark the reader index before reading the header.** If the header is valid but the payload has not fully arrived, `resetReaderIndex()` resets the pointer to the start of the frame. The next decode call re-reads the same header and checks the payload.
3. **Validate length before casting or slicing.** The value is read as a `long`, checked against the 1 MiB limit, and then cast to `int`. The decoder does not allocate an array of arbitrary size sent by the client.
4. **Emit frames using a retained slice.** The new frame owns the payload's reference. Downstream handlers must release the frame properly.

`ByteToMessageDecoder` continues calling `decode()` while data remains and the previous call made progress. Thus, a buffer containing two complete frames can emit two messages in a single pass. If the second frame has only partially arrived, the decoder emits the first frame and retains the remainder to wait.

In this example, an invalid magic or version causes the decoder to throw an exception. Over TCP, scanning bytes after an invalid header to find the next magic can introduce ambiguous interpretations and expand attack surface. A simple, controllable policy is to record the protocol error and close the connection.

## 5. Writing the Encoder with MessageToByteEncoder

The encoder constructs the header in the exact published field order, then writes the payload. Input data must be validated before writing so the server never emits frames that the peer cannot process.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolFrameEncoder
        extends MessageToByteEncoder<ProtocolFrame> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ProtocolFrame frame,
            ByteBuf out) {

        int payloadLength = frame.content().readableBytes();

        if (frame.version() != ProtocolFrameDecoder.VERSION_1) {
            throw new EncoderException("Unsupported protocol version");
        }
        if (frame.messageType() < 0 || frame.messageType() > 0xFF) {
            throw new EncoderException("Invalid message type");
        }
        if (frame.flags() < 0
                || (frame.flags() & ~ProtocolFrameDecoder.KNOWN_FLAGS) != 0) {
            throw new EncoderException("Invalid flags");
        }
        if (frame.requestId() < 0 || frame.requestId() > 0xFFFF_FFFFL) {
            throw new EncoderException("Request ID is out of range");
        }
        if (payloadLength > ProtocolFrameDecoder.MAX_PAYLOAD_LENGTH) {
            throw new EncoderException("Payload is too large");
        }

        out.writeShort(ProtocolFrameDecoder.MAGIC);
        out.writeByte(frame.version());
        out.writeByte(frame.messageType());
        out.writeShort(frame.flags());
        out.writeShort(0); // Reserved must be 0 in version 1.
        out.writeInt((int) frame.requestId());
        out.writeInt(payloadLength);
        out.writeBytes(
                frame.content(),
                frame.content().readerIndex(),
                payloadLength);
    }
}
```

Request ID is checked to fall within the 32-bit unsigned integer range before converting to `int`. Payload length is taken from the readable bytes of the payload rather than a separate length value passed by the caller. This avoids a mismatch where the header declares one size while the encoder writes a different number of bytes.

`MessageToByteEncoder` manages the input message using Netty's reference counting mechanism and releases the frame after encoding. Therefore, after calling `writeAndFlush(frame)`, the caller must not continue using the payload as if it still owned that reference. If continued access is needed, retain an additional reference before transferring ownership.

## 6. Wiring the Codec into the Pipeline and Handling Ownership

The codecs can be registered alongside the business handler as follows:

```java
channel.pipeline()
        .addLast("frameDecoder", new ProtocolFrameDecoder())
        .addLast("frameEncoder", new ProtocolFrameEncoder())
        .addLast("commandHandler", new CommandHandler());
```

For inbound events, handlers execute in order from the head of the pipeline to the tail: the decoder turns bytes into a `ProtocolFrame`, and the business handler processes the frame. For outbound writes, Netty travels backward from the handler invoking write toward the head of the pipeline, so the encoder placed before the business handler still receives the frame to serialize into bytes.

If the handler extends `SimpleChannelInboundHandler<ProtocolFrame>`, Netty automatically releases the message after `channelRead0()` finishes. If the handler extends `ChannelInboundHandlerAdapter`, the handler must release the message itself, typically via `ReferenceCountUtil.release(msg)` in a `finally` block when not transferring ownership to another handler.

Example of echoing back the exact received frame in `SimpleChannelInboundHandler`:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ProtocolFrame frame) {

    // retain() creates an extra reference for the outbound operation.
    // The current handler still auto-releases the inbound reference when the method ends.
    ctx.writeAndFlush(frame.retain());
}
```

Omitting `retain()` may cause the inbound reference to be released by the handler before the outbound operation completes. Conversely, calling `retain()` without transferring the frame elsewhere or releasing the new reference causes a memory leak. Clearly define which branch holds, transfers, or releases each reference.

Do not hold a `ByteBuf` long-term in an object shared across multiple EventLoops. If you need to pass a payload to a task running on another executor, determine ownership before submitting and ensure the task always releases the reference, even when cancelled or throwing an exception. Heavy parsing work can be offloaded to a bounded executor; do not block the EventLoop with synchronous I/O, database queries, or long CPU operations.

## 7. Designing Versioning for Protocol Evolution

A version field is only useful when backed by a clear compatibility policy. In this design, the 16-byte header is a stable envelope; the version determines how message type, flags, and payload are interpreted. Version 1 is currently supported by the decoder.

Practical guidelines:

- **Keep the envelope stable.** If subsequent versions keep the same 16-byte header, the decoder can read the frame length before dispatching the payload to the corresponding parser. If the envelope structure changes, a mechanism to identify the new version/header must be designed from the start; do not arbitrarily shift the length field offset.
- **Do not change the meaning of published fields.** Do not repurpose an old message type or flag for another meaning. An older client might misinterpret new data as an old command.
- **Prefer ignorable extensions.** If the payload uses a TLV (type, length, value) structure, the parser can skip unknown optional fields by checking length and skipping the exact number of bytes. Unknown mandatory fields must cause the message to be rejected.
- **Keep reserved at 0 in version 1.** Only assign meaning to reserved bits or fields in a newly published version. Do not speculatively interpret non-zero values.
- **Define behavior for unsupported versions.** The server may return an ERROR message if the envelope is reliable enough to construct a response; otherwise, close the connection. Do not silently interpret an unknown version's payload using the version 1 parser.
- **Plan bidirectional rollout.** Before releasing a new version, verify the matrix of old and new clients/servers. A handshake message can exchange supported version lists; the version selection rule must be deterministic and prevent silent downgrades.

A clean implementation keeps a common envelope decoder, then dispatches frames to parsers by version:

```java
switch (frame.version()) {
    case 1 -> version1Handler.handle(frame);
    // Only add a case once a corresponding parser and compatibility policy exist.
    default -> rejectUnsupportedVersion(frame);
}
```

In this practice, the decoder rejects versions other than 1 right at the framing layer. When a system needs to support multiple versions simultaneously, version checking can be moved to the dispatch step after reading the common header and extracting the complete frame. Either way, length limits and header validity must still be checked before processing the payload.

## 8. Resource Limits and Error Handling

The length field sent by a peer is untrusted data. An unbounded decoder can be forced to accumulate huge amounts of data, hold memory across many connections, or suffer integer overflow. Apply these principles:

- **Limit payload at the framing layer.** The 1 MiB limit in the example is a protocol decision; choose a practical value based on data type and the service's memory budget.
- **Use wide-enough arithmetic.** Compute total length using `long` when adding header and payload. Only cast to `int` after proving the value lies within valid bounds.
- **Do not pre-allocate based on an unvalidated length.** Wait for data to arrive in Netty's cumulation buffer; only create a retained slice after the frame is complete and its length is validated.
- **Handle truncated frames.** If a peer closes the connection mid-header or mid-payload, treat it as an incomplete frame. Do not pass remaining bytes to business handlers.
- **Set appropriate timeouts.** Limit how long a partial frame can remain in progress and how long a connection can stay idle to prevent peers from holding resources indefinitely.
- **Bound load at other layers.** Limit connection counts, message send rates, pending task counts, and decompressed data sizes. Frame limits alone do not protect these layers.
- **Validate payload against schema.** For nested length-prefixed subfields, verify remaining bytes before each read. If compression is used, limit both decompressed size and compression ratio.
- **Use TLS when transport security is needed.** Framing does not provide encryption, peer authentication, or cryptographic integrity. TLS should be configured in the pipeline according to the connection model.
- **Log selectively.** Log error type, version, message type, size, and request ID when available; avoid logging sensitive payloads. Track metrics for malformed frames, oversized frames, unsupported versions, frame sizes, and connection closes due to protocol errors.

A header error is generally not safely recoverable because the decoder no longer knows frame boundaries. A connection-closing policy prevents continuing to misinterpret shifted bytes. For payload errors where frame boundaries remain reliable, the application may return an error for the corresponding request and keep the connection open if the schema clearly defines that behavior.

## 9. Testing with EmbeddedChannel

`EmbeddedChannel` allows running a Netty pipeline in memory without opening sockets. It is a fast way to verify codec behavior on specific byte sequences.

### Testing Multi-Part Payload Arrival

The following example builds a frame with a two-byte payload and splits the buffer right after the first payload byte:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFrameDecoderTest {
    @Test
    void waitsUntilTheWholePayloadArrives() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf wire = Unpooled.buffer();
        wire.writeShort(ProtocolFrameDecoder.MAGIC);
        wire.writeByte(1);       // version
        wire.writeByte(2);       // message type DATA
        wire.writeShort(0);      // flags
        wire.writeShort(0);      // reserved
        wire.writeInt(42);       // request ID
        wire.writeInt(2);        // payload length
        wire.writeByte(0x11);
        wire.writeByte(0x22);

        ByteBuf firstPart =
                wire.readRetainedSlice(ProtocolFrameDecoder.HEADER_SIZE + 1);
        ByteBuf secondPart = wire.readRetainedSlice(wire.readableBytes());
        wire.release();

        try {
            assertFalse(channel.writeInbound(firstPart));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(secondPart));
            ProtocolFrame decoded = channel.readInbound();

            assertNotNull(decoded);
            try {
                assertEquals(1, decoded.version());
                assertEquals(2, decoded.messageType());
                assertEquals(42L, decoded.requestId());
                assertEquals(0x11, decoded.content().readUnsignedByte());
                assertEquals(0x22, decoded.content().readUnsignedByte());
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The first write only includes the header and one payload byte, so no frame may be emitted. After the second write, the decoder has enough data and emits exactly one `ProtocolFrame`. This test verifies both reader index resetting and byte accumulation.

### Essential Cases for the Test Suite

| Case | Input Data | Expected Result |
|---|---|---|
| Fragmented header | Send fewer than 16 bytes, then send the rest | No frame emitted initially; emitted once header and payload are complete |
| Fragmented payload | Complete header, partial payload | Waits for next data, does not emit early |
| Coalesced frames | Two or more complete frames in the same buffer | Emits exact frame count in the right order |
| Empty payload | Payload length equals 0 | Emits frame immediately once header is complete |
| Invalid magic | Magic differs from `0x4E54` | Reports protocol error |
| Unsupported version | Version other than 1 | Rejected per version policy |
| Oversized payload | Length greater than 1 MiB | Rejected immediately after reading header |
| Invalid flags/reserved | Unknown bit set or reserved non-zero | Rejects version 1 frame |
| EOF mid-frame | Channel closes with incomplete header or payload | Reports truncated frame |
| Encode then decode | Encode valid frame, feed bytes through decoder | Header fields and payload remain intact |

In addition to decoder tests, test the encoder independently: create a `ProtocolFrame`, call `writeOutbound()`, read the `ByteBuf` from `readOutbound()`, and verify magic, version, request ID, payload length, and payload. Then feed the encoded buffer into an `EmbeddedChannel` with the decoder to verify round-trip behavior.

When reading messages from `EmbeddedChannel`, tests must release extracted frames and buffers. At the end of a test, call `finishAndReleaseAll()` to release any remaining messages inside the channel. Even if a test expects the decoder to throw an exception, still ensure channel cleanup completes in `finally`.

## 10. When to Use LengthFieldBasedFrameDecoder

Netty includes `LengthFieldBasedFrameDecoder` for protocols with a length field at a fixed offset. For the 16-byte header above, the length field starts at offset 12 and is 4 bytes long. Since this field counts only the payload, the total frame equals 16 + payload length:

```java
int maxFrameLength =
        ProtocolFrameDecoder.HEADER_SIZE
        + (int) ProtocolFrameDecoder.MAX_PAYLOAD_LENGTH;

LengthFieldBasedFrameDecoder frameDecoder =
        new LengthFieldBasedFrameDecoder(
                maxFrameLength,
                12,  // lengthFieldOffset
                4,   // lengthFieldLength
                0,   // lengthAdjustment
                0    // initialBytesToStrip
        );
```

The decoder's formula is:

```text
frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset
```

Here `lengthFieldEndOffset = 12 + 4 = 16`, so `lengthAdjustment = 0` gives 16 + payload length. Setting `initialBytesToStrip = 0` ensures the next handler receives the entire frame, including the header.

A built-in decoder reduces framing boilerplate, but the downstream handler still has to validate magic, version, flags, reserved, and payload schema. It can also only inspect other header fields after accumulating the entire frame. A custom `ByteToMessageDecoder` is suitable when early header validation, custom error rules, or complex framing logic are needed. Choose a single framing mechanism to own byte reading; do not put two decoders trying to read and interpret the same header.

## 11. Implementation Workflow in a Real Service

When integrating the protocol into a client/server, implement in a verifiable order:

1. Write the wire format specification: offsets, sizes, byte order, value ranges, payload limits, message types, and payload schemas.
2. Implement encoder and decoder independently; share the same constants and boundary checks.
3. Add tests for fragmented frames, coalesced frames, empty payloads, invalid lengths, unknown versions, and mid-frame EOF.
4. Register the codecs in the TCP pipeline; clearly determine which handler owns and releases each message.
5. Add timeouts, connection limits, rate limits, and metrics for framing errors.
6. Verify client/server against a version compatibility matrix before shipping schema changes.
7. Run tests with realistic data of small, near-limit, and maximum sizes; observe memory usage and EventLoop latency.

When debugging, logging request IDs and frame metadata helps correlate events between client and server. If payload inspection is necessary, use non-sensitive test data and bound log sizes. Do not dump entire buffers for every connection in production because doing so consumes resources and risks exposing sensitive data.

## 12. Key Takeaways

A length-prefixed TCP protocol must solve three things simultaneously: determining frame boundaries, guarding against untrusted input, and managing memory lifecycle. A fixed header enables the decoder to locate payload length at a known offset; version and message type allow interpreting payloads under an explicit contract; size limits prevent peers from demanding unbounded resource accumulation.

In Netty, `ByteToMessageDecoder` handles fragmented data and multiple frames in one buffer, while `MessageToByteEncoder` serializes frames into bytes according to the exact wire format. Use retained slices to avoid copying payloads while managing reference counts accurately. Finally, `EmbeddedChannel` provides a test environment for framing scenarios that normal single-connection tests easily miss.
