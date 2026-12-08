# TLS Client, TLS Server, and the Handshake Flow

> **Chapter:** TLS and Transport Security · **Module:** `RUNTIME_NETWORK_ENGINE_NETTY`. This lesson situates TLS within asynchronous Netty client/server systems, tying into `Channel`, `EventLoop`, codecs, `ByteBuf`/reference counting, backpressure, and connection testing.


## 1. How Does TLS Protect a Netty Connection?

Netty is commonly used to build asynchronous TCP clients and servers. TCP guarantees an ordered byte stream, but **does not inherently encrypt data, authenticate the remote peer's identity, or prevent in-transit tampering**. Transport Layer Security (TLS) adds these properties to a TCP connection. In Netty, the central component is `SslHandler`: this handler executes the TLS handshake, decrypts incoming TLS records, and encrypts outgoing data, while the rest of the pipeline can process application messages as usual.

A properly functioning TLS connection must satisfy three distinct requirements:

1. **Peer authentication:** the client verifies the server certificate and checks the hostname; in mutual TLS (mTLS), the server also verifies the client certificate.
2. **Session key agreement:** both parties exchange information to derive secret keys for the connection without transmitting those keys directly over the network.
3. **Application data protection:** after the handshake, TLS records use symmetric encryption with integrity verification (typically AEAD) to defend against eavesdropping and tampering.

TLS **does not** replace user authorization, application-layer authentication, message content validation, or protecting data once decrypted by the application. A valid server certificate proves the peer holds the private key matching the verified name, not that every request from that peer should be permitted.

### Learning Objectives

After this lesson, learners can explain the roles of TLS client/server, describe the TLS 1.3 handshake in exact message order, configure `SslContext` and `SslHandler` on both sides in Netty, distinguish trust stores from key material, verify hostnames, recognize handshake errors, and design evidence-backed TLS tests.

## 2. TLS Client and TLS Server Roles

The two TLS roles are determined by **which side initiates the handshake and how each side is configured**, which does not necessarily match application-layer send/receive roles. In the traditional TCP model, the side connecting outbound is typically the TLS client and the side binding a port is typically the TLS server.

| Component | TLS Client | TLS Server |
| --- | --- | --- |
| Initiates exchange | Sends `ClientHello` | Receives `ClientHello`, returns `ServerHello` |
| Certificate typically presented | Not needed in one-way TLS | Server certificate and matching private key |
| What must be verified | Server certificate chain and hostname | Client certificate if mTLS is enabled |
| Trust data | CA/trust store used to verify server | CA/trust store used to verify client if mTLS is enabled |
| Common Netty API | `SslContextBuilder.forClient()` | `SslContextBuilder.forServer(cert, key)` |
| Engine mode | `SSLEngine` in client mode | `SSLEngine` in server mode |

Distinguish four commonly confused concepts:

- **Certificate:** contains the public key, identity (e.g., DNS in SAN), validity period, and issuer's signature.
- **Private key:** secret held solely by the certificate subject; the server needs the private key to prove certificate ownership and never sends it during the handshake.
- **Trust store / trust manager:** trust anchors and rules used to decide **whether to trust a certificate presented by a peer**. A trust store is not the same as one's own private key store.
- **Key material / key manager:** **the party's own** certificate and private key provided when that party must prove its identity.

In standard one-way TLS on the Internet, the client verifies the server; the server receives no client identity from TLS. In mTLS, both sides must hold appropriate certificates/private keys and a list of trusted CAs to verify the opposite side.

## 3. TLS 1.3 Handshake: From ClientHello to Session Keys

The example below assumes TCP is already established and the server uses certificate-based authentication (the common case). Content in curly braces is protected by handshake keys after the `ServerHello` step.

```mermaid
sequenceDiagram
    participant C as TLS client (Netty)
    participant S as TLS server (Netty)
    C->>S: ClientHello (versions, cipher suites, key_share, SNI, ALPN)
    S->>C: ServerHello (version, cipher suite, key_share)
    Note over C,S: Both sides compute handshake keys from key agreement
    S->>C: {EncryptedExtensions}
    S->>C: {Certificate}
    S->>C: {CertificateVerify}
    S->>C: {Finished}
    Note over C: Verify certificate chain, hostname, signature, and Finished
    C->>S: {Finished}
    Note over C,S: Both sides hold keys protecting application data
    C->>S: Application Data (TLS records)
    S->>C: Application Data (TLS records)
    Note over C,S: On normal connection close: close_notify
```

**Phase-by-phase breakdown:**

1. **`ClientHello`:** the client proposes TLS versions, a list of cipher suites, key agreement parameters (`key_share`), and optionally `server_name` (SNI) to select the right virtual host and `application_layer_protocol_negotiation` (ALPN) to negotiate protocols like HTTP/2.
2. **`ServerHello`:** the server selects compatible parameters and sends its key agreement contribution. With ephemeral key exchange like (EC)DHE, both sides derive a shared secret; the secret itself never crosses the wire.
3. **`EncryptedExtensions` and certificate:** the server supplies negotiated extensions, its certificate chain, and `CertificateVerify` to prove possession of the private key. The server finishes its turn with `Finished`, confirming handshake transcript integrity.
4. **Client verification:** the client validates the trust path to a CA, validity period and usage constraints, the **connecting DNS/IP name** in Subject Alternative Name (SAN), signatures, and `Finished`. The connection must fail if mandatory verification fails.
5. **Client sends `Finished`:** proves both sides agree on the transcript and corresponding secrets. Application data is then exchanged via protected TLS records; TLS 1.3 also supports in-session key updates.

The diagram above represents the typical **TLS 1.3 full handshake** path. TLS 1.2 handshakes have different messages and key-switching mechanics (such as `ServerKeyExchange` and `ChangeCipherSpec` in certain cipher suites), so do not apply the TLS 1.3 diagram verbatim to TLS 1.2. Resumed sessions (session resumption) also take a shortened path. TLS 1.3 offers 0-RTT in some configurations, but 0-RTT data carries replay risk; do not assume 0-RTT requests are safe for state-changing operations.

### When Can the Application Send Data?

**TCP `connect()` success does not mean the TLS handshake succeeded.** In Netty, a `Channel` can be `active` while TLS is still negotiating. For data that must wait until peer authentication completes, attach a listener to `SslHandler.handshakeFuture()` and trigger business flows only when the future succeeds. `SslHandler` manages asynchronous network operations for the handshake automatically; never block the `EventLoop` with synchronous waits inside handlers.

## 4. Where Does TLS Sit in the Netty Pipeline?

```text
TCP socket / NioSocketChannel
      | inbound: ciphertext
      v
SslHandler             <- TLS handshake, record framing, decrypt/encrypt
      | inbound: plaintext
      v
LineBasedFrameDecoder  <- splits messages by newline (example only)
      v
StringDecoder          <- bytes -> String
      v
BusinessHandler        <- processes application data

Outbound flows in the reverse direction:
BusinessHandler -> StringEncoder -> SslHandler -> TCP socket
```

`SslHandler` is normally placed at the **head of the pipeline** so downstream handlers only see plaintext processed by TLS. Inbound data flows from the socket to the application handler in pipeline insertion order; outbound data flows in reverse. Placing `SslHandler` after a decoder expecting plaintext causes that decoder to interpret encrypted TLS bytes as application data and trigger protocol errors.

**TLS record boundaries differ from application message boundaries.** A single record may carry part of a message or multiple upper-layer messages; Netty still needs framing decoders (line-based, length-field, or HTTP) after decryption, and you must not equate `channelRead` count with request count.

Each connection (`Channel`) must have its **own** `SslHandler`/`SSLEngine`. Conversely, `SslContext` holds TLS configuration and can be reused across many connections. Netty can run via the JDK TLS provider or OpenSSL/tcnative if configured and supported by the environment; cipher suites, TLS 1.3, ALPN, and certificate behavior must be tested against the actual provider.

**STARTTLS cases** start in plaintext and actively upgrade to TLS; they require a strict state machine and transition point to avoid leaking data. This lesson uses TLS immediately after TCP connect, placing `SslHandler` from the start of the connection.

## 5. Runnable Example: Netty TLS Echo Server/Client

The example uses Netty 4.1.x and a JDK supporting TLS 1.3 (such as JDK 17). Both programs exchange **a single line of text** over TCP with TLS. They do not implement HTTP; `LineBasedFrameDecoder` and `StringDecoder` merely illustrate that the application handler receives plaintext after decryption.

### 5.1. Preparing Test Certificates

Create a `certs` directory. Use OpenSSL to create a local CA and issue a certificate for `localhost`. In `certs/server.ext`, write:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
```

Then run sequentially (each command is written on **one line** for portability across shells):

```shell
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 7 -keyout certs/ca.key -out certs/ca.pem -subj "/CN=Netty Local Demo CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl req -newkey rsa:3072 -nodes -keyout certs/server.key -out certs/server.csr -subj "/CN=localhost"
openssl x509 -req -in certs/server.csr -CA certs/ca.pem -CAkey certs/ca.key -CAcreateserial -days 7 -sha256 -out certs/server.pem -extfile certs/server.ext
```

Key outputs include `server.pem` (CA-signed certificate), `server.key` (server private key), and `ca.pem` (CA trusted by the client). `ca.key` is the **CA's private key**; it must be kept private and never distributed to clients or packaged in products. Unencrypted keys in this example are suitable only for learning environments; real systems must protect keys with proper secrets management, expiration tracking, and certificate rotation procedures.

You can verify the certificate before coding:

```shell
openssl verify -CAfile certs/ca.pem certs/server.pem
openssl x509 -in certs/server.pem -noout -text
```

In the certificate output, check that `Subject Alternative Name` contains `DNS:localhost`. A `CN=localhost` value **does not replace** SAN in modern hostname verification.

### 5.2. TLS Server with `SslContextBuilder.forServer()`

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;

public final class TlsLineServer {
    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder
                .forServer(new File("certs/server.pem"), new File("certs/server.key"))
                .sslProvider(SslProvider.JDK)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();

        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            SslHandler tls = sslContext.newHandler(ch.alloc());
                            tls.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", tls);

                            tls.handshakeFuture().addListener(f -> {
                                if (f.isSuccess()) {
                                    System.out.println("Server TLS ready: "
                                            + tls.engine().getSession().getProtocol()
                                            + ", " + tls.engine().getSession().getCipherSuite());
                                } else {
                                    System.err.println("Server handshake failed: " + f.cause());
                                    ch.close();
                                }
                            });

                            ch.pipeline().addLast("frame", new LineBasedFrameDecoder(8192));
                            ch.pipeline().addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("ACK: " + line + "\n");
                                }

                                @Override
                                public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                        }
                    });

            Channel server = bootstrap.bind(8443).sync().channel();
            System.out.println("TLS server listening on :8443");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Note: the server supplies its **certificate and private key**, without a `trustManager(...)` because the example does not yet require client certificates. The server creates a new `SslHandler` inside `initChannel()` per connection, sets a handshake timeout, and logs TLS readiness only after `handshakeFuture()` completes.

### 5.3. TLS Client: Verifying CA **and** Hostname

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.SSLParameters;

public final class TlsLineClient {
    private static final String HOST = "localhost";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder.forClient()
                .sslProvider(SslProvider.JDK)
                .trustManager(new File("certs/ca.pem"))
                .protocols("TLSv1.3", "TLSv1.2")
                .build();

        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                    .group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // peerHost serves SNI and peer name verification.
                            SslHandler tls = sslContext.newHandler(ch.alloc(), HOST, PORT);
                            // With JDK SSLEngine, explicitly enable endpoint identification.
                            SSLParameters params = tls.engine().getSSLParameters();
                            params.setEndpointIdentificationAlgorithm("HTTPS");
                            tls.engine().setSSLParameters(params);
                            tls.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", tls);

                            tls.handshakeFuture().addListener(f -> {
                                if (f.isSuccess()) {
                                    System.out.println("Client TLS ready: "
                                            + tls.engine().getSession().getProtocol()
                                            + ", " + tls.engine().getSession().getCipherSuite());
                                    ch.writeAndFlush("hello TLS\n");
                                } else {
                                    System.err.println("Client handshake failed: " + f.cause());
                                    ch.close();
                                }
                            });

                            ch.pipeline().addLast("frame", new LineBasedFrameDecoder(8192));
                            ch.pipeline().addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(ChannelHandlerContext ctx, String line) {
                                    System.out.println("Response: " + line);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                        }
                    });

            Channel channel = bootstrap.connect(HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

The client uses `ca.pem` to verify the certificate chain. **Hostname verification** is explicitly enabled via `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` on the **JDK SSLEngine**; calling `getSSLParameters()` and mutating the object without calling `setSSLParameters(...)` will not apply the configuration. A successful connection is expected to print the TLS version, cipher suite, and `Response: ACK: hello TLS`.

For applications calling public services, generally use the organizationally managed environment/JDK trust store instead of a demo CA. If using a private CA, distribute the trust anchor properly and enforce certificate rotation policies. Never use `InsecureTrustManagerFactory`, a trust-all callback, or skip hostname verification to "fix" certificate errors in real deployments.

### 5.4. Reading the Execution Flow

1. The TCP client calls `connect`; the `Channel` is initialized and adds `SslHandler` before application codecs.
2. Both `SslHandler` instances execute the handshake asynchronously; the server sends its certificate; the client verifies the CA and `localhost` SAN.
3. The client's `handshakeFuture()` listener sends `hello TLS\n` only after TLS completes.
4. The server `SslHandler` decrypts the record; `LineBasedFrameDecoder` splits the line; `StringDecoder` produces the string `hello TLS`.
5. The server writes `ACK: hello TLS\n`; `StringEncoder` produces bytes; `SslHandler` encrypts them into records before sending.
6. The client reads the result and closes the `Channel`; normal TLS closure exchanges `close_notify` alerts when appropriate.

The code calls `.sync()` inside **`main`**, outside the `EventLoop`, to await bind/connect/close for the demo application. Inside callbacks such as `channelRead0`, `initChannel`, or `handshakeFuture` listeners, never call `.sync()`/`.await()` on the channel's own future or perform blocking disk I/O, as that can stall the `EventLoop`.

## 6. Server Authentication, mTLS, and Authorization

### 6.1. What Must Server Certificate Verification Check?

| Item | Verification Example | If Missing or Wrong |
| --- | --- | --- |
| Trust chain | Certificate signed by a trusted CA with valid path | Could trust an imposter server |
| Validity period | `notBefore`, `notAfter` | Accepts not-yet-valid or expired certificates |
| Hostname | SAN contains the DNS/IP of the intended peer | Valid CA-signed certificate issued for a different host |
| Key purpose | EKU/KeyUsage appropriate for server authentication | Certificate used outside intended purpose |
| Algorithms/policy | TLS version and algorithms allowed by organization | Weak algorithms or incompatible configuration |
| Revocation (if required) | OCSP/CRL or infrastructure mechanism | Revoked certificate status may go undetected |

Revocation checking depends on the provider, trust manager, and environment configuration; never assume every JDK/Netty client enables certificate revocation checks automatically. When a system has specific revocation requirements, verify the policy and test revoked-certificate scenarios explicitly.

SNI is also frequently confused with hostname verification: **SNI is information sent by the client so the server picks a certificate** for the requested domain; **hostname verification is a client-side check** ensuring the received certificate matches the expected name. Sending SNI does not automatically make the client verify the hostname.

### 6.2. When Is Mutual TLS Needed?

With mTLS, the server requires the client to present a certificate and verifies the client's signature and chain. This model suits service-to-service links, internal agents, or connections from provisioned devices. Example configuration change (assuming separate `client.pem` and `client.key` issued for client authentication):

```java
// Server: verifies client certificates using the specified CA.
SslContext serverTls = SslContextBuilder.forServer(serverCert, serverPrivateKey)
        .trustManager(trustedClientCa)
        .clientAuth(io.netty.handler.ssl.ClientAuth.REQUIRE)
        .build();

// Client: in addition to verifying the server, presents its own TLS identity.
SslContext clientTls = SslContextBuilder.forClient()
        .trustManager(trustedServerCa)
        .keyManager(clientCert, clientPrivateKey)
        .build();
```

In the snippet, `serverCert`, `serverPrivateKey`, `trustedClientCa`, `trustedServerCa`, `clientCert`, and `clientPrivateKey` are `File` objects supplied by the application's certificate management system. The client **must still enable server hostname verification** as in section 5.3; `trustManager(...)` alone does not replace that step.

In TLS 1.3, the server sends `CertificateRequest` when client certificate authentication is required; the client responds with its certificate and proof of private key possession. If the client lacks an appropriate certificate or the server does not trust it, the handshake is rejected. After mTLS succeeds, the application must still **map the certificate identity to a principal/role/permissions** per policy; mTLS does not automatically authorize read, write, or admin actions.

## 7. Observing and Testing the Handshake

In the demo environment, after starting the server, you can connect from the Java client above or use OpenSSL to inspect the peer:

```shell
openssl s_client -connect localhost:8443 -servername localhost -CAfile certs/ca.pem -verify_hostname localhost -tls1_3
```

Expected outcome: certificate verification succeeds and a valid TLS version/cipher suite is negotiated. Type `hello` and press Enter to observe the `ACK: hello` response. If the environment does not support TLS 1.3, configure TLS 1.2 on both ends and omit `-tls1_3` or pass `-tls1_2`; do not force clients to use a version unsupported by the JDK/provider.

Test cases that distinguish TCP failures from TLS failures:

| Test Case | How to Reproduce | Expected Observation |
| --- | --- | --- |
| Success | Correct CA, SAN matches `localhost` | Handshake future succeeds; receives `ACK` |
| Untrusted CA | Client uses a different CA | Certificate/trust path error, no application data sent |
| Wrong hostname | Connect using a hostname absent from certificate SAN | Hostname verification fails |
| Incompatible TLS/cipher | Both sides share no compatible version/cipher | Handshake fails with specific cause |
| Client sends plaintext | Send raw TCP text directly to TLS port | TLS decoder reports invalid data / closes connection |
| Timeout | Peer does not respond to handshake | `handshakeFuture` fails after configured timeout |
| Missing client certificate | Server sets `ClientAuth.REQUIRE` but client has no cert | mTLS handshake is rejected |

In application logs, record **handshake outcome, TLS version, cipher suite, error category, peer address, and duration** at an appropriate detail level. Avoid logging private keys, secret material, session tickets, or sensitive user payloads. For HTTP/2 or multi-protocol ports, also log the negotiated ALPN; ALPN only selects the protocol, and the Netty application must assemble the matching pipeline itself.

Handshake status can be handled via `SslHandler.handshakeFuture()` as in the example, or via `SslHandshakeCompletionEvent` inside `userEventTriggered(...)` of a downstream handler. If using events, distinguish `event.isSuccess()` from failure events and avoid triggering business logic twice when both a listener and an event observer exist.

## 8. Common Configuration Pitfalls

| Symptom | Common Cause | Correct Remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unknown_ca` | Missing trusted CA, incomplete chain, or wrong issuer | Check server chain and client trust store |
| `No subject alternative DNS name matching ...` | Connecting name differs from SAN | Reissue certificate with proper SAN and enable endpoint identification |
| `no shared cipher`, `protocol_version` | No common protocol/algorithm set | Check JDK, provider, and TLS policy on both sides |
| `NotSslRecordException` | Client sent plaintext/HTTP to TLS port or wrong pipeline order | Separate ports/protocols properly; place `SslHandler` before codecs |
| `handshake timed out` | Slow/hung peer, network block, or TLS deadlock | Check connectivity, EventLoop, timeout, and handshake trace |
| `bad_certificate`, `certificate_required` | Invalid/missing client certificate when mTLS is enabled | Check client key material, trust CA, EKU, and client auth setting |
| TCP `active` but no application response | Data sent too early, incomplete framing decoder, or handler bug | Check `handshakeFuture`, framing, and inbound/outbound flow |

Never resolve validation failures by disabling certificate checks or skipping hostname verification. Doing so directly removes the guarantees TLS is meant to provide.

### Operational Notes

- **Handshakes cost CPU and resources:** many short-lived connections or abnormal handshake rates can create pressure; apply timeouts, connection limits, and monitor handshake failures and `EventLoop` load.
- **Do not block `EventLoop`:** policy verification involving external I/O, authorization lookups, or heavy work must run asynchronously/on an appropriate executor, responding once results return.
- **Do not share `SslHandler` across channels:** keep `SslContext` reusable, create `SSLEngine`/`SslHandler` per connection, and manage shutdown and resource cleanup according to lifecycle.
- **Track versions and providers:** different JDK/OpenSSL environments support different TLS versions, ALPN, and cipher suites; benchmark and test on the actual target runtime.
- **Manage certificates and secrets:** rotate before expiration, keep private keys secure, and keep server chains synchronized with client CA/trust stores. Enable mTLS only once client identity issuance and revocation workflows are established.
- **Close sessions cleanly:** TLS uses `close_notify` to signal protocol-level end of data; distinguish clean closure from TCP reset or abrupt drops during incident analysis. Never infer that the final application payload was processed solely from a TCP/TLS close event.
- **Backpressure is still required:** TLS protects payloads; it does not solve large outbound queues, slow consumers, frame size limits, or application congestion control.

## 9. Practical Extensions: Long-Lived Connections, Timeouts, and ALPN

**One handshake can protect many messages.** Once TLS is authenticated, a Channel can continue sending `request-1`, `request-2`, ... over the same session rather than handshaking per message. `SslHandler` handles TLS records, while application codecs must handle message boundaries even when TCP splits or coalesces bytes. TLS itself does not provide request IDs or multiplexing; HTTP/2 or the application protocol handles that.

**Distinguish deadlines:** `ChannelOption.CONNECT_TIMEOUT_MILLIS` bounds TCP connect; `SslHandler.setHandshakeTimeoutMillis(...)` bounds the handshake; request/response deadlines bound business operations; read idle, write timeouts, and shutdown timeouts need separate policies. Adding only a handshake timeout does not guarantee requests will not hang. With callbacks like `CompletableFuture`, avoid invoking blocking work directly from callbacks running on the EventLoop; use an appropriate executor for heavy tasks.

**TLS protects many application protocols.** With HTTPS, an HTTP codec sits behind `SslHandler`; WSS requires HTTP Upgrade before the WebSocket frame codec; HTTP/2 requires a pipeline handling HTTP/2 frames/streams. When multiple protocols share one port, client and server can use **ALPN** to choose `h2` or `http/1.1` during TLS:

```java
// Server configuration snippet, with serverCert/serverKey as valid Files.
ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1);

SslContext context = SslContextBuilder.forServer(serverCert, serverKey)
        .applicationProtocolConfig(alpn)
        .build();
// After SslHandler, use ApplicationProtocolNegotiationHandler
// to install Http2FrameCodec or HttpServerCodec according to the selected protocol.
```

The snippet above is a **configuration illustration**, not a complete HTTP server; import the classes from `io.netty.handler.ssl`, verify ALPN provider support, and install appropriate HTTP handlers. ALPN does not replace certificate verification, user identity, or authorization. The echo client/server in section 5 does not need ALPN because both sides already agree on a single line-based protocol.

With mTLS and reverse proxies, trust forwarded client certificate identities only when transmitted over a secured channel from an authenticated proxy with strictly filtered identity headers. `ClientAuth.OPTIONAL` **does not** guarantee every peer presented a certificate; endpoints requiring mTLS must enforce mandatory policies with explicit verification and authorization.

## 10. Reinforcement Exercises

1. **Redraw the handshake:** minimally describe `ClientHello`, `ServerHello`, server certificate verification, both `Finished` messages, and when application data may be sent in TLS 1.3. Explain why `connectFuture` alone is insufficient to confirm the secure channel is ready.
2. **Test hostname verification:** change `HOST` on the client to a name absent from the SAN while still connecting to the same IP (e.g., via DNS/hosts adjustment in a test environment). Observe and explain the error when `endpointIdentificationAlgorithm("HTTPS")` is enabled.
3. **Enable mTLS:** issue a client certificate with EKU `clientAuth`, configure the server with `ClientAuth.REQUIRE`, and test both with and without a client certificate. Document how certificate identity maps to application permissions.
4. **Measure:** record handshake duration, TLS version, and cipher suite across many concurrent connections. Verify whether the application remains responsive during high handshake concurrency and large message bursts.

**End-of-lesson checkpoint:** a Netty connection is considered ready for secure business traffic when `SslHandler` reports handshake success **and** required trust/identity policies have been enforced. The pipeline must encrypt at the proper position; the TLS client must verify the server's name, while the server authenticates client identity only when mTLS is enabled and properly configured.
