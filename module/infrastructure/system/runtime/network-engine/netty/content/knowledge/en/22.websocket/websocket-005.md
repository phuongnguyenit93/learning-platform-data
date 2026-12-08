# Continuation Frames and Fragmented Messages

## 1. Context: A WebSocket Message Does Not Necessarily Fit in One Frame

A chat, event-streaming, or real-time update application uses WebSocket over Netty. The client sends a large text message; the server may receive multiple consecutive WebSocket data frames before the entire message is complete:

```text
Client → Server:
  TEXT          FIN=0  payload="Xin chào, "
  CONTINUATION  FIN=0  payload="hệ thống "
  PING          FIN=1  payload="hb"
  CONTINUATION  FIN=1  payload="Netty!"

Final text message:
  "Xin chào, hệ thống Netty!"
```

A common mistake is treating **each frame** as a complete business message. In that case, the server might pass three separate pieces into the business handler, parse incomplete JSON, or mistakenly conclude the client sent malformed data. Another mistake is waiting for all fragments while **ignoring PING**, causing the connection to be judged unresponsive even while data is actively flowing.

The lesson **"Continuation Frames and Fragmented Messages"** belongs to the **WebSocket** chapter of the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, focusing on asynchronous network clients/servers with Netty, `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports, while practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding blocking the `EventLoop`.

**Learning Outcomes:** Understand `FIN` and `opcode=0`, distinguish frame/message/transport segmentation, handle interleaved control frames, decode UTF-8 across fragments, choose between `WebSocketFrameAggregator` and a streaming handler, protect memory, and test the lifecycle properly.

## 2. Three Boundaries You Must Distinguish

| Boundary | Unit | Who defines it? | Meaning |
| --- | --- | --- | --- |
| TCP segment / socket read | Portion of byte stream | TCP, OS, network | Has no WebSocket message boundaries |
| WebSocket frame | FIN, opcode, payload length, masking... | WebSocket framing codec | A single data or control frame |
| WebSocket message | Text/binary message, possibly multiple frames | WebSocket protocol | The unit of content business logic wants to process |

A single WebSocket frame can be split across multiple TCP reads; conversely, multiple WebSocket frames can arrive in the same TCP read. Netty's WebSocket frame decoder handles this byte framing before the business handler receives `WebSocketFrame` objects.

**Do not infer the number of frames or messages from the number of `channelRead` calls.** For instance, a single message can span multiple frames and dozens of TCP reads.

### 2.1. Two Main WebSocket Message Data Types

- **Text message:** content is valid UTF-8 across the entire message.
- **Binary message:** content is an arbitrary byte sequence defined by the application.

WebSocket itself does not define JSON, Protobuf, text commands, or business schemas. A text message may contain JSON, but JSON parsing should happen only once the message is complete or when a true incremental parser understands chunked input.

### 2.2. Data Frames and Control Frames

Data frames use opcode `0x1` (text) or `0x2` (binary) for the opening frame, optionally followed by continuation frames with opcode `0x0`. Control frames use opcodes `0x8` (close), `0x9` (ping), and `0xA` (pong); they follow different rules from data fragments.

## 3. RFC 6455: FIN, Opcode, and Payload Length

A WebSocket frame header contains these key fields:

```text
Byte 0:
  FIN (1 bit) | RSV1 | RSV2 | RSV3 | opcode (4 bits)

Byte 1:
  MASK (1 bit) | payload length (7 bits)
                  126 → extra 16-bit length
                  127 → extra 64-bit length per RFC limits

Optional:
  4 B masking key (when MASK=1)
  payload bytes
```

| Field | Role | Rules to remember |
| --- | --- | --- |
| `FIN` | Whether this frame ends the current message | `FIN=1` on the final frame of a message |
| `opcode` | Frame type | Text=1, Binary=2, Continuation=0, Close=8, Ping=9, Pong=10 |
| `RSV1/2/3` | Extension bits | Equal to 0 unless an extension is negotiated |
| `MASK` | Client-to-server masking | Client must mask frames sent to server; server does not mask frames sent to client |
| Payload length | Number of payload bytes in **this frame** | Does not represent total message length by itself |
| Masking key | 4-byte XOR mask | Mitigates a class of intermediary issues, **not encryption** |

### 3.1. FIN Is Not TCP FIN

WebSocket's `FIN` is **not** TCP FIN. WebSocket `FIN` marks the end of **one message** at the protocol layer; TCP FIN signals the end of a transmission direction on the TCP connection. A WebSocket connection can send thousands of messages with `FIN=1` without closing the socket.

### 3.2. FIN=1 Does Not Mean Connection Close

An unfragmented text frame typically has `opcode=0x1, FIN=1`. The message completes, while the WebSocket connection stays open for subsequent messages.

### 3.3. Encoded Payload Length Does Not Define a Safe Limit

The RFC permits huge frame payload lengths, but applications must enforce per-frame limits and **total message limits** based on available resources. Do not allocate multi-GB objects simply because the wire format has a wide length field.

## 4. Rules for Forming a Fragmented Message

A valid fragmented message has the structure:

```text
TEXT or BINARY frame: FIN=0
  → zero or more CONTINUATION frames: FIN=0
  → final CONTINUATION frame: FIN=1
```

Unfragmented message:

```text
TEXT or BINARY frame: FIN=1
```

Binary example:

```text
BINARY       opcode=0x2 FIN=0  data: [01 02]
CONTINUATION opcode=0x0 FIN=0  data: [03 04]
CONTINUATION opcode=0x0 FIN=1  data: [05]
=> Binary message bytes: 01 02 03 04 05
```

A continuation frame **has no message type of its own**. It continues the message type established by the first data frame. Thus the same `opcode=0x0` can continue either a text message or a binary message, without starting a new message.

### 4.1. An Opener Cannot Finish Before the Final Fragment

Once `TEXT FIN=0` or `BINARY FIN=0` has been received, the message remains open until a continuation carrying `FIN=1` arrives, or the connection/stream is closed due to error.

### 4.2. Continuation with an Empty Payload

A continuation payload can be empty if framing is valid. An empty final continuation can still terminate the message. Do not assume `readableBytes()==0` means "not a real frame" or "ignore FIN."

### 4.3. Frame Segmentation Does Not Create Multiple Messages

Message semantics apply to the **combined** payload of the data fragments in order; application-level metadata embedded inside the payload must also be parsed per message, not per frame.

## 5. Receiver State Machine

A parser/handler needs to know which state it is in:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Idle: TEXT/BINARY FIN=1 (complete message)
    Idle --> FragmentingText: TEXT FIN=0
    Idle --> FragmentingBinary: BINARY FIN=0
    FragmentingText --> FragmentingText: CONT FIN=0
    FragmentingText --> Idle: CONT FIN=1
    FragmentingBinary --> FragmentingBinary: CONT FIN=0
    FragmentingBinary --> Idle: CONT FIN=1
    Idle --> ProtocolError: Unexpected CONT
    FragmentingText --> ProtocolError: New TEXT/BINARY
    FragmentingBinary --> ProtocolError: New TEXT/BINARY
    ProtocolError --> [*]
```

The model above omits control frames for clarity; PING/PONG/CLOSE may appear while a fragmented message is open per RFC rules.

**State ownership:** In Netty, fragmentation state should belong to an individual WebSocket Channel/connection—never use a shared static variable across multiple clients. If using `WebSocketFrameAggregator`, it already maintains the aggregation state for the inbound stream.

### 5.1. Do Not Open a New Data Message While the Previous One Is Unfinished

Invalid example:

```text
TEXT          FIN=0  "part one"
BINARY        FIN=1  [01 02]     ← invalid while fragmented text is still open
CONTINUATION  FIN=1  "part two"
```

Under standard WebSocket protocol, fragments of two data messages **must not interleave**, unless an explicitly negotiated extension permits interleaving. RFC 6455 does not allow it by default.

### 5.2. Initial Continuation Without an Opener

Example:

```text
CONTINUATION FIN=1  "hello"
```

If there was no preceding text/binary frame with `FIN=0`, this continuation is invalid. The handler or WebSocket decoder must close with an appropriate protocol error rather than "guessing" it to be a text message.

### 5.3. Do Not Rely on Fragment Count to Measure Completeness

A message can have 2, 3, 100 fragments, or empty continuations. The standard completion marker is `FIN` on the last fragment, not a fixed fragment count unless the application defines a separate envelope.

## 6. Control Frames Can Interleave Between Data Fragments

RFC 6455 allows control frames to appear between frames of a fragmented message:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    C->>S: TEXT FIN=0 ("long-")
    C->>S: CONT FIN=0 ("message-")
    C->>S: PING FIN=1 ("heartbeat")
    S-->>C: PONG FIN=1 ("heartbeat")
    C->>S: CONT FIN=1 ("done")
    Note over S: Complete text message: long-message-done
```

Control frames have **their own rules**:

- Must not be fragmented: control frames must have `FIN=1`.
- Maximum payload length is **125 bytes**.
- May interleave between data fragments.
- Ping should be handled promptly rather than waiting for an entire large message to finish.
- Pong is a control frame, not part of a text/binary message.
- Close requires lifecycle handling; do not wait for the next continuation to finish business work.

### 6.1. Why Are Interleaved PINGs Important?

If the server had to wait until a large upload/download finished before answering PING, the connection might be deemed "dead" while bytes are still flowing. Control frames keep responsiveness intact in the middle of fragmented messages.

### 6.2. Control Frames Do Not Contribute to the Message Body

If receiving `TEXT("A", FIN=0)`, `PING("x")`, `CONT("B", FIN=1)`, the final text body is `"AB"`. The `"x"` payload of PING is not appended to the message.

### 6.3. Do Not Fragment PING or CLOSE

Wrong:

```text
PING FIN=0
CONT FIN=1
```

Control frames cannot act as the opener for a fragmented message. If you need a long business heartbeat message, send a separate text/binary message with its own schema; do not alter Ping/Pong rules.

## 7. Valid and Invalid Frame Sequences

| Sequence (abbreviated) | Valid? | Explanation |
| --- | --- | --- |
| TEXT(FIN=1) | Yes | An unfragmented text message |
| BINARY(FIN=1) | Yes | An unfragmented binary message |
| TEXT(FIN=0), CONT(FIN=1) | Yes | Text split across two frames |
| BINARY(0), CONT(0), CONT(1) | Yes | Binary split across three frames |
| TEXT(0), PING(1), CONT(1) | Yes | Interleaved Ping |
| TEXT(0), PONG(1), CONT(1) | Yes | Interleaved Pong |
| CONT(1) while idle | **No** | No opener |
| TEXT(0), TEXT(1) | **No** | New data message opened while previous is incomplete |
| BINARY(0), TEXT(1) | **No** | Two data messages interleaved |
| PING(FIN=0) | **No** | Control frames must not be fragmented |
| PING with 126 B payload | **No** | Control frame exceeds 125 bytes |
| TEXT(0), CLOSE(1) | CLOSE can be received | Close ends the session; do not assemble the incomplete message |

When encountering a protocol error, WebSocket Close status code **1002 (protocol error)** is typically used and the connection is closed cleanly. For invalid UTF-8 text, code **1007 (invalid frame payload data)** may be more appropriate; for exceeding message limits, **1009 (message too big)** can be used. Do not emit a single code for every failure without categorizing.

## 8. Text Message UTF-8 Can Be Split Across Two Frames

A WebSocket text message must be valid UTF-8 **after reassembling the entire payload**. Each individual fragment is not required to hold an independent complete UTF-8 string.

For example, the `€` character has UTF-8 bytes `E2 82 AC`, which can be split:

```text
TEXT FIN=0:         E2 82
CONTINUATION FIN=1: AC

Combined message bytes: E2 82 AC
UTF-8 decoded text:  €
```

**Wrong:** calling `TextWebSocketFrame.text()` immediately on the first frame containing the two bytes `E2 82` and parsing that text fragment as a complete message. This can inject replacement characters or corrupt Unicode meaning.

**Right:** assemble bytes then decode/validate UTF-8, or use an **incremental UTF-8 decoder** that preserves state across fragments.

### 8.1. Do Not Parse JSON on Frame Boundaries

JSON text `{"name":"An","count":2}` can be split at any valid WebSocket frame byte boundary, even mid-multi-byte UTF-8 character. Parsing JSON on a `TextWebSocketFrame(fin=false)` can fail even when the complete message is completely valid.

### 8.2. Utf8FrameValidator in Netty

Netty provides `Utf8FrameValidator` to validate UTF-8 on WebSocket text frames, including fragmented data via handler state. Place it where it sees frames per the protocol/extension pipeline. Even after aggregating into a single complete `TextWebSocketFrame`, proper validation is still required if text data comes from untrusted clients.

Do not assume `ByteBuf.toString(StandardCharsets.UTF_8)` automatically **rejects** all malformed byte sequences; default decoding can replace bad bytes. For contracts requiring strict UTF-8, validate explicitly before business parsing.

### 8.3. Do Not Apply UTF-8 to Binary Messages

Binary messages are arbitrary bytes. Do not force them into UTF-8 Strings unless the business protocol specifies that the payload is encoded text.

## 9. Fragment Size Differs from Message Size

Each individual frame may be small, yet a message can be huge because it contains many fragments.

Example:

```text
Max frame payload:   64 KiB
100 fragments × 60 KiB ≈ 6 MiB in one message
```

Setting `maxFramePayloadLength` on the frame decoder alone is **not enough** to protect the system from a message with thousands of individually valid fragments.

Limits to enforce:

- Max frame payload bytes: prevent oversized single frames.
- Max **total message bytes**: sum of bytes across all data fragments.
- Max fragments per message: curb overhead from tiny fragments.
- Max duration to receive an incomplete message.
- Max pending application work per connection.
- Max aggregate memory across the entire server.
- Max concurrent connections and worker queues.
- Max CPU per message for decode/decompress/parse.

### 9.1. Check Before Adding to Avoid Overflow

```java
long chunkBytes = frame.content().readableBytes();

if (chunkBytes > maxMessageBytes - bytesSeen) {
    // Total exceeds limit; do not add first and check overflow afterward.
    closeForMessageTooBig();
} else {
    bytesSeen += chunkBytes;
}
```

Maintain `bytesSeen <= maxMessageBytes` as an invariant. Although `long` has a vast range, avoid unchecked addition; if limits are set too high, any flow can still lead to OOM.

### 9.2. Quotas Do Not Replace Flow Control/Backpressure

A sender can transmit faster than the consumer processes, growing `ByteBuf`s and task queues even when every message is under the max limit. Enforce rate limits, outbound writability signals, bounded application queues, and streaming/cancellation when needed.

## 10. WebSocket Frame Classes in Netty

Netty 4.x provides frame types in `io.netty.handler.codec.http.websocketx`:

| Class | Role | Can be part of a fragmented data message? |
| --- | --- | --- |
| `TextWebSocketFrame` | Opening text frame | Yes, FIN can be false |
| `BinaryWebSocketFrame` | Opening binary frame | Yes, FIN can be false |
| `ContinuationWebSocketFrame` | Subsequent frames | Yes, until FIN=true |
| `PingWebSocketFrame` | Control ping | Does not append to message |
| `PongWebSocketFrame` | Control pong | Does not append to message |
| `CloseWebSocketFrame` | Control close | Stops/closes per handshake |
| `WebSocketFrame` | Base class | `content()`, `isFinalFragment()`, `rsv()` |

Key methods:

```java
boolean finalFrame = frame.isFinalFragment();
int extensionBits = frame.rsv();
int payloadBytes = frame.content().readableBytes();
ByteBuf payload = frame.content();
```

`WebSocketFrame.content()` owns a reference-counted `ByteBuf`. If a handler receives the frame in `SimpleChannelInboundHandler<WebSocketFrame>` with autoRelease, the buffer may no longer be valid after the callback.

### 10.1. Creating Outbound Data Fragments

```java
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import java.nio.charset.StandardCharsets;

TextWebSocketFrame opener = new TextWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("Xin ", StandardCharsets.UTF_8));

ContinuationWebSocketFrame middle = new ContinuationWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("chào ", StandardCharsets.UTF_8));

ContinuationWebSocketFrame closer = new ContinuationWebSocketFrame(
    true, 0,
    Unpooled.copiedBuffer("Netty!", StandardCharsets.UTF_8));
```

Total payload is `"Xin chào Netty!"`; the opener determines that this is a text message, while continuations have no separate text opcode. The example aligns fragment boundaries with complete words for readability; the protocol does not require each fragment to be an independent UTF-8 string.

### 10.2. RSV Bits and Extension Negotiation

`rsv=0` is appropriate when not using an extension that relies on RSV. If the handshake negotiates compression/extensions, RSV semantics must follow that extension; do not set RSV bits manually or assume all fragments carry arbitrary RSV values identically.

## 11. Two Strategies for Handling Fragmented Messages in Netty

**Strategy A — Aggregate:** use `WebSocketFrameAggregator` to turn multiple data fragments into a single complete frame, then let the business handler parse once. Easy to implement and suitable for small, capped text/JSON or binary messages.

**Strategy B — Streaming/incremental:** process each `TextWebSocketFrame`/`BinaryWebSocketFrame`/`ContinuationWebSocketFrame` with a state machine, enforcing a per-message budget and lifecycle. Suitable for large payloads, streaming parsers, or chunked binary processing.

| Criterion | WebSocketFrameAggregator | Custom streaming handler |
| --- | --- | --- |
| What does the business handler see? | Combined message | Individual fragments + events |
| Complexity | Low | Higher |
| Memory | Holds entire message until done | Can consume chunks without buffering whole body |
| UTF-8 | Validated after combining or by upstream validator | Incremental UTF-8 validator requires state |
| Max message bytes | Aggregator's max content length | Tracked manually across total |
| Incomplete message deadline | Needs separate timeout policy | Needs separate timeout policy |
| PING/PONG/CLOSE | Separate control path per pipeline | Must handle/forward properly |
| Best suited for | Small API/event messages | Large binary/uploads/streaming |

**Note:** the aggregator solves *reassembly*; it does not turn WebSocket into an application-level reliable messaging protocol, provide business ACKs, or replace auth/quotas.

## 12. Handshake and WebSocket Server Pipeline

WebSocket transmits messages only after the HTTP handshake succeeds. A common HTTP/1.1 Upgrade pipeline in Netty 4.x:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.Utf8FrameValidator;

public final class WebSocketServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_HTTP_HANDSHAKE_BYTES = 16 * 1024;
    private static final int MAX_AGGREGATED_MESSAGE_BYTES = 256 * 1024;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new HttpServerCodec(),
            new HttpObjectAggregator(MAX_HTTP_HANDSHAKE_BYTES),
            new WebSocketServerProtocolHandler(
                "/ws", null, true, 64 * 1024),
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(MAX_AGGREGATED_MESSAGE_BYTES),
            new CompleteMessageHandler()
        );
    }
}
```

**Roles:**

1. `HttpServerCodec` decodes the HTTP/1.1 Upgrade handshake.
2. `HttpObjectAggregator` assembles the HTTP request for the handshake, not WebSocket messages.
3. `WebSocketServerProtocolHandler` performs protocol handshake/mode switch and manages certain control frames.
4. `Utf8FrameValidator` validates text frames.
5. `WebSocketFrameAggregator` combines fragmented data messages into a complete frame and bounds total payload.
6. `CompleteMessageHandler` receives complete messages.

This example is for WebSocket over HTTP/1.1 Upgrade. WebSocket over HTTP/2 (extended CONNECT) uses a different setup—do **not** take this HTTP/1.1 Upgrade pipeline verbatim and apply it to an h2 stream.

### 12.1. The Two Limits 64 KiB and 256 KiB Are Not the Same

The protocol handler's frame payload limit applies to a **single frame**, whereas `WebSocketFrameAggregator(MAX_AGGREGATED_MESSAGE_BYTES)` limits the **message after aggregation**. Do not tune only one value and assume both layers are protected.

### 12.2. Which Handler Processes Control Frames?

Depending on `WebSocketServerProtocolHandler` and Netty version config, PING may be handled/replied to with PONG automatically, and CLOSE handled per close handshake before reaching the business handler; PONG may be forwarded or dropped depending on config. **Do not assume every control frame reaches `CompleteMessageHandler`.** If separate metrics for ping/close are needed, install an observing handler in the right spot or listen for published lifecycle events.

### 12.3. HttpObjectAggregator Differs from WebSocketFrameAggregator

`HttpObjectAggregator` combines `HttpContent` chunks during the HTTP handshake/HTTP traffic phase; it **does not** combine `ContinuationWebSocketFrame`. You need `WebSocketFrameAggregator` or a custom state machine to handle fragmented WebSocket messages.

## 13. Handler Receiving Only Complete Messages After Aggregation

A simple business handler suitable for small JSON/text events:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;

import java.nio.charset.StandardCharsets;

public final class CompleteMessageHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame text = (TextWebSocketFrame) frame;

            // After WebSocketFrameAggregator: text is an assembled message.
            if (!text.isFinalFragment()) {
                throw new IllegalStateException(
                    "Expected aggregated text message");
            }

            String payload = text.text();
            handleTextMessage(ctx, payload);
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            BinaryWebSocketFrame binary = (BinaryWebSocketFrame) frame;

            if (!binary.isFinalFragment()) {
                throw new IllegalStateException(
                    "Expected aggregated binary message");
            }

            // Copy if business logic processes asynchronously.
            byte[] bytes = new byte[binary.content().readableBytes()];
            binary.content().getBytes(
                binary.content().readerIndex(), bytes);
            handleBinaryMessage(ctx, bytes);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame
                || frame instanceof CloseWebSocketFrame) {
            // Control path is usually handled by protocol handler.
            // Depending on pipeline, they may or may not reach here.
            return;
        }

        // Continuation should not leak into an aggregated business handler.
        throw new IllegalStateException(
            "Unexpected frame type: " + frame.getClass());
    }

    private void handleTextMessage(
            ChannelHandlerContext ctx, String payload) {
        // Validate schema and dispatch asynchronously per application.
        System.out.println("Text message chars=" + payload.length());
    }

    private void handleBinaryMessage(
            ChannelHandlerContext ctx, byte[] bytes) {
        System.out.println("Binary message bytes=" + bytes.length);
    }
}
```

This handler illustrates data ownership and frame types. Production should not log raw payloads or use `System.out` on hot paths; use bounded async processing and validation.

### 13.1. Why Not Manually Release Inbound Frames in channelRead0?

`SimpleChannelInboundHandler<WebSocketFrame>` auto-releases the message after the callback by default; `WebSocketFrame` holds a `ByteBuf`. Calling `frame.release()` manually causes Netty to auto-release again after the callback, risking a double release.

### 13.2. Content Can Be a Composite Buffer

The aggregator can produce a composite buffer representing multiple fragments. Do not assume `frame.content().array()` is always valid or that the buffer has a contiguous backing array; use `readableBytes()`, `getBytes()`, `ByteBufInputStream`, or storage-agnostic access APIs.

### 13.3. Checking decoderResult and Error Paths

A protocol error may be caught ahead of the business handler by the decoder/validator. When the handler receives a message, schema validation (JSON shape, binary envelope, auth rules), CPU limits, and exception handling per close-code policy are still required.

## 14. Testing Message Reassembly with EmbeddedChannel

An important test from the initial draft must be retained: a text message split across two frames must become **one** complete `TextWebSocketFrame`. `EmbeddedChannel` lets us verify aggregator behavior and reference counting without opening a real TCP socket.

### 14.1. Two Fragments Form One Message

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentAggregationTest {
    @Test
    void aggregatesTextFragmentsIntoOneMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new WebSocketFrameAggregator(1024));

        try {
            boolean firstProducedOutput = channel.writeInbound(
                new TextWebSocketFrame(
                    false, 0,
                    Unpooled.copiedBuffer(
                        "Xin ", StandardCharsets.UTF_8)));

            assertFalse(firstProducedOutput);
            assertNull(channel.readInbound());

            boolean finalProducedOutput = channel.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.copiedBuffer(
                        "chào", StandardCharsets.UTF_8)));

            assertTrue(finalProducedOutput);

            TextWebSocketFrame message = channel.readInbound();
            assertNotNull(message);

            try {
                assertTrue(message.isFinalFragment());
                assertEquals("Xin chào", message.text());
                assertEquals(0, message.rsv());
            } finally {
                // readInbound transfers output ownership to the test.
                message.release();
            }

            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Key checks: after the `FIN=false` opener, no complete message goes downstream to the business handler; only after the `FIN=true` continuation is output produced. The aggregator takes ownership of the inbound frames, and the test must release the frame retrieved via `readInbound()`.

### 14.2. UTF-8 Split Across Two Frames

A deeper test puts `Utf8FrameValidator` ahead of the aggregator and deliberately splits the euro sign `U+20AC` across two fragments.

```java
@Test
void utf8CodePointCanSpanTwoFrames() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new io.netty.handler.codec.http.websocketx.Utf8FrameValidator(),
        new WebSocketFrameAggregator(1024));

    try {
        channel.writeInbound(new TextWebSocketFrame(
            false, 0,
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xE2, (byte) 0x82})));

        assertNull(channel.readInbound());

        channel.writeInbound(new ContinuationWebSocketFrame(
            true, 0,
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xAC})));

        TextWebSocketFrame completed = channel.readInbound();
        assertNotNull(completed);

        try {
            assertEquals("€", completed.text());
        } finally {
            completed.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Both test methods belong to the same class and share imports. Never convert each fragment to a `String` and concatenate: once a decoder replaces a partial byte sequence, the original character cannot be recovered afterward.

### 14.3. What Cannot Be Tested with Only the Aggregator?

`EmbeddedChannel(new WebSocketFrameAggregator(...))` receives **already-decoded objects**, so it does not verify masking keys, RSV bits, control opcode length, or malformed raw frame headers. For wire-level cases, pass **bytes through the appropriate WebSocket frame decoder** or test a loopback client/server after handshake.

## 15. Binary Echo: Preserving Ownership with retainedDuplicate

A useful standalone example from the earlier draft is echoing a binary message **without holding the raw inbound ByteBuf after the handler auto-releases**. Place this handler **after `WebSocketFrameAggregator`** if only complete binary messages are accepted.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;

public final class BinaryEchoHandler
        extends SimpleChannelInboundHandler<BinaryWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

        if (!frame.isFinalFragment()) {
            throw new IllegalStateException(
                "Expected complete binary message");
        }

        // Buffer view keeps a separate reference for the outbound path.
        BinaryWebSocketFrame reply = new BinaryWebSocketFrame(
            frame.content().retainedDuplicate());

        ctx.writeAndFlush(reply)
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Do not release frame manually: autoRelease=true.
    }
}
```

`retainedDuplicate()` creates a view over the same data region while **incrementing `refCnt`** so the outbound frame stays alive after the inbound frame is auto-released. This does not copy the content; do not mutate the underlying bytes while outbound still uses the same memory.

Differences across approaches:

| Approach | Memory/ownership | Behavior |
| --- | --- | --- |
| Passing `frame.content()` directly outbound | Risk of use-after-auto-release, unseparated ownership | **Wrong** without retaining |
| `retainedDuplicate()` | Shares bytes, increments reference | Efficient when bytes are immutable during write |
| `copy()` | Allocates new buffer and copies bytes | Independent data, copy cost |
| `frame.retain()` and forwarding frame itself | Increments `refCnt` of whole frame | Needs exactly one owner per reference; consider pipeline |

If an outbound write throws synchronously before accepting ownership, handle release per contract. Once Netty has accepted the message, do not release it again in the write listener simply because the future failed.

## 16. When Should You Stream Fragments Instead of Aggregating?

Aggregation requires keeping the entire message in RAM until the final frame. That is convenient for small commands/JSON, but costly when:

- Large binary uploads, audio/video chunks, or live data are transferred.
- Thousands of connections simultaneously hold incomplete messages.
- Streaming hashing/checksums or incremental parsing is desired.
- Chunks should be consumed early and memory returned right away.
- Peers may stream slowly or never send `FIN=true`.
- Worker queues and byte pressure over time must be bounded.

For instance, 10,000 connections each holding 128 KiB incomplete consumes roughly 1.22 GiB of payload memory alone, before allocator, Java objects, and network buffers.

### 16.1. Consumer Contract: Borrow Bytes, Do Not Hold Them Arbitrarily

To avoid buffering the full message, the handler can push each chunk to a **synchronous, short, non-blocking** consumer:

```java
import io.netty.buffer.ByteBuf;

public interface BinaryChunkConsumer {
    void onBegin();
    void onChunk(ByteBuf borrowedBytes);
    void onComplete();
    void onAbort(Throwable cause);
}
```

`borrowedBytes` is valid only during the `onChunk` call. The consumer must not keep a reference after the callback unless it copies or retains with its own ownership. If writing to disk/database is needed, offload to a bounded queue with explicit copy/retain/release; never perform blocking I/O on the EventLoop.

### 16.2. Per-Connection State to Manage

```text
state:
  open = false
  bytesSeen = 0
  fragmentsSeen = 0
  timeoutTask = null
  closing = false

BINARY opener (no message open):
  begin message, set deadline, consume payload
  if FIN=1 → complete; else await CONT

CONTINUATION (message open):
  consume payload, check budget
  if FIN=1 → complete; else await CONT

PING / PONG:
  process independently, do not modify bytesSeen

CLOSE / timeout / Channel inactive / handler removed:
  abort incomplete message, cancel timer, cleanup
```

Never share a static variable across multiple WebSocket clients. When a handler holds fields like these, each Channel needs a fresh handler instance; do not annotate with `@Sharable`.

## 17. Netty Example: Binary Streaming with Quotas and Deadlines

The code below is for a pipeline **without `WebSocketFrameAggregator`**, so the handler sees every frame. It supports **binary messages only**, rejects text messages, and enforces limits on total bytes, fragment count, and total completion time.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.TimeUnit;

public final class FragmentedBinaryStreamHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final long MAX_MESSAGE_BYTES = 1024L * 1024;
    private static final int MAX_FRAGMENTS = 512;
    private static final int MESSAGE_TIMEOUT_SECONDS = 30;

    private final BinaryChunkConsumer sink;
    private boolean open;
    private boolean closing;
    private long bytesSeen;
    private int fragmentsSeen;
    private ScheduledFuture<?> timer;

    public FragmentedBinaryStreamHandler(BinaryChunkConsumer sink) {
        this.sink = sink;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (closing) {
            return;
        }

        if (frame instanceof PingWebSocketFrame) {
            // Only use this branch if upstream does not auto-reply Ping.
            ctx.writeAndFlush(
                new PongWebSocketFrame(frame.content().retain()));
            return;
        }

        if (frame instanceof PongWebSocketFrame) {
            return; // Do not add Pong to data message.
        }

        if (frame instanceof CloseWebSocketFrame) {
            abort(new ClosedChannelException());
            closing = true;
            ctx.close();
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            if (open) {
                reject(ctx, 1002, "Interleaved data message");
                return;
            }

            open = true;
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onBegin();

            timer = ctx.executor().schedule(
                () -> {
                    if (open && !closing) {
                        reject(ctx, 1008, "Incomplete message timeout");
                    }
                },
                MESSAGE_TIMEOUT_SECONDS, TimeUnit.SECONDS);

            consume(ctx, frame);
            return;
        }

        if (frame instanceof ContinuationWebSocketFrame) {
            if (!open) {
                reject(ctx, 1002, "Orphan continuation");
                return;
            }
            consume(ctx, frame);
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            reject(ctx,
                open ? 1002 : 1003,
                open ? "Unexpected data opener" : "Binary only");
            return;
        }

        reject(ctx, 1002, "Unexpected frame");
    }

    private void consume(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        int size = frame.content().readableBytes();

        if (fragmentsSeen >= MAX_FRAGMENTS
                || size > MAX_MESSAGE_BYTES - bytesSeen) {
            reject(ctx, 1009, "Message exceeds limits");
            return;
        }

        fragmentsSeen++;
        bytesSeen += size;

        // sink borrows ByteBuf during callback; must not retain reference.
        sink.onChunk(frame.content());

        if (frame.isFinalFragment()) {
            open = false;
            cancelTimer();
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onComplete();
        }
    }

    private void cancelTimer() {
        if (timer != null) {
            timer.cancel(false);
            timer = null;
        }
    }

    private void abort(Throwable cause) {
        cancelTimer();
        if (open) {
            open = false;
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onAbort(cause);
        }
    }

    private void reject(
            ChannelHandlerContext ctx, int code, String reason) {
        if (closing) return;
        closing = true;
        abort(new IllegalStateException(reason));

        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        abort(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        abort(new ClosedChannelException());
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        abort(cause);
        ctx.close();
    }
}
```

### 17.1. Why Doesn't the Callback Retain the Full Message?

The handler feeds each `ByteBuf` to the sink as soon as the frame arrives, and the inbound frame auto-releases after the callback. The sink can update a digest or fast incremental parser without accumulating the entire binary content. That is the main advantage over the aggregator.

### 17.2. PING and CLOSE in a Real Pipeline

The example replies PONG itself to test the **handler in isolation**. In a pipeline containing `WebSocketServerProtocolHandler`, PING/CLOSE are typically handled before reaching the business handler. Do not add duplicate PONG reply logic if upstream already handles it.

### 17.3. The Deadline Must Not Be Extended by PING

The timer starts when receiving the opener and stops after the final `FIN`. A client sending continuous PINGs must not keep an incomplete message alive forever. `IdleStateHandler` is also insufficient because a client can send tiny continuations to reset idle timers.

### 17.4. Limitations of the Sample Code

This code is a learning skeleton, **not** a complete streaming service: consumer callbacks must be non-blocking and must not retain `ByteBuf`; production must also handle exceptions thrown by callbacks, event-loop shutdown, rejected timer scheduling, graceful close handshakes, service-wide quotas, error metrics, bounded offloads, and worker task cancellation.

If `sink.onBegin` or `sink.onComplete` performs side effects and throws an exception, define appropriate rollback/abort semantics for the business logic. WebSocket framing does not decide transaction semantics on its own.

## 18. Sending a Fragmented Message Outbound

A text message can be split into an opener and multiple continuation frames:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;

import java.nio.charset.StandardCharsets;

public final class FragmentedTextSender {
    public static void sendOneMessage(Channel channel) {
        channel.write(new TextWebSocketFrame(
            false, 0,
            Unpooled.copiedBuffer("hello-", StandardCharsets.UTF_8)));

        channel.write(new ContinuationWebSocketFrame(
            false, 0,
            Unpooled.copiedBuffer("large-", StandardCharsets.UTF_8)));

        channel.writeAndFlush(new ContinuationWebSocketFrame(
            true, 0,
            Unpooled.copiedBuffer("message", StandardCharsets.UTF_8)));
    }

    private FragmentedTextSender() {}
}
```

The receiver sees **one** text message: `hello-large-message`. Each frame has its own `FIN`/RSV/payload; the text opcode appears only on the opener. Do not mistake `writeAndFlush()` for the end of a WebSocket message: **`FIN`** defines the message boundary.

### 18.1. Multiple Producers Must Not Interleave Two Data Messages

A common mistake:

```text
Task A: TEXT FIN=0 "A-"
Task B: TEXT FIN=1 "B"  ← new opener interleaves into message A
Task A: CONT FIN=1 "end"
```

This is an invalid frame sequence when no extension permits interleaving. Producers sharing a Channel need an outbound message coordinator/queue to enqueue the complete sequence of each logical data message in order; control frames may still interleave per RFC.

### 18.2. ChannelFuture Does Not Confirm a Business ACK

Write future success indicates the data passed through Netty/OS per contract, not that the remote application parsed or committed it. If the application requires delivery semantics, design message IDs and business acknowledgments separate from WebSocket FIN/opcodes.

### 18.3. Outbound ByteBuf Ownership

Once Netty accepts a write, the outbound pipeline owns the frame/`ByteBuf`. If a producer holds frames in a queue before writing them, the producer must release them on cancellation, deadline expiry, or Channel close. Never double-release in a write listener.

## 19. Compression Extensions and Fragmented Messages

If the handshake negotiates `permessage-deflate` or a related extension:

- RSV bits carry meaning per extension; do not set them arbitrarily.
- A compressed message can span multiple continuation frames.
- Message compression state does not necessarily reset after every frame.
- Do not decompress individual continuations as separate messages.
- Control frames remain unfragmented and are not part of a data message.
- A small compressed payload can inflate to a massive byte count.

### 19.1. Bound Both Compressed and Decompressed Sizes

Cap total bytes after decompression, total retained `ByteBuf`s, CPU/time, and fragment counts. The order of the WebSocket extension decoder, UTF-8 validator, and aggregator **determines** at which layer limits apply; never assume the aggregator automatically blocks decompression bombs in every pipeline.

### 19.2. allowExtensions Does Not Complete Extension Negotiation Automatically

Setting `allowExtensions=true` on a handshaker/decoder does not by itself ensure `permessage-deflate` negotiation, proper encoders/decoders, and security policies are present. When using compression, install Netty-supported extension handlers and test compressed fragmented messages.

### 19.3. Compression Side Channels

Compressing secrets in the same context as attacker-controlled input can leak information via length. Assess the risk before enabling compression/context takeover for tokens/secrets or sensitive data.

## 20. Masking Applies Per Frame

Per RFC 6455, every frame **sent from client to server** must be masked individually, including continuations and controls; **server-to-client** frames are unmasked:

```text
Client → Server:
  TEXT FIN=0 MASK=1 key_A
  PING FIN=1 MASK=1 key_B
  CONT FIN=1 MASK=1 key_C

Server → Client:
  PONG FIN=1 MASK=0
```

The masking key is part of frame encoding, not encryption or authentication. Netty's WebSocket encoder/decoder handles masking by client/server role; the application does not XOR decoded payloads again.

### 20.1. Wire-Level Testing Differs from Message Aggregation Testing

A unit test creating only `new ContinuationWebSocketFrame(...)` skips the `MASK` bit, raw opcode, and extended payload length header. Testing malformed masking, control frames with `FIN=0`, invalid RSV, and invalid lengths must go through the WebSocket frame decoder or post-handshake socket integration.

## 21. CLOSE, Incomplete Messages, and Channel Lifecycle

When a WebSocket connection receives `CLOSE` while a text/binary message is mid-fragmentation, the incomplete logical message **must not be dispatched** as a successful message.

A proper cleanup path includes:

1. Stop accepting new data frames per connection state.
2. Cancel the timeout task for the partial message.
3. Notify the consumer that the operation did not complete, if applicable.
4. Release all `ByteBuf`s held by the application (do not release frames already managed by Netty).
5. Perform the close handshake per protocol handler/policy.
6. Stop sending continuations of the old message.
7. Fail application promises waiting for message ACKs/responses on that connection.

### 21.1. channelInactive Differs from CloseWebSocketFrame

`CloseWebSocketFrame` is a protocol signal, whereas `channelInactive` can occur due to TCP reset, timeout, or transport error before receiving `CLOSE`. Cleanup is needed on both paths. `handlerRemoved` must also clean up if the handler holds pending state, even while the Channel remains active.

### 21.2. Common Close Status Codes

| Code | Meaning | Usage in this lesson |
| --- | --- | --- |
| 1000 | Normal closure | Clean session termination |
| 1002 | Protocol error | Orphan CONT, improperly interleaved data frames |
| 1003 | Unsupported data | Binary-only endpoint receives text |
| 1007 | Invalid frame payload data | Invalid UTF-8 text message |
| 1008 | Policy violation | Message timeout, rate/policy constraints per app choice |
| 1009 | Message too big | Total message exceeds max bytes |
| 1011 | Unexpected condition | Appropriate server-side processing failure |
| 1005/1006 | Reserved semantic values | Never send as a Close status on the wire |

Codes should be chosen by explicit policy; do not use `1002` for every error. Never send status `1005`/`1006` in a Close frame, as they are reserved for reporting conditions rather than valid wire payload codes.

### 21.3. Reconnecting Does Not Continue an Old Fragmented Message

If the old TCP/WebSocket connection closed after `TEXT FIN=0`, the new connection **must not** begin with a `CONT` of the old message. If an application needs resumability, it must define its own protocol (e.g., `uploadId`/`offset`/`messageId`) and send a fresh valid message on the new connection.

## 22. Incomplete-Message Timeouts and Slow-Fragment Attacks

A peer may send an opener and then a few bytes every 20 seconds without ever sending the final frame:

```text
t=0s    BINARY FIN=0, small payload
t=20s   CONT FIN=0, 1-byte payload
t=40s   CONT FIN=0, 1-byte payload
t=60s   CONT FIN=0, 1-byte payload
...
no FIN=1
```

If the server waits indefinitely, each connection holds timeout state, parser state, and potentially many retained buffers. Thousands of connections doing this can cause memory/resource exhaustion.

### 22.1. Deadline from the Opener Is Not IdleStateHandler

`IdleStateHandler` may not detect this because the socket still receives bytes regularly. A **total incomplete-message deadline** must be measured from the opener and must not reset automatically when PINGs or tiny continuations arrive.

```java
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> abortPartialMessageAndClose(),
    30, TimeUnit.SECONDS);
```

This is pseudocode: the abort function must clear state/cancel tasks and send an appropriate Close frame. In the streaming example in Section 17, the timer is scheduled on the owning EventLoop and cancelled upon `FIN=true`. Never spawn `Thread.sleep` per connection.

### 22.2. Limit Fragment Count Even When Total Bytes Are Small

A peer can send 100,000 1-byte fragments. Total data is only ~100 KiB, yet the number of decodes/callbacks/allocations is huge. Therefore cap max fragments per message independently of max total bytes.

### 22.3. Control Frames Must Be Processed Promptly

While a message is open, PING/PONG/CLOSE are not blocked by the application waiting for `FIN`. However, if the application turns off `autoRead` for too long, control frames are also delayed because Netty stops reading new bytes; balance liveness and backpressure carefully.

## 23. Backpressure When Sending and Receiving Fragmented Messages

WebSocket runs over TCP, yet application queues can grow faster than processing capacity:

- Channel outbound write buffer.
- Retained/copied inbound chunks queued for workers.
- Worker queues and database/storage writes.
- Partially aggregated message `ByteBuf`s.
- Compression/decompression buffers.
- Application-level ACK/retry promises.

### 23.1. Observing Channel Writability

```java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    if (ctx.channel().isWritable()) {
        resumeBoundedProducer();
    } else {
        pauseBoundedProducer();
    }

    ctx.fireChannelWritabilityChanged();
}
```

The two producer methods represent application logic. `isWritable()` is a local Netty write-buffer signal and does not guarantee the client has processed messages. Avoid enqueuing thousands of frames before checking writability.

### 23.2. setAutoRead(false) Is Not the Only Solution

Pausing socket reads can protect application queues in some architectures, but it does not eliminate bytes already decoded/queued; it can also delay PING/CLOSE. If used, have a clear resume policy, bounded worker queues, timeouts, and cleanup.

### 23.3. Do Not Block the EventLoop

Avoid `Future.get()`, `sync()`, `Thread.sleep()`, synchronous file/database writes, and heavy decompression/parsing inside `channelRead0`. Use a bounded executor or asynchronous storage API; copy/retain data per ownership contracts and release on every outcome branch.

### 23.4. Service-Wide Quotas

Even with a 1 MiB per-message cap, 10,000 concurrent connections can consume many GiBs of memory. Enforce max active connections, aggregate retained bytes, per-tenant quotas, rate limits, and metrics. Never treat the frame decoder limit as a whole-server memory bound.

## 24. Testing the Streaming Handler with EmbeddedChannel

The following test verifies a fragmented binary message with an interleaved PING, ensuring the consumer receives the exact bytes in **one logical message**. The test uses `FragmentedBinaryStreamHandler` from Section 17 without an upstream protocol handler so the PONG reply branch can be observed directly.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketStreamingTest {

    static final class CollectingSink implements BinaryChunkConsumer {
        int begun;
        int completed;
        int aborted;
        final List<byte[]> chunks = new ArrayList<>();

        @Override
        public void onBegin() { begun++; }

        @Override
        public void onChunk(ByteBuf borrowedBytes) {
            byte[] copy = new byte[borrowedBytes.readableBytes()];
            borrowedBytes.getBytes(
                borrowedBytes.readerIndex(), copy);
            chunks.add(copy);
        }

        @Override
        public void onComplete() { completed++; }

        @Override
        public void onAbort(Throwable cause) { aborted++; }
    }

    @Test
    void fragmentedBinaryMessageSurvivesInterleavedPing() {
        CollectingSink sink = new CollectingSink();
        EmbeddedChannel channel = new EmbeddedChannel(
            new FragmentedBinaryStreamHandler(sink));

        try {
            assertFalse(channel.writeInbound(
                new BinaryWebSocketFrame(
                    false, 0,
                    Unpooled.wrappedBuffer(new byte[] {1, 2}))));

            assertEquals(1, sink.begun);
            assertEquals(0, sink.completed);

            assertFalse(channel.writeInbound(
                new PingWebSocketFrame(
                    Unpooled.copiedBuffer(
                        "hi", StandardCharsets.UTF_8))));

            PongWebSocketFrame pong = channel.readOutbound();
            assertNotNull(pong);
            try {
                assertEquals("hi",
                    pong.content().toString(StandardCharsets.UTF_8));
            } finally {
                pong.release();
            }

            assertFalse(channel.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.wrappedBuffer(new byte[] {3}))));

            assertEquals(1, sink.completed);
            assertEquals(0, sink.aborted);
            assertEquals(2, sink.chunks.size());
            assertArrayEquals(new byte[] {1, 2}, sink.chunks.get(0));
            assertArrayEquals(new byte[] {3}, sink.chunks.get(1));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test's producer/consumer copies bytes inside `onChunk` because the inbound frame will auto-release. Ping neither increments fragment count nor terminates the message. The outbound Pong retains a reference to the Ping payload, and the test must release it after `readOutbound()`.

### 24.1. Testing Orphan Continuations and Interleaved Openers

Send `ContinuationWebSocketFrame(FIN=true)` when the handler has no open message; expect Close 1002 or the configured protocol failure behavior. After a `Binary(FIN=false)`, send `Text(FIN=true)`; it must reject rather than treating the text as an independent message.

When injecting objects directly into `EmbeddedChannel`, this tests **business handler validation**. To verify the raw wire decoder, write separate frame decoder tests.

### 24.2. Testing Max Frame, Max Message, and Max Fragments

To test efficiently, inject limits rather than actually generating 1 MiB / 512-fragment messages for every unit test. Boundary cases include: exact limit, 1 byte over, 1 fragment over, zero-length final continuation, incomplete message timeout, and close cleanup.

### 24.3. Testing the Incomplete-Message Deadline

With Netty versions supporting `EmbeddedChannel.advanceTimeBy` and `runScheduledPendingTasks()`, you can advance virtual time instead of sleeping for real:

```java
// Additional test pseudocode:
channel.writeInbound(binaryOpenerWithFinFalse());
channel.advanceTimeBy(31, TimeUnit.SECONDS);
channel.runScheduledPendingTasks();

assertEquals(1, sink.aborted);
assertFalse(channel.isActive());
```

`binaryOpenerWithFinFalse()` is a fixture you define yourself. Check your specific Netty version; if no virtual-time API is available, inject a fake clock/scheduler. Never block the EventLoop with `Thread.sleep` to simulate time.

## 25. Wire-Level Protocol and Socket Integration Testing

Unit testing the aggregator/streaming handler does not replace testing the WebSocket frame decoder, handshake, or TCP/TLS. Integration tests should verify:

| Test | Requirement |
| --- | --- |
| HTTP/1.1 Upgrade handshake | Only send WebSocket frames after a valid 101 Switching Protocols |
| Text/Binary opener and CONT | Proper type/message boundaries |
| TEXT FIN=0, PING, CONT FIN=1 | PONG reply returned, message intact |
| CONT in idle state | Protocol error/close policy |
| BINARY opener followed by new TEXT | No interleaving of data messages |
| Invalid control frame FIN=0 | Decoder rejects |
| Control payload longer than 125 B | Decoder rejects |
| Client missing MASK | Server rejects raw frame |
| Server sending invalid MASK=1 | Client rejects raw frame |
| Unnegotiated RSV bits | Decoder/protocol rejects |
| UTF-8 split across two frames | Valid message when combined bytes are valid |
| Malformed UTF-8 | Rejected per close 1007 / configured policy |
| Per-frame cap | Oversized frame rejected |
| Per-message cap | Series of small fragments cannot exceed quota |
| Compression and fragmented message | Decoded/capped per negotiated extension |
| Slow-fragment / timeout | Partial state and `ByteBuf` cleanup |
| TCP reset mid-message | Incomplete message is not dispatched |
| Multiple outbound producers | Data messages are not interleaved |
| High-load/backpressure | No unbounded buffer queuing |

### 25.1. Distinguishing Packet Captures from Frame/Message Semantics

One TCP segment can hold multiple WebSocket frames or only part of a header/frame; OS packet captures can also be affected by segmentation/offload. Never write business parsers based on TCP packet boundaries.

### 25.2. Text and Binary Payload Validation

Text may contain JSON, yet not every UTF-8 text is valid JSON. Binary may be Protobuf or a custom envelope; validate message length, version, auth, and schema once the message completes or in a properly designed incremental parser.

## 26. Protocol Errors Differ from Business Errors

| Situation | Classification | Suggested action |
| --- | --- | --- |
| CONT without opener | Protocol violation | Close 1002 |
| PING FIN=0 | Protocol violation | Decoder reject/close 1002 |
| Invalid UTF-8 text | Invalid text data | Close 1007 |
| Message exceeds size budget | Message too big | Close 1009 |
| Valid binary sent to binary-only endpoint | Valid | Process |
| Text sent to binary-only endpoint | Unsupported data policy | Close 1003 |
| Valid UTF-8 JSON with invalid schema | Business validation | Business error response or close per contract |
| Invalid token/permissions | Authorization | Deny request/close per policy |
| Backend exception | Application error | Metrics and response/error per semantics |
| TCP reset mid-message | Transport interruption | Clean up incomplete state |

Distinguish telemetry per layer; do not emit a single `"WebSocket decoder failed"` metric for every error.

### 26.1. CLOSE Mid-Message Is Not a "Final Fragment"

If receiving `TEXT FIN=0` followed by `CLOSE`, the `CLOSE` frame does not finalize the `TEXT` into a complete message. Abort the partial message and clean up.

### 26.2. Masking Does Not Replace Authentication

Masking is purely a wire-frame payload transformation. It does not encrypt secrets, verify the sender, or prevent replay. Use WSS/TLS for transport confidentiality/integrity and application authorization per endpoint/data model.

## 27. Production Observability

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `websocket_frames_received_total` | Frames received by opcode |
| `websocket_messages_completed_total` | Completed logical messages by type |
| `websocket_fragmented_messages_total` | Messages consisting of multiple frames |
| `websocket_fragments_per_message` | Distribution of fragment counts |
| `websocket_message_bytes` | Total bytes per message |
| `websocket_incomplete_message_count` | How many connections still hold partial messages |
| `websocket_incomplete_message_age_seconds` | Age of live partial messages |
| `websocket_message_timeouts_total` | Deadlines exceeded |
| `websocket_close_total` | Close code categories |
| `websocket_invalid_utf8_total` | Invalid text payloads |
| `websocket_protocol_errors_total` | FIN/opcode/masking/RSV violations |
| `websocket_aggregator_rejects_total` | Max message length exceeded |
| `websocket_pending_outbound_bytes` | Locally buffered bytes |
| `websocket_worker_queue_depth` | Application-side backpressure |
| `event_loop_lag_seconds` | Delayed handlers/timers |

### 27.1. Do Not Put Payloads or Connection IDs in Metric Labels

Raw message payloads, user IDs, full URLs, tokens, and arbitrary connection IDs cause high cardinality and risk leaking data. Use bounded labels like endpoint name, message type, and error category; correlation IDs can go into masked traces/logs.

### 27.2. Diagnosing at the Right Layer

- Many openers but few final continuations → slow clients, timeouts, or transport issues.
- Rising UTF-8 failures → encoding bug or untrusted input.
- Rising aggregator rejects → message size distribution exceeding cap or abuse.
- Growing `ByteBuf` direct memory tied to partial messages → quota/cleanup bug.
- Rising EventLoop lag → blocking handlers or CPU load, delaying PING/PONG.
- Write future succeeds yet client sends no business ACK → application-level confirmation is required; do not rely on FIN.

## 28. Common Implementation Mistakes and Fixes

**Mistake 1 — Treating each WebSocket frame as a message.** Handle per FIN/continuation or insert an aggregator.

**Mistake 2 — Using each TCP read to determine frame boundaries.** Use a standard WebSocket decoder.

**Mistake 3 — Confusing WebSocket FIN with TCP FIN or Connection close.** WebSocket FIN only ends a message.

**Mistake 4 — Treating CONT in idle state as new text.** That is a protocol error.

**Mistake 5 — Sending a new TEXT while the previous message is not FIN=true.** Serialize data message fragments.

**Mistake 6 — Appending Ping payloads to the message body.** Control frames are separate and may interleave.

**Mistake 7 — Sending control frames with FIN=false or >125 bytes.** Control frames must never be fragmented.

**Mistake 8 — Decoding UTF-8 per individual fragment.** Use an incremental validator or aggregate before decoding.

**Mistake 9 — Capping only individual frames.** Cap total message bytes, fragment counts, and deadlines.

**Mistake 10 — Failing to cap decompressed payloads.** Compression bombs can bypass wire caps.

**Mistake 11 — Using HttpObjectAggregator to combine WebSocket frames.** Use `WebSocketFrameAggregator` or custom state.

**Mistake 12 — Ignoring ByteBuf auto-release.** Risk of use-after-release or double release.

**Mistake 13 — Retaining buffers without releasing on timeout/close.** Easily leaks direct memory.

**Mistake 14 — Blocking the EventLoop inside fragment callbacks.** Increases latency across the entire Channel group.

**Mistake 15 — Failing to clean up partial messages on Channel inactive.** System retains stale state.

**Mistake 16 — Resetting the deadline on every PING.** Allows slow-message attacks to live forever.

**Mistake 17 — Using a stateful @Sharable handler across all Channels.** Can mix data between clients.

**Mistake 18 — Treating masking as encryption/authentication.** Separate WSS and authz are required.

**Mistake 19 — Running object-level unit tests and assuming raw wire behavior is tested.** Add decoder/handshake/integration tests.

**Mistake 20 — Treating WebSocket FIN as an application ACK.** FIN does not mean the remote business handler succeeded.

## 29. Pre-Release Checklist

1. Does the endpoint define whether it accepts text, binary, or both?
2. Does the pipeline include the proper WebSocket frame decoder/handshake?
3. Have you chosen between the aggregator and a streaming state machine?
4. Are both per-frame and total-message limits enforced?
5. Are max fragments/message and a total incomplete deadline enforced?
6. Are interleaved Ping/Pong frames accepted between data fragments?
7. Is UTF-8 text validated across frames?
8. Are control frames guaranteed `FIN=1` and payload `<=125` B?
9. Are client/server masking and RSV extension validation correct?
10. When using compression, are decompressed bytes/time bounded?
11. Is cleanup executed on `CLOSE`, `channelInactive`, `handlerRemoved`, and exceptions?
12. Does `ByteBuf` retain/copy/release have explicit ownership?
13. Are blocking the EventLoop and unbounded worker queues avoided?
14. Is total pending bytes bounded across the entire server?
15. Is there an outbound coordinator if multiple tasks send fragments on the same Channel?
16. Are protocol errors distinguished from business schema/auth errors?
17. Is there an application ACK if business logic requires delivery confirmation?
18. Are there `EmbeddedChannel` tests for fragments, UTF-8, Ping, and timeouts?
19. Are there socket integration tests for raw opcode/mask/RSV/close handshake?
20. Are incomplete-message age, reject rate, and direct memory pressure monitored?

## 30. Self-Check Questions and Exercises

**Knowledge Questions:**

1. How does a WebSocket frame differ from a WebSocket message?
2. Does opcode `0x0` define a message type by itself?
3. Why must `TEXT FIN=0` be followed by continuation frames?
4. How does a PING between two data fragments affect the message body?
5. Why must control frames not be fragmented?
6. How must multi-byte UTF-8 characters split across frames be validated?
7. Why is a per-frame max payload insufficient to bound the total message?
8. When should you choose `WebSocketFrameAggregator`?
9. How does it differ from `HttpObjectAggregator`?
10. Why can `SimpleChannelInboundHandler` auto-release frames?
11. How does `retainedDuplicate()` differ from `copy()`?
12. Why does storing `ByteBuf` in a worker queue require quotas and cancellation cleanup?
13. How should a Close frame arriving mid-message be handled?
14. How does a slow-fragment attack differ from an idle connection?
15. Is masking encryption?
16. How does `permessage-deflate` affect fragmentation and size limits?
17. What can an `EmbeddedChannel` business test verify, and what can it not verify?
18. When a write future succeeds, does that prove an application ACK?

**Exercise A — Aggregation:** Send `TEXT FIN=0` and `CONT FIN=1` through `EmbeddedChannel` + `WebSocketFrameAggregator`. Verify only one complete message emerges and release the output.

**Exercise B — UTF-8:** Split the three bytes of the euro sign across two frames and validate with `Utf8FrameValidator`; also test a malformed byte sequence and observe the error.

**Exercise C — Control Frame:** Place a `PING` between a binary opener and continuation; verify `PONG` is returned, the consumer receives the exact total bytes, and `PING` is not added to the body.

**Exercise D — Resource Quotas:** Configure a small message cap, max fragments, and timeout. Test an oversized message, tiny fragments, an opener without a final FIN, and cleanup on Channel close.

**Exercise E — Outbound Messages:** Write a per-Channel queue so two producers never interleave fragments, while still supporting control PINGs and writability-driven sending.

**Exercise F — Ownership:** Echo binary using `retainedDuplicate`, then write a `copy` version; run with leak detection and assert `refCnt` across success, failure, and close.

**Exercise G — Compression:** Set up a handshake test with `permessage-deflate`, send a compressed fragmented message, and verify the inflated payload does not exceed quota.

**Exercise H — Production Scenario:** Design binary upload over WebSocket with bounded workers, a total message deadline, streaming checksums, rate limiting, an overall resource budget, and application-level ACKs.

## 31. References

- **RFC 6455**, especially Sections 5.2–5.5 (data framing, fragmentation, and control frames), Section 7 (closing handshake), Section 8.1 (UTF-8), Section 10 (security considerations): https://www.rfc-editor.org/rfc/rfc6455
- **Netty 4.1 API**, `WebSocketFrame`, `ContinuationWebSocketFrame`, `WebSocketFrameAggregator`, `WebSocketServerProtocolHandler`, `Utf8FrameValidator`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/package-summary.html
- **Netty 4.1 API**, `SimpleChannelInboundHandler`: https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html
- **Netty 4.1 API**, `EmbeddedChannel`: https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html

Netty versions must be verified against actual project dependencies. Code snippets are written against Netty 4.1/Java 17+ as learning material; runtime/integration accuracy will be verified during the project's specialist Content QA step.

## 32. Takeaway

**A WebSocket message can span one data frame or multiple frames, starting with Text/Binary and continuing via `opcode=0x0` until `FIN=true`.** Control frames such as PING/PONG/CLOSE may appear between fragments, yet do not contribute to the payload and must not be fragmented. Text UTF-8 must be valid across the whole message, not necessarily per frame. With Netty, choose `WebSocketFrameAggregator` for small/capped messages or a streaming handler for incremental processing; in either approach, enforce max frame, max message, fragment count, incomplete-message deadlines, extension decompression limits, `ByteBuf` ownership, and backpressure. Never block the `EventLoop`, never forget cleanup on `CLOSE`/`channelInactive`, and use both `EmbeddedChannel` and socket tests to verify both message assembly and wire protocol. **FIN finishes a WebSocket message—it does not close the TCP connection and is not an application ACK.**
