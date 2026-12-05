# TLS, truststores, and certificate verification

When an application uses **Spring Data Cassandra** to access Apache Cassandra through `CassandraRepository`, `CassandraTemplate`, or CQL, those APIs rely on the **Java driver** and `CqlSession` to communicate with the cluster. If the transport channel is unprotected, queries, authentication credentials, and result data can be observed or tampered with in transit.

**TLS (Transport Layer Security)** encrypts connections between the application and Cassandra nodes, checks data integrity, and lets the client verify the server's identity. However, enabling TLS is not enough: an encrypted connection that **skips certificate and hostname verification** can still connect to a spoofed endpoint.

This lesson belongs to the **Connection Configuration** chapter and focuses on **client-to-node TLS** for CQL native transport (typically port 9042), truststores, certificate chains, hostname verification, and Spring Boot/Java driver configuration. Node-to-node TLS inside Cassandra is a separate configuration area. Spring Boot examples are based on the **Spring Boot 3.5** line; when deploying in practice, consult the documentation for your exact version.

## 1. What does TLS protect?

Traffic between the application and Cassandra may carry:

- Cassandra authentication usernames and passwords.
- CQL `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and bound parameters.
- Business records in query results.
- Metadata used for connectivity and topology discovery.

| TLS property | Meaning |
|---|---|
| Confidentiality | Exchanged payloads are encrypted in transit |
| Integrity | Detects unauthorized tampering with data during transit |
| Server authentication | Client validates the certificate chain and identity of the Cassandra endpoint |
| Client authentication (optional) | With mTLS, the server also validates the client's certificate |

TLS **does not** replace CQL permissions, username/password auth (if required by the cluster), or consistency rules (`LOCAL_QUORUM`, `ONE`, etc.). Nor does TLS fix queries missing a partition key or make paging faster.

```mermaid
flowchart LR
    A["Spring Data Cassandra<br/>Repository / Template"] --> B["Java Driver / CqlSession"]
    B --> C["TLS handshake"]
    C --> D["Cassandra node<br/>CQL native transport"]
    E["Client truststore<br/>Trusted CA"] -. "verify chain" .-> C
    F["DNS/IP endpoint"] -. "match SAN" .-> C
    G["Server keystore<br/>private key + certificate"] -.-> D
    H["Client keystore<br/>mTLS only"] -.-> C
```

A Java driver can connect to **multiple nodes** after discovering topology. Therefore, the truststore and SANs must cover **all endpoints the driver actually connects to**, not only the first contact point.

## 2. Keys, certificates, and certificate chains

### 2.1. What does an X.509 certificate contain?

An X.509 server certificate typically contains:

- **Public key** bound to the server; the matching private key must be protected on the node.
- **Issuer** (the issuing CA), the issuer's signature, and the validity period.
- **Subject Alternative Name (SAN)**: DNS names or IP addresses the certificate is authorized to represent.
- Extensions such as Key Usage / Extended Key Usage, including `serverAuth` where appropriate.

The server must possess its private key to prove identity during the TLS handshake; client applications **do not need and should never hold a Cassandra node's private key**. Clients only need public certificates for verification.

A PEM certificate typically looks like:

```text
-----BEGIN CERTIFICATE-----
... base64 content ...
-----END CERTIFICATE-----
```

This is a format illustration, not a usable certificate. Private keys have a different header, such as `-----BEGIN PRIVATE KEY-----`; never commit real private keys to Git or emit them in logs.

### 2.2. How does a truststore differ from a keystore?

| Component | Typical contents | Where used | Role |
|---|---|---|---|
| **Server keystore** | Server certificate, chain, and **private key** | Cassandra node | Proves server identity |
| **Client truststore** | Trusted root/intermediate CAs, or trusted server certificates | Java driver / Spring Boot | Verifies the server |
| **Client keystore** | Client certificate and **private key** | Application when using mTLS | Proves client identity |
| **Server truststore** | Trusted client CAs/certificates | Cassandra node when using mTLS | Verifies the client |

With **one-way TLS**, Cassandra needs a server keystore and the Java driver needs trust material sufficient to verify the server. **A client keystore is not required.** With **mutual TLS (mTLS)**, each side must hold its own certificate/keypair and trust the peer's certificate per policy.

Java can store certificate/key material in several formats:

- **PEM**: text-based certificates or private keys; convenient when mounting Kubernetes Secrets.
- **PKCS#12** (`.p12`, `.pfx`): container holding certificates/keys or trusted certificate entries.
- **JKS** (`.jks`): traditional Java KeyStore format.

A file extension alone does not guarantee its contents: `cassandra-truststore.p12` may hold only a public CA certificate, while `client.p12` may hold a private key and certificate. Distinguish **role** before configuring.

### 2.3. CAs and certificate chains

When Cassandra presents a server certificate, the Java driver must validate the signature and build a trust chain up to a **trust anchor** in its truststore. Example:

```text
Root CA (trusted in client truststore)
  └── Intermediate CA
       └── cassandra-1.example.internal (server certificate)
```

Typically, the application trusts the **CA certificate** and does not need to import each node's individual certificate when issued by an authorized CA. The server must present any required intermediate chain; a missing intermediate can cause certificate verification to fail even if the root CA is in the truststore.

If a lab cluster generates self-signed certificates, you can trust the corresponding certificate directly. In long-lived environments, issuing certificates via a CA with a rotation workflow is much easier to manage.

**Never copy a CA or server private key into a client truststore.** Only use public certificates from verified sources.

## 3. Hostname verification: the right CA does not guarantee the right server

Beyond checking signatures, expiration, and the certificate chain, the application must verify that **the connected endpoint name matches the certificate**.

Suppose the client opens a connection to `cassandra-1.example.internal`:

- If SAN contains `DNS:cassandra-1.example.internal`, the hostname identity matches.
- If SAN contains only `DNS:cassandra-2.example.internal`, it is not accepted as the same host.
- If the client connects by IP `10.20.30.11`, a certificate with only a DNS SAN **is not enough** to validate the IP; an `IP Address:10.20.30.11` SAN is required.

| Host/IP used by driver | Certificate SAN | Expected result |
|---|---|---|
| `cassandra-1.example.internal` | `DNS:cassandra-1.example.internal` | Hostname matches |
| `cassandra-1.example.internal` | `DNS:cassandra-2.example.internal` | Mismatch |
| `10.20.30.11` | Only `DNS:cassandra-1.example.internal` | IP mismatch |
| `10.20.30.11` | `IP:10.20.30.11` | IP matches |

This table only covers **hostname matching**; TLS can still fail if the CA is untrusted, the certificate is expired, or other validation rules fail.

**Prefer SANs in new certificate designs** rather than relying on Subject Common Name (CN) as a fallback. Keep `verify-hostname: true`; fix DNS, certificate SANs, or advertised addresses instead of disabling hostname checks "just to make it connect."

### 3.1. Cluster and discovery considerations

`spring.cassandra.contact-points` lists initial entry points. After learning topology, the Java driver may open connections to each advertised node/replica address. Therefore:

1. Each node's certificate must cover the DNS names/IPs the driver actually connects to.
2. Addresses such as `broadcast_rpc_address` and address translation settings (if any) must align with the application's network.
3. If using load balancers, proxies, or managed services, determine where TLS terminates and which endpoint name is verified.

It is possible to **initialize a session successfully and hit TLS errors on later queries** when the driver switches to a node with a wrong SAN, different CA, or expired certificate. When diagnosing, inspect node endpoints in driver logs.

## 4. Enabling TLS on the Cassandra server

In self-managed Cassandra, client-to-node TLS is configured under `client_encryption_options` in `cassandra.yaml`. Illustrative example for self-managed Cassandra 5.0, **after** operators have generated the PKCS#12 server keystore and set file read permissions:

```yaml
client_encryption_options:
  enabled: true
  optional: false
  keystore: /etc/cassandra/tls/server.p12
  keystore_password_file: /etc/cassandra/secrets/server-keystore-password
  store_type: PKCS12
  require_client_auth: false
```

Meaning:

- `enabled: true`: enables client-to-node encryption.
- `optional: false`: rejects plaintext connections once clients have migrated to TLS.
- `keystore`: holds the server certificate, chain, and private key.
- `keystore_password_file`: protected file containing the password; check version support, especially on older Cassandra releases.
- `require_client_auth: false`: client certificates are not required yet (one-way TLS).

| `enabled` | `optional` | Mode |
|---|---|---|
| `false` | — | Client-to-node TLS disabled |
| `true` | `true` | Allows both TLS and plaintext during transition |
| `true` | `false` | Accepts TLS connections only |

**Rolling out on a live cluster:** issue certificates and prepare clients first; allow both protocols during a controlled transition window, verify clients use TLS, and only then disable plaintext. Updating `cassandra.yaml`, distributing certificates, restarting/reloading, and rolling back require procedures tailored to your cluster version.

**Node-to-node TLS** uses `server_encryption_options`, independent of `client_encryption_options`. Port 9042 is commonly used for CQL native transport, yet **a port number alone does not indicate whether TLS is enabled**.

### 4.1. Extending to mTLS

When Cassandra requires client certificates—for example `require_client_auth: true` in supported versions:

- The server must trust the CA/certificates issued to clients.
- The Java application needs a client certificate and private key in a client keystore or PEM bundle.
- The Java driver must still trust the server's CA/certificate and validate hostnames.
- Cassandra usernames/passwords, roles, and authorization remain separate mechanisms; how they combine depends on the configured authenticator.

Never place a server private key inside an application to satisfy mTLS. Use a keypair and certificate issued **specifically for the client**.

## 5. Spring Boot 3.5: configuring TLS with SSL bundles

Applications using `spring-boot-starter-data-cassandra` normally receive an auto-configured `CqlSession`. In Spring Boot 3.5, relevant properties include:

- `spring.cassandra.ssl.enabled`: enables SSL/TLS.
- `spring.cassandra.ssl.verify-hostname`: validates endpoint names; keep `true`.
- `spring.cassandra.ssl.bundle`: selects the SSL bundle providing trust material.
- `spring.ssl.bundle.pem.*` / `spring.ssl.bundle.jks.*`: defines certificates or truststores.

Assume the cluster has nodes `cassandra-1.example.internal` and `cassandra-2.example.internal`, actual datacenter `dc1`, and keyspace `sales`. The trusted CA certificate is mounted at `/run/secrets/cassandra-ca.pem` inside **the application container**.

### 5.1. Option A — PEM truststore

```yaml
spring:
  cassandra:
    contact-points: cassandra-1.example.internal,cassandra-2.example.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: sales
    ssl:
      enabled: true
      verify-hostname: true
      bundle: cassandra-ca

  ssl:
    bundle:
      pem:
        cassandra-ca:
          truststore:
            certificate: "file:/run/secrets/cassandra-ca.pem"
```

This PEM truststore contains the **public CA certificate** and requires no client private key for one-way TLS. `file:/...` resolves on the machine/container running the Spring Boot JVM; in Docker or Kubernetes, mount the file to that exact path with readable permissions.

### 5.2. Option B — Java PKCS#12 truststore

If your organization manages truststores with `keytool`, you can use a JKS-type SSL bundle backed by a PKCS#12 container:

```yaml
spring:
  cassandra:
    contact-points: cassandra-1.example.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: sales
    ssl:
      enabled: true
      verify-hostname: true
      bundle: cassandra-store

  ssl:
    bundle:
      jks:
        cassandra-store:
          truststore:
            location: "file:/run/secrets/cassandra-truststore.p12"
            type: PKCS12
            password: "${CASSANDRA_TRUSTSTORE_PASSWORD}"
```

In a real `application.yml`, `${CASSANDRA_TRUSTSTORE_PASSWORD}` is a placeholder: Spring Boot reads it from an environment variable supplied by the runtime or secret manager. **Never commit real passwords to Git or documentation snippets.**

**Pick only one option** (PEM or PKCS#12) for the configured session. The two examples show two ways to represent the same **client trust material** concept.

### 5.3. Version notes

`ssl.bundle` and `ssl.verify-hostname` for Cassandra are documented in Spring Boot 3.5. On older Spring Boot / Spring Data Cassandra releases, verify APIs and property names before applying. If your app defines its own `CqlSession` bean or uses multiple sessions, ensure TLS is configured **on the session actually used by repositories and templates**.

Some cloud Cassandra services impose specific connection requirements such as a secure connect bundle, custom endpoints/ports, or custom certificate policies. Never assume these properties alone suffice for every managed service.

## 6. Creating a PKCS#12 truststore with keytool

Suppose you receive a **public CA certificate** `cassandra-ca.crt` from the operations team. Before importing, verify its source and **SHA-256 fingerprint** over a trusted channel.

Print certificate details:

```bash
keytool -printcert -file cassandra-ca.crt
```

Create a PKCS#12 truststore:

```bash
keytool -importcert \
  -trustcacerts \
  -alias cassandra-ca \
  -file cassandra-ca.crt \
  -keystore cassandra-truststore.p12 \
  -storetype PKCS12
```

When prompted, enter the truststore password interactively. Avoid passing passwords on the command line where they can leak via process listings or shell history.

Verify:

```bash
keytool -list -v \
  -keystore cassandra-truststore.p12 \
  -storetype PKCS12
```

The `cassandra-ca` alias should appear as a trusted certificate entry; no private key is needed in this truststore. Deliver the `.p12` file and password to the Spring Boot runtime via an appropriate secret/volume mechanism.

Never import an unknown server certificate pulled off the network without verifying its fingerprint and provenance; doing so defeats certificate validation.

## 7. Java driver 4.x: configuring the SSL engine directly

When not using Spring Boot auto-configuration or needing deeper customization, Apache Cassandra Java Driver 4.x supports `DefaultSslEngineFactory`. Example driver **HOCON config**:

```hocon
datastax-java-driver {
  advanced.ssl-engine-factory {
    class = DefaultSslEngineFactory
    truststore-path = "/run/secrets/cassandra-truststore.jks"
    truststore-password = ${?CASSANDRA_TRUSTSTORE_PASSWORD}
    hostname-validation = true
  }
}
```

In real HOCON, `${?CASSANDRA_TRUSTSTORE_PASSWORD}` is HOCON's optional environment-variable substitution syntax, **not a literal password string**; ensure the variable exists so the driver can open the truststore. The example references a `.jks` file when the actual file is JKS; if using PKCS#12, ensure the loader/Java runtime and store type configuration match.

The Java driver can also accept an `SSLContext` or `SslEngineFactory` programmatically via `CqlSession.builder()`, such as `withSslContext(sslContext)`. If writing a custom factory, continue enforcing hostname verification properly; never use a trust manager that accepts all certificates.

In Spring Boot, `spring.cassandra.config` can load a driver config file; `spring.cassandra.*` properties may override overlapping driver settings. Pick one primary configuration source and inspect the resulting session so SSL bundles and HOCON do not supply conflicting TLS values.

## 8. mTLS: when the client must also present a certificate

One-way TLS lets the client verify the server. With **mTLS**, the server also requires the client to prove possession of the private key matching its client certificate.

```mermaid
sequenceDiagram
    participant App as Java driver
    participant DB as Cassandra node
    App->>DB: ClientHello
    DB-->>App: Server certificate and chain
    Note over App: Verify CA, validity, SAN, hostname
    DB-->>App: CertificateRequest (if mTLS)
    App->>DB: Client certificate and private key proof
    Note over DB: Verify client certificate with server truststore
    App->>DB: CQL request over TLS
    DB-->>App: CQL response over TLS
```

With a Spring Boot PEM SSL bundle, you can supply both the CA certificate and client keypair:

```yaml
spring:
  ssl:
    bundle:
      pem:
        cassandra-mtls:
          truststore:
            certificate: "file:/run/secrets/cassandra-ca.pem"
          keystore:
            certificate: "file:/run/secrets/client.crt"
            private-key: "file:/run/secrets/client.key"

  cassandra:
    ssl:
      enabled: true
      verify-hostname: true
      bundle: cassandra-mtls
```

This is only the **TLS** portion of the configuration: the application still needs appropriate contact points, datacenter, keyspace, and authentication. The server must trust the CA that issued `client.crt`. The client private key must have restricted file permissions and secure lifecycle management.

## 9. Verifying whether connections actually validate certificates

### 9.1. Checking network and certificate chain with OpenSSL

Before inspecting Spring code, confirm DNS and network reachability to the CQL port. A successful TCP connection **does not prove** TLS works.

With an OpenSSL build supporting these flags:

```bash
openssl s_client \
  -connect cassandra-1.example.internal:9042 \
  -servername cassandra-1.example.internal \
  -CAfile /run/secrets/cassandra-ca.pem \
  -verify_hostname cassandra-1.example.internal \
  -verify_return_error \
  -showcerts
```

| Flag | Effect |
|---|---|
| `-connect` | Target endpoint under test |
| `-servername` | SNI if a proxy/endpoint inspects SNI |
| `-CAfile` | CA certificate used to verify the chain |
| `-verify_hostname` | Matches DNS name on the certificate |
| `-verify_return_error` | Fails and stops verification if certificate checks fail |
| `-showcerts` | Prints the certificate chain presented by the server |

A `Verify return code: 0 (ok)` output indicates the certificate chain and hostname verification passed in that test. Do not rely solely on seeing `CONNECTED`, because the socket can connect even when certificate validation fails.

If provided a public server certificate file, inspect SANs and validity dates with:

```bash
openssl x509 -in cassandra-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

This command inspects the local file, whereas `openssl s_client` checks the certificate **actually** served by the endpoint. In a multi-node cluster, check every address the Java driver may connect to.

### 9.2. Checking with cqlsh

Apache Cassandra `cqlsh` supports `--ssl`; when using a private CA, configure `~/.cassandra/cqlshrc`:

```ini
[connection]
hostname = cassandra-1.example.internal
port = 9042

[ssl]
certfile = /run/secrets/cassandra-ca.pem
validate = true
```

Then run:

```bash
cqlsh cassandra-1.example.internal 9042 --ssl
```

`certfile` under `[ssl]` is CA/trust material for verifying the server, **not a client private key**. For mTLS, parameters like `usercert` and `userkey` serve their own roles. Check `cqlsh --help` and `conf/cqlshrc.sample` for your installed version if syntax varies.

Once inside `cqlsh`, test a small read query:

```sql
SELECT release_version, data_center FROM system.local;
```

`cqlsh` working over TLS **does not prove** the Java application loaded the same truststore: the two clients may use different certificate paths, default CAs, and configuration rules.

### 9.3. Checking from Spring Data's CqlSession

Once Spring Boot provides `CqlSession`, you can write a smoke check reading one metadata row:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Component;

@Component
public class CassandraTlsProbe {
    private final CqlSession session;

    public CassandraTlsProbe(CqlSession session) {
        this.session = session;
    }

    public String readReleaseVersion() {
        Row row = session.execute(
            "SELECT release_version FROM system.local"
        ).one();

        if (row == null) {
            throw new IllegalStateException("Unable to read system.local");
        }
        return row.getString("release_version");
    }
}
```

This is an illustrative method to invoke only at an appropriate time, such as a smoke test or controlled readiness check. It proves the session can execute CQL at that moment. To confirm hostname verification is enabled, still inspect the session's actual SSL settings and the certificates used when connecting.

Repositories, `CassandraTemplate`, and `CqlSession` normally share the same connection infrastructure under auto-configuration. **The TLS handshake completes before CQL statements or entity mapping are processed**; TLS errors cannot be fixed by changing `@PrimaryKey` or repository queries.

## 10. Diagnosing common TLS errors

Driver exceptions may wrap the underlying cause. Look for `SSLHandshakeException`, `CertificateException`, and nested `Caused by` lines before drawing conclusions.

| Symptom | Common cause | Where to check |
|---|---|---|
| `PKIX path building failed` | CA missing from truststore, or missing intermediate cert | Verify CA, full chain, and the bundle actually loaded |
| `No subject alternative DNS name matching` | Endpoint DNS missing from SAN | Fix DNS/endpoint or reissue certificate with proper SAN |
| `No subject alternative names matching IP` | Connecting by IP when cert has only DNS SAN | Connect via valid DNS or reissue certificate with IP SAN |
| `CertificateExpiredException` / `NotYetValidException` | Expired certificate, not yet valid, or clock skew | Check `Not Before/After` dates and synchronize clocks |
| `Received fatal alert: bad_certificate` | Wrong/rejected client cert or missing server trust | Check client keystore, chain, and mTLS requirements |
| `handshake_failure` | Incompatible protocol/cipher or missing mTLS cert | Check JVM version, cipher policy, and logs on both sides |
| `Unrecognized SSL message, plaintext connection?` | Client speaks TLS to a plaintext server/port | Verify `client_encryption_options` and target port |
| `Connection reset` / `Unable to connect` | Firewall, proxy, node not ready, or TLS mismatch | Inspect TCP, OpenSSL, node logs, and client logs |
| Contact point connects, subsequent queries fail | Discovered node has wrong SAN/CA/address | Check certificates and advertised addresses of every node |
| `AuthenticationException` / `Unauthorized` after handshake | Wrong credentials or missing CQL permissions | Investigate Cassandra auth and roles; do not mistake for TLS |

Diagnostic workflow:

1. **Identify the actual endpoint:** DNS/IP, port, node, network, and any proxy or load balancer in between.
2. **Test TCP**, then test the **TLS handshake independently** with OpenSSL using the matching CA and hostname.
3. **Inspect the certificate chain, SANs, and validity dates** on every node the driver can select.
4. **Inspect Java runtime configuration:** right bundle, truststore, format, password, mount path, and read permissions.
5. **Read the root stack trace**, separating TLS failures from authentication or query errors.
6. **Re-test session and queries** after fixing, rather than relying only on initial startup.

Never resolve `PKIX` or SAN mismatch errors by using `TrustAll`, disabling `validate`, or turning off `verify-hostname` in production. Those workarounds skip endpoint verification and weaken TLS protection.

### 10.1. When errors appear only in production

Common situations:

- The CA file exists on a developer laptop but **was not mounted** into the application container.
- The cluster rotated its CA while the application still uses an old truststore.
- Internal DNS or ingress hostnames changed without updating certificate SANs.
- A newly added cluster node carries a different certificate or advertises an IP absent from SANs.
- JVM versions and TLS/cipher policies differ between local machines and production.

When errors occur intermittently, group logs by **node endpoint** and certificate rotation timestamps to isolate the affected part of the cluster.

## 11. Certificate lifecycle and rotation

Certificates expire. A controlled rotation workflow includes:

1. Track expiration dates for server certificates, CAs, and client certificates (if using mTLS).
2. When rotating a CA, distribute a truststore containing **both the old and new CAs** during the transition window, if policy permits.
3. Issue new server certificates with **accurate SANs** for every endpoint the driver will connect to.
4. Confirm **new** client connections pass chain and hostname validation.
5. Once all servers and clients have transitioned, remove the old CA on an explicit schedule.

Some Cassandra versions support **hot reloading** SSL key/trust material and `nodetool reloadssl`. Whether **Java applications** reload dynamically depends on the driver, Spring Boot, SSL bundles, and how the session was built. Never assume modifying files on disk re-verifies all open Java connections immediately; planned session recreation or application restarts may be required.

Keep private keys and truststore/keystore passwords secret. In logs, record only diagnostic fields such as endpoint, handshake error type, and verified certificate fingerprints—never print secrets or raw key material.

## 12. Exercises and self-check

### Exercise 1 — Choosing the right certificate store

You have three files: `server.p12` containing the server private key and chain; `ca.pem` containing the public CA; `client.p12` containing the client keypair. Which file does the application need for one-way TLS? When is `client.p12` needed?

**Answer:** One-way TLS: the application needs to trust `ca.pem` (via a PEM bundle or truststore). `server.p12` belongs on the Cassandra node. `client.p12` is only needed when the server requires a client certificate for mTLS.

### Exercise 2 — Fixing a SAN mismatch

The driver connects to `10.30.2.8:9042`, while the cert only contains `DNS:cassandra-2.example.internal`. The root CA is imported, yet an IP SAN mismatch error occurs.

**Answer:** Switch the endpoint to a valid DNS name if networking and discovery support it, or issue a certificate containing `IP:10.30.2.8` in its SAN. Do not disable hostname verification.

### Exercise 3 — Spring Boot configuration

Create an `application.yml` with `spring.cassandra.ssl.enabled: true`, `verify-hostname: true`, and a PEM bundle pointing to `file:/run/secrets/cassandra-ca.pem`. Use OpenSSL to verify the hostname and run a `system.local` query through `CqlSession`.

**Question:** Why is a successful query alone insufficient to confirm hostname verification is enabled? Because a connection can still succeed under settings that skip hostname verification; you must verify the properties and actual SSL context/session.

### Exercise 4 — Intermittent errors on a three-node cluster

The contact point connects cleanly, yet subsequent requests throw `SSLHandshakeException`.

**Solution approach:** Inspect the endpoints chosen by the driver after discovery, each node's certificate SAN/CA, validity dates, and the truststore actually loaded by the application.

### Exercise 5 — CA rotation plan

Outline the sequence for migrating from an old CA to a new CA on a live cluster. Explain why an overlap period trusting both CAs is needed during transition and when Java connections must be recreated.

### Knowledge recap

- A **truststore** defines which CAs/certificates a client trusts; a **keystore** holds a certificate and private key so its owner can prove identity.
- **Hostname verification** must check SANs against actual DNS/IP endpoints, including discovered Cassandra nodes.
- **Spring Boot 3.5** can configure Cassandra TLS using `spring.cassandra.ssl.*` and PEM/JKS **SSL bundles**.
- **mTLS** additionally requires a client certificate/key and server configuration trusting client certificates.
- Verify in order: **network → TLS → authentication → CQL**; when rotating certificates, verify both server and application sides.

## References

- [Apache Cassandra — Security](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/security.html): client-to-node TLS, mTLS, and certificate reloading.
- [Apache Cassandra — cassandra.yaml Configuration](https://cassandra.apache.org/doc/stable/cassandra/managing/configuration/cass_yaml_file.html): `client_encryption_options` and node SSL settings.
- [Apache Cassandra Java Driver 4.19 — SSL](https://apache.github.io/cassandra-java-driver/4.19.0/core/ssl/): `DefaultSslEngineFactory`, truststores, keystores, and hostname validation.
- [Spring Boot 3.5 — Cassandra](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html#data.nosql.cassandra): `spring.cassandra.ssl.*`, `CqlSession`, and SSL bundles.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): PEM and JKS/PKCS#12 trust material.
- [Apache Cassandra — cqlsh](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/cqlsh.html): `--ssl` and `cqlshrc`.
- [Apache Cassandra — cqlshrc.sample](https://github.com/apache/cassandra/blob/trunk/conf/cqlshrc.sample): `[ssl]`, `certfile`, `validate`, `usercert`, and `userkey`.
- [Oracle JDK — keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html): creating and inspecting trusted certificate entries.
