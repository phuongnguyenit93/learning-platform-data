# From HTTP Handshake to WebSocket Connection

> **Chapter:** WebSocket  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.  
> **Goal:** Be able to explain the **HTTP/1.1 Upgrade → 101 Switching Protocols → WebSocket frames** process, design Netty servers/clients with a correct handshake, know when the same TCP `Channel` switches from HTTP to WebSocket, and control authentication, masking, fragmentation, ping/pong, close handshake, and memory lifecycle.

## 1. Why Must It Start with an HTTP Handshake?

Standard HTTP/1.1 is a request–response model: the client sends a request, the server sends a response, and the TCP connection can be reused to exchange the next request. However, chat applications, real-time dashboards, collaboration tools, or push-event systems require **bidirectional** communication over a long period. WebSocket provides a full-duplex communication session over a single underlying connection, after the client and server agree to switch protocols.

A WebSocket connection in the common case **starts with an HTTP/1.1 request** containing the headers `Upgrade: websocket` and `Connection: Upgrade`. If the server accepts, it returns `101 Switching Protocols`, and thereafter both sides exchange **WebSocket frames**, no longer sending normal HTTP/1.1 requests over the upgraded socket.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty server
    C->>S: TCP connect (and TLS handshake if wss)
    C->>S: HTTP/1.1 GET /ws + Upgrade headers
    Note over S: Validate URI, version, key, Origin, and auth
    S-->>C: HTTP/1.1 101 Switching Protocols
    Note over C,S: Same TCP Channel, but the application protocol has changed
    C->>S: WebSocket TEXT frame (masked)
    S-->>C: WebSocket TEXT frame (unmasked)
    S-->>C: WebSocket PING frame
    C->>S: WebSocket PONG frame
    C->>S: WebSocket CLOSE frame
    S-->>C: WebSocket CLOSE frame
    Note over C,S: Complete close handshake and close transport
~~~

**Key point:** WebSocket does not create a second TCP connection after a successful handshake. The physical connection already exists, but the decoders and handlers at the application layer transition from the HTTP protocol to WebSocket framing.

### 1.1. Comparison with HTTP keep-alive

| Criterion | HTTP/1.1 keep-alive | WebSocket after handshake |
|---|---|---|
| Underlying connection | A single TCP connection can serve multiple HTTP exchanges | A single TCP connection becomes a long-lived WebSocket session |
| Message unit | HTTP requests/responses | WebSocket data/control frames |
| Can the server send data proactively? | Not in the standard request/response model | Yes, when the protocol and application allow it |
| Message boundaries | HTTP framing, e.g., Content-Length/chunked | WebSocket frames and logical message fragmentation |
| Session termination | HTTP `Connection: close`/socket close, idle timeout | WebSocket CLOSE control frame and transport close |
| After starting | Continues parsing HTTP/1.1 | Stops parsing HTTP/1.1 bytes as before |
| Security | HTTPS is HTTP over TLS | `wss://` is WebSocket over TLS |
| Best suited for | REST, request/response APIs | Chat, real-time notifications, collaborative sync |

WebSocket does not eliminate the need to handle application messages and backpressure. It changes **communication semantics**, not making business code automatically asynchronous.

### 1.2. Data Path After Upgrade

~~~text
Before handshake:
TCP bytes → HttpServerCodec → HttpObjectAggregator
          → HTTP upgrade/authorization → WebSocket handshaker

After successful handshake:
TCP bytes → WebSocket frame decoder
          → Text/Binary/Ping/Pong/Close/Continuation frames
          → WebSocket application handler

Outbound:
Application WebSocketFrame → frame encoder → TCP bytes
~~~

In Netty, `WebSocketServerProtocolHandler` handles the handshake and updates the pipeline to serve WebSocket. You should not manually remove all HTTP handlers by hand if using this abstraction; it has its own lifecycle and codec-switching logic.

## 2. WebSocket URI: ws://, wss://, and Endpoints

Example WebSocket URLs:

~~~text
ws://127.0.0.1:8080/ws
wss://chat.example.test/ws
~~~

`ws://` uses a non-TLS connection; `wss://` uses TLS. In the local demo, `ws://127.0.0.1:8080/ws` is used to focus on the handshake.

| Component | Meaning |
|---|---|
| `ws` or `wss` | Protocol scheme |
| Host/port | Where the TCP connection is opened (TLS with `wss`) |
| `/ws` | Request target of the HTTP handshake |
| Query if supported | Application parameters; prone to being logged, so avoid placing sensitive tokens there |
| Subprotocol | Negotiated in `Sec-WebSocket-Protocol`, **not** part of the URL scheme |

After the handshake, the URI does not automatically become an identity. The server still needs to authenticate the user, check permissions, and restrict the actions allowed on the WebSocket session.

### 2.1. wss Does Not Mean an Authenticated User

TLS in `wss` protects the transport and authenticates the server via its certificate when the client validates it properly. TLS does not automatically prove who the application user is. Session cookies, validated tokens, mutual TLS, or a properly designed authentication mechanism must be applied according to the system.

### 2.2. WebSocket over HTTP/2 Is a Different Branch

This lesson focuses on HTTP/1.1 Upgrade per RFC 6455. HTTP/2 has a WebSocket mechanism via **extended CONNECT** (RFC 8441) with its own negotiation requirements—do **not** copy the HTTP/1.1 `Upgrade` request/`101` response verbatim into HTTP/2. Nor should you apply the same `HttpServerCodec` code onto an HTTP/2 parent frame pipeline.

## 3. HTTP Upgrade Request According to RFC 6455

A browser/client sends a handshake request of the form:

~~~http
GET /ws HTTP/1.1
Host: 127.0.0.1:8080
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Sec-WebSocket-Protocol: chat.v1

~~~

On the actual wire, headers end with CRLF (`\r\n`) followed by an empty CRLF line; the lines above are formatted for readability.

### 3.1. Important Headers

| Header | Meaning |
|---|---|
| `Upgrade: websocket` | The client wants to switch to WebSocket |
| `Connection: Upgrade` | Marks `Upgrade` as a hop-by-hop option of the current HTTP/1.1 connection |
| `Sec-WebSocket-Key` | A 16-byte random value encoded in Base64 so the server can prove it understands the WebSocket handshake |
| `Sec-WebSocket-Version: 13` | The protocol version defined by RFC 6455 |
| `Host` | The HTTP/1.1 authority/virtual host needed for routing and validation |
| `Origin` | The web page origin in a browser context, important for preventing cross-site WebSocket hijacking |
| `Sec-WebSocket-Protocol` | List of application subprotocols the client wants to use, e.g., `chat.v1` |
| `Sec-WebSocket-Extensions` | Proposes extensions, e.g., compression when supported and safely managed |

Do not trust headers merely because they "look like a browser." Non-browser clients can forge `Origin` and other headers; authentication must always be verified separately.

### 3.2. Is Sec-WebSocket-Key a Login Token?

**No.** It is a handshake challenge, not a credential. The client sends a fresh, random nonce; the server combines it with a defined constant GUID and returns `Sec-WebSocket-Accept`. It reduces the risk of accidentally communicating with the wrong protocol/proxy/cached responses, but it does **not** replace TLS, session authentication, or authorization.

### 3.3. Connection and Upgrade Are Token Headers

HTTP header names are case-insensitive; `Connection` can contain multiple comma-separated tokens. Do not naively check `"Upgrade".equals(headers.get("Connection"))` and treat everything else as invalid. Let an HTTP/WebSocket codec with a clear contract handle it; if writing a custom policy, parse tokens according to the standard and reject ambiguity.

### 3.4. Why the GET Method?

The HTTP/1.1 WebSocket handshake per RFC 6455 starts with an HTTP GET request containing the appropriate Upgrade fields. A normal POST to `/ws` does not turn into WebSocket just because the app wants streaming.

## 4. HTTP 101 Switching Protocols: The Official Transition Step

If the server accepts the Upgrade, a typical response is:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: chat.v1

~~~

`101` is a **protocol-switching** status, not an HTTP 200 OK response with a JSON body. Once both sides confirm the handshake, subsequent bytes on the connection are decoded as WebSocket frames.

### 4.1. How Is Sec-WebSocket-Accept Computed?

The standard uses a fixed GUID:

~~~text
258EAFA5-E914-47DA-95CA-C5AB0DC85B11
~~~

Using the `Sec-WebSocket-Key` value **as the Base64 string in the header**, compute:

~~~text
Sec-WebSocket-Accept =
    Base64( SHA-1( ASCII(Sec-WebSocket-Key + GUID) ) )
~~~

Do not replace the key string in the concatenation with the Base64-decoded 16 bytes; that is a very common Accept computation bug.

Classic RFC example:

~~~text
Client Sec-WebSocket-Key:
dGhlIHNhbXBsZSBub25jZQ==

Server Sec-WebSocket-Accept:
s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

These two values are for **illustrative test vectors**. In real requests, the key must be fresh/random instead of hardcoding the string above.

### 4.2. Client-Side Validation

The client must verify the response:

- HTTP status is `101 Switching Protocols`;
- `Upgrade` and `Connection` are valid;
- `Sec-WebSocket-Accept` matches the key the client sent;
- The selected subprotocol and extensions match the initial offer;
- TLS certificate/hostname verification passes if using `wss`;
- The response is not treated as WebSocket if it is only HTTP 200/301/403/404.

Netty's `WebSocketClientHandshaker`/`WebSocketClientProtocolHandler` handles the protocol handshake appropriately; the application should not use status 101 alone as the condition to start sending frames.

### 4.3. Failed Handshake

| Situation | Reasonable behavior |
|---|---|
| Wrong path | HTTP 404 or corresponding routing policy |
| Unauthenticated client | HTTP 401/403 per contract/auth scheme |
| Origin not in browser allowlist | HTTP 403, do not upgrade |
| Unsupported WebSocket version | Handshake error response, possibly including `Sec-WebSocket-Version: 13` |
| Malformed Key/Upgrade/Connection | Reject handshake, do not switch codec |
| Server overloaded/draining | HTTP 503/429 or reject per policy |
| Client does not receive status 101 or Accept mismatches | Do not send WebSocket frames |

When rejected, the connection has not entered the WebSocket state. Return a valid HTTP response and close/keep the socket per HTTP policy; do not abruptly send a `TextWebSocketFrame` to an HTTP client.

## 5. WebSocket Handshake Is a State Transition, Not channelActive

A Netty TCP Channel can become active **before the HTTP handshake starts**.

~~~mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTING
    TCP_CONNECTING --> HTTP_HANDSHAKE: TCP active
    HTTP_HANDSHAKE --> WEBSOCKET_OPEN: HTTP 101 accepted and validated
    HTTP_HANDSHAKE --> REJECTED: 4xx/5xx, invalid Upgrade, auth denied
    WEBSOCKET_OPEN --> CLOSING: CLOSE frame / timeout / policy
    CLOSING --> CLOSED: close handshake and transport close
    REJECTED --> CLOSED: HTTP close / cleanup
    CLOSED --> [*]
~~~

**Do not send WebSocket application frames in `channelActive`**, because at that moment TCP is connected, but the client/server may not have finished negotiating WebSocket yet.

With Netty:

- The server typically observes `WebSocketServerProtocolHandler.ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` or the handshake completion event.
- The client typically observes `WebSocketClientProtocolHandler.ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
- Only after the corresponding event should you send `TextWebSocketFrame`, `BinaryWebSocketFrame`, or start a push subscription.
- A handshake failure must fail the request Future/callback, clean up the Channel, or apply the appropriate application policy.

### 5.1. What Happens to HTTP Handlers After Upgrade?

`HttpServerCodec` and the handshaker do not continue decoding WebSocket frames into `FullHttpRequest`. Netty's handshaker/protocol handler swaps HTTP/WebSocket codecs according to the lifecycle; bytes after `101` belong to WebSocket framing.

Do not keep a `SimpleChannelInboundHandler<FullHttpRequest>` handler as the receiver for WebSocket chat messages. That handler receives HTTP messages and does not automatically know about `TextWebSocketFrame`.

### 5.2. WebSocket Does Not Keep Connections Open Forever Either

A WebSocket session can close because the peer sends CLOSE, the client refreshes the page, an idle/pong timeout fires, a reverse proxy drops it, the server shuts down, a TCP reset occurs, or a protocol error happens. An active Channel does not guarantee the remote application is still alive.

A production system needs a connection registry, subscription cleanup, authentication lifetime, heartbeats, and quotas. Do not treat handshake success as permission to "skip the entire lifecycle."

## 6. Netty Pipeline from HTTP to WebSocket

A learning server pipeline:

~~~text
NioSocketChannel (per TCP connection)
   → HttpServerCodec
   → HttpObjectAggregator(max 64 KiB)
   → UpgradePolicyHandler
   → WebSocketServerProtocolHandler("/ws", "chat.v1", false, maxFrame)
   → WebSocketFrameAggregator(maxMessage)
   → EchoTextFrameHandler

Handshake:
   HTTP request → UpgradePolicyHandler → WebSocketServerProtocolHandler
   101 response ← handshaker (HTTP encoder)
   handshake-complete user event → EchoTextFrameHandler

After Upgrade:
   WebSocket frame decoder → protocol/control handling
   → frame aggregator → EchoTextFrameHandler
~~~

Classes to distinguish:

| Netty component | Role |
|---|---|
| `HttpServerCodec` | Decodes HTTP/1.1 requests and encodes HTTP responses during the handshake phase |
| `HttpObjectAggregator` | Combines HTTP request chunks into a `FullHttpRequest` with a max size |
| `UpgradePolicyHandler` | Validates path/Origin and policy before the handshake; does not replace authentication |
| `WebSocketServerProtocolHandler` | Negotiates HTTP Upgrade, WebSocket frame codecs, and some control frames |
| `WebSocketFrameAggregator` | Assembles fragments of **a single WebSocket message** into a complete frame, bounded by a limit |
| `EchoTextFrameHandler` | Processes application messages and sends response frames |
| `SslHandler` | TLS encryption/decryption over TCP when using `wss`, placed before the HTTP codec |
| `IdleStateHandler` | Emits idle events so the application can implement a liveness policy |

### 6.1. Does Handler Order Matter?

Yes. The HTTP request must pass through the HTTP decoder before the upgrade handler inspects it. Policy checks on HTTP headers need to run **before** `WebSocketServerProtocolHandler`, because once the handshake is accepted, it is no longer the right time to reject with HTTP 403.

`WebSocketFrameAggregator` should be placed where it receives WebSocket frames **after the WebSocket protocol/codec**, and before the application handler if the application only wants to process complete logical messages.

### 6.2. HttpObjectAggregator and WebSocketFrameAggregator Do Two Different Jobs

| Aggregator | What does it combine? | Phase |
|---|---|---|
| `HttpObjectAggregator` | The HTTP contents of the handshake request | Before Upgrade |
| `WebSocketFrameAggregator` | The initial `Text/Binary` frame and `Continuation` fragments of the same message | After Upgrade |

Do not use the HTTP aggregator to combine fragmented WebSocket messages. Do not use an arbitrary `ByteToMessageDecoder` to "read chat lines" after the handshake if WebSocket frames have not been decoded.

### 6.3. Frame Limits and Message Limits Must Be Distinct

WebSocket can fragment a single logical message into multiple frames. `maxFramePayloadLength` only limits the payload of **each frame** at the decoder; you also need a **total message** limit in the aggregator or streaming handler.

The demo example uses:

~~~text
MAX_HTTP_HANDSHAKE_CONTENT = 64 KiB
MAX_SINGLE_FRAME_PAYLOAD   = 16 KiB
MAX_AGGREGATED_MESSAGE     = 64 KiB
~~~

These values are illustrative settings, not standard requirements. In production, you must also enforce quotas on connection count, in-flight business tasks, and total bytes across all clients.

## 7. Blocking Invalid Requests Before Handshake

In a browser environment, checking `Origin` is a necessary measure to reduce the risk of cross-site WebSocket hijacking (especially if cookies are sent automatically). However, `Origin` is **not authentication**: non-browser clients can fill in any value they like.

For example, a gate rejects URIs other than `/ws`, methods other than GET, and unknown Origins. For the CLI demo that does not send an Origin, it allows a missing Origin; production may require Origin for browser clients and **always** needs application-level auth/authorization.

~~~java
// UpgradePolicyHandler.java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;

public final class UpgradePolicyHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final String ALLOWED_BROWSER_ORIGIN =
        "https://app.example.test";

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        if (!request.decoderResult().isSuccess()) {
            reject(ctx, request, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        // Demo picks exact /ws endpoint, no query string supported.
        if (!"/ws".equals(request.uri())) {
            reject(ctx, request, HttpResponseStatus.NOT_FOUND);
            return;
        }

        if (request.method() != HttpMethod.GET) {
            reject(ctx, request, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }

        String origin = request.headers().get(
            HttpHeaderNames.ORIGIN);

        if (origin != null
                && !ALLOWED_BROWSER_ORIGIN.equals(origin)) {
            reject(ctx, request, HttpResponseStatus.FORBIDDEN);
            return;
        }

        // Production TODO: verify authenticated session/token,
        // authority/host, and application permissions BEFORE handshake.
        // Do not trust only Origin or remoteAddress.

        // Input is auto-released by SimpleChannelInboundHandler.
        // retain creates ownership for the next WebSocket handler.
        ctx.fireChannelRead(request.retain());
    }

    private static void reject(
            ChannelHandlerContext ctx,
            FullHttpRequest request,
            HttpResponseStatus status) {

        FullHttpResponse response = new DefaultFullHttpResponse(
            request.protocolVersion(), status, Unpooled.EMPTY_BUFFER);

        HttpUtil.setContentLength(response, 0);
        response.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

### 7.1. Why request.retain() When Forwarding?

`SimpleChannelInboundHandler<FullHttpRequest>` auto-releases the input after `channelRead0` by default. When forwarding the exact `request` object to the downstream protocol handler, it must have valid reference ownership, so call `request.retain()` before `ctx.fireChannelRead(...)`.

If using `ChannelInboundHandlerAdapter` and simply forwarding, you may not need `retain` in the same pattern because the adapter does **not** auto-release. Do not mix the two models and end up double-releasing.

### 7.2. When Rejecting an HTTP Request

The response is still an HTTP `FullHttpResponse`, not a `CloseWebSocketFrame`. We have not completed the WebSocket handshake yet. Set `Connection: close` and close **after the response write completes**.

### 7.3. What Else Is Needed in Real Deployments?

- Authenticate the user before Upgrade; do not treat Origin or key as credentials.
- If using cookies, check the Origin allowlist and corresponding session/CSRF policy.
- Validate scheme, Host/authority, and proxy forwarding headers only when behind a trusted proxy.
- Rate-limit handshakes, headers, concurrent connections per principal/IP, and failed attempts.
- Do not pass bearer tokens in the URL query if they can be logged; choose an appropriate browser/non-browser mechanism.
- Revalidate authorization when handling sensitive business messages, especially on long-lived sessions.
- Do not let the client choose a room/tenant without checking permissions.

This is a **security boundary**, not a formality before `101`.

## 8. Complete Java Netty Server for ws:// on Loopback

The server code uses Java 11+ and Netty 4.1.x. Each TCP connection has its own `EchoTextFrameHandler` and handshake state. The handler only echoes aggregated text messages and does not perform blocking database operations.

~~~java
// WebSocketEchoServer.java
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
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WebSocketEchoServer {
    public static final int PORT = 8080;
    public static final int MAX_FRAME_BYTES = 16 * 1024;
    public static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args)
            throws InterruptedException {

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {

                        child.pipeline()
                            .addLast("http",
                                new HttpServerCodec())
                            .addLast("httpAggregate",
                                new HttpObjectAggregator(64 * 1024))
                            .addLast("upgradePolicy",
                                new UpgradePolicyHandler())
                            .addLast("websocketProtocol",
                                new WebSocketServerProtocolHandler(
                                    "/ws",
                                    "chat.v1",
                                    false, // Do not negotiate extensions.
                                    MAX_FRAME_BYTES))
                            .addLast("wsMessageAggregate",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new EchoTextFrameHandler());
                    }
                });

            listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("WebSocket listening on "
                + listener.localAddress());

            // Main thread may call sync; EventLoop callbacks must not.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Production: drain active WS children and app services
            // with a deadline before stopping EventLoopGroups.
        }
    }
}
~~~

### 8.1. Why Does WebSocketServerProtocolHandler Need a Path?

The WebSocket endpoint `/ws` is used when validating the Upgrade. It is not a static directory or an HTTP resource to download. The preceding gate also checks the path so that other HTTP requests receive a valid response instead of silently falling through to the tail handler.

### 8.2. Why Is the Subprotocol chat.v1?

The application can define its own message schema, such as:

~~~json
{"type":"join","room":"general"}
{"type":"message","room":"general","text":"xin chào"}
~~~

In the echo example, `chat.v1` is just an illustrative name to show client/server negotiation. It **does not automatically create a JSON schema**, validation, or authentication. Production should clearly define payload grammar, versioning, unsupported commands, and error behavior.

### 8.3. Why allowExtensions=false?

Extension negotiation can change framing semantics, RSV bits, and processing resources. We disable extensions to focus on basic RFC 6455. If you want `permessage-deflate`, you need corresponding pipeline/compression support and must consider CPU/memory and sensitive-data risks with compression. Do not simply flip the flag while ignoring encode/decode mechanisms and quotas.

### 8.4. HTTP Limits Are Not WebSocket Limits

`HttpObjectAggregator(64 KiB)` limits the HTTP content aggregated during the handshake phase; `WebSocketServerProtocolHandler` limits frame payloads; `WebSocketFrameAggregator` limits logical messages. A long-lived connection still needs separate quotas for business queues, pending outbound volume, and session lifetime.

## 9. EchoTextFrameHandler: Processing After Handshake

~~~java
// EchoTextFrameHandler.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class EchoTextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    // Belongs to a single child TCP Channel only, not @Sharable.
    private boolean websocketReady;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event == WebSocketServerProtocolHandler
                .ServerHandshakeStateEvent.HANDSHAKE_COMPLETE) {
            websocketReady = true;
            System.out.println("WebSocket handshake accepted: "
                + ctx.channel().remoteAddress());
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (!websocketReady) {
            ctx.close();
            return;
        }

        // WebSocketFrameAggregator has already provided a complete
        // text message within the MAX_MESSAGE_BYTES limit.
        String message = frame.text();

        // The aggregator accepts multiple fragments up to 64 KiB, but
        // the demo client accepts at most 16 KiB in ONE frame.
        // Echoing a frame larger than that will cause the client to reject it.
        if (ByteBufUtil.utf8Bytes(message)
                > WebSocketEchoServer.MAX_FRAME_BYTES) {
            ctx.writeAndFlush(
                new TextWebSocketFrame("error:echo-frame-limit"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        // Simple echo does not increase message size.
        // Do not keep frame.content() after callback auto-release.
        ctx.writeAndFlush(new TextWebSocketFrame(message))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        // Clean up connection-specific subscriptions, timers, and leases.
        websocketReady = false;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: rate-limited logging/metrics, do not log sensitive payloads.
        ctx.close();
    }
}
~~~

### 9.1. Why Listen to userEventTriggered?

`channelActive` only indicates that the TCP Channel is active. The `HANDSHAKE_COMPLETE` event indicates that the HTTP Upgrade has been accepted by Netty and the WebSocket pipeline has transitioned state.

Do not create a business session or send push frames before knowing the handshake has succeeded. For applications with an authentication gate, establish identity/context before the handshake and only enable the WebSocket session after the success event.

### 9.2. Why Does the Handler Only Catch TextWebSocketFrame?

Netty's `WebSocketServerProtocolHandler` performs the handshake and handles basic control frames according to its configuration, such as ping/pong and close. The echo handler only needs logical text messages. Inbound types other than `TextWebSocketFrame` are forwarded down the pipeline by `SimpleChannelInboundHandler<TextWebSocketFrame>`; you must define a policy if the application supports binary, and do not assume the application receives every Ping/Pong/Close.

If you want the application to receive control frames directly or track Pong RTT, check the protocol handler configuration (e.g., the drop Pong frames policy) and place a control/observer handler appropriately. Avoid **replying to Ping twice** when the Netty protocol handler has already handled it.

### 9.3. Do Not Block the EventLoop in the Message Handler

Wrong:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    String result = jdbcRepository.load(frame.text()); // Blocking!
    ctx.writeAndFlush(new TextWebSocketFrame(result));
}
~~~

One EventLoop can serve many Channels; a blocking JDBC/HTTP call adds latency to **every** connection sharing that EventLoop. Better: parse into an immutable DTO, offload via a bounded executor or async driver, enforce a deadline, then dispatch the callback back to `ctx.executor()` when state needs updating or a response needs writing.

### 9.4. Do Not Store Frames in Futures Without Ownership

`SimpleChannelInboundHandler<TextWebSocketFrame>` auto-releases after the callback by default. A worker thread accessing `frame.content()` afterward can hit `IllegalReferenceCountException`. For small messages, extracting `frame.text()` into a String before enqueuing is usually simpler. For binary, copy or retain with full cleanup.

### 9.5. HTTP Upgrade Differs from HTTP/1.1 keep-alive

After `101`, the connection belongs to WebSocket. The server no longer responds to WebSocket messages with `FullHttpResponse` or `Connection: keep-alive`. When closing the session, use the WebSocket close handshake and appropriate TCP lifecycle, not treating each text message as a new HTTP request.

## 10. Netty Client: Sending Frames After a Successful Handshake

The client needs an HTTP codec initially and then switches to a WebSocket frame codec. Netty provides `WebSocketClientHandshakerFactory` and `WebSocketClientProtocolHandler`, so you do not have to manually build keys/verify Accept or swap encoders/decoders after HTTP `101`.

### 10.1. Client Pipeline

~~~text
NioSocketChannel (ws://127.0.0.1:8080/ws)
   ├── HttpClientCodec
   ├── HttpObjectAggregator(64 KiB)
   ├── WebSocketClientProtocolHandler(handshaker V13)
   ├── WebSocketFrameAggregator(64 KiB)
   └── EchoClientTextHandler

TCP connect
   → WebSocketClientProtocolHandler sends HTTP Upgrade
   → receives/validates HTTP 101
   → ClientHandshakeStateEvent.HANDSHAKE_COMPLETE
   → EchoClientTextHandler sends TextWebSocketFrame
   → receives echoed TextWebSocketFrame
   → CloseWebSocketFrame + close handshake
~~~

### 10.2. Client Application Handler

~~~java
// EchoClientTextHandler.java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketClientProtocolHandler;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;

public final class EchoClientTextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private final CompletableFuture<String> reply;
    private boolean handshakeComplete;

    public EchoClientTextHandler(CompletableFuture<String> reply) {
        this.reply = reply;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event == WebSocketClientProtocolHandler
                .ClientHandshakeStateEvent.HANDSHAKE_COMPLETE) {
            handshakeComplete = true;

            // HTTP Upgrade complete: safe to send WebSocket frames.
            ctx.writeAndFlush(
                new TextWebSocketFrame("xin chào Netty"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (!handshakeComplete) {
            reply.completeExceptionally(
                new IllegalStateException("frame before handshake"));
            ctx.close();
            return;
        }

        // Do not retain ByteBuf after callback auto-release.
        reply.complete(frame.text());
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {
        if (!reply.isDone()) {
            reply.completeExceptionally(new ClosedChannelException());
        }
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        reply.completeExceptionally(cause);
        ctx.close();
    }
}
~~~

This example waits for only one echo message. If using WebSocket for continuous streaming, you need a bounded subscription/queue API and per-connection state; a single `CompletableFuture<String>` is not enough to represent a long-lived chat session.

### 10.3. Bootstrap and WebSocketClientHandshaker

~~~java
// WebSocketEchoClient.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshaker;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshakerFactory;
import io.netty.handler.codec.http.websocketx.WebSocketClientProtocolHandler;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketVersion;

import java.net.URI;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class WebSocketEchoClient {
    private static final int PORT = 8080;

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("ws://127.0.0.1:" + PORT + "/ws");

        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<String> echoed = new CompletableFuture<>();
        Channel channel = null;

        try {
            WebSocketClientHandshaker handshaker =
                WebSocketClientHandshakerFactory.newHandshaker(
                    uri,
                    WebSocketVersion.V13,
                    "chat.v1",
                    false, // Do not offer extensions.
                    new DefaultHttpHeaders(),
                    WebSocketEchoServer.MAX_FRAME_BYTES
                );

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("http", new HttpClientCodec())
                            .addLast("httpAggregate",
                                new HttpObjectAggregator(64 * 1024))
                            .addLast("wsClient",
                                new WebSocketClientProtocolHandler(
                                    handshaker))
                            .addLast("wsMessageAggregate",
                                new WebSocketFrameAggregator(
                                    64 * 1024))
                            .addLast("application",
                                new EchoClientTextHandler(echoed));
                    }
                });

            channel = bootstrap.connect("127.0.0.1", PORT)
                .sync().channel();

            // Wait in main, not in EventLoop.
            String result = echoed.get(5, TimeUnit.SECONDS);
            System.out.println("Echo: " + result);

            // CLOSE control frame: protocol handler manages
            // closing state per Netty configuration.
            channel.writeAndFlush(
                new CloseWebSocketFrame(1000, "done"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            channel.closeFuture().await(3, TimeUnit.SECONDS);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

The example server/client classes need to be placed in the same package/source set or have imports added for your chosen package. When the server is running, the expected output is:

~~~text
Echo: xin chào Netty
~~~

If it times out, you cannot immediately assume the server did not process it; the handshake or response might have been delayed or the connection closed.

### 10.4. One Handshaker per Connection

`WebSocketClientHandshaker` holds handshake state tied to the URI, key, and response. The code creates one handshaker per `Channel`. In a client pool/reconnect manager, each Channel should have its own handshaker and protocol handler instance; do not reuse an object with mutable handshake state across multiple connections.

### 10.5. Client Does Not Send Text Frames in channelActive

`channelActive` only means TCP is connected. Only send `TextWebSocketFrame` after `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`. If the server returns HTTP 403, 404, or 101 with an invalid Accept, the client must fail the handshake and not proceed to exchange WebSocket frames.

### 10.6. wss Client Needs a TLS Handler

Changing the URI to `wss://...` is not enough. A Netty client needs `SslHandler` before `HttpClientCodec`:

~~~java
// Additional snippet, does not replace the entire Bootstrap file.
SslContext ssl = SslContextBuilder.forClient().build();

pipeline.addLast("tls",
    ssl.newHandler(channel.alloc(), host, 443));
pipeline.addLast("http", new HttpClientCodec());
pipeline.addLast("websocket",
    new WebSocketClientProtocolHandler(handshaker));
~~~

You need imports for `io.netty.handler.ssl.SslContext`/`SslContextBuilder`, and proper configuration of host/port, hostname verification, trust store, and TLS policies per environment. Do not use `InsecureTrustManagerFactory` in production. A `wss` server also places TLS before the HTTP/Upgrade handlers.

## 11. WebSocket Frame: No Longer an HTTP Message

WebSocket is a framed protocol over TCP. Netty provides these frame types:

| Netty frame | Opcode | Meaning |
|---|---|---|
| `TextWebSocketFrame` | 0x1 | Text message fragment, UTF-8 |
| `BinaryWebSocketFrame` | 0x2 | Binary message fragment |
| `ContinuationWebSocketFrame` | 0x0 | Continuation of a fragmented message |
| `CloseWebSocketFrame` | 0x8 | Initiates/responds to close handshake |
| `PingWebSocketFrame` | 0x9 | Control Ping |
| `PongWebSocketFrame` | 0xA | Control Pong |

### 11.1. Conceptual Frame Header

~~~text
FIN RSV1 RSV2 RSV3 OPCODE | MASK | PAYLOAD_LEN | EXT_LENGTH? | MASK_KEY? | PAYLOAD
 1    1    1    1    4        1          7       optional     4 bytes     N
~~~

- **FIN:** marks the final fragment of a logical message;
- **RSV bits:** reserved for negotiated extensions, do not set arbitrarily;
- **Opcode:** Text, Binary, Continuation, or control;
- **MASK:** client → server direction must be masked;
- **Payload length:** supports 7-bit or extended 16/64-bit forms;
- **Masking key:** 4 bytes for masked frames, used to XOR the payload;
- **Payload:** may be only part of a logical message.

Do not use `new String(rawTcpBytes)` or `readLine` to parse WebSocket: a single network read may contain half a frame, multiple frames, binary bytes, or control frames.

### 11.2. Client Masks, Server Does Not Mask

Under standard RFC 6455:

- Frames from client to server **must be masked** with a suitably random key per request;
- Frames from server to client **must not be masked**;
- This rule still applies with TLS (`wss://`);
- Masking is **not encryption**. TLS provides confidentiality/integrity;
- Netty's client WebSocket encoder performs masking, so the application does not have to XOR manually in production.

### 11.3. TCP Reads Do Not Have WebSocket Frame Boundaries

~~~text
TCP read #1: [half of frame A header]
TCP read #2: [remaining header + payload A + frame B]
TCP read #3: [frame C + part of frame D]

WebSocket decoder:
    → Frame A
    → Frame B
    → Frame C
    → waits for all of Frame D
~~~

A single `writeAndFlush(new TextWebSocketFrame(...))` also does not guarantee the remote side receives the whole frame in one `channelRead`; the decoder is responsible for framing.

## 12. Fragmentation: One Logical Message Can Have Multiple Frames

A text message `"xin chào"` can consist of:

~~~text
TEXT frame:         FIN=0, payload="xin "
CONTINUATION frame: FIN=1, payload="chào"
~~~

If a handler receives the first fragment and treats it as the entire message, business logic will see truncated text. There are two design approaches.

### 12.1. Aggregate Logical Messages with a Limit

~~~java
pipeline.addLast(
    new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(new EchoTextFrameHandler());
~~~

`WebSocketFrameAggregator` combines a fragmented message, limiting **total size**, before passing it to the app handler. This fits small chat messages. It does not replace quotas on total connections or business queues.

### 12.2. Streaming Fragments When Messages Are Large

If supporting large uploads/binary streaming, you should not aggregate hundreds of MiB per client. In that case, the application must manage `isFinalFragment`, `ContinuationWebSocketFrame`, byte budgets, timeouts, UTF-8 validation, and cleanup per **connection/message** state.

### 12.3. Control Frames Can Interleave Between Fragments

~~~text
TEXT(FIN=0, "long-")
PING("p")
CONTINUATION(FIN=1, "message")
~~~

Control frames have a maximum payload of **125 bytes** and **must not be fragmented**. The handler/protocol stack must handle Ping promptly even while a data message is in progress.

### 12.4. UTF-8 Can Be Split at a Fragment Boundary

A multi-byte Unicode character can be split across two fragments. Do not decode each fragment independently and assume it is a valid UTF-8 string. Use a UTF-8 validator/aggregator and close with the proper code when the payload is invalid (typically `1007`), instead of substituting replacement bytes in sensitive data.

## 13. Ping, Pong, and Detecting Inactive Connections

WebSocket has Ping/Pong control frames to detect whether a peer is still responsive at the application layer.

~~~text
Client  ---- PING(payload="k1") ----> Server
Client  <--- PONG(payload="k1") ----- Server
~~~

A Pong replying to a Ping typically echoes the Ping's payload. Pong is not a business-level application ACK.

### 13.1. Where Does Netty Handle Control Frames?

`WebSocketServerProtocolHandler` and its base classes have mechanisms for handling Ping/Pong and close; exact behavior—such as auto-replying to Ping and whether Pong is forwarded—depends on configuration/handler version. Do not add another handler that replies Pong to every Ping if the protocol handler already does it, as that can cause duplicate replies.

If you want to measure RTT or run heartbeats via Pong, place an appropriate observer/handler and verify the event flow on the Netty version in use. A handler that only accepts `TextWebSocketFrame` will not automatically see every `PongWebSocketFrame`.

### 13.2. IdleStateHandler Does Not Send Ping Automatically

~~~java
// Can be placed at an appropriate position in the WS pipeline:
pipeline.addLast("idle",
    new IdleStateHandler(0, 20, 0));
~~~

`IdleStateHandler` emits idle user events; it neither sends Ping automatically nor closes the connection itself. A liveness-management handler needs to track heartbeat deadlines, send `PingWebSocketFrame` if policy requires, and close the connection when there is no response after a reasonable interval.

### 13.3. Do Not Dedicate One Thread per WebSocket Connection

A single Netty EventLoop serves many Channels. Timers should be scheduled in a bounded manner on the EventLoop or a shared scheduling system—never use `Thread.sleep` or spawn a separate Java thread per browser tab. Heartbeat planning must account for mobile sleep, proxy idle timeouts, CPU, and bandwidth.

### 13.4. TCP Keepalive Differs from WebSocket Heartbeat

`SO_KEEPALIVE` uses TCP kernel probes per OS policy, whereas WebSocket Ping/Pong are application protocol frames. Neither proves the user session is still valid or a command has committed; authentication and transaction acknowledgment belong to the business layer.

## 14. WebSocket Close Handshake and Ending the TCP Channel

WebSocket has a dedicated `CloseWebSocketFrame` to signal intent to end the session. When a polite shutdown is possible, both sides usually exchange Close frames before closing the transport.

~~~mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: CLOSE(code=1000, reason="done")
    B-->>A: CLOSE(code=1000)
    Note over A,B: Do not send any further data frames
    A-xB: Close transport (TCP/TLS)
~~~

Typically:

1. One side sends a Close frame and stops generating new data frames.
2. The receiving side replies with a Close frame if it has not sent one yet.
3. Once the close handshake completes, close TCP/TLS per policy.
4. If the peer does not respond, use a deadline and then force-close rather than keeping the Channel open indefinitely.

### 14.1. Common Close Status Codes

| Code | Meaning |
|---|---|
| `1000` | Normal closure |
| `1001` | Going away, e.g., leaving a page or shutting down |
| `1002` | Protocol error |
| `1003` | Unsupported data |
| `1007` | Invalid payload data, e.g., malformed UTF-8 |
| `1008` | Policy violation |
| `1009` | Message too big |
| `1011` | Server encountered an unexpected condition |

Codes `1005`, `1006`, and `1015` are reserved/specially defined in the API and **must not be transmitted as close statuses on the wire**. `1006` commonly appears in client states/logs to indicate connection loss without receiving a valid Close frame.

### 14.2. Sending Close and Waiting per Protocol

~~~java
// Only call when the WS handshake has completed.
ctx.writeAndFlush(
    new CloseWebSocketFrame(1000, "normal"))
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Production: track close-response and timeout.
// Do not call sync()/await() inside the EventLoop.
~~~

The snippet above only shows **initiating** the close. By itself it does not describe the entire close state machine; the Netty protocol handler and application must coordinate waiting for the reply, cleaning up connection state, and terminating the transport.

### 14.3. Closing Immediately Before Write Can Lose the Close Frame

~~~java
ctx.writeAndFlush(new CloseWebSocketFrame(1000, "bye"));
ctx.close(); // May truncate the write or skip the handshake.
~~~

Force-close is still appropriate upon severe protocol violations, resource exhaustion, or shutdown deadlines. But you must distinguish **graceful close** from **abort**.

### 14.4. channelInactive Does Not Require Having Received a Close Frame

A TCP connection can be reset, the browser can crash, or network connectivity can drop. `channelInactive` must clean up all subscriptions, pending Futures, timers, and buffer leases even if no `CloseWebSocketFrame` was seen. If cleanup only runs in the Close branch, the application will leak resources on unexpected transport loss.

## 15. WebSocket Is Only a Transport for Application Messages

WebSocket defines how to send/receive text and binary frames, but does not define JSON schemas, authorization, correlation, or retries.

A chat protocol might define:

~~~json
{"type":"join","room":"general"}
{"type":"message","id":"m-001","room":"general","text":"xin chào"}
{"type":"ack","id":"m-001","status":"received"}
~~~

These messages are only an **application contract** example; the echo server above does not implement rooms, persistence, or ACKs. A real system needs:

- Message parsing with byte/depth/field-count limits;
- User authentication and authorization per room/command;
- Message rate limiting per user/session;
- Bounded in-flight processing, timeouts, and cleanup;
- Message IDs/idempotency keys if retries have side effects;
- Application acknowledgments if the client needs to know the server processed the message;
- Not placing credentials, full payloads, or tokens in default logs;
- Closing the connection when the authentication session expires or is revoked per policy.

### 15.1. WebSocket Does Not Guarantee Exactly-Once Delivery

TCP delivers bytes reliably within the lifetime of a valid connection, but if the connection drops right after the client sends a message, the client may not know whether the server committed the side effect. Reconnecting and resending risks executing twice.

When requiring exactly-once or effectively-once semantics, the application needs transaction semantics, deduplication, and idempotency keys. `ChannelFuture` write success, Ping/Pong, or a server echo does not replace a meaningful business application ACK.

### 15.2. ChannelId, Origin, and Sec-WebSocket-Key Are Not Identities

`Channel.id()` identifies a local connection and changes on reconnect. `Origin` is a browser-context protection policy that non-browser clients can spoof. `Sec-WebSocket-Key` is a handshake nonce. None of them is an authenticated principal.

If user permissions exist, use the verified identity and attach it to the managed connection context; reauthorize messages when needed.

### 15.3. Subprotocol Does Not Replace Schema Validation

Server and client can negotiate `Sec-WebSocket-Protocol: chat.v1`. This value helps distinguish the application protocol/version, but every message must still undergo schema and authorization validation. A client claiming `chat.v1` does not mean it is authorized to send arbitrary commands.

## 16. Backpressure, EventLoop, and ByteBuf Lifetime on Long-Lived Connections

WebSocket differs from a short HTTP request/response: a connection can live for hours while outbound data from the server exceeds the client's reading speed.

### 16.1. Two Independent Categories of Limits

| Layer | Risk | Mitigation |
|---|---|---|
| HTTP handshake | Slowloris or oversized headers | Max header size, request deadline, connection quota |
| WebSocket frame | Extremely large payload | `maxFramePayloadLength` |
| Fragmented logical message | Many small fragments forming a huge message | `WebSocketFrameAggregator` with a max |
| Application JSON | Deep nesting / too many fields | JSON parser limits and validation |
| Business async | Unbounded worker queue | Bounded executor/admission quota |
| Outbound write | Slow-reading client, growing pending bytes | `WriteBufferWaterMark`, writable events, bounded queues |
| Session lifetime | Uncleaned registries/timers | Lifecycle owner, idle/heartbeat timeouts |
| Entire server | Very many WebSocket connections | Global/max per-principal quotas, metrics |

### 16.2. Channel.isWritable Does Not Mean the Peer Has Received

~~~java
if (!ctx.channel().isWritable()) {
    // Do not keep generating unbounded outbound messages.
    // Drop, reject, coalesce, or buffer in a bounded queue per policy.
}
~~~

`Channel.isWritable()` reflects the writable state of the local outbound buffer based on Netty watermarks; it is not a browser/application ACK. Completion of a `writeAndFlush` Future also does not prove the business message was read or displayed.

### 16.3. Do Not Block the EventLoop Waiting for Writable

Wrong:

~~~java
while (!ctx.channel().isWritable()) {
    Thread.sleep(10); // Blocks the EventLoop, hurting many connections.
}
~~~

Better: observe `channelWritabilityChanged`, pause the producer, drain a bounded queue when writable, or drop real-time messages that do not need accumulation. If using an async producer, manage cancellation/deadlines and quotas by both bytes and message count.

### 16.4. Reference Counting of WebSocket Frames

`TextWebSocketFrame` and `BinaryWebSocketFrame` contain a `ByteBuf`, which is reference-counted. With `SimpleChannelInboundHandler<TextWebSocketFrame>`, the input frame is auto-released after the callback.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String snapshot = frame.text(); // Copy/convert before going async.
    applicationExecutor.execute(() -> process(snapshot));

    // Do not hold frame.content() after the default callback.
}
~~~

If forwarding the `WebSocketFrame` itself down the pipeline, understand auto-release/`retain()`. If passing a retained buffer to a worker queue, you must release it exactly once across success, failure, rejection, cancellation, timeout, and shutdown.

### 16.5. Outbound Ownership After writeAndFlush

~~~java
TextWebSocketFrame outbound =
    new TextWebSocketFrame("hello");

ctx.writeAndFlush(outbound);

// Do not call outbound.release() after handing the message off.
// The Netty pipeline/transport manages outbound lifetime.
~~~

If you allocate a buffer and discover an error **before** calling write, the caller owns the buffer and must clean it up. Do not try to release a message whose ownership was already transferred expecting to "prevent leaks"; that is usually a source of double-release.

### 16.6. Async Callbacks from Worker Threads

Netty's write API supports calling from outside the EventLoop, but if the callback mutates per-Channel state, dispatch back to the owning EventLoop to avoid races:

~~~java
service.computeAsync(snapshot).whenComplete((result, failure) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Connection already closed; do not write late.
        }

        if (failure != null) {
            // Map error safely per application protocol.
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame(result))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    });
});
~~~

This is a dispatch pattern and does not include executor rejection/cancellation handling: production must handle `RejectedExecutionException` on event loop shutdown and bound total in-flight work. Do not complete heavy futures/callbacks directly on the EventLoop if they trigger blocking user code.

## 17. Testing Handshake and Codec Switching at the Right Boundaries

A test that only invokes `EchoTextFrameHandler.channelRead0(new TextWebSocketFrame(...))` proves the echo logic, **but does not prove** HTTP Upgrade, `Sec-WebSocket-Accept`, or WebSocket masking. At least two testing levels are needed:

| Test level | Input | What is proven |
|---|---|---|
| Pure application handler | Already decoded `TextWebSocketFrame` | Business logic, ownership, outbound type |
| EmbeddedChannel full pipeline | Raw HTTP bytes then raw WebSocket bytes | HTTP decoder, policy, handshake, codec transition, and framing |
| Socket loopback integration | TCP bytes through kernel/network stack | Bind/connect, real handshake, timing, half-close |
| WSS/TLS integration | TLS handshake + Upgrade + frames | Certificate/hostname/TLS pipeline |
| Load/fault test | Slow clients, reconnects, invalid frames, proxies | Backpressure, timeouts, protocol failures, cleanup |

For this lesson, an `EmbeddedChannel` containing the full HTTP codec, gate, WS protocol handler, WS aggregator, and echo handler lets us send a **raw HTTP/1.1 request** followed by **raw masked client WebSocket frames on the same Channel**.

### 17.1. RFC Handshake Test Vector

Strings used in the test:

~~~text
Sec-WebSocket-Key:
  dGhlIHNhbXBsZSBub25jZQ==

Sec-WebSocket-Accept:
  s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

A fixed test key is appropriate for verifying the algorithm; do not hardcode the key when sending requests from a real client. Netty's `WebSocketClientHandshaker` generates a random key for real handshakes.

### 17.2. Constructing the HTTP Request

~~~java
String request =
    "GET /ws HTTP/1.1\r\n"
    + "Host: 127.0.0.1:8080\r\n"
    + "Upgrade: websocket\r\n"
    + "Connection: Upgrade\r\n"
    + "Sec-WebSocket-Version: 13\r\n"
    + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
    + "Sec-WebSocket-Protocol: chat.v1\r\n"
    + "\r\n";
~~~

`\r\n\r\n` terminates the HTTP header section, not the WebSocket connection. If the server accepts, subsequent bytes are the WebSocket frame stream.

## 18. EmbeddedChannel: From Raw HTTP to Raw WebSocket Frames

This is a JUnit 5 test for the pipeline in Section 8. The helpers build a client frame with the proper MASK bit and a fixed masking key **strictly for deterministic testing**; a production client must generate a random key per frame via Netty's encoder.

### 18.1. Complete Test Suite

~~~java
// WebSocketUpgradePipelineTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

final class WebSocketUpgradePipelineTest {
    private static final String KEY =
        "dGhlIHNhbXBsZSBub25jZQ==";
    private static final String ACCEPT =
        "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=";

    private static EmbeddedChannel server(
            AtomicBoolean handshakeComplete) {

        return new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(64 * 1024),
            new UpgradePolicyHandler(),
            new WebSocketServerProtocolHandler(
                "/ws", "chat.v1", false, 16 * 1024),
            new WebSocketFrameAggregator(64 * 1024),

            // Observe event without swallowing it from the app handler.
            new ChannelInboundHandlerAdapter() {
                @Override
                public void userEventTriggered(
                        ChannelHandlerContext ctx,
                        Object evt) throws Exception {

                    if (evt == WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE) {
                        handshakeComplete.set(true);
                    }
                    super.userEventTriggered(ctx, evt);
                }
            },
            new EchoTextFrameHandler()
        );
    }

    private static String httpUpgrade(
            String path, String origin) {

        return "GET " + path + " HTTP/1.1\r\n"
            + "Host: 127.0.0.1:8080\r\n"
            + "Upgrade: websocket\r\n"
            + "Connection: Upgrade\r\n"
            + "Sec-WebSocket-Version: 13\r\n"
            + "Sec-WebSocket-Key: " + KEY + "\r\n"
            + "Sec-WebSocket-Protocol: chat.v1\r\n"
            + (origin == null
                ? ""
                : "Origin: " + origin + "\r\n")
            + "\r\n";
    }

    /**
     * Collects outbound ByteBufs from EmbeddedChannel into bytes
     * to inspect HTTP responses or WS frames on the wire.
     * readOutbound() transfers ownership of each ByteBuf to the test.
     */
    private static ByteBuf drainBytes(EmbeddedChannel ch) {
        ByteBuf joined = Unpooled.buffer();
        Object outbound;

        while ((outbound = ch.readOutbound()) != null) {
            if (!(outbound instanceof ByteBuf)) {
                ReferenceCountUtil.release(outbound);
                joined.release();
                throw new AssertionError(
                    "Unexpected outbound message type");
            }

            ByteBuf part = (ByteBuf) outbound;
            try {
                joined.writeBytes(
                    part, part.readerIndex(), part.readableBytes());
            } finally {
                part.release();
            }
        }

        return joined; // Caller releases joined.
    }

    private static String performUpgrade(
            EmbeddedChannel ch, String path, String origin) {

        byte[] http = httpUpgrade(path, origin)
            .getBytes(StandardCharsets.US_ASCII);

        // Simulate HTTP headers split across two TCP read chunks.
        int first = 21;
        ch.writeInbound(
            Unpooled.copiedBuffer(http, 0, first));

        // Incomplete headers yet, no handshake response yet.
        assertNull(ch.readOutbound());

        ch.writeInbound(
            Unpooled.copiedBuffer(
                http, first, http.length - first));
        ch.runPendingTasks();

        ByteBuf response = drainBytes(ch);
        try {
            return response.toString(StandardCharsets.US_ASCII);
        } finally {
            response.release();
        }
    }

    /**
     * Builds a CLIENT WebSocket frame with the MASK bit.
     * Only supports short payloads; does not support extended lengths.
     */
    private static ByteBuf maskedFrame(
            int opcode, boolean fin, String text) {

        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        if (payload.length > 125) {
            throw new IllegalArgumentException(
                "test helper supports <=125 bytes");
        }

        // Fixed mask ONLY in tests, never use in real clients.
        byte[] mask = new byte[] {1, 2, 3, 4};

        ByteBuf wire = Unpooled.buffer(
            2 + mask.length + payload.length);

        wire.writeByte((fin ? 0x80 : 0) | opcode);
        wire.writeByte(0x80 | payload.length);
        wire.writeBytes(mask);

        for (int i = 0; i < payload.length; i++) {
            wire.writeByte(
                (payload[i] ^ mask[i % mask.length]) & 0xff);
        }
        return wire;
    }

    /**
     * Parses a simple SERVER outbound TEXT frame.
     * Assumes payload <126 bytes for the tests below.
     */
    private static String readServerText(ByteBuf wire) {
        assertEquals(0x81, wire.readUnsignedByte());

        int second = wire.readUnsignedByte();
        assertEquals(0, second & 0x80,
            "server must not mask outgoing frames");
        int n = second & 0x7f;
        assertTrue(n < 126);
        assertEquals(n, wire.readableBytes());

        return wire.readCharSequence(
            n, StandardCharsets.UTF_8).toString();
    }

    @Test
    void validUpgradeReturns101AndCompletesHandshake() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            assertFalse(ready.get());
            assertTrue(ch.isActive()); // TCP active before handshake.

            String reply = performUpgrade(ch, "/ws", null);
            String lower = reply.toLowerCase(Locale.ROOT);

            assertTrue(reply.startsWith(
                "HTTP/1.1 101 Switching Protocols"));
            assertTrue(lower.contains("upgrade: websocket"));
            assertTrue(lower.contains("connection: upgrade"));
            assertTrue(lower.contains(
                "sec-websocket-accept: "
                    + ACCEPT.toLowerCase(Locale.ROOT)));
            assertTrue(lower.contains(
                "sec-websocket-protocol: chat.v1"));

            assertTrue(ready.get()); // WS ready after HTTP 101.
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void disallowedOriginReceivesHttp403NotWebSocketFrame() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            String response = performUpgrade(
                ch, "/ws", "https://evil.example.test");

            assertTrue(response.startsWith("HTTP/1.1 403"));
            assertFalse(ready.get());
            ch.runPendingTasks();
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void maskedTextAfterUpgradeIsEchoedAsUnmaskedFrame() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);
            assertTrue(ready.get());

            // A raw MASKED client text frame.
            ch.writeInbound(maskedFrame(0x1, true, "hello"));

            ByteBuf outbound = drainBytes(ch);
            try {
                assertEquals("hello", readServerText(outbound));
            } finally {
                outbound.release();
            }
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedTextIsOneLogicalMessage() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);

            // Opening TEXT without FIN.
            ch.writeInbound(maskedFrame(0x1, false, "xin "));
            assertNull(ch.readOutbound());

            // Final CONTINUATION with FIN.
            ch.writeInbound(maskedFrame(0x0, true, "chào"));

            ByteBuf outbound = drainBytes(ch);
            try {
                assertEquals("xin chào",
                    readServerText(outbound));
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void pingIsAnsweredByProtocolHandler() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);
            assertTrue(ready.get());

            ch.writeInbound(maskedFrame(0x9, true, "k1"));

            ByteBuf outbound = drainBytes(ch);
            try {
                // Pong: FIN(1) + opcode 0xA.
                assertEquals(0x8A, outbound.readUnsignedByte());

                int second = outbound.readUnsignedByte();
                assertEquals(0, second & 0x80);
                assertEquals(2, second & 0x7f);

                assertEquals("k1", outbound.readCharSequence(
                    2, StandardCharsets.UTF_8).toString());
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void nonWebSocketPathGetsHttp404() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            String response = performUpgrade(ch, "/other", null);
            assertTrue(response.startsWith("HTTP/1.1 404"));
            assertFalse(ready.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 18.2. What the Test Suite Verifies

- The TCP Channel is active before the handshake, but the app is not yet permitted to send WS frames;
- HTTP headers split across two `writeInbound` calls are still parsed properly by `HttpServerCodec`;
- The response has status `101` and `Sec-WebSocket-Accept` matching the test vector;
- The subprotocol `chat.v1` is returned when both sides agree;
- A disallowed Origin produces HTTP `403` and emits no WebSocket frame;
- After Upgrade, **the same EmbeddedChannel** receives raw client masked frames and outputs server unmasked frames;
- A fragmented text message is not processed halfway through;
- Ping is handled by the protocol handler into a Pong per the demo configuration;
- Other paths are not upgraded.

### 18.3. Why Does the Test Use a Fixed Mask?

In the test, the masking key is hardcoded so bytes are easy to verify and independent of a random seed. This is valid only for a **test fixture**. RFC 6455 requires client frame masking keys to have appropriate randomness in practice; the Netty client encoder handles that. Do not copy this helper into a production WebSocket client.

### 18.4. Why Drain Multiple ByteBufs?

Netty's outbound encoder can emit HTTP response headers or WS frame headers and payloads as multiple `ByteBuf` instances. Tests must not assume one `readOutbound()` equals one HTTP response or one WebSocket frame; drain and concatenate bytes in order, then parse according to the protocol.

Once `readOutbound()` returns a `ByteBuf`, the test owns that buffer and must `release()` it; inbound bytes written via `writeInbound` belong to the pipeline and must not be released again by the caller.

### 18.5. Do Not Use EmbeddedChannel as Proof That TLS Works

`EmbeddedChannel` tests in-memory codecs/handlers. It does not perform TCP accept, TLS certificate validation, reverse proxy behavior, or kernel-level I/O. Add integration tests that open real sockets or use a standard WebSocket client with proper TLS trust verification.

## 19. Testing from a Browser and Behind a Reverse Proxy

Browsers provide the WebSocket API and handle Upgrade headers, masking, and control frames at the protocol layer; application JavaScript does not generate `Sec-WebSocket-Key` or raw `Connection: Upgrade`.

~~~javascript
// Run from a page whose Origin is accepted by the server.
const ws = new WebSocket("ws://127.0.0.1:8080/ws", ["chat.v1"]);

ws.addEventListener("open", () => {
  console.log("connected, protocol:", ws.protocol);
  ws.send("xin chào Netty");
});

ws.addEventListener("message", (event) => {
  console.log("received:", event.data);
});

ws.addEventListener("error", () => {
  // Browsers do not necessarily expose detailed HTTP handshake errors.
  console.log("WebSocket error");
});

ws.addEventListener("close", (event) => {
  console.log(event.code, event.reason, event.wasClean);
});
~~~

**Note:** The demo `UpgradePolicyHandler` only accepts Origin `https://app.example.test` or an absent Origin (for non-browser CLIs). If a development page has Origin `http://localhost:3000`, the handshake returns 403. To test with a browser, add a **specific trusted Origin** to the allowlist or serve the page from an accepted origin; do not open `Access-Control-Allow-Origin: *` and assume WebSocket is secure.

### 19.1. Browsers Cannot Arbitrarily Set the Authorization Header

The standard browser WebSocket API does not allow JavaScript to set arbitrary raw custom HTTP headers like `Authorization`. Authentication can use a validated cookie/session (with Origin validation), a browser-appropriate token mechanism, or an authentication step after opening the connection per the security contract.

If passing a token in the URL query, be aware of leaks via access logs, proxies, traces, and metrics. If misusing `Sec-WebSocket-Protocol` to carry a token, it violates negotiated subprotocol semantics and exposes data in handshake metadata. Do not treat either approach as safe by default.

### 19.2. HTTPS Pages Must Usually Use WSS

An HTTPS page connecting to `ws://` can be blocked by the browser due to mixed-content rules. Production should use `wss://` with trusted TLS certificates. Loopback `ws://127.0.0.1` in the example is for development only.

### 19.3. Reverse Proxies Must Preserve Upgrade Properly

~~~text
Browser
   │ TLS/WSS
   ▼
Reverse proxy / load balancer
   │ HTTP/1.1 Upgrade, forwards bidirectional bytes after 101
   ▼
Netty WebSocket server
~~~

The proxy must:

- Forward HTTP/1.1 `Upgrade` and `Connection` properly on every hop;
- Not continue parsing data after `101` as a new HTTP request;
- Have idle/read/write timeouts suitable for long-lived WebSockets;
- Rate-limit connections and HTTP handshake failures;
- Not trust `X-Forwarded-*` headers arbitrarily sent by clients unless coming through a trusted proxy;
- Forward/apply session identity and Origin policy consistently;
- Not assume HTTP/2 extended CONNECT shares the same wire protocol as HTTP/1.1 101.

### 19.4. What Do Socket/WSS Integration Tests Need?

When running a real server/client, verify: TCP connect, TLS handshake if WSS, HTTP 101/Accept, negotiated subprotocol, masked/unmasked frames, fragmentation, Ping/Pong, Close/timeout, reconnect, slow consumer, proxy idle timeout, and security rejections.

A test that only sees 101 does not prove framing, masking, authorization, and cleanup after hours are all correct. `EmbeddedChannel` complements logic tests, while integration tests verify socket/TLS/proxy behavior.

## 20. Troubleshooting and Operational Observability

| Symptom | Common cause | Investigation direction |
|---|---|---|
| TCP connects but Text frame is rejected | Sent before WS handshake complete | Wait for the handshake-complete event |
| Client receives HTTP 200/403/404 instead of 101 | Wrong endpoint, auth, Origin, or proxy | Inspect HTTP Upgrade request/response |
| Received 101 but client does not transition to OPEN | Wrong Accept/subprotocol/extension | Verify via Netty handshaker |
| Browser gets 403, Java CLI works | Different Origin allowlist behavior | Check Origin and session |
| Server reports protocol error after Upgrade | Invalid masking/RSV/length/opcode | Use WS decoder and verify protocol |
| Only half of a text message is processed | Forgot continuation/FIN | Use aggregator or fragmentation state |
| Vietnamese diacritics/emoji corrupted | UTF-8 decoded incorrectly at fragment boundary | Validate entire logical message |
| One Ping generates two Pongs | Both app and Netty reply | Check control-frame handlers |
| App cannot observe Pong | Protocol handler consumes/drops Pong | Adjust observer/config |
| Close frame sent but socket does not close | Missing timeout/close state cleanup | Manage closing state + deadline |
| channelInactive arrives without Close | Peer crash, RST, proxy/network drop | Clean up in channelInactive |
| Direct memory grows with uptime | Retained frames, unbounded queues | Leak detector, ownership audit |
| WSS fails | Missing TLS handler or bad certificate | TLS/hostname verification |
| Proxy disconnects after a few minutes | Short idle/read timeout | Reasonable heartbeat, proxy policy |
| Slow browser causes server OOM | Unbounded outbound backlog | Watermarks, bounded queues, drop/close |
| All clients slow down after one message | Blocking I/O on EventLoop | Async service/bounded worker pool |
| Reconnect creates duplicate subscriptions | Lifecycle/cancellation not cleaned up | Registry cleanup and session identity |
| User reads unauthorized room | Missing per-message authorization | Per-command ACL and principal |
| Retried message causes side effect twice | Missing deduplication | Idempotency key/application ACK |

### 20.1. Debugging by Layer Order

1. **Network:** Are DNS, TCP port, firewall, and proxy reachable?
2. **TLS if WSS:** Are certificate/hostname/trust/handshake valid?
3. **HTTP:** Are GET/path/Host/Upgrade/Connection/Version/Key right?
4. **Security gate:** Are Origin and authentication/authorization accepted?
5. **Handshake:** Are HTTP `101`, Accept, subprotocol, and extensions valid?
6. **Pipeline:** Have HTTP encoder/decoder switched to WebSocket codecs?
7. **Frame:** Client-side masking, opcode/FIN/length/RSV, and UTF-8?
8. **Business:** Schema, message quotas, ACL, idempotency?
9. **Liveness:** Ping/Pong/Close, channelInactive, and timer cleanup?
10. **Capacity:** EventLoop latency, worker queue, pending outbound bytes, direct memory?

### 20.2. Metrics to Monitor

- `ws_handshake_attempt_total`, `ws_handshake_rejected_total` by reason;
- `ws_active_connections` and connection lifetime;
- `ws_frames_in_total`/`frames_out_total` by type;
- `ws_messages_in_total`/`messages_out_total`;
- `ws_decode_errors_total`, oversized frames/messages;
- `ws_close_total` by normalized code/reason;
- Ping/Pong RTT, heartbeat timeouts;
- Per-Channel pending outbound bytes, non-writable duration;
- Application queue depth, message processing latency;
- EventLoop task latency and ByteBuf leak warnings.

Avoid labels containing full URIs with tokens, raw client IPs, request IDs, session IDs, or message payloads. Log handshakes/bodies according to sensitive-data policy, sampling, and rate limiting.

## 21. Hands-On Exercises

### Exercise 1 — Trace the HTTP Upgrade

Draw a diagram from TCP connect, HTTP GET Upgrade, HTTP 101, handshake-complete event, two data frames, and the Close handshake. Indicate exactly when the same `NioSocketChannel` transitions from the HTTP parser to the WebSocket codec.

### Exercise 2 — Compute Sec-WebSocket-Accept

Given `Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==` and the RFC 6455 GUID, write a unit test computing `Base64(SHA-1(key-string + GUID))` and compare the result. Explain why the Base64-decoded bytes must not be used as the input to the concatenation.

### Exercise 3 — HTTP Handshake Missing Headers

Test one by one: missing `Connection: Upgrade`, missing `Sec-WebSocket-Key`, unsupported `Sec-WebSocket-Version`, POST request method, and path other than `/ws`. Classify errors that must reject in the HTTP phase without sending `TextWebSocketFrame`.

### Exercise 4 — Origin and Session Cookies

A page at `https://evil.example.test` connects to the WebSocket server and the browser automatically attaches the session cookie. Design an Origin allowlist, session validation, and per-room ACL to prevent cross-site WebSocket hijacking. Explain why Origin is not credentials.

### Exercise 5 — Build the Netty Pipeline

Write `HttpServerCodec` → `HttpObjectAggregator` → security gate → `WebSocketServerProtocolHandler` → `WebSocketFrameAggregator` → application handler. Describe the message types passing through each handler before and after the handshake.

### Exercise 6 — Handshake Event on the Client

Implement a `WebSocketClientProtocolHandler` and `EchoClientTextHandler`. Why is calling `ctx.writeAndFlush(new TextWebSocketFrame(...))` inside `channelActive` unsafe? Move the send into `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.

### Exercise 7 — Masked WebSocket Frame

In `EmbeddedChannel`, construct a raw client TEXT frame with FIN=1, MASK=1, a 4-byte masking key, and payload `hello`. Verify that after HTTP 101 the server outputs an unmasked TEXT frame with the correct payload.

### Exercise 8 — Fragmentation and Control Interleaving

Send a TEXT fragment with FIN=0, a Ping, and a CONTINUATION with FIN=1. Prove that the application receives only one logical text message, Ping is handled, and there are no UTF-8 errors when a multi-byte character is split across a fragment boundary.

### Exercise 9 — Binary ByteBuf Ownership

Add a handler for `BinaryWebSocketFrame`. Transfer the payload to a bounded worker pool via copy or retain/release with cleanup on all paths: success, failure, queue rejection, cancellation, and channelInactive. Write a test with the leak detector.

### Exercise 10 — Heartbeat and Timeout

Design a Ping on reader/writer idle after an appropriate interval, maintaining a deadline waiting for Pong. Do not spawn a thread per Channel, and do not reply Pong twice if the protocol handler already handles it. Verify that when the peer stops responding, the connection closes and cleans up.

### Exercise 11 — Close Handshake

Client sends Close code 1000; server replies with Close and stops emitting new data frames. Test an unresponsive peer—force-close after a deadline; ensure cleanup runs even if no Close is received.

### Exercise 12 — Slow Consumer

The server needs to push 10 notifications/second to 20,000 WebSocket connections. Some clients only read 1 notification/minute. Design bounded outbound queues, watermarks, coalescing/dropping, and a disconnect policy to avoid exhausting direct memory.

### Exercise 13 — WSS and Reverse Proxy

Upgrade the server from loopback `ws://` to `wss://` behind a reverse proxy. Diagram the TLS terminator, Upgrade forwarding, authentication, Origin, idle timeouts, and log redaction. Test proper certificate/hostname validation rather than disabling TLS checks.

### Exercise 14 — Reconnect and Idempotency

A client sends an order-creation command and loses connection before receiving an ACK. Upon reconnecting, how does it know whether the server committed it? Propose a message ID, idempotency key, deduplication, and a status lookup API.

### Exercise 15 — Distinguish HTTP/1.1 and HTTP/2 WebSocket

Compare WebSocket HTTP/1.1 Upgrade with HTTP/2 extended CONNECT. Why can you not drop HTTP/1.1's `WebSocketServerProtocolHandler` directly into an HTTP/2 parent pipeline and expect it to perform a 101 handshake?

## 22. Operational Readiness Checklist for WebSocket

- [ ] Understand that HTTP/1.1 WebSocket starts with a GET Upgrade, not by opening a second TCP socket.
- [ ] Distinguish HTTP requests/responses before the handshake from WebSocket frames after the handshake.
- [ ] Ensure `Upgrade`, `Connection`, `Sec-WebSocket-Version`, and `Sec-WebSocket-Key` are valid.
- [ ] Client verifies HTTP `101` and `Sec-WebSocket-Accept`, not accepting 200/403 in place of Upgrade.
- [ ] Do not use `Sec-WebSocket-Key` as a session token.
- [ ] Have path, Host/authority, Origin, and authentication policies in place before accepting the handshake.
- [ ] Enforce authorization per action/room, not only once at handshake.
- [ ] Negotiate subprotocols and extensions explicitly; do not enable RSV/compression blindly.
- [ ] Use `WebSocketServerProtocolHandler`/`WebSocketClientProtocolHandler` and codecs in the correct order.
- [ ] Send application frames only after the handshake-complete event.
- [ ] Do not return `FullHttpResponse` for a WebSocket data message after Upgrade.
- [ ] Limit HTTP handshake size/time, WebSocket frame payload, and logical message size.
- [ ] Enforce client-to-server masking and server-to-client non-masking.
- [ ] Handle fragmented text/binary messages and UTF-8 validation.
- [ ] Have a Ping/Pong policy and define which handler owns control frames.
- [ ] Have heartbeat and liveness timeouts without blocking the EventLoop or creating a thread per connection.
- [ ] Enforce a deadline on the close handshake; force-close if the peer does not cooperate.
- [ ] Clean up in `channelInactive` even when no Close frame was received.
- [ ] Keep `ByteBuf` ownership clear across auto-release, forwarding, async workers, and outbound writes.
- [ ] Have bounded business executors, queues, and per-Channel/global quotas.
- [ ] Handle backpressure when `Channel.isWritable()==false` and limit pending bytes.
- [ ] Use TLS/WSS with proper certificate/hostname verification; do not bypass trust checks.
- [ ] Ensure reverse proxies support HTTP Upgrade and WebSocket tunneling, with timeouts/connection limits.
- [ ] Do not expose credentials in URLs, logs, or uncontrolled metric labels.
- [ ] Test HTTP 101, RFC Accept vector, Origin rejection, masked frames, fragmentation, and Ping/Pong.
- [ ] Test real sockets/TLS/proxies, reconnects, slow consumers, and graceful shutdown.

**Conclusion:** WebSocket does not open a new kind of TCP socket after starting. Under HTTP/1.1 Upgrade, the client connects over TCP/TLS and sends an **HTTP handshake**; the server validates the conditions and returns **101 Switching Protocols** with a valid `Sec-WebSocket-Accept`. Thereafter, **that very same Netty Channel** continues carrying WebSocket frames, no longer exchanging normal HTTP requests/responses. Both server and client must wait for the handshake-complete event before sending data frames, and manage masking, fragmentation, Ping/Pong, Close handshake, authentication, and `ByteBuf` ownership. When protocol handlers, backpressure, and resource limits are coordinated properly, WebSocket provides durable bidirectional connections without framing bugs, memory leaks, or security gaps.
