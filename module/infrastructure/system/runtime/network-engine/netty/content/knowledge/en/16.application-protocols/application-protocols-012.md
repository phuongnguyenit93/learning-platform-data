# Wire Format Documentation and Verification Test Vectors

> **Chapter:** Application Protocols  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Write a wire format specification precise enough for independent clients and servers to implement compatibly, while building hex verification vectors for encoders, decoders, and invalid data.

An application protocol works reliably only when both endpoints interpret the same byte sequence in the exact same way. Java field names, DTO classes, or internal JSON shapes do not automatically define a network protocol. The specification must state **byte order, field widths, endianness, how length is calculated, flag meanings, bounds, versioning, error rules, and message boundaries**. If documentation only says "send a request and the server replies," two independent implementations can still fail to interoperate.

This lesson belongs to **RUNTIME_NETWORK_ENGINE_NETTY**: building asynchronous network clients and servers with EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf/reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding EventLoop blocking. We will specify a compact binary protocol, craft visually inspectable hex test vectors, and implement that exact contract in Netty encoders and decoders.

**Learning outcomes:**

1. Distinguish internal application data models from the actual **wire format** sent over the network.
2. Write field tables specifying offsets, widths, byte order, valid ranges, and validation rules.
3. Define frame boundaries, request/response correlation, flags, versions, and payload semantics.
4. Build verification vectors for valid, malformed, truncated, and concatenated frames.
5. Test encoders and decoders byte-for-byte with **EmbeddedChannel**.
6. Handle ByteBuf ownership, protocol errors, timeouts, TLS, and controlled version evolution.

## 1. Wire format is a contract between two processes

A wire format defines **how data is represented on the wire**. It is independent of class names, variable names, and in-memory layouts of any specific implementation.

For example, the same request might be represented in Java by a class:

~~~java
final class DataRequest {
    long requestId;
    byte[] payload;
}
~~~

Yet the protocol must answer concrete questions:

- At which byte offset does Request ID sit? How wide is it?
- Are integers encoded big-endian or little-endian?
- Does payload length count only the payload or include the header?
- When two messages are concatenated back-to-back, how does the decoder find where one ends?
- Which version is the client speaking? How does the server handle unsupported versions?
- Should undefined flag bits be ignored or rejected?
- Is an empty payload valid?
- Which request does a response correlate with?
- Can an invalid frame be skipped to continue, or must it close the Channel?

Without agreement on every answer, two implementations can both "read properly" per their own code while interpreting different values.

### A failure example from undefined byte order

The integer 1,024 can be encoded as:

~~~text
Big-endian:    00 00 04 00
Little-endian: 00 04 00 00
~~~

If the client writes little-endian while the server reads big-endian, the server reads a vastly larger or invalid value. A wire format must lock down byte order once, independent of machine or language defaults.

## 2. Distinguishing protocol, message schema, and transport

| Component | Question answered | Example |
| --- | --- | --- |
| **Transport** | Over what mechanism do bytes/messages travel? | TCP stream, UDP datagram |
| **Framing** | How is one message split from the byte stream? | Length-prefix, delimiter, fixed length |
| **Wire format** | How is each field encoded into bytes? | Magic, version, type, requestId, payloadLength |
| **Message schema** | What business structure does the payload hold? | JSON, Protobuf, TLV, opaque bytes |
| **Application semantics** | How must both peers behave? | DATA requires ACK, request ID correlates responses |
| **Security profile** | How are peers authenticated and data protected? | TLS, mTLS, MAC, authorization |

These layers relate closely without replacing one another. TCP provides a reliable ordered byte stream within a connection, not message boundaries. TLS protects the session as configured, without defining `requestId` or ACK semantics. JSON structures payloads, yet still requires framing over TCP.

## 3. Sample protocol specification: NT/1

We define an educational protocol named **NT/1**. Every frame begins with a fixed 13-byte header, followed by a payload whose length is declared in the header.

~~~text
+--------+---------+------+----------+----------------+----------------+
| Magic  | Version | Type | Flags    | Request ID     | Payload Length |
| 2 byte | 1 byte  | 1 B  | 1 byte   | 4 bytes        | 4 bytes        |
+--------+---------+------+----------+----------------+----------------+
| Payload (0..4096 bytes)                                             |
+--------------------------------------------------------------------+
~~~

**Total frame length = 13 + Payload Length**.

NT/1 design decisions:

- Byte order for all multi-byte numbers: **big-endian**.
- Fixed magic: **0x4E 0x54**, ASCII characters `NT`.
- Current version: **0x01**.
- Request ID: unsigned 32-bit, represented in Java as `long`; value `0` is reserved and invalid in this version.
- Payload length: unsigned 32-bit on the wire, though NT/1 implementations accept only 0 through **4,096 bytes** before casting to `int`.
- Individual frames carry no separate checksum. TCP checks transmission errors at the transport layer; if protection against active adversaries is required, use TLS or an application-layer MAC.
- TCP permits multiple consecutive frames in one stream; if NT/1 runs over UDP, each datagram must hold exactly one complete frame.

### Why omit a checksum from NT/1?

A plain checksum catches some accidental faults without stopping intentional tampering. TCP already has a transport checksum, while TLS provides record integrity/authentication when properly configured. NT/1 keeps its wire format compact to focus on versioning, correlation, lengths, and framing. If a production protocol needs an application checksum, explicitly specify the algorithm, width, byte order, covered byte range, and standard test vectors—never add fields unilaterally in one implementation.

## 4. Field offset and width table

Offsets count from the first byte of the frame, starting at 0.

| Field | Offset | Size | Wire representation | Rules |
| --- | ---: | ---: | --- | --- |
| **magic** | 0 | 2 | unsigned 16-bit, big-endian | Must equal `0x4E54` |
| **version** | 2 | 1 | unsigned 8-bit | Must equal `1` |
| **type** | 3 | 1 | unsigned 8-bit | `0x01`, `0x02`, `0x03`, or `0x7F` |
| **flags** | 4 | 1 | bit field | Only bits 0 and 1 are defined |
| **requestId** | 5 | 4 | unsigned 32-bit, big-endian | Non-zero |
| **payloadLength** | 9 | 4 | unsigned 32-bit, big-endian | `0..4096`; constrained by type |
| **payload** | 13 | N | N opaque bytes | Exactly `payloadLength` bytes |

~~~text
Byte offset
00 01 | 02 | 03 | 04 | 05 06 07 08 | 09 10 11 12 | 13 ...
MAGIC | VER|TYPE|FLAG| REQUEST ID | PAYLOAD LEN | PAYLOAD
<----- 2 ----><1><1><1><---- 4 ----><---- 4 ----><-- N -->
~~~

**Never use signed `int` to accept arbitrary `payloadLength` values prior to validation.** When reading an unsigned 32-bit field from ByteBuf, Netty's `getUnsignedInt` returns a `long`. Verify it does not exceed 4,096 before casting to `int`. Casting beforehand turns huge values negative or wraps them, breaking size guards and causing out-of-bounds allocations/reads.

### Fixed header length does not mean fixed frame length

The header is always 13 bytes; total frame size ranges from 13 to 4,109 bytes. The decoder must wait for 13 bytes before reading the header, then wait for `payloadLength` bytes before emitting a message.

## 5. Message types and business semantics

| Type | Name | Direction | Payload | Purpose |
| ---: | --- | --- | --- | --- |
| `0x01` | **HELLO** | Request | 1..128 bytes UTF-8 | Declares client name when starting session |
| `0x02` | **DATA** | Request | 1..4096 opaque bytes | Sends application data |
| `0x03` | **ACK** | Response | Empty | Confirms request was accepted/processed per service semantics |
| `0x7F` | **ERROR** | Response | 2..256 bytes | 16-bit error code + UTF-8 message |

**ACK in this example means the server finished this demo application's synchronous processing step.** It is not merely a TCP ACK, nor does it guarantee durable persistence unless the service explicitly specifies durability. For durable workflows, ACK must be sent only after committing per the published contract.

### Per-type payload rules

- **HELLO:** valid UTF-8, 1 to 128 bytes after encoding; cannot be empty.
- **DATA:** opaque bytes, 1 to 4,096 bytes; application does not assume UTF-8 by default.
- **ACK:** payload must be empty.
- **ERROR:** first two bytes are an unsigned 16-bit big-endian `errorCode`; remainder is an optional UTF-8 message. Total payload max 256 bytes.
- UTF-8 payloads must use strict UTF-8 validation if semantics require rejecting malformed byte sequences; never assume default String decoders report errors.

## 6. Flags and correlation IDs

NT/1 defines:

| Bit | Mask | Name | Meaning |
| ---: | ---: | --- | --- |
| 0 | `0x01` | RESPONSE | Frame is a response |
| 1 | `0x02` | FINAL | Response is the final outcome of the request |
| 2..7 | `0xFC` | Reserved | Must equal 0 in version 1 |

Rules:
- HELLO and DATA requests must carry **flags = `0x00`**.
- ACK and ERROR responses must carry **flags = `0x03`** (`RESPONSE + FINAL`).
- Never accept reserved bits; never silently ignore them, or different versions may diverge on interpretation.
- ACK/ERROR must reuse the original request's **`requestId`**.
- `requestId` must be non-zero; clients must not reuse IDs still in flight within the same session.
- If a response carries an unknown or timed-out `requestId`, the client applies its unmatched-response policy (metrics, controlled discard, or closing the session per protocol).

### Sample error codes

| Code | Name | Meaning |
| ---: | --- | --- |
| `0x0001` | `BAD_REQUEST` | Invalid payload or request semantics |
| `0x0002` | `UNSUPPORTED_TYPE` | Unsupported message type |
| `0x0003` | `OVERLOADED` | Server rejected due to quota/backpressure |
| `0x0004` | `INTERNAL_ERROR` | Internal processing failure without leaking sensitive details |

ERROR must never return stack traces or internal server details in its payload. Log full details server-side with the correlation ID, while sending only safe error codes and messages to clients.

## 7. Framing rules over TCP and UDP

**TCP:** The decoder reads the 13-byte header, extracts `payloadLength`, and waits until `13 + payloadLength` bytes are available. After emitting one frame, if more bytes remain in cumulation, the decoder keeps parsing the next frame. A single `channelRead` can emit 0, 1, or multiple frames.

**UDP:** Each `DatagramPacket` carries one datagram. When NT/1 runs over UDP, each datagram must hold exactly one complete frame: total readable bytes must equal `13 + payloadLength`. Never merge two datagrams into one frame and never accept multiple frames in one datagram unless the spec explicitly defines batching. Beyond the 4,096 max payload, real deployments should enforce smaller limits to prevent IP fragmentation and respect path MTU.

~~~text
TCP stream:
[frame A][frame B][frame C]
     ^ read boundaries can fall anywhere

UDP:
Datagram 1 = [one complete frame]
Datagram 2 = [one complete frame]
~~~

**Never apply identical assumptions to both transports.** TCP framing needs cumulation; UDP requires validating size and content independently per datagram.

## 8. Canonical valid test vectors

The vectors below serve as reference fixtures for testing encoders and decoders. Each byte is written as two hex digits separated by spaces. NT/1 has no checksum trailer.

### V1 — HELLO request

- Version: 1
- Type: HELLO (`0x01`)
- Flags: 0
- Request ID: 1
- Payload: UTF-8 string **netty** (5 bytes)
- Payload length: 5
- Total frame length: 18 bytes

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
~~~

Breakdown by offset:

~~~text
4E 54       magic = NT
01          version = 1
01          type = HELLO
00          flags = none
00 00 00 01 requestId = 1
00 00 00 05 payloadLength = 5
6E 65 74 74 79 = "netty"
~~~

### V2 — DATA request with binary payload

- Type: DATA (`0x02`), flags 0.
- Request ID: `0x01020304`.
- Payload: `DE AD BE EF`.
- Payload length: 4; total frame length 17 bytes.

~~~text
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

### V3 — Empty ACK response

- Type: ACK (`0x03`).
- Flags: `0x03` (`RESPONSE + FINAL`).
- Request ID: `0x01020304`.
- Payload length: 0; total frame length 13 bytes.

~~~text
4E 54 01 03 03 01 02 03 04 00 00 00 00
~~~

### V4 — ERROR response

- Type: ERROR (`0x7F`).
- Flags: `0x03`.
- Request ID: 7.
- Payload: `errorCode` `0x0003` (`OVERLOADED`) + UTF-8 **busy**.
- Payload length: 6; total frame length 19 bytes.

~~~text
4E 54 01 7F 03 00 00 00 07 00 00 00 06 00 03 62 75 73 79
~~~

### Vector V5 — Two concatenated frames in one TCP stream

V5 concatenates V1 and V2 directly with no delimiter between them:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

The decoder must emit **HELLO(requestId=1)** followed by **DATA(requestId=0x01020304)** in exact order. These are two independent requests, not a request/response pair.

## 9. Invalid and boundary test vectors

A comprehensive test suite needs both accepted and rejected vectors. Every negative vector must state the **rejection reason** and which layer holds enough information to decide.

| ID | Hex bytes | Expected outcome |
| --- | --- | --- |
| **N1** | `00 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79` | Wrong magic |
| **N2** | `4E 54 02 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79` | Unsupported version |
| **N3** | `4E 54 01 02 80 00 00 00 01 00 00 00 00` | Non-zero reserved flag |
| **N4** | `4E 54 01 04 00 00 00 00 01 00 00 00 00` | Undefined type |
| **N5** | `4E 54 01 02 00 00 00 00 00 00 00 00 01 41` | Zero Request ID |
| **N6** | `4E 54 01 02 00 00 00 00 01 00 00 10 01` | Payload length = 4,097, exceeds max |
| **N7** | `4E 54 01 03 03 00 00 00 01 00 00 00 01 41` | ACK with payload, invalid |
| **N8** | `4E 54 01 01 00 00 00 00 01 00 00 00 00` | Empty HELLO, invalid |
| **N9** | `4E 54 01 02 00 00 00 00 01 00 00 00 04 DE AD` | DATA declares 4 bytes but only 2 arrive before EOF |

### Vector N10 — ERROR payload exceeding per-type limit

ERROR permits only 2 to 256 payload bytes. The header below declares 257 bytes:

~~~text
4E 54 01 7F 03 00 00 00 01 00 00 01 01
~~~

The decoder can reject immediately once the header arrives, without waiting for 257 payload bytes. This demonstrates **type-specific length validation**: even though 257 is below the global max of 4,096, it violates ERROR's type-specific cap.

### Vector N11 — Empty DATA

~~~text
4E 54 01 02 00 00 00 00 01 00 00 00 00
~~~

The header has valid magic, version, type, flags, and requestId, yet DATA requires at least 1 payload byte. The decoder must reject based on type semantics.

### Vector N12 — HELLO exceeding 128 bytes

Header declares payload length 129:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 81
~~~

No payload needs to arrive to detect this violation. Type-specific bounds allow rejection before buffering or allocating content.

### Vector N15 — Maximum unsigned length

~~~text
4E 54 01 02 00 00 00 00 01 FF FF FF FF
~~~

Payload length is **`0xFFFFFFFF`** (4,294,967,295) as unsigned 32-bit. The decoder must read it into a `long`, compare against `MAX_PAYLOAD`, and reject before casting to `int`. Casting first turns the value into `-1` and breaks length validation.

### Vector N13 — Truncated header

~~~text
4E 54 01 02 00 00 00
~~~

Only 7 bytes are present while the header requires 13. While the stream stays open, the decoder waits; when the Channel closes, this is a truncated header.

### Vector N14 — Concatenated V1 and V2 frames

This valid stream joins V1 and V2 verbatim:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

The result must be HELLO with request ID 1 followed by DATA with request ID `0x01020304`. Never wait for a delimiter or merge the two payloads into one message.

### Length inspection matrix

| Case | Header complete? | Payload complete? | Decision |
| --- | --- | --- | --- |
| N13 while TCP open | No | No | Wait for more bytes |
| N13 on TCP close | No | No | Truncated header |
| N9 while TCP open | Yes | Not yet | Wait for more bytes |
| N9 on TCP close | Yes | No | Truncated payload |
| N6 | Yes | No need to wait | Reject immediately for exceeding max |
| N10 | Yes | No need to wait | Reject per ERROR limit |
| N11 | Yes | Length 0 | Reject per DATA semantics |
| V1 | Yes | Yes | Emit HELLO frame |
| N14 | Yes for both | Yes for both | Emit two frames in order |

## 10. State machine and session rules

The wire format defines how to read bytes; the protocol also needs to specify **when each message is valid during a session's lifecycle**.

Minimal NT/1 state machine:

~~~mermaid
stateDiagram-v2
    [*] --> AwaitHello
    AwaitHello --> Active: Valid HELLO
    AwaitHello --> Closed: DATA / ACK / ERROR / invalid frame
    Active --> Active: Valid DATA
    Active --> Closed: duplicate requestId / invalid flags / malformed
    Active --> Closed: EOF or protocol violation
    Closed --> [*]
~~~

Sample session rules:

1. After TCP connect, the client must send the initial HELLO within **5 seconds**.
2. HELLO must have a non-zero `requestId` and a valid UTF-8 payload.
3. The server replies ACK with the matching `requestId` after accepting HELLO.
4. After HELLO, the client can send DATA; each `requestId` must be unique among in-flight requests in the session.
5. The server replies ACK after completing the protocol-defined processing step; under overload, it may reply `ERROR/OVERLOADED`.
6. The client accepts ACK/ERROR only matching a pending `requestId`; unknown responses are metered and handled per policy.
7. If a client reuses a `requestId` already in flight, the server rejects or closes the session per published policy.
8. On timeout, the client drops the pending correlation entry; if a late response arrives, it must never match a newer request.

### Why is requestId insufficient for exactly-once?

Request IDs correlate responses to requests within a session. They do not stop a server from re-executing work when a client reconnects and retries after a timeout. If DATA performs side effects, the protocol needs an **idempotency key**, persisted commit state, and retry rules. Never claim exactly-once semantics solely from a 32-bit `requestId`.

### Timeouts are part of the semantics

- **Handshake timeout:** bounds time waiting for HELLO.
- **Request deadline:** bounds processing/response wait time.
- **Idle timeout:** bounds inactivity per defined read/write rules.
- **Frame completion deadline:** bounds time from header/frame start until all bytes arrive.

These four timeouts serve distinct purposes. A client dripping one byte steadily can evade an idle timeout while violating the frame completion deadline.

## 11. Message class representing an NT/1 frame

Separating header metadata from payload keeps business handlers from reading raw offsets. Because the frame holds a `ByteBuf`, this example extends **`DefaultByteBufHolder`** so payload ownership integrates with Netty reference counting.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.DefaultByteBufHolder;

public final class ProtocolFrame extends DefaultByteBufHolder {
    private final int version;
    private final int type;
    private final int flags;
    private final long requestId;

    public ProtocolFrame(int version, int type, int flags,
                         long requestId, ByteBuf content) {
        super(content);
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, content.readableBytes());
        this.version = version;
        this.type = type;
        this.flags = flags;
        this.requestId = requestId;
    }

    public int version() {
        return version;
    }

    public int type() {
        return type;
    }

    public int flags() {
        return flags;
    }

    public long requestId() {
        return requestId;
    }

    @Override
    public ProtocolFrame copy() {
        return replace(content().copy());
    }

    @Override
    public ProtocolFrame duplicate() {
        return replace(content().duplicate());
    }

    @Override
    public ProtocolFrame retainedDuplicate() {
        return replace(content().retainedDuplicate());
    }

    @Override
    public ProtocolFrame replace(ByteBuf content) {
        return new ProtocolFrame(
            version, type, flags, requestId, content);
    }

    @Override
    public ProtocolFrame retain() {
        super.retain();
        return this;
    }

    @Override
    public ProtocolFrame retain(int increment) {
        super.retain(increment);
        return this;
    }

    @Override
    public ProtocolFrame touch() {
        super.touch();
        return this;
    }

    @Override
    public ProtocolFrame touch(Object hint) {
        super.touch(hint);
        return this;
    }

    @Override
    public String toString() {
        return "ProtocolFrame{version=" + version
            + ", type=" + type
            + ", flags=" + flags
            + ", requestId=" + requestId
            + ", payloadLength=" + content().readableBytes()
            + '}';
    }
}
~~~

**`ProtocolFrame`** is a standalone class. It does not copy the payload upon construction; the constructor takes ownership of the passed `ByteBuf` per caller contract. If the caller needs the original ByteBuf after constructing the frame, the caller must **retain/copy** beforehand and manage its separate reference.

## 12. Shared validation rules for encoder and decoder

If encoder and decoder implement two separate validation routines, they can drift and emit/accept frames violating the spec. Sharing one validation class keeps consistency across:
- Headers read from the network.
- Frames constructed by application code.
- Frames written out to sockets.

~~~java
import io.netty.handler.codec.CorruptedFrameException;

final class ProtocolSpec {
    static final int MAGIC = 0x4E54;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 13;
    static final int MAX_PAYLOAD = 4096;

    static final int TYPE_HELLO = 0x01;
    static final int TYPE_DATA = 0x02;
    static final int TYPE_ACK = 0x03;
    static final int TYPE_ERROR = 0x7F;

    static final int FLAG_RESPONSE = 0x01;
    static final int FLAG_FINAL = 0x02;
    static final int RESPONSE_FINAL = FLAG_RESPONSE | FLAG_FINAL;

    private ProtocolSpec() {
    }

    static void validateHeader(
            int version, int type, int flags,
            long requestId, long payloadLength) {

        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version);
        }
        if (requestId <= 0 || requestId > 0xffff_ffffL) {
            throw new CorruptedFrameException(
                "requestId must be unsigned non-zero 32-bit");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Payload length outside global limit: " + payloadLength);
        }

        switch (type) {
            case TYPE_HELLO:
                if (flags != 0 || payloadLength < 1
                        || payloadLength > 128) {
                    throw new CorruptedFrameException(
                        "Invalid HELLO flags or payload length");
                }
                break;
            case TYPE_DATA:
                if (flags != 0 || payloadLength < 1
                        || payloadLength > MAX_PAYLOAD) {
                    throw new CorruptedFrameException(
                        "Invalid DATA flags or payload length");
                }
                break;
            case TYPE_ACK:
                if (flags != RESPONSE_FINAL || payloadLength != 0) {
                    throw new CorruptedFrameException(
                        "ACK must be final response with empty payload");
                }
                break;
            case TYPE_ERROR:
                if (flags != RESPONSE_FINAL || payloadLength < 2
                        || payloadLength > 256) {
                    throw new CorruptedFrameException(
                        "Invalid ERROR flags or payload length");
                }
                break;
            default:
                throw new CorruptedFrameException(
                    "Unknown message type: " + type);
        }
    }
}
~~~

Validation must run before casting `payloadLength` from `long` to `int`, before allocating, and before consuming the header. UTF-8 rules for HELLO and ERROR belong in payload parsing; the framing decoder must not decode arbitrary bytes into Strings that silently replace invalid sequences.

## 13. Netty decoder: peek headers without moving indices until complete

**`ProtocolFrameDecoder`** extends **`ByteToMessageDecoder`**, instantiated per Channel because cumulation is per-stream state. The decoder calls **`skipBytes`/`readRetainedSlice`** only once a complete frame is available.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedByte(start + 4);
        long requestId = in.getUnsignedInt(start + 5);
        long payloadLength = in.getUnsignedInt(start + 9);

        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid NT/1 magic");
        }

        // Validate global/type-specific length before casting or waiting for body.
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, payloadLength);

        long totalLength = ProtocolSpec.HEADER_BYTES + payloadLength;
        if (in.readableBytes() < totalLength) {
            return; // Header valid, payload incomplete; keep readerIndex unchanged.
        }

        in.skipBytes(ProtocolSpec.HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);

        try {
            out.add(new ProtocolFrame(
                version, type, flags, requestId, payload));
        } catch (RuntimeException | Error failure) {
            // Constructor failed to take ownership cleanly.
            payload.release();
            throw failure;
        }
    }

    @Override
    protected void decodeLast(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) throws Exception {
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                    "Channel closed with an incomplete NT/1 frame");
            }
        }
    }
}
~~~

### Why use getUnsignedInt?

Payload length is unsigned 32-bit. **`getUnsignedInt`** returns `long`, representing `0..4,294,967,295` accurately. Only after **`validateHeader`** confirms it does not exceed 4,096 do we cast to `int` for **`readRetainedSlice`**.

### Why not read the header with readUnsignedShort/readUnsignedInt?

`read*` methods advance `readerIndex`. If you read the header, find the payload incomplete, and return, the next decode attempt would read from the middle of the frame. Peeking via absolute-offset `get*` checks everything first and consumes the exact 13-byte header and payload only once the entire frame has arrived.

### Payload ownership

- **`readRetainedSlice`** preserves access to the payload while the decoder manages/releases cumulation.
- Once **`ProtocolFrame`** is added to `out`, downstream owns the holder.
- If holder creation fails before adding to `out`, the decoder releases the newly retained payload.
- The decoder never manually releases cumulation.
- Downstream handlers that consume it release it; if forwarding or offloading, they hand off or retain per contract.

## 14. Netty encoder: build the exact 13-byte header

The encoder must write fields at the exact published offsets. Use default big-endian `ByteBuf` write APIs; never use `writeIntLE` or reverse bytes manually.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolFrameEncoder
        extends MessageToByteEncoder<ProtocolFrame> {

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ProtocolFrame frame, ByteBuf out) {
        ByteBuf payload = frame.content();
        int payloadLength = payload.readableBytes();

        // Revalidate because content may have mutated after construction.
        ProtocolSpec.validateHeader(
            frame.version(), frame.type(), frame.flags(),
            frame.requestId(), payloadLength);

        out.writeShort(ProtocolSpec.MAGIC);
        out.writeByte(frame.version());
        out.writeByte(frame.type());
        out.writeByte(frame.flags());
        out.writeInt((int) frame.requestId());
        out.writeInt(payloadLength);
        out.writeBytes(
            payload, payload.readerIndex(), payloadLength);
    }
}
~~~

**`MessageToByteEncoder`** manages accepted input messages and releases the holder after encoding per its contract. Callers that handed **`ProtocolFrame`** into the outbound pipeline must not release it again in a listener. If `encode` throws an exception, Netty fails the write Future and still handles the holder per encoder contract.

### Why use readableBytes instead of capacity?

A payload can be a slice or duplicate whose backing capacity exceeds the active readable bytes. The wire format must write exact **`readableBytes()`** starting at **`readerIndex()`**. Using `capacity` risks transmitting uninitialized bytes or data outside the logical payload.

## 15. Business handler and sample pipeline

The handler below demonstrates a minimal state machine:
- Accepts HELLO exactly once.
- Accepts DATA after HELLO.
- Replies ACK with the same `requestId`.
- Rejects client-sent ACK/ERROR arriving on the server's request path.
- Requires valid UTF-8 in HELLO.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class ProtocolApplicationHandler
        extends SimpleChannelInboundHandler<ProtocolFrame> {
    private boolean helloAccepted;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ProtocolFrame frame) {
        if (frame.type() == ProtocolSpec.TYPE_HELLO) {
            if (helloAccepted) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "HELLO already completed");
                return;
            }

            String clientName = decodeUtf8Strict(frame.content());
            if (clientName == null) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "Invalid UTF-8 in HELLO");
                return;
            }

            helloAccepted = true;
            System.out.println("HELLO from " + clientName);
            sendAck(ctx, frame.requestId());
            return;
        }

        if (frame.type() == ProtocolSpec.TYPE_DATA) {
            if (!helloAccepted) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "HELLO required before DATA");
                return;
            }

            // Replace with non-blocking business processing.
            // ACK indicates this synchronous demo step finished.
            processData(frame.content());
            sendAck(ctx, frame.requestId());
            return;
        }

        // ACK/ERROR are responses; demo server rejects them as requests.
        ctx.close();
    }

    private static String decodeUtf8Strict(ByteBuf bytes) {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            return decoder.decode(bytes.nioBuffer(
                bytes.readerIndex(), bytes.readableBytes())).toString();
        } catch (CharacterCodingException invalid) {
            return null;
        }
    }

    private static void processData(ByteBuf payload) {
        // Demo reads only; never retains payload past callback return.
        long checksum = 0;
        for (int i = payload.readerIndex(); i < payload.writerIndex(); i++) {
            checksum += payload.getUnsignedByte(i);
        }
        System.out.println("Processed bytes, sum=" + checksum);
    }

    private static void sendAck(ChannelHandlerContext ctx, long requestId) {
        ProtocolFrame ack = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_ACK,
            ProtocolSpec.RESPONSE_FINAL,
            requestId,
            Unpooled.EMPTY_BUFFER);

        ctx.writeAndFlush(ack)
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    future.channel().close();
                }
            });
    }

    private static void sendError(
            ChannelHandlerContext ctx, long requestId,
            int errorCode, String message) {
        byte[] text = message.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.buffer(2 + text.length);
        payload.writeShort(errorCode);
        payload.writeBytes(text);

        ProtocolFrame error = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_ERROR,
            ProtocolSpec.RESPONSE_FINAL,
            requestId,
            payload);

        ctx.writeAndFlush(error)
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Protocol error: " + cause);
        ctx.close();
    }
}
~~~

**`processData`** is a synchronous demo method reading the payload only during the callback. For DB, HTTP, or heavy CPU work, offload to a bounded executor; retain/copy payload per reference-count ownership, cap in-flight bytes, and return results to the Channel's executor. Never block the EventLoop with `Future.sync()`.

### TCP pipeline

~~~java
child.pipeline()
    .addLast("frameDecoder", new ProtocolFrameDecoder())
    .addLast("frameEncoder", new ProtocolFrameEncoder())
    .addLast("application", new ProtocolApplicationHandler());
~~~

Inbound flows from decoder to application. Outbound from application flows backward through encoder to transport. **This order is intentional**: the encoder must precede the application handler in pipeline order because outbound travels from Tail toward Head.

### Abbreviated server bootstrap

~~~java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                channel.pipeline()
                    .addLast("frameDecoder", new ProtocolFrameDecoder())
                    .addLast("frameEncoder", new ProtocolFrameEncoder())
                    .addLast("application", new ProtocolApplicationHandler());
            }
        });

    Channel server = bootstrap.bind("127.0.0.1", 9001)
                              .sync().channel();
    server.closeFuture().sync();
} finally {
    boss.shutdownGracefully().syncUninterruptibly();
    workers.shutdownGracefully().syncUninterruptibly();
}
~~~

This bootstrap snippet is illustrative code for a `main` method; import the matching Netty bootstrap, transport, channel, and EventLoop classes. **`sync()` must be called only on the startup thread**, never inside EventLoop callbacks.

**Limitations of the demo handler:** DATA is handled synchronously, so the example neither maintains an in-flight `requestId` table nor enforces the 5-second handshake deadline. A production server processing asynchronously must bound pending requests/bytes, track active `requestId`s, reject duplicate IDs, and clean up entries when response writes complete, time out, or the Channel closes. The HELLO timer must also be canceled when HELLO succeeds or the session ends.

## 16. Helper converting hex vectors to byte[] and encoder tests

Hex vectors must be converted to `byte[]` via a single strict test helper. The helper must never silently skip invalid hex characters, because a typo in test data must fail the test immediately.

~~~java
final class Nt1TestVectors {
    private Nt1TestVectors() {
    }

    static byte[] hex(String text) {
        String normalized = text.replaceAll("\\s+", "");
        if ((normalized.length() & 1) != 0) {
            throw new IllegalArgumentException("Hex must contain pairs of digits");
        }

        byte[] result = new byte[normalized.length() / 2];
        for (int i = 0; i < result.length; i++) {
            int high = Character.digit(normalized.charAt(i * 2), 16);
            int low = Character.digit(normalized.charAt(i * 2 + 1), 16);
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("Invalid hex at byte " + i);
            }
            result[i] = (byte) ((high << 4) | low);
        }
        return result;
    }
}
~~~

Tests below call **`Nt1TestVectors.hex(...)`** directly; you may statically import this method within the same package for brevity.

### Test V1: encoder must emit exact wire bytes

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolWireVectorTest {
    @Test
    void encodesHelloExactlyAsV1() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame hello = new ProtocolFrame(
            1, 0x01, 0, 1,
            Unpooled.copiedBuffer("netty", StandardCharsets.UTF_8));

        try {
            assertTrue(channel.writeOutbound(hello));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 01 00 00 00 00 01 00 00 00 05 "
                      + "6E 65 74 74 79"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void encodesDataExactlyAsV2() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame data = new ProtocolFrame(
            1, 0x02, 0, 0x01020304L,
            Unpooled.wrappedBuffer(new byte[] {
                (byte) 0xDE, (byte) 0xAD, (byte) 0xBE, (byte) 0xEF
            }));

        try {
            assertTrue(channel.writeOutbound(data));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 02 00 01 02 03 04 00 00 00 04 "
                      + "DE AD BE EF"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void encodesEmptyAckExactlyAsV3() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame ack = new ProtocolFrame(
            1, 0x03, 0x03, 0x01020304L, Unpooled.EMPTY_BUFFER);

        try {
            assertTrue(channel.writeOutbound(ack));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 03 03 01 02 03 04 00 00 00 00"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Test V4: ERROR response and big-endian error code

The ERROR payload contains a 2-byte error code followed by a UTF-8 message:

~~~java
@Test
void encodesOverloadedErrorExactlyAsV4() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameEncoder());

    ByteBuf payload = Unpooled.buffer(6);
    payload.writeShort(0x0003);
    payload.writeBytes("busy".getBytes(StandardCharsets.UTF_8));

    ProtocolFrame error = new ProtocolFrame(
        1, 0x7F, 0x03, 7, payload);

    try {
        assertTrue(channel.writeOutbound(error));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertArrayEquals(
                Nt1TestVectors.hex("4E 54 01 7F 03 00 00 00 07 00 00 00 06 "
                  + "00 03 62 75 73 79"),
                ByteBufUtil.getBytes(encoded));
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

**Key verification:** error code **`0x0003`** is encoded as **`00 03`**. Writing it little-endian would produce **`03 00`**, which the test vector catches.

## 17. Testing the decoder against canonical vectors

Encoder and decoder must agree, yet an internal round-trip test alone is not enough: if both share a symmetric byte-order bug, the round trip still passes. Therefore, decoder tests must consume **independent hex vectors** documented in the specification.

~~~java
@Test
void decodesV1FromCanonicalBytes() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
            Nt1TestVectors.hex("4E 54 01 01 00 00 00 00 01 00 00 00 05 "
              + "6E 65 74 74 79")));

        ProtocolFrame frame = channel.readInbound();
        assertNotNull(frame);
        try {
            assertEquals(1, frame.version());
            assertEquals(0x01, frame.type());
            assertEquals(0, frame.flags());
            assertEquals(1L, frame.requestId());
            assertEquals("netty",
                frame.content().toString(StandardCharsets.UTF_8));
        } finally {
            frame.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

### Test V5: two concatenated frames

V5 in the vector suite is two independent requests V1 and V2 concatenated back-to-back. The decoder must emit two holders in order:

~~~java
@Test
void decodesTwoConcatenatedFramesInOrder() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf stream = Unpooled.wrappedBuffer(Nt1TestVectors.hex(
        "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
      + "6E 65 74 74 79 "
      + "4E 54 01 02 00 01 02 03 04 00 00 00 04 "
      + "DE AD BE EF"));

    try {
        assertTrue(channel.writeInbound(stream));

        ProtocolFrame hello = channel.readInbound();
        ProtocolFrame data = channel.readInbound();
        assertNotNull(hello);
        assertNotNull(data);
        try {
            assertEquals(0x01, hello.type());
            assertEquals(1L, hello.requestId());
            assertEquals("netty",
                hello.content().toString(StandardCharsets.UTF_8));

            assertEquals(0x02, data.type());
            assertEquals(0x01020304L, data.requestId());
            assertArrayEquals(
                new byte[] {(byte) 0xDE, (byte) 0xAD,
                            (byte) 0xBE, (byte) 0xEF},
                ByteBufUtil.getBytes(data.content()));
        } finally {
            hello.release();
            data.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This tests **coalescing**. A single `writeInbound` holds two frames, yet the decoder must emit two distinct messages. Order must not swap and payloads must not bleed together.

## 18. Testing fragmentation and coalescing with EmbeddedChannel

A V1 frame is 18 bytes long. The test below splits it into three chunks across boundaries that do not align with fields:

- Chunk 1: 4 bytes, incomplete header.
- Chunk 2: 5 bytes, cumulation reaches 9 bytes, still short of the 13-byte header.
- Chunk 3: remaining bytes, completing both header and payload.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void decodesFrameSplitAcrossHeaderAndPayload() {
        byte[] wire = Nt1TestVectors.hex(
            "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");

        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        try {
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 0, 4))));
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 4, 9))));
            assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 9, wire.length))));

            ProtocolFrame frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(1L, frame.requestId());
                assertEquals("netty",
                    frame.content().toString(StandardCharsets.UTF_8));
            } finally {
                frame.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Fragment buffer ownership moves into the pipeline via **`writeInbound`**; the test does not release them again. The frame returned by **`readInbound`** belongs to the test and must be released after assertions.

## 19. Testing malformed vectors N1–N15

Malformed-header vectors must be rejected immediately once the header arrives, without allocating payloads. Each test creates a fresh `EmbeddedChannel` so decoder state after an exception does not affect subsequent tests.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolInvalidVectorTest {
    private static void assertHeaderRejected(String vector) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(Unpooled.wrappedBuffer(Nt1TestVectors.hex(vector))));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsWrongMagic() {
        assertHeaderRejected(
            "00 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
    }

    @Test
    void rejectsUnsupportedVersion() {
        assertHeaderRejected(
            "4E 54 02 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
    }

    @Test
    void rejectsReservedFlags() {
        assertHeaderRejected(
            "4E 54 01 02 80 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsUnknownType() {
        assertHeaderRejected(
            "4E 54 01 04 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsZeroRequestId() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 00 00 00 00 01 41");
    }

    @Test
    void rejectsOversizedPayloadFromHeader() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 00 00 10 01");
    }

    @Test
    void rejectsAckWithNonEmptyPayload() {
        assertHeaderRejected(
            "4E 54 01 03 03 00 00 00 01 00 00 00 01 41");
    }

    @Test
    void rejectsEmptyHello() {
        assertHeaderRejected(
            "4E 54 01 01 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsErrorPayloadAboveTypeLimit() {
        assertHeaderRejected(
            "4E 54 01 7F 03 00 00 00 01 00 00 01 01");
    }

    @Test
    void rejectsEmptyData() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsHelloAbove128Bytes() {
        assertHeaderRejected(
            "4E 54 01 01 00 00 00 00 01 00 00 00 81");
    }

    @Test
    void rejectsUnsignedLengthBeforeCastingToInt() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 FF FF FF FF");
    }
}
~~~

Vectors N9 and N13 differ from the cases above: the header may be valid, while the body or header is incomplete. While the stream remains open, the decoder waits; only when the Channel closes does it conclude the frame was truncated.

## 20. Testing payloads at the exact maximum limit

Boundary tests must prove a payload of exactly 4,096 bytes is accepted and produces a 4,109-byte total frame. Vectors N6 and N15 prove values exceeding the limit are rejected right from the header.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolMaximumPayloadTest {
    @Test
    void acceptsExactly4096PayloadBytes() {
        byte[] payload = new byte[ProtocolSpec.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 0x5A);

        EmbeddedChannel encoder =
            new EmbeddedChannel(new ProtocolFrameEncoder());
        EmbeddedChannel decoder =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ProtocolFrame data = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_DATA,
            0,
            1,
            Unpooled.wrappedBuffer(payload));

        try {
            assertTrue(encoder.writeOutbound(data));
            ByteBuf wire = encoder.readOutbound();
            assertNotNull(wire);
            assertEquals(ProtocolSpec.HEADER_BYTES + payload.length,
                wire.readableBytes());

            // Ownership of wire transfers to decoder.
            assertTrue(decoder.writeInbound(wire));
            ProtocolFrame decoded = decoder.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals(ProtocolSpec.MAX_PAYLOAD,
                    decoded.content().readableBytes());
                assertArrayEquals(payload,
                    io.netty.buffer.ByteBufUtil.getBytes(decoded.content()));
            } finally {
                decoded.release();
            }
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

## 21. Testing truncated frames on TCP close

~~~java
@Test
void rejectsTruncatedPayloadOnEndOfStream() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    // DATA requestId=1, declares 4 bytes but only DE AD arrives.
    ByteBuf partial = Unpooled.wrappedBuffer(Nt1TestVectors.hex(
        "4E 54 01 02 00 00 00 00 01 00 00 00 04 DE AD"));

    try {
        assertFalse(channel.writeInbound(partial));
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void rejectsTruncatedHeaderOnEndOfStream() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
            Nt1TestVectors.hex("4E 54 01 02 00 00 00"))));
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

In some `EmbeddedChannel`/Netty setups, errors in `decodeLast` may surface via the pipeline exception handler rather than escaping directly from `finish`. If your test harness routes exceptions that way, attach a handler capturing **`CorruptedFrameException`** and assert the error was observed. Verify that **no spurious frame is emitted**, the Channel ends, and cumulation is freed.

## 22. Testing type-specific semantics and UTF-8

The framing decoder validates headers and lengths; it must not assume all payload bytes are UTF-8. The application layer must validate content per type.

~~~java
@Test
void helloPayloadMustBeValidUtf8() {
    ByteBuf invalidUtf8 = Unpooled.wrappedBuffer(
        new byte[] {(byte) 0xC3, (byte) 0x28});

    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    try {
        assertThrows(CharacterCodingException.class, () ->
            decoder.decode(invalidUtf8.nioBuffer()));
    } finally {
        invalidUtf8.release();
    }
}
~~~

In production tests, place buffer releases in `finally` so buffers are freed even if an assertion fails. This test demonstrates a HELLO payload; DATA carries opaque bytes and does not require UTF-8. ERROR carries a 2-byte `errorCode` before its UTF-8 message.

Additional semantic checks:
- HELLO is valid only in **`AwaitHello`** state.
- DATA is valid only after HELLO.
- ACK/ERROR are valid only in the response direction and must match a pending `requestId` on the client.
- ERROR must have at least 2 bytes for `errorCode`.
- Request ID must not collide with an active in-flight request in the same session.
- A response arriving after timeout must never match a new request reusing that ID.

## 23. Versioning and compatibility

NT/1 sets its version byte to `1`. A real protocol must specify **how client and server react to version mismatches** and how the wire format can evolve without causing old clients to misparse data.

### Recommended compatibility rules

- **Changes not affecting wire bytes:** internal implementation updates, allocator tuning, or class refactors can happen without bumping the version.
- **Adding a new message type:** old clients/servers need an explicit rule for unknown types. Current NT/1 rejects unknown types and closes the session; for forward compatibility, design capability/ignore semantics up front.
- **Adding a flag:** never reuse reserved bits within the same version when old clients strictly reject reserved bits. Bump the version or negotiate compatibly.
- **Changing field sizes, byte order, or field meaning:** wire-breaking changes requiring a new version.
- **Increasing payload limits:** ensure older servers do not reject payloads newer clients send; this also requires capability negotiation or a version policy.
- **Changing payload schemas:** either version the payload separately or bump the protocol version, using one consistent mechanism.

### Version mismatch

NT/1 version 1 rejects any other version with **`CorruptedFrameException`** and closes the Channel. Never send a version-1 ERROR when you do not yet know whether the peer understands the current response layout. To negotiate versions, define a handshake preamble/negotiation message with a format invariant across versions.

### Never change the meaning of existing fields

Never reuse an already-published type or flag for a new meaning. Two implementations could both parse cleanly yet execute divergent behaviors—a far more dangerous compatibility failure than an explicit parse error.

## 24. Request IDs, pending Promises, and response correlation in Netty

On the client, each request needs an ID unique among pending requests. You can maintain **`requestId → Promise<ProtocolFrame>`** on the Channel's executor. The write Future and response Promise represent two separate events:

- **`writeFuture`:** Netty completed the write under the transport contract.
- **`responsePromise`:** the client received a valid ACK/ERROR carrying the matching `requestId`.
- Write success does not prove the server committed business logic.
- Response timeout does not prove the server never processed the request; the outcome may be uncertain.

Sketch of client-side correlation:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.concurrent.Promise;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class PendingRequests {
    private final Map<Long, Promise<ProtocolFrame>> pending =
        new HashMap<>();

    Promise<ProtocolFrame> register(
            ChannelHandlerContext ctx, long requestId, long timeoutMillis) {
        Promise<ProtocolFrame> promise = ctx.executor().newPromise();
        if (pending.putIfAbsent(requestId, promise) != null) {
            throw new IllegalStateException("Duplicate in-flight requestId");
        }

        ScheduledFuture<?> timeout;
        try {
            timeout = ctx.executor().schedule(() -> {
                Promise<ProtocolFrame> current = pending.remove(requestId);
                if (current != null) {
                    current.tryFailure(new java.util.concurrent.TimeoutException(
                        "Response deadline exceeded"));
                }
            }, timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException stopping) {
            pending.remove(requestId, promise);
            promise.tryFailure(stopping);
            return promise;
        }

        promise.addListener(done -> timeout.cancel(false));
        return promise;
    }

    void onResponse(ProtocolFrame response) {
        Promise<ProtocolFrame> promise =
            pending.remove(response.requestId());
        if (promise == null) {
            // Unknown or late response: meter/discard per policy.
            return;
        }
        ProtocolFrame retained = response.retain();
        if (!promise.trySuccess(retained)) {
            retained.release();
        }
    }

    void onWriteFailure(long requestId, Throwable cause) {
        Promise<ProtocolFrame> promise = pending.remove(requestId);
        if (promise != null) {
            promise.tryFailure(cause);
        }
    }

    void failAll(Throwable cause) {
        for (Promise<ProtocolFrame> promise : pending.values()) {
            promise.tryFailure(cause);
        }
        pending.clear();
    }
}
~~~

This class is illustrative: all methods touching the map must run on **the same executor** as the handler or be synchronized. When a response is handed into the Promise via **`response.retain()`**, the Promise consumer must release the `ProtocolFrame` when done. Also handle cases where registration succeeds but the write fails synchronously, the Channel becomes inactive, or the executor shuts down; every path must remove the pending entry and cancel the timer.

### Generating request IDs

A 32-bit counter can increment sequentially while skipping `0` and never reusing an ID still in flight. When wrapping from `0xFFFFFFFF` back to `1`, the client must verify the candidate ID is absent from the pending map. Across multiple processes or requests spanning reconnects, `requestId` is not a global idempotency key; a session ID or dedicated business identifier may be needed.

## 25. UDP: each datagram must contain exactly one frame

NT/1 can run over UDP if every datagram carries exactly one complete frame. Never attach the TCP decoder directly to a `DatagramChannel`, because `ByteToMessageDecoder` relies on stream cumulation.

Example checking a `DatagramPacket` before passing the payload to parsing:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.buffer.ByteBuf;

final class Nt1DatagramHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        if (packet.content().readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Datagram lacks full header: drop and meter.
        }

        int index = packet.content().readerIndex();
        ByteBuf content = packet.content();
        int magic = content.getUnsignedShort(index);
        int version = content.getUnsignedByte(index + 2);
        int type = content.getUnsignedByte(index + 3);
        int flags = content.getUnsignedByte(index + 4);
        long requestId = content.getUnsignedInt(index + 5);
        long payloadLength = content.getUnsignedInt(index + 9);
        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid NT/1 datagram magic");
        }
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, payloadLength);
        long expected = ProtocolSpec.HEADER_BYTES + payloadLength;

        if (packet.content().readableBytes() != expected) {
            throw new CorruptedFrameException(
                "Datagram must contain exactly one complete frame");
        }

        // Retain payload so downstream frame outlives packet auto-release.
        ByteBuf payload = content.retainedSlice(
            index + ProtocolSpec.HEADER_BYTES, (int) payloadLength);
        ProtocolFrame frame;
        try {
            frame = new ProtocolFrame(
                version, type, flags, requestId, payload);
        } catch (RuntimeException | Error failure) {
            payload.release();
            throw failure;
        }
        ctx.fireChannelRead(frame);
    }
}
~~~

This handler validates header/length before casting and enforces exactly one frame per datagram. The payload is forwarded as a retained slice; downstream receives ownership of `ProtocolFrame` while `SimpleChannelInboundHandler` auto-releases the inbound `DatagramPacket` after the callback. A production handler still needs rate limits, MTU-based datagram caps, malformed-packet metrics, and UDP-appropriate exception handling.

UDP also has MTU constraints and risks of packet loss, duplication, or reordering. For large payloads, consider TCP or protocol-level fragmentation with sequence/reassembly, fragment caps, and deadlines. Never split a frame across multiple packets without specifying a reassembly wire format.

## 26. Security profile: TLS does not replace validation

Wire formats are untrusted input even inside TLS. Authenticated clients can still have bugs or send oversized payloads, so always validate:

- Magic, version, type, flags, and `requestId`.
- Global payload length and per-type bounds before allocation.
- Strict UTF-8, payload schemas, field counts, nesting depth, and total decoded size.
- State machine: HELLO before DATA, responses in the right direction, and valid `requestId`s.
- Rates, concurrency, timeouts, frame completion deadlines, and byte budgets.

### TLS and pipeline

~~~text
TCP socket
   -> SslHandler
   -> ProtocolFrameDecoder
   -> ProtocolFrameEncoder
   -> ApplicationHandler
~~~

**`SslHandler`** normally sits before the frame decoder inbound to decrypt TLS records into plaintext bytes before framing. Outbound flows backward through the encoder and then `SslHandler` to encrypt before hitting the socket. Verify exact placement against your pipeline and `addLast` ordering; test TLS handshakes and corrupted inputs over real transport.

TLS protects channel confidentiality and integrity as configured; it does not define `requestId`/correlation, stop business-level replay, replace authorization, prevent memory exhaustion from authenticated clients flooding requests, or confirm commit semantics of ACK.

## 27. Testing UDP: exactly one frame per datagram

For UDP, tests must verify datagram boundaries and holder ownership. The handler from section 25 forwards a `ProtocolFrame` down the pipeline using a retained payload, while `SimpleChannelInboundHandler` auto-releases the inbound `DatagramPacket`.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.CorruptedFrameException;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class Nt1DatagramTest {
    @Test
    void parsesOneCompleteFrameFromOneDatagram() {
        InetSocketAddress local =
            new InetSocketAddress("127.0.0.1", 9001);
        InetSocketAddress remote =
            new InetSocketAddress("127.0.0.1", 45000);

        EmbeddedChannel channel =
            new EmbeddedChannel(new Nt1DatagramHandler());

        DatagramPacket packet = new DatagramPacket(
            Unpooled.wrappedBuffer(Nt1TestVectors.hex(
                "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
              + "6E 65 74 74 79")),
            local, remote);

        try {
            assertTrue(channel.writeInbound(packet));

            ProtocolFrame frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(1L, frame.requestId());
                assertEquals("netty",
                    frame.content().toString(StandardCharsets.UTF_8));
            } finally {
                frame.release();
            }
            // After downstream releases retained slice, inbound owner also released.
            assertEquals(0, packet.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsDatagramContainingTrailingBytes() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new Nt1DatagramHandler());
        byte[] frame = Nt1TestVectors.hex(
            "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
        byte[] withTrailing = java.util.Arrays.copyOf(
            frame, frame.length + 1);

        try {
            assertThrows(CorruptedFrameException.class, () ->
                channel.writeInbound(new DatagramPacket(
                    Unpooled.wrappedBuffer(withTrailing),
                    new InetSocketAddress("127.0.0.1", 9001),
                    new InetSocketAddress("127.0.0.1", 45000))));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The second test demonstrates rejecting trailing bytes and asserting **`CorruptedFrameException`**. Datagrams must never silently discard trailing bytes and treat the prefix as a valid frame.

## 28. Testing the application handler's state machine

Codec tests prove bytes parse accurately; they do not prove the application enforces HELLO/DATA ordering or returns ACK/ERROR with the right `requestId`. Use `EmbeddedChannel` with the encoder and application handler to test semantics:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolSessionTest {
    @Test
    void helloThenDataProducesCorrelatedAcks() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ProtocolFrameEncoder(),
            new ProtocolApplicationHandler());

        ProtocolFrame hello = new ProtocolFrame(
            1, ProtocolSpec.TYPE_HELLO, 0, 10,
            Unpooled.copiedBuffer("client-a", StandardCharsets.UTF_8));

        ProtocolFrame data = new ProtocolFrame(
            1, ProtocolSpec.TYPE_DATA, 0, 11,
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3}));

        try {
            assertFalse(channel.writeInbound(hello));
            ByteBuf helloAck = channel.readOutbound();
            assertNotNull(helloAck);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 03 03 00 00 00 0A 00 00 00 00"),
                    io.netty.buffer.ByteBufUtil.getBytes(helloAck));
            } finally {
                helloAck.release();
            }

            assertFalse(channel.writeInbound(data));
            ByteBuf dataAck = channel.readOutbound();
            assertNotNull(dataAck);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 03 03 00 00 00 0B 00 00 00 00"),
                    io.netty.buffer.ByteBufUtil.getBytes(dataAck));
            } finally {
                dataAck.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void dataBeforeHelloReturnsBadRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ProtocolFrameEncoder(),
            new ProtocolApplicationHandler());

        ProtocolFrame data = new ProtocolFrame(
            1, ProtocolSpec.TYPE_DATA, 0, 22,
            Unpooled.wrappedBuffer(new byte[] {0x41}));

        try {
            assertFalse(channel.writeInbound(data));
            ByteBuf error = channel.readOutbound();
            assertNotNull(error);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 7F 03 00 00 00 16 "
                      + "00 00 00 1C "
                      + "00 01 "
                      + "48 45 4C 4C 4F 20 72 65 71 75 69 72 65 64 20 "
                      + "62 65 66 6F 72 65 20 44 41 54 41"),
                    io.netty.buffer.ByteBufUtil.getBytes(error));
            } finally {
                error.release();
            }
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

In the second test, the ERROR payload holds `BAD_REQUEST` code **`00 01`** and UTF-8 message **HELLO required before DATA**. Header payload length is 28 bytes (2-byte error code + 26-byte message). The response preserves requestId 22 from the rejected request. The test verifies the application sends the error and closes the Channel once the write completes.

Never log passwords, tokens, or raw sensitive payloads. Use correlation IDs, error types, sizes, and states for safe observability.

## 29. Organizing an independent verification vector suite

A good test vector suite is independent of the implementation under test. If an encoder produces bytes and the decoder in the same codebase parses them, two symmetric bugs can cancel out and round-trip tests still pass. Canonical vectors must be independently reviewed, documented byte-by-byte, and kept stable across refactors.

### Structure of a verification record

| Property | Meaning | Example |
| --- | --- | --- |
| **vectorId** | Unique identifier, never reused | `NT1-V1` |
| **protocolVersion** | Wire format version | `1` |
| **transport** | TCP stream or UDP datagram | `TCP` |
| **direction** | Request, response, or server-to-client | Client request |
| **wireHex** | Exact byte sequence | V1 |
| **chunks** | Byte splits when testing streams | `[4, 5, 9]` |
| **expectedFrames** | Type, flags, requestId, payload length, and payload | `HELLO, id=1` |
| **expectedOutcome** | Accept, reject, wait-more, or truncated | Accept |
| **expectedError** | Specific protocol error if rejected | `CorruptedFrameException` |
| **ownershipExpectation** | Which messages must be released/forwarded | Test releases decoded holder |
| **notes** | Explains boundaries or intent | Header split after byte 4 |

Test data does not have to be stored as JSON; Markdown tables, hex files, Java fixtures, or test resources all work. What matters is that every implementation consumes **the exact same byte sequences and expected outcomes**, rather than generating expected bytes from the encoder under test.

### Rules for writing hex vectors

- Use uppercase, two hex digits per byte.
- Use spaces or newlines for grouping; whitespace is not part of wire bytes.
- Document total frame and payload lengths.
- Never insert delimiters between two frames in a TCP stream unless the protocol defines delimiters.
- For malformed vectors, state the exact offending byte/field.
- For truncated vectors, record actual received bytes vs. required bytes.
- For fragmentation vectors, record exact chunk offsets rather than vague notes like "send in chunks."
- Never leave ellipses in vectors used by automated tests; vectors must be complete or explicitly marked header-only.

### Current NT/1 vector suite

| ID | Category | Expected | Used to test |
| --- | --- | --- | --- |
| V1 | HELLO request | Accept | Canonical encoder/decoder bytes |
| V2 | DATA request | Accept | Big-endian requestId and binary payload |
| V3 | ACK response | Accept | Response flags and empty payload |
| V4 | ERROR response | Accept | Big-endian error code and UTF-8 message |
| V5/N14 | Two concatenated TCP frames | Two frames in order | Coalescing |
| N1 | Bad magic | Reject | Header validation |
| N2 | Bad version | Reject | Version policy |
| N3 | Reserved flag | Reject | Rejecting undefined bits |
| N4 | Unknown type | Reject | Type registry |
| N5 | `requestId=0` | Reject | Correlation ID |
| N6 | Payload 4,097 bytes | Reject | Global max |
| N7 | ACK with payload | Reject | Type-specific length |
| N8 | Empty HELLO | Reject | Payload semantics |
| N9 | Incomplete body at EOF | Truncated | Cumulation/close |
| N10 | ERROR payload 257 bytes | Reject | Type-specific max |
| N11 | Empty DATA | Reject | Payload semantics |
| N12 | HELLO 129 bytes | Reject | Type-specific max |
| N13 | 7-byte header at EOF | Truncated | Partial header |
| N15 | Length `0xFFFFFFFF` | Reject | Unsigned length before cast |

### Separating encoder, decoder, and semantic tests

- **Encoder test:** object → exact byte sequence. Compare byte-for-byte against independent vectors.
- **Decoder test:** independent vector → expected fields/payload. Never test solely with output from the same module's encoder.
- **Framing test:** feed one vector split into chunks, or concatenate multiple vectors into one stream.
- **Validation test:** invalid vector → specific error, no emitted message, clean teardown.
- **Session test:** valid frame in wrong state or correlation → appropriate response/error.
- **Transport test:** real TCP/UDP sockets, TLS, slow peers, and mid-frame closes.

## 30. Cross-implementation compatibility testing

When client and server are implemented in different languages or versions, run **cross-implementation tests**. One Java encoder should not be the sole source of vectors for a Java decoder; maintain a reviewed canonical fixture suite consumed by all implementations.

### Suggested compatibility matrix

| Client | Server | Checks |
| --- | --- | --- |
| Java Netty 4.1 | Java Netty 4.1 | Baseline |
| Java Netty | Other language implementation | Big-endian, unsigned length, UTF-8 |
| Client version 1 | Server version 1 | Standard compatibility |
| Client version 1 | Newer server version | Published backward compatibility behavior |
| Newer client version | Server version 1 | Explicit rejection or negotiation |
| TCP client | TCP server | Fragmentation/coalescing and EOF |
| UDP client | UDP server | One frame per datagram, trailing bytes rejected |
| TLS client | TLS server | Handshake, certificates, record framing, and protocol framing |

### Differential testing

Run the same vectors through multiple decoders and compare:
- Frame count and order.
- Version/type/flags/requestId.
- Payload length and bytes.
- Specific errors on malformed vectors.
- Channel state after protocol violations.

If one implementation accepts N3 (reserved flag) while another rejects it, that is **protocol divergence** to resolve via the spec and version policy. Never change tests just to force implementations to pass together when their behavior violates the wire contract.

### Golden vectors must be independently reviewed

For numeric fields, compute expected bytes by hand for small values or via a minimal independent reference implementation. For complex payloads, store reviewed byte sequences alongside schema docs. When changing the spec:
1. Introduce a new version or document compatibility changes explicitly.
2. Add new vectors.
3. Preserve legacy vectors to verify backward compatibility.
4. Update expected outcomes per implementation.
5. Never silently alter legacy vectors to hide regressions.

## 31. Wire format and vector suite review checklist

Before shipping a protocol or codec, verify:

1. Are transport, framing, and wire format explicitly defined?
2. Do magic/version/type/flags/requestId/payloadLength have exact offsets and widths?
3. Is byte order locked down for every multi-byte field?
4. Does length measure payload only or header too? Does max length include the header?
5. Are unsigned lengths read into wide types and validated before casting/allocating?
6. Does every type specify payload min/max and semantics?
7. Are policies clear for reserved bits, unknown types, and unknown versions?
8. Are request IDs covered by correlation, wrap/reuse, and timeout rules?
9. Does ACK define precisely what has completed?
10. Are UTF-8, binary payloads, error codes, and auxiliary fields strictly encoded?
11. Are TCP fragmentation/coalescing, incomplete frames, and EOF tested?
12. Does UDP enforce one frame per datagram and MTU bounds?
13. Do encoder tests compare exact bytes against independent vectors?
14. Do decoder tests consume independent vectors rather than relying solely on encoder round trips?
15. Do vectors cover valid, malformed, oversized, truncated, reserved-flag, and unsigned-overflow cases?
16. Is ByteBuf ownership released/forwarded/retained properly across all branches?
17. Are the state machine, request correlation, and late responses tested?
18. Are cross-version, cross-language, and real-transport tests included?
19. Are TLS, authentication, authorization, rate limits, timeouts, and backpressure applied?
20. Do logs and metrics diagnose errors safely without logging sensitive payloads or blocking the EventLoop?

## 32. References and conclusion

- [Netty 4.1 — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, `decode`, `decodeLast`, and TCP stream handling.
- [Netty 4.1 — MessageToByteEncoder](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html): encoding outbound messages to ByteBuf and lifecycle of accepted messages.
- [Netty 4.1 — ByteBufHolder](https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html): holder, `content`, `copy`/`duplicate`, and reference counting.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): in-memory testing of inbound/outbound pipelines.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): length-prefixed framing and frame caps.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS handshakes and record encryption/decryption in pipelines.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release, and leak detection.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): TCP byte stream, sequencing, and transport semantics.
- [RFC 768 — User Datagram Protocol (UDP)](https://www.rfc-editor.org/rfc/rfc768): datagram transport and UDP semantics.

Examples target Netty **4.1.x** and modern Java; align Netty module, JUnit Jupiter, and Java runtime versions with your project. Code snippets illustrate wire contracts and test design; Gradle builds and test execution were not run as part of STEP 4 scope.

**Key takeaway:** A wire format is a byte-level contract between processes. A strong specification defines **offsets, sizes, byte order, lengths, types, flags, versions, `requestId`, payload semantics, and errors**; a strong test suite provides **independent golden vectors** for valid bytes, invalid bytes, fragmentation, coalescing, truncation, and boundaries. In Netty, share validation across encoders and decoders, check unsigned lengths before casting/allocating, keep `readerIndex` intact when frames are incomplete, and transfer ByteBuf ownership cleanly once. **Write Future success does not mean business logic committed**, TCP does not preserve message boundaries, and TLS does not replace validation. Only when wire contracts, state machines, test vectors, and resource rules align can independent clients and servers communicate reliably across versions and transports.
