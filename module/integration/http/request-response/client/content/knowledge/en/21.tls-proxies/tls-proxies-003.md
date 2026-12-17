# mTLS, Keystores, and Client Certificate Selection

## 1. Why Can an HTTPS Client Still Be Rejected During the TLS Handshake?

A Java service calls `https://partner.example.invalid/api/orders` over HTTPS, yet the partner returns a TLS error before any HTTP status is received. Adding `Authorization: Bearer ...`, increasing timeouts, or retrying does not solve it because the partner endpoint requires **mutual TLS (mTLS)**: the client must present an **X.509 certificate**, prove possession of the corresponding **private key**, and still verify the server certificate.

A subtler failure: the same JVM holds two client identities `partner-a` and `partner-b`; A succeeds while B returns `bad_certificate`. The keystore may not be missing a certificate—instead, `KeyManager` may have **picked the wrong alias**, sent the wrong certificate chain, or offered a key algorithm B rejects.

This lesson belongs to the **TLS and Proxies** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, aimed at designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing anomalous networks. Focus: **mTLS, keystores/truststores, and client certificate selection**, combined with proxies, SNI, rotation, and HTTP client lifecycle.

After this lesson, you will be able to:

1. Distinguish server authentication in standard HTTPS from two-way mTLS.
2. Understand `PrivateKeyEntry`, `trustedCertEntry`, PKCS#12, certificate chains, aliases, EKUs, and trust anchors.
3. Build an `SSLContext` with `KeyManagerFactory` and `TrustManagerFactory` without disabling TLS verification.
4. Select a client certificate using a fixed-alias config or `X509ExtendedKeyManager` when multiple identities exist.
5. Integrate JDK HttpClient, Spring Boot SSL bundles for RestClient/WebClient, Apache HttpClient 5, and Reactor Netty.
6. Explain HTTP CONNECT proxies, TLS interception, SNI/ALPN, pool reuse, and certificate rotation.
7. Classify TLS failures, protect private keys, observe, and test.

**Assumptions:** Java 17, Spring Boot 3.2–3.5 / Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.x, Netty 4.1.x. APIs and defaults may vary by version. `example.invalid` is an illustrative name, not a real system.

**Safety rule:** never use `trustAll`, `InsecureTrustManagerFactory`, `NoopHostnameVerifier`, a custom `X509TrustManager` with an empty `checkServerTrusted`, or flags disabling hostname verification to "fix" mTLS errors. Such workarounds turn a configuration issue into server spoofing or credential leak risk.

## 2. How Standard TLS and Mutual TLS Differ

Standard HTTPS/TLS:

- The server presents its server certificate chain.
- The client verifies the trust path, hostname, validity period, and certificate policy.
- The client typically does **not** need to present a certificate.
- Only after the handshake are the HTTP method, URI, headers, and body sent.

Mutual TLS:

- The client **must still** verify the server.
- The server requests a client certificate via TLS `CertificateRequest`.
- The client selects an appropriate private key and certificate chain.
- The client proves ownership of the private key during the handshake.
- The server validates the client chain, trust, and certificate policy, and maps the identity to an account/permission.
- After a successful handshake, the application may still require an OAuth2 bearer token, scope, or business permissions.

```mermaid
sequenceDiagram
    participant C as Java HTTP client
    participant S as Partner TLS endpoint
    C->>S: ClientHello (SNI, TLS capabilities)
    S-->>C: Server certificate
    Note over C: Verify server chain + hostname
    S-->>C: CertificateRequest (CAs, signature constraints)
    Note over C: KeyManager chooses client identity
    C->>S: Client certificate + private-key proof
    Note over S: Validate client chain + identity
    C->>S: Handshake completion
    S-->>C: Handshake completion
    C->>S: HTTP request (possibly Bearer)
    S-->>C: HTTP status + response
```

This diagram is conceptual: exact handshake message ordering differs between TLS 1.2 and 1.3. The key point is that **the alias is chosen during the TLS handshake, not inside an HTTP header**.

### 2.1. Two Separate Trust Directions

| Who presents a certificate | Who verifies it | Java client uses |
|---|---|---|
| **Server** presents server certificate | **Client** checks hostname/chain | `TrustManager` / truststore |
| **Client** presents client certificate | **Server** checks chain/identity | `KeyManager` / keystore |
| Caller sends OAuth access token | Server verifies token and scope | `Authorization: Bearer`, does not replace mTLS |

Common mistake: "Importing my certificate into the **client truststore** makes the server recognize me." No: the client truststore only controls **which servers the client trusts**. For the server to authenticate the client, the client needs a **private key + certificate chain**, and **the server** must trust the client certificate's issuer.

## 3. Keystore and Truststore: Same File Format, Different Roles

### 3.1. Keystore for Client Identity

In mTLS, a `PrivateKeyEntry` normally holds:

- The client's private key: **secret**.
- The leaf X.509 client certificate with the matching public key.
- Any intermediate CA certificates forming the chain.
- An alias as a **local** name such as `partner-a-2026`.

The alias is used only by Java/the keystore to reference an entry. **The server never receives the PKCS#12 alias**; the server receives the certificate chain and cryptographic proof.

### 3.2. Truststore for Server Verification

A `trustedCertEntry` may hold a root CA, intermediate CA, or certificate accepted as a trust anchor. A truststore does not need to contain a private key to verify a server. Never import an arbitrary certificate pulled off an unverified network and treat it as a "trusted CA."

| Artifact | Typically contains | Used by |
|---|---|---|
| `client-identity.p12` | `PrivateKeyEntry` + client cert chain | `KeyManagerFactory` |
| `partner-trust.p12` | Server root CA/trust anchors | `TrustManagerFactory` |
| `client.crt` / `chain.pem` | Public certificates | PKI, provisioning |
| `client.key` | Private key | Secret; do not commit/log |
| `JKS` | Legacy Java keystore format | Needed for legacy systems |
| `PKCS11` | Provider to HSM/cryptographic token | Non-exportable key scenarios |

`PKCS12` and `JKS` are storage formats, not inherently "client" or "server." The same Java `KeyStore` API can load both identity and trust, though keeping them separate is best because their access policies differ.

### 3.3. Checking Chain and Certificate Usage

A partner may require the client certificate to have:

- A chain issued by a CA trusted by the partner.
- Subject/SAN/identity matching the contract; do not assume CN equals the application name.
- Valid `NotBefore`/`NotAfter`.
- `ExtendedKeyUsage` `id-kp-clientAuth`, OID `1.3.6.1.5.5.7.3.2`, if required by server policy.
- `KeyUsage`/signature algorithms compatible with the TLS version and server.
- Revocation policy compliance (CRL/OCSP if applicable).
- A certificate chain containing required intermediates.

The root CA is typically already in the server's truststore; sending a self-signed root during the handshake is not strictly necessary. A standalone `.crt` file is **insufficient** for mTLS without its matching private key. A certificate signed by a popular public CA **does not guarantee** the partner will accept it if they trust only a private PKI or enforce custom identity bindings.

## 4. How Is a Client Certificate Selected?

The server may send a list of acceptable CAs, key types/signature schemes, and certificate constraints. The client `KeyManager` looks for a matching entry in the keystore:

```text
PKCS12 identity store
  partner-a-client -> PrivateKeyEntry (RSA, CA-A)
  partner-b-client -> PrivateKeyEntry (EC, CA-B)
  legacy-client    -> PrivateKeyEntry (expired)
                   |
TLS CertificateRequest: acceptable CAs / algorithms
                   |
KeyManager chooses alias or returns no suitable identity
                   |
TLS client Certificate + signature proof
```

**Never assume the first entry added will be chosen.** When multiple entries qualify, a default `KeyManager` can pick a different alias than business logic intends. A server may send an empty or incomplete CA list, making selection further dependent on the implementation. Isolate **each HTTP client/partner** with a dedicated keystore and explicit alias, or use a `KeyManager` with an explicit selection policy.

### 4.1. Cases Where No Valid Alias Is Chosen

- Keystore holds only `trustedCertEntry`, no `PrivateKeyEntry`.
- Wrong key password; private key cannot be read.
- Server accepts CA-B while client only has CA-A.
- RSA/EC/signature schemes do not match.
- Expired certificate or unacceptable EKU.
- Broken chain / missing intermediate.
- Conditional alias selection returns `null`, so TLS sends no certificate; if the server has `needClientAuth`, the handshake fails.

Not every failure reports "client certificate missing." The JDK may receive TLS alerts `bad_certificate`, `certificate_required`, `unknown_ca`, or `handshake_failure`; identify **which side** distrusted **which certificate** before making changes.

### 4.2. SNI Is Not an Alias

`Server Name Indication (SNI)` is the hostname sent by the client in ClientHello so the server picks the **server certificate/virtual host**. It is not the client alias name inside PKCS#12. A custom `KeyManager` **can** inspect `SSLEngine.getPeerHost()` or the socket to map hostname → client alias, but that is an application policy, not default TLS behavior.

## 5. Preparing PKCS#12 Safely

In production, certificates, CSRs, and private keys are normally generated by an approved PKI/CA or identity provisioning pipeline. If you already hold a **valid** private key and certificate files, bundle them into PKCS#12 in a secret-protected environment:

```bash
openssl pkcs12 -export \
  -inkey client.key \
  -in client.crt \
  -certfile intermediates.pem \
  -name partner-a-client \
  -out client-identity.p12
```

OpenSSL prompts for an export password; **never pass passwords in command-line arguments/history or CI logs**. Verify entries:

```bash
keytool -list -v -storetype PKCS12 \
  -keystore client-identity.p12
```

You should see `Entry type: PrivateKeyEntry`, the right alias, issuer, validity, SHA-256 fingerprint, `Certificate chain length`, and EKU per the partner contract. If only `trustedCertEntry` appears, you **do not have** the private key needed for mTLS.

### 5.1. Creating a Truststore for the Partner's Private CA

First, obtain the CA certificate from a trusted PKI channel and verify its fingerprint **out of band**. Then:

```bash
keytool -importcert \
  -alias partner-server-ca \
  -file partner-server-ca.pem \
  -keystore partner-trust.p12 \
  -storetype PKCS12
```

Inspect certificate details before confirming import; never copy an arbitrary cert extracted from an unverified connection and treat it as a valid trust anchor.

### 5.2. Managing Secret Files and Passwords

- Mount private keys and PKCS#12 identities read-only with minimal filesystem permissions.
- Even though a truststore lacks private keys, protect it against **unauthorized tampering**.
- Passwords via secret manager/environment/secret mount, never hardcoded.
- Never export a private key from an HSM solely for convenience in Spring configuration.
- `char[]` may be zeroed after use, though copies are not guaranteed absent from the JVM/provider.
- File updates by a secret manager do not mean a running HTTP client automatically swaps certificates; see the rotation section.
- When logging alias/fingerprint, never log private keys, raw passwords, or access tokens.

## 6. JSSE: KeyManagerFactory, TrustManagerFactory, and SSLContext

Java model:

```text
identity.p12 ─> KeyManagerFactory ─> KeyManager[]
                                              \
                                               SSLContext ─> HTTP Client
                                              /
partner-trust.p12 ─> TrustManagerFactory ─> TrustManager[]
```

- `KeyManagerFactory` selects the **private key/client certificate**.
- `TrustManagerFactory` verifies the **server certificate**.
- `SSLContext` binds both policies and creates TLS engines/sockets for the HTTP transport.

### 6.1. Reading PKCS#12

```java
static KeyStore readPkcs12(Path file, char[] password)
        throws GeneralSecurityException, IOException {

    KeyStore ks = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(file)) {
        ks.load(in, password);
    }
    return ks;
}
```

The code omits imports for `java.io`, `java.nio.file`, and `java.security`. Open only configured files, never arbitrary paths from HTTP request input.

### 6.2. Creating an SSLContext for One Partner

```java
static SSLContext createMtlsContext(
        Path identityPath, char[] storePassword,
        char[] privateKeyPassword,
        Path trustPath, char[] trustPassword)
        throws GeneralSecurityException, IOException {

    KeyStore identity = readPkcs12(
        identityPath, storePassword);

    KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(identity, privateKeyPassword);

    KeyStore partnerTrust = readPkcs12(
        trustPath, trustPassword);

    TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(partnerTrust);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(),
        tmf.getTrustManagers(),
        new SecureRandom());

    return ssl;
}
```

This factory supplies an `SSLContext` from two independent stores; this method does **not** select a fixed alias. If the keystore holds multiple certificates, apply selection as shown in the next section.

**Note on trust anchors:** when `TrustManagerFactory.init(partnerTrust)` uses a custom truststore, the client generally trusts only the anchors in that store; it does not automatically merge all JVM public CA roots. If the partner server uses a public CA already trusted by the JVM, you can deliberately select default trust:

```java
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init((KeyStore) null);
```

`init(null)` uses default JSSE trust material, **not trust-all**. On a JVM with `javax.net.ssl.trustStore` configured, default trust may be overridden. Never "fix" errors using a trust manager that accepts any chain.

### 6.3. Hostname Verification Is an Independent Condition

Validating the CA chain and verifying the **server hostname** are two distinct requirements. High-level JDK `HttpClient` applies endpoint identification for HTTPS. With custom raw `SSLSocket`/`SSLEngine` setups, configure endpoint identification via the appropriate API; never assume trust chain validation automatically verifies SANs.

If you encounter `No subject alternative DNS name matching...`, fix the certificate/hostname/DNS/SNI properly—never disable hostname verification.

## 7. JDK HttpClient: Applying SSLContext to Outbound Requests

```java
SSLContext ssl = createMtlsContext(
    identityPath, storePassword, keyPassword,
    trustPath, trustPassword);

HttpClient client = HttpClient.newBuilder()
    .sslContext(ssl)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://partner.example.invalid/api/orders/42"))
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException(
        "Unexpected status: " + response.statusCode());
}
```

`HttpClient.Builder.sslContext(ssl)` governs TLS for HTTPS connections on that instance. When calling multiple partners with **different client identities**, the easiest-to-audit approach is **one `HttpClient` with its own `SSLContext` per partner** (plus separate connection/pool policies) rather than one global context containing all aliases.

Cautions:

- `connectTimeout` does not replace TLS handshake timeout or overall deadline.
- `HttpRequest.timeout` has JDK-version/BodyHandler-dependent semantics; streaming responses require managing body lifetime.
- Redirects must be controlled to avoid leaking identity/tokens across trust boundaries.
- The TLS handshake happens when opening a **TLS connection**, not on every HTTP request over a reused connection.
- If a project's proxy or connector swaps the transport, test the presented certificate over an **actual connection**.

### 7.1. Do Not Abuse JVM-Wide System Properties

Properties such as `javax.net.ssl.keyStore`, `javax.net.ssl.keyStorePassword`, `javax.net.ssl.trustStore`, and `javax.net.ssl.trustStorePassword` are JSSE-wide settings; they can affect other clients using the default SSL context in the same process.

In multi-partner applications, prefer per-client `SSLContext` or SSL bundles; avoid setting a global keystore containing many private identities and leaving alias selection to chance.

## 8. Multiple Certificates: Fixed Alias and Selection Policy

When a service has only one client identity, keeping a single `PrivateKeyEntry` in the keystore may suffice. If a PKCS#12 file holds multiple aliases, establish an explicit policy:

| Strategy | When suitable | Pros | Cons |
|---|---|---|---|
| One keystore, one identity per client | Partner-specific outbound adapters | Easy to audit, low risk of mix-up | More bundles/client instances |
| Spring Boot bundle `key.alias` | Boot-managed Java clients | Declarative configuration | Subject to bundle/transport limits |
| Custom `X509ExtendedKeyManager` | Selection needed by host/engine/issuer | Fine-grained control | Security-sensitive code; test across TLS providers |
| PKCS#11/HSM provider | Non-exportable private keys | Hardware-backed policy | Operational overhead for provider/slot/session |
| JVM global `keyStore` with many aliases | Legacy projects | Quick setup | Hard to control alias per upstream |

**Default preference:** one client + one fixed identity per trust boundary. Build custom key selection only when multi-identity selection within one TLS context is genuinely required and backed by handshake tests.

### 8.1. Do Not Pick an Alias Based on Name Alone

A server may accept only CA-A with RSA signature schemes; forcing `alias=partner-b` holding an EC cert under CA-B can fail. Selection must account for **key type, acceptable issuers, certificate chain, TLS provider constraints, and application policy**. A fixed alias specifies which identity to prefer, not a guarantee the server will accept it.

## 9. Explicit Alias Selection with X509ExtendedKeyManager

JSSE provides `X509KeyManager` for TLS sockets, and `X509ExtendedKeyManager` adds certificate selection for `SSLEngine`—critical because async HTTP clients frequently use `SSLEngine` rather than just `SSLSocket`.

| Method | Called in which context? | Purpose |
|---|---|---|
| `chooseClientAlias(String[], Principal[], Socket)` | SSL socket client auth | Selects client alias by key types/issuers |
| `chooseEngineClientAlias(String[], Principal[], SSLEngine)` | SSLEngine client auth | Selects client alias by key types/issuers/engine |
| `getClientAliases(String, Principal[])` | Queries eligible aliases | Inspects candidate set |
| `getCertificateChain(alias)` | Returns chain for alias | Client sends certificate |
| `getPrivateKey(alias)` | Supplies private key to TLS implementation | Proves key possession |
| `chooseServerAlias` and `chooseEngineServerAlias` | Server side | Do not alter arbitrarily in a client-only wrapper |

**Common mistake:** a custom `KeyManager` overrides `chooseClientAlias` while leaving `chooseEngineClientAlias` returning the default `null`. When switching from blocking SSL sockets to Netty or JDK HTTP asynchronous engines, no client certificate gets presented.

### 9.1. Wrapper Pinning One Alias While Respecting Key Types and Issuers

An illustrative `KeyManager` **selecting a preconfigured alias**, only when the delegate confirms that alias is among the candidates for the requested key type and acceptable issuers:

```java
public final class FixedAliasKeyManager
        extends X509ExtendedKeyManager {

    private final X509ExtendedKeyManager delegate;
    private final String fixedAlias;

    public FixedAliasKeyManager(
            X509ExtendedKeyManager delegate,
            String fixedAlias) {
        this.delegate = Objects.requireNonNull(delegate);
        this.fixedAlias = Objects.requireNonNull(fixedAlias);
    }

    private boolean isCandidate(
            String[] keyTypes, Principal[] issuers) {

        if (keyTypes == null) {
            return false;
        }
        for (String type : keyTypes) {
            String[] candidates =
                delegate.getClientAliases(type, issuers);
            if (candidates != null &&
                Arrays.asList(candidates).contains(fixedAlias)) {
                return true;
            }
        }
        return false;
    }

    @Override
    public String chooseClientAlias(
            String[] keyTypes, Principal[] issuers, Socket socket) {
        return isCandidate(keyTypes, issuers) ? fixedAlias : null;
    }

    @Override
    public String chooseEngineClientAlias(
            String[] keyTypes, Principal[] issuers, SSLEngine engine) {
        return isCandidate(keyTypes, issuers) ? fixedAlias : null;
    }

    @Override
    public String[] getClientAliases(
            String type, Principal[] issuers) {
        return delegate.getClientAliases(type, issuers);
    }

    @Override
    public X509Certificate[] getCertificateChain(String alias) {
        return delegate.getCertificateChain(alias);
    }

    @Override
    public PrivateKey getPrivateKey(String alias) {
        return delegate.getPrivateKey(alias);
    }

    @Override
    public String[] getServerAliases(
            String type, Principal[] issuers) {
        return delegate.getServerAliases(type, issuers);
    }

    @Override
    public String chooseServerAlias(
            String type, Principal[] issuers, Socket socket) {
        return delegate.chooseServerAlias(type, issuers, socket);
    }

    @Override
    public String chooseEngineServerAlias(
            String type, Principal[] issuers, SSLEngine engine) {
        return delegate.chooseEngineServerAlias(
            type, issuers, engine);
    }
}
```

Imports: `java.net.Socket`, `java.security.Principal`, `java.security.PrivateKey`, `java.security.cert.X509Certificate`, `javax.net.ssl.SSLEngine`, `javax.net.ssl.X509ExtendedKeyManager`, `java.util.Arrays`, `java.util.Objects`.

**Security caveat:** `getClientAliases` and the acceptable issuers list are a filtering layer, **not a complete reflection of all TLS 1.2/1.3 signature schemes or certificate policies**. Thus this wrapper **does not guarantee** the alias will be accepted by the server. If no candidate matches, return `null` instead of falling back to another alias. Test handshakes against the exact TLS version, crypto provider, and server trust policy; consider logging safe metadata in tests.

### 9.2. Wrapping KeyManagers Before Initializing SSLContext

```java
KeyManager[] managers = kmf.getKeyManagers();
boolean found = false;

for (int i = 0; i < managers.length; i++) {
    if (managers[i] instanceof X509ExtendedKeyManager x509) {
        managers[i] = new FixedAliasKeyManager(
            x509, "partner-a-client");
        found = true;
    }
}

if (!found) {
    throw new GeneralSecurityException(
        "No X509ExtendedKeyManager available");
}

SSLContext ssl = SSLContext.getInstance("TLS");
ssl.init(managers, tmf.getTrustManagers(), new SecureRandom());
```

`kmf` and `tmf` are initialized as in section 6. This pattern builds **one partner-specific SSLContext**, rather than pinning a single alias across every partner in the JVM.

If selecting an alias by peer host is needed, a custom `KeyManager` can inspect `SSLEngine.getPeerHost()` or `SSLSocket` and map against an allowlist; never let untrusted user input choose an arbitrary hostname that selects a high-privilege identity. Separate clients/bundles are simpler and easier to audit.

## 10. Spring Boot SSL Bundles: Declarative mTLS Configuration

From Spring Boot 3.1+, SSL bundles provide named sets of key/trust material (JKS/PKCS#12 or PEM) applicable to supported HTTP clients. Example configuration:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner-a:
          key:
            alias: partner-a-client
          keystore:
            location: file:/run/secrets/partner-a-identity.p12
            password: ${PARTNER_A_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/run/secrets/partner-a-trust.p12
            password: ${PARTNER_A_TRUSTSTORE_PASSWORD}
            type: PKCS12

partners:
  a:
    base-url: https://partner-a.example.invalid
```

`spring.ssl.bundle.jks.partner-a.key.alias` selects the alias for key material, though a valid `PrivateKeyEntry` and server-accepted certificate chain are still required. `key.password` can be set separately if the private-key entry password differs from the keystore password and the format/provider supports it.

**Do not** use `server.ssl.*` to configure **outbound client mTLS**: `server.ssl.*` configures the application's embedded HTTP server. Here you need a **client SSL bundle** applied to RestClient/WebClient.

### 10.1. Spring Boot SSL Bundles Are Not Trust-All

A bundle with an explicit identity keystore and truststore **still verifies** the server certificate under normal trust policy; it is not a trick to skip hostname verification. If only a truststore is configured without a private key/cert, HTTPS can verify the server successfully yet **cannot present a client certificate** when the upstream requires mTLS.

### 10.2. SSL Bundles Do Not Automatically Hot-Reload Every Client

Spring Boot includes reload support for certain SSL bundles/use cases and versions, yet **never assume every running RestClient, WebClient, connection pool, or SSLEngine automatically switches to a new cert**. Verify reload support for your specific backend, along with connection draining and TLS session reuse per the client lifecycle. Section 20 covers rotation.

## 11. RestClient + RestClientSsl

In Spring Boot 3.2+:

```java
@Configuration(proxyBeanMethods = false)
class PartnerRestClientConfig {

    @Bean
    RestClient partnerARestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
            .baseUrl("https://partner-a.example.invalid")
            .apply(ssl.fromBundle("partner-a"))
            .build();
    }
}
```

`RestClientSsl` lives in `org.springframework.boot.autoconfigure.web.client` (Boot 3.x). It applies the SSL bundle to `RestClient`'s `ClientHttpRequestFactory`.

**Important configuration warning:** per Spring Boot Javadoc, `RestClientSsl.fromBundle(...)` may **replace a previously configured request factory**. If you already attached an Apache HttpClient connection pool, proxy, timeouts, or observation to `ClientHttpRequestFactory`, simply calling `apply(ssl.fromBundle(...))` can wipe out those customizations.

To retain custom factory/proxy/pool/SSL together, use `ClientHttpRequestFactoryBuilder`/settings supported by your Boot version, or build the full transport backend explicitly as in section 13. Never treat the presence of an SSL bundle as proof that timeout/pool/proxy settings remained intact.

### 11.1. One RestClient per mTLS Identity

```java
@Bean
RestClient billingRestClient(
        RestClient.Builder builder, RestClientSsl ssl) {
    return builder.clone()
        .baseUrl("https://billing.example.invalid")
        .apply(ssl.fromBundle("billing-mtls"))
        .build();
}

@Bean
RestClient inventoryRestClient(
        RestClient.Builder builder, RestClientSsl ssl) {
    return builder.clone()
        .baseUrl("https://inventory.example.invalid")
        .apply(ssl.fromBundle("inventory-mtls"))
        .build();
}
```

Having separate key aliases in `billing-mtls` and `inventory-mtls` prevents cross-partner identity leakage. Use `@Qualifier` injection when multiple `RestClient` beans exist. `RestClient.Builder` is stateful; `clone()` helps prevent one client's settings from leaking into another.

## 12. WebClient + WebClientSsl

With Spring Boot WebFlux (Boot 3.1+):

```java
@Configuration(proxyBeanMethods = false)
class PartnerWebClientConfig {

    @Bean
    WebClient partnerAWebClient(
            WebClient.Builder builder,
            WebClientSsl ssl) {

        return builder
            .baseUrl("https://partner-a.example.invalid")
            .apply(ssl.fromBundle("partner-a"))
            .build();
    }
}
```

`WebClientSsl` lives in `org.springframework.boot.autoconfigure.web.reactive.function.client` (Boot 3.x). It configures `ClientHttpConnector` to use the SSL bundle.

**Caution:** Spring Boot Javadoc states that applying `WebClientSsl` may **replace an already-configured `ClientHttpConnector`**. If you already attached a `ReactorClientHttpConnector` with custom connection pool, proxy, timeouts, and TLS, choose one unified configuration path rather than accidentally overwriting the connector.

### 12.1. Never Use a WebClient Holding Identity A to Call Host B

`WebClient` can accept an absolute URI even when a `baseUrl` is set. Never allow external input to make a client holding certificate/private identity A or bearer token A connect to a host outside an allowlist; even though private keys are not transmitted, proving identity to a peer outside the intended trust boundary is still an issue. Isolate clients by upstream and restrict redirects.

## 13. Apache HttpClient 5 Classic + mTLS

For Apache HttpClient **5.5+**, documentation recommends `ClientTlsStrategyBuilder` and `PoolingHttpClientConnectionManagerBuilder.setTlsSocketStrategy`. Example:

```java
SSLContext ssl = createMtlsContext(
    identityPath, storePassword, keyPassword,
    trustPath, trustPassword);

TlsSocketStrategy tls = ClientTlsStrategyBuilder.create()
    .setSslContext(ssl)
    .buildClassic();

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setTlsSocketStrategy(tls)
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(10)
        .build();

CloseableHttpClient apache = HttpClients.custom()
    .setConnectionManager(manager)
    .build();

RestClient restClient = RestClient.builder()
    .baseUrl("https://partner-a.example.invalid")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apache))
    .build();
```

Imports from `org.apache.hc.client5.http.ssl`, `impl.io`, `impl.classic`, and Spring `HttpComponentsClientHttpRequestFactory`. Manage `CloseableHttpClient`/connection manager as properly scoped Spring beans rather than recreating them per request. Add connect/acquire/response/read timeouts matching your SLO; the snippet focuses on TLS and pooling.

**Version differences:** `buildClassic()` and `setTlsSocketStrategy` are newer APIs in the Apache 5.x line; some 5.2/5.3 projects use legacy `SSLConnectionSocketFactoryBuilder`/`setSSLSocketFactory`, now deprecated in newer releases. Use the right BOM and never mix Apache HttpClient **4.5** snippets with **5.x** packages/classes.

`ClientTlsStrategyBuilder` applies standard hostname verification policy by default when not overridden. Never configure `NoopHostnameVerifier` or `TrustAllStrategy`. Test actual hostname/SNI/certificate chains, since TLS handshake failures occur before Spring `retrieve()` receives a status.

### 13.1. Apache Pool and TLS Identity

A `PoolingHttpClientConnectionManager` retains TLS sockets for reuse. The certificate is presented during the **connection-creation handshake**, not on each `HttpGet`. If you swap the keystore on disk while the pool holds old connections, the client can keep reusing the old session. Create a new pool and gradually close the old pool per your rotation plan; never share one pool across two `SSLContext`s/identities with different trust boundaries.

## 14. Reactor Netty WebClient: Configuring SslContextBuilder

Reactor Netty uses Netty `SslContext` and does not accept Java `SSLContext` directly across all APIs. You can reuse `KeyManagerFactory`/`TrustManagerFactory` built from PKCS#12:

```java
SslContext nettySsl = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(kmf)
    .trustManager(tmf)
    .build();

ConnectionProvider provider =
    ConnectionProvider.builder("partner-a-pool")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .build();

HttpClient netty = HttpClient.create(provider)
    .secure(sslSpec -> sslSpec.sslContext(nettySsl));

WebClient client = WebClient.builder()
    .baseUrl("https://partner-a.example.invalid")
    .clientConnector(new ReactorClientHttpConnector(netty))
    .build();
```

`kmf` and `tmf` are initialized as in section 6; imports Netty `io.netty.handler.ssl.*`, Reactor Netty `reactor.netty.http.client.HttpClient`, `reactor.netty.resources.ConnectionProvider`, and Spring `ReactorClientHttpConnector`.

`SslProvider.JDK` illustrates interaction with JSSE key managers. Reactor Netty can use native OpenSSL if available; `KeyManagerFactory` support and conditional alias selection behavior vary across Netty/native providers. Test with the real runtime provider, TLS 1.2/1.3, and container base image.

Netty also supports `SslContextBuilder.forClient().keyManager(certChainFile, privateKeyFile)` for PEM, though the private key and chain must be protected. Never enable `InsecureTrustManagerFactory` when a server uses a private CA; use `trustManager(tmf)` with verified CAs.

### 14.1. SNI, Endpoint Identification, and Custom SSL

Reactor Netty sends the target hostname as SNI by default where appropriate; `.secure(spec -> spec.serverNames(...))` is available if custom SNI is needed. **Never** alter SNI to work around a mismatched server certificate: URI host, TLS SNI, and hostname verification must remain consistent with the partner's trust model. If connecting by IP while needing a DNS SAN, prefer proper DNS/hostname setup over dropping the verifier.

## 15. OkHttp: Client Certificate Belongs to SSLSocketFactory

With OkHttp 4.x/5.x, the JSSE `SSLContext` produces an `SSLSocketFactory`, and you must supply the corresponding `X509TrustManager`:

```java
X509TrustManager x509TrustManager = Arrays.stream(
        tmf.getTrustManagers())
    .filter(X509TrustManager.class::isInstance)
    .map(X509TrustManager.class::cast)
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException("No X509TrustManager"));

OkHttpClient okHttp = new OkHttpClient.Builder()
    .sslSocketFactory(
        ssl.getSocketFactory(), x509TrustManager)
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(4))
    .build();
```

`ssl` must be created with a `KeyManagerFactory` holding the client private key and `tmf` with the right trust policy; pass the **exact trust manager** used by the `SSLContext`. Never configure `HostnameVerifier((h, s) -> true)`.

OkHttp allows configuring `ConnectionPool`; identity retention across established connections behaves like other transports. `readTimeout` does not replace handshake deadlines or business deadlines; measure Connect/TLS events using `EventListener` when needed. For multipart uploads, body retryability/idempotency remains a separate concern and does not become safe merely because TLS authenticated the client.

## 16. Selecting Client Identity per Partner: Comparing Two Approaches

### Approach A: Separate Client per Destination

```text
Partner A URL ─> RestClient A ─> SSL bundle A ─> alias A / CA A
Partner B URL ─> RestClient B ─> SSL bundle B ─> alias B / CA B
Partner C URL ─> WebClient C  ─> SSL bundle C ─> alias C / CA C
```

Pros: isolates private keys, trust anchors, proxies, pools, timeouts, and metrics. Easy to rotate and lowers risk of sending certificate A to B.

### Approach B: Dynamic Alias Selection Within One Context

```text
Shared SSLContext
  ├─ if peer == host-a -> alias A
  ├─ if peer == host-b -> alias B
  └─ other peer -> no client identity
```

Pros: fewer client objects; supports highly dynamic routing policies. Risks: depends on hostname detection/SNI/proxy/`SSLEngine`, pool reuse, concurrency, callback ordering, and certificate policy. If mapping dynamically by tenant, block bypasses/SSRF and never pick an alias from arbitrary unvalidated host/path input.

**Recommendation for greenfield implementations:** use multiple explicit partner clients/SSL bundles; adopt custom selection only when documented requirements demand it, backed by integration tests verifying the server receives the **right certificate subject/fingerprint** per partner.

## 17. mTLS Through an HTTP Proxy: CONNECT Tunnel vs. TLS Termination

An outbound HTTPS client in a corporate network may be forced through an **explicit HTTP proxy**. For an HTTPS destination, the client typically sets up a **CONNECT tunnel** to `partner.example.invalid:443`, then starts the TLS handshake **inside the tunnel**:

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as HTTP proxy
    participant S as Partner mTLS server
    C->>P: CONNECT partner.example.invalid:443 HTTP/1.1
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,S: TLS handshake through tunnel
    C->>S: ClientHello + SNI
    S-->>C: Server cert + CertificateRequest
    C->>S: Client cert + proof (mTLS)
    Note over S: Verify client cert
    C->>S: HTTPS GET /api/data
    S-->>C: HTTPS 200 JSON
```

**Takeaway:** a CONNECT proxy merely forwards bytes once the tunnel opens; it **does not need** the client's private key and does not replace the server certificate in an end-to-end TLS handshake. The client certificate is still presented to the **partner server** at the far end of the tunnel.

However, the proxy can observe the hostname/port in CONNECT and connection metadata; TLS SNI may also expose the hostname in some setups. Do not assume a proxy tunnel provides complete anonymity.

### 17.1. JDK HttpClient with an HTTP Proxy

```java
ProxySelector proxy = ProxySelector.of(
    new InetSocketAddress("proxy.internal.invalid", 8080));

HttpClient client = HttpClient.newBuilder()
    .proxy(proxy)
    .sslContext(partnerSslContext)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

`partnerSslContext` is the mTLS `SSLContext` for the partner. Proxy auth (`407 Proxy Authentication Required`) is distinct from partner mTLS; `Authenticator`/proxy settings and tunnel behavior depend on transport and policy. Never put proxy passwords into URLs that could be logged.

### 17.2. HTTPS Proxies Create Two TLS Trust Boundaries

If the proxy endpoint itself uses HTTPS, there may be:

1. **Outer TLS** from the Java client to the HTTPS proxy.
2. CONNECT tunnel negotiated over the connection to the proxy.
3. **Inner TLS** from the Java client to the partner server.

TLS identities, CA trust, and hostname verification for the **proxy** and the **partner** are **two separate policies**. Never assume an `SSLContext` holding an mTLS cert for the partner is also the right client identity for the proxy. HTTP libraries vary in HTTPS proxy support and require per-TLS-hop configuration.

### 17.3. What About a TLS-Intercepting Proxy?

A corporate proxy or inspection gateway may **terminate TLS**, creating one TLS session with the client and another with the partner. In that case:

- The **server certificate seen by the client** may be signed by an enterprise proxy CA.
- The client mTLS certificate may be presented to the **proxy** rather than traveling end-to-end to the partner.
- The partner sees the **proxy's client identity** (if the proxy uses outbound mTLS), not the Java client's private-key proof.
- Forwarding `X-Client-Cert`/`X-Forwarded-Client-Cert` headers is not equivalent to end-to-end mTLS and must belong to a formally designed gateway trust model.

If the partner mandates end-to-end mTLS, TLS inspection may be **incompatible**. Configure TLS passthrough/bypass approved by security/network teams or design explicit delegation—never disable certificate checks to get past a proxy.

## 18. mTLS at Ingress, Gateway, or Service Mesh

Java applications sometimes call a local sidecar or service mesh proxy over internal HTTP; the sidecar establishes mTLS to the peer. In this model:

```text
Java app --(local transport)--> sidecar A == mTLS ==> sidecar B --> target service
```

The certificate lives in the sidecar/mesh, not necessarily in the Java keystore. This is **not wrong** if trust boundaries, workload identity, and internal networking are properly secured. Still, distinguish:

- **Application-level mTLS:** the Java process owns the private key and performs the TLS handshake to the target.
- **Mesh mTLS:** the sidecar/agent owns the key and authenticates workloads per the control plane.
- **Gateway termination:** an edge proxy authenticates the client certificate; the backend trusts the gateway over a protected channel.

### 18.1. Verifying Identity After TLS Termination

If a gateway validates a client cert and passes the subject/fingerprint via a header:

- The gateway must **strip/overwrite** any equivalent header sent by external clients.
- The gateway → backend channel must be authenticated/protected.
- The backend must trust identity assertions only from allowlisted gateways, never from the Internet.
- Prefer signed or mTLS-protected identity propagation with anti-spoofing controls.
- Never use a raw CN string in a header as the sole basis for authorization.

The TLS handshake authenticates a certificate; deciding **what that certificate is allowed to do** still belongs to the authorization layer.

## 19. TLS Session Reuse and Connection Pools Determine When Certs Are Selected

`KeyManager.chooseEngineClientAlias` is normally invoked during the TLS handshake of a new connection, not on every HTTP request.

| State | Does alias selection normally run? | Meaning |
|---|---|---|
| Creating new TLS connection | Yes, if server requests client cert | `KeyManager` gets to choose identity |
| Reusing HTTP/1.1 keep-alive connection | No new handshake | Keeps connection's TLS identity |
| HTTP/2 opening new stream on old connection | No per-stream handshake | Multiple requests share one TLS peer identity |
| TLS session resumption | Abbreviated handshake mechanism; cert exchange differs | Do not assume client cert is always reselected/resent |
| Certificate file on disk changes | Does not alter active connections | Must apply a rotation plan |
| Proxy changes between calls | May create a new TLS route/hop | Need right context for each TLS boundary |

**One HTTP/2 connection can carry many streams.** You cannot pick client cert A for stream 1 and client cert B for stream 2 on the same connection already authenticated with identity A. If partners/tenants need distinct identities, separate HTTP clients/connections by mTLS identity and trust boundary.

### 19.1. Client Certificates Are Not HTTP Request Headers

You cannot "switch certs" simply by sending:

```http
X-Client-Certificate-Alias: partner-b
```

That is merely an application header; a server should never trust it as proof of private-key possession. Cert selection happens before or during TLS connection negotiation; if the next request needs a different client identity, it generally needs a connection created with the right SSL context.

## 20. Certificate Rotation Is More Than Replacing a PKCS#12 File

Client certificates expire and can be revoked or change CAs. A non-disruptive rotation plan should include:

1. **Monitor `NotAfter`/`NotBefore`** and alert weeks/days ahead per SLA.
2. **Prepare the new identity** with a fresh key pair, leaf certificate, intermediate chain, and explicit alias.
3. **Partner trusts the new identity/issuer first** or has a valid overlap window; confirm allowlists/certificate mappings.
4. Mount/provision the new keystore via secret manager; verify permissions/passwords/fingerprints.
5. **Initialize a new SSLContext/SSL bundle and HTTP client/pool** if the backend does not support true live reload semantics.
6. Shift traffic gradually, establish new TLS connections with the new cert, and verify the partner sees the right identity.
7. Drain/close the old connection pool with a bounded timeout so in-flight requests finish before the deadline.
8. Revoke/remove the old cert once cutover is verified and update monitoring.
9. Clean up old private keys/material per data retention and security policy.
10. Test rollback to the partner-trusted old identity during the overlap window where applicable.

### 20.1. Why Overwriting the File Is Not Enough

- An `SSLContext` initialized from `KeyManager[]` may cache loaded key material.
- Pools retain already-handshaked TLS connections.
- TLS session caching/resumption may not exchange certs as expected.
- Native SSL providers have their own lifecycles.
- Spring Boot SSL bundle reload support does not mean **every outbound connector** rebuilds itself automatically.

Never put two private keys in a keystore and rely on luck for alias selection. Set explicit aliases/policies and test rotation on the real backend.

### 20.2. Revocation Does Not Instantly Sever Every Connection

Revoking a certificate prevents **new handshakes** when the server performs appropriate revocation checking, yet **already-authenticated** TLS connections can remain active until closed or explicitly terminated by server policy. Never treat deleting a local private key file as proof an identity is revoked everywhere; coordinate CA revocation, server session policy, gateways, and connection draining.

### 20.3. HSM / PKCS#11

When private keys are non-exportable:

- Use the JSSE provider/`KeyStore.getInstance("PKCS11")` with matching config/slot/credentials.
- `KeyManagerFactory` can be initialized from provider-backed key material.
- Certificate/alias selection follows the HSM provider, signing policy, and concurrency limits.
- Test startup, secret rotation, token unplug/slot failover, and shutdown.
- Never export a private key to PEM just to simplify an mTLS example.

Test against the real crypto provider/FIPS mode because not every JDK/native SSL combination supports the same APIs or algorithms.

## 21. Timeouts and Retries When the TLS Handshake Fails

A TLS handshake can fail **before an HTTP status**, yet not every failure is transient.

| Scenario | Characteristics | Retry? |
|---|---|---|
| Wrong trust CA | `PKIX path building failed` or equivalent | No; fix trust policy/cert |
| Hostname mismatch | SAN does not match URI host | No; fix hostname/cert |
| Wrong client private key password | KeyManager initialization fails | No; fix secret/config |
| Expired/unauthorized client cert | Server rejects certificate | Do not retry as-is |
| TLS version/sig algorithm mismatch | `handshake_failure` or `protocol_version` | Do not lower security arbitrarily |
| Proxy CONNECT returns 407 | Proxy authentication | Fix proxy credentials; do not confuse with mTLS |
| Connect timeout | TCP not established | May be transient; bounded retry |
| Network reset mid-handshake | Not necessarily permanent | May retry briefly within deadline |
| Resource Server 401/403 after mTLS | HTTP-level auth/authorization | Handle OAuth/policy separately |
| Resource Server 503 after mTLS | Upstream overload | Bounded HTTP retry if operation is safe |

**Never** catch `SSLHandshakeException` and dynamically build a trust-all `SSLContext` to retry. Doing so turns a security/config alert into an unauthenticated connection.

### 21.1. Handshake Timeout Differs from Connect Timeout

TCP `connectTimeout` protects only TCP connection establishment. The TLS handshake requires a TLS transport deadline/timeout: Reactor Netty provides handshake timeout config; Apache/OkHttp/JDK expose I/O, request, or call timeouts with backend-specific semantics.

An overall business deadline must cover pool acquire, TCP connect, proxy CONNECT, TLS handshake, HTTP response, body decoding, and retries. Never sum independent timeouts and assume that represents a guaranteed SLA.

### 21.2. HTTP POST After TLS Handshake

If failure occurs **before sending request bytes**, a retry carries less risk of side effects. However, generic exception wrappers do not always tell you how many bytes were sent. For POST/PATCH, require idempotency keys, body replayability, and reconciliation when outcomes are uncertain. mTLS authenticates the connection; it does not make business commands idempotent.

## 22. Observing TLS Without Leaking Credentials

Useful metrics/logs:

| Signal | Question answered |
|---|---|
| TLS handshake attempts/failures | Are certificates/trust failing? |
| Handshake latency p50/p95/p99 | Where is the AS/proxy/TLS bottleneck? |
| TLS version/cipher/ALPN | What did both sides negotiate? |
| Allowlisted SNI/target hostname | Is the right endpoint targeted? |
| Client cert expiry days remaining | Is rotation needed soon? |
| **Controlled** client cert fingerprint | Is the right identity version active? |
| Selected alias (test/diagnostic only) | Did KeyManager pick the intended alias? |
| Proxy CONNECT status and latency | Is the proxy blocking before TLS? |
| Pool active/idle/pending | Are connections reused or saturated? |
| HTTP response status and timeout phase | Is the failure in TLS or HTTP? |
| Rotation rollout state | Which pods are on old vs. new certs? |
| TLS session/connection churn | Are there handshake storms during pool rebuilds? |

Never write private keys, passwords, bearer tokens, or full TLS debug transcripts to centralized logs. Certificate subjects/SANs can expose sensitive tenant/workload identities; fingerprints, though derived from public data, can still correlate systems, so log/metric-tag them only within authorized scopes.

### 22.1. JSSE Debug in Restricted Environments

When diagnosing JDK JSSE, you can enable:

```text
-Djavax.net.debug=ssl,handshake,keymanager,trustmanager
```

Use only in **controlled test/staging environments** with a strict time limit and redaction policy, as output can reveal certificate identities, handshake metadata, and sensitive details. Never enable `javax.net.debug=all` broadly in production.

### 22.2. Do Not Put Raw Aliases/Subjects into High-Cardinality Metrics

Prefer bounded labels like `upstream=partner-a`, `error_type=unknown_ca`, `cert_generation=current`, `transport=reactor-netty` instead of arbitrary Subject DNs, SANs, URIs, or private hostnames. Include correlation IDs/trace spans at the application layer without attaching tokens or passwords.

## 23. Error Classification: Identify Which Side Rejected

| Symptom | Most likely cause | What to check |
|---|---|---|
| `UnrecoverableKeyException` at startup | Wrong private-key password or corrupt key entry | Check keystore vs. key password and entry |
| `Keystore was tampered with, or password was incorrect` | Wrong store password/format/path | Check file, format, secret mount |
| `PKIX path building failed` on client | Client does not trust server chain | Truststore, intermediate, CA, SNI |
| `No subject alternative DNS name matching` | Server certificate hostname mismatch | URI hostname, DNS/SAN, proxy |
| `Received fatal alert: unknown_ca` | Peer distrusts the other side's presented chain | Check server/client logs to see which chain |
| `Received fatal alert: bad_certificate` | Peer rejects cert or chain/policy | Alias, issuer, EKU, expiry, mapping |
| `certificate_required` or client cert missing | Client failed to present a cert | Server CertificateRequest, KeyManager selection |
| `handshake_failure` | Generic: version/cipher/key/cert | TLS provider debug, policy/cert details |
| Proxy `407` | Proxy requires authentication | Proxy credentials/CONNECT; do not blindly edit truststore |
| HTTPS HTTP `401/403` | TLS passed; HTTP auth/authorization failed | Bearer/scope/permissions |
| Fails only after switching to HTTP/2 | Pool/ALPN/SSLEngine/provider difference | Test mTLS engine alias + HTTP/2 |
| Fails only after rotation | Old/new connections and cert versions mixed | Rollout/pool drain/peer allowlist |

**Important note:** a TLS `unknown_ca` or `bad_certificate` alert can apply to **either the client's or the server's** certificate depending on which side emitted the alert. Never read an exception string from one side alone and edit the opposite side's truststore. Correlate timestamps with server handshake logs and loggable certificate fingerprints to pinpoint the cause.

## 24. Real-World Troubleshooting Scenarios

### 24.1. Two Partners, One Keystore, Wrong Alias

**Symptom:** Partner A succeeds; Partner B rejects with `bad_certificate`. The JVM holds two valid `PrivateKeyEntry` entries.

**Diagnosis:** Partner B accepts only CA-B, yet `KeyManager` may select the CA-A alias, or B's certificate chain does not satisfy requirements. Inspect `chooseEngineClientAlias`/`chooseClientAlias`, acceptable issuers, EKU, and server-side fingerprint.

**Solution:** separate into two SSL bundles/clients with explicit aliases. If using a custom `KeyManager`, check candidate sets by key type/issuers and test with the real TLS provider.

### 24.2. RestClient Works, WebClient Fails to Present Cert

**Symptom:** Apache-backed `RestClient` with `SSLContext` works; switching to Reactor Netty `WebClient` in the same JVM yields `certificate_required`.

**Diagnosis:** Netty's `SSLEngine` path does not use the same `KeyManager`, or a wrapper overrode `chooseClientAlias` without overriding `chooseEngineClientAlias`; alternatively, `WebClientSsl.apply` may have replaced the connector.

**Solution:** verify the `WebClient` connector, `SslContextBuilder.keyManager`, custom extended key manager, and provider. Have a test server observe the leaf certificate actually presented.

### 24.3. Works Through CONNECT Proxy, Fails Through Inspection Proxy

**Symptom:** Direct mTLS and HTTP CONNECT tunneling work; when a proxy terminates TLS, the upstream reports missing client identity.

**Diagnosis:** The Java client authenticates only to the proxy; the partner sees the proxy's identity or no end-to-end client cert at all.

**Solution:** have network/security teams configure passthrough or formalize delegated identity; never forward an unauthenticated cert header.

### 24.4. New Cert Mounted, Yet Partner Still Sees Old Cert

**Symptom:** Secret mount holds the new cert; partner logs report the old peer certificate serial.

**Diagnosis:** The HTTP pool is reusing TLS sessions or the `SSLContext` loaded the old key material.

**Solution:** apply a new `SSLContext`/SSL bundle, create a new client/pool, drain old connections, and verify session resumption and fresh mTLS handshakes. Do not restart a single config bean and assume all open sockets switch certs.

### 24.5. Raising Connect Timeout Does Not Fix Handshake Failure

**Symptom:** Server immediately returns `unknown_ca`; developer raises connect timeout from 1s to 30s.

**Diagnosis:** Trust/identity errors are **deterministic validation failures**, not slow TCP connects.

**Solution:** verify certificate chains on both sides, alias, trust anchors, and CA allowlist. Do not repeatedly retry the same invalid cert.

## 25. Testing mTLS Must Use a Real TLS Server

A unit test checking `SSLContext != null` proves only context construction—it **does not** prove the server receives the right client certificate.

### 25.1. Required Test Harness

- Separate test CAs for **server** and **client** (can be two different CAs).
- Server leaf certificate with a **DNS SAN matching the test hostname**.
- Server TLS truststore trusting only the appropriate client CA.
- Client keystore containing at least 2 aliases from different client CAs.
- Client truststore trusting only the test server CA.
- Server configured with `needClientAuth=true`, not merely `wantClientAuth=true`.
- HTTPS endpoint reading `SSLSession.getPeerCertificates()`, recording subject/serial/fingerprint in the test fixture.
- Real HTTP client configured via RestClient/Netty/JDK/OkHttp per the lesson's stack.
- Fixtures isolated from production PKI, with no production private keys committed.

### 25.2. Java HttpsServer Requiring a Client Certificate

Skeleton in Java 17 tests, omitting CA/keystore generation:

```java
HttpsServer server = HttpsServer.create(
    new InetSocketAddress("localhost", 0), 0);

server.setHttpsConfigurator(new HttpsConfigurator(serverSslContext) {
    @Override
    public void configure(HttpsParameters params) {
        SSLParameters sslParams =
            getSSLContext().getDefaultSSLParameters();
        sslParams.setNeedClientAuth(true);
        params.setSSLParameters(sslParams);
    }
});

server.createContext("/identity", exchange -> {
    HttpsExchange https = (HttpsExchange) exchange;
    Certificate[] peerCerts =
        https.getSSLSession().getPeerCertificates();

    X509Certificate leaf = (X509Certificate) peerCerts[0];
    String subject = leaf.getSubjectX500Principal().getName();

    byte[] body = subject.getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(200, body.length);
    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.start();
```

`serverSslContext` must hold the **server private key/certificate** and a TrustManager trusting the **client CA**. This uses a test fixture and requires `com.sun.net.httpserver.*` imports, certificate types, server close/shutdown, key generation helpers, and assertions. Never use self-signed wildcard certificates carelessly outside test environments.

### 25.3. Key Assertions

1. Client A presents the matching certificate subject/fingerprint A when calling an endpoint requiring CA-A.
2. Client B presents B; using B's cert against a server trusting only A must fail **before an HTTP response**.
3. A client without a `KeyManager`/private key must fail when the server sets `needClientAuth`.
4. A client with a valid cert whose truststore **distrusts the server** must fail chain validation.
5. Hostname mismatch must fail even when the CA is valid.
6. TLS 1.2 and TLS 1.3 (if supported) must match policy outcomes.
7. Both `SSLEngine`/Netty paths and `SSLSocket`/classic paths must choose the right alias.
8. Proxy CONNECT passthrough still lets the server see the right client cert.
9. A TLS-terminating proxy must not be misrepresented as end-to-end mTLS.
10. Rotation must switch to the new cert when the new client/pool handshakes, while old connections drain.
11. HTTP status 403 after TLS success must **not** be misclassified as a handshake failure.
12. Never log private keys or tokens in any test failure output.

### 25.4. Independent Alias Selection Tests

For `FixedAliasKeyManager`, mock a delegate `X509ExtendedKeyManager` returning aliases by key types/issuers:

| Server request | Target alias | Expected result |
|---|---|---|
| RSA, CA-A | RSA client A/CA-A | `chooseClientAlias` returns A |
| EC, CA-B | RSA client A/CA-A | Returns `null` |
| RSA, CA-B | RSA client A/CA-A | Returns `null` |
| RSA, issuers null | RSA client A | May return A if delegate permits |
| SSLEngine path | Alias A | `chooseEngineClientAlias` works properly |
| Keystore lacks target | Non-existent alias | Returns `null` and test fails meaningfully |

This unit tests selection policy; it does not replace a TLS integration test because signature schemes and providers can impose constraints beyond `getClientAliases`.

## 26. End-to-End Diagnostic Procedure for an mTLS Failure

When production reports `SSLHandshakeException`, work systematically to reduce noise instead of changing everything at once.

### Step 1 — Confirm the Exact Route and TLS Terminator

- Is the URL strictly `https://hostname:port`?
- Does the request go direct, via HTTP CONNECT proxy, HTTPS proxy, or corporate TLS inspection?
- Does the partner verify the certificate at the origin or at a gateway/ingress?
- What is the SNI hostname? Does the reverse proxy/load balancer pick the right virtual host?
- Are there differences in DNS, CA bundles, or proxies across dev, staging, and production?

A CONNECT proxy failing with `407` **before** the TLS handshake can mislead operators into thinking the partner rejected the certificate, when the client never even reached the partner's TLS endpoint.

### Step 2 — Inspect the Identity Store Offline

Run `keytool -list -v` against the mounted PKCS#12:

- Is there a `PrivateKeyEntry` under the right alias?
- Is the certificate currently valid in UTC?
- Does the client leaf cert have EKU `clientAuth` per contract?
- Does the chain include the right intermediate CA/issuer?
- Does the private key password differ from the store password?
- Did the file or file permissions differ between container and host?
- Is the application actually reading the running pod's secret path?

Never dump `client.key` and never put the keystore password on the command line as a quick fix.

### Step 3 — Check Client → Server Trust

- Does the server certificate have a SAN matching the URI hostname?
- Does the Java client's truststore hold the right root/intermediate CA?
- Is `TrustManagerFactory` using the partner truststore or the JVM default?
- Did SNI/ALPN/TLS provider select a different server certificate than intended?
- Is an interception proxy causing the client to see an enterprise CA cert?

If `PKIX path building failed` occurs **on the client**, do not jump to editing the server's client-certificate truststore; usually the client distrusts the **server certificate** it just received.

### Step 4 — Check Server → Client Direction

- Does the server send `CertificateRequest`, and on which TLS endpoint?
- Which alias, if any, did the client `KeyManager` pick?
- Which acceptable CAs/signature schemes did the server advertise?
- Which leaf client certificate did the server actually receive?
- Does the server trust the client's CA, authorize the subject/SAN/workload identity, and accept its EKU/expiry?

If the partner says "we don't see a client cert," verify whether your code actually wired `KeyManagerFactory` into the active `SSLContext`/Netty `SslContext`; adding the partner's CA to the **client truststore** does not supply a private key.

### Step 5 — Test with an Independent Tool Without Trading Away Security

In an **authorized test environment**, an OpenSSL client can test the endpoint:

```bash
openssl s_client \
  -connect partner.example.invalid:443 \
  -servername partner.example.invalid \
  -cert client.crt \
  -key client.key \
  -CAfile partner-server-ca.pem \
  -verify_hostname partner.example.invalid \
  -verify_return_error
```

This tests the TLS handshake using PEM material; it **does not replicate JVM `KeyManager`/alias selection**. Ensure the client chain is provided if intermediates exist, protect the key file, and never run this tool with production credentials on untrusted hosts.

If OpenSSL succeeds while the JDK client fails, focus on the Java keystore, alias selection, JSSE provider, `SSLContext` binding, proxy config, and hostname/SNI instead of blaming the CA without evidence.

### Step 6 — Re-measure After Fixing

Once mTLS succeeds, verify HTTP status/authorization, pool/acquire times, response latency, and retry behavior. TLS success **does not automatically ensure** valid JSON responses, HTTP 200, or business permissions.

## 27. Multi-Partner mTLS Architecture in One Service

### 27.1. Recommended Diagram

```mermaid
flowchart TD
    A["Integration service"] --> B["Partner A adapter"]
    A --> C["Partner B adapter"]
    B --> D["RestClient A + pool A"]
    C --> E["WebClient B + pool B"]
    D --> F["SSL bundle A: alias A + trust A"]
    E --> G["SSL bundle B: alias B + trust B"]
    F --> H["Partner A TLS endpoint"]
    G --> I["Partner B TLS endpoint"]
    J["Secret manager + PKI"] --> F
    J --> G
    K["Metrics + rotation coordinator"] -. "Observe/drain" .-> D
    K -. "Observe/drain" .-> E
```

Adapter responsibilities:

- **Base URL/allowlist:** never let users pick arbitrary TLS peers.
- **Certificate scope:** one mTLS identity matching each partner and its permissions.
- **Transport:** TLS, proxy, pool, and acquire/connect/handshake/read timeouts.
- **HTTP semantics:** method, URI, headers, responses, idempotency, and retries.
- **Observability:** distinguish handshake failures from HTTP 401/403/429/5xx.
- **Lifecycle:** rebuild/rotate `SSLContext` + pool, drain connections, release response bodies.
- **Security:** never share the same client identity across tenants/upstreams against policy.

One certificate may be shared across multiple logical APIs **only when** that identity scope has been approved by PKI/the partner—never share just to "save a keystore."

### 27.2. Limitations That Remain After mTLS Succeeds

mTLS authenticates the TLS peer/workload; it does not replace:

- OAuth2 bearer tokens or API authorization.
- Bulkheads, concurrency quotas, rate limiters, or retry budgets.
- HTTP connection pooling, timeouts, or cancellation.
- Content-Type checks, JSON schema validation, or error decoders.
- Certificate revocation/session termination upon private key compromise.
- SSRF/redirect protection to hosts outside the trust boundary.

### 27.3. Fail Closed and Rollback

If a new identity is not yet accepted by the partner, **stop sending the wrong identity** and switch back to the still-valid old identity within an approved overlap window. Never fall back to a broader-privilege client certificate or disable TLS verification. If a private key is compromised, coordinate CA revocation, gateway policy, and closing existing connections—never just "swap the alias" on the client.

## 28. Common Misconceptions

1. **"Keystore and truststore are the same thing."** False: client identity and server trust are distinct.
2. **"A `.crt` certificate file is enough for mTLS."** False: a matching private key is required.
3. **"Importing the client cert into the client truststore makes the partner trust us."** False: the server must trust the client certificate.
4. **"The alias in PKCS#12 gets sent to the server."** False: the server sees the cert chain and proof, not the alias name.
5. **"The first `PrivateKeyEntry` added will be selected."** No such guarantee exists.
6. **"Picking the right alias guarantees the handshake will succeed."** False: issuer, signature, EKU, trust, hostname, and policy also apply.
7. **"SNI is the client certificate alias."** False: SNI is for server virtual-host selection.
8. **"Hostname verification is optional once we have a truststore."** False: verifying the server hostname is mandatory.
9. **"An `SSLContext` using a private-CA truststore automatically trusts public CA roots too."** False: it normally replaces the trust anchors.
10. **"Trust-all is only dangerous in production; using it in staging is fine."** It masks PKI defects; avoid it and configure a test CA properly.
11. **"`javax.net.ssl.keyStore` is per HTTP client."** False: JVM/system settings can affect multiple clients.
12. **"Applying `RestClientSsl` after a custom request factory keeps that factory intact."** Not guaranteed: Boot may replace the request factory.
13. **"Applying `WebClientSsl` to a custom `ReactorClientHttpConnector` leaves the connector untouched."** Not guaranteed: it may replace the connector.
14. **"A Java `SSLContext` can be passed straight into every Netty SSL API."** False: Netty has its own `SslContext`/builder and providers.
15. **"Overriding `chooseClientAlias` alone is enough for Netty."** False: `SSLEngine` requires `chooseEngineClientAlias`.
16. **"A new HTTP/2 stream automatically selects a new client cert."** False: streams share the existing TLS connection identity.
17. **"Overwriting the `.p12` file immediately updates certs on existing connections."** False: context/pool/session lifecycle still governs them.
18. **"A CONNECT proxy always terminates TLS."** False: standard CONNECT tunnels forward bytes.
19. **"Proxy TLS inspection preserves end-to-end mTLS."** Usually false; there are two TLS hops and a new identity.
20. **"The `X-Client-Cert` header proves possession of a private key."** Not unless it crosses an authenticated, trusted gateway boundary.
21. **"HTTP 403 means the TLS handshake failed."** False: 403 is at the HTTP layer after connecting.
22. **"`bad_certificate` can only come from the client truststore."** False: the peer may be rejecting the client cert.
23. **"Increasing TCP connect timeout will fix `unknown_ca`."** False: trust failures are validation errors.
24. **"mTLS makes POST retries safe."** False: idempotency is independent.
25. **"Once a cert is revoked, all old sockets disconnect immediately."** Not guaranteed.
26. **"Using an HSM means we don't need alias/provider tests."** You still need selection, signature, and slot/PKCS#11 tests.

## 29. Pre-Production mTLS Checklist

- [ ] Identify the actual TLS terminator: origin, CONNECT proxy, inspection gateway, or service mesh.
- [ ] Diagram client/server trust boundaries and private key owners.
- [ ] Obtain PKCS#12/JKS/PEM material from an approved CA/PKI; never use ad-hoc keys.
- [ ] Identity store contains a `PrivateKeyEntry`, matching private key, and complete chain.
- [ ] Client cert has valid subject/SAN, EKU, KeyUsage, validity, issuer, and partner policy compliance.
- [ ] Client truststore has the right server CA, verified out-of-band by fingerprint.
- [ ] Hostname verification and SNI remain active; never use trust-all/`NoopHostnameVerifier`.
- [ ] Select alias explicitly if the keystore contains multiple identities.
- [ ] For async JSSE, ensure custom `KeyManager` implements `chooseEngineClientAlias`.
- [ ] Test server acceptable CAs, RSA/EC/signature schemes, and TLS versions.
- [ ] Use separate `SSLContext`/HTTP client/pool per upstream identity where appropriate.
- [ ] Apply Spring Boot SSL bundles to outbound RestClient/WebClient, not merely `server.ssl`.
- [ ] Verify applying an SSL bundle does not inadvertently overwrite custom proxy/pool/timeout/connector settings.
- [ ] Apache HC5 and Reactor Netty use APIs matching the BOM version.
- [ ] Configure TLS/proxy handshake timeouts and business deadlines; never retry deterministic certificate failures.
- [ ] Enable redirects only via allowlist; never leak identity/tokens to foreign hosts.
- [ ] Mount and manage client certs/private keys, passwords, and truststores with least privilege.
- [ ] Verify HSM/PKCS#11 provider/capacity where used.
- [ ] Maintain dashboards for `NotAfter`, handshake errors, cert generation, and pool state.
- [ ] Prepare rotation overlap windows, rollout of new `SSLContext` + pool, and draining of old connections.
- [ ] Define revocation/incident response procedures that do not keep old connections open indefinitely.
- [ ] Test mTLS success and failure against a **real TLS server** with `needClientAuth=true`.
- [ ] Test wrong alias, missing private key, CA mismatch, hostname mismatch, and expired cert.
- [ ] Test HTTP/2 multiplexing, proxy CONNECT, TLS termination, and rotation.
- [ ] Never log secrets, private keys, bearer tokens, or full handshake debug in production.
- [ ] After mTLS, still enforce HTTP authorization, retries/idempotency, and response body lifecycle.

## 30. Self-Check Questions

1. At which handshake steps does mTLS differ from standard HTTPS?
2. Is a PKCS#12 file containing only the leaf client certificate without a private key sufficient?
3. How does `PrivateKeyEntry` differ from `trustedCertEntry`?
4. Why doesn't the server see the keystore alias name?
5. Where should EKU `clientAuth`, SAN, validity, and chain be verified?
6. What are `KeyManagerFactory` and `TrustManagerFactory` responsible for?
7. Why can initializing `TrustManagerFactory` with a custom truststore drop default public roots?
8. What does selecting a client certificate by acceptable issuers/key types mean?
9. Why must a custom `KeyManager` override both socket and engine client selection?
10. An `SSLContext` holds certs A and B, yet server B accepts only CA-B; how do you reduce misselection?
11. What problem does Spring Boot's `spring.ssl.bundle.jks.partner-a.key.alias` solve?
12. What impact can `RestClientSsl.fromBundle` have on a custom request factory?
13. What impact can `WebClientSsl.fromBundle` have on a custom connector?
14. Which API does JDK `HttpClient` use to receive an `SSLContext`?
15. Does Netty use a raw Java `SSLContext` or Netty `SslContextBuilder`?
16. Which builder does Apache HttpClient 5.5+ provide for classic TLS strategy?
17. How does SNI differ from client alias selection?
18. Does an HTTP CONNECT proxy terminate end-to-end TLS by default?
19. How does corporate TLS inspection change the mTLS trust boundary?
20. Why can't you switch certs for one HTTP/2 stream while keeping the existing TLS connection?
21. If a new certificate is in the secret mount yet the server sees the old serial, what should you check?
22. Which side is typically untrusted when a Java client reports `PKIX path building failed`?
23. Why is HTTP 403 after mTLS not a certificate handshake error?
24. On a TLS alert `bad_certificate`, what extra logs/metadata are needed to pinpoint the cause?
25. Why does private-key compromise require revocation and connection draining rather than just swapping a file?
26. Design a test with two CAs and two client certificates proving the right alias is presented.
27. Propose a configuration for 3 partners having distinct CAs, identities, and proxies.
28. Write a zero-downtime cert rotation procedure covering overlap, reload, and handshake verification.
29. Why do POST retries still require idempotency even after mTLS succeeds?
30. Which metrics would you add to detect cert expiry, handshake storms, and proxy CONNECT failures?

## 31. Official References

- **Oracle Java 17 — JSSE Reference Guide:** SSLContext, KeyManager/TrustManager, X509ExtendedKeyManager, and TLS debug. https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html
- **Java SE 17 — KeyManagerFactory Javadoc:** initializing key managers from keystore/private key. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html
- **Java SE 17 — TrustManagerFactory Javadoc:** trust material and JSSE defaults. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html
- **Java SE 17 — X509ExtendedKeyManager Javadoc:** `chooseEngineClientAlias` and `chooseClientAlias`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509ExtendedKeyManager.html
- **Java SE 17 — KeyStore Javadoc:** PKCS12, `PrivateKeyEntry`, and `trustedCertEntry`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyStore.html
- **Java SE 17 — keytool manual:** inspect/import keys/certificates. https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html
- **OpenSSL 3 — pkcs12:** export/import PKCS#12. https://docs.openssl.org/3.0/man1/openssl-pkcs12/
- **OpenSSL 3 — s_client:** TLS client handshake diagnostics. https://docs.openssl.org/3.0/man1/openssl-s_client/
- **Spring Boot 3.5 — SSL bundles:** named JKS/PKCS12/PEM bundles, key aliases, manager/trust material. https://docs.spring.io/spring-boot/3.5/reference/features/ssl.html
- **Spring Boot 3.5 — Calling REST Services:** RestClient SSL and request factory configuration. https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html
- **Spring Boot 3.5 — RestClientSsl API:** applying a bundle can replace the request factory. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html
- **Spring Boot 3.5 — WebClientSsl API:** applying a bundle can replace the connector. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/reactive/function/client/WebClientSsl.html
- **Apache HttpClient 5.6 — Migration to classic APIs:** `ClientTlsStrategyBuilder`, pooling, and TLS settings. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html
- **Apache HttpClient 5.6 — ClientTlsStrategyBuilder API:** `setSslContext`, `buildClassic`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html
- **Reactor Netty — HTTP Client Reference:** SSL, SNI, pooling, proxies, and timeouts. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Netty 4.1 — SslContextBuilder:** `forClient`, `keyManager`, `trustManager`, providers. https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html
- **RFC 8446 — TLS 1.3:** CertificateRequest, client certificate selection, and handshake. https://www.rfc-editor.org/rfc/rfc8446
- **RFC 5280 — PKIX X.509 Certificate/CRL Profile:** KeyUsage, EKU `clientAuth`, chain validation. https://www.rfc-editor.org/rfc/rfc5280
- **RFC 9110 — HTTP Semantics:** CONNECT tunneling, HTTP requests/responses, proxies. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9113 — HTTP/2:** multiplexing and stream lifecycle. https://www.rfc-editor.org/rfc/rfc9113

**Key Takeaway:** An mTLS client needs **a private key + certificate chain in a keystore** to prove identity and **trust anchors in a truststore** to verify the server. `KeyManager` decides the **client alias at TLS handshake time**, not via an HTTP header; `X509ExtendedKeyManager` must handle both `SSLSocket` and `SSLEngine`. With multiple partners, prefer **dedicated clients/SSL bundles per trust boundary**, control SNI/proxies, rotate contexts and pools properly with lifecycle management, and never disable certificate/hostname verification to dodge configuration errors.
