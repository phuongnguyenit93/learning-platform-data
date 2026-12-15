# Cloud Key Management in Security Assurance

## 1. Why Does Cloud Key Management Require Assurance?

Data encryption is only trustworthy when **encryption keys** are created, used, authorized, rotated, monitored, and destroyed according to appropriate policies. A database with *encryption at rest* enabled can still be at risk if every administrator holds decryption permissions, if a key can be deleted rendering data unrecoverable, or if the system is using a key other than the approved one.

**Cloud key management** is the management of cryptographic keys in a cloud environment, typically via a Key Management Service (KMS), hardware security module (HSM), or external key system. Within the **Cloud assurance** scope of module **SECURITY_SECURITY_ASSURANCE**, the goal is to produce **evidence-based conclusions** that key management meets security objectives: protecting confidentiality and integrity, reducing privilege-abuse risks, preserving authorized data accessibility, while supporting testing, auditing, and finding remediation throughout the system lifecycle.

Three questions must be distinguished:

1. **Policy/intent:** what key type, in which region, and with whom authorized to use it does the organization require?
2. **Effective configuration:** what are the key's current state, settings, authorization policies, and bindings to resources?
3. **Actual operation:** are applications/services actually encrypting with the intended key, can only authorized identities decrypt, and are key-usage events recorded?

For instance, a notice that "rotation is enabled" for a key **does not prove** old data has been re-encrypted; a restrictive KMS policy **does not automatically prove** all data copies are using the right key. Assurance must connect **control → asset/key → verification method → raw data → conclusion → finding and retest**.

### Learning Outcomes

After this lesson, learners can:

- Explain the components of cloud key management and responsibility boundaries between customer and provider.
- Model the key lifecycle and identify risks across creation, authorization, usage, rotation, disabling, and deletion.
- Define a key control baseline with measurable criteria per workload type.
- Collect evidence from KMS, IAM, access logs, and encrypted resources; assess limitations of each source.
- Build workflows for drift detection, exception management, incident response, and post-remediation verification.

## 2. Concepts and Technical Boundaries

| Concept | Role | Assurance considerations |
|---|---|---|
| **KMS** | Service managing keys and providing cryptographic operations, access policies, and lifecycle management | Must verify key metadata, IAM/key policies, key state, logs, and services using the key |
| **HSM** | Hardware/operating mode providing a protection boundary for cryptographic keys | Must determine actual assurance level/configuration and administrative responsibilities; do not assume all KMS offerings satisfy identical HSM requirements |
| **Key Encryption Key (KEK)** | Key used to wrap/unwrap data keys; typically a key managed by KMS | Check key usage permissions and which data depends on it |
| **Data Encryption Key (DEK)** | Key used to encrypt application data, typically a symmetric key | Never persist plaintext DEK long-term, never log/push to repositories; check how wrapped DEK is stored |
| **Envelope encryption** | Encrypting data with a DEK, then wrapping the DEK with a KEK/KMS | Verify wrapped DEK metadata, key reference, and valid decryption flow |
| **Key ID / key version** | Logical key identifier and key material version (representation varies by provider) | During rotation, determine which version new/old data uses and how historical data is decrypted |
| **Customer-managed key** | Key whose policies, lifecycle, or allowed permissions are managed by the customer, depending on service | Offers greater control but increases governance, backup/recovery, and data-loss prevention responsibilities |
| **Provider-managed key** | Key managed by the provider/service under its provided model | Do not assume policy editing, log access, or rotation scheduling match customer-managed keys |
| **BYOK / External key** | Externally sourced key/material or mechanism relying on an external key management service | Must clarify where key material is stored/retrieved, availability, latency, and how controls are proven |
| **Secret / certificate** | Passwords, API tokens, certificates, or TLS keys with related management workflows | Do not equate secret/certificate lifecycles with data-encryption key lifecycles in KMS |

**Symmetric keys** are typically used for data encryption/decryption (e.g., via AES with an appropriate mode). **Asymmetric keys** are used for signing/verification or encryption/decryption depending on the algorithm and created purpose. You should not apply the same rotation policy or the same test to both; for signing keys, key replacement also involves public-key distribution, trust chains, and verifying older signatures.

An **alias** or friendly name is not necessarily a specific version of key material. An alias can point to a different key after a change: evidence should retain the actual key identifier, not just the alias.

### Shared Responsibility in the Cloud

Providers typically handle many layers protecting KMS infrastructure, while customers are responsible for choosing key types, configuring policies, deciding which identities may use keys, binding keys to data, monitoring activity, and managing lifecycles. The split varies by product and key management mode.

For example, with a managed database: the provider may perform storage encryption, yet the customer must still determine **which instances and backups/snapshots use which key type**, key administrative rights, and what happens if the key is disabled. With application-level encryption, the customer is also responsible for DEK handling flows, memory, caches, ciphertext metadata, and how the application calls KMS.

## 3. Envelope Encryption: Which Key Protects Which Data?

In many architectures, KMS is not called directly for every kilobyte of data. The application uses a DEK to encrypt data and uses a KMS-managed KEK to protect the DEK. Illustrative model:

```mermaid
flowchart LR
    A["Application / workload identity"] -->|"1. Request to generate/use DEK"| K["KMS / KEK"]
    K -->|"2. Temporary plaintext DEK + wrapped DEK"| A
    A -->|"3. Encrypt data with DEK"| C["Data ciphertext"]
    A -->|"4. Store wrapped DEK"| W["Wrapped DEK + key reference"]
    C --> S["Data store"]
    W --> S
    S -->|"5. Read ciphertext and wrapped DEK"| A
    A -->|"6. Controlled DEK unwrapping"| K
```

This simplified diagram explains **trust boundaries**: plaintext DEKs should exist only temporarily within the authorized component performing encryption/decryption; never place them in logs, Git, tickets, or evidence packages. If a cloud service manages envelope encryption internally, the application may never see plaintext DEKs; verify this through the service's configuration and audits.

**Assumptions to verify:**

- The workload identity is permitted to invoke the exact encrypt/decrypt operations on the **exact key** in the approved account/project/subscription and region.
- Unauthorized principals have no alternate grant paths via key policies, IAM, grants/role assignments, or indirect administrative privileges.
- Ciphertext can be linked to the key ID/version or metadata needed for subsequent valid decryption.
- Plaintext DEKs are not persisted durably, leaked via logging/debug/tracing, or exposed to unnecessary components.
- KMS and connectivity to KMS have operational, monitoring, and recovery mechanisms aligned with availability objectives.

When additional ciphertext context binding is needed (e.g., tenant/resource), some KMS offerings and algorithms support **authenticated encryption context / associated data**. This is typically metadata that must match upon decryption and may appear in logs: never put secrets or sensitive personal data into context values. Verify features and semantics of the actual provider/algorithm.

## 4. Key Lifecycle and Assurance Objectives at Each Stage

A key is more than an "enabled" state. You must examine governance decisions, links to historical data, and the impact of state changes.

| Stage | Activities | Verification questions |
|---|---|---|
| **Design** | Select purpose, algorithm, key origin, region placement, owner, and retention | Are decisions based on data classification and threat modeling? |
| **Creation / import** | KMS/HSM generates key or imports key material per approved workflow | Does the key have the right type, usage purpose, and material storage location? |
| **Activation / binding** | Grant permissions, bind services/apps to the key | Do actual principals and resources match the design? |
| **Usage** | Encrypt/decrypt, wrap/unwrap, sign/verify depending on key | Are permissions least-privilege, and are operations logged as required? |
| **Rotation** | Create new key version, update key reference, or update key-use policy for new data | Is there a plan, supported conditions, and evidence of new key usage? |
| **Suspension / revocation** | Disable key, revoke grants/permissions, isolate workloads during incidents | Has impact on data, backups, queues, and DR been assessed? |
| **Retention / recovery** | Preserve ability to decrypt old data, protect old key versions | Do actual restores succeed within RPO/RTO and across needed regions/tenants? |
| **Deletion / destruction** | Schedule deletion, wait through pending window, destroy material per policy | Have zero remaining dependencies been proven and proper approvals obtained? |

```mermaid
flowchart TD
    A["Requirements, data classification"] --> B["Key creation/import and approval"]
    B --> C["Activate, authorize, bind resources"]
    C --> D["Usage and monitoring"]
    D --> E{"Need / risk change?"}
    E -->|"Rotation / re-encryption"| F["Create new version/key, migrate data"]
    F --> D
    E -->|"Incident / isolation needed"| G["Revoke permissions or controlled disable"]
    G --> H{"Recovery needed?"}
    H -->|"Yes"| C
    H -->|"No, no dependencies remain"| I["Approve and schedule destruction"]
    I --> J["Destroy + archive records"]
```

**Rotation does not equate to re-encrypting all data.** Depending on design, KMS retains old version material to decrypt older ciphertexts while new encryption operations use the new version. If an organization requires eliminating dependency on older key material, a separate **re-encryption / rewrap / migration** plan and historical-data read tests are required.

**Disabling and deleting** have different impacts: disabling may be reversible if allowed by cloud mechanisms; deletion after a waiting window may be irreversible. Observing "key deleted" does not prove data was securely erased if plaintext or copies encrypted with another key remain. Conversely, deleting a key while dependent data exists can cause irreversible data loss.

## 5. Threat Model for Cloud Key Management

Security assurance should start from threats meaningful to the workload rather than simply toggling on every available feature.

| Risk scenario | Impact | Controls to verify |
|---|---|---|
| Overly broad principal allowed `Decrypt` or equivalent operation | Data exposure despite storage encryption | Effective key policies/IAM/grants/conditions; controlled negative access tests |
| Same person can edit key policies, use the key, and delete logs | Bypasses approvals, reduces traceability | Separation of duties, restrict escalation rights, store audits in an independently controlled location |
| Alias or resource switched to a different key | New data does not use the approved key | Reconcile actual key IDs on resources and configs against the baseline |
| Key resides in wrong region/account/project | Violates data residency, complicates DR | Identify regions, tenants, projects, data residency policies, and asset inventories |
| KMS key disabled/deleted while data still depends on it | Loss of ability to read databases, snapshots, or backups | Dependency inventory, multi-step approvals, recovery tests, alerts on dangerous operations |
| Incompatible rotation | Applications fail to decrypt old data or verify old signatures | Historical data read tests, versioning, and transition plans |
| Plaintext DEK logged or retained long in memory/cache | Exposure of key and related data | Code/config reviews, secret/logging controls, threat-model-based tests |
| KMS logs missing or not reaching central store | Inability to detect anomalous use or investigate incidents | Data-plane audit configuration, log delivery latency, log-loss alerts |
| External key store / KMS outage | Encryption/decryption halts, longer recovery times | Risk-reviewed retry/timeout/cache design, outage tests, and runbooks |

Distinguish **management permissions** (`create`, `update policy`, `disable`, `schedule deletion`) from **key-material usage permissions** (`encrypt`, `decrypt`, `sign`, `verify`, `generate data key`). A user without direct `Decrypt` permission can still create an access path if allowed to modify key policies, create grants, or assign roles to themselves. Reviews must reach **effective permissions**, including inherited and indirect grants.

## 6. Security Control Baseline for Cloud Keys

Illustrative control set, requiring adjustment for the actual platform and data requirements:

| Control ID | Measurable requirement | Evidence / verification | Common limitations |
|---|---|---|---|
| `KEY-01 Inventory` | Every in-scope key has an owner, purpose, environment, region, and dependent assets | Key inventory/API metadata, tags, CMDB, resource-to-key map | Clean tags do not prove all assets are recorded |
| `KEY-02 Approved crypto` | Algorithm, key type, key size/origin, and settings meet baseline for the intended use | Key metadata, requirement docs, workload crypto attributes | Service names alone do not prove actual algorithms across the entire data flow |
| `KEY-03 Least privilege` | Only approved principals use/modify keys; admin and data-plane rights separated per policy | Key policies, IAM/grant/role assignments, effective access analysis, access tests | Policies at one layer can be altered/augmented by another layer |
| `KEY-04 Correct binding` | In-scope workloads and resources actually use the approved key | Resource metadata, key ID/version, API output, read/write tests where appropriate | A default encryption flag does not prove historical data uses the key |
| `KEY-05 Rotation` | Each key type has an approved and implemented rotation schedule/trigger | Rotation metadata, version/ID change history, historical-data test evidence | Rotation flag does not prove migration/re-encryption |
| `KEY-06 Safe deactivation` | Disable/delete requires review, dependency inventory, waiting window, and appropriate recovery | Approvals, policy guardrails, alerts, runbooks, restore test results | Many actions depend on provider behavior and may be unrecoverable post-destruction |
| `KEY-07 Auditability` | Key usage and critical key administration are logged, stored, and monitored per policy | Audit configuration, test events, log delivery latency, SIEM alerts | Not all events are logged by default across all clouds/services |
| `KEY-08 Resilience` | RTO/RPO and KMS/key-store outage scenarios are verified | Dependency inventory, DR plans, failover/restore tests | Multi-region keys/backups do not guarantee data is recoverable |
| `KEY-09 Drift & exceptions` | Policy/key-binding deviations are detected and handled; exceptions are time-bound | Scanner results, change history, findings, exception register | "Accepted risk" does not change a non-compliant status to `PASS` |

For standards requiring certified cryptographic modules or specific assurance levels, verify the **exact deployment model, version, certification scope, and operating mode applied**. Do not infer certification from commercial names like "HSM" or "KMS."

## 7. Access Control and Separation of Duties

Key usage permissions are often determined across multiple layers: IAM, resource/key policies, role assignments, grants, service identities, network boundaries, workload conditions, and provider mechanisms. You must confirm the **combined outcome**, rather than evaluating one JSON policy in isolation and extrapolating total permissions.

### Reference Role Separation

| Role | Required permissions | Permissions to restrict |
|---|---|---|
| Security governance | Approve baselines, exceptions, lifecycle policies; view reports | Direct decryption of production data when not required by duties |
| Key administrator | Create keys, apply policies per process, configure rotation, monitor status | Data decryption depending on SoD requirements; self-approving destruction |
| Workload/service identity | Encrypt/decrypt/generate data keys with exact key and app conditions | Modifying policies, creating out-of-scope grants, disabling/deleting keys |
| Auditor / read-only collector | View metadata, effective policies, status, required logs | Using keys to decrypt or modifying policies |
| Break-glass | Limited emergency rights, strong authentication, and logging | Standing privileges without post-use audit and expiration |

Conceptual illustration:

```text
Principal: service-role/payment-api-prod
Allowed actions: Encrypt, Decrypt, GenerateDataKey
Scope: key-id/payment-data-prod, only approved environment/account
Conditions: workload identity + permitted encryption context (if supported)
Not allowed: key policy update, grant management, disable, deletion
Owner: payments-platform
Approval: SEC-ARCH-091, review date: scheduled
```

When auditing, trace back every mechanism that can expand permissions: account admin rights, ability to impersonate/assume workload roles, trust configurations, cross-account grants, machine identities, inherited roles, and key policies. Exact action names and enforcement mechanisms differ across AWS, Azure, and Google Cloud; the example above is a control model, not a verbatim applicable policy.

**Negative tests** should use authorized test identities, test resources, and non-destructive operations. Verify that unauthorized users are actually denied `Decrypt`; simultaneously verify that legitimate workloads are not locked out after tightening policies. Do not use production data keys or test disabling/deleting keys solely to generate evidence unless there is an approved rollout plan.

## 8. Rotation, Re-Encryption, and Key Versions

Assessing rotation requires distinguishing mechanisms:

1. **Automatic key material rotation**: the service keeps the logical key while updating underlying material/versions automatically (if supported for that key type); older ciphertexts typically remain decryptable using old material retained in the service.
2. **Manual key replacement**: creating a new key, switching aliases/references, or updating resource configs; requires testing applications, old data, and the cutover process.
3. **DEK rotation/rewrap**: generating a new DEK or re-wrapping an existing DEK with a different KEK. **Rewrap** does not necessarily re-encrypt plaintext data; distinguish whether the goal is changing DEK material or only changing the DEK protection layer.
4. **Full re-encryption**: decrypting and re-encrypting data with a new key, potentially requiring handling copies, backups, caches, versions, and in-flight transactions.

| Conclusion to prove | Minimum evidence |
|---|---|
| Key supports and enables automatic rotation | Key type, API metadata, version/configuration, and rotation status |
| New data uses the intended key/version | Metadata of new objects, key reference, controlled read and write tests |
| Old data remains usable after rotation | Sample historical dataset, valid decrypt/restore tests |
| Old data no longer depends on old material | Migration plan, inventory, and status checks after re-encryption/rewrap; do not rely solely on rotation flag |
| Old key can be safely retired | Complete dependency list, recovery tests, approvals, and post-cutover monitoring |

Periodic rotation **does not replace** response when key compromise is suspected. An incident may require isolating permissions, revoking grants, replacing keys, re-encrypting data, investigating exposure scope, and updating evidence under incident response procedures.

## 9. Operations, Backups, and Recoverability

Data availability depends on **both encrypted data and the ability to use the corresponding key**. An existing snapshot does not equate to recoverability if the KMS key was deleted, is unavailable in the recovery region, or the backup service role lacks decrypt/rewrap permissions.

For each critical data tier, answer:

- Which key (ID/version/region/tenant) protects the database, disk, objects, snapshots, and replicas?
- How are RTO/RPO defined? When KMS, HSM, or external key stores lose connectivity, how does the application behave?
- Are keys/metadata needed for recovery available in the backup region/site? To what extent does multi-region or replication support this key type?
- Who holds restore and key-usage permissions in the recovery account; can these rights be verified without broadening access to all operations?
- Has restoring both older post-rotation data and post-policy-change data been tested?
- For imported material or external keys, who holds compliant backups and how is material-loss risk handled?

### Safety Checklist Before Disabling/Deleting

A checklist may include: confirming owner and approvals; listing all dependent resources/backups; verifying migration plans; test-restoring representative datasets; evaluating deletion waiting periods and cancellation procedures if supported; setting up alerts; and observing post-change behavior. Never treat "scheduled deletion" as a safe end state without confirming data constraints.

When a key must be disabled during an incident, coordinate system owners, incident responders, security, and operations. **Assurance conclusions** must reflect both unauthorized-access reduction and availability risks, not merely that the key state changed from enabled to disabled.

## 10. Collecting Key Verification Evidence in the Cloud

A sound evidence package includes at least four mutually supporting sources:

- **Key metadata:** ID/ARN or full name, key type, purpose, state, material origin, region, owner, creation/rotation dates if applicable.
- **Effective access:** IAM, key policies, grants/role bindings, conditions, and relevant privilege escalation paths.
- **Resource binding:** metadata of the exact database/disk/bucket/object/backup using the key; confirming the key at measurement time.
- **Runtime and audit:** key usage/administration events, policy changes, rotations, access errors, and authorized test results.

Do not run a single command and draw conclusions for the entire key estate. Some rotation parameters exist only for **specific key types**; "unsupported operation" errors must be classified by key applicability rather than automatically marked `FAIL`.

### 10.1. AWS KMS Example (Read-Only Observation Commands)

The examples below use the AWS CLI in an authorized account; replace illustrative values with your organization's identifiers. Contains no key creation, disabling, or deletion operations.

```bash
# Identify execution account/identity and target region
aws sts get-caller-identity

# Key metadata and current state
aws kms describe-key --key-id alias/app-data-prod --region ap-southeast-1

# Existing key policy (requires corresponding read permission)
aws kms get-key-policy \
  --key-id alias/app-data-prod --policy-name default \
  --region ap-southeast-1

# Tags for inventory/ownership, if present
aws kms list-resource-tags --key-id alias/app-data-prod \
  --region ap-southeast-1

# Use only when key type supports checking rotation via this API
aws kms get-key-rotation-status --key-id alias/app-data-prod \
  --region ap-southeast-1
```

**Interpretation:** `describe-key` and `get-key-policy` describe only part of the configuration; to confirm effective grant paths, you must inspect identity policies, grants, role assumptions, conditions, and account policies. `get-key-rotation-status` does not apply identically across all key types, key origins, and management modes. API outputs must also be reconciled against **which key ID the resource actually uses**; an alias is not proof that an object or database is genuinely encrypted with that key.

For auditing, collect configured event history in CloudTrail/SIEM and verify an event from an approved operation. Check **event selectors, log sources, storage regions, latency, and retention**; never assume every key usage is logged or delivered centrally.

### 10.2. Google Cloud KMS Example (Read-Only Observation Commands)

```bash
# Key metadata within a specific key ring and location
gcloud kms keys describe app-data \
  --keyring=prod-ring --location=asia-southeast1 \
  --project=example-security-project

# Key versions and statuses
gcloud kms keys versions list \
  --key=app-data --keyring=prod-ring \
  --location=asia-southeast1 --project=example-security-project

# IAM policy at the key level (must also inspect inherited permissions)
gcloud kms keys get-iam-policy app-data \
  --keyring=prod-ring --location=asia-southeast1 \
  --project=example-security-project
```

**Interpretation:** key-level policies alone do not reveal inherited permissions from projects/folders/organizations; analyze the actual permission hierarchy. When collecting audit logs, verify configuration and accessibility of **Data Access logs**/Admin Activity appropriate to the organization; missing an event does not prove an operation did not occur.

### 10.3. Azure Key Vault Example (Read-Only Observation Commands)

```bash
# Key metadata, attributes, and current version
az keyvault key show \
  --vault-name example-prod-vault --name app-data

# Vault properties, including authorization mode if attribute is available
az keyvault show --name example-prod-vault
```

**Interpretation:** identify the vault/managed HSM configuration, key versions, RBAC or access policy model in use, effective role assignments, subscription/resource-group permissions, and diagnostic settings for auditing. Key state inside the vault is one layer of evidence; you must reconcile against the key identifier referenced by the actual storage/database/application. Specific features and commands vary by service type, version, and usage mode.

**Security practices when running commands:** use read-only accounts, select the right subscription/project/account and region, and save error outputs, timestamps, and CLI versions. Never print secrets, plaintext keys, or customer data to generate evidence. Identifiers in examples are hypothetical, not existing resources.

## 11. Designing Evidence Records for Key Assurance

Illustrative **simulated** YAML record for a key used by a production data service:

```yaml
assessment_id: cloud-key-assurance-20261128-01
scope:
  provider: example-cloud
  account_or_project: example-prod
  region: region-a
  environment: production
  resource_id: db-orders-prod
  resource_type: managed-database
control:
  id: KEY-04
  baseline_version: cloud-data-keys-v3
  requirement: "Database uses an approved customer-managed key"
expected:
  key_id: key-orders-prod-001
observed:
  key_id: key-orders-prod-001
  key_state: enabled
  observed_at_utc: "2026-11-28T04:00:00Z"
collection:
  identity: auditor-readonly-role
  method: "Cloud API read: key metadata + database encryption config"
  tool_version: "collector-v2"
  outcome: success
assessment:
  result: PASS
  rule_version: "key-binding-check-v2"
  limitations: "Configuration binding only; no behavioral restore test"
evidence:
  key_metadata_ref: "evidence/KEY-04/key-metadata.json"
  resource_config_ref: "evidence/KEY-04/database-config.json"
  integrity_manifest_ref: "evidence/KEY-04/checksums.sha256"
owner: data-platform
```

This is an **illustrative record**, not reflecting a measured cloud resource. Declaring `PASS` in the example means only that **control KEY-04 on key binding** passed according to the stated rule and data source. Do not use that result to claim IAM least privilege, logging, recovery, or backup integrity also passed.

### Important Evidence Data Fields

| Field | Question to answer |
|---|---|
| `control_id` + `baseline_version` | Which criteria were used for comparison? |
| `asset_id`/`resource_id` + provider/account/region | Which exact key/resource, and in which environment? |
| `key_id` + `key_version` (if applicable) | Which key is actually in use? Does changing an alias affect it? |
| `collector_identity` + method/tool version | Who/what agent collected it, using what method and permissions? |
| `collected_at_utc` + `observed_at_utc` | Is the state fresh and from the same assessment run? |
| `expected`, `observed`, error/API status | What raw data supports the conclusion? |
| `raw_evidence_ref` + hash/manifest | Can the exact copy be retrieved and tampering detected? |
| `result` + `limitations` + `finding_id` | What limitations apply to the conclusion and who handles deviations? |

Checksums and versioned/audit-trailed repositories can protect integrity. **A checksum does not authenticate provenance** if the manifest itself can also be altered; protect collector identities, transfer channels, write permissions, and access histories. Policy/log exports can reveal resource names, roles, and system structure; store them with appropriate access controls, retention limits, and sensitive-data redaction.

## 12. Assurance Workflow from Baseline to Finding

```mermaid
flowchart LR
    A["Inventory keys + dependent data"] --> B["Baseline/Threat model<br/>and role-based controls"]
    B --> C["Collect metadata + access + binding + audit"]
    C --> D{"Evidence sufficient and fresh?"}
    D -- "No" --> E["INCONCLUSIVE<br/>add measurements"]
    E --> C
    D -- "Yes" --> F{"Meets criteria?"}
    F -- "Yes" --> G["PASS<br/>store evidence, monitor drift"]
    F -- "No" --> H["FAIL<br/>finding, owner, priority"]
    H --> I["Fix policy/key binding<br/>under change control"]
    I --> C
    G --> J["Re-measure after change<br/>or periodically"]
    J --> C
```

**Step 1 — Inventory and risk.** List keys, aliases, types, origins, regions, owners, states, dependent resources/data, and keys supporting DR or backups. Reconcile cloud inventory against asset inventory to catch undeclared resources.

**Step 2 — Assign baseline.** For example, production payment data keys require customer-managed keys in approved regions, separation of admin/decrypt rights, logging, and policy-driven rotation schedules. Criteria on key origin, HSM, and lifetimes depend on threat models, compliance, and applications.

**Step 3 — Collect raw evidence.** Gather KMS metadata, IAM/key policies/grants, effective permissions where analyzable, resource metadata, and audit events. Attach asset IDs, UTC timestamps, collector identities, API output/status, and tool versions. Store raw data separately from normalized assessments.

**Step 4 — Draw exact conclusions.** Use `PASS` when criteria are met with valid evidence; `FAIL` when observations violate criteria; `INCONCLUSIVE` if missing permissions, stale data, absent logs, or unsupported key types prevent measurement; `NOT_APPLICABLE` when the control does not apply with rationale. Approved exceptions must be tracked separately, never turning `FAIL` into `PASS`.

**Step 5 — Remediate and verify.** Create findings with owners, deadlines, risks, change plans, and before/after evidence; check impacts on services and backups. Close findings only after new measurements satisfy criteria, including behavioral tests when required by the control.

**Step 6 — Continuous monitoring.** Scan after key creation, policy/IAM updates, alias switches, key-binding changes, rotations, key-state transitions, logging configuration changes, and on risk-based cycles. Alert on missing survey data or stale evidence.

### Checking at Three Levels

- **Declared:** criteria in policies and IaC, approved design/key ownership.
- **Effective:** actual IAM/key policies, resource bindings, and key states in the cloud.
- **Behavioral:** authorized workloads encrypt/decrypt successfully; unauthorized identities are denied; recovery is tested where required.

Behavioral tests must be scope-limited, use test data, and be authorized. Avoid proactively disabling/deleting production keys or generating ciphertexts containing sensitive data just to produce evidence.

## 13. Case Study: "Encryption Enabled" Yet Using the Wrong Key

**Context.** A company operates a production ordering database; control `KEY-04` requires the database and critical snapshots to use customer-managed key `key-orders-prod-001`. The dashboard reports "Encryption at rest: enabled." Key metadata for `key-orders-prod-001` shows the key is enabled, rotating per policy, and free of IAM findings.

**Finding.** Reading database metadata reveals the instance uses a cloud-service-managed key. A previously created snapshot is bound to yet another key. There is no evidence that both data and snapshots use `key-orders-prod-001` as required.

**Assessment.**

- "Encryption enabled" can prove storage encryption is turned on, but is **insufficient** to prove *the right customer-managed key* is used.
- Metadata of `key-orders-prod-001` shows the state of the key, not resource binding.
- Result is `KEY-04 = FAIL` for resources not using the intended key; if snapshot metadata cannot be retrieved, snapshot check results are `INCONCLUSIVE` until evidence is obtained.
- Do not immediately disable the old key or alter the resource: check whether the service supports key changes post-creation, how snapshots/backups behave, and each service's migration plan.

**Controlled remediation.** Create a finding tied to database/snapshot IDs, owner, region, baseline, and raw API evidence; approve a migration plan per service capabilities; test in a representative environment; verify read/write and restore post-switch; evaluate cost/downtime and rollback options. For older snapshots, choose copy/re-encryption approaches matching cloud features and data-retention policies.

**Closure.** Collect new instance and snapshot metadata after changes, confirm exact key IDs, test restore with an authorized principal, verify logging works; archive before/after evidence and tickets. Reassess KEY-03 (least privilege), KEY-06 (deactivation), and KEY-08 (resilience) if migration alters key dependencies or usage permissions.

The lesson here is that **passing a control at the KMS layer does not guarantee dependent resources pass**. Assurance conclusions must match the exact object and exact criterion.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating `encryption enabled` as proof of the right customer key | Overlooks resources using other keys | Reconcile key ID/version on every resource, backup, and snapshot |
| Inspecting only direct key policies | Misses inherited IAM, role assumptions, or grants | Analyze effective grant paths and actual principals |
| Enabling automatic rotation and claiming old data is re-encrypted | Misunderstands rotation protection scope | Separate rotation, rewrap, and full re-encryption; measure historical data |
| Combining key admin and data decrypt for everyone | Increases privilege abuse and escalation risk | Separate duties by risk; review indirect permissions |
| Deleting old keys right after switching aliases | Loses ability to read old ciphertexts and backups | Inventory dependencies and test restores before retiring keys |
| Assuming audits are fully logged | Loses visibility of critical activity | Check event selectors, diagnostic settings, coverage, and log-loss alerts |
| Using only screenshots / key aliases | Unclear provenance/timestamp/real key ID | Save raw API outputs, UTC timestamps, account/region, key ID, and checksums |
| Turning scanner timeouts into `PASS` | Inflates compliance metrics artificially | Return `INCONCLUSIVE` with errors and schedule recollection |
| Exporting plaintext DEKs to prove correctness | Introduces new vulnerabilities and exposes key material | Collect metadata, test ciphertexts, and safe operation statuses |
| Treating approved exceptions as passing controls | Masks unremediated risk | Keep `FAIL` and track `exception_id`, owner, and expiration separately |

## 15. Applied Exercise: Assessing a Customer Data Storage Repository

**Prompt.** An object storage bucket holding customer data must use a customer-managed key per baseline, only the production application workload may invoke `Decrypt`, and key administration actions must be logged; data must be recoverable after rotation or regional outage. Thirty buckets are in scope; the scanner fully reads 24 buckets, cannot access metadata for 4 buckets, and 2 buckets lack an owner.

Design an **assurance package** containing:

1. **Inventory:** keys, accounts/projects/subscriptions, regions, owners, data classifications, buckets, and related backups/snapshots.
2. **Control statements:** measurable criteria for key binding, decrypt permissions, logging, rotation, and recovery.
3. **Evidence:** key and bucket API/CLI metadata, effective access, log configurations, test events, sample-data restore results, and collection method/version/timestamp.
4. **Decision logic:** `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_APPLICABLE` with rule versions and handling for missing metadata.
5. **Findings and exceptions:** owner, risk level, deadline, approvals, compensating measures, and post-remediation verification.
6. **Coverage:** count of in-scope objects, count fully measured, count unassessed, evidence age, and pass rate over valid concluded items.

**Quick analysis:** 24/30 buckets fully collected means full-result coverage is **80%**. The four permission-blocked buckets and two unowned buckets still belong to the population requiring action; you cannot declare all 30 buckets compliant simply because the dashboard looks green across 24 buckets.

### Self-Check Questions

1. Why is a key record showing "enabled" insufficient to prove data is actually encrypted with that key?
2. What risk remains from a role authorized to modify key policies even if not directly granted `Decrypt`?
3. How does rotation differ from rewrap and full re-encryption? What tests are needed for old data?
4. A key switched its alias to a new key, yet historical snapshots still use the old key. Can the old key be destroyed immediately?
5. If the audit system fails to capture key-usage events because logging was not enabled, what assurance status should be assigned?
6. When data is replicated to a disaster-recovery region, what additional evidence is required regarding key availability and restore permissions?

## 16. Completion Criteria for Cloud Key Management Assessment

A reliable assessment must determine **which key protects which data, under which policy version, which principals can use or administer the key, the key's state, whether operations are logged, and what recoverability looks like**. Evidence must include asset/key IDs, account/region, UTC timestamps, collection sources, observed values, test limitations, conclusions, and links to findings/tickets.

When trustworthy data is lacking, declare **evidence gaps** instead of claiming compliance. When deviations are detected, track them through to an evidence-backed retest. That is how cloud key management transforms from an isolated operational setting into **continuous, auditable, and defensible security assurance**.
