# Authentication, TLS, and Secrets Management in Application Configuration

A Java 21 service connects to a NoSQL database over an internal network. In development, a developer only needs a host, port, and test password. In production, everything becomes more demanding: connections may cross load balancers and regions; the database requires TLS; the application account may access only certain collections/tables; passwords or tokens may rotate while connection pools stay open; server certificates may expire; and the secret management system may be temporarily unreachable.

A seemingly minor shortcut—such as **disabling hostname verification to fix a TLS error**, **putting passwords in `application.yml`**, or **logging the raw connection URI**—can turn connection configuration into a severe security vulnerability. Conversely, tightening configuration the wrong way can prevent the app from starting, cause continuous pool reconnects, or turn a certificate rotation into a full-service outage.

This lesson in **NoSQL Database → Java Integration** focuses on three layers that must be designed together:

1. **Authentication and authorization:** proving who the application is and restricting which resources it may read or write.
2. **TLS and server identity verification:** protecting data in transit and preventing the client from connecting to a rogue server.
3. **Secrets management in application configuration:** fetching, using, refreshing, and revoking passwords, tokens, and private keys without leaking them via Git, logs, environment variables, CI/CD, or memory diagnostics.

The material moves from threat modeling to Java JSSE, truststores/keystores, mTLS, MongoDB/Cassandra/Redis/DynamoDB, Spring Boot, secret stores, credential/certificate rotation, operations, and practice exercises.

> **Principle:** **TLS does not replace authentication; authentication does not replace authorization; a secret manager does not automatically ensure the application uses secrets safely.** You must audit the entire path: runtime identity → secret retrieval → TLS handshake → database authentication → least-privilege command execution → logging and operations.

> **Scope:** Code snippets target Java 21 and common library generations. Specific driver and cloud-service APIs/configs may differ by version. Hostnames, secret paths, accounts, and credentials in examples are fictional placeholders, not real access details.

## 1. What Does a Secure NoSQL Connection Protect?

An application request may traverse:

~~~~mermaid
flowchart LR
    USER["Caller"] --> API["Java service"]
    API --> IDENT["Runtime identity"]
    IDENT --> SECRET["Secret manager / IAM"]
    API --> TLS["TLS: verify server"]
    TLS --> AUTH["Database authentication"]
    AUTH --> RBAC["Database authorization"]
    RBAC --> DATA[("NoSQL data")]
    API --> OBS["Logs / metrics / traces"]
~~~~

A secure connection must protect:
- **Confidentiality:** outsiders cannot read data or credentials in transit.
- **Integrity:** messages cannot be altered by an untrusted intermediary.
- **Server authenticity:** the client is certain it is talking to the intended database endpoint.
- **Client identity:** the server knows which service principal is connecting.
- **Least privilege:** the service holds only the permissions needed on the resources needed.
- **Secret confidentiality:** passwords, tokens, and private keys are never exposed via files, Git, images, shell history, URIs, logs, or debugging.
- **Availability:** certificate/secret rotation and network blips do not knock all instances offline.
- **Auditability:** you know which principal performed which action without printing secrets or excess sensitive data.

### 1.1. A Mini Threat Model

| Risk source | Attack or failure mode | Impact |
| --- | --- | --- |
| Network interceptor | Sniffing unencrypted connections | Data, password, and token exposure |
| DNS/route poisoning | Client connects to a rogue server | Credential theft, data tampering |
| Secrets in Git | Exposed repository or build artifact | Unauthorized database access |
| Over-privileged account | Compromised app runs with root/admin rights | Widespread data destruction |
| Logs/APM | Printing connection URIs or Authorization headers | Long-lived secret exposure in log stores |
| Container images | Baking passwords into image layers | Anyone pulling the image gets credentials |
| TLS misconfiguration | Trust-all or disabled hostname verification | MITM despite encryption |
| Expired certificate | Simultaneous handshake failures | Outage on reconnect/restart |
| Misordered rotation | Revoking old credentials before apps switch | Connection/auth failures |
| Multi-tenant data access | Query missing `tenantId` filter or overly broad RBAC | Cross-tenant data leak |
| Secret-store outage | Runtime fetches secrets on every request | Cascading failure |
| Compromised workload identity | Attacker calls secret store using service identity | Authorized secret theft |

No single checkbox mitigates every risk above.

## 2. Distinguishing Authentication, Authorization, and Encryption

Three concepts are frequently confused:

| Concept | Question answered | Examples |
| --- | --- | --- |
| **Authentication (AuthN)** | Who is the application? | Username/password, mTLS client cert, IAM signed request |
| **Authorization (AuthZ)** | What is the application allowed to do? | Read `Orders` collection, update assigned key prefix, cannot drop database |
| **Transport encryption (TLS)** | Who can read or tamper with data in transit? | TLS protecting TCP/HTTP connections |
| **Server identity verification** | Is this truly the intended server? | Trusted CA chain + hostname/SAN match |
| **Secret management** | How are auth credentials fetched and protected? | Secret manager, workload identity, rotation |
| **Encryption at rest** | How is data protected on disk/snapshots? | KMS-backed storage encryption |

### 2.1. TLS Does Not Grant Write Permissions

A client can complete a spotless TLS handshake with the database and still receive:

~~~~text
Authentication failed
~~~~

or:

~~~~text
Permission denied: dropCollection
~~~~

This is normal:
- TLS verifies the server and protects the channel.
- AuthN identifies the principal.
- AuthZ checks whether that principal is permitted to run the operation.

### 2.2. Even the Right Password Still Needs TLS

If a client sends username/password over an unencrypted link, an on-path attacker can capture the password. Some protocols use challenge-response flows that avoid sending plaintext passwords, yet **TLS is still required to protect transport, metadata, and business data** per policy.

### 2.3. TLS Differs from Encryption at Rest

TLS protects data **in transit**. Snapshots, WALs, backups, disks, or logs can still expose data without encryption at rest and access controls.

### 2.4. Database RBAC Does Not Automatically Protect Tenants

A service principal may have read access to the entire `Orders` collection. If the application forgets to filter by `tenantId`, it can return another tenant's data.

You need two layers:
- Database-level least privilege.
- Application-level authorization for tenant, user, and action.
- Where the engine supports row/item-level IAM conditions or policies, evaluate them as well, without assuming they replace business authorization checks.

## 3. Common Authentication Methods in NoSQL

### 3.1. Username/Password

Mechanisms such as:
- SCRAM or password mechanisms in MongoDB.
- SASL/username-password per driver and database.
- Redis ACL username/password.
- Basic auth over HTTPS on certain search/data services.

Notes:
- Must use a mechanism supported and configured identically on the server.
- Passwords must come from a secure source, never hardcoded.
- Principals need least privilege.
- Never share a root/admin account for application traffic.
- Never print passwords in exceptions, URIs, or logs.
- Secret rotation may require replacing connection pools.

### 3.2. Client Certificates / mTLS

In **mutual TLS**, not only does the client verify the server, the server also requires the client to present a certificate and prove possession of its private key.

This can serve as:
- Part of database/proxy authentication.
- Workload identity.
- Network admission control.

However:
- The server must map the certificate identity to specific principals/roles.
- A valid certificate does not automatically grant access to every table.
- The private key must be protected like a secret.
- Certificates and keys require rotation and revocation.
- Another DB authentication mechanism may still be needed depending on the system.

### 3.3. IAM / Cloud-Native Identity

A managed NoSQL service may use:
- An IAM role / service account bound to the workload.
- Short-lived credentials from an identity provider.
- Signed requests (e.g., AWS SigV4).
- Time-limited token authentication.
- Federated/workload identity.

Advantages:
- Eliminates long-lived static database passwords inside the app.
- Centralized permission management.
- Finite credential/token lifetimes.
- Auditing tied to the service principal.

Requirements:
- Trustworthy workload identity.
- Least-privilege policies.
- Refreshing credentials before expiration.
- Never logging temporary access keys or session tokens.
- A plan for identity service or metadata endpoint failures.

### 3.4. Do Not Assume Bearer Tokens Are Inherently Safer Than Passwords

A stolen bearer token can still be replayed until expiration or revocation, depending on the mechanism. You still need TLS, narrow scopes, short expiration, secure storage/rotation, and auditing.

### 3.5. Choosing Methods by Deployment

| Environment | Common preferred direction | What to verify |
| --- | --- | --- |
| Cloud-managed NoSQL | Native IAM/workload identity where supported | Permissions, token refresh, network |
| Self-hosted MongoDB | SCRAM/X.509 depending on config | Auth database, roles, TLS |
| Self-managed Cassandra | Auth provider + TLS per server | Credentials, DC, hostname validation |
| Managed Redis | ACL/token + TLS | User roles, command/key permissions |
| Search/HTTP endpoint | HTTPS + API auth/IAM | Signed requests, endpoint validation |
| Kubernetes workload | Service account federation/secret mount | RBAC, volume permissions, reload |
| Local dev | Test principal and test CA | Never carry insecure flags into prod |

There is no single authentication mechanism shared across every NoSQL engine.

## 4. How Does TLS Protect a Connection?

When a Java client uses TLS, the handshake typically proceeds as:
1. Client and server negotiate TLS version and cipher suites.
2. Server presents its certificate chain.
3. Client verifies whether the certificate is trusted.
4. Client verifies the endpoint identity against hostname/SAN.
5. Both sides establish session keys.
6. Application traffic is encrypted and integrity-protected.
7. For mTLS, the client also presents its certificate and proves private-key ownership.

~~~~mermaid
sequenceDiagram
    participant J as Java client
    participant D as NoSQL endpoint
    J->>D: ClientHello + supported TLS settings
    D-->>J: ServerHello + certificate chain
    Note over J: Verify CA chain, validity, hostname/SAN
    J->>D: Key exchange / Finished
    D-->>J: Finished
    Note over J,D: Encrypted application traffic
    J->>D: Database authentication
    D-->>J: Authenticated principal / auth error
~~~~

This is a conceptual summary; exact handshake messages differ between TLS 1.2 and TLS 1.3.

### 4.1. Three Critical Certificate Checks

- **Chain of trust:** the server certificate chains to a CA/root trusted by the client.
- **Validity and usage:** valid dates, key usage, and applicable validation constraints.
- **Endpoint identity:** the hostname the client actually connects to matches an identity in the Subject Alternative Name (SAN) per TLS stack rules.

A valid chain with a mismatched hostname **is not enough**.

### 4.2. SAN, Hostname, and DNS

Certificate SANs:

~~~~text
DNS: nosql.service.internal
DNS: db-replica-1.service.internal
~~~~

Client connecting to:

~~~~text
nosql.service.internal
~~~~

can verify successfully if the chain and policy match. If the client connects directly to an IP:

~~~~text
10.20.1.15
~~~~

while the cert only has DNS SANs, hostname validation fails. **Never disable validation to bypass the error**; use the proper hostname or issue a certificate with the matching IP SAN.

### 4.3. SNI

Server Name Indication lets the client send the target hostname during the TLS handshake, useful for gateways/load balancers hosting multiple certificates. SNI **does not replace hostname verification**; both the target name and certificate must match.

### 4.4. TLS Protocol Versions

In practice, prefer:
- TLS 1.3 where supported by both sides and policy.
- TLS 1.2 securely configured where required for compatibility.
- Avoid legacy protocols and weak cipher suites.

Do not hardcode TLS 1.3 exclusively if a supported environment only offers TLS 1.2; equally, never downgrade to plaintext or disable cert checks to "fix" incompatibility.

### 4.5. TLS May Terminate at a Proxy

An architecture:

~~~~text
Java app --TLS--> proxy --TLS?--> database
~~~~

If a proxy terminates TLS, verify:
- Is Java validating the **proxy's** certificate or the database's?
- Is the proxy → database hop encrypted and authenticated?
- Is the proxy authorized to see plaintext data?
- How are identity and authorization forwarded?
- Do audit logs record the end principal or a shared service account?

**TLS on one hop does not automatically protect the full end-to-end path** if the next hop is plaintext.

## 5. Truststore, Keystore, and `SSLContext` in Java

### 5.1. Truststore

A **truststore** holds the certificates/CAs that the client trusts when verifying servers. It is not the place to store database passwords.

A truststore may use:
- The JDK's default trust anchors.
- An enterprise private CA.
- A separately managed set of root/intermediate certificates.

Only import CAs **verified** over a trusted channel. Never blindly download a certificate from an unknown endpoint and trust it.

### 5.2. Keystore

A **keystore** may contain:
- Client certificate.
- Client private key.
- Associated certificate chain.

In mTLS, the keystore/`KeyManager` provides the client's identity.

**Private keys are sensitive secrets**; enforce stricter filesystem permissions than on a truststore holding only public CAs.

### 5.3. PKCS#12

PKCS#12 (`.p12`/`.pfx`) is widely supported in Java for password-protected storage of certificates and private keys. A file may contain:
- Only public trusted certificates.
- Or a client private key plus certificate chain.

Sensitivity depends on **contents**, not merely the `.p12` extension.

### 5.4. JSSE

Java Secure Socket Extension (JSSE) provides:
- `SSLContext`.
- `TrustManagerFactory`.
- `KeyManagerFactory`.
- `KeyStore`.
- `SSLSocket`/`SSLEngine`.
- `SSLParameters`.

NoSQL drivers generally construct TLS connections internally; prefer driver-supported config/`SSLContext` hooks rather than opening raw sockets in production.

### 5.5. JVM-Level TLS Config vs Application-Specific Config

You can configure a truststore JVM-wide via system properties, or pass an `SSLContext` to a specific client. When connecting to multiple database endpoints with distinct CAs or identities, a **per-client `SSLContext`** maintains cleaner boundaries.

Do not let a global JVM truststore change accidentally break unrelated HTTPS calls.

## 6. Java 21: Loading a PKCS#12 Truststore and Building an `SSLContext`

Example using a **custom truststore** to verify the server. This code does not use trust-all.

~~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;

public final class ClientTls {
    private ClientTls() {}

    public static SSLContext fromTrustStore(
            Path trustStorePath,
            char[] storePassword
    ) throws Exception {
        Objects.requireNonNull(trustStorePath);
        Objects.requireNonNull(storePassword);

        char[] localPassword = storePassword.clone();
        try {
            KeyStore trustStore = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(trustStorePath)) {
                trustStore.load(in, localPassword);
            }

            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm()
            );
            tmf.init(trustStore);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(null, tmf.getTrustManagers(), new SecureRandom());
            return context;
        } finally {
            Arrays.fill(localPassword, '\0');
        }
    }
}
~~~~

### 6.1. What Does This Code Guarantee?

- Uses trust managers initialized from the supplied truststore.
- Does not bypass certificate chain validation.
- Does not hardcode root CAs or passwords in code.
- Closes the `InputStream`.
- Clears the `localPassword` copy after use.

### 6.2. What Does This Code Not Guarantee?

**An `SSLContext` alone does not prove hostname verification is enabled** when handed to an arbitrary library. Ensure the driver/TLS engine enables endpoint identification.

Additionally:
- Does not enforce minimum TLS version or cipher suites by itself.
- Does not automatically reload the truststore on certificate rotation.
- Does not supply a client certificate for mTLS.
- Does not clear the original password array held by the caller.
- Does not prevent temporary copies in the heap or SDK.
- Does not prove the imported CA is the right one.
- Does not handle secret-store outages.

**Constructing an `SSLContext` does not mean production TLS is fully configured.**

### 6.3. Default Truststore vs Custom Truststore

If a custom truststore contains only an enterprise CA, public HTTPS endpoints chained to other root CAs will not be trusted if they share the same context. Conversely, using global default roots when only a private CA should be trusted widens trust anchors beyond intent.

Select the truststore per **endpoint and trust policy**.

## 7. Java: Checking Hostname Verification on Raw `SSLSocket`

Applications should not hand-roll NoSQL protocols over `SSLSocket`, yet the snippet below highlights a commonly missed detail: **endpoint identification**.

~~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

public final class TlsProbe {
    private TlsProbe() {}

    public static void handshake(
            SSLContext context,
            String hostname,
            int port
    ) throws Exception {
        try (SSLSocket socket = (SSLSocket)
                context.getSocketFactory().createSocket(hostname, port)) {

            SSLParameters params = socket.getSSLParameters();

            // Enable endpoint identity verification.
            params.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(params);

            socket.setSoTimeout(5_000);
            socket.startHandshake();
        }
    }
}
~~~~

Points to remember:
- A passing TLS handshake **does not prove database authentication succeeds**.
- On raw `SSLSocket`, explicitly enable endpoint identification.
- NoSQL drivers typically handle this internally; do not stack an extra probe before every request.
- A TLS endpoint may require a client certificate, so a probe without mTLS can legitimately fail.
- `"HTTPS"` is JSSE's endpoint identification algorithm name; real configuration depends on the protocol and driver.

### 7.1. Disabling Hostname Verification Is a Design Flaw

An inherently dangerous configuration:

~~~~text
verifyHostname=false
trustAllCertificates=true
allowInvalidCertificates=true
~~~~

Even with an encrypted channel, the client can trust a rogue server. Never use equivalent flags in production.

### 7.2. Verify the Exact Connected Hostname

If a proxy/load balancer is named `db.company.internal` while a backend certificate is issued for `replica.internal`, fix the design:
- Issue certificates matching the endpoint clients connect to.
- Configure DNS and SNI properly.
- Clarify TLS termination and re-encryption.
- Align trust domains.

Never work around it by connecting via IP or disabling hostname checks.

## 8. Java: Configuring mTLS with Client Certificates

When a database or proxy requires mutual TLS, the client needs a **truststore** to verify the server and an **identity keystore** to prove client identity.

~~~~java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

public final class MutualTlsContext {
    private MutualTlsContext() {}

    public static SSLContext create(
            Path trustStoreFile,
            char[] trustStorePassword,
            Path identityStoreFile,
            char[] identityStorePassword
    ) throws Exception {
        char[] trustPass = trustStorePassword.clone();
        char[] keyPass = identityStorePassword.clone();

        try {
            KeyStore trust = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(trustStoreFile)) {
                trust.load(in, trustPass);
            }

            KeyStore identity = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(identityStoreFile)) {
                identity.load(in, keyPass);
            }

            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm()
            );
            tmf.init(trust);

            KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm()
            );
            kmf.init(identity, keyPass);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(
                    kmf.getKeyManagers(),
                    tmf.getTrustManagers(),
                    new SecureRandom()
            );
            return context;
        } finally {
            Arrays.fill(trustPass, '\0');
            Arrays.fill(keyPass, '\0');
        }
    }
}
~~~~

### 8.1. Two Independent Checks

- **Client → server:** verifies the server certificate chain and SAN.
- **Server → client:** verifies the client certificate chain and identity per server policy.

Both directions must be configured properly. The server accepting any cert signed by a shared CA is insufficient unless it maps the identity to specific roles per policy.

### 8.2. Keystore Passwords and Private Keys

- A PKCS#12 file holding a private key must have strict filesystem permissions.
- Never bake identity stores into public or container images when runtime provisioning is available.
- Rotate client certificates before expiry.
- Constrain certificate usage, scope, and lifetime.
- If a private key leaks, revoke and rotate per trust policy—do not merely change the keystore password.

### 8.3. Mutual TLS and Connection Pools

Replacing a `.p12` file on disk does not make open connections or an existing `SSLContext` adopt the new certificate automatically. Typically you must:
- Build a new `SSLContext`/client.
- Warm the new pool.
- Drain and close the old pool.
- Monitor handshake/auth failures during cutover.
- Maintain an overlap window between old and new certs if PKI policy allows.

Never restart all pods simultaneously right after changing a CA before verifying every side is compatible.

## 9. Certificate Chains, CAs, and Root Rotation

A typical chain:

~~~~text
Trusted Root CA
      |
Intermediate CA
      |
Server certificate (SAN=db.internal.example)
~~~~

The client receives the leaf + intermediate chain from the server; the truststore holds the root or policy-approved trust anchor.

### 9.1. Missing Intermediate

If the server sends an incomplete chain or the truststore lacks a required trust anchor, Java throws path-building errors.

Never work around this with trust-all. Inspect the chain presented by the server and the CAs trusted by the client.

### 9.2. Expired Certificates

An expired cert causes TLS handshakes to fail on:
- Process restarts.
- New pool connections opening.
- Network reconnects.
- Server endpoint switches.

Existing connections may stay alive briefly, making failures appear delayed and uneven across instances.

### 9.3. CA Rotation Requires Overlap

A safe approach:
1. Add the **new CA** to clients' trust bundles while keeping the old CA during the transition window per policy.
2. Verify all clients have received the updated bundle and can reconnect.
3. Switch servers to certificates signed by the new CA.
4. Observe handshakes and auth across all client pools and regions.
5. After the grace period, remove the old CA and revoke as planned.

Never switch servers to a new CA **before** the majority of clients trust it, unless an emergency mandates otherwise.

### 9.4. Certificate Pinning

Pinning narrows trust in certain threat models, yet:
- Very easily causes outages during cert/key rotation.
- Requires backup pins and a rotation plan.
- Does not replace hostname verification.
- Should not hardcode a single leaf certificate in apps with frequent cert rotation.

Using proper PKI/CA trust policies is the standard baseline; use pinning only when specifically required and operationally supported.

## 10. Application Configuration: Separating Public Settings from Secrets

A configuration file can store **non-secret** settings:

~~~~yaml
nosql:
  engine: mongodb
  endpoints:
    - db1.internal.example:27017
    - db2.internal.example:27017
  database: order_service
  auth:
    mechanism: scram-sha-256
    usernameSource: workload-config
    passwordSecretRef: prod/order-service/mongo
  tls:
    required: true
    hostnameVerification: true
    trustStorePath: /run/secrets/nosql/truststore.p12
  pool:
    maxSize: 40
    connectionTimeoutMillis: 3000
    socketTimeoutMillis: 5000
~~~~

This is an **illustrative schema**, not an `application.yml` recognized verbatim by any framework.

**No real password appears** in the example. `passwordSecretRef` is a **logical reference** to the secret, not the secret value itself.

### 10.1. Which Values Can Still Be Sensitive?

- Internal hostnames/IPs and topology may be organizationally sensitive.
- Secret paths can reveal environment/application naming.
- Usernames can aid enumeration/attacks even when not treated as strict secrets.
- Public CA certificates are generally non-secret; private keys are always secrets.
- A truststore password may guard public certs rather than keys, yet still should not be logged.

Follow your organization's data classification instead of assuming anything "not a password" is safe to publish.

### 10.2. Separating Environments

Environments:
- Local development.
- CI/test.
- Staging.
- Production.

Should have:
- Distinct principals.
- Distinct secrets.
- Distinct quotas and permissions.
- Appropriate trust anchors.
- Distinct endpoints.
- No fallback from production to development secrets.

A severe bug occurs when a production app **falls back to default dev credentials** when the secret manager fails.

### 10.3. Configuration Must Fail Closed

If `tls.required=true` yet the application cannot load the truststore:
- **Fail startup** or mark the instance not ready with a controlled error.
- Never silently drop to plaintext.
- Never disable certificate verification.
- Never fall back to hardcoded root credentials.

If `passwordSecretRef` is missing:
- Never try `"admin/admin"`.
- Never log the full `secretRef` alongside credentials.
- Report a generic configuration error code and health signal.

## 11. Where Should Secrets Be Stored?

Common options:

| Source | Pros | Risks / conditions |
| --- | --- | --- |
| Hardcoded in Java | No security advantages | Leaks via Git/artifacts; very hard to rotate |
| Plaintext in `application.yml` | Easy setup | Leaks into Git/images/logs; unsuitable for prod |
| Environment variables | Simple deployment | Exposed via process introspection, crash dumps, debug, deployment metadata |
| Mounted secret files | Controllable filesystem permissions and rotation | Protect volumes, symlink updates, and reloads |
| Secret manager API | Centralized ACL, audit, versioning, rotation | Needs runtime identity, caching, and outage policy |
| Short-lived workload credentials | Minimizes static secrets | Requires refresh, IAM, and solid identity trust |
| Java keystore / PKCS#12 | Suits TLS keys/certs | Files, keys, and passwords still require protection |
| Kubernetes `Secret` | Cluster distribution mechanism | Base64 is not encryption; etcd encryption/RBAC/volume policy matter |
| HSM/KMS-backed key operations | Can avoid exporting private keys to process memory | Depends on driver/protocol support, latency/cost, policy |

### 11.1. A Secret Manager Does Not Eliminate Bootstrap Identity

The application still needs a way to **authenticate to the secret manager**:
- Cloud workload identity.
- Kubernetes service account federation.
- VM instance roles.
- An appropriate Vault auth method.
- A securely operated token/identity issuer.

Never solve this by hardcoding a **secret-manager master token** inside the application.

### 11.2. Secret Managers Need Least Privilege

If `order-service` needs:

~~~~text
prod/order-service/mongodb/readonly
prod/order-service/mongodb/readwrite
~~~~

it must not also have permission to read:
- Payment provider secrets.
- Database root credentials.
- Other tenants' secrets.
- Staging secrets if unnecessary.

A service principal should only read **the exact secret refs it uses**.

### 11.3. Caching and Outages

If a service calls the secret manager on **every database query**:
- Latency rises.
- Load on the secret provider spikes.
- A secret-store outage cascades to every request.

A typical strategy:
- Fetch secrets at startup.
- Cache within a policy-approved scope and TTL.
- Proactively refresh/rotate.
- Apply backoff and circuit breakers toward the secret provider.
- Do not retain revoked credentials indefinitely.
- Fail closed when required identity cannot be verified.

TTL and refresh semantics depend on secret type: **static password rotation** differs from **short-lived STS tokens**.

## 12. Java: Interface for a Secret Source

Decouple secret retrieval from connection configuration:

~~~~java
public interface SecretProvider {
    SecretValue fetch(String secretRef) throws Exception;
}

public interface SecretValue extends AutoCloseable {
    String username();

    // Temporary copy owned by caller; must be cleared after use.
    char[] copyPassword();

    String versionId();

    @Override
    void close();
}
~~~~

Implementations can read from:
- A cloud secret manager SDK.
- Vault.
- Permission-restricted mounted files.
- A local test fixture used only in tests.

### 12.1. Why Not Return Passwords in `toString`?

If a Java record holds a password or an object prints all fields automatically:
- Logs/debug output can capture secrets.
- Exception formatting can expose them.
- IDE debuggers render them.

A secret holder should:
- Never print passwords in `toString()`.
- Expose controlled accessors.
- Zero out clearable buffers on `close()`.
- Never enter tracing baggage.
- Never serialize to JSON.

### 12.2. `char[]` Is Not Magic

Java `char[]` can be cleared with `Arrays.fill`, which helps bound copies controlled by application code. However:
- Some drivers accept `String` and create immutable heap copies.
- Secret manager SDKs may retain `String` instances.
- TLS/JDK/drivers maintain internal buffers.
- Heap dumps can capture sensitive data.
- GC does not guarantee immediate erasure of all copies.

Minimize lifetimes/copies, lock down heap-dump access, never log secrets, and prefer workload identity wherever possible.

### 12.3. Do Not Fetch a New Secret on Every Retry

A DB operation failing over the network should not hammer the secret store repeatedly for the same password. **DB operation retries** and **credential refresh** are separate lifecycles.

Only refresh credentials when:
- A token approaches expiration.
- Secret version changes.
- Relevant auth failure signals occur.
- A rotation watcher/schedule triggers.

Never turn a transient DB timeout into a secret-store traffic storm.

## 13. Spring Boot: Organizing Secure Configuration

In Spring Boot, separate:
- Non-secret properties in `application.yml`.
- Secrets from a secret store, mounted file, or environment per deployment.
- A bean constructing the NoSQL client with `SSLContext`.
- Readiness checks and connection pool management.

Illustrative configuration properties record:

~~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "nosql")
public record NoSqlProperties(
        String engine,
        String database,
        String endpoint,
        String passwordSecretRef,
        boolean tlsRequired,
        String trustStorePath,
        int poolMaxSize
) {}
~~~~

Corresponding YAML snippet:

~~~~yaml
nosql:
  engine: mongodb
  database: order_service
  endpoint: db.internal.example:27017
  password-secret-ref: prod/order-service/mongo
  tls-required: true
  trust-store-path: /run/secrets/nosql/truststore.p12
  pool-max-size: 40
~~~~

For binding to work, register configuration properties per your Spring Boot version, add validation, and build the client bean accordingly. This example demonstrates **separation of responsibilities**, not a complete application.

### 13.1. Startup Validation

The application should reject configurations where:
- Environment is production yet TLS is disabled.
- Endpoint is blank.
- `SecretRef` is blank.
- Required truststore path does not exist.
- Pool size is invalid.
- Auth mechanism is unsupported.
- Username/password comes from an unintended fallback.

Never log the entire `Properties` object if it holds secret values.

### 13.2. Spring Actuator and Debug Endpoints

Audit:
- Which endpoints and config dumps are exposed.
- Whether secrets are injected into environment/property sources.
- Whether sanitization/redaction covers custom property names.
- Whether driver or HTTP client `DEBUG`/`TRACE` logging prints headers or URIs.
- Whether traces include URIs with userinfo.

Never expose public config-dump endpoints just to debug production.

### 13.3. Profiles Are Not Secret Isolation

Spring profiles select configuration per environment. Still:
- `application-prod.yml` in Git must never contain passwords.
- A wrong profile can point a prod app at a staging DB or vice versa.
- Runtime secret access permissions must block cross-environment reads.
- Secret-store ACLs and network policies must be independent of profile names.

## 14. MongoDB Java Driver: SCRAM + TLS

An example fetching credentials from a secret source and configuring TLS, illustrating the MongoDB Java sync driver.

~~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

import javax.net.ssl.SSLContext;
import java.util.Arrays;

public final class MongoClientFactory {
    private MongoClientFactory() {}

    public static MongoClient connect(
            String username,
            char[] password,
            SSLContext trustedTlsContext
    ) {
        char[] localPassword = password.clone();
        try {
            ConnectionString address = new ConnectionString(
                    "mongodb://db1.internal.example:27017,"
                    + "db2.internal.example:27017/"
                    + "?replicaSet=rs0"
            );

            MongoCredential credential =
                    MongoCredential.createScramSha256Credential(
                            username,
                            "admin",
                            localPassword
                    );

            MongoClientSettings settings = MongoClientSettings.builder()
                    .applyConnectionString(address)
                    .credential(credential)
                    .applyToSslSettings(ssl -> ssl
                            .enabled(true)
                            .invalidHostNameAllowed(false)
                            .context(trustedTlsContext))
                    .build();

            return MongoClients.create(settings);
        } finally {
            Arrays.fill(localPassword, '\0');
        }
    }

    public static void main(String[] args) throws Exception {
        // Illustrates flow only; username, secret, and SSLContext
        // must come from a valid runtime config / secret provider.
        //
        // try (MongoClient client = connect(user, pass, context)) {
        //     client.getDatabase("order_service")
        //           .runCommand(new Document("ping", 1));
        // }
    }
}
~~~~

### 14.1. Key Takeaways

- Connection URI contains no password.
- Credential is configured separately.
- TLS is enabled and **`invalidHostNameAllowed=false`**.
- The trust context contains the proper CA.
- Authentication database `"admin"` is illustrative; match your system's user/auth source.
- The account holds only roles needed for `order_service`.
- The client should be reused/pooled globally rather than created per request.

### 14.2. Caveat on `char[]` Lifecycle

The code clears `localPassword` after building settings, yet the driver retains internal credential material to authenticate new connections. Do not assume every copy of the password in the JVM has been erased.

The caller must manage the original password buffer, secret lease/version, and `MongoClient` lifecycle.

### 14.3. Avoid Userinfo in URIs Whenever Possible

Risky example:

~~~~text
mongodb://username:password@db.internal.example:27017/app
~~~~

The URI can be printed in:
- Connection logs.
- Exceptions.
- Metrics/traces.
- Diagnostic dumps.
- Error reports.
- Command-line process arguments.

If an SDK requires credentials in the URI, enforce strict redaction/escaping and never log the raw URI anywhere. Separating secrets from the URI is always preferable where supported by the driver.

### 14.4. Auth Source and Privileges

A MongoDB user may authenticate against one authentication database while holding roles on another. Do not assume the connection path database and `authSource` are identical.

### 14.5. Server Certificates Across a Replica Set

If driver discovery fails over from `db1` to `db2`:
- Every reachable replica host must present a certificate matching its endpoint name.
- Client truststores must trust every replica's chain per policy.
- A cert valid only for `db1` causes intermittent TLS failures when the driver connects to `db2`.

Test TLS across **topology changes and replica failover**, not only by pinging the seed node.

## 15. Cassandra Java Driver: Authentication, Local DC, and TLS

For supported Java Driver 4.x configurations, conceptually:

~~~~java
import com.datastax.oss.driver.api.core.CqlSession;

import javax.net.ssl.SSLContext;
import java.net.InetSocketAddress;

public final class CassandraClientFactory {
    private CassandraClientFactory() {}

    public static CqlSession connect(
            String username,
            String password,
            SSLContext tlsContext
    ) {
        return CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                        "cassandra-1.internal.example", 9042))
                .withLocalDatacenter("dc1")
                .withAuthCredentials(username, password)
                .withSslContext(tlsContext)
                .build();
    }
}
~~~~

### 15.1. Additional Checks Required

- Server-required auth provider / SASL mechanism.
- Local DC matching cluster topology.
- Whether the driver enables hostname validation in its SSL engine factory.
- Matching SANs across all contact points and advertised node addresses.
- Keyspace/table roles matching least privilege.
- Connection pool reconnect and secret rotation behavior.
- Correct TLS port so it never accidentally connects over plaintext.

This sample does not force every SSL engine to enforce endpoint verification; verify against your **exact driver and version**.

### 15.2. Drivers Accepting `String` Passwords

In this sample API, the password is a `String`. Unlike `char[]`, a `String` cannot be zeroed out. Therefore:
- Fetch secrets at runtime and minimize lifetime and copies.
- Never log sessions or configs.
- Restrict heap-dump access.
- Rotate according to client/session lifecycle.
- Prefer stronger auth mechanisms where supported by the deployment.

### 15.3. Scoped Roles

An order service should not hold permission to create/drop keyspaces, alter cluster configuration, or touch unrelated tables just to SELECT/INSERT/UPDATE business tables.

## 16. Redis Java and ACL/TLS

Redis can use:
- TLS endpoints (where supported by server/deployment).
- ACL usernames/passwords.
- Network access controls.
- Command and key-pattern restrictions.

Example using Lettuce APIs per version:

~~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;

public final class RedisConnectionFactory {
    private RedisConnectionFactory() {}

    public static RedisClient client(
            String username,
            char[] password
    ) {
        RedisURI uri = RedisURI.builder()
                .withHost("redis.internal.example")
                .withPort(6380)
                .withSsl(true)
                .withAuthentication(username, password)
                .build();

        return RedisClient.create(uri);
    }
}
~~~~

### 16.1. Things to Watch

- Port `6380` here is **not a universal mandatory default for every Redis TLS deployment**.
- `withSsl(true)` alone does not guarantee strict hostname/trust verification across every connector/version.
- Never leak passwords through formatted/logged Redis URIs.
- Username/password must have ACLs restricting commands and key patterns.
- Redis Cluster discovery/redirects must preserve TLS and auth.
- Stateful connections and client resources must close/shut down per lifecycle.

### 16.2. ACLs Do Not Replace Tenant Checks

If Redis holds:

~~~~text
tenant:T-42:booking:B-901
tenant:T-77:booking:B-902
~~~~

a principal allowed across all prefixes can still read cross-tenant if the app constructs the wrong key. Enforce tenant-scoped authorization in the application and narrow key policies where possible.

### 16.3. Cache vs Source of Truth

A Redis cache should not store unencrypted passwords for other DBs or act as the authority for financial or permission decisions. If Redis is an application's system of record, define explicit persistence, replication, failover, and auth semantics.

## 17. DynamoDB Java: IAM Instead of Static Database Passwords

With AWS SDK for Java v2, DynamoDB uses HTTPS and IAM-authenticated signed requests—never static DB usernames/passwords like MongoDB.

~~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClientFactory {
    private DynamoClientFactory() {}

    public static DynamoDbClient create() {
        return DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();
    }
}
~~~~

### 17.1. Where Does `DefaultCredentialsProvider` Find Credentials?

The provider chain resolves from environment, profiles, or workload identity per SDK/config. In production ensure:
- The intended IAM role/identity is used.
- No static access keys accidentally override the role.
- Access keys and session tokens are never logged.
- The SDK refreshes short-lived credentials per contract.
- IAM policies follow least privilege.
- No plaintext custom endpoints are hardcoded.

### 17.2. SigV4 Differs from TLS

Signed requests authenticate the caller/request per cloud API rules. TLS still protects the transport channel and verifies the endpoint. Both must be configured properly.

### 17.3. IAM Permissions

An application only needing `GetItem`, `Query`, `PutItem`/`UpdateItem` on specific tables should not hold `CreateTable`, `DeleteTable`, or account-admin permissions.

IAM condition keys can narrow scope to specific resources or leading keys in some cases, yet behavior must be verified against the API and schema; never treat assumed IAM policies as a substitute for tenant checks in Java services.

### 17.4. Rotation of Short-Lived Credentials

Never cache a set of temporary credentials inside a custom singleton for days past expiration. Use the SDK's refreshing provider and guard against clock skew, expiration, and credential-fetch errors.

## 18. Neo4j, OpenSearch, and HBase: Same Principles, Different Protocols

### 18.1. Neo4j

This graph database has its own Java driver and URI schemes/TLS policies:
- Use a URI scheme that validates server certificates properly.
- Avoid modes accepting unverified or self-signed certificates in production without an explicit trust policy.
- Load credentials from a secret source.
- Scope roles to database/query privileges.
- Verify certificates across all cluster endpoints during routing.

### 18.2. OpenSearch/Elasticsearch

Java clients can use HTTPS with:
- Basic auth.
- API keys/tokens.
- IAM request signing on supported managed services.
- Custom truststores/mTLS if required by the deployment.

Never disable hostname verification; never log `Authorization` headers; restrict search/index roles and request budgets. A search index is not the transactional authority for other business domains.

### 18.3. HBase

HBase may involve Kerberos, TLS on relevant transports, and infrastructure-managed service credentials/keytabs. Never assume from MongoDB URIs that every NoSQL engine uses a single password/TLS port pattern.

Keytabs and private credentials must be securely distributed and protected at runtime; user/ACL/namespace policies should restrict allowed operations.

## 19. Database Permission Management: Least Privilege

Illustrative matrix:

| Principal | Read orders | Write orders | Manage indexes | Read payment secrets | Admin/drop database |
| --- | --- | --- | --- | --- | --- |
| `order-api-readonly` | Yes | No | No | No | No |
| `order-api-writer` | Yes | Scoped yes | No | No | No |
| `order-migration-job` | Yes | Yes | Temporarily granted | No | Minimum needed |
| `analytics-reader` | Read projection | No source writes | No | No | No |
| `db-admin-breakglass` | Per task | Per task | Yes | Not by default | Controlled and audited |

### 19.1. Separate Application and Migration Principals

A 24/7 service does not need `DROP TABLE`, `CREATE USER`, or cluster-configuration permissions. For migrations:
- Use a separate principal/job.
- Grant time-bounded permissions if supported.
- Require approval and auditing.
- Never distribute admin credentials to all service pods.

### 19.2. Least Privilege Is More Than a Role Name

A role named `readwrite` might still cover an entire database. Audit:
- Databases/keyspaces/collections.
- Operations.
- Resources.
- Row/key patterns if supported by the engine.
- Regions/endpoints.
- Account/environment boundaries.

### 19.3. Multi-Tenancy

An application account shared across tenants requires:
- End-user authentication and authorization at the API layer.
- `tenantId` derived from a trusted auth context.
- Tenant guards on every query and write.
- Never trusting client-supplied `tenantId` alone.
- Auditing for cross-tenant admin operations.
- Cross-tenant isolation cases in integration tests.

Database authentication does not authenticate the end tenant.

## 20. Kubernetes: Secrets via Secret Objects, Volumes, or Workload Identity

### 20.1. Kubernetes `Secret` Does Not Mean Complete Automatic Encryption

Values in manifests are base64-encoded:
- Base64 is encoding, **not encryption**.
- Committing a manifest with real secrets to Git still leaks them.
- Enforce etcd encryption at rest, RBAC, auditing, and namespace policies.
- Never grant `get`/`list` on all Secrets to every pod or service account.

### 20.2. Environment Variables

Pros:
- Easy for many SDKs to read.
- Widely supported across platforms.

Cons:
- Can appear in process environments, config dumps, and debug output.
- Rotation generally does not update a running process's environment.
- Easy to leak accidentally when logging environment state.
- Can leak via CI/deployment metadata.

Never print the entire environment when debugging auth failures.

### 20.3. Mounted Files

Runtime example:

~~~~text
/run/secrets/nosql/password
/run/secrets/nosql/client-identity.p12
/run/secrets/nosql/truststore.p12
~~~~

Pros:
- Allows filesystem permissions.
- Secret controllers/CSI drivers can update files.
- Keeps secrets out of container images.

Cons:
- Apps/drivers may not reload automatically when files change.
- Symlink replacement and atomic mount updates have specific semantics.
- File ownership and permissions must be right.
- Private keys must never be world-readable.
- Crash dumps and backups may capture file contents.

### 20.4. Service Account Identity

A service account can federate into IAM/Vault auth:
- Avoids static database secrets inside pods where DB/cloud supports it.
- Grants workloads short-lived tokens/roles.
- Scopes permissions by namespace and service.
- Must protect token audience, expiration, and pod identity.

Never share one broad service account across all microservices.

### 20.5. Secret Rotation in Kubernetes

When a mounted secret file updates:
- The Java process must detect the version/fingerprint change.
- Create a new client/`SSLContext` if the driver does not hot-reload.
- Warm the new client.
- Drain the old pool.
- Never restart all pods at once without a canary.
- Liveness/readiness must reflect real connectivity without endless reconnect loops.

## 21. Safe Password Rotation

Credential rotation needs a strategy that avoids downtime.

### 21.1. When the Database Allows Two Concurrent Credentials

A workflow:
1. **Create:** create secret/credential B with identical least-privilege rights.
2. **Distribute:** store secret version B in the secret manager and authorize the app to read B.
3. **Roll:** canary instances build a new connection pool using B.
4. **Verify:** run safe read/write checks with B without risky side effects.
5. **Expand:** roll all instances over to B.
6. **Drain:** close connections still using A per policy.
7. **Revoke:** revoke A once confirmed no valid clients rely on A.
8. **Audit:** verify attempts with A drop to zero; update incident/runbook notes.

### 21.2. If Only One Password Is Active at a Time

Some systems forbid A and B simultaneously on one account. In that case:
- Create a separate account B instead of mutating password A in place.
- Or schedule a coordinated maintenance/cutover window.
- Canary and prepare rollback where feasible.
- Never assume a "password update" propagates atomically across all app instances simultaneously.

### 21.3. Rotation and Connection Pools

An existing connection authenticated with A can remain alive after A is rotated; new connections using A will fail. You may observe:
- Requests succeeding for a while.
- Newly restarted pods failing.
- Pool replacements failing after idle timeout.
- Instances running with mixed secret versions.

Monitor **authentication failures, new-connection success, secret version coverage, and pool churn**.

### 21.4. Rollback Plan

If B fails:
- If A is still valid, you can revert to A by switching secret version/routing per policy.
- If A was already revoked, simple rollback may be impossible.
- If A is suspected compromised, **never roll back to the compromised credential** for convenience; follow incident response instead.

## 22. Rotation for mTLS Certificates and CA Bundles

### 22.1. Server Certificate Rotation

If under the same CA and SANs:
- Clients generally need no truststore changes.
- Still verify expiry, chain completeness, and fresh handshakes.
- Clients must not pin a single leaf cert without a rotation mechanism.

### 22.2. Client Certificate Rotation

If mTLS identity changes:
- Server must trust the new CA/identity.
- Principal mapping and roles must be preserved/updated.
- Java must load the updated keystore.
- Pools must establish new connections.
- Old private keys must be revoked/destroyed per policy.

### 22.3. CA Rotation

Typical sequence:
1. Client trust bundles include old + new CAs during transition.
2. New server/client certificates are issued.
3. Canary connects using the new certificate.
4. Roll out across all instances.
5. Remove/revoke the old CA after the grace period.
6. Test failover/reconnect across every replica and region.

### 22.4. Expiry Monitoring

Configure staged pre-expiry alerts for:
- Server certificates.
- Intermediate CAs.
- Client certificates.
- Short-lived credentials/tokens.
- Truststore versions and rotation-job health.

Never wait until `TLSHandshakeException` hits thousands of requests before renewing.

## 23. Controlling Secret Leakage Across the Full Lifecycle

### 23.1. Source Code and Git

Never commit:
- Real passwords in `application.yml`.
- Java string constants holding secrets.
- Private keys/keystores.
- Test fixtures containing production passwords.
- Shell scripts with tokens.
- Notebooks, screenshots, or sample API calls containing credentials.

If a secret was ever committed:
- Treat it as potentially compromised.
- **Revoke/rotate** the secret.
- Audit Git history, CI logs, caches, and forks per policy.
- Deleting the file in a later commit does not make it safe.

### 23.2. CI/CD

Pipelines:
- Never echo secrets.
- Never pass passwords via command-line flags visible in process lists or logs.
- Use short-lived identities to fetch secrets only when needed.
- Restrict production secrets to authorized jobs only.
- Prevent untrusted/forked PR code from accessing secrets.
- Masking does not replace exfiltration controls.
- Never upload build artifacts containing generated configs with passwords.

### 23.3. Container Images

Never:

~~~~dockerfile
FROM eclipse-temurin:21-jre
ENV DB_PASSWORD=real-password
COPY app.jar /app/app.jar
~~~~

This snippet is an **anti-pattern**, not deployment guidance. Secrets in image configs or layers can be extracted even if a later layer unsets `ENV`.

Use runtime secrets or workload identity instead. Container images should remain environment-agnostic with respect to credentials.

### 23.4. Logs, Metrics, and Traces

Never log:
- `Authorization` headers.
- Full DB connection URIs containing userinfo.
- JWTs/bearer tokens.
- Access keys/session tokens.
- Private keys.
- Raw secret-provider responses.
- Password characters or credential `toString()` outputs.
- Queries containing unnecessary PII.

Log only:
- Approved logical secret version IDs.
- Error categories (`TLS_CHAIN`, `HOSTNAME_MISMATCH`, `AUTH_FAILED`, ...).
- Endpoint aliases, regions/cells.
- Connection attempt/handshake latency.
- Request/trace IDs.

### 23.5. Heap Dumps and Debugging

JVM heap dumps can contain Strings, buffers, and token fragments:
- Restrict who can capture or read dumps.
- Never upload dumps to public support tickets.
- Use encrypted storage with strict retention.
- Redact before sharing where feasible.
- Ensure profiling/APM agents do not capture secrets.

### 23.6. Error Pages

An exception exposing:
- DB hostname.
- Auth mechanism.
- Username.
- Full URI.
- Internal stack trace.

helps attackers. Public APIs should return sanitized error codes; keep detailed diagnostics inside restricted logging systems.

## 24. Secret Access and Config Security as a Supply Chain

A production runtime retrieves secrets via:

~~~~text
CI builds artifact
    -> deployment manifest selects service identity
    -> runtime authenticates to secret store
    -> secret provider returns version B
    -> client builds TLS + auth config
    -> DB verifies principal and applies roles
~~~~

Each step has a trust boundary:
- CI release permissions must be tightly scoped.
- Artifacts must hold zero secrets.
- Deployment identities must match their environment.
- Secret-store ACLs must be exact.
- Database roles must not be overly broad.
- NoSQL clients must never downgrade TLS.
- Logs/monitoring must never leak sensitive material.

### 24.1. IaC and Policy as Code

Verify in deployment reviews:
- TLS is required.
- Auth is enabled.
- `SecretRef` does not cross test/prod boundaries.
- No plaintext env passwords exist in public YAML.
- Database principals lack admin roles.
- Network ingress is not wider than needed.
- Secret-store read policies are resource-scoped.
- Rotation and expiry alerts exist.

These checks are **supplementary security controls**, not replacements for integration tests.

### 24.2. Zero Trust Is Not Just a Slogan

Even when all nodes sit inside a VPC:
- Internal networks can suffer lateral movement.
- Service accounts can be compromised.
- DNS can be misconfigured.
- A single pod can be breached.

Never disable TLS or auth just because an endpoint uses a private IP.

## 25. Configuration Lifecycle: Startup, Readiness, and Refresh

### 25.1. Startup

A flow:

~~~~mermaid
flowchart TD
    LOAD["Load non-secret config"] --> VALID["Validate TLS/auth policy"]
    VALID --> ID["Resolve workload identity"]
    ID --> SECRET["Fetch secret version"]
    SECRET --> TRUST["Build SSLContext"]
    TRUST --> DB["Construct NoSQL client"]
    DB --> CONNECT["Connect/authenticate"]
    CONNECT --> READY{"Operationally ready?"}
    READY -->|Yes| SERVE["Serve traffic"]
    READY -->|No| FAIL["Not-ready / controlled failure"]
~~~~

### 25.2. Readiness vs Liveness

- **Liveness:** is the process running and free of deadlocks?
- **Readiness:** can this instance serve requests under current contracts?

If DB auth is broken:
- Mark not-ready so new traffic stops arriving.
- Avoid tight infinite restart loops hammering auth endpoints.
- Emit clear logs and alerts.
- Never print passwords to debug.

### 25.3. Refreshing Credentials

When the provider reports version B:
- Load secret B.
- Construct and validate client B.
- Shift traffic in a controlled manner.
- Close/drain client A.
- Clear old buffers within managed scope.
- Alert on prolonged secret-version drift.

If the provider is unreachable:
- Never fall back to a default password.
- Continue using credential A while still valid and permitted by policy.
- Enforce deadlines, grace periods, and expiry alerts.
- Fail closed once authentication can no longer be guaranteed.

### 25.4. Connection Pools and Secret Versions

A pool may hold live connections authenticated with an older principal/version. Do not look only at secret-provider fetch success; monitor **new-connection authentication**.

### 25.5. Never Create a Connection Per Request

`MongoClient`, `CqlSession`, `RedisClient`, and `DynamoDbClient` must be managed over appropriate lifecycles instead of created and closed on every query. Excessive TLS handshakes and auth requests:
- Spike CPU and latency.
- Trigger connection storms.
- Strain identity providers.
- Complicate rotation observability.

## 26. Timeouts, Retries, and Authentication Failures

Not every connection error should be retried identically.

| Error | Retry? | Action |
| --- | --- | --- |
| Transient TCP connection refused | Bounded | Check network/endpoint health |
| TLS handshake timeout | Bounded if transient suspected | Measure RTT/server overload |
| Expired certificate | Do not blindly retry | Rotate certificate |
| Hostname mismatch | Do not blindly retry | Fix DNS/cert/SAN |
| PKIX path building failed | Do not blindly retry | Fix trust chain |
| Invalid username/password | Do not loop-retry | Check secret version/auth source |
| Forbidden / permission denied | Do not retry identically | Fix role or query logic |
| Short-lived token expired | Refresh via provider | Do not hold static tokens |
| Throttling / overload | Backoff + jitter / budget | Shed load |
| DB quorum unavailable | Backoff / bounded retries | Never silently weaken consistency |
| Credential manager unavailable | Bounded retry + cache policy | Never fetch secrets per request |
| Commit ACK lost | Outcome UNKNOWN | Idempotency / reconciliation |

### 26.1. Auth Failures Can Stem from Secret Rotation, Not an Attacker

If a few pods still hold A while others have moved to B:
- New connections with A fail after revocation.
- Existing connections may keep working briefly.
- Logs show errors clustered by pod/version.
- Readiness may flap.

Correlate errors with secret-version rollouts and credential retirement.

### 26.2. Never Retry Authentication Across Arbitrary Fallback Accounts

An anti-pattern:

~~~~text
try service-user
if fails -> try admin
if fails -> try root
~~~~

This creates a privilege-escalation path and severe risk. Configure only the authorized principal, fail clearly, and investigate.

### 26.3. Do Not Confuse Transport Timeouts with Commit Status

Once TLS and auth succeed, a write can commit before the response is lost. **`SocketTimeoutException` does not prove rollback.** Retry using the same logical `operationId` per idempotency contracts rather than creating a new order or payment.

## 27. Diagnosing TLS by Symptom—Never Disable Checks

### 27.1. PKIX Path Building Failed

Usually points to a trust-chain issue:
- CA missing from truststore.
- Server sending an incomplete intermediate chain.
- Client loading a truststore from the wrong environment.
- Certificate chain violating policy.

Remediation:
1. Identify the exact connected endpoint.
2. Inspect the chain served by that endpoint.
3. Compare against the loaded truststore.
4. Verify the CA via a trusted channel.
5. Reissue or fix the chain/truststore.
6. Retest the handshake with hostname verification enabled.

### 27.2. No Subject Alternative DNS Name Matching

The host dialed by the client does not match the certificate SAN:
- New DNS alias not yet added to the certificate.
- Connecting by IP when the cert only carries DNS SANs.
- Driver discovering a replica whose hostname differs from the seed endpoint.
- Proxy serving a certificate for a different virtual host.

Fix the hostname, certificate, or proxy—never disable endpoint identification.

### 27.3. Certificate Expired / Not Yet Valid

Possible causes:
- Certificate actually expired.
- Server or client clock skew.
- Delayed certificate rollout.
- Expired intermediate CA.

Verify system clocks and reissue certificates with a valid chain.

### 27.4. Unsupported Protocol / Cipher Suites

Client and server may share no overlapping TLS versions or ciphers. Align security policies and supported runtimes; never downgrade to weak TLS or plaintext.

### 27.5. Handshake Succeeds, Yet Auth Fails

TLS is working, but:
- Wrong username/password.
- Wrong auth DB/source.
- Expired token.
- Client cert identity not mapped to a role.
- Mechanism mismatch with server.
- Locked/disabled account.

Do not swap truststores when the failure is AuthN.

### 27.6. Auth Succeeds, Yet Operation Is Forbidden

The role does not permit the operation:
- Check role and resource grants.
- Confirm whether the service truly needs that permission.
- Fix the query or grant least privilege via approval.
- Never switch to root to hide the error.

## 28. Safe TLS Diagnostic Tools

### 28.1. OpenSSL `s_client`

In environments with OpenSSL, an illustrative probe:

~~~~bash
openssl s_client \
  -connect db.internal.example:27017 \
  -servername db.internal.example \
  -verify_hostname db.internal.example \
  -verify_return_error
~~~~

Notes:
- Tests only TLS against that endpoint.
- Does not perform database authentication.
- Does not prove every replica in the cluster holds valid certs.
- If the server requires mTLS, probing without a client cert will legitimately fail.
- Results depend on OpenSSL's CA trust path, which may **differ from the JDK truststore**.
- Never pass private keys or passwords on the command line where shell history or process lists can expose them.
- Use appropriate timeouts and authorized network access.

### 28.2. `keytool` Inspection

Inspect certificates and truststores with `keytool` per JDK guidance; avoid printing private keys, and supply passwords via interactive prompts or secret stores rather than visible CLI arguments.

Conceptual example:

~~~~bash
keytool -list -v -storetype PKCS12 -keystore truststore.p12
~~~~

Certificate metadata output may expose internal hostnames; handle accordingly.

### 28.3. JSSE Debug

Java offers TLS handshake debug flags, which print extensive metadata and internal details. Enable them only:
- In authorized diagnostic environments.
- For brief windows.
- With protected log storage.
- With proper redaction and retention.
- Never printing secrets or `Authorization` headers.

### 28.4. Test the Real Application Path

When a Java driver discovers and switches to other nodes, probing only the seed host is insufficient. Test:
- Initial connection.
- Authentication.
- Permitted reads and writes.
- Failover/reconnect.
- Rotation.
- Regional/replica endpoints.

## 29. Observability for Connections and Secret Lifecycles

| Metric | Meaning |
| --- | --- |
| TLS handshake successes/failures | Rate of valid TLS handshakes |
| TLS error category | Hostname, chain, expiry, protocol, timeout |
| Certificate days-to-expiry | Proactive rotation trigger |
| Auth failure rate | Secret drift, disabled user, or attack |
| Authorization denies | Role mismatch with business operations |
| Secret fetch failures | Secret-provider health |
| Secret version age/distribution | Pods lingering on older versions |
| Credential refresh latency | Whether tokens/certs refresh on time |
| Connection pool active/idle/waiting | Connection pressure |
| Pool new-connection success | New auth working post-rotation |
| Connection churn | Reconnect storms |
| Readiness failures | Instances ineligible to serve traffic |
| Region/replica mismatch | Cert errors isolated to specific endpoints |
| Retry amplification | Auth/TLS errors triggering retry storms |
| Audit unexpected principal | Wrong identity in use |
| Tenant access violations | Cross-tenant authorization breaches |

### 29.1. Never Put Secrets in Metric Labels

Never use passwords, tokens, full connection URIs, or sensitive raw secret paths as metric labels. Labels should include:
- Service.
- Environment.
- Region/cell.
- Driver error category.
- Rotation phase.
- Non-sensitive secret version alias if permitted.

High-cardinality `operationId`/`requestId` values belong in controlled traces and logs.

### 29.2. Alert on Expiry Before Incidents Happen

Combine alerts for:
- Certificates nearing expiration.
- Secret-provider rotation failures.
- Prolonged fraction of pods on old credentials.
- New-connection auth errors after rollouts.
- Certificate mismatches isolated to one replica.

Never wait for mass liveness failures.

## 30. Security Testing for Connections

A test suite needs both **positive paths** and **negative paths**.

### 30.1. Positive Tests

- Valid cert, trusted CA chain, matching SAN.
- Valid username/token/cert.
- Read/write operations within assigned role.
- Connection pool reconnects after failover.
- Secret version B rolls out while A remains valid.
- mTLS client cert identity maps to the right principal.
- Zero secrets in logs or metrics.
- All configured replicas present valid SANs/CAs.

### 30.2. Negative Tests

| Test | Action | Expected result |
| --- | --- | --- |
| Wrong CA | Client loads different truststore | TLS fails |
| Hostname mismatch | Client uses hostname absent from SAN | TLS fails |
| Expired server cert | Use expired cert in test | TLS fails |
| Missing client cert | Server enforces mTLS | TLS/auth fails |
| Wrong client cert | Cert has wrong identity/CA | Rejected |
| Wrong password | Bad credential | Auth fails, no fallback |
| Revoked role | Principal loses read/write rights | Permission denied |
| Plaintext endpoint | Server lacks TLS | App fails, no downgrade |
| Secret unavailable at startup | Provider unreachable | Controlled startup failure |
| Invalid rotated secret B | Canary B auth fails | Keep A, raise alert |
| Old secret revoked | Pod on A opens new connection | Rejected; rollout catches it |
| Secret leaked via URI log | Exception debug path | Test fails if marker leaks |
| Tenant ID tampering | Client alters `tenantId` | Unauthorized |
| Token expired | Short-lived identity expires | Refresh or fail, never stale-reuse |
| Wrong replica certificate | Driver fails over to wrong SAN | Clear TLS failure |
| Network partition | One region unreachable | Bounded retries, no auth/TLS downgrade |
| Unknown commit | ACK lost after write | Retry with same `operationId` |

### 30.3. Test Dedicated CAs—Never Enable Insecure Mode

In integration tests:
- Generate a test CA and certs with SANs for test service hostnames.
- Verify the truststore genuinely trusts the test CA.
- Add negative tests for wrong hostnames.
- Never put trust-all into shared helpers where it could accidentally reach production.

### 30.4. Fuzz Logs and Error Paths

Inject a harmless dummy secret marker into test configs and trigger:
- Startup errors.
- TLS errors.
- Auth denials.
- Driver exceptions.
- Health endpoints.
- Debug serialization.
- Trace exports.

Verify the marker **never appears** in logs or artifacts. A dummy marker is never a production secret.

## 31. Responding to a Credential Leak

If a password or token is discovered in Git or logs:
1. **Assess scope:** which secret, principal, environment, and time window.
2. **Containment:** restrict access and network paths where possible without destroying evidence.
3. **Rotate/revoke:** assume the credential is compromised; never just delete the log line.
4. **Audit:** inspect access logs for unusual queries or privilege usage.
5. **Deploy:** provision a fresh credential via the secret manager.
6. **Verify:** canary auth succeeds; old credential no longer works.
7. **Cleanup:** enforce redaction/retention policies across logs, artifacts, and repo history.
8. **Prevent recurrence:** secret scanning, code review, log redaction, and policy tests.

### 31.1. Never Paste Secrets into Tickets

Incident channels often have wide readership. Never paste passwords or tokens as proof. Share:
- Logical secret name/version.
- Non-reusable hash/fingerprint.
- Timestamp and scope.
- Error category.

### 31.2. Rotation Alone Is Insufficient If the Principal Was Over-Privileged

If an attacker used an admin account:
- Audit data, roles, backups, and configs for tampering.
- Check for persistence or backdoor users.
- Reconcile data integrity.
- Enforce least privilege post-incident.

## 32. Runbook for Mass TLS/Auth Failures

### Step 1 — Scope the Outage

- One service or many?
- One region/replica or the whole cluster?
- New pods or existing pods?
- Initial connects or reconnects?
- Did it follow a specific cert or secret rollout?

### Step 2 — Identify the Failing Layer

~~~~text
DNS / TCP
   -> TLS handshake
      -> Server certificate validation
         -> Client authentication
            -> Authorization
               -> Query/transaction
~~~~

Never fix the wrong layer. Do not "fix" auth failure by disabling TLS; do not "fix" hostname mismatch by changing passwords.

### Step 3 — Inspect Non-Secret Metadata

- Hostname/SAN.
- Cert chain and expiry.
- Truststore version.
- Driver/JDK versions.
- Secret version alias.
- Principal-to-role mapping.
- Network policies.
- Pool connection creation timestamps.

### Step 4 — Protect Production

- Never enable trust-all or `invalidHostNameAllowed`.
- Never fall back to admin credentials.
- Never log passwords while debugging.
- Roll back config changes if safe and the prior credential is uncompromised.
- Preserve capacity with canary/staged rollouts.
- Curb reconnect/retry storms.

### Step 5 — Recover at the Right Layer

- Fix DNS/cert/SAN/trust chain for TLS errors.
- Fix secret version/auth source for AuthN errors.
- Fix roles or queries for AuthZ errors.
- Provide overlapping trust bundles for CA rotations.
- Build and warm new pools.
- Drain old pools.
- Verify API reads/writes meet contracts.

### Step 6 — Verify Recovery

- Fresh handshakes succeed across all replicas.
- Auth succeeds on the new secret version.
- Permission tests confirm no over-privilege.
- p99, timeouts, and pool waits return to baseline.
- Zero secrets in logs.
- Revoke old credentials once safe per plan.
- Conduct postmortem and refine expiry/rotation alerts.

## 33. Common Misconceptions

1. **"Enabling TLS means the server authenticates the client."** One-way TLS only verifies the server when configured properly.
2. **"TLS handshake success means DB permissions are right."** AuthN and AuthZ are separate layers.
3. **"A strong password eliminates the need for TLS."** Data and credentials still need transport protection.
4. **"Internal VPC traffic cannot be sniffed."** VPCs and clusters still carry lateral risk.
5. **"Encryption proves we connected to the right endpoint."** You must verify SAN/hostname.
6. **"Trust-all just ignores cert warnings and stays safe."** It enables MITM attacks.
7. **"Disabling hostname checks for a few days is harmless."** It is a live vulnerability.
8. **"A SAN for `db1` covers every replica."** Drivers may connect to `db2`.
9. **"Using an IP instead of DNS fixes TLS."** IP SANs may not be present.
10. **"SNI replaces hostname verification."** They serve different purposes.
11. **"A custom `SSLContext` automatically enables hostname checks."** Depends on driver/engine configuration.
12. **"Truststore and keystore are the same."** Trust anchors differ from client private keys.
13. **"Every `.p12` file is a secret."** It may hold only public CAs; private keys are the sensitive part.
14. **"Base64 in a Kubernetes `Secret` is encryption."** It is not.
15. **"Putting passwords in env vars is completely safe."** Process, debug, and log risks remain.
16. **"Deleting an env var in a later container layer erases a baked secret."** Image history and earlier layers still expose it.
17. **"A secret manager removes bootstrap auth."** Workloads still need an initial identity.
18. **"Using a secret manager means the app needs no DB RBAC."** Least privilege is still mandatory.
19. **"Fetching from the secret manager on every query is safer."** Creates a latency and availability bottleneck.
20. **"`char[]` erases every password copy in memory."** Drivers and the heap can hold `String` copies.
21. **"Replacing the truststore file reloads open connections automatically."** Usually requires creating a new client/context.
22. **"Password rotation does not affect active pools."** New connections may fail auth.
23. **"Revoking A right after creating B is always safe."** Pods may still be using A.
24. **"Rolling back to a compromised credential is acceptable."** Compromise risk persists.
25. **"One live leaf certificate is enough without a chain."** PKI validation needs the chain and trust anchor.
26. **"A trusted-CA cert works for any hostname."** SAN matching is still mandatory.
27. **"On TLS failure, retry forever."** Expired or mismatched certs do not heal themselves.
28. **"On auth failure, fall back to admin/root."** Creates privilege escalation.
29. **"A `SecretRef` isn't a password, so it can be public everywhere."** It may expose sensitive internal metadata.
30. **"Spring profiles strictly isolate production from staging."** Real identities and policies must enforce separation.
31. **"Actuator automatically redacts every custom secret property."** You must test sanitization.
32. **"One `readwrite` principal for the whole DB is least privilege."** Often far too broad.
33. **"DB auth already protects end-user tenants."** Applications must enforce tenant scoping.
34. **"IAM tokens eliminate TLS."** Request signing/auth differs from transport security.
35. **"DynamoDB works like MongoDB username/password."** IAM uses a different model.
36. **"Every NoSQL Java client shares the same TLS flags."** Drivers and configs vary.
37. **"TLS terminating at a proxy means the DB hop is encrypted too."** Verify re-encryption explicitly.
38. **"Opening a new connection per request is safer."** Causes handshake and auth storms.
39. **"Socket timeout means the DB write rolled back."** The commit may already have succeeded.
40. **"HTTP 200 from `/health` proves every replica cert is valid."** Test failover and discovery.
41. **"Only monitor server certs, not client certs."** mTLS client certs expire too.
42. **"Pinning a single leaf cert makes rotation easier."** It can trigger outages.
43. **"Removing a secret from Git HEAD cleans up the leak."** History and artifacts may still retain it.
44. **"Internal logs need no redaction."** Logs are often shared and retained long-term.
45. **"Heap dumps are not secret artifacts."** They can contain credentials.
46. **"Which secret version each pod uses doesn't matter."** Version drift breaks rotations.
47. **"Using the migration/admin role for the main app is fine."** Violates least privilege.
48. **"If a TLS cert is missing, fall back to plaintext."** Always fail closed.
49. **"If the secret store fails, fall back to a default password."** Never.
50. **"A passing connection test is enough."** You need negative tests, rotation drills, permission checks, and failover tests.

## 34. Practice Lab: Securing Java NoSQL Configuration

A SaaS booking platform uses:
- Java 21 and Spring Boot.
- MongoDB as the system of record for `Orders` and `Reservations`.
- Redis as a cache.
- DynamoDB for a managed AWS pipeline.
- Three environments: `dev`, `staging`, `prod`.
- Services running in Kubernetes.
- Production MongoDB with TLS and SCRAM.
- Redis ACL + TLS.
- AWS workload identity for DynamoDB.
- Internal certificates with annual CA rotation.
- Periodic database password rotation.
- Clients capable of reconnecting after failover.
- Strict tenant data isolation.

### Part A — Threat Model

List at least 10 points where credentials could leak or server identity could be subverted:
- Git.
- Container images.
- CI logs.
- Process env.
- JVM debug.
- URI logging.
- Heap dumps.
- Mounted keystores.
- DNS/SAN mismatches.
- Proxy TLS termination.
- Secret-store ACLs.
- Compromised service accounts.

For each point, state both preventive and detective controls.

### Part B — AuthN/AuthZ/TLS

Explain:
1. What does TLS server authentication prove?
2. What does SCRAM authentication prove?
3. What do MongoDB roles restrict?
4. What does the Java application's `tenantId` guard enforce?
5. If both TLS and SCRAM pass yet a query leaks cross-tenant data, which layer holds the bug?

### Part C — JSSE

Write an `SSLContext` loader for a custom PKCS#12 truststore. Answer:
- How does `TrustManagerFactory` differ from `KeyManagerFactory`?
- Why must hostname verification still be enabled?
- What is dangerous if a driver uses an `SSLContext` with endpoint identification disabled?
- Why is a truststore containing verified CAs safer than trust-all?
- For mTLS, how are the client certificate and key added?

### Part D — Config

Design a production configuration:
- Includes endpoint, database, TLS required, and `secretRef`.
- Contains no plaintext passwords.
- Uses environment-specific identities.
- Enforces fail-closed validation.
- Specifies pool timeouts and max connections.
- Never logs configs containing secrets.

Explain why source YAML should hold **secret references**, never secret values.

### Part E — MongoDB

Write a factory accepting username, `char[]` password, and `SSLContext`:
- Builds `MongoCredential`.
- Enables TLS.
- Enables hostname validation.
- Keeps passwords out of the URI.
- Uses proper pool/client lifecycles.
- Uses a role restricted to reading/writing only required collections.

If the driver fails over from `db1` to `db2` and `db2`'s cert has the wrong SAN, what is the expected behavior?

### Part F — Redis

Configure an ACL principal:
- Permitted only to `GET`/`SET` on the service's key prefix.
- Denied `FLUSHALL`/`CONFIG`.
- Connects over TLS.
- Never shares the Redis admin password.
- Enforces tenant scope in Java.

Why does a tenant prefix in keys **not automatically** guarantee authorization?

### Part G — DynamoDB

Using `DefaultCredentialsProvider`:
- Where should workload identity be provisioned?
- Why should AWS keys never be hardcoded?
- What are the minimum required permissions?
- When temporary credentials expire, how does refresh work?
- How do TLS and SigV4 protect different layers?

### Part H — Rotation

Describe the state machine:

~~~~text
A_ACTIVE
  -> B_CREATED
  -> B_CANARY_VALIDATED
  -> B_ROLLED_OUT
  -> A_DRAINED
  -> A_REVOKED
~~~~

At each stage define:
- Secret version.
- Connection pool version.
- Rollback/cutover criteria.
- Auth failure metrics.
- Never rolling back to a compromised credential.

### Part I — Certificate Rotation

Suppose the old CA expires in 30 days:
1. How is the old + new trust bundle distributed?
2. When do servers switch leaf certs?
3. How do you verify SAN/chain/expiry across all replicas?
4. Do mTLS client certs need rotation too?
5. When is the old CA removed?
6. How do you handle a pod that has not picked up the new trust bundle?

### Part J — Negative Integration Tests

Build a table of scenarios and expected results:
1. Wrong CA.
2. Wrong hostname.
3. Expired cert.
4. Missing client cert.
5. Invalid password.
6. Forbidden query.
7. Staging app using prod `secretRef`.
8. Plaintext downgrade attempt.
9. Secret manager unavailable.
10. Invalid rotated secret B.
11. Replica failover to a wrong cert.
12. Logging full connection URI.
13. Cross-tenant query.
14. Expired short-lived IAM credentials.

### Part K — Incident Response

An engineer accidentally logged a MongoDB URI containing the production password for 20 minutes:
- Containment steps?
- How to rotate/revoke?
- How to audit logs/artifacts/history?
- How to audit abnormal privileges or queries?
- Why is deleting only recent logs insufficient?
- How to detect this earlier next time?

### Part L — Design Critique

A colleague proposes:

> "The database is inside a VPC so we don't need TLS. If TLS errors occur, allow invalid certificates. Put the Mongo password in `application-prod.yml` for simplicity, and have Redis use the default unrestricted user. When rotating passwords, just change the value in the secret manager; every Java client will auto-refresh. If startup fails, fall back to the admin password."

Critique this across:
- Network/MITM risks.
- Chain/SAN/hostname verification.
- Least privilege and blast radius.
- Secret distribution/CI/Git risks.
- Connection pool lifecycle.
- Fail-closed and rotation stages.
- Tenant authorization and auditing.
- Negative tests and monitoring.

### Solution Guide

A solid design:
- Gives every service its **own identity**, fetching secrets via workload identity/secret manager as needed.
- Grants database principals **least privilege**, avoiding standing admin accounts.
- Enforces TLS everywhere in production with **chain + hostname/SAN verification** (and mTLS if required).
- Provisions PKCS#12 truststores/keystores at runtime with tight permissions, never hardcoding private keys.
- Stores endpoints, trust paths, and `secretRef` in config—never passwords.
- Manages client/pool lifecycles and executes **rotations** with canary, rollout, drain, and revoke stages.
- Never falls back to plaintext, invalid certs, or admin credentials.
- Tracks TLS/auth/secret metrics, expiry alerts, log redaction, and negative/failure test cases.
- Enforces tenant scoping and business authorization in the application layer.

## 35. Production Readiness Checklist

1. **Have AuthN, AuthZ, TLS, and encryption at rest been clearly separated?**
2. **Does a threat model cover network, config, logs, and workload identity?**
3. **Is TLS mandatory on every production connection to NoSQL?**
4. **Do clients verify both the CA chain and hostname/SAN?**
5. **Are trust-all and `invalidHostNameAllowed` disabled in prod?**
6. **Are server certs valid across every discovered replica and endpoint?**
7. **Do truststores contain only policy-approved CAs?**
8. **Are mTLS keystores and private keys properly protected if used?**
9. **Is there an overlap-capable cert/CA rotation process?**
10. **Are certificate and token expiry alerts configured?**
11. **Does the app use a dedicated principal instead of root/admin?**
12. **Are roles scoped strictly to required databases, tables/collections, and operations?**
13. **Does the application enforce tenant authorization and query scoping?**
14. **Are secrets absent from Git, container images, plaintext configs, and sample code?**
15. **Does the runtime fetch secrets via proper identity and ACLs?**
16. **Are secret-manager calls avoided on every individual query?**
17. **Do secret caches, TTLs, refreshes, and revocations follow clear policies?**
18. **Are connection pools refreshed cleanly after credential rotation?**
19. **Does credential rotation follow create, canary, rollout, drain, and revoke?**
20. **Is rolling back to suspected-compromised credentials forbidden?**
21. **Does startup fail closed if TLS, auth, or secrets are missing?**
22. **Are plaintext downgrades and default passwords prohibited?**
23. **Are URIs with userinfo, headers, passwords, tokens, and private keys scrubbed from logs?**
24. **Have Spring Actuator/debug/config endpoints been audited for redaction?**
25. **Are heap dumps and diagnostics restricted by access control and retention?**
26. **Do CI/CD and IaC enforce secret scanning and policy checks?**
27. **Have wrong CA, wrong hostname, expired cert, and missing mTLS cert been tested?**
28. **Have invalid password, permission denied, and cross-tenant access been tested?**
29. **Have secret-manager outages and live-traffic rotations been tested?**
30. **Have replica failover, reconnect, and TLS discovery been tested?**
31. **Are TLS handshakes, auth, authorization, timeouts, and `UNKNOWN` commits distinguished?**
32. **Are retries bounded so auth errors do not trigger reconnect storms?**
33. **Are secret version drift, auth failures, and pool churn monitored?**
34. **Do runbooks exist for expired certs and leaked secrets?**
35. **Are auditing and canary validation performed before revoking old credentials?**

**Conclusion:** Configuring NoSQL connections from Java requires treating **identity, transport, and secrets** as three coordinated layers. **Authentication** tells the database which application is connecting; **authorization** constrains allowed actions and resources; **TLS with chain + hostname verification** confirms the target server and protects data in transit. Passwords, tokens, and private keys must be provisioned **outside source code and images** through secret managers, mounted files, or workload identities with least privilege, log redaction, and clear lifecycles. In production, secret and certificate rotation must account for **connection pools, mTLS identities, CA overlap, canaries, readiness, and rollback constraints**. Never mask handshake errors with trust-all or auth errors with admin fallbacks; classify the failing layer accurately and validate with **negative tests, failover drills, rotation exercises, and TLS/auth/secret-version observability** to uphold both security and availability in distributed NoSQL systems.
