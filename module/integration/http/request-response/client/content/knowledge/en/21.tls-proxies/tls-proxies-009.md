# Certificate Rotation and Truststore Updates in Operations

An HTTP client calling `https://api.partner.example` works fine at 08:00. At 09:00, the partner swaps its TLS certificate; requests opening new connections begin failing with `SSLHandshakeException: PKIX path building failed`, while requests on existing HTTP/2 connections keep returning `200 OK`. When operations restarts the service, errors erupt across every instance because all connections must perform fresh TLS handshakes. This is not merely an "expired certificate" incident: it may be a **changed CA chain**, **un-updated truststore**, **wrong SNI/hostname**, or **`SSLContext`/connection pool not rotated cleanly through its lifecycle**.

This lesson belongs to the **TLS and Proxies** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: designing reliable HTTP clients from URIs, headers, HTTP methods, responses, and authentication to timeouts, retries, connection management, and observability. Its goal is orchestrating **TLS certificate rotation** and **truststore updates** for JDK `HttpClient` and Spring `RestClient`/`WebClient`, in both direct and proxied flows, without disabling certificate checks or disrupting in-flight requests.

> **Operational Principle:** When changing a **CA/trust anchor**, distribute the new trust to clients **before** the server switches to the new certificate chain; maintain a controlled overlap window; verify with **fresh TLS handshakes**; and remove the old trust only after every dependent client/connection has converged. **Replacing a truststore file on disk does not guarantee existing `SSLContext`s or open sockets update automatically.**

`*.example` domains, certificates, paths, and validity dates in this lesson are illustrative data. Never use `trustAll`, `insecureSkipVerify`, or disabled hostname verification in production.

## 1. Distinguishing Leaf Certificate, Certificate Chain, Trust Anchor, and Private Key

TLS authenticates servers using an X.509 certificate chain. A partner connection might involve:

```text
Client calls https://api.partner.example:443
             |
             v
Server presents:
  Leaf certificate: SAN=DNS:api.partner.example
             |
             v
  Issuing intermediate CA: Partner Issuing CA 2026
             |
             v
Client builds and verifies certification path to:
  Trust anchor: Partner Root CA
  (trusted by client via truststore or trust manager)
```

Keep these distinct:

| Component | What is it used for? | Where does it normally live? |
| --- | --- | --- |
| **Leaf/server certificate** | Binds the server's public key to DNS names/IPs and usage scope | Presented by server or TLS terminator during handshake |
| **Intermediate CA** | Signs leaf or subordinate CAs; bridges path to trust anchor | Usually sent in server chain; sometimes cached by clients |
| **Root CA/trust anchor** | Starting trust root for certificate path validation | JVM/client/OS truststore or trust manager |
| **Server private key** | Proves server possesses key matching leaf public key | HSM/secret manager/server keystore; **never** in client truststore |
| **Truststore** | Holds CAs/certificates allowed as trust anchors per policy | PKCS12, JKS, PEM bundle, or dedicated trust config |
| **Keystore holding private key** | Holds certificate and private key of the authenticating entity | Server keystore; for mTLS, **client keystore** |
| **SSLContext/trust manager** | Governs handshakes, picks trust anchors, runs verification | Instance initialized inside the HTTP client process |

Having a valid certificate in a truststore is not enough to trust a server. The client must also verify **the signature chain, time validity, CA/basic constraints, key usage, algorithms, and hostname via SAN** per active TLS policy. For example, a leaf with SAN `api.billing.example` on a request to `api.partner.example` must still be rejected even if both share the same root CA.

RFC 5280 defines building and validating a certification path. The trust anchor is the **trusted input** to the algorithm; a root CA may be supplied as a self-signed certificate, while HTTPS hostname identity verification is an additional step under HTTPS/JSSE rules.

### Replacing a Leaf Differs from Replacing a CA

- **Leaf renewed under the same trusted CA chain:** typically **no client truststore change needed**; the server must present the right chain, matching SAN, and valid dates.
- **Intermediate changed while still chaining to a trusted root:** clients may not need a new root, yet the server must deliver the right intermediate; test real path building.
- **Root/trust anchor changed to a new CA:** all affected clients must **trust the new root before cutover**, otherwise new handshakes fail.
- **Switching from a private CA to a public CA:** confirm whether the client's truststore includes the needed public roots; a private-CA-only custom truststore may **lack** public roots.
- **Changing public key or public-key pin:** beyond CA paths, apps enforcing certificate/public-key pinning must deploy the new pin and backup pin **before** key rotation.

Never blindly import a server leaf into a truststore as a default fix for a missing intermediate. Doing so creates implicit pinning that breaks on future rotations; prefer fixing the **server certificate chain** or managing approved CA trust anchors.

## 2. Keystore and Truststore: Who Authenticates Whom?

In ordinary HTTPS, the HTTP client authenticates the **server certificate**:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTPS server
    C->>S: TLS ClientHello, SNI=api.partner.example
    S-->>C: Certificate chain + handshake messages
    Note over C: TrustManager verifies chain,<br/>validity, policy, and hostname
    C->>S: Complete handshake if valid
    C->>S: GET /v1/status
    S-->>C: HTTP response
```

This diagram is conceptual; exact messages differ between TLS 1.2 and 1.3. Handshakes do not all take the same round trips, and TLS sessions can use resumption.

In **mutual TLS (mTLS)**, the server also requires the client to present a client certificate:

| Flow | Who presents certificate | Who checks | Source of material |
| --- | --- | --- | --- |
| Server authentication | HTTPS server/proxy | HTTP client | Server keystore + client truststore |
| Client authentication (mTLS) | HTTP client | Server/proxy | Client keystore + server truststore for **client CA** |
| TLS between reverse proxy and backend | Backend or proxy per direction | Counterparty peer | Dedicated trust/keystore per leg |
| HTTPS to the proxy itself | HTTPS proxy | HTTP client | Trust policy for **proxy TLS** |
| TLS behind HTTP CONNECT | API server behind tunnel | HTTP client | Trust policy for **API server**, not automatically proxy CA |

**Never conflate the two tasks:** rotating a **client certificate and private key** updates the keystore/key manager, whereas rotating a **server CA** updates the truststore/trust manager. With mTLS, coordinate with the **far side** verifying the client certificate. If the server does not yet trust the new client CA, updating only the client keystore breaks handshakes.

A PKCS12 password protects the store at rest, **without replacing** secret management/HSMs, file permissions, or access controls. Public CA certificates are not secrets; private keys and client secrets are highly sensitive.

## 3. Timeline: Why Do Old Connections Keep Working After a TLS Certificate Changes?

TLS certificate chains are exchanged and verified when establishing **a TLS connection/session** during the handshake. HTTP/1.1 keep-alive or HTTP/2 connections can reuse that connection for many requests after the server certificate changes. Updating a certificate file **does not retroactively re-verify open sockets**.

```text
08:00  Client truststore trusts Root A.
08:01  Opens TCP/TLS to backend using Leaf-A -> Root A; handshake OK.
08:05  Reuses HTTP/2 connection; GET keeps succeeding.
09:00  Backend switches to Leaf-B -> Root B, yet client does not trust Root B.
09:01  Requests reusing the 08:01 connection can still succeed.
09:02  Old socket closes; new TLS connection -> PKIX failure.
09:05  Some instances fail while others succeed due to different pools.
```

Thus **TLS certificate rotation ≠ connection rotation**. Watch multiple clocks:

- **Certificate validity:** `notBefore`/`notAfter` of leaf/intermediate and chain policy.
- **Truststore rollout:** when new trust reaches every instance.
- **`SSLContext` creation/reload:** when the process starts using new trust managers.
- **Connection max lifetime/idle eviction:** when old connections are replaced by fresh ones.
- **TLS session resumption:** sometimes abbreviates full handshakes; inspect actual policy when verifying certificate rotation.
- **Proxy/LB drain:** when the old TLS endpoint stops taking new connections and closes active ones.

**A successful GET on a running client does not prove the new truststore works.** During canarying, force a **new connection/TLS handshake using the new client/pool against the target hostname and SNI**, while monitoring graceful draining of old connections.

## 4. Zero-Downtime CA Rotation Strategy: Trust First, Server Second

When a partner migrates from **Root A** to **Root B** with an operational overlap window, follow *expand → switch → contract*:

```mermaid
flowchart TD
    A["1. Collect new chain and verify CA source"] --> B["2. Build A+B trust bundle"]
    B --> C["3. Roll out A+B to all HTTP clients"]
    C --> D["4. Initialize new SSLContext/pool and test handshake to B"]
    D --> E{"All clients trust B?"}
    E -->|No| C
    E -->|Yes| F["5. Switch server/LB to cert chain B"]
    F --> G["6. Monitor TLS handshakes, 4xx/5xx, and connection drain"]
    G --> H{"Converged and past rollback window?"}
    H -->|No| G
    H -->|Yes| I["7. Remove Root A if no dependencies remain; roll out trust B"]
```

| Phase | Client trust | Server chain | Expected outcome |
| --- | --- | --- | --- |
| Before change | A | A | Normal traffic |
| Expand trust | **A + B** | A | Existing and new connections to A work |
| Canary | A + B | B on test endpoint | Can open **new handshake** to B |
| Switch | A + B | B | New traffic and draining old traffic succeed |
| Contract | B (once A unused) | B | Narrow trust after confirming zero remaining A dependencies |

The overlap window **is not derived from DNS TTL**. It must span rollout to all instances, remaining connection lifetimes, session resumption policy, rollback windows, and low-traffic consumers. Account for offline instances or nightly batch jobs in your inventory.

**Compromised CAs require different handling:** never keep trusting a compromised CA merely for zero downtime. When security demands immediate revocation, accept and coordinate controlled disruption; isolate credentials/routes and deploy fresh trust per incident response rather than leaving open-ended overlap.

### Preparing the New CA Chain Before Cutover

The partner should supply or confirm:

1. DNS names/SANs served, target ports, and TLS termination points.
2. New leaf certificate, intermediates, and CA chain via an **authenticated channel**.
3. SHA-256/SPKI fingerprints verified via an independent source for internal distribution.
4. Cutover time when cert B starts serving, dual-chain/rollback window (if any), and retirement time of cert A.
5. Any changes to private keys, key algorithms, TLS versions/cipher suites, SNI, or mTLS policy.
6. Scope across production, staging, proxies, regions/Availability Zones; which clients need trust updates.
7. Escalation channels and ownership if handshake failures spike.

Never fetch a CA certificate from an unverified URL and add it to the truststore simply because an HTTP client threw a PKIX error. That turns a connectivity error into an uncontrolled expansion of trust.

## 5. Preparing a PKCS12 Truststore with Both Old and New CAs

The JDK includes `keytool` to inspect and import X.509 certificates. Change-controlled workflows should produce a **versioned truststore**, verify its contents, and distribute it via approved config/secret channels. Never edit `$JAVA_HOME/lib/security/cacerts` directly inside a running image: edits are hard to reproduce, wiped by JDK upgrades, and affect every HTTP client in the process.

Linux/Unix shell example assuming:

- `/etc/myapp/tls/partner-v1.p12` already holds **Root A**.
- `/run/approved-ca/partner-root-b.pem` is **Root B verified via a trusted source**.
- The truststore password is supplied via secure input (never written inline in commands).

```bash
# Work on a VERSIONED copy; never overwrite the production store in place.
cp /etc/myapp/tls/partner-v1.p12 \
   /etc/myapp/tls/partner-v2.p12

# Inspect Root B approved by an authorized party.
keytool -printcert \
  -file /run/approved-ca/partner-root-b.pem \
  -v

# Import Root B additionally (without removing Root A).
# keytool prompts for password and trust confirmation; DO NOT use -noprompt
# for unverified certificate sources.
keytool -importcert \
  -alias partner-root-b-2026 \
  -file /run/approved-ca/partner-root-b.pem \
  -keystore /etc/myapp/tls/partner-v2.p12 \
  -storetype PKCS12

# Verify both CA A + B exist in the store after import.
keytool -list -v \
  -keystore /etc/myapp/tls/partner-v2.p12 \
  -storetype PKCS12
```

Before approval, compare the **SHA-256 fingerprint** and subject/issuer/SKI/AKI of the new certificate against the fingerprint exchanged over an **independent, authenticated** channel. Never trust `CN` or filename alone. Confirm it is a policy-compliant CA, not a random leaf or a CA pulled from an unverified endpoint.

A truststore containing only Root A + Root B **does not automatically include** Java's default public roots. If the client also calls public HTTPS services, use **per-dependency trust policies** or controlled anchor merging; never silently replace all default roots and break other services. Conversely, adding an internal CA to the JVM-wide truststore **expands trust** to other origins and requires risk review.

### Secure Passwords, Permissions, and Versioning

- Use secret injection, password prompts, or file descriptors supported by your platform. Avoid `-storepass ...` on the command line where it enters shell history/process lists.
- Restrict file permissions (e.g., process owner, mode `0600` where suitable) and distribute via immutable artifacts/secrets.
- Build and validate `partner-v2.p12` completely before swapping config/symlinks or deploying; never let an HTTP client read a partially written file.
- Record manifests/checksums, certificate fingerprints, issuance dates, approvers, and rollback versions; never store private keys in source repos.
- If Kubernetes Secrets mount via symlinks, understand volume update timing and app reload semantics; file swaps do not recreate `SSLContext`s by themselves.
- If trust uses a PEM bundle for Netty, concatenate **only permitted CAs** and never include private keys by mistake.

### Checking the Chain Over the Network

```bash
# Live path with proper SNI/hostname. Result uses the local machine's
# OpenSSL trust store, NOT JSSE's default truststore.
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -showcerts </dev/null

# Test chain/hostname against an approved standalone CA PEM file.
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -verify_return_error \
  -verify_hostname api.partner.example \
  -CAfile /etc/myapp/tls/partner-approved-roots.pem </dev/null
```

Never assume Java trusts the new certificate just because `openssl s_client` exited 0: OpenSSL may use a **different CAfile**, TLS provider, or proxy route than the JVM. Conversely, if the server omits an intermediate, `verify error` logs signal you should check **the server-sent chain** before importing extra trust anchors.

## 6. JSSE: Truststore Loaded into `SSLContext` at Initialization

JDK `HttpClient` can use a dedicated `SSLContext` per dependency. This Java 17+ pattern loads a PKCS12 store, initializes `TrustManagerFactory`, and builds an HTTP client with the new context:

```java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerHttpClientFactory {

    public static HttpClient create(
            Path truststorePath, char[] truststorePassword)
            throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(truststorePath)) {
            truststore.load(input, truststorePassword);
        }

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(truststore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(null, trustManagers.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

The example passes `null` for key managers because it performs **server authentication only**. If the partner requires mTLS, supply key managers from a **client keystore** (see section 9). Java `HttpClient` performs hostname verification under safe defaults; **never** modify internal properties to disable endpoint identification.

Operational caveats:

- `truststore.load(...)` and `TrustManagerFactory.init(...)` snapshot contents **at creation time**. Subsequent `.p12` edits on disk do not update running trust managers.
- A new `SSLContext` does not alter the `SSLContext` held by an older `HttpClient`.
- Open TCP/TLS connections can continue using old sessions; testing new trust requires opening a **fresh TLS handshake**.
- `HttpClient` manages connections internally; creating a fresh client for the new trust generation avoids sharing the old pool, while the old client must be **drained and released** per JDK API support.
- Already-established connections are not terminated automatically when new trust drops a CA; security incidents require explicit connection termination / closing the old client.

### What Limits Does `javax.net.ssl.trustStore` Have?

You can configure the default JSSE truststore at **JVM startup**:

```text
-Djavax.net.ssl.trustStore=/etc/myapp/tls/partner-v2.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Supply the password via appropriate secret mechanisms rather than exposing it in process args. Setting the default truststore can affect **multiple libraries** in the process, not just calls to the Partner API. Pointing to a missing truststore file can yield an invalid/empty store under JSSE **without guaranteed fallback** to `cacerts`; never assume the JVM quietly reverts to public CA roots.

Once the default `SSLContext` initializes, mutating system properties **after startup** is not a reliable hot-reload mechanism. Prefer dedicated `SSLContext`/connectors, or controlled restarts/rolling deployments when live reload is unverified.

### Why Never Use a Trust-All TrustManager?

```java
// Anti-pattern: NEVER use in production.
// A TrustManager that "accepts everything" accepts invalid chains too.
// Disabling hostname verification makes MITM even easier.
```

A trust-all trust manager turns TLS into **unauthenticated encryption**. Access tokens, client secrets, and financial payloads can be intercepted by an active attacker. Fix the root cause—truststore, chain, SAN/SNI, clock, or proxy—never "restore uptime" by disabling security checks.

## 7. Spring `RestClient`: Scoping `SSLContext`/SSL Bundles per Dependency

Spring `RestClient` and `RestTemplate` are HTTP client abstractions; they delegate certificate validation to their `ClientHttpRequestFactory` and underlying HTTP transport (JDK, Apache HttpClient 5, etc.).

Example using the JDK factory from section 6:

```java
import java.nio.file.Path;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

final class PartnerRestClientFactory {
    static RestClient fromTruststore(
            Path truststore, char[] password) throws Exception {

        var jdk = PartnerHttpClientFactory.create(
                truststore, password);

        return RestClient.builder()
                .baseUrl("https://api.partner.example")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }
}
```

Each HTTP client can hold its own truststore per provider and approved origin. Reuse `RestClient`/transports over the configuration's lifetime instead of allocating a new pool **per request**. When upgrading truststores, build the new client, **atomically switch new requests** to the new client, and let the old client finish in-flight requests (or abort urgently per policy).

Spring Boot offers **SSL bundles** for named trust/keystores. Example PEM truststore:

```yaml
spring:
  ssl:
    bundle:
      pem:
        partner-client:
          truststore:
            certificate: "file:/etc/myapp/tls/partner-roots.pem"
```

Boot exposes `SslBundles`/`SslBundle` to retrieve trust managers/`SSLContext`, and releases supporting `RestClientSsl` can wire a bundle into `RestClient.Builder`. **Exact `RestClientSsl` API/packages vary across Boot releases**, so this snippet highlights the config shape; consult docs for your Boot version when wiring.

### SSL Bundle Reload Does Not Mean All Outbound Clients Hot-Reload

Spring Boot docs describe `spring.ssl.bundle.pem.<name>.reload-on-update=true` for **reload-capable consumers**, naming embedded web servers like Tomcat/Netty as compatible consumers. Therefore:

- **Do not assume** `RestClient`, `WebClient`, Apache HttpClient, or an `SSLContext` already created from `SslBundle` automatically swaps trust managers on file change.
- For outbound HTTP clients, build an explicit **rebuild/replacement hook on update events or rolling restarts** unless live reload is proven for that transport.
- Even when a server reloads a bundle, **already-open TLS connections** do not re-handshake.
- Monitor the bundle revision held by the **active client instance**, not just the file on disk.

If using Spring Boot Config/Secrets dynamic reload or custom watchers, verify a **fresh handshake** occurs after file updates and maintain a strategy to drain/close old connections. Never treat "file watcher fired" as proof TLS trust switched.

## 8. Spring `WebClient`/Reactor Netty: SSL Context and Pool Share Lifecycle

Spring `WebClient` commonly uses Reactor Netty. Netty has its own SSL provider, sometimes using native OpenSSL rather than JSSE; **JVM security properties do not necessarily govern a Netty-built trust manager**.

Example configuring `WebClient` to trust a Partner PEM bundle via `io.netty.handler.ssl.SslContextBuilder`:

```java
import java.io.File;
import java.time.Duration;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

final class PartnerReactiveHttpClientFactory {
    static WebClient create(File approvedCaPem) throws Exception {
        SslContext ssl = SslContextBuilder.forClient()
                .trustManager(approvedCaPem)
                .build();

        ConnectionProvider pool =
                ConnectionProvider.builder("partner-tls-v2")
                        .maxConnections(40)
                        .maxIdleTime(Duration.ofSeconds(30))
                        .maxLifeTime(Duration.ofMinutes(5))
                        .pendingAcquireTimeout(Duration.ofSeconds(1))
                        .build();

        HttpClient netty = HttpClient.create(pool)
                .secure(spec -> spec.sslContext(ssl)
                        .handshakeTimeout(Duration.ofSeconds(5)))
                .responseTimeout(Duration.ofSeconds(10));

        return WebClient.builder()
                .baseUrl("https://api.partner.example")
                .clientConnector(new ReactorClientHttpConnector(netty))
                .build();
    }
}
```

Timeout/pool values are illustrative and must match real SLAs. `trustManager(approvedCaPem)` supplies trust anchors from the PEM file **without adding default public CA roots**. If both Root A and Root B are needed, the PEM bundle must include all approved CAs. If it contains only Root B before cutover while the server still presents A, the client breaks immediately.

When rotating:

1. Load the **verified** PEM and build a new `SslContext`.
2. Create a new connector/`HttpClient` with a pool/resources designed **not to reuse old-generation TLS connections**.
3. Shift new requests to the new client version in a thread-safe manner.
4. Drain in-flight requests on the old client and dispose its pool/SSL resources cleanly; never close a pool mid-request.
5. Test fresh handshakes, checking hostname/TLS version/cert chain and metrics.

**Never call `maxLifeTime(Duration...)` expecting the truststore to reload.** Max lifetime governs connection reuse, not replacing an already-loaded `SslContext`. Reactor Netty connection providers and event loops can be app-shared; when swapping pools during rotation, manage lifecycle explicitly to prevent pool leaks.

### TLS Errors Can Surface After a Quiet Period

A client holding a long-lived pool may keep using TLS sessions completed before certificate cutover. After an idle timeout or server drain reconnect, new requests can suddenly fail handshakes together. During canarying, force a **new connection**, test both HTTP/1.1 and HTTP/2 if production uses both, and match the real proxy route and DNS target.

## 9. Rotating Client Certificates for mTLS: Keystore and Server Must Update Together

In mTLS, the HTTP client both **verifies the server** and **presents its own certificate** when requested. Rotating client certificates typically updates the certificate, private key, and sometimes the **client issuing CA**.

```mermaid
sequenceDiagram
    participant C as HTTP client (client cert)
    participant S as API server (server cert)
    C->>S: ClientHello + SNI
    S-->>C: Server certificate chain + request client auth
    Note over C: Verify server CA/truststore and hostname
    C->>S: Client certificate chain + proof of private key
    Note over S: Verify client CA, identity, policy/ACL
    S-->>C: Handshake succeeds or TLS alert
    C->>S: HTTP request if permitted
```

Separate the two lifecycles:

| Change | What must the HTTP client update? | What must the API server update? |
| --- | --- | --- |
| API server leaf renewed under same CA | Usually no truststore edit; test handshake | Swap server key/certificate/chain |
| API server moves Root A → Root B | Client truststore A+B pre-cutover, then B | Present server chain B |
| Client certificate renewed under same CA | Reload client keystore + key managers | Usually no client CA change; test ACL |
| Client moves issuing CA X → Y | New client key/cert/chain | Server **trusts CA Y first** before client cutover |
| Both sides change CAs | Coordinated plan for both truststore and keystore | Both sides overlap trust anchors in proper order |

Java example loading PKCS12 **client keystore** and PKCS12 **server truststore**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MtlsContexts {
    static KeyStore loadPkcs12(Path path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream stream = Files.newInputStream(path)) {
            store.load(stream, password);
        }
        return store;
    }

    public static SSLContext create(
            Path clientKeyStorePath,
            char[] clientStorePassword,
            char[] privateKeyPassword,
            Path trustedServerCaStore,
            char[] trustStorePassword) throws Exception {

        KeyStore clientIdentity =
                loadPkcs12(clientKeyStorePath, clientStorePassword);
        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(clientIdentity, privateKeyPassword);

        KeyStore serverTrust =
                loadPkcs12(trustedServerCaStore, trustStorePassword);
        TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(serverTrust);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                keyManagers.getKeyManagers(),
                trustManagers.getTrustManagers(),
                new SecureRandom());
        return sslContext;
    }
}
```

Note that `clientKeyStorePath` holds the client's **private key and certificate chain**, while `trustedServerCaStore` holds CAs the client trusts for server authentication. The two passwords may differ; never embed literal passwords in source or command lines. `KeyManagerFactory` must select the right alias if a keystore contains multiple client identities; JSSE picks aliases based on `CertificateRequest`, so production must test actual alias/cert selection.

**Security invariant:** the server must map **client certificate identity → account/tenant/role**, rather than accepting any certificate signed by an internal CA. Never share one client key across all tenants assuming mTLS distinguishes accounts automatically.

### Revoked Client Certificate or Compromised Private Key

If a private key is compromised, prioritize **revoking permissions/connections and rotating keys immediately** per security incident procedures. Never keep an old certificate active for long just to keep clients running; combine identity revocation/blocking, CRL/OCSP where supported, and ACL controls. Planned overlap windows **do not apply indefinitely** during key compromise.

## 10. How Do Proxies Change the TLS Path?

Proxy topologies can cause you to inspect the **wrong certificate** or update the **wrong truststore**. Four common layouts:

### A. Direct HTTPS Connection

```text
HTTP client  -- TCP/TLS -->  api.partner.example
  validates server certificate for api.partner.example
```

The client trusts the API server's CA and verifies SAN `api.partner.example`. This is the baseline scenario from earlier sections.

### B. HTTP Proxy Using a CONNECT Tunnel

```text
HTTP client  -- HTTP CONNECT -->  proxy.corp.example:3128
                           |
                           +-- TCP tunnel --> api.partner.example:443
HTTP client  ===== end-to-end TLS through tunnel =====> api.partner.example
```

With **standard non-decrypting `CONNECT` tunneling**, the proxy relays bytes once the tunnel opens. The HTTP client must still verify **`api.partner.example`'s certificate**, not the proxy's certificate. Proxy authentication (e.g., HTTP `407`) happens at the proxy layer, separate from TLS server identity.

Example JDK `HttpClient` using an explicit HTTP proxy:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This snippet does not supply proxy credentials. If the proxy demands auth, configure an `Authenticator`/transport mechanism and verify `Proxy-Authorization` cannot leak to the origin. Never assume every Java HTTP client reads `HTTPS_PROXY` like `curl`.

### C. Corporate TLS Interception

An organization-authorized proxy may **intercept and decrypt TLS**: it terminates client TLS, mints a certificate for `api.partner.example` signed by an internal CA, and opens **another TLS leg** to the real API.

```text
Client -- TLS (cert signed by Corporate CA) --> Proxy
Proxy  -- TLS (cert signed by Partner CA)   --> Partner API
```

In this setup:

- The client sees a chain issued by the Corporate CA; it should trust the Corporate CA only under **approved policy**, never blindly adding "whichever CA makes requests pass."
- The proxy must verify the Partner's real certificate on the **upstream TLS leg** using the proxy's truststore.
- TLS endpoint identity, data visibility, and audit/compliance boundaries shift; this may be unsuitable for payment data or end-to-end mTLS.
- When the Corporate CA rotates, the client truststore overlaps **old + new Corporate CA**; when the Partner CA rotates, the **proxy's truststore** must also update if the proxy validates upstream.
- Never conclude the Partner's certificate is valid merely by inspecting the peer cert from the client: the peer cert may be proxy-generated.

Never deploy TLS interception to bypass security policies. If unexpected interception shows a Corporate CA issuer, verify with network/security teams—it could also signal a MITM requiring investigation.

### D. Reverse Proxy / Load Balancer Terminating TLS

```text
Client -- TLS 1 --> Public gateway/LB
                     |
                     +-- TLS 2 or HTTP --> Backend service
```

The client validates the **LB/gateway's TLS certificate** and does not necessarily see the backend certificate. Rotating a backend leaf does not require changing client truststores if the LB terminates TLS. If **re-encryption TLS 2** is enabled, the LB/mesh must trust the backend CA and verify the backend hostname. One rotation can span **multiple TLS legs** with separate owners and truststores.

| Model | TLS certificate seen by HTTP client | Who must update trust when target CA rotates |
| --- | --- | --- |
| Direct HTTPS | Origin server | HTTP client |
| Non-intercepting HTTP CONNECT | Origin server | HTTP client |
| TLS-intercepting proxy | Proxy-generated origin certificate | HTTP client for Corporate CA; proxy for Partner CA |
| Reverse proxy TLS termination | Gateway/LB certificate | HTTP client for gateway CA; gateway for upstream if TLS |
| Service mesh sidecar mTLS | Potentially sidecar identity; mesh-dependent | Mesh proxies/peers per trust domain and issuance |

If connecting to the proxy itself over HTTPS (HTTPS proxy), a separate **client → proxy TLS leg** exists prior to `CONNECT`; never confuse the CA verifying the proxy with the CA verifying the origin behind the tunnel.

## 11. Diagnosing TLS Failures by Handshake Step

| Symptom | Root likelihood | Proper check/remediation |
|---|---|---|
| `PKIX path building failed` | Client cannot build chain to trusted anchor | Check CA B in active SSLContext truststore and server intermediates |
| `unable to find valid certification path` | Missing CA/intermediate or wrong trust manager | Inspect peer chain, issuer/SKI/AKI, trust policy |
| `CertificateExpiredException` | Expired leaf/intermediate or skewed clock | Check `notAfter`, UTC clock, real chain |
| `CertificateNotYetValidException` | Before `notBefore` or clock skew | Check rollout timing and NTP |
| `No subject alternative DNS name matching ...` | URL hostname absent from SAN | Fix SAN/cert or use right hostname; never disable verification |
| `Received fatal alert: bad_certificate` | Peer rejected presented cert (often mTLS) | Inspect client cert/key/chain, EKU, CA, and server ACL |
| `Received fatal alert: unknown_ca` | Peer distrusts the other side's cert/CA | Inspect **peer's** truststore (possibly proxy/server), not just client |
| `handshake_failure` | Incompatible TLS version/cipher/algorithm policy or client cert | Compare protocol/cipher/SSL provider and cert policy |
| `trustAnchors parameter must be non-empty` | Empty truststore or failed file load | Check path, type, permissions, store entries |
| `SSLPeerUnverifiedException` | Could not verify peer identity/pinning | Inspect hostname/pinning and origin |
| HTTP `407 Proxy Authentication Required` | Proxy requires authentication | Check proxy config/auth; do not import random CAs |
| HTTP `401`/`403` after TLS succeeds | HTTP-layer authentication/authorization | Check Bearer/client identity/scopes; not a PKIX error |

Errors may be wrapped in `ResourceAccessException` (Spring sync), `WebClientRequestException` (reactive), `SSLHandshakeException`, or `IOException`. Trace the **root cause and failing phase**: DNS → TCP/connect → proxy `CONNECT` → TLS handshake/cert path → HTTP status → response body. Never edit truststores when the true failure is DNS or proxy `407`.

### Controlled JSSE Debugging

For JDK/JVM apps, debug flags help inspect handshakes and path validation:

```text
-Djavax.net.debug=ssl:handshake
-Djava.security.debug=certpath
```

Enable only in **authorized test/canary environments** and for short windows. TLS debug generates verbose logs containing sensitive metadata (hostnames, certificate subjects, session info, and mode-dependent protected data). Never enable key logging/decryption in production for packet capture without formal approval.

When comparing OpenSSL and the JVM, note the exact proxy route, DNS target, CAfile/truststore, and SNI used. No `openssl s_client` command proves Java HTTP clients use the same trust managers.

## 12. Observability and Monitoring Before, During, and After Rotation

Never wait until one day before `notAfter` to renew, and never monitor only a **PEM file's** expiry while ignoring the certificate **actually served** through the LB/proxy.

| Signal | What to measure | Purpose |
| --- | --- | --- |
| Certificate expiry | Days-to-expiry per host/port/SNI, per chain leg | Catch approaching expirations before outages |
| Truststore revision | Bundle hash/version, `SSLContext` load time, instance ID | Detect instances that haven't switched trust |
| Actual peer certificate | SHA-256 fingerprint, issuer, SAN, serial, `notAfter` (metadata) | Know which TLS endpoint serves which chain |
| New handshakes | Handshake successes/failures, cert-path error categories | Verify real trust in CA B |
| Connection pool | Active/idle connections, lifetime, HTTP/2 streams, reconnect rate | Spot old sockets masking errors |
| Proxy/LB | `CONNECT` response, proxy cert chain, backend TLS errors | Diagnose within the right trust domain |
| Request outcome | Error rate by dependency/route, p95/p99 latency, timeouts | Measure API impact |
| mTLS | Client cert alias/serial and server rejection reasons | Separate client-identity rotation from server trust |
| Security events | Unexpected CA, hostname mismatch, revoked cert, pin mismatch | Investigate MITM/misconfiguration |
| Rollout | Count of pods/instances loaded with new trust revision | Decide readiness to switch to B or drop A |

For metrics, use low-cardinality labels like dependency, environment, trust revision, and error category; never put full certificate chains, private keys, tokens, user IDs, or arbitrary serials into metric labels. Certificate metadata can go to access-controlled audit logs for troubleshooting.

### Alerts and SLO Criteria

Configure certificate expiry alerts at organizational thresholds such as 45/30/14 days, alongside alerts on **rising handshake failures** and **percentage of instances still on an old trust revision**. Thresholds are illustrative; compliance/certificate lifecycles vary.

Consider a rollout complete only when:

1. Clients with A+B trust complete **fresh handshakes** to server chain B.
2. Every region/instance or batch client in scope runs the right trust revision.
3. No abnormal hostname/cert-path errors occur and latency stays within bounds.
4. In-flight requests on old connections drain within the deadline.
5. Before removing Root A, all remaining A-dependent integrations are identified so nothing outside scope suffers an outage.

## 13. Testing CA Rotation with a Local HTTPS Server

To verify rotation, unit tests mocking HTTP 200/500 are **insufficient**: trust errors occur **before HTTP**, during the TLS handshake. Use `MockWebServer` + `okhttp-tls` to synthesize CAs and server certificates directly in tests without touching production private keys.

### JUnit Jupiter: Client Trusts A, Trusts A+B, Then Trusts Only B

Example for OkHttp/`MockWebServer`/`okhttp-tls` 4.x:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.security.cert.X509Certificate;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class CertificateRotationTest {
    static OkHttpClient trusting(X509Certificate... roots) {
        HandshakeCertificates.Builder builder =
                new HandshakeCertificates.Builder();
        for (X509Certificate root : roots) {
            builder.addTrustedCertificate(root);
        }
        HandshakeCertificates tls = builder.build();
        return new OkHttpClient.Builder()
                .sslSocketFactory(
                        tls.sslSocketFactory(), tls.trustManager())
                .build();
    }

    static int getStatus(OkHttpClient client, String url)
            throws IOException {
        Request request = new Request.Builder().url(url).get().build();
        try (Response response = client.newCall(request).execute()) {
            return response.code();
        }
    }

    @Test
    void newTrustMustBeInstalledBeforeCertificateCutover()
            throws Exception {

        HeldCertificate rootA = new HeldCertificate.Builder()
                .certificateAuthority(1).build();
        HeldCertificate rootB = new HeldCertificate.Builder()
                .certificateAuthority(1).build();

        HeldCertificate leafA = new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .addSubjectAlternativeName("127.0.0.1")
                .signedBy(rootA).build();
        HeldCertificate leafB = new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .addSubjectAlternativeName("127.0.0.1")
                .signedBy(rootB).build();

        try (MockWebServer serverA = new MockWebServer();
             MockWebServer serverB = new MockWebServer()) {

            HandshakeCertificates serverTlsA =
                    new HandshakeCertificates.Builder()
                            .heldCertificate(leafA).build();
            HandshakeCertificates serverTlsB =
                    new HandshakeCertificates.Builder()
                            .heldCertificate(leafB).build();

            serverA.useHttps(serverTlsA.sslSocketFactory(), false);
            serverB.useHttps(serverTlsB.sslSocketFactory(), false);
            serverA.enqueue(new MockResponse().setBody("A-1"));
            serverA.enqueue(new MockResponse().setBody("A-2"));
            serverB.enqueue(new MockResponse().setBody("B-1"));
            serverB.enqueue(new MockResponse().setBody("B-2"));
            serverA.start();
            serverB.start();

            String urlA = serverA.url("/health").toString();
            String urlB = serverB.url("/health").toString();

            OkHttpClient onlyA = trusting(rootA.certificate());
            OkHttpClient dual = trusting(
                    rootA.certificate(), rootB.certificate());
            OkHttpClient onlyB = trusting(rootB.certificate());

            assertEquals(200, getStatus(onlyA, urlA));
            assertThrows(IOException.class,
                    () -> getStatus(onlyA, urlB));

            assertEquals(200, getStatus(dual, urlA));
            assertEquals(200, getStatus(dual, urlB));

            assertEquals(200, getStatus(onlyB, urlB));
            assertThrows(IOException.class,
                    () -> getStatus(onlyB, urlA));
        }
    }
}
```

This tests three **distinct client instances**, each with its own SSL configuration/pool. Rejected connections should further assert the underlying *cause* confirms a CA verification failure rather than "test port didn't start." This validates TLS path behavior; it **does not** prove live hot-reload on an active client or HTTP/2 connection reuse after server cert replacement—test those two explicitly.

Never use an always-true `HostnameVerifier` or trust-all certificates in tests: doing so blinds tests to the exact SAN/CA errors production must block.

### Test Scenario Matrix

| Scenario | What to verify |
| --- | --- |
| Renew leaf under Root A | Fresh TLS handshakes succeed without trust changes |
| Swap intermediate under Root A, valid server chain | Path building continues succeeding |
| Server B before client trusts B | Handshake fails with CA/trust cause |
| Client A+B calls both server A and B | Both chains accepted during overlap |
| Client B-only calls server A | Rejected as expected after contract window |
| Truststore file updated without rebuilding `SSLContext` | Old client does not pick up new trust automatically |
| New client and new pool | Fresh TLS handshake uses new trust generation |
| Active old HTTP/2 connection | Reused requests may skip re-handshaking |
| Wrong SAN or expired certificate | Rejected even when CA is trusted |
| mTLS server does not yet trust new client CA | New client certificate rejected by server |
| HTTP `CONNECT` tunnel | Client still verifies origin certificate |
| Authorized TLS inspection | Validates right Corporate CA and upstream leg |
| Proxy `407` | Proxy auth errors separated from PKIX |
| Concurrent requests during rotation | No pool/SSL resource leaks or out-of-budget disruption |

For mTLS tests, generate **client leaf + private key**, require client auth on the test server, and test separate CAs X and Y. When swapping certificate files under concurrent load, verify client replacement is atomic, stale connections drain cleanly, and new requests never hit a disposed context.

## 14. Planned Rotation, Rollback, and Compromised-CA Incidents

Runbooks must separate planned certificate replacement from security incidents. When Root A is simply **nearing expiration**, A+B overlap fits well. When Root A is **compromised**, continuing to trust A for days may be unacceptable.

| Rollout step | Owner | Required evidence |
| --- | --- | --- |
| Inventory | App/Platform/PKI | Hostnames/SNI, cert chains, proxy legs, client instances, batch jobs |
| Verify Root B | PKI/Security | Fingerprint confirmed out-of-band; compliant CA policy |
| Build A+B | Platform | Versioned PKCS12/PEM, verified contents, permissions, checksum |
| Canary new trust | App owners | Fresh handshakes to servers A and B over real network path |
| Distribute A+B | DevOps/SRE | All instances loaded **new-generation `SSLContext`** |
| Cutover server B | Partner/LB owners | Healthy, valid chain/SAN/TLS policy, no handshake error spike |
| Draining | App+Network | Old connections closed cleanly, in-flight requests finished |
| Remove Root A | PKI/App | No valid consumer/endpoint needs A; rollback window closed |

**Rollback must be checked in both directions:** if the server rolls back to chain A after some clients dropped Root A, requests fail. In planned rotation, never strip Root A until the rollback window closes and zero consumers rely on it. If an offline region or batch job hasn't updated trust, fix it before cutting the backend to Root B.

### Security Incident: Compromised Private Key or CA

1. Confirm incident scope and advisories from security teams via authenticated channels.
2. Isolate credentials/endpoints and block or replace compromised trust per urgency level.
3. Issue fresh certificates/keys/trust material and distribute through controlled channels.
4. Close or urgently drain existing TLS connections per threat model, accepting controlled downtime.
5. Revoke permissions, rotate potentially exposed secrets/tokens, and run forensics/audits.
6. Verify fresh handshakes and end-to-end HTTP operations post-remediation.

**Never extend overlap indefinitely** for a compromised CA just to preserve availability. CRL/OCSP supports revocation when configured/supported; never assume every JSSE/Netty/Apache client performs online revocation checks on every handshake by default.

### How TLS Rotation Affects Retries and Business Outcomes

A TLS handshake failing **before HTTP request bytes leave on that connection** creates no side effect for that attempt. However, after an earlier request, a connection/read timeout during proxy/LB draining can happen **after the backend committed**. Therefore:

- Idempotent `GET`/`HEAD` can use bounded retries within a deadline, though retrying repeatedly **never** fixes a broken truststore.
- Order-creating/charging `POST`s must carry idempotency keys or check remote status on lost responses; never mint a fresh operation ID merely because a TLS socket reset.
- Never trigger a retry storm when hundreds of clients lack CA B. Classify PKIX/SAN/`unknown_ca` as configuration/security errors rather than transient faults to retry continuously.

## 15. Certificate Pinning, Cross-Signing, and TLS Resumption

Some apps also enforce **certificate/public-key pinning** to narrow accepted public keys beyond CA and hostname checks. Pinning complicates rotation because a CA-valid new leaf **will still be rejected** if its public key/pin mismatches.

| Change | Impact on CA trust | Impact on pinning |
| --- | --- | --- |
| Renew leaf, keeping old key and CA | Usually no truststore change | SPKI pin may remain valid |
| Renew leaf and **rotate public key** | CA trust may remain valid | Must ship new pin **before** cutover |
| Change intermediate, same root | Must verify server chain | Intermediate pin may break |
| Root A → B, keeping leaf key | Need A+B trust during overlap | Leaf SPKI pin may hold, yet path B must still validate |
| Proxy TLS interception | Trust domain changed | Origin server pin may reject proxy-minted cert |

If pinning is mandatory, ship clients accepting **old pin + new pin** with a backup pin prior to key rotation. Never auto-learn pins from a failing server or untrusted network. Pinning a single leaf certificate turns routine renewal into an outage even with a valid CA chain.

### Cross-Signed Chains and Differences Across TLS Stacks

During a Root A → B transition, an intermediate may be cross-signed to form paths to multiple trust anchors. JDK JSSE, OpenSSL, and Netty can maintain different intermediate caches/stores and path-building algorithms. Consequently:

- Inspect the *actual certificate chain sent by the server* with the right hostname/SNI/port/proxy.
- Test the **Root B-only** truststore before retiring A—don't test only A+B.
- Test on the exact production JDK/Netty/Apache versions rather than assuming laptop OpenSSL matches the JVM.
- Check key usage/EKU, SAN, and validity; **never** import arbitrary CAs just to force one chain through.
- If policy mandates OCSP/CRL/CT, test the TLS provider's actual configuration rather than assuming it is on by default.

TLS 1.3 session resumption and HTTP/2 connection reuse can also mask certificate changes. A passing `GET` does not prove a full handshake ran against the new chain. During canarying, spin up a **new client and new pool** and verify actual TLS identity; if TLS 0-RTT early data is enabled, guard against replay risks on state-changing operations.

## 16. Practical Scenario: Partner API Rotates Root CA Behind a Proxy

An Inventory Gateway runs six pods using Spring `RestClient` over JDK `HttpClient` calling `https://api.partner.example/v1/stock`. Pods load PKCS12 truststore `partner-v1.p12` containing only **Root A**, with long-lived keep-alive connections. Traffic traverses a **non-decrypting corporate HTTP CONNECT proxy**.

The partner switches its server chain to Root B at 09:00. A restarted pod at 09:05 fails continuously with `PKIX path building failed`, while older pods keep getting HTTP 200. The team proposes increasing retries from 2 to 10 attempts and lowering DNS TTL.

### Diagnosis

1. Inside a non-intercepting `CONNECT` tunnel, the **HTTP client still validates the origin certificate**; updating CAs on the proxy will not supply missing Root B.
2. Newly started pods handshake against the Root B server with an A-only truststore, so path building fails as expected.
3. Older pods reuse already-authenticated Root A TLS connections, so `GET 200` **does not prove** they support Root B.
4. Increasing retries just launches more guaranteed-to-fail handshakes when trust hasn't changed, causing a handshake storm.
5. Lowering DNS TTL neither updates `SSLContext` nor forces live HTTP connections to re-handshake.
6. Simply copying v2 onto disk leaves already-initialized `SSLContext`/JDK `HttpClient` instances running the old trust generation.

### Remediation Plan

1. Obtain chain B/fingerprints through an authenticated channel; confirm SAN, issuer, and that the proxy truly only performs `CONNECT`.
2. Build `partner-v2.p12` with Root A+B, verifying aliases, checksums, and file permissions.
3. Roll out v2 across pod cohorts, creating fresh `SSLContext`/clients/pools or running controlled rolling restarts.
4. In canary, force **fresh TLS handshakes through the proxy** against both A-serving endpoints (if any) and B-serving endpoints.
5. Keep retries bounded, never retrying cert-path/SAN errors endlessly, and preserve idempotency on `POST` calls.
6. Monitor actual peer fingerprint/issuer, handshake failures, active/idle pools, and trust revision per pod.
7. Remove A only once all endpoints serve B, the rollback window expires, and no batch/offline clients need A.
8. Build `partner-v3.p12` with B only, roll out, and re-verify fresh handshakes.

If the partner merely **renewed the leaf under Root A**, updating the truststore may be unnecessary. First check missing intermediates, SNI/hostname, expiry, proxy routing, and the active truststore path. If the client uses mTLS and the **client certificate's** issuing CA changed, the partner must also trust the new client CA—a separate rotation axis from server trust.

## 17. Self-Check Questions

1. Leaf certificate changes while the old root CA remains: when do clients not need a truststore update?
2. What role distinguishes a truststore from a keystore in mTLS?
3. Are DNS TTL, certificate expiry, and connection max lifetime the same timer?
4. Why can old HTTP/2 connections keep succeeding after a server CA cutover?
5. Why must A+B trust roll out **before** the server switches to chain B?
6. Why is `openssl s_client` succeeding not enough to prove JSSE `HttpClient` trusts CA B?
7. If `javax.net.ssl.trustStore` points to a missing file, should you assume the JVM falls back to `cacerts`?
8. Does copying a new PKCS12 file automatically reload a running `TrustManagerFactory`?
9. In a non-intercepting `CONNECT` tunnel, does the client verify the proxy's certificate or the origin API's certificate?
10. Under corporate TLS interception, which component must trust the Partner's CA on the upstream leg?
11. Why must you never disable hostname verification on a SAN mismatch?
12. With a new mTLS client certificate signed by CA Y, which side must trust CA Y?
13. What risk arises from removing Root A before the rollback window closes?
14. If Root A is compromised, should you keep overlap open indefinitely to preserve uptime?
15. If a server rotates a public key that clients SPKI-pin, what must happen beforehand?
16. Why can `GET 200` be a false positive when testing certificate rotation?
17. At which layer does HTTP `407` differ from `SSLHandshakeException`?
18. When an order-creation `POST` loses its response due to a proxy reset, what must the client check before retrying?

**Suggested Answers:** (1) New chain still builds to a trusted CA, with valid SAN/dates. (2) Truststore verifies peers; client keystore holds keys/certs so peers can verify the client. (3) No. (4) Reused connections do not re-handshake TLS. (5) Otherwise new connections to B fail. (6) OpenSSL can have different CAfiles, trust, providers, and proxy paths. (7) No. (8) No. (9) Origin API. (10) The proxy. (11) Exposes to MITM attacks. (12) The Partner server. (13) If the server rolls back to A, B-only clients fail. (14) No, follow incident response policy. (15) Roll out the new pin/backup pin before cutover. (16) It might have reused an old socket. (17) Proxy HTTP auth vs. TLS handshake. (18) Server may have committed; use idempotency key/operation lookup and treat as `UNKNOWN` lacking proof.

## 18. Checklist and References

- [ ] Complete inventory of hosts/ports/SNI, leaf/intermediate/CAs, TLS legs, and owners for all partners/proxies.
- [ ] Clear separation of server certificates, client certificates, private keys, truststores, keystores, and `SSLContext`s.
- [ ] Verify SAN, chain, `notBefore`/`notAfter`, and algorithm policies before importing a CA.
- [ ] Verify Root B fingerprint via an independent channel; never import unfamiliar CAs from failing endpoints.
- [ ] Deploy A+B trust before server B; remove A only after cutover and rollback window close.
- [ ] For a compromised Root A, execute incident response and revoke trust per security policy without indefinite overlap.
- [ ] Never edit global `cacerts` or grant internal CAs to unrelated dependencies without justification.
- [ ] Protect private keys/passwords with a secret manager, ACLs, and audits; keep credentials out of shell history/logs.
- [ ] Build versioned PKCS12/PEM stores, verify checksums/aliases, and update atomically.
- [ ] Build fresh `SSLContext`/clients/pools or reload via a **verified supported mechanism**.
- [ ] Do not assume Spring SSL bundle watchers auto-reload all outbound `RestClient`/`WebClient` instances.
- [ ] Test fresh TLS handshakes using the real JDK/Netty/Apache stack and exact SNI/hostname/proxy route.
- [ ] Account for HTTP/1.1 keep-alive, HTTP/2 multiplexing, TLS resumption, and draining in-flight requests.
- [ ] For mTLS, update the client keystore and coordinate server trust/ACLs for the new client CA.
- [ ] For proxies, distinguish `CONNECT` tunnels, TLS interception, HTTPS proxies, and reverse TLS termination.
- [ ] Never use trust-all, `insecureSkipVerify`, disabled hostname verification, or arbitrary `Host`/SNI hacks.
- [ ] Test Root A→A+B→B, missing intermediates, expired/SAN mismatches, proxy `407`, and mTLS rejections.
- [ ] Monitor certificate expiry, trust revision, handshake errors, backend status, pool lifecycle, and rollback readiness.
- [ ] Ensure the client preserves idempotency keys/operation IDs when TLS drops after a `POST`.

### References

- [RFC 5280 — X.509 Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) — certification paths, trust anchors, validity, and constraints.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — handshakes, certificate authentication, and session resumption.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — DNS identity/SAN verification.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — `CONNECT` and proxy semantics.
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html) — `SSLContext`, `KeyManager`, `TrustManager`, and JSSE configuration.
- [Oracle Java — keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html) — certificate inspection, import, and PKCS12 truststores.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — TLS configuration and connections.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html) — SSL bundles and reload scope.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — `RestClient` and SSL bundle integration.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`/`WebClient` request factories and connectors.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — TLS contexts, timeouts, and pooling.
- [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/) — HTTPS and certificate pinning.
- [OkHttp TLS — HandshakeCertificates](https://github.com/square/okhttp/tree/parent-4.12.0/okhttp-tls) — test CAs, `HeldCertificate`, and HTTPS test servers.
