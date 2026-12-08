# TLS ALPN and Supported HTTP/2 Setup Mechanisms in Netty

A single TCP server can support both **HTTP/1.1** and **HTTP/2** on the same HTTPS port. However, these two protocols do not share a decoder: HTTP/1.1 starts with a textual request line and headers, whereas HTTP/2 uses a **connection preface, binary frames, SETTINGS, streams, and flow control**. If the server picks the wrong codec, the very first bytes after TLS can be completely misinterpreted. Therefore, deciding **which pipeline to install after the TLS handshake completes** is an essential part of HTTP/2.

**ALPN (Application-Layer Protocol Negotiation)** is a TLS extension allowing the client to advertise the application protocols it supports, such as `h2` and `http/1.1`, so both sides agree on the protocol for the TLS connection. In Netty, `SslHandler` handles TLS, and `ApplicationProtocolNegotiationHandler` helps select the post-handshake pipeline based on the ALPN result. If `h2` is negotiated, the application configures the HTTP/2 codec and stream handlers; if `http/1.1`, it configures HTTP/1.1 codecs. The policy when ALPN is absent or when the peer lacks HTTP/2 support must be explicit: **allow fallback** or **require HTTP/2**.

This lesson belongs to the **HTTP/2 and Extensions** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module covers building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`/reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop. This lesson focuses on **TLS ALPN and supported HTTP/2 setup mechanisms**, from negotiation models through pipelines, testing, and operations.

## 1. Learning Objectives

After this lesson, you can:

1. Explain that ALPN selects the application protocol during the **TLS handshake**, not via an HTTP header after sending a request.
2. Distinguish the tokens `h2`, `http/1.1`, and `h2c`, and know when each mechanism is appropriate.
3. Describe the path TCP connect → TLS handshake/ALPN → HTTP codec selection → HTTP/2 preface/SETTINGS → streams.
4. Configure `SslContextBuilder.applicationProtocolConfig(...)` on client and server in Netty 4.x.
5. Use `SslHandler` and `ApplicationProtocolNegotiationHandler` to choose between HTTP/2 and HTTP/1.1.
6. Distinguish `Http2FrameCodec`, `Http2MultiplexHandler`, `Http2StreamChannel`, and `Http2StreamFrameToHttpObjectCodec`.
7. Process HTTP/2 requests per stream without confusing a stream Channel with a TCP Channel.
8. Understand the roles of pseudo-headers, HTTP/2 frames, SETTINGS, and the HTTP/2 connection preface.
9. Design controlled `http/1.1` fallback or an **h2-only** policy.
10. Know why TLS certificate/hostname validation, TLS versions, cipher suites, and ALPN cannot be treated independently.
11. Distinguish TLS+ALPN from cleartext HTTP/2 prior knowledge and historical upgrade paths.
12. Diagnose failures: missing ALPN, negotiation mismatch, TLS handshake failure, wrong codec, HTTP/2 flow-control stalls, stream resets.
13. Test protocol-selection routers, HTTP handlers reused on streams, and TLS ALPN using real integration tests.
14. Avoid blocking the EventLoop or retaining `ByteBuf` beyond handler/stream lifetimes.

**Prerequisites:** Java 11+, HTTP/1.1, TLS, `ServerBootstrap`, `ChannelPipeline`, `ChannelFuture`, and Netty 4.1. Java snippets illustrate the architecture on Netty 4.x; class names and behaviors must be verified against your dependency version during Content QA/build steps.

## 2. Why Does HTTP/2 Need a Protocol Selection Mechanism?

An HTTPS port may receive requests from two kinds of clients:

~~~text
Legacy client               HTTPS port :8443                Server
   |                              |                             |
   +-- TLS + ALPN http/1.1 ------>|----> HttpServerCodec ------>|
   |                              |                             |
HTTP/2-capable client           |                             |
   +-- TLS + ALPN h2 ----------->|----> Http2FrameCodec ------>|
                                      + Http2MultiplexHandler
~~~

You **cannot** feed an HTTP/2 byte stream straight into `HttpServerCodec` expecting it to parse HTTP/2 frames. Conversely, an HTTP/1.1 request line `GET /... HTTP/1.1` is not an HTTP/2 connection preface. Codec selection must happen **before decoding application bytes**.

### 2.1. HTTP/1.1 and HTTP/2 Have Different Wire Formats

| Property | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request/response wire format | Text start line + headers + body framing | Structured binary frames |
| Concurrent requests on one TCP connection | Limited pipelining and ordered responses | Multiplexing multiple streams |
| Metadata | HTTP/1.1 headers | HTTP/2 header blocks with pseudo-headers and HPACK |
| Flow control | Heavily relies on TCP and app policy | HTTP/2 has per-stream and per-connection flow control |
| `Connection` header | Meaningful in HTTP/1.1 | Connection-specific headers forbidden in HTTP/2 |
| Body framing | `Content-Length`/chunked transfer coding | DATA frames, END_STREAM; no HTTP/1.1 chunked transfer coding |
| Core Netty codec | `HttpServerCodec`/`HttpClientCodec` | `Http2FrameCodec` and stream handlers |

ALPN only **selects the protocol**. It does not automatically install all HTTP/2 handlers, turn HTTP/2 requests into `FullHttpRequest`, or verify that the backend business dependencies are healthy.

## 3. What Is ALPN and When Does It Happen?

ALPN is defined in **RFC 7301**. The client sends a list of supported **application protocol identifiers** during the TLS handshake. The server selects an allowed protocol under shared policy, and the result is conveyed via the TLS mechanism.

~~~mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server
    C->>S: TCP connect
    C->>S: TLS ClientHello + ALPN [h2, http/1.1]
    S-->>C: TLS handshake + selected ALPN h2
    Note over C,S: Certificate / trust / hostname verified
    Note over C,S: TLS handshake succeeded
    C->>S: HTTP/2 client connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS(:method=GET,:path=/health) stream 1
    S-->>C: HEADERS(:status=200), DATA, END_STREAM
~~~

The details of how the ALPN extension is exchanged differ between TLS 1.2 and TLS 1.3, yet at the Netty layer you normally **observe the result after the TLS handshake** via `SslHandler.applicationProtocol()` or a dedicated handler.

### 3.1. Common ALPN Identifiers

| Identifier | Meaning | Notes |
| --- | --- | --- |
| `h2` | HTTP/2 over TLS | Protocol identifier used in ALPN |
| `http/1.1` | HTTP/1.1 over TLS | Available as fallback |
| `h2c` | HTTP/2 cleartext | **Not** a token to substitute for `h2` in TLS ALPN |
| `h3` | HTTP/3 | Runs over QUIC, not the TCP-over-TLS path of this lesson |

**Do not send an HTTP request with `Upgrade: h2c` over a TLS connection thinking it equals ALPN.** `h2` is selected during the TLS handshake; `h2c` belongs to cleartext HTTP/2 deployments, and legacy HTTP/1.1 upgrade paths must be evaluated separately.

### 3.2. Who Selects the Protocol?

The client advertises a list. The server selects based on **protocols supported by both sides** and policy. If the client supports only `http/1.1`, the server can select HTTP/1.1 if permitted; if the client advertises `h2` and `http/1.1`, the server can choose `h2` if server/policy supports it.

**The client's advertised order does not force the server to always pick the first element.** Selection depends on implementation/policy, and the negotiated outcome is the source of truth for configuring the pipeline.

### 3.3. What If There Is No Common Protocol?

A connection may fail during the TLS handshake or finish without a selected ALPN protocol, depending on peers and TLS policy. The application must decide:

- **Dual-protocol endpoint:** may fall back to HTTP/1.1 if allowed and no TLS security error occurred.
- **H2-only endpoint:** rejects missing `h2`; closes the connection and records the reason clearly.
- **Unsupported selection:** do not try to parse another protocol; close the connection and classify the error.

Never fall back to plaintext when TLS has failed; that is an unacceptable security downgrade.

## 4. Distinguish Four Readiness Stages

~~~mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTING
    TCP_CONNECTING --> TLS_HANDSHAKING: transport connected
    TCP_CONNECTING --> FAILED: connect error
    TLS_HANDSHAKING --> PROTOCOL_SELECTED: TLS and ALPN success
    TLS_HANDSHAKING --> FAILED: certificate/cipher/handshake error
    PROTOCOL_SELECTED --> H2_INITIALIZING: selected h2
    PROTOCOL_SELECTED --> H1_READY: selected http/1.1
    H2_INITIALIZING --> H2_READY: HTTP/2 preface/SETTINGS handled
    H2_INITIALIZING --> FAILED: protocol error
    H1_READY --> CLOSED: connection close
    H2_READY --> CLOSED: GOAWAY / transport close
    FAILED --> CLOSED: cleanup
~~~

These signals are not equivalent:

| Event | What is known | What cannot yet be assumed |
| --- | --- | --- |
| `connectFuture.isSuccess()` | TCP connection succeeded | TLS or HTTP/2 is ready |
| `channelActive` | Transport Channel is active | Handshake is complete |
| `SslHandler.handshakeFuture().isSuccess()` | TLS handshake succeeded | HTTP/2 settings/streams have been processed |
| `SslHandler.applicationProtocol()` = `h2` | HTTP/2 negotiated via ALPN | Server business logic can serve every request |
| HTTP/2 initial SETTINGS processed | HTTP/2 connection state exists | A specific stream is authorized and has capacity |
| HEADERS/response finished | One request stream got a response | Other requests are guaranteed to succeed |

**Do not confuse `Channel.isActive()` with `HTTP/2 is ready`.** A request should only be issued once the right codec pipeline is installed and protocol-level state permits it.

## 5. HTTP/2 Connection Preface and SETTINGS

Once `h2` is selected by ALPN over TLS, the client begins HTTP/2 framing. HTTP/2 defines a **client connection preface** consisting of a special preamble string plus a SETTINGS frame; the server sends its SETTINGS frame as the server connection preface.

~~~text
Client connection preface (ASCII):
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n

Then:
SETTINGS frame

Server's initial HTTP/2 frame:
SETTINGS
~~~

In Netty, `Http2FrameCodec` handles HTTP/2 connection-level framing/preface/settings. **Do not manually write the preface string** when already using the codec; doing so can duplicate the preface or corrupt framing.

### 5.1. Frames to Recognize

| Frame | Primary role |
| --- | --- |
| `SETTINGS` | Negotiate HTTP/2 connection parameters |
| `HEADERS` | Request/response headers for a stream |
| `DATA` | Body bytes for a stream |
| `WINDOW_UPDATE` | Replenish flow-control window |
| `RST_STREAM` | Cancel/error a single stream |
| `PING` | Connection-level frame to measure round-trip liveness |
| `GOAWAY` | Signal stopping new streams/closing connection per policy |
| `CONTINUATION` | Continue a header block when needed |
| `PRIORITY` | Protocol/version-dependent priority info; does not replace resource limits |

Other related frames need not appear in basic examples. The key point is that **HEADERS/DATA have a stream ID**, while SETTINGS and several other frames are **connection-level**.

### 5.2. Pseudo-Headers Differ from HTTP/1.1 Request Lines

An HTTP/2 GET request can be represented as:

~~~text
:method: GET
:scheme: https
:authority: localhost:8443
:path: /health
accept: text/plain
~~~

There is no `GET /health HTTP/1.1` request line on the HTTP/2 wire. An HTTP/2 response carries `:status: 200` instead of an HTTP/1.1 status line.

HTTP/2 header field names are lowercase; `Connection`, `Keep-Alive`, and `Transfer-Encoding: chunked` are examples that must not be carried directly into HTTP/2 as in HTTP/1.1. The `te` field has only a narrow exception for the value `trailers` per HTTP/2 rules.

## 6. Netty HTTP/2: TCP Channel and Stream Channels

In Netty, there are typically two Channel layers:

- **Parent TCP Channel:** one TLS/HTTP/2 connection carrying `SslHandler`, `Http2FrameCodec`, and `Http2MultiplexHandler`.
- **Child Http2StreamChannel:** an individual HTTP/2 stream managed by Netty with its own pipeline for handling that stream's request/response.

~~~mermaid
flowchart TD
    Socket["TCP Channel / TLS SslHandler"] --> H2Codec["Http2FrameCodec"]
    H2Codec --> Mux["Http2MultiplexHandler"]
    Mux --> S1["Http2StreamChannel #1"]
    Mux --> S3["Http2StreamChannel #3"]
    Mux --> S5["Http2StreamChannel #5"]
    S1 --> Handler1["Stream pipeline / business handler"]
    S3 --> Handler3["Stream pipeline / business handler"]
    S5 --> Handler5["Stream pipeline / business handler"]
~~~

**Do not call `close()` on the parent TCP Channel when you only want to close a single request stream.** A stream can finish or be reset individually while sibling streams remain active. Conversely, closing the parent Channel affects every stream.

### 6.1. Common Netty Types

| Type | Role |
| --- | --- |
| `SslContext`/`SslHandler` | TLS handshake, ALPN, and TLS encryption/decryption |
| `ApplicationProtocolNegotiationHandler` | Selects pipeline based on negotiated protocol |
| `HttpServerCodec` | HTTP/1.1 server decode/encode |
| `Http2FrameCodec` | HTTP/2 frames and connection state |
| `Http2MultiplexHandler` | Multiplexes frames into stream Channels |
| `Http2StreamChannelBootstrap` | Actively opens streams on the client side |
| `Http2StreamFrameToHttpObjectCodec` | Bridges per-stream HTTP/2 frames to HTTP/1.1-like HTTP objects |
| `HttpObjectAggregator` | Combines body into FullHttpRequest/Response **when placed inside stream pipeline** |
| `Http2Settings` | Connection-level settings negotiated via SETTINGS |
| `Http2Headers`/`Http2HeadersFrame` | HTTP/2 metadata including pseudo-headers |
| `Http2DataFrame` | Stream body bytes |

### 6.2. Http2StreamFrameToHttpObjectCodec Is a Bridge, Not HTTP/1.1 on the Wire

`Http2StreamFrameToHttpObjectCodec(true)` translates HTTP/2 frames of **one stream** into corresponding `HttpRequest`/`HttpContent` objects so handlers expecting HTTP objects can be reused.

~~~text
HTTP/2 wire frames
    |
    +-- Http2FrameCodec
    |
    +-- Http2MultiplexHandler
             |
             +-- stream Channel
                      |
                      +-- Http2StreamFrameToHttpObjectCodec(true)
                      +-- HttpObjectAggregator(8 KiB)
                      +-- SimpleChannelInboundHandler<FullHttpRequest>
~~~

HTTP/2 **is still HTTP/2** on the parent Channel. The bridge only creates a convenient object model for each stream's handler. `HttpServerCodec` must **not** be inserted into each HTTP/2 stream as a raw HTTP/1.1 byte parser.

### 6.3. Limits When Using FullHttpRequest on a Stream

Aggregating bodies simplifies the API, yet each HTTP/2 connection can hold many concurrent streams. If each stream aggregates an 8 MiB body without concurrency limits, RAM usage can explode. Production needs quotas for total concurrent streams, body bytes per stream, and aggregate pending bytes—not just a single `maxContentLength`.

## 7. Configuring SslContextBuilder and ALPN

Netty 4.x uses `ApplicationProtocolConfig` to describe the negotiation policy.

### 7.1. Creating an ALPN Config for Dual Protocol

~~~java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;

static ApplicationProtocolConfig alpnConfig() {
    return new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1
    );
}
~~~

Here:

- `Protocol.ALPN`: uses TLS ALPN.
- `NO_ADVERTISE`: specifies selector behavior when no matching protocol is found per API policy.
- `ACCEPT`: configures TLS-layer listener behavior on protocol mismatch; **does not** replace allow-list checks in the application handler.
- The list `HTTP_2` and `HTTP_1_1`: application protocols the endpoint can support.
- Ordering can influence selection depending on implementation/provider; the negotiated result must be verified at runtime.

**Do not use `SelectedListenerFailureBehavior.ACCEPT` as an excuse to accept arbitrary unknown protocols.** `ApplicationProtocolNegotiationHandler` in the example still explicitly checks `h2`/`http/1.1` and closes when outside policy.

### 7.2. Server-Side TLS Context

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;

File certChainPem = new File(args[0]);
File privateKeyPem = new File(args[1]);

SslContext sslContext = SslContextBuilder
    .forServer(certChainPem, privateKeyPem)
    .applicationProtocolConfig(alpnConfig())
    .build();
~~~

This is a **real TLS** server, not plain TCP. Production requires valid certificates/keys, protected private keys, certificate rotation support, policy-compliant TLS versions/cipher suites, and an ALPN-capable TLS provider.

Do not log private keys, passwords, or certificate secrets. Never hardcode PEM keys in lessons or repositories.

### 7.3. SslHandler Must Precede the Application Protocol Handler

~~~java
@Override
protected void initChannel(SocketChannel channel) {
    channel.pipeline()
        .addLast("tls", sslContext.newHandler(channel.alloc()))
        .addLast("alpn",
            new HttpProtocolNegotiationHandler(false));
}
~~~

`newHandler(channel.alloc())` creates a per-connection `SslHandler`. Never reuse one `SslHandler` across multiple Channels; the TLS engine/state is bound to a single connection.

### 7.4. What If the TLS Handshake Fails?

Handshake failures can stem from trust/certificates, protocol versions, ciphers, key exchange, handshake timeouts, or peer disconnect. In that case, no valid HTTP pipeline exists to serve requests. Emit appropriate metrics, clean up the connection, and **never fall back to plaintext HTTP**.

## 8. Selecting the Pipeline with ApplicationProtocolNegotiationHandler

`ApplicationProtocolNegotiationHandler` is designed for installing handlers based on the protocol chosen by TLS/ALPN. An implementation can configure:

- `h2` → `Http2FrameCodecBuilder.forServer().build()` + `Http2MultiplexHandler`;
- `http/1.1` → `HttpServerCodec` + `HttpObjectAggregator` + application handler;
- unsupported protocol → close;
- if policy requires h2 → reject HTTP/1.1 even if TLS could negotiate it.

### 8.1. Extracting a Testable Protocol-Choice Helper

~~~java
import io.netty.handler.ssl.ApplicationProtocolNames;

enum ProtocolChoice {
    HTTP2, HTTP1
}

static ProtocolChoice chooseProtocol(
        String negotiated, boolean requireHttp2) {

    if (ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
        return ProtocolChoice.HTTP2;
    }

    if (!requireHttp2 &&
            ApplicationProtocolNames.HTTP_1_1.equals(negotiated)) {
        return ProtocolChoice.HTTP1;
    }

    throw new IllegalArgumentException(
        "Unsupported or forbidden ALPN protocol");
}
~~~

In the example, when `ApplicationProtocolNegotiationHandler` uses an `http/1.1` fallback for missing ALPN, `configurePipeline` sees it as selecting the fallback. If an environment needs to distinguish *HTTP/1.1 explicitly selected by ALPN* from *HTTP/1.1 reached by fallback due to missing ALPN*, inspect `SslHandler.applicationProtocol()` as well and apply separate metrics/policy.

### 8.2. When to Enforce h2-Only?

- gRPC over HTTP/2 or APIs requiring HTTP/2.
- Service mesh/cluster contracts specifying peers must support h2.
- Deployments gating client versions with interoperability tests.

In such cases, client/server should not silently fall back to HTTP/1.1 if doing so breaks semantics. **Both ALPN configuration and application-level policy must align.**

## 9. Complete Netty Server: HTTPS with ALPN h2 or http/1.1

The following example uses **one HTTPS listener**. The server chooses the pipeline after the TLS handshake; both paths ultimately run a simple handler returning `hello h2` or `hello http/1.1` for `GET /hello`. HTTP/2 uses the bridge to `FullHttpRequest` to demonstrate sharing business logic.

### 9.1. AlpnHttpServer.java

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.codec.http2.*;
import io.netty.handler.ssl.*;

import java.io.File;
import java.nio.charset.StandardCharsets;

public final class AlpnHttpServer {

    private static final int MAX_BODY_BYTES = 8192;

    static ApplicationProtocolConfig alpnConfig() {
        return new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1);
    }

    enum ProtocolChoice {
        HTTP2, HTTP1
    }

    static ProtocolChoice chooseProtocol(
            String negotiated, boolean requireHttp2) {
        if (ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
            return ProtocolChoice.HTTP2;
        }
        if (!requireHttp2 &&
                ApplicationProtocolNames.HTTP_1_1.equals(negotiated)) {
            return ProtocolChoice.HTTP1;
        }
        throw new IllegalArgumentException(
            "Unsupported or forbidden ALPN protocol");
    }

    static final class HttpProtocolNegotiationHandler
            extends ApplicationProtocolNegotiationHandler {

        private final boolean requireHttp2;

        HttpProtocolNegotiationHandler(boolean requireHttp2) {
            // Fallback if TLS handshake completes without ALPN.
            // Under h2-only policy, the helper below rejects this.
            super(ApplicationProtocolNames.HTTP_1_1);
            this.requireHttp2 = requireHttp2;
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx,
                String protocol) throws Exception {

            // Never trust an unknown or forbidden protocol.
            ProtocolChoice choice =
                chooseProtocol(protocol, requireHttp2);

            if (choice == ProtocolChoice.HTTP2) {
                configureHttp2(ctx);
            } else {
                configureHttp1(ctx);
            }
        }

        private void configureHttp2(ChannelHandlerContext ctx) {
            ctx.pipeline().addLast(
                "h2-frame",
                Http2FrameCodecBuilder.forServer().build());

            ctx.pipeline().addLast(
                "h2-multiplex",
                new Http2MultiplexHandler(
                    new ChannelInitializer<Channel>() {
                        @Override
                        protected void initChannel(Channel stream) {
                            // This is the pipeline for ONE stream.
                            stream.pipeline()
                                .addLast("h2-to-http",
                                    new Http2StreamFrameToHttpObjectCodec(
                                        true))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(
                                        MAX_BODY_BYTES))
                                .addLast("app",
                                    new HelloHandler(true));
                        }
                    }));
        }

        private void configureHttp1(ChannelHandlerContext ctx) {
            ctx.pipeline()
                .addLast("http1-codec",
                    new HttpServerCodec(
                        4096, 8192, 8192))
                .addLast("http1-aggregate",
                    new HttpObjectAggregator(MAX_BODY_BYTES))
                .addLast("http1-app",
                    new HelloHandler(false));
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Classify TLS/ALPN/HTTP errors;
            // do not log credentials or raw payloads.
            ctx.close();
        }
    }

    static final class HelloHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {

        private final boolean http2;

        HelloHandler(boolean http2) {
            this.http2 = http2;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                FullHttpRequest req) {

            HttpResponseStatus status;
            String text;

            if (!req.decoderResult().isSuccess()) {
                status = HttpResponseStatus.BAD_REQUEST;
                text = "bad request\n";
            } else if (HttpMethod.GET.equals(req.method())
                    && "/hello".equals(req.uri())) {
                status = HttpResponseStatus.OK;
                text = http2
                    ? "hello h2\n" : "hello http/1.1\n";
            } else {
                status = HttpResponseStatus.NOT_FOUND;
                text = "not found\n";
            }

            ByteBuf body = Unpooled.copiedBuffer(
                text, StandardCharsets.UTF_8);

            // Stream bridge converts response object to
            // HTTP/2 HEADERS/DATA when http2=true.
            FullHttpResponse res =
                new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1, status, body);

            res.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");

            HttpUtil.setContentLength(
                res, body.readableBytes());

            boolean keepAlive = true;
            if (!http2) {
                keepAlive = HttpUtil.isKeepAlive(req);
                HttpUtil.setKeepAlive(res, keepAlive);
            }
            // Do not add Connection header for HTTP/2.

            ChannelFuture write = ctx.writeAndFlush(res);
            write.addListener(
                ChannelFutureListener.CLOSE_ON_FAILURE);

            if (!http2 && !keepAlive) {
                write.addListener(ChannelFutureListener.CLOSE);
            }
            // HTTP/2 ends at stream level via END_STREAM;
            // do not close parent TCP Channel per request.
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // For HTTP/2: ctx is a stream child Channel;
            // closing the stream does not close the TCP connection.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println(
                "Usage: java AlpnHttpServer cert.pem key.pem");
            return;
        }

        SslContext serverTls = SslContextBuilder
            .forServer(
                new File(args[0]),
                new File(args[1]))
            .applicationProtocolConfig(alpnConfig())
            .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("tls",
                                serverTls.newHandler(ch.alloc()))
                            .addLast("alpn",
                                new HttpProtocolNegotiationHandler(
                                    false)); // allow HTTP/1.1 fallback
                    }
                });

            Channel listener = bootstrap
                .bind("127.0.0.1", 8443)
                .sync() // Main thread, not EventLoop.
                .channel();

            System.out.println(
                "ALPN HTTPS on https://127.0.0.1:8443");

            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 9.2. How to Read the Code

**When a TCP connection is accepted:**

1. Create an individual `SslHandler` from the server's `SslContext`.
2. Add `ApplicationProtocolNegotiationHandler` after TLS.
3. TLS handshake runs asynchronously on the EventLoop.
4. The negotiation handler receives the ALPN result and installs **one** matching pipeline.
5. For `h2`, the HTTP/2 frame codec/multiplexer handles the connection and creates stream child Channels.
6. For `http/1.1`, the HTTP server codec and aggregator handle HTTP/1.1 requests.
7. The business handler returns a full response, while the outbound path goes through the **selected** protocol's codec rather than the same wire encoder.

### 9.3. Avoid Installing Both Parsers Simultaneously

Wrong:

~~~java
// Wrong: two decoders with different wire formats parsing the same stream.
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(Http2FrameCodecBuilder.forServer().build());
~~~

The ALPN handler must **choose only one protocol** for the connection. If designing cleartext h2c supporting HTTP/1.1 upgrade, it needs a dedicated state-transitioning handler rather than placing two parsers side by side as above.

### 9.4. Why Does HelloHandler Use the HTTP/1.1 Object Model for HTTP/2?

`Http2StreamFrameToHttpObjectCodec(true)` produces HTTP objects so business handlers receive `FullHttpRequest` and create `FullHttpResponse` after aggregation. Objects carrying `HttpVersion.HTTP_1_1` at the compatibility layer **do not mean data on the TLS wire switched to HTTP/1.1**. The stream codec translates metadata/bodies into HTTP/2 HEADERS/DATA.

Do not pass HTTP/1.1 connection-specific headers or `Transfer-Encoding: chunked` through the bridge. For optimal HTTP/2 handling, process `Http2HeadersFrame` and `Http2DataFrame` directly instead of using the bridge.

### 9.5. Notes on Errors and Body Size

`HttpObjectAggregator(MAX_BODY_BYTES)` runs **per stream**, bounding full body size on a single stream. It does not automatically bound total active streams, request counts, total RAM, or business latency. High-load HTTP/2 endpoints need limits at both connection and stream levels.

### 9.6. Sample Certificate and Hostname

The server binding `127.0.0.1` dictates only the socket address. TLS clients verify hostname/IP against the **certificate's SAN**. If the certificate has only DNS SAN `localhost`, the client should use `https://localhost:8443` and endpoint identification for `localhost`, even while the server binds loopback. Never disable hostname verification when URL and certificate mismatch.

## 10. TLS Client: ALPN, Trust, and Hostname Verification

HTTP/2 clients must also configure ALPN. Advertising `h2` alone is insufficient: peer authentication and awaiting handshake completion are required.

### 10.1. Client SslContext Configuration

~~~java
import io.netty.handler.ssl.*;
import java.net.InetSocketAddress;
import javax.net.ssl.SSLParameters;

SslContext clientTls = SslContextBuilder.forClient()
    .applicationProtocolConfig(
        new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1))
    .build();

// Inside ChannelInitializer<SocketChannel>:
String serverHost = "localhost";
int serverPort = 8443;

SslHandler ssl = clientTls.newHandler(
    ch.alloc(), serverHost, serverPort);

SSLParameters parameters =
    ssl.engine().getSSLParameters();

parameters.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(parameters);

ch.pipeline().addLast("tls", ssl);
~~~

**Explanation:**

- `SslContextBuilder.forClient()` creates the client TLS context.
- A trust manager matching your runtime/trust store must verify the chain; custom trust roots can be configured for internal CAs.
- `newHandler(..., serverHost, serverPort)` supplies peer host/port to the engine; SNI/certificate-name behavior must be verified per provider.
- `setEndpointIdentificationAlgorithm("HTTPS")` enforces endpoint identity verification per standard rules.
- Never use `InsecureTrustManagerFactory` or trust-all to bypass certificate errors in production.
- For self-signed certs in tests, configure the **test** certificate into the client's trust store instead of disabling verification.

### 10.2. Observing handshakeFuture

~~~java
SslHandler ssl =
    ctx.pipeline().get(SslHandler.class);

ssl.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        // TLS trust/cert/version/cipher/handshake failure.
        ctx.close();
        return;
    }

    String protocol = ssl.applicationProtocol();

    if (!ApplicationProtocolNames.HTTP_2.equals(protocol)
            && !ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
        // No acceptable protocol per client policy.
        ctx.close();
        return;
    }

    // HTTP codec selection must run once based on
    // ALPN result; never send HTTP/1.1 bytes when h2 was chosen.
});
~~~

This snippet illustrates watching the handshake, not a complete client: production must install codecs and process requests through proper handlers. With `ApplicationProtocolNegotiationHandler`, pipeline switching happens in `configurePipeline` rather than installing codecs in both places.

### 10.3. When the Client Requires h2-Only

~~~java
String negotiated = ssl.applicationProtocol();

if (!ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
    // Do not send an HTTP/1.1 request just to "try anyway."
    failCaller(new IllegalStateException(
        "HTTP/2 required but ALPN did not select h2"));
    ctx.close();
}
~~~

`failCaller(...)` is an application helper completing the caller's promise/future with an error. Never automatically retry in plaintext when TLS negotiation or identity verification fails.

## 11. HTTP/2 Client Sending Requests Over Streams

Once a Netty client has negotiated `h2` and installed:

~~~java
pipeline.addLast(
    "h2-frame",
    Http2FrameCodecBuilder.forClient().build());

pipeline.addLast(
    "h2-multiplex",
    new Http2MultiplexHandler(
        new ChannelInboundHandlerAdapter()));
~~~

a new HTTP/2 request is typically sent via an `Http2StreamChannel`, rather than writing a `FullHttpRequest` as a raw TCP message to the parent Channel.

### 11.1. Creating Outbound Streams with Http2StreamChannelBootstrap

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http2.*;
import io.netty.util.concurrent.Future;

// parent is a TCP/TLS Channel that negotiated h2 and
// has Http2FrameCodec + Http2MultiplexHandler installed.
Http2StreamChannelBootstrap streams =
    new Http2StreamChannelBootstrap(parent)
        .handler(new SimpleChannelInboundHandler<Http2StreamFrame>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx,
                    Http2StreamFrame frame) {
                // Stream response HEADERS/DATA.
                // Content frame is ref-counted; handler auto-releases.
            }

            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable error) {
                ctx.close();
            }
        });

Future<Http2StreamChannel> opening = streams.open();

opening.addListener(future -> {
    if (!future.isSuccess()) {
        // Complete caller promise with failure cause.
        return;
    }

    Http2StreamChannel stream =
        (Http2StreamChannel) future.getNow();

    Http2Headers headers = new DefaultHttp2Headers()
        .method("GET")
        .scheme("https")
        .authority("localhost:8443")
        .path("/hello");

    stream.writeAndFlush(
        new DefaultHttp2HeadersFrame(headers, true))
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
});
~~~

`DefaultHttp2HeadersFrame(headers, true)` sets `END_STREAM` on HEADERS for a bodyless GET. With a body, send HEADERS without end-stream followed by DATA frame(s), marking end-stream on the final frame.

### 11.2. Distinguish Parent and Stream Lifetimes

- `parent.close()` terminates the HTTP/2 connection and all associated streams.
- `stream.close()` affects that stream.
- Each HTTP/2 request has its own deadline/response future.
- `GOAWAY` signals stopping acceptance of new streams or shutdown; it does not prove all prior streams completed.
- `RST_STREAM` normally indicates the stream was reset/canceled; fail the promise and release pending stream buffers.
- Stream IDs are protocol artifacts, not user IDs or credentials.

### 11.3. Never Call .sync() Inside an EventLoop Callback

`streams.open()` returns an asynchronous future. Never call `opening.sync()` inside `channelActive` or a handler because the EventLoop must run to create the stream. Use a listener; when waiting in a separate main/test thread, `await` with a deadline rather than blocking the EventLoop.

## 12. What Does ALPN Select and How Far Is Fallback Allowed?

### 12.1. Case Matrix

| Client advertises | Server support/policy | Valid outcome |
| --- | --- | --- |
| `[h2, http/1.1]` | `h2` and `http/1.1` | Select h2 or http/1.1 per policy, install right codec |
| `[http/1.1]` | HTTP/1.1 fallback allowed | Select http/1.1 |
| `[h2]` | H2-only | Select h2 if TLS/provider supports it |
| `[http/1.1]` | H2-only | Do not allow serving HTTP/1.1 requests |
| No ALPN | Dual-protocol server with fallback | May use HTTP/1.1 under explicit policy |
| No ALPN | H2-only | Reject/close; do not assume h2 |
| ALPN chooses unknown protocol | Router supports only h2/h1 | Reject/close |
| TLS handshake failed | Any | Use no HTTP parser, never fall back to plaintext |

### 12.2. When Is HTTP/1.1 Fallback Necessary?

Many HTTPS services serve both legacy browsers/clients and modern clients. If an API endpoint has compatible semantics across both wire protocols, `http/1.1` fallback can make sense. Still, the application must check semantics:

- gRPC requires HTTP/2 for standard protocol operation.
- HTTP/2 multiplexing does not exist on HTTP/1.1 fallback.
- Concurrency/connection pooling behavior differs.
- HTTP/1.1 connection-specific headers differ from HTTP/2.
- Timeouts, flow control, and request sequencing differ.

Do not keep running a handler written exclusively for HTTP/2 frames simply because ALPN fell back to HTTP/1.1.

### 12.3. What Is a Downgrade Attack?

An attacker must not be allowed to force an h2-only client to silently drop to plaintext or a protocol failing security policy. ALPN travels inside the TLS handshake, yet the application must still verify the selected protocol, identity/trust, and **minimum security level**. In h2-required environments, do not trust a client merely because it connected to port 8443.

## 13. h2c: HTTP/2 Without TLS

**ALPN belongs to TLS**, so it cannot be applied directly to a cleartext TCP connection. Cleartext HTTP/2 is commonly denoted by `h2c`, though two distinct startup modes exist in different contexts:

### 13.1. Prior Knowledge

Client and server **know in advance** that the peer speaks cleartext HTTP/2 (via configuration or out-of-band agreement). The client sends the HTTP/2 connection preface immediately over non-TLS TCP; the server needs the HTTP/2 pipeline from byte zero.

~~~text
Client connects to cleartext TCP port
    |
    v
Client sends HTTP/2 preface
    |
    v
Server Http2FrameCodec
    |
    v
HTTP/2 SETTINGS and streams
~~~

Do not use `SslHandler` or `ApplicationProtocolNegotiationHandler` on that cleartext port. Without TLS, traffic is not protected against eavesdropping or tampering just because it is HTTP/2.

### 13.2. Legacy HTTP/1.1 Upgrade: h2c

Older implementations/specs describe upgrading from HTTP/1.1 to cleartext HTTP/2 via `Upgrade: h2c` and `HTTP2-Settings`. Netty provides handlers for this path in suitable configurations, such as `CleartextHttp2ServerUpgradeHandler` combined with HTTP/1.1 codec/upgrade handlers.

However, **RFC 9113 defines no general mechanism for negotiating HTTP/2 for `http://` URIs**, and the upgrade path from RFC 7540 is historical/interop context. Therefore do not assume every modern client/server or intermediary supports h2c upgrade. If required, document the deployment profile and Netty version clearly and test interoperability; otherwise prefer HTTPS+ALPN or h2c prior knowledge inside controlled trusted networks.

### 13.3. Comparing Setup Paths

| Option | TLS? | How protocol is selected | Use case |
| --- | --- | --- | --- |
| HTTPS + ALPN `h2` | Yes | TLS handshake | Standard HTTP/2 over HTTPS |
| HTTPS + ALPN `http/1.1` | Yes | TLS handshake | HTTP/1.1 fallback |
| h2c prior knowledge | No | Out-of-band configuration | Internal pre-configured cleartext h2 |
| Legacy HTTP/1.1 Upgrade h2c | No | Upgrade sequence in HTTP/1.1 | Compatibility with specific implementations |
| HTTPS H2-only | Yes | Mandatory ALPN `h2` | APIs supporting HTTP/2 exclusively |

**Do not confuse h2c with h3.** HTTP/3 uses QUIC with integrated TLS handshake, a different spec and transport; a Netty HTTP/2 TCP pipeline does not decode QUIC packets.

## 14. TLS Providers, TLS Versions, and Cipher Suites

Netty can use TLS providers such as the JDK SSL engine or an OpenSSL-compatible provider depending on environment/dependencies. ALPN must be supported by the provider/runtime; capabilities and defaults vary by JDK/Netty version.

### 14.1. Pre-Deployment Capability Checks

- Java version has proper ALPN support (Java 11+ is a convenient choice for demos).
- Netty 4.x dependencies include the relevant HTTP/2 classes and TLS provider.
- Both server and client TLS contexts advertise valid protocols.
- Certificate, chain, and private key load properly.
- Trust manager/hostname verification is enabled on the client.
- TLS 1.2+ is configured per HTTP/2 security requirements; prefer TLS 1.3 where suitable.
- With TLS 1.2, avoid cipher suites restricted/forbidden by the HTTP/2 specification.
- Reverse proxies/LBs may terminate TLS and perform ALPN at **another hop**: verify which endpoint actually negotiates.

### 14.2. Enabling h2 in the ALPN List Alone Does Not Ensure Compatibility

If a server advertises h2 while allowing TLS configurations that violate HTTP/2 security constraints or lacking an HTTP/2 codec, clients may complete the handshake only to fail on requests with `PROTOCOL_ERROR`/`INADEQUATE_SECURITY`. Test the protocol **after the handshake**.

### 14.3. Certificate Validation vs HTTP/2 Readiness

~~~text
TCP connected
  != TLS authenticated
  != ALPN selected h2
  != HTTP/2 SETTINGS processed
  != application request authorized
  != backend request succeeded
~~~

Each step has distinct observability and timeouts. Never treat `Channel.isActive()` or handshake success as sole proof of business health.

## 15. HTTP/2 Flow Control and Backpressure

HTTP/2 provides **stream-level and connection-level flow control**. A stream may be unable to send DATA due to an exhausted window even while the parent TCP Channel remains active; sibling streams may proceed or also stall if the connection window is depleted.

~~~mermaid
flowchart LR
    Producer["Business producer"] --> Bounded["Bounded stream queue"]
    Bounded --> Window{"Stream & connection<br/>flow-control windows"}
    Window -->|"Credit available"| Frames["DATA frames"]
    Window -->|"None"| Pause["Pause / wait for WINDOW_UPDATE"]
    Frames --> TCP["TLS / TCP buffers"]
~~~

### 15.1. Two Kinds of Backpressure

| Layer | Signal | Action required |
| --- | --- | --- |
| HTTP/2 stream window | Insufficient credit to send DATA on stream | Wait for window update, bound queues |
| HTTP/2 connection window | Connection-wide credit constrained | Share fairly across streams |
| Netty/TCP outbound buffering | `Channel.isWritable()`/watermarks | Throttle producer, bound pending bytes |
| Business executor | Queue/task saturation | Bounded reject/defer |
| Slow-reading client | Response deadline/byte backlog | Cancel/timeout stream per policy |

Never assume `isWritable()==true` means the peer received DATA or has infinite HTTP/2 flow-control credit. The HTTP/2 codec manages protocol frames/windows, while **the app must still cap memory and in-flight work**.

### 15.2. Never Block the EventLoop Waiting for WINDOW_UPDATE

Wrong:

~~~java
while (!stream.isWritable()) {
    Thread.sleep(10); // WRONG if running on EventLoop.
}
~~~

Use async listeners, `channelWritabilityChanged`, bounded queues, and HTTP/2-compatible APIs. One slow stream must never stall an entire worker EventLoop with synchronous waiting.

### 15.3. Multiplexing Does Not Remove TCP Limits

Multiple streams sharing a TCP connection still share TCP congestion control, packet loss, and socket buffers. HTTP/2 multiplexing eliminates certain HTTP/1.1 pipelining issues, not TCP-level head-of-line blocking when packet loss occurs. If different transport behavior is required, evaluate HTTP/3/QUIC rather than treating HTTP/2 as QUIC.

## 16. GOAWAY, RST_STREAM, and Graceful Shutdown

HTTP/2 lets the server announce stopping new streams via `GOAWAY` and terminate individual streams via `RST_STREAM`. This differs from closing the entire TCP Channel after one request completes.

### 16.1. When Shutting Down the Server

A conceptual sequence:

~~~text
Set draining flag
  |
  +-- Stop accepting new TCP connections
  |
  +-- Send HTTP/2 GOAWAY as appropriate
  |      (last processed stream ID / policy)
  |
  +-- Allow accepted streams to finish within deadline
  |
  +-- Reject new streams according to protocol state
  |
  +-- Close connection after drain or force at deadline
  |
  +-- Release per-stream tasks/ByteBuf/resources
~~~

**Do not merely send GOAWAY and assume the client received every response.** Maintain policies for stream IDs, write futures, deadlines, and idempotency.

### 16.2. One Errored Stream Need Not Close the Connection

- Invalid request frames/stream policy violations can trigger a stream reset.
- Connection-level HTTP/2 framing violations may require closing the entire connection.
- Applications must separate stream errors from connection errors in metrics and error handling.
- Never write raw HTTP/1.1 bytes onto an already-reset HTTP/2 stream.

## 17. Message Size and Reference Counting

HTTP/2 has multiple streams, yet data still flows through Netty's reference-counted `ByteBuf`/`ByteBufHolder`. For example, a handler using `SimpleChannelInboundHandler<FullHttpRequest>` on the **stream pipeline** auto-releases the request after `channelRead0`.

### 17.1. Using FullHttpRequest on a Stream

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    int payloadSize = request.content().readableBytes();

    // Synchronous reading in callback is valid.
    // Do not keep request.content() after callback
    // without copy/retain per ownership rules.
}
~~~

If passing the body to a worker pool:

~~~java
ByteBuf bodyCopy =
    request.content().retainedDuplicate();

try {
    boundedExecutor.execute(() -> {
        try {
            // Process bodyCopy; task owns this reference.
            process(bodyCopy);
        } finally {
            bodyCopy.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    bodyCopy.release();
    throw rejected;
}
~~~

`process` and `boundedExecutor` are assumed application components; the pattern must extend cleanup to cover pre-execution cancellation, timeouts, stream resets, and connection shutdown.

### 17.2. Direct Http2DataFrame

If a handler receives `Http2DataFrame` and reads `frame.content()`, respect reference counting. Use `SimpleChannelInboundHandler<Http2StreamFrame>` with auto-release or manually release per contract. **Never keep a ByteBuf past the callback just because the parent TCP Channel stays open**; the stream can reset/close independently.

### 17.3. Aggregation Across Many Streams

Suppose 100 parallel streams on one connection each aggregate a 1 MiB body: bodies alone can consume ~100 MiB before overhead. Therefore bound:
- Max body per stream.
- Max concurrent streams and active requests.
- Total memory/in-flight bytes per connection.
- Deadlines for headers/body/response.
- Backpressure at stream and connection levels.
- Resource cleanup on reset/GOAWAY/timeout.

## 18. Testing ProtocolChoice with JUnit 5

Extracting protocol selection into a pure function enables testing fallback and h2-only policies without spinning up a TLS handshake in every test.

### 18.1. Selection Table Tests

~~~java
import io.netty.handler.ssl.ApplicationProtocolNames;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AlpnProtocolChoiceTest {

    @Test
    void selectsH2WhenNegotiated() {
        assertEquals(
            AlpnHttpServer.ProtocolChoice.HTTP2,
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_2, false));
    }

    @Test
    void allowsHttp11WhenFallbackIsConfigured() {
        assertEquals(
            AlpnHttpServer.ProtocolChoice.HTTP1,
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_1_1, false));
    }

    @Test
    void rejectsHttp11ForH2OnlyEndpoint() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_1_1, true));
    }

    @Test
    void rejectsUnknownProtocol() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(
                "unsupported-protocol", false));
    }

    @Test
    void rejectsMissingProtocolInStrictSelector() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(null, false));
    }
}
~~~

This test verifies **application policy**, not that the provider negotiated ALPN properly on the wire. In production, with explicit fallback defined, `ApplicationProtocolNegotiationHandler` can pass `http/1.1` when TLS selects no ALPN, and the helper selects HTTP1 per policy; if distinguishing the two cases is required, read `SslHandler.applicationProtocol()`.

## 19. Testing Stream and HTTP/1.1 Handlers with EmbeddedChannel

`EmbeddedChannel` tests HTTP object handling *after negotiation*. For an HTTP/2 stream behind the bridge, the handler sees `FullHttpRequest` as in the demo, so business handlers can be unit-tested without TLS or the HTTP/2 frame decoder.

### 19.1. JUnit Test for the Reused Handler

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AlpnHttpHandlerTest {

    private static FullHttpRequest getHello() {
        FullHttpRequest req = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1,
            HttpMethod.GET,
            "/hello");

        HttpUtil.setContentLength(req, 0);
        return req;
    }

    @Test
    void http11HandlerCreatesPlaintextBodyAndLength() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(false));

        try {
            assertFalse(ch.writeInbound(getHello()));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(HttpResponseStatus.OK, res.status());
                assertEquals("hello http/1.1\n",
                    res.content().toString(
                        StandardCharsets.UTF_8));

                assertEquals(
                    res.content().readableBytes(),
                    HttpUtil.getContentLength(res));
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void http2StreamHandlerDoesNotAddConnectionHeader() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(true));

        try {
            assertFalse(ch.writeInbound(getHello()));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(HttpResponseStatus.OK, res.status());

                assertEquals("hello h2\n",
                    res.content().toString(
                        StandardCharsets.UTF_8));

                assertFalse(
                    res.headers().contains(
                        HttpHeaderNames.CONNECTION));
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownPathHasNotFoundStatus() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(true));

        try {
            FullHttpRequest req =
                new DefaultFullHttpRequest(
                    HttpVersion.HTTP_1_1,
                    HttpMethod.GET,
                    "/missing");

            HttpUtil.setContentLength(req, 0);
            assertFalse(ch.writeInbound(req));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(
                    HttpResponseStatus.NOT_FOUND,
                    res.status());
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 19.2. What Does EmbeddedChannel Verify?

- Router selects h2/h1 based on protocol name.
- H2-only policy rejects HTTP/1.1.
- Handler builds valid responses in the object model.
- Inbound `FullHttpRequest` is auto-released; outbound `FullHttpResponse` is owned by the test.
- H2 handler omits the `Connection` header.
- Business handler logic can be unit-tested without opening sockets.

### 19.3. What Object-Level EmbeddedChannel Does Not Prove

- That ClientHello ALPN extensions are advertised accurately.
- That the server actually negotiates `h2` or `http/1.1`.
- That the client verifies certificates and hostnames.
- That HTTP/2 connection preface/SETTINGS framing is correct.
- That `Http2FrameCodec` and `Http2MultiplexHandler` handle multiple parallel streams.
- WINDOW_UPDATE, GOAWAY, RST_STREAM, and flow control under load.
- That the TLS implementation uses RFC-compliant HTTP/2 ciphers/versions.
- That HTTP/1.1 fallback encodes/decodes cleanly on a real socket.

Those require integration tests with real TLS clients/servers and an HTTP/2 framing test suite.

## 20. HTTPS + ALPN Integration Testing

A solid integration test uses **two real endpoints or two EmbeddedChannels pumping TLS bytes back and forth**, with a valid test certificate trusted by the client. Never replace certificate validation with trust-all.

### 20.1. Test Matrix

| Case | Expected result |
| --- | --- |
| Client advertises `h2, http/1.1` | Server selects h2 when policy supports/prefers it |
| Client advertises only `http/1.1` | Server falls back to HTTP/1.1 if permitted |
| Client advertises only `h2` | Server selects h2 or fails handshake per config |
| H2-only policy, HTTP/1.1 client | Connection must not be served as HTTP/1.1 |
| No ALPN, dual endpoint | HTTP/1.1 fallback only when policy allows |
| SNI/hostname mismatches cert | TLS identity verification fails |
| Client does not trust server CA | Handshake fails, no HTTP request runs |
| Expired certificate | Client rejects |
| TLS provider lacks ALPN | Test fails early/logs clearly, never misparses |
| ALPN h2 + GET /hello | HTTP/2 stream receives expected status/body |
| ALPN http/1.1 + GET /hello | HTTP/1.1 response matches |
| Two parallel HTTP/2 streams | Independent requests/responses |
| Stream reset | Only that stream fails on stream-level error |
| GOAWAY during drain | No new streams opened against policy |
| Outbound window drops to 0 | EventLoop neither spins nor blocks |
| Oversized per-stream body | Rejected per limit, memory not held indefinitely |

### 20.2. Using a Client to Inspect Real Protocol Negotiation

If an HTTP/2-capable `curl` build and valid certs are available:

~~~bash
# Inspect TLS ALPN negotiation; certificate must still be trusted.
curl --http2 -v https://localhost:8443/hello

# Force HTTP/1.1 client to verify fallback path.
curl --http1.1 -v https://localhost:8443/hello
~~~

For self-signed test certificates, supply the test CA via `--cacert test-ca.pem` rather than `-k`. These commands are practice examples; STEP 4 documentation does not execute commands or integration tests. `curl --http2` can silently settle on HTTP/1.1 if h2 is not negotiated, so **inspect ALPN and version in the output**, rather than treating exit code 0 as proof of HTTP/2.

### 20.3. Enforcing h2-Only on the Client

The client must check the negotiated application protocol and fail if it is not `h2`. Never write tests asserting only status 200: the server might return 200 over HTTP/1.1 fallback when the test intended to prove HTTP/2.

## 21. Troubleshooting Common ALPN/HTTP2 Errors

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| TLS succeeds but only HTTP/1.1 runs | h2 not advertised, unsupported, or server policy picks h1 | Log negotiated ALPN/SSL provider/config |
| TLS handshake fails | Certificate/trust/hostname/cipher/version | Log error category, inspect SAN/chain |
| `applicationProtocol()==null` | Peer/provider did not negotiate ALPN | Distinguish fallback vs h2-only |
| Client sends HTTP/2 preface but server parses HTTP/1.1 | Wrong post-ALPN pipeline | Install HTTP2 codec only on `h2` |
| Server sends HTTP/1.1 bytes on h2 stream | Mixed parent/stream codecs | Place Http2FrameCodec + stream bridge properly |
| H2 client reports PROTOCOL_ERROR | Invalid frames/pseudo-headers/connection headers | Validate HTTP/2 wire and header semantics |
| Only first GET succeeds | Confusing TCP Channel with stream Channel or closing parent | Per-stream lifecycle |
| h2 stream resets mid-response write | Premature close/timeout, broken ownership | Check write future, END_STREAM/RST_STREAM |
| RAM rises with multiple streams | Missing aggregation/concurrency quotas | Per-stream + connection limits |
| DATA writes stall indefinitely | Flow-control windows or slow-reading peer | WINDOW_UPDATE, pending bytes, app backlog |
| ALPN picks HTTP2 yet client sends no request | Client codec/bootstrap stream missing | Check pipeline readiness and stream opening |
| Security fails yet client falls back to HTTP | Misconfigured plaintext fallback | Never downgrade TLS on failure |
| Cleartext HTTP/2 skips ALPN | ALPN belongs to TLS | Use h2c prior knowledge/interop profile |
| Legacy h2c Upgrade rejected by gateway | Gateway lacks upgrade support | Use HTTPS+ALPN or prior knowledge |
| H2-only serves HTTP/1.1 200 | `requireHttp2` check unenforced | Unit-test protocol choice and integrate |
| Confusing HTTP2 vs HTTP3 | Wrong QUIC transport | HTTP/3 requires a QUIC stack |
| EventLoop lag under heavy TLS/handlers | Blocking work on EventLoop | Bounded offload, profile lag |
| Client sees 200 yet negotiated h1 | Test asserts only body | Verify TLS ALPN and negotiated version |

## 22. Security and Design Boundaries

### 22.1. ALPN Is Not Authentication

ALPN announces the **application protocol** in use; it does not authenticate users. TLS server certificate validation verifies endpoint identity per policy; client credentials/user authentication is a separate step.

### 22.2. HTTP/2 Is Not Immune to DoS

Multiplexing many streams over one connection can rapidly escalate CPU/memory via HEADERS, DATA, concurrent streams, HPACK state, and request processing. Bound header sizes, active streams, body bytes, worker tasks, outbound buffers, and deadlines. Never use a single connection limit as your only protection.

### 22.3. TLS Termination Changes Where ALPN Occurs

If a load balancer terminates HTTPS and forwards cleartext HTTP/1.1 or HTTP/2 to a Netty server, **ALPN occurs at the LB**, not at the Netty backend unless the backend also runs TLS. Check every hop and reverse-proxy contract; never assume backend HTTP/2 just because the browser shows HTTP/2 at the edge.

### 22.4. Do Not Log Sensitive Content

Emit metrics for selected ALPN protocol, TLS version/cipher errors, HTTP2 frame errors, stream counts, and latency, but never log Authorization headers, cookies, request bodies, or private keys. For TLS error logs, avoid dumping excessive certificate payloads or continuous stack traces that tax the EventLoop.

## 23. Practice Exercises

**Exercise A — Handshake diagram.** Sketch TCP connect, ClientHello ALPN, TLS handshake, pipeline selection, HTTP/2 connection preface, SETTINGS, HEADERS, and DATA. Explain why `channelActive` does not mean HTTP2-ready.

**Exercise B — h2-only.** Change `requireHttp2` to true. Write tests for ALPN choosing `http/1.1`, `h2`, null, and an unsupported protocol. What error should the client observe?

**Exercise C — HTTP/1.1 fallback.** Run an HTTPS server supporting both HTTP2/HTTP1.1 against an HTTP/1.1-only client. Verify the server installs `HttpServerCodec` and never sends an HTTP2 preface to that client.

**Exercise D — Certificate.** Generate a test CA/server certificate with SAN `localhost`, configure the client trust store and hostname verification. Verify failure when the client requests a non-matching hostname.

**Exercise E — HTTP2 streams.** Open two HTTP2 streams over one TLS connection, each issuing GET to a different endpoint. Explain why closing stream 1 must not close stream 3.

**Exercise F — Per-stream handler.** Use `Http2StreamFrameToHttpObjectCodec(true)` and `HttpObjectAggregator` to reuse a `FullHttpRequest` handler. Assert the response omits any `Connection` header.

**Exercise G — Flow control.** Lower the initial stream window and send a large response. Design a bounded writer without blocking the EventLoop, observing WINDOW_UPDATE and timeouts.

**Exercise H — GOAWAY.** Outline a graceful shutdown plan with many in-flight streams. When do you stop accepting TCP, send GOAWAY, enforce deadlines, and close the parent Channel?

**Exercise I — h2c.** Compare HTTPS+ALPN, prior-knowledge h2c, and legacy Upgrade h2c. List interoperability constraints and security risks without TLS.

**Exercise J — Test matrix.** Create integration tests covering h2-only, h1 fallback, missing ALPN, cert mismatch, unknown protocol, multiple streams, and resets.

**Exercise K — Mixed edge/backends.** Browser→LB uses HTTP/2, LB→Netty uses HTTP/1.1. Explain why the backend's `SslHandler.applicationProtocol()` might lack `h2`, and how to observe each hop accurately.

**Exercise L — Resource management.** A stream retains a ByteBuf inside an executor when `RST_STREAM` arrives. Propose thorough cancel/release logic avoiding leaks and double-releases.

## 24. TLS ALPN and HTTP/2 Setup Review Checklist

- [ ] Distinguish TCP connect, TLS handshake, ALPN selection, and application readiness.
- [ ] Client advertises `h2`, `http/1.1` per policy.
- [ ] Server picks a supported application protocol; never parses wrong wire format.
- [ ] TLS certificate/trust chain and hostname are verified.
- [ ] TLS 1.2+/cipher suites/provider meet HTTP/2 security requirements.
- [ ] No plaintext fallback when TLS handshake fails.
- [ ] `SslHandler` precedes `ApplicationProtocolNegotiationHandler`.
- [ ] `configurePipeline` installs only the codec matching the chosen protocol.
- [ ] `h2` uses `Http2FrameCodec` and `Http2MultiplexHandler`.
- [ ] HTTP/1.1 fallback uses `HttpServerCodec`/`HttpClientCodec` for its respective side.
- [ ] H2-only policy rejects `http/1.1`/missing protocol.
- [ ] Do not conflate `h2`, `h2c`, and `h3`.
- [ ] HTTP/2 preface/SETTINGS handled by frame codec, not manually sent twice.
- [ ] Stream child Channel is distinct from parent TCP Channel.
- [ ] HTTP/2 pseudo-headers and connection-specific header constraints respected.
- [ ] HTTP/2 per-stream body limits and concurrent-stream quotas enforced by policy.
- [ ] Timeouts exist for connect, TLS, HTTP2 readiness, and business responses.
- [ ] Stream/connection flow control understood, producer applies backpressure.
- [ ] Never block EventLoop with `sync/get/sleep` in callbacks.
- [ ] Outbound write futures and ByteBuf ownership have proper cleanup.
- [ ] GOAWAY, RST_STREAM, stream close, and parent close are distinguished.
- [ ] TLS termination/proxy hops documented for interpreting ALPN.
- [ ] Unit tests cover selection/fallback/h2-only and handler logic.
- [ ] Integration tests verify real ALPN, certificates, HTTP2 frames, and multiplexing.
- [ ] Never mistake `200 OK` over h1 fallback for a passing HTTP2 test.
- [ ] Observability tracks ALPN outcomes, TLS errors, stream resets, and flow-control stalls.
- [ ] H2c prior knowledge/legacy upgrade used only where the deployment profile supports it.

## 25. References

- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301) — ALPN design.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 framing, connection preface, HTTP/2 over TLS, and cleartext considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, headers, status semantics.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake and security properties.
- [RFC 7540 — HTTP/2 (obsoleted)](https://www.rfc-editor.org/rfc/rfc7540) — history of HTTP/2 and h2c Upgrade; useful for legacy interop, does not supersede RFC 9113.
- [Netty SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html) — TLS server/client context configuration.
- [Netty SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS handshake future and ALPN result.
- [Netty ApplicationProtocolConfig](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolConfig.html) — ALPN policy.
- [Netty ApplicationProtocolNames](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNames.html) — `h2` and `http/1.1` constants.
- [Netty ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html) — post-TLS `configurePipeline`.
- [Netty Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html) — building client/server frame codecs.
- [Netty Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html) — creating/multiplexing child streams.
- [Netty Http2StreamChannelBootstrap](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html) — opening outbound streams.
- [Netty Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html) — bridging per-stream frames/HTTP objects.
- [Netty Http2Settings](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html) — HTTP/2 SETTINGS.
- [Netty CleartextHttp2ServerUpgradeHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/CleartextHttp2ServerUpgradeHandler.html) — cleartext prior-knowledge/legacy upgrade handling.
- [Netty HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html) — HTTP/1.1 codec.
- [Netty HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html) — bounded full-message aggregation.
- [Netty EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — pipeline unit testing.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ByteBuf retain/release and ownership.

**Conclusion:** TLS **ALPN** selects `h2` or `http/1.1` during the handshake, and Netty uses `SslHandler` plus `ApplicationProtocolNegotiationHandler` to install the matching pipeline from that outcome. HTTP/2 requires `Http2FrameCodec`, multiplexed streams, preface/SETTINGS, and HTTP/2 framing; HTTP/1.1 fallback needs its own codec. On the stream pipeline, `Http2StreamFrameToHttpObjectCodec` helps reuse full-message business handlers without turning HTTP/2 wire format into HTTP/1.1. Distinguish HTTPS+ALPN from h2c prior knowledge/legacy upgrade, verify certificates/hostnames, define explicit protocol policies, and manage flow control, ByteBufs, stream lifetimes, deadlines, and integration tests. This is STEP 4 material; technical Content QA and build/integration verification take place in the subsequent step.
