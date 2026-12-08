# Modifying the Pipeline After Protocol Upgrade

WebSocket starts from an HTTP/1.1 request, but once the **Upgrade** succeeds, subsequent bytes on the same TCP connection **are no longer HTTP messages**. They become WebSocket frames: text, binary, continuation, ping, pong, and close. If the Netty pipeline continues using the HTTP decoder as before, incoming data will be misinterpreted; if the application removes the HTTP codec too early, the server cannot produce the `101 Switching Protocols` response. A protocol upgrade is therefore not merely an HTTP response—it is also a **state transition point of the `ChannelPipeline`**.

In Netty 4.x, `WebSocketServerProtocolHandler` typically handles the HTTP/1.1 → WebSocket handshake and coordinates replacing/removing the required HTTP codecs. Application code must distinguish what Netty already manages from **application-added HTTP-only handlers**, which may need to be removed after the handshake; at the same time, it must activate WebSocket-specific handlers, manage `ByteBuf`, and prevent asynchronous callbacks from mistakenly writing onto a Channel whose protocol state has changed.

This lesson belongs to the **WebSocket** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module aims to build asynchronous network clients/servers with Netty, understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports, while managing ByteBuf, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. The direct topic of this lesson is **modifying the Pipeline after protocol upgrade**, not merely building an echo server: we will examine pipeline transition ordering, handshake events, differences between HTTP objects and WebSocket frames, how to add/remove handlers safely, and how to test state transitions.

## 1. One TCP Connection, Two Protocol Phases

Standard WebSocket over HTTP/1.1 begins with a request intending to upgrade; the server validates the request and sends `101 Switching Protocols`. Once the handshake completes, the same TCP socket switches to bidirectional WebSocket framing.

~~~text
Client                                         Netty server
  |                                                 |
  |--- GET /ws HTTP/1.1 ---------------------------->|
  |    Upgrade: websocket                            |
  |    Connection: Upgrade                           |
  |    Sec-WebSocket-Key: ...                        |
  |    Sec-WebSocket-Version: 13                     |
  |                                                 |
  |       Validate handshake / auth / origin        |
  |       Send HTTP 101 response                    |
  |       Switch HTTP pipeline to WebSocket framing |
  |                                                 |
  |<-- HTTP/1.1 101 Switching Protocols ------------|
  |    Upgrade: websocket                            |
  |    Connection: Upgrade                           |
  |    Sec-WebSocket-Accept: ...                     |
  |                                                 |
  |--- masked WebSocket Text frame ----------------->|
  |<-- unmasked WebSocket Text frame ----------------|
  |--- Ping / Binary / Continuation / Close -------->|
  |                                                 |
~~~

This is the **HTTP/1.1 Upgrade** described in this lesson. WebSocket over HTTP/2 has its own extended CONNECT mechanism and is not implemented by blindly applying the HTTP/1.1 `HttpServerCodec + WebSocketServerProtocolHandler` chain.

### What Changes and What Does Not Change

| Component | Before handshake | After handshake |
|---|---|---|
| TCP socket | Connecting | **The exact same socket**, no new TCP connection created |
| `Channel` | Server's child `SocketChannel` | **The same Channel**, lifecycle continues |
| `EventLoop` | Processes inbound/outbound HTTP | Continues processing WebSocket frames on the same EventLoop |
| Inbound framing | HTTP request line, headers, body | WebSocket opcode, FIN, mask, payload length |
| Application data | `HttpRequest`, `HttpContent`, `FullHttpRequest` | `WebSocketFrame` and its subclasses |
| Outbound framing | HTTP response encoder | WebSocket frame encoder |
| HTTP-specific handlers | Needed for the Upgrade request | Usually no longer needed after upgrade |
| WS-specific handlers | Have no frames to process yet | Handle text, binary, control frames |
| Connection metadata | URI, headers, Origin, auth context | Verified session; do not re-read HTTP headers per frame |

**WebSocket upgrade does not create a new Channel.** Therefore all attributes, timeouts, pending tasks, and shared handlers remain tied to the same connection lifecycle. However, the application must know whether a Channel is currently in HTTP state, handshaking, or already WebSocket.

## 2. Reading the HTTP Upgrade Request Correctly

Client handshake example:

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test

~~~

The server responds if the request is valid, the path is supported, and security policies are satisfied:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

`Sec-WebSocket-Accept` in the example is the standard response value for the example key above, not a login token. Browsers generate `Sec-WebSocket-Key` themselves; the server should not confuse a handshake key with proof of user authentication.

Things to check:

- The HTTP/1.1 handshake method is normally `GET`.
- `Upgrade: websocket` and the `Upgrade` token in the `Connection` header must be valid.
- `Sec-WebSocket-Version: 13` per the widely used WebSocket protocol.
- `Sec-WebSocket-Key` must be validated and used to compute `Sec-WebSocket-Accept`.
- Path, Origin, cookies, tokens, user permissions, and subprotocol must follow application policy.
- The server only sends `101` **after** deciding to accept the handshake.
- If invalid, return an appropriate HTTP error or close; **do not** switch the Channel to processing WebSocket frames.

### The Upgrade Response Must Pass Through the HTTP Encoder

This is why you must not "immediately remove `HttpServerCodec` as soon as you see the `Upgrade` header." HTTP `101` still needs to be encoded and flushed. Netty's handshaker knows how to coordinate write/flush and codec swapping, even in cases where the bytes of the first frame arrive very close to the end of the HTTP request.

If you manually remove `HttpServerCodec`/`HttpResponseEncoder` before sending `101`, the outbound response may fail to serialize properly. If you remove the decoder before `FullHttpRequest` finishes processing, remaining bytes may be lost or misclassified.

## 3. Pipeline Before and After Handshake

Before upgrade, an HTTP/1.1 server uses a pipeline similar to:

~~~text
Inbound TCP
    |
    v
+---------------------------------------+
| SslHandler (if wss://)                |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpServerCodec                       |
| HTTP request decoder / response enc.  |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpObjectAggregator                  |
| Aggregates into bounded FullHttpReq   |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpHandshakeGuard (application)      |
| Method/path/origin/auth policy        |
+---------------------------------------+
    |
    v
+---------------------------------------+
| WebSocketServerProtocolHandler        |
| HTTP Upgrade handshake management     |
+---------------------------------------+
    |
    v
+---------------------------------------+
| WebSocketSessionHandler               |
| Activates WS-specific handlers        |
+---------------------------------------+
~~~

After the handshake succeeds, Netty switches the necessary framing components to WebSocket. At the same time, the application can remove HTTP-only handlers and add handlers focused on WebSocket frames:

~~~text
Inbound TCP, AFTER 101
    |
    v
+----------------------------------+
| SslHandler (if wss://)           |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketFrameDecoder (*)        |
| WebSocketFrameEncoder (*)        |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketServerProtocolHandler   |
| Or remaining internal handlers   |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketFrameAggregator         |
| Assembles fragmented data msg    |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketSessionHandler          |
| Text/Binary/control + business   |
+----------------------------------+

(*) Exact positions, names, and how codecs are replaced/removed
    depend on the Netty version, handler setup, and handshake.
~~~

**The post-upgrade diagram is a responsibility model, not an exact list of every handler name across all Netty 4.x releases.** When using `WebSocketServerProtocolHandler`, do not assume which HTTP codecs always remain or are always removed and try to remove them again. Use `pipeline.names()`/`pipeline.context(...)` to observe the running version and let Netty's handshaker manage protocol codecs.

### Is a Handler Inbound, Outbound, or Both?

- Inbound data flows head → tail in handler order.
- Outbound writes flow backward from the caller's `ctx.write(...)` position toward head.
- `WebSocketFrameEncoder` must sit on the outbound path before bytes go out to TCP.
- `WebSocketFrameDecoder` must receive inbound bytes before the business handler reads `WebSocketFrame`.
- `SslHandler` sits at the transport end so inbound decrypts before parsing and outbound encrypts before socket write.
- A custom HTTP guard may be harmless if it passes through non-HTTP objects, but if it hard-casts to `FullHttpRequest` after upgrade it will throw errors.

Do not manually add `WebSocketFrameDecoder` to a pipeline already managed by `WebSocketServerProtocolHandler`, unless you intentionally implement low-level handshaking and know the exact codecs present. Two `WebSocketFrameDecoder` instances in series do not equal "decoding twice safely."

## 4. Three Ways to Organize Pipeline Switching

There are three common styles:

| Approach | Who performs handshake/codec switch? | When appropriate |
|---|---|---|
| `WebSocketServerProtocolHandler` | Netty manages the protocol part | Recommended for standard HTTP/1.1 WebSocket |
| `WebSocketServerHandshakerFactory` and handshaker | Application orchestrates the handshaker API | Needs multiple routes/subprotocols or deep custom policy |
| Custom HTTP Upgrade/WS frame codec | Application manages everything itself | Rarely needed; high protocol and security bug risk |

**Do not mix approaches 1 and 2 on the same Channel** by manually calling `handshaker.handshake(...)` while also letting `WebSocketServerProtocolHandler` receive the same request. That can emit two HTTP 101 responses, double-remove codecs, or create conflicting state.

In this lesson, the main example uses `WebSocketServerProtocolHandler` and only modifies **application handlers** when the handshake completes.

## 5. What Does WebSocketServerProtocolHandler Do?

Netty provides `io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler` to handle the underlying mechanics:

- Receives HTTP handshake requests at the specified WebSocket path.
- Validates protocol handshake fields and uses the corresponding handshaker.
- Writes the HTTP upgrade response or handshake error per contract.
- Coordinates switching the pipeline from HTTP codecs to WebSocket framing.
- Handles certain control frames such as Close/Ping/Pong depending on configuration.
- Emits an event notifying downstream handlers of handshake completion.

Example:

~~~java
pipeline.addLast(
        "wsProtocol",
        new WebSocketServerProtocolHandler(
                "/ws",        // WebSocket endpoint
                null,         // No subprotocol required
                false,        // Do not negotiate extensions in demo
                16 * 1024));  // max frame payload
~~~

Constructors/config builders vary across Netty 4.x minor versions, so keep your dependency version consistent. The `maxFramePayloadLength` field limits **a single frame**, and does not automatically limit **an entire message fragmented across multiple frames**.

### HandshakeComplete Event

Netty can signal handshake completion via:

- `WebSocketServerProtocolHandler.HandshakeComplete`, carrying request URI, request headers, and selected subprotocol.
- `WebSocketServerProtocolHandler.ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` in supporting APIs/versions.

In a downstream handler:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) throws Exception {

    if (event instanceof
            WebSocketServerProtocolHandler.HandshakeComplete) {
        // Handshake has completed.
        activateWebSocketSession(ctx);
    }

    ctx.fireUserEventTriggered(event);
}
~~~

This event **differs** from inbound `channelRead(...)`: it is a user event, not a `TextWebSocketFrame` or `FullHttpRequest`. Handlers that do not override `userEventTriggered` still pass the event down the pipeline by default.

Because some configurations may emit multiple event forms, make the transition **idempotent**: being called again must not insert a second aggregator or remove an already-removed HTTP handler.

## 6. Why Not Remove HTTP Handlers Before Handshake Success?

A request can fail at many points:

- Wrong path/method or missing Upgrade headers.
- Unsupported `Sec-WebSocket-Version`.
- Origin not in allowlist.
- Authentication or authorization failure.
- Session quota reached.
- Handshake timeout.
- Client closes the Channel before HTTP 101 is flushed.

If you remove HTTP decoder/encoder merely upon seeing `Upgrade` in headers, these requests lose the ability to return proper HTTP error responses. If you prematurely switch to WebSocket app state before the handshake finishes, the application may receive invalid frames or corrupt a request still sitting in the HTTP aggregator.

~~~text
HTTP request
     |
     v
Validate method/path/header/policy
     |
     +-- reject --> HTTP 4xx/5xx -> close/drain -> CLEANUP
     |
     v
Netty handshaker constructs 101
     |
     v
Successful handshake / pipeline transition
     |
     v
User event HANDSHAKE_COMPLETE
     |
     v
Remove HTTP-only app handlers / add WS handlers
     |
     v
ACTIVE WEBSOCKET SESSION
~~~

**Do not rely on a "after 100 ms" timer to switch the pipeline.** The upgrade depends on the actual handshake event, not estimated time or byte counts read.

## 7. Distinguishing HTTP-Only and Connection-Wide Handlers

Not every handler standing before the WebSocket protocol handler must be removed.

| Handler | After handshake | Notes |
|---|---|---|
| `SslHandler` | Keep | `wss://` uses TLS both before and after handshake |
| Connection-level metrics/tracing | Usually keep | If capable of handling both HTTP and WS frames |
| Global connection quota/idle tracking | Usually keep | Resource accounting is needed across the entire Channel lifecycle |
| HTTP request authentication/Origin guard | Can remove | Only receives HTTP requests; no HTTP messages arrive after upgrade |
| HTTP request body aggregator | Usually managed by handshaker/Netty | Do not manually remove by name if Netty already manages it |
| HTTP routing/REST handler | Remove or isolate by path | No more HTTP REST on the upgraded socket |
| WebSocket frame decoder/encoder | Must be present per protocol | Usually installed automatically by the handshaker |
| `WebSocketFrameAggregator` | Add if assembling fragments | With a max message length |
| WebSocket UTF-8 validator | Add/configure if needed | Prevents invalid UTF-8 text and validation bypass |
| WS application handler | Keep/activate | Receives Text/Binary/Close/Ping/Pong depending on pipeline |
| Authenticated session context | Keep | Stores only verified principal, never taken from user-supplied text |

Example of a custom application HTTP request logging handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.FullHttpRequest;

final class HttpOnlyObserver extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {

        if (msg instanceof FullHttpRequest request) {
            // Only record normalized metrics/paths, never log tokens/cookies.
            // Production uses a logger that does not block the EventLoop.
            String method = request.method().name();
            String uri = request.uri();
        }

        // Do not hard-cast Object to HttpRequest.
        // Forward ownership to the next handler.
        ctx.fireChannelRead(msg);
    }
}
~~~

The handler above passes through non-HTTP messages as well, so it will not break the pipeline if removed late. However, keeping an HTTP-only observer forever after upgrade yields no benefit, adds overhead, and can introduce bugs as logic evolves later. Therefore we remove it once the handshake succeeds.

## 8. Netty 4.x Example: Swapping the Application Pipeline via Handshake Event

Example design:

- Before handshake: HTTP codec + aggregator + HTTP-only observer + `WebSocketServerProtocolHandler` + session handler.
- After successful handshake: Netty has coordinated the WebSocket protocol codecs; `WebSocketSessionHandler` removes the HTTP-only observer and adds `WebSocketFrameAggregator` immediately before itself.
- The session handler only processes WebSocket frames **after** confirming the upgraded state.
- Inbound `ByteBuf` is auto-released by `SimpleChannelInboundHandler`.
- Text and binary echo are size-bounded and do not buffer unbounded payloads.
- Control frames are handled either by the upstream protocol handler or at the session handler depending on configuration.

The example uses Java 17 and Netty 4.x. Code is split into classes for clarity; in a real project, organize imports and packages appropriately.

### 8.1. Session Handler Detecting State Transition

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;

public final class WebSocketSessionHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    static final AttributeKey<Boolean> UPGRADED =
            AttributeKey.valueOf("demo.ws.upgraded");

    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final int MAX_ECHO_BYTES = 8 * 1024;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof
                WebSocketServerProtocolHandler.HandshakeComplete) {
            onHandshakeComplete(ctx);
        } else if (event ==
                WebSocketServerProtocolHandler.ServerHandshakeStateEvent
                        .HANDSHAKE_COMPLETE) {
            // Some Netty 4.x APIs emit the enum event.
            onHandshakeComplete(ctx);
        }

        ctx.fireUserEventTriggered(event);
    }

    private void onHandshakeComplete(ChannelHandlerContext ctx) {

        if (Boolean.TRUE.equals(
                ctx.channel().attr(UPGRADED).get())) {
            return; // Idempotent if multiple equivalent events arrive.
        }

        // Callback and pipeline mutation run on the Channel EventLoop.
        ChannelPipeline pipeline = ctx.pipeline();

        if (pipeline.context("httpOnly") != null) {
            pipeline.remove("httpOnly");
        }

        if (pipeline.context("wsAggregate") == null) {
            pipeline.addBefore(
                    ctx.name(),
                    "wsAggregate",
                    new WebSocketFrameAggregator(MAX_MESSAGE_BYTES));
        }

        ctx.channel().attr(UPGRADED).set(Boolean.TRUE);

        // Only here mark the session ACTIVE and run WS-specific
        // business initialization if authentication passed.
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!Boolean.TRUE.equals(
                ctx.channel().attr(UPGRADED).get())) {
            ctx.close();
            return;
        }

        if (frame instanceof TextWebSocketFrame text) {
            String message = text.text();
            byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);

            if (utf8.length > MAX_ECHO_BYTES) {
                closeTooLarge(ctx);
                return;
            }

            ctx.writeAndFlush(
                    new TextWebSocketFrame("echo:" + message))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof BinaryWebSocketFrame binary) {
            ByteBuf content = binary.content();

            if (content.readableBytes() > MAX_ECHO_BYTES) {
                closeTooLarge(ctx);
                return;
            }

            // Outbound view holds its own reference; inbound will be
            // auto-released by SimpleChannelInboundHandler.
            ctx.writeAndFlush(new BinaryWebSocketFrame(
                    content.retainedDuplicate()))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame ping) {
            ctx.writeAndFlush(new PongWebSocketFrame(
                    ping.content().retainedDuplicate()))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PongWebSocketFrame) {
            // If not consumed by protocol handler, update heartbeat.
            return;
        }

        if (frame instanceof CloseWebSocketFrame) {
            // Protocol handler usually handles close handshake earlier.
            ctx.close();
            return;
        }

        // Do not silently accept unexpected frames.
        // Continuation frames are already handled by wsAggregate.
        ctx.close();
    }

    private static void closeTooLarge(ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1009, "message too large"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        // Clean up timers, application queues, subscriptions, and quota leases
        // if any; do not retain session after disconnect.
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: classify error, log sampled metadata.
        // Do not log credentials or full payloads.
        ctx.close();
    }
}
~~~

The key lies in `onHandshakeComplete`, **not** in an arbitrary `pipeline.replace(...)` call made the moment HTTP Upgrade headers are seen. Because `WebSocketServerProtocolHandler` orchestrates the handshake, the application only removes `httpOnly` and inserts `wsAggregate` at the exact right moment.

### Why Add the Aggregator with addBefore(ctx.name(), ...)?

`WebSocketFrameAggregator` must see fragmented data frames **before** `WebSocketSessionHandler` receives them. Since the current handler is named `ctx.name()`, using:

~~~java
pipeline.addBefore(
        ctx.name(),
        "wsAggregate",
        new WebSocketFrameAggregator(64 * 1024));
~~~

Produces conceptually:

~~~text
WebSocket frame decoder
        |
        v
WebSocketFrameAggregator
        |
        v
WebSocketSessionHandler
~~~

If you add the aggregator **after** the session handler, the session handler still sees individual `ContinuationWebSocketFrame` chunks; the aggregator does no good for business logic ahead of it.

### Why Check Context Before Removing?

`pipeline.remove("httpOnly")` throws an exception if the handler name does not exist. A handshake event might be processed twice due to different event APIs, or code might modify the pipeline in another branch. The pattern:

~~~java
if (pipeline.context("httpOnly") != null) {
    pipeline.remove("httpOnly");
}
~~~

reduces the risk of removing twice. However, check-then-remove is only sufficient when all mutations run on the same Channel EventLoop. If multiple non-EventLoop threads mutate the pipeline, the application must designate a single mutation owner and schedule via `ctx.executor().execute(...)`.

### Why Use AttributeKey for Upgraded State?

`AttributeKey<Boolean>` attaches state to the `Channel`, which is useful if multiple handlers need to check whether the session has upgraded. It is not authentication state. A connection with `UPGRADED=true` does not mean the user has been verified.

In this code, the handler is also not annotated `@Sharable`. Sharing one instance with mutable session state across multiple Channels invites races and data leaks. Create a fresh handler per connection or share only completely stateless handlers.

## 9. Building ServerBootstrap and the Initial HTTP Pipeline

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WebSocketUpgradeServer {
    private WebSocketUpgradeServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {

                            ChannelPipeline p = ch.pipeline();

                            // Demo uses ws:// on loopback.
                            // For wss://, place SslHandler BEFORE HTTP codec.
                            p.addLast("httpCodec", new HttpServerCodec(
                                    4096, 8192, 8192));

                            p.addLast("httpAggregate",
                                    new HttpObjectAggregator(8192));

                            // Custom application HTTP-only handler:
                            p.addLast("httpOnly",
                                    new HttpOnlyObserver());

                            p.addLast("wsProtocol",
                                    new WebSocketServerProtocolHandler(
                                            "/ws", null, false,
                                            16 * 1024));

                            p.addLast("wsSession",
                                    new WebSocketSessionHandler());
                        }
                    })
                    .bind("127.0.0.1", 8080)
                    .sync() // Wait only on the startup thread.
                    .channel();

            System.out.println("WebSocket demo: ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

With the configuration above:

1. `HttpServerCodec` parses HTTP request headers and encodes responses.
2. `HttpObjectAggregator` assembles the GET request into a bounded `FullHttpRequest`.
3. `HttpOnlyObserver` inspects HTTP metadata and forwards it.
4. `WebSocketServerProtocolHandler` receives the handshake request matching the path, sends HTTP 101, and manages the codec upgrade.
5. `WebSocketSessionHandler` is notified of handshake completion, removes the observer, and adds the aggregator before receiving WebSocket business frames.

`HttpObjectAggregator(8192)` does not replace the HTTP header size limit; the codec has its own limits. This is a loopback-only demo without authentication or global session quotas. Do not expose this configuration directly to the public Internet without adding security policies, TLS, and resource limits.

### Inspecting the Running Pipeline

For debugging, you can inspect `pipeline.names()` at various stages:

~~~java
// Print handler names only for debugging in test environments.
// Production should use a controlled logger.
System.out.println(ctx.pipeline().names());
~~~

Take snapshots **before handshake**, **inside HandshakeComplete**, and **after upgrade** to see which codecs Netty actually swapped. Handler names generated automatically by Netty may differ across versions; do not rely on index positions in `names()` as a stable contract for business logic.

**Do not assume `HttpServerCodec` is always removed entirely via a single remove call.** Depending on the initial codec type and Netty version, the handshaker may remove/replace `HttpRequestDecoder`, `HttpResponseEncoder`, `HttpServerCodec`, or related handlers internally. Place responsibility at the right API.

## 10. Adding an HTTP Guard Before Handshake Without Breaking Ownership

A business service usually wants to verify `Origin`, cookies/tokens, authorization, and quotas **before** HTTP 101. The guard runs **before** `WebSocketServerProtocolHandler`, so it still sees `FullHttpRequest`.

The simple example checks path, method, and a fixed Origin allowlist. **Origin is not authentication** and non-browser clients can set any Origin; the code below is an additional CSWSH defense layer, not a user verification mechanism.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.*;
import io.netty.util.ReferenceCountUtil;

public final class HttpHandshakeGuard
        extends ChannelInboundHandlerAdapter {

    private final String allowedOrigin;

    public HttpHandshakeGuard(String allowedOrigin) {
        this.allowedOrigin = allowedOrigin;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {

        if (!(msg instanceof FullHttpRequest request)) {
            ctx.fireChannelRead(msg);
            return;
        }

        boolean expectedEndpoint =
                request.method() == HttpMethod.GET
                && "/ws".equals(request.uri());

        String origin =
                request.headers().get(HttpHeaderNames.ORIGIN);

        if (!expectedEndpoint
                || !allowedOrigin.equals(origin)) {

            // Request ownership has not been passed downstream.
            ReferenceCountUtil.release(msg);

            FullHttpResponse response =
                    new DefaultFullHttpResponse(
                            HttpVersion.HTTP_1_1,
                            HttpResponseStatus.FORBIDDEN);

            HttpUtil.setContentLength(response, 0);
            ctx.writeAndFlush(response)
                    .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // Real authentication/authorization is also needed here:
        // verify token/cookie session, principal, tenant,
        // anti-CSRF/CSWSH, quotas, and handshake rate limits.
        //
        // Only transfer ownership when policy permits.
        ctx.fireChannelRead(msg);
    }
}
~~~

Replace `HttpOnlyObserver` in the bootstrap with `HttpHandshakeGuard` if a pre-handshake policy is needed:

~~~java
p.addLast("httpOnly",
        new HttpHandshakeGuard("http://localhost:3000"));
~~~

**Do not use Origin as user identity.** Browsers enforce Origin themselves, but scripts/custom TCP clients can forge any header. With cookie-based auth, protect against Cross-Site WebSocket Hijacking (CSWSH); with bearer tokens, validate tokens properly and do not put tokens in URIs/logs. Auth checks may need to run asynchronously, but never block the EventLoop with synchronous database or HTTP calls. If auth has not completed, do not forward the request to the WebSocket handshaker and issue `101` prematurely.

### When Must an HTTP Router Be Kept?

If the same port serves both HTTP REST and WebSocket, a routing handler before `WebSocketServerProtocolHandler` can handle HTTP requests not targeting `/ws`. Once a **specific Channel** has upgraded, remove HTTP-only handlers only on that Channel; other Channels on the same listener continue serving HTTP normally.

Do not remove handlers on the **server listening Channel** to affect all clients, and do not share a single global pipeline across child Channels. Each accepted connection has its own pipeline.

## 11. Handling Fragmentation: Frames Differ from Messages

WebSocket can split **one message** into multiple frames:

~~~text
Text message: "Xin chào WebSocket"

Frame #1:
  opcode = TEXT, FIN = 0
  payload = "Xin"

Frame #2:
  opcode = CONTINUATION, FIN = 0
  payload = " chào"

Frame #3:
  opcode = CONTINUATION, FIN = 1
  payload = " WebSocket"
~~~

If the app only handles `TextWebSocketFrame` without an aggregator or continuation-assembling state machine, it may receive only a partial fragment. Moreover, a single frame may contain bytes that do not form a valid UTF-8 string if a multi-byte character is split across fragments.

`WebSocketFrameAggregator` can combine data fragments into a single message on the application side:

~~~java
pipeline.addLast(
        "wsAggregate",
        new WebSocketFrameAggregator(64 * 1024));
~~~

However, it must be placed **after the WebSocket frame decoder** and **before the business handler**. This lesson's example adds it on `HandshakeComplete` to highlight when the application switches to the frame model.

### Max Frame Size Differs from Max Message Size

| Limit | Component | Example |
|---|---|---|
| Max single frame payload | WebSocket frame decoder/protocol handler | 16 KiB |
| Max aggregated fragmented message | `WebSocketFrameAggregator` | 64 KiB |
| Max accepted business payload | `WebSocketSessionHandler` | 8 KiB |
| Max pending outbound bytes | App quota + Channel watermarks | Per SLA/heap budget |
| Max active sessions | Admission/quota service | Per server resources |

Setting `maxFramePayloadLength=16*1024` alone does not protect the application from a 100 MiB message sent as thousands of small fragments if the upper layer still accumulates without a limit.

### Control Frames Can Interleave Between Fragments

Ping, Pong, and Close are control frames; they have their own FIN/payload rules, and control frames can appear between data fragments. Do not design logic assuming "every frame after TEXT is a CONTINUATION" by ignoring control frames. Use Netty's decoder/aggregator and do not build ad-hoc text codecs on raw TCP bytes.

## 12. ByteBuf Ownership Once the Pipeline Switches to WebSocket

Inbound `TextWebSocketFrame` and `BinaryWebSocketFrame` carry reference-counted content. If using:

~~~java
final class WsBusinessHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {
        // ...
    }
}
~~~

then by default the handler auto-releases the inbound `WebSocketFrame` after `channelRead0()`. That affects how you echo or offload payloads to a worker.

### Text Echo: Create a New Outbound Frame

~~~java
if (frame instanceof TextWebSocketFrame text) {
    ctx.writeAndFlush(new TextWebSocketFrame(
            "ack:" + text.text()));
}
~~~

`text.text()` creates a String; the new outbound frame owns a new buffer. There is no reason to retain the inbound frame if you only need the String value. However, bound the size before copying/formatting to avoid creating unboundedly large strings.

### Binary Echo: retainedDuplicate

~~~java
if (frame instanceof BinaryWebSocketFrame binary) {
    ctx.writeAndFlush(new BinaryWebSocketFrame(
            binary.content().retainedDuplicate()));
}
~~~

`retainedDuplicate()` increments the reference count so the outbound data stays alive after the inbound wrapper is auto-released. Do not manually `release()` the outbound view right after `writeAndFlush(...)`: ownership has transferred to Netty.

### Passing BinaryWebSocketFrame to a Worker

Do not do:

~~~java
// Wrong: holding a reference to a buffer that will be auto-released.
ByteBuf data = binary.content();
executor.execute(() -> process(data));
~~~

Instead, copy a small DTO or retain with cleanup on every path:

~~~java
ByteBuf data = binary.content();
byte[] copied = new byte[data.readableBytes()];
data.getBytes(data.readerIndex(), copied);

executor.execute(() -> {
    try {
        processCopiedBytes(copied);
    } finally {
        // Clean up worker-specific resources if any.
    }
});
~~~

For large payloads, copying needs bounded queues/memory quotas. If the executor rejects the task, do not retain `ByteBuf` or byte arrays without limits. If using a retained buffer, release it in the owner's `finally` block and handle exceptions, timeouts, and cancellations.

## 13. Ping, Pong, and Close After Handshake

After upgrade, WebSocket control frames have their own lifecycle:

| Frame | Purpose | Notes |
|---|---|---|
| `PingWebSocketFrame` | Check peer responsiveness | Peer usually replies with Pong |
| `PongWebSocketFrame` | Ping reply | May be consumed by protocol handler before business handler |
| `CloseWebSocketFrame` | Initiate/respond to close handshake | Not just an arbitrary `ctx.close()` |
| `TextWebSocketFrame` | Text data | Needs valid UTF-8, payload/message limits |
| `BinaryWebSocketFrame` | Binary data | App needs its own framing/schema |
| `ContinuationWebSocketFrame` | Subsequent message fragments | Assembled via aggregator or state machine |

`WebSocketServerProtocolHandler` usually handles certain control frames before the app handler. Thus the app **should not assume it receives every Ping/Close**. If handling Ping/Pong/Close manually, understand how Netty is configured to drop/forward frames to avoid replying Pong twice or echoing Close improperly.

### Close Frame and TCP Close

~~~text
Endpoint A                               Endpoint B
    |                                         |
    |-------- WebSocket Close frame -------->|
    |<------- WebSocket Close frame ---------|
    |                                         |
    |------------ TCP close ---------------->|
~~~

In the application, you can send `new CloseWebSocketFrame(1000, "normal")` and close once the write finishes, or let the protocol handler manage the close handshake per configuration. Status codes like 1000 (normal closure), 1008 (policy violation), and 1009 (message too big) have specific meanings; do not send invalid codes or leak auth details in the reason.

**`ctx.close()` does not guarantee a valid WebSocket Close frame was sent.** When closing the socket immediately due to a security error or fatal I/O failure, the peer may see an abnormal closure. For normal shutdown, perform a close handshake with a timeout and cleanup.

### Heartbeat and Idle

A WebSocket Channel can live for a long time. To detect a dead peer, you can use `IdleStateHandler` and schedule Ping/Pong on the EventLoop with a timeout. Cancel scheduled tasks on `channelInactive` and avoid keeping Channel/callback references after disconnect. TCP `SO_KEEPALIVE` typically cannot replace an application heartbeat with SLAs in seconds or minutes.

## 14. Upgrade Does Not Replace Authentication/Authorization

A `101` handshake only proves the WebSocket protocol was negotiated successfully, **not that the user is authenticated**.

Minimum requirements for a real service:

1. HTTPS/WSS when data is sensitive.
2. Appropriate Origin allowlist to mitigate browser CSWSH.
3. Authenticate the user/device before `101`, or via a state machine immediately after handshake—never accepting business commands prior to auth.
4. Authorization on every action/subscription, not only at login time.
5. Obtain session ID/principal from the auth verifier, never from arbitrary text frames.
6. Bound active Channels/sessions, message rate, in-flight bytes, and outbound queues.
7. Enforce frame/message size limits and UTF-8 validation.
8. Enforce negotiated subprotocols/extensions; never trust client claims blindly.
9. Clean up subscriptions, pending writes, executor tasks, and session leases on disconnect.
10. Rate-limit failed handshakes and enforce handshake timeouts.

### Cross-Site WebSocket Hijacking (CSWSH)

A browser can open a WebSocket from another origin and attach cookies per browser/site policy. If the service uses cookie authentication without checking Origin/CSRF policy, a malicious page may open a connection and send commands with the user's privileges.

**Origin checking is defense-in-depth, not a replacement for user authentication.** Non-browser clients can spoof Origin. Use proper auth, secure session cookies, and per-message authorization.

### Client Masking and Protocol Validation

Client → server WebSocket frames must be masked per standard; server → client frames are unmasked. Do not disable validation/mask mismatch checks just to "make it work" with a non-compliant client on the Internet. Netty's decoder validates frame flags/opcodes/masking; the app must use properly configured codecs and add limits.

## 15. Compression and Subprotocols Make the Pipeline More Complex

### WebSocket Compression

WebSocket has extensions like `permessage-deflate`. Netty provides handlers supporting negotiation/compression depending on version and configuration, such as `WebSocketServerCompressionHandler`. Do not wire compression by manually compressing/decompressing in a handler unaware of negotiated extensions.

If compression is enabled:

- Only process extensions accepted during handshake negotiation.
- Cap **decompressed** message bytes, not just compressed frame size.
- Bound CPU and memory, checking expansion ratios.
- Account for context takeover and sensitive data.
- Avoid advertising an extension the pipeline does not actually support.

A compression bomb can inflate a tiny wire payload into a massive volume of data. `WebSocketFrameAggregator` bounds the data it sees, but the ordering of compression/decompression handlers determines whether the limit applies to the **compressed** or **decompressed** representation. Inspect the pipeline and test with real compressed data.

### Subprotocol

`Sec-WebSocket-Protocol` lets the client propose subprotocols like `chat.v1` or `json-rpc.v2`; the server picks one it supports. After the handshake, the application can choose **a business handler** based on the selected subprotocol.

~~~text
Client offers:
  Sec-WebSocket-Protocol: chat.v1, chat.v2

Server selects:
  Sec-WebSocket-Protocol: chat.v2

After HandshakeComplete:
  selectedSubprotocol == "chat.v2"
  -> install ChatV2BusinessHandler
  -> do not interpret frames using chat.v1 schema.
~~~

Use `WebSocketServerProtocolHandler.HandshakeComplete.selectedSubprotocol()` when the API provides it; do not re-read a self-declared value from a text frame. Do not change core WebSocket framing just for a subprotocol change; what changes is the business message decoder/handler.

### When to Replace the Business Handler?

For example, a new protocol needs to switch from a simple JSON handler to a binary protocol:

~~~java
ChannelPipeline pipeline = ctx.pipeline();

if ("binary.v2".equals(selectedSubprotocol)) {
    if (pipeline.context("business") != null) {
        pipeline.replace(
                "business", "business",
                new BinaryBusinessHandler());
    }
}
~~~

This pattern **illustrates the mutation API**, not a standalone runnable example: `selectedSubprotocol` and `BinaryBusinessHandler` belong to the application. The `replace` operation must run on the EventLoop after the handshake determines the subprotocol and before processing data under the new schema.

## 16. What If an Async Task Is Running When the Pipeline Switches?

An HTTP-only handler might have dispatched a request to a worker before a connection attempts to upgrade. If the worker completes **after** the handshake and tries calling `ctx.writeAndFlush(HttpResponse)`, the outbound pipeline may now contain only the WebSocket encoder. The result can be an unrecognized message type at the encoder, a write failure, or malformed protocol output.

~~~text
Time T0: HTTP handler submits async work
Time T1: HTTP Upgrade handshake accepted
Time T2: ChannelPipeline switches to WebSocket
Time T3: Old async HTTP callback completes
         -> attempts to write HttpResponse (WRONG)
~~~

### Handling Rules

- Do not accept Upgrade while the same Channel still has unresolved HTTP requests/responses under a state machine you cannot coordinate.
- Before transitioning state, flush/complete or cancel HTTP tasks per contract.
- Attach a generation/state tag to callbacks and check it before writing.
- Dispatch results back to the right EventLoop via `ctx.executor().execute(...)` if callbacks complete on worker threads.
- Do not hold auto-released `ByteBuf`/`FullHttpRequest` objects for later worker use.
- On `channelInactive`, cancel tasks/timeouts and release leases.
- If the pipeline has switched, do not try to "write anyway"; only send WebSocket frames if the contract allows and the payload has been validly converted.

### Distinguishing Protocol State and Business State

~~~text
Connection protocol state:
  HTTP -> UPGRADING -> WEBSOCKET -> CLOSING -> CLOSED

WebSocket app state:
  CONNECTED -> AUTHENTICATED -> SUBSCRIBED -> CLOSING

The two state machines are not identical.
HTTP 101 does not mean the user is AUTHENTICATED.
~~~

With a manually managed handshake, tie the `UPGRADING` state to the `101` future and successful codec switch. With `WebSocketServerProtocolHandler`, rely on the success event, not on whether an HTTP request was parsed.

## 17. Backpressure After Switching the Pipeline

WebSocket is a long-lived full-duplex connection. A slow-reading client can cause the server to queue vast amounts of outbound frames. `Channel.isWritable()` and `WriteBufferWaterMark` help surface Netty backpressure, yet do not prevent the application from creating millions of `TextWebSocketFrame` objects in its own queue.

A sound producer design:

~~~text
Business event
      |
      v
Per-session bounded queue (count + total bytes)
      |
      v
Check Channel active && upgraded && writable
      |
      +--> not writable: coalesce/drop/disconnect by policy
      |
      +--> writable: write bounded batch
                 |
                 v
          write futures / writabilityChanged
                 |
                 v
           schedule next batch
~~~

### Why Limit Both Count and Bytes?

1. A 1,000-message queue could hold 1,000 payloads × 1 MiB.
2. A 4 MiB queue could hold hundreds of thousands of tiny messages causing high overhead.
3. Both Netty `ByteBuf`s and heap application DTOs/Strings may be present.
4. Fan-out to many WebSocket clients must use proper retain/copy ownership per outbound recipient.
5. On disconnect, pending queues must be cancelled/released immediately rather than waiting for GC or TCP timeout.

Do not block the EventLoop with `Thread.sleep`, JDBC, `Future.get`, or `CompletableFuture.join()` waiting for a Channel to become writable. If the backend produces messages faster than the network can send, throttle, batch, coalesce, drop per policy, or close slow clients.

### ChannelWritabilityChanged

A handler can receive `channelWritabilityChanged` and trigger the producer when the Channel becomes writable again:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        // Drain a bounded batch from the bounded outbound queue.
        // Do not loop infinitely or block the EventLoop.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

This is an event API; it does not replace rate limiting and does not guarantee the remote side read the message. A successful `writeAndFlush` is not a business ACK either.

## 18. Testing Pipeline Transitions with EmbeddedChannel

`EmbeddedChannel` lets us test **application pipeline mutation** without a real socket. We can simulate the handshake-success event, verify that the HTTP-only handler is removed, confirm the aggregator is inserted **before** the session handler, and verify inbound/outbound WebSocket frames are released properly.

A test calling `fireUserEventTriggered(...)` **does not test actual HTTP 101**; it only tests actions taken after the protocol handler reports success. Add integration tests with `HttpServerCodec`/`WebSocketServerProtocolHandler` or a loopback socket to test the wire handshake.

### 18.1. After the Success Event, the HTTP-Only Handler Disappears

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketPipelineMutationTest {

    @Test
    void upgradeEventRemovesHttpOnlyAndAddsAggregator() {

        EmbeddedChannel channel = new EmbeddedChannel();

        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            assertNull(channel.pipeline().context("httpOnly"));
            assertNotNull(channel.pipeline().context("wsAggregate"));
            assertEquals(Boolean.TRUE,
                    channel.attr(WebSocketSessionHandler.UPGRADED).get());

            int aggregateIndex =
                    channel.pipeline().names().indexOf("wsAggregate");
            int sessionIndex =
                    channel.pipeline().names().indexOf("wsSession");

            assertTrue(aggregateIndex >= 0);
            assertTrue(sessionIndex > aggregateIndex);
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void receivingTwoEventsDoesNotAddTwoAggregators() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            for (int i = 0; i < 2; i++) {
                channel.pipeline().fireUserEventTriggered(
                        WebSocketServerProtocolHandler
                                .ServerHandshakeStateEvent
                                .HANDSHAKE_COMPLETE);
            }

            long count = channel.pipeline().names().stream()
                    .filter("wsAggregate"::equals)
                    .count();

            assertEquals(1L, count);
            assertNull(channel.pipeline().context("httpOnly"));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` does not emit `HandshakeComplete` on its own if we do not install the WebSocket protocol codec and send HTTP handshake bytes. The test above **intentionally fires a simulated event** to isolate the application pipeline-switching logic.

### 18.2. After Upgrade, TextWebSocketFrame Is Echoed

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFrameEchoTest {

    @Test
    void echoesTextAfterPipelineTransition() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            TextWebSocketFrame request =
                    new TextWebSocketFrame("hello");

            channel.writeInbound(request);

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:hello", response.text());
            } finally {
                response.release();
            }

            // Inbound is auto-released by SimpleChannelInboundHandler.
            assertEquals(0, request.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Because the test uses `WebSocketFrame` objects directly without a real socket codec, the outbound response remains a `TextWebSocketFrame` rather than wire bytes. That is the right expectation for a **handler unit test**, not an end-to-end handshake test.

### 18.3. Fragmented Frames Are Combined by the Aggregator Before Business Logic

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentTest {

    @Test
    void textFragmentsAreCombinedIntoOneMessage() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            channel.writeInbound(new TextWebSocketFrame(
                    false, 0,
                    Unpooled.copiedBuffer(
                            "Xin", StandardCharsets.UTF_8)));

            assertNull(channel.readOutbound());

            channel.writeInbound(new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.copiedBuffer(
                            " chào", StandardCharsets.UTF_8)));

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:Xin chào", response.text());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies that `WebSocketFrameAggregator` is present before the handler. For UTF-8 split across fragments, add tests with multi-byte sequences and verify the appropriate decoder/UTF-8 validator; do not assume every fragment by itself is a complete Unicode string.

### 18.4. Frames Before Handshake Must Be Rejected

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketStateGateTest {

    @Test
    void doesNotProcessFramesBeforeUpgrade() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new WebSocketSessionHandler());

        TextWebSocketFrame unexpected =
                new TextWebSocketFrame("hello");

        try {
            channel.writeInbound(unexpected);

            assertFalse(channel.isActive());
            assertNull(channel.readOutbound());
            assertEquals(0, unexpected.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This level of testing is **defense-in-depth** inside the business handler. In an actual pipeline before handshake, raw HTTP bytes still go through the HTTP decoder; a client sending WebSocket bytes before handshaking is rejected at the codec/protocol layer rather than always delivering a `TextWebSocketFrame` to the business handler as in the unit test.

## 19. Testing the Real Handshake: HTTP 101 and Wire Frames

To prove codec switching genuinely works, write an integration test with `HttpServerCodec`, `HttpObjectAggregator`, `WebSocketServerProtocolHandler`, and raw HTTP/1.1 handshake bytes, or connect a real WebSocket client to the loopback server.

A sample handshake request for testing:

~~~http
GET /ws HTTP/1.1
Host: 127.0.0.1:8080
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

With a production Origin guard, the test must provide a valid Origin and appropriate token/cookie. Assertions should include:

1. Server sends HTTP 101 with `Upgrade: websocket` and the exact `Sec-WebSocket-Accept`.
2. Requests are rejected when path/method/headers/version/Origin/auth are wrong; no WebSocket session is created.
3. After handshake, the pipeline no longer has the application's HTTP-only handler.
4. WebSocket protocol decoder handles valid masked client frames.
5. Server sends unmasked WebSocket outbound frames.
6. Fragmented text messages reach the business handler as complete messages when the aggregator is configured.
7. Client sends an oversized frame → error handled per close policy (typically 1009).
8. Client sends malformed opcode/mask/control frame → protocol error/close.
9. The first frame arriving immediately after the HTTP Upgrade request is not lost or misdecoded.
10. Callbacks/ByteBufs are cleaned up if the handshake is aborted midway.

### Why Are Event-Only Unit Tests Not Enough?

`fireUserEventTriggered(HANDSHAKE_COMPLETE)` skips Netty reading the HTTP request, building `101`, swapping codecs, and emitting the real event. Unit tests could pass even if the production pipeline misordered `HttpObjectAggregator` or the route path did not match.

You need **two levels of testing**: unit tests for user-event-driven mutation logic and wire/integration tests for the real upgrade. Technical results from both layers complement each other and cannot replace one another.

## 20. Common Errors When Switching the Pipeline

| Symptom | Likely cause | Investigation/resolution |
|---|---|---|
| WebSocket client receives 400 instead of 101 | Invalid HTTP Upgrade headers/path | Inspect request/Origin/auth and HTTP pipeline |
| 101 succeeds but first frame fails HTTP parser | HTTP decoder did not switch properly | Use Netty's handshaker; do not remove/replace too early |
| `ClassCastException: TextWebSocketFrame → FullHttpRequest` | HTTP-only handler still hard-casts after upgrade | Remove handler after success or type-check before pass-through |
| `DecoderException: invalid WebSocket frame` | Two decoders, bad masking/opcode, or frame limit | Inspect pipeline names and WS codec config |
| Reply is not encoded | Outbound encoder is not on the write path | Check handler order, `ctx.write` vs `channel.write` |
| Fragmented message only receives first chunk | Missing `WebSocketFrameAggregator`/state machine | Add aggregator in the right position, bound size |
| `IllegalReferenceCountException` | Inbound frame auto-released while async code holds buffer | Copy/retain and release on the right owner |
| HTTP-only handler removed before 101 | HTTP response encoder lost too early | Use handshaker API, wait for success event |
| Removing handler a second time throws exception | Two handshake events processed | Idempotent transition + context existence checks |
| Client connects but business user unauthenticated | HTTP 101 treated as successful login | Separate protocol state from auth state |
| Server heap/direct grows with slow client | Unbounded outbound queue | Byte caps, writability, slow-client policy |
| Duplicate Ping/Pong | Both protocol handler and application respond | Know which handler consumes control frames |
| Close frame not sent | Calling `ctx.close()` directly on every path | Use WS close handshake when appropriate |
| Pipeline mutated on worker thread | Race with inbound frames/callbacks | Schedule mutation on the Channel EventLoop |
| HTTP/2 client fails upgrade via this mechanism | HTTP/2 uses extended CONNECT | Use separate WebSocket-over-H2 setup |
| 101 succeeds but subprotocol uses wrong schema | Using client-requested version instead of server-selected | Use `selectedSubprotocol` from handshake event |
| Putting WSS in pipeline after WS handler | TLS does not wrap handshake/framing | Place `SslHandler` before HTTP/WS codecs |
| Channel leaks after handshake failure | Timers/session references not cleaned up | Handshake timeout, `channelInactive`, lease cleanup |

## 21. Checklist for Implementing WebSocket Upgrade in Netty

Before taking the service to production:

- Is the handshake request handled per HTTP/1.1 Upgrade protocol?
- Does the initial pipeline place the HTTP codec and aggregator in the right order?
- Is `SslHandler` placed before the HTTP codec when using WSS?
- Are `WebSocketServerProtocolHandler` or handshaker APIs used consistently without duplication?
- Are method/path/Origin/auth/quotas checked before issuing HTTP 101?
- Do you know which handlers Netty replaces/removes automatically after the handshake?
- Are HTTP-only application handlers removed after the **success event**?
- Do pipeline mutations execute on the right EventLoop?
- Is the transition idempotent if multiple equivalent handshake events fire?
- Is `UPGRADED` protocol state separated from `AUTHENTICATED` business state?
- Does the WS business handler receive the proper `WebSocketFrame` subclasses?
- Is there an aggregator or state machine for fragmentation?
- Are frame payload, aggregated message, and business payload limits enforced?
- Are masking, opcodes, UTF-8, and subprotocols validated?
- Is it clear whether Netty or the app handles Ping/Pong/Close frames?
- Are close handshakes, heartbeats, and idle timeouts implemented?
- Does inbound `ByteBuf` preserve proper ownership when going async?
- Are outbound queues bounded and responsive to `isWritable()`?
- Are callbacks from the old HTTP phase cancelled/blocked once the pipeline switches?
- Are metrics collected for handshake success/failure, active sessions, write queues, and errors?
- Are there `EmbeddedChannel` tests for mutation, fragmentation, and reference counting?
- Are there integration tests for HTTP 101 + masked client frames + WSS?
- Are timers/subscriptions/session leases cleaned up when the Channel becomes inactive?
- Is there a shutdown plan that sends close frames and drains with a deadline?

### Self-Check Questions

1. **Does WebSocket upgrade create a new TCP connection?** No, the same Channel/connection switches protocols.
2. **Which HTTP response marks an accepted handshake?** `101 Switching Protocols`.
3. **Why not remove `HttpServerCodec` as soon as the `Upgrade` header is seen?** Because HTTP 101 still needs to be encoded/flushed in handshake order.
4. **Which Netty handler typically manages the handshake and codec switch?** `WebSocketServerProtocolHandler`.
5. **Which event activates the application WebSocket state?** The handshake success event emitted by Netty.
6. **After upgrade, should you handle `FullHttpRequest` or `TextWebSocketFrame`?** WebSocket frames.
7. **Why should HTTP-only handlers be removed?** They have no further role, may perform wrong casts, or add overhead.
8. **Should the same handler be removed twice?** No; you need idempotent transitions and context checks.
9. **Is `WebSocketFrameAggregator` placed before or after the business handler?** Before the business handler, after the frame decoder.
10. **Does max frame payload automatically limit the total fragmented message?** No, a message-level cap is needed.
11. **When using `SimpleChannelInboundHandler<WebSocketFrame>`, is inbound auto-released?** Yes, by default after the callback.
12. **How do you safely echo binary when inbound auto-releases?** Use `retainedDuplicate` or copy with clear ownership.
13. **Can `ctx.channel().remoteAddress()` serve as user identity?** No, peer address is not authentication.
14. **How does WSS affect `SslHandler` placement?** The TLS handler sits before HTTP/WS codecs.
15. **Is the `Origin` header enough to authenticate a user?** No.
16. **Does HTTP 101 mean the user is `AUTHENTICATED`?** No, a separate verifier/authorization is required.
17. **Are Ping/Pong/Close always delivered to the business handler?** No, the protocol handler may have already consumed them.
18. **What should an HTTP worker callback arriving after upgrade do?** Check state/generation and avoid writing an `HttpResponse` of the wrong protocol.
19. **Can a slow-reading WebSocket connection fill the server's outbound queue?** Yes, without bounded queues/backpressure.
20. **Does a unit test simulating the handshake event verify real HTTP wire 101?** No, an integration test is required.
21. **Does WebSocket over HTTP/2 use this same HTTP/1.1 Upgrade?** No, it uses the extended CONNECT mechanism.
22. **Why should pipeline mutation run on the Channel EventLoop?** To avoid races with inbound events, encoders, and lifecycle.
23. **When should the business handler be chosen by subprotocol?** After the handshake completes and the real `selectedSubprotocol` is known.
24. **Is closing TCP immediately equivalent to a WebSocket close handshake?** No.
25. **Does sending text after upgrade pass through the HTTP response encoder?** No; it must pass through the appropriate WebSocket frame encoder.

**Takeaway:** HTTP/1.1 WebSocket is a protocol that **switches framing on the same TCP Channel**. Before `101`, the pipeline needs HTTP codecs and HTTP request handlers; after handshake success, Netty's handshaker switches the protocol codecs to WebSocket, and the application can remove HTTP-only handlers and add `WebSocketFrameAggregator`/business handlers in the proper order. **Do not switch the pipeline before the handshake succeeds**, do not double-remove codecs managed by Netty, and do not equate `UPGRADED` with `AUTHENTICATED`. Keep all mutations on the EventLoop, manage `ByteBuf` ownership, control fragmentation/backpressure, and test both real wire handshakes and user-event-driven pipeline mutations.
