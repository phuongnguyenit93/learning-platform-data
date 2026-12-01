# TLS Between Applications/Nodes and Server Identity Verification

## 1. Context: The Connection Is Encrypted, but Is It Really the Right Database?

A Java system connects to a NoSQL cluster to store customer data. In the configuration, the development team enabled `tls=true`; operational reports show that traffic is encrypted in transit. However, when deploying to a new environment, the client throws:

~~~text
javax.net.ssl.SSLHandshakeException:
No subject alternative DNS name matching db-prod.internal found
~~~

Someone suggests disabling **hostname verification** so the application runs immediately. If you do that, the connection may remain encrypted, yet the application **no longer fully verifies whether the server is actually the service it intends to reach**.

Key points to understand:

- **Encryption** protects payload contents in transit from observers lacking the key.
- **Certificate validation** verifies that the server certificate was issued by a trusted authority under policy, is within its validity period, and satisfies constraints.
- **Server identity verification (hostname/IP identity verification)** matches the intended endpoint name or address against the identities listed in the certificate.
- **Application or user authentication** determines who is allowed to execute queries; that is a separate layer.
- **Inter-node encryption** must be configured explicitly for internal connections that actually exist; it is not inherited automatically from app-to-database settings.

This lesson belongs to the **Database NoSQL** module, **Data Security** chapter, on **TLS Between Applications/Nodes and Server Identity Verification**.

The goal is not merely to make handshake errors disappear, but to **build connections to the exact right endpoints, with valid certificates, protecting every hop, and operating safely as certificates and CAs rotate**.

### What Will You Be Able to Do After This Lesson?

1. Explain what TLS protects and what it does not protect in NoSQL systems.
2. Distinguish TCP, TLS, PKIX trust chains, SAN hostname verification, mTLS, and database authorization.
3. Understand the difference between application–node TLS and node–node TLS.
4. Select proper truststores/keystores and design CA trust per environment.
5. Configure proper endpoint identification when using Java JSSE or NoSQL drivers.
6. Analyze DNS, SNI, IPs, SRV discovery, load balancers, and service meshes.
7. Avoid dangerous "quick fixes": trust-all, `insecureSkipVerify`, skipping hostname checks, or plaintext HTTP.
8. Plan automated certificate and CA renewal/rotation without dropping all connections simultaneously.
9. Diagnose handshake errors with appropriate logs and tools without leaking secrets.
10. Write tests verifying clients reject wrong-identity servers while continuing to work when certificates rotate cleanly.

---

## 2. Threat Model: Which Attacks Does TLS Prevent?

A NoSQL client transmits:

~~~text
username/password or token
query and parameters
document payload
database response
session metadata
```

over the network. An attacker or untrusted intermediary could attempt to:

- Eavesdrop on contents if traffic is plaintext.
- Read credentials or personal data.
- Inject/modify payloads or impersonate an endpoint.
- Redirect clients to another server via compromised DNS, routing, or proxies.
- Exploit configurations that accept arbitrary certificates.
- Force a downgrade if the system falls back to insecure plaintext.

Properly configured TLS provides **confidentiality and tamper detection in transit**, and enables verifying peer identity against policy. TLS does not automatically stop every class of attack:

- A compromised client or database server still sees plaintext after decryption.
- TLS does not encrypt data at rest on disk, in logs, or in backups.
- TLS does not replace database privileges (`SELECT`, `INSERT`, roles/ACLs).
- TLS does not give queries stronger consistency or durability.
- TLS does not fix injection, exposed APIs, or data exfiltration by an authorized account.
- TLS does not guarantee a database node is healthy or returning correct business data.
- TLS does not ensure every hop is encrypted if TLS is terminated midway.

### 2.1. Four Requirements to Evaluate Independently

| Requirement | Verification Question | Typical Mechanism |
|---|---|---|
| **Confidentiality** | Can a party in the middle read the payload? | TLS encryption |
| **Integrity** | Can the payload be altered in transit? | TLS record protection |
| **Server identity** | Is this truly `db-prod.example.internal`? | Trust chain + hostname/SAN verification |
| **Client identity/authorization** | May this client read another tenant's table? | mTLS or authentication + DB ACL |

A service using TLS that allows any user to read any document still fails data security requirements.

---

## 3. Diagram of Connections to Protect

~~~mermaid
flowchart LR
    A["Java service A"] -->|"TLS + server verification"| LB["DB gateway / load balancer"]
    LB -->|"Separate TLS if terminated"| N1["NoSQL node 1"]
    N1 <-->|"Inter-node TLS"| N2["NoSQL node 2"]
    N2 <-->|"Inter-node TLS"| N3["NoSQL node 3"]
    A -.->|"Discovery / redirects"| N2
    B["Java service B"] -->|"TLS + optional mTLS"| LB
~~~

### 3.1. Client-to-Node

Java applications or batch jobs connect to NoSQL endpoints. Clients generally must verify the **server certificate and endpoint identity**; the server may require a client certificate or a separate application auth mechanism.

### 3.2. Node-to-Node

NoSQL nodes transmit replication, gossip, consensus, streaming, backups, or cluster metadata. These hops may use ports, protocols, and TLS configurations **entirely different from client ports**.

### 3.3. Proxies / Load Balancers

If TLS terminates at a gateway, the application authenticates the **gateway endpoint**. The gateway → database segment must be assessed and secured separately per the threat model. A padlock icon on the public Internet does not guarantee internal network hops are encrypted.

### 3.4. CDC, Monitoring, Admin, and Backups Are Clients Too

Not just HTTP APIs: CDC connectors, data migrations, admin CLIs, monitoring exporters, Spark jobs, and backup agents also connect to NoSQL. These clients need their own trust, identity, and rotation policies.

---

## 4. How Does the TLS Handshake Work?

A simplified flow:

~~~mermaid
sequenceDiagram
    participant C as Java NoSQL client
    participant S as NoSQL server
    C->>S: ClientHello (versions, suites, optional SNI)
    S-->>C: ServerHello + certificate + handshake data
    Note over C: Verify chain, validity, usages, SAN endpoint
    Note over C,S: Establish authenticated encryption keys
    C->>S: Handshake Finished (verified)
    S-->>C: Handshake Finished (verified)
    C->>S: Encrypted authentication/query
    S-->>C: Encrypted response
~~~

This diagram omits details, notably differences between TLS 1.2 and TLS 1.3.

### 4.1. `ClientHello`

The client advertises supported TLS versions, cipher suites, and parameters; for DNS endpoints, it may send **SNI (Server Name Indication)** so the server/proxy picks the right certificate.

### 4.2. Server Certificate

The server sends its leaf certificate and typically any intermediate certificates needed for the client to build a trust chain.

### 4.3. Client Verifies Before Sending Application Secrets

The application must confirm the trust chain and endpoint identity before transmitting database credentials or queries. When the handshake or identity verification fails, **never fall back to plaintext**.

### 4.4. Key Agreement and Session Protection

Modern TLS sessions negotiate algorithms per configured suites and protocol version. TLS 1.3 uses ephemeral key exchange for standard handshakes; TLS 1.2 has many cipher suites, so select secure configurations carefully.

### 4.5. TLS Is Not the Document Protocol

After the handshake, the NoSQL protocol (MongoDB wire protocol, Cassandra native protocol, Redis RESP, HTTP API, etc.) runs **inside** TLS. Enabling TLS does not alter document structure or query logic semantics.

---

## 5. Server Verification Has Two Parts: Trusting the CA and Matching Identity

A typical safe verification check:

~~~text
Leaf certificate for db-prod.example.internal
         |
         v
Intermediate CA certificate
         |
         v
Root CA trusted by client
         |
         +--> Signature chain valid?
         +--> Validity dates acceptable?
         +--> Certificate usages/constraints acceptable?
         +--> Revocation policy satisfied as configured?
         +--> Requested DNS/IP matches SAN?
                    |
                    v
             Connection accepted
~~~

### 5.1. Chain Validation

The client validates the signature chain up to an allowed trust anchor and related PKIX constraints. **Knowing a certificate was "signed by some CA" is insufficient** if that CA is not in an approved trust policy.

### 5.2. Validity

Check `notBefore` and `notAfter` against a trusted clock. System clock skew can make certificates appear not yet valid or prematurely expired.

### 5.3. Extended Key Usage and Key Usage

TLS server/client certificates require appropriate key usage, extended key usage (such as `serverAuth`, `clientAuth`), and CA constraints. A certificate signed for another purpose cannot be assumed valid as a TLS server cert.

### 5.4. Hostname/SAN Verification

A client connecting to `db-prod.example.internal` must match the **expected name the client intends to reach** against the identities in the certificate, primarily in the **Subject Alternative Name (SAN)** field.

### 5.5. Never Turn a Truststore Into a "Trust Everything" List

Installing every unvetted CA into the truststore widens the trust surface. Use a curated CA set suited to the environment and endpoints, managing lifecycle and write access to the truststore.

---

## 6. What Is SAN and Why Is Common Name Insufficient?

An example certificate:

~~~text
Subject:
  CN = db-prod.example.internal

Subject Alternative Name:
  DNS:db-prod.example.internal
  DNS:db-read.example.internal
  IP Address:10.20.30.40
~~~

In modern TLS, **SAN is the authoritative place to declare endpoint identities**. Never design relying solely on `CN`, as CN fallback behavior may be unsupported or restricted by modern clients and libraries.

### 6.1. DNS Names

Connecting via `db-prod.example.internal` requires a matching DNS identity in the certificate.

### 6.2. IP Addresses

If a client connects directly to `10.20.30.40`, identity matching typically requires a matching **IP SAN**; having a DNS SAN without an IP SAN does not automatically cover IP-based connections.

### 6.3. CNAME Aliases

If `db.customer.internal` is a CNAME pointing to `db-01.internal`, the client should verify against the **endpoint name it intended to connect to**, rather than arbitrarily resolving reverse DNS or node IPs and skipping checks. Driver discovery behavior varies and must be tested.

### 6.4. Wildcards

Where supported by libraries, `*.db.example.internal` generally matches a single label such as `n1.db.example.internal`, not the apex `db.example.internal` or multi-level names like `x.y.db.example.internal`.

Never use wildcards as a shortcut to authorize every host. Overly broad wildcard certificates increase impact if the private key leaks.

### 6.5. IDNs and Name Normalization

Internationalized domain names and case/normalization rules have specific library handling. Never write custom `endsWith(domain)` hostname checks; use the driver's or JDK's standard TLS identity verification.

### 6.6. Certificate Identity Is Not a Database Role

A certificate matching `db-prod.example.internal` proves the TLS peer's identity under trust policy; it **does not prove** the Java account has permission to `DROP TABLE` or access another tenant.

---

## 7. An Example of Wrong-Identity Connection

Suppose a Java app connects:

~~~text
Requested host: db-prod.example.internal
DNS resolves:   10.20.30.40

Server presents:
  SAN DNS: db-staging.example.internal
  Issued by trusted Corporate CA
~~~

The chain may be valid, yet **the hostname does not match**. The connection must be rejected when the expected server identity is `db-prod.example.internal`.

### 7.1. What Happens If Hostname Verification Is Disabled?

The application may accept a staging server or another endpoint that also holds a certificate from a trusted CA. Consequences include:

- Sending production customer data to another environment.
- Leaking database credentials or tokens.
- Writing to the wrong collection or cluster.
- Allowing a CA-valid endpoint that is not the intended service to intercept traffic.

### 7.2. Proper Fixes

Pick an appropriate fix through your certificate issuance process:

1. Connect using the exact DNS endpoint covered by the certificate.
2. Reissue the server certificate with the expected DNS endpoint in SAN.
3. Fix routing, SNI, or proxy settings so the server presents the right certificate.
4. If IP connections are required, add IP SANs and manage IP changes.
5. Check whether the driver uses discovery/topology addresses differing from the initial seed.

### 7.3. Never Fix by Using "Trust All"

Trusting all certificates or disabling hostname checks strips away part of TLS's core protection. A certificate configuration error is **never a reason** to turn off verification.

---

## 8. DNS, SNI, and Multiple Database Nodes

### 8.1. DNS Resolves Addresses; It Does Not Prove Identity

DNS translates names to addresses based on returned records/config. TLS identity verification is what lets the client confirm the server certificate matches the expected name.

### 8.2. SNI Solves Multiple Certificates on One Endpoint

A proxy serving both `db-prod.internal` and `db-stage.internal` can select certificates using SNI. If a client connects by IP or a driver omits SNI, the proxy may serve a default certificate and fail the handshake or hostname check.

### 8.3. Seed Hosts vs. Discovery Hosts Differ

A Cassandra, MongoDB, or Redis Cluster client starts with a seed DNS name, then receives actual node addresses:

~~~text
seed.db.internal -> node-1
Topology response -> 10.11.0.21, 10.11.0.22, 10.11.0.23
~~~

If certificates list only `seed.db.internal` while the client opens direct connections to node IPs, subsequent connections can fail identity verification.

### 8.4. Design Approach

- Issue certificates carrying identities for **every endpoint clients connect to**, matching topology.
- Prefer stable DNS names for nodes when sensible.
- Configure advertised/discovery addresses appropriately per environment.
- Add IP SANs if connecting by IP is part of the design.
- Never disable hostname validation to "make cluster mode work."

### 8.5. SRV Discovery

Drivers supporting DNS SRV may discover target hosts differing from the original domain name. TLS must verify per the driver's contract and discovered hosts; never assume one wildcard certificate automatically covers every SRV target.

---

## 9. TLS Versions and Cipher Suites

### 9.1. Prefer Modern TLS

Where components support it, select TLS 1.3 and/or securely configured TLS 1.2 per organizational policy. Avoid deprecated protocols such as SSLv2/SSLv3 and TLS 1.0/1.1 without an approved valid exception.

### 9.2. Check More Than Just Version Numbers

TLS 1.2 supports many cipher suites, not all meeting current security standards. Review:

- Key exchange with appropriate forward secrecy.
- Authenticated encryption.
- Certificate key sizes and algorithms.
- JDK cryptographic providers.
- Managed service policies.
- FIPS/compliance mandates where required.

### 9.3. TLS 1.3 Does Not Fix Every Error

You must still verify certificate chains, hostnames, client identities, and database authorization. TLS 1.3 with trust-all remains broken peer authentication.

### 9.4. Negotiation Failures

If the server requires TLS 1.3 while the client/JDK supports only TLS 1.2, handshakes will fail. Upgrade drivers, JDKs, or server policies systematically—**never revert to plaintext**.

### 9.5. TLS 0-RTT

Some TLS deployments support early data / 0-RTT, which carries **replay considerations**. Never enable or use 0-RTT for sensitive mutations or transactions unless the protocol, driver, and threat model explicitly enforce anti-replay guarantees.

---

## 10. mTLS: Authenticating Both Sides

In standard one-way TLS:

~~~text
Java client --> validates server certificate
Server      --> may authenticate application via password/token
~~~

With **mutual TLS (mTLS)**:

~~~text
Java client --> validates server certificate/identity
Server      --> validates client certificate/identity
```

### 10.1. What Does mTLS Provide?

- The server authenticates the client peer at the TLS layer per CA/trust/identity policy.
- The client still verifies the server.
- Client certificate identities can map to roles/service accounts per backend policy.
- Reduces reliance on shared passwords in suitable architectures.

### 10.2. mTLS Does Not Automatically Grant Query Permissions

A trusted client certificate does not allow a client to read every keyspace, collection, or tenant. NoSQL still requires authentication mapping and authorization policies.

### 10.3. Server and Client Certificates Have Different Purposes

Separate CAs/policies, `serverAuth`/`clientAuth` EKUs, and identity issuance rules can be used. Never share one certificate/private key across all apps to "save setup," as leaks then prevent attribution and selective revocation.

### 10.4. Node-to-Node mTLS

Each node acts as both TLS client and TLS server during replication/gossip; depending on the engine, nodes need certificates with fitting usages and peer trust rules.

### 10.5. Revocation and Lifecycle

With mTLS, a compromised client key must be revocable, supported by a certificate rotation/revocation strategy. Never assume every Java driver enables full CRL/OCSP checking by default; verify actual trust-engine and policy behavior.

---

## 11. Truststores, Keystores, and Private Keys in Java

| Component | Typical Contents | Purpose |
|---|---|---|
| **Truststore** | Trusted CA certificates / trust anchors | Verify peers |
| **Keystore / identity store** | Client/server private key + certificate chain | Prove own identity |
| **Server certificate** | Public identity and SANs | Let clients verify the server |
| **Private key** | Peer cryptographic secret | Sign / prove key possession during handshake |
| **Certificate chain** | Leaf + intermediate issuers | Build trust path |
| **Root / intermediate CA** | Authority certificates | Issue and validate leaf certs |

### 11.1. Public Certificates Are Not Secrets

Public certificates can be inspected and distributed; **private keys must be protected**. Note that certificate metadata can still reveal internal hostnames worth considering before public exposure.

### 11.2. Truststores Do Not Hold Plaintext DB Passwords

Manage database credentials separately via secrets providers or auth systems. A truststore password protects the keystore/truststore container format, not database access.

### 11.3. PKCS#12 and JKS

Java supports keystore formats such as `PKCS12` and `JKS` depending on provider/JDK. PKCS#12 is widely convenient for certificate/key imports; follow system policies and driver compatibility.

### 11.4. JVM Default Trust Anchors

A Java driver may use the default JSSE truststore/trust manager **or** maintain its own TLS context. Never assume every driver reads one file simply because a JVM system property was set.

### 11.5. Scope of Trust

Avoid adding a broad corporate root CA to **every application's** truststore if only one NoSQL service needs it. Prefer per-driver TLS contexts while ensuring chains and hostnames are still verified.

---

## 12. Java JSSE: Enabling Hostname Verification Properly

The snippet below uses `SSLSocket` to illustrate **a TLS connection to the right DNS endpoint**. It is not a full NoSQL driver and sends no database protocol traffic.

~~~java
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public final class VerifiedTlsSocket {

    public static void main(String[] args) throws Exception {
        String host = "db-prod.example.internal";
        int port = 12345; // Hypothetical TLS service port.

        SSLSocketFactory factory =
            (SSLSocketFactory)
                SSLSocketFactory.getDefault();

        try (SSLSocket socket =
                (SSLSocket) factory.createSocket(host, port)) {

            SSLParameters parameters =
                socket.getSSLParameters();

            // Use JSSE's endpoint identity checking mechanism.
            // Algorithm "HTTPS" performs standard DNS hostname
            // matching on TLS sockets even when the inner
            // application protocol is not HTTP.
            parameters.setEndpointIdentificationAlgorithm(
                "HTTPS"
            );

            socket.setSSLParameters(parameters);

            // If the chain or hostname is invalid,
            // the handshake must fail.
            socket.startHandshake();

            System.out.println(
                "TLS handshake and endpoint check passed"
            );
        }
    }
}
~~~

### 12.1. What Is Verified?

With suitable default trust managers, the handshake verifies the trust chain and endpoint identification when `"HTTPS"` is set before `startHandshake()`.

### 12.2. What Is Not Verified?

This example runs no MongoDB/Cassandra/Redis protocol, authenticates no database user, configures no mTLS, and enforces no application authorization.

### 12.3. `SSLContext` and Trust Managers

`SSLSocketFactory.getDefault()` uses the process's JSSE defaults. Real applications may need a dedicated `SSLContext` with an internal truststore; that never removes the requirement for hostname matching.

### 12.4. Never Hand-Roll CN/SAN String Matching

Never parse Subject strings and run `subject.contains(host)` or `dns.endsWith(...)`. Wildcards, IDNs, IP SANs, and RFC matching rules are subtle; use built-in endpoint identification or vetted driver verify-peer implementations.

### 12.5. Never Connect by IP and Arbitrarily Rewrite Identity Expectations

If the server holds a DNS SAN, connect via DNS. If IP connections are mandatory, the certificate needs matching IP SANs and the driver must support IP identity verification.

---

## 13. Java HttpClient: HTTPS to Managed NoSQL Endpoints

Some NoSQL/managed APIs use HTTPS. Java 11+ `HttpClient` supports TLS via HTTPS URLs.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpsHealthCheck {

    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create(
            "https://api-db.example.internal/health"
        );

        try (HttpClient client =
                HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build()) {

            HttpRequest request =
                HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> response =
                client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
                );

            System.out.println(response.statusCode());
        }
    }
}
~~~

**Version note:** `HttpClient` lifecycle/`close()` differs across JDK versions. This example uses `try-with-resources` where `HttpClient` implements `AutoCloseable` (newer JDKs). On Java 11/17, manage client lifecycle per your JDK's API rather than copying `try-with-resources` blindly if `HttpClient` is not `AutoCloseable`.

### 13.1. HTTPS Hostname Verification

Standard HTTPS paths in `HttpClient` normally verify certificates and hostnames under valid TLS configurations. Never use unsafe system properties to disable hostname checks in production.

### 13.2. Managed Service SDKs

When calling DynamoDB over HTTPS via the AWS SDK, let the SDK manage endpoints, TLS, and authentication/signing properly. An ad-hoc HTTPS health check **does not replace** AWS Signature Version 4, authorization, or endpoint policies.

### 13.3. Watch Redirects

If an HTTP client follows redirects to another host automatically, enforce domain/redirect policies and never forward sensitive credentials to unapproved destinations.

---

## 14. Building an `SSLContext` with a Dedicated Truststore

An internal application may need to trust a database cluster's private CA without modifying the global JVM truststore.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class DbTlsContext {

    public static SSLContext fromTruststore(
            Path truststorePath,
            char[] truststorePassword) throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream in =
                Files.newInputStream(truststorePath)) {
            truststore.load(in, truststorePassword);
        }

        TrustManagerFactory trustManagerFactory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );

        trustManagerFactory.init(truststore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null,
            trustManagerFactory.getTrustManagers(),
            null
        );

        return context;
    }
}
~~~

### 14.1. The Most Important Catch

This `SSLContext` supplies the truststore's trust policy. **It does not automatically guarantee** a NoSQL driver performs hostname verification unless the driver enables endpoint checking. Verify **both**.

### 14.2. Using a Custom Truststore

A custom truststore can **replace** the JDK's default root CAs, breaking other HTTPS calls if applied as the global SSL context. Isolate TLS contexts per client or construct combined trust sets intentionally.

### 14.3. Secret Loading

Never hardcode truststore passwords in Git, command-line history, or application logs. Deliver them via secrets managers or mounted volumes per policy with restricted read permissions.

### 14.4. Truststore Rotation

When changing CAs, deploy a truststore containing both old and new CAs during a controlled transition, then issue leaf certs from the new CA, and finally retire the old CA.

### 14.5. Avoid "Accept-All Trust Managers"

A custom `X509TrustManager` with an empty `checkServerTrusted(...)` breaks chain validation. Never use one in production, staging with real traffic, or test utilities that might be copied into services.

---

## 15. Java mTLS: Client Identity and Server Trust Together

Conceptual example using a PKCS#12 keystore containing the client key/cert chain and a truststore containing the server CA.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTlsContext {

    public static SSLContext create(
            Path clientKeyStoreFile,
            char[] clientKeyPassword,
            Path serverTrustStoreFile,
            char[] trustStorePassword) throws Exception {

        KeyStore identity = KeyStore.getInstance("PKCS12");

        try (InputStream in =
                Files.newInputStream(clientKeyStoreFile)) {
            identity.load(in, clientKeyPassword);
        }

        KeyManagerFactory kmf =
            KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
            );
        kmf.init(identity, clientKeyPassword);

        KeyStore trust = KeyStore.getInstance("PKCS12");

        try (InputStream in =
                Files.newInputStream(serverTrustStoreFile)) {
            trust.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            kmf.getKeyManagers(),
            tmf.getTrustManagers(),
            new SecureRandom()
        );

        return context;
    }
}
~~~

### 15.1. The Server Must Still Require Client Certificates

Giving the client an identity store does not ensure the server enforces mTLS. Server-side configuration must require and validate client certificates per policy.

### 15.2. Hostname Verification Must Stay Enabled

`SSLContext` holds `KeyManagers` and `TrustManagers`, yet the client driver must still verify the server's hostname; a client cert never replaces server verification.

### 15.3. Never Share One Certificate Across Every Service

Each workload/service identity needs its own lifecycle and permission boundaries. Sharing one private key across all apps prevents identifying callers and selectively revoking compromised apps.

### 15.4. Private Key Management

- Restrict filesystem permissions.
- Use short-lived identities or secrets managers where supported.
- Never log private keys or keystore bytes.
- Reissue keys upon suspected compromise, rather than merely changing the keystore password.
- Avoid baking private keys into container image layers.

---

## 16. JVM JSSE Configuration: Scope and Risks

An application can be configured with a truststore via system properties:

~~~text
-Djavax.net.ssl.trustStore=/etc/app/tls/db-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

In production, design password delivery, file permissions, and service startup carefully. Avoid placing secrets directly in startup CLI flags where process listings or diagnostics can expose them.

### 16.1. System Properties Affect the Whole Process

If one app talks to NoSQL, an OAuth HTTPS endpoint, and a payment SDK, overriding the default truststore can break other connections relying on the default JSSE context.

### 16.2. Drivers Might Not Use Default JSSE

Some drivers/transports use custom SSL engines or Netty pipelines. They may require driver-specific TLS configuration and ignore some `javax.net.ssl.*` properties.

### 16.3. Avoid "Truststore = Leaf Cert" Without Rotation Planning

Trusting a server's leaf certificate directly works briefly until the cert rotates and clients lose trust. Pinning leaf keys/identities requires dedicated rotation tooling; trusting an appropriate CA is usually more flexible.

### 16.4. Passwords Differ from Encryption

A truststore password does not turn public CA certificates into high secrets; however, a keystore holding a private key must be strictly guarded. Never conflate the two file types.

---

## 17. MongoDB Java Driver: TLS and Server Identity

The MongoDB Java synchronous client enables TLS via connection string and SSL settings.

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

public final class MongoTlsClient {

    public static MongoClient connect() {
        ConnectionString connectionString =
            new ConnectionString(
                "mongodb://db-prod.example.internal:27017/"
                    + "?tls=true"
            );

        MongoClientSettings settings =
            MongoClientSettings.builder()
                .applyConnectionString(connectionString)
                .applyToSslSettings(ssl -> {
                    ssl.enabled(true);
                    ssl.invalidHostNameAllowed(false);
                })
                .build();

        return MongoClients.create(settings);
    }
}
~~~

### 17.1. Why Is `invalidHostNameAllowed(false)` Worth Noting?

It makes explicit the intent to **forbid hostname mismatches**. Modern driver defaults usually enforce verification, yet always verify the active driver version and options.

### 17.2. CA Trust

Use the default truststore or a custom `SSLContext` per driver API. Trust must match the server certificate chain; if using a private CA, add that CA to the truststore—**never disable certificate validation**.

### 17.3. `mongodb+srv`

SRV discovery follows specific host-selection and TLS rules per driver; verify the actual endpoints the client reaches alongside every node's SANs. Never assume one seed name guarantees every discovered host carries a matching certificate.

### 17.4. X.509 Authentication

MongoDB supports X.509 client certificates for authentication in suitable configurations. That addresses **client identity**, separate from server identity and read/write authorization.

### 17.5. Replica Sets and Sharding

Verify TLS across **every `mongos`/`mongod` endpoint** the client may select after topology discovery, not just the initial seed host. Differing node certificates can cause failures only during failover.

### 17.6. Never Use `tlsAllowInvalidCertificates` or Allow Invalid Hostnames in Production

If an app reports host mismatches, fix DNS, topology, cert SANs, or trust chains. Allowing invalid certificates or hostnames weakens the security boundary.

---

## 18. Cassandra Java Driver: Client TLS vs. Inter-Node TLS

In Cassandra, distinguish:

- **Client-to-node encryption:** native protocol from Java driver to Cassandra.
- **Server-to-server encryption:** communication between Cassandra nodes for cluster operations, configured per engine/version.

### 18.1. Java Driver 4.x Structural Example

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import javax.net.ssl.SSLContext;

public final class CassandraTls {

    public static CqlSession create(
            SSLContext trustedContext) {

        return CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress(
                    "cassandra-1.example.internal",
                    9042
                )
            )
            .withLocalDatacenter("dc1")
            .withSslContext(trustedContext)
            .build();
    }
}
~~~

### 18.2. Important Limitation of the Code

Passing an `SSLContext` provides trust managers/ciphers, yet **does not automatically prove hostname validation is enabled across all driver versions and configs**. Configure and verify `SslEngineFactory`, hostname verification, and discovered node addresses for your driver version.

### 18.3. Contact Points vs. Advertised Addresses

The Java driver connects to an initial contact point, then discovers additional nodes. Certificates must match the identities of the endpoints the driver actually connects to. If the driver connects by IP while certs carry only DNS SANs, fix topology/advertised identities instead of disabling verification.

### 18.4. Node Encryption

In Cassandra, settings such as `client_encryption_options` and `server_encryption_options` (exact names/options vary by version) control separate paths. Enabling client TLS **does not enable inter-node TLS**.

### 18.5. DCs and Cross-Region

Cross-datacenter replication may traverse less trusted networks. Secure inter-node links, verify peer identities, and manage CAs/certs across regions/DCs.

### 18.6. Performance

TLS adds handshake and crypto overhead, yet rising Cassandra latency does not automatically mean TLS must be disabled. Measure connection churn, TLS handshake rates, pool reuse, queries/compactions, and replication/network latency first.

---

## 19. Redis and Lettuce: TLS, `verify-peer`, and Cluster Redirects

Redis can run over TLS (directly or via proxy/managed endpoint), and Java Lettuce supports SSL/TLS configuration.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;

public final class LettuceTls {

    public static RedisClient createClient() {
        RedisURI uri = RedisURI.builder()
            .withHost("cache-prod.example.internal")
            .withPort(6380) // Example port only.
            .withSsl(true)
            .withVerifyPeer(true)
            .build();

        return RedisClient.create(uri);
    }
}
~~~

### 19.1. `verify-peer` Must Actually Verify Chain and Endpoint

Exact option names and defaults vary by Lettuce version and transport configuration. Run certificate and host-mismatch tests rather than relying solely on seeing `withSsl(true)`.

### 19.2. Cluster Redirects

In Redis Cluster, clients receive redirects to other nodes. Each node address needs matching certificates/SANs. One load-balancer endpoint does not solve certificates for every redirect target.

### 19.3. Redis Auth Is Still Required

Even with TLS active, Redis ACLs/passwords/user auth remain the authorization layer per deployment. Even if mTLS is supported and configured, it does not replace least-privilege rules.

### 19.4. TLS for Replication / Cluster Bus

Redis provides separate settings for TLS between replicas and cluster nodes depending on version. Never encrypt only the client port and assume replication traffic is protected.

### 19.5. Never Open an Arbitrary "Fallback" Plaintext Port

If policy requires TLS, leaving an unencrypted port open for clients "when certs break" undermines transport guarantees entirely. Enforce no-downgrade policies and firewall checks.

---

## 20. DynamoDB and Managed HTTPS NoSQL

Amazon DynamoDB commonly uses HTTPS endpoints through the AWS SDK.

### 20.1. TLS and Request Signing Are Two Separate Steps

- **TLS** authenticates the HTTPS endpoint and protects requests in transit.
- **AWS Signature Version 4** authenticates and validates signed requests per AWS auth protocols.
- **IAM policies** control API authorization against tables, indices, and resources.

A successful HTTPS connection does not mean the caller has permission for `PutItem`.

### 20.2. Never Arbitrarily Switch Endpoints to HTTP

Custom endpoints (such as isolated local emulators in dev) may use HTTP locally, while production must use secure endpoints without bypassing trust validation.

### 20.3. VPC Endpoints / Private Connectivity

Private network paths do not replace TLS peer authentication. Internal networks still face threats from misconfiguration, overly broad access, or compromised nodes.

### 20.4. Do Not Try to Configure Managed Inter-Node TLS Yourself

With DynamoDB, customers do not manage per-storage-node certificates as with self-hosted Cassandra. Focus on SDK client HTTPS, IAM, network controls, region/endpoint validation, and service encryption guarantees.

---

## 21. Elasticsearch/OpenSearch, Couchbase, and Neo4j: Multiple Protocols, Multiple Ports

### 21.1. Elasticsearch / OpenSearch

Distinguish:

- HTTP/REST layer TLS for clients.
- Transport/inter-node TLS for cluster communication.

Settings and client libraries vary by version and deployment; ensure appropriate certs/usages and peer identity checks between nodes. An `https://` REST endpoint does not prove the transport layer is encrypted.

### 21.2. Couchbase

Exposes multiple services and endpoints: KV, query, search, analytics, management, and cluster traffic. Do not secure only the admin HTTPS port. Check TLS support, trust, and peer identity for every SDK connection mode and node discovery path.

### 21.3. Neo4j

Bolt drivers expose connection schemes, encryption, and trust settings varying by driver and version. Never use "trust all" settings to bypass certificate mismatches. Cluster routing connects to multiple members, so validate certificates against all advertised addresses.

### 21.4. Never Copy Flags Blindly Across Engines

Even though all use TLS, drivers may rely on JSSE, Netty, OpenSSL, or custom transport SDKs. **Syntax and default verification behavior** differ.

---

## 22. TLS Between NoSQL Nodes: Replication, Election, and Streaming

A cluster may exchange:

~~~text
node A <-> node B: replication
node B <-> node C: cluster metadata
node A <-> node C: repair/anti-entropy
node C <-> node D: bootstrap/streaming
```

These connections often carry high sensitivity because they transfer entire partitions, logs, or checkpoints.

### 22.1. Encryption in Transit Must Cover Every Path

Not only write forwarding, but also:

- Replica synchronization.
- Node bootstrap.
- Repair/compaction streaming.
- Backup/restore transfers.
- Cluster gossip/metadata if carrying sensitive info.
- Multi-region replication.

### 22.2. Peer Identity

A joining node must be distinguished from a rogue node. Chain validation and peer identity/authorization (often mTLS) must confirm the node belongs under cluster membership policy.

### 22.3. Certificate Lifecycle Is Harder Than Client TLS

Nodes often require both `serverAuth` and `clientAuth` roles. During CA transitions, preserve compatibility across nodes running mixed versions during rolling rollouts.

### 22.4. Network Partitions

TLS does not solve database elections, quorum, or split-brain. It solely protects and authenticates the links used by cluster protocols.

### 22.5. Never Disable Inter-Node TLS to Fix Bootstrapping

An `unknown_ca` error when a new node joins usually requires fixing the node certificate, truststore, or advertised address. Allowing plaintext node traffic exposes replica data.

---

## 23. Load Balancer TLS Termination and End-to-End Security

Consider:

~~~text
Java client --TLS A--> Proxy --TLS B--> NoSQL node
```

There are **two TLS sessions**, each with its own certificates, trust, identity, and keys.

### 23.1. TLS A

The Java app authenticates the proxy service endpoint, e.g., `db-gateway.prod.internal`.

### 23.2. TLS B

The proxy authenticates the backend node per policy; the backend may authenticate the proxy via mTLS or service credentials.

### 23.3. "Client TLS" Does Not Prove Hop B Is Secure

If the proxy decrypts and forwards plaintext to the database over a risky network, end-to-end protection falls short of expectations.

### 23.4. SNI and Host Headers/Metadata

Proxies may pick certificates or upstreams via SNI or protocol metadata. Ensure tenant/cluster routing and TLS identities stay strictly separated so production requests never route to staging.

### 23.5. Service Meshes

A mesh can enforce mTLS between workload proxies. Yet an app connecting over localhost to a sidecar does not automatically validate the **database name**; understand workload identities, mesh policies, and actual boundaries. Never treat "mesh STRICT mTLS" as proof that native NoSQL protocols enforce proper authorization.

---

## 24. Certificate Pinning: When Should It Be Considered?

Some systems consider pinning a leaf certificate or public key to narrow CA trust.

### 24.1. Benefits

Can constrain accepted identities/keys beyond standard CA trust policies within a specific threat model.

### 24.2. Costs

- Leaf certificate rotation can trigger client outages.
- Failover to a node with a different key may be rejected.
- CA migrations add operational complexity.
- Managed providers may rotate certificates on schedules outside your control.

### 24.3. Does Not Replace Hostname Validation

Pinning a key does not always prove the right endpoint name or role if the pin is shared across multiple services. Pinning is an additive control requiring an explicit threat model and lifecycle plan.

### 24.4. Prefer Simplicity

For many internal systems, tightly governed private CA trust, SAN verification, mTLS identities, rotation, and authorization are easier to operate than long-term leaf certificate pinning. Even so, let your product's security review make the final call.

---

## 25. Issuing Cluster Certificates: Which Identities Belong in SAN?

A self-hosted design:

~~~text
cassandra-0.db.svc.cluster.local
cassandra-1.db.svc.cluster.local
cassandra-2.db.svc.cluster.local

db-read.prod.example.internal
db-write.prod.example.internal
```

### 25.1. Match Actual Connection Endpoints

List everywhere clients or peers actually connect:

- Client seed / primary endpoints.
- Discovered member hostnames.
- Internal node DNS names.
- Proxy/gateway endpoints.
- Disaster recovery region endpoints.

### 25.2. Avoid Cramming Every Service Into One Certificate

One certificate holding hundreds of SANs sharing one private key carries a huge blast radius. Use distinct identities per node/gateway with automated rotation.

### 25.3. IP Churn in Kubernetes

Pod IPs change frequently; issuing certificates bound to Pod IPs is operationally brittle. Stateful DNS identities or workload identities often fit better when drivers support and verify DNS names.

### 25.4. Avoid Mismatches During Topology Discovery

If a driver receives `10.0.1.23` via gossip while the certificate lists only `cassandra-1.db.svc.cluster.local`, adjust advertised addresses/driver config or include intentional IP SANs.

### 25.5. Regional Failover

DR endpoints like `db-dr.example.internal` must be covered and trusted properly. Never test only the primary region in staging while overlooking alternate-region certificate chains.

---

## 26. CA Management: Root, Intermediate, and Trust Anchors

### 26.1. Root CA

Any root CA placed in a truststore becomes a trust root for certificates accepted under PKIX/name rules. Protecting the CA private key and constraining issuance policies are foundational requirements.

### 26.2. Intermediate CA

Organizations can dedicate intermediate CAs per environment, region, or tenant, applying path-length and name constraints where appropriate.

### 26.3. Avoid Trusting Leaf Certs Directly When a CA Lifecycle Exists

Importing server leaf certificates directly into every application truststore risks outages whenever leaves rotate. Trusting an appropriate CA normally lets leaves rotate without mass client redeployments—while SAN verification still applies.

### 26.4. Trust Scope

A corporate root used across many internal services widens the set of valid certificates. A dedicated private intermediate for databases can narrow trust scope depending on path constraints and configuration.

### 26.5. Certificate Authorities Can Be Compromised Too

TLS fails to protect if CA issuance policies are broken or a CA private key leaks. Maintain revocation/replacement procedures, issuance audits, restricted access, and recovery plans for CA compromise.

---

## 27. Certificate Rotation: Avoiding Fleet-Wide Outages

A workflow can follow these steps:

~~~mermaid
flowchart TD
    A["Inventory current certs/CA/clients"] --> B["Distribute trust for new CA"]
    B --> C["Verify dual trust period"]
    C --> D["Issue new server certificates with correct SAN"]
    D --> E["Canary node/connection handshake"]
    E --> F["Roll server certificates incrementally"]
    F --> G["Roll client identities if mTLS"]
    G --> H["Check all endpoints/failover"]
    H --> I["Retire old CA after safe overlap"]
~~~

### 27.1. Distribute Trust Before Changing Issuers

If servers switch to a new CA while clients still trust only the old CA, handshakes fail fleet-wide. Ensure clients trust the new CA before rolling out new leaves.

### 27.2. Rolling Rollouts

During transition, some nodes hold certs from the old issuer and some from the new issuer. Clients and peer nodes must trust both throughout the approved overlap window.

### 27.3. SNI/SAN Must Be Present in the New Certificate

A validly signed leaf missing required SANs still fails. Verify node aliases, DR endpoints, Kubernetes DNS names, and IP SANs.

### 27.4. Automatic Reloads

Not every NoSQL engine or Java driver reloads certificates/truststores automatically when files change on disk. Some require listener restarts, recreating clients/pools, or reload APIs. Check **version-specific reload behavior** before committing to rotation SLAs.

### 27.5. Graceful Draining

When swapping client/server TLS contexts, honor in-flight requests per policy, verify new connections succeed, and drain old connections. Never bounce all cluster nodes simultaneously when replication or quorum is fragile.

### 27.6. Ending the Transition

Remove the old CA only after inventory confirms no clients or peers still depend on it. Never leave dual trust active indefinitely if the old CA has security issues.

---

## 28. Expiring Certificates: How to Alert Early

Track:

- Leaf server certificate `notAfter`.
- Intermediate/root CA validity.
- Client certificates when using mTLS.
- Secrets/keystore versions and reload status.
- Certificates across every discovered node, not just VIPs.
- DR/standby endpoint certificates.
- Handshake success/failure rates by version/zone.

### 28.1. Illustrative Operational Thresholds

~~~text
T-30 days: warning if not scheduled
T-14 days: urgent investigation
T-7 days: incident-risk review
T-1 day: critical
Expired: stop unsafe connection fallback and remediate
~~~

These are examples depending on issuance policy, automation, and rollout duration. For short-lived certificates (hours or days), scale thresholds to **a fraction of lifetime and automation SLA**, rather than blindly copying 30 days.

### 28.2. Do Not Inspect Only Local Keystore Files

A server may present an old certificate because a listener never reloaded, a proxy cached an old config, or DNS routed clients to a stale node. Probe the **actual network handshake** against live endpoints.

### 28.3. Clock Skew

A node with a drifted clock may reject valid certificates before `notBefore` or past `notAfter`. Time synchronization is a security-operations requirement, not an excuse to disable validity checks.

---

## 29. Testing Certificates with OpenSSL and `keytool`

The following commands are administrative examples—run them only in authorized environments against permitted endpoints.

### 29.1. Inspect a Certificate on Disk

~~~bash
openssl x509 \
  -in server.crt \
  -noout \
  -subject -issuer -dates \
  -ext subjectAltName
~~~

Use to inspect SANs, issuer, and validity without exporting private keys.

### 29.2. Handshake Against an Endpoint with SNI and Hostname Verification

~~~bash
openssl s_client \
  -connect db-prod.example.internal:443 \
  -servername db-prod.example.internal \
  -verify_hostname db-prod.example.internal \
  -verify_return_error \
  -CAfile trusted-ca.pem
~~~

Port 443 illustrates an HTTPS endpoint; native NoSQL protocols may listen on other ports. Connect to the real TLS port, or handshakes will fail even when certificates are valid.

### 29.3. Never Stop Reading at "CONNECTED"

A successful TCP connection does not prove the certificate is trusted. Check the verification result, chain, SANs, and expected hostname. If the command lacks CA/chain files, never skip verification just to get green output.

### 29.4. Inspect a Java Truststore

~~~bash
keytool -list -v \
  -keystore db-truststore.p12 \
  -storetype PKCS12
~~~

This command may prompt interactively for a password; avoid putting passwords on command lines or in CI logs.

### 29.5. Compare OpenSSL Results Against Java

OpenSSL CLI and the JDK/driver may use different truststores, crypto providers, and endpoint-matching rules. "OpenSSL passed" does not prove the Java service passes. Test with **the exact production driver and JDK**.

### 29.6. Inspecting Certificates Behind Proxies

If an endpoint sits behind a proxy or service mesh, the certificate you observe may belong to the proxy rather than the backend node. Inspect the backend hop as well from an authorized vantage point.

---

## 30. JSSE Debugging: Useful but Risky

In test environments, diagnostic flags like this can help:

~~~text
-Djavax.net.debug=ssl,handshake
```

Some JDKs offer extra debug/certpath modes; syntax, log volume, and contents vary by version.

### 30.1. Why Is It Helpful?

It reveals:

- Negotiated TLS version and cipher.
- Certificate chain.
- Trust/handshake failure point.
- SNI and related extensions.
- Exact moment the handshake aborted.

### 30.2. Why Not Leave It Enabled in Production?

- Massive log volume.
- Increased CPU, I/O, and storage cost.
- May include sensitive config or identifier details.
- Can indirectly leak secrets when correlated with other logs.
- Can cause log storms during reconnects.

### 30.3. Enable Briefly and Narrowly

Use a single canary/test instance or temporary diagnostic with clear access controls; capture minimal evidence and redact before sharing.

---

## 31. Common TLS Error Matrix

| Symptom | Possible Cause | Safe Investigation |
|---|---|---|
| `PKIX path building failed` | Untrusted CA, missing intermediate, broken chain | Inspect issuer, chain, active truststore |
| `No subject alternative DNS name matching` | Requested DNS missing from SAN | Compare requested host and cert SANs |
| `No subject alternative IP address matching` | Connecting by IP without IP SAN | Fix endpoint/cert; never disable verification |
| `certificate expired` | Leaf/intermediate past validity | Check `notAfter`, rotation/reload |
| `certificate not yet valid` | Clock skew or future-dated cert | Check NTP/time/issuance |
| `unknown_ca` | Peer does not trust issuer | Check CA distribution and intermediates |
| `bad_certificate` | Client cert invalid or rejected | Check mTLS client cert, EKU, policy |
| `handshake_failure` | TLS version/cipher/client-auth mismatch | Compare server/client policies and support |
| `protocol_version` | Incompatible TLS version negotiation | Upgrade JDK/driver or align configs |
| `unrecognized_name` / wrong cert | SNI mismatch at proxy | Check SNI and virtual host mapping |
| `connection reset` | Network, proxy, TLS policy, timeout | Correlate logs from both ends and network |
| `wrong version number` | Sending TLS to plaintext port or vice versa | Check port/protocol and TLS listener |
| `unable to find valid certification path` | Wrong truststore path, CA, or chain | Check file path, permissions, contents |
| Works via seed, fails after discovery | Per-node SAN/IP topology mismatch | Check advertised/discovered addresses |
| Works until failover | Standby node/proxy holds different cert | Test every failover target |
| Only one JVM fails | Different JDK, truststore, or provider | Compare runtimes, flags, drivers |
| Only one region fails | Different DR CA, SAN, or cert rollout | Check regional trust and routes |
| mTLS passes, user denied | Wrong database ACL/authz | Check roles/permissions; do not tweak TLS |
| TLS passes, credentials fail | Separate DB authentication error | Check credential rotation/auth mechanism |
| Inter-node connections fail | Node CA, usage, or identity mismatch | Inspect server-to-server TLS separately |
| Errors after rotation | Listener/client failed to reload, missing overlap | Audit rollout sequence and live chain |
| Errors during clock incident | `notBefore`/`notAfter` triggered | Sync clocks, verify real time |
| Encrypted connection to wrong cluster | Host verification disabled / wrong routing | Restore verification, audit misrouted data |

**Never treat "certificate invalid" as a default reason to skip checks.** That is often TLS actively protecting you from connecting to the wrong endpoint.

---

## 32. Pitfall: `tls=true` Does Not Guarantee Proper Verification

Some applications set flags like:

~~~text
TLS enabled = true
Trust all certificates = true
Hostname verification = false
```

In that state, **encryption may still run**, yet peer identity is not strongly verified.

### 32.1. Verify Settings as a Complete Set

- Is TLS enabled?
- Is chain trust validation enabled?
- Is hostname/IP identity checking enabled?
- What is the expected host?
- What are the server certificate SANs?
- Is a client cert required?
- Is separate authentication/authorization enabled?

### 32.2. Never Hide Errors Across Environments

Even a dev environment using self-signed certificates can **trust the specific test CA** instead of trusting all. Doing so catches SAN and rotation bugs before production.

### 32.3. Self-Signed Does Not Automatically Mean "Insecure"

A self-signed certificate can be installed as an explicit trust anchor **under policy** with matching SAN verification. Risk comes from trusting arbitrary certificates or skipping identity checks, not solely the "self-signed" label—though self-signed trust/rotation usually takes more operational effort than CA-backed issuance.

### 32.4. Never Allow Automatic Plaintext Fallbacks

If a TLS handshake fails, the application must fail closed on TLS-required channels. Falling back to plaintext to "preserve availability" turns a certificate error into data exposure.

---

## 33. Protecting Database Credentials Beyond TLS

TLS hides credentials on the wire, yet offers zero protection if secrets leak elsewhere.

### 33.1. Secrets Managers

- Fetch credentials from a secrets provider or identity system.
- Never hardcode passwords in source code.
- Never commit `.env` files, keystore private keys, or tokens to Git.
- Enforce rotation policies and auditing.

### 33.2. Least Privilege

An analytics read-only account should never hold collection-drop privileges. TLS peer verification does not fix broken authorization.

### 33.3. Never Log Full Connection Strings

MongoDB URIs may contain usernames and passwords; redact driver error logs. Never print raw passwords or tokens while debugging TLS.

### 33.4. Isolate Staging and Production

Use separate endpoints, CAs, credentials, and role policies to stop staging apps from writing to production data. Hostname verification helps, yet does not replace authorization and environment isolation.

### 33.5. Verify TLS Before Sending Credentials

Never send secrets over an unverified connection. Some clients may fall back or retry against alternate endpoints; verify policy enforcement and test negative scenarios.

---

## 34. When Must Certificate Validation Check Revocation?

A certificate may still be within its validity dates even after its private key was stolen or its service authority was revoked.

### 34.1. CRL and OCSP

Certificate Revocation Lists (CRL) and Online Certificate Status Protocol (OCSP) convey revocation status. Support and behavior across JDKs, TLS providers, and drivers vary with configuration.

### 34.2. Never Assume Revocation Checking Is Enabled by Default

A client validating a `PKIX` chain does not automatically query OCSP/CRL and fail closed if the responder is unreachable. Verify actual revocation policies against your threat model and compliance mandates.

### 34.3. Short-Lived Certificates

Short-lived certificates narrow the exposure window when revocation checking is imperfect, at the cost of requiring reliable automated rotation and resilience against clock or CA issuance outages.

### 34.4. Compromised Server Key

Replace the leaf certificate with a new keypair, revoke the old identity/key, update trust/issuers if needed, and investigate potentially affected traffic. Never merely restart the server.

### 34.5. Revocation Does Not Replace Authorization

A node removed from cluster membership may require its own membership/authz checks. An unexpired certificate alone does not prove a node is still authorized in the current cluster.

---

## 35. Does TLS Increase Latency?

TLS introduces overhead:

- Handshake: cryptographic math and round trips.
- Certificate chain verification.
- Encryption/decryption CPU.
- Record framing and buffers.
- Session resumption/caching behavior.
- Reconnects during certificate rotation.

### 35.1. The Key Metric Is Handshake Rate

If an application constructs a new `MongoClient` or `RedisClient` per HTTP request, it triggers huge numbers of TCP connects and TLS handshakes. Proper client/connection pooling cuts overhead far better than weakening TLS security.

### 35.2. TLS 1.3 and Session Resumption

TLS 1.3 provides a faster handshake in many scenarios, yet real latency depends on network, CPU, resumption policies, and drivers. Never treat a fixed number like "TLS costs X ms" as universal law.

### 35.3. Reconnect Storms

After certificate rotation or failover, thousands of clients may reconnect simultaneously. Apply backoff, jitter, and pool limits to avoid overloading servers or CA infrastructure.

### 35.4. Measure TLS Overhead at the Right Granularity

~~~text
DNS + TCP connect
TLS handshake
DB authentication
Connection acquisition from pool
Query execution
Network response
Deserialization
```

If query p99 spikes due to compaction or tombstones, turning off TLS will not fix the root cause.

### 35.5. Never "Optimize" by Dropping Server Verification

Skipping hostname verification saves negligible work relative to a TLS handshake while destroying core protection. Optimize via connection reuse, resumption, and modern ciphers/hardware—never by weakening security contracts.

---

## 36. Monitoring TLS in Production

A useful dashboard:

| Category | Metric / Observable | Meaning |
|---|---|---|
| Connection | Active TLS connections, new connections/s | Detect churn, reconnect storms |
| Handshake | Success/failure counts | Spot cert/config errors |
| Handshake latency | p50/p95/p99 where instrumented | Measure setup overhead |
| Cert expiry | Days/seconds to expiry | Forecast rotations |
| Cert version | Issuer/key ID/serial via safe logs | Track rollouts |
| Peer identity | Hostname mismatch / invalid SAN | Catch misrouting |
| Trust chain | Unknown CA / PKIX failures | Truststore/CA migrations |
| TLS version | TLS 1.2/1.3 distribution | Watch for downgrades/config drift |
| mTLS | Client cert rejections | Catch auth issues |
| Driver pool | Acquisition wait/size | Separate handshake vs. pool wait |
| Database | Query p99, errors, retries | Measure user impact |
| Inter-node | Node link handshake failures | Cluster health |
| Security | Plaintext accepted connection count | Enforce policy |
| Deploy | Cert reload success, CA rollout phase | Trace incident triggers |

### 36.1. Never Turn Certificate Identities Into Unbounded Metric Labels

Per-reconnect or rotated leaf serial numbers create high cardinality. Keep metric labels bounded—such as service, role, environment, and failure type—and send serials/subjects to secure logs.

### 36.2. Measure on Both Client and Server

Clients may report `PKIX` while servers see only `handshake aborted`. Correlate timestamps, endpoints, and connection IDs across both sides without leaking sensitive data.

### 36.3. Avoid Creating Excessive Load with Monitoring Probes

A TLS probe from every app instance every second to every node generates thousands of needless handshakes. Rate-limit probes and leverage exporters and cert inventories.

---

## 37. Integration Testing: Verify TLS Using Intentional Failures

A test that only checks a TLS connection succeeds **is incomplete**. Verify that the client **rejects invalid servers**.

### 37.1. Valid Certificate

~~~text
Client connects: db.test.internal
SAN: DNS:db.test.internal
Trust: test CA
Expected: handshake success
```

### 37.2. Wrong Hostname

~~~text
Client connects: db.test.internal
SAN: DNS:other.test.internal
Trust: same test CA
Expected: handshake reject
```

If this case passes, the client has likely disabled hostname verification.

### 37.3. Untrusted CA

~~~text
Client trusts: CA-A
Server certificate issued by: CA-B
Expected: handshake reject
```

### 37.4. Expired Certificate

Clients must reject expired leaves under validity policy. Use test CAs and certificate fixtures—never turn back production clocks to test.

### 37.5. mTLS Client Rejected

The server requires a client certificate, and the client lacks one or presents an untrusted cert. Expected: rejected at the TLS handshake or auth stage per protocol.

### 37.6. Discovery Node Mismatch

Seed connection succeeds, yet a discovered node serves a cert missing matching SANs. Expected: never bypass; fix topology/config.

### 37.7. Never Transmit Database Credentials Before Verification

Test fixtures can assert that a rogue server receives no application authentication payload when the handshake fails; that is a vital security oracle.

---

## 38. Matrix of 32 TLS and Identity Scenarios

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Valid chain, matching DNS SAN | TLS succeeds |
| T02 | Untrusted CA | Rejected |
| T03 | SAN differs from requested DNS | Rejected |
| T04 | IP connection without IP SAN | Rejected |
| T05 | Expired certificate | Rejected |
| T06 | `notBefore` in the future | Rejected |
| T07 | Missing intermediate chain | Rejected if no valid path builds |
| T08 | Cert lacks `serverAuth` usage | Rejected per policy |
| T09 | Wrong SNI, proxy returns another cert | Rejected / fixed mapping |
| T10 | Disjoint TLS versions | Handshake fails, zero plaintext fallback |
| T11 | Incompatible cipher suites | Handshake fails |
| T12 | Client presents valid mTLS cert | Server accepts identity, separate authz |
| T13 | Client missing required cert | Rejected |
| T14 | Revoked client cert per policy | Rejected when revocation enforcement is configured |
| T15 | Valid seed, discovered node wrong SAN | Wrong node rejected, alerted |
| T16 | Redis Cluster redirects to wrong-SAN node | Redirected rogue peer rejected |
| T17 | MongoDB failover to expired-cert node | Fails safely, never disables verification |
| T18 | Cassandra client TLS on, inter-node TLS off | Caught by config audits/probes |
| T19 | Load balancer terminates TLS, plaintext backend | Caught as hop policy violation |
| T20 | Service mesh mTLS on, app-to-sidecar plaintext | Analyze exact trust boundary |
| T21 | Rotate by trusting new CA before swapping certs | Zero downtime |
| T22 | Swap certs before updating truststore | Handshake fails, controlled rollback |
| T23 | Listener fails to reload new certificate | Caught by inventory and live probes |
| T24 | Skewed JVM clocks | Invalid validity detected |
| T25 | Old private key exposed | Rotation/revocation/runbook triggered |
| T26 | Test CA accidentally added to prod trust | Caught by policy tests |
| T27 | HTTP/plaintext endpoint exposed | Caught by network scans/config audits |
| T28 | Client loops reconnects continuously | Bounded backoff/pooling |
| T29 | TLS succeeds, database ACL denies | Separate authz from TLS |
| T30 | Wrong production/staging DNS route | SAN/authz checks and blocks |
| T31 | Disaster recovery region has different cert chain | Preflight trust/host validation |
| T32 | Managed endpoint swaps leaf certificate | Trust/rotation policy avoids brittle leaf pinning |

All tests intentionally inducing certificate or failover failures must run in **approved staging/disposable environments** or under defined production-safe procedures.

---

## 39. Runbook When TLS Handshakes Fail After Deployment

### Step 1 — Identify the Scope

- Which Java service and which database?
- Which DNS/IP endpoint and port?
- App-to-node or node-to-node?
- Is there a proxy or service mesh?
- Does it fail across all nodes or only after failover?
- Did the deployment change JDK, driver, CA, or certs?

### Step 2 — Classify the Error

- `PKIX` / unknown CA.
- Expired / not-yet-valid.
- SAN / hostname / IP mismatch.
- TLS version / cipher.
- Client certificate.
- Wrong port / protocol.
- DNS / SNI / routing.

### Step 3 — Inspect the Endpoint Directly

Use an approved TLS probe or OpenSSL with the expected DNS hostname and right port. Inspect the live certificate, chain, SANs, issuer, and validity. Verify proxies serve the right certificate.

### Step 4 — Inspect Client Runtime

- Java version.
- SSL provider.
- Truststore path and type.
- File permissions.
- Driver TLS settings.
- Endpoint identification enabled.
- SNI behavior.
- Advertised/discovered node addresses.

### Step 5 — Check Differences Across Nodes

Especially in clusters: one node may have an old cert, a missing IP SAN, or an unrotated truststore. Never declare the issue fixed just because one seed connection succeeded.

### Step 6 — Recover Safely

- Fix DNS/advertised hosts.
- Deploy the right CA chain.
- Renew server/client certs.
- Reconfigure, restart, or reload listeners per engine.
- Roll back certificate changes only to a **still-valid and trusted** version if permitted.
- Reopen traffic only after handshake and identity tests pass.

### Step 7 — Avoid Dangerous Workarounds

Never disable hostname validation, never enable trust-all, never downgrade TLS versions indiscriminately, and never open a secondary plaintext port as a temporary fix.

### Step 8 — Reconcile

Check whether requests went to the wrong cluster, whether secrets leaked, and whether audits/traces show unusual endpoints. If verification had been disabled earlier, treat it as a potential security incident.

---

## 40. Zero-Downtime Certificate Rotation Runbook

### Prepare

1. Inventory applications, batch jobs, CDC agents, and node peers.
2. Identify old/new CAs, SANs, EKUs, and private key ownership.
3. Check cert expiry dates and legacy clients incompatible with new policies.
4. Issue test certs and verify trust and hostnames.
5. Define the dual-trust window.
6. Prepare a rollback plan and failover test.

### Execute

7. Distribute the new CA to truststores first.
8. Verify clients and nodes trust both old and new CAs.
9. Deploy the new leaf cert on a canary node.
10. Test app-to-node and node-to-node handshakes.
11. Roll out across nodes/zones incrementally.
12. Rotate mTLS client identities where applicable.
13. Verify discovery, redirects, and failover routes.
14. Drain/cycle old connections per plan if reloads are not automatic.

### Complete

15. Measure handshake success/failure, query p99, and reconnect rates.
16. Verify all advertised/discovered endpoints.
17. Verify DR regions and backup/CDC agents.
18. Retire the old CA only after zero peers still depend on it.
19. Revoke/destroy old private keys per policy.
20. Update certificate inventory and the next rotation schedule.

---

## 41. Exercise 1 — Hostname Mismatch in a NoSQL Cluster

A Java application uses MongoDB:

~~~text
URI seed: mongodb://db.prod.internal:27017/?tls=true
Actual replica nodes:
  10.0.1.10
  10.0.1.11
  10.0.1.12

Certificate on each node:
  SAN DNS:db.prod.internal
  No IP SAN
```

Answer:

1. Why might the seed connection succeed while connections to other nodes fail?
2. Why is merely trusting the certificate issuer insufficient?
3. When would you choose switching advertised hosts to DNS vs. issuing IP SANs?
4. What risks arise if you disable hostname verification?
5. When replacing replicas, which endpoints must be tested?
6. Design an automated test that catches a node serving the wrong cert.

---

## 42. Exercise 2 — Distinguishing TLS, mTLS, and Database Auth

Given:

~~~text
App A --TLS--> Proxy P --TLS--> Database D
App B --mTLS--> Proxy P
```

Tasks:

1. Which peer does App A authenticate?
2. At which layer is App B authenticated?
3. Does Database D automatically know App B's identity?
4. If P uses one shared DB account for all apps, what authorization risk exists?
5. Does the P→D TLS hop need its own CA/SANs?
6. If P→D is plaintext, can the system still be called end-to-end encrypted?
7. What controls allow the DB to enforce permissions per application identity?

---

## 43. Exercise 3 — Diagnosing a Java `SSLHandshakeException`

A Java service reports:

~~~text
javax.net.ssl.SSLHandshakeException:
PKIX path building failed
~~~

Facts:

~~~text
Server leaf SAN is accurate.
Server cert issued by new intermediate CA.
Client truststore contains only old root CA.
Proxy has already rolled out the new certificate.
```

Explain:

1. Is this a chain/trust error or a hostname error?
2. Should certificate validation be disabled?
3. Which CA must be added to the truststore under issuance policy?
4. How do you inspect the intermediate chain of the live endpoint?
5. If many JVMs do not reload truststores live, how should you roll out?
6. Design a canary test after updating trust.
7. Why is a dual-trust period required before swapping certificate issuers?

---

## 44. Exercise 4 — mTLS and an Exposed Private Key

A batch job shares a client certificate with 30 applications. The private key in one container image leaks.

Analyze:

1. Can you trace accurately which application opened a given connection?
2. How must the certificate/key be revoked and rotated?
3. Why is merely changing the keystore password insufficient?
4. At what granularity should client identities be issued?
5. How should server authorization map to certificate identities?
6. What happens if a client certificate lacks the right `clientAuth` EKU?
7. What is the risk if the server trusts a broad CA and grants every cert the same role?
8. Design a zero-downtime migration process for the 30 apps.

---

## 45. Exercise 5 — Building a Safe Java Configuration

Using `SSLContext` and any NoSQL driver:

1. Create a PKCS#12 truststore holding a private CA.
2. Enable TLS.
3. Enable endpoint identification.
4. Verify a certificate with the right DNS SAN.
5. Test a certificate signed by an unknown CA.
6. Test a cert from the right CA with the wrong hostname.
7. If using mTLS, add a `KeyManagerFactory`.
8. Specify where secrets and private keys are stored.
9. Write unit/integration tests for failure cases.
10. Document why trust-all managers must not be used.

Do not generate production CA private keys or store private keys in source repositories.

---

## 46. Exercise 6 — Certificate Rotation for a 5-Node Cluster

A 5-node Cassandra cluster runs across 2 DCs:

~~~text
DC-A: A1, A2, A3
DC-B: B1, B2
Clients: Java API, CDC, Admin CLI
Current CA: CA-old
New CA: CA-new
```

Plan:

- List of all endpoints and SANs.
- Client-to-node vs. node-to-node separation.
- Trust distribution prior to cert rollout.
- Canary node.
- Rolling order preserving quorum and availability.
- Failover tests.
- Client mTLS rotation where applicable.
- Certificate reload/restart semantics.
- Alerts and cutover gates.
- Retiring the old CA.
- Rollback if a node fails TLS handshakes.

---

## 47. Exercise 7 — Measuring TLS Overhead Properly

A benchmark shows:

~~~text
Without connection reuse:
  2.000 TCP/TLS handshakes/s
  DB request p99=180 ms

With pooled connections:
  30 handshakes/s
  DB request p99=35 ms
```

1. Is this enough to claim TLS encryption adds 145 ms of latency?
2. Which parts belong to DNS, TCP, TLS, auth, and pool wait?
3. Why is creating a new client per HTTP request dangerous?
4. How does TLS session resumption help?
5. How can losing a database node cause a reconnect storm?
6. When benchmarking, must query patterns, consistency, and traffic stay identical?
7. Which metrics should be measured to prove the bottleneck?

---

## 48. Exercise 8 — Drafting a Security Acceptance Checklist

Write a checklist of at least 20 items for a Java → NoSQL service covering:

- TLS version/cipher policies.
- Chain trust verification.
- DNS/IP SAN verification.
- SNI/discovery/redirects.
- Keystore/truststore permissions.
- mTLS usage.
- Database ACLs.
- Inter-node TLS.
- Load balancer/backend hops.
- Certificate/CA rotation.
- Automated expiry monitoring.
- Revocation strategy.
- Fail-closed behavior.
- Negative integration tests.
- Secrets masking.
- Failover/DR regions.
- Incident runbooks.
- Tracing/metrics.
- Compliance/data residency.
- Rollback without weakening security.

---

## 49. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`tls=true` means the server is definitely the right one." | Both chain and SAN identity checks are required |
| "Any cert signed by our corporate CA is valid for any service." | CA trust must still pair with expected hostname and usage |
| "Common Name suffices for DNS verification." | SAN is the modern source of identity |
| "IP connections can freely match DNS SANs." | IP matching requires IP SANs per policy |
| "Seed connection passes, so all replicas pass." | Discovery may connect to different node addresses |
| "DNS returned the right IP, so TLS name checks aren't needed." | DNS routing does not prove peer identity |
| "SNI authenticates the user." | SNI helps servers select certificates; it is not auth |
| "Private networks always mean TLS is active." | Must be explicitly configured and verified |
| "TLS at the gateway guarantees backend TLS." | Each hop has its own trust boundary |
| "Service mesh mTLS replaces all database auth." | Mesh identities do not grant query permissions |
| "mTLS automatically isolates tenants." | DB/application authorization is still needed |
| "Enabling inter-node TLS turns on client TLS." | Often separate configurations |
| "Client TLS encrypts replication automatically." | Inspect node-to-node links separately |
| "Truststores hold client private keys." | Identity keystores and truststores serve different roles |
| "Trust-all only affects performance." | It breaks server certificate verification |
| "Disabling hostname checks just silences a warning." | It lets clients send data to the wrong cluster |
| "Self-signed certs are always unusable." | Can be explicitly trusted under strict management |
| "Import a leaf cert once and use it forever." | Rotation breaks unmaintained leaf pins |
| "Unexpired certs need no revocation policy." | Private keys can still leak |
| "Every Java driver uses the default truststore." | Drivers may use custom providers or SSL contexts |
| "Every driver enforces HTTPS-style hostname checks automatically." | Verify and configure per exact driver version |
| "`SSLContext` turns on hostname checks everywhere." | Endpoint identification often needs explicit setup |
| "TLS 1.3 removes the need to check identity." | TLS version never replaces PKIX/SAN verification |
| "0-RTT is always safe for database writes." | Early data carries replay considerations |
| "Certificate rotation is just swapping files on disk." | Listeners/drivers may need reloads or reconnects |
| "Swap the CA first and clients will adapt." | Trust overlap and rollout plans are required |
| "Clock skew means disable validity checks." | Fix time sync and issuance |
| "If handshakes fail, fall back to plaintext." | Violates security policy |
| "OpenSSL `CONNECTED` means verification succeeded." | Inspect verify results and hostnames |
| "Opening more connections makes TLS cheaper." | Connection churn increases handshakes |
| "TLS is the only cause of query p99 spikes." | Measure compaction, network, pools, and retries |
| "Passwords are encrypted on the wire, so least privilege isn't needed." | TLS never replaces authorization |
| "Managed NoSQL needs no HTTPS identity checks." | SDKs must still authenticate endpoints |
| "Certs can rotate across all nodes simultaneously." | Account for quorum and availability |

---

## 50. NoSQL TLS Implementation and Operations Checklist

- [ ] Inventoried all data paths: app, node, admin, CDC, backup.
- [ ] All sensitive transit paths run TLS per policy.
- [ ] Plaintext fallbacks and downgrades are blocked.
- [ ] TLS versions and cipher suites comply with organizational standards.
- [ ] Server certificates carry SANs matching all DNS/IP endpoints.
- [ ] Clients perform chain validation and hostname/IP verification.
- [ ] Negative tests exist for trusted CA with wrong hostname.
- [ ] Negative tests exist for untrusted CAs and expired certs.
- [ ] Clients send proper SNI to gateways/proxies per design.
- [ ] Discovery and redirect nodes are verified per endpoint.
- [ ] Database credentials are sent only after TLS identity verification.
- [ ] mTLS client identities are issued individually where needed.
- [ ] DB roles/ACLs enforce least privilege.
- [ ] Keystore private keys are protected and absent from images/Git.
- [ ] Truststores hold only approved trust anchors.
- [ ] No trust-all or `invalidHostNameAllowed(true)` in production.
- [ ] Node-to-node TLS is configured and tested independently.
- [ ] Proxy termination and backend hops have explicit policies.
- [ ] DR and standby endpoints carry valid certificates too.
- [ ] Certificate inventory tracks leaf, intermediate, root, and client certs.
- [ ] Certificate expiry alerts match cert lifetimes.
- [ ] Root/intermediate CA rotation uses an overlap protocol.
- [ ] Client/server reload behavior is verified.
- [ ] Reconnect storms are guarded with backoff, jitter, and pooling.
- [ ] Revocation and compromised-key procedures are defined.
- [ ] Clock synchronization is monitored.
- [ ] Logs and diagnostics never leak passwords or private keys.
- [ ] TLS handshake metrics are separated from database query latency.
- [ ] Incident runbooks fix certs, trust, or DNS rather than disabling verification.
- [ ] Staging tests cover failover, rotation, wrong SAN, and wrong CA.
- [ ] Production rollbacks never lower security guarantees.
- [ ] Security reviews are updated after driver, JDK, or topology changes.

---

## 51. Summary

**TLS in NoSQL is not just an encryption toggle.** It is a contract authenticating and protecting every connection data crosses. A TLS channel is trustworthy only when the application verifies the **exact right peer** within the right trust boundary.

Core takeaways:

1. **Encryption, certificate trust, hostname verification, and authorization are four separate layers**; missing any single layer opens vulnerabilities.
2. **Server identity must match SANs** for the real hostnames/IPs clients connect to, including after topology discovery and failover.
3. **Never skip identity checks** merely because a cert was signed by a trusted CA or because traffic stays on an internal network.
4. **mTLS authenticates clients at the TLS layer**, while database roles and tenant authorization still require independent controls.
5. **App-to-node and node-to-node TLS must be evaluated independently**; proxies and service meshes add trust boundaries rather than guaranteeing end-to-end security automatically.
6. **Truststores and keystores serve distinct roles**; protect private keys and govern CAs with issuance and rotation policies.
7. **JDK and driver behaviors vary**; an `SSLContext` alone does not prove MongoDB, Cassandra, or Redis drivers enabled endpoint identification.
8. **Certificate rotation requires trust overlap, canaries, and failover testing**, not just copying new cert files.
9. **Diagnose and fix TLS handshake failures at their root**; never enable trust-all or plaintext fallback.
10. **Measure connection churn and handshake rates alongside query p99**, never disabling security controls as a performance tuning trick.

**Principle to remember: "Encrypting the wire is not enough; the application must also know which exact server it is encrypting data for. In distributed NoSQL, that must hold across every Java–node, node–node, and proxy connection—even as cluster topology changes."**
