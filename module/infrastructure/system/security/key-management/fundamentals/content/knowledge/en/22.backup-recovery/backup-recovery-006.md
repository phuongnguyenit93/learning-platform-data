# Key Restore: Securely Restoring Cryptographic Keys to Recover Data and Services

> **Chapter:** Backup and recovery  
> **Lesson:** Key restore  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Scenario: Data Backups Exist Yet Cannot Be Unlocked for Recovery

A document archival platform consists of three components:

- Object storage holding ciphertext of invoices and backups.
- Each object uses a **Data Encryption Key (DEK)**; the DEK is wrapped by a **Key Encryption Key (KEK)** inside KMS.
- The service's private signing key resides inside an HSM to sign manifests and documents.

A data center outage takes the primary HSM partition offline. Operations locates the newest ciphertext backup, yet:

1. The backup contains only ciphertext and wrapped DEKs.
2. The KEK needed to unwrap DEKs remains trapped inside the lost HSM's security domain.
3. An older HSM backup lacks a manifest indicating which key versions it holds.
4. The holder of part of the backup credentials is on leave; another person holds restore permissions yet lacks approval authority.
5. The new backup was never restore-tested inside an independent environment.

The data still exists, yet the system cannot prove decryption capability. This is a **key recovery failure**: data backups are insufficient without key material or a valid key access path.

> **Principle:** A backup has recovery value only when you can restore **the exact key version, exact metadata, exact permissions, and exact trust context**, then prove through practical verification that required data can be decrypted/verified.

### Learning Objectives

After this lesson, you can:

1. Distinguish key material backup, ciphertext backup, wrapped DEKs, key metadata, KMS replication, and key escrow.
2. Design key backup/restore tailored to key type, custody boundary, provider, and RTO/RPO requirements.
3. Understand why backing up unencrypted raw keys or co-locating them with ciphertext can break all key protection.
4. Determine the restoration order across the key hierarchy: root/wrapping keys, KEKs, DEKs, and data.
5. Design quorum, split knowledge, dual control, and separation of duties.
6. Restore keys in KMS/HSM without assuming all providers support identical export/import behavior.
7. Verify integrity, provenance, version, algorithm, key attributes, and dependency metadata prior to restoration.
8. Handle lost keys, HSM failures, unavailable KMS accounts/regions, corrupted backups, or compromised keys.
9. Read a Java 17 example verifying manifest signatures and backup artifact digests before passing to specialized restore workflows.
10. Create runbooks, DR drills, audit evidence, and acceptance criteria proving key restore actually works.

---

## 2. What is Key Restore?

**Key restore** is the process of restoring the usability of a key or key hierarchy that was backed up/replicated/escrowed per policy, inside an approved environment and access scope.

Goals may include:

- Restoring **the exact key material** to decrypt historical ciphertext.
- Restoring an HSM key object alongside required attributes/permissions.
- Restoring metadata and wrapping paths to unwrap DEKs.
- Restoring trusted public keys/certificates to verify signatures.
- Migrating keys into an HSM/KMS recovery boundary via provider-supported mechanisms.
- Restoring key access permissions after credentials or grants are lost.

**Restore does not necessarily mean creating a new key.** When fresh material is required due to old key compromise, that is key replacement/rotation and migration; restoring an old compromised key can heighten risk.

### 2.1. What May Need Restoration

| Component | Role | Examples |
|---|---|---|
| Key material | Bytes or key objects needed for crypto operations. | AES KEK, RSA private key, HSM object. |
| Key identity/version | Selects the exact historical key. | Immutable KMS key ID, material version. |
| Key attributes | Restricts usage and exportability. | Sign, Decrypt, Wrap, non-exportable. |
| Wrapping hierarchy | Unlocks protected key layers. | Backup wrapping key/security domain. |
| Envelope metadata | Links ciphertext to keys. | Wrapped DEK, key ID, algorithm, AAD version. |
| Certificates/trust | Verifies identity/signatures. | Certificate chain, public key, trust anchor. |
| IAM/grants/policies | Lets authorized workloads/operators use keys. | KMS key policy, HSM role, restore permissions. |
| Provenance/audit | Proves origin and actions. | Backup manifest, approvals, restore events. |
| Configuration | Restores key routing and provider integration. | Alias mapping, region, partition, endpoint policy. |

Restoring key material while omitting key attributes can produce an overly permissive key. Restoring ciphertext without AAD schemas/versions can cause AEAD verification to fail.

### 2.2. Restore Differs from Backup, Replication, and Recovery

- **Backup:** creating a protected copy for use when the original fails/is lost.
- **Replication:** maintaining copies in another system/region; may replicate errors or deletions.
- **Escrow:** storing keys or recovery capabilities under separate custody, typically with access controls and quorum.
- **Restore:** using backups/replicas/escrow to regain usability.
- **Disaster recovery (DR):** the complete workflow restoring services, data, identities, networks, metadata, and key dependencies.
- **Key replacement:** generating new key material and migrating operations/dependencies; not equivalent to restoring the same old key.

An online replica does not prove independent backups exist. If ransomware or a compromised admin deletes both primary and replica, that copy may not enable recovery.

### 2.3. Restore Can Fail Even When the Backup File Exists

A byte-valid backup artifact can still be unusable because:

- The backup wrapping key was lost.
- The HSM backup domain is incompatible.
- The material version is unsupported by the provider.
- Key attributes were restored incorrectly.
- The KMS principal lacks unwrap permissions.
- Envelope metadata or AAD versions were lost.
- Certificates/trust chains expired or were revoked.
- The backup is corrupted, incomplete, or substituted.
- Quorum custodians cannot be assembled.
- The backup is too old relative to RPO.

Hence, **file exists ≠ key recoverable ≠ service recoverable**.

---

## 3. Key Backup Is Not Identical Across All Key Types

### 3.1. Classification by Key Purpose

| Key Type | Content to Back Up/Restore | Special Risks |
|---|---|---|
| Symmetric DEK | Material or encrypted/wrapped DEK, object mapping. | Raw DEK exposure exposes corresponding data. |
| Symmetric KEK | HSM/KMS-protected key or provider-supported recovery. | Large blast radius; may protect numerous DEKs. |
| Root/wrapping key | Recovery domain/backup key/escrow per design. | Losing root can render all underlying backups unusable. |
| Asymmetric private key | Protected private key object or HSM backup. | Unauthorized export breaks non-exportability/custody. |
| Public key | Public material, key ID, issuer binding, and metadata. | Trust substitution, wrong issuer/version. |
| CA private key | Strict HSM backup/ceremony and recovery controls. | Can impact the entire PKI. |
| HMAC secret | Protected secret backup and distribution to verifiers. | Verifiers can also generate MACs. |
| TLS private key | Keystore/HSM recovery and certificate mapping. | Endpoint impersonation if exposed. |
| Derived keys | Master key/derivation context or controlled regeneration. | Missing salt/info/version prevents accurate derivation. |
| Password-derived keys | Password verifier/salt/parameters or encrypted data key schemes. | Not all derived keys are recoverable if passwords are lost. |

Never back up all keys under a single generic policy. A public key can reside in a controlled repository; a non-exportable KEK requires HSM/KMS-specific backup mechanisms.

### 3.2. DEK Backup and KEK Backup Differ

In envelope encryption:

```text
Plaintext
  |
  | AEAD Encrypt with DEK-A
  v
Ciphertext ------------------------------+
                                         |
DEK-A -- Wrap with KEK-v5 --> Wrapped DEK|
                                         v
                               Envelope metadata
```

Backing up ciphertext and wrapped DEKs while **losing KEK-v5** may leave applications unable to unwrap DEK-A.

Backing up the KEK while losing wrapped DEKs or mappings between objects/versions and DEKs can also prevent object recovery.

**Back up the dependency relationships too**, not merely the raw bytes of each piece.

### 3.3. Derived Keys Need Not Be Stored Individually

A key derived via HKDF can be regenerated if you retain:

- Protected master key/IKM.
- Salt (if required).
- `info`/domain separation.
- Algorithm/parameter version.
- Context/tenant/resource binding.

However, if the master key is lost or compromised, all derived keys are affected. Never write master keys or passwords into manifests to "help restore".

### 3.4. Public and Private Keys Have Distinct Backup Needs

Public keys can generally be stored in multiple locations for verification. Private keys require strict custody/backups. If a private key is non-exportable, restore may require **HSM-native backup/replication** instead of exporting PEM files.

Never assume a private key restored from an HSM backup can move to any arbitrary vendor/model.

---

## 4. Security Principles for Key Backup

### 4.1. Protect Backup Keys Independently of Data

A weak design:

```text
backup.zip
  ├── encrypted-data.tar
  └── plaintext-kek.bin
```

Anyone acquiring the backup unlocks both data and keys.

A separated design:

```text
Encrypted data backup  -> storage backup domain
Key backup artifact    -> separate protected key backup domain
Recovery authority     -> independent custodians/quorum
Restore credentials    -> separate identity and approval system
```

The goal is preventing any single compromise from gaining **ciphertext + keys + restore authority**.

### 4.2. Least Privilege and Separation of Duties

Permissions to separate:

- Restore requester.
- Restore approver.
- Backup artifact custodian.
- HSM/KMS recovery domain controller.
- Target service operator.
- Evidence auditor.

An operator holding restore permissions should not automatically export keys or self-approve their own operations.

### 4.3. Split Knowledge and Quorum

Some recovery workflows split control across multiple custodians:

```text
Custodian A: share A
Custodian B: share B
Custodian C: share C

Policy: 2-of-3 approval/shares required
```

**Split knowledge** prevents one person from holding the entire secret/authority. **Quorum** defines how many must participate. This does not automatically mean every key backup uses Shamir Secret Sharing.

Distinguish:

- Multi-person approval (multiple people approving).
- Split knowledge (each person holds a portion of information/secret).
- Threshold cryptography (multiple parties compute jointly without reconstructing the full secret in one place).
- Secret sharing (splitting secrets into shares under a specific scheme).

Select the exact mechanism per HSM/provider and threat model. Never slice raw keys into pieces manually by splitting byte strings.

### 4.4. Offline/Immutable Copies

For key backups with wide blast radius, consider:

- Offline or logically isolated copies.
- Appropriate WORM/immutable retention.
- Credentials separated from production IAM.
- Malware/ransomware-resistant access paths.
- Periodic integrity scans and restore rehearsals.
- Independent geographic location per DR requirements.

Offline backups also require physical controls, chain of custody, and accessibility when disaster hits.

### 4.5. Integrity, Authenticity, and Confidentiality Are Three Separate Properties

- **Confidentiality:** attackers cannot read key backups.
- **Integrity:** backups are uncorrupted/unaltered.
- **Authenticity/provenance:** confirms which system/key owner produced the backup and that it was approved.

Encrypting a backup does not prove it was not substituted. Hashes are unkeyed and do not authenticate origin if attackers can swap both blob and hash. Use authenticated manifests/signatures/MACs under an independent trust key.

---

## 5. Backup, Replication, Escrow, and Provider-Native Recovery

### 5.1. Comparison Table

| Mechanism | Strengths | Weaknesses/Checks Needed |
|---|---|---|
| Offline protected backup | Isolated from online compromises, supports DR. | Slow restore; depends on custody/quorum. |
| Immutable backup vault | Resists alteration/deletion within retention. | Admin/control plane may still be compromised if unseparated. |
| Cross-region replication | Fast failover. | Can replicate corruption/deletions and is not independent. |
| HSM-native backup | Keeps keys inside protected vendor domain. | Often tied to model/vendor/security domain. |
| KMS multi-region/replicas | Supports availability per provider. | Semantics, key identities, and region constraints vary. |
| Escrow | Recovers when primary custodian/domain is lost. | Custody, legal controls, and access governance add complexity. |
| Re-derivation | Avoids storing every derived key. | Depends on master, salt, info, version, and deterministic scheme. |

### 5.2. KMS Provider-Managed Key Material

Some KMSs disallow exporting raw key material. Backup/recovery may be provider-managed via:

- Service durability/replication.
- Multi-region key features.
- Key material import/reimport workflows.
- Pending deletion/cancellation windows.
- Account-level recovery/administrative controls.

These mechanisms **differ across providers** and should never be inferred from API names. Read exact contracts covering key types, regions, imported material, deletion, and restoration. If the provider cannot recover deleted keys, treat deletion as an irreversible risk.

### 5.3. HSM-Native Backup

HSMs may support backing up/restoring key objects via security domains, backup keys, or dedicated backup appliances. Verify:

- Which key objects are permitted to be backed up.
- `sensitive`/`extractable`/usage attributes.
- Backup domain identity and compatibility.
- Firmware/model/vendor restrictions.
- Backup media encryption and authentication.
- Quorum custodians/backup tokens.
- Whether the restore target shares the same security domain.
- Audit/attestation and tamper responses.

Never assume an HSM backup blob can restore onto an HSM from a different vendor.

### 5.4. Escrow Is Not Arbitrary Key Storage

Escrow requires:

- Identified custodians/owners.
- Authorized access triggers.
- Explicit purpose and duration.
- Quorum and approvals.
- Encryption/wrapping and an independent trust root.
- Auditing and post-recovery rotation.
- Appropriate legal/compliance terms.

Uncontrolled escrow becomes a **single point of compromise**.

### 5.5. When Providers Do Not Support Key Export

Never attempt bypassing non-exportability via memory dumps or extracting raw keys from HSMs. Design recovery using provider-native replication/backup or keep legacy key services active inside DR architecture; if infeasible, document the limitation and build a migration plan before losing the source.

---

## 6. Key Hierarchy and Restoration Order

### 6.1. Restoring Top-Down

Illustrative hierarchy:

```mermaid
flowchart TD
    R["Recovery authority / root trust"] --> BK["Backup wrapping domain"]
    BK --> KEK["KEK / master wrapping key"]
    KEK --> W["Wrapped DEKs"]
    W --> DEK["DEK material/handle"]
    DEK --> C["Ciphertext objects"]
    R --> IAM["Recovery identity, quorum and policy"]
    IAM --> BK
```

Actual order depends on the provider, yet **trust authority and wrapping paths** must be restored before unwrapping dependent data keys.

### 6.2. A Restore Chain May Include

1. Recovery operator identity and MFA/hardware authentication.
2. Approval/quorum and incident/change reference.
3. Required network/DNS/region/provider endpoints.
4. Backup manifest and trust/signature verification.
5. HSM security domain or KMS recovery authority.
6. Root/backup wrapping key.
7. KEK or key object.
8. Wrapped DEK/envelope metadata.
9. Application resource registry and AAD schema.
10. Data ciphertext/backups.
11. Application services and workload grants.
12. End-to-end decrypt/verify tests.

Restoring object data before establishing the key path leaves you with unusable ciphertext.

### 6.3. Avoid Restoring Too Many Permissions at Once

During DR, never hand a global admin credential to every service just to make data readable fast. Separate recovery roles from runtime roles; break-glass privileges carry scope, TTL, auditing, and post-completion revocation.

### 6.4. Restore Order Must Be Documented as a Dependency Graph

A README listing restore commands cannot replace a dependency graph showing key relationships. Each node needs owner, source backup, target, version, prerequisites, RTO/RPO, verification, and rollback.

---

## 7. Backup Key Metadata and Manifests

### 7.1. Why Manifests Matter

An encrypted key backup blob may not self-describe:

- Which key ID it belongs to.
- Which HSM/security domain created it.
- Which backup format/version it uses.
- Which key attributes it carries.
- Backup timestamp and policy version.
- Which quorum is needed to restore.
- Which wrapping key it depends on.
- Whether restoration into this tenant/region is permitted.

Manifests help select the right procedure and validate lineage prior to restoration.

### 7.2. Recommended Manifest Fields

| Field | Example | Notes |
|---|---|---|
| `backupId` | `keybackup-opaque-2026-11-28-01` | Unique ID. |
| `immutableKeyId` | `kms-key-opaque-381` | Never rely solely on aliases. |
| `keyType/purpose` | `AES_KEK / KEY_WRAP` | Prevent purpose confusion. |
| `algorithm/parameters` | `AES-256` | Per provider metadata. |
| `materialVersion` | `v4` | Exact version. |
| `sourceProvider/sourceHsm` | `provider-ref-a` | Provenance. |
| `securityDomainId` | `hsm-domain-prod-a` | Never log secret domain credentials. |
| `backupFormatVersion` | `vendor-format-3` | Compatibility. |
| `createdAtUtc` | UTC timestamp | Freshness/retention. |
| `backupObjectRef` | opaque URI/reference | Path must be authorized. |
| `payloadDigest` | SHA-256 digest | Integrity check; does not replace signatures. |
| `manifestSignerKeyId` | trusted signer ref | Authenticity. |
| `policyVersion/approvalRef` | policy version/ticket ref | Governance. |
| `restoreConstraints` | region/domain/target class | Restrict targets. |
| `retentionUntil` | UTC timestamp | Lifecycle. |

Never include raw keys, plaintext shares, recovery tokens, HSM PINs, or bearer credentials inside manifests.

### 7.3. Hashes, MACs, and Signatures

- Hashes like SHA-256 detect alterations when the expected digest comes from a trusted source.
- MACs authenticate with a secret key; verifiers holding the same secret can also forge MACs.
- Digital signatures let verifiers check signatures via public keys while the signer keeps the private key.
- Signature/manifest trust keys must be backed up/recovered **independently** of the key backup being verified, avoiding circular dependencies.

### 7.4. Never Use the Key Being Restored as the Sole Trust Anchor

If verifying KEK-v5's backup requires validating a manifest signature with a key wrapped by KEK-v5, losing KEK-v5 prevents verifying the manifest needed to recover KEK-v5. That is a **circular recovery dependency**.

Use an independently administered trust anchor/manifest signing key and recovery domain, or a provider mechanism with independently verified authenticity.

---

## 8. Quorum, Split Knowledge, and Custody During Restore

### 8.1. Illustrative 2-of-3 Model

```text
Recovery action:
  Custodian A ── approval/share ─┐
  Custodian B ── approval/share ─┼──> authorized restore ceremony
  Custodian C ── approval/share ─┘

Policy requires any 2 of 3
```

This illustrates quorum; actual shares must be generated and handled per approved scheme/provider. Never copy one PIN three times and call it split knowledge.

### 8.2. Separation of Duties

Roles can be separated:

| Role | Privileges |
|---|---|
| Incident commander | Approves rationale/impact and timing of restore. |
| Key custodian A/B | Participates in quorum/custody ceremony. |
| HSM/KMS operator | Executes provider operations within scope. |
| Storage operator | Supplies backup artifacts. |
| Application owner | Verifies consumer/resource mappings. |
| Auditor/observer | Observes, reconciles evidence. |

The person creating backups should not unilaterally alter manifests, fetch backups, decrypt keys, and approve restores.

### 8.3. Recovery Credentials Require Dedicated Controls

- MFA/hardware tokens.
- Time-bound privileged access.
- Allowlisted network paths.
- Appropriate session recording/auditing.
- Credential vault isolated from the production domain.
- Rotate/revoke temporary credentials post-restore.
- Never put PINs/tokens into shell history, logs, or tickets.

### 8.4. Unavailable Custodians

If quorum falls short, never skip controls to "restore fast". Engage pre-approved alternate custodians defined in the DR plan. If none exist, record it as a **recovery design gap** to remediate post-incident.

---

## 9. Secure Key Restore Procedure

### 9.1. Phase 1 — Confirm Trigger and Restore Authority

- Incident/DR/change ID.
- Key owner, key purpose, immutable key ID/version.
- Old key condition: lost, damaged, unavailable, compromised, or merely provider outage.
- Restore target: account, region, HSM, security domain, tenant.
- Requester, approvers, and quorum.
- RTO/RPO, data class, legal hold.

If a key is **compromised**, never restore it by default into active operation. Restore only inside an isolated forensic environment if needed, or abandon and replace the old key entirely.

### 9.2. Phase 2 — Select a Trusted Backup Source

- Retrieve backup artifact from an immutable/offline vault or provider-supported source.
- Verify source identity, timestamp, retention, object version.
- Verify manifest signature/MAC/digest via an independent trust anchor.
- Check backup format and target compatibility.
- Verify no signs of unauthorized alteration/deletion.
- Record chain of custody and attempt ID.

Never pick a file purely because it is named `latest-backup.bin`.

### 9.3. Phase 3 — Restore the Recovery Domain

- Assemble quorum/custodians.
- Verify backup security domain and target HSM/KMS.
- Initialize recovery session with privileged identity.
- Verify firmware/model/provider compatibility.
- Restore backup wrapping authority if the workflow requires it.
- Never export raw keys to operator workstations if HSM-native restore preserves boundaries.

### 9.4. Phase 4 — Restore Key Objects/Material

- Use exact provider procedures/APIs.
- Check immutable key identity/material version and attributes.
- Confirm `Sign/Decrypt/Wrap/Unwrap` permissions are accurate.
- Check `sensitive`/`extractable` or equivalent attributes.
- Never auto-restore wildcard grants.
- Keep keys inactive until verification and approval pass.

### 9.5. Phase 5 — Restore Metadata and Dependencies

- Key inventory records and alias history.
- Envelope/key ID mappings.
- AAD schemas/versions and algorithm parameters.
- Certificate/public-key trust mappings.
- Least-privilege KMS grants/IAM.
- Region/tenant/environment routing.
- Application configs and key version selectors.

Never alter legacy metadata to pretend ciphertext used a new key. Keep exact lineage.

### 9.6. Phase 6 — Verify in a Controlled Environment

- Check public-key fingerprints or provider verification mechanisms.
- Run appropriate KAT/known-answer fixtures without logging secrets.
- Unwrap a test DEK fixture and verify authenticated operations.
- Decrypt/verify representative backup object versions.
- Verify expected AAD/context and resource identities.
- Inspect provider audits, key states, and grants.
- Confirm negative cases are denied.

### 9.7. Phase 7 — Cutover and Monitoring

- Route a canary recovery workload/tenant to the restored key.
- Monitor decrypt/verify errors, KMS latency, and audits.
- Expand scope incrementally.
- Maintain primary/secondary paths per DR policy.
- Revoke temporary restore privileges.
- Record actual RTO/RPO and residual limitations.

### 9.8. Phase 8 — Closeout

- Evidence of backup source, manifest, approvals, provider operation IDs.
- Key version/attribute readbacks.
- Object/signature restore tests.
- Dependency reconciliation.
- Updated backup inventory.
- Temporary credentials/grants revoked.
- Follow-ups for gaps.
- If restoration failed, report `FAILED/UNKNOWN` rather than marking the backup recoverable.

---

## 10. Restoring Keys in KMS: Provider-Specific Verifications

### 10.1. KMS Logical Keys and Key Material

A KMS may manage a logical key resource, internal material versions, and metadata. Providers may handle durability/replication internally without offering raw key export.

**Never assume** every KMS lets you "download a backup key and re-import it". Recovery semantics depend on provider, key type, imported vs. generated material, region, account, deletion state, and product features.

### 10.2. Questions to Answer Before DR

1. Does the key have provider-managed durability?
2. Is there a multi-region/replica key feature?
3. Do replicas share a logical identity or use distinct key resources?
4. Is key material generated or imported?
5. Does imported material have expiration/reimport deadlines?
6. When scheduling deletion, are there pending windows and cancellation?
7. After deletion, is any recovery path guaranteed?
8. Do key grants/policies replicate?
9. Does encryption context/AAD depend on account/region/resource?
10. Do backup/restore affect audit/rotation history?

Answers must rely on **documentation/contracts and configs of the actual provider**—never extrapolate from one cloud to another.

### 10.3. Aliases Are Not Backups

Aliases merely point to key resources. Backing up alias text does not back up key material, key policies, grants, versions, or dependencies.

Retain alias history for routing, yet ciphertext/envelopes require immutable key references/versions.

### 10.4. Key Deletion and Pending Deletion

Some providers offer deletion scheduling/cancellation windows; some key types have differing semantics. Never treat pending deletion as backup. Once a key is permanently deleted without provider recovery, only pre-arranged recovery/escrow paths remain.

### 10.5. Provider Outages

If a KMS region is unavailable yet key material persists, failover to replicas/regions per design may resolve it. Do not rush to restore backups or generate new keys if doing so creates different keys and breaks ciphertext decryption.

---

## 11. Restoring Keys in HSMs

### 11.1. HSM Key Objects Are Not Plain PEM Files

HSMs retain private/symmetric key objects inside security boundaries. Backups may be protected blobs bound to vendor security domains or backup appliances.

Critical attributes include:

- Key type and size.
- `CKA_SENSITIVE`/`CKA_EXTRACTABLE` per PKCS#11 semantics.
- `CKA_SIGN`, `CKA_DECRYPT`, `CKA_WRAP`, `CKA_UNWRAP`, `CKA_DERIVE`.
- Labels/object IDs, token/session scopes.
- Vendor-specific policy/usage constraints.
- Backup/export wrapping policies.

### 11.2. Restore Target Compatibility

Verify:

- HSM model/firmware/vendor and backup format.
- Security domain/backup key compatibility.
- Quorum/backup tokens.
- Partition/slot/tenant identity.
- Key attributes post-restore.
- Certificate associations/public key fingerprints.
- Audit events and tamper alarms.

Never assume an HSM backup from model A restores onto model B.

### 11.3. Never Downgrade Key Attributes to Ease Restoration

If an old key was `non-extractable`, never replace it with a software-exportable copy just to "read the data". Maintain equivalent security boundaries or obtain explicit change/risk approvals.

### 11.4. Root/CA Keys Require Dedicated Ceremonies

Root CA private keys or top-level wrapping keys may require:

- Offline HSMs.
- M-of-N custodians.
- Two-person rules.
- Controlled ceremony rooms/recording.
- Tamper-evident media.
- Signed ceremony records.
- Independent witnesses/audits.

This is a governance and custody procedure, not merely a key import command.

---

## 12. Restoring Envelope Encryption: Must Restore DEKs, KEKs, and Metadata Together

### 12.1. Dependency Layers

```text
Object ciphertext
  + nonce/tag
  + expected AAD schema/context
  + wrapped DEK
  + immutable KEK ID/version
  + KMS/HSM permissions
  + trusted tenant/object mapping
```

Missing any mandatory component can break decryption or create cross-tenant exposure.

### 12.2. Ordered Restoration

1. Restore trusted object manifests/registries.
2. Restore or fail over KEKs via provider-supported methods.
3. Restore workload identities/grants.
4. Resolve wrapped DEKs using exact key IDs/versions.
5. Unwrap DEKs via authorized operations.
6. AEAD decrypt with expected AAD computed from trusted data.
7. Verify tags before releasing plaintext.
8. Check object generation and business authorization.
9. Record audit outcomes.

### 12.3. Never Derive AAD from Untrusted Ciphertext Metadata

For instance, self-reported metadata saying:

```json
{"tenant":"tenant-42","object":"invoice-7821"}
```

does not prove the object belongs to tenant-42. Fetch expected identity from trusted registries/business authorization, then compute canonical AAD. AEAD authenticates bound bytes; it does not authorize callers to read objects.

### 12.4. Restoring Wrapped DEKs Is Not Restoring Plaintext DEKs

A wrapped DEK is ciphertext of key material. It still needs the KEK and exact context to unwrap. Never store plaintext DEKs in backup manifests to "guarantee restoration".

### 12.5. Rewrapping Post-Recovery

If a KEK is restored from backup, it can temporarily open legacy wrapped DEKs to rewrap them under a new KEK once DR stabilizes. This is **recovery plus planned migration**, not mandatory in every scenario. If the old KEK was compromised, rewrapping the same DEKs alone is incomplete remediation.

---

## 13. Restoring Asymmetric Signing Keys and Certificates

### 13.1. Private Keys and Public Trust

To keep signing, you need the private key or HSM key object. To verify, you need the public key/certificate chain and trust policy. Backing up public keys is easier yet does not replace backing up private keys.

### 13.2. Restoring Private Signing Keys

- Verify source backup/manifest.
- Restore exact key pair/version into HSM/provider.
- Confirm public key fingerprint matches trusted registry/certificate.
- Verify `Sign` usage, algorithm, and IAM.
- Sign/Verify a domain-separated test payload.
- Never export private keys to compare them.
- Audit operations and approvals.

### 13.3. If a Signing Key Was Compromised

**Never restore an old compromised private key to resume production signing.** You may restore into an isolated forensic environment if needed and approved, yet normal trust must transition to a fresh pair while handling forged artifacts/sessions.

### 13.4. Historical Verification

Old public keys/certificates may remain necessary for historical signatures. Depending on business needs, retain:

- Public keys.
- Certificate chains.
- Trust policy versions.
- Trusted timestamp evidence.
- Revocation statuses/validation times.
- Signature formats/versions.

Never confuse **retaining public keys to validate history** with **restoring Sign privileges of an old private key**.

### 13.5. CA Root/Intermediate Recovery

Losing CA private keys may require PKI recovery or building a new hierarchy. Restoration involves more than a key file: account for certificate issuance, CRL/OCSP, trust anchors, serial number databases, audit/issuance logs, and cross-signing dependencies.

---

## 14. Restoring HMAC Secrets, Passwords, and Derived Keys

### 14.1. HMAC Shared Secrets

Restoring HMAC keys must ensure producers/verifiers share exact versions, issuers/domains, and algorithms. Because verifiers also hold the secret and can generate MACs, restrict broad access.

If compromised, never restore it to active production; generate a fresh secret and rotate acceptance per incident policy.

### 14.2. Passwords Are Not Key Backups

Never back up plaintext passwords. Password verifiers typically store salts, hash/KDF algorithms, and cost parameters; restoring a verifier database differs from restoring encryption keys.

If applications derive encryption keys directly from passwords, understand the scheme (KDF, salt, parameters, version) and the risk that password resets render data undecryptable. Lost passwords cannot be reconstructed from backed-up hashes.

### 14.3. Derived Key Recovery

If keys derive from a master secret via HKDF:

```text
K = HKDF(
  IKM = masterSecret,
  salt = recordedSalt,
  info = purpose || tenant || version,
  length = requiredLength
)
```

Restoration needs exact IKM, salt, `info`, algorithm, and version. `info`/domain separation must be canonical and authenticated. Never change derivation labels and expect identical historical keys.

### 14.4. Derived Keys May Need No Individual Backups

If the scheme is deterministic and master/context are recoverable, keys can be re-derived. However, test **known-answer vectors** and verify key versions; never use derivation to mask missing master key backups.

---

## 15. Restoring Identities, IAM, and Grants

### 15.1. Having Key Material Without Usage Permissions

A successfully restored HSM key object may remain unusable if:

- Application workload identities are not yet provisioned.
- KMS key policies exclude the principal.
- HSM partition/user roles are not provisioned.
- Grants do not exist or carry wrong constraints.
- Network endpoints/private connectivity are down.
- Region/account mappings mismatch.

### 15.2. Avoid Restoring Overly Broad Privileges

Avoid:

```text
kms:*
all keys
all tenants
all regions
permanent admin
```

Restore only grants required by operation, key ID, tenant, environment, and expiry. Runtime roles, migration roles, and recovery administrators must stay separated.

### 15.3. Independent Recovery Identities

If the production IdP is compromised or unavailable, recovery identities need pre-designed independent authentication paths (e.g., hardware-backed emergency access). Never store all credentials inside the same affected backup domain or cloud account.

### 15.4. Temporary Access Cleanup

Post-restore:

- Revoke break-glass sessions/grants.
- Rotate recovery credentials if exposure occurred.
- Close approval windows.
- Verify remaining permissions.
- Audit who accessed keys and when.
- Restore normal workload identities under least privilege.

---

## 16. Recovery Objectives: RTO, RPO, and Key Availability

### 16.1. Definitions

- **RTO (Recovery Time Objective):** target time to restore service/usability.
- **RPO (Recovery Point Objective):** acceptable data or state loss measured over time.
- **Key recovery time:** time to recover key material/access and dependency chains.
- **Crypto availability:** ability to execute exact operations with exact keys/versions/policies.

A system with a 30-minute DB RTO paired with an 8-hour key recovery has an **effective application RTO dominated by key recovery** whenever keys are required for decryption.

### 16.2. RTO/RPO Must Be Measured End-to-End

```text
RTO effective =
  time until identity + key + metadata + data + application
  can perform required verified operations
```

This reflects dependency flow rather than strictly adding serial times if steps run in parallel.

Key state RPO may differ from data state RPO. For example, ciphertext backups may be newer than key inventory/manifests, or KMS policy snapshots older than grants. Ensure consistency and explicit recovery points per dependency.

### 16.3. Workload Tiering

| Tier | Examples | Recovery Expectations |
|---|---|---|
| Tier 0 | Root/CA, top-level KEKs, identity recovery. | Ceremonies, quorum, isolated backups, tested recovery. |
| Tier 1 | Payment signing/decryption KEKs. | Timed DR paths, restricted access. |
| Tier 2 | Application DEKs/tenant KEKs. | Inventories, backups/replicas, batch restoration. |
| Tier 3 | Test/dev keys. | Can be regenerated if data needs no preservation. |

Tiering must reflect business impact and retention, not merely nominal key importance.

### 16.4. Never Base RTO on a Single KMS Operation Duration

Factor in quorum assembly, approvals, provider support, DNS/networking, HSM initialization, manifest verification, metadata restoration, app deployment, testing, and auditing.

---

## 17. Recovery Failure Modes and Handling

| Failure | Symptoms | Action |
|---|---|---|
| Wrong backup version | Key ID/material version mismatch. | Halt, locate exact manifest/source. |
| Corrupted backup | Digest/signature/tag fails. | Do not restore; pick verified immutable copy. |
| Backup signer key unavailable | Cannot verify manifest. | Use independent trust recovery path; never bypass. |
| HSM domain mismatch | Restore target rejects. | Restore to exact domain/target per vendor procedure. |
| Incomplete quorum | Insufficient custodians. | Activate pre-approved alternate custodians. |
| KMS key deleted | Provider holds no material. | Check pending deletion/replicas/escrow; if irrecoverable, report clearly. |
| Imported key expired | Reimport deadline passed. | Check provider recovery contract; may need replacement/data migration. |
| Attribute drift | Restored key grants bad Export/Sign rights. | Disable first, fix attributes via approved process, verify readback. |
| Missing IAM/grant | Key exists yet access denied. | Restore least-privilege policy; never grant wildcards. |
| Missing envelope metadata | Unknown KEK/AAD version. | Rebuild from trusted inventory/manifests; never guess. |
| Wrong AAD | AEAD tag failure. | Check schema/context and object identity; never skip tags. |
| Backup too old | New objects use key versions absent from backup. | Restore newer backup or recover dependencies separately. |
| Region unavailable | Provider API timeouts. | DR region/provider-supported failover. |
| Restore succeeds yet app fails | Wrong alias, provider, format, or permissions. | End-to-end tracing and config reconciliation. |
| Key compromised | Restored key usable yet unsafe. | Keep out of production; isolate, replace/revoke. |
| Audit sink unavailable | Cannot write evidence. | Per policy, pause/block high-risk restore or use protected local evidence and reconcile later; never silently skip. |

---

## 18. Java 17: Verifying Backup Manifests Before Restoration

The example below verifies only **the manifest and encrypted backup blob** before handing artifacts to specialized KMS/HSM restore workflows. It neither decrypts nor exports key material.

Checks performed:

1. Manifest carries an Ed25519 signature from an independent **trusted manifest signer**.
2. Key ID, backup domain, and signer ID match restore parameters.
3. Backup format is in the allowlist.
4. Timestamp parses cleanly and is not in the future.
5. SHA-256 of the encrypted backup blob matches the manifest.
6. Returns `VALIDATED_FOR_PROVIDER_RESTORE` only after every check succeeds.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;

public final class KeyBackupManifestDemo {

    record BackupManifest(
            String backupId,
            String immutableKeyId,
            String keyType,
            String purpose,
            String backupFormat,
            String backupDomainId,
            String sourceHsmId,
            String payloadSha256,
            String createdAtUtc,
            String signerKeyId) {

        byte[] canonicalBytes() {
            // Production: use a canonical, versioned serialization
            // with strict field escaping and schema validation.
            String canonical = String.join("\n",
                    backupId,
                    immutableKeyId,
                    keyType,
                    purpose,
                    backupFormat,
                    backupDomainId,
                    sourceHsmId,
                    payloadSha256,
                    createdAtUtc,
                    signerKeyId);
            return canonical.getBytes(StandardCharsets.UTF_8);
        }
    }

    record SignedManifest(
            BackupManifest manifest,
            String signatureBase64) {}

    static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    static String signManifest(
            BackupManifest manifest,
            java.security.PrivateKey trustedSignerPrivateKey)
            throws GeneralSecurityException {

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(trustedSignerPrivateKey);
        signer.update(manifest.canonicalBytes());
        return Base64.getEncoder().encodeToString(signer.sign());
    }

    static void validateBeforeRestore(
            SignedManifest signed,
            byte[] encryptedBackupBlob,
            PublicKey trustedManifestSigner,
            String expectedSignerKeyId,
            String expectedImmutableKeyId,
            String expectedBackupDomainId,
            Instant now) throws GeneralSecurityException {

        BackupManifest m = signed.manifest();

        if (!m.signerKeyId().equals(expectedSignerKeyId)) {
            throw new SecurityException("Untrusted manifest signer ID");
        }
        if (!m.immutableKeyId().equals(expectedImmutableKeyId)) {
            throw new SecurityException("Unexpected key identity");
        }
        if (!m.backupDomainId().equals(expectedBackupDomainId)) {
            throw new SecurityException("Wrong backup security domain");
        }
        if (!Set.of("HSM_WRAPPED_BLOB_V1",
                    "PROVIDER_BACKUP_PACKAGE_V1")
                .contains(m.backupFormat())) {
            throw new SecurityException("Unsupported backup format");
        }
        if (!Set.of("AES_KEK", "RSA_PRIVATE", "HMAC_SECRET")
                .contains(m.keyType())) {
            throw new SecurityException("Unexpected key type");
        }

        Instant createdAt = Instant.parse(m.createdAtUtc());
        if (createdAt.isAfter(now)) {
            throw new SecurityException("Backup timestamp is in future");
        }

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedManifestSigner);
        verifier.update(m.canonicalBytes());

        byte[] signatureBytes =
                Base64.getDecoder().decode(signed.signatureBase64());

        if (!verifier.verify(signatureBytes)) {
            throw new SecurityException("Manifest signature invalid");
        }

        String actualDigest = sha256Hex(encryptedBackupBlob);
        byte[] expected = HexFormat.of().parseHex(m.payloadSha256());
        byte[] actual = HexFormat.of().parseHex(actualDigest);

        if (!MessageDigest.isEqual(expected, actual)) {
            throw new SecurityException("Backup blob digest mismatch");
        }

        // This only validates the package metadata and bytes.
        // A provider-specific restore ceremony is still required.
    }

    public static void main(String[] args)
            throws Exception {

        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair manifestSigner = generator.generateKeyPair();

        // Simulated encrypted backup bytes; this is NOT a real key backup.
        byte[] encryptedBlob = new byte[] {
                0x12, 0x23, 0x34, 0x45, 0x56, 0x67
        };

        BackupManifest manifest = new BackupManifest(
                "backup-2026-11-28-001",
                "immutable-kms-key-381",
                "AES_KEK",
                "KEY_WRAP",
                "HSM_WRAPPED_BLOB_V1",
                "backup-domain-prod-a",
                "hsm-partition-prod-2",
                sha256Hex(encryptedBlob),
                "2026-11-28T01:30:00Z",
                "manifest-sign-v2");

        SignedManifest signed = new SignedManifest(
                manifest,
                signManifest(manifest, manifestSigner.getPrivate()));

        validateBeforeRestore(
                signed,
                encryptedBlob,
                manifestSigner.getPublic(),
                "manifest-sign-v2",
                "immutable-kms-key-381",
                "backup-domain-prod-a",
                Instant.parse("2026-11-28T02:00:00Z"));

        System.out.println("VALIDATED_FOR_PROVIDER_RESTORE");
    }
}
```

### 18.1. Expected Output

```text
VALIDATED_FOR_PROVIDER_RESTORE
```

This reflects demo logic only, not confirmation of execution on a real HSM/KMS.

### 18.2. Why Use an Independent Signer?

The manifest signer public key must be trusted via an independent trust root separate from the key material being restored. Otherwise, an attacker could swap both backup and signer key, creating a matching forged manifest under the new key.

### 18.3. Demo Limitations

- Blob is a simulated byte array containing no real keys.
- Code performs no vendor HSM/KMS restoration.
- Lacks quorum, MFA, approval workflows, network isolation, or audit backends.
- Canonical serialization uses newlines for illustration; production needs schema versions and standard encoding avoiding newline/escaping ambiguity.
- Digest checks the blob against the signed manifest; does not replace provider authentication or restore verification.
- Timestamp only checks against future dates; production must enforce age, retention, and trusted time policies.
- Performs no post-restore HSM attribute readback from the provider.
- Never write private keys into manifests/logs; the demo's signer private key exists only in memory.
- Never use this code to handle/export raw HSM keys.

### 18.4. Post-Validation Still Requires Provider Checks

```text
manifest signature valid
payload digest valid
backup source/domain/version expected
        |
        v
approved quorum + provider restore ceremony
        |
        v
read back key identity and usage attributes
        |
        v
known-answer and representative decrypt/verify tests
        |
        v
restricted service canary + audit
```

---

## 19. Known-Answer Tests and Post-Restore Verification

### 19.1. Why File Restore Success Is Not Enough

An API may return success while restoring a key object with:

- Wrong key ID/label.
- Wrong attributes.
- Wrong algorithm parameters.
- Wrong HSM partition.
- Wrong KMS account/region.
- Wrong material version.
- Missing trust/certificate associations.

You must prove the key performs its exact intended job.

### 19.2. Known-Answer Test (KAT)

A KAT uses known test vectors: inputs, algorithms, keys/test fixtures, and expected outputs. For production keys, never write raw secrets into test reports; run tests inside the HSM/KMS and record only outcomes/operation IDs.

### 19.3. Public Key Fingerprints

For asymmetric keys, compare pinned public key/certificate fingerprints against expected trusted values. Canonicalize public key encoding/algorithm parameters prior to hashing.

### 19.4. Symmetric Key Verification

Never build a "key fingerprint" by logging raw keys or feeding predictable inputs to a public oracle. Use provider key-check mechanisms, authenticated test fixtures in isolated environments, or independent validation keys per policy.

### 19.5. Data-Level Restore Tests

Select representative object generations:

- Current version.
- Noncurrent versions.
- Archive/backup tier.
- Multiple tenants within test scope.
- Regions/replicas.
- Data encrypted before and after several rotation versions.

Run authorized decryption, verify AEAD tags/AAD, and verify object identities. No need to dump full customer plaintext onto screens; verify via securely designed checksum/semantic assertions.

---

## 20. DR Drills: Testing Key Recovery Regularly

### 20.1. Drills Must Simulate Real Dependency Failures

Scenarios:

- Primary HSM partition unavailable.
- KMS region unavailable.
- KMS key scheduled for deletion.
- Backup wrapping key unavailable.
- Manifest signer/trust anchor recovery.
- Custodian/quorum unavailable.
- Identity provider unavailable.
- Corrupted latest backup.
- Lost envelope metadata.
- Old key compromised (must stay out of production).
- Cross-account/region recovery.

### 20.2. Rehearse More Than Just "Restoring a File"

A thorough drill:

```text
declare DR scenario
authorize recovery and quorum
obtain independent backup
verify manifest and artifact integrity
restore provider key/domain
restore metadata and IAM
run KAT and data-level decrypt/verify
start restricted application canary
measure RTO/RPO and error rate
audit and revoke temporary access
```

### 20.3. Run Restore Drills in Isolated Environments

Use test keys/data or isolated recovery accounts/partitions. Never delete production KEKs or disable production root CAs to test runbooks.

### 20.4. Risk-Based Frequency

Root/CA keys and top-level KEKs need stricter rehearsals than application test keys. Exact cadence must be set by policy/impact/industry mandates rather than one universal interval.

### 20.5. Drills Must Have Fail Criteria

Examples:

- Quorum unmet within RTO.
- Manifest fails verification.
- Wrong key attributes.
- Historical fixtures fail decryption.
- Restore path requires wildcard permissions.
- Missing audit logs.
- Temporary grants remain unrevoked.
- Unknown critical dependencies discovered.

A failed drill is a valuable finding—never rewrite a failed report as PASS merely because an operator eventually rescued it manually.

---

## 21. Production Runbook: Key Restore

### Phase A — Activation

- Identify incident/DR/change ID.
- Identify key type, purpose, immutable ID/version.
- Classify as lost/unavailable/corrupt/compromised.
- Assign incident commander, custodians, operators, and auditors.
- Assess business impact, RTO/RPO, data retention.
- Select target region/account/HSM domain.
- Check whether restoration could reintroduce a compromised key into production.

### Phase B — Preservation and Source Verification

- Preserve forensic evidence.
- Select backup via manifest and trusted inventory.
- Check digest/signature/authenticity, timestamp, retention.
- Check format/provider compatibility.
- Establish chain of custody.
- Never fetch backups via unauthenticated endpoints/identities.

### Phase C — Approval and Recovery Ceremony

- Assemble quorum per policy.
- Verify hardware-backed credentials/MFA.
- Record approvals/role separation.
- Open time-bound recovery session.
- Ensure operators do not self-approve.
- If quorum is short: engage pre-designated alternate custodians or report a blocker.

### Phase D — Restore Provider Key/Domain

- Restore security domain/backup authority per provider.
- Restore exact key object/material version.
- Read back key identity/attributes.
- Keep key disabled/restricted until checks complete.
- Never export keys if HSM-native paths meet requirements.

### Phase E — Restore Dependencies

- Inventory/manifests/aliases.
- KEK references and wrapped DEK mappings.
- Certificates/public keys/trust stores.
- IAM/grants/workload identities.
- AAD/envelope schemas/algorithm configs.
- Network/region/provider endpoints.

### Phase F — Verification

- Manifest signature/digest.
- Key identity/fingerprint/check mechanism.
- Key usage attributes.
- KAT/test fixtures.
- Representative decrypt/verify.
- Tenant/object bindings and AEAD tags.
- Negative access tests.
- Audit completeness.

### Phase G — Cutover

- Canary workload/tenant.
- Monitor latency, errors, KMS quotas, audits.
- Expand scope per approved rollout.
- Revoke temporary restore credentials.
- Never restore compromised keys into normal production use.

### Phase H — Closeout

- Actual RTO/RPO.
- Key version and state readback.
- Backup sources, approvals, provider request IDs.
- Data-level recovery evidence.
- Remaining UNKNOWN/FAILED dependencies.
- Retention/legal hold status.
- Lessons learned and backup/restore design updates.

---

## 22. Failure Handling: When Restoration Fails

### 22.1. Unable to Verify Backup

Never bypass signature/digest checks to proceed. Pick another verified copy, or report `BLOCKER: BACKUP_AUTHENTICITY_UNVERIFIED`.

### 22.2. Insufficient Quorum

Never use another person's credentials to bypass workflow. Report `BLOCKER: RECOVERY_QUORUM_UNAVAILABLE` and trigger the approved alternate custodian plan.

### 22.3. Key Restores with Wrong Attributes

Keep the key disabled/restricted, record evidence, fix via approved processes, or re-restore the exact backup. Never move a key with `extractable=true` into production when policy mandates non-exportable.

### 22.4. Key Restores Yet Data Decryption Fails

Check sequentially:

- Exact immutable key ID/material version?
- Exact DEK wrapped blob and wrapping context?
- Accurate AAD schema/canonicalization?
- Corrupted ciphertext/tag/nonce?
- Accurate object generation/tenant mapping?
- Accurate KMS grants and region?
- Unrestored prior rotation/migration?

Never brute-force keys or bypass AEAD verification.

### 22.5. Key Discovered Compromised During Restoration

Halt production cutover, isolate the restored key, preserve evidence, rotate/revoke per incident plan. Restored copies may stay in forensic environments if approved, never as active keys.

### 22.6. RTO Exceeds Target

Report exact measurements and root causes without altering timestamps. Update dependency architecture, quorum availability, provider contracts, automation, and DR capacity.

---

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Backing up ciphertext without backing up/recovering KEK | Data exists yet cannot decrypt. | Back up key dependency chain. |
| Backing up plaintext raw keys beside ciphertext | Anyone grabbing the backup gets both data and keys. | Separate protected backup domains. |
| Treating replication as backup | Deletions/corruption propagate to replicas. | Independent immutable/offline copies. |
| Storing only aliases instead of immutable key IDs | Cannot resolve old ciphertext. | Versioned key inventory. |
| Backing up keys without attributes | Restored keys hold overly broad permissions/wrong purpose. | Readback and policy validation. |
| Using the key being restored as sole manifest trust anchor | Circular dependency. | Independent signing trust root. |
| Skipping signature checks during urgent DR | Restores malicious/tampered backups. | Verified alternate copy or fail closed. |
| One operator holding all shares/approvals | Single-person compromise. | Quorum/split knowledge/SoD. |
| Manually slicing raw keys into pieces | Not a secure threshold scheme. | Provider-approved secret sharing/custody. |
| Restoring HSM blobs across vendors unchecked | Incompatible or flawed attributes. | Provider/model/firmware validation. |
| Re-importing compromised material | Reintroduces exposed keys to production. | Fresh independent keys and replacement. |
| Assuming deleted KMS keys can be re-downloaded | Permanent data loss. | Test deletion semantics/provider recovery. |
| Restoring KEKs without envelope metadata | Cannot unwrap exact DEKs. | Backup manifests and registries. |
| Restoring data before key hierarchy | Ciphertext present yet unusable. | Dependency-aware restore order. |
| Granting `kms:*` to DR roles | Massive blast radius. | Scoped time-bound grants. |
| Never testing real backup/restore | Backups discovered corrupt/incompatible during disasters. | Scheduled isolated DR drills. |
| Testing only current objects | Legacy versions/archives remain unreadable. | Representative historical restore tests. |
| Logging raw keys in restore evidence | Backup workflow creates fresh exposure. | Secret-safe auditing. |
| Using unsigned digests for authenticity | Attackers swap both blobs and digests. | Signed/MACed manifests with independent trust. |
| Failing to revoke temporary grants | Recovery access persists indefinitely. | Cleanup/reconciliation. |
| Treating restore API success as service recovery | IAM, network, metadata/apps still broken. | End-to-end decrypt/verify tests. |
| Restoring compromised keys to production | Reactivates attacker capabilities. | Isolate, replace/revoke. |
| Destroying old keys post-rotation before checking dependencies | Historical ciphertext loses decryption path. | Dependency/deletion gates. |
| Not recording real RTO/RPO | Unknown whether DR meets targets. | Timed measurements and post-drill reviews. |

---

## 24. Production Checklist: Key Restore

### Pre-Disaster Design

- [ ] Inventoried all key IDs/versions, purposes, owners, providers, and dependencies.
- [ ] Classified key tiers, RTO/RPO, retention, and blast radius.
- [ ] Defined provider-native backup/replication/escrow strategies.
- [ ] Separated key backups from data backups and production IAM.
- [ ] Established offline/immutable copies where risk requires.
- [ ] Protected manifests with signatures/authenticity and digests.
- [ ] Kept manifest trust anchors independent of backed-up keys.
- [ ] Documented HSM/KMS restore format/domain/region compatibility.
- [ ] Verified split knowledge/quorum/custodian alternates.
- [ ] Maintained runbooks, emergency contacts, and isolated DR environments.
- [ ] Tested backups and restores—not merely backup job successes.

### During Restore

- [ ] Explicit incident/DR/change ID and rationale.
- [ ] Keys uncompromised or properly isolated.
- [ ] Source backups, timestamps, manifests, and digests/signatures verified.
- [ ] Quorum, MFA/hardware auth, and SoD enforced.
- [ ] Target HSM/KMS/security domain verified.
- [ ] Key IDs/versions/material and attributes read back.
- [ ] No policy-violating raw key exports.
- [ ] Restored metadata, wrapped DEKs, AAD schemas, certificates/trust, and IAM.
- [ ] Least-privilege and time-bound grants applied.
- [ ] Keys kept restricted until validation passes.

### Post-Restore Verification

- [ ] Public key fingerprints or provider checks match.
- [ ] KAT/known-answer fixtures pass.
- [ ] Representative current/historical objects decrypt/verify.
- [ ] AEAD tags/AAD and object identities checked.
- [ ] Tenant isolation/negative authorization tests pass.
- [ ] HSM/KMS provider audits and application audits reconciled.
- [ ] Cross-region/backup restore paths tested.
- [ ] Temporary credentials/grants revoked.
- [ ] Actual RTO/RPO and residual risks recorded.
- [ ] Zero critical UNKNOWN/FAILED items misreported as PASS.

### Post-DR Drill

- [ ] Recorded duration per dependency stage.
- [ ] Updated inventories/manifests and backup retention.
- [ ] Remediated quorum/custodian/identity gaps.
- [ ] Handled old/compromised keys per replacement policies.
- [ ] Assigned follow-up owners/deadlines and scheduled retesting as needed.

---

## 25. Self-Check Questions

**Q1.** Why can ciphertext backups without KEKs fail to recover data?

**Hint:** Wrapped DEKs still require KEKs to unwrap.

**Q2.** How do backup, replication, and escrow differ?

**Hint:** Independent copy, synchronous/availability copy, and dedicated recovery custody.

**Q3.** Why is backing up raw KEKs alongside encrypted data dangerous?

**Hint:** A single compromise yields both ciphertext and keys.

**Q4.** Must key restore always generate fresh key material?

**Hint:** No; restore can recover identical material. Generating fresh material is replacement.

**Q5.** Why back up immutable key IDs/versions instead of aliases?

**Hint:** Aliases can repoint to different keys over time.

**Q6.** Can HSM-native backups always restore onto HSMs from other vendors?

**Hint:** No; depends on backup formats, security domains, models, and providers.

**Q7.** Why do key backup manifests need independent trust anchors?

**Hint:** Prevents circular dependencies where the key being restored is also the sole key verifying the manifest.

**Q8.** Does a SHA-256 digest alone prove a backup came from a trusted source?

**Hint:** No if attackers can alter both blobs and digests; requires signatures/MACs/trusted sources.

**Q9.** Are split knowledge and threshold cryptography identical?

**Hint:** No; one splits authority/secrets, the other enables threshold computations per scheme.

**Q10.** Should PINs/key bytes be manually sliced into three segments requiring two segments to restore?

**Hint:** No; use engineered and vetted schemes/providers.

**Q11.** Why must root/wrapping domains be restored before DEKs?

**Hint:** Wrapped DEKs depend on upper key layers.

**Q12.** Key restore succeeded yet the application hits Decrypt AccessDenied. What to check?

**Hint:** IAM/grants, workload identity, region, key state, policies.

**Q13.** If a restored key carries `extractable=true` when policy mandates non-exportable, what should happen?

**Hint:** Keep disabled/restricted, fix/re-restore exact attributes, keep out of production.

**Q14.** If a key is compromised, should it be restored to active production to reduce downtime?

**Hint:** No; isolate/forensics if needed, generate fresh keys, revoke trust.

**Q15.** Why should manifest signers not depend solely on the KEK being restored?

**Hint:** If the KEK is lost, you cannot verify the artifact needed to restore it.

**Q16.** Is restoring wrapped DEKs the same as restoring plaintext DEKs?

**Hint:** No; requires exact KEKs and contexts to unwrap.

**Q17.** Why must AAD come from trusted registries?

**Hint:** Attacker-supplied metadata does not prove tenant/object ownership.

**Q18.** Can key restore resurrect data whose keys were completely lost?

**Hint:** Only if valid backup/escrow/recovery paths exist; fresh keys cannot decrypt old ciphertext.

**Q19.** Why run restore tests on noncurrent object versions?

**Hint:** Old versions may rely on older DEKs/KEKs.

**Q20.** How can application RTO be dominated by key restore?

**Hint:** Databases/data may come online quickly yet remain undecryptable/unverifiable.

**Q21.** Is KMS replication an independent backup?

**Hint:** Not by default; deletions/corruption can propagate.

**Q22.** When is M-of-N quorum required?

**Hint:** High-impact/root keys and recovery/export/destruction operations per risk policy.

**Q23.** Why revoke temporary restore grants after DR?

**Hint:** Prevents emergency access from turning into permanent privileges.

**Q24.** If the backup digest matches yet manifest signature fails, should restoration proceed?

**Hint:** No; integrity hashes do not replace authenticity.

**Q25.** Can non-exportable HSM keys be backed up?

**Hint:** Potentially via provider/vendor-native protected backups, with module-dependent semantics.

**Q26.** Why does successful object replication not prove DR decryption works?

**Hint:** Key hierarchies, grants, metadata, AAD, and trust must also align.

**Q27.** During a KMS region outage where key material persists, should a new key be created immediately?

**Hint:** Not by default; designed failover/replicas can preserve old ciphertext decryption.

**Q28.** Why record actual RTO/RPO after drills?

**Hint:** Validates targets and uncovers unmodeled dependencies.

---

## 26. Summary: Key Restore Restores Keys, Permissions, Metadata, and Trust Paths

Key restore is far more than "grabbing a backup file and importing a key". A workflow capable of recovering data must simultaneously restore:

```text
trusted recovery authority
+ authenticated backup artifact
+ correct key material/version
+ provider security domain and attributes
+ key hierarchy and wrapped DEKs
+ envelope metadata and AAD schema
+ IAM/grants and workload identities
+ certificates/public trust
+ data versions and backup objects
+ verification, audit and recovery evidence
```

Key takeaways:

1. **Ciphertext backups are insufficient without the key dependency chain.**
2. **Key backups must be protected independently** from data backups and production credentials.
3. **Backup, replication, escrow, and restore differ**; replicas can replicate errors/deletions.
4. **KMS/HSM provider semantics differ:** never assume raw key export/import or cross-vendor restoration.
5. **Key hierarchies restore in dependency order**, beginning with trust/recovery authority and wrapping paths.
6. **Manifests need integrity and authenticity**, using independent trust anchors to prevent circular recovery.
7. **Quorum/split knowledge/SoD** protect high-impact operations; never split raw keys manually.
8. **Restoring key material alone is incomplete:** attributes, IAM, grants, AAD, envelope metadata, and application mappings must also align.
9. **Compromised keys must not restore active to production**; apply containment and fresh replacement.
10. **Known-answer and data-level tests** prove restored keys perform their intended tasks.
11. **RTO/RPO must be measured end-to-end**, covering identities, keys, metadata, data, and services.
12. **Periodic DR drills and explicit fail criteria** prove backups remain usable during disasters.
13. **UNKNOWN is not PASS**; missing quorum, untested archives, or unreconciled key versions must block destructive decisions.
14. **Auditing and temporary access cleanup** are core parts of restoration, not afterthoughts.

A key management system is truly recoverable only when the organization proves that **exact keys, exact versions, exact permissions, exact data, and exact trust contexts** restore within committed timeframes.

### Foundational References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key lifecycle, backup, recovery, protection, and compromise.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — key management architectures, roles, backup/recovery, and governance.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — contingency planning, access control, auditing, and system protection.
- **NIST SP 800-34 Rev. 1**, *Contingency Planning Guide for Federal Information Systems* — contingency/DR planning and recovery testing.
- **NIST SP 800-88 Rev. 1**, *Guidelines for Media Sanitization* — handling media containing key backups and sensitive data.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — key protection, roles/services, and module security boundaries.
- **PKCS #11 (Cryptoki)** — key objects, usage attributes, wrap/unwrap, and HSM interactions.
- **NIST SP 800-38D**, *GCM and GMAC* — authenticated encryption and nonce requirements.
- **NIST SP 800-38F**, *Methods for Key Wrapping* — AES Key Wrap/KWP.
- **RFC 8446**, *The Transport Layer Security (TLS) Protocol Version 1.3* — certificate/key usage and protocol recovery context.
- **Java SE 17 JCA/JCE documentation** — `MessageDigest`, `Signature`, `KeyPairGenerator`, provider abstractions.
- **OWASP Key Management Cheat Sheet** — key backup, storage, recovery, rotation, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet** — envelope encryption, DEK/KEK, and data recovery.
- **OWASP Logging Cheat Sheet** — audit evidence and keeping key material out of logs.
