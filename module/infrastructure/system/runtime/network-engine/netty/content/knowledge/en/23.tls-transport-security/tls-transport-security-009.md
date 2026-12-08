# ALPN and Application Protocol Selection

## 1. Context and Learning Objectives

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients and servers with Netty, organize `EventLoop`, `Channel`, and `ChannelPipeline`, implement TCP/UDP codecs, manage `ByteBuf` and reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoid blocking the EventLoop. When a TLS port must support **multiple application protocols** such as HTTP/2 and HTTP/1.1, the server must determine which codec set to use **before interpreting application bytes**.

That is the job of **ALPN (Application-Layer Protocol Negotiation)**, a TLS extension standardized in RFC 7301. Instead of guessing the protocol from payload bytes or hardcoding a single codec, the client advertises a list of supported protocols and the server picks a compatible one during the TLS handshake.

After this lesson, learners will be able to:

1. Explain what ALPN negotiates, when it runs, and how it differs from the TLS version.
2. Configure `SslContextBuilder` with `ApplicationProtocolConfig` and understand the meaning of the `h2` and `http/1.1` lists.
3. Use `SslHandler` and `ApplicationProtocolNegotiationHandler` to install the **right pipeline** after the TLS handshake.
4. Distinguish HTTP/1.1 codecs from HTTP/2 codecs and stream multiplexing.
5. Handle missing ALPN, unknown protocols, failed TLS handshakes, and HTTP/2-only policies.
6. Test protocol selection, certificate safety, data ordering, and operational performance.

## 2. What Is ALPN, and at Which Layer Does It Negotiate?

ALPN is a **TLS extension** used to select the *application protocol running inside a TLS connection*. For example, when both sides support HTTP/2 and HTTP/1.1:

- The client sends a list of protocol IDs it supports, such as `["h2", "http/1.1"]`.
- The server checks against its configured list and selects **one** protocol supported by both sides, such as `"h2"`.
- After the TLS handshake succeeds, **both client and server** must use handlers matching the negotiated outcome.
- A TLS connection selecting `"h2"` exchanges HTTP/2 frames; a connection selecting `"http/1.1"` exchanges HTTP/1.1 messages.

ALPN **does not** select the TLS version (`TLSv1.3` vs. `TLSv1.2`), select cipher suites, issue certificates, or configure HTTP codecs automatically. Those belong to other TLS and Netty steps/policies.

### 2.1. Protocol IDs Are Exact Identifiers

| ALPN Protocol ID | Meaning | Implication for Netty |
|---|---|---|
| `h2` | HTTP/2 over TLS | Install HTTP/2 connection/frame codec, handle multiple streams |
| `http/1.1` | HTTP/1.1 over TLS | Install `HttpServerCodec` / `HttpClientCodec` and HTTP handlers |
| `h3` | HTTP/3 over QUIC | **Not** HTTP/3 running inside TCP/TLS with `SslHandler` |
| `h2c` | Cleartext HTTP/2 over TCP | **Not** the ALPN ID for HTTP/2 over TLS |

Names `h2` and `http/1.1` are case-sensitive; do not replace them with `"HTTP2"`, `"HTTP/2"`, or custom strings. Other application protocols may register their own protocol IDs, but these two are the common Netty cases.

**Note:** `h3` also uses ALPN, but HTTP/3 runs over QUIC with its own transport/TLS model. You cannot add `"h3"` to a TCP `SslContext` list and expect `Http2FrameCodec` or `HttpServerCodec` to handle HTTP/3.

### 2.2. When Does ALPN Occur During the TLS Handshake?

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server
    C->>S: TCP connect
    Note over C,S: Socket/Channel active; TLS not yet finished
    C->>S: ClientHello + ALPN ["h2", "http/1.1"]
    Note over S: Select h2 if both support it
    S-->>C: TLS handshake messages + h2 selection
    Note over C,S: Certificate verified and TLS handshake succeeds
    Note over C: Install HTTP/2 client pipeline
    Note over S: Install HTTP/2 server pipeline
    C->>S: HTTP/2 connection preface / SETTINGS (over TLS)
    S-->>C: HTTP/2 SETTINGS / response (over TLS)
```

In TLS 1.2, the server returns the ALPN selection in `ServerHello`; in TLS 1.3, the selection appears in `EncryptedExtensions`. The diagram merges other TLS steps to focus on ALPN. The client's list is a set of offered options; the server decides the final protocol from the intersection according to its own policy—there is no mandatory rule always picking the client's first entry.

After the TLS handshake, ALPN yields **one value for the entire TLS connection**. HTTP/2 can carry many independent *streams* on a single connection, yet all those streams share the selected application protocol `h2`. ALPN is never renegotiated per HTTP request or per stream.

## 3. Why Must the Pipeline Be Chosen After the Handshake?

In Netty, handlers read inbound data in order from head to tail of the pipeline; outbound flows back toward the head from the write call site. TLS must be processed **before** application byte decoders.

Before knowing what ALPN selected, an application cannot chain both `HttpServerCodec` and `Http2FrameCodec` sequentially to process the same connection: the two protocols have incompatible wire formats.

```text
TLS ciphertext from TCP
        |
        v
   +-----------+
   | SslHandler|   decrypts TLS records
   +-----------+
        |
        v
   ApplicationProtocolNegotiationHandler
        |
        +--- ALPN "h2" ------> Http2FrameCodec
        |                           |
        |                           v
        |                    Http2MultiplexHandler
        |                           |
        |                           v
        |                    Per-stream handlers
        |
        +--- ALPN "http/1.1" -> HttpServerCodec
                                    |
                                    v
                              HttpObjectAggregator
                                    |
                                    v
                              HTTP/1.1 handlers
```

On inbound, `SslHandler` must sit ahead of plaintext decoders. On outbound, bytes produced by application encoders must pass through `SslHandler` to be encrypted. If a handler calls `ctx.write(...)` **ahead of** `SslHandler` and accidentally bypasses it, the application risks writing data down the wrong path; understand outbound event propagation clearly.

Distinguish two boundaries:

- **TLS handshake complete:** `SslHandler` finished the TLS handshake; Netty knows the ALPN outcome (if any).
- **Application pipeline ready:** negotiation logic installed the codecs matching the chosen protocol, and application handlers can process data.

`channelActive()` only indicates the transport connection is up; it **is not synonymous** with either boundary above.

## 4. Netty Components Involved in ALPN

| Component | Responsibility |
|---|---|
| `SslContextBuilder` | Initializes TLS config and passes `ApplicationProtocolConfig` to the context |
| `ApplicationProtocolConfig` | Declares ALPN mechanism, failure behavior when no protocol is selected, and protocol ID list |
| `ApplicationProtocolNames` | Provides constants such as `HTTP_2` = `"h2"`, `HTTP_1_1` = `"http/1.1"` |
| `SslContext` | Holds shared TLS configuration across many connections |
| `SslHandler` | Executes TLS handshake and encrypts/decrypts **per Channel** |
| `ApplicationProtocolNegotiationHandler` | Waits for TLS handshake completion and invokes `configurePipeline(ctx, protocol)` |
| `HttpServerCodec` / `HttpClientCodec` | Reads/writes HTTP/1.1 |
| `Http2FrameCodec` | Handles HTTP/2 framing and connection state |
| `Http2MultiplexHandler` | Provides child channels corresponding to each HTTP/2 stream |
| `Http2StreamFrameToHttpObjectCodec` | Optional adapter mapping HTTP/2 stream frames to Netty HTTP objects |

`ApplicationProtocolNegotiationHandler` does not understand business payloads, has no HTTP router, and does not automatically insert every needed handler. The application **must implement** `configurePipeline(...)` to install the proper codecs and handlers behind TLS.

An `SslContext` should be created once and reused across server/client configuration; an `SslHandler` must be created fresh **for each Channel**. Sharing an `SslHandler` across multiple connections mixes TLS state and violates handler lifecycle rules.

## 5. Configuring SslContext with ALPN

Examples use Netty 4.1, Java, and the JDK TLS provider. In real environments, the server must hold a valid certificate chain and private key, and the client must validate the trust chain and hostname.

### 5.1. Declaring the ALPN Protocol List

```java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;

ApplicationProtocolConfig alpnConfig = new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1
);
```

Meaning:

- `Protocol.ALPN`: use the ALPN TLS extension.
- `NO_ADVERTISE`: server-side selection behavior when no matching value is found; do not advertise a bogus value as if both sides agreed.
- `ACCEPT`: behavior on the receiving side of the selected result when an unexpected protocol is seen. This is part of the **TLS provider's negotiation handling policy**, not permission for application handlers to accept arbitrary protocol IDs.
- `HTTP_2` and `HTTP_1_1`: the list of protocols **actually supported**. A matching pipeline must exist for every advertised name.

These two behavior enums exist because Netty supports multiple TLS providers with differing ALPN capabilities. `NO_ADVERTISE`/`ACCEPT` are common in Netty HTTP/2 examples; applications with strict policies must **verify provider behavior and the no-shared-protocol case** rather than treating these enums as proof HTTP/2 will always be chosen.

### 5.2. Building the Server Context

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

// Reuses alpnConfig built in section 5.1.

SslContext serverSslContext = SslContextBuilder
        .forServer(
                new File("/secure/tls/server-chain.pem"),
                new File("/secure/tls/server-key.pem"))
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .applicationProtocolConfig(alpnConfig)
        .build();
```

`serverSslContext` should be created at service startup and reused across `Channel` instances. Private keys must be protected and never committed to repositories.

**Compatibility requirements:** ALPN must be supported by the TLS provider and runtime version. With the JDK provider, use a modern JDK with JSSE ALPN support; with native providers, verify ALPN support in the OpenSSL/BoringSSL and native library versions used. Listing protocol names in `ApplicationProtocolConfig` alone does not guarantee the environment is ready for HTTP/2.

HTTP/2 over TLS also carries requirements around TLS protocol versions, cipher suites, and HTTP/2 rules. Negotiating `h2` is a **protocol selection step**, not sufficient proof that the full HTTP/2 configuration is compliant.

### 5.3. Building the Client Context

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslContext clientSslContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .applicationProtocolConfig(alpnConfig)
        .build();
```

The example client context uses default JDK trust configuration. In systems using an internal CA, specify an appropriate trust manager and still verify hostnames. For each client Channel, construct an `SslHandler` with the peer's real hostname and port for name verification and SNI context:

```java
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

String host = "api.example.com";
int port = 443;

SslHandler ssl = clientSslContext.newHandler(
        channel.alloc(), host, port);

SSLParameters params = ssl.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ssl.setHandshakeTimeoutMillis(10_000);
channel.pipeline().addFirst("tls", ssl);
```

This snippet assumes `channel` already exists. Passing `host`/`port` gives the engine peer context and allows emitting SNI; enabling `HTTPS` endpoint identification is a separate step requiring hostname verification against the server certificate when using JSSE. Never replace these steps with a trust-all manager.

## 6. Server: Installing the Pipeline Based on ALPN Selection

This server example clearly illustrates the selection mechanism: if `h2` is negotiated, build an HTTP/2 connection and stream pipeline; if `http/1.1` is negotiated or policy allows HTTP/1.1 fallback, build an HTTP/1.1 pipeline. A simple response handler is included to trace the flow.

### 6.1. Initializer and Protocol Switch

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

public final class AlpnServerInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext serverContext;

    public AlpnServerInitializer(SslContext serverContext) {
        this.serverContext = serverContext;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        ChannelPipeline pipeline = channel.pipeline();

        SslHandler tls = serverContext.newHandler(channel.alloc());
        tls.setHandshakeTimeoutMillis(10_000);
        pipeline.addLast("tls", tls);

        // This handler waits for the TLS handshake to finish, then installs HTTP codecs.
        pipeline.addLast("alpnSwitch",
                new ApplicationProtocolNegotiationHandler(
                        ApplicationProtocolNames.HTTP_1_1) {
                    @Override
                    protected void configurePipeline(
                            ChannelHandlerContext ctx, String protocol) {
                        ChannelPipeline p = ctx.pipeline();

                        if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                            installHttp2(p);
                            return;
                        }
                        if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                            installHttp1(p);
                            return;
                        }

                        throw new IllegalStateException(
                                "Unsupported ALPN protocol: " + protocol);
                    }
                });
    }

    private static void installHttp1(ChannelPipeline p) {
        p.addLast("http1Codec", new HttpServerCodec());
        p.addLast("http1Aggregator", new HttpObjectAggregator(65_536));
        p.addLast("http1App", new SimpleOkHandler());
    }

    private static void installHttp2(ChannelPipeline p) {
        p.addLast("http2FrameCodec",
                Http2FrameCodecBuilder.forServer().build());

        p.addLast("http2Multiplexer", new Http2MultiplexHandler(
                new ChannelInitializer<Http2StreamChannel>() {
                    @Override
                    protected void initChannel(Http2StreamChannel stream) {
                        ChannelPipeline sp = stream.pipeline();
                        sp.addLast("http2ToHttp",
                                new Http2StreamFrameToHttpObjectCodec(true));
                        sp.addLast("aggregator",
                                new HttpObjectAggregator(65_536));
                        sp.addLast("streamApp", new SimpleOkHandler());
                    }
                }));
    }
}
```

In the HTTP/2 branch:

- `Http2FrameCodecBuilder.forServer().build()` handles connection-level HTTP/2 framing.
- `Http2MultiplexHandler` places each HTTP/2 stream onto an `Http2StreamChannel` for independent application handling while sharing the underlying TCP/TLS connection.
- `Http2StreamFrameToHttpObjectCodec(true)` is an adapter for this simple example: it translates stream requests/responses into HTTP objects so the handler can be reused. High-performance systems may process HTTP/2 frames directly without aggregating entire messages.
- `HttpObjectAggregator(65_536)` bounds body/HTTP object aggregation; this is an illustrative limit that must be tuned to request profiles and memory budgets.

In the HTTP/1.1 branch:

- `HttpServerCodec` decodes and encodes HTTP/1.1.
- `HttpObjectAggregator` aggregates requests if the application expects `FullHttpRequest`.
- `SimpleOkHandler` handles `FullHttpRequest` and responds.

### 6.2. Simple Application Handler

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpVersion;

import java.nio.charset.StandardCharsets;

final class SimpleOkHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {
        ByteBuf body = Unpooled.copiedBuffer(
                "ALPN-selected pipeline is ready", StandardCharsets.UTF_8);

        FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1, HttpResponseStatus.OK, body);

        response.headers().set(
                HttpHeaderNames.CONTENT_TYPE, "text/plain; charset=utf-8");
        response.headers().setInt(
                HttpHeaderNames.CONTENT_LENGTH, body.readableBytes());

        // Response passes through HTTP/1.1 encoder or HTTP/2 stream adapter,
        // then SslHandler encrypts it into TLS records.
        ctx.writeAndFlush(response);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Production: log sanitized error, limit sensitive details.
        ctx.close();
    }
}
```

This code demonstrates **protocol switching and data flow**. Production systems must also add HTTP/1.1 keep-alive management, authentication, streaming/large-body handling, HTTP/2 flow control, error handling, and graceful shutdown. In particular, **never add HTTP/1.1-only headers such as `Connection: close` to HTTP/2 responses**, because HTTP/2 forbids connection-specific headers.

### 6.3. Why Configure Codecs Only After ALPN?

At `initChannel(...)` time, the application knows the TLS context but **does not yet know the negotiation outcome**. `ApplicationProtocolNegotiationHandler` waits for the TLS handshake to succeed and then invokes `configurePipeline(...)` with the chosen protocol—or the fallback protocol if no ALPN value was negotiated and config permits.

The negotiation handler manages the pipeline transition lifecycle itself. You do not need to parse TLS bytes manually or block synchronously. Installing the new codecs inside this callback ensures proper ordering on the Channel's event thread.

## 7. Client: Matching the Server's Codec Choice

The client must also install a pipeline matching the ALPN result of **the same connection**:

| ALPN Result | What the Netty Client Needs |
|---|---|
| `h2` | `Http2FrameCodecBuilder.forClient()`, `Http2MultiplexHandler`, creating streams via the appropriate HTTP/2 API |
| `http/1.1` | `HttpClientCodec`, HTTP response handlers, and HTTP/1.1 request logic |
| None | Explicit policy: fall back only if the endpoint allows it and the client truly supports the fallback protocol |
| Unknown value | Reject/close the connection and record negotiation failure metrics |

Client selection example:

```java
pipeline.addLast("tls", sslHandler);
pipeline.addLast("alpnSwitch",
        new ApplicationProtocolNegotiationHandler(
                ApplicationProtocolNames.HTTP_1_1) {
            @Override
            protected void configurePipeline(
                    ChannelHandlerContext ctx, String protocol) {
                if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                    ctx.pipeline().addLast(
                            "h2", Http2FrameCodecBuilder.forClient().build());
                    // Install HTTP/2 multiplexer and stream handlers here.
                    // Do not send HTTP/1.1 requests on this connection.
                } else if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                    ctx.pipeline().addLast("http1", new HttpClientCodec());
                    // Install HTTP/1.1 response handlers here.
                } else {
                    throw new IllegalStateException(
                            "Unknown protocol: " + protocol);
                }
            }
        });
```

This code is an **illustrative skeleton** for client selection, not a complete HTTP/2 client. To use HTTP/2, install a stream multiplexer, stream handlers, and a mechanism to open outbound streams. Never call `writeAndFlush(FullHttpRequest)` HTTP/1.1-style on a raw HTTP/2 parent channel without a stream codec.

For workloads mandating HTTP/2 (such as a client speaking gRPC over HTTP/2 only), receiving `http/1.1` is not a success. The client must assert the ALPN result is `h2` and reject/close the connection otherwise. Setting `http/1.1` fallback is appropriate only when the client **genuinely** supports and is permitted to use that protocol.

## 8. Fallback and Negotiation Failures: Cases to Distinguish

An important operational question is: **What happens if ALPN returns no protocol?** The answer depends on policy and how the TLS provider handles the absence of a shared protocol.

| Scenario | Interpretation | Handling |
|---|---|---|
| Client advertises `h2` and `http/1.1`; server picks `h2` | Shared protocol exists; HTTP/2 chosen | Install HTTP/2 pipeline on both ends |
| Client supports only `http/1.1`; server supports both | Shared protocol is `http/1.1` | Install HTTP/1.1 pipeline |
| Legacy client **sends no ALPN**, server still permits HTTP/1.1 | TLS may complete without an ALPN result | Fall back to HTTP/1.1 only when intentional policy allows |
| Client advertises only `h2`, server supports only `http/1.1` | No shared ALPN protocol | Test provider behavior; reject when policy requires explicit match |
| Client offers protocol IDs unsupported by server | Cannot know which codec to use | Never guess with an arbitrary decoder; reject/close per policy |
| TLS handshake or certificate verification fails | Trusted channel not established | Never install or use application pipeline |
| Provider lacks ALPN support | Configuration cannot fulfill intent | Fix runtime/provider; never pretend HTTP/2 was selected |

### 8.1. Fallback Does Not Mean "Run HTTP/1.1 Whenever Anything Goes Wrong"

In the Netty example:

```java
new ApplicationProtocolNegotiationHandler(
        ApplicationProtocolNames.HTTP_1_1) { /* ... */ }
```

`HTTP_1_1` in the constructor is the **fallback protocol** used when no application protocol was negotiated after the TLS handshake and Netty proceeds. It must **not** be treated as "proof the client agreed to HTTP/1.1" in every case.

In particular, if a peer sends ALPN containing only names the server does not support, a no-protocol outcome can occur depending on configuration and provider behavior. If the system mandates a shared protocol, set strict TLS policies, consider rejecting unnegotiated connections, and test both legacy clients without ALPN and clients offering wholly incompatible lists.

**Design recommendations:**

- Endpoints supporting both HTTP/2 and HTTP/1.1: may allow HTTP/1.1 fallback for legacy clients after testing actual behavior.
- **HTTP/2-only endpoints:** if the result is anything other than `h2` or empty, reject rather than silently falling back to HTTP/1.1.
- Single-protocol client applications: advertise only the supported protocol set and verify the actually selected protocol before sending requests.

### 8.2. Do Not Ignore TLS Handshake Errors

If `SslHandshakeCompletionEvent` reports failure, the connection has not reached a safe state for HTTP processing. Never use the HTTP/1.1 fallback branch to rescue a failed TLS handshake. Track two failures separately:

- **TLS failure:** certificates, version/cipher, timeout, SSL framing.
- **ALPN/application mismatch:** no valid selection or codec mismatch with the selected protocol.

## 9. Observing ALPN Outcomes and Waiting at the Right Moment

You can inspect status via `SslHandler.handshakeFuture()` and monitor `SslHandshakeCompletionEvent`. `ApplicationProtocolNegotiationHandler` waits automatically before configuring the pipeline.

Example handler recording the outcome:

```java
SslHandler tls = serverContext.newHandler(channel.alloc());

tls.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        // metrics: tls_handshake_failed; store sanitized reason selectively.
        channel.close();
        return;
    }

    String selected = tls.applicationProtocol(); // May be null if no ALPN.
    // metrics: tls_alpn_selected{protocol="h2"/"http/1.1"/"none"}
});
```

Listeners must never call `future.sync()` or `future.await()` on the EventLoop. Synchronous waits can block the I/O thread and stall numerous Channels.

Furthermore, **`handshakeFuture` success** does not mean HTTP/2 preface/SETTINGS or HTTP/1.1 requests are valid yet. Track milestones in sequence:

```text
TCP connected
    ↓
TLS handshake success
    ↓
ALPN protocol selected (or policy-approved fallback)
    ↓
Application pipeline installed
    ↓
HTTP/2 preface + SETTINGS or valid HTTP/1.1 request
    ↓
Application ready to process business traffic
```

Maintain separate metrics instead of conflating "TCP connection open" with "HTTP/2 ready."

## 10. ALPN, SNI, HTTP/2 Prior Knowledge, and WebSocket

### 10.1. SNI Differs from ALPN

Both SNI and ALPN can appear in TLS `ClientHello`, yet serve different purposes:

- **SNI (Server Name Indication):** client announces the hostname it wants to reach, helping the server pick the appropriate certificate/`SslContext`.
- **ALPN:** client announces supported application protocols, helping the server pick `h2` or `http/1.1`.

In Netty, `SniHandler` can precede `SslHandler` to pick a TLS context by hostname, and then `ApplicationProtocolNegotiationHandler` installs codecs by ALPN. SNI is not proof of client identity; hostname verification must still be performed by the client against the server certificate.

For instance, a server sharing one IP/port for `public.example.com` and `admin.example.com` uses SNI to select the corresponding domain/certificate; ALPN can still select HTTP/2 or HTTP/1.1 **independently** per each context's policy.

### 10.2. ALPN Differs from HTTP/2 Cleartext Upgrade

HTTP/2 has a cleartext TCP path (`h2c`) using separate mechanisms such as HTTP/1.1 Upgrade or prior knowledge. In those cases, **there is no TLS handshake to carry ALPN**. Do not use `ApplicationProtocolNegotiationHandler` to distinguish cleartext HTTP/2 from HTTP/1.1 when no `SslHandler` is present.

### 10.3. WSS and HTTP/2

WebSocket is normally initiated via **HTTP/1.1 Upgrade** on a TLS connection that negotiated `http/1.1`. If ALPN negotiated `h2`, you cannot send an HTTP/1.1 `Connection: Upgrade` request to open WebSocket.

RFC 8441 defines **Extended CONNECT** for WebSockets over HTTP/2, with its own requirements and capability negotiation. Supporting WebSocket over HTTP/2 requires codecs and logic implementing that mechanism; `WebSocketServerProtocolHandler`, designed primarily for HTTP/1.1 Upgrade, does not automatically convert HTTP/2 into WebSocket.

Therefore, advertise `h2` on a WSS endpoint only if the application implements the corresponding WebSocket-over-HTTP/2 path or has an appropriate routing strategy. A simple endpoint using `WebSocketServerProtocolHandler` over HTTP/1.1 should advertise `http/1.1` rather than assuming ALPN upgrades WebSocket to HTTP/2.

### 10.4. gRPC and HTTP/2

gRPC typically runs over HTTP/2. If a gRPC client/server mandates `h2`, verify the exact ALPN result and ensure HTTP/2 SETTINGS, streams, and flow control work properly. Falling back to HTTP/1.1 after TLS handshake success causes confusing failures later at the gRPC layer; it is better to fail fast on protocol mismatch right when negotiation completes.

## 11. Security and Operations When Selecting Protocols

### 11.1. ALPN Does Not Replace TLS Authentication

ALPN is part of the TLS handshake; it only negotiates the application protocol name. Endpoints must still:

- Verify certificate chains, validity dates, trust anchors, and hostnames properly.
- Enforce policy-allowed TLS versions and cipher suites.
- Protect server/client private keys and manage rotation and rollback.
- Bound handshake duration and total incomplete connections.
- Authorize access to HTTP endpoints after verifying the connection.

Never use `InsecureTrustManagerFactory` or skip hostname verification to "fix" an ALPN error. Those are distinct error classes requiring separate diagnosis.

### 11.2. HTTP/2 Introduces Multi-Layer Backpressure

When ALPN chooses `h2`, a single TCP/TLS Channel can carry many HTTP/2 streams. Backpressure exists at several levels:

- `Channel.isWritable()` state and outbound write queue of the TCP connection.
- HTTP/2 **flow control** at both connection and stream levels.
- Concurrency caps on active streams, header sizes, and frame sizes.
- Plaintext/ciphertext buffering as `SslHandler` wraps/unwraps TLS data.

Design limits on stream count, request size, buffers, and async work so a multi-stream client cannot exhaust memory. Never run blocking tasks in EventLoop callbacks simply because HTTP/2 multiplexes streams.

### 11.3. ALPN Configuration by Environment

| Environment / Endpoint | Appropriate ALPN List | Notes |
|---|---|---|
| API supporting HTTP/2 and HTTP/1.1 | `h2`, `http/1.1` | Have codecs and full tests for both branches |
| Internal HTTP/2-only service | `h2` | Verify/fail if `h2` is not negotiated |
| Legacy HTTPS HTTP/1.1 | `http/1.1`, or omit ALPN if policy allows | Do not advertise `h2` without an HTTP/2 pipeline |
| Traditional WSS over HTTP/1.1 | `http/1.1` | HTTP/2 WebSocket requires Extended CONNECT |
| Server behind TLS-terminating reverse proxy | Matches the **proxy → server** hop protocol | Client → proxy ALPN does not carry automatically to backend |

When a reverse proxy terminates TLS, Netty may see plaintext HTTP or a separate proxy-originated TLS connection. Those are **two separate connections** with independent protocol negotiation. A client negotiating `h2` to the proxy does not mean the Netty backend runs `h2`.

### 11.4. Useful Metrics

Measure: TLS handshake success/failure counts, selection ratios for `h2`/`http/1.1`/no ALPN, protocol mismatch counts, TLS handshake duration, active open HTTP/2 streams, protocol/preface errors, queued outbound bytes, and abnormal connection close rates. Never log private keys, session secrets, or sensitive payloads during diagnostics.

## 12. Testing ALPN in Netty

`EmbeddedChannel` is well suited for testing **handler installation logic, codec branch selection, and HTTP frame flows**, but a single `EmbeddedChannel` does not simulate a full two-sided TLS handshake. To verify ALPN on the wire, pair two TLS endpoints exchanging ciphertext or run real client/server integration tests over loopback.

### 12.1. Mandatory Test Matrix

| Test Case | Client Advertises | Server Supports | Expected Outcome |
|---|---|---|---|
| 1 | `h2`, `http/1.1` | Both | May select `h2` per server policy, installs HTTP/2 pipeline |
| 2 | `http/1.1` only | Both | Selects `http/1.1`, installs HTTP/1.1 pipeline |
| 3 | `h2` only | `h2` only | Selects `h2`, client/server install HTTP/2 codecs |
| 4 | Omits ALPN | Server supports legacy HTTP/1.1 | Falls back only when policy permits, then verifies HTTP request |
| 5 | Single incompatible ID | No shared ID | Fails or selects no ALPN per provider; never silently uses wrong codec |
| 6 | `h2`, `http/1.1` | Strict HTTP/2 only | Closes connection if `h2` is not selected |
| 7 | Protocol match possible, invalid certificate | Shared protocol exists | TLS handshake fails; no HTTP processed |
| 8 | `h2` selected, invalid HTTP/2 preface | `h2` available | TLS succeeds; HTTP/2 codec raises protocol error at the proper layer |
| 9 | `h2` selected, multiple concurrent streams | `h2` available | Streams route independently, limits/flow control work |
| 10 | HTTP/1.1 on `h2`-only endpoint | `h2` only | Rejects protocol mismatch; never runs wrong codec |

When testing both branches in Case 1, do not assume client advertisement order always dictates selection; design assertions around the server/provider's concrete **protocol selection policy**.

### 12.2. Using External Tools to Verify the Handshake

Assuming the server listens on `api.example.com:8443` with internal CA `ca.pem`, inspect ALPN and hostname verification using OpenSSL:

```bash
openssl s_client \
  -connect api.example.com:8443 \
  -servername api.example.com \
  -alpn h2,http/1.1 \
  -verify_hostname api.example.com \
  -CAfile ca.pem
```

Observe output such as `ALPN protocol: h2` alongside certificate verification status. If a client allows only HTTP/1.1, re-test with `-alpn http/1.1` to verify the HTTP/1.1 fallback/codec path.

With `curl` supporting HTTP/2:

```bash
curl --http2 --cacert ca.pem --verbose https://api.example.com:8443/
curl --http1.1 --cacert ca.pem --verbose https://api.example.com:8443/
```

`curl --http2` typically *offers* HTTP/2 via ALPN while still accepting HTTP/1.1 if chosen by the server; read the negotiation logs carefully. To assert an endpoint runs HTTP/2 exclusively, check both the ALPN result and the actual response protocol.

### 12.3. Code Assertions in Netty

Useful assertions:

- Before the handshake, the pipeline contains only TLS and the negotiation handler (plus safe supporting handlers).
- After `h2`, the pipeline contains `Http2FrameCodec` and `Http2MultiplexHandler`, and **not** `HttpServerCodec`.
- After `http/1.1`, the pipeline contains `HttpServerCodec`, and **not** the HTTP/2 frame codec.
- Unknown protocols enter the rejection branch.
- The application never calls `sync()` / `await()` on the EventLoop while awaiting TLS.
- Verify `ByteBuf`/frame ownership when reading outbound items in tests; release properly after assertions.
- Test a client with an untrusted CA or mismatched hostname; TLS fails even when ALPN protocols overlap.

In tests built with two `EmbeddedChannel` instances, transfer **outbound TLS ciphertext** from each side to the **inbound** of the other, run pending tasks as needed, and release `ReferenceCounted` items once ownership transfers or checks complete. Simply pumping plaintext HTTP bytes into `SslHandler` is not a valid ALPN test.

## 13. Common Mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Installing HTTP/1.1 decoder before ALPN completes | HTTP/2 preface parsed as HTTP/1.1, triggering parser errors | Wait for `configurePipeline(...)` before adding codecs |
| Selecting `h2` but installing `HttpServerCodec` | Fails to parse HTTP/2 binary framing | Use HTTP/2 frame codec/multiplexer |
| Advertising `h2` without implementing HTTP/2 | Client sends frames the server cannot understand | Advertise only genuinely supported protocols |
| Treating `channelActive()` as TLS ready | Requests sent too early, broken state management | Use handshake event/future and negotiation handler |
| Accepting all certificates to fix handshake failures | Loses peer authentication | Fix trust/hostname separately; preserve TLS verification |
| Assuming `http/1.1` fallback is always valid | `h2`-only clients pushed onto wrong protocol | Define explicit policy, verify negotiated protocol |
| Running HTTP/1.1 WebSocket upgrade after selecting `h2` | Violates HTTP/2 protocol | Use HTTP/1.1 or implement Extended CONNECT properly |
| Running blocking waits inside EventLoop | Stalls numerous connections | Use asynchronous listeners/callbacks |
| Many HTTP/2 streams without queue limits | Risks heap/direct memory exhaustion | Configure flow control, stream limits, and backpressure |
| Confusing proxy ALPN with backend ALPN | Backend pipeline picks wrong protocol | Configure each network hop independently |

## 14. Practice Exercise

**Scenario:** a Netty API gateway serves `https://gateway.example.com` on a single TLS port. Modern browsers prefer HTTP/2; some legacy clients support only HTTP/1.1. The system also exposes a WebSocket endpoint `/ws` currently using `WebSocketServerProtocolHandler` with HTTP/1.1 Upgrade. Internal gRPC traffic mandates HTTP/2. The gateway must protect certificates, never block the EventLoop, and never leak `ByteBuf`.

Design:

1. A TLS `SslContext` advertising `h2` and `http/1.1`, including certificate/trust policy and timeouts.
2. A shared initial pipeline starting with `SslHandler`, using `ApplicationProtocolNegotiationHandler` to configure HTTP/2 or HTTP/1.1.
3. An HTTP/2 branch using `Http2FrameCodec` and `Http2MultiplexHandler` with per-stream handlers.
4. An HTTP/1.1 branch handling `/ws` via HTTP Upgrade; explain why this endpoint cannot simply run unmodified over `h2`.
5. A dedicated policy for gRPC requiring `h2`: if not negotiated, close or fail the connection cleanly without substituting HTTP/1.1.
6. Proper classification for empty ALPN, unknown-only client protocols, certificate errors, and HTTP/2 preface errors.
7. A real test suite covering HTTP/2 clients, HTTP/1.1 clients, legacy clients without ALPN, and invalid client certificates.

**Acceptance criteria:** no HTTP/1.1 handler processes `h2` bytes; every request goes through TLS verification; no uncontrolled fallbacks; HTTP/2 streams handled cleanly; EventLoop never blocked; and real handshake tests verify ALPN negotiation results.

## 15. Takeaways

- **ALPN** negotiates a single application protocol during the TLS handshake, most commonly `h2` and `http/1.1`.
- **`SslHandler` precedes application codecs** on the inbound path; `ApplicationProtocolNegotiationHandler` adds codecs once the TLS/ALPN outcome is known.
- **`h2` and `http/1.1` need different pipelines**; HTTP/2 additionally requires frame, stream, and flow-control management.
- **Fallback is a conditional policy**. Absence of ALPN does not mean every client consents to HTTP/1.1.
- ALPN differs from SNI, certificate verification, and cleartext HTTP/2 `h2c`.
- Use `handshakeFuture()` or asynchronous TLS events; test real handshakes and manage `ByteBuf`/backpressure to production standards.

### References

- [RFC 7301 — Transport Layer Security (TLS) Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [Netty 4.1 — ApplicationProtocolConfig](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolConfig.html)
- [Netty 4.1 — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html)
- [Netty 4.1 — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html)
