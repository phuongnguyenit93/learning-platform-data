# Placement of Codecs, Protocol Handlers, and Business Handlers

In Netty, `ChannelPipeline` is not merely a list of handlers that “run sequentially.” It is a **bidirectional** event highway: **inbound** events normally travel from the head to the tail of the pipeline, whereas **outbound** events normally travel in the opposite direction. Therefore, the placement of **frame decoders**, **message decoders**, **protocol handlers**, **business handlers**, and **encoders** determines the data type each handler sees, how responses are encoded, and where errors are detected.

This lesson belongs to the **Pipeline** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module focuses on building asynchronous network clients/servers with Netty; understanding `EventLoop`, `Channel`, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop. In this lesson, we focus on the question: **Where should each handler be placed so that each layer processes only its own responsibility?**

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **frame decoder**, **message decoder**, **protocol handler**, **business handler**, **response encoder**, and **frame encoder**.
2. Trace the inbound/outbound paths on a `ChannelPipeline`, including cases where a handler does not participate in one event direction.
3. Explain why `ctx.writeAndFlush(msg)` and `channel.writeAndFlush(msg)` may traverse different outbound handlers.
4. Arrange the correct pipeline order for a TCP protocol with a **4-byte length prefix** and UTF-8 payload.
5. Design a protocol handler that only validates/assembles commands, while the business handler executes business logic.
6. Add TLS, error checking, frame-limit controls, and memory management without mixing responsibilities.
7. Write `EmbeddedChannel` tests verifying split/coalesced frames, encoded replies, and that each handler sees the expected message type.

**Prerequisites:** Java, TCP streams, `ByteBuf`, `ChannelInitializer`, `ChannelInboundHandler`, `ChannelOutboundHandler`, and `EventLoop`. This lesson demonstrates using Netty 4.x APIs.

## 2. First: Distinguish the Data Layers

Imagine a server receives a command:

~~~text
PING
~~~

This is only the **business content**. On the TCP wire, our example protocol specifies:

~~~text
[4-byte unsigned payload length, big-endian][UTF-8 payload]

PING = 4 bytes payload
00 00 00 04 | 50 49 4E 47
   length   |  P  I  N  G
~~~

To turn bytes into action, the pipeline must pass through these layers:

| Layer | Input | Output | Question to answer |
| --- | --- | --- | --- |
| **Transport** | TCP data from socket | `ByteBuf` read during an I/O batch | Which bytes have arrived? |
| **Framing decoder** | Byte stream without request boundaries | `ByteBuf` containing **one complete frame/payload** | Have enough bytes arrived per the frame format? |
| **Message decoder** | Frame bytes | `String` or syntax data object | What value do those bytes represent? |
| **Protocol handler** | Decoded message | Valid protocol command/request | Is this a supported command? Must a protocol error be returned? |
| **Business handler** | Structured request | Business result, e.g., `Reply` | How should this request be executed? |
| **Response encoder** | `Reply` | Outgoing message string/object | How is the result represented in the protocol? |
| **Message encoder** | Formatted string or value | UTF-8 `ByteBuf` | Which bytes represent this value? |
| **Frame encoder** | Payload bytes | `ByteBuf` with prefix/frame formatting | How will the receiver recognize message boundaries? |

**Naming note:** Netty provides built-in classes such as `LengthFieldBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `LengthFieldPrepender`. “Protocol handler” or “business handler” are usually **architectural roles** implemented by your project, not mandatory Netty class names.

### 2.1. Why Must TCP Always Consider Framing?

TCP only delivers an **ordered stream of bytes**, without preserving application `write()` boundaries. One frame may arrive across multiple raw `channelRead` calls; a single read may also contain multiple frames.

~~~text
Server needs 8 bytes: 00 00 00 04 50 49 4E 47

Case A: read #1 = 00 00
        read #2 = 00 04 50
        read #3 = 49 4E 47

Case B: read #1 = 00 00 00 04 50 49 4E 47

Case C: read #1 = [entire PING frame][entire next frame]
~~~

If a business handler receives raw `ByteBuf`s and immediately converts each to a `String`, requests can be truncated or glued together. **The frame decoder must stand before business message decoding** and take responsibility for waiting until enough bytes arrive.

## 3. Which Directions Do Inbound and Outbound Follow?

A simple pipeline has the registration order:

~~~text
HEAD
  |
  +-- frameDecoder          (inbound)
  +-- textDecoder           (inbound)
  +-- frameEncoder          (outbound)
  +-- textEncoder           (outbound)
  +-- replyEncoder          (outbound)
  +-- protocol              (inbound)
  +-- business              (inbound)
  +-- errorBoundary         (inbound exception)
  |
TAIL
~~~

### 3.1. Receive Path: From HEAD to TAIL

~~~mermaid
flowchart LR
    Socket["TCP Socket"] --> Head["HEAD"]
    Head --> Frame["LengthFieldBasedFrameDecoder<br/>ByteBuf → frame ByteBuf"]
    Frame --> Text["StringDecoder<br/>frame ByteBuf → String"]
    Text --> Protocol["ProtocolHandler<br/>String → Request"]
    Protocol --> Business["BusinessHandler<br/>Request → Reply"]
~~~

Inbound passes only through handlers suited for **inbound events**. `LengthFieldPrepender`, `StringEncoder`, and `ReplyEncoder` are outbound handlers, so they do not handle `channelRead` events even though they sit in the middle of the list.

### 3.2. Send Path: From the Write Origin Toward HEAD

~~~mermaid
flowchart RL
    Business["BusinessHandler<br/>ctx.writeAndFlush(Reply)"] --> ReplyEnc["ReplyEncoder<br/>Reply → String"]
    ReplyEnc --> TextEnc["StringEncoder<br/>String → ByteBuf"]
    TextEnc --> Prefix["LengthFieldPrepender<br/>ByteBuf → prefixed ByteBuf"]
    Prefix --> Head["HEAD / transport write"]
    Head --> Client["TCP client"]
~~~

**Common pitfall:** The registration order `frameEncoder → textEncoder → replyEncoder` exists specifically so that when **traversing backward**, data passes through `replyEncoder → textEncoder → frameEncoder`. If you place `LengthFieldPrepender` after `StringEncoder` and call `ctx.writeAndFlush` from the end, you risk running the prepender **before** the String is converted to a ByteBuf, causing a type mismatch or skipped encoder depending on layout.

Ordering is not simply “decode first, encode last.” It must be designed based on **event direction** and the **input/output types of each step**.

### 3.3. How Does ctx.writeAndFlush Differ from Channel.writeAndFlush?

- `ctx.writeAndFlush(msg)`: outbound event starts **from the current handler's `ChannelHandlerContext`** and searches for matching outbound handlers toward **HEAD**. Outbound handlers located **after** that context toward TAIL may not receive this message.
- `ctx.channel().writeAndFlush(msg)` (or `channel.writeAndFlush(msg)`): starts outbound from the **TAIL** of the pipeline and travels toward HEAD, so it can traverse more outbound handlers.
- `ctx.fireChannelRead(msg)`: fires an inbound event **after** the current context toward TAIL; does not send backward toward HEAD.
- `ctx.pipeline().fireChannelRead(msg)`: fires inbound starting down the pipeline from HEAD. This is not an arbitrary replacement for `ctx.fireChannelRead` in intermediate handlers.

For example, suppose an `AuditOutboundHandler` encoder is placed **after the business handler**: writes from business's `ctx` bypass the audit handler, while writes via `channel` from TAIL pass through it. Therefore, if outbound logging, rate limiting, or encryption is mandatory, verify that **all write call sites** pass through that critical handler.

## 4. Handler Categories and Responsibility Boundaries

An easily testable pipeline should have a clear **data contract** per layer:

| Role | Expected responsibility | What it should not become |
| --- | --- | --- |
| **Frame decoder** | Split frames and enforce max length | Query databases, authenticate accounts |
| **Message decoder** | Parse basic format/charset/schema | Execute business transactions |
| **Protocol handler** | Version, command, request ID, invalid commands, session rules, protocol-level auth when appropriate | Class holding all product business logic |
| **Business handler** | Process valid requests, call services, build replies, coordinate timeouts/application ACKs | Class splitting TCP bytes or decrypting TLS |
| **Response/message encoder** | Convert results into wire format understood by peer | Perform DB operations or mutate state unrelated to serialization |
| **Frame encoder** | Create delimiter/length prefix | Attach arbitrary business meaning |
| **Error boundary** | Observe errors, close Channel/reply per policy, clean up | Swallow every error and continue with corrupted state |

This separation lets you swap protocols while keeping business logic, reuse codecs in tests, and easily isolate error sources. For example, switching wire format from text lines to protobuf typically affects decoders/encoders and part of protocol mapping without rewriting entire business services.

### 4.1. What Should the Protocol Handler Do?

Suppose a protocol supports only two commands:

- `PING` → must reply `PONG`.
- `ECHO hello` → must reply `OK:hello`.

The protocol handler verifies whether the string belongs to the allowed command set, extracts the payload, and creates a `Request` object. If it encounters `DELETE EVERYTHING`, it emits an error `ERR unsupported-command` instead of passing an ambiguous `String` down to the business handler.

However, **valid format does not mean authorized**: if the system requires identity, roles, quotas, or security policies, place those checks in an appropriate protocol/security handler before letting requests reach business. Do not treat a `String` decoded by `StringDecoder` as a “trusted request.”

### 4.2. What Should the Business Handler Receive?

The business handler should receive a **structured request** and return a **structured reply**, without needing to know about the 4-byte prefix or UTF-8 encoding. It may know about request IDs, session state, authentication context, and service calls, but it should not scan for newlines in TCP bytes.

When business work involves blocking JDBC/HTTP or heavy CPU computation, **do not run it long directly on the `EventLoop`**. One worker EventLoop may serve many Channels; long callbacks make other Channels wait. Use genuinely asynchronous APIs or an executor with bounded queue and concurrency, along with policies for timeouts, cancellation, response ordering, and data ownership.

## 5. Complete Example: TCP Server with Clear Protocol and Business Boundaries

We use the protocol `[4-byte length][UTF-8 command]`. Each frame is at most 4,096 bytes **including** the prefix. The server reads `PING` or `ECHO <text>` and replies using the same length-prefixed structure.

### 5.1. Chosen Pipeline Diagram

~~~text
TCP inbound:
  transport -> (TLS if enabled) -> LengthFieldBasedFrameDecoder
            -> StringDecoder -> ProtocolHandler -> BusinessHandler

TCP outbound from BusinessHandler:
  ReplyEncoder -> StringEncoder -> LengthFieldPrepender
               -> (TLS if enabled) -> transport

Order of addLast(...) on the pipeline:
  frameDecoder, textDecoder, lengthPrepender, textEncoder,
  replyEncoder, protocol, business, errorBoundary
~~~

In this layout, `ProtocolHandler` only receives `String` and emits `Request`; `BusinessHandler` only receives `Request` and writes `Reply`. `ReplyEncoder` creates protocol Strings; `StringEncoder` produces UTF-8 ByteBufs; `LengthFieldPrepender` prepends the prefix before writing.

### 5.2. Server Java Code

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandProtocolServer {
    private static final int MAX_FRAME_LENGTH = 4096;

    // Objects independent of TCP/UTF-8 encoding details.
    static final class Request {
        final String command;
        final String argument;

        Request(String command, String argument) {
            this.command = command;
            this.argument = argument;
        }
    }

    static final class Reply {
        final String text;

        Reply(String text) {
            this.text = text;
        }
    }

    // Inbound: String -> Request (or produces Reply for protocol errors).
    static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String text) {
            if ("PING".equals(text)) {
                ctx.fireChannelRead(new Request("PING", ""));
            } else if (text.startsWith("ECHO ")) {
                ctx.fireChannelRead(
                    new Request("ECHO", text.substring(5)));
            } else {
                ctx.writeAndFlush(new Reply("ERR unsupported-command"))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }
    }

    // Inbound: Request -> Reply. Does not need to know about length prefix.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Request> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Request request) {
            String result;
            switch (request.command) {
                case "PING":
                    result = "PONG";
                    break;
                case "ECHO":
                    result = "OK:" + request.argument;
                    break;
                default:
                    result = "ERR internal-routing";
            }

            ctx.writeAndFlush(new Reply(result))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    // Outbound: Reply -> String. Netty forwards String to preceding encoder.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {
        @Override
        protected void encode(
                ChannelHandlerContext ctx,
                Reply reply,
                List<Object> out) {
            out.add(reply.text);
        }
    }

    // End of the inbound exception path.
    static final class ErrorBoundary extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo: production must log/classify in a controlled way,
            // with dedicated policies for TooLongFrameException, timeouts, etc.
            cause.printStackTrace();
            ctx.close();
        }
    }

    // Shared configuration helper for both server and unit tests.
    static void installPlaintextPipeline(Channel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        pipeline.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                    MAX_FRAME_LENGTH, 0, 4, 0, 4))
            .addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8))

            // addLast order for outbound is REVERSE of processing order.
            .addLast("lengthPrepender",
                new LengthFieldPrepender(4))
            .addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("replyEncoder", new ReplyEncoder())

            .addLast("protocol", new ProtocolHandler())
            .addLast("business", new BusinessHandler())
            .addLast("errorBoundary", new ErrorBoundary());
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPlaintextPipeline(ch);
                    }
                });

            // Block main thread to wait for bind; do not block I/O callbacks.
            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Command TCP server at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Meaning of the classes and positions:**

1. `LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)` reads 4 length bytes starting at offset 0; the length value is the payload byte count; `lengthAdjustment=0` and `initialBytesToStrip=4` strip the prefix from the emitted frame. The **4096 limit applies to the whole frame**, i.e., prefix plus payload.
2. `StringDecoder` converts the payload ByteBuf into a UTF-8 String. This is a syntax/charset decoding step; it **does not prove the request is valid or that the sender is authorized**.
3. `ProtocolHandler` receives String and routes valid commands as `Request` via `ctx.fireChannelRead(...)`. Unsupported commands generate an error `Reply` via the outbound path without letting business handle them.
4. `BusinessHandler` receives `Request` (a plain Java object) and writes `Reply`. It does not have to track prefix offsets or manage `readerIndex`.
5. When `BusinessHandler` calls `ctx.writeAndFlush(new Reply(...))`, outbound goes backward: `ReplyEncoder` → `StringEncoder` → `LengthFieldPrepender` → socket.
6. `ErrorBoundary` is placed after business to handle exceptions forwarded along the inbound path; because it is inbound-only, it does not alter business's outbound path.
7. `ServerBootstrap.childHandler(...)` ensures each accepted TCP Channel gets its own pipeline. Stateful decoders/handlers are instantiated with `new` per Channel, avoiding unsafe sharing.

### 5.3. Why Can't This Code Be Tested Directly with netcat?

The `PING` command of this protocol is **not just four characters typed in a terminal**. On the wire there must be a prefix:

~~~text
00 00 00 04  50 49 4E 47    --> request PING
00 00 00 04  50 4F 4E 47    <-- reply PONG
~~~

A normal `nc` session typing `PING` and pressing Enter sends text bytes plus a newline, **without adding a 4-byte prefix**, so the server will not receive a valid frame. Use a Netty client with `LengthFieldPrepender` or the `EmbeddedChannel` tests in Section 9.

**Implementation note:** `StringDecoder` generally converts byte sequences using the supplied charset; if the protocol requires **strictly rejecting invalid UTF-8**, add an explicit decoding/validation step with a clear policy instead of assuming receiving a String means the original bytes were valid.

## 6. How Should a Netty Client Place Codecs in Reverse?

A client speaking the same protocol can use `Bootstrap` and `NioSocketChannel`. Because outbound is fired via `channel.writeAndFlush("PING")` from TAIL, a minimal pipeline like the following suffices:

~~~java
// Inside Netty client's ChannelInitializer<SocketChannel>:
ch.pipeline()
    // Inbound responses: frame -> String.
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4))
    .addLast("textDecoder",
        new StringDecoder(StandardCharsets.UTF_8))

    // Outbound requests: String -> ByteBuf -> length-prefixed ByteBuf.
    .addLast("lengthPrepender", new LengthFieldPrepender(4))
    .addLast("textEncoder",
        new StringEncoder(StandardCharsets.UTF_8))

    .addLast("replies", new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String reply) {
            System.out.println("Received reply: " + reply);
        }
    });
~~~

After connecting successfully, the client can call `channel.writeAndFlush("PING")` or `channel.writeAndFlush("ECHO hello")`. No `ReplyEncoder` is needed on the client because the client sends `String` directly; nor is a server-side `ProtocolHandler` needed if the client only reads response Strings.

When integrating into a real application, add `EventLoopGroup` initialization/shutdown, `connect()` future listeners, timeouts, exception handling, and cleanup. `System.out` inside a handler is for illustration only; frequent synchronous logging can block the EventLoop.

## 7. Typical Placement Mistakes: Reading by Data Type

Suppose we scramble the order:

~~~text
Mistake #1:
  textDecoder -> frameDecoder -> business

Mistake #2:
  lengthPrepender -> replyEncoder -> textEncoder -> business

Mistake #3:
  frameDecoder -> textDecoder -> business -> replyEncoder
                               ctx.writeAndFlush(Reply)
~~~

### 7.1. Mistake #1: Message Decoder Before Frame Decoder

`StringDecoder` can convert each raw `ByteBuf` into a String before framing. When TCP splits a frame into multiple parts, the decoder breaks expected boundaries, preventing downstream steps from seeing the designed `[length][payload]` layout. For length-prefixed protocols, **the frame decoder must see raw bytes first**.

### 7.2. Mistake #2: Encoders Traversing Backward in the Wrong Type Order

If outbound starts at business and moves toward HEAD, the chain `lengthPrepender → replyEncoder → textEncoder` (in `addLast` order) is traversed backward as:

~~~text
Business -> textEncoder -> replyEncoder -> lengthPrepender
              ^              ^
       sees Reply, but   has not yet turned
       expects String    Reply into String
~~~

`StringEncoder` is not an encoder for `Reply`, so it does not handle `Reply`. `ReplyEncoder` emits a String after `StringEncoder`'s position has already been passed; the data will not be properly converted into a ByteBuf. The result can be an exception, malformed outbound data, or a failed write. Solution: **place encoders so outbound traverses them in the proper type-conversion sequence**.

### 7.3. Mistake #3: ctx.write Skips an Encoder on the TAIL Side

When `ReplyEncoder` sits after the business handler, business's `ctx.writeAndFlush(reply)` **starts from business's context** and moves backward toward HEAD, so it can miss ReplyEncoder. Instead of blindly switching to `channel.writeAndFlush` as a quick fix without understanding the impact on other handlers, **place mandatory encoders before the write call site**.

### 7.4. Quick Data-Type Check Table

| Handler | Valid input | If it receives the wrong type |
| --- | --- | --- |
| `LengthFieldBasedFrameDecoder` | `ByteBuf` with length header and payload | Cannot use String as frame bytes |
| `StringDecoder` | `ByteBuf` containing bytes to decode | Does not handle `Request` objects |
| Example's `ProtocolHandler` | Decoded `String` | Does not accept raw bytes; framing was not solved |
| Example's `BusinessHandler` | `Request` | Does not parse String or ByteBuf |
| `ReplyEncoder` | `Reply` | Not responsible for turning String into bytes |
| `StringEncoder` | `CharSequence/String` | Does not encode arbitrary Reply objects |
| `LengthFieldPrepender` | Payload `ByteBuf` | Does not interpret business requests |

**When debugging outbound:** log the message type *before and after* an outbound handler along with the handler's position in the pipeline. Avoid logging sensitive content, and do not perform heavy synchronous logging on the EventLoop.

## 8. Where Should TLS and Security Handling Be Placed?

For TCP over TLS, the pipeline typically places `SslHandler` **near HEAD**, so socket data is decrypted before application decoders run, and outbound goes through TLS encryption last before hitting the socket:

~~~text
               inbound:
socket -> SslHandler -> frameDecoder -> textDecoder
                     -> protocol/auth -> business

               outbound:
business -> replyEncoder -> textEncoder -> lengthPrepender
         -> SslHandler -> socket
~~~

Inside `ChannelInitializer`, before calling `installPlaintextPipeline(ch)`, you can install:

~~~java
// sslContext is a server SslContext configured with appropriate cert/key.
ch.pipeline().addLast("tls", sslContext.newHandler(ch.alloc()));
installPlaintextPipeline(ch);
~~~

Things to watch:

- TCP `channelActive()` **does not mean the TLS handshake is complete**. Monitor `SslHandler.handshakeFuture()` or the corresponding handshake event, and apply timeouts.
- `SslHandler` decrypts ciphertext; the subsequent frame decoder reads a **plaintext byte stream**. Do not put an application frame decoder before `SslHandler` if the protocol is designed over plaintext.
- TLS authenticates and protects the transport channel as configured; it **does not replace** business authorization and validation.
- Do not directly reuse stream TLS `SslHandler` as a DTLS implementation for UDP; UDP requires dedicated datagram security.
- Certificates, trust anchors, TLS versions, and verification policies must be configured for the real environment; do not arbitrarily disable peer verification.

## 9. Testing the Pipeline Without Sockets Using EmbeddedChannel

`EmbeddedChannel` lets you assemble the same pipeline as the server, feed inbound `ByteBuf`s through decoders, and inspect outbound data. This is a fast way to verify **handler placement, type correctness, split/coalesced framing, and encoded results**.

The JUnit 5 example below uses `CommandProtocolServer.installPlaintextPipeline(...)` in the same package as the server in Section 5. Each test creates a fresh pipeline so decoders have isolated byte-accumulation state.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CommandPipelineTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                CommandProtocolServer.installPlaintextPipeline(ch);
            }
        });
    }

    private static ByteBuf wire(String payload) {
        byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
        return Unpooled.buffer(4 + bytes.length)
            .writeInt(bytes.length)   // 4-byte big-endian length
            .writeBytes(bytes);
    }

    private static String readFramedReply(EmbeddedChannel ch) {
        ByteBuf buf = ch.readOutbound();
        assertNotNull(buf);
        try {
            int length = buf.readInt();
            assertEquals(length, buf.readableBytes());
            return buf.toString(StandardCharsets.UTF_8);
        } finally {
            buf.release();             // Test receives outbound ownership.
        }
    }

    @Test
    void partialFrameWaitsUntilAllBytesArrive() {
        EmbeddedChannel ch = newChannel();
        try {
            // Prefix = 4; split across two writes into inbound pipeline.
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{
                    0, 4, 'P', 'I', 'N', 'G'
                })));
            assertEquals("PONG", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneReadYieldTwoBusinessResponses() {
        EmbeddedChannel ch = newChannel();
        try {
            ByteBuf combined = Unpooled.wrappedBuffer(
                wire("PING"), wire("ECHO hi"));
            assertFalse(ch.writeInbound(combined));

            assertEquals("PONG", readFramedReply(ch));
            assertEquals("OK:hi", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedCommandIsStoppedAtProtocolLayer() {
        EmbeddedChannel ch = newChannel();
        try {
            assertFalse(ch.writeInbound(wire("UNKNOWN")));
            assertEquals(
                "ERR unsupported-command", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Why are these assertions meaningful?**

- `writeInbound(...)` returns `false` because no message remains in the **EmbeddedChannel's inbound queue**: the business/protocol handler consumed the message or the decoder is still accumulating a frame. That **does not mean no outbound was produced**.
- The first batch only has 2 bytes of the length prefix, insufficient for the header. The decoder must keep waiting and **not emit a Request**.
- The next batch completes the 4-byte header and `PING`; the protocol handler emits Request, business produces Reply, and encoders turn it into `[length=4][PONG]`.
- The two-coalesced-frames test confirms one inbound `ByteBuf` can produce **two responses**.
- The unsupported-command test confirms blocking happens at the **protocol layer**, not in the byte parser or business logic.
- `readFramedReply` must `release()` the outbound ByteBuf read by the test; `finishAndReleaseAll()` cleans up remaining messages in the Channel when finished.

**Testing distinction:** `EmbeddedChannel` verifies handler and pipeline logic, but does not by itself prove that a real TCP server can bind, how boss/worker threads schedule, TLS handshakes over a network, or how slow clients affect real sockets. Those parts require integration tests and measurements on an appropriate transport.

### 9.1. Experimenting by Swapping Encoder Order

Intentionally swap `replyEncoder` and `textEncoder` and run the test suite. Expectedly, outbound data will no longer follow the `Reply → String → ByteBuf → prefixed ByteBuf` conversion chain; tests will catch either missing structured ByteBufs or write failures. Then restore the correct order and keep the tests as regression guards.

This is how `EmbeddedChannel` is used **to prove** handler order matters, rather than merely arguing from diagrams.

## 10. Which Layers Does ByteBuf Ownership Cross?

When a pipeline has multiple handlers, message ownership must be clear at **every handoff**.

| Case | Rule |
| --- | --- |
| `ChannelInboundHandlerAdapter` only observes and forwards `ByteBuf` | Call `ctx.fireChannelRead(msg)`; do not release the transferred ownership |
| Handler receives `ByteBuf` and completely consumes it | `ReferenceCountUtil.release(msg)` on every completion path, including exceptions |
| `ByteToMessageDecoder` accumulates frames | Let the decoder manage cumulation and emit frames; do not grab internal buffers and release them yourself |
| `SimpleChannelInboundHandler<ByteBuf>` | Automatically releases handled messages after `channelRead0` by default |
| Handler sends out the same auto-released `ByteBuf` | Usually call `msg.retain()` before transferring ownership to outbound write |
| `MessageToMessageDecoder/Encoder` | Has class-level auto-release for input messages; when emitting outputs, transfer ownership per contract |
| Handler passes `ByteBuf` to an async executor/task | Use bounded copy or retain/release with explicit responsibility and timing |
| Output is `String`/`Request`/`Reply` POJO | Not reference-counted simply by passing through the pipeline; still manage lifetime and queues properly |

In the `CommandProtocolServer` example, `LengthFieldBasedFrameDecoder` and `StringDecoder` handle the ByteBuf management per Netty's supporting classes, while `ProtocolHandler`/`BusinessHandler` work purely with Java objects. This greatly reduces the risk of business code accessing a released buffer.

**A typical bug:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // WRONG: already handed over msg, yet still releasing it!
    ReferenceCountUtil.release(msg);
}
~~~

The downstream receiver may use an already released object. If you want to both audit and forward, read only needed info **inside the callback** or create a copy with explicit ownership, rather than holding the buffer directly without retaining.

## 11. Error Handling in Protocol and Business Handlers

Errors arising at different layers should receive appropriate responses:

| Error source | Example | Policy typically considered |
| --- | --- | --- |
| **Framing** | Invalid prefix, frame too long, truncated bytes on close | Frame limits, close connection or reply with error if protocol safely allows |
| **Message decode** | Invalid UTF-8/syntax data | Reject message, emit protocol error, or close connection |
| **Protocol** | Unsupported command, wrong version, missing request ID | Protocol error reply; do not pass request down to business |
| **Authentication/authorization** | Expired token, unauthorized, over quota | Return controlled error, rate-limit retries, do not leak data |
| **Business** | Downstream dependency timeout, object not found | Structured business error result and deadline |
| **Outbound encode** | Reply cannot be serialized, message type mismatch | Log error, fail future, close Channel if unrecoverable |
| **Transport** | Client closes socket, write fails | Release resources and cancel related work |

Errors from `LengthFieldBasedFrameDecoder` can leave the decoder out of sync with the stream if reading continues arbitrarily; do not turn every error into `"ERR"` and keep the connection alive forever. Conversely, an unsupported command inside a valid frame can return a structured protocol error without closing.

In the example, `ErrorBoundary` closes the Channel whenever an exception reaches it. This is a **minimal policy for the lesson**, not the only standard for every application. In production, classify errors, redact sensitive data in logs, record metrics, and inspect pending writes.

## 12. Backpressure and Not Blocking the EventLoop

Even a pipeline with correctly placed codecs can overload: many frames may be decoded and the business handler may generate responses faster than the client reads. An `EventLoop` usually serves **many Channels**; one blocking callback slows down other Channels.

### 12.1. Limits at Each Layer

- **Frame decoder:** max frame length 4096 in the example, protecting against oversized length prefixes.
- **Protocol handler:** limits on command count, session state, request IDs, and error command rate.
- **Business handler:** limits on in-flight requests, timeouts, queues, concurrency, and cancellation.
- **Outbound:** monitor `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark`, and application queue quotas.
- **TLS:** configure handshake timeouts, protocol versions, certificates, and security-layer limits.
- **EventLoop:** avoid `Thread.sleep()`, `Future.get()`, synchronous JDBC/HTTP, blocking logging, or heavy CPU loops inside callbacks.

**Warning:** `Channel.isWritable()` refers to the Channel's writability state and outbound queue, not the same API as `ByteBuf.isWritable()`. `writeAndFlush()` returns a `ChannelFuture` reflecting Netty's write result, **not** proof that the client processed the business reply.

If pausing inbound with `AUTO_READ=false`, you need a `read()`/resume policy based on actual capacity and must avoid stalling with incomplete frames. If offloading business logic to an executor, bound the queue and ensure `ByteBuf` ownership and correlation IDs when results finish out of request order.

### 12.2. Stateful Handlers and @Sharable

A pipeline belongs to **each Channel**, though a handler instance can be shared across multiple pipelines **only when designed safely**. Decoders holding byte accumulation state and business handlers holding session state normally need **a separate instance per Channel**. Do not annotate a handler with `@Sharable` merely so Netty lets you attach it multiple times if its fields hold unisolated per-Channel state.

In `installPlaintextPipeline(ch)`, each invocation creates fresh instances of `LengthFieldBasedFrameDecoder`, `StringDecoder`, `ReplyEncoder`, `ProtocolHandler`, `BusinessHandler`, and `ErrorBoundary`. Thus each connection has its own processing path and state.

## 13. TCP, UDP, and Unix Domain Sockets: Similarities and Differences

The responsibility order **codec → protocol → business** applies to multiple transports, though framing and inbound message types differ:

| Transport | Raw inbound message | Needs stream framing? | Common organization |
| --- | --- | --- | --- |
| **TCP** | Byte-stream `ByteBuf` | **Yes** if the application has request boundaries | `ServerBootstrap`, child `NioSocketChannel`, frame decoder in child pipeline |
| **UDP** | `DatagramPacket` containing `ByteBuf` + sender/recipient addresses | **Not like TCP stream**; datagrams already preserve packet boundaries | `Bootstrap` + `NioDatagramChannel`; protocol handler processes each datagram |
| **Unix domain stream** | Local byte-stream `ByteBuf` | **Yes** when protocol requires frames | Platform-appropriate UDS stream Channel, pipeline similar to TCP stream |

With UDP, do not simply copy `LengthFieldBasedFrameDecoder` into the pipeline expecting it to process `DatagramPacket` like a TCP `ByteBuf`. You need a decoder or adapter suited for `DatagramPacket` and datagram protocol rules, especially if an application spans multiple packets per transaction.

In systems with TLS over TCP, `SslHandler` should stand before plaintext codecs as described. Datagram security (e.g., DTLS) is **not identical** to stream TLS.

## 14. Handler Order Review Checklist

- [ ] Clearly state whether the pipeline belongs to a server Channel, accepted child Channel, or datagram Channel.
- [ ] Have both inbound and outbound diagrams, not just a list of handlers by `addLast`.
- [ ] TCP streams place the frame decoder before the message decoder, with max frame size bounded.
- [ ] Protocol handler receives only the right message type; invalid requests do not reach business.
- [ ] Business handler receives structured data, independent of readerIndex or prefix bytes.
- [ ] All writes from business/protocol pass through mandatory outbound encoders.
- [ ] Reverse encode order is `Reply → String → ByteBuf → prefixed ByteBuf`.
- [ ] If TLS is enabled, `SslHandler` decrypts before the frame decoder and encrypts at the end of outbound.
- [ ] Framing/decode/protocol/business errors are classified; exceptions are not silently swallowed.
- [ ] Stateful handlers instantiate per Channel; `@Sharable` is used only when genuinely safe.
- [ ] `ByteBuf`/`DatagramPacket` ownership is transferred and released per contract.
- [ ] I/O callbacks do not block the EventLoop; executors have bounded queues and overload policies.
- [ ] `EmbeddedChannel` tests cover split/coalesced frames, invalid commands, and outbound wire format.
- [ ] Integration tests verify real connections, TLS, slow consumers, and controlled shutdown.

## 15. Self-Practice Exercises

**Exercise A — Draw Both Directions.** Given the list `frameDecoder, textDecoder, lengthPrepender, textEncoder, replyEncoder, protocol, business`, draw inbound from the socket and outbound from business's `ctx`. Mark which handlers are skipped in each direction. If `replyEncoder` is moved after business, what happens?

**Exercise B — Change Protocol.** Add the command `UPPER <text>`. Change only `ProtocolHandler` to create a Request with the new command and `BusinessHandler` to handle its content; keep the frame decoder, message decoder, and response encoder unchanged. Write a test for `UPPER tiếng việt` to verify the length prefix counts **UTF-8 bytes**.

**Exercise C — Invalid Command.** Send `DELETE ALL`. Explain why `ProtocolHandler` must block the command and prevent business from running. Test that wire output contains `ERR unsupported-command` with the exact length prefix.

**Exercise D — Try Swapping Encoders.** Swap the order of `replyEncoder` and `textEncoder`. Use `EmbeddedChannel` to verify responses no longer match the expected wire format. Restore the order and add a regression-guard test.

**Exercise E — Isolate Async Business.** Replace `PING` with a simulated slow database call. Design an execution boundary using async APIs or a bounded executor; describe timeouts, cancellation, response ordering, `Channel.isWritable()`, and message ownership.

**Exercise F — Add TLS.** Place `SslHandler` in the pipeline. Explain before which step inbound encrypted bytes become plaintext, and after which step outbound becomes encrypted. Why doesn't `channelActive()` prove the TLS handshake is complete?

Quick self-check:

1. Why can't `StringEncoder` automatically encode an arbitrary `Reply` class?
2. Where does `ctx.writeAndFlush` start compared to `channel.writeAndFlush`?
3. When two frames arrive in a single TCP `ByteBuf`, how many Strings does the protocol handler receive?
4. What is the correct order of `LengthFieldPrepender` and `StringEncoder` in the **`addLast` list** when outbound runs from business toward HEAD?
5. Who decides whether a request is authorized to execute a transaction: the frame decoder or a downstream handler?
6. How do you detect a skipped encoder without opening a real socket?
7. What are the risks of a handler holding a `ByteBuf` field shared across multiple Channels?

**Completion criteria:** You can explain every arrow in both pipeline directions, assemble the example's codec/protocol/business chain yourself, write tests checking inbound frames and outbound byte layout, and place security, load limits, and error handling at the proper boundaries.

## 16. Official References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — pipeline structure, handlers, and client/server setup.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — inbound/outbound direction and propagation order.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — starting points for `ctx.write` and `ctx.fireChannelRead`.
- [`LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — reading length prefixes and frame limits.
- [`LengthFieldPrepender` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html) — prepending length prefixes on outbound.
- [`StringDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) and [`StringEncoder` API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — UTF-8 conversion.
- [`MessageToMessageEncoder` API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html) — outbound message type conversion.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — handler/pipeline testing.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `ByteBuf` ownership.

*Version note:* Content and code examples are based on Netty 4.x APIs. Specific configurations and behaviors should be verified against your project's Netty dependency; the tests in this document illustrate logic and do not replace thorough Content QA or integration testing on real transports.
