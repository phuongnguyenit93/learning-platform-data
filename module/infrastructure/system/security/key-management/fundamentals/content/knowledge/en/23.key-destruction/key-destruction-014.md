# Crypto Erasure: Erasing Data by Destroying Decryption Capability via Keys

> **Chapter:** Key destruction  
> **Lesson:** Crypto erasure  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding the cryptographic key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Scenario: Object Deleted, Yet Data Still Resides in Backups

A SaaS service receives a customer record deletion request. The record exists in:

- Primary object storage and older object versions.
- Replicas across two regions.
- Daily backup snapshots.
- An analytics data lake.
- Worker caches and temporary files.
- An export generated for a downstream system.
- KMS holding the KEK used to wrap the record's DEKs.

The operations team deletes the database row and current object, yet ciphertext persists in snapshots and archives. If the organization retains ciphertext longer than needed, one design option is **crypto erasure**: rendering encrypted data undecryptable by destroying the exact required key material.

However, the team discovers additional facts:

1. The record's DEK is wrapped by a KEK shared across millions of objects.
2. A worker once cached the plaintext DEK in memory.
3. Backups of envelope metadata still exist in another vault.
4. A downstream export was already decrypted into plaintext.
5. The KEK has replicas and recovery mechanisms the operators have not yet inventoried.

Deleting the shared KEK would lose data for millions of customers. Deleting only the wrapped DEK in the database leaves another backup still holding it. Destroying the key in KMS does not make exported plaintext or already-copied raw keys vanish.

**Crypto erasure** is not a file-delete command. It is a method of making ciphertext undecryptable by eliminating all recoverability of the required key material, within a defined scope and threat model.

> **Principle:** Crypto erasure can be asserted only when data was properly encrypted, the required key is isolated to the deletion scope, all copies or regeneration paths of the key have been addressed, and no plaintext copies remain outside controlled scope. Until those conditions are proven, report `UNKNOWN` or `INCOMPLETE`.

### Learning Objectives

After this lesson, you can:

1. Define crypto erasure / cryptographic erasure / crypto-shredding and distinguish it from file deletion, database record deletion, revocation, disabling, key rotation, and media sanitization.
2. Explain cryptographic and operational conditions required for key destruction to genuinely eliminate decryption capability.
3. Design key hierarchies and DEK/KEK isolation supporting deletion per object, tenant, or data class.
4. Analyze why destroying a shared KEK can cause widespread data loss.
5. Inventory key copies, wrapped DEKs, replicas, backups, escrow, caches, derived keys, and plaintext exports.
6. Evaluate limits of KMS/HSM deletion, pending deletion, replication, and provider-managed recovery.
7. Distinguish erasing confidentiality of ciphertext from erasing already-copied plaintext.
8. Handle data across backups, archives, analytics, snapshots, logs, and downstream systems.
9. Design legal holds, retention, authorization, dual control, and deletion gates.
10. Read a Java 17 example checking sufficient conditions before allowing a crypto erasure workflow.
11. Build tests, audit evidence, and runbooks proving accurately scoped crypto erasure.

---

## 2. What Is Crypto Erasure?

**Crypto erasure** (also called *cryptographic erasure* or *crypto-shredding*) is a method of rendering encrypted data undecryptable under a defined threat model by destroying the key material required to decrypt that data, while eliminating copies/recovery paths capable of reconstructing the key.

Ciphertext may still sit on media after the key is destroyed. The objective is that anyone lacking a valid key cannot recover plaintext from ciphertext by feasible means under the system's security assumptions.

### 2.1. Simple Model

```text
Plaintext P
   |
   | Encrypt with unique DEK-A
   v
Ciphertext C-A

DEK-A
   |
   | Protected by a dedicated wrapping key / KEK
   v
Wrapped DEK-A

Crypto erasure:
  destroy the only recoverable key path for DEK-A
  remove or govern every other copy/recovery path
```

If an attacker holds only ciphertext without keys, a strong algorithm with an adequately random high-entropy key protects confidentiality. Once the sole key is destroyed and cannot be regenerated/recovered, remaining ciphertext has no practical decryption path under those assumptions.

### 2.2. What Crypto Erasure Does Not Do

Crypto erasure does not automatically:

- Erase ciphertext bytes from disks, object stores, tapes, or backups.
- Erase plaintext already downloaded earlier.
- Erase raw keys already exfiltrated by attackers.
- Erase every DEK copy in heap dumps, swap, snapshots, or logs.
- Revoke already-issued tokens/sessions.
- Invalidate already-created digital signatures.
- Delete public keys/certificates or data not encrypted under that key.
- Delete downstream data already decrypted or transformed.
- Prove physical media was sanitized per physical standards.
- Recover data if a key was destroyed by mistake.

**Never state "data was deleted everywhere" if in reality only the key path was destroyed.** A more accurate description is "decryption capability for ciphertexts within scope was eliminated under the documented conditions and assumptions."

### 2.3. Crypto Erasure vs Conventional Data Deletion

| Method | Impact | What to check |
|---|---|---|
| Delete database row | Deletes one logical record. | Replicas, WAL, backups, exports. |
| Delete current object | Deletes current object/reference. | Versioning, snapshots, archives. |
| Delete ciphertext | Deletes one ciphertext copy in one location. | Other copies and media semantics. |
| Revoke access | Blocks principal access via that path. | Raw key/ciphertext copies may persist. |
| Disable key | Blocks operations per provider state. | Can be re-enabled; provider semantics. |
| Destroy key material | Destroys key per provider/lifecycle. | Backups, escrow, replicas, exports. |
| Crypto erasure | Eliminates all key recovery paths needed for in-scope ciphertexts. | Key uniqueness, copies, derivation, plaintext, and recovery paths. |
| Media sanitization | Processes media per sanitization procedure. | Physical/logical media and applicable standards. |

### 2.4. Crypto Erasure Is a Conditional Claim

You cannot merely see KMS report `PendingDeletion` or `Destroyed` and conclude all data has been crypto-erased. Evidence is needed that:

- Data was encrypted prior to storage.
- Key is appropriate and isolated to the scope.
- No plaintext copies exist outside scope.
- No recoverable raw key or wrapped key copies remain.
- No key derivation path remains.
- No unexpected provider backups/replicas/escrow remain.
- All data copies requiring handling were identified.
- Provider semantics and deletion state were verified.

---

## 3. Cryptographic Conditions for Effective Crypto Erasure

### 3.1. Data Must Be Encrypted Before Storage

Crypto erasure cannot erase plaintext data by destroying a key that never protected that data.

Unprotected example:

```text
database stores plaintext
backup stores plaintext
KMS stores an unrelated key
```

Deleting the KMS key has no effect on plaintext in the database/backups.

### 3.2. Keys Must Have Sufficient Entropy and Proper Generation

Keys must be generated using a CSPRNG or approved key-generation mechanism with entropy/length suited to the algorithm.

If a key derives from a weak password or predictable seed, destroying the current copy is insufficient if attackers can brute-force or regenerate the key from remaining sources.

### 3.3. Keys Must Match a Clear Erasure Scope

If one DEK encrypts both retained records and records needing deletion, destroying the DEK loses decryptability for both.

Designs must define granularity:

- Per object.
- Per record or record group sharing lifecycles.
- Per tenant.
- Per data class.
- Per retention partition.

Finer granularity narrows accidental-deletion blast radius, though key management, metadata, and KMS operation overhead may grow.

### 3.4. No Usable Key Copies May Remain

Copies may persist in:

- Raw DEKs in application memory.
- Key objects in KMS/HSM.
- Wrapped DEKs in envelope metadata.
- Backups/replicas of wrapped DEKs.
- Key escrow.
- HSM backup domains.
- Export/import packages.
- Secret managers or local keystores.
- Crash dumps, heap dumps, swap, and VM snapshots.
- Derived keys regenerable from a master secret.
- Another KEK able to unwrap the same DEK.

Crypto erasure cannot be asserted if any of these paths persists and can recover the key.

### 3.5. No Way to Regenerate the Key Remains

If a key is derived:

```text
DEK = HKDF(masterSecret, salt, info)
```

deleting the DEK cache is insufficient while `masterSecret`, `salt`, and `info` remain and can re-run HKDF.

To independently crypto-erase one object, do not rely on a surviving master secret to deterministically recreate that object's key unless an independent per-object secret is destroyed alongside it.

### 3.6. Algorithms and Implementations Must Remain Secure

Crypto erasure assumes ciphertext cannot be feasibly decrypted without the key. With weak algorithms, short keys, severe nonce reuse, or implementation bugs, destroying the key cannot rescue confidentiality already broken via another route.

For AEAD like AES-GCM, enforce nonce discipline, tag verification, key separation, and AAD binding. Crypto erasure does not replace sound cryptographic design.

---

## 4. Threat Model: Who Can Still Read Data After Key Destruction?

### 4.1. Distinguishing Adversaries

| Adversary | What might they still hold? | Does crypto erasure help? |
|---|---|---|
| Holder of ciphertext only | Ciphertext copies. | Potentially yes, if no key/recovery paths remain and crypto is sound. |
| Holder of ciphertext + wrapped DEK | Ciphertext and wrapped key. | Potentially yes, if the sole wrapping key was destroyed with no copies. |
| Holder of raw DEK | Plaintext key and ciphertext. | No; destroying KMS objects does not delete their copy. |
| Holder of plaintext export | Clear data. | No. |
| Admin able to restore KMS/HSM backups | Can recover key. | Ineffective until backup/recovery paths are handled. |
| Attacker controlling host while DEK resident | Can read memory/dumps. | No if they grabbed the key prior to destruction. |
| Operator authorized to re-enable key | Can restore operations. | Disabling is not irreversible erasure. |
| Downstream system with plaintext copy | Already-decrypted data. | No; requires separate downstream deletion workflow. |

### 4.2. Identifying Exposure Timelines

Determine:

```text
T_encrypt       = data encrypted
T_last_plaintext_export
T_last_raw_key_access
T_key_disable
T_key_destroy
T_last_backup/escrow copy eliminated
T_erasure_verified
```

If a raw key could have leaked before `T_key_destroy`, destruction does not reverse exposure. Closure reports must note the exposure window and residual risk.

### 4.3. Attacker Held Key Earlier

Suppose an attacker downloaded:

```text
ciphertext-C
raw-DEK-A
```

The organization destroys `DEK-A` in KMS today. The attacker can still decrypt `ciphertext-C` using their saved copy of `DEK-A`.

Thus, crypto erasure prevents only **future recovery from copies still under organizational control**, not recalling exfiltrated keys.

### 4.4. Threat Models Must State Trust Boundaries Clearly

An erasure claim should indicate whether it includes:

- Cloud provider internal backups.
- KMS/HSM replication.
- Backup vaults and offline escrow.
- Employee/admin privileged access.
- Customer-managed exports.
- End-user devices.
- Third-party processors.
- Forensic/legal evidence.
- Previously exfiltrated data.

Never extend claims beyond what the organization can verify.

---

## 5. Key Hierarchy Determines Crypto Erasure Capability

### 5.1. Basic Envelope Encryption

```mermaid
flowchart TD
    P["Plaintext object"] --> E["AEAD Encrypt with DEK-A"]
    E --> C["Ciphertext"]
    DEK["DEK-A"] --> W["Wrap under KEK"]
    W --> WD["Wrapped DEK-A"]
    KEK["Shared KEK-v5 in KMS"] --> W
    C --> O["Stored object + envelope"]
    WD --> O
```

If all objects share one KEK, destroying the KEK makes many wrapped DEKs unwrappable. Yet it also destroys readability for **every object** depending on that KEK, not just the target object.

### 5.2. Per-Object DEK with Shared KEK

Each object gets its own DEK:

```text
Object A -> DEK-A -> wrapped by KEK-shared
Object B -> DEK-B -> wrapped by KEK-shared
Object C -> DEK-C -> wrapped by KEK-shared
```

Benefits:

- Each object's ciphertext is independent.
- Objects can be re-encrypted individually.
- Limits blast radius of a DEK.
- Envelope/DEK paths can be designed for per-object deletion.

Limitations:

- Deleting `wrapped DEK-A` only from primary database leaves backups holding `wrapped DEK-A` recoverable via `KEK-shared`.
- If `raw DEK-A` was cached/exported, deleting envelopes does not erase raw copies.
- An attacker holding `KEK-shared` and `wrapped DEK-A` can unwrap it.
- Destroying `KEK-shared` breaks B and C.

### 5.3. Per-Object Wrapping Key

A model with independently destructible keys:

```text
Object A -> DEK-A -> wrapped by KEK-A
Object B -> DEK-B -> wrapped by KEK-B
Object C -> DEK-C -> wrapped by KEK-C
```

Destroying `KEK-A` alone eliminates the unwrap path for `DEK-A` if:

- `KEK-A` has no raw copies.
- No backups/replicas/escrow can recover it.
- No alternate wrapping key exists for `DEK-A`.
- No derived path exists.
- No plaintext or raw DEK copies remain.
- Provider deletion semantics are verified.

Costs can rise if each object creates a separate KMS key resource. Per-object secrets/wrapping layers managed under another hierarchy can be used, provided independent destructibility is carefully analyzed.

### 5.4. Per-Tenant Key

```text
Tenant A -> KEK-A -> DEKs for tenant A
Tenant B -> KEK-B -> DEKs for tenant B
```

Destroying `KEK-A` can erase decryptability for all of Tenant A, yet does not permit deleting an individual record of Tenant A if DEKs share `KEK-A` without a finer tier.

### 5.5. Hierarchical Key Wrapping

A multi-tier architecture:

```text
Root recovery key
   |
   +--> Tenant KEK
           |
           +--> Object wrapping key
                    |
                    +--> Wrapped DEK
                              |
                              +--> Ciphertext
```

To erase one object, destroy the object-level key path; no need to destroy the tenant KEK or root recovery key.

Yet if the object wrapping key is backed up under root and restorable, destroying the object-level KMS object is insufficient. Account for the full recovery chain.

### 5.6. Choosing Granularity per Deletion Requirement

| Granularity | Benefit | Blast radius on destruction |
|---|---|---|
| Per record | Very fine deletion. | Small if keys are truly independent. |
| Per object | Fits object storage. | One object/generation. |
| Per tenant | Easy tenant lifecycle management. | All data of that tenant. |
| Per data class | Managed by retention. | One large data group. |
| Global KEK | Simpler management. | Can impact the entire system. |

Never choose a global key and expect record-level crypto-shredding.

---

## 6. DEK, KEK, and Wrapped Keys: Which to Destroy?

### 6.1. Deleting Raw DEKs

If a DEK exists solely in a destroyable key store with no other copies, destroying the DEK eliminates payload decryptability.

Yet in envelope encryption, DEKs are typically saved as **wrapped DEKs** for later opening. Then:

- Destroying a key handle holding a DEK while keeping wrapped DEK and KEK allows recreating the DEK.
- Deleting one wrapped DEK while backups hold another copy is insufficient.
- Destroying a shared KEK impacts other wrapped DEKs.
- Clearing raw DEKs from app memory reduces only one copy.

### 6.2. Deleting Wrapped DEKs

Wrapped DEKs are ciphertexts of keys, not raw keys. Deleting all copies of a wrapped DEK can eliminate recovery paths in a given design, provided no raw DEKs or alternate wraps exist.

However, this is an inventory-dependent claim: you must find every copy across primary stores, version histories, replicas, archives, backups, logs, caches, and downstream systems.

### 6.3. Destroying KEKs

Destroying a KEK renders all wrapped DEKs under it unopenable. For shared KEKs, the blast radius is huge.

Before destruction:

- Inventory all wrapped DEKs.
- Identify objects still needing retention.
- Check backups/replicas/escrow.
- Confirm key version and provider semantics.
- Obtain owner approval and DR/legal review.

### 6.4. Destroying Root Keys

Destroying root/master keys can lose recoverability for an entire hierarchy. This carries system-wide consequences and should never be used to erase a single object.

### 6.5. Practical Rule

Crypto erasure must eliminate **every decryption path**, not merely one specific object type. Before acting, answer:

```text
Which exact key material decrypts the target data?
Can that material be reconstructed?
Where are all its copies and wrappers?
Which parent keys can recover it?
Which backups/escrows preserve those parents or wrappers?
Which plaintext copies already escaped?
```

---

## 7. Derived Keys and Regeneration Risk Post-Deletion

### 7.1. HKDF and Deterministic Derivation

Example:

```text
DEK-A = HKDF(
  IKM  = tenantMasterSecret,
  salt = objectId,
  info = "invoice-encryption-v1",
  L    = 32 bytes
)
```

Deleting only the `DEK-A` cache while retaining `tenantMasterSecret` and `objectId` allows the system to re-derive `DEK-A`.

### 7.2. Deleting Salt Does Not Prevent Regeneration

Salts are typically non-secret. If the salt is known or derivable from an object ID, deleting the salt record from the database does not make the key un-regenerable.

### 7.3. Designing for Independent Per-Object Erasure

Use an independent per-object entropy secret or independent object wrapping key so it cannot be re-derived from a surviving master.

If using derivation, include a protected per-object secret capable of independent destruction. Never treat `info`, object IDs, or salts as secret key material.

### 7.4. Master Key Deletion Blast Radius

If all tenant/object keys derive from one master, destroying the master wipes all dependent data. This may suit full-tenant or data-partition erasure, yet is dangerous for single-record deletion.

### 7.5. Derived Key Inventory

Record:

- Master key ID/version.
- KDF/algorithm/version.
- Salt/context schema version.
- `info`/domain separation identifier.
- Scope (tenant/object).
- Whether re-derivable.
- Master recovery sources.
- Exported/cached outputs.

Never record IKM/master secrets into metadata.

---

## 8. Inventorying All Key and Data Copies

### 8.1. Dependency Inventory

A minimal inventory should cover:

| Component | Question |
|---|---|
| Primary ciphertext | Which objects/current versions exist? |
| Noncurrent versions | Does storage versioning keep old copies? |
| Wrapped DEKs | How many envelopes and where? |
| Raw DEKs | Ever exported into apps/processes? |
| KEK | Immutable ID/version and state? |
| Alternate wraps | Are DEKs wrapped under other KEKs? |
| KMS/HSM replicas | Which regions/accounts/partitions? |
| Backups | Which snapshots, archives, offline vaults? |
| Escrow | Who holds recovery capabilities? |
| Derived keys | Reconstructible from a master? |
| Memory copies | Heap/core dumps, swap, VM snapshots? |
| Plaintext copies | Exports, analytics, caches, downstream? |
| Logs/traces | Any secrets or plaintext? |
| Third parties | Which processors received decrypted copies? |
| Legal hold | Any obligations to keep data/evidence? |

### 8.2. Dependency Graph

```mermaid
flowchart TB
    KEK["Shared KEK-v5"] --> W1["Wrapped DEK-A"]
    KEK --> W2["Wrapped DEK-B"]
    W1 --> A["Object A current"]
    W1 --> AB["Object A backup"]
    W2 --> B["Object B current"]
    W1 --> D["Worker cache / dump copy"]
    A --> X["Downstream plaintext export"]
    AB --> V["Archive snapshot"]
```

Deleting `KEK-v5` impacts objects A, B, and backups, yet may do nothing to worker dumps already holding raw `DEK-A` or downstream plaintext.

### 8.3. `UNKNOWN` Must Be an Official State

Example:

```text
dependency=offline-archive-2024
status=UNKNOWN
reason=restore-not-tested
```

Never auto-mark `ERASED` simply because no access logs appear. Uninspected archives may still hold wrapped keys/ciphertexts.

### 8.4. Denominators Must Cover Everything in Scope

Reporting "100% objects erased" while excluding backups, replicas, exports, or legal holds is misleading. Explicitly document scope, excluded systems, and rationale.

### 8.5. Inventory Is Not a One-Time Scan

Keys may be created/backed up/exported after an inventory snapshot. Freeze or gate changes during the deletion window, timestamp inventory snapshots, and reconcile subsequent events.

---

## 9. KMS/HSM: Disable, Schedule Deletion, and Destroy

### 9.1. Disable Is Not Crypto Erasure

Disable usually halts operations per provider state, yet:

- Can be re-enabled.
- Key material persists.
- Backups/replicas may remain.
- Exported raw keys keep working.
- Wrapped keys can still unwrap once re-enabled or via other paths.

Disable can serve as a containment/validation step prior to destruction, yet never self-reports as crypto-erased.

### 9.2. Pending Deletion Is Not Destroyed

Some KMS services provide a pending-deletion state and cancellation window. During this period, keys may remain recoverable or exhibit provider-specific semantics.

Read exact provider contracts for:

- Key type.
- Generated vs imported material.
- Region/account.
- Replica/multi-region behavior.
- Pending deletion window.
- Cancellation semantics.
- Backup/restore/escrow.
- Irreversibility point.

Never extrapolate from one provider to another.

### 9.3. HSM Object Deletion

HSMs may involve:

- Key object deletion.
- Partition/session cleanup.
- Backup domains.
- Secure backup/restore packages.
- Replicated HSM clusters.
- Vendor-specific zeroization.
- Tamper responses.

Deleting an object on one partition does not prove no backup objects remain in another security domain.

### 9.4. KMS Provider-Managed Backups

Providers may maintain internal durability/replication invisible to customers. Determine precisely what providers commit and what APIs allow.

If a provider supplies no customer-visible evidence for individual internal copies, reports should note the trust boundary on the provider service rather than claiming physical copy verification.

### 9.5. Key Aliases Are Not Material

Deleting or repointing an alias to another key does not destroy the old key's material. Run lifecycle operations against immutable key resources/material versions per exact provider semantics.

### 9.6. Customer-Managed vs Provider-Managed Keys

Distinguish:

- Customer-managed key resources.
- Provider-managed internal key material.
- Imported/BYOK material.
- HSM-generated non-exportable keys.
- External key manager references.

Each has different deletion/recovery semantics. Never apply one generic "delete key" runbook to all of them.

---

## 10. Backups, Replicas, and Escrow: Crypto Erasure's Biggest Adversaries

### 10.1. Backups Can Keep Keys Alive Post-Deletion

Example:

```text
Day 1: backup wrapped-DEK-A + KEK backup
Day 10: primary KEK destroyed
Day 30: restore old backup package
```

If backup KEKs/escrow remain restorable, the key path has not truly disappeared.

### 10.2. Immutable Backups

Immutable/WORM backups protect integrity against premature deletion, yet can conflict with immediate crypto erasure demands. Design for:

- Per-object/per-tenant key isolation.
- Retention of key backups.
- Legal hold exceptions.
- Backup encryption hierarchies.
- Erasure timing and auditing.
- Provider-specific object lock semantics.

### 10.3. Replication Can Multiply Key Paths

Cross-region replication can copy envelope metadata and wrapped DEKs. Deleting only primary metadata leaves replicas with decryption paths.

### 10.4. Escrow and Recovery Shares

If M-of-N shares exist to recover a KEK, crypto erasure must assess whether shares/recovery authorities can reconstruct the key. Deleting a KMS object while keeping enough shares to restore may negate erasure.

### 10.5. Backup Expiry Alone Does Not Equal Key Erasure

Waiting for backup retention expiry is meaningful only when:

- Retention enforcement is verified.
- No other copies/exports exist.
- Key backups do not reside in another vault.
- Backup media lifecycles are handled.
- No legal holds extend retention.

### 10.6. Recovery Design and Erasure Design Must Coexist

Good backups aid disaster recovery, yet key backups can obstruct crypto erasure. Define policies per data class: which data requires long-term recoverability, which requires independent erasure, who may override, and how it is audited.

---

## 11. Plaintext Copies: What Crypto Erasure Cannot Touch

### 11.1. Commonly Forgotten Plaintext Copies

- API responses already returned to clients.
- Browser caches/downloads.
- Mobile local storage.
- Search indexes.
- Analytics warehouses.
- BI extracts.
- Email attachments.
- Temporary exports.
- Support tickets.
- Debug logs.
- Crash dumps.
- In-memory caches.
- Third-party processors.
- Printed copies.

### 11.2. Key Deletion Does Not Affect Plaintext

If a downstream system already received plaintext, deleting the DEK does not remove that data. Downstream deletion requests/contracts, audit acknowledgments, or suitable media sanitization are needed.

### 11.3. Plaintext Caches

Caches can outlive deleted database records. Enforce TTLs, invalidation, memory cleanup, distributed cache controls, and auditing.

### 11.4. Memory Dumps

Raw DEKs can sit in heap/core dumps or snapshots. If dumps are retained, keys may remain recoverable after KMS key destruction. Handle dump artifacts and access.

### 11.5. Derived/Aggregated Data

Analytics data may shed raw record shapes yet preserve identifiable/recoverable information. Evaluate under data governance/privacy policies; object-level crypto erasure does not delete aggregates.

---

## 12. Public-Key Cryptography and Limits of Crypto Erasure

### 12.1. Private Keys Decrypting Data

If data is encrypted for a public key and only the matching private key can decrypt it, destroying the private key can eliminate a decryption path—provided no other private key copies, escrow, or recipient keys exist.

### 12.2. Multiple Recipients

A ciphertext may be encrypted under a DEK which is then wrapped for multiple recipient public keys:

```text
DEK-A
  +--> wrapped for recipient-1
  +--> wrapped for recipient-2
  +--> wrapped for recovery key
```

Destroying one private key is insufficient if another recipient or recovery key can still unwrap the DEK.

### 12.3. Public Keys Are Not Secrets

Deleting a public key does not destroy the private key, and generally creates no crypto erasure for ciphertext. Public keys can be derived from private keys or already exist widely.

### 12.4. Signing Keys Do Not Erase Signed Data

Destroying a private signing key stops new signing with that key if no copies remain, yet:

- Does not delete signed documents.
- Does not make old signatures unverifiable.
- Does not revoke issued signatures.
- Does not delete public keys/certificates.
- Does not delete signed tokens.

If the goal is invalidating authentication tokens, use revocation/session controls—a different problem from crypto erasure.

### 12.5. Certificate Revocation Is Not Crypto Erasure

CRL/OCSP/trust store updates alter trust decisions. They do not destroy key material or ciphertexts. Separate confidentiality erasure from authenticity/trust revocation.

---

## 13. Crypto Erasure Across Data Lifecycle and Retention

### 13.1. Data Lifecycle

```mermaid
flowchart LR
    Create["Create data"] --> Encrypt["Encrypt with scoped key"]
    Encrypt --> Store["Store ciphertext + envelope"]
    Store --> Use["Read/decrypt under authorization"]
    Use --> Retain["Retention / archive / backup"]
    Retain --> DeleteRequest["Erasure request / retention expiry"]
    DeleteRequest --> Inventory["Inventory all copies and key paths"]
    Inventory --> Gate["Legal, dependency and recovery gate"]
    Gate --> Destroy["Destroy unrecoverable key path"]
    Destroy --> Verify["Verify scope and record evidence"]
```

### 13.2. Erasure Triggers

Triggers may include:

- User/customer erasure requests.
- Contract termination.
- Retention expiry.
- Data minimization policies.
- Tenant decommissioning.
- Incident response.
- End of cryptoperiod combined with data disposal.

Triggers must be authenticated, scoped, and authorized. Never let clients pass arbitrary `keyId` values for self-destruction.

### 13.3. Legal Holds and Regulatory Retention

When legal holds, litigation, audits, or retention obligations apply, never destroy keys making mandatory-retained data inaccessible.

Determine:

- Which data the hold covers.
- Whether the hold blocks crypto erasure.
- Who holds authority to release holds.
- Whether data/keys can move to a restricted archive.
- When erasure may resume.

### 13.4. Cohort-Based Erasure

A tenant may hold multiple data classes with differing retention rules. Destroying the entire tenant key when one record expires is unnecessary. Use per-object/per-class key granularity when erasure requirements diverge.

### 13.5. Data Lifecycle Must Include Downstream

Erasure requests must define controller/processor duties, downstream deletion propagation, backups, analytics, and evidence. Never treat one KMS call as the entire privacy workflow.

---

## 14. Designing for Crypto-Erasure from the Start

### 14.1. Key Isolation

- Unique DEK per object/generation or per erasure unit.
- KEK scope aligned with tenant/data class.
- Immutable key IDs/versions in envelopes.
- Never share global DEKs across differing retention periods.
- Avoid creating unnecessary alternate wraps.
- Never allow derived keys regenerable from surviving masters if independent erasure is needed.

### 14.2. Versioned Envelope Format

Illustrative example:

```json
{
  "formatVersion": 2,
  "objectGenerationId": "record-7821-generation-4",
  "tenantRef": "tenant-42",
  "contentAlgorithm": "AES-256-GCM",
  "contentKeyId": "dek-opaque-981",
  "wrappingKeyId": "kms-immutable-object-wrap-441",
  "wrappedDekRef": "envelope-opaque-77",
  "aadSchemaVersion": 3,
  "erasureUnitId": "erasure-unit-7821"
}
```

This is an illustrative schema, not a KMS provider response. `tenantRef`/`objectGenerationId` must be checked against trusted registries and authorization, never trusting caller-supplied metadata blindly.

### 14.3. AAD Binding

AAD can bind:

- Tenant ID.
- Immutable object generation.
- Data purpose.
- Algorithm/version.
- Content key ID.
- Schema version.

This prevents substitution/cross-tenant confusion. Yet if AAD embeds mutable key IDs, rewrapping can cause tag failures. Separate content AAD from wrapping context per protocol.

### 14.4. Never Put Raw DEKs in Envelope Metadata

`wrappedDek` is ciphertext/wrapped material yet still needs access control and integrity. Never put plaintext DEKs into JSON/manifests/logs for restore convenience.

### 14.5. Recovery Policies Must Have Bounds

Backups/escrow of per-object wrapping keys can defeat independent erasure. Designs must specify which keys are backed up, retention periods, restore authorities, and when recovery paths cease.

### 14.6. Never Use Shared Keys for Granular Erasure Goals

If multiple objects share a DEK, crypto-erasing one object takes all others down with it. If sharing a KEK with independent DEKs, you can erase along the DEK path without destroying the shared KEK—provided all DEK/wrapped-DEK copies and alternate paths are eliminated.

---

## 15. Controlled Crypto Erasure Workflow

### 15.1. Eight Generalized Phases

```mermaid
flowchart TD
    A["1. Receive and authenticate erasure request"] --> B["2. Resolve exact erasure scope"]
    B --> C["3. Inventory data and all key paths"]
    C --> D["4. Check legal hold, retention and recovery constraints"]
    D --> E["5. Approve key-destruction plan"]
    E --> F["6. Destroy/revoke all required key paths"]
    F --> G["7. Reconcile replicas, backups, caches and downstream"]
    G --> H["8. Verify, audit and close with residual limits"]
```

### 15.2. Phase 1 — Authenticate Request

- Authenticate requester/tenant owner.
- Verify erasure request permissions.
- Log request ID, purpose, and timestamp.
- Prevent replay/double execution.
- Reject arbitrary client-passed KMS key IDs.
- Check legal/compliance and policy permissions.

### 15.3. Phase 2 — Resolve Exact Scope

Record:

```text
tenant
subject/object IDs
immutable object generations
data classes
retention partition
regions/accounts
known downstream processors
erasureUnitId
```

Never rely on logical aliases or ambiguous filenames as sole identifiers.

### 15.4. Phase 3 — Inventory All Key Paths

Locate:

- Raw DEKs/key objects.
- Wrapped DEK references.
- KEKs and parent keys.
- Alternate wrapping keys/recipients.
- Derived-key masters.
- KMS/HSM replicas.
- Backup/escrow packages.
- Heap/core dumps and snapshots.
- Plaintext exports/caches.
- Data lakes/search indexes/downstream copies.

### 15.5. Phase 4 — Legal Hold, Retention, and Recovery Checks

- Are legal holds active?
- Is backup retention still mandatory?
- Must data stay archived for audits despite infrequent access?
- Do downstream plaintext copies exist?
- Do customer-owned exports exist?
- Is the key shared with retained data?
- Which recovery paths will break?

If unclear, do not proceed with destructive operations.

### 15.6. Phase 5 — Approvals and Separation of Duties

- Data owner confirms scope.
- Key custodian confirms dependency graph.
- Security approves risk/cryptographic design.
- Legal/compliance confirms holds/retention.
- Operator executes operation.
- Auditor/independent reviewer inspects evidence.

Key deletion carries large blast radius and requires dual control/quorum per policy.

### 15.7. Phase 6 — Destroy Exact Key Paths

- Identify exact immutable key IDs/material versions.
- Disable/restrict if needed for validation.
- Destroy key material via provider-supported procedures.
- Delete/revoke alternate wraps and recovery capabilities in scope.
- Handle HSM backups/replicas/escrow.
- Never destroy a shared KEK when erasing only one object.
- Record provider request IDs and actual state readbacks.

### 15.8. Phase 7 — Reconcile All Copies

- Primary databases/object versions.
- Replicas and regional copies.
- Backup snapshots and archives.
- Key escrow/recovery shares.
- Caches, memory, dumps, and temp files.
- Analytics/search/downstream processors.
- External exports/processor acknowledgments.
- Media sanitization when policy requires.

Never assert all physical copies disappeared unless the provider supplies that evidence.

### 15.9. Phase 8 — Verify and Closeout

- Key state/deletion evidence from provider.
- Zero alternate unwrap/derive paths remaining per inventory.
- Representative ciphertext fails decryption via authorized recovery paths in controlled tests (no brute force).
- Out-of-scope data unaffected.
- Audits/approvals complete.
- Residual limitations and unknowns clearly stated.
- Erasure certificates/reports contain no raw secrets.

---

## 16. KMS/HSM Deletion Semantics: What to Read Carefully

### 16.1. States Are Not Synonymous

| State | Common meaning | Crypto-erasure claim? |
|---|---|---|
| Active | Operations permitted per policy. | No. |
| Disabled | Operations blocked per provider state. | Not yet. |
| Scheduled/pending deletion | Awaiting deletion, possibly with cancel window. | Not yet. |
| Destroyed/deleted | Provider reports key material/object destroyed per semantics. | Only one piece of evidence in full key-path review. |
| Alias removed | Logical name no longer points to key. | No. |
| Grant revoked | Principal lost grant permissions. | No. |
| HSM object deleted | Object removed from specific boundary. | Must check backups/replicas/security domains. |

### 16.2. Provider-Specific Questions

Before using KMS/HSM for crypto erasure, verify:

1. Does generated key material have internal backups?
2. What reimport/expiration behaviors apply to imported keys?
3. Does deletion have a pending window?
4. Can deletion be canceled?
5. Are multi-region replicas deleted together?
6. Can older key material versions still decrypt?
7. Can HSM backup blobs restore objects?
8. Can external key managers re-supply material?
9. Which audit events prove destruction?
10. What physical media sanitization commitments and limits does the provider state?

### 16.3. Do Not Guess Internal Copies

In provider-managed KMS, customers may lack visibility into physical backup copies. Rely on provider contracts, service controls, deletion confirmations, and risk acceptance. Document what was verified vs what lies inside the provider trust boundary.

### 16.4. External Key Managers

If KMS uses an external key manager/HYOK, check:

- Does the external key service hold separate backups?
- Can key material restore from another HSM?
- Does connectivity loss make keys temporarily unavailable or permanently destroyed?
- Do provider caches/cached key material exist?
- Must erasure requests propagate to the external manager?

### 16.5. Never Test Destructive Operations in Production

Verify provider deletion semantics using test keys in isolated environments. Never schedule/delete production KEKs just to "see if it can restore."

---

## 17. Backups and Immutable Retention

### 17.1. Key Deletion Can Conflict with Backup Retention

Organizations may need to retain encrypted backups for months/years. Crypto erasure can render them undecryptable before media retention ends, if policy permits and key copies are controlled.

### 17.2. Per-Object Key Backups Can Defeat Erasure

If backup vaults store per-object KEKs or sufficient recovery shares, organizations can restore keys after primary keys are destroyed. Backup designs must specify:

- Whether object-level keys are backed up.
- Backup key retention.
- Key deletion propagation.
- Escrow exceptions.
- Erasure timing.
- Restore authorization and auditing.

### 17.3. Immutable Ciphertext vs Mutable Key Paths

You can retain immutable ciphertext to meet storage retention while destroying keys to achieve confidentiality erasure. Yet ensure zero decryption paths and zero plaintext copies remain.

### 17.4. Backup Catalogs Also Hold Sensitive Metadata

Catalogs can reveal tenant/object/key references. Enforce access controls and retention; yet never confuse deleting catalogs with deleting key material.

### 17.5. Restores Post-Erasure Must Be Blocked

DR restores must not accidentally restore legitimately erased keys. Use erasure tombstones/denylists or authoritative lifecycle registries backed up independently and replayed into recovery environments.

If an old backup catalog lacks knowledge of an erasure, restores can resurrect key paths. This is one of the most critical failure modes.

---

## 18. Erasure Tombstones and Anti-Resurrection

### 18.1. The Problem

```text
T0: Backup snapshot contains wrapped DEK-A and key metadata
T1: Crypto erasure completes; key A destroyed
T2: Disaster recovery restores snapshot from T0
T3: Old key reference or backup copy is restored
```

If recovery systems do not know erasure happened, key/data paths can resurrect.

### 18.2. What Is a Tombstone?

An **erasure tombstone** is an immutable/protected record stating that an erasure unit, key ID, or generation was destroyed per policy and must not be restored/reactivated.

It may contain:

```text
erasureRequestId
erasureUnitId
tenant/object generation references
old immutable key IDs
scope and policy version
destroy event/provider references
effective time
approval references
restore-deny status
```

It contains no raw key material.

### 18.3. Tombstones Must Sit Outside Rolled-Back Backups

If tombstones sit inside the same old database snapshot, restoring the snapshot erases the tombstone. Maintain an independent, versioned/append-only registry/audit domain replayable during DR.

### 18.4. Blocking Resurrection in Restore Workflows

Before restoring key backups:

1. Load authoritative erasure tombstones.
2. Check key IDs, object generations, and erasure scopes.
3. Deny restore/reimport for crypto-erased keys.
4. Reconcile old backup manifests.
5. Audit denied resurrection attempts.

### 18.5. Tombstones Are Not Key Destruction

Tombstones block systems from restoring keys per policy. They do not delete raw keys held by attackers and do not replace provider deletion. Both controls are needed.

---

## 19. Data Copies and Media Sanitization

### 19.1. Crypto Erasure and Media Sanitization Complement Each Other

Crypto erasure excels when data is encrypted and keys can be destroyed independently. Media sanitization handles media via suitable methods (clear, purge, destroy per standards/devices).

If threat models demand physical elimination or providers cannot verify key-copy elimination, media sanitization or other data deletion remains necessary.

### 19.2. Not All Media Share Identical Semantics

- HDDs.
- SSDs/NVMe with wear leveling.
- Tape.
- Cloud-internal object storage.
- VM disks/snapshots.
- RAM/hibernation.
- Mobile flash.
- Backup appliances.

Overwriting one logical file does not prove all physical blocks were overwritten, particularly on flash and managed storage.

### 19.3. Cloud Storage

Customers rarely control physical media. Rely on provider data deletion/sanitization contracts, encryption-at-rest designs, key management, and audits. Never claim physical sector overwrites without evidence.

### 19.4. Key Deletion Does Not Replace Secure Media Disposal

If media holds plaintext data, raw keys, or unencrypted exports, crypto erasure of a KEK leaves those contents untouched. Inventory and sanitize appropriately.

---

## 20. Java 17: Deletion Gate Before Executing Crypto Erasure

The example below simulates a **policy gate** checking evidence before permitting a workflow to invoke provider destruction operations. The code **does not actually delete keys**.

Checked conditions:

- Data encrypted prior to storage.
- Key scope sufficiently narrow and unshared outside scope.
- Key copies, wrappers, replicas, backups, and escrow inventoried.
- No alternate derivation paths remain.
- Plaintext copies handled per policy.
- Legal holds/retention cleared.
- Dual control/approvals complete.
- Provider deletion semantics verified.
- Erasure tombstones/restore-deny controls ready.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CryptoErasureGateDemo {

    record ErasureScope(
            String erasureRequestId,
            String erasureUnitId,
            String immutableKeyId,
            String tenantRef,
            String dataClass) {}

    record Evidence(
            boolean encryptedBeforeStorage,
            boolean keyIsUniqueToScope,
            boolean rawKeyCopiesInventoried,
            boolean wrappedKeyCopiesInventoried,
            boolean replicasInventoried,
            boolean backupsAndEscrowReviewed,
            boolean derivedKeyPathEliminated,
            boolean plaintextCopiesHandled,
            boolean legalHoldCleared,
            boolean retentionApproved,
            boolean providerDeletionSemanticsVerified,
            boolean restoreTombstoneReady,
            boolean ownerApproved,
            boolean independentCustodianApproved) {}

    record Decision(boolean permitted, List<String> blockers) {}

    static Decision evaluate(
            ErasureScope scope,
            Evidence evidence) {

        Objects.requireNonNull(scope);
        Objects.requireNonNull(evidence);

        List<String> blockers = new ArrayList<>();

        if (scope.erasureRequestId() == null
                || scope.erasureRequestId().isBlank()) {
            blockers.add("MISSING_ERASURE_REQUEST_ID");
        }
        if (scope.erasureUnitId() == null
                || scope.erasureUnitId().isBlank()) {
            blockers.add("MISSING_ERASURE_UNIT_ID");
        }
        if (scope.immutableKeyId() == null
                || scope.immutableKeyId().isBlank()) {
            blockers.add("MISSING_IMMUTABLE_KEY_ID");
        }

        if (!evidence.encryptedBeforeStorage()) {
            blockers.add("DATA_NOT_PROVEN_ENCRYPTED");
        }
        if (!evidence.keyIsUniqueToScope()) {
            blockers.add("KEY_SCOPE_TOO_BROAD");
        }
        if (!evidence.rawKeyCopiesInventoried()) {
            blockers.add("RAW_KEY_COPIES_UNKNOWN");
        }
        if (!evidence.wrappedKeyCopiesInventoried()) {
            blockers.add("WRAPPED_KEY_COPIES_UNKNOWN");
        }
        if (!evidence.replicasInventoried()) {
            blockers.add("REPLICAS_UNKNOWN");
        }
        if (!evidence.backupsAndEscrowReviewed()) {
            blockers.add("BACKUP_OR_ESCROW_UNRESOLVED");
        }
        if (!evidence.derivedKeyPathEliminated()) {
            blockers.add("KEY_CAN_BE_DERIVED_AGAIN");
        }
        if (!evidence.plaintextCopiesHandled()) {
            blockers.add("PLAINTEXT_COPIES_UNRESOLVED");
        }
        if (!evidence.legalHoldCleared()) {
            blockers.add("LEGAL_HOLD_ACTIVE_OR_UNKNOWN");
        }
        if (!evidence.retentionApproved()) {
            blockers.add("RETENTION_NOT_APPROVED");
        }
        if (!evidence.providerDeletionSemanticsVerified()) {
            blockers.add("PROVIDER_DELETION_SEMANTICS_UNKNOWN");
        }
        if (!evidence.restoreTombstoneReady()) {
            blockers.add("RESTORE_RESURRECTION_NOT_BLOCKED");
        }
        if (!evidence.ownerApproved()) {
            blockers.add("DATA_OWNER_APPROVAL_MISSING");
        }
        if (!evidence.independentCustodianApproved()) {
            blockers.add("INDEPENDENT_CUSTODIAN_APPROVAL_MISSING");
        }

        return new Decision(blockers.isEmpty(), List.copyOf(blockers));
    }

    public static void main(String[] args) {
        ErasureScope scope = new ErasureScope(
                "erase-req-2026-001",
                "tenant-42-object-7821",
                "kms-object-key-opaque-91",
                "tenant-42",
                "CUSTOMER_DOCUMENT");

        Evidence evidence = new Evidence(
                true,  // encrypted before storage
                true,  // key unique to this erasure scope
                true,  // raw key copies inventoried
                true,  // wrapped key copies inventoried
                true,  // replicas inventoried
                true,  // backups and escrow reviewed
                true,  // no derivation path remains
                true,  // plaintext copies handled
                true,  // legal hold cleared
                true,  // retention approved
                true,  // provider semantics verified
                true,  // restore tombstone ready
                true,  // owner approved
                true   // independent custodian approved
        );

        Decision decision = evaluate(scope, evidence);

        if (!decision.permitted()) {
            System.out.println("ERASURE_BLOCKED");
            decision.blockers().forEach(System.out::println);
            return;
        }

        // This demo deliberately stops at authorization.
        // A production controller must call the exact provider
        // destruction workflow, verify its result, reconcile copies,
        // and write an immutable audit/tombstone record.
        System.out.println("ERASURE_ELIGIBLE_FOR_APPROVED_PROVIDER_WORKFLOW");
    }
}
```

### 20.1. Expected Output

```text
ERASURE_ELIGIBLE_FOR_APPROVED_PROVIDER_WORKFLOW
```

This only reflects all demo boolean flags set to `true`. It does not prove the evidence is genuine or that the provider deleted the key.

### 20.2. Negative Case

If `backupsAndEscrowReviewed=false` or `keyIsUniqueToScope=false`, the gate returns `ERASURE_BLOCKED` and lists blockers. Never override by setting booleans to `true` just to finish a workflow.

### 20.3. Limitations of the Demo

- Boolean evidence is passed in; code does not inspect KMS/HSM, backup vaults, or legal systems.
- No authenticated actors, RBAC/ABAC, signatures, or approval backends.
- Executes no `DeleteKey`, `Destroyable.destroy()`, or crypto operations.
- Does not address race conditions between inventory snapshots and new key creation/backups.
- No distributed transactions/tombstone replication.
- Does not prove absence of off-system plaintext copies.
- Production requires signed evidence references, timestamps, source identities, and provider readbacks.

### 20.4. Why Does the Gate Return Only "Eligible"?

Authorization and deletion execution are two distinct steps. A production controller must revalidate immediately before destructive calls, use idempotency/operation IDs, inspect actual post-call key states, and reconcile tombstones. Never allow stale check results from hours earlier to auto-delete keys.

---

## 21. Crypto Erasure Workflow Pseudocode

The snippet below is **pseudocode** illustrating control flow, not any cloud provider's API:

```text
cryptoErase(erasureRequest):

  request = authenticateAndAuthorize(erasureRequest)
  scope = resolveImmutableErasureScope(request)

  freezeNewWritesOrKeyReferencesForScope(scope)
  inventory = snapshotAllDataAndKeyDependencies(scope)

  assert noUnknownCriticalDependencies(inventory)
  assert noLegalHoldOrRetentionConflict(scope)
  assert keyPathIsUniqueToErasureUnit(scope, inventory)
  assert allPlaintextCopiesHandled(scope, inventory)
  assert noReDerivationOrAlternateWrapPath(scope, inventory)
  assert ownerAndIndependentCustodianApproved(scope)

  revalidateInventoryAndKeyState(scope)

  for each exact key material/version in approvedDestroySet:
      invokeProviderSupportedDestroy(keyId, operationId)
      readBackProviderState(keyId)
      recordProviderEvidence(keyId)

  publishImmutableErasureTombstone(scope, inventory, evidence)
  propagateTombstoneToAllRecoveryDomains()
  reconcileBackupsReplicasArchivesAndDownstreamSystems()

  assert noAuthorizedRecoveryPathRemains(scope)
  assert noRestoreWorkflowCanResurrectDestroyedKeys(scope)

  closeWithExplicitScopeAndResidualLimitations()
```

### 21.1. Freeze Writes and Key References

If workers keep creating objects/envelopes during inventory, deletion may miss newly generated dependencies. Use a lifecycle state like `ERASURE_IN_PROGRESS` to block new writes and key reference creation in scope.

### 21.2. Revalidate Immediately Before Destructive Action

Between inventory and destroy, changes may occur:

- New wrapped DEK.
- New replica.
- Backup snapshot.
- New escrow package.
- Legal hold.
- In-flight restore operation.

Revalidate and serialize destructive lifecycle changes per scope.

### 21.3. Idempotency and Retries

A provider timeout does not mean destroy failed; the provider may have executed it while the response was lost. Use operation IDs, state readbacks, and reconciliation before retrying. Never blindly repeat destructive calls.

### 21.4. Tombstones Must Commit Safely

If key destruction succeeds yet tombstone writes fail, DR could restore old backups and resurrect key paths. Design durable/independent tombstone stores and recovery procedures for partial-failure states.

---

## 22. Audit Evidence and Erasure Reports

### 22.1. Events to Record

```text
ERASURE_REQUEST_RECEIVED
REQUESTER_AUTHENTICATED
ERASURE_SCOPE_RESOLVED
DATA_AND_KEY_INVENTORY_SNAPSHOTTED
LEGAL_HOLD_CHECKED
RETENTION_APPROVED
KEY_SCOPE_AND_DERIVATION_VALIDATED
OWNER_APPROVED
INDEPENDENT_CUSTODIAN_APPROVED
DESTRUCTION_STARTED
PROVIDER_DESTROY_RESULT
PROVIDER_STATE_READBACK
TOMBSTONE_COMMITTED
TOMBSTONE_PROPAGATED
BACKUP_AND_REPLICA_RECONCILED
DOWNSTREAM_ACKNOWLEDGED
ERASURE_VERIFICATION_COMPLETED
ERASURE_CLOSED_WITH_LIMITATIONS
```

### 22.2. Metadata Fields

| Field | Purpose |
|---|---|
| `erasureRequestId` | Correlation. |
| `erasureUnitId` | Logical scope. |
| `tenant/objectGenerationRefs` | Data lineage. |
| `immutableKeyIds/materialVersions` | Key identity. |
| `keyPurpose/algorithm` | Crypto context. |
| `inventorySnapshotRef` | Dependency evidence. |
| `legalHold/retentionDecisionRef` | Governance. |
| `actor/approver/custodian` | Accountability. |
| `providerOperationId/state` | Provider result. |
| `tombstoneVersion` | Anti-resurrection. |
| `backupReplicaReconciliation` | Coverage. |
| `downstreamAcknowledgmentRefs` | External systems. |
| `scope/exclusions/unknowns` | Claim bounds. |
| `completedAtUtc` | Timestamp. |

Never write raw DEKs/KEKs, private keys, HSM PINs, recovery shares, or plaintext data into erasure reports.

### 22.3. Reports Must Describe Scope and Exclusions

Example:

```text
Erasure status: VERIFIED_WITH_SCOPE_LIMITS
Scope: object generation g4 for tenant-42
Key path: object wrapping key v1 destroyed; no alternate wrap found
Primary/replica/backup inventory: reconciled
Downstream plaintext exports: processor acknowledgments received
Provider internal physical media: governed by provider service contract
Previously exfiltrated copies: cannot be technically recalled
```

Never write `COMPLETE_EVERYWHERE` without ability to verify every copy.

### 22.4. Do Not Use Key Hashes as Proof of Erasure

Key fingerprint hashes help inventorying, yet do not prove key destruction. Especially for low-entropy keys, hashes could aid brute-force attacks. Use immutable IDs/provider evidence and protected audits rather than logging raw key hashes by default.

---

## 23. Failure Modes and Handling

| Failure | Consequence | Action |
|---|---|---|
| Key shared outside scope | Destroying key loses other data. | Block; redesign granularity or migrate first. |
| Backup keeps wrapped DEK | Key remains recoverable. | Reconcile backup/escrow or wait for retention/approved deletion. |
| Raw DEK exported | Destroying KMS object leaves copy intact. | Incident response; assess exposure. |
| Derived key regenerable | Key reappears post-erasure. | Destroy per-object derivation root/secret and all copies. |
| KMS key disabled yet re-enableable | Not irreversible erasure. | Execute lifecycle destroy per provider semantics. |
| Pending deletion still cancelable | Recovery path remains. | Wait for final state and verify. |
| Replica misses tombstone | DR may resurrect key. | Propagate/reconcile prior to closure. |
| Legal hold active | Erasure may violate retention. | Block and escalate. |
| Plaintext exports exist | Confidentiality not erased. | Downstream deletion/processor workflow. |
| HSM backup domain keeps key | Restorable. | Handle backup domain per policy. |
| Stale inventory | Misses new key copies. | Freeze writes and revalidate snapshot. |
| Destroy call timeouts | Unclear if provider deleted. | Readback/reconcile by operation ID. |
| Tombstone write fails | Backup restore may resurrect key. | Block closure; commit tombstone via recovery path. |
| Backup restore ignores tombstones | Key/data path resurrects. | Enforce denylist before import/restore. |
| Ambiguous erasure scope | Deletes wrong data. | Immutable object IDs and owner approval. |
| Weak AEAD design | Ciphertext readable despite key deletion. | Assess algorithm/nonce/key strength and residual risk. |
| KMS provider does not confirm physical copies | Cannot claim physical erasure. | Document trust boundary/provider contract. |
| Downstream processor unresponsive | Plaintext deletion unconfirmed. | `UNKNOWN`; track/contract escalation. |
| Analytics aggregates retain personal data | Object erasure leaves aggregates. | Data governance assessment and deletion path. |
| Restored key is compromised | Reactivates attacker capability. | Never restore active; replace/revoke. |
| Over-broad root key destruction | Multi-tenant data loss. | Block, dual control, blast-radius review. |

---

## 24. Case Study A: Crypto-Erasing a Record in Object Storage

### 24.1. Design

Each object generation has:

- A dedicated DEK.
- An independently erasable object-level wrapping key or recovery path.
- An immutable object generation ID.
- Authenticated envelope and AAD.
- Key inventory record.
- Independent tombstone store.

### 24.2. Workflow

1. Authenticate erasure request.
2. Resolve all object generations and downstream copies.
3. Check legal hold/retention.
4. Freeze writes for the erasure unit.
5. Inventory raw/wrapped DEKs, KEK, backups, replicas, escrow.
6. Verify object-level key path is unshared.
7. Approve destruction under dual control.
8. Destroy exact object-level key path.
9. Commit tombstone to authoritative recovery registry.
10. Propagate tombstone into DR/backup restore workflows.
11. Reconcile downstream plaintext copies.
12. Record report scope/exclusions.

### 24.3. If Using a Shared KEK

Never destroy a shared KEK to erase one object. Eliminate that object's unique DEK recovery path and all copies of wrapped DEKs/raw DEKs, or redesign the key hierarchy to support independent erasure.

---

## 25. Case Study B: Deleting an Entire Tenant

### 25.1. Context

Tenant A terminates contracts and requests data deletion. The system uses a tenant-specific KEK wrapping DEKs for all objects of the tenant.

### 25.2. Conditions

- `KEK-A` is not shared with other tenants.
- No raw `KEK-A` exports exist.
- All DEKs are wrapped solely along Tenant A's key path.
- Backups/escrow/replicas inventoried.
- Zero legal holds.
- Plaintext exports/downstream handled.
- Tenant-level tombstones stored independently.

### 25.3. Action

Destroying Tenant `KEK-A` can achieve crypto-erasure for all ciphertexts depending on `KEK-A`, provided no recovery paths remain. Verify key isolation and provider deletion semantics.

### 25.4. Residual Risk

- Previously downloaded plaintexts may persist.
- Ciphertext may persist in backups.
- Provider internal media deletion follows service contracts.
- Legal/audit records may retain metadata.
- Customer-owned copies sit outside service control.

---

## 26. Case Study C: Derived Keys from a Master Secret

### 26.1. Context

An application derives DEKs using HKDF from a tenant master secret and object ID. DEKs are not stored long-term.

### 26.2. Design Flaw

The team clears derived key caches and salt records while retaining the tenant master. Because object IDs are public, DEKs can be re-derived.

### 26.3. Improvements

- Use independent per-object secrets or wrapping keys.
- Or, if deleting the whole tenant, destroy the tenant master and all recovery copies.
- Assess impact across all objects derived from the master.
- Never treat salts/`info` as secrets.
- Maintain inventory mapping master versions to data dependencies.

### 26.4. Lesson

You cannot independently erase a derived key while keeping all secret inputs needed to recreate it.

---

## 27. Negative Tests and Acceptance Criteria

| Test | Scenario | Expected |
|---|---|---|
| `CE-01` | Object uses shared KEK with out-of-scope data. | Destruction gate blocks. |
| `CE-02` | Backup still holds wrapped DEK. | `UNKNOWN/INCOMPLETE`; block. |
| `CE-03` | Raw DEK once exported; dumps unhandled. | Do not claim crypto-erased. |
| `CE-04` | HKDF master survives and key is re-derivable. | Block erasure claim. |
| `CE-05` | Legal hold active. | Block destructive action. |
| `CE-06` | Pending deletion still cancelable. | Do not report complete. |
| `CE-07` | HSM replica retains key object. | Block/continue reconciliation. |
| `CE-08` | Restore pre-erasure snapshot. | Tombstone blocks key resurrection. |
| `CE-09` | Destroy call times out. | Readback/reconcile; no blind retry. |
| `CE-10` | Client passes arbitrary key ID. | Deny; resolve scope from trusted registry. |
| `CE-11` | DEK wrapped for a second recipient. | Block until alternate path handled. |
| `CE-12` | Downstream plaintext export deletion unconfirmed. | Report `INCOMPLETE/UNKNOWN`. |
| `CE-13` | Tombstone store unavailable. | Do not close erasure workflow. |
| `CE-14` | Inventory snapshot stale; new writes occurred. | Revalidate/freeze; block. |
| `CE-15` | KMS key disabled yet re-enableable. | Do not treat as destroyed. |
| `CE-16` | Public signing key deleted while private key persists. | Do not claim confidentiality erasure. |
| `CE-17` | Private signing key destroyed while signed document remains. | Do not claim document erased. |
| `CE-18` | Ciphertext exported alongside raw DEK. | Record residual exposure; do not claim attacker copy unreadable. |

### 27.1. Tests Must Not Be Destructive in Production

Use test keys/objects and isolated backup domains. Never destroy production KEKs to test whether data decrypts.

### 27.2. Verification Is Not Just "Decrypt Fails"

A decrypt failure could result from KMS outages, IAM denies, wrong AAD, corrupt ciphertext, or wrong key IDs. Distinguish:

- Provider confirms key destroyed.
- Zero approved alternate key paths.
- Backups/replicas/escrow reconciled.
- Tombstones enforced.
- Test path fails for the expected reason.

Never brute-force or try arbitrary keys.

### 27.3. Verify Out-of-Scope Data Remains Unaffected

For shared key hierarchies, verify out-of-scope objects/tenants still decrypt before closing workflows. This guards against accidental mass deletion.

---

## 28. Production Runbook: Crypto Erasure

### Phase A — Intake and Authentication

- Receive erasure request and authenticate requester.
- Record request ID, tenant, data subject/object scope.
- Resolve immutable object generations.
- Verify business/legal authority.
- Classify data classes and retention.

### Phase B — Inventory

- Freeze new writes/key references for scope.
- Snapshot key dependency graph.
- Inventory DEKs, KEKs, wrapping keys, root/derived keys.
- Inventory raw/wrapped copies, replicas, backups, escrow.
- Inventory plaintext exports, caches, logs, analytics, and downstream processors.
- Mark `UNKNOWN` for unverified locations.

### Phase C — Approval

- Data owner approval.
- Key custodian verification.
- Security review of blast radius.
- Legal/compliance retention decision.
- Independent approver/quorum.
- Confirm recovery/DR consequences.

### Phase D — Execute

- Revalidate inventory/key state.
- Disable/restrict per staged policy if needed.
- Destroy exact key path via provider-supported workflow.
- Verify provider state.
- Process all required copies/recovery paths.
- Commit immutable tombstone.
- Propagate tombstone to recovery systems.

### Phase E — Reconcile

- Primary, replicas, backups, archives.
- HSM/KMS security domains.
- Derived-key inputs.
- Memory dumps/snapshots.
- Downstream processors and plaintext exports.
- Restore workflow anti-resurrection.
- Media sanitization where required.

### Phase F — Verify and Close

- Confirm no approved recovery path remains in declared scope.
- Verify data outside scope remains available.
- Record provider operation evidence.
- Record exclusions, unknowns, and residual risks.
- Revoke temporary credentials/grants.
- Issue erasure report/certificate per policy.

---

## 29. Production Checklist: Crypto Erasure

### Design

- [ ] Data encrypted before storage.
- [ ] Keys generated from approved entropy/algorithms.
- [ ] Key granularity matches erasure scope.
- [ ] DEKs not shared across differing retention periods.
- [ ] Key hierarchy has no uncontrolled alternate recovery paths.
- [ ] Derived-key designs allow exact-scope deletion.
- [ ] Envelopes store immutable IDs, versions, and authenticated context.
- [ ] Backup/escrow strategies align with erasure policies.
- [ ] Tombstone stores stay independent of rollbackable snapshots.

### Before Deletion

- [ ] Erasure request authenticated/authorized.
- [ ] Immutable object generations and tenant scope resolved.
- [ ] Inventoried raw/wrapped keys, KEKs, replicas, backups, escrow.
- [ ] Memory dumps, swap, snapshots, and caches examined.
- [ ] Plaintext exports/downstream copies checked.
- [ ] Legal holds/retention cleared or exceptions approved.
- [ ] Shared key blast radius evaluated.
- [ ] Owner and independent custodian approved.
- [ ] Inventory revalidated right before destructive calls.

### Execution and Verification

- [ ] Exact provider key IDs/material versions destroyed.
- [ ] Provider semantics/pending deletion windows checked.
- [ ] KMS/HSM actual state read back.
- [ ] Backup/replica/escrow recovery paths reconciled.
- [ ] Derived keys cannot be regenerated from surviving secrets.
- [ ] Tombstones committed and propagated.
- [ ] Restore workflows block resurrection.
- [ ] Downstream plaintext deletions have acknowledgments or residual status.
- [ ] Out-of-scope data still decrypts/verifies.
- [ ] Audits contain no raw keys/plaintext.
- [ ] Reports state scope, exclusions, unknowns, and provider trust boundaries.

---

## 30. Self-Check Questions

**Q1.** What is crypto erasure?

**Hint:** destroying all key recovery paths needed so in-scope ciphertexts are no longer decryptable under the threat model.

**Q2.** Does crypto erasure delete ciphertexts from backups?

**Hint:** no; ciphertexts may persist while lacking valid keys.

**Q3.** If an attacker took raw DEKs and ciphertext, does destroying the KMS key recall their copy?

**Hint:** no; exfiltration cannot be reversed.

**Q4.** Why must keys be unique to the erasure scope?

**Hint:** shared keys cause accidental deletion of out-of-scope data or block granular deletion.

**Q5.** Is a per-object DEK wrapped under a shared KEK sufficient to erase a single object?

**Hint:** only if all DEK/wrapped-DEK copies and object recovery paths are handled; never destroy the shared KEK.

**Q6.** Why is deleting a wrapped DEK only from the primary DB insufficient?

**Hint:** backups, replicas, archives, alternate wraps, or raw DEK copies may persist.

**Q7.** Why does destroying a shared KEK have a large blast radius?

**Hint:** many DEKs/objects depend on it.

**Q8.** When can an HKDF-derived DEK be regenerated?

**Hint:** while master IKM and inputs/context survive.

**Q9.** Is deleting the salt sufficient to prevent re-derivation?

**Hint:** usually no; salts are non-secret and can be stored/rebuilt.

**Q10.** Is disabling a KMS key crypto erasure?

**Hint:** no; it can be re-enabled or key copies/recovery may persist.

**Q11.** Does pending deletion mean a key is irreversibly destroyed?

**Hint:** not necessarily; semantics/windows depend on the provider.

**Q12.** Why are erasure tombstones needed?

**Hint:** to prevent backup restores from resurrecting validly erased keys.

**Q13.** Do tombstones replace provider key destruction?

**Hint:** no; they block restores per policy yet do not erase key material.

**Q14.** Why must tombstones stay outside old snapshots?

**Hint:** snapshot restores can roll back and lose tombstones.

**Q15.** Does crypto erasure delete downstream plaintext?

**Hint:** no; a downstream deletion workflow is required.

**Q16.** Does destroying a private signing key delete signed documents?

**Hint:** no; signatures can still verify with public keys.

**Q17.** Does deleting a public key render ciphertext undecryptable?

**Hint:** no; private keys hold decryption capability in public-key encryption.

**Q18.** Why check multiple recipients in public-key envelopes?

**Hint:** other recipients can still unwrap the same DEK.

**Q19.** How does media sanitization differ from crypto erasure?

**Hint:** one processes media; the other eliminates decryption capability via key destruction.

**Q20.** Why can legal holds block crypto erasure?

**Hint:** key destruction can render mandatory-retained data inaccessible.

**Q21.** If a KMS provider does not expose physical backup copies, what should reports say?

**Hint:** state provider trust boundaries/contracts and evidence limits without overclaiming.

**Q22.** If inventory still shows `UNKNOWN`, can completion be reported?

**Hint:** no; unknown critical dependencies block claims.

**Q23.** Why freeze writes during inventory?

**Hint:** avoids creating new key/envelope dependencies post-snapshot.

**Q24.** If destroy times out, should it be retried immediately?

**Hint:** no; readback/reconcile by operation ID first.

**Q25.** A key can be restored from escrow after the KMS object was destroyed. Is crypto erasure complete?

**Hint:** no, if escrow still allows key recovery.

**Q26.** Why check out-of-scope data after destruction?

**Hint:** verifies key granularity and prevents collateral data loss.

**Q27.** Why shouldn't a global KEK be used to crypto-shred individual records?

**Hint:** destroying the key loses decryptability across all records using that KEK.

**Q28.** If object ciphertext remains in immutable backups, can crypto erasure still succeed?

**Hint:** potentially under the threat model if all key/recovery paths were destroyed with zero plaintext/raw key copies; state scope and retention clearly.

---

## 31. Summary: Crypto Erasure Erases Decryptability, Not a Magic Eraser for Every Copy

Crypto erasure can be a powerful tool for handling encrypted data, especially when ciphertext must stay in backups/immutable storage while eliminating future access. Yet its effectiveness hinges entirely on key hierarchy design and ability to inventory every recovery path.

Core takeaways:

1. **Key destruction works only when it is the sole key path** to decrypt in-scope data.
2. **Per-object/per-tenant key isolation** dictates granular erasure capability and blast radius.
3. **Revoke, disable, alias removal, and pending deletion do not equal destroy.**
4. **Wrapped DEKs, backups, replicas, escrow, and derived keys** can all preserve recovery paths.
5. **Destroying shared KEKs can lose out-of-scope data**; use dependency graphs and dual control.
6. **Plaintext exports, raw key exfiltration, and memory dumps do not vanish** when KMS keys are destroyed.
7. **Anti-resurrection tombstones** keep DR from restoring deleted keys.
8. **Legal holds, retention, and downstream processors** belong inside erasure workflows.
9. **Provider KMS/HSM semantics differ**; read exact contracts and document trust boundaries.
10. **Media sanitization and crypto erasure complement each other**, not replacing one another in all cases.
11. **Test both negative paths and out-of-scope data** to prove no collateral erasure occurred.
12. **UNKNOWN is not PASS**; never overclaim while backups/escrow/downstream remain unverified.

A trustworthy crypto erasure workflow answers four questions: **which data is protected, which keys can decrypt it, where every key recovery path resides, and what evidence proves those paths were eliminated within the exact scope?**

### Background References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key lifecycle, protection, compromise, backups, and destruction.
- **NIST SP 800-88**, *Guidelines for Media Sanitization* — media sanitization and cryptographic erase where applicable; follow current revision and device scope.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — key hierarchy, custody, lifecycle, and governance.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — access control, auditing, media protection, contingency, and data disposal.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — HSM boundaries, key handling, and roles/services.
- **NIST SP 800-38D**, *Recommendation for Block Cipher Modes of Operation: GCM and GMAC* — AEAD, nonces, and authentication.
- **NIST SP 800-38F**, *Methods for Key Wrapping* — protecting key material during wrapping.
- **PKCS #11 (Cryptoki)** — HSM key object attributes and lifecycle operations.
- **Java SE 17 JCA/JCE documentation** — key objects, `Destroyable`, provider operations.
- **OWASP Key Management Cheat Sheet** — key storage, lifecycle, backups, rotation, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet** — DEK/KEK, envelope encryption, and data protection.
- **OWASP Secrets Management Cheat Sheet** — secret lifecycle, access, and exposure.
- **OWASP Logging Cheat Sheet** — audit evidence and keeping keys/plaintext out of logs.
