# Key Rotation: Rotating Encryption Keys Safely Across the Data Lifecycle

A booking platform stores customer profiles in PostgreSQL, attachments in object storage, long-term backups, and derived data in a search system. Sensitive assets are encrypted with keys supplied by a key management service. After a review, the security team asks to replace the keys. An engineer promptly creates a new key, switches the `booking-current-key` alias to it, and reports: "All data has been rotated."

That claim can be false: **an alias only affects how the system picks keys for certain new operations**, while old ciphertexts, data keys, envelope metadata, and backups may still depend on the previous key. If the old key is disabled prematurely, the system may fail to decrypt data; if the old key was compromised, swapping the alias does not make previously copied ciphertexts safe. That is why **key rotation must be engineered as a verifiable cryptographic transition**, not a rename button.

**Key rotation** is the process of introducing a new key or **key material version**, shifting appropriate operations onto the new key, governing access to data or signatures produced with the old key, and eventually **restricting, retiring, or destroying the old key once safety conditions are satisfied**. The extent of ciphertext migration depends on key type, encryption architecture, security requirements, and whether key compromise is suspected.

This lesson belongs to the **Encryption** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module centers on data classification, sensitivity labeling, purpose and sharing scope definition, masking, collection minimization, retention, data deletion, and protecting logs, copies, and test data across the lifecycle. Key rotation is one layer in that strategy: it **protects cryptographic material** without replacing processing limits or deleting expired data.

After this lesson, learners can:

- Distinguish **key rotation, key replacement, rewrapping, data re-encryption, revocation, key destruction**, and secret/certificate rotation.
- Explain **DEK–KEK lifecycles, envelope encryption, key IDs/versions, KMS/HSM**, crypto periods, and dependencies required for decryption.
- Design rotation schedules based on risk, purpose, classification, volume, key origin, recoverability, and suspected key exposure.
- Implement **new writes using new keys, reads using exact key references, batched ciphertext transitions, reconciliation, and safe retirement**.
- Recognize why **rotation does not automatically re-encrypt old data** and cannot fully neutralize ciphertexts an attacker already copied alongside decryption material.
- Govern keys across databases, object storage, queues, exports, vendors, logs, backups, AI/RAG, and tests.
- Build YAML policies, metadata schemas, pseudocode, Mermaid diagrams, runbooks, negative tests, and KPIs proving safe transitions.

> **Scope limit:** Examples illustrate architecture only; exact rotation behavior depends on specific KMS products, key modes, algorithms, regions, and SDK versions. Never infer mandatory rotation intervals or universal legal deadlines. For real encryption, use vetted libraries and KMS rather than implementing cryptographic primitives from pseudocode alone.

## 1. Why Rotate Keys?

A cryptographic key can serve many operations over time. Without lifecycle governance and controls, keys may:

- Stay active too long, expanding the volume of data exposed on compromise.
- Become shared across too many workloads or environments.
- End up in scripts, configuration files, logs, CI artifacts, or backups.
- Remain accessible to personnel who switched teams or left the organization.
- Fall out of compliance with current policies, algorithms, or governance hierarchies.
- Be suspected exposed via systems, credentials, service accounts, or KMS permissions.
- Fail to be replaced properly when changing vendors, tenants, regions, or architectures.

**The goal of rotation is not "always re-encrypt every byte every month,"** but managing key age and usage scope, reducing ongoing exposure, preserving authorized data access, and maintaining incident-response readiness when key material or permissions are breached.

### 1.1. Never Use Rotation to Justify Excess Data

If a dataset holds emails past their purpose, switching from KEK version A to B **does not make keeping those emails necessary**. Proper order of thinking:

1. Does this data still have a valid purpose or retention obligation?
2. If retained, can fields, precision, copy counts, and recipients be reduced?
3. What level of encryption and key governance do remaining assets need?
4. Which key rotation approach suits assets that must stay protected?
5. When data reaches end-of-life, delete/minimize data and copies and handle keys per design.

Encryption and rotation protect **existing data**; they never replace collection/storage/processing minimization.

## 2. Concepts to Distinguish

| Term | Meaning | Example |
|---|---|---|
| **Cryptographic key** | Key material used for specific cryptographic operations | AES encryption key, signing private key |
| **Key reference / key ID** | Identifier/path pointing to a key, not necessarily the key itself | `kms/booking/kek-v3` |
| **Key version** | Version of key material or key per management scheme | `version=3` |
| **Key rotation** | Transitioning to a new key/material and governing old versions | V3 used for new encryptions |
| **Key replacement** | Substituting another key/identifier | Provisioning a new KMS resource, migrating consumers |
| **Rewrap (rewrapping)** | Unwrapping an old DEK and wrapping it under another KEK | Keeps data ciphertext unchanged; updates wrapped DEK |
| **Re-encryption** | Decrypting data and re-encrypting under a new key/mode | Swaps DEK and generates new ciphertext |
| **Revocation/disable** | Blocking some or all key operations | Blocks new encrypts; later may block decrypts |
| **Key destruction** | Destroying key material per workflow | Renders data solely dependent on that key undecryptable |
| **Key escrow/backup** | Protecting key copies for approved recovery needs | Key backups in DR workflows |
| **Crypto period** | Timeframe a key is permitted for specific operations | Window allowed for creating new ciphertexts |
| **Retention** | Conditions/duration for retaining data | Keeping records while purpose remains valid |
| **Secret rotation** | Replacing other credentials/tokens/passwords | Rotating API keys or DB passwords |

**Important:** Stopping a key from **encrypting new data** differs from stopping it from **decrypting legacy data**. A key may stop encrypting yet remain protected and restricted to decryption until dependent data migrates or expires.

### 2.1. Encryption Keys Differ from Passwords or Tokens

Changing a KMS account password does not necessarily change encryption key material. Rotating an API token granting KMS access does not change the KEK. Conversely, creating a new KEK does not revoke a principal's existing access rights. Govern **two distinct yet linked lifecycles**: key permissions and key material.

## 3. Key Architecture: DEK, KEK, and Envelope Encryption

**Data Encryption Key (DEK)** directly encrypts data payloads. **Key Encryption Key (KEK)** encrypts/wraps DEKs. With **envelope encryption**, data is encrypted with a DEK, and the DEK is protected by a KEK or key management system.

~~~mermaid
flowchart TD
    A["Authenticated application"] --> B["Generate DEK via trusted mechanism"]
    B --> C["Encrypt data with AEAD"]
    C --> D["Ciphertext + nonce + auth tag"]
    B --> E["Wrap DEK under KEK in KMS/HSM"]
    E --> F["Wrapped DEK + KEK reference/version"]
    D --> G["Encrypted envelope per asset"]
    F --> G
    G --> H["Store object/database in scope"]
~~~

### 3.1. Why Build a Key Hierarchy?

Never encrypt every record across all environments directly with one static secret in an environment variable. A hierarchy helps:

- Separate KEK governance from data storage systems.
- Limit key material flowing through applications.
- Rotate KEKs without re-encrypting all payloads when suitable rewrap mechanisms exist.
- Scope permissions by tenant, purpose, data class, or workload.
- Bound data impacted if one specific DEK is compromised.
- Track key usage, versions, rotation, and retirement readiness.

**Hierarchies carry real costs:** extra metadata, API calls, orchestration, KMS dependencies, and backup/recovery complexity. Not every app needs to mint a DEK per record; evaluate **per-object, per-file, per-tenant, per-dataset, and per-time-window** tiers against risk and cost.

### 3.2. DEKs and KEKs Can Span Multiple Tiers

A system may structure:

~~~text
Root/Platform key (HSM/KMS-managed)
    └── Tenant/domain KEK
          ├── DEK for object A
          ├── DEK for object B
          └── DEK for database segment
                └── ciphertext blocks
~~~

Exact names and depths vary. What matters is knowing **which assets each key protects**, key scopes, custody, permissions, and lifecycles. A KEK shared across all tenants has a different blast radius than per-tenant KEKs, yet over-partitioning inflates cost and complexity.

### 3.3. Envelope Metadata to Preserve

An envelope can hold:

| Field | Purpose | Notes |
|---|---|---|
| `encryption_schema_version` | Picks decoder and format | Never guess when missing |
| `algorithm_suite` | Identifies algorithm/mode used | Policy must restrict allowed suites |
| `kek_ref` | Identifies key/domain able to unwrap DEK | Reference is not the secret itself |
| `kek_version` | Identifies material version where needed | Semantics depend on KMS |
| `wrapped_dek` | Encrypted DEK | Never treat as harmless text; attackable with permissions |
| `nonce` or `iv` | Value required by cipher mode | Uniqueness/scope rules depend on algorithm |
| `ciphertext` and `auth_tag` | Payload and authenticity check | Never skip authentication verification |
| `aad_context` / reference | Binds authenticated context | Must be reconstructed accurately on decrypt |
| `asset_id/source_version` | Lineage and data controls | May constitute sensitive metadata |
| `classification/purpose_ref` | Aids access policy selection | Never trust client-modified metadata |

An encrypted blob missing metadata to locate its key **can become undecryptable** even while the key material still exists.

## 4. How Rotation Differs from Rewrap and Re-Encryption

This is the most important distinction in this lesson.

### 4.1. Switching Keys for New Writes Only

For instance, a service begins encrypting new records with KEK V2 while old records retain wrapped DEKs under KEK V1. That can be a valid rotation step, yet **legacy data has not migrated**.

### 4.2. Rewrapping DEKs

With authorized secure access, the system takes a DEK wrapped under KEK V1, uses a trusted service/process to re-wrap it under KEK V2, and updates `wrapped_dek`/references accordingly.

- **Data ciphertext stays unchanged** if the DEK stays unchanged.
- Transition cost can be far lower than re-encrypting huge blobs.
- Metadata and consistency between wrapped DEKs and ciphertexts must be protected.
- Native KMS rewrap/re-encrypt APIs may be used if supported; do not assume identical APIs across KMSs.
- If KEK V1 leaked and attackers copied old wrapped DEKs plus unwrapping capability, **rewrapping does not revoke copied DEKs/ciphertexts**.

### 4.3. Re-Encrypting Data with a New DEK

When changing the DEK itself or the cryptographic suite, decrypt contents under a valid key and re-encrypt under a new DEK, typically generating a fresh nonce/IV and authentication tag.

- Can consume significant I/O/CPU and emit temporary ciphertexts.
- Must protect plaintext at processing boundaries.
- Must manage concurrency, versioning, atomic swaps, and conditional rollbacks.
- Requires checking backups, snapshots, replicas, and exported copies.
- If the old key leaked and attackers already copied old ciphertexts, **re-encrypting now does not strip their ability to read copied data**.

### 4.4. Strategy Selection Table

| Scenario | Approach to Evaluate | What Must Not Be Claimed |
|---|---|---|
| Scheduled KEK rotation | Create new material/version; rewrap per model and KMS | All ciphertexts were re-encrypted |
| Switching KEK to another vendor | Controlled rewrap/decrypt–encrypt migration | Swapping an alias alone finishes it |
| Changing DEK or cipher suite | Controlled data re-encryption | Simply editing `key_version` |
| Suspected KEK compromise | Revoke rights, investigate, isolate, choose rewrap/re-encrypt by evidence | Rewrapping always fully fixes it |
| Suspected DEK compromise | Scope dependent data, swap DEKs, and re-encrypt as needed | Rotating KEK protects old ciphertexts |
| Rotating KMS API credentials only | Secret/identity rotation, permissions, and audits | Cryptographic key material rotated |
| End of data lifecycle | Delete/minimize data and copies per retention and policy | Key rotation replaces deletion |
| Cryptographic erasure goal | Assess dedicated key destruction against blast radius, backups, obligations | Deleting an alias destroyed the key |

## 5. What Roles Do KMS and HSM Play?

**Key Management Service (KMS)** provides key governance, policies, cryptographic operations, logging, and lifecycles per product. **Hardware Security Module (HSM)** provides hardware-backed boundaries protecting key material and operations, depending on configuration/certification. Both concepts relate yet are not identical.

Benefits of a trusted key management service:

- Generates and protects key material per supported capabilities.
- Restricts principals allowed to encrypt, decrypt, rewrap, disable, or schedule deletion.
- Provides appropriate key-usage audit events.
- Manages rotation or key versions per product mechanics.
- Supports privilege separation and reduces plaintext KEK presence inside apps.

### 5.1. Do Not Guess How Automatic Rotation Works

Some services rotate **backing key material** under one logical key while continuing to decrypt old ciphertexts; others require minting a new key resource, repointing aliases, and migrating data manually. Some products rotate only specific key types/modes.

Therefore, verify in documentation and testing before enabling automatic rotation:

1. What rotates: **internal key material, key resource, alias, or credentials**?
2. Do old ciphertexts change automatically?
3. Which version metadata drives legacy decryption?
4. Are there limits by key type, region, algorithm, or imported key material?
5. Does KMS retain legacy key versions for decryption?
6. Is a rewrap/re-encrypt API available, and which permissions does it require?
7. If a logical key is disabled/deleted, how is legacy data affected?
8. Which key references do backups/restores/cross-region replicas use?

**Automatic rotation never proves legacy objects and backups were re-encrypted.**

### 5.2. KMS Does Not Replace Data Authorization

A service allowed to call KMS `Decrypt` must still be constrained by **actor, purpose, data asset, tenant, field, operation, and recipient**. If a workload can fetch another tenant's ciphertext and KMS allows decrypting it, key-usage IAM alone may fall short.

Enforce controls across APIs, repositories, object permissions, and encryption contexts/AAD per design.

## 6. Data Classification and Rotation Decisions

Key lifetimes should reflect real risk and operational conditions, not labels alone.

| Factor | Impact on Rotation |
|---|---|
| Classification: CONFIDENTIAL/SECRET | Guides protection levels, permissions, and exposure impact |
| Data category | Credentials, contacts, health/finance, or free text carry distinct risks |
| Volume and dependent dataset | How many objects a single KEK protects |
| Access patterns | Decryption frequency, principals, locations, purposes |
| Key age and material origin | External imports, key versions, hardware protection levels |
| Retention | Whether data stays long-term or soon reaches valid disposal |
| Crypto suite | Whether algorithms/modes still satisfy current policy |
| Business availability | Impact if a key is disabled erroneously |
| Shared data | Whether vendor/backup/offline copies sit in controlled domains |
| Threats/incidents | Signs of leaked keys, credentials, or unauthorized exports |

**No universal rule like "SECRET rotates every N days, INTERNAL every M days" fits all organizations.** Schedules must be approved per system, threat model, applicable contracts/standards, and testability.

### 6.1. Rotation Limits Blast Radius

For instance, with per-tenant KEKs, compromising one tenant's access can be contained more easily than a system-wide key—**provided** access policies, data paths, and copies are also separated. Splitting into many key IDs while keeping a shared `decrypt_all` role may fail to cut blast radius as intended.

## 7. Triggers: When Is Rotation Needed?

### 7.1. Planned Triggers

- Approved cryptoperiod/policy schedule reached.
- Changing key structures or KMS providers.
- Migrating algorithms/suites or key governance policies.
- Changes in tenants, vendors, processing regions, or data hierarchies.
- Retiring historical keys and curbing long-lived key access.
- Audit reviews or active standard requirements.

### 7.2. Event-Driven Triggers

- Suspected or confirmed exposure of key material.
- Unauthorized KMS access or potentially stolen KMS credentials.
- Leaked backups, configs, memory dumps, or CI artifacts holding keys.
- Compromise of a highly privileged principal.
- Vulnerability affecting a cryptographic implementation.
- Personnel/partners leaving authorized scopes where non-copying of key material cannot be confirmed.

**Never merge routine rotation and incident response into one runbook.** Suspected compromise demands containment, evidence preservation, permission revocation, assessing accessed ciphertexts/copies, and targeted key replacement; simply running a routine schedule can miss exposure.

## 8. Key Lifecycle: States and Allowed Operations

A governance state model may include:

| State | Purpose | New Encrypts | Legacy Decrypts | Transition Criteria |
|---|---|---|---|---|
| **PLANNED** | Prepare key provisioning | No | No | Owner, scope, approvals |
| **GENERATED** | Key material created securely | Not yet | Maybe not yet | Validate policy/IAM and audits |
| **ACTIVE** | Used for new operations | Yes | Yes | Approved and operational |
| **DECRYPT_ONLY** | Halt new ciphertext creation | No | Yes where still needed | New writes switched |
| **MIGRATING** | Transitioning wrapped DEKs/ciphertexts | Per policy | Restricted | Batching, verification |
| **RETIRED** | No longer used for new work | No | No, or approved recovery only | Verified zero active dependencies |
| **DISABLED** | Blocks operations per KMS support | No | No | Impact/rollback assessment |
| **PENDING_DESTRUCTION** | Controlled wait before destruction | No | No | Approvals, holds/dependencies |
| **DESTROYED** | Material no longer usable | No | No | Cannot roll back via alias |

This is a **governance model**, not literal API states of every KMS. A product may lack a native `DECRYPT_ONLY` key state; enforce it via application permissions, key selection, and verifiable constraints.

### 8.1. Do Not Disable/Delete Simply Because a Key Is "Old"

A key retired from new encrypts may still be required to:

- Decrypt unmigrated legacy ciphertexts.
- Recover snapshots under retention obligations.
- Read valid export files or related derivatives.
- Verify still-valid signatures/tokens (for signing keys).
- Support authorized investigations or recovery.

The end of a **creation crypto period** differs from **zero remaining dependencies permitting destruction**.

## 9. Inventory and Dependency Graph Before Rotating

Safe rotation is impossible without knowing which data each key protects.

### 9.1. Minimal Key Inventory

| Metadata | Example |
|---|---|
| `key_ref` | `kms/booking/tenant-kek-v2` |
| `owner` | Booking security owner |
| `key_type` | Symmetric KEK / signing key |
| `protection_boundary` | KMS logical key / HSM scope |
| `purpose` | Wrap DEKs for booking attachments |
| `classifications` | CONFIDENTIAL, per data catalog |
| `tenants/regions` | Approved tenant set, specific storage region |
| `crypto_suite` | Algorithm/suite per policy |
| `effective_policy_version` | Key policy and IAM version |
| `status/next_review` | ACTIVE, review cadence |
| `allowed_principals` | Verified workloads and admins |
| `dependent_asset_count` | Envelope/object count per metadata |
| `backup_dependencies` | Which backups rely on the key |
| `rotation_runbook_ref` | Procedures, tests, and rollbacks |
| `hold/retention_context` | Obligations impacting destruction |

### 9.2. Key-Dependency Data Map

~~~mermaid
flowchart TD
    A["KMS/KEK v1"] --> B["Wrapped DEK v1: DB fields"]
    A --> C["Wrapped DEK v1: attachments"]
    A --> D["Snapshot/backup manifests"]
    B --> E["Primary DB + replicas"]
    C --> F["Object versions + CDN/cache"]
    B --> G["Approved ETL/exports"]
    C --> H["Search/OCR/chunks"]
    G --> I["Vendor/recipient"]
    E --> J["Rotation inventory"]
    F --> J
    D --> J
    H --> J
    I --> J
~~~

Omission from the diagram does not prove no copy exists. When dependencies cannot be fully verified, log a **coverage gap** and block key destruction rather than marking all assets migrated.

### 9.3. Minimize the Inventory Too

Key metadata and asset IDs can disclose tenants, customer relationships, or security architecture. Never dump ciphertexts/PII into spreadsheets to track rotation. Prefer **key references, asset references, versions, counts, and scopes** under dedicated permissions and retention.

## 10. Architectural Pattern: Read-Old / Write-New

Migrations commonly follow:

1. Create and verify the new key/version.
2. Configure **new encrypts** to always pick the new key.
3. **Decrypts** read envelope metadata to pick the exact key/version protecting each record.
4. Migrate legacy data via suitable rewrapping or re-encryption.
5. Verify migrated copies, recording provenance and outcomes.
6. Halt legacy decryption only once dependencies are handled within scope.

~~~mermaid
flowchart TD
    A["Key inventory + risk/purpose review"] --> B["Provision KEK v2, verify IAM/KMS"]
    B --> C["Deploy metadata-based dual-read"]
    C --> D["Switch new encrypts to v2"]
    D --> E["Batch rewrap/re-encrypt v1 data"]
    E --> F["Verify integrity, versions, counts, access"]
    F --> G{"Objects still dependent on v1?"}
    G -- "Yes or unclear" --> H["Keep restricted v1 decrypt rights; reconcile"]
    H --> E
    G -- "No, verified" --> I["Review backups/vendors/holds"]
    I --> J{"Eligible to retire/destroy?"}
    J -- "Not yet" --> K["RETAIN_RESTRICTED + review"]
    J -- "Eligible" --> L["Retire/disable per runbook"]
    L --> M["Monitor, audit, verify recovery plan"]
~~~

**Note:** reading both V1 and V2 is **bounded transition support**, never granting all workloads permanent decrypt rights on both keys.

## 11. Pre-Production Change Preflight

Technical preflight must confirm:

- **Purpose and assets:** data still warrants retention and protection rather than hoarding excess during rotation.
- **Current key status:** old key active, permissions and usage inspectable.
- **Algorithms and compatibility:** library, KMS, cipher mode, and metadata versions.
- **Migration plan:** rewrap vs. re-encrypt, units, batching, checkpoints.
- **KMS limits:** quotas, latency, costs, and retry/backoff logic.
- **Object versions:** whether updating metadata mints new object versions.
- **Concurrency:** whether active user edits risk being overwritten.
- **Key version semantics:** how alias shifts affect decrypting legacy references.
- **Backup/DR:** required snapshots remain restorable.
- **Recipients:** whether vendors hold key dependencies and distinct contracts.
- **Identities/permissions:** exact principals for encrypt/decrypt/rewrap/admin.
- **Monitoring:** error rates, remaining V1 counts, read latency, checksum/AEAD verification.
- **Fallback:** how to pause migration and preserve reads without weakening policy.
- **Approvals:** data owners, key owners, security, and authorized operators.

Never paste key material into chats, tickets, commits, logs, or CSVs for "pre-checks." Use KMS audits and synthetic fixtures.

## 12. Algorithms, Nonces, and Authentication During Rotation

**Key rotation cannot rescue flawed cryptography.** Prefer proper **Authenticated Encryption with Associated Data (AEAD)** over unauthenticated modes wherever supported.

### 12.1. Nonces/IVs Must Follow Suite Requirements

For AES-GCM, **never reuse a nonce under the same key**. Repeating nonces under one key severely compromises confidentiality and integrity. Nonce generation and sizes must match your chosen library/suite guidance.

When **re-encrypting under a new DEK**, generate fresh nonces per algorithm. When **rewrapping** while keeping the DEK and ciphertext unchanged, never manually alter nonces/ciphertexts just to mark rotation.

### 12.2. AAD and Encryption Context

AAD authenticates non-encrypted fields like **tenant, object ID, schema/purpose, or version**, binding ciphertext to its intended context.

Conceptual example:

~~~text
AAD = canonical_encode(
    tenant_id,
    immutable_asset_id,
    encryption_schema_version,
    approved_context_version
)
~~~

If these fields shift or serialize inconsistently, decryption fails. Avoid placing frequently changing attributes in AAD without matching migration/version designs. KMS encryption contexts carry product-specific semantics—verify against vendor docs.

### 12.3. Metadata Is Never the Sole Source of Authority

If a client submits `classification=PUBLIC` or `tenant_id=B` inside an envelope, backends must never blindly trust it. Verify permissions against authenticated identities, catalogs, and trusted registries. AAD protects context bound to ciphertext yet **never proves business authorization**.

## 13. YAML Policy: Lifecycles and Rotation Scopes

The YAML below is an **illustrative educational schema**, not configuration for a specific KMS product. Replace placeholder IDs and conditions with authoritative entries when implementing.

~~~yaml
policy_id: BOOKING_ENCRYPTION_ROTATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-key-owner
policy_state: APPROVED_EXAMPLE

key_group:
  id: booking-attachments-kek
  purpose: WRAP_DATA_ENCRYPTION_KEYS
  algorithm_policy_ref: APPROVED_AEAD_AND_KEY_WRAP_V2
  protection_boundary: APPROVED_KMS
  logical_scope:
    - booking/attachments
    - booking/selected-sensitive-fields
  classification_registry_ref: BOOKING_DATA_LABELS_V3

versions:
  current_encrypt_key_ref: kms/booking/kek-v2
  previous_key_refs:
    - kms/booking/kek-v1
  read_old_version_policy: CONTROLLED_DURING_MIGRATION
  data_envelope_schema_version: 3
  key_metadata_required: true

rotation:
  trigger:
    scheduled_policy_ref: KEY_LIFECYCLE_REVIEW_V2
    on_credential_compromise: INCIDENT_REVIEW
    on_key_material_compromise: EMERGENCY_RESPONSE
    on_algorithm_policy_change: SECURITY_REVIEW
  strategy: REWRAP_WHEN_SAFE_AND_SUPPORTED
  reencrypt_when:
    - data_key_compromised
    - cryptographic_suite_migration
    - incident_impact_review_requires
  new_writes_use_current_ref: true
  migration:
    batch_scope: VERIFIED_ASSET_AND_TENANT
    concurrency_mode: VERSIONED_COMPARE_AND_SWAP
    idempotent: true
    dry_run_required: true
    checkpoint_required: true
    integrity_validation_required: true
    prohibit_plaintext_in_logs: true

access:
  encrypt_principals_ref: BOOKING_ENCRYPT_WORKLOADS_V2
  decrypt_principals_ref: BOOKING_DECRYPT_WORKLOADS_V2
  rewrap_principals_ref: BOOKING_ROTATION_EXECUTORS_V2
  key_admins_ref: SECURITY_KEY_ADMINS_V2
  separation_of_duties: true
  unknown_principal: DENY
  unknown_key_reference: DENY
  require_verified_tenant_and_purpose: true
  require_current_policy_at_read: true

dependencies:
  inventory_required: true
  primary_and_replicas: true
  object_versions_and_exports: true
  backups_and_restore_tests: true
  vendor_copy_review: true
  search_index_and_derived_data: true
  old_key_usage_must_be_measured: true

retirement:
  block_if_unverified_dependencies: true
  block_if_unresolved_restore_requirements: true
  hold_review_required: true
  require_security_approval: true
  require_recovery_verification: true
  default_on_unknown: RETAIN_RESTRICTED_AND_REVIEW
  irreversible_destruction_requires_separate_approval: true

observability:
  log_key_reference_only: true
  raw_key_material_logging: forbidden
  plaintext_data_logging: forbidden
  record_object_counts_and_version_distribution: true
  audit_metadata_only: true

governance:
  on_new_asset: REASSESS
  on_new_recipient: REASSESS
  on_new_region: REASSESS
  on_new_algorithm_suite: REASSESS
  on_retention_change: REASSESS
  on_key_incident: EMERGENCY_REVIEW
  policy_version: 1
~~~

### 13.1. Separate Distinct Version Axes

- **Policy version:** rules governing who does what, when to rotate, and which data sits in scope.
- **Cryptographic key/version:** actual key material encrypting/wrapping/signing.
- **Envelope schema version:** metadata and algorithm layout for decryption.
- **Source data version:** record/object revision preventing overwriting fresh edits.

Never overload `version=2` for all four meanings; errors become nearly impossible to recover and audit.

## 14. Pseudocode: Creating Safe Envelopes

This is **flow pseudocode**, not manual cryptographic implementation guidance. Cryptographic operations must execute via vetted KMS/SDKs/libraries.

~~~text
encryptNewObject(actor, asset, plaintextInTrustedBoundary):
    identity = authenticate(actor)
    metadata = dataCatalog.getVerified(asset)

    if not accessPolicy.allows(identity, metadata, "WRITE", purpose):
        deny("WRITE_NOT_APPROVED")

    if metadata.classification is unknown:
        denyOrRestrictForReview("UNKNOWN_CLASSIFICATION")

    activeKey = keyRegistry.getApprovedKeyForNewEncryption(
        asset = metadata.assetId,
        tenant = metadata.tenantId,
        purpose = purpose
    )

    if activeKey is missing or activeKey.status != ACTIVE:
        failSafely("NO_ACTIVE_ENCRYPTION_KEY")

    aad = canonicalizeTrustedContext(
        metadata.tenantId, metadata.immutableAssetId, ENVELOPE_SCHEMA_V3
    )

    dek = cryptoProvider.generateDataKeyWithApprovedEntropy()
    nonce = cryptoProvider.generateNonceForSuite(dek.suite)
    encrypted = cryptoProvider.aeadEncrypt(
        dek, nonce, aad, plaintextInTrustedBoundary
    )
    wrappedDek = cryptoProvider.wrapDataKeyInKms(dek, activeKey, aad)

    securelyReleasePlaintextKeyMaterial(dek)

    envelope = assembleVersionedEnvelope(
        ciphertext = encrypted.ciphertext,
        authTag = encrypted.tag,
        nonce = nonce,
        wrappedDek = wrappedDek,
        kekRef = activeKey.ref,
        algorithmSuite = encrypted.suite,
        aadContextRef = trustedContextRef,
        schemaVersion = ENVELOPE_SCHEMA_V3
    )

    storeAtomicallyWithAuthorization(envelope, metadata)
    auditMetadataOnly(identity, asset, activeKey.ref, "ENCRYPT_SUCCESS")
    return safeAssetReference()
~~~

**Critical constraints:** never log plaintext/keys, never serialize DEKs into responses, never trust client-supplied contexts, and never assume clearing a variable in a garbage-collected runtime wipes every memory copy. Many KMS/SDKs offer integrated data-key generation and wrapping; choose approaches minimizing plaintext key exposure in applications.

## 15. Pseudocode: Metadata-Driven Decryption, Never Brute-Forcing Keys

~~~text
decryptApprovedObject(actor, objectRef, purpose):
    identity = authenticate(actor)
    object = secureStore.readAuthorizationMetadata(objectRef)

    if object is missing:
        denyWithoutExposingOtherTenant()

    if not policy.allows(
        identity, object.tenant, object.classification,
        purpose, "READ_PLAINTEXT", object.assetId
    ):
        deny("NOT_AUTHORIZED")

    envelope = secureStore.readCiphertextOnly(objectRef)
    validateEnvelopeSchemaAndKeyRef(envelope)

    keyState = keyRegistry.getStatus(envelope.kekRef)
    if not keyState.allowsControlledDecrypt:
        failSafely("KEY_NOT_AVAILABLE_FOR_APPROVED_DECRYPT")

    aad = reconstructTrustedAad(object.assetId, object.tenant, envelope)
    dek = cryptoProvider.unwrapApprovedDek(
        envelope.wrappedDek, envelope.kekRef, aad
    )

    try:
        plaintext = cryptoProvider.aeadDecryptAndAuthenticate(
            dek, envelope.nonce, aad,
            envelope.ciphertext, envelope.authTag
        )
        return minimumApprovedProjectionOrUse(plaintext, purpose)
    finally:
        securelyReleaseKeyMaterialAsProviderSupports(dek)
        auditMetadataOnly(identity, objectRef, envelope.kekRef, "DECRYPT")
~~~

**Never fall back to trying arbitrary keys** if `key_ref` is invalid: that masks metadata corruption, widens attack surface, and can breach tenant isolation. On decryption failures, keep raw ciphertexts, plaintext, and keys out of exception logs.

### 15.1. Why Check Permissions Before Decrypting?

If a user lacks permission to view a document, never decrypt the whole content and hide it in the UI. Enforce **role, record, field, tenant, purpose, and recipient** policies at trusted boundaries; cryptography protects data from parties lacking keys, without expressing all business rules itself.

## 16. Pseudocode: Version-Controlled DEK Rewrapping

~~~text
rewrapEnvelope(rotationJob, objectRef, oldKeyRef, newKeyRef):
    assertAuthorizedRotationExecutor(rotationJob)
    assertApprovedScopeAndTenant(rotationJob, objectRef)

    current = objectStore.readVersionedEncryptedEnvelope(objectRef)

    if current.kekRef == newKeyRef:
        return ALREADY_MIGRATED

    if current.kekRef != oldKeyRef:
        return SKIP_AND_RECONCILE("UNEXPECTED_KEY_VERSION")

    if not current.envelopeSchemaIsVerified:
        return QUARANTINE("UNKNOWN_ENVELOPE")

    if current.assetHasUnresolvedPolicyOrHoldConflict:
        return REVIEW("UNRESOLVED_CONDITIONS")

    wrappedDekV2 = kmsOrTrustedProvider.rewrapDataKey(
        oldWrappedDek = current.wrappedDek,
        sourceKey = oldKeyRef,
        targetKey = newKeyRef,
        trustedEncryptionContext = current.verifiedContext
    )

    proposed = current.withWrappedDekAndKeyRef(
        wrappedDekV2, newKeyRef
    )

    if not verifyCanDecryptInIsolatedApprovedTest(proposed):
        return FAILURE("REWRAP_VERIFICATION_FAILED")

    if not objectStore.compareAndSwap(
        objectRef, expectedObjectVersion = current.version,
        newEnvelope = proposed
    ):
        return RETRY_WITH_CURRENT_STATE

    auditMetadataOnly(rotationJob.id, objectRef, "REWRAPPED")
    return SUCCESS
~~~

KMS-native rewrapping can avoid exposing plaintext DEKs to applications; if SDKs require DEKs inside processes, tighten memory, permission, and logging controls. **Never write a newly wrapped DEK over an old record without verifying**, because context/version bugs can render data unreadable.

### 16.1. Concurrent User Modifications

An object may update from version 41 to 42 while a rewrap job processes V1. If the job blindly overwrites the entire object from version 41 state, it clobbers fresh updates.

Use **compare-and-swap/ETags/conditional writes**, proper transactions, or bounded locking. On conflict, re-read current state and re-check whether rotation is still needed; never blindly retry stale reads.

## 17. Re-Encrypting with a New DEK: When Is It Needed?

Content re-encryption differs from rewrapping and may be needed when:

- The DEK itself was exposed or suspected compromised.
- Legacy cipher modes/algorithms no longer meet policy.
- DEK hierarchy granularity must change to shrink blast radius.
- Key boundaries change and cannot be handled via rewrapping alone.
- Incident assessments mandate swapping DEKs for affected assets.

Controlled sequence:

~~~text
1. Verify asset, scope, owner, and continued retention eligibility.
2. Prepare new key/suite and versioned envelope schema.
3. Read encrypted object and verify integrity under old key.
4. Decrypt inside a trusted processing boundary.
5. Generate new DEK and fresh nonce per new suite.
6. Authenticated encrypt with canonicalized AAD.
7. Wrap new DEK under new KEK, recording complete metadata.
8. Verify decrypting new content and metadata/authorization.
9. Conditional atomic swap matching object/source version.
10. Reconcile legacy copies, snapshots, caches, exports, recipients.
11. Update coverage, audit metadata, and track failed items.
~~~

Never write temporary plaintext to shared disks or logs. Where temp storage is unavoidable, protect and govern its lifecycle per design; prefer streaming/secure memory or platform-native cryptographic operations.

### 17.1. Costs and Operational Impact

Re-encryption can cause:

- Heavy I/O and elevated database/object-store latency.
- Extra object versions when versioning is active.
- New backup/snapshot growth with unclear retention.
- Cache invalidations and ETag changes.
- KMS/API call costs, throttling, and retries.
- Inconsistencies if records mutate concurrently.

Plan batching, throttling, checkpoints, quotas, and backpressure; never convert all tenants simultaneously without rate controls.

## 18. SQL: Inventorying and Tracking Key Version Migrations

Illustrative PostgreSQL metadata schema:

~~~sql
CREATE TABLE encrypted_asset_metadata (
    object_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    asset_type TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    envelope_schema_version INTEGER NOT NULL,
    encryption_suite TEXT NOT NULL,
    kek_ref TEXT NOT NULL,
    rotation_state TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

**Never store plaintext DEKs or full source payloads in the inventory table.** `kek_ref`, `tenant_id`, and `object_id` remain sensitive via linkability and require access control.

### 18.1. Counting Data Dependent on Old Keys

~~~sql
SELECT
    asset_type,
    kek_ref,
    rotation_state,
    COUNT(*) AS object_count
FROM encrypted_asset_metadata
WHERE tenant_id = :verified_tenant_id
GROUP BY asset_type, kek_ref, rotation_state
ORDER BY asset_type, kek_ref, rotation_state;
~~~

This reflects **inventory within governed metadata only**; it does not prove backups, object versions, or vendors migrated if absent from this table.

### 18.2. Selecting Batch Candidates

~~~sql
SELECT object_id, source_version, kek_ref
FROM encrypted_asset_metadata
WHERE tenant_id = :verified_tenant_id
  AND kek_ref = :approved_old_key_ref
  AND rotation_state = 'PENDING'
ORDER BY object_id
LIMIT :approved_batch_limit;
~~~

Parameters must come from verified contexts and policies. During execution, recheck current versions, purposes/retention, and key states; **a SELECT query is not permission to modify data**.

### 18.3. Never Migrate via Blind SQL Updates

~~~sql
-- DO NOT USE: updates metadata only without rewrapping ciphertext.
UPDATE encrypted_asset_metadata
SET kek_ref = 'kms/booking/kek-v2'
WHERE kek_ref = 'kms/booking/kek-v1';
~~~

When wrapped DEKs still use V1, flipping key refs to V2 breaks decryption or systematically corrupts access. **Updating references must follow verified cryptographic operations and atomic updates.**

## 19. Signing Keys, JWTs, and JWKS Rotation

Not every key encrypts stored data. **Asymmetric signing private keys** sign tokens or documents while public keys verify them. Rotating signing keys follows different workflows than DEKs/KEKs.

### 19.1. JWT Signing Key Rollover

Typical workflow:

1. Generate a new key pair using trusted tooling/hardware.
2. Publish the **new public key** to verifiers via trusted channels/JWKS where JWKS is used.
3. Ensure verifiers handle `kid`, algorithm allowlists, and key trust properly.
4. Switch signers to the new private key.
5. Retain the old public key to verify unexpired valid tokens per policy, unless an incident forces early revocation.
6. Once old tokens expire and caches refresh, untrust the old public key.
7. Protect and dispose of the old private key per approved lifecycle.

Example JWT header is metadata only:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "auth-signing-v3"
}
~~~

`kid` is not proof of key trust; verifiers must fetch keys from **trusted issuers/configs**, never arbitrary URLs inside tokens or attacker-chosen algorithms. Never accept `alg=none` or mix incompatible algorithms with key types.

### 19.2. Compromise Alters Rollover Plans

If a private signing key leaks, letting verifiers keep trusting the old public key until tokens expire allows forged tokens to pass. Runbooks must enable rapid revocation/disabling, weighing impacts on valid sessions, token caches, and invalidation mechanisms.

**Routine rollovers prioritize zero downtime; incident rotations prioritize halting ongoing abuse**, with governed decisions and trade-offs.

## 20. TLS Certificates, API Keys, and HMAC Secrets

Other secret material requires distinct workflows:

| Material Type | Rotation Typically Involves | Do Not Confuse |
|---|---|---|
| TLS certificate/private key | Issuing new cert/key pair, deploying, verifying chains/SANs, revoking when needed | New certs do not re-encrypt data at rest |
| API key/client secret | Issuing new secret, updating callers, disabling old secret | New secrets do not rotate KEKs |
| HMAC secret | Rotating keys, versioning to verify legacy data/tokens per policy | Old hashes cannot automatically convert |
| Passwords/DB credentials | Rotating credentials and connection pools | Distinct from encryption key rotation |
| Database TDE master key | DB-specific key management mechanics | Vendors wrap keys differently from app encryption |
| Disk encryption key | Governed at volume/storage layer | Never resolves field/record authorization |
| Application DEK/KEK | Envelopes/re-encrypt/rewrap and dependency maps | Not just swapping endpoints/aliases |

### 20.1. HMAC and Deterministic Fingerprints

When HMAC generates stable identifiers or integrity tags, changing keys changes outputs. Design versioning, controlled legacy verification windows if permitted, and migration paths for dependent data; never compute `HMAC(newKey, oldHmac)` pretending it recovers the original input.

An email HMAC remains a **linkable identifier**, not anonymous data by default. Manage key rotation and lifecycles by purpose, never sharing one secret across unrelated purposes.

## 21. Rotation Specifics When Platforms Manage Encryption

Applications do not manage envelopes for every asset. Platforms carry distinct mechanics:

### 21.1. Database Encryption at Rest

Databases or cloud storage may encrypt at disk/page/snapshot tiers. Rotating a master key often updates only key-wrapping layers without rewriting every row. Verify **exact product mechanics and coverage**.

**At-rest encryption never replaces** column-level authorization, purpose checks, or plaintext safeguards in memory/queries/logs.

### 21.2. Object Storage

Objects may encrypt under keys selected at upload or bucket defaults. When bucket default keys change, **existing objects often retain prior keys**. Check object metadata, versioning, copy/rewrite jobs, and replication.

Rewriting objects to re-encrypt may mint new versions; old versions persist until lifecycle rules purge them. Never declare completion if only latest version metadata changed.

### 21.3. Backups and Snapshots

Backups require recoverability using the key material active when snapshots were taken. Prior to disabling/destroying old keys:

- Identify backup sets and key dependencies.
- Choose controlled retention of legacy keys or justified/supported snapshot migration.
- Test restores inside isolated environments.
- Ensure active permissions/retention/deletions reapply prior to opening service.
- Never copy plaintext DEKs/KEKs into test backups for convenience.

## 22. Rotation and Purpose-Based Data Retention

Records may sit in distinct lifecycle states:

| Data State | Impact on Rotation |
|---|---|
| **ACTIVE** | Protected and decryptable per current purposes/permissions |
| **RETENTION_ONLY** | Still encrypted, yet blocked from marketing/analytics reuse |
| **PENDING_DELETION** | Prioritize valid deletion over wasting work re-encrypting where eligible |
| **LEGAL_HOLD / PRESERVATION** | Must be preserved and recoverable with very narrow permissions |
| **DERIVED/AGGREGATE** | Governed by dedicated keys and retention matching output content |
| **UNKNOWN_OWNER/PURPOSE** | Never destroy keys or widen access; route to review |
| **DELETED_VERIFIED** | Active dependencies cleared, though backup/retained copy checks remain |

### 22.1. Never Waste Rotation on Data Scheduled for Deletion

If a temporary export file exceeded its purpose, **disposing of it per retention** makes more sense than re-encrypting and hoarding it. Conversely, never delete records under unverified obligations/holds. Rotation and lifecycle decisions share inventories yet follow **separate approval workflows**.

### 22.2. Limits of Crypto-Shredding

**Cryptographic erasure** renders data undecryptable by destroying essential key material when zero key or plaintext copies exist and scope aligns exactly. Real-world conditions are strict:

- One key may protect **multiple assets still requiring retention**, barring single-record destruction.
- Key backups, HSM replication, and escrow may persist.
- Plaintext may linger in caches, logs, exports, or vendors.
- Key material or data copied earlier by attackers is untouched by destruction.
- Destruction is **hard/impossible to reverse** and can clash with preservation holds.
- Deleting logical aliases or disabling keys does not destroy key material.

Never claim crypto-shredding is complete without **proper key separation design, inventories, destruction evidence, and copy checks**.

## 23. Key Rotation Across Logs, Caches, Queues, and Exports

Even after the primary database transitions cleanly, key lifecycles span external systems:

| Data Location | Risk | Checks During Rotation |
|---|---|---|
| Application logs | Ciphertexts/secrets/key refs logged improperly | Zero raw keys/plaintext; dedicated log policies |
| Caches | Plaintext or legacy-version ciphertexts persist | TTLs/invalidation and access controls |
| Queues/DLQs | Encrypted messages still rely on old keys | Consumer compatibility, retries, retention |
| CDC/ETL | Events carry unneeded fields or drop key refs | Projections/purposes and schema contracts |
| BI/warehouses | Copies need keys or became plaintext | Lineage, classification, permissions, retention |
| Object versions | Old versions rely on prior keys | Total dependent version count and lifecycles |
| Temporary exports | Copies delivered to recipients | Key ownership, expiry, and deletion/return |
| Vendors/subprocessors | May manage separate keys/material | DSAs, rotation duties, and evidence |
| Staging/test | Misusing production keys | Key isolation and synthetic data first |
| AI/RAG | OCR/chunks/embeddings/prompt caches hold derivatives | Source refs, ACLs, deletion, dedicated encryption |
| Backups | Snapshots retain ciphertext/key dependencies | Restore tests prior to key retirement |

### 23.1. Never Log DEKs or Plaintext into Audits as "Proof"

A rotation audit event can store `job_ref`, `asset_ref`, `old_kek_ref`, `new_kek_ref`, `count`, `policy_version`, `result`, and `verification_status`. Never paste plaintext, raw wrapped keys paired with source data, or new secrets into tickets.

## 24. Vendors, Multi-Region, and Multi-Tenant

### 24.1. Externally Shared Data

A provider may receive:

- Decrypted data via API.
- Files encrypted with the recipient's public key.
- Ciphertext alongside wrapped DEKs and dedicated KMS permissions.
- Aggregated reports lacking identifiers.

Each flow differs in **key ownership, recipient policies, retention, and revocation**. Once a vendor holds plaintext, rotating source keys **does not invalidate their copies**. Enforce minimal sharing and downstream contractual lifecycle controls.

### 24.2. Cross-Region Replication

Never assume a key reference in Region A works in Region B. Regional KMS availability, key replication, IAM, account boundaries, and supported crypto operations must be verified before moving data.

### 24.3. Tenant-Specific Rotation

To shrink per-tenant blast radius, isolate keys or DEK domains per tenant. Evaluate:

- Can objects span multiple tenants or involve legitimate sharing?
- Which tenants can trigger/approve rotation?
- Which users/workloads hold decrypt permissions?
- Are shared analytics aggregates kept isolated from source data?
- How do tenant keys interact with backups and cross-tenant support tools?

**Never select KMS keys from client-supplied tenant IDs while skipping authorization.**

## 25. IAM, Separation of Duties, and Privileged Access Controls

Key rotation alters who can access data. Separate key administration from bulk data reading whenever feasible.

| Role | Permissions to Consider | Should Not Receive by Default |
|---|---|---|
| **Data owner** | Approve assets/purposes and retention impacts | Direct access to key material |
| **Security/key owner** | Policies, rotation plans, reviews, key states | Exporting all plaintext |
| **Key administrator** | Create/govern keys within authority | Decrypting all business records |
| **Application workload** | Scoped business encrypt/decrypt | Disabling/deleting keys |
| **Rotation executor** | Rewrap/re-encrypt per approved manifest | Administering out-of-scope keys |
| **Auditor** | View decision/audit metadata | Receiving key material or raw ciphertext |
| **Incident responder** | Approved temporary investigation rights | Indefinite break-glass access |
| **Backup/DR operator** | Workflow-driven restores | Using backups for BI/marketing |
| **Vendor owner** | Reconcile external key dependencies | Shared KMS admin credentials |

### 25.1. Least Privilege by KMS Operation

Operations like **Encrypt, Decrypt, GenerateDataKey, ReEncrypt, CreateKey, DisableKey, ScheduleKeyDeletion, and UpdatePolicy** (exact names vary by KMS) carry distinct impacts and must be granted strictly as needed.

Specifically, **ScheduleKeyDeletion/Destroy** risks widespread data loss; enforce independent reviewers, dependency lists, alerts, and waiting periods/approvals where supported.

### 25.2. Break-Glass

Emergency access requires:

1. Specific incident justification.
2. Strong identity and narrow scope.
3. Short expiry.
4. Independent auditing and monitoring.
5. Appropriate approval/post-use review.
6. Revocation of sessions/credentials upon closure.
7. Zero bypassing of non-task data restrictions without justification.

Break-glass is governed emergency response, not an everyday operations account.

## 26. Runbook: Planned Key Rotation

**Goal:** transition booking attachment KEKs from V1 to V2 without compromise indicators, keeping reads uninterrupted.

### Phase A — Preparation

1. Confirm owners, purposes, assets, classifications, and retention.
2. Build key inventory and envelope counts per version across inspectable sources/copies.
3. Choose automatic key-material rotation, rewrap, or re-encryption based on **real KMS mechanics**.
4. Verify IAM, encryption contexts, algorithm suites, and key availability.
5. Run synthetic restore/canary tests.
6. Define SLOs for migration failures, latency spikes, and rollback criteria.
7. Approve manifest, change window, and halt conditions.

### Phase B — Switch New Writes

1. Provision new key/version.
2. Deploy multi-version decrypt support.
3. Canary encrypt–decrypt with the new key.
4. Switch writers to the new key via versioned config.
5. Verify **key refs on newly written ciphertexts**, not alias status alone.
6. Monitor failures and latency.

### Phase C — Migrate Legacy Data

1. Pull candidates from approved inventory.
2. Rewrap or re-encrypt in batches.
3. Perform atomic updates matched on source/object versions.
4. Verify DEKs/ciphertexts and metadata via controlled decryption checks.
5. Record checkpoints, counts, errors, and skipped records.
6. Throttle to avoid overloading KMS/storage.
7. Reconcile every asset class in scope.

### Phase D — Retirement

1. Confirm zero **new writes using V1**.
2. Confirm all V1 candidates migrated or hold justified exceptions.
3. Verify object versions, DR/backups, vendors, and offline dependencies.
4. Confirm policies/IAM no longer grant broad V1 decryption.
5. Separate **retiring V1** from **destroying V1 material**.
6. Disable/delete only when conditions pass and separate approval is granted.
7. Monitor post-change and run read/recovery checks per runbook.

**Never mark completion solely because "KMS API calls succeeded."** Verify **actual ciphertexts and real dependencies**.

## 27. Runbook: Suspected Key Compromise

Fundamentally distinct from routine rotation: the system detects anomalous KMS principal usage or key material exfiltrated outside trusted bounds.

### 27.1. Risk-Driven Response Steps

1. **Triage:** determine key type, source, tenant, principal, timeframe, and indicators.
2. **Contain:** restrict involved IAM/credentials/sessions/endpoints; weigh disabling keys against service impact and risk.
3. **Preserve evidence:** secure relevant logs/audit metadata without pasting keys or plaintext into tickets.
4. **Scope impact:** identify ciphertexts, wrapped DEKs, backups, and vendor copies potentially exposed.
5. **Rekey decision:** identify whether only permissions leaked, KEK leaked, DEK leaked, signing key leaked, or secrets leaked.
6. **Migrate:** create new keys, shift new writes, and rewrap/re-encrypt per real exposure.
7. **Revoke:** update permissions, key states, tokens/JWKS, and recipients in scope.
8. **Downstream:** evaluate caches, exports, downloaded files, vendors/subprocessors.
9. **Verify:** check fresh writes, legacy-key dependencies, permissions, and restores.
10. **Legal/security review:** assess obligations and notifications per legal context rather than a generic fixed deadline.
11. **Post-incident:** patch root causes and strengthen monitoring, SoD, and key scopes.

### 27.2. Four Scenarios to Distinguish

| Event | What to Determine? | Caution |
|---|---|---|
| KMS credential exposed | When could the attacker call decrypt? | Revoke principal/credential, audit history and data access |
| KEK material exposed | Which wrapped DEKs and ciphertexts could unwrap? | Rewrapping won't invalidate already-copied material |
| DEK material exposed | Which ciphertexts used that DEK? | Replace DEKs/re-encrypt in scope; copied old data remains exposed |
| Signing private key exposed | Can forged tokens/signatures still verify? | May require immediate revocation without waiting for normal overlap |

### 27.3. Never Promise Rotation "Erases Traces" of Exposure

If attackers read plaintext or captured ciphertexts alongside legacy key material, **no rotation revokes that knowledge or those copies**. Rotation halts ongoing abuse and safeguards future data/writes; incident response still must assess impact and address external exposure.

## 28. Safe Failures and Recovery

| Failure | Signal | Safe Response |
|---|---|---|
| Writers still using old key | V1 ciphertext count keeps growing | Fix writer configs; do not retire V1 |
| Wrong metadata key ref | Decrypt errors spike post-migration | Quarantine/repair by version; never "try all keys" |
| Wrong AAD/encryption context | Authentication failure | Inspect canonical context and schema |
| Record edited mid-batch | CAS/ETag conflict | Re-read current version and retry within scope |
| KMS throttling | Latency/timeouts climb | Exponential backoff, batch throttling |
| KMS unavailable | Encrypt/decrypt failures | Fail safely; never downgrade to plaintext |
| New key missing permissions | Specific workloads fail to decrypt | Validate per-workload IAM/roles; avoid temp wildcards |
| Object storage versioning | V1 versions remain | Inventory all versions and lifecycles |
| Backups depend on V1 | Restores fail when V1 disabled | Halt retirement; test and redesign |
| Stale policy cache | Writers keep using old alias | Invalidate/version configs and verify envelopes |
| Partial re-encryption | Mix of V2 and V1 objects | Bounded dual-read, checkpoints, and reconciliation |
| DLQ holds old ciphertexts | Late retries post-rotation | Version-aware consumer decryption and retention |
| Unconfirmed vendors | Out-of-control external copies | Record open issue; never mark VERIFIED |
| Old key deleted by mistake | Cannot decrypt legacy data | Escalate recovery; never promise guaranteed rollback |
| Restore revives deleted data | Snapshot contains old records | Isolate, reapply deletions/permissions before serving |
| Plaintext logged on errors | Logs hold data/keys | Stop emission, run incident workflow, fix copies/keys |

### 28.1. Code Rollback Differs from Restoring Key Material

If a writer deployment breaks, code can roll back while continuing to **read data by metadata** without necessarily reverting new writes to legacy keys. Once old key material is destroyed, code rollbacks cannot recreate it.

Sound plans specify:

- Which components can roll back.
- Which key states and permissions must stay locked down.
- Whether re-encrypted objects should or can be reverted.
- Conditions for halting changes while preserving safe reads.
- Tested DR/recovery prior to any irreversible actions.

## 29. End-to-End Key Rotation Testing

Testing only `KMS.Encrypt` and `KMS.Decrypt` is insufficient. Test metadata, policies, rollouts, concurrency, copies, and live access paths.

| Test Group | Scenario | Expected Outcome |
|---|---|---|
| **Create new key** | Provision in isolated environment | Proper protection boundary, roles, tags, owners |
| **KMS permissions** | Unapproved workload calls decrypt | Denied |
| **Key admin separation** | Key admin attempts to export business plaintext | Lacks permission automatically |
| **New writes** | Writer creates objects post-switch | Envelopes record new ref/version |
| **Old reads** | Read V1 ciphertext during transition | Succeeds when actor/purpose authorized |
| **Unknown key ref** | Envelope carries unrecognized key ID | Fails closed; never brute-forces other keys |
| **Missing metadata** | Envelope lacks schema/version | Quarantined/reviewed; never guesses |
| **Rewrap** | Wrapped DEK V1 → V2 | Decrypts identically; data ciphertext unchanged |
| **Re-encrypt** | DEK V1 → new DEK | Ciphertext/nonce update per suite; exact plaintext |
| **Wrong AAD** | Alter tenant/asset context | Authentication fails |
| **Nonce handling** | Encrypt numerous objects | Meets suite uniqueness/nonce policy |
| **Tamper detection** | Alter ciphertext/auth tag | Authenticated decryption fails |
| **Duplicate task** | Rotation job re-runs | Idempotent; never corrupts envelopes |
| **Concurrent writes** | User edits same object mid-job | CAS protects newer updates |
| **Interrupted batch** | Halted mid-run | Resumes cleanly from checkpoints with no skips |
| **KMS throttling** | API rate limits hit | Backoff and PARTIAL state handling |
| **KMS outage** | Key service unreachable | Never writes plaintext or bypasses controls |
| **Role revocation** | Actor loses rights while ciphertext remains | Cannot decrypt despite key existing |
| **Cross-tenant** | Tenant A requests B's object | Blocked by authz prior to decryption |
| **Purpose limitation** | Analytics tries decrypting notification data | Denied for invalid purpose |
| **Field minimization** | Support needs summary only | API omits full payload post-decrypt |
| **New field/schema** | Event adds contact field | Not auto-exposed to consumers |
| **Writer drift** | One worker still encrypts with V1 | Detected by metrics/canaries |
| **Reader drift** | Old app version lacks V2 envelope support | Caught in compatibility checks pre-rollout |
| **Object versioning** | Re-encrypt spawns new versions | Old versions inventoried with lifecycles |
| **Database backups** | Restore V1-encrypted snapshot | Restores per approved plan |
| **Key disable test** | Simulate V1 unavailable | Zero required readable assets missed |
| **Key deletion guard** | Unverified dependencies remain | Blocks irreversible destruction |
| **Logs/traces** | Failed rotation using synthetic canary | Zero keys/plaintext in observability |
| **DLQ/retries** | Late message encrypted with V1 | Reads exact version or handles errors safely |
| **Vendor exports** | Recipient holds old copies | Policies and evidence per agreement |
| **Derived data** | Search/OCR/RAG copies follow source | Preserve labels, ACLs, retention, and key scopes |
| **RAG authorization** | Actor queries another tenant's doc | Out-of-scope chunks kept out of prompts |
| **Retention-only** | Data kept solely for obligations | Old purposes not reopened despite decryptability |
| **Deletion** | Object past end-of-life | Copies disposed per policy, not just rotated |
| **Crypto-erase claim** | Key shared across multiple assets | Blast radius and backups checked; blocked if unsafe |
| **Signing rollover** | Verify old/new tokens per plan | Respects overlap window and trusted `kid` |
| **Signing compromise** | Early revocation of compromised key | Rejects forged tokens signed by old key |
| **Clock/time window** | KMS/policy/version shifts near boundary | Consistent behavior per effective state |
| **Rollback** | Revert to prior binary | Never silently writes non-compliant ciphertexts |
| **Audit metadata** | Query rotation history | Shows job/key refs/policy/counts, zero raw DEKs |
| **Partial failures** | DB succeeds, object store fails | Marks PARTIAL with remediation plan |
| **Restore-after-deletion** | Backup holds deleted data/rights | Reapplies deletions/policies before opening service |

### 29.1. Test with Synthetic Data, Never Real Keys

Use fixtures minted in test KMS/accounts, mock canary ciphertexts, and principals mirroring production privileges. Never copy private keys, production credentials, or real customer plaintext into tests. CI outputs must exclude raw plaintext, secrets, or key-bearing exceptions.

### 29.2. Restore Testing Is Mandatory Before Destructive Retirement

A system can run smoothly post-rotation while **failing to restore legacy backups** during disaster recovery. Before destroying old keys, verify restorability for all data still permitted/required to be retained, or validate a verified backup migration path.

## 30. Auditing and Telemetry in Rotation Programs

Audit events record metadata:

~~~json
{
  "event": "key_rotation_batch_verified",
  "job_ref": "rotation-demo-2026-31",
  "asset_class_ref": "booking/attachments",
  "tenant_scope_ref": "approved-tenant-batch",
  "old_key_ref": "kms/booking/kek-v1",
  "new_key_ref": "kms/booking/kek-v2",
  "strategy": "REWRAP",
  "expected_objects": 1500,
  "processed_objects": 1494,
  "failed_objects": 6,
  "verification_state": "PARTIAL",
  "policy_version": 3,
  "event_time": "2026-11-30T09:20:00Z"
}
~~~

This is a **simulated example**, not a real event. Key references, counts, and asset IDs can reveal architecture, needing dedicated read permissions and retention. With 6 failed objects, status is **PARTIAL**, never COMPLETED.

### 30.1. Suggested KPIs/SLOs

| Metric | Meaning |
|---|---|
| Ratio of keys with owner/purpose/asset mapping | Inventory quality |
| Ratio of keys with rotation policies and review states | Lifecycle coverage |
| Count of new encrypts still using legacy keys post-switch | Writer drift |
| Count of envelopes/objects still bound to old versions | Migration backlog |
| Rewrap/re-encryption verification pass rate | Cryptographic migration effectiveness |
| KMS decrypt errors by key version | Catches incompatibility or missing keys |
| Writer config propagation time | Rollout control |
| Count of old keys showing unexplained decrypt usage | Uninventoried roles/consumers |
| Count of keys with broad `decrypt_all` or `delete_key` | Risk of privilege escalation/data loss |
| Ratio of backup restores tested against old key versions | Recoverability |
| Count of keys blocked from retirement due to unknown dependencies | Evidence gaps |
| Key compromise incidents with downstream remediation | Incident-response quality |
| Exports/vendors with unverified key ownership | Sharing risk |
| Plaintext/secret log leaks in tests | Observability hygiene |
| Key destructions lacking approvals/dependency checks | Irreversible data-loss risk |

**Never optimize rotation by counting new keys created.** An organization can rotate thousands of keys while still sharing DB admin credentials and logging plaintext—leaving core risks untouched.

## 31. Change Governance: When Must Designs Be Re-Reviewed?

- Adding CONFIDENTIAL/SECRET datasets or new sensitive categories.
- Changing algorithms, AAD, envelope formats, or KMS providers.
- Adding tenants/regions or changing key-separation strategies.
- Adding service accounts, vendors/subprocessors, or recipients.
- Shifting pipelines from plaintext to encrypt-at-rest.
- Creating new search indexes/RAG corpora or exports.
- Changing retention, legal holds, or backup/object versioning.
- Introducing BYOK/HYOK/imported key material.
- Detecting overly broad `Decrypt` or `ScheduleKeyDeletion` privileges.
- Experiencing key misuse, credential compromise, or data exfiltration.
- Deploying SDK/DB/KMS upgrades that change rotation semantics.
- Planning data retirements or backup/DR policy shifts.

Each change requires **owners, impact assessments, versioning, test cases, approvals, and rollback/recovery criteria**. Specifically, key format or character migrations can break legacy clients/mobile apps/workers—manage compatibility carefully.

## 32. Common Mistakes

1. **Swapping an alias and claiming all data re-encrypted.** Aliases never magically rewrite existing ciphertexts.
2. **Confusing rewrap with re-encrypt.** Rewrapping preserves the DEK and data ciphertext by design.
3. **Suspecting DEK compromise yet rotating only the KEK.** Ciphertexts under the old DEK remain exposed.
4. **Believing rotation erases data attackers already grabbed.** Cannot recall exfiltrated copies.
5. **Disabling old keys while backups still need recovery.**
6. **Destroying key material without mapping blast radius and legal holds.**
7. **Storing plaintext DEKs or KEKs in configs, logs, tickets, Git, or CI artifacts.**
8. **Encrypting disks while APIs return cross-tenant data.**
9. **Using encryption to justify retaining expired data.**
10. **Letting all services share one KMS principal decrypting every tenant.**
11. **Reusing one key across unrelated purposes without separation/assessment.**
12. **Omitting key IDs/versions and algorithms from envelopes.**
13. **Editing key references without rewrapping wrapped DEKs.**
14. **Looping over all keys on decrypt errors**, hiding metadata corruption.
15. **Ignoring authentication tags or AAD mismatches.**
16. **Reusing nonces under the same key in uniqueness-critical modes.**
17. **Leaving temporary plaintext unprotected in temp files during re-encryption.**
18. **Skipping CAS/ETags**, causing migrations to overwrite newer user edits.
19. **Lacking idempotency/checkpoints**, leaving partial inconsistent states on retries.
20. **Ignoring KMS quotas and rate limits** before rollout.
21. **Assuming KMS automatic rotation behaves identically across all products.**
22. **Checking only current object versions** while missing older versions.
23. **Ignoring queues/DLQs**, leaving consumers unable to decode older messages.
24. **Lacking vendor/export key mappings**, breaking reconciliation.
25. **Keeping compromised signing keys trusted** without evaluating forged tokens.
26. **Confusing API key rotation with cryptographic key rotation.**
27. **Blindly trusting JWKS `kid` values** without verifying trusted issuers and algorithms.
28. **Testing only fresh encrypts** without testing legacy/backup decryption.
29. **Misusing retention-only data**, confusing decryptability with permission to reuse.
30. **Forgetting OCR, embeddings, and AI outputs**, breaking lineage and permissions.
31. **Claiming crypto-erasure solely from deleting aliases or disabling keys.**
32. **Skipping revocation tests**, leaving legacy roles able to decrypt.
33. **Marking rotation COMPLETE when failed objects remain.**
34. **Skipping rollback/recovery plans** prior to irreversible steps.
35. **Creating indefinite security exceptions** keeping old-key decrypt rights alive.
36. **Measuring success by rotated key counts** instead of coverage, permissions, and recoverability.

## 33. Practical Exercise: Key Rotation for a Booking Platform

**Context:** A platform uses Spring Boot APIs, PostgreSQL, Redis, a message broker, object storage, BI, logs/traces, backups, a notification vendor, and a RAG chatbot. Data is classified as PUBLIC/INTERNAL/CONFIDENTIAL/SECRET with categories, purposes, recipients, and retention.

Current state:

- Contact data is app-encrypted with DEKs and KMS KEK V1.
- PDF/image attachments use envelope encryption in object storage.
- Periodic backups hold ciphertexts from months ago.
- Some workers run older SDKs recognizing only key ref V1.
- Vendors received exports protected by dedicated keys or mechanisms.
- Search index holds OCR/chunks derived from attachments.
- One key admin holds both key management and data decryption permissions.
- Security asks to replace KEK V1 with V2; no initial compromise evidence.
- Some records reached end-of-purpose pending deletion; another subset holds active legal holds.
- During a drill, 2% of object rewraps fail due to AAD metadata, and one worker keeps encrypting with V1.

### Task 1 — Concepts and Key Model

Draw the Root/KEK/DEK tree and encrypted envelopes. Explain differences among switching `current_encrypt_key`, rewrapping DEKs, and re-encrypting data with new DEKs. State why V1 must not be destroyed immediately.

### Task 2 — Inventory

Build a table listing `key_ref`, owner, purpose, classification, algorithm suite, region, allowed principals, dependent assets, backup refs, state, and policy version. Flag copies lacking sufficient evidence.

### Task 3 — Rotation Policy

Author YAML covering `key_group`, `rotation_strategy`, `new_writes`, `migration`, `read_old`, `retirement_conditions`, `approvals`, `retention_checks`, and `audit`. Avoid inventing universal legal deadlines.

### Task 4 — Write and Read Flows

Write pseudocode creating envelopes storing key refs, nonces, AAD, wrapped DEKs, ciphertexts, and tags, plus decryption flows checking identity/purpose/records before calling KMS.

### Task 5 — Safe Migration

Design V1→V2 batch rewrapping with compare-and-swap, checkpoints, idempotency, KMS throttling, verification, and PARTIAL error states. Explain how to handle the worker still encrypting under V1.

### Task 6 — When Must You Re-Encrypt?

Simulate discovering one tenant's DEK leaked. Explain why rewrapping under KEK V2 is insufficient; scope re-encryption, trace potentially grabbed ciphertexts, and detail incident response.

### Task 7 — Backups and Data Retention

Identify backups still tied to V1 and recovery protections. Separate ACTIVE, RETENTION_ONLY, PENDING_DELETION, and LEGAL_HOLD objects. Explain why rotation cannot justify indefinite data retention.

### Task 8 — Derived Data and Vendors

Map lineage from primary → object versions → queues → logs → BI/exports → vendors → OCR/chunks/indexes → backups. For each hop, define key ownership, authorization, retention, and tracked evidence.

### Task 9 — IAM and SoD

Separate roles for application, key admin, rotation executor, auditor, incident responder, and backup operator. Split create/rotate/decrypt/schedule-deletion rights; propose scoped JIT and break-glass access.

### Task 10 — JWT/TLS Comparison

Design a JWT signing key rollover with `kid`, trusted JWKS, overlap windows, and compromise revocation. Explain why it differs from rotating at-rest KEKs.

### Task 11 — Test Suite

Write at least **15 tests** covering writer drift, V1 reads, V2 writes, wrong AAD, tampering, unknown key refs, data races, CAS, KMS outages/throttling, backup restores, RAG ACLs, vendors, log canaries, retirement guards, and compromise.

### Task 12 — Incidents and KPIs

Write runbooks for the 2% rewrap failures, un-updated V1 worker, and a V1 disable attempt breaking backup restores. Include halt criteria, safe read restoration, dependency verification, and KPIs covering coverage, key usage, decrypt errors, and old-key backlogs.

### Solution Guidance

- **Key refs, wrapped DEKs, and data ciphertexts are distinct layers**—never just edit refs.
- Rewrap suits rotating KEKs while keeping DEKs, yet **exposed DEKs** require evaluating re-encryption with new DEKs.
- **V2 new writes + bounded dual-read + migration + verification + retirement reviews** form a reliable routine rotation pattern.
- Never disable/destroy V1 while unverified dependencies remain across backups, object versions, or recipients.
- Never log plaintext/keys or grant `decrypt_all` to rush error resolution.
- Encryption never replaces authorization, purpose minimization, or deletion.
- Lacking complete evidence, record **PARTIAL/PENDING_REVIEW**, never COMPLIANT.

## 34. Key Rotation Acceptance Checklist

- [ ] Keys hold owners, purposes, scopes, classifications, and policy versions.
- [ ] Clearly separated KEKs, DEKs, signing keys, HMAC secrets, and TLS credentials.
- [ ] Rotation schedules/triggers reflect verified risks and requirements.
- [ ] Product-specific KMS automatic/manual rotation semantics verified.
- [ ] Key dependency map covers primaries, replicas, object versions, vendors, and backups.
- [ ] Rewrap/re-encrypt strategies matched properly without conflating operations.
- [ ] New writes use new keys per actual encryption metadata.
- [ ] Readers select keys using verified envelope metadata and authorized scopes.
- [ ] Separate versioning maintained for keys, schemas, sources, and policies.
- [ ] AEAD, nonces, and AAD obey trusted suites/libraries.
- [ ] Zero DEKs/KEKs/plaintext leaked into source, CI, logs, traces, or incident artifacts.
- [ ] Least-privilege IAM separates key admins, executors, applications, and auditors.
- [ ] Actor, tenant, purpose, field, record, and recipient checked prior to decryption/sharing.
- [ ] Migrations implement dry-runs, batching, CAS/conditional writes, idempotency, and checkpoints.
- [ ] Tests cover old-read/new-write, tampering, AAD, schema drift, and KMS outages.
- [ ] KMS throttling, latency, and costs monitored during transitions.
- [ ] Object versions, queues/DLQs, caches, ETL, vendors, and derived data evaluated.
- [ ] Retention and legal holds verified; never destroy keys losing preserved data.
- [ ] Backup/restores tested with dependent legacy key versions prior to retirement.
- [ ] Signing/JWT/TLS/HMAC follow key-type-specific workflows.
- [ ] Incident rotations separated from routine schedules with triage/containment.
- [ ] Permissions/credentials remediated on signs of key compromise.
- [ ] Key retirement/destruction requires approvals, dependency checks, and separate evidence.
- [ ] PARTIAL/UNKNOWN dependencies never counted as VERIFIED.
- [ ] Audits retain metadata only without copying key material or raw payloads.
- [ ] Plans handle code rollbacks given key destruction cannot roll back.
- [ ] Monitoring catches old-key writer drift and unexplained decrypt usage.
- [ ] Post-rotation, minimization, deletion, classification, and access control remain enforced.

**Key takeaway:** *Key rotation* is **the verifiable governance of transitioning from old keys/key material to new ones and managing dependencies**. Changing an alias or toggling automatic rotation **does not mean all data was re-encrypted**. Distinguish **KEK rewrapping** from **DEK/data re-encryption**, maintain versioned envelope metadata, enforce controlled **old-read/new-write**, verify permissions before decrypting, and validate copies/backups before retiring keys. Once a key leaks, rotation cannot recall copied or viewed data. Encryption and key lifecycles must operate alongside **classification, processing purposes, sharing limits, retention, deletion, and end-to-end verification**, never replacing those controls.
