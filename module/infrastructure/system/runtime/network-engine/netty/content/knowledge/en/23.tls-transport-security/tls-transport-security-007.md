# Choosing TLS Protocols and Cipher Suites by Compatibility Policy in Netty

> **Chapter:** TLS and Transport Security  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Asynchronous TCP client/server with Netty; TLS is implemented via `SslContext` and `SslHandler`, operating in the pipeline alongside codecs, application handlers, EventLoop, and `ByteBuf` management.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TLS version**, **cipher suite**, **key exchange group**, **digital certificate**, and **signature algorithm**.
2. Choose version/cipher suite sets for three demand tiers: modern default, controlled compatibility, and legacy client exceptions.
3. Explain why policies generally prefer **TLS 1.3**, enabling **TLS 1.2** only when needed for compatibility with cipher suites providing **AEAD** and **ECDHE**.
4. Properly configure `SslContextBuilder`, `SslProvider`, `SslHandler`, handshakes, and server identity verification in Netty.
5. Check actual provider/JDK support, inspect the **negotiated** version and cipher suite, detect handshake failures, and roll out changes in phases.
6. Avoid security-weakening configurations: re-enabling TLS 1.0/1.1, using static RSA key exchange, disabling certificate verification, or crafting cipher lists incompatible with the provider.

## 2. What Does TLS Protect in a Netty Application?

When building a TCP, HTTPS, or WebSocket Secure (`wss://`) server with Netty, application data passes through a TLS layer before becoming wire bytes.

```mermaid
flowchart LR
    A[Netty Application] --> B[Encoders / business handlers]
    B --> C[SslHandler]
    C --> D[TCP transport]
    D --> E[Network]
    style C fill:#dbeafe,stroke:#2563eb
```

On the receiving path, data flows in reverse: TCP → `SslHandler` decrypts/verifies TLS records → application decoders/handlers. `SslHandler` must be added to the pipeline ahead of application protocol codecs on the inbound path; for HTTPS, `SslHandler` precedes `HttpServerCodec`; for `wss://`, the TLS handshake occurs **before** the HTTP Upgrade to WebSocket.

TLS provides:

- **Confidentiality:** network observers cannot read plaintext from a valid session.
- **Integrity:** modifications to TLS records are detected via authentication mechanisms.
- **Identity authentication:** the client verifies the server via certificate chain and hostname; with mTLS, the server also verifies the client certificate.
- **Session key exchange:** client and server derive session encryption keys without sending those keys in plaintext over the network.

TLS does not automatically replace user authentication, authorization, rate limiting, private key protection, or input validation. Strong ciphers also cannot save a client that has **disabled certificate verification**.

## 3. Understanding the Five Components of TLS Policy

| Component | Example | What Does It Determine? |
| --- | --- | --- |
| Protocol version | `TLSv1.3`, `TLSv1.2` | Handshake flow and set of cryptographic capabilities |
| Cipher suite | `TLS_AES_128_GCM_SHA256` | In TLS 1.3: AEAD and hash function tied to key schedule |
| Key exchange/group | X25519, secp256r1 | How shared secret is derived, supporting forward secrecy |
| Certificate/signature algorithm | RSA or ECDSA, SAN, chain | Proving peer identity and certificate trustworthiness |
| Application policy | ALPN, SNI, mTLS, hostname verification | Selected service and authorized peers |

**Specifically:** the meaning of *cipher suite* differs between TLS 1.2 and TLS 1.3.

### 3.1. TLS 1.2 Cipher Suites

Example:

```text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    │     │          │            │
    │     │          │            └── Hash/PRF: SHA-256
    │     │          └─────────────── AEAD Encryption: AES-128-GCM
    │     └────────────────────────── Handshake authentication using RSA cert
    └──────────────────────────────── ECDHE key exchange: ephemeral session keys
```

Suite names bundle several choices: key exchange, authentication mechanism, encryption algorithm, and hash function. `ECDHE` creates ephemeral session secrets, providing **forward secrecy**: later compromise of the server certificate's private key does not automatically decrypt previously recorded traffic, provided other security assumptions hold.

Do not confuse:

- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`: uses **ECDHE** for key exchange, RSA for authentication.
- `TLS_RSA_WITH_AES_128_GCM_SHA256`: uses **static RSA key exchange**; lacks equivalent forward secrecy. Do not select this suite for new configurations.

### 3.2. TLS 1.3 Cipher Suites

Example:

```text
TLS_AES_128_GCM_SHA256
    │       │       └── HKDF/key schedule hash
    │       └────────── AEAD: AES-GCM
    └────────────────── AES key length: 128-bit
```

TLS 1.3 cipher suite names **do not include** `ECDHE_RSA` or `ECDHE_ECDSA`: this version negotiates key exchange groups and signature algorithms in separate handshake extensions. Therefore, you cannot infer from `TLS_AES_128_GCM_SHA256` whether the server uses an RSA or ECDSA certificate.

TLS 1.3 uses modern AEAD modes, removes many legacy algorithms/mechanisms from the standard flow, and has a different handshake from TLS 1.2. It also supports resumption; **0-RTT early data**, if enabled, carries replay risks requiring explicit application policy and must never be automatically treated as safe for state-changing operations.

## 4. Setting Compatibility Policy by Target Clients

A service should not enable every version and cipher just so "any client can connect." Start from security requirements, inventory actual clients, and define an allowed set.

| Deployment Profile | Allowed Versions | Cipher Suites | When to Use |
| --- | --- | --- | --- |
| **Modern** | TLS 1.3 only | TLS 1.3 AEAD supported by provider | Organization-controlled clients/servers with verified compatibility |
| **Controlled compatibility** | TLS 1.3 + TLS 1.2 | TLS 1.3 AEAD; TLS 1.2 ECDHE + AEAD only | Public systems or valid clients not yet supporting TLS 1.3 |
| **Managed exceptions** | Separate endpoint/customers, assessed individually | Minimal set meeting requirements with upgrade roadmap | Customers on legacy runtimes unable to migrate immediately |

**The default policy should be TLS 1.3; enable TLS 1.2 purposefully if needed.** Never enable SSLv2/SSLv3, TLS 1.0, or TLS 1.1 to "rescue" old connections. If an organization must support obsolete devices, approve the exception at a risk-governance level, isolate its scope, and schedule retirement rather than weakening security for all clients.

### 4.1. Why Might TLS 1.2 Still Be Needed?

Although TLS 1.3 is widespread, long-lived integrated clients may run on JDKs, TLS libraries, OSes, or proxies that lack or have not enabled TLS 1.3. TLS 1.2 with ECDHE and AEAD remains acceptable when configured and tested carefully.

Do not infer solely from Java version numbers: TLS 1.3 capability depends on **JDK updates, JSSE providers, and runtime configuration**. A client behind a TLS proxy also behaves differently from a direct connection.

### 4.2. Algorithms to Exclude

On the server side, exclude the following from standard allowlists:

- **NULL, anonymous, EXPORT:** lack adequate confidentiality or authentication.
- **RC4, DES, 3DES:** legacy algorithms unsuitable for modern TLS configurations.
- **Static RSA key exchange:** lacks forward secrecy provided by ECDHE.
- **Legacy CBC suites:** prefer AEAD such as AES-GCM or ChaCha20-Poly1305; consider exceptions only after explicit assessment.
- **Deprecated TLS versions or "all supported ciphers":** runtime support does not mean secure enough to allow.

Never change policy to "whatever ciphers the provider supports" just to fix a handshake error.

## 5. Reference Cipher Suite Sets

### 5.1. TLS 1.3

Common IANA names:

| Cipher Suite | Characteristics | Recommendation |
| --- | --- | --- |
| `TLS_AES_128_GCM_SHA256` | AES-128-GCM, SHA-256 | Solid default choice for many environments |
| `TLS_AES_256_GCM_SHA384` | AES-256-GCM, SHA-384 | Use when policy mandates AES-256 |
| `TLS_CHACHA20_POLY1305_SHA256` | ChaCha20-Poly1305 | Beneficial on CPUs without AES hardware acceleration |

Not every SSL provider supports all three suites. Some providers include other TLS 1.3 suites such as AES-CCM, which should not be treated as universal compatibility requirements.

### 5.2. TLS 1.2

Select **ECDHE + AEAD** suites compatible with your certificate type and provider. For example:

| Cipher Suite | Typical Certificate Type | Notes |
| --- | --- | --- |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | RSA | ECDHE + AES-128-GCM |
| `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384` | RSA | ECDHE + AES-256-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | ECDSA | ECDHE + AES-128-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384` | ECDSA | ECDHE + AES-256-GCM |
| `TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256` | RSA | Depends on provider support |
| `TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256` | ECDSA | Depends on provider support |

You do not have to enable **both** RSA and ECDSA if the server holds only one certificate type; however, ensure an intersection exists among certificate algorithm, client-supported signature algorithms, and cipher suites. Holding an ECDSA certificate does not suddenly make an `ECDHE_RSA` cipher usable.

**Caution on suite names:** JDK/JSSE and OpenSSL-based providers may expose different names or supported lists. Cross-check exact names supported by Netty's provider rather than copying cipher strings from another reverse proxy into Netty assuming they work.

## 6. How Does the TLS Handshake Negotiate?

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server (SslHandler)
    C->>S: ClientHello: versions, suites, groups, SNI, ALPN
    S->>C: ServerHello: version, suite, key share
    S-->>C: Certificate and handshake authentication data
    C-->>C: Verify chain, hostname, and policy
    C->>S: Finish handshake / verification
    Note over C,S: Application data flows only after handshake succeeds
```

The diagram is a generalized model. TLS 1.2 and TLS 1.3 differ in message sequence and handshake encryption mechanisms.

For the handshake to succeed, both sides need an **intersection** of compatible capabilities:

- TLS versions permitted by both sides.
- A cipher suite compatible with the selected version.
- Compatible key exchange groups, signature algorithms, certificates, and identity data.
- Certificate trust policy, hostname, validity period, and mTLS (if applicable).
- ALPN when required by the application protocol, such as HTTP/2.

If a handshake fails, the cause is not necessarily "missing cipher." Expired certificates, SAN mismatches, missing intermediate chains, or untrusted CAs on the client can also cause failures.

### 6.1. ALPN and SNI

- **SNI (Server Name Indication):** the client provides the server name so the endpoint can pick the right certificate/TLS context, commonly used when multiple hostnames share an IP. Netty provides `SniHandler` for host-based configuration selection.
- **ALPN (Application-Layer Protocol Negotiation):** selects the application protocol such as `h2` or `http/1.1`. HTTP/2 over TLS has specific protocol requirements and forbidden cipher lists, so a "TLS-valid" cipher may still be invalid for HTTP/2.

SNI **does not replace** client-side hostname verification. In modern TLS, enabling or omitting SNI privacy extensions also has network metadata implications; never treat SNI as proof of authentication.

## 7. Server TLS Configuration in Netty

### 7.1. Creating a Reusable SslContext

In Netty 4.1, the server can build `SslContext` once and reuse it across connections. This example selects the JDK provider to illustrate a stable, easy-to-deploy API:

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SupportedCipherSuiteFilter;

import java.io.File;
import java.util.Arrays;
import java.util.List;

final class ServerTlsPolicy {
    private static final String[] PROTOCOLS = {
        "TLSv1.3", "TLSv1.2"
    };

    private static final List<String> CIPHERS = Arrays.asList(
        // TLS 1.3
        "TLS_AES_128_GCM_SHA256",
        "TLS_AES_256_GCM_SHA384",
        "TLS_CHACHA20_POLY1305_SHA256",

        // TLS 1.2, RSA certificate
        "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",

        // TLS 1.2, ECDSA certificate
        "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384"
    );

    static SslContext create(File certChainPem, File privateKeyPem)
            throws Exception {
        return SslContextBuilder.forServer(certChainPem, privateKeyPem)
            .sslProvider(SslProvider.JDK)
            .protocols(PROTOCOLS)
            .ciphers(CIPHERS, SupportedCipherSuiteFilter.INSTANCE)
            .build();
    }
}
```

In production configurations, certificate/private key sources may be PEM files, container-mounted secrets, or approved key management mechanisms. Never commit private keys to a repository.

**Meaning of the options:**

- `.protocols("TLSv1.3", "TLSv1.2")` is a **version allowlist**, not merely a hint. For TLS 1.3-only environments, configure only `TLSv1.3`.
- `.ciphers(..., SupportedCipherSuiteFilter.INSTANCE)` drops suites reported as unsupported by the provider. That is a compatibility filter **rather than proof that strong policy was preserved**.
- `.sslProvider(SslProvider.JDK)` selects JSSE; when switching to a native provider like `OPENSSL`, re-verify enabled ciphers/protocols and provider behavior.
- `SslContext` is created and reused; each connection requires its own `SslHandler`/`SSLEngine`.

**Important:** `SupportedCipherSuiteFilter` may silently drop part of your allowlist. If a service mandates "TLS 1.3 with AES-256" and the provider lacks support, the system must **raise a configuration error or refuse to start** rather than silently running with a different cipher set. Inspect the enabled set on `SSLEngine` in the actual deployment environment and write tests asserting policy.

### 7.2. Placing SslHandler Properly in the Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

final class SecureWebSocketInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext serverTls;

    SecureWebSocketInitializer(SslContext serverTls) {
        this.serverTls = serverTls;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        // TLS precedes HTTP and WebSocket on the inbound path.
        pipeline.addLast("tls", serverTls.newHandler(ch.alloc()));
        pipeline.addLast("http", new HttpServerCodec());
        pipeline.addLast("httpAggregator",
            new HttpObjectAggregator(64 * 1024));
        pipeline.addLast("ws",
            new WebSocketServerProtocolHandler("/ws"));

        // Business handlers are added after this.
    }
}
```

Both TLS handshakes and writes are asynchronous on the EventLoop. Never call `sync()` or `await()` on the handshake future inside a handler running on the EventLoop, as that can block other connections.

### 7.3. Recording the Negotiated Result

Configuring multiple permitted suites differs from which suite was actually selected. After a successful handshake, read the **negotiated** TLS session parameters from `SSLSession`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.ssl.SslHandler;

void observeHandshake(ChannelHandlerContext ctx, SslHandler tls) {
    tls.handshakeFuture().addListener(future -> {
        if (future.isSuccess()) {
            String protocol = tls.engine().getSession().getProtocol();
            String cipher = tls.engine().getSession().getCipherSuite();

            // Record only permitted metrics/logs.
            // E.g.: tls_handshake_success{protocol,cipher}++
            recordNegotiatedTls(protocol, cipher);
        } else {
            // Log only categorized error, never keys or secrets.
            recordHandshakeFailure(future.cause());
            ctx.close();
        }
    });
}

// recordNegotiatedTls/recordHandshakeFailure are supplied by the application.
```

In practice, register the listener once `SslHandler` is in the pipeline, handle failures per application policy, and ensure metric-recording errors cannot break the EventLoop. Do not mistake `getEnabledProtocols()` for negotiated results: it only reflects what the engine allows at inspection time.

## 8. Netty Client Configuration: Strong Ciphers Must Accompany Identity Verification

A secure TLS server is insufficient if the client accepts any certificate or skips hostname verification. A TLS-enabled HTTP/WebSocket/TCP client typically needs:

1. An appropriate trust store (public CAs or trusted private CA).
2. Chain, certificate validity, and hostname/SAN verification.
3. Protocols/cipher suites in the allowlist and supported by the provider.
4. Target hostname matching the identity the application intends to contact.

Example using the JSSE provider:

```java
import io.netty.channel.Channel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SupportedCipherSuiteFilter;

import javax.net.ssl.SSLParameters;
import java.util.Arrays;

final class ClientTlsPolicy {
    static SslContext create() throws Exception {
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .ciphers(Arrays.asList(
                "TLS_AES_128_GCM_SHA256",
                "TLS_AES_256_GCM_SHA384",
                "TLS_CHACHA20_POLY1305_SHA256",
                "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
                "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256"
            ), SupportedCipherSuiteFilter.INSTANCE)
            // Keep default JDK certificate verification.
            .build();
    }

    static void addTls(Channel ch, SslContext tls,
                       String dnsName, int port) {
        SslHandler handler = tls.newHandler(ch.alloc(), dnsName, port);

        // Example for JSSE: verify peer against endpoint DNS name.
        SSLParameters params = handler.engine().getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");
        handler.engine().setSSLParameters(params);

        ch.pipeline().addFirst("tls", handler);
    }
}
```

- `dnsName` must be the expected hostname from application configuration, e.g. `api.example.com`, not a name inferred from an untrusted source.
- `newHandler(alloc, dnsName, port)` supplies peer host/port information; with a compatible provider, it supports SNI setup. **SNI does not automatically replace** `setEndpointIdentificationAlgorithm("HTTPS")` in the JSSE example.
- Do not use `InsecureTrustManagerFactory.INSTANCE` or custom trust-all managers in real environments; those skip certificate checks and open the door to man-in-the-middle attacks.
- If the server uses an internal CA, configure the organization's trust store instead of disabling verification. With mTLS, add client key/certificate and configure server client-auth independently of cipher suites.
- The `HTTPS` hostname verification algorithm can be used for many DNS-based TLS client protocols; if the application has special identity policies, define corresponding verification criteria clearly.

For Netty clients using a non-JDK provider, inspect that engine's endpoint identification capability and use the verification mechanism supported by the library/provider; never assume all providers behave like JSSE.

## 9. Checking JDK and SSL Provider Capabilities

The lists in code represent **policy intent**. Actual capabilities depend on:

- The JDK build and JSSE security provider version/configuration.
- The Netty version, whether the native `OPENSSL` provider is used, and the native cryptographic library version.
- CPU and AES acceleration support, organizational cryptographic policies, and system configuration.
- Server certificate type, private key, key exchange groups, and ALPN.
- JDK security properties that can disable versions/ciphers even when APIs list their names.

You can inspect what the runtime supports and has enabled on the engine of an `SslHandler` **already added to a pipeline**:

```java
import io.netty.handler.ssl.SslHandler;
import io.netty.channel.Channel;
import javax.net.ssl.SSLEngine;

import java.util.Arrays;

void inspectTls(Channel channel) {
    SslHandler handler = channel.pipeline().get(SslHandler.class);
    if (handler == null) {
        throw new IllegalStateException("Channel has no SslHandler");
    }

    SSLEngine engine = handler.engine();
    System.out.println("Supported protocols: " +
        Arrays.toString(engine.getSupportedProtocols()));
    System.out.println("Enabled protocols: " +
        Arrays.toString(engine.getEnabledProtocols()));
    System.out.println("Enabled ciphers: " +
        Arrays.toString(engine.getEnabledCipherSuites()));
}
```

This snippet only **reads** the existing engine and does not create or release a new one. Keep closing of `SslHandler`/engine tied to Netty's pipeline lifecycle; especially avoid double-releasing when using reference-counted native providers. Checking enabled sets at initialization and checking negotiated outcomes after the handshake are complementary checks.

Do not log long cipher lists in production on every connection; log provider identification, enabled sets once at startup, and handshake results as bounded-cardinality metrics.

### 9.1. Compatibility Testing with Real Connections

Test at least three groups:

| Simulated Client | Expected Outcome |
| --- | --- |
| TLS 1.3 only, valid modern ciphers | Handshake succeeds and selects TLS 1.3 |
| TLS 1.2 only, valid ECDHE + AEAD | Succeeds if endpoint permits TLS 1.2 |
| TLS 1.0/1.1 only, or weak suites only | Rejected per policy |
| Valid TLS 1.2 but untrusted certificate | Client rejects |
| Valid TLS 1.3 but SAN does not match host | Client rejects |
| mTLS required but client lacks suitable cert | Server rejects |
| ALPN requires HTTP/2 with no shared protocol | HTTP/2 connection is not established as expected |

`EmbeddedChannel` is useful for verifying handler ordering and pipeline event handling; however, it **does not replace** real TLS handshake testing between client and server using production-like runtimes and certificates.

Example CLI commands to test an illustrative endpoint:

```bash
# Test TLS 1.3 negotiation capability
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_3 -brief

# Test TLS 1.2 negotiation capability
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 -brief

# Force a TLS 1.2 cipher to verify policy permits it
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 \
  -cipher 'ECDHE-RSA-AES128-GCM-SHA256' -brief
```

OpenSSL `-cipher` names for TLS 1.2 may differ from Java IANA names. For TLS 1.3, OpenSSL uses `-ciphersuites` rather than `-cipher`. Hostname and chain checks during CLI tests must enable appropriate verification flags; a single successful handshake alone is **not** enough to conclude the server has the right identity.

A critical test is verifying that disallowed protocols **are actually rejected**, rather than only inspecting input lists in source code.

## 10. When Handshakes Fail: Layered Diagnostics

### 10.1. Distinguishing Common Causes

| Indicator | Cause Category to Check |
| --- | --- |
| `protocol_version` or "no appropriate protocol" | No mutually permitted TLS version |
| `handshake_failure`, "no cipher suites in common" | No overlap in ciphers/groups/cert/signatures, or blocked by policy |
| `unknown_ca`, "PKIX path building failed" | Invalid CA/trust store or certificate chain |
| `certificate_unknown`, hostname mismatch | SAN/hostname, certificate validity, chain, or peer policy |
| TLS handshake succeeds but HTTP/2 fails to start | ALPN or HTTP/2 cipher/protocol policy |
| Fails only for a subset of devices | Differences in TLS runtime, SNI/ALPN, CA store, clock, or TLS proxy |

Error messages vary across providers, and some alerts are generic. Combine server/client logs, controlled packet traces, and compatibility matrices; avoid concluding from a single exception string alone.

### 10.2. Bounding Handshake Time

A client can open a TCP connection and stall the TLS handshake. `SslHandler` provides a handshake timeout to avoid holding resources indefinitely:

```java
SslHandler handler = serverTls.newHandler(channel.alloc());
handler.setHandshakeTimeoutMillis(10_000L);
pipeline.addFirst("tls", handler);
```

Ten seconds is an example, not an optimal value for every network. Timeout values must balance actual network conditions, connection limits, load capacity, rate limiting, and channel-closing policies on handshake failure.

## 11. Rolling Out Policy Changes Without Disrupting Valid Clients

When raising the minimum from TLS 1.2 to TLS 1.3-only, or removing certain TLS 1.2 ciphers, follow a structured process:

1. **Inventory:** record negotiated versions/ciphers, client types, JDK/SDKs, TLS proxies, and handshake failure rates. Separate direct client traffic from traffic arriving via load balancers.
2. **Define allowlist:** pick sufficiently strong versions/ciphers, identify genuine exceptions, and set upgrade deadlines. Store policy in version-controlled configuration.
3. **Test:** run representative clients with concrete runtime versions, real certificate chains, SNI/ALPN, and expected failure cases.
4. **Canary:** deploy the policy to a small subset of endpoints/nodes; measure success rate, handshake errors, handshake duration, and CPU impact.
5. **Expand:** widen rollout once metrics meet targets; synchronize load balancer/proxy changes with backends when both terminate or originate TLS.
6. **Retire exceptions:** upgrade legacy clients, remove expired allowances, and document decisions and verification criteria.

If forced to isolate an endpoint for a legacy client, restrict access, data scope, and lifetime. Do not weaken the main endpoint to solve an edge compatibility case.

**Reminder about open connections:** changing `SslContext` normally applies to **new handshakes**. Active TLS connections do not automatically renegotiate under the new allowlist simply because the application swaps contexts. During rollout evaluation, distinguish existing sessions from new connections.

## 12. Common Pitfalls

| Pitfall | Why It Is Problematic | Remediation |
| --- | --- | --- |
| Configuring ciphers only, leaving TLS 1.0/1.1 to runtime defaults | May permit non-compliant protocols | Allowlist both versions and ciphers |
| Assuming TLS 1.3 ciphers look like `ECDHE_RSA...` | Misunderstands how TLS 1.3 separates cryptography | Separate cipher, key group, and signature algorithm |
| Using `TLS_RSA_WITH_AES_128_GCM_SHA256` because it has GCM | Static RSA key exchange lacks forward secrecy | Choose ECDHE + AEAD for TLS 1.2 |
| Seeing a cipher in `getSupportedCipherSuites()` and assuming it is enabled | Supported ≠ enabled ≠ negotiated | Check all three and test handshakes |
| `SupportedCipherSuiteFilter` strips required ciphers yet server still starts | Policy may weaken or lose connectivity | Fail-closed validation for mandatory requirements |
| Client disables hostname/CA verification | Vulnerable to MITM despite strong ciphers | Proper trust store and SAN/host verification |
| Picking ciphers without checking certificate type | No matching authentication suite during handshake | Match RSA/ECDSA, signature algorithms, and suites |
| Calling `sync()` inside EventLoop | Can block multiple channels | Use `handshakeFuture().addListener(...)` |
| Testing only TCP connect | TLS handshake may still fail | Test handshake, cert verification, and app protocol |
| Sharing one `SslHandler` across channels | Handler/engine holds per-session state | Share `SslContext`, create a new handler per channel |
| Using strong cipher suites with a leaked private key | Endpoint authentication can still be spoofed | Protect/rotate private keys and monitor certificates |

## 13. Example Policy Decision for a Real Service

Suppose a Netty service exposes `wss://stream.example.com` for an internal dashboard and several integration systems.

**Collected data:** the new dashboard connects using TLS 1.3; Partner A still requires TLS 1.2 using ECDHE_RSA + AES-GCM; Partner B supports only TLS 1.0.

**Decision:**

- The primary endpoint enables **TLS 1.3 + TLS 1.2** with the AEAD allowlist described above; Partner A continues connecting.
- Do not enable TLS 1.0 on the primary endpoint; require Partner B to upgrade. If temporary mitigation is mandatory, place it behind an isolated exception workflow with an expiration date and reduced risk scope.
- Once Partner A upgrades its runtime, roll out a TLS 1.3-only canary endpoint and migrate traffic.
- In each phase, measure actual `SSLSession.getProtocol()` and `getCipherSuite()`, alongside handshake failures and reconnect rates.

Thus "compatibility" becomes a data-driven, bounded, verifiable decision rather than opening every algorithm the runtime happens to support.

## 14. Self-Check Questions

1. Does the TLS 1.3 cipher `TLS_AES_128_GCM_SHA256` tell you whether the server uses an RSA or ECDSA certificate? Why or why not?
2. What is the security difference between `TLS_RSA_WITH_AES_128_GCM_SHA256` and `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`?
3. Why does `getSupportedCipherSuites()` not prove a cipher is actively used?
4. In Netty, when creating `SslHandler` for HTTPS/WSS, where must it sit in the pipeline?
5. If a client enables TLS 1.3 and AES-GCM but disables hostname verification, what risk remains?
6. When a TLS 1.2 client fails the handshake despite sharing a cipher, what additional factors should you inspect?
7. How do you verify that a new policy still allows valid clients while genuinely rejecting TLS 1.0/1.1?
8. Why should you share `SslContext` while creating a dedicated `SslHandler` for each `Channel`?

## 15. References

- **RFC 8446:** *The Transport Layer Security (TLS) Protocol Version 1.3* — TLS 1.3 version, handshake, AEAD, key schedule.
- **RFC 5246:** *The Transport Layer Security (TLS) Protocol Version 1.2* — TLS 1.2 protocol structure.
- **RFC 9325:** *Recommendations for Secure Use of TLS and DTLS* — practices for choosing secure versions/ciphers.
- **Netty 4.1 API:** `SslContextBuilder`, `SslProvider`, `SslHandler`, `SupportedCipherSuiteFilter`, `SniHandler`.
- **Java JSSE:** `SSLEngine`, `SSLParameters`, and `SSLSession` — inspecting configuration and verifying peer identity.

> Illustrative policies must be validated against the JDK, Netty, crypto provider, and security requirements of the target runtime. A sound configuration must be verified through a **real handshake**, not merely by the lists entered in code.
