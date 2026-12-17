# Encryption at Rest: Protecting Stored Data and Designing a Secure Key Lifecycle

## 1. What Problem Does Encryption at Rest Solve?

In a SaaS system, data does not exist solely when a user views a screen or when an API handles a request. Data also persists across **databases, files, block volumes, object storage, snapshots, backups, caches, logs, search indexes, message queues, exports, and operator workstations**. These copies can outlive the original request by years.

**Encryption at rest** transforms data into an encrypted representation before or at a storage layer so that an adversary lacking the necessary keys or decryption capability cannot read plaintext merely by obtaining a copy of the encrypted storage.

For example, a company uses encrypted disks to store its customer database. If a physical drive or volume snapshot is stolen, its contents cannot be read directly **provided the key is not stored alongside it and the encryption mechanism is operated properly**. However, if an attacker gains permission to run queries through an application that is already authorized to read the data and automatically receives the key, **disk encryption may not stop them from obtaining plaintext**.

This is a crucial boundary: **encryption at rest mitigates data exposure from storage media, copies, or isolated key-access domains; it does not replace authentication, authorization, isolation, auditing, TLS, or runtime application security**.

This lesson, **"Encryption at Rest,"** belongs to the **Data protection** chapter in the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). The module's goal is to apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify trust boundaries, reduce attack surface, and evaluate architectures prior to deployment.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify the **assets, copies, and actors** that encryption at rest must protect against.
2. Distinguish **full-disk/block encryption, TDE, file/object encryption, application/field-level encryption**, and backup encryption.
3. Design **envelope encryption** with **DEKs, KEKs, and KMS**, scoped by service/tenant/resource under least privilege.
4. Select encryption mechanisms providing both **confidentiality and integrity**, avoiding custom cryptography, nonce reuse, or unauthenticated data.
5. Describe the **key lifecycle**: provisioning, distribution, usage, rotation, revocation, key loss, backup, restore, and crypto-shredding.
6. Author **invariants, threat scenarios, negative tests, and operational plans** before deploying sensitive-data storage features to production.

## 2. Which State Is "At Rest" in a Data Flow?

Data traverses multiple states and trust domains:

~~~mermaid
flowchart LR
    U["User / client"] --> TLS["HTTPS / TLS"]
    TLS --> API["Application memory"]
    API --> DB[("Database")]
    API --> OBJ[("Object storage")]
    API --> Q[("Job queue")]
    DB --> SNAP[("Snapshot / backup")]
    OBJ --> REP[("Replica / archive")]
    API --> LOG[("Logs / traces")]
    DB --> IDX[("Search index / cache")]
~~~

Concepts to distinguish:

| State | Examples | Primary Controls |
|---|---|---|
| **Data in transit** | Browser → API, API → database, service → KMS | TLS/mTLS and endpoint identity verification; does not replace encryption at rest |
| **Data in use** | Plaintext decrypted in RAM for application processing | Process isolation, least privilege, memory/secret handling, and runtime security |
| **Data at rest** | Database files, objects, SSDs, snapshots, persisted caches | Storage- or application-layer encryption, key management, and access controls |
| **Data derived** | Search indexes, previews, reports, logs, model features | Independent protection, scope, and lifecycle evaluation; may contain or reveal source info |

**Never equate "the database is encrypted" with "every copy of the data is encrypted."** For instance, an app may enable volume encryption while exporting CSVs to unencrypted workstations or logging plaintext. That flow creates a copy outside the original protection boundary.

### 2.1. Runtime Reads May Still Yield Plaintext

Many storage engines automatically decrypt when an authorized application reads a file, block, or row. While convenient operationally, this means:

- SQL injection or BOLA can read data after the storage layer decrypts it.
- A DB account with table read permissions can receive plaintext if only TDE is used.
- A workload authorized to call KMS decrypt and read ciphertext can reconstruct plaintext.
- A log recording decrypted values is unprotected by database encryption.

Therefore, ask **which layer the attacker controls**, not merely "is AES turned on?".

## 3. Threat Model: Protecting Against Whom, and What Could Be Lost?

Encryption must align with **assets, storage locations, attacker capabilities, and key boundaries**.

| Scenario | Can Encryption at Rest Help? | Conditions and Limitations |
|---|---|---|
| Physical disk or SSD stolen from facility | Yes, if data and keys are not taken together | Boot/unlock secrets and recovery keys must be protected |
| Object/volume snapshot read without authorization | Yes, if ciphertext lacks decryption permissions | Provider policies, KMS grants, and snapshot sharing still require checks |
| Backup copied out of vault | Yes, if backup is encrypted with appropriately separated keys | Backup catalogs, metadata, retention, and restore credentials still matter |
| User A exploits BOLA via API to read tenant B | Does not block on its own | Server may still return plaintext; requires object-level authorization |
| DBA queries table when only TDE is enabled | Usually cannot block plaintext queries | Requires privilege/key separation and field-level encryption if demanded by threat model |
| Ransomware runs under account with write/delete permissions | Encryption alone does not solve | Immutable backups, versioning, IAM, isolation, and recovery |
| Compromised workload holds both ciphertext and `kms:Decrypt` | May not prevent decryption | Restrict KMS context, IAM, network, and workload scope |
| Attacker modifies ciphertext | AEAD can detect tampering if properly implemented | Must handle verification failures and prevent replay/swaps |
| Key deleted or irrecoverable | Data may be permanently lost | Key backup/recovery and runbooks are mandatory |
| Metadata: filename, size, access frequency | Content encryption may not hide metadata | Assess traffic analysis, listing permissions, and data minimization |

### 3.1. Separating Security Objectives

- **Confidentiality:** Encrypted data must not be decrypted without proper authorization and keys.
- **Integrity:** Unauthorized modifications or swaps across tenants/resources must not go undetected.
- **Availability:** Maintain recovery plans for keys and data across hardware failures, KMS outages, or botched rotations.
- **Accountability:** Track who operates keys, storage configs, exports, restores, or authorized decryptions.
- **Isolation:** One compromised service or tenant must not automatically decrypt all tenants.

Encryption fulfills only part of these objectives; integrity and availability require complementary design.

### 3.2. Design Questions Before Choosing an Algorithm

1. Which data needs protection, and how is it classified?
2. Which copies exist: source, replicas, temp files, exports, backups, staging, logs?
3. Who can read ciphertext, who can use keys, and who can **modify KMS policies**?
4. Is key separation required per tenant, field, environment, or region?
5. How must search, sorting, aggregation, backup, and restore work on encrypted data?
6. When a user/tenant loses access, deletes data, or loses a key, what happens?
7. Is availability loss due to KMS/crypto failure acceptable?
8. What evidence proves encryption and key policies **are actually enforced at runtime**?

## 4. Encryption-at-Rest Layers and Protection Scope

### 4.1. Full-Disk Encryption (FDE) or Block/Volume Encryption

Encryption at the disk, block-device, or managed-volume layer is generally transparent to databases and applications.

**Benefits:** Protects raw data on physical devices or volume snapshots under specific conditions; relatively uniform across many files.

**Limitations:** Once a volume is mounted and decrypted for the OS, authorized processes/DBs can read plaintext. FDE has no awareness of tenants, business roles, or sensitive columns.

### 4.2. Transparent Data Encryption (TDE)

TDE encrypts data at the database engine/storage layer, typically covering datafiles and certain storage artifacts depending on DB capabilities.

**Benefits:** Mitigates direct reading of raw DB files or snapshots in some threat models, with minimal changes to application queries.

**Limitations:** Queries accepted by the DB typically still return plaintext; **does not replace Row-Level Security, tenant filters, or SELECT permissions**. Logs, temp storage, backups, and replicas must be verified separately by product/version.

### 4.3. File / Object Storage Encryption

Object storage may support **server-side encryption** using service-managed or customer-managed keys, or **client-side encryption** prior to upload.

**Considerations:** Who may decrypt, whether key policies allow multiple workloads, how versions/replicas/lifecycles hold ciphertext, and whether download URLs cause the service to decrypt on recipients' behalf.

An "encrypted" bucket with a public object ACL can still serve **decrypted contents** via the storage API to anyone if the provider auto-decrypts. Thus, **encryption and object authorization are independent**.

### 4.4. Application-Level / Field-Level Encryption

The application encrypts specific fields **before writing them to a database or message store**.

**Benefits:** Can keep data as ciphertext even from users who can read storage/DB but lack key permissions; supports separation of duties by business function.

**Limitations:** Increases complexity for key management, querying, indexing, migrations, rotation, data models, incident response, and availability; plaintext still appears in services permitted to decrypt.

### 4.5. Database / Record / Client-Side Envelope Encryption

A common pattern uses a **Data Encryption Key (DEK)** to encrypt a record/file, and a **Key Encryption Key (KEK)** to wrap the DEK. The KEK may be managed by a **KMS/HSM** or dedicated key service.

This avoids placing root keys in data stores and decouples data-key lifecycles from wrapping-key lifecycles.

### 4.6. Summary Comparison

| Layer | Mitigates Loss of Storage Copies | Separates from DB Query Users | App Impact | Primary Control Points |
|---|---|---|---|---|
| FDE / volume | Usually yes | Negligible once mounted | Low | Unlock keys, devices/snapshots, IAM |
| TDE | Yes within DB engine scope | Usually no | Low–medium | DB roles, TDE keys, backup coverage |
| Object server-side | Yes when ciphertext/keys are properly separated | N/A for SQL; object API may auto-decrypt | Low–medium | Bucket policies, KMS keys, grants |
| Object client-side | Yes | Can isolate from storage admins | Medium–high | App/service keys, metadata, downloads |
| Field-level | Yes for selected fields | Possible if DB lacks keys and auto-decryption | High | Decryption policy, schema, AEAD/AAD, KMS |
| Backup-level | Yes for backup copies | Depends on where decrypt/restore occurs | Medium | Backup keys, restore authorization, retention |

**No single layer is "best for all cases."** **Defense in depth** can combine volume/TDE to protect filesystem files with field-level encryption for columns that DBAs must not view in plaintext.

## 5. The Key's Trust Boundary Determines Effectiveness

Encrypting data while storing the key next to the ciphertext under identical access permissions severely weakens protection.

~~~mermaid
flowchart LR
    APP["Authorized application workload"] --> POLICY["Business authorization"]
    POLICY --> DB[("Encrypted records / wrapped DEKs")]
    APP --> KMS["KMS: use KEK / decrypt wrapped DEK"]
    DB --> APP
    KMS --> APP
    APP --> USER["Allowed response fields"]
    OPS["Storage administrator"] --> DB
    OPS -. "No decrypt authority by design" .-> KMS
~~~

The diagram illustrates the **goal of privilege separation**: someone authorized to read ciphertext from storage **does not automatically hold KMS decrypt rights**. In practice, IAM policies, key grants, resource contexts, and credential rotation must enforce this separation.

### 5.1. Three Distinct Privilege Categories

| Permission | Example Subjects | Risk |
|---|---|---|
| **Read ciphertext** | Backup operators, storage services | Exposed data may remain unreadable if keys are isolated |
| **Use key to decrypt** | Specific workloads granted KMS access | If ciphertext is also obtained, workload can decrypt within granted scope |
| **Administer keys/policies** | Security/KMS administrators | Can alter grants, disable/delete keys, or expand access scope |

These permissions should be separated when required by the threat model. **Key policy administrators** can introduce risk by granting themselves access, necessitating appropriate separation of duties, approvals, and auditing.

### 5.2. Least Privilege in KMS Operations

For example, a service that only encrypts events does not need all of `Encrypt`, `Decrypt`, `GenerateDataKey`, `CreateKey`, `ScheduleKeyDeletion`, and `PutKeyPolicy`. Grant permissions per flow:

- Producers that only encrypt can be granted **encryption-only** permissions if supported by the architecture/library.
- Consumers authorized to decrypt need **decrypt only within the required scope**.
- Backup/restore roles need permissions scoped to backup keys, not all system keys.
- Creating, altering policies, disabling, or deleting keys belongs to a separate control plane.

Never put `kms:*` on every service account "to avoid rotation errors."

### 5.3. Encryption Context Is Not Self-Proving Authorization

Some KMS platforms support **encryption context** (additional authenticated data cryptographically bound and/or checked in policy). A context string like `tenant_id=A` helps distinguish objects **if both KMS policy and the application enforce trustworthy context sources**.

**Warning:** If a client can pass `tenant_id=B` and the workload is authorized to decrypt across all contexts, adding context to the request does not protect tenant B. You need **authoritative server-side ownership, real IAM conditions, and object-level authorization**.

## 6. Envelope Encryption: DEK, KEK, and KMS

A **DEK** is the key encrypting a specific payload. A **KEK** protects the DEK; a KMS typically holds authority over the KEK and/or performs wrap/unwrap/`GenerateDataKey` operations via controlled APIs.

~~~mermaid
sequenceDiagram
    participant A as Authorized application
    participant K as KMS / key service
    participant D as Encrypted data store
    A->>A: Verify actor/action/resource
    A->>K: GenerateDataKey(key ref, context)
    K-->>A: Plaintext DEK + encrypted/wrapped DEK
    A->>A: AEAD encrypt plaintext with DEK + nonce + AAD
    A->>D: Store ciphertext, nonce, tag, wrapped DEK, metadata
    Note over A: Clear plaintext DEK when no longer needed where feasible
    A->>D: Read ciphertext envelope
    D-->>A: Encrypted payload + wrapped DEK + metadata
    A->>K: Unwrap/decrypt DEK with authorized context
    K-->>A: Plaintext DEK
    A->>A: AEAD verify+decrypt under correct AAD
~~~

### 6.1. Why Not Encrypt Every Record Directly with a KMS API?

KMS services often impose payload size limits, latency, throughput caps, and costs; envelope encryption enables **encrypting bulk data locally at the application/storage tier** with a DEK while using the KMS to protect those keys.

There is no universal "one DEK per row" rule for all products. You may use per-record, per-object, per-batch, or per-tenant DEKs, each trading off blast radius, nonce management, rotation, and cost.

### 6.2. Components of an Envelope

~~~text
EncryptedRecordEnvelope {
  format_version
  algorithm_id
  key_reference / KEK version
  wrapped_dek
  nonce / IV
  ciphertext
  authentication_tag
  aad_context_version
  permitted non-secret metadata
}
~~~

**This is a structural pattern**, not a standardized wire format. Never let unauthenticated metadata drive dangerous behavior. If algorithm or version fields are not bound into integrity verification, attackers may attempt **algorithm confusion or metadata swapping** in weak designs.

### 6.3. Constructing Purposeful AAD

**Associated Authenticated Data (AAD)** is integrity-verified alongside ciphertext in **AEAD**, though **not itself encrypted**. For example, bind:

~~~text
AAD = canonical_encode(
  application_id,
  data_type,
  tenant_id,
  immutable_record_id,
  schema_version,
  key_purpose
)
~~~

If ciphertext from tenant A is swapped into record B, the mismatched AAD causes AEAD verification to fail—**provided** the system uses trusted context, unambiguous encoding, and never skips verification.

**Note on ownership transfers:** If `tenant_id` or `resource_id` inside AAD changes under a legitimate transfer workflow, design a **verified re-encrypt/rebind and migration process**. Never alter external metadata and expect decryption to succeed.

## 7. Encryption Must Provide Both Confidentiality and Integrity

Not every encryption mode prevents ciphertext tampering. For most application data, **Authenticated Encryption with Associated Data (AEAD)** is the appropriate choice when using vetted libraries.

### 7.1. Algorithms and Modes

Common choices include **AES-GCM** or **ChaCha20-Poly1305** where supported by the platform/library. They provide authenticated encryption when keys, nonces, and APIs are used properly.

Critical conditions:

- Keys must be generated using a **cryptographically secure random source** or suitable KMS—never use a human password directly as an AES key.
- With **AES-GCM**, strictly avoid **nonce reuse under the same key**; nonce generation strategy must account for throughput and distributed concurrency.
- With ChaCha20-Poly1305, also obey nonce-uniqueness constraints for the specific API.
- **Never ignore the authentication tag**, and never return plaintext if verification fails.
- AAD must be canonically encoded and derived from authoritative sources.
- Never roll custom encryption algorithms or modes instead of trusted crypto libraries.
- Choose key lengths and modes per library and current standards; never use unauthenticated CBC/CTR assuming ciphertext cannot be altered.

### 7.2. What Is a Nonce / IV?

A **nonce** or IV (depending on the algorithm) is an input value enabling different messages to be encrypted safely under the same key. It is **typically not secret**, yet its generation/counting rules and uniqueness are vital.

For instance, with AES-GCM, a common approach uses a 96-bit nonce from a CSPRNG **within analyzed message-per-key limits**, or a stateful unique nonce allocator. Under high volume/concurrency, collision probability or coordination bugs across multiple writers must be rigorously evaluated.

Never use low-resolution timestamps, user IDs, or in-memory counters that reset on restart as nonces without proving uniqueness.

### 7.3. AEAD Alone Does Not Prevent Whole-Record Rollback

An attacker can replace current ciphertext with **older ciphertext carrying a valid tag** under the same context. AEAD guarantees ciphertext integrity relative to its key/AAD, **not freshness or ordering**.

Add:

- Authoritative revisions/versions checked on reads and writes.
- Append-only audits or appropriately protected counters/ledgers.
- Conditional writes/transactions and workflow state checks.
- Anti-replay policies for events and backup restores.

### 7.4. Never Treat Ciphertext as "Anonymous"

Anyone with the key can decrypt contents; metadata, sizes, access frequencies, or correlations between ciphertexts can also leak information. Encryption is a security control—**it does not erase personal-data status or retention obligations**.

## 8. Pseudocode Example: Tenant-Bound Field Encryption

A service needs to protect `bank_account_number` even against operators permitted to read database copies. The encryption API is encapsulated in a domain service rather than letting controllers pick keys and AAD arbitrarily.

### 8.1. Design Approach

~~~python
# PSEUDOCODE: KMS/AEAD APIs here are illustrative interfaces,
# not production-ready cryptographic code.

def encrypt_bank_account(actor, tenant_id, record_id, account_number):
    resource = repository.find_authoritative_record(
        tenant_id=tenant_id,
        record_id=record_id,
    )
    require_permission(actor, "bank_account:write", resource)
    validate_bank_account_format(account_number)

    key_ref = key_registry.for_tenant_and_purpose(
        resource.tenant_id, purpose="bank-account"
    )
    dek_plain, dek_wrapped = kms.generate_data_key(
        key_ref=key_ref,
        context={"tenant": resource.tenant_id, "purpose": "bank-account"},
    )
    try:
        aad = canonical_aad(
            app="payments",
            purpose="bank-account",
            tenant=resource.tenant_id,
            record=resource.id,
            schema_version=3,
        )
        nonce = crypto.secure_unique_nonce_for_key(dek_plain)
        ciphertext, auth_tag = aead.encrypt(
            key=dek_plain,
            nonce=nonce,
            plaintext=account_number,
            aad=aad,
        )
        repository.save_encrypted_bank_account(
            record_id=resource.id,
            tenant_id=resource.tenant_id,
            expected_version=resource.version,
            key_ref=key_ref,
            wrapped_dek=dek_wrapped,
            nonce=nonce,
            ciphertext=ciphertext,
            tag=auth_tag,
            aad_schema=3,
        )
    finally:
        crypto.clear_key_material_best_effort(dek_plain)
~~~

**Example limitations:** Most managed-language runtimes do not guarantee wiping plaintext/keys from every copy in memory. `clear_key_material_best_effort` expresses intent to shrink lifetime, not a guarantee of clean RAM. Production implementations must use real KMS and AEAD APIs, handle transactions/errors, guarantee nonce uniqueness, and prevent exposing data keys in logs or crash dumps.

### 8.2. Authorized Decryption

~~~python
def read_bank_account(actor, tenant_id, record_id):
    record = repository.find_authoritative_record(
        tenant_id=tenant_id,
        record_id=record_id,
    )
    if record is None:
        raise NotFound()
    require_permission(actor, "bank_account:read_secret", record)

    aad = canonical_aad(
        app="payments",
        purpose="bank-account",
        tenant=record.tenant_id,
        record=record.id,
        schema_version=record.aad_schema,
    )
    dek = kms.unwrap_data_key(
        key_ref=record.key_ref,
        wrapped_dek=record.wrapped_dek,
        context={"tenant": record.tenant_id, "purpose": "bank-account"},
    )
    try:
        plaintext = aead.decrypt_and_verify(
            key=dek,
            nonce=record.nonce,
            ciphertext=record.ciphertext,
            tag=record.tag,
            aad=aad,
        )
        return expose_minimum_fields_for_purpose(plaintext, actor)
    finally:
        crypto.clear_key_material_best_effort(dek)
~~~

**Important:** This example illustrates **boundary ordering**. Never rely on a client-supplied `key_ref` to choose a record's key. If optimizing KMS throughput with DEK caching, evaluate **TTL, scope, revocation responsiveness, memory exposure, and blast radius**.

### 8.3. When Data Fails to Decrypt

If the tag is invalid or context mismatches:

1. **Never return guessed plaintext** or fall back to an unauthenticated encryption mode.
2. Never fall back to a broader "global" key.
3. Return a controlled error and record sufficient audit metadata for investigation without logging excessive sensitive ciphertext or secrets.
4. Preserve evidence to distinguish data corruption, key issues, migration bugs, or tampering.
5. Never delete original data or overwrite it with empty values without a clear remediation workflow.

## 9. Key Management: Lifecycle Matters More Than Picking a Library

Keys can be created, copied, cached, rotated, or deleted across environments. Strong algorithms still fail if keys sit in source code or are shared across too many services.

### 9.1. Key Lifecycle

~~~mermaid
flowchart LR
    G["Generate / provision"] --> A["Authorize & activate"]
    A --> U["Use: encrypt/decrypt"]
    U --> R["Rotate / rewrap / reencrypt"]
    R --> U
    U --> D["Disable / revoke"]
    D --> AR["Retain for recovery or archive"]
    AR --> X["Destroy after authorized retention decision"]
~~~

**Note:** "Disable key" and "destroy key" are not synonymous; a disabled key can be re-enabled per policy, whereas genuine key destruction can render data permanently undecryptable.

### 9.2. Key Provisioning

- Use a trusted **KMS/HSM or CSPRNG**; define ownership and key purpose.
- Never hardcode AES keys, IVs, or master secrets in repositories.
- Never derive keys directly from emails, tenant IDs, or passwords without a KDF designed for that use case.
- Separate keys across **dev/test/staging/prod** and across distinct risk profiles.
- Manage aliases/references and versions; never treat a mutable alias as an immutable key version.
- Define who may create keys and who may modify key policies.

### 9.3. Key Storage and Usage

- KMS key material must stay protected within the key management system's boundary.
- Plaintext DEKs should reside only in authorized processes and **for the minimum required duration**.
- Never serialize plaintext DEKs into databases, queues, logs, or crash reports.
- Storing a **wrapped DEK** alongside the record is appropriate when KEKs cannot be used by entities holding only ciphertext.
- Protect secrets/configs, KMS connections, and workload credentials.
- Audit key-management operations and sensitive key usage as far as feasible.

### 9.4. Rotation

At least two distinct operations exist:

| Operation | Purpose | What Data Must Change |
|---|---|---|
| **Rotate KEK / rewrap DEK** | Replace the key protecting DEKs | Replace wrapped DEKs; payload may not need re-encryption |
| **Rotate DEK / re-encrypt payload** | Replace the key encrypting content itself | Must decrypt/re-encrypt payload, updating nonces/tags and metadata |

**Simply switching a KMS key alias does not re-encrypt legacy data or stop old keys from being needed for decryption.** Track actual algorithms/versions and dependencies.

### 9.5. Rotating Without Data Loss

A migration workflow can follow these steps:

1. Inventory records and active `key_version` values.
2. Provision the new key; verify permissions and decryption capability across relevant consumers.
3. Route new writes to the new key/version while keeping controlled read support for old versions.
4. Gradually rewrap/re-encrypt using idempotent jobs with revision guards.
5. Reconcile record counts, integrity, tags, and error states.
6. Test backup/snapshot restoration in an authorized environment.
7. Disable/retire the old key only when **no data remains that requires it for decryption**, including backups and long-lived events.
8. Record approvals, audits, and rollback capabilities.

Never delete an old key merely because the live database finished migrating while backup retention still holds prior-version ciphertext.

## 10. Multi-Tenant Encryption: Shrinking Cross-Tenant Blast Radius

A multi-tenant SaaS can use a **shared KEK** across all tenants or adopt a tenant-separated key hierarchy. The choice depends on isolation requirements, cost, operational overhead, and threat model.

### 10.1. Illustrative Key Topologies

~~~text
Option A: shared KEK -> per-object DEK -> encrypted records across multiple tenants

Option B:
  Tenant A KEK -> A-specific DEKs -> tenant A encrypted records
  Tenant B KEK -> B-specific DEKs -> tenant B encrypted records

Option C:
  Shared root/management system
    -> service/purpose/region-scoped keys
    -> per-tenant or per-object DEKs
~~~

### 10.2. Tradeoffs

| Design | Advantages | Risks / Costs |
|---|---|---|
| Single shared KEK | Simple management, fewer key policies | Broad blast radius if decrypt permissions are wide |
| Per-tenant KEK | Bounds blast radius with proper policy; supports independent lifecycle | More keys/grants, cost, quotas, and automation complexity |
| Per-object DEK | Limits scope of a single content key; eases selective migration | Extra metadata and wrap/unwrap operations |
| Key per purpose/sensitivity tier | Separates business domains and data tiers | Complex policies; rotation/migration requires discipline |
| Client-managed key | Increases customer control | Risk of key loss and service outage; SLA/recovery impact |

**Tenant-separated keys are only as strong as key-usage separation.** If every worker holds `Decrypt` across all tenant keys, having many keys does little to limit the authority of a compromised worker.

### 10.3. AAD and Preventing Cross-Tenant Ciphertext Swaps

A system may encrypt bank account numbers of tenants A and B using different DEKs or a shared key hierarchy. Binding AAD from **authoritative tenant ID and record ID** detects data swapped into an unmatched context.

Yet **AAD is not authorization**. If an attacker calls an API to read B and the backend is authorized to fetch record B and build B's AAD, the data decrypts normally. Enforce tenant boundaries **before every action**.

### 10.4. Tenant Ownership Transfers

If object A transfers to tenant B under an authorized workflow, decide:

- Who can request and approve the transfer?
- Must ciphertext be **re-encrypted or rewrapped** under B's key?
- Must tenant/owner AAD be updated?
- Should legacy download/export paths and cached jobs lose access?
- How are A's backups, history, and audits handled?
- Are transactions/versioning used to prevent half-A, half-B states?

Simply updating `tenant_id` in the database without migrating keys, AAD, and stale permissions can cause **decryption failures, data leaks, or stale access**.

## 11. Backups, Snapshots, Replicas, and Restores

Backups are often the **longest-lived copies**, residing in separate environments, accounts, or regions. Encryption at rest must cover **recoverability as well**.

### 11.1. Backups Do Not Automatically Inherit Source Protection

Depending on technology, backups may be created via:

- Raw encrypted snapshots.
- Logical database dumps that may exist in plaintext during export.
- CSVs, file archives, or data-lake exports.
- Object versioning/replication.
- Third-party backup agents holding their own keys.

Verify **where backups are actually encrypted and with which keys**, rather than inferring protection because the source volume uses TDE.

### 11.2. Backup / Restore Matrix

| Question | Expected Evidence |
|---|---|
| Are backup copies encrypted? | Job configuration, storage encryption, and artifact inspection tests |
| Where do backup keys reside? | KMS/key inventory, policies, and audits |
| Who can restore and decrypt? | Dedicated restore roles/approvals and effective grants |
| Which keys cover cross-region/account copies? | Copy/replica encryption policies and restore tests |
| Must legacy keys be retained? | Versioned key dependencies mapped to retention |
| Can recovery proceed if KMS/region fails? | Disaster recovery runbook and periodic drills |
| When a tenant deletes data, how are backups handled? | Operable and explainable retention/deletion policy |
| Can ransomware delete or overwrite backups? | Immutability/versioning/independent access controls |

### 11.3. Restores Must Respect Tenant Boundaries

An operator could restore a multi-tenant database backup with high privileges. Restoring is not merely decryption: it is **an operation capable of altering ownership, state, and data across multiple tenants**.

Procedures need scoping, approvals where warranted, target safeguards, consistency checks, auditing, and staging protection. Never assume that restoring with the right key automatically restores for the right tenant.

### 11.4. Key Loss Is Also an Availability Incident

An attacker destroying keys, an accidental `ScheduleKeyDeletion`, or regional KMS misconfigurations can render backups undecryptable. Critical systems need **key recovery/DR policies**, separation of duties, and alerts prior to destructive changes. Never turn a key backup into an unprotected plaintext secret sitting around.

## 12. Commonly Overlooked Copies Outside the Database

### 12.1. Logs, Traces, and Errors

~~~python
# INSECURE: DB encryption cannot save plaintext written to logs.
logger.info("saving customer=%s", customer.__dict__)
~~~

Structured logs should record **safe actor/action/resource IDs, states, and necessary error codes**, never raw sensitive fields, data keys, unnecessary internal ciphertexts, or KMS plaintext.

### 12.2. Caches and Message Queues

Redis may use persistence/snapshots; brokers may store messages on disk, replicas, DLQs, and backups. Check:

- Is sensitive data genuinely required in the cache/queue?
- Can references replace raw payloads?
- Do storage/brokers enforce encryption at rest and proper access controls?
- Are cache TTLs, keyspaces, encryption keys, and consumer permissions tenant-scoped?
- Upon permission revocation, do cached jobs and decryption decisions expire appropriately?

Never treat `queue encrypted` as proof that consumers are authorized to read every message.

### 12.3. Search Indexes and Data Warehouses

A field encrypted at the column level in a DB may be decrypted to populate a plaintext search index. At that point, the **search index becomes a new sensitive data store**. Evaluate:

- Must this exact field be indexed, or can another field/partial token suffice?
- Can only aggregated/bucketed results be stored?
- Who can query indexes, facets, and counts?
- Are index/warehouse snapshots encrypted with defined retention?

DB encryption protects only the **DB copy**, not data copied elsewhere.

### 12.4. Temporary Files and Exports

CSVs, XLSXs, PDFs, thumbnails, and exported reports may hold plaintext. Whether written to container disks, tmp directories, or uploaded to object storage, enforce encryption, TTLs, download authorization, and post-use cleanup.

A client-side encrypted attachment whose **thumbnail generator writes a plaintext preview** creates a boundary bypass.

### 12.5. Workstations and Operator Tooling

A support script might download production backups or query results onto a laptop. Server disk encryption no longer protects that copy. Enforce access rules, managed workstations, prohibition of unnecessary exports, and controls ensuring key material and data never land on personal devices outside policy.

## 13. Searching and Querying Encrypted Data

Field-level encryption limits a database's ability to process plaintext directly. Encrypting `email` with AEAD and distinct nonces causes identical emails **to produce different ciphertexts**. This is a desirable security property, yet `WHERE encrypted_email = ?` can no longer match plaintext normally.

### 13.1. Distinguish Query Requirements

| Business Need | Approaches to Consider | Risks / Limitations |
|---|---|---|
| Display only to authorized users | Encrypt field and decrypt inside authorized service | Adds KMS latency; plaintext in app memory |
| Exact lookup by email | Properly designed **blind index** | Leaks equality and frequency; index key must be protected |
| Range filtering (amount/date) | Consider separate classified metadata if policy allows | Reveals distributions; avoid casually adopting order-preserving encryption |
| Sort by sensitive data | Design dedicated query service / appropriate granularity | Server-side sorting on ciphertext is non-trivial |
| Full-text search | Use access-controlled search index or specialized solution | Indexes may hold plaintext or significant leakage |
| Aggregations | Compute in authorized service or on pre-aggregated data | Requires tenant, count/facet, and cost limits |

### 13.2. Why Deterministic Encryption Is Easily Misused

If identical plaintexts always produce identical ciphertexts, systems can test equality, yet also **expose frequencies and equality relationships**. For low-cardinality fields like status codes, gender, or boolean flags, attackers can infer values without knowing the key.

**Never replace random AEAD nonces with fixed nonces just to enable easy searching.** Reusing nonces under the same GCM key can catastrophically break confidentiality and integrity. If deterministic encryption is genuinely mandatory, use a **dedicated scheme with a reviewed security model**, never turn AES-GCM into a homemade deterministic mode.

### 13.3. Blind Indexes Also Leak Information

One pattern used in some systems computes an index from a normalized value using an **independently keyed HMAC**, storing the index alongside ciphertext. For exact lookups, an authorized service computes the HMAC and matches on equality.

~~~text
Plaintext email
   -> normalize per contract
   -> HMAC(index_key, tenant_scope || purpose || normalized_email)
   -> blind_index for exact lookup

Plaintext email
   -> AEAD encrypt with dedicated DEK / valid nonce
   -> ciphertext for storage
~~~

Conditions and risks:

- The HMAC key must be **protected separately**, never hardcoded, and plain hashes must never be used for guessable inputs.
- Blind indexes still leak **equality/frequency**, and can leak more when combined with auxiliary data.
- Email/phone normalization can be subtle; normalization mismatches break lookups or merge distinct identities.
- Avoid a global index when tenant scopes must remain isolated.
- Rotating a blind-index key requires **recomputing indexes and managing lookups across the transition**.
- If attackers can invoke lookup APIs arbitrarily, they can perform **online enumeration**; enforce authorization and rate limits.

Never treat a blind index as **anonymization** or proof of access rights.

### 13.4. Encryption Does Not Eliminate Metadata Leakage

Even with secure ciphertext payloads, databases can still reveal:

- Whether a record exists.
- Approximate plaintext length from ciphertext size.
- Creation/modification/read frequency for a record.
- Relationships across tenants, resources, and backups.
- Object types, retention, timestamps, indexes, and audits.

Such metadata may be sensitive depending on business context. Metadata classification, query limits, logging, and access controls remain necessary.

## 14. Failing Securely When KMS, Keys, or Encrypted Data Encounter Errors

**Encryption at rest is both a confidentiality and availability dependency.** When key services fail, applications must handle errors cleanly and never downgrade to plaintext outside policy.

### 14.1. Anti-patterns

~~~python
# INSECURE: falls back to saving plaintext when KMS is unavailable.
try:
    encrypted = encrypt_sensitive_value(value)
except KmsUnavailable:
    encrypted = value
database.save(encrypted)
~~~

~~~text
If KMS returns Decrypt error -> use global admin key.
If authentication tag fails -> skip verify to recover "approximate" content.
If app field encryption fails -> write plaintext column temporarily.
If key is disabled -> auto-re-enable using regular service credentials.
If volume encryption fails -> provision an unencrypted volume to keep service up.
~~~

These fallbacks turn an availability outage into a confidentiality breach or privilege escalation.

### 14.2. Failure Matrix and Appropriate Behavior

| Failure | Insecure Behavior | Fail-Secure Objective |
|---|---|---|
| KMS unavailable on write | Save plaintext | Do not commit unencrypted secret; return error or bounded retry |
| KMS unavailable on read | Use broad global key/credential | Use only approved cached keys with explicit TTL/scope; otherwise fail |
| Wrong key / wrong AAD | Try disabling integrity verification | Return no plaintext, preserve evidence, and report safe error |
| Key disabled | Auto-re-enable via broad app role | Require authoritative recovery workflow |
| Wrapped DEK modified | Accept cross-version data | Reject; do not overwrite record |
| DB encrypted field empty | Skip validation and treat as absent | Distinguish non-existent data from crypto/migration errors |
| Rotation job fails | Delete old key to "finish" | Halt, reconcile, and recover safely |
| Restore cannot find key | Replace data with defaults | Do not report restore success; escalate recovery process |
| Audit/KMS policy error | Let all workloads decrypt | Do not widen permissions; log/alert per contract |
| Temp disk lacks encryption | Write plaintext to tmp unreviewed | Block operation or route to validated protected storage |

### 14.3. Is Plaintext DEK Caching Valid?

In some systems, caching DEKs in-process reduces latency and KMS calls. This is an **intentional tradeoff** and must never be enabled unboundedly:

- Scope caches by tenant/key/purpose/workload.
- Define TTLs and cap the number of keys held in RAM.
- Account for permission/KMS key revocation latency; cached keys may remain usable after a key is disabled.
- Protect process memory, crash dumps, swap/hibernation, and runtime environments.
- Define whether cached keys may serve specific operations during a KMS outage.
- Monitor cache hits, key versions, and support emergency cache disabling.

If near-instant revocation is required, long-lived plaintext key caching may violate the threat model.

### 14.4. Reduce Dependencies Without Dropping Controls

Operations that **do not require decryption** may continue operating during a KMS outage—for example, serving validly cached public status info. Yet requests requiring decryption of sensitive data **must never become ALLOW** simply because the key service is degraded.

## 15. Availability and Performance of Encryption

### 15.1. Costs to Measure

- CPU overhead for AEAD encryption/decryption.
- KMS request latency, quotas, throughput, and cost.
- Storage overhead from metadata, wrapped DEKs, nonces, and tags.
- Query and indexing complexity on encrypted fields.
- Load from full-corpus rotation/re-encryption.
- Impact on backup/restore, failover, and recovery times.
- Latency spikes on hot request paths.

### 15.2. Optimizing Without Compromising Goals

| Approach | Benefit | Accompanying Controls |
|---|---|---|
| Envelope encryption | Avoids sending full payloads to KMS | Plaintext DEK lifecycle and proper local AEAD |
| Scoped batching/reuse | Fewer DEK generation calls | Bound data/key blast radius and guarantee nonce uniqueness |
| Bounded key caching | Lower unwrap latency | TTL, revocation awareness, memory protection |
| Field-encrypt only needed fields | Minimizes query impact | Data classification and schema review |
| Rewrap KEK instead of re-encrypting | Faster wrapping-key rotation | Do not confuse with rotating the DEK itself |
| Batched/checkpointed migration | Avoids outages during bulk rotation | Idempotency, versioning, reconciliation |

**Never optimize by disabling authentication tags, reusing nonces, or storing secrets in plaintext.** Those shortcuts defeat the entire protection goal.

## 16. Key Deletion and Crypto-Shredding: Understanding True Limits

**Crypto-shredding** renders data undecryptable by destroying access to the **required keys**. In some architectures, it supports data-deletion goals when ciphertext copies are widely distributed.

However, it can only be relied upon when:

1. No **plaintext copies** or copies decryptable via other keys remain outside deletion scope.
2. Keys are genuinely destroyed/unrecoverable under the specific KMS procedures used.
3. No cached keys persist past the required deletion time within the threat model.
4. Backups, replicas, and older key versions are managed per lifecycle.
5. Keys are not shared with data **that must still be retained**.
6. Procedures have appropriate approvals, auditing, and verification evidence.

### 16.1. Example: Destroying a Shared Key Is Wrong

Tenant A requests data deletion. If A and B share the **same KEK** and B's data keys depend on it, destroying the KEK breaks B's decryption as well. **Key granularity** must align with deletion/retention units.

### 16.2. Crypto-Shredding Does Not Replace Retention Policies

Backups may need retention under policy, contracts, or operational requirements. "No longer decryptable" and "every ciphertext byte erased" are **two distinct assertions**. Never make absolute legal-compliance claims without proper assessment.

### 16.3. Tenant Transfers and Key Deletion

When a resource transfers from tenant A to B, destroying key A **before re-encrypting under the proper scope** can destroy B's data. Ownership-transfer workflows must reconcile key bindings, AAD, backups, and transition states before irreversible lifecycle actions.

## 17. Key Operations: IAM, Separation of Duties, and Auditing

### 17.1. Role-Based Permission Matrix

| Principal | Permissions to Consider | Permissions to Avoid Unless Justified |
|---|---|---|
| Write API | Scoped Encrypt/GenerateDataKey | Administering key policies, deleting keys |
| Secret-reading API | Decrypt authorized data/tenants only | Decrypting all keys across all tenants |
| Batch re-encryption worker | Read ciphertext; use old/new keys per migration plan | Uncontrolled key creation/deletion |
| Backup service | Encrypt backups using appropriate keys and regions | Accessing plaintext business data unnecessarily |
| Restore operator | Restore within approved scope | Accessing all tenants or modifying arbitrary key policies |
| Security administrator | Administer key lifecycles per workflow | Directly manipulating customer data outside duties |
| Auditor | View permitted metadata/audits | Directly decrypting secrets |
| Tenant administrator | Configure product-level preferences per policy | Altering master keys or platform-wide IAM |

This is a **design matrix**, not a concrete IAM policy. When mapping to cloud/KMS platforms, verify **effective permissions** across identity policies, resource/key policies, grants, inherited roles, and similar mechanisms.

### 17.2. Separation of Duties

Consider separating:

- Those who grant decryption permissions from those who use keys to read sensitive data.
- Those who execute restores from those who approve broad restores.
- Those who rotate keys from those who approve destroying keys with dependent data.
- Those who provision tenant keys from those who can alter tenant mappings arbitrarily.

Not every operation demands dual control. Strictness depends on data classification and blast radius.

### 17.3. Events to Audit

- Key creation, rotation, disabling, scheduled deletion, and destruction.
- Changes to key policies, IAM grants, workload principals, and encryption context policies.
- Enabling/disabling encryption on volumes, buckets, databases, and backups.
- Rewrap/re-encryption, restores, or key migrations.
- Failures caused by mismatched AAD/tags/keys and unusual spikes in decrypt calls.
- Decryption permissions used from unexpected workloads, regions, or tenants.

Never record **plaintext DEKs, secrets, or raw customer data** in audits. Logging every decrypt event depends on KMS capabilities and cost; maintain sufficient data to investigate unauthorized key usage.

## 18. Common Design Mistakes

### 18.1. "We Use AES, So We're Safe"

**False.** You must verify mode, nonces, tags, key storage, IAM, source/backups/replicas, and the threat model. AES does not govern access after decryption.

### 18.2. "TDE Protects Against SQL Injection"

**False.** TDE normally decrypts data for the database engine whenever valid queries run. SQL injection and BOLA require input validation, parameterized queries, and object-level authorization.

### 18.3. "KMS Keys Are in the Cloud, So Nobody Can Abuse Them"

**False.** If workloads/accounts hold `Decrypt` or admins can widen grants, keys can still be abused unintentionally.

### 18.4. "One Key for All Tenants Is Lowest Cost"

Not necessarily broken functionally, yet **blast radius and tenant deletion/migration** may fail risk requirements. Evaluate key granularity carefully.

### 18.5. "Encrypted Backups Don't Need Old Keys"

**False.** Older backups may depend on prior keys/versions. Premature key destruction can make restores impossible.

### 18.6. "Encryption Means Data Cannot Be Altered"

**Not always true.** Some modes protect confidentiality only, without integrity. Even AEAD does not inherently stop replay of older valid ciphertexts.

### 18.7. "Use a Fixed Nonce for Fast Search"

**Dangerous.** Reusing nonces under the same AES-GCM key breaks confidentiality and integrity. Never turn an encryption mode deterministic via ad-hoc shortcuts.

### 18.8. "Encrypt Everything, Then Decrypt Every Record to Search"

Can introduce severe load, overly broad decryption rights, and excessive plaintext in RAM/caches. Design queries, indexes, and data scope by purpose.

### 18.9. "Once Encrypted, Logging the Payload Is Fine"

**False.** Logs and traces can capture plaintext before encryption or after decryption, creating an unprotected copy.

### 18.10. "Destroying the Key Deletes All Copies"

**Not by default.** Plaintext exports, cached keys, backups under other keys, or external recipients may still hold copies.

### 18.11. "If KMS Fails, Save Plaintext Temporarily"

**Wrong for fields requiring encryption.** That is a fail-open transition from an availability failure to a confidentiality failure.

### 18.12. "Disk Encryption Protects Running Process Data"

**Insufficient.** Once volumes are unlocked, authorized processes can access decrypted data. Runtime isolation and authorization are required.

### 18.13. "A Valid Tag Guarantees the Latest Version"

**False.** A valid tag does not prove freshness if an attacker replays an older valid ciphertext. Enforce versioning, transactions, and anti-replay.

### 18.14. "Tenant A's Key Cannot Work on B, So Tenant Authz Isn't Needed"

**False.** If the API/worker can invoke KMS for both A and B, business-level authorization remains mandatory.

### 18.15. "Encrypting Data Files Encrypts All Copies"

**False.** Indexes, logs, backups, exports, temp files, replicas, and BI pipelines need separate inventories.

## 19. Security Invariants for Encryption at Rest

Each invariant below is a **requirement to verify**, not a claim that any system already meets it.

| ID | Security Invariant | Evidence |
|---|---|---|
| DP-01 | Sensitive data has an inventory of storage locations/copies and classifications | Data flows, asset register, and storage review |
| DP-02 | Encryption layer matches threat model and purpose | Architecture decision record, threat scenarios |
| DP-03 | Data requiring encryption is never committed in plaintext via error fallback | Fault injection and inspection |
| DP-04 | DB/object/backup/replica/temp copies remain within corresponding protection scopes | Runtime config, backup, and export tests |
| DP-05 | Plaintext keys never appear in source, DBs, logs, or standard artifacts | Secret scans, key-handling review |
| DP-06 | Workloads use keys under minimal action/service/tenant scopes | Effective KMS IAM/grant tests |
| DP-07 | Key policy administration and sensitive key usage are controlled | Role mapping, approvals, and audits |
| DP-08 | AEAD is used properly; tags and AAD are never skipped | Crypto API tests and tampering tests |
| DP-09 | Nonces are never reused within key scope per design | Nonce-generation review, stress/concurrency tests |
| DP-10 | Swapping data/ciphertext across tenants/resources is rejected | Wrong AAD / tenant-swap tests |
| DP-11 | Business-data decryption checks principal–action–resource | Object-level authorization tests |
| DP-12 | Key rotation/rewrap/re-encryption preserves data and permissions | Migration/recovery/version tests |
| DP-13 | Keys still required by valid backups/replicas/tenants are never destroyed | Key dependency inventory and restore tests |
| DP-14 | Backups are actually encrypted and restorable under authorized permissions | Restore drills and backup key tests |
| DP-15 | Encryption does not break availability beyond approved contracts | KMS outage, quota, and failover tests |
| DP-16 | Encryption is not assumed to prevent ciphertext replay/rollback | Version/TOCTOU/replay tests |
| DP-17 | Search/indexes/analytics do not re-expose encrypted fields beyond policy | Data lineage and output/access tests |
| DP-18 | Tenant deletion / crypto-shredding never corrupts other tenants' data | Key granularity and deletion rehearsals |
| DP-19 | Secrets and ciphertext/plaintext are never logged or exported off-purpose | Logging/trace/DLQ/export tests |
| DP-20 | Environments and regions enforce scoped keys/trust/configs | Dev/staging/prod & cross-region tests |
| DP-21 | Disabled/revoked keys never trigger admin/global fallbacks | Fail-secure negative tests |
| DP-22 | Encryption context / AAD derives from authoritative server sources | Tenant spoofing / metadata integrity tests |
| DP-23 | Changes to encryption configs / key policies are audited and reviewed | CI/CD, drift detection, and audits |
| DP-24 | Runtime risk evaluated assuming attacker holds decryption rights | Blast radius tests, incident runbook |

### 19.1. Measuring Only `encryption enabled=true` Is Not Enough

A config flag stating a volume or bucket is encrypted does not prove:

- DEKs/KEKs are separated from data readers.
- Workloads can only decrypt authorized tenants/resources.
- Logical backup exports are encrypted.
- No plaintext copies exist in logs or search.
- Data remains restorable when older keys are retired.
- All environments and replicas run the same policy.

**Evidence of secure design** requires combining effective configs, IAM, data-flow inventories, end-to-end tests, and side-effect checks.

## 20. Test Matrix for Encryption at Rest

### 20.1. Read/Write Paths and Confidentiality

| Test | Scenario | Expected Result |
|---|---|---|
| T01 | Create sensitive record with proper permission | Stored DB record holds ciphertext/metadata; no uncontracted plaintext fields |
| T02 | Read record as authorized principal | Service decrypts properly and returns only permitted fields |
| T03 | Read record as unauthorized principal | Does not decrypt or return data, even with known record ID |
| T04 | Tenant A guesses tenant B's record ID | No API path exposes B's plaintext |
| T05 | Staff with backup/storage-only permission reads files | Sees only ciphertext within designed scope |
| T06 | DBA queries online TDE table | Threat model accounts for plaintext visibility and compensating controls |
| T07 | Encrypted bucket has public object policy | Tests detect misconfigured access policy |
| T08 | CSV/PDF export API | File has scoped encryption/TTL/access; no extra fields exported |
| T09 | Search index or BI pipeline | Holds no plaintext beyond classification/policy |
| T10 | Local temp files/caches/queues | Appropriate protection and lifecycle when holding sensitive data |

### 20.2. AEAD, AAD, Nonces, and Integrity

| Test | Scenario | Expected Result |
|---|---|---|
| T11 | One byte of ciphertext altered | AEAD verification fails; no plaintext returned |
| T12 | Authentication tag altered | Decryption fails safely |
| T13 | Tenant A's AAD used with B's ciphertext | Fails valid decryption |
| T14 | Wrapped DEK swapped from another record | Fails valid decryption |
| T15 | Nonce metadata modified | Fails valid decryption |
| T16 | High-concurrency record creation | No out-of-spec nonce/key reuse |
| T17 | Replay older valid ciphertext | Versioning/anti-replay enforces freshness |
| T18 | `algorithm_id`/version metadata altered | Prevents downgrade or algorithm confusion |
| T19 | Empty/Unicode/boundary-size binary payloads | Preserves exact byte semantics on encrypt/decrypt |
| T20 | Resource changes owner/AAD context | Rebind/re-encrypt via workflow without data loss or privilege leaks |

### 20.3. KMS/IAM and Key Lifecycle

| Test | Scenario | Expected Result |
|---|---|---|
| T21 | Encryption-only worker attempts decrypt | Denied by IAM/KMS policy |
| T22 | Tenant A workload passes tenant B KMS context | Blocked per effective design |
| T23 | App worker attempts `ScheduleKeyDeletion` | Denied permission |
| T24 | KMS timeout during write | No plaintext stored and no global-key fallback |
| T25 | KMS timeout during read | Fails per contract; obeys cache/revocation policy |
| T26 | Key disabled or permissions revoked | Behavior honors effective cache TTL and policy |
| T27 | Rotate KEK and rewrap DEKs | Data reads cleanly; rewrap not conflated with re-encrypt |
| T28 | Rotate DEK and update nonces/tags | Data and AAD valid post-migration |
| T29 | Migration job crashes and retries | Idempotent; no corrupted records or lost versions |
| T30 | Attempt destroying key still needed by backups | Process blocks or warns before operation |
| T31 | Key alias/rotation changes mid-flight | Decryption resolves exact stored key reference/version |
| T32 | Key-admin permissions granted cross-environment | Config review detects and blocks |

### 20.4. Backups, Tenancy, Failures, and Operations

| Test | Scenario | Expected Result |
|---|---|---|
| T33 | Raw disk snapshot accessed in test | Ciphertext unreadable without unlock/key per threat model |
| T34 | Logical DB dump | Encrypted/protected as a backup despite TDE at source |
| T35 | Backup copied to another region/account | Uses verified key policies and restore rights |
| T36 | Restore legacy backup post-rotation | Restores cleanly using valid key version |
| T37 | Tenant A crypto-shred | Tenant B data remains readable |
| T38 | Tenant disabled while jobs/cached keys exist | No decryption or delivery beyond revocation contract |
| T39 | Logs, traces, or DLQs contain plaintext/DEKs | Tests detect and block release |
| T40 | KMS outage during DR drill | Control retained; recovery/availability follows runbook |
| T41 | Application rollback using legacy schema/AAD | Never bypasses integrity verification or corrupts mappings |
| T42 | App serializer fails before write | No partial plaintext committed |
| T43 | Plaintext written to BI/search secondary index | Inventory and permission checks catch it |
| T44 | Key management API grants unusually broad access | Auditing/monitoring and reviews detect |
| T45 | Tenant A restore misdirected to B | Refuses committing/altering B's data without permission |
| T46 | Compromised worker holds multi-tenant rights | Evaluates true blast radius rather than assuming separate keys suffice |
| T47 | Workload can read ciphertext without `Decrypt` | Cannot invoke KMS decrypt via misconfigured side path |
| T48 | Large dataset rotation under load | Verifies quotas, rate limits, checkpoints, consistency, and RTO |

### 20.5. Encryption Boundary Test Pseudocode

~~~python
# TEST PSEUDOCODE: implement with authorized framework/fixtures.
record_id = create_sensitive_record_as(
    principal="tenant_A_owner",
    value="TEST_ACCOUNT_NUMBER",
)

stored = read_raw_test_record(record_id)
assert "TEST_ACCOUNT_NUMBER" not in stored.raw_storage_representation
assert stored.ciphertext is not None
assert stored.wrapped_dek is not None

denied = read_sensitive_record_as("tenant_B_viewer", record_id)
assert denied.is_denied
assert no_plaintext_response_or_export(denied)

tampered = copy_test_envelope(stored)
tampered.ciphertext = flip_one_bit(tampered.ciphertext)
assert decrypt_in_test_harness(tampered).authentication_failed

with simulate_kms_unavailable():
    failed_write = create_sensitive_record_as(
        principal="tenant_A_owner",
        value="NEW_TEST_SECRET",
    )
    assert failed_write.is_rejected_or_safely_retried
    assert no_plaintext_record_committed()
~~~

**Run only in authorized test environments with synthetic data.** Checking that a plaintext string is absent from a storage sample is merely a **smoke test**—it does not prove replicas, temp files, or backups lack plaintext copies. Verify actual data paths and effective configs.

### 20.6. Negative Tests Must Check Both Data and Side Effects

A denied decryption request that still wrote plaintext into a cache, trace, or export job is a **trust-boundary failure**. Tests should inspect:

- Responses, bodies, and headers.
- DB/object/backup contents.
- KMS operations and key grants.
- Caches, queues, retries, DLQs, search indexes, and temp files.
- Logs, traces, and telemetry.
- Record/version state after errors.
- Cross-region/environment copies.

## 21. Case Study: Encrypting Customer Data in a Multi-Tenant SaaS

### 21.1. Context

A billing SaaS serves tenants **Orchid** and **Maple**. Customers store profiles, invoices, bank details, and attachment documents. Current setup:

~~~text
API -> Shared PostgreSQL database (TDE/volume encryption)
API -> Object storage attachments
API -> Redis cache
API -> Search index
API -> Export worker -> CSV/PDF object storage
Backup service -> Cross-region backup
Admin tooling -> Restore / migration
~~~

**Initial issues:**

1. Database volumes are encrypted, yet `bank_account_number` is stored in plaintext in the table.
2. Support's DB account can query every tenant.
3. Exported CSVs sit in another bucket with no TTL.
4. Search index stores account numbers in plaintext for exact-match lookups.
5. Backup jobs write logical dumps to temporary storage before uploading.
6. Redis caches profiles and account numbers for hours.
7. One KMS key is shared by both tenants; every worker holds `Decrypt`.
8. The team plans to use AES-GCM with nonces derived from one-second timestamps.
9. KEK rotation covers only the live database, ignoring older backups.
10. When KMS times out, the API falls back to saving plaintext so transactions aren't lost.
11. Support tools can generate plaintext exports without review.

### 21.2. Practice Tasks

1. Diagram **trust boundaries** for data and keys across API, DB, KMS, cache, index, objects, exports, backups, and support.
2. List **at least ten risks** unaddressed by "volume encryption enabled."
3. Choose the appropriate **encryption layer** for each data type and justify why.
4. Design the DEK/KEK hierarchy and **KMS permissions by workload/tenant**.
5. Define suitable AAD to detect encrypted record swaps between Orchid and Maple.
6. Design an exact-match bank account lookup mechanism without reusing nonces or exposing raw plaintext in the index.
7. Propose rotation and backup-restore workflows that preserve legacy data.
8. Write **eight negative tests**, three failure tests, and one recovery test.
9. Show how to prove plaintext is never written when KMS fails.

### 21.3. Suggested Solution

**Risk analysis:** TDE/volume encryption does not hide plaintext from DBAs/support; export buckets and logical dumps are independent copies; Redis/index hold plaintext; workers hold broad KMS permissions; timestamp nonces collide under concurrent workloads; backup key dependencies are overlooked; plaintext fallbacks break boundaries; support exports bypass tenant policies.

### 21.4. Proposed Control Table

| Component | Illustrative Control |
|---|---|
| Database volume | Enable encryption at rest with key policies, backup scoping, and verification |
| Bank account field | AEAD field encryption via DEK + record/tenant AAD; decrypt only on authorized actions |
| KMS | Per-tenant or per-purpose KEK where appropriate, least-privilege grants; no key-admin rights for apps |
| Object attachments | Storage encryption and object-level permissions; consider client-side encryption for highly sensitive docs |
| Redis | Avoid caching secrets unless necessary; if cached, bound TTL/scope/readers and at-rest protection |
| Search | Remove plaintext account numbers; evaluate scoped keyed blind index and leakage |
| Export worker | Decrypt only permitted fields/resources for authorized export actors; private files with TTL |
| Backups | Encrypt logical dumps in appropriate staging/storage; track key dependencies and run DR restore tests |
| Support | Scope permissions by tenant/ticket/approval; no default secret export path |
| KMS outage | Never write plaintext; controlled error handling and retries |

### 21.5. Essential Tests to Run

| Test | Expected Result |
|---|---|
| Orchid user supplies Maple bank record ID | Does not decrypt or return Maple data |
| Support with raw storage/DB read tries extracting account numbers | Cannot read plaintext of protected fields |
| Orchid tenant worker passes Maple key context | Blocked by KMS/policy per design |
| Maple ciphertext swapped into Orchid record | AEAD/AAD check fails |
| Multiple records written within the same second | No nonce reuse under the same key |
| Search index rebuilt | No plaintext account numbers indexed |
| Export bucket and CSV inspected | No public/TTL-less files outside contract |
| Maple deletes records while Orchid retains data | Orchid keys and data remain intact |
| KMS times out on write | No plaintext record committed |
| Rotate KEK while worker runs | Reads/writes continue smoothly across versions/transitions |
| Restore backup post-rotation | Data readable via valid key version |
| KMS audit detects admin-grant expansion | Alerts/reviews trigger per policy |

### 21.6. Architectural Deliverables

- Data-flow inventory explicitly noting plaintext at app, cache, export, index, and backup tiers.
- Key diagram and KMS IAM map: who encrypts, decrypts, rotates, and destroys.
- AEAD tampering, wrong-AAD, nonce-uniqueness, and record-swap tests.
- Effective encryption configurations across DB, objects, caches/queues, and backups.
- Cross-tenant and KMS-outage negative test results.
- Legacy backup restore results, rewrap/re-encrypt records, and key-dependency mappings.
- Audits of key-policy changes, support access, and exports.
- Documented residual risks (e.g., plaintext still resides in application memory).

## 22. Pre-Deployment Design Review Process

### 22.1. Start with Data and Trust Boundaries

1. **Inventory:** Tables/columns, objects, temp files, logs, caches, queues, indexes, exports, backups, and replicas.
2. **Classification:** Distinguish secrets, PII, sensitive business data, and metadata.
3. **Threat model:** Can attackers access media, snapshots, DB reads, workload tokens, or KMS permissions?
4. **Boundaries:** Where does plaintext exist, and who can decrypt?
5. **Encryption layer:** Choose FDE/TDE/object/field/backup per asset risk.
6. **Key hierarchy:** DEK/KEK scopes, KMS trust roots, environments/regions/tenants.
7. **Authority:** Who can use keys, issue grants, restore, rotate, or destroy?
8. **Failure contract:** KMS outages, wrong tags/AAD, key loss, backup restores, rollovers.
9. **Testing:** Data coverage, cross-tenant, key IAM, tampering, rotation, recovery.
10. **Review:** Performance, operations, monitoring, and residual risks.

### 22.2. Review When Schemas or Workflows Change

| Change | Review Items |
|---|---|
| Add sensitive field | Are field-level encryption or new cache/index/export policies needed? |
| Add job/worker | Does it need decrypt, which KMS role, and which tenant/resource scope? |
| Add region/replica | Do key residency, copies, grants, and restores change? |
| Add warehouse/search | Does derived data contain plaintext or searchable leakage? |
| Change AAD or owner | Is re-encryption/metadata migration needed to preserve decryption? |
| Rotate keys | Which datasets/backups/versions still depend on old keys? |
| Change KMS policy | Does it expose decrypt via inherited roles or cross-account trust? |
| Enable customer-managed keys | Key disable/deletion handling, recovery, SLAs, and modification rights |
| App version rollback | Can older code read new formats/DEKs/versions without skipping tag checks? |

### 22.3. Verifying Effective Runtime State

**Encryption at rest must never be judged from a single IaC line.** Inspect:

- Deployed bucket/database/volume encryption configurations.
- KMS key policies, grants, effective IAM access, and workload credentials.
- Actual snapshots/backups produced.
- Decryption behavior for both authorized and unauthorized principals.
- Encryption format/version of both new and legacy records.
- Deployment tests against real storage, backups, restores, and logs.
- Configuration drift across staging/prod, regions, and replicas.

### 22.4. Operations and Monitoring

- Alert on approaching key expiration, scheduled deletion, disabled keys, or anomalous grant changes.
- Track KMS errors, throttling, and latency to detect availability risks.
- Monitor sudden spikes in decrypt requests by identity/service within privacy-preserving telemetry limits.
- Track rotation progress and undecryptable records post-migration.
- Rehearse restores and key-compromise incidents; review support/DB-admin privileges.
- Review newly introduced export paths, temp files, and logs after releases.

**Audits and monitoring are also data:** avoid recording raw secrets, DEKs, sensitive plaintext, or unnecessary details to keep sharing surfaces small.

## 23. Encryption-at-Rest Checklist

- [ ] Sensitive data, storage locations, and all derived/backup copies are inventoried.
- [ ] Threat model distinguishes media/snapshot theft from application/DB/key compromise.
- [ ] Appropriate FDE/TDE/object/field encryption layer is chosen per asset.
- [ ] Runtime evidence confirms required volumes, databases, buckets, and backups are encrypted.
- [ ] TDE/FDE is never treated as protection against SQL injection, BOLA, or misconfigured DB privileges.
- [ ] Data keys and key-encryption keys are separated; key provenance and trust boundaries are explicit.
- [ ] Plaintext keys never appear in source code, regular DBs, logs, or artifacts.
- [ ] KMS/IAM grants are scoped to minimal workloads, tenants/purposes, and required actions.
- [ ] Key administration is separated from data-read access with appropriate auditing and approvals.
- [ ] Field-level encryption uses AEAD supported by trusted libraries.
- [ ] Nonce/IV generation guarantees uniqueness per mode/key requirements.
- [ ] Authentication tags and AAD are always verified; metadata is bound strictly per contract.
- [ ] Tenant/resource ownership is verified from authoritative server sources before decrypting.
- [ ] Self-asserted encryption context is never used as a substitute for authorization.
- [ ] Replay/rollback of older valid ciphertexts is controlled via revisions/state.
- [ ] Search/indexes/analytics do not re-expose plaintext outside data classification.
- [ ] Blind index / deterministic leakage is evaluated if exact lookup is required.
- [ ] Caches, queues, DLQs, logs, traces, temp files, and exports have explicit encryption/permission/retention scopes.
- [ ] Backups, snapshots, replicas, and cross-region copies use verified keys and protections.
- [ ] Restore tests cover encrypted backups, including legacy key versions.
- [ ] KEK/DEK rotation distinguishes rewrap from re-encrypt and includes migration/reconciliation.
- [ ] Old keys are never retired before all data dependencies, including backups, expire.
- [ ] Key deletion / crypto-shredding never causes loss of other tenants' or resources' data.
- [ ] KMS outages, tag mismatches, disabled keys, or config errors never fall back to plaintext.
- [ ] In-memory plaintext/key caching has approved TTLs, scopes, and risk sign-off.
- [ ] Production keys/credentials are never shared with dev/staging/test.
- [ ] Workers, backups, admins, and support tools hold decryption rights commensurate with duties.
- [ ] Tests cover confidentiality, integrity, tampering, wrong AAD, cross-tenant isolation, and permission denials.
- [ ] Tests include concurrency/nonces, TOCTOU, replay, fault injection, rollback, and disaster recovery.
- [ ] Reports document build/configs, owners, control scope, evidence, and residual risks.

**Conclusion:** **Encryption at rest** is more than picking an algorithm or toggling an "encrypt" checkbox on storage. Secure design must answer **what data is encrypted where, who holds ciphertext, who can invoke keys, where plaintext appears, and how to recover when keys or systems fail**. Combine **proper AEAD, DEKs/KEKs, least-privilege KMS/IAM, tenant and purpose separation, and verified backup/rotation/restore workflows** with authorization and copy governance. Only when plaintext fallbacks are eliminated and runtime evidence confirms trust boundaries are enforced does encryption at rest meaningfully shrink blast radius, protect data, and support pre-deployment architectural decisions.
