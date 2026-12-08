# Determining Message Boundaries and Protocol Session State

Netty builds clients and servers on top of asynchronous I/O events. However, a single socket read event **does not mean** the application has received a complete message. With TCP, the byte stream is ordered, but it does not preserve boundaries between the sender's `write()` calls: a single message may arrive in multiple fragments, and multiple messages may be coalesced into a single read.

Beyond determining **message boundaries** (framing), the server must also know which **protocol state** the connection is currently in: newly connected, negotiating version, awaiting authentication, active, or closing. If it receives a data command before the handshake completes, or processes a response that does not match an outstanding request, the server can violate the protocol contract even when the codec successfully decodes the bytes.

This lesson belongs to the **Application Protocols** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module focuses on building asynchronous network clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP, while managing ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing. This lesson connects those concepts into the two parts of an application protocol: **framing to know where a message ends** and **a state machine to know whether that message is valid at the current moment**.

## 1. TCP is a byte stream, not a message transport

TCP guarantees that bytes are delivered in order within a connection, but it does not preserve boundaries between application writes. Suppose the client calls write three times:

~~~java
channel.writeAndFlush("HELLO\n");
channel.writeAndFlush("PING\n");
channel.writeAndFlush("BYE\n");
~~~

The server can validly receive the data in several ways:

~~~text
Client application calls write:
  write #1: "HELLO\n"
  write #2: "PING\n"
  write #3: "BYE\n"

Server reads may look like:

Case A:   "HEL" | "LO\nPI" | "NG\nBY" | "E\n"
Case B:   "HELLO\nPING\nBYE\n"
Case C:   "HELLO\n" | "PING\nBYE\n"
Case D:   "H" | "E" | "L" | "L" | "O" | "\n" | ...

All of them can represent the exact same TCP byte stream.
~~~

Therefore, do not write a handler assuming:

~~~java
// Wrong: one channelRead corresponds to one application message.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf buf = (ByteBuf) msg;
    processOneRequest(buf);
}
~~~

`channelRead()` only indicates that the pipeline received an inbound message from the transport or a preceding handler. Without a frame decoder, that message is usually just a currently available chunk of bytes, not an entire protocol request.

**Framing** is the rule for determining where each message begins and ends. Once the frame decoder emits a complete frame, the downstream parser can interpret the header, message type, request ID, and payload.

### Where do TCP and UDP differ in boundaries?

| Property | TCP | UDP |
| --- | --- | --- |
| Transport model | Ordered byte stream | Boundary-preserving datagram/message |
| Application write boundaries | Not preserved | Each datagram preserves boundaries when the full datagram is received |
| Delivery guarantee | Connection-oriented reliable, with retransmission | No delivery guarantee |
| Ordering | Byte stream delivered in order | Datagrams may be lost or arrive out of order |
| Application framing | Must be defined over the stream | Can use one datagram per message or define a custom format |
| Size | Stream has no fixed message limit | Datagrams have size limits; IP fragmentation can introduce risk |
| Common Netty inbound type | `ByteBuf` via `SocketChannel` | `DatagramPacket` via `DatagramChannel` |

With UDP, the transport preserves datagram boundaries, yet the application still needs to define the internal format: version, type, sequence number, payload length, checksum/authentication tag, and payload limits. Oversized datagrams can undergo IP fragmentation or truncation if the receive buffer is too small; do not rely on fragmentation to send large messages.

## 2. Strategies for determining message boundaries

There are four common strategies. No single strategy fits every protocol; choose based on data format, compatibility, and security constraints.

### 2.1. Fixed-length framing

Every frame has a fixed length, for example a 16-byte header + 32-byte body:

~~~text
Frame 1: [ 48 bytes ]
Frame 2: [ 48 bytes ]
Frame 3: [ 48 bytes ]
...
~~~

Advantages:

- Simple decoder, easy to determine the next frame.
- No delimiter or length field needed in each message.
- Can suit embedded device protocols or fixed-structure records.

Disadvantages:

- Not flexible for variable-length payloads.
- Can waste bandwidth if padding is required.
- When the protocol needs to evolve, versions and reserved regions must be clearly defined.

Netty provides `FixedLengthFrameDecoder`:

~~~java
pipeline.addLast("fixedFrame",
        new FixedLengthFrameDecoder(48));
~~~

Downstream handlers receive each 48-byte frame. A parser is still needed to validate fields, version, and message type; the decoder only determines the size.

### 2.2. Delimiter-based framing

Messages end with a delimiter character such as newline, CRLF, or a special byte:

~~~text
PING\n
ECHO hello\n
QUIT\n
~~~

Netty includes `LineBasedFrameDecoder` for line protocols and `DelimiterBasedFrameDecoder` for custom delimiters.

~~~java
pipeline.addLast("lineFrame",
        new LineBasedFrameDecoder(
                1024,   // frame limit
                true,   // strip delimiter from emitted frame
                true)); // fail fast when limit is exceeded
~~~

The advantages are readability, ease of debugging, and suitability for CLI/text protocols. The disadvantage is that the delimiter can appear inside the payload. In that case, the protocol must specify escaping, quoting, length, or another parsing rule. You must standardize `\n` vs. `\r\n`, charset, line limits, and behavior when the final line lacks a delimiter.

**Do not** use `readLine()` or manually search for newlines inside each `channelRead` without a mechanism to accumulate bytes across multiple reads.

### 2.3. Length-prefixed framing

The header contains the length of the payload or the entire frame:

~~~text
+--------------------+----------------------------+
| Length: 4 bytes    | Payload: N bytes           |
+--------------------+----------------------------+
        0..3                     4..(4+N-1)

Example:
00 00 00 04 50 49 4E 47
| length=4 |  "PING"     |
~~~

Advantages:

- The payload can contain any byte, including newlines or delimiter bytes.
- Suitable for binary protocols and variable-size messages.
- The decoder knows how many more bytes to wait for before emitting a frame.

Disadvantages:

- Must specify byte order, length field width, and length semantics.
- An invalid length can cause the server to accumulate or allocate excessive memory.
- Enough header bytes must arrive before reading the length.

Netty provides `LengthFieldBasedFrameDecoder` and `LengthFieldPrepender`. When using the decoder, set a max frame length appropriate for the protocol and re-validate the payload length at the message decoder layer.

### 2.4. Self-describing or multi-layer structure

A message can contain version, type, flags, request ID, length, and payload:

~~~text
+--------+---------+------+-----------+---------------+---------+
| Magic  | Version | Type | RequestId | PayloadLength | Payload|
+--------+---------+------+-----------+---------------+---------+
  2 byte   1 byte   1 byte   4 bytes      4 bytes        N bytes
~~~

Framing still requires a reliable rule to determine the total length. Only then can the parser validate magic/version/type and interpret the content. Do not confuse "having a self-describing header" with "not needing framing": if the message contains a variable-length payload, the decoder still needs to know when the entire payload has arrived.

### Which strategy to choose?

| Protocol | Typically suitable strategy | Points to control |
| --- | --- | --- |
| Simple Telnet/CLI | Delimiter/newline | Charset, escaping, max line |
| Fixed-size sensor messages | Fixed length | Version, padding, reserved bytes |
| Binary request/response | Length prefix | Byte order, max length, overflow |
| UDP datagram | One datagram per message or internal format | MTU, sequence, loss, authentication |
| Protocol with nested payloads | Outer length prefix + internal parser | Per-layer limits, nesting depth |
| Large file/stream transfer | Chunked framing or streaming protocol | Backpressure, quota, checksum, resume |

## 3. The LengthFieldBasedFrameDecoder formula

`LengthFieldBasedFrameDecoder` computes the frame length from the value in the length field. Conceptual formula:

\[
frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset
\]

Where:

- `lengthFieldOffset`: starting position of the length field relative to the start of the frame.
- `lengthFieldLength`: number of bytes in the length field.
- `lengthFieldEndOffset` = `lengthFieldOffset + lengthFieldLength`.
- `lengthAdjustment`: adjustment bytes added/subtracted when the length value does not describe the remaining portion in the default way.
- `initialBytesToStrip`: number of leading bytes stripped from the frame before emitting it to downstream handlers.
- `maxFrameLength`: maximum total frame length accepted by the decoder.

Example protocol with a header:

~~~text
offset 0..1 : magic        (2 bytes)
offset 2    : version      (1 byte)
offset 3    : type         (1 byte)
offset 4..7 : requestId    (4 bytes)
offset 8..11: payloadSize  (4 bytes, big-endian)
offset 12.. : payload      (N bytes)
~~~

The length value represents only the number of payload bytes. Since the length field ends at offset 12:

- `lengthFieldOffset = 8`
- `lengthFieldLength = 4`
- `lengthAdjustment = 0`
- `lengthFieldEndOffset = 12`
- `initialBytesToStrip = 0` if the downstream parser needs the entire header.
- `maxFrameLength = 12 + MAX_PAYLOAD_BYTES`.

~~~java
private static final int HEADER_BYTES = 12;
private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

pipeline.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
                HEADER_BYTES + MAX_PAYLOAD_BYTES,
                8,  // payload length starts at byte 8
                4,  // length field is 4 bytes wide
                0,  // length counts payload only
                0,  // keep header for message decoder
                true)); // fail fast when frame is too long
~~~

If `initialBytesToStrip = 12` is set, downstream parsers receive only the payload; that works when handlers do not need magic/version/type/request ID. If the parser needs to validate header fields, keep the header.

**Safety point:** the decoder must cap the frame before the application allocates buffers based on a client-supplied length. The length field must be interpreted as unsigned/signed according to the protocol; do not cast large values into `int` before checking the limit. Avoid integer overflow when computing `header + payloadLength`.

## 4. Framing pipeline and message decoding

A binary protocol pipeline typically separates responsibilities into two layers:

~~~text
Inbound TCP bytes
       |
       v
[LengthFieldBasedFrameDecoder]
       |
       | ByteBuf containing exactly one complete frame
       v
[ProtocolMessageDecoder]
       |
       | Message DTO: type, requestId, payload
       v
[SessionStateHandler]
       |
       | checks whether message is valid in current state
       v
[BusinessHandler / Application Service]

Outbound:
Session / Business
       |
       v
[ProtocolMessageEncoder]
       |
       v
ByteBuf frame
       |
       v
TCP transport
~~~

- **Frame decoder** handles waiting for bytes, splitting/coalescing the TCP stream, and enforcing size limits.
- **Message decoder** checks magic, version, type, length, and converts the frame into a DTO.
- **Session handler** determines whether the message is allowed in the current state.
- **Business handler** executes business logic after the protocol/session checks pass.
- **Message encoder** builds the header/length and serializes responses.

Separating these two layers allows testing framing independently from the state machine. If the message decoder or a downstream parser retains a buffer across callbacks, ownership must be explicit; usually it is better to convert the payload into a DTO or copy only the portion that needs to be retained.

### Do not parse a message when the frame is incomplete

Netty's `ByteToMessageDecoder` manages cumulation to accumulate data across reads. When a frame is not yet complete, the decoder does not emit a message to downstream handlers. When multiple frames are present in the cumulation, the decoder can emit multiple messages.

Do not manually store the inbound `ByteBuf` in a field and wait for the next read when a standard decoder already handles it. For a custom decoder:

- Read only when at least the minimum header bytes are available.
- Determine the length and validate against the maximum before waiting for the payload.
- If the frame is incomplete, return without consuming part of the header in a way that breaks subsequent parses.
- Once the frame is complete, read/skip the exact number of bytes and add the result to `out`.
- Do not retain internal buffers after the callback finishes unless retained/copied.
- Do not share a stateful decoder instance across multiple Channels.

## 5. Defining a controlled wire protocol

To illustrate, we use a binary protocol with a 12-byte header:

| Field | Offset | Length | Meaning |
| --- | ---: | ---: | --- |
| Magic | 0 | 2 | Identifies the frame format |
| Version | 2 | 1 | Wire protocol version |
| Type | 3 | 1 | Message type |
| Request ID | 4 | 4 | Correlates response with request |
| Payload length | 8 | 4 | Number of payload bytes, big-endian |
| Payload | 12 | N | Content per message type |

Demo message types:

| Type | Name | Direction | Meaning |
| ---: | --- | --- | --- |
| 1 | HELLO | Client → Server | Starts the handshake |
| 2 | CHALLENGE | Server → Client | Authentication challenge |
| 3 | AUTH | Client → Server | Authentication proof |
| 4 | AUTH_OK | Server → Client | Authentication succeeded |
| 5 | PING | Bidirectional | Checks session liveness |
| 6 | PONG | Bidirectional | Replies to PING |
| 7 | DATA | Bidirectional | Application payload |
| 8 | CLOSE | Bidirectional | Requests orderly session close |
| 127 | ERROR | Server → Client | Public protocol error code |

Example HELLO frame with a 16-byte nonce:

~~~text
4E 54 | 01 | 01 | 00 00 00 2A | 00 00 00 10 | [16-byte nonce]
 magic  ver  type   requestId       payloadLen       payload
~~~

`requestId` correlates responses with requests. It does not by itself guarantee that requests are processed in order or not sent repeatedly. For protocols with multiple in-flight requests, you need rules on request ID uniqueness within the session, duplicate handling, timeouts, and out-of-order responses.

## 6. Protocol session state is a state machine

A connection can pass through multiple phases. If you only check the message type without checking state, a client could send DATA before authenticating or send AUTH after the session is already active.

Example state machine:

~~~text
                  +------------------+
                  |   AWAIT_HELLO    |
                  +------------------+
                           |
                    valid HELLO
                           v
                  +------------------+
                  |   AWAIT_AUTH     |
                  +------------------+
                           |
                    valid AUTH
                           v
                  +------------------+
                  |      ACTIVE      |
                  +------------------+
                    |            |
              DATA/PING       valid CLOSE
                    |            v
                    |    +------------------+
                    +--->|     CLOSING      |
                         +------------------+
                                  |
                              Channel close

Wrong message / timeout / protocol error:
    any state ----------------------------> CLOSING
~~~

### Contract for each state

| State | Allowed messages | State transition | Action on violation |
| --- | --- | --- | --- |
| `AWAIT_HELLO` | HELLO | `AWAIT_AUTH` | ERROR or close |
| `AWAIT_AUTH` | AUTH | `ACTIVE` if authentication succeeds | ERROR, close, or retry limit |
| `ACTIVE` | PING, DATA, CLOSE | ACTIVE or CLOSING | Reject per protocol |
| `CLOSING` | No new requests accepted | Terminal | Ignore/close per lifecycle |

The state machine should clearly define:

- What is the mandatory first message?
- How are versions and capabilities negotiated?
- Are authentication retries allowed? Up to how many attempts?
- Can any message appear before the handshake finishes?
- When the peer closes or times out, which state and resources must be cleaned up?
- Can request IDs be reused?
- Are concurrent requests and pending bytes bounded?
- When upgrading the protocol, is old state still valid?

**State is per-Channel/per-session data**, not a server-wide static variable. In Netty, it can be stored in a per-Channel handler instance or `Channel.attr(AttributeKey)`. Stateful handlers must not be arbitrarily annotated with `@Sharable`.

## 7. Netty 4.x example: frame decoder, message codec, and session handler

The following code illustrates a minimal protocol with clear boundaries:

- 12-byte header, 4-byte big-endian length field at offset 8.
- Maximum payload of 64 KiB.
- Frame decoder handles fragmentation/coalescing and frame size limits.
- Message decoder validates magic, version, type, request ID, and payload length.
- Session handler enforces HELLO → AUTH → ACTIVE → CLOSE.
- Encoder converts message DTOs into outbound ByteBufs.
- Idle timeout closes connections that have not completed the handshake.

This is a **protocol integration skeleton**; the application must supply a `HandshakeVerifier` matching its real authentication mechanism. Do not use a mock verifier or hard-coded token in production.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class ProtocolComponents {
    static final int MAGIC = 0x4E54;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 12;
    static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    static final int MAX_FRAME_BYTES = HEADER_BYTES + MAX_PAYLOAD_BYTES;

    static final int HELLO = 1;
    static final int CHALLENGE = 2;
    static final int AUTH = 3;
    static final int AUTH_OK = 4;
    static final int PING = 5;
    static final int PONG = 6;
    static final int DATA = 7;
    static final int CLOSE = 8;
    static final int ERROR = 127;

    private ProtocolComponents() {}

    // DTO does not hold ByteBuf; payload has independent ownership.
    public record ProtocolMessage(
            int type, int requestId, byte[] payload) {
        public ProtocolMessage {
            payload = payload == null ? new byte[0] : payload.clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }
    }

    public interface HandshakeVerifier {
        byte[] createChallenge(byte[] clientNonce);
        boolean verify(
                byte[] clientNonce, byte[] challenge, byte[] proof);
    }

    static void installPipeline(
            ChannelPipeline pipeline, HandshakeVerifier verifier) {

        pipeline.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        MAX_FRAME_BYTES,
                        8,  // payload length offset
                        4,  // payload length field width
                        0,  // length counts payload only
                        0,  // keep complete header for message decoder
                        true));

        pipeline.addLast("messageDecoder", new ProtocolMessageDecoder());
        // Outbound from SessionHandler goes backward through encoder.
        pipeline.addLast("messageEncoder", new ProtocolMessageEncoder());
        pipeline.addLast("handshakeIdle",
                new IdleStateHandler(10, 0, 0, TimeUnit.SECONDS));
        pipeline.addLast("session", new SessionHandler(verifier));
        pipeline.addLast("errors", new ProtocolErrorHandler());
    }

    static boolean isKnownType(int type) {
        return type == HELLO || type == CHALLENGE
                || type == AUTH || type == AUTH_OK
                || type == PING || type == PONG
                || type == DATA || type == CLOSE
                || type == ERROR;
    }

    static final class ProtocolMessageDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf frame,
                List<Object> out) {

            if (frame.readableBytes() < HEADER_BYTES) {
                throw new CorruptedFrameException("short header");
            }

            int start = frame.readerIndex();
            int magic = frame.getUnsignedShort(start);
            int version = frame.getUnsignedByte(start + 2);
            int type = frame.getUnsignedByte(start + 3);
            int requestId = frame.getInt(start + 4);
            long payloadLength = frame.getUnsignedInt(start + 8);

            if (magic != MAGIC) {
                throw new CorruptedFrameException("bad magic");
            }
            if (version != VERSION) {
                throw new CorruptedFrameException("unsupported version");
            }
            if (!isKnownType(type)) {
                throw new CorruptedFrameException("unknown message type");
            }
            if (requestId < 0) {
                throw new CorruptedFrameException("invalid request id");
            }
            if (payloadLength > MAX_PAYLOAD_BYTES) {
                throw new CorruptedFrameException("payload too large");
            }

            int actualPayloadLength = frame.readableBytes() - HEADER_BYTES;
            if (payloadLength != actualPayloadLength) {
                throw new CorruptedFrameException("length mismatch");
            }

            byte[] payload = new byte[actualPayloadLength];
            frame.getBytes(start + HEADER_BYTES, payload);

            // MessageToMessageDecoder manages releasing the input frame;
            // DTO holds only an independent byte[].
            out.add(new ProtocolMessage(type, requestId, payload));
        }
    }

    static final class ProtocolMessageEncoder
            extends MessageToMessageEncoder<ProtocolMessage> {

        @Override
        protected void encode(
                ChannelHandlerContext ctx,
                ProtocolMessage message,
                List<Object> out) {

            byte[] payload = message.payload();
            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException("payload too large");
            }

            ByteBuf frame = ctx.alloc().buffer(
                    HEADER_BYTES + payload.length);

            frame.writeShort(MAGIC);
            frame.writeByte(VERSION);
            frame.writeByte(message.type());
            frame.writeInt(message.requestId());
            frame.writeInt(payload.length);
            frame.writeBytes(payload);

            out.add(frame); // Ownership transfers down the outbound pipeline.
        }
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<ProtocolMessage> {

        private enum State {
            AWAIT_HELLO, AWAIT_AUTH, ACTIVE, CLOSING
        }

        private final HandshakeVerifier verifier;
        // Separate handler instance per Channel.
        private State state = State.AWAIT_HELLO;
        private byte[] clientNonce;
        private byte[] challenge;
        private int handshakeRequestId;

        SessionHandler(HandshakeVerifier verifier) {
            this.verifier = verifier;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            switch (state) {
                case AWAIT_HELLO -> onHello(ctx, message);
                case AWAIT_AUTH -> onAuth(ctx, message);
                case ACTIVE -> onActiveMessage(ctx, message);
                case CLOSING -> ctx.close();
            }
        }

        private void onHello(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            byte[] nonce = message.payload();
            if (message.type() != HELLO
                    || nonce.length != 16) {
                reject(ctx, message.requestId(), "HELLO_REQUIRED");
                return;
            }

            clientNonce = nonce;
            handshakeRequestId = message.requestId();
            challenge = verifier.createChallenge(clientNonce.clone());

            if (challenge == null
                    || challenge.length < 16
                    || challenge.length > 64) {
                reject(ctx, message.requestId(), "HANDSHAKE_FAILED");
                return;
            }

            state = State.AWAIT_AUTH;
            write(ctx, new ProtocolMessage(
                    CHALLENGE, handshakeRequestId, challenge));
        }

        private void onAuth(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            if (message.type() != AUTH
                    || message.requestId() != handshakeRequestId) {
                reject(ctx, message.requestId(), "AUTH_REQUIRED");
                return;
            }

            boolean accepted = verifier.verify(
                    clientNonce.clone(),
                    challenge.clone(),
                    message.payload());

            if (!accepted) {
                reject(ctx, message.requestId(), "AUTH_FAILED");
                return;
            }

            state = State.ACTIVE;
            clearHandshakeMaterial();

            write(ctx, new ProtocolMessage(
                    AUTH_OK, message.requestId(), new byte[0]));
        }

        private void onActiveMessage(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            switch (message.type()) {
                case PING -> {
                    if (message.payload().length != 0) {
                        reject(ctx, message.requestId(), "BAD_PING");
                        return;
                    }
                    write(ctx, new ProtocolMessage(
                            PONG, message.requestId(), new byte[0]));
                }
                case DATA -> {
                    // Demo echo. Production business logic can pass DTO
                    // to an async service and return the result to EventLoop.
                    write(ctx, new ProtocolMessage(
                            DATA, message.requestId(), message.payload()));
                }
                case CLOSE -> {
                    state = State.CLOSING;
                    writeAndClose(ctx, new ProtocolMessage(
                            CLOSE, message.requestId(), new byte[0]));
                }
                default -> reject(
                        ctx, message.requestId(), "MESSAGE_NOT_ALLOWED");
            }
        }

        private void write(
                ChannelHandlerContext ctx, ProtocolMessage message) {
            ctx.writeAndFlush(message)
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void reject(
                ChannelHandlerContext ctx, int requestId, String code) {
            if (state == State.CLOSING) {
                ctx.close();
                return;
            }
            state = State.CLOSING;
            byte[] payload = code.getBytes(StandardCharsets.UTF_8);
            ctx.writeAndFlush(new ProtocolMessage(
                    ERROR, Math.max(0, requestId), payload))
                    .addListener(ChannelFutureListener.CLOSE);
        }

        private void writeAndClose(
                ChannelHandlerContext ctx, ProtocolMessage message) {
            ctx.writeAndFlush(message)
                    .addListener(ChannelFutureListener.CLOSE);
        }

        private void clearHandshakeMaterial() {
            if (clientNonce != null) {
                Arrays.fill(clientNonce, (byte) 0);
                clientNonce = null;
            }
            if (challenge != null) {
                Arrays.fill(challenge, (byte) 0);
                challenge = null;
            }
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof IdleStateEvent idle
                    && idle.state() == IdleState.READER_IDLE
                    && state != State.ACTIVE) {
                state = State.CLOSING;
                ctx.close();
                return;
            }
            ctx.fireUserEventTriggered(event);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            state = State.CLOSING;
            clearHandshakeMaterial();
            ctx.fireChannelInactive();
        }
    }

    static final class ProtocolErrorHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // On framing/codec error, do not continue parsing a broken stream.
            ctx.close();
        }
    }
}
~~~

### Analysis of decisions in the example

**Framing happens before message parsing.** `LengthFieldBasedFrameDecoder` accumulates data and emits only complete frames. The length field sits at offset 8, is 4 bytes wide, and represents the payload; total frame size is the 12-byte header plus payload. `maxFrameLength` prevents clients from declaring frames beyond the limit.

**The message decoder validates structure.** The decoder checks magic, version, type, request ID, and compares the header length against the actual payload bytes. It copies the payload into a `byte[]` inside the DTO so the message does not hold a reference-counted `ByteBuf` past the callback. `MessageToMessageDecoder` handles releasing the input frame per the decoder contract.

**The encoder precedes the session handler in pipeline order.** Outbound events from `ctx.writeAndFlush(message)` travel backward toward head. Therefore `ProtocolMessageEncoder` must be placed before `SessionHandler` to intercept the DTO and convert it to a `ByteBuf`.

**State belongs to each Channel.** `SessionHandler` is not `@Sharable` and is instantiated freshly in each `ChannelInitializer.initChannel()`. Each connection has its own state, nonce, and challenge. Do not use static mutable state to store user sessions.

**The handshake has a deadline.** `IdleStateHandler` fires `READER_IDLE` after 10 seconds with no data; if the session is not yet active, it closes. In production, set a dedicated handshake deadline, limit failed AUTH attempts, and define an idle/heartbeat policy for ACTIVE.

**The verifier is an application dependency.** `HandshakeVerifier` must generate a sufficiently random challenge and verify proof according to the designed protocol. The example does not prescribe a specific cryptographic algorithm. Production should use TLS and a vetted authentication mechanism; do not invent simple token comparisons or log secrets. If verification needs database/network access or heavy computation, offload it to a bounded executor and return the result to the EventLoop to update state; never block inside the handler.

**Framing errors lead to closing.** If the length or header is invalid, the stream may have lost synchronization. The error handler closes the Channel rather than guessing the next byte. Recoverable application errors are handled at the state/business layer using protocol error codes.

## 8. Attaching the pipeline to ServerBootstrap

Each child Channel needs its own pipeline. Example server configuration:

~~~java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

HandshakeVerifier verifier = applicationHandshakeVerifier;

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ProtocolComponents.installPipeline(
                        ch.pipeline(), verifier);
            }
        });

Channel server = bootstrap.bind("127.0.0.1", 9000)
        .sync() // Wait only on the startup thread.
        .channel();
~~~

This snippet assumes `applicationHandshakeVerifier` is supplied by the application and `ProtocolComponents` resides in the same package or exposes an appropriate API. Production code must manage lifecycle shutdown of boss/worker groups, the server channel, child connections, and verifier resources. Never call `sync()`/`await()` from an EventLoop callback.

## 9. Session state does not replace transport state

Protocol state and Channel lifecycle are related, but they are not the same thing:

| Channel event | Transport meaning | Protocol reaction |
| --- | --- | --- |
| `channelActive` | Connection is active at the Netty layer | Initialize state `AWAIT_HELLO` |
| Valid HELLO | First application message received | Transition to `AWAIT_AUTH` |
| Valid AUTH | Session authenticated | Transition to `ACTIVE` |
| `channelReadComplete` | Current read batch completed | Does not mean a message or session is complete |
| `channelWritabilityChanged` | Writability changed based on outbound buffer | Throttle producer; do not automatically change session state |
| `channelInactive` | Channel is inactive | Clean up state, timeouts, and resources |
| `exceptionCaught` | Pipeline received an exception event | Classify error, close, or forward |
| `IdleStateEvent` | No read/write within configured window | Heartbeat, timeout, or close depending on state |

A client may already be authenticated (`ACTIVE`), yet the socket can still close unexpectedly. Conversely, `channelActive` only means the transport connection has been established; it does not mean the client has sent HELLO or completed authentication.

On reconnect, there is normally a **new Channel and new session state**. Do not carry ACTIVE state from an old connection to a new connection unless the protocol defines an explicit resume/session ticket mechanism.

## 10. Managing request ID, sequence, and message ordering

When multiple requests are sent over one connection, responses may complete out of request order if the server processes them asynchronously:

~~~text
Client sends:       Request A (id=101) ---- Request B (id=102)
Server starts:         A                       B
Backend finishes:                           B -------- A
Server replies:                          Response B -- Response A
~~~

If the protocol allows out-of-order responses, the client correlates them using `requestId`. If ordered responses are required, the server needs a bounded ordering mechanism or must allow only one in-flight request at a time.

Rules to define:

- Is a request ID unique across the entire session, within a window, or only among currently pending requests?
- Can an ID be reused after timeout?
- Should a response with no pending request be dropped, logged, or treated as a protocol violation?
- Are duplicate requests handled idempotently?
- Can sequence numbers wrap around, and how are they compared?
- Does a reconnecting client resume an old sequence?
- Does the server cache responses for retry if the client misses an ACK?

**Do not treat TCP ordered bytes as application-level exactly-once.** TCP guarantees byte ordering within a connection; it does not guarantee a request executes only once when a client retries after a timeout or reconnect. Operations that write data, charge payments, or control devices require an idempotency key and an explicit ACK contract.

## 11. State machine and asynchrony: keep the EventLoop as state coordinator

A `Channel` is normally bound to a single `EventLoop` for its entire lifetime. This makes it practical to manage per-Channel state without locking every field, provided that state is mutated only from that EventLoop.

If authentication requires a database query:

~~~text
EventLoop:
  receive AUTH
  check state == AWAIT_AUTH
  transition state = AUTHENTICATING
  submit bounded task
         |
         v
Business executor:
  query/verify
  complete CompletionStage
         |
         v
EventLoop:
  check Channel is still active
  check state is still AUTHENTICATING
  check deadline/request identity
  success -> ACTIVE
  failure -> CLOSING or AWAIT_AUTH per policy
~~~

Do not run `Future.get()`, `CompletableFuture.join()`, blocking JDBC, or blocking HTTP inside `channelRead0()`. When a callback finishes on another thread, use `ctx.executor().execute(...)` to update state and send the response on the EventLoop. The EventLoop still must not execute heavy work inside that lambda; it only coordinates the outcome.

You must handle the race between timeout and a late auth result. Only one branch may perform the state transition; if the Channel has already closed or the state has changed, the late callback must discard its result and clean up resources. For multiple in-flight requests, track request IDs and deadlines per request rather than using a single global state variable for all requests.

## 12. Frame limits and preventing memory exhaustion

A client-supplied length field is **untrusted input**. If the server accepts unbounded lengths, a client can send a header claiming a multi-gigabyte payload and drip-feed one byte slowly, forcing the decoder to hold the cumulation buffer and connection resources for a long time.

Layers of defense:

1. **Max frame length:** cap maximum size in the frame decoder before excessive accumulation.
2. **Header validation:** check magic/version/type and length as soon as enough header bytes arrive.
3. **Handshake timeout:** close clients that do not complete HELLO/AUTH within the deadline.
4. **Read/idle timeout:** avoid holding idle connections indefinitely per policy.
5. **Per-connection quota:** cap in-flight requests, pending bytes, and failed authentication attempts.
6. **Global quota:** cap total connections, total in-flight requests, and backend queue depth.
7. **Backpressure:** observe `Channel.isWritable()`/`WriteBufferWaterMark` and actually throttle the producer.
8. **No blocking the EventLoop:** avoid letting decoders/handlers stall worker threads while cumulation and outbound data pile up.

The frame decoder limits the size of **a single frame**, not the total amount of data thousands of Channels can hold concurrently. You must budget the aggregate:

\[
memoryBudget \approx activeConnections \times perConnectionBudget
+ globalQueues + allocatorOverhead
\]

This is an estimation model; payloads, TLS, allocator pooling, object metadata, and OS memory can cause the actual total to differ. Use measurement and quotas rather than relying on this formula as an exact limit.

### When the Channel is not writable

`WriteBufferWaterMark` signals when pending outbound bytes cross a threshold. The application should stop reading more work from producers, slow down, or reject new requests per protocol. Do not create an unbounded queue of `ByteBuf`s just because `writeAndFlush` is asynchronous.

If you pause `AUTO_READ`, there must be a rule to re-enable it or invoke `read()` when load subsides; forgetting to resume can leave both peers waiting on each other and stall the connection. Backpressure is an end-to-end policy from socket to backend queue.

## 13. UDP: datagram boundaries are built in, but protocol state is still needed

With Netty UDP, inbound messages are typically `DatagramPacket` containing a `ByteBuf` and sender address. Each datagram is a single receive unit, yet the application still has to parse its contents:

~~~text
DatagramPacket
+----------------------+-------------------------+
| sender address       | ByteBuf content         |
+----------------------+-------------------------+
                              |
                              v
                    UDP application decoder
                              |
                    version / type / sequence
                    length / payload / auth tag
                              |
                              v
                       session or peer state
~~~

UDP does not provide connection-oriented sessions like TCP. If the application needs sessions, it must define a peer key (address/port or session ID), handshake, expiry, sequence/replay protection, and handling for NAT rebinding. Do not use IP/port alone as an authenticated identity.

Datagrams can be lost, duplicated, or arrive out of order. If the protocol needs reliable delivery, the application must implement ACK/retry/sequencing or use an appropriate transport. Cap datagram size to avoid IP fragmentation and amplification attacks; a response must not be many times larger than a small request without anti-abuse mechanisms.

## 14. TLS sits ahead of application framing

When using TLS over TCP, `SslHandler` processes TLS records before the application frame decoder sees plaintext. Typical inbound pipeline order:

~~~text
TCP bytes
   |
   v
SslHandler
   |
   v
LengthFieldBasedFrameDecoder
   |
   v
ProtocolMessageDecoder
   |
   v
SessionStateHandler
   |
   v
BusinessHandler
~~~

The TLS handshake and the **application protocol** handshake are two distinct phases. TLS can authenticate the server/client by certificate; the application protocol may still need to negotiate version, capabilities, account, or access permissions.

Do not send plaintext error information over the socket before the TLS handshake completes. Monitor `SslHandshakeCompletionEvent`/handshake future, close on failure, and allow application messages only after TLS is ready per policy.

TLS does not replace framing, request IDs, or the state machine; it secures the channel and authenticates as configured, while the application still determines which messages are valid in each state.

## 15. Testing with EmbeddedChannel

`EmbeddedChannel` lets you test decoders, encoders, and the state machine without opening TCP sockets. Framing tests must simulate **fragmentation** and **coalescing**; state tests must send out-of-order messages to verify that the protocol rejects them properly.

### 15.1. Creating test frames and testing fragmentation

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFramingTest {

    private static byte[] wire(
            int type, int requestId, byte[] payload) {
        ByteBuf out = Unpooled.buffer(
                ProtocolComponents.HEADER_BYTES + payload.length);
        try {
            out.writeShort(ProtocolComponents.MAGIC);
            out.writeByte(ProtocolComponents.VERSION);
            out.writeByte(type);
            out.writeInt(requestId);
            out.writeInt(payload.length);
            out.writeBytes(payload);
            return ByteBufUtil.getBytes(out);
        } finally {
            out.release();
        }
    }

    @Test
    void motFrameDenQuaNhieuLanRead() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        ProtocolComponents.MAX_FRAME_BYTES,
                        8, 4, 0, 0, true),
                new ProtocolComponents.ProtocolMessageDecoder());

        byte[] frame = wire(
                ProtocolComponents.HELLO, 42, new byte[16]);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(frame, 0, 5)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(frame, 5, frame.length)));

            ProtocolComponents.ProtocolMessage decoded =
                    ch.readInbound();
            assertNotNull(decoded);
            assertEquals(ProtocolComponents.HELLO, decoded.type());
            assertEquals(42, decoded.requestId());
            assertEquals(16, decoded.payload().length);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void nhieuFrameTrongMotLanRead() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        ProtocolComponents.MAX_FRAME_BYTES,
                        8, 4, 0, 0, true),
                new ProtocolComponents.ProtocolMessageDecoder());

        byte[] first = wire(ProtocolComponents.PING, 1, new byte[0]);
        byte[] second = wire(ProtocolComponents.PING, 2, new byte[0]);
        byte[] combined = new byte[first.length + second.length];

        System.arraycopy(first, 0, combined, 0, first.length);
        System.arraycopy(second, 0, combined, first.length, second.length);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(combined));

            ProtocolComponents.ProtocolMessage a = ch.readInbound();
            ProtocolComponents.ProtocolMessage b = ch.readInbound();

            assertNotNull(a);
            assertNotNull(b);
            assertEquals(1, a.requestId());
            assertEquals(2, b.requestId());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

These two tests verify that the decoder does not depend on `channelRead` boundaries. The first sends a single frame split across multiple fragments; the second sends multiple concatenated frames in one buffer.

### 15.2. Testing the state machine and message ordering

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolSessionTest {

    private static int takeOutboundType(EmbeddedChannel ch) {
        ByteBuf frame = ch.readOutbound();
        assertNotNull(frame);
        try {
            return frame.getUnsignedByte(frame.readerIndex() + 3);
        } finally {
            frame.release();
        }
    }

    @Test
    void handshakeSauDoPingDuocChapNhan() {
        byte[] expectedProof = new byte[] {1, 2, 3};

        ProtocolComponents.HandshakeVerifier verifier =
                new ProtocolComponents.HandshakeVerifier() {
                    @Override
                    public byte[] createChallenge(byte[] clientNonce) {
                        return new byte[16]; // For test use only.
                    }

                    @Override
                    public boolean verify(
                            byte[] nonce, byte[] challenge, byte[] proof) {
                        return Arrays.equals(expectedProof, proof);
                    }
                };

        EmbeddedChannel ch = new EmbeddedChannel(
                new ProtocolComponents.ProtocolMessageEncoder(),
                new ProtocolComponents.SessionHandler(verifier));

        try {
            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.HELLO, 7, new byte[16]));
            assertEquals(ProtocolComponents.CHALLENGE,
                    takeOutboundType(ch));

            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.AUTH, 7, expectedProof));
            assertEquals(ProtocolComponents.AUTH_OK,
                    takeOutboundType(ch));

            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.PING, 8, new byte[0]));
            assertEquals(ProtocolComponents.PONG,
                    takeOutboundType(ch));
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void tuChoiPingTruocHandshake() {
        ProtocolComponents.HandshakeVerifier verifier =
                new ProtocolComponents.HandshakeVerifier() {
                    @Override
                    public byte[] createChallenge(byte[] nonce) {
                        return new byte[16];
                    }

                    @Override
                    public boolean verify(
                            byte[] nonce, byte[] challenge, byte[] proof) {
                        return false;
                    }
                };

        EmbeddedChannel ch = new EmbeddedChannel(
                new ProtocolComponents.ProtocolMessageEncoder(),
                new ProtocolComponents.SessionHandler(verifier));

        try {
            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.PING, 99, new byte[0]));

            assertEquals(ProtocolComponents.ERROR,
                    takeOutboundType(ch));
            ch.runPendingTasks();
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

The verifier in the test uses fixed challenge/proof values to produce deterministic outcomes. This is **not** a production authentication algorithm. The goal is to prove that the state machine accepts PING only after valid HELLO and AUTH.

### 15.3. Additional test cases to cover

| Case | Expected outcome |
| --- | --- |
| Incomplete header bytes | Do not emit frame yet |
| Payload arrives in fragments | Emit message only after full length arrives |
| Multiple frames in one read | Emit all messages in byte order |
| Negative/oversized/overflowing length per protocol | Reject or close; never allocate from untrusted value |
| Bad magic/version/type | Protocol error and close per policy |
| DATA before AUTH | ERROR/close |
| AUTH with wrong request ID | Reject |
| Handshake timeout | Close and clean up |
| Client closes while auth is running | Discard late result, release resources |
| Duplicate request ID | Apply duplicate/idempotency rule |
| Slow outbound peer | Backpressure, bounded queue |
| TLS handshake failure | Do not process application frames |
| UDP datagram loss/duplication/reordering | Sequence/replay policy enforced |

`EmbeddedChannel` does not replace integration tests over real TCP/UDP sockets, TLS, NAT, packet loss, multiple EventLoops, and memory pressure. It helps verify decoder/state machine logic quickly and repeatably.

## 16. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Treating one `channelRead` as one TCP message | Partial parsing or mis-merged requests | Use a frame decoder |
| Reading length and allocating immediately without max check | Exhausts heap/direct memory | Cap frame before accumulating/allocating |
| Delimiter can appear in payload without escaping | Splits messages incorrectly | Define escaping or switch to length-prefix |
| Using `capacity()` as payload length | Reads unwritten/already-consumed bytes | Use readable region and frame contract |
| Storing session state in static fields | One client affects another client | Handler instance per Channel or Channel attribute |
| Annotating a stateful handler with `@Sharable` | Race conditions across connections | Do not share or isolate state per Channel |
| Allowing DATA before AUTH | Bypasses session policy | State machine validates every message |
| Treating `channelActive` as AUTH success | Confuses transport with application state | Separate handshake/application authentication |
| Blocking auth in EventLoop | Stalls all Channels on the same EventLoop | Offload with bounds, return to EventLoop to change state |
| Not cleaning up on `channelInactive` | Leaks nonces, queues, pending requests, and references | Idempotent cleanup tied to lifecycle |
| Relying on TCP for exactly-once | Retries can re-execute business operations | Request ID, idempotency key, ACK |
| Leaving UDP datagrams unbounded | Fragmentation, amplification, memory/CPU abuse | Limit size, rate, and authenticate |
| Using TLS instead of framing | Message boundaries remain unknown | TLS before codecs, framing at application layer |

## 17. Pre-implementation protocol design checklist

Before writing decoders or handlers, document these decisions clearly:

- Does the wire format include magic/version/type?
- Does framing use fixed length, delimiter, or length prefix?
- What are the signedness, byte order, and units of the length field?
- What are the max frame and max payload sizes?
- Are overflow, nesting depth, and invalid encoding checked?
- Which message types are allowed in each state?
- What are the handshake deadline, retry limit, and authentication policy?
- Is TLS mandatory? How do server and client verify certificates?
- How are request IDs/sequences generated, reused, and checked for duplicates?
- Are multiple in-flight requests and out-of-order responses allowed?
- Which resources are cleaned up on Channel close, timeout, or reconnect?
- How are queues, frames, in-flight requests, and pending outbound data bounded?
- Is there backpressure when the Channel is not writable?
- Are fragmentation, coalescing, invalid frames, invalid states, timeouts, and close tested?

### Self-check questions

1. **Why is a single TCP read not equivalent to one application message?** TCP provides a byte stream; one message may be split and multiple messages may be coalesced.
2. **What does length-prefixing provide?** It tells the decoder how many bytes to wait for to identify a complete frame.
3. **Why is `maxFrameLength` necessary?** It prevents untrusted lengths from causing the server to accumulate or allocate excessive memory.
4. **Does `LengthFieldBasedFrameDecoder` validate message types?** No. It only identifies frames; the message decoder must inspect the header.
5. **Does `channelActive` mean the session is authenticated?** No. That is only a transport lifecycle event.
6. **Why must the state machine be per Channel?** Each connection has its own handshake, identity, sequence, and lifecycle.
7. **Should a stateful handler be shared with `@Sharable`?** No, unless state is explicitly isolated and proven thread-safe.
8. **When authentication queries a DB, can it be called directly inside the handler?** Never block the EventLoop; offload and return the result to the EventLoop.
9. **Does TCP guarantee a request executes only once?** No. Retries/reconnects can repeat requests; idempotency is required.
10. **Does UDP need protocol state?** Yes, if the application needs sessions, authentication, sequencing, or replay protection.
11. **Does TLS replace framing?** No. TLS secures the channel; framing and application state remain protocol responsibilities.
12. **What can `EmbeddedChannel` verify?** Framing logic, codecs, state transitions, and outbound ownership; it does not replace real network integration tests.

**Key takeaway:** A correct application protocol answers two questions in order: **"Have we received a complete message?"** and **"Is this message valid in the current state?"** Use a frame decoder to handle the byte stream and enforce size limits; use a message decoder to validate structure; use a per-Channel state machine to coordinate handshake, authentication, request/response, and close. Combine a non-blocking EventLoop, proper ByteBuf ownership, timeouts, TLS, backpressure, and fragmentation/coalescing tests so the protocol behaves reliably when the network splits packets, coalesces data, slows down, or drops connections unexpectedly.
