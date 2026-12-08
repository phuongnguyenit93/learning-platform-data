# mTLS and Mutual Identity Verification

## 1. Why Is One-Way HTTPS Insufficient for Every System?

In standard TLS, **the client authenticates the server**: the client checks the certificate, trust chain, validity period, hostname, and TLS policy before sending sensitive data. The server usually does not need the client to present an X.509 certificate; user identity can be verified afterward via tokens, sessions, or application-layer credentials.

In **mutual TLS (mTLS)**, the handshake additionally requires **the server to authenticate the client's certificate**. Both sides prove possession of the private key matching their respective certificates; each side validates the peer's certificate against its trust boundary and policy.

~~~text
               STANDARD TLS CONNECTION
 Client                                          Server
   |---- TLS hello / key agreement -------------->|
   |<--- server certificate + proof ---------------|
   |     checks CA, SAN/hostname, validity        |
   |===== encrypted channel with verified server ==|
   |---- application-layer token/session --------->|

                    mTLS CONNECTION
 Client                                          Server
   |---- TLS hello / key agreement -------------->|
   |<--- server certificate + proof ---------------|
   |     client authenticates exact SERVER        |
   |<--- client certificate request --------------|
   |---- client certificate + proof ------------->|
   |     server authenticates exact CLIENT        |
   |===== TLS channel protecting two identities ===|
   |---- application request after authorize ---->|
~~~

This diagram illustrates logical goals rather than the exact message ordering of TLS 1.2 vs. TLS 1.3. In TLS 1.3, handshake messages are structured differently from TLS 1.2 and most handshake data after `ServerHello` is encrypted.

This lesson belongs to the **TLS and Transport Security** chapter in the **RUNTIME_NETWORK_ENGINE_NETTY** module. Its scope covers asynchronous network client/server implementations in Netty: configuring `SslContext`/`SslHandler`, X.509 certificates, handling handshakes with Futures on the `EventLoop`, integrating with `ChannelPipeline`, and controlling `ByteBuf`, timeouts, backpressure, and failure cases.

**Goal after this lesson:** configure real mTLS in Netty 4.x, separate certificate trust from business permissions, send no data before handshake/authorization completes, and verify that both server and client authenticate the exact intended peer.

## 2. What Does mTLS Actually Guarantee?

| Property | Provided by Properly Configured mTLS | Not Automatically Provided by mTLS |
| --- | --- | --- |
| Wire encryption | Protects confidentiality of data in transit | Encrypting data at rest in databases or logs |
| Data integrity | TLS detects tampering on the wire | Validating malicious payloads from an authorized peer |
| Server authentication | Client verifies server certificate and hostname | Ensuring server APIs have no logic vulnerabilities |
| Client authentication | Server verifies peer owns a valid client private key | Determining all permissions granted to that client |
| Per-session channel | Session keys and handshake properties per TLS session | End-user identity sitting behind a proxy |
| Network identity | Authenticates a certificate-provisioned workload/device | Blocking threats if a host holding keys is compromised |

mTLS typically suits service-to-service links, administrative agents, internal workers, certificate-provisioned IoT devices, and APIs needing cryptographic proof of client identity.

**Most importantly:** **authentication does not equal authorization.** A valid signature from a trusted CA only answers "the peer holds a key for a trusted certificate." The application must still decide whether that peer is allowed to call `/admin`, read a given tenant's data, or execute a command.

An mTLS-authenticated client can still send malformed payloads, spam requests, attempt privilege escalation, or hold a compromised certificate. Quotas, permission mapping, auditing, and lifecycle controls remain necessary.

## 3. Parties and Cryptographic Material

In an mTLS deployment, four categories of material typically exist:

| Material | Who Holds It? | Purpose |
| --- | --- | --- |
| Server certificate chain | Server presents to client | Asserts server public key and identity |
| Server private key | Server only, kept secret | Proves possession of server certificate |
| Client certificate chain | Client presents to server | Asserts client public key and identity |
| Client private key | Client only, kept secret | Proves possession of client certificate |
| Trust anchors / CA certificates | Held by verifying party | Validates the peer's certificate chain |

For a Netty server:

- `keyManager(serverCert, serverPrivateKey)` supplies **server identity**.
- `trustManager(clientCa)` defines the set of **trusted client certificates**.
- `clientAuth(ClientAuth.REQUIRE)` instructs the server to demand a client certificate during the handshake.

For a Netty client:

- `keyManager(clientCert, clientPrivateKey)` supplies **client identity**.
- `trustManager(serverCa)` defines trusted server certificates.
- **Hostname verification** confirms the server certificate matches the expected endpoint name. Configuring `trustManager` alone is insufficient.

### Must the Two CAs Be Different?

Not necessarily. An organization can share a single trust hierarchy or separate two trust domains. However, **separating server and client issuance policies** often helps reduce blast radius and simplify EKU, SAN, rotation, and revocation management.

If one CA issues certificates for both clients and servers, you must still verify **Extended Key Usage (EKU)**, identity, and authorization; never let every certificate signed by that CA act as any peer type arbitrarily.

## 4. X.509: Chains, SANs, EKUs, and Validity

An X.509 certificate holds many fields, with several being especially critical for mTLS:

| Attribute | What to Check |
| --- | --- |
| Subject | Legacy identity metadata; never substitute CN for SAN arbitrarily |
| Subject Alternative Name (SAN) | DNS/IP/URI identities per policy |
| Issuer | Issuing CA; must form a valid chain to a trust anchor |
| Validity | `notBefore` and `notAfter`; reject not-yet-valid or expired certs |
| Basic Constraints | Whether a CA certificate is permitted to sign other certificates |
| Key Usage / Extended Key Usage | Intended key purpose: `serverAuth`/`clientAuth` when policy requires |
| Signature / key algorithm | Algorithms and cryptographic strength meeting policy |
| Serial number / revocation metadata | Supports auditing, revocation, and investigations |

### Server Name: SAN Matters More Than CN

If the client connects to `api.service.example`, the server certificate must carry a matching identity such as DNS SAN `api.service.example`. When connecting by IP, validation policy must check the matching IP-type SAN. Never use "trust all" or disable hostname verification just to work around a certificate with the wrong SAN.

Example identities:

~~~text
Server certificate:
  DNS SAN: api.service.example
  EKU: serverAuth
  Issuer: Server-Intermediate-CA

Client certificate:
  URI SAN: spiffe://corp.example/ns/payments/sa/order-client
  EKU: clientAuth
  Issuer: Client-Intermediate-CA
~~~

The SPIFFE-style URI here merely illustrates a **workload identifier**; real usage requires consistent issuers, trust domains, workload provisioning, and authorization policies. Never assume an arbitrary URI in a certificate is trustworthy without validating chain and policy.

### A Trust Anchor Is Not a User Allowlist

If a server trusts the entire `Client-CA`, thousands of valid client certificates may exist. Passing TLS chain validation alone does not mean every client may call every endpoint.

A system must map the verified identity, for example:

~~~text
Trusted certificate chain
         +
Required clientAuth EKU
         +
URI SAN = spiffe://corp.example/ns/payments/sa/order-client
         |
         v
Application principal: "orders-client"
         |
         v
Allowed operation: publish-order-status
~~~

Do not grant permissions by substring matching `Subject DN` or checking `CN.contains("admin")`. Parse the exact SAN type, canonicalize the identity, and verify the full authorized identity.

## 5. mTLS Handshake: Verification Order and the READY Milestone

A TLS connection passes through distinct stages:

~~~text
TCP CONNECTING
    |
    v
TCP ACTIVE
    |
    v
TLS HANDSHAKING
    |
    +-- Server validates client certificate
    |
    +-- Client validates server chain + endpoint identity
    |
    v
TLS AUTHENTICATED
    |
    v
APP AUTHORIZATION (principal/permissions)
    |
    v
APPLICATION READY
    |
    +-- Data frames / business requests
    |
    v
DRAINING / CLOSING
~~~

**`Channel.isActive() == true` does not mean mTLS succeeded.** It only shows the TCP Channel is active. To know when the TLS handshake finished, use `SslHandler.handshakeFuture()` or handle `SslHandshakeCompletionEvent`.

On the **server**, TLS handshake success normally means the peer certificate passed chain validation and `ClientAuth.REQUIRE`. However, **app authorization** by principal/SAN/allowlist must execute before accepting sensitive messages.

On the **client**, TLS handshake success is meaningful only once the TLS engine is configured with **hostname verification** and proper trust policy. Disabling hostname checks lets the client handshake with another certificate issued by the same trusted CA.

### ConnectFuture Differs from HandshakeFuture

| Future / Event | Meaning | Safe to Send Sensitive Data? |
| --- | --- | --- |
| `Bootstrap.connect()` Future | TCP connection established | Not yet |
| `SslHandler.handshakeFuture()` | TLS handshake succeeded/failed | Only when peer validation and needed authorization pass |
| Application authorization result | Identity permitted per policy | Usually the final condition before READY |
| `ChannelFuture` of a write | Bytes processed by pipeline at write level | Does not prove the peer processed business logic |

Never call `sync()`/`get()`/`join()` on an I/O `EventLoop` to await these Futures. Use asynchronous listeners and state machines.

## 6. Setting Up Certificates and Trust Policy for the Lab

Assume an internal PKI issued these files:

~~~text
server-ca.pem       Root/intermediate CA used to trust the server
server-chain.pem    Server leaf + intermediate chain in proper order
server-key.pem      Server private key (secret)

client-ca.pem       CA trusted by the server to authenticate clients
client-chain.pem    Client leaf + intermediate chain in proper order
client-key.pem      Client private key (secret)
~~~

The server carries DNS SAN `api.service.example` and EKU `serverAuth`. The client carries URI SAN `spiffe://corp.example/ns/payments/sa/order-client` and EKU `clientAuth`. CA chains, SANs, and key usages must be checked against organizational policy.

**Never place real private keys in Git**, Markdown, logs, unprotected CI artifacts, public Docker images, or client-side JavaScript. The PEMs in these examples represent paths to secrets managed by deployment infrastructure; never generate production keys/certs in uncontrolled ways.

### Independent Verification with OpenSSL

The following commands illustrate offline checks for PKI-issued certificates; run in an authorized environment and check your OpenSSL version:

~~~bash
# Inspect validity, SANs, issuer, and EKU (never print private keys).
openssl x509 -in server-chain.pem -noout -text
openssl x509 -in client-chain.pem -noout -text

# Verify server chain + EKU + hostname.
openssl verify -purpose sslserver -verify_hostname api.service.example \
  -CAfile server-ca.pem server-chain.pem

# Verify client chain + EKU; SAN authorization is a separate step.
openssl verify -purpose sslclient \
  -CAfile client-ca.pem client-chain.pem
~~~

If chains contain intermediates, `verify` may require `-untrusted intermediates.pem` and an appropriate `CAfile`. Command success **does not prove** the application principal is authorized, nor does it replace full TLS handshake testing in Netty.

### Minimal Trust Plan

- The client trusts only server CAs/certificates within permitted trust boundaries.
- The server trusts only client CAs/certificates within permitted trust boundaries.
- Never use `InsecureTrustManagerFactory.INSTANCE` or trust-all hostname verifiers.
- Isolate private key read permissions via secret managers and access controls.
- Maintain a rotation plan, expiration alerts, and an environment-appropriate revocation strategy.

## 7. Netty Server: Requiring Client Certificates via `ClientAuth.REQUIRE`

In Netty 4.x, `SslContextBuilder.forServer(...)` creates a server TLS configuration. For mTLS, provide **server identity**, **trusted client CA**, and **mandatory client certificates**.

~~~java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

public final class MtlsContexts {

    private MtlsContexts() {}

    public static SslContext serverContext() throws Exception {
        return SslContextBuilder.forServer(
                new File("server-chain.pem"),
                new File("server-key.pem"))
            .sslProvider(SslProvider.JDK)
            .trustManager(new File("client-ca.pem"))
            .clientAuth(ClientAuth.REQUIRE)
            .protocols("TLSv1.3")
            .build();
    }

    public static SslContext clientContext() throws Exception {
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File("server-ca.pem"))
            .keyManager(
                new File("client-chain.pem"),
                new File("client-key.pem"))
            .protocols("TLSv1.3")
            .build();
    }
}
~~~

This example targets **TLS 1.3 on a supporting JDK (such as Java 11+)**; verify cipher suites, providers, certificate algorithms, and compatibility with your specific runtime. In environments needing TLS 1.2, govern protocol policy explicitly—never enable obsolete TLS versions just to "make the handshake work."

### Meaning of Each Server Setting

- `forServer(serverChain, serverKey)`: server presents its certificate and proves possession of the private key.
- `sslProvider(SslProvider.JDK)`: picks the JDK TLS provider so examples use consistent `SSLParameters` setup; Netty also supports the OpenSSL provider depending on deployment.
- `trustManager(clientCa)`: server accepts only client chains matching trusted anchors/policy.
- `clientAuth(ClientAuth.REQUIRE)`: mandates a client certificate during the TLS handshake.
- `protocols("TLSv1.3")`: chooses the protocol for the lab.

**Calling only `keyManager()`/`forServer()` without `ClientAuth.REQUIRE` yields server-authenticated TLS**, not full mTLS.

### Differences Between `NONE`, `OPTIONAL`, and `REQUIRE`

| `ClientAuth` Mode | Server Requires Client Cert? | Suitable for Mandatory mTLS Endpoints? |
| --- | --- | --- |
| `ClientAuth.NONE` | Does not require | No |
| `ClientAuth.OPTIONAL` | May request, peer may omit cert | No if every request must authenticate the client |
| `ClientAuth.REQUIRE` | Forces peer to present a valid client certificate | Yes |

If policy applies mTLS only to certain endpoints, do not assume a TLS connection handshaken with `OPTIONAL` can casually switch to `REQUIRE` per message. Design separate listeners/ports/routes or negotiation up front before accepting protected data; TLS 1.3 post-handshake client authentication is a specialized feature and must not be assumed supported or safely configured across arbitrary HTTP/Netty stacks.

## 8. Netty Client: Trusting the Server CA and Enforcing Hostname Verification

On the client side, configuring `trustManager(serverCa)` and `keyManager(clientCert, clientKey)` is only two parts. You must **enable endpoint hostname verification** on `SSLEngine` before the TLS handshake starts.

~~~java
import io.netty.channel.Channel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import java.util.Collections;

public final class ClientTlsInitializer {

    public static SslHandler newVerifiedClientSslHandler(
            SslContext clientContext,
            Channel channel,
            String expectedHost,
            int port) {

        // expectedHost must come from controlled endpoint config,
        // never arbitrarily from an untrusted request Host header.
        SslHandler tls = clientContext.newHandler(
            channel.alloc(), expectedHost, port);

        SSLParameters params = tls.engine().getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");

        // For DNS names, use SNI consistent with the endpoint to verify.
        params.setServerNames(Collections.singletonList(
            new SNIHostName(expectedHost)));

        // Apply before adding SslHandler and starting the handshake.
        tls.engine().setSSLParameters(params);
        return tls;
    }
}
~~~

This example is for a **DNS hostname**, not an IP literal. When connecting by IP, handle IP-type SANs and SNI according to TLS provider rules: never construct `SNIHostName` from an IP arbitrarily. You can connect TCP to a routed IP address while still using the canonical service hostname as `expectedHost` for verification/SNI when policy permits.

### Why Is `trustManager` Alone Insufficient?

An internal CA may issue all of:

~~~text
api.service.example
metrics.service.example
admin.service.example
~~~

If the client validates only the chain to the CA while **skipping hostname checks**, another server holding a valid certificate with SAN `metrics.service.example` could be mistaken for `api.service.example` if traffic is redirected or spoofed.

The server certificate must both chain to a trusted CA and match **expected hostname**. For client engines using TLS 1.3 + JDK provider, `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` is the standard way to enable hostname endpoint identification in low-level Netty code where no higher-level HTTP client sets it for you.

### Avoid False-Security Configurations

~~~java
// Never do this in production:
SslContextBuilder.forClient()
    .trustManager(InsecureTrustManagerFactory.INSTANCE);

// Nor skip hostname verification just to make tests pass.
~~~

Likewise, never enable SNI alone and treat hostname verification as done. **SNI tells the server which certificate to pick; hostname verification decides whether that certificate matches the server the client meant to reach.**

## 9. `ServerBootstrap`: A TCP Pipeline with TLS Ahead of Application Framing

A Netty application can run mTLS with any valid application protocol: HTTP/1.1, HTTP/2, custom length-prefixed TCP, or UTF-8 lines. To keep ownership and lifecycle clear, the example below uses a **line-delimited TCP protocol** rather than conflating mTLS with HTTP headers.

Server pipeline:

~~~text
TCP SocketChannel
     |
     v
SslHandler (mTLS, ClientAuth.REQUIRE)
     |
     v
LineBasedFrameDecoder(maxLineLength = 8192)
     |
     v
StringDecoder(UTF-8)
     |
     v
AuthenticatedLineServerHandler
     |
     +-- outbound response --> StringEncoder --> SslHandler --> TCP
~~~

Bootstrap snippet:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;

import java.nio.charset.StandardCharsets;

public final class MtlsLineServer {

    public static void main(String[] args) throws Exception {
        SslContext tlsContext = MtlsContexts.serverContext();
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("ssl",
                                tlsContext.newHandler(ch.alloc()))
                            .addLast("line-frame",
                                new LineBasedFrameDecoder(8192))
                            .addLast("string-decoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("string-encoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("auth-app",
                                new AuthenticatedLineServerHandler());
                    }
                });

            Channel server = bootstrap.bind(8443).sync().channel();
            System.out.println("mTLS TCP server on 8443");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

`MtlsContexts` was defined in section 7; `AuthenticatedLineServerHandler` follows next. Blocking `sync()` calls stay strictly inside `main()`, never on I/O `EventLoop` threads. In real HTTP projects, replace the line/string codecs with HTTP codecs; **`SslHandler` still sits near HEAD**.

### Why Does `StringEncoder` Sit Ahead of the Application Handler?

Outbound operations flow from the handler calling `ctx.writeAndFlush(...)` **back toward HEAD**. Placing `StringEncoder` closer to HEAD than the application handler ensures outbound Java Strings encode into `ByteBuf` before passing through `SslHandler`. Inbound `LineBasedFrameDecoder` splits lines; when writing responses, the example explicitly appends `\n`.

### Note on TLS Handshake Timeout

`SslHandler` supports a handshake timeout; choose a finite bound matching your environment:

~~~java
SslHandler ssl = tlsContext.newHandler(ch.alloc());
ssl.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addLast("ssl", ssl);
~~~

Timeouts guard against connections opening TCP without finishing the TLS handshake. Never substitute handshake timeout for business request deadlines or connection limits.

## 10. Server: Reading the Peer Certificate and Authorizing by SAN

TLS chain validation confirms the client certificate was issued by a trusted CA and passed TLS engine checks. Even so, the application still needs to decide whether **this specific client** is authorized to use the service.

Example policy allowing only one URI SAN:

~~~text
spiffe://corp.example/ns/payments/sa/order-client
~~~

This example shows a single identity in an allowlist, not a complete multi-tenant policy engine.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import javax.net.ssl.SSLSession;
import java.nio.charset.StandardCharsets;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public final class AuthenticatedLineServerHandler
        extends SimpleChannelInboundHandler<String> {

    private static final String ALLOWED_URI_SAN =
        "spiffe://corp.example/ns/payments/sa/order-client";

    // Dedicated handler instance per TCP Channel.
    private boolean authorized;
    private String principal;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                // Record TLS failure metric/category; never log private keys.
                ctx.close();
                return;
            }

            try {
                SslHandler ssl =
                    ctx.pipeline().get(SslHandler.class);
                if (ssl == null) {
                    ctx.close();
                    return;
                }

                SSLSession session = ssl.engine().getSession();
                Certificate[] chain =
                    session.getPeerCertificates();

                if (chain.length == 0 ||
                        !(chain[0] instanceof X509Certificate)) {
                    ctx.close();
                    return;
                }

                X509Certificate leaf =
                    (X509Certificate) chain[0];

                if (!hasAllowedUriSan(leaf, ALLOWED_URI_SAN)) {
                    // Trusted chain yet unauthorized identity.
                    ctx.close();
                    return;
                }

                authorized = true;
                principal = ALLOWED_URI_SAN;
                ctx.fireUserEventTriggered(event);

            } catch (Exception invalidPeer) {
                // Never fail-open if peer certificate is missing,
                // SAN fails to parse, or identity is invalid.
                ctx.close();
            }
            return;
        }

        super.userEventTriggered(ctx, event);
    }

    private static boolean hasAllowedUriSan(
            X509Certificate certificate, String expected)
            throws Exception {

        Collection<List<?>> sans =
            certificate.getSubjectAlternativeNames();

        if (sans == null) {
            return false;
        }

        for (List<?> item : sans) {
            if (item.size() < 2) {
                continue;
            }

            // X.509 GeneralName type 6 = URI.
            boolean isUri =
                Integer.valueOf(6).equals(item.get(0));

            if (isUri && expected.equals(item.get(1))) {
                return true;
            }
        }
        return false;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {

        if (!authorized) {
            ctx.close(); // Do not dispatch business logic before READY.
            return;
        }

        if ("health".equals(message.trim())) {
            ctx.writeAndFlush("OK:" + principal + "\n");
        } else {
            ctx.writeAndFlush("DENIED\n");
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        authorized = false;
        principal = null;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

### Why Is This the Second Step After TLS Validation?

Once `SslHandshakeCompletionEvent.isSuccess()` fires and the server configured `ClientAuth.REQUIRE` with a valid `trustManager`, the TLS session holds a peer certificate chain already validated by the TLS engine. The application **does not re-implement chain validation** by matching issuer strings or CNs; it uses the verified SAN identity as input to policy.

URI SAN matching above demonstrates policy. Real systems require trust-domain allowlists, multi-identity policies, revocation/expiry handling, endpoint/operation permissions, and auditing. When using SPIFFE, prefer conformant verifiers/libraries rather than naive URI string checks alone.

### Do Not Trust Self-Declared Names in Messages

A request containing `clientId=admin` does not prove the client is an administrator. High-assurance identity comes from the verified peer certificate/session, mapped through authorization policy. Client-supplied headers and bodies remain untrusted input.

### Never Block Inside Handshake Callbacks

`userEventTriggered()` and `channelRead0()` can execute on the EventLoop. Never issue synchronous database calls to look up permissions here. If an external policy service is required, dispatch asynchronously or onto a bounded executor while keeping the Channel in **NOT_READY** until authorization finishes or times out.

## 11. Client Bootstrap: Send Requests Only After Handshake Success

The client creates `SslHandler` with the expected DNS hostname, enables hostname verification **before** attaching the handler to the pipeline, and listens for handshake completion:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

public final class MtlsLineClient {

    private static final String HOST = "api.service.example";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        SslContext tlsContext = MtlsContexts.clientContext();
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        Channel channel = null;

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        SslHandler tls =
                            ClientTlsInitializer.newVerifiedClientSslHandler(
                                tlsContext, ch, HOST, PORT);

                        tls.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("ssl", tls)
                            .addLast("line-frame",
                                new LineBasedFrameDecoder(8192))
                            .addLast("string-decoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("string-encoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("app",
                                new MtlsLineClientHandler());
                    }
                });

            // HOST must resolve to the right server in the lab.
            channel = bootstrap.connect(HOST, PORT).sync().channel();
            channel.closeFuture().sync();

        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Client handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class MtlsLineClientHandler
        extends SimpleChannelInboundHandler<String> {

    private boolean ready;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                ctx.close();
                return;
            }

            // Trust chain + endpoint hostname were verified by SSL engine
            // before handshake reported success.
            ready = true;
            ctx.writeAndFlush("health\n");
            ctx.fireUserEventTriggered(event);
            return;
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {

        if (!ready) {
            ctx.close();
            return;
        }

        System.out.println("Server reply: " + message);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        ready = false;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

In this example, the client waits until the TLS handshake succeeds before sending `health\n`. In applications with an **explicit post-TLS authorization/READY handshake**, the client must await that READY signal before sending sensitive operations. Server policies may still reject the client even when TLS handshakes succeed if the identity is absent from the allowlist.

### Why Not Send Immediately on `connectFuture` Success?

`connectFuture.isSuccess()` signals only that TCP connect finished. Calling `writeAndFlush("payment...")` inside the TCP connect listener lets Netty's `SslHandler` buffer application bytes while TLS finishes, yet your code loses a clean security boundary: endpoint verification has not completed and server policy readiness is unknown. Use the handshake future/event to gate sending.

### Never "Fall Back to Plaintext on Error"

If a handshake fails, **never** switch to cleartext TCP on the same endpoint to continue business flow. That is a dangerous downgrade that can expose sensitive data. Fail the request, close the Channel, record metrics, and retry only with valid TLS configuration.

## 12. Handshake Futures, Exceptions, and Production State Machines

In systems using connection pools, reconnects, or queued requests, treat mTLS as part of **connection lifecycle**, not a mere toggle.

~~~text
DISCONNECTED
    |
    +-- connectFuture SUCCESS
    v
TCP_CONNECTED
    |
    +-- SslHandler.handshakeFuture SUCCESS
    v
TLS_VERIFIED
    |
    +-- map peer certificate -> principal
    +-- lookup permissions / authorization policy
    v
READY
    |
    +-- business requests / deadline / backpressure
    v
DRAINING -> CLOSED
~~~

Any state prior to `READY` can transition to **FAILED** on handshake timeout, invalid chain, SAN mismatch, missing client certificate, policy denial, Channel closure, executor overload, or shutdown.

### Listening to the Handshake via Future

Alongside `SslHandshakeCompletionEvent`, you can attach a listener to `SslHandler.handshakeFuture()`:

~~~java
SslHandler tls = tlsContext.newHandler(ch.alloc());
tls.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addFirst("tls", tls);

tls.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // TLS peer validation succeeded per SSL engine.
        // Still need to map principal and authorize if required.
        onTlsVerified(ch);
    } else {
        recordHandshakeFailure(future.cause());
        ch.close();
    }
});
~~~

`onTlsVerified(...)` and `recordHandshakeFailure(...)` are application functions. Do not wire two independent callbacks (Future + user event) that both trigger authorization and send requests twice. Keep **a single owner** managing connection state.

### Never Call `sync()` Inside I/O Callbacks

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.pipeline().get(SslHandler.class)
        .handshakeFuture().syncUninterruptibly(); // WRONG.
}
~~~

Handshakes progress via the I/O EventLoop, so blocking the EventLoop to wait on the handshake causes stalls or deadlocks. Use listeners or user events instead. IAM/database policy lookups must run asynchronously or on a bounded executor; the Channel stays `NOT_READY` and rejects business commands until authorization finishes.

### Handshake Future Is Not Request Future

Handshake success does not prove an application request succeeded. Individual requests still require deadlines, cancellation, authorization, and response correlation; Channel close must fail pending application Promises and release application-registry resources.

## 13. Authorization After mTLS: Never Grant Access Solely Because the CA Is Trusted

The trust store answers **which CAs may issue client certificates**. Authorization answers **what a specific client may do**.

| Verified URI SAN | Principal | Example Permissions |
| --- | --- | --- |
| `spiffe://corp.example/ns/payments/sa/order-client` | orders-client | `order:read`, `order:status:write` |
| `spiffe://corp.example/ns/payments/sa/billing-worker` | billing-worker | `invoice:read`, `payment:reconcile` |
| `spiffe://corp.example/ns/monitoring/sa/prober` | health-prober | `health:read` |

A policy can be expressed conceptually as:

~~~text
Allow = validTLS
    AND trustedClientCA
    AND clientCertificatePresent
    AND intendedCertificatePurpose
    AND allowedTrustDomain
    AND allowedPrincipal
    AND requestedActionPermitted
    AND requestedResourceInScope
    AND currentPolicyNotRevoked
~~~

Chain/signature/EKU conditions belong to the TLS engine/trust policy; principal, tenant, operation, and resource conditions belong to business authorization. Deny access if URI SAN is missing, identity fails to parse, principal is unknown, or policy lookup times out.

### Asynchronous Authorization Lookup

~~~java
// Conceptual example; policyClient and Permissions are application-defined.
authorized = false;

policyClient.findPermissions(verifiedPrincipal)
    .whenComplete((permissions, error) -> {
        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (error != null || permissions == null ||
                        !permissions.allows("health:read")) {
                    ctx.close();
                    return;
                }

                authorized = true;
                principal = verifiedPrincipal;
                // Begin serving business messages.
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop already shut down; prevent late callbacks
            // from transitioning connection back to READY.
        }
    });
~~~

This illustrates the pattern, **not a complete class**. In per-channel design, `authorized` and `principal` mutate strictly on the EventLoop. Never allow inbound frames to queue unboundedly while awaiting policy; reject, pause reads cleanly, or use a bounded queue with a deadline.

### Permissions Can Change While a Connection Remains Open

The TLS handshake proves identity **at handshake time**. If a workload loses permissions later, long-lived connections do not find out automatically. Enforce connection lifetime caps, authorization cache TTLs, periodic revalidation, or proactive termination of connections belonging to revoked principals.

This is especially critical for HTTP/2 and WebSockets where connections can stay open for hours.

## 14. HTTP, HTTP/2, and WebSocket: TLS Sits Below the Codecs

mTLS applies to the **TLS connection**, independent of whether payloads are HTTP, WebSocket, or custom TCP.

### HTTP/1.1 Server

~~~text
TCP -> SslHandler(mTLS)
    -> HttpServerCodec
    -> HttpObjectAggregator
    -> AuthorizationHandler
    -> BusinessHandler
~~~

If the client certificate is rejected during an mTLS-required TLS handshake, the application usually **has no chance to send HTTP 401/403**, because the HTTP connection never forms. If the certificate is valid yet the principal lacks permission for an endpoint, the application can return HTTP 403 per policy.

### HTTP/2 + ALPN

~~~text
TCP -> SslHandler(mTLS + ALPN)
    -> ApplicationProtocolNegotiationHandler
       |
       +-- "h2"       -> Http2FrameCodec
       |                  -> Http2MultiplexHandler
       |                  -> stream authorization
       |
       +-- "http/1.1" -> HttpServerCodec
                          -> authorization
~~~

The client still verifies the server hostname; the server still demands a client certificate. **An mTLS-authenticated parent connection does not mean every HTTP/2 stream is authorized for every operation.**

### WebSocket Over `wss://`

WebSocket `wss://` upgrades from an HTTP/TLS connection. mTLS authenticates the transport peer; after Upgrade, the application must still cap frame/message bytes, validate message contents per protocol, authorize commands, and enforce rate limits, deadlines, and backpressure.

## 15. Reverse Proxies, Ingress, and Service Meshes: Who Is the Real Peer?

Systems often terminate TLS at a gateway:

~~~text
[Client workload]
      |
      | mTLS #1
      v
[Ingress / API gateway]
      |
      | mTLS #2
      v
[Netty application server]
~~~

These are **two separate TLS connections**. The gateway validates the client's certificate on mTLS #1; the Netty backend on mTLS #2 sees **the gateway/sidecar certificate**, not automatically the original client certificate.

### Never Trust Client-Supplied Identity Headers

A malicious client can send:

~~~http
X-Client-Identity: admin
~~~

If the gateway forwards that header and the backend trusts it blindly, the client impersonates admin without holding a valid private key.

A trust-boundary policy should:

1. Have the gateway strip all incoming identity headers that clients could forge.
2. Have the gateway authenticate mTLS and map the peer cert to a principal.
3. Have the gateway emit an identity assertion/header **controlled solely by the gateway** after validation.
4. Secure and authenticate the gateway → backend channel, blocking other peers from impersonating the gateway.
5. Have the backend trust assertions only from verified sources with valid audience, signature/expiry per design, and still enforce business authorization.
6. Audit both original client principal and gateway transport identity distinctly.

Never assume `X-Forwarded-Client-Cert` or arbitrary headers are trustworthy outside a tightly configured trust boundary.

### Can a Mesh Replace Business Authorization?

No. A mesh authenticates workloads/connections and enforces network policies; tenant, resource, and end-user permissions still require application logic.

## 16. Expiration, Revocation, and Rotation

The mTLS lifecycle typically follows:

~~~text
Identity request / issuance
      |
      v
Certificate + private key provisioned
      |
      v
Trust policy active
      |
      v
TLS handshake + application authorization
      |
      +-- Approaching expiry -> renew
      +-- Suspected key leak -> revoke / deny / rotate key
      +-- CA compromise -> rotate trust anchors / incident response
      |
      v
Decommission old identity / close sessions
~~~

### Rotation Is More Than Swapping PEM Files on Disk

An `SslContext` is built from certificate/key/trust configuration at a point in time. During rotation:

- Build a new `SslContext` from verified secrets/certificates.
- Direct **new Channels** to the new context via hot reload or rolling restart.
- Decide how to handle old connections: drain, close on deadline, or force close on security risk.
- Maintain an overlap window where both old and new CAs are trusted during rollout.
- Retire old keys/certs at the right time rather than leaving them active forever.

~~~text
T0: CA-old trusted
T1: CA-old + CA-new both trusted (trust rollout)
T2: Servers/clients begin presenting new certificates
T3: Measure handshake outcomes across all nodes/clients
T4: Remove CA-old per policy and active session state
~~~

Removing the old trust anchor before clients and servers finish rotating typically causes widespread outages.

### Revocation Differs from Expiration

CRLs, OCSP, short-lived certificates, denylists, or control-plane policies can participate in revocation. **`trustManager(clientCa)` does not guarantee revoked certificates are rejected immediately**: behavior depends on JSSE/PKIX providers and explicit revocation configuration.

A certificate on an already-handshaken connection can keep working until policy revalidates or closes the connection. That is why maximum connection ages or proactive termination of sessions for revoked principals are needed.

### TLS Session Resumption and 0-RTT

Resumption must never become a bypass around identity/authorization; policies must account for identities bound to cached sessions and certificate rotation. 0-RTT/early data carries replay risk—never send sensitive or non-idempotent operations without an explicit policy. Never assume Netty/JSSE enables or behaves identically for 0-RTT across protocols or providers.

## 17. Systematic Diagnostics for TLS Handshake Failures

When a TLS handshake fails, errors observed on client and server can differ. Never diagnose a PKI issue from one exception message alone.

| Symptom | Likely Cause | Check |
| --- | --- | --- |
| Server reports no client certificate | Client omitted `keyManager`/cert | Client cert/key, `ClientAuth.REQUIRE` |
| Client reports `PKIX path building failed` | Server CA/intermediate untrusted | Client `trustManager` and server chain |
| Server reports `unknown CA` or `bad certificate` | Client CA untrusted by server | Server `client-ca` and client chain |
| Client reports hostname mismatch | Server SAN does not match endpoint | `expectedHost`, DNS/IP SANs, `SSLParameters` |
| Certificate expired/not yet valid | Validity window or wrong clock | Validity dates, host clock, rotation |
| Unsupported protocol/cipher | No shared TLS policy across sides | Protocols, providers, cipher suites |
| Handshake timeout | Silent peer or overloaded server | Timeouts, network, EventLoop lag |
| TLS succeeds then closes immediately | SAN principal unauthorized | URI SAN allowlist/IAM |
| Client cert has `serverAuth` EKU instead of `clientAuth` | Wrong certificate profile issued | Issuance policy and EKU |
| Backend sees gateway certificate | TLS terminated at gateway | Trust boundary, forwarded identity |
| Many peers rejected after rotation | Trust overlap missing / stale config | CA rollout, restarts/hot reload |
| Connects even with wrong hostname | Endpoint identification skipped | `SSLEngine` parameters |
| TCP connect succeeds with no reply | Not READY yet or app timeout | `handshakeFuture`, authorization, deadlines |

### TLS Failure Differs from HTTP 401/403

- Client missing a certificate or presenting an unaccepted cert under mandatory mTLS: usually a **TLS handshake failure**, with no HTTP response.
- Trusted certificate whose principal lacks permission for an endpoint: application can return HTTP 403.
- If the server closes the Channel immediately post-handshake because the URI SAN is not allowlisted (as in the example), the client may observe EOF/close rather than 403.

Never fix hostname mismatches by disabling hostname checks. Issue certificates with proper SANs or update endpoint names to valid configuration.

## 18. Metrics, Logs, and Operational Evidence

| Metric | Purpose |
| --- | --- |
| `tls_handshake_success_total` | Handshake success rate |
| `tls_handshake_failure_total{reason}` | Chain/hostname/timeout/protocol failures |
| `tls_handshake_duration_ms` | Is TLS a bottleneck? |
| `mtls_client_auth_failure_total` | Client certs rejected by TLS |
| `mtls_authorization_denied_total` | Trusted TLS yet principal denied |
| `active_tls_connections` | Active TLS connections |
| `cert_expiry_days` | Upcoming expiration alerts |
| `certificate_rotation_failures` | Key/trust reload failures |
| `connections_closed_by_policy` | Revocations, max age, policy drops |
| `eventloop_lag_ms` | Crypto/callbacks slowing down I/O |
| `pending_requests` / `outbound_pending_bytes` | Client pressure on close or slow peers |

Log just enough for investigation: error category, Channel ID, timestamp, issuer category, principal alias, or safely processed certificate fingerprint. Never log private keys, tokens, bulk raw certificate chains, or payloads containing personal data. Avoid unbounded-cardinality metric labels keyed by individual serial numbers.

Actionable alerts: handshake failures spiking after deploy, low days to cert expiry, policy denials spiking after rotation, connections remaining open for revoked principals, or handshake latency rising alongside EventLoop lag.

## 19. `ByteBuf`, EventLoop, and Cleanup on mTLS Failure

`SslHandler` encrypts/decrypts TLS records and manages buffers per the pipeline contract. Downstream application handlers receive **plaintext application messages** and do not release encrypted buffers already consumed by `SslHandler`.

~~~text
TCP encrypted ByteBuf
      |
      v
SslHandler
      | plaintext ByteBuf
      v
Application decoder (line/http/protobuf)
      | DTO / ByteBufHolder
      v
BusinessHandler
      | outbound response
      v
Application encoder
      |
      v
SslHandler -> TCP
~~~

Ownership rules:

- `SimpleChannelInboundHandler<I>` auto-releases matching messages after callback by default.
- `ChannelInboundHandlerAdapter` must forward or release inputs according to ownership.
- Workers holding a `ByteBuf` past callback must receive a dedicated copy or retained reference and release it in `finally`.
- After `ctx.writeAndFlush(message)`, the outbound pipeline owns the message; callers must not release that reference again.
- When handshakes fail, the connection manager must fail queued application promises, cancel timers, and release **its owned** payloads.
- Channel closure does not automatically cancel running backend jobs or off-pipeline retry tasks.
- Never remove `SslHandler` and continue in plaintext as a fallback.

### mTLS Can Still Suffer DoS Before Authentication Completes

Unauthenticated peers can open TCP sockets, hold TLS handshake state, and burn crypto CPU. Enforce handshake timeouts, max active connection quotas, rate limits, allowed algorithms, bounded authorization queues, and load shedding without blocking the EventLoop.

**mTLS does not prevent all DoS:** even a trusted peer can send oversized or overly frequent requests.

### JDK and OpenSSL Providers

This lesson uses `SslProvider.JDK`. If switching to `SslProvider.OPENSSL` or a native/refcounted OpenSSL context, verify version, endpoint identification APIs, TLS 1.3/ALPN support, and native resource cleanup. Never assume all providers behave identically; run integration tests proving real hostname and client-certificate verification.

## 20. Graceful Shutdown and Connections Still Using Old Certificates

In Netty services with long-lived mTLS connections, closing only the listener and stopping the `EventLoopGroup` is insufficient. Proper sequence:

1. Stop accepting new connections and admitting new requests; signal drain if the protocol supports it.
2. Transition application state to `DRAINING`/`NOT_READY`.
3. Complete or fail pending promises before a finite deadline.
4. Close child Channels so TLS/transport terminate per policy.
5. Clean up retained `ByteBuf`s, timers, worker queues, and connection registries.
6. Shut down `EventLoopGroup`s and worker executors in order.

~~~java
// Run on lifecycle thread, NEVER block an I/O EventLoop.
serverChannel.close().syncUninterruptibly();

// allClientChannels is an application-managed ChannelGroup.
allClientChannels.close().awaitUninterruptibly();

boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

`allClientChannels` is not automatically generated by Netty: the application must maintain a `ChannelGroup` and add accepted child Channels. Closing the listening Channel does not immediately close already accepted connections.

**Rotation/revocation:** after swapping a trust store, old connections can retain identities authenticated earlier. Enforce connection lifetime/drain/revalidation policies rather than expecting an updated CA file on disk to invalidate active sessions automatically.

## 21. `EmbeddedChannel`: Testing Send Gating Without Faking TLS Tests

`EmbeddedChannel` runs Netty handlers in memory. You can test the *application state machine* ("send requests only after handshake success") without sockets. However, **firing a synthetic `SslHandshakeCompletionEvent.SUCCESS` does not verify X.509 certificates, private keys, trust chains, or hostnames**.

The following example reuses `MtlsLineClientHandler` from section 11:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import javax.net.ssl.SSLException;
import java.nio.charset.StandardCharsets;

public final class MtlsClientReadyGateCheck {

    private static void check(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    private static void successEmitsRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new MtlsLineClientHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                SslHandshakeCompletionEvent.SUCCESS);
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            check(outbound != null,
                "No request after synthetic handshake success");

            try {
                check("health\n".equals(outbound.toString(
                        StandardCharsets.UTF_8)),
                    "Wrong first business request");
            } finally {
                outbound.release(); // Test owns reference from readOutbound().
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void failureDoesNotEmitRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new MtlsLineClientHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                new SslHandshakeCompletionEvent(
                    new SSLException("synthetic failure")));
            channel.runPendingTasks();

            Object unexpected = channel.readOutbound();
            check(unexpected == null,
                "Application must not write after handshake failure");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        successEmitsRequest();
        failureDoesNotEmitRequest();
        System.out.println("PASS: application TLS readiness gate");
    }
}
~~~

Expected results:

| Case | Outcome |
| --- | --- |
| Synthetic handshake success event | Handler emits exactly one `health\n` request |
| Synthetic handshake failure event | Zero outbound business bytes |
| Test reads encoded outbound `ByteBuf` | Test must release in `finally` |
| `finishAndReleaseAll()` | Cleans up remaining queued objects |

### Extracting `PeerIdentityPolicy` for Testing

The SAN helper in the server handler is currently private. In real projects, extract a standalone `PeerIdentityPolicy` for unit testing:

- Valid URI SAN type 6 in allowed trust domain → valid principal.
- URI SAN from another tenant or trust domain → reject.
- DNS SAN only, no URI SAN → reject when policy mandates URI.
- Missing SAN or certificate parse failure → reject.
- Valid certificate whose principal lacks action permission → deny.
- Valid principal with cross-tenant context/request → deny.

Unit tests on certificate objects prove only **SAN mapping logic**, not that the CA chain was verified by the TLS engine. Real mTLS tests at the next layer remain mandatory.

## 22. Real mTLS Integration Testing: Two Sockets and Controlled Certificates

To prove "mutual identity verification," run **real client and server with `SslHandler`** and controlled certificates. Loopback tests establish TCP connections, run TLS handshakes, and exchange a small request/response.

### Running the Netty Demo

1. Provision certificates/keys and trust roots per section 6; the server certificate carries DNS SAN `api.service.example`.
2. Configure lab DNS/hosts so `api.service.example` points to the test server (such as loopback). Never alter `expectedHost` to a different DNS name to dodge validation.
3. Start `MtlsLineServer` on TCP/8443.
4. Run `MtlsLineClient` with a valid client certificate and server-permitted URI SAN.
5. Verify `health` is received **after** the handshake and `OK:spiffe://...` is returned.

Example using the OpenSSL client for independent verification:

~~~bash
# Connect to loopback while verifying the DNS identity in the certificate.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.service.example \
  -verify_hostname api.service.example \
  -verify_return_error \
  -CAfile server-ca.pem \
  -cert client-chain.pem \
  -key client-key.pem \
  -tls1_3
~~~

After the handshake, type `health` and press Enter if running `s_client` interactively per your OpenSSL version. This command is **illustrative**, not pre-executed output.

Options:

- `-CAfile server-ca.pem`: validates the server's certificate chain.
- `-servername ...`: sends SNI so the server picks the right certificate.
- `-verify_hostname ...`: enforces hostname verification in the TLS client.
- `-verify_return_error`: refuses to ignore verification errors.
- `-cert` and `-key`: client identity authenticated by the mTLS server.
- `-tls1_3`: uses TLS 1.3 matching the demo server's `TLSv1.3`-only setting.

When a client omits a cert or the server distrusts `client-ca`, TLS 1.3 may signal alerts/closure differently on each side. **Never observe "TCP connect succeeded" or partial output and conclude mTLS succeeded**. Confirm TLS completed cleanly, the application exchanged one post-handshake request, and server-side identity authorization ran.

### Mandatory Verification Matrix

| Scenario | Expectation |
| --- | --- |
| Server cert valid CA + matching SAN; client cert valid CA + allowed URI SAN | Both TLS and authorization succeed |
| Client supplies no certificate | mTLS server requires cert and rejects |
| Client certificate from untrusted CA | Server TLS failure |
| Expired/not-yet-valid client certificate | TLS failure per cert path policy |
| Client certificate with wrong EKU | Validation fails per trust policy/provider |
| Trusted client cert whose URI SAN is not allowlisted | TLS may succeed, app closes/denies |
| Server certificate from untrusted CA | Client TLS failure |
| Valid server cert with wrong host SAN | Client hostname verification failure |
| SNI enabled while endpoint identification is off | Test must catch insecure config |
| Server lacks TLS 1.3 when demo mandates TLS 1.3 | Protocol negotiation failure |
| TCP connects then sends no TLS handshake | Handshake timeout/close |
| IAM authorization times out | Fail closed, accept no business requests |
| Client sends command before READY | Command is not dispatched |
| Channel closes while app has pending requests | Promises fail, timers/buffers clean up |
| Certificate rotation during rollout | No unexpected drops outside policy |
| Principal revoked while Channel stays open | Authorization/connection lifetime policy enforces close |

### What Must Never Count as Proof of mTLS

- `channel.isActive() == true`.
- `Bootstrap.connect().isSuccess()`.
- An HTTP request returning status 200 behind a proxy without knowing which TLS hop verified the client.
- Having `client-chain.pem` on disk without configuring `keyManager()` on the client.
- Trusting all certificates to "make tests pass easily."
- An `EmbeddedChannel` test manually firing a synthetic handshake success event.

## 23. Common Mistakes and Fixes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Configuring only server cert | Server authenticated by client, no mTLS yet | Add `trustManager(client CA)` + `ClientAuth.REQUIRE` |
| Using `ClientAuth.OPTIONAL` for mandatory client-identity endpoints | Clients without certs still handshake when policy allows | Use `REQUIRE` or clear listener/policy architecture |
| Client has `trustManager` without hostname verification | Wrong-name server under same CA can be trusted | `SSLParameters` HTTPS endpoint identification |
| Enabling SNI and thinking hostname is verified | SNI is only a certificate-selection hint | Enable hostname verification separately |
| Using `InsecureTrustManagerFactory` to "get the lab running" in production | Accepts untrusted peers | Use proper trust anchors and matching certificate SANs |
| Using `CN.contains` instead of exact SAN match | Spoofing via weak string matching | Parse exact SAN type and trust domain |
| Trusting every client cert from a CA with admin privileges | Conflates authentication and authorization | Principal → permission mapping |
| Taking `clientId` from JSON/header and calling it mTLS identity | Attacker-controlled input | Derive identity from verified peer cert/session |
| Calling `sync()/await()` in EventLoop | Deadlocks and latency spikes | Async listeners and policy lookups |
| Sending sensitive payloads right after TCP connect | TLS peer not yet authenticated | Wait for `handshakeFuture` + `READY` |
| Placing `SslHandler` after HTTP codec | Decoder sees raw TLS records instead of plaintext | Put `SslHandler` closer to HEAD than protocol codecs |
| Configuring client `keyManager` but forgetting server trust | Client fails to verify server properly | Enable chain + hostname verification |
| Setting `trustManager(clientCA)` without `REQUIRE` | Server may not mandate certificates | Set `clientAuth(ClientAuth.REQUIRE)` |
| Client cert has wrong EKU | Violates key purpose constraints | Fix PKI issuance and validation policy |
| Trust store contains overly broad CAs | Unrelated peers pass chain checks | Narrow CAs and enforce authorization |
| Assuming `channelActive()` means TLS READY | Dispatches before handshake | Listen to handshake event/future |
| Falling back to plaintext on handshake failure | Data leakage / downgrade attack | Fail closed, never fall back to cleartext |
| Too many handshakes without timeouts | Socket/CPU exhaustion | Enforce timeouts and admission limits |
| Swapping PEMs on disk without reloading `SslContext` | New connections keep using old cert | Verified hot reload or rolling deploy |
| Removing old CA before clients rotate | Mass handshake failures | Phased trust-overlap rollout |
| Leaving revoked cert on endless long-lived connections | Revoked principal stays active | Revalidation and max connection age |
| Trusting `X-Client-Identity` from the Internet | Client spoofs identity | Gateway strips/asserts over trusted hop |
| Failing to distinguish proxy cert from original client | Broken auditing and authorization | Clear trust boundaries |
| Logging raw private keys/tokens to debug | Severe credential leak | Safe metadata and metrics only |
| Offloading `ByteBuf` to worker without retain | Use-after-release | Copy/retain with clear ownership |
| Retaining buffers without cleanup on close | Memory leaks | Per-owner `finally` / registry cleanup |
| Closing listener and stopping EventLoop immediately | Children/pending state uncleaned | Drain + `ChannelGroup` + ordered shutdown |
| Firing synthetic success event and claiming mTLS works | Neither crypto nor hostname tested | Real loopback TLS integration + negative tests |

### The Three Hardest Bugs to Spot

**Bug 1 — Trusted CA yet wrong server:** the client trusts the right CA and still completes a handshake with a server holding a certificate for another DNS name because hostname verification was omitted.

**Bug 2 — Trusted client yet wrong permissions:** the server authenticates the client certificate cleanly yet authorizes by CA instead of specific principal, letting a low-privilege client service call sensitive endpoints.

**Bug 3 — Gateway masking client identity:** the backend speaks mTLS to a sidecar and mistakes the sidecar's SAN for the end client's SAN. Propagate and verify principals across trust boundaries properly.

## 24. Design Scenario: Two Microservices Communicating Over mTLS

**Context:** service `orders` calls service `payments` over Netty TCP, performing status reads and some state-mutating operations. Connections use TLS 1.3; `orders` and `payments` hold separate private keys and certificates.

### Designing Identities and Trust

~~~text
orders-client (client)
  cert URI SAN = spiffe://corp.example/ns/core/sa/orders
  trusts server CA for payments

         | TLS 1.3 mTLS |
         v             v

payments-server (server)
  cert DNS SAN = payments.internal.example
  trusts client CA for orders
  app policy:
    spiffe://corp.example/ns/core/sa/orders
      -> payment:read
      -> payment:authorize (when business policy permits)
~~~

Note that if client certificates are issued by a shared CA, the server policy must still deny services lacking matching URI SANs or permissions. A sidecar or service mesh can verify workload identity at the network layer, yet business-operation permissions still need verification.

### Flow of a Successful Request

1. `orders` opens TCP to DNS `payments.internal.example` on the policy-defined port.
2. Client `SslHandler` has the server CA `trustManager`, client certificate, and `SSLParameters` with endpoint hostname verification.
3. Server `SslHandler` has the server certificate/key, client CA `trustManager`, and `ClientAuth.REQUIRE`.
4. TLS handshake succeeds: both sides proved private-key possession and passed certificate validation under SSL engine policy.
5. `payments` maps `orders`'s URI SAN to a principal and checks `payment:read` permission.
6. The connection transitions to `READY`; the client sends a properly framed request.
7. The server processes asynchronously, applying deadlines, body quotas, and resource-level authorization.
8. The response writes through the encoder and `SslHandler`; outbound buffers are managed by the pipeline.
9. On connection close, the registry fails remaining pending requests and cancels timers; never automatically retry side-effecting operations without an idempotency key.

### When Must Requests Be Rejected?

| Scenario | Appropriate Rejection Point |
| --- | --- |
| `orders` hits a spoofed server with wrong SAN | Client TLS hostname validation |
| `orders` has no client certificate | Server TLS handshake |
| `orders` certificate belongs to an untrusted CA | Server TLS chain validation |
| Trusted client presents URI SAN of another workload | Application identity policy |
| `orders` principal has `read` yet calls `delete` | Per-operation authorization |
| Oversized JSON/body | Application codec/quota |
| Busy backend despite valid TLS connection | Backpressure/admission policy |
| Payment commits yet reply drops | Retry/idempotency policy |
| Principal is revoked mid-way through a long-lived connection | Session lifetime/revalidation |

### Switching from Custom TCP Protocol to HTTP/2

The mTLS principles for trust, hostname, and `clientAuth` stay identical. However, HTTP/2 multiplexes streams on a single TLS parent connection; per-stream authorization, deadlines, and cleanup must still be designed. Never assume "mTLS on the connection" authorizes every request arriving on that connection.

## 25. Self-Check Questions

1. **How does mTLS differ from standard TLS?** The server also demands and verifies the client's identity via certificate; the client still authenticates the server.
2. **Does calling `trustManager(clientCa)` alone enable mTLS?** No. The server also needs `ClientAuth.REQUIRE` when policy mandates client certificates from all clients.
3. **If a client configures `keyManager()`, has it authenticated the server?** Not yet. It still needs an accurate `trustManager` and hostname verification.
4. **Does SNI replace hostname verification?** No. SNI helps the server pick a certificate; hostname verification decides whether that certificate matches the endpoint.
5. **Should a server certificate with a matching CN yet mismatched DNS SAN be accepted?** Do not fall back on CN to ignore a SAN mismatch under modern policy.
6. **If a server trusts a CA, can every client from that CA call admin APIs?** No. Map principals and authorize per operation and resource.
7. **What happens if a client cert is trusted yet its URI SAN is not in the allowlist?** TLS may succeed; the application must still deny and close.
8. **Can you read certificates via `getPeerCertificates()` before the handshake succeeds?** You should not. Wait for handshake completion before inspecting the peer session.
9. **Why does `channelActive()` not prove a secure channel?** It reflects TCP state, not TLS handshake or authorization state.
10. **Why avoid `sync()` on `handshakeFuture()` inside the EventLoop?** It blocks the very thread needed to drive I/O for the handshake to progress.
11. **When a client omits a cert and the server sets `REQUIRE`, should the server return HTTP 401?** Usually the handshake fails before HTTP forms; you cannot rely on HTTP status codes.
12. **What to do when connecting by IP while the certificate carries only a DNS SAN?** Use the proper hostname for verification/SNI and resolve per policy; never disable hostname verification.
13. **With TLS termination at a proxy, whose cert does the backend see?** The backend typically sees the direct peer (the proxy) on a separate mTLS hop; original client identity needs trusted forwarding.
14. **When a certificate is revoked, do already-open connections invalidate immediately?** Not necessarily. Enforce session lifetimes, revalidation, or proactive close policies.
15. **Does replacing a PEM file on disk update certs on existing `SslContext` instances automatically?** Not by default. Reload and swap contexts for new connections.
16. **Does mTLS stop a valid peer from sending a 1 GiB payload?** No. Still enforce body, frame, queue, and rate limits.
17. **Does an `EmbeddedChannel` test firing handshake success prove mTLS cryptography works?** No. It tests only application state gating.
18. **If a client handshake fails, can it fall back to plaintext automatically?** No. That is a dangerous downgrade.
19. **Should `clientAuth`/`serverAuth` EKUs be verified?** Yes, per certificate validation policy; PKI must issue matching profiles.
20. **Does a successful TLS write Future mean a business operation committed?** No. Require application responses/ACKs and idempotency on retries.

## 26. Netty mTLS Deployment Checklist

- [ ] Define permitted endpoint/client/server identities and trust domains.
- [ ] Server certificate has valid SANs, valid chain, protected key, and matching EKU.
- [ ] Client certificate has valid identity SAN, valid chain, protected key, and `clientAuth` EKU.
- [ ] Server uses `SslContextBuilder.forServer(...)` with server key/cert.
- [ ] Server configures `trustManager(clientCa)` and `ClientAuth.REQUIRE`.
- [ ] Client uses `SslContextBuilder.forClient()` with client key/cert.
- [ ] Client configures `trustManager(serverCa)`.
- [ ] Client enables endpoint hostname verification via `SSLParameters` before handshake.
- [ ] Client sets SNI for DNS hostnames appropriately when needed.
- [ ] No trust-all, disabled hostname verification, or plaintext fallback.
- [ ] `SslHandler` precedes application codecs in the inbound pipeline.
- [ ] Handshake timeout and admission limits bound unauthenticated connections.
- [ ] Business requests are blocked until TLS verified + application authorized.
- [ ] Principal comes from verified peer certificate; SAN type and trust domain are checked.
- [ ] Authorization checks operation/resource/tenant rather than broad CA trust.
- [ ] No blocking on EventLoop inside TLS callbacks or policy lookups.
- [ ] Deadlines and pending request/`ByteBuf` cleanup on Channel close.
- [ ] Backpressure, request rate limits, body size caps, connection limits, and bounded worker queues.
- [ ] TLS/CA/certificate rotation, trust overlap, revocation, and session lifetime policies.
- [ ] Explicit trust boundaries across proxies, ingress, and sidecars.
- [ ] Logs/metrics never expose private keys, tokens, or sensitive payloads.
- [ ] `EmbeddedChannel` tests cover readiness and error branches.
- [ ] Real mTLS integration tests cover success and chain/SAN/EKU/hostname failures.
- [ ] Tests cover TLS providers, OS/JDK, TLS versions, certificate rotation, and clean shutdown.
- [ ] Local write success is never treated as proof of committed business side effects.

## 27. Summary and References

Key foundational references to consult when building real systems:

| Document | Relevant Topic |
| --- | --- |
| TLS 1.3 — RFC 8446 | Handshake, certificate authentication, and record protection |
| TLS 1.2 — RFC 5246 | TLS 1.2 architecture/handshake for systems still supporting it |
| RFC 5280 | X.509 certificate path validation |
| RFC 9525 | Service identity verification via certificates in TLS |
| Netty `SslContextBuilder` API | Server/client TLS context, `keyManager`, `trustManager`, `ClientAuth` |
| Netty `SslHandler` API | TLS handshake future, timeouts, and close lifecycle |
| Java JSSE `SSLParameters` API | Endpoint identification and SNI configuration |
| RFC 6125 (historical guidance) | Historical reference on service identity, updated by RFC 9525 |

Standards and APIs must be applied against your actual **Netty version, JDK, TLS provider, and PKI policy**. Netty snippets here are structural examples for Netty 4.x/JDK TLS 1.3; compilation and integration tests were not run during authoring, so verify dependencies and certificate materials when integrating.

**Takeaway:** **mTLS is only sound when both sides verify each other's identity under matching trust policies.** The server must demand and validate the client certificate; the client must verify the server chain **and hostname**. After the TLS handshake succeeds, the application must still map the certificate SAN to a principal and check permissions. In Netty, manage this using `SslContext`, `SslHandler`, handshake Futures/events, asynchronous authorization, resource budgets, and real mTLS tests—not merely opening a TCP Channel successfully.
