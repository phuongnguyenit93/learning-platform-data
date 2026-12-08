# Text Frames, Binary Frames, and Payload Encoding

> **Chapter:** WebSocket  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Distinguishing **`TextWebSocketFrame`** and **`BinaryWebSocketFrame`**, choosing contract-compliant payload encoding, handling UTF-8, fragmentation, `ByteBuf`, and Netty testing per RFC 6455.

WebSocket maintains a bidirectional connection after the HTTP Upgrade step. Unlike traditional HTTP request/response, both client and server can proactively send **messages**. Each message is transmitted as **one or more WebSocket frames**. Choosing **Text** or **Binary** determines the meaning of payload bytes at the WebSocket layer—it does **not** automatically dictate the business data structure.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this knowledge connects HTTP/1.1 Upgrade, `EventLoop`, `ChannelPipeline`, `ByteBuf`/reference counting, backpressure, TLS, and `EmbeddedChannel` testing. The goal is to build safe asynchronous clients/servers that do not mis-decode UTF-8, hold buffers too long, or block the `EventLoop`.

**Learning Outcomes:** After this lesson, you will be able to:

1. Distinguish opcode **0x1 Text** and **0x2 Binary** from application-layer message content.
2. Understand the byte representation of a WebSocket frame: FIN/RSV/opcode, length, and masking.
3. Send/receive UTF-8 text, JSON text, and explicitly formatted binary payloads.
4. Use **`ByteBuf`** to read/write big-endian binary envelopes safely, validating bounds before allocation.
5. Distinguish a **frame** from a **message** when continuations are present, validating UTF-8 across the whole message.
6. Configure Netty **`WebSocketServerProtocolHandler`**, **`WebSocketFrameAggregator`**, and application handlers.
7. Write JUnit 5/`EmbeddedChannel` tests for text, binary, fragmentation, invalid payloads, and ownership.
8. Set size limits, timeouts, backpressure, TLS, and policies for invalid data.

## 1. Message and Frame Are Not Synonymous in WebSocket

WebSocket has two levels:

- **Message:** The logical unit of data the application wants to send, such as a JSON event or a sensor record.
- **Frame:** The unit in the WebSocket wire format. One message can be sent in **one frame** or split into **multiple frames**.

~~~text
Message A (text JSON)                    Message B (binary data)
        |                                        |
        v                                        v
   Text frame (FIN=1)              Binary frame (FIN=0)
                                  Continuation frame (FIN=0)
                                  Continuation frame (FIN=1)
        |                                        |
        +------------------+---------------------+
                           |
                    TCP byte stream
~~~

TCP does not preserve socket write boundaries. The WebSocket decoder must recover frame boundaries from the protocol headers. When a message is fragmented, the application needs to **reassemble the fragments** or process them through an explicitly designed streaming state machine.

**Crucial distinction:** `BinaryWebSocketFrame` does not mean "the data is encrypted"; it only indicates that the payload consists of arbitrary bytes. Likewise, `TextWebSocketFrame` does not automatically make the content valid JSON.

## 2. Text and Binary: Opcodes and Payload Semantics

Per **RFC 6455**, data frame opcodes include **0x1 for Text** and **0x2 for Binary**. A Text message must contain **valid UTF-8 once the entire message is reassembled**; a Binary message can contain any byte sequence, and interpretation belongs to the application.

| Characteristic | Text message | Binary message |
| --- | --- | --- |
| Opcode of first frame | 0x1 | 0x2 |
| Encoding at WebSocket layer | UTF-8 | None imposed |
| Common payloads | Text, JSON, XML, text commands | Protobuf, CBOR, images, audio, custom formats |
| Java Netty class | TextWebSocketFrame | BinaryWebSocketFrame |
| Browser WebSocket API | send(String) | send(Uint8Array / ArrayBuffer / Blob) |
| Mandatory protocol validation | UTF-8 for the whole text message | Binary structure decided by application |
| Size measurement | Count **UTF-8 bytes**, not `String.length()` | Count **data bytes** |
| Security | Not automatically encrypted | Not automatically encrypted |

**A JSON message can be packed as binary if both sides agree**, whereas when using text frames the payload must be valid UTF-8. You cannot "switch types" by setting a normal HTTP `Content-Type` after Upgrade; there must be a **subprotocol, schema, or application agreement**.

### When Should You Use Text?

- Manual inspection with debugging tools is needed.
- The payload is naturally Unicode text or JSON.
- The system prioritizes interoperability and rapid schema evolution.
- Encoding cost and JSON size are acceptable.

### When Should You Use Binary?

- The payload is inherently raw bytes: images, audio, file chunks, sensor data.
- A strict binary schema is in place (Protobuf, MessagePack, CBOR, or a custom envelope).
- Serialization overhead needs to be reduced in benchmarked workloads.
- Exact byte preservation is required, including `0x00`, bytes above `0x7F`, or non-UTF-8 sequences.

**Do not choose binary merely because it is "definitely faster."** Byte savings can come with versioning, implementation, and debugging complexity. Measure the real workload: serialization CPU, wire size, heap allocation, latency, and message limits.

## 3. HTTP Upgrade Occurs Only During Connection Opening

When a client uses `ws://host/ws` or `wss://host/ws`, the connection normally starts with an **HTTP/1.1 Upgrade** per RFC 6455.

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: [base64-key]

~~~

A server accepting the handshake returns **101 Switching Protocols** along with the required headers, including `Sec-WebSocket-Accept` computed from the key per the RFC.

~~~text
TCP / TLS connection
    |
    v
HTTP/1.1 request + Upgrade headers
    |
    +-- fails handshake/auth/origin/path --> HTTP error / close
    |
    v
101 Switching Protocols
    |
    v
WebSocket data/control frames
    |
    +-- Text (0x1)
    +-- Binary (0x2)
    +-- Continuation (0x0)
    +-- Ping/Pong/Close
~~~

**After Upgrade succeeds, data messages are no longer HTTP requests.** Therefore, do not mechanically apply `Content-Type`, `Content-Length`, or `HttpObjectAggregator` to parse payloads inside WebSocket frames. At this point Netty uses the frame decoder/encoder provided by the WebSocket handler.

In Internet environments, **`wss://`** requires TLS and client-side certificate/hostname verification. A valid handshake does not equate to user authorization; you need auth/authz, appropriate `Origin` restrictions especially for browsers, and quotas for long-lived connections.

## 4. Frame Wire Format: FIN, RSV, Opcode, Length, Masking

A WebSocket frame header contains:

~~~text
Byte 0                         Byte 1
+-----+-----------+------------+---+---------------------+
| FIN | RSV1..RSV3|  opcode    | M | 7-bit payload length|
+-----+-----------+------------+---+---------------------+
                                |
                                +-- length=126: plus 2 unsigned bytes
                                +-- length=127: plus 8 unsigned bytes
                                +-- M=1: 4-byte masking key
                                +-- followed by payload data
~~~

Details:

| Field | Purpose |
| --- | --- |
| **FIN (1 bit)** | 1 if this is the final frame of the message |
| **RSV1..RSV3** | Reserved; must be 0 unless an extension is negotiated |
| **Opcode (4 bits)** | 0x0 continuation, 0x1 text, 0x2 binary, 0x8 close, 0x9 ping, 0xA pong |
| **MASK (1 bit)** | Whether a masking key is present |
| **Payload length (7/16/64 bits)** | Frame payload length in bytes, not Unicode character count |
| **Masking key** | 4 bytes when MASK=1 |
| **Payload data** | Transmitted bytes, masked or unmasked depending on endpoint role |

If length is 126, the next two bytes carry an unsigned 16-bit length. If length is 127, the next eight bytes carry an unsigned 64-bit length, with the most significant bit equal to 0. **Cap the frame payload length before allocating** to prevent a client from declaring an enormous length.

### Example of an Unmasked Text Frame: "Hi"

~~~text
81 02 48 69
│  │  └─── UTF-8 bytes of "Hi"
│  └────── 2-byte payload
└──────── FIN=1, opcode=0x1 (Text)
~~~

If the payload contains "Xin chào", the UTF-8 bytes are:

~~~text
58 69 6E 20 63 68 C3 A0 6F
X  i  n     c  h   à      o
~~~

In Java, **`String.length()`** is not the UTF-8 byte count. Encode with `StandardCharsets.UTF_8` and measure the length of the byte array/`ByteBuf`.

### Masking Client → Server and Server → Client

RFC 6455 requires **every frame sent from client to server to be masked**; server-to-client frames **are not masked**. Masking is an XOR with a 4-byte key to mitigate certain intermediary issues; **it is not encryption**.

~~~text
payloadWire[i] = payloadOriginal[i] XOR maskingKey[i mod 4]
payloadOriginal[i] = payloadWire[i] XOR maskingKey[i mod 4]
~~~

Netty's WebSocket frame decoder/encoder handles masking/unmasking according to client/server role. **The application handler receives the `ByteBuf` payload after the decoder has unmasked it**—do not XOR it again or attach a masking key manually.

Do not enable **`allowMaskMismatch`** to bypass the masking requirement in a production server; that weakens standard compliance. If a legacy test case requires relaxing it, document it as a risk-assessed exception.

## 5. Text Payloads Are Encoded in UTF-8

A text message is a sequence of UTF-8 bytes. Netty provides **`TextWebSocketFrame(String)`** to construct a text frame from a Java String.

~~~java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

ctx.writeAndFlush(new TextWebSocketFrame("Xin chào WebSocket!"));
~~~

On receipt, a handler can access the text content:

~~~java
if (frame instanceof TextWebSocketFrame) {
    TextWebSocketFrame text = (TextWebSocketFrame) frame;
    String content = text.text();
    // Process; do not hold references to frame after autoRelease.
}
~~~

**`text()` is a convenient API**, but with untrusted data the WebSocket protocol requires **valid UTF-8 at the whole-message level**. A default string decoder may substitute bad bytes with a replacement character; the application must avoid silently treating malformed UTF-8 as a valid message.

### Strict UTF-8 Validation

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(ByteBuf bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(bytes.nioBuffer(
            bytes.readerIndex(), bytes.readableBytes()))
        .toString();
}
~~~

**Only call this helper once the entire text message is present.** An intermediate fragment can end in the middle of a multi-byte UTF-8 sequence. Validating each fragment as a complete string would falsely reject valid messages.

There are two strategies:

- Use a **stateful UTF-8 validator across fragments** (without resetting at each frame).
- Or **aggregate** the entire message within size bounds and validate once.

Netty 4.1 provides **`withUTF8Validator(true)`** on **`WebSocketServerProtocolConfig.Builder`**. For lower-level pipelines, **`Utf8FrameValidator`** can be used. Verify exact behavior on your target Netty version rather than stacking overlapping validators without understanding their lifecycle.

### Invalid UTF-8 and Close Code 1007

Per RFC 6455, upon receiving a text message that is not valid UTF-8, an endpoint must **fail the WebSocket connection**. Close status **1007 (Invalid Payload Data)** is the appropriate choice when responding with a protocol close.

~~~text
Text message has bytes: C3 28
C3 signals the start of a two-byte UTF-8 character,
28 is not a continuation byte
→ invalid UTF-8
→ fail WebSocket connection (typically close 1007)
~~~

**Do not confuse UTF-8 validation with text business validation.** Valid text containing syntactically invalid JSON is still a standard-compliant WebSocket text message; that is an application error.

### Easily Forgotten Unicode Edge Cases

- One character can take from 1 to 4 UTF-8 bytes.
- Java `String` uses UTF-16 code units; `length`/`substring` do not reflect wire byte counts.
- Emoji outside the BMP typically occupy two Java `char`s, yet four UTF-8 bytes.
- Two visually identical strings can use different Unicode normalization forms (e.g., NFC/NFD); normalize only when the schema requires it.
- UTF-8 bytes of one character can span **two different continuation frames**; that is valid as long as the reassembled message is valid UTF-8.
- Text limits should measure UTF-8 bytes, and if needed add separate application-layer character/code-point limits.

## 6. Text Payloads Containing JSON Need an Application Contract

Example JSON text message:

~~~json
{
  "version": 1,
  "type": "chat",
  "requestId": "req-42",
  "payload": {
    "message": "Xin chào"
  }
}
~~~

WebSocket guarantees framing and UTF-8 text; **it does not parse JSON automatically**. The application must validate:

| Case | Handling layer |
| --- | --- |
| Payload is not UTF-8 | WebSocket text validation, fail connection |
| Unparseable JSON | Application parser, return error or close per contract |
| Unsupported version | Application schema/versioning |
| Unknown type outside defined set | Application validation |
| Oversized or duplicate pending requestId | Correlation/state management |
| Deeply nested arrays/objects, huge strings | Parser limits, memory admission |
| User unauthorized to send that type | Authentication/authorization |
| Message sent successfully but server hasn't processed yet | Application ACK/result contract |

~~~mermaid
flowchart TD
    A["Complete WebSocket Text message"] --> B["UTF-8 valid?"]
    B -- "No" --> X["Fail WS connection, 1007"]
    B -- "Yes" --> C["Byte-length limit"]
    C --> D["JSON parse with depth/size limits"]
    D --> E["Schema, version, requestId"]
    E --> F["Authorization & business rule"]
    F --> G["Async processing and send Text/Binary response"]
    D --> Y["Application error if JSON malformed"]
~~~

If JSON is syntactically malformed yet valid UTF-8, it is an **application-level error**, not necessarily a WebSocket protocol violation. Depending on the contract, the client may receive a JSON error message or a Close frame per policy.

**Do not hand-roll a JSON parser by splitting strings/commas.** Use a trusted parser library configured with limits on nesting, total tokens, numeric size, string length, and whitelisted fields. Avoid logging text payloads containing sensitive data.

## 7. Binary Messages: Designing a Clear Payload Envelope

`BinaryWebSocketFrame` carries a `ByteBuf` with no charset attached. For two implementations to interpret it identically, this lesson defines a small example binary protocol called **Binary Echo v1**.

### Wire Format of the Payload Inside BinaryWebSocketFrame

~~~text
Offset    Bytes     Field
0         1         version = 0x01
1         1         messageType = 0x01 request, 0x02 response
2         4         requestId (unsigned 32-bit, big-endian, non-zero)
6         2         dataLength (unsigned 16-bit, big-endian)
8         N         data bytes (0..4096 bytes)
~~~

**WebSocket binary payload = 8-byte envelope + N data bytes**. All multi-byte numbers use **network byte order (big-endian)**. The `dataLength` field counts only **data bytes**, excluding the 8-byte envelope.

Example with `requestId = 42`, `data = ASCII "ABC"`:

~~~text
01 01 00 00 00 2A 00 03 41 42 43
│  │  └── 42 ──────┘ └3─┘ └ABC───┘
│  └── messageType = 1 (request)
└───── version = 1
~~~

The server echoes the response by changing `messageType = 2`, preserving `requestId` and data:

~~~text
01 02 00 00 00 2A 00 03 41 42 43
~~~

This is the **payload** of `BinaryWebSocketFrame`, **excluding WebSocket framing bytes** such as FIN/opcode, payload length, and masking key. The browser or Netty WebSocket encoder adds those bytes.

### Why Include Version, Length, and requestId?

- **version** allows the decoder to reject unsupported schemas instead of misreading bytes.
- **messageType** distinguishes requests/responses when both directions use Binary.
- **requestId** correlates responses with requests when multiple tasks are in-flight.
- **dataLength** detects truncated or trailing payloads rather than silently consuming stray bytes at the end.
- **MAX_DATA_BYTES** protects heap/direct memory and prevents trusting peer-declared lengths.

If the application already uses Protobuf/CBOR with a strict schema and framing, there is no need to copy this envelope prototype; choose a single published schema for both client and server.

### Do Not Use Content-Type/Charset to Interpret Binary

After Upgrade, WebSocket frames do not carry per-message HTTP `Content-Type`. If a connection carries both JSON text and Protobuf binary, parsing rules must be determined from **the opcode and application subprotocol**, not guessed from the first byte or from an HTTP `Content-Type` present during the handshake.

## 8. ByteBuf readerIndex, writerIndex, and Ownership

A `ByteBuf` has:
- **capacity**: usable storage area.
- **readerIndex**: starting byte of readable data.
- **writerIndex**: byte immediately following written data.
- **readableBytes()** = `writerIndex - readerIndex`.

~~~text
0             readerIndex          writerIndex             capacity
|-- discarded --|--- readable bytes ---|--- writable space ---|
~~~

When parsing the binary envelope, **check `readableBytes` first** and use **`getUnsignedByte`/`getUnsignedShort`/`getUnsignedInt`** at absolute offsets to avoid shifting `readerIndex` unintentionally. Do not read or allocate based on `dataLength` until all bounds are validated.

### Ways to Create ByteBuf and Their Lifecycles

| API | Memory behavior | Ownership |
| --- | --- | --- |
| `copy()` | Allocates an independent buffer, copies bytes | Caller must release the new buffer |
| `slice()` / `duplicate()` | View sharing underlying storage, **does not increment refCnt** | Must keep parent alive per contract |
| `retainedSlice()` / `retainedDuplicate()` | View sharing underlying storage, increments `refCnt` | Owner of the view must release |
| `Unpooled.wrappedBuffer(byte[])` | Wraps byte array, usually without copying | Manage holder/frame ownership per Netty |
| `ctx.alloc().buffer(size)` | Allocates from the Channel's allocator | Caller releases unless handed off outbound |

**`SimpleChannelInboundHandler<BinaryWebSocketFrame>`** defaults to **`autoRelease`** for the inbound frame once the callback returns. If you only read synchronously and allocate a separate response `ByteBuf`, there is no need to retain the input. If offloading the task, copy or retain deliberately and release on every path, including timeout/reject/shutdown.

### Common Bug

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    ByteBuf bytes = frame.content();

    // WRONG: queuing bytes for a worker to read after callback returns.
    queue.add(() -> process(bytes));
    // SimpleChannelInboundHandler auto-releases frame -> bytes may become invalid.
}
~~~

Fix: bound in-flight bytes and task queues, copy small payloads that need to outlive the callback, or retain the frame before transferring ownership to the worker and release in `finally`. For large payloads, consider streaming instead of always copying the entire message.

## 9. Frame Limit and Message Limit Are Two Distinct Bounds

A peer can send a large message as many small frames. Therefore, **`maxFramePayloadLength`** does not replace **max message length**.

Example:

~~~text
maxFramePayloadLength = 16 KiB
maxMessageContentLength = 64 KiB

Peer sends 8 continuation frames, 16 KiB each
→ each frame is within 16 KiB
→ 128 KiB total message must be rejected by the message limit.
~~~

Netty provides **`WebSocketFrameAggregator(maxContentLength)`** to assemble fragmented messages; `maxContentLength` applies to the aggregated content, whereas `maxFramePayloadLength` applies in the frame decoder. If choosing streaming over the aggregator, enforce byte counts and message deadlines yourself.

**`MaxWebSocketMessage` and max application payload must be distinguished**: Binary Echo v1 allows at most 4,096 data bytes even though the WebSocket aggregator allows 64 KiB messages. Each layer rejects at the right level:
1. Oversized WebSocket frame → protocol-level close, typically 1009.
2. Oversized total fragmented message → aggregator or streaming owner rejects, typically 1009.
3. Binary envelope declared length larger than 4096 → application-level error or close per contract.
4. JSON text with too many fields/depth → application validation, even if the wire frame is valid.

Even if all per-Channel limits are right, many Channels simultaneously holding messages near the threshold can still exhaust total service memory. You need a global in-flight budget, connection caps, bounded worker queues, and backpressure.

## 10. Java: Encoding and Decoding Binary Echo v1 with ByteBuf

This application component is **independent of WebSocket wire framing**. It accepts a `ByteBuf` containing the payload already unmasked/reassembled by the WebSocket decoder, validates fields, and returns a response payload `ByteBuf`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;

final class BinaryEchoCodec {
    static final int VERSION = 1;
    static final int REQUEST_TYPE = 1;
    static final int RESPONSE_TYPE = 2;
    static final int HEADER_BYTES = 8;
    static final int MAX_DATA_BYTES = 4096;
    static final int MAX_BINARY_MESSAGE_BYTES =
        HEADER_BYTES + MAX_DATA_BYTES;

    private BinaryEchoCodec() {
    }

    static ByteBuf createResponse(
            ChannelHandlerContext ctx, ByteBuf input) {

        int available = input.readableBytes();
        if (available < HEADER_BYTES) {
            throw new IllegalArgumentException("Binary header truncated");
        }
        if (available > MAX_BINARY_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Binary message too large");
        }

        int base = input.readerIndex();
        int version = input.getUnsignedByte(base);
        int type = input.getUnsignedByte(base + 1);
        long requestId = input.getUnsignedInt(base + 2);
        int length = input.getUnsignedShort(base + 6);

        if (version != VERSION) {
            throw new IllegalArgumentException("Unsupported binary version");
        }
        if (type != REQUEST_TYPE) {
            throw new IllegalArgumentException("Unsupported binary type");
        }
        if (requestId == 0) {
            throw new IllegalArgumentException("requestId cannot be zero");
        }
        if (length > MAX_DATA_BYTES) {
            throw new IllegalArgumentException("Data length exceeds limit");
        }
        if (available != HEADER_BYTES + length) {
            throw new IllegalArgumentException(
                "Binary envelope length mismatch");
        }

        ByteBuf response = ctx.alloc().buffer(HEADER_BYTES + length);
        boolean success = false;
        try {
            response.writeByte(VERSION);
            response.writeByte(RESPONSE_TYPE);
            response.writeInt((int) requestId);
            response.writeShort(length);
            response.writeBytes(input, base + HEADER_BYTES, length);
            success = true;
            return response;
        } finally {
            if (!success) {
                response.release();
            }
        }
    }
}
~~~

### Why Validate in This Order?

- **`readableBytes() >= 8`** before reading offsets 0..7.
- **`getUnsignedInt()`** returns an unsigned 32-bit `requestId` in a `long`, avoiding sign issues for IDs with the high bit set.
- **`getUnsignedShort()`** returns length `0..65535`; checked **`<=4096`** before allocation.
- **`available == 8 + length`** rejects truncated payloads or trailing bytes.
- **`get...`** does not advance the inbound `ByteBuf`'s `readerIndex`; downstream/other owners will not receive a buffer whose read position was shifted.
- **`writeInt((int) requestId)`** writes back the exact 32 bits, even for IDs larger than `Integer.MAX_VALUE`.
- **`response.release()`** in the error path when the buffer was allocated but not returned.

This example does not track `requestId` in a map, prevent duplicates/replays, or promise exactly-once processing; that belongs to the session/application layer. For systems with many in-flight requests, add correlation ID management and deadlines.

### Example Round-Trip

~~~text
Input data:
01 01 00 00 00 2A 00 03 41 42 43

Output data:
01 02 00 00 00 2A 00 03 41 42 43
~~~

The only difference is **`type`** changing from 1 (request) to 2 (response). The application's `ByteBuf` does not contain `0x82` (FIN+Binary opcode) or a masking key; that is the responsibility of Netty's WebSocket encoder.

## 11. Java: Handler Processing Text and Binary Separately

The handler below receives **aggregated WebSocket messages**. For text, it decodes strict UTF-8 and replies with text. For binary, it calls `BinaryEchoCodec` and creates a new `BinaryWebSocketFrame`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class WsEchoHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    static final int MAX_TEXT_BYTES = 8192;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame) {
            handleText(ctx, (TextWebSocketFrame) frame);
            return;
        }
        if (frame instanceof BinaryWebSocketFrame) {
            handleBinary(ctx, (BinaryWebSocketFrame) frame);
            return;
        }

        // WebSocketServerProtocolHandler usually manages Ping/Pong/Close;
        // do not send Pong or Close a second time here.
        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame
                || frame instanceof CloseWebSocketFrame) {
            return;
        }

        // ContinuationFrame is not expected after WebSocketFrameAggregator.
        closeWith(ctx, 1002, "Unexpected frame type");
    }

    private void handleText(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        ByteBuf payload = frame.content();
        if (payload.readableBytes() > MAX_TEXT_BYTES) {
            closeWith(ctx, 1009, "Text message too large");
            return;
        }

        final String text;
        try {
            text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(payload.nioBuffer(
                    payload.readerIndex(), payload.readableBytes()))
                .toString();
        } catch (CharacterCodingException invalid) {
            closeWith(ctx, 1007, "Invalid UTF-8");
            return;
        }

        // Text echo demo: do not keep inbound frame after callback returns.
        ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text))
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private void handleBinary(
            ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

        if (frame.content().readableBytes()
                > BinaryEchoCodec.MAX_BINARY_MESSAGE_BYTES) {
            closeWith(ctx, 1009, "Binary message too large");
            return;
        }

        final ByteBuf responsePayload;
        try {
            responsePayload =
                BinaryEchoCodec.createResponse(ctx, frame.content());
        } catch (IllegalArgumentException badApplicationEnvelope) {
            // 1008 is the policy violation code chosen by this demo app.
            // Bad WebSocket framing in the decoder may use close 1002.
            closeWith(ctx, 1008, "Invalid binary envelope");
            return;
        }

        // Ownership of responsePayload transfers to the outbound frame.
        ctx.writeAndFlush(new BinaryWebSocketFrame(responsePayload))
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private static void closeWith(
            ChannelHandlerContext ctx, int code, String reason) {

        if (!ctx.channel().isActive()) {
            return;
        }
        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // No blocking logs or attempting to send more data frames on close.
        ctx.close();
    }
}
~~~

### Limitations and Assumptions of the Handler

- This handler **does not parse JSON**. Any valid UTF-8 text is echoed as a string; production must use a schema/JSON parser per use case.
- The handler **does not reply to Ping/Pong itself** because `WebSocketServerProtocolHandler` manages control frames per config. If replacing the protocol handler, define an explicit owner for Ping/Pong/Close.
- The handler **does not process individual fragments**; `WebSocketFrameAggregator` sits ahead of it to reassemble them. If omitting the aggregator, implement a dedicated state machine for `ContinuationWebSocketFrame`.
- The close reason must stay within control-frame limits and be valid UTF-8; the example uses short fixed strings.
- On an invalid binary envelope, the demo closes with **1008** per policy. Another application might return a binary application-level error and keep the connection open if framing remains intact.
- If the design includes queues/workers, do not keep the payload `ByteBuf` past `channelRead0` without copying/retaining with proper ownership.
- Lower-level protocol errors like **unmasked client frames** are handled by the WebSocket decoder/protocol handler, not the echo logic.

**Distinguishing Close codes:** 1002 is a WebSocket protocol error, 1007 invalid text data, 1008 policy violation, and 1009 message too large. 1006 is an observed abnormal closure state and **must never be sent as a Close status code on the wire**.

## 12. Java: Netty HTTP Upgrade + WebSocket Frames Server

The server uses Netty 4.1.x with pipeline:

~~~text
HTTP request bytes
  |
  v
HttpServerCodec
  |
  v
HttpObjectAggregator (for HTTP handshake)
  |
  v
WebSocketServerProtocolHandler (Upgrade, frame codec, control frames)
  |
  v
WebSocketFrameAggregator (fragmentation → message)
  |
  v
WsEchoHandler (Text / Binary application)
~~~

Complete server example:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WsTextBinaryServer {
    static final int MAX_FRAME_BYTES = 16 * 1024;
    static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        WebSocketServerProtocolConfig ws =
                            WebSocketServerProtocolConfig.newBuilder()
                                .websocketPath("/ws")
                                .allowExtensions(false)
                                .maxFramePayloadLength(MAX_FRAME_BYTES)
                                .withUTF8Validator(true)
                                .build();

                        channel.pipeline()
                            .addLast("httpCodec",
                                new HttpServerCodec())
                            .addLast("httpAggregator",
                                new HttpObjectAggregator(8192))
                            .addLast("wsProtocol",
                                new WebSocketServerProtocolHandler(ws))
                            .addLast("messageAggregator",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new WsEchoHandler());
                    }
                });

            Channel server =
                bootstrap.bind("127.0.0.1", 9002)
                         .sync().channel();

            System.out.println(
                "WebSocket listening at ws://127.0.0.1:9002/ws");
            server.closeFuture().sync();
        } finally {
            io.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

**`sync()` in the example runs only on the main thread** to wait for bind and close; it must never be called from an EventLoop callback. All stateful handlers (HTTP decoder, WS protocol, aggregator, `WsEchoHandler`) are instantiated **fresh per Channel** inside `initChannel`, not arbitrarily marked `@Sharable`.

### Why Is the HTTP Aggregator Only 8 KiB While the WS Aggregator Is 64 KiB?

**`HttpObjectAggregator(8192)`** handles the **HTTP handshake request**, and does not bound WebSocket data messages after Upgrade. **`WebSocketFrameAggregator(64 KiB)`** bounds the reassembled message. **`maxFramePayloadLength(16 KiB)`** bounds a single individual frame. They are **three distinct scopes** and must not be added together or renamed as a single global memory cap.

**When deploying to production:** Add TLS (`SslHandler`), authentication and Origin policy before/at the handshake, handshake deadlines, connection limits, a global byte budget, rate limiting, backpressure, metrics, and graceful shutdown.

### Subprotocols and Extensions

If both sides want to fix an application format, use **`Sec-WebSocket-Protocol`** during the handshake (e.g., an explicit subprotocol identifier) so client and server agree on the schema. Do not blindly accept a subprotocol requested by the client if the server does not support it.

This example **disables extension negotiation** via `allowExtensions(false)`, assuming RSV bits are not used for compression. If enabling **`permessage-deflate`**, handle decompression per negotiated extension, cap output after decompression, and test memory/CPU. Do not assume a 16 KiB compressed frame produces at most a 16 KiB decompressed message.

## 13. EmbeddedChannel: Testing Text and Binary Application Handlers

**`EmbeddedChannel`** allows injecting a pre-built `WebSocketFrame` into the handler and reading outbound frames without opening a TCP socket. These tests focus on application encoding and `ByteBuf` ownership; they **do not** by themselves prove HTTP Upgrade, masking, or RSV headers of the WebSocket encoder.

The examples use **JUnit Jupiter 5** and the Java classes from Sections 10–12. Place the classes in the same package to access package-private `BinaryEchoCodec`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WsEchoHandlerTest {

    @Test
    void echoesUnicodeTextAsTextFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        TextWebSocketFrame request =
            new TextWebSocketFrame("Xin chào");

        try {
            // Handler consumes inbound; only response goes outbound.
            assertFalse(channel.writeInbound(request));
            assertEquals(0, request.refCnt());

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: Xin chào", response.text());
                assertTrue(response.isFinalFragment());
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void echoesBinaryEnvelopeByteForByte() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        byte[] wirePayload = new byte[] {
            0x01, 0x01, 0, 0, 0, 0x2A, 0, 0x03,
            0x41, 0x42, 0x43
        };
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(
                Unpooled.wrappedBuffer(wirePayload));

        try {
            assertFalse(channel.writeInbound(request));
            assertEquals(0, request.refCnt());

            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertArrayEquals(new byte[] {
                    0x01, 0x02, 0, 0, 0, 0x2A, 0, 0x03,
                    0x41, 0x42, 0x43
                }, ByteBufUtil.getBytes(response.content()));
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void unsignedRequestIdRoundTripsWithoutSignLoss() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    1, 1, (byte) 0x80, 0, 0, 1,
                    0, 1, (byte) 0xFF
                }));

        try {
            channel.writeInbound(request);
            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                ByteBuf bytes = response.content();
                assertEquals(0x80000001L,
                    bytes.getUnsignedInt(bytes.readerIndex() + 2));
                assertEquals(0xFF,
                    bytes.getUnsignedByte(bytes.readerIndex() + 8));
                assertEquals(2,
                    bytes.getUnsignedByte(bytes.readerIndex() + 1));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Why Test request's refCnt?

**`SimpleChannelInboundHandler`** takes ownership of the inbound frame and releases it after `channelRead0`. The tests verify that `request.refCnt()` drops to 0 and **the outbound response has an independent buffer**. If the response held a retained view of the inbound buffer without maintaining proper `refCnt`, bugs could surface after the callback returns.

### Why Test Unsigned requestId?

A valid `requestId` can be **`0x80000001`**, which exceeds `Integer.MAX_VALUE`. Using **`getUnsignedInt()`** on inbound and writing back with **`writeInt((int) value)`** preserves all four bytes; parsing as a signed `int` and rejecting negative values would break the unsigned 32-bit contract.

## 14. Testing Invalid Data: Close 1007, 1008, 1009

These tests focus on **classifying errors at the right layer**. Malformed UTF-8 in text is a protocol/data error; a binary envelope violating schema is an application policy error; oversized messages must be capped before processing.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WsEchoInvalidPayloadTest {

    private static void assertCloseFor(
            WebSocketFrame request, int expectedStatus) {

        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        try {
            channel.writeInbound(request);
            CloseWebSocketFrame close = channel.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(expectedStatus, close.statusCode());
            } finally {
                close.release();
            }
            assertEquals(0, request.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void invalidUtf8TextClosesWith1007() {
        TextWebSocketFrame request = new TextWebSocketFrame(
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xC3, 0x28}));
        assertCloseFor(request, 1007);
    }

    @Test
    void truncatedBinaryHeaderClosesWith1008() {
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {1, 1, 0, 0}));
        assertCloseFor(request, 1008);
    }

    @Test
    void inconsistentBinaryLengthClosesWith1008() {
        // length=4 but only 3 data bytes remain.
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    1, 1, 0, 0, 0, 42, 0, 4,
                    0x41, 0x42, 0x43
                }));
        assertCloseFor(request, 1008);
    }

    @Test
    void wrongBinaryVersionClosesWith1008() {
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    2, 1, 0, 0, 0, 42, 0, 1, 0x41
                }));
        assertCloseFor(request, 1008);
    }

    @Test
    void oversizedTextMessageClosesWith1009() {
        char[] manyChars = new char[WsEchoHandler.MAX_TEXT_BYTES + 1];
        Arrays.fill(manyChars, 'x');
        assertCloseFor(new TextWebSocketFrame(new String(manyChars)), 1009);
    }

    @Test
    void oversizedBinaryMessageClosesWith1009() {
        byte[] tooLarge =
            new byte[BinaryEchoCodec.MAX_BINARY_MESSAGE_BYTES + 1];
        tooLarge[0] = 1;
        tooLarge[1] = 1;
        assertCloseFor(new BinaryWebSocketFrame(
            Unpooled.wrappedBuffer(tooLarge)), 1009);
    }
}
~~~

**Test limitations:** These are **handler-level** tests constructing `WebSocketFrame` objects directly and feeding them into `WsEchoHandler`. They do not test the decoder catching malformed WebSocket headers, unmasked client frames, or fragmented control frames. Those errors require dedicated protocol codec tests or socket integration tests.

## 15. Fragmentation: Text/Binary Opener Followed by Continuation

In RFC 6455, a fragmented message consists of:
1. First frame with opcode Text **or** Binary and `FIN=0`.
2. Zero or more frames with opcode **0x0 Continuation**, `FIN=0`.
3. Final frame with opcode **0x0 Continuation**, `FIN=1`.

~~~text
Fragmented text "Hello"
[FIN=0 opcode=0x1 payload="Hel"]
[FIN=1 opcode=0x0 payload="lo"]

Fragmented binary payload:
[FIN=0 opcode=0x2 payload=first 5 bytes]
[FIN=1 opcode=0x0 payload=remaining bytes]
~~~

**A continuation frame is not an independent message.** Do not assign a new application type per continuation. While a message is being fragmented, the sender must not interleave **another data message** before completion (unless a multiplexing extension is negotiated). **Control frames** (Ping/Pong/Close) may interleave between fragments, though they themselves cannot be fragmented.

### What Does WebSocketFrameAggregator Do?

Netty provides **`WebSocketFrameAggregator(maxContentLength)`** to reassemble fragments into a single complete `TextWebSocketFrame` or `BinaryWebSocketFrame`. Any Ping/Pong/Close frames occurring between fragments are **forwarded**, not merged into the message payload. Consequently, a business handler downstream of the aggregator must still have a policy for control frames, or place the protocol handler ahead to handle them.

**Do not decode UTF-8 per individual fragment.** A byte `C3` at the end of the first fragment and `A9` in the next fragment together form the valid character `é` once combined. A stateful validator or post-aggregator decode is required for correctness.

## 16. EmbeddedChannel: Testing Fragmentation and UTF-8 Across Frame Boundaries

~~~java
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WsFragmentationTest {

    @Test
    void textMessageWithUtf8SplitAcrossFramesIsValid() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(1024),
            new WsEchoHandler());

        // "é" is C3 A9. First fragment ends with incomplete C3 byte.
        TextWebSocketFrame first = new TextWebSocketFrame(
            false, 0, Unpooled.wrappedBuffer(
                new byte[] {0x68, (byte) 0xC3})); // h + half é
        ContinuationWebSocketFrame last =
            new ContinuationWebSocketFrame(
                true, 0, Unpooled.wrappedBuffer(
                    new byte[] {(byte) 0xA9}));

        try {
            assertFalse(channel.writeInbound(first));
            assertNull(channel.readOutbound());

            assertFalse(channel.writeInbound(last));
            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: hé", response.text());
                assertTrue(response.isFinalFragment());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedBinaryIsParsedAsOneEnvelope() {
        byte[] request = new byte[] {
            1, 1, 0, 0, 0, 42, 0, 3, 65, 66, 67
        };
        EmbeddedChannel channel = new EmbeddedChannel(
            new WebSocketFrameAggregator(1024),
            new WsEchoHandler());

        BinaryWebSocketFrame first = new BinaryWebSocketFrame(
            false, 0, Unpooled.wrappedBuffer(
                Arrays.copyOfRange(request, 0, 5)));
        ContinuationWebSocketFrame last =
            new ContinuationWebSocketFrame(
                true, 0, Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(request, 5, request.length)));

        try {
            assertFalse(channel.writeInbound(first));
            assertNull(channel.readOutbound());
            assertFalse(channel.writeInbound(last));

            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertArrayEquals(new byte[] {
                    1, 2, 0, 0, 0, 42, 0, 3, 65, 66, 67
                }, ByteBufUtil.getBytes(response.content()));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Why check between the two fragments?** If the business handler received data right after the first fragment and tried to parse the 8-byte header, the binary envelope would wrongly fail as truncated. With the aggregator, a complete binary message is delivered for processing only after the final continuation.

### Testing the Total Message Limit

An additional test should configure `WebSocketFrameAggregator(8)`, send an opening 6-byte text frame with `FIN=0`, and a 4-byte continuation. Each frame is under 8 bytes, yet the 10-byte total message must be rejected. Assert `TooLongFrameException` or closure according to the Netty version's policy path, with no application success emitted.

Similarly, testing a **16 KiB + 1 frame payload** must go through the actual WebSocket decoder, since handler-level tests only check post-decode messages. The two tests verify two different bounds.

## 17. Testing Wire Bytes: Frame Opcode and Masking Are Not Payload Schema

The tests in Sections 13–16 construct `WebSocketFrame` objects directly. To verify **FIN/opcode/payload length/masking**, inspect the output of the **WebSocket frame encoder**. For example, Netty 4.1 includes `WebSocket08FrameEncoder`; `WebSocket13FrameEncoder` uses the corresponding RFC 6455 format.

### Testing That the Server Produces an Unmasked Text Frame

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WsWireFormatTest {

    private static byte[] drainWire(EmbeddedChannel channel) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteBuf part;
        while ((part = channel.readOutbound()) != null) {
            try {
                byte[] bytes = ByteBufUtil.getBytes(part);
                out.write(bytes, 0, bytes.length);
            } finally {
                part.release();
            }
        }
        return out.toByteArray();
    }

    @Test
    void textHiHasFinTextOpcodeAndTwoByteLength() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(false));

        try {
            assertTrue(channel.writeOutbound(
                new TextWebSocketFrame("Hi")));
            assertArrayEquals(new byte[] {
                (byte) 0x81, 0x02, 'H', 'i'
            }, drainWire(channel));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void binaryEnvelopeGetsBinaryOpcodeNotTextOpcode() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(false));

        byte[] binaryPayload = new byte[] {
            1, 1, 0, 0, 0, 42, 0, 3, 65, 66, 67
        };
        try {
            assertTrue(channel.writeOutbound(
                new BinaryWebSocketFrame(
                    io.netty.buffer.Unpooled.wrappedBuffer(binaryPayload))));

            byte[] encoded = drainWire(channel);
            assertEquals(binaryPayload.length + 2, encoded.length);
            assertEquals(0x82, encoded[0] & 0xff);
            assertEquals(11, encoded[1] & 0x7f);
            assertArrayEquals(binaryPayload,
                java.util.Arrays.copyOfRange(
                    encoded, 2, encoded.length));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void clientFrameIsMaskedAndDecodesViaXor() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(true));

        try {
            assertTrue(channel.writeOutbound(
                new TextWebSocketFrame("Hi")));
            byte[] encoded = drainWire(channel);

            assertEquals(8, encoded.length);
            assertEquals(0x81, encoded[0] & 0xff);
            assertEquals(0x82, encoded[1] & 0xff); // MASK=1, length=2
            assertEquals('H',
                (encoded[6] ^ encoded[2]) & 0xff);
            assertEquals('i',
                (encoded[7] ^ encoded[3]) & 0xff);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Why does `drainWire` loop?** Netty can emit multiple `ByteBuf`s for a single outbound frame depending on size and buffer optimizations; tests should not assume every response is encoded into a single `ByteBuf`.

Because the client's masking key is chosen per frame, client-masked tests **must not hardcode the exact full wire bytes**. Instead, verify the MASK bit, length, four masking-key bytes, and the unmasked result via XOR. Server outbound **must not have the MASK bit set**.

### Decoder Must Reject Unmasked Client Frames

An independent protocol test can instantiate **`WebSocket08FrameDecoder(true, false, 1024)`** and feed in the wire bytes of an unmasked text frame. The server-side decoder must reject it because client masking is mandatory. This test belongs to the **wire decoder**, not the application-level `WsEchoHandler`.

## 18. Browser Client: String Is Text, ArrayBuffer Is Binary

The browser WebSocket API selects the frame type based on the data type passed to `send`. Passing a JavaScript `String` creates a text message. Passing an `ArrayBuffer`, `Uint8Array`, or `Blob` creates a binary message.

~~~javascript
const socket = new WebSocket("ws://127.0.0.1:9002/ws");

// Receive binary as ArrayBuffer instead of Blob.
socket.binaryType = "arraybuffer";

socket.addEventListener("open", () => {
  socket.send("Xin chào");

  // Binary payload: version=1, type=1, requestId=42, length=3, "ABC".
  const payload = new ArrayBuffer(11);
  const view = new DataView(payload);
  view.setUint8(0, 1);
  view.setUint8(1, 1);
  view.setUint32(2, 42, false); // false = big-endian.
  view.setUint16(6, 3, false);
  new Uint8Array(payload, 8).set([65, 66, 67]);

  socket.send(payload);
});

socket.addEventListener("message", (event) => {
  if (typeof event.data === "string") {
    console.log("Text response:", event.data);
    return;
  }

  if (!(event.data instanceof ArrayBuffer)) {
    console.log("Unexpected binary representation");
    return;
  }

  const view = new DataView(event.data);
  if (view.byteLength < 8) {
    console.error("Short binary response");
    return;
  }

  const version = view.getUint8(0);
  const type = view.getUint8(1);
  const requestId = view.getUint32(2, false);
  const count = view.getUint16(6, false);

  if (version !== 1 || type !== 2 || requestId !== 42 ||
      count > 4096 || view.byteLength !== 8 + count) {
    console.error("Malformed binary response");
    return;
  }

  const bytes = new Uint8Array(event.data, 8, count);
  console.log("Binary response:", requestId, bytes);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.reason);
});
~~~

### Important Notes

- **`socket.binaryType = "arraybuffer"`** only determines how the browser represents **incoming binary data**; it does not alter outgoing message types.
- **`DataView.setUint32` / `setUint16` with `littleEndian=false`** writes big-endian matching the Binary Echo v1 contract.
- The browser automatically masks client → server frames; never manually XOR payloads in JavaScript.
- The **`message`** event fires only after the browser reassembles the text/binary message; standard WebSocket APIs do not expose individual continuation frames.
- Do not send requests when **`readyState`** is not `OPEN`; when closing, cancel pending application promises/timers.
- **`bufferedAmount`** measures bytes queued for sending from the browser; do not call `send` unboundedly when the peer is slow.
- HTTPS pages should use **`wss://`**, not `ws://` which triggers mixed-content/security restrictions.

### Text JSON from a Browser

~~~javascript
socket.send(JSON.stringify({
  version: 1,
  type: "chat",
  requestId: "req-42",
  payload: { message: "Xin chào" }
}));
~~~

This is a **Text message** because `send` receives a `String`. WebSocket does not automatically attach `Content-Type: application/json` to each frame. Both endpoints must agree that text messages on this connection carry JSON schema v1.

## 19. Control Frames: Ping, Pong, and Close Are Not Application Data

Opcodes **0x8 Close**, **0x9 Ping**, and **0xA Pong** are **control frames**. They differ from data frames:

- Control frames cannot be fragmented; `FIN` must be 1.
- Control frame payload is at most **125 bytes**.
- Ping may carry small application data; Pong returns the exact corresponding Ping payload per RFC.
- Close has a two-byte status code (if present) and an optional UTF-8 reason; the reason is not arbitrary binary.
- After sending a Close frame, an endpoint must not send any further data frames.
- Control frames can appear between fragments of a text/binary message.

**`WebSocketServerProtocolHandler`** in the sample pipeline manages Ping/Pong/Close per configuration. Do not write another Ping responder downstream of it and produce duplicate Pongs. When testing the application handler in isolation, a `PingWebSocketFrame` can reach `WsEchoHandler` because no protocol handler stands ahead of it; that does not represent the complete real socket pipeline.

### Do Not Confuse Ping/Pong with Business ACKs

A Pong only proves WebSocket-layer behavior; it does not prove the server parsed JSON, wrote to a database, or completed a request. If the application needs processing confirmation, define an **application ACK** in the text/binary schema containing a `requestId` or correlation ID.

### Common Close Statuses

| Code | Meaning | When appropriate |
| --- | --- | --- |
| 1000 | Normal Closure | Intentional closure |
| 1001 | Going Away | Peer leaving / shutdown |
| 1002 | Protocol Error | WebSocket framing/opcode violation |
| 1003 | Unsupported Data | Unsupported data type |
| 1007 | Invalid Payload Data | Text message is not valid UTF-8 |
| 1008 | Policy Violation | Application policy violation |
| 1009 | Message Too Big | Message exceeds limit |
| 1011 | Internal Error | Server could not fulfill due to unexpected error |
| 1006 | Abnormal Closure | **Must not be sent on wire**; client-observed code |

In production systems, prefer a protocol-compliant **close handshake** with a force-close deadline when a peer does not cooperate. The `WsEchoHandler` example simplifies this with a `CLOSE` listener after sending the Close frame; it demonstrates status codes and cleanup rather than replacing a full lifecycle manager for all scenarios.

## 20. Fragment Streaming: When Not to Use an Aggregator?

**`WebSocketFrameAggregator`** works well when entire messages are small and clearly bounded. However, large file uploads or video chunks can force each connection to hold a huge message in memory until the final fragment arrives.

For streaming data, instead of buffering everything:
1. Track the **current message type** (Text/Binary) and **fragmenting** state per Channel.
2. Count total bytes received; reject before exceeding quota.
3. For binary, process streams chunk by chunk without copying all fragments into one large `ByteBuf`.
4. For text, the UTF-8 decoder must maintain **state across fragments**; do not decode a partial fragment into a complete `String`.
5. Allow interleaved control frames per RFC; do not merge Ping/Pong/Close into data.
6. Reset state and release all retained buffers on **Last Continuation**, **Close**, **`channelInactive`**, and **`exceptionCaught`**.
7. Enforce a message-completion deadline and pause reads if downstream cannot keep up.

~~~text
Channel A:
  Binary FIN=0 -> beginMessage(type=Binary)
  Cont   FIN=0 -> countBytes + processChunk
  Ping   FIN=1 -> handled by WS protocol, Binary state remains
  Cont   FIN=1 -> processChunk + completeMessage

Channel B:
  Text   FIN=0 -> beginTextUtf8Decoder
  Cont   FIN=1 -> finishUtf8Validation + completeMessage
~~~

**Do not let Channel A's state bleed into Channel B.** Stateful decoders/handlers should be instantiated separately per Channel, or store state in a Channel Attribute with clear ownership. Do not annotate a handler with `@Sharable` if it stores `currentMessage` and `currentBytes` in instance fields.

In production streaming systems, design idempotent cleanup, quotas, and backpressure per message. A small fragment might retain a large backing `ByteBuf` if using `retainedSlice`; consider copying data that needs to persist for a long time.

## 21. Payload Compression: Difference Between Encoding and Compression

**Text/Binary is the payload type at the WebSocket layer**. Compression is a separate concern: it can happen before the application sends data (application compression) or via the **`permessage-deflate` extension** negotiated at handshake.

| Layer | Examples | Risks |
| --- | --- | --- |
| Text encoding | String → UTF-8 bytes | Invalid Unicode/UTF-8, byte count greater than character count |
| Application schema | JSON, Protobuf, CBOR | Version mismatch, huge object graphs |
| Application compression | gzip/custom binary block | Decompression bomb, post-decompression limits |
| WebSocket extension | permessage-deflate | RSV bits, context takeover, increased memory/CPU |
| Transport security | TLS in wss:// | Handshake/native buffers, does not replace schema validation |

For example, a **`BinaryWebSocketFrame` carrying gzip bytes** is still just a binary message; the server decompresses it only if the **application contract** specifies it. Never guess gzip from magic bytes and decompress untrusted input without limits.

If enabling `permessage-deflate`:
- Only use the extension when both sides negotiated it during the handshake.
- Respect RSV bits and extension handlers; do not interpret raw frames manually.
- Limit **decompressed bytes**, not just compressed frame bytes.
- Limit concurrent messages, CPU, processing time, and compressor/decompressor memory.
- Test tiny compressed payloads that expand hugely.
- Assess side-channel risks when compressing secrets together with attacker-controlled input.

The lesson's server example intentionally uses **`allowExtensions(false)`** to keep payloads observable and exclude compression from the echo logic.

## 22. Long-Lived WebSockets: Backpressure and Global Memory

WebSockets often stay open for long periods while a client reads responses slowly or stops reading. If the server repeatedly calls **`writeAndFlush`** without controlling message volume, outbound `ByteBuf`s can pile up.

### Coordinating Limits

| Indicator / limit | What does it protect? | What does it NOT protect? |
| --- | --- | --- |
| `maxFramePayloadLength` | One oversized frame | Multiple fragments combined |
| `WebSocketFrameAggregator` `maxContentLength` | Total aggregated message payload | Total across all Channels |
| `MAX_DATA_BYTES` | Binary Echo application data | Handshake headers/memory, socket/TLS |
| Connection limit | Underlying Channel count | In-flight bytes/requests per Channel |
| Global byte budget | Total admitted application data | Unaccounted bytes, allocator pools |
| `WriteBufferWaterMark` | Netty per-Channel pending outbound writes | Worker queues and app caches |
| Bounded executor queue | Pending task count | Payload size per task |
| Request/message deadline | Holding resources too long | Bursts right before the deadline |

### Observing Writability

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Throttle/pause producer generating outbound responses.
    } else {
        // Consider resuming if other quotas also allow.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

This is an illustrative callback handler. `Channel.isWritable` depends on outbound watermark settings; it **does not measure all** memory held by `ByteBuf`s in task queues, aggregators, or application maps.

### AUTO_READ Is Not a Memory Release Command

You can pause auto-read when downstream is overloaded:

~~~java
// Execute on the Channel's appropriate executor.
ctx.channel().config().setAutoRead(false);

// When quota has been returned and Channel is still active:
if (ctx.channel().isActive() && canResume()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

**`canResume()`** is an application policy (quota/worker/timer rules), not a built-in Netty API. Never turn off `AUTO_READ` and forget the resume signal. Pausing inbound reads does not release WebSocket frames already held by the application, nor does it immediately drain data sitting in the kernel's TCP receive buffer.

### Concurrent Connections and Quotas

Even if each message is capped at 64 KiB, thousands of Channels aggregating near that limit simultaneously can create heavy memory pressure. You need a process-wide total quota, connection limits, fragment-completion deadlines, active message counts, and rejected request tracking. Under bursty workloads, per-connection limits alone are insufficient.

### JavaScript Clients Must Also Watch Their Backlog

Browsers expose **`WebSocket.bufferedAmount`** to estimate bytes queued for sending. Applications should not call `send` in an unbounded loop while `bufferedAmount` is climbing. Set thresholds and drop policies appropriate to the data type—for instance, droppable telemetry can be handled differently from commands requiring delivery.

## 23. Security of Text/Binary WebSockets

**A successful handshake is not authorization for every message**. Distinguish three boundaries:

1. **Transport:** TLS, certificate validation, downgrade prevention; `wss://`.
2. **Session/handshake:** Origin policy (especially browsers), authentication, session expiry, subprotocol selection.
3. **Application message:** schema version, type, requestId, per-operation authorization, quotas, rate limits, input validation.

### Origin Is Not Authentication

Browsers send **`Origin`** in the WebSocket handshake so the server can enforce cross-origin policy. Servers should check an Origin allowlist per application architecture. However, non-browser clients can set `Origin` arbitrarily, so **never treat Origin as proof of identity**. The browser WebSocket API also does not enforce Same-Origin Policy like fetch CORS on a WebSocket endpoint; therefore server-side Origin/CSRF-like checks are critical if using cookie auth.

### Inputs That Must Be Rejected

- Unmasked client WebSocket frames or unsupported reserved opcodes/RSV bits.
- Text messages with malformed UTF-8; close 1007.
- Text/JSON payloads exceeding quotas, excessive nesting, unexpected fields.
- Binary envelopes with missing headers, mismatched lengths, or unsupported versions/types.
- `ByteBuf` where `dataLength` does not match actual available bytes.
- Incomplete fragmented messages holding resources for too long.
- Fragmented control frames or control payloads longer than 125 bytes.
- Decompressed output exceeding limits; excessively expanding payloads.
- Clients unauthorized to execute an operation even after completing the handshake.

**Do not log full untrusted text or binary payloads**, especially user data, tokens, files, or images. Log frame type, size, message type, connection/session ID, close status, normalized rejection reason, and processing latency.

## 24. Integration Testing: Verifying Browsers, TCP, TLS, and Protocol Handlers

`EmbeddedChannel` is great for testing handlers and fragment ownership, but it cannot test the full HTTP Upgrade or a real socket environment.

| Scenario | How to test | Expectation |
| --- | --- | --- |
| Browser sends String | `new WebSocket` + send String | Server receives `TextWebSocketFrame` |
| Browser sends ArrayBuffer | Big-endian `DataView` + send ArrayBuffer | Server receives `BinaryWebSocketFrame` |
| Browser receives binary | `binaryType=arraybuffer` | Bytes match Binary Echo v1 |
| Text with emoji | Multi-byte UTF-8 | Correct Unicode echo |
| Invalid UTF-8 text | Low-level WebSocket client sends malformed bytes | Close 1007 / connection fails |
| Unmasked client frame | Raw TCP after Upgrade | Server decoder rejects |
| Fragmented UTF-8 text | Text FIN=0 + Continuation FIN=1 | Valid message after reassembly |
| Interleaved Ping | Ping between data fragments | Correct Pong, data message intact |
| Bad binary length | Version/type/length mismatch | Application rejects without losing sync |
| Oversized message | Many continuation fragments | Total message limit enforced |
| Slow-reading client | Stop receiving responses | Watermarks/backpressure, no unbounded queue |
| TLS | `wss://` with valid certificate | Handshake/frames work through `SslHandler` |
| Mid-message disconnect | Close TCP before final continuation | Not processed as success, quota cleaned up |
| Reverse proxy | Browser → proxy → Netty | Upgrade headers/timeouts correct, no unbounded buffering |
| Many concurrent connections | Load test many WebSocket sessions | Global limits, latency, and memory remain stable |

**You cannot force each TCP write to equal one `channelRead`.** To test every exact split point deterministically, use `EmbeddedChannel` with frame objects or the wire-level protocol decoder. Integration tests verify end-to-end semantics and connection lifecycle.

### HandshakeComplete Is the Exact Milestone to Begin Communication

Netty's `WebSocketServerProtocolHandler` emits an event indicating the handshake succeeded. A handler can listen:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) throws Exception {
    if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
        // Connection is Upgraded; safe to send data frames
        // if application policy permits.
        handshakeMetric.increment();
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

This is a handler excerpt: **`handshakeMetric`** represents an application metric counter. Do not send `WebSocketFrame` before the handshake succeeds; before `101`, the Channel is still operating under HTTP.

### TLS, Proxies, and Message Size

Proxies may time out idle WebSocket connections, enforce frame or message limits different from the backend, and change how data is buffered. Keepalive/idle-close settings and max payload configs must be consistent across hops. Ping/Pong helps observe liveness, yet does not replace application deadlines.

## 25. Diagnosing Common Payload Encoding Errors

| Symptom | Possible cause | Verification / fix |
| --- | --- | --- |
| Browser receives Blob instead of ArrayBuffer | Default `binaryType` is `blob` | Set `binaryType=arraybuffer` before receiving |
| Binary payload parsed as UTF-8 by server | Handler mistakes Binary for Text | Check `instanceof`/opcode, explicit schema |
| Vietnamese diacritics corrupted | Inconsistent charset, decoding per fragment | Use UTF-8 across the whole message, test multi-byte splits |
| Valid JSON rejected as unsupported by server | Missing/different version or type | Publish application schema and test fields |
| Binary `requestId` becomes negative | Using `readInt` for unsigned field | Use `getUnsignedInt` and `long` |
| Binary message gets wrong length | Confusing big-endian/little-endian or including header in length | Use `DataView` `littleEndian=false` and `getUnsignedShort` |
| Payload short by 1 byte causes over-read | Not comparing `readableBytes` with header+length | Validate before `get`/`read`/`copy` |
| Echoing `ByteBuf` throws `IllegalReferenceCountException` | Holding input after `SimpleChannelInboundHandler` autoRelease | Allocate new output or retain/copy with clear ownership |
| Memory grows despite small frames | Many continuations in one message / many Channels | Message limits, deadlines, global budget |
| Two Pongs for one Ping | Two handlers both handling control frames | Choose a single owner at the protocol layer |
| Invalid text is not closed | Only calling `text()` with decoder replacing bad bytes | Strict UTF-8 validator and test 1007 |
| Text frame treated prematurely as complete message | Not checking FIN/Continuation | `WebSocketFrameAggregator` or state machine |
| Raw TCP client sending unmasked frame blocked | RFC requires client masking | Use standard WebSocket client, do not relax mask mismatch |
| 1009 when sending large upload | Max frame or max message exceeded | Chunk/stream per contract; raise quota only after profiling |
| Server returns text when browser expects binary | Application used the wrong frame constructor | Use `BinaryWebSocketFrame` for binary payloads |
| Data lost after Close | Sending more frames while closing | Stop producer, manage close handshake |
| WebSocket fails to connect on HTTPS page | Calling `ws://` from a secure context | Use `wss://` with valid TLS |
| Proxy times out when idle | Mismatched idle timeouts across hops | Configure heartbeat/policy and deadlines |
| CPU spikes after enabling compression | `permessage-deflate`, high compression ratios | Cap decompressed bytes, verify negotiation |
| Single message error kills whole Channel | Not distinguishing protocol vs. app errors | Fail WS on invalid text; app error per subprotocol |

### Difference Between Wire Error, Schema Error, and Business Error

~~~text
1. Invalid RFC 6455 frame
   → Handled by WebSocket decoder/protocol handler, usually close 1002.

2. Invalid UTF-8 text
   → Close 1007, do not convert to String with replacement characters.

3. Binary envelope has wrong version/type/length
   → Application error or close 1008/1003 per contract.

4. Valid JSON format but missing permissions or bad business data
   → Application error message/response, do not automatically close socket.

5. Outbound write fails or peer disconnects
   → Clean up/fail pending requests, do not blindly send additional error frames.
~~~

## 26. Design and Code Review Checklist

Before deploying WebSocket text/binary on Netty, answer these questions:

1. Have client and server agreed on **Text UTF-8** vs **Binary** for each message type?
2. If using JSON, are version, type, requestId, schema limits, and parser limits defined?
3. If using binary, are offset tables, field sizes, signedness, byte order, and test vectors defined?
4. Do all byte counts use **`readableBytes`** and validate bounds before allocation/parsing?
5. Is UTF-8 validated on the **reassembled message**, rather than each fragment independently?
6. Are WebSocket opcodes (Text/Binary) distinguished from application `messageType`?
7. Does the client mask all frames to the server and does the server leave downward frames unmasked?
8. Are RSV bits used only after extension negotiation?
9. Do control frames have **`FIN=1`**, payload ≤ 125 bytes, and a single processing owner?
10. Are there separate limits for **frame**, **message**, **application payload**, and **global in-flight bytes**?
11. Are there deadlines for fragmented messages and idle/handshake connections?
12. Are stateful handlers created per Channel or storing state safely?
13. Is every `ByteBuf` retained/released/handed off exactly once, including errors and shutdown?
14. Are there `EmbeddedChannel` tests for Text, Binary, Unicode, unsigned IDs, malformed inputs, and fragmentation?
15. Are there wire-encoder tests confirming opcodes/masking, not only frame-object tests?
16. Are there real socket tests via browsers, TLS, and reverse proxies?
17. Are **`Channel.isWritable`**, write failures, queue depth, and browser `bufferedAmount` monitored?
18. Are close statuses 1000/1002/1007/1008/1009 classified per protocol?
19. Are Origin, authentication, authorization, and abuse protections enforced on long-lived connections?
20. Are decompression, heap/direct memory, CPU, and message rates bounded?

## 27. Hands-On Exercises and Self-Assessment Questions

1. Why does a `TextWebSocketFrame` containing JSON not mean Netty parses JSON automatically?
2. How many UTF-8 bytes does the string `"Xin chào"` have? Explain why Java's `String.length()` can differ.
3. A binary frame contains bytes `FF 00 80`. Is that valid at the WebSocket layer? What if sent as Text?
4. Distinguish **frame payload length**, **message length**, and **binary envelope `dataLength`**.
5. Why use `getUnsignedInt` instead of `getInt` for an unsigned 32-bit `requestId`?
6. Draw the byte layout of Binary Echo v1 with `requestId = 255` and `data = 00 FF`.
7. If `dataLength` declares 5 but only three data bytes are present, at which step should the decoder reject?
8. If Text has byte `C3` in the first fragment and `A9` in the final continuation, is it valid UTF-8? Why?
9. Why can a Ping appear between two data fragments without terminating the message?
10. A connection sends 100 continuation frames of 1 KiB each. Is `maxFramePayloadLength` of 2 KiB enough to block a 100 KiB message?
11. Browser sends `ArrayBuffer`, but the server reads via `text()` and encounters replacement characters. Where is the design bug?
12. If a client sends an unmasked frame, should the server accept it if the payload is valid JSON?
13. Why does masking not provide confidentiality like TLS?
14. In `EmbeddedChannel`, when receiving `BinaryWebSocketFrame`, how do you verify the inbound reference count was released properly?
15. When a message is rejected, should the connection always close? Distinguish protocol violations from application validation.
16. Design a test with a `ByteBuf` having a **non-zero `readerIndex`** to catch codecs that assume payloads start at index 0.
17. Write a coalescing test for multiple different wire frames using low-level Netty encoders/decoders.
18. If `permessage-deflate` is enabled, can compressed length serve as the sole memory quota?
19. Should streaming video across many fragments use a 500 MiB `WebSocketFrameAggregator`? Design a streaming alternative.
20. When `Channel.isWritable` turns false, how should the outbound producer pause so the queue does not accumulate?
21. If the server upgrades binary envelope version 1 to version 2, how will you handle subprotocol negotiation and golden-vector compatibility tests?
22. Once the client has sent a Close frame, why must it not send further business data frames?
23. Is a Pong confirmation of a DB commit? Design an application ACK for Binary Echo v1.
24. Explain why tests constructing `WebSocketFrame` objects do not verify masking; which layer must be tested?
25. Build a load test with many Channels fragmenting and slow-reading clients; list the metrics to observe.

## 28. References and Summary

- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): frame format, opcodes, fragmentation, masking, UTF-8 validity, control frames, and close handshake.
- [Netty 4.1 — WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html): handshake, Ping/Pong/Close, and forwarding Text/Binary to downstream handlers.
- [Netty 4.1 — WebSocketServerProtocolConfig.Builder](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.Builder.html): `maxFramePayloadLength`, UTF-8 validator, extensions, handshake timeout, and options.
- [Netty 4.1 — TextWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/TextWebSocketFrame.html): constructors and UTF-8 text payload.
- [Netty 4.1 — BinaryWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/BinaryWebSocketFrame.html): `ByteBuf` payload and reference counting.
- [Netty 4.1 — ContinuationWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/ContinuationWebSocketFrame.html): fragmented message.
- [Netty 4.1 — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html): reassembling messages within `maxContentLength`.
- [Netty 4.1 — WebSocket08FrameEncoder](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocket08FrameEncoder.html): encoding wire bytes with/without masking.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): testing inbound/outbound pipelines in memory.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release, and leak detection.

Code snippets and tests use the Netty **4.1.x** API and JUnit 5. When running in practice, verify the exact Netty dependency version, protocol handler configuration, and application schema; the worker has not executed Gradle/tests or specialist Content QA in STEP 4.

**Takeaway:** `TextWebSocketFrame` carries a **UTF-8 text message**; `BinaryWebSocketFrame` carries **arbitrary bytes** in an application-defined format. Frames and messages can differ under fragmentation, so UTF-8 must be checked across the **entire message**, binary lengths must be validated before reading/allocating, and masking/unmasking belongs to the WebSocket codec rather than the application payload. Use a **Netty protocol handler + message aggregator or streaming state machine**, cap frame/message/global concurrency, manage `ByteBuf` ownership properly, and test both `WebSocketFrame` objects and wire bytes. That is the foundation for reliable and safe text/binary exchange over asynchronous Netty connections.
