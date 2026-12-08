# Frame Size Limits and Message Size Limits

## 1. A Small Frame Does Not Mean a Small Message

WebSocket is a bidirectional data-exchange protocol over a long-lived connection. Once the HTTP/1.1 Upgrade handshake succeeds, both sides exchange **WebSocket frames** instead of normal HTTP requests/responses.

A WebSocket **message** can fit in a single frame or be split across multiple frames (fragmentation). If the server only caps the payload of **each individual frame**, a client can still send a huge total message using thousands of small continuation frames.

~~~text
WebSocket TEXT message = 300 KiB

Fragment 1: Text frame, FIN=0, payload=60 KiB
Fragment 2: Continuation, FIN=0, payload=60 KiB
Fragment 3: Continuation, FIN=0, payload=60 KiB
Fragment 4: Continuation, FIN=0, payload=60 KiB
Fragment 5: Continuation, FIN=1, payload=60 KiB
                  |
                  v
    Each frame <= 64 KiB -> PASS frame-limit
    Whole message = 300 KiB -> FAIL if message-limit = 256 KiB
~~~

**Two independent limits must be designed together:**

1. **Frame payload limit:** maximum bytes in **one frame**, checked by the WebSocket frame decoder.
2. **Message payload limit:** total bytes across **the entire text/binary message**, especially critical when assembling multiple fragments.

This lesson belongs to the **WebSocket** chapter of the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, where you learn to build asynchronous network clients/servers with `Netty`, manage `EventLoop`, `Channel`, pipelines, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

The goal is to write a server with explicit quotas, avoid memory exhaustion / denial of service, prevent releasing buffers prematurely, and know how to test both an oversized single frame and an oversized multi-frame message.

## 2. From HTTP Upgrade to WebSocket Frames

Before exchanging WebSocket data, the client normally initiates an HTTP/1.1 Upgrade handshake:

~~~http
GET /ws HTTP/1.1
Host: api.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: exampleBase64Key==
Sec-WebSocket-Version: 13

~~~

This only **illustrates header structure**, not a complete valid handshake request: a real `Sec-WebSocket-Key` must follow RFC 6455 Base64 and length requirements.

A Netty server typically configures:

~~~text
TCP SocketChannel
   |
   +-- SslHandler (if wss://)
   |
   +-- HttpServerCodec
   |
   +-- HttpObjectAggregator (bounds HTTP handshake)
   |
   +-- WebSocketServerProtocolHandler("/ws", ...)
   |      |
   |      +-- Upgrade handshake
   |      +-- WebSocket frame encoder/decoder
   |
   +-- WebSocketFrameAggregator (bounds total message)
   |
   +-- WebSocketMessageHandler (business logic)
~~~

**Three distinct limit layers:**

| Layer | What does it bound? | What does it NOT protect directly? |
| --- | --- | --- |
| `HttpServerCodec` + `HttpObjectAggregator` | HTTP handshake headers/body | WebSocket data after Upgrade |
| WebSocket frame decoder | Maximum payload of a single frame | Total bytes across multiple fragments |
| `WebSocketFrameAggregator` or app counter | Payload of a single message | Total bytes across many messages / long-lived queues |

Using `HttpObjectAggregator(64 * 1024)` and thinking WebSocket messages are capped at 64 KiB is a misconception: the HTTP aggregator processes **HTTP objects** for the handshake, not WebSocket messages after Upgrade.

## 3. Structure of a WebSocket Frame

Per RFC 6455, a frame has:

- **FIN** bit: whether the frame ends the message or more fragments follow.
- **RSV1/RSV2/RSV3**: reserved for extensions if negotiated.
- **Opcode**: text, binary, continuation, or control frame.
- **MASK**: client-to-server payloads must be masked on the wire; server-to-client must not be masked per RFC 6455.
- **Payload length**: frame body length, optionally using extended length fields.
- Masking key and payload bytes as applicable.

~~~text
+---+--------------+--------+------+----------------------+
|FIN|RSV1 RSV2 RSV3| OPCODE | MASK | PAYLOAD LENGTH       |
+---+--------------+--------+------+----------------------+
| Extended payload length (if needed)                   |
+------------------------------------------------------+
| Masking key 4 bytes (if MASK=1)                     |
+------------------------------------------------------+
| Payload data                                         |
+------------------------------------------------------+
~~~

This is a conceptual diagram, not an exact bit-by-bit wire layout.

### Opcodes to Know

| Opcode | Meaning | Can be fragmented? |
| --- | --- | --- |
| 0x1 | Text frame | Yes, starts a text message |
| 0x2 | Binary frame | Yes, starts a binary message |
| 0x0 | Continuation frame | Continues an in-progress fragmented message |
| 0x8 | Close control frame | No |
| 0x9 | Ping control frame | No |
| 0xA | Pong control frame | No |

Control frames must have a payload of **at most 125 bytes** and must not be fragmented. These protocol invariants must be checked by the WebSocket decoder independently of business message quotas.

A limit `maxFramePayloadLength = 64 * 1024` applies to **WebSocket frame payload**, not total TCP segments, TLS records, masking keys, or HTTP headers.

## 4. Fragmentation: One Message Can Span Multiple Frames

~~~text
TextWebSocketFrame(FIN=false, payload="Xin ")
  |
  +-- ContinuationWebSocketFrame(FIN=false, payload="chào ")
  |
  +-- PingWebSocketFrame(payload=...)
  |     (control frames can interleave between fragments)
  |
  +-- ContinuationWebSocketFrame(FIN=true, payload="bạn")
       |
       v
Logical message: "Xin chào bạn"
~~~

The server must distinguish:

- **Frame**: each piece emitted by the decoder.
- **Message**: from the text/binary opener to the final continuation with `FIN=1`.
- **Control frame**: may interleave in between, without adding ping/pong payloads into the message being assembled.

### Not Every TextWebSocketFrame Is a Complete Message

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, WebSocketFrame frame) {

    if (frame instanceof TextWebSocketFrame) {
        saveCompleteText(((TextWebSocketFrame) frame).text());
        // WRONG if frame.isFinalFragment() == false.
    }
}
~~~

If a text frame has `isFinalFragment() == false`, it is only the opening fragment. Continuations will arrive later. UTF-8 can be split **between bytes of the same character**, so never decode each fragment into a `String` independently and concatenate strings that already suffered replacement characters.

### Why Need Both a Frame Limit and a Message Limit?

If max frame is 64 KiB, a peer can send 10,000 frames of 1 KiB each. Without a message limit, an aggregator could try assembling nearly 10 MiB for **one** message. Conversely, with only a message limit while the frame decoder allows a 1 GiB frame, the application could allocate massively before business counters ever run.

**Validate sizes as early as possible at each layer.**

## 5. Three Kinds of Limits You Must Not Conflate

Beyond the two central quotas, production needs related quotas:

| Limit | Example setting | Meaning |
| --- | --- | --- |
| Max frame payload | 64 KiB | A single frame cannot exceed this |
| Max message payload | 256 KiB | Total text/binary message across fragments |
| Max HTTP handshake size | 16 KiB | HTTP Upgrade headers/body |
| Max decompressed message bytes | 256 KiB | Prevents compressed messages blowing up on inflate |
| Max JSON depth/items | Per schema | Prevents CPU/memory abuse while parsing |
| Max in-flight messages per connection | 8, 16,... | Bounds unfinished business tasks |
| Max queued outbound bytes | Per client quota | Prevents responses piling up indefinitely on slow clients |
| Max concurrent WebSocket channels | Per server capacity | Manages sockets/FDs/direct memory |
| Max message processing time | Finite deadline | Avoids holding backend resources too long |
| Message rate limit | Token bucket | Defends against floods of tiny messages |

Values like 64 KiB/256 KiB are **illustrative examples**, not universally safe defaults for every application. Text chat and video/audio streaming have different requirements.

### Example of a 64 KiB / 256 KiB Policy

- 100 KiB text message in one frame: **rejected** at the frame decoder.
- Same 100 KiB message split into four 25 KiB frames: **may be accepted** if fragmentation is valid.
- 300 KiB message split into ten 30 KiB frames: each frame is valid, yet **rejected** at the total-message limit.
- 1,000 separate 10 KiB messages: each message is valid; **rate/in-flight limits** are still needed to protect total load.

## 6. Which Limiting APIs Does Netty Provide?

| Component | Role |
| --- | --- |
| `WebSocketServerProtocolHandler` | Server handshake and frame pipeline |
| `WebSocketClientProtocolHandler` | Client handshake and protocol |
| `WebSocket13FrameDecoder` | RFC 6455 decoder with frame-payload limit |
| `WebSocketServerProtocolHandler(..., maxFrameSize)` | Constructor configuring per-frame limit |
| `WebSocketDecoderConfig` | Configures WebSocket frame decoder in supporting versions |
| `WebSocketFrameAggregator(maxContentLength)` | Assembles fragments, bounds message |
| `Utf8FrameValidator` | Validates UTF-8 text across fragments |
| `TextWebSocketFrame` | Text frame holding a `ByteBuf` content |
| `BinaryWebSocketFrame` | Binary frame holding a `ByteBuf` content |
| `ContinuationWebSocketFrame` | Continuation frame |
| `PingWebSocketFrame` / `PongWebSocketFrame` | Control frames |
| `CloseWebSocketFrame` | Close control frame |
| `TooLongFrameException` | Payload limit error in decode/aggregate paths |

Netty 4.x versions vary in constructor/builder signatures. The following example uses the common `WebSocketServerProtocolHandler(String path, String subprotocols, boolean allowExtensions, int maxFrameSize)` constructor in Netty 4.1.x. Verify exact signatures when integrating; above all, **the frame-size parameter does not automatically become the message-size limit**.

### WebSocketFrameAggregator Differs from HttpObjectAggregator

~~~text
HttpObjectAggregator:
  HttpRequest + HttpContent -> FullHttpRequest

WebSocketFrameAggregator:
  Text/Binary start + Continuation frames
    -> Combined TextWebSocketFrame / BinaryWebSocketFrame
~~~

If you want to process fragmentation in streaming fashion, **do not** install `WebSocketFrameAggregator` and expect downstream handlers to still see individual continuations.

## 7. Server Pipeline with Two Limit Levels

Typical pipeline for endpoint `/ws`:

~~~text
ChannelPipeline HEAD -> TAIL, inbound

[SslHandler]                     WSS, if enabled
    |
[HttpServerCodec]                HTTP Upgrade request
    |
[HttpObjectAggregator(16 KiB)]   Bounds HTTP handshake body
    |
[WebSocketServerProtocolHandler(
  "/ws", null, false, 64 KiB)]   Handshake + per-frame limit
    |
[Utf8FrameValidator]             Validates UTF-8 across fragments
    |
[WebSocketFrameAggregator(
  256 KiB)]                      Bounds total fragmented message
    |
[BoundedMessageHandler]          Enforces additional business quotas
~~~

Place the WebSocket frame aggregator after the protocol handler so it receives decoded `WebSocketFrame`s. If your decoder/stack already enables UTF-8 validation, avoid redundant validators per version. The example below **disables extensions** to avoid mixing payload quotas with decompression mechanics.

### ServerBootstrap and Child Pipeline

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.Utf8FrameValidator;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class BoundedWebSocketServer {

    static final int MAX_HANDSHAKE_BYTES = 16 * 1024;
    static final int MAX_FRAME_BYTES = 64 * 1024;
    static final int MAX_MESSAGE_BYTES = 256 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http-codec",
                                new HttpServerCodec(4096, 8192, 8192))
                            .addLast("http-aggregator",
                                new HttpObjectAggregator(
                                    MAX_HANDSHAKE_BYTES))
                            .addLast("websocket-protocol",
                                new WebSocketServerProtocolHandler(
                                    "/ws", null, false,
                                    MAX_FRAME_BYTES))
                            .addLast("utf8-validator",
                                new Utf8FrameValidator())
                            .addLast("websocket-aggregator",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new BoundedMessageHandler(
                                    MAX_MESSAGE_BYTES));
                    }
                });

            Channel listening = server.bind(8080).sync().channel();
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

The `sync()` calls are on the `main` thread for lifecycle management; **never** call `sync()/await()/join()` inside an I/O `EventLoop` or `channelRead0()`.

For `wss://`, place `SslHandler` before the HTTP codec with appropriate TLS trust/certificate policies. For production, add handshake timeouts, read idle timeouts, connection limits, and bounded-deadline shutdown. `SO_BACKLOG` is not a quota for open WebSocket connections.

### HTTP Quota Does Not Limit WebSocket After Upgrade

`HttpObjectAggregator(MAX_HANDSHAKE_BYTES)` applies only to HTTP objects prior to Upgrade. The WebSocket frame decoder governs payloads after the handshake. You can legitimately receive a 40 KiB frame even when the handshake limit is only 16 KiB; those are two different protocols and two different phases.

### Must maxFrameSize Be Less Than or Equal to maxMessageBytes?

In the example, `MAX_FRAME_BYTES <= MAX_MESSAGE_BYTES` allows a 100 KiB message split into fragments under 64 KiB, while blocking a single 100 KiB frame. If setting max frame larger than max message, you still must check max message at the aggregator/application layer, even for unfragmented frames. A consistent design typically keeps frame cap <= message cap, depending on the business protocol.

## 8. Handler Receiving Assembled Messages and Returning a Small Ack

After `WebSocketFrameAggregator`, the application can receive complete text/binary messages. The handler below supports text only and validates `content().readableBytes()` before decoding UTF-8:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.http.websocketx.*;

public final class BoundedMessageHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private final int maxMessageBytes;

    public BoundedMessageHandler(int maxMessageBytes) {
        this.maxMessageBytes = maxMessageBytes;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        // Control frames are normally handled upstream by the protocol handler.
        // Do not count control payloads toward text/binary message quotas.
        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame text = (TextWebSocketFrame) frame;
            int bytes = text.content().readableBytes();

            if (bytes > maxMessageBytes) {
                closeTooBig(ctx);
                return;
            }

            String content = text.text();
            // Demo: send only an acknowledgment, do not echo large messages.
            ctx.writeAndFlush(new TextWebSocketFrame(
                "accepted:" + content.length()));
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            BinaryWebSocketFrame binary = (BinaryWebSocketFrame) frame;

            if (binary.content().readableBytes() > maxMessageBytes) {
                closeTooBig(ctx);
                return;
            }

            ctx.writeAndFlush(
                new CloseWebSocketFrame(
                    1003, "Binary payload not supported"))
                .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // If Pong or an unexpected frame type arrives here,
        // handle per the defined application/protocol policy.
    }

    private static void closeTooBig(ChannelHandlerContext ctx) {
        ctx.writeAndFlush(
            new CloseWebSocketFrame(1009, "Message too big"))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        // Codec/aggregator may already have handled oversized frame/close
        // depending on version. Do not send two conflicting Close frames.
        if (cause instanceof TooLongFrameException) {
            recordSizeReject(ctx);
        }
        ctx.close();
    }

    private static void recordSizeReject(ChannelHandlerContext ctx) {
        // Record low-cardinality metric; avoid logging payloads.
    }
}
~~~

`SimpleChannelInboundHandler<WebSocketFrame>` auto-releases inbound frames after the callback by default. Do not manually `release()` either `frame` or `content()` inside `channelRead0()`, and do not retain them for a worker past the callback without copying or retaining properly.

**Close code 1009** indicates message too large; **1003** indicates unsupported data type. For errors triggered inside the decoder/aggregator, error reporting varies by Netty version, handshake state, and pipeline: sometimes sending a valid Close frame is no longer possible. Design **a single close-decision owner**, avoid duplicate closes, and verify actual behavior with tests.

### Why Not Echo the Entire Text Message?

A 200 KiB message split across four 50 KiB fragments may be accepted. Echoing it back as **one** 200 KiB `TextWebSocketFrame` could hit the peer's 64 KiB frame limit and be rejected. The example returns a short ack to avoid outbound fragmentation issues; production needs separate outbound/fragmentation quotas.

## 9. Quotas Are Measured in Bytes, Not Character Count

Text WebSocket messages are UTF-8 encoded. Java/Unicode character count and payload byte count differ.

~~~java
String text = "Xin chào";
int javaUnits = text.length();
int utf8Bytes = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8).length;
~~~

`String.length()` counts UTF-16 code units, **not** wire byte length. For emoji, a single code point can take multiple UTF-8 bytes and 2 UTF-16 code units. Therefore:

- **Frame/message byte quota:** check `ByteBuf.readableBytes()` after decoding, before constructing a `String`.
- **Business character quota:** if the product caps visible code points/grapheme clusters, measure separately after decoding/validation.
- **JSON/schema quota:** limit nesting depth, element count, field lengths, and parsing CPU.

### Validating UTF-8 Across Fragments

A text message split between two bytes of a UTF-8 character is valid if the **entire message** forms valid UTF-8. Never validate each fragment as an independent `String` and introduce replacement characters.

`Utf8FrameValidator` or an equivalent validator must track text state across fragments. An invalid text message should be closed per protocol error/invalid payload policy (e.g., close status 1007 when appropriate). Do not use 1007 for quota violations; oversized payloads use 1009.

## 10. Control Frames Between Message Fragments

Per RFC 6455, control frames can appear between fragments of a message. Example:

~~~text
Text start (FIN=false, 30 KiB)
Ping       (FIN=true, 4 bytes)
Continuation (FIN=false, 20 KiB)
Pong       (FIN=true, 4 bytes)
Continuation (FIN=true, 15 KiB)

Text message byte total = 30 + 20 + 15 = 65 KiB.
Ping/Pong payloads are not part of this text message.
~~~

Four common bugs:

1. Adding Ping/Pong bytes into the message byte count and falsely rejecting.
2. Waiting until the entire message is assembled before replying Pong, causing heartbeat timeouts.
3. Allowing a Ping payload larger than 125 bytes because the message cap is 256 KiB.
4. Treating a Close frame as a continuation and replying with data after the connection started closing.

`WebSocketServerProtocolHandler` handles many control-frame aspects; exact behavior for auto-Pong, dropping/forwarding Pong, and close handshakes must be verified against your configuration/version. If handling control frames yourself, enforce control-frame rules independently and never block the EventLoop.

## 11. A Message Limit Does Not Bound Total Memory

Suppose:

- 10,000 WebSocket connections.
- Each connection can assemble up to a 256 KiB message.
- In the worst case, every connection sends near the limit simultaneously.

Message data alone can reach roughly **2.44 GiB** before accounting for TLS buffers, HTTP headers, pooled allocators, worker queues, and outbound writes. A reasonable per-message quota can still exhaust memory at scale.

You also need:

- Maximum connections per node and per tenant.
- Quotas on concurrent in-flight messages per Channel.
- Limits on retained bytes inside worker queues and pending maps.
- Outbound write buffer high/low watermarks.
- Deadlines for fragmented messages awaiting their final fragment.
- Rate limits on messages/s and bytes/s.
- Under overload: reject/close/cancel or bound queues—never hold unboundedly.

### Inbound Quotas and Outbound Backpressure Differ

`Channel.isWritable()` usually reflects pressure in the Channel's outbound buffer. It tells you nothing about how much memory decoded/aggregated inbound messages currently occupy. Therefore, checking `isWritable()` alone cannot substitute for frame, message, aggregation concurrency, or worker queue limits.

### Consider Fair Sharing

One client continuously sending 250 KiB messages consumes far more CPU and heap/direct memory than a client sending 1 KiB per minute. Quotas should combine **bytes/s**, **messages/s**, **pending operations**, **connection lifetime**, and tenant-level caps on shared infrastructure.

## 12. Without an Aggregator: Bounding Total Message Size Frame by Frame

For very large messages, applications sometimes need to process data chunk by chunk **without** buffering the entire payload in memory. In that case, omit `WebSocketFrameAggregator` and track manually:

- Whether the opening fragment is text or binary.
- Total bytes received for the current message.
- Final frame (`FIN=1`) and completion state.
- Interleaved control frames.
- Deadline to finish a single message.
- Cleanup on close, exception, or handler removal.

A per-channel state machine:

~~~text
IDLE
  |
  +-- Text/Binary FIN=1 --> consume one-frame message --> IDLE
  |
  +-- Text/Binary FIN=0 --> FRAGMENTED
                               |
                               +-- Continuation FIN=0 --> FRAGMENTED
                               |
                               +-- Ping/Pong --> stays FRAGMENTED
                               |
                               +-- Continuation FIN=1 --> IDLE
                               |
                               +-- byte/time quota exceeded --> CLOSING
                               |
                               +-- new Text/Binary opener --> protocol error
~~~

### Handler Counting Total Bytes Without Storing Fragments

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class StreamingSizeGuard
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final long MAX_MESSAGE_BYTES = 256 * 1024L;
    private static final long FRAGMENT_TIMEOUT_SECONDS = 10;

    private boolean fragmented;
    private long bytesInMessage;
    private ScheduledFuture<?> timeout;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof PingWebSocketFrame ||
                frame instanceof PongWebSocketFrame ||
                frame instanceof CloseWebSocketFrame) {
            // Control frames do not belong to the assembled data message.
            // Protocol handler usually manages control frames separately.
            return;
        }

        boolean continuation =
            frame instanceof ContinuationWebSocketFrame;
        boolean opener =
            frame instanceof TextWebSocketFrame ||
            frame instanceof BinaryWebSocketFrame;

        if (!continuation && !opener) {
            close(ctx, 1002, "Unexpected opcode");
            return;
        }

        if (continuation && !fragmented) {
            close(ctx, 1002, "Unexpected continuation");
            return;
        }

        if (opener && fragmented) {
            close(ctx, 1002, "New message during fragmentation");
            return;
        }

        if (opener) {
            bytesInMessage = 0;
            if (!frame.isFinalFragment()) {
                fragmented = true;
                timeout = ctx.executor().schedule(
                    () -> {
                        if (fragmented) {
                            close(ctx, 1008, "Fragment timeout");
                        }
                    },
                    FRAGMENT_TIMEOUT_SECONDS,
                    TimeUnit.SECONDS);
            }
        }

        ByteBuf chunk = frame.content();
        int length = chunk.readableBytes();

        // Subtract first to prevent overflow in bytesInMessage + length.
        if (length > MAX_MESSAGE_BYTES - bytesInMessage) {
            close(ctx, 1009, "Message too big");
            return;
        }

        bytesInMessage += length;

        consumeChunkDuringCallback(chunk);

        if (frame.isFinalFragment()) {
            completeMessage(bytesInMessage);
            reset();
        }
        // SimpleChannelInboundHandler auto-releases the inbound frame.
    }

    private static void consumeChunkDuringCallback(ByteBuf chunk) {
        // Read only during callback; do not retain ByteBuf without retain/copy.
        // Real streaming parsers must handle UTF-8/codec boundaries properly.
    }

    private static void completeMessage(long bytes) {
        // Complete message at the application layer.
    }

    private void reset() {
        fragmented = false;
        bytesInMessage = 0;
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
    }

    private void close(
            ChannelHandlerContext ctx, int code, String reason) {
        reset();
        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        reset();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        reset();
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        reset();
        ctx.close();
    }
}
~~~

**Usage:** replace `WebSocketFrameAggregator` and `BoundedMessageHandler` with `StreamingSizeGuard` in the pipeline from Section 7. Do not stack both in series expecting `StreamingSizeGuard` to still see fragments, since the aggregator merges them first.

### Limitations of the Streaming Example

This is a **byte-counting skeleton**, not a full business parser:

- `completeMessage()` must distinguish text vs. binary and build appropriate semantics.
- For text, do not decode each fragment independently; use a stateful UTF-8 validator/streaming decoder across fragments.
- `consumeChunkDuringCallback()` must be non-blocking, and if retaining data past the callback, copy or retain explicitly.
- Enforce limits on offloaded bytes, task counts, disk/storage, and outbound queues beyond max message.
- If timer scheduling fails during EventLoop shutdown, close/clean up state on the error path (never leave a message alive forever).
- If the pipeline/protocol handler already handles close control frames, avoid emitting duplicate closes.
- The deadline mechanism must cover total message duration, even when a peer sends tiny fragments continuously.

### This Example Does Not "Stream" Text into an Unbounded String

If inside `consumeChunkDuringCallback()` your code simply calls `ByteArrayOutputStream.write(...)` or `StringBuilder.append(...)` and buffers everything until `FIN`, you have effectively built your own aggregator. In that case you still must cap bytes, memory, and parallel request bursts.

## 13. Compression and Decompression Bombs

WebSocket supports extensions like `permessage-deflate`. The **wire** payload can be tiny yet expand dramatically after decompression:

~~~text
Compressed WebSocket payload: 12 KiB
                |
                v
      Decompression / extension
                |
                v
Uncompressed message: 4 MiB

If policy only checks 64 KiB compressed frame -> looks valid
Yet application must process 4 MiB -> exceeds 256 KiB quota
~~~

When enabling WebSocket compression in Netty (e.g., via `WebSocketServerCompressionHandler` in a compatible setup), distinguish:

1. **Wire frame bytes:** frame size before/at the extension boundary.
2. **Decompressed bytes:** content after extension decompression.
3. **Aggregated message bytes:** total content when fragments are combined.
4. **Application-decoded bytes/objects:** after parsing JSON/Protobuf/etc.

The actual pipeline position and ordering of the extension decoder must be verified on your Netty version. **A valuable memory-protection measure is placing a total-size guard on the decompressed content before the application retains it**, alongside capping expansion ratios, CPU time, stream/connection counts, and concurrency.

### When Should Compression Be Disabled?

If a service sends mostly small messages, or many messages contain sensitive data mixed with uncontrolled contexts, disabling compression saves CPU, reduces complexity, and eliminates high-ratio compression risks. Enable compression based on measurements and security policy, never blindly assuming it always reduces traffic.

### Do Not Trust Content-Length After Upgrade

WebSocket messages do not use HTTP `Content-Length` to declare total size. A `Content-Length` header from the HTTP handshake cannot bound the byte count of a WebSocket message after upgrade.

## 14. UTF-8, JSON, and Message Types Have Their Own Limits

WebSocket distinguishes text and binary. Text frames carry UTF-8 semantics, while binary frames carry arbitrary bytes. Never convert a binary payload to a `String` just as a size check.

For JSON text:

~~~text
Wire:       TextWebSocketFrame + continuations
Protocol:   validate UTF-8 across whole message
Quota:      max message UTF-8 bytes
Parser:     max JSON depth, key count, string lengths
Business:   max messages/s, max in-flight tasks
~~~

A 128 KiB text message can contain deeply nested JSON or thousands of keys. Blocking only on max bytes is **not** enough to prevent CPU exhaustion. The parser must enforce depth/item limits, timeouts, and rate limits.

### Why Not Compare String.length() Alone?

~~~java
String message = "😀😀😀";
int codeUnits = message.length(); // 6 UTF-16 code units
int utf8Bytes = message.getBytes(
    java.nio.charset.StandardCharsets.UTF_8).length; // 12 bytes
~~~

Frame/message quotas at the WebSocket layer count payload **bytes**. Business rules such as "at most 200 user-visible characters" must be defined separately rather than treating a byte cap as a character count.

### Binary Messages Must Have a Schema

If the service supports binary Protobuf/custom messages, still cap field sizes, nesting, and element counts rather than trusting length fields in unauthenticated payloads. WebSocket framing only enforces message boundaries at the protocol layer; it does not guarantee valid business payloads.

## 15. ByteBuf Ownership: Correct Limits Still Fail If Release Is Wrong

`WebSocketFrame` is a reference-counted `ByteBufHolder`. With a default handler:

~~~java
public final class TextOnlyHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        ByteBuf payload = frame.content();
        int bytes = payload.readableBytes();
        String text = frame.text();

        // Do not call frame.release() or payload.release() here.
        // SimpleChannelInboundHandler auto-releases frame on return.
    }
}
~~~

Rules to remember:

- **Consume:** `SimpleChannelInboundHandler` auto-releases matched messages when the callback returns.
- **Forward:** if using `ChannelInboundHandlerAdapter`, call `ctx.fireChannelRead(frame)` and do not release the same reference.
- **Drop:** handlers managing inbound manually must call `ReferenceCountUtil.release(frame)` when not forwarding.
- **Async worker:** copy bytes or call `retain()`/`retainedDuplicate()` before the callback returns; the worker is responsible for releasing the retained reference.
- **Outbound:** after `ctx.writeAndFlush(new TextWebSocketFrame(...))`, the outbound pipeline owns that message; do not release again in the caller.
- **Aggregator:** it manages the fragments it consumes per contract; downstream releases the **aggregated frame** it receives, not individual fragments already consumed by the aggregator.

### Checking refCnt() After an Auto-Release Callback

A small test can keep a variable reference **solely to observe** the refcount after the handler consumes the frame—never read the payload after release:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class AutoReleaseFrameCheck {

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx,
                        TextWebSocketFrame frame) {
                    if (frame.refCnt() <= 0) {
                        throw new AssertionError("Frame already released");
                    }
                    // No retain, no forward: framework will release.
                }
            });

        TextWebSocketFrame message = new TextWebSocketFrame("abc");
        try {
            channel.writeInbound(message);
            if (message.refCnt() != 0) {
                throw new AssertionError("Expected auto-release");
            }
            // Do not call message.text() once refCnt() == 0.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Here `refCnt()` verifies lifecycle in a test. In production, never hold a pointer to an auto-released frame; if keeping payload for later processing, copy or retain **before** the callback finishes.

### Wrong: Holding content and Using It After Callback

~~~java
private ByteBuf saved;

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    saved = frame.content(); // WRONG: not retained or copied.
    scheduleWorker(() -> parse(saved));
}
~~~

After the callback returns, the framework can release the frame and `saved` becomes invalid. Better: copy into a bounded `byte[]` or create a retained view with clear ownership.

### Copy to Worker to Reduce Lifetime Risks

~~~java
ByteBuf source = frame.content();
byte[] snapshot = new byte[source.readableBytes()];
source.getBytes(source.readerIndex(), snapshot);

try {
    boundedExecutor.execute(() -> {
        // snapshot is an independent array detached from pooled ByteBuf.
        processBinary(snapshot);
    });
} catch (RejectedExecutionException overloaded) {
    rejectOrClose(ctx);
}
~~~

This snippet illustrates application-defined helpers/executors. For large payloads, copying also consumes memory: bound queue bytes and max in-flight work rather than turning a direct-memory leak into a heap OOM.

## 16. Backpressure: One Slow Client Can Impact the Whole Server

In addition to inbound message sizes, the server can produce data faster than a client reads it. Outbound buffers will accumulate.

~~~text
Incoming messages -> business handler -> outbound writes
                                         |
                                         v
                                 Channel outbound queue
                                         |
                             is client reading fast or slow?
                               /                \
                          fast                   slow
                           |                      |
                      flushes fine          pending bytes grow
                                                  |
                                             isWritable=false
~~~

In Netty, you can set write buffer watermarks:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        32 * 1024, 64 * 1024))
~~~

Remember to import `io.netty.channel.WriteBufferWaterMark` for this code.

In the handler:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

`pauseProducerFor()/resumeProducerFor()` represent application policies, not built-in methods. `isWritable()` is a near-real-time signal; its value can flip right after checking.

### Outbound Message Policies

| Data type | When client is non-writable |
| --- | --- |
| Typing/presence | Drop or coalesce to latest state |
| Live telemetry | Sample/coalesce/batch |
| Mandatory chat message | Bounded per-client queue, ACK, or disconnect |
| State snapshot | Discard older snapshot, keep latest |
| Business command requiring delivery | Explicit deadline, retry/ACK, and quota |

**Do not blindly retry every message** just because a write future fails. Sending does not prove the peer received or processed it; if delivery guarantees are needed, implement ACKs/idempotency in the business protocol.

### setAutoRead(false) Does Not Clear Outbound Bytes

Pausing inbound reads can slow new input from the peer, yet does not drain outbound data already queued. It can also delay heartbeat/ping handling if the policy is careless. Inbound backpressure requires an explicit resume policy and fairness considerations across multiple Channels sharing an EventLoop.

## 17. Close Codes and Limit Errors

Important WebSocket close statuses:

| Code | Meaning | Example |
| --- | --- | --- |
| 1000 | Normal closure | Client/server terminates cleanly |
| 1002 | Protocol error | Invalid continuation, bad opcode/framing |
| 1003 | Unsupported data | Text-only endpoint receives binary |
| 1007 | Invalid payload data | Text is not valid UTF-8 |
| 1008 | Policy violation | Deadline/authorization/rate policy |
| 1009 | Message too big | Frame/message quota exceeded |
| 1011 | Unexpected server condition | Server error preventing exchange completion |

Statuses such as **1005, 1006, and 1015 must not be sent as close statuses on the wire**; they have special meaning or internal representation only.

### Sending a Close Frame Is Not Always Possible

When the decoder detects an invalid frame or an error occurs before handshake completion, sometimes the connection must be closed directly. If a Close frame has already been sent, avoid racing multiple handlers to send a second one. Test error paths on your exact Netty version rather than assuming every decoder exception gets converted into 1009 by the application.

### Do Not Log Rejected Payloads

When blocking an oversized message, log only controlled channel ID/tenant, frame/message byte counts, limit, close code, error category, and timestamp. Never log entire unauthorized messages or tokens/credentials just for debugging.

## 18. Time-Bounding Fragmentation

Byte quotas alone do not stop a client from:

1. Sending a 1-byte `FIN=false` text opener.
2. Waiting a very long time without sending the final continuation.
3. Holding partially aggregated message state and resources open.

Therefore, enforce a **deadline** from the first fragment to the final `FIN`. You can also cap fragment count, messages/s, and connection idle timeouts.

`WebSocketFrameAggregator` handles aggregated byte size, yet never assume it enforces an SLA-compliant business-level per-message deadline. Deadlines can be tracked by a per-channel handler positioned appropriately. To count fragments and monitor time starting from the opener, place the guard **ahead of the aggregator** or use a streaming state machine as in Section 12.

~~~text
Fragmented message:
  opened_at = t0
  bytes_received <= max_message
  fragments_received <= max_fragments
  now - t0 <= message_deadline

Violation -> reject/close, cancel timer, release retained data.
~~~

Note: TCP may stop reading while the connection is not yet inactive. Request/message deadlines complement ping/pong keepalives rather than replacing them.

## 19. Security: Preventing Quota Bypass by Adversarial Behavior

Cases to defend against when facing untrusted clients:

- Many tiny fragments to bypass per-frame limits and exceed total message limits.
- Text frames with UTF-8 characters split across fragment boundaries.
- A single frame declaring a huge wire length.
- Compression bombs with small compressed payloads that decompress massively.
- Invalid control frames (payload > 125 bytes, wrong FIN).
- Ping floods or message floods even with tiny frames.
- Opening a message and dragging it out indefinitely with no final FIN.
- Opening vast numbers of connections across IPs/tenants.
- JSON/Protobuf parsing abuse after passing WebSocket size limits.
- Generating excessive outbound messages for a non-reading client.
- Sending improperly masked frames or violating extension RSV rules.
- Attempting to start a new message while an earlier fragmented message is still open.

Effective quotas must span **multiple layers**, and every layer must clean up on rejection:

~~~text
HTTP handshake limits
     |
WebSocket wire frame decoder limits
     |
UTF-8 / compression extension validation
     |
Message aggregation byte limit / streaming byte counter
     |
Business schema + rate/inflight/time quotas
     |
Bounded worker/outbound queues
     |
Metrics, timeouts, close/error cleanup
~~~

If using a reverse proxy/CDN to terminate WebSockets, know which boundary enforces which limits: proxy frame/message quotas do not guarantee the Netty backend is always safe, and vice versa.

## 20. EmbeddedChannel: Testing Fragmented Message Reassembly

`EmbeddedChannel` allows testing WebSocket handlers in memory. With `WebSocketFrameAggregator`, testing `WebSocketFrame` objects directly **requires no HTTP handshake**; however, because bytes do not pass through the raw frame decoder, this test proves aggregation/message limits only—**not** masking, WebSocket frame headers, or `maxFramePayloadLength`.

Example testing a text message split across two frames:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.StandardCharsets;

public final class FragmentAggregationCheck {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new WebSocketFrameAggregator(32));

        try {
            ch.writeInbound(new TextWebSocketFrame(
                false, 0,
                Unpooled.copiedBuffer(
                    "Hello ", StandardCharsets.UTF_8)));

            check(ch.readInbound() == null,
                "Fragment opener must not appear as full message");

            ch.writeInbound(new ContinuationWebSocketFrame(
                true, 0,
                Unpooled.copiedBuffer(
                    "world", StandardCharsets.UTF_8)));

            TextWebSocketFrame full = ch.readInbound();
            check(full != null, "Missing aggregated text message");

            try {
                check(full.isFinalFragment(),
                    "Result should be a final message");
                check("Hello world".equals(full.text()),
                    "Incorrect aggregated payload");
                check(full.content().readableBytes() == 11,
                    "Expected 11 UTF-8 bytes");
            } finally {
                full.release(); // Test owns message from readInbound.
            }
        } finally {
            ch.finishAndReleaseAll();
        }

        System.out.println("PASS: two fragments -> one message");
    }
}
~~~

### What Is This Test Verifying?

- An opener with `FIN=false` is not delivered downstream as a complete message.
- A continuation with `FIN=true` completes the message.
- The combined payload has exactly 11 bytes and the expected content.
- The test releases the aggregated `TextWebSocketFrame` itself after receiving it from `readInbound()`.
- Anything remaining in `EmbeddedChannel` is cleaned up via `finishAndReleaseAll()`.

Never call `full.content().release()` followed by `full.release()`: that decrements the refcount twice for the same ownership.

## 21. EmbeddedChannel: Separating Frame-Limit and Message-Limit Tests

A thorough test suite needs **two independent pipelines**, because the frame decoder and frame aggregator operate at two different boundaries.

### Case A: A Single Frame Exceeding the Limit

Configuration:

~~~java
// Server-side decoder expects client-masked frames on the wire.
EmbeddedChannel frameDecoder = new EmbeddedChannel(
    new WebSocket13FrameDecoder(true, false, 8)
);
~~~

Use a client-side `WebSocket13FrameEncoder(true)` in the test to produce a **masked raw WebSocket frame** with a 9-byte payload, then feed the encoded `ByteBuf`s into `frameDecoder`. What to prove: the decoder rejects the frame **before** the application receives a 9-byte message.

Do not test by feeding `new TextWebSocketFrame("123456789")` directly into a pipeline containing only `WebSocket13FrameDecoder`: the decoder expects **raw `ByteBuf`s**, whereas `TextWebSocketFrame` is a **post-decode** message and will not exercise WebSocket wire length checking as intended.

When testing decoder errors, the API may throw an exception, close the Channel, or propagate an exception down the pipeline depending on configuration/version. Clean up all raw/decoded `ByteBuf`s per ownership and verify no outbound data is left behind. When testing error paths via `EmbeddedChannel.writeInbound()`, do not release an input that the decoder already took ownership of.

### Case B: Each Frame Valid, Total Message Exceeds Limit

Configuration:

~~~java
EmbeddedChannel messageAggregator = new EmbeddedChannel(
    new WebSocketFrameAggregator(8)
);
~~~

Feed two object-level WebSocket frames:

~~~java
messageAggregator.writeInbound(new TextWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("12345", StandardCharsets.US_ASCII)));

// First 5 bytes valid; continuation adds 4 -> total 9 > 8.
messageAggregator.writeInbound(new ContinuationWebSocketFrame(
    true, 0,
    Unpooled.copiedBuffer("6789", StandardCharsets.US_ASCII)));
~~~

This is a **fault-injection illustration**, not a complete runnable test without exception handling. Depending on Netty version behavior, oversizing may cause the write call to throw, propagate through the pipeline, emit Close, or transition the Channel to closed. Production tests must wrap error paths and verify that **no 9-byte message reaches the application**, no retained buffers/timers remain, and the corresponding close/error semantics occur.

**Do not copy a "happy path" snippet and assume all Netty versions report 1009 identically.** What matters is that the quota takes effect and cleanup runs properly; the exact close frame and exception type must be tested on your target version.

### Case C: A Message Exactly at the Limit

With an 8-byte limit, send an 8-byte text frame or split it 3 + 5; it must be processed cleanly if the sequence/protocol is valid.

### Case D: Unterminated Fragment Sequence

With an 8-byte message limit, send a 1-byte `FIN=false` opener and nothing else. This is not oversized, yet must be caught by the **message lifetime deadline**, rather than expecting the byte limit to close it automatically.

## 22. Testing RFC 6455, UTF-8, Compression, and Backpressure

A matrix covering scenarios to implement as JUnit or integration tests for your Netty version:

| Test | Expectation |
| --- | --- |
| Single small text frame below max frame | Accepted, accurate payload |
| Single frame exceeding `maxFramePayloadLength` | Frame decoder rejects, not dispatched to app |
| Two fragments totaling under max message | Aggregator emits one text/binary message |
| Multiple fragments totaling over max message | Rejected, cleanup and close/error policy applied |
| Message equal to `maxMessageBytes` | Accepted if other limits pass |
| Message exceeding `maxMessageBytes` by 1 byte | Rejected |
| Unfragmented message exceeding business cap | App guard rejects even with no continuation |
| Ping interleaved between fragments | Control handled, not counted in data message bytes |
| Control frame `FIN=0` | Decoder reports protocol error |
| Ping/Pong payload 126 bytes | Protocol error; control cap max 125 |
| Text UTF-8 split between code-point bytes | Reassembled and validated across whole message |
| Invalid UTF-8 text bytes | 1007 / protocol rejection per policy |
| Continuation with no opener | Protocol error |
| New opener mid-fragmented message | Protocol error |
| Invalid mask bit for client/server direction | Decoder rejects |
| Invalid RSV bits without negotiated extension | Decoder rejects |
| Compression with extreme inflation ratio | Decompressed-size/quota protects memory |
| `FIN=false` opener followed by silence | Deadline closes/cleans up |
| Client sends small messages at extreme rate | Rate/in-flight quotas |
| Many connections sending near max message simultaneously | Connection/global memory cap |
| Client reads outbound slowly | Watermarks, bounded queues, drop/disconnect policy |
| Client disconnects mid-aggregation | Codec/handler releases retained buffers |
| Worker task holds snapshot of payload | Snapshot stays valid after auto-release |
| Worker queue rejects task after retain | Releases retained reference of unhanded-off task |
| Shutdown cancels queued tasks | Cleans up buffers of unexecuted tasks |
| Invalid WebSocket handshake | HTTP handshake errors not confused with WS frame limits |
| WebSocket over TLS | Handshake and data pass through `SslHandler` in right order |

### Distinguish Unit Tests from Integration Tests

- Testing `WebSocketFrameAggregator` directly: verifies aggregation and payload quotas.
- Testing raw frame encoder/decoder: verifies WebSocket frame headers, masking, OPCODE, FIN, and frame limits.
- Testing real HTTP Upgrade: verifies the handshake and pipeline switching from HTTP to WebSocket.
- Testing real WSS sockets: verifies TLS and ALPN/connection lifecycle.
- Load testing over network: verifies many connections, fragment timeouts, direct memory, and slow outbound consumers.

A single `EmbeddedChannel` cannot simulate TCP pacing, packet loss, NAT, or live TLS conditions.

## 23. When to Choose the Aggregator vs. Streaming?

| Criterion | Use WebSocketFrameAggregator | Use streaming guard |
| --- | --- | --- |
| Small/medium messages, clear bounds | Suitable | Possible, though more code |
| Need full `String`/DTO before business parse | Convenient | Must assemble manually or use streaming parser |
| Large multi-MB messages | Consumes memory for whole message | Usually more suitable |
| Want to process chunks upon arrival | No, aggregator waits for FIN | Yes |
| Enforce max total message bytes | Configure `maxContentLength` | Count bytes manually across fragments |
| Deadline waiting for FIN | Add policy/handler if not built-in | Can integrate into state machine |
| Interleaved control frames | Protocol handler and pipeline must handle right | Handler tracks state and ignores control bytes |
| `ByteBuf` ownership | Aggregator + full frame auto-release | Per-fragment auto-release or manual release |
| Complexity | Lower | Higher, more states/races |
| Backpressure to storage/workers | Still needs to be added | Explicitly required |

### A Pragmatic Strategy

For real-time chat and notifications with messages bounded to 16–256 KiB, combining frame decoder limits + `WebSocketFrameAggregator` + a handler checking sizes/rates is usually easier to maintain.

For binary streaming or systems handling hundreds of MBs, do not try cranking `maxMessageBytes` huge and buffering everything in memory. Design a **business protocol splitting the message into individually acknowledgeable units**, or process fragments incrementally with dedicated quotas/deadlines, backpressure, idempotency, and validation.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Configuring only `maxFramePayloadLength` | Fragmented messages can still grow huge | Cap total message size |
| Using `HttpObjectAggregator` to cap WebSocket | Does not cover post-Upgrade data | Use `WebSocketFrameAggregator` or streaming guard |
| Checking only `String.length()` | Inaccurate UTF-8 byte bounds | Use `readableBytes` before decoding |
| Decoding each text fragment into a String | Corrupts UTF-8 split across fragments | Validate/decode the whole text message |
| Treating every `TextWebSocketFrame` as a full message | Misses continuations | Check `FIN` or use aggregator |
| Ignoring Ping/Pong between fragments | Broken heartbeats / wrong quota counts | Separate control and data frames |
| Allowing control frames >125 bytes | Violates RFC 6455 | Let frame decoder validate |
| Setting huge `maxMessageBytes` for all connections | OOM under concurrent connections | Size quotas to capacity; global budget |
| Rejecting oversized frames after full allocation | Peak memory still spikes | Reject early in the frame decoder |
| Enabling compression while measuring only compressed bytes | Decompression bombs | Enforce post-decompression size limits |
| Client sending small messages rapidly | CPU/queue DoS despite valid message sizes | Rate/in-flight quotas |
| Opening fragment arrives with no final FIN | Holds aggregation state indefinitely | Message deadline, close cleanup |
| Holding `WebSocketFrame` past auto-release | Use-after-release | Copy or retain before going async |
| Releasing both frame and content separately | Double release | Release the holder exactly once |
| Writing a frame then releasing immediately in caller | Outbound use-after-release | Pipeline already took ownership |
| Echoing aggregated 200 KiB as one 200 KiB frame | May exceed peer frame limit | Fragment outbound or send small ack |
| Calling `sync()` inside `channelRead0` | Blocks the EventLoop | Use async listeners/callbacks |
| Calling `setAutoRead(false)` without resuming | Connection stalls forever | Only pause with a resume policy |
| Skipping decoder mask/FIN tests | Malicious clients bypass happy-path tests | Write raw encoder/decoder tests |
| Sending two Close frames for one error | Messy close handshake | Pick one handler owner |
| Assuming close 1009 can always be sent | Decoder may have already broken connection | Verify actual error paths/versions |
| Logging entire oversized messages | Data leak, high I/O | Log safe counts/metadata |

## 25. Design Scenario: Chat System with 20,000 Connections

**Context:** a chat node serving many WebSocket clients. Normal text messages are under 8 KiB; binary payloads are supported for a few features; some clients are on slow networks; a proxy sits in front.

Reference policy:

- Text frame limit: 16 KiB.
- Text message limit: 32 KiB.
- Large binary uploads routed to a separate endpoint/protocol.
- Limit on concurrent in-flight messages per Channel.
- Limits on bytes/s and messages/s per Channel/tenant.
- Deadline on fragmented messages rather than holding initial fragments forever.
- Compression disabled by default unless clear benefit is proven.
- Outbound backpressure: coalesce presence; bounded chat queue; disconnect persistently slow consumers.
- Testing with 20,000 connections does not mean allowing every connection to hold max quota simultaneously.
- When rejecting, send the appropriate close code if handshake/Channel allows, and clean up all state/timers/retained buffers.

### Why Do Byte Quotas Not Replace Rate Limits?

A client sending 200 messages per second of 1 KiB each stays well below the 32 KiB limit. Yet it triggers 200 callbacks/s, 200 validations/parses, and potentially 200 backend tasks/s. Across 20,000 connections, that is massive load. Per-message limits cannot replace *rate and concurrency* limits.

### Proxy and Backend Must Align

If the proxy caps frames at 1 MiB while the backend caps at 16 KiB, clients may succeed at handshaking yet see messages rejected by the backend. That can be valid policy; communicate limits clearly to clients and measure rejected-frame rates. **Never rely solely on the proxy** to protect the backend: another internal route or misconfiguration could bypass the proxy.

## 26. Practice Exercises

1. **A 300 KiB message split into six 50 KiB frames, max frame 64 KiB, max message 256 KiB. Outcome?** Each frame passes the decoder; the total message must be rejected by the aggregator/streaming counter.
2. **A 100 KiB message in a single frame, same limits as above. Outcome?** Rejected immediately at the frame decoder.
3. **Why does `HttpObjectAggregator(16 KiB)` not block a 200 KiB WebSocket message?** The HTTP aggregator applies to the handshake, not WebSocket frames after Upgrade.
4. **Is a UTF-8 text character split across fragments valid?** Yes, if the whole message is valid UTF-8; never decode individual fragments into Strings independently.
5. **Can Ping interleave between continuation frames?** Yes, if it is a valid control frame; never add Ping payloads into data messages.
6. **Why is a 126-byte Ping frame still invalid even when max frame is 64 KiB?** Control frames have their own 125-byte maximum per RFC 6455.
7. **Is a 256 KiB max message enough to prevent OOM across 10,000 connections?** No. You still need quotas on concurrent connections/messages, queue bytes, CPU, deadlines, and rates.
8. **If enabling compression, which byte counts should be bounded?** Bound payloads at appropriate boundaries, especially **decompressed bytes** and total message size.
9. **Is holding `frame.content()` for a worker after `SimpleChannelInboundHandler`'s callback safe?** No, unless copied or retained with explicit release ownership.
10. **If the app calls `writeAndFlush(new TextWebSocketFrame(...))`, may it release the frame afterward?** No, the outbound pipeline took ownership.
11. **If a message is complete yet contains deeply nested JSON, should parsing proceed unchecked?** Enforce schema/depth/time quotas at the business layer.
12. **When should you omit `WebSocketFrameAggregator`?** When streaming fragments without buffering whole messages; manage state/bytes/deadlines/UTF-8 manually.
13. **Will a 1-byte `FIN=false` message followed by silence be stopped by a byte quota?** No. A fragment/message deadline is required.
14. **How do codes 1009 and 1007 differ?** 1009 is for messages too large; 1007 is for invalid payload data such as malformed UTF-8 text.
15. **Why can echoing an accepted 200 KiB inbound message fail outbound?** Echoing as a single 200 KiB frame may exceed the peer's frame cap.
16. **Does an `EmbeddedChannel` aggregator test prove masking works?** No. You need raw WebSocket frame decoder tests.
17. **Does `isWritable()` guarantee inbound messages won't fill memory?** No. It reflects outbound pressure per Channel, not inbound byte quotas.
18. **Can a client sending many 1 KiB messages overwhelm the server?** Yes. Rate limits, in-flight caps, and bounded worker queues remain mandatory.

### Checklist Before Deploying a WebSocket Server to Production

- [ ] Enforce **frame payload** limits at the WebSocket decoder.
- [ ] Enforce **total message byte** limits across fragmentation.
- [ ] Understand that HTTP handshake quotas differ from WebSocket data quotas.
- [ ] Use a UTF-8 validator for text messages, including fragmented text.
- [ ] Ensure control frames follow RFC 6455 and do not count toward data message quotas.
- [ ] When using compression, cap decompressed content and CPU.
- [ ] Enforce deadlines for incomplete message fragmentation.
- [ ] Enforce per-connection, per-tenant, and global concurrent memory quotas.
- [ ] Cap messages/s, bytes/s, and in-flight backend tasks.
- [ ] Never decode full text/JSON before checking byte lengths.
- [ ] Never retain `ByteBuf` past auto-release without copying or retaining.
- [ ] Never double-release `WebSocketFrame`/`ByteBufHolder` instances.
- [ ] Never release outbound frames after handing them to the pipeline.
- [ ] Ensure outbound producers use bounded queues and slow-client policies.
- [ ] Use clear close codes (1009/1007/1002/1008/1003 by root cause).
- [ ] Prevent two handlers from emitting Close frames for the same error.
- [ ] Test fragmented messages below, above, and exactly at boundaries.
- [ ] Test raw decoders, masking, control frames, compression, and UTF-8.
- [ ] Test client disconnect mid-fragment, timeouts, and worker rejections.
- [ ] Verify exact Netty version behavior, TLS/WSS, and proxy limits.

## 27. Conclusion

**Frame limits and message limits answer two different questions:** "Is a single frame too large?" and "Do multiple frames combined form a message that is too large?" In Netty, configure the frame limit in the WebSocket decoder/`WebSocketServerProtocolHandler`, and bound total message size using `WebSocketFrameAggregator` or a per-Channel streaming counter.

Byte limits are only the first line of defense. The server must still control UTF-8, extensions/compression, connection count, in-flight message count, rates, deadlines, outbound backpressure, and `ByteBuf` ownership. When testing, separate **raw frame decoder**, **message aggregator**, and **application layer** so you know precisely which layer rejects and cleans up resources.

**Takeaway:** **A large message can be split into many small frames.** Setting `maxFramePayloadLength` alone is insufficient; you need total-message limits, timeouts for fragmented messages, reference-counted buffer cleanup, and tests for over-limit paths so a Netty WebSocket server neither runs out of memory nor stalls the EventLoop.
