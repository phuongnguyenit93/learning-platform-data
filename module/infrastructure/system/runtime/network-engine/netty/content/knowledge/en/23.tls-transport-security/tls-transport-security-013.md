# Never Disable Certificate Verification Outside Controlled Test Environments

> **Chapter:** TLS and Transport Security  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty using `Channel`, `EventLoop`, pipelines, codecs, and transport protection with TLS.  
> **Focus:** Clients must verify both the **certificate trust chain** *and* **server identity**. In controlled test environments, test CAs or explicitly trusted certificates can be used; real deployed applications must never disable these checks merely to make connections succeed.

## 1. The Problem: An Encrypted Connection May Still Connect to the Wrong Server

Suppose a Netty client sends login credentials to `api.example.com:443`. The goal is not merely to establish an encrypted channel, but to ensure the recipient is a legitimate server under the client's trust policy. If certificate verification is skipped, an intermediary can use a self-generated certificate, accept the TLS handshake, decrypt, and forward application traffic. The connection may still display TLS 1.3 and a strong cipher suite, yet **the client has established a secure channel with the wrong party**.

In Netty, `SslHandler` uses `SSLEngine`/TLS providers to drive handshakes and TLS records. Whether a peer is trusted depends on the trust manager, engine construction, hostname verification, and associated configuration policies. You cannot infer from `channelActive` or a cipher suite name that the server was authenticated.

**Learning objective:** distinguish TLS encryption from peer authentication; understand trust chains and SANs; identify configurations that bypass certificate checks; configure `SslContext` safely; use controlled test CAs; write negative tests proving the application rejects bad certificates; and troubleshoot common errors without downgrading security.

## 2. Threat Model and Two Non-Interchangeable Checks

A TLS channel provides meaningful security when the application authenticates the right peer per policy. For TLS clients using X.509 certificates, the following two check groups are independent:

| Check | Question to Answer | Failure Example If Skipped |
| --- | --- | --- |
| **Trust / certificate path validation** | Is the certificate issued by an accepted CA/trust anchor, within validity, and policy-compliant? | Attacker uses a self-signed certificate to impersonate the server |
| **Hostname / endpoint identification** | Does an identity in the certificate match the DNS/IP name the application intends to reach? | A valid certificate for `other.example.com` is used to spoof `api.example.com` |

Additional factors can affect validation outcomes: Key Usage / Extended Key Usage (EKU), algorithm policies, missing intermediate chains, skewed system clocks, validity dates, name constraints, and revocation policies (OCSP/CRL) depending on provider configuration. **Do not assume every JDK enables revocation checks by default**; when policy requires it, configure and test that capability explicitly.

A valid certificate **does not** mean the endpoint is authorized for every request. After TLS completes, application-level account authentication, tokens, principals, roles, and authorization mechanisms must still operate.

### 2.1. Chain of Trust Differs from Encryption

Example chain:

```text
Root CA trusted by client
    └── Intermediate CA
          └── Server certificate: SAN = DNS:api.example.com
                └── Public key; private key held only by server
```

The TLS server presents a certificate chain (typically leaf + required intermediates). The client builds and validates a trust path to a configured trust anchor. The private key is never sent to the client. In TLS 1.3, the server also proves possession of the private key via `CertificateVerify`, and both sides verify the transcript via `Finished`.

High-level flow for TLS 1.3 with a server certificate:

```mermaid
sequenceDiagram
    participant C as Netty TLS client
    participant S as TLS server
    C->>S: ClientHello (supported versions, key_share, SNI...)
    S->>C: ServerHello
    Note over C,S: Compute handshake protection keys
    S->>C: {EncryptedExtensions, Certificate}
    S->>C: {CertificateVerify, Finished}
    Note over C: Trust chain + hostname + handshake checks
    alt Verification succeeds
        C->>S: {Finished}
        C->>S: TLS application data
    else Invalid certificate
        C--xS: TLS alert / close connection
    end
```

**TCP connect success ≠ TLS handshake success.** `SslHandler.handshakeFuture()` or `SslHandshakeCompletionEvent` reports the TLS outcome in Netty. If the provider is configured to verify certificates and hostnames properly, handshake success is a necessary precondition before permitting business communication.

### 2.2. SNI Differs from Hostname Verification

- **SNI (Server Name Indication)** is a hint sent by the client so the server selects a virtual host/certificate. SNI does not inspect the returned certificate.
- **Hostname verification** is the client-side action comparing identities in the certificate against the hostname/IP the application intends to reach. For DNS, prefer `dNSName` in SAN; for IP addresses, use `iPAddress` in SAN.
- Passing `peerHost` into `SslContext.newHandler(allocator, host, port)` informs `SSLEngine` of the expected identity and supports features like SNI, but **must not be treated as proof that endpoint identification is enabled**.
- The `CN` field is not a general replacement for SAN; issue certificates with proper SANs from the start.

Example: a TCP connection to `10.0.0.20` may be configured with TLS hostname `orders.internal.example` when that is the service identity the application intentionally calls and the certificate carries the matching SAN. Never change the expected hostname to another name simply because certificate validation failed.

## 3. Dangerous Configurations to Spot During Code Review

| Indicator in Code/Config | Consequence | Remediation |
| --- | --- | --- |
| `InsecureTrustManagerFactory.INSTANCE` or custom `X509TrustManager` accepting all | Any certificate chain can be accepted, including from an intermediary | Replace with explicitly approved trust material |
| `HostnameVerifier` always returning `true`, or endpoint identification disabled on Netty client using JDK `SSLEngine` | Certificates issued for other hosts can be accepted | Enable hostname verification using the peer's true DNS/IP |
| Client continues business logic after `handshakeFuture` failure | Application data/sessions may operate in an invalid state | Fail closed, close the channel, and report categorized errors |
| Sharing a single test CA across all environments | Expands trust boundary beyond intended scope | Separate CAs/secrets/configs per environment; keep test CAs out of production trust |
| Falling back from `https`/TLS to plaintext TCP on verification errors | May leak requests and sensitive credentials | Never fall back to plaintext; fix the certificate root cause |
| Skipping checks because "there is a reverse proxy/mesh" | May misidentify TLS termination or trust unauthenticated internal peers | Define clearly where TLS terminates and how each hop authenticates |

**Code pattern to remove from production:**

```java
// ANTI-PATTERN: never use in real deployed applications!
SslContext unsafe = SslContextBuilder.forClient()
        .trustManager(InsecureTrustManagerFactory.INSTANCE)
        .build();
// Using trust-all skips checking who actually owns the certificate.
```

The snippet above is solely for spotting misconfigurations during review; it is not a fix for `PKIX path building failed`. Adding `SslProvider.JDK`, enabling TLS 1.3, or picking strong ciphers **does not restore** authentication disabled by trust-all.

## 4. Configuring a Netty TLS Client: Trust the Right CA and Verify Hostname

This example uses Netty 4.1.x, JDK 17, and TLS over TCP. The application connects to lab server `localhost:8443`; `certs/lab-ca.pem` is a controlled local CA used to issue a certificate with SAN `DNS:localhost`.

Configuration rules:

1. Determine the **true service name** (hostname) and expected port at the application layer; never take expected hostnames from peer-supplied data.
2. Build a client `SslContext` with policy-compliant trust material. For public servers whose CA is trusted by the environment/JDK, the default trust manager can be used; for private CAs, load explicitly provisioned trust anchors.
3. Create a **new `SslHandler`/`SSLEngine` per Channel** and pass the expected hostname and port to `newHandler`.
4. If using JDK `SSLEngine`, set `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` **before adding `SslHandler` to the pipeline**.
5. Start business logic only when `handshakeFuture()` succeeds; handle errors and close the channel on failure.

### 4.1. Client Code with Certificate Verification

```java
// VerifiedTlsClient.java (Netty 4.1.x, JDK 17)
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

public final class VerifiedTlsClient {
    private static final String TLS_HOST = "localhost";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        // Lab: trust the exact CA used to issue the server certificate.
        // Production public CA: consider standard system trust store.
        final SslContext tlsContext = SslContextBuilder.forClient()
                .sslProvider(SslProvider.JDK)
                .trustManager(new File("certs/lab-ca.pem"))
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
                            // Each Channel has its own SSLEngine and SslHandler.
                            SslHandler ssl = tlsContext.newHandler(
                                    ch.alloc(), TLS_HOST, PORT);

                            // With JDK SSLEngine, enable endpoint verification.
                            SSLParameters parameters =
                                    ssl.engine().getSSLParameters();
                            parameters.setEndpointIdentificationAlgorithm(
                                    "HTTPS");
                            ssl.engine().setSSLParameters(parameters);

                            ssl.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", ssl);

                            ch.pipeline().addLast(
                                    "frame", new LineBasedFrameDecoder(4096));
                            ch.pipeline().addLast(
                                    "decoder",
                                    new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast(
                                    "encoder",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast(
                                    "app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String message) {
                                    System.out.println("Received: " + message);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    System.err.println(
                                            "Application failed: " + cause);
                                    ctx.close();
                                }
                            });

                            ssl.handshakeFuture().addListener(future -> {
                                if (future.isSuccess()) {
                                    System.out.println(
                                            "Verified TLS: "
                                            + ssl.engine()
                                                 .getSession().getProtocol());
                                    ch.writeAndFlush("ping\n");
                                } else {
                                    // Do not send plaintext or retry without TLS.
                                    System.err.println(
                                            "TLS handshake failed: "
                                            + future.cause());
                                    ch.close();
                                }
                            });
                        }
                    });

            // sync() in main is for demo purposes; never call sync() inside EventLoop.
            Channel channel =
                    bootstrap.connect(TLS_HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

Key takeaways:

- `trustManager(new File("certs/lab-ca.pem"))` specifies the explicit trust anchor for the lab. In Netty, this custom setting typically **replaces** the default CA set rather than implicitly appending to all JDK CAs.
- `newHandler(ch.alloc(), TLS_HOST, PORT)` and `setEndpointIdentificationAlgorithm("HTTPS")` work together to give the client the information needed to check certificate SANs. Calling `getSSLParameters()` and modifying the object without calling `setSSLParameters(...)` can leave changes unapplied.
- `SslHandler` sits **before** application protocol decoders. Raw TCP bytes before decryption are TLS records, not `StringDecoder` UTF-8.
- `SslContext` is reusable, whereas `SslHandler` is stateful per connection. Never create one `SslHandler` and reuse it across all channels.
- When TLS fails, the client closes the connection; it never accepts unknown certificates, changes the expected hostname, or falls back to plaintext TCP.
- `connect().sync()` confirms only TCP connect. Only the `handshakeFuture()` listener (or `SslHandshakeCompletionEvent`) marks TLS success under configured policy.

In production systems, configuration typically obtains hostnames and trust sources from trusted service config, and the expected identity must never silently change when a certificate fails. Control file permissions on CA/private key files and monitor their lifecycles, expiration, and rotation.

### 4.2. The TLS Server Must Hold an Appropriate Certificate and Private Key

On the TLS server side, `SslContextBuilder.forServer` takes the server's own identity. Servers do not need trust-all for clients to connect; clients must be provisioned with the proper CA or a valid public certificate chain.

```java
// Initialize once for the TLS server (valid File serverCert/serverKey).
SslContext serverTls = SslContextBuilder
        .forServer(serverCert, serverKey)
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();

// Inside ChannelInitializer<SocketChannel> for EACH connection:
SslHandler tls = serverTls.newHandler(ch.alloc());
tls.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addFirst("tls", tls);
// Add frame decoders/codecs/business handlers after SslHandler.
```

If the server enables **mutual TLS (mTLS)**, the server must also verify client certificates against a CA and separate policy. That does not replace client verification of the server.

```java
// Illustrating mandatory mTLS; variables are java.io.File.
SslContext mtlsServer = SslContextBuilder
        .forServer(serverCert, serverKey)
        .trustManager(trustedClientCaFile)
        .clientAuth(io.netty.handler.ssl.ClientAuth.REQUIRE)
        .build();

// On TLS client: present the CLIENT's own key material.
SslContext mtlsClient = SslContextBuilder.forClient()
        .trustManager(trustedServerCaFile)
        .keyManager(clientCertFile, clientKeyFile)
        .build();
// mTLS client still needs server endpoint identification.
```

`ClientAuth.REQUIRE` rejects clients lacking an appropriate certificate. `ClientAuth.OPTIONAL` does not guarantee all connections carry a client identity. After mTLS, the server must still map the certificate identity to a principal and enforce business authorization.

## 5. Controlled Test Environments: Use a Lab CA Instead of Disabling Checks

A controlled test environment should have these properties: isolated from production, dedicated test CAs/certificates, clear test-only purpose, short lifetimes, configs never inherited by real runtimes, and tests covering both **passing cases** and **rejected cases**. The safer approach keeps certificate verification intact and trusts **only the specific test CA** needed.

### 5.1. Generating a Certificate with SAN for localhost

Using OpenSSL in a test project directory (illustrative commands, not executed during authoring). Create directory `certs`; create `certs/server.ext` with content:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
```

Create the CA and issue the lab server certificate:

```shell
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 7 -keyout certs/lab-ca.key -out certs/lab-ca.pem -subj "/CN=Netty Controlled Lab CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl req -newkey rsa:3072 -nodes -keyout certs/server.key -out certs/server.csr -subj "/CN=localhost"
openssl x509 -req -in certs/server.csr -CA certs/lab-ca.pem -CAkey certs/lab-ca.key -CAcreateserial -days 7 -sha256 -out certs/server.pem -extfile certs/server.ext
```

Verify with OpenSSL:

```shell
openssl verify -CAfile certs/lab-ca.pem certs/server.pem
openssl x509 -in certs/server.pem -noout -text
```

Path verification must succeed and SAN must contain `DNS:localhost`. `lab-ca.key` is the **issuing** private key: protect it and keep it private, never place it in clients, commit it to repositories, or distribute it with docs. `server.key` belongs only on the lab server with minimal permissions. Passwordless private keys in examples are strictly for isolated labs; real deployments require proper secrets management.

To test a TLS handshake with a running lab server presenting `server.pem`/`server.key`:

```shell
openssl s_client -connect localhost:8443 -servername localhost -CAfile certs/lab-ca.pem -verify_hostname localhost -verify_return_error -tls1_3
```

`-verify_return_error` forces the command to fail early when verification fails; `-verify_hostname` enforces name checking. Running the same command with `-verify_hostname wrong.example` must fail against a certificate issued only for `localhost`.

### 5.2. Why "Test Environment" Does Not Mean "Disable All Checks"

Very narrow test cases may intentionally configure trust-all to simulate faults or isolate the transport layer; when doing so, disabling verification must be strictly confined to an **isolated test fixture**, never packaged with the product and never handling real data. However, tests of certificate validation itself **cannot** use trust-all: doing so bypasses the very property under test.

To test TLS meaningfully, prefer:

1. Using a lab CA with a valid SAN loaded explicitly into the test client's trust manager.
2. Using a second lab CA to create an **unknown CA** case.
3. Using a certificate trusted by the lab CA but with a **different SAN** to create a **hostname mismatch** case.
4. Using an expired/not-yet-valid certificate or broken chain for corresponding negative cases.
5. Verifying `handshakeFuture`/`SslHandshakeCompletionEvent` fails and **no application request is processed**.
6. Cleaning up channels, event loops, and certificate fixtures after each test, ensuring test secrets never leak into other environment configs.

`EmbeddedChannel` can unit-test business handlers and pipelines, but a standalone `EmbeddedChannel` **does not prove** two TLS peers exchanged a handshake or that a client verified a real certificate. Integration tests with two TLS endpoints and distinct trust/hostname conditions are required to prove verification works.

### 5.3. Separating Test and Production Configurations with Clear Boundaries

| Aspect | Controlled Lab/Test | Production |
| --- | --- | --- |
| Trust anchors | Dedicated lab CA, explicitly specified | Organization-approved CA/PKI, narrowly scoped |
| Hostname verification | **Enabled** to test certificate/SAN matching | **Mandatory** |
| Private keys | Short-lived fixtures, least privilege; never reused | Protected by secrets manager/KMS/HSM or compliant keystore |
| TLS errors | Tests must assert handshake failure | Fail closed, log safely, alert/remediate configuration |
| Certificate rotation | Regenerate fixtures as needed | Renew, update trust, roll out under control |
| Trust-all in app | Excluded from product code; narrow fixture only if isolating faults | Unacceptable |

**Do not use environment flags like `TLS_VERIFY=false` as an operational workaround.** Any toggle for testing must be confined to test code/builds and absent from real deployment artifacts; CI should verify this.

## 6. Testing Certificate Verification: Negative Cases Are Required

A system tested only with "valid CA → connection succeeds" could still be using trust-all. Therefore, include at least intentional **positive and negative** cases.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Valid | Trusted CA, SAN matches `localhost`, matching key | `handshakeFuture().isSuccess() == true`, application data permitted |
| Untrusted CA | Server signed by CA B; client trusts only CA A | Handshake fails, no business data sent |
| Wrong hostname | Valid CA chain, SAN only `other.example` | Handshake fails due to endpoint identification |
| Expired certificate | Validity period passed | Handshake fails per time validation policy |
| Mismatched cert/key | Server loads key not matching certificate | Server TLS context error or invalid handshake; no trusted session |
| Missing intermediate | Server omits required intermediate certificate | Client fails chain building, unless obtained from another trusted source |
| Incompatible TLS/cipher on server | No overlapping parameters between sides | Handshake fails; no plaintext fallback |
| mTLS missing client cert | Server requires `ClientAuth.REQUIRE` | Rejects client session lacking valid certificate |
| Client sends plaintext TCP | Sends HTTP/text directly to TLS port | TLS decoder/handshake rejects non-TLS data |

For Netty client tests, checking `SslHandler.handshakeFuture().isDone()` is **insufficient**; you must assert success vs. failure and the specific cause. Likewise, `channelActive` only proves the socket is active and does not substitute for TLS authentication.

Example inspecting the handshake completion event in a handler (used instead of, or tightly coordinated with, a listener to avoid sending requests twice):

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsResultObserver
        extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent result =
                    (SslHandshakeCompletionEvent) evt;
            if (result.isSuccess()) {
                System.out.println("TLS authenticated according to policy");
                // If needed, signal readiness to the application here.
            } else {
                System.err.println("TLS validation failed: " + result.cause());
                ctx.close();
                return;
            }
        }
        super.userEventTriggered(ctx, evt);
    }
}
```

When both a `handshakeFuture` listener and `SslHandshakeCompletionEvent` exist, both callbacks reflect **the same handshake** and must not cause the application to send requests or initialize sessions twice.

## 7. Diagnosing Errors Without Disabling Verification

| Indicator | Possible Cause | Correct Remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Client lacks trust anchor or server sent incomplete chain | Check chain, installed CAs, and cert issued for the right environment |
| `No subject alternative DNS name matching` | Requested host is not in SAN | Issue certificate with right SAN, fix service name in trusted config |
| `certificate expired` / `not yet valid` | Cert expired/not yet active or clock skewed | Sync clocks, reissue/renew certificate |
| `bad_certificate` / `unknown_ca` | Certificate rejected by peer | Check trust, chain, key usage, and mTLS requirements |
| `protocol_version` / `handshake_failure` | Incompatible TLS versions, signature schemes, or ciphers/providers | Check support on both sides, upgrade provider/config to standard |
| `NotSslRecordException` | Plaintext sent to TLS port or misplaced `SslHandler` | Place TLS handler before codecs, separate listeners/protocols properly |
| Handshake timeout | Peer unresponsive, network error, high load, or blocked EventLoop | Inspect logs, event loop metrics, timeouts, and network infrastructure |
| Fails only behind reverse proxy | Different SNI, TLS termination, upstream name, or trust chain | Identify exact TLS termination point and identity per hop |

### 7.1. Workflow for `PKIX` or Hostname Mismatches

1. Identify the hostname/IP **the client intends to call**, the TLS termination point (actual server or proxy), and the CA the client trusts.
2. Inspect the actual peer certificate, validity dates, chain, SAN, and EKU with appropriate tools; avoid logging raw private keys or TLS secrets.
3. Confirm the server sends the right leaf/intermediates, the CA matches, and the client uses the right trust store.
4. For hostname errors, fix the identity in the certificate or the endpoint connection config **as designed**, never skip verification.
5. Re-run negative tests with a different CA/hostname to ensure the client still rejects impostors.
6. Execute certificate rotation and update trust stores per procedure; record handshake success/failure evidence, TLS version, and failure reasons.

Some programs use certificate "pinning." Public key/SPKI pinning can reduce exposure to broad trust anchors at the cost of higher outage risk during key rotation. Pinning is **not** a reason to skip chain/hostname checks; maintain backup keys and a rotation plan if used.

### 7.2. TLS Termination at Proxies, Gateways, and Service Meshes

When a reverse proxy terminates TLS, the Netty backend may see plaintext TCP or a new TLS session from the proxy. Each hop requires its own policy:

```text
Client -- TLS (verifies api.example.com) --> Gateway
                                            |
                                            +-- TLS/mTLS (internal identity) --> Netty backend
```

Do not trust headers such as `X-Client-Cert` or `X-Forwarded-Client-Cert` from the Internet if the proxy is unauthenticated; strip client-supplied headers and establish a trusted channel to the backend. TLS from client → gateway does not prove gateway → backend is authenticated.

## 8. Implementation and Review Principles

- **Peer verification is the default requirement:** chain/path and hostname or equivalent identity must be enforced per policy before business traffic.
- **Never "fix" with accept-all:** remove `InsecureTrustManagerFactory`, trust-all managers, and always-`true` `HostnameVerifier` implementations from production code.
- **Intentional trust boundaries:** load private CAs per service and environment; keep test CAs off production hosts and never use a CA private key as a client credential.
- **Protect the EventLoop:** TLS handshakes are asynchronous; never call blocking `.sync()`/`.await()` or slow I/O inside channel handlers.
- **Resource controls:** timeouts for connect, handshake, and responses; caps on concurrent connections/handshakes; apply backpressure, framing limits, lifecycle cleanup, and `ByteBuf` management if handlers manipulate buffers directly.
- **Monitor security health:** alert on upcoming certificate expirations, count handshake failures by category, observe TLS versions and cipher suites (never log session keys, tickets, or sensitive payloads).
- **Do not downgrade on error:** if certificate validation fails, close the connection and report the cause; retry only under explicit policy without relaxing trust.

## 9. Practice Exercises and Self-Check Questions

1. **Spot misconfigurations:** locate uses of `InsecureTrustManagerFactory` or "always true" `HostnameVerifier` in a Netty sample; explain how an active intermediary could exploit it.
2. **Prove hostname validation:** generate two certificates signed by the same lab CA with SANs `localhost` and `other.example`. Run the client with `TLS_HOST=localhost` and record handshake results for both certificates.
3. **Prove path validation:** create CA A and CA B. Configure the client to trust only CA A and the server to use CA B's certificate; confirm failure occurs before any `ping` message.
4. **Build a policy table:** define trust anchors, hostname, client certificate (if mTLS), secret storage, certificate rotation, timeouts, and negative tests for a Netty client calling an internal service.
5. **Analyze a counterexample:** a connection reports `TLSv1.3` and a strong cipher suite while the client uses trust-all; identify which properties are protected, which remain broken, and why it is unacceptable in production.

**Key takeaway:** TLS encryption fulfills transport security goals only when the application **authenticates the right connection peer**. In Netty, configure valid trust material, verify hostname/peer identity, observe the `SslHandler` handshake, test failure paths, and process application data only after the connection satisfies policy.
