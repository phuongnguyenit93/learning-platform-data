# Separating Framing, Protocol, and Business Handlers

> **Chapter:** Handler Design  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty; understanding `EventLoop`, `Channel`, `ChannelPipeline`, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

When writing a TCP server, it may look simplest to put everything in one `channelRead(...)`: read bytes, find command boundaries, decode strings, validate commands, query data, and write replies. That approach quickly becomes unmaintainable: TCP can split or coalesce writes; decoders must accumulate bytes; business logic can be slow; buffers are reference-counted; a formatting error is not necessarily a business error.

In Netty, a cleaner design **separates handlers along responsibility boundaries**:

1. **Framing handler:** Determines what constitutes *one complete message* within the TCP byte stream.
2. **Protocol handler (protocol codec/validation):** Turns a frame into a typed request, validates syntax, and turns typed responses into wire-formatted payloads.
3. **Business handler (application/business):** Executes the meaning of the request, coordinates services, creates responses, and manages session state.

All three layers can run on a single EventLoop; **separating layers of responsibility does not mean creating three threads**. The goal is giving each layer clear inputs, outputs, resource ownership, and error policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the exact responsibilities of framing decoders, protocol decoders/encoders, and business handlers.
2. Describe how data moves through `ChannelPipeline` along **inbound HEAD → TAIL** and **outbound TAIL → HEAD**.
3. Design a length-prefixed TCP protocol, distinguishing **byte length** from `String` length.
4. Build a Netty 4.x server using `LengthFieldBasedFrameDecoder`, `MessageToMessageDecoder<ByteBuf>`, `MessageToMessageEncoder<Response>`, `LengthFieldPrepender`, and `SimpleChannelInboundHandler<Request>`.
5. Keep command-processing logic inside a service independent of Netty APIs, and test each layer in isolation.
6. Manage `ByteBuf`, auto-release, and ownership transfers across encoders, decoders, and worker threads.
7. Choose appropriate error policies for oversized frames, invalid UTF-8, malformed commands, business errors, and I/O failures.
8. Ensure handlers never block the EventLoop, and bound in-flight requests and response ordering.
9. Use `EmbeddedChannel` to test fragmented/coalesced frames and replies without confusing it with real socket/TLS tests.

## 2. Responsibilities of the Three Layers

Suppose a client sends `PING` and the server must return `PONG`. TCP exposes only a **byte stream**, not a built-in notion of `PING` as a message. A protocol must define boundaries, syntax, and semantics.

```mermaid
flowchart LR
    A["TCP ByteBuf from Channel"] --> B["Framing handler"]
    B -->|"Single-frame ByteBuf"| C["Protocol decoder"]
    C -->|"Typed Request"| D["Business handler"]
    D -->|"Typed Response"| E["Protocol encoder"]
    E -->|"Payload ByteBuf"| F["Frame encoder"]
    F --> G["TCP transport"]
```

| Layer | Input | Output | Allowed decisions | What it should not do |
| --- | --- | --- | --- | --- |
| **Inbound framing** | Raw byte chunks from TCP | One or more `ByteBuf` frames | Is a frame complete yet? Are length/delimiters valid and within bounds? | Interpret `PING`, query DB |
| **Protocol decoder** | One complete frame | Typed DTO/request | Charset, syntax, required fields, version, message type code | Wait on network/database, run business rules |
| **Business handler** | Structured request | Response or business action | Processing rules, permissions, session, service calls | Reassemble TCP bytes, manually parse 4-byte length headers |
| **Protocol encoder** | Typed response | Payload `ByteBuf` | Response formatting, charset, serialization | Choose business outcome or unilaterally retry network sends |
| **Outbound framing** | Payload `ByteBuf` | Length/header-prefixed `ByteBuf` | Compute byte length and prepend header | Re-encode DTOs or confirm peer processed request |

In larger systems, the **protocol layer** may also handle authentication, state machines, version negotiation, routing, and error mapping. Depending on complexity, those steps can live in dedicated handlers. The vital boundary is that framing knows nothing of business rules, and business logic stays decoupled from how TCP splits bytes.

### Three Questions to Answer Separately

- **Framing:** "How many more bytes are needed before we have one complete message?"
- **Protocol:** "What request type is this, and do fields match the wire format?"
- **Business:** "Is this valid request permitted, and what is its result?"

A request can be **well-framed yet syntactically invalid**, or **syntactically valid yet unauthorized**. Mixing all three in one handler makes error policies and per-layer metrics hard to implement.

## 3. Choosing an Example: Length-Prefixed TCP with Typed Commands

To illustrate, let us define a small text protocol over TCP:

```text
+----------------------+-----------------------------------+
| 4-byte length (BE)   | UTF-8 Payload (length bytes)      |
+----------------------+-----------------------------------+
   0 .. MAX_PAYLOAD       "PING" or "ECHO:<content>"
```

Rules:

- Header is a **4-byte big-endian unsigned integer**, specifying **payload byte length**, excluding the header itself.
- Payload uses UTF-8; max request size in this example is **8 KiB**.
- Two valid requests: `PING` and `ECHO:<text>`; `<text>` may be empty.
- Once parsed, the protocol produces `Request{kind, text}`. The business handler knows nothing about wire bytes.
- Business logic returns `Response{payload}`; `PING → PONG`, `ECHO:abc → ECHO:abc`.
- Responses are also UTF-8 encoded and prefixed with a 4-byte length.
- This is a training protocol without request IDs, authentication, version fields, checksums, or multiplexing policies.

Example `PING` request:

```text
Hex header:      00 00 00 04
Hex UTF-8:       50 49 4E 47
Sent over TCP:   00 00 00 04 50 49 4E 47
                              P  I  N  G
```

Upon receiving this request, the framing decoder converts arbitrary byte arrivals into **a 4-byte payload frame `PING`**; the protocol decoder builds a typed `Request`; the business service returns `PONG`; the outbound path runs in reverse.

### Why Must Length Be Computed in Bytes?

`String.length()` returns Java UTF-16 code units, **not UTF-8 byte length**. Many Unicode characters take multiple bytes. Writing a length header using `String.length()` causes clients to under-read or over-read payloads, corrupting framing for all subsequent messages.

Solution: the protocol encoder converts `String` to a `ByteBuf` first; **afterward**, `LengthFieldPrepender` reads `readableBytes()` of the payload and prepends the length prefix. This outbound order is shown in sections 6–7.

## 4. Inbound Framing Layer: Handling the TCP Byte Stream

TCP preserves byte order yet **does not preserve client `write` call boundaries**. An 8-byte frame can arrive in three fragments, or multiple frames can arrive in one read:

```text
Case A — fragmented:
  read 1: 00 00
  read 2: 00 04 50
  read 3: 49 4E 47
→ Completes one frame: PING

Case B — coalesced:
  read 1: [full PING frame] [full ECHO:abc frame]
→ Decoder must emit two separate frames.
```

`LengthFieldBasedFrameDecoder` reads the header, waits for the full payload, and emits frames per configuration:

```java
int maxPayloadBytes = 8 * 1024;
new LengthFieldBasedFrameDecoder(
    maxPayloadBytes + 4, // maxFrameLength includes the 4-byte header
    0,                   // lengthFieldOffset
    4,                   // lengthFieldLength
    0,                   // lengthAdjustment: header counts payload only
    4                    // initialBytesToStrip: strip header from output
);
```

Downstream, the protocol decoder sees only **complete payload `ByteBuf`s**, without worrying how many `channelRead` calls delivered them.

### What Framing Options Exist?

| Type | Handler | When to use | Risks to handle |
| --- | --- | --- | --- |
| Newline/delimiter | `LineBasedFrameDecoder` / `DelimiterBasedFrameDecoder` | Line-oriented protocols | Escaping delimiters, max frame size |
| Length-prefix | `LengthFieldBasedFrameDecoder` | Variable-length messages, binary/text | Byte order, length width, max length |
| Fixed-length | `FixedLengthFrameDecoder` | Fixed-size records | Actual data must strictly match N bytes |
| Custom | `ByteToMessageDecoder` | Complex headers, state machines | Partial input, resetting reader index, buffer release |

**A framing decoder does not decide whether `PING` is allowed.** It only ensures bytes form a valid frame per the agreed wire format. `TooLongFrameException` is a framing failure, distinct from a service failing to find data.

### Why Enforce Frame Limits Up Front?

A client can send a length header claiming hundreds of MB and then trickle bytes slowly. Without a cap, decoders can allocate massive memory or hold connections open indefinitely. At minimum, enforce max frame size, timeouts/idle policies, and connection limits; never blindly trust client-supplied length fields.

A framing max length is a **per-frame limit**; it does not bound total queued frames, business tasks, or server-wide memory.

## 5. Protocol Layer: Converting Frames into Typed Requests

Once a payload frame arrives, the protocol layer must:

- Decode UTF-8; decide whether to accept or reject malformed byte sequences.
- Identify the message type: `PING` or `ECHO:`.
- Validate syntax and field constraints.
- Construct an immutable object representing a meaningful application request.

`MessageToMessageDecoder<ByteBuf>` fits naturally here: the handler consumes one complete `ByteBuf` and adds one or more typed requests to `out`.

```text
ByteBuf("ECHO:xin chào")
       │ MessageToMessageDecoder<ByteBuf>
       ▼
Request(kind=ECHO, text="xin chào")
```

**Strict UTF-8 decoding policy:** `StringDecoder` depending on configuration may substitute replacement characters for malformed bytes. If your wire protocol must reject invalid encodings, use `CharsetDecoder` with `CodingErrorAction.REPORT` or an equivalent decoder. The full example below enforces this strict check.

### Protocol Validation vs. Business Validation

| Input | Which step? | Illustrative policy |
| --- | --- | --- |
| Header length exceeds 8 KiB | Framing | Reject/close child |
| Payload is invalid UTF-8 | Protocol decoding | Reject/close child |
| Payload `"WHAT"` does not match grammar | Protocol decoding | Reject/close or return syntax error if specified |
| Request `ECHO:hello` but user lacks permission | Business authorization | Return permission error per protocol |
| Downstream dependency times out | Business/infrastructure | Bounded timeout, controlled retry, or temporary error |
| Encoded response exceeds protocol format | Protocol encoding | Handle encoding error; never silently truncate |

Do not turn every business error into `CorruptedFrameException`. Wire format errors and domain errors have different handling paths, metrics, and severities.

### Do Not Stuff Session State Arbitrarily into Decoders

A protocol decoder may need state for handshakes/versions, yet state representing **business rules**—such as "at most 5 concurrent transactions per user"—belongs in a service/session manager or dedicated coordination handler. Clear boundaries ensure business rule changes do not force edits to framing code.

## 6. Business Layer: Processing Requests Without Touching Raw ByteBuf

A clean business handler receives a typed `Request` and produces a typed `Response`. It never:

- Calls `SocketChannel.read()` looking for the next frame;
- Reads a 4-byte length prefix from a `ByteBuf`;
- Computes UTF-8 byte lengths manually for replies;
- Relies on client `write` counts to infer request counts.

For lightweight logic, the service can be a pure function:

```java
Response handle(Request request) {
    switch (request.kind()) {
        case PING:
            return new Response("PONG");
        case ECHO:
            return new Response("ECHO:" + request.text());
        default:
            throw new IllegalArgumentException("Unsupported kind");
    }
}
```

This snippet illustrates the idea; a complete Netty 4.x class appears in section 7. Real services may also handle authentication, authorization, idempotency checks, persistence, and external calls.

### Processing Time and the EventLoop

Business handlers on child TCP Channels normally run on Netty worker `EventLoop`s. One EventLoop serves **multiple Channels**. Therefore:

- Brief CPU logic can run directly on the EventLoop.
- Synchronous JDBC queries, blocking HTTP clients, or `Thread.sleep` **must not run on the EventLoop**.
- For external I/O, use asynchronous APIs or offload to an executor with **bounded threads and queues**.
- When external callbacks finish, route session state updates back to `ctx.executor()` (or whichever executor owns the handler's state) and verify the Channel is still active.
- Never pass an auto-released `ByteBuf` to a worker; convert it into an independent DTO or explicitly manage retain/release.

**Separating three layers only organizes code responsibilities.** It does not automatically enforce in-flight request limits, timeouts, backpressure, or response ordering; those mechanisms must still be designed explicitly.

## 7. Complete Netty 4.x Java Example: frame → request → business → response → frame

This demo server illustrates the three-layer architecture cleanly. A single Java file `LayeredCommandServer.java` nests the classes so the example is self-contained. The project requires a Netty 4.x dependency. Max request payload is 8 KiB.

### 7.1. Server Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class LayeredCommandServer {
    static final int MAX_PAYLOAD = 8 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Create fresh handlers per Channel to avoid sharing stateful decoders.
    static void installPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
         .addLast("requestDecoder", new RequestDecoder())
         .addLast("frameEncoder", new LengthFieldPrepender(4))
         .addLast("responseEncoder", new ResponseEncoder())
         .addLast("business",
                new BusinessHandler(new CommandService()));
    }

    enum Kind { PING, ECHO }

    // Messages are objects independent of the original ByteBuf.
    static final class Request {
        final Kind kind;
        final String text;

        Request(Kind kind, String text) {
            this.kind = kind;
            this.text = text;
        }
    }

    static final class Response {
        final String payload;

        Response(String payload) {
            this.payload = payload;
        }
    }

    // INBOUND PROTOCOL LAYER: payload bytes -> typed Request.
    static final class RequestDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf frame,
                              List<Object> out) {
            // Bounded copy (frame <= MAX_PAYLOAD).
            // getBytes does not advance frame's readerIndex.
            byte[] bytes = new byte[frame.readableBytes()];
            frame.getBytes(frame.readerIndex(), bytes);

            final String command;
            try {
                command = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
            } catch (CharacterCodingException malformed) {
                throw new CorruptedFrameException(
                    "Invalid UTF-8 payload", malformed);
            }

            if (command.equals("PING")) {
                out.add(new Request(Kind.PING, ""));
            } else if (command.startsWith("ECHO:")) {
                out.add(new Request(Kind.ECHO, command.substring(5)));
            } else {
                throw new CorruptedFrameException(
                    "Unsupported request syntax");
            }

            // MessageToMessageDecoder manages releasing the accepted
            // input frame per Netty's contract.
        }
    }

    // BUSINESS LAYER: service knows nothing of Netty/ByteBuf/sockets.
    static final class CommandService {
        Response handle(Request request) {
            if (request.kind == Kind.PING) {
                return new Response("PONG");
            }
            if (request.kind == Kind.ECHO) {
                return new Response("ECHO:" + request.text);
            }
            throw new IllegalArgumentException("Unsupported kind");
        }
    }

    // Handler merely dispatches typed messages to service and writes responses.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Request> {
        private final CommandService service;

        BusinessHandler(CommandService service) {
            this.service = service;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Request request) {
            // Service is very fast; does not block EventLoop.
            Response response = service.handle(request);

            // Outbound flows back through ResponseEncoder then FrameEncoder.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: close child on framing/protocol/I/O errors.
            // Production: classify exceptions, emit metrics, bound logging.
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }

    // OUTBOUND PROTOCOL LAYER: typed Response -> UTF-8 ByteBuf.
    static final class ResponseEncoder
            extends MessageToMessageEncoder<Response> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                              Response response,
                              List<Object> out) {
            byte[] bytes = response.payload.getBytes(
                StandardCharsets.UTF_8);

            // In this training protocol, response never exceeds
            // max request payload if service follows PING/ECHO rules.
            if (bytes.length > MAX_PAYLOAD) {
                throw new IllegalArgumentException(
                    "Response exceeds protocol limit");
            }

            ByteBuf encoded = ctx.alloc().buffer(bytes.length);
            encoded.writeBytes(bytes);
            out.add(encoded);
        }
    }
}
```

### 7.2. Each Handler Performs One Job

| Handler | Input → output types | Contract |
| --- | --- | --- |
| `LengthFieldBasedFrameDecoder` | TCP fragments `ByteBuf → framed ByteBuf` | Never emits incomplete frames; enforces max size |
| `RequestDecoder` | Framed `ByteBuf → Request` | Strict UTF-8, explicit grammar, rejects malformed input |
| `BusinessHandler` | `Request → Response` | Executes command without parsing bytes |
| `ResponseEncoder` | `Response → payload ByteBuf` | UTF-8 encoding, response size check |
| `LengthFieldPrepender` | `payload ByteBuf → length-prefixed ByteBuf` | Prepends 4-byte header matching payload byte count |

**Direction note:** The table lists responsibilities; outbound handler order in the pipeline is chosen to match `BusinessHandler` calling `ctx.writeAndFlush(...)`. See section 8 to avoid a common ordering mistake.

### 7.3. Why Not Just Add StringDecoder and Parse in the Business Handler?

That shortcut can suffice for trivial protocols. However, once you add message versions, opcodes, request IDs, validation, and distinct DTOs, a separate protocol decoder lets you:

- Centralize parsing and syntax error handling.
- Unit-test valid/malformed requests independently of business services.
- Keep business handlers ignorant of byte order or field delimiters.
- Swap JSON/Protobuf/binary encodings while preserving most business logic.
- Let business handlers accept well-typed domain values instead of arbitrary strings.

Conversely, **do not over-split into unnecessary handlers**. The goal is clear contracts, not maximizing class count.

### 7.4. Enforcing Bounds in Both Directions

`MAX_PAYLOAD` caps oversized inbound frames. Outbound `ResponseEncoder` also checks size. In production, also cap per-connection queues, concurrent requests, timeouts, rate limits, and total direct memory. Two per-frame limits alone **do not** protect the system under many concurrent frames or connections.

## 8. Pipeline Order: Inbound Forward, Outbound Reverse

The pipeline is constructed in this order:

```text
HEAD
  |
  v
[frameDecoder]     inbound: byte stream -> frame ByteBuf
  |
  v
[requestDecoder]   inbound: frame ByteBuf -> Request
  |
  v
[frameEncoder]     outbound: prepends 4-byte length to payload
  |
  v
[responseEncoder]  outbound: Response -> payload ByteBuf
  |
  v
[business]         inbound: Request -> decides Response
  |
  v
TAIL
```

When Netty receives a request, inbound handlers run **HEAD → TAIL**. Outbound from `business` via `ctx.writeAndFlush(Response)` travels backward through outbound handlers **located before the `business` context**:

```mermaid
sequenceDiagram
    participant T as TCP Transport
    participant F as frameDecoder
    participant D as requestDecoder
    participant B as business
    participant E as responseEncoder
    participant L as frameEncoder

    T->>F: byte stream
    F->>D: framed ByteBuf
    D->>B: Request
    B->>E: ctx.writeAndFlush(Response)
    E->>L: UTF-8 ByteBuf
    L->>T: 4-byte length + payload
```

**Why is `frameEncoder` added before `responseEncoder` in `addLast` order?** Because outbound flows in reverse. The response must be encoded **first**, so the frame encoder can count its bytes and prepend the length header. Reversing them can feed an unencoded `Response` into the length prepender or produce invalid wire bytes.

### `ctx.writeAndFlush` vs. `ctx.channel().writeAndFlush`

- `ctx.writeAndFlush(msg)` searches for outbound handlers starting **immediately before the current context**.
- `ctx.channel().writeAndFlush(msg)` starts from the **TAIL of the entire pipeline**.
- Placing an encoder after `business` while calling `ctx.writeAndFlush` skips that encoder.
- Never change where writes originate without reviewing handler ordering and inbound/outbound flow.

An inbound-only handler is skipped by Netty when traversing outbound handlers; hence `frameDecoder` is not invoked on the send path.

## 9. Step-by-Step Walkthrough for a PING Request

Client sends:

```text
00 00 00 04 50 49 4E 47
```

Processing flow:

1. **Transport:** `ByteBuf` may contain the whole frame or only a few bytes.
2. **Framing:** `LengthFieldBasedFrameDecoder` waits for 4 header bytes + 4 body bytes, strips the header, and emits a `ByteBuf` containing `50 49 4E 47`.
3. **Protocol decode:** `RequestDecoder` validates UTF-8, recognizes `"PING"`, and emits `Request(Kind.PING, "")`.
4. **Business:** `CommandService.handle` returns `Response("PONG")`; the handler does not call `fireChannelRead` because the request is consumed.
5. **Protocol encode:** `ResponseEncoder` creates a UTF-8 `ByteBuf` `50 4F 4E 47`.
6. **Frame encode:** `LengthFieldPrepender(4)` prepends the header `00 00 00 04`.
7. **Transport:** Netty submits the bytes down the outbound pipeline/socket.

**There is no guarantee** that one frame maps to one TCP packet, one kernel `read`, one `channelRead`, or one `write` syscall. Framing shields protocol and business logic from that fragmentation.

### Unicode Example

For `ECHO:xin chào`, the UTF-8 byte count of accented characters exceeds the character count. The encoder calls `getBytes(StandardCharsets.UTF_8)` before prepending length, ensuring the byte count matches. Clients must use the same charset, header byte order, and framing specification.

## 10. Testing Each Layer with EmbeddedChannel

`EmbeddedChannel` runs handlers/pipelines in memory without opening real sockets. You can write per-layer tests or whole-pipeline logic integration tests; each serves a distinct purpose.

### 10.1. Full-Pipeline Test: Frame Split Across Two Chunks

JUnit Jupiter example placed in the same package as `LayeredCommandServer`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LayeredCommandServerTest {
    @Test
    void fragmentedPingIsDecodedAndReencoded() {
        EmbeddedChannel ch = new EmbeddedChannel();
        LayeredCommandServer.installPipeline(ch.pipeline());

        try {
            // First two bytes of the 4-byte length header.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0}));
            assertNull(ch.readOutbound());

            // Remaining two length bytes + "PING" payload.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals(4, response.readInt());
                assertEquals("PONG",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readInbound());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test proves framing emits nothing until the header/payload are complete, the decoder constructs the request once bytes arrive, and the response is properly encoded and framed. It does not depend on real TCP packetization.

### 10.2. Testing Business Logic Alone Without Sockets or Codecs

Because `BusinessHandler` accepts a typed `Request`, you can build an `EmbeddedChannel` containing only that handler:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BusinessHandlerTest {
    @Test
    void typedRequestProducesTypedResponse() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LayeredCommandServer.BusinessHandler(
                new LayeredCommandServer.CommandService())
        );

        try {
            ch.writeInbound(new LayeredCommandServer.Request(
                LayeredCommandServer.Kind.PING, ""));

            LayeredCommandServer.Response response = ch.readOutbound();
            assertNotNull(response);
            assertEquals("PONG", response.payload);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test contains no frame decoder or response encoder: it checks the pure **business contract**. If the wire format changes from length-prefixed to newline-delimited, this business test should remain untouched.

### 10.3. Testing Two Frames Coalesced in One Buffer

A client can send two back-to-back messages that the server receives in a single `ByteBuf`. For example, `PING` followed by `ECHO:hi`:

```text
00 00 00 04 50 49 4E 47
00 00 00 07 45 43 48 4F 3A 68 69
```

Test steps:

1. Create one `ByteBuf` containing both frames and feed it via one `writeInbound(...)`.
2. Assert two outbound responses arrive in order when the service is synchronous: `PONG` and `ECHO:hi`.
3. Read the length header and payload from each buffer.
4. Release every `ByteBuf` retrieved from `readOutbound()`.
5. For payloads exceeding max length, verify the decoder throws and the Channel close policy triggers.

**There is no 1:1 relationship between `writeInbound` calls and messages.** Decoders can emit multiple messages from a single inbound read.

### 10.4. Testing the Protocol Decoder Independently

An `EmbeddedChannel` holding only `RequestDecoder` accepts payload `ByteBuf`s directly:

```java
EmbeddedChannel decoder = new EmbeddedChannel(
    new LayeredCommandServer.RequestDecoder());

try {
    decoder.writeInbound(
        Unpooled.copiedBuffer("ECHO:hi", StandardCharsets.UTF_8));

    LayeredCommandServer.Request request = decoder.readInbound();
    assertNotNull(request);
    assertEquals(LayeredCommandServer.Kind.ECHO, request.kind);
    assertEquals("hi", request.text);
} finally {
    decoder.finishAndReleaseAll();
}
```

Test invalid UTF-8, malformed syntax, and empty `ECHO:` branches; formatting errors should be tested separately from service errors.

### What Does EmbeddedChannel Not Test?

- It uses no real TCP sockets and does not fully simulate `Selector`/epoll/kqueue or kernel packet splitting.
- It does not prove TLS handshakes, certificate verification, or socket send/receive buffer behavior.
- It does not measure p95/p99 latency, throughput, memory pressure, or real backpressure against slow clients.
- It does not verify listener shutdown policies or isolation across live child connections after a child fails.

Therefore add **integration tests** with real TCP servers/clients to verify wire compatibility, half-close, timeouts, slow consumers, TLS, and concurrency.

## 11. ByteBuf Ownership at Handler Boundaries

In Netty, `ByteBuf` typically uses **reference counting**. Separating handlers clarifies **when data ownership moves between layers**.

### 11.1. Inbound Path

- Transport pushes buffers into the pipeline.
- `LengthFieldBasedFrameDecoder` accumulates/splits frames and manages internal buffers per Netty's API.
- `RequestDecoder extends MessageToMessageDecoder<ByteBuf>` receives one complete payload `ByteBuf`. For accepted messages, the base class releases the input after `decode` finishes; the decoder emits a fresh `Request` via `out`.
- `BusinessHandler extends SimpleChannelInboundHandler<Request>` consumes `Request`. `Request` is not `ReferenceCounted`, so there is no `release()`.
- The business service receives DTOs, never holding `ByteBuf`s.

Never do this inside a decoder:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf frame,
                      List<Object> out) {
    out.add(parse(frame));
    frame.release(); // WRONG: base MessageToMessageDecoder already handles release.
}
```

That causes a **double release**. Conversely, a custom handler extending `ChannelInboundHandlerAdapter` that consumes a `ByteBuf` without forwarding must release it explicitly.

### 11.2. Outbound Path

- `BusinessHandler` builds a `Response` object and calls `ctx.writeAndFlush(response)`.
- `ResponseEncoder` allocates a payload `ByteBuf` and adds it to `out`.
- `LengthFieldPrepender` creates/wraps a length-prefixed frame; Netty transport takes over the buffer for writing.
- Once an outbound message is handed off, never release memory already transferred to Netty. If you retain a reference for async inspection, define a separate ownership contract.

Remember that **write future completion is not a business-level ACK**: it does not prove the peer processed the request.

### 11.3. Resource Management Table

| Case | Rule |
| --- | --- |
| Observer peeks at `ByteBuf` and calls `fireChannelRead(msg)` | Do not release; ownership moves to the next handler |
| `MessageToMessageDecoder<ByteBuf>` consumes input | Let the base class manage releasing accepted inputs |
| Default `SimpleChannelInboundHandler<ByteBuf>` | Auto-releases after `channelRead0`; never forward without `retain` |
| Handler retains `ByteBuf` for async worker | Copy data or balance `retain`/`release` counts |
| Outbound `ByteBuf` added to `out` or `ctx.write` | Never release after handoff; release on error before handoff |
| Decoder buffers incomplete frame bytes | Use bounded accumulation decoder; clean up on close/error |

### Sharing Data Across Threads

For instance, if business logic runs slowly on another executor, **never pass an auto-released `ByteBuf` from a decoder into a worker**. Instead, let the decoder emit an independent `Request` (immutable strings, enums, etc.) for the worker. For large binary payloads, manage ownership via `retain()`/`retainedDuplicate()`, ensuring release across success, error, executor rejection, timeout, and Channel close paths.

## 12. Error Classification by Layer and Response Policies

Do not treat every exception identically across the whole pipeline. Identify where the error originated and whether to return a protocol error or close the connection.

| Layer | Example errors | Suggested behavior |
| --- | --- | --- |
| Framing | `TooLongFrameException`, invalid length header | Emit metric, reject/close child to avoid stream desynchronization |
| Protocol decode | Malformed UTF-8, missing field, unsupported opcode | Reply syntax error if defined by protocol and stream remains synchronized; otherwise close child |
| Business validation | Unauthorized, valid wire format violating domain rules | Return typed error `Response`, keep stream intact |
| Dependency | Timeout, DB failure, service unavailable | Bounded timeout, error response, or circuit breaker |
| Protocol encode | Oversized/unserializable response | Log error, decide to close or substitute safe error message |
| Transport | Connection reset, closed socket, write failure | Clean up per-Channel state and resources |
| Security/TLS | Handshake failure, untrusted peer | Close connection; never process plaintext application requests |

In section 7's demo, `BusinessHandler.exceptionCaught` closes the child whenever an exception reaches it: sufficient for illustration, **not a production error policy**. Production systems must classify and measure errors, determine when continuing on subsequent frames is safe, limit error details exposed to clients, and hide internal state.

### Why Should Syntax Errors and Business Errors Differ?

A syntactically valid `ECHO:hello` from an unauthenticated user is a **domain/security error**. The protocol decoder should still produce `Request` so the auth/business layer can reject permissions. By contrast, bytes failing UTF-8 decoding are a wire-representation error; the business handler lacks trustworthy data to act on.

### Do Not Swallow Exceptions Accidentally

An observing handler should call `ctx.fireExceptionCaught(cause)` so downstream error handlers can act. A terminal handler that already closed the Channel may omit forwarding once the failure is handled. Avoid logging the same exception in every handler, which duplicates metrics and slows the EventLoop.

## 13. Designing Stateful Protocols Without Polluting Business Logic

Real protocols often involve handshakes, version negotiation, authentication, or session states:

```text
CONNECTED
  ↓ handshake/version
NEGOTIATED
  ↓ authentication
AUTHENTICATED
  ↓ command requests
ACTIVE
  ↓ close/timeout
CLOSED
```

Clean division of responsibility:

- **Framing handler:** still extracts complete frames only, unaware of authentication status.
- **Protocol/session handler:** understands message types, session state, request IDs, message ordering, and handshakes. Can reject commands before authentication.
- **Business service:** enforces permissions and domain rules, accessing resources per user/tenant.
- **Transport:** manages connections, EventLoops, and reads/writes.

Session state must belong to **each Channel or an explicitly managed session object**. A handler holding an `authenticated` field must not be shared across Channels unless state isolation is explicitly engineered.

### `@Sharable` Is Not a Cure-All

- `ByteToMessageDecoder`/framing decoders usually hold **cumulative state**; instantiate a fresh one per Channel.
- Protocol decoders with session state must also stay isolated per Channel.
- Stateless encoders/services can be shared if genuinely thread-safe and Netty allows handler reuse, but **never mark a handler with mutable per-connection state `@Sharable`**.
- `ChannelInitializer` normally creates fresh handlers inside `initChannel` for each child.

### Handler Scope vs. Service Scope

A stateless business service can be shared across many Channels. Per-Channel coordinating handlers can hold session metadata. This split lowers coupling and avoids mixing client state.

## 14. When Business Logic Is Async: Keep the Three Layers Separate

Suppose a request must query a database. How to organize it:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant F as Frame decoder
    participant D as Protocol decoder
    participant H as Business handler / EventLoop
    participant W as Business executor/service
    participant E as Protocol + frame encoders

    C->>F: TCP bytes
    F->>D: Complete frame ByteBuf
    D->>H: Request DTO
    H->>W: Submit bounded async work
    Note over H: EventLoop returns to other I/O
    W-->>H: Post completion to Channel-owning executor
    H->>H: Check active/session/deadline
    H->>E: ctx.writeAndFlush(Response)
    E-->>C: Length-prefixed TCP bytes
```

Principles:

1. Decode requests into independent DTOs before leaving the EventLoop; never retain `ByteBuf`s already scheduled for decoder release.
2. Bound `businessExecutor` and in-flight requests; never create unbounded queues.
3. Business callbacks can run on external threads; never assume they run on the EventLoop.
4. Dispatch state updates and writes back to the proper executor; `ctx.executor()` is usually the EventLoop unless a custom `EventExecutorGroup` is attached.
5. Check that the Channel is still active and the request has not timed out or been canceled before writing.
6. Two requests processed concurrently may **finish out of arrival order**. If the protocol mandates ordering, enforce serial execution, request IDs, or a bounded reorder buffer.
7. `Channel.isWritable()`/`channelWritabilityChanged` signal outbound backpressure; they do not replace business queue limits.
8. Convert async errors into **typed error `Response`s** or handle them via dedicated error policies, rather than pushing raw exceptions through encoders.

**Never offload blocking work via `EventLoop.execute(...)`**; that simply schedules work onto the EventLoop itself. Blocking work must run on another executor or use genuinely asynchronous APIs.

## 15. TLS, UDP, and Layer Reusability

### 15.1. TLS over TCP

When adding TLS, `SslHandler` normally sits before the framing decoder on inbound:

```text
HEAD
  → SslHandler
  → frameDecoder
  → requestDecoder
  → frameEncoder
  → responseEncoder
  → business
TAIL
```

Inbound: **ciphertext → TLS plaintext bytes → frame → Request → business**. Outbound reverses: **Response → payload bytes → length prefix → SslHandler encrypts → socket**.

TLS brings handshakes, records, and overhead; it **does not replace application framing**. Never parse commands from encrypted bytes. Configure `SslContext`, certificates/keys, and handshake timeouts, and process protected commands only after a valid handshake.

With `SslHandler`, plaintext zero-copy techniques like `sendfile` may not apply directly. Wire TLS byte counts also differ from application payload lengths.

### 15.2. UDP Does Not Need Identical TCP Framing

UDP preserves **datagram boundaries** at the transport level. Netty's `DatagramChannel` normally emits inbound `DatagramPacket`s containing both payload and sender/recipient addresses, without creating child TCP `SocketChannel`s per peer.

What can be reused:

- `Request`/`Response` models;
- `CommandService` logic;
- Parts of protocol parsing/serialization if datagram payloads share the wire format.

What typically changes:

- Transport/`Bootstrap` and codecs unwrapping `DatagramPacket`;
- Routing responses back to client addresses;
- Policies for packet size, packet loss, duplicates/reordering, and timeouts/retries.

Never drop TCP's `LengthFieldBasedFrameDecoder` unchanged into UDP assuming consecutive datagrams merge into a stream. If a UDP protocol defines an internal length header, it validates structure within **each individual datagram**, not across a TCP stream.

## 16. Backpressure: Three Layers Cannot Prevent Overload Without Limits

Keeping framing, protocol, and business separated helps place limits at the right spots:

```mermaid
flowchart LR
    K["TCP kernel receive buffer"] --> F["Framing: max frame"]
    F --> P["Protocol: valid request"]
    P --> Q["Business: bounded in-flight/queue"]
    Q --> O["Outbound: Channel watermarks"]
    O --> S["TCP kernel send buffer / slow peer"]
```

| Bottleneck | Appropriate metric/limit |
| --- | --- |
| Oversized frames | `maxFrameLength`, frame-read timeout |
| Too many valid requests | Max in-flight per Channel/user, bounded executor |
| CPU-heavy parsing | Frame/field caps, codec metrics, CPU profiling |
| Slow services | Deadlines, queue time limits, circuit breakers, bounded pools |
| Slow-reading clients | `isWritable()`, `WRITE_BUFFER_WATER_MARK`, producer throttling |
| Too many TCP clients | Connection limits, idle timeouts, accept rate controls |
| Rising direct memory | `ByteBuf` ownership discipline, pooled allocator metrics, leak detection |

`AUTO_READ=false` can temporarily pause reading from a child Channel when at capacity, yet **does not guarantee each `read()` yields only one message**. One read cycle can emit multiple frames; enforce bounds at message boundaries and ensure reads resume reliably. For protocols needing more bytes to finish a frame or TLS handshake, pausing policies must avoid self-inflicted deadlocks.

## 17. Design Process for a New Handler

Before writing a class, answer:

1. **What is the input?** Raw `ByteBuf` fragments, framed `ByteBuf`, DTO, or another event?
2. **What is the output?** Unchanged forwarded message, new message, side effect, or response?
3. **Is the handler inbound, outbound, or duplex?** Which contexts does it actually traverse?
4. **Who owns the data?** Auto-release, retain, copy, release on error?
5. **Is there per-Channel state?** If so, create per-Channel instances or manage `Channel.attr` appropriately.
6. **Does it perform blocking work?** If yes, move service/worker execution off the EventLoop.
7. **Are data and queues bounded?** Max frame, max fields, in-flight caps, pending writes.
8. **Where do errors go?** Do frame errors, syntax errors, business errors, and connection errors follow distinct policies?
9. **Can it be tested with `EmbeddedChannel` in isolation?** Are input/output contracts clear enough?
10. **Is it transport-coupled?** If switching NIO to epoll, or TCP to UDP, which layers change?

### Example Package Structure by Responsibility

```text
com.example.network
  ├── bootstrap/
  │   └── ServerLauncher.java          # ServerBootstrap, EventLoop, bind
  ├── framing/
  │   └── FramingConfiguration.java    # frame decoder, prepender
  ├── protocol/
  │   ├── Request.java
  │   ├── Response.java
  │   ├── RequestDecoder.java
  │   └── ResponseEncoder.java
  ├── application/
  │   ├── CommandHandler.java          # Netty <-> service glue
  │   └── CommandService.java          # business logic
  └── tests/
      ├── FramingTest.java
      ├── ProtocolCodecTest.java
      ├── BusinessHandlerTest.java
      └── TcpIntegrationTest.java
```

This is a suggested layout, not a rigid package structure. What matters is that **business logic does not import Netty** unless genuinely necessary, and framing does not import business services.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mixing TCP reading, request parsing, and DB calls in `channelRead` | Hard to test, partial-read bugs, blocks EventLoop | Separate framing → protocol → business |
| Treating each `channelRead` as one request | TCP can split/coalesce bytes | Use bounded frame decoders |
| Decoder deciding user authorization | Couples protocol to domain | Move authorization to session/business layer |
| Business computing header length with `String.length()` | Wrong length for Unicode | Serialize to bytes before outbound framing |
| Placing `LengthFieldPrepender` after `ResponseEncoder` when `ctx.writeAndFlush` starts from wrong context | Wrong outbound order or skipped encoder | Trace TAIL→HEAD and order encoders properly |
| Forgetting `ctx.fireChannelRead(msg)` in an observer | Downstream handlers never receive messages | Forward when merely observing |
| Forwarding a released buffer | `IllegalReferenceCountException`/use-after-release | Track ownership and auto-release |
| Manually releasing in `MessageToMessageDecoder` while base also releases | Double release | Follow decoder contract |
| Sharing one stateful frame decoder across Channels | Corrupted streams or Netty rejects handler | Instantiate per Channel |
| Calling blocking JDBC on EventLoop | Every Channel on that EventLoop stalls | Async I/O or bounded offloading |
| Bounding frames without bounding request counts | Queues/services get overwhelmed | Enforce in-flight caps, bounded queues, timeouts |
| Treating `EmbeddedChannel` as proof of kernel TCP correctness | Socket I/O, TLS, and flow control remain untested | Add integration tests |
| Ignoring malformed UTF-8 | Characters silently replaced, breaking protocol expectations | Use strict `CharsetDecoder` if required by wire contract |
| Treating write future success as peer business completion | False delivery guarantees | Use application ACKs/request IDs where needed |

## 19. Practice Exercises

### Exercise A — Trace the PING Flow

Given bytes `00 00 00 04 50 49 4E 47`, write down the data type and contents at each stage:

1. After TCP transport;
2. After `LengthFieldBasedFrameDecoder`;
3. After `RequestDecoder`;
4. After `CommandService`;
5. After `ResponseEncoder`;
6. After `LengthFieldPrepender`.

Explain why the end result stays identical if TCP splits header and body across four reads.

### Exercise B — Add Protocol Versioning

Change the payload format to `v1|PING` or `v1|ECHO:<text>`. Specify:

- Does framing need changes?
- What must change in the protocol decoder and encoder?
- Does the business service need to know about `"v1|"`?
- When a client sends an unsupported `v2`, under what contract should you return an error vs. close the connection?

Write tests for valid-version requests and unknown-version requests.

### Exercise C — Compare Wire Format Changes

Switch from length-prefixed to a newline-delimited protocol (with escaping if payloads contain newlines). Keep `Request`/`Response` and `CommandService` as independent as possible. Identify exactly which tests must change and which remain green.

### Exercise D — Error Classification

Design tests for:

- Header declaring a payload over 8 KiB;
- Payload containing invalid UTF-8 bytes;
- Payload `WHAT` violating grammar;
- `ECHO:` with valid empty text;
- Service returning a domain error;
- Client closing the connection before response writes finish.

Trace which handlers each error traverses and who handles cleanup.

### Exercise E — Add a Bounded Business Executor

Assume `CommandService` calls a blocking database. Offload to an executor with at most `N` concurrent jobs and queue length `M`; completion callbacks must return to the Channel-owning executor. Write tests for out-of-order worker completions, executor task rejection, and client disconnect before job completion.

### Self-Assessment Questions

1. What does a framing handler do that a protocol decoder should not?
2. How do protocol validation and business validation differ?
3. Why must `LengthFieldBasedFrameDecoder` sit before `MessageToMessageDecoder<ByteBuf>`?
4. Should header message length be computed from `String.length()` or UTF-8 byte count?
5. When `BusinessHandler` calls `ctx.writeAndFlush(Response)`, which two outbound handlers execute and in what order?
6. How does `MessageToMessageDecoder<ByteBuf>` manage releasing its input?
7. Why should stateful decoders never be shared across child Channels?
8. When business logic runs a 200 ms blocking service call, why are multiple Channels on the same EventLoop affected?
9. Does an unauthorized command error belong to framing, protocol, or business?
10. Why can business handlers be tested with `EmbeddedChannel` without codecs?
11. When adding TLS, where should `SslHandler` be placed?
12. What changes when switching from TCP to UDP while keeping `PING/ECHO` command logic?
13. When a peer reads slowly, which queues beyond frame length must be bounded?
14. If two requests complete out of order, what does the protocol design need?

## 20. Takeaways

**The framing layer** turns a TCP byte stream into bounded, complete frames; **the protocol layer** validates wire format and converts frames ↔ typed requests/responses; **the business layer** executes command semantics and produces results without knowing about `ByteBuf` or TCP packets. In Netty, inbound flows **HEAD → TAIL**, while outbound from `ctx.writeAndFlush` flows **backward toward HEAD**: encoders must therefore be positioned along that path. Clear boundaries let you test layers individually with `EmbeddedChannel`, protect `ByteBuf` ownership, separate wire-format errors from domain errors, and swap transports/codecs with minimal business impact. Real deployments still require TLS, request/backpressure limits, timeouts, graceful shutdown, and never blocking the EventLoop.
