# Choosing Protocols and Algorithms According to Current Policy

## 1. Objective: Configuring TLS with a Verifiable Policy

A Java application using TLS needs to do more than just "open an HTTPS connection". It must **select the right protocols, cryptographic cipher suites, identity, trust, and verification conditions**, while **rejecting** any peer that supports only disallowed configurations. If SSLv3, TLS 1.0/1.1, or an insecure cipher suite can be arbitrarily re-enabled to get past handshake errors, TLS no longer serves its purpose of protecting connections.

**`javax.net.ssl.SSLParameters`** has existed since **Java 6** and remains a current API in **Java SE 26**. However, how it is applied must follow **current** security guidance rather than teaching legacy Java 6 choices as recommendations for new products.

A practical TLS policy should answer:

- **Protocol floor**: require **TLS 1.3 only**, or allow **TLS 1.2** for still-supported clients?
- **Cipher suites**: permit **AEAD** such as AES-GCM and ChaCha20-Poly1305; if TLS 1.2 is used, require **ECDHE** for forward secrecy.
- **Authentication**: verify the server certificate chain **and** hostname; if using mTLS, verify the client certificate and application permissions.
- **Algorithms beyond the cipher suite**: certificate signatures, key sizes, key exchange groups, signature schemes, and PKIX/JDK security policies.
- **Providers/versions**: which algorithms are **supported** by the JDK/provider, which are **enabled by default**, and which are **prohibited** by security properties?
- **Fail closed**: if the runtime cannot satisfy a required version/suite in the policy, **never automatically downgrade** to an older version.
- **Evidence**: inspect `SSLSession.getProtocol()` and `getCipherSuite()` after the handshake, rather than looking only at the configured list.

### Learning Outcomes

You will:

1. Distinguish `SSLContext.getSupportedSSLParameters()` from `getDefaultSSLParameters()`.
2. Choose **TLS 1.3** as the priority, keeping **TLS 1.2** only when genuinely needed for compatibility and approved.
3. Choose TLS 1.3 AEAD suites and TLS 1.2 `ECDHE_RSA/ECDHE_ECDSA + AES_GCM`, and understand why RSA key transport, CBC/RC4/3DES, and NULL/anonymous ciphers must be eliminated.
4. Distinguish **TLS 1.3** cipher suites from **TLS 1.2** cipher suites; do not infer key exchange/cert type from a TLS 1.3 cipher name.
5. Understand Java's policy layers: `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.tls.legacyAlgorithms`, and `SSLParameters.setAlgorithmConstraints`.
6. Apply policy to `SSLSocket`, `SSLServerSocket`, `SSLEngine`, and HTTP stacks with corresponding APIs.
7. Design an allowlist **intersected with default-enabled and supported**; reject an empty set rather than enabling legacy options automatically.
8. Avoid confusing `SNI`/ALPN with certificate validation/hostname verification and never use trust-all.
9. Compile/run **two Java 17+ examples**: TLS policy selection and a real TLS 1.3 handshake with a negative protocol test.
10. Design integration tests, audits, certificate rotation, and JDK/provider upgrade workflows.

~~~text
                    Product Security Policy
                  (versions, suites, trust, identity)
                                |
              +-----------------+--------------------+
              |                                      |
              v                                      v
      SSLContext/provider                      PKI trust / cert
        defaults+supported                    path, hostname, EKU
              |                                      |
              v                                      |
       Policy allowlist                               |
              |                                      |
              +---------- SSLParameters --------------+
                                   |
                       apply before handshake
                                   |
                     +-------------+-------------+
                     |                           |
                  SSLSocket                  SSLEngine
                     |                           |
                     +-------------+-------------+
                                   |
                      TLS handshake / negotiate
                                   |
                     +-------------+-------------+
                     |                           |
            succeeds per policy             incompatible
                     |                           |
                     v                           v
             SSLSession protocol            SSLHandshakeException
             SSLSession cipher suite         fail closed, no fallback
~~~

## 2. Current TLS Versions: TLS 1.3 First, TLS 1.2 Conditionally

According to current **OWASP Transport Layer Security Cheat Sheet** guidance, default to **TLS 1.3** and optionally support **TLS 1.2** when compatibility requires it. **TLS 1.0/TLS 1.1 have been formally deprecated by RFC 8996**; SSLv2/SSLv3 are also unused. Legacy protocols have known risks, and downgrading to them is not a valid compatibility fix.

| Protocol | Use for New Designs? | Explanation |
| --- | --- | --- |
| `TLSv1.3` | **Preferred** | Modern version with improved handshake and cipher suite design |
| `TLSv1.2` | **Only when needed and approved** | Can be well-secured with ECDHE + AEAD and appropriate certificate policy |
| `TLSv1.1` | **No** | Deprecated; unsuitable for modern policies |
| `TLSv1` | **No** | Deprecated; unsuitable for modern policies |
| `SSLv3` / SSLv2 | **No** | Legacy SSL protocols; insecure |
| `SSLv2Hello` | **Do not use as an app policy choice** | Legacy compatibility format, not a TLS security baseline |

**Do not** state that TLS 1.2 is always weak or must be deleted everywhere: it can still satisfy certain systems/standards when paired with appropriate cipher suites, groups, certificates, and algorithms. However, **do not keep TLS 1.2 simply because the provider supports it**; there must be an explicit interoperability need and a clear deprecation lifecycle.

### 2.1. Two Useful Policy Profiles

**Profile A — TLS 1.3 only:** for new endpoints that can mandate modern clients, control integrations fully, and have minimal legacy interoperability needs.

~~~java
params.setProtocols(new String[]{"TLSv1.3"});
~~~

**Profile B — TLS 1.3 + TLS 1.2:** deliberately for clients that still rely on TLS 1.2 and are approved. Strong TLS 1.2 cipher suites must be selected, not all supported suites.

~~~java
params.setProtocols(new String[]{"TLSv1.3", "TLSv1.2"});
~~~

These two snippets are **not standalone programs**; `params` is an `SSLParameters`. They **only declare the allowed list** and do not prove a handshake succeeds. The runnable examples verify policy/ciphers and confirm the negotiated protocol.

### 2.2. "Prefer TLS 1.3" Does Not Mean the Application Decides Alone

Both sides negotiate a common version from the versions accepted by each side and the TLS stack's policy. You cannot force a TLS 1.2-only server to accept TLS 1.3 by passing `"TLSv1.3"` on the client. Without an intersection, the handshake must fail.

### 2.3. Never Create a Downgrade Fallback Loop to Lower Protocols

~~~java
// ANTI-PATTERN: Do not do this in new applications.
try {
    connectWith("TLSv1.3");
} catch (Exception ignored) {
    connectWith("TLSv1"); // Insecure downgrade.
}
~~~

This is pseudo-code illustrating a **mistake**, not a runnable program. Instead of falling back arbitrarily, classify why the handshake failed (version/cipher/certificate/hostname/network), fix valid peers, or isolate exceptional systems behind a separate security policy.

## 3. A Cipher Suite Is Not Merely an "Encryption Algorithm"

A TLS cipher suite defines a set of cryptographic parameters. The meaning of a suite name **differs between TLS 1.3 and TLS 1.2**.

### 3.1. TLS 1.3 Cipher Suites

Examples of modern AEAD choices:

| JSSE/TLS Name | Data Encryption | Associated Hash/KDF |
| --- | --- | --- |
| `TLS_AES_128_GCM_SHA256` | AES-128-GCM | SHA-256 |
| `TLS_AES_256_GCM_SHA384` | AES-256-GCM | SHA-384 |
| `TLS_CHACHA20_POLY1305_SHA256` | ChaCha20-Poly1305 | SHA-256 |

**AEAD** (*Authenticated Encryption with Associated Data*) protects both **confidentiality and integrity** of records by design. TLS 1.3 removes older TLS cipher suites such as RC4, CBC, NULL, and RSA key transport from the TLS 1.3 suite set.

**Important:** a TLS 1.3 suite name such as `TLS_AES_128_GCM_SHA256` **does not indicate** whether the certificate is signed with RSA or ECDSA or which key exchange group was used. TLS 1.3 negotiates key-exchange groups and authentication/signature schemes **through separate extensions/layers**. Thus you cannot infer "server uses RSA key exchange" just because its certificate holds an RSA key.

### 3.2. TLS 1.2 Cipher Suites (When Truly Needed)

Examples of suites with ephemeral key exchange and AEAD:

| TLS 1.2 Cipher Suite | Meaning |
| --- | --- |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | ECDHE forward secrecy, RSA certificate authentication, AES-GCM |
| `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384` | ECDHE + RSA cert, AES-256-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | ECDHE + ECDSA cert, AES-128-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384` | ECDHE + ECDSA cert, AES-256-GCM |

Distinguish **`ECDHE_RSA`** (ephemeral ECDHE key agreement, RSA certificate authentication) from **`TLS_RSA_WITH_...`** (legacy RSA key transport, **lacking forward secrecy**). `RSA` inside `ECDHE_RSA` does not mean RSA key transport is being used.

Applications should not enable all TLS 1.2 cipher suites simply because they appear in `getSupportedCipherSuites()`; select approved ECDHE+AEAD suites matching the peer's certificate type and deployment.

### 3.3. Choices That Must Not Be Included in Current Policy

- `TLS_RSA_WITH_*` (static RSA key transport, lacks forward secrecy).
- `TLS_DH_*`/`TLS_ECDH_*` static key exchange variants (lack forward secrecy).
- `TLS_*_anon_*` (no server authentication, vulnerable to MITM).
- `TLS_*_NULL_*` (no payload encryption).
- `TLS_*_EXPORT_*` (suites weakened under old export restrictions).
- RC4, DES/3DES, and CBC suites when designing new endpoints; strongly prefer AEAD.
- SSLv2/3, TLS 1.0/1.1, and cryptographic signatures/certificates prohibited by enterprise security policy.

Java documentation may still list legacy names to explain compatibility/providers; **a name's presence in Javadoc is not security approval**.

### 3.4. Is AES-128-GCM "Less Secure" Because It Is Not AES-256?

AES-128-GCM is a strong AEAD cipher defined in TLS 1.3; choosing AES-256-GCM for every endpoint is not mandatory. Organizational policy, compliance, hardware acceleration, performance, and compatibility can drive the choice. Do not judge the entire security of handshake/certificate/trust purely from symmetric key length.

### 3.5. Should ChaCha20-Poly1305 Be Enabled?

`TLS_CHACHA20_POLY1305_SHA256` is a modern TLS 1.3 AEAD suite, advantageous on devices without hardware AES acceleration. If the JDK/provider and peers support it and enterprise policy allows it, it can be included in the allowlist. The Java example in Section 10 checks that it **is present in default-enabled and supported** before configuring it, rather than assuming every JVM includes it.

## 4. Forward Secrecy and Key Exchange Groups

**Forward secrecy** means that later compromise of a long-term key does not automatically allow decrypting previously recorded session traffic, provided the handshake/ephemeral secrets meet the required conditions. TLS 1.2 uses ECDHE suites for this property; TLS 1.3 supports (EC)DHE and modern session resumption mechanisms. **Do not claim every PSK-only TLS 1.3 handshake has forward secrecy**: the mode and actual shared secrets still matter.

### 4.1. Current Named Groups

Groups commonly considered depending on JDK/provider/compliance:

- `x25519` — a strong ECDHE group, typically offering good performance.
- `secp256r1` — NIST P-256, common and widely supported.
- `secp384r1` — NIST P-384, suitable for specific compliance policies.

Do not assume a provider-supported group satisfies every requirement; evaluate enterprise standards and interoperability. For post-quantum/hybrid key exchange policies in newer JDKs/providers, check documentation for the **exact runtime version**, rather than assuming Java 17 has those APIs/implementations.

### 4.2. Java 17 and Newer APIs

`SSLParameters` has had `setAlgorithmConstraints(AlgorithmConstraints)` since earlier Java releases, adding constraints on top of runtime constraints. However, higher-level methods such as `setNamedGroups(...)` and `setSignatureSchemes(...)` appeared in newer JDKs; **do not write Java 17 code calling methods that do not exist there**.

There are system/provider-specific properties (such as `jdk.tls.namedGroups` in SunJSSE) allowing administrators to tune groups, yet you should not hardcode an arbitrary group list that prevents future TLS upgrades. **Test the exact target JDK/provider before tuning** and keep authoritative platform-level security policies intact.

### 4.3. A Safe Cipher Suite Cannot Compensate for Weak Keys/Certificates

A TLS handshake also depends on RSA/ECDSA key strength, signature schemes, PKIX paths, certificate usages, trust anchors, and hostnames. `TLS_AES_128_GCM_SHA256` does not make a forged, expired, or SAN-mismatched certificate trustworthy. In production, verify both identity and mTLS requirements, not just the cipher.

## 5. JDK Security Properties: A Defense Layer You Should Not Disable

### 5.1. Control Layers

| Layer | Example | Meaning |
| --- | --- | --- |
| Application policy | `SSLParameters.setProtocols/setCipherSuites` | Selects only from app-approved sets |
| Default-enabled policy | `SSLContext.getDefaultSSLParameters()` | Defaults enabled by provider/JDK |
| Capability | `SSLContext.getSupportedSSLParameters()` | What the implementation recognizes/supports |
| TLS disable policy | `Security.getProperty("jdk.tls.disabledAlgorithms")` | SunJSSE blocks disabled algorithms/protocols |
| Certificate path policy | `jdk.certpath.disabledAlgorithms` | Constrains algorithms/key sizes/certs during CertPath validation |
| Legacy preference | `jdk.tls.legacyAlgorithms` | Marks legacy algorithms; do not treat as modern |
| Application constraints | `SSLParameters.setAlgorithmConstraints(...)` | Additional restrictions for the endpoint |
| Enterprise/config/runtime | `java.security`, provider policies, truststores | May enforce stricter constraints than the app |

Core rule of Oracle JSSE: an application **can put** a cipher suite into its enabled list via the setter, yet **cannot use it in a handshake if `jdk.tls.disabledAlgorithms` forbids it**. Conversely, not everything **supported** is **enabled by default**.

### 5.2. Supported, Enabled, and Negotiated Are Not the Same

~~~text
Supported (provider capable)
       |
       v
Enabled by JDK/provider defaults
       |
       v
Application restricts via policy allowlist
       |
       v
JDK security / algorithm constraints / trust rules
       |
       v
Intersection with peer during handshake
       |
       v
Negotiated (SSLSession.getProtocol/getCipherSuite)
~~~

**A getter does not prove the handshake outcome.** After connecting, verify the protocol/cipher actually negotiated and that certificate/hostname verification passed.

### 5.3. Reading Policy at Runtime

~~~java
String tlsDisabled =
        java.security.Security.getProperty("jdk.tls.disabledAlgorithms");
String certDisabled =
        java.security.Security.getProperty("jdk.certpath.disabledAlgorithms");
~~~

**Snippet**, only for inspecting the environment and assisting audits; do not expose full policies on public endpoints and do not mutate properties arbitrarily at runtime. In SunJSSE, configuration typically resides in `<java-home>/conf/security/java.security` and may be overridden by deployment mechanisms. These properties may be **cached** when JSSE initializes, so do not implement policy by toggling global state between requests.

### 5.4. Do Not Disable `disabledAlgorithms` to "Fix Errors"

If a handshake reports `No appropriate protocol` or `no cipher suites in common`, check first:
- client/server policy and provider/JDK version;
- TLS 1.3/1.2 availability;
- certificate type and supported signature schemes;
- truststore/hostname/key sizes/certpath;
- proxy/offload configuration and peer environment.

**Never remove `TLSv1`, `RC4`, `3DES`, `TLS_RSA_*`, or key-size restrictions from `disabledAlgorithms` just to let a legacy peer connect.** Upgrade the peer or design an approved, isolated exception with restricted data/permissions if compliance permits.

### 5.5. `setAlgorithmConstraints` Does Not Unlock Prohibited Algorithms

~~~java
SSLParameters parameters = context.getDefaultSSLParameters();
// If using custom policy AlgorithmConstraints:
// parameters.setAlgorithmConstraints(approvedConstraints);
~~~

**Snippet**, where `approvedConstraints` must properly implement `java.security.AlgorithmConstraints`. These constraints are used by JSSE **in addition to** runtime security constraints, not as a "bypass switch". Never implement `permits(...)` returning `true` for everything in an attempt to override system policy.

## 6. Choosing Modern SSLContext and SSLParameters

### 6.1. What Does `SSLContext.getInstance("TLS")` Mean?

~~~java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
~~~

**Snippet** with pre-initialized key/trust managers. `"TLS"` requests a JSSE TLS implementation; it **does not pin the negotiated protocol to TLS 1.3**. `SSLContext` creates sockets/engines, while the specific protocol profile is applied via `SSLParameters`.

When using the default truststore for a typical HTTPS client, `SSLContext.getDefault()` or a framework's default context may fit. However, a real TLS server must have **private key/certificate identity**; client trust needs proper trust anchors, not a trust-all manager.

### 6.2. Default and Supported Are Copies

~~~java
SSLParameters defaults = context.getDefaultSSLParameters();
SSLParameters supported = context.getSupportedSSLParameters();
String[] enabledProtocols = defaults.getProtocols();
String[] availableProtocols = supported.getProtocols();
String[] enabledSuites = defaults.getCipherSuites();
String[] availableSuites = supported.getCipherSuites();
~~~

**Snippet**. Both APIs have existed since Java 6 and return **copies** of `SSLParameters`. The protocol/cipher-suite arrays returned from `SSLContext` are non-null per Javadoc. However, `new SSLParameters()` does not auto-populate protocols/ciphers, so getters on an empty object can return `null`.

### 6.3. Select by Policy Rather Than Automatically Picking the "Strongest" from All Supported

A safe approach:
1. Define two **approved allowlists**: protocols and cipher suites.
2. Query `getDefaultSSLParameters()` and `getSupportedSSLParameters()` on the **running runtime**.
3. Keep elements **present in allowlist + enabled defaults + supported**.
4. Ensure **all mandatory versions/ciphers** for the profile are present.
5. If missing, **throw/fail closed**; never add legacy items outside the allowlist.
6. Obtain a fresh `context.getDefaultSSLParameters()` and set the two selected arrays.
7. For outbound raw-socket TLS clients, enable `setEndpointIdentificationAlgorithm("HTTPS")`.
8. Apply to the endpoint **before the handshake**.
9. Inspect `SSLSession` after the handshake to confirm negotiated version/cipher.

This is the exact logic of `TlsPolicySelectionDemo.java` in Section 10.

### 6.4. Selected Cipher Suites Must Match TLS Versions

For a **TLS 1.3 only** profile, there is no need to include TLS 1.2 suites in the list. For **TLS 1.3 + TLS 1.2**, the list can include suites for **both versions**; JSSE selects a suite matching the negotiated version. Do not conclude "TLS 1.3 is impossible because the cipher suite name lacks RSA/ECDHE", because TLS 1.3 separates key-exchange/signatures from the suite name.

### 6.5. Compliance Constraints

An organization may have additional FIPS, PCI DSS, NIST, or internal standards specifying protocols, certificate profiles, crypto providers, and key sizes. The guidelines in this lesson are a **technical learning baseline**, and do not automatically certify that a deployment meets every legal/compliance requirement. Read your organization's official policy and test against the target provider before going live.

## 7. Certificate Trust, Hostname, and Identity Remain Mandatory

A secure TLS 1.3 cipher suite **does not mean the client reached the right server**. You still need:

- A server certificate chain valid against trust anchors/PKIX policy;
- valid certificate dates and appropriate KeyUsage/EKU;
- certificate Subject Alternative Name (SAN) matching the expected **DNS hostname or IP**;
- certificate/CA not revoked per security policy;
- no trust-all `X509TrustManager`;
- hostname verification never disabled;
- if mTLS is used, server verifies client certificate and application maps identity to permissions.

### 7.1. Raw SSLSocket/SSLEngine Should Enable HTTPS Endpoint Identification

~~~java
SSLParameters clientParams = context.getDefaultSSLParameters();
clientParams.setProtocols(new String[]{"TLSv1.3"});
clientParams.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(clientParams);
socket.startHandshake();
~~~

This is a **snippet**; `socket` is a raw client `SSLSocket`. Set it before the handshake. `"HTTPS"` causes JSSE to check the peer hostname against the certificate. If the server certificate lacks a matching SAN, the handshake must fail — never fix it by turning off hostname verification.

### 7.2. SNI Is Not Hostname Verification

`SNIHostName` sends the desired virtual host name to the server in `ClientHello`. It **does not prove** the returned certificate matches that host, so SNI must be paired with hostname verification. With a valid DNS hostname, you can configure:

~~~java
clientParams.setServerNames(
        java.util.List.of(new javax.net.ssl.SNIHostName("api.example.com")));
~~~

**Snippet**. When connecting by IP literal, do not stuff the IP into `SNIHostName`; verify the certificate against the corresponding IP SAN. In the loopback demo, raw TCP connects to `127.0.0.1`, while the layered `SSLSocket` is given logical peer host `localhost`, and the test certificate has both DNS SAN `localhost` and IP SAN `127.0.0.1`.

### 7.3. Distinguish Inbound and Outbound Endpoints

- **Inbound TLS server**: `SSLServerSocket.setSSLParameters` or `HttpsConfigurator` sets protocols/ciphers, server identity, and optionally mTLS.
- **Outbound TLS client**: `SSLSocket`/`SSLEngine` or Java `HttpClient` ensures trust/hostname verification, protocols/ciphers, timeouts, and SNI.
- One application may have **two TLS hops** (reverse proxy -> backend); every hop must be configured — never assume "external HTTPS" implies "internal TLS is automatically secure".

### 7.4. Java HttpClient and ALPN

`java.net.http.HttpClient.Builder.sslParameters(...)` accepts custom `SSLParameters`, yet the Javadoc notes **certain parameters managed by the implementation**, such as the application protocol list (ALPN), **may be ignored**. Do not use a custom ALPN value to assume HTTP/2 was definitely negotiated. Check `HttpResponse.version()` and runtime telemetry; keep hostname verification active.

## 8. mTLS, Key Sizes, Signature Schemes, and Named Groups

### 8.1. mTLS Does Not Follow Automatically from the Cipher Suite

A TLS 1.3 or TLS 1.2 `ECDHE_RSA` cipher suite does not mean the client sent a certificate. For **mutual TLS**:

~~~java
SSLParameters serverPolicy = serverContext.getDefaultSSLParameters();
serverPolicy.setNeedClientAuth(true);
~~~

**Snippet**. The server must also have a `TrustManagerFactory` checking client certificates, the client must have a `KeyManagerFactory` supplying its cert/key, and the application must map certificate identity to authorization. `setWantClientAuth(true)` requests it only **optionally** and cannot be treated as mandatory mTLS.

### 8.2. Certificate Keys and Signature Algorithms

Common current choices include RSA with policy-compliant key sizes (e.g., RSA-3072 for the test lab), ECDSA using approved curves (e.g., P-256), SHA-256/SHA-384 signatures, and RSA-PSS/signature schemes where supported by provider/protocol. Never rely on SHA-1 signatures, MD5, DSA/TLS 1.3, or key sizes prohibited by security policy. Verify certificate chains, leaf EKUs, and actual signature-scheme/cert-type compatibility.

A cipher suite `TLS_AES_128_GCM_SHA256` **does not tell you** whether the server certificate is RSA, ECDSA, or how many bits the public key has.

### 8.3. Key Exchange Named Groups

Groups such as `x25519`, `secp256r1`, and `secp384r1` can work well with modern providers. If selecting/restricting groups via JSSE system properties or newer APIs, test on the real deployment JDK; **do not assume Java 17 includes every setter shown in Java 26 Javadoc**.

### 8.4. Never Roll Your Own Cryptography

TLS requires standardized handshakes, record protection, key derivation, certificate parsing, downgrade prevention, and session management. Never use `javax.crypto.Cipher` directly over raw TCP and call it TLS. Use an up-to-date JSSE/provider and configure current public APIs properly.

## 9. Applying Policy to Connections

### 9.1. SSLSocket Client

~~~java
try (SSLSocket sslSocket = (SSLSocket)
        context.getSocketFactory().createSocket(host, port)) {
    SSLParameters policy = chooseApprovedPolicy(context);
    policy.setEndpointIdentificationAlgorithm("HTTPS");
    sslSocket.setSSLParameters(policy);
    sslSocket.startHandshake();
    String actualProtocol = sslSocket.getSession().getProtocol();
    String actualCipher = sslSocket.getSession().getCipherSuite();
}
~~~

This is a **snippet**, not standalone: `chooseApprovedPolicy` is an application-provided policy builder, `context` has valid trust config, and `host/port` are determined. Critical: **apply before `startHandshake()`**. Only once the handshake succeeds do these values become negotiated facts.

### 9.2. SSLServerSocket Server

~~~java
try (SSLServerSocket server = (SSLServerSocket)
        serverContext.getServerSocketFactory().createServerSocket(8443)) {
    SSLParameters allowed = chooseApprovedServerPolicy(serverContext);
    server.setSSLParameters(allowed);
    try (SSLSocket peer = (SSLSocket) server.accept()) {
        peer.setSoTimeout(5000);
        peer.startHandshake();
        // Handle application protocol if handshake is valid.
    }
}
~~~

**Snippet**. `serverContext` needs a private key/certificate identity, and `chooseApprovedServerPolicy` is defined by the system. `SSLServerSocket.setSSLParameters` affects **newly accepted** sockets, without modifying already-handshaked connections. Real servers also need connection/handshake deadlines, concurrency limits, request framing, graceful shutdown, and observability.

### 9.3. SSLEngine (Non-Blocking)

~~~java
SSLEngine engine = context.createSSLEngine("api.example.com", 443);
engine.setUseClientMode(true);
SSLParameters allowed = chooseApprovedPolicy(context);
allowed.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(allowed);
~~~

**Snippet**. `SSLEngine` implements only the TLS state machine; the application must handle `wrap/unwrap`, tasks, packet/application buffers, and network transport. There is no automatic TCP or HTTP handling.

### 9.4. Avoid Mutable Global Singleton SSLParameters

`SSLParameters` is mutable. If multiple endpoints share one object and thread A calls `setProtocols` while thread B applies it to another socket, policy integrity cannot be guaranteed. Store an **immutable policy definition** (version list, cipher allowlist, client/server role) and construct a **new `SSLParameters`** from `SSLContext.getDefaultSSLParameters()` for each connection/endpoint.

## 10. Java 17+ Runnable: Selecting Protocols and Ciphers by Allowlist

The program `TlsPolicySelectionDemo.java` tests **policy selection** without performing a network handshake:

- Two profiles: `TLS13_ONLY` and `TLS12_13`.
- TLS 1.3 allowlist includes AES-128-GCM, AES-256-GCM, and ChaCha20-Poly1305.
- TLS 1.2 allowlist includes `ECDHE_RSA`/`ECDHE_ECDSA` + `AES-GCM`.
- Intersects with **defaults AND supported** of the provider before applying.
- For `TLS13_ONLY`, requires TLS 1.3 and at least one TLS 1.3 suite; `TLS12_13` requires both TLS 1.3 and TLS 1.2 plus at least one approved suite for each protocol.
- Enables `HTTPS` hostname verification for the outbound client.
- Excludes SSLv3/TLS 1.0/1.1 from policy.
- Fake unsupported cipher -> **fail closed**.
- Checks that `jdk.tls.disabledAlgorithms` property is configured in the tested JDK.

**Limitations:** allowed suites must be compatible with the real peer's certificate type. The example list **is not an immutable compliance standard for every organization**. The output is deterministic on the test JDK, while the code deliberately fails closed if a runtime lacks required TLS 1.3/1.2/ciphers.

### 10.1. File TlsPolicySelectionDemo.java

~~~java
import java.security.*;
import java.util.*;
import javax.net.ssl.*;

public final class TlsPolicySelectionDemo {
    enum Mode { TLS13_ONLY, TLS12_13 }

    static final List<String> TLS13_SUITES = List.of(
            "TLS_AES_128_GCM_SHA256",
            "TLS_AES_256_GCM_SHA384",
            "TLS_CHACHA20_POLY1305_SHA256");

    static final List<String> TLS12_SUITES = List.of(
            "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
            "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
            "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
            "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384");

    static void check(boolean okay, String reason) {
        if (!okay) throw new AssertionError(reason);
    }

    static List<String> enabledIntersection(
            String[] defaults, String[] supported, List<String> choices) {
        Set<String> enabled = new HashSet<>(Arrays.asList(defaults));
        Set<String> available = new HashSet<>(Arrays.asList(supported));
        return choices.stream()
                .filter(name -> enabled.contains(name) && available.contains(name))
                .toList();
    }

    static SSLParameters choose(SSLContext context, Mode mode) {
        SSLParameters defaults = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();
        List<String> wantedProtocols = mode == Mode.TLS13_ONLY
                ? List.of("TLSv1.3") : List.of("TLSv1.3", "TLSv1.2");
        List<String> protocols = enabledIntersection(
                defaults.getProtocols(), supported.getProtocols(), wantedProtocols);
        if (!protocols.contains("TLSv1.3")
                || (mode == Mode.TLS12_13 && !protocols.contains("TLSv1.2"))) {
            throw new IllegalStateException("Required TLS versions unavailable");
        }

        List<String> wantedSuites = new ArrayList<>(TLS13_SUITES);
        if (mode == Mode.TLS12_13) wantedSuites.addAll(TLS12_SUITES);
        List<String> suites = enabledIntersection(
                defaults.getCipherSuites(), supported.getCipherSuites(), wantedSuites);
        if (suites.stream().noneMatch(TLS13_SUITES::contains)) {
            throw new IllegalStateException("No enabled approved TLS 1.3 cipher");
        }
        if (mode == Mode.TLS12_13
                && suites.stream().noneMatch(TLS12_SUITES::contains)) {
            throw new IllegalStateException("No enabled approved TLS 1.2 cipher");
        }

        SSLParameters out = context.getDefaultSSLParameters();
        out.setProtocols(protocols.toArray(String[]::new));
        out.setCipherSuites(suites.toArray(String[]::new));
        out.setEndpointIdentificationAlgorithm("HTTPS");
        return out;
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, new SecureRandom());
        SSLParameters strict = choose(context, Mode.TLS13_ONLY);
        SSLParameters compatible = choose(context, Mode.TLS12_13);

        check(Arrays.equals(strict.getProtocols(), new String[] {"TLSv1.3"}),
                "strict must be TLS 1.3 only");
        check(Arrays.equals(compatible.getProtocols(),
                new String[] {"TLSv1.3", "TLSv1.2"}), "compat versions");
        check(Arrays.asList(strict.getCipherSuites()).stream()
                .allMatch(TLS13_SUITES::contains), "strict cipher allowlist");
        check(Arrays.asList(compatible.getCipherSuites()).stream()
                .allMatch(c -> TLS13_SUITES.contains(c) || TLS12_SUITES.contains(c)),
                "compat cipher allowlist");
        check("HTTPS".equals(strict.getEndpointIdentificationAlgorithm()),
                "must check hostname");
        boolean oldOffered = Arrays.asList(compatible.getProtocols()).stream()
                .anyMatch(s -> s.equals("TLSv1") || s.equals("TLSv1.1") || s.equals("SSLv3"));
        check(!oldOffered, "old protocols must be rejected");

        boolean invalidRejected = false;
        try {
            List<String> onlyInvalid = enabledIntersection(
                    context.getDefaultSSLParameters().getCipherSuites(),
                    context.getSupportedSSLParameters().getCipherSuites(),
                    List.of("TLS_FAKE_UNSUPPORTED_SUITE"));
            if (onlyInvalid.isEmpty()) {
                throw new IllegalArgumentException("No approved cipher available");
            }
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "unsupported cipher should reject");

        check(Security.getProperty("jdk.tls.disabledAlgorithms") != null,
                "missing JDK TLS security policy");
        System.out.println("strict-protocol=" + strict.getProtocols()[0]);
        System.out.println("strict-ciphers-allowlisted=true");
        System.out.println("compatible-protocols="
                + String.join(",", compatible.getProtocols()));
        System.out.println("compatible-ciphers-allowlisted=true");
        System.out.println("legacy-protocols-offered=" + oldOffered);
        System.out.println("hostname-verification=HTTPS");
        System.out.println("invalid-cipher-rejected=" + invalidRejected);
        System.out.println("jdk-disabled-algorithms-configured=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 10.2. Compile and Run

~~~bash
javac -encoding UTF-8 --release 17 TlsPolicySelectionDemo.java
java TlsPolicySelectionDemo
~~~

**Exact stdout**, run on OpenJDK 24 targeting Java 17:

~~~text
strict-protocol=TLSv1.3
strict-ciphers-allowlisted=true
compatible-protocols=TLSv1.3,TLSv1.2
compatible-ciphers-allowlisted=true
legacy-protocols-offered=false
hostname-verification=HTTPS
invalid-cipher-rejected=true
jdk-disabled-algorithms-configured=true
tests=PASS
~~~

### 10.3. Interpreting the Assertions

- `strict-protocol=TLSv1.3`: Strict profile permits only TLS 1.3.
- `strict-ciphers-allowlisted=true`: no cipher outside `TLS13_SUITES` in profile.
- `compatible-protocols=TLSv1.3,TLSv1.2`: compatible profile has **two versions**, with no TLSv1/1.1.
- `compatible-ciphers-allowlisted=true`: strictly from the two explicit lists.
- `legacy-protocols-offered=false`: legacy protocols are excluded from app policy.
- `hostname-verification=HTTPS`: outbound client `SSLParameters` enabled endpoint identification; actual peer validation has not run yet.
- `invalid-cipher-rejected=true`: an allowlist containing only unusable values causes the application to reject instead of picking another suite automatically.
- `jdk-disabled-algorithms-configured=true`: the runtime provides the JDK TLS security property; **does not verify full compliance of its contents**, nor prove a handshake ran.
- `tests=PASS`: the Java policy invariants in the fixture passed on the test JDK.

**Key point:** This is a **policy unit test**, not proof that server certificates are valid, that a real TLS version negotiated, or that SSL/TLS network vulnerabilities are absent. Next follows a live TLS integration test.

## 11. Java 17+ Runnable: TLS 1.3 Handshake and Rejecting a TLS 1.2-Only Client

A policy may look right in `SSLParameters` yet still fail during handshake due to certificate/hostname/supported signatures/key groups. Hence the second program uses **real TCP loopback + `SSLSocket`/`SSLServerSocket`** and a dedicated truststore:

- Server enables only **TLSv1.3** and `TLS_AES_128_GCM_SHA256`.
- "Compatible" client allows **TLSv1.3 and TLSv1.2**, with matching cipher suites.
- Server uses a self-signed RSA-3072 certificate for **localhost** and a truststore importing the test certificate (no trust-all).
- Client enables `EndpointIdentificationAlgorithm="HTTPS"`, handshakes with TLSv1.3, records the negotiated cipher suite, and exchanges `ping/pong`.
- Then a second client enabling only **TLSv1.2** (with TLS 1.2 `ECDHE_RSA+AES-GCM`) shares no common version with the server, so it must be rejected with **`SSLHandshakeException`**.
- Rejecting the second connection may cause the server to see `SSLException`/`SocketException` as the peer closes TCP; the code ignores `IOException` **only on the negative test connection**, never ignoring errors on the first connection.

### 11.1. Creating the Certificate and Truststore (Test-Only)

In an **empty directory dedicated to this lab**, run:

~~~powershell
keytool -genkeypair -alias demo -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=localhost, OU=Training, O=Local Demo, C=VN" -validity 2 -storetype PKCS12 -keystore identity.p12 -storepass changeit -keypass changeit -ext "SAN=dns:localhost,ip:127.0.0.1" -ext "EKU=serverAuth" -noprompt
keytool -exportcert -alias demo -keystore identity.p12 -storepass changeit -rfc -file cert.pem
keytool -importcert -alias demo -file cert.pem -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
~~~

The three commands create:
- `identity.p12`: server **private key + certificate**;
- `cert.pem`: exported public certificate;
- `trust.p12`: client's **dedicated trust anchor** for the lab.

**Warning:** the password `changeit`, 2-day self-signed certificate, and `identity.p12` are strictly for running the local fixture. Never commit keystores/private keys to repos; delete them after testing. **Never** copy self-signed trust configs or this password to production.

The client verifies the server's certificate against the truststore and DNS SAN `localhost`. In the program, the TCP layer connects to `127.0.0.1`, while the layered `SSLSocket` is given logical host `localhost` so JSSE performs endpoint identity verification. This is a controlled test and makes no automatic Internet calls.

### 11.2. File TlsVersionNegotiationDemo.java

~~~java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.concurrent.*;
import javax.net.ssl.*;

public final class TlsVersionNegotiationDemo {
    static final String TLS13 = "TLSv1.3";
    static final String TLS13_CIPHER = "TLS_AES_128_GCM_SHA256";
    static final String TLS12_CIPHER = "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256";
    static final char[] TEST_PASSWORD = "changeit".toCharArray();

    static void check(boolean test, String reason) {
        if (!test) throw new AssertionError(reason);
    }

    static KeyStore store(Path file) throws Exception {
        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(file)) {
            keyStore.load(in, TEST_PASSWORD);
        }
        return keyStore;
    }

    static SSLContext serverContext(Path identity) throws Exception {
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(store(identity), TEST_PASSWORD);
        SSLContext result = SSLContext.getInstance("TLS");
        result.init(kmf.getKeyManagers(), null, new SecureRandom());
        return result;
    }

    static SSLContext clientContext(Path trusted) throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(store(trusted));
        SSLContext result = SSLContext.getInstance("TLS");
        result.init(null, tmf.getTrustManagers(), new SecureRandom());
        return result;
    }

    static SSLParameters clientPolicy(boolean tls12Only) {
        SSLParameters p = new SSLParameters();
        p.setProtocols(tls12Only
                ? new String[] {"TLSv1.2"}
                : new String[] {"TLSv1.3", "TLSv1.2"});
        p.setCipherSuites(tls12Only
                ? new String[] {TLS12_CIPHER}
                : new String[] {TLS13_CIPHER, TLS12_CIPHER});
        p.setEndpointIdentificationAlgorithm("HTTPS");
        return p;
    }

    static void handleTwoConnections(SSLServerSocket listener) throws Exception {
        for (int number = 0; number < 2; number++) {
            try (SSLSocket socket = (SSLSocket) listener.accept()) {
                socket.setSoTimeout(4000);
                try {
                    socket.startHandshake();
                    if (number == 0) {
                        BufferedReader reader = new BufferedReader(
                                new InputStreamReader(socket.getInputStream(),
                                        StandardCharsets.UTF_8));
                        BufferedWriter writer = new BufferedWriter(
                                new OutputStreamWriter(socket.getOutputStream(),
                                        StandardCharsets.UTF_8));
                        check("ping".equals(reader.readLine()), "expected ping");
                        writer.write("pong\n");
                        writer.flush();
                    }
                } catch (IOException error) {
                    if (number == 0) throw error;
                    // A protocol-mismatch handshake can fail on both ends.
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("identity.p12 trust.p12");
        }
        SSLContext server = serverContext(Path.of(args[0]));
        SSLContext client = clientContext(Path.of(args[1]));
        try (SSLServerSocket listener = (SSLServerSocket)
                server.getServerSocketFactory().createServerSocket(
                        0, 16, InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(5000);
            listener.setEnabledProtocols(new String[] {TLS13});
            listener.setEnabledCipherSuites(new String[] {TLS13_CIPHER});

            ExecutorService workers = Executors.newSingleThreadExecutor();
            Future<?> serving = workers.submit(() -> {
                try {
                    handleTwoConnections(listener);
                } catch (Exception failure) {
                    throw new RuntimeException(failure);
                }
            });
            try {
                int port = listener.getLocalPort();
                try (Socket tcp = new Socket("127.0.0.1", port);
                        SSLSocket tls = (SSLSocket)
                                client.getSocketFactory().createSocket(
                                        tcp, "localhost", port, true)) {
                    tls.setSoTimeout(4000);
                    tls.setSSLParameters(clientPolicy(false));
                    tls.startHandshake();
                    check(TLS13.equals(tls.getSession().getProtocol()),
                            "expected strongest common TLS version");
                    check(TLS13_CIPHER.equals(tls.getSession().getCipherSuite()),
                            "expected agreed cipher");
                    BufferedWriter writer = new BufferedWriter(
                            new OutputStreamWriter(tls.getOutputStream(),
                                    StandardCharsets.UTF_8));
                    writer.write("ping\n");
                    writer.flush();
                    BufferedReader reader = new BufferedReader(
                            new InputStreamReader(tls.getInputStream(),
                                    StandardCharsets.UTF_8));
                    check("pong".equals(reader.readLine()), "application reply");
                    System.out.println("server-policy=TLSv1.3-only");
                    System.out.println("client-policy=TLSv1.3,TLSv1.2");
                    System.out.println("negotiated-protocol=" + tls.getSession().getProtocol());
                    System.out.println("negotiated-cipher=" + tls.getSession().getCipherSuite());
                    System.out.println("hostname-verification=HTTPS");
                    System.out.println("application-roundtrip=pong");
                }

                boolean mismatchRejected = false;
                try (Socket tcp = new Socket("127.0.0.1", port);
                        SSLSocket tls = (SSLSocket)
                                client.getSocketFactory().createSocket(
                                        tcp, "localhost", port, true)) {
                    tls.setSoTimeout(4000);
                    tls.setSSLParameters(clientPolicy(true));
                    tls.startHandshake();
                } catch (SSLHandshakeException expected) {
                    mismatchRejected = true;
                }
                check(mismatchRejected, "no overlap must reject handshake");
                serving.get(8, TimeUnit.SECONDS);
                System.out.println("tls12-only-client-rejected=" + mismatchRejected);
                System.out.println("tests=PASS");
            } finally {
                workers.shutdownNow();
                workers.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
~~~

### 11.3. Compile and Run

After running `keytool` in Section 11.1 inside the same directory:

~~~bash
javac -encoding UTF-8 --release 17 TlsVersionNegotiationDemo.java
java TlsVersionNegotiationDemo identity.p12 trust.p12
~~~

**Exact stdout** verified on OpenJDK 24, targeting Java 17:

~~~text
server-policy=TLSv1.3-only
client-policy=TLSv1.3,TLSv1.2
negotiated-protocol=TLSv1.3
negotiated-cipher=TLS_AES_128_GCM_SHA256
hostname-verification=HTTPS
application-roundtrip=pong
tls12-only-client-rejected=true
tests=PASS
~~~

### 11.4. Reading the Results Properly

- `server-policy=TLSv1.3-only`: server **allows only** TLS 1.3.
- `client-policy=TLSv1.3,TLSv1.2`: client 1 allows both versions.
- `negotiated-protocol=TLSv1.3`: **actually negotiated TLS 1.3**, as a common version exists.
- `negotiated-cipher=TLS_AES_128_GCM_SHA256`: negotiated suite, read from `SSLSession`.
- `hostname-verification=HTTPS`: JSSE verifies certificate name `localhost`; truststore contains the permitted test certificate.
- `application-roundtrip=pong`: both sides exchanged real bytes over TLS after the handshake.
- `tls12-only-client-rejected=true`: the second client supports only TLS 1.2 while the server accepts only TLS 1.3 -> **handshake fails** instead of downgrading.
- `tests=PASS`: fixture assertions all succeeded.

**Limitation:** this is a configuration demo designed to have **no protocol intersection**; it **does not prove** all certificate/cipher/signature errors are properly handled in production. In addition, the first test used direct setters `setEnabledProtocols`/`setEnabledCipherSuites` on the server, equivalent in concept to applying an allowlist, though production systems should apply the same policy builder consistently.

### 11.5. Why Was TLS 1.2-Only Rejected Even Though TLS 1.2 Can Still Be Secure?

Not because TLS 1.2 is "always banned". It was rejected because **this endpoint's server was configured as TLS 1.3 only**. If policy has an approved compatibility requirement, the server may allow TLS 1.2 with ECDHE+AEAD suites as well. Security correctness means **enforcing the selected profile**, never silently running an unapproved lower or higher version.

### 11.6. Cleaning Up the Test Environment

After testing, delete `identity.p12`, `trust.p12`, and `cert.pem` from the test directory. `identity.p12` contains a **private key**. Password `changeit` is a public test password; never use it in production and never commit demo certificates/keys into repositories.

## 12. Building a Consistent Policy Configuration

Instead of each endpoint writing an independent list of strings, an application can use an **immutable definition** (such as a Java 17 `record`) representing:

~~~java
public record TlsPolicyDefinition(
        List<String> protocolAllowlist,
        List<String> tls13CipherAllowlist,
        List<String> tls12CipherAllowlist,
        boolean requireClientCertificate) {
    public TlsPolicyDefinition {
        protocolAllowlist = List.copyOf(protocolAllowlist);
        tls13CipherAllowlist = List.copyOf(tls13CipherAllowlist);
        tls12CipherAllowlist = List.copyOf(tls12CipherAllowlist);
    }
}
~~~

This is a **snippet** requiring `java.util.List`, not a complete policy validator. Store the immutable definition and use `SSLContext.getDefaultSSLParameters()` to create **fresh `SSLParameters` per endpoint**, applying intersection and fail-closed checks. Enable mTLS only on the **server role** per profile; raw outbound clients must enable HTTPS hostname identification. Avoid sharing a single global mutable `SSLParameters`.

### 12.1. Policy as Code

A deployment config may hold a `tlsProfile` in a centrally managed file, but must:

- Validate schema and allowed values before starting the service.
- Reject unapproved protocol/cipher names.
- Never allow per-user/per-request input to decide an outbound client's security policy.
- Apply runtime allowlists per JDK/provider and fail at startup if unsatisfied.
- Log policy version/hash and negotiated outcomes for troubleshooting without exposing secrets.
- Maintain an audit trail and approval process for exceptions.
- Plan TLS 1.2 retirement based on measured client compatibility data, not blind changes.

### 12.2. Profile Selection by Endpoint

For example:
- **Modern public API**: TLS 1.3 only if all clients can be required to stay updated.
- **Enterprise partner API**: TLS 1.3 + TLS 1.2 ECDHE+AEAD if contracts still require it, with a retirement deadline and optional mTLS per business needs.
- **Internal services**: TLS 1.3 + service identity/mTLS per zero-trust policy, rather than assuming "internal is safe".
- **Isolated legacy integration**: requires dedicated risk acceptance; if a partner cannot upgrade, place it behind a protected gateway/network segment rather than downgrading the entire main application.

Do not equate "partner uses TLS 1.2" with "must enable TLS 1.0": base interoperability decisions on **protocol scans and negotiated cipher evidence**.

### 12.3. Certificate and Trust Lifecycle Are Outside SSLParameters

Configuring versions/ciphers does not solve:
- expired leaf certificates;
- certificate SANs with wrong DNS names;
- private keys not matching certificates;
- CAs removed from truststores;
- changed revocation status;
- mTLS client identities lacking operational permissions;
- LBs/proxies terminating TLS under a different policy.

These requirements must be handled through PKI/key management and end-to-end testing.

## 13. How to Inspect Runtime and Handshakes

### 13.1. Before Connecting

You can inspect versions/suites the JDK permits:

~~~java
SSLContext context = SSLContext.getInstance("TLS");
context.init(null, null, new SecureRandom());
System.out.println(Arrays.toString(
        context.getDefaultSSLParameters().getProtocols()));
System.out.println(Arrays.toString(
        context.getDefaultSSLParameters().getCipherSuites()));
~~~

**Snippet**. Never copy output into docs and treat it as immutable. Defaults vary across JDK versions, vendors, provider ordering, `java.security`, hardware/PKCS#11, runtime flags, and client/server roles.

### 13.2. After Handshake

~~~java
SSLSession session = socket.getSession();
String protocol = session.getProtocol();
String cipher = session.getCipherSuite();
~~~

**Snippet**. These are the negotiated facts. Never log raw TLS session secrets; for metrics, log normalized protocol/cipher values and secret-free hostname/endpoint identifiers. Avoid unbounded log cardinality driven by client-supplied strings.

### 13.3. Testing Outside the Java Process

If an endpoint is exposed via a reverse proxy, a Java program with the right policy **does not prove the public port is right**, because the proxy may terminate TLS with a different config. Test every TLS hop using appropriate tools and CI security scans, checking protocol/cipher outcomes:

- TLS 1.3 compatible client -> succeeds.
- TLS 1.2-only client -> fails if endpoint is strict, succeeds if compatibility endpoint permits it.
- TLS 1.1/1.0 client -> fails.
- Certificate with wrong host -> fails.
- Expired/unknown-CA certificate -> fails.
- Weak/static RSA cipher -> fails per policy.
- ALPN app protocol match/mismatch -> clear application behavior.
- mTLS missing/untrusted cert -> fails when required.
- Valid clients through proxy/backend -> end-to-end policy intact.

## 14. Layer-by-Layer TLS Error Troubleshooting

| Symptom | Possible Cause | Safe Investigation |
| --- | --- | --- |
| `No appropriate protocol` | No suitable enabled protocol remains | Check `SSLParameters`, JDK `disabledAlgorithms`, peer support |
| `protocol_version` alert | Client/server lack a common TLS version | Compare allowed versions; never auto-fallback to legacy |
| `handshake_failure` | No shared ciphers/groups/signature schemes/cert type | Check accepted suites, cert/key/peer logs |
| `no cipher suites in common` | Policy too narrow, incompatible certificate type | Inspect default+supported, provider, approved allowlists |
| `PKIX path building failed` | Trust chain lacks a valid anchor | Inspect truststore/chain; no trust-all |
| `No subject alternative DNS name` | Certificate lacks SAN for hostname | Use proper certificate/domain; never disable HTTPS check |
| `No subject alternative names matching IP` | IP address lacks IP-type SAN | Issue cert with IP SAN or call endpoint via matching DNS |
| `CertificateExpiredException` | Certificate or chain expired | Rotate certificate/chain |
| `bad_certificate` | Peer rejected client/server cert | Check mTLS, chain, EKU, trust |
| `unknown_ca` | Peer does not trust CA | Distribute trust anchor per PKI policy |
| `SSLHandshakeException` after JDK upgrade | Provider/security defaults changed | Compare release notes and `java.security` properties |
| TLS 1.3 works yet HTTP request fails | ALPN/application framing mismatch | Check HTTP version, server/proxy behavior |
| TLS 1.2-only test client rejected | Endpoint is TLS 1.3-only | This is the **expected result** of the strict profile |
| Supported lists cipher yet handshake fails | Cipher blocked by `disabledAlgorithms`/PKIX/key constraint | Do not confuse capability with permission |
| mTLS client lacks cert | Server sets `needClientAuth` | Configure client key manager + proper cert |
| Connection abruptly drops on rejection | TLS alert/TCP close on one side | Classify via exceptions/counters; avoid swallowing real errors |

**Troubleshooting principle:** isolate the root cause at the version, cipher, key exchange, certificate, trust, hostname, or network layer. Never reach for "disable all security" workarounds like trust-all/`hostnameVerifier=true`/enabling legacy protocols.

### 14.1. TLS Debug Logs Can Be Very Sensitive

Java offers `-Djavax.net.debug=ssl,handshake` to inspect handshakes in dev/test environments. Debug output can be huge and disclose connection/certificate/metadata details; never enable it continuously in production or paste raw output into public tickets. Redact sensitive information before sharing.

### 14.2. Encountering "Unsupported Cipher"

Do not force the app to enable `TLS_FAKE_UNSUPPORTED_SUITE` or the full supported list. The test fixture deliberately uses a fake value to demonstrate **failing closed**. When a real cipher is missing in a real environment, review JDK version/provider/compliance/certificate type, then decide on an approved policy migration.

## 15. Integration and Security Testing Checklist

| Case | Expected |
| --- | --- |
| Strict TLS 1.3 policy | Only `TLSv1.3` is offered |
| Compatibility profile | Approved TLS 1.3 and TLS 1.2, no legacy protocols |
| TLS 1.3 AES-GCM | Negotiated cipher is in allowlist |
| TLS 1.3 ChaCha20 | Used only when provider/peer/policy support it |
| TLS 1.2 ECDHE+AES-GCM | Allowed if compat-approved |
| TLS 1.2 static RSA key transport | Prohibited by policy |
| TLS 1.1/1.0 | Rejected |
| Unsupported cipher name | Policy selection rejects before connect |
| Supported-but-disabled suite | Handshake still blocked |
| JDK `disabledAlgorithms` | Not overridden by application |
| JDK `certpath` policy | Weak/expired/untrusted certificates fail validation |
| Runtime security properties changed | App startup validation and controlled rollout |
| RSA/ECDSA server certificate | Compatible TLS 1.2 signature schemes/ciphers |
| TLS 1.3 cipher vs certificate type | Do not confuse AES suite name with RSA cert |
| TLS 1.3 key exchange | Named group matches peer |
| TLS session resumption | Security/identity rules preserved |
| Client expected DNS host | Proper DNS SAN on certificate |
| Client expected IP | Proper IP SAN on certificate |
| Invalid hostname | Handshake fails |
| Self-signed untrusted cert | Handshake fails |
| Imported self-signed test cert | Passes in isolated fixture, no trust-all |
| `NeedClientAuth` server | Client without cert must fail |
| `WantClientAuth` server | Must not be mistaken for mandatory auth |
| ALPN HTTP/2 | Advertise only when app stack supports it |
| Java `HttpClient` custom `SSLParameters` | Do not assume internal ALPN override |
| `SSLServerSocket` config | Apply before accept; policy applies to new connections |
| `SSLEngine` config | Apply before `beginHandshake`; `wrap`/`unwrap` work properly |
| Multiple outbound endpoints | Each endpoint has separate trust + hostname policy |
| Proxy TLS termination | Verify both public TLS and backend hop |
| Slow handshake | Deadlines/quotas prevent DoS |
| Certificate rotation | Chain/issuer/key changes without unexpected outage |
| JDK patch upgrade | Repeat TLS compatibility + security suite |
| Monitoring | Track negotiated versions/ciphers and handshake failures over time |

### 15.1. Negative Tests Are Especially Crucial

A single test showing "TLS 1.3 works" **does not prove** TLS 1.0/1.1 are blocked. For security policy, always maintain a **negative matrix**:
- TLS 1.2-only client vs. strict TLS 1.3-only server;
- TLS 1.0-only client;
- wrong/untrusted/expired certificate;
- cipher suite outside allowlist;
- mTLS client missing cert;
- host mismatched against SAN;
- invalid algorithm constraints.

Beyond verifying rejection, ensure there is **no downgrade retry** in HTTP clients, gateways, or connection pools.

### 15.2. Ensuring Production Observability Leaks No Secrets

Useful metrics: TLS handshake success/failure rates, error classes, negotiated version/cipher distributions, mTLS auth failures, cert expiry horizons, truststore rotations, and latency. Never log private keys, session tickets/secrets, `Authorization` headers, HTTP cookies, or user passwords. Protocol/cipher names are not secrets, though peer identities/logs may contain data requiring access control.

## 16. Self-Assessment Questions

**1.** Since when has Java `SSLParameters` existed, and is it still usable?

**Answer:** Since Java 6, and it remains in Java SE 26; use it alongside current JSSE and TLS policies.

**2.** Which protocol should be chosen by default for new endpoints?

**Answer:** Prefer TLS 1.3. Keep TLS 1.2 only when compatibility is required and approved.

**3.** Should TLS 1.0 and TLS 1.1 be enabled for new systems?

**Answer:** No; they are deprecated per RFC 8996 and fail modern security baselines.

**4.** Does TLS 1.3 cipher `TLS_AES_128_GCM_SHA256` tell you the server uses an RSA certificate?

**Answer:** No. TLS 1.3 decouples the cipher suite from authentication/signature/key-exchange groups.

**5.** How does TLS 1.2 `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` differ from `TLS_RSA_WITH_AES_128_GCM_SHA256`?

**Answer:** The first uses ECDHE key exchange with forward secrecy and RSA certificate authentication; the second uses static RSA key transport without forward secrecy.

**6.** Should you use all of `getSupportedSSLParameters().getCipherSuites()`?

**Answer:** No. Supported indicates only implementation capability, not security or policy approval.

**7.** Should you use `default` or `supported`?

**Answer:** Policy should intersect an **explicit approved allowlist** with default-enabled and supported, then fail closed if requirements are unmet.

**8.** Can `setCipherSuites` re-enable a suite banned by `jdk.tls.disabledAlgorithms`?

**Answer:** No. The setter may accept the name, but JSSE still blocks the handshake per the security property.

**9.** Is a strong GCM cipher suite enough to prove the server is trustworthy?

**Answer:** No. You must verify the certificate chain, hostname/SAN, trust, validity, and policy.

**10.** Is SNI the same as hostname verification?

**Answer:** No. SNI states the desired hostname; certificate verification proves the peer matches that hostname.

**11.** If the server is TLS 1.3-only and the client is TLS 1.2-only, what should happen?

**Answer:** Handshake fails per policy. Upgrade the client or provision an approved exception/compatibility endpoint rather than enabling deprecated protocols.

**12.** How does `SSLSession.getProtocol()` differ from `SSLParameters.getProtocols()`?

**Answer:** `SSLParameters` is the allowed set; `SSLSession` is the actual negotiated version after handshake.

**13.** Why avoid hardcoding a single cipher suite across all systems?

**Answer:** Providers, peers, certificate types, compliance, and performance vary and can change across JDK upgrades; manage an allowlist instead.

**14.** Do `NeedClientAuth` and `WantClientAuth` differ?

**Answer:** `Need` requires a client cert, `Want` makes it optional; mTLS also requires a client truststore and authorization outside TLS.

**15.** Does Java `HttpClient` definitely use a custom ALPN list in `SSLParameters`?

**Answer:** No; the implementation may manage ALPN internally and ignore that part of `SSLParameters`.

**16.** Should the RSA-3072 self-signed certificate from the example go to production?

**Answer:** No. It is internal test material, and the truststore and password are strictly for the fixture.

**17.** When updating the JDK and hitting a handshake failure, should `disabledAlgorithms` be removed?

**Answer:** No. Classify protocol/cipher/cert/trust issues, fix the peer, or establish an approved policy exception without enabling legacy crypto.

### Practice Exercises

1. Run `TlsPolicySelectionDemo` and explain the selected protocols/ciphers for `strict` and `compat`.
2. Remove TLS 1.3 from the wanted list in the strict profile and verify the fail-closed assertion.
3. Add an unsupported cipher to the allowlist and confirm it is dropped; if no valid suite remains, verify rejection.
4. Compare JDK default-enabled and supported TLS protocols/ciphers; never assume all supported options are permitted.
5. Run `TlsVersionNegotiationDemo` and verify the negotiated protocol/cipher.
6. Configure the server to allow TLS 1.2 + `ECDHE_RSA` AES-GCM in a **separate lab** and verify a TLS 1.2-only client can handshake.
7. Set the server to strict TLS 1.3 only, test a TLS 1.1-only client, and confirm rejection without re-enabling TLS 1.1.
8. Switch the client truststore to an empty truststore and verify PKIX path failure.
9. Issue a certificate lacking SAN `localhost`, enable HTTPS endpoint identification, and verify rejection.
10. Test an expired certificate or a cert with a policy-violating key size in a test environment.
11. Build a real mTLS server with client PKCS12 identity + truststore, `NeedClientAuth` true, and a negative test with no cert.
12. Use controlled JSSE debug logs to locate the TLS versions and algorithms in `ClientHello`/`ServerHello`.
13. Write an immutable `TlsPolicyDefinition` with `List.copyOf`, creating fresh `SSLParameters` per connection.
14. Test concurrent client/server endpoints and verify no mutable `SSLParameters` leakage between them.
15. Measure the negotiated TLS version/cipher across both a reverse proxy and a backend TLS hop.
16. Write a JDK upgrade regression test to detect changed policy defaults.
17. Benchmark TLS 1.3 AES-GCM vs. ChaCha20-Poly1305 on real hardware/providers instead of guessing.
18. Add an SNI DNS name and a multi-SAN certificate in the lab, confirming independent hostname verification.
19. Read OWASP and RFC 9325 and explain why TLS 1.2 ECDHE AEAD is conditionally accepted.
20. Create a migration plan for remaining TLS 1.2 clients to TLS 1.3 based on measured usage.

## 17. Official Documentation and Still-Applicable Sources

- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): selecting protocols/cipher suites/endpoint identity/algorithm constraints.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): default-supported parameters and context factory.
- [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): configuration, handshake, and session.
- [Oracle Java SE 26 — SSLServerSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLServerSocket.html): server-side protocol/cipher lists.
- [Oracle Java SE 26 — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): non-blocking TLS policy.
- [Oracle Java SE 26 — SSLSession](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSession.html): negotiated version and cipher.
- [Oracle Java SE 26 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): SunJSSE support/protocols/cipher suites.
- [Oracle Java SE 26 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): canonical protocol/cipher/crypto names.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): server/client certificate identity.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): trust anchors/certpath.
- [Oracle Java SE 26 — HttpsURLConnection](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/HttpsURLConnection.html): HTTPS client certificate/hostname handling.
- [Oracle Java SE 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `sslParameters`, `sslContext`, and internal application protocols.
- [Oracle Java SE 26 — Java Security API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html): security properties.
- [Oracle Java SE 26 — AlgorithmConstraints](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/AlgorithmConstraints.html): algorithm policy contracts.
- [Oracle Java SE 26 — SSLHandshakeException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html): handshake failures.
- [Oracle Java SE 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): test keystore/truststore.
- [Oracle Java SE 17 — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): Java 17 API availability.
- [Oracle — Configure JDK and JRE Cryptographic Algorithms](https://www.java.com/en/configure_crypto.html): JDK disabled algorithms and policy modernization.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS 1.3/TLS 1.2, suites, forward secrecy.
- [IETF RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS 1.3 negotiation/cryptographic design.
- [IETF RFC 9325 — Recommendations for Secure Use of TLS/DTLS](https://www.rfc-editor.org/rfc/rfc9325.html): secure protocol/cipher guidance.
- [IETF RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996.html): status of legacy protocols.

**Key takeaway:** Modern TLS policy prioritizes **TLS 1.3**, permitting **TLS 1.2 ECDHE+AEAD only when approved for compatibility**. Choose cipher suites from **explicit allowlist ∩ default-enabled ∩ supported**, while still respecting **JDK `disabledAlgorithms`/certpath policies, certificate chains, and hostname verification**. Do not enable all supported suites, do not downgrade to SSLv3/TLS 1.0/1.1, and do not use trust-all. **`SSLParameters` is allowed policy; `SSLSession` reflects negotiated facts.** Two Java 17+ programs demonstrated fail-closed policy selection and a real TLS 1.3 handshake rejecting a TLS 1.2-only client when the server accepts only TLS 1.3.
