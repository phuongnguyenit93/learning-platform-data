# Keeping Credentials in Secret Configurations and Supporting Safe Rotation

## 1. Problem: Credentials Are an Operational Dependency with a Lifecycle

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications connect to NoSQL models such as MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Successful connections normally require credentials: usernames/passwords, tokens, certificates/private keys, granted identities, or a combination of these factors. Within the **Access Security** chapter, this lesson addresses two questions harder than "put the password in `application.yml`":

1. **Where do credentials live and who is permitted to read them**, so they do not leak into source code, logs, images, backups, or support channels?
2. **When credentials are rotated or revoked**, how do applications and connection pools adopt the new version without causing outages, retaining the old version indefinitely, or corrupting in-flight operations?

A Java service may hold dozens of long-lived MongoDB connections, Redis connections, Cassandra sessions, and Neo4j driver sessions. Changing a value in a secret store **does not automatically re-authenticate already open connections**. Without a transition workflow, a routine rotation can turn into a widespread outage.

### 1.1. Real-World Scenarios

- A database password leaks in logs and must be revoked urgently.
- An employee or application no longer needs permission to read an old tenant's data.
- Organizational policy mandates periodic credential rotation.
- An mTLS certificate is about to expire and a new certificate must be issued.
- A Kubernetes Secret is updated, yet existing pods keep using the old value.
- A connection URI containing username/password gets recorded in tracing.
- A client drops a connection and reconnects using the old password after old privileges were revoked.
- A 2-hour batch worker holds an old session while rotation happens.
- Vault/secrets manager temporarily goes down; the application must decide whether to continue with still-valid credentials or fail closed.

### 1.2. Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish secret, credential, identity, authorization, certificate, and secret reference.
2. Identify where credentials can leak outside source code.
3. Structure Java/Spring Boot configuration so secret values are never stored in the repository.
4. Choose secret-delivery methods via secrets managers, workload identities, volume mounts, or environment variables with clear trade-offs.
5. Restrict access permissions at both the secret store and the target database.
6. Design credential rotation with overlap windows, verification, and rollback capability.
7. Understand connection pool/driver lifecycles in MongoDB, Redis, Cassandra, and Neo4j.
8. Distinguish reloading a config value from recreating clients/sessions and existing connections.
9. Handle authentication failures, secrets manager outages, expiration, and secret revocation.
10. Test zero-downtime rotation, read/write correctness, observability, and incident response.

## 2. Core Concepts: Secret, Identity, Credential, and Permissions

| Concept | Example | Role |
|---|---|---|
| Workload identity | Kubernetes ServiceAccount, cloud IAM role | Identifies **which application** is requesting access |
| Credential | Password, access token, private key | Proof presented during authentication |
| Secret | Sensitive value requiring protection | Includes credentials and possibly keys/API secrets |
| Secret reference | Name/path/ARN identifying a secret | Locates the secret, **not** the secret value itself |
| Authentication | Verifying identity using a credential | "Who are you?" |
| Authorization | Role/privilege/ACL inside the DB | "What are you allowed to read/write?" |
| Rotation | Creating/issuing and switching to a new credential | Controlled credential replacement |
| Revocation | Invalidating the old credential | Prevents authentication with the old version |
| Lease/TTL | Validity window of a dynamic token/secret | Determines when renewal is needed |
| Trust anchor | Trusted root CA/certificate | Verifies the server/certificate chain |
| Audit event | Who accessed, updated, or revoked a secret | Evidence for operations |

**Secret names must not be treated as strictly non-sensitive**, because paths/names can reveal environment names, tenants, or architecture. Protect metadata appropriately and never place actual secret values into logs or tickets.

### 2.1. Fetching a Secret Does Not Imply Permission to Use Data

A service may be authorized to read a secret in Vault while the database still rejects it because the user was revoked or lacks the right role. Conversely, a DB user may hold broad privileges while the secret store only releases credentials to attested workloads. **Two independent authorization layers** must both be right.

### 2.2. Lifecycle Principle

~~~text
IDENTITY ESTABLISHED
  -> SECRET AUTHORIZED
  -> SECRET RETRIEVED / LEASED
  -> CLIENT INITIALIZED
  -> CONNECTION AUTHENTICATED
  -> DATABASE OPERATIONS AUTHORIZED
  -> SECRET REFRESHED / ROTATED
  -> OLD CONNECTIONS DRAINED
  -> OLD CREDENTIAL REVOKED
  -> AUDIT / RECOVERY
~~~

Success at one step does not guarantee subsequent steps have completed.

## 3. Threat Model: Where Do Secrets Usually Leak?

Do not look only for passwords in source files. Credentials also surface through:

- Git history, pull request diffs, commit messages, code reviews, and CI artifacts.
- <code>application.yml</code> packaged inside JARs/container images.
- Dockerfile <code>ENV</code>/<code>ARG</code> instructions, build logs, or image layers.
- Environment variables exposed via process inspection, crash reports, debug tools, or config-collection systems.
- Command-line arguments visible in process lists and shell history.
- Exception stack traces containing full connection URLs.
- Application logs, HTTP access logs, and debug SQL/Cypher/CQL/BSON traces.
- APM/tracing tags, metric labels, and profiling/heap dumps.
- Admin APIs such as <code>/actuator/env</code>, config endpoints, or bean property dumps.
- Secret volumes with overly broad permissions, improper file modes, or backups/snapshots.
- Notebooks, local development <code>.env</code> files, tickets, chat messages, and screenshots.
- Network channels lacking TLS verification, misconfigured proxies, or disabled certificate validation.
- Credentials shared across multiple apps, environments, clusters, or tenants.

### 3.1. Security Objectives

**Confidentiality:** prevent credentials from leaking beyond authorized parties.

**Integrity:** prevent attackers from altering endpoints/credentials/CAs so the app connects to the wrong database or accepts fake secrets.

**Availability:** ensure rotation does not take the service down via expiration, distribution failures, or simultaneous pool re-initialization.

**Auditability:** determine which workload uses which credential, when rotation finished, and whether old secrets were revoked.

**Recoverability:** maintain recovery plans when the secret store temporarily fails or a new credential malfunctions.

### 3.2. Trust Boundaries and Secret Delivery Path

~~~mermaid
flowchart LR
    W["Java workload identity"] --> A["Authenticate to secret manager"]
    A --> S["Secret manager / PKI"]
    S -->|Encrypted transport + authorization| J["Java secret provider"]
    J --> C["NoSQL client lifecycle"]
    C -->|TLS + DB authentication| D["NoSQL database"]
    R["Audit / alerts"] -.-> A
    R -.-> S
    R -.-> C
~~~

Never pass credentials directly via public HTTP requests, user-controlled query parameters, or unprotected source-control CI variables when safer dedicated channels exist.

## 4. Core Principles Before Choosing Technologies

1. **No hardcoding:** never write secret values in Java source, committed YAML, public test fixtures, or Dockerfiles.
2. **Least privilege:** app credentials hold permissions only for exact operations, databases, collections/keyspaces/graphs; never use admin accounts routinely.
3. **Narrow scope:** separate by service, environment, workload identity, and tenant when required; avoid shared passwords.
4. **Short-lived when feasible:** workload identities/ephemeral tokens/certificates shrink abuse windows, provided reliable refresh is implemented.
5. **Encryption in transit:** verify TLS hostnames, certificate chains, and trust anchors; never disable verification "just to make it run."
6. **Protect at rest:** secrets manager encryption, KMS, storage ACLs, backup policies, and file permissions.
7. **Zero exposure:** never print secrets into logs, exceptions, metrics, traces, monitoring, actuator endpoints, or screenshots.
8. **Safe rotation:** test new credentials before revoking old ones; verify all consumers have switched.
9. **Fail predictably:** never fall back to hardcoded/default credentials or broad privileges when secret fetching fails.
10. **Evidence:** measure credential versions at a **non-sensitive** level, active clients/pools, auth failure rates, and rotation completion.
11. **Recovery:** maintain runbooks for recovering when secrets manager, IAM, PKI, or database authentication fails.
12. **Lifecycle ownership:** assign clear owners responsible for updating driver clients, TLS contexts, and connection pools.

### 4.1. Do Not Equate "Encrypted" with "Safe Secrets Management"

A `password: ENC(...)` value in Git solves nothing if the decryption key also sits in the repository, image, or uncontrolled shared environment variables. Know who holds the key, where decryption occurs, who can read plaintext, and how to rotate both the credential and the encryption key.

### 4.2. "Secrets Are Never in Memory" Is an Unrealistic Promise

An application authenticating with a password or token must possess the plaintext or credential-use capability in memory at some point. The goal is to **minimize exposure surface and lifetime**, avoid redundant copies, avoid logging, restrict heap dumps, and use controlled secret provider/driver lifecycles. In Java, immutable `String` values are hard to wipe proactively; `char[]`/`byte[]` can be cleared at appropriate boundaries, though internal SDKs may still copy them.

## 5. Comparing Credential Sources

| Source | Advantages | Risks/Limitations | Best Fit |
|---|---|---|---|
| Hardcoded Java/YAML in Git | Easy to demo | Leaks in history/images, hard to rotate | **Never use for real secrets** |
| Local development secret store | Easy local development | Depends on workstation protection | Managed development setups |
| Environment variable | Simple 12-factor integration | Exposed via debug/process/env dumps; typically no hot-reload | Small deployments rotating via restart |
| Mounted secret file | File can be updated via deployment mechanisms | File permissions, projection lag, watcher/reload complexity | Containerized workloads |
| Kubernetes Secret | Distributes into Pods | Base64 is not encryption; requires RBAC/encryption/rotation policy | Kubernetes when properly hardened |
| Vault/central secrets manager | ACLs, auditing, versioning, dynamic credentials per backend | Depends on availability, token/identity bootstrap, API limits | Multi-workload systems |
| Cloud secrets manager | IAM/KMS/auditing, managed versioning | Regional scope, pricing, rate limits, propagation, lifecycle | Cloud-native workloads |
| Cloud IAM/workload identity | Avoids static passwords where backend supports it | Token expiry/re-auth, role drift | Preferred when feasible |
| PKI/mTLS certificate | Cryptographic identity authentication | Cert/key rotation, CA trust rollover | Service-to-service and supporting DBs |

No single delivery method is "strongest" for all backends. Key selection criteria are **workload identity**, authorization, client/driver rotation support, and recovery time.

### 5.1. Are Environment Variables Always Forbidden?

No. In controlled runtimes, env vars can be a pragmatic delivery channel. However, never treat them as absolute secrets: users/processes able to inspect environments or dump processes can read them. More importantly, updating a Kubernetes Secret consumed via env vars **does not update the environment of a running process**. Rolling restarts or another client reload mechanism are normally required.

### 5.2. Do Secret Volumes Reload Automatically?

Kubernetes may update projected Secret volumes after a delay via watch/cache/kubelet mechanics, yet a Java app will not re-read files and rebuild clients automatically just because a file changed. `subPath` mounts also have projection update restrictions. File-based secrets require explicit refresh/rollout mechanisms, rotation testing, and strict file permissions.

### 5.3. Kubernetes Secrets Are Not Encrypted Just Because of Base64

In Kubernetes YAML, `data` holds Base64-encoded values to represent bytes, **not to protect confidentiality**. Real protection requires API/RBAC controls, etcd/KMS encryption at rest when configured, admission policies, namespace/workload access limits, and restricting dumps/log backups.

## 6. A Sensible Secret Configuration Flow for Java/Spring Boot

Separate two configuration groups:

- **Non-secret config:** cluster addresses, database/collection/keyspace, timeouts, pool sizes, TLS mode, secret reference.
- **Secret material:** password/token/private key, or a reference enabling the system to fetch them via an authenticated identity.

Example structure containing no credentials:

~~~yaml
app:
  stores:
    mongo:
      hosts: "mongo-a.internal.example:27017,mongo-b.internal.example:27017"
      database: "orderdb"
      tls-enabled: true
      secret-ref: "services/order-api/prod/mongodb"
      connect-timeout: 5s
    redis:
      host: "redis.internal.example"
      port: 6379
      tls-enabled: true
      secret-ref: "services/order-api/prod/redis"
~~~

Names/hosts here are examples only. Never put secret values in `secret-ref`, and never assume "internal" means TLS verification is unnecessary. Never create a `spring.config.import` pointing to a plaintext secret file inside a source-controlled repository.

### 6.1. Dependency Injection Architecture

~~~mermaid
flowchart TD
    A["App config (non-secret)"] --> C["Client factory"]
    B["SecretProvider: workload identity"] --> C
    C --> D["MongoClient / RedisClient / CqlSession / Driver"]
    E["Rotation coordinator"] --> B
    E --> C
    C --> F["Connection pools / sessions"]
    F --> G["DB operations"]
~~~

Business services should depend on repositories/DAOs or safe client wrappers rather than passing passwords as parameters across business layers. The secret provider manages cache TTL, retries, failure policies, auditing, and version metadata.

### 6.2. Configurations Must Not Log Whole Objects

Records using `@ConfigurationProperties` or Lombok `@ToString` can print passwords if credentials are kept inside the object. On beans holding secrets, avoid `toString()`/serialization; actuator endpoints must enable masking/sanitization and be access-restricted. Do not rely solely on `@JsonIgnore` assuming every logger or IDE dump will mask fields.

### 6.3. Profiles and Environments

Separate dev/staging/prod into distinct workload identities, secret references, and DB users. Never use production passwords in integration tests or notebooks; never copy production databases to dev without scrubbing sensitive data and adjusting permissions.

## 7. Safe Secret Provisioning: Provider, Cache, and Metadata

A simple Java interface:

~~~java
import java.time.Instant;

public interface SecretProvider {
    SecretMaterial load(String reference);
}

public record SecretMaterial(
        String versionId,
        String username,
        char[] password,
        Instant expiresAt
) {
    public SecretMaterial {
        if (versionId == null || versionId.isBlank()) {
            throw new IllegalArgumentException("missing secret version");
        }
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("missing username");
        }
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("missing credential");
        }
        password = password.clone(); // Do not retain caller's reference.
    }

    @Override
    public char[] password() {
        return password.clone();     // Caller manages the copy it receives.
    }
}
~~~

This is an illustrative abstraction; a production implementation must clarify `char[]` ownership/lifecycle, thread safety, wiping, exceptions, and secret versions. Java `record` auto-generates `toString()`: for `char[]`, default array `toString()` does not print contents directly, yet **never rely on that to protect secrets**; avoid logging secret objects altogether and consider custom secret holders with no leaking serialization/`toString()`.

### 7.1. Avoid Infinite Caching

A secret provider can cache credentials in memory to avoid calling the secrets manager on every query, provided it:

- Has a TTL or rotation subscription/notification.
- Supports proactive refresh.
- Never silently returns expired credentials.
- Limits concurrent refreshes (single-flight) to prevent refresh storms.
- On secrets manager errors, uses cached values only while still valid under policy.
- Never falls back to old revoked credentials when refresh fails.
- Records metrics for version metadata, refresh age, and failure counts—**never** plaintext.

### 7.2. Returned Secrets Must Include Operational Metadata

A secret record can hold `username`, `password/token`, `versionId`, `expiresAt`, `audience/scope`, and optional CA/certificate references. Avoid bundling multiple credentials with different lifecycles into a single JSON blob that rotates all-at-once if doing so increases blast radius.

### 7.3. Secrets Are Not Business Input

HTTP users must never specify `secretRef`, `dbHost`, `authMechanism`, or credentials for the service to use arbitrarily. Secret references must originate from trusted configuration/authorization scopes; otherwise, SSRF, cross-tenant access, or unauthorized secret reads can occur.

## 8. Connection Configuration Without Exposing Passwords in URIs

A common anti-pattern:

~~~text
mongodb://myUser:myPassword@mongo.internal.example:27017/orderdb
redis://:myPassword@redis.internal.example:6379
bolt://neo4j:myPassword@neo4j.internal.example:7687
~~~

These strings are **risk-illustration patterns**, not URLs to log. If usernames/passwords contain special characters, URI encoding can also cause bugs if mishandled. Worse, URIs readily leak in exceptions, config dumps, or traces. Pass authentication through the driver's dedicated config API or a secret-aware client factory, and never print it.

### 8.1. Never Pass Secrets on the Command Line

~~~text
java -jar service.jar --db.password=...  # DO NOT DO THIS
mongosh "mongodb://user:password@host"     # PROCESS/SHELL HISTORY RISK
~~~

Some CLI tools support interactive password prompts, permission-restricted credential files, or cloud IAM; prefer those mechanisms. If CLI usage is unavoidable during an incident, ensure no logging, no shell history capture, and prompt expiration of temporary credentials afterward.

### 8.2. Hostnames Are Part of the Trust Boundary

Even when username/password are correct, if an endpoint can be altered to point to an attacker's host, credentials can be sent to the wrong place or data stolen. Non-secret endpoint configurations also require integrity, change controls, and TLS server identity validation.

## 9. TLS, Certificates, and Passwords Mitigate Different Risks

An application can guard passwords tightly yet still suffer eavesdropping or connect to a rogue server if TLS validation is disabled. Conversely, proper TLS does not replace per-user/database/collection authorization.

### 9.1. Server Authentication and Hostname Verification

When connecting to NoSQL over TLS:

1. Verify the certificate chain up to an accepted trust anchor.
2. Check that hostname/SAN matches the endpoint.
3. Check validity period, algorithms, and PKI policy.
4. Never enable `trustAll`, `insecureSkipVerify`, `invalidHostNameAllowed(true)`, or equivalents in production.
5. Plan parallel truststore/CA rollovers before server certificates change.
6. Use TLS on internal networks when required by threat model and policy; "private" networks do not eliminate misrouting or compromised-host risks.

### 9.2. TLS vs. mTLS

**Server-authenticated TLS:** client verifies server, sending username/password or token over the authenticated channel.

**mTLS:** adds a client certificate so the server verifies the client, serving as the authentication credential itself or paired with another auth mechanism depending on the backend. Protect private keys, CA trust, and certificate lifecycles separately.

Issuing a new certificate does not mean open connections automatically change identity; TLS handshakes use the certificate present at connection time, so new connections or refreshed TLS contexts are typically required. Servers may also keep old sessions open until closed depending on protocol/policy.

### 9.3. CA Rotation Is a Special Case

When changing the CA issuing server certificates:

~~~text
Phase 1: client trusts both old CA and new CA
Phase 2: server issues certificate signed by new CA
Phase 3: verify all clients reconnect successfully
Phase 4: remove old CA from truststores
~~~

Replacing the server certificate before clients trust the new CA causes outages. Conversely, keeping a compromised CA longer than needed increases risk; during incidents, make explicit security decisions prioritizing containment.

## 10. Least Privilege in Both the Secret Store and NoSQL

An application credential must not be allowed to create users, alter roles, drop databases, adjust backups, or read other tenants if the workload only needs to read/write one record set.

| Component | Example Scope to Restrict | Common Mistake |
|---|---|---|
| Secrets manager | Read only the workload/environment's secret reference | One IAM role reading all secrets in the account |
| MongoDB | Role scoped to database/collection and operations | Using an admin user for web APIs |
| Redis | ACL user with only needed command categories and key patterns | Using the broad-privilege `default` user |
| Cassandra | SELECT/MODIFY on appropriate keyspace/table | Using superuser in the app |
| Neo4j | Role accessing only the business database/graph | App using DBMS admin |
| DynamoDB | IAM role acting only on needed table/index | `dynamodb:*` on all resources |
| Kubernetes | Pod SA reading only required secrets; restricted API access | A namespace role listing/getting all secrets |
| CI/CD | Deployment identity only publishes/references secrets | Pipeline printing plaintext prod passwords in logs |

### 10.1. Separating Identities per Workload

~~~text
order-api-prod        -> orderdb read/write scope
analytics-reader-prod -> read-only analytics
order-import-prod     -> batch-write scope
order-api-staging     -> staging database only
~~~

Sharing one user across multiple services complicates per-service rotation, breaks request-source auditing, and widens blast radius if one app is compromised. When rotation creates a temporary second identity, give it **equivalent least-privilege permissions** rather than granting admin "just to avoid errors."

### 10.2. Role Changes Must Be Tested with Real Transactions

Connection/auth success does not prove the new user has permission for the queries or writes the service runs. A canary should verify a representative set of operations:

- Read the required collection/keyspace/table.
- Write to a test namespace or execute an allowed idempotent canary if the workload writes.
- Execute transactions/index-backed queries in the target database.
- Verify TTLs/transactions/stream reads/writes when part of business logic.
- Never use dangerous side-effecting operations solely to test credentials.

If a health check only calls `ping`, a user can pass `ping` yet fail real update commands due to missing role privileges.

## 11. Rotation Lifecycle: Prepare, Cutover, Revoke, Verify

Safe credential rotation is not merely "generate a new password." At least four distinct stages exist:

~~~mermaid
flowchart TD
    A["PREPARE new credential"] --> B["VALIDATE independent login + permissions"]
    B --> C["PUBLISH new secret version"]
    C --> D["CUT OVER workloads/clients"]
    D --> E["DRAIN old sessions and verify"]
    E --> F["REVOKE old credential"]
    F --> G["CONFIRM no old usage + audit"]
    H["Rollback / incident controls"] -.-> B
    H -.-> C
    H -.-> D
    H -.-> E
~~~

### 11.1. Three Clocks Running Simultaneously

- **Credential validity:** when the DB accepts the credential.
- **Secret propagation:** when the new secret version reaches the app/pod.
- **Client connection lifecycle:** when all clients/pools actually open connections using the new version.

Monitoring only the secret store version without tracking clients can make rotation report "success" while many pods still use old credentials.

### 11.2. Definition of "Complete"

Rotation is complete only when:

1. The new credential exists in the auth backend.
2. The new secret version is published under control.
3. All required workloads have switched to the new version or been deliberately decommissioned.
4. Representative read/write probes pass with the new credential.
5. Old sessions are no longer needed for live traffic, backlogs, or reconnects.
6. The old credential has been disabled as planned.
7. Post-revocation observation shows no retry storms, old-credential attempts, or data loss.
8. Audits record timestamps, actors, version IDs (not plaintext), evidence, and rollback window.

### 11.3. "Zero Downtime" Is Not Always Achievable

If a backend permits only one active credential, disallows overlapping sessions, and offers no seamless refresh, a maintenance window or temporary architecture adjustment may be required. Never promise zero downtime merely by tweaking a Spring property. Availability depends on backend/driver capabilities and rollout design.

## 12. Dual-User A/B Rotation: The Safe Overlap Pattern

One implementation approach when the database supports **two principals** with identical least-privilege scopes:

~~~text
T0:
  userA active (old secret)
  applications authenticate as A

T1:
  Create userB with equivalent least-privilege role
  Verify B can read/write required scope

T2:
  Secret version v2 points to B
  Deploy/reload applications gradually

T3:
  Existing requests on A finish
  New requests use B
  Observe B connection/auth success, A usage declines

T4:
  Verify no active app or batch worker needs A
  Disable/revoke A
  Confirm revoked A cannot reconnect

T5:
  Finish audit; next rotation can reverse A/B
~~~

### 12.1. Why Does This Differ from Changing Password on the Same User?

If the same username A has its password replaced in-place, apps holding active sessions on A with the old password may:

- Continue using already-authenticated connections until closed, depending on the backend.
- Fail to reconnect after a network blip.
- Trigger a wave of login errors during pool refresh or autoscaling.
- Be cut off immediately if the backend terminates active sessions, depending on the mechanism.

Two principals A/B cleanly separate the **old credential** and **new credential**, enabling canaries and rolling cutovers. However, not all DBs/IdPs support A/B or identical permissions across two identities; where unsupported, pick an appropriate maintenance, cert-overlap, or token-refresh strategy.

### 12.2. Avoid Infinite Overlap Windows

During overlap, both A and B hold access; this expands the attack surface. Enforce an `overlapDeadline`, monitor app versions and sessions, and alert if A is not revoked on schedule. Never leave A active for months out of fear of dropping connections.

### 12.3. Rollback Must Not Compromise Security

Before revoking A, if B causes failures, the app can roll back to secret v1 within the allowed window. Once A is revoked, rolling image/config back to v1 **does not restore access**; you must fix forward, trigger controlled credential recovery, or issue another credential. Never quietly re-enable a known-compromised password just to fix an outage.

## 13. Rotation with Versioned Secrets and Aliases

Many secrets managers support **immutable versions** and a pointer/alias to the current version. One model:

~~~text
secretRef: services/order-api/prod/mongodb

v17:
  username = app_user_A
  password = [REDACTED]
  status = previous/overlap

v18:
  username = app_user_B
  password = [REDACTED]
  status = current

application reports:
  credentialVersion = v18
  clientGeneration = 42
~~~

`v18` or a generation ID can appear in telemetry if non-sensitive and permitted by policy. **Never** emit passwords, access tokens, secret-bearing connection strings, or plaintext certificate keys into metrics/traces.

### 13.1. Safe Alias Switching Workflow

1. Create the new version in the DB/auth backend.
2. Store the new secret version without exposing it to all workloads yet.
3. Have a canary/test service read the **specific version** and validate permissions.
4. Switch the alias/current pointer if supported by the manager.
5. Roll out/reload consumers.
6. Verify consumers actually use the new version, not just that the store value changed.
7. Revoke the old version/auth principal when overlap ends.
8. Update audits and purge stale cached copies per policy.

### 13.2. Alias Changes While Caches Stay Stale

If a Java `SecretProvider` caches for 30 minutes, switching the current alias at 10:00 does not mean all application pods switch before 10:30. The system needs pull refresh, notifications/watches, or rollout controls plus monitoring `secret_refresh_age`. Revoking old credentials before caches expire causes slow pods to fail auth.

### 13.3. Avoiding "Version Confusion"

Some deployment components might read the new username from v18 while reading the password from v17 if fields are updated independently. Always load credentials as a **single atomic bundle/version** (user/password/token/expiry) and swap atomically at the client boundary. Where TLS cert and private key form a pair, always update them consistently together.

## 14. Rollout Phases with Explicit Verification Gates

| Phase | Activity | Gate Condition |
|---|---|---|
| PREPARE | Create new credential/role | No missing rights, no privilege escalation |
| VALIDATE | Independent canary connection | TLS, auth, read/write probes pass |
| PUBLISH | Store new version | Secret audit/version integrity |
| CANARY | 1 pod/small tenant uses new version | Low auth errors, stable API SLOs |
| EXPAND | Rolling rollout across workloads | New session share rises, old usage drops |
| DRAIN | Wait for old active ops/sessions | No pools/scheduled jobs left on old version |
| REVOKE | Disable/delete old principal | Old reconnect attempts denied |
| VERIFY | Post-revocation monitoring | No outage/retry storm; audit complete |

### 14.1. Do Not Look Only at Startup Readiness

A new pod initializing a `MongoClient` or Neo4j `Driver` has not necessarily **performed authentication or network IO**; many clients lazy-connect. Canaries must force connection establishment and run representative reads—and when appropriate, scoped safe writes. Also verify Redis/Cassandra/Neo4j operations separately if each backend has its own secret.

### 14.2. Retry Storms During Rotation

If A is revoked before 500 pods receive B, all pods may simultaneously loop:

~~~text
auth fail
 -> retry immediately
 -> auth fail
 -> retry immediately ...
~~~

This both overloads the auth backend and breaks SLAs. Classify auth failures as config/permission errors, **not** transient query errors to retry endlessly. Perform a single controlled secret refresh with backoff+jitter and alerting; never fall back to an admin user.

### 14.3. Cut Over by Version, Not Wall Clock

If a worker has not confirmed using v18, never assume "10 minutes have passed so everyone must be on the new version." Track deployment revisions, pool generations, credential versions, and active leases. A long-running batch worker absent from HTTP fleet dashboards may still be using A.

## 15. Kubernetes: Secret Volumes, Env Vars, and Rolling Deployments

Kubernetes offers several ways to mount secrets into Pods, each with its own lifecycle.

### 15.1. Environment Variables

Because env vars are assigned at process creation, updating a Secret **does not change values inside a running JVM**. Applying new credentials typically requires:

1. Updating the Kubernetes Secret or external secret controller source.
2. Triggering a Deployment rolling rollout (e.g., changing a pod template annotation).
3. Ensuring rolling update budgets/readiness allow new pods to become healthy before old pods terminate.
4. Ensuring old DB credentials remain valid during overlap.
5. Revoking old credentials after all pods have transitioned and drained.

Never treat "Secret updated" as proof that pods restarted.

### 15.2. Mounted/Projected Secret Files

~~~text
/run/secrets/nosql/username
/run/secrets/nosql/password
/run/secrets/nosql/version
~~~

These three paths illustrate a layout. If file updates are eventual, Java must implement reload/polling/notifications and guarantee consistent bundle reads. With atomic directory/symlink swaps, file watchers may not receive expected events; verify volume implementation behavior. `subPath` mounts restrict projected Secret updates; do not rely on hot reload unless tested.

### 15.3. Spring Boot Config Tree

In Spring Boot versions supporting config trees, you can import from a filesystem secret directory:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/nosql/"
~~~

When the directory holds files matching property names, Spring Boot loads them into the `Environment` at startup according to the applicable version mechanics. **Startup import does not guarantee live reload** for beans/clients. For safe rotation, prefer rolling restarts or an explicitly tested client-generation reload mechanism.

### 15.4. Runtime Access Control

- Restrict Kubernetes RBAC `get/list/watch` on Secrets to necessary namespaces and service accounts.
- Enable etcd encryption at rest as supported by the platform.
- Use read-only mounts and minimal file permissions.
- Restrict `debug/exec`, ephemeral containers, and privileged pods able to read other files.
- Never place secrets in literal Pod templates or committed plain Helm values.
- External Secrets/CSI drivers add a distribution layer; understand sync lag, rotation triggers, and file lifecycles.
- Never expose secret volumes to unprivileged/unneeded sidecars or allow uncontrolled shared process namespaces.

### 15.5. Rollouts with maxUnavailable

A rolling deployment strategy can set `maxUnavailable: 0` and an appropriate `maxSurge` so new pods become ready before old pods stop, while accounting for cluster capacity, readiness accuracy, `preStop`/drain, and database connection surges. That setting alone does not guarantee zero downtime if health checks are inaccurate or the DB cannot handle the increased connection count.

## 16. Java Connection Pools: New Values Do Not Replace Open Sessions

Most Java NoSQL drivers construct clients, sessions, and pools using authentication settings at **creation time**. Reassigning a `password` field in a Spring config bean does not make existing pools re-authenticate.

### 16.1. Four Distinct Lifecycle Layers

~~~text
SecretProvider:
  load new credential version

Client factory:
  construct new client/driver/session settings

Connection pool:
  open new connections authenticated using new credential

Business operations:
  acquire clients/sessions; finish or cancel safely
~~~

Stopping at the first step leaves operations on old connections. Closing the pool immediately without draining old operations causes in-flight requests to fail or transactions to abort mid-flight.

### 16.2. Rolling Restart vs. In-Process Hot Swap

| Approach | Advantages | Challenges |
|---|---|---|
| Rolling restart pods | Simple, clean client lifecycle, easy to observe | Connection surge, startup/readiness, long jobs |
| In-process client hot swap | No JVM restart, flexible | Complex generation/ref-count/draining/races/closing |
| Driver-native token callback/refresh | Avoids recreating clients if API supports it | Depends on auth mechanism and driver version |
| Short-lived connection per request | Seems easy to rotate | High overhead, auth/handshake overload; rarely advisable |
| Revoke old first, then reconnect new | Fast in theory | Outage/retry storm highly likely |

### 16.3. Generation Cutover Rules

A live client manager can publish an `activeGeneration`:

~~~text
gen-41 -> credential v17 (DRAINING)
gen-42 -> credential v18 (ACTIVE)

New operations -> gen-42
Existing operations with leased gen-41 -> finish
After drain timeout + zero leases -> close gen-41
Then revoke v17 when all pods/services verified
~~~

Crucial point: every request must **lease** a generation for the duration of the operation/stream/transaction; swapping an `AtomicReference` and immediately closing the old client can fail in-flight requests still holding the old client.

### 16.4. Never Retain Old Versions Indefinitely

If long-running cursors/transactions linger forever, draining can stall. Enforce maximum operation durations, cancellation policies, drain deadlines, batch job quiescing, and runbooks for overdue requests. When deadlines expire, decide between forced closure or approved overlap extension—never leave old credentials active indefinitely.

## 17. Java Client Factory: Injecting Secret Material at the Right Boundary

A clean pattern keeps business logic unaware of secrets:

~~~text
OrderService
  -> OrderRepository
    -> CurrentMongoClientProvider
      -> MongoClient generation
        -> MongoDB connection pool

SecretManagerClient
  -> VersionedSecretProvider
  -> RotationCoordinator
  -> New ClientFactory generation
~~~

### 17.1. Illustrative MongoDB Factory with SCRAM

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.ServerAddress;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.List;

public final class MongoClientFactory {
    public MongoClient create(
            String host,
            int port,
            String authDatabase,
            SecretMaterial secret) {

        char[] password = secret.password();
        MongoCredential credential =
            MongoCredential.createScramSha256Credential(
                secret.username(),
                authDatabase,
                password);

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyToClusterSettings(cluster ->
                cluster.hosts(List.of(
                    new ServerAddress(host, port))))
            .credential(credential)
            .applyToSslSettings(ssl ->
                ssl.enabled(true))
            .build();

        return MongoClients.create(settings);
    }
}
~~~

This illustrative factory uses compatible MongoDB Java Sync Driver APIs; production requires server selection/connection/read/write timeouts, CA truststore, pool bounds, topology, and appropriate auth mechanisms. The example assumes safe runtime defaults for TLS truststore/hostname verification; **never** set `invalidHostNameAllowed(true)`.

**Important:** `password` is a copy returned by `SecretMaterial.password()`; the factory should not retain extra references. However, before zeroizing the copy, verify API/driver semantics on copying and holding credentials for reconnects; some drivers require credentials to remain intact over the pool's lifetime. Do not wipe prematurely and break reconnect auth, and do not assume wiping one array clears every copy in the JVM.

### 17.2. Protecting Connection URIs and Exceptions

Instead of embedding passwords in URIs, use `MongoCredential` as shown. Never log `MongoClientSettings`, credential objects, or raw connection strings; stack traces/logs may expose endpoints, usernames, or URLs depending on libraries. Enforce redaction policies for debugging/tracing.

### 17.3. Factories Accept Immutable Versions

A client generation is built with **one specific secret version**, never reading username v17 and password v18 at separate times. If loading a new secret version fails, **never** construct a "half-configured" client. Keep the current generation while still valid and report degradation; if the current credential is already revoked, fail closed and trigger the incident runbook.

## 18. MongoDB: SCRAM, x.509, Cluster Users, and Rotation

MongoDB supports multiple authentication mechanisms depending on deployment: SCRAM username/password, x.509, and external federated identity methods on supported versions/environments. Do not assume a single SCRAM snippet applies to all MongoDB Atlas/self-managed deployments.

### 18.1. Secret Scope

A MongoDB credential typically consists of:

~~~text
authMechanism = SCRAM-SHA-256 (when supported)
authDatabase  = admin / appropriate authentication source
username      = order-api-v2
password      = secret value
roles         = read/write permissions on exact database
tls           = enabled + valid truststore
~~~

Verify the database storing the user/authSource; successful authentication does not guarantee permissions on the target collection. Each environment uses distinct credentials.

### 18.2. Safe Rotation with Two DB Users

1. Create `order-api-v2` with the same least-privilege role as `order-api-v1`.
2. Spin up a new `MongoClient` for canary only, verifying ping and representative `find/insert/update` within scope.
3. Publish version v2 via the secrets manager; roll out the new `MongoClient`.
4. Ensure no active transactions/cursors on gen-v1 still need to continue.
5. Close gen-v1 pools; verify reconnects use user v2.
6. Disable/drop user v1 per change policy; confirm v1 can no longer authenticate.
7. Record audits, auth failure metrics, latency, and write concerns.

### 18.3. When Changing Password on the Same Username

Database policies vary in password mechanisms, and you must never assume old and new passwords are simultaneously valid during an overlap window. If single-password-only, coordinate a rotation window + rolling reconnect or another identity/certificate strategy. Never revoke before having a plan for every client.

### 18.4. Rotation Without Breaking Transactions or Cursors

An in-flight MongoDB transaction on a session bound to the old client cannot arbitrarily migrate mid-way to a new `MongoClient`. Wait for transactions to finish, enforce deadlines, and apply idempotent retries on errors. Long cursors must be time-bounded; closing the client can break streaming reads.

### 18.5. Separate User-Management Rights from Application Rights

The DB account used to create/drop/rotate users should be a protected operational credential, absent from Order Service configs. The application needs no permission to manage its own users. When using secrets-manager dynamic credentials, role creation/revocation is managed by the backend integration/service and leases must be tracked.

## 19. Redis: ACL Users, TLS, and Connection Reauthentication

Redis provides ACLs with usernames/passwords and command/key patterns on supported versions; you can maintain `order_api_v1` and `order_api_v2` for safe rotation. Do not assume all Redis deployments/cluster versions share identical ACL, mTLS, or permission-pattern mechanics.

### 19.1. Configuring ACLs by Need

A user for Order caching may need `GET`, `SET`, `DEL` on business-prefixed keys, and for Streams may need specific `XREAD/XACK` commands. Avoid granting `+@all` or access to all keys needlessly. An **illustrative policy description** (not a command to paste into a terminal):

~~~text
principal: order_api_v2
status: enabled
keyPattern: orders:*
allowedCommands: GET, SET, DEL
deniedCommands: FLUSHALL, CONFIG, ACL, KEYS
secret: managed outside app/source control
~~~

Actual rules must use version-appropriate ACL syntax and may need protocol/client-behavior permissions. Never put passwords in CLI arguments/shell history; use admin tools with interactive/masked input or secrets integration.

### 19.2. Lettuce / Spring Data Redis

With Lettuce Redis clients or Spring Data Redis, endpoints, usernames, passwords, SSL, and pool settings construct connections at initialization. Updating a secret in an `Environment` bean does not automatically re-`AUTH` open connections. Construct a new client/connection-factory generation and drain the old factory per lifecycle, or use a driver/version-supported and tested re-authentication mechanism.

### 19.3. Live Connections After ACL Changes

If a connection already ran `AUTH` as user v1, the effect of changing ACL/password on the **existing session** varies by Redis version/mechanism; never assume old sessions disconnect immediately or remain allowed indefinitely. Ensure old connections close per policy and verify reconnects with v1 fail post-revocation.

### 19.4. Redis Default User and Password Rotation

Sharing the `default` user across services hinders per-workload rotation and auditing. Where ACLs are supported, prefer dedicated least-privilege users. In single-password deployments, coordinated restarts/maintenance and reconnect monitoring may be needed; never promise automatic zero downtime.

### 19.5. Redis Streams Is a Separate Operation Path

A consumer reading Streams may hold pending entries when Redis auth changes. Across reconnect/rotation, preserve consumer group semantics, idempotent processing, and `ACK` only after durable handling. Never drop pending events or blindly retry target writes just because the connection was recreated.

## 20. Cassandra: CqlSession, PasswordAuthProvider, and Leases

The Cassandra Java Driver normally maintains a long-lived `CqlSession` managing pools, metadata, and connection lifecycles. With password authentication on compatible 4.x drivers:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

CqlSession session = CqlSession.builder()
    .addContactPoint(
        new InetSocketAddress("cassandra.internal.example", 9042))
    .withLocalDatacenter("dc1")
    .withAuthCredentials(username, password)
    .build();
~~~

`username` and `password` come from the secret provider, never hardcoded. This snippet is abbreviated; production requires TLS, truststore, topology discovery, timeouts, and deployment-appropriate role permissions. `withAuthCredentials` typically accepts Strings in the API; never log config/objects containing plaintext.

### 20.1. Create the New CqlSession Before Closing the Old One

During A/B rotation:

1. Create the new DB role/user with matching keyspace/table privileges.
2. Initialize `CqlSession` v2 independently; run mandatory `SELECT`/`UPDATE` canaries.
3. Switch the active session generation for new requests.
4. Wait for in-flight asynchronous queries/paging streams/batches to finish.
5. Close `CqlSession` v1 by deadline.
6. Revoke v1; monitor authentication errors, retries, and Cassandra coordinator load.

### 20.2. Auth Success Does Not Guarantee Consistency

A new Cassandra role might succeed on `SELECT` while lacking `MODIFY` on the timeline table or permissions for counter operations/LWTs. Canaries must cover representative CQL. When writes time out during rotation, never conclude they did not commit; apply idempotency keys/versions and workload reconciliation.

### 20.3. Session Reconnects and Password Changes

`CqlSession`/pools can reconnect to nodes when topology or networks shift. If credentials were captured when building the session, reconnects may keep sending the old password. Thus, putting a new secret into a bean does not ensure reconnects use it. Recreate/drain the session or use driver/version-supported auth-provider refresh.

### 20.4. Long-Running Bulk Jobs

A multi-hour batch import can hold an old `CqlSession` outside the HTTP path. Rolling HTTP pods does not ensure cron/worker jobs rotate credentials. Rotation inventories must include all consumers: HTTP apps, background workers, scheduled tasks, CDC/ETL, migration tools, and scoped admin scripts.

## 21. Neo4j: Driver, AuthTokens, and Managed Transactions

With the Neo4j Java Driver using common APIs:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Driver driver = GraphDatabase.driver(
    "neo4j+s://graph.internal.example:7687",
    AuthTokens.basic(username, password)
);
~~~

This is illustrative code taking username/password from a secret provider. The `neo4j+s://` URI indicates TLS certificate verification for routing/secure connections supported by driver and deployment; verify the exact scheme and certificate trust. Never switch to a scheme disabling verification to bypass certificate errors.

### 21.1. Driver Lifecycle and Rotation

`Driver` uses connection pooling. When creating Driver v2 with a new `AuthToken`, run `verifyConnectivity()` and representative Cypher reads/writes/transactions per role before cutover. Route new requests to v2; let old transactions/cursors on v1 finish or drain by deadline, then call `driver.close()` using the appropriate API.

### 21.2. Auth Token Managers Vary by Driver/Version

Certain Neo4j Java Driver versions provide APIs for auth token management/refresh. If choosing that approach, check docs/APIs for your exact version, token expiry semantics, refresh callbacks, concurrent requests, and connection re-auth. Never assume mutating an `AuthTokens.basic` object updates a running driver or switches existing connections immediately.

### 21.3. Managing Sessions and Transactions

Never share a non-thread-safe `Session` across requests. Rotation must wait for transaction scopes to close. With managed transactions retrying transient errors, never put non-idempotent external side effects (such as sending emails or Redis `INCR`) inside the callback expecting Neo4j to roll them back. On auth failures, classify as a configuration issue instead of retrying business commands endlessly.

### 21.4. Graph Privileges

A user may connect to the graph yet lack permissions to `MATCH/CREATE/MERGE` needed labels/relationships. Canaries must verify exact scopes; never use DBMS admin roles for normal applications. Account for multi-database and fine-grained access support per edition/version.

## 22. DynamoDB and Cloud-Native Auth: Prefer Workload Identity When Possible

DynamoDB does not require applications to manage a MongoDB-style "database username/password." AWS SDK for Java v2 consumes AWS credentials, normally provisioned via workload identity/IAM roles on supporting platforms. Avoid hardcoding static access/secret keys in source or `application.yml`.

Example with SDK v2:

~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

DynamoDbClient client = DynamoDbClient.builder()
    .region(Region.AP_SOUTHEAST_1)
    .credentialsProvider(
        DefaultCredentialsProvider.create())
    .build();
~~~

In supported cloud runtimes, the default credentials chain locates credentials from SDK-supported sources. **Verify the chain and runtime environment**: a leftover static key in an environment variable may unexpectedly take precedence over the workload's IAM role. Never assume every context resolves the intended IAM role without checking.

### 22.1. Temporary Credentials and Expiry

Temporary credentials/tokens expire and must be refreshed beforehand. When using an SDK provider designed to refresh, check config/version, system clock, network, and credential refresh error metrics. If writing a custom provider, avoid returning expired credentials, handle concurrent refreshes via single-flight, and never log tokens.

### 22.2. IAM Authorization Is Part of Rotation

Changing an IAM role policy requires no password update yet can trigger `AccessDenied`. When moving workload identity v1→v2, verify permissions across tables, indexes, Streams, KMS keys (if used), IAM conditions, and regions. Avoid granting `dynamodb:*` just to make a canary pass.

### 22.3. When Is Secrets Manager Needed?

If DynamoDB uses an IAM role, you may **not need** a separate DynamoDB password stored anywhere. Secrets Manager remains useful for external system credentials, API keys, or backends lacking identity federation. Do not store a long-lived AWS static key in Secrets Manager and use it instead of an IAM role when the workload already supports short-lived identities.

### 22.4. Cloud Roles Differ from Secret Versions

Rotation of an IAM-role session/STS token follows a separate lifecycle from database password rotation. Hybrid setups may need refreshes for both AWS identity (to read Secrets Manager) and DB credentials (to connect to MongoDB), and both expiry sources must be monitored independently.

## 23. Dynamic Credentials, Lease Renewal, and Credential Expiry

Some secrets managers issue **temporary database credentials** with leases/TTLs, creating users per role policy and revoking them automatically at lease expiration. Model:

~~~text
App authenticates with workload identity
  -> requests DB credential lease L1
  -> receives username/password + lease expiry
  -> creates DB client/session
  -> refreshes/renews before expiry
  -> creates client with L2 (or renews L1, if policy supports)
  -> drains old client
  -> revokes L1 when safe
~~~

### 23.1. Do Not Confuse Lease Renewal with Password Replacement

- **Renewal:** extends the validity of an existing lease if permitted by the secrets manager.
- **Rotation:** issues a new credential/secret version requiring corresponding auth/cutover.
- **Revocation:** terminates authentication rights before or upon lease expiry.

Renewing a lease may not require rebuilding clients; conversely, a newly issued credential is not automatically picked up by old pools. Know the exact mechanics provided by your backend and provider.

### 23.2. Build Safety Margins Ahead of Time

If a token expires at 12:00, do not wait until 12:00 to refresh. Use jittered refresh margins, checking `expiresAt` and deadlines so client creation, testing, and cutover have enough time. Avoid thousands of pods hitting the manager at the exact same second; use jitter and rate limits.

### 23.3. When the Secrets Manager Loses Connectivity

Decide by policy:

- Cached credential still valid: continue current work for the allowed grace period while alerting.
- Credential nearing expiry: shed new work if unable to refresh, preferring predictable failure.
- Credential expired/revoked: never fall back to plaintext/default admin secrets.
- Permission denied error: resolve IAM/config issue; do not spin in high-rate retries.
- Transient network error: retry with budgets/backoff; never block the event loop or startup indefinitely.

### 23.4. Clock Skew, Trust, and Secret Authenticity

TTL/expiry decisions rely on system clocks; skewed nodes may use expired tokens. Synchronize time, validate timestamps, verify TLS on the secrets manager and workload identity metadata, and never fetch secret bundles from user-chosen endpoints.

## 24. Safe Client Hot Swapping: Leases, Refcounting, and Generations

With rolling deployments, each process normally holds one credential generation and old pods drain cleanly. However, long-lived applications that cannot restart within a rotation cycle may need **in-process hot swapping**.

### 24.1. The Classic Race Condition

An incorrect approach:

~~~java
MongoClient old = active.get();
active.set(newClient);
old.close();
~~~

While `old.close()` executes, another thread may have just fetched the `old` reference and be about to run a query. Closing the client can fail in-flight queries, cursors, or transactions. `AtomicReference` guarantees atomic pointer swaps, **not** lifecycle safety for callers still holding the old pointer.

### 24.2. Generation-Based Leasing

~~~text
acquire:
  under synchronization/lock:
    select active generation
    increment generation's activeLeaseCount
    return Lease(client, generationId)

execute:
  use client via Lease throughout the operation/stream/transaction

release:
  decrement activeLeaseCount exactly once
  if generation is DRAINING and count=0:
    close pool/client outside critical section

promote:
  create and validate new client first
  under synchronization/lock:
    ACTIVE old -> DRAINING
    ACTIVE new -> serve new leases
  issue no further new leases for old

revoke:
  after all pods report old gen unused/closed
  revoke old credential at auth backend
~~~

### 24.3. Illustrative Java Lease Usage for an Operation

~~~java
// ClientLease is an application-defined wrapper:
// client(), generationId(), close() releases the reference once.
try (ClientLease<MongoClient> lease = manager.acquire()) {
    MongoClient client = lease.client();

    // Create session/cursor/transaction and finish within
    // the lease lifetime; do not return a lazy Publisher
    // after the lease is already closed.
    runOrderLookup(client);
}
~~~

This is **illustrative design code**, not a Java SDK class. With reactive APIs, keep the lease open until the `Publisher` emits complete/error/cancel, e.g. using Reactor resource management. Never wrap *building* a `Flux` in try-with-resources and return it when actual subscription runs later.

### 24.4. Production Hot-Swap Code Is More Complex Than It Looks

A production implementation must prove:

- Lease acquisition and generation promotion are properly synchronized.
- Reference counts never go negative or double-release.
- Clients are never closed while active leases remain.
- All error/cancellation paths release leases.
- No new leases are granted to a `DRAINING` generation.
- The new client passes auth/role/TLS canaries before promotion.
- New pool initialization obeys timeouts and concurrency limits to prevent connection surges.
- Draining enforces deadlines and tracks long-running cursors/jobs.
- Clients are not closed inside critical sections if `close()` can block.
- Failed closes trigger alerts, retries, and audits.
- Rollbacks target only still-valid/permitted credentials.
- Process shutdown closes all generations in proper order.

If hot swapping is not strictly required, **controlled rolling restarts are usually easier to operate and verify**.

## 25. Spring Boot: Application Config, Refresh, and Bean Lifecycles

Spring Boot simplifies client setup through properties and auto-configuration, yet provides no built-in mechanism ensuring all datasource/NoSQL beans hot-reload synchronously when passwords change.

### 25.1. Keep Secret Retrieval Inside the Adapter Boundary

A typical layout separates components:

~~~text
MongoProperties:
  hosts, database, authDatabase
  tlsEnabled, timeouts, secretReference

SecretProvider:
  load(reference) -> versioned credential

MongoClientFactory:
  create(properties, secretMaterial) -> MongoClient

MongoRepositoryAdapter:
  obtain active client lease, execute, release
~~~

Never write `new MongoClient(...)` per request or call the secrets manager on every database operation. Clients should follow proper lifecycles and the secret provider should enforce caching/refresh policies.

### 25.2. Using Profiles and Environments Properly

Applications may use `spring.config.import` to load config trees or integrations from a secrets provider. However:

- Property binding usually occurs at startup.
- Some auto-configured beans bake passwords into once-created connection factories.
- `@RefreshScope` or extension refresh events **do not guarantee** old connection pools drained safely.
- Secrets manager notifications/reload events can arrive duplicated, delayed, or out of order; promote new versions only after validation.
- Never write plaintext values in committed `application-dev.yml` "just for quick testing."

### 25.3. When Using Kubernetes Rolling Deployments

An easily verifiable path:

~~~text
External secret manager
  -> sync/provision Kubernetes Secret version v2
  -> rollout new Pod template revision
  -> new pod starts, reads v2, creates clients
  -> readiness checks real DB permission probes
  -> route traffic to new pods
  -> old pods finish/drain
  -> revoke v1 after fleet-wide verification
~~~

Size `terminationGracePeriodSeconds`, readiness/liveness behavior, graceful shutdown, and `maxUnavailable` for the workload. Batch/stream workers need dedicated quiesce/checkpoint mechanics: never kill an actively committing job and assume no lost or duplicate writes occur.

### 25.4. Readiness Should Not Cause Side Effects

Never let readiness probes insert a new document, increment a Redis counter, or create graph nodes on every check. Use appropriate read-only probes; if write permissions must be verified, run controlled idempotent canaries during rollout rather than every few seconds on health endpoints.

### 25.5. Failure to Fetch Secrets at Startup

A new pod unable to fetch secrets must not report Ready before holding a valid client. Never fall back to default/hardcoded credentials. If old pods remain healthy during overlap, the deployment can keep serving traffic on old pods while mitigating the issue; always alert rather than silently ignoring secret fetch errors.

## 26. Logging, Metrics, Tracing, and Exception Redaction Rules

Just as critical as the secrets manager: **a single debug log can undo the entire security design**.

### 26.1. Never Log Credentials Directly

Examples to avoid:

~~~java
// Do not do any of these.
logger.info("Mongo URI {}", connectionUriWithPassword);
logger.debug("Redis config: {}", secretMaterial);
logger.error("Auth failed using token=" + accessToken);
meterRegistry.counter("db.auth.failure",
    "password", currentPassword).increment();
~~~

Replace with non-sensitive metadata:

~~~java
logger.info(
    "Rotated DB client backend={} version={} generation={}",
    backendName,
    safeVersionId,
    clientGeneration
);

logger.warn(
    "DB authentication failed backend={} credentialVersion={} code={}",
    backendName,
    safeVersionId,
    normalizedErrorCode
);
~~~

Even `versionId` may be classified metadata; confirm security policy before emitting it in logs/metrics. Do not log overly detailed secret names/paths if they expose internal structure.

### 26.2. Allowlist Logging Beats Blocklisting

Do not write a regex filter replacing `password=...` and assume all secrets are masked. Drivers or libraries may use other keys such as `token`, `auth`, `uri`, `clientSecret`, or `privateKey`. Allowlist fields permitted in logs, restrict debug-level SDK request/response logging, and inspect actual outputs.

### 26.3. Tracing and Propagation

Never put Authorization headers, database connection URIs, JWTs, private keys, or secret values into span attributes, baggage, or tracing events. Spans can export across multiple APM systems; redaction must apply to both auto-instrumentation and custom interceptors.

### 26.4. Metric Label Cardinality

Never put access tokens, high-cardinality usernames, raw secret paths, or individual certificate serial numbers into uncontrolled labels. Metrics should carry backend, environment, client generation class, result/error category, and a small bounded set of version metadata.

### 26.5. Heap Dumps, Crash Reports, and Thread Dumps

Plaintext credentials in JVM memory can appear in heap dumps, diagnostic snapshots, or support bundles. Restrict who can capture/read dumps, retention, encryption, and transfer channels. Never send production dumps containing secrets to external tools without review and approval.

### 26.6. Application Actuator/Admin Endpoints

Spring Boot Actuator offers masking/sanitization features, though behavior depends on version and configuration. Never expose `env`, `configprops`, `heapdump`, or config-bearing management endpoints to the public Internet. Require authentication, authorization, network restrictions, and verify key redaction after library upgrades.

## 27. Managing Secrets in CI/CD and Local Development

### 27.1. Source Control

Repositories must contain only secret references, placeholder examples, policies, and non-secret metadata. Never commit `.env` files holding prod credentials, private keys, or `kubectl` outputs. If a secret was committed, **removing it from the latest file is insufficient**: it persists in Git history, clones, caches, and PR artifacts. Rotate/revoke immediately following incident response; rewriting history does not replace revocation.

### 27.2. Build Time vs. Runtime

Never pass prod secrets via Docker `ARG`/`ENV` at build time where they leak into layers/history/caches. Prefer runtime delivery via workload identity/volumes/secrets managers. If pipelines need credentials to pull private dependencies, use scoped short-lived build-secret facilities and sanitize logs/artifacts.

### 27.3. Test Fixtures

Unit tests use fake providers returning clearly synthetic data. Integration tests use temporary DB test users or local testcontainers; test secrets must have narrow privileges, separate staging scope, and automatic revocation. Never use production passwords to test "close to reality."

### 27.4. Secret Scanning

Add secret scanners to PR/CI workflows and image/artifact checks where appropriate; manage false positives and leak-detection policies. Scanners are supplemental guardrails—they cannot catch every encoded/obfuscated string or credentials leaked solely in runtime logs.

### 27.5. CLI Operations

Runbooks should use temporary identities and tools that hide credentials from process arguments and shell history whenever supported. When manual actions are unavoidable, control terminal recordings/ticket attachments and revoke temporary credentials immediately after the change window.

## 28. Rotation Observability: Measure Real State, Not Just Secret Versions

| Metric/Event | Meaning | When to Alert? |
|---|---|---|
| `secretFetchSuccess/Failure` | Can workloads read secrets? | Consecutive failures, rate exceeds SLO |
| `secretVersionAge` | Is current secret version too old? | Older than rotation policy |
| `clientActiveGeneration` | Which version is the client pool using? | Pods slow to switch |
| `credentialExpiryTime` | Time remaining until expiration | Less than refresh/cutover window |
| `authFailuresByBackend` | Login/auth rejections | Spike after publish/revoke |
| `rolePermissionFailures` | Auth succeeded but permission lacked | Canary/traffic failures |
| `oldGenerationActiveLeases` | Old work still holding pool | Not dropping before revoke deadline |
| `oldCredentialLoginAttempts` | Who still uses old credentials? | Any attempts post-revocation |
| `newClientCreateLatency` | Pool/session initialization duration | Sudden spike; capacity issue |
| `secretManagerLatency/Throttling` | Is secrets manager congested? | Refresh storm/outage |
| `backendConnectionPoolAcquisition` | Is pool exhausting slots? | Cutover saturation |
| `requestErrorRate/p95/p99` | User-facing impact | Exceeds error/latency budget |
| `outbox/batchWorkerLag` | Are background jobs stalled? | Old work retaining credentials |
| `TLSHandshakeFailures` | Truststore/cert chain failure | CA/server cert rollover issue |
| `certificateDaysToExpiry` | TLS/mTLS cert nearing expiry | Not renewed on schedule |
| `auditOldRevokeComplete` | Old credential invalidated? | Past overlap deadline |

### 28.1. Distinguishing Authentication and Authorization Failures

- **Authentication failure:** wrong/expired/unverifiable user, password, token, or cert.
- **Authorization failure:** authenticated successfully, but role/ACL/IAM denies the operation.
- **TLS handshake failure:** typically trust/certificate/protocol/hostname issues; do not rotate passwords to fix this.
- **Network timeout:** unclear whether auth even ran; classify separately.

Lumping all of these into `DatabaseUnavailable` misleads rotation triage and causes retry storms.

### 28.2. Never Use Plaintext Secrets to Prove Versions

Instead of logging passwords, log version IDs from the secrets manager or deployment revisions. If a backend lacks version IDs, use an opaque internal generation identifier; never expose a password hash as a public "version," as it leaks information and allows offline guessing against weak secrets.

### 28.3. Inventory All Consumers

Not just HTTP pods. The inventory must include:

- API services, scheduled/cron jobs, and batch workers.
- Stream/CDC connectors, migration tools, and admin scripts.
- Authorized third-party integration/BI/reporting tools.
- Sidecars, health probes, or background reindex jobs.
- Disaster recovery/staging standbys if intentionally sharing production credentials.
- Backup or restore automation.
- Systems consuming rotated certificate truststores.

A forgotten monthly scheduled job still holding old credentials can be missed completely during a 30-minute canary.

## 29. Standard Runbook: Rotating Credentials in Production

### Before the Change Window

1. Verify the inventory of clients, DB principals, secret references, owners, and environments.
2. Verify the new principal's permissions match the old least-privilege scope.
3. Confirm secrets manager, IAM workload identities, TLS/CA, and auditing are healthy.
4. Define overlap window, rollback deadline, and rotation completion criteria.
5. Capture baseline state: auth errors, p95/p99, active pools, batch backlog.
6. Prepare canary, read/write smoke tests, and rollback plan **prior to revocation**.
7. Check connection-surge headroom when old and new pods run concurrently.
8. Ensure long-running transactions/batch jobs have drain/checkpoint policies.

### During the Change Window

1. Provision the new DB principal/credential or cert/token.
2. Independently test the new credential with representative scopes/permissions.
3. Publish the new secret version without logging plaintext.
4. Roll out canary and monitor auth + business operations.
5. Expand rollout gradually while controlling concurrency.
6. Drain sessions/jobs on the old generation.
7. Cross-check inventory and telemetry to confirm zero old consumers remain.
8. Revoke the old principal/credential per approval.
9. Monitor post-revocation reconnect failures and verify old credentials are rejected.

### After the Change Window

1. Record audit trail: version IDs, timestamps, users/workloads, change ticket, outcome.
2. Delete temporary documents/credentials per retention policy.
3. Verify scheduled jobs and replicas/standbys show no errors.
4. Monitor lease expiry, pool authentication, and user-facing SLOs over an observation window.
5. Investigate any lingering old-credential login attempts.
6. Mark rotation complete only with **evidence of cutover and revocation**.
7. Update runbooks/automation if needed.

### 29.1. The Most Important Rollback Checkpoint

Before revoking the old principal, rollback is straightforward: point the current alias back to v1 and restart/reload workloads per policy. After revocation, v1 is no longer a valid fallback—especially if compromised. Instead of restoring an exposed credential, fix forward with a new identity or execute authorized incident recovery.

## 30. Emergency Rotation on Suspected Credential Compromise

When theft is suspected, prioritize **containment and revocation** over strict zero downtime. A plan:

~~~text
Detect possible compromise
  -> Scope impacted credential/principal
  -> Limit privileges / isolate suspected workload
  -> Provision replacement via secure channel
  -> Cut over critical services quickly
  -> Revoke compromised credential
  -> Verify old auth denied
  -> Audit DB access and data exposure
  -> Reconcile business mutations during the incident
  -> Rotate dependent secrets if necessary
~~~

### 30.1. Never Re-Enable a Compromised Password to "Stop Errors"

In routine rotation, rolling back prior to revocation can be acceptable. Under suspected compromise, re-enabling old credentials lets the attacker keep accessing systems. Trade-offs between security and availability must be decided by the incident owner per threat model, accepting temporary degraded functionality if necessary.

### 30.2. Revocation Does Not Always Sever Live Sessions Immediately

Systems handle active authenticated sessions differently upon revocation. Beyond disabling the user/token, you may need to:

- Actively terminate old sessions/connections.
- Block network paths or isolate hosts/pods.
- Revoke certificates and enforce supported PKI mechanisms.
- Inspect DB/IdP audits for ongoing operations from the old principal.
- Handle long-lived tokens/sessions across all regions/clusters.

Never declare an incident contained simply because a secrets manager API reported "rotated."

### 30.3. Post-Incident Data Reconciliation

If the old credential could have modified or deleted data, rotation only stops future access—**it does not undo past changes**. Inspect DB audit logs, change streams/event logs, snapshots, backup integrity, and affected business records. Cross-store projections may need rebuilding from the verified source-of-truth.

## 31. Common Rotation Failures and Responses

| Symptom | Hypothesis to Check | Action |
|---|---|---|
| New pods report auth failed | Wrong version, username, authSource, role | Check secret bundle and DB user (never log password) |
| TLS handshake fails | Wrong CA/truststore/SAN | Verify chain/hostname; never disable verification |
| Canary ping OK, writes fail | Missing authorization permissions | Check representative operations/roles |
| Old pods remain healthy | Old pools stay alive | Monitor generation/leases and reconnect probes |
| New autoscale pods fail | Old secret still in env/template | Refresh rollout/secret version source |
| Background job fails after revoke | Job missed in inventory | Drain/restart worker with new secret |
| Secrets manager fetches throttled | Refresh stampede | Cache TTL, jitter, single-flight |
| Application OOM during swap | Double pool surge, long cursors | Bounded parallel init/drain, memory budgets |
| Auth errors spike after revoke | Old consumers still connecting/reconnecting | Identify workloads from logs and fix forward |
| New credential invalid after timeout | DB user not yet created/propagated | Verify backend state before publishing |
| Reads succeed with wrong data | Wrong tenant/DB/cluster | Check trusted endpoint/config/authorization |
| Retry storm after auth failure | Auth errors treated as transient | Fail fast/config refresh, bounded retries |
| Batch loses records on restart | Checkpointed before durable write | Idempotent replay/reconciliation |
| Pool generation won't drain | Leaked leases/long tasks | Trace owners, enforce deadlines |
| Secret value found in logs | Missing redaction, SDK debug logging | Incident response, revoke, fix logging |
| Rollback to v1 fails post-revoke | Old credential invalidated | Issue new credential/fix forward; stop relying on old |

### 31.1. Authentication Errors Must Not Retry Like Temporary Query Failures

If a username/password is wrong, rapidly repeating queries will not make the credential valid. Trigger controlled secret refresh/metadata validation, bound attempts, alert, and fail clearly. After rotation revocation, blind retries can also trigger backend account lockouts per policy.

### 31.2. Secrets Manager Availability Must Not Have Circular Dependencies

Avoid architectures where an app must access a DB to retrieve credentials to read the secrets manager, while the secrets manager needs that same DB to authorize the app. Bootstrap trust must have an independent source, recovery path, and availability failure tests.

## 32. Case Study: Rotating MongoDB Credentials Across a Multi-Pod Order Service

**Context:** A Java/Spring Boot Order Service runs 12 HTTP pods, 4 background workers, and 2 scheduled jobs. MongoDB is the source-of-truth, Redis caches reads, Cassandra stores timelines, and Neo4j holds graph relationships. Each backend uses separate identities/secrets. Operations wants to rotate the expiring MongoDB password without disrupting order read/write APIs.

### 32.1. Initial Architecture

~~~mermaid
flowchart TD
    S["Secret manager Mongo credential v17"] --> A["12 HTTP pods gen-41"]
    S --> W["4 workers gen-41"]
    S --> J["2 scheduled jobs gen-41"]
    A --> M["MongoDB cluster"]
    W --> M
    J --> M
    M --> O["Durable outbox"]
    O --> R["Redis / Cassandra / Neo4j projectors"]
~~~

Assumptions:

- MongoDB user `order-api-A` holds appropriate permissions in database `orders`.
- Credentials come from the secrets manager, never source/images.
- Workloads implement readiness and graceful shutdown.
- Writes use stable `orderId`/version/idempotency policies per the data persistence module.
- MongoDB supports an additional user `order-api-B` with equivalent least privilege.
- Traffic/users do not need to be aware of principal changes.
- Scheduled jobs are inventoried and not overlooked during rollout.

### 32.2. Cutover Milestones

| Milestone | Event | Evidence/Condition |
|---|---|---|
| T0 | Capture baseline | 12 pods + 4 workers + 2 jobs on v17 |
| T1 | Create user B | Role/database scope matches, audit OK |
| T2 | Canary v18 with B | TLS, auth, find/update, and transaction probes PASS |
| T3 | Publish secret v18 | Version metadata only, no plaintext logged |
| T4 | Roll out 1 HTTP pod | Readiness + p99 + auth failures stable |
| T5 | Roll out remaining 11 pods | Generation v18 across entire HTTP fleet |
| T6 | Roll out 4 workers and 2 scheduled jobs | Zero jobs remaining on v17 |
| T7 | Drain old connections | Old gen active leases = 0, pool closed |
| T8 | Revoke user A | Fresh A reconnect rejected |
| T9 | Post-cutover verify | No auth storm, metrics/SLOs stable, audit complete |

### 32.3. New Pod Reports Ready Yet Real Queries Fail

At T4, suppose the new pod's health check returns `status=UP` without opening a MongoDB connection. Traffic shifts to the pod and `UPDATE` operations fail because user B only received read permission.

**Analysis:** readiness skipped a representative permission probe. This is not "secret version not yet propagated" if the client authenticated but lacks write rights. Never retry `UPDATE` continuously or grant admin to B.

**Remediation:** halt rollout, keep A valid, fix B's role to least privilege, rebuild canary, test read/write including transactions, and only then proceed to T5.

### 32.4. An Old Worker Outside the HTTP Rollout

At T5, the HTTP dashboard reports 100% of pods on v18, yet the scheduled job `daily-order-reconciliation` only runs at 02:00 and still uses v17. Revoking A now will cause tomorrow's job to fail authentication.

**Root cause:** inventory tracked only HTTP Deployments, missing CronJobs/standalone workers. **Solution:** track by workload class/identity/version; require acknowledgment from scheduled consumers or proactively roll out and run a safe smoke execution before T8.

### 32.5. Long-Running Batch Holding an Old Session

A worker imports 50,000 Orders using MongoDB client gen-41, with batches running several minutes. When T6 starts, you cannot abruptly close the old client right after v18 is published.

A safe drain:

~~~text
new jobs:
  use client generation v18

existing gen-v17 job:
  finish current atomic unit
  checkpoint durable progress
  release old connection/session
  resume next unit with v18

after all workers:
  old lease count -> 0
  close old clients
~~~

If an operation times out under forced closure, readback and idempotent retries must resolve **unknown outcome**; never mint a new Order ID just because rotation dropped the response.

### 32.6. If the Secrets Manager Goes Down at T4

- Existing pods running with still-valid credential A continue per policy.
- New canary pod cannot fetch v18: stays Not Ready, rollout pauses.
- Retries to secrets manager use rate limits/backoff, never tight infinite loops.
- Never fall back to hardcoded passwords or staging secrets.
- Never revoke A while most of the fleet lacks v18.
- Once the manager recovers, validate v18 and resume rollout.

This applies to routine rotation. If A is compromised, the incident commander may opt for immediate revocation despite temporary availability loss; security incident procedures differ from routine changes.

### 32.7. Expected Outcome

A post-change-window report might state:

~~~text
Rotation change: rot-mongo-orders-2026-11-29
Affected workloads: 18/18
New credential version: v18
New generation active: all listed workloads
Read/write probes: PASS
Old generation leases: 0
Old MongoDB user A: REVOKED
New MongoDB user B: ACTIVE
Fresh login using A: REJECTED
TLS verification: ENABLED
Auth error increase after revoke: 0 within observation window
Batch/outbox reconciliation: PASS
Rollback to A: NOT ALLOWED after revoke
Status: COMPLETED
~~~

Illustrative figures must be backed by real lab metrics/audits. "18/18" is based on the defined inventory, never inferred solely from 12 HTTP pods; if new apps or uninventoried crons exist, update the denominator.

### 32.8. Why Keep Redis/Cassandra/Neo4j Separate?

When rotating only MongoDB user A→B, there is no default reason to rotate Redis/Cassandra/Neo4j secrets simultaneously. Bulk simultaneous changes expand blast radius and complicate fault isolation. However, if a shared credential or host/workload identity is suspected compromised, incident scope may span related backends per threat model and evidence.

## 33. Testing: Proving Rotation Works Rather Than Just "Config Changed"

### 33.1. Test Levels

| Level | Verifies | Does Not Prove |
|---|---|---|
| Unit | SecretProvider, bundle validation, version comparison | Real driver auth |
| Integration | MongoDB/Redis/Cassandra/Neo4j clients with users A/B | Production load, 20 pods |
| Component | Client generation swap/drain, cancellation | Real IAM/secrets manager propagation |
| Deployment/staging | Kubernetes sync/rolling rollout, readiness, LB | All production scenarios |
| Soak/load | Pool surges, long cursors, auth error spikes | Every rare failure mode |
| Incident drill | Emergency revocation, recovery, auditing | Zero attackers remain in system |
| Security review | Least privilege, zero secret leaks, TLS | Absence of unrelated app bugs |

### 33.2. Secret Provider Unit Tests

- Missing reference → fail closed, never return fake/default values.
- Secret bundle combining username from v1 and password from v2 → reject.
- Old version notification arriving after v2 → never downgrade.
- Concurrent refresh calls → single-flight/bounded requests.
- Secrets manager returns transient HTTP error → bounded retry.
- Manager permission denied → alert/config error, no retry storm.
- Approaching `expiresAt` → refreshes ahead of expiry with safety margin.
- Secret material never appears in `toString`/JSON/logs per policy.
- Repeated refresh of identical version → does not needlessly rebuild pools.
- Auth scope and secret reference cannot be chosen by HTTP users.

### 33.3. MongoDB Integration Tests with Users A and B

1. Create test users A and B with least privilege on a test database.
2. Create `MongoClient` A and confirm read/write canary passes.
3. Create `MongoClient` B before revoking A and confirm equivalent permissions.
4. Run a long operation on A concurrently with new requests on B.
5. Promote B and ensure no new leases are granted to A.
6. Wait/drain A; verify all transactions/reads on A finish per policy.
7. Revoke A.
8. Open a **new connection** with A and verify authentication is rejected.
9. Reconnect B and verify reads/writes still pass.
10. Verify zero lost or duplicated business mutations across the client switch.

Run tests with TLS hostname verification enabled; never disable security to simplify test setup. On self-managed databases, test user administration requires separate privileges and isolated environments—never run ad-hoc create/drop users in production.

### 33.4. Redis and Cassandra Scenarios

**Redis:** two ACL users with equivalent command/key patterns; rotate connections; verify `GET/SET` within namespace, admin commands denied, and Redis Streams pending entries are preserved across consumer restarts.

**Cassandra:** two roles with `SELECT/MODIFY` on target keyspaces; build two `CqlSession` instances with TLS; test paging and write timeouts mid-cutover; confirm stale workers never blindly retry non-idempotent counter updates.

### 33.5. Neo4j and Graph Permissions

Create two test users/roles; build two Driver generations; run `MATCH/MERGE` with uniqueness constraints and transaction scopes. Close the old Driver after records/cursors finish consuming; canaries must verify permitted graph mutations, not just `verifyConnectivity()`.

### 33.6. Kubernetes Rotation Tests

- Env-based secret: update Secret and verify running processes **do not** automatically switch credentials; rolling restart updates them.
- Projected-volume secret: test propagation lag, watcher events, atomic bundles, config reload, and client reconstruction.
- Stale pod unupdated: do not revoke A early.
- New pod fails startup: rollout preserves healthy old pods per policy.
- Secret store outage and kubelet/cache lag: alert, no unsafe fallback.
- Pod OOM during double pool init: capacity controls/drain function properly.
- Autoscale mid-rotation: new pods pick up v2, never old templates.
- Long-running CronJob: version inventory and post-rotation resumption.

### 33.7. Fault Injection

| Scenario | Evidence Required |
|---|---|
| Secret v2 wrong password | Canary fails, v1 not yet revoked |
| Secret v2 lacks update permission | Rollout halts, admin not arbitrarily granted |
| Server cert changes CA before client | TLS failure detected and trust rollover handled |
| Old client not drained | Revoke gate blocks or requires explicit incident override |
| Client cancelled mid-query | Lease released, wrong generation not closed |
| Write committed then response lost | Idempotent retry/readback; no double effect |
| Redis ACL v1 revoked | New login on v1 fails, v2 still works |
| Cassandra pool reconnects | Uses promoted credential version |
| Neo4j transaction in flight | Driver not closed prematurely per scope policy |
| Secrets manager rate limited | Bounded/jittered refresh, no storm |
| Two rotation events out of order | Newer version not downgraded |
| Rollback after v1 revoked | Predictable fail/forward fix, no reuse of compromised secret |
| Debug tracing enabled | No password/token/private URI emitted |
| Large pod clock skew | Token expiry/clock anomaly alerted |

### 33.8. Dedicated Secret-Leak Tests

Use synthetic credentials with unique recognizable patterns in test environments, exercise startup/auth failure/rotation/timeout paths, and **scan all test logs/traces/artifacts** to prove those patterns never appear. Never run this test with real credentials. Run secret scanners on source/CI and verify management endpoints are protected/sanitized.

### 33.9. True Zero-Downtime Testing

A 3-request smoke test is insufficient. Under sustained read/write traffic and multiple connections:

- Track HTTP 5xx, p95/p99 latency, and backend auth errors throughout.
- Measure active generations/leases and pool connection surges.
- Validate data correctness by business IDs, not just HTTP success counts.
- For single-password backends disallowing overlap, test actual maintenance/failure budgets rather than claiming zero downtime.
- On abrupt process restarts, confirm batch/stream checkpoints neither lose nor duplicate records.
- Mark PASS only when meeting predefined SLOs.

## 34. Hands-On Lab: Safe Credential Rotation for a Java NoSQL Service

**Objective:** build a small Java service using MongoDB or another NoSQL backend that loads credentials via a secret provider and rotates to a new version with verified authentication, authorization, draining, and revocation of the old version. Never use production credentials or grant admin rights in the lab.

### Part A — Define Two Configuration Categories

~~~text
Non-secret configuration:
  backend type, host/port, database
  tlsEnabled, truststore reference
  connectTimeout, poolSize
  secretReference

Secret material (separate, protected):
  versionId, principal/username
  password/token/certificate reference
  expiresAt (if any)
~~~

Requirements: no plaintext in source/images/CI logs; workload reads only its own secret reference; all connections enforce TLS verification; HTTP callers cannot supply arbitrary `secretRef` or DB hosts.

### Part B — Versioned Mock SecretProvider

~~~java
import java.time.Instant;

public interface VersionedSecretSource {
    SecretMaterial load(String reference);
    String activeVersion(String reference);
}

public record RotationEvent(
    String secretReference,
    String newVersionId,
    Instant publishedAt
) {}
~~~

Create test secrets v1/v2 with **synthetic** data. Test a v2 refresh notification arriving before v1; the client must not downgrade to the older version. `RotationEvent` carries metadata only, no passwords/tokens. Secret bundles missing username/password must be rejected rather than mixing v1/v2 fields.

### Part C — Choose a Client Lifecycle Strategy

**Rolling deployment:** new pods fetch v2 at startup, create new clients, and pass readiness before old pods drain.

**In-process hot swap:** `GenerationManager` uses leases/refcounts to block closing clients still in use. Prove these state transitions:

~~~text
gen-v1: ACTIVE -> DRAINING -> CLOSED
gen-v2: CREATED -> VALIDATED -> ACTIVE

Invalid:
  CREATED -> ACTIVE without auth/role probe
  DRAINING -> CLOSED while activeLeases > 0
  ACTIVE(v2) -> ACTIVE(v1) after v1 revoked
~~~

### Part D — Permission-Scoped Canary

1. User A reads and writes a test record with a stable ID.
2. Create user B with **equivalent least-privilege** permissions to A.
3. Connect as B over TLS and verify read.
4. Have B perform an idempotent update within allowed scope.
5. Attempt an unpermitted admin operation; it must be denied.
6. Distinguish auth failure, authorization failure, and TLS handshake failure.
7. Never log secret objects or connection strings during tests.

### Part E — A→B Rotation

~~~text
T1: Create credential B; A remains valid.
T2: Build & validate client generation B.
T3: Publish v2; new work uses B.
T4: Hold a long-running operation on A.
T5: Operation A finishes; lease count drops to 0.
T6: Close A client/connection pool.
T7: Revoke user A.
T8: Fresh login on A fails; login/read/write on B pass.
~~~

Measure `activeGeneration`, `oldLeaseCount`, `secretRefreshAge`, `authenticationFailures`, and DB client pool metrics. After revoking A, rolling back to password A is no longer valid.

### Part F — Failure Injection

| Fault | Result to Prove |
|---|---|
| v2 wrong password | Canary FAILS, not promoted |
| v2 missing write permission | Canary FAILS; admin not granted |
| Secrets manager down | No hardcoded fallback; valid v1 retained per policy |
| Incomplete secret bundle | Rejected before client creation |
| Out-of-order version notifications | No downgrade |
| Unfinished old operation | Drain gate blocks premature close |
| App cancels mid-write | Cancel not treated as rollback; idempotency preserved |
| DB revokes A before cutover | Clear auth failure reported, incident recovery triggered |
| Too many new pools | Concurrency/capacity limits enforced |
| Server cert signed by unknown CA | TLS FAILS, verification not disabled |
| Password appears in logs/traces | Test FAILS, redaction fixed |
| Pod crashes mid-batch | Replays via stable operation ID |
| Cron worker unrotated | Revoke gate detects it |
| Manager returns expired token | Client not created with invalid token |

### Part G — Compare Two Secret Delivery Channels

- **Env + rolling restart:** simple deployment, though Secret env updates do not change running processes; requires Deployment rollout.
- **Volume/external manager + hot swap:** flexible refresh, though requires synchronized username/password versions, client reconstruction, draining, and race protection.

Select one approach and explain trade-offs by workload: short HTTP requests, streaming cursors, long transactions, or batch workers.

### Part H — Acceptance Criteria

| Item | Evidence |
|---|---|
| Secret placement | Zero plaintext in committed source/configs |
| Workload identity | Only the right principal can retrieve the secret |
| Least privilege | Required read/write passes, admin actions fail |
| Transport | TLS certificate + hostname verification |
| Versioned bundle | User/password/key share consistent version |
| Safe cutover | B verified before A revoked |
| Client lifecycle | Leases/draining, old pools closed |
| Expiry/failure | Policy-driven retries/timeouts/fail-closed |
| Zero exposure | Logs/traces/artifacts contain no test secret |
| Recovery | Routine rollback pre-revoke, forward fix afterward |
| Data safety | Zero lost/duplicated writes across reconnects |
| Observability | Version/old usage/auth failures/expiry tracked |
| Audit | Change owner, timestamps, proof references |
| Final revoke | Fresh authentication on A fails |

**Passes** when the service meets defined availability targets, the new credential passes real read/write verification, the old client accepts no new work, the old credential is revoked, all errors are classified/observable, and zero plaintext secrets appear in inspected artifacts.

## 35. Anti-Patterns in Credential Management

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Password in committed `application.yml` | Git history leak | Secret reference + runtime injection |
| Secrets in build-time Docker `ARG`/`ENV` | Image layers/history | Runtime delivery |
| Logging connection URI with password | Credential leak via logs/APM | Driver auth API, redaction |
| Using DB admin for app | Privilege escalation | Least-privilege principal |
| Single user shared across all services | Large blast radius | Per-workload/environment users |
| Same secret for dev and prod | Dev compromise spreads to prod | Separate identities |
| Treating Kubernetes Secret Base64 as encryption | No confidentiality | RBAC + encryption at rest |
| Updating env Secret expecting live process change | Pods stay on v1 | Rolling restart |
| Updating volume file expecting live pool change | Old auth stays in pool | Explicit client rebuild/drain |
| Revoking old password before rollout | Reconnect outage | A/B overlap |
| Treating new secret alias as completed rotation | Pods/CronJobs still on old version | Fleet version inventory |
| Closing old client right after pointer swap | In-flight operations fail | Leases/refcounting/draining |
| Leaving old user active indefinitely | Extended attack window | Overlap deadline |
| Rolling back to compromised password | Ongoing compromise | Forward fix/incident policy |
| Granting admin when canary lacks rights | Excessive privileges | Fix minimal role |
| Treating ping pass as full permission proof | Writes still fail | Representative read/write probes |
| Disabling TLS hostname verification | MITM/wrong server | Fix CA/SAN/truststore |
| Rotating server cert before truststore | TLS outage | Overlapping CA rollover |
| Logging `SecretMaterial` or config dumps | Leaks secret/metadata | Never log secret objects |
| Blocklisting only the word `password` | Tokens/URIs/private keys still leak | Allowlist logs, leak tests |
| Using secret tokens as metric labels | Credential leak/cardinality | Safe metadata |
| Secret cache with no TTL | Misses rotation/expiry | Version refresh policy |
| All pods refreshing at the exact same second | Secrets manager thundering herd | Jitter/single-flight |
| Retrying failed auth indefinitely | Lockouts/retry storm | Fail fast + alert |
| Secrets manager outage -> hardcoded fallback | Security bypass | Fail closed |
| Forgetting CronJobs/CDC workers | Old user remains active | Consumer inventory |
| Monitoring only HTTP error rate | Background jobs stall silently | End-to-end metrics |
| Not testing reconnect with old user post-revoke | Unverified revocation | Fresh negative auth test |
| Only deleting leaked secret from current Git HEAD | Old value remains in history/clones | Revoke/rotate + incident response |
| IAM role reading all secrets | Blast radius | Scoped secret access |
| Attaching prod heapdump to tickets | Plaintext in memory | Protect dumps/support bundles |
| Retrying non-idempotent writes after cancel | Double mutation | Stable operation IDs |
| Accepting `secretRef` directly from HTTP input | Cross-tenant/SSRF | Trusted config |
| Tracking only secrets manager version | Unknown active pool generations | Client-generation telemetry |
| Assuming lease renewal re-auths pools | Session lifecycle ignored | Driver-specific verification |

### 35.1. Checklist Before Revoking Old Credentials

1. New secret created and verified with proper permissions?
2. TLS certificate/hostname verification passed?
3. All workloads—pods, workers, CronJobs—inventoried?
4. All workloads reporting the new client generation?
5. Old-generation active leases at 0 or properly handled?
6. Representative read/write/transaction probes passing?
7. Auth/authorization error rates and p99 stable?
8. Connection surges, memory, and secrets manager request rates within bounds?
9. Old-credential auth attempts dropped as expected?
10. Long-running jobs drained/checkpointed?
11. Rollback gates and incident exceptions documented?
12. Revocation authorized/approved?
13. Fresh authentication with old credentials fails?
14. Logs/traces/audits free of plaintext?
15. Post-rollout business-record reconciliation needed?

Without this evidence, routine rotation cannot be considered complete. During an emergency compromise, the security incident owner may prioritize early revocation and accept documented availability trade-offs in the incident report.

## 36. Self-Assessment Questions

1. How does a secret differ from a credential and a workload identity?
2. How do authentication and authorization differ?
3. Why must HTTP callers never pass arbitrary secret references?
4. Is storing a password in a private Git repository risky?
5. Does deleting a password from a current file remove it from Git history?
6. How can build-time Docker `ARG` expose credentials?
7. Are environment variables an unconditionally secure secret channel?
8. Does updating a Kubernetes Secret change env vars in a running JVM?
9. If a Secret volume file changes, does `MongoClient` automatically adopt the new credential?
10. Is Base64 in a Kubernetes Secret encryption?
11. How do TLS and encryption at rest address different risks?
12. Why is TLS hostname verification important?
13. How does `trustAll` make rotation "easier" yet insecure?
14. How does mTLS differ from server-authenticated TLS?
15. Why does CA rotation typically require a trust overlap phase?
16. Do secrets manager ACLs and DB roles replace one another?
17. Why must an API service avoid using a MongoDB admin user?
18. Why can a principal succeed on `ping` yet fail an `update`?
19. What TTL/refresh and bounds does a secret provider cache require?
20. Why does Java `String` make actively wiping plaintext difficult?
21. Which fields can cause logs/traces to leak secrets unintentionally?
22. Why is allowlisting log fields better than only filtering the keyword `password`?
23. How can secret version IDs be used safely as telemetry?
24. When is credential rotation truly complete?
25. Why is A/B principal overlap usually safer than changing a single user's password in-place?
26. What are the prepare–validate–publish–cutover–drain–revoke steps?
27. What risks increase during the overlap window?
28. Can you roll back to v1 after v1 has been revoked?
29. For suspected compromised credentials, should v1 be restored to prevent an outage?
30. Why is ping-only readiness insufficient to verify roles?
31. What race occurs when closing the old client right after an `AtomicReference` swap?
32. Which lifecycle problem do leases/refcounting solve?
33. How long must a lazy reactive `Publisher` retain a client lease?
34. Why can long-running transactions delay revocation?
35. How do MongoDB SCRAM and x.509 credentials differ in lifecycle?
36. Why does MongoDB auth success not imply collection write permissions?
37. How do Redis ACL key patterns limit blast radius?
38. How must live Redis connections be handled after ACL revocation?
39. Can Cassandra `CqlSession` reconnect using an old secret?
40. Does a Neo4j Driver created with `AuthTokens` at startup automatically switch existing sessions?
41. Does DynamoDB require a long-lived database password?
42. What advantages do cloud workload IAM roles have over static access keys?
43. How does lease renewal differ from rotating to a new credential?
44. Why refresh tokens ahead of expiry with jitter?
45. How should a secrets manager outage affect pods holding still-valid credentials?
46. Should auth failures retry continuously like transient network timeouts?
47. Which consumers are missed if monitoring only HTTP pods?
48. Does a new secret alias/current pointer prove pools have switched credentials?
49. How does emergency rotation differ from routine rotation regarding security vs. availability?
50. What evidence proves old credentials cannot authenticate, new clients work properly, and data is neither lost nor duplicated after cutover?

**Conclusion:** In Java NoSQL access, credentials are **secrets with a lifecycle**, not merely static connection settings. Protect them at provisioning, read permissions, logging, and TLS; simultaneously track **which client/pool uses which version**. Safe rotation requires creating the new credential, verifying permissions with representative operations, publishing consistent versions, cutting over workloads, draining old sessions, revoking old credentials, and monitoring post-revocation. MongoDB, Redis, Cassandra, Neo4j, and DynamoDB differ in authentication/refresh mechanics; updating a secret in the manager does not automatically update all clients. Runbooks, idempotent retries, connectivity tests, and observability provide the evidence ensuring the system both **protects secrets** and **operates reliably when credentials change**.
