# Designing Headers with Magic, Version, Type, and Length

## 1. Why does a protocol need an explicit header?

A TCP server only receives a **byte stream**. It does not inherently know which byte begins a request, which version the request belongs to, what command the message represents, or how long the payload is. If both sides do not agree on the format, the client can send bytes that are valid at the TCP level while the server mis-decodes them or interprets a field as a dangerous allocation size.

An application protocol typically places a **header** before the payload to answer basic questions:

- **Magic:** do the leading bytes identify the right protocol?
- **Version:** are both sides speaking the same wire format version?
- **Type:** is this a request, response, event, or which control message?
- **Length:** how many bytes are in the payload?
- **Flags / Request ID:** which options are enabled and which transaction does the message belong to?

The lesson **"Designing Headers with Magic, Version, Type, and Length"** belongs to the **Application Protocols** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module aims to build asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, `ChannelPipeline`, codecs, TCP/UDP transports, `ByteBuf` and reference counting management, backpressure, TLS, and `EmbeddedChannel` testing.

After this lesson, you will be able to design a wire header with explicit byte rules, validate headers before processing payloads, distinguish incomplete frames from malformed frames, build pipeline-based Netty codecs, handle version/type evolution, and test protocols with binary fixtures.

## 2. A sample wire format with a 14-byte header

To keep examples consistent, we design an illustrative protocol named **NTP/1** (Netty Training Protocol, a lesson-only name). All multi-byte numbers use **big-endian** byte order.

### 2.1. Header layout

```text
Offset  Size  Field          Encoding
------  ----  -------------  --------------------------------
0       2     Magic          unsigned 16-bit, value 0xCAFE
2       1     Version        unsigned 8-bit, value 1
3       1     Type           unsigned 8-bit
4       2     Flags          unsigned 16-bit, v1 requires 0
6       4     PayloadLength  unsigned 32-bit, number of bytes
10      4     RequestId      32-bit opaque bit pattern
------  ----  -------------
        14    Header total

Frame = Header[14 bytes] + Payload[PayloadLength bytes]
```

Message types in version 1:

| Type | Name | Illustrative meaning |
| ---: | --- | --- |
| 1 | PING | Client checks whether the server still responds. |
| 2 | DATA | Request carrying data. |
| 3 | ACK | Application-layer acknowledgment. |
| 4 | ERROR | Protocol/business error response. |

In v1, flags must equal 0. This rule makes clear that undefined bits must not be set arbitrarily. Request ID is 4 bytes on the wire; in Java we store that bit pattern in an `int`, even when its signed representation is negative. The payload may be empty, though individual message types may impose their own business constraints.

### 2.2. Frame examples

A PING with request ID `0x01020304` and an empty payload:

```text
CA FE  01  01  00 00  00 00 00 00  01 02 03 04
|magic| ver type flags | payload len | request id |
  2     1    1    2          4             4
                         Header = 14 bytes
                         Payload = 0 bytes
```

A DATA message with a three-byte payload `68 69 21` (`hi!`) and request ID 42:

```text
CA FE  01  02  00 00  00 00 00 03  00 00 00 2A  68 69 21
|magic| ver type flags | length=3   | requestId=42 | payload |
```

The header is always 14 bytes in this version; the total frame is `14 + payloadLength` bytes long.

## 3. Meaning and responsibility of each field

### 3.1. Magic: protocol identification

Magic is a fixed sequence of bytes at the beginning of a frame, such as `CA FE`. It helps the parser detect:

- A client sending the wrong protocol or connecting to the wrong port.
- Two sides disagreeing on framing.
- A byte stream starting at an unexpected offset due to an upstream bug.
- Input data failing to conform to the published format.

Magic is **not** authentication, encryption, or anti-tampering. Any client can send the two magic bytes. Never use magic as a substitute for TLS, authentication, authorization, or integrity protection.

If magic does not match, the safe default policy is usually to report a protocol error and close the connection. Scanning ahead for the next magic to "resynchronize" should only be done when the protocol has a carefully designed resynchronization specification with checksums/sequences and a scan bound. Searching arbitrarily for magic inside payload bytes can mistake user data for a header and create additional DoS surface.

### 3.2. Version: defining how bytes are interpreted

Version indicates which schema the receiver must use to read the header and payload. In this example:

- Version `1` is supported.
- Any other version is rejected before interpreting the payload.
- Do not silently skip unknown fields or guess a compatible schema.

Versioning requires an explicit policy:

| Change | Compatible with v1? | Recommendation |
| --- | --- | --- |
| Add a new type | Only if the receiver has an explicit unknown-type policy. | May reject or ignore depending on semantics; do not assume. |
| Use a reserved flags bit | Incompatible with v1 requiring flags=0. | Bump version or define a negotiated extension. |
| Change width of length/request ID | Incompatible. | New version or a new header format. |
| Change endianness | Incompatible. | New version; no ambiguous autodetect. |
| Add a header field | Cannot arbitrarily insert into a fixed 14-byte layout. | Design a new version or include headerLength/TLV from the start. |

Never reuse the same version value for two different wire formats. If strong extensibility is needed, consider a header with `headerLength` and TLV extensions; however, that also requires its own validation and size limits.

### 3.3. Type: selecting the matching decoder/business logic

Type is a numeric code, not a Java class name. The receiver must map the type to published semantics—for example, type 1 is PING, type 2 is DATA.

Do not use type as a substitute for payload validation. A frame with type DATA can still contain a malformed payload, an invalid request ID, or disallowed content. Validate in layers:

1. Header framing and limits.
2. Is the type supported in the current protocol version?
3. Does the payload match the type's schema and encoding?
4. Do authorization and business rules permit the request?

In this lesson's v1, unknown types are rejected. A real-world protocol might choose to ignore certain extension events, but it must specify exactly which types may be ignored and which are mandatory to understand.

### 3.4. Length: byte count, not character count

PayloadLength is an unsigned 32-bit big-endian integer. In Java, `ByteBuf.readUnsignedInt()` / `getUnsignedInt()` returns a `long` to cover the full range `0..4,294,967,295`.

However, the application **must not accept every value in the unsigned 32-bit range**. For example, NTP/1 caps the payload at 1 MiB:

`MAX_PAYLOAD = 1_048_576`

The receiver must enforce this limit before:

- Adding header size to length.
- Casting `long` down to `int`.
- Allocating a buffer based on length.
- Waiting to accumulate the entire payload.
- Enqueueing the payload to a queue/worker.

If the protocol uses UTF-8, length is still the encoded byte count, not `String.length()`.

### 3.5. Flags and Request ID

Flags enable small option extensions, though v1 requires all bits to be 0. If compression or optional behavior is added later, you must specify which bits are supported, how they affect decode order, and how reserved bits are handled.

Request ID enables request/response correlation, but does not by itself guarantee exactly-once execution. If a client times out after the server has already committed, the client needs an idempotency key/deduplication at the business layer; request ID only identifies the exchange at the protocol level.

## 4. Byte order, unsigned values, and overflow rules

### 4.1. Pick one byte order and document it in the spec

This example uses big-endian:

```text
Integer 0x01020304

Big-endian:
01 02 03 04

Little-endian:
04 03 02 01
```

Netty `ByteBuf` uses big-endian by default for common methods like `readShort()`, `readInt()`, `writeShort()`, `writeInt()`. If using `LE` methods, both sides must agree. Never infer byte order from the host CPU.

### 4.2. Reading unsigned length as long

```java
long payloadLength = in.getUnsignedInt(lengthOffset);
if (payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
```

If this field is read into a signed `int`, wire values with the high bit set become negative. If the code only checks `length > MAX`, negative values bypass the guard. Read unsigned 32-bit lengths as `long` and check limits before casting.

### 4.3. Avoiding integer overflow when computing frame size

Do not write:

```java
int totalLength = HEADER_BYTES + (int) payloadLength;
```

before validating `payloadLength`. Safe approach:

```java
if (payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
long totalLength = HEADER_BYTES + payloadLength;
// Only after confirming totalLength <= HEADER_BYTES + MAX_PAYLOAD,
// cast to int if the API requires int.
int frameBytes = (int) totalLength;
```

Keeping the application cap well below `Integer.MAX_VALUE` keeps additions and casts verifiable. Never allocate memory using a peer-controlled length before validating it.

## 5. Validation order for an untrusted header

A decoder should validate in an order that **never allocates based on unverified input**:

1. Are there at least 14 header bytes? If not, wait for more.
2. Does magic match?
3. Is the version supported?
4. Is the type valid in that version?
5. Do flags contain any unsupported bits?
6. Is PayloadLength within the limit?
7. Is the total frame size safe for the numeric types in use?
8. Has the full payload arrived? If not, preserve the start of the frame and wait for more.
9. Once the frame is complete, pass it to the message decoder.
10. The message decoder validates schema/encoding/type-specific constraints.

**Malformed** and **incomplete** are two distinct cases:

- Insufficient header or payload bytes: incomplete input; the decoder returns without consuming the partial frame.
- Invalid magic/version/type/flags/length: malformed protocol input; report error per policy (usually closing the connection).

Never reset and return in an infinite loop on an invalid header; otherwise the same bad bytes will be re-parsed forever.

```mermaid
flowchart TD
    A["TCP byte stream"] --> B{"14 header bytes available?"}
    B -->|No| C["Keep cumulation, return"]
    C --> A
    B -->|Yes| D["Peek magic/version/type/flags/length"]
    D --> E{"Valid header and length <= max?"}
    E -->|No| X["Protocol error, close per policy"]
    E -->|Yes| F{"Full header + payload available?"}
    F -->|No| C
    F -->|Yes| G["Emit retained frame ByteBuf"]
    G --> H["Decode message / validate payload"]
    H --> I["Business handler"]
```

## 6. Implementing ProtocolFrameDecoder with ByteToMessageDecoder

### 6.1. Wire format constants

```java
public final class ProtocolSpec {
    private ProtocolSpec() {}

    public static final int MAGIC = 0xCAFE;
    public static final int VERSION = 1;
    public static final int HEADER_BYTES = 14;
    public static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    public static final int TYPE_PING = 1;
    public static final int TYPE_DATA = 2;
    public static final int TYPE_ACK = 3;
    public static final int TYPE_ERROR = 4;

    public static boolean isKnownType(int type) {
        return type >= TYPE_PING && type <= TYPE_ERROR;
    }
}
```

This class is shared across the following examples. In a real project, wire constants should be managed as part of a versioned protocol specification.

### 6.2. Frame decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Header incomplete; consume no bytes.
        }

        int start = in.readerIndex();

        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedShort(start + 4);
        long payloadLength = in.getUnsignedInt(start + 6);

        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid protocol magic");
        }
        if (version != ProtocolSpec.VERSION) {
            throw new CorruptedFrameException(
                "Unsupported protocol version: " + version);
        }
        if (!ProtocolSpec.isKnownType(type)) {
            throw new CorruptedFrameException(
                "Unknown message type: " + type);
        }
        if (flags != 0) {
            throw new CorruptedFrameException(
                "Unsupported flags: " + flags);
        }
        if (payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Payload length exceeds limit: " + payloadLength);
        }

        // payloadLength is capped at 1 MiB, so addition cannot overflow
        // and casting to int is safe.
        int totalFrameBytes =
            ProtocolSpec.HEADER_BYTES + (int) payloadLength;

        if (in.readableBytes() < totalFrameBytes) {
            return; // Keep readerIndex at frame start, wait for payload.
        }

        // Header validated and complete frame is available.
        // Emit header + payload for downstream message decoding.
        out.add(in.readRetainedSlice(totalFrameBytes));
    }
}
```

Key details:

- `get*()` peeks using an absolute index without advancing `readerIndex`.
- Length is read unsigned as a `long`.
- Magic/version/type/flags and max payload are validated **before waiting for or allocating payload**.
- When payload is incomplete, the decoder returns without consuming the header; the next decode call re-reads from the frame start.
- When complete, `readRetainedSlice(totalFrameBytes)` hands off a valid reference downstream.
- `RequestId` resides at offsets 10–13 and is read by the message decoder; the frame decoder does not need it to determine boundaries.

This decoder fails fast on a magic mismatch. It does not scan the stream for the next magic; the server's policy is to report a protocol error and close the channel. This is a simple, verifiable choice for TCP protocols.

`ByteToMessageDecoder` holds per-Channel cumulation and decode state, so never annotate `ProtocolFrameDecoder` with `@Sharable` and never share one instance across multiple child channels. Create a new decoder in each `ChannelInitializer.initChannel()` call as shown in the pipeline example below.

### 6.3. Why use get* instead of read-then-reset?

During header validation, the decoder only needs to **inspect** values before knowing whether the frame is valid or complete. Using `getUnsignedInt(start + 6)` keeps `readerIndex` at the start of the frame across all incomplete branches, avoiding bugs where a header is read and not reset when the payload is incomplete.

## 7. Decoding a frame into an application message

### 7.1. Immutable domain object

```java
public final class ProtocolMessage {
    private final int version;
    private final int type;
    private final int flags;
    private final int requestId;
    private final byte[] payload;

    public ProtocolMessage(
            int version, int type, int flags,
            int requestId, byte[] payload) {
        this.version = version;
        this.type = type;
        this.flags = flags;
        this.requestId = requestId;
        this.payload = payload.clone();
    }

    public int version() { return version; }
    public int type() { return type; }
    public int flags() { return flags; }
    public int requestId() { return requestId; }
    public byte[] payload() { return payload.clone(); }
}
```

The payload is cloned in both constructor and getter to prevent callers from mutating internal data. For large payloads, copying can consume memory; a streaming/retained-payload design requires an explicit ownership contract rather than blindly removing the clone.

### 7.2. Message decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class ProtocolMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            throw new CorruptedFrameException("Truncated frame header");
        }

        int magic = frame.readUnsignedShort();
        int version = frame.readUnsignedByte();
        int type = frame.readUnsignedByte();
        int flags = frame.readUnsignedShort();
        long payloadLength = frame.readUnsignedInt();
        int requestId = frame.readInt();

        if (magic != ProtocolSpec.MAGIC
                || version != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(type)
                || flags != 0
                || payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES
                || payloadLength != frame.readableBytes()) {
            throw new CorruptedFrameException(
                "Frame fields do not match protocol contract");
        }

        byte[] payload = new byte[(int) payloadLength];
        frame.readBytes(payload);

        out.add(new ProtocolMessage(
            version, type, flags, requestId, payload));
    }
}
```

This layer re-verifies the frame contract before constructing the object. In a normal pipeline, `ProtocolFrameDecoder` has already verified framing and header; checking again here is defensive in case the message decoder is misplaced or tested in isolation.

`MessageToMessageDecoder<ByteBuf>` automatically releases the input frame after the callback. Because the payload is copied into a `byte[]`, `ProtocolMessage` does not hold a view into a released ByteBuf. If changed to retain `ByteBuf`, you must retain/transfer ownership and define explicit release rules.

### 7.3. Checking payload per type

A valid header does not guarantee a valid payload. For example:

| Type | Illustrative payload policy |
| --- | --- |
| PING | Empty or 8-byte timestamp per published schema. |
| DATA | Business schema payload with its own size limits. |
| ACK | May be empty; acknowledgment semantics defined at application layer. |
| ERROR | Error code + error details per bounded schema. |

Do not automatically interpret DATA payloads as UTF-8 unless the protocol specifies it. If different types have different schemas, dispatch to specialized parsers and validate each schema's length and encoding.

## 8. Encoding a message into a frame

### 8.1. Encoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolMessageEncoder
        extends MessageToByteEncoder<ProtocolMessage> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ProtocolMessage message,
            ByteBuf out) {

        byte[] payload = message.payload();
        if (payload.length > ProtocolSpec.MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload too large");
        }
        if (message.version() != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(message.type())
                || message.flags() != 0) {
            throw new IllegalArgumentException("Unsupported message header");
        }

        out.writeShort(ProtocolSpec.MAGIC);
        out.writeByte(message.version());
        out.writeByte(message.type());
        out.writeShort(message.flags());
        out.writeInt(payload.length);
        out.writeInt(message.requestId());
        out.writeBytes(payload);
    }
}
```

`MessageToByteEncoder` manages the output buffer allocated by Netty. Do not manually release `out` inside `encode()`. The encoder should re-validate outbound messages because objects may originate from internal code, plugins, or untrusted data.

### 8.2. Checking encoded size

Total frame bytes:

\[
\text{frameBytes} = 14 + \text{payloadBytes}
\]

With a 1 MiB max payload, the max total frame is 1,048,590 bytes. The encoder uses `writeInt(payload.length)` to write a 32-bit big-endian value; the decoder reads it unsigned to verify. Since `payload.length` is a non-negative bounded `int`, this calculation cannot overflow.

### 8.3. Bidirectional pipeline

```text
HEAD
  SslHandler                    (if TLS is used)
  ProtocolFrameDecoder          inbound: stream → full frame
  ProtocolMessageDecoder        inbound: frame → ProtocolMessage
  ProtocolMessageEncoder        outbound: ProtocolMessage → bytes
  BusinessHandler
TAIL
```

Inbound flows HEAD → TAIL: TLS decrypt → framing → header/payload parsing → business handler.

Outbound from the business handler flows backward toward HEAD: message encoder → TLS encrypt → transport. `ProtocolFrameDecoder` and `ProtocolMessageDecoder` are inbound handlers and do not encode outbound messages.

If calling `ctx.writeAndFlush(message)` from the business handler, the encoder must be positioned **toward HEAD relative to that context** to be traversed. Do not treat `channel.writeAndFlush()` and `ctx.writeAndFlush()` as having the same starting point: channel writes start from TAIL, whereas context writes start just before the current context heading toward HEAD.

## 9. Versioning and protocol extensibility

### 9.1. Version 1 must have an immutable contract

A wire protocol should publish at minimum:

- Magic bytes and endianness.
- Exact header length.
- Meaning and valid range of every field.
- Payload length measured in bytes.
- Max frame/payload size.
- Supported versions and unknown-version policy.
- Type registry and unknown-type policy.
- Reserved flags and rejection rules.
- Error handling, timeouts, and close behavior.

Never change the meaning of a type or flags bit within the same version without a published compatibility rule.

### 9.2. When new header fields are needed

The sample header has a fixed length of 14 bytes. If you want to add a compression ID, trace ID, or extension metadata, you cannot arbitrarily insert bytes into the middle of the v1 header because receivers would read the wrong offsets.

A v2 format could add `headerLength`:

```text
magic | version | type | flags | headerLength | payloadLength | requestId
  ... optional TLV header extensions ...
  ... payload ...
```

However, v2 needs a new decoder that knows:

1. Minimum header length.
2. Whether `headerLength` is valid and below the max header limit.
3. Whether TLVs have duplicate types, length overflows, or unknown critical flags.
4. At which offset the payload starts.
5. Which extensions may be ignored and which are mandatory to understand.

Do not add TLV merely to feel "future proof"; parser complexity and security validation burden both increase.

### 9.3. Unknown version and unknown type are not the same

- **Unknown version:** the receiver does not know how to interpret the layout; typically reject the connection or frame.
- **Known version, unknown type:** the header layout is known, but the message semantics are unknown; policy may reject, ignore certain events, or return an error.
- **Known type, invalid payload:** framing is valid, but the schema or message body is wrong; handle as an application protocol error.

Distinguishing these three cases improves observability and gives clients more accurate responses.

## 10. Magic mismatch and resynchronization

### 10.1. Fail-fast is the simple choice

In this TCP example, a wrong magic throws `CorruptedFrameException`. `exceptionCaught` can emit rate-limited logs, update metrics, and close the Channel. Do not try to scan for the next magic in all cases.

Why? Any arbitrary payload can contain `CA FE`. A scanning algorithm without checksums/sequences or byte limits can:

- Mistake a sequence inside a payload for the start of a frame.
- Burn significant CPU scanning a large stream.
- Enter an ambiguous parsing state.
- Suppress a protocol error that should be detected immediately.

### 10.2. When is resynchronization needed?

Some hardware or serial-like streams must recover from byte noise. In those cases, the protocol should design synchronization from the outset: strong magic, length caps, checksums, sequences, scan limits, and timeouts. That requires a dedicated decoder state machine; `FixedLengthFrameDecoder` or length-field decoders do not do it automatically.

For TCP application protocols over authenticated connections, closing the connection on a bad header is usually simpler and safer than trying to continue parsing an out-of-sync stream.

A minimal connection-closing policy can live at the end of the pipeline:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ProtocolErrorHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Record metrics/rate-limited logs; do not log sensitive payloads.
        ctx.close();
    }
}
```

In a real system, you can classify framing errors, TLS errors, and business errors to apply the right response or close policy. Never send internal stack traces or untrusted payload contents directly back to the client.

## 11. TCP, UDP, and TLS

### 11.1. TCP: header length solves framing

TCP does not preserve message boundaries. `ProtocolFrameDecoder` accumulates bytes across multiple reads and emits frames once full header + payload arrive. If a single read contains multiple frames, the decoder can emit multiple outputs. If only the header and part of the payload are present, it keeps the cumulation and returns.

### 11.2. UDP: each datagram is one receive unit

UDP already preserves datagram boundaries. A UDP handler receives a `DatagramPacket` and verifies within each packet that at least 14 header bytes exist and that payload length matches the remainder:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.buffer.ByteBuf;

public final class UdpProtocolHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        ByteBuf in = packet.content();
        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Drop short packet; record metric if needed.
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedShort(start + 4);
        long payloadLength = in.getUnsignedInt(start + 6);

        if (magic != ProtocolSpec.MAGIC
                || version != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(type)
                || flags != 0
                || payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES
                || payloadLength != in.readableBytes()
                                      - ProtocolSpec.HEADER_BYTES) {
            return; // Invalid packet: drop and increment metric.
        }

        in.skipBytes(ProtocolSpec.HEADER_BYTES);
        // Payload is valid only during this callback; packet auto-releases.
        // Do not wait for the next datagram to stitch a TCP stream.
        processDatagramPayload(type, in);
    }

    private void processDatagramPayload(int type, io.netty.buffer.ByteBuf payload) {
        // Process quickly in callback; copy/retain first if offloading.
    }
}
```

UDP packets are not guaranteed to arrive, stay in order, or avoid duplication. Practical payloads are also constrained by datagram size and path MTU; do not blindly copy TCP's 1 MiB limit onto a single UDP datagram. If the protocol needs application-level fragmentation and reassembly, it requires fragment ID/index/count, timeouts, per-peer quotas, and a total memory cap. Do not use `ByteToMessageDecoder` as a way to stitch datagrams into a stream unless the protocol explicitly defines that behavior.

### 11.3. TLS: decrypt before parsing the application header

With TCP+TLS, `SslHandler` decrypts TLS records into a plaintext byte stream; then the application framing decoder reads magic/version/type/length. TLS record boundaries are not application message boundaries.

```text
HEAD
  SslHandler                    decrypt inbound / encrypt outbound
  ProtocolFrameDecoder          parse plaintext byte stream
  ProtocolMessageDecoder        parse fields
  ProtocolMessageEncoder        encode outbound
  BusinessHandler
TAIL
```

TLS handshake success does not replace application authentication/authorization and does not confirm that a request has been processed. Proper certificate/hostname verification, handshake timeouts, and a policy ensuring application data is sent only after handshake completion are all required.

## 12. Resource limits, backpressure, and the EventLoop

### 12.1. Max payload is the first line of defense

A peer can send `PayloadLength = 0xFFFFFFFF`. Even though the header is only 14 bytes, the server must never try to allocate nearly 4 GiB. The example decoder enforces a 1 MiB limit **before** waiting for the payload.

You also need to limit:

- Active connections and in-flight requests.
- Cumulation bytes per connection.
- Time allowed to receive a complete frame.
- Worker executor queue depth and blocking tasks.
- Pending outbound bytes and response sizes.
- Concurrent TLS handshakes.

Even with a valid length, a peer dripping payload bytes very slowly can pin buffers and cumulation for a long time; timeouts and connection quotas are required.

### 12.2. Outbound backpressure

When a peer reads slowly, the outbound buffer can grow. Netty can signal that the Channel is not writable via `WriteBufferWaterMark`:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Watermarks are signals; they **do not automatically block** every write. Producers must react to `isWritable()` / `channelWritabilityChanged()`, use bounded queues, in-flight caps, and deadlines. Never keep payloads in an unbounded queue when the peer stops reading.

### 12.3. Never block the EventLoop waiting for payload

When the decoder lacks payload bytes, it must return so Netty can service other Channels. Never use polling loops, `Thread.sleep()`, `Future.get()`, or `ChannelFuture.sync()` inside an EventLoop callback. When the next bytes arrive, Netty invokes the decoder again with the updated cumulation.

## 13. ByteBuf ownership and decoder output

`ProtocolFrameDecoder` uses `readRetainedSlice(totalFrameBytes)`. The output frame shares backing memory with the cumulation while holding an extra reference; downstream must consume and release it according to ownership rules.

`ProtocolMessageDecoder` extends `MessageToMessageDecoder<ByteBuf>`; it copies the payload into a `byte[]` and the base class auto-releases the input frame after the callback. The domain object no longer depends on the cumulation's lifetime.

If replacing the `byte[]` payload with a `ByteBuf` to avoid copying, choose one of these designs:

- Have the domain message implement `ReferenceCounted`/`ByteBufHolder` with an explicit retain/release contract.
- Pass a retained slice to the consumer and define who releases it.
- Stream the payload and limit how long references are held.

Never store an inbound ByteBuf in a field for use after the callback without retaining or copying it. Never release a frame twice when `MessageToMessageDecoder` already auto-releases it.

## 14. Testing the protocol with EmbeddedChannel

The following tests use JUnit 5 and Netty 4.1.x. They verify framing and codec logic in memory; they do not replace socket integration tests, real TLS handshakes, or packet-loss tests.

### 14.1. Helper for creating test frames

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

static byte[] wireFrame(int type, int requestId, byte[] payload) {
    ByteBuf buf = Unpooled.buffer(
        ProtocolSpec.HEADER_BYTES + payload.length);
    try {
        buf.writeShort(ProtocolSpec.MAGIC);
        buf.writeByte(ProtocolSpec.VERSION);
        buf.writeByte(type);
        buf.writeShort(0); // flags
        buf.writeInt(payload.length);
        buf.writeInt(requestId);
        buf.writeBytes(payload);

        byte[] bytes = new byte[buf.readableBytes()];
        buf.getBytes(buf.readerIndex(), bytes);
        return bytes;
    } finally {
        buf.release();
    }
}
```

### 14.2. Test 1 — header and payload split across multiple chunks

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void waitsForCompleteHeaderAndPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ProtocolFrameDecoder(),
            new ProtocolMessageDecoder()
        );

        byte[] wire = wireFrame(
            ProtocolSpec.TYPE_DATA, 42,
            new byte[] { 'h', 'i', '!' });

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 0, 5)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 5, 16)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 16, wire.length)));

            ProtocolMessage message = ch.readInbound();
            assertNotNull(message);
            assertEquals(ProtocolSpec.TYPE_DATA, message.type());
            assertEquals(42, message.requestId());
            assertArrayEquals(new byte[] {'h', 'i', '!'}, message.payload());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test confirms the decoder buffers an incomplete header, then an incomplete payload, and emits `ProtocolMessage` only after receiving the entire frame.

### 14.3. Test 2 — multiple frames in a single chunk

```java
@Test
void decodesMultipleFramesFromOneInboundChunk() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ProtocolMessageDecoder()
    );

    byte[] first = wireFrame(ProtocolSpec.TYPE_PING, 1, new byte[0]);
    byte[] second = wireFrame(
        ProtocolSpec.TYPE_DATA, 2, new byte[] {9, 8});

    byte[] combined = new byte[first.length + second.length];
    System.arraycopy(first, 0, combined, 0, first.length);
    System.arraycopy(second, 0, combined, first.length, second.length);

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(combined));

        ProtocolMessage a = ch.readInbound();
        ProtocolMessage b = ch.readInbound();

        assertNotNull(a);
        assertNotNull(b);
        assertEquals(1, a.requestId());
        assertEquals(2, b.requestId());
        assertEquals(0, a.payload().length);
        assertArrayEquals(new byte[] {9, 8}, b.payload());
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

### 14.4. Test 3 — encoder and decoder round-trip

```java
@Test
void encodesAndDecodesSameMessage() {
    EmbeddedChannel outbound = new EmbeddedChannel(
        new ProtocolMessageEncoder());

    ProtocolMessage original = new ProtocolMessage(
        ProtocolSpec.VERSION,
        ProtocolSpec.TYPE_DATA,
        0,
        77,
        new byte[] {1, 2, 3, 4});
    byte[] bytes;

    try {
        outbound.writeOutbound(original);
        ByteBuf wire = outbound.readOutbound();
        assertNotNull(wire);
        try {
            assertEquals(
                ProtocolSpec.HEADER_BYTES + 4,
                wire.readableBytes());
            assertEquals(ProtocolSpec.MAGIC, wire.getUnsignedShort(0));
            assertEquals(ProtocolSpec.VERSION, wire.getUnsignedByte(2));
            bytes = new byte[wire.readableBytes()];
            wire.getBytes(wire.readerIndex(), bytes);
        } finally {
            wire.release();
        }
    } finally {
        outbound.finishAndReleaseAll();
    }

    EmbeddedChannel inbound = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ProtocolMessageDecoder());

    try {
        inbound.writeInbound(Unpooled.wrappedBuffer(bytes));
        ProtocolMessage decoded = inbound.readInbound();
        assertNotNull(decoded);
        assertEquals(original.type(), decoded.type());
        assertEquals(original.requestId(), decoded.requestId());
        assertArrayEquals(original.payload(), decoded.payload());
    } finally {
        inbound.finishAndReleaseAll();
    }
}
```

The test separates outbound and inbound `EmbeddedChannel` instances so there is no misconception that a single write automatically loops over a network. To test a bidirectional pipeline, explicitly feed outbound bytes back into inbound as a separate test step.

### 14.5. Test 4 — invalid magic/version/type/flags

Start with a valid header frame and corrupt one byte of magic, version, type, or flags. Feed it into an `EmbeddedChannel` with an `exceptionCaught` handler to capture the error, confirming the decoder throws `CorruptedFrameException` and emits no application message. Avoid asserting exact exception message strings if Netty versions wrap exceptions differently; assert the exception type or cause chain per project behavior.

Example testing bad magic:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.concurrent.atomic.AtomicReference;

@Test
void rejectsInvalidMagic() {
    AtomicReference<Throwable> failure = new AtomicReference<>();
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ChannelInboundHandlerAdapter() {
            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                failure.set(cause);
            }
        }
    );

    byte[] wire = wireFrame(ProtocolSpec.TYPE_PING, 9, new byte[0]);
    wire[0] = 0; // Corrupt magic CA FE.
    try {
        ch.writeInbound(Unpooled.wrappedBuffer(wire));
        assertNotNull(failure.get());
        Throwable cause = failure.get();
        while (cause != null && !(cause instanceof CorruptedFrameException)) {
            cause = cause.getCause();
        }
        assertNotNull(cause);
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

### 14.6. Test 5 — length exceeding limit before payload arrives

Construct exactly 14 header bytes with `payloadLength = MAX_PAYLOAD_BYTES + 1` and send no payload. The decoder must reject immediately from the header without waiting or allocating a large payload. This is a critical security test for untrusted peers.

You can build a standalone header to verify immediate rejection as soon as the header arrives:

```java
@Test
void rejectsLengthAboveLimitWithoutWaitingForPayload() {
    AtomicReference<Throwable> failure = new AtomicReference<>();
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ChannelInboundHandlerAdapter() {
            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                failure.set(cause);
            }
        }
    );

    ByteBuf header = Unpooled.buffer(ProtocolSpec.HEADER_BYTES);
    try {
        header.writeShort(ProtocolSpec.MAGIC);
        header.writeByte(ProtocolSpec.VERSION);
        header.writeByte(ProtocolSpec.TYPE_DATA);
        header.writeShort(0);
        header.writeInt(ProtocolSpec.MAX_PAYLOAD_BYTES + 1);
        header.writeInt(10);
        byte[] bytes = new byte[header.readableBytes()];
        header.getBytes(header.readerIndex(), bytes);

        ch.writeInbound(Unpooled.wrappedBuffer(bytes));
        assertNotNull(failure.get());
        assertNull(ch.readInbound());
    } finally {
        header.release();
        ch.finishAndReleaseAll();
    }
}
```

### 14.7. Test 6 — partial frame followed by Channel close

Send a partial header or header + partial payload, then close the `EmbeddedChannel`. No complete application message should be emitted. Verify that pipeline-managed references are not unintentionally held by the application. In production, add integration tests for timeout/close policy and monitor incomplete frame metrics.

## 15. Common mistakes and diagnosis

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Server reads payload length as negative | Using `readInt()` for an unsigned length. | Use `readUnsignedInt()`/`getUnsignedInt()` returning `long`. |
| Server allocates excessively | Length not bounded before cast/allocation. | Validate max payload and total frame beforehand. |
| Corrupted header after a small read | Assuming one TCP read holds an entire header. | Use `ByteToMessageDecoder` cumulation. |
| One read has two requests but only one is processed | Decoder/handler assumes one read = one message. | Loop decoding until no complete frame remains. |
| New version parsed as old version | Version not validated before schema. | Enforce explicit rejection/negotiation. |
| Unknown type causes wrong dispatch | Missing type registry or unknown-type policy. | Validate type and version. |
| Reserved flags ignored | Unsupported bits not validated. | Reject reserved bits per spec. |
| Magic mismatch followed by infinite parser scan | Unbounded resynchronization. | Fail-fast or design bounded resync with checksums. |
| Valid frame but invalid payload schema | Only header/framing validated. | Add type-specific payload validation. |
| Incomplete TCP frame holds memory long-term | Slow sender or missing deadline. | Read timeout, frame cap, connection quota. |
| UDP handler waits for next packet to stitch stream | Confusing datagrams with a TCP stream. | Validate each datagram or define explicit reassembly. |
| TLS decoder sees wrong magic | Parsing ciphertext before `SslHandler` decrypts. | Place TLS handler before application decoders inbound. |
| ByteBuf leak | Retaining a slice without releasing. | Clear ownership, `finally`, `EmbeddedChannel` tests. |

## 16. Practice exercises and self-check questions

### 16.1. Exercise A — complete the protocol spec

Use the lesson's 14-byte header. Write a wire format specification covering every offset, endianness, unsigned range, version, type, flags, request ID, payload schema, maximum payload, and error behavior. Another developer should be able to implement a client in another language without asking follow-up questions about byte layout.

### 16.2. Exercise B — add a new message type

Add type `5 = HEARTBEAT`. Specify whether the payload is empty or a timestamp, whether version 1 allows the new type, and how old receivers should react. Write tests for unknown types and compatibility. If the new type alters header semantics, create a new version rather than silently modifying v1.

### 16.3. Exercise C — design version 2

Propose a v2 header with `headerLength` and TLV extensions. Define max header length, unknown critical/non-critical extensions, duplicate TLVs, and overflow rules. Write a decoder that never allocates from an unvalidated `headerLength`.

### 16.4. Exercise D — test malformed input

Create tests for bad magic, unsupported version, reserved flags, unknown type, unsigned length exceeding max, incomplete payload, multiple frames in one chunk, and channel close mid-frame. For each case, document whether the decoder rejects immediately, waits for more data, or emits a message.

### 16.5. Exercise E — measure backpressure

Simulate a slow-reading client and send many DATA responses. Measure pending outbound bytes, channel writability, memory, in-flight requests, and p99. Add bounded queues and a reject/defer policy. Explain why even a valid header length can cause resource exhaustion if the system does not bound backlogs.

### 16.6. Self-check questions

1. Does TCP preserve boundaries between `write()` calls?
2. What does magic help detect, and what does it not guarantee?
3. At what point must version be validated relative to parsing the payload?
4. How do type and version differ in responsibility?
5. Is `PayloadLength` in the example measured in bytes or characters?
6. Why must an unsigned 32-bit length be read as `long` in Java?
7. Why check max payload before casting, adding, or allocating?
8. Should reserved flags be silently ignored in v1?
9. Does Request ID alone guarantee exactly-once execution?
10. How does an unknown version differ from an unknown type?
11. Should a magic mismatch automatically scan ahead to the next magic?
12. Why is `ByteToMessageDecoder` suited to TCP streams?
13. When payload bytes are insufficient, what must the decoder do with `readerIndex`?
14. Why must decoder output created with `readRetainedSlice()` be released downstream?
15. How does `MessageToMessageDecoder` auto-releasing input affect a `ByteBuf` payload?
16. Where must the encoder sit for `ctx.writeAndFlush()` from a business handler to pass through it?
17. Where should the TLS handler sit relative to the application framing decoder?
18. Do UDP datagrams require cumulation like TCP?
19. How do you prevent a valid but huge length field from causing DoS?
20. Why does `EmbeddedChannel` not replace TLS/socket/load integration tests?

**Conclusion:** A good application header clearly specifies **magic, version, type, flags, payload length, and request ID** along with byte order, limits, and error policy. The decoder must validate headers in a safe order, read unsigned lengths with the right type, distinguish incomplete from malformed frames, and emit a frame only when all bytes are present. When implementing in Netty, separate framing from message parsing and business logic, place codecs and TLS in the right order, manage `ByteBuf` ownership and backpressure, and verify the protocol using `EmbeddedChannel` alongside integration tests. A header is a contract between two peers; it is safe only when both sides enforce the exact same contract.
