# Client-Side Hostname Verification

> **Chapter:** TLS and Transport Security  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Requiring a Netty TLS client to verify that the **expected hostname** matches an identity in the server's certificate, rather than merely accepting any chain signed by a trusted CA.

When a Netty client connects to a server over TLS, transport encryption alone does not guarantee the client is talking to **the right server**. Another server can present a valid certificate issued for its own domain. If the client validates only signatures/chains and skips hostname checks, it can still complete TLS with **the wrong destination**, even though wire traffic is encrypted.

Within the **RUNTIME_NETWORK_ENGINE_NETTY** module, this lesson focuses on `SslHandler`/`SSLEngine` in an asynchronous client, tying into `ChannelInitializer`, `EventLoop`, pipelines, Futures, truststore configuration, `ByteBuf`, TLS, and testing. The goal is to implement and prove **server identity verification** before sending application data, without blocking the `EventLoop` and without shortcuts that trust all certificates.

**Learning outcomes:**

1. Distinguish **TLS encryption**, **certificate path validation**, and **hostname verification**.
2. Understand the role of **subjectAltName (SAN)**, DNS names, IP addresses, wildcards, and SNI.
3. Configure **HTTPS endpoint identification** on `SSLEngine` before the TLS handshake starts.
4. Construct `SslHandler` with accurate **peerHost/peerPort** and configure the Netty pipeline in the proper order.
5. Handle **handshakeFuture** on success or hostname mismatch, never sending secrets before handshake success.
6. Avoid pitfalls when connecting by IP while verifying a DNS name, using custom trust managers, or running through proxies.
7. Design tests covering matching/mismatched names, untrusted CAs, DNS/IP SANs, and different providers.
8. Follow a configuration checklist, metrics, cleanup, and safe response when hostname verification fails.

## 1. TLS Server Verification Comprises Three Distinct Questions

A secure client must answer all three:

| Question | Primary Component | If Missing |
| --- | --- | --- |
| Does the connection use suitable TLS and cipher suites? | TLS protocol/`SSLEngine` | Data may be eavesdropped or tampered with in transit |
| Is the server certificate trusted and currently valid? | `TrustManager`, PKIX path validation | Self-signed or untrusted-CA certificates may be accepted |
| Does that certificate belong to the **exact server intended**? | **Hostname / endpoint identification** | Encrypted connection may go to a server with the wrong identity |

**All three conditions are required.** "Handshake succeeded" proves correct identity **only if** the engine was configured to enforce endpoint identity and the trust manager operates properly.

Suppose the client intends to call **api.example.com**:

~~~text
Client expects: api.example.com
          |
          v
  TCP connection to an IP chosen by DNS/router/proxy
          |
          v
TLS server sends certificate chain
          |
          +--> Chain trusted? ---------- No --> Fail
          |
          +--> Certificate name matches api.example.com?
                         |                      |
                         No                    Yes
                         |                      |
                         v                      v
                        Fail             TLS established
                                         → application sends requests only now
~~~

If the server presents a valid certificate for **other.example.com**, the certificate signature may be valid yet the client **must reject it** because the expected name is absent. A valid certificate for another website **does not prove** the server is api.example.com.

### Hostname Verification Is Not DNS Verification

DNS resolution maps a name to an IP address. TLS hostname verification compares **the name the application intends to reach** against the names in the certificate. DNS results can vary with round-robin, load balancers, proxies, private networking, or attacks; therefore, never rely on reverse DNS of an IP address as a trusted target name.

**The expected identity must come from service configuration or a validated target URL**, never from an HTTP response, a CN just observed inside the certificate, reverse DNS output, or peer-supplied data.

## 2. SAN Is Where Hostnames Are Declared in Certificates

X.509 certificates use the **subjectAltName (SAN)** extension to declare endpoint identities. Common entries include:

- **dNSName**: DNS name, e.g., api.example.com.
- **iPAddress**: IP address, e.g., 203.0.113.10 or an IPv6 address.
- **OtherName**: application-specific identifiers, **not** treated as ordinary hostnames by default.

Example certificate:

~~~text
Subject: CN=api.example.com
Subject Alternative Name:
    DNS:api.example.com
    DNS:edge.api.example.com
    IP Address:203.0.113.10
~~~

If the client connects to **api.example.com**, it checks the matching DNS identity. If the client intentionally verifies **203.0.113.10** as an IP literal, a matching **iPAddress SAN** is required. Never treat a DNS SAN containing IP digits as a substitute for an `iPAddress` SAN.

### Does CN Still Matter?

Some legacy implementations fell back to Common Name when a certificate lacked DNS SANs. **Do not rely on CN fallback** when issuing new certificates. Modern deployments should mandate appropriate SANs, as TLS stacks and hostname verifiers may reject CN-only certificates or behave inconsistently.

**Do not write custom CN-checking code** while skipping SANs. The TLS provider's endpoint identification already handles subtle rules, and hand-rolled string parsing often introduces bugs in wildcards, encoding, or SAN types.

### One Certificate Can Cover Multiple Names

A load balancer can serve multiple hosts using a multi-SAN certificate or select certificates via SNI. A certificate only needs **one** valid identity matching the client's expected name under the verifier's rules; Subject CN need not mechanically match when SANs are right.

## 3. Matching Rules for DNS Names, Wildcards, and IP Literals

Hostname checks are not simple string equality.

| Expected Client Name | Example SAN | Expected Outcome |
| --- | --- | --- |
| api.example.com | DNS:api.example.com | Accepted if chain is trusted |
| API.EXAMPLE.COM | DNS:api.example.com | Generally matches; DNS is case-insensitive |
| api.example.com | DNS:other.example.com | Rejected |
| a.example.com | DNS:*.example.com | May match per verifier policy |
| a.b.example.com | DNS:*.example.com | Single-label wildcard must not span multiple labels |
| example.com | DNS:*.example.com | Does not match bare/apex domain |
| 203.0.113.10 | IP:203.0.113.10 | Accepted if chain is trusted |
| 203.0.113.10 | DNS:203.0.113.10 | Does not substitute for IP SAN |
| 203.0.113.10 | IP:203.0.113.11 | Rejected |
| localhost | DNS:localhost | Accepted in tests if chain is trusted |
| localhost | DNS:api.example.com | Rejected |

**Wildcards** have constraints per RFCs and provider implementations; typically they apply only to the leftmost label and never span more than one DNS label. Never write code trusting any string that `endsWith(".example.com")`: that can falsely match multi-level subdomains or spoofed suffixes.

### Internationalized Domain Names (IDN)

If users enter Unicode hostnames, canonicalize using proper IDNA rules so both TLS engine and certificate compare **A-labels (Punycode)**. Never arbitrarily lower-case Unicode and treat it as IDNA. During normalization, distinguish URL validation, DNS lookup, and certificate matching; the expected hostname must never be overwritten by a peer-supplied name.

### Port Is Not a SAN Identity

Standard TLS certificates verify DNS/IP hostnames, **not** specific TCP ports. The same hostname may run different services on different ports; applications must still enforce protocol, route, authority, and permission checks after TLS.

## 4. SNI and Hostname Verification Are Two Different Things

**Server Name Indication (SNI)** is information the client can send in TLS `ClientHello` to tell the server **which DNS name the client wants**, enabling virtual-host/certificate selection.

**Hostname verification** is the client-side check after receiving the server certificate, verifying the certificate matches the **expected name**.

~~~mermaid
sequenceDiagram
    participant C as Netty TLS Client
    participant S as TLS Server / LB
    C->>S: ClientHello + SNI=api.example.com
    S->>S: Select certificate for api.example.com
    S-->>C: Certificate + handshake messages
    C->>C: Validate trust chain and DNS SAN for api.example.com
    alt Valid certificate and matching name
        C-->>S: Complete handshake
        C->>S: Application data (HTTP/Netty protocol)
    else Untrusted certificate or mismatched name
        C--xS: Fail handshake, close; send no secrets
    end
~~~

| SNI | Hostname Verification |
| --- | --- |
| Client announces desired name to server | Client validates name in server certificate |
| Enables virtual hosting and certificate selection | Protects client from wrong-identity server |
| Not proof the server is legitimate | Binds trust chain to expected hostname |
| May be omitted when connecting by IP literal | Must still verify expected IP or DNS identity |
| Does not replace trust manager | Does not replace TLS encryption |

**Sending SNI alone is completely insufficient.** A server can ignore SNI, return the wrong certificate, or return an untrusted certificate. The client must still check both the certificate chain **and** the endpoint name.

## 5. Does SSLEngine Verify Hostnames by Default?

With Java's **JSSE `SSLEngine`**, do not assume creating an engine and running a TLS handshake automatically enables hostname verification for an arbitrary client. An `SSLEngine` can verify the chain via `TrustManager` while **not binding the expected DNS/IP name** to an endpoint check unless configured.

In Netty, `SslHandler` drives the handshake asynchronously, but **`SslHandler` does not decide the target hostname on the application's behalf**. Secure configuration requires:

1. A trusted trust manager (usually the default JVM truststore or a controlled private CA).
2. A client engine created with the expected **peerHost** and matching `peerPort`.
3. An appropriate endpoint identification algorithm, such as **HTTPS**, enabled **before the handshake**.
4. Correct SNI DNS name when using virtual hosting.
5. Fail-closed behavior when handshake, trust, or name verification fails.

### JSSE SSLParameters and the HTTPS Algorithm

~~~java
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

SSLEngine engine = sslHandler.engine();
SSLParameters params = engine.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(params);
~~~

**"HTTPS" here is the name of the endpoint identification algorithm provided by JSSE**, and does not require the client to send HTTP/1.1 data. For a custom TCP protocol over TLS requiring DNS/IP server verification, you can use an appropriate name-checking algorithm while verifying the contract with your TLS provider and application requirements.

Set these parameters **before the engine begins the handshake**. Never call `setEndpointIdentificationAlgorithm` after the handshake succeeds and claim the existing connection is verified.

### Running with Netty's OpenSSL Provider

Netty supports multiple SSL providers (JDK, OpenSSL via `netty-tcnative` depending on environment). Configuration and support for endpoint identification/SNI can vary by provider and version. The first example here **specifies `SslProvider.JDK`** so JSSE `SSLParameters` behavior is explicit. When switching to the OpenSSL provider, verify how hostname verification is configured and run real certificate-mismatch tests—never assume identical behavior across all providers.

## 6. Configuring a Netty Client to Verify Hostnames Properly

The following example uses **Netty 4.1.x + JDK SSL provider** to access a hypothetical HTTPS endpoint. In real deployments, replace **api.example.com** with a service DNS name backed by a valid certificate. The code does not trust arbitrary certificates; it defaults to the JVM's trust material.

### Client SslHandler with peerHost and Endpoint Identification

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.util.Collections;

public final class VerifiedHostnameHttpClient {
    private static final String EXPECTED_HOST = "api.example.com";
    private static final int PORT = 443;

    private static SslHandler createVerifiedHandler(
            SocketChannel channel, SslContext sslContext) {

        // Pass the application's EXPECTED DNS name, NOT a resolved IP.
        SslHandler tls = sslContext.newHandler(
            channel.alloc(), EXPECTED_HOST, PORT);

        SSLEngine engine = tls.engine();
        SSLParameters parameters = engine.getSSLParameters();

        // Bind hostname validation into the JSSE TLS handshake.
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        // DNS virtual hosting: SNI uses the same expected hostname.
        parameters.setServerNames(Collections.singletonList(
            new SNIHostName(EXPECTED_HOST)));

        // Apply parameters BEFORE adding SslHandler to the pipeline.
        engine.setSSLParameters(parameters);
        return tls;
    }

    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .build();  // Default JVM TrustManager.
        EventLoopGroup io = new NioEventLoopGroup();

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(io)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        SslHandler tls =
                            createVerifiedHandler(channel, sslContext);

                        channel.pipeline()
                            .addLast("tls", tls)
                            .addLast("http", new HttpClientCodec())
                            .addLast("httpAggregator",
                                new HttpObjectAggregator(1024 * 1024))
                            .addLast("response",
                                new SimpleChannelInboundHandler<FullHttpResponse>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            FullHttpResponse response) {

                                        System.out.println(
                                            "HTTP status: " + response.status());
                                        ctx.close();
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        System.err.println(
                                            "HTTP client error: "
                                            + cause.getClass().getSimpleName());
                                        ctx.close();
                                    }
                                });

                        // Never send secrets/requests before TLS handshake succeeds.
                        tls.handshakeFuture().addListener(future -> {
                            if (!future.isSuccess()) {
                                Throwable cause = future.cause();
                                System.err.println(
                                    "TLS handshake or hostname check failed: "
                                    + (cause == null ? "unknown"
                                        : cause.getClass().getSimpleName()));
                                channel.close();
                                return;
                            }
                            if (!channel.isActive()) {
                                return;
                            }

                            FullHttpRequest request = new DefaultFullHttpRequest(
                                HttpVersion.HTTP_1_1,
                                HttpMethod.GET, "/");
                            request.headers().set(
                                HttpHeaderNames.HOST, EXPECTED_HOST);
                            request.headers().set(
                                HttpHeaderNames.CONNECTION,
                                HttpHeaderValues.CLOSE);
                            HttpUtil.setContentLength(request, 0);

                            channel.writeAndFlush(request)
                                .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE);
                        });
                    }
                });

            // Wait only on the startup thread, never inside EventLoop callbacks.
            Channel channel =
                bootstrap.connect(EXPECTED_HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            io.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

**Essential security details in the code:**

- **`SslContextBuilder.forClient().build()`** uses default JVM trust material in this example, never `InsecureTrustManagerFactory`.
- **`sslContext.newHandler(alloc, EXPECTED_HOST, PORT)`** supplies peer host/port to the engine; never omit host arguments when creating the client handler.
- **`setEndpointIdentificationAlgorithm("HTTPS")`** enables endpoint identity validation during the JSSE handshake.
- **`SNIHostName(EXPECTED_HOST)`** helps virtual-hosting servers select the right certificate; SNI and hostname check use the same client-expected name.
- Parameters are applied **before the handler begins the handshake**.
- The HTTP request is written only after **`handshakeFuture` succeeds**.
- Handshake failure leads to **close**, with no plaintext HTTP fallback or verification bypass.
- The HTTP `Host` header is consistent with the expected TLS host; applications may apply distinct authority logic behind proxies, which must be defined deliberately.

In complex applications, avoid creating a new `SslContext` per connection. **`SslContext` is normally shared** per configuration/trust policy; **`SslHandler` and `SSLEngine` must be created per Channel**. When reloading CA/certificate policies, build a new context with clear lifecycle handling rather than mutating engines of already-handshaken connections.

### Why Use SSLParameters Instead of Inspecting Certificates After the Handshake?

Because the engine performs validation atomically as part of TLS authentication: if the name is invalid, the handshake is marked failed and application data is blocked. Inspecting Subject/CN manually after handshake completion easily misses SANs, wildcards, IP literals, and risks sending data before verification runs.

**Do not use** this pattern to verify hostnames:

~~~java
// WRONG: handshakeFuture success does NOT prove hostname
// if the engine has not enabled endpoint identification.
tls.handshakeFuture().addListener(f -> {
    if (f.isSuccess()) {
        sendPasswordImmediately();
    }
});
~~~

In the wrong example, `sendPasswordImmediately()` illustrates the logic bug: sending secrets without proof the engine was configured to verify identity.

## 7. ChannelPipeline Ordering and Verification Timing

TLS decrypts encrypted TLS records into plaintext bytes for downstream inbound handlers. On a Netty client, **`SslHandler` must generally precede the HTTP codec or custom protocol decoder**:

~~~text
TCP socket (ciphertext)
    |
    v
SslHandler
    |      TLS handshake + certificate chain + hostname check
    v
HttpClientCodec / FrameDecoder / ApplicationProtocolCodec
    |
    v
Application handler
~~~

On outbound writes, events travel in reverse: application bytes → protocol encoder → `SslHandler` → encrypted TLS records → socket.

### Safe Operating Sequence

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Ch as Netty Channel
    participant TLS as SslHandler
    participant S as Server
    App->>Ch: connect(expected DNS host)
    Ch->>TLS: newHandler(alloc, expectedHost, port)
    App->>TLS: SSLParameters endpointIdentification="HTTPS"
    Ch->>S: TCP connection established
    TLS->>S: TLS ClientHello (+ SNI if DNS)
    S-->>TLS: Server certificate + handshake
    TLS->>TLS: PKIX trust chain and endpoint identity
    alt Verification success
        TLS-->>App: handshakeFuture success
        App->>S: App data over TLS
    else Trust/name verification failure
        TLS-->>App: handshakeFuture failure
        App->>Ch: Close Channel; fail pending work
    end
~~~

These steps execute asynchronously on the EventLoop. You do not need and must not call **`handshakeFuture.sync()`** inside `ChannelInitializer`, `channelActive`, `channelRead`, or future listeners, because that very EventLoop must drive the handshake forward.

### Should `handshakeTimeout` Also Be Set?

Yes. A peer may accept a TCP connection and never complete the TLS handshake. Netty `SslHandler` supports **`setHandshakeTimeoutMillis(...)`**; choose a timeout suited to your environment's latency and SLAs:

~~~java
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedHost, 443);

tls.setHandshakeTimeoutMillis(10_000);

// SSLParameters HTTPS endpoint identification must be set before handshake.
SSLParameters parameters = tls.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
tls.engine().setSSLParameters(parameters);

channel.pipeline().addFirst("tls", tls);
~~~

The timeout bounds only **handshake duration**; it does not fix hostname mismatches and does not replace read timeouts or application deadlines. Never disable the handshake timeout to "work around" certificate errors.

## 8. TCP Connect by IP While TLS Identity Is a DNS Host

A system may intentionally connect to a specific IP address due to service discovery, private networking, or proxy routing, while the server certificate carries a DNS SAN for **api.example.com**.

Keep two concepts separate:

- **Transport address:** socket IP + port chosen for connecting.
- **TLS peer identity:** DNS/IP name the certificate must prove.

Example where TCP connects to IP **203.0.113.10**, while the required identity remains **api.example.com**:

~~~java
final String expectedHost = "api.example.com";
final int port = 443;
final java.net.InetSocketAddress socketAddress =
    new java.net.InetSocketAddress("203.0.113.10", port);

// Create SslHandler with the EXPECTED DNS name, NOT the socket IP.
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedHost, port);

SSLParameters params = tls.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
params.setServerNames(java.util.Collections.singletonList(
    new javax.net.ssl.SNIHostName(expectedHost)));
tls.engine().setSSLParameters(params);

// Bootstrap.connect(socketAddress) determines the transport IP.
// Hostname verification still validates api.example.com.
~~~

This is an **illustrative snippet inside `ChannelInitializer`**; **`channel`** and **`sslContext`** are provided by the client configuration. IP 203.0.113.10 is a documentation address, not an endpoint for live testing.

**Never pass the resolved IP as `peerHost`** if the certificate carries only a DNS SAN for `api.example.com`, as the verifier will check for an IP SAN and reject. Conversely, do not verify `api.example.com` if configuration genuinely intends to contact a service identified by a distinct IP without DNS binding.

### When the Expected Identity Truly Is an IP Literal

If a user accesses an HTTPS URL by IP literal and wants to verify **that IP**, the certificate needs a matching `iPAddress` SAN. On the IP-literal path:

~~~java
String expectedIp = "192.0.2.10";
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedIp, 443);

SSLParameters params = tls.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
// Do not force SNIHostName for an IP literal string.
tls.engine().setSSLParameters(params);
~~~

Do not call **`new SNIHostName(expectedIp)`** for an IP literal. The SNI `host_name` extension identifies DNS hosts; many TLS stacks intentionally omit SNI when the target is an IP address. That **does not** mean skipping hostname/IP verification: the engine must still check the certificate against the IP SAN.

## 9. Truststore and Hostname Verification Must Coexist

A Netty client configuration may need to trust an internal CA rather than relying solely on public CAs. Load the appropriate CA/truststore or pinned certificates per policy, while keeping endpoint identification enabled.

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import java.io.File;

SslContext clientTls = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("config/trust/internal-ca.pem"))
    .build();

// Then create handler with peerHost, enabling HTTPS endpoint identification
// as in section 6 before the handshake.
~~~

**The CA file is illustrative**; real systems must verify file permissions, rotation, full chains, and trust anchor policies. If configuring `trustManager` to point to a private CA set, do not assume it automatically merges all system CAs; trust policy merging must be designed intentionally.

### Pitfall: Trusting a Certificate While Ignoring Identity

Suppose in a test, the client is configured to trust the certificate of **service-a.example.test**. If it accidentally connects to `service-b.example.test` and both hold trusted certificates, without hostname verification the client will still accept the wrong target.

Even when pinning an exact leaf certificate, **hostname verification remains the service-identity contract by DNS/IP** if the application intends to bind that identity. Certificates/keys can be reused across hosts; pinning and hostname verification address partially distinct risks.

### Severe Pitfall: InsecureTrustManagerFactory

~~~java
// NEVER use in production:
SslContext unsafe = SslContextBuilder.forClient()
    .trustManager(
        io.netty.handler.ssl.util.InsecureTrustManagerFactory.INSTANCE)
    .build();
~~~

This trust manager **accepts untrusted certificates**. Even if endpoint identification is enabled in a provider, disabling chain validation undermines one of TLS's core guarantees. Never use it to "fix" self-signed certs, missing CAs, or cert mismatches. The right fix is issuing certificates with proper SANs and configuring accurate trust anchors.

## 10. Testing Hostname Mismatch Must Be Isolated from Trust Chain Errors

A test using an untrusted certificate is **insufficient** to prove hostname verification works. If the client already rejects at the PKIX step, disabling the hostname check could still leave the test failing. A proper test requires a **certificate trusted by the client**, where the DNS/IP name **does not match the client's expected name**.

| Scenario | Trust Chain | Hostname | Required Outcome |
| --- | --- | --- | --- |
| Cert has matching SAN and is trusted | PASS | PASS | Handshake succeeds |
| Cert is trusted, but DNS name is wrong | PASS | FAIL | Handshake fails |
| Cert is untrusted, even though SAN matches | FAIL | PASS | Handshake fails |
| Cert expired, even though name matches | FAIL | PASS | Handshake fails |
| DNS SAN matches, connect by IP and **verify IP** | PASS | FAIL if missing iPAddress SAN | Handshake fails |
| DNS SAN matches, TCP connect by IP but **verify DNS** | PASS | PASS | May succeed if server serves matching cert |
| Server ignores SNI and returns cert for another host | PASS or FAIL | FAIL | Must not bypass |
| Engine has peerHost but endpoint check is disabled | May PASS | **Not guaranteed** | Configuration test must catch the gap |

### Golden Rule of Negative Testing

**Use the exact same valid certificate trusted by the client**, changing only **`expectedHost`**. If hostname verification is truly enabled, the right host succeeds and the wrong host fails.

Ideally use a certificate fixture with **SAN `DNS:service.example.test`**, not CN alone. When using a self-signed certificate in tests, pass that certificate into the test trust manager as a trust anchor. This is **not** trust-all: the client trusts only that specific test material.

## 11. Preparing a Fixture with DNS SAN for Testing

Temporary keys/certs can be generated with OpenSSL in a **temporary build/test directory**, keeping real environment private keys out of tests. Example run from a created test fixture folder:

~~~bash
openssl req -x509 -newkey rsa:2048 -sha256 \
  -nodes \
  -keyout service-key.pem \
  -out service-cert.pem \
  -days 30 \
  -subj "/CN=service.example.test" \
  -addext "subjectAltName=DNS:service.example.test"
~~~

After generation, inspect the SAN:

~~~bash
openssl x509 -in service-cert.pem -noout -text
~~~

The certificate output must display **X509v3 Subject Alternative Name** containing **DNS:service.example.test**. Keep in mind:
- The command requires a reasonably modern OpenSSL supporting **`-addext`**.
- Trailing backslashes are Unix shell syntax; in PowerShell, write on a single line or use appropriate line continuation.
- Private keys are strictly for tests; never commit them to source control, distribute them, or use them in production.
- The certificate is valid for only 30 days; CI must regenerate fixtures periodically or generate dynamic certificates per test run.
- When testing TLS 1.3, selected keys/ciphers/protocols must match the Java and Netty versions running.

For IP SAN tests, create a **separate** fixture carrying an IP-type SAN (e.g., `IP:192.0.2.10`). Do not simulate an IP SAN with `DNS:192.0.2.10`.

## 12. JUnit 5: TLS Handshake Over Netty LocalChannel

The example below uses **`LocalServerChannel`/`LocalChannel`** to exchange TLS records between client and server in the same process without binding a real TCP port. The focus is verifying that **`SSLEngine` and `SslHandler` genuinely perform the handshake**, rather than merely asserting a configuration field.

Assume two test fixtures exist in temporary test directory **build/test-tls/**:
- **`service-cert.pem`**: self-signed certificate with SAN `DNS:service.example.test`.
- **`service-key.pem`**: matching private key.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.DefaultEventLoopGroup;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.local.LocalAddress;
import io.netty.channel.local.LocalChannel;
import io.netty.channel.local.LocalServerChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import org.junit.jupiter.api.Test;

import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.io.File;
import java.util.Collections;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class NettyHostnameVerificationTest {
    private static final String CORRECT_HOST = "service.example.test";

    private static final File CERT =
        new File("build/test-tls/service-cert.pem");
    private static final File KEY =
        new File("build/test-tls/service-key.pem");

    private static SslContext serverContext() throws Exception {
        return SslContextBuilder.forServer(CERT, KEY)
            .sslProvider(SslProvider.JDK)
            .build();
    }

    private static SslContext trustedClientContext() throws Exception {
        // Trust only the controlled test cert/anchor, NEVER trust-all.
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(CERT)
            .build();
    }

    private static boolean doHandshake(
            String expectedHost,
            SslContext serverTls,
            SslContext clientTls) throws Exception {

        EventLoopGroup loops = new DefaultEventLoopGroup(2);
        Channel serverChannel = null;
        Channel clientChannel = null;
        AtomicReference<SslHandler> clientHandler = new AtomicReference<>();

        try {
            LocalAddress address =
                new LocalAddress("tls-test-" + UUID.randomUUID());

            serverChannel = new ServerBootstrap()
                .group(loops)
                .channel(LocalServerChannel.class)
                .childHandler(new ChannelInitializer<LocalChannel>() {
                    @Override
                    protected void initChannel(LocalChannel channel) {
                        channel.pipeline().addLast(
                            "tls", serverTls.newHandler(channel.alloc()));
                    }
                })
                .bind(address).sync().channel();

            clientChannel = new Bootstrap()
                .group(loops)
                .channel(LocalChannel.class)
                .handler(new ChannelInitializer<LocalChannel>() {
                    @Override
                    protected void initChannel(LocalChannel channel) {
                        SslHandler tls = clientTls.newHandler(
                            channel.alloc(), expectedHost, 443);

                        SSLParameters parameters =
                            tls.engine().getSSLParameters();
                        parameters.setEndpointIdentificationAlgorithm("HTTPS");
                        // IP literal test must not send SNIHostName(IP).
                        if (!"192.0.2.10".equals(expectedHost)) {
                            parameters.setServerNames(
                                Collections.singletonList(
                                    new SNIHostName(expectedHost)));
                        }
                        tls.engine().setSSLParameters(parameters);

                        clientHandler.set(tls);
                        channel.pipeline().addLast("tls", tls);
                    }
                })
                .connect(address).sync().channel();

            SslHandler tls = clientHandler.get();
            assertNotNull(tls);
            assertTrue(
                tls.handshakeFuture().await(10, TimeUnit.SECONDS),
                "TLS handshake must finish within test deadline");

            return tls.handshakeFuture().isSuccess();
        } finally {
            if (clientChannel != null) {
                clientChannel.close().syncUninterruptibly();
            }
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }
            loops.shutdownGracefully().syncUninterruptibly();
        }
    }

    @Test
    void trustedCertWithMatchingDnsSanSucceeds() throws Exception {
        assertTrue(doHandshake(
            CORRECT_HOST, serverContext(), trustedClientContext()));
    }

    @Test
    void trustedCertWithWrongDnsNameFails() throws Exception {
        assertFalse(doHandshake(
            "wrong.example.test",
            serverContext(),
            trustedClientContext()));
    }

    @Test
    void dnsOnlyCertDoesNotAuthorizeIpLiteralName() throws Exception {
        assertFalse(doHandshake(
            "192.0.2.10",
            serverContext(),
            trustedClientContext()));
    }
}
~~~

**Test notes:** The two tests with different expected DNS names set matching SNI. The demo server serves one fixed certificate regardless of client SNI, so the failure in the wrong-hostname test comes from **client endpoint verification**. To test SNI routing of a virtual-hosting server, configure the server with multiple certificates and assert certificate selection separately.

In **`doHandshake`**, the IP literal case skips attaching `SNIHostName(IP)` because SNI is a DNS extension, not an IP SAN. Comparing literal **`192.0.2.10`** serves only this test case; production code requires a verified DNS/IP classifier handling both IPv4 and IPv6.

### Why Might the Positive Test Fail If the Certificate Contains Only CN?

Because the provider or configuration may reject certificates lacking a DNS SAN. In tests, use **explicit SAN fixtures**. Never fix a failing test by disabling endpoint identification or using trust-all; fix the fixture or trust policy.

### Never Call await Inside an EventLoop

**`handshakeFuture().await(...)`** runs here on the **JUnit test thread**, not an EventLoop callback. In real applications, use asynchronous listeners/callbacks as in section 6. Blocking an EventLoop waiting on the handshake will deadlock or spike tail latency severely.

## 13. Configurations That Look Right Yet Fail to Protect Identity

### Mistake A: Creating the Handler Without Passing peerHost

~~~java
// Missing expected peer host/port:
SslHandler handler = sslContext.newHandler(channel.alloc());

// Then relying solely on handshakeFuture success.
~~~

Without passing expected hostname info into the engine and enabling proper endpoint identification, the client may validate the chain yet **have no basis to verify the server's hostname**. Some providers may error when `peerHost` is absent; never rely on accidental behavior of one implementation as a security policy.

**Correct:** pass the expected endpoint name to the **`peerHost, peerPort`** overload, enable endpoint identification before the handshake, and test mismatches.

### Mistake B: Sending Only SNI

~~~java
SSLParameters params = engine.getSSLParameters();
params.setServerNames(Collections.singletonList(
    new SNIHostName("api.example.com")));
engine.setSSLParameters(params);
// Missing setEndpointIdentificationAlgorithm("HTTPS").
~~~

SNI helps the server pick a certificate; it does not force the client to check it. A server can return a certificate for a different name; if the chain is trusted and hostname verification is off, the handshake can still succeed.

### Mistake C: Taking the Hostname from the Certificate or Peer HTTP Host

~~~text
Do NOT do:
  receivedCert.getSubjectCN() -> expectedHost
  serverResponse.header("Host") -> expectedHost
  reverseDns(serverIp) -> expectedHost

Do:
  configuredServiceAuthority -> expectedHost
  trusted URL authority       -> expectedHost
  authenticated service discovery -> expectedHost
~~~

If the client takes the expected name from the very certificate being checked, the comparison proves itself and becomes meaningless. The expected name must come from an independent source.

### Mistake D: Disabling Hostname Verification When Using an Internal CA

Internal TLS still requires:
- A governed internal CA.
- DNS SANs matching service names.
- Endpoint identification enabled on clients.
- Testing for rotation, SANs, expiry, and certificate chains.
- Clear policies for service discovery, sidecars, and proxies.

Running inside a private network does not make connecting to the wrong server safe.

### Mistake E: Ignoring Handshake Failure and Retrying Over an Insecure Path

~~~text
TLS failure: No subject alternative DNS name matching api.example.com
    |
    +-- WRONG: retry with trust-all
    +-- WRONG: retry with endpoint identification disabled
    +-- WRONG: fall back from TLS to plaintext
    |
    +-- RIGHT: fail request, close Channel,
               record safe metrics/diagnostics, and fix cert/config
~~~

Retrying against a **different** endpoint must still preserve the expected service identity. If DNS returns multiple IPs, every TLS connection to those IPs must present a valid certificate for the expected hostname.

## 14. Distinguishing Handshake, Hostname, Trust, and TLS Protocol Errors

A TLS connection failure has multiple possible causes. Not every **`SSLHandshakeException`** is a hostname mismatch.

| Indicator | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| Handshake future failure, certificate path error | Untrusted CA, missing chain, expired cert | Check truststore, chain, and validity |
| Handshake future failure, name mismatch | Missing SAN or mismatch with `expectedHost` | Check `expectedHost`, DNS/IP SANs, and SNI |
| TLS alert `handshake_failure` | No shared cipher/protocol or server policy | Check TLS versions/ciphers/client auth |
| No valid SNI virtual host | Server picked wrong cert or SNI routing mismatch | Compare SNI, DNS routing, and LB config |
| Handshake timeout | Slow server, firewall, packet loss, DoS | Check network, latency, timeouts/connection limits |
| Client rejects new cert after rotation | CA/chain not rolled out yet | Sync trust anchors and certificate rotation |
| Fails only when connecting by IP | `peerHost` changed to IP or missing IP SAN | Separate TCP address from TLS expected identity |
| Fails when switching JDK/OpenSSL provider | Different SAN/IDN/wildcard/config policies | Run test matrix across target providers/versions |

**Extracting the error:** inspect **`SslHandler.handshakeFuture().cause()`**, walking the cause chain if needed to classify **`SSLHandshakeException`**, **`CertificateException`**, verifier hostname mismatches, or timeouts broadly. Exact message strings vary by JVM, TLS provider, and version; never parse a single string as security logic.

~~~java
tls.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // Here the engine was already configured to verify hostname before handshake.
        onTlsReady(channel);
        return;
    }

    Throwable cause = future.cause();
    String kind =
        cause == null ? "unknown" : cause.getClass().getSimpleName();

    // Never log raw secrets, truststore passwords, request bodies...
    logger.warn("TLS handshake rejected: peer={}, type={}",
        expectedHost, kind);

    failPendingRequests(cause);
    channel.close();
});
~~~

**`onTlsReady`**, **`failPendingRequests`**, and **`logger`** are application placeholders in this handler pseudocode, not built-in Netty APIs. **Never log secret keys or raw certificate/private key contents** for debugging. In systems with multiple pending requests, failing them must be idempotent; do not retain `Channel`/`Promise` references after closing.

### TLS Failure Is Not HTTP 400/500

The TLS handshake occurs **before HTTP application data**. If hostname validation fails, do not try to send an HTTP request and wait for an HTTP response. The client should return a **TLS identity verification** error to the caller with a safe classification code, rather than misrepresenting it as a server-returned HTTP status.

## 15. Session Resumption and Connection Reuse

When connections are reused via pooling or TLS session resumption, the client must still bind sessions to the exact **peer identity** and trust policy.

### Connection Pooling

A Channel verified for **api.example.com** is not automatically valid for **other.example.com**. For HTTP/1.1, connection pools are normally partitioned by scheme/host/port and trust/authentication policy. If a proxy or client uses connection coalescing, strict rules must confirm the certificate covers every authority involved.

Never dispatch a request carrying a different Host/authority onto a connection verified for a previous hostname without understanding protocol semantics and security boundaries.

### TLS Session Resumption

TLS can reuse state from a prior handshake, but **the session cache does not let clients bypass endpoint identity bindings**. Supply the right `peerHost` and consistent trust/verification settings across connections so the provider handles resumption consistently with TLS policy.

When rotating certificates or trust anchors:
- Assess the impact on active open connections.
- Determine when new connections pick up the new context.
- Test hostname mismatches with both **full handshakes and resumed sessions** if supported by the provider.
- Never assume reloading a truststore immediately re-validates established connections.

### Certificate Rotation

A new certificate must cover **the same `expectedHost`** or a new name validly configured on clients. If a service migrates to a different domain, update certificate SANs, SNI/authority, DNS/service discovery, and policy together—never bypass hostname verification during the transition.

## 16. Proxies, Load Balancers, and Service Meshes

TLS can terminate at multiple points, each with its own verification target.

### HTTPS Through an HTTP CONNECT Proxy

~~~text
Client                  HTTP proxy                 Origin server
  |-- TCP connect ---------->|                           |
  |-- CONNECT api:443 ------>|                           |
  |<--- 200 Tunnel ----------|                           |
  |======== TLS through proxy ==========================>|
  | SNI=api.example.com / verify cert for api.example.com|
  |================ encrypted application data =========>|
~~~

Once the CONNECT tunnel is established, the TLS client must verify the **origin server name**, not the proxy's DNS name or IP. If connecting to the proxy itself over TLS (an HTTPS proxy), that is a **separate TLS layer** requiring verification of the **proxy identity** before establishing the tunnel and the inner **origin TLS**.

Never pass the **proxy hostname** as `peerHost` of the origin `SslHandler` simply because the TCP socket points at the proxy.

### Load Balancer TLS Termination

When TLS terminates at an LB, the client verifies the **LB's certificate for the public service name**. The LB → backend hop may require TLS and an independent identity policy separate from the client's. A verified client → LB connection does not prove an individual backend holds a valid identity.

### Service Mesh or Sidecar

If a sidecar handles TLS on the application's behalf, verify **which endpoint enforces identity verification** and which identity is checked (DNS SAN, URI SAN, SPIFFE ID...). Do not assume JSSE's `HTTPS` `SSLParameters` suit a mesh using URI identities. Each layer must follow its own protocol identity specification.

## 17. Every Request Must Flow Through Verified TLS Configuration

An application may have several code paths: standard HTTP requests, WebSocket Upgrades, custom TCP protocols, database connections, gRPC, health checks, or long-lived pushes. If each path creates `SslHandler` differently, one path can easily omit hostname verification.

### Shared Factory for DNS-Based Connections

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.util.Collections;

final class VerifiedTlsHandlers {
    private VerifiedTlsHandlers() {
    }

    static SslHandler forDns(
            SslContext context,
            ByteBufAllocator allocator,
            String expectedDnsHost,
            int port) {

        if (expectedDnsHost == null ||
                expectedDnsHost.isEmpty() ||
                port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid TLS target");
        }

        // expectedDnsHost must already be normalized and validated as a DNS name
        // by service config/URL parser with an explicit policy.
        SslHandler handler =
            context.newHandler(allocator, expectedDnsHost, port);

        SSLParameters parameters =
            handler.engine().getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        parameters.setServerNames(
            Collections.singletonList(new SNIHostName(expectedDnsHost)));
        handler.engine().setSSLParameters(parameters);

        return handler;
    }
}
~~~

**This is a DNS-name factory** and does not accept IP literals or full URIs. The application URL parser must split scheme/host/port, validate domains, handle IDNA/A-labels, block arbitrary user-controlled hostnames on SSRF-sensitive paths, and preserve trusted authorities. Never pass a full `"https://api.example.com/path"` string as `peerHost`.

### Checking the Invariant Before Adding to the Pipeline

~~~java
SslHandler tls = VerifiedTlsHandlers.forDns(
    sslContext, channel.alloc(), "api.example.com", 443);

if (!"HTTPS".equals(
        tls.engine().getSSLParameters()
            .getEndpointIdentificationAlgorithm())) {
    throw new IllegalStateException("Hostname verification not configured");
}

channel.pipeline().addFirst("tls", tls);
~~~

This assertion catches misconfiguration, yet **does not replace handshake mismatch tests**: it proves only that the parameter was set, not that the provider validates SANs in every scenario.

## 18. HTTP, WebSocket, gRPC, and Custom TCP: The Same Principle

Hostname verification is the responsibility of the **TLS client endpoint**, not tied to a single application codec. Whether you run HTTP/1.1, HTTP/2, WebSocket, or a custom binary protocol after the handshake, **peer identity must still be verified before sending sensitive application data**.

| Protocol Above TLS | Hostname Verification Point |
| --- | --- |
| HTTPS/HTTP/1.1 | `SslHandler` sits before `HttpClientCodec` |
| HTTP/2 over TLS | `SslHandler` verifies hostname; ALPN picks HTTP/2 after/during handshake |
| Secure WebSocket (`wss://`) | TLS verifies hostname before sending HTTP Upgrade |
| Custom TCP protocol | `SslHandler` precedes frame decoders/encoders and application handlers |
| gRPC over Netty | TLS transport must verify target authority per gRPC/client policy |
| Database driver over Netty | TLS endpoint verification against configured service name |

### Example: `wss://`

Suppose a client connects to **`wss://chat.example.com/ws`**:
1. The URL is parsed into scheme=`wss`, DNS host=`chat.example.com`, default port=443.
2. Create `SslHandler` with **`peerHost=chat.example.com`**.
3. Enable **HTTPS endpoint identification** and SNI=`chat.example.com` before the handshake.
4. Once TLS succeeds, send HTTP Upgrade over TLS.
5. Send WebSocket Text/Binary frames only after `101 Switching Protocols`.

**A successful WebSocket handshake does not prove hostname verification ran** if the TLS client was misconfigured. An HTTP `101` response only proves the communicating peer switched protocols, not that server identity was validated.

### ALPN Is Not Hostname Verification

**Application-Layer Protocol Negotiation (ALPN)** lets client and server agree on protocols such as `h2` or `http/1.1` inside TLS. ALPN does not verify DNS SANs and cannot replace `TrustManager`/HTTPS endpoint identification. A client can negotiate ALPN `h2` with a **wrong-hostname** server if endpoint checks are off.

## 19. IPv6, IDN, Trailing Dots, and Hostname Normalization

The name passed to `peerHost` must be a **normalized and validated identity**, not an arbitrary string. Edge cases to test:

| Input in URL/Config | Identity to Process |
| --- | --- |
| api.example.com | DNS name as-is |
| API.EXAMPLE.COM | DNS case normalization per verifier |
| api.example.com. | DNS trailing dot: consistent policy, test provider |
| Unicode IDN | Convert to A-label per accepted IDNA |
| 192.0.2.10 | IP literal; certificate needs IP SAN |
| [2001:db8::10] | IPv6 URL literal; engine uses IP literal without URL brackets |
| https://api.example.com:443/path | Parse URL to extract **host**, never pass full URL to `peerHost` |
| user-controlled host | Allow only under outbound/SSRF policy, never trust blindly |

Specifically for **IPv6**:
- Brackets **`[ ]`** are URL authority syntax separating IP colons from the port.
- Never pass a bracketed URL authority or port into TLS `peerHost` when the API expects a bare hostname/IP.
- An IPv6 `iPAddress` SAN must match the IP address per verifier/PKIX rules; never substitute a DNS SAN containing an IPv6 string.
- Never create `SNIHostName` from an IPv6 literal.

Do not normalize with a quick regex or untested chain of `replace()` calls. Internationalized names and wildcards have subtle security rules; use trusted parsers and hostname verifiers, and write tests for canonicalization.

### User-Supplied Hostnames and SSRF

If a client lets users enter target URLs:
- Validate schemes enforcing TLS when required by business rules.
- Maintain a host/domain/port allowlist or trusted egress rules.
- Validate both DNS resolution/IP routes and the final connection to prevent DNS rebinding/redirects into internal networks where that is a security boundary.
- After a redirect, recalculate `expectedHost` from **the approved redirect target**, never from an arbitrary certificate Subject.
- Never disable TLS verification to accommodate dynamic hosts.
- Separate **authorization to call a host** from **verifying that host's TLS identity**; the two controls complement each other.

## 20. Mutual TLS (mTLS) Does Not Skip Client-Side Hostname Checks

In mTLS, **both sides use certificates**. Yet the two verification flows remain independent:

~~~text
Server certificate
    -> Client checks trust chain
    -> Client checks server DNS/IP SAN against expectedHost

Client certificate
    -> Server checks trust chain and client identity/policy
    -> Server determines client access permissions
~~~

A Netty client can also configure **`keyManager(clientCert, clientKey)`** to present a client certificate when required by the server:

~~~java
SslContext context = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(clientCertificateFile, clientPrivateKeyFile)
    .trustManager(approvedServerCaFile)
    .build();

// Still requires peerHost + HTTPS endpoint identification
// when creating SslHandler to verify the SERVER.
~~~

File variables in this snippet represent application configuration, not default API names. Never treat a client certificate as proof the server's identity is valid. Even if the server accepts the mTLS client certificate, the client can still talk to the wrong server if hostname verification is omitted.

For systems using URI SAN/SPIFFE instead of DNS/IP, design an identity verifier aligned with the mesh standard; **the HTTPS hostname check algorithm does not automatically validate URI SANs under SPIFFE policy**.

## 21. Test Matrix to Run Before Release

A meaningful test suite must include independent **positive cases, trust failures, and identity failures**.

| ID | Test | Expected Outcome |
| --- | --- | --- |
| T01 | Trusted chain + matching DNS SAN | Succeeds |
| T02 | Trusted chain + wrong DNS SAN | **Hostname verification fails** |
| T03 | Matching DNS SAN + untrusted CA | Chain validation fails |
| T04 | Expired cert even with matching DNS SAN | Fails |
| T05 | Valid-name cert not yet valid | Fails |
| T06 | DNS-only cert, expected IP literal | Fails when `iPAddress` SAN is missing |
| T07 | Matching IP SAN, expected IP literal | Succeeds if chain is trusted |
| T08 | Matching DNS SAN, connect to another IP via routing | Succeeds only if server at that IP presents valid cert for DNS |
| T09 | Single-label wildcard match | Per verifier/provider policy |
| T10 | Wildcard attempting two labels or apex | Fails |
| T11 | SNI matches `expectedHost`, server returns wrong cert | Fails |
| T12 | Trust-all accidentally configured | Static/security tests must catch; never deploy |
| T13 | SNI configured only, missing endpoint identification | Policy test must fail |
| T14 | `peerHost` omitted when creating SSL handler | Policy test must fail |
| T15 | Handshake timeout / peer returns no TLS records | Future fails; Channel closes; cleanup runs |
| T16 | TCP connect succeeds, TLS name fails | Application request is never sent |
| T17 | Many concurrent Channels | Never share `SSLEngine`/`SslHandler` across Channels |
| T18 | Switching from JDK to OpenSSL provider | Re-run T01–T16 on exact target provider/version |
| T19 | Certificate rotation | New connections use valid trust config, name still verified |
| T20 | Redirect or CONNECT proxy | Verify exact origin hostname per hop |

### Adding Engine Invariant Tests

~~~java
SslHandler tls = VerifiedTlsHandlers.forDns(
    context, allocator, "service.example.test", 443);

assertEquals("service.example.test", tls.engine().getPeerHost());
assertEquals("HTTPS",
    tls.engine().getSSLParameters()
        .getEndpointIdentificationAlgorithm());
~~~

This is a useful configuration test, serving only as **defense in depth**. It cannot replace real TLS handshake tests T01/T02 with trusted certificates and matching/mismatched names.

### Do Not Test Hostnames Merely via `isSuccess`

A test asserting "`SslHandler.handshakeFuture` succeeds with a trusted certificate" can pass even when endpoint identification is disabled. Always test the case where the cert **is trusted yet the name is wrong** and assert failure. That is the core regression test of this lesson.

## 22. Runbook When Hostname Verification Fails

When a production TLS client reports a hostname mismatch, never react by disabling checks. Investigate systematically:

1. **Identify `expectedHost`** passed into `SslContext.newHandler`. Is it the configured DNS service name?
2. **Identify transport target:** which DNS/IP was chosen; is there a CONNECT proxy, sidecar, or load balancer in between?
3. **Confirm SNI:** did the client send the right DNS name if the server uses virtual hosting?
4. **Inspect the certificate chain actually served** at that endpoint and moment; one LB instance may still hold an old cert.
5. **Check DNS/IP SANs:** does the expected name appear in the certificate with the right SAN type?
6. **Check truststore:** does the chain reach an allowed trust anchor, and is the certificate within validity?
7. **Check `SSLParameters` before handshake:** was endpoint identification enabled?
8. **Check provider:** JDK or OpenSSL, which Netty/JDK version, do T01/T02 pass?
9. **Check deployment:** do servers/proxies return different certificates by SNI, port, IP, or timing?
10. **Fix the certificate/config/route**, then retest both matching and mismatching cases; never bypass.

### Checking an Endpoint with OpenSSL from the Terminal

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error
~~~

Depending on your shell, write on one line or use appropriate line continuation. This command connects TLS, sends SNI, asks OpenSSL to verify the hostname, and exits with an error if certificate verification fails.

**This is strictly a diagnostic tool.** OpenSSL CLI's truststore, chain handling, and provider can differ from the JVM. OpenSSL succeeding does not prove the application's `SSLEngine` **enabled endpoint verification**. If OpenSSL fails while Netty succeeds, inspect both trust policies and whether hostname verification is disabled.

### Viewing SANs on a Certificate File

~~~bash
openssl x509 -in server-cert.pem -noout -text
~~~

Inspect **X509v3 Subject Alternative Name** and compare against the expected DNS/IP identity, not just Subject CN. With SNI, an endpoint may return different certificates depending on the `ClientHello` DNS name.

### JSSE Debugging in Controlled Environments

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

TLS debug output can generate high log volume and expose sensitive metadata about peers and certificates. Enable only under control, for limited durations, and protect log storage. Never leave this mode enabled as default logging across thousands of Channels.

## 23. Monitoring, Alerting, and Recovery Policy

| Metric / Log Field | Meaning |
| --- | --- |
| **`tls_handshake_success_total`** | Count of successful TLS connections |
| **`tls_handshake_failure_total`** | Failed handshakes, categorized by cause |
| **`tls_identity_mismatch_total`** | Identified DNS/IP SAN mismatches |
| **`tls_untrusted_certificate_total`** | Untrusted chains |
| **`tls_handshake_timeout_total`** | Handshakes exceeding deadline |
| **`tls_peer_host`** | Normalized `expectedHost` (watch cardinality) |
| **`tls_provider`** | JDK or OpenSSL |
| **`tls_protocol_version`** | `TLSv1.2`/`TLSv1.3` per policy |
| **`tls_handshake_duration_ms`** | Handshake latency |
| **`tls_client_pending_requests`** | Requests/Promises waiting on TLS/app ready |
| **`tls_connection_close_reason`** | Normal cleanup, identity fail, timeout... |

Never put arbitrary user-supplied hosts directly into unbounded-cardinality metric labels. Use defined service IDs/routes or bounded logging for peer names. Never log private keys, truststore passwords, or application payloads.

### Reaction on Verification Failure

~~~text
hostname mismatch / untrusted chain
        |
        v
mark handshake failure
        |
        +--> Fail pending application requests
        +--> Release queued ByteBuf / reservations
        +--> Cancel timers, close Channel
        +--> Increment appropriate metrics
        +--> Alert certificate/config owner if threshold exceeded
        |
        X NEVER retry with trust-all or plaintext
~~~

When retrying on transient network errors, every attempt must **preserve security requirements**: `expectedHost`, endpoint verification, trust policy, and TLS versions. Switching backend IPs can be valid when the certificate still matches the service DNS name; changing `expectedHost` arbitrarily to pass validation is wrong.

### Concurrent Connections

Handshakes consume CPU, memory, and native/OpenSSL resources. Bound connection attempts, pending handshakes, handshake timeouts, and queues. Never perform synchronous certificate parsing or truststore reloads on the EventLoop per connection.

## 24. Edge Cases Not to Overlook

### Pinned Certificate with Wrong Name

A pinned certificate may be reused across multiple services. When policy requires a specific endpoint identity, verify SAN/hostname **alongside** pinning. Certificate/public-key pinning does not automatically replace hostname-based service authorization.

### Wildcard Certificates

Rely on the TLS provider's hostname verifier for matching; never hand-roll `String.endsWith()`. Test apex domains, multi-level subdomains, and look-alike names.

### Private Names in Kubernetes

Clients may call services by FQDN such as **orders.ns.svc.cluster.local**, short name **orders**, or service-discovery rewritten names. Certificates must carry SANs matching **the exact name the client verifies**, not just a pod hostname. Align service identity consistently across DNS, certificate issuance, and client configuration.

### SNI Omitted When Target Is an IP

Virtual-hosting servers may return a default certificate when `ClientHello` lacks SNI. If expected identity is an IP, the cert needs a matching IP SAN; if expected identity is a DNS name despite connecting TCP by IP, create the client `SslHandler` with that DNS name. Never force `SNIHostName(IP)`.

### Right SAN Yet Wrong CA

A hostname match does not prove the CA is trusted. The client must still validate the chain, validity dates, usage constraints, and trust policy. Never use a custom hostname verifier to bypass certificate chain validation.

### Right CA Yet Wrong SAN

This is the core negative test. If the client accepts it, investigate whether endpoint identification was enabled, whether `peerHost` was right, and whether the provider enforces that algorithm.

### Revocation and Certificate Policy

Hostname verification **does not** prove a certificate has not been revoked. High-assurance systems must also design revocation policies (OCSP/CRL), trust anchor governance, key usage/EKU enforcement, and organizational certificate rotation. Never equate a SAN check with full X.509 validation.

## 25. Pre-Production Checklist for Netty TLS Clients

1. Is **`expected hostname/IP identity`** sourced from trusted, controlled configuration/URLs?
2. Does `SslContext` use a valid `TrustManager` and never `InsecureTrustManagerFactory`?
3. Are **`peerHost + peerPort`** passed when creating the client `SslHandler`?
4. Is **`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`** or provider equivalent enabled?
5. Are these parameters set **before the handshake**?
6. For DNS virtual hosting, does SNI use the same expected DNS host?
7. For IP literals, is **`iPAddress` SAN** verified and `SNIHostName(IP)` avoided?
8. Is `expectedHost` never taken from certificates or server-supplied responses?
9. Does `SslHandler` sit ahead of application decoders?
10. Does the application send requests/secrets only after `handshakeFuture` succeeds with identity checks enabled?
11. Does the client fail closed on hostname mismatch, trust failure, or handshake timeout?
12. Are plaintext fallbacks, trust-all, and disabling hostname checks absent from retries?
13. Are TCP address and TLS identity separated when connecting by IP or through proxies?
14. Are both **trusted cert + wrong SAN** and **trusted cert + matching SAN** tested?
15. Is **untrusted CA + matching SAN** tested to isolate path validation?
16. Are DNS wildcards, IDNs, IPv4, IPv6, and SAN types tested if supported by the application?
17. Are JDK/OpenSSL providers tested on the exact Netty/JDK versions deployed?
18. Are truststore/cert rotation and session resumption policies defined?
19. Are connection pools partitioned by authority/trust policy to prevent reuse across hostnames?
20. Are pending Futures/`ByteBuf` canceled/released and Channels closed on handshake failure?
21. Are handshake timeouts, connection attempt quotas, and categorized error metrics present?
22. When using mTLS, does the client still verify server identity independently of its client certificate?
23. When using CONNECT proxies or TLS sidecars, is the identity for each TLS hop explicitly defined?
24. Have load balancers, SNI, TLS rotation, and real retry/failover been tested?
25. On failure, do runbooks guide fixing certificates/routes/trust policies rather than disabling verification?

## 26. Exercises and Self-Check Questions

1. Why is a successful TLS handshake with a public-CA-signed certificate insufficient to prove the server is **api.example.com**?
2. A cert carries SAN **DNS:service-a.example.test**. The client calls **service-b.example.test** and trusts that CA. What must hostname verification return?
3. Distinguish **`TrustManager`** from **`SSLParameters` endpoint identification**.
4. What does SNI tell the server? Why does it not replace hostname verification?
5. A TCP client connects to IP `203.0.113.10` while the certificate contains `DNS:api.example.com`. Describe the right values for transport target, `peerHost`, SNI, and `Host` header.
6. If the target URL is an IP literal and the certificate has only a DNS SAN containing the IP string, is that sufficient?
7. Why should CN not be used as the source of `expectedHost`?
8. For a client using **`SslContextBuilder.forClient()`**, how do you prove hostname mismatch is genuinely rejected rather than only testing the truststore?
9. Why might **`newHandler(alloc)`** omit critical info compared to **`newHandler(alloc, peerHost, port)`**?
10. State the exact timing required for calling **`setEndpointIdentificationAlgorithm("HTTPS")`**.
11. Why can calling **`handshakeFuture.sync()`** inside `channelActive` stall the EventLoop?
12. If SNI is sent properly yet the server returns a default cert for a different host, what must the client do?
13. Can hostname verification remain enabled when service discovery returns a different IP each time?
14. Why do DNS round-robin or proxies not justify verifying names by physical IP?
15. When using mTLS, can the client skip verifying the server since the server already demands a client certificate?
16. How do you generate test certificates with matching SAN and mismatched SAN under **the same trusted chain**?
17. If a client switches from `SslProvider.JDK` to OpenSSL, which regression tests must be re-run?
18. How do an HTTP CONNECT proxy and an HTTPS proxy differ regarding TLS peer identity?
19. If a pool already verified `api.example.com`, can it send a request for `other.example.com` on that Channel without extra checks?
20. When hostname validation fails, what should be logged, metered, and cleaned up?
21. If an application retries a mismatch using `InsecureTrustManagerFactory`, what security guarantees are broken?
22. If a pinned certificate lacks a SAN for the desired service, what must the client do?
23. If a truststore reloads after a Channel is created, do existing Channels automatically re-verify certificates?
24. Does hostname verification replace revocation checking or authorization?
25. Construct a test matrix covering: success, wrong SAN, untrusted CA, IP SAN, wildcard, wrong SNI cert, timeout, and rotation.

### Guided Answers

- **Questions 1–3:** TLS can encrypt and trust a CA while still talking to the wrong server; endpoint identification is a separate identity check.
- **Questions 4–7:** SNI is a virtual-host selection hint; DNS/IP SANs are the identity fields checked by verifiers.
- **Questions 8–12:** Both positive and negative handshake tests are needed; configure `peerHost` and `HTTPS` algorithm before the handshake.
- **Questions 13–19:** Transport routes, pooling, proxies, and mTLS must never implicitly alter the identity being verified.
- **Questions 20–25:** Fail closed, clean up pending resources, and run tests against target providers/versions; never use trust-all as an escape hatch.

## 27. References and Summary

- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): service identification, DNS reference identity, certificates, and name matching.
- [RFC 5280 — Internet X.509 PKI Certificate Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate paths, SANs, and X.509 validation.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): Server Name Indication (SNI).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake and authentication.
- [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLEngine`, `TrustManager`, and endpoint identification.
- [Java 17 — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm` and `setServerNames`.
- [Java 17 — SNIHostName](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SNIHostName.html): DNS hostname for SNI.
- [Netty 4.1 — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html): creating `SslHandler` with `peerHost`/`peerPort`.
- [Netty 4.1 — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html): configuring client trust manager and SSL provider.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS `handshakeFuture`, timeouts, and `ChannelPipeline`.
- [Netty 4.1 — LocalChannel](https://netty.io/4.1/api/io/netty/channel/local/LocalChannel.html): local transport for in-JVM integration tests.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): `ByteBuf` ownership and release during async processing.

**Example scope note:** Code snippets use Netty **4.1.x**, JDK `SSLEngine`, Java 8+, and JUnit Jupiter. Certificate fixtures with SANs must be generated appropriately, and tests include timeouts to avoid hangs. Gradle/test execution was not run during Markdown authoring; verify against exact Netty/JDK/provider versions, real target services, and dedicated testing/Content QA before deployment.

**Takeaway:** Hostname verification **binds a trusted certificate to the exact service name the client intends to reach**. Never conflate TLS encryption, PKIX trust chains, SNI, and hostname verification. In Netty, create **`SslHandler` with accurate `peerHost`/`peerPort`**, configure **`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`** before the handshake when using JSSE, send appropriate DNS SNI, and transmit application data only after **`handshakeFuture` succeeds**. On name mismatch or trust failure, **fail closed**: fail pending requests, release resources, and close the Channel. The most critical negative test is ensuring **a trusted certificate with a mismatched DNS/IP name is still rejected**.
