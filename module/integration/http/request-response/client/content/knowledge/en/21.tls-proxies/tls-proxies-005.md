# Configuring SSL Bundles in Spring Boot

An HTTP client calling an HTTPS service must know **which CA to trust**, **whether to present a client certificate**, **which private key to use**, and **which proxy to route through**. If each client builds its own `SSLContext`, reads keystores directly, and wires its own trust manager, the application ends up with inconsistent TLS configs, hard-to-rotate certificates, and brittle behavior across environments.

**Spring Boot SSL bundles** group named TLS settings into a reusable structure. Applications can declare bundles using JKS/PKCS12 or PEM, then plug them into `RestClient`, `WebClient`, `RestTemplate`, or extract an `SSLContext` for JDK `HttpClient` and other transports. Bundles standardize TLS material; they **do not configure proxies automatically, do not apply globally to every HTTP client, and do not replace hostname verification**.

This lesson belongs to the **TLS and Proxies** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It focuses on configuring SSL bundles for service-integration HTTP clients: truststores, keystores, mutual TLS, per-client wiring, proxies, certificate management, testing, and error handling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what an SSL bundle is and how Spring Boot manages named bundles.
2. Distinguish keystore, truststore, certificate chain, private key, and CA.
3. Declare SSL bundles using JKS/PKCS12 or PEM in `application.yml`.
4. Configure one-way TLS and mutual TLS (mTLS) for HTTP clients.
5. Wire bundles with proper scoping into Spring `RestClient`, `WebClient`, and JDK `HttpClient`.
6. Understand why an SSL bundle is not an HTTP proxy configuration.
7. Plan certificate updates/rotation without leaking resources or causing unnecessary downtime.
8. Test hostname verification, trust chains, client certificates, proxy CONNECT, and common TLS failures.

## 2. What Problem Do SSL Bundles Solve?

An application may call several services:

- A Catalog API using an internal corporate CA.
- A Partner API requiring mutual TLS with a dedicated client certificate.
- A Public API using public CAs trusted by the JVM.
- Another service needing a truststore containing a test-environment CA.

If TLS config is scattered across every HTTP client, swapping a certificate requires editing multiple places. Spring Boot SSL bundles let you name a configuration set and look it up by name.

~~~text
                 application.yml / config
                          |
                          v
                 Spring Boot SSL bundles
                    /            \
                   /              \
             partner-mtls       internal-ca
             - keystore         - truststore
             - truststore       - TLS options
             - TLS options
                   |                |
                   v                v
              WebClient          RestClient
                   |
                   v
             TLS connection
                   |
                   v
             Remote HTTPS API
~~~

An SSL bundle describes the required TLS ingredients:

- **Key material:** certificate and private key the client can present to the server.
- **Trust material:** CA/certificates the client trusts when verifying the server certificate.
- **SSL options:** TLS settings such as enabled protocols and cipher suites supported per API/version.
- **SSLContext:** the resulting TLS object attachable to compatible transports.

A bundle is a **named TLS configuration**, not a connection pool and not a proxy definition. The HTTP client/transport remains responsible for creating sockets, performing the TLS handshake, verifying the endpoint, and managing connections.

## 3. How Do Keystores and Truststores Differ?

| Component | What does it hold? | What is it used for? |
| --- | --- | --- |
| **Keystore** | Private key and certificate chain of the client (or server) itself | Presenting client identity when the server requires mTLS |
| **Truststore** | CA certificates or trusted certificates | Verifying the certificate chain presented by the server |
| **Private key** | Secret key matching the client certificate | Proving the client owns the identity during the handshake |
| **Client certificate** | Public certificate and identity info | Sent to the server when client authentication is requested |
| **CA certificate** | Issuing authority's certificate | Verifying signatures along the certificate chain |

### One-Way HTTPS (Server Authentication)

In ordinary HTTPS:

1. The server presents its certificate.
2. The client checks the chain signature against its truststore/trust manager.
3. The client checks whether the URL hostname matches a Subject Alternative Name (SAN) in the certificate.
4. Both sides negotiate the TLS session.

The client typically **does not need its own keystore** here. It needs a custom truststore only when the server uses an internal CA absent from default trust material.

### Mutual TLS (mTLS)

With mTLS, the server also asks the client to prove its identity:

1. The client verifies the server certificate via its truststore.
2. The server sends a client certificate request.
3. The client selects the appropriate certificate/private key from its keystore.
4. The client proves private key possession during the handshake.
5. The server validates the client certificate against the server's truststore/policy.

~~~text
Client                                             Server
  |                                                  |
  |<------------- Server Certificate ----------------|
  |                                                  |
  | Verify CA chain + hostname                       |
  |                                                  |
  |<------------- CertificateRequest ----------------|
  |                                                  |
  | Client Certificate + proof of private key        |
  |------------------------------------------------->|
  |                                                  |
  |                         Verify client certificate|
  |                                                  |
  |<=============== TLS session ====================>|
~~~

**Do not swap their roles:** the client's truststore trusts the server; the client's keystore presents client identity. Putting the same certificate into both places does not configure mTLS properly.

## 4. Choosing an SSL Bundle Type: JKS/PKCS12 or PEM?

Spring Boot supports declaring SSL bundles in two main groups:

| Bundle type | Input material | Best when |
| --- | --- | --- |
| **JKS bundle** | Java KeyStore, including JKS or PKCS12 | Certificates/private keys are already packaged in keystore/truststore files |
| **PEM bundle** | Separate PEM certificate and private key files | Provisioning emits PEM files, container/secret mounts |

**PKCS12** typically uses `.p12` or `.pfx` extensions and can hold private keys and certificate chains. **JKS** is the traditional Java keystore format. **PEM** is Base64-encoded text with markers like `BEGIN CERTIFICATE` or `BEGIN PRIVATE KEY`.

File format does not determine security strength. Protecting private keys, passwords, and file read permissions matters far more than choosing JKS vs. PEM.

### When to Choose JKS/PKCS12

- Operations already provision `.p12` files containing client keys and chains.
- Truststores are managed as hardened security artifacts.
- You want keys, certificates, and aliases kept in a single keystore.
- Compatibility with existing Java/`keytool` workflows is needed.

### When to Choose PEM

- Certificates and private keys are mounted separately from a secret manager or orchestrator.
- Automated issuance tools output `.crt`/`.pem` and `.key` files.
- You want to update certificate chains/private keys by swapping mounted files.
- Existing TLS infrastructure manages PEM rather than Java keystores.

Do not convert formats merely to use SSL bundles if your current provisioning workflow already meets security and operational requirements.

## 5. Declaring a JKS/PKCS12 SSL Bundle in application.yml

The example below configures an **mTLS client** for a Partner API. The client holds its own certificate/private key and trusts the partner's CA:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        partner-mtls:
          key:
            alias: integration-client
            password: ${PARTNER_KEY_PASSWORD}
          keystore:
            location: file:/etc/integration/tls/partner-client.p12
            password: ${PARTNER_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/integration/tls/partner-trust.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

In real configurations, password placeholders must be populated from the environment or a secret manager—never commit real passwords to the repository. Names like `PARTNER_KEY_PASSWORD`, `PARTNER_KEYSTORE_PASSWORD`, and `PARTNER_TRUSTSTORE_PASSWORD` merely represent secrets injected from the environment.

Meaning:

- `partner-mtls` is the bundle name; the application references this exact name when wiring clients.
- `key.alias` selects the entry containing the private key/client certificate when the keystore holds multiple entries.
- `key.password` is the password protecting the private key entry if it differs from the keystore password.
- `keystore.location` points to the file holding the client's key and certificate chain.
- `truststore.location` points to the truststore containing the CAs the client uses to verify the server.
- `type` specifies the store format; for PKCS12 files, use `PKCS12`.
- Passwords come from environment variables or secret injection, never committed in plaintext.

If a client **does not use mTLS**, configure only the truststore when replacing default trust material. Never declare a keystore merely because the URL uses HTTPS.

### Example Using Only a Custom Truststore

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        internal-ca:
          truststore:
            location: file:/etc/integration/tls/internal-ca.p12
            password: ${INTERNAL_CA_PASSWORD}
            type: PKCS12
~~~

This bundle supplies only trust material. The client validates server certificates against the configured CA without presenting a client certificate.

### Resource Path Notes

- `classpath:` suits resources packaged inside the app, though production private keys should generally be mounted from a controlled secret store.
- `file:` suits files deployed/mounted in the runtime environment.
- Paths must exist and the process must have read permissions.
- Never hardcode developer-machine absolute paths in production config.
- Never put real passwords into committed YAML files.

## 6. Declaring an SSL Bundle from PEM

If certificates and private keys are managed as separate files, use a PEM bundle:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        partner-mtls:
          keystore:
            certificate: file:/etc/integration/tls/client-chain.crt
            private-key: file:/etc/integration/tls/client.key
            private-key-password: ${PARTNER_KEY_PASSWORD}
          truststore:
            certificate: file:/etc/integration/tls/partner-ca.crt
~~~

In this configuration:

- `keystore.certificate` contains the client certificate and required chain.
- `keystore.private-key` points to the matching private key.
- `private-key-password` is needed only when the private key is encrypted with a password.
- `truststore.certificate` supplies trusted CA/certificates to verify the server.

PEM format must match the key and certificate types supported by Spring Boot/JVM. Verify chains, key encodings, and algorithms rather than assuming every custom PEM format parses identically.

### Configuring Only a PEM Truststore

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        internal-api:
          truststore:
            certificate: file:/etc/integration/tls/internal-root-ca.pem
~~~

Here the client only needs to trust an internal CA when verifying the server. No client private key is configured, so mTLS is not performed.

## 7. TLS Options: Protocols, Ciphers, and Compatibility Limits

An SSL bundle can carry TLS options supported by Spring Boot and `SSLContext`. Example protocol configuration:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        partner-mtls:
          options:
            enabled-protocols:
              - TLSv1.3
              - TLSv1.2
~~~

Enable only protocols permitted by organizational security policy and the target server. TLS 1.3 should be preferred where supported; TLS 1.2 may still be needed for some partners. Never enable SSLv3, TLS 1.0, or TLS 1.1 for new systems.

Cipher suites must match the TLS version, JDK provider, and server. Hardcoding a rigid cipher list can break handshakes across runtime upgrades. Unless specific cipher restrictions apply, consider letting the JVM/provider choose its safe default set.

**SSL bundles are not a place to disable hostname verification.** Hostname verification must remain enabled. If a certificate lacks a SAN matching the hostname, issue a proper certificate or call the covered hostname; never disable verification to make requests succeed.

## 8. Using an SSL Bundle with Spring RestClient

Spring Boot integrates SSL bundles into `RestClient.Builder`. Example with a Spring Boot release providing `RestClientSsl` (Boot 3.2+):

~~~java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerRestClientConfiguration {

    @Bean
    RestClient partnerRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner-mtls"))
                .build();
    }
}
~~~

`RestClientSsl.fromBundle(...)` creates a customizer configuring TLS from the registered bundle. The Spring Boot-managed builder is configured per auto-configuration and the request factory present on the classpath.

### Things to Verify

- Your Spring Boot version/dependencies provide `RestClientSsl`.
- Which request factory `RestClient` uses (JDK, Apache, Jetty, or another implementation).
- Whether that request factory receives `SSLContext`/options from the bundle in your release.
- If constructing a custom request factory manually, whether the SSL bundle is passed to the transport's TLS config.

Never create a new `RestClient` per request. Use reusable beans and a connection pool sized for traffic.

## 9. Using an SSL Bundle with Spring WebClient

For `WebClient` and Reactor Netty, Spring Boot provides `WebClientSsl` to apply bundles:

~~~java
import org.springframework.boot.autoconfigure.web.reactive.function.client.WebClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class PartnerWebClientConfiguration {

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            WebClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner-mtls"))
                .build();
    }
}
~~~

This integration applies the SSL bundle to the Boot-supported HTTP connector. In real applications, verify the active transport and any other customizers registered on `WebClient.Builder`.

### Combining Pool, Timeouts, and SSL

TLS is only one piece of an HTTP client. `WebClient` still needs pooling, connect timeout, response timeout, and required deadlines. If building a custom Reactor Netty connector manually, attach the `SSLContext` from the bundle using the API for your Reactor Netty/Spring Boot release; never assume a custom connector automatically picks up builder customizers.

`ConnectionProvider` must be managed with the application lifecycle and disposed at shutdown if created by your application. Never create a new pool per request.

## 10. Using an SSL Bundle with JDK HttpClient

JDK `HttpClient` accepts an `SSLContext`. You can obtain `SSLContext` from a bundle via `SslBundles`:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PartnerJdkClientConfiguration {

    @Bean
    HttpClient partnerJdkHttpClient(SslBundles sslBundles) {
        SslBundle bundle = sslBundles.getBundle("partner-mtls");

        return HttpClient.newBuilder()
                .sslContext(bundle.createSslContext())
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }
}
~~~

`SslBundles.getBundle(name)` fetches the configured bundle. `createSslContext()` builds an `SSLContext` from the bundle's key/trust managers and options. JDK `HttpClient` still manages ALPN, connection reuse, and HTTP protocol negotiation based on endpoint capabilities.

**Note:** standard JDK `HttpClient` APIs do not expose separate setters for every Spring Boot bundle TLS option. If fine-grained `SSLParameters` are needed, check JDK API/version behavior; never disable hostname verification or trust validation.

## 11. Using SslBundles and SslBundle Directly

When wiring a transport lacking a Spring Boot customizer, retrieve the bundle directly:

~~~java
import javax.net.ssl.SSLContext;
import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;

public final class TlsContextFactory {
    public SSLContext createPartnerContext(SslBundles bundles) {
        SslBundle bundle = bundles.getBundle("partner-mtls");
        return bundle.createSslContext();
    }
}
~~~

Key APIs:

| API | Role |
| --- | --- |
| `SslBundles` | Registry of configured bundles in the application |
| `SslBundles.getBundle(name)` | Retrieves a bundle by name |
| `SslBundle` | Represents the assembled SSL configuration |
| `SslBundle.getStores()` | Accesses store material |
| `SslBundle.getManagers()` | Accesses key/trust managers |
| `SslBundle.getOptions()` | Accesses TLS options |
| `SslBundle.createSslContext()` | Creates an `SSLContext` matching the bundle |

Avoid manually initializing `KeyStore`, `KeyManagerFactory`, and `TrustManagerFactory` in multiple places when bundles already handle it. Use a single configuration source to minimize drift across clients.

### When a Transport Needs a Dedicated SSLContext or TLS Strategy

Some HTTP clients/transports require a separate `SSLContext`, SSL socket factory, or TLS strategy. You can feed the bundle's `SSLContext` if the transport API supports it:

~~~text
Spring SSL bundle
      |
      v
  SSLContext
      |
      +--> JDK HttpClient sslContext(...)
      |
      +--> Apache HttpClient TLS strategy / socket factory
      |
      +--> Netty SslContext/SSL provider integration
~~~

Not every transport accepts `javax.net.ssl.SSLContext` directly; Netty uses its own `io.netty.handler.ssl.SslContext` type. Use a version-compatible adapter while preserving hostname verification and trust validation on the transport.

## 12. One Bundle per Dependency or One Shared Bundle?

Do not default every service to the same truststore and client certificate.

| Organization model | When appropriate | Risk |
| --- | --- | --- |
| One shared bundle app-wide | Services share the same trust domain and client identity | May expose a broad client certificate to multiple partners |
| Separate bundle per partner | Each partner has its own CA or client identity | More bundles requiring rotation management |
| Bundle per environment | Dev/test/prod use different CAs and certificates | Must prevent mixing trust material across environments |
| Bundle per tenant | Only when identity and secrets are explicitly tenant-isolated | Increases complexity and cache/credential isolation risks |

Example:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        catalog-ca:
          truststore:
            location: file:/etc/app/tls/catalog-trust.p12
            password: ${CATALOG_TRUST_PASSWORD}
            type: PKCS12
        payment-mtls:
          key:
            alias: payment-client
            password: ${PAYMENT_KEY_PASSWORD}
          keystore:
            location: file:/etc/app/tls/payment-client.p12
            password: ${PAYMENT_STORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/app/tls/payment-trust.p12
            password: ${PAYMENT_TRUST_PASSWORD}
            type: PKCS12
~~~

The Catalog client needs only CA trust; the Payment client uses its own client identity. Separating bundles limits the scope of certificates presented to each service.

## 13. Proxies Are Configured Separately from SSL Bundles

An SSL bundle defines TLS material. An **HTTP proxy** is a separate network hop that must be configured on the HTTP transport.

~~~text
HTTP client
    |
    | TCP to proxy
    v
HTTP proxy
    |
    | CONNECT partner.example.com:443
    v
TLS handshake with partner
    |
    v
HTTPS request
~~~

For HTTPS over an HTTP proxy, the client typically opens a tunnel via `CONNECT`, then runs the TLS handshake to the origin inside the tunnel. The proxy may simply forward TLS bytes; in that case, the client still verifies the origin's certificate.

### Proxy TLS Inspection

Some corporate proxies terminate the client's TLS and generate a fresh certificate for the origin. When that happens:

- The client effectively sees a certificate signed by the proxy.
- The client's truststore must trust the inspection CA under enterprise security policy.
- Hostname verification must still match the origin hostname.
- The proxy can inspect decrypted HTTP content; use only if permitted by organizational policy.
- Understand how sensitive data, tokens, and client certificates may be handled at the proxy.

**Never add a proxy's CA to the truststore just to silence an error** without confirming the proxy is managed and authorized by your organization. Never use a trust-all manager.

### Configuring a Proxy in Reactor Netty

Proxies are configured on the transport, for example:

~~~java
import reactor.netty.transport.ProxyProvider;

HttpClient proxied = HttpClient.create()
        .proxy(spec -> spec
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.internal.example")
                .port(8080));
~~~

This is an illustrative HTTP proxy config. Authentication, non-proxy hosts, CONNECT timeouts, and TLS inspection must be configured per policy and your transport/version API. Never put proxy usernames/passwords in source code.

## 14. Hostname Verification and Certificate Chains

TLS trust validation involves multiple steps:

1. Server presents its leaf certificate and intermediate chain.
2. Client verifies the certificates are within their validity dates.
3. Client verifies chain signatures trace to a trusted anchor.
4. Client verifies the URL hostname matches a SAN in the leaf certificate.
5. Client verifies algorithms, key usages, and other TLS constraints per provider.

Common errors:

| Error | Possible cause | Resolution |
| --- | --- | --- |
| `PKIX path building failed` | Missing right CA, missing intermediate, or broken chain | Inspect chain and truststore |
| `unable to find valid certification path` | JVM cannot build chain to trust anchor | Add approved CA or fix server chain |
| `No subject alternative DNS name matching` | URL hostname mismatches SAN | Use right hostname or reissue certificate |
| `CertificateExpiredException` | Leaf/intermediate/CA expired | Rotate certificate and check clock |
| `bad_certificate` / handshake alert | Client cert rejected by server | Check mTLS identity, chain, EKU, and server trust |
| `handshake_failure` | Incompatible protocol/cipher/key algorithm or server policy rejection | Inspect TLS negotiation and config |
| `UnrecoverableKeyException` | Wrong password/alias/private key | Check keystore and key password |

### SAN Matters More Than Common Name

For modern certificates, hostname verification relies on **Subject Alternative Name (SAN)**. Never fall back to legacy Common Name or disable hostname verification to bypass errors. If the client calls `api.partner.example`, the certificate must carry the matching DNS SAN.

### Trusting All Certificates Is an Anti-Pattern

Never use:

- A `TrustManager` accepting all certificates.
- `NoopHostnameVerifier`.
- Disabling endpoint identification algorithm.
- Disabling certificate validation in production.

Such configurations encrypt the wire while failing to verify server identity, leaving the door open to man-in-the-middle attacks.

## 15. Managing Passwords and Private Keys

Private keys are high-value secrets. Practices:

- Fetch passwords from a secret manager, secret mount, or secure platform injection.
- Restrict certificate/private key file permissions to the required process/service.
- Never commit `.p12`, `.pfx`, `.key`, or passwords to Git.
- Never log passwords, private keys, or keystore contents.
- Use distinct certificates per partner/environment when trust boundaries differ.
- Maintain a revocation plan when a key is exposed or compromised.
- Avoid baking private keys into immutable container images when runtime secret mounts are available.

Password placeholders in examples merely indicate secrets injected from the environment; they do not make secrets secure by themselves. Protect environment variable sources and process access.

## 16. Rotating and Reloading SSL Bundles

Certificates expire. A sound rotation workflow prepares the new certificate before the old one expires:

~~~text
T-30 days: Issue new certificate
      |
      v
T-14 days: Add new CA/chain to trust if overlap is needed
      |
      v
T-7 days: Update client certificate/key in secret store
      |
      v
Reload/rebuild SSLContext and create new connections
      |
      v
Verify handshakes, mTLS, and telemetry
      |
      v
Once stable: revoke/remove old certificate per policy
~~~

Spring Boot supports reloading SSL bundles in compatible versions. When using file resources and enabling version-supported reload features, the app can detect bundle updates and invoke registered handlers to recreate TLS components. Check the documentation for your **exact Spring Boot release** regarding `reload-on-update` and `SslBundles` update handlers before enabling; never assume every release shares the same API.

Even when a bundle updates:

- A new `SSLContext` affects only new handshakes/connections created from that context.
- Open TCP/TLS connections may keep using existing sessions.
- Connection pools may retain old idle connections; apply an appropriate drain/evict strategy.
- Clients/transports may need to be rebuilt or fed the updated `SSLContext` via an update handler.
- Never abruptly kill in-flight connections without a graceful shutdown plan.

### Avoid Disruption Across Two Certificate Generations

If a server switches CAs abruptly before clients trust the new CA, older clients fail handshakes. Usually an **overlap trust** phase is needed: clients trust both old and new CAs, the server deploys the new certificate, all clients are verified updated, and only then is the old CA retired on schedule.

With mTLS, the partner must also trust the new client certificate before the client begins presenting it. Two-sided coordination is an operational requirement—swapping a local file alone cannot solve it.

## 17. Verifying Bundles and TLS Material Before Running the App

### Inspecting Keystore Contents with keytool

~~~bash
keytool -list -v -keystore partner-client.p12 -storetype PKCS12
~~~

This checks aliases, entry types, certificate chains, and expiration dates. Never pass passwords directly on the command line in environments that log commands; let the tool prompt interactively or use approved secret handling.

### Checking Server Certificate and Hostname with OpenSSL

~~~bash
openssl s_client \
  -connect partner.example.com:443 \
  -servername partner.example.com \
  -showcerts \
  -verify_return_error
~~~

This shows the chain presented by the server and verification against OpenSSL's truststore. OpenSSL's truststore **is not necessarily identical to the JVM truststore**; success here does not prove the Java app trusts the same chain.

### Checking HTTPS Through a Proxy

~~~bash
openssl s_client \
  -proxy proxy.internal.example:8080 \
  -connect partner.example.com:443 \
  -servername partner.example.com \
  -showcerts
~~~

This diagnoses the proxy CONNECT path. It does not replace testing with the real HTTP client, especially when the proxy uses authentication or TLS inspection.

## 18. Testing Spring Boot SSL Bundles

Include both configuration checks and integration tests:

| Test | How | What to confirm |
| --- | --- | --- |
| Bundle exists | Inject `SslBundles`, call `getBundle("partner-mtls")` | Bundle name and config loaded |
| JKS/PKCS12 opens | Load context via bundle | Password, type, and alias valid |
| PEM parses | Load context via bundle | Compatible certificate/private key |
| Valid server CA | Call test HTTPS server with trusted CA | Handshake succeeds |
| Untrusted server CA | Call server with untrusted CA | Handshake fails |
| Wrong hostname | Call hostname not matching SAN | Hostname verification fails |
| mTLS missing client cert | Server requires client auth | Handshake rejected |
| mTLS valid cert | Client uses right bundle | Server receives right client identity |
| Expired certificate | Use expired test cert | Clear handshake failure |
| Proxy CONNECT | Use test proxy | Tunnel and TLS to origin work |
| TLS inspection | Test proxy CA trusted | Client verifies proxy chain per policy |
| Rotation | Swap material, update bundle | New connections use new certificate |
| Pool reuse | Multiple calls to same origin | No unnecessary handshakes |

### Unit Test Loading a Bundle

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SslBundleConfigurationTest {

    @Autowired
    SslBundles sslBundles;

    @Test
    void partnerBundleIsAvailable() {
        assertThat(sslBundles.getBundle("partner-mtls")).isNotNull();
        assertThat(sslBundles.getBundle("partner-mtls")
                .createSslContext()).isNotNull();
    }
}
~~~

This test verifies that the bundle is registered and creates an `SSLContext`; it **does not prove** hostname verification, server trust, mTLS, or proxy routing work. Those require integration tests with test certificates and TLS-configured servers.

## 19. Diagnosing by Symptom

| Symptom | Questions to check | Remediation steps |
| --- | --- | --- |
| Bundle not found | Does bundle name match YAML and active profile? | Check config imports/profiles/typos |
| Cannot read file | File path, mount, read permissions? | Check container mounts and permissions |
| Wrong keystore password | Is store password or private key password wrong? | Check each password and alias |
| Incomplete certificate chain | Were intermediate CAs sent/selected? | Check chain in keystore/server |
| Server certificate untrusted | Does truststore have the right root/intermediate CA? | Add approved CA or fix server chain |
| Hostname mismatch | Is URL host present in SAN? | Fix URL or issue proper certificate |
| mTLS rejected | Are client cert, EKU, chain, and server trust right? | Coordinate with partner to verify identity |
| Handshake fails only in prod | Do CA/proxy/TLS policy/runtime differ from dev? | Compare chains, proxies, JDK, and TLS options |
| RestClient works, WebClient fails | Do both transports use the same SSLContext? | Check request factory/connector wiring |
| JDK client differs from Apache | Do provider, protocols/ciphers, or default truststore differ? | Compare TLS configs and telemetry |
| Old certificate used after rotation | Does pool still hold old sockets/sessions? | Rebuild context/pool and drain connections |
| Proxy returns 407 | Missing/wrong proxy authentication | Configure proxy creds separately; do not touch truststore |
| Proxy CONNECT timeout | Proxy host/port/ACL or timeout? | Inspect route and proxy logs |

Never leave full TLS debug logs enabled in production without evaluating sensitive data exposure and overhead. If enabled temporarily, bound duration, access, and storage, and turn it off once diagnosed.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing keystore and truststore | Client fails to present cert or distrusts server | Clarify each store's role |
| Using one client cert for every partner | Unnecessarily broad identity scope | Dedicated bundle per trust domain |
| Committing passwords/private keys | Credential leak | Secret manager/secure mounts |
| Using trust-all | Encrypted wire without server verification | Trust right CA and keep hostname verification |
| Disabling hostname verification on SAN mismatch | Exposes to MITM attacks | Fix endpoint/certificate |
| Assuming SSL bundle configures proxies | Requests route wrongly or fail CONNECT | Configure proxy on transport |
| Using classpath for production private keys | Secrets baked into artifacts/images | Mount runtime secrets |
| Wiring bundle to one client while forgetting another | Inconsistent TLS behavior | Wire explicitly per bean |
| Replacing cert while keeping old pool indefinitely | Old connections keep old TLS session/cert | Rotate with overlap and drain |
| Enabling arbitrary protocols/ciphers | Handshake failures or weakened security | Follow policy and endpoint compatibility |
| Assuming OpenSSL success means JVM success | Truststores/providers differ | Test with actual JVM and transport |
| Creating SSLContexts ad-hoc everywhere | Scattered config, hard rotation | Use named SSL bundles |

## 21. Production Checklist

- [ ] Every SSL bundle has a clear name and purpose per dependency/trust domain.
- [ ] Keystore (client identity) and truststore (server trust) are clearly separated.
- [ ] Certificate/private key files are mounted from secure sources, never committed to repo.
- [ ] Passwords come from secret injection; zero real values in YAML.
- [ ] Certificate chains are complete, unexpired, SAN-matched, with proper key usages.
- [ ] TLS protocols/ciphers comply with org policy and endpoint capabilities.
- [ ] Hostname verification and trust validation are always enabled.
- [ ] Bundles are wired into the exact RestClient/WebClient/JDK/transport beans.
- [ ] Proxies are configured separately and trust only approved inspection CAs.
- [ ] Connection pools have clear lifecycles, timeouts, and drain strategies.
- [ ] Rotation, trust overlap, and SSLContext/pool update plans exist.
- [ ] Tests cover trusted/untrusted CA, hostname mismatch, expired cert, mTLS, and proxy CONNECT.
- [ ] Logs exclude passwords, private keys, tokens, and sensitive certificate material.
- [ ] Alerts watch approaching cert expirations and handshake failures.

## 22. Self-Check Questions

1. Which components does a Spring Boot SSL bundle group together?
2. How do the roles of a truststore and a keystore differ?
3. For one-way HTTPS using default public CAs, does the client necessarily need a client keystore?
4. In mTLS, where do the client certificate and private key reside?
5. Why can a certificate with a valid trust chain still be rejected for hostname mismatch?
6. When should you pick JKS/PKCS12 vs. PEM?
7. What are `SslBundles.getBundle(name)` and `SslBundle.createSslContext()` used for?
8. What do `RestClientSsl.fromBundle(...)` and `WebClientSsl.fromBundle(...)` wire up?
9. Does an SSL bundle configure an HTTP proxy automatically?
10. When a TLS inspection proxy is used, which CA must the client trust per policy?
11. Why must you never use trust-all or `NoopHostnameVerifier` to work around PKIX errors?
12. After replacing a certificate, why might a connection pool keep using the old TLS connection?
13. Why is a test verifying only `createSslContext()` insufficient to prove mTLS?
14. When a server certificate is missing an intermediate CA, where should the fix be made?
15. What must client and partner coordinate when rotating a client certificate?

**Suggested Answers:** (1) Key/trust material, TLS options, and `SSLContext`. (2) Truststore verifies the server; keystore presents client identity. (3) No. (4) In the client's keystore. (5) The SAN may not match the URL hostname. (6) Based on existing material formats and provisioning workflows. (7) Fetch a bundle by name and create an `SSLContext`. (8) Apply the bundle to the corresponding client builder. (9) No, proxy is a separate transport config. (10) The organization-approved inspection CA, while still verifying hostnames. (11) It disables server identity verification and opens MITM risk. (12) Already-open connections do not rerun the handshake. (13) It hasn't tested server/client trust, hostname checks, or real certificate exchange. (14) Serve the complete chain from the server or fix deployed chain; don't blindly trust leaves. (15) The server must trust the new client certificate before the client switches to presenting it; an overlap window is needed.

## References

- [Spring Boot Reference — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, JKS/PEM, SSL bundle registry, and wiring into HTTP clients.
- [Spring Boot API — SslBundles](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ssl/SslBundles.html): retrieving SSL bundles by name.
- [Spring Boot API — SslBundle](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ssl/SslBundle.html): stores, managers, options, and creating `SSLContext`.
- [Spring Boot API — RestClientSsl](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html): applying SSL bundles to `RestClient`.
- [Spring Boot API — WebClientSsl](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/autoconfigure/web/reactive/function/client/WebClientSsl.html): applying SSL bundles to `WebClient`.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshakes, certificates, and TLS authentication.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): service identity and hostname verification.
- [Java KeyStore Tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html): inspecting and managing keystores/certificates.

**Key Takeaway:** SSL bundles centralize **named TLS material and options**, yet the application must still wire the bundle into the right HTTP transport, configure proxies separately, preserve hostname verification, and protect private keys. A configuration is complete only after testing trust chain, hostname, client certificate (if mTLS), proxy routing, and rotation workflows.
