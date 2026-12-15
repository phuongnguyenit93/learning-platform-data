# What Is Key Inventory? – Cryptographic Key Inventory for Secure Full-Lifecycle Management

**Key inventory** is the activity of **identifying, recording, reconciling, and maintaining information about cryptographic keys** that an organization creates, owns, holds, or uses. A good inventory can answer: *What keys exist? What data or identities do they protect? Who is accountable? Where are they located? What state are they in? Which keys depend on which keys? What will be impacted when rotating, revoking, or destroying a key?*

In the **Key inventory** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key inventory serves as the governance foundation for the lifecycle **create → provision → store → use → rotate → revoke → destroy**. It connects AES/DEK keys, KEKs, asymmetric key pairs, digital signatures, KMS/HSM, envelope encryption, access control, and auditing into an observable picture that supports monitoring and incident response.

> **Security principle:** A key inventory primarily contains **authorized metadata and references**, **not a repository that copies plaintext private keys, DEKs, KEKs, or secret seeds**. Gathering all secrets into a single table for "convenient inventory" creates an extremely dangerous point of leakage.

## 1. Why Is a Key Inventory Necessary?

Suppose the Billing Service encrypts invoices using **AES-GCM DEKs**, where each DEK is **wrapped** under a **KEK** managed by a KMS. Another system signs events with **Ed25519**, and the API gateway uses TLS keys for service authentication. Without a key inventory, operations teams may face the following issues:

- Knowing the KMS has several hundred key IDs but **not knowing which key belongs to which service or tenant**.
- An old signing key is still trusted by consumers after the owner has rotated to a new key.
- An encryption key has exceeded its retention period, yet no one knows **which ciphertexts or backups** still need it.
- A KEK is suspected of compromise, yet there is no fast way to find **the DEKs wrapped by that KEK**.
- Keys exist in a secret store, virtual machines, CI pipelines, or HSMs **outside the official list**.
- The organization wants to roll out a new algorithm policy but does not know **which systems still use old algorithms**.

Key inventory turns these questions into queryable, reconcilable governance data for planning. It helps reduce **orphan keys (keys without an accountable owner)**, **shadow keys (keys existing outside approved governance)**, **stale keys (keys or records no longer kept up to date)**, and **unknown dependencies**.

**Having an inventory does not mean keys are under control.** A complete list where Sign/Decrypt/Unwrap permissions remain overly broad, or where private keys are still printed to logs, does not make the system secure. Inventory is the basis for **enforcing policy**, not a replacement for policy.

## 2. Distinguishing Key Inventory from Similar Systems

| Concept | Focus | How It Differs from Key Inventory |
| --- | --- | --- |
| **Key inventory** | Up-to-date picture of keys, owners, usage, custody location, state, and dependencies. | Can aggregate across multiple tools, including externally managed keys. |
| **Key registry** | Registers identifiers, origin, and metadata for a key; may act as an activation control point. | A registry is usually one **data source** for inventory; inventory also needs to discover keys outside the registry. |
| **KMS (Key Management Service)** | Creates, stores, uses, rotates, or disables keys via APIs and policies. | A single KMS does not necessarily know all keys in other KMSes, HSMs, servers, CI, or external providers. |
| **HSM (Hardware Security Module)** | Protects and uses key material within a hardware boundary. | Inventory may record **HSM references**, without exporting private/secret keys for inventorying. |
| **Secret manager** | Stores and provisions secrets (API tokens, passwords, keys...). | Not every secret is a cryptographic key, and not every key resides in a secret manager. |
| **CMDB / asset inventory** | Hosts, applications, owning teams, IT asset relationships. | Can link owners/workloads to keys, but lacks sufficient cryptographic metadata. |
| **Certificate inventory** | Certificates, expiration dates, issuers, public keys, and using systems. | A certificate is not a private key; many keys do not have certificates. |
| **Cryptographic inventory / CBOM** | Broader cryptographic assets and dependencies: algorithms, libraries, certificates, keys, protocols. | Key inventory focuses on **key objects and key lifecycles**; it can feed broader cryptographic reporting. |

For example, a KMS can return `keyId` and `keyState`, yet **it does not know which backups contain ciphertexts copied from the database**. Applications, data stores, and the CMDB must supply additional dependency information. Do not attempt to "fix" this gap by copying plaintext DEKs into the inventory system.

### 2.1. An Inventory Is Not a "List of Key Strings"

A list such as:

~~~text
key-001
key-002
key-003
~~~

is merely a set of IDs. It does not answer **what the key protects, who owns it, whether it is still in use, whether it can be revoked, and what happens if it is destroyed**. An inventory is useful when it **accurately identifies key material versions** and links them to operational context.

## 3. Scope of Objects to Inventory

Not every cryptographic bit must exist as a long-lived record. Scope should be based on **criticality, lifetime, and governability**.

| Object Type | Examples | Information Requiring Special Attention |
| --- | --- | --- |
| **Symmetric DEK** | AES-256-GCM key encrypting tables, files, records. | Dataset/tenant, key version, algorithm/mode, dependent ciphertext count, and wrapping KEK. |
| **KEK / wrapping key** | KMS key wrapping multiple DEKs. | Custody location, wrap/unwrap permissions, DEK dependency map, and impact when disabled. |
| **Digital signing key** | Ed25519/RSA-PSS signing events, tokens, artifacts. | Owner, SIGN key usage, corresponding public key/certificate, trusted consumers, rotate/revoke schedule. |
| **Asymmetric decryption key** | RSA-OAEP private key protecting session keys/DEKs. | Dependent ciphertexts, private key location, historical data recovery capability. |
| **MAC key** | HMAC-SHA-256 authenticating webhooks. | Parties sharing the secret, API scope, rotation method, and old-tag acceptance window. |
| **TLS/mTLS key** | Server or workload certificate private key. | Certificate, identity, trust domain, expiration date, usage location, and automated renewal path. |
| **Release signing key** | Signing JARs, OCI images, or manifests. | Repository, release workflow, trusted identities, Sign permission boundaries, and audit evidence. |
| **Root/master/backup key** | Recovery key or top-level key in an HSM. | Protection boundary, multi-party authorization, system-wide impact if lost or destroyed. |
| **Pepper or KDF key** | Auxiliary secret for password hashing or purpose-scoped key derivation. | Storage location, version, owner, and rotation/migration plan. |
| **Ephemeral session key** | ECDHE ephemeral secret, TLS traffic key. | Typically track **issuance mechanism, sessions, and policy** rather than storing every secret in a long-term registry. |

**Example distinction:** A TLS certificate contains the **public key**; its private key may reside in an HSM or on another system. Inventorying the certificate alone does not prove the private key is properly protected.

With per-record DEKs, there may be millions of keys. It is not necessary to create a manual row for every single DEK in one central table; instead, use a **hierarchical inventory**, group-level statistics, and **queryable metadata/manifests** to locate the exact key needed during recovery, rotation, or data erasure.

## 4. Metadata Needed in a Key Inventory Record

A schema can be organized into the following groups:

| Group | Example Attributes | Why It Is Needed |
| --- | --- | --- |
| **Identity** | `keyId`, `keyVersion`, `providerId`, `alias`, `fingerprint` | Select the exact key and distinguish old/new versions. |
| **Algorithm** | AES-256-GCM, HMAC-SHA-256, Ed25519, RSA-PSS; key size/curve | Determine key usage and algorithm migration plans. |
| **Purpose** | ENCRYPT, DECRYPT, SIGN, VERIFY, WRAP, UNWRAP, DERIVE | Prevent reusing a key for the wrong purpose. |
| **Ownership** | owner team, workload, tenant, environment, data classification | Identify approvers, data scope, and incident response path. |
| **Origin** | generated in KMS/HSM, imported BYOK, external provider | Assess trust boundaries and protection responsibilities. |
| **Storage location** | KMS resource URI, HSM slot/object reference, secret reference | Know how to locate the key **without putting the secret into the inventory**. |
| **State** | ACTIVE, DISABLED, RETIRED, COMPROMISED, PENDING_DELETION | Distinguish new-use eligibility from historical decryption/verification needs. |
| **Timeline** | created, activated, lastUsed, nextReview, expires, rotationPolicy | Identify aged keys, upcoming expirations, or keys needing review. |
| **Dependencies** | wrappedBy, wrappingVersion, service consumers, dataset IDs | Assess blast radius when replacing, revoking, or destroying. |
| **Access policy** | allowed principals, key usage policy reference, separation of duties | Audit least privilege and sensitive permissions. |
| **Evidence** | KMS audit reference, certificate/attestation reference, approval ID | Trace history without copying sensitive data. |
| **Data quality** | source, observedAt, reconciliationStatus, confidence | Know where the record came from and whether it is fresh or stale. |

**Not every field should be visible to all employees.** Key names, backup paths, tenants, and inter-service relationships can reveal security architecture. The inventory requires **RBAC/ABAC, tenant partitioning, and response filtering** like any sensitive governance system.

### 4.1. Key Identifier, Alias, and Fingerprint Are Different

- **Key ID:** identifier managed by the KMS/registry; uniqueness scope depends on the provider and system.
- **Key version:** the version of the **actual key material used**. An alias `billing-current` can be repointed from v1 to v2, so ciphertexts need enough metadata to look up the old version.
- **Alias:** a convenient name for applications to point to the current key; **not immutable by default**.
- **Fingerprint:** a hash value of the public key under a defined encoding, such as SHA-256 over X.509 SPKI DER. It **does not by itself prove who owns the public key**.
- **Certificate serial/issuer:** identifies the certificate, **not synonymous with identifying the private key** or KMS key object.

A single key ID can represent a KMS object managing **multiple versions**. The inventory policy must explicitly state whether the managed unit is the **key object** or the **key material version**; for data decryption, it must be possible to trace back to the corresponding version.

### 4.2. Example Inventory Record

~~~yaml
inventoryId: "crypto-inventory/billing-kek/v4"
keyRef:
  provider: "organization-kms"
  resourceId: "kms://prod/billing/kek"
  materialVersion: 4
metadata:
  algorithm: "AES-256"
  purpose: ["WRAP", "UNWRAP"]
  owner: "billing-security"
  environment: "production"
  tenantScope: "billing"
  origin: "KMS_GENERATED"
  custody: "KMS_HSM_MANAGED"
  exportable: false
lifecycle:
  state: "ACTIVE"
  createdAt: "2026-09-15T00:00:00Z"
  nextReviewAt: "2027-01-15T00:00:00Z"
dependencies:
  wrappedDekCount: 1240
  dependencyIndexRef: "metadata://billing/wrapped-deks"
security:
  accessPolicyRef: "policy://billing-kek-v4"
  auditStreamRef: "audit://kms/billing"
observed:
  source: "KMS_METADATA_API"
  observedAt: "2026-11-28T00:00:00Z"
  reconciliation: "MATCHED"
~~~

This is an **illustrative schema**, not a standard format or information about a real key. The inventory **does not store the plaintext KEK**, nor does it need to store passwords, seeds, plaintext, or all wrapped DEKs if a dedicated store already manages that data.

**Consistency with actual data:** The `wrappedDekCount` field may be an estimate or a count from the most recent sync. Before deciding to destroy a KEK, do not rely solely on that number—perform **dependency reconciliation against data stores and backups**.

## 5. Key Discovery Sources and Their Reliability

An inventory typically aggregates information from multiple sources:

1. **KMS/HSM:** lists key objects, versions, states, aliases, access policies, rotation schedules, and selected audit events via metadata read APIs.
2. **Secret manager:** references secrets classified as keys, versions, and owners, without reading secret values when unnecessary.
3. **PKI/CA/certificate manager:** public certificates, serials, issuers, key usage, identities, and expiration/revocation status.
4. **Applications, databases, and storage:** key ID/version, encryption context, which data is encrypted under which DEK/KEK; which snapshots/backups still contain ciphertexts.
5. **CI/CD and artifact registry:** signing key refs, build/release identities, trust policies used by consumers.
6. **CMDB/IAM and identity services:** owning teams, workloads, environments, principals granted permission to use keys.
7. **Cloud accounts, deployment regions, and external organizations:** keys across multiple accounts/regions/subscriptions/providers require dedicated observation scopes and reconciliation plans.
8. **Configuration checks and "shadow key" detection:** finds indicators of keys outside approved stores using authorized methods, limited collection, and safe handling procedures.

**Discovery must avoid causing an incident itself.** If a scanner finds a private key inside a repository or image, report the **location/reference, fingerprint, or redacted alert** to authorized teams—do not copy the full private key into the key inventory, metrics systems, or public tickets.

### 5.1. An Inventory Cannot Rely Solely on a ListKeys API

An API may list key metadata, yet it:

- Cannot see keys outside the accessible account or region.
- Does not know whether a private key was previously exported or copied.
- Cannot see **every copy of ciphertexts** requiring a specific DEK.
- Does not know which consumers still accept a public key after rotation.
- Cannot distinguish an active key from an **unused metadata record** without reliable telemetry.

**Absence from one source does not prove a key does not exist.** The inventory must record **observation scope, data timestamp, read permissions, and completeness level**. Never claim "100% coverage" without evidence of the inventoried scope.

### 5.2. Data Provenance and Quality

A key may be discovered in a KMS while its owner comes from a user-entered tag; the KMS state has a different reliability level than an unverified owner field. Therefore, store **per-attribute source of truth**:

| Attribute | Typical Authoritative Source | Verification Method |
| --- | --- | --- |
| Key state and material version | KMS/HSM metadata | Reconcile API output and observation timestamp. |
| Owner/workload | Identity management system, CMDB, or approved registry | Match active teams and accountability assignments. |
| Data dependencies | Application/storage encryption metadata, backup catalog | Count and trace dependent ciphertexts by key version. |
| Signer trust | Verifier PKI/JWKS/trust policy | Check which public key source consumers are using. |
| Last used | Audit logs from key usage points | Check log scope, retention, and lag; **do not infer unused from missing logs**. |
| Planned rotation | Key management policy | Reconcile rollout status and approved exceptions. |

When two sources conflict, do not automatically pick the newest value and erase the trace. Record the **drift/conflict**, sources, precedence rules, and accountable owner to resolve it.

## 6. Dependency Relationships: The Most Important Part of Inventory

A key does not exist in isolation. **Dependency mapping** helps assess impact before rotating, revoking, migrating providers, or destroying a key.

~~~mermaid
flowchart TD
    ROOT["HSM-managed root / master key"] --> KEK["KEK: billing v4"]
    KEK --> W1["Wrapped DEK A"]
    KEK --> W2["Wrapped DEK B"]
    W1 --> DATA1["Invoice records: tenant A"]
    W1 --> BACKUP1["Retained snapshot / backup"]
    W2 --> DATA2["Invoice records: tenant B"]
    SIGN["Signing key S2"] --> EVENT["Signed events"]
    SIGN --> TRUST["Ledger Service trust store"]
    TLS["TLS identity key"] --> CERT["Certificate and service identity"]
    CERT --> CLIENTS["Connected clients"]
~~~

**Not every arrow represents a direct cryptographic relationship.** Arrows can represent **key wraps key**, **ciphertext encrypted by key**, **signature created by key**, **consumer trusts public key**, or **workload uses key**. The data store should persist **edge types** to prevent misinterpretation.

Example:

~~~text
KEK-v4 --WRAPS--> DEK-invoice-A-v2
DEK-invoice-A-v2 --ENCRYPTS--> invoice-partition-2026-11
invoice-partition-2026-11 --COPIED_TO--> backup-2026-11-28
signing-S2 --SIGNS--> payment-event-batch-1024
ledger-service --TRUSTS_PUBLIC_KEY_OF--> signing-S2
~~~

These relationships create a computable **blast radius**. If a KEK is disabled, which DEKs cannot be unwrapped? If a signing key is compromised, how many consumers still trust that key? If a DEK is compromised, which data partitions must be evaluated for re-encryption?

### 6.1. Rotating a KEK Differs from Rotating a DEK

- **Rotate KEK / rewrap DEK:** change the wrapping key, then rewrap DEKs under the new KEK via a supported mechanism. **Data usually does not need to be re-encrypted** if the DEK stays the same.
- **Rotate DEK:** create a new DEK and migrate data to that key, typically requiring **data re-encryption** or a corresponding migration plan.
- **Rotate signing key:** generate a new key pair, publish the new public key **before** issuing new signatures; older signed data may still need the old public key/certificate for verification per policy.
- **Rotate TLS key/certificate:** update certificates, trust stores, and endpoints while handling active sessions according to the protocol.

**If a DEK is compromised, merely rewrapping the same DEK under a new KEK does not protect existing ciphertexts.** Conversely, destroying an old KEK while un-rewrapped DEKs remain, or while backups contain DEKs wrapped only under the old KEK, can cause permanent data loss.

### 6.2. Inventory Must Cover Backups and Disaster Recovery

Migrating a live database to a new DEK does not guarantee all **backups, replicas, archives, and immutable snapshots** have migrated. Before destroying a key, evaluate:

1. Which backups are still encrypted under the old DEK/KEK?
2. Is there a valid recovery path if the old key version is disabled?
3. How long does the retention policy require keeping data or signature evidence?
4. Can restore be tested in an appropriate environment without exposing secrets?
5. If **crypto-shredding** is planned, have all copies of the key and alternative decryption paths been eliminated across the intended scope?

An inventory that only lists **currently active keys** is insufficient for deciding to **destroy** an old key.

## 7. Process for Building and Maintaining a Key Inventory

~~~mermaid
flowchart TD
    SCOPE["Define scope: account, region, app, tenant"] --> COLLECT["Collect metadata from KMS/HSM, PKI, apps"]
    COLLECT --> NORMALIZE["Normalize key ID, version, type, owner, purpose"]
    NORMALIZE --> LINK["Link workloads, ciphertexts, certificates, backups"]
    LINK --> RECON["Reconcile authoritative sources and inventory snapshot"]
    RECON --> DECIDE{"Issues detected?"}
    DECIDE -->|Yes| TICKET["Assign severity, owner, handle exceptions"]
    DECIDE -->|No| APPROVE["Commit current snapshot/state"]
    TICKET --> APPROVE
    APPROVE --> AUDIT["Record audit trail and update on schedule/events"]
    AUDIT --> COLLECT
~~~

A practical implementation process:

1. **Define scope and owners** for cloud accounts, KMS/HSM, applications, tenants, certificates, CI/CD, and key stores.
2. **Collect only necessary metadata**, preferring read-only APIs; never call ExportKey/GetSecretValue to build an inventory.
3. **Normalize identifiers** by provider + account/region/namespace + key ID + material version where applicable; avoid collisions across systems.
4. **Link dependency data** from applications/storage, PKI, trust policies, backup catalogs, and CMDB.
5. **Run data quality checks**: missing owner, conflicting states, invalid key usage, expiration dates, unknown origin, duplicate records.
6. **Reconcile regularly** between inventory and live sources; record new keys, disabled/deleted keys, permission changes, alias updates, or new consumers.
7. **Triage alerts** and assign tasks to owners; high-risk changes require approval, evidence, and remediation SLAs.
8. **Maintain history and audit logs** for data sources, metadata changes, remediation decisions, and re-verification timestamps.

**Do not delete an inventory record immediately when a KMS source stops returning the key.** It could be due to permission errors, API failures, scan scope gaps, or a key deleted while dependent ciphertexts/consumers still exist. Transition it to an investigation state and retain appropriate history.

### 7.1. New Keys, Unmanaged Keys, and Inventory Drift

**Drift** is the discrepancy between the governed state and the observed live state:

- A key exists in KMS but is **missing from inventory**.
- Inventory records **ACTIVE**, but KMS shows **DISABLED**.
- A key lists an owner, yet the owning team has disbanded.
- Policy allows Application A, while live IAM also grants `Decrypt` to Application B.
- A key is retired, yet logs show new **Encrypt/Sign** calls.
- A certificate/key was rotated, yet consumers still trust the old public key beyond the allowed window.
- Inventory is unaware that an old DEK is still used in backups.

**Reconciliation should prioritize authoritative sources**, rather than blindly trusting workload-supplied tags. When a source read fails, record **UNKNOWN/STALE** instead of concluding all keys disappeared.

### 7.2. Who Is Responsible?

| Role | Primary Responsibilities |
| --- | --- |
| **Crypto/security governance** | Define schema, policies, algorithm standards, exceptions, and risk priorities. |
| **KMS/HSM administrator** | Manage key resources and provider operations, supply metadata APIs/audits. |
| **Service/data owner** | Confirm purpose, tenant, dependent data, rotate/retire plans, and recovery. |
| **Platform/DevOps/SRE** | Automate discovery, reconciliation, alerting, backup/DR, and CI/CD controls. |
| **PKI/identity team** | Manage certificates, trust anchors, service identities, renewal/revocation flows. |
| **Audit/compliance** | Verify change evidence, owners, timelines, access controls, and destruction policies. |

There should be an **actually accountable owner**, with a contact escalation path if that person leaves or the workload is decommissioned. `"Owner: platform"` without a specific accountable person/team can still be an **orphan key** in practice.

## 8. Java 17 Example: Reconciling Key Metadata and Detecting Drift

The following snippet illustrates **reconciliation** between a key inventory snapshot and fresh metadata fetched from an authoritative source. It checks for **unregistered key versions**, **unobserved records**, **keys nearing expiration**, and **inactive keys that still have dependent data**.

**Limitations:** This is a purely in-memory demo that does not access a real KMS and **contains no key material**. All IDs, dates, and dependencies are simulated data. In production, integrate KMS/HSM APIs, data stores, and audit channels under least-privilege read permissions; never use a single scan result to auto-delete keys.

~~~java
import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class KeyInventoryDemo {
    enum State { ACTIVE, RETIRED, DISABLED }

    record KeyRef(String id, int version) {}

    record KeyMeta(
            KeyRef ref,
            String owner,
            String usage,
            State state,
            LocalDate expiresAt,
            KeyRef wrappingKey) {}

    record DataDependency(String objectId, KeyRef keyRef) {}

    static void reconcile(
            List<KeyMeta> authoritative,
            Map<KeyRef, KeyMeta> inventorySnapshot,
            List<DataDependency> dependencies,
            LocalDate today) {

        Map<KeyRef, KeyMeta> observed = new HashMap<>();
        for (KeyMeta key : authoritative) {
            observed.put(key.ref(), key);
        }

        Map<KeyRef, Integer> dependencyCounts = new HashMap<>();
        for (DataDependency item : dependencies) {
            dependencyCounts.merge(item.keyRef(), 1, Integer::sum);
        }

        for (KeyMeta key : authoritative) {
            KeyRef ref = key.ref();

            if (!inventorySnapshot.containsKey(ref)) {
                System.out.println("DISCOVERED_NOT_IN_INVENTORY: " + ref);
            }
            if (key.owner() == null || key.owner().isBlank()) {
                System.out.println("MISSING_OWNER: " + ref);
            }
            if (key.expiresAt() != null
                    && !key.expiresAt().isAfter(today.plusDays(30))) {
                System.out.println("REVIEW_EXPIRY: " + ref);
            }

            int dependents = dependencyCounts.getOrDefault(ref, 0);
            if (key.state() != State.ACTIVE && dependents > 0) {
                System.out.println("REVIEW_INACTIVE_WITH_DEPENDENCIES: "
                        + ref + ", references=" + dependents);
            }

            if (key.wrappingKey() != null
                    && !observed.containsKey(key.wrappingKey())) {
                System.out.println("WRAPPING_KEY_NOT_OBSERVED: " + ref);
            }
        }

        for (KeyRef ref : inventorySnapshot.keySet()) {
            if (!observed.containsKey(ref)) {
                System.out.println("INVENTORY_RECORD_NOT_OBSERVED: " + ref);
            }
        }
    }

    public static void main(String[] args) {
        LocalDate today = LocalDate.now();

        KeyRef signing = new KeyRef("kms/prod/payment-sign", 2);
        KeyRef kek = new KeyRef("kms/prod/billing-kek", 4);
        KeyRef legacyDek = new KeyRef("kms/prod/legacy-dek", 1);
        KeyRef oldRef = new KeyRef("kms/old/stale-reference", 1);

        KeyMeta signingMeta = new KeyMeta(
                signing, "payment-service", "SIGN",
                State.ACTIVE, today.plusDays(90), null);
        KeyMeta kekMeta = new KeyMeta(
                kek, "billing-service", "WRAP",
                State.ACTIVE, today.plusDays(12), null);
        KeyMeta legacyMeta = new KeyMeta(
                legacyDek, "billing-service", "ENCRYPT",
                State.DISABLED, today.minusDays(5), kek);

        // Old snapshot lacks KEK v4; still holds an unobserved record.
        Map<KeyRef, KeyMeta> inventorySnapshot = Map.of(
                signing, signingMeta,
                legacyDek, legacyMeta,
                oldRef, new KeyMeta(oldRef, "legacy-team", "SIGN",
                        State.RETIRED, today.minusDays(50), null));

        // Simulated metadata fetched from KMS/HSM.
        List<KeyMeta> authoritative = List.of(
                signingMeta, kekMeta, legacyMeta);

        // A legacy dataset is still recorded as encrypted by DEK v1.
        List<DataDependency> dependencies = List.of(
                new DataDependency("archive/invoice-2025", legacyDek));

        reconcile(authoritative, inventorySnapshot, dependencies, today);
    }
}
~~~

The example detects at least **KEK v4 missing from the inventory snapshot**, **KEK v4 approaching expiration**, **the legacy DEK being DISABLED while still having a dependent archive**, and **the stale record no longer appearing in the new source**.

### 8.1. What the Example Does Not Do

- **Does not access a real KMS/API**; does not verify live IAM, algorithms, backups, or whether ciphertexts have been migrated.
- **Does not automatically destroy or unlock keys**: drift must be investigated, approved, and remediated per policy.
- **Does not compute the full dependency graph** of KEK → DEK → ciphertext → backup; it only counts direct references.
- **Lacks authentication, rate limiting, pagination, retries, backoff, durable auditing**, or multi-region/tenant handling.
- When a source API fails or read permissions are restricted, missing keys must not be treated as deleted.
- **Metadata sensitivity** also needs protection: key names and data paths should be redacted/filtered when sent to logs/dashboards.

For production, use a **typed metadata client**, explicit version identifiers, event-driven incremental collection where possible, and **periodic full reconciliation** to recover from missed events.

## 9. Key Lifecycle from an Inventory Perspective

| Stage | What Should the Inventory Do? | Risk If Omitted |
| --- | --- | --- |
| **Create** | Record CSPRNG/KMS/HSM origin, algorithm, owner, and key usage. | Weak keys or shadow keys go undetected. |
| **Provision / Register** | Attach key ID/version, scope, policy, custody location, and approval evidence. | Unknown who can use the key or misuse of purpose. |
| **Store** | Track custody reference, exportability, backups, and authoritative copies. | Key material exposure; unknown copy locations. |
| **Use** | Record workload consumers, encrypt/sign/unwrap usage, and permission state. | Retired keys remain in use; overly broad API permissions. |
| **Rotate** | Link old/new versions, alias migration, rewrap/re-encrypt, and consumer readiness. | Ciphertexts become undecryptable or new releases/signatures get rejected. |
| **Revoke / Disable** | Flag trust scope, affected consumers, incident, and permission update evidence. | Compromised keys continue to be used/trusted. |
| **Destroy** | Inventory all dependencies, backups, retention; record destruction state and evidence. | Permanent data loss or secrets persisting against policy. |

**Lifecycle states are not a single shared enum across providers.** `RETIRED` may mean stop new encryption while still allowing historical decryption; certificate `REVOKED` affects whether a verifier still trusts a public key; `DISABLED` in a KMS may immediately block decrypt/unwrap APIs. The inventory must store **system-specific state semantics** rather than merging them carelessly.

### 9.1. When Preparing to Revoke or Destroy

A safe process should start with these questions:

1. Which key and **which version** are being revoked?
2. Is the key used for **ENCRYPT/DECRYPT, SIGN/VERIFY, WRAP/UNWRAP**, or another purpose?
3. Which ciphertexts, wrapped DEKs, certificates, tokens, releases, or backups still depend on it?
4. Is there a migration, rewrap, re-encrypt path, or new key version?
5. Have consumers updated trust/authorization as required?
6. Is there a requirement for **historical signature verification** or **historical data recovery**?
7. Are approvals, restore tests, and destruction operation evidence in place?

With **crypto-shredding**, inventory is especially critical: destroying data by destroying a key requires verifying **all DEK/KEK copies and all remaining decryption paths**. Merely flipping the status in an inventory table to `DESTROYED` while key material still exists is not cryptographic erasure.

## 10. Risk Prioritization and Tracking Metrics

Inventories often generate many alerts; prioritize them by **key sensitivity, dependency blast radius, usage state, and remediability**.

### 10.1. Risk Classification Examples

| Scenario | Priority Direction | Why? |
| --- | --- | --- |
| Production KEK serving many DEKs suspected of compromise | **Urgent** | Can impact massive data volumes and multiple tenants. |
| Compromised signing key still trusted by consumers | **Urgent** | Allows forged signatures or forged releases to be accepted. |
| Newly discovered key with no owner or verified source | **High** | Unknown key usage, permissions, and blast radius. |
| DISABLED key with many dependent ciphertexts | **High** | Risk of failing recovery/decryption when needed. |
| Certificate nearing expiration with no renewal plan | **High** | Risk of service connectivity/authentication outage. |
| Key metadata not reconciled for weeks | **Scope-dependent** | May hide drift or out-of-policy activity. |
| RETIRED key with zero dependencies eligible for destruction | **Scheduled** | Needs backlog cleanup and complete destruction evidence. |

These priority levels are illustrative; real systems require **policies and response procedures** defining severity levels, SLAs, approval authorities, and safeguards against accidental automated deletion.

### 10.2. Recommended KPIs

- **Coverage within defined scope:** inventoried/reconciled key versions ÷ key versions discovered from **authoritative in-scope sources**. Do not interpret as org-wide coverage if source scope is incomplete.
- **Owner completeness:** percentage of key versions with a valid, reachable owner.
- **Policy compliance:** percentage of keys with policy-compliant algorithms, usage, permissions, and lifetimes.
- **Upcoming expiry/rotation:** count of keys/certificates approaching expiration without a plan.
- **Unmanaged/shadow key alerts:** count of objects discovered outside the registry/governance and mean time to remediate.
- **Stale observations:** count of records not re-verified within the required time window.
- **Dependency completeness:** percentage of DEKs/KEKs with required ciphertext/backup/consumer links within scope.
- **Critical drift age:** elapsed time from critical conflict detection to owner resolution.
- **Orphan keys:** count of keys with invalid owners or lost contact paths.

**Be cautious with 100% KPIs:** You cannot know the denominator "all keys in the organization" solely from the inventory you are trying to build. Only report **coverage of inspected sources**, noting region/permission/cadence limits. Also track **false positives** so noisy alerts do not erode operations teams' trust.

## 11. Security of the Key Inventory System Itself

Even if an inventory holds no private keys, it remains highly sensitive: anyone accessing it learns where keys live, who owns them, data paths, which systems have not rotated, and high-impact targets.

Apply these controls:

1. **Least-privilege read-only discovery:** metadata listing permissions are distinct from `Decrypt`, `Sign`, `Unwrap`, `ExportKey`, or `GetSecretValue`.
2. **RBAC/ABAC and tenant boundaries:** the Billing team sees only necessary details for Billing keys; admins/auditors get role-based access.
3. **Encrypt inventory data at rest and in transit:** use TLS, database/storage access controls, and appropriate encryption; never hard-code credentials to fetch metadata.
4. **Integrity and change history:** record actor, timestamp, source, before/after values, and approvals for ownership or trust mapping changes.
5. **Separation of duties:** the person approving policy or marking `DESTROYED` does not implicitly hold KMS key destruction privileges.
6. **Minimize sensitive data:** never collect secret bytes; tokens, passwords, DEKs/KEKs, private keys, seeds, and shared secrets stay in their designated stores.
7. **Protect queries and exports:** filter data per user; restrict bulk exports; avoid exposing sensitive dependency graphs on public dashboards.
8. **Anomaly alerting:** detect out-of-process edits to owners, trust keys, states, or policies; monitor bulk inventory reads.
9. **Resilience:** back up metadata and recover the inventory itself, without mistaking inventory backups for key material backups.
10. **Connector quality testing:** API pagination, IAM scope, rate limits, retries, single-region failures, snapshot consistency, and event loss.

An overly privileged **discovery connector** can become a dangerous access pivot even when the inventory UI is read-only. Separate credentials and block unnecessary methods at the IAM/provider layer.

## 12. Practical Scenario: Key Inventory for a Payment Platform

Suppose a platform has three components:

- **Payment Service:** signs events with Ed25519; Ledger Service must know the right public key/version.
- **Billing Service:** encrypts invoices with AES-GCM, DEKs wrapped under a KMS KEK.
- **API Gateway:** uses TLS/mTLS and PKI-managed certificates.

### 12.1. Creating the Initial Inventory

| Object | Owner | Dependencies | What to Monitor |
| --- | --- | --- | --- |
| Signing key `payment-sign-S2` | Payment Security | Ledger Service trust store, signed events | Key usage, public key distribution, S1/S2 trust window, Sign audit. |
| KEK `billing-kek-v4` | Billing Security | Tenant wrapped DEKs and backups | Unwrap permissions, dependent DEK count, rotate/rewrap plan. |
| DEK `invoice-A-v2` | Billing Service | Tenant A ciphertexts, archives, snapshots | Nonce/key usage, ciphertexts still needing reads, re-encryption capability. |
| TLS identity `gateway-2026` | Platform Identity | Certificates, ingress, mTLS clients | Expiration date, trust chain, key custody, and renewal. |

Operations sets up **periodic KMS/PKI reconciliation**, while the Billing app emits metadata allowing queries for ciphertexts dependent on specific DEKs/KEKs; the Ledger consumer reports which public key identifiers it trusts.

### 12.2. Hypothetical Incidents and How Inventory Helps

**Scenario A – Suspected KEK compromise:** The inventory locates all DEKs `WRAPPED_BY` that KEK, related datasets/backups, and workloads holding Unwrap permissions. The security team has the facts needed to revoke appropriate permissions, provision a new KEK, rewrap DEKs, and assess whether re-encryption is needed if DEKs were also exposed.

**Scenario B – Old signing key:** Payment Service switched from S1 to S2, yet Ledger still trusts S1 indefinitely. The inventory flags the **unremoved trust dependency**; policy can require shortening the legacy trust window, protecting historical signatures, and updating verifiers.

**Scenario C – Premature DEK destruction:** DEK `invoice-A-v1` is RETIRED, yet old snapshots still hold dependent data. The inventory warns against destroying it before data migration or appropriate retention/destruction policy approval.

**Scenario D – Shadow key in CI:** An artifact-signing secret exists outside approved KMS/trust policy. Discovery raises an alert to the owning team without copying the secret into the inventory. The release team must determine whether to revoke or rotate the key and investigate signed releases.

### 12.3. Inspection and Incident Response Plan

When urgent action is required, the inventory supports:

1. **Containment:** key ID/material version, algorithm, state, owner, and custody location.
2. **Impact assessment:** find dependent ciphertexts, wrapped DEKs, consumers, certificates, artifacts, and backups.
3. **Action selection:** block new operations, tighten API permissions, rotate/rewrap/re-encrypt, update trust, or revoke per policy.
4. **Recovery verification:** test data restore, historical decryption/verification, and application functionality.
5. **Evidence retention:** audit actor, decision, key refs, timestamp, outcome, and remaining scope.

**Note:** Disabling or destroying keys must be executed by authorized components and approval workflows. The inventory provides **decision-making data**, and should never become a tool that bulk-deletes keys from a single search action.

## 13. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Listing from a single KMS and declaring "inventory complete" | Misses other accounts, HSMs, secret stores, CI, and external keys. | Define scope, integrate multiple sources, report coverage per source. |
| Copying private keys/DEKs into the inventory table | Creates a centralized secret store prone to leakage. | Store only metadata, public fingerprints, and controlled references. |
| Failing to distinguish key alias from material version | Decrypts historical data with wrong version or fails restore. | Persist actual ciphertext key ID/version and alias history. |
| Missing owner or nonexistent owner | No one accountable for rotation, revocation, or destruction. | Attest ownership periodically and maintain escalation paths. |
| Not recording data dependencies | Destroying KEK/DEK while readable data remains. | Dependency graph covering ciphertexts, wrapped DEKs, backups, and consumers. |
| Concluding a key is unused from empty audit logs | Logs may be incomplete, expired, or connector lacks access. | Record observation quality and cross-check multiple sources. |
| Treating KMS DISABLED as deleting all key copies | Key material may persist in backups/exports/instances. | Distinguish disable, revoke, destroy and inventory valid copies. |
| Updating inventory only at key creation, not on rotation | Metadata/trust gradually drifts from reality. | Event-driven updates + periodic full reconciliation. |
| Auto-destroying keys "no longer in inventory" | Risk of permanent data loss. | Investigate discrepancies and verify dependencies before destruction. |
| Not tying SIGN/UNWRAP permissions to key usage | Lets apps misuse keys or hold overly broad access. | Compare policy against live IAM and observed usage. |
| Believing a certificate is the private key | Unknown storage location and protection level of private key. | Track certificates and private-key custody separately. |
| Exposing detailed inventory to all tenants | Leaks architecture and sensitive data scope. | RBAC/ABAC, query restrictions, and access logging. |
| Counting only total keys to measure compliance | Blind to risky keys and data dependencies. | Track KPIs for ownership, freshness, policy drift, and dependencies. |
| Rotating KEK while ignoring a compromised DEK | Old data remains decryptable. | Distinguish rewrap from DEK rotation/re-encryption. |
| Not tracking public keys trusted by consumers | Compromised signing key can still produce accepted signatures. | Link trusted signers, issuers, and verifier policies in inventory. |

## 14. Implementation Checklist and Self-Check Questions

### System Builder Checklist

1. Does inventory scope cover all cloud accounts, regions, HSMs, PKI, CI/CD, secret stores, and data systems requiring governance?
2. Does every key object/**material version** have a clear identifier, active owner, and permitted key usage?
3. Does the inventory store **metadata rather than secret bytes**, and do connectors hold least-privilege read access?
4. Are DEKs, KEKs, signing keys, identity keys, MAC keys, certificates, and ephemeral keys distinguished?
5. Are there sufficiently trustworthy sources for state, version, owner, policy, last-used, and dependencies?
6. Does data store `source`, `observedAt`, and reconciliation status to distinguish "not observed" from "does not exist"?
7. Can all DEKs/ciphertexts/backups depending on a KEK slated for retirement be located?
8. Do you know which consumers still trust a revoked signing public key?
9. Are there alerts for unreachable owners, weak algorithms, overly broad permissions, overdue keys, drift, and shadow keys?
10. Are approvals, audit logging, recovery, and revocation workflows in place for incidents?

### Self-Check Questions

1. How does a **key inventory** differ from a **key registry** and a **KMS**?
2. Why should a key inventory never store plaintext private keys, KEKs, DEKs, or secret seeds?
3. Why are a key ID and an ACTIVE state insufficient to decide rotation or destruction?
4. Why must **key material version** be persisted rather than only the `current` alias?
5. A signing key S1 is RETIRED, yet historical signatures remain; what must the inventory track?
6. A KEK wraps 10,000 DEKs; if compromise is suspected, how does the dependency graph guide response?
7. When a record disappears from the ListKeys API, can you conclude the key was safely destroyed?
8. What does inventory coverage percentage mean if the connector only has read access to one cloud account?
9. Why does the absence of events in audit logs not prove a key is no longer in use?
10. Should every `DISABLED` key be automatically deleted to reduce operational cost?
11. When a DEK is compromised, can rotating the KEK replace re-encrypting the data?
12. How does key inventory support authorization, crypto agility, and algorithm migration planning?

**Takeaway:** A **Key inventory** is a system for observing and governing **cryptographic keys and their dependency relationships**, not a centralized vault of secrets. A valuable inventory records **accurate key IDs/versions, algorithms, owners, key usage, custody locations, states, policies, observation sources, and dependent ciphertexts/consumers/backups**, continuously reconciled and protected by least privilege. Only with this foundation can an organization **rotate, revoke, destroy keys, respond to incidents, and pass audits** without accidentally exposing keys or losing data recovery capability.
