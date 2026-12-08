# SslContext, SslHandler, and Pipeline Placement

## 1. Why Is TLS Needed in Netty Applications?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, applications are built on asynchronous components such as `EventLoop`, `Channel`, `ChannelPipeline`, codecs, `ByteBuf`, and reference-counting resource management. When client/server connections exchange sensitive information over TCP, TCP itself **neither encrypts nor authenticates the identity** of the remote peer. TLS adds three essential properties:

- **Confidentiality:** application data is encrypted in transit.
- **Data integrity:** TLS helps detect unauthorized modification of data on the wire.
- **Peer authentication:** the client typically authenticates the server via its certificate and hostname; the server can authenticate the client via a certificate if **mutual TLS (mTLS)** is deployed.

Netty provides `SslContext` and `SslHandler` in the `io.netty.handler.ssl` package to integrate TLS into an asynchronous TCP pipeline. These two classes serve application-layer protocols such as HTTPS, WSS (WebSocket Secure), HTTP/2, and custom TCP protocols.

> **Lesson objective:** understand the responsibilities of `SslContext` and `SslHandler`, the exact placement of TLS in `ChannelPipeline`, how to configure both server and client, how to wait for the TLS handshake, how to recognize certificate errors, and how to test encrypted data flows. Examples use the **Netty 4.1** API and Java with `SslProvider.JDK` for clear TLS handling that maps cleanly to JSSE.

## 2. Where Does TLS Sit in the Protocol Stack?

For a WSS connection over TCP, the layers are ordered as follows:

```text
Business messages (chat, events, JSON payloads, ...)
       ↕
WebSocket frames (Text, Binary, Ping, Pong, Close)
       ↕
HTTP/1.1 upgrade (only during the WebSocket opening phase)
       ↕
TLS records (encryption, decryption, authentication)
       ↕
TCP socket
```

TLS protects **the bytes of upper-layer protocols**. Therefore, `SslHandler` must be applied before encrypted bytes reach the HTTP/WebSocket decoder or application decoder.

There are two phases to distinguish:

1. **TCP connected:** the `Channel` has connected to the remote machine. At this point, the TLS handshake **may not yet be complete**.
2. **TLS authenticated/established:** both sides have negotiated security parameters and, according to the trust configuration, verified certificates. Once `SslHandler.handshakeFuture()` completes successfully, application bytes are exchanged over the TLS connection.

For `wss://`, the HTTP Upgrade to establish WebSocket is performed only after the TLS handshake succeeds. The TLS handshake is not an HTTP Upgrade, and an HTTP Upgrade does not verify certificates in place of TLS.

## 3. Three Key Components: SslContext, SSLEngine, and SslHandler

| Component | Role | Lifecycle Scope |
|---|---|---|
| `SslContext` | Holds TLS policy: certificates/keys, trust manager, protocols, ciphers, provider, ALPN, and client certificate requirements | Created at server/client configuration level; **reused** across multiple connections |
| `SSLEngine` | TLS state machine: handles handshake, encryption, and decryption of TLS records | **Dedicated per connection** |
| `SslHandler` | Netty adapter bridging `SSLEngine` into asynchronous read/write flows; handles TLS handshake, `ByteBuf` unwrap/wrap, and TLS shutdown | **Dedicated to a single `Channel`** |

The typical object creation flow is:

```text
SslContextBuilder
     │ build()
     ▼
  SslContext  ──────────┐  Shared configuration
     │                  │
     ├── newHandler(alloc) ────► SslHandler A ──► Channel A
     │
     ├── newHandler(alloc) ────► SslHandler B ──► Channel B
     │
     └── newHandler(alloc) ────► SslHandler C ──► Channel C
```

`SslContext` is shared by configuration; **never share a single `SslHandler` or `SSLEngine` across multiple Channels**. `SslHandler` holds per-connection TLS session state, buffers, and asynchronous tasks. Create a new `SslHandler` when initializing each `Channel` via `SslContext.newHandler(...)`.

### 3.1. SslContextBuilder Is Where TLS Policy Is Declared

`SslContextBuilder.forServer(...)` configures a server with its certificate and private key. `SslContextBuilder.forClient()` configures a client with server certificate verification. Common options include:

- `keyManager(...)`: the private key and certificate chain that an endpoint uses to prove its identity.
- `trustManager(...)`: the CAs/certificates that an endpoint trusts when verifying a peer.
- `clientAuth(ClientAuth.REQUIRE)`: requires the client to present a valid certificate, used for mTLS servers.
- `protocols(...)` and `ciphers(...)`: restricts TLS versions and algorithms according to security policy.
- `sslProvider(...)`: selects the TLS implementation, such as `JDK` or `OPENSSL` if supported by the environment.
- `applicationProtocolConfig(...)`: negotiates ALPN, commonly used for HTTP/2.

`SslContext` is built before accepting connections. Reading key files, certificates, and constructing a context can be expensive; do not perform this inside per-packet callbacks on the EventLoop.

### 3.2. What Is SslHandler?

`SslHandler` is a Netty handler that processes both **inbound** and **outbound** directions:

- **Inbound:** receives `ByteBuf` containing **TLS ciphertext** from the socket, processes TLS records, and delivers **plaintext** to downstream handlers.
- **Outbound:** receives **plaintext** from codecs/applications behind it, frames and encrypts it into TLS records before writing to the socket.
- **Handshake:** drives ClientHello/ServerHello, certificate validation, transitions state to a secured connection, or emits a failure event.
- **Shutdown:** participates in sending/receiving TLS `close_notify` and closing the transport depending on pipeline close behavior.

TLS may produce more or fewer records than the number of application-level `write()` calls. **Do not assume one written `ByteBuf` corresponds to one TCP packet or one TLS record.**

## 4. Placement of SslHandler in ChannelPipeline

### 4.1. Rule for Immediate TLS Upon Connection

For a typical HTTPS/WSS server, place `SslHandler` **at the head of the TCP byte-processing pipeline**:

```text
Inbound — bytes arriving from socket:
SocketChannel
   │ TLS ciphertext
   ▼
SslHandler                 → decrypts TLS, emits plaintext ByteBuf
   │
   ▼
HttpServerCodec            → decodes HTTP requests, encodes HTTP responses
   │
   ▼
HttpObjectAggregator       → aggregates HTTP messages when needed
   │
   ▼
WebSocketServerProtocolHandler → HTTP upgrade and WebSocket frame codec
   │
   ▼
ApplicationHandler         → handles Text/Binary/Ping/Pong per application logic
```

For outbound traffic, the path from the application handler to the socket flows in the **reverse direction**:

```text
ApplicationHandler
   │ messages / WebSocket frames
   ▼
Appropriate encoders in the pipeline
   │ plaintext ByteBuf
   ▼
SslHandler                 → encrypts into TLS ciphertext
   │
   ▼
SocketChannel              → sends ciphertext over TCP
```

Note: `ChannelPipeline` propagates inbound events from head to tail, whereas outbound operations generally propagate from the calling context back toward the head of the pipeline. Therefore, `SslHandler` near the socket must receive **ciphertext** on reads and **codec-prepared plaintext** on writes. Calling `ctx.writeAndFlush(...)` from a handler placed **before** `SslHandler` can bypass `SslHandler`; you must understand outbound propagation direction when writing custom handlers.

A classic mistake:

```java
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
```

With this placement, `HttpServerCodec` sees TLS ciphertext on the very first byte. The result can be a `DecoderException`, invalid HTTP character errors, or rejected requests before the TLS handshake ever finishes.

Correct for direct TLS connections:

```java
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
pipeline.addLast("http", new HttpServerCodec());
```

### 4.2. Valid Exceptions

The "SslHandler first" rule should be understood as: **first among handlers processing encrypted application data**. Certain supporting layers need to precede it:

- **SNI server:** `SniHandler` can sit in front to inspect ClientHello, select an `SslContext` by hostname, and insert/replace with the corresponding `SslHandler`.
- **Proxy Protocol:** if infrastructure sends a PROXY header before TLS bytes, trusted headers must be decoded before TLS processing; this configuration must be designed around proxy architecture and trust boundaries.
- **STARTTLS:** protocols that start in plaintext and negotiate an upgrade; `SslHandler` is added to the pipeline only at a well-defined state transition point. Do not apply this pattern arbitrarily to direct WSS/HTTPS.
- **TLS termination at reverse proxy:** if a proxy already terminates TLS and forwards plaintext HTTP to Netty, the Netty pipeline does not directly handle TLS for that hop. Security between the proxy and backend must still be decided separately.

## 5. Server Example: HTTPS/WSS with Netty

### 5.1. Initializing an SslContext for the Server

This example uses a PEM certificate and PEM private key provided by operations. Paths are illustrative; private keys must be managed via a secret manager or strict file permissions.

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

public final class TlsConfiguration {
    public static SslContext createServerContext() throws Exception {
        File certChain = new File("/secure/tls/server-chain.pem");
        File privateKey = new File("/secure/tls/server-key.pem");

        return SslContextBuilder
                .forServer(certChain, privateKey)
                .sslProvider(SslProvider.JDK)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }

    private TlsConfiguration() {}
}
```

**Explanation:**

- `server-chain.pem` typically contains the leaf certificate along with intermediate certificates to send to the peer, in proper order; the root CA usually does not need to be sent.
- `server-key.pem` must match the public key in the certificate; never commit private keys to a repository.
- `SslProvider.JDK` uses the JVM's JSSE. `SslProvider.OPENSSL` may have different performance characteristics and ALPN support, requiring verification of availability and operational policy.
- `protocols("TLSv1.3", "TLSv1.2")` requires runtime support for the selected versions. TLS 1.3 should be preferred when compatible; TLS 1.2 may be retained to support allowed legacy clients. Do not use SSLv3/TLS 1.0/1.1.

If real certificates are not yet available for development environments, use certificates issued by an internal/test CA and configure the client to trust that CA. **Do not disable certificate verification** just to make an example run.

### 5.2. Initializing Each Channel's Pipeline

The following example assumes the server has bound an appropriate TCP port (such as 8443). HTTP and WebSocket configuration sits behind TLS:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class SecureWsInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext serverTlsContext;

    SecureWsInitializer(SslContext serverTlsContext) {
        this.serverTlsContext = serverTlsContext;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        // Must create a new SslHandler for each Channel.
        SslHandler ssl = serverTlsContext.newHandler(channel.alloc());
        ssl.setHandshakeTimeoutMillis(10_000);

        ChannelPipeline p = channel.pipeline();
        p.addLast("tls", ssl);
        p.addLast("tlsEvents", new TlsEventHandler());
        p.addLast("httpCodec", new HttpServerCodec());
        p.addLast("httpAggregator", new HttpObjectAggregator(65_536));
        p.addLast("wsProtocol", new WebSocketServerProtocolHandler("/ws"));
        p.addLast("app", new EchoTextHandler());
    }

    private static final class TlsEventHandler
            extends io.netty.channel.ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof SslHandshakeCompletionEvent) {
                SslHandshakeCompletionEvent event =
                        (SslHandshakeCompletionEvent) evt;
                if (!event.isSuccess()) {
                    // Log the cause at the operational layer and close the Channel.
                    ctx.close();
                    return;
                }
                // TLS is established; HTTP/WS proceeds next.
            }
            ctx.fireUserEventTriggered(evt);
        }
    }

    private static final class EchoTextHandler
            extends SimpleChannelInboundHandler<TextWebSocketFrame> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    TextWebSocketFrame frame) {
            ctx.writeAndFlush(new TextWebSocketFrame("Echo: " + frame.text()));
        }
    }
}
```

This setup satisfies the requirements:

1. `SslHandler` receives TLS records directly from the socket side.
2. `HttpServerCodec` sees HTTP bytes **only after TLS decryption**.
3. `WebSocketServerProtocolHandler` handles the HTTP upgrade and transitions to the WebSocket frame stream.
4. `EchoTextHandler` processes frames asynchronously; each `Channel` has handlers that are not arbitrarily shared.
5. The TLS handshake timeout bounds how long an unauthenticated connection can hold resources.

This snippet illustrates the pipeline; `ServerBootstrap`, binding, thread management, and shutdown are omitted to keep focus on TLS.

## 6. TLS Handshake: Tracking via Events and Futures

`SslHandler` allows tracking handshake outcomes in two primary ways:

**Approach 1 — `SslHandshakeCompletionEvent`**

The event is propagated via `userEventTriggered(...)` to handlers downstream of `SslHandler`. The `TlsEventHandler` in the previous section handles failures while letting success events continue down the pipeline.

**Approach 2 — `SslHandler.handshakeFuture()`**

```java
SslHandler ssl = sslContext.newHandler(channel.alloc());
channel.pipeline().addFirst("tls", ssl);

ssl.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // Only start logic requiring authenticated TLS here.
    } else {
        // Inspect future.cause() through controlled logging.
        channel.close();
    }
});
```

Use **one unified place** to attach security state to the session and avoid having multiple listeners duplicate logging or resource closing.

### 6.1. An Active Channel Does Not Mean TLS Is Ready

A common mistake is treating `channelActive()` as a signal that TLS is complete. `channelActive()` only indicates that the transport connection is active. TLS may still be in progress:

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as Netty Server
    C->>S: TCP connect
    Note over C,S: Channel active
    C->>S: ClientHello
    S-->>C: ServerHello, Certificate, ...
    C->>S: Handshake messages
    Note over C,S: TLS handshake complete
    S-->>S: SslHandshakeCompletionEvent(SUCCESS)
    C->>S: HTTP GET /ws (Upgrade)
    S-->>C: HTTP 101 Switching Protocols
    C->>S: WebSocket frame (in TLS records)
```

TLS 1.3 and TLS 1.2 have different sets of handshake messages; the diagram above is intentionally high-level. For clients supporting early data (0-RTT), replay protection must be evaluated separately; never assume 0-RTT is safe for state-changing operations.

### 6.2. Do Not Block the EventLoop Waiting on a Future

**Do not do this:**

```java
// WRONG if inside a handler running on an EventLoop:
ssl.handshakeFuture().sync();
```

Calling `sync()`, `await()`, or `Thread.sleep()` inside an EventLoop callback can cause deadlocks or block all connections sharing that EventLoop. Use `addListener(...)` or the `SslHandshakeCompletionEvent` event. Netty drives I/O and many handshake steps non-blockingly; heavy off-thread CPU/I/O operations should run on an appropriate executor.

### 6.3. Handshake Timeout and Errors

`SslHandler.setHandshakeTimeoutMillis(...)` bounds the time allowed for the handshake. This timeout is **distinct from** the TCP connect timeout, HTTP idle timeout, and application authentication timeout. A connection can complete the TLS handshake and then never send an HTTP/WebSocket request; a separate idle policy is required.

Common errors include `SSLHandshakeException`, missing trusted CA, expired certificate, hostname mismatch, no shared protocol/cipher suite, or invalid client certificate. Log structured errors with timestamp, endpoint, and a normalized reason code, avoiding writing private keys, access tokens, full decrypted payloads, or stack traces directly into responses sent back to the client.

## 7. Client Example: Verifying Server Certificate and Hostname

Encryption offers no protection against an imposter server if the client skips certificate validation. A Netty client should verify the **certificate chain**, **CA trust**, and **hostname**.

### 7.1. Client Configuration with JDK TLS

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLParameters;

SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .build(); // Uses default JDK trust configuration.

String serverHost = "api.example.com";
int serverPort = 443;

// After the Channel is created, before sending HTTP requests:
SslHandler ssl = clientTlsContext.newHandler(
        channel.alloc(), serverHost, serverPort);

// Enable hostname verification using HTTPS rules.
SSLParameters sslParameters = ssl.engine().getSSLParameters();
sslParameters.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(sslParameters);

ssl.setHandshakeTimeoutMillis(10_000);

ChannelPipeline pipeline = channel.pipeline();
pipeline.addFirst("tls", ssl);
pipeline.addAfter("tls", "httpCodec", new HttpClientCodec());
pipeline.addAfter("httpCodec", "httpAggregator",
                  new HttpObjectAggregator(65_536));
// Followed by HTTP/WebSocket client handlers and application handlers.
```

*This snippet assumes the `channel` variable is already created and the pipeline does not already contain handlers with the same names.* WebSocket client handlers must be configured to send the HTTP Upgrade after TLS is ready.

**Two distinct elements:**

- `newHandler(alloc, host, port)` associates peer host/port information with the engine; depending on the implementation, this is used to emit SNI.
- `setEndpointIdentificationAlgorithm("HTTPS")` instructs JSSE to **verify the hostname** against the certificate's Subject Alternative Name during peer authentication. Passing only the hostname to `newHandler(...)` should not be assumed to guarantee hostname verification across all Netty configurations/versions.

If the client connects to an IP address while the certificate contains only a DNS name, hostname verification will fail. Connect and verify using the hostname matching the certificate; do not disable the check.

### 7.2. Custom Trust Store

In enterprise networks, servers may use certificates issued by an internal CA. Clients can configure a custom trust anchor:

```java
SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/internal-ca.pem"))
        .build();
```

This configures the trust chain to the specified CA; **it does not automatically merge** all system CAs with the private CA. Explicitly decide which endpoints trust public CAs, internal CAs, or both.

**Never use `InsecureTrustManagerFactory` or a trust manager that accepts all certificates in production.** Such configurations allow connections to be spoofed even though data remains encrypted.

## 8. Mutual TLS: Authenticating Both Sides

With mTLS, the server requires the client to present a certificate during the TLS handshake. This is transport-layer authentication, distinct from user authentication via session cookies/JWTs or business-level permission checks.

### 8.1. Server Requiring Client Certificates

```java
import io.netty.handler.ssl.ClientAuth;

SslContext serverTlsContext = SslContextBuilder
        .forServer(
            new File("/secure/tls/server-chain.pem"),
            new File("/secure/tls/server-key.pem"))
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

`ClientAuth.REQUIRE` requires the client to present a certificate accepted by the trust manager. Without a valid certificate, the handshake will not succeed. `ClientAuth.OPTIONAL` only requests a certificate if the client can supply one; it is inappropriate if business rules mandate a client certificate on every connection.

### 8.2. Client Presenting Its Own Certificate/Key

```java
SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/server-ca.pem"))
        .keyManager(
            new File("/secure/tls/client-chain.pem"),
            new File("/secure/tls/client-key.pem"))
        .build();
```

After mTLS succeeds, the server can retrieve peer information from the TLS session and map the certificate identity to an internal principal. However, **mTLS only verifies the certificate**; granting access to chat channels, data, or APIs still requires a separate authorization policy. When reading `getPeerPrincipal()` in configurations where client certificates are not mandatory, handle the case where the peer provides no identity.

## 9. TLS, SNI, and ALPN

### 9.1. SNI When Serving Multiple Domains

A single IP port can serve multiple hostnames, each using a different certificate. TLS ClientHello can carry **SNI (Server Name Indication)** so the server selects the right certificate before the handshake completes.

In Netty, `SniHandler` can sit in front of `SslHandler` and choose an `SslContext` by hostname. After receiving enough of ClientHello, it creates/inserts the corresponding `SslHandler` into the pipeline. This is a controlled exception to the rule that the TLS handler sits closest to the socket.

Security point: SNI is client-supplied information, not verified proof of identity. On the client, hostname verification must still be performed independently.

### 9.2. ALPN When Supporting HTTP/2 and HTTP/1.1

**ALPN (Application-Layer Protocol Negotiation)** lets client and server negotiate the application protocol during the TLS handshake, such as `h2` or `http/1.1`. When supporting both, the server can use `ApplicationProtocolNegotiationHandler` to install the appropriate pipeline after the handshake.

```text
SocketChannel
   │
   ▼
SslHandler ── ALPN ─────┬── "h2"      → HTTP/2 codec / stream handlers
                       └── "http/1.1" → HttpServerCodec / HTTP handlers
```

Do not unconditionally add `HttpServerCodec` if the ALPN result is HTTP/2: HTTP/2 uses different framing and handlers than HTTP/1.1. ALPN only selects the protocol name; the corresponding codec must still be configured properly.

## 10. ByteBuf, Backpressure, and TLS Performance

TLS encryption/decryption changes the size and number of `ByteBuf` instances in flight, but does not change Netty's resource ownership rules.

- **ByteBuf/reference counting:** application handlers must still `release()` according to ownership or use `SimpleChannelInboundHandler` to auto-release inbound frames. Do not attempt to decode or manually release TLS buffers owned by `SslHandler`.
- **Configuration reuse:** share `SslContext` across connection groups; create a new `SslHandler` per `Channel`. Reading private keys and building contexts repeatedly in `channelRead()` wastes substantial resources.
- **Do not block the EventLoop:** avoid synchronous handshake waits, fetching certificates over the network, external system queries, or synchronous audit writes inside TLS callbacks.
- **Backpressure:** ciphertext may need to wait for socket writes; monitor `Channel.isWritable()`, `channelWritabilityChanged()`, and pending message counts. `writeAndFlush()` does not guarantee the peer has received the bytes.
- **Batching:** multiple `write()` calls followed by `flush()` suit some workloads better, but buffers must be bounded to prevent excessive accumulation. Flush messages only after ensuring protocol ordering.
- **Key/certificate rotation:** when rotating certificates, build a new context and pass it to the initializer for **new connections**; do not assume existing TLS connections automatically switch keys/certificates just because files changed on disk.

If using `SslProvider.OPENSSL`, verify the native library and behavior for cipher, protocol, ALPN, and memory management support. Do not switch providers simply assuming every environment is faster or fully compatible.

## 11. Closing Connections in the Proper Order

For WSS, normal session closure spans three distinct layers:

```text
Application stops emitting new messages
      ↓
WebSocket Close frame ↔ Close frame
      ↓
TLS close_notify (attempts controlled TLS termination)
      ↓
TCP FIN / socket close
```

- **WebSocket Close frame** signals closing the WebSocket session along with an application-layer reason code.
- **TLS close_notify** is a TLS alert signaling clean termination of the TLS stream; it does not carry a WebSocket close code.
- **TCP FIN/RST** terminates or resets the transport; if TCP drops before close signals are received, you cannot conclude the WebSocket closing handshake succeeded.

`SslHandler` participates in TLS shutdown when the pipeline closes. For servers requiring graceful shutdown, wait for critical application messages to be processed, perform the upper-layer closing handshake (e.g., WebSocket Close), and then close the `Channel` with a fallback deadline. An abrupt `channel.close()` before completing the application layer can cause the peer to observe an abnormal closure.

Netty provides TLS shutdown timeout settings such as `setCloseNotifyFlushTimeoutMillis(...)` and `setCloseNotifyReadTimeoutMillis(...)`; distinguish these from `setHandshakeTimeoutMillis(...)`. Appropriate values depend on SLA, network quality, and close completion requirements. Do not design an infinite wait expecting a peer reply.

## 12. Common Configuration Errors and How to Analyze Them

| Symptom | Common Cause | How to Investigate |
|---|---|---|
| Server reports `NotSslRecordException` | Client sent plaintext HTTP to a TLS port, or plaintext handler is misplaced | Check `https/wss` scheme, port, and pipeline order |
| `SSLHandshakeException` related to `PKIX path building failed` | Client does not trust CA or intermediate certificate is missing | Inspect certificate chain and trust store |
| Hostname verification fails | DNS/hostname does not match certificate SAN | Compare URL, SNI, SAN, and hostname policy |
| Handshake times out | Peer unresponsive, network issue, overload, or handshake cannot progress | Check `setHandshakeTimeoutMillis`, EventLoop, and metrics |
| No shared protocol/cipher | Server/client incompatible TLS version or cipher suite | Compare policy and JVM/provider capabilities |
| mTLS fails | Client did not send certificate/key, or server CA does not trust it | Check `clientAuth`, client `keyManager`, server `trustManager` |
| HTTP parser receives garbled bytes | `SslHandler` placed after HTTP decoder | Move TLS handler before plaintext codecs |
| Requests run before TLS finishes | Business logic relies on `channelActive()` | Use handshake event/future as readiness milestone |
| Memory spikes when TLS is slow | Write queue buildup, many concurrent handshaking connections | Cap connections, manage writability and handshake timeout |
| `wss` fails after TLS OK | Incorrect HTTP Upgrade/WebSocket route | Diagnose TLS first, then HTTP upgrade |

An effective diagnostic technique is separating three milestones: **TCP connected → TLS handshake complete → application handshake complete**. When a WSS connection fails, identify which stage failed before modifying the pipeline or certificates.

## 13. Testing TLS and Pipeline Behavior Properly

### 13.1. Checking Pipeline Structure

With `EmbeddedChannel` or when constructing pipelines in tests, verify TLS precedes plaintext-decoding handlers. Conceptual check example:

```java
ChannelPipeline p = channel.pipeline();

int tlsIndex = p.names().indexOf("tls");
int httpIndex = p.names().indexOf("httpCodec");

assert tlsIndex >= 0;
assert httpIndex > tlsIndex;
assert p.get("tls") instanceof SslHandler;
```

This check only verifies structure. **A correctly ordered pipeline does not guarantee valid certificates or a successful TLS handshake.**

### 13.2. End-to-End Handshake Testing

Run real client/server over loopback, or connect two `EmbeddedChannel` instances by exchanging outbound/inbound ciphertext bytes in both directions. A single `EmbeddedChannel` does not create a TLS peer by itself to complete a handshake.

Minimum test suite:

1. **Happy path:** client trusts server CA, hostname matches SAN; TLS handshake succeeds before HTTP/WSS begins.
2. **Untrusted CA:** client rejects connection, does not process application data.
3. **Wrong hostname:** client rejects even when CA is valid.
4. **Expired/not-yet-valid certificate:** handshake fails according to validation policy.
5. **mTLS missing client certificate:** server with `ClientAuth.REQUIRE` rejects.
6. **Wrong pipeline order:** placing HTTP parser before `SslHandler` must be caught by configuration tests.
7. **Timeout:** peer connects TCP without sending TLS ClientHello; Channel is released after deadline.
8. **Normal and abnormal close:** distinguish WebSocket Close, TLS shutdown, and TCP disconnect.
9. **High traffic/backpressure:** write continuously while consumer is slow, verifying memory and writability do not grow unboundedly.
10. **Certificate rotation:** new connections use the updated context; open connections are handled per rollover policy.

With `EmbeddedChannel`, release outbound objects read out if they are `ReferenceCounted`; run pending/scheduled tasks as needed. In real TLS tests, inspect both handshake events and wire bytes; application payloads must never appear in plaintext inside captured ciphertext.

### 13.3. Metrics to Collect

A minimal TLS dashboard should record handshake **success/failure** counts, normalized failure reasons (trust, hostname, protocol, timeout), handshake duration, connections currently handshaking, connections reaching application-ready state, abnormal closes, and write queue depth. Avoid placing certificate private keys or plaintext `ByteBuf` contents in logs.

## 14. Practice Exercise

**Scenario:** a Netty notification system runs on `wss://notify.example.com/ws`. The server handles thousands of concurrent connections, uses a TLS certificate issued by an enterprise CA, needs mTLS enabled for an administrative client group, and must serve TLS 1.3/TLS 1.2 per policy.

Design requirements:

1. Identify which objects are shared across connections and which must be created per `Channel`; explain how they are wired into `ChannelInitializer`.
2. Draw the pipeline for the WSS server and explain why `SslHandler` must precede `HttpServerCodec` and `WebSocketServerProtocolHandler`.
3. Design a client that verifies both CA and hostname without using a trust-all manager.
4. Choose how to handle `SslHandshakeCompletionEvent` or `handshakeFuture()` and timeouts without blocking the EventLoop.
5. Propose a certificate selection scheme via SNI if the same port also serves `admin.example.com`.
6. Describe how to release `ByteBuf`, perform graceful close, and measure connections dropped before handshake completion.
7. Propose a test suite proving the client does not send HTTP Upgrade before TLS handshake, rejects server certificates with mismatched names, and always routes outbound traffic through TLS.

**Acceptance criteria:** accurately model inbound/outbound paths, use a reusable `SslContext` and per-Channel `SslHandler`, wait on TLS handshake non-blockingly, verify hostname and trust chain, distinguish TLS from HTTP/WebSocket, and enforce timeouts so resources are never held indefinitely.

## 15. Summary

- `SslContext` holds **shared policy and cryptographic material**; `SslHandler` is bound **per Channel** and drives `SSLEngine` asynchronously.
- In direct TLS, `SslHandler` sits at the **head of the byte-processing pipeline**: inbound decrypts before codecs; outbound encrypts after codecs.
- `channelActive()` does not mean TLS succeeded; use `SslHandshakeCompletionEvent` or `handshakeFuture()`.
- Clients must verify both **CA and hostname**. Servers can only authenticate client certificates when configured for mTLS.
- Manage timeouts, backpressure, `ByteBuf`, and the EventLoop so secured connections remain stable under load.
- WSS/HTTPS run *on top of* TLS: the TLS handshake, application protocol handshake, and transport closure are distinct, ordered phases.

### References

- [Netty 4.1 API — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html)
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 6066 — TLS Extensions (SNI)](https://www.rfc-editor.org/rfc/rfc6066.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
