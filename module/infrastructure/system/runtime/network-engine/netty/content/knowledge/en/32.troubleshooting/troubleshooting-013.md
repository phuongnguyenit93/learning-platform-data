# SSLException and Handshake or Trust Errors

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, TLS is the layer securing TCP connections before application data flows through `ChannelPipeline`. Netty handles most TLS work through `SslContext` and `SslHandler`, yet a connection can still fail if certificates, trust stores, hostnames, protocol settings, or handler ordering do not match. Accurate diagnosis requires identifying which step the handshake stopped at and which component is rejecting the connection.

This article focuses on `SSLException`, TLS handshake failures, and certificate validation errors in Netty client/server applications. Examples use Netty 4.x and Java APIs; verify against your running Netty, JDK, and TLS provider versions before applying specific configurations.

## Objectives

After this lesson, you can:

- Distinguish TCP establishment errors, TLS handshake errors, certificate chain validation errors, and hostname verification errors.
- Read root causes behind `SSLHandshakeException`, `CertPathValidatorException`, and TLS alerts.
- Inspect trust stores, certificate chains, SAN, SNI, mTLS, TLS versions, cipher suites, and ALPN.
- Place `SslHandler` at the right position in the pipeline, track handshake outcomes, and handle per-`Channel` errors.
- Collect evidence using OpenSSL, `keytool`, JSSE logs, and Netty events without exposing private keys or session data.

## 1. Understanding the Handshake Before Reading Stack Traces

The TLS handshake is the process where both ends of a connection agree on security parameters and authenticate each other's identity. For a typical TLS connection, the high-level sequence includes:

1. The client sends `ClientHello`, advertising supported TLS versions and cipher suites; it may include SNI to specify the hostname and ALPN to negotiate the application protocol.
2. The server selects compatible parameters, sends its certificate, and sends messages required to establish session keys.
3. The client validates the server certificate: building a certification path to a trusted CA, checking validity dates and key usages, and verifying the server identity against the hostname/IP the client intended to connect to.
4. If the server requires mutual authentication (mTLS), the client sends its own certificate; the server validates that certificate against its client trust store.
5. Both sides complete the handshake. Afterward, `SslHandler` decrypts inbound data and encrypts outbound data before data reaches application handlers.

TLS 1.3 changes several messages and encrypts most of the handshake after `ServerHello`, yet the diagnostic categories around trust, identity, protocol parameters, and mutual authentication remain useful.

Distinguish three concepts that are often conflated:

- **Trust chain** answers: which CA signed the certificate, and is that CA trusted in the verifier's trust store?
- **Hostname verification** answers: does that valid certificate actually represent the exact hostname or IP the client requested?
- **mTLS** adds client authentication: does the server require a client certificate, and did the client send one trusted by the server?

A certificate may chain up to a trusted CA yet still be invalid for the hostname being connected to. Conversely, the SAN may contain the exact hostname while the chain is still rejected because the CA is untrusted.

In Netty, `SslContext` holds reusable TLS configuration; `SslHandler` is bound to a specific connection and manages the handshake along with encryption/decryption on that channel.

## 2. Reading Errors by Root Cause Category

The outermost message typically indicates only that the handshake failed. Read the entire `Caused by` chain and find the deepest meaningful error. Common patterns include:

| Log symptom | Root cause category to check |
|---|---|
| `PKIX path building failed`, `unable to find valid certification path` | Trust store lacks the root or intermediate CA; server failed to send full chain; application uses a different trust store than expected. |
| `CertificateExpiredException`, `NotAfter` | Certificate has expired; check both system clocks and intermediate certificates. |
| `CertificateNotYetValidException`, `NotBefore` | Machine clock is skewed or certificate is not yet within its validity period. |
| `No subject alternative DNS name matching ...` | Hostname does not match the certificate's SAN; client may be using the wrong hostname or server returned a certificate for another virtual host. |
| `unknown_ca`, `certificate_unknown` | One side does not trust the other side's CA; determine whether the alert was sent by the client or server. |
| `bad_certificate`, `certificate_required` | Client certificate is missing, invalid, wrong purpose, or not accepted by the server under mTLS configuration. |
| `protocol_version`, `no cipher suites in common`, `handshake_failure` | Both sides share no common TLS version, cipher suite, or extension config; `handshake_failure` alone is insufficient to pinpoint the cause. |
| Handshake timeout or peer closed connection | Slow server, network/proxy dropped connection, blocked event loop, or peer actively rejected the handshake. |
| `NotSslRecordException` or invalid TLS record error | Client sent plaintext data to a TLS port, connected to the wrong port, or TLS termination/proxy is misconfigured. |

Some errors surface as `DecoderException` or another wrapper exception while traversing the pipeline. Follow `getCause()` down to `SSLException` or lower causes, and note which handler threw the error.

Do not assume every `SSLHandshakeException` is a trust error. For instance, `handshake_failure` can relate to TLS version, cipher suite, SNI, ALPN, or mTLS policy. Correlate client and server logs whenever possible; one side often sees only the alert sent by the other side.

## 3. Checking SslHandler Configuration and Order in Netty

`SslHandler` must process TLS bytes before decoders and business handlers. In a typical pipeline, add the TLS handler before frame or application-protocol decoders:

```java
public final class SecureClientInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext sslContext;
    private final String peerHost;
    private final int peerPort;

    public SecureClientInitializer(
            SslContext sslContext, String peerHost, int peerPort) {
        this.sslContext = sslContext;
        this.peerHost = peerHost;
        this.peerPort = peerPort;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        SslHandler sslHandler =
                sslContext.newHandler(channel.alloc(), peerHost, peerPort);

        sslHandler.setHandshakeTimeout(10, TimeUnit.SECONDS);

        // With JDK SSLEngine, enable HTTPS hostname verification.
        // This must be configured before SslHandler starts the handshake.
        SSLEngine engine = sslHandler.engine();
        SSLParameters parameters = engine.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        engine.setSSLParameters(parameters);

        channel.pipeline().addLast("ssl", sslHandler);
        channel.pipeline().addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        1024 * 1024, 0, 4, 0, 4));
        channel.pipeline().addLast("application", new ClientHandler());
    }
}
```

This example illustrates a TCP client using JDK `SSLEngine`. When using a native OpenSSL provider or another provider, verify how that provider supports endpoint identification and enable hostname verification via the corresponding mechanism. Never treat a trusted chain as proof that the hostname was verified.

Pipeline order matters because inbound events travel from head to tail, while outbound events travel in reverse. When `SslHandler` precedes decoders, inbound data is decrypted before decoders read frames; outbound data from application handlers travels back through `SslHandler` to be encrypted. Placing a decoder before the TLS handler causes the decoder to read raw TLS bytes and emit confusing framing or protocol errors.

Never share a single `SslHandler` instance across multiple channels. Create a fresh handler per channel, while `SslContext` can be built once at startup and reused.

### 3.1. Configuring Trust for Clients

If a client connects to a server using an internal CA, the client's trust store must trust the CA that issued the server certificate. Example using a PEM file containing trusted CAs:

```java
SslContext clientContext = SslContextBuilder.forClient()
        .trustManager(new File("conf/server-ca.pem"))
        .build();
```

If no custom trust manager is specified, default behavior depends on the runtime/provider's default trust store. In environments with multiple JDKs, containers, or `javax.net.ssl.trustStore` overrides, verify which trust store the process actually loads; do not just check files on a dev machine.

Add only necessary CAs to the trust store. Avoid disabling certificate verification or installing a trust-all manager as a "quick fix." Doing so turns connection errors into server-impersonation vulnerabilities and masks the real cause.

### 3.2. Configuring Server Certificates

The server needs its certificate chain and matching private key:

```java
SslContext serverContext = SslContextBuilder
        .forServer(
                new File("conf/server-chain.pem"),
                new File("conf/server-key.pem"))
        .build();
```

The chain file normally places the server's leaf certificate first, followed by required intermediate certificates. Servers normally do not need to send a self-signed root CA because the root must reside in the client's trust store. Verify the private key matches the leaf certificate, uses a format supported by the provider, and is readable by the process.

### 3.3. Configuring mTLS

In mTLS, the server requires the client to send a certificate and uses its own CA trust store to verify it:

```java
SslContext mutualTlsServerContext = SslContextBuilder
        .forServer(
                new File("conf/server-chain.pem"),
                new File("conf/server-key.pem"))
        .trustManager(new File("conf/client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

The client must trust the server's CA and supply its own certificate/private key:

```java
SslContext mutualTlsClientContext = SslContextBuilder.forClient()
        .trustManager(new File("conf/server-ca.pem"))
        .keyManager(
                new File("conf/client-chain.pem"),
                new File("conf/client-key.pem"))
        .build();
```

Clearly distinguish both sides: `trustManager` defines which CA certificates the current side accepts from the peer; `keyManager` provides the current side's own identity and private key. On the server, `clientAuth(ClientAuth.REQUIRE)` mandates a client certificate. If the server requires a client certificate while the client has none or fails to send a valid one, the handshake fails even if the server's own certificate is completely valid.

## 4. Specific Causes and Fixes

### 4.1. Missing CA or Missing Intermediate Certificate

Typical signs are `PKIX path building failed` or `unable to find valid certification path`.

Check:

- Whether the client uses the right trust store for the current environment.
- Whether the root CA issuing the server certificate is in the trust store.
- Whether the server sends the complete intermediate certificate chain.
- Whether the certificate chain is out of order, expired, or issued by a different CA.
- Whether the Netty app uses a custom trust manager different from the JVM trust store recently updated by operations.

If the server lacks an intermediate certificate, fix the chain configured on the server/load balancer. If an internal CA is not yet trusted by the client, distribute the CA via a trusted administrative channel and update the trust store. Never blindly import certificates captured from failing connections into a trust store.

### 4.2. Hostname Does Not Match Subject Alternative Name

The server certificate must represent the exact name the client connects to. Inspect the SAN field, such as `DNS:api.example.internal` or `IP Address:192.0.2.10`. Connecting by IP requires a matching IP-type SAN; a DNS SAN alone cannot validate an IP address.

SNI and hostname verification are related yet distinct:

- SNI is sent in `ClientHello` so the server or load balancer selects the right certificate/virtual host.
- Hostname verification checks that the received certificate represents the peer the client intended to reach.

When calling `newHandler(alloc, host, port)`, pass the expected hostname rather than an arbitrary alias. With JDK providers, configure the endpoint identification algorithm as shown earlier. With native providers, verify endpoint identification is enabled via the corresponding provider API. Never resolve mismatches by disabling hostname verification.

### 4.3. Expired, Not-Yet-Valid, or Wrong-Purpose Certificate

Compare current system time on client and server against `NotBefore`/`NotAfter` timestamps in the certificate. Clock skew can make a valid certificate fail as not yet valid or expired.

Check that Extended Key Usage and Key Usage match the role. Server authentication certificates must permit server auth; mTLS client certificates must permit client auth per PKI policy. Check intermediate certificates too, not just the leaf.

### 4.4. Missing or Invalid mTLS Client Certificate

If the server configures `ClientAuth.REQUIRE`, the client must present a certificate accepted by the server's trust manager CA. Check:

- Whether the client configured `keyManager`.
- Whether the client certificate has a complete chain and is within validity dates.
- Whether the private key matches the certificate.
- Whether the CA issuing the client certificate sits in the server's trust store.
- Whether the certificate permits client authentication and satisfies server name/attribute policies.

An `unknown_ca` alert can be sent by the server when rejecting a client certificate, or by the client when rejecting a server certificate. Identify which side sent the alert before modifying trust stores.

### 4.5. Mismatched TLS Version, Cipher Suite, or ALPN

If one side allows only TLS 1.3 while the other supports only TLS 1.2, the handshake cannot negotiate a shared version. Similarly, overly restrictive cipher suites or unsupported provider suites lead to `handshake_failure` or `no cipher suites in common`.

Compare `protocols`, cipher suites, and TLS providers on both sides. Pin versions/ciphers only when clear compatibility or policy requirements dictate; otherwise prefer a shared secure baseline. For HTTP/2, also verify ALPN negotiates `h2`. ALPN failure can prevent the application layer from speaking the expected protocol even when the basic TLS handshake succeeds.

### 4.6. Mixing Up TLS Ports and Plaintext Ports

`NotSslRecordException` typically indicates `SslHandler` received bytes that are not TLS records. Check whether the client connected to a plain HTTP port by mistake, whether TLS is enabled on that server port, whether a proxy is forwarding plaintext to a TLS listener, and whether TLS is terminated at a load balancer.

Map out every connection hop clearly: client -> load balancer/proxy -> Netty server. Every hop must agree on where TLS begins and ends. If a proxy terminates TLS, proxy-to-Netty traffic may be plaintext or separate TLS; never configure the two ends under conflicting assumptions.

### 4.7. Handshake Timeout or Blocked Event Loop

Handshake timeouts can stem from slow server responses, network interruptions, proxies waiting on upstreams, or an event loop starved of execution time. Blocking operations inside handlers—such as synchronous database queries, large file reads, lock waits, or synchronous external calls—can stall all channels sharing that event loop.

Configure handshake timeouts suitable for the environment and track connect timeout, handshake timeout, and read timeout separately. Offload blocking work to an appropriate executor; never set huge timeouts to mask a congested event loop. If failures occur only under load, inspect queue depths, event loop processing times, and handshake start/end timestamps.

## 5. Gathering Evidence Outside Netty

### 5.1. Using OpenSSL to Probe an Endpoint

From a host with network reachability equivalent to the application, run:

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts \
  -verify_return_error \
  -CAfile ./certs/server-ca.pem
```

Key options:

- `-connect` specifies the TCP address and port.
- `-servername` sends SNI; omitting this can cause the server to return a default certificate for another virtual host.
- `-showcerts` displays the chain sent by the server.
- `-verify_return_error` returns explicit verification failure codes.
- `-CAfile` specifies the CA bundle used for verification in this test.

If version mismatch is suspected, test individual versions supported by OpenSSL:

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com -tls1_2
openssl s_client -connect api.example.com:443 -servername api.example.com -tls1_3
```

To check ALPN, add `-alpn h2,http/1.1`. For mTLS, use dedicated test certificates and keys via `-cert` and `-key`; never copy production private keys onto arbitrary diagnostic hosts.

OpenSSL succeeding does not guarantee Netty configuration is valid: the Java app may use a different trust store, JDK, provider, hostname, or proxy. This check separates endpoint/certificate issues from Java runtime differences.

### 5.2. Inspecting Certificates and Trust Stores

View PEM certificate details:

```bash
openssl x509 -in server-leaf.pem -noout -text
```

Focus on Subject, Issuer, validity dates, Subject Alternative Name, Key Usage, and Extended Key Usage. Use `keytool` to inspect certificates or trust store entries:

```bash
keytool -printcert -file server-leaf.pem -v
keytool -list -keystore truststore.p12 -storetype PKCS12 -v
```

The second command may prompt for the trust store password; never record passwords in shell history or shared logs. When checking whether a certificate matches a private key, compare only public key fingerprints or public key values following internal procedures; never print or transmit private key contents.

### 5.3. Enabling JDK TLS Debug Logging for JSSE

When Netty uses JDK `SSLEngine`, you can run a diagnostic process with:

```bash
-Djavax.net.debug=ssl,handshake,trustmanager
```

Logs reveal protocol version, cipher, certificate chain, and trust manager decisions. Exact formatting and verbosity vary by JDK version. If Netty uses a native OpenSSL provider, JSSE debug logs will not reflect OpenSSL-handled handshakes fully; enable provider-level diagnostics or capture endpoint evidence instead.

Enable debug logging only in controlled environments because output is verbose and may include identities, session metadata, or sensitive operational info. Never log private keys, passwords, tokens, or application secrets.

## 6. Tracking Handshakes Inside ChannelPipeline

Netty fires `SslHandshakeCompletionEvent` when a handshake succeeds or fails. Observe this event in a handler to record per-channel outcomes:

```java
public final class TlsDiagnosticHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent handshake) {
            if (handshake.isSuccess()) {
                // Record the channel and successful handshake state.
                // Protocol/cipher can be read from SSLSession if needed.
            } else {
                // Log the root cause along with the identified channel/peer.
                log.warn("TLS handshake failed for {}", ctx.channel(),
                        handshake.cause());
                ctx.close();
            }
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        log.warn("Channel failed: {}", ctx.channel(), cause);
        ctx.close();
    }
}
```

Place this diagnostic handler after `SslHandler` so it observes TLS events emitted by `SslHandler`. In production code, avoid logging the same exception redundantly across multiple layers; attach correlation IDs, peer addresses, client/server role, and timestamps to correlate logs across both ends.

Useful fields to collect where appropriate:

- Peer hostname/IP and port, channel role, environment name.
- TLS provider, negotiated protocol version, and cipher suite upon success.
- Root error class, alert sent/received if exposed by the provider, and trust/hostname verification status.
- TCP connect duration, handshake duration, and channel close timestamp.
- JDK and Netty versions, plus relevant listener/proxy config.

Never log private keys, trust store passwords, tokens, or application payloads. Log certificate subjects/issuers and fingerprints only when needed for investigation, complying with your system's data policy.

## 7. Ordered Diagnostic Procedure

Follow this sequence to avoid changing multiple settings simultaneously:

1. **Pinpoint the failing hop.** Verify TCP connect succeeded, determine whether TLS terminates at Netty or a proxy, and identify client/server roles in the handshake.
2. **Capture the root cause.** Record the full stack trace, `SslHandshakeCompletionEvent`, alerts, and logs from the opposite side. Separate trust, hostname, mTLS, protocol, and timeout failures.
3. **Verify endpoint identity.** Confirm the hostname the client used, SNI sent, leaf certificate returned by the server, and whether SAN matches the hostname/IP.
4. **Verify chain and trust store.** Check intermediate chains, trusted CAs, certificate validity periods, key usages, and the trust manager actually loaded by the process.
5. **Verify mTLS.** If the server requires client certificates, verify the client has a valid key manager and certificate, and the server trusts the client's issuing CA.
6. **Verify TLS parameters.** Compare TLS versions, cipher suites, providers, and ALPN on both sides; confirm policies leave at least one shared option.
7. **Verify Netty pipeline and load.** Ensure `SslHandler` precedes decoders, each channel gets its own handler, handshake timeouts are sensible, and event loops run no blocking tasks.
8. **Reproduce independently.** Use OpenSSL with the exact hostname, SNI, CA, and TLS version; then compare against the same Java runtime and Netty settings.
9. **Change one cause at a time.** Update chain/trust/certificate or protocol config, deploy to test, verify handshake success, and run negative tests to prove verification remains enforced.

Quick triage table:

| If you see | Inspect first |
|---|---|
| `PKIX path building failed` | Trust store and intermediate chain |
| Hostname/SAN mismatch | Client target host, SNI, and SAN |
| `unknown_ca` in mTLS | Trust store on the side that sent the alert |
| `certificate_required` | Client certificate and `ClientAuth` |
| `protocol_version` | Common TLS version |
| `no cipher suites in common` | Cipher suites and provider |
| `NotSslRecordException` | Port, proxy, and TLS termination point |
| Handshake timeout under load | Event loop, proxy, network, and handshake processing time |

## 8. Troubleshooting Pitfalls to Avoid

- **Disabling certificate verification to clear errors.** Trust-all managers or skipping hostname verification lets clients connect to spoofed servers. Fix the CA chain, SAN, or trust store instead.
- **Inspecting only the leaf certificate.** A valid leaf still fails if an intermediate is missing, the CA is untrusted, or key usage is wrong.
- **Confusing SNI with hostname verification.** Sending the right SNI helps the server pick a certificate; the client must still verify that certificate matches the intended peer.
- **Sharing an SslHandler.** The handler keeps per-channel state; instantiate a new one per connection.
- **Creating SslContext per request/connection.** Loading and parsing keys/certificates is expensive; build contexts at startup or on controlled config reloads.
- **Blocking the event loop during handshakes.** Never run synchronous I/O, lock waits, or heavy processing inside handlers running on the event loop.
- **Logging only the outermost message.** Always keep the full cause chain and correlate logs from both sides to avoid wrong conclusions.
- **Pinning ciphers/protocols arbitrarily.** Overly strict settings can eliminate common options or break compatibility; adjust only based on security policy and evidence.

## 9. Pre-Closure Incident Checklist

- [ ] Identified the exact endpoint, client/server role, and TLS termination point.
- [ ] Confirmed TCP connect succeeded; confirmed the failure occurred during TLS handshake rather than post-handshake.
- [ ] Certificate chain is complete, properly ordered, valid in date, and has appropriate key usages.
- [ ] The process's actual trust store contains the required CAs.
- [ ] SAN matches the hostname/IP; hostname verification remains enabled.
- [ ] SNI targets the right virtual host if the endpoint requires SNI.
- [ ] mTLS configuration is consistent: what the server requires, what the client sends, and which CAs the server trusts.
- [ ] Both ends share compatible TLS versions, cipher suites, and ALPN.
- [ ] `SslHandler` precedes decoders; each channel has its own handler instance.
- [ ] Handshake timeouts, event loops, and proxies have been checked under representative load.
- [ ] Logs suffice for reproduction and correlation without leaking private keys, passwords, or application secrets.
- [ ] Tested both valid connections and connections that must be rejected to verify TLS validation remains active.

A TLS incident should be closed only when the root cause is confirmed, the fix is verified in the exact target runtime, and negative tests confirm the system still rejects invalid certificates or identities. This keeps Netty's TLS protection sound across both clients and servers.
