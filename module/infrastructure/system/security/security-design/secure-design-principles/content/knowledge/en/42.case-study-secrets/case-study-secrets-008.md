# Key Backup and Recovery

A SaaS company encrypts customer documents with a dedicated data key per document, then uses a key inside a key management system to protect those data keys. Data is backed up daily across two regions. One day, operations successfully restores the database and object storage after an incident yet cannot decrypt the documents: the key version used to wrap the data keys was deleted earlier, and the data backups lack metadata identifying the right key. A successful data backup **does not mean encrypted data can be recovered**.

Conversely, creating uncontrolled secret key backups can destroy the entire security model: anyone authorized to read backups could obtain the key decrypting every data copy. Key backup is therefore an architectural decision about **recoverability**, **least privilege**, **separation of duties**, and **blast radius if exposed**—not merely copying a file.

In the **Case study secrets** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, **Key Backup and Recovery** focuses on cryptographic keys, metadata, key hierarchies, and practical incident response. The goal is applying secure design principles: least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, and reducing attack surface before production launch.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish data backups, secret backups, cryptographic key protection, and restoring key usability without exporting raw keys.
2. Analyze the roles of data encryption keys (DEKs), key-encryption keys (KEKs), root/master keys, signing keys, certificates, and key versions in a design.
3. Identify assets, threat actors, trust boundaries, and invariants required during key backup or recovery.
4. Choose among key replication, key wrapping, KMS/HSM managed recovery, encrypted backups, or multi-party escrow based on capabilities and risk.
5. Build recovery runbooks for region loss, accidental deletion, misconfiguration, lost keys, and suspected compromise without confusing recovery with trusting a compromised key.
6. Define RPO/RTO and recovery prerequisites across data, keys, metadata, and policies; test restores in isolated environments.
7. Design IAM controls, approvals, audits, retention, rotation, destruction, and prove recoverability before an incident occurs.

## 2. First: Which Kind of Key Are We Talking About?

The word “key” can mean a cryptographic object, API key, password, token, or SSH private key. This lesson centers on **cryptographic keys used for encryption, decryption, signing, and verification**, while noting differences when recovering credentials.

| Type | Used for | If lost | If exposed |
|---|---|---|---|
| **DEK** | Encrypting an object/dataset | Data may become undecryptable if no usable DEK copy remains | Exposes data within DEK's scope |
| **KEK** | Encrypting/wrapping DEKs or other key material | Many DEKs cannot be unwrapped | Can unwrap DEKs wrapped by that KEK |
| **Root/master key** | Root of a key hierarchy or controlling a key domain | Multiple dependent key tiers may be lost | Massive blast radius; demands strong controls |
| **Signing private key** | Generating signatures for artifacts, tokens, or transactions | Cannot issue new signatures under same identity | Forged signatures within existing trust scope |
| **Public verification key/cert** | Verifying signatures / authenticating issuers | Verification errors if old keys are missing | Public keys are not secret; still prevent unauthorized replacement |
| **API key/password** | Authenticating to a service | Usually replaceable by issuing new credentials via authorized workflow | Unauthorized usage; prioritize revocation and replacement |
| **HSM/KMS key handle** | Reference to a platform-protected key | Losing handles/metadata makes locating keys hard | Handle itself is not raw key material, though usage rights still need checks |

**Never apply one generic procedure to all keys.** An encryption key covering historical data may need retention to decrypt old backups even after retiring from new encryption. Conversely, a compromised signing key must normally leave the trust store for new signing and follow signature-remediation workflows—not merely be restored from backup.

### 2.1. Lost Keys and Compromised Keys Are Two Distinct Scenarios

**Loss of availability:** No usable path remains to decrypt/verify with the right key. Recovery aims to restore **legitimate capability** under secure policies.

**Suspected compromise or takeover:** An unauthorized party may know or use the key. Incident response aims to **limit/revoke usage, investigate impact, and establish fresh trust**. Putting a backup of the very compromised key back into production does not stop an attacker who already holds it.

## 3. Key Hierarchy and Its Link to Data Backups

A common pattern uses envelope encryption: generate a DEK to encrypt data, then wrap the DEK under a KMS/HSM-managed KEK. Data stores metadata identifying which key and version wrapped the DEK.

```mermaid
flowchart TD
    A[App needs to store data] --> D[Per-object/scope DEK]
    D --> C[Encrypt data payload]
    C --> OBJ[(Ciphertext + metadata)]
    D --> W[Wrap DEK with KEK]
    K[KMS/HSM: KEK] --> W
    W --> ED[(Wrapped DEK + key reference)]
    ED --> OBJ
    B[(Data backup)] -. contains ciphertext and wrapped DEK .-> OBJ
    M[(Metadata/version backup)] -. key reference .-> ED
    K --> R[Controlled KEK recovery/replication capability]
```

Recovery requires **four conditions**: intact ciphertext, intact wrapped DEK, usable matching KEK/version, and policies/identities permitting legitimate decryption. If any condition fails, a restore can have “all files” and still fail.

### 3.1. Do Not Conflate “Key Backup” Terms

Providers may call a DR-region key copy a **replica**, a wrapped export a **wrapped key backup**, or internal durability protections **managed durability**. Each carries distinct boundaries:

- **Replication:** the key system maintains copies/usability in another region; permissions and lifecycles may be tightly coupled.
- **Managed recovery:** the provider maintains recoverability under service commitments; customers do not necessarily obtain raw keys.
- **Key export/import:** transferring key material where policy and key type allow; increases key exposure surface.
- **Escrow:** storing recovery capability under governed authority per defined conditions.

Read actual contracts and capabilities for the specific key type. Many HSM/KMS keys are created as **non-exportable**; you cannot and should not assume an `export private key` command exists for backups.

## 4. Security Invariants for Backup and Recovery

Before picking tools, write what must always remain true:

```text
INV-01. No single individual or ordinary workload holds rights both to
        export/read key backups and to decrypt all customer data.
INV-02. Every backup carries verifiable provenance, key ID, version,
        purpose, and metadata to prevent restoring the wrong key.
INV-03. Key backups never exist in plaintext outside designed boundaries
        and never enter logs, tickets, or CI artifacts.
INV-04. Only approved recovery identities may request restores;
        this authority does not implicitly grant reading customer data.
INV-05. Recovery never re-enables a key revoked due to compromise.
INV-06. Data backups are deemed recoverable only after matching keys,
        metadata, and policies pass restore tests.
INV-07. Restore/unwrap/import actions produce trustworthy audits with
        actor, approval, resource, environment, reason, and outcome.
INV-08. When keys/versions are missing or approvals fail verification,
        systems never try arbitrary keys or downgrade encryption.
INV-09. Old backups/copies carry retention limits and least privilege,
        never keeping secrets forever after no data needs decryption.
INV-10. DR maintains tenant isolation and least-privilege policies,
        never taking shared superuser shortcuts.
```

For software-signing key systems, add invariants covering artifact provenance, public-key verification, and revoked-key lists. For data subject to retention/deletion duties, add retention and cryptographic-erasure invariants.

## 5. Threat Model: Who Could Compromise Key Backups?

Key backups see rare daily use and sometimes get missed in threat models. Critical threat actors and paths include:

| Actor / weakness | Risk path | Consequence |
|---|---|---|
| Attacker compromising service runtime | Reads backup files or abuses overly broad export roles | Exposes decryption keys across tenants |
| High-privilege internal operator | Restores/exports unilaterally to read data | Privilege abuse beyond duties |
| Compromised CI/CD account | Grabs key backups from artifacts/build secrets | Supply-chain key exposure |
| Backup operator | Holds both data and key backups | Breaks separation of duties |
| Misconfigured Cloud/KMS policy | Role allowed `Decrypt/Unwrap/Restore` on all keys | Expands incident blast radius |
| Attacker tampering with backups | Alters key versions, metadata, or wrapped DEKs | Broken restores, wrong decryption, policy downgrade |
| Compromised control plane | Alters approvers, target keys, or retention | Executes unauthorized recovery |
| Ransomware | Deletes/corrupts data and key backups | Loss of recoverability |
| Total region loss | Required KMS/metadata vanishes | Real RTO/RPO blows out or recovery fails |
| Accidental key deletion | Data backups survive yet stay undecryptable | Long-term data loss without recovery mechanisms |

The goal is not “as many key backups as possible,” but **sufficient valid recovery paths with the fewest copies and tightest access**. Every additional storage location creates another target to secure, monitor, revoke, and retire cleanly.

## 6. Classifying by Recovery Requirements

Not every key needs the same redundancy. Build an inventory tied to impact:

| Asset/key | Primary need | Recovery expectation |
|---|---|---|
| KEK wrapping DEKs of stored customer data | Current decryption and historical backups | Recover per RTO/RPO; never lose old versions with live data |
| DEK for regenerable temporary file | Short-term reuse | Regenerate if data needs no restore |
| Active signing key | Signing new artifacts/tokens | On loss, usually issue new key and update trust per workflow |
| Historical verification key | Verifying old signatures | Retain trusted metadata and verification policies |
| Key for regulated-retention data | Decrypting through retention end | Align retention with obligations |
| Exposed key | Stop further abuse | Revoke/quarantine; never restore into active trust |

### 6.1. Recovery Objectives Require More Than “Having Backup Files”

**RPO** is acceptable data/state loss up to the recovery point. **RTO** is target time to restore function. For keys, also track **key state**: newly created versions, policy edits, grant updates, alias flips, disabled states, and rotation history.

Example: a data backup at `t10` holds DEKs wrapped by KEK version 6, while the latest key-metadata backup at `t8` knows only version 5. Though each backup looks valid alone, **the pair is incompatible**. DR tests must verify consistent recovery points or reliable lookup of version 6.

## 7. Trust Boundaries in Key Backup Schemes

```mermaid
flowchart LR
    APP[Service runtime / customer data] --> K[KMS/HSM: controlled cryptographic operations]
    K --> KM[(Key/version metadata)]
    K --> REPL[Managed replication or protected wrapped backup]
    REPL --> VAULT[(DR key repository)]
    B[Data backup pipeline] --> DATA[(Encrypted data backups)]
    AR[Recovery approvers / quorum] --> CTRL[Recovery control plane]
    CTRL --> AUD[(Independent audit)]
    CTRL --> R[Isolated restore environment]
    VAULT --> R
    KM --> R
    DATA --> R
    R --> VAL[Test decryption and permission invariants]
    VAL --> PROD[Promote under approved conditions]
```

Trust boundaries to mark clearly:

1. **Runtime → KMS/HSM:** services invoke scoped encrypt/decrypt operations without exporting key material by default.
2. **KMS/HSM → DR repository:** backup/recovery capability must be protected; storage accounts, regions, keys, and IAM should avoid single points of failure.
3. **Backup data → restore:** holding ciphertext and metadata does not confer permission or ability to decrypt.
4. **Operators → recovery control plane:** require strong authentication, separate roles, approvals, and justification—never an `isEmergency=true` header.
5. **Restore environment → production:** prove integrity and policies before promotion; never grant recovery teams broad runtime rights for speed.
6. **Audit/monitoring:** anyone allowed to restore or delete keys must not hold rights to delete logs of those actions.

## 8. Designing Key Inventories and Metadata

You do not need to export key material to build an inventory. Prior to implementing backup/recovery, every key needs an owner and lifecycle contract.

| Field | Purpose | Warning |
|---|---|---|
| `key_id` / `key_version` | Binds ciphertext to exact key | Aliases can repoint over time |
| Algorithm, length, purpose | Tracks encrypt/decrypt/sign/verify usage | Never misuse algorithms/purposes on recovery |
| Origin/protection | KMS-managed, HSM, imported, app-generated | Export/restore capabilities differ |
| Scope | Tenant, dataset, service, region, environment | Never mix prod/staging or unrelated tenants |
| Key status | Active, decrypt-only, disabled, compromised, pending deletion | Never auto-activate on restore |
| Creation/rotation timeline | Maps which version governed which era | Rotation never implies deleting older versions |
| Ciphertext references | Which datasets/backups still need which versions | Never delete keys with live dependencies |
| Recovery strategy | Replica, wrapped export, managed durability, escrow | Verify real platform support |
| Owner/approver | Who decides and who executes recovery | Separate duties and audit access |
| Retention/deletion | When to keep/purge keys/backups | Must align with data lifecycle and obligations |

### 8.1. Safe Metadata Template

```yaml
# Illustrative design record; contains zero key material.
key_reference: kms://production/customer-data/kek-main
key_version: 6
purpose: wrap_data_encryption_keys
protection: managed_hsm_key
exportable: false
tenant_scope: tenant-isolated-by-policy
allowed_operations:
  - wrap
  - unwrap_for_authorized_workload
recovery_method: provider_supported_replication_and_dr
recovery_owner: security-key-custodians
approval_policy: dual_control
retention_rule: keep_while_ciphertext_versions_depend_on_key
restore_test_status: pending_verification
```

This is solely a review contract. `key_reference` and infra metadata can reveal topology, so restrict viewing too. Never mark `restore_test_status: passed` without actually testing representative backups, keys, and environments.

## 9. Key Backup Architecture Choices and Trade-Offs

| Option | When to consider | Benefits | Risks/limitations |
|---|---|---|---|
| KMS/HSM managed durability | Keys non-exportable; provider offers strong SLAs | Key material never traverses apps | Service lock-in, deletion policies, regional scope |
| Supported multi-region/multi-site replication | DR for regional outages | Eliminates single-region dependency, fast recovery | Permissions, aliases, grants may not sync identically |
| Wrapped key backup via separate recovery key | Policy permits export; independent backup needed | Controlled offline-capable copy | Key material crosses boundaries; recovery key custody critical |
| Vendor HSM backup/restore | Dedicated HSM appliances or clusters | Hardware protection and key-domain workflows | Requires matching domains, quorums, compatible hardware/firmware |
| Multi-party quorum escrow | High loss impact, oversight requirements | No single person can recover if designed right | Operational complexity, collusion risk, share management |
| Re-encrypt/rewrap to new key | Current key still usable; migrating key hierarchy | Phases out old key dependencies cleanly | Resource-heavy; historical data/backups still need handling |
| No backup (regenerable) | Keys protect purely ephemeral data needing no restore | Eliminates backup secret surface | Valid only when data/dependency loss is deliberately accepted |

No single choice is “always safest.” For **non-exportable** keys, rely on documented KMS/HSM backup/replication workflows rather than attempting raw-key extraction via debug dumps. For **exportable** keys, audit export permissions, wrapping algorithms, integrity checks, and unwrap environments.

## 10. Envelope Encryption: Keeping Ciphertext, Wrapped DEKs, and KEKs Synchronized

Suppose `document-42` is encrypted with a per-object DEK, wrapped by KEK version `v6`. For recovery, backups must accurately link all pieces:

```json
{
  "object_ref": "document_ref_42",
  "ciphertext_ref": "backup://set_2026_12_03/document_42",
  "encryption_scheme": "authenticated-encryption-example",
  "wrapped_dek_ref": "protected-metadata://set_17/wrapped_dek_42",
  "wrapping_key_ref": "key_ref_customer_data",
  "wrapping_key_version": "v6",
  "encryption_context_ref": "trusted-context-ref_42",
  "backup_set_id": "backup_set_17",
  "integrity_record_ref": "manifest_ref_17"
}
```

This metadata is **illustrative**, not a standard format or algorithm prescription. Encrypted payloads may also require nonces/IVs, authentication tags, format versions, AAD, and scheme-specific parameters. Losing the authentication tag or required encryption context prevents decryption even when the right key survives.

### 10.1. Three Common Recovery Failures

1. **Missing wrapped DEK:** ciphertext and KEK exist, yet the wrapped DEK is missing; the original random DEK cannot be derived from ciphertext.
2. **Missing KEK version:** backup holds a DEK wrapped with v6, yet recovery vault holds only v7; v7 cannot unwrap v6 ciphertexts.
3. **Missing binding context:** encryption uses tenant/resource AAD/context; restoring without or with wrong context fails authentication—handle as a protection failure rather than bypassing validation.

### 10.2. Encryption Context Is Both Protection and Dependency

If unwrapping binds to tenant ID or resource class, recovery must reconstruct verified context accurately. Never let operators type an arbitrary `tenant_id` as proof. Context must come from trusted manifests/metadata preventing tenant A's context from decrypting tenant B's data.

### 10.3. Never Rely Solely on Mutable Aliases

Aliases like `customer-key-current` repoint after rotation. Historical backups should store immutable references or full metadata locating the exact key version. Storing only a dynamic alias risks pointing restores to incompatible keys; preserve key IDs and versions throughout backup lifecycles.

## 11. Managed KMS and HSM: Back Up Actual Capabilities

KMS/HSM keep keys inside dedicated boundaries. Recovery design starts from **what the service actually guarantees**: replication, multi-region behavior, recoverable deletion windows, imported key material, backup domains, alias management, key states, policies, and key-type constraints.

### 11.1. Non-Exportable Does Not Mean Unrecoverable

A key can be non-exportable while the provider supports platform replication or internal recovery. Recovering from an HSM hardware failure **differs** from recovering from accidental control-plane key deletion; platform durability **differs** from an account-isolated backup against account takeover. Ask:

- How does the provider protect against device, cluster, region, and account failures?
- Are scheduled deletions/deletes recoverable, and within what time windows?
- Can the key execute in the DR region, or is only ciphertext replicated?
- Do key policies, grants, IAM, aliases, and audit settings replicate alongside key material?
- Do externally imported keys differ in backup/restore guarantees from platform-generated keys?
- Do asymmetric, HMAC, or signing keys carry different recovery rules?

Verify answers against documentation and **evidenced drills on your real system**, never inferring solely from product names. Do not assume any KMS behaves identically across all regions, versions, or key types.

### 11.2. HSM Backups and Security Domains

Some HSMs create encrypted backups bound to a security domain or recovery key set. This adds a dependency: restoring keys also requires domain auth/authorization materials, compatible hardware/firmware versions, and quorum procedures. A valid backup blob without domain-activation materials can remain unusable.

Hence **DR exercises must test the entire chain**, not merely confirm backup files sit on disk. Never place HSM master secrets, operator cards, or recovery shares in repos, wikis, or alongside app backups.

### 11.3. Cloud IAM and Effective Privileges

Permissions like `kms:Decrypt` allow using a key to decrypt **without exporting key material**. Blocking `ExportKey` is insufficient if a compromised workload can call decrypt on all ciphertexts. Constrain principals, resources, encryption contexts, grants, and network/source conditions where helpful, and verify effective permissions via negative tests.

## 12. Exportable Key Backups: Wrapping, Integrity, and Separation of Duties

If policy allows exporting key material, protect backups with vetted key-wrapping mechanisms providing authenticated integrity and metadata binding. Avoid storing plaintext in “password-protected” archives using widely known passwords, or inventing unreviewed crypto.

Conceptual flow:

```mermaid
sequenceDiagram
    participant O as Recovery operator
    participant C as Approval/control plane
    participant K as KMS/HSM
    participant R as Protected backup repository
    participant A as Independent audit
    O->>C: Request backup of specific key version
    C->>C: Verify owner, scope, quorum and policy
    C->>A: Audit request/approval
    C->>K: Authorized export/wrap if supported
    K-->>C: Wrapped key blob + protection metadata
    C->>R: Store blob, manifest and integrity record
    R-->>C: Confirm durable storage per contract
    C->>A: Audit outcome and backup reference
```

Avoid sending raw keys to business apps or custom in-memory crypto wrappers. Any boundary handling plaintext key material is highly sensitive: minimal rights, minimal lifetime, memory/log/dump protections, process isolation, and audit evidence.

### 12.1. Recovery Keys Protecting Key Backups Also Need Recovery

If all KEK backups are wrapped by one **recovery wrapping key**, losing that key bricks every backup; leaking it compromises many backups. Design the recovery key's lifecycle, independent custody, quorum/rights, rotation, and verified recovery without creating an unbounded dependency chain.

### 12.2. Distinguish Integrity from Confidentiality

Encrypting backups protects secrecy yet does not automatically detect metadata tampering. A hash stored beside the backup can be altered alongside it if an attacker controls both. Use authenticated encryption/wrapping with integrity, signed/sealed manifests, and independent anchors or metadata stores. Tests must verify altering a single byte or swapping key IDs/versions fails restore.

## 13. Quorums, Dual Control, and Recovery Escrow

Restoring root keys carries massive impact, so systems may enforce **dual control** (two independent roles) or **M-of-N quorums** (at least M of N custodians/devices). The goal is preventing one compromised or rogue operator from decrypting key backups alone.

### 13.1. Dual Control Is Not Two “Approve” Buttons

Two approvals from the same admin account provide no separation. Enforce two distinct policy-verified identities, block self-approval, expire stale requests, and bind approvals to **the exact key ID, version, purpose, environment, backup source, and restore destination**.

### 13.2. Secret Sharing Where Appropriate

Schemes like **Shamir's Secret Sharing** split a recovery secret into shares requiring a threshold to reconstruct. However:

- Generate shares via vetted cryptographic libraries and proper randomness; never invent string-splitting hacks.
- Reconstruct secrets strictly inside controlled boundaries; never paste shares into clipboards or chat.
- Assign independent custodians and storage locations; never keep all shares in one cloud account/vault.
- Losing too many shares blocks recovery; rehearse custodian replacement.
- Quorums do not limit **KMS key usage**; IAM and runtime policies remain mandatory.
- If a secret leaked before splitting, re-splitting does not make old copies safe.

Not every system needs secret sharing. If KMS/HSM offers vetted quorum/backup features meeting your threat model, prefer those over building a custom splitting layer.

### 13.3. Guarded Break-Glass

Prolonged incidents may require emergency access. Break-glass requires strong identities, narrow scope, proper approvals/monitoring, explicit expirations, independent audits, and post-use reviews. Never embed a static “emergency master password” in source or runbooks as a policy bypass.

## 14. Separation of Duties Across Backup, Restore, and Decrypt

A weak design grants `backup-admin` three powers at once: read all ciphertexts, export KEKs, and call decrypt with any context. Compromising that account exposes both data and decryption means.

| Role | Allowed actions | Forbidden in normal operations |
|---|---|---|
| Data backup worker | Back up allowed ciphertexts and metadata | Export key material or arbitrarily decrypt |
| Key backup custodian | Manage protected backup blobs/replicas | Read customer data or unilaterally restore to prod |
| Recovery approver | Review scoped requests and purposes | Unilaterally use keys for bulk decryption |
| Recovery executor | Execute via approved workflows | Alter approvals or audit read rights |
| Application workload | Invoke purpose-scoped crypto operations | Export root/KEKs or access cross-tenant keys |
| Security auditor | Read role-scoped events for inspection | Restore/decrypt data solely under audit authority |
| Platform operator | Scoped infra administration | Default use of prod keys to read data |

Small organizations may lack separate staff for every role, yet rights must remain **logically separated, independently verified, and monitored** per risk. When one person wears multiple hats, document residual risks and compensating controls rather than assuming separate IAM labels suffice.

### 14.1. Testing Effective Permissions

Reading policies visually is insufficient. In test environments, try exporting/decrypting using the real backup worker identity and confirm denial; try importing/restoring with an unapproved recovery identity and verify it cannot activate keys. Check role inheritance, wildcards, grant delegation, policy-edit rights, and control-plane paths.

## 15. Preventing Accidental Deletion, Ransomware, and Dangerous Rollbacks

Key backups risk deletion or tampering alongside data backups. If everything sits in one account under shared admin rights, ransomware or compromised credentials can destroy both production and DR.

Combine architectural protections:

- **Administrative isolation:** separate accounts/projects/identities and deletion rights of recovery stores from production runtime.
- **Immutability or retention locks:** apply where storage supports it, with reviewed lifecycle policies.
- **Versioning:** retain manifests and backup/key-reference versions; never overwrite good backups with broken ones.
- **Protected offline/off-site copies** where required by threat models, with custody and integrity verification.
- **Deletion protection:** approvals/quorums and waiting periods before destroying high-impact keys.
- **Control-plane change auditing:** alert on modifications to policies, grants, retention, aliases, scheduled deletions, or recovery targets.
- **Restore exercises:** test recovery when the primary account or region is unreachable, not merely downloading files within the same region.

Bucket versioning provides zero immutability if the writing principal can also delete every version. Verify effective permissions and tamper/deletion resistance for **both data backups and key recovery**.

## 16. RPO/RTO and the Recovery Dependency Graph

Recovering encrypted data may require components to come online in order:

```mermaid
flowchart TD
    A[Authentication and recovery authority] --> B[Approvals, key metadata, trusted manifests]
    B --> C[KMS/HSM or backup recovery material]
    C --> D[Matching key versions and policies/grants]
    D --> E[Wrapped DEK / encryption context]
    E --> F[Encrypted data backup]
    F --> G[Test decrypt + integrity + tenant isolation]
    G --> H[Return service safely under control]
```

A target checklist should include:

| Component | RPO/RTO or condition | Question |
|---|---|---|
| Data backup | Business recovery point | Which version matches which file/table backup? |
| Wrapped DEK/manifest | Matches data backup | Could it be detached or restored from an older point? |
| KEK/key versions | Retain dependent versions | Is backup's v6 still usable? |
| Identity/IAM | Restore least privilege | Does it tempt granting region-wide admin? |
| KMS/HSM backend | Available at DR site per contract | Does primary region loss break key calls? |
| Audit/approval | Valid recovery evidence | Is there a fallback audit path if primary region dies? |
| Restore validation | Decryption and integrity pass | Any wrong-tenant or mismatched data restored? |

**Real RTO** is how long the entire dependency chain takes to recover, not merely object-storage restore time. **Key-metadata RPO** cannot be chosen independently from data RPO if DEKs rotate constantly; design consistent checkpoints/manifests or immutable stores to keep pairs aligned.

### 16.1. “Last Backup Succeeded” Is Insufficient

A dashboard showing `backup_status=success` may confirm only ciphertext storage. Track **restore success**: DR services decrypting sample objects and verifying integrity using right keys/metadata under least-privilege policies.

## 17. Rotation, Rewrap, and Backward Compatibility with Old Backups

**Key rotation** switches which key handles new operations per policy. **Rewrap** re-encrypts DEKs under another KEK without necessarily re-encrypting bulk data. **Re-encryption** decrypts and re-encrypts data under a new DEK/algorithm, carrying its own costs and boundaries.

Example timeline:

```text
Day 1: Object A -> DEK A -> wrapped under KEK v1
Day 2: Rotate active KEK to v2
Day 3: Object B -> DEK B -> wrapped under KEK v2

Day 1 backup still needs v1 to unwrap DEK A unless rewrapped.
Day 3 backup needs v2.
```

Never delete v1 immediately upon creating v2 while historical objects/backups depend on it. Older keys may shift to **decrypt/unwrap-only** where supported, barred from protecting new data; however, compromised keys require stronger measures than changing active state alone.

### 17.1. Rewrap Requires a Migration Journal

When rewrapping millions of DEKs, crashes can interrupt mid-batch. Track per-object/version state, run idempotently, safeguard backups, and keep old keys until all required records migrate or dependencies clear. Restore tests must cover **unmigrated, migrated, and in-flight objects**.

### 17.2. When Algorithms or Formats Change

Older backups may hold ciphertexts from legacy algorithms or metadata schemas. Recovery must maintain trusted decoders across data lifetimes or execute migration plans. Avoid leaving unmaintained legacy crypto parsers in production with broad privileges; isolate controlled migration paths and convert data to modern formats.

## 18. Crypto-Shredding vs. Backup Requirements

**Cryptographic erasure** destroys decryption capability (e.g., purging required key material) as part of data deletion when supported by threat models and crypto schemes. This inherently conflicts with keeping key backups forever: if a key copy can still be restored, matching data may remain decryptable.

Designs must state clearly:

1. When must key backups be kept because data remains within legal/business retention?
2. When can keys be destroyed without violating recovery needs or other obligations?
3. Which offline/DR copies, wrapped DEKs, escrow shares, and HSM backups must be purged at key end-of-life?
4. Do datasets share one KEK while requiring independent tenant/document deletion?
5. Can you prove all remaining decryption paths within your control were invalidated?

Never claim “data deleted” after deleting one alias or deleting a key in one region while replicas, backups, or escrows stay active. Conversely, sharing one KEK across too many tenants means deleting one tenant's key impacts unrelated tenants. **Key-hierarchy granularity governs independent deletion and recovery.**

## 19. Runbook A: Recovering from Single-Region Loss

### 19.1. Context

Region A hosts active APIs and KMS/key replicas; data backups replicate to Region B. An incident makes Region A unreachable. The goal is failing over authorized workloads to DR while preserving key material, metadata, permissions, and tenant isolation.

### 19.2. Controlled Recovery Sequence

1. **Activate incident/DR per authority:** assess impact, regional scope, RTO/RPO, and decision owners.
2. **Freeze dangerous actions:** never create a new key with the same alias assuming it decrypts old data; halt unneeded delete/rotate jobs amid uncertainty.
3. **Verify recovery identity:** use an identity/approval channel operable during primary-region loss; check quorum and record evidence.
4. **Select matching data backup and manifest:** verify integrity, versions, ciphertexts, and wrapped DEKs.
5. **Verify DR key capability:** confirm key replicas or supported restore paths hold matching keys/versions and usage policies.
6. **Grant least privilege to DR workloads:** never copy a production admin role region-wide; scope decrypt/unwrap strictly as approved.
7. **Restore into an isolated environment:** test first on synthetic or approved sample data; verify tenants and integrity.
8. **Reconcile state:** identify transactions/key rotations occurring after the backup RPO; never present stale data as current without reconciliation.
9. **Conditional promotion:** cut over traffic only after permissions, audits, health, and business decryption pass.
10. **Postmortem:** measure real RTO/RPO, decryption errors, version mismatches, temporary grants—then revoke recovery rights and update runbooks.

### 19.3. “The Key Exists in DR” Is Never Sufficient

A key replica may exist while workloads lack grants/policies or encryption contexts fail restoration. Conversely, granting a DR role `decrypt all keys` for speed achieves technical recovery while breaking least privilege. Test both **valid data readability** and **unauthorized data denial**.

## 20. Runbook B: Accidental Key Deletion or Loss of Key Usability

### 20.1. Distinguish Alias Deletion, Disabling, Scheduled Deletion, and Destructive Deletion

First identify the cause:

| Symptom | Possibility | Verification action |
|---|---|---|
| API cannot find alias | Alias moved/deleted; key still exists | Look up authoritative key ID/version |
| KMS denies operation | Key disabled, wrong grant, or policy edited | Inspect key state and effective rights |
| Key pending deletion | Provider recovery window may exist | Check conditions and make urgent decision |
| Key permanently deleted | No material left at authority | Check whether usable backups/replicas actually exist |
| Imported key material expired | Imported material unusable | Check restore contract and key origin |
| Wrapped DEK lost | No path to recover DEK | Restore matching manifest/DEK |

Never treat `create new key with same name` as a fix for old ciphertexts. New keys hold different key material; reusing names or aliases cannot decrypt historical data.

### 20.2. Response Steps

1. Halt rotation/deletion automation causing impact, preserve audits, and identify key ID/version.
2. Classify severity: mere alias/policy bug or genuinely missing key material?
3. Identify impacted backup sets, tenants, DEKs, and datasets.
4. If the platform offers supported key recovery, trigger via approval within deadlines; never seek off-policy export workarounds.
5. If using wrapped backups or HSM recovery, execute in an isolated environment verifying integrity/metadata and permissions.
6. Test decrypting samples and inspect real data per privacy controls.
7. Restore least privilege and return service under approved gates.
8. Audit the automation behind the accidental deletion; add deletion guardrails, alerts, reviews, and drills.

**Limitation:** if key material was irrecoverably purged and no valid backup/replica exists, **there may be no path to decrypt ciphertexts**. Never promise “brute-force recovery” or recovery via minting a new key. Incident reports must state data-loss realities honestly.

## 21. Runbook C: Suspected Key Exposure or Unauthorized Use

When evidence suggests a key may be exposed, the solution is not “grab the best backup and restore.” A backup of the **same key material** still carries risk if attackers know or can use that key.

### 21.1. Response Decision Chain

1. **Scope:** key type, scope, version, suspected exposure window, consuming systems, and dependent data.
2. **Preserve evidence:** KMS/HSM audits, IAM/control-plane events, minimized service logs, request correlations, grant changes.
3. **Contain abuse:** revoke principals, grants, sessions, or usage rights; weigh disabling/quarantining keys against operational impact.
4. **Separate use cases:** block new signing under suspected compromised signing keys; decrypting historical data may require tightly guarded transition paths.
5. **Mint fresh key material via trusted authority:** design controlled rotation/rewrap or re-encryption rather than reusing exposed material.
6. **Assess readable data or forgeable signatures:** swapping keys does not erase what attackers already read or copied.
7. **Update verifier trust:** for signing keys, update trust stores, valid key lists, check historical signatures, and revoke as needed.
8. **Post-incident verification:** old keys cannot execute unauthorized new ops; new keys are narrowly scoped; needed data stays decryptable through transition paths.
9. **Postmortem:** how the key leaked, which backups are impacted, and whether recovery wrapping keys or permission designs need rotation/change.

### 21.2. For Signing Keys, Recovery May Require a Different Key

Losing a signing key without compromise differs sharply from signing key takeover. On pure loss, restoring the same key per policy may preserve continuity and trust. On takeover, **restoring the key to keep signing is unsafe**; replace key identity, update trust, coordinate verifiers, and handle prior potentially forged signatures.

### 21.3. For Encryption Keys, Changing Keys Does Not Erase Exposed Data

Re-encrypting stored data reduces future reliance on old keys yet cannot vanish ciphertexts or plaintext attackers already downloaded. Backup security therefore requires controlling who can read **both data backups and key backups**, not merely rotating keys.

## 22. Key Recovery vs. Access Credential Recovery

API keys and passwords mainly govern **authentication**, not decrypting historical data. When an API key is lost or suspected exposed, the right action is normally **revoking and issuing a fresh key per principal/scope**, not storing plaintext copies of every API key “for recovery.”

| Secret type | Proper recovery | What never to do |
|---|---|---|
| User password | Reset/account recovery via auth workflow | Store retrievable plaintext passwords |
| Integration API key | Rotate/reissue, update clients safely | Email or ticket old keys |
| Service account token | Fetch fresh token or rotate credential | Fall back to shared admin token |
| SSH private key | Issue new keypair or recover per specific trust policy | Restore compromised key into blind trust |
| Long-lived data encryption key | Backup/replication/rewrap to retain decryptability | Delete keys before migrating dependent data |
| Signing private key | Distinguish loss vs. compromise; manage trust transitions | Restore compromised key to keep signing |

Never conflate end-user “forgot password” flows with HSM root key recovery. Authority levels, approver counts, testing, and postmortem rigor differ completely.

## 23. End-to-End Case Study: Encrypted Records Platform

### 23.1. Initial Architecture

A hypothetical medical-records platform (using synthetic exercise data) stores ciphertexts in object storage, metadata in a database, and KEKs in KMS. Each record uses a DEK. Data backups replicate to Region B, yet operations never rehearsed key recovery. One `backup-admin` account simultaneously holds `kms.decrypt` across all tenant keys and read access to every backup.

**Problem A — availability:** when primary region fails, data survives in B yet KMS keys/grants may be unusable. **Problem B — confidentiality:** compromising `backup-admin` combines ciphertexts and decrypt rights across tenants. **Problem C — lifecycle:** when rotating KEKs, the team plans to delete old versions because “we have a new key,” despite old backups holding DEKs wrapped by earlier versions.

### 23.2. Architectural Objectives

- Scope keys appropriately per tenant/object so one key cannot expose the whole platform when strong isolation is required.
- Separate IAM/control-plane boundaries between data backups and key recovery.
- Store and restore key versions, wrapped DEKs, encryption contexts, and manifests as aligned pairs.
- Never export plaintext key material to backup workers; if using HSM/KMS managed replication, verify actual platform guarantees.
- Enforce multi-party approval for high-privilege recovery, audited where operators cannot easily delete trails.
- Test DR via synthetic decryption and cross-tenant negative tests.
- Never delete versions still needed by historical data/backups on rotation; require dependency reviews before deletion.

### 23.3. Proposed Design

```mermaid
flowchart LR
    U[Tenant-scoped user] --> API[Document API / PEP]
    API --> K[Scoped KMS/HSM KEK]
    API --> DB[(Metadata + wrapped DEK)]
    API --> OBJ[(Ciphertext)]
    DB --> BDATA[(DR metadata backup)]
    OBJ --> BDATA
    K --> BKEY[Managed key replica / recovery capability]
    BKEY --> DRK[DR key boundary]
    BDATA --> R[Isolated DR restore]
    DRK --> R
    AR[Approver quorum] --> CTRL[Recovery control plane]
    CTRL --> R
    R --> T[Decrypt + integrity + tenant tests]
    CTRL --> AUD[(Independent audit)]
    T --> AUD
```

Crucially, **“having an independent copy” does not mean “decryptable”**; and **“decryptable” does not mean “authorized actor only.”** Runbooks must verify both properties.

### 23.4. Point-in-Time DR Scenario

| Point | Event | Risk |
|---|---|---|
| T0 | Document A encrypted; wrapped DEK uses KEK v2 | Recovery requires v2 |
| T1 | Backup `set-17` stored in B | Data/ciphertext alone is insufficient |
| T2 | KEK rotated to v3 | Never delete v2 while backups depend on it |
| T3 | Document B encrypted with KEK v3 | Recovery requires v3 |
| T4 | Backup `set-18` stored | Needs metadata for both v2 and v3 to restore A and B |
| T5 | Region A unavailable | DR needs key capability and policies in B |
| T6 | Operator selects `set-18` restore | Verify manifest and versions before promoting |
| T7 | DR test reads A and B | Passes only with exact versions, context, and IAM |

If a key is pending deletion or marked compromised at T6, **never** restore it to active status just to make tests turn green. Resolve according to root cause, security rules, and approved authority.

### 23.5. Review Team Decision Matrix

| Decision | Proposed approach | Required evidence |
|---|---|---|
| KEK storage | KMS/HSM with verified recovery capability | Key-type contracts, regional-loss DR drills |
| Data backups and key replicas | Separate permission and account boundaries | IAM negative tests and account/region loss tests |
| Old version handling | Retain while ciphertexts/backups depend | Dependency inventory and historical restore tests |
| Recovery approval | Dual control for privileged recovery | Tests blocking self-approval and forged approvals |
| DR decrypt path | Narrow tenant/scope workload identity | Positive and cross-tenant negative tests |
| Recovery audit | Independent sink with integrity/retention | Tests proving operators cannot delete audits |
| KMS errors in DR | No plaintext or arbitrary-key fallback | Fault injection and service-deferral runbooks |

## 24. Verification: Proving Backups Actually Recover

A trivial test like “backup blob exists” checks only storage. Key recovery requires verifying at least:

1. **Completeness:** data, wrapped DEKs, manifests, encryption contexts, and key versions are all present.
2. **Integrity:** ciphertexts, metadata, and backups were not altered illegitimately.
3. **Confidentiality:** key backups leak zero plaintext to unauthorized roles.
4. **Availability:** primary-region loss still retains a supported key-usage path.
5. **Correct authorization:** only exact scoped principals can decrypt.
6. **Lifecycle:** old versions work per retention; revoked/compromised keys never auto-activate.
7. **Operational readiness:** procedures, quorums, audits, RTO/RPO, and rollbacks are tested.

### 24.1. Positive/Negative Test Matrix

| Test ID | Scenario | Oracle |
|---|---|---|
| KEY-01 | Data backup + matching key/version/context | Test data decrypts with valid integrity |
| KEY-02 | Restore backup missing wrapped DEK | Returns zero plaintext; reports missing dependency |
| KEY-03 | Wrong KEK version used | Unwrap fails in a controlled manner |
| KEY-04 | Encryption context changed to tenant B | Authenticated decryption/authorization denies |
| KEY-05 | Single operator requests root key restore | Blocked by quorum/approval policy |
| KEY-06 | Approver self-approves a second time | Workflow rejects per dual control |
| KEY-07 | Backup worker attempts to export key material | KMS/HSM/IAM denies |
| KEY-08 | Backup worker attempts to decrypt other tenant's data | Denied at point of use |
| KEY-09 | Manifest version metadata tampered | Integrity check catches or restore denies |
| KEY-10 | Recovery store holds tampered backup blob | Protection detects; never promotes |
| KEY-11 | Primary region lost | DR test decrypts sample within approved RTO/RPO |
| KEY-12 | DR policies/grants missing or overly broad | No admin bypass; IAM tests catch drift |
| KEY-13 | Old key version still used by historical backup | Old backup restores cleanly per retention |
| KEY-14 | Compromised key requested for reactivation | Workflow denies/quarantines per incident policy |
| KEY-15 | Expired recovery token | Control plane denies; refuses stale token |
| KEY-16 | Runtime service tries calling restore/export | Denied; valid scoped decrypts still succeed |
| KEY-17 | Alias deleted accidentally while key intact | Recovery restores reviewed mapping without forging new key material |
| KEY-18 | Recovery audit sink unavailable | Approved backup evidence or appropriate deferral |
| KEY-19 | Restoring tenant A data under identity B | Never reads/discloses A's plaintext |
| KEY-20 | Restore output routed to serving zone pre-validation | Release gate blocks promotion |
| KEY-21 | Rewrap interrupted mid-batch | Both migrated and unmigrated data read accurately per version |
| KEY-22 | Crypto-shredding deletion requested | Key backups/replicas handled per policy and proven scope |
| KEY-23 | Backup corrupted concurrently with primary loss | DR catches corruption pre-promotion; refuses unverified data |
| KEY-24 | Restore-privileged user tries deleting audits | Denied at audit storage/control plane |

### 24.2. Positive Tests Must Run for Real

Never pass a system just because unauthorized calls fail. Run at least one **isolated recovery rehearsal from real backups** using synthetic or approved sample data, checking real algorithms/versions and permissions. Mocking `decrypt() => success` never verifies KMS/HSM restore capability.

### 24.3. Separate “Has Key” from “Has Permission”

Tests must verify both sides:

```text
Given:  DR key capability restored and integrity verified.
When:   authorized DR workload decrypts approved test object.
Then:   decrypt succeeds with matching metadata and verified plaintext.

When:   unrelated tenant workload tries same object.
Then:   authorization and/or KMS policy denies the operation.
```

If DR restores under a root account able to access every tenant, passing decryption does not prove production policies are safe. Test using identities matching post-promotion production paths.

## 25. Observability and Audit Evidence for Key Recovery

Recovery is a high-privilege action requiring trails of **who requested**, **who approved**, **which key/version**, **target environment**, **reason**, **state**, and **outcome**. However, audits must never contain plaintext key material, unnecessary sensitive wrapped blobs, or recovery shares.

### 25.1. Illustrative Audit Schema

```json
{
  "schema_version": 1,
  "event_type": "key_recovery.authorization_decision",
  "event_id": "audit_evt_72",
  "occurred_at": "2026-12-03T08:00:00Z",
  "recovery_operation_ref": "recovery_op_33",
  "requested_by": "operator_ref_6",
  "executed_by": "recovery_workload_ref_2",
  "key_ref": "customer_kek_ref",
  "key_version": "v6",
  "source_backup_ref": "backup_set_17",
  "target_environment": "isolated-dr",
  "approval_policy_ref": "dual_control_policy_v3",
  "approval_result": "allowed",
  "decision_source": "recovery-control-plane",
  "outcome": "authorization_only",
  "correlation_id": "corr_901"
}
```

This is synthetic data. An `authorization_decision` event does not prove the key was imported or data decrypted. Emit separate semantically accurate events for `restore_started`, `restore_persisted`, `validation_passed/failed`, `promoted`, `access_grant_changed`, `key_disabled`, and `key_destroyed`.

### 25.2. Metrics to Monitor

| Metric | Question answered | Caution |
|---|---|---|
| Backup/replication age | Are key backups/replicas current per strategy? | Timestamps alone never prove restore succeeds |
| Restore rehearsal age and pass rate | When was real decryption last verified? | Synthetic tests differing from prod policies have limited value |
| Key version coverage | How many key versions still have dependent ciphertexts? | Must include historical data backups |
| Metadata/data backup mismatch | Are any backup sets missing wrapped DEKs/manifests? | Reconcile consistency |
| Recovery approval anomalies | Out-of-hours, out-of-scope, or under-quorum requests? | Signal to investigate, not automatic proof |
| Unauthorized decrypt/export attempts | Which workloads probe beyond scope? | Never log keys/plaintext during investigation |
| KMS availability/latency | Can DR reach the right key service? | Reachable KMS doesn't guarantee valid grants |
| Key scheduled-deletion events | Are critical keys queued for deletion? | Enforce dependency checks and early alerts |
| Audit pipeline gaps | Are recovery actions missing evidence? | Empty log queries don't prove zero actions occurred |
| Measured RTO/RPO | Did recovery meet commitments? | Must encompass data, keys, policies, and validation |

### 25.3. Control-Plane Audits Are Separate

Alongside recovery app logs, monitor IAM/grant changes, key policies, aliases, disable/delete states, retention locks, and audit deletion rights. If an operator can widen restore rights and wipe decision logs, accountability collapses even if app logs record every unwrap cleanly.

## 26. Rollout, Change Management, and Deletion Guardrails

Adding key backup features introduces major risk if permissions roll out wrongly or key material lands in weakly protected zones. Deploy via gated stages:

1. **Inventory and impact analysis:** list key/data dependencies, owners, RPO/RTO, and actual platform capabilities.
2. **Design and threat model:** define recovery method, trust boundaries, permissions, quorums, and account/region compromise risks.
3. **Security review:** verify non-export constraints, wrapping policies, storage locations, audits, retention, and rejected alternatives.
4. **Synthetic rehearsal:** restore synthetic datasets from backup, validating both positive and negative authorization.
5. **Restore dry run under dependency loss:** simulate primary region/control-plane loss and measure RTO/RPO.
6. **Canary and monitoring:** enable policies for a scoped key cohort; check effective permissions and lag.
7. **Approved production rollout:** update policy versions, owners, runbooks, alerts, and stop conditions.
8. **Periodic drills:** re-run whenever changing KMS/HSM, key types, regions, IAM, metadata schemas, backup tooling, or key custodians.

### 26.1. Deletion Gate for Keys

Before allowing permanent deletion of high-impact keys, workflows should check:

```text
request_delete(key_ref):
    require(verified_actor_and_delete_authority())
    require(approved_change_and_required_quorum())
    dependencies = authoritative_ciphertext_dependency_inventory(key_ref)

    if dependencies.unknown_or_nonempty():
        return BLOCKED("Dependent data or metadata not resolved")
    if active_recovery_or_incident_hold(key_ref):
        return BLOCKED("Recovery or incident hold")
    if retention_or_legal_policy_requires_key(key_ref):
        return BLOCKED("Retention obligations")

    schedule_delete_with_protection_and_audit(key_ref)
    return PENDING_DELETION
```

This is design pseudocode, not an off-the-shelf API. Dependency inventories can be incomplete; explicitly define handling for “unknown.” Never treat an app table returning `zero rows` as safe proof to destroy a key if offline backups still require it.

### 26.2. Recovery Rollback

If a restore brings back wrong data or wrong policies, rolling back never means copying DR admin keys into production. Keep the environment `isolated` until verified; cancel the recovery session, revoke temporary grants, purge test-zone plaintext per policy, and retain audit trails. For changes causing external effects, assess impact instead of assuming one undo suffices.

## 27. Common Mistakes and How to Fix Them

| Mistake | Why dangerous | Redesign |
|---|---|---|
| Backing up encrypted DB without keys | Data survives yet stays undecryptable | Back up manifests/DEKs/versions and matching recovery capability |
| Storing plaintext key copies in the data bucket | One bucket read exposes data and keys | Wrapped backups/managed recovery; separate roles and storage |
| Treating key ID or alias as key material | Recreating a key with the same name cannot decrypt old ciphertext | Preserve exact key material/versions and immutable metadata |
| Backup status success = restore success | Decryption path untested | End-to-end rehearsals in isolated environments |
| One admin both exports keys and reads all backups | Breaks separation of duties | Dual control, narrow roles, independent audits |
| Posting recovery shares in tickets/wikis | Leaks shares and destroys quorum | Separate custody, tight access, controlled procedures |
| Exporting non-exportable keys via workarounds | Breaks design boundaries and platform guarantees | Use KMS/HSM-supported replication/recovery |
| Rotating KEK and deleting old key immediately | Locks historical backups and wrapped DEKs | Dependency inventory, rewrap/migration, old-version tests |
| Restoring suspected compromised keys into use | Attackers can still use old material | Incident response, revoke/quarantine, mint fresh keys |
| DR IAM grants wildcard decrypt across tenants | One DR incident exposes bulk data | Scope policies by context, identity, and tenant |
| Restoring without encryption context/AAD | Decryption fails, tempting teams to drop checks | Complete backup metadata, fail secure |
| Neglecting signing keys or trust stores | Keys exist yet verifiers distrust them or trust stolen keys | Dedicated key rollover/trust transition plans |
| Keeping key backups in same production account | One account takeover wipes both | Administrative isolation, retention, proper copies |
| Relying on unanchored hashes next to backups | Attacker alters both blob and hash | Authenticated backups and protected integrity records |
| Never measuring real RTO/RPO | DR exists on paper yet misses recovery targets | Full dependency-chain rehearsals |
| Reporting recovery done upon key import | Data/permissions/tenants may still be wrong | Verify decrypt + integrity + negative authorization |
| Deleting key in one region and claiming crypto-shredded | Replicas/escrows can still recover | Manage all decryption paths; document proof limits |
| Sharing backup keys across staging/dev | Cross-environment blast radius | Separate keys and permissions per environment |

## 28. Practical Exercise: Designing Backup/Recovery for a Multi-Tenant System

### 28.1. Scenario

A SaaS platform encrypts 4 million multi-tenant documents. Each document uses a DEK; all DEKs are wrapped by a KEK in KMS inside Region A. Object storage and databases back up nightly to Region B, without key-recovery drills. Operations rotates KEKs quarterly and plans to delete old key versions as soon as the new key activates to save cost. One `backup-admin` service account can read all data backups, call KMS decrypt, edit IAM, and delete logs. Metadata backup files sometimes omit the wrapping key version. Some customers require deletion post-retention, alongside service RPO/RTO SLAs.

**Tasks:**

1. Draw data flows and trust boundaries for DEKs, KEKs, wrapped DEKs, ciphertexts, metadata, data backups, key recovery, and audits.
2. Write **at least eight security invariants** covering secrecy, availability, tenant isolation, approvals, integrity, and lifecycle.
3. List dependencies required to restore documents from `backup-set-X`; explain why ciphertext plus a KEK alias is insufficient.
4. Analyze at least **six attack paths** involving `backup-admin`, CI, KMS policies, metadata, the DR region, and recovery shares.
5. Compare managed KMS replication, wrapped key backups, and HSM backups; note which provider guarantees must be verified.
6. Design a permission matrix for data backup workers, key custodians, approvers, recovery executors, application workloads, and auditors.
7. Propose how to retain old key versions across rotations, implement journaled rewrapping, and define safe key-deletion gates.
8. Write runbooks for Region A loss, accidental key deletion, and suspected key compromise, explicitly stating when old keys **must not** return to active service.
9. Design **at least 12 test cases**, covering missing manifests, wrong key versions, wrong context, cross-tenant restores, spoofed quorums, KMS outages, tampered backups, and compromised keys.
10. Define full-chain RPO/RTO and how to measure it via rehearsals rather than backup-success dashboards.
11. Propose a key-backup retention policy serving data retention and crypto-shredding, noting what cannot be proven.
12. Write release-gate conditions, audit evidence, and handling when recovery prerequisites are unmet.

### 28.2. Reference Guidance

The team must preserve access to **exact key versions** per ciphertext while ensuring runtime/backup operators cannot export or decrypt all data. Inventory metadata and dependency graphs before deleting old keys; unknown backup dependencies bar “safe deletion.” Test DR against real or faithful KMS/identity/policy setups using synthetic data plus cross-tenant negative tests. For suspected key compromise, restoring the same key leaves exposure intact; follow incident response and establish fresh trusted material. Align data deletion policies with key-backup retention: as long as recoverable backups can unlock data, full erasure cannot be claimed.

## 29. Architecture and Operations Review Checklist

- [ ] Distinguished key types: DEK, KEK, root, signing, credential—no one-size-fits-all runbook.
- [ ] Inventoried key IDs/versions, purposes, scopes, origins, protections, owners, and data dependencies.
- [ ] Data backups retain wrapped DEKs, metadata formats, encryption contexts, and manifests.
- [ ] Key recovery capabilities verified against key types, regions, providers, and non-exportable modes.
- [ ] Key backups never expose plaintext to workloads, CI, tickets, logs, or unauthorized environments.
- [ ] Ciphertext backups and key recovery sit in separate permission and failure domains per threat model.
- [ ] Effective IAM/KMS/HSM rights for decrypt/unwrap/export/import/restore/delete reviewed.
- [ ] Routine backup roles cannot unilaterally restore/decrypt all data or delete audits.
- [ ] Recovery rights require approvals/quorums, strong auth, and per-operation scoping.
- [ ] Recovery shares/custodians, if used, are protected and rehearsed independently.
- [ ] Key version/alias policies preserve decryptability of historical data backups.
- [ ] Rewrap/re-encryption and verification workflows exist prior to deleting old keys.
- [ ] Compromised keys are segregated rather than restored into active trust.
- [ ] Signing key rollovers/trust transitions designed separately where signatures are used.
- [ ] Tested backup and metadata integrity against manifest or key-version tampering.
- [ ] Rehearsed region/account/metadata loss using real DR sources.
- [ ] Verified authorized decryption and **denied** cross-tenant/out-of-scope decryption.
- [ ] Measured RPO/RTO end-to-end across data, keys, policies, approvals, validation, and traffic promotion.
- [ ] Alerts configured for key deletions, policy/grant changes, backup lag, missing versions, and restore failures.
- [ ] Recovery audits authenticate producers, actors, approvals, keys/versions, environments, and outcomes without key material.
- [ ] Restore operators/custodians cannot edit or delete audits under routine rights.
- [ ] KMS/approver/metadata failures fail securely without plaintext or superuser fallbacks.
- [ ] Backup retention and key deletion align with data lifecycles and legal retention/deletion duties.
- [ ] Evaluated crypto-shredding across replicas/offline copies/escrows without claiming deletion while keys remain usable.
- [ ] Dedicated runbooks exist for unavailability, accidental deletion, and suspected compromise with clear owners and triggers.
- [ ] Release gates, rehearsal results, limitations, and re-test triggers recorded when providers or schemas change.

## 30. Key Takeaways

**Key backups are valuable only when they yield valid, verifiable recovery without compromising key security.** Plaintext copies or global decryption rights can turn backups into an attack vector worse than production; conversely, ciphertext backups save nothing if the right KEK/DEK, metadata, encryption context, or version is lost.

Start from **key hierarchies, threat models, invariants, and data dependencies**, then choose managed KMS/HSM recovery, replication, wrapped backups, or escrow suited to real guarantees and consequences. Separate backup, approval, restore, and decrypt authority; protect integrity, audits, and retention; test regional loss and real restores in isolated environments—covering both permitted reads and cross-tenant denials. When a key is suspected compromised, restoring an old copy never replaces revocation and fresh trust. When data must be erased, surviving key backups constrain what deletion claims can be made.

Ultimately, prove that **legitimate data recovers on time for authorized principals, while compromised operators or workloads cannot turn recovery stores into universal decryption power**. That is where availability, least privilege, defense in depth, and secure defaults meet in secrets management.
