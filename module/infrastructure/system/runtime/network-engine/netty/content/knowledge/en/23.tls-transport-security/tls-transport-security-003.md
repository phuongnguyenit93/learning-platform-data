# Certificates, Private Keys, and Trust Chains in TLS with Netty

## 1. Context: Why Does an Encrypted Connection Still Need Identity?

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous clients and servers using Netty, leveraging `EventLoop`, `Channel`, pipeline handlers, and codecs for TCP, UDP, HTTP, or WebSocket. When transmitting data over a network, applications commonly use TLS to protect TCP connections. With HTTP, that is HTTPS; with WebSocket, WSS; with custom TCP protocols, `SslHandler` can be placed before business codecs.

Consider a Netty client connecting to `api.example.com:443`. Encryption is only truly useful if the client knows it is establishing keys with **the right server**. If an attacker sits in the middle and tricks the client into performing a TLS handshake with the attacker's machine, the connection between client and attacker can still be encrypted. Digital certificates, private keys, and trust chains solve this missing identity piece.

After this lesson, you will be able to:

- Explain the roles of X.509 certificates, public keys, private keys, and CAs during the TLS handshake.
- Distinguish a **peer-supplied certificate chain** from a **trust anchor stored in a local trust store**.
- Understand verification of signatures, validity periods, key usage, hostnames, and revocation policies.
- Configure `SslContextBuilder` and `SslHandler` in Netty for servers, clients, and mutual TLS (mTLS).
- Diagnose common errors when certificates lack intermediates, have wrong SANs, expire, mismatch keys, or use misconfigured trust stores.

## 2. Foundational Components

TLS establishes symmetric session keys to protect data sent over a connection. Certificates and asymmetric keys primarily serve **identity authentication** and proving private-key possession during the handshake. With TLS 1.3 and modern TLS 1.2 configurations using (EC)DHE, session keys are derived from key exchange; application payloads are not encrypted directly with the public key embedded in the certificate.

| Component | What Is It? | Who Holds It, Who Can See It? |
| --- | --- | --- |
| **Private key** | Cryptographic secret of an asymmetric key pair, used to generate authentication signatures during the handshake | Only the identity owner; never sent to the peer |
| **Public key** | The other half of the key pair, used to verify corresponding signatures | Can be published |
| **Leaf / end-entity certificate** | An X.509 certificate binding a public key to a service name or subject and usage constraints | Sent by server/client to peer during handshake when protocol requires |
| **CA (Certificate Authority)** | An organization or system holding a key used to sign certificates | CA public key is in the CA certificate; CA private key must be strictly protected |
| **Intermediate CA** | An intermediate authority signed by an upper CA, typically used to issue leaf certificates | Peer usually must supply intermediate certificates to build the chain |
| **Root CA / trust anchor** | The anchor the verifying side has chosen to trust via configuration or OS/JVM | Stored in verifier's trust store; never trust a root CA merely because a peer sends it |
| **Trust store** | Set of CAs or certificates accepted as trust anchors | Managed by the verifying party |
| **Key store** | Storage holding a private key and usually accompanying certificate and chain | Managed by the identity owner |

Two critical takeaways:

1. **A certificate is not a private key.** `server.crt` can be public; `server.key` must remain secret. Sending a certificate in TLS is normal; sending a private key is a security incident.
2. **Having a certificate is not enough to be trusted.** The client must verify that the certificate chain terminates at a trust anchor trusted by the client itself, and must verify host identity and other constraints.

## 3. Example of a Real Certificate Chain

Suppose `api.example.com` uses a leaf certificate signed by `Example Intermediate CA`, and the intermediate is signed by `Example Root CA`.

```mermaid
flowchart TB
    T["Client trust store<br/>Example Root CA is trusted"] --> R["Root CA<br/>Root CA public key"]
    R -->|"Verifies intermediate signature"| I["Intermediate CA<br/>CA:TRUE, keyCertSign"]
    I -->|"Verifies leaf signature"| L["Leaf: api.example.com<br/>SAN=DNS:api.example.com<br/>server public key"]
    L -->|"Server proves possession of private key"| S["Netty Server + SslHandler<br/>server-private.key"]
```

During the handshake, the server typically provides:

```text
Certificate message sent by server:
  1. Leaf certificate: api.example.com
  2. Intermediate certificate: Example Intermediate CA
  [additional intermediate CAs may follow in order]

Trust store managed by client:
  - Example Root CA (trust anchor)

Secret file stored only on server:
  - private key corresponding to the leaf's public key
```

The certificate path is verified from **leaf → intermediate → trust anchor**. Servers normally do not need to send the root CA: the client must hold its own trust anchor. If the server sends the root, sending it **does not make that root automatically trusted**.

Longer chains may include multiple intermediates; verifiers may build paths from additional configured sources. In real deployments, send **all required intermediates** so clients do not rely on fetching missing certificates dynamically.

### 3.1. What Does the Client Do to Verify a Chain?

Verification follows a certificate validation policy (commonly PKIX) with multiple conditions:

1. Build a certificate path from the leaf to a **configured trusted anchor**.
2. Verify signatures on each certificate using the issuing CA's public key and verify permitted algorithms.
3. Check validity window: `Not Before` and `Not After` against a reliable clock.
4. Check constraints: `basicConstraints` for CAs, `keyUsage`, `extendedKeyUsage`, path length constraints, and relevant policies.
5. Check revocation status if the application/organization configures CRL, OCSP, or equivalent checks. **Do not assume every JVM client performs revocation checks on every connection**.
6. **Verify host identity**: the name or address the client intends to connect to must match an entry in the certificate's `Subject Alternative Name (SAN)`.

Step 6 is very easy to miss when manually constructing `SSLEngine`. A valid certificate issued by a trusted CA for `other.example.com` must still not be allowed to impersonate `api.example.com`.

## 4. Reading an X.509 Certificate: Which Fields Actually Matter?

A leaf certificate typically contains:

| Field | Example | Role |
| --- | --- | --- |
| `Subject` | `CN=api.example.com` | Subject identification metadata; for modern hostname verification, SAN is authoritative |
| `Issuer` | `CN=Example Intermediate CA` | Name of the issuing CA |
| `Subject Alternative Name (SAN)` | `DNS:api.example.com`, `DNS:*.example.net`, `IP:192.0.2.10` | DNS/IP identities certified by the certificate |
| `Validity` | `Not Before`, `Not After` | Time interval during which the certificate is valid |
| `Subject Public Key Info` | RSA or EC public key | Public key bound to the identity |
| `Basic Constraints` | `CA:FALSE` for leaf | Distinguishes end-entity certificates from CAs |
| `Key Usage` | `digitalSignature` | Cryptographic operations permitted for the key |
| `Extended Key Usage (EKU)` | `serverAuth`; for mTLS clients typically `clientAuth` | Permitted TLS authentication scope |
| `Signature Algorithm` | e.g., SHA-256 with RSA/ECDSA | Algorithm used by the CA to sign the certificate |
| `Serial Number` | Value assigned by CA | Identifies certificate and supports revocation |

Distinguish common identity errors:

- Client calls `https://api.example.com`: the certificate needs a matching DNS SAN for `api.example.com`; having only `CN=api.example.com` does not meet modern compatibility requirements.
- Client connects to `192.0.2.10` by IP: the certificate needs a matching **IP address** SAN. A `DNS:192.0.2.10` SAN does not substitute for an IP SAN.
- A `DNS:*.example.com` certificate typically matches `a.example.com` under matching verifier rules, but does not match `example.com` or arbitrary deeper subdomains like `a.b.example.com`.
- Two hosts may sit behind the same load balancer; the client must still authenticate the identity of **the host it requested**, not just the load balancer's IP address.

You can inspect a PEM certificate using OpenSSL:

```bash
openssl x509 -in server-cert.pem -noout -text
openssl x509 -in server-cert.pem -noout -subject -issuer -dates
openssl x509 -in server-cert.pem -noout -ext subjectAltName
```

Inspect the output to verify SAN, EKU, validity dates, and issuer before integrating into Netty.

## 5. How Does a Trust Chain Differ from a Self-Signed Certificate?

A **self-signed certificate** can be signed by the private key corresponding to its own public key. It is commonly used for root CAs or test environments.

**Self-signed** does not mean **trusted**:

- A root CA is trusted because it was intentionally added to a trust store, not merely because its self-signature verifies.
- A server generating a self-signed certificate for `localhost` is not automatically trusted by public clients. Test clients accept it only when explicitly configured to trust that certificate.
- If an attacker generates a key pair and self-signed certificate for `api.example.com`, they still fail trust anchor and hostname checks on a properly configured client.

System components may use:

- **Public CAs:** suitable for public Internet HTTPS/WSS; mainstream clients include trust anchors managed by the runtime or OS.
- **Internal CAs:** suitable for internal organizational service networks; requires controlled distribution of the root CA into authorized clients' trust stores.
- **Direct self-signed certificates:** convenient for local tests; generally difficult to manage, distribute, and rotate across many services.

Note: a trust store containing many root CAs makes connecting convenient but widens the set of parties capable of issuing certificates accepted by the application. Add only purpose-appropriate CAs and strictly govern their private keys.

## 6. File Formats: PEM, DER, PKCS#12, JKS

File extensions are conventions; you must know the underlying structure of the file:

| Format | Typically Contains | Usage with Netty/JVM |
| --- | --- | --- |
| PEM (Base64 with headers) | Certificate, certificate chain, or private key | Netty `SslContextBuilder.forServer(certChainFile, keyFile)` supports suitable PEM files |
| DER (binary ASN.1) | Single certificate or key in binary encoding | Usually converted to PEM or fed into corresponding APIs |
| PKCS#12 (`.p12`/`.pfx`) | Private key, certificate, certificate chain, and metadata | Used with Java `KeyStore`/`KeyManagerFactory`/`TrustManagerFactory` |
| JKS | Legacy Java key store and trust store | Used via `KeyStore` API; PKCS#12 is generally preferred today for interoperability |

Example PEM structure:

```text
# server-fullchain.pem
-----BEGIN CERTIFICATE-----
... leaf data ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate data ...
-----END CERTIFICATE-----

# server-private-key.pem (separate file, must be protected)
-----BEGIN PRIVATE KEY-----
... PKCS#8 private key data ...
-----END PRIVATE KEY-----
```

When assembling a certificate chain file for Netty, place the **leaf first followed by intermediates**. In many APIs and deployment systems, this file is named `fullchain.pem`. The root CA belongs in the client's trust store and does not need to be appended to the file sent by the server.

Distinguish `BEGIN PRIVATE KEY` (unencrypted PKCS#8 private key), `BEGIN ENCRYPTED PRIVATE KEY` (password-protected PKCS#8), and legacy private key PEM formats; TLS providers/JDKs may restrict supported key formats. If TLS configuration fails to read a key, verify the exact PEM format and conversion tools needed. **Never place private key passwords directly in source code, repositories, or logs.**

## 7. Proving Server Ownership of the Private Key During Handshake

In TLS 1.3, the server sends its certificate chain during the handshake and generates a `CertificateVerify` signature using the private key matching the leaf certificate's public key. The client verifies that signature along with the certificate chain and host identity. Session keys protecting data are derived from the handshake, typically via ephemeral Diffie–Hellman.

```mermaid
sequenceDiagram
    participant C as Netty client
    participant S as Netty server
    C->>S: ClientHello (SNI, TLS versions, key share)
    S-->>C: ServerHello and protected handshake parameters
    S-->>C: Certificate (leaf + intermediates)
    S-->>C: CertificateVerify (signature with private key)
    S-->>C: Finished
    Note over C: Verify chain, validity, usage, host SAN, signature
    C->>S: Finished
    Note over C,S: Symmetric session keys protect application data
```

The diagram omits ephemeral key details, handshake encryption states, and failure paths. It captures the core principle: **the private key never crosses the wire**; the server proves possession of the private key cryptographically. If a private key leaks, another party can impersonate the server given matching certificates and control over connection routing.

### 7.1. The Private Key Must Match the Leaf Certificate

During deployment, a common mistake is pairing a new certificate with a private key from an older issuance. Compare the public key fingerprint extracted from the certificate against the public key derived from the private key:

```bash
openssl x509 -in server-cert.pem -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
openssl pkey -in server-private-key.pem -pubout -outform DER | openssl dgst -sha256
```

Both SHA-256 digests must match if the pair matches (after normalizing the public key to DER this way). The second command may prompt for a passphrase if the key is encrypted. Checking the public fingerprint **never** requires printing private key contents to the screen.

## 8. Creating a Test Certificate for localhost

For local practice, you can create a self-signed certificate for `localhost` using an OpenSSL build supporting `-addext`:

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 2 \
  -keyout localhost-key.pem \
  -out localhost-cert.pem \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

In shells that do not support `\` line continuations (such as PowerShell 5.1), run the same arguments on **one line**. The output is private key `localhost-key.pem` and certificate `localhost-cert.pem`.

This pair is strictly for learning and local testing:

- The certificate includes SAN entries for both `localhost` and `127.0.0.1`.
- It is self-signed, so the client **must be configured to trust this exact certificate** or use an appropriate test trust store.
- `-nodes` creates an unencrypted private key without a passphrase for local convenience; protect the file and do not use this pattern to store production keys.
- A two-day validity is chosen to make expiration testing easy; it is not a production issuance policy.

With a real internal CA, the workflow differs: generate a CSR from the server's public key, have the CA sign the leaf certificate, export the corresponding intermediate, and distribute the trust anchor to clients. **Never place a CA private key inside a Netty application**; operate the CA separately.

## 9. Configuring the Netty Server: Certificate Chain and Private Key

In Netty 4.1, `SslContext` represents reusable TLS configuration; when a new channel is accepted, create a dedicated `SslHandler` for that channel. The certificate chain file is loaded when building the context.

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

public final class ServerTlsConfig {
    private ServerTlsConfig() {}

    public static SslContext build() throws Exception {
        // Chain file: leaf first, then intermediates (if any).
        File chain = new File("secrets/server-fullchain.pem");
        File privateKey = new File("secrets/server-private-key.pem");

        return SslContextBuilder
                .forServer(chain, privateKey)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }
}
```

This example assumes the runtime/TLS provider supports the selected versions. TLS 1.3 requires a compatible JDK/TLS provider; if a configured protocol is unsupported, context creation or the handshake may fail. Verify your actual Netty, JDK, and provider versions. When a private key is password-protected, use the `forServer(chainFile, keyFile, keyPassword)` overload and retrieve the password from an appropriate secret manager.

Place `SslHandler` **before application codecs** to encrypt/decrypt from the head of the pipeline:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

public final class SecureWebSocketInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureWebSocketInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
                .addLast("tls", tlsContext.newHandler(ch.alloc()))
                .addLast("http", new HttpServerCodec())
                .addLast("httpAggregator", new HttpObjectAggregator(65536))
                .addLast("websocket", new WebSocketServerProtocolHandler("/ws"));
                // Add the application's WebSocket business handler at the end of the pipeline.
    }
}
```

This pipeline snippet illustrates the TLS integration point; real applications need business handlers and error handling. The sequence for WSS is **TCP connect → TLS handshake → HTTP Upgrade → WebSocket frames**. For a raw TCP protocol using a length-field codec, you must also place `SslHandler` before the framing codec so the codec sees only authenticated, decrypted plaintext.

Note: `SslContext` can be reused across many channels; `SslHandler` and `SSLEngine` must be created **fresh for each channel**. Never share a single `SslHandler` across connections.

## 10. Configuring the Netty Client: Trust Chain and Hostname Verification

A typical client requires two verification layers:

1. **Trust chain:** the server's certificate chains back to a CA/anchor trusted by the client.
2. **Endpoint identification:** that certificate matches the hostname the client is connecting to.

In a Netty application manually configuring `SslHandler`, do not call `trustManager(...)` alone and assume hostname verification is automatically enabled in every scenario. Set the hostname verification algorithm explicitly on the client's `SSLEngine`.

Example of a client connecting to a server using an internal CA:

```java
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;
import java.io.File;

public final class ClientTlsConfig {
    private final SslContext tlsContext;

    public ClientTlsConfig() throws Exception {
        // Must be a CA/trust anchor distributed over a trusted channel.
        tlsContext = SslContextBuilder.forClient()
                .trustManager(new File("trust/internal-root-ca.pem"))
                .build();
    }

    public void addTls(SocketChannel ch, String host, int port) {
        // host is the expected identity, e.g. "api.example.com".
        SslHandler tls = tlsContext.newHandler(ch.alloc(), host, port);

        SSLParameters parameters = tls.engine().getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        tls.engine().setSSLParameters(parameters);

        ch.pipeline().addFirst("tls", tls);
        // Add HTTP/WebSocket/client codecs only after TLS.
    }
}
```

In this snippet, `host` must be the expected domain name from application configuration, **not taken from an untrusted value returned by the peer**. When connecting by DNS name, peer host info also supports SNI selection so multi-domain servers pick the right certificate; verify SNI behavior on your TLS provider/JDK. For IP addresses, an appropriate IP-type SAN is required.

If using public CAs instead of an internal CA, let the client use the Java/TLS provider's default trust manager aligned with system policy. **Do not use `InsecureTrustManagerFactory.INSTANCE` or accept-all trust managers in production**: doing so bypasses certificate chain validation, letting an attacker stand up a fake TLS endpoint.

Setting `"HTTPS"` in `setEndpointIdentificationAlgorithm` is how JSSE's standard endpoint name verification algorithm is enabled for TLS connections; it is useful even when the upper protocol is WebSocket or a custom TCP protocol. Verify its effect with your actual TLS provider, especially when using the native OpenSSL provider instead of JDK SSL.

### 10.1. Why Does SNI Differ from Hostname Verification?

**Server Name Indication (SNI)** is a signal sent by the client to tell the server which certificate to select when an endpoint serves multiple domains. It does not authenticate the server.

**Hostname verification** is the client-side check comparing the SAN of the received server certificate against the host it intended to reach. Even with the right SNI, skipping hostname verification still allows accepting a certificate issued for a different domain.

If a Netty server needs multiple certificates per domain, configure `SniHandler` with a domain → `SslContext` mapping placed at the head of the pipeline. Each domain still needs its proper certificate chain and private key; clients must still verify the hostname.

## 11. Mutual TLS (mTLS): Authenticating Both Sides

Standard TLS authenticates **the server to the client**. With mTLS, the server also requires the client to present a certificate and prove possession of the client's private key. This is useful in service-to-service connections or internal systems needing transport-layer peer identification.

On the server:

```java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

SslContext mtlsServer = SslContextBuilder
        .forServer(
                new File("secrets/server-fullchain.pem"),
                new File("secrets/server-private-key.pem"))
        .trustManager(new File("trust/allowed-client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

On the client:

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

SslContext mtlsClient = SslContextBuilder.forClient()
        .trustManager(new File("trust/server-root-ca.pem"))
        .keyManager(
                new File("secrets/client-fullchain.pem"),
                new File("secrets/client-private-key.pem"))
        .build();

// When creating the client SslHandler, still enable hostname verification as in section 10.
```

Here:

- The server uses `trustManager(allowed-client-ca)` to validate the **client's** certificate chain.
- `ClientAuth.REQUIRE` mandates that the client provide a certificate; if missing or invalid, the handshake fails.
- The client uses `keyManager(...)` to send its certificate and prove possession of the client private key.
- The client **must still verify the server certificate and hostname** as in normal TLS connections.

A client certificate identifies the peer, but does not define all business permissions. After the handshake, the application must map the identity in the certificate (e.g., URI/DNS SAN per internal convention) to a service principal, check access permissions, revocation policies, and identity lifecycles. Do not treat an arbitrary `CN` in a certificate as sufficient proof for all permissions.

## 12. Checking the Handshake and Handling Errors in the Pipeline

TLS handshakes complete asynchronously. Business handlers should not treat a TCP connection that just fired `channelActive` as TLS-authenticated. `SslHandler` provides events and a future to monitor status.

Example event observer:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsHandshakeObserver
        extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent result =
                    (SslHandshakeCompletionEvent) event;

            if (result.isSuccess()) {
                // TLS complete: protocol/application steps may proceed.
                // For WSS, WebSocket HTTP Upgrade must still complete.
            } else {
                // Record metrics and sanitized cause, then close channel.
                ctx.close();
            }
        }

        super.userEventTriggered(ctx, event);
    }
}
```

Place the observer after `SslHandler` in the inbound pipeline to receive handshake events. In production, avoid logging sensitive data from handshakes and configure an appropriate handshake timeout. If certificates/keys change while a service is running, an existing context may keep using old certificate data for new connections; design **safe `SslContext` reloading** and atomic swapping, and manage native resources if required by the provider.

**Note on `EventLoop`:** do not load certificate files, call a secret manager over the network, or parse heavy trust stores inside per-connection handlers. Build and validate `SslContext` at startup or on a dedicated management thread, then reuse the ready context. Blocking operations can spike handshake latency across thousands of connections sharing the EventLoop.

## 13. Verifying Chains with OpenSSL Before Debugging Netty

When certificates come from an internal CA, verify their structure using:

```bash
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem server-cert.pem
```

This command checks the trust path against the supplied root CA and intermediate. It **does not automatically replace hostname verification in a Netty connection**. Depending on your OpenSSL version, you can add a hostname check option to verify:

```bash
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem \
  -verify_hostname api.example.com server-cert.pem
```

To observe a handshake with a running server, send SNI and verify hostname identity:

```bash
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname api.example.com
```

For an internal CA, add `-CAfile root-ca.pem` to specify the test trust anchor. Note: many versions of `s_client` may continue a handshake under certain configurations; always check the verification result and exit status when using it in automated tests.

Do not see `CONNECTED` and conclude verification succeeded: that may only indicate TCP connected. Likewise, seeing the server certificate does not prove the certificate is trusted or matches the host.

## 14. Common Errors and How to Distinguish Them

| Symptom | Possible Cause | Check and Remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Client lacks matching trust anchor; server did not send intermediate | Check client trust store, server PEM chain, leaf issuer |
| `CertificateExpiredException` / not-yet-valid certificate | Certificate expired, before `Not Before`, or clock skew | Check `-dates` and synchronize system clocks |
| `No subject alternative names matching ...` | SAN lacks required DNS/IP | Reissue leaf with matching SAN and enable endpoint identification |
| `bad_certificate`, `unknown_ca`, `certificate_unknown` | One peer rejected the other's certificate | Identify which side sent the alert; check issuer, EKU, CA, policy, and mTLS |
| Handshake fails due to key mismatch | Private key does not correspond to leaf certificate | Compare public key fingerprints of certificate and private key |
| `NotSslRecordException` | Plaintext HTTP/TCP sent to a TLS-expecting port | Check `https/wss`, port, and proxy TLS termination |
| Server returns certificate for a different domain | Wrong SNI or misconfigured virtual host | Check client SNI, certificate selection table on proxy/server |
| `no cipher suites in common` / protocol version error | Incompatible TLS provider, cipher suite, or version | Check JDK/OpenSSL/Netty configuration and TLS policies on both sides |
| Tests pass when skipping CA validation but fail in production | Tests used a trust-all manager | Add test CA properly and enable hostname verification in tests too |
| Server requires mTLS but client is rejected | Client sent no certificate or incompatible EKU/client CA | Check `ClientAuth.REQUIRE`, client `keyManager`, and server trust manager |

TLS errors are sometimes logged as a generic `SSLHandshakeException`; inspect the **root cause**, determine which side rejected the certificate, and compare trust store configurations on the relevant side. For Java TLS diagnostics in test environments, you can enable handshake debugging:

```text
-Djavax.net.debug=ssl:handshake
```

Handshake debug logs can expose sensitive system and identity metadata; do not enable verbose logging in production without strict controls.

## 15. Practice: Controlled Positive and Negative Verification

A small lab helps clarify the difference between **establishing a connection**, **verifying a certificate**, and **validating a hostname**.

### 15.1. Integration Scenarios

1. Generate `localhost-cert.pem` and `localhost-key.pem` per section 8; start a Netty server with `SslContextBuilder.forServer(...)`.
2. Create a Netty client with `trustManager(localhost-cert.pem)`, peer host `localhost`, and `setEndpointIdentificationAlgorithm("HTTPS")` enabled. Verify the handshake succeeds.
3. Keep the same trust manager, but change the peer host to a DNS name absent from the SAN. The client must reject due to **hostname mismatch**, even though it trusts the certificate.
4. Remove the localhost certificate from the test trust store; the client must reject because **no matching trust anchor can be found**.
5. Switch the server to an expired certificate or mismatched private key; verify whether the error occurs at context creation or during the handshake, depending on the fault.
6. With mTLS, enable `ClientAuth.REQUIRE` on the server; confirm a client without a certificate fails and a client with a server-trusted chain succeeds.

### 15.2. Distinguishing Handler Tests from Real TLS Tests

`EmbeddedChannel` is great for testing pipeline ordering, event handling, and post-decryption frame processing. However, it **does not replace real TLS handshake tests with sockets and TLS engines on both ends**. For lessons covering certificate chains and hostnames, write integration tests using Netty client/server over loopback with test certificates and an isolated trust store.

A minimal test matrix:

| Scenario | Trust Chain | SAN Host | Expected Outcome |
| --- | --- | --- | --- |
| Trusted CA, correct host, valid dates | Valid | Matches | Handshake succeeds |
| Untrusted CA, correct host | Invalid | Matches | Rejected |
| Trusted CA, wrong host | Valid | Mismatch | Rejected |
| Trusted CA, expired certificate | Expired | Matches | Rejected |
| mTLS server requires client cert, client lacks one | Client missing cert | N/A | Rejected |
| mTLS server requires client cert, client has valid authorized chain | Valid both ways | Server host matches | Handshake succeeds; business authorization checked separately |

Inspect the actual outcome of `SslHandshakeCompletionEvent` or `SslHandler.handshakeFuture()`, not just TCP connect. For WSS, also verify HTTP Upgrade succeeds before exchanging WebSocket frames.

## 16. Private Key Operations and Certificate Lifecycle

For a long-running Netty system, certificates and private keys must be governed as part of security operations:

- **Provisioning:** generate keys with approved tools; use policy-compliant sizes/algorithms, such as sufficiently strong RSA or client-compatible ECDSA.
- **Protection:** store private keys in a secret manager, HSM, or least-privilege file store; never commit them into Git, container images, log files, or build artifacts.
- **Distribution:** place the certificate chain on the server; distribute internal root CAs to client trust stores over authenticated channels. Avoid distributing server private keys to clients.
- **Renewal:** track certificate expiration, configure pre-expiration alerts, and automate issuance where appropriate. Renewal must update the certificate chain and corresponding private key together.
- **Rotation:** support controlled swapping of `SslContext` for new connections. Previously handshaken TLS connections do not automatically adopt new certificates simply because files on disk changed.
- **Revocation:** on suspected key compromise, rotate keys, replace certificates, execute revocation per your PKI, and evaluate clients still trusting old certificates. CRL/OCSP mechanisms or short-lived lifetimes must fit real operational policy.
- **Monitoring:** track handshake failures, days to expiration, CA identity, TLS versions, hostname/SNI errors, and sudden spikes in mTLS rejections. Never log plaintext keys, passwords, or secrets.

If using the native OpenSSL provider, pay close attention to resource lifecycle management of context objects according to your Netty and provider version; release them per API guidelines on context swap or shutdown. Never construct a new context per channel inside the `EventLoop`.

## 17. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "TLS already encrypts traffic so certificate checks aren't needed" | Encryption is only meaningful when peer identity and trust policy are verified |
| "If the server sends a root CA, the client must trust that root" | Trust anchors are a local client decision; peer-sent certificates never grant trust |
| "Self-signed certificates are always useless" | Self-signed certificates can work with properly distributed trust anchors; harder to manage at scale |
| "TrustManager validating the CA means hostname is verified" | Endpoint identification / hostname verification must also be enabled on the client |
| "Having the domain in CN is enough" | SAN is the standard field used for DNS/IP identity verification |
| "SNI is the same as hostname verification" | SNI helps the server pick a certificate; hostname verification decides whether the client accepts it |
| "mTLS automatically authorizes all operations" | mTLS authenticates the peer; applications must still map identities to business permissions |
| "The private key is inside the certificate chain" | The chain carries public certificates; the private key stays secret on the owning peer |
| "Certs and keys can be loaded in every EventLoop callback" | Build SSL contexts off blocking paths and reuse across connections |

## 18. Self-Check Exercises

1. A server sends only the leaf certificate without the intermediate; the client trusts only the root CA. Explain why some clients fail path building and how to fix it.
2. A Netty client trusts an internal CA that signed both `service-a.internal` and `service-b.internal`. Why is checking only the CA insufficient to protect a connection to `service-a.internal`?
3. You need to deploy the same service on `localhost`, `127.0.0.1`, and `api.test.internal`. Which SAN types should the certificate contain?
4. An mTLS server rejects a client certificate signed by another trusted CA. Which trust store needs adjustment and on which side?
5. After replacing `server-fullchain.pem` on disk, new TLS connections still see the old certificate. Describe how to manage the `SslContext` lifecycle for safe certificate updates.
6. Why is a passing `EmbeddedChannel` test suite insufficient to prove the client properly verifies SANs and trust paths against a real server?

### Suggested Answers

- (1) Include the exact intermediate in the chain sent by the server in leaf → intermediate order; the client keeps its own trust anchor.
- (2) The client must enable hostname verification to ensure the certificate SAN matches `service-a.internal`; a valid CA only proves who issued the cert and chain policy.
- (3) SANs `DNS:localhost`, `IP:127.0.0.1`, `DNS:api.test.internal`; CN does not replace SAN.
- (4) The server checks the client certificate chain via the **server's** trust manager; permit only policy-approved CAs rather than trusting all CAs automatically.
- (5) Build a new context from the valid cert/key/chain pair, validate it before handing over to new connections, and manage references and resources of the old context according to the provider.
- (6) Real TLS integration tests are needed because certificate path validation and endpoint identification occur inside the TLS engine/handshake, not just inside business handlers.

## 19. Conclusion

Three elements must be kept distinct: a **certificate** publishes a public key and identity metadata; a **private key** proves ownership of that identity and must always stay protected; a **trust chain** lets the peer verify a certificate back to a trust anchor it has chosen to trust. Verifying SAN/hostname is a critical separate requirement, while mTLS adds client authentication.

In Netty, properly configuring `SslContextBuilder` and `SslHandler`, verifying the peer host on the client, placing TLS before application codecs, reusing contexts, and testing real handshakes give TCP, HTTPS, and WSS connections a solid authentication foundation. This forms the basis for subsequent TLS topics such as handshake management, protocol configuration, dynamic certificate loading, and deployment hardening.

### References

- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280).
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6125 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc6125).
- [RFC 9525 — Service Identity in TLS (updates RFC 6125)](https://www.rfc-editor.org/rfc/rfc9525).
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Java SE API — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html).
