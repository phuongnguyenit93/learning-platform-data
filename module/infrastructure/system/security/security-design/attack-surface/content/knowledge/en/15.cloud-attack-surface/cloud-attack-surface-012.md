# Cloud Secret

A cloud secret is authentication material or confidential data that an application, user, or workload needs to prove identity, establish connections, or execute authorized operations. Examples include database passwords, API keys, access tokens, refresh tokens, webhook signing secrets, private keys, third-party service credentials, and bootstrap secrets. If a secret leaks, someone else can use it just like the legitimate subject until the credential is revoked, expires, or is disabled.

In the cloud, secrets often traverse multiple systems: secret managers, key management services (KMS), CI/CD, container images, workloads, logs, backups, caches, support tools, and operational workflows. Encrypting data at rest is insufficient if too many principals can read plaintext, if secrets print to logs, or if stale copies persist after credentials rotate.

Cloud secret governance requires controlling the entire lifecycle: inventorying, classifying, creating, storing, distributing, using, rotating, revoking, deleting, and investigating leaks. This lesson focuses on designing and operating cloud secret management, including vaults, encryption, access controls, workload delivery, CI/CD, dynamic secrets, certificates, auditing, scanning, backups, and incident response.

## 1. What is a cloud secret?

A secret is a value that must stay confidential because anyone possessing it can authenticate, sign, decrypt, or access resources. A secret may be a string, a file, a key pair, or a multi-part credential object.

Examples:

- Database or cache connection passwords.
- Payment, email, or analytics provider API keys.
- Access tokens and refresh tokens.
- Private keys used to sign requests, JWTs, or artifacts.
- Webhook signing secrets.
- Service account or integration account credentials.
- OAuth application client secrets.
- Passwords or keys used for backups, replication, and data transfers.
- Bootstrap secrets used when initializing workloads.
- Certificate private keys and data required for TLS authentication.

A value does not have to be named `secret` to need protection. Connection strings can contain usernames and passwords; config files can contain tokens; URLs can embed credentials; environment variables can contain private keys. Classify by authentication or privilege capability, not solely by field name.

## 2. Distinguishing secrets, encryption keys, and certificates

Different types of confidential data serve distinct roles and require appropriate lifecycles.

| Type | Role | Examples | Primary controls |
|---|---|---|---|
| Application secret | Authenticates an app to a service | API key, client secret | Secret manager, scope, rotation |
| User/service credential | Authenticates a principal | DB password, service password | Identity lifecycle, least privilege |
| Token | Carries access rights for a lifetime | Access/refresh token | TTL, audience, revocation |
| Signing key | Signs data for others to verify | JWT signing private key | Key custody, signing policy |
| Encryption key | Encrypts or decrypts data | Data encryption key | KMS/HSM, key policy, rotation |
| TLS private key | Proves certificate ownership | Server private key | Certificate lifecycle, restricted use |
| Certificate | Holds public key and identity info | TLS certificate | Issuance, validation, renewal |

Secret managers typically store and distribute credentials. KMS manages keys used for encryption, decryption, or signing. HSMs protect key material inside dedicated hardware. Certificate authorities (CAs) issue and manage certificates. Services may integrate with one another, yet their roles should not be confused.

Rotating an encryption key is not the same as changing a database password or API key. Renewing a certificate also does not automatically revoke an old private key if that key remains accepted elsewhere.

## 3. Cloud secrets in the attack surface

A secret can leak at any point in its lifecycle:

~~~mermaid
flowchart TD
    G[Secret generation or issuance] --> V[Secret manager / vault]
    V --> A[Authenticated workload]
    A --> P[Process memory or mounted file]
    P --> S[Target service or API]
    V --> R[Rotation and versioning]
    R --> A
    V --> L[Audit events]
    P --> X[Logs, traces, crash dumps]
    V --> B[Backup or replica]
    L --> M[Central monitoring]
    X --> M
~~~

Common risk paths:

- Secrets committed to Git or saved in tickets, chat, and docs.
- Credentials inside images, build artifacts, user data, or IaC state.
- Principals granted broader secret read permissions than needed.
- Workloads retrieving secrets via loosely bound identities.
- Secrets leaked via logs, traces, exceptions, or URLs.
- Caches or temp files keeping copies after rotation.
- Backups or replicas retaining revoked secrets.
- Old secrets not disabled at the target system.
- Unauthorized modifications to secret manager or KMS policies.
- Secrets leaking without an inventory to locate consumers and revoke completely.

## 4. Building a cloud secret inventory

An organization cannot protect a secret if it does not know it exists, where it is used, or who is accountable. The inventory should cover secrets in cloud secret managers, CI/CD, applications, workloads, third-party systems, and related repositories.

### 4.1. Discovery sources

Cross-check:

- Cloud secret managers and vaults.
- KMS key inventories and key usage.
- Application configurations and deployment manifests.
- CI/CD variables, environments, protected files, and pipeline configurations.
- Infrastructure-as-code state and plan artifacts.
- Container images, build artifacts, and packages.
- Kubernetes Secrets and external secret integrations.
- Database users, service credentials, and integration accounts.
- Certificate managers and private key stores.
- Repository history and secret scanning results.
- Backups, snapshots, caches, and disaster recovery environments.
- Vendor portals and third-party-issued credentials.

Never read or export plaintext solely to build an inventory. Collect metadata, owners, secret types, storage locations, consumers, and statuses. For places that cannot be inventoried automatically, document limitations and accountable owners.

### 4.2. Fields to record

| Field | Content |
|---|---|
| Secret ID | Reference ID containing no secret value |
| Secret name | Name following conventions |
| Type | API key, password, token, private key, etc. |
| Provider / account | Owning platform and account |
| Store / path | Secret manager, vault, or secret path |
| Owner | Technical team and business owner |
| Consumer | Using workloads, pipelines, or services |
| Principal | Identities permitted to read or use the secret |
| Target system | System accepting the credential |
| Scope | Actions, resources, tenants, or environments |
| Version | Current version and status |
| Created / rotated | Creation date and most recent rotation |
| Expiry | Expiration or review date |
| Rotation method | Automated, dynamic, or manual |
| Classification | Sensitivity level and impact upon exposure |
| Backup / replica | Locations holding copies |
| Revocation method | How to disable at the target system |
| Evidence | Policies, audit events, and test records |

Never place secret values, passwords, recovery codes, or private keys in inventories, tickets, or reports. Use IDs or references linking back to the management store.

## 5. Classification and protection prioritization

Not all secrets carry equal impact. Prioritize by the privileges a secret unlocks, usable duration, revocability, and scope of dependent systems.

Classifications may include:

- **Critical:** root/emergency credentials, broad-impact signing keys, production admin credentials, or keys decrypting critical data.
- **High:** production database credentials, payment API keys, cloud automation credentials, and sensitive-privilege tokens.
- **Moderate:** internal service credentials with constrained scopes and rapid revocability.
- **Low:** experimental secrets constrained to sandboxes, containing no real data, with short TTLs.

Classification should weigh:

1. Permissions and resources the secret unlocks.
2. Number of workloads or tenants sharing it.
3. Whether the secret is usable from the Internet or strictly private networks.
4. Lifetime and ability to detect unauthorized usage.
5. Whether the target supports immediate revocation.
6. Whether copies exist in logs, caches, backups, or user devices.
7. Whether the secret allows altering IAM, logging, or security policies.

A narrow-scope secret shared across hundreds of workloads can carry a large blast radius. Administrative secrets with short TTLs still demand strict control because actions within the validity window can be high-impact.

## 6. Designing secret managers and vaults

A secret manager is a service for storing, versioning, and distributing secrets to authorized principals. Depending on the platform, it may integrate KMS, auditing, rotation, replication, and policies.

A sound design requires:

- Using an organization-approved secret manager or vault.
- Separating secrets by application, environment, tenant, and sensitivity.
- Using paths or naming conventions with owners and purposes.
- Restricting principals permitted to read, write, version, delete, or administer.
- Enabling encryption at rest and protecting transport.
- Enabling auditing for reads, writes, rotations, deletions, and policy changes.
- Managing versions and `current`/`previous`/`disabled` states.
- Establishing clear rotation and revocation mechanisms.
- Constraining replication and backups per classification.
- Maintaining availability, recovery, and break-glass plans.

Never lump all secrets into one store under one read-all role. Separate boundaries so a compromised workload or team cannot pull unrelated systems' credentials.

### 6.1. Naming conventions

Secret names should clarify purpose without revealing values:

~~~text
/prod/payments/database/credential
/prod/notifications/provider-api
/staging/catalog/search-service
/security/artifact-signing/private-key
~~~

Conventions must stay consistent across providers, accounts, regions, and environments. Never put passwords or tokens into names, tags, or descriptions.

### 6.2. Metadata and ownership

Every secret should carry metadata for owner, consumer, environment, classification, rotation policy, expiry, and target service. Metadata is not a secret value, yet still needs appropriate read controls because it can reveal topology or vendors.

## 7. Encryption at rest and key management

Secret managers generally encrypt data at rest using provider-managed or customer-managed keys. Some systems use envelope encryption: data is encrypted with a data encryption key (DEK), and the DEK is protected by a key-encryption key (KEK) in KMS.

~~~mermaid
flowchart LR
    P[Plaintext secret] --> E[Encrypt with DEK]
    K[KMS / KEK] --> W[Wrap DEK]
    E --> C[Ciphertext secret]
    W --> D[Encrypted DEK]
    C --> S[(Secret store)]
    D --> S
    S --> R[Authorized retrieval]
    R --> K
    K --> U[Unwrap DEK]
    U --> X[Decrypt for authorized consumer]
~~~

Principles:

- Use maintained encryption services and libraries.
- Protect KEKs with KMS/HSM per requirements.
- Separate secret reading permissions from key administration permissions when supported by the platform.
- Restrict which workloads can request decryption.
- Enable auditing for decrypts and key policy changes.
- Define how KEKs rotate and how data is re-encrypted.
- Protect backups of key metadata and recovery processes.
- Never store plaintext keys alongside ciphertext.
- Never roll custom cryptographic algorithms or protocols.

Encryption at rest reduces risk when storage media or copies are accessed out-of-band. It does not prevent an authorized application from reading plaintext secrets. Access policies, workload identities, and runtime controls remain essential layers.

## 8. KMS, HSM, and key management boundaries

KMS manages key objects and provides cryptographic operations via API. HSMs protect key material in dedicated hardware and may be used for higher control or compliance requirements.

Distinguish:

- **Secret manager:** stores credentials and serves versions.
- **KMS:** manages keys used for encrypting, decrypting, or signing.
- **HSM:** protects key material and performs cryptographic operations inside hardware.
- **CA / certificate manager:** issues, renews, and revokes certificates.

Review key policies:

- Who can create, disable, schedule deletion, or modify key policies?
- Which workloads can encrypt/decrypt?
- Can keys be used from other accounts or regions?
- Are there conditions by encryption context, resource, or principal?
- Is there separation of duties between key admins and secret consumers?
- Are audit events sent to an independent log archive?
- Does key deletion have a waiting period and recovery procedure?

Never grant KMS admin permissions merely because a workload needs to read a secret. Grant narrow decrypt permissions per key and context; never allow consumers to edit key policies or delete keys.

## 9. Controlling secret access

Permission to read a secret is typically equivalent to permission to use the credential. Thus, secret reading is sensitive and must be restricted as a privileged permission.

Access policy design must answer:

- Which principal needs the secret?
- Which workload or pipeline actually uses it?
- Which environment and tenant is the secret for?
- Is read access needed for all versions or only the current version?
- Does the principal need permissions to create, update, delete, or change policies?
- Are there conditions by account, region, network, workload identity, or context?
- How long do sessions and credentials accessing the secret last?
- How are permissions revoked when workloads or personnel end?

Principles:

- Each workload gets its own identity where appropriate.
- Grant read access only to specific secrets.
- Separate read, write, rotate, delete, and administer permissions.
- Never grant list-all-secrets if a consumer needs only one path.
- Avoid wildcards on resources or broad principals.
- Restrict cross-account access and external integrations.
- Periodically review permissions with owners and consumers.
- Use just-in-time access for sensitive manual reads.

Permissions to manage the secret store and permissions to use secrets should be separated. Someone able to create or update secrets can swap credentials workloads receive; someone able to delete secrets or keys can cause widespread outages.

## 10. Delivering secrets to workloads

Workloads should fetch secrets using authenticated identities over secure channels. Avoid embedding secrets in source code, container images, startup scripts, or widely distributed config files.

Common pattern:

1. Workload starts with a workload identity or narrow-scoped bootstrap credential.
2. Workload authenticates to the secret manager.
3. Secret manager evaluates principal, policy, and conditions.
4. Workload receives only the required secret/version.
5. Secret stays in memory or protected files for the minimum necessary time.
6. Application uses the secret to connect to target services.
7. Workload refreshes or reloads per rotation policy.
8. Audit events record access without logging plaintext.

Pseudocode example:

~~~python
# Illustrative flow; actual API depends on cloud provider.
identity = get_workload_identity()
secret = secret_manager.read(
    name="prod/payments/database/credential",
    identity=identity
)
database.connect(password=secret.value)
~~~

Never hardcode secret values or print them to the console. If a workload cannot fetch secrets because the store is temporarily unavailable, enforce fail-safe behavior and clear caching policies; never silently fall back to unmanaged stale credentials.

## 11. Environment variables, file mounts, and process memory

Methods for injecting secrets into processes carry trade-offs. No method is automatically secure if OS permissions, diagnostics, and logging are overly permissive.

| Method | Benefits | Risks to control |
|---|---|---|
| Environment variables | Easy application integration | Process dumps, diagnostics, child processes, debug output |
| File mounts | Can enforce filesystem permissions | File permissions, backups, container volumes, and copies |
| In-memory retrieval | Reduces persistent storage | Memory dumps, crash reports, debug tooling |
| Sidecar / agent | Decouples fetching logic from app | Agent privileges, local endpoints, and file lifecycle |
| SDK retrieval | Direct retrieval by identity | Dependencies, caching, retries, and error handling |

If using environment variables, never dump full environments into logs or debug endpoints. Restrict process and child-process inspection rights. If using files, set minimal permissions, use dedicated directories, and clean up. If using sidecars, protect local sockets or endpoints so unrelated processes cannot read secrets.

Do not keep secrets in memory longer than needed if applications can safely reload. However, clearing strings in managed runtimes may not guarantee all memory copies vanish; verify actual language and runtime behavior.

## 12. CI/CD and build pipelines

CI/CD typically holds permissions to read repositories, artifacts, registries, and deployment environments. If pipeline logs or runners are compromised, secrets can leak or be used to alter production.

Controls:

- Use OIDC/workload federation from the CI provider where supported by the platform.
- Constrain trust by repository, organization, branch, tag, workflow, and environment.
- Prefer short-lived credentials over static cloud keys.
- Separate build, artifact publishing, and deploy permissions.
- Use protected environments and approvals for production.
- Mask secrets in logs, without relying on masking as the sole protection.
- Never place secrets in build arguments or image layers.
- Never store secrets in build artifacts or caches.
- Restrict runner permissions and isolate jobs.
- Prevent forks or untrusted pull requests from accessing secrets.
- Audit secret access and deployment identities.
- Revoke credentials when runners, repositories, or integrations are compromised.

Never use one administrative cloud key across all pipelines. Each workflow needs permissions scoped to its repository, environment, and duty.

## 13. Secrets in source code, IaC, and container images

Secrets can surface in many places beyond application config files:

- Git working trees, commit history, branches, and forks.
- Terraform state, plan files, and provider debug logs.
- Cloud-init, user data, and launch templates.
- Dockerfiles, build arguments, image layers, and build caches.
- Helm values, Kubernetes manifests, and GitOps repositories.
- CI artifacts, test reports, and packages.
- IDE workspaces, local environment files, and developer backups.

Principles:

- Use references to secret managers rather than plaintext.
- Protect IaC state with encryption, access policies, and auditing.
- Never put secrets in build arguments; use build secret mounts or dedicated build mechanisms only when strictly necessary.
- Never commit secret files; use ignore rules and secret scanning.
- Never treat deleting a secret from the latest commit as revocation.
- Never save plans or debug outputs holding sensitive values to broadly shared places.
- Scan history, artifacts, and image registries alike.
- When a real secret is found, revoke/rotate first before cleaning copies.

Once a secret enters Git, it may persist in clones, forks, caches, CI logs, and backups. Removing a file from the current branch does not invalidate the old credential.

## 14. Rotation and versioning

Rotation replaces a secret with a new credential and updates consumers to use it. The objective is to bound the window during which credentials can be abused and limit impact upon leaks.

A rotation process requires:

1. Identifying owner, consumers, and target service.
2. Generating a new credential with equivalent or narrower scope.
3. Saving the new version in the secret manager.
4. Updating workloads in a defined sequence.
5. Verifying all consumers operate with the new credential.
6. Disabling the old credential at the target service.
7. Checking caches, jobs, and instances not yet updated.
8. Recording audits and rotation status.
9. Deleting or disabling old versions per retention policy.
10. Updating the inventory and next rotation date.

### 14.1. Overlap windows

Some target services allow two credentials to operate concurrently during transition. Overlap prevents downtime, yet must be time-bounded, monitored for old credential usage, and backed by an explicit revocation schedule.

Never leave two versions active indefinitely. If the target does not support overlap, plan cutover, rollback, and an appropriate change window.

### 14.2. Versioning

Every secret update needs a version ID, status, timestamp, and owner. Workloads should use version aliases or managed `current` pointers rather than permanently pinning expired versions. For apps requiring controlled change, pinning versions is acceptable with an update process and alerting.

### 14.3. Rotating encryption keys vs. credential rotation

Rotating a KEK in KMS may only swap the key protecting DEKs or create a new key version. It does not automatically change API keys, DB passwords, or tokens at target systems. Identify accurately which object is being rotated.

## 15. Dynamic secrets and short-lived credentials

Dynamic secrets are credentials generated on demand with defined scopes and lifetimes, which then expire or are revoked automatically. For example, a vault can create temporary database users or issue short-TTL tokens.

Benefits:

- Eliminates sharing a single long-lived password.
- Credentials bind to specific consumers or tasks.
- Shrinks usability windows upon leaks.
- Revocable by lease.
- Auditing easily correlates secrets with principals and timestamps.

Prerequisites:

- Target service supports creating and revoking credentials.
- Separate administrative privileges exist to mint credentials.
- TTLs suit job durations.
- Workloads handle renewals and expiration.
- Cleanup runs when jobs finish or fail.
- Concurrent credential counts are bounded.
- Fallbacks exist if the secret broker is unavailable.
- Audits never log plaintext.

Short-lived credentials can still be stolen and replayed while valid. Enforce narrow scopes, proper audiences, runtime protections, and usage monitoring.

## 16. Database secrets and service credentials

Database credentials often hold rights to read or alter sensitive data. Never share a single database admin account across all applications.

Principles:

- Create separate users per workload and environment.
- Restrict databases, schemas, tables, and actions.
- Separate read-only, read-write, migration, and administration.
- Use managed identities or IAM database authentication where supported.
- Prefer dynamic credentials if supported by the target service.
- Rotate passwords on schedule or upon risk events.
- Never place plaintext connection strings in logs.
- Cap connection pools and credential caches.
- Revoke users or passwords when workloads retire.
- Verify backups, replicas, and jobs are not still relying on old credentials.

Migration accounts may need higher privileges than runtime apps. Never share one credential across both deployment pipelines and daily request traffic.

## 17. Private keys, signing secrets, and certificates

Private keys can forge signatures or decrypt data, so key exposure can enable persistent spoofing or compromise encrypted data.

Controls:

- Prefer KMS/HSM signing APIs so private keys never leave protected boundaries when supported by the use case.
- Restrict principals permitted to request signing or decryption.
- Separate keys by environment, application, and purpose.
- Never share signing keys across multiple trust domains.
- Track key versions, algorithms, expirations, and consumers.
- Maintain procedures to rotate keys and distribute new public keys.
- Maintain overlap between old/new public keys when signature verification requires transition periods.
- Revoke certificates or keys upon compromise.
- Protect backups and recovery.
- Never send private keys into logs, tickets, or chat.

Certificates require managing issuers, subjects/SANs, chains, expirations, renewals, revocations, and installation locations. Public certificates are generally not secret; the accompanying private key is what requires protection. However, certificate metadata can still reveal hostnames and topology.

## 18. Secrets for Kubernetes and container workloads

Kubernetes Secrets are a mechanism for distributing sensitive data to Pods, yet Secret objects do not automatically guarantee strong protection. Base64 is encoding, not encryption.

Review:

- Encryption at rest for the cluster's datastore.
- RBAC restricting `get`/`list`/`watch` on Secrets.
- Separating namespaces and service accounts by workload.
- Never mounting secrets into containers that do not need them.
- Preferring external secret stores or workload identity where appropriate.
- Restricting node and control plane Secret read permissions.
- Avoiding secrets inside ConfigMaps or images.
- Using projected volumes or supported refresh mechanisms.
- Setting appropriate file permissions.
- Inspecting etcd backups and snapshots.
- Monitoring secret creation, updates, reads, and RBAC changes.
- Deleting secrets and workload bindings when applications retire.

When using CSI drivers or external secret operators, control the controller's identity, sync permissions, caches, file mounts, and behavior when the secret manager is unavailable. Do not assume an external store eliminates all copies inside the cluster.

## 19. Cross-account, cross-region, and secret sharing

Secrets may be shared across accounts, projects, subscriptions, regions, or organizations. Every link widens the principals able to access them and the locations needing revocation during incidents.

Inventory:

- Secret-owning account.
- Consumer accounts and principals.
- Resource policies or cross-account trusts.
- KMS keys and decrypt permissions.
- Regional replicas and replication roles.
- Synchronized secret versions.
- Consumer environments.
- Owners on both sides and sharing purpose.
- Revocation methods and expirations.

Principles:

- Share only with explicit accounts and principals.
- Separate production and non-production secrets.
- Never share one credential across multiple tenants without justification.
- Restrict replication per data residency and business continuity.
- Protect permissions to delete or alter replicas.
- Inspect policies at both the secret store and KMS.
- Revoke trusts when integrations end.
- Verify copies in other regions after rotation and deletion.

Private connectivity or belonging to the same organization is insufficient reason to grant secret read rights. Each consumer still needs its own identity and authorization.

## 20. Caching, backups, and availability

Applications may cache secrets to lower latency or stay running during brief secret manager outages. Caching multiplies copies and can extend the usability of stale credentials.

Cache design must specify:

- Maximum TTL.
- Cache storage: memory, file, sidecar, or distributed cache.
- Who can read the cache.
- How invalidation occurs on rotation or revocation.
- Behavior when the secret manager is unavailable.
- Which secrets are allowed for offline use.
- Whether caches are encrypted and excluded from backups.
- Whether logs or metrics accidentally record values.

Never cache indefinitely. For sensitive secrets, prefer in-memory caching with short TTLs if feasible. Upon revocation, trigger invalidation or appropriate workload restarts.

Secret store backups require encryption, access controls, and retention. Restore processes must ensure previously revoked secrets do not automatically become valid credentials again at target systems.

## 21. Secret scanning and prevention

Secret scanning detects credentials committed or surfaced in repositories, files, artifacts, and pipelines. It is a detection layer, not a substitute for secure storage and revocation.

Scan:

- Pull requests and new commits.
- Repository history and branches.
- CI/CD logs and artifacts.
- Container images and packages.
- IaC, Helm values, and deployment manifests.
- Workspaces or config files per policy.
- Public repositories or organization-controlled sharing spaces.

Finding triage workflow:

1. Determine whether it is a real secret, test value, or false positive.
2. Never display full values inside findings.
3. Identify owner, provider, and target system.
4. If it is a real credential, revoke or rotate immediately based on risk.
5. Locate where the secret was copied.
6. Handle repository history and artifacts per procedure.
7. Add prevention rules or developer guidance.
8. Verify the old credential is no longer accepted.

Never close a finding solely because the string was deleted from a file. The credential must be invalidated where authentication occurs.

## 22. Logging, auditing, and anomaly detection

Secret access is a sensitive action. Audit logs must record which user or workload accessed which secret, when, from where, and the outcome, while strictly never recording plaintext secrets.

Events to monitor:

- Secret reads, lists, creates, updates, deletes, and version changes.
- KMS decrypts, signing, and key policy changes.
- Access policy or cross-account trust changes.
- Secrets read from unfamiliar principals, regions, or workloads.
- Sudden spikes in read counts or number of secrets accessed.
- Secrets read by workloads absent from the inventory.
- Failed rotations or continued usage of stale versions.
- Secret manager audit logs stopping delivery.
- Unexpected creation of replicas or backups.
- Emergency access or break-glass events.

Audit fields should include:

| Field | Purpose |
|---|---|
| Timestamp | Time of event |
| Secret reference | ID or path, never values |
| Principal | User or workload identity |
| Account / project | Management scope |
| Action | Read, write, rotate, delete, decrypt |
| Source context | Region, network, or workload |
| Result | Allow, deny, failure |
| Request ID | Event correlation |
| Policy version | Applied policy or configuration |

Alerts must link to owners and playbooks. Never generate alerts containing secret values or links granting recipients plaintext access beyond their permissions.

## 23. Handling exposed secrets

When a secret surfaces in Git, logs, chat, images, artifacts, unprotected backups, or compromised devices, assume it may have been copied.

Response steps:

1. Identify secret type, owner, target service, scope, and lifetime.
2. Determine what permissions the secret holds and which consumers depend on it.
3. Prioritize revoking or disabling the credential at the target system.
4. Generate a new credential and store it in the secret manager.
5. Update consumers in a safe order.
6. Verify the old credential is rejected.
7. Inspect audit logs for anomalous usage.
8. Hunt for copies in repositories, CI logs, images, caches, backups, and support tools.
9. Handle copies per retention and evidence policies.
10. Rotate related keys or certificates if private keys leaked.
11. Revoke sessions or tokens issued from the compromised secret if needed.
12. Update inventories, incident records, and preventive controls.

If a secret could have reached the cloud control plane, inspect resource, IAM, network, logging, and other secret changes. Never just change one password and close the incident if an attacker may have established persistence.

## 24. Scoped secret management testing

Testing should verify policies, lifecycles, and delivery paths using test secrets. Never export plaintext production credentials or test using suspected leaked credentials.

### 24.1. Testing matrix

| Case | Check | Expected outcome |
|---|---|---|
| Inventory | Reconcile secret stores, consumers, and owners | No orphan secrets |
| Access control | Unauthorized principal requests test secret | Request denied |
| Least privilege | Workload attempts to read out-of-scope secret | Access denied |
| Encryption | Verify encryption at rest and key policies | Only authorized principals decrypt |
| Delivery | Workload retrieves secret via identity | No embedded static keys needed |
| Logging | Inspect logs, traces, and error outputs | No plaintext present |
| Rotation | Rotate test secret | Consumers pick up new version |
| Revocation | Disable test credential | Target rejects old credential |
| Caching | Invalidate post-rotation | Stale copies not used beyond policy |
| CI/CD | Untrusted pipeline requests secret | No production secrets issued |
| Backups | Restore test per procedure | Revoked credentials do not reactivate |
| Cross-account | Out-of-allowlist principal reads test secret | Denied |
| Scanner | Commit test marker or approved fixture | Finding masks secret value |
| Alerting | Trigger test anomalous read event | Owner receives accurate alert |

### 24.2. Methodology

- Use mock accounts, vault paths, and credentials.
- Prioritize read-only policy reviews and simulators.
- Test deny rules with test principals.
- Use secrets lacking permissions to access real data.
- Record request IDs, policy versions, and outcomes.
- Verify target systems reject stale credentials in test environments.
- Confirm logs mask values.
- Never place production secrets into test reports.

### 24.3. Safety boundaries

- Never read or export plaintext production secrets just to prove permissions.
- Never revoke real credentials during routine testing.
- Never create public resources or open production permissions.
- Never paste secrets into chat, tickets, or shell history.
- Never delete production backups or versions.
- Stop when discovering out-of-scope credentials or data.

## 25. Common mistakes

**Storing secrets in source code.** Credentials can linger in history, forks, and clones. Use a secret manager and rotate immediately upon exposure.

**Treating base64 as encryption.** Base64 is merely encoding. Use actual encryption at rest and access controls.

**Sharing one secret across multiple workloads.** One compromised workload affects multiple services. Separate secrets by consumer and environment.

**Giving all developers read access to all secrets.** Read access equals ability to use the credential. Use duty-scoped access and JIT for sensitive operations.

**Encrypting storage while ignoring runtime.** Authorized apps still receive plaintext. Restrict principals, processes, and observation paths.

**Putting secrets in images or build artifacts.** Images can be copied and kept long-term. Fetch secrets at runtime via identities.

**Trusting log masking to catch all leaks.** Masking can miss formats or alternate log paths. Avoid printing secrets in the first place.

**Rotating KMS keys without changing target credentials.** Those are two separate lifecycles. Identify accurately which secret or key needs rotation.

**Creating new versions without revoking old ones.** Old credentials can keep working. Verify at the target service.

**Caching secrets indefinitely.** Workloads keep using stale credentials post-rotation. Enforce TTLs and invalidation.

**Ignoring backup copies.** Restores can reintroduce old secrets. Verify revocations and target states post-restore.

**Using static keys for CI/CD.** Compromised runners can leak long-lived credentials. Prefer federation and short-lived tokens.

**Relying solely on secret scanners.** Scanners detect secrets after they appear. Pair prevention, vaults, rotation, and auditing.

## 26. Cloud secret review checklist

- [ ] Inventoried secret managers, KMS, CI/CD, repositories, images, and consumers.
- [ ] Every secret has an owner, purpose, classification, and target system.
- [ ] Secrets are separated by workload, tenant, and environment.
- [ ] Plaintext is absent from source code, IaC state, images, and artifacts.
- [ ] Secret stores encrypt at rest and protect transport.
- [ ] KMS/HSM key policies are separated from secret usage permissions.
- [ ] Principals read only the specific secrets required.
- [ ] Read, write, rotate, delete, and administer permissions are separated.
- [ ] Workloads use identities instead of static cloud credentials whenever possible.
- [ ] Secret delivery and caches enforce TTLs, permissions, and cleanup.
- [ ] CI/CD trusts are constrained by repository, workflow, and environment.
- [ ] Database credentials are separated by service and privilege.
- [ ] Private keys are protected and signed via KMS/HSM where appropriate.
- [ ] Kubernetes Secrets enforce encryption at rest and narrow RBAC.
- [ ] Cross-account and cross-region sharing have owners and scopes.
- [ ] Rotations have consumer inventories, overlap windows, and a final revocation step.
- [ ] Dynamic secrets enforce TTLs, renewals, and cleanup.
- [ ] Backups/replicas cannot reactivate revoked credentials.
- [ ] Audit logs record secret access without containing plaintext.
- [ ] Secret scanning covers repositories, history, artifacts, and images.
- [ ] Alerts exist for abnormal reads, policy changes, and rotation failures.
- [ ] Playbooks exist for secret leaks and verify old credentials are rejected.

## 27. Expected deliverables

A cloud secret review should produce:

1. **Secret inventory:** type, owner, consumer, store, target system, scope, and status.
2. **Secret data-flow map:** issuance source, storage location, delivery method, runtime use, and copy points.
3. **Classification policy:** sensitivity levels, TTLs, rotation, and protection requirements per secret type.
4. **Vault architecture:** secret store, KMS/HSM, encryption model, availability, and recovery.
5. **Access matrix:** principals, secret references, actions, resource scopes, and conditions.
6. **Delivery standard:** workload identities, SDKs, file mounts, caches, and cleanup.
7. **CI/CD secret policy:** federation, protected environments, runner isolation, and artifact handling.
8. **Rotation register:** versions, schedules, consumers, overlaps, revocations, and verification.
9. **Dynamic credential design:** leases, TTLs, renewals, revocations, and target integrations.
10. **Key/certificate lifecycle:** issuers, key owners, expirations, renewals, and compromise procedures.
11. **Audit and detection plan:** event coverage, anomaly rules, owners, and responses.
12. **Backup and replication policy:** copies, retention, access, and restore tests.
13. **Test evidence:** test principals, mock secrets, policy versions, request IDs, and outcomes.
14. **Incident playbook:** revoke, rotate, consumer updates, log reviews, and cleanup.
15. **Exception register:** legacy static secrets, consumers lacking rotation support, and remediation deadlines.

Deliverables must connect secrets to principals, workloads, target systems, keys, backups, and owners. When adding new applications or providers, teams can pinpoint which secrets are created, where they live, who can read them, how they rotate, and how they are revoked when integrations end.

Cloud secrets are credentials capable of unlocking resources and data. When secrets have owners, live in appropriate vaults, are readable only by necessary workloads, never leak through builds or logs, and are verifiably rotated and revoked, organizations reduce credential compromise risk and constrain blast radius in the cloud.
