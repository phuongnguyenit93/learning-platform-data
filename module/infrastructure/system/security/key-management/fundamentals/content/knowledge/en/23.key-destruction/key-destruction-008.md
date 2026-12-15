# Destroy KEK: Safely and Verifiably Destroying Key Encryption Keys

A platform stores millions of records encrypted with **AES-GCM Data Encryption Keys (DEKs)**. Each DEK is protected by a **Key Encryption Key (KEK)** inside KMS/HSM. When a tenant terminates service, the operations team receives a data deletion request per policy. One proposal emerges: **call `DeleteKey` on the tenant's KEK** and mark the request complete.

That operation can be part of **crypto-erasure**, yet only when the KEK is truly the sole required path to unwrap the corresponding DEKs, all copies/recovery paths have been inventoried, plaintext DEKs no longer reside in caches/processes, and retention/legal-hold requirements have been resolved. If a backup still holds the KEK, a plaintext DEK persists in a memory dump, or DEKs were wrapped under another KEK, the data may still be readable.

Conversely, if the business only wants to **retire an old KEK after rotation**, immediate destruction can lose the ability to decrypt valid archives and backups. EDKs must be rewrapped to a new KEK or data re-encrypted under new DEKs prior to destruction.

**Destroying a KEK** is the decision to eliminate the usability of key material from the system and all controlled recovery paths. This is a potentially irreversible step impacting data, backups, services, and retention obligations. This lesson guides distinguishing **disable, retire, revoke, schedule deletion, and destroy**, building a dependency inventory, choosing between crypto-erasure and retirement, organizing a destruction ceremony, checking KMS/HSM semantics, and retaining evidence.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the content connects the key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction with **key hierarchy, envelope encryption, DEK/KEK, backup/DR, quorum, IAM, auditing, and compliance**. The goal is ensuring organizations destroy a KEK only when they know precisely **what will become unopenable afterward**, and can prove the operation completed within exact scope.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the role of a **KEK** in envelope encryption and its relationship to DEKs, EDKs, child KEKs, and backup wrapping keys.
2. Distinguish **disable, suspend, retire, revoke, schedule deletion, destroy, and crypto-erasure**.
3. Identify which data/dependencies will lose access when a KEK is destroyed.
4. Build a **dependency inventory** covering EDKs, backups, archives, replicas, escrow, caches, HSM backups, and key hierarchies.
5. Distinguish **retirement after migration** from **intentional crypto-erasure** to pick the right destruction conditions.
6. Understand differences between **KMS deletion semantics, HSM zeroization, imported key material, and provider-managed keys**.
7. Design **approvals, quorum, dual control, and destruction ceremonies** for sensitive KEKs.
8. Evaluate limits of crypto-erasure when plaintext DEKs, alternative wrapping, backups, or attacker copies persist.
9. Design workflows for **dry-runs, hold periods, cancellation windows, final deletion, and independent verification**.
10. Write a policy gate in **Java 17** to block destruction when dependency inventory is incomplete, legal holds exist, or approvals are missing.

## 2. KEK in the Key Hierarchy

### 2.1. DEK and KEK Perform Two Different Tasks

- **DEK (Data Encryption Key):** directly encrypts contents, e.g., AES-256-GCM for a record, object, or batch.
- **KEK (Key Encryption Key):** protects DEKs via Wrap/Unwrap or Encrypt/Decrypt per the designed mechanism.
- **EDK (Encrypted Data Key):** DEK wrapped/encrypted by a KEK; EDKs can be stored alongside ciphertext.

~~~mermaid
flowchart TD
    P["Plaintext record"] --> D["DEK"]
    D --> E["AES-GCM Encrypt"]
    E --> C["Ciphertext + nonce + tag + AAD"]
    D --> W["Wrap with KEK"]
    K["KEK in KMS/HSM"] --> W
    W --> X["EDK / Wrapped DEK"]
    C --> DB[("Encrypted database")]
    X --> DB
    K --> B["KMS/HSM backup / recovery path"]
~~~

When reading, the application typically fetches the EDK and metadata, calls KMS/HSM to unwrap the DEK, and then uses the DEK to verify the tag and decrypt the ciphertext. **The KEK can be non-exportable**, yet plaintext DEKs may appear in the process if the API returns the DEK to the application.

### 2.2. Destroying a KEK Can Affect Large Volumes of Data

A single KEK may wrap:

- Many DEKs per record/object.
- DEKs across multiple data batches.
- One or more child KEKs in the hierarchy.
- Backup wrapping keys or HSM backup objects, depending on design.
- Key material serving multiple environments/regions if improperly scoped.

Hence, the **blast radius of a KEK** is usually larger than a single DEK. Before destroying, determine exact **key ID/version, tenant, purpose, region, account, partition, and all dependencies**.

### 2.3. Key Hierarchies Need a Dependency Graph

~~~mermaid
flowchart TD
    R["Recovery root / backup wrapping key"] --> H["HSM backup object"]
    R --> K0["Platform KEK"]
    K0 --> K1["Tenant KEK A"]
    K0 --> K2["Tenant KEK B"]
    K1 --> E1["EDK set A"]
    K2 --> E2["EDK set B"]
    E1 --> D1["DEK A1, A2, A3"]
    E2 --> D2["DEK B1, B2"]
    D1 --> C1["Ciphertext A"]
    D2 --> C2["Ciphertext B"]
~~~

If **Tenant KEK A** is destroyed, Tenant B's data should remain unaffected. If **Platform KEK** is destroyed, recovery paths for both Tenant KEK A/B and backup objects may simultaneously be lost. **Never pick keys to destroy solely by alias name or `lastUsedAt`**; rely on a reconciled dependency graph.

### 2.4. A Key May Have Multiple Opening Paths

An EDK can be protected by:

- The primary KEK in KMS/HSM.
- A standby/DR KEK per approved workflow.
- Another wrapping key after rewrapping.
- A plaintext DEK copy cached or exported by an application.
- A backup copy of the KEK or recovery root.

**Destroying one KEK object does not prove DEKs lost decryptability** if any of the above paths persist. Conversely, when the key hierarchy is properly designed and no alternative copy exists, destroying the KEK can make corresponding EDKs unwrappable through legitimate systems.

## 3. Destroy Differs from Disable, Retire, and Revoke

### 3.1. States and Actions

| Action/state | Meaning | Reversible? | Typical impact |
|---|---|---|---|
| **ACTIVE** | Allowed for use per policy | Yes | Encrypt/Wrap or granted operations |
| **DISABLED** | Provider blocks some or all crypto operations | Usually re-enableable | Temporarily halts usage; does not necessarily erase material |
| **SUSPENDED** | Policy/incident temporarily locks usage | Depends on implementation | Halts operations during investigation |
| **RETIRED** | Not used for new purposes; may keep historical decrypt/unwrap | Usually yes | Old data may still require the KEK |
| **REVOKED** | Permissions/certificate/key usage withdrawn in a trust/policy domain | Depends on revocation type | Does not mean raw material was erased |
| **PENDING_DELETION** | Scheduled for destruction, possibly in a waiting period | Cancelable depending on provider | Final window to cancel/restore |
| **DESTROYED** | Material/key object destroyed per provider semantics | Usually no | Crypto operations can no longer execute with that material |

**State names are inconsistent across KMS/HSM vendors.** One provider uses Enabled/Disabled, another uses PendingDeletion/Deleted, and an HSM may expose zeroize or destroy object commands. Read the exact provider contract and verify practical effects.

### 3.2. Disable Is Not Destroy

Disabling a KEK may stop new unwraps, yet:

- Key backups may still exist.
- The provider may allow re-enabling.
- Previously unwrapped plaintext DEKs may remain in JVM/caches.
- Another replica or region may keep the key object enabled.
- Operators may hold permissions to restore/import the key.

Thus, disable is useful for **containment, pausing, or retirement transitions**, yet does not prove crypto-erasure.

### 3.3. Retire Is Not Destroy

During rotation, an old KEK may transition to **read-only/historical Unwrap** to open old EDKs while the new KEK protects new DEKs. As long as archives/backups still depend on the old KEK, destroying it can lose valid data.

Retirement typically aims to:

1. Stop wrapping new DEKs under the old KEK.
2. Rewrap EDKs to the new KEK if needed.
3. Inventory archives, backups, replicas, and legal holds.
4. Verify end-to-end restores.
5. Consider destruction only after no dependencies needing retention remain.

### 3.4. Revoke Does Not Automatically Destroy Key Material

Revoking IAM grants, revoking certificates, revoking key usage policies, and destroying key objects are distinct operations. A KMS key can remain intact after a role is revoked; a revoked certificate does not delete the private key; a disabled KEK does not delete EDKs or plaintext DEKs.

### 3.5. Destroy Is an Irreversible Decision

Before destroying, answer:

- Does any **data retention/legal hold** still require reading data?
- Do **backups/DR** need the key for recovery?
- Are any **child keys or EDKs** still authorized for use?
- Do **recovery shares, escrow, replicas, or imported material** exist?
- Do plaintext DEKs/key handles/caches still persist?
- Is there an **alternative wrapping path** unknown to the organization?
- Who approved the destruction scope and method?

If answers are unclear, there is insufficient basis to declare KEK destruction complete.

## 4. Two Purposes for Destroying a KEK: Retirement vs Crypto-Erasure

### 4.1. Retirement After Migration

The goal is to **stop depending on the old KEK while keeping accessible data readable**. Prior to destruction:

1. Stop creating new EDKs with the old KEK.
2. Move EDKs needing retention to the new KEK via **rewrap** or equivalent migration mechanisms.
3. Verify ciphertexts, AAD, wrapping contexts, and key references remain valid.
4. Update backups/archives/replicas per retention and migration policy.
5. Verify no valid DEKs/child KEKs remain unwrappable solely by the old KEK.
6. Test DR restores using the new key hierarchy.
7. Only after dependency inventory hits zero within the retained scope, destroy the old KEK.

~~~mermaid
flowchart TD
    A["KEK-v1 ACTIVE"] --> B["Stop new Wraps using v1"]
    B --> C["KEK-v2 ACTIVE"]
    C --> D["Rewrap retained EDKs: v1 -> v2"]
    D --> E["Check primary, archives, backups, replicas"]
    E --> F{"Valid v1 dependencies remain?"}
    F -->|"Yes"| G["Keep v1 RETIRED, continue migration"]
    G --> E
    F -->|"No"| H["Restore drill + approval"]
    H --> I["Destroy KEK-v1"]
~~~

### 4.2. Intentional Crypto-Erasure

The goal is to **make data within a defined scope inaccessible by destroying required key material**. For instance, a tenant reached end of retention, the organization is authorized to delete data, and chooses to eliminate DEKs/KEKs under a crypto-erasure design.

Before destroying, verify:

- All ciphertexts in scope are identified.
- All EDKs to be rendered unusable genuinely depend on this KEK.
- No alternative wrapping keys, recovery copies, escrow, or replicas can unwrap EDKs.
- No plaintext DEKs remain in caches, processes, dumps, backups, or devices.
- No legal holds or conflicting retention obligations exist.
- Data and key copies outside the system are accounted for.
- Approved **erasure scope and assurance level**; never claim broader than evidence.

**Crypto-erasure is not a single `DeleteKey` command.** It is a synchronized data and key lifecycle workflow.

### 4.3. Choosing the Right Intent Before Planning

| Question | Retirement after migration | Intentional crypto-erasure |
|---|---|---|
| Must data remain readable afterward? | **Yes** | By design, data in scope becomes unreadable |
| Must EDKs be rewrapped to another KEK? | Usually yes | No for EDKs in the erasure scope; possibly yes for out-of-scope data |
| Can data-recovery backups be retained? | Yes, if retention requires | Must not keep unwrapping paths for in-scope data if crypto-erasure is the goal |
| Is an inventory needed? | Yes | **Mandatory and strictly scoped** |
| Can destruction proceed under legal hold? | No | No |
| Primary evidence | No retained dependencies remain; new DR succeeds | No valid key paths remain out of scope and provider deletion completed |

### 4.4. One Request May Contain Two Scopes

For example, a tenant closes service while holding:

- **Invoice records** requiring retention per archival terms.
- **Temporary session data** eligible for immediate deletion.
- **Fraud investigation records** under legal hold.

You cannot destroy a single KEK shared across all three groups if doing so renders invoices and legal-hold records unreadable. You may need to **separate KEKs by data class/retention scope**, rewrap retained data, and crypto-erase only the key hierarchy dedicated to temporary data.

## 5. Dependency Inventory Before Destruction

### 5.1. Must Locate All Places Holding or Unwrapping Keys

A thorough inventory goes beyond querying EDKs in the primary database. Inspect:

1. **KMS key object:** key ID/version, account/project, region, partition, state, key purpose, aliases.
2. **EDKs in primary data stores:** databases, object storage, message payloads, search indexes, and caches.
3. **DEKs/child KEKs:** whether the key hierarchy has child keys wrapped by the target KEK.
4. **Backup/restore:** HSM backup blobs, snapshots, database backups, offline tapes, recovery media.
5. **Replicas/multi-region:** key replicas, cross-region copies, DR accounts, failover clusters.
6. **Escrow/recovery:** recovery shares, split knowledge, escrow agents, break-glass packages, and quorum tokens.
7. **Application memory:** plaintext DEK caches, process memory, sidecars, local agents, JVM heap, swap/core dumps.
8. **Export/import:** ever-exported raw material, BYOK source files, import wrapping packages, staging locations.
9. **External consumers:** partner systems, offline archives, data exports, and downstream pipelines.
10. **Operational artifacts:** logs, debug dumps, crash reports, support bundles, temporary files, and CI artifacts.
11. **Alternative wrappers:** EDKs already rewrapped under another KEK, duplicate wrapped DEKs, or backup key versions.
12. **Provider-managed recovery:** provider backups, key version retention, deletion waiting periods, and recovery options.

Not every item can be observed automatically. Record **evidence source, owner, inventory timestamp, and observability limits**.

### 5.2. Sample Dependency Inventory Table

| Dependency | Question to answer | Evidence required |
|---|---|---|
| **EDK references** | How many EDKs are wrapped under this keyRef/version? | Query by immutable key ID/version, counts, and samples |
| **Child KEKs** | Are any keys wrapped by this KEK? | Key hierarchy registry and provider metadata |
| **Backups** | Which backups need the KEK to restore? | Backup catalog, manifests, restore tests |
| **Replicas** | Which regions/accounts retain key objects or material? | Provider inventory, replication status |
| **Escrow/shares** | Do any recovery paths exist to reconstruct the key? | Custody records, share-set inventory |
| **Plaintext DEK caches** | Which processes still hold unwrapped DEKs? | Cache lease metrics, workload inventory, shutdown evidence |
| **Imported/exported material** | Do raw key copies exist outside KMS/HSM? | BYOK/import records, secret scanning, forensics |
| **External copies** | Which partners/archives hold EDKs or DEKs? | Data lineage, contracts, partner confirmation |
| **Legal hold** | Does any data scope require retaining readability? | Legal/compliance approval |
| **Provider deletion** | Does deletion have a pending window or backup retention? | Provider API status and documentation |

### 5.3. Inventory Must Bind to Immutable Identity

Never query dependencies solely by an alias like **tenant-kek-current**. Aliases can shift from v4 to v5 while historical ciphertexts still reference v4.

Each entry should specify:

- Provider/account/region/partition.
- **Immutable key ID and material version** (if exposed by provider).
- Purpose, algorithm, owner, tenant/environment.
- Key state and effective time.
- Parent/child relationships.
- Dependency object ID, storage location, and retention class.
- Backup/replica/escrow identifiers.

If the provider uses opaque ciphertext blobs and manages material versions internally, store **provider reference/blob semantics** per contract rather than guessing versions from aliases.

### 5.4. Missing Inventory Data Must Fail Closed

If an archive cannot determine key versions, or a backup catalog cannot answer which KEK its EDKs use, you cannot conclude **zero dependencies**.

You must:

1. Set the dependency to **UNKNOWN**, never assuming zero.
2. Gather evidence from backup manifests, provider audits, data lineage, and owners.
3. Quarantine the destroy operation while scope remains unconfirmed.
4. If evidence cannot be recovered, explicitly record **uncertainty and risk acceptance** per governance; never report crypto-erasure as proven.

### 5.5. Do Not Confuse EDK Count with Data Count

One record may hold multiple EDKs due to rewrapping/rotation. One EDK may protect a DEK encrypting many objects. One DEK may have been copied outside its EDK. Therefore:

- **`EDK count = 0`** does not automatically prove no plaintext DEKs/ciphertexts remain.
- **`EDK count > 0`** may represent retained dependencies or dependencies intentionally slated for crypto-erasure.
- Map **EDK → DEK → ciphertext/data scope** and alternative wrappers.
- Counts require **snapshot time, query coverage, pagination completeness, and source-of-truth**.

## 6. Crypto-Erasure: Effectiveness and Limits

### 6.1. Conditions for KEK Destruction to Block Unwrapping EDKs

In a simple model:

\[
EDK = Wrap(KEK, DEK)
\]

If KEK material is genuinely destroyed with no copies/recovery paths, unwrapping the EDK with that KEK becomes impossible. If the EDK is the sole path to obtain the DEK, corresponding ciphertexts can become undecryptable through legitimate systems.

Yet this conclusion depends on these conditions:

1. The KEK is the **exact material** that wrapped the in-scope DEKs.
2. No backups/replicas/escrow/imported copies remain capable of recovering the KEK.
3. No alternative KEKs or rewrapped EDK copies exist.
4. No plaintext DEKs remain in memory/caches/processes/exports.
5. No other key was used directly to encrypt content.
6. The provider completed deletion per committed semantics.
7. All systems are accounted for in scope, including organization-controlled external copies.

### 6.2. Destroying a KEK Does Not Delete Ciphertext

Crypto-erasure typically **eliminates decryptability**, not necessarily ciphertext bytes:

- Database rows still exist.
- Object storage may still hold encrypted files.
- Backups may still retain ciphertexts and EDKs.
- Logs may still hold metadata or even plaintext if applications mislogged earlier.

Therefore, if requirements demand **erasing data from storage**, lifecycle deletion for ciphertexts, backups, and replicas may still be needed per policy. **Crypto-erasure and storage deletion are two different controls** that complement rather than fully replace each other.

### 6.3. Already Unwrapped Plaintext DEKs Are a Bypass

After Unwrap:

~~~text
KMS/HSM: Unwrap(KEK, EDK) -> plaintext DEK
                                  |
                                  v
                            Application RAM
                                  |
                       +----------+----------+
                       |                     |
                    Decrypt              Cache/Export
                       |                     |
                  Plaintext              DEK copy
~~~

If a DEK sits in a memory dump, cache, swap, crash report, or another system, destroying the KEK does not erase that DEK. You must:

- Stop or drain workloads that unwrapped DEKs.
- Revoke sessions/grants and wait for/verify cache lease expirations per policy.
- Control heap dumps, core dumps, swap, telemetry, and temporary files.
- Verify no plaintext DEKs were exported outside the boundary.
- Consider data re-encryption or incident response if key exposure is indicated.

**Never claim absolute crypto-erasure based solely on KMS `DeleteKey` succeeding** without controlling plaintext DEK copies.

### 6.4. Attackers Who Copied Data Before Destruction

If an attacker holds **ciphertext + plaintext DEK** before KEK destruction, they can still decrypt their copied ciphertext. If an attacker holds ciphertext and a restorable KEK/backup copy, they also retain decryption capability.

Crypto-erasure protects data against **future access through eliminated key paths**; it cannot recall plaintext or key material already copied by adversaries.

### 6.5. Crypto-Erasure Does Not Override Retention/Legal Holds

Before destroying a KEK, determine whether data has:

- Contractual or statutory retention periods.
- Legal holds, investigations, or e-discovery.
- Obligations to preserve audits, records, or digital signatures.
- DR recovery requirements over a timeframe.

If data must remain readable, crypto-erasure destroys the ability to fulfill that obligation. **Data owner approval does not override legal/compliance decisions when holds exist.**

### 6.6. Assurance Levels Must Be Stated Accurately

Instead of saying **"all data copies were permanently erased,"** evidence may only prove:

- Target KEK object transitioned to DESTROYED per provider.
- Provider no longer supports crypto operations with that key material.
- EDKs within inventory scope can no longer be unwrapped via primary paths.
- Managed backups/replicas were handled per retention.
- Workloads potentially holding plaintext DEKs were stopped or leases expired.

Explicitly state **scope and observability limits** to avoid overclaiming beyond evidence.

## 7. Rewrapping and Re-Encrypting Before Destruction

### 7.1. Rewrap EDKs: Change KEK, Keep DEK

If the goal is retiring `KEK-v1` while keeping data readable:

~~~text
DEK = Unwrap(KEK-v1, EDK-v1, wrapContext-v1)
EDK-v2 = Wrap(KEK-v2, DEK, wrapContext-v2)

Content ciphertext: unchanged
Content DEK: unchanged
Content nonce/tag/AAD: kept if content format is unchanged
Wrapping metadata: updated for KEK-v2
~~~

If the provider supports server-side rewrap/re-encrypt, prioritize evaluating paths that **do not return plaintext DEKs to applications**. Not every KMS supports rewrapping across all providers/key types or EDK formats.

### 7.2. Re-Encrypt Content: Change the DEK Too

If the goal is eliminating `DEK-v1` or re-protecting data:

~~~text
plaintext = Decrypt(DEK-v1, ciphertext-v1, nonce-v1, aad-v1)
DEK-v2 = GenerateDataKey()
ciphertext-v2 = Encrypt(DEK-v2, plaintext, nonce-v2, aad-v2)
EDK-v2 = Wrap(KEK-v2, DEK-v2, context-v2)

Persist new envelope atomically
~~~

Re-encryption changes **ciphertext, nonce, tag, DEK reference, and EDK**. Generate fresh nonces per algorithm rules and manage transactions/versions so newer updates are not overwritten.

### 7.3. Comparing the Two Approaches

| Characteristic | Rewrap | Re-encrypt |
|---|---|---|
| Changes KEK wrapping layer | Yes | Possibly |
| Changes DEK | **No** | **Yes** |
| Changes content ciphertext | Usually no | Yes |
| Needs to read plaintext content | Not necessarily if provider rewraps server-side | Yes within crypto boundary |
| Remediates DEK compromise | **No** | Possibly, if plaintext/backup exposure is addressed |
| Cost | Usually lower | Usually higher |
| Use when | KEK rotation/retirement, DEK remains trusted | DEK rotation/compromise or changing data encryption |

**Rewrapping does not fix a DEK compromise.** **Re-encryption does not recall plaintext already copied by an attacker.**

### 7.4. Atomic Migration and Concurrency

When migrating many records, prevent:

~~~text
Worker A reads record revision 12 under KEK-v1.
Writer B updates record revision 13 under KEK-v2.
Worker A writes back envelope from revision 12.

=> Writer B's update may be lost.
~~~

Use **compare-and-swap (CAS), ETags, or transactions**:

~~~sql
-- Pseudo SQL; actual schema may differ.
UPDATE encrypted_record
SET envelope_blob = :new_envelope,
    revision = revision + 1
WHERE record_id = :record_id
  AND revision = :expected_revision
  AND kek_ref = :expected_old_kek_ref;
~~~

If the update affects zero rows, the record changed; the worker must reload and re-evaluate. Never overwrite with stale envelopes.

### 7.5. Do Not Destroy Before Checking Backups

After the primary DB is rewrapped, old backups may still contain EDKs under `KEK-v1`. Two options exist:

1. **Retain `KEK-v1`** until backups expire retention or are migrated per policy.
2. **Create new backups** under `KEK-v2`, verify restores, and handle old backups per retention/destruction rules.

Only when all retained copies have a valid recovery path under the new hierarchy can `v1` destruction be considered under retirement.

## 8. KMS/HSM Deletion Semantics

### 8.1. A Single Delete API Does Not Describe the Full Destruction Process

Depending on provider, the lifecycle may include:

~~~text
ACTIVE
  -> DISABLED
  -> SCHEDULED_FOR_DELETION / PENDING_DELETION
  -> WAITING PERIOD
  -> FINAL DELETION / DESTROYED
~~~

Some HSMs expose **zeroize** commands for devices/partitions that affect multiple objects; some HSMs support destroying individual key objects. Cloud KMS services may have **pending deletion windows**, **cancellations**, automatic rotation, or provider-managed backup semantics. Never apply a single timeline across all platforms.

### 8.2. Questions to Verify per Provider

| Question | Why it matters |
|---|---|
| Does Delete **disable immediately** or stay usable during waiting period? | Determines when operations stop |
| Until when can **deletion be canceled**? | Recovery window if an error is spotted |
| Does final deletion erase **all material versions**? | Automatic rotation may preserve historical versions |
| Must **replica/multi-region copies** be deleted separately? | Another region may retain crypto capability |
| Does the provider maintain separate **backups/escrow**? | Delete APIs may not describe backup retention |
| Does imported key material have a different lifecycle from provider-generated keys? | May delete only imported material or the key object |
| Can HSM backup blobs restore the object? | Deleting object does not mean deleting backups |
| Are there provider deletion waiting periods or legal holds? | Determines effective deletion time |
| Are audit events emitted for scheduled/final deletion? | Needed for operational evidence |
| Which API/attestation retrieves the final state? | Distinguishes request accepted from deletion complete |

### 8.3. Provider-Managed KMS Keys vs Imported Key Material

**Provider-generated keys:** KMS typically controls material generation and lifecycle. Customers may see only the key resource and API status. Understand what the provider commits regarding backups, replication, deletion, and retention.

**Imported/BYOK material:** Customers may retain original sources or import packages. Deleting a key object from KMS does not necessarily delete source files, offline copies, import wrapping keys, or copies in staging systems. Manage all material sources.

**External key stores:** KMS may only hold a reference to an HSM/external key manager. Deleting the reference in KMS does not necessarily destroy the key in the external store; both control planes must be handled.

### 8.4. HSM Zeroization vs Key Object Destruction

Distinguish:

- **Destroy key object:** destroys one object/material via HSM APIs.
- **Zeroize partition/device:** clears multiple key objects/configs or resets the device to a secret-free state, per product semantics.
- **Destroy backup blob:** handles backup copies via dedicated procedures.
- **Destroy recovery shares:** eliminates shares/activation credentials capable of reconstructing recovery keys.

Zeroizing the wrong HSM partition can lose many out-of-scope keys; destroying one key object while keeping backup blobs can still allow restoring the key. Verify **object ID, partition, domain, backup dependencies, and blast radius** before executing commands.

### 8.5. Deletion Waiting Period

A waiting window helps:

- Catch wrong key IDs, wrong tenants, or wrong environments.
- Give data owners/legal/compliance time to review dependencies.
- Verify migration/backup/restore evidence.
- Cancel requests if systems still need the key.

However, **pending deletion is not destroyed**. If the provider still allows crypto operations during the wait, decide whether to disable immediately or tighten IAM. If the provider disables immediately, services may lose reading capability before final deletion. Understand both timestamps.

### 8.6. Do Not Confuse Deletion Confirmation with System-Wide Proof of Erasure

A provider may confirm **a key resource was deleted** per contract. That alone does not prove:

- All raw exports were deleted.
- All HSM backup blobs were destroyed.
- All replicas/regions lost material.
- All processes dropped plaintext DEKs.
- All ciphertexts were removed from storage.
- Attackers hold no prior copies.

Records must explicitly distinguish **provider deletion evidence** and **system-wide dependency evidence** as two separate layers.

## 9. Destruction Ceremony: Controlled KEK Destruction Workflow

### 9.1. Before Opening the Ceremony

A destroy request must include:

- **Exact KeyRef:** provider, account/project, region, partition, key ID/version, tenant, and purpose.
- **Intent:** retirement after migration or intentional crypto-erasure.
- **Data scope:** records/objects/batches/tenants, backups/archives, and retention classes.
- **Dependency report:** EDKs, child keys, replicas, backups, escrow, caches, imported/exported material.
- **Legal/compliance approval:** confirmation of no conflicting holds/obligations.
- **Migration/restore evidence:** for retirement, proof retained data has a new unwrapping path.
- **Provider deletion plan:** disable, waiting period, cancel window, final deletion, and verification method.
- **Quorum/SoD:** requester, key owner, approvers, operator, and auditor.
- **Rollback/recovery limitation:** explicit point after which recovery is impossible.

### 9.2. Phased Ceremony

~~~mermaid
sequenceDiagram
    participant O as Key Owner
    participant S as Security/Compliance
    participant A as Independent Approvers
    participant OP as KMS/HSM Operator
    participant P as Provider KMS/HSM
    participant AU as Auditor
    O->>S: Submit destroy request + dependency scope
    S->>S: Review crypto-erasure/retirement, retention, risk
    S->>A: Request approval bound to keyRef + action
    A-->>S: M-of-N approvals / dual control
    S->>OP: Authorize exact destroy operation
    OP->>P: Disable / schedule deletion
    P-->>OP: Pending state + effective time
    OP->>AU: Record provider request and audit reference
    Note over O,AU: Wait/review window if provider supports it
    OP->>P: Finalize destruction after approval window
    P-->>OP: Final deletion result
    OP->>AU: Evidence, status, scope, timestamp
    AU->>AU: Independent verification and closeout
~~~

### 9.3. Execution-Time Checklist

1. Two independent people verify **key ID/version and environment** on the provider console/API.
2. Match `keyRef` against the approved request and dependency report.
3. Check **key state, aliases, grants, parent/child relationships, and provider region**.
4. Verify exact intent: **retirement** or **crypto-erasure**.
5. Confirm no legal holds, retention conflicts, or active incident responses require retaining evidence.
6. Achieve quorum/dual control specifically for **action DESTROY**—never reuse approvals for DISABLE or EXPORT.
7. Execute disable/schedule deletion per provider semantics.
8. During the waiting period, monitor alerts, migration states, restore dependencies, and cancellation requests.
9. Finalize destruction on the exact key object and record provider request IDs/results.
10. Verify the key can no longer perform crypto operations per provider contract.
11. Reconcile replicas/backups/imports/exports/recovery shares and temporary grants.
12. Independent auditor verifies evidence and updates the destruction register.

### 9.4. Dual Control for Destroy Operations

Never allow one person to simultaneously:

- Pick the key ID and self-declare scope.
- Self-confirm the dependency inventory.
- Self-approve legal/retention checks.
- Call `DeleteKey` alone.
- Self-confirm deletion succeeded.
- Modify/delete audit logs.

At minimum, separate **requester, approver, and executor** per criticality; for root/production KEKs, add independent witnesses/auditors and quorum per policy.

### 9.5. Destroying the Wrong Key: Why Dry-Runs Matter

A dry-run should display:

- Full key ID/version and provider scope.
- Which key aliases point to at check time.
- EDK/dependency counts across each store.
- Backup/replica/escrow states.
- Child key relationships.
- Legal hold/retention decisions.
- Which data will lose access or be rewrapped.
- Which keys are out of scope and must stay operational.

**Never run wildcard deletion by alias prefix** or select keys by substring. Prior to final execution, re-check the target key on the provider since aliases may have changed.

## 10. Destruction Decision: Policy Gate

### 10.1. General Conditions

A KEK should pass a policy gate only when:

1. Key identity/version is uniquely identified.
2. Key is no longer used for new Wraps.
3. Owners and security approvers confirm intent.
4. Dependency inventory is complete with evidence.
5. Legal holds/retention do not block the action.
6. Recovery/backups/replicas/escrow were handled per intent.
7. Plaintext DEK caches and workloads were evaluated.
8. Quorum/dual control is satisfied.
9. Provider semantics/waiting period are verified.
10. Destruction audits are stored in an independent system.

### 10.2. Specific Gate for Retirement

**RETIRE_AFTER_MIGRATION** requires:

- No retained EDKs/child keys remain wrapped solely by the target KEK.
- All retained EDKs were rewrapped or data re-encrypted.
- Retained backups/archives/replicas have recovery paths under the new hierarchy.
- Restore drill succeeded.
- No active grants/workloads need the target key.
- No cache leases or plaintext DEK dependencies need the target key.

### 10.3. Specific Gate for Crypto-Erasure

**CRYPTO_ERASURE** has a different goal: in-scope EDKs may remain, yet they must **have no valid opening path left** once the target KEK is destroyed. The gate needs:

- Explicitly approved data/EDK scope.
- No alternative KEK/wrapping paths for in-scope DEKs.
- No recovery backups/escrow/replicas capable of reconstructing the target KEK.
- No plaintext DEK caches/copies in managed systems.
- No legal holds or retention obligations.
- Out-of-scope ciphertexts/EDKs remain unaffected.
- Provider deletion completed with evidence.

**Never use a retirement gate for crypto-erasure or vice versa**: retirement keeps data readable; crypto-erasure intentionally renders in-scope data unopenable.

### 10.4. A Gate Can Return Four States

| Decision | Meaning | Action |
|---|---|---|
| **ALLOW_SCHEDULE** | Eligible to start pending deletion | Schedule and monitor waiting period |
| **ALLOW_FINALIZE** | Hold window elapsed, no blockers detected | Finalize per approval |
| **DENY** | Clear blocker exists | Do not destroy; resolve blocker |
| **UNKNOWN / INCOMPLETE** | Missing evidence or undetermined dependencies | Fail closed; complete inventory |

Never interpret **UNKNOWN** as **ALLOW**. An unknown dependency is an unresolved dependency.

## 11. Java 17: Policy Gate Before Destroying a KEK

The example below models **policy decisions** without calling KMS/HSM or containing key material. It distinguishes:

- **RETIRE_AFTER_MIGRATION:** no retained dependencies remain under the old KEK.
- **CRYPTO_ERASURE:** remaining EDKs are acceptable if all lie within the approved crypto-erasure scope and no alternative key paths remain.
- **UNKNOWN/INCOMPLETE:** incomplete inventory, plaintext DEK caches/copies, or unresolved backups/replicas/escrow/child keys.
- **Quorum and dual control:** owner/security approvals, quorum, independent auditor, temporary grants revoked.
- **Pending deletion:** finalize only after hold window elapsed and inventory revalidated.

In this example, provider backup count represents **copies independently restorable and not covered by the provider's final deletion commitment**. If a provider holds internal backups and contracts clarify they are eliminated upon final deletion, document those semantics/evidence in the inventory rather than guessing.

~~~java
import java.util.Objects;

public final class DestroyKekGateDemo {

    enum Intent {
        RETIRE_AFTER_MIGRATION,
        CRYPTO_ERASURE
    }

    enum KeyState {
        ACTIVE,
        DISABLED,
        RETIRED,
        PENDING_DELETION,
        DESTROYED
    }

    enum Phase {
        SCHEDULE,
        FINALIZE
    }

    record KeyRef(
            String provider,
            String account,
            String region,
            String keyId,
            int version,
            String tenant,
            String purpose) {
        KeyRef {
            Objects.requireNonNull(provider);
            Objects.requireNonNull(account);
            Objects.requireNonNull(region);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(purpose);
            if (provider.isBlank() || account.isBlank()
                    || region.isBlank() || keyId.isBlank()
                    || tenant.isBlank() || purpose.isBlank()
                    || version < 1) {
                throw new IllegalArgumentException("Invalid key identity");
            }
        }
    }

    record Inventory(
            boolean complete,
            int edkReferences,
            int edkReferencesOutsideErasureScope,
            int unresolvedChildKeys,
            int providerBackupCopies,
            int replicaCopies,
            int escrowCopies,
            int alternativeWrapPaths,
            int plaintextDekCaches,
            int knownExternalPlaintextCopies,
            boolean noLegalHold,
            boolean retentionSatisfied,
            boolean allEdksInApprovedErasureScope,
            boolean noNewWrapOperations,
            boolean temporaryGrantsRevoked,
            boolean dryRunPassed,
            boolean inventoryRevalidated,
            boolean noNewDependenciesDuringWindow) {

        Inventory {
            if (edkReferences < 0
                    || edkReferencesOutsideErasureScope < 0
                    || unresolvedChildKeys < 0
                    || providerBackupCopies < 0
                    || replicaCopies < 0
                    || escrowCopies < 0
                    || alternativeWrapPaths < 0
                    || plaintextDekCaches < 0
                    || knownExternalPlaintextCopies < 0
                    || edkReferencesOutsideErasureScope > edkReferences) {
                throw new IllegalArgumentException(
                        "Invalid dependency inventory");
            }
        }
    }

    record Approval(
            boolean targetConfirmedAsKek,
            boolean keyOwnerApproved,
            boolean securityApproved,
            boolean quorumReached,
            boolean independentAuditorAssigned,
            boolean scopeApproved,
            boolean providerSemanticsConfirmed) {}

    record Request(
            KeyRef target,
            Intent intent,
            Phase phase,
            KeyState keyState,
            Inventory inventory,
            Approval approval,
            boolean waitingPeriodElapsed) {

        Request {
            Objects.requireNonNull(target);
            Objects.requireNonNull(intent);
            Objects.requireNonNull(phase);
            Objects.requireNonNull(keyState);
            Objects.requireNonNull(inventory);
            Objects.requireNonNull(approval);
        }
    }

    record Decision(boolean allowed, String reason) {}

    private static Decision deny(String reason) {
        return new Decision(false, reason);
    }

    static Decision evaluate(Request request) {
        Inventory i = request.inventory();
        Approval a = request.approval();

        if (!i.complete()) {
            return deny("INVENTORY_INCOMPLETE");
        }
        if (!i.noLegalHold() || !i.retentionSatisfied()) {
            return deny("LEGAL_OR_RETENTION_BLOCKER");
        }
        if (!a.targetConfirmedAsKek()) {
            return deny("TARGET_NOT_CONFIRMED_AS_KEK");
        }
        if (!a.scopeApproved() || !a.keyOwnerApproved()
                || !a.securityApproved() || !a.quorumReached()
                || !a.independentAuditorAssigned()) {
            return deny("APPROVAL_OR_QUORUM_MISSING");
        }
        if (!a.providerSemanticsConfirmed()) {
            return deny("PROVIDER_SEMANTICS_UNKNOWN");
        }
        if (!i.noNewWrapOperations()) {
            return deny("KEY_STILL_USED_FOR_NEW_WRAP");
        }
        if (!i.temporaryGrantsRevoked()) {
            return deny("TEMPORARY_GRANTS_STILL_ACTIVE");
        }
        if (!i.dryRunPassed()) {
            return deny("DRY_RUN_NOT_PASSED");
        }
        if (i.unresolvedChildKeys() != 0) {
            return deny("CHILD_KEY_DEPENDENCY_REMAINS");
        }
        if (i.plaintextDekCaches() != 0
                || i.knownExternalPlaintextCopies() != 0) {
            return deny("PLAINTEXT_DEK_COPY_OR_CACHE_REMAINS");
        }

        if (request.phase() == Phase.SCHEDULE) {
            if (request.keyState() != KeyState.DISABLED
                    && request.keyState() != KeyState.RETIRED) {
                return deny("KEY_MUST_BE_DISABLED_OR_RETIRED");
            }
        } else {
            if (request.keyState() != KeyState.PENDING_DELETION) {
                return deny("KEY_NOT_PENDING_DELETION");
            }
            if (!request.waitingPeriodElapsed()) {
                return deny("WAITING_PERIOD_NOT_ELAPSED");
            }
            if (!i.inventoryRevalidated()
                    || !i.noNewDependenciesDuringWindow()) {
                return deny("FINAL_REVALIDATION_FAILED");
            }
        }

        if (i.providerBackupCopies() != 0
                || i.replicaCopies() != 0
                || i.escrowCopies() != 0
                || i.alternativeWrapPaths() != 0) {
            return deny("RECOVERY_OR_ALTERNATIVE_KEY_PATH_REMAINS");
        }

        if (request.intent() == Intent.RETIRE_AFTER_MIGRATION) {
            if (i.edkReferences() != 0) {
                return deny("EDK_DEPENDENCY_REMAINS_FOR_RETIREMENT");
            }
        } else {
            if (!i.allEdksInApprovedErasureScope()
                    || i.edkReferencesOutsideErasureScope() != 0) {
                return deny("EDK_SCOPE_NOT_EXCLUSIVE");
            }
        }

        return request.phase() == Phase.SCHEDULE
                ? new Decision(true, "ALLOW_SCHEDULE")
                : new Decision(true, "ALLOW_FINALIZE");
    }

    private static Inventory inventory(
            boolean complete,
            int edks,
            int edksOutsideScope,
            int backupCopies,
            int replicas,
            int escrow,
            int alternativePaths,
            int plaintextCaches,
            boolean noLegalHold,
            boolean revalidated) {
        return new Inventory(
                complete,
                edks,
                edksOutsideScope,
                0,          // unresolved child keys
                backupCopies,
                replicas,
                escrow,
                alternativePaths,
                plaintextCaches,
                0,          // known external plaintext copies
                noLegalHold,
                true,       // retention satisfied
                true,       // all EDKs in approved erasure scope
                true,       // no new Wrap operations
                true,       // temporary grants revoked
                true,       // dry run passed
                revalidated,
                revalidated);
    }

    private static Approval approved() {
        return new Approval(
                true, true, true, true, true, true, true);
    }

    private static void show(String label, Request request) {
        Decision d = evaluate(request);
        System.out.println(label + ": "
                + d.allowed() + " / " + d.reason());
    }

    public static void main(String[] args) {
        KeyRef tenantKek = new KeyRef(
                "ExampleKMS",
                "prod-account",
                "region-a",
                "tenant-42-kek",
                4,
                "tenant-42",
                "DATA_KEY_WRAPPING");

        // Retirement: all EDKs rewrapped and inventory has no dependencies left.
        Inventory retiredInventory = inventory(
                true, 0, 0, 0, 0, 0, 0, 0,
                true, false);
        Request retirement = new Request(
                tenantKek,
                Intent.RETIRE_AFTER_MIGRATION,
                Phase.SCHEDULE,
                KeyState.DISABLED,
                retiredInventory,
                approved(),
                false);
        show("Retirement schedule", retirement);

        // Crypto-erasure: EDKs remain, but all fall within scope.
        Inventory erasureInventory = inventory(
                true, 1200, 0, 0, 0, 0, 0, 0,
                true, false);
        Request erasure = new Request(
                tenantKek,
                Intent.CRYPTO_ERASURE,
                Phase.SCHEDULE,
                KeyState.DISABLED,
                erasureInventory,
                approved(),
                false);
        show("Crypto-erasure schedule", erasure);

        // One EDK lies outside scope: cannot destroy shared KEK.
        Inventory mixedScope = inventory(
                true, 1200, 1, 0, 0, 0, 0, 0,
                true, false);
        show("EDK outside scope", new Request(
                tenantKek, Intent.CRYPTO_ERASURE, Phase.SCHEDULE,
                KeyState.DISABLED, mixedScope, approved(), false));

        // Incomplete inventory: UNKNOWN must fail closed.
        Inventory incomplete = inventory(
                false, 0, 0, 0, 0, 0, 0, 0,
                true, false);
        show("Incomplete inventory", new Request(
                tenantKek, Intent.RETIRE_AFTER_MIGRATION,
                Phase.SCHEDULE, KeyState.DISABLED,
                incomplete, approved(), false));

        // Plaintext DEK cache remains: destruction is insufficient for crypto-erasure.
        Inventory cachedDek = inventory(
                true, 1200, 0, 0, 0, 0, 0, 2,
                true, false);
        show("Plaintext DEK cache remains", new Request(
                tenantKek, Intent.CRYPTO_ERASURE, Phase.SCHEDULE,
                KeyState.DISABLED, cachedDek, approved(), false));

        // Finalize only after waiting period and revalidation.
        Inventory finalInventory = inventory(
                true, 1200, 0, 0, 0, 0, 0, 0,
                true, true);
        show("Finalize after waiting period", new Request(
                tenantKek, Intent.CRYPTO_ERASURE, Phase.FINALIZE,
                KeyState.PENDING_DELETION,
                finalInventory, approved(), true));

        show("Finalize before waiting period", new Request(
                tenantKek, Intent.CRYPTO_ERASURE, Phase.FINALIZE,
                KeyState.PENDING_DELETION,
                finalInventory, approved(), false));
    }
}
~~~

Save as **DestroyKekGateDemo.java** and run with JDK 17+:

~~~bash
javac DestroyKekGateDemo.java
java DestroyKekGateDemo
~~~

Expected logical output:

~~~text
Retirement schedule: true / ALLOW_SCHEDULE
Crypto-erasure schedule: true / ALLOW_SCHEDULE
EDK outside scope: false / EDK_SCOPE_NOT_EXCLUSIVE
Incomplete inventory: false / INVENTORY_INCOMPLETE
Plaintext DEK cache remains: false / PLAINTEXT_DEK_COPY_OR_CACHE_REMAINS
Finalize after waiting period: true / ALLOW_FINALIZE
Finalize before waiting period: false / WAITING_PERIOD_NOT_ELAPSED
~~~

### 11.1. Why Do Retirement and Crypto-Erasure Have Different Conditions?

For **retirement**, no retained EDK can remain unwrappable solely by the old KEK. Because the goal is keeping data accessible, EDKs must be rewrapped/re-encrypted or past retention.

For **crypto-erasure**, EDKs can remain in storage because they themselves lie in the scope meant to lose unwrapping capability. Yet you must prove **all those EDKs belong to the scope**, no EDK lies outside scope, and no alternative wrapping/recovery path exists.

### 11.2. What the Code Does Not Do

1. Does not call `DeleteKey`, HSM zeroize, or provider APIs.
2. Does not perform real inventory across databases, backups, replicas, escrow, or process memory.
3. Does not prove a plaintext DEK was erased from every host.
4. Does not enforce legal holds; approval flags are only simulated.
5. Has no signed approvals, IdP/MFA, cryptographic quorum shares, or immutable audits.
6. Does not know deletion/waiting-period semantics of any specific provider.
7. Does not prove attackers hold no raw keys or copied plaintext.
8. Does not replace dependency graphs, dry-runs, and independent reviews.

**A policy gate is a layer preventing mistaken operations**, not proof the key was destroyed. Provider results and system-wide evidence must be collected separately.

## 12. Threat Model: What Can Cause Crypto-Erasure to Fail?

### 12.1. Overlooked Recovery Paths

| Risk | Consequence | Control |
|---|---|---|
| **HSM backup blob persists** | Can restore the KEK | Inventory backups, process blobs/wrapping keys per policy |
| **Recovery shares meet threshold** | Can reconstruct recovery root | Revoke/reshare and retain destruction evidence |
| **Replica in another region** | Key stays active in DR | Reconcile all regions/accounts/partitions |
| **Alternative KEK wrapped same DEK** | EDK still opens via another key | Dependency graph EDK → all wrapping paths |
| **Plaintext DEK cache still alive** | Can decrypt offline after KEK destruction | Drain workloads, expire leases, verify caches |
| **Raw DEK export was created** | Copy sits outside KMS | BYOK/export inventory, secret scanning, and forensics |
| **External partner holds DEK/EDK** | Organization cannot claim deletion across all copies | Data lineage, contracts, and partner confirmation |
| **Memory dump/crash report** | Secret may reside in artifacts | Dump/swap controls, retention cleanup, incident review |
| **Backup key wraps the backup itself** | Backup restores via unaccounted path | Hierarchy inventory and independent recovery review |
| **Provider retention misunderstood** | Delete request does not mean material erased | Verify final state and provider contract |

### 12.2. Process Failures

- **Wrong key ID/version:** destroying an alias repointed to another key, or destroying production instead of test.
- **Stale inventory:** paginated queries missed pages, replicas lagged, archives unregistered.
- **Wrong-scope approval:** Tenant A approved while operator picks a key shared across A/B.
- **Fake quorum:** multiple approvals from one identity or shared failure domain.
- **Missed legal hold:** data owner unaware records are under investigation.
- **Premature finalization:** ending pending deletion before revalidating dependencies.
- **Non-independent audit:** operator can alter/delete evidence.
- **Open recovery path:** another team retains permission to restore the key from backups.

### 12.3. Insider Threats and Separation of Duties

One person could abuse destroy to cause data loss, or delay destroy to keep an off-policy decryption path. For KEKs with large blast radius:

1. Separate **requester, owner, approver, operator, and auditor**.
2. Bind approvals to **`keyRef`/version, tenant, intent, action, and request ID**.
3. Require quorum/dual control per classification.
4. Store audits in a system operators cannot self-delete.
5. Send independent alerts when keys transition to `DISABLED`, `PENDING_DELETION`, or `DESTROYED`.
6. Maintain an approved break-glass workflow with expiry and post-review.

**Never use a generic "approve KEK deletion" approval** across arbitrary keys/versions or action types. Approvals must specify destroy vs disable, and retirement vs crypto-erasure.

### 12.4. Availability and Integrity

Destroying the wrong KEK can cause:

- Inability to read customer data.
- Inability to restore backups.
- Loss of ability to decrypt archives or process queued transactions.
- Inability to recover child KEKs.
- Broken DR and RTO/RPO violations.
- Loss of signing/verifying capabilities if key hierarchies shared purposes improperly.

To prevent this:

- Never select keys via wildcard/prefix.
- Use dry-runs and exact immutable key identities.
- Revalidate dependency inventory right before final deletion.
- Check parent/child relationships and tenant scope.
- Test recovery with the new key before destroying the old key in retirement.

## 13. KEK Destruction Runbook

### 13.1. Before Submitting Request

1. **Determine intent:** retirement after migration or crypto-erasure.
2. **Identify exact key:** provider/account/region/partition/key ID/version/tenant/purpose.
3. **Define scope:** data, EDKs, child keys, backups, replicas, archives, external copies.
4. **Build dependency graph:** list all opening paths, backups, and recovery paths.
5. **Cross-check retention/legal holds:** obtain approval from the right owner/legal/compliance.
6. **Check plaintext DEK exposure:** caches, JVM, workers, swap, dumps, exports, and downstream.
7. **Choose migration:** rewrap if keeping DEKs; re-encrypt if changing DEKs.
8. **Verify backup/DR:** test restores under the new hierarchy if retiring.
9. **Select quorum/dual control:** approvers independent from requester/operator.
10. **Read provider deletion semantics:** disable, pending window, cancellation, final deletion, and backup retention.

### 13.2. During Destruction

~~~text
T0: Freeze new Wrap operations on target KEK.
T1: Revalidate keyRef/version and dependency inventory.
T2: Verify no legal hold / retention conflict.
T3: Verify no plaintext DEK cache or active workload dependency.
T4: Obtain owner + security + quorum approvals.
T5: Run exact-key dry-run and independent review.
T6: Disable or schedule deletion under provider semantics.
T7: Monitor waiting/cancellation window.
T8: Revalidate inventory and approvals.
T9: Finalize deletion with exact key identity.
T10: Verify provider final state and system dependencies.
T11: Close grants, sessions, shares, and ceremony.
~~~

### 13.3. After Destruction

- Verify the provider reports **final deletion/destroyed** per contract.
- Verify the key can no longer perform crypto operations within provider scope.
- Reconcile replicas, backups, escrow, recovery shares, and imported material.
- Verify workloads hold no known caches/plaintext DEKs.
- Check EDKs in crypto-erasure scope have no remaining alternative wrapping path.
- If retiring, restore retained data using the new KEK hierarchy.
- Update the key registry/destruction register and remove aliases/grants per policy.
- Retain audit evidence, approvals, timestamps, provider request IDs, and scope.
- Notify affected owners/consumers per internal workflow.

### 13.4. If Dependencies Are Found After Scheduling

If still within the cancellation window:

1. Halt finalization.
2. Cancel deletion if supported by provider and permitted by policy.
3. Verify whether the key re-enabled or only canceled the schedule; never assume automatic re-enable.
4. Assess which data/backups were impacted during the disabled period.
5. Reconcile key state and IAM grants.
6. Reopen the dependency inventory, revise the plan, and re-obtain approvals.

If already finalized:

- Do not assume the provider can recover material.
- Check whether authorized backup/recovery paths remain intact.
- Assess data loss/retention impact; notify incident commander and data owner.
- Do not attempt to extract keys from memory dumps or artifacts outside approved forensic procedures.
- Explicitly document practical recoverability and limits.

### 13.5. If KEK Compromise Is Suspected

**Destroying a KEK** can be part of containment, yet does not replace:

- Disabling/revoking exposed IAM grants and credentials.
- Investigating KMS/HSM Unwrap operations and raw DEK exposure.
- Identifying ciphertexts/EDKs/backups copied by attackers.
- Rotating/re-encrypting DEKs if material may have leaked.
- Checking child keys and KEKs wrapped by the compromised key.
- Revoking recovery shares/backup wrapping keys if the same scope was affected.

**If an attacker already holds plaintext DEKs, destroying the KEK does not revoke the attacker's decryption capability.**

## 14. Case Study: Destroying a Tenant KEK After Customer Offboarding

### 14.1. Context

A SaaS platform stores:

~~~text
Tenant: tenant-42
Key: tenant-42-kek-v4
Purpose: DATA_KEY_WRAPPING
Provider: KMS region-a

Data:
  2.4 million EDKs in primary database
  3 database backups still within retention
  1 archive object store
  1 DR replica

Workloads:
  Customer Reader
  Billing Archive Reader
  Background migration worker
~~~

The customer requests personal data deletion and service termination. However, some invoices must be retained under archival requirements and one group of records is under legal hold. `KEK-v4` still wraps EDKs for both of those data groups.

### 14.2. Scope Classification

| Data class | Requirement | Decision |
|---|---|---|
| **Temporary customer profile** | Eligible for deletion per retention | Can be crypto-erased after complete inventory |
| **Invoices under retention** | Must retain accessibility | Rewrap EDKs to a new archive KEK |
| **Legal-hold records** | Must not lose readability | Retain valid key path per legal approval |
| **Operational logs** | Separate retention; may hold metadata | Review and handle per log policy |

`KEK-v4` cannot be destroyed immediately because it protects EDKs for out-of-scope invoices and legal-hold records. The team must **decouple dependencies** first.

### 14.3. Plan

**Step 1 — Freeze:** Stop new Wraps under `KEK-v4` and switch active writes to `KEK-v5`.

**Step 2 — Preserve:** Rewrap EDKs for invoices/legal-hold records to an approved archive KEK; verify backups and restores.

**Step 3 — Erasure scope:** Identify all EDKs of temporary profiles; verify no alternative wrapping paths or external plaintext DEK copies exist.

**Step 4 — Stop consumers:** Drain reader/migration workloads, revoke grants, and confirm cache leases expire.

**Step 5 — Review:** Data owner, legal/compliance, and security approve crypto-erasure scope. Auditor verifies inventory.

**Step 6 — Destroy:** Schedule deletion per provider semantics, wait out window and revalidate dependencies; finalize destruction per quorum.

**Step 7 — Verify:** Check `KEK-v4` is unusable, in-scope EDKs cannot unwrap through managed key hierarchies, and invoices/legal-hold records remain readable with the archive KEK.

### 14.4. What Would Be Wrong Outcomes?

- Destroying `KEK-v4` causes invoices to become unreadable.
- Temporary profile EDKs were rewrapped to `KEK-v5` while still claiming crypto-erasure succeeded.
- An old backup containing `KEK-v4` or an HSM backup blob can restore the material.
- Readers still cache plaintext DEKs and keep decrypting after KMS key destruction.
- Legal holds are skipped because the data owner approved only the deletion request.

### 14.5. Evidence to Close the Request

- `KeyRef`/version and provider final deletion status.
- Timestamped dependency report with coverage.
- EDK scope counts and mapping to data classes.
- Rewrap/restore tests for invoices/legal-hold records.
- Workload drain/cache/temporary-grant evidence.
- Backup/replica/escrow/recovery path reviews.
- Legal/compliance approvals and quorum ceremony records.
- Post-destruction cryptographic operation test results.

**Never claim all external copies outside the organization were deleted** unless contracts/partner confirmations or technical evidence support that conclusion.

## 15. Auditing, Monitoring, and Destruction Evidence

### 15.1. Destruction Register

Each KEK destruction request should maintain a dedicated tracking record:

| Field | Content |
|---|---|
| **Request/incident ID** | Unique ID for the destruction ceremony |
| **Target keyRef/version** | Provider, account, region, partition, immutable key ID/version |
| **Tenant/purpose/owner** | Business scope and accountable party |
| **Intent** | `RETIRE_AFTER_MIGRATION` or `CRYPTO_ERASURE` |
| **Data scope** | Data classes, tenant, record/object range, retention |
| **Dependency snapshot** | EDKs, child keys, backups, replicas, escrow, caches, and alternative paths |
| **Inventory source/time** | Data sources, snapshot time, coverage, and pagination |
| **Approvals/quorum** | Actor IDs, roles, MFA results, policy revision, expiry |
| **Dry-run result** | Target identity, dependency checks, blockers |
| **Provider lifecycle** | Disable/schedule/finalize request IDs and timestamps |
| **Waiting period** | Start/end, cancellation decision, and revalidation |
| **Final state** | Provider final status and evidence reference |
| **Independent verification** | Auditor, checks, result, and timestamp |
| **Exceptions/limitations** | Unobservable external copies, provider-managed retention |

### 15.2. Never Record Secrets in Audits

Record:

- Key ID/version, provider, tenant reference, action, and result.
- Actor/approver/operator IDs, roles, request ID, and policy revision.
- Dependency counts, inventory source, dry-run result.
- Provider API request IDs, lifecycle state, effective time.
- HSM device/partition identifier and ceremony outcome.
- Backup/replica/escrow disposition reference.

Never record:

- Raw KEK/DEK, plaintext recovery roots, or share bytes.
- PINs, activation secrets, OTPs, recovery passwords.
- Plaintext customer data or full EDKs unnecessarily.
- KMS response bodies containing material/secrets.
- Private keys, HSM security officer credentials, or admin tokens.

**Audit logs are also assets needing protection.** Those executing destruction should not hold permission to delete evidence; use tamper-evident storage, retention, and independent access reviews.

### 15.3. Metrics to Track

- **KEKs lacking owner/purpose/retention classification.**
- **Unknown key dependencies** or incomplete inventories.
- **Remaining EDK references** by KEK version and data class.
- **Old KEKs still performing new Wraps** after retirement started.
- **Unprocessed backup/replica/escrow copies.**
- **Plaintext DEK cache leases** still alive post-disable.
- **Pending deletions** nearing finalization without revalidation.
- **Canceled destroy requests** caused by discovered dependencies.
- **Temporary grants** not revoked post-ceremony.
- **Failed recovery/restore tests** under the new key hierarchy.
- **Destroyed keys with ownerless external dependencies.**

A zero metric is meaningful only when **measurement sources are complete and accurately scoped**. If inventory cannot observe an external archive, never display dependency count = 0 as absolute proof.

### 15.4. Destruction Evidence Requires Multiple Layers

| Evidence layer | What it proves |
|---|---|
| **Approval evidence** | Action and scope were approved |
| **Inventory evidence** | Dependencies were identified and handled |
| **Provider evidence** | Key object/material reached final deletion state per provider |
| **Operational evidence** | Workloads, grants, caches, replicas, and recovery paths were handled |
| **Data evidence** | In-scope ciphertexts/EDKs were handled per intent |
| **Independent review** | An independent person/team reconciled results |

No single log type proves all layers. **Provider `DeleteKey` success** is vital evidence, yet does not replace inventory, data lineage, and cache reviews.

### 15.5. Accurate Result Statements

Example of an appropriate statement:

> Tenant-42 KEK version 4 reached final deletion status per the provider at the recorded timestamp. Inventory of managed systems indicates no remaining backups/replicas/escrow or alternative wrapping paths within the inspected scope. Plaintext DEK caches were drained per procedure. EDKs within the crypto-erasure scope no longer have a valid unwrap path through the managed key hierarchy. Copies outside observability scope are documented separately in the record.

Avoid statements exceeding evidence such as **"every byte of data worldwide was permanently erased."**

## 16. Checklist Before Destroying a KEK

1. **Intent:** Explicitly confirmed retirement after migration or intentional crypto-erasure?
2. **Identity:** Provider/account/region/partition/key ID/version immutably identified?
3. **Purpose:** Right KEK, right tenant/environment, not mistaking aliases or shared keys?
4. **Owner:** Confirmed by key owner and service/data owners?
5. **Scope:** Identified which data must be retained vs which data is permitted for crypto-erasure?
6. **Retention:** Checked legal holds, investigations, contracts, and retention obligations?
7. **Hierarchy:** Built parent/child key graph and determined blast radius?
8. **EDK inventory:** Located EDKs in primary DBs, archives, queues, object stores, and backups?
9. **DEK inventory:** Identified DEKs/child KEKs protected by the target KEK?
10. **Alternative wraps:** Are any EDKs additionally wrapped by another KEK or recovery key?
11. **Backups:** Reviewed HSM backup blobs, database snapshots, tapes, and offline media?
12. **Replicas:** Reconciled all regions/accounts/partitions/DR clusters?
13. **Escrow/quorum:** Handled recovery shares, split knowledge, escrow, and break-glass packages?
14. **Imported material:** Inventoried BYOK source files, import packages, and staging copies?
15. **Exported material:** Could raw key exports or secret copies still exist?
16. **Plaintext caches:** Drained workloads that unwrapped DEKs, expired cache leases, and reviewed dumps/swap?
17. **External copies:** Obtained owners/confirmations for partners, downstream systems, and data exports?
18. **Migration:** If retiring, rewrapped EDKs or re-encrypted data as intended?
19. **Restore:** Restored new backups end-to-end using the new hierarchy?
20. **Crypto-erasure scope:** If crypto-erasing, do all remaining EDKs belong to the approved scope with none out of scope?
21. **No-new-use:** Stopped new Wraps on KEK with no grants/workloads remaining?
22. **Provider semantics:** Verified disable, pending deletion, cancel window, final deletion, and backup retention?
23. **Dry-run:** Reviewed exact target, dependencies, affected tenants, and expected impact?
24. **Approvals:** Owner, security, legal/compliance, and quorum/dual control approved the exact action?
25. **Separation of duties:** Requester, approver, executor, and auditor separated per policy?
26. **Waiting period:** Accounted for hold window and established cancellation procedure?
27. **Revalidation:** Re-checked inventory right before finalization with no new dependencies?
28. **Provider execution:** Recorded request ID, final status, and timestamp?
29. **Operational cleanup:** Handled temporary grants, sessions, shares, aliases, and credentials?
30. **Independent verification:** Auditor verified provider state and dependency evidence?
31. **Data verification:** Out-of-scope ciphertexts/EDKs remain accessible; in-scope crypto-erasure data has no managed opening path?
32. **Audit hygiene:** No raw keys, plaintext DEKs, shares, PINs, or tokens written into logs/tickets?
33. **Incident check:** If key compromised, separately handled attacker copies, credentials, and DEK exposure?
34. **Evidence scope:** Record states inventory sources, timestamps, coverage, and observability limits?
35. **Final acceptance:** Can prove the right key was destroyed, within right scope, without losing retained data?

## 17. Self-Check Questions

**Q1.** What is a KEK used for in envelope encryption?

**Answer:** A KEK protects DEKs via Wrap/Unwrap or equivalent mechanisms. The DEK directly encrypts data; the EDK is the wrapped DEK usually stored with ciphertext.

**Q2.** Does destroying a KEK automatically delete ciphertext?

**Answer:** **No.** Ciphertext may still sit in databases/backups; destroying the KEK only eliminates a decryption path if no material/copy/alternative path remains.

**Q3.** Is disabling a KEK equivalent to destroying it?

**Answer:** **No.** Disabling usually blocks operations, yet material or backups may remain and can be re-enabled/restored.

**Q4.** How does retiring a KEK differ from crypto-erasure?

**Answer:** Retirement aims to stop using an old KEK while keeping data readable via rewrap/migration. Crypto-erasure intentionally renders in-scope data unopenable via managed key paths.

**Q5.** When rotating a KEK while keeping data, what should be done with EDKs?

**Answer:** Rewrap EDKs under the new KEK or use equivalent migration mechanisms, and verify restores and backups before destroying the old KEK.

**Q6.** Does rewrapping EDKs change the DEK?

**Answer:** **No.** Rewrapping swaps the protection layer around the same DEK. Changing the DEK requires re-encrypting content or corresponding key-replacement workflows.

**Q7.** If a plaintext DEK remains in a JVM cache, is destroying the KEK sufficient for crypto-erasure?

**Answer:** **No.** Processes can continue using the DEK offline. Drain workloads, expire leases, and eliminate all plaintext copies.

**Q8.** If an HSM backup blob can still restore the KEK, can the KEK be declared crypto-erased?

**Answer:** **No.** Existing backup/recovery paths can reconstruct the key. Handle per provider semantics and inventory.

**Q9.** Why must child KEKs be inventoried before destroying a parent KEK?

**Answer:** A parent KEK may wrap child KEKs. Destroying the parent can lose recovery paths for the entire hierarchy branch, exceeding intended data scope.

**Q10.** Does an EDK count of zero prove no decryption paths remain?

**Answer:** **No.** Plaintext DEKs, alternative wrappers, exports, backups, replicas, or external copies may remain.

**Q11.** Can crypto-erasure be applied when a legal hold exists?

**Answer:** Not if doing so violates hold/retention requirements. Legal/compliance review is required first.

**Q12.** Does provider `DeleteKey` returning success prove all backups and external copies were erased?

**Answer:** **No.** It proves outcomes per the API/provider contract. Backups, replicas, imported material, caches, and external copies require separate evidence.

**Q13.** Why must pending deletion be distinguished from destroyed?

**Answer:** Pending deletion may still have waiting periods/cancel windows and provider-specific semantics. Only the final deletion state indicates the provider finished the destruction step per contract.

**Q14.** Should the `current` alias be used to identify the KEK to destroy?

**Answer:** **No.** Aliases can shift targets. Use immutable key IDs/versions and verify provider/account/region/partition.

**Q15.** If a KEK has an alternative wrapping path via `KEK-v2`, can crypto-erasure be achieved by destroying `KEK-v1`?

**Answer:** **No.** DEKs can still open via `KEK-v2`. Handle alternative paths in scope or refrain from claiming crypto-erasure.

**Q16.** If an attacker copied a plaintext DEK before KEK destruction, can they still decrypt copied ciphertext?

**Answer:** **Possibly yes.** Destroying the KEK does not recall plaintext DEKs and ciphertexts the attacker already took.

**Q17.** Why revalidate dependency inventory during the waiting period?

**Answer:** Because new dependencies, incomplete migrations, or overlooked backups/replicas may surface. Pre-schedule state does not guarantee validity at finalization.

**Q18.** Should an operator be allowed to self-request, approve, execute, and audit destruction?

**Answer:** **No.** Separation of duties, quorum/dual control, and independent auditing are required.

**Q19.** Does destroying a KEK require checking imported/BYOK source files?

**Answer:** **Yes.** Deleting the key object in KMS does not necessarily delete source files, import packages, or external copies.

**Q20.** If the target KEK wraps EDKs for both Tenant A and B, can it be destroyed to crypto-erase Tenant A alone?

**Answer:** **Unsafe** without decoupling dependencies first. Dedicated KEKs or rewrapping Tenant B's data to another key is needed before destroying the shared KEK.

**Q21.** When can a KEK be destroyed after retirement?

**Answer:** When all retained data/backups have a new recovery path, no valid dependencies remain, restore drills succeed, grants/caches/recovery copies are handled, and approvals are complete.

**Q22.** Is HSM zeroize the same as destroying a key object?

**Answer:** **Not necessarily.** Zeroize can affect an entire partition/device; object destroy may delete a single key. Verify semantics and blast radius.

**Q23.** Does crypto-erasure replace storage deletion?

**Answer:** **Not completely.** Ciphertext may remain; if requirements demand removing bytes from storage, run separate lifecycle deletion across primary, backups, archives, and replicas.

**Q24.** Why must recovery shares be reviewed when destroying a KEK?

**Answer:** Shares can reconstruct the recovery root or key backups. If threshold shares persist, material can be recovered after key object deletion.

**Q25.** If the inventory is incomplete yet all current counts are zero, can finalization proceed?

**Answer:** **No.** UNKNOWN is not zero; missing evidence must fail closed.

**Q26.** Should audit records be retained after destroying a KEK?

**Answer:** **Yes.** Retain metadata, approvals, provider request IDs, timestamps, and verification evidence per retention; never retain raw keys/shares.

**Q27.** Why test backup restores under the new hierarchy before destroying the old KEK?

**Answer:** To prove retained data opens with the new key and backups no longer depend on the old KEK.

**Q28.** Can crypto-erasure prove attackers hold no previously taken copies?

**Answer:** **No.** It can only prove managed key paths were eliminated within evidence scope; attacker-held copies cannot be recalled.

**Q29.** Should a compromised KEK be restored from backup and kept in service?

**Answer:** **Not by default.** Restoring the same material does not eliminate compromise. Rotate keys, assess DEK exposure, rewrap/re-encrypt, and handle backup/recovery paths.

**Q30.** What evidence is needed to close a destruction request?

**Answer:** Exact key identity, approved intent/scope, dependency inventory, legal/retention review, provider final deletion evidence, backup/replica/cache handling, and independent verification.

## 18. Summary

**Destroying a KEK** is a vital step in the key lifecycle, yet can also cause irreversible data loss. Before destroying, know **which DEKs, EDKs, child keys, backups, and recovery paths** the KEK protects, as well as whether the intent is **retirement after migration** or **intentional crypto-erasure**.

Principles to uphold:

- **Never confuse states:** disable/retire/revoke/pending deletion do not mean destroyed.
- **Inventory before destruction:** dependency graphs must cover EDKs, child keys, backups, replicas, escrow, imported/exported material, and plaintext DEK caches.
- **Distinguish the two intents:** retirement must keep data accessible; crypto-erasure intentionally eliminates opening paths for exact scope.
- **Rewrap differs from re-encrypt:** rewrap changes KEK while keeping DEK; re-encrypt replaces DEK and content ciphertext.
- **Understand provider semantics:** KMS deletion windows, HSM object destruction, zeroization, backup retention, and external key stores behave differently.
- **Execute under control:** dry-runs, exact key identities, legal reviews, quorum, dual control, waiting periods, and independent audits.
- **Never claim beyond evidence:** destroying a KEK does not delete ciphertexts, recall attacker-copied DEKs, or automatically handle external backups.
- **Verify post-destruction:** provider final state, replicas, recovery shares, caches, IAM, and data scope must be reconciled.

**Core takeaway:** Safe KEK destruction is not invoking a `DeleteKey` API. It is a scoped, evidence-backed, controlled decision: **right key, right data, right intent, right approvals, right provider semantics, and no unintended recovery paths remaining**.
