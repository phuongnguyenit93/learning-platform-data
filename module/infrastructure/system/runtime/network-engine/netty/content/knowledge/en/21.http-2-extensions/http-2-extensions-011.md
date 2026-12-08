# Checking Modules, Transports, and Support Levels Before Adding Extended Protocols

In the **HTTP/2 and Extensions** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, adding a protocol such as HTTP/2, h2c, WebSocket over HTTP/2, gRPC, or HTTP/3 is more than dropping a new handler name into `ChannelPipeline`. Each capability requires the **right module and version**, the right **transport**, a **protocol negotiation** mechanism, a codec handling the real wire format, and sufficient operational maturity under load.

This lesson is titled **"Checking Modules, Transports, and Support Levels Before Adding Extended Protocols."** Rather than implementing all of HTTP/2/HTTP/3 from scratch, the focus is a **capability verification workflow** before enabling a feature—avoiding failures where classes compile yet native libraries are missing at runtime; TLS connects yet never negotiates `h2`; an HTTP/2 frame codec lacks stream/multiplex flow control; or an incubator HTTP/3 module is assumed to offer the same stability guarantees as HTTP/2.

The scope of **RUNTIME_NETWORK_ENGINE_NETTY** covers asynchronous network clients/servers, `EventLoop`, `Channel`, pipelines, codecs, TCP/UDP transports, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. Accordingly, this lesson blends **dependencies**, **runtime**, **security**, **resource management**, and **interoperability**. Examples use **Java 11+ and Netty 4.1.x**; exact deployment versions must be chosen and verified against your target project environment.

> **Core rule:** Having a class on the classpath **does not mean** transport/ALPN works; negotiating `h2` **does not mean** the application implements full stream flow control, limits, graceful shutdown, and extensions; passing inside `EmbeddedChannel` **does not prove** compatibility over real TLS, proxies, and networks.

## 1. Learning Objectives

After this lesson, you can:

1. List what must be verified before adding protocols alongside HTTP/1.1 in Netty.
2. Distinguish HTTP/2 over TLS (`h2`), cleartext HTTP/2 (`h2c`), and HTTP/3 over QUIC.
3. Identify the roles of `netty-codec-http2`, `netty-codec-http`, `netty-handler`, `netty-transport`, and native modules.
4. Explain why **API versions**, **dependency resolution**, and **native runtime artifacts** must be verified separately.
5. Separate NIO, Epoll, and KQueue from TLS providers and protocol codecs: they are orthogonal capability axes.
6. Use `ApplicationProtocolNegotiationHandler`, ALPN, and `Http2FrameCodec`/`Http2MultiplexHandler` in pipelines alongside an HTTP/1.1 branch.
7. Recognize when h2c prior knowledge, h2c HTTP/1.1 Upgrade, RFC 8441 extended CONNECT, and QUIC require dedicated verification steps.
8. Classify a feature as missing module, experimental, conditionally supported, or production-ready based on evidence.
9. Design fail-fast preflight checks, explicit fallbacks, and appropriate tests per protocol.
10. Spot limits in flow control, concurrent streams, HPACK memory, TLS, `ByteBuf` ownership, and downgrade risks during rollout.

## 2. First, Identify the Exact Protocol You Want to Add

Saying "add HTTP/2" is not enough to pick a pipeline. You must specify **client/server role**, **network scheme**, **negotiation method**, **wire format**, **extensions**, and **fallback behavior**.

| Case | Underlying transport | How protocol starts | Needed beyond HTTP/1.1? |
| --- | --- | --- | --- |
| Plaintext HTTP/1.1 | TCP | HTTP/1.1 start-line | `HttpServerCodec` or `HttpClientCodec` |
| HTTPS HTTP/1.1 | TCP + TLS | TLS and HTTP/1.1 | `SslHandler` + HTTP/1.1 codec |
| HTTPS HTTP/2 (`h2`) | TCP + TLS | ALPN selects `h2` | HTTP/2 codec, TLS ALPN, stream handlers |
| Cleartext HTTP/2 prior knowledge | Plaintext TCP | Client sends HTTP/2 connection preface immediately | HTTP/2 decoder/encoder from byte zero |
| HTTP/1.1 Upgrade to h2c | Plaintext TCP | HTTP/1.1 Upgrade then switch to HTTP/2 | Upgrade negotiation + HTTP/2 handler |
| gRPC HTTP/2 | Usually TCP + HTTP/2 (TLS or supported plaintext) | HTTP/2 + gRPC framing/metadata | gRPC library, deadlines, status/trailers, flow control |
| WebSocket over HTTP/1.1 | TCP (TLS for wss) | HTTP/1.1 Upgrade | WebSocket handshake/frame codec |
| WebSocket over HTTP/2 | HTTP/2 connection | Extended CONNECT per RFC 8441 | Specific SETTINGS/extended CONNECT support |
| HTTP/3 | QUIC over UDP with integrated TLS 1.3 | QUIC handshake and ALPN `h3` | QUIC + HTTP/3 stack, native/optional dependencies per release |

These options **are not interchangeable**. `h2c` is not simply "h2 with SSL turned off" in every pipeline; prior knowledge and HTTP/1.1 Upgrade are distinct startup paths. HTTP/3 is not putting `Http2FrameCodec` onto `NioDatagramChannel`.

### 2.1. Minimum Input Questions

Before modifying code, the team must answer:

- Is the endpoint a server or client? Exposed to public Internet, internal network, mesh, or behind a proxy?
- Is the protocol mandatory or optional: `h2-only`, `h2-or-http/1.1`, `h2c`, `h3`?
- Are TLS, ALPN, client authentication, and valid certificates required?
- If a client speaks only HTTP/1.1 or ALPN fails to select `h2`, fail or fall back?
- Are request streaming, bidirectional streaming, gRPC, or WebSocket extensions needed?
- What OS/container/CPU architecture runs in production? Which native modules are available at runtime?
- What limits must be enforced: streams, headers, frame bytes, decoded data, worker queues?
- Do proxies, CDNs, ingress, and load balancers forward this protocol end-to-end or proxy down to HTTP/1.1?

**Do not** skip these questions just to chase "HTTP/2 is faster." In many deployments, HTTPS clients speak h2 to a proxy while the backend uses only HTTP/1.1; in that case, the Netty backend **never receives HTTP/2 frames**.

## 3. Multi-Layered Capability Verification Model

A feature is genuinely ready only after passing all layers below:

```mermaid
flowchart TD
    A["Requested feature: h2 / h2c / extended CONNECT / h3"] --> B{"Module/version suitable?"}
    B -->|"No"| X["Do not enable: missing dependency"]
    B -->|"Yes"| C{"OS, EventLoop, Channel match?"}
    C -->|"No"| Y["Do not enable: incompatible transport"]
    C -->|"Yes"| D{"TLS/ALPN/Upgrade/QUIC handshake works?"}
    D -->|"No"| Z["Fail-fast or fallback per policy"]
    D -->|"Yes"| E{"Codec/stream extension implemented?"}
    E -->|"No"| V["Handshake only; feature unsupported"]
    E -->|"Yes"| F{"Limits, security, tests, observability pass?"}
    F -->|"No"| Q["Experimental/canary only, not production"]
    F -->|"Yes"| G["Enable feature + monitor + rollback plan"]
```

Think of this as a **capability gate**: every gate needs concrete evidence, an owner, and defined failure behavior. A successful `Class.forName(...)` verifies only part of the first gate.

### 3.1. Five Support Levels to Distinguish

| Level | Meaning | Example |
| --- | --- | --- |
| **Unavailable** | Required module/class missing | Runtime lacks `netty-codec-http2` |
| **API present** | Classes and methods exist; no real connection verified | `Http2FrameCodecBuilder` loads |
| **Runtime usable** | Codec/TLS provider/native transport initializes and negotiates | ALPN selects `h2` |
| **Protocol compatible** | Exchanges requests/responses/streams/extensions with target peer | HTTP/2 client succeeds across multiple streams |
| **Production ready** | Limits, security, fault tests, metrics, SLOs, rollback in place | Canary holds under load without leaks or bad downgrades |

"API present" is a necessary condition, **not proof of production readiness**. A Netty incubator module may expose usable APIs without the same stability/compatibility guarantees as chosen stable modules.

### 3.2. Corresponding Evidence

```text
Dependency:
  resolved graph + runtime classpath + version alignment

Transport:
  OS/architecture + event loop/channel registration test

TLS:
  provider supported + TLS handshake + ALPN outcome

HTTP/2:
  preface/SETTINGS + HEADERS/DATA + multiple streams + flow control

Extension:
  SETTINGS/feature negotiation + interop with real peer

Operations:
  limits, timeouts, chaos tests, metrics, rollout and rollback
```

## 4. Netty Modules to Inspect Before Enabling HTTP/2

Chosen module names must match your active **release family and version**. Below are their primary roles—not a claim every module is mandatory for every program.

| Module or component | Role | When needed |
| --- | --- | --- |
| `netty-common` | Futures, utilities, reference counting | Netty foundation |
| `netty-buffer` | `ByteBuf` and allocators | Body, frame, data buffers |
| `netty-transport` | `Channel`, `EventLoop`, base transports | TCP/NIO and pipelines |
| `netty-handler` | TLS `SslHandler`, pipeline handlers | HTTPS/h2 over TLS |
| `netty-codec` | Codec infrastructure | Dependency of many codecs |
| `netty-codec-http` | HTTP/1.x codecs and HTTP object APIs | HTTP/1.1 fallback, upgrade/conversion |
| `netty-codec-http2` | HTTP/2 codec, frames, multiplex, HPACK | HTTP/2/h2c |
| `netty-transport-native-epoll` | Linux native epoll Channel/EventLoop | Optional native transport on Linux |
| `netty-transport-native-kqueue` | Native kqueue Channel/EventLoop | Optional on supported OSes |
| `netty-tcnative-*` | TLS/OpenSSL/BoringSSL integration | Per provider/TLS requirements, not always mandatory |
| QUIC/HTTP3 incubator modules | QUIC transport and HTTP/3 codecs | Only when deploying a compatible HTTP/3 stack |
| gRPC client/server library | gRPC framing, services, metadata/deadlines | When gRPC is needed, beyond raw HTTP/2 |
| WebSocket extension-specific codecs | Handshake/extended CONNECT/WebSocket frames | When WebSocket over H2/H3 is needed and supported by version |

Dependencies may arrive transitively. Do not declare every module blindly just because it appears in this table; the goal is **knowing what actually resolved**, why it is present, and whether it runs on the target runtime.

### 4.1. HTTP/2 Needs More Than HttpServerCodec

`HttpServerCodec` understands the HTTP/1.1 wire format. HTTP/2 uses **binary framing, stream IDs, HPACK headers, SETTINGS, and flow control**; you must use an HTTP/2 codec such as `Http2FrameCodec` or equivalent building blocks in your chosen Netty version.

Wrong:

```java
pipeline.addLast(new HttpServerCodec());
// Then expecting the socket to understand HTTP/2 binary frames.
```

Right direction: negotiate/detect the protocol **first**, then attach the matching HTTP/1.1 or HTTP/2 pipeline. An HTTP/2 stream can be bridged to HTTP object abstractions via `Http2StreamFrameToHttpObjectCodec` where appropriate.

### 4.2. Native Transport Is Not an HTTP/2 Module

`EpollDatagramChannel`/`EpollSocketChannel` and `NioSocketChannel` concern I/O transport; they do not add HEADERS/DATA frame encoding. Conversely, having `netty-codec-http2` does not mean the project has `EpollEventLoopGroup` or QUIC.

### 4.3. Be Careful with gRPC

Java gRPC applications typically use the gRPC library, which provides HTTP/2 semantics, statuses, metadata, trailers, and serialization. If using `grpc-netty-shaded`, its bundled Netty classes may be relocated; **do not** pass non-relocated classes into the shaded internal pipeline expecting type compatibility. If using unshaded `grpc-netty`, check its compatibility matrix against your application's Netty version.

## 5. Versions: Controlling BOMs and Dependency Graphs

Many hard-to-diagnose failures happen when code compiles cleanly yet the runtime classpath contains **mismatched Netty versions**. Transitive dependencies often get pulled in by HTTP clients, RPC frameworks, Spring stacks, security modules, or native transports.

### 5.1. Maven BOM — Sample Structure

```xml
<!-- SAMPLE POM: replace placeholder with a validated version. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.netty</groupId>
      <artifactId>netty-bom</artifactId>
      <version>REPLACE_WITH_VALIDATED_NETTY_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec-http2</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
  </dependency>
</dependencies>
```

The BOM aligns **Netty modules covered by that BOM** to the same family/version. It does not automatically align `netty-tcnative`, gRPC, QUIC/HTTP3 incubator modules, or all native classifiers. Verify those against **the compatibility matrix of your chosen release**.

### 5.2. Gradle Platform — Sample Structure

```groovy
def nettyVersion = "REPLACE_WITH_VALIDATED_NETTY_VERSION"

dependencies {
    implementation platform("io.netty:netty-bom:" + nettyVersion)
    implementation "io.netty:netty-codec-http2"
    implementation "io.netty:netty-handler"
}
```

Do not add `netty-all` from a different version into a project already resolving granular Netty modules. Avoid importing two conflicting BOMs without inspecting dependency resolution.

### 5.3. Version Checks to Perform

- How many versions of `io.netty:*` exist in the build graph?
- Are there conflicts between compile classpath and runtime classpath?
- Are there `NoSuchMethodError`, `NoClassDefFoundError`, or `LinkageError` from incompatible modules?
- Do native libraries match the target OS/architecture/classifier?
- Do HTTP/3/QUIC incubator modules have a separate compatibility matrix for your Netty release?
- Are security updates/CVEs patched by maintainers in your target version?
- Does the running JDK have compatible TLS ALPN and cipher suites?
- Do CI and production share the exact resolved dependency set rather than just source code?

During build reviews, use `mvn dependency:tree` or Gradle `dependencies`/`dependencyInsight` to **inspect** the resolved graph. This is a learner exercise; the STEP 4 worker does not run builds or read files outside the target outputs.

### 5.4. Never Guess the "Latest" Version

Netty 4.1.x, other release families, `tcnative`, and incubator artifacts follow separate release cadences. Never copy the version number from `netty-codec-http2` onto `netty-incubator-codec-http3` or `netty-tcnative-boringssl-static`. Select explicit versions after checking release notes, compatibility matrices, and integration tests.

## 6. Transport: Match EventLoopGroup and Channel Families

HTTP/2 runs over TCP regardless of whether you use Java NIO or native TCP transports; transport changes I/O dispatch, not HTTP/2 wire semantics.

| TCP I/O transport | EventLoopGroup | Socket Channel | Environment |
| --- | --- | --- | --- |
| Java NIO | `NioEventLoopGroup` | `NioSocketChannel` / `NioServerSocketChannel` | Cross-platform |
| Linux native Epoll | `EpollEventLoopGroup` | `EpollSocketChannel` / `EpollServerSocketChannel` | Linux with matching native module |
| Native KQueue | `KQueueEventLoopGroup` | `KQueueSocketChannel` / `KQueueServerSocketChannel` | OSes supported by Netty native kqueue |

**Never mix families**:

```text
NioEventLoopGroup    ↔ NioSocketChannel
EpollEventLoopGroup  ↔ EpollSocketChannel
KQueueEventLoopGroup ↔ KQueueSocketChannel
```

Wrong:

```java
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(EpollSocketChannel.class);
```

Even if the code compiles, registration fails because the event loop transport does not match the Channel class. Each family needs its own module/native binary and availability check.

### 6.1. Epoll.isAvailable and KQueue.isAvailable

When the corresponding native module is present, Netty provides `Epoll.isAvailable()` and `KQueue.isAvailable()` for runtime checks. When false, you can inspect the unavailability cause via the corresponding API; never assume Linux always has Epoll ready or macOS always has a matching-architecture KQueue binary.

If a cross-platform application **does not** bundle native modules for every OS, avoid referencing native classes directly in code loaded on systems lacking them. Separate factory/profile classes or probe via reflection handling missing classes cleanly.

### 6.2. HTTP/2 and TLS Provider Are Independent Axes

NIO + the JDK TLS provider can support ALPN/HTTP/2 if the JDK/runtime supports it. Epoll does not "provide ALPN"; ALPN belongs to the TLS provider. Native Epoll may offer performance or socket options, yet does not replace:

- `SslHandler`/`SslContext`.
- An ALPN-capable JDK or OpenSSL-compatible TLS engine.
- An HTTP/2 frame codec.
- HTTP/2 stream multiplexing and flow control.

### 6.3. HTTP/3 Is Not Simply "Choosing DatagramChannel"

HTTP/3 requires QUIC: reliable streams, TLS 1.3 integration, stream multiplexing, congestion control, connection IDs, and HTTP/3 frames. Never swap `NioSocketChannel` for `NioDatagramChannel` while keeping `Http2FrameCodec` expecting HTTP/3. You need a dedicated QUIC/HTTP3 stack with verified versions, native runtime, platform support, and interoperability.

## 7. TLS and ALPN: Key Prerequisite for h2 Over HTTPS

For HTTP/2 over TLS, client and server negotiate the HTTP application protocol using **ALPN** during the TLS handshake. Common names:

```text
h2       = HTTP/2 over TLS
http/1.1 = HTTP/1.1 over TLS
```

Flow:

```mermaid
sequenceDiagram
    participant C as TLS client
    participant S as Netty TLS server
    C->>S: ClientHello + ALPN [h2, http/1.1]
    S-->>C: TLS handshake + ALPN selected h2
    Note over C,S: Valid TLS handshake with cert/trust
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: SETTINGS + HTTP/2 frames
    C->>S: HEADERS / DATA on stream 1
    S-->>C: HEADERS / DATA / END_STREAM
```

**ALPN selecting `h2` does not mean HTTP/2 initialization succeeded.** After TLS, both sides must exchange preface/SETTINGS and obey frame formats, HPACK, stream rules, and flow control.

### 7.1. TLS Conditions to Review

1. `netty-handler` is present, and `SslContext`/`SslHandler` can be created.
2. The TLS provider (`JDK` or `OPENSSL`) actually supports ALPN.
3. The JDK version and cipher/TLS policies satisfy HTTP/2 over TLS requirements; avoid TLS 1.2 configurations forbidden by HTTP/2.
4. Certificate chains, trust stores, hostname verification, and SNI are valid on clients.
5. `ApplicationProtocolConfig` advertises the intended supported protocols.
6. `ApplicationProtocolNegotiationHandler` installs the HTTP/1.1 or H2 pipeline **based on the ALPN outcome**, never misdecoding bytes.
7. TLS handshake failures, ALPN mismatches, and downgrades are logged/metered per policy.

### 7.2. JDK Provider and OpenSSL Provider

Do not assume ALPN works only with native OpenSSL: modern JDKs support ALPN. Nor assume every JDK/Netty/OpenSSL combination behaves identically.

In Netty 4.1, you can probe JDK ALPN capability with `SslProvider.isAlpnSupported(SslProvider.JDK)` in your version, or check `OpenSsl.isAvailable()` and `OpenSsl.isAlpnSupported()` when using OpenSSL. These reflect **provider capability**, not a replacement for a real TLS handshake against a peer.

### 7.3. Never Fall Back Silently When h2 Is Required

Suppose an API mandates "h2-only" for streaming or gRPC contracts, yet ALPN selects `http/1.1`. Never silently route gRPC onto plain HTTP/1.1 pretending it succeeded. Configuration must distinguish:

- **Required**: if `h2` is not selected, fail the connection/startup.
- **Preferred**: choose `h2` when available, fall back to `http/1.1` under compatibility policy.
- **Disabled**: HTTP/1.1 only.

Never permit fallbacks that weaken security, authentication, or extended protocol semantics.

### 7.4. TLS Negotiation Differs from h2c

`h2c` is HTTP/2 over cleartext TCP. It does not use ALPN over TLS; instead it uses prior knowledge or HTTP/1.1 Upgrade. Never merge `h2` and `h2c` into one detection path based solely on a protocol string while ignoring whether the socket uses TLS.

## 8. h2c: Prior Knowledge and Upgrade Are Not Equivalent

Two ways to establish HTTP/2 over cleartext TCP:

### 8.1. h2c Prior Knowledge

The client knows beforehand that the server speaks plaintext HTTP/2 and sends the HTTP/2 client connection preface immediately:

```text
PRI * HTTP/2.0\r\n
\r\n
SM\r\n
\r\n
... followed by HTTP/2 SETTINGS
```

An `h2c prior knowledge` endpoint needs an HTTP/2 decoder/handler from byte zero. A server with only `HttpServerCodec` will fail to parse prefaced HTTP/2 bytes. Do not see `PRI` and mistake it for an ordinary HTTP/1.1 request.

### 8.2. HTTP/1.1 Upgrade to h2c

The client starts with an HTTP/1.1 request carrying `Upgrade: h2c` and protocol headers. The server runs the HTTP/1.1 Upgrade procedure first and then switches the pipeline to HTTP/2.

Common Netty building blocks:

- `CleartextHttp2ServerUpgradeHandler`.
- `HttpServerUpgradeHandler`.
- `Http2ServerUpgradeCodec`.
- `Http2FrameCodec` or corresponding HTTP/2 connection handler.

Choose APIs and pipeline order per your **verified Netty version**. Never remove `HttpServerCodec` manually while undecoded bytes remain, avoiding parser desynchronization and lost messages.

### 8.3. When Not to Enable h2c?

On the public Internet or for sensitive data, TLS is the safe default; h2c may fit trusted networks or proxy-to-backend hops with well-defined security boundaries. Never treat h2c as equivalent to HTTPS `h2` in security. A proxy can speak `h2` to clients and `h2c` upstream, yet those are two separate connections requiring explicit policies.

## 9. Netty Example: TLS/ALPN Selecting HTTP/2 or HTTP/1.1

The Java example below is a **loopback learning server**. It checks JDK ALPN, opens a TLS server on `127.0.0.1:9443`, and selects the pipeline via ALPN:

- When `h2` is negotiated: `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`, each stream receiving `Http2StreamFrameToHttpObjectCodec` and `HttpObjectAggregator`.
- When `http/1.1` is negotiated: `HttpServerCodec` + `HttpObjectAggregator`.
- `GET /health` returns body `OK`; other paths return 404. Handler never blocks the EventLoop.
- Uses `SelfSignedCertificate` **for local demo only**; production requires valid cert/trust chains, TLS policies, and key rotation.

The example requires Netty HTTP/2, HTTP/1.x, handler, transport, buffer modules, and an ALPN-capable JDK TLS. It instantiates `HealthHandler` per stream/Channel, sharing no mutable request state.

### 9.1. Code AlpnHttp2Server.java

```java
import io.netty.bootstrap.ServerBootstrap;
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
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.util.SelfSignedCertificate;

import java.nio.charset.StandardCharsets;

public final class AlpnHttp2Server {
    public static void main(String[] args) throws Exception {
        if (!SslProvider.isAlpnSupported(SslProvider.JDK)) {
            throw new IllegalStateException(
                "JDK TLS provider lacks ALPN; choose a supported provider");
        }

        SelfSignedCertificate cert =
            new SelfSignedCertificate("localhost");

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            SslContext ssl = SslContextBuilder
                .forServer(cert.certificate(), cert.privateKey())
                .sslProvider(SslProvider.JDK)
                .applicationProtocolConfig(
                    new ApplicationProtocolConfig(
                        ApplicationProtocolConfig.Protocol.ALPN,
                        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                        ApplicationProtocolNames.HTTP_2,
                        ApplicationProtocolNames.HTTP_1_1))
                .build();

            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("tls", ssl.newHandler(ch.alloc()))
                            .addLast("alpn", new AlpnRoute());
                    }
                })
                .bind("127.0.0.1", 9443)
                .sync() // Only main thread may wait.
                .channel();

            System.out.println(
                "TLS h2/http1 demo: https://127.0.0.1:9443/health");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
            cert.delete();
        }
    }

    private static final class AlpnRoute
            extends ApplicationProtocolNegotiationHandler {
        AlpnRoute() {
            super(ApplicationProtocolNames.HTTP_1_1);
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {
            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                ctx.pipeline()
                    .addLast("h2-frames",
                        Http2FrameCodecBuilder.forServer().build())
                    .addLast("h2-multiplex",
                        new Http2MultiplexHandler(
                            new ChannelInitializer<Channel>() {
                                @Override
                                protected void initChannel(Channel stream) {
                                    stream.pipeline()
                                        .addLast("h2-to-http",
                                            new Http2StreamFrameToHttpObjectCodec(
                                                true))
                                        .addLast("aggregate",
                                            new HttpObjectAggregator(8192))
                                        .addLast("app",
                                            new HealthHandler(true));
                                }
                            }));
                return;
            }

            if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                ctx.pipeline()
                    .addLast("http1", new HttpServerCodec())
                    .addLast("aggregate",
                        new HttpObjectAggregator(8192))
                    .addLast("app", new HealthHandler(false));
                return;
            }

            throw new IllegalStateException(
                "Unexpected ALPN protocol: " + protocol);
        }
    }

    private static final class HealthHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        private final boolean http2Stream;

        HealthHandler(boolean http2Stream) {
            this.http2Stream = http2Stream;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, FullHttpRequest req) {
            boolean ok = req.decoderResult().isSuccess()
                && req.method() == HttpMethod.GET
                && "/health".equals(req.uri());

            byte[] body = (ok ? "OK" : "Not found")
                .getBytes(StandardCharsets.UTF_8);

            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                ok ? HttpResponseStatus.OK
                   : HttpResponseStatus.NOT_FOUND,
                Unpooled.wrappedBuffer(body));
            HttpUtil.setContentLength(response, body.length);

            boolean keepAlive = HttpUtil.isKeepAlive(req);
            // HTTP/2 does NOT use Connection/keep-alive headers.
            if (!http2Stream) {
                HttpUtil.setKeepAlive(response, keepAlive);
            }

            ChannelFuture written = ctx.writeAndFlush(response);
            if (http2Stream) {
                written.addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                written.addListener(keepAlive
                    ? ChannelFutureListener.CLOSE_ON_FAILURE
                    : ChannelFutureListener.CLOSE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println(
                "HTTP request failed: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

### 9.2. Why Are Both FrameCodec and MultiplexHandler Needed?

`Http2FrameCodec` handles connection-level HTTP/2 frame and flow-control state. `Http2MultiplexHandler` provides child stream channels for each remote HTTP/2 stream; `Http2StreamFrameToHttpObjectCodec` converts stream frames into HTTP object abstractions when the application wants `FullHttpRequest` handling.

```text
TCP Channel (one connection)
  └─ SslHandler
       └─ HTTP/2 connection:
            Http2FrameCodec
            Http2MultiplexHandler
               ├─ Stream 1 Channel:
               │    StreamFrameToHttpObjectCodec
               │    HttpObjectAggregator → HealthHandler
               └─ Stream 3 Channel:
                    StreamFrameToHttpObjectCodec
                    HttpObjectAggregator → HealthHandler
```

Stream channels are Netty abstractions, **not** separate TCP sockets per stream. Connection-level resources such as HPACK dynamic tables, SETTINGS, and HTTP/2 flow control still need bounds.

### 9.3. Practical Scope of the Example

- Self-signed certificate is for demos only; clients in lab tests should trust it explicitly rather than disabling certificate verification in production.
- `GET /health` has a tiny body; it does not implement large request/response streaming, server push, priority scheduling, WebSocket extensions, graceful draining, or overload policies.
- HTTP/1.1 and HTTP/2 pipelines share route logic yet **do not share wire decoders**.
- For h2-only clients, do not allow silent fallback to HTTP/1.1. This example intentionally permits both for illustration.
- Netty converting HTTP/2 stream frames into HTTP objects is a convenience, not an exemption from honoring HTTP/2 headers, trailers, flow control, and lifecycle.


## 10. Runtime Capability Probe: Detect Capabilities Instead of Guessing from Config

A good preflight step runs **on the exact runtime** slated for deployment. Checking "the dependency is in `pom.xml`" is insufficient: during fat-jar packaging, container builds, or execution under another `ClassLoader`, classes and native binaries can differ from the build machine.

### 10.1. Signals to Measure

```text
Classpath:
  netty-codec-http2 class loadable?
  netty-handler / TLS classes present?
  resolved Netty module versions?

JDK TLS:
  JDK ALPN supported?

OpenSSL provider:
  OpenSsl available?
  OpenSsl ALPN supported?

Optional transports:
  Epoll class present and isAvailable?
  KQueue class present and isAvailable?

Protocol acceptance:
  Real TLS handshake picks h2 or http/1.1?
  SETTINGS/frames and HTTP requests succeed?
```

The first groups check **local technical capability**; the final group checks the **real data path**. Never turn a boolean `h2ClassPresent=true` into a conclusion that "HTTP/2 is production-ready."

### 10.2. Code CapabilityProbe.java

This example compiles whenever `netty-handler` and core modules are present. Optional modules like Epoll, KQueue, and HTTP/2 are probed **by class name** to avoid forcing every native class to exist at startup.

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.Version;

import java.lang.reflect.Method;
import java.util.Map;

public final class CapabilityProbe {
    private static boolean classPresent(String fqcn) {
        try {
            Class.forName(
                fqcn,
                false,
                CapabilityProbe.class.getClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError missing) {
            return false;
        }
    }

    private static boolean optionalTransportAvailable(
            String availabilityClass) {
        try {
            Class<?> type = Class.forName(availabilityClass);
            Method isAvailable = type.getMethod("isAvailable");
            return Boolean.TRUE.equals(isAvailable.invoke(null));
        } catch (ReflectiveOperationException | LinkageError failure) {
            return false;
        }
    }

    public static void main(String[] args) {
        System.out.println("java.version = "
            + System.getProperty("java.version"));
        System.out.println("os.name = "
            + System.getProperty("os.name"));
        System.out.println("os.arch = "
            + System.getProperty("os.arch"));

        // Proves class exists, not a frame-level test.
        System.out.println("HTTP/2 codec class = "
            + classPresent(
                "io.netty.handler.codec.http2.Http2FrameCodecBuilder"));

        System.out.println("JDK TLS ALPN = "
            + SslProvider.isAlpnSupported(SslProvider.JDK));

        boolean openSsl = OpenSsl.isAvailable();
        System.out.println("OpenSSL available = " + openSsl);
        System.out.println("OpenSSL ALPN = "
            + (openSsl && OpenSsl.isAlpnSupported()));

        System.out.println("Epoll available = "
            + optionalTransportAvailable(
                "io.netty.channel.epoll.Epoll"));

        System.out.println("KQueue available = "
            + optionalTransportAvailable(
                "io.netty.channel.kqueue.KQueue"));

        Map<String, Version> versions = Version.identify();
        System.out.println("Netty artifacts = " + versions);
    }
}
```

This is a **probe**, not a program that auto-fixes dependencies or auto-enables protocols. It does not replace tests for TLS certificates, ALPN, cipher support, peer interoperability, or stream flow control.

### 10.3. How to Interpret Probe Results

| Output | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| HTTP/2 codec class present | Codec bytecode can load | Peers can communicate over HTTP/2 |
| JDK ALPN true | Provider supports ALPN | TLS handshake with clients will definitely pick h2 |
| OpenSSL available true | Native TLS provider loaded cleanly | Native TLS policy satisfies all certs/ciphers |
| Epoll available false | Do not pick Epoll on this runtime | HTTP/2 cannot run on NIO |
| `Version.identify` lists modules | Shows detected Netty releases | All native/incubator dependencies are compatible |
| `ClassNotFoundException`/`LinkageError` | Missing class or broken linkage | Should silently fall back and ignore feature requirement |

If the application permits NIO and JDK TLS, `Epoll.isAvailable()==false` need not block startup. Conversely, if "native Linux Epoll" is a hard requirement for committed operational targets, fail startup or block rollout rather than silently switching transports.

### 10.4. Startup Summary Worth Printing

A helpful startup log/summary:

```text
feature.http2.required=true
http2.codec.present=true
transport.selected=nio
transport.runtime.available=true
tls.provider=jdk
tls.alpn.supported=true
alpn.allowed=h2,http/1.1
http2.maxConcurrentStreams=100
http2.maxHeaderListBytes=16384
http2.connectionWindowPolicy=configured
feature.http3.enabled=false
feature.h2ExtendedConnect.enabled=false
```

These fields are **example configuration output**, not Netty default output or universal limit recommendations. Logs must match actual loaded values. Never print private keys, bearer tokens, or certificate secrets.

## 11. Verifying TLS/ALPN with Real Client and Server

A self-check that only instantiates `SslContext` is insufficient. Establish a real TLS connection and observe which protocol the peer selects. Against the `AlpnHttp2Server` demo above:

### 11.1. Testing with HTTP/2-Capable curl

```bash
# Self-signed lab: use -k only when you know the demo cert.
curl -vk --http2 https://127.0.0.1:9443/health

# Force HTTP/1.1 to test the fallback branch.
curl -vk --http1.1 https://127.0.0.1:9443/health

# Check if your curl build supports HTTP/2.
curl -V
```

In verbose output, look for the ALPN outcome (such as `server accepted h2` or equivalent depending on curl) and confirm status/body. `--http2` requires a curl build with HTTP/2 support; a client lacking that feature does not prove the Netty server lacks h2 support.

### 11.2. Testing ALPN Directly with OpenSSL CLI

```bash
openssl s_client \
  -connect 127.0.0.1:9443 \
  -servername localhost \
  -alpn h2,http/1.1
```

The TLS handshake output shows the selected ALPN protocol; however `s_client` does not automatically emit valid HTTP/2 HEADERS/DATA requests just because ALPN chose `h2`. Use a real HTTP/2 client or frame-level test to verify the data path.

### 11.3. Outcomes to Record

| Test path | What must be observed |
| --- | --- |
| HTTPS + h2 | TLS succeeds, ALPN `h2`, valid HTTP/2 request/response |
| HTTPS + HTTP/1.1 | TLS succeeds, ALPN/fallback `http/1.1`, correct response |
| Untrusted TLS | Production client rejects invalid certificates |
| TLS provider lacks ALPN | Fails startup or enables only allowed protocols per policy |
| h2-only client against h1-only server | Fails clearly; never sends wrong protocol requests |
| Keep-alive multiple requests | Does not mismatch responses or corrupt state |
| Proxy TLS termination | Verify ALPN on client-proxy hop and protocol on proxy-backend hop separately |

Never use `curl -k` as a default production practice. Self-signed demo certs only validate local lab flows.

### 11.4. Testing h2c on a Dedicated h2c Endpoint

```bash
# Use only with a server configured for h2c prior knowledge:
curl -v --http2-prior-knowledge http://127.0.0.1:PORT/health
```

This is **not** how you test HTTPS h2/ALPN on port 9443 of the example. If a server configures **only HTTP/1.1 Upgrade h2c** and a client uses prior knowledge, the connection can fail despite h2c Upgrade support. Document explicitly which mode each endpoint accepts.

## 12. Support Levels of Extensions: Do Not Equate Them

Not everything labeled "HTTP/2" works automatically simply by adding `netty-codec-http2`.

| Feature | Is core Netty HTTP/2 codec enough? | What else must be verified |
| --- | --- | --- |
| HTTP/2 HEADERS/DATA | Provides frame/stream API foundation | TLS/h2c negotiation, stream handlers, limits |
| Multiplexing multiple streams | Provides building blocks | Application routing, flow control, stream close/reset |
| HTTP/2 server push | Protocol primitives only | App support, peer policy, browser/market support |
| gRPC over HTTP/2 | **No** | gRPC library, metadata, trailers, serialization, deadlines |
| WebSocket over HTTP/1.1 | Unrelated to H2 codec | HTTP/1 Upgrade and WebSocket frame handlers |
| WebSocket over HTTP/2 (RFC 8441) | **Not guaranteed** | Extended CONNECT, SETTINGS negotiation, WebSocket frame codec |
| Cleartext HTTP/2 h2c Upgrade | No | HTTP/1.1 Upgrade handlers and proper wiring |
| HTTP/3 | **No** | QUIC + HTTP/3 codec/runtime, TLS 1.3/ALPN h3 |
| QUIC DATAGRAM extension | **No** | QUIC capability and extension negotiation |
| Custom HTTP/2 frame extensions | Not by default | Parser/encoder/negotiated semantics and interop |

### 12.1. "Support" Comes in Multiple Tiers

A library might:
- Provide codecs for only certain frame types.
- Offer handlers still marked incubator or behind feature flags.
- Support client side without server side, or vice versa.
- Run on one OS while missing native binaries on another.
- Enable the protocol without load tests, cancellation, or graceful draining.
- Support the base protocol without a specific extension.

Therefore never write in an architecture doc "Netty supports WebSocket over H2" without specifying **module, version, scope, API, and verification tests**.

### 12.2. Server Push Is Not a Default Requirement

HTTP/2 defines server push in some versions/deployments, yet modern browsers and ecosystems largely restrict or dropped support for it. Never treat push API presence as a requirement to enable. Evaluate client populations, cache/proxy behavior, and actual benefit before investing in it.

## 13. HTTP/2 Stream Lifecycle and Resource Limits

Supporting HTTP/2 binary frames is only the first step. One TCP connection can carry many HTTP/2 streams, each with its own state, buffers, headers, deadlines, and response writer.

### 13.1. States to Distinguish

```text
TCP/TLS connection
  → HTTP/2 preface / SETTINGS
  → Stream A: HEADERS → DATA → END_STREAM
  → Stream B: HEADERS → DATA → END_STREAM
  → Stream C: HEADERS → RST_STREAM
  → GOAWAY / close connection
```

`RST_STREAM` normally ends one specific stream; it does not require closing the entire connection. `GOAWAY` relates to connection-level draining. Closing the TCP socket on every request error or `RST_STREAM` harms sibling streams.

### 13.2. Important SETTINGS and Limits

| Resource/setting | Effect |
| --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Limits concurrent peer-initiated streams |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Limits total header list size per protocol semantics |
| `SETTINGS_HEADER_TABLE_SIZE` | Limits HPACK dynamic table state |
| `SETTINGS_INITIAL_WINDOW_SIZE` | Regulates per-stream flow-control window |
| `SETTINGS_MAX_FRAME_SIZE` | Limits payload size of a single HTTP/2 frame |
| Connection flow-control window | Limits total unconsumed DATA bytes |
| Application max request bytes | Blocks bodies spanning many DATA frames that total too much |
| Per-stream deadlines | Prevents long-lived streams from holding state forever |
| Per-connection/tenant quotas | Stops many concurrent streams/channels from exhausting resources |

SETTINGS have directionality, defaults, and wire semantics defined by the HTTP/2 spec; do not pick one per-stream number and assume the entire connection is capped. Check `Http2Settings` setters, codec builders, and HTTP/2 frame listeners in your exact Netty release.

### 13.3. HPACK and Header Memory

HTTP/2 uses **HPACK** to compress header fields. HPACK is not HTTP response body compression like gzip, nor equivalent to `Content-Encoding`. A peer can craft headers of substantial decoded size/depth, so enforce header-list size limits, dynamic table bounds, and parsing CPU budgets.

Never allow an HTTP/2 request with thousands of headers or giant values merely because body `Content-Length` is 0. Enforce header parse limits before handing off to business handlers.

### 13.4. Stream Flow Control Differs from Channel.isWritable

HTTP/2 enforces **flow control for DATA frames per stream and per connection**. `Channel.isWritable()` reflects Netty Channel/outbound buffer pressure, without fully replacing HTTP/2 stream windows or application demand.

If the consumer has not processed DATA, do not immediately expand/acknowledge the window endlessly and keep allocating buffers. Combine:
- DATA byte quotas per stream and across the connection.
- Bounded business executors / reactive demand.
- Backpressure from the receiver down to the HTTP/2 stream producer.
- Outbound writability and flow-control windows.
- Deadlines, cancellation, and `RST_STREAM` when dropping streams.

### 13.5. HTTP/2 Streams Are Not Separate TCP Sockets

`Http2MultiplexHandler` represents each stream as a child stream Channel. Yet N streams share one TCP connection and connection-level resources, so **per-stream limits cannot replace per-connection/global limits**.

Example:

```text
100 streams on one connection
  × 64 KiB app buffers / stream
  = 6.25 MiB logical buffers / connection

1000 similar connections
  = ~6.1 GiB logical buffers
```

That is an illustrative estimate before allocators, TLS, HPACK, and queued tasks. Relying only on `MAX_CONCURRENT_STREAMS` without capping decoded bodies/global bytes still risks OOM.

## 14. WebSocket over HTTP/2: Verify RFC 8441 Is Actually Enabled

HTTP/1.1 WebSockets normally use `Upgrade: websocket`, whereas WebSocket over HTTP/2 uses **extended CONNECT** per RFC 8441. You cannot simply drop HTTP/1.1's `WebSocketServerProtocolHandler` onto an HTTP/2 stream expecting RFC 8441 to work automatically.

### 14.1. Mandatory Conditions to Verify

1. The HTTP/2 connection is properly established.
2. The peer advertises `SETTINGS_ENABLE_CONNECT_PROTOCOL` per RFC 8441 before using extended CONNECT.
3. The library/handler genuinely parses and generates extended CONNECT with `:protocol`, not just ordinary HEADERS.
4. WebSocket frames flow accurately on the HTTP/2 stream after the handshake.
5. Origin/authentication, protocol masking rules, fragmentation, close handshakes, and flow control are handled properly.
6. Proxies/ingress do not strip or reject extended CONNECT.
7. Both client and server support the extension; browser/proxy/library support varies.

### 14.2. Test the Extension Handshake, Not Just HTTP/2

A test verifying ALPN `h2` followed by `GET /health` **does not prove WebSocket over H2**. Execute a real extended CONNECT and verify bidirectional messaging, stream close, invalid handshakes, flow-control pressure, and proxy compatibility.

### 14.3. Fallback When the Peer Lacks the Extension

If an application needs WebSockets and clients support only HTTP/1.1 Upgrade, expose a separate h1 WebSocket endpoint when policy permits. Never silently convert an ordinary HTTP/2 request into WebSocket or weaken security. When the extension is mandatory, fail explicitly rather than faking an incompatible connection.

## 15. gRPC Over HTTP/2: Having a Frame Codec Does Not Give You gRPC

gRPC typically uses HTTP/2 as transport while layering an application contract on top: service/method paths, message framing, serialization (usually protobuf), metadata, deadlines, statuses, and trailers.

A valid gRPC call is more than a `POST` with an HTTP/2 DATA frame. It needs:
- gRPC method routing and content-type (e.g., `application/grpc`).
- Message framing (compressed flag + length + serialized message).
- gRPC compression negotiation if used, **distinct** from HTTP `Content-Encoding` depending on protocol.
- `grpc-status` in trailing metadata.
- Deadlines, cancellation, and stream resets.
- Flow control and backpressure compatible with message consumers.
- TLS/ALPN or h2c per deployment contract.

### 15.1. grpc-netty and grpc-netty-shaded

When using gRPC Java, distinguish:

| Artifact | Consequence |
| --- | --- |
| `grpc-netty` | Uses unshaded Netty; requires managing version compatibility with all other Netty modules |
| `grpc-netty-shaded` | Netty is relocated; classes in the shaded package are not the same types as unshaded classes |

Never pass an application `io.netty.channel.ChannelHandler` into an internal pipeline expecting relocated Netty classes without a supported adapter/contract. Review the dependency graph and gRPC release notes before choosing an integration approach.

### 15.2. "Both Speak HTTP/2" Is Not Enough for Interoperability

A generic HTTP/2 client can send HEADERS/DATA to Netty without understanding protobuf messages or gRPC statuses/trailers. Interoperability must be tested using gRPC client/service stubs or proper conformance tools, not `curl --http2` alone.

## 16. HTTP/3 and QUIC: Separate Modules, Transport, and Maturity

HTTP/3 uses **QUIC over UDP** with integrated TLS 1.3 and ALPN (typically `h3`). It is not an alternate configuration of `Http2FrameCodec`.

### 16.1. Why Does HTTP/3 Need Its Own Verification Path?

```text
HTTP/2 over TLS:
  TCP socket
    → TLS (ALPN h2)
    → HTTP/2 frame codec
    → HTTP/2 streams

HTTP/3:
  UDP socket
    → QUIC stack (TLS 1.3, streams, congestion)
    → HTTP/3 codec (QPACK, control streams, etc.)
    → HTTP/3 request streams
```

HTTP/2 uses HPACK for headers; HTTP/3 uses QPACK. HTTP/2 SETTINGS and HTTP/3 SETTINGS do not share the same wire format. QUIC stream handling differs from TCP HTTP/2 stream framing.

### 16.2. Artifacts Must Be Verified Per Release

The Netty ecosystem includes QUIC and HTTP/3 projects/artifacts as incubator modules in certain release lines, such as `netty-incubator-codec-quic` and `netty-incubator-codec-http3`. **Never assume** they share the exact version number, stability tier, or classifiers of standard Netty 4.1.x modules.

Before enabling HTTP/3:

- Check the official compatibility matrix of the QUIC/HTTP3 codecs against your chosen Netty release.
- Verify native libraries/architecture/OS and TLS 1.3 capability.
- Verify server/client support, ALPN `h3`, certificates/trust/SNI.
- Verify HTTP/3 control streams, SETTINGS, QPACK limits, and request streams.
- Check UDP policies, NATs/firewalls, MTU, retransmission, and congestion/backpressure.
- Keep an HTTP/2/HTTP/1.1 fallback **per contract**; never assume every network allows UDP.
- Benchmark and fault-test in the target deployment environment.

### 16.3. Managing Alt-Svc and Fallback

An HTTP service can advertise HTTP/3 availability via `Alt-Svc` or related discovery. Still, advertising `h3` does not prove the HTTP/3 UDP endpoint is actually reachable. Never advertise production capabilities that are unimplemented or unmonitored; if UDP is blocked, fall back cleanly per client and policy.

### 16.4. Never Equate Class Presence with Support

If an incubator jar is present yet its native binary fails to load, the runtime outcome is still **unusable**. If the QUIC handshake succeeds yet the HTTP/3 codec mismatches versions, HTTP/3 is not supported. Classify it explicitly as "experimental" or "disabled" until conformance and load tests pass.

## 17. Feature-Enablement Decisions: Fail-Fast, Fallback, and Rollback

A safe design separates two decisions:

1. **Startup capability gate:** does the runtime possess the minimum components? For example, the HTTP/2 module and ALPN.
2. **Per-connection negotiation:** what protocol do client and server actually agree on? For example, `h2` or `http/1.1`.

### 17.1. Well-Defined Modes

| Mode | Behavior |
| --- | --- |
| `DISABLED` | Neither advertise nor initialize feature |
| `PREFERRED` | Attempt feature; fall back to another **permitted** protocol |
| `REQUIRED` | Missing module/transport/negotiation ⇒ fail clearly, no silent downgrade |
| `EXPERIMENTAL` | Enable only for lab/cohorts with metrics and guardrails |
| `CANARY` | Enable for a bounded traffic subset with a rollback switch |

Do not pair a single `http2Enabled=true` flag with "auto-fallback regardless of required feature," which causes surprises when gRPC or streaming clients incompatible with HTTP/1.1 connect.

### 17.2. Capability Contract Pseudocode

```java
enum Mode {
    DISABLED, PREFERRED, REQUIRED
}

final class CapabilityDecision {
    final boolean codecAvailable;
    final boolean tlsAlpnAvailable;
    final boolean transportAvailable;

    CapabilityDecision(
            boolean codecAvailable,
            boolean tlsAlpnAvailable,
            boolean transportAvailable) {
        this.codecAvailable = codecAvailable;
        this.tlsAlpnAvailable = tlsAlpnAvailable;
        this.transportAvailable = transportAvailable;
    }

    boolean canServeH2() {
        return codecAvailable
            && tlsAlpnAvailable
            && transportAvailable;
    }

    void verify(Mode mode) {
        if (mode == Mode.REQUIRED && !canServeH2()) {
            throw new IllegalStateException(
                "HTTP/2 required but capability missing");
        }
    }
}
```

This pseudocode checks only local HTTPS h2 capabilities; production must also verify real TLS provider handshakes, certs/trust, ALPN outcomes, security limits, and required extensions. Never use a vague `transportAvailable` boolean without knowing whether it refers to TCP NIO, native TCP, or QUIC UDP.

### 17.3. Rollback Must Not Cause Protocol Confusion

If HTTP/2 is running and the codec hits a connection error, never take leftover HTTP/2 bytes from the socket and reparse them as HTTP/1.1 to "save" the request; they are incompatible wire protocols. Fallback must happen **during negotiation** or on a new connection, never by swapping parsers mid-stream on a corrupted socket.

### 17.4. Feature Flags and Deployment

A staged rollout might:
1. Keep HTTP/1.1 as baseline.
2. Enable capability probes and metrics without routing h2 traffic yet.
3. Enable h2 in canary (TLS/ALPN) with capped connections.
4. Ramp traffic while handshakes, statuses, latency, stream resets, and memory stay healthy.
5. Enable extensions such as gRPC/WebSocket CONNECT only after dedicated tests pass.
6. Keep a kill switch to stop advertising h2, drain sessions, and roll back routing if needed.

Never shut off a protocol abruptly ignoring open requests/streams. Use graceful shutdown and semantics like HTTP/2 GOAWAY where appropriate.


## 18. EmbeddedChannel: Smoke-Testing HTTP/2 Modules and Pipelines

`EmbeddedChannel` instantiates Netty handlers without opening real TCP ports. It is a good verification step for **API/codec wiring** prior to integration tests. However, it **does not** substitute for TLS handshakes, ALPN, TCP transport, h2c upgrades, or end-to-end HTTP/2 frame interoperability.

### 18.1. Code Http2PipelineSmokeTest.java

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2PipelineSmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel connection = new EmbeddedChannel(
            Http2FrameCodecBuilder.forServer().build(),
            new Http2MultiplexHandler(
                new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline()
                            .addLast("convert",
                                new Http2StreamFrameToHttpObjectCodec(
                                    true))
                            .addLast("aggregate",
                                new HttpObjectAggregator(8192));
                    }
                }));

        try {
            if (connection.pipeline()
                    .get(Http2FrameCodec.class) == null) {
                throw new AssertionError(
                    "Missing HTTP/2 frame codec");
            }

            connection.runPendingTasks();

            // Checks API/pipeline structure, NOT proof
            // that HTTP/2 requests are processed cleanly.
            System.out.println("HTTP/2 pipeline constructed");
        } finally {
            // Release any remaining test frames/buffers.
            connection.finishAndReleaseAll();
        }
    }
}
```

### 18.2. What Does This Smoke Test Prove?

- `Http2FrameCodecBuilder`/`Http2MultiplexHandler` load and initialize on the actual classpath.
- HTTP/2 handlers attach cleanly to `EmbeddedChannel`.
- The per-stream pipeline includes converter and aggregator in its initializer.
- Queued test messages are cleaned up on completion.

It **does not prove**:
- TLS or ALPN support for `h2`.
- That clients send valid HTTP/2 preface/SETTINGS and the server decodes them.
- That WebSocket extended CONNECT or gRPC works.
- That multiple streams flow-control properly.
- That native transports can register sockets on the target OS.

### 18.3. Advanced Tests to Add

A real HTTP/2 frame-level test should wire **two codec endpoints** (client/server), exchanging outbound `ByteBuf`s between two `EmbeddedChannel`s to exercise:

1. Client sending HTTP/2 connection preface/SETTINGS.
2. Server replying with SETTINGS and both sides ACKing per protocol.
3. Client opening HEADERS on a valid stream and sending DATA with END_STREAM.
4. Server receiving the stream and returning HEADERS and DATA.
5. Client receiving the response on the right stream.
6. Opening 2–3 concurrent streams whose responses complete out of order without mixing stream IDs.
7. Sending `RST_STREAM` on one stream and confirming the sibling stream continues.
8. Sending oversized headers and verifying protocol error/cleanup.
9. Exhausting the flow-control window and verifying output stops growing unboundedly.
10. Verifying GOAWAY drains cleanly and rejects invalid new streams.

Byte exchanges must reflect the Netty handler semantics of your chosen version; never craft arbitrary HTTP/2 bytes and assume frames are valid. `finishAndReleaseAll` frees only queued messages left in the test, not buffers already pulled out by the test owner.

## 19. Integration Test and Interoperability Plan

Codec-level tests are only the start. For features enabled over TLS, CI must verify **real connections** against the target JDK/OS and clients present in your system.

### 19.1. Protocol Test Matrix

| Scenario | Environment | Assertion required |
| --- | --- | --- |
| HTTPS h2 succeeds | HTTP/2-capable TLS/ALPN client | Selected `h2`, valid request/response |
| HTTPS HTTP/1.1 fallback | HTTP/1.1-only client | Valid response when policy permits |
| H2 required, peer H1-only | Strict client/server config | Fails clearly, no wrong-protocol requests sent |
| Bad cert hostname/trust | Production-mode client verifier | TLS fails; never disable verification |
| Native unavailable | Missing Linux/macOS artifact | Fail-fast or NIO fallback per mode |
| Version mismatch | Conflicting runtime classpath | Reports dependency error clearly, never silently ignores |
| HTTP/2 SETTINGS mismatch | Low-limit test peer | App respects limits / no OOM |
| Many concurrent streams | Real HTTP/2 client | Data stays per-stream, no starvation |
| Stream cancellation | One stream RST | Sibling streams not accidentally closed |
| GOAWAY/drain | Rolling deploy/shutdown | In-flight streams get deadlines and cleanup |
| h2c prior knowledge | Dedicated cleartext endpoint | Valid preface/SETTINGS |
| h2c Upgrade | HTTP/1.1 Upgrade endpoint | Clean upgrade, no parser desync |
| WebSocket RFC 8441 | Extension-aware peer | SETTINGS + extended CONNECT + bidirectional data |
| gRPC | gRPC client/stub | Metadata, trailers, deadlines, streaming, status |
| HTTP/3 | QUIC/HTTP3 client | `h3` handshake and real request streams |
| Proxy/CDN | Production-like network path | Each hop uses expected protocol |
| Backpressure/load | Slow clients/large bodies | CPU/memory/queues remain bounded |
| Unsupported extension | Peer omits capability | Extension never emitted contrary to contract |

### 19.2. Splitting Compatibility Tests by Environment

CI jobs can be split into:

```text
Job A: Pure Java NIO + JDK TLS, HTTP/1.1/h2
Job B: Linux native Epoll (if production target)
Job C: macOS/KQueue (if target platform)
Job D: h2c prior knowledge + Upgrade
Job E: Proxy/ingress interoperability
Job F: gRPC / WebSocket extended CONNECT
Job G: QUIC/HTTP3 native (when feature is enabled)
```

Do not conclude Epoll/KQueue works just because `NioEventLoopGroup` passed in CI. When HTTP/3 is experimental, isolate its CI job and feature flag so it does not widen the entire service's dependency footprint accidentally.

### 19.3. Asynchronous Tests Must Never Block the EventLoop

In both tests and production, never call `ChannelFuture.sync()`, `Future.get()`, `Thread.sleep()`, blocking JDBC, or synchronous HTTP clients from inside an EventLoop handler. Use listeners, properly managed `CompletableFuture`s, or bounded executors.

With `EmbeddedChannel`, drive pending/scheduled tasks via the test harness; avoid flaky timing tests built on arbitrary sleeps. Measure latency and queue waits in dedicated integration tests.

## 20. Security and Resource Protections Before Enabling HTTP/2 Extensions

An application upgrading from HTTP/1.1 sees a shifted load profile after enabling multiplexing: fewer TCP connections, yet **many more streams per connection**. That shifts resource concentration and failure domains.

### 20.1. Minimum Limits

- Connection caps per server, account, and tenant.
- HTTP/2 concurrent stream cap.
- Header-list size and HPACK table budget.
- Frame size and total DATA bytes per stream.
- Per-connection/global in-flight decoded bytes.
- Bounded business executor threads + bounded queue; never let `CallerRunsPolicy` block the EventLoop.
- Per-stream deadlines, request body deadlines, and idle/keep-alive policies.
- TLS handshake timeouts, cipher/protocol policies, and certificate verification.
- `RST_STREAM`/`GOAWAY`/`PING`/`SETTINGS` rate budgets per threat model.
- Outbound pending bytes and HTTP/2 flow-control windows.
- Metrics to detect stream-reset floods, queue saturation, and slow consumers.

### 20.2. Rapid Reset and Frame-Level Abuse

A peer can open/close streams rapidly or send malformed frames/headers to burn CPU and cause churn. Capping **currently open** streams does not cap how many streams are opened per second.

Hence verify Netty/proxy security patches, set appropriate rate limits, handle invalid/reset frames cleanly, and monitor anomalies. Never "boost performance" by disabling codec validations.

### 20.3. H2C and Trust Boundaries

Never expose a public h2c endpoint assuming traffic is "TLS-terminated at the proxy" if unprotected or unauthenticated segments remain along the path. Clarify:
- Client → ingress: which TLS, which ALPN?
- Ingress → backend: HTTP/1.1, h2, h2c, or gRPC?
- Who enforces authorization, client identity, and rate limits?
- Which headers from the proxy are trusted? Can clients spoof them?
- Do fallback paths alter security controls?

### 20.4. Reference Counting Across Streams/Channels

HTTP/2 DATA frames carry `ByteBuf`s with ownership. When handing buffers off to async workers:

```java
// SKELETON: assuming data is a ByteBuf from an inbound frame.
int n = data.readableBytes();
if (!reserveBytesForStream(n)) {
    rejectStream();
    return;
}

byte[] snapshot = new byte[n];
data.getBytes(data.readerIndex(), snapshot);

// After callback, inbound frame may be released.
// Worker uses only snapshot; releases reservation once.
submitBounded(snapshot);
```

`reserveBytesForStream`, `rejectStream`, and `submitBounded` are application extension points, not built into Netty. If using `retain()` instead of snapshotting, define explicit owner releases across success, failure, cancellation, `RST_STREAM`, and connection close.

### 20.5. SETTINGS and HTTP/2 Do Not Replace Authorization

`MAX_CONCURRENT_STREAMS` caps stream creation, not which APIs a user is allowed to call. Header validation, authentication, authorization, content validation, tenant quotas, and auditing remain application/gateway responsibilities.

## 21. Telemetry: How Do You Know the Feature Actually Works?

Beyond logging `feature.enabled=true`, collect metrics on **negotiation and the data path**:

| Metric | Meaning |
| --- | --- |
| `tls_handshake_total{result=...}` | TLS successes/failures |
| `alpn_selected_total{protocol=...}` | Real connections selecting h2/h1 |
| `http2_connection_active` | Active HTTP/2 connections |
| `http2_stream_active` | Currently open streams |
| `http2_stream_open_total` | Stream open rate |
| `http2_rst_stream_total` | Stream resets by reason/class |
| `http2_goaway_total` | Connection drains/errors |
| `http2_header_list_rejected_total` | Oversized/invalid headers |
| `http2_inflight_data_bytes` | DATA bytes currently retained by app |
| `http2_flow_control_stall_seconds` | Time spent lacking credit/writability |
| `http2_frame_decode_errors_total` | Malformed/unsupported frames |
| `http2_request_latency_seconds` | Latency per route/operation |
| `transport_selected_total{family=...}` | NIO/Epoll/KQueue usage |
| `http3_quic_handshake_total` | Real QUIC/HTTP3 handshakes |
| `feature_fallback_total{from=...,to=...}` | Policy-driven fallbacks |
| `feature_startup_rejected_total` | Fail-fast rejections due to missing capability |

Separate `h2`, `h2c`, and `h3` in telemetry. Never lump all protocols under `http2=true`, because ALPN errors and QUIC errors require completely different fixes.

### 21.1. Cardinality and Sensitive Data

Use low-cardinality labels: protocol, transport, error class, route template, status class. Never use individual stream IDs, request IDs, IPs, tokens, or raw paths as time-series labels. Keep controlled correlation IDs in logs and avoid logging raw bodies or secret-bearing headers.

### 21.2. Rollback Signals

Roll back when:
- ALPN mismatch rates jump above baseline.
- TLS handshake failures spike after enabling h2.
- `RST_STREAM`/`GOAWAY` rates become abnormal.
- Stream p99 latency and queue wait climb.
- HPACK/decoded bytes and direct memory grow unboundedly.
- Proxies support only h1 upstream, causing resets/502s.
- HTTP/3 UDP is blocked across most network paths or native code crashes.

Base rollback decisions on measured SLOs/baselines rather than a single isolated error in a lab.

## 22. Troubleshooting Common Failures

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `NoClassDefFoundError: ...http2...` | Missing codec or bad packaging | Runtime classpath/dependency graph |
| `NoSuchMethodError` on Netty class | Mixed versions | BOM, dependency resolution, shaded jars |
| Native Epoll/KQueue unavailable | OS/classifier/native binary mismatch | `isAvailable()`, runtime cause |
| TLS succeeds yet chooses http/1.1 | Peer didn't offer h2 / ALPN config | ClientHello, provider, ALPN logs |
| TLS handshake fails | Cert/trust/cipher/provider | TLS stack diagnostics |
| h2 preface parsed as HTTP/1.1 | Wrong protocol selection | ALPN/h2c routing, decoder ordering |
| `PROTOCOL_ERROR` after negotiation | Broken framing/SETTINGS/headers | HTTP/2 frame logs and conformance tests |
| Valid HEADERS yet no app request seen | Missing stream routing/converter | Multiplex handler, stream initializer |
| One reset stream kills entire connection | Wrong cleanup scope | RST_STREAM vs GOAWAY policy |
| High p99 despite h2 multiplexing | Blocked EventLoop, windows/queues | Profiling, flow-control metrics |
| Memory grows with stream count | Unbounded decoded ByteBuf/business state | Stream/global byte quotas |
| h2c Upgrade fails | Endpoint supports only prior knowledge | Upgrade handler order, request headers |
| WebSocket h2 fails | Missing RFC 8441/SETTINGS support | Extended CONNECT handshake tests |
| gRPC gets HTTP/2 200 then client errors | Missing gRPC framing/trailers | gRPC library/status metadata |
| HTTP/3 classes present yet fails to run | Missing QUIC/native/UDP/ALPN h3 | QUIC runtime/OS/firewall tests |
| Client sees 502 behind proxy | Hop protocols diverge from expectations | Ingress/upstream protocol settings |
| Security scanner flags codec CVE | Unpatched release | Vendor security advisories and upgrade plan |

### 22.1. Separate Three Key Failure Classes

```text
Dependency failure:
  missing class / linkage mismatch
  → fix build/runtime artifacts

Negotiation failure:
  TLS/ALPN/h2c/QUIC failed to agree on protocol
  → fix endpoint/peer/provider configuration

Protocol/data failure:
  invalid HEADERS/DATA/flow-control/extension
  → fix codec logic, limits, application semantics
```

Never use one catch-all `exceptionCaught` logging every error as "Network disconnected"; that hides whether you need to roll back a feature, switch providers, or fix a stream handler.

## 23. Checklist Before Enabling a New Protocol

Use the table below as a review template. The "Expected evidence" column should be populated with test results, deployment manifests, or runbooks—not merely "looked at it."

| Item | PASS/FAIL question | Expected evidence |
| --- | --- | --- |
| Protocol contract | H2 TLS, h2c, or H3? What fallback? | Endpoint spec + mode |
| Dependencies | Are required modules present at runtime? | Resolved dependency tree/image |
| Versions | Are Netty modules mutually compatible? | BOM + compatibility review |
| Native | Do OS/arch/classifiers match? | Availability probe on target |
| TLS | Are ALPN, cert, trust, cipher policies valid? | TLS integration test |
| Handshake | Does peer actually select intended protocol? | ALPN/Upgrade/QUIC traces |
| Codec | Do HEADERS/DATA decode/encode cleanly? | Frame-level tests |
| Streams | Do multiplex/reset/GOAWAY work? | Concurrent stream tests |
| Extensions | Do peers advertise and honor extensions? | Feature-specific interop tests |
| Memory | Are stream/connection/global quotas enforced? | Load/invariant tests |
| CPU | Is the EventLoop kept non-blocking? | Profiling + executor metrics |
| Security | Are parser limits, DoS mitigations, auth in place? | Threat review + negative tests |
| Observability | Are counters tracking selected protocols/errors? | Dashboards/alerts |
| Deployment | Do proxies/networks pass the protocol? | End-to-end tests |
| Rollback | Is there a disable/drain path on errors? | Runbook + canary rollback drill |

### 23.1. Sample Architecture Decision Record

```text
Feature: HTTPS HTTP/2 server endpoint /api
Required: false (preferred with HTTP/1.1 fallback)
Netty family: validated 4.1.x release
HTTP/2 module: netty-codec-http2, present
TCP transport: NIO on all targets
TLS provider: JDK, ALPN probe PASS
ALPN offered: h2, http/1.1
ALPN live test: h2 PASS, HTTP/1.1 PASS
Extended CONNECT: DISABLED
HTTP/3/QUIC: DISABLED
Stream limits: configured + verified
Memory/CPU quotas: configured + measured
Proxy interoperability: PASS
Canary size: controlled
Rollback path: disable h2 advertisement; drain connections
Decision: ENABLE CANARY ONLY
```

Values above are an example showing **the shape of evidence**, not claims about any real workspace or deployment. Where `h2-only` is needed, mode must be `REQUIRED` with no HTTP/1.1 fallback.

### 23.2. When to Raise a BLOCKER Instead of Silently Switching Protocols?

In real operations, block enablement if:
- A mandatory runtime module/protocol is missing.
- ALPN/handshake cannot be verified.
- Dependency conflicts or native crashes occur.
- A requested extension has no verified implementation.
- Limits are undefined for public traffic.
- A high-risk change lacks a rollback path.

That is a **protocol rollout** blocker, distinct from completing a **Markdown lesson** in content authoring.

## 24. Common Mistakes When Adding Extensions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding only `netty-codec-http2` and calling it an HTTP/2 server | Missing negotiation/stream handlers | Verify ALPN, frame codec, multiplex |
| Installing `HttpServerCodec` for binary HTTP/2 | Misparses frames/preface | Select pipeline per protocol |
| Treating Epoll as mandatory for h2 | Misses NIO/JDK capabilities | Separate transport from TLS/protocol |
| Pairing `NioEventLoopGroup` with `EpollSocketChannel` | Registration error | Match group/Channel family |
| Thinking OpenSSL is the only way to get ALPN | Unnecessary native dependencies | Probe actual JDK TLS ALPN |
| Assuming ALPN choosing h2 means requests work | Skips SETTINGS/stream testing | Integration-test H2 data path |
| Using h2c Upgrade handler for prior knowledge untested | Broken handshake | Test both h2c modes separately |
| Treating HTTP/3 as HTTP/2 over UDP | Completely wrong wire format | QUIC + HTTP/3 stack |
| Using incubator codecs without pinning compatibility | Unpredictable runtime crashes | Pin versions + native classifiers |
| Mixing `grpc-netty-shaded` with unshaded types | Class incompatibility | Respect dependency packaging |
| Treating h1 WebSocket Upgrade as RFC 8441 | Extended CONNECT fails | Check SETTINGS and handlers |
| Skipping SETTINGS/HPACK limits | Header CPU/memory attacks | Layered protocol limits |
| Capping per-stream without connection/global caps | Many streams cause OOM | Per-stream + connection + global budgets |
| Blocking EventLoop across multiple H2 streams | Head-of-line on EventLoop | Bounded offload, async callbacks |
| Closing whole connection on every `RST_STREAM` | Disrupts sibling streams | Separate stream-level vs connection-level |
| Silent fallback when h2 is required | Breaks gRPC/streaming contracts | `REQUIRED` fail-fast |
| Using `curl -k` in production | Disables certificate verification | Lab only; production uses proper trust |
| Not testing through proxies | Backend runs h1 despite client h2 | Test protocol at each hop |
| Testing only `EmbeddedChannel` | Misses TLS/network/native bugs | Test real TLS/ALPN sockets |
| Not measuring ALPN outcomes | Blind to actual protocol usage | Track selected protocol metrics |
| Enabling server push by default | Incompatible/unhelpful | Evaluate peer support and UX |
| Missing rollback/drain plan | Drops active requests on disable | Canary + GOAWAY/shutdown policy |

## 25. Practice Exercises

**Exercise 1 — Inventory missing modules.** Given a Netty server with only `netty-codec-http` and `netty-handler`, identify what is missing to support `h2`. Distinguish dependencies to add from pipeline configuration changes.

**Exercise 2 — Three protocol contracts.** Write endpoint specifications for HTTPS `h2`, h2c prior knowledge, and h2c HTTP/1.1 Upgrade. State the initial byte sequences/negotiation for each.

**Exercise 3 — Dependency alignment.** Configure a Maven BOM or Gradle platform in a test project. Inspect the resolved graph and explain why mismatched compile vs runtime versions can throw `NoSuchMethodError`.

**Exercise 4 — Native compatibility.** Run `CapabilityProbe` on Linux and another OS. Explain why Epoll being unavailable does not prevent HTTP/2 from running on Java NIO.

**Exercise 5 — JDK ALPN.** Use `SslProvider.isAlpnSupported(SslProvider.JDK)` alongside a loopback TLS handshake, comparing provider capability against the actual negotiated ALPN protocol.

**Exercise 6 — ALPN fallback.** Configure a server accepting both `h2` and `HTTP/1.1`. Test two matching clients; record response protocols and verify `/health` works on both.

**Exercise 7 — h2-only.** Switch policy to `REQUIRED` and connect an HTTP/1.1-only client. Prove the system fails cleanly without returning a misleading fake success response.

**Exercise 8 — HTTP/2 pipeline.** Initialize `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`. Send a test request with HEADERS/DATA and respond on the corresponding stream channel.

**Exercise 9 — h2c modes.** Test separate prior-knowledge and Upgrade endpoints, checking the capabilities and boundaries of your pinned Netty version.

**Exercise 10 — Flow control.** Open two HTTP/2 streams, one with a very slow downstream consumer and one fast. Measure per-stream/connection windows, pending bytes, and fairness.

**Exercise 11 — HPACK/header limits.** Send a header list exceeding the configured bound. Ensure it is rejected per policy without creating unbounded body/application state.

**Exercise 12 — Stream reset.** Cancel stream A with `RST_STREAM` while letting stream B proceed. Assert only A's resources are cleaned up.

**Exercise 13 — Graceful GOAWAY.** While the server drains, emit GOAWAY and wait for active streams within a deadline before closing the connection. Verify no new streams open against policy.

**Exercise 14 — WebSocket extended CONNECT.** Draft an RFC 8441 checklist covering SETTINGS enablement and proxy support. Claim support only once real extended CONNECT tests pass.

**Exercise 15 — gRPC.** Build a gRPC service with gRPC Java. Identify the role of HTTP/2 transport relative to gRPC statuses/trailers, protobuf, and deadlines.

**Exercise 16 — HTTP/3 readiness.** Verify QUIC/HTTP3 codec versions, native artifacts, TLS 1.3, ALPN `h3`, and UDP reachability in your target environment. Draft a rollout plan with fallback and handshake-failure metrics.

**Exercise 17 — Security review.** List HTTP/2 DoS threats such as high stream churn, header compression abuse, PING floods, and slow consumers; pair each threat with a specific quota/metric.

**Exercise 18 — Version conflict.** Simulate a dependency graph with two conflicting Netty versions in a lab; explain how to trace the root cause and fix it at the source instead of catching and ignoring `LinkageError`.

**Exercise 19 — Proxy hops.** Client negotiates `h2` with a reverse proxy, which forwards HTTP/1.1 to the backend. Document the protocol per hop and explain why the backend never receives binary HTTP/2 frames.

**Exercise 20 — Canary and rollback.** Write an ADR following section 23.1's style, defining rollback triggers based on ALPN, p99 latency, GOAWAY, `RST_STREAM`, and memory. Practice disabling the protocol and draining gracefully.

### Self-Check Questions

1. Why is having `Http2FrameCodecBuilder` on the classpath insufficient to claim HTTP/2 is ready?
2. Which capability axes must be checked beyond the codec module?
3. How do `h2` and `h2c` differ in connection startup?
4. How do h2c prior knowledge and HTTP/1.1 Upgrade differ in initial byte sequences and pipelines?
5. What role does `ApplicationProtocolNegotiationHandler` play?
6. Why is Epoll not mandatory for HTTP/2?
7. Why can the JDK TLS provider support ALPN without native OpenSSL?
8. Why does a successful ALPN handshake not prove HEADERS/DATA work properly?
9. How do `Http2FrameCodec` and `Http2MultiplexHandler` differ in responsibility?
10. Is an HTTP/2 stream Channel equivalent to a TCP socket?
11. Why do stream-level quotas not replace connection/global budgets?
12. What resource does `SETTINGS_MAX_CONCURRENT_STREAMS` control, and what does it leave uncontrolled?
13. How does HPACK differ from gzip `Content-Encoding`?
14. What scope do `RST_STREAM` and `GOAWAY` affect?
15. Why must flow-control windows be checked in addition to `Channel.isWritable()`?
16. Does the binary HTTP/2 codec automatically provide gRPC statuses/trailers?
17. What extension negotiation does WebSocket RFC 8441 require?
18. Can HTTP/1.1 WebSocket Upgrade substitute for HTTP/2 extended CONNECT?
19. Why does HTTP/3 need QUIC and its own HTTP/3 codec?
20. What version/native mismatches can affect incubator modules?
21. How does `grpc-netty-shaded` differ from `grpc-netty` regarding classpath/types?
22. When should you fail fast vs fall back to HTTP/1.1?
23. Why is falling back mid-stream on a socket that already carried HTTP/2 frames dangerous?
24. What does `EmbeddedChannel` verify, and what does it fail to verify?
25. Which metrics prove production traffic actually uses `h2`?
26. If clients speak `h2` to a proxy while the backend speaks `h1`, does that mean the backend supports `h2`?
27. Why must native classifiers be checked against OS/architecture?
28. Does HTTP/2 support require server push?
29. What should block a rollout if byte/CPU quotas are missing?
30. How do you build an evidence-backed decision before enabling an extension in production?

**Conclusion:** To add HTTP/2 or an extended protocol to Netty, start with the **protocol contract**, then verify **dependencies and versions**, **transports and TLS/ALPN/QUIC**, **codecs and stream semantics**, and finally **security, memory, flow control, interoperability, observability, and rollback**. Never equate "API exists" with "fully supported." NIO/Epoll/KQueue are I/O transport choices; HTTP/2 and HTTP/3 are distinct protocols; WebSocket extended CONNECT and gRPC add extra contracts. Clear capability gates paired with testing on the target runtime prevent shipping features that pass demos yet fail, stall EventLoops, or leak unbounded memory in production.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html)
- [Netty 4.1 API — Http2FrameCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html)
- [Netty 4.1 API — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html)
- [Netty 4.1 API — Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html)
- [Netty 4.1 API — Http2Settings](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html)
- [Netty 4.1 API — CleartextHttp2ServerUpgradeHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/CleartextHttp2ServerUpgradeHandler.html)
- [Netty 4.1 API — Http2ServerUpgradeCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ServerUpgradeCodec.html)
- [Netty 4.1 API — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 API — SslProvider](https://netty.io/4.1/api/io/netty/handler/ssl/SslProvider.html)
- [Netty 4.1 API — OpenSsl](https://netty.io/4.1/api/io/netty/handler/ssl/OpenSsl.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Native transports](https://netty.io/wiki/native-transports.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [gRPC — Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)
