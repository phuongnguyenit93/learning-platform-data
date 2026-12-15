# Building a Key Inventory

In this hands-on exercise, you will build a **key inventory** for a Java/SaaS system using KMS and HSM to protect data, certificates, and digital signatures. The output must show which keys exist in the system, what purpose each serves, who is accountable, where they reside, which workloads use them, which data depends on them, and how they must be handled when rotating, revoking, or destroying.

A key inventory is a catalog managing key metadata and dependency relationships. It is not a repository for key material. Never put raw keys, private keys, DEKs, KEKs, passwords, tokens, or plaintext into the inventory. A good inventory enables security teams to answer questions rapidly during audits, rotation, incident response, recovery, and architectural changes.

## 1. Exercise Objectives

Upon completion, you will be able to:

- Distinguish keys, key versions, aliases, certificates, secrets, and key references.
- Determine the scope of keys to include in the inventory.
- Safely collect metadata from KMS/HSM, Java KeyStores, application configs, and operational docs.
- Design an inventory schema with owner, purpose, algorithm, provider, status, access, and dependencies.
- Record relationships among KEKs, DEKs, ciphertexts, certificates, and workloads.
- Classify active keys, ownerless keys, keys nearing cryptoperiod expiration, or keys at risk of exposure.
- Reconcile the inventory against actual sources to detect orphan keys and missing data.
- Plan reviews, rotation, backup, recovery, and destruction based on evidence.

**Required outputs:** a key inventory table, a dependency diagram, a list of findings/risks, and a remediation plan with owners and deadlines.

## 2. System Scenario and Scope

Suppose you operate a multi-tenant document management SaaS platform. Services are written in Java and use envelope encryption:

- Document Service encrypts document content with AES-GCM.
- Each document or data group has a DEK per policy.
- DEKs are wrapped with KEKs managed by KMS.
- Signing Service uses private keys in an HSM to sign documents or audit manifests.
- API Gateway uses private keys/certificates for TLS.
- Webhook Service uses HMAC keys to authenticate callbacks.
- Java services use workload identities to call KMS/HSM.
- Backups and disaster recovery hold copies of encrypted data along with key version metadata.

In this lab, the IDs, tenant names, timestamps, and states below are synthetic data. In real environments, use resource IDs and metadata collected from authorized systems.

Inventory scope includes:

1. KEKs used to wrap/unwrap DEKs.
2. DEKs by data class or generation profile.
3. Signing keys and associated public keys/certificates.
4. TLS private keys and certificates.
5. HMAC keys used to authenticate webhooks or messages.
6. Key versions, aliases, replicas, and backup references.
7. Key references used by services, batch jobs, and recovery workflows.

You do not need to list every ephemeral DEK in the main inventory table if the system generates DEKs per record at high volume. Instead, record the **DEK class/profile**, generation method, algorithm, where encrypted DEKs are stored, protecting KEK version, and tracing metadata. If a DEK is long-lived or shared across multiple data items, inventory it as a distinct key resource.

## 3. Distinguishing Objects to Inventory

| Object | Meaning | How to record in inventory |
|---|---|---|
| Logical key | Stable logical identity of a key in the system | One root identification row |
| Key version | Specific version of key material | Separate row or child table by version |
| Alias | Reference name that can point to different keys/versions | Record alias and current target; never substitute for version ID |
| Key material | Bytes of a secret key or private key | Never store in inventory |
| Key reference | ID/ARN/URI/handle used to call the provider | May be stored with appropriate read access control |
| Certificate | Certificate containing public key and identity info | Record fingerprint, subject, issuer, validity |
| Secret | Passwords, tokens, credentials, or secrets not necessarily keys | Manage in separate secret inventory or link via reference |
| DEK profile | Rules for generating DEKs and protecting encrypted DEKs | Record pattern; avoid millions of rows for short-lived DEKs |

A certificate is not a private key. Certificates can be distributed publicly, whereas the corresponding private key must be protected. Similarly, an encrypted DEK is not a raw DEK, yet remains sensitive data because it can be unwrapped while the KEK is active.

## 4. Safety Rules Before Discovery

Before collecting metadata, confirm you have read authorization for the systems to inventory and that the tenant/environment scope is approved.

- Read only required metadata and policies; do not export key material.
- Do not call decrypt, sign, or export APIs merely to inspect keys.
- Do not dump heap, process memory, or keystore files to uncontrolled locations.
- Do not write secret values, private keys, tokens, or passwords into spreadsheets, tickets, or terminal output.
- Do not commit inventory files containing sensitive details to public Git.
- Restrict who can read key IDs, tenant mappings, provider resource IDs, and access policies.
- Record source, timestamp, and collector to know whether metadata is stale or fresh.
- If access to a source is unavailable, mark `UNKNOWN`/`NOT_VERIFIED` and request owner confirmation via process.

Inventory should store **evidence references** such as links to access-controlled audit queries, resource details, or tickets; do not copy entire sensitive documents into the table.

## 5. Discovery Steps

Perform discovery across multiple sources to avoid missing keys appearing in only one component.

**Step 1 — Read architecture and data flows**

Identify which services create, use, wrap, unwrap, sign, verify, or distribute keys. Trace flows from business requests to KMS/HSM and ciphertext storage.

**Step 2 — Inspect KMS/HSM**

Use authorized metadata interfaces or APIs to list key resources, versions, aliases, usage, states, regions/partitions, policies, and rotation settings. Never request key bytes back.

**Step 3 — Inspect Java KeyStores and trust stores**

List aliases, entry types, certificate subjects/issuers, fingerprints, and validity. Do not export private keys or secret entries. For HSM-backed KeyStores, record provider, token/partition reference, and key handle per rules.

**Step 4 — Inspect application configurations**

Look for key aliases, key IDs, certificate aliases, algorithms, provider names, environment variable names, and secret references in config. Record only variable names or references; do not read or copy secret values.

**Step 5 — Inspect CI/CD and workloads**

Identify which workload identities, service accounts, pipelines, scheduled jobs, and deployments are authorized to use keys. Cross-check roles/policies with service owners.

**Step 6 — Inspect backups and recovery**

Identify which keys are backed up, which providers hold copies, which regions have replicas, who may restore, and what data becomes unrecoverable if a key is lost.

**Step 7 — Reconcile audits**

Use creation, usage, rotation, policy change, disable, and destroy events to determine whether a key is still in use. Absence of recent events does not mean a key has no dependencies; legacy data may still require the key to restore.

## 6. Minimal Schema for Key Inventory

Group fields by purpose so the table is easy to review and extensible.

| Group | Field | Meaning |
|---|---|---|
| Identity | `inventory_id` | Unique internal ID in inventory |
| Identity | `logical_key_name` | Business-meaningful logical name |
| Identity | `provider_resource_id` | Actual resource ID in KMS/HSM/KeyStore |
| Identity | `alias` | Current alias, if any |
| Identity | `key_version_id` | Immutable version ID |
| Classification | `key_type` | AES, RSA, EC, Ed25519, HMAC, DEK, KEK... |
| Classification | `algorithm_parameters` | Key size, curve, mode, or profile |
| Classification | `purpose` | Data encryption, key wrapping, signing, TLS, MAC, key agreement |
| Classification | `data_classification` | Data protected by the key |
| Location | `provider` | KMS, HSM, JCA provider, KeyStore, or platform |
| Location | `region_partition` | Region, account, project, token, or partition |
| Location | `exportability` | Non-exportable, wrapped export, or exportable per policy |
| Ownership | `business_owner` | Accountable business owner |
| Ownership | `technical_custodian` | Technical administration team or role |
| Ownership | `service_consumers` | Using services, workloads, and batch jobs |
| Access | `principals` | Principals permitted to invoke operations |
| Access | `allowed_operations` | Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap... |
| Lifecycle | `status` | Planned, Active, Disabled, PendingDeletion, Destroyed |
| Lifecycle | `created_at` | Creation timestamp |
| Lifecycle | `activated_at` | Activation timestamp |
| Lifecycle | `cryptoperiod_end` | Originator usage end milestone per policy |
| Lifecycle | `rotation_due_at` | Planned rotation milestone |
| Lifecycle | `last_used_at` | Most recent use per audit |
| Dependency | `protected_data_refs` | Dependent datasets, tables, buckets, or record classes |
| Dependency | `wrapped_by / wraps` | KEK-DEK relationships |
| Dependency | `replicas` | Replicas and regions |
| Dependency | `backup_refs` | Backup/escrow references and retention |
| Assurance | `audit_source` | Independent audit source |
| Assurance | `evidence_ref` | Link/reference to controlled evidence |
| Assurance | `metadata_source` | Source providing metadata, e.g., KMS API or KeyStore inventory |
| Assurance | `collected_at` | Metadata collection timestamp |
| Assurance | `last_reviewed_at` | Review timestamp |
| Assurance | `risk_level` | Critical, High, Medium, Low, or Unknown |
| Assurance | `findings` | Issues and remediation actions |

Not every system provides every field. If unverified yet, use explicit statuses such as `UNKNOWN`, `NOT_APPLICABLE`, or `NOT_VERIFIED`; do not leave blank cells where reviewers cannot tell missing data from non-applicable fields.

## 7. Fillable Inventory Table Template

Start with the compact table below and expand according to the schema in the previous section. Values in the table are synthetic examples for the lab.

| Inventory ID | Logical key | Version | Type / Purpose | Provider / Location | Owner / Consumer | Status | Exportability | Risk |
|---|---|---|---|---|---|---|---|---|
| KI-001 | `docs-tenant-a-kek` | v3 | AES-256 / Wrap-DEK | Cloud KMS / region-a | Security Platform / Document Service | Active | Non-exportable | High |
| KI-002 | `docs-tenant-b-kek` | v2 | AES-256 / Wrap-DEK | Cloud KMS / region-a | Security Platform / Document Service | Active | Non-exportable | High |
| KI-003 | `signing-manifest` | v5 | RSA-3072 / Sign | HSM / partition-sign | PKI Team / Signing Service | Active | Non-exportable | Critical |
| KI-004 | `gateway-tls` | v4 | EC P-256 / TLS | HSM-backed KeyStore | Platform / API Gateway | Active | Non-exportable | High |
| KI-005 | `webhook-hmac` | v2 | HMAC-SHA-256 / MAC | KMS / region-a | Integration Team / Webhook Service | Active | Non-exportable | Medium |
| KI-006 | `document-dek-profile` | profile-v1 | AES-256 / Data encryption | Generated by KMS, used in Document Service | Data Platform / Document Service | Active profile | DEK returned per policy | High |

In KI-006, the inventory records the **DEK generation profile** rather than assuming a single shared DEK. In real systems, each DEK may have its own encrypted representation and metadata linking to the KEK version.

## 8. Example of a Complete Inventory Record

The example below illustrates a record for tenant A's KEK. Resource IDs and names are synthetic data.

| Field | Sample value |
|---|---|
| `inventory_id` | `KI-001` |
| `logical_key_name` | `docs-tenant-a-kek` |
| `provider_resource_id` | `kms://region-a/keys/key-7f21` |
| `alias` | `alias/docs/tenant-a/current` |
| `key_version_id` | `key-7f21/version-3` |
| `key_type` | `Symmetric` |
| `algorithm_parameters` | `AES-256, provider-managed` |
| `purpose` | `Wrap/Unwrap DEK` |
| `data_classification` | `Confidential customer documents` |
| `provider` | `Cloud KMS` |
| `region_partition` | `region-a / tenant-a security boundary` |
| `exportability` | `Non-exportable` |
| `business_owner` | `Document Platform Owner` |
| `technical_custodian` | `Security Platform Team` |
| `service_consumers` | `Document Service, Recovery Worker` |
| `allowed_operations` | `Encrypt, Decrypt` |
| `status` | `Active` |
| `created_at` | `2026-01-10T09:00:00Z` |
| `activated_at` | `2026-01-10T10:00:00Z` |
| `rotation_due_at` | `Per cryptoperiod policy` |
| `last_used_at` | `Read from KMS audit` |
| `protected_data_refs` | `documents.tenant_a` |
| `wraps` | `DEK profile document-dek-profile-v1` |
| `replicas` | `Unverified` |
| `backup_refs` | `Provider-managed backup, retention confirmation needed` |
| `audit_source` | `KMS audit trail` |
| `evidence_ref` | `security-audit://key-7f21` |
| `metadata_source` | `KMS DescribeKey and version inventory` |
| `collected_at` | `2026-11-28T08:00:00Z` |
| `last_reviewed_at` | `2026-11-28` |
| `risk_level` | `High` |
| `findings` | `Verify replicas and backup restore` |

Do not enter values like "backup secure" or "rotation valid" without evidence. State clearly what has been verified and what still awaits the owner.

## 9. Dependency Model Among KEK, DEK, and Data

The inventory must represent dependency relationships, not just a flat list of independent keys.

~~~mermaid
flowchart TD
    KMS[KEK version v3 in KMS] --> EDEK[Encrypted DEK metadata]
    EDEK --> DOC[Encrypted document payload]
    DOC --> META[Record metadata: key version, nonce, AAD]
    HSM[Signing private key in HSM] --> SIG[Document signature]
    TLS[TLS private key] --> GATEWAY[API Gateway identity]
    HMAC[Webhook HMAC key] --> CALLBACK[Webhook authenticity]
    BACKUP[Backup and replica] --> EDEK
    BACKUP --> DOC
~~~

When KEK v3 is disabled or destroyed, encrypted DEKs wrapped with that version may fail to unwrap. Therefore, dependency mapping must connect key versions to encrypted DEKs, data, backups, replicas, and recovery workers.

Signing keys have different dependencies: public keys/certificates may need to be kept to verify old signatures. TLS keys depend on certificate lifecycles and deployment endpoints. HMAC keys depend on producers/consumers needing message verification and may require version overlap during rotation to avoid dropping valid callbacks.

## 10. Identifying Owners and Responsibilities

Every key resource needs a clear owner. Roles can be assigned as follows:

| Role | Responsibility |
|---|---|
| Business owner | Identifies data and business workflows to protect; accepts risk |
| Technical custodian | Manages configuration, provider, policies, rotation, and state |
| Service owner | Confirms consumers, dependencies, and deployment schedules |
| Security approver | Approves special permissions, emergency rotation, or destruction |
| Backup/recovery owner | Manages copies, restores, and recovery drills |
| Auditor | Reviews evidence, access history, and inventory completeness |

One team can hold multiple roles in a small system, yet high-risk operations require separation of duties per policy. Do not use a shared mailbox or generic team name as owner without an accountable individual.

If an owner cannot be identified, mark `ORPHANED`/`OWNER_UNKNOWN`, prioritize investigation, and set a resolution deadline. Do not delete orphan keys before checking dependent data.

## 11. Inventorying Access Permissions

For each key, record specific principals and operations rather than merely writing "service has access."

Example:

| Principal | Key | Operation | Reason |
|---|---|---|---|
| `document-writer` | `docs-tenant-a-kek` | `GenerateDataKey` | Generate new DEK and encrypted DEK |
| `document-reader` | `docs-tenant-a-kek` | `Decrypt` | Unwrap DEK to read documents |
| `recovery-worker` | `docs-tenant-a-kek` | `Decrypt` | Restore per approval |
| `platform-admin` | `docs-tenant-a-kek` | `Describe / Rotate` | Manage metadata and rotation |
| `break-glass-role` | `docs-tenant-a-kek` | `Decrypt` | Only during approved incidents |

Exact operation names depend on the KMS API. Some services use `GenerateDataKey`, `Encrypt`, `Decrypt`; some HSMs use `WrapKey`/`UnwrapKey` or equivalent PKCS#11 calls.

Review the following permissions:

- Principals no longer belonging to the service or team.
- `Decrypt` permissions broader than tenant scope.
- Principals holding unnecessary `Export` permissions.
- Admin roles capable of both changing policies and deleting audits.
- Long-lived credentials instead of short-lived workload identities.
- JIT grants not revoked or lacking expiration.
- Test/staging permissions still present in production.

An inventory is a point-in-time snapshot. Record the timestamp and source of access policies so readers know whether the data is current.

## 12. Risk Assessment and Prioritization

Do not assign risk levels solely by algorithm or key length. Evaluation must consider data, permissions, exportability, dependencies, and operational state.

Suggested factors:

| Factor | Risk increases when |
|---|---|
| Data criticality | Key protects sensitive data or has broad impact |
| Privilege | Many principals have `Decrypt`, `Export`, or `Destroy` permissions |
| Exportability | Raw key can leave the KMS/HSM |
| Tenant scope | One key is shared across tenants without proper isolation |
| Lifecycle | Missing cryptoperiod, rotation, or owner |
| Dependency | Unknown backups/replicas or uninventoried dependent data |
| Audit | No independent logs or unable to link actors to operations |
| Provider posture | Outdated provider, weak configuration, or unverified state |
| Exposure | Key/secret ever appeared in source, images, logs, or tickets |

Four levels can be used:

- **Critical:** suspected compromise, uncontrolled key export, critical signing key exposure, or cross-tenant permissions open to abuse.
- **High:** key protects sensitive data yet lacks owner, audit, rotation, or dependency map.
- **Medium:** partially missing metadata, unreviewed policy, or unrehearsed backup.
- **Low:** complete inventory, verified owner and controls, only minor improvements left.

Risk levels must include rationale, evidence, and actions. Do not use pseudo-precise numeric scores without an organization-approved scoring model.

## 13. Reconciling and Finding Orphan Keys

After building the table, reconcile the inventory against actual sources:

1. List of key resources in KMS/HSM.
2. Aliases and key versions.
3. Java KeyStores/trust stores.
4. IAM/key policies/grants.
5. Application configs and workload deployments.
6. Key usage audit events.
7. Backup/replica and recovery catalogs.
8. Certificate inventory and TLS endpoints.

Classify discrepancies:

| Finding | Meaning | Action |
|---|---|---|
| Resource exists with no inventory row | Possible orphan key | Identify owner and dependencies |
| Inventory lists key not found in provider | Stale metadata or deleted resource | Check audits and tombstones |
| Key has no owner | Nobody is accountable | Escalate owner discovery |
| Key has no last-used evidence | Insufficient proof of non-use | Inspect archives, backups, and batch jobs |
| Alias points to different version than inventory | Stale inventory | Update target and verify consumers |
| Principal no longer exists | Stale access policy | Revoke via change process |
| Backup lacks key reference | Risk of unrecoverable restore | Build dependency mapping and restore test |

Do not automatically destroy a key merely because no recent usage appears. The key may serve long-term archive restoration or historical signature verification.

## 14. Java: Safely Representing Inventory Metadata

A Java record can represent key inventory metadata. The example holds only references and management attributes, never key bytes.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public record KeyInventoryEntry(
        String inventoryId,
        String logicalKeyName,
        String providerResourceId,
        String keyVersionId,
        String algorithm,
        String purpose,
        String provider,
        String owner,
        String status,
        boolean exportable,
        Instant createdAt,
        Instant rotationDueAt,
        Set<String> principals,
        Set<String> dependencyRefs) {

    public KeyInventoryEntry {
        requireText(inventoryId, "inventoryId");
        requireText(logicalKeyName, "logicalKeyName");
        requireText(providerResourceId, "providerResourceId");
        requireText(keyVersionId, "keyVersionId");
        requireText(algorithm, "algorithm");
        requireText(purpose, "purpose");
        requireText(provider, "provider");
        requireText(owner, "owner");
        requireText(status, "status");

        if (createdAt == null) {
            throw new IllegalArgumentException("createdAt is required");
        }
        if (rotationDueAt != null && rotationDueAt.isBefore(createdAt)) {
            throw new IllegalArgumentException(
                "rotationDueAt cannot precede createdAt"
            );
        }

        principals = Set.copyOf(Objects.requireNonNull(principals, "principals"));
        dependencyRefs = Set.copyOf(
            Objects.requireNonNull(dependencyRefs, "dependencyRefs")
        );
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
~~~

In a real implementation, use standardized enums for status, purpose, and provider; add schema version, region, tenant scope, allowed operations, last-used timestamp, and evidence reference. Additionally validate that the key version belongs to the logical key, the owner is active, and the provider resource ID matches the backend's format.

Do not add fields like `keyBytes`, `privateKeyPem`, `secretValue`, or `password` to the record. Inventory should store key references so services can invoke KMS/HSM per permissions, not store key material.

## 15. Step-by-Step Hands-On Exercise

Execute in order and save results in an organization-approved inventory document/sheet.

**Step 1 — Define the scope**

List services, environments, tenants, and data flows to inventory. Mark KMS, HSM, KeyStore, secret manager, database, and backup boundaries.

**Step 2 — List key classes**

At minimum identify KEKs, DEK profiles, signing keys, TLS keys, and HMAC keys. For each class, state purpose, expected algorithm, and protected data.

**Step 3 — Collect resource metadata**

Gather key ID, version, alias, provider, location, status, usage, and exportability from authoritative sources. Record source and `collected_at`.

**Step 4 — Identify owners and consumers**

Attach business owner, technical custodian, service owner, workload identities, and permitted operations.

**Step 5 — Build the dependency map**

Connect key versions to encrypted DEKs, ciphertexts, certificates, backups, replicas, batch jobs, and recovery processes.

**Step 6 — Reconcile access policies**

Compare actual principals against declared owners/consumers. Flag excess permissions, cross-tenant permissions, and defunct principals.

**Step 7 — Assess lifecycle**

Record `created_at`, `activated_at`, cryptoperiod, `rotation_due_at`, `last_used_at`, state, and retire/destroy plan. If unknown, write `UNKNOWN` and assign a verifier.

**Step 8 — Assess backup/recovery**

Identify backup references, retention, restore permissions, and latest drill. Never mark recoverable without restore evidence.

**Step 9 — Classify risks**

Assign Critical/High/Medium/Low with rationale and evidence. Every finding needs an owner, action, deadline, and status.

**Step 10 — Review and approve**

Have the business owner, technical custodian, and security reviewer confirm the inventory. Record version, review date, and accepted exceptions.

## 16. Sample Findings and Remediation Plan

Example findings from a simulated inventory:

| Finding ID | Finding | Level | Action | Owner |
|---|---|---|---|---|
| KF-001 | Tenant A KEK replica unverified | High | Check KMS replica and test restore | Security Platform |
| KF-002 | Signing key lacks recent access review | High | Review principals, approvals, and HSM audits | PKI Team |
| KF-003 | TLS certificate nearing expiration | Medium | Schedule renewal and verify key reuse policy | API Platform |
| KF-004 | HMAC key has unidentified legacy consumer | Medium | Reconcile webhook clients and revoke unused consumers | Integration Team |
| KF-005 | DEK profile missing explicit key version metadata | High | Add version ID to encrypted envelopes | Data Platform |
| KF-006 | One key lacks a business owner | High | Locate owner, verify dependencies before any changes | Service Management |

Do not resolve a finding simply by editing a spreadsheet cell. If actual permissions are too broad, file a change request to fix the policy. If an alias is wrong, verify consumers before changing it. If the owner is unknown, do not disable or destroy the key arbitrarily.

## 17. Inventory Quality Controls

Before concluding the inventory is complete, check:

- Every key resource has a unique inventory ID and provider resource ID.
- Every version has its own key version ID; aliases are recorded as mutable references.
- Every key has purpose, algorithm, provider, status, and owner.
- Principals and allowed operations have verified sources.
- Dependencies across ciphertexts, encrypted DEKs, certificates, backups, and replicas are recorded.
- Lifecycle covers created, active, rotation, and retirement/destruction states.
- Unverified fields are marked `UNKNOWN`/`NOT_VERIFIED`.
- Every finding has risk level, evidence, owner, and deadline.
- No key material, secrets, or plaintext appear in the inventory.
- `collected_at`, `last_reviewed_at`, and data sources exist per metadata group.

Quality metrics can be tracked:

| Metric | Calculation |
|---|---|
| Owner coverage | Keys with owner / total keys in scope |
| Purpose coverage | Keys with clear purpose / total keys |
| Version coverage | Keys with verified version ID / total key versions |
| Dependency coverage | Keys with dependency map / total data-protecting keys |
| Access review coverage | Keys with reviewed policies/principals / total keys |
| Backup evidence coverage | Keys needing backup with restore proof / keys needing backup |
| Unknown ratio | Critical fields still `UNKNOWN` / total critical fields |

Do not chase a 100% target by guessing values. `UNKNOWN` is a useful governance signal when paired with an owner and resolution deadline.

## 18. Maintaining Inventory Across the Lifecycle

An inventory is not a one-time table to be forgotten. Update it when:

- Creating or importing a new key.
- Generating a new key version or changing an alias.
- Changing owner, service consumer, or workload identity.
- Modifying key policy, grants, or operations.
- Rotating, disabling, revoking, scheduling deletion, or destroying.
- Creating replicas, backups, restores, or shifting regions.
- Changing algorithms, providers, or cryptoperiods.
- Detecting a compromise or audit incident.

KMS/HSM metadata can be synced automatically on a schedule and reconciled with CMDB/service catalogs. However, owner, purpose, data classification, and business dependencies usually require confirmation from application-owning teams. Automation does not eliminate review responsibility.

Every change should carry a change ID, actor, timestamp, evidence reference, and approval state. Prior inventory snapshots should retain version history to investigate changes over time.

## 19. Common Pitfalls and How to Prevent Them

| Pitfall | Consequence | Prevention |
|---|---|---|
| Storing raw keys in inventory | Creates extra secret copies and increases leak risk | Store only key ID/reference and metadata |
| Inventorying only aliases | Aliases can repoint; fails to identify version used | Store provider resource ID and version ID |
| Skipping DEK profiles | Unclear which KEK data depends on | Inventory generation profile and envelope metadata |
| Omitting owners | Nobody accountable for rotation or incidents | Mandate business owner and technical custodian |
| Treating no last-used as unused | Can break restoration of legacy data | Check archives, backups, and offline consumers |
| Reading only application configs | Misses keys in KMS/HSM or backups | Reconcile multiple independent sources |
| Not inspecting principals | Excess and cross-tenant permissions can persist | Inventory access policies and review regularly |
| Equating backup existence with recoverability | Backups may fail decryption or restore | Require restore evidence |
| Deleting orphan keys blindly | Can cause unrecoverable data loss | Verify owner/dependencies before disable/destroy |
| Omitting source and timestamp | Unclear whether metadata is current | Record source, `collected_at`, and `last_reviewed_at` |

## 20. Exercise Completion Criteria

The exercise is considered complete when you can present and defend these outputs:

1. Inventoried system scope, environments, tenants, and services.
2. Catalog of logical keys and individual key versions in scope.
3. Metadata for algorithms, purposes, providers, locations, statuses, and exportability.
4. Business owners, technical custodians, workload consumers, and allowed operations.
5. Dependency map linking KEKs, DEK profiles, ciphertexts, certificates, backups, and replicas.
6. Access review identifying valid principals and permissions needing remediation.
7. Lifecycle review covering cryptoperiods, rotation, revocation, and destruction states.
8. Risk register with evidence, owners, deadlines, and remediation.
9. List of `UNKNOWN`/`NOT_VERIFIED` fields with verification plan.
10. Confirmation that the inventory contains no raw keys, secrets, tokens, or plaintext.

During review, the presenter should pick a critical key and trace the full path: where the key is created, who uses it, what data it protects, which version wraps DEKs, where backups live, which source supplies audits, and how consumers and dependent data will be handled if rotated/destroyed.

A key inventory is valuable when it reflects both technical resources and business relationships. A list containing only key names and algorithms is insufficient for safe operations. When ownership, access, versions, dependencies, backups, lifecycle, and evidence are managed together, an organization can govern rotation, investigate compromises, recover data, and destroy keys responsibly.
