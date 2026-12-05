# TLS for Application Connections and Certificate Verification

## 1. Goal: Encrypted Cassandra Connections with Verified Server Identity

In **Spring Data Cassandra**, an application can access Apache Cassandra using entity mappings, repositories, `CassandraTemplate`, or CQL statements through the Java Driver. Regardless of the data-access API, all read/write operations depend on the network connection between the **Java Driver** and Cassandra nodes. If the transport channel is unprotected, credentials and query payloads can be exposed or tampered with by an actor able to observe network traffic.

**TLS (Transport Layer Security)** protects the application–Cassandra connection at the transport layer. A truly secure configuration must satisfy **all three conditions**:

1. **Encryption** of data over TLS with appropriate protocol versions and cipher suites.
2. **Certificate chain validation** of the server up to a CA/trust anchor explicitly trusted by the application.
3. **Endpoint identity verification**: the DNS name or IP address the client intends to reach must match a valid identifier on the server certificate.

This article belongs to the **Security** chapter and focuses on configuring TLS and **certificate verification** for Spring Data Cassandra applications—not stopping at merely toggling `ssl.enabled`. By the end, you should be able to build a truststore, explain the difference between one-way TLS and mTLS, evaluate Java Driver configurations, test failures with invalid certificates, and plan certificate rotation while preserving availability.

> **Core takeaway:** an encrypted connection is **not enough**. If the client accepts every certificate or skips hostname checks, a man-in-the-middle can still present a certificate for a different server and read/modify data over a TLS connection the client mistakenly trusts.

## 2. Where Does TLS Sit in the Spring Data Cassandra Architecture?

```mermaid
flowchart LR
    A[Spring Boot Application] --> B[Repository / CassandraTemplate]
    B --> C[Java Driver / CqlSession]
    C -->|TLS + certificate and hostname verification| D[Cassandra node A]
    C -->|TLS + certificate and hostname verification| E[Cassandra node B]
    C -->|TLS + certificate and hostname verification| F[Cassandra node C]
    D <--> G[Other replicas]
    E <--> G
    F <--> G
```

When an application calls `repository.findById(id)` or `cassandraTemplate.selectOne(...)`, Spring Data delegates the operation to the Java Driver. The Driver may open **multiple connections to multiple nodes** based on topology, load balancing, and consistency level. Therefore, certificate validation must hold for **every endpoint the driver actually connects to**, not just the first contact point.

Distinguish two distinct channels clearly:

| Channel | Who Connects to Whom? | Configuration Goal |
|---|---|---|
| **Client-to-node / native transport TLS** | Application via Java Driver ↔ Cassandra node | Encrypt application data and verify node identity; this is the main scope of this article. |
| **Internode TLS** | Cassandra node ↔ Cassandra node | Protect communication between replicas/nodes; configured separately in Cassandra. |

Enabling client-to-node TLS **does not automatically** enable internode TLS. Conversely, configuring internode TLS does not guarantee the Java application is using TLS connections.

In addition to TLS, Cassandra has **authentication and authorization**. TLS authenticates the server and protects the transport; read/write permissions by role, keyspace, and table must still be configured at the Cassandra layer. An mTLS client certificate does not automatically replace login or permission controls unless the system explicitly configures a corresponding authentication mechanism.

## 3. How Certificates, CAs, Truststores, and Keystores Differ

A Cassandra server typically presents a **leaf certificate** and, when needed, **intermediate CA** certificates. The application must validate the certificate path to a configured **trust anchor**. Server certificates usually list valid DNS names/IPs in the **Subject Alternative Name (SAN)** extension.

| Component | What Does It Contain? | Which Side Needs It? |
|---|---|---|
| **Server certificate** | Public key, SAN, validity period, CA signature, key usage | Presented by Cassandra to the client during the TLS handshake. |
| **Server private key** | Secret key matching the server certificate | Stored securely only on the node/server or a proper secret store; **never** distributed to client apps. |
| **CA certificate / chain** | Certificates used to validate the trust chain | Client trusts the CA authorized to sign Cassandra certificates. |
| **Truststore** | CAs or certificates explicitly trusted by the client | Used by Java / Java Driver to verify the server. |
| **Client certificate + private key** | Application's TLS identity when using mTLS | Held by the application in a keystore/secret store; verified by the server when requiring client auth. |
| **Keystore** | Usually holds a private key + matching certificate chain | Server or mTLS client, depending on role. |

**A truststore is not the same as a keystore.** For one-way TLS, the application typically only needs an appropriate truststore; for **mTLS**, the application also needs its own certificate and private key.

Common formats:

- **PEM:** Base64 text files for certificates or keys, frequently used with PKI systems and CLI tools.
- **PKCS#12 (`.p12`/`.pfx`):** a certificate/key container format well supported by Java; generally suitable for both truststores and keystores.
- **JKS:** Java's traditional keystore format; still used in many environments.

Never commit keystore/truststore passwords, private key files, or raw secret contents into repositories. These must be managed via deployment-environment secret mechanisms, file permissions, and rotation procedures.

## 4. The TLS Handshake: What Must Be Verified?

```mermaid
sequenceDiagram
    participant App as Java Driver
    participant Node as Cassandra node
    App->>Node: Open TCP connection to node.example.internal:9042
    App->>Node: ClientHello (TLS version, cipher suites, SNI if used)
    Node-->>App: ServerHello and certificate chain
    Note over App: Verify validity dates, signature, CA, key usage
    Note over App: Verify SAN matches endpoint DNS/IP
    App->>Node: Complete handshake, establish session keys
    App->>Node: Send Cassandra native protocol over TLS
    Node-->>App: Query responses over TLS
```

Key validations include:

1. **Trust chain:** does the server certificate have a valid path to a CA trusted by the client? Are intermediates missing or is a completely different CA used?
2. **Validity period:** is the certificate within valid `notBefore`–`notAfter` timestamps? Is the system clock accurate?
3. **Endpoint identity:** does the SAN contain the exact DNS/IP the client is connecting to? Do not fall back to CN as a shortcut if SAN and policy forbid it.
4. **Key usage:** do extensions such as key usage / extended key usage match server TLS?
5. **Algorithms and protocols:** do the certificate and TLS session satisfy JDK, Cassandra, and organizational cryptographic policies?
6. **Revocation:** CRL/OCSP checks are not always enabled by default in every Java client; if policy requires them, configure and test the specific revocation mechanism.

Note that an `SSLContext` initialized with a truststore **does not by itself prove** hostname checking is active. Hostname verification depends on how the `SSLEngine` is created, endpoint identification settings, and the capabilities of the Java Driver / SSL engine factory in use.

### 4.1. Trusting a CA Differs from Trusting the Right Server

Suppose the client connects to `cass-node-01.prod.internal` and the server presents a certificate with:

```text
Subject Alternative Name:
    DNS:cass-node-02.prod.internal
Issuer:
    CN=Company Cassandra CA
```

The certificate chain may be signed by the **right CA**, yet the SAN does not contain `cass-node-01.prod.internal`. The client must **reject** the connection when hostname verification is properly configured.

If the application connects by IP `10.20.30.11`, the certificate needs a matching **IP SAN**, or the system must switch to connecting via a DNS name listed in the SAN. A DNS SAN `cass-node-01.prod.internal` does not automatically match an IP address.

**Multiple nodes, multiple certificates:** the Driver typically discovers additional hosts from cluster metadata. Every address the driver uses must have a compatible identifying certificate, including advertised addresses and post-failover endpoints. One valid seed/contact point does not guarantee the remaining nodes are valid.

## 5. Preparing TLS on the Cassandra Side

For applications to connect over TLS, Cassandra must enable **client-to-node encryption** on the native transport and have corresponding certificates/keys. `cassandra.yaml` syntax and how certificates/keystores are loaded may differ across Cassandra 3.x, 4.x, 5.x, and managed distributions.

Example **illustrating the meaning** of two server configuration options, not a complete production deployment configuration:

```yaml
client_encryption_options:
  enabled: true
  optional: false
  # Keystore containing server certificate and private key,
  # along with TLS protocols/ciphers and client auth options
  # must be configured accurately for your Cassandra version.
```

`optional: false` expresses the intent to require TLS on client transport rather than also accepting unencrypted connections, where supported by the Cassandra version and topology. Do not deploy illustrative configs to production without fully configuring certificates, private keys, secrets, ports, and restart/rollout procedures.

Align with the operations team on:

- The native transport port used for client TLS and corresponding firewall rules.
- Node certificate SANs matching the DNS names/IPs seen by the Java Driver.
- A valid CA chain delivered to clients.
- TLS versions/cipher suites compatible with both the Java runtime and Cassandra; prefer modern TLS versions supported by both sides.
- Client authentication level: one-way TLS or requiring client certificates (mTLS).
- Certificate re-issuance, restart/reload procedures, and handshake error observability.

Never "fix" TLS errors by falling back to plaintext connections in the application. When the server requires TLS, deployments must **fail closed** on misconfiguration.

## 6. Creating a Truststore for the Application

Suppose operations provides a **CA certificate** `cassandra-ca.pem` verified over a trusted channel. The application team can use `keytool` to create a PKCS#12 truststore:

```bash
keytool -importcert \
  -alias cassandra-cluster-ca \
  -file cassandra-ca.pem \
  -keystore cassandra-truststore.p12 \
  -storetype PKCS12
```

The tool prompts for a password and certificate confirmation. Before accepting, compare the fingerprint and CA details against the verified source. If supplying passwords during automation, pass them via a dedicated secret channel; avoid putting passwords directly into shell history.

Verify truststore contents:

```bash
keytool -list -v \
  -keystore cassandra-truststore.p12 \
  -storetype PKCS12
```

Truststore design principles:

1. **Limit trust scope**: import only CAs authorized to sign Cassandra certificates; do not automatically trust every OS CA if policy requires a private internal CA.
2. **Prefer an appropriate CA over pinning a single leaf** when node certificates rotate frequently. Leaf pinning can make sense in very strict environments, provided an update process runs before certificates change.
3. **Never import the server private key into the application.** Client truststores normally hold public CA certificates.
4. **Protect contents and passwords** via file permissions, secret stores, and deployment environments; separate dev/staging/prod when trust domains differ.
5. **Use absolute paths or stable mounts** in containers to avoid file-lookup failures when working directories change.

Even if Cassandra uses a CA already present in the default JVM truststore, check organizational security policy. For internal clusters, a dedicated truststore usually helps restrict which CAs can authenticate database servers.

## 7. Java Driver 4.x: Configuring TLS with SSLContext

With modern Spring Data Cassandra, Java Driver 4.x is commonly used as the connection layer. One approach is creating an `SSLContext` from a dedicated truststore and attaching it to `CqlSessionBuilder`.

Java example for **loading a truststore and verifying the CA chain**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class CassandraTlsContexts {

    private CassandraTlsContexts() {}

    public static SSLContext fromTruststore(
            Path truststorePath,
            char[] truststorePassword) throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream input = Files.newInputStream(truststorePath)) {
            truststore.load(input, truststorePassword);
        }

        TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

        trustManagers.init(truststore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, trustManagers.getTrustManagers(),
            new SecureRandom());

        return context;
    }
}
```

Usage example in a service explicitly managing `CqlSession`:

```java
import java.net.InetSocketAddress;
import java.nio.file.Path;
import java.util.Arrays;

import javax.net.ssl.SSLContext;

import com.datastax.oss.driver.api.core.CqlSession;

public class CassandraSessionFactory {

    public CqlSession open() throws Exception {
        String secret =
            System.getenv("CASSANDRA_TRUSTSTORE_PASSWORD");
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException(
                "Missing Cassandra truststore password");
        }
        char[] password = secret.toCharArray();

        try {
            SSLContext sslContext =
                CassandraTlsContexts.fromTruststore(
                    Path.of("/etc/security/cassandra-truststore.p12"),
                    password);

            return CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                    "cass-node-01.prod.internal", 9042))
                .withLocalDatacenter("dc1")
                .withSslContext(sslContext)
                .build();
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

The two snippets above illustrate **trust anchor and TLS configuration**. They are **not considered a complete production configuration for hostname verification**: `SSLContext` does not specify which hostname to verify, and `SSLEngine` creation plus hostname validation behavior can vary by driver version / SSL engine factory. Explicitly verify the endpoint identification mode and run the **mismatched SAN/hostname must fail** test case in Section 11.

The example checks for a missing environment variable and zeros out the character-array copy of the password after building the `SSLContext`. However, a `String` environment variable still has its own lifecycle in the JVM; for high-security requirements, prefer an appropriate secret provider and avoid logging that value. `CqlSession` lifecycle should be managed by the application and closed on shutdown, rather than creating a new session per request.

### 7.1. Configuring via Driver Config

Some applications use Java Driver 4.x's HOCON configuration mechanism, for example:

```hocon
datastax-java-driver {
  advanced.ssl-engine-factory {
    class = DefaultSslEngineFactory
    truststore-path = "/etc/security/cassandra-truststore.p12"
    truststore-password = "<supplied-by-secret-provider>"
  }
}
```

This is a **structural illustration** for the default SSL engine factory; option names, whether hostname checking is enabled automatically, and how passwords are supplied from a secret provider must be verified against the documentation of your **exact Java Driver version**. Never use `<supplied-by-secret-provider>` as a real password and never commit secrets into HOCON files. Choose one primary configuration mechanism for `CqlSession`; avoid accidentally configuring two conflicting SSL engine factories / `SSLContext`s.

### 7.2. TLS Differs from Cassandra Username/Password

If the cluster enables `PasswordAuthenticator`, the application must still provide valid authentication credentials, such as via `withAuthCredentials(...)` or corresponding Spring Boot properties. TLS protects the password in transit and authenticates the server; TLS by itself does not grant `SELECT`, `MODIFY`, or `CREATE` permissions to a role. Apply the **least privilege** principle to application accounts.

## 8. Integrating TLS with Spring Boot and Spring Data Cassandra

In Spring Boot 3.x applications, Cassandra connection properties typically reside under `spring.cassandra`. Example configuring **addresses and data scope**:

```yaml
spring:
  cassandra:
    contact-points:
      - cass-node-01.prod.internal:9042
      - cass-node-02.prod.internal:9042
    local-datacenter: dc1
    keyspace-name: booking_app
    username: app_booking
    # password is supplied from a secret store via environment configuration
```

Addresses, keyspace, and local datacenter must match the real environment. Different Spring Boot versions may use different property names or SSL bundle support; verify against your project version's metadata before copying SSL options.

For a custom-built `SSLContext`, Spring Boot offers builder customization hooks depending on version. Example for versions supporting `CqlSessionBuilderCustomizer`:

```java
import javax.net.ssl.SSLContext;

import org.springframework.boot.autoconfigure.cassandra.CqlSessionBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class CassandraTlsConfiguration {

    @Bean
    CqlSessionBuilderCustomizer cassandraTlsCustomizer(
            SSLContext cassandraSslContext) {
        return builder -> builder.withSslContext(cassandraSslContext);
    }
}
```

The snippet assumes the application already defines an appropriately named/qualified `SSLContext` bean built from the truststore, and uses a Spring Boot version supporting this customizer. If multiple `SSLContext` beans exist, select the right one. This illustrates the hook attaching TLS to the driver so Spring Data repositories/`CassandraTemplate` share the same `CqlSession`; hostname validation and certificate testing remain independent requirements.

You do not need to rewrite each repository to use TLS: **one properly configured session** serves all CQL operations routed through that session. If another part of the application constructs a `CqlSession` outside Spring Boot's mechanism, it must also enforce the same TLS policy and truststore.

## 9. Hostname Verification: A Layer That Must Be Checked Separately

When Java creates an `SSLEngine` with a peer host and port, `SSLParameters` can configure an **endpoint identification algorithm**. Example code **at the TLS engine layer**, illustrating the hostname validation requirement:

```java
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

static SSLEngine engineWithHostnameCheck(
        SSLContext context, String peerHost, int peerPort) {

    SSLEngine engine =
        context.createSSLEngine(peerHost, peerPort);
    engine.setUseClientMode(true);

    SSLParameters parameters = engine.getSSLParameters();
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    engine.setSSLParameters(parameters);

    return engine;
}
```

The string `"HTTPS"` here is the endpoint-identification algorithm name JSSE uses to match DNS/IP against TLS SANs; **it does not mean the application speaks HTTP**. The key point is that `SSLEngine` must receive the **exact hostname the application intends to connect to**; passing a different address can make the check fail to reflect the real endpoint.

**Important:** The method above only constructs an `SSLEngine`; it **is not automatically used by the Java Driver** just by placing it near `CqlSession`. When your driver/version does not enable hostname verification through built-in configuration, use the driver-supported SSL engine factory extension point and ensure the resulting engine has endpoint identification enabled. Then verify with a wrong-hostname test. Never assume that passing an `SSLContext` to the builder already handles this step.

### 9.1. When DNS and IP Differ

Three scenarios to test separately:

- **Valid DNS:** connect to `cass-node-01.prod.internal`, SAN has `DNS:cass-node-01.prod.internal` → valid if the CA chain and dates are also valid.
- **Mismatched DNS:** connect to `cass-node-01.prod.internal`, SAN only has `DNS:cass-node-02.prod.internal` → must be rejected.
- **Mismatched IP:** connect to `10.20.30.11`, SAN only has `DNS:cass-node-01.prod.internal` → must be rejected under standard IP verification, unless endpoints are designed to use the DNS name and the driver verifies against that name.

For clusters, prefer a DNS and certificate SAN management scheme aligned with discovery and load balancing. If DNS shifts to another node, the certificate presented to clients must still match the endpoint name clients use.

### 9.2. Why `TrustAll` and Skipping Hostname Checks Are Dangerous

These quick workarounds must stay out of production code:

```java
// ANTI-PATTERN: NEVER USE IN PRODUCTION.
// 1. Custom TrustManager accepting every server certificate.
// 2. SSLEngine without endpoint identification despite policy requiring it.
// 3. Catching SSLHandshakeException and automatically falling back to plaintext.
```

If a client trusts every certificate, a man-in-the-middle can present a self-signed certificate. If it trusts the CA but skips hostname checks, another host holding a certificate from the same CA can impersonate the intended Cassandra node. If plaintext fallback exists, data and credentials can be sent unencrypted whenever TLS fails.

## 10. When Is mTLS Needed?

**Mutual TLS (mTLS)** adds a step where **the server verifies the client's certificate**. The server must still present a valid certificate and the client must still verify the server just as in one-way TLS.

```mermaid
sequenceDiagram
    participant App as App + client cert
    participant Node as Cassandra + server cert
    App->>Node: ClientHello
    Node-->>App: Server certificate + client certificate request
    Note over App: Verify server CA + SAN
    App->>Node: Client certificate + proof of private key possession
    Note over Node: Verify client certificate chain/attributes
    App<->>Node: Mutual TLS connection
```

mTLS fits when an organization requires client identity at the TLS layer, workload identity control, or zero-trust networking. However:

- The server must enable `require_client_auth` or the equivalent option for its version.
- The client must hold a **keystore with its own certificate and private key**, in addition to the server CA truststore.
- Cassandra must hold the trust chain to verify client certificates.
- Whether the client certificate identity maps to a Cassandra role **depends on the auth configuration/plugin**; do not infer that enabling mTLS automatically grants data permissions.

Example adding `KeyManagerFactory` when building `SSLContext`:

```java
KeyStore clientKeys = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(clientKeystorePath)) {
    clientKeys.load(input, clientKeystorePassword);
}

KeyManagerFactory keyManagers =
    KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeys, clientKeystorePassword);

SSLContext context = SSLContext.getInstance("TLS");
context.init(
    keyManagers.getKeyManagers(),
    trustManagers.getTrustManagers(),
    new SecureRandom()
);
```

This snippet belongs inside a method with the imports and variables `clientKeystorePath`, `clientKeystorePassword`, and `trustManagers` initialized as in earlier sections; it illustrates **the mTLS delta**, not a complete standalone class. Client private keys must be protected even more strictly than public certificates.

## 11. Testing TLS and Certificate Verification

A test asserting only that "the TLS connection succeeded" **is not enough**. Actively create invalid cases to prove the client **rejects** untrusted or wrong-endpoint certificates.

### 11.1. Recommended Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| TLS01 | Server cert signed by trusted CA, SAN matches hostname, not expired | Connection succeeds; normal CQL reads/writes work. |
| TLS02 | Server cert signed by a **different** CA than the truststore | Handshake or session initialization fails; no CQL sent in plaintext. |
| TLS03 | Valid CA cert, but SAN **does not match** hostname | Connection fails due to hostname verification. |
| TLS04 | Certificate expired or not yet valid | Connection fails under chain/time checks. |
| TLS05 | Server missing required intermediate and no valid chain found | Connection fails; chain must be fixed on server/truststore. |
| TLS06 | App has valid cert for contact point A, but driver discovers node B with mismatched SAN | Connection to node B fails; verifies **all discovered endpoints**. |
| TLS07 | Server requires mTLS, client lacks valid certificate | Handshake fails; does not downgrade to one-way TLS or plaintext. |
| TLS08 | Server disables TLS while client requires TLS | Connection fails with diagnostic logging. |
| TLS09 | Wrong truststore password, missing file, or invalid format | `SSLContext`/session creation fails before business logic runs. |
| TLS10 | Server cert rotates from old CA to new CA while truststore trusts both | New connections still succeed during overlap; after removing old CA, old cert is rejected. |

For failure cases, the Java Driver may wrap handshake failures inside `AllNodesFailedException`, SSL factory creation errors, or nested causes. Tests should verify the **certificate/hostname failure reason** appropriate to your version rather than forcing a single exception class across all topologies.

### 11.2. Using OpenSSL to Independently Inspect Endpoints

In environments with a compatible OpenSSL tool, you can inspect an endpoint's certificate and hostname from the application host:

```bash
openssl s_client \
  -connect cass-node-01.prod.internal:9042 \
  -servername cass-node-01.prod.internal \
  -CAfile cassandra-ca.pem \
  -verify_hostname cass-node-01.prod.internal \
  -verify_return_error
```

This command is useful for checking server TLS, trust chains, and hostnames via OpenSSL. However, **OpenSSL succeeding does not prove the Java Driver enabled the same verification mode**; test `CqlSession`/Spring Data itself with real configuration. SNI can matter when TLS passes through a proxy or managed service; Cassandra native transport runs inside the TLS session after the handshake.

In internal networks, use real hostnames and a certificate chain issued for the **test environment**—do not disable verification to force the command to pass.

### 11.3. Testing Real Connectivity with Spring Data

In an integration test against TLS-enabled Cassandra, minimum steps:

1. Stand up a Cassandra instance/cluster with a test certificate containing fixed SANs and client transport requiring TLS.
2. Provide the test CA to the application's truststore and configure Java Driver hostname verification.
3. Start the Spring context and inject a repository or `CassandraTemplate` sharing `CqlSession`.
4. Write an entity by partition key and read it back to confirm operations actually run over the TLS session.
5. Repeat with a **wrong CA**, **wrong hostname**, and **expired certificate**; every case must fail without executing CQL.
6. With a multi-node cluster, test routing to a second node and verify that node's certificate.

Testcontainers can run Cassandra in integration tests, but default Cassandra images usually **do not include TLS/certificate configurations**. To genuinely test TLS, mount keystores/certificates and server configs into the container, configure ports, and enable server TLS. Do not label a test using only a default `CassandraContainer` as "TLS-tested."

### 11.4. Testing Fail-Closed Logic at the Application Layer

Suppose Spring Boot fails to initialize `CqlSession` due to an invalid certificate: the system should report unhealthy/failed startup per policy, never spin up a non-TLS `CqlSession` to continue. Tests can assert this via startup failure or health checks and verify that repositories cannot run queries on any fallback path.

Never log raw credentials, private keys, access tokens, or truststore passwords during tests. You can log **error type**, normalized endpoint, timestamp, and correlation ID, while respecting log security policies around cluster hostnames/addresses.

## 12. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Next Step |
|---|---|---|
| `PKIX path building failed` | Untrusted CA, missing intermediate, or broken chain | Check truststore, server certificate chain, and source CA. |
| `No subject alternative DNS name matching ... found` | Connecting hostname differs from SAN | Fix certificate/DNS/advertised endpoint; keep hostname validation. |
| `certificate expired` / `not yet valid` | Certificate outside validity window or clock skew | Re-issue certificate, check NTP/clock; never skip time checks. |
| `handshake_failure` | Incompatible TLS version/cipher, missing client auth, or bad cert config | Check both sides' policies, client cert if mTLS, and handshake logs. |
| `UnrecoverableKeyException` or PKCS#12 read error | Wrong password/alias/keystore format | Check keystore file and how the secret is passed. |
| Only some requests hit TLS errors | Certificate on a driver-discovered node is invalid | Check all nodes/advertised addresses, SANs, and CA chains. |
| Connection succeeds after disabling verification | Current config fails identity validation requirements | Re-enable verification and fix certificate/endpoint; never keep bypasses. |
| TCP connects but CQL times out | Not necessarily a TLS error | Distinguish handshake failures from consistency, partition, paging, replica load, or slow queries. |

For deep investigation, you can enable controlled JSSE debugging:

```text
-Djavax.net.debug=ssl,handshake
```

This is a temporary diagnostic flag for test environments or brief approved windows. Handshake logs can expose sensitive operational details such as certificate chains, hostnames, and connection metadata. Never leave verbose debugging enabled long-term in production or share raw logs outside authorized channels.

**Do not auto-retry indefinitely on certificate errors.** CA/SAN/expiration failures are usually **configuration or certificate-lifecycle bugs** that retrying the same config will never fix. Surface the error and fix the root cause. Retries belong only to genuinely transient network errors within a bounded budget.

## 13. Rotating Certificates Without Application Downtime

Certificates expire. When rotating node certificates or CAs, follow a transition plan so new connections are not rejected mid-rollout.

### 13.1. Rotating Leaf Certificates Under the Same CA

If the CA stays unchanged and the new leaf has valid SANs:

1. Provision new certificates/secrets for each node with appropriate validity and key usage.
2. Verify SANs match the addresses the driver actually uses.
3. Roll out node by node according to your Cassandra version's reload/restart capabilities; verify cluster health after each node.
4. Open new connections and confirm handshakes and normal CQL reads/writes succeed.
5. Monitor TLS errors, read/write latency, availability, and driver connections.

Established TLS connections may continue using the old certificate until closed. Therefore, **test new connections as well**, rather than relying solely on requests over an active connection pool.

### 13.2. Rotating a CA

If the CA changes, apply a **trust overlap** phase:

```mermaid
flowchart LR
    A[Client trusts old CA] --> B[Client trusts old CA + new CA]
    B --> C[Servers switch to new CA certs]
    C --> D[Verify all endpoints and new connections]
    D --> E[Client removes old CA]
```

Sequence matters: **clients must trust the new CA before servers switch to certificates signed by the new CA**. Once all nodes have switched and no dependency on the old CA remains, narrow the truststore. Note that updating a truststore on disk does not guarantee a running `CqlSession` reloads automatically; many deployments require recreating `SSLContext`, sessions, or rolling-restarting the application depending on driver/framework capabilities.

### 13.3. Tracking Expiration Before Expiry Date

Monitor expiration dates on server node certificates and client certificates (if mTLS), alerting early enough to re-issue and deploy. Run periodic new-connection checks against every node rather than only one seed. Warning thresholds like 30/14/7 days are merely process examples; choose windows matching your issuance speed and operational standards.

## 14. TLS and Cassandra Connection Performance

Enabling TLS adds handshake and encryption/decryption cost; real impact depends on CPU, TLS implementation, ciphers, connection reuse, and data volume. In Spring Data Cassandra, the Java Driver manages connection pooling and multiplexing; applications should **reuse `CqlSession`** to avoid a fresh handshake per query.

Reasonable optimization principles:

- Initialize one **lifecycle-managed `CqlSession`** per configuration group rather than creating sessions inside repository/service methods.
- Use stable node addresses and connections; avoid arbitrary DNS/contact-point churn that forces connection rebuilds.
- Monitor handshake failures, connection establishment latency, pool saturation, timeouts, and CPU.
- Never disable hostname verification or weaken TLS just to shave a few milliseconds; look for root causes in pooling, CQL queries, partition keys, paging, and cluster load.
- If benchmarking, measure API P95/P99 with identical workloads, consistency levels, connection counts, and topologies. Never compare TLS vs. non-TLS across two different environments and blame TLS as the bottleneck.

A TLS-protected connection **does not make inefficient CQL queries faster**. Choosing proper partition keys, avoiding unnecessary `ALLOW FILTERING`, using sensible paging, and bounding partition sizes remain distributed data-design responsibilities.

## 15. Common Mistakes

**"Just setting `ssl.enabled = true` is secure enough."** Not enough. You must verify certificate chains, SAN/hostname, TLS versions, and how the driver handles discovered nodes.

**"If the truststore has the right CA, hostname is automatically right."** False. CA validation checks who is allowed to sign certificates; hostname verification checks that the certificate belongs to the specific endpoint being accessed. These are two independent steps.

**"If the contact point connects, other nodes are fine too."** Not guaranteed. The driver may connect to other nodes with different addresses/SANs. Test cluster-wide.

**"With TLS, Cassandra accounts aren't needed."** False. TLS does not replace role-based authorization or separate authentication. mTLS only supplies an additional TLS identity when the server is configured accordingly.

**"Sharing the server certificate and private key with clients is easiest."** Unsafe. Server keys must never be distributed to clients; with mTLS, each client/workload has its own key and certificate per PKI policy.

**"Importing every certificate seen via OpenSSL into the truststore is enough."** No. Verify the CA through a trusted channel—never bootstrap trust from an unauthenticated connection itself.

**"Catch handshake errors and fall back to plaintext for availability."** Unsafe. Applications must reject connections failing security policy and surface configuration errors.

**"Delete the old CA right when issuing the new CA."** Can cause downtime while nodes still present old-CA certificates. Use a trust-overlap phase and verify new connections before removing the old CA.

**"Passing `SSLContext` to the builder guarantees hostname validation is on."** You cannot infer that. Verify the `SSLEngine` mechanism and test that a wrong hostname fails.

## 16. Pre-Deployment Configuration Review Workflow

| Question | Required Evidence |
|---|---|
| Does native transport on every node require TLS? | Version-appropriate server config and test confirming plaintext connections are rejected. |
| Does the truststore contain only approved CAs? | CA fingerprints, alias list, and source issuance trail. |
| Do SANs match the hostnames/IPs used by the driver? | Contact points list, discovered endpoints, per-node certificate checks. |
| Is hostname verification actually active in the Java Driver? | Negative test with valid CA and wrong SAN must fail. |
| Are certificates within validity dates with proper key usage? | Certificate chain inspection and expired/not-yet-valid tests. |
| Are secrets protected? | Secret manager, file permissions, masked logs, no passwords in source. |
| Are mTLS client keys separated from servers and verified? | Client keystore, `require_client_auth` config, negative test missing client cert. |
| Does the Cassandra account hold least privilege? | Roles/permissions matching only needed keyspaces, tables, and statements. |
| Is there a CA rotation plan and new-connection verification? | Trust-overlap phase, issuance schedule, expiration alerts. |
| Are TLS errors monitored separately from CQL/consistency errors? | Handshake, connection, retry, pool, and query error metrics and logs. |

Reviews must document exact **Cassandra, Spring Boot, Spring Data Cassandra, Java Driver, and JDK versions**. These versions affect property names, APIs, and SSL engine mechanisms; never copy a snippet between projects without verifying compatibility.

## 17. Practical Exercises

### Exercise A — Distinguishing Trust Chain from Hostname

A node presents a certificate signed by `Company Cassandra CA` with SAN `DNS:cass-node-02.dev.internal`. The client trusts this CA but connects to `cass-node-01.dev.internal`.

Answer: (1) can the CA chain be valid, (2) what must hostname validation return, (3) why not fix this by disabling hostname validation, and (4) which side's DNS/certificate should be fixed to preserve true endpoint identity?

### Exercise B — Writing Negative Integration Tests

Prepare a TLS-enabled test Cassandra server with a CA you control. Write three scenarios: valid truststore + valid SAN; wrong truststore; valid truststore + wrong SAN. For both invalid scenarios, prove the Spring context or `CqlSession` fails to establish a valid TLS session and **does not fall back to plaintext**.

### Exercise C — Zero-Downtime CA Rotation

A cluster has three nodes A/B/C currently using CA v1. Plan the migration to CA v2 detailing client truststore updates, node-by-node certificate replacement, new-connection checks, and removing CA v1. Analyze why replacing node A before the application trusts CA v2 can cause failures when the driver selects node A.

### Exercise D — Spring Data Sharing One Session

An application has a repository, `CassandraTemplate`, and a DAO that creates its own `CqlSession`. Identify where TLS, secrets, and hostname verification must be configured. Design a test ensuring all three access paths enforce equivalent policies as the driver discovers multiple nodes.

## 18. Remember

- **One-way TLS**: client encrypts traffic and verifies the server certificate. **mTLS**: server also verifies the client certificate; both still require Cassandra authentication/authorization per policy.
- **Truststores** verify the trust anchor; **SAN/hostname validation** proves the accessed endpoint matches its claimed identity; never skip either step.
- **Java Driver** is where connections are actually established. Spring Data repositories and `CassandraTemplate` inherit the configuration of the `CqlSession` they use.
- **Fail closed**: untrusted-CA, expired, or wrong-SAN certificates must cause connections to fail, never downgrade to plaintext.
- **Cluster-wide**: test not just the contact point, but every node/discovered endpoint that can serve queries.
- **Operations**: manage CAs, keys, secrets, expiration dates, and rotation workflows; always test fresh connections after changing certificates.
- **Tests are proof**: negative tests with invalid certificates are just as important as successful connection tests.

When reviewing security for a Spring Data Cassandra application, the decisive question is not merely **"does the transport use TLS?"** but also **"can the client prove it is talking to the right trusted Cassandra node on every connection?"**.
