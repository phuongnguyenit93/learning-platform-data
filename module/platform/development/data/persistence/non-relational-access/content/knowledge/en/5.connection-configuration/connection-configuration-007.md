# Transport Encryption, Certificate Verification, and TLS Configuration

## 1. Why Does TLS Belong in NoSQL Data Access Design?

Java applications routinely transmit data and credentials over the network when interacting with MongoDB, Redis, Cassandra, or Neo4j. Even when a database accepts connections only from an internal network, traffic can traverse multiple hosts, nodes, proxies, load balancers, or deployment zones. Without transport protection, a party able to observe or intercept the network path can read sensitive payloads, tamper with commands, or impersonate the server.

**Transport Layer Security (TLS)** protects the communication channel. In the **Connection and Configuration** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, TLS is part of driver design and connection lifecycle: configuring clients properly, trusting the right certificates, detecting errors, and operating safely when certificates rotate. TLS configuration must align with the access requirements and architecture of each **document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j)** store while meeting latency, consistency, transaction, and fault-tolerance requirements.

After this lesson, you should be able to explain:

- What TLS protects and what it **does not** replace.
- Why enabling encryption while **skipping certificate or hostname verification** remains dangerous.
- The roles of **CA, certificate chain, SAN, truststore, keystore, SSLContext, and mTLS** in Java applications.
- How to configure TLS connections for the four NoSQL stores and avoid leaking secrets.
- How to test prior to deployment, rotate certificates, and handle handshake errors while the application is running.

## 2. Three Security Properties of TLS

| Property | What TLS Provides | Example in NoSQL Access |
|---|---|---|
| **Confidentiality** | Encrypts application data sent across the TLS session | Reduces risk of exposing query payloads, accounts, and read results |
| **Integrity** | Detects modification of data in transit | Reduces risk of an intermediary altering update commands |
| **Peer authentication** | Client verifies the server's certificate against trust policy and target name | Prevents the application from sending queries to an impostor server |

**TLS does not replace** database account authentication, authorization on collections/keys/tables/graphs, encryption at rest on disk, log redaction, or input validation. A TLS connection to the **right server** can still execute unauthorized commands if credentials or permissions are misconfigured.

**One-way TLS** typically means the server presents a certificate and the client verifies the server. **Mutual TLS (mTLS)** additionally requires the client to present a certificate so the server verifies the client's identity. mTLS and passwords/tokens/roles can coexist; never assume enabling mTLS alone grants data read/write permissions.

### 2.1. TLS Protects Each Network Segment Individually

~~~mermaid
flowchart LR
    A["Java Application"] -- "TLS segment 1" --> B["Proxy / Load Balancer"]
    B -- "TLS segment 2 or private connection" --> C["NoSQL Database"]
    C -- "Replication / cluster traffic" --> D["Another database node"]
~~~

If a proxy **terminates TLS** and then connects in plaintext to the database, the hop from proxy to database is not protected by the first segment's TLS. If database nodes communicate over a separate channel, inspect **inter-node encryption settings** rather than inferring them from TLS between Java and the database.

A design may encrypt each segment through a proxy; identify who holds private keys, where TLS terminates, and how each segment verifies the right endpoint. Avoid phrasing like "all data is encrypted on the network" when only one segment is encrypted.

## 3. TLS Handshake and Chain of Trust

Conceptually, a one-way TLS connection follows these steps:

~~~mermaid
sequenceDiagram
    participant App as Java Driver
    participant DB as Database / TLS Endpoint
    App->>DB: ClientHello: TLS version, supported ciphers, SNI
    DB-->>App: ServerHello + certificate chain + handshake data
    Note over App: Verify chain, CA, validity, and hostname
    App->>DB: Complete cryptographic verification/handshake
    DB-->>App: Complete TLS session
    App->>DB: Database commands protected by TLS
    DB-->>App: Results protected by TLS
~~~

This diagram simplifies the TLS 1.2/1.3 sequence. With **mTLS**, the server also requests a client certificate during the handshake and verifies it. Exact cryptographic and verification steps depend on the negotiated TLS version and cipher suite.

For the client to trust the right server, two conditions must be met:

1. **Certificate trust:** a valid certificate chain leading to a client-trusted CA (or equivalent trust policy), valid signatures, within validity period, and valid for the intended key usage.
2. **Target name matches certificate:** the hostname the client connects to matches an identity declared in the certificate's **Subject Alternative Name (SAN)**. This check must be performed by the TLS stack/driver or its corresponding configuration.

Condition 1 alone is insufficient. A valid certificate issued to `db-other.example.internal` must not be accepted as proof of identity for `orders-db.example.internal`.

### 3.1. Distinguishing CA, Server Certificate, and Private Key

| Component | Function | Typical Location |
|---|---|---|
| **Root CA certificate** | Trust anchor starting the client's chain of trust | Application truststore or OS/JVM CA store |
| **Intermediate CA certificate** | Signs lower-tier certificates | Provided by the server in the chain or present in trust configuration |
| **Server certificate** | Declares the TLS endpoint's identity, including SANs | Database server/proxy |
| **Server private key** | Proves possession of the key matching the server certificate | Stored securely on server/proxy, never copied to the Java client |
| **Client certificate + private key** | Identity presented by the client when server requires mTLS | Java application's keystore/secret volume |

A **truststore** answers "who does Java trust to sign certificates?". A **keystore** holds keys/certificates Java uses to **present its own identity** when mTLS is used. Both can be stored in **PKCS#12** format (e.g., `.p12`, `.pfx`), yet serve different purposes.

A password protecting a truststore file is **not the same** as a private key secret. Public CA certificates can be distributed, whereas **private keys** and keystore passwords must be strictly protected.

### 3.2. Connection Names, SAN, and SNI

Suppose a database certificate contains:

~~~text
DNS SAN:
  mongo-01.db.example.internal
  mongo-02.db.example.internal
  mongo-router.db.example.internal
~~~

If Java connects to `mongodb://mongo-router.db.example.internal:27017/?tls=true`, the TLS endpoint must present a certificate valid for that name. When the driver connects to another node or receives a node list from the cluster, every endpoint the driver connects to must also verify against the **actual name used**.

**SNI (Server Name Indication)** tells the server/proxy which hostname the client intends to reach so it can select the right certificate. SNI does not replace hostname verification. Connecting directly by IP address typically requires an **IP SAN** in the certificate; if the certificate only carries DNS SANs, switching from IP to the matching DNS hostname is the standard fix.

**Never disable hostname verification to work around SAN errors.** The right fix is correcting the connection name, provisioned DNS name, or endpoint certificate.

### 3.3. Validity, Usage, and Revocation

Beyond CA and SAN, certificate verification also involves:

- Validity window `notBefore`/`notAfter`.
- Signatures, algorithms, and key strengths permitted by Java/TLS policy.
- `Extended Key Usage` and server/client role constraints where applicable.
- **CRL/OCSP** policies or other revocation checks if required by the organization.

Do not assume every Java driver **automatically performs online revocation checks** identically. If CRL/OCSP is required, verify the actual JVM, trust manager, TLS provider, and network path configuration. Skewed system clocks can also cause valid certificates to appear not-yet-valid or expired.

## 4. How Does the JVM Verify Certificates?

In Java, TLS typically runs through **JSSE**: `SSLContext`, `TrustManager`, `KeyManager`, and related classes.

- **TrustManager** decides whether a certificate chain is trusted.
- **KeyManager** selects the application's certificate/private key when mTLS is needed.
- **SSLContext** encapsulates security settings for a connection or client.
- **Driver** must use that `SSLContext` and keep **hostname verification** enabled for the endpoint.

An **`SSLContext` with a valid TrustManager does not by itself prove hostname verification is enabled**. For clients built on `SSLSocket`/`SSLEngine`, the driver must also set the endpoint identification algorithm or perform equivalent name checking. Never conclude "having a truststore makes it secure" without verifying the driver's actual behavior.

### 4.1. Default Truststore vs. Custom Truststore

**Default truststore:** convenient for certificates signed by public CAs trusted by the runtime. Check which truststore the JDK/container build uses; minimal container images may lack expected CAs.

**Custom truststore:** suitable for internal CAs or when the organization wants to restrict accepted CAs explicitly. Note: creating a custom truststore containing only the database CA means other TLS connections sharing that `SSLContext` will no longer trust public CAs. Configure **per client/driver** rather than overriding a JVM-wide setting if the application also calls other systems.

Never place a CA private key inside the application. Include only the **public certificates of trusted CAs** in the truststore.

## 5. Java Example: Building an SSLContext from a PKCS#12 Truststore

This example uses standard Java with no database-specific dependency. The truststore holds CA certificates to verify servers. The password comes from application secret/configuration at startup; it is not hardcoded.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

final class DatabaseTls {
    private DatabaseTls() {}

    static SSLContext fromTrustStore(
        Path trustStorePath,
        char[] trustStorePassword
    ) throws Exception {
        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStorePath)) {
            trustStore.load(in, trustStorePassword);
        }

        TrustManagerFactory trustFactory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustFactory.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null, // client certificate not yet configured
            trustFactory.getTrustManagers(),
            new SecureRandom()
        );
        return context;
    }
}
~~~

**Accurate understanding:** `TrustManagerFactory` checks the chain against CAs in the truststore; the TLS protocol version is negotiated per JVM/endpoint/driver settings. `SSLContext.getInstance("TLS")` does not force every connection onto TLS 1.3. If policy requires **TLS 1.2 or higher** or TLS 1.3 only, configure allowed protocols at the driver/JSSE layer and test compatibility rather than inferring it from the `SSLContext` name.

Code creating `SSLContext` does not establish a connection or check SANs; the application must **pass the context to the driver and keep hostname verification enabled**. When multiple NoSQL stores use different CAs, create separate corresponding SSLContexts.

### 5.1. Adding a Client Certificate for mTLS

If the server requires client certificate authentication, add a keystore containing the application's **private key + certificate chain**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

static SSLContext mutualTlsContext(
    Path trustPath, char[] trustPassword,
    Path clientKeyPath, char[] clientKeyPassword
) throws Exception {
    KeyStore trustStore = KeyStore.getInstance("PKCS12");
    try (InputStream input = Files.newInputStream(trustPath)) {
        trustStore.load(input, trustPassword);
    }
    TrustManagerFactory trusts =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
    trusts.init(trustStore);

    KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
    try (InputStream input = Files.newInputStream(clientKeyPath)) {
        clientKeyStore.load(input, clientKeyPassword);
    }
    KeyManagerFactory keys =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
    keys.init(clientKeyStore, clientKeyPassword);

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
        keys.getKeyManagers(),
        trusts.getTrustManagers(),
        new SecureRandom()
    );
    return context;
}
~~~

This is a **method body** intended for a utility class; the example uses the same password to unlock the keystore and the private key. In real systems, the two passwords may differ, and secrets must be supplied via an appropriate secret management mechanism.

With mTLS, **both sides verify each other**: Java verifies the server, and the server verifies the client against its trusted CA and policy. mTLS errors can occur even when the client trusts the server's CA if the server does not trust the client certificate, the client key is missing, or the certificate lacks the `clientAuth` extended key usage.

## 6. MongoDB: Enabling TLS and Verifying Endpoints

MongoDB connections can use `mongodb://` with `tls=true`. With `mongodb+srv://`, TLS is typically enabled by default per connection string rules unless explicitly disabled; check the actual driver and cluster configuration.

~~~text
mongodb://mongo-01.db.example.internal:27017/?tls=true
mongodb+srv://mongo-cluster.example.internal/
~~~

In the Java Sync Driver, you can pass the truststore-configured `SSLContext`:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

// tlsContext is created from DatabaseTls.fromTrustStore(...).
ConnectionString uri = new ConnectionString(
    "mongodb://mongo-01.db.example.internal:27017/?tls=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(uri)
    .applyToSslSettings(ssl -> ssl
        .enabled(true)
        .context(tlsContext)
        .invalidHostNameAllowed(false))
    .build();

try (MongoClient mongo = MongoClients.create(settings)) {
    Document answer = mongo
        .getDatabase("app")
        .runCommand(new Document("ping", 1));
    // Log only success/failure status, never secrets.
}
~~~

This snippet is a configuration fragment **placed in an initialization method or connectivity test**; it omits database credentials, pool settings, retries, and dependency injection wiring. In server applications, create a shared `MongoClient` and close it at shutdown, **never** per HTTP request.

Key points:

1. `enabled(true)` enforces TLS for connections opened by this client.
2. `context(tlsContext)` uses the application-specified CAs.
3. `invalidHostNameAllowed(false)` preserves hostname verification; never set `true` to suppress certificate errors.
4. For replica sets/sharded clusters, the driver can connect to **multiple discovered nodes**. Each node's certificate must match the hostname used by the driver.
5. Transport TLS does not govern `readConcern`, `writeConcern`, transactions, or collection permissions.

When connecting through a proxy or cluster hostname, verify both the initial name and discovered endpoint names. Hostname mismatches on secondary nodes often appear only during failover or when opening new connections, so test node-failover paths too.

## 7. Redis: Using TLS Endpoints and Peer Verification

Redis deployments may support TLS or plaintext depending on server/managed-service configuration. In URIs, `rediss://` typically denotes Redis over TLS, whereas `redis://` denotes non-TLS connections.

~~~text
rediss://cache.db.example.internal:6380
~~~

**Do not guess that every TLS Redis deployment uses port 6380.** Ports and auth policies depend on infrastructure. Only use the endpoint and port provided by the real deployment configuration.

Example initializing `RedisURI` with Lettuce:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder
    .redis("cache.db.example.internal", 6380)
    .withSsl(true)
    .withVerifyPeer(true)
    .build();

RedisClient client = RedisClient.create(uri);
try (StatefulRedisConnection<String, String> connection =
         client.connect()) {
    String result = connection.sync().ping();
} finally {
    client.shutdown();
}
~~~

This snippet focuses on TLS and omits **Redis ACL username/password** setup. In real deployments, retrieve credentials from a secret manager or secure config and pass them via the supported API, avoiding concatenating passwords into URIs and logging them. If Redis uses an internal CA, configure Lettuce's trust manager / SSL options per the driver version in use; `RedisURI` settings alone do not make the JVM trust an internal CA.

Lettuce provides sync, async, and reactive APIs; regardless of API style, apply proper TLS for real connections. **Switching to reactive does not make a certificate more trustworthy.**

Even when Redis serves only as a cache, TLS remains important: caches can hold session tokens, profile info, and sensitive results. Conversely, TLS does not make cached data durable; also account for persistence, replication, TTL, eviction, and permissions.

## 8. Cassandra: Client-to-Node TLS vs. Node-to-Node Encryption

In Cassandra, distinguish **client-to-node encryption** from **node-to-node communication encryption**. Client/native protocol port encryption must be enabled and properly configured on the Cassandra side before the Java driver connects with TLS. Enabling TLS solely on the client while the server speaks plaintext causes handshake failures rather than a secure connection.

One initialization approach with Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import javax.net.ssl.SSLContext;

SSLContext context = DatabaseTls.fromTrustStore(
    trustStorePath, trustStorePassword
);

try (CqlSession session = CqlSession.builder()
    .addContactPoint(
        new InetSocketAddress("cass-01.db.example.internal", 9042)
    )
    .withLocalDatacenter("dc1")
    .withSslContext(context)
    .build()) {
    session.execute("SELECT release_version FROM system.local");
}
~~~

Here `trustStorePath` and `trustStorePassword` come from real config/secrets; `dc1`, host, and port are illustrative. Verify the real datacenter, topology, authentication provider, and TLS port in the deployment.

**Mandatory check for the Cassandra driver:** verify how **endpoint identity / hostname verification** is configured for the exact **driver version and SSL engine factory** in use. Calling `withSslContext(context)` alone may not guarantee the driver matches SANs against DNS hostnames across all versions/configurations. Enable and confirm this mechanism per the exact version's API/docs; if the driver or config does not support it, adjust connection/deployment setup to ensure proper identity verification rather than skipping the requirement.

In a cluster, the driver opens connections to discovered nodes. Certificates must cover the identities the driver uses for every node. Sharing one CA across the cluster is insufficient if nodes advertise IP addresses while certificates only carry DNS SANs.

Node-to-node encryption, consistency levels, replica counts, and read/write guarantees are independent settings. TLS secures transport; it does not make a Cassandra query achieve `QUORUM` or relational ACID transactions.

## 9. Neo4j: URI Schemes Convey Encryption Policy

The Neo4j Java Driver supports URI schemes with specific security semantics. Common forms:

| Scheme | Configuration Semantics |
|---|---|
| `neo4j+s://` | Neo4j routing, TLS with certificate verified against trust mechanism |
| `bolt+s://` | Direct Bolt connection, TLS with certificate verification |
| `neo4j+ssc://` / `bolt+ssc://` | Accepts self-signed certificates per corresponding mode; **never choose for production merely to bypass certificate errors** |
| `neo4j://` / `bolt://` | Cannot infer verified TLS from scheme name alone; inspect actual configuration |

Prefer `+s` with a trusted CA chain whenever server identity verification is required. For internal-CA certificates, configure appropriate trust using the mechanism supported by your Neo4j driver version; never switch to `+ssc` as a workaround for a missing CA.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String url = "neo4j+s://graph.db.example.internal:7687";
String username = neo4jUsername; // loaded from configuration
String password = neo4jPassword; // loaded from secret manager

try (Driver driver = GraphDatabase.driver(
         url,
         AuthTokens.basic(username, password)
     )) {
    driver.verifyConnectivity();
}
~~~

In the example, credentials are not hardcoded; the URI and CA verification method depend on driver/deployment. `verifyConnectivity()` checks connectivity at the driver level; in operations, also test **routing paths and nodes reached after failover**. In managed environments, follow the endpoints/schemes and CA policies provided by the service.

TLS does not replace Neo4j roles/privileges. Use least-privilege accounts for graph queries and manage passwords/secrets outside source code.

## 10. Testing Certificate Verification with Negative Cases

A "successful" connection proves less than you might assume. If configuration accidentally trusts every certificate or skips hostname verification, connections still succeed against an impostor server. Therefore, test **expected failures**.

| Scenario | Expected Outcome |
|---|---|
| Valid server certificate, trusted chain, matching SAN | TLS connection succeeds |
| Certificate signed by another, untrusted CA | TLS handshake **fails** |
| Trusted CA, yet SAN **does not match hostname** | Connection **fails** |
| Expired or not-yet-valid certificate | Handshake/verification **fails** |
| mTLS client missing certificate when server requires it | Authentication/handshake **fails** |
| Client uses TLS while server endpoint accepts plaintext only | Connection **fails**; never silently falls back to plaintext |
| New cluster node has wrong SAN/CA | Connection to that node **fails**, with alerting |

**No real network attack is needed to test:** run a test server or TLS proxy with controlled certificates in a test environment and verify Java driver behavior. A "wrong SAN must fail" test quickly catches configurations that skip hostname verification.

### 10.1. Inspecting Certificates and TLS Paths from the Deployment Environment

You can use TLS admin tools in permitted environments, for example:

~~~bash
# Run from a host that can reach the endpoint; direct TLS example.
openssl s_client \
  -connect mongo-01.db.example.internal:27017 \
  -servername mongo-01.db.example.internal \
  -showcerts
~~~

The output helps inspect the certificate and TLS version when an endpoint speaks TLS directly, yet **does not replace testing chain + hostname verification in the Java driver**. Some protocols require custom handshake steps or sit behind proxies; use tools compatible with the endpoint. Never paste output containing internal details or secrets onto public systems.

Additional checks from the Java runtime:

1. Does the application have the right truststore/CA and certificate chain?
2. Is the DNS name being dialed listed in SAN?
3. Do all cluster/proxy endpoints present valid certificates?
4. Has the driver disabled `invalidHostNameAllowed`, `verifyPeer`, or similar flags?
5. Do failover/rotation reconnects re-verify endpoints properly?

## 11. Common TLS Errors and Isolation

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `PKIX path building failed` | JVM cannot build chain to a trusted CA, missing intermediate or wrong CA | Active truststore, chain sent by server, CA certificate |
| `No subject alternative names matching` / hostname mismatch | Dialed DNS/IP differs from certificate SAN | Endpoint name, SANs, addresses returned by cluster discovery |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Certificate expired, not yet valid, or clock skewed | `notBefore`, `notAfter`, host clock |
| `handshake_failure` | Protocol/cipher mismatch, missing client certificate, server config | TLS version, mTLS policy, server logs, JSSE config |
| `Unrecognized SSL message, plaintext connection?` | TLS client talking to plaintext endpoint or wrong port/proxy | Scheme/port, server TLS config, routing |
| Existing connections work while new ones fail | New cert invalid, incomplete CA rotation, different failover endpoint | Per-node config, whether truststore was reloaded |
| Only part of the cluster fails | One node advertises an address lacking a matching SAN, inconsistent config | Node list/advertised addresses, per-node certificates |

Exact messages vary by JDK and driver. **Never fix errors by installing a TrustManager that trusts all certificates** or disabling hostname checks; find the root cause.

### 11.1. Distinguishing TLS Errors from Database Authentication Errors

A valid TLS connection can still be rejected due to username/password, ACLs, or roles. Conversely, if the TLS handshake fails, database account authentication may not have even started. Diagnostic chain:

~~~text
DNS/Network -> TCP -> TLS handshake/verification
            -> Database authentication/authorization
            -> Query execution -> Application mapping
~~~

Instrumenting each stage distinguishes connectivity failures from business commands. Blind retries will not resolve missing CAs, mismatched SANs, or bad credentials, and can add load to the system.

## 12. Zero-Downtime Certificate Rotation and CA Changes

Certificates expire. Existing open connections may keep running under established sessions, yet new connections during pool expansion, reconnects, or node switches can fail. Prepare for **rotation** accordingly.

### 12.1. CA Rotation with an Overlap Window

A common procedure:

1. **Inventory:** locate endpoints, current CAs, SANs, expiration dates, drivers, truststores, mTLS client keys, and dependent apps.
2. **Stage the new CA:** issue/approve the new CA securely; update application truststores to temporarily trust **both old and new CAs** during transition if policy permits.
3. **Issue and roll out new server certs:** new certs have valid SANs and servers send full chains; roll out node by node / proxy by proxy per operational capacity.
4. **Test new connections and failovers:** actively open fresh connections from Java, checking all discoverable nodes and endpoints.
5. **Monitor handshake errors and remaining validity:** confirm no client still trusts only the old CA.
6. **Remove the old CA from truststores:** only after all related endpoints and clients have migrated, following organizational change-approval processes.

If rotating only a **leaf certificate** under the same CA, clients might not need truststore updates; still verify SANs, validity dates, and server/proxy reload behavior.

### 12.2. Do JVMs/Drivers Automatically Reload Truststores?

**Never assume yes.** Many applications load the truststore into an `SSLContext` at startup and hold long-lived clients/pools. Replacing the file on disk does not necessarily update an already-created trust manager. Use a supported strategy:

- Rolling restart of applications and verify new connections.
- Replace/recreate driver clients or SSLContext via a safe reload mechanism if the library supports it.
- Dedicated certificate-management solutions with verified distribution/reload mechanics.

When rotating **client mTLS** certificates, the server must trust the new chain before applications switch to the new key, and old-cert revocation/blocking must be planned.

### 12.3. Expiry Alerting

Track certificate expiration across **all endpoints**, not just public entry hostnames. Set alert thresholds with enough lead time for issuance and rollout. Beyond expiry, monitor:

- TLS handshake failure rates by driver and endpoint.
- New connection success/failure counts and pool acquisition errors.
- Certificate rotation rollout status and nodes still serving old certs.
- Node count changes and advertised hostname lists.

Never log or emit certificate private keys, passwords, URIs containing credentials, or full truststores into logs/metrics.

## 13. Secure Configuration for Deployment Environments

### 13.1. Minimum Configuration Principles

| Item | Practice |
|---|---|
| **Enable TLS** | Connect only to TLS endpoints; verify actual scheme/port and server config |
| **Trust the right CAs** | Use accepted public CAs or a dedicated truststore for internal CAs |
| **Verify hostnames** | Ensure SANs match dialed DNS/IP; never use flags that skip validation |
| **Protocols** | Prefer TLS 1.3 where compatible; require at least TLS 1.2 per policy and testing |
| **Credentials** | Separate account/password/token from certificates/keystores; use a secret manager |
| **mTLS if required** | Client keys in protected keystores, server trusts client-cert CA |
| **Connection lifecycle** | Size pools/clients sensibly, bound timeouts, monitor reconnect/failover |
| **Network controls** | Firewalls/private networks/allowlists as needed; still enforce TLS |
| **Rotation** | Maintain CA overlap workflows and test opening new connections after changes |
| **Audit** | Log service identity, admin actions, and errors appropriately while avoiding data leaks |

**Never store real passwords in source code, Git-committed templates, or logged URLs.** Secret paths and non-sensitive values can live in environment configuration; secrets should be injected at runtime by secret management. Avoid passing truststore/keystore passwords on command lines where process arguments may be visible.

### 13.2. Example Application Configuration (Illustrative)

~~~yaml
database:
  mongo:
    uri: "mongodb://mongo-01.db.example.internal:27017/?tls=true"
  redis:
    host: "cache.db.example.internal"
    port: 6380
    tls: true
    verify-peer: true
  cassandra:
    contact-points: ["cass-01.db.example.internal"]
    tls: true
    local-datacenter: "dc1"
  neo4j:
    uri: "neo4j+s://graph.db.example.internal:7687"
  tls:
    trust-store-path: "/run/secrets/db-truststore.p12"
    # Password provided by secret manager, not stored in YAML.
~~~

This is a **custom application configuration**, not a built-in set of keys automatically understood by Spring Boot or all drivers. You must write binding code passing values to MongoDB, Lettuce, Cassandra, and Neo4j per the actual driver version APIs; databases may need separate truststores. When passwords exist, supply them from an appropriate secret source.

### 13.3. TLS, Latency, and Throughput

TLS adds handshake, certificate verification, and encryption overhead. To avoid unnecessary cost:

- Reuse clients and connection pools appropriately; avoid a fresh TLS handshake on every request.
- Measure p50/p95/p99 of **connection acquisition**, handshakes (if instrumented), database round trips, and end-to-end API latency.
- Account for mass reconnection storms after failovers or certificate rotations.
- Avoid opening excessive concurrent connections that neither the pool nor database can sustain.

Never trade away **certificate verification** to shave off a few milliseconds. If TLS materially slows the system, measure the source of overhead and tune topology/pooling/cipher suites within security policy bounds.

## 14. Case-Study Exercises

**Context:** a Java application accesses MongoDB for orders, Redis for caching, Cassandra for events, and Neo4j for relationship queries. Infrastructure uses an internal CA, with each database having its own hostname. The MongoDB replica set has three nodes, Neo4j uses cluster routing, Redis sits behind a proxy, and Cassandra advertises internal node addresses.

The deployment team encounters these issues:

1. MongoDB connects fine to the first node, yet on failover to the second node the driver reports a hostname mismatch.
2. The Redis client reports `PKIX path building failed` even though the cache TLS endpoint works fine from another application.
3. The Cassandra client receives an `SSLContext`, yet no one has proven hostname verification is enabled.
4. For Neo4j, someone proposes switching `neo4j+s://` to `neo4j+ssc://` to "get connected quickly."
5. After replacing the truststore file at runtime, the Java application still does not trust the newly added CA.

**Tasks:**

- Identify which TLS or certificate mechanism to inspect for **each issue**.
- Design a list of positive and negative tests proving the application verifies servers.
- Propose a CA rotation procedure that avoids rejecting existing clients.
- Explain why a database connection can succeed while still failing security requirements.
- Outline metrics/alerts to catch certificate issues before service disruption.

**Solution guidance:**

- **MongoDB:** inspect SANs on the second node's cert and the hostnames advertised by the replica set. Fix names or certificates; never set `invalidHostNameAllowed(true)`.
- **Redis:** verify the actual truststore used by JVM/Lettuce, the chain presented by the proxy, and whether the internal CA is in that truststore; verify hostname and TLS peer verification.
- **Cassandra:** inspect the SSL engine factory and driver version API; enable or implement endpoint identity verification and **test that a valid-CA cert with a wrong SAN is rejected**.
- **Neo4j:** keep the verified `+s` scheme and install valid CA/trust settings; `+ssc` is not a production-grade certificate fix.
- **Truststore rotation:** the old `SSLContext` may already be cached in the pool. Use supported reload mechanics or rolling restart / recreate driver clients, then test opening fresh connections.

Minimum test criteria: valid certificates must connect; **untrusted CAs, mismatched hostnames, and expired certificates** must be rejected; for mTLS, clients lacking a cert must fail when the server mandates mTLS.

## 15. Pre-Production Checklist

Before allowing a Java adapter to access a NoSQL data store, verify:

1. **Right endpoints:** DNS, ports, proxies, and cluster discovery are fully inventoried.
2. **Right TLS:** every segment needing protection uses TLS, with no automatic plaintext fallback.
3. **Right chain:** root/intermediate CAs are loaded through a verified trust mechanism.
4. **Right identity:** SANs match hostnames/IPs the driver connects to, including failover nodes.
5. **Right policy:** allowed protocols/ciphers are enforced and mTLS is enabled where required.
6. **Right permissions:** database accounts follow least privilege; TLS does not replace auth/authz.
7. **Right lifecycle:** connection pools, timeouts, reload/restart, and certificate rotation are planned.
8. **Right verification:** both valid connections **and** invalid-cert rejections are tested.
9. **Right operations:** alerts cover certificate expiry, handshake failures, reconnects, and node errors.
10. **Right error handling:** never bypass verification, never retry config errors unboundedly, and never log secrets.

## 16. Key Takeaways

**Enabling TLS** protects data in transit; **verifying the certificate chain and hostname** is what lets Java know it is talking to the intended database. When **mTLS** is required, the application must also present a client certificate and protect its private key. Truststores, keystores, and SSLContext are the tools to enforce that policy in Java, yet you must still verify how each driver actually uses them.

Across MongoDB, Redis, Cassandra, and Neo4j, choose appropriate TLS endpoints, validate SANs on every node/proxy, manage secrets and certificate lifecycles, and test that invalid certificates are rejected. A trustworthy security configuration is one **proven by connectivity tests, negative tests, error telemetry, and rotation procedures**, not merely a `tls=true` flag in a config file.
