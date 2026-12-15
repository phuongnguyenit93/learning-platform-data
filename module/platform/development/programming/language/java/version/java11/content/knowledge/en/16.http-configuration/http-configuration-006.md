# `SSLContext`, `SSLParameters`, and Certificates When Configuring HTTPS (Java 11+)

## 1. Lesson objectives

When using `java.net.http.HttpClient` to call an `https://...` URL, Java performs a **TLS handshake** before exchanging HTTP messages over the secure connection. In this step, the client must verify the server's identity, negotiate the TLS version, cipher suite, and appropriate parameters, and only then send application data.

Three components have distinct roles:

- **`SSLContext`:** defines the **TLS foundation and security material** for the connection, such as the `KeyManager` for client identity, the `TrustManager` checking server trust, and a secure random source. It is the factory for the underlying TLS engines/sockets.
- **`SSLParameters`:** describes **handshake parameters** such as permitted TLS versions, cipher suites, endpoint identification algorithm, SNI, and certain policies. It is **not where certificates or private keys are stored**.
- **X.509 certificate:** an electronic document binding a name/identifier to a **public key**, containing a validity period, issuer, signature, extensions, and verification metadata. A **truststore** manages trusted trust anchors/certificates; a **keystore holds private keys** used when the client must present a certificate for **mutual TLS (mTLS)**.

In Java 11, `HttpClient.Builder` provides:

```java
HttpClient client = HttpClient.newBuilder()
        .sslContext(context)
        .sslParameters(parameters)
        .build();
```

This lesson focuses on Java 11 APIs that **remain applicable in modern JDKs**, along with safe configuration choices. It does not recommend TLS 1.0/1.1, SSLv3, trust-all certificates, disabling hostname verification, or bypassing security checks to "fix" handshakes.

## 2. How do HTTPS, TLS, and HTTP Client relate?

Typical workflow:

```text
HttpRequest to https://api.example.com
          |
          v
HttpClient / TCP connection (possibly via proxy)
          |
          v
TLS handshake
  - negotiate TLS version / cipher suite
  - server presents certificate chain
  - TrustManager validates trust path
  - verify hostname in certificate
  - if server requires mTLS, client presents suitable certificate
          |
          v
TLS session established
          |
          v
Send protected HTTP request, receive HTTP response
```

TLS protects the confidentiality and integrity of data in transit, but **does not guarantee the application content is valid**. For example, even if HTTPS succeeds, HTTP can return `401`, `403`, or `500` due to server logic.

Distinguish:

1. **TLS protocol version:** `TLSv1.2`, `TLSv1.3`, used for connection security.
2. **HTTP protocol version:** `HTTP_1_1`, `HTTP_2`, used for request/response exchange. HTTP/2 over TLS typically uses **ALPN** for negotiation, distinct from TLS 1.3 itself.
3. **Certificate validation:** checking the certificate chain, signatures, trust anchor, validity period, intended usage, and policy conditions.
4. **Hostname verification:** matching the target server name against the certificate's identity, typically via the appropriate **Subject Alternative Name (SAN)**.

Merely building an `HttpClient` **does not perform a TLS handshake**. The actual connection is created when `send` or `sendAsync` needs to communicate with an HTTPS endpoint (or reuses an existing connection).

## 3. When is the default TLS configuration sufficient?

In most applications connecting to HTTPS services using **public CAs trusted by the JDK**, the **safest and simplest** choice is to keep the default configuration:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;

HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
        .GET()
        .build();

// Illustrative only: sends real network traffic and requires handling IOException,
// InterruptedException, timeout, and response status.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

The snippet above is **not a standalone program**: place it in a class/method with appropriate imports and exception handling. It only illustrates default usage; no fixed HTTP status or body is assumed.

Per the Javadoc, if `HttpClient.Builder.sslContext(...)` is not called, the HTTP client uses the **default SSLContext**. If `sslParameters(...)` is not called, the client uses an **implementation-dependent default set of TLS parameters**. The default configuration is the normal choice when no internal CA, mTLS, or special TLS restrictions are required.

**Do not create a custom TrustManager just for ordinary HTTPS calls.** A flawed TrustManager can accidentally break certificate validation. If a valid certificate from a public service reports an error, verify the chain, hostname, clock, and actual truststore in use before changing configuration.

## 4. `SSLContext` — configuring trust material and identity

### 4.1. Key APIs

| API | Role |
| --- | --- |
| `SSLContext.getDefault()` | Retrieves the default TLS context initialized per the JSSE/JDK environment |
| `SSLContext.getInstance("TLS")` | Creates an SSLContext for the TLS protocol family; requires `init(...)` before use |
| `context.init(keyManagers, trustManagers, secureRandom)` | Supplies client identity source, server trust source, and randomness |
| `context.getDefaultSSLParameters()` | Returns the **default** TLS parameters provided by the context |
| `context.getSupportedSSLParameters()` | Returns parameters **supported** by the provider, not necessarily all enabled by policy |
| `clientBuilder.sslContext(context)` | Attaches the context for the HttpClient's HTTPS connections |

Illustrative code:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(null, null, new SecureRandom());

HttpClient client = HttpClient.newBuilder()
        .sslContext(context)
        .build();
```

In `init(...)`, passing `null` for TrustManager lets JSSE choose the default trust manager from its providers per policy. `null` for KeyManager means providing no custom client identity. However, in real applications, **if no customization is needed, prefer `HttpClient.newHttpClient()` or `SSLContext.getDefault()`** to preserve the system configuration as designed.

### 4.2. `"TLS"` is not `"TLSv1"`

`SSLContext.getInstance("TLS")` specifies the provider's TLS protocol family, **not a fixed TLS 1.0 version**. The actual permitted versions depend on the provider, JSSE security properties, `SSLParameters`, and the server.

Java 11 includes TLS 1.3 (JEP 332); **TLS 1.2 and TLS 1.3** are the modern versions commonly used. Do not re-enable TLS 1.0/1.1 or SSLv3 merely to connect to an outdated system. If a server does not support a secure version, upgrade the server or choose an approved secure intermediary rather than weakening JVM-wide configuration.

### 4.3. TrustManager and KeyManager are opposite directions

| Component | What is it used for? | Scenario |
| --- | --- | --- |
| `TrustManager` / `TrustManagerFactory` | Evaluates whether the server certificate chain is trusted | Client calling an HTTPS server using a public CA or internal CA |
| `KeyManager` / `KeyManagerFactory` | Selects the **client's certificate and private key** when the server requests client authentication | mTLS |
| `SecureRandom` | Randomness source for TLS operations requiring cryptographic randomness | Initializing SSLContext |
| `SSLParameters` | Additional handshake options | Restricting TLS versions, endpoint identification |

For ordinary HTTPS connections, the client **does not need its own private key** to authenticate the server. Conversely, if the server requires mTLS, configuring a **client keypair and certificate chain** is mandatory per the server contract.

## 5. `SSLParameters` — TLS versions, cipher suites, endpoint identification

### 5.1. Key methods

| Method | Meaning | Warning |
| --- | --- | --- |
| `setProtocols(String[])` | Proposes allowed TLS versions | Choose only versions supported by the provider and permitted by policy |
| `setCipherSuites(String[])` | Selects cipher suites | Manual selection easily breaks compatibility or weakens security if weak suites are chosen |
| `setEndpointIdentificationAlgorithm("HTTPS")` | Enables HTTPS endpoint identity checking in supporting TLS engines | **Never disable** to bypass hostname mismatch errors |
| `setServerNames(List<SNIServerName>)` | Controls SNI in supporting engines/sockets | SNI is a virtual-host selection hint; **it does not replace** hostname verification |
| `setApplicationProtocols(String[])` | ALPN protocol names when using compatible engines/sockets | `HttpClient` may **manage the ALPN list internally**; do not set it arbitrarily on the HTTP client |
| `getProtocols()` / `getCipherSuites()` | Reads back configured values | Not proof that TLS actually negotiated those values |

The `HttpClient.Builder.sslParameters(...)` Javadoc notes that **parameters managed internally by the HTTP client, such as the ALPN application protocol list, may be ignored**. Therefore, do not use `SSLParameters.setApplicationProtocols(...)` to force `HttpClient` to use HTTP/2; `HttpClient.Builder.version(HTTP_2)` is only an **HTTP version preference**, and the actual version depends on server negotiation.

Also distinguish **supported** from **enabled**:

- `getSupportedSSLParameters()` indicates which algorithms/versions the provider is capable of implementing.
- `getDefaultSSLParameters()` indicates the context's default selection.
- `jdk.tls.disabledAlgorithms` rules and JVM security policies can disable an algorithm even if it appears in the supported list.
- The final version and cipher are only known after a successful TLS handshake.

### 5.2. Selecting TLS 1.2/1.3 based on provider capabilities

```java
List<String> supported = Arrays.asList(
        context.getSupportedSSLParameters().getProtocols());

List<String> chosen = Stream.of("TLSv1.3", "TLSv1.2")
        .filter(supported::contains)
        .collect(Collectors.toList());

if (chosen.isEmpty()) {
    throw new IllegalStateException("TLS 1.2+ is not supported");
}

SSLParameters params = context.getDefaultSSLParameters();
params.setProtocols(chosen.toArray(new String[0]));
params.setEndpointIdentificationAlgorithm("HTTPS");
```

This is an **illustrative snippet** requiring imports for `SSLContext`, `SSLParameters`, `List`, `Arrays`, `Stream`, `Collectors` and an initialized `context`. A complete runnable example is in section 8.

Prefer obtaining `context.getDefaultSSLParameters()` and modifying **only the needed parameters**, rather than constructing an empty object and losing useful defaults. The code above illustrates restricting TLS when an application has its own policy; it **does not guarantee handshake success**, as certificate, hostname, server support, and security policy must also align.

### 5.3. Defensive copying of `SSLParameters` in HttpClient

Java 11 `HttpClient.Builder.sslParameters(parameters)` **copies the contents** of the passed `SSLParameters` object. `HttpClient.sslParameters()` also **returns a copy** of the client's SSLParameters configuration.

Consequence:

```java
HttpClient client = HttpClient.newBuilder()
        .sslContext(context)
        .sslParameters(params)
        .build();

// Mutating 'params' afterwards does not alter the configuration stored in the client.
SSLParameters exported = client.sslParameters();
// Mutating 'exported' does not modify the client either.
```

Do not treat `SSLParameters` as a live switch to mutate an already-built `HttpClient`. When a different TLS policy is needed, build a new appropriately configured client. Do not call system-wide `SSLContext.setDefault(...)` hoping to affect already-built `HttpClient` instances: the Javadoc states defaults are read at client creation time.

## 6. X.509 certificates: chain, trust anchor, and hostname

### 6.1. What does a certificate prove?

An HTTPS server's X.509 certificate typically contains:

- **Subject** and **Subject Alternative Name (SAN)**: the identities the certificate is authorized to represent. For HTTPS, the hostname must match an appropriate identity, preferring DNS SANs.
- **Issuer**: the organization/certificate that signed the subject.
- **Public key**: the public key bound to the certified identity.
- **Not Before / Not After**: validity time window.
- **Key Usage / Extended Key Usage** and extensions: constraints on permitted usage.
- **Digital signature** of the issuer, enabling certificate path construction and verification.

A certificate is commonly issued by an intermediate CA leading back to a root CA (trust anchor) in the truststore. The server should provide a sufficient chain for the client to verify; some clients may discover intermediates by other mechanisms, though you should not assume that.

**Merely parsing a certificate does not mean trusting it.** `CertificateFactory.getInstance("X.509")` can construct an `X509Certificate` from PEM/DER, yet **does not verify the chain to a trust anchor or check the hostname**.

### 6.2. Checking validity dates is not full validation

```java
try (InputStream in = Files.newInputStream(certPath)) {
    CertificateFactory factory = CertificateFactory.getInstance("X.509");
    X509Certificate cert = (X509Certificate) factory.generateCertificate(in);
    cert.checkValidity(); // Only checks notBefore/notAfter against current time.
    System.out.println(cert.getSubjectX500Principal());
    System.out.println(cert.getIssuerX500Principal());
}
```

This is an **illustrative snippet**; it requires `import java.nio.file.Files, Path;`, `java.io.InputStream`, `java.security.cert.CertificateFactory`, `X509Certificate`, and variable `certPath`.

- `checkValidity()` checks whether the certificate is within its validity dates; **it does not verify the signature/issuer/CA trust or hostname**.
- Use `getSubjectX500Principal()` and `getIssuerX500Principal()` (avoid older deprecated DN APIs).
- To evaluate the full certificate chain, use **PKIX/TrustManager** with explicit trust anchors/policies; for HTTPS, let `HttpClient` and JSSE perform this during the TLS handshake.

### 6.3. Hostname verification is a separate step from CA trust

A server presenting a certificate signed by a reputable CA **is still not valid for every domain name**. If you call `https://api.example.com` while the certificate is only valid for `other.example.com`, hostname verification must reject it.

`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` illustrates requiring endpoint identity checking. With the standard `HttpClient`, do not disable hostname verification or use internal system properties to bypass hostname mismatches. Do not "fix" an error by switching from a hostname to an IP address if the certificate only lists a DNS SAN; connecting by IP requires a certificate with a matching IP SAN.

**SNI is not hostname verification:** SNI sends the hostname to the server so the server picks the right virtual-host certificate; whether the name on the returned certificate matches the endpoint must still be verified.

## 7. Truststore, keystore, and internal CA / mTLS configuration

### 7.1. Truststore: which certificates are trusted?

The JDK/JSSE typically uses a default truststore or one specified in system configuration; for example, `java.home/lib/security/cacerts` or a truststore configured via `javax.net.ssl.trustStore` properties. The exact selection depends on the provider, platform, and JVM security configuration; do not guess solely from a filename.

When calling HTTPS to an **internal CA** service not in the default truststore, you can create an **application-specific truststore** containing the verified CA. Never download a certificate over an untrusted connection and automatically trust it: verify the source, fingerprint, and issuance policy through a **trusted channel**.

One way to inspect a certificate with the current JDK tool:

```bash
keytool -printcert -file corp-ca.pem
```

This command only **prints information**; verify the SHA-256 fingerprint against a trusted source (such as the PKI administration team) before importing the certificate. To import a verified CA:

```bash
keytool -importcert -alias corp-root -file corp-ca.pem \
    -keystore corp-trust.p12 -storetype PKCS12
```

This is Unix shell syntax; on Windows/PowerShell, write arguments on **one line** (or use PowerShell line continuation). Never put truststore passwords directly on the command line or in logs where they can leak through process lists/shell history; let the tool prompt for the password or use the environment's secret-management mechanism.

### 7.2. Creating an SSLContext from a dedicated truststore

Suppose the application **already has** a trusted `corp-trust.p12` and a `char[]` password fetched from a secret manager. Java 11 pattern:

```java
static SSLContext contextFromTruststore(Path path, char[] password)
        throws Exception {
    KeyStore trust = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(path)) {
        trust.load(in, password);
    }

    TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(trust);

    SSLContext ctx = SSLContext.getInstance("TLS");
    ctx.init(null, tmf.getTrustManagers(), new SecureRandom());
    return ctx;
}
```

This is an **illustrative method**, not standalone: it requires imports for `Path`, `Files`, `InputStream`, `KeyStore`, `TrustManagerFactory`, `SSLContext`, and `SecureRandom` inside a class. It assumes the password and truststore already exist; the runnable program in section 8 requires no external files.

Then:

```java
SSLContext context = contextFromTruststore(trustPath, trustPassword);
HttpClient client = HttpClient.newBuilder()
        .sslContext(context)
        .build();
```

**Very important:** initializing `TrustManagerFactory` with `trust` selects **the trust anchors from that custom truststore**. Do not assume default public CAs are automatically merged into that truststore. If you need to trust both an internal CA and default CAs, design an explicit **merged trust-anchor set** via a trust-governance process, or use a verified combined trust manager; never accidentally wipe out the rest of your trust system.

Include only **authorized CA/root/intermediate certificates**; avoid stuffing unverified certificates into the truststore and avoid bypassing chain validation.

### 7.3. Keystore and mTLS (client authentication)

In normal HTTPS, the server sends its certificate so the client authenticates the server. In **mTLS**, the server also requires the client to present a **client certificate and private key**. To enable the Java client to respond, `KeyManagerFactory` is typically used:

```java
// Illustration: assumes clientStore is a PKCS12 KeyStore containing
// private key + client certificate chain and keyPassword is provided.
KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(clientStore, keyPassword);

SSLContext mtlsContext = SSLContext.getInstance("TLS");
mtlsContext.init(
        kmf.getKeyManagers(),
        tmf.getTrustManagers(),
        new SecureRandom());
```

This is **illustrative code**: `clientStore`, `keyPassword`, `tmf`, and corresponding imports must be provided, with real protected credentials. Never hard-code passwords, commit private keys or password-protected PKCS12 files into repositories, or place private keys in HTTP headers.

**`SSLParameters.setNeedClientAuth(true)` is not the primary way to supply a client certificate on `HttpClient`.** That parameter relates to server-mode endpoint behavior in TLS engines; for a client to answer an mTLS request, it needs a **`KeyManager`** configured with the right key and certificate chain matching the server's trust policy.

If the server does not request a client certificate, having a KeyManager does not force one to be sent. Client certificate selection depends on the server's certificate request and the KeyManager's selection logic.

## 8. Complete Java 11 program — safe TLS configuration, no Internet required

The program below **sends no network requests**. It creates a `TrustManagerFactory` using the default truststore, creates `SSLContext("TLS")`, selects TLS 1.2/1.3 if supported by the provider, configures `HTTPS` endpoint identification, builds an `HttpClient`, and verifies **defensive copying of `SSLParameters`** as well as X.509 `CertificateFactory` availability.

Create file **`HttpsTlsConfigDemo.java`**:

```java
import java.net.http.HttpClient;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.CertificateFactory;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.TrustManagerFactory;

public class HttpsTlsConfigDemo {
    public static void main(String[] args) throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init((KeyStore) null);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());

        List<String> supported =
                Arrays.asList(context.getSupportedSSLParameters().getProtocols());
        List<String> chosen = Stream.of("TLSv1.3", "TLSv1.2")
                .filter(supported::contains)
                .collect(Collectors.toList());
        if (chosen.isEmpty()) {
            throw new IllegalStateException("TLS 1.2+ is not supported");
        }

        SSLParameters parameters = context.getDefaultSSLParameters();
        parameters.setProtocols(chosen.toArray(new String[0]));
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        HttpClient client = HttpClient.newBuilder()
                .sslContext(context)
                .sslParameters(parameters)
                .build();

        String[] saved = client.sslParameters().getProtocols();
        System.out.println("same SSLContext: " + (client.sslContext() == context));
        System.out.println("secure protocols configured: " +
                Arrays.stream(saved).allMatch(
                        p -> p.equals("TLSv1.2") || p.equals("TLSv1.3")));
        System.out.println("HTTPS endpoint identification: " +
                "HTTPS".equals(client.sslParameters().getEndpointIdentificationAlgorithm()));

        parameters.setProtocols(new String[0]); // mutate original after build
        System.out.println("client copied parameters: " +
                Arrays.equals(saved, client.sslParameters().getProtocols()));

        SSLParameters exported = client.sslParameters();
        exported.setProtocols(new String[0]); // mutate returned copy
        System.out.println("getter returns independent copy: " +
                Arrays.equals(saved, client.sslParameters().getProtocols()));

        System.out.println("trust managers supplied: " +
                (tmf.getTrustManagers().length > 0));
        System.out.println("X509 certificate factory: " +
                CertificateFactory.getInstance("X.509").getType());
        System.out.println("default client has SSLContext: " +
                (HttpClient.newHttpClient().sslContext() != null));
    }
}
```

Compile and run on **JDK 11 or later**:

```bash
javac --release 11 -encoding UTF-8 HttpsTlsConfigDemo.java
java HttpsTlsConfigDemo
```

**Output verified in a JDK environment with TLS 1.2/1.3 and default trust managers:**

```text
same SSLContext: true
secure protocols configured: true
HTTPS endpoint identification: true
client copied parameters: true
getter returns independent copy: true
trust managers supplied: true
X509 certificate factory: X.509
default client has SSLContext: true
```

Explanation:

1. `tmf.init((KeyStore) null)` asks the provider to use the **default trust material configuration** per JSSE. This is not bypassing trust validation. A customized environment may have a different truststore or configuration.
2. `SSLContext.getInstance("TLS")` combined with `context.init(...)` creates a TLS context with trust managers. The example supplies no client private key because it does not perform mTLS.
3. `chosen` contains only `TLSv1.3` and/or `TLSv1.2` as listed by the provider as supported. If neither modern version is present, the program stops rather than **falling back to TLS 1.0/1.1**.
4. `parameters.setEndpointIdentificationAlgorithm("HTTPS")` retains endpoint verification intent. However, the example performs no handshake; it only confirms the configuration was passed to the client.
5. After building, mutating the original `parameters` **does not alter** the client's stored configuration, and mutating the object returned by `client.sslParameters()` does not alter the client either, due to copying.
6. `CertificateFactory.getInstance("X.509")` only proves the JDK provides the capability to **parse X.509 certificates**; it does not build or validate a certificate chain in this program.
7. `HttpClient.newHttpClient()` has a default SSLContext. This test does not prove any specific server has a valid certificate or that a TLS handshake succeeds because **no network connection is made**.

Those boolean lines can depend on providers/security policies in customized environments. On a standard JDK 11+ with proper TLS configuration, the sample output is verified; production applications must test real HTTPS handshakes against their intended endpoints.

## 9. Distinguishing certificate parsing, validity, chain, and hostname

These are four distinct levels to keep in mind when debugging:

| Check | What it confirms | Tool/concept |
| --- | --- | --- |
| **Parse** | Bytes represent a syntactically valid X.509 certificate | `CertificateFactory.generateCertificate` |
| **Validity period** | Certificate is neither expired nor not-yet-valid | `X509Certificate.checkValidity` |
| **Certificate path trust** | Signature chain/constraints lead to a trusted anchor per policy | `TrustManager`, PKIX |
| **Hostname/endpoint identification** | Certificate carries an identity matching the connected host | `SSLParameters` / TLS client endpoint identity check |

**Succeeding at one of the four steps does not prove the remaining steps pass.** In particular, calling `checkValidity()` alone and accepting an untrusted self-signed certificate is wrong. Likewise, a certificate issued by a valid CA for a **different host** must also be rejected.

Regarding self-signed certificates: they may be used in test environments with an **explicitly configured and verified trust anchor**; that does not mean turning off all checks. In production, use an appropriate CA and monitor issuance and renewal.

## 10. Common errors when calling HTTPS in Java 11

| Symptom | Possible cause | Safe remediation |
| --- | --- | --- |
| `SSLHandshakeException` with `PKIX path building failed` | Cannot build a trusted certificate chain to a trust anchor; missing CA/intermediate or wrong truststore | Inspect server chain, actual JVM/app truststore, internal CA, PKIX policy |
| `SSLHandshakeException` involving `No subject alternative names` or hostname | Certificate does not match called host/IP | Fix hostname, DNS/SAN, and reissue certificate; **do not disable hostname verification** |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Certificate outside validity dates or wrong system clock | Check system time and renew/reissue certificate |
| `handshake_failure` / `protocol_version` | No common TLS version/cipher suite or unmet client auth requirement | Check TLS 1.2/1.3, ciphers, mTLS key/cert, and server policy |
| Works on dev machine, fails on server | Different Java runtime, truststore, CAs, proxy/TLS inspection, DNS, OS | Compare TLS settings, trust material, and live connections across environments |
| Only internal HTTPS fails | Internal CA not trusted or server missing intermediate | Import **verified** internal CA into scoped truststore; fix server chain |
| mTLS reports `bad_certificate` / `certificate_required` | Client lacks matching certificate/private key or server does not trust client's CA | Configure `KeyManagerFactory` with proper client keystore; check server trust |
| Using `SSLParameters.setProtocols(...)` fails to connect | Configured version unsupported/disabled by policy or unsupported by server | Check provider, security properties, and server; do not downgrade to weak versions |
| `client.sslParameters()` differs from recently modified `params` | `sslParameters` copies configuration | Build a new client with the new policy; do not expect copies to auto-update |
| Changed default SSLContext, yet old clients keep old config | HttpClient captures defaults at creation time | Build a new client when TLS configuration must change |
| Confusing `SSLContext` with client certificate | Context holds/provides TLS machinery; certs/keys live in keystore and KeyManager | Understand roles of `KeyManager`, `TrustManager`, and `SSLContext` |

**Never use a "trust-all" TrustManager** with an empty `checkServerTrusted(...)`, never use a `HostnameVerifier` returning `true`, and never disable hostname verification with JDK internal flags to silence errors. Those workarounds turn configuration mistakes into **man-in-the-middle vulnerabilities**, making connections appear to succeed without authenticating the peer.

### Controlled debugging hints

With JDK JSSE, you can enable diagnostics **temporarily**:

```bash
java -Djavax.net.debug=ssl,handshake YourApp
```

This is an example command; class `YourApp` must exist with the proper name. TLS debug logs can contain extensive metadata and sensitive details; never leave them enabled routinely in production or expose logs/credentials publicly.

For truststore/CA issues, inspect: which truststore is actually loaded, the chain sent by the server, certificate hostname/SANs, expiration dates, security policy, and TLS version/cipher suite. Do not blame `PKIX path building failed` on a wrong `Content-Type` or HTTP status: it happens **below the HTTP application layer**.

## 11. Modern considerations when configuring TLS

### 11.1. Use modern TLS; do not weaken policy

TLS 1.2 and TLS 1.3 remain appropriate choices for modern systems. JDKs and security providers remove weak algorithms via `jdk.tls.disabledAlgorithms`; never edit security policy to re-enable RC4, SSLv3, TLS 1.0/1.1, or weak signature algorithms.

In practice, periodic JDK updates change CA lists, algorithm policies, and TLS hardening. At deployment time, verify against the **actual target JDK runtime** and apply updates regularly; never hard-code a cipher list copied from an old example without evaluating it.

### 11.2. Do not force ALPN/HTTP2 via SSLParameters

HTTPS running HTTP/2 typically relies on ALPN. Per the Javadoc, the HTTP client **manages certain SSLParameters internally**, such as the application protocols list; user-set values may be ignored. To prefer HTTP/2:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

**`HTTP_2` is a preference**, not a guarantee. After sending, check `HttpResponse.version()` for the negotiated protocol. Do not confuse `HTTP_2` with `TLSv1.2/TLSv1.3`.

### 11.3. Monitor certificate lifecycle

- Keep the list of trusted CAs minimal following **least privilege**; verify sources and fingerprints before granting trust.
- Schedule certificate renewals before `NotAfter`; note that rotating intermediate/root CAs may require truststore updates.
- Regarding **certificate revocation**, do not claim the JDK always checks OCSP/CRL by default in every configuration: PKIX/JSSE policies must be designed and enabled intentionally if business requirements demand it.
- Avoid hard-coding passwords, private keys, tokens, or keystore contents in repositories; use a secret manager or key-management workflow.
- Never automatically trust an arbitrary certificate as a CA simply because the server presented it.
- Distinguish TLS handshake errors from HTTP 401/403/500 responses; handle logging, metrics, retries, and security per layer.

## 12. Quick review

**Q1.** When should you use `HttpClient.newHttpClient()` instead of configuring an SSLContext?  
**Answer:** For standard HTTPS using JDK-trusted CAs without mTLS or custom TLS policies, the default is usually the right choice.

**Q2.** How does `SSLContext` differ from `SSLParameters`?  
**Answer:** `SSLContext` manages the TLS foundation, key/trust managers, and randomness; `SSLParameters` configures handshake options such as protocols, ciphers, and endpoint identification.

**Q3.** If `CertificateFactory.generateCertificate` succeeds, is the certificate trusted?  
**Answer:** No. Successful parsing does not prove the certificate path chains to a trusted CA, nor does it validate hostname or usage policies.

**Q4.** Does `X509Certificate.checkValidity()` replace `TrustManager`?  
**Answer:** No. It only checks validity dates.

**Q5.** Why can a valid CA still result in a handshake failure?  
**Answer:** The certificate may fail hostname matching, be expired, lack an intermediate, or be rejected by policy.

**Q6.** If a service uses an internal CA, should you create a trust-all manager?  
**Answer:** No. Create a dedicated truststore with the verified CA and apply appropriate PKIX policies.

**Q7.** What does mTLS require in addition to a truststore?  
**Answer:** A client certificate chain and **private key** in a keystore supplied to `SSLContext` via `KeyManagerFactory`, per server requirements.

**Q8.** Does mutating the `SSLParameters` object after `HttpClient.newBuilder().sslParameters(params).build()` alter the client?  
**Answer:** No. The builder copies the parameter contents; the client getter also returns a copy.

**Q9.** Does `SSLParameters.setApplicationProtocols(...)` guarantee HttpClient uses HTTP/2?  
**Answer:** No. HttpClient may manage ALPN internally. `HttpClient.Builder.version(HTTP_2)` is a preference; `HttpResponse.version()` reflects the actual negotiated version.

**Q10.** If an application gets `PKIX path building failed`, should you set `Content-Type` or disable hostname verification?  
**Answer:** No. Inspect the trust chain/truststore, CAs, intermediates, and TLS settings. `Content-Type` has nothing to do with the handshake.

## 13. Key points to remember

- **`SSLContext`**: TLS context and **KeyManager/TrustManager**; use the default unless internal CAs or mTLS are needed.
- **`SSLParameters`**: handshake options like TLS versions, cipher suites, and endpoint identification. `HttpClient.Builder.sslParameters` **copies configuration**, not a live reference.
- **X.509 certificate** carries a public key and identity/signature info; a **truststore** holds trusted certificates, while a **keystore** holds private keys and client identity.
- **Certificate parsing**, **`checkValidity`**, **PKIX certificate chain**, and **hostname verification** are separate steps.
- **TLS 1.2/1.3** are appropriate in modern Java 11+; never use SSLv3, TLS 1.0/1.1, trust-all, or disabled hostname checks.
- **mTLS** requires a client certificate and private key via KeyManager, in addition to trusting the server certificate.
- HTTPS failures at TLS handshake must be resolved by fixing the CA, chain, SAN, validity, or protocol settings—not hidden by disabling checks.
- Java TLS configuration can be unit-tested offline, but **real handshakes and validation are only proven by connecting to an actual HTTPS endpoint**.

**Official documentation still applicable:** [Oracle Java 11 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html); [Oracle Java 11 — SSLContext](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLContext.html); [Oracle Java 11 — SSLParameters](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLParameters.html); [Oracle Java 11 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/11/security/java-secure-socket-extension-jsse-reference-guide.html); [Oracle Java 11 — CertificateFactory](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/cert/CertificateFactory.html); [Oracle Java 11 — X509Certificate](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/cert/X509Certificate.html); [Oracle Java 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html); [OpenJDK JEP 332 — TLS 1.3](https://openjdk.org/jeps/332).
