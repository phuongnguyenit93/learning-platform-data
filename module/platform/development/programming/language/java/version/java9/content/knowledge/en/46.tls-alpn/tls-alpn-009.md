# Choosing Supported TLS Versions, Algorithms, and Certificate Policies

## 1. Goal and Java context

When a Java application acts as an HTTPS client, TLS server, or connects to an internal service, a "successful TLS handshake" **is not enough to prove** the connection satisfies security policy. You must simultaneously answer: which TLS protocol was negotiated; whether the cipher suite, signature, and key-exchange group remain appropriate; whether the server certificate is trusted and matches the hostname; and which application protocol was selected by ALPN.

Java 9 brought **Application-Layer Protocol Negotiation (ALPN)** into JSSE so clients/servers can pick application protocol names like `h2` and `http/1.1` during the TLS handshake. **TLS 1.3 arrived in JDK 11**, meaning the presence of ALPN APIs in Java 9 does not imply Java 9 itself supported TLS 1.3 out of the box. This lesson focuses on principles and APIs **still usable in current JDKs** (such as Java 17, 21, 25, 27).

Learning objectives:

1. Prefer **TLS 1.3**, use **TLS 1.2 when compatibility is required** with suitable algorithms, and exclude insecure legacy versions.
2. Distinguish **supported / enabled / negotiated** for TLS versions and cipher suites.
3. Distinguish TLS 1.2/TLS 1.3 cipher suites from **signature algorithms, named groups, and X.509 certificates**.
4. Build verification policies covering **certificate chain, hostname SAN, key algorithms, and truststore**, including revocation when required.
5. Use **JSSE `SSLParameters`**, inspect handshake outcomes, and handle **ALPN** accurately.
6. Diagnose failures while preserving security checks, never downgrading settings when a secure intersection is missing.

**Scope:** TLS/ALPN in JSSE and Java HTTPS. Final policies must reflect the actual provider, JDK version, server side, proxies/load balancers, and system requirements. Do not copy one runtime's settings as a blanket rule for every JVM.

## 2. What does a TLS connection negotiate?

A handshake requires agreement between client and server at multiple layers:

```text
Java Client                                     TLS Server
   |                                                |
   |--- ClientHello ------------------------------->|
   |      - supported TLS versions                  |
   |      - cipher suites                           |
   |      - key-exchange groups, signature schemes  |
   |      - SNI: intended hostname                  |
   |      - ALPN: h2, http/1.1                      |
   |                                                |
   |<-- Select version/cipher/key/certificate ------|
   |<-- Negotiate ALPN (if used) -------------------|
   |                                                |
   |--- Verify chain, hostname, cert purpose -------|
   |--- Complete handshake ------------------------>|
   |                                                |
   |<============== Application data ==============>|
```

The diagram shows only the main decisions; exact message ordering differs between TLS 1.2 and TLS 1.3.

| Decision | Observable sign after handshake | JSSE API |
| --- | --- | --- |
| TLS version | `TLSv1.3` or `TLSv1.2` | `SSLSession.getProtocol()` |
| Cipher suite | Actual algorithm suite name | `SSLSession.getCipherSuite()` |
| Peer certificates | Presented X.509 chain | `SSLSession.getPeerCertificates()` |
| Peer identity/trust | Verified by trust manager + endpoint identification | `SSLParameters.setEndpointIdentificationAlgorithm(...)`, truststore |
| Application protocol | `h2`, `http/1.1`, or unnegotiated | `SSLSocket.getApplicationProtocol()` |

**Important:** obtaining the peer certificate chain does not itself prove the hostname was verified. Authentication depends on the trust manager and endpoint identification settings. ALPN is an **application-layer** decision, not a TLS version or cryptographic algorithm.

## 3. Choosing currently appropriate TLS versions

### 3.1. Prefer TLS 1.3, conditional TLS 1.2

| Protocol | Choice for new deployments | Reason |
| --- | --- | --- |
| `TLSv1.3` | **Preferred** | Modern TLS design, uses modern AEAD cipher suites, and simplifies several mechanisms compared to TLS 1.2 |
| `TLSv1.2` | **Acceptable when compatibility is needed and algorithms are controlled** | Can use ECDHE and AES-GCM with proper cert verification; must avoid legacy/weak suites |
| `TLSv1.1` and `TLSv1` | Do not use for new connections | No longer aligned with modern TLS security guidance |
| SSLv2 / SSLv3 | Do not use | Insecure SSL versions for modern deployments |

IETF RFC 9325 recommends supporting and preferring TLS 1.3, while still detailing secure TLS 1.2 configurations for environments needing compatibility. An **internal** service can choose *TLS 1.3 only* if all clients support it; a public API with legitimate TLS 1.2 partners can enable both without weakening cipher or certificate policies.

Do not assume "TLS 1.2" automatically means weak or "TLS 1.3" means everything is secure: an endpoint can still misconfigure its trust manager, hostname validation, private keys, certificates, or access control.

### 3.2. Supported, enabled, and negotiated differ

- `SSLSocket.getSupportedProtocols()` / `SSLContext.getSupportedSSLParameters().getProtocols()`: versions the implementation **recognizes/can support**.
- `SSLSocket.getEnabledProtocols()` / `getDefaultSSLParameters().getProtocols()`: versions **currently enabled** on a connection/default context.
- `SSLSession.getProtocol()`: version **actually negotiated** after the handshake.

The same distinction holds for cipher suites: `getSupportedCipherSuites()` does not mean all suites are enabled or permitted. An algorithm may appear in the supported list yet be excluded from TLS handshakes by **`jdk.tls.disabledAlgorithms`**. Calling `setEnabledProtocols()` or `setEnabledCipherSuites()` does not bypass the JDK's disabled-algorithm policy.

`SSLContext.getInstance("TLS")` is a general TLS context name; by itself it **does not lock** the protocol to TLS 1.3 only and does not guarantee identical settings across runtimes. Never infer policy from the context name without checking enabled parameters and post-handshake results.

### 3.3. Configuring at the true TLS termination point

If Internet traffic terminates TLS at a **gateway/reverse proxy/load balancer** before forwarding internal HTTP to Java, JSSE settings inside the backend app **do not govern** the TLS handshake between users and the gateway. Apply policy at the component that terminates TLS, and evaluate whether TLS/mTLS is required for the gateway → app hop. For multi-hop architectures, assess each hop independently.

## 4. Choosing still-appropriate cipher suites and algorithms

### 4.1. TLS 1.3

Common TLS 1.3 cipher suite names include:

- `TLS_AES_128_GCM_SHA256`
- `TLS_AES_256_GCM_SHA384`
- `TLS_CHACHA20_POLY1305_SHA256`

These suites use **AEAD** to provide both encryption and authentication of data. **A TLS 1.3 suite name does not indicate whether the certificate is RSA or ECDSA**, nor does it specify the key-exchange named group. Seeing AES-256 does not imply every link in the connection achieves 256-bit security strength.

Actual supported/enabled suites depend on provider, CPU, configuration, and JDK version. For most HTTP clients, prefer an updated JDK's secure defaults, setting an explicit allowlist only when clearly required and tested.

### 4.2. TLS 1.2

When TLS 1.2 is needed, prefer cipher suites using **ECDHE** (ephemeral key exchange supporting forward secrecy) with **AES-GCM**:

- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`
- `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256`
- `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384`
- `TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384`

This list illustrates **well-designed suite families**; choose only names compatible with the server's cert/key, supported by both client and server, and allowed by the provider. Not every runtime necessarily enables all of them.

In new policies, avoid static RSA key transport `TLS_RSA_WITH_*`, static ECDH, anonymous/NULL suites, RC4, DES, 3DES, MD5 or SHA-1 signatures, and outdated CBC modes. Many such algorithms are disabled in current JDKs; never re-enable them just for compatibility with an un-upgraded server. With TLS 1.2, pay attention to **forward secrecy**, peer authentication, and organizational algorithm constraints.

### 4.3. Ciphers, signatures, and named groups are separate settings

| Component | Modern example | Role |
| --- | --- | --- |
| Cipher suite | `TLS_AES_128_GCM_SHA256` | Protects transmitted traffic in TLS 1.3 |
| Signature scheme | RSA-PSS/SHA-256, ECDSA with SHA-256 per appropriate profile | Proves ownership of key/certificate |
| Named group | `x25519`, `secp256r1` (when policy/provider allow) | Key exchange / deriving shared secret |
| X.509 certificate key | RSA or EC meeting approved security thresholds | Authenticates peer identity |

`x25519` is a key-exchange mechanism, **not** a certificate signature type. In TLS 1.3, signature scheme and named group selection are decoupled from the cipher suite name. When a provider/JDK introduces new algorithms or hybrid groups, adopt them only after verifying policy and compatibility; do not assume all JDKs expose identical algorithm sets.

### 4.4. When should you set a cipher suite allowlist manually?

Configure a manual allowlist only if mandated by a security baseline/partner and the implementer understands:

1. Which cipher suites are genuinely supported by the provider and **not disabled**.
2. Differences between TLS 1.2 and TLS 1.3 suite names.
3. The server's key/certificate type, signatures, and named groups.
4. HTTP/2 over ALPN requirements and application-protocol cipher constraints.
5. Potential changes across JDK upgrades; re-test after every upgrade.

Blindly copying a suite list from an older JDK easily breaks TLS 1.3 negotiation or leaves no secure intersection.

## 5. Java Security: two algorithm constraint layers

Two key JSSE/JCA security properties:

| Security property | Where applied |
| --- | --- |
| `jdk.tls.disabledAlgorithms` | Disables/restricts non-compliant TLS protocol versions, cipher suites, key-exchange mechanisms, signatures, and key sizes |
| `jdk.certpath.disabledAlgorithms` | Disables/restricts algorithms/keys along the **certificate path** during PKIX/certpath validation |

**These are Java security properties**, normally managed via the JDK's `conf/security/java.security` or runtime-supported security property configs. Distinguish them from **system properties** like `jdk.tls.client.protocols`, `jdk.tls.server.protocols`, and `javax.net.ssl.trustStore`. Passing `-Djdk.tls.disabledAlgorithms=...` should not be assumed to alter the same value read by `Security.getProperty(...)`.

`disabledAlgorithms` values **vary across JDK vendors, versions, and updates**. Do not memorize one disabled list as universally accurate. Even if an API marks something "supported," security policy can block it during the handshake.

Illustrative Java snippet to inspect the effective policy:

```java
String tlsPolicy = java.security.Security.getProperty(
        "jdk.tls.disabledAlgorithms");
String certPolicy = java.security.Security.getProperty(
        "jdk.certpath.disabledAlgorithms");
```

This snippet must sit inside a Java program/method, not as a standalone file. Determining effective policy requires checking **both properties**, provider configuration, and peer policy. Never relax JVM-wide security restrictions arbitrarily to fix one service's TLS error.

## 6. Choosing X.509 certificate policies

An HTTPS client needs to know **it is talking to the right server**, not merely any encrypted channel. If an application disables hostname checks or uses a trust-all manager, an attacker can complete a valid TLS handshake as a **rogue server**.

### 6.1. Certificate chain verification

The trust manager/PKIX must build and verify a path from the **leaf certificate** through intermediate CAs to an approved **trust anchor**. Beyond valid signatures, check:

- **Validity:** certificate falls within `notBefore` / `notAfter`; server/client clocks must be accurate.
- **Basic constraints:** intermediate/root CAs have CA role and valid path length constraints.
- **Key usage / extended key usage:** certificate matches its intended purpose, e.g., `serverAuth` on server certs and `clientAuth` for mTLS when needed.
- **Signature/key algorithms:** permitted by security policy; in common profiles, 2048-bit+ RSA or equivalent-strength EC keys are baseline practice, though organizational policy may be stricter.
- **Revocation when required:** OCSP/CRL must actually be enabled with a verification source, network reachability, and rules for unreachable verification services.

**Never assume every JSSE client checks OCSP/CRL revocation by default.** Even setting `ocsp.enable=true` alone does not guarantee every TLS path checks revocation: the trust manager/PKIX and provider must be configured for revocation checking and tested with suitable certs/paths.

### 6.2. Hostname verification and Subject Alternative Name

A certificate **can be signed by a trusted CA yet issued for a different name**. Hence, beyond the chain, the client must verify the target hostname matches an identity in **Subject Alternative Name (SAN)** per HTTPS rules. Never skip SAN/hostname checks merely because `getPeerCertificates()` returns a certificate array.

With high-level HTTPS APIs like `java.net.http.HttpClient`, use default HTTPS configuration to get endpoint verification. With **raw `SSLSocket`/`SSLEngine` managed by your app**, enable:

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);
```

This is an illustrative snippet for an already created HTTPS TLS socket requiring `import javax.net.ssl.SSLParameters;`. Apply **before the handshake**. For non-HTTPS TLS protocols, use a peer identity check matching that protocol's contract; do not assume every protocol follows HTTPS hostname rules.

**SNI (Server Name Indication)** is the name the client sends to help the server pick a virtual host and certificate; **it does not replace client-side hostname verification**. Sending the right SNI can still fall victim to MITM if the trust manager or endpoint check is disabled.

### 6.3. Truststore and keystore

- **Truststore:** holds approved CA/certificate trust anchors used to verify peers.
- **Keystore:** can hold certificates and private keys used by a server or mTLS client to prove its identity.
- **TrustManager/PKIX:** executes path validation logic (may use custom configuration).
- **Hostname verification:** checks the exact identity requested by the app; "the CA is trusted" is no substitute.

When using an internal CA, verify its fingerprint over a trusted channel before importing into the truststore. Example `keytool` commands (POSIX shell; on PowerShell run each command on one line):

```bash
keytool -importcert -alias internal-root \
  -file internal-root.pem \
  -keystore app-truststore.p12 -storetype PKCS12

keytool -list -v \
  -keystore app-truststore.p12 -storetype PKCS12
```

The commands prompt for passwords when needed. **Never put keystore/truststore passwords in source code, logs, or arguments exposed in process lists.** Use runtime secret management mechanisms.

When setting `javax.net.ssl.trustStore`, remember a specified truststore **replaces** the JDK default truststore. If your custom file contains only a private CA, the app may lose trust for public roots. Design a controlled merged trust policy or a dedicated `SSLContext` for internal peers; never temporarily drop in trust-all.

### 6.4. mTLS, renewal, and revocation

In **mutual TLS (mTLS)**, the server also validates the client certificate's chain, `clientAuth`, validity, algorithms, and a dedicated trust policy. Servers can require client certs via `SSLParameters.setNeedClientAuth(true)` or framework/proxy settings. This is **two-way authentication** and does not exempt the client from checking the server's hostname.

Real certificate management requires expiry monitoring, automated renewal, key rotation, CA rollover planning, and revocation handling. If using certificate pinning, plan for key rotation and intermediate changes; manual pinning often causes outages without a rotation process. Never trust all certificates just to avoid CA rotation errors.

## 7. ALPN: a separate application protocol layer

In ALPN, the client sends a list of application protocol names it understands; the server picks a compatible value during the TLS handshake. Java 9+ API:

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setApplicationProtocols(
        new String[] { "h2", "http/1.1" });
socket.setSSLParameters(parameters);

socket.startHandshake();
String protocol = socket.getApplicationProtocol();
```

This is an **illustrative snippet inside a program with an `SSLSocket socket`**, not a standalone program. After the handshake, `getApplicationProtocol()` returns the chosen protocol; empty string when ALPN was not negotiated, or `null` when info/result is unavailable depending on timing.

| Selected TLS | Selected ALPN | Meaning |
| --- | --- | --- |
| `TLSv1.3` | `h2` | HTTP/2 over TLS 1.3 |
| `TLSv1.3` | `http/1.1` | HTTP/1.1 over TLS 1.3 |
| `TLSv1.2` | `h2` | HTTP/2 over TLS 1.2 with compliant TLS profile |
| `TLSv1.2` | `http/1.1` | HTTP/1.1 over TLS 1.2 |

These combinations can be valid; there is **no guarantee** a specific server will pick them. Do not equate ALPN `h2` with TLS 1.3, and do not infer from `TLSv1.3` that the application automatically speaks HTTP/2.

**Important consequence:** once `h2` is negotiated, the application layer must speak HTTP/2 framing. You cannot write HTTP/1.1 text onto a raw TLS socket that selected `h2`. For typical HTTP apps, use an HTTP client/framework supporting HTTP/2 so it manages ALPN and wire formatting.

**HTTP/3** runs over QUIC with integrated TLS 1.3, not merely by adding `"h3"` to a TCP `SSLSocket`. Using HTTP/3 requires a corresponding QUIC protocol/transport stack.

## 8. Complete example 1 — inspecting JDK-supported TLS (offline)

File **`TlsPolicyInspect.java`**, compiles with Java 17+:

```java
import java.security.Security;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public class TlsPolicyInspect {
    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null);

        SSLParameters supported = context.getSupportedSSLParameters();
        SSLParameters defaults = context.getDefaultSSLParameters();

        System.out.println("Supported: "
                + Arrays.toString(supported.getProtocols()));
        System.out.println("Default enabled: "
                + Arrays.toString(defaults.getProtocols()));
        System.out.println("TLS policy configured: "
                + (Security.getProperty(
                        "jdk.tls.disabledAlgorithms") != null));
        System.out.println("Certpath policy configured: "
                + (Security.getProperty(
                        "jdk.certpath.disabledAlgorithms") != null));
    }
}
```

Run:

```bash
javac --release 17 TlsPolicyInspect.java
java TlsPolicyInspect
```

**Non-fixed stdout:** supported lists, enabled lists, and presence of security properties vary by JDK/provider. For example, on a modern JDK, enabled may contain `[TLSv1.3, TLSv1.2]`. The two property flags printing `true` **only confirm the properties exist**, not which specific algorithms are blocked or allowed.

The program connects to no server, so it checks neither certificate chains, hostnames, ALPN, nor negotiated protocols. This checks **baseline runtime configuration**, not a live connection test.

## 9. Complete example 2 — secure TLS handshake and inspecting results

File **`TlsHandshakeProbe.java`** runs on JDK 17+, requiring connectivity to an HTTPS endpoint and an appropriate truststore. It restricts to TLS 1.3/1.2, enables HTTPS endpoint identification, and offers `h2` / `http/1.1`.

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.Arrays;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public class TlsHandshakeProbe {
    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "example.com";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 443;

        SSLSocketFactory factory =
                SSLContext.getDefault().getSocketFactory();

        try (Socket tcp = new Socket()) {
            tcp.connect(new InetSocketAddress(host, port), 5000);

            try (SSLSocket tls = (SSLSocket) factory.createSocket(
                    tcp, host, port, true)) {

                tls.setSoTimeout(5000);
                String[] protocols = Arrays.stream(
                        tls.getEnabledProtocols())
                        .filter(p -> p.equals("TLSv1.3")
                                  || p.equals("TLSv1.2"))
                        .toArray(String[]::new);

                if (protocols.length == 0) {
                    throw new SSLException(
                            "No permitted TLS 1.2/1.3");
                }

                SSLParameters parameters = tls.getSSLParameters();
                parameters.setProtocols(protocols);
                parameters.setEndpointIdentificationAlgorithm("HTTPS");
                parameters.setApplicationProtocols(
                        new String[] { "h2", "http/1.1" });
                tls.setSSLParameters(parameters);

                tls.startHandshake();

                SSLSession session = tls.getSession();
                String alpn = tls.getApplicationProtocol();

                System.out.println("TLS=" + session.getProtocol());
                System.out.println("Cipher=" + session.getCipherSuite());
                System.out.println("ALPN=" +
                        (alpn == null || alpn.isEmpty()
                                ? "(none)" : alpn));
                System.out.println("Peer certificates=" +
                        session.getPeerCertificates().length);
            }
        }
    }
}
```

Commands:

```bash
javac --release 17 TlsHandshakeProbe.java
java TlsHandshakeProbe example.com 443
```

**No fixed fabricated stdout**: exact cipher name, TLS version, ALPN, and certificate count depend on the server and runtime. If the chain is untrusted, hostname mismatches, no protocol overlaps, or an algorithm is disallowed, the handshake must fail rather than silently bypassing verification.

Explanation:

- `createSocket(tcp, host, port, true)` passes the target hostname to the TLS socket; the implementation may use that hostname for SNI.
- `setEndpointIdentificationAlgorithm("HTTPS")` enforces HTTPS hostname identity checking during the handshake.
- `protocols` retains only TLS 1.3/1.2 from the socket's **already enabled** protocols; it neither re-enables legacy TLS nor overrides `disabledAlgorithms`.
- `setApplicationProtocols(...)` sends only the **proposed ALPN list** without guaranteeing the server picks `h2`.
- `getProtocol()` and `getCipherSuite()` inspect negotiated settings rather than guessing from `SSLContext("TLS")`.
- This is a **handshake probe**, making no HTTP request. If ALPN selects `h2`, the app needs an HTTP/2 stack to exchange HTTP properly.

If `example.com` is unreachable from your test environment, use an **authorized** HTTPS endpoint with a valid certificate. Avoid modifying code to "trust-all" just to print stdout.

## 10. Complete example 3 — using HttpClient for HTTP/2 over HTTPS

In real applications, `java.net.http.HttpClient` (stable since Java 11) handles HTTP and ALPN, usually beating building HTTP/2 over raw sockets. Below is a program **compilable with `--release 17`**, not depending on `HttpClient` close APIs introduced in later Java versions.

File **`ModernHttpsClient.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ModernHttpsClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP=" + response.version());
        System.out.println("Status=" + response.statusCode());
    }
}
```

Run:

```bash
javac --release 17 ModernHttpsClient.java
java ModernHttpsClient
```

**Network/server-dependent stdout:** `HTTP_2` or `HTTP_1_1` is the actual HTTP version; `statusCode` also varies. Requesting `HttpClient.Version.HTTP_2` does not guarantee the peer agrees to HTTP/2, and getting `HTTP_2` does not imply the transport necessarily used TLS 1.3.

`HttpClient` manages ALPN for the HTTP versions it supports. Do not manually override `SSLParameters.setApplicationProtocols` on an HTTP client/framework without specific guidance; overriding it can break HTTP/2 selection. If a framework exposes its own TLS settings, configure versions/ciphers/trust through that framework's API.

## 11. mTLS and application certificates

In standard HTTPS, the client authenticates the server certificate. With **mutual TLS**, the server also requires the client to present a certificate and validates its chain, `clientAuth` key usage/extended key usage, and trust policy for client identities.

On a JSSE server, `SSLParameters.setNeedClientAuth(true)` expresses mandatory client certificates; however, in real server applications this is often configured on the web container, reverse proxy, or framework owning the TLS endpoint. An mTLS client needs a keystore holding the **client private key/certificate**; having only a truststore to verify the server is not enough.

Do not confuse mTLS with application authorization: a certificate proves an identity at the connection layer; resource access still needs proper authorization policies. Nor does mTLS exempt the client from verifying the server's hostname.

## 12. Deployment profiles by environment

| Scenario | TLS & algorithm choice | Certificates/ALPN to watch |
| --- | --- | --- |
| Public HTTPS API | Prefer TLS 1.3, allow TLS 1.2 if legitimate clients still need it | Trusted public CA, exact SANs, compliant certs/keys; `h2` and `http/1.1` as capable |
| Internal API controlling all clients | Can be TLS 1.3 only if all components support it | Managed private CA; exact hostnames; consider mTLS |
| Partner supporting only TLS 1.2 | TLS 1.2 with ECDHE/AES-GCM, never downgrade to weak ciphers | Confirm valid server cert and required ALPN/HTTP version |
| Proxy/gateway termination | Configure policy where **TLS actually handshakes** | Verify each hop, including proxy → app if encrypted onward |
| Microservices with mTLS | Prefer TLS 1.3, TLS 1.2 per policy | ServerAuth/clientAuth, mutual trust policy, cert and key rotation |

These profiles are **guidelines**, not substitutes for organizational policy or real testing. "Still supported" must be verified against driver/provider version docs, runtime configs, and the peer side.

## 13. Monitoring, rotating, and revoking certificates

- Track `notAfter` dates of all relevant leaf and intermediate certificates; automate renewal and test chains post-renewal.
- Maintain a plan to rotate private keys and trust anchors if a certificate/CA is revoked or compromised; avoid updating all clients simultaneously without a controlled overlap window.
- Verify SANs match real DNS endpoints, especially when changing domains, creating service aliases, or replacing ingresses.
- Inspect `keyUsage`, `extendedKeyUsage`, signature algorithms, key lengths, and PKIX constraints before shipping certificates to production.
- If policy requires revocation, configure OCSP/CRL fully and define behavior when revocation sources are unreachable. Never assume revocation is enabled automatically in every JSSE setup.
- With certificate pinning, weigh the operational impact when CAs/intermediates/keys change. Use it only for a clear security requirement with a pin-rotation workflow; never pin manually as a workaround for truststore errors.
- Never store private keys or passwords in repositories; restrict key access, audit changes, and use environment secret management.

## 14. Diagnosing failures by layer

| Symptom | Layer to inspect | Appropriate action |
| --- | --- | --- |
| `protocol_version`, `handshake_failure` | Non-overlapping TLS versions/cipher suites | Check enabled/supported on both ends, security properties, upgrade peer |
| `no cipher suites in common` | No shared algorithms/keys/certs/policy | Inspect ciphers, key-exchange groups, signature schemes, and certificates |
| `PKIX path building failed` | Cannot build chain to a trusted anchor | Inspect root/intermediate CAs, truststore, and server chain |
| `No subject alternative DNS name matching ...` | Hostname mismatches SAN | Fix URL hostname or issue a cert with the right name |
| `CertificateExpiredException` | Certificate validity or skewed clock | Renew cert, check system clock/chain |
| `Certificates do not conform to algorithm constraints` | Signature algorithm or key size violates policy | Replace cert/key/provider appropriately; do not re-enable weak algorithms |
| Empty `getApplicationProtocol()` | No common ALPN or server did not negotiate | Check `h2`/`http/1.1` names, server support, and HTTP stack |
| TLS succeeds yet HTTP/2 fails | HTTP framing mismatches selected ALPN | Use an HTTP/2 client/framework instead of sending HTTP/1.1 text |
| Partner connections break after JDK upgrade | Default ciphers, truststore, or algorithm constraints may have changed | Compare effective configs, upgrade partner, test rejected cases |

**Diagnostic steps:** locate where TLS terminates, record JDK/provider, enabled versions/ciphers, and security properties, capture negotiated post-handshake parameters, verify chain/SAN, and retest against valid peers and certificates. When fixing, also test **cases that must fail** such as wrong hostnames, untrusted CAs, legacy TLS, and disabled ciphers.

To inspect handshakes in a SunJSSE test environment, you can use:

```bash
java -Djavax.net.debug=ssl:handshake TlsHandshakeProbe example.com 443
```

TLS logs can expose hostnames, certificate lists, handshake info, and sensitive operational data. Enable them under control, restrict retention, and turn them off when finished. Debug logs do not substitute for testing certificates or application policy.

## 15. Common mistakes to avoid

1. **Java 9 has ALPN, so it has TLS 1.3:** false; TLS 1.3 arrived in JDK 11.
2. **`SSLContext("TLS")` guarantees everything is secure:** false; you must verify enabled protocols/ciphers and trust/hostname policies.
3. **Seeing `TLSv1` in supported means it is allowed:** false; it may be blocked by `disabledAlgorithms`.
4. **TLS 1.2 is inherently insecure:** inaccurate; secure TLS 1.2 configurations exist, provided ciphers/certs are tightly controlled.
5. **A TLS 1.3 cipher containing AES-256 means certs/key exchange are also 256-bit:** false; those algorithms serve distinct roles.
6. **Truststore has a trusted CA, so hostname verification isn't needed:** false; you must verify SAN/endpoint identity.
7. **SNI is hostname verification:** false; SNI helps the server choose a virtual host, without authenticating the peer.
8. **A successful `getPeerCertificates()` guarantees the hostname was right:** false if the client did not enable endpoint identification.
9. **Setting `ocsp.enable` makes every JSSE client check revocation:** false; full revocation configuration and policy are needed.
10. **ALPN `h2` forces TLS 1.3:** false; HTTP/2 can run over TLS 1.2 with a compatible profile.
11. **After ALPN `h2` you can still send HTTP/1.1 text:** false; you must use HTTP/2 framing.
12. **Forcing `HttpClient.Version.HTTP_2` guarantees the server responds in HTTP/2:** false; check the actual version.
13. **When one TLS partner fails, disable `disabledAlgorithms` JVM-wide:** dangerous; fix the peer/cert or handle exceptions through a controlled process.
14. **Importing arbitrary certs into the truststore or using trust-all to clear errors:** leaves the app vulnerable to server impersonation.
15. **Updating the JDK requires no connection retesting:** false; CA, provider, and policy changes can affect compatibility and security behavior.

## 16. Self-check questions

1. **On Java 17+, which version should you prefer?** TLS 1.3, retaining TLS 1.2 if compatibility is needed with a secure configuration.
2. **Was TLS 1.3 introduced in Java 9?** No. Java 9 added the ALPN API; TLS 1.3 arrived in JDK 11.
3. **Does `getSupportedProtocols()` prove a version is permitted for negotiation?** No. Check enabled protocols, `disabledAlgorithms`, and handshake outcomes.
4. **Does `TLS_AES_128_GCM_SHA256` tell you whether the server uses an RSA or ECDSA certificate?** No; certificates/signatures are separate from TLS 1.3 cipher suites.
5. **When TLS 1.2 is mandatory, what is a reasonable choice?** ECDHE + AES-GCM, valid certificates, and full hostname validation.
6. **If the trust chain is valid yet SAN mismatches the hostname, should it pass?** No; that is a server identity failure.
7. **Does SNI replace client-side hostname verification?** No.
8. **Is `jdk.tls.disabledAlgorithms` a normal system property?** No; it is a Java security property.
9. **After a handshake, how do you check the TLS version and cipher?** `SSLSession.getProtocol()` and `getCipherSuite()`.
10. **Is `TLSv1.3 + http/1.1` possible?** Yes.
11. **Does ALPN `h2` mean you already have an HTTP/2 parser?** No; an HTTP stack handling frames is required.
12. **With `HttpClient` requesting HTTP/2, where do you check the outcome?** `HttpResponse.version()`.
13. **What should an internal service needing a private CA do?** Verify the CA over a trusted channel, manage appropriate truststores/`SSLContext`, and never enable trust-all.
14. **If checking revoked certificates is required, is relying solely on the OS certificate store enough?** No; ensure revocation checking is configured and tested in the actual verification path.
15. **Why retest after a JDK upgrade?** Default protocols, cipher suites, CAs, and algorithm constraints can change.

## 17. Deployment checklist for current Java services

- [ ] Know which exact component runs the TLS handshake; do not confuse the application with a proxy.
- [ ] Prefer TLS 1.3; allow TLS 1.2 only when needed and with secure ciphers.
- [ ] SSLv3, TLS 1.0/1.1, and legacy ciphers are not re-enabled.
- [ ] Suites, signatures, and named groups are provider-supported and comply with security properties.
- [ ] Client validates chain, SAN/hostname, validity period, EKU/keyUsage, and algorithms/key sizes.
- [ ] Trusted truststore is present, with private CAs and mTLS scoped properly.
- [ ] Revocation checking is configured if required by security policy.
- [ ] No trust-all managers or accept-all hostname verifiers exist.
- [ ] ALPN advertises only application protocols the HTTP stack actually handles.
- [ ] Logs/metrics observe TLS version, cipher, ALPN, and cert errors on live paths.
- [ ] Both successful handshakes and cases policy must reject are tested.
- [ ] Certificate renewal/rotation is monitored, with retesting after JDK/provider upgrades.

## Authoritative references

- Oracle Java SE 27 — JSSE Reference Guide (TLS, cipher policy, certificate validation, SNI, ALPN): https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html
- Oracle Java SE 27 — `SSLParameters`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLParameters.html
- Oracle Java SE 27 — `SSLSocket`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLSocket.html
- Oracle Java SE 27 — `SSLSession`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLSession.html
- OpenJDK JEP 244 — ALPN (Java 9): https://openjdk.org/jeps/244
- OpenJDK JEP 332 — TLS 1.3 (Java 11): https://openjdk.org/jeps/332
- IETF RFC 9325 — Recommendations for Secure Use of TLS and DTLS: https://www.rfc-editor.org/rfc/rfc9325
- IETF RFC 8446 — TLS 1.3: https://www.rfc-editor.org/rfc/rfc8446

**Remember:** TLS is secure when **the version is right, algorithms are permitted, certificates/hostnames are authenticated, and the ALPN application protocol is handled accurately**. Verify effective settings at the real handshake termination point and on the exact JDK/provider, rather than assuming from API names or intended config values.