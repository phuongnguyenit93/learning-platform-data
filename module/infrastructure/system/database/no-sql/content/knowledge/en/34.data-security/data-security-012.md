# Secrets Management, Key Rotation, and Preventing Credential Leakage in Logs

## 1. A NoSQL application can leak data even without a direct database attack

A Java service connects to MongoDB/Redis over TLS, database authentication is enabled, and access permissions are configured properly. When a connection timeout occurs, a developer adds one line:

~~~java
logger.error("Cannot connect with config {}", databaseConfig, error);
~~~

However, `databaseConfig`'s `toString()` contains the URI:

~~~text
mongodb+srv://app-reader:<SECRET>@db.example.invalid/orders?retryWrites=true
~~~

The log is shipped to a centralized observability system, retained longer than the password lifecycle, and readable by many operational accounts. One brief connectivity glitch just created **a copy of the credentials** in a system never designed to act as a secrets vault.

A month later, the team changes the MongoDB password without handling connection pools or controlling when the old credential expires. Some instances pick up the new password while others keep existing connections or attempt to open new ones using the old password. Authentication failures and retry storms follow.

This example teaches three connected lessons:

1. **Secrets must be managed across their entire lifecycle**, not just kept out of Git commits.
2. **Credential and cryptographic key rotation is a coordinated process**, not merely generating a new string.
3. **Logs, traces, metrics, and diagnostic tools are real leakage vectors** unless sensitive data is controlled at its point of origin.

This lesson belongs to the **NoSQL Database** module, **Data Security** chapter, focusing on Java applications interacting with MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and secret/key management services.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish passwords, API tokens, access keys, private keys, encryption keys, KMS keys, DEKs/KEKs, and key identifiers.
2. Use workload identity, least privilege, secret managers, and runtime injection instead of hardcoded secrets.
3. Design zero-downtime credential rotation with verification checks and a rollback plan.
4. Distinguish **changing authentication credentials** from **rotating data encryption keys**.
5. Understand envelope encryption, data key versions, rewrapping, re-encryption, and KMS permission separation.
6. Prevent secret leakage through MongoDB URIs, Cassandra configs, Redis URLs, SDK exceptions, Java `toString()`, HTTP headers, tracing, profiling, and backups.
7. Establish safe logging via allowlists, redaction, and keeping sensitive values out of metric labels.
8. Build anti-leak test suites and incident response runbooks for exposed credentials or keys.

## 2. Secrets are more than passwords

| Type | Example | If exposed |
|---|---|---|
| Database password | MongoDB SCRAM user password | Can grant access under that user's privileges |
| Access token | Short-lived token to a data service | Can be replayed until expiration or revocation |
| Cloud access key | Static cloud credential | Can access cloud resources beyond NoSQL |
| Private key | Client mTLS private key | Can impersonate the workload if other controls are lacking |
| KMS key material | Master key managed by KMS/HSM | Threatens confidentiality of protected data |
| DEK | Data Encryption Key | Can decrypt data protected by that DEK |
| KEK | Key Encryption Key | Can unwrap one or more DEKs |
| Secret manager credential | Token to read a secret vault | Can retrieve secrets permitted by policy |
| Redis ACL password | ACL user credential | Can read/write/delete data per ACL permissions |
| Client certificate + private key | Authentication to Cassandra / mTLS proxy | Can impersonate a service |
| Signing key | Request/JWT signing key | Can forge valid signatures |
| Backup encryption password/key | Snapshot encryption key | Can decrypt data backups |

### 2.1. Not every configuration value is a secret

Hostnames, ports, database names, cluster identifiers, and key IDs may not be secrets, yet they can still carry sensitive topology information. Classify them according to your threat model and organizational policy.

### 2.2. Secrets vs identifiers

~~~text
keyId = "orders-prod-key-v3"       // Identifier, not raw key bytes.
keyMaterial = [opaque bytes]       // Strictly secret.
~~~

Do not treat a public key ID as though it encrypts data by itself. Conversely, never print raw key bytes simply to diagnose “which version is active.”

### 2.3. Encoding is not encryption

Base64, hex, and URL-encoding only change representation. A Base64-encoded password is still trivially recoverable and must be protected just like plaintext.

### 2.4. Even hashes of secrets require caution

Do not log the SHA-256 hash of a low-entropy password to “compare versions”; attackers can guess it offline. When you need version tracking, use the **secret version ID** issued by the manager rather than fingerprinting raw credentials unless explicitly approved by threat modeling and policy.

## 3. Distinguishing credential rotation from encryption key rotation

Two operations sound similar yet carry very different consequences.

### 3.1. Credential rotation

Changing the password, token, or private key used to **authenticate** an application to a database or API:

~~~text
app credential v1 -> app credential v2
~~~

Goal: limit how long an exposed secret remains usable and maintain uninterrupted authentication.

### 3.2. Encryption key rotation

Changing the key used to **protect data**, for example:

~~~text
DEK v1 encrypts old records
DEK v2 encrypts new records
~~~

Goal: manage cryptographic key lifecycles, shrink compromise blast radius, satisfy cryptographic policies, and optionally migrate historical data onto a newer key.

### 3.3. Rotation does not automatically switch old ciphertext to the new key

When rotating keys for future writes, historical records generally still require the older key for decryption. Changing protection on old data requires **rewrapping DEKs or re-encrypting data**, depending on the encryption architecture.

### 3.4. Token expiration differs from active revocation

A 10-minute token expires on its own, yet if exposed during those 10 minutes it can still be abused. Some systems support early revocation, while issued tokens cannot be cut off immediately if verifiers do not check revocation state.

### 3.5. Operational checklist

Before any rotation, answer:

- What is this secret/key used for?
- Who are all of its consumers?
- How many active instances and batch jobs exist?
- Are concurrent old and new versions supported?
- How will cutover be verified?
- When may the old material be revoked or destroyed?

## 4. Threat model for a Java application connecting to NoSQL

~~~mermaid
flowchart LR
    A["Java service"] --> B["Secret manager / workload identity"]
    A --> C["MongoDB / DynamoDB / Cassandra / Redis"]
    A --> D["Application logs / traces / metrics"]
    C --> E["Backups / replicas / snapshots"]
    B --> F["KMS / HSM"]
    D --> G["Log storage / alerting"]
    H["CI/CD + IaC"] --> A
    H --> B
~~~

Every arrow is a boundary you must understand: who holds privileges, whether traffic is encrypted in transit, whether secrets are copied elsewhere, and how long they persist.

### 4.1. Places where secrets can leak

- Source repositories and Git history.
- Local config files, container image layers, and CI artifacts.
- Environment variables, command-line arguments, and process inspection.
- Heap dumps, core dumps, and crash reports.
- Application logs, test logs, and debug traces.
- Driver connection URIs and exception messages.
- HTTP headers, tracing baggage, and message headers.
- Database audit logs, profilers, and query logs.
- Redis `MONITOR` output or proxy/network packet captures.
- Backups and snapshots of credential stores.

### 4.2. There is no “configure once and forget”

Secrets flow through multiple secondary systems. A secret safely stored in a secret manager can still be printed by the Java application into logs or returned inside an error response body.

### 4.3. Authentication and authorization are separate concerns

Valid credentials prove who a workload is. Database roles, IAM, and ACLs govern what operations it may run. A superuser password stored in a secret manager remains a massive risk if the service only needs `GET` access to one collection.

## 5. Secrets management principles

### 5.1. Never hardcode

Wrong:

~~~java
String password = "hardcoded-password-do-not-use";
~~~

This placeholder merely illustrates the anti-pattern, not a real credential. In real code, never commit passwords, tokens, private keys, or full URIs containing embedded usernames/passwords to a repository.

### 5.2. Never bake secrets into Docker images

A `Dockerfile` copying `credentials.json` into an image can leave secrets inside image layers and registries even if deleted in a later layer. Runtime secret injection or workload identity is typically far safer.

### 5.3. Use controlled secret sources

Examples:

- A dedicated secret manager.
- Cloud-managed workload identities and IAM roles.
- Kubernetes Secrets protected by encryption at rest and tight RBAC, paired with an external secrets operator where appropriate.
- A certificate/mTLS management system.

Default Kubernetes Secrets are merely Base64-encoded in YAML—that provides zero protection unless access to `etcd` and the API is strictly controlled.

### 5.4. Least privilege

A service that reads a catalog does not need permission to drop databases, grant roles, create users, or list every secret across the organization.

### 5.5. Environment separation

Dev, staging, and production should use distinct credentials, roles, and key namespaces. Never use production credentials for integration tests or share them onto personal developer machines.

### 5.6. Aim to minimize copies and lifetime

You cannot completely eliminate a secret from the memory of a process that must use it. You can, however, minimize how many places hold copies, how long they live, what privileges they carry, and who else can inspect them.

## 6. What does a secret manager solve?

A secret manager typically provides:

- Versioned secret storage.
- IAM/policies governing read, write, and rotation access.
- Audit trails showing who accessed which secret.
- Encryption at rest and TLS in transit.
- Rotation workflows and revocation.
- Dynamic short-lived credentials with leases when supported.
- Integration with workload identity.

### 6.1. A secret manager does not stop log leaks by itself

Once Java pulls the password into memory, if application code logs it, the secret manager cannot scrub the emitted logs.

### 6.2. A secret manager does not replace database ACLs

An application authorized to read a superuser secret can still inflict severe damage if compromised. Restrict both **who can read the secret** and **what privileges the embedded credential grants**.

### 6.3. Secret versions

~~~text
orders/mongodb/reader:
  version 17 = old
  version 18 = candidate
  version 18 = active after cutover
~~~

Labels like active/candidate/versioning are conceptual; each secret manager represents them differently. Never assume numeric version ordering always equals lifecycle state.

### 6.4. When the secret manager is unavailable

Applications need explicit policies covering:

- May running instances continue using an already-fetched, still-valid credential?
- Can new instances start up?
- How long may secrets remain cached in memory?
- Should stale cached credentials be blocked once rotation or revocation occurs?
- When must the service fail closed?

Never fall back to a hardcoded image credential just to “preserve uptime.”

## 7. Prefer workload identity over long-lived static keys

### 7.1. Workload identity

Code runs on compute whose identity is attested by the platform, then exchanges that identity for short-lived credentials or calls the secret manager via IAM.

~~~text
Java service identity
    -> auth to cloud/secret manager
    -> scoped short-lived credential or direct signed request
    -> database/service
~~~

### 7.2. Benefits

- Fewer static keys to distribute.
- Audit logs tied directly to service identities.
- Permissions scoped to specific workloads and namespaces.
- Temporary credentials refreshed automatically by supported SDKs/providers.

### 7.3. Not every NoSQL database supports the same mechanism

DynamoDB integrates with AWS IAM and request signing. MongoDB, Redis, and Cassandra have their own auth mechanisms, versions, and plugins. Never assume a single cloud role automatically replaces usernames/passwords on every database.

### 7.4. Minimum scope

A service reading one DynamoDB table needs `GetItem`/`Query` on that specific table/index rather than account-wide wildcards.

### 7.5. Separate runtime workloads from the rotation operator

Applications normally need only the active credential, not permissions to create or revoke all credentials. A rotation controller holds elevated permissions within a narrow scope and must be audited separately.

## 8. Java: retrieving configuration without hardcoding secrets

Example interface separating secret retrieval from business code:

~~~java
public interface DatabaseCredentialProvider {
    DatabaseCredential current();
}

public record DatabaseCredential(
        String username,
        char[] password,
        String versionId
) {}
~~~

### 8.1. An interface does not guarantee safety on its own

The provider must still authenticate securely to the secret manager, verify permissions, enforce TLS, define refresh behavior, and handle unavailability. Using `char[]` helps avoid lingering immutable `String` passwords in some paths, though underlying drivers may still convert to `String`—you cannot guarantee all internal copies are wiped.

### 8.2. Never build a `toString()` that prints passwords

Java `record` classes generate a default `toString()` over components; although `char[]` typically renders its array reference rather than contents in default paths, **never rely on that quirk to guard secrets**. Avoid logging credential objects altogether and prefer classes with controlled `toString()` behavior:

~~~java
public final class SecretValue {
    private final char[] value;

    public SecretValue(char[] value) {
        this.value = value.clone();
    }

    public char[] copyForUse() {
        return value.clone();
    }

    @Override
    public String toString() {
        return "[REDACTED]";
    }
}
~~~

### 8.3. Do not rely on `toString()` redaction as your only defense

Secrets can still escape via exception messages, string concatenation, debuggers, serialization, or explicit value getters. Restrict code paths touching the secret and enforce allowlist logging.

### 8.4. Never cache a secret in a static global forever

If credential rotation requires refreshes, design clear lifecycles for providers and connection pools. A `final static String` read at startup can force unnecessary simultaneous restarts or cutovers.

## 9. DynamoDB Java SDK: avoid static access keys when IAM roles are available

On AWS, a Java service can rely on the SDK's **default credentials provider chain** to obtain credentials from the execution environment rather than minting long-lived access keys in properties files.

~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

try (DynamoDbClient dynamo = DynamoDbClient.builder()
        .region(Region.AP_SOUTHEAST_1)
        .credentialsProvider(DefaultCredentialsProvider.create())
        .build()) {
    // Only invoke actions authorized by IAM.
}
~~~

### 9.1. The credentials chain does not restrict privileges by itself

If the environment exposes broad static env credentials, the default chain can still pick them up. Control both the **identity source and the IAM policy**, rather than assuming a class named `Default` implies least privilege.

### 9.2. Run on platforms providing workload identity

Examples include EC2 instance roles, ECS task roles, EKS Pod Identity / IRSA, or equivalent runtimes. Exact setup depends on the platform and SDK version.

### 9.3. Let the SDK refresh tokens

Expiring temporary credentials must be refreshed by the provider. Never extract an access key or session token into an immutable `String` held beyond its validity window.

### 9.4. Never log request-signing material

AWS Signature Version 4 `Authorization` headers and session tokens are sensitive. Never enable raw HTTP wire logging in production without strict filtering and access controls.

### 9.5. Per-table / per-action IAM

A read-only service should receive only the specific read actions on the required tables/indexes, with IAM conditions where appropriate. Never grant table create/delete or admin rights to ordinary API read paths.

### 9.6. When accessing the secret manager

Grant the workload role `GetSecretValue` only for the **exact required secret ARN**, not `*`. Also review secret resource policies, KMS decrypt permissions, and access auditing.

## 10. MongoDB: never log usernames/passwords embedded in URIs

A MongoDB connection string can contain:

~~~text
mongodb+srv://<USERNAME>:<PASSWORD>@cluster.example.invalid/orders
~~~

### 10.1. URIs are secret-bearing values

Even when passwords are percent-encoded, they remain trivial to decode. Never log raw URIs, place them in metric labels, or echo them in exception responses.

### 10.2. Separate safe endpoint metadata from credentials

A logical config view:

~~~text
database.hosts      = cluster.example.invalid
database.name       = orders
credential.version  = 18
credential.source   = secret-manager/orders/mongo-reader
~~~

Log only non-secret fields cleared for internal visibility; never log password values.

### 10.3. MongoDB Java Driver credential objects

~~~java
import com.mongodb.MongoCredential;

char[] password = secretProvider.current().copyPassword();
try {
    MongoCredential credential = MongoCredential.createScramSha256Credential(
            "orders-reader",
            "admin",
            password
    );
    // Supply credential to MongoClientSettings.
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

This is an API-pattern illustration: `copyPassword()` is an application-defined helper, not part of the JDK or driver. Zeroing the `char[]` limits the lifetime of the **application-owned copy**, though internal driver copies may remain. The `admin` authentication database is an example; not every MongoDB deployment authenticates against `admin`.

### 10.4. Purpose-specific roles

Separate accounts:

~~~text
orders-api-reader   -> read-only on required collections
orders-api-writer   -> scoped read/write
orders-maintenance  -> separate backup/index/admin operations
~~~

Never share one superuser across all services.

### 10.5. Handle `MongoClientSettings` carefully

A `MongoClient` owns connection pools and lifecycle-bound credentials. Rotating credentials may require creating a new client/pool and shifting traffic safely; drivers do not automatically re-authenticate pooled connections just because a secret manager bumped a version.

### 10.6. Profilers and command monitoring

Read/write commands can carry query filters and update documents containing user data. Avoid enabling full-BSON `DEBUG` command logging; log operation class, elapsed time, result code, and safe request metadata instead.

## 11. Redis: ACL users, TLS, and credential lifecycles

Modern Redis supports ACLs with username/password authentication. Separate roles:

~~~text
cache-reader  -> GET/MGET on permitted key patterns
cache-writer  -> write commands within cache scope
ops-rotate    -> ACL management privileges under separate policy
~~~

### 11.1. Sharing one password across all services enlarges the blast radius

If multiple services share one broad Redis password, a single leak exposes all tenants and keys. Dedicated ACL users per workload and key pattern confine impact.

### 11.2. Enable TLS properly

A secret fetched cleanly from a vault can still be sniffed on the wire over plaintext Redis connections. Enforce TLS, server certificate verification, trust stores, hostname validation, and proper client auth.

### 11.3. Redis URLs can embed passwords

~~~text
rediss://<USERNAME>:<PASSWORD>@cache.example.invalid:6380
~~~

Never write this URL verbatim to logs. When describing the endpoint, log sanitized host, port, and TLS mode fields.

### 11.4. Do not run `MONITOR` casually for diagnostics

Redis `MONITOR` exposes full commands and sensitive values while adding server overhead. Restrict it to authorized contexts and never stream its output into unfiltered central logs.

### 11.5. Rotating Redis ACL credentials

If your deployment supports multiple passwords per ACL user or temporarily dual active users with identical policies, you can:

1. Add the new credential/user.
2. Shift client pools.
3. Verify connections and permissions.
4. Revoke the old credential/user.

Exact commands, password caps, and dynamic reload support depend on Redis version and managed provider.

### 11.6. Do not confuse cache key TTLs with credential lifecycles

Expiration TTLs on cached keys do not govern Redis ACL password lifecycles. Rotation must follow secret manager and ACL/service policies.

## 12. Cassandra/ScyllaDB: username/password and mTLS

The Java driver supports authentication providers and TLS settings matched to your cluster configuration.

~~~java
// Pseudocode architecture:
Credential c = credentialProvider.fetch("cassandra/orders-writer");
CqlSession session = buildCqlSession(
        hosts,
        localDatacenter,
        tlsConfiguration,
        c.username(),
        c.password()
);
~~~

### 12.1. Never embed passwords in committed driver config files

An `.conf` or `application.yaml` containing a cleartext password in Git is still a secret leak. When using runtime secret placeholders, make sure config-binding debug logs do not print resolved values.

### 12.2. Per-keyspace / per-table permissions

An app writing to `orders_by_id` typically has zero need for `ALTER KEYSPACE` or `CREATE ROLE`. Scope database roles and `GRANT` statements strictly to needed operations.

### 12.3. TLS has two halves

- Server verification (so clients cannot be redirected to a rogue host).
- Client authentication when mTLS is used.

Never “fix a certificate error” by disabling certificate or hostname verification in production.

### 12.4. Certificate rotation

Rotating a private key/certificate requires validating chains, SANs, trust anchors, expiration windows, and distribution across nodes/clients. Rotating server TLS certificates differs from rotating application DB passwords.

### 12.5. Session lifecycles

A `CqlSession` holds connections and pools; during identity/credential rotation, create and switch sessions cleanly per driver lifecycle guidelines rather than assuming existing sessions automatically adopt new passwords.

## 13. Connection pools and non-automatic zero-downtime rotation

NoSQL drivers maintain connection pools. A service may hold 100 connections already authenticated with an old credential alongside active concurrent traffic.

### 13.1. Basic rule

~~~text
old pool: authenticated using credential v17
new pool: authenticated using credential v18
~~~

Route new traffic to the new pool once verified healthy; close the old pool only after in-flight requests complete or a graceful drain deadline expires per policy.

### 13.2. Do not cut off the old credential too soon

If `v17` is revoked before every instance picks up `v18`, reconnects from lagging instances fail. Graceful overlap requires explicit timing controls and auditing.

### 13.3. Overlap carries risk too

While both `v17` and `v18` remain valid, the exposure window is temporarily wider. When rotating due to an active compromise, immediate revocation may take priority even at the cost of temporary availability impact.

### 13.4. Do not judge success solely by existing connections

A pool full of warm connections can keep serving queries cleanly while **new connection establishment** using the new credential fails. Canary validation must test fresh connections and representative operations.

### 13.5. Pre- and post-cutover checks

Monitor authentication failures, pool connection ages, connection-creation rates, database auth rejections, app p99 latency, error rates, active secret-version distribution, and retry spikes.

## 14. Zero-downtime credential rotation workflow

An **expand → migrate → contract** plan:

~~~mermaid
sequenceDiagram
    participant R as Rotation Controller
    participant SM as Secret Manager
    participant DB as NoSQL
    participant APP as Java Service
    R->>DB: Create candidate credential v18
    R->>SM: Store candidate v18
    R->>APP: Notify version available
    APP->>SM: Fetch v18
    APP->>DB: Establish new authenticated pool
    DB-->>APP: Authentication works
    APP->>APP: Switch requests to new pool
    APP-->>R: Version v18 healthy
    R->>DB: Revoke old v17 after safety criteria
    R->>SM: Mark old version retired
~~~

### 14.1. Preparation

- Inventory every consumer: APIs, batch jobs, migration tools, support scripts, and serverless functions.
- Decide which DB permissions remain identical or should be narrowed.
- Verify the backend supports concurrent active credentials/identities.
- Define the overlap window and failure fallback strategy.

### 14.2. Creating the candidate credential

Generate new credentials via the secret manager/provider's secure mechanism—never over chat, email, or console logs. Store version and owner metadata without printing raw values.

### 14.3. Testing fresh authentication

A canary instance fetches `v18`, opens a new connection, executes a minimal permitted operation, and confirms disallowed operations remain denied.

### 14.4. Distribution and traffic cutover

Signal the secret-version update or refresh via polling/lease mechanisms. Roll out in waves—never assume every pod automatically refreshes merely because a mount or env var changed.

### 14.5. Monitoring

Track the percentage of inventory instances running `v18`, fresh connection success, auth failures, DB operation health, and business SLOs.

### 14.6. Revoking the old version

Revoke `v17` only after confirming zero remaining consumers depend on it and the safety window has elapsed. For suspected compromises, compress the timeline per incident severity even if controlled downtime is required.

### 14.7. Post-rotation cleanup

Update rotation audit records, purge obsolete secrets from unnecessary caches or CI variables, and confirm no fallback paths still try `v17`.

## 15. Rotation with deadlines and rollback, not “change and hope”

### 15.1. Illustrative state machine

~~~text
PLANNED
  -> CANDIDATE_CREATED
  -> CANDIDATE_VALIDATED
  -> ROLLING_OUT
  -> NEW_ACTIVE
  -> OLD_REVOKED
  -> COMPLETE
~~~

Failure states can transition to `ROLLBACK_REQUIRED` or `EMERGENCY_REVOKE`. Never use rollback to unconditionally reinstate a credential known to be severely compromised.

### 15.2. Rollback when the candidate fails

If `v18` fails authentication while `v17` is still valid, traffic stays on `v17`; fix the candidate and retry. Never promote `v18` to active before canary checks pass.

### 15.3. After revoking old, rollback works differently

You cannot always “revert to `v17`” once it is revoked or known unsafe. You may need to generate `v19` and execute an emergency forward rotation.

### 15.4. Handling offline instances

A batch worker offline during rotation may start days later. If it holds `v17` inside a static env file, startup fails. Have instances fetch the active version dynamically at startup, or enforce config/rollout governance for offline jobs.

### 15.5. Alerting on stale secrets

Track instances reporting retired `credentialVersion` labels or approaching certificate expirations. Never embed raw credential bytes in metrics to distinguish versions.

## 16. Data encryption: what are KEK and DEK?

Application-layer encryption commonly uses **envelope encryption**:

~~~text
Plaintext data
   |
   | encrypt using DEK (Data Encryption Key)
   v
Ciphertext + nonce + auth tag

DEK
   |
   | wrap using KEK (Key Encryption Key, often in KMS/HSM)
   v
Encrypted DEK
~~~

### 16.1. DEK

The key encrypting a single record, group of records, or bounded scope per cryptographic design. Choose scope to balance performance and blast radius.

### 16.2. KEK

The key protecting DEKs, typically managed and access-controlled inside a KMS/HSM. Applications usually receive `Encrypt`/`Decrypt`/`GenerateDataKey` permissions rather than raw KEK export rights.

### 16.3. Separating storage from key authority

NoSQL stores ciphertext, wrapped DEKs, and metadata. KMS governs the KEK and logs key-usage audits. An attacker with read-only NoSQL access cannot decrypt payloads without authorization against the key authority.

### 16.4. Encryption does not replace authorization

A service authorized to both read NoSQL and decrypt via KMS can still leak data if compromised. You still need tenant isolation, rate limits, per-service permissions, and audits.

## 17. Envelope encryption for a NoSQL document

Example of an order document carrying an application-encrypted sensitive field:

~~~json
{
  "tenantId": "T17",
  "orderId": "O101",
  "contactEncrypted": {
    "algorithm": "AES-256-GCM",
    "keyVersion": "dek-2026-11-b",
    "wrappedDek": "<BASE64_ENCRYPTED_DEK>",
    "nonce": "<BASE64_NONCE>",
    "ciphertext": "<BASE64_CIPHERTEXT_AND_TAG>"
  }
}
~~~

This representation is illustrative; raw ciphertext, nonce, and `wrappedDek` may be stored as BSON `Binary`/bytes instead of Base64 strings. **No real keys appear in this example.**

### 17.1. Metadata must be complete enough to decrypt

Record the algorithm, key version/scope, nonce/IV, wrapped DEK reference, authentication tag, and encoding. Schema migrations must preserve compatibility to decrypt older records.

### 17.2. Never reuse nonces improperly

With AES-GCM, reusing the same nonce under the same key catastrophically compromises confidentiality and integrity. Never construct nonces from whole-second timestamps, order numbers, or static constants. Use reviewed nonce-generation designs and well-maintained cryptographic libraries/SDKs.

### 17.3. Associated Data (AAD)

Bind ciphertexts to canonicalized context metadata such as:

~~~text
tenantId
orderId
fieldName
schemaVersion
~~~

The exact same AAD must be supplied on decryption; if an attacker transplants Tenant A's ciphertext into Tenant B's document, authentication-tag verification must fail rather than revealing plaintext under a different context.

### 17.4. Never invent ad-hoc cryptography

Prefer vetted KMS/SDK integrations or well-reviewed libraries. AES-GCM examples here illustrate key rotation and metadata design, not a substitute for dedicated cryptographic review of nonce management, format compatibility, key lifecycles, and threat modeling.

### 17.5. Search and indexing limitations

Ciphertext does not natively support range queries, prefix matching, or sorting like plaintext. If searching sensitive fields is required, design dedicated schemes matching security and product rules—never store a shadow plaintext index “for speed” that undermines encryption goals.

### 17.6. Key caching

If an application caches plaintext DEKs in memory to curb KMS round trips, enforce bounded lifetimes, strict access boundaries, audits, and feasible zeroization policies; caching must never let a revoked key stay usable indefinitely.

## 18. Three types of key changes and their data impact

| Change | What changes | Need old key? | Must touch all old ciphertexts? |
|---|---|---|---|
| Rotate DB access credential | Password/token | No, data encryption is separate | No |
| Rotate KEK wrapping DEKs | KEK / wrapped DEKs | Usually need old unwrap/rewrap rights during migration | Can update only wrapped DEKs |
| Rotate DEK encrypting data | Data encryption key | Yes, to decrypt historical data | Yes, if all ciphertext must move to the new DEK |

### 18.1. Rewrap

When the DEK remains unchanged, you can unwrap the DEK with the old KEK and wrap it with the new KEK safely, updating only the wrapped-DEK metadata. Data ciphertexts stay untouched.

### 18.2. Re-encrypt

When changing the DEK itself, decrypt historical data and re-encrypt it under the new DEK (or rewrite records under an equivalent envelope scheme). This is a full data migration carrying I/O, CPU, KMS quota, and concurrency costs.

### 18.3. Automatic KMS rotation does not equal data migration

Some KMS providers rotate backing key material under one logical key ID while retaining older versions automatically for decrypting legacy ciphertext. Exact semantics vary by provider; never assume “KMS rotated” means every NoSQL document was re-encrypted.

### 18.4. Retire vs destroy

You can stop using an old key to encrypt new writes while keeping it available to decrypt historical records, backups, or audits. Destroying key material too early can render data permanently unrecoverable.

### 18.5. When a compromise occurs

If a DEK is suspected compromised, rewrapping under a new KEK does not remove exposure because the attacker already holds the leaked DEK. Identify affected records, issue a new DEK, re-encrypt, and execute incident response.

## 19. Key versions must be stored alongside ciphertext

If you store only:

~~~text
encryptedValue = ...
~~~

without recording the key version and algorithm, rotation can break decryption of legacy records.

### 19.1. Version per record or per envelope

~~~text
keyVersion
algorithm
encryptedDek
nonce
authenticationTag
ciphertext
~~~

### 19.2. Never infer key version from `createdAt`

Records get backfilled, copied, restored, or re-encrypted after creation. `createdAt` does not reliably identify which key encrypted a field.

### 19.3. Support reading multiple versions

During migration:

~~~text
Reader v2:
  reads ciphertext using DEK v1
  reads ciphertext using DEK v2

Writer v2:
  writes only with active DEK v2
~~~

### 19.4. Validate unknown versions explicitly

If a document specifies a `keyVersion` outside the allowed key registry, never brute-force every key or return an empty string; fail closed and emit controlled alerts for investigation.

### 19.5. Authenticated encryption and tag errors

AES-GCM tag verification failures may signal corrupted ciphertext, mismatched AAD, wrong keys, migration bugs, or tampering. Never return plaintext, raw keys, full ciphertext, or internal details to callers; log only the failure category and key version.

## 20. Zero-disruption encryption key rotation

An ordered workflow:

~~~mermaid
flowchart TD
    A["Inventory encrypted fields and key versions"] --> B["Create new key / DEK version"]
    B --> C["Roll out readers supporting old and new"]
    C --> D["Switch writers to new active version"]
    D --> E["Migrate old ciphertext or rewrap as planned"]
    E --> F["Reconcile counts, checksums, decrypt ability"]
    F --> G["Retire old encrypt permissions"]
    G --> H["Destroy old material only after retention and recovery review"]
~~~

### 20.1. Readers before writers

If writers produce `v3` ciphertext before all readers recognize `v3`, lagging instances fail. Deploy dual-version readers first, then switch writers to the new active version.

### 20.2. Do not assume a single “global current key” for reads

During decryption, select the key via the ciphertext's stored `keyVersion`. The current active key primarily governs encryption of **new records and updates**.

### 20.3. Checkpointed batch migrations

Never attempt to re-encrypt hundreds of millions of documents in a single transaction or unresumable script. Use partitioned/range scans, checkpoints, rate limiting, retries, and optimistic version checks.

### 20.4. Never overwrite a concurrent update with stale ciphertext

A worker reads document `v7` to re-encrypt; concurrently, a user updates the field to `v8`. The worker must write only if the document version or current ciphertext matches its read snapshot; otherwise retry from fresh data.

### 20.5. Dual-write must not create two ambiguous sources of truth

Some migrations temporarily keep `oldCiphertext` and `newCiphertext`. Define strict reader precedence, checksums, migration states, and cleanup timelines. Never leave two competing ciphertexts permanently authoritative.

### 20.6. Evidence-backed reconciliation

Track:

~~~text
records_by_key_version
reencrypt_attempts_total
reencrypt_success_total
reencrypt_failure_total{category=...}
decrypt_error_total{key_version=...}
migration_old_version_remaining
~~~

Metrics carry only bounded version labels—never plaintext or raw DEKs.

### 20.7. Backups and retention belong in the plan

A two-year-old snapshot may hold `v1` ciphertext. Deleting the `v1` key simply because live production is on `v3` renders that backup unrestorable. Check retention schedules, legal holds, and recovery requirements before destroying key material.

## 21. Verifying data recovery after key rotation

Rotation is not complete merely because the live app decrypts current traffic cleanly.

### 21.1. Test across data cohorts

- Records encrypted with key `v1`.
- Records encrypted with key `v2`.
- Rewrapped records whose ciphertext stayed unchanged.
- Fully re-encrypted records.
- Records modified concurrently during migration.
- Records restored from pre-rotation snapshots.

### 21.2. Test read/write across deployment versions

Before writers switch to `v2`, confirm every active reader version understands `v2`. After cutover, restart instances running supported builds and confirm none revert to encrypting under `v1`.

### 21.3. Test KMS permission revocation

If decrypt rights are revoked, the app must fail closed on protected data—never return stale cached plaintext or dump raw keys/ciphertexts to debug logs.

### 21.4. Verify the old key is no longer used for new writes

Readers decrypting old data is expected; writers minting new ciphertext under the old key indicates a failed rotation. Track `keyVersion` on new writes and audit KMS `Encrypt`/`GenerateDataKey` calls.

### 21.5. Restore isolation

Run restore drills in isolated environments with appropriately scoped keys and permissions; never copy production key material to developer workstations just to verify backups.

## 22. Key hierarchies and tenant scope

### 22.1. One shared key across all tenants

Simplifies operations, yet a compromise or authorization flaw creates a broad blast radius.

### 22.2. Per-tenant keys

Shrinks blast radius and supports scoped crypto-shredding, at the expense of higher KMS volume, lifecycle complexity, billing, disaster recovery, and operational overhead.

### 22.3. One key per record

A unique DEK per record narrows individual DEK compromise scope yet multiplies wrapped-DEK storage, metadata, and KMS calls. Practical implementations may pair this with reviewed caching or batching.

### 22.4. Conditional crypto-shredding

Destroying a key renders remaining ciphertext unreadable only if no plaintext or key copies survive in caches, logs, backups, or derived stores. Never claim complete data erasure by key destruction alone while plaintext copies persist.

### 22.5. Encryption context and tenant isolation

KMS APIs support encryption context / AAD. Bind well-defined attributes such as `tenantId` and `purpose` to detect misuse and support IAM conditions where offered. Remember that encryption context often appears in audit logs and must never contain secrets or PII.

## 23. TLS certificates also have rotation lifecycles

### 23.1. Server certificates

When a NoSQL server or proxy rotates its certificate, clients need an updated trust store and working hostname verification. Application private keys do not always change at the same time.

### 23.2. Client mTLS certificates

Services carry their own private key/certificate, expiration, SAN/identity, and revocation policy. This is secret-bearing material distinct from a DB password.

### 23.3. Trust-chain overlap

When rotating a Certificate Authority, roll out trust for the new CA before servers present certificates signed by it, and remove trust for the old CA only once safe.

### 23.4. Never log private keys or PEM contents

Java TLS debug dumps and keystore parsing exceptions must never emit PEM private keys. Log approved key aliases/versions, public certificate metadata, serials/expiries, and error classes instead.

### 23.5. Monitor expirations

Track certificate expiry and renewal failures, alert ahead of deadlines, and test fresh TLS handshakes. Warm pools staying connected do not prove a renewed certificate works.

## 24. KMS access is an independent security boundary

### 24.1. Application `encrypt`/`decrypt` rights

Grant runtime services minimal permissions needed for their tenant/data scope. Never grant `CreateKey`, `ScheduleKeyDeletion`, or key-policy admin rights to normal app workloads.

### 24.2. Rotation operator key-management rights

Rotation controllers/admins require broader management rights under a dedicated principal with approvals and audit trails.

### 24.3. Reading NoSQL does not grant decryption

A read-only DB user sees ciphertext and wrapped DEKs yet cannot decrypt them without KMS authorization and raw DEK access.

### 24.4. Compromising the app can compromise both

If one compromised service holds both NoSQL read rights and broad KMS decrypt permissions, an attacker can invoke decryption within that service's scope. Add network segmentation, tenant-aware authorization, anomaly detection, and permission minimization.

### 24.5. KMS throttling and caching

Excessive decrypt calls create latency spikes and throttling. Balancing DEK/crypto caching requires explicit security trade-offs; never hold raw plaintext keys in memory indefinitely purely to shave p99.

## 25. When rotation breaks mid-flight

Example timeline:

~~~text
10:00 v2 created.
10:05 70% of reader instances support v2.
10:06 Writer starts producing v2.
10:07 Remaining 30% of readers fail to decrypt.
~~~

This is an ordering bug: writers switched before the reader fleet was ready.

### 25.1. Persist migration state durably

~~~text
candidateVersion
readerCompatibilityVerified
writerActiveVersion
oldVersionRemaining
lastCheckpoint
failureReason
~~~

### 25.2. Gate writer cutover on full reader readiness

Canary and deployment checks must confirm every active reader class understands the new version. Testing one REST endpoint does not prove batch jobs or CDC consumers are ready.

### 25.3. Never destroy old keys while decryptable data remains

Legacy un-migrated records and backups still depend on `v1`. Read/decrypt-only permissions on old keys may need to remain active during migration. Key deletion always requires dedicated review.

### 25.4. During an active key compromise

In an incident, cutting off old decrypt access early may be necessary despite recovery limitations—follow your incident playbook. Never treat availability-first rollout as an absolute rule when confidentiality faces urgent exposure.

## 26. Logs are a data store, not a safe zone by default

Logs flow across many hops:

~~~text
Java service stdout
   -> container runtime
   -> log collector/agent
   -> message pipeline
   -> central log database
   -> dashboards/alerts
   -> archive/backup/export
~~~

A secret written to `stdout` gets replicated across multiple stores and can outlive backups long after the credential was meant to be retired.

### 26.1. Why “deleting a log line” is hard

Once emitted, a log line can live in immutable archives, search indexes, alert emails, incident tickets, or downloaded files. Deleting one dashboard entry does not prove the secret is gone everywhere.

### 26.2. Rule number one

**Never emit secrets into logs in the first place.** Collector-side redaction is a fallback layer, not your primary control.

### 26.3. Beyond passwords

Data that must never be logged:

- Bearer tokens and authenticating session IDs/cookies.
- AWS access, secret, and session tokens.
- Redis ACL passwords.
- MongoDB credentials inside connection URIs.
- Cassandra client private keys.
- KMS plaintext key material and DEKs.
- `Authorization` headers.
- Password-reset tokens and capability-bearing signed URLs.
- Sensitive PII or query parameters per organizational policy.

### 26.4. Log formatting aids detection

Structured logs with consistent field names help apply allowlists/filters and speed up incident queries. Yet JSON logs will still leak secrets if developers add a `password` field. Logging schemas must constrain both field names and values.

## 27. Java trap: logging config objects via `toString()`

~~~java
logger.info("Database config: {}", databaseProperties);
~~~

If `databaseProperties` is a Lombok `@Data` class or a Java `record`, `toString()` can expose passwords, tokens, or URIs.

### 27.1. Allowlisted `toString()`

~~~java
public final class DbConnectionMetadata {
    private final String database;
    private final String credentialVersion;

    public DbConnectionMetadata(
            String database, String credentialVersion
    ) {
        this.database = database;
        this.credentialVersion = credentialVersion;
    }

    @Override
    public String toString() {
        return "DbConnectionMetadata{" +
                "database=" + database +
                ", credentialVersion=" + credentialVersion +
                ", tls=true" +
                "}";
    }
}
~~~

Depending on policy, even database names or `credentialVersion` may be sensitive metadata; this simply illustrates allowlisting safe fields.

### 27.2. Never log secret-bearing objects expecting the logger to scrub them

SLF4J, Logback, and Log4j do not automatically know which object fields are secrets. If an object's `toString()` leaks a raw credential, placeholder formatting invokes `toString()` and prints it.

### 27.3. Lombok `@ToString.Exclude` is not sufficient alone

Excluding sensitive fields from generated `toString()` helps, yet nested objects, subclasses, exceptions, and JSON serializers can still leak them. A dedicated **allowlisted log DTO** containing only safe fields is stronger.

### 27.4. Never reflection-dump arbitrary objects

Debugging utilities that “serialize any object to JSON” dump resolved configs, nested credentials, and headers alike. Log only explicitly approved schemas.

## 28. Java trap: exception messages can leak URIs

~~~java
try {
    mongoClient.getDatabase("orders").runCommand(
            new org.bson.Document("ping", 1)
    );
} catch (RuntimeException ex) {
    logger.error("MongoDB ping failed: {}", ex.getMessage());
}
~~~

Not every exception message leaks secrets, yet there is **no general guarantee** that messages omit URIs, queries, endpoints, or field values.

### 28.1. Log exception class + safe category instead of raw messages

~~~java
logger.warn(
        "Database operation failed operation={} errorClass={} credentialVersion={}",
        "mongodb.ping",
        ex.getClass().getSimpleName(),
        currentCredentialVersion
);
~~~

This pattern reduces exposure without claiming to be the only approach. `ex.getClass().getSimpleName()` is typically safer than raw messages, though avoid untrusted dynamic class names as well.

### 28.2. Stack traces also require policy

Stack traces include exception messages and suppressed/nested causes. Writing:

~~~java
logger.error("Database failed", ex);
~~~

prints the full cause chain. Restrict full stack traces to access-controlled/redacted diagnostic stores; never assume omitting `ex.getMessage()` makes printing `ex` safe.

### 28.3. Error categories suffice for alerting

~~~text
DATABASE_AUTH_FAILED
DATABASE_TIMEOUT
TLS_HANDSHAKE_ERROR
KMS_ACCESS_DENIED
SECRET_REFRESH_FAILED
KEY_VERSION_UNAVAILABLE
~~~

Paired with service, region, `keyVersion`, timestamp, and `traceId`, on-call engineers have what they need to triage and consult restricted diagnostics when required.

### 28.4. Never serialize raw exceptions over HTTP

Global API exception handlers must never serialize driver exceptions or configuration fields into JSON responses. Return public error codes and a correlation ID instead of raw internals.

## 29. URIs and query strings: silent log-leakage hotspots

### 29.1. Database connection strings

~~~text
mongodb+srv://<USER>:<PASSWORD>@cluster.example.invalid
redis://<USER>:<PASSWORD>@cache.example.invalid:6379
~~~

Strings embedding credentials must be protected both in config storage and in logging paths.

### 29.2. HTTP URLs carrying tokens

Signed URLs or API keys placed in query parameters get captured automatically by CDNs, proxy access logs, browser histories, and distributed tracing. Prefer header/auth mechanisms suited to the transport; where signed URLs are unavoidable, keep TTLs short and suppress query logging.

### 29.3. Parse and rebuild URLs safely when logging

Never rely solely on regexes scrubbing after `password=`, since URIs carry userinfo sections, percent-encoding, and varied query syntax. Log **allowlisted** host/scheme/path components or structured metadata fields directly from the config model rather than raw URLs.

### 29.4. Never log raw query parameter strings wholesale

A request like:

~~~text
/admin/debug?token=<SECRET>&connection=<SENSITIVE_URI>
~~~

gets captured in full by request-logging middleware. Keep secrets out of URLs entirely, and configure access logs not to store sensitive query strings.

### 29.5. Proxy logs sit outside Java

Even when Java logging is spotless, ingress controllers, service meshes, and API gateways may log `Authorization` headers or secret-bearing URLs. Audit every hop.

## 30. Structured logging: allowlists beat blocklists

A well-structured log event:

~~~json
{
  "event": "nosql_connection_failure",
  "service": "orders-api",
  "databaseType": "mongodb",
  "operationClass": "connection.open",
  "credentialVersion": "v18",
  "tlsEnabled": true,
  "errorCategory": "AUTHENTICATION_FAILED",
  "traceId": "trace-placeholder"
}
~~~

### 30.1. Diagnostics without passwords

Operators can still answer “where is `v18` failing?” without printing raw credentials.

### 30.2. Never log full request or response payloads

A MongoDB `INSERT` can hold a customer profile; a DynamoDB `PutItem` can hold contact addresses; a Redis `SET` can hold session tokens. Log operation class and status rather than full bodies.

### 30.3. Never dump full Java properties or environment maps

~~~java
logger.info("Environment: {}", System.getenv()); // Insecure.
logger.info("Config: {}", applicationProperties); // Potentially insecure.
~~~

Environment maps and resolved property objects frequently hold secrets. Filtering only a few key names like `PASSWORD` or `TOKEN` misses differently named credentials.

### 30.4. Use safe log event DTOs

~~~java
public record SafeDbAuditEvent(
        String operationClass,
        String resultCategory,
        String service,
        String credentialVersion,
        long elapsedMillis
) {}
~~~

Construct events strictly from approved fields; never pass raw exceptions or configs into nested attributes.

### 30.5. Even internal metadata has sensitivity levels

Tenant IDs, hostnames, private IPs, cluster topology, and credential versions may be restricted under internal policy. “Not a password” does not mean safe for unrestricted disclosure.

## 31. Framework logging filters: an auxiliary defense layer

Logback and Log4j offer appenders, encoders, filters, and message converters. You can add pipeline redaction for patterns such as:

~~~text
Authorization: Bearer ...
password=...
secretAccessKey=...
mongodb+srv://user:pass@...
~~~

### 31.1. Regex masking misses edge cases

Secrets can span multiple lines, appear Base64/URL-encoded, sit inside nested JSON, or use unexpected field names. Regex masking is strictly **defense in depth**.

### 31.2. Post-emission masking is too late for some sinks

Console streams, crash dumps, and debug subscribers can capture raw messages before collector filters run. Source-level allowlist logging remains paramount.

### 31.3. Overly broad filters can destroy diagnostic evidence

Aggressive regexes can strip needed error codes or operational metadata. Validate filters against realistic sample logs and test leakage with synthetic markers.

### 31.4. Log levels are not a security boundary

“Only log passwords at `DEBUG`” remains dangerous because `DEBUG` can be toggled on accidentally in production or harvested automatically. No log level may contain raw credentials.

### 31.5. Govern logging configuration changes

Enabling driver/wire debug logs must require approval, an expiration window, an owner, and post-change verification. Never leave verbose logging on indefinitely after an incident.

## 32. HTTP request logging and headers

Particularly sensitive headers:

~~~text
Authorization
Cookie
Set-Cookie
X-API-Key
X-Auth-Token
Proxy-Authorization
cloud provider session tokens
~~~

### 32.1. Allowlist headers

Log fields such as HTTP method, path template, status, duration, trace ID, and content length instead of logging all headers and trying to strip only `Authorization`.

### 32.2. Request bodies carry secrets too

Login/password-reset flows, API token issuance, database admin endpoints, and encryption key metadata contain sensitive data. Never enable blanket body logging across the gateway or app.

### 32.3. Response bodies carry secrets too

Endpoints issuing temporary credentials or signed URLs must be excluded from response logging, APM body capture, and network debugging dumps.

### 32.4. Spring filters and interceptors

A `OncePerRequestFilter` logging every header and body is an anti-pattern. Emit structured events with path templates, status, latency, and allowlisted request IDs, distinguishing public from admin endpoints.

### 32.5. Never store tokens in MDC

Mapped Diagnostic Context is convenient for `traceId` and tenant tier yet automatically prints on every log line. Never place `Authorization` headers or raw session tokens into MDC.

## 33. OpenTelemetry tracing and secret propagation risk

A trace often spans:

~~~text
HTTP ingress
Java controller
NoSQL driver
Redis cache
Secret manager call
KMS Decrypt
~~~

### 33.1. Span attributes can leak data

Auto-instrumentation recording raw DB statements or URLs can capture query filters, database names, query parameters, or tokens. Check semantic conventions and instrumentation versions, and enable proper sanitization.

### 33.2. Never put secrets in tracing baggage

Baggage propagates across service boundaries and headers. Never inject passwords, access tokens, DEKs, plaintext PII, or private keys into baggage “for easier debugging.”

### 33.3. Metric tag cardinality

Never attach unbounded values such as raw `userId`, email, session token, API key, or `secretVersion` (if unbounded) as metric labels. Use bounded `errorCategory`, `operationClass`, `service`, `environment`, and controlled version identifiers.

### 33.4. KMS spans

Record operation type, latency, service, error class, and policy-approved key ID. Never log raw plaintext/ciphertext data keys or encryption context holding PII.

### 33.5. Sampling does not replace sanitization

Sampling 1% of traces still leaks any secret present in that 1%. Scrub at the source before sampling and export.

## 34. Spring Boot Actuator, config endpoints, and diagnostic dumps

Actuator exposes helpful runtime insight, yet its endpoints and configuration properties must be locked down.

### 34.1. Never expose environment endpoints casually

Endpoints such as `env` and `configprops` can surface configuration values, with sanitization/`show-values` defaults varying across Spring Boot versions. Inspect your exact configuration, RBAC/authentication, and network exposure—never trust defaults unverified.

### 34.2. Health endpoints need not expose credentials

~~~json
{
  "status": "DOWN",
  "components": {
    "mongodb": {"status": "DOWN"}
  }
}
~~~

This is an illustrative health summary. Never return MongoDB URIs, usernames/passwords, or raw exception messages to unauthenticated callers.

### 34.3. Heap dumps and thread dumps

Heap dumps contain `String`/`char[]` secrets, cached DEKs, tokens, and configs. Thread dumps and stack frames occasionally reveal arguments or incidental values. Strictly limit who can trigger, download, and retain diagnostic artifacts.

### 34.4. Java Flight Recorder / profilers

Profilers can capture events or sampled allocations; verify exactly what data gets recorded and lock down access and retention. Never upload heap dumps to public issue trackers.

### 34.5. Debug flags and verbose TLS logging

Flags like Java SSL handshake debug output help during investigations yet require explicit approval and time bounds; storing full debug output in central logs is not safe by default.

## 35. Database audits, profilers, and query logs also need control

Masking passwords in app logs does not mean the database or proxy masks everything automatically.

### 35.1. MongoDB profiling

Depending on configuration and version, the profiler can record command/query details including filter values and updates. Avoid broad production profiling accessible to every engineer.

### 35.2. Cassandra query tracing

Query tracing and debug events aid troubleshooting yet can capture identifiers or internal metadata inside statements and parameters. Limit access, sampling rates, and retention.

### 35.3. DynamoDB CloudTrail and SDK logging

CloudTrail and API audit events are vital, provided you understand data events, request parameters, and IAM visibility scopes per configuration. Never assume every audit event or SDK logger scrubs sensitive request fields automatically.

### 35.4. Redis `MONITOR`

`MONITOR` aids command analysis yet dumps values/arguments and hurts throughput. Never run it or capture its output on live sensitive data without formal approval and protection.

### 35.5. Secret manager / KMS audit logs

Audits should record **who**, **when**, **which key/version**, **which operation**, and **outcome**—never raw secret material. Enforce retention, RBAC, and anomaly alerts.

## 36. CI/CD, IaC, and local dev are frequent leak paths

### 36.1. Keep secrets out of Git

Never commit production credentials into:

~~~text
application-prod.yml
.env
Dockerfile
terraform.tfvars
build.gradle properties
test fixtures containing real passwords
~~~

### 36.2. Git history and build artifacts

Deleting a line in a follow-up commit does not erase it from earlier commits, forks, caches, or CI logs. Once committed, treat a secret as potentially compromised: **revoke and rotate immediately**, then scrub history/artifacts per approved procedures.

### 36.3. Build arguments and Docker layers

Avoid passing raw secrets via Docker `ARG`/`ENV` at build time where they linger in image history, layers, or build logs. Use runtime injection or dedicated build-secret mounts that leave nothing in final artifacts, and verify the output image.

### 36.4. CI secret masking is not airtight

CI systems mask literal matches yet miss secrets that are encoded, split, or reformatted. Avoid echoing env maps or running shell `xtrace` near secret injection.

### 36.5. Infrastructure-as-Code state

Terraform state files and IaC outputs can retain sensitive values. Marking a variable `sensitive` in UI output does not encrypt the state file. Secure state storage, IAM, encryption, and retention.

### 36.6. Developer machines

Never pass production DB passwords over chat, email, shared docs, or long-lived clipboards. Use local workload identities, isolated test credentials, short-lived access, and audit logging.

## 37. Secret injection: environment variables, file mounts, or API?

| Mechanism | Strengths | Risks / limitations |
|---|---|---|
| Environment variables | Simple integration | Can leak via process introspection, crash dumps, and diagnostic logs; rotation often forces restarts |
| Protected file mount | Filesystem permissions, supports updates | Requires careful permissions, file watchers, and atomic swaps |
| Secret manager SDK call | Fine-grained auth, audits, versioning, active refresh | Network dependency, startup/outage handling, caching policy |
| Workload identity + SDK | Minimal static keys, short-lived credentials | Requires IAM, runtime integration, and proper provider chain |
| Hardcoded value | Zero security benefits | Secret leaks, painful rotation, scattered copies |

### 37.1. Environment variables are not encryption

Env vars are merely a delivery channel. Secrets can still appear in container specs, process memory, crash reports, and deployment metadata depending on the platform.

### 37.2. File permissions

Protected mounts should restrict read permissions strictly to the owning process/user, never be world-readable, and never get swept into unmanaged backups.

### 37.3. Dynamic file updates

Depending on the provider, mounted secret files may update atomically or in place, yet the Java process still needs to reload and cycle connections—never assume a single `Files.readString()` at startup sees newer versions automatically.

### 37.4. SDK caching

Secret providers often cache values under a TTL to trim latency. Align TTLs with rotation overlap windows, revocation urgency, and maximum credential age.

### 37.5. Secret source precedence

If an app checks both a secret manager and an env fallback, it can silently keep running on stale credentials. Declare strict precedence and fail closed when the required source is unavailable.

## 38. Metrics for rotation and leak prevention

| Signal | Suggested metric | Question |
|---|---|---|
| Secret versions | `instances_by_credential_version` | Has the fleet moved to the new version? |
| Secret refresh | `secret_refresh_failure_total` | Are instances failing to fetch the active version? |
| Authentication | `db_auth_failure_total` | Are new connections being rejected? |
| TLS | `tls_handshake_failure_total` | Are certificates and trust chains valid? |
| Certificate lifetime | `certificate_expiry_seconds` | Is expiration approaching? |
| KMS access | `kms_access_denied_total` | Are decrypt permissions misconfigured? |
| Encryption migration | `records_by_key_version` | How many records still use old keys? |
| Decryption failures | `decrypt_failure_total{category=...}` | Migration, AAD, or key mismatch? |
| Audit | `unexpected_secret_access_total` | Is an unexpected principal reading secrets? |
| Logs | `sensitive_marker_leak_test_failure_total` | Did an anti-leak test fail? |
| Data recovery | `backup_decrypt_drill_success` | Can older backups still be restored? |

### 38.1. Log version IDs, never raw keys

To confirm `v18` is active, an allowed version ID or key alias suffices. Never ship fingerprints derived from raw secret bytes into metrics.

### 38.2. Cardinality and sensitivity

Avoid raw `tenantId`, `userId`, token hashes, private IPs, or secret paths if they create sensitive or high-cardinality labels. Aggregate appropriately and lock down telemetry access.

### 38.3. Rotation drift alerts

~~~text
Secret active version = 18.
5% instances still report version 17 after cutover deadline.
DB authentication errors rise on new connections.
~~~

Investigate before revoking the old credential unless an active compromise requires emergency revocation.

### 38.4. Refresh SLOs

Define how quickly services must establish connections under a rotated credential. Measure time from new-version activation until full fleet adoption alongside error rates during the window.

## 39. Testing against leaks with synthetic secrets

An effective technique is planting a **synthetic canary credential** solely inside tests and asserting it never survives into the logging pipeline.

### 39.1. Fake marker with zero real privileges

~~~text
TEST_ONLY_SECRET_MARKER_9B4D7F8A
~~~

This marker is not a real password and must never be used in production.

### 39.2. Intentionally trigger failure paths

- Authentication failure.
- TLS handshake failure.
- Secret manager 403 / timeout.
- MongoDB query error.
- Redis connection refused.
- DynamoDB throttling.
- Serialization failure.
- Application config validation error.

### 39.3. Inspect every sink

Capture logs, traces, metrics, error responses, and CI outputs in the test environment. Assert that the synthetic marker never appears in any sink, while verifying safe diagnostic metadata still logs as expected.

### 39.4. Do not test only exact literal matches

Loggers or serializers can output secrets URL-encoded, Base64-encoded, JSON-escaped, or split into fragments. Test intentional variants in your suite without treating a passing test as proof that every leak format is impossible.

### 39.5. Never test with real secrets

Never deliberately provoke an error carrying a production password just to `grep` logs—that creates a real exposure. Use fake markers, least-privilege ephemeral credentials, and isolated environments.

## 40. Java test: asserting secrets never enter logs

Conceptual test:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public final class CredentialLoggingTest {
    @Test
    void configStringMustNotRevealSecret() {
        String marker = "TEST_ONLY_SECRET_MARKER_9B4D7F8A";
        SecretValue secret = new SecretValue(marker.toCharArray());

        String rendered = secret.toString();

        assertFalse(rendered.contains(marker));
        assertEquals("[REDACTED]", rendered);
    }
}
~~~

### 40.1. Testing `toString()` is only a small piece

Write integration tests exercising real exception paths, config reloads, and driver startups while inspecting actual appender output. A safe `toString()` will not stop a reflection-based JSON serializer from dumping private fields.

### 40.2. Test at the collector too

If telemetry collectors perform extra redaction, test both pre-collector and post-collector output to confirm raw secrets never leave the source. Never test only the final dashboard.

### 40.3. Verify useful logs are not lost

Assert that `errorCategory`, `operationClass`, `credentialVersion`, and `traceId` still appear. Turning off all logging to pass a leak test cripples operations.

### 40.4. In CI

Fail builds on hardcoded secret patterns, secret-scanning findings, or marker-leak regression tests. Scanners are not infallible, so pair them with code review and runtime tests.

## 41. Secret scanning and alert triage

### 41.1. Repository scanning

Detect AWS access key patterns, PEM private keys, tokens, passwords, and high-entropy strings across source files, commit history, and configs using approved internal scanners.

### 41.2. False positives

Test markers or hashes can trigger alerts. Maintain a transparent triage workflow rather than blindly ignoring entire test directories.

### 41.3. False negatives

Secrets split into fragments or encoded may evade signature rules. A clean scanner run is never proof of complete safety.

### 41.4. Scanning logs

Where permitted and properly protected, scan log streams for credentials or synthetic canaries. Never export PII-bearing logs to unapproved external scanners.

### 41.5. When a real secret is found

Never paste the raw secret into the incident ticket. Record secret type, location, timestamp, blast radius, and a safe artifact hash if helpful, then **rotate/revoke and investigate access**.

## 42. Runbook when credentials appear in logs

### Step 1 — Treat the credential as potentially exposed

Do not argue “probably nobody saw it” because the log was recent. Assess exposure based on access scope, retention, and your threat model.

### Step 2 — Stop further emission

Disable the leaking logging path via configuration or patch while keeping the service safe and available where possible. Be careful not to emit additional raw secret logs during debugging.

### Step 3 — Revoke and rotate

Revoke the exposed credential or trigger emergency rotation per severity. Issue a fresh DB credential and shift clients in a controlled manner; if active compromise is evident, prioritize immediate revocation.

### Step 4 — Determine full scope

Trace every destination the log reached: `stdout`, aggregators, dashboards, alert emails, exports, backups, and anyone with read access. Never assume deleting one live log line suffices.

### Step 5 — Investigate unauthorized access

Audit DB, secret manager, and KMS logs starting from the earliest possible exposure window, looking for anomalous network patterns or unusual IAM/DB role usage.

### Step 6 — Handle existing log copies

Per policy, lock down access, purge copies, or preserve protected forensic evidence while respecting immutable storage, retention schedules, and compliance obligations. Never claim all copies were erased without verification.

### Step 7 — Harden and prevent recurrence

Add synthetic-marker regression tests, safe-log DTOs, defense-in-depth redaction, strict driver-debug controls, and process safeguards.

### Step 8 — Incident report

Document the timeline, credential scope, blast radius, forensic evidence, exact revocation/rotation times, potentially impacted systems, accountable owners, and unverified assumptions.

## 43. When an encryption key is exposed: different from a credential leak

A leaked database password permits actions under a DB role. A leaked DEK lets an attacker decrypt previously copied ciphertexts even after losing database access.

### 43.1. Cut off current access

Revoke abused KMS/service permissions and secure key material; if a plaintext DEK leaked, revoking KMS access alone cannot invalidate DEK copies the attacker already extracted.

### 43.2. Identify affected ciphertexts

Using `keyVersion` and DEK scope, inventory affected records, backups, and snapshots. Avoid assuming one global key ID covers everything when DEK scopes actually differ.

### 43.3. Re-encrypt appropriately

If a KEK was exposed without clear DEK exposure, evaluate your threat model; if DEKs could have been unwrapped or leaked directly, rewrapping alone is insufficient. Mint new DEKs and perform controlled re-encryption.

### 43.4. Previously exfiltrated copies

Rotating keys today cannot secure ciphertexts and DEKs an attacker copied earlier. Assess disclosure and notification obligations under company policy and applicable regulations.

### 43.5. Preserve recovery capability

Balance containment with live data integrity, backups, restore drills, and retention. Destroying old keys prematurely destroys recoverability without undoing prior exfiltration.

## 44. A practical secrets management dashboard

A useful dashboard never displays raw secrets. It should answer:

~~~text
Credential coverage:
  92% pods on v18
   8% pods on v17 (retiring)

Fresh authentication:
  success 99.99%, error categories summarized

Rotation:
  candidate created / validated / active / old revoked

Data encryption:
  new writes use DEK v3
  7.2% historical records still use DEK v2

Security:
  unexpected secret reads: 0
  credential leak regression tests: passing
  upcoming certificate expiration: 21 days
~~~

These numbers are illustrative only, not live metrics from any real system.

### 44.1. Never display credential values

There is never a reason for a dashboard to show passwords, access keys, or plaintext DEKs to confirm rotation. Secret managers expose safe version/state metadata instead.

### 44.2. Separate availability from confidentiality

A rotation can tighten security while triggering auth errors. Dashboards must surface both; during an urgent leak, incident commanders may intentionally accept a brief availability hit.

### 44.3. Alert on upcoming deadlines, not only failures

A secret expiring in 48 hours without current errors still requires action. Waiting until connections fail is far too late.

### 44.4. Account for offline consumers

Stopped pods do not show up in active-version gauges; dormant batch jobs and workers may still hold stale configuration. Inventory must cover offline consumers.

## 45. Completion criteria for credential rotation

A change record can require:

- Candidate credential created inside the secret manager.
- New DB permissions verified equal to or narrower than approved policy.
- Fresh authentication check passing.
- TLS certificate/hostname verification confirmed enabled.
- Expected instances and batch jobs switched to the new version.
- Zero unauthorized or obsolete secret references in runtime config.
- Old connection pools drained or explicitly held under a bounded grace window.
- Auth failures, p99 latency, and retry rates within SLOs.
- Old credential revoked per schedule or incident policy.
- Audit trail and rotation record stored.
- For leak incidents, related logs, CI artifacts, and permissions remediated.

### 45.1. Do not mark complete merely because the manager label flipped

The secret manager may list `active=v18` while clients still use `v17`. Require evidence from fresh-connection metrics, fleet inventory, and DB audits.

### 45.2. Do not mark complete while `v17` fallbacks remain active

A client failing `v18` and falling back silently to `v17` hides migration bugs. Disable legacy fallbacks on schedule after transition.

### 45.3. Test revocation

In a controlled test, verify that revoked credentials cannot open **new authenticated sessions**. Existing sessions may behave differently; if immediate termination is required, define how active sessions/tokens are terminated.

## 46. Completion criteria for encryption key rotation

- New reader code supports both old and new key versions.
- All new writes use the active key exclusively.
- Every ciphertext carries version metadata, algorithm, and AAD contract.
- Key unwrap/decrypt permissions match workload/tenant scopes.
- Migration/re-encryption tracks checkpoints and handles concurrent updates safely.
- Record counts across old and new versions reconcile cleanly.
- Decryption errors, auth-tag failures, and KMS throttles remain within thresholds.
- Backups/snapshots remain restorable and decryptable.
- Old key is no longer used for new encryption past retirement.
- Retain vs destroy decision for the old key is approved after retention/legal-hold review.

### 46.1. Decrypt-only legacy keys can reasonably outlive rotation

Keeping an old decrypt-only key while historical records and backups remain is often intentional and sound. Enforce strict scoping and auditing rather than calling rotation “incomplete” simply because an old key is retained deliberately.

### 46.2. When a key was compromised

Completion criteria tighten: locate all impacted records, re-encrypt thoroughly, and execute disclosure/incident workflows—never close the incident based solely on passing unit tests.

## 47. Architecture decision: per-service or shared secrets?

### 47.1. One credential across all microservices

Simple initially, yet widens blast radius, blurs per-service auditing, and blocks rotating one consumer independently.

### 47.2. Separate service principals

Each service holds its own identity, role, and ACL; rotations isolate cleanly, audits map directly to services, and one leaked credential does not unlock every store.

### 47.3. Separate credentials per tenant

Valuable in high-isolation SaaS tiers, though it increases operational burden, identity count, rotation orchestration, and cost. Evaluate real requirements and backend limits before adopting.

### 47.4. Dynamic short-lived database credentials

Some secret manager / DB integrations issue leased ephemeral credentials. They shrink leak windows while introducing lease renewal, revocation, pool lifecycle, and clock-skew considerations.

### 47.5. Narrower privileges do not replace encryption

A read-only role can still read sensitive data if stolen. Evaluate confidentiality, authorization, and encryption together.

## 48. Impact of rotation on latency and availability

A rotation plan can trigger:

- Secret manager traffic spikes.
- KMS `GenerateDataKey`/`Decrypt` quota and latency pressure.
- Connection pool churn.
- Extra TLS handshakes.
- Authentication backend load.
- Driver retry storms on auth mismatches.
- Cache cold starts.
- Batch-job reconnection bursts.

### 48.1. Throttle the rollout

Rather than having 500 pods refresh and rebuild pools in one second, roll out in waves with jitter—provided emergency revocation deadlines still hold.

### 48.2. Pool draining

In-flight transactions need time to finish. Avoid snapping old pools mid-commit where possible; where forced, ensure application code handles outcome ambiguity.

### 48.3. Never mask rotation failures with retries or timeouts

If authentication failures climb, do not retry blindly forever or inflate timeouts and declare victory. Distinguish invalid credentials from transient secret-manager/network blips.

### 48.4. Capacity testing

Load-test peak connection churn and KMS call rates in staging using non-production secrets and synthetic data. Watch quotas, retries, and p99 latency.

## 49. NoSQL backups, exports, and sensitive data

A NoSQL snapshot can hold:

- Ciphertext and wrapped DEKs.
- Credentials stored inadvertently as application data.
- Legacy key-version metadata.
- User access tokens and session objects.
- PII and audit trails.

### 49.1. Encryption at rest is not always sufficient

Disk/server-side encryption mitigates physical media theft and raw storage access; any principal authorized to read/decrypt the snapshot still gets the data. IAM, backup policies, and client-side encryption play distinct roles.

### 49.2. Ensure restores have the right keys

If backups are encrypted under a separate KMS key from live production runtime, restore drills need proper permissions, key retention, and cross-account/region access. Never copy raw key material across environments manually.

### 49.3. Export dumps and migration staging files

A migration script writing documents to JSON dumps can expose tokens and PII on unprotected disks. Use encrypted staging, short retention, strict RBAC, and verified post-run cleanup.

### 49.4. Secrets stored as application data

If your app stores customers' third-party API tokens inside MongoDB, they remain secrets—not “ordinary data”—even inside the database. Apply proper encryption, tenant isolation, rotation, and zero raw query/log exposure.

## 50. Distinguishing secret protection, access control, and data protection

| Layer | What it protects | Example |
|---|---|---|
| Secret management | Who retrieves credentials, when, and which version | Vault/secret manager, audit logs |
| Authentication | Caller's verified identity | DB SCRAM, IAM, mTLS |
| Authorization | Operations caller may execute | MongoDB roles, DynamoDB IAM, Redis ACLs |
| Transport encryption | Data in motion on the wire | TLS, mTLS |
| Storage encryption | Copies at rest on disk | Provider/server-side encryption at rest |
| Application encryption | Sensitive fields before entering DB | Envelope encryption |
| Safe observability | Keeping secrets/PII out of telemetry | Allowlist logs, sanitized traces |
| Operational lifecycle | Rotation, revocation, testing, and recovery | Key versions, cutovers, incident runbooks |

### 50.1. No single layer replaces the others

TLS does not stop an app from logging passwords. A secret manager does not stop a superuser credential from dropping every collection. Encryption at rest does not protect plaintext data returned by an API to an unauthorized user.

### 50.2. End-to-end defense

Sound design applies consistent security principles from development and deployment through runtime, backups, monitoring, and incident response.

## 51. Pre-release checklist for Java + NoSQL applications

### 51.1. Secret sources

- Zero raw credentials in Git, container images, or CI artifacts?
- Secret managers / workload identities scoped to least privilege?
- Separate secrets and roles across dev/staging/prod?
- Documented owners plus scheduled or threat-driven rotation triggers?

### 51.2. Runtime

- DB connections require TLS with certificate and hostname verification?
- Zero credentials in CLI flags or logged URIs?
- SDK/driver refresh and pool-cycling lifecycles defined for rotation?
- Clear policy when the secret manager is temporarily unreachable?

### 51.3. Cryptography

- Clear separation between credentials, KEKs, DEKs, and signing keys?
- Key IDs/versions stored alongside every ciphertext?
- Nonces, AAD, and algorithms built on vetted libraries?
- Dual-reader/single-writer rotation and checkpointed migrations?
- Older backups verified decryptable after key retirement?

### 51.4. Logging and telemetry

- Allowlist log DTOs rather than stringifying configs or request bodies?
- Exceptions, stack traces, and DB profiler logs reviewed for leaks?
- Sensitive headers, bodies, and query params excluded from capture?
- Tracing baggage and metric labels free of secrets and high-cardinality PII?
- Log retention, RBAC, audit trails, and exports governed?

### 51.5. Testing and operations

- Secret scanners active in CI?
- Synthetic-secret leak tests covering exception paths?
- Fresh-connection canaries run after rotation?
- Alerts configured for secret version drift, auth errors, and expiring certs/keys?
- Owned leak/compromise runbooks and manual remediation procedures?

## 52. Exercise 1 — classifying sensitive data

A service configuration contains:

~~~text
mongodbHost: db.example.invalid
mongodbUsername: orders-reader
mongodbPassword: <SECRET>
awsRegion: ap-southeast-1
awsSessionToken: <SECRET>
kmsKeyId: alias/orders-key
plainDataEncryptionKey: <SECRET_BYTES>
certificateSerial: example-serial
tlsPrivateKey: <PRIVATE_KEY>
~~~

1. Which fields are direct secrets?
2. Which fields are non-secret values that still require internal information-control policies?
3. Given permission to log only `databaseType`, `operationClass`, and `credentialVersion`, write a safe log JSON event.
4. Why does Base64-encoding `mongodbPassword` fail to protect it?
5. If the secret manager loses connectivity while runtime still holds a valid credential, what conditions should determine fail-open vs fail-closed behavior?

## 53. Exercise 2 — spotting flaws in Java logging

Code:

~~~java
public record DbConfig(
        String uri,
        String username,
        String password
) {}

logger.debug("Connecting with {}", config);
~~~

1. Why can the default record `toString()` leak secrets?
2. How does the risk change if `logger.debug` becomes `logger.error`?
3. Why is Lombok `@ToString.Exclude` insufficient when an exception embeds the URI?
4. Design a `SafeDbAuditEvent` containing only allowlisted fields.
5. Write a JUnit test with a synthetic marker asserting the rendered log object never leaks it.

## 54. Exercise 3 — URIs and percent-encoding

An app uses:

~~~text
mongodb+srv://<USER>:<PASSWORD_ENCODED>@cluster.example.invalid/orders
rediss://<USER>:<PASSWORD_ENCODED>@cache.example.invalid:6380
~~~

1. Why does percent-encoding a password not make the URI safe to log?
2. If a log collector masks only `password=...`, does it redact URI userinfo sections?
3. Design a method to log safe metadata without logging or even parsing raw secret-bearing URIs on log paths.
4. Where outside the Java app might raw URLs be logged?
5. If this URI appears in CI output, how must it be handled as a secret leak?

## 55. Exercise 4 — IAM and workload identity

A Java service only needs `GetItem` and `Query` on the `Orders` DynamoDB table plus read access to one secret used for another system.

1. Why prefer a workload identity/role over static AWS access keys in config?
2. Propose a minimal IAM scope for the DynamoDB table and target secret ARN.
3. Why does `DefaultCredentialsProvider` not restrict privileges on its own?
4. If the host environment exposes broad static env credentials, can the provider chain pick them up?
5. How does rotation of temporary credentials differ from static key rotation?
6. Which signing artifacts should never be logged when the AWS SDK signs requests?

## 56. Exercise 5 — MongoDB rotation with connection pools

A fleet has 40 Java pods, each holding a `MongoClient` and connection pool. The secret manager's active password is `v7`; you need to rotate to `v8` without downtime.

1. Sketch the sequence: create candidate, validate, roll out, switch pools, revoke `v7`.
2. Why must `v7` not be revoked before every pod acquires `v8`?
3. Why is watching query success on warm pooled connections insufficient?
4. Design a fresh-auth canary check.
5. If 2 batch jobs are currently offline, how do you prevent them from booting with `v7` a week later?
6. Propose metrics covering `credentialVersion`, auth failures, and connection establishment.
7. If `v8` breaks after `v7` was already revoked, should you perform an emergency forward rotation or try reinstating `v7`?

## 57. Exercise 6 — Redis ACLs and logging

A platform shares one default all-privilege Redis user across 10 microservices.

1. What is the blast radius if that password leaks?
2. Outline how to split ACL users by service/operation and key pattern.
3. With `rediss`, what certificate verification checks are still required?
4. Why can Redis `MONITOR` expose session tokens?
5. During Redis credential rotation, how do you verify fresh client connections?
6. Why are Redis cache key TTLs unrelated to ACL password lifecycles?

## 58. Exercise 7 — Cassandra service accounts

A Java service only reads `orders_by_customer` yet connects using a database admin role.

1. Design an appropriate least-privilege role and read grants.
2. What does a secret manager help with, and what does it fail to mitigate, if that admin credential leaks?
3. If the deployment uses mTLS, what additional secrets must be managed?
4. When rotating a CA, do you update client trust stores first or server certificates first under a zero-downtime rollover plan?
5. If existing `CqlSession` connections stay alive while new connections fail, which metric catches it?
6. What metadata can you log to diagnose TLS failures without emitting private keys?

## 59. Exercise 8 — envelope encryption

A NoSQL document contains:

~~~text
keyVersion=dek-v2
algorithm=AES-256-GCM
encryptedDEK=<ENCRYPTED_BYTES>
nonce=<NONCE_BYTES>
ciphertext=<CIPHERTEXT_BYTES>
~~~

1. How do the roles of DEK and KEK differ?
2. Why is a wrapped DEK not equivalent to a plaintext DEK?
3. How does AAD catch ciphertext transplanted from Tenant A to Tenant B?
4. Why must a nonce never be reused with the same key?
5. If KMS `Decrypt` access is revoked, how must the app fail?
6. Which metadata fields may be logged safely per policy?

## 60. Exercise 9 — rewrap vs re-encrypt?

An application stores DEK `v1` wrapped by KEK A and wants to migrate from KEK A to KEK B. In a separate scenario, plaintext DEK `v1` is suspected compromised.

1. When rotating only the KEK, can you rewrap without re-encrypting the underlying ciphertext data?
2. If DEK `v1` leaked, is rewrap-only enough?
3. What operational costs does full re-encryption introduce?
4. Why must ciphertexts carry key version metadata?
5. With 100 million documents, how should you design checkpointed batch migration?
6. How do you avoid overwriting a concurrent user update occurring between read and rewrite?

## 61. Exercise 10 — legacy keys and backups

Production migrated all live records from DEK `v1` to `v3`, yet snapshots from six months ago still contain `v1` ciphertext.

1. Should `v1` be destroyed immediately?
2. Which backups and archives must be inventoried before destroying a key?
3. Design a restore drill using properly scoped permissions.
4. Once snapshots expire past retention and are verified gone, what checks govern safe key destruction?
5. If historical data was exfiltrated alongside DEK `v1` earlier, does rotating keys today undo that exposure?
6. Why is logging a key ID fundamentally different from logging raw key material?

## 62. Exercise 11 — Spring Boot Actuator

A team enables Actuator `env` and `configprops` in production and leaves them open on the internal network because “defaults mask values.”

1. Why is relying blindly on defaults across Spring Boot versions unsafe?
2. How should authentication, RBAC, and network exposure be locked down?
3. What safe health details should a MongoDB health indicator return?
4. Should raw full exception messages be returned to debug auth failures?
5. When an incident requires a heap dump, what artifact-handling controls minimize risk?
6. Design a synthetic-secret test asserting no sensitive value appears in diagnostic outputs.

## 63. Exercise 12 — insufficient logging filters

A masking filter matches:

~~~text
password=...
Authorization: Bearer ...
~~~

Meanwhile a developer logs:

~~~java
logger.info("Config JSON {}", objectMapper.writeValueAsString(config));
~~~

1. Why can regex masking miss nested JSON `password` fields?
2. Does the filter catch a Base64-encoded password?
3. Design a replacement allowlist log DTO.
4. Why might collector-side filters fail to protect console/stdout sinks?
5. Use a synthetic test marker to verify multiple log sinks.
6. If someone disables all logging just to pass the leak test, what operational visibility disappears?

## 64. Exercise 13 — OpenTelemetry and high-cardinality metrics

An engineer attaches these attributes:

~~~text
db.operation = orders.insert
db.password = <SECRET>
enduser.email = <PERSONAL_EMAIL>
app.credential.version = v18
app.error.category = AUTH_FAILED
~~~

1. Which field must never enter a trace under any circumstance?
2. Which field is still sensitive/PII despite not being a password?
3. Which fields are suitable for aggregate dashboards under policy?
4. Why does 1% trace sampling fail to solve secret leakage?
5. What problems arise from attaching raw `userId` or `secretId` as metric labels?
6. Design an allowlisted set of span attributes for a database authentication failure.

## 65. Exercise 14 — CI leak and rotation

A developer accidentally commits `application-prod.yml` containing a MongoDB password, then deletes that line in the next commit.

1. Why can the secret still survive across Git history, forks, and CI caches/logs?
2. Should the first priority be rewriting Git history or revoking the credential? Why?
3. Which copies must be inventoried?
4. If logs captured the credential, what retention and access restrictions apply?
5. How do you strengthen CI secret scanning and review gates?
6. If the exposed credential held a superuser role, how should DB audits be reviewed?
7. Draft an incident summary without pasting the plaintext password into the ticket.

## 66. Exercise 15 — Secret manager outage under IAM

A Java service depends on the secret manager for its MongoDB password. After a network outage, running instances retain a valid cached credential while new instances fail to boot.

1. Define fail-open vs fail-closed choices based on workload and risk.
2. What TTL/maximum age and refresh policy should govern in-memory cached secrets?
3. Should the service ever fall back to a hardcoded password inside the image?
4. Can existing connections stay active while the secret manager is temporarily unreachable?
5. Once rotation revokes the old password, what happens to stale cached credentials?
6. How should dashboards distinguish `secret_refresh_failure` from `db_auth_failure`?

## 67. Exercise 16 — concurrent user updates and re-encryption

A rotation worker reads document `v10` to re-encrypt `contactEncrypted`. Simultaneously, a user request updates `contactEncrypted` at `v11`.

1. What goes wrong if the worker overwrites the entire document from its `v10` snapshot?
2. Design a conditional update checking `version=10` or comparing current ciphertext metadata.
3. If CAS fails, what should the worker do?
4. Why can `createdAt` never be trusted to infer key version?
5. If `v11` already encrypted using the new DEK, does the worker still need to re-encrypt `v11`?
6. How do you track migration conflicts and retry counts without logging ciphertext?

## 68. Exercise 17 — rotation canary and rollback

An operations team has:

~~~text
Credential v17: active, 100 pods use it.
Credential v18: candidate.
Rotation window: 30 minutes.
Batch jobs: some run only once per day.
~~~

1. List the consumer inventory that must be gathered beforehand.
2. Design fresh-auth and permission verification checks.
3. Choose rollout waves and monitoring metrics.
4. What criteria must pass before revoking `v17`?
5. If `v18` fails authentication while `v17` is still alive, how do you roll back safely?
6. If `v17` is suspected compromised, how does the priority order shift?
7. Why can an offline daily batch job undermine rotation completion?

## 69. Exercise 18 — multi-layer log leakage

An admin request causes the application to emit:

~~~text
App stdout: MongoDB URI with credentials
Collector: ingests stdout
Dashboard: searchable for 30 days
Alert email: includes offending log line
Archive: stores immutable logs for one year
~~~

1. In how many distinct places does the secret now live?
2. Does deleting the dashboard record eliminate the exposure?
3. Plan immediate revocation and rotation.
4. Inventory which groups/accounts had potential read access.
5. Which artifacts must be preserved cleanly for incident forensics?
6. Design policy-compliant handling for immutable archives and alert emails.
7. Specify a regression test preventing URIs with userinfo from ever being logged.

## 70. Exercise 19 — auditing secrets and keys

Audit a service using:

~~~text
MongoDB: username/password
Redis: ACL password
DynamoDB: IAM role
Data encryption: KMS KEK + DEK per tenant
Tracing: OpenTelemetry
Logs: centralized
Backups: weekly snapshots
~~~

Build an audit matrix covering:

1. Which secret/key exists and who owns it?
2. Where is it issued, who may read it, and what is its lifetime?
3. Which consumers and connection pools hold the credential?
4. How does rotation handle versioning, overlap, and failover?
5. Which datasets or backups still require legacy keys on restore?
6. Through which fields could logs, traces, or metrics leak secrets?
7. Which alerts and tests prove controls remain effective?
8. What is the emergency-revocation vs availability policy for each secret class?

## 71. Exercise 20 — end-to-end security architecture design

A multi-tenant Java SaaS platform runs on Kubernetes: MongoDB stores Orders, Redis caches Sessions, DynamoDB tracks idempotency claims, and KMS encrypts contact fields.

Design requirements:

1. Workload identities and IAM scopes per service.
2. Secret sources and runtime injection without hardcoding.
3. TLS, authentication, and ACLs per NoSQL backend.
4. Rotation workflows for DB passwords, Redis ACLs, and client certificates.
5. Envelope encryption metadata and tenant-binding AAD.
6. Data key versioning, dual-reader/single-writer rollouts, and rewrap/re-encrypt flows.
7. Safe migration avoiding overwriting concurrent user updates.
8. Restoring and decrypting historical backups.
9. Safe logging design across Java, gateways, tracing, and DB profilers.
10. Synthetic secret leak tests and Git/CI scanning.
11. Dashboards for rotation state, auth failures, KMS errors, and deprecated key versions.
12. Incident response when both a credential and a plaintext DEK leak simultaneously.

## 72. Summary

**Secrets management in NoSQL systems goes far beyond hiding passwords in a configuration file.** Every secret has a full lifecycle from issuance, storage, and runtime use through rotation and revocation; encryption keys are additionally tied to historical data and backups; and logging pipelines quietly replicate leaked credentials beyond control unless built safely from the start.

Key principles:

1. **Classify every secret accurately.** DB passwords, tokens, access keys, mTLS private keys, DEKs, and KEKs have distinct purposes, blast radii, and rotation workflows.
2. **Prefer workload identity and secret managers.** Minimize static credentials, audit secret access, isolate dev/staging/prod, and enforce least privilege.
3. **Never hardcode or bake secrets into artifacts.** Guard Git history, Docker layers, CI logs, IaC state, and developer workstations.
4. **TLS, authentication, and authorization are independent layers.** A secret manager never makes a superuser credential safe, and TLS does not stop apps from logging passwords.
5. **Credential rotation requires a controlled dual-active overlap.** Mint the candidate, validate fresh auth, cycle client pools, verify fleet health, then revoke old—switching to emergency revocation when compromised.
6. **Rotating a DB password does not rotate encryption keys.** Keep credential rotation separate from DEK/KEK lifecycles and data re-encryption.
7. **Envelope encryption needs complete metadata.** Store key version, wrapped DEK, algorithm, nonce, authentication tag, and AAD contracts using reviewed crypto libraries/SDKs.
8. **Rewrap differs from re-encrypt.** KEK rotation may leave data ciphertext intact; DEK compromise usually demands minting a new DEK and re-encrypting affected data.
9. **Key rotation requires backward-read compatibility.** Deploy multi-version readers before switching writers; run checkpointed, CAS-protected migrations with consistency checks.
10. **Never destroy old keys too early.** Historical records and backups may still need decryption; base retirement and destruction on restore drills and retention reviews.
11. **Never log raw secrets at any log level.** SLF4J placeholders, Java `toString()`, stack traces, URIs, full HTTP payloads, debuggers, and driver command loggers can all leak.
12. **Allowlist logging beats regex blocklists.** Emit only approved diagnostic fields, treating collector masking strictly as defense in depth.
13. **Logs, traces, and metrics are access-controlled data.** Strip PII, high-cardinality IDs, raw queries, `Authorization` headers, tracing baggage, and secret-manager payloads.
14. **Instrument rotation using non-secret metadata.** Track credential versions, fresh-auth success, expirations, deprecated-key counts, KMS error categories, and audits without exposing key bytes.
15. **Verify leak prevention with synthetic markers.** Cover exception paths, CI, collectors, Actuator, and driver logging—never use real production secrets as test fixtures.
16. **When a credential leaks, prioritize revocation/rotation and scope investigation.** Deleting a log line or commit never erases distributed copies.
17. **When a DEK leaks, exposure persists across previously copied ciphertexts.** Assess full scope, re-encrypt appropriately, and run incident response rather than merely swapping an alias.
18. **Balance security and availability deliberately.** Graceful overlap serves routine rotations; urgent confidentiality compromises may require cutting off access under controlled downtime.

Closing design question:

> **“Who uses this secret or key, where do copies live, can it ever leak into logs or backups, and when immediate rotation or revocation strikes, how do we lock out unauthorized access without losing the ability to read legitimate data?”**







