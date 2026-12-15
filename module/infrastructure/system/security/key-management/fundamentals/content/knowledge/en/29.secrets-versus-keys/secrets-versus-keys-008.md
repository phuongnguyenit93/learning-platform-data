# Secret Managers

A **secret manager** is a service or system dedicated to managing the lifecycle of secrets that applications and humans need to authenticate or access resources. Secrets can include database passwords, API tokens, service account credentials, private keys, certificate bundles, webhook signing secrets, or bootstrap credentials for connecting to other systems.

A secret manager centralizes storage, provisioning, access control, versioning, rotation, revocation, and auditing of secrets. Applications retrieve secrets from a controlled source when needed rather than embedding values into source code, configuration files, or container images. This reduces unmanaged copies and allows an organization to change credentials without modifying source code or re-releasing every application.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, secret managers must be understood alongside KMS/HSM and cryptographic key management. Secret managers handle diverse secrets used for authentication; KMS manages key objects and provides cryptographic operations; HSMs protect key material within a dedicated boundary. These services can integrate with one another while fulfilling distinct responsibilities.

## 1. What Problems Does a Secret Manager Solve?

In a system without centralized secret management, credentials often appear in many places:

- Database passwords sitting in `application.properties` files.
- API tokens hardcoded in source code or deployment scripts.
- Private keys copied into container images.
- Production credentials shared via chat or email.
- The same password reused across multiple services and environments.
- When personnel leave a team or a token leaks, nobody knows which copies need replacement.

These practices make control and revocation very difficult. A secret can persist in Git history, build artifacts, logs, backups, image registries, developer laptops, and multiple deployments. Deleting a current configuration file does not eliminate earlier copies.

A secret manager establishes a controlled management point to:

1. Store secrets encrypted at rest and protect transport during provisioning.
2. Authenticate workloads or users before allowing secret reads.
3. Grant permissions per secret, environment, application, and operation.
4. Manage versions, rotation, expiration, and revocation.
5. Record audit events showing who or which workload accessed a secret.
6. Reduce passing secrets through manual channels and static configs.
7. Support time-limited dynamic secrets, such as database credentials generated exclusively for a workload.

A secret manager does not make secrets invulnerable. If a workload authorized to read a secret is compromised, an attacker can retrieve or use that secret. Therefore, you must also control workload identities, access permissions, secret lifetime in memory, and the actions permitted by the credential.

## 2. How Do Secrets, Cryptographic Keys, and KMS Differ?

Secret is a broad concept: any confidential data a system needs to keep private. A cryptographic key is a type of secret with a specific cryptographic structure and purpose. A KMS focuses on managing key objects and can execute operations without returning key material to applications.

| Object | Examples | Typically Appropriate Management Approach |
|---|---|---|
| Password | Database or service account password | Secret manager; database should support dedicated credentials and rotation |
| API token | Token for calling external services | Secret manager with scopes, expiration, and revocation procedures |
| OAuth client secret | Secret authenticating an application to an authorization server | Secret manager; combined with rotation and client authentication policies |
| Webhook signing secret | HMAC secret for verifying webhooks | Secret manager; version overlap when changing secrets |
| Private key | TLS, document signing, or workload signing private key | Prefer KMS/HSM or appropriate keystore; secret manager may hold files/bundles when needed |
| DEK/KEK | Data encryption key or key encryption key | KMS/HSM and envelope encryption; restrict raw key export |
| Public certificate | X.509 certificate | Can be distributed via trust stores/config; must ensure origin and integrity |

| System | Primary Responsibility | What Applications Typically Receive |
|---|---|---|
| Secret manager | Store, provision, version, rotate, and audit secrets | Secret values or references/leases |
| KMS | Manage key objects, policies, and encrypt/decrypt/sign/wrap operations | Key IDs, ciphertexts, wrapped keys, or operation outputs |
| HSM | Protect and use key material inside a hardware boundary | Key handles and operation outputs; keys may be non-exportable |

An architecture may use a secret manager to store database passwords and tokens, use a KMS to encrypt the secret store or wrap DEKs, and use an HSM to protect KMS root keys or high-value signing keys. Clearly define which system is the source of truth for each secret type to avoid duplicate copies and out-of-sync rotation workflows.

## 3. Common Types of Secrets

A secret manager can manage several categories of data:

| Category | Examples | Characteristics to Note |
|---|---|---|
| Data access credentials | Database username/password, cache password | Should create separate identities per service, restrict privileges, and rotate |
| API credentials | API keys, bearer tokens, OAuth client secrets | Usually carry scopes, audience, expiration, and revocation at the issuing system |
| Infrastructure credentials | Cloud access keys, SSH credentials, deployment tokens | Prefer workload identities or short-lived credentials to reduce static secrets |
| Application secrets | HMAC secrets, encryption passphrases, license secrets | Tied to purpose and version; never reuse across environments |
| TLS material | Private keys, certificate chains, keystore passwords | Private keys need strict protection; public certificates do not need secrecy |
| Bootstrap secrets | Initial tokens for a workload to authenticate to the secret manager | High risk because access unlocks other secrets; keep lifetime and scope small |
| Dynamic secrets | Lease-issued database users/passwords | Have TTL, renewal, and revocation; applications must handle expiration |

Do not dump every kind of sensitive data into a secret store just because it is convenient. Personal data, business records, or large encrypted datasets require appropriate storage and control systems. A secret manager is meant for confidential values provisioned as credentials or key material, not a general-purpose database for all sensitive data.

## 4. Basic Architecture of a Secret Manager

A typical architecture includes workloads, an authentication layer, a policy engine, encrypted storage, auditing mechanisms, and a KMS/HSM protecting storage encryption keys.

```mermaid
flowchart TD
    A[Workload / application] --> I[Workload identity]
    I --> G[API / Secret manager]
    G --> P[Policy engine]
    P -->|Allowed| S[Encrypted secret storage]
    S --> R[Secret response / lease]
    R --> A
    K[KMS / HSM] --> S
    G --> L[Audit log]
    P --> L
    A -->|TLS| G
```

Components carry distinct responsibilities:

- **Workload identity:** identifies the application or process requesting a secret, e.g., cloud role, service account, certificate, or machine identity.
- **API endpoint:** receives requests over an authenticated and encrypted channel.
- **Authentication:** verifies identity and validity of the credential used to log in.
- **Policy engine:** decides whether an identity is allowed to read a specific secret path, version, or operation.
- **Secret storage:** stores secrets, metadata, versions, and states; data is protected at rest.
- **KMS/HSM:** protects keys used to encrypt storage or performs key protection operations depending on architecture.
- **Audit pipeline:** records access events, policy changes, version creations, rotations, and revocations.
- **Lease/rotation controller:** manages lifetimes of dynamic secrets or replacement workflows for static secrets.

A secret manager should be deployed as a high-availability control plane. When the service is unavailable, applications must follow predefined behavior: refuse to start, continue using a cached secret within a short window, or fail over to an approved backup endpoint. Never invent a default fallback secret to keep an application running.

## 5. Authentication and Access Authorization

A secret manager must determine two things: **who is requesting** and **what are they allowed to do**. Successful authentication does not imply permission to read every secret.

### 5.1. Prefer Workload Identity

Workload identity lets applications prove who they are without holding a long-lived credential to log into the secret manager. Depending on the platform, you can use:

- Cloud workload roles or managed identities.
- Kubernetes service account tokens bound to the workload.
- Certificate-based machine identities or mTLS.
- Identity federation from an enterprise identity provider.
- Bootstrapped and restricted agent or node identities.

If a bootstrap token is unavoidable, it needs a short TTL, clear audience and scope, and only enough permissions to fetch the next credential. Never share one admin token across all pods or environments.

### 5.2. Least Privilege and Per-Secret Policies

Policies should restrict by:

- Secret path or resource ID.
- Environment such as development, staging, and production.
- Workload identity, namespace, service, or tenant.
- Operations: read, create, update, delete, rotate, or administer.
- Permitted versions, if supported by the platform.
- Context such as audience, region, resource tags, or time.

For instance, `billing-api` should only be allowed to read the production billing database credential; it does not need access to payroll secrets, signing keys, or staging credentials. Secret read permissions and policy modification permissions should be separated.

### 5.3. Separating Operational Roles

| Role | Responsibility | Permissions to Restrict |
|---|---|---|
| Workload owner | Declares needed secrets and justification | Cannot grant themselves store admin rights |
| Secret administrator | Creates paths, metadata, and policies per workflow | Does not inherently use business credentials |
| Workload runtime | Reads secrets granted to its identity | Cannot create, delete, or alter policies |
| Security approver | Approves sensitive changes and exceptions | Cannot self-approve own changes when dual control is required |
| Auditor | Inspects audits and policies | Cannot read secret values without an approved request |
| Platform operator | Operates clusters, backups, and HA | Read access to secret values must be restricted and controlled |

Infrastructure admin privileges can indirectly create paths to secrets. Therefore, protect node admin permissions, control planes, snapshots, backups, audit pipelines, and KMS/HSMs as well.

## 6. Methods for Delivering Secrets to Applications

There are several ways to deliver secrets from a secret manager to a workload. Choose based on runtime and copy-control capabilities.

| Method | How It Works | Advantages | Risks/Trade-offs |
|---|---|---|---|
| Direct API | Application calls API and holds secret in memory | Controls fetch timing, integrates easily with rotation | Requires SDK, retries, caching, and token/lease handling |
| Agent sidecar | Agent authenticates and writes secret to a file or local endpoint | Decouples secret-fetching logic from business code | Adds operational component; files still need protection |
| CSI/secret volume | Platform mounts secret into workload filesystem | Application reads like a file; supports driver-based updates | Mount permissions, symlinks, file permissions, and refresh semantics |
| Environment variable | Runtime injects secret into process environment | Simple integration with legacy apps | Can leak via process inspection, crash dumps, diagnostics, or child processes |
| Init container | Fetches secret before application container starts | Useful when app needs config files at startup | Secrets can sit in shared volumes and do not auto-refresh |

No method eliminates all risks automatically. Direct APIs often allow better lifecycle control if implemented carefully; file mounts fit apps that only read files; environment variables require careful consideration because they can propagate to child processes and diagnostics.

### 6.1. Do Not Log Secrets on Read

Applications should place secrets only into the exact objects that need them. Never print API responses, config objects, or exceptions containing secret values. When diagnostics are needed, log the secret ID, version, timestamp, outcome, and correlation ID; never log secret values, tokens, or passwords.

### 6.2. Limit Copies in Memory

Keep secrets within the shortest possible scope. Avoid converting byte arrays into `String` if active clearing is needed; do not store secrets in static global caches indefinitely; restrict heap dumps and core dumps. If an API returns immutable strings, the application cannot reliably overwrite their contents; evaluate client design and provisioning mechanisms accordingly.

## 7. Secret Lifecycle

A secret has a lifecycle from request to revocation. Each phase needs an owner and corresponding evidence.

1. **Request:** identify what purpose the secret serves, which workload needs it, permission scope, and expiration.
2. **Generation or intake:** generate the secret using a CSPRNG or obtain it from a trusted issuing system; never use default values.
3. **Storage:** write into the secret manager over an authenticated channel; enable encryption at rest and owner/version metadata.
4. **Approval and policy:** bind the secret to an identity with least privilege.
5. **Provisioning:** workload authenticates and reads the right secret or receives a lease.
6. **Usage:** keep the secret in controlled memory or file mounts; avoid unintended logging and copying.
7. **Rotation/renewal:** replace the secret before expiration or upon risk signals; coordinate with the target system.
8. **Revocation:** revoke tokens, disable credentials, or remove access permissions when no longer needed.
9. **Destruction and recordkeeping:** dispose of old versions, backups, caches, and logs per retention policy; retain completion evidence.

```mermaid
flowchart TD
    A[Request and identify owner] --> B[Generate / issue secret]
    B --> C[Store and version]
    C --> D[Policy / approval]
    D --> E[Authenticate workload]
    E --> F[Deliver secret or lease]
    F --> G[Use and monitor]
    G --> H{Rotate or revoke needed?}
    H -->|Rotate| I[Issue new version]
    I --> J[Consumers switch to new version]
    J --> K[Revoke old version]
    H -->|No longer needed| K
    K --> L[Audit and close]
```

Merely storing a new version in a secret manager does not mean the target system has switched to the new credential. Rotation must synchronize both sides: the secret manager and the accepting database/API/partner. An overlap window is needed if the system supports two concurrent credentials.

## 8. Static Secret Rotation

Static secrets such as database passwords or API tokens can persist long-term and typically must be changed on schedule or during incidents. A safe rotation process must coordinate with the credential-issuing system.

Example with a database supporting two application accounts:

1. Create a new credential with equivalent or narrower permissions than the current credential.
2. Store the new credential as a new version in the secret manager.
3. Grant workloads permission to read the new version.
4. Update a canary group of instances and confirm connections succeed.
5. Switch all workloads to the new credential.
6. Monitor authentication errors, connection pools, and active requests.
7. Revoke the old credential in the database.
8. Mark the old version as retired, clear caches, and save audit evidence.

If the database only allows one password per user, a second user or another cutover mechanism may be needed to avoid downtime. Never change a password in the secret manager before knowing how applications and the database will stay synchronized.

### 8.1. API Token Rotation

For third-party API tokens, the workflow must account for active token limits, overlap windows, rate limits, audiences, and revocation procedures. A new token can be saved as a new version, yet the old token remains active until the provider revokes it. Verify status directly at the issuing system.

### 8.2. Versioning and Rollback

Each version should carry metadata such as `createdAt`, `createdBy`, owner, purpose, expiry, status, and reference ticket. Rollback should only be a temporary option within a defined window; if an old version was exposed or revoked, never restore it merely to fix a deployment error.

Do not delete an old version immediately upon creating a new version. Retain it per retention policy if needed for investigation or un-updated workloads, while blocking usage outside approved scope.

## 9. Dynamic Secrets and Leases

A dynamic secret is a credential generated on demand and usually short-lived, such as a per-workload database user or a TTL-bounded cloud credential. When the lease expires or is revoked, the secret manager or integrated system revokes the corresponding credential.

Dynamic secrets reduce the need to share a long-lived static password. Each workload receives its own credential, enabling finer attribution and revocation.

### 9.1. Lease Lifecycle

| Component | Meaning |
|---|---|
| Lease ID | Identifier for the credential issuance |
| TTL | Duration the credential is permitted to exist |
| Renewal | Extending the lease if allowed by policy and the target system |
| Revoke | Revoking the credential prior to expiration |
| Expiry | Expiration timestamp; verify the target system actually disables the credential |
| Consumer | Workload responsible for using and stopping use of the credential on time |

Applications must handle lease expiration while connection pools still hold open connections. Close or refresh connections, fetch new credentials, and retry under control. Never assume a database automatically drops all active sessions the moment a password or user is revoked.

### 9.2. When Are Dynamic Secrets Unsuitable?

Not every target system supports creating short-lived users or tokens. Some protocols or providers only issue long-lived credentials. In such cases, use static secrets with periodic rotation, narrow scopes, monitoring, and revocation workflows. Do not simulate dynamic secrets by frequently changing passwords if the system cannot switch cleanly.

## 10. Secret Managers and Java Applications

Java applications should access secrets through an abstraction so business code does not depend directly on a specific vendor. Concrete implementations can use a secret manager SDK, workload identity, or a local agent.

Example internal interface:

```java
import java.time.Instant;

public interface SecretProvider {
    SecretValue read(String secretId);

    record SecretValue(
            char[] value,
            String version,
            Instant expiresAt) implements AutoCloseable {

        public SecretValue {
            value = value.clone();
        }

        @Override
        public void close() {
            java.util.Arrays.fill(value, '\0');
        }
    }
}
```

Callers can bound secret usage lifetime with `try-with-resources`:

```java
try (SecretProvider.SecretValue secret =
        secretProvider.read("prod/billing/db-password")) {
    dataSource.configurePassword(secret.value());
    // Never log secret.value() or the entire SecretValue.
}
```

This is an illustrative abstraction, not a specific vendor SDK. The compact constructor clones the input array so `SecretValue` owns its own copy; callers should stop using the original input array after construction. `dataSource.configurePassword` represents an illustrative application configuration API, not a standard JDBC `DataSource` method; real implementations must avoid unintended copies and support updating connection pools when secrets change.

In Java, records require Java 16 or newer. On Java 8 or 11, implement a standard `AutoCloseable` class. Overwriting the array only shortens the lifetime of the application-managed copy; providers, JDBC drivers, the JVM, or libraries may have created internal copies.

### 10.1. Secret Caching

Querying the secret manager on every request can increase latency and system load. Caching can help, but requires rules:

- Short TTL matching sensitivity and secret lifetime.
- Invalidation mechanisms upon rotation or revocation.
- Never use stale secrets indefinitely when the secret manager is unreachable.
- Limit cache copies and access permissions.
- Never share caches across tenants or environments unless permitted by policy.
- Emit metrics for cache hits, refresh failures, secret age, and active versions.

Caching extends the window during which a secret remains usable after revocation. For compromised credentials, provide an emergency invalidation path or the ability to restart/refresh workloads to purge held copies.

## 11. Bootstrapping and Secret Manager Identity

A workload needs an initial way to authenticate before fetching its first secret. This is the bootstrap problem: the credential used to access the secret manager must also be protected.

Common models:

- **Workload identity:** platform issues a short-lived identity based on node, pod, VM, or service account.
- **Certificate bootstrap:** workload holds a client certificate issued and managed via PKI.
- **Identity federation:** secret manager trusts an identity provider and validates tokens by audience/issuer.
- **Agent injection:** an agent authenticates the workload and supplies secrets via files or local sockets.
- **Bootstrap token:** a scope- and time-limited token issued through an admin channel or provisioning system.

Never embed root tokens or admin credentials into images shared by all workloads. Root credentials should be reserved for approved break-glass procedures with short duration, dual control, and full auditing.

Bootstrap identities must be rotated and revoked independently of the secrets they retrieve. When a workload is decommissioned, its identity and associated leases/tokens must be revoked to prevent orphaned credentials.

## 12. Protecting the Secret Manager and Stored Data

A secret manager is a high-value target because it unlocks access to many other systems. Defense layers must include:

- **Encryption at rest:** encrypt storage with properly managed keys; protect key encryption keys with KMS/HSM when supported by architecture.
- **Encryption in transit:** require TLS and verify endpoint certificates/hostnames; use mTLS when mutual authentication is needed.
- **Authentication:** workload identity, short-lived tokens, or certificates; never shared admin credentials.
- **Authorization:** policies scoped by path, identity, operation, namespace, and environment.
- **Network boundary:** restrict endpoints, private connectivity, egress, and control-plane access.
- **Hardening:** patch versions, fix vulnerabilities, restrict plugins, and lock down OS privileges.
- **Auditing:** ship logs to a separate store with strict edit/delete controls.
- **Backups:** encrypt, separate permissions, store outside the failure domain, and drill restores.
- **Availability:** clustering, replication, health checks, rate limiting, and DR plans.

Storage encryption alone only protects data at rest in certain scenarios. If an attacker compromises secret manager admin rights or a workload with read access, the service will decrypt secrets as part of legitimate function. Thus, policies, identity, and auditing are just as critical as encryption.

## 13. Auditing, Monitoring, and Abuse Detection

Audit logs must answer: which identity accessed which secret, which version, at what time, via which operation, and with what outcome.

| Event | Metadata to Record | Do Not Record |
|---|---|---|
| Secret read | Identity, secret ID, version, timestamp, request ID, outcome | Secret value, password, token |
| Secret create/update | Actor, secret ID, new version, approval/ticket, timestamp | Secret content |
| Policy change | Actor, policy resource, sanitized diff, approval, timestamp | Authentication credentials |
| Rotation | Secret ID, old/new versions, consumer state, outcome | Old and new secrets |
| Lease create/renew/revoke | Lease ID, owner, TTL, target system, outcome | Plaintext dynamic credentials |
| Authentication failure | Identity reference, source, reason category, timestamp | Full tokens or private keys |
| Admin action | Actor, action, scope, session/correlation ID | Root tokens or session secrets |

Signals to monitor:

- A workload reading secrets outside its normal scope or operating hours.
- Spikes in secret read volume or an identity enumerating many paths.
- Policy changes, admin token creations, or unusual break-glass usage.
- New secret versions created without consumers migrating.
- Expired leases where credentials remain active in the target system.
- Audit log delivery stops, lags, or develops gaps.
- Repeated authentication failures, access from unfamiliar networks/sources, or attempts against unauthorized paths.

Audit logs should ship to a system independent from the secret manager, protected for integrity, with deletion rights tightly restricted. Never grant secret manager administrators full permissions to alter audit evidence without additional controls.

## 14. HA, Backup, and Disaster Recovery

If the secret manager goes down, applications may fail to start, fail to connect to databases, or fail to obtain new credentials. Designs must specify:

- RTO/RPO for secret metadata, versions, and policies.
- Synchronous vs. asynchronous replication and consistency during rotation.
- Backups of storage, metadata, audits, and configs; which pieces must be backed up together.
- Keys protecting backups and how KMS/HSM dependencies are recovered.
- Break-glass access when the identity provider or secret manager is unavailable.
- Backup endpoints and how clients verify them.
- How applications handle cached secrets during outages.
- Failover/failback workflows and post-recovery consumer checks.

Backing up a secret store without its decryption keys or without a way to recover identities/policies can render backups unusable. Conversely, backing up both secrets and protection keys without separating permissions creates a high-value target for attackers. Restore drills must run in an isolated environment with documented results.

Applications should never fall back to hardcoded secrets when the secret manager is unavailable. Safer behaviors include using cached secrets within an approved TTL, switching to an approved backup endpoint, or failing closed depending on purpose and criticality.

## 15. Incident Response When a Secret Is Exposed

When secret exposure is suspected, address the issuing source, secret manager, consumers, and target systems.

1. **Determine scope:** secret ID, version, credential type, owner, consumers, environment, and exposure window.
2. **Contain:** block compromised identities or workloads from continuing to read secrets; restrict access and preserve audit evidence.
3. **Rotate or revoke:** create new credentials or disable old credentials at the issuing system; do not merely delete the value in the secret manager.
4. **Update consumers:** transition workloads to the new version, restarting or refreshing caches/connection pools as needed.
5. **Check for unauthorized usage:** review secret manager, database, API provider, cloud IAM, and KMS logs.
6. **Clean up copies:** hunt for the secret in Git history, images, logs, backups, file mounts, and dumps; handle per incident procedures.
7. **Revoke related identities:** revoke affected bootstrap tokens, sessions, leases, and workload credentials.
8. **Verify:** test that the old credential is rejected, the new credential operates within proper scopes, and no consumers remain on the old version.
9. **Document:** record time of detection, rotation, revocation, consumer updates, and effective rejection; note owners and exceptions.

Deleting a secret from the store does not automatically revoke credentials in a database or API provider. If an attacker copied a password, token, or private key, they can keep using their copy until the target system invalidates it. Verify status directly where credentials are accepted.

## 16. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Hardcoding secrets in source code | Secrets spread into Git history, artifacts, and forks | Secret manager, secret scanning, and rotation on exposure |
| Using a root token for every workload | One compromised workload can access the entire store | Workload identities and least-privilege policies |
| Sharing secrets across environments | A staging leak can impact production | Separate namespaces, credentials, and policies |
| Updating only the secret manager without changing target systems | Old credentials remain active | Two-sided rotation and revocation verification |
| Injecting secrets via environment variables without evaluation | Leaks via process inspection, dumps, or child processes | Prefer appropriate identity/API/file mounts and minimize exposure |
| Caching secrets indefinitely | Revoked secrets continue to be used by workloads | TTLs, invalidation, and refresh policies |
| Not managing leases | Dynamic credentials persist after workloads terminate | TTLs, revoke hooks, and reconciliation |
| Logging full responses | Secret values appear in logs/observability | Metadata-only logging and redaction |
| Backing up without a key recovery plan | Cannot restore the secret store | Restore drills and protection of KMS/HSM dependencies |
| Using default secrets during secret manager outages | Creates a control-plane bypass | TTL-bounded caching, approved failover, or fail closed |
| Not revoking bootstrap identities | Old workloads can still retrieve secrets | Deprovision identities, tokens, and leases when workloads terminate |

## 17. Secret Manager Implementation Checklist

Before deploying a secret manager to production, confirm:

- [ ] Secrets are classified with defined owners, purposes, consumers, and environments.
- [ ] Clear separation exists between secrets managed in the secret manager and keys managed in KMS/HSM.
- [ ] Workloads authenticate with distinct identities; no shared root/admin tokens.
- [ ] Policies restrict access by secret path, identity, operation, and context.
- [ ] Secrets are encrypted at rest and transmitted over verified TLS.
- [ ] Versioning, expiration, rotation, and target-system revocation procedures exist.
- [ ] An appropriate delivery mechanism is chosen: API, agent, volume, or another method.
- [ ] Caches enforce TTLs and invalidation on rotation/revocation.
- [ ] Secrets never appear in source, images, logs, exceptions, or telemetry.
- [ ] Dynamic secrets manage lease owners, renewal, expiration, and revocation.
- [ ] Audit logs ship to an independent store with anomaly alerting.
- [ ] Backups, HA, and DR have been drilled, including KMS/HSM and identity dependencies.
- [ ] Break-glass procedures are approved and audited.
- [ ] Runbooks exist for secret exposure and verifying old credential rejection.

A secret manager centralizes control over secrets that applications need to use, yet its effectiveness depends on identity, policy, delivery mechanisms, two-sided rotation, and auditing. When designed properly, workloads receive only the secrets they need for as long as they need them; KMS/HSM protect foundational cryptographic keys; and operational procedures ensure credentials are genuinely replaced and revoked at target systems.
