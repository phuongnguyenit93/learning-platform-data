# MessageToByteEncoder and Building Outbound Messages

> **Chapter:** Codecs and Framing  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

A Netty business handler typically works with objects such as `Response`, `CommandResult`, or `Event`. Yet TCP transport only sends bytes. Between those two worlds lies an **outbound encoding** step: serializing an object into a wire-protocol byte sequence, adding version/opcode/request ID fields, writing lengths, and handing the buffer to the transport.

`MessageToByteEncoder<I>` is Netty's base class for this job. The handler accepts a message of type `I`, writes bytes into a Netty-supplied `ByteBuf out`, and lets the framework forward that buffer down the pipeline. The base class also manages critical parts of message and buffer lifecycles, letting encoders focus on **exact byte formatting**.

This lesson builds a length-prefix encoder for TCP responses, analyzes the outbound direction of `ChannelPipeline`, UTF-8 byte-length calculation, `ByteBuf` ownership, error handling via `ChannelPromise`, and testing with `EmbeddedChannel`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `MessageToByteEncoder<I>` and its `encode(ctx,msg,out)` method.
2. Distinguish an encoder producing one `ByteBuf` from `MessageToMessageEncoder` producing one or more messages.
3. Write encoders for immutable DTOs, headers, opcodes, request IDs, and payloads.
4. Calculate length by **actual byte count**, especially with UTF-8, never using `String.length()`.
5. Place encoders properly in the pipeline as outbound travels from TAIL toward HEAD.
6. Understand why `encode` only writes to `out`, never calling `ctx.write` or releasing the output buffer manually.
7. Grasp ownership: the base encoder manages accepted input; the output buffer transfers to the outbound pipeline.
8. Handle validation, size bounds, encoding failures, and `ChannelPromise` outcomes.
9. Combine encoders with `LengthFieldPrepender` without prepending a length prefix twice.
10. Test byte order, format, Unicode, non-matching message types, and encoding failures using `EmbeddedChannel`.
11. Understand how TLS, UDP, backpressure, direct memory, and the EventLoop affect outbound encoding.

## 2. Where the Encoder Fits in Netty's Architecture

Business handlers should build application-level responses:

```java
Response response = new Response(42, "PONG");
ctx.writeAndFlush(response);
```

Transport has no knowledge of `Response`. `MessageToByteEncoder<Response>` converts it into bytes; afterward, other handlers can frame it, apply TLS encryption, or observe data before socket transmission.

```mermaid
flowchart LR
    A["Business handler<br/>Response object"] --> B["MessageToByteEncoder<br/>Response → ByteBuf"]
    B --> C["Framing / length prefix"]
    C --> D["TLS SslHandler"]
    D --> E["TCP transport"]
```

An outbound encoder is a `ChannelOutboundHandler`. When business calls `ctx.writeAndFlush(response)`, Netty traverses backward through outbound handlers located **ahead of the write-initiating context**. This is why registration order looks reversed relative to execution order when sending.

### Responsibility Boundaries

| Component | Accepts | Produces | Responsibility |
| --- | --- | --- | --- |
| Business handler | Request/DTO | Response/DTO | Decides response content |
| `MessageToByteEncoder` | Typed object | One ByteBuf | Serializes object into bytes |
| Framing encoder | Payload ByteBuf | Wire frame | Adds transport-level length/delimiter/header |
| `SslHandler` | Plaintext ByteBuf | TLS records | Encrypts/decrypts TLS |
| Transport | ByteBuf | I/O result | Writes bytes over socket/datagram |

Never put business logic such as user authorization checks or database queries inside `encode`. An encoder should be independently testable from an object to its expected wire bytes.

## 3. What Does `MessageToByteEncoder<I>` Do?

`MessageToByteEncoder<I>` extends Netty's outbound handler machinery. The base class performs these general steps:

1. Checks whether the outbound message is accepted by the encoder according to type `I`.
2. If not matching, forwards the message to the next outbound handler.
3. If matching, allocates an output `ByteBuf` from the allocator.
4. Calls `encode(ctx, msg, out)` for the encoder to write bytes.
5. Upon completion, forwards the output buffer to the next outbound handler with the write's promise.
6. If encoding fails, releases the untransferred output buffer and fails the promise.
7. Manages releasing the accepted input message per the base class contract.

The core method you override:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      MyMessage msg,
                      ByteBuf out) throws Exception {
    // Write wire bytes into out.
}
```

### No `List<Object> out`

This is a key difference from `MessageToMessageEncoder<I>`:

| Base Class | encode Signature | Result |
| --- | --- | --- |
| `MessageToByteEncoder<I>` | `encode(ctx,msg,ByteBuf out)` | Writes bytes into one ByteBuf |
| `MessageToMessageEncoder<I>` | `encode(ctx,msg,List<Object> out)` | Emits one or more outbound messages |

Use `MessageToByteEncoder` when a message serializes into **one contiguous byte sequence**. Use `MessageToMessageEncoder` when you need to emit multiple outbound messages or transform an object into another message type without necessarily writing directly into a single buffer.

### Encoders Handle Only Outbound

`MessageToByteEncoder` is not an inbound decoder. When the pipeline receives bytes from a socket, this handler is skipped during inbound handler lookup. Inbound requires `ByteToMessageDecoder`, `MessageToMessageDecoder`, or a decoder suited to the wire protocol.

## 4. Hands-On Wire Protocol: Length-Prefix and Typed Responses

We define a structured TCP response:

```text
+----------------------+------------------------------------------+
| 4-byte body length   | Body                                     |
| big-endian           |                                          |
+----------------------+------------------------------------------+
                       | 1 byte | 1 byte | 4 bytes | N bytes |
                       | version| opcode | requestId| payload |
```

Rules:

- Prefix is a **big-endian** 4-byte integer specifying body byte count, excluding the prefix itself.
- Body has a fixed 6-byte header: 1-byte version, 1-byte opcode, 4-byte request ID.
- Payload is UTF-8.
- Total body cannot exceed 8192 bytes.
- Current version is `1`.
- Opcode `0x02` denotes a PONG response; `0x7F` denotes an error/unsupported response in this example.
- Request ID is preserved so the client can correlate responses to requests.

Example `PONG` response for request ID 42:

```text
00 00 00 0A    ← body length = 10 bytes
01             ← version = 1
02             ← opcode = PONG
00 00 00 2A    ← requestId = 42
50 4F 4E 47    ← UTF-8 "PONG"
```

Body length is `1 + 1 + 4 + 4 = 10` bytes. The whole wire frame is 14 bytes including the 4-byte prefix.

### Why Measure in Bytes?

`String.length()` counts Java UTF-16 code units, not UTF-8 bytes. A single Unicode character can take multiple bytes. If a header length relies on character counts, the receiver will mis-slice payloads and lose frame synchronization.

Correct pattern:

```java
byte[] payload = response.payload.getBytes(StandardCharsets.UTF_8);
int payloadBytes = payload.length;
```

Then compute body length from the **encoded bytes**, not character length.

## 5. Outbound DTOs Should Be Clear and Immutable

An encoder should accept a cohesive object describing the response, rather than loose parameters from multiple layers:

```java
public final class Response {
    final int requestId;
    final int opcode;
    final String payload;

    public Response(int requestId, int opcode, String payload) {
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        if (opcode < 0 || opcode > 255) {
            throw new IllegalArgumentException("opcode must fit in one byte");
        }
        this.requestId = requestId;
        this.opcode = opcode;
        this.payload = payload;
    }
}
```

This is an illustrative DTO. In real applications, you can use records if the Java version supports them; on Java 8, a simple immutable class works well.

A well-designed DTO ensures:

- Business handlers do not manually allocate buffers and write individual bytes.
- Encoding unit tests need no socket startup.
- Wire format changes stay localized in the codec.
- Business handlers do not depend on byte order or field offsets.
- You avoid passing mutable `ByteBuf`s across layers merely to carry data.

Payload in this example is an immutable `String`. If a DTO holds a `byte[]`, decide whether defensive copying is needed in the constructor/getter, since arrays can be mutated externally.

## 6. Writing an Encoder With `MessageToByteEncoder<Response>`

The encoder writes prefix, version, opcode, request ID, and payload into a single output buffer:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.charset.StandardCharsets;

public final class ResponseEncoder
        extends MessageToByteEncoder<Response> {

    private static final int MAX_BODY_BYTES = 8192;
    private static final int FIXED_BODY_BYTES = 6;
    private static final int PROTOCOL_VERSION = 1;

    public ResponseEncoder() {
        super(Response.class);
    }

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response response,
                          ByteBuf out) {
        // Serialize before writing to validate total size.
        byte[] payload = response.payload.getBytes(StandardCharsets.UTF_8);

        if (payload.length > MAX_BODY_BYTES - FIXED_BODY_BYTES) {
            throw new EncoderException("Response payload is too large");
        }

        int bodyLength = FIXED_BODY_BYTES + payload.length;

        // ByteBuf defaults to big-endian byte order.
        out.writeInt(bodyLength);
        out.writeByte(PROTOCOL_VERSION);
        out.writeByte(response.opcode);
        out.writeInt(response.requestId);
        out.writeBytes(payload);
    }
}
```

`Response` is the DTO from section 5. Full imports are shown for the encoder; both classes can live in the same package. `super(Response.class)` restricts the encoder to `Response` and compatible subtypes.

### Why Not Allocate a Buffer Inside encode?

The base class already passes `out` allocated from the Channel's allocator. Write directly into that buffer. Calling `ctx.alloc().buffer()` yourself and copying into `out` creates extra allocations and an unnecessary copy.

### Why Not Call `ctx.write(out)` Inside encode?

The base class forwards the output buffer after `encode` returns and manages the promise/ownership. Calling `ctx.write` manually inside `encode` can:

- Trigger nested writes out of order;
- Bypass the original write's promise;
- Cause the base class to forward an empty buffer or complete the promise unexpectedly;
- Cause ownership bugs if the buffer is handed off twice.

**Contract:** `encode` only writes to `out` or throws; the base class handles sending the result down the pipeline.

## 7. Writing Typed Fields Into ByteBuf

`ByteBuf` provides typed write methods:

| Method | Bytes Written | Used For |
| --- | ---: | --- |
| `writeByte(value)` | 1 | Version, opcode, flags |
| `writeShort(value)` | 2 | Port, type, short length |
| `writeInt(value)` | 4 | Length, request ID |
| `writeLong(value)` | 8 | Timestamp, 64-bit sequence |
| `writeBytes(byte[])` | Array length | Pre-serialized payload |
| `writeCharSequence(seq,charset)` | Per charset | Strings, when writing directly |

`write...` methods advance the output's `writerIndex`. In the example, `out.writeInt(bodyLength)` writes four big-endian bytes; `writeByte` writes one byte for version/opcode; `writeInt(requestId)` writes the four-byte request ID; `writeBytes(payload)` writes exact UTF-8 bytes.

### Do Not Rely on Defaults If the Protocol Uses a Different Byte Order

Netty `ByteBuf`s default to big-endian. If the wire protocol specifies little-endian, use explicit methods such as `writeIntLE(value)` and a symmetric decoder `getIntLE(index)`. Encoder and decoder must agree; mismatched byte order often turns lengths into huge or negative numbers.

### Validate Before Writing

Compute and check lengths before writing any fields. If code writes headers first and then discovers the payload exceeds limits, the base class handles the encode failure and discards the untransferred buffer, yet validating upfront keeps logic cleaner and avoids half-written states.

## 8. How Does an Encoder Handle Non-Matching Message Types?

`MessageToByteEncoder<I>` checks whether outbound messages are accepted. For example, `ResponseEncoder` accepts `Response`; if an outbound message is a `String` or `ByteBuf` of another type, it passes through without invoking `encode`.

```java
ctx.writeAndFlush(new Response(42, 0x02, "PONG"));
ctx.writeAndFlush("already encoded text");
```

The first write goes through `ResponseEncoder`. The second write is not encoded by `ResponseEncoder`; it continues to the next matching outbound handler.

This helps when a pipeline has multiple encoders for distinct message types, though avoid ambiguous designs:

- Place handlers properly so every message type has a corresponding encoder.
- Never assume every message exiting an encoder has become a ByteBuf.
- If no handler converts a message, an unsupported outbound message type error may occur at the transport layer.
- You can override `acceptOutboundMessage` for complex type rules, though only when the default generic type check is insufficient.

## 9. Placing the Encoder Properly in ChannelPipeline

Consider the pipeline:

```text
HEAD
  |
  v
[frameDecoder]       inbound: bytes → frame
  |
  v
[requestDecoder]     inbound: frame → Request
  |
  v
[responseEncoder]    outbound: Response → bytes
  |
  v
[businessHandler]    inbound: Request → Response
  |
  v
TAIL
```

When `businessHandler` calls `ctx.writeAndFlush(response)`, outbound flows backward:

```mermaid
flowchart BT
    B["Business handler<br/>ctx.writeAndFlush(Response)"] --> E["ResponseEncoder<br/>MessageToByteEncoder"]
    E --> T["Transport"]
```

Inbound-only handlers like `frameDecoder`/`requestDecoder` are skipped as Netty searches for matching outbound handlers.

**Critical rule:** the encoder must sit **before the write-initiating context** in pipeline order (typically `addLast` encoder before business handler). Placing the encoder after the business handler causes `ctx.writeAndFlush` to skip the encoder.

### `ctx.writeAndFlush` vs. `channel.writeAndFlush`

- `ctx.writeAndFlush(msg)` starts outbound traversal **ahead of the current ChannelHandlerContext**.
- `ctx.channel().writeAndFlush(msg)` starts outbound traversal from **TAIL** of the pipeline.
- The same encoder may or may not be seen depending on which starting point is used.

When debugging unencoded messages, always identify exactly which handler triggered the write and which side of that context the encoder sits on.

## 10. Complete Netty 4.x Server Pipeline

The demo server receives length-prefixed UTF-8 requests. The inbound frame decoder strips the 4-byte header; `StringDecoder` converts payload to String; the business handler builds a `Response` DTO; `ResponseEncoder` emits wire responses with length prefix, version, opcode, request ID, and payload.

### 10.1. Child Pipeline Configuration

```java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

static final int MAX_BODY_BYTES = 8192;

static void installChildPipeline(ChannelPipeline p) {
    p.addLast("frameDecoder",
              new LengthFieldBasedFrameDecoder(
                  MAX_BODY_BYTES + 4,
                  0,
                  4,
                  0,
                  4))
     .addLast("requestDecoder",
              new StringDecoder(StandardCharsets.UTF_8))
     .addLast("responseEncoder", new ResponseEncoder())
     .addLast("business", new CommandHandler());
}
```

`ResponseEncoder` is added before `business` so outbound writes starting from the business handler's context find the encoder. Inbound flows through frame decoder, request decoder, and then business handler.

### 10.2. Business Handler

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class CommandHandler extends SimpleChannelInboundHandler<String> {
    private int nextRequestId;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        final Response response;

        if ("PING".equals(command)) {
            response = new Response(++nextRequestId, 0x02, "PONG");
        } else {
            response = new Response(
                ++nextRequestId, 0x7F, "ERR unknown command");
        }

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
```

`nextRequestId` is per-Channel state; since handlers are created per child, the example does not share counters across connections. A real protocol should copy request IDs from incoming requests instead of auto-incrementing if clients correlate requests/responses across reconnects or multiplexing.

### 10.3. Server Bootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;

public final class MessageEncoderServer {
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
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("MessageToByteEncoder server on TCP :9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

`Response`, `ResponseEncoder`, `CommandHandler`, and `installChildPipeline` from the sections above must reside in the same package or separate files with matching visibility. Each child Channel gets its own decoder and business handler instances.

## 11. Ownership: Who Releases Input and Output?

The `MessageToByteEncoder` base class manages the lifecycle of messages **accepted by the encoder** and the output buffer it allocates.

Typical ownership flow:

```text
Business handler creates Response DTO
       |
       v
ctx.writeAndFlush(response)
       |
       v
MessageToByteEncoder receives Response
       |
       +--> allocate ByteBuf out
       |
       +--> encode(response, out)
       |
       +--> release input if message is ReferenceCounted
       |
       v
ctx.write(out, originalPromise)
       |
       v
Outbound pipeline/transport owns output
```

### Accepted Input Messages

- If `Response` is an ordinary DTO, it is not reference-counted and needs no release.
- If the encoder accepts a `ReferenceCounted` message type, the base class releases the accepted message per `MessageToByteEncoder`'s contract.
- **Never manually release the input message inside `encode`** when the base class is responsible; that risks double release.
- If a message is not accepted by the encoder, the base class forwards it untouched; the encoder must not release it.

### Output ByteBuf

- `out` is allocated by Netty and owned by the base encoder during encoding.
- After encoding succeeds with bytes written, the base class transfers output ownership to the outbound pipeline.
- Never call `out.release()` after transfer.
- If `encode` throws an exception, the base class cleans up the untransferred output buffer.
- Never save `out` in a field or use it after `encode` returns.

**Never retain the output buffer across callbacks.** If deferral is needed, use a dedicated outbound queue with explicit ownership, though standard encoders need no state.

## 12. Why Should encode Only Write Into out?

Correct pattern:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      Response msg,
                      ByteBuf out) {
    out.writeInt(6);
    out.writeByte(1);
    out.writeByte(msg.opcode);
    out.writeInt(msg.requestId);
}
```

Incorrect pattern:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      Response msg,
                      ByteBuf out) {
    ByteBuf another = ctx.alloc().buffer();
    another.writeInt(msg.requestId);
    ctx.writeAndFlush(another); // WRONG: nested write inside encode.
}
```

The incorrect pattern allocates a second buffer, ignores the output buffer managed by the base class, and breaks promise correlation. If encoding fails after firing a nested write, the nested operation may proceed even though the original write failed.

Treat `encode` as a **short, synchronous serialization function with no I/O side effects**. It makes no service calls, awaits no futures, never flushes, and never mutates Channel state.

## 13. Encode Failures and ChannelPromise

`writeAndFlush(response)` returns a `ChannelFuture`. When encoding succeeds, the future represents the outbound operation continuing to the transport. When encoding throws (e.g., payload exceeds limit), Netty fails the write's promise.

```java
ChannelFuture future = ctx.writeAndFlush(response);
future.addListener(result -> {
    if (result.isSuccess()) {
        metrics.writeSucceeded();
    } else {
        metrics.writeFailed(result.cause());
    }
});
```

`metrics` is an application component. Listeners should be short and non-blocking because callbacks can execute on the EventLoop.

### Distinguishing Encoding Errors From Business Errors

| Scenario | Layer | Outcome |
| --- | --- | --- |
| User lacks permission for command | Business | Build valid error response and encode |
| Opcode unsupported by protocol | Protocol/business | Build protocol error per contract or close |
| Payload exceeds max bytes | Encoder/protocol | Encode fails, promise fails |
| Unrepresentable charset/serialization | Encoder | Promise fails, output cleaned up |
| Socket closed during write | Transport | Promise fails |
| Peer hasn't ACKed | Application protocol | Write future cannot know; needs dedicated ACK |

Never convert handled business errors into encode exceptions. An encoder is responsible solely for producing valid wire bytes from DTOs.

### Never Block Waiting on Futures Inside an Encoder

Do not call `sync()`, `await()`, `Future.get()`, or query a database inside `encode`. Encoding executes on the outbound path, typically on the EventLoop; blocking stalls every Channel sharing that EventLoop.

## 14. Build the Full Frame in One Encoder or Separate the Framing Encoder?

Both designs are valid, depending on codec boundaries.

### Option A — Single MessageToByteEncoder Produces Full Wire Frame

The example in section 6 writes directly:

```text
[length: 4][version: 1][opcode: 1][requestId: 4][payload: N]
```

Pros:

- One encoder owns the entire wire layout.
- One contiguous output ByteBuf.
- Easy to unit-test exact wire bytes.
- Zero risk of double length-prefixing from misplaced encoders.

Cons:

- Encoder is coupled to a specific framing format.
- If multiple message types share the same framing, length logic can be duplicated.

### Option B — Body Encoder + LengthFieldPrepender

```java
// BodyEncoder writes only the body, NO length prefix.
final class ResponseBodyEncoder
        extends MessageToByteEncoder<Response> {
    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response msg,
                          ByteBuf out) {
        byte[] payload = msg.payload.getBytes(StandardCharsets.UTF_8);
        out.writeByte(1);
        out.writeByte(msg.opcode);
        out.writeInt(msg.requestId);
        out.writeBytes(payload);
    }
}
```

Pipeline adds in order:

```java
p.addLast("lengthPrepender", new LengthFieldPrepender(4))
 .addLast("responseBodyEncoder", new ResponseBodyEncoder())
 .addLast("business", new CommandHandler());
```

Outbound from business runs backward: `ResponseBodyEncoder` creates the body ByteBuf, then `LengthFieldPrepender` prepends the prefix. This cleanly separates application serialization from framing.

**Never use both** the prefix-writing encoder from section 6 and `LengthFieldPrepender`, or wire frames will carry two length headers. Pick one design and verify wire bytes with tests.

### When to Separate Encoders?

Separate when:

- Multiple response types share one framing format;
- You want to swap delimiter/length prefix without changing the body codec;
- The protocol has multiple independent header layers;
- Body encoding and frame encoding need independent testing.

Keep a single encoder when the protocol is small, format is fixed, and emitting a single output buffer reduces complexity.

## 15. Unit Testing the Encoder Alone With EmbeddedChannel

`EmbeddedChannel` tests outbound handlers without opening TCP sockets. Asserting exact bytes is the best way to catch wrong byte order, lengths, and encoding.

### 15.1. Testing a PONG Response

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ResponseEncoderTest {
    @Test
    void encodesLengthVersionOpcodeIdAndPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ResponseEncoder());

        try {
            ch.writeOutbound(new Response(42, 0x02, "PONG"));

            ByteBuf wire = ch.readOutbound();
            try {
                assertNotNull(wire);
                assertEquals(10, wire.readInt()); // Body length
                assertEquals(1, wire.readUnsignedByte());
                assertEquals(0x02, wire.readUnsignedByte());
                assertEquals(42, wire.readInt());

                byte[] payload = new byte[4];
                wire.readBytes(payload);
                assertEquals("PONG",
                    new String(payload, StandardCharsets.UTF_8));
                assertEquals(0, wire.readableBytes());
            } finally {
                if (wire != null) {
                    wire.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test verifies body length 10, version, opcode, request ID, and payload in exact order. Because this encoder writes its own length prefix, the test reads **one** wire ByteBuf output.

### 15.2. Testing Unicode: Length Is UTF-8 Byte Count

```java
@Test
void lengthUsesUtf8ByteCountRatherThanStringLength() {
    EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());
    String payload = "xin chào 🌱";

    try {
        ch.writeOutbound(new Response(7, 0x02, payload));

        ByteBuf wire = ch.readOutbound();
        try {
            assertNotNull(wire);
            int bodyLength = wire.readInt();
            byte[] encoded = payload.getBytes(StandardCharsets.UTF_8);

            assertEquals(6 + encoded.length, bodyLength);
            wire.skipBytes(1 + 1 + 4); // version + opcode + requestId

            byte[] actual = new byte[wire.readableBytes()];
            wire.readBytes(actual);
            assertArrayEquals(encoded, actual);
        } finally {
            if (wire != null) wire.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

This method lives in a test class with the corresponding JUnit/Netty imports. It catches the common bug of using `payload.length()` instead of `payload.getBytes(UTF_8).length` for header sizing.

### 15.3. Testing Oversized Payload Fails the Write Promise

```java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ResponseEncoderFailureTest {
    @Test
    void oversizedPayloadFailsWritePromise() {
        EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());
        char[] chars = new char[8192];
        Arrays.fill(chars, 'x');
        String oversized = new String(chars);

        ChannelPromise promise = ch.newPromise();

        try {
            ch.writeAndFlush(
                new Response(9, 0x02, oversized), promise);
            ch.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertNotNull(promise.cause());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

With `MAX_BODY_BYTES=8192` and a 6-byte fixed header, max payload is 8186 bytes. An 8192-character ASCII payload exceeds the limit; the encoder must fail rather than emit an oversized frame. The failed promise represents the unencodable write; zero outbound buffers are emitted.

### 15.4. Testing Non-Matching Message Types Pass Through

```java
@Test
void nonResponseMessagePassesThrough() {
    EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());

    try {
        ch.writeOutbound("raw-message");
        Object outbound = ch.readOutbound();

        assertEquals("raw-message", outbound);
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

`MessageToByteEncoder<Response>` only encodes `Response`. Non-matching types continue untouched. Without a downstream encoder/transport supporting that type, a live write would fail; this test checks only the encoder's type-filtering semantics.

## 16. Testing the Full Pipeline With EmbeddedChannel

A pipeline test confirms business logic creates a DTO and the encoder serializes it into wire bytes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class MessageEncoderPipelineTest {
    @Test
    void pingRequestProducesEncodedPongFrame() {
        EmbeddedChannel ch = new EmbeddedChannel();
        installChildPipeline(ch.pipeline());

        try {
            ByteBuf request = Unpooled.buffer();
            request.writeInt(4);
            request.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            ch.writeInbound(request);

            ByteBuf wire = ch.readOutbound();
            try {
                assertNotNull(wire);
                assertEquals(10, wire.readInt());
                assertEquals(1, wire.readUnsignedByte());
                assertEquals(0x02, wire.readUnsignedByte());
                assertEquals(1, wire.readInt());

                byte[] payload = new byte[4];
                wire.readBytes(payload);
                assertEquals("PONG",
                    new String(payload, StandardCharsets.UTF_8));
                assertEquals(0, wire.readableBytes());
            } finally {
                if (wire != null) wire.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

In an actual test class, `installChildPipeline` must be accessible in the same package or through a test factory. The test must import the helper and the corresponding `ResponseEncoder`/`CommandHandler` classes.

### What Does `EmbeddedChannel` Prove?

- The encoder writes fields in the right order and byte order.
- Matching message types are encoded; non-matching types pass through.
- Promises fail when encoding is rejected.
- Business responses traverse the encoder at the right pipeline position.
- Output buffers retrieved by the test are released after inspection.

It **does not** prove the TCP kernel sent the bytes, the peer read them, TLS handshakes succeeded, partial socket writes work properly, or throughput under load holds. Real TCP/TLS integration tests are required for those properties.

## 17. MessageToByteEncoder and ByteBuf Ownership

This is the area most prone to leaks or double-releases when writing custom codecs.

### Input Messages

The base class only auto-releases a message when it is **accepted for encoding**. If the input is a normal DTO, releasing is a no-op since DTOs are not reference-counted. If the input is `ReferenceCounted`, do not release it again inside `encode` when the base class owns that lifecycle.

### Output Buffer

`out` is allocated by Netty and managed by the base encoder:

- Write bytes into `out`.
- Do not release `out` on the success path.
- Do not keep `out` in a field after the callback returns.
- Do not manually hand off `out` via a nested write.
- When the encoder throws, the base class cleans up the untransferred output buffer and fails the write.

### Ownership Table

| Scenario | Rule |
| --- | --- |
| Encoding non-reference-counted DTO | Base class handles message; no DTO release needed |
| Encoding `ReferenceCounted` input | Let base class manage release of accepted message |
| Non-matching input type | Forward input untouched; encoder does not release |
| Encode succeeds, `out` has bytes | Base class transfers output to outbound pipeline |
| Encode fails | Untransferred output buffer is cleaned up; promise fails |
| Test retrieves ByteBuf via `readOutbound()` | Test owns buffer and must release it |
| Encoder allocates auxiliary buffer | Encoder must clean up auxiliary buffer if untransferred; better to avoid extra allocations |

### Do Not Confuse With MessageToMessageEncoder

Both base classes have distinct ownership contracts. When switching to `MessageToMessageEncoder`, outputs go into `List<Object> out` and the base class manages those outputs per its API. Never copy manual rules from a custom `ChannelOutboundHandlerAdapter` into an encoder base class without reading its contract.

## 18. Handling Errors During Encode

Encode errors should occur **before the message is sent**, as soon as invalid wire bytes are detected:

- Payload exceeds limit;
- Opcode outside single-byte range;
- Required field is null;
- Unsupported version;
- Serialization encounters data unrepresentable in the protocol.

Example:

```java
if (payload.length > MAX_BODY_BYTES - FIXED_BODY_BYTES) {
    throw new EncoderException("Payload exceeds protocol limit");
}
```

Never silently truncate payloads, as the receiver may misparse or accept a message different from business intent.

### Encode Failure vs. Write Failure

- **Encode failure:** Could not produce valid wire message; transport may never have received an output buffer.
- **Write failure:** Encoding succeeded, yet the transport failed to complete the write.
- **Peer/application failure:** Peer may have received bytes yet rejected or errored on them; requires an ACK/response protocol to detect.

Do not collapse all three into a single exception if metrics or retry policies differ.

### Should You Close the Channel on Encode Failure?

It depends on the cause and protocol. An oversized payload caused by a server bug may be an internal error to log/alert; an invalid response triggered by client data may warrant closing the child Channel. Never close the whole ServerChannel unnecessarily. A write future listener can apply the right policy, classifying exceptions rather than closing every connection whenever one response fails.

## 19. `MessageToByteEncoder` With a Separate Framing Encoder

When reusing a body encoder, you can have `MessageToByteEncoder<Response>` serialize only the body, with `LengthFieldPrepender` placed ahead of it in the pipeline.

```java
final class ResponseBodyEncoder
        extends MessageToByteEncoder<Response> {
    ResponseBodyEncoder() {
        super(Response.class);
    }

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response msg,
                          ByteBuf out) {
        byte[] payload = msg.payload.getBytes(StandardCharsets.UTF_8);
        out.writeByte(1);
        out.writeByte(msg.opcode);
        out.writeInt(msg.requestId);
        out.writeBytes(payload);
    }
}
```

Configuration:

```java
pipeline.addLast("lengthPrepender", new LengthFieldPrepender(4))
        .addLast("responseBodyEncoder", new ResponseBodyEncoder())
        .addLast("business", new CommandHandler());
```

Outbound from business:

1. `ResponseBodyEncoder` receives Response and creates the body ByteBuf.
2. `LengthFieldPrepender` receives the body ByteBuf and prepends the prefix.
3. Transport receives frame bytes.

If `ResponseBodyEncoder` also writes a length, `LengthFieldPrepender` will prepend a second length. Decide clearly **which layer owns framing** and test the wire format.

## 20. Performance, Allocators, and ByteBuf Allocation

`MessageToByteEncoder` receives `out` from Netty's allocator. There is no need to allocate a second buffer and copy into it. Still, serialization can create auxiliary allocations, such as `String.getBytes(UTF_8)` allocating a new `byte[]`.

### Direct vs. Heap Buffers

The base class provides constructors accepting `preferDirect` so Netty can pick an appropriate allocator. For example:

```java
super(Response.class);        // Uses the base class default choice.
super(Response.class, false); // Prefers heap buffers.
```

Choose buffer types based on downstream path, transport, and profiling; never assume direct is always faster or heap is always simpler to optimize. TLS, compression, native transports, and external libraries can still copy buffers.

### Reducing Payload Allocations When Needed

For large payloads, consider serializing directly from the data source into `out` instead of creating an intermediate byte array. However, ensure the source API is non-blocking and holds no mutable state outside ownership. For `String`, a UTF-8 byte array is clear and easy to verify; optimize with `CharsetEncoder` or scratch buffers only after measuring.

### ByteBuf Capacity

Never preallocate huge capacities just to avoid resizing for a rare response. Cap sizes, write exact bytes, and let the allocator manage sizing. If overriding `allocateBuffer`, ensure max capacity and ownership stay intact; most encoders can use the default.

## 21. EventLoop, TLS, UDP, and Backpressure

### Never Block Inside encode

`encode` normally runs on the Channel's EventLoop. It must be short, synchronous serialization:

- No database queries;
- No blocking HTTP calls;
- No waiting on `Future.get()` or `sync()`;
- No `Thread.sleep()`;
- No unbounded CPU-heavy compression/encryption on huge payloads.

If heavy work is needed, run it upfront on a bounded service/worker pool and hand a ready DTO back to the Channel's executor for writing. Never pass a `ByteBuf` across threads without explicit ownership.

### TLS

With `SslHandler`, outbound typically flows:

```text
Business Response
    → MessageToByteEncoder
    → Framing (if separate)
    → SslHandler encrypts
    → TCP transport
```

`SslHandler` must be placed so application bytes pass through TLS before hitting the socket. TLS record format differs from application framing; the encoder still produces the **application-layer** wire format. Write future success does not prove the peer decrypted or processed the response.

### UDP

With `DatagramChannel`, outbound messages are typically `DatagramPacket`s containing a payload ByteBuf and destination address. `MessageToByteEncoder` can serialize a DTO into a payload ByteBuf, and a subsequent handler can wrap that payload into a `DatagramPacket` for the session's target address. Do not blindly apply TCP length-prefixing when each datagram already has transport boundaries.

### Backpressure

An encoder can produce bytes faster than the peer reads them, causing outbound buffers and pending write futures to pile up. You need:

- Response size limits;
- Limits on in-flight requests and pending bytes;
- Monitoring `Channel.isWritable()`;
- `WRITE_BUFFER_WATER_MARK` and `channelWritabilityChanged` to throttle producers;
- Handling write future failures;
- Never holding ByteBufs in unbounded queues;
- Clear deadlines and drop/reject policies.

An encoder should only encode **accepted messages**; it is not the sole place to solve system-wide overload.

## 22. Common Pitfalls and Diagnosis

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Business writes Response yet client gets no bytes | Encoder sits after write-initiating context | Place encoder before business in pipeline |
| Client reads wrong length | Used String.length instead of byte count, or wrong byte order | Encode payload first, compute byte length, align endianness |
| Frame has two length prefixes | Encoder wrote length and LengthFieldPrepender is also present | Let only one layer own the prefix |
| `EncoderException` | Payload exceeds limit or serialization error | Validate DTO, log error type, do not truncate |
| Promise never completes | Custom handler swallowed write or broke promise | Preserve pipeline forwarding and promises |
| `IllegalReferenceCountException` | Wrong owner released input/output | Follow MessageToByteEncoder contract |
| Direct memory grows | Output not transferred/released properly or held in queues too long | Audit ownership, pending writes, leak detection |
| Encoder does not run | Message does not match type `I` | Check runtime type and pipeline order |
| Outbound message type unsupported | No encoder registered for that message type | Add matching codec or send supported types only |
| Response truncated with Unicode | Computed length by characters | Compute length after UTF-8 encoding |
| Latency spikes on large responses | Heavy encoding/copying CPU on EventLoop | Cap sizes, profile, offload heavy work |
| EmbeddedChannel test passes, real TCP fails | Untested transport/TLS/backpressure | Add real-socket integration tests |

### Debugging Checklist

1. Identify the exact object written by business logic.
2. Check whether the encoder accepts that object's runtime type.
3. Trace the outbound chain from the write-initiating context toward HEAD.
4. Inspect every field and byte order inside `encode`.
5. Compare written length against actual byte count.
6. Check encode failures and `ChannelPromise.cause()`.
7. Check whether another framing encoder is adding a second header.
8. Verify input/output ownership and buffers pulled out in tests.
9. Check `isWritable`, pending bytes, and slow consumers.
10. Run TCP/TLS integration tests after codec unit tests pass.

Never log sensitive payloads just to debug an encoder. Use bounded hex dumps and sampling in controlled environments.

## 23. Practice Exercises

### Exercise A — Build ResponseEncoder Yourself

Create DTO `Response(requestId, opcode, payload)` and an encoder writing:

```text
[length: 4 BE][version: 1][opcode: 1][requestId: 4 BE][UTF-8 payload]
```

Write tests for PONG, empty payload, Unicode payload, negative/positive request IDs per protocol rules, and oversized payloads.

### Exercise B — Reverse Pipeline Order

Place `ResponseEncoder` after `CommandHandler`. Observe whether outbound gets encoded. Trace the path from the business context toward HEAD, then move the encoder to the proper position and re-run the test.

### Exercise C — Separate Framing From Body Encoder

Write `ResponseBodyEncoder` producing only the body, paired with `LengthFieldPrepender(4)`. Compare wire bytes against the integrated encoder from section 6. Confirm there are no double length prefixes.

### Exercise D — Test Non-Matching Message Type

Send a `String` through `ResponseEncoder`. Verify the encoder skips it and forwards it down the pipeline. Add an appropriate handler if testing live transport transmission for that type.

### Exercise E — Encode Failure and Promise

Send an oversized payload with an explicit `ChannelPromise`. Verify the promise fails with a cause and zero outbound buffers are emitted. Ensure the business handler never marks success manually.

### Exercise F — Test Allocator Choice

Compare `preferDirect=true` and `preferDirect=false` for 64 B, 1 KiB, and 64 KiB payloads. Measure throughput, allocations, p95/p99, and direct memory. Never choose settings from a single run.

### Exercise G — TLS and Slow Consumer

Place `SslHandler` after the encoder and send large responses to a slow-reading client. Track `isWritable`, pending writes, and promise completions. Add response limits and producer throttling; verify Channel closure on write failure.

### Self-Check Questions

1. What input and output types does `MessageToByteEncoder<I>` take and produce?
2. Why does `encode` receive a pre-allocated `ByteBuf out`?
3. When a message does not match type `I`, what does the base encoder do?
4. Who manages releasing an accepted input message?
5. Who manages the output ByteBuf once encoding succeeds?
6. Why must you never call `ctx.write` inside `encode`?
7. How does `String.length()` differ from UTF-8 byte count?
8. Where must an encoder sit relative to the handler calling `ctx.writeAndFlush`?
9. When is a separate `LengthFieldPrepender` useful?
10. Why must you not write a prefix inside MessageToByteEncoder while also using LengthFieldPrepender?
11. How do encode failures affect `ChannelPromise`?
12. Does write future success prove the peer processed the message?
13. How do `MessageToByteEncoder` and `MessageToMessageEncoder` differ?
14. Why must tests release ByteBufs retrieved from `readOutbound`?
15. Does TLS replace application-layer framing?
16. When outbound buffers fill up, what backpressure mechanisms should the encoder coordinate with?
17. Why must you never block the EventLoop inside `encode`?
18. When should you benchmark direct/heap buffers and allocation strategies?

## 24. Takeaways

**`MessageToByteEncoder<I>` accepts a typed outbound message and writes wire bytes into a Netty-allocated `ByteBuf out`.** Validate data before writing, compute lengths using **encoded byte counts**, write fields in the agreed byte order, and let the base class forward the output down the pipeline with the write promise. The base class manages accepted inputs and output buffers; the encoder never manually releases, writes, or flushes inside `encode`. Place the encoder **before the write-initiating context** because outbound flows backward toward HEAD; if separating framing, let only one layer prepend the length prefix. Test wire bytes, Unicode, type filtering, errors, and ownership with `EmbeddedChannel`, then verify TCP/TLS, backpressure, and slow consumers with integration tests.
