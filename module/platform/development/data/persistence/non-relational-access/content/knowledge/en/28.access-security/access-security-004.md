# TLS, Hostname Verification, and Certificate Chains

## 1. How Does TLS Protect NoSQL Connections?

Java applications commonly connect over a network to MongoDB, Redis, Cassandra, and Neo4j to read and write data. Even within an internal network, traffic may traverse load balancers, proxies, shared network segments, or links between data centers. If a connection is unprotected, a man-in-the-middle can observe credentials, query contents, returned data, or tamper with the connection session.

**TLS (Transport Layer Security)** establishes an encrypted and authenticated channel between the client and the TLS endpoint it connects to. For database connections, enabling encryption alone is not enough: the client must also verify the **server certificate** and **hostname** to know it is talking to the expected service.

For example: a Java service intends to connect to `mongo.prod.example.internal`. An attacker redirects DNS or routes traffic to their own machine. That machine can also establish a TLS session, but if it cannot prove ownership of `mongo.prod.example.internal` via a certificate with a trusted chain, the client must reject the connection.

Three mandatory questions must be addressed:

1. **Is encryption enabled?** Avoid sending queries, data, and login secrets in plaintext over the network.
2. **Is the certificate chain trusted?** Can the server certificate be verified up to a CA/trust anchor that the client trusts?
3. **Was the certificate issued for the right name?** Does the service name the client actually requested match the identity declared in the certificate?

TLS protects **data in transit over the connection**. TLS does not by itself replace database user authentication, tenant/role-based authorization, encryption at rest, or query controls.

## 2. Concepts to Distinguish

| Concept | Role | Key Takeaways |
| --- | --- | --- |
| TLS 1.2 / TLS 1.3 | Protocols establishing the secure channel | Prefer TLS 1.3 when compatible, maintain TLS 1.2 if needed; disable legacy SSL/TLS versions and weak cipher suites per deployment policy. |
| Server certificate (leaf certificate) | Binds a public key to the server's identity | Typically contains valid DNS names/IPs in the `subjectAltName` (SAN) extension. |
| Intermediate CA | Signs server certificates or subordinate CAs | The server usually must send the required intermediate certificates so the client can build a trust path. |
| Root CA / trust anchor | Root point explicitly trusted by the client | Configured in the truststore or the Java runtime's trust source. |
| Truststore | Stores trusted certificates for the **verifying** side | Used by the client to validate server certificates; does not need to hold the client's private key. |
| Keystore | May store certificates and private keys for the **identity-presenting** side | The client needs a keystore with a private key when using mutual TLS (mTLS) or certificate-based authentication. |
| Hostname verification | Matches the requested host against the certificate's SAN | Must be enabled alongside CA/certificate chain checks. |
| SNI (Server Name Indication) | Client sends the server name during the TLS handshake so the endpoint selects a certificate | SNI helps select the certificate; **SNI does not by itself verify server identity**. |

**One-way TLS:** the client verifies the server's certificate; the server does not require a client certificate. **mTLS:** both sides present and verify certificates. mTLS can support service/client authentication, but the database still needs to restrict permitted operations according to application policy.

## 3. How a Proper TLS Connection Proceeds

```mermaid
sequenceDiagram
    participant App as Java NoSQL Client
    participant Server as Database / TLS endpoint
    participant Trust as Java truststore
    App->>Server: Connect to db.example.internal:port
    App->>Server: TLS ClientHello (+ SNI if applicable)
    Server-->>App: Certificate chain + handshake data
    App->>Trust: Verify certificate path / trusted CA
    Trust-->>App: Verification result
    App->>App: Check SAN matches db.example.internal
    App->>App: Check certificate validity and constraints
    alt Checks pass
        App->>Server: Complete handshake, session keys established
        App->>Server: Authentication and query commands over TLS
    else Checks fail
        App--xServer: Abort handshake, send no secrets
    end
```

The diagram illustrates the logical flow; exact message details differ between TLS 1.2 and TLS 1.3. The critical point for the application is **trusting the endpoint only after verification succeeds**. The fact that a server provides a certificate and both sides negotiate encryption does not guarantee the certificate is trusted or has the right name.

For certificate validation, a proper TLS client must perform checks consistent with PKIX and certificate usage policy, typically including:

- Building a path from the server certificate through intermediate certificates to a **configured trust anchor**; verifying signatures and CA constraints.
- Checking validity period (`notBefore`, `notAfter`), algorithms, and certificate usage purpose (e.g., `serverAuth` where applicable).
- Checking that the host/IP the application intends to connect to matches a SAN in the certificate.
- If policy requires revocation checking, configuring and verifying the corresponding CRL/OCSP mechanism. **Do not assume every JSSE/driver configuration automatically checks revocation by default.**

The application must abort the handshake when a mandatory verification requirement fails. It must not proceed in a "warn and accept anyway" mode in production.

## 4. Hostname Verification via SAN

Suppose the application connects to `db01.prod.example.internal`. The server's leaf certificate contains:

```text
Subject: CN = database-service
X509v3 Subject Alternative Name:
    DNS:db01.prod.example.internal
    DNS:db.prod.example.internal
```

The name `db01.prod.example.internal` matches the SAN. If the application instead connects to `db-staging.example.internal`, the client must reject it even if the certificate is signed by a trusted CA.

| Name Used by Client | Certificate SAN | Conclusion |
| --- | --- | --- |
| `db01.prod.example.internal` | `DNS:db01.prod.example.internal` | Name matches. |
| `db01.prod.example.internal` | `DNS:db02.prod.example.internal` | Mismatch; must reject. |
| `db01.example.internal` | `DNS:*.example.internal` | May match a single DNS label under applicable wildcard rules. |
| `node.db.example.internal` | `DNS:*.example.internal` | Does not match two label levels. |
| `10.20.30.40` | `IP:10.20.30.40` | Matches IP when the client connects using that IP address. |
| `10.20.30.40` | `DNS:db01.prod.example.internal` | Does not match IP if the certificate lacks a corresponding IP SAN. |

Practical notes:

- Prefer **DNS SANs** for DNS-name connections and **IP SANs** for IP-based connections. Do not rely on the `Common Name (CN)` field as a substitute for SAN.
- Do not confuse `SNI` with hostname verification: the server may pick the right certificate via SNI, yet the certificate must still be matched by the client against the expected name.
- The name to verify is the **configured and trusted target identity**, not a name self-reported by the server in a response.
- With MongoDB replica sets, Cassandra clusters, or Neo4j routing, the driver can discover and open connections to **multiple nodes**. Each actual hostname/IP the driver connects to must be covered by the corresponding node's certificate.
- When using a tunnel or proxy at `localhost`, hostname verification may fail because the certificate is valid for the real database name. The solution is to preserve the valid target identity in client/tunnel configuration or deploy an appropriate certificate, **not to disable hostname checks**.

## 5. Certificate Chains and Java Truststores

### 5.1. Example of a Trust Path

```text
Leaf: db01.prod.example.internal
  signed by -> Example Intermediate CA
                   signed by -> Example Root CA
                                  ^ trusted by client in truststore
```

Typically, the server sends the leaf and required intermediates; the root CA is already in the client's truststore. Java attempts to build a valid certificate path to a trust anchor. A certificate that is "signed" but only leads to a CA the client does not trust must still be rejected.

Java typically uses the **JSSE** infrastructure, `TrustManagerFactory`, and `SSLContext`. If not configured separately, the JVM/driver may use the runtime's default CA set. When databases use an internal CA, deploy a **service/database-specific truststore** provisioned from a trusted certificate administration source.

Example creating a PKCS#12 truststore and importing an internal CA:

```bash
keytool -importcert \
  -alias company-db-root-ca \
  -file company-db-root-ca.pem \
  -keystore db-truststore.p12 \
  -storetype PKCS12

keytool -list -v \
  -keystore db-truststore.p12 \
  -storetype PKCS12
```

The import command prompts to set/enter the truststore password. Store the truststore file in a deployment area readable only by the required service; store the password via a secrets manager or secret configuration mechanism. **Do not fetch a certificate from an unverified endpoint, import it into a truststore, and treat that as security assurance**: trust anchor provisioning must be authenticated out-of-band or through trusted CA infrastructure.

When creating a dedicated truststore, the trusted certificate set may differ from the JVM's default truststore. If the application also connects to external services, consider the impact on those connections. Replacing the JVM-wide truststore has a broad blast radius; configuring an SSL context per client/driver is usually easier to control.

### 5.2. Creating an SSLContext from a Truststore

The following Java snippet illustrates how to supply trusted CAs to a database client. Actual library and JVM versions determine exact driver integration details:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class DatabaseTls {
    private DatabaseTls() {}

    public static SSLContext fromTruststore(
            Path path, char[] password) throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());
        return context;
    }
}
```

`SSLContext` here configures **certificate trust paths**. It **does not automatically guarantee hostname verification across all socket creation methods or all drivers**. The driver must enable endpoint identity checking, or code creating TLS sockets/engines must explicitly configure hostname verification.

Example with JSSE `SSLSocket`:

```java
SSLSocketFactory factory = context.getSocketFactory();
try (SSLSocket socket = (SSLSocket)
        factory.createSocket("db01.prod.example.internal", 27017)) {

    SSLParameters params = socket.getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(params);

    socket.startHandshake(); // Must fail if CA/SAN is invalid.
}
```

`HTTPS` here is the JSSE endpoint identification algorithm name used to verify the certificate name during TLS setup. The socket example only illustrates TLS verification; it does not implement the MongoDB protocol or database authentication. With official NoSQL drivers, prefer the driver's TLS API/configuration and consult the documentation for the version in use.

### 5.3. What Is the Difference Between a Truststore and a Keystore for mTLS?

- **Client-side truststore:** holds trusted CAs/certificates to verify the database server.
- **Client-side keystore:** holds the **client's certificate and private key** if the server requires mTLS.
- **Database server-side truststore:** holds trusted CAs/certificates to verify clients when mTLS is enforced.

In the `context.init(null, ...)` example, the first argument is `null`, meaning the client does not present its own certificate. When mTLS is required, configure a `KeyManagerFactory` from a keystore containing the private key and pass `keyManagers` to `SSLContext.init(...)`, while still keeping server trust chain and hostname verification enabled.

## 6. Applying to Each NoSQL Driver

### 6.1. MongoDB Java Driver

With the MongoDB Java Driver, enable TLS, supply an SSL context with the appropriate truststore, and keep hostname verification enabled:

```java
SSLContext context = DatabaseTls.fromTruststore(
    Path.of("/secrets/db-truststore.p12"),
    truststorePasswordFromSecretManager
);

ConnectionString address = new ConnectionString(
    "mongodb://mongo01.prod.example.internal:27017/?tls=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(address)
    .applyToSslSettings(ssl -> ssl
        .enabled(true)
        .context(context)
        .invalidHostNameAllowed(false))
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    client.getDatabase("orders").runCommand(new Document("ping", 1));
}
```

The example requires corresponding Java Driver imports/dependencies and a truststore password variable supplied by a secrets management system. `invalidHostNameAllowed(false)` emphasizes that the client **must not skip name checks**. With `mongodb+srv://` URIs, check the default TLS behavior and node discovery mechanism of the driver version in use; ensure the certificates of all discovered nodes match the hostnames the client uses.

Relaxed options such as `tlsAllowInvalidCertificates`, `tlsAllowInvalidHostnames`, `tlsInsecure`, or `invalidHostNameAllowed(true)` break server authentication; never use them as a "quick fix" for certificate errors in real deployments.

### 6.2. Redis with Lettuce

With Redis, the `rediss://` URI convention is commonly used to create TLS connections:

```java
RedisClient client = RedisClient.create(
    "rediss://cache.prod.example.internal:6380/0"
);

try (StatefulRedisConnection<String, String> connection = client.connect()) {
    String value = connection.sync().get("health:check");
} finally {
    client.shutdown();
}
```

Do not embed Redis passwords in example URIs or logs. In real deployments, supply credentials from a secrets manager, configure the CA/truststore if using a private CA, and **verify that the driver actually checks both certificate and hostname** for your chosen version and client initialization method. Simply specifying `rediss://` while accidentally disabling `peer verification` still fails security requirements.

If Redis sits behind a proxy or managed service, the hostname must match the certificate of the **actual TLS endpoint**. Checking a managed proxy's name differs from connecting directly to individual Redis nodes.

### 6.3. Cassandra Java Driver

With Cassandra, the driver can open connections to multiple nodes. Enable TLS via the Java Driver version's SSL engine configuration, provide the truststore, and enable hostname validation. When using DataStax Java Driver 4, configuration typically lives under `advanced.ssl-engine-factory`; exact property names and defaults must be verified against the deployed driver version.

Check all three conditions:

1. TLS is enabled for client connections to all relevant Cassandra nodes.
2. Each node's certificate builds a valid chain to a CA trusted by Java.
3. Contact point names and cluster-advertised node addresses match the SAN; if the driver connects by IP, the certificate needs a valid IP SAN or a safe connection addressing mechanism must be configured.

**Do not infer** that because the cluster has TLS enabled or the first connection succeeds, every subsequent node has a valid certificate. Cassandra has its own `SELECT`/`MODIFY` permissions and authentication; TLS does not automatically grant those permissions.

### 6.4. Neo4j Java Driver

The Neo4j Java Driver uses URI schemes to specify the secure connection mode. Example:

```java
try (Driver driver = GraphDatabase.driver(
        "neo4j+s://graph.prod.example.internal:7687",
        AuthTokens.basic(dbUser, dbPassword))) {

    driver.verifyConnectivity();
}
```

`neo4j+s://` is used for encrypted connections with certificates verified according to the driver's trust policy. When using an internal CA, configure a driver-supported trust policy/truststore; do not assume every JVM already contains the internal CA. The `neo4j+ssc://` scheme has self-signed certificate trust semantics different from `neo4j+s://` and should not be chosen just to bypass PKIX/hostname errors in production.

With Neo4j clusters or routing URIs, verify the hostnames/certificates of the servers the driver actually connects to after discovery, not only the initial URI hostname.

### 6.5. Quick Comparison Table

| DBMS | Enable Encryption | Mandatory Verification | Situations to Watch |
| --- | --- | --- | --- |
| MongoDB | TLS in URI or `MongoClientSettings` | PKIX/truststore and hostname | Replica sets, SRV discovery, each member having a different name |
| Redis | TLS via Lettuce/`rediss://` or client TLS | CA and peer hostname verification | TLS proxies, Redis clusters, changing cache nodes |
| Cassandra | Java Driver SSL engine | CA and hostname validation per node | Contact points, advertised node IP/DNS |
| Neo4j | URI scheme/driver TLS config | Trusted chain and hostname per trust policy | Bolt/routing discovery, cluster nodes |

**General guideline:** use stable DNS names with CA-issued certificates, enable TLS, and verify trust paths and names on *every* connection the driver opens, including connections established after discovery/reconnect.

## 7. How to Diagnose Certificate Errors

### 7.1. Inspecting the Certificate from an Endpoint

Use `openssl s_client` to inspect the chain provided by the server and test hostname verification:

```bash
openssl s_client \
  -connect db01.prod.example.internal:27017 \
  -servername db01.prod.example.internal \
  -verify_hostname db01.prod.example.internal \
  -verify_return_error \
  -showcerts
```

For an internal CA, add `-CAfile company-db-root-ca.pem` or a reliably distributed CA bundle. `-servername` sends SNI in the handshake; `-verify_hostname` instructs OpenSSL to verify the name. When connecting directly by IP, OpenSSL provides `-verify_ip`.

**Important limitation:** OpenSSL tools and the JVM may use different CA stores and validation policies. OpenSSL success is only diagnostic information; you must still test with the actual Java application and truststore/driver.

Quickly inspect fields on a PEM certificate obtained from a trusted source:

```bash
openssl x509 -in server.pem -noout -text
```

Examine `Subject Alternative Name`, `Issuer`, `Validity`, `Basic Constraints`, and `Extended Key Usage`. Do not treat seeing an issuer that "looks right" as a substitute for signature and trust-chain verification.

### 7.2. Error Classification and Remediation

| Error Symptom | Common Cause | Proper Remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | CA not yet trusted, missing intermediate, or invalid chain | Verify the server sends the complete chain; deploy the proper CA into an authorized truststore; do not blindly import leaf certificates. |
| `No subject alternative DNS name matching` / `No name matching` | Connected host is not in the SAN | Use the correct hostname, reissue the certificate with the proper SAN, or fix node discovery configuration. |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Certificate expired/not yet valid, clock skew | Check system time, validity dates, and certificate issuance/rotation processes. |
| `handshake_failure` / `protocol_version` | Incompatible TLS version/ciphers, server policy, or client auth | Check TLS config on both sides, Java/driver support, mTLS requirements, and handshake logs. |
| `bad_certificate` / `certificate_required` | Server rejected client certificate or required mTLS not satisfied | Provision the proper client certificate + private key, trust chain, and client auth policy. |
| Fails only on node switch or reconnect | Some nodes have different certificates/SANs/CAs or unsynced config | Inspect all nodes, driver-discovered names, and rollout policies. |

JSSE diagnostic flags can be used while reproducing errors:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

TLS handshake logs can be verbose and contain sensitive metadata; enable only under controlled conditions in appropriate environments and turn off afterward. **Never** fix errors using `trustAllCertificates`, `NoopHostnameVerifier`, `setVerifyPeer(false)`, or a custom `X509TrustManager` that accepts all certificates.

## 8. Operating Certificates in Production

Secure TLS requires certificate lifecycle management, not just initial setup:

1. **Inventory endpoints:** identify every hostname/IP that the Java app and NoSQL drivers can connect to, including discovered nodes and standby endpoints.
2. **Issue accurate SANs:** use organization-approved CAs, server TLS certificates, complete chains, and validity periods matching policy.
3. **Manage trust anchors:** distribute CAs/truststores under controlled processes with least-privilege read access for runtime, keeping server/client private keys separate and protected by a secrets manager.
4. **Monitor expiration:** alert before certificates expire; proactively plan certificate and CA rotations with trust overlap periods when needed.
5. **Post-rollout verification:** new connections, reconnects, failovers, and connections to every node must verify successfully; remember existing pooled connections may not perform a new handshake immediately.
6. **Revoke when needed:** for key compromise risks, assess revocation/key-rotation workflows, how applications consume CRL/OCSP policies, and recovery timelines; merely deleting a PEM file on the server does not invalidate open sessions.
7. **Telemetry:** track handshake failures, certificate validation errors, hostname mismatches, post-deploy connection failures, and expiration dates; avoid logging private keys, truststore passwords, or full application data.

With TLS termination at a load balancer/proxy, the Java client only directly verifies the TLS endpoint it connects to. If the proxy forwards traffic to the database over another connection, the **proxy → database** segment needs its own TLS policy; protecting one hop does not automatically protect all hops.

## 9. Misconceptions That Lead to Dangerous Configurations

- **"Setting `tls=true` is enough."** TLS may be enabled while lacking CA validation or hostname verification; a man-in-the-middle can still impersonate the server.
- **"Any self-signed certificate is acceptable."** Self-signed/private CAs can be used in a managed trust model, but the trust anchor must be distributed from the proper source and full name checks performed.
- **"Trusting the certificate the server returns on first connection is safe."** Without out-of-band trust verification, the first connection can already be intercepted.
- **"Switch to IP connections to avoid DNS errors."** Connecting by IP requires a matching IP SAN; changing the call pattern usually causes hostname verification to fail.
- **"Enabling mTLS eliminates the need for database authorization."** mTLS can authenticate service identity; read/write permissions on collections, keyspaces, tables, or graphs must still be controlled.
- **"The server uses a valid certificate, so every node is valid."** Cluster drivers can open subsequent connections to different advertised hostnames and must verify each independently.
- **"We have a VPN or VPC, so TLS isn't needed."** Isolated networks reduce attack surface but do not replace endpoint verification and in-transit data protection.

## 10. Exercise and Completion Criteria

A Spring Boot service uses MongoDB (replica set), Redis (cache), and Neo4j (graph) with TLS enabled. The environment uses an internal CA; after moving one MongoDB node to a new hostname, connections begin reporting SAN errors.

**Practice requirements:**

1. Draw the connection paths app → MongoDB/Redis/Neo4j, list the actual TLS endpoints, and identify which names each driver must verify.
2. Explain the difference between `PKIX path building failed` and hostname mismatch. Show why adding the CA to the truststore does not fix a SAN error.
3. Build a PKCS#12 truststore from a verified CA, configure the SSL context or appropriate TLS options, and ensure no `trust all` options are enabled.
4. Inspect the URI, certificate/SAN, and discovery mechanism of the new MongoDB node; propose a fix using proper host naming or a validly reissued certificate.
5. Build a test matrix: valid CA/valid SAN, wrong CA, missing intermediate, wrong SAN, expired, standby node with different name, reconnect, and mTLS requirement missing a client certificate.
6. Propose how to monitor expiration, rotate trust anchors, and test failover before deploying changes to production.

| Test Case | Expected Result |
| --- | --- |
| Trusted CA, matching SAN, valid certificate | Handshake succeeds; driver proceeds to DB authentication and authorized queries. |
| Untrusted CA or invalid chain | Handshake fails; does not downgrade to an unauthenticated connection. |
| Valid CA but mismatched SAN | Handshake fails; hostname verification is not disabled. |
| Expired or not-yet-valid certificate | Rejected according to time validity policy. |
| Server requires mTLS but client lacks a valid certificate | Connection rejected; client identity managed via a dedicated keystore. |
| Failover to a new node with an invalid SAN | Connection to the new node fails, system reports a clear error; detected via testing/monitoring. |

**Completion criteria:** the learner clearly explains encryption, CA trust, hostname verification, and SNI; distinguishes truststore from keystore; configures Java NoSQL connection paths with full verification; reads and diagnoses PKIX/SAN errors; and proves via negative tests that the client rejects untrusted or misidentified servers.
