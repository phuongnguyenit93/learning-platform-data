# PKIX Path Building Failed, Hostname Mismatch, and Expired Certificates


## 1. Context: Why Can't the HTTP Client Connect Over HTTPS?

This lesson belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network conditions.

Suppose Order Service calls `https://inventory.partner.example` using Java 17. Requests suddenly fail:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
```

Another day, the same endpoint reports:

```text
javax.net.ssl.SSLHandshakeException:
  No subject alternative DNS name matching
  inventory.partner.example found.
```

After the partner renews its certificate, some pods work while other pods still report an expired certificate. Increasing connect timeout, read timeout, or enabling retries does not solve the problem because **the TLS handshake has not completed, so the HTTP request has not been sent**.

Three error groups must be distinguished:

- **PKIX path building failed:** the JVM cannot build a certification path from the server's certificate to a trust anchor that the client trusts.
- **Hostname mismatch:** the certificate may be valid with respect to CA and validity dates, but the DNS/IP in the certificate does not match the host the client is connecting to.
- **Certificate expired/not yet valid:** a certificate in the chain is outside its validity period, or the client's clock is skewed.

These are errors at the TLS trust/identity/validity layer. They are not HTTP 4xx/5xx, not JSON mapping errors, and usually have no HTTP status response.

### Learning Objectives

After this lesson, you can:

1. Describe TLS server authentication, certificate chains, truststores, keystores, SAN, SNI, and endpoint identification.
2. Read the root cause behind `SSLHandshakeException` instead of stopping at the outermost exception.
3. Distinguish PKIX errors, hostname mismatch, expired/not-yet-valid, TLS protocol/cipher, and mTLS client certificate issues.
4. Inspect certificate chains using `keytool`, `openssl s_client`, `openssl x509`, and JSSE debug.
5. Verify the truststore actually used by the JVM/process, including containers, JDK patches, and TLS inspection proxies.
6. Configure trust anchors properly for JDK `HttpClient`, Spring `RestClient`, Apache HttpClient 5, and Spring `WebClient`/Reactor Netty.
7. Replace certificates/truststores safely, managing rotation, restarts/reloads, and existing connections.
8. Test missing intermediates, untrusted CAs, wrong SANs, expired certificates, and hostname verification.
9. Build an incident response runbook with evidence, rollback, and risk controls.

**Scope:** Java 17+, Spring Framework 6.x/Spring Boot 3.x, JDK HttpClient, Apache HttpClient 5, and Reactor Netty. TLS configuration APIs in Apache/Reactor Netty change across minor versions; pin dependencies/BOM and match your exact project version. Certificates, tokens, and private keys in this article are synthetic test data only.

## 2. What Does TLS Verify When an HTTP Client Connects?

For HTTPS, before exchanging HTTP requests, the client and server perform a TLS handshake. The client typically must verify:

1. The server possesses the private key corresponding to the public key in the leaf certificate.
2. The certificate chain leads to a trust anchor trusted by the client.
3. Certificates in the chain are within their validity periods and satisfy validation constraints.
4. The certificate is permitted for server authentication (appropriate EKU/KU).
5. The host identity the client intends to connect to matches a SAN in the certificate.
6. The TLS version, cipher suites, and algorithms meet security policy.

Only after a successful handshake can the HTTP client send encrypted requests over that connection.

```mermaid
sequenceDiagram
    participant C as Java HTTP Client
    participant S as Partner HTTPS Server
    C->>S: TCP connect
    C->>S: ClientHello (SNI, ALPN)
    S-->>C: ServerHello + Certificate chain
    C->>C: Validate dates, chain, trust anchor
    C->>C: Verify DNS/IP against SAN
    C->>S: Finished
    S-->>C: Finished
    Note over C,S: TLS established
    C->>S: HTTP request (method/path/headers/body)
    S-->>C: HTTP response
```

If chain or hostname checks fail, the handshake stops before HTTP. Therefore:

- There is no `HTTP 401` just because a certificate expired.
- There is no `HTTP 503` just because a root CA is missing from the truststore.
- There is no JSON body from the Partner to parse.
- Retrying the same request normally repeats the error until trust/identity/validity is fixed.

A proxy may itself return HTTP 502/503 to the caller when it fails to establish TLS with upstream. In that case, distinguish the **proxy's HTTP response** from the TLS handshake failure between the proxy and the Partner. Per-hop logs are needed to determine where the error occurred.

### 2.1. What Is in a Certificate Chain?

A common chain:

```text
Leaf certificate
  Subject: inventory.partner.example
  Issuer: Partner Intermediate CA 02
        |
        v
Intermediate certificate
  Subject: Partner Intermediate CA 02
  Issuer: Partner Root CA
        |
        v
Root CA certificate (trust anchor)
  Subject: Partner Root CA
  Self-signed / trusted by configured truststore
```

The server typically sends the leaf and required intermediates. The root certificate usually does not need to be sent because the client already has the trust anchor in its truststore. If the server omits an intermediate, the client may fail to build the chain even when the root CA is present in the truststore.

### 2.2. Truststore vs Keystore

| Component | What does it hold? | What is it used for? |
|---|---|---|
| **Truststore** | Trusted CA certificates / trust anchors | Client verifies the server's certificate |
| **Keystore** | Private key and certificate chain of local identity | Client presents its own certificate when the server requires mTLS |
| **Leaf certificate** | Endpoint certificate | Binds DNS/IP identity to public key |
| **Intermediate CA** | CA signing the leaf or next CA | Links the chain up to the trust anchor |
| **Root CA** | Root trust anchor | Trust root configured in the truststore |

**Do not import the Partner's private key into the truststore.** A client verifying a server typically needs only the CA certificate, never the server's private key. If the Partner requires mutual TLS (mTLS), the client needs a keystore holding its own client identity and private key issued to the client.

### 2.3. Three Independent Checks

```text
Trust path:   Certificate chain -> trusted CA?
Validity:     Every relevant certificate currently valid?
Identity:     Certificate SAN matches requested host?
```

A certificate can pass two checks and fail the third:

- Trusted CA, certificate within dates, but SAN lacks `inventory.partner.example` → hostname mismatch.
- Valid SAN and valid dates, but private CA is missing from truststore → PKIX failure.
- Trusted CA and valid SAN, but leaf is expired → certificate expired.

**Fixing the error at the right layer** avoids over-broadening trust or disabling hostname verification.

## 3. Reading the Exception Properly: The Outermost Layer Is Not the Root Cause

TLS errors in Java are often wrapped across multiple layers:

```text
ResourceAccessException
  -> SSLHandshakeException
       -> ValidatorException
            -> SunCertPathBuilderException
                 -> unable to find valid certification path
```

Or:

```text
SSLHandshakeException
  -> CertificateException
       -> No subject alternative DNS name matching ...
```

Or:

```text
SSLHandshakeException
  -> CertificateExpiredException
       -> NotAfter: ...
```

With Spring `RestClient`, transport exceptions can be wrapped in `ResourceAccessException`. With WebClient, errors typically flow through Reactor Netty/Reactive exceptions. Do not jump to conclusions from the outermost class alone.

### 3.1. Common Clues

| Clue in cause chain | Investigation direction |
|---|---|
| `PKIX path building failed` | Trust anchors, server-sent chain, intermediates, loaded truststore |
| `SunCertPathBuilderException` | JVM could not find a valid certification path |
| `unable to find valid certification path` | CA/chain untrusted or incomplete chain |
| `No subject alternative DNS name matching` | DNS hostname does not match SAN |
| `No subject alternative names present` | Certificate has no matching SAN |
| `CertificateExpiredException` | Leaf/intermediate/CA certificate expired |
| `CertificateNotYetValidException` | Before NotBefore or client clock skewed |
| `bad_certificate` / `certificate_required` | May involve client certificate in mTLS; check server-side logs |
| `protocol_version` | Disjoint TLS versions or server/client policy |
| `handshake_failure` | General failure: ciphers, auth, protocol, mTLS, or other config |
| `Received fatal alert: certificate_unknown` | Peer rejected certificate; verify which side the peer is authenticating |

`SSLHandshakeException` only tells you the handshake failed. The exact cause usually lies deeper in the cause chain or TLS debug logs. **Do not log raw exception messages containing URLs, sensitive certificate metadata, or request data to centralized logs without redaction policies.**

### 3.2. Whose Fault Is PKIX Path Building Failed?

When a Java HTTP client connects to an HTTPS server, the JVM is usually verifying the **certificate sent by the server**. A client-side PKIX failure can stem from:

- Partner's CA is missing from the active truststore.
- Server omits an intermediate certificate.
- Truststore path is wrong, password is wrong, or file is not mounted in the container.
- JVM uses a different default truststore than expected.
- A TLS inspection proxy replaces the certificate with an internal CA not yet trusted.
- Certificate chain has an expired issuer, disallowed algorithm/policy, or incompatible chain selection.

In mTLS, both sides verify certificates:

- Java client verifies the server certificate.
- Partner server verifies the client certificate.

If the server rejects the client certificate as untrusted, that is **server-side validation** of client identity; Java client logs may show only a generic TLS alert. Correlate logs on both sides and check mTLS configuration.

## 4. PKIX Path Building Failed: Diagnosing by Trust Chain

### 4.1. Cause Checklist

| Cause | Symptom | Evidence to collect |
|---|---|---|
| Untrusted private CA | Works on another machine, Java pod fails | CA chain and actual truststore of the process |
| Server missing intermediate | Some clients build chain via cache/AIA, Java fails | Certificate chain sent by server over TLS |
| Wrong truststore path | Config works only on dev machine | Process args/env, mounted file, checksum/alias |
| Wrong truststore format/password | Load error or fallback config | Startup logs and KeyStore load result |
| TLS inspection proxy | Cert issuer differs from Partner public CA | Proxy route, issuer/subject, and egress policy |
| Expired CA/certificate | PKIX cause includes validity failure | NotBefore/NotAfter across the whole chain |
| Different JDK truststore | Local JDK passes, container JRE fails | java.home, runtime build, javax.net.ssl.trustStore |
| Algorithm disabled | Old chain uses weak signature/key | JDK security policy and certificate algorithms |
| Different cross-signed chain | Runtime selects a different chain | Server-sent chain and path building debug |

### 4.2. Do Not Rush to Import the Leaf Certificate

If the Partner uses a public CA, the JDK truststore usually already contains the right trust anchors. When a PKIX failure appears, first check:

1. Did the endpoint change its certificate/CA?
2. Is the connection going through a different proxy or load balancer?
3. Is the server sending the complete intermediate chain?
4. Is the JVM process using the default truststore or a custom truststore?
5. Does the container have a different runtime/JDK patch level than your dev machine?

Only add an **exact CA verified through a trusted channel** when the architecture genuinely uses a private CA or organization-managed trust anchor. Never import an unfamiliar certificate just because it makes a test stop failing.

### 4.3. The Server Must Send Required Intermediates

Suppose the server chain is:

```text
Leaf: inventory.partner.example
Issuer: Partner Intermediate CA 02

Intermediate: Partner Intermediate CA 02
Issuer: Partner Root CA
```

If the server sends only the leaf, clients must locate the intermediate elsewhere or fail to build the chain. Do not rely on browser/AIA fetching to compensate for a misconfigured server; behavior differs across clients and environments.

**Preferred remediation:** ask the endpoint/load balancer owner to configure the proper certificate bundle (leaf + ordered intermediate chain). Client truststores typically keep root CAs as trust anchors; do not turn every intermediate into a trust anchor without security review.

## 5. Hostname Mismatch: Trusting the CA Does Not Mean Trusting the Right Server

TLS must verify the certificate represents the exact hostname the client requested.

For example, the client calls:

```text
https://inventory.partner.example/v1/items
```

But the certificate SAN only lists:

```text
DNS: api.partner.example
DNS: staging.partner.example
```

Even if signed by a trusted CA and not expired, it **does not represent inventory.partner.example**. Hostname verification must fail.

### 5.1. Subject Alternative Name Is Where Identity Is Checked

Modern certificates use the `subjectAltName (SAN)` extension for DNS names and IP addresses:

```text
X509v3 Subject Alternative Name:
    DNS:inventory.partner.example
    DNS:inventory-backup.partner.example
    IP Address:192.0.2.20
```

- Calling by DNS hostname requires a matching DNS SAN.
- Calling by IP literal requires a matching IP SAN.
- The `Host` HTTP header does not replace TLS hostname verification.
- `CN` in Subject should not be relied on to patch a certificate missing SAN; modern endpoint certificates need accurate SANs.
- Wildcards match only per hostname verification rules; `*.partner.example` does not automatically match `a.b.partner.example` or the bare apex `partner.example`.

### 5.2. SNI and Hostname Verification Are Related but Distinct

`SNI` (Server Name Indication) lets the client send the hostname in the TLS ClientHello so the server picks the right certificate/virtual host. Hostname verification checks whether the certificate the server returned represents the hostname requested by the client.

```text
URI host:          inventory.partner.example
TLS SNI:           inventory.partner.example
Certificate SAN:   DNS:inventory.partner.example
HTTP Host header:  inventory.partner.example
```

If the URI uses an IP while the HTTP Host header holds a DNS name, TLS may still send/verify against the IP depending on the client; setting the `Host` header does not make an IP valid for a DNS certificate. Use the DNS URI matching the certificate and DNS routing per contract.

### 5.3. Real-World Causes

- Wrong-environment base URL: production client calling staging host.
- Load balancer returns default certificate due to missing/wrong SNI.
- DNS points to a new endpoint missing the corresponding certificate.
- Client calls an IP literal while the certificate has only DNS SANs.
- Redirect to another hostname while the client keeps old trust/identity configuration.
- Private endpoint uses a new DNS alias missing from certificate SANs.
- Certificate issued for a different wildcard scope.

### 5.4. How to Fix

- Fix base URL/endpoint discovery to the hostname covered by the certificate.
- Reissue the certificate with accurate DNS/IP SANs for every real hostname.
- Configure SNI/virtual hosting properly on the load balancer if SNI is used.
- Validate redirect targets and host allowlists.
- Check DNS records and mappings between hostnames and certificates.
- Keep endpoint identification/hostname verification enabled.

**Never fix by disabling hostname verification or writing a HostnameVerifier that always returns true.** Doing so lets any server with a trusted certificate impersonate the Partner, breaking server identity authentication.

## 6. Certificate Expired and Not Yet Valid

An X.509 certificate has a validity window:

```text
Not Before: Dec 10 00:00:00 2026 GMT
Not After : Dec 11 23:59:59 2026 GMT
```

If the current time falls outside this range, the certificate is invalid by policy. You must check **every relevant certificate in the chain**, not just the leaf:

- Leaf server certificate.
- Intermediate CA certificates.
- Trust anchor/root certificate if policy and implementation evaluate validity.
- Client certificate in mTLS, if used.

### 6.1. Causes

- Partner forgot to renew the leaf certificate before NotAfter.
- New certificate was issued, yet load balancer/pod still serves the old certificate.
- One node in a cluster did not reload the certificate.
- Intermediate CA expired even though the leaf is still valid.
- Container host clock is wrong or NTP drifted.
- Truststore still holds only the old CA/certificate after rotation.
- mTLS client certificate expired and server rejected it.
- Old cert chain uses a CA/algorithm deprecated by JDK security policy.

### 6.2. Clock Skew

`CertificateNotYetValidException` often appears if certificate `NotBefore` is in the future relative to the client clock. Check host/container UTC time and NTP sync:

```bash
date -u
timedatectl status
```

These commands are for Linux; Windows has its own system time tools. In containers, clocks typically inherit from the host kernel, so inspect node and container runtime per platform.

Do not arbitrarily shift the application clock to “make a certificate appear valid.” Sync time properly with NTP and confirm UTC timestamps.

### 6.3. Rotation Must Have Overlap

A safe plan for private CA/certificate rotation:

1. Publish the new CA and verify its fingerprint through a trusted channel.
2. Add the new CA to client truststores before the server switches certificates, if required by the trust model.
3. Deploy the updated truststore to all instances and verify checksum/version.
4. Switch the server certificate to the new chain.
5. Verify all nodes/regions serve the new certificate.
6. Monitor handshake successes and errors per peer/instance.
7. After the defined overlap window, remove the old CA per plan.
8. Verify mTLS client certificates separately if applicable.
# PKIX Path Building Failed, Hostname Mismatch, and Expired Certificates

## 7. Collecting Evidence: Inspect the Chain and Endpoint Actually Served

Do not start by editing truststores. First determine **which certificate the server sends along the exact client route**.

### 7.1. Using keytool to Inspect an Endpoint Certificate

```bash
keytool -printcert -sslserver inventory.partner.example:443 -v
```

This command helps inspect the presented server certificate and attributes like Subject, Issuer, validity, and extensions. Results reflect a direct connection from the machine running the command; if the application traverses a proxy, service mesh, or egress gateway, inspect along the same network path.

Inspect an existing truststore:

```bash
keytool -list -v -keystore partner-trust.p12 -storetype PKCS12
```

Never put real passwords directly on command lines, shell history, or tickets. Let the tool prompt interactively or read from secret management per policy. Verify alias, Subject/Issuer, SHA-256 fingerprint, and validity; **truststore filename does not prove it holds the right CA**.

### 7.2. Using OpenSSL to Check SNI and Chain

Where OpenSSL is available:

```bash
openssl s_client \
  -connect inventory.partner.example:443 \
  -servername inventory.partner.example \
  -showcerts \
  -verify_return_error \
  -verify_hostname inventory.partner.example
```

Important flags:

- `-connect`: TCP host and port.
- `-servername`: sends SNI so the server chooses the right virtual host/certificate.
- `-showcerts`: prints the certificate list sent by the server.
- `-verify_return_error`: ensures verification errors are not ignored.
- `-verify_hostname`: verifies DNS hostname against the specified name.

OpenSSL has a different default trust store than the JVM. A passing OpenSSL check **does not prove** the Java truststore is right; it only provides chain/endpoint evidence under OpenSSL's trust configuration.

### 7.3. Inspecting Extracted Certificates

If you saved the leaf certificate to `leaf.pem`:

```bash
openssl x509 -in leaf.pem -noout \
  -subject -issuer -dates \
  -ext subjectAltName \
  -fingerprint -sha256
```

Verify a chain manually when you have root and intermediates:

```bash
openssl verify \
  -CAfile partner-root.pem \
  -untrusted partner-intermediates.pem \
  leaf.pem
```

Make sure the certificate came from the actual failing endpoint/route. Never pull a certificate from an unverified email or random URL and immediately import it into a truststore.

### 7.4. Comparing Multiple Nodes/Pods

When errors hit only a subset of instances, collect from each replica:

- DNS resolution and connected endpoint IP.
- Route through proxy/service mesh/egress gateway.
- Certificate fingerprint, Subject, Issuer, SAN, NotBefore/NotAfter.
- JDK vendor/version/build and `java.home`.
- Truststore path/type/version/checksum and loaded aliases.
- Pod start time, image digest, and mounted secret/config version.
- TLS handshake results to each backend if safely inspectable.

If a load balancer fronts multiple nodes with different certificates, a request may randomly succeed or fail depending on backend. **One passing `openssl s_client` does not prove every backend serves the same certificate.**

## 8. Determining Which Truststore the JVM Actually Uses

The JVM may use the runtime default truststore or a process-configured truststore via system properties:

```text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStoreProvider
javax.net.ssl.trustStorePassword
```

If unset, JSSE typically looks up the default truststore per runtime rules, such as `jssecacerts` or `cacerts` in the JDK security directory. Do not assume every image/container has the same file or CA set.

### 8.1. Safe Runtime Property Observation

In startup diagnostics, you can log:

```java
String javaHome = System.getProperty("java.home");
String trustStorePath =
        System.getProperty("javax.net.ssl.trustStore");
String trustStoreType =
        System.getProperty("javax.net.ssl.trustStoreType");

logger.info(
        "tls_runtime java_home={} truststore_configured={} "
      + "truststore_type={}",
        safeRuntimePath(javaHome),
        trustStorePath != null && !trustStorePath.isBlank(),
        trustStoreType);
```

`safeRuntimePath` is an application helper if policy requires masking paths. **Never log `javax.net.ssl.trustStorePassword`**, secret contents, or private keys. You may log a precomputed truststore version/checksum, never passwords or file bytes.

### 8.2. Global Truststore vs Per-Partner Truststore

Using the system property `javax.net.ssl.trustStore` alters process-wide trust behavior and can affect other HTTPS clients. That may fit when the whole app shares one corporate trust policy, but it is risky if one integration needs a dedicated private CA.

When multiple Partners have different trust requirements, prefer:

- Creating a dedicated `SSLContext` per client.
- Attaching that context to the corresponding JDK HttpClient/Apache/Netty connector.
- Restricting the client with host/route allowlists.
- Never sharing contexts wider than the trust model allows.
- Documenting ownership and lifecycle for certificate/truststore rotation.

### 8.3. Truststore Passwords and Secret Lifecycle

Truststores hold public CA certificates, so the password mainly protects store integrity/format and file access policy; it is not the server's private key password. Still, protect secrets per internal standards:

- Never hardcode in source/config repos.
- Never pass via command line or uncontrolled environment dumps.
- Mount from a secret manager with least-privilege read permissions.
- Never log passwords or file contents.
- Fail fast on load failure if a custom truststore is required; avoid silent fallback to a broader truststore.

## 9. JDK HttpClient: Configuring Dedicated Trust Anchors with SSLContext

The example below loads a PKCS12 truststore containing only approved CA certificates. The password comes from a secret provider; code contains no password literals.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.net.http.HttpClient;
import java.time.Duration;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

char[] password = secretProvider.readTrustStorePassword();

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/partner-trust.p12"))) {
    trustStore.load(in, password);
}

TrustManagerFactory trustManagers =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext partnerSslContext = SSLContext.getInstance("TLS");
partnerSslContext.init(
        null,
        trustManagers.getTrustManagers(),
        new SecureRandom());

HttpClient partnerClient = HttpClient.newBuilder()
        .sslContext(partnerSslContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`secretProvider` is an application abstraction, not a JDK API. Clear/zero the password array after loading if lifecycle and library permit; do not turn it into a long-lived immutable String. Never share truststores/passwords with logging contexts.

### 9.1. Hostname Verification Must Remain Enabled

The custom `SSLContext` above changes trust managers. It **does not require** disabling endpoint identity verification. JDK HttpClient performs HTTPS hostname verification by default. If the application customizes `SSLParameters`, never clear the endpoint identification algorithm or replace it with an always-true verifier.

Never use workarounds like:

```java
// FORBIDDEN: unsafe configuration illustration, do not put in applications.
trustAllManager();
disableHostnameVerification();
```

If the chain is trusted but the hostname is wrong, fix URL/SAN/SNI per contract; adding CAs does not solve identity mismatch.

### 9.2. When to Use the Default Truststore

If the Partner uses a common public CA, prefer the default truststore of an up-to-date patched JDK. Do not build a custom truststore containing only one CA and accidentally drop all public CA roots needed for other endpoints. If using a custom store, decide explicitly:

- Does the truststore **replace** default trust anchors or **combine** with them?
- Does this integration also need to trust other public endpoints?
- Is there a policy to update root CAs along the JDK lifecycle?
- Can truststore versions be rolled back quickly?

Combining default roots and private roots must be implemented explicitly in trust manager design; never assume any custom store auto-merges with `cacerts`.

## 10. Spring RestClient: Truststore Passes Through the Request Factory

`RestClient` is a facade. TLS configuration depends on the `ClientHttpRequestFactory` used. If the factory wraps JDK HttpClient, you can reuse the `SSLContext` from section 9:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkHttpClient = HttpClient.newBuilder()
        .sslContext(partnerSslContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkHttpClient);
requestFactory.setReadTimeout(Duration.ofSeconds(5));

RestClient partnerRestClient = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(requestFactory)
        .build();
```

Key points:

- `partnerSslContext` is the context loaded with trust anchors.
- `baseUrl` must use a DNS hostname present in SAN.
- Do not add a custom hostname verifier that always returns true.
- `setReadTimeout` does not fix PKIX/hostname errors; it governs response timeout on the request factory.
- Builders should be constructed/reused per application lifecycle, not created per request.
- When using Spring Boot's auto-configured `RestClient.Builder`, verify a custom request factory preserves required interceptors/observations.

If RestClient uses Apache HttpClient 5, TLS configuration must go into the corresponding Apache connection manager/SSL strategy, not `JdkClientHttpRequestFactory`.

## 11. Apache HttpClient 5: Configuring SSLContext in the TLS Strategy

With Apache HttpClient 5 classic, you can create an `SSLContext` from a truststore and attach it to the connection manager's TLS strategy. Example matching modern HC5 APIs; check minor version and project BOM before compiling:

```java
import javax.net.ssl.SSLContext;
import java.security.KeyStore;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.core5.ssl.SSLContexts;

SSLContext apacheSslContext = SSLContexts.custom()
        .loadTrustMaterial(partnerTrustStore, null)
        .build();

var tlsStrategy = ClientTlsStrategyBuilder.create()
        .setSslContext(apacheSslContext)
        .buildClassic();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setTlsSocketStrategy(tlsStrategy)
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(32)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();
```

`partnerTrustStore` is a `KeyStore` loaded from a trusted source. TLS strategy/connection manager methods vary across Apache HttpClient 5 minor versions; if your project uses a different API, configure the equivalent TLS strategy and **never** skip certificate/hostname verification just to make an example compile.

Attaching Apache client to Spring:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(factory)
        .build();
```

### 11.1. Pools and Certificate Rotation

Connection pools can hold TLS connections that already shook hands with the old certificate. After swapping a truststore or server certificate:

- The client may keep reusing open connections; they do not automatically re-handshake immediately.
- Connection idle/TTL eviction affects when the client observes the new certificate.
- Already-constructed `SSLContext`/`TrustManagerFactory` objects normally do not auto-reload truststore files when modified on disk.
- Building a new context may require constructing a new client/connection manager and shifting traffic smoothly.
- Close the old pool only after in-flight requests complete or handle cancellation/timeouts safely.

Do not overwrite a truststore file on disk and assume every JVM object automatically reloaded.

## 12. Spring WebClient and Reactor Netty: Trust Manager on the Connector

`WebClient` does not define its own TLS engine; when backed by Reactor Netty, configuration goes through Netty `SslContext` and Reactor Netty `HttpClient`.

Example reusing the loaded trust manager factory:

```java
import javax.net.ssl.TrustManagerFactory;

import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import reactor.netty.http.client.HttpClient;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

SslContext nettySslContext = SslContextBuilder.forClient()
        .trustManager(trustManagers)
        .build();

HttpClient reactorHttpClient = HttpClient.create()
        .secure(ssl -> ssl.sslContext(nettySslContext));

WebClient partnerWebClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(reactorHttpClient))
        .build();
```

Here `trustManagers` is the `TrustManagerFactory` initialized from the truststore. Check Netty/Reactor Netty APIs per version; `SslContextBuilder` provides overloads accepting `TrustManagerFactory` in common Netty versions. Reactor Netty HTTPS clients keep hostname verification enabled by default; never override the TLS handler to disable endpoint verification.

### 12.1. Distinguishing TLS Errors from Reactive Pipeline Errors

A TLS handshake failure can emit as `WebClientRequestException` or a transport error wrapped in the reactive chain. It happens before any `ClientResponse`. Therefore:

- `ExchangeFilterFunction` cannot inspect HTTP status/body when handshake fails.
- `onStatus` does not handle PKIX/hostname failures because `onStatus` only processes HTTP response statuses.
- Retry filters should not repeatedly retry an unchanging certificate error.
- Log sanitized exception category/cause type; never log raw request URIs or secrets.
- Error mapping should distinguish `tls_trust_failure`, `tls_identity_failure`, and HTTP 4xx/5xx.

If a custom connector has a different TLS config than the default WebClient builder, tests must exercise that exact connector. A test using default `WebClient.create()` can pass while production uses a misconfigured custom truststore.

## 13. mTLS: Server Certificate and Client Certificate Are Two Different Identities

Some Partners require **mutual TLS**: in addition to the client verifying the server, the client must present a client certificate for the server to verify.

```mermaid
sequenceDiagram
    participant C as Java Client
    participant S as Partner Server
    C->>S: ClientHello
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server chain and SAN
    C->>S: Client certificate + proof of private key
    S->>S: Verify client certificate and authorization
    S-->>C: Handshake Finished
    Note over C,S: Both identities accepted
    C->>S: HTTP request
```

The client truststore verifies the server; the client keystore contains the private key/certificate presenting the client's identity. The Partner server has its own truststore to verify client certificates. Both sides may use different CAs.

### 13.1. Distinguishing Clues

- Client does not trust server CA: Java client typically sees a PKIX path building error verifying the server.
- Server does not trust client certificate: server may send alerts such as `bad_certificate`/`certificate_unknown` or close the handshake; client sees a generic handshake failure.
- Client lacks a suitable certificate when requested by server: may see `certificate_required`/handshake failure.
- Client certificate expired: server rejects client identity.
- Client certificate lacks matching private key: client cannot prove key possession.

Do not import a client certificate into the client truststore expecting it to be sent to the server. Client identity requires a private key in a keystore and an appropriate key manager.

### 13.2. Configuring Keystore for mTLS

JDK `SSLContext` can be initialized with both `KeyManagerFactory` and `TrustManagerFactory`:

```java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/partner-client-identity.p12"))) {
    clientKeyStore.load(in, clientStorePassword);
}

KeyManagerFactory keyManagers =
        KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeyStore, clientKeyPassword);

SSLContext mtlsContext = SSLContext.getInstance("TLS");
mtlsContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

`clientStorePassword` and `clientKeyPassword` come from a secret manager. Never share literal passwords or private keys across environments. If one SSLContext holds multiple client identities, use an appropriate alias selection policy; preferably separate contexts/clients per Partner identity when trust boundaries differ.

## 14. TLS Inspection Proxies, DNS, and SNI: Checking the Exact Path

Some enterprise networks perform TLS inspection. In that setup, the client does not directly see the Partner's public-CA certificate, instead seeing a certificate re-issued by the proxy and signed by a corporate CA.

If the corporate CA is missing from the JVM truststore, Java reports PKIX path building failed. That does not mean you should import any random CA found on the network. You must:

1. Confirm egress route/proxy with the network team.
2. Obtain the corporate root CA from a managed distribution channel and verify its fingerprint.
3. Confirm policy allows inspecting traffic for this application.
4. Update trust anchors at the proper scope if approved.
5. If Partner traffic must not be inspected, configure bypass/allowlist per security policy.
6. Verify the proxy does not alter hostname/SAN or break mTLS.

### 14.1. DNS Can Direct Requests to Multiple Certificate Endpoints

A load balancer can back multiple IPs. If one backend serves the new certificate and another serves an old certificate, errors occur probabilistically:

```text
inventory.partner.example
  -> 203.0.113.10 (certificate current)
  -> 203.0.113.11 (certificate expired)
  -> 203.0.113.12 (SAN missing alias)
```

These IP examples belong to documentation ranges. During investigation:

- Resolve DNS from the failing pod.
- Identify egress proxy/load balancer and actual endpoints.
- Check the certificate on each node/IP with the right SNI hostname.
- Compare certificate fingerprints across nodes/regions.
- Never bypass DNS/hostname verification just to pin traffic to one IP.

### 14.2. Redirect to Another Hostname

An endpoint may return 301/302/307/308 to another host. The redirect target needs a valid certificate for the new hostname. Check:

- Is the redirect part of the contract/allowlist?
- Does the client auto-follow redirects?
- Does the new host have the right SAN and valid trust chain?
- Is `Authorization` forwarded across cross-host redirects?
- Do method/body change per status/client semantics?

Disabling redirects during triage helps expose the first failure; production redirect policies must be designed explicitly.

## 15. Diagnostic Runbook: From Symptom to Evidence

### 15.1. Step 1 — Identify the Error at the Right Hop

Collect:

- Service/pod/container and JDK vendor/version/build.
- Integration alias, scheme/hostname/port (do not log query/tokens).
- UTC timestamp and safe request/trace correlation.
- HTTP client implementation/request factory/connector.
- Is there a proxy, service mesh, TLS termination, or DNS load balancer?
- Exception class and cause types, without raw secret-bearing messages.

Determine whether the client received an HTTP status. If TLS handshake failed before HTTP, status must be **no response**, never a fabricated 500.

### 15.2. Step 2 — Inspect the Cause Chain

Classify:

- PKIX/path builder → trust chain.
- SAN/hostname → endpoint identity.
- Expired/not-yet-valid → validity and clock.
- Protocol/cipher → TLS negotiation/policy.
- mTLS alert → client identity/peer validation.
- Generic handshake failure → requires handshake debugging and logs on both sides.

Do not retry or increase timeouts before knowing the error group.

### 15.3. Step 3 — Confirm Endpoint and Chain

From the pod's own network path:

- Check DNS/endpoint IPs.
- Run `keytool`/`openssl` with the right SNI.
- Capture server-sent chain, SAN, issuer, fingerprint, and validity.
- Check every backend/region if multiple IPs exist.
- Compare results between failing and healthy pods.

### 15.4. Step 4 — Verify JVM Trust Configuration

- `java.home`, JDK vendor/build.
- Whether `javax.net.ssl.trustStore` is set.
- File exists, format is valid, mounted read-only, readable permissions.
- Truststore aliases/fingerprints contain the required CA.
- No accidental empty truststore or custom store with one CA when calling public endpoints too.
- Never log passwords, private keys, or full store contents.

### 15.5. Step 5 — Check SAN, Validity, Clock, and mTLS

- URI DNS hostname matches SAN.
- IP literal requires IP SAN.
- Leaf and intermediate certificates are unexpired.
- Node/container clock is accurate.
- If mTLS: client certificate, chain, EKU, private key, alias, and validity.
- Verify Partner deployed the new certificate across **all** backends.

### 15.6. Step 6 — Fix in the Right Place and Verify

- Server missing intermediate → fix certificate bundle on server/load balancer.
- Internal CA untrusted → add verified CA to the right truststore/client scope.
- Hostname mismatch → fix DNS/base URL or issue certificate with accurate SAN.
- Expired cert → renew/roll out server certificate; if client cert expired, rotate client identity.
- Clock skew → restore NTP/host time.
- Proxy inspection → fix route/trust policy with network/security owners.

After fixing, test from the exact pod image/config, observe successful handshakes and valid HTTP requests, and monitor error rates per replica.

## 16. JSSE Debug and Safe Logging

When exception causes are insufficient, enable JSSE debug **temporarily in staging or one canary replica**:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Debug output can be huge, impact performance, and expose handshake/certificate metadata. You must:

- Enable briefly with a clear owner.
- Limit log volume/retention and read access.
- Never turn full debug on across all production pods without assessment.
- Disable it once sufficient evidence is gathered.
- Never log keystore passwords/private keys or request bodies.
- Redact host/customer context per policy if logs go to centralized platforms.

### 16.1. Structured Error Categories

A useful taxonomy:

| Category | Meaning | HTTP status present? |
|---|---|---|
| `tls_trust_failure` | Invalid PKIX/trust path | No |
| `tls_identity_failure` | SAN/hostname verification failed | No |
| `tls_certificate_expired` | Certificate expired | No |
| `tls_certificate_not_yet_valid` | NotBefore in the future | No |
| `tls_protocol_failure` | Version/cipher/handshake negotiation | No |
| `mtls_client_identity_failure` | Client certificate/key rejected | Usually no |
| `dns_failure` | DNS resolution failed before connect | No |
| `connect_timeout` | TCP connect did not complete | No |
| `http_4xx` / `http_5xx` | HTTP response received | Yes |
| `unknown_tls_failure` | Insufficient evidence to classify | No |

Do not classify every `SSLHandshakeException` as PKIX. Use sanitized cause types/messages to distinguish them, or record `unknown_tls_failure` when evidence is lacking.

### 16.2. Metrics and Alerts

Track:

- TLS handshake failures by peer service, client implementation, pod/image/JDK version.
- PKIX, hostname mismatch, expired/not-yet-valid categories.
- Certificate expiry horizon (e.g., 30/14/7 days remaining) from authoritative inventory/monitoring.
- Deployed truststore version/checksum.
- TLS handshake duration and success ratio.
- New connections vs reused connections.
- mTLS client certificate expiry/rotation.
- Error split by region, node, proxy route, and Partner endpoint.

Metric labels must never contain raw URLs, tokens, full PEM certificates, customer IDs, or exception messages. Host/service labels should use controlled aliases.

## 17. Remediation: Safe Fixes and Things Strictly to Avoid

### 17.1. PKIX Path Building Failed

**Permitted after verification:**

- Install the complete intermediate chain on the server.
- Add the verified private root CA to the integration's truststore.
- Deploy a versioned truststore and verify all instances.
- Update the JDK CA bundle if runtime is outdated per change process.
- Fix proxy/egress trust policy.
- Recreate SSLContext/clients when needed to apply a new truststore.

**Do not:**

- Import a random certificate from another endpoint or unverified email.
- Trust all certificates with a custom `X509TrustManager`.
- Disable validation to “keep things running temporarily.”
- Use a truststore stuffed with unknown certificates.
- Restart only one pod while other replicas keep bad config.

### 17.2. Hostname Mismatch

**Permitted:**

- Use the exact DNS hostname covered by SAN.
- Reissue the certificate with accurate SANs.
- Fix SNI/virtual hosting/load balancer config.
- Fix endpoint discovery/DNS aliases per contract.

**Do not:**

- Disable hostname verification.
- Use `NoopHostnameVerifier`.
- Override the endpoint identification algorithm to null.
- Call by IP and spoof the HTTP Host header to mask mismatch.
- Allow redirects to arbitrary hostnames carrying `Authorization`.

### 17.3. Certificate Expired/Not Yet Valid

**Permitted:**

- Renew and roll out the new certificate across all backends.
- Update trust chains/CAs per rotation plan.
- Fix NTP/clock skew.
- Rotate the dedicated mTLS client certificate.
- Set expiry alerts well ahead of expiration dates.

**Do not:**

- Increase timeouts or retries.
- Turn back the application clock so old certificates look valid.
- Skip validity checks.
- Replace files on disk without confirming processes reloaded.
- Remove the old CA before every server/client completes rotation.

### 17.4. Retries Cannot Fix Certificates

TLS handshake failures are usually persistent configuration errors. Retries typically only:

- Increase DNS/TCP/TLS load and log volume.
- Exhaust connection attempts/worker slots.
- Create noise obscuring investigation.
- Mask true failure rates if metrics count only final operation outcomes.

Transient network errors may be retried per separate policy, but PKIX, hostname mismatch, and expired certificates must be handled as **configuration/security incidents**. If a load balancer has inconsistent backend certificates, retries succeeding occasionally indicate an out-of-sync deployment, not remediation.

## 18. Testing TLS Failures Locally

A test suite needs its own test CA, synthetic certificates, and a local HTTPS server. Never use real Partner private keys/certificates in tests.

### 18.1. Test Scenarios

| Scenario | How to construct | Expected behavior |
|---|---|---|
| Trusted CA + valid SAN + unexpired | Test server certificate signed by trusted CA | TLS handshake succeeds |
| Unknown CA | Test CA absent from truststore | PKIX/trust failure, no HTTP status |
| Missing intermediate | Server sends leaf only when chain needs intermediate | Path validation fails if unable to build |
| Hostname mismatch | Certificate SAN has only `wrong.test` | Hostname verification failure |
| Expired leaf | Test certificate with NotAfter in the past | Certificate validity failure |
| Not-yet-valid | NotBefore in future, matching test clock | Validity failure |
| Wrong SNI | Server selects default virtual host certificate | Identity mismatch if SAN does not match |
| Trusted corporate proxy CA | Test proxy re-signs cert with test CA | Succeeds only when right CA is trusted |
| mTLS missing client cert | Server requires client certificate | Handshake/auth failure per server policy |
| mTLS valid client cert | Client keypair issued by test CA trusted by server | Handshake succeeds |
| mTLS expired client cert | Expired client cert fixture | Server rejects client identity |
| Incompatible TLS version | Client/server test config share no version | Protocol negotiation failure |

### 18.2. Generating a Test CA and Certificate

You can use OpenSSL in test environments to generate a private CA and leaf certificate for test hostnames. Test private keys are for local/CI use only and must never be reused in production.

Example general workflow:

```bash
# Generate test root CA (for tests only).
openssl req -x509 -newkey rsa:3072 \
  -keyout test-ca.key \
  -out test-ca.pem \
  -days 365 \
  -nodes \
  -subj "/CN=Local Integration Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Generate private key and CSR for test server.
openssl req -newkey rsa:2048 \
  -nodes \
  -keyout server.key \
  -out server.csr \
  -subj "/CN=localhost"
```

When signing the CSR, use an extensions file containing:

```text
subjectAltName=DNS:localhost,IP:127.0.0.1
extendedKeyUsage=serverAuth
keyUsage=digitalSignature,keyEncipherment
```

Sign the certificate with the test CA and configure the local HTTPS server with the private key/certificate. Import the **test CA public certificate** into the test truststore:

```bash
keytool -importcert \
  -alias local-integration-test-ca \
  -file test-ca.pem \
  -keystore test-trust.p12 \
  -storetype PKCS12
```

The command prompts for confirmation and password per test configuration. Do not blindly auto-accept fingerprints in pipelines. Never commit `test-ca.key`/`server.key` used outside test environments; test secrets must still be protected.

### 18.3. Testing JDK HttpClient and Spring Clients

- Build JDK HttpClient with the right SSLContext truststore; call a valid SAN hostname and assert HTTP 200.
- Use an empty truststore/wrong CA; assert exception cause indicates trust failure.
- Use the same certificate while calling a different hostname; assert hostname verification fails.
- With RestClient, test the request factory using the exact SSLContext, not a different builder.
- With WebClient, test the exact Reactor Netty connector and SslContext from production wiring.
- With Apache 5, test the exact TLS strategy/connection manager and hostname verification.
- Assert no response is emitted when handshake fails; the HTTP server receives no application request.
- Assert category/status logging: TLS failure has no HTTP status; never log tokens, queries, bodies, or private key paths.

**Do not merely mock `SSLHandshakeException` in unit tests.** Mocks are useful for testing error mapping, yet only a local TLS server truly validates trust chains and hostname verification.

## 19. Incident Playbook: PKIX/Hostname/Expiry in Production

### 19.1. 0–5 Minutes: Determine Scope

1. Identify affected endpoints/services and how many replicas are failing.
2. Check start time and recent deploys/rotations.
3. Classify cause: trust, hostname, validity, mTLS, or protocol.
4. Confirm whether there is an HTTP response or handshake failure before HTTP.
5. Do not enable infinite retries or disable TLS verification to quiet alerts.

### 19.2. 5–15 Minutes: Gather Evidence

1. Capture JDK vendor/version/build and runtime image.
2. Capture DNS/route/proxy path from affected pods.
3. Inspect SNI, certificate chain, SAN, fingerprint, and validity.
4. Verify truststore path/version/aliases loaded by the process.
5. Compare a failing pod with a working pod.
6. If needed, briefly enable JSSE debug on one canary.
7. Gather server/load balancer logs to check client certificates if mTLS.

### 19.3. 15–30 Minutes: Owner-Driven Remediation

| Evidence | Typical coordinating owner | Action |
|---|---|---|
| Server missing intermediate | Partner/edge team | Fix full chain |
| New private CA | PKI/security/platform | Verify fingerprint, distribute truststore |
| Wrong SAN | Partner DNS/certificate owner | Reissue cert or fix endpoint |
| Expired leaf/intermediate | Certificate owner | Renew and roll out to all nodes |
| NotYetValid/clock skew | Platform/SRE | Restore NTP/time sync |
| Expired mTLS client cert | Integration/security owner | Rotate client keystore/certificate |
| TLS inspection CA changed | Network/security | Verify corporate CA and routing policy |
| Outdated JDK runtime | Platform/runtime owner | Apply patch per change process |

### 19.4. Recovery and Verification

- Deploy fixes via canary first whenever possible.
- Verify TLS handshake from the exact runtime/container image.
- Confirm all replicas/regions hold the same truststore version.
- Run HTTPS smoke tests and verify application request/response.
- Monitor TLS failure rates, connection reuse, and upstream error rates.
- Retain the old CA during the overlap period if required by rotation plans.
- Record incident timeline, certificate fingerprints, and remediation.
- Remove/disable temporary JSSE debug and clean up unneeded test files/secrets.

### 19.5. Controlled Rollback

If a new truststore drops a needed CA or a server certificate rollout fails:

- Roll back to the **previously verified truststore version**, never to trust-all.
- Keep the new certificate/CA during overlap if part of the fleet already uses it.
- Roll back the server certificate via its owner and verify chain/SAN/validity.
- Never roll back by disabling hostname verification.
- After rollback, check all nodes and connection pools; existing TLS connections may hold old state.
- Note clearly that rollback does not fix the underlying cause and keep tracking certificate expiry/rotation.

## 20. Common Mistakes

- **“PKIX path building failed, so increase timeout.”** TLS trust validation cannot be fixed with timeouts.
- **“Retries will resolve it eventually.”** CA/SAN/expiry failures are usually persistent; retries only add load.
- **“The browser opens the URL, so the JVM must trust it.”** Browsers and JVMs have different trust stores, proxy routes, and chain building.
- **“Importing the leaf cert is a permanent fix.”** Proper trust anchors and complete server intermediates are usually required.
- **“Truststore and keystore are the same thing.”** Truststore verifies peers; keystore holds local identity/private key.
- **“Add any certificate into cacerts.”** Trust anchors must be verified via trusted channels.
- **“Hostname mismatch can be fixed via the Host header.”** TLS identity is verified before the HTTP request.
- **“SNI is hostname verification.”** SNI chooses the virtual host; hostname verification validates identity.
- **“Wrong SAN, so disable the verifier.”** Breaks server authentication and opens MITM risk.
- **“Leaf certificate is unexpired, so the chain is valid.”** An intermediate or client certificate may be expired.
- **“Changing the truststore file on disk reloads the JVM automatically.”** SSLContext/TrustManager usually caches loaded state; manage lifecycle explicitly.
- **“All pods run the same Docker image so their truststores match.”** Mounted secrets/configs/runtime properties may differ.
- **“OpenSSL passing proves Java passes.”** OpenSSL and JVM have different trust stores, TLS stacks, and proxy routes.
- **“Every SSLHandshakeException is PKIX.”** It can be SAN, validity, mTLS, protocol, or cipher.
- **“PKIX always means the server certificate.”** In mTLS, the server also verifies the client certificate.
- **“JDK HttpClient, Apache 5, and Reactor Netty share a custom truststore automatically.”** Each client must have its SSLContext/TLS strategy/connector configured.
- **“Disabling certificate validation in staging is harmless.”** Unsafe configs easily leak into production.
- **“One passing openssl s_client means all backends are fine.”** DNS/LB may front multiple nodes with inconsistent certificates.
- **“Once the server renews, all clients recover instantly.”** Some nodes/pods, pools, or SSLContexts retain old state.
- **“HTTP 503 in logs means the Partner returned 503.”** It may be a proxy response when the proxy failed upstream TLS; check which hop returned it.

## 21. Summary and Self-Check Questions

**Remember:** `PKIX path building failed`, hostname mismatch, and certificate expiration all occur at the TLS layer before HTTP requests are processed. PKIX concerns the trust path; hostname mismatch concerns DNS/IP identity in SAN; expired/not-yet-valid concerns validity periods and clocks. mTLS adds client identity and can produce errors on the server side when validating the client certificate.

Proper investigation inspects the cause chain, the certificate chain actually sent by the server, SAN, validity, SNI, the truststore of the exact JVM/container, proxy routes, and mTLS configuration. Remediate using verified CAs, complete intermediate chains, accurate hostnames/SANs, overlapping certificate rotation, and accurate clocks. **Never disable certificate validation/hostname verification and never use trust-all managers.**

### Self-Check Questions

1. Why does PKIX path building failed usually occur before the client receives an HTTP status?
2. How do truststores and keystores differ in role and material type?
3. Why should a server send intermediate certificates while usually omitting the root CA?
4. If a certificate is signed by a trusted CA and unexpired yet has the wrong hostname in SAN, what error occurs?
5. Can the HTTP `Host` header fix a hostname mismatch during TLS handshake? Why or why not?
6. How does SNI help the server choose a certificate, and how does it differ from hostname verification?
7. Why does a successful `openssl s_client` not prove the Java truststore is correct?
8. What causes some pods to fail PKIX while other pods work?
9. What error can happen if the leaf certificate is valid but an intermediate has expired?
10. How does `CertificateNotYetValidException` relate to NotBefore and clock skew?
11. Why do retries/connect timeouts fail to fix an expired certificate?
12. In mTLS, what are the client's truststore and keystore each used for?
13. How does JDK HttpClient accept a custom `SSLContext`?
14. Why does RestClient TLS configuration depend on the request factory?
15. Where must the trust manager be attached in WebClient with Reactor Netty?
16. After replacing a truststore file, why must `SSLContext` and connection pool lifecycles be considered?
17. How do you check SNI and certificates across each backend behind a load balancer?
18. What evidence must be gathered before adding a private CA to a truststore?
19. Why does disabling hostname verification create a man-in-the-middle risk?
20. What verification steps should a TLS incident complete before closing the alert?
