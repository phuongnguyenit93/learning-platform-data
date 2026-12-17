# Never Disable Certificate or Hostname Verification to Fix Connection Errors

A Java application calls `https://payment.example.com/v1/charges` and receives `SSLHandshakeException: PKIX path building failed`. A "quick fix" often suggested is to **trust all certificates** or **disable hostname verification** so the HTTP request goes through. That may make the error disappear, yet it simultaneously strips away a vital part of HTTPS: **server identity verification**. The connection may still be encrypted to an unintended server, and bearer tokens, cookies, or payment data can be delivered to an unauthorized party.

This lesson belongs to the **Outbound Security** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is designing reliable HTTP clients on **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient**, and HTTP transports with proxies, TLS, timeouts, retries, and connection pools. Core emphasis: **fix the certificate, truststore, hostname, SNI, proxy, or mTLS properly when connections fail; never disable certificate or hostname verification**.

**Rule:** An HTTPS connection is secure only when the client verifies both **the certificate trust chain** and **that the certificate represents the exact target hostname** under an appropriate TLS policy. These are **two distinct, equally mandatory checks**. Getting HTTP 200 after turning checks off proves nothing about connection security.

## 1. Real-World Problem: The Error Vanishes, and Security Vanishes Too

Consider an HTTP client calling the Payment API:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant N as Network / proxy
    participant P as Genuine Payment API
    O->>N: HTTPS payment.example.com:443
    N-->>O: TLS certificate
    Note over O: Verify trust chain, hostname, validity, policy
    alt Certificate and identity valid
        O->>P: POST /v1/charges over verified TLS
        P-->>O: HTTP response
    else Verification fails
        O--xN: Abort handshake, report TLS failure
    end
```

When someone configures a "trust-all" trust manager, the path becomes:

```text
Peer presents any certificate
       ↓
Client skips certificate verification
       ↓
TLS may encrypt to an untrusted peer
       ↓
Client still sends Authorization and payload
       ↓
No cryptographic proof remains that peer is genuine Payment
```

With hostname verification disabled, even a certificate signed by a trusted CA for **a different name** can be wrongly accepted. That is not merely a network risk: it breaks service-to-service identity boundaries.

**Two distinct dangerous workarounds:**

- **Trust-all certificates:** skips verifying who issued the certificate, the certificate chain, and trust policy.
- **Disable hostname verification:** skips asking "is this certificate valid for the host in the URL?" even when the chain is trusted.

An application can inadvertently commit one or both. A safe fix requires verifying **both remain enabled** on the actual HTTP transport in use.

## 2. What Does TLS Verify When a Client Calls HTTPS?

TLS negotiates an encrypted channel, protects data, and authenticates the peer. For standard HTTPS, the server presents an X.509 certificate and the client performs several checks.

```mermaid
flowchart TD
    A["HTTPS URL / origin hostname"] --> B["DNS + TCP / tunnel"]
    B --> C["TLS handshake"]
    C --> D["Receive server certificate chain"]
    D --> E{"Chain links to permitted trust anchor?"}
    E -->|"No"| F["Reject TLS: trust validation failure"]
    E -->|"Yes"| G{"Validity, usage, algorithm, policy match?"}
    G -->|"No"| H["Reject TLS: certificate/policy failure"]
    G -->|"Yes"| I{"SAN matches URL hostname?"}
    I -->|"No"| J["Reject TLS: hostname identity failure"]
    I -->|"Yes"| K["TLS session authenticated"]
    K --> L["Send HTTP request, receive response"]
```

This diagram simplifies logical order; exact verification steps depend on the TLS implementation and handshake. For a trustworthy HTTPS connection, systems generally require:

1. **Trust chain:** a certificate path from the leaf certificate through intermediate CAs to an allowed trust anchor.
2. **Validity:** valid `Not Before`/`Not After` timestamps at verification time, plus appropriate certificate status/revocation policy.
3. **Certificate purpose:** key usage, extended key usage, signature algorithms, and CA constraints per policy.
4. **Hostname identity:** Subject Alternative Name (SAN) matching the URL's hostname or IP.
5. **TLS policy:** protocol versions, ciphers, signature algorithms, and mTLS where required.
6. **Protecting HTTP over TLS:** data is transmitted only after the peer passes contract verification.

**A valid certificate chain does not imply a valid hostname.** A trusted CA can legitimately issue a certificate for `billing.example.net`, yet that certificate must never authenticate `payment.example.com`.

## 3. Certificate Chains and Truststores: Who Is Trusted?

Suppose the server sends:

```text
Leaf:
  Subject Alternative Name: DNS:payment.example.com
  Issuer: Enterprise Intermediate CA

Intermediate:
  Issuer: Enterprise Root CA

Root trust anchor:
  Enterprise Root CA in client's truststore
```

The client must build a trust path from leaf to an allowed root. Common failure causes:

| Symptom | Likely Cause | Proper Fix |
|---|---|---|
| `PKIX path building failed` | Missing CA or missing intermediate; trust path cannot be constructed | Inspect actual chain; add proper CA/cert per policy |
| `unable to find valid certification path` | Peer is not trusted in the active truststore | Check active JVM/truststore and CA source |
| `CertificateExpiredException` | Leaf or chain certificate expired | Rotate/reissue certificate; verify system clock |
| `CertificateNotYetValidException` | Certificate not yet effective | Check system clock and issuance process |
| `certificate_unknown` | Peer rejected certificate or policy | Check peer logs and correct TLS hop |
| `bad_certificate` | Certificate invalid per verifier | Check mTLS/chain/key usage on proper peer |
| Fails in only one environment | Differing truststore/JDK/CA/proxy route | Compare actual deployment configs |
| After CA rotation | New CA not distributed or chain misconfigured | Manage rotation and trust anchors systematically |

**Never fix PKIX by disabling certificate checks.** If the CA is legitimate and organization-approved, configure the **right truststore**, never broad trust for every CA or arbitrary certificates.

### 3.1. Root CA and Intermediate CAs

The trust anchor is usually a root CA or policy-approved CA. Servers normally must send the leaf plus appropriate intermediates so clients can build the chain; servers do not always send the root. If the chain is incomplete, different clients can behave differently due to caching or AIA fetching, causing `curl`, browsers, and the JVM to diverge.

If you copy only the leaf certificate into the truststore to "fix" it:

- You create hard-to-manage direct trust exceptions.
- Rotating the leaf cert breaks the connection again.
- Pinning/trusting a leaf has a very different scope from trusting a CA.
- It fails to fix an invalid SAN/hostname.
- It undermines trust governance under certificate issuance policies.

Choose leaf trust/pinning only with an explicit security design, rotation plan, and thorough tests; normally prefer trust chains rooted in controlled CAs.

### 3.2. JVM Truststore Need Not Match the OS

Java uses JSSE truststores; applications may rely on JVM defaults, system properties, or custom `SSLContext`s. Meanwhile, browsers or `curl` may use different CA bundles and proxy routing.

A report that "`curl` works, Java fails" **does not prove a JVM bug**. Check:

- Are hostname and SNI identical?
- Are both taking the same proxy and TLS inspection path?
- Are both receiving the same certificate chain?
- Which trust roots/CAs are actually loaded?
- Did `curl` accidentally use `--insecure` or skip verification?
- Are system clock and TLS session hostname identical?

## 4. Hostname Verification: Which Name Does the Certificate Belong To?

For HTTPS, the client must check that the server certificate is valid for the **target hostname**. Identity is ordinarily declared in the **Subject Alternative Name (SAN)** extension.

Valid example:

```text
URL:
    https://payment.example.com/v1/charges

Certificate SAN:
    DNS:payment.example.com
    DNS:payment.internal.example

Result:
    payment.example.com → matching name found (valid trust chain still required)
```

Invalid example:

```text
URL:
    https://payment.example.com/v1/charges

Certificate SAN:
    DNS:inventory.example.com
    DNS:pricing.example.com

Result:
    payment.example.com → hostname mismatch
```

Even when a trusted CA signs the chain, the certificate in the second example **does not represent Payment's hostname**.

### 4.1. Changing DNS Without Updating the Certificate

A common scenario:

```text
Old config:
    https://billing.internal.example

New config:
    https://payment.example.com

Server certificate:
    SAN: billing.internal.example

TLS connection to payment.example.com:
    hostname mismatch
```

The fix is updating the certificate/SAN or calling a contracted valid hostname—never disabling hostname verification.

### 4.2. Calling by IP Instead of DNS

If the URL is `https://10.20.30.40/` while the certificate carries only `DNS:payment.example.com`, identity checks fail. In HTTPS, IP-literal identity normally requires a matching **IP address SAN**; DNS SANs must not be abused in place of IP SANs.

Solution: use a certified hostname and configure DNS/service discovery per network policy. Never "fix" it by making clients bypass verification just because you temporarily dialed an IP.

### 4.3. Wildcard Certificates Do Not Match Arbitrary Depth

For example, `DNS:*.example.com` normally matches `inventory.example.com` yet must not be assumed to match multi-level `api.payment.example.com`. Wildcards and DNS names carry strict matching rules; rely on the client's standard TLS/HTTPS verification rules and issuance policies.

**Never write `hostname.endsWith("example.com")` to replace a hostname verifier.** It matches unintended names like `evil-example.com` and skips standard SAN, wildcard, and internationalized-name rules.

### 4.4. SNI and Hostname Verification Are Two Different Things

**SNI (Server Name Indication)** tells the server which target name the client is requesting so it can pick the right virtual host/certificate. **Hostname verification** checks whether the returned certificate actually matches the requested hostname.

Right SNI, wrong cert → must reject.

Wrong SNI returning another virtual host's cert → fix SNI/URL/route/cert, never disable hostname checking.

Reverse proxies and load balancers serving multiple virtual hosts require inspecting both values during hostname-mismatch troubleshooting.

## 5. Never "Fix" TLS Errors with Unsafe Workarounds

Dangerous configurations often hide behind convenient-sounding names:

| Anti-pattern | What Is Disabled | Risk |
|---|---|---|
| `TrustAllTrustManager`, `acceptAllCertificates` | Certificate chain verification | Any peer can be accepted |
| `InsecureTrustManagerFactory` | Trust verification | Connection can be spoofed |
| Hostname verifier always returning `true` | Hostname identity verification | Certificates for other hosts accepted |
| Disabling HTTPS endpoint identification | Hostname verification | Origin identity unverified |
| JDK system property disabling hostname checks | Hostname identity check | Broad impact, can spill beyond tests |
| `curl -k`/`--insecure` as testing standard | Part of TLS verification | Result proves nothing about cert validity |
| Switching HTTPS to HTTP | Channel confidentiality/integrity | Tokens/payloads readable and tamperable |
| Custom `X509TrustManager` with no-op checks | Chain validation | Critical security flaw |
| Installing unverified CA from email/chat | Trust anchor policy | May trust an attacker's CA |
| Enabling insecure client only on exception | Drops security right when anomaly occurs | Creates exploitable downgrade path |

**A TLS test suite must fail when the certificate is untrusted or the hostname is wrong.** If both negative tests "succeed," TLS is not protecting the application.

### 5.1. Is "Dev-Only" Truly Safe?

Even in development environments, insecure modes create real hazards:

- Dev configs get copied to production via environment variables or feature flags.
- CI tests fail to exercise trust/hostname checks, letting regressions slip through silently.
- Developers send real tokens to test servers over untrusted networks.
- Libraries share a trust-all `SSLContext` across multiple HTTP clients.
- Logs report TLS success even though identity was never checked.

When using self-signed certificates for local development, the **better solution** is creating a **test CA**, issuing certificates with accurate SANs, trusting that test CA strictly in test truststores, and keeping verification enabled. Never ship test CAs or private keys to production.

## 6. First Step: Classify the Error by Phase

Before fixing anything, identify which stage failed:

```mermaid
flowchart TD
    A["Outbound HTTPS fails"] --> B{"HTTP status from API/gateway?"}
    B -->|"Yes"| C["HTTP or response/contract error"]
    C --> D["401/403/429/503/504 and body/schema"]
    B -->|"No"| E{"Closest root cause?"}
    E -->|"UnknownHostException"| F["DNS / proxy route"]
    E -->|"ConnectException"| G["TCP connect / firewall"]
    E -->|"Proxy 407 / CONNECT denied"| H["Proxy auth / policy"]
    E -->|"SSLHandshake / PKIX / SAN"| I["TLS trust / identity / mTLS"]
    E -->|"HttpTimeoutException"| J["Phase-specific local timeout"]
    E -->|"IOException / reset"| K["Transport / peer reset"]
```

Easily confused errors:

| Symptom | Classification | Do Not Do |
|---|---|---|
| `UnknownHostException` | DNS/route (proxy or origin) | Change truststore |
| `ConnectException` | TCP connect/network | Disable hostname verification |
| `407 Proxy Authentication Required` | Proxy credentials/policy | Send origin bearer token |
| `PKIX path building failed` | TLS trust-chain validation | Trust-all |
| Hostname mismatch / wrong SAN | TLS identity | Always-true hostname verifier |
| `certificate_required` | Likely missing mTLS client cert | Disable server verification |
| `HttpConnectTimeoutException` | Local connect timeout | Record fake HTTP 504 |
| `HttpTimeoutException` | Local request timeout | Raise timeout to mask bad cert |
| HTTP `503` after TLS | HTTP service/gateway response | Touch certs when handshake already succeeded |
| HTTP `200` with bad JSON | Decode/contract | Retry TLS handshake |

**TLS handshake errors occur before any HTTP response from the origin.** Never record `http.response.status_code=500` or `504` when no HTTP response status existed.

A proxy `CONNECT 407` can surface inside a transport exception rather than as an origin response. Distinguish proxy statuses from API statuses.

## 7. Safe Diagnostic Procedure for PKIX Errors

When the application reports:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed

Caused by:
    SunCertPathBuilderException:
    unable to find valid certification path to requested target
```

Instead of disabling verification, proceed step by step:

1. **Identify the target URL:** hostname, port, scheme, environment, and true TLS endpoint.
2. **Identify the network path:** direct, HTTP forward proxy `CONNECT`, or HTTPS proxy; is TLS inspection active?
3. **Inspect the certificate on the exact hop:** what issuer/SAN/validity did **the JVM itself** receive?
4. **Inspect the chain:** are leaf and intermediates complete? Is an organization-approved trust anchor present?
5. **Inspect the active truststore:** JDK home/runtime, JVM options, custom `SSLContext`, Spring SSL bundles, and credentials.
6. **Inspect the hostname:** is the URL's DNS name in the SAN? Did SNI select the right cert?
7. **Check clocks:** `Not Before`/`Not After`, NTP sync, time skew.
8. **Fix at the root:** configure the server to send full intermediates, rotate certs, or add the approved CA to a narrowly scoped truststore.
9. **Re-run positive and negative tests:** valid certs must pass; untrusted certs and wrong SANs must fail.
10. **Monitor:** TLS handshake success/failure, cert expiry, and post-deploy config versions.

**Inspecting the route/hop is mandatory.** If a corporate proxy performs TLS inspection, Java may see a cert issued by an internal enterprise CA rather than the origin's public CA. Confirm this with your security team rather than blindly trusting any certificate that appears on the corporate network.

### 7.1. When the Server Is Missing an Intermediate Certificate

Servers generally must send the leaf alongside appropriate intermediates. Some runtimes happen to build the chain via cached intermediates while another JVM fails.

Preferred fix order:

1. Inspect the server/proxy certificate chain config.
2. Fix the server/proxy to serve the complete chain.
3. Verify the client trusts the proper root CA.
4. Avoid haphazardly importing intermediates/leaves into every JVM to hide server deployment bugs.

Fixing the server protects all clients without reducing security.

### 7.2. Diagnosing with `keytool` and OpenSSL

Inspect metadata in an approved/test truststore:

```bash
keytool -list -v -keystore /secure/tls/inventory-truststore.p12 -storetype PKCS12
```

The command prompts for secrets interactively; avoid passing passwords directly on the command line where shell history or process listings capture them.

Observe the certificate chain over a direct connection:

```bash
openssl s_client \
  -connect inventory.example.com:443 \
  -servername inventory.example.com \
  -showcerts \
  -verify_hostname inventory.example.com \
  -verify_return_error
```

**Important:** this OpenSSL command inspects only one specific route and trust configuration; it **does not necessarily share the JVM's CA bundle or proxy route**. If your application goes through a proxy or TLS inspection, a direct TCP command can observe a completely different peer. Never treat "OpenSSL OK" as proof that all Java clients are healthy.

### 7.3. JSSE Debugging Requires Log Protection

Java offers TLS diagnostics such as `javax.net.debug=ssl,handshake`. Enable only under strict controls in permitted environments because logs are verbose and expose sensitive handshake metadata, hostnames, certificates, and routes.

Never leave broad debug enabled indefinitely in production. Capture only needed fields with redaction; **never emit private keys, bearer tokens, proxy passwords, or payment data**.

## 8. Java 21 JDK HttpClient: Explicit Truststore While Preserving Hostname Verification

A proper implementation configures an `SSLContext` with **permitted trust anchors** and lets `HttpClient` perform HTTPS identity verification per JDK security semantics.

### 8.1. Example `SSLContext` from a PKCS12 Truststore

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class OutboundTlsContext {
    private OutboundTlsContext() {}

    public static SSLContext fromTruststore(
            Path truststorePath,
            char[] truststorePassword) throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream input = Files.newInputStream(truststorePath)) {
            truststore.load(input, truststorePassword);
        }

        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(truststore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(),
                new SecureRandom());

        return context;
    }
}
```

In this example:

- `truststorePath` is an access-controlled file managed securely, never taken from untrusted user input.
- `truststorePassword` comes from a secret manager; manage the `char[]` lifecycle and clear it when no longer needed per application policy.
- `TrustManagerFactory` loads real trust material—**never creating a "skip-all-certs" trust manager**.
- Supplying a custom truststore generally replaces default trust roots for that `SSLContext`; if both public and private CAs must be trusted, design/control a merged trust root set rather than trusting every certificate from any source.
- `SSLContext("TLS")` uses runtime/provider defaults; verify actual TLS versions and cipher policies against organizational requirements.

### 8.2. Attaching `SSLContext` to `HttpClient`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLContext;

SSLContext secureContext = OutboundTlsContext.fromTruststore(
        truststorePath, truststorePassword);

HttpClient client = HttpClient.newBuilder()
        .sslContext(secureContext)
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

This sets an explicit trust policy and **keeps hostname verification enabled**. Preserve JDK `HttpClient`'s HTTPS verification behavior; never add system properties or `SSLParameters` disabling identity checks.

If `SSLHandshakeException` occurs after setup, never fall back to an insecure `HttpClient`. Log a classified error, inspect certificate/hostname/hop, and fix the root cause.

### 8.3. Never Use JDK System Properties to Disable Hostname Verification

Java 21 has an internal system property related to disabling hostname verification for testing. **Never enable that property in production** or use it to work around a wrong SAN. Because it is JVM/system-wide, its blast radius extends beyond a single adapter, and internal property names are not application API contracts.

**Never cite the existence of a JDK-specific test flag as justification to disable hostname validation in real environments.**

## 9. Spring Boot 3.3: Using SSL Bundles with `RestClient`

Spring Boot 3.3 supports **SSL bundles** to declare trust material declaratively rather than writing ad-hoc trust managers. `RestClientSsl` applies a bundle to `RestClient.Builder`.

### 9.1. Configuring an SSL Bundle

Example `application.yml`:

```yaml
spring:
  ssl:
    bundle:
      jks:
        inventory:
          truststore:
            location: file:/etc/myapp/tls/inventory-truststore.p12
            type: PKCS12
            password: ${INVENTORY_TRUSTSTORE_PASSWORD}
```

This illustrates a PKCS12 truststore created, governed, and distributed by your organization. Passwords come from environment/secret managers; never commit real secrets.

**Configuring a truststore does not magically make an invalid certificate valid.** Ensure the truststore holds only permitted CA/anchors and the upstream presents a valid chain and hostname. Misconfigurations must be fixed in the truststore or server, never by turning off hostname checks.

### 9.2. Applying the SSL Bundle in `RestClient`

```java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryRestClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://inventory.example.com")
                .apply(ssl.fromBundle("inventory"))
                .build();
    }
}
```

**Important Spring Boot 3.3 detail:** applying `RestClientSsl.fromBundle(...)` **can replace a previously configured `ClientHttpRequestFactory`**. If you customized connection pools, proxies, timeouts, or request factories, combine them via the mechanisms of your **exact 3.3 release** rather than assuming `apply(...)` merely augments an existing factory.

Therefore, tests must verify **both TLS verification and timeouts/proxies/pooling remain intact after applying an SSL bundle**.

### 9.3. Do Not Modify the Global JVM Truststore When Only One Downstream Uses a Private CA

If Inventory uses an internal CA while Payment uses a public CA or mTLS, each downstream needs its own trust policy. Broadening the **global JVM truststore** forces every outgoing client to trust unrelated CAs.

Scoping SSL bundles/clients per downstream narrows trust, eases rotation, and simplifies testing. Still, avoid instantiating fresh SSL contexts/pools per request; reuse client beans across the application lifecycle.

## 10. WebClient/Reactor Netty: Avoid SSL Configs That Drop Hostname Checks

A Reactor Netty `WebClient` configures SSL on its transport. When adding a private trust CA, preserve **hostname verification**.

### 10.1. Configuring Reactor Netty `HttpClient` with a Custom Trust CA

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

File approvedCa = new File(
        "/etc/myapp/tls/inventory-root-ca.pem");

SslContext nettySsl = SslContextBuilder.forClient()
        .trustManager(approvedCa)
        .build();

HttpClient transport = HttpClient.create()
        .secure(spec -> spec.sslContext(nettySsl));

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

This uses an **approved CA PEM**, never `InsecureTrustManagerFactory`. In Reactor Netty 1.1, the `HttpClient.secure(Consumer<SslProvider.SslContextSpec>)` overload is documented to **enable hostname verification** by default.

**API/Version trap:** the `secure(SslProvider)` overload taking a pre-built `SslProvider` **does not guarantee hostname verification** unless configured with `HttpClientSecurityUtils.HOSTNAME_VERIFICATION_CONFIGURER`. When building an `SslProvider` manually, explicitly configure endpoint identification rather than setting only the trust manager. Read the exact Javadoc for your version and test real hostname mismatches.

As in the JDK, a custom CA file typically replaces the transport's default trust roots; design trust scope deliberately for public/private CAs without trusting arbitrary certificates.

### 10.2. WebClient Is Reactive, Yet TLS Failures Must Still Block Requests

```java
return inventoryWebClient.get()
        .uri("/v1/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(Stock.class);
```

On hostname mismatch or invalid trust chain, the publisher must terminate with a TLS/transport error instead of producing a successful response. `WebClientRequestException` may wrap the deeper cause. Never `onErrorResume` to an insecure client, and never retry `SSLHandshakeException` like an HTTP 503.

### 10.3. Proxies and `CONNECT` Do Not Make Hostname Checking Redundant

With an HTTP `CONNECT` proxy, TLS still runs to the origin through the tunnel. The verified hostname is the URL's origin hostname, not the proxy name. Under TLS inspection, the TLS peer may be an organization-authorized intermediary, yet the presented certificate must still validly match the origin hostname per policy.

For an HTTPS proxy, there can be a **TLS session to the proxy** followed by a TLS session to the origin. Verify the right cert at each hop; never apply a trust-all policy to avoid distinguishing routes.

## 11. Apache HttpClient 5 and Other HTTP Clients

When `RestClient` uses `HttpComponentsClientHttpRequestFactory` / Apache HttpClient 5, HTTPS security is governed by Apache's TLS strategy and connection manager. Changing Spring-level `RestClient.Builder` does not guarantee every request factory picks up a new `SSLContext`.

Checklist items:

1. Which TLS strategy and trust manager does the Apache client use?
2. Is the default hostname verifier active and not replaced by a "no-op" verifier?
3. Does the proxy route use tunneling or inspection?
4. Does the connection manager reuse connections strictly per route/host?
5. Are HTTP/2 or classic HTTP/1.1 transports active here?
6. Are any global system properties disabling TLS checks?
7. Did applying an SSL bundle replace an existing factory and drop pool/timeout/proxy settings?

Even when Apache HC5 API names evolve across minor versions, **security criteria stay fixed:** trust only valid anchors, match SAN hostnames, and never use trust-all or no-op hostname verifiers.

### 11.1. Never Replicate Insecure Workarounds Across Client Libraries

One application might use JDK HttpClient for Inventory, RestClient/Apache HC5 for Pricing, and WebClient/Reactor Netty for Payment. If even one client is configured insecurely, that client remains a vulnerability; secure sibling clients do not "compensate" for it.

Maintain a **policy audit per outbound client bean**, not just JVM startup flags.

## 12. Hostname, SNI, DNS, and Proxies: Pinpoint the Real Destination

Many TLS errors actually stem from **destination misconfiguration**.

### 12.1. URLs Obtained from Service Discovery

Example:

```text
Service discovery returns:
    10.30.4.27:8443

Application constructs:
    https://10.30.4.27:8443

Server certificate:
    SAN: DNS:inventory.internal.example
```

The client dialed an IP while the certificate represents only a DNS name. Instead of dropping hostname verification, retain a **valid logical HTTPS hostname** for URL/SNI and configure DNS/routing appropriately.

When using a gateway or load balancer, issue certificates with SANs matching permitted public/internal hostnames. If an IP literal is intentionally required, issue a certificate carrying a matching IP SAN under a consistent deployment policy.

### 12.2. Reverse Proxy Serving the Wrong Certificate

A load balancer hosting multiple virtual hosts relies on SNI to pick a certificate. If the client sends the wrong SNI, the server can return a default certificate for another domain.

Investigate by comparing:

- Host in the HTTPS URL.
- Actual SNI sent.
- Received leaf certificate + SANs.
- Load-balancer virtual host config.
- Proxy `CONNECT` target if present.
- DNS records and actual network route.

Not every hostname error is solved by adding a CA: **a valid CA with a mismatched certificate name must still be rejected**.

### 12.3. Redirects and Bearer Token Forwarding

If an HTTPS endpoint redirects to another host, the client may open a new TLS connection and must **verify the new target's certificate/hostname**. Enforce redirect policies, host allowlists, and `Authorization` propagation rules so tokens never reach unauthorized origins.

Never disable hostname verification to make a redirect chain from an old host to a mis-certified host "work."

## 13. mTLS: Client Certificates Do Not Replace Server Verification

In mutual TLS, both sides verify each other's identity:

- **Client verifies server certificate + hostname.**
- **Server verifies client certificate + key possession.**

Some engineers mistakenly believe "we already have a client certificate," so server trust/hostname verification is optional. That is **false**: the client still needs proof it is sending data to the genuine server.

### 13.1. Independent Truststore and Keystore

| Material | Purpose | Holder |
| --- | --- | --- |
| Client truststore | Trusts server CA/certificates | HTTP client |
| Client keypair/keystore | Proves client identity | HTTP client in mTLS |
| Server truststore | Trusts client CA/certificates | Upstream server |
| Server certificate/private key | Proves server identity | Upstream server |
| Proxy credentials | Authenticates to HTTP proxy | Client/proxy |
| OAuth bearer token | Authenticates at API resource | HTTP request after TLS |

Missing a client key causes TLS alerts like `certificate_required` or `bad_certificate` from the server. Yet if the server SAN is wrong, **adding a client keypair will not fix it**; that is a server trust/identity failure.

### 13.2. mTLS Rotation

Manage the full lifecycle:

- Server/client certificate expirations.
- Keypair and chain rotation, overlapping old/new CAs where policy permits.
- Distributing new trust anchors before switching certificates.
- Reloading SSL contexts/HTTP clients as supported by the framework, never assuming replacing a file on disk immediately updates live connections.
- Graceful draining/reopening of TLS connections across pools.
- Testing both old and new CAs/certs during the cutover window.
- Never logging private keys or keystore passwords.

**Established TLS connections can continue being reused without a new handshake right after a cert changes.** Rotation tests must therefore **force new connections** to verify the new certificate and trust configuration.

## 14. Proxy TLS Inspection: Swap to the Approved CA While Keeping Hostname Checks

Scenario: the app fails only inside the office/VPN network; direct test networks succeed.

```mermaid
sequenceDiagram
    participant C as Java client
    participant X as TLS inspecting proxy
    participant O as HTTPS origin
    C->>X: CONNECT origin.example.com:443
    X-->>C: Tunnel/inspection flow per policy
    C->>X: TLS handshake for origin name
    X-->>C: Certificate for origin.example.com signed by Enterprise CA
    Note over C: Verify approved Enterprise CA and SAN matching origin
    X->>O: Separate HTTPS connection to origin
    O-->>X: Origin HTTP response
    X-->>C: Response per inspection policy
```

To keep connections secure inside an approved trust boundary:

1. Confirm TLS inspection is intentional and authorized for that service.
2. Obtain the enterprise CA fingerprint/issuer from a trusted source (security/PKI team).
3. Configure the CA **scoped to the right client/route**, never trust-all.
4. Verify the proxy-presented certificate SAN still matches the URL origin hostname.
5. Confirm mTLS, tokens, sensitive data, and compliance rules permit inspection.
6. If Payment requires uninspected end-to-end mTLS, configure an approved bypass/route.
7. Test both direct and proxied paths if both are supported.

A `407 Proxy Authentication Required` is a proxy auth failure; it **is not fixed by adding a CA**. A PKIX error after `CONNECT 200` points to trust/inspection; diagnose the exact stage accurately.

## 15. Never Disable Verification on Timeouts or HTTP Status Errors

Not every outbound failure is certificate-related:

| Situation | Change TLS Verify? | Right Action |
|---|---|---|
| DNS `UnknownHostException` | No | DNS/route/proxy selector |
| TCP connection refused | No | Host/port/firewall/service |
| Proxy `407` | No | Proxy credentials/policy |
| Pool acquisition timeout | No | Connection pool/bulkhead |
| TLS handshake failure with PKIX | **Keep verify ON** | Certificate/chain/CA |
| Hostname mismatch | **Keep verify ON** | SAN/SNI/hostname |
| HTTP 401 | No | Origin authentication |
| HTTP 403 | No | Authorization/policy |
| HTTP 429 | No | Quota/`Retry-After` |
| HTTP 502/503/504 | No | Upstream/gateway/retry policy |
| Local `HttpTimeoutException` | No | Timeout/deadline/response latency |
| HTTP 200 with invalid schema | No | Decoder/contract |
| Response body stream reset | Not by default | Transport/peer/cancellation |

An HTTP 504 is a **gateway response**, not a client timeout exception. When no HTTP response arrived, never fabricate a status code to make dashboards look clean.

### 15.1. Classify SSL Exceptions Before General I/O Errors

In JDK `HttpClient`, `SSLHandshakeException` extends `SSLException`, which extends `IOException`. Catching broad `IOException` and labeling it "upstream unavailable" hides security failure signals.

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    validateResponse(response);

} catch (SSLHandshakeException ex) {
    throw new OutboundTlsFailure("TLS validation failed", ex);

} catch (HttpConnectTimeoutException ex) {
    throw new OutboundTransportFailure("Connect timeout", ex);

} catch (HttpTimeoutException ex) {
    throw new OutboundTransportFailure("Request timeout", ex);

} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OutboundCancelled("Request interrupted", ex);

} catch (IOException ex) {
    throw new OutboundTransportFailure("Transport failure", ex);
}
```

`OutboundTlsFailure`, `OutboundTransportFailure`, `OutboundCancelled`, and `validateResponse` are application-defined. In Spring/Reactive, wrappers like `ResourceAccessException` or `WebClientRequestException` wrap TLS causes, requiring classification via the cause chain and phase.

**Never retry a TLS trust failure as if it were an HTTP 503.** An invalid certificate stays invalid until fixed; blind retries waste connections/CPU and mask security incidents.

## 16. Retries, Cancellation, and Business Correctness

For Inventory `GET`, if a transient network glitch occurs after connection setup, the app may retry **if** API contract and deadline allow. Yet on TLS certificate/hostname failures:

- **Never automatically retry with an insecure client.**
- **Never downgrade HTTPS → HTTP.**
- **Never swap the host to an IP and drop hostname verification.**
- **Never keep sending tokens to an unverified endpoint.**
- Report a classified failure and fix trust/hostname at the source.

For `POST /payments`, if a client times out or resets **after sending the request**, the remote outcome is unknown. Use idempotency keys and contract reconciliation—**never treat a TLS/timeout error as proof the server rolled back**.

### 16.1. Does a TLS Handshake Failure Always Happen Before HTTP?

When a TLS handshake genuinely fails **before sending the origin HTTP request** on a new connection, that request was normally never transmitted over HTTPS. Still, the application may already have executed prior attempts, redirects, proxy hops, or concurrent calls; never deduce that an entire business operation had zero side effects from one current exception alone.

Track operation identity, attempts, and remote outcomes when deciding retries.

### 16.2. Retry Budgets and TLS Security

| Error Type | Retry by Default? | Reason |
|---|---|---|
| TLS PKIX/hostname mismatch | **No** | Trust/identity will not fix itself after a delay |
| Proxy 407/403 | **No blind retries** | Auth/policy |
| HTTP 400/401/403/422 | Usually no | Request/auth/contract |
| HTTP 429/503 on GET | Possibly, per policy | `Retry-After`, backoff/jitter, deadline |
| HTTP 502/504 on GET | Possibly, per policy | Gateway may have transient errors |
| Local timeout on GET | Possibly, per policy | Respect max attempts and deadline |
| Local cancellation | No | Caller stopped |
| Payment POST with unknown outcome | No blind retries | Idempotency/reconciliation |

Sound resilience policy **fails closed at TLS identity/trust boundaries**; retries apply only to eligible transient faults.

## 17. Observability: Surface Trust Failures Without Leaking Secrets

Useful log structure:

```text
operation: inventory.getStock
origin_host: inventory.example.com
route: HTTP_CONNECT_PROXY
tls_peer: observed on proxied route
failure_phase: TLS_HANDSHAKE
failure_kind: CERT_PATH_UNTRUSTED
exception_type: SSLHandshakeException
origin_http_status: unavailable
trace_id: 7b5c...
action: verify approved CA + certificate chain + SAN
```

Never log tokens, cookies, `Proxy-Authorization`, private keys, or full payloads. Prefer logical downstream names and URI templates over raw URIs carrying order IDs or tenant identifiers.

### 17.1. Telemetry Dimensions to Include

| Illustrative Field / Metric | Meaning |
|---|---|
| `downstream.service` | Logical client name: inventory/payment |
| `operation` | `GET stock`, `POST payment` |
| `tls.failure.kind` | `trust_path`, `identity`, `protocol`, `mTLS` |
| `tls.peer.issuer` | Approved issuer safe to log |
| `tls.certificate.days_to_expiry` | Early rotation warning |
| `network.route.kind` | `direct`, `http_proxy`, `https_proxy` |
| `proxy.connect.status` | `407`/`403` when genuinely observed |
| `http.response.status_code` | Real origin/gateway HTTP status |
| `request.phase` | `DNS`, `CONNECT`, `TLS`, `HTTP`, `BODY` |
| `retry.attempts` | Actual attempt count |
| `timeout.kind` | `connect`, `response`, `business_deadline` |
| `security.tls.config_version` | Correlates deployments and trust rotations |

Field names are a suggested schema; do not assume JDK/Spring/OpenTelemetry emits all of them automatically. Avoid high-cardinality metric labels; omit certificate serials/fingerprints or raw customer IDs from metric labels unless deliberately designed.

### 17.2. Alerts to Configure

- Sudden spikes in TLS trust/hostname failures after rollout.
- Certificates nearing expiry per inventory with clear owners/routes.
- Unexpected change in a downstream's issuing CA.
- Proxy `CONNECT 407` spikes after secret rotation.
- HTTP connection pool pending/leased growth caused by repeated handshake failures.
- Retry counts rising because a classifier mistook TLS failures for transient 503s.
- A subset of instances failing TLS while others pass, indicating truststore/proxy/JDK config drift.

**Never "resolve" alerts by suppressing TLS failure logs or disabling validation.** Fix certificates, routes, or credentials at the source.

## 18. Mandatory Testing: Valid Certificates Must Pass, Invalid Ones Must Be Rejected

Unit testing `SSLContext` construction alone is not enough. Run integration tests against an **HTTPS server with controllable certificates and hostnames**, adding mock HTTP servers/proxies where applicable.

### 18.1. Positive/Negative Test Matrix

| Scenario | Test Setup | Expected |
|---|---|---|
| Trusted CA, valid SAN | Server cert signed by trusted test CA | HTTP request succeeds |
| Untrusted CA, valid SAN | Server cert signed by different CA | Handshake **fails** |
| Trusted CA, wrong SAN | Valid CA, different DNS name | Hostname verification **fails** |
| Expired certificate | Expired test cert | TLS certificate failure |
| Not-yet-valid certificate | Future-dated cert | TLS validation failure |
| Missing intermediate | Server sends incomplete chain | Fails if client cannot build chain |
| Wrong SNI route | Server returns default cert for another host | TLS identity/handshake failure |
| Client lacks mTLS cert | Server requires client cert | TLS mTLS failure |
| Valid client mTLS cert | Mutual trust valid both ways | HTTP succeeds |
| Proxy `CONNECT 200`, valid SAN | HTTP proxy tunnel, origin TLS | Real HTTP response succeeds |
| Proxy `CONNECT 407` | Proxy requires auth | Proxy auth failure, no origin response |
| Trusted inspection CA + valid SAN | Authorized proxy issues cert | Passes per policy |
| Unapproved inspection CA | Proxy issues unknown cert | TLS trust failure |
| HTTPS proxy wrong cert | TLS client → proxy | TLS failure on proxy hop |
| HTTP 503 after TLS | Server returns HTTP 503 | HTTP error, not TLS error |
| Local connect timeout | Fault injection at TCP connect | Transport timeout, no HTTP status |
| POST response lost after send | Mock commits payment then resets | Outcome `UNKNOWN`; idempotency |
| Certificate rotation | Rotate cert, force fresh handshake | New CA/SAN passes after rotation |
| Redirect to unapproved host | Server returns `Location` to another host | No `Authorization` leak |

**Most important test:** keep a **trusted CA** while issuing a **certificate for the wrong hostname**. If the client still succeeds, hostname verification is likely disabled or using a broken verifier.

### 18.2. JUnit Example Checking Handshake Failures

The snippet below assumes a test harness can start an HTTPS server with certificates from a test CA. Never substitute trust-all to simplify fixtures.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class HttpsIdentityTest {

    @Test
    void rejectsUntrustedCertificate() throws Exception {
        // HTTPS server started by test harness using an untrusted CA.
        HttpClient client = secureClientWithTestTruststore();
        HttpRequest request = requestToUntrustedTestServer();

        assertThrows(IOException.class, () ->
                client.send(request, HttpResponse.BodyHandlers.ofString()));
    }

    @Test
    void rejectsHostnameMismatchEvenWithTrustedCa()
            throws Exception {
        // Server CA is trusted; SAN intentionally mismatches the URI.
        HttpClient client = secureClientWithTestTruststore();
        HttpRequest request = requestToWrongSanTestServer();

        assertThrows(IOException.class, () ->
                client.send(request, HttpResponse.BodyHandlers.ofString()));
    }
}
```

`secureClientWithTestTruststore()`, `requestToUntrustedTestServer()`, and `requestToWrongSanTestServer()` are test-harness helpers, not JDK APIs. Production-quality tests should assert the expected cause chain/failure type rather than any `IOException`, avoiding false positives from DNS or TCP refusal.

To prove the error is TLS validation, the harness must ensure the server **accepted TCP and presented a certificate**; if the server is not running, an `IOException` from connection refused proves nothing about hostname verification.

### 18.3. Avoid Issuing a Wrong SAN Yet Testing Against a Matching URI

A test is meaningful only when:

- The DNS hostname in the request genuinely differs from the bad certificate's SAN.
- The test CA remains in the client's truststore.
- SNI/virtual hosting does not accidentally serve a different valid certificate.
- The client under test actually uses the `SSLContext`/transport being verified.
- Proxies/bypasses do not alter the route.
- Negative tests pass **only for identity verification failure**, not arbitrary errors.

### 18.4. Mock Servers Do Not Replace Real Transport Tests

Mocking at the `RestClient`/`WebClient` layer proves error mapping or retry classification; it **does not verify TLS handshakes**. TLS testing requires an HTTPS test server/real SSL provider, test certificates, and real request hostnames.

For `WebClient`, test default config, custom `secure(spec -> ...)`, and any custom `SslProvider` used by the app—proving hostname verification is truly active in the custom provider case.

## 19. Safe Configuration in CI and Dev Environments

A solid testing strategy:

1. Generate a **test CA** in a controlled fixture.
2. Issue test server certificates whose SAN matches the test server hostname.
3. Store only the CA public cert in test truststores; guard test private keys/keystores under CI permissions.
4. Scope test truststores **strictly** to test HTTP clients.
5. Issue an additional certificate from the same CA with a **wrong SAN**.
6. Write positive/negative tests covering actual JDK, `RestClient`, and `WebClient` transports.
7. Never enable trust-all or skip hostname checks in CI to "reduce flakiness."
8. Never use production credentials in tests.
9. Clean up SSL contexts, clients, and connection pools properly across lifecycles.
10. Verify container/image builds carry no insecure flags or out-of-scope test CAs.

If tests fail after certificate rotation, fix fixtures or certificate issuance per policy—never disable negative tests.

### 19.1. Separate Network Reliability Tests from TLS Security Tests

To test timeouts and retries, test servers must present **valid, trusted certificates in the test environment**. If TLS deliberately fails during a timeout test, the client aborts before reaching response timeouts and measures the wrong phase.

- TLS tests: deliberately bad cert/SAN/chain/mTLS.
- Connect timeout tests: block TCP connection establishment.
- TLS handshake timeout tests: server accepts TCP and stalls handshake.
- Response timeout tests: TLS completes, request sent, server delays headers/body.
- Pool acquire timeout tests: exhaust all pool slots.
- HTTP status tests: TLS completes and server returns 4xx/5xx.

**Never accept TCP, sleep, and claim you tested connect timeout.**

## 20. Trust/Certificate Lifecycle Management and Multi-Environment Config

Keeping TLS secure over time requires an operational process rather than manual firefighting on expiration.

### 20.1. Certificate Inventory

Per downstream:

| Attribute | Example |
|---|---|
| Logical service | `inventory` |
| Origin HTTPS name | `inventory.example.com` |
| Port/route | `443` via approved proxy |
| Certificate issuer | Approved enterprise/public CA |
| Expected SAN | `inventory.example.com` |
| Truststore/bundle | `inventory` PKCS12 |
| mTLS client identity | None or `payment-client` |
| Cert expiry owner | Platform/Security team |
| Rotation timeline | Per organizational policy |
| Test route | Direct/proxied production-like |
| Failure metrics | `TLS_TRUST`/`TLS_HOSTNAME` |

Never store private keys in the inventory table. Even public cert/issuer inventories merit appropriate read controls.

### 20.2. Safe Rotation

1. Track expiration dates for active certificates and CAs.
2. When changing CAs, distribute new trust anchors ahead of cutover within approved windows.
3. Issue new certificates with accurate SANs, EKU, and full chain.
4. Update servers/proxies and verify full chains.
5. Reload/recreate SSL contexts or HTTP clients via supported mechanisms.
6. Force fresh handshakes to verify the change instead of watching reused pooled connections.
7. Monitor TLS failures, origin HTTP latency, and retry amplification.
8. Remove old trust anchors once approved rather than keeping them indefinitely.

Distinguish leaf certificate rotation from CA rotation—their impact on truststores and cutovers differs.

### 20.3. Secrets and Truststores in Containers

- Mount truststores/keystores via volumes or secret managers; never commit private keys.
- Verify file permissions and ownership.
- Avoid putting passwords in CLI args or logged configs.
- Never copy an entire developer workstation `cacerts` into production.
- Pin supported runtime/JDK versions per lifecycle.
- Initialize HTTP clients **after** TLS configurations load.
- Define reload policy: never assume overwriting a truststore file refreshes existing `SSLContext` instances automatically.

## 21. Combined Scenario: `OrderService` Calling Inventory, Pricing, and Payment

In a Spring Boot 3.3 application:

- **Inventory:** HTTPS via corporate HTTP proxy, possibly with TLS inspection.
- **Pricing:** Direct HTTPS with a public CA.
- **Payment:** End-to-end mTLS, side-effecting POST with idempotency key.

One deployment day produces:

```text
Inventory:
    SSLHandshakeException: PKIX path building failed

Pricing:
    HTTP 503 Service Unavailable, Retry-After: 1

Payment:
    SSLHandshakeException: certificate_required
```

**Accurate analysis:**

1. **Inventory:** inspect proxy route/inspection, cert chain, SAN, and the JVM's inventory truststore. If an approved enterprise CA is missing from Inventory's truststore, add that specific CA per policy. Never trust-all.
2. **Pricing:** TLS already succeeded and HTTP 503 arrived. GET may retry per policy (`Retry-After` + jitter + max attempts + deadline). Never modify truststores to fix HTTP 503.
3. **Payment:** TLS peer requires a client certificate; inspect client keypair/mTLS identity and exact TLS hop. Never disable server certificate verification to "push through the handshake."
4. If Payment POST was sent on an earlier attempt whose response was lost, outcome may be `UNKNOWN`; reconcile via idempotency rather than blindly retrying a new transaction.

```mermaid
flowchart TB
    O["OrderService"] --> I["Inventory RestClient"]
    O --> P["Pricing JDK HttpClient"]
    O --> M["Payment WebClient / RestClient"]
    I --> IT["Approved enterprise trust bundle + proxy"]
    P --> PT["Public CA trust + direct TLS"]
    M --> MT["mTLS client identity + server trust/hostname"]
    IT --> IA["Inventory API"]
    PT --> PA["Pricing API"]
    MT --> MA["Payment API"]
    O -.-> OBS["Error taxonomy + safe observability"]
```

**Never apply a global "disable SSL validation" flag to fix all three services.** Each adapter carries its own trust policy, hostname, proxy route, and identity.

## 22. Outbound HTTP Client Security Review Checklist

- [ ] All outbound HTTPS clients **verify certificate chains** against allowed trust anchors.
- [ ] Every client **verifies hostname/SAN** matching the target URL.
- [ ] Zero trust-all trust managers, insecure trust manager factories, or no-op hostname verifiers.
- [ ] Zero JVM/system flags disabling hostname verification.
- [ ] Zero automatic HTTPS → HTTP downgrades when TLS fails.
- [ ] URL/hostname/SNI and proxy `CONNECT` targets match contract.
- [ ] Internal CAs are formally approved; no certificates imported from unverified sources.
- [ ] Truststores/SSL bundles scoped per downstream where isolation is needed.
- [ ] mTLS client keystores and server truststores kept distinct.
- [ ] TLS inspection/proxy bypasses confirmed with Security/Network teams.
- [ ] Spring Boot 3.3 `RestClientSsl` applied cleanly without losing timeouts/pools/proxy factories.
- [ ] Custom Reactor Netty `SslProvider`s preserve hostname verification.
- [ ] All JWT/OAuth bearer tokens and proxy credentials excluded from logs.
- [ ] Error classifier separates TLS, proxy, DNS/TCP, timeouts, and HTTP statuses.
- [ ] Retries never loop endlessly on PKIX/hostname mismatches.
- [ ] Side-effecting POST outcomes protected by idempotency/reconciliation.
- [ ] Certificate expiry/rotation has assigned owners and alerts.
- [ ] CI includes positive tests for trusted certs with valid SANs.
- [ ] CI includes negative tests for untrusted CAs and trusted CAs with wrong SANs.
- [ ] TLS tests run against **real HTTP clients/transports**, not method mocks alone.
- [ ] Zero test CAs/truststores or insecure flags leak into production outside policy.

## 23. Common Mistakes and Proper Fixes

| Mistake | Consequence | Proper Solution |
|---|---|---|
| Seeing `SSLHandshakeException` and using trust-all | Eliminates server authentication | Inspect cause chain/trust/hostname |
| PKIX → importing every cert encountered | Overly broad trust boundary | Trust only approved CAs/chains |
| Wrong SAN → always-true hostname verifier | Accepts wrong-identity peer | Fix URL/SAN/SNI |
| Calling by IP and disabling verification | Drops origin identification | Use valid DNS host or IP SAN |
| Sharing one global truststore across all routes | Expands CA trust scope | Scope per client/downstream |
| Treating `curl --insecure` as proof | Skips negative TLS checks | Use verified route and proper CA |
| Assuming custom `SSLContext` alone verifies SAN | Transport may omit hostname checks | Negative hostname test |
| Reactor Netty custom `SslProvider` missing hostname configurer | SAN may go unchecked | Use `secure(spec)` or hostname configurer |
| Ignoring `RestClientSsl` replacing the factory | Drops pool/proxy/timeout settings | Test after applying bundle |
| Copying insecure dev settings to production | Security vulnerability | Config audit + CI gating |
| Undocumented TLS inspection | Misinterprets peer certificate | Approve CA/bypass per route |
| Logging proxy passwords and tokens while debugging | Secret exposure | Redaction/security logging |
| Retrying `SSLHandshakeException` repeatedly | Wastes resources, hides root error | Fail closed and fix certificate |
| HTTP 503 → changing truststore | Fixes wrong layer | HTTP retry/status analysis |
| Payment mTLS fails → disabling server verification | Breaks trust boundary | Fix client identity/cert chain |
| Rotating without testing fresh handshakes | Hidden failure until pool reconnects | Force new connection test |
| Testing only "happy path" certificates | Trust-all can slip past unnoticed | Add untrusted-CA + wrong-SAN tests |
| Valid cert yet wrong hostname | Misrouted redirect/DNS/SNI | Verify exact origin identity |

## 24. Self-Check Questions

1. How do certificate chain validation and hostname verification answer two different questions?
2. Why does HTTPS encryption alone not prove you are connected to the right server?
3. Why is a trust-all trust manager a security flaw rather than a PKIX fix?
4. What protection is lost when a hostname verifier always returns `true`?
5. Is a certificate signed by a trusted CA whose SAN does not match the URL valid for the request?
6. Why should certificate CN/Subject never replace SAN via hand-rolled hostname matching?
7. How does SNI differ from hostname verification?
8. When calling an IP literal, which SAN type does the certificate require?
9. Does a wildcard certificate match arbitrary subdomain depths?
10. Why does browser/`curl` success not prove the JVM truststore is right?
11. Upon encountering `PKIX path building failed`, which chains, issuers, and truststores must be inspected?
12. How can a missing intermediate cert cause different clients to react differently?
13. Why should you never randomly import a leaf cert into every truststore?
14. How does a truststore differ from a client keystore in mTLS?
15. Does an mTLS client certificate replace verifying the server's certificate?
16. Does `SSLHandshakeException` always mean an expired certificate?
17. Does an HTTP `CONNECT` proxy tunnel occur before the origin TLS handshake in standard tunneling?
18. Under proxy TLS inspection, which CA signs the certificate the client receives?
19. Should TLS inspection be bypassed for mTLS Payment when the contract requires end-to-end identity?
20. How does HTTP 407 differ from HTTP 401 and TLS PKIX?
21. How do HTTP 503 and `HttpTimeoutException` differ?
22. Why should PKIX/hostname mismatches never be retried like HTTP 503?
23. In JDK `HttpClient`, how do you configure a controlled truststore without trust-all?
24. When supplying a custom `SSLContext`, are default trust roots automatically preserved?
25. How can Spring Boot 3.3's `RestClientSsl.fromBundle("inventory")` affect prior request factory settings?
26. In Reactor Netty, how do `secure(spec -> ...)` and `secure(SslProvider)` differ regarding hostname verification?
27. Why is a negative test with a trusted CA and wrong SAN necessary?
28. Does an `IOException` from TCP connection refused prove hostname verification works?
29. How do you test certificate rotation on a connection pool reusing connections?
30. Why should truststore passwords never appear on command lines or in logs?
31. If a Payment POST times out after sending, does the client know for sure the remote did not commit?
32. Which metrics/log fields separate TLS trust failures, proxy 407, and HTTP 503?
33. Should a global JVM flag ever be used to disable hostname verification across all clients?
34. Why must a production SSL security review check each transport rather than only `application.yml`?
35. If a test accessing a wrong-SAN cert passes, what action must be taken?

## 25. References for Java 21 and Spring Boot 3.3

- **RFC 5280 — PKIX certificate path validation:** [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280), certificate chains, CAs, validity, key usage, and X.509 policies.
- **RFC 6125 — Service Identity:** [RFC 6125](https://www.rfc-editor.org/rfc/rfc6125), service identity verification concepts; align implementation with updated standards enforced by TLS clients.
- **RFC 8446 — TLS 1.3:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446), TLS handshakes and peer authentication.
- **Java SE 21 API:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html), [TrustManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html).
- **Java 21 Networking System Properties:** [Oracle Java 21 developer guide](https://docs.oracle.com/en/java/javase/21/core/java-core-libraries-developer-guide.pdf), explicitly documenting that internal options disabling hostname verification are for testing only, not production.
- **Spring Boot 3.3:** [RestClientSsl Javadoc](https://docs.spring.io/spring-boot/3.3/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html), applying `fromBundle(...)` and request factory notes.
- **Spring Boot 3.3:** [SSL Bundles documentation](https://docs.spring.io/spring-boot/3.3/reference/features/ssl.html), environment-based truststore/keystore configuration.
- **Reactor Netty 1.1:** [HttpClient Javadoc](https://docs.spring.io/projectreactor/reactor-netty/docs/current/api/reactor/netty/http/client/HttpClient.html), hostname verification notes across `secure(...)` overloads.
- **Reactor Netty 1.1:** [HttpClientSecurityUtils](https://projectreactor.io/docs/netty/1.1.28/api/reactor/netty/http/client/HttpClientSecurityUtils.html), `HOSTNAME_VERIFICATION_CONFIGURER` for custom providers.
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), `RestClient`/`WebClient` and error handling.

Examples here use Java 21/Spring Boot 3.3 context. Before deploying, verify exact dependency versions and your organization's TLS/PKI policies; never copy SSL snippets blindly across different library versions.

**Key Takeaway:** **Never disable certificate or hostname verification to fix HTTPS errors.** Certificate path validation answers "was this peer issued a certificate under an approved trust policy?"; hostname verification answers "does this certificate belong to the exact host I intended to call?". When connections fail, diagnose DNS, proxies, TLS trust, SAN/SNI, mTLS, timeouts, and HTTP statuses at the right layer; fix certificates, CAs, routes, or hostnames rather than using trust-all or insecure hostname verifiers. Configure JDK `HttpClient`, Spring SSL bundles, and Reactor Netty with clear trust scopes; protect secrets, retry only eligible errors, monitor certificate rotations, and require negative tests for **untrusted CAs** and **trusted CAs with wrong SANs**. An HTTP client is truly reliable only when it **refuses connections to invalid identities**, not when it "connects at any cost."
