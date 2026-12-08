# WebSocketServerProtocolHandler and WebSocketClientProtocolHandler in Netty

WebSocket enables a client and server to exchange bidirectional messages over a long-lived connection. When running in the common mode over HTTP/1.1, the connection begins as TCP (or TLS over TCP) and then performs an **HTTP Upgrade handshake**. Only when the handshake succeeds do both sides exchange **WebSocket frames** instead of normal HTTP requests/responses.

Netty provides two handlers to help applications manage this protocol phase:

- `WebSocketServerProtocolHandler`: receives and handles HTTP Upgrade on the server, negotiates subprotocols/extensions as configured, installs frame processors, and handles certain control frames.
- `WebSocketClientProtocolHandler`: sends the Upgrade request from the client, validates the handshake response, and emits handshake success/failure events so the application knows when it can send frames.

Neither handler is a **business handler**: they do not implement chat, authentication, room broadcasting, pending-message limits, or guarantee that the application can process messages. Those concerns must be designed separately in the pipeline, following `ByteBuf` ownership rules and without blocking the `EventLoop`.

This lesson belongs to the **WebSocket** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module focuses on building asynchronous clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the event loop. The topic of this lesson is **WebSocketServerProtocolHandler and WebSocketClientProtocolHandler**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish TCP connect, TLS handshake, HTTP Upgrade, and WebSocket handshake complete.
2. Explain the roles of `WebSocketServerProtocolHandler` and `WebSocketClientProtocolHandler` in a Netty 4.x pipeline.
3. Correctly read a `GET /ws` request with `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Key`, and `Sec-WebSocket-Version: 13`.
4. Know the meaning of status `101 Switching Protocols` and `Sec-WebSocket-Accept` in RFC 6455.
5. Configure a server pipeline with `HttpServerCodec`, `HttpObjectAggregator`, the WebSocket server protocol handler, UTF-8 validator, frame aggregator, and business handler.
6. Handle the `WebSocketServerProtocolHandler.HandshakeComplete` event before emitting application messages.
7. Configure a client with `HttpClientCodec`, `WebSocketClientProtocolHandler`, and observe `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
8. Distinguish `TextWebSocketFrame`, `BinaryWebSocketFrame`, `ContinuationWebSocketFrame`, `PingWebSocketFrame`, `PongWebSocketFrame`, and `CloseWebSocketFrame`.
9. Understand masking, message fragmentation, control frames, UTF-8 validation, subprotocols, and compression extensions.
10. Manage close handshakes, ping/pong, heartbeat timeouts, and asynchronous errors.
11. Apply TLS `wss://`, Origin checking, session authentication, and size/memory limits.
12. Preserve proper `ByteBuf` ownership when reading frames, broadcasting, or offloading messages.
13. Test business handlers, fragmentation, handshake events, and HTTP Upgrade with `EmbeddedChannel`.
14. Recognize the limitations of HTTP/1.1 Upgrade when deploying HTTP/2 WebSocket, reverse proxies, or connection pools.

**Prerequisites:** Java 11+, TCP, HTTP/1.1, `ChannelPipeline`, `EventLoop`, `ChannelFuture`, `ByteBuf`, Netty 4.1, and JUnit 5.

## 2. How Does WebSocket Differ from HTTP Request/Response?

Standard HTTP/1.1 uses a request-then-response model. WebSocket starts with an HTTP handshake, but after Upgrade succeeds, both sides can proactively send messages over the same connection.

| Characteristic | Standard HTTP/1.1 | WebSocket over HTTP/1.1 |
| --- | --- | --- |
| Setup | TCP/TLS then HTTP request | TCP/TLS, HTTP Upgrade handshake |
| Format after setup | HTTP requests/responses | WebSocket binary frames |
| Message direction | Typically request/response | Full-duplex, both sides can initiate sends |
| Unit | HTTP message/body | WebSocket message split into one or more frames |
| Termination | HTTP connection close/keep-alive | Close frame handshake then transport close |
| Application keepalive | HTTP heartbeat/request | Ping/Pong control frames or application-level heartbeat |
| ByteBuf ownership | HTTP content/full request | WebSocket frames and payload ByteBuf |

**Do not** continue calling `ctx.writeAndFlush(new DefaultFullHttpResponse(...))` after the Channel has upgraded to WebSocket, unless actively handling a separate HTTP path prior to the handshake. After Upgrade, business responses should be `WebSocketFrame` or an appropriate message abstraction.

### 2.1. Flow Diagram

~~~mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    C->>S: TCP connect
    Note over C,S: TLS handshake if wss://
    C->>S: GET /ws HTTP/1.1 + Upgrade headers
    S-->>C: 101 Switching Protocols + Sec-WebSocket-Accept
    Note over C,S: WebSocket handshake complete
    C->>S: Masked Text frame "hello"
    S-->>C: Unmasked Text frame "echo:hello"
    C->>S: Ping frame
    S-->>C: Pong frame
    C->>S: Close frame (1000)
    S-->>C: Close frame
    Note over C,S: Transport close
~~~

## 3. HTTP/1.1 Upgrade Handshake per RFC 6455

A typical RFC 6455 client sends:

~~~http
GET /ws HTTP/1.1
Host: localhost:9000
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Looking at raw bytes, each line ends with `\r\n` and there is a blank line after the headers. A server accepting the handshake responds in the form:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

The example `Sec-WebSocket-Accept` value is derived from the `Sec-WebSocket-Key` nonce according to the algorithm in RFC 6455. **That is a WebSocket handshake check, not user authentication**; it does not replace TLS, cookie/session validation, or authorization.

### 3.1. Meaning of the Components

| Component | Role |
| --- | --- |
| HTTP `GET` | Method that initiates a WebSocket handshake over HTTP/1.1 |
| Request target `/ws` | Endpoint that the server permits to upgrade |
| `Upgrade: websocket` | Proposes switching to WebSocket |
| `Connection: Upgrade` | Indicates Upgrade is a connection-level option of HTTP/1.1 |
| `Sec-WebSocket-Key` | Client-side random nonce for the handshake |
| `Sec-WebSocket-Version: 13` | Protocol version standardized by RFC 6455 |
| `101 Switching Protocols` | Server agrees to upgrade |
| `Sec-WebSocket-Accept` | Proves the server recognizes the handshake rules |
| `Sec-WebSocket-Protocol` | Negotiated subprotocol, if any |
| `Sec-WebSocket-Extensions` | Negotiated extensions, if any |

**An HTTP 200 response is not a successful WebSocket handshake.** The client must verify the status and appropriate headers; `WebSocketClientProtocolHandler` handles this part.

### 3.2. States That Must Be Kept Separate

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TCP_ACTIVE: transport connected
    CONNECTING --> FAILED: connect failure
    TCP_ACTIVE --> TLS_HANDSHAKING: wss
    TCP_ACTIVE --> WS_HANDSHAKING: ws
    TLS_HANDSHAKING --> WS_HANDSHAKING: TLS success
    TLS_HANDSHAKING --> FAILED: TLS/cert failure
    WS_HANDSHAKING --> OPEN: HTTP 101 validated
    WS_HANDSHAKING --> FAILED: bad response/timeout
    OPEN --> CLOSING: Close frame sent/received
    OPEN --> FAILED: channel exception/unrecoverable error
    CLOSING --> CLOSED: close handshake/transport close
    FAILED --> CLOSED: cleanup
~~~

`channelActive` only reflects the transport. **Do not send a `TextWebSocketFrame` from the client inside `channelActive` if the WebSocket Upgrade has not completed**. The right place to send business frames is after the client handshake-complete event.

## 4. Roles of the Two Protocol Handlers

### 4.1. WebSocketServerProtocolHandler

Server-side responsibilities:

- Receives the HTTP Upgrade request for the configured WebSocket path.
- Uses Netty's WebSocket handshaker for the appropriate protocol version.
- Produces the handshake HTTP response and upgrades the connection.
- Provides the WebSocket frame codec.
- Emits a lifecycle event when the handshake succeeds.
- Handles certain control frames (e.g., Ping/Pong/Close) per contract and configuration.

It **does not automatically** route all HTTP endpoints, check permission to join a chat room, parse business JSON schemas, or broadcast messages.

### 4.2. WebSocketClientProtocolHandler

Client-side responsibilities:

- Initiates the HTTP Upgrade request once the transport is ready.
- Validates the handshake response against the sent request.
- Emits lifecycle events so the application knows when the WebSocket connection is usable.
- Provides the path for handling WebSocket frames after the handshake.
- Supports options such as subprotocol, extensions, max frame payload, and handshake timeout.

It **does not automatically** retry connects, create authentication tokens, buffer queued messages, or complete a business RPC future when the server returns data.

### 4.3. Quick Comparison

| Question | Server handler | Client handler |
| --- | --- | --- |
| Which side receives the Upgrade HTTP request? | Server | — |
| Which side sends the Upgrade HTTP request? | — | Client |
| Handshake completion event | `WebSocketServerProtocolHandler.HandshakeComplete` | `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE` |
| Path | `websocketPath` (e.g., `/ws`) | `webSocketUri` (e.g., `ws://localhost:9000/ws`) |
| Frame processing after handshake | Downstream application handler | Downstream application handler |
| Authenticates business users automatically? | No | No |
| Performs SLA heartbeats automatically? | No | No |
| Solves outbound queue/broadcast backpressure automatically? | No | No |

## 5. Server Pipeline: From HTTP to WebSocket

A common configuration:

~~~text
Inbound bytes
     |
     v
HttpServerCodec
     |
     v
HttpObjectAggregator(8192)
     |
     v
WebSocketServerProtocolHandler("/ws")
     |
     v
Utf8FrameValidator
     |
     v
WebSocketFrameAggregator(65536)
     |
     v
TextEchoHandler
     |
     v
HttpFallbackHandler (for non-upgrading HTTP requests)
~~~

### 5.1. Why Is HttpServerCodec Needed?

`HttpServerCodec` decodes the initial HTTP request so the WebSocket server protocol handler sees the HTTP handshake. Within the same codec handler, the outbound path initially encodes the HTTP 101 response. After Upgrade, Netty switches to processing WebSocket frames.

### 5.2. What Does HttpObjectAggregator Do?

`HttpObjectAggregator` provides a `FullHttpRequest` for the HTTP handshake phase. The `8192` limit in the example is the **HTTP body limit** being aggregated, not the WebSocket message limit. WebSocket messages after Upgrade require separate limits.

Some Netty pipelines/constructors support different handshake configurations, but the important rule is that the WebSocket protocol handler must receive valid HTTP objects rather than reading raw bytes and guessing headers.

### 5.3. WebSocketFrameAggregator Differs from HttpObjectAggregator

| Handler | What data does it combine? | When does it apply? |
| --- | --- | --- |
| `HttpObjectAggregator` | HTTP headers + HttpContent → FullHttpRequest | Before WebSocket Upgrade |
| `WebSocketFrameAggregator` | Text/Binary/Continuation fragments → complete message | After WebSocket Upgrade |
| `Utf8FrameValidator` | Validates UTF-8 of text messages, including fragments | On the WebSocket frame path |

Place `WebSocketFrameAggregator` after the protocol handler and before the application handler if business logic wants complete text/binary messages. If streaming WebSocket fragments, omit the aggregator and manage state/memory limits yourself.

### 5.4. Do Not Substitute HttpServerCodec and WebSocketFrameAggregator for Each Other

`HttpServerCodec` reads HTTP on the wire before Upgrade. `WebSocketFrameAggregator` receives **`WebSocketFrame` objects** and does not understand raw HTTP bytes. Adding only the frame aggregator will not perform a handshake, and adding only the HTTP codec will not decode WebSocket payloads after Upgrade.

## 6. WebSocket Frames: Not an Unstructured Byte Stream

WebSocket transmits **frames**; a message may span one or more frames.

| Netty frame class | Function | Notes |
| --- | --- | --- |
| `TextWebSocketFrame` | UTF-8 text message | Can be fragmented |
| `BinaryWebSocketFrame` | Binary message | Payload needs its own protocol schema |
| `ContinuationWebSocketFrame` | Continuation fragment of a message | Do not decode each fragment independently as a complete message |
| `PingWebSocketFrame` | Liveness control frame | Peer replies with Pong per protocol |
| `PongWebSocketFrame` | Ping response | May be consumed by the protocol handler |
| `CloseWebSocketFrame` | Request to close WebSocket | Contains status code/reason if present |

### 6.1. Frames and Messages Are Different

~~~text
Message: "Hello Netty"

Frame #1: TextWebSocketFrame(final=false, "Hello ")
Frame #2: ContinuationWebSocketFrame(final=true, "Netty")

WebSocketFrameAggregator:
  -> TextWebSocketFrame(final=true, "Hello Netty")
~~~

A text message can span multiple frames; similarly, a single TCP read may contain only part of a frame or multiple frames. The Netty frame decoder handles wire framing, while the frame aggregator handles **message fragmentation**.

### 6.2. Control Frames

Ping, Pong, and Close are **control frames**; they must not be fragmented under RFC 6455 and have their own payload limit (at most 125 bytes for control payloads). A Ping can be interleaved between fragments of a data message. Therefore, a business handler dealing with fragmentation must not ignore control flow or assume fragments always arrive consecutively without interruption.

### 6.3. Masking

WebSocket RFC 6455 requires client → server frames to be **masked**, while server → client frames are unmasked under standard protocol rules. Masking is neither encryption nor authentication. Netty's frame codecs handle this after the handshake; the application **does not XOR the payload itself**.

If a test writes `new TextWebSocketFrame("hello")` directly into an `EmbeddedChannel` at the object level, you are testing the business frame handler and **not testing masking on the wire**. To test masking/unmasking, tests must go through the WebSocket frame encoder/decoder or a real socket.

## 7. Complete Netty Server: WebSocket Echo Endpoint

The example below listens on `ws://127.0.0.1:9000/ws`, receives text messages, and replies with `echo:<message>`. The lesson chooses plaintext loopback for easy practice, not as an Internet deployment recommendation. In real environments, use `wss://` along with authentication and origin policies.

### 7.1. ServerTextHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

public final class ServerTextHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final int MAX_TEXT_BYTES = 16 * 1024;
    private boolean handshakeComplete;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {

        if (event instanceof
                WebSocketServerProtocolHandler.HandshakeComplete) {

            WebSocketServerProtocolHandler.HandshakeComplete done =
                (WebSocketServerProtocolHandler.HandshakeComplete) event;

            // This event arrives after a successful WebSocket handshake.
            handshakeComplete = true;

            // Log only controlled metadata.
            // Do not log cookies, Authorization, or raw payloads.
            System.out.println(
                "WebSocket OPEN, uri=" + done.requestUri());
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!handshakeComplete) {
            ctx.close();
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame =
                (TextWebSocketFrame) frame;

            if (textFrame.content().readableBytes()
                    > MAX_TEXT_BYTES) {
                ctx.writeAndFlush(
                    new CloseWebSocketFrame(
                        1009, "message too large"))
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            String text = textFrame.text();

            ctx.writeAndFlush(
                new TextWebSocketFrame("echo:" + text))
                .addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame) {
            // Protocol handler usually handles Ping and,
            // depending on config, drops Pong before reaching here.
            return;
        }

        // Demo supports text messages only.
        ctx.writeAndFlush(
            new CloseWebSocketFrame(1003, "text only"))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: classify error, record metrics, and use bounded logging.
        ctx.close();
    }
}
~~~

**Why does the handler only send text responses after HandshakeComplete?** Because `channelActive` may have fired as soon as TCP connected while the WebSocket HTTP Upgrade had not succeeded yet. Application state must follow protocol events, not rely on `ctx.channel().isActive()`.

**Why not release the frame manually?** `SimpleChannelInboundHandler<WebSocketFrame>` auto-releases inbound frames after `channelRead0` by default. Calling `frame.release()` additionally could cause a double-release. The new outbound `TextWebSocketFrame` is managed by the Netty pipeline after `writeAndFlush`.

### 7.2. HttpFallbackHandler.java

If the same server pipeline needs to handle HTTP requests that do not match `/ws`, add a fallback handler at the end. The demo returns HTTP 404 for non-WebSocket paths; a real REST app may have its own router.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;

import java.nio.charset.StandardCharsets;

public final class HttpFallbackHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        FullHttpResponse response =
            new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                HttpResponseStatus.NOT_FOUND,
                Unpooled.copiedBuffer(
                    "not found\n", StandardCharsets.UTF_8));

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");

        HttpUtil.setContentLength(
            response, response.content().readableBytes());

        ctx.writeAndFlush(response)
            .addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

Do not build authorization assuming "any request that skips the HTTP router is safe because the WebSocket protocol handler stands ahead of it." If a server exposes both HTTP and WebSocket endpoints on the same port, **middleware/auth/routing order** must be designed and tested for both paths.

### 7.3. WebSocketEchoServer.java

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
import io.netty.handler.codec.http.websocketx.*;

public final class WebSocketEchoServer {

    private static final int MAX_FRAME_BYTES = 64 * 1024;
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("http-aggregate",
                                    new HttpObjectAggregator(8192))
                                .addLast("ws-protocol",
                                    new WebSocketServerProtocolHandler(
                                        "/ws", null, false,
                                        MAX_FRAME_BYTES))
                                .addLast("utf8",
                                    new Utf8FrameValidator())
                                .addLast("ws-aggregate",
                                    new WebSocketFrameAggregator(
                                        MAX_MESSAGE_BYTES))
                                .addLast("business",
                                    new ServerTextHandler())
                                .addLast("http-fallback",
                                    new HttpFallbackHandler());
                        }
                    });

            Channel listener = bootstrap
                .bind("127.0.0.1", 9000)
                .sync() // Main thread, not EventLoop.
                .channel();

            System.out.println(
                "WebSocket endpoint ws://127.0.0.1:9000/ws");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Each TCP child Channel gets its own `ServerTextHandler` instance and its own `handshakeComplete` variable. **Do not** create a mutable `@Sharable` handler that stores shared ready/room-membership state across all connections.

### 7.4. Why Are There Two Size Limits?

- `MAX_FRAME_BYTES`: limits the payload of each individual WebSocket frame accepted by the protocol decoder.
- `MAX_MESSAGE_BYTES`: limits the total message size when fragments are assembled by `WebSocketFrameAggregator`.
- `MAX_TEXT_BYTES`: business policy of the echo endpoint, lower than the protocol limits.

A message composed of many small fragments can still be too large overall. If you only cap each frame, an attacker can send many small fragments to force the aggregator to hold memory. Conversely, the HTTP handshake body limit does not bound data after Upgrade.

### 7.5. Pipeline Over Time

~~~mermaid
flowchart TD
    A["TCP Channel active"] --> B["HttpServerCodec decodes Upgrade"]
    B --> C["WebSocketServerProtocolHandler validates handshake"]
    C --> D{"Handshake success?"}
    D -->|"No"| E["HTTP error / close"]
    D -->|"Yes"| F["HTTP 101 Switching Protocols"]
    F --> G["HandshakeComplete event"]
    G --> H["WebSocketFrame decode"]
    H --> I["Utf8FrameValidator"]
    I --> J["WebSocketFrameAggregator"]
    J --> K["ServerTextHandler: echo"]
~~~

Do not invoke the WebSocket business handler during the HTTP request phase merely because the URI equals `/ws`. The protocol handler must complete the Upgrade first.

## 8. Client Pipeline: WebSocketClientProtocolHandler

The example client sends the `"hello"` message **only after** receiving the handshake-complete event, waits for `"echo:hello"`, and then sends a Close frame.

### 8.1. WebSocketClientProtocolConfig

Netty 4.1 provides a builder to configure the client handler cleanly:

~~~java
import io.netty.handler.codec.http.websocketx.*;

WebSocketClientProtocolConfig wsConfig =
    WebSocketClientProtocolConfig.newBuilder()
        .webSocketUri("ws://127.0.0.1:9000/ws")
        .version(WebSocketVersion.V13)
        .allowExtensions(false)
        .maxFramePayloadLength(64 * 1024)
        .handshakeTimeoutMillis(5_000)
        .build();

WebSocketClientProtocolHandler protocol =
    new WebSocketClientProtocolHandler(wsConfig);
~~~

Properties can include subprotocols, custom headers, masking policy, and close handling; some APIs/overloads vary across Netty 4.1 minor versions. In production, **keep client→server masking compliant with the RFC** and do not disable validation just to connect to a non-compliant peer.

### 8.2. ClientFramesHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;

public final class ClientFramesHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private final CompletableFuture<String> result;
    private boolean handshakeComplete;
    private boolean sentRequest;

    public ClientFramesHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {

        if (event ==
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_COMPLETE) {

            if (handshakeComplete || sentRequest) {
                return;
            }

            handshakeComplete = true;
            sentRequest = true;

            // Do not send Text frame in channelActive.
            ctx.writeAndFlush(new TextWebSocketFrame("hello"))
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        fail(ctx, future.cause());
                    }
                });
            return;
        }

        if (event ==
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_TIMEOUT) {

            fail(ctx, new IllegalStateException(
                "WebSocket handshake timed out"));
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!handshakeComplete) {
            fail(ctx, new IllegalStateException(
                "Frame received before handshake"));
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            String response =
                ((TextWebSocketFrame) frame).text();

            if (!"echo:hello".equals(response)) {
                fail(ctx, new IllegalStateException(
                    "Unexpected WebSocket response"));
                return;
            }

            result.complete(response);

            // Start WebSocket close handshake.
            // Do not close the parent TCP Channel immediately.
            ctx.writeAndFlush(
                new CloseWebSocketFrame(1000, "done"))
                .addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame) {
            return;
        }

        fail(ctx, new IllegalStateException(
            "Unexpected frame type"));
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable cause) {
        result.completeExceptionally(
            cause == null
                ? new IllegalStateException("Unknown error")
                : cause);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (!result.isDone()) {
            result.completeExceptionally(
                new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

**The business future result and a closed connection are two different things.** `result.complete("echo:hello")` confirms the application response was received, after which the client starts the WebSocket close handshake; the parent TCP Channel may remain open until the peer replies with Close or the deadline expires.

To know whether the peer has replied to Close, observe the close event/`closeFuture()` and a deadline. The `main` example in the next section awaits `closeFuture()` with a timeout before force-closing.

### 8.3. WebSocketEchoClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.*;

import java.net.URI;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class WebSocketEchoClient {

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("ws://127.0.0.1:9000/ws");
        EventLoopGroup group = new NioEventLoopGroup(1);

        CompletableFuture<String> reply =
            new CompletableFuture<>();

        try {
            WebSocketClientProtocolConfig protocolConfig =
                WebSocketClientProtocolConfig.newBuilder()
                    .webSocketUri(uri)
                    .version(WebSocketVersion.V13)
                    .allowExtensions(false)
                    .maxFramePayloadLength(64 * 1024)
                    .handshakeTimeoutMillis(5_000)
                    .build();

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http", new HttpClientCodec())
                            .addLast("http-aggregate",
                                new HttpObjectAggregator(8192))
                            .addLast("ws-protocol",
                                new WebSocketClientProtocolHandler(
                                    protocolConfig))
                            .addLast("utf8",
                                new Utf8FrameValidator())
                            .addLast("ws-aggregate",
                                new WebSocketFrameAggregator(
                                    64 * 1024))
                            .addLast("app",
                                new ClientFramesHandler(reply));
                    }
                });

            ChannelFuture connecting =
                bootstrap.connect(
                    uri.getHost(), uri.getPort());

            connecting.addListener((ChannelFutureListener) f -> {
                if (!f.isSuccess()) {
                    reply.completeExceptionally(f.cause());
                }
                // Connect success does not send business frames.
            });

            Channel channel = connecting.channel();

            try {
                // Only block on the MAIN THREAD.
                String text = reply.get(
                    10, TimeUnit.SECONDS);

                System.out.println("Received: " + text);

                // Give peer a chance to complete close handshake.
                // Do not block the EventLoop.
                channel.closeFuture().await(
                    2, TimeUnit.SECONDS);
            } finally {
                channel.close();
            }
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### 8.4. Client Lifecycle

~~~text
Bootstrap.connect()
   |
   +-- connectFuture success: TCP connected
   |
   +-- WebSocketClientProtocolHandler sends HTTP GET Upgrade
   |
   +-- valid HTTP 101 response received
   |
   +-- HANDSHAKE_COMPLETE event
   |
   +-- ClientFramesHandler sends TextWebSocketFrame("hello")
   |
   +-- receives TextWebSocketFrame("echo:hello")
   |
   +-- completes result future
   |
   +-- sends CloseWebSocketFrame(1000)
   |
   +-- peer Close/transport close (or bounded forced cleanup)
~~~

If the connection or HTTP handshake fails, the caller future must fail; do not leave the caller waiting indefinitely. `WebSocketClientProtocolHandler` has a handshake timeout, but an **overall deadline** is still needed covering TCP connect, WebSocket handshake, and business response.

## 9. Testing with the Browser WebSocket API

A browser can connect to the demo server:

~~~javascript
const ws = new WebSocket("ws://127.0.0.1:9000/ws");

ws.addEventListener("open", () => {
  console.log("WebSocket handshake complete");
  ws.send("hello");
});

ws.addEventListener("message", event => {
  console.log("Received:", event.data);
});

ws.addEventListener("error", () => {
  console.warn("WebSocket error");
});

ws.addEventListener("close", event => {
  console.log("Closed:", event.code, event.reason);
});
~~~

**Security note:** A web application running over HTTPS normally needs `wss://` to avoid mixed-content/transport security problems. Browsers can automatically send Cookies per policy, but the JavaScript WebSocket API **does not allow setting arbitrary HTTP headers** like `Authorization` in the constructor. Therefore, browser WebSocket authentication typically requires a protected session cookie, a short-lived ticket mechanism, or another appropriate design; `Origin` must still be checked to prevent cross-site WebSocket hijacking.

## 10. TLS: From ws:// to wss://

`ws://` transmits unencrypted data over TCP; `wss://` runs WebSocket over TLS, followed by the HTTP Upgrade. For the client:

~~~text
TCP connected
   |
   v
TLS handshake / certificate + hostname verification
   |
   v
HTTP/1.1 Upgrade request
   |
   v
HTTP 101 handshake validated
   |
   v
WebSocket frames over TLS
~~~

### 10.1. Adding SslHandler on the Server

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

SslContext tlsServer = SslContextBuilder
    .forServer(certFile, privateKeyFile)
    .build();

// Inside child ChannelInitializer:
ch.pipeline().addLast(
    "tls", tlsServer.newHandler(ch.alloc()));

// Next come HttpServerCodec,
// HttpObjectAggregator, and WebSocketServerProtocolHandler.
~~~

`certFile` and `privateKeyFile` are PEM files managed per environment. Do not hardcode private keys in source code or logs.

### 10.2. Adding SslHandler on the Client

~~~java
import io.netty.handler.ssl.*;
import javax.net.ssl.SSLParameters;

SslContext tlsClient =
    SslContextBuilder.forClient().build();

// For URI wss://example.com/ws:
SslHandler ssl = tlsClient.newHandler(
    ch.alloc(), "example.com", 443);

SSLParameters params =
    ssl.engine().getSSLParameters();

params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ch.pipeline().addLast("tls", ssl);
// Then HttpClientCodec + WS client protocol handler.
~~~

The client needs appropriate trust roots/certificates, hostname verification against SANs, and must not use trust-all in production. **TLS handshake success does not mean the WebSocket Upgrade has succeeded**; the application still waits for the WebSocket handshake-complete event.

### 10.3. Reverse Proxies and Load Balancers

If TLS is terminated at a reverse proxy, the client→proxy connection is `wss://`, while proxy→Netty backend can be `ws://` or separate TLS. The proxy must allow HTTP Upgrade and keep long-lived connections open. Gateway/idle timeouts, maximum frame/connection durations, and long-lived socket load must be verified at every hop.

## 11. Ping/Pong: Heartbeats Are Not Business ACKs

RFC 6455 defines Ping/Pong control frames. In common configurations, Netty's WebSocket protocol handler may **automatically reply to Ping with Pong** and drop inbound Pongs by default. Consequently, the application handler may never receive these frames unless configured to allow them.

### 11.1. Protocol Ping/Pong vs. Application Heartbeat

~~~text
Protocol heartbeat:
  send Ping(payload="nonce")
  receive matching Pong within deadline

Application heartbeat:
  send Text frame {"type":"ping","requestId":"..."}
  receive Text frame {"type":"pong","requestId":"..."}
~~~

The two mechanisms are not identical. A protocol Pong confirms the peer processes control frames; it does not prove the backend/database is healthy. An application heartbeat can verify other logic, though it still needs deadlines, frequency limits, and protection against excessive load.

### 11.2. IdleStateHandler Only Emits Events

~~~java
ch.pipeline().addLast(
    "idle", new IdleStateHandler(0, 20, 0));
~~~

This handler **does not send Ping frames or close the WebSocket automatically**. It emits an `IdleStateEvent` when the configured threshold is reached; an application handler must listen for the event and send `PingWebSocketFrame`/track timeouts.

### 11.3. If the Application Needs to See Pongs

You must configure the WebSocket protocol handler **not to drop Pong frames**, according to the API/config version in use. Then check the Pong payload against the outstanding probe.

Do not read raw Ping/Pong in multiple handlers simultaneously without clear ownership; Netty may already have replied to or consumed control frames before the business handler sees them.

### 11.4. Do Not Spam Pings on Every Client

A server with 100,000 WebSocket connections pinging every second can generate a huge number of wakeups/frames. Use reasonable intervals, jitter/staggering, per-connection deadlines, bounded outstanding probes, and metrics for EventLoop lag/`isWritable()`. Ping future success only indicates a local write, **not that the peer returned a Pong**.

## 12. Close Handshake, Status Codes, and Timeouts

A normal WebSocket close per RFC 6455:

~~~text
Endpoint A                       Endpoint B
   |                                |
   +--- Close frame (1000) -------->|
   |<-------- Close frame ----------+
   |                                |
   +--- TCP/TLS close (after) ----->|
~~~

Common close status codes:

| Code | Meaning | Usage |
| --- | --- | --- |
| `1000` | Normal Closure | Clean closure |
| `1001` | Going Away | Peer leaving page / endpoint going away |
| `1002` | Protocol Error | Protocol violation |
| `1003` | Unsupported Data | Unsupported data type |
| `1007` | Invalid frame payload data | Invalid data, e.g., malformed UTF-8 |
| `1008` | Policy Violation | Policy violation |
| `1009` | Message Too Big | Message exceeds limit |
| `1011` | Internal Error | Server encountered an unexpected error |
| `1005`, `1006`, `1015` | Reserved/not sent on wire | Do not send as close status yourself |

`WebSocketServerProtocolHandler` can manage Close frames automatically depending on configuration. When the application sends `CloseWebSocketFrame` itself, it must understand that ownership passes to the outbound pipeline and a deadline is required to avoid waiting for the peer forever.

### 12.1. Closing TCP Does Not Replace a Close Frame

Calling `ctx.close()` directly closes the transport; it does not mean a proper WebSocket close handshake was performed. For severe errors or network failures, a hard close may be necessary. For normal shutdown, send a Close frame and give the peer a bounded window to respond.

### 12.2. Close Reason Must Not Be Too Long

A Close control frame has a maximum of 125 payload bytes; with a 2-byte status code, the reason is at most 123 bytes. Count UTF-8 bytes, not Java `String.length()`. Do not include sensitive details or stack traces in a Close reason.

### 12.3. Graceful Shutdown of a WebSocket Server

~~~mermaid
flowchart TD
    Begin["Shutdown requested"] --> Stop["Stop accepting new connections"]
    Stop --> Drain["Mark connections draining"]
    Drain --> CloseFrames["Send Close(1001) where appropriate"]
    CloseFrames --> Wait["Wait for peer close up to deadline"]
    Wait --> Force["Force close remaining Channels"]
    Force --> Tasks["Cancel tasks, release buffers"]
    Tasks --> Group["shutdownGracefully EventLoopGroups"]
~~~

With many clients, track active Channels with `ChannelGroup`, an overall deadline, close-code metrics, and cleanup of in-flight requests. Do not block the server EventLoop synchronously waiting for each client with `sync()`.

## 13. Fragmentation and Utf8FrameValidator

A WebSocket data message can be fragmented using `ContinuationWebSocketFrame`. If the business handler wants a complete message, `WebSocketFrameAggregator` helps assemble it.

### 13.1. Fragment Example

~~~java
TextWebSocketFrame first =
    new TextWebSocketFrame(false, 0, "Hel");

ContinuationWebSocketFrame last =
    new ContinuationWebSocketFrame(true, 0, "lo");
~~~

After the aggregator, the business handler can receive a complete `TextWebSocketFrame` containing `Hello`.

### 13.2. Do Not Arbitrarily Convert Individual Fragments to String

A UTF-8 character can be split across two frames. Decoding each fragment separately into a String can produce replacement characters or corrupted data. `Utf8FrameValidator` and an appropriate aggregator/message decoder ensure text is processed at valid boundaries.

### 13.3. Streaming Fragments

If handling a large file or binary message, you may want to stream frame by frame instead of aggregating. In that case, manage state yourself:

~~~text
FIRST BinaryWebSocketFrame
   |
   v
ContinuationWebSocketFrame(s)
   |
   v
FINAL ContinuationWebSocketFrame
   |
   +-- commit data / verify checksum / release resources
~~~

You must bound total message bytes, assembly time, and in-flight messages; a WebSocket connection preserves frame order, yet a business consumer must not hold payloads indefinitely just because the final fragment has not arrived.

## 14. Backpressure and Memory Management on WebSocket

WebSocket runs over TCP, so traffic is subject to socket limits, Netty outbound buffering, and the peer's reading speed. `Channel.isWritable()` reflects the state of **Netty's** outbound buffer/watermark, not proof that the peer application received the message.

### 14.1. Chat Broadcasts Easily Cause Congestion

Suppose a chat room has 1,000 connections. A single slow-reading client can cause its own Channel outbound queue to build up:

~~~text
Incoming chat message
    |
    +--> client A (fast): write completes
    |
    +--> client B (slow): pending bytes grow
    |
    +--> client C (disconnected): write fails
~~~

Per-Channel policies are needed: bounded pending queues, total byte caps, dropping/coalescing non-critical messages, pausing the producer, or disconnecting slow consumers per SLA.

### 14.2. ChannelGroup Does Not Solve Everything

`ChannelGroup.writeAndFlush(...)` is convenient for broadcasting, but you must manage payload ownership, rate limits, failure outcomes, and per-Channel queue capacity. When broadcasting a reference-counted message, understand the library's duplicate/retain mechanics; do not write a loop passing **the exact same ownership-transferred `ByteBuf`** to multiple Channels expecting it to stay alive.

An easily auditable pattern is creating **a separate outbound frame and ByteBuf per Channel** for small payloads, or using an immutable snapshot with bounded copies:

~~~java
String text = "announcement";

for (Channel target : selectedChannels) {
    if (!target.isActive() || !target.isWritable()) {
        // Skip/queue/close per policy.
        continue;
    }

    target.writeAndFlush(new TextWebSocketFrame(text))
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

`selectedChannels` is a placeholder list; production must cap queues and account for races between checking writability and performing the actual write. `isWritable()==true` is not an absolute guarantee it will remain writable.

### 14.3. EventLoop Must Not Run Blocking Work

Wrong:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    Thread.sleep(2000); // WRONG on EventLoop.
    database.save(frame.text()); // WRONG if blocking.
}
~~~

The right approach is to decode/validate quickly and offload heavy work to a bounded asynchronous service or executor. For async `ByteBuf`, copy or retain with a clear owner and release on success/failure/rejection/cancellation/timeout.

## 15. Reference Counting: WebSocketFrame Owns a ByteBuf

`WebSocketFrame` is a reference-counted holder of a payload `ByteBuf`. Example:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    ByteBuf content = frame.content();

    // Reading data inside the callback: valid.
    int bytes = content.readableBytes();
    String text = frame.text();
}
~~~

With default `SimpleChannelInboundHandler`, the inbound frame is auto-released after the callback.

### 15.1. Wrong: Holding the Frame After the Callback Without Retaining

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    executor.execute(() -> {
        // WRONG: frame may already have been auto-released.
        process(frame.content());
    });
}
~~~

### 15.2. Right: Copy the Payload When Small

~~~java
ByteBuf content = frame.content();
byte[] bytes = new byte[content.readableBytes()];

content.getBytes(content.readerIndex(), bytes);

// bytes does not depend on the inbound frame's refCnt.
// Pass to a bounded async queue.
~~~

### 15.3. Right: Retain with Explicit Ownership

~~~java
ByteBuf retained = frame.content().retainedDuplicate();

try {
    boundedExecutor.execute(() -> {
        try {
            consume(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
~~~

`consume`/`boundedExecutor` are placeholder components. If a task is cancelled **before starting**, the `finally` block inside the Runnable will not run; an external cleanup/cancellation ownership mechanism is needed. When the WebSocket Channel closes, also fail pending requests, cancel timers, and release buffers held in application queues.

### 15.4. Pong from Ping Has Separate Ownership

If replying to Ping manually:

~~~java
if (frame instanceof PingWebSocketFrame) {
    ctx.writeAndFlush(
        new PongWebSocketFrame(frame.content().retain()));
    return;
}
~~~

`retain()` is necessary when the inbound Ping payload is about to be auto-released while the outbound Pong shares the same buffer. However, if `WebSocketServerProtocolHandler` already handles Ping/Pong automatically, **do not add manual Pong reply logic again**, avoiding duplicate replies and broken ownership.

## 16. Authentication, Origin, and WebSocket Security

The WebSocket handshake is an HTTP request, but **`101 Switching Protocols` does not verify that a business user is authorized**.

### 16.1. Authenticate and Authorize Before Upgrade

A production pipeline may place an admission handler before the WebSocket protocol handler:

~~~text
HttpServerCodec
   |
HttpObjectAggregator
   |
Origin / session / rate-limit admission
   |
WebSocketServerProtocolHandler("/ws")
   |
WebSocket application handler
~~~

Inside the admission handler:

1. Validate Host/route matching the deployment.
2. Check Origin against an allowlist for browser sessions.
3. Verify the session cookie or supported credentials.
4. Check permission to use the endpoint, quotas, and connection limits.
5. Reject with an appropriate HTTP status **before emitting 101**.
6. If permitted, forward `FullHttpRequest` with accurate ownership.

### 16.2. Pattern for Forwarding FullHttpRequest Through an Admission Handler

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {

    if (!authorized(request)) {
        FullHttpResponse denied =
            new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                HttpResponseStatus.FORBIDDEN);

        HttpUtil.setContentLength(denied, 0);

        ctx.writeAndFlush(denied)
            .addListener(ChannelFutureListener.CLOSE);
        return;
    }

    // SimpleChannelInboundHandler will auto-release
    // the original reference after the callback; retain one reference
    // for the WebSocket protocol handler to take over.
    ctx.fireChannelRead(request.retain());
}
~~~

`authorized` is a placeholder method; it must implement the security policy properly without blocking the EventLoop. With `ChannelInboundHandlerAdapter` (which does not auto-release), ownership differs and you must take care not to over-retain.

### 16.3. Origin Does Not Replace Authentication

`Origin` helps prevent another website from abusing a user's browser/cookies to open a WebSocket connection to your service (cross-site WebSocket hijacking). However, non-browser clients can spoof/omit Origin, so it is **not an authentication method**.

Do not assume HTTP CORS response headers alone are enough to protect WebSocket; WebSocket handshakes and browser Origin policies follow different rules. Servers must actively verify Origin when relying on cookies/sessions.

### 16.4. Do Not Expose Sensitive Tokens in the URI

~~~text
ws://host/ws?token=<secret>
~~~

Tokens in query parameters risk being recorded in access logs, browser history/monitoring, proxy traces, or metrics. Consider secure cookies, short-lived tickets, and log redaction; do not print raw request URIs/Authorization/Cookies to the console as a health metric.

### 16.5. Security Headers and Message Validation

After Upgrade, WebSocket messages may contain untrusted JSON/binary/UTF-8. You must validate schema, size, nesting depth, rate, and authorization per command, prevent injection, and never allow a client to send a `"join room X"` message to grant itself privileges. TLS/masking/handshake do not replace these checks.

## 17. Subprotocols and Compression Extensions

A WebSocket transport can carry multiple **subprotocols** such as JSON text chat, a custom RPC framing, or a higher-level standard. A client can request:

~~~http
Sec-WebSocket-Protocol: chat.v2, chat.v1
~~~

The server selects one subprotocol it actually supports; the selection is announced in the handshake. On a Netty server, supported protocols can be passed to the constructor:

~~~java
new WebSocketServerProtocolHandler(
    "/ws",
    "chat.v2,chat.v1",
    false,
    64 * 1024);
~~~

For applications with multiple subprotocols, the business handler must use the **selected subprotocol** (reflected in the handshake event/appropriate API) to pick the message schema. Do not assume that because the client requested `chat.v2`, the server selected it.

### 17.1. Compression permessage-deflate

WebSocket extensions can negotiate compression (e.g., `permessage-deflate`). Netty provides handlers to support corresponding compression configuration, but you should not enable it casually:

- Compression increases CPU usage and can enable decompression bombs.
- You must cap the **decompressed data size**.
- Risk of compression side channels if mixing secret data with attacker-controlled input.
- Extension negotiation must align across client, server, and proxy.
- Do not flip RSV bits or compress payloads outside the protocol.

The demo **disables extensions** to keep the handshake and memory bounds clear before optimizing.

## 18. HTTP/1.1 Upgrade Is Not WebSocket over HTTP/2

`WebSocketServerProtocolHandler` in the examples serves the **HTTP/1.1 Upgrade** model. When an endpoint uses HTTP/2, WebSocket has its own mechanism—**Extended CONNECT** per RFC 8441—rather than the same GET Upgrade 101 path.

| Case | Basic mechanism |
| --- | --- |
| WebSocket over HTTP/1.1 | GET + Upgrade → 101 Switching Protocols |
| WebSocket over TLS HTTP/1.1 | TLS handshake → GET Upgrade → 101 |
| WebSocket over HTTP/2 | Extended CONNECT with `:protocol = websocket` if supported |
| Normal HTTP/2 | HEADERS/DATA streams, does not automatically create WebSocket |

Do not install `HttpServerCodec` and `WebSocketServerProtocolHandler("/ws")` directly onto an HTTP/2 stream expecting HTTP/1.1 Upgrade to work automatically. Use the stack/codecs/interop appropriate for HTTP/2 WebSocket mode and verify support in your Netty/proxy/browser versions.

## 19. Testing with EmbeddedChannel

`EmbeddedChannel` allows testing business handler state machines, `refCnt`, and outbound `WebSocketFrame` instances **without opening a real socket**. Object-level tests do not verify TLS or the HTTP Upgrade wire handshake, so supplement them with a byte-level test for the server protocol handler and socket integration tests.

### 19.1. Test Helpers

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ServerTextHandlerTest {

    private static EmbeddedChannel channel() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new ServerTextHandler());

        // Simulate server handshake success event.
        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws",
                new DefaultHttpHeaders(),
                null));

        return ch;
    }

    @Test
    void sendsTextEchoAfterHandshakeComplete() {
        EmbeddedChannel ch = channel();
        try {
            assertFalse(ch.writeInbound(
                new TextWebSocketFrame("hello")));

            TextWebSocketFrame outbound = ch.readOutbound();
            assertNotNull(outbound);

            try {
                assertEquals("echo:hello", outbound.text());
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void binaryInputGetsUnsupportedDataClose() {
        EmbeddedChannel ch = channel();
        try {
            assertFalse(ch.writeInbound(
                new BinaryWebSocketFrame(
                    io.netty.buffer.Unpooled.wrappedBuffer(
                        new byte[] {1, 2, 3}))));

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);

            try {
                assertEquals(1003, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedTextGetsMessageTooBigClose() {
        EmbeddedChannel ch = channel();
        try {
            String large = "x".repeat(16 * 1024 + 1);

            assertFalse(ch.writeInbound(
                new TextWebSocketFrame(large)));

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(1009, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

These tests fire the event into the handler **directly**; they verify post-handshake behavior, not the real handshake. `EmbeddedChannel.readOutbound()` transfers frame ownership to the test, so the test must `release()` the frame after asserting.

### 19.2. Testing a Fragmented Text Message

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentationTest {

    @Test
    void fragmentsAreAggregatedBeforeEcho() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(64),
            new ServerTextHandler());

        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws",
                new DefaultHttpHeaders(),
                null));

        try {
            assertFalse(ch.writeInbound(
                new TextWebSocketFrame(false, 0, "Hel")));

            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0, "lo")));

            TextWebSocketFrame response = ch.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:Hello", response.text());
            } finally {
                response.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Although input fragments arrive across two `writeInbound` calls, the business handler is invoked only when the aggregator sees the final fragment; Netty does not treat each fragment as an independent text message.

### 19.3. Testing Client Sends Frames Only After HandshakeComplete

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ClientFramesHandlerTest {

    @Test
    void waitsForHandshakeBeforeSendingHello() {
        CompletableFuture<String> result =
            new CompletableFuture<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ClientFramesHandler(result));

        try {
            assertNull(ch.readOutbound());

            ch.pipeline().fireUserEventTriggered(
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_COMPLETE);

            TextWebSocketFrame sent = ch.readOutbound();
            assertNotNull(sent);
            try {
                assertEquals("hello", sent.text());
            } finally {
                sent.release();
            }

            assertFalse(result.isDone());

            ch.writeInbound(
                new TextWebSocketFrame("echo:hello"));

            assertEquals("echo:hello", result.join());

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(1000, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closeBeforeHandshakeFailsCallerFuture() {
        CompletableFuture<String> result =
            new CompletableFuture<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ClientFramesHandler(result));

        try {
            assertNull(ch.readOutbound());
            ch.close();

            assertTrue(result.isCompletedExceptionally());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This client handler test **does not attach `WebSocketClientProtocolHandler`**, so it does not generate an actual HTTP GET handshake; the test intentionally fires lifecycle events to isolate the business handler's logic.

### 19.4. Byte-Level Server HTTP Upgrade Test

To test `WebSocketServerProtocolHandler` with the HTTP codec, feed raw HTTP request bytes into the pipeline:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebSocketUpgradeTest {

    @Test
    void validUpgradeRequestGetsStatus101() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new WebSocketServerProtocolHandler("/ws"),
            new ServerTextHandler());

        try {
            String handshake =
                "GET /ws HTTP/1.1\r\n"
                + "Host: localhost:9000\r\n"
                + "Upgrade: websocket\r\n"
                + "Connection: Upgrade\r\n"
                + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                + "Sec-WebSocket-Version: 13\r\n"
                + "\r\n";

            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer(
                    handshake, StandardCharsets.US_ASCII)));

            StringBuilder wire = new StringBuilder();
            for (;;) {
                ByteBuf bytes = ch.readOutbound();
                if (bytes == null) {
                    break;
                }

                try {
                    wire.append(bytes.toString(
                        StandardCharsets.US_ASCII));
                } finally {
                    bytes.release();
                }
            }

            String output = wire.toString()
                .toLowerCase(Locale.ROOT);

            assertTrue(output.startsWith(
                "http/1.1 101 switching protocols"));

            assertTrue(output.contains(
                "sec-websocket-accept: "
                    + "s3pplmbitxaq9kygzzhzrbk+xoo="));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This is an in-memory test for the HTTP/1.1 handshake request and `101` response; it does not yet verify post-upgrade masking, TLS, Origin/auth, or real browser connections. If handlers in another Netty minor version process outbound tasks asynchronously, run `EmbeddedChannel.runPendingTasks()` as needed before asserting.

## 20. Integration and End-to-End Test Matrix

| Scenario | What to verify |
| --- | --- |
| Valid `GET /ws` Upgrade | HTTP 101 and OPEN connection |
| GET different path | HTTP 404 / other HTTP route per router |
| Missing `Upgrade` or wrong version | Handshake rejected per protocol |
| Response 200 instead of 101 | Client does not treat as WebSocket ready |
| Handshake timeout | Future fails, Channel cleaned up |
| Client sends text before handshake | Business handler does not process premature frames |
| Short text frame | Echoes exact content |
| Binary frame on text-only service | Close 1003 |
| Text exceeding business limit | Close 1009 |
| Text fragment with UTF-8 split across frames | Validator/aggregator handles properly |
| Ping/Pong control frames | No duplicate Pong, correct deadlines |
| Close from client | Server replies with Close and closes |
| Close from server | Client replies, fails pending work |
| Client drops TCP without sending Close | Application cleans up properly |
| Slow receiver | Bounded outbound queue, no memory leak |
| Browser from disallowed Origin | Server rejects before 101 |
| Invalid/expired session credentials | Server rejects/closes per policy |
| Invalid TLS certificate | wss client fails before Upgrade |
| Proxy does not forward Upgrade | Client reports handshake failure |
| Concurrent connections | State/limits isolated per Channel |
| Chat broadcast to disconnected/slow clients | Correct ownership/backpressure |
| Compression extension enabled | Proper negotiation, decoded size limits |
| Server shutdown with many clients | Drain + Close deadline + cleanup |

These experiments require a socket/integration environment. Object-level `EmbeddedChannel` tests do not prove TLS, network behavior, or proxy interoperability.

## 21. Troubleshooting: Common Issues

| Symptom | Common cause | Verification/fix |
| --- | --- | --- |
| Client connects TCP but cannot send text | Frame sent before WS handshake completes | Wait for `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE` |
| HTTP 400 on Upgrade | Invalid headers/version/key or path mismatch | Check HTTP request, URI, and RFC 6455 fields |
| HTTP 404 for `/ws?token=...` | Handler route matches exact `/ws` while query changes it | Use proper path/profile; do not put tokens in query strings arbitrarily |
| HTTP 200 instead of 101 | Request went to HTTP handler instead of WS upgrade handler | Check pipeline order/routing |
| 101 but no WS frames received | Missing frame codec/business handler or broken pipeline upgrade | Inspect pipeline after handshake |
| Decoder exception after 101 | Continuing to send HTTP bytes instead of WebSocket frames | Only write `WebSocketFrame` after OPEN |
| Text message truncated | Handling fragmented frames as complete messages | Use `WebSocketFrameAggregator` or streaming state |
| Large message spikes RAM | Only per-frame limit or unbounded queues | Max frame + message + concurrent bytes |
| IllegalReferenceCountException | Inbound auto-released then used async | Copy/retain and release properly |
| Ping receives two Pongs | Protocol handler replies and application also replies | Only one owner for Ping responses |
| Pong not seen in business handler | Protocol handler drops Pong per config | Change policy if tracking is truly needed |
| IdleStateHandler does not close socket | No `userEventTriggered` policy | Write heartbeat/close handler |
| Client sends Close but TCP stays open | Unresponsive peer, missing close deadline | Timeout then force close |
| Browser handshake rejected | Origin/auth/cookie/gateway policy | Distinguish 401/403/handshake errors |
| Browser works over http:// but fails over https:// | Using ws:// from a secure origin | Switch to wss:// and configure TLS |
| wss handshake fails | Certificate/trust/hostname mismatch | Verify SAN, CA, trust store |
| Proxy closes WebSocket after 60 seconds | Intermediary idle timeout | Proxy config / heartbeat interval |
| EventLoop lag | Blocking JSON/DB/file I/O inside handler | Bounded offload, profile |
| Broadcast causes memory leak | Reusing reference-counted frame with wrong ownership | Per-channel frame/copy/retain with audit |
| HTTP/2 WebSocket fails Upgrade | RFC 8441 uses Extended CONNECT | Use the proper HTTP/2 WebSocket stack |
| Connection OPEN but backend sends no messages | WebSocket handshake only confirms protocol | Add business timeouts, metrics |
| subprotocol mismatch | Client/server require different protocols | Check `Sec-WebSocket-Protocol` negotiation |

## 22. Hands-On Exercises

**Exercise A — Handshake.** Write a raw HTTP Upgrade request per RFC 6455 and explain the meaning of `Sec-WebSocket-Key`, `101`, and `Sec-WebSocket-Accept`. Why is this handshake not authentication?

**Exercise B — Lifecycle.** Use `EmbeddedChannel` to verify that a business handler does not send `TextWebSocketFrame` on `channelActive` alone. Verify outbound text appears only after `HANDSHAKE_COMPLETE`.

**Exercise C — Server.** Run `WebSocketEchoServer` and connect with a browser or Netty client. Trace TCP connect → HTTP Upgrade → Text echo → Close handshake.

**Exercise D — Frame Fragmentation.** Inject a non-final Text fragment and a final Continuation fragment. Verify the handler only receives the complete message after the aggregator.

**Exercise E — Payload Limits.** Send 1 KiB, 16 KiB, and 17 KiB text payloads. Observe how the HTTP body limit differs from WebSocket frame/message limits.

**Exercise F — Binary.** Extend the business handler to support `BinaryWebSocketFrame` with a 4-byte type + payload schema. Define byte order, max payload, and error responses yourself.

**Exercise G — Close.** Client sends Close 1000. What should the server return? Add a 2-second deadline then force close if the peer does not respond. Verify cleanup.

**Exercise H — Ping/Pong.** Add a heartbeat with a nonce and timeout. Ensure the protocol handler and business handler do not send duplicate Pongs; measure the duration from Ping to matching-nonce Pong.

**Exercise I — TLS.** Switch the server to `wss://` using a test certificate with a valid SAN. Enable client trust store and hostname verification. Test that a mismatch fails before HTTP Upgrade.

**Exercise J — Security.** Add an Origin allowlist and session authentication middleware before `WebSocketServerProtocolHandler`; write a test verifying unauthorized handshakes do not return 101.

**Exercise K — Broadcast.** Create a chat room with multiple Channels; broadcast messages to clients. Design bounded outbound buffers, disconnect cleanup, and slow-consumer tests.

**Exercise L — Concurrency.** With 1,000 WebSockets sharing an EventLoopGroup, one handler makes a 3-second blocking DB call. Explain the impact on Ping/Pong, reads/writes, and close deadlines; design an async offload.

**Exercise M — Extension.** Enable `permessage-deflate` in a test environment; measure compression ratio, CPU, memory, and decompressed size limits.

**Exercise N — HTTP/2.** Compare RFC 6455 HTTP/1.1 Upgrade with RFC 8441 Extended CONNECT. Why not copy the `HttpServerCodec` pipeline directly onto an HTTP/2 stream?

## 23. Review Checklist for WebSocket Protocol Handlers

- [ ] Distinguish TCP active / TLS success from WebSocket handshake complete.
- [ ] Server HTTP pipeline has HTTP codec and WebSocket server protocol handler in the right order.
- [ ] Client waits for the handshake event and does not send business frames from `channelActive`.
- [ ] Successful HTTP Upgrade is verified by `101` and valid headers.
- [ ] URI route `/ws` has a clear match policy; query strings are not used to store secrets.
- [ ] Handshake timeout and overall business request deadline are configured.
- [ ] Server authenticates sessions, checks Origin/Host, and enforces quotas before Upgrade.
- [ ] WSS uses proper certificate/trust/hostname validation.
- [ ] Each Channel has isolated business state, or shared state is synchronized per contract.
- [ ] Business logic handles Text/Binary and protocol errors per schema.
- [ ] Fragmentation is supported via a frame aggregator or stateful streaming.
- [ ] UTF-8 text is validated rather than decoding individual fragments across boundaries.
- [ ] Per-frame, per-message, per-connection, and total concurrency limits exist.
- [ ] Ping/Pong has a single owner with no double responses.
- [ ] `IdleStateHandler` only emits events; the app provides heartbeat/close policy.
- [ ] Close frame codes/reasons are valid; reserved status codes are not sent.
- [ ] Close handshake has a timeout and forced cleanup.
- [ ] Channel inactive/exception paths fail pending futures and cancel timers.
- [ ] EventLoop is never blocked for DB/file/large JSON work.
- [ ] Outbound `isWritable()` has backpressure/bounded queues.
- [ ] `SimpleChannelInboundHandler` frame auto-release is understood and respected.
- [ ] Retained `ByteBuf`s are released on success/error/rejection/cancellation/close.
- [ ] Broadcasts do not reuse the same reference-counted frame with broken ownership.
- [ ] Subprotocols and compression extensions are negotiated explicitly.
- [ ] HTTP/2 WebSocket has a separate Extended CONNECT path if used.
- [ ] EmbeddedChannel unit tests cover handlers, frame fragmentation, and close/error cases.
- [ ] Integration tests cover HTTP Upgrade/wss/Origin/proxy and many concurrent connections.
- [ ] Metrics distinguish TCP/TLS/WS handshakes, frame errors, and business latency.

## 24. References

- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455) — HTTP Upgrade handshake, frames, masking, fragmentation, Ping/Pong, and Close.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441) — HTTP/2 Extended CONNECT.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods/statuses/headers, including 101.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 request/response framing and Upgrade context.
- [Netty WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html) — server handshake and server events.
- [Netty WebSocketClientProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolHandler.html) — client handshake and client events.
- [Netty WebSocketClientProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolConfig.html) — URI/timeout/frames/subprotocol configuration.
- [Netty WebSocketServerProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html) — server-side handshake/close options.
- [Netty WebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrame.html) — parent type for frames.
- [Netty WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html) — assembles fragmented frames.
- [Netty Utf8FrameValidator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/Utf8FrameValidator.html) — validates UTF-8 text messages.
- [Netty HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html) — server HTTP/1.1 codec before upgrade.
- [Netty HttpClientCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpClientCodec.html) — client HTTP/1.1 codec before upgrade.
- [Netty HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html) — receives `FullHttpRequest` during handshake.
- [Netty SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — wss TLS handshake and lifecycle.
- [Netty IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — I/O idle events.
- [Netty EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit testing frame handlers/handshake.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — retain/release and ownership.

**Conclusion:** `WebSocketServerProtocolHandler` and `WebSocketClientProtocolHandler` automate key parts of the HTTP/1.1 WebSocket handshake, but the application must wait for **handshake complete** before sending business frames. After Upgrade, the pipeline processes `WebSocketFrame` instead of HTTP requests; you may need `WebSocketFrameAggregator`, UTF-8 validation, Ping/Pong/Close policies, TLS `wss://`, Origin/session authentication, size limits, backpressure, and proper reference counting. Examples in this lesson illustrate Netty 4.x; specialist Content QA, builds, and integration tests belong to subsequent steps in the workflow.
