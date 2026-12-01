# Diagnosing Authentication, Authorization, and Certificate Failures

## 1. Opening Scenario: "Cannot Connect to Database" Covers Three Distinct Failures

A Java application reads order data from MongoDB, Redis, and DynamoDB. After updating the deployment image, three teams report errors:

```text
Service A:
  javax.net.ssl.SSLHandshakeException:
  PKIX path building failed

Service B:
  MongoCommandException:
  Command failed with error ... Unauthorized

Service C:
  DynamoDbException:
  AccessDeniedException while calling GetItem
```

The on-call team plans to address all three by "rotating the database password." That reaction is dangerous because these failures sit at **different layers**:

- **Failure A:** Java cannot validate the server certificate trust chain during the TLS handshake; execution has likely not even reached application login.
- **Failure B:** The client may already be authenticated, yet the principal lacks permission for the target operation or resource.
- **Failure C:** An AWS API call was rejected under IAM or related policies; the identity exists, yet it is not permitted to invoke `GetItem` on the specified resource.

Fixing the wrong layer can trigger new outages, expose credentials, or grant excessive permissions while the actual error persists.

This lesson belongs to **NoSQL Database → Observability and Diagnosis → Diagnosing Authentication, Authorization, and Certificate Failures**. The focus is an investigation workflow **grounded in evidence—never guessing from one line of text and never disabling security controls just to "make it connect."**

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **network/routing**, **TLS**, **authentication (AuthN)**, **authorization (AuthZ)**, and **data/logic** errors.
2. Explain the roles of CAs, certificate chains, leaf certificates, SANs, hostname validation, SNI, truststores, and keystores.
3. Diagnose `PKIX path building failed`, expired certificates, hostname mismatches, mTLS errors, and mismatched TLS protocols/ciphers.
4. Explain the difference between a **server certificate** and a **client certificate**, as well as post-mTLS identity mapping.
5. Inspect SCRAM mechanisms, Redis ACLs, Cassandra roles, DynamoDB IAM policies, and permissions across search, graph, and document databases.
6. Distinguish "wrong credentials" from "valid credentials lacking permission."
7. Observe the effects of rotation, token expiry, clock skew, connection pooling, failover, and endpoint changes.
8. Collect diagnostic logs, traces, and metrics without leaking passwords, private keys, access tokens, or sensitive records.
9. Build safe Java probes for TLS, authentication, and minimal least-privilege checks.
10. Design runbooks, deliberate failure tests, recovery plans, and guardrails against indiscriminate privilege escalation.

## 3. Lifecycle of a NoSQL Call

```mermaid
flowchart TD
    A["Java service: repository call"] --> B["DNS / route / TCP or HTTPS"]
    B --> C{"Establish TLS if required"}
    C -->|Error| X1["TLS / certificate failure"]
    C -->|Success| D["Send credentials, proof, or signed request"]
    D --> E{"Valid authentication?"}
    E -->|No| X2["Unauthenticated / invalid identity"]
    E -->|Yes| F{"Principal authorized?"}
    F -->|No| X3["Forbidden / Unauthorized command"]
    F -->|Yes| G["Execute query/command"]
    G --> H{"Valid operation & data?"}
    H -->|No| X4["Schema, conflict, capacity, consistency..."]
    H -->|Yes| I["Response"]
```

This is a **conceptual model**; not every service enforces steps in strictly linear order.

- DynamoDB uses HTTPS and request signing; identity and policy evaluation run during API handling.
- Redis can run without TLS if configured that way, though production traffic must follow actual security policies.
- A proxy or gateway can reject a request **before** it ever reaches the database.
- mTLS can verify client certificates at the transport layer while the database still enforces RBAC afterward.

**Principle:** Pinpoint the very first layer that fails. Changing roles will not fix a wrong CA certificate; adding a CA will not authorize `GetItem`.

## 4. Authentication and Authorization Are Not the Same

**Authentication (AuthN)** answers: *Who is calling? Was identity validly proven?*

Examples:

```text
Valid username/password
SCRAM challenge-response succeeded
TLS client certificate accepted
AWS SDK signed request with valid active credentials
Bearer token has valid signature and audience
```

**Authorization (AuthZ)** answers: *Is the authenticated identity allowed to perform this operation on this resource in this context?*

Example:

```text
Principal = catalog-reader
Operation = DELETE
Resource  = orders
Decision  = DENY
```

### 4.1. Two Sequential Checks

A `report-reader` account logs into MongoDB cleanly yet gets rejected calling `dropDatabase`. That is the intended behavior of least privilege.

Conversely, a user granted `readWrite` on database `shop` who supplies the wrong password will fail AuthN outright.

### 4.2. HTTP 401 and 403 Are Hints, Not Universal NoSQL Laws

In HTTP APIs:

- `401 Unauthorized` typically signals missing or invalid authentication credentials.
- `403 Forbidden` typically signals a denied request even with known identity, or another policy rejection.

However, a proxy, WAF, API gateway, managed service, or resource-hiding policy can return different status codes. MongoDB, Cassandra, Redis, and Neo4j use their own protocol error shapes—**not every error carries an HTTP status**.

## 5. Quick Layer Classification Matrix

| Layer | Typical Symptoms | Inspect First | Never Do |
| --- | --- | --- | --- |
| DNS | `UnknownHostException` | Hostname, resolver, network scope | Rotate DB password |
| TCP/connect | `ConnectException`, timeout | Port, route, firewall, listener | Grant admin roles |
| TLS trust | `PKIX path building failed` | CA chain, truststore, endpoint | `trustAll` |
| TLS hostname | SAN/hostname mismatch | DNS/SNI and certificate names | Disable hostname verification |
| TLS mTLS | `bad_certificate`, missing client cert | Keystore, clientAuth policy | Commit private keys into repo |
| AuthN | Invalid username/password/token | Mechanism, principal, secret version | Open firewall to all networks |
| AuthZ | Permission denied/forbidden | Exact action, resource, role/policy | Grant `*:*` |
| Data/query | Unknown table, invalid query | Schema, keyspace, query | Replace certificates |
| Capacity | Throttling/too many requests | Limits, hot partitions, retries | Misdiagnose as AuthN |
| Consistency | Unavailable/quorum failure | Replica placement, CL | Disable TLS |
| Business | Conditional write rejected | Preconditions/version | Retry infinitely |

Symptoms suggest **hypotheses**, never replacing the full stack trace, cause chain, and service context.

## 6. Trust Boundaries: Database, Proxy, Cloud API, and Application

A single call can traverse several hops:

```text
Java API
  -> local service mesh sidecar
  -> API gateway / load balancer
  -> database proxy / cloud endpoint
  -> database service
  -> database authorization rules
```

Multiple certificates and policies may sit along that path:

- A sidecar checks service-to-service mTLS.
- A load balancer presents a different server certificate than the backend database node.
- A proxy validates IAM or OAuth and uses its own service identity toward the DB.
- The database checks its own SCRAM credentials and roles.
- The business service enforces tenant scoping beyond DB RBAC.

### 6.1. Proxy Failures Are Not Engine Failures

A `403` from a WAF or proxy can happen **before** the request ever reaches DynamoDB or Search. Check response headers, issued request IDs, gateway access logs, and routing traces to isolate where it stopped.

### 6.2. Do Not Confuse Endpoint Aliases with TLS Identities

Connecting through a DNS alias or proxy requires a certificate valid for **the hostname the client actually validates**. If a database switches from `db.internal.example` to `db-new.internal.example`, a DNS swap can trigger hostname mismatches even though the DB account never changed.

### 6.3. Identify Where TLS Terminates

Sometimes TLS terminates at a proxy while a separate TLS session runs to the backend. Investigations must know **which handshake** failed; inspecting the backend certificate when the client only sees the proxy certificate misleads you.

## 7. Gathering Evidence in the First Five Minutes

Before editing any configuration, capture:

1. **Application/endpoint:** service, build version, Java runtime, driver version, database product/mode.
2. **Failure onset timestamp:** did it coincide with a deploy, rotation, failover, image bump, or DNS change?
3. **Blast radius:** all requests, or only one role, collection/table, region, pod, or node?
4. **Exact exception class and cause chain:** from outermost wrapper down to the root cause.
5. **Operation:** login, `ping`, `find`, `insert`, `GetItem`, `Query`, index search, admin command?
6. **Principal reference:** safe account/role/subject identifier—never log raw credentials.
7. **Credential source:** secret manager, env var, workload identity, file mount, token provider.
8. **TLS metadata:** host/SNI, issuer, SANs, `notBefore`/`notAfter`, truststore **path/type**.
9. **Request/trace ID:** to correlate API, driver, and provider logs.
10. **Healthy instances:** diff configuration and network paths rather than guessing.

### 7.1. Safe Sample Log Record

```json
{
  "time": "2026-11-14T08:21:00Z",
  "service": "orders-api",
  "serviceVersion": "release-2026-11",
  "dbSystem": "mongodb",
  "dbOperation": "find",
  "endpointClass": "private-replica",
  "region": "ap-southeast-1",
  "credentialProvider": "secret-manager",
  "principalRef": "orders-reader",
  "tlsEnabled": true,
  "errorClass": "AUTHORIZATION_DENIED",
  "requestId": "REQ-3E9",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "retryCount": 0
}
```

Log `principalRef` and endpoint class only if permitted by logging policy. Never write passwords, access keys, tokens, private keys, raw connection URIs, or database documents into logs.

## 8. Read the Cause Chain Instead of Only the Final Message

A Java stack trace can wrap multiple layers:

```text
RepositoryAccessException
  caused by MongoSocketOpenException
    caused by SSLHandshakeException
      caused by ValidatorException
        caused by SunCertPathBuilderException
```

Here the query did not fail over a missing `_id` or missing role: the root failure is building the certificate trust path.

Conversely:

```text
RepositoryAccessException
  caused by MongoCommandException:
  not authorized to execute command
```

signals an authorization failure after reaching the DB.

### 8.1. Outer Wrappers Often Have Generic Names

Frameworks may wrap failures in `DataAccessException`, `ServiceUnavailable`, or HTTP 500. Inspecting only the outer exception blurs certificate expiry and query conflicts together.

### 8.2. Never Parse Error Strings as Your Sole Policy

Error wording varies across driver/server versions, locales, and proxies. Prefer:

- Exception classes.
- Structured error codes/statuses when available.
- Driver-specific error categories.
- The cause chain.
- Operation/endpoint context.

Human-readable messages help engineers, yet never use substring checks like `"authentication"` to trigger automated privilege grants or secret rotations.

## 9. Diagnosing TLS: What TLS Provides

TLS typically guarantees:

1. **Confidentiality:** traffic in transit is encrypted.
2. **Integrity:** prevents undetected tampering in transit.
3. **Server authentication:** the client verifies it reached an authentic, trusted server certificate.
4. **Client authentication** under mTLS, when configured.

A successful TLS handshake does **not** guarantee:

- The user may read every table.
- Business queries are valid.
- Replicas are consistent.
- Tokens will not expire later.
- The API can skip tenant ownership checks.

**Each security layer enforces its own contract.**

## 10. Certificate Chains: Leaf, Intermediate, and Root CA

A server may present:

```text
Leaf certificate:
  Subject/SAN -> db.internal.example
  Issuer      -> Internal Intermediate CA

Intermediate CA:
  Issuer      -> Corporate Root CA

Root CA:
  Trust anchor in JVM truststore
```

The client builds a trust path from the leaf through intermediates to an accepted trust anchor.

### 10.1. What Causes `PKIX path building failed`?

- The JVM truststore lacks the trusted root CA.
- The server failed to send the required intermediate certificate.
- A custom truststore was specified, holding the wrong CAs.
- The client connected to a different endpoint/proxy presenting another certificate.
- Rotation swapped the certificate and changed the issuing CA.
- Invalid certificate chain or constraints.
- Java security policy rejects the signature algorithm or key size.
- Runtime uses a different truststore than dev.

**Do not immediately conclude "the certificate expired" from `PKIX path building failed`.** That message covers trust-path validation broadly; inspect the deeper cause.

### 10.2. Servers Do Not Always Have to Send the Root CA

In standard TLS deployments, the trust anchor lives on the client. Omitting the root certificate from the server chain does not itself break TLS; what matters is whether the client can construct a valid trust path.

### 10.3. Implications of `-Djavax.net.ssl.trustStore`

Setting a custom JVM-wide truststore can cause parts of an application to **stop trusting the default CA list** as before. A truststore containing only an internal CA can break outbound HTTPS calls to cloud APIs.

Understand the scope of each `SSLContext`/truststore rather than setting JVM-global properties hastily.

## 11. Hostname Verification and SAN

Suppose a certificate lists these SANs:

```text
DNS:db-a.internal.example
DNS:db-b.internal.example
```

A client connecting to `db.internal.example` fails hostname verification if that hostname is absent from the certificate's valid SAN entries.

### 11.1. Frequent Causes

- Connecting by raw IP `10.0.3.10` instead of a DNS name present in the SAN.
- Renaming a Kubernetes Service without reissuing the certificate.
- Pointing at a managed endpoint in another region.
- Using a CNAME/alias omitted from the certificate validated by the client.
- A TLS proxy returning its default certificate due to missing/mismatched SNI.
- Port-forwarding to `localhost` while validating against a production hostname.

### 11.2. CN Is Not a Reliable Replacement for SAN

Modern Java and TLS stacks rely on SAN entries and strict hostname matching. Never issue new certificates relying solely on Common Name (`CN`) and expect clients to accept them.

### 11.3. What Is SNI?

**Server Name Indication (SNI)** lets the client state the target hostname during the TLS handshake so the server or proxy can pick the matching certificate.

A multi-tenant proxy may serve the wrong certificate if the client omits or sends the wrong SNI. Yet **SNI does not replace hostname verification**; the client still validates the returned server certificate's names.

## 12. Certificate Validity Windows and Clocks

Certificates carry validity bounds:

```text
Not Before: 2026-10-01T00:00:00Z
Not After:  2027-01-01T00:00:00Z
```

If client time falls outside that window, validation can fail.

### 12.1. Three Distinct Cases

- **Expired:** current time is past `Not After`.
- **Not yet valid:** current time precedes `Not Before`.
- **Clock skew:** host/JVM/container clock drifted relative to true UTC, triggering false rejections.

### 12.2. Clocks Also Affect Cloud Signatures

With AWS SigV4 and timestamped tokens, severe client clock drift causes signature or token rejections even when server certificates are valid.

Never "fix" clock or expiry errors by turning off validation. Verify NTP/time sync, timezone assumptions, true UTC time, and token validity.

### 12.3. Is Simply Renewing the Certificate Always Enough?

Not necessarily. A rotation can also change:

- Intermediate/root CA.
- SAN entries.
- Key algorithms.
- Client identity mappings.
- PEM/PKCS12 file paths.
- Private key passphrases.

Verify the **entire handshake and access path** after rotation rather than checking `Not After` alone.

## 13. Truststores and Keystores in Java

A **Truststore** holds trusted CA anchors/certificates used by the client to verify the TLS peer.

A **Keystore** in mTLS holds the client's private key and certificate chain to prove client identity.

Both can use PKCS12 or JKS formats; a `.jks` or `.p12` filename extension is just a hint and **never proves the file holds the expected entry type or valid credentials**.

### 13.1. Common Configuration Sources

```text
JDK default truststore
  $JAVA_HOME/lib/security/cacerts

JVM system properties
  javax.net.ssl.trustStore
  javax.net.ssl.trustStoreType
  javax.net.ssl.keyStore
  javax.net.ssl.keyStoreType

Application SDK/driver configuration
  SSLContext
  TrustManagerFactory
  KeyManagerFactory

Container/deployment
  Mounted Secret/ConfigMap
  Java runtime image
  Sidecar/proxy certificate injection
```

Do not assume every driver honors global JVM properties. An SDK may manage its own `SSLContext` or HTTP client, or a sidecar may terminate TLS before traffic leaves the pod.

### 13.2. Changing the Java Base Image Can Change Trust Behavior

Two images both labeled "Java 17" can bundle different `cacerts`, crypto policies, or OS CA stores. Record the exact image digest/build during incident response, not merely the major JDK version.

### 13.3. Never Store Private Keys in Git

Manage private keys and keystore passphrases via a secret manager with strict ACLs. Never paste `.p12`, `.key`, or PEM private-key blocks into tickets or logs.

## 14. Java Example: Building an `SSLContext` from a PKCS12 Truststore

Illustrative snippet configuring a custom CA truststore **without bypassing certificate validation**:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public final class TlsContexts {
    private TlsContexts() {}

    public static SSLContext fromTrustStore(
            Path storePath,
            char[] storePassword
    ) throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");

        try (InputStream in = Files.newInputStream(storePath)) {
            store.load(in, storePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );

        tmf.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(),
            new SecureRandom());

        return context;
    }
}
```

### 14.1. Key Caveats

- `TrustManagerFactory` validates certificate chains against the loaded trust material.
- Passing this `SSLContext` to a driver or HTTP client works **only if the SDK supports that configuration hook**.
- This snippet does not automatically enforce hostname verification on arbitrary raw sockets; rely on the transport/driver's proper hostname verification API.
- Loading a custom truststore replaces default trusted CAs for that context unless combined explicitly.
- This sample throws `Exception` for brevity; production code should separate file I/O, password, truststore parsing, and handshake failures.

### 14.2. Never Hardcode Paths

In containers:

```text
/app/certs/db-trust.p12
```

is typically a mounted path managed by a secret system. Read paths from configuration, check file permissions, and handle rotations according to your SDK's reload behavior.

## 15. Mutual TLS: When the Server Also Requires a Client Certificate

One-way TLS:

```text
Java client -- verifies --> database server certificate
```

mTLS:

```text
Java client -- verifies --> server certificate
Database  -- verifies --> client certificate
```

Under mTLS, the client typically requires:

- A certificate with client-authentication key usage per policy.
- The matching private key.
- The required intermediate certificate chain.
- A keystore holding the private-key entry under the expected alias.
- A key manager wired into the `SSLContext`/driver.
- Server trust for the CA issuing the client certificate.
- Identity mapping from the client certificate to a DB user/role where supported.

### 15.1. TLS Client Authentication Does Not Automatically Grant DB Roles

A server may accept a valid client certificate at transport level while the corresponding DB principal is unmapped or under-privileged. Then the handshake succeeds, yet commands fail `Unauthorized`.

### 15.2. Certificate and Private Key Must Match

Deploying a renewed certificate paired with an old private key breaks the handshake. Never dump a private key to "compare visually"; verify public-key modulus/key match safely using approved certificate tooling.

## 16. Java Example: Configuring mTLS from PKCS12

```java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public final class MutualTlsContext {
    private static KeyStore load(
            Path path,
            char[] password
    ) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            store.load(in, password);
        }
        return store;
    }

    public static SSLContext create(
            Path trustStorePath,
            char[] trustPassword,
            Path keyStorePath,
            char[] keyPassword
    ) throws Exception {

        KeyStore trust = load(trustStorePath, trustPassword);
        KeyStore identity = load(keyStorePath, keyPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
        tmf.init(trust);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
        kmf.init(identity, keyPassword);

        SSLContext ctx = SSLContext.getInstance("TLS");
        ctx.init(kmf.getKeyManagers(), tmf.getTrustManagers(),
            new SecureRandom());

        return ctx;
    }
}
```

This configures **TLS identity and trust only**. Wiring `SSLContext` differs across MongoDB, Cassandra, Redis, and HTTP SDKs, and hostname verification plus database AuthZ still must be configured properly.

### 16.1. Never Use "Trust-All" in Production

A notorious snippet found online:

```java
// ANTI-PATTERN: custom TrustManager
// that blindly trusts every server certificate.
```

That disables server authentication and opens man-in-the-middle exposure. Fix the actual CA chain, SAN, truststore, SNI, or certificate instead.

## 17. Common TLS Symptoms and Investigation Paths

| Symptom | Likely Causes | Inspect |
| --- | --- | --- |
| `PKIX path building failed` | Trust path cannot be built | CA, intermediates, active truststore |
| `CertificateExpiredException` | Certificate expired | `NotAfter`, endpoint/proxy, rotation |
| `CertificateNotYetValidException` | `NotBefore` or clock skew | UTC clock, certificate dates |
| `No subject alternative DNS name matching` | Hostname mismatch | SAN, DNS endpoint, SNI |
| `bad_certificate` alert | Client/server cert rejected | mTLS, chain, EKU/usage, key pair |
| `certificate_required` | Missing client cert in mTLS | Keystore/key manager |
| `handshake_failure` | Multiple possibilities | TLS versions, ciphers, cert, mTLS |
| `protocol_version` | No shared TLS version | JDK policy, server TLS versions |
| `no cipher suites in common` | No overlapping cipher suites | JDK/server cipher suites |
| `UnrecoverableKeyException` | Cannot load private key | Keystore, alias, key password |
| `InvalidAlgorithmParameterException` | Security config / trust anchors | Truststore entries, algo restrictions |
| Timeout before TLS | DNS/TCP/network | Do not rush to blame CAs |

A server TLS alert can be generic. Inspect **both client and server/proxy telemetry** with proper authorization rather than guessing one cause from the alert name alone.

## 18. Inspecting Certificates Without Modifying Permissions

Commands below are **illustrative diagnostics on authorized endpoints**; run them in production only with proper approval and change controls.

### 18.1. Inspect Truststore Metadata

```bash
keytool -list \
  -keystore /path/to/db-trust.p12 \
  -storetype PKCS12
```

This prompts securely for the password. Never pass passwords on the CLI where shell history, process listings, or CI logs expose them.

### 18.2. Checking a TLS Endpoint with OpenSSL

Example TLS inspection:

```bash
openssl s_client \
  -connect db.internal.example:27017 \
  -servername db.internal.example \
  -verify_hostname db.internal.example \
  -verify_return_error \
  -CAfile /path/to/approved-ca.pem
```

A successful probe from an operator laptop **does not prove** production Java pods share the same DNS, CA bundle, mTLS identity, network route, or JDK policy. Test from an **application-equivalent network context**.

### 18.3. `openssl` and Java Can Behave Differently

Differences stem from:

- Truststore / CA bundles.
- TLS/cipher implementations.
- SNI handling.
- Certificate revocation checks.
- Hostname validation rules.
- Java cryptographic algorithm restrictions.
- Client certificate identity.

When OpenSSL connects while Java fails, compare **exact endpoint, exact hostname, exact trust material, and exact validation settings** rather than treating one tool as proof for the other.

## 19. JVM TLS Debug: Helpful Yet Sensitive

JSSE diagnostics can be enabled in isolated test environments:

```text
-Djavax.net.debug=ssl,handshake
```

Output reveals protocol negotiation, certificate chains, and handshake events. However:

- It produces massive logs and performance overhead.
- It can expose internal endpoint and identity metadata.
- Certain configurations/versions may reveal more sensitive details than expected.
- Never leave it enabled long-term in production or ship logs to public channels.
- Enforce strict time bounds, access control, and log retention cleanup.

### 19.1. Do Not Enable Debug Across Every Pod Simultaneously

Target **one canary pod** in a time-boxed window, turn debugging back off, and diff against a healthy pod. That cuts overhead and minimizes exposure risk.

### 19.2. `DEBUG` Does Not Fix Broken Certs

Expired certificates or bad SANs do not heal when logging increases. Logs exist to pinpoint **what must be fixed**.

## 20. TLS Rotation and Long-Lived Connection Pools

Java services normally hold long-lived database clients and pools. Once certificates rotate:

```text
Old TLS connections: stay alive
New TLS connections: must handshake again
```

Failures therefore emerge **in waves**:

- Existing pooled connections keep succeeding.
- Requests opening new connections fail on mismatched CA/truststores.
- After a rolling restart, 100% of requests fail.
- Pods running staggered images or secret revisions fail partially.

### 20.1. Maintain Trust Overlap During Transitions

Planned CA rotations often require clients to trust **both the old CA and new CA** temporarily if policy allows, retiring the old CA only after full rollout. Never ship a truststore drop until safe reconnection is verified.

### 20.2. Verify Whether Clients Reload Certificates

Never assume updating a mounted file reloads an existing `SSLContext` automatically. Many SDKs read keystores once at startup and require controlled client re-creation or pod restarts.

### 20.3. Avoid Bundling Unrelated Changes

Rotating CAs, passwords, endpoints, and driver versions in one deployment makes triage painful. Stage changes incrementally and verify **fresh connections** at each step.

## 21. Revocation: Revoked Certificates Differ from Expired Ones

A certificate still well before `NotAfter` can already be revoked.

Common checks use CRLs or OCSP; enforcement depends on the JDK, proxies, SDK settings, security policy, and reachability of revocation responders.

### 21.1. Declare Fail-Open vs. Fail-Closed Policy Explicitly

If clients cannot reach an OCSP/CRL responder:

- Fail-closed maximizes security yet risks an outage if the responder goes down.
- Softer policies carry their own security risk trade-offs.

Never relax revocation policies mid-incident without formal security approval.

### 21.2. Private Key Compromise Rotation

When a key may be compromised, merely issuing a new cert on the same key is insufficient. Rotate the key pair, revoke the old cert, tighten access, and audit active sessions/connections.

## 22. Username/Password AuthN: Failures Beyond the Password String

A login can fail even when an operator types the "right" username/password locally:

- The app reads an older secret version.
- Trailing whitespace or a newline crept into the mounted secret.
- Special password characters lack URL percent-encoding.
- The user exists in a different authentication database or keyspace.
- The driver negotiates an AuthN mechanism disabled on the server.
- The account is disabled, locked, or expired.
- Traffic hits a different environment's endpoint.
- Secret mounts did not refresh in the pod.
- Username case sensitivity differs on the backend.
- A gateway/identity provider changed role mapping.
- The driver fell back to another default profile credential.

### 22.1. Confirm "Which Exact Identity Is Active" First

If credentials appear in both the URI and SDK builder, know which takes precedence. Never assume Pod X uses Account A simply because env var A exists.

### 22.2. Never Log Passwords to Prove Secret Sync

To confirm a pod loaded a new secret, inspect **secret version IDs, revision metadata, or controlled safe fingerprints** per security policy—never log raw secrets or unsalted password hashes into shared telemetry.

## 23. MongoDB: Auth Database, SCRAM, and Privileges

A frequent pitfall: the user lives in the `admin` database while the connection URI targets `shop` without setting `authSource`.

Conceptual URI:

```text
mongodb://db-host:27017/shop
  ?authSource=admin
  &authMechanism=SCRAM-SHA-256
```

Credentials are omitted here; in real code, configure credentials safely and use version-accurate URI options. Never construct URIs by concatenating unencoded usernames/passwords.

### 23.1. What Is `authSource`?

MongoDB scopes user definitions to an authentication database. The default target database in the URI path **does not automatically mean the user is defined there**. Verify both the `authSource` and negotiated `authMechanism`.

### 23.2. `AuthenticationFailed` vs. `Unauthorized`

| Symptom | Investigation Direction |
| --- | --- |
| SCRAM authentication failed | Username, password, `authSource`, mechanism |
| Connect/TLS fails before login | CA, SAN, network, SNI |
| `not authorized on shop to execute command` | Role, action, and resource in target DB |
| `find` works, `insert` fails | Read vs. write privileges |
| `listCollections` fails while named query works | Separate metadata listing privileges |
| Transaction command rejected | Roles, topology, or feature constraints |
| Change stream denied | Role privileges and deployment capability |

Exact wording and numeric codes vary across driver/server versions; never depend on one integer error code alone.

### 23.3. Java Driver: Reading URI from Environment Configuration

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public final class MongoAccessProbe {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");

        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "MONGODB_URI not configured");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("shop");

            // Run only an authorized command with zero side effects.
            Document response = db.runCommand(
                new Document("ping", 1));

            System.out.println("Ping completed: " +
                response.get("ok"));
        }
    }
}
```

**Warning:** `ping` only proves partial connectivity; deployments may allow `ping` without proving `find`/`insert` rights on the target collection.

### 23.4. Better Authorization Probes

In an isolated test environment with fixture data, exercise the **exact intended operation** under the intended principal:

```text
orders-reader -> find sample Order
orders-reader -> insert test Order => must be denied
orders-writer -> conditional update test Order => allowed
```

Never run `dropDatabase` or edit roles in production just to confirm a denial.

## 24. MongoDB X.509: Certificates Also Identify Database Users

When MongoDB uses `MONGODB-X509` per deployment configuration, client certificates authenticate database users via subject/identity mapping.

Verify:

- TLS client cert and private key.
- Certificate chain trusted by the server.
- Required Extended Key Usage and certificate policies.
- MongoDB auth mechanism and `$external` auth database configuration.
- Exact subject DN matching the database user record.
- Required DB roles granted to that user.
- Whether cert rotation altered the subject or mapping rules.

### 24.1. Two Distinct Verifications

1. The TLS server trusts and accepts the client certificate.
2. The database resolves the user and roles mapped from that certificate.

A clean TLS handshake paired with a failed role lookup still rejects queries.

### 24.2. Never Bind Broad Roles to Arbitrary Subjects

Subject matching must follow strict organizational PKI rules; overly broad wildcards or admin roles turn any CA issuance slip into full database compromise.

## 25. Cassandra: Authentication, Authorization, and TLS

Apache Cassandra configures its authenticator/authorizer on the cluster; the CQL Java Driver supplies credentials and TLS settings per version.

Distinct error classes:

```text
AuthenticationException
UnauthorizedException
SSLHandshakeException
UnavailableException
ReadTimeoutException
```

None of these share the same root cause.

### 25.1. Basic `CqlSession` Example

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraProbe {
    public static void main(String[] args) {
        String username = System.getenv("CASSANDRA_USER");
        String password = System.getenv("CASSANDRA_PASSWORD");

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("db.internal.example", 9042))
                .withLocalDatacenter("dc1")
                .withAuthCredentials(username, password)
                // Configure TLS per deployment requirements;
                // do not treat this probe as production-ready.
                .build()) {
            session.execute("SELECT release_version FROM system.local");
        }
    }
}
```

This illustrates a `CqlSession`-based driver. Verify driver version, local datacenter name, security protocol, transport encryption, and `SELECT` access on system tables per deployment policy.

### 25.2. Keyspace/Table Scoping

A role may hold `SELECT` on `app.orders_by_id` without `MODIFY`. Never grant `ALL PERMISSIONS` on a whole keyspace when a service only reads one table.

### 25.3. Local DC Errors vs. Permissions

A wrong local DC or unreachable nodes can look like "DB access denied" without being AuthN/AuthZ. Inspect connection errors and topology—do not alter roles to cure timeouts.

### 25.4. Managed Cassandra-Compatible APIs

Managed CQL-compatible services may require specific tokens, TLS setups, or CQL subsets. Inspect endpoint modes, auth protocols, driver settings, and service error mappings rather than assuming identical password/role semantics to self-hosted Cassandra.

## 26. Redis: `NOAUTH`, `WRONGPASS`, and `NOPERM`

Redis enforces authentication and ACLs depending on version and configuration. Three classic errors:

```text
NOAUTH Authentication required.
WRONGPASS invalid username-password pair or user is disabled.
NOPERM this user has no permissions to run the command.
```

### 26.1. Differentiating Actions

- `NOAUTH`: a command ran on a connection before authenticating.
- `WRONGPASS`: the username/password pair was rejected or the user is disabled.
- `NOPERM`: the user authenticated, yet the command, key pattern, or channel falls outside allowed ACLs.

Exact message text can vary across Redis versions and contexts.

### 26.2. ACLs Are Multi-Dimensional

Redis ACL rules evaluate:

- Allowed commands and command categories.
- Key patterns, e.g., namespace `cache:catalog:*`.
- Pub/Sub channel patterns.
- Enabled/disabled user state.
- Configured passwords/tokens.
- Target Redis Cluster node configuration.

A user granted `+GET` does not automatically get `SET`, `DEL`, `EVAL`, `SUBSCRIBE`, or access to every keyspace.

### 26.3. Key Patterns Must Match Actual Schema Prefixes

If an app switches keys from:

```text
cache:catalog:P100
```

to:

```text
cache:v2:catalog:P100
```

while its ACL remains restricted to `~cache:catalog:*`, reads/writes immediately fail with `NOPERM`. That is an **authorization failure after a namespace change**, not data loss.

### 26.4. Safe Diagnostics

Never pass `AUTH password` on shared command lines where history or process listings leak secrets. Use approved client/secret providers and read-only commands like `ACL WHOAMI` where permitted.

Never temporarily enable unrestricted ACL rules in production just to "test faster."

## 27. Redis TLS: Certificate Errors vs. ACL Denials

Redis deployments with TLS enforce separate transport security. Drivers like Lettuce or Jedis must:

- Enable the TLS URI scheme or flag (`rediss://` / SSL options).
- Trust the endpoint's CA.
- Validate hostnames.
- Present a client certificate if mTLS is enabled.
- Perform Redis AUTH/ACL checks after TLS completes.

### 27.1. Disambiguating "Redis Unavailable"

- Connection timeout: network, firewall, endpoint.
- TLS handshake failure: truststore, certificate, protocol.
- `WRONGPASS`: invalid credentials.
- `NOPERM`: ACL mismatch.
- `MOVED`/`ASK`/topology errors: Cluster routing.
- `READONLY`/replica command rejection: node role/routing.

Classify separately rather than collapsing everything into `CacheUnavailableException` and triggering a thundering herd against your primary database.

### 27.2. Redis Failover and Stale Credentials

After failover, new connections may hit nodes whose certificate chain or ACL definitions drifted out of sync. Test both steady-state nodes and post-failover reconnect paths.

## 28. DynamoDB: AWS IAM Evaluates Actions and Resources

DynamoDB relies on AWS SDK request signing, IAM identities, and policy evaluation rather than MongoDB-style passwords.

A valid call satisfies every link:

```text
AWS identity / assumed role
  -> Valid active credentials
  -> Signed request matching endpoint, region, and clock
  -> IAM & policy evaluation
  -> DynamoDB API action permitted
  -> Target table/index/resource matched
```

### 28.1. Causes of `AccessDenied`

- Role lacks `dynamodb:GetItem` or `dynamodb:Query`.
- Policy resource ARN specifies the wrong table, index, region, or account.
- Permissions boundaries or Service Control Policies (SCPs) block access.
- Resource-based or VPC endpoint policies deny the call.
- An explicit `Deny` overrides an `Allow`.
- Missing KMS permissions when encryption/key access requires caller KMS rights.
- Application assumes a different role than intended.
- Session policies or IAM `Condition` keys are unmet.

**Never assume a single `Allow` policy guarantees access:** AWS policy evaluation spans multiple layers.

### 28.2. `ResourceNotFound` Is Not Always Missing Permissions

`ResourceNotFoundException` occurs when:

- The table or index does not exist.
- Endpoint, region, or account is wrong.
- The table name has a typo or wrong environment prefix.
- The resource is not yet active.

Do not jump to IAM policy edits for `ResourceNotFound`; verify exact resource identifiers and Region first.

### 28.3. Throttling Is Not `AccessDenied`

`ProvisionedThroughputExceededException` and throttling errors reflect capacity or traffic limits—adding `dynamodb:*` will never cure them.

## 29. AWS SDK v2: Safely Verifying the Identity Chain

Java snippet inspecting caller identity via STS in authorized environments:

```java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.sts.StsClient;

public final class AwsIdentityProbe {
    public static void main(String[] args) {
        try (StsClient sts = StsClient.builder()
                .credentialsProvider(
                    DefaultCredentialsProvider.create())
                .region(Region.AP_SOUTHEAST_1)
                .build()) {

            var identity = sts.getCallerIdentity();

            // In production, omit printing full identity details if policy restricts it.
            System.out.println("Identity was resolved successfully");
            System.out.println("Account reference available: " +
                (identity.account() != null));
        }
    }
}
```

Requires `software.amazon.awssdk:sts` aligned with your SDK BOM; notice it never prints access keys, secret keys, or session tokens.

### 29.1. STS Success Does Not Prove DynamoDB Access

`GetCallerIdentity` reveals which IAM principal is active, yet **does not prove that role holds** `UpdateItem` permission on a given table.

A real authorization check exercises an authorized read-only call or a controlled write against an isolated test fixture.

### 29.2. Credential Provider Chain

A pod can resolve credentials from:

```text
Environment variables
Shared config/profile
Web identity / workload identity
Container role
Instance role
Custom credential provider
```

Exact resolution order varies by SDK/version. When code works locally yet hits `AccessDenied` in production, verify **which provider actually resolved** along with its session policies—never copy long-lived access keys onto production servers.

## 30. AWS Signatures and Clock Skew

Errors such as:

```text
SignatureDoesNotMatch
ExpiredToken
UnrecognizedClient
RequestExpired
```

can stem from:

- Mismatched access key, secret key, or session token.
- Expired STS temporary credentials.
- Wrong signing region or service name.
- Request mutation after signing.
- An intermediary proxy modifying headers or body.
- Clock skew.
- Credential provider failing to refresh.
- Secret manager serving a stale secret version.

### 30.1. Never Log Full Signed Requests Containing Secrets

When debugging SigV4, canonical headers/paths can help, yet **`Authorization` headers, session tokens, raw query parameters, and signed payloads** must be scrubbed. Use bounded SDK diagnostics with strict redaction.

### 30.2. Token Rotation on Long-Running Services

Auth failures appearing hours after healthy startup often trace back to broken credential refresh loops. Track credential expiration/refresh telemetry without emitting raw tokens.

### 30.3. Proxy Interactions

Signature mismatches caused by proxies rewriting headers or paths cannot be fixed by granting IAM Admin. Inspect HTTP signing and proxy transport behavior.

## 31. Elasticsearch/OpenSearch: Three Security Layers

A search cluster may enforce:

1. TLS / HTTP transport security.
2. HTTP authentication (basic auth, API keys, tokens, or IAM-signed requests in managed services).
3. Authorization per index, alias, document rule, or cluster action.

### 31.1. 401 vs. 403

A call like:

```http
GET /orders/_search
```

can fail with:

- `401` due to missing/invalid authentication.
- `403` due to missing index privileges.
- `403` from a WAF/proxy before reaching the search engine.
- `404` when an index is absent or hidden by access-control rules.
- `429` due to thread-pool/capacity limits, not permissions.

### 31.2. Index Permissions vs. Cluster Permissions

A service permitted to `read` `orders-*` does not automatically need rights to:

```text
Create index
Delete index
Change index template
Manage cluster settings
Run snapshot/restore
```

**Never grant `cluster-admin`** to a search API merely to execute `_search`.

### 31.3. Managed OpenSearch with IAM

When an endpoint expects IAM SigV4 signing, Basic Auth credentials will not authenticate properly. Verify **product, service mode, and auth layer**, then configure the matching Java client, signing transport, and IAM policy.

### 31.4. Alias Migration

When shifting reads from `orders-v1` to `orders-v2`, a role scoped only to `orders-v1` causes immediate 403s. Never assume a deployment broke TLS certificates without checking index/alias permissions.

## 32. Neo4j, Couchbase, and Other NoSQL Systems

### 32.1. Neo4j

Neo4j Java Driver runs over Bolt. Inspect:

- URI scheme and routing semantics (`bolt`, `neo4j` per topology).
- TLS/trust settings.
- Credentials or bearer tokens.
- User roles and database-level privileges.
- Cluster discovery.
- Driver vs. server version compatibility.

An authentication token failure differs from lacking Cypher execution privilege on a target database or graph resource.

### 32.2. Couchbase

Couchbase applies authentication and RBAC across services, buckets, scopes, and collections. KV read rights on collection A do not imply SQL++ query or index-management rights.

Verify:

- SDK TLS/certificates.
- Bootstrap/seed discovery.
- Password/certificate identity mechanism.
- Bucket/scope/collection roles.
- Query service RBAC.
- Index readiness.

### 32.3. Cloud Firestore and Bigtable

Google Cloud services use workload identity / service accounts and IAM. Do not attempt to pass MongoDB credentials to Firestore clients simply because both are document stores.

Verify project IDs, resource names, service accounts, OAuth scopes/IAM permissions, API enablement, and endpoints. gRPC `PERMISSION_DENIED` stems from policy or identity; `UNAVAILABLE` indicates transport/availability issues.

### 32.4. Cosmos DB API Modes

Cosmos DB supports multiple API modes with distinct auth protocols and SDKs. Match the client and credential model to the exact API mode (native NoSQL vs. MongoDB-compatible vs. Cassandra-compatible) rather than mixing them.

## 33. Authentication Succeeds Yet Wrong-Tenant Data Leaks

A critical vulnerability occurs when **database RBAC is valid while application authorization fails**.

Example:

```text
DB user: orders-service
DB role: read orders collection

HTTP user: tenant T01
Request: GET /orders/O1002
Order O1002 belongs to tenant T02
```

If the repository queries strictly by `_id` without scoping `tenantId`, MongoDB validly authorizes the service role—yet **the application leaks cross-tenant data**.

### 33.1. Database AuthZ Does Not Replace Business AuthZ

Enforce ownership checks at the API/service tier, tenant-scoped queries, and explicit tenant boundaries.

Example:

```java
// Illustrates scoped querying only, not a complete security architecture.
Document filter = new Document("_id", orderId)
    .append("tenantId", authenticatedTenantId);
```

`authenticatedTenantId` must come from verified authentication context, never blindly trusting a client-supplied input field.

### 33.2. Never Use `tenantId` Arbitrarily as a Metric Label

Tenant IDs can be sensitive and unbounded in cardinality. Restrict tenant IDs to access-controlled logs/audits; use bounded tier/cohort labels in metrics.

### 33.3. Negative Access Tests

Security contract tests should assert:

```text
Tenant T01 reads own order -> allowed
Tenant T01 reads T02 order -> denied / not found per policy
Read-only service account attempts delete -> denied
```

Do not test only happy-path reads by authorized users.

## 34. Sufficient Access for Data Does Not Imply Metadata Privileges

An account allowed to read documents/rows may lack permissions to:

- List databases or collections.
- Run `explain` or the profiler.
- Inspect user roles.
- Query system tables.
- List cloud resource metadata.
- Access backup/snapshot controls.

This often trips up naive health checks and diagnostic probes.

### 34.1. Safe Read Probes

A service doing key lookups might fail a `listAllTables` health probe due to intentional least privilege while serving normal traffic fine.

Choose the lowest-privilege probe that validates real functionality, such as fetching a known test fixture in non-prod or calling a permitted lightweight operation.

### 34.2. Health Checks Must Never Demand Admin Rights

If a liveness probe calls `listUsers` and fails cleanly under least privilege, Kubernetes can enter a restart loop. Design liveness/readiness probes within normal service privileges.

## 35. Least Privilege: Fixing a Permission Denial Properly

Seeing:

```text
Access denied for action UpdateItem on table Orders
```

never justifies granting:

```json
{
  "Action": "*",
  "Resource": "*"
}
```

Instead confirm:

1. Which principal made the call.
2. Which exact API action failed.
3. Which exact resource ARN / `database.collection` / `keyspace.table` was targeted.
4. Which context conditions apply: region, tenant, tags, VPC endpoint.
5. Which policy layer denied it.
6. Whether the business flow genuinely needs that action.

### 35.1. Decision Pattern

```text
Service: order-reader
Requirement: GetItem on Orders table
Not required: DeleteTable, UpdateTable, ScanAllTables
```

Grant only the exact action and resource, checking policy overlays. In Redis, scope command/key patterns; in MongoDB, grant collection-specific roles.

### 35.2. Should You Grant Temporary Admin to Troubleshoot?

In production, **do not** broaden a live service role just to test without formal approval, guardrails, and rollback. Use staging, IAM policy simulators, or isolated sandbox principals.

### 35.3. Post-Migration Permissions

When migrating from `orders` to `orders_v2`, older roles may omit the new collection/table. Test compatibility for both old and new app versions ahead of cutover.

## 36. Credential Rotation: Why Only Half the Pods Fail

A rotation timeline often unfolds in phases:

```text
T0: Secret version A active
T1: Secret manager issues version B
T2: DB accepts both A and B during overlap window
T3: Some pods reload B; others stay on A
T4: DB revokes A
```

Pods that fail to reload only break at T4 once A expires.

### 36.1. Reasons Secret Reloading Fails

- Mounted file updated, yet the SDK cached old credentials in memory.
- Env vars were read once at JVM startup.
- HTTP/DB pools keep existing authenticated sessions until reconnect.
- IAM permissions blocked secret-manager reads during refresh.
- A rotation job updated DB passwords without updating the secret store.
- Clock drift or token-refresh thread stalled.
- Canary pods received a different secret revision than the fleet.

### 36.2. Safe Rotation Rules

- Maintain dual-valid overlap windows wherever mechanisms allow.
- Prepare approved rollback/alternate credentials per policy.
- Separate rotation runbooks for passwords, tokens, CAs, server certs, and client certs.
- Test **new connections** as well as active pooled ones.
- Monitor AuthN errors, TLS failures, reconnect rates, and secret revision metadata.
- Never log old or new secret values.

## 37. Containers and Kubernetes: Mounts, File Permissions, and Images

Config working locally can break in containers due to:

```text
Different truststore path
Missing secret mount
Volume file permission denied
Keystore readable, wrong password
JDK cacerts missing internal CA
DNS/service mesh rerouting endpoint
ReadOnlyRootFilesystem differences
Env var unrefreshed after secret rotation
Pod scheduled on a host with clock skew
```

### 37.1. OS File Permissions vs. Database Permissions

Seeing:

```text
java.nio.file.AccessDeniedException:
  /app/certs/client.p12
```

is a **container filesystem permission failure**, not a database `SELECT` denial or IAM `GetItem` rejection.

Never classify purely by exception class short name; check package, file path, and call site.

### 37.2. Never Bake Truststores/Keys Indiscriminately into Images

Mounted secrets/volumes per policy allow CA updates, proper ownership/chmod permissions, and controlled rotation. Baking private keys into container images widens leak exposure and complicates rotation.

### 37.3. Debug from the Failing Pod Context

Laptop probes often use different CAs and network paths than production. When only certain pods fail, diff their image digest, mounted secret revision, `JAVA_HOME`, JDK security config, DNS resolution, and service account identity.

## 38. Networking Before TLS: Isolate Early to Avoid Misdiagnosis

Connection layers progress from bottom up:

```text
DNS resolution
  -> Route to endpoint
  -> TCP connect / HTTPS connection establishment
  -> TLS handshake
  -> Protocol authentication
  -> Authorization
  -> Query execution
```

If you see:

```text
java.net.UnknownHostException
```

it is too early to debate server certificate chains.

If you see:

```text
java.net.ConnectException: Connection refused
```

the target is not listening on that port, or a security group/proxy rejected the SYN—that is not proof of a bad password.

If you see:

```text
java.net.SocketTimeoutException
```

check whether it timed out during TCP connect, TLS handshake, AuthN, server selection, or query execution.

### 38.1. When VPN or Private Endpoints Change

A service might resolve a public endpoint instead of a private one, altering certificates, trust roots, and firewall rules. Compare DNS results from the **runtime container context**, not only static config strings.

## 39. Java: Classifying Connection Failures by Exception Type

A helper classifying **base transport/TLS failures** before SDK adapters map database-specific AuthN/AuthZ errors:

```java
import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLPeerUnverifiedException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.nio.file.AccessDeniedException;

public final class ConnectionFailureClassifier {

    public enum FailureClass {
        DNS,
        CONNECT,
        TIMEOUT,
        TLS_HANDSHAKE,
        TLS_PEER_IDENTITY,
        LOCAL_FILE_PERMISSION,
        DATABASE_AUTHENTICATION,
        DATABASE_AUTHORIZATION,
        OTHER
    }

    public static FailureClass classify(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof SSLPeerUnverifiedException) {
                return FailureClass.TLS_PEER_IDENTITY;
            }
            if (t instanceof SSLHandshakeException) {
                return FailureClass.TLS_HANDSHAKE;
            }
            if (t instanceof UnknownHostException) {
                return FailureClass.DNS;
            }
            if (t instanceof ConnectException) {
                return FailureClass.CONNECT;
            }
            if (t instanceof SocketTimeoutException) {
                return FailureClass.TIMEOUT;
            }
            if (t instanceof AccessDeniedException) {
                return FailureClass.LOCAL_FILE_PERMISSION;
            }
        }

        // Map DATABASE_AUTHENTICATION/AUTHORIZATION cases
        // using the specific SDK/driver exception types,
        // error codes, and operational context.
        return FailureClass.OTHER;
    }
}
```

### 39.1. Limitations of This Example

- Real exception chains can be deep or nested; guard cause traversal against anomalous cycles if processing untrusted throwables.
- Inspection order may need tuning to prioritize true root causes when multiple wrappers exist.
- Never classify AWS IAM `AccessDeniedException` as a local file permission error—it belongs to a completely different package than `java.nio.file.AccessDeniedException`.
- Never auto-retry purely off a coarse classifier: a write timeout can leave an unknown commit outcome.

## 40. Diagnostic Decision Flowchart

```mermaid
flowchart TD
    A["NoSQL request failed"] --> B{"DNS/TCP reaches right endpoint?"}
    B -->|No| N["Check network, port, route, discovery"]
    B -->|Yes| C{"TLS handshake / cert valid?"}
    C -->|No| T["Check CA chain, SAN, clock, SNI, mTLS, JDK"]
    C -->|Yes| D{"Credentials accepted?"}
    D -->|No| I["Check auth mechanism, secret version, IdP"]
    D -->|Yes| E{"Action & resource permitted?"}
    E -->|No| P["Check RBAC/IAM/ACL, policy overlays, resource scope"]
    E -->|Yes| F{"Query & data contract valid?"}
    F -->|No| Q["Check schema, consistency, conflicts, throttling"]
    F -->|Yes| R["Inspect response & app handling"]
```

**How to apply:** Require concrete evidence at every branch. Never assume TLS succeeded just because an exception mentions `"auth"`, and never issue mutating admin commands just to distinguish two branches.

## 41. Metrics for Observing AuthN, AuthZ, and TLS Failures

Illustrative metric suite:

| Metric | Purpose |
| --- | --- |
| `db_connect_attempts_total` | Connection creation rate |
| `db_connect_failures_total` | Connection failures by class |
| `db_tls_handshake_failures_total` | TLS handshake failures |
| `db_authentication_failures_total` | Credential/identity failures |
| `db_authorization_denials_total` | Permission-denied operations |
| `db_request_duration_seconds` | p50/p95/p99 by operation and outcome |
| `db_connection_pool_pending` | Connection checkout queuing |
| `db_connection_retries_total` | Reconnect/retry storms |
| `db_token_refresh_failures_total` | Token provider refresh failures |
| `db_certificate_days_to_expiry` | Certificate expiry headroom |
| `db_secret_rotation_version_info` | Controlled secret revision tracking |
| `db_policy_denial_by_action_total` | Denials across bounded action names |
| `db_tls_reload_failures_total` | New cert reload failures |
| `db_unknown_outcomes_total` | Ambiguous write outcomes |

These names are **recommended conventions**, not guaranteed out-of-the-box driver exports.

### 41.1. Label Cardinality

Safe bounded labels:

```text
db_system
operation_type
failure_class
service
region
environment
auth_mechanism_type
```

Avoid:

```text
raw_username
access_token
session_id
full_database_uri
private_key_fingerprint_for_every_request
user_email
tenant_id_millions
```

For per-principal drill-down, use access-controlled audit logs carrying controlled identity references instead of exploding metric cardinality.

### 41.2. Certificate Expiry Alerts

Do not wait until TLS handshakes fail. Monitor remaining validity on **every active endpoint, server cert, and client cert** with lead time aligned to rotation policy. Also alert on **unreadable cert metadata or stale monitors**—missing samples never mean "cert is healthy."

## 42. Structured Logging: Informative Without Leaking Secrets

Sample error log:

```json
{
  "severity": "ERROR",
  "service": "catalog-api",
  "dbSystem": "redis",
  "dbOperation": "GET",
  "connectionEndpointRef": "cache-private-cluster",
  "requestId": "REQ-12A",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "failureLayer": "AUTHORIZATION",
  "resultClass": "COMMAND_NOT_PERMITTED",
  "principalRef": "catalog-reader",
  "credentialVersionRef": "secret-revision-8",
  "attempt": 1,
  "elapsedMs": 18,
  "message": "Read denied by cache ACL"
}
```

### 42.1. Never Print Full Connection URIs

A URI like:

```text
rediss://user:password@host:6379/0
```

leaks credentials if logged at DEBUG or serialized inside exceptions. Emit normalized **host references** and connection types rather than raw URIs.

### 42.2. Never Log Tokens or Private Keys

Ban these from routine diagnostic logs:

```text
Authorization: Bearer ...
X-Amz-Security-Token: ...
AWS_SECRET_ACCESS_KEY
Redis AUTH password
PEM private key block
PKCS12 password
Signed HTTP Authorization header
```

You may log **certificate issuer, expiry, and normalized subject references** where policy allows—never raw secret material.

### 42.3. Guard Against Log Injection

Client-supplied headers can inject newlines or spoofed fields. Validate correlation IDs, use structured encoders that escape values cleanly, and never turn arbitrary inbound headers into unbounded metric or trace tags.

## 43. OpenTelemetry Tracing Across Security Failures

A trace view:

```text
HTTP GET /orders/{id}
  -> Auth middleware: OK
  -> OrderRepository.find: ERROR
      -> MongoDB server selection: OK
      -> TLS handshake: OK
      -> SCRAM authentication: OK
      -> MongoDB command: Unauthorized
```

Traces show instantly that failure occurred at command authorization rather than networking.

### 43.1. What Span Attributes Should You Keep?

Keep bounded metadata:

```text
db.system
db.operation.name
server.address (per policy)
error.type
app.failure.layer
app.auth.mechanism
```

Never attach raw usernames, JWTs, passwords, `Authorization` headers, or PII-bearing queries.

### 43.2. Some AuthZ Denials Mean Security Is Working

If an unauthorized user asks for someone else's data, HTTP 403 is the **correct security outcome**—do not page on-call as if the database went down.

Separate:

- Expected business rejections.
- Unexpected service-to-database permission regressions.
- Suspicious spikes in denied access attempts.
- Actual credential-compromise signals.

### 43.3. Sampling vs. Security Audits

Traces are often sampled and short-lived; never rely on sampled traces as your authoritative security audit log when compliance demands complete records.

## 44. Correlating Failures Over Time and Deployment Versions

Dashboards should display:

```text
AuthN errors by service/version/region
AuthZ denied by operation and policy layer
TLS handshake failures by endpoint class
Certificate expiry windows
Token refresh failures
New connection rate
Connection pool churn
Secrets rotation/deploy annotations
HTTP availability/p99
Database request success
```

### 44.1. Failures Appearing Only During Scale-Out

New pods launched from an updated image might lack an internal CA. As HPA scales out, TLS failures climb alongside new pod counts. Inspect image digests, secret revisions, and connection creation rather than blaming a sudden "DB password change."

### 44.2. Time-Aligned Expiry Spikes

Spikes aligned with `00:00 UTC` or exact token TTL windows point toward certificate/token expiration, lease renewal, or clock drift. Remember log ingestion latency can shift log appearance slightly—compare event timestamps and validity windows directly.

### 44.3. Single-Node Failures

If one newly replaced DB node holds a cert missing the right SAN, only traffic routed to that node fails. Break connection failures down per node; cluster averages mask localized breaks.

## 45. Case Study A: PKIX Failure After Base Image Upgrade

**Observed:**

```text
Old image: Java application connects normally.
New image: SSLHandshakeException / PKIX path building failed.
Database certificates unchanged.
```

### 45.1. Hypotheses

- New image's JDK truststore lacks the internal CA.
- `-Djavax.net.ssl.trustStore` points to a file missing the required CA.
- Mounted secret paths or permissions changed.
- Newer Java runtime disabled weaker legacy crypto algorithms.
- A proxy or DNS route changed rather than the database itself.

### 45.2. Workflow

1. Diff image digests, JDK distributions, and active truststore paths.
2. Verify actual resolved endpoint and hostname.
3. Inspect the presented certificate chain from the runtime context.
4. Compare trusted anchors between old and new images under proper authorization.
5. Add the approved CA or fix the chain/server setup.
6. Verify a **fresh TLS connection** on a canary pod.
7. Watch handshake failures, API errors, and p99 during rollout.
8. Keep rollback ready if the new image regresses.

### 45.3. What Never to Do

Never insert an accept-all `TrustManager` to turn CI green. That disables server authentication across deployments.

## 46. Case Study B: MongoDB Login Succeeds, `insert` Rejected

**Observed:**

```text
Connection success
ping success
find from shop.orders success
insert into shop.orders unauthorized
```

### 46.1. Evidence-Based Conclusion

Transport, TLS, and AuthN are working; the fault lies in **write privileges** or collection/command policies.

### 46.2. Points to Verify

- Exact principal used by the driver.
- Whether its role includes `insert` on that database and collection.
- Read-only vs. `readWrite` privilege assignment.
- Whether the write path uses a distinct MongoClient bean.
- Whether a schema migration renamed the target collection.
- Whether a feature mode or proxy restricts write commands.

### 46.3. Remediation

If the business flow genuinely requires inserts, grant the **exact collection/operation role**, verify against a fixture, and monitor audits. If the service is meant to be read-only, the failure proves least privilege works—fix the erroneous code path rather than broadening DB roles.

## 47. Case Study C: Redis `NOPERM` After Key Namespace Change

**Observed:**

```text
Before deploy:
  GET cache:product:P100 -> OK

After deploy:
  GET cache:v2:product:P100 -> NOPERM
```

### 47.1. Grounded Hypothesis

The Redis ACL allows only `~cache:product:*`, while the app moved to namespace `v2`.

### 47.2. Workflow

1. Identify the active ACL user/principal.
2. Verify old vs. new key prefixes via redacted telemetry.
3. Confirm in test that the `v2` `GET` is denied as expected under existing ACLs.
4. Confirm whether the migration needs the `v2` key pattern added.
5. Grant the minimal `v2` pattern **before** rolling out the new app code.
6. Canary and monitor `NOPERM`, cache misses, and origin fallback rates.
7. Retire the old pattern once safe.

### 47.3. Operational Trap

If the app treats Redis `NOPERM` as a cache miss and falls back unconditionally to MongoDB, an AuthZ error turns into an origin overload storm. Separate cache AuthZ errors from cache misses and bound fallback traffic.

## 48. Case Study D: DynamoDB `AccessDenied` Only in Production

**Observed:**

```text
Local developer profile: GetItem OK.
Production pod: AccessDeniedException.
Same table name appears in config.
```

### 48.1. Questions to Ask

- Which AWS account and IAM role do local vs. production use?
- Do both target the same AWS Region?
- Does the production role permit `dynamodb:GetItem` on the exact table ARN?
- Are VPC endpoint policies, SCPs, permissions boundaries, or explicit denies blocking it?
- Is the table hosted in another AWS account?
- Is Kubernetes service-account / web-identity mapping wired right?
- Is an env var or custom credential provider overriding the pod's role?

### 48.2. Resolution Path

1. Verify caller identity safely via SDK/STS without printing keys.
2. Confirm exact Action, Resource ARN, and Region.
3. Review IAM policy evaluation and authorized CloudTrail/audit logs.
4. Apply the minimal required policy fix.
5. Test `GetItem` against a staging fixture with a production-equivalent role.
6. Monitor error rates on canary rollout.

### 48.3. What Never to Do

Never copy a developer's personal access keys into production pods, and never attach `AdministratorAccess` to bypass IAM diagnosis.

## 49. Case Study E: Post-Rotation mTLS Fails on Half the Pods

**Observed:**

```text
50% pods: healthy.
50% pods: TLS alert bad_certificate.
Old connections sometimes still work.
```

### 49.1. Sources of Divergence

- Pods hold different client certificate versions.
- Client cert and private key do not match.
- Some server nodes did not reload the updated client CA trust store.
- Keystore paths or aliases differ across pods.
- Certificate EKU or Subject DN changed.
- Clients did not uniformly reload updated certs.
- Traffic routes through proxies/backends with inconsistent trust configs.

### 49.2. Verification

Compare certificate metadata (issuer, expiry, authorized fingerprint), secret revision, keystore alias, image/config, and backend target per pod group. Test **new connections** from both healthy and failing pod cohorts.

### 49.3. Recovery

Restore **valid trust overlap**, repair chains/keystores/mappings, roll out carefully, and verify reconnects. Never fix by disabling client certificate enforcement.

## 50. Case Study F: Valid Certificate Yet Hostname Fails After Failover

A cluster exposes two endpoints:

```text
db-a.internal.example -> certificate SAN: db-a.internal.example
db-b.internal.example -> certificate SAN: db-b.internal.example
```

The app hardcodes `db-a.internal.example`, yet failover redirects connections via an IP or alias excluded from the serving node's certificate.

### 50.1. Diagnosis

- Confirm what hostname the driver sends and verifies.
- Inspect DNS, SRV records, and cluster topology.
- Inspect the SNI sent and the certificate returned by the endpoint.
- Check SAN entries against the verified connection name.
- Consult vendor recommendations for replica-set URIs and routing.

### 50.2. Never Switch to Raw IPs to Dodge Validation

Connecting directly by IP breaks SAN validation or hides topology changes; fix endpoints and SAN coverage to match topology instead of weakening TLS checks.

## 51. Testing Authorization Using a `Role × Operation × Resource` Matrix

Example:

| Principal | `orders.read` | `orders.insert` | `orders.delete` | `admin.manageUsers` |
| --- | --- | --- | --- | --- |
| API reader | ALLOW | DENY | DENY | DENY |
| Order writer | ALLOW | ALLOW | As required | DENY |
| Report exporter | Scoped ALLOW | DENY | DENY | DENY |
| Break-glass admin | Per procedure | Per procedure | Per procedure | Only with approval |

### 51.1. Positive Tests

- Reader reads its target collection/table.
- Writer updates an allowed test fixture record.
- Backup principal reads snapshots/metadata within its approved scope.

### 51.2. Negative Tests

- Reader tries writing → denied.
- Service A accesses Service B's data store → denied.
- Tenant T01 requests Tenant T02 data → denied / not found per policy.
- Principal with malformed/expired token → never falls back to admin.
- Revoked cert/token → rejected per revocation contract.

### 51.3. Run Tests in Proper Environments

Never run destructive permission tests under production service accounts. Use dedicated fixtures, sandbox identities, and clean teardown in authorized environments.

## 52. Testing Rotation and Expiry Along a Timeline

A reproducible scenario:

```text
T0: Client A uses credential/cert version 1.
T1: Version 2 issued; server accepts overlap if supported.
T2: Launch new client using version 2.
T3: Keep several existing version 1 connections open.
T4: Revoke version 1 per schedule.
T5: Force reconnect or token refresh in the test.
T6: Observe AuthN/TLS failures and retries.
T7: Reconcile successes/denials; clean up.
```

Expected behavior:

- New clients on version 2 succeed.
- Unupdated version 1 clients fail once revoked per contract.
- Zero uncontrolled fallback to old credentials.
- Zero requests hanging forever on invalid certs/tokens.
- Metrics distinguish TLS/credential errors from authorization denials.
- Zero secret values in logs.
- Any rollback follows approved policy and never re-enables compromised keys.

### 52.1. Testing Near-Expiry Certificates

Issue short-lived test certificates in isolated environments to verify expiry alerts and reload hooks. Never deploy expired certificates in production.

### 52.2. Testing Token Refresh

Simulate providers rotating credentials on expiry; confirm SDKs do not cache expired tokens indefinitely. Measure refresh failure rates, backoff, and reconnection behavior.

## 53. Alerting: When Should You Page On-Call?

Not every `403` warrants paging.

| Event | Severity / Attention |
| --- | --- |
| Unauthorized user calls `DELETE` | Likely expected denial |
| Read-only service suddenly cannot read source | Probable availability incident |
| All pods fail TLS handshakes after CA rotation | Clear outage incident |
| One principal logs repeated login failures from unknown IPs | Security investigation |
| Certificate expires in 2 days, unrotated | Urgent preventive action per policy |
| Token refresh failures jump post-deploy | Availability risk |
| Redis ACL denials trigger origin overload | Combined security + performance incident |
| One tenant reads another tenant's records | Critical security incident |

### 53.1. Combine Symptoms and Causes in Alerts

Examples:

```text
AuthFailureSpike:
  service-auth-failure-ratio exceeds threshold
  AND valid traffic volume > minimum
  FOR defined duration
```

```text
CertificateExpiryRisk:
  known-certificate-expiry-within-rotation-budget
```

```text
UnexpectedAuthorizationRegression:
  read-operation-denials suddenly increase
  after a deployment
```

Map these pseudo-alerts onto real metric names and scopes, avoiding redundant pages for one underlying incident.

## 54. Runbook A — TLS and Certificate Failures

1. Identify API/driver, host, endpoint, TLS termination point, and region.
2. Capture exact exception/cause chain, onset timestamp, and pod versions.
3. Rule out pre-handshake DNS/TCP faults.
4. Pinpoint subtype: trust path, SAN mismatch, expired cert, mTLS failure, cipher/protocol mismatch.
5. Inspect server certificate chain, issuer, SANs, and validity dates.
6. Verify active JVM truststore, security policy, and trust anchors.
7. If mTLS: check client cert/key match, EKU, alias, and server CA trust.
8. Diff healthy vs. failing pods: image digest, secret mounts, connection ages.
9. Check CA/cert rotation timelines and overlap windows.
10. Fix the certificate or config cleanly—never disable validation.
11. Canary using a **fresh TLS connection** plus a valid minimal AuthN/AuthZ probe.
12. Monitor errors, reconnects, p99, and rollback readiness.
13. Archive evidence and add expiry/rotation monitoring gaps found.

**Never do:** `trustAll`, disable hostname checks, print private keys, or rotate DB passwords for a pure TLS fault.

## 55. Runbook B — Authentication Failed

1. Identify backend protocol and active AuthN mechanism.
2. Confirm TLS succeeded beforehand.
3. Verify expected principal vs. actual principal in use.
4. Check credential provider and secret revision metadata.
5. Verify `authSource`/realm/database, endpoint, and region.
6. Check for disabled/locked/expired accounts, token refresh failures, and clock drift.
7. Check encoding of usernames, passwords, and URIs.
8. Compare across pods, regions, rotation times, and new vs. reused connections.
9. Probe with an equivalent test identity in an authorized environment.
10. Fix credential source/config/mechanism without logging raw secrets.
11. Canary and watch AuthN errors and reconnect rates.
12. Review secret lifecycle automation post-incident.

**Never do:** borrow an admin credential to "unblock prod," paste passwords into chat/tickets, or rotate unrelated secrets blindly.

## 56. Runbook C — Permission Denied

1. Identify exact operation: `find`, `insert`, `GetItem`, `ACL GET`, `index search`, etc.
2. Identify exact target resource: `database.collection`, `keyspace.table`, key pattern, table/index ARN.
3. Confirm active principal and which layer issued the denial.
4. Inspect roles/ACLs/IAM policies, explicit denies, and policy overlays.
5. Verify whether denial actually enforces intended least privilege.
6. Check recent deploys/migrations changing resource names, key prefixes, or API actions.
7. If business needs require access, draft the narrowest grant possible.
8. Review, approve, and validate in staging/fixtures.
9. Canary and confirm both intended `ALLOW` and expected `DENY` cases.
10. Watch audit and denial metrics—not just HTTP 200.
11. Document policy diffs, owner, and rollback steps.

**Never do:** attach wildcard admin policies, disable RBAC, borrow another service's role, or purge audit logs.

## 57. Runbook D — Failures Appearing Only Hours Later or After Failover

1. Inspect token, session, and certificate expiration timelines.
2. Inspect SDK credential refresh and pool eviction/reconnect settings.
3. Check whether newly promoted nodes present different cert chains or SANs.
4. Diff endpoint routes, DNS/SRV records, and service discovery.
5. Check secret-rotation rollout status per pod and node.
6. Confirm mTLS identity mappings and ACL sync across cluster nodes.
7. Test **fresh connections** post-failover, not only warm pooled sockets.
8. Watch timeouts/retries to prevent retry storms.
9. Recover via approved rollback or valid trust overlap.
10. Add failover/rotation regression tests and missing alerts.

## 58. Frequent Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| Rotate passwords on every DB error | Hits the wrong layer | Classify error layers first |
| Turn off TLS on `PKIX` errors | Drops server verification | Fix CA chain/truststore |
| Disable hostname verification | Opens MITM risk | Fix SAN/SNI/endpoint |
| Ship `trustAll` to production | Destroys trust boundaries | Use approved CAs |
| Run `curl -k` and call TLS healthy | Skips actual verification | Test full validation |
| Log passwords | Secret leakage | Log secret version refs |
| Paste private keys in tickets | Identity compromise | Use secret managers |
| Give every service admin roles | Over-privileged blast radius | Enforce least privilege |
| Blame DB engine for all 401/403s | Proxies/WAFs emit them too | Trace the full request path |
| Treat Redis `NOPERM` as Redis down | Misdiagnoses ACL denial | Check command/key ACLs |
| Assume one IAM `Allow` suffices | Overlays/SCPs can still deny | Evaluate full policy hierarchy |
| Treat STS success as `GetItem` access | AuthN differs from AuthZ | Test actual action/resource |
| Assume `ping` success means CRUD access | Ping rarely proves table rights | Run operation contract tests |
| Wrong MongoDB `authSource` | Auth checks wrong database | Verify auth DB and mechanism |
| Create a new client per request | Amplifies TLS/AuthN handshakes | Reuse bounded client pools |
| Assume file changes reload certs in memory | SDKs often cache startup state | Plan explicit reload/restart |
| Test only existing open connections | Fails silently until reconnect | Force new TLS handshakes |
| Rotate cluster certs for one broken pod | Root cause may be pod mount/image | Diff per-pod evidence |
| Disable OCSP without review | Alters security posture | Obtain formal sign-off |
| Run `dropDatabase` as an AuthZ test | Destroys data | Use safe fixtures/read checks |
| Test using operator personal creds | Masks real service identity | Use prod-like role in staging |
| Treat every denial as an outage | Expected denials show enforcement | Classify business vs. service errors |
| Retry permission denied forever | Never self-heals, burns load | Fail fast and alert |
| Confuse throttling with AuthZ | Leads to broken policy edits | Fix capacity/retry budgets |
| Trust client-supplied `tenantId` for access | Cross-tenant data leak | Bind verified auth context |
| Put user IDs/tokens in metric labels | Cardinality blowup / PII leak | Keep labels bounded |
| Leave full TLS handshake debug on for days | Resource cost & metadata exposure | Time-box canary diagnostics |
| Skip secret rotation out of outage fear | Compounds credential risk | Test overlaps and canaries |
| Change five security knobs at once | Masks root cause | Apply incremental verified edits |
| Assume unexpired cert means valid | SAN/CA/revocation still fail | Validate every criterion |
| Assume valid cert grants DB access | Separate from RBAC/policies | Enforce explicit AuthZ |

## 59. Process for Designing Security-Error Observability

### Step 1 — Define an Error Taxonomy

Include at least:

```text
DNS_FAILURE
CONNECT_FAILURE
TLS_TRUST_FAILURE
TLS_HOSTNAME_FAILURE
TLS_MTLS_FAILURE
AUTHN_REJECTED
AUTHZ_DENIED
TOKEN_EXPIRED
TOKEN_REFRESH_FAILURE
THROTTLED
OTHER_DB_ERROR
```

Never lump `AUTHZ_DENIED` into `DB_UNAVAILABLE`.

### Step 2 — Break Down by Operation and Endpoint

One account may succeed on `find` yet fail `insert`. Tag metrics by bounded operation classes and normalized endpoint references.

### Step 3 — Propagate Request/Trace IDs

Correlate HTTP requests, SDK calls, proxy logs, and provider request IDs safely—never treat correlation IDs as security credentials.

### Step 4 — Attach Controlled Metadata

Build version, secret revision ref, auth mechanism, TLS enabled flag, endpoint class, and expiry horizon.

### Step 5 — Redact Sensitive Data

Scrub URIs, headers, passwords, tokens, private keys, and raw query fields.

### Step 6 — Define Actionable Alerts

AuthN spikes, unexpected AuthZ regressions, TLS handshake failures, upcoming certificate expiry, failed refreshes, and secret-rotation drift.

### Step 7 — Collect Across Trust Boundaries

Client, sidecar, gateway, and DB engine layers expose different logs/metrics and may have slightly skewed clocks.

### Step 8 — Practice Failure Injection

Test untrusted CAs, expired tokens, missing roles, and broken Redis key patterns in a sandbox.

### Step 9 — Protect Telemetry Confidentiality

Dashboard viewers should not gain visibility into raw credentials or sensitive tenant identifiers.

### Step 10 — Assign Ownership and Runbooks

Who owns CA issuance, IAM, DB roles, and secret rotations? Unowned security incidents drag out far longer than the technical bug itself.

## 60. Checklist for Secure Java NoSQL Deployments

- [ ] Identified exact database product, endpoint mode, and AuthN mechanism.
- [ ] Documented path across network → TLS → AuthN → AuthZ → operation.
- [ ] Verified Java runtime and SDK/driver sit within supported versions.
- [ ] Verified server certificate CA chain, SAN entries, and validity window.
- [ ] Verified hostname verification is actively enabled.
- [ ] Aligned SNI, routes, and endpoints with production topology.
- [ ] Verified active truststore directly inside the runtime image.
- [ ] Confirmed zero accept-all `TrustManager` implementations exist.
- [ ] Configured client cert/keystore properly if mTLS is required.
- [ ] Verified cert/key pair match, EKU, and DB identity mapping.
- [ ] Designed rotation with valid overlap, reload, canary, and rollback.
- [ ] Alerted well ahead of certificate and token expiration.
- [ ] Ensured zero secrets reside in code, Git, logs, or metrics.
- [ ] Verified active credential provider chain and runtime principal.
- [ ] Verified MongoDB `authSource`, mechanism, and collection roles where used.
- [ ] Verified Cassandra roles, keyspace/table scopes, and local DC where used.
- [ ] Verified Redis ACL command/key/channel patterns where used.
- [ ] Verified AWS IAM Actions, Resources, Conditions, and policy overlays where used.
- [ ] Scoped search, graph, and document roles to specific operations/resources.
- [ ] Confirmed health checks do not demand administrative privileges.
- [ ] Verified business tenant authorization independently of DB RBAC.
- [ ] Separated TLS, AuthN, AuthZ, network, and throttling in error taxonomy.
- [ ] Recorded request, trace, and provider correlation IDs safely.
- [ ] Verified log encoders scrub URIs, passwords, tokens, and private keys.
- [ ] Enforced bounded metric label cardinality.
- [ ] Confirmed permission denials fail fast without infinite retries.
- [ ] Validated inside production-equivalent container, region, and IAM/RBAC context.
- [ ] Executed both positive and negative permission contract tests.
- [ ] Verified fresh connections after secret rotation and failover.
- [ ] Maintained runbooks, audit trails, named owners, and rollback plans.
- [ ] Aligned security-incident escalation and containment with policy.

## 61. Practice Exercises

### Exercise 1 — Classifying `PKIX`

A Java app hits `SSLHandshakeException: PKIX path building failed` after upgrading the JDK image.

**Question:** What is your first investigation step?

**Hint:** Compare active truststore/runtime CA chains, endpoint, and TLS config—do not edit DB roles.

### Exercise 2 — Hostname Mismatch

Certificate SAN lists only `db.prod.example`, yet the app connects to `db-replica.prod.example`.

**Question:** Why does it fail even though the root CA is trusted?

**Hint:** Hostname verification checks SAN matching independently of trust anchors.

### Exercise 3 — Expired Certificate

A node's leaf certificate passed `NotAfter` yesterday; the JDK rejects it as expired.

**Question:** Should you deploy `trust-all` to preserve uptime?

**Hint:** No. Rotate the certificate properly, verify all nodes/clients, and follow rollback procedures.

### Exercise 4 — Clock Skew

A container clock is skewed by 30 minutes and token timestamps fail validation.

**Question:** Where does the fault lie?

**Hint:** Time sync, credential validity, and SigV4 signing windows—not insufficient IAM permissions.

### Exercise 5 — mTLS Missing a Keystore

The server requires a client certificate, yet `SSLContext` only configures trust managers.

**Question:** What is missing?

**Hint:** Client cert/private key and key managers per deployment—adding another CA to truststore will not supply client identity.

### Exercise 6 — mTLS Succeeds, Followed by `Unauthorized`

The TLS handshake passes, yet MongoDB commands reject as unauthorized.

**Question:** Why?

**Hint:** Transport certificate verification and DB role authorization are distinct layers.

### Exercise 7 — Custom Truststore Overrides Defaults

After configuring an internal truststore, HTTPS calls to DynamoDB start failing with `PKIX`.

**Question:** Likely cause?

**Hint:** The custom JVM truststore replaced defaults and omits CAs required for AWS endpoints.

### Exercise 8 — OpenSSL Succeeds, Java Fails

OpenSSL connects from a laptop while the Java pod fails.

**Question:** What must you compare?

**Hint:** DNS/network path, active trust material, JVM crypto policy, SNI, mTLS certs, and hostname matching.

### Exercise 9 — MongoDB `authSource`

The user was created in `admin`, while the app connects to database `shop`.

**Question:** What needs configuring?

**Hint:** Set the proper `authSource` alongside the right mechanism and credentials.

### Exercise 10 — MongoDB Read-Only

An account reads orders cleanly yet fails to insert.

**Question:** Are the credentials definitely wrong?

**Hint:** No. AuthN already succeeded; the account lacks write permissions.

### Exercise 11 — Cassandra Roles

`SELECT` succeeds while `INSERT` throws `Unauthorized` on the same table.

**Question:** Which layer failed?

**Hint:** CQL role/permission authorization (AuthZ).

### Exercise 12 — Cassandra Timeouts

`LOCAL_QUORUM` reads time out while credentials are valid.

**Question:** Should you reset the password?

**Hint:** No; check replica health, topology, and consistency settings.

### Exercise 13 — Redis `NOAUTH`

`GET` returns `NOAUTH Authentication required`.

**Question:** How does that differ from `NOPERM`?

**Hint:** `NOAUTH` means the connection never authenticated; `NOPERM` means the authenticated user's ACL forbids that command/key.

### Exercise 14 — Redis Key Patterns

The ACL only grants `cache:v1:*`, while the app moved to `cache:v2:*`.

**Question:** What happens?

**Hint:** `NOPERM`; migrate the ACL to cover the new prefix under least privilege.

### Exercise 15 — Redis Error Fallback

A service treats `NOPERM` as a cache miss and sends all traffic directly to MongoDB.

**Question:** What is the risk?

**Hint:** Origin overload; cache AuthZ failures must be distinguished from cache misses.

### Exercise 16 — IAM `AccessDenied`

An AWS role grants `dynamodb:Query` but omits `dynamodb:GetItem`, which the code calls.

**Question:** How should you fix it?

**Hint:** Grant the specific `Action` on the exact `Resource` if business logic needs it—never wildcard admin.

### Exercise 17 — IAM Explicit Deny

The identity policy allows `GetItem`, yet an SCP explicitly denies it.

**Question:** Why is the request still denied?

**Hint:** Multi-layer IAM policy evaluation gives explicit denies precedence.

### Exercise 18 — STS Identity

`STS GetCallerIdentity` succeeds, yet DynamoDB `UpdateItem` fails with `AccessDenied`.

**Question:** Is there any contradiction?

**Hint:** No; proving who you are differs from proving authorization on a target resource.

### Exercise 19 — Token Expiry

An app runs cleanly for 12 hours before throwing `UnrecognizedClient` / expired token errors.

**Question:** What should you investigate?

**Hint:** Temporary credential lifetime and background refresh behavior in the credential provider.

### Exercise 20 — Search 403

Elasticsearch `_search` returns `403` while the health endpoint returns `200`.

**Question:** Possible causes?

**Hint:** Index-level privileges, WAF/proxy filtering, or action-specific policy restrictions.

### Exercise 21 — Search Index Aliases

A role only reads `orders-v1`, while a deploy shifts traffic to `orders-v2`.

**Question:** What should you test?

**Hint:** Authorization scope and migration rules covering the new alias/index.

### Exercise 22 — Multitenancy

The DB service account holds read access on `orders`, while Tenant T01 requests an order belonging to T02.

**Question:** Does the DB role protect against cross-tenant reads?

**Hint:** No. Enforce business-layer authorization and tenant-scoped filtering.

### Exercise 23 — Health Checks

A read-only service keeps restarting because its readiness probe calls `listUsers` without permission.

**Question:** How should you fix it?

**Hint:** Replace the probe with a minimal privilege check rather than elevating the service role to admin.

### Exercise 24 — Secret File Mount

A Kubernetes pod throws `java.nio.file.AccessDeniedException` on `/app/certs/client.p12`.

**Question:** Is this a database RBAC error?

**Hint:** No—OS/container filesystem permissions.

### Exercise 25 — Only New Pods Fail

Old pods stay healthy while newly scaled pods fail TLS after HPA scale-out.

**Question:** What should you diff?

**Hint:** Image digests, JDK truststores, mounted secret revisions, DNS/network paths, and new handshakes.

### Exercise 26 — Rotation Overlap

The server stops accepting the old CA before every client loads the new CA.

**Question:** What is the risk?

**Hint:** Widespread TLS handshake failures; enforce planned overlap windows and canary verification.

### Exercise 27 — Debug Logging

A developer turns on SSL handshake debug across 500 pods and forwards logs to a public channel.

**Question:** What are the risks?

**Hint:** Metadata exposure and severe resource overhead; isolate to a canary pod under tight access and retention controls.

### Exercise 28 — Request IDs

A client sends an `X-Request-ID` thousands of characters long containing newlines.

**Question:** Should you log it verbatim?

**Hint:** No; validate or replace untrusted IDs to prevent log injection and cardinality issues.

### Exercise 29 — Rotation Testing

A renewed cert is deployed while existing pooled TLS connections keep running, and the team declares success.

**Question:** What test is still missing?

**Hint:** Force fresh handshakes/reconnects and verify the new certificate across every target endpoint.

### Exercise 30 — Designing a Combined Incident Runbook

A Java Order API uses MongoDB over TLS, Redis with ACL caching, and DynamoDB for an idempotency ledger. After a deploy: 20% of Mongo queries fail with `PKIX`, Redis `NOPERM` spikes, and DynamoDB `GetItem` fails `AccessDenied`.

**Requirement:** Build an investigation timeline classifying all three failures, evidence sources, principal/endpoint verification, least-privilege fixes, canary validation, rollback, metrics/alerts, secret redaction, and protection of order correctness mid-outage.

**Hint:** MongoDB: per-pod CA/truststore/SAN; Redis: command/key-namespace ACLs; DynamoDB: caller role, action, table ARN, and policy overlays. Never apply one blanket "rotate passwords" guess, never disable TLS, and never grant wildcard admin.

## 62. References for Real-World Implementation

Always verify documentation for your **exact product, service mode, and version**:

- Java JSSE Reference Guide: https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html
- Java `keytool`: https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- Micrometer: https://docs.micrometer.io/micrometer/reference/
- MongoDB authentication: https://www.mongodb.com/docs/manual/core/authentication/
- MongoDB authorization: https://www.mongodb.com/docs/manual/core/authorization/
- MongoDB TLS/SSL: https://www.mongodb.com/docs/manual/tutorial/configure-ssl/
- Apache Cassandra security: https://cassandra.apache.org/doc/latest/
- Redis ACL: https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/
- Redis TLS: https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/
- AWS IAM policy evaluation: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html
- DynamoDB security: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/security.html
- AWS SDK for Java v2 credentials: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/credentials-chain.html
- Elasticsearch security: https://www.elastic.co/docs/
- OpenSearch security: https://docs.opensearch.org/
- Neo4j Java Driver security: https://neo4j.com/docs/java-manual/current/
- Couchbase security: https://docs.couchbase.com/

These links serve as starting references; exact error text, client configuration APIs, and security defaults vary by release and cloud provider.

## 63. Conclusion

**Diagnosing authentication, authorization, and certificate failures must start from the exact failing layer—never by blindly rotating passwords or widening permissions.** DNS/TCP confirms reachability; TLS validates certificate chains and endpoint identity; AuthN proves who the caller is; AuthZ governs what action that principal may run on which resource; and the application itself must still enforce business permissions and tenant isolation.

Across Java and NoSQL, frequently confused failures include **PKIX/truststore/SAN/mTLS errors, MongoDB SCRAM/`authSource`/roles, Redis `NOAUTH`/`WRONGPASS`/`NOPERM`, Cassandra role permissions, DynamoDB IAM, and index-level permissions in Elasticsearch/OpenSearch**. Rotations, token expirations, proxies, cloud regions, and long-lived connection pools can all cause partial pod failures or delayed failures after failover.

A trustworthy operational workflow **captures cause chains and safe telemetry, isolates the failing layer, verifies identity/permissions/certificates against authoritative sources, fixes only the minimal required scope, validates fresh connections and exact operations in canary, and monitors recovery**. Always preserve TLS verification, least privilege, secret redaction, and strict tenant boundaries. A "working" connection is only safe when it is **properly authenticated, strictly authorized, and preserves every security boundary the system relies on**.
