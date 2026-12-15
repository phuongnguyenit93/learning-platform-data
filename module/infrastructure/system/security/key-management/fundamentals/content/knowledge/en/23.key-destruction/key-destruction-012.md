# Do Not Destroy Keys Still Needed for Decryption — Controlling Dependencies Before Key Destruction

> **Chapter:** Key destruction  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction, along with the risks of mismanaging keys. Content connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **you must never destroy a key that remains a dependency to decrypt, verify, unwrap, or recover data**.
2. Distinguish **stopping new encryption, decrypt-only, disable, schedule deletion, destroy key material, and cryptographic erasure**.
3. Identify all dependencies of a key: **active ciphertexts, object versions, wrapped DEKs, backups, archives, replicas, WAL/CDC, legal holds, DR, and recipients**.
4. Design a **key-to-data dependency graph** and inventory capable of proving scope prior to destruction.
5. Calculate destruction timing based on **data retention, backup retention, legal holds, recovery objectives, cryptoperiods, and business owner approvals**.
6. Distinguish **KEK/DEK dependencies**, including multiple wrappers, shared DEKs, key material versions, and provider aliases.
7. Select the right option: keep historical decrypt-only, rewrap DEKs, re-encrypt data, migrate backups, or wait for retention expiry.
8. Evaluate **KMS/HSM deletion semantics**, pending deletion, cancellation windows, provider-managed recovery, and irreversibility.
9. Build **destruction gates**, dual control, separation of duties, approval evidence, and audit trails.
10. Write SQL inventory/queries and Java policy abstractions to block destruction when dependencies remain.
11. Design DR drills, negative tests, and case studies proving safe key retirement.
12. Accurately state limitations: **destroying a key does not delete ciphertexts, plaintext exports, or key copies that already left the trust boundary**.

## 2. Core Principle

A key may be destroyed only when the organization has proven that **no data, copies, workflows, or obligations still require that key to perform legitimate cryptographic operations**, and destruction has been approved by authorized owners/custodians.

A key may have stopped creating new ciphertexts while still being needed to open old data. For example, `KEK-v1` is no longer used to wrap new DEKs, yet last quarter's backups still contain `EDK-v1` wrapped under `KEK-v1`. Destroying `KEK-v1` before handling backups can make data unrecoverable.

```mermaid
flowchart TD
    A["Key no longer used for new encryption"] --> B["Inventory every historical dependency"]
    B --> C{"Any ciphertext / EDK / backup / legal hold / DR dependency?"}
    C -->|"Yes"| D["Keep approved historical decrypt path or migrate dependency"]
    D --> B
    C -->|"No known dependencies"| E["Independent reconciliation + owner approvals"]
    E --> F{"Recovery and retention gates passed?"}
    F -->|"No"| D
    F -->|"Yes"| G["Schedule deletion / destruction ceremony"]
    G --> H["Verify provider state and audit evidence"]
```

**Do not destroy keys still needed for decryption.** This is a rule about dependencies, retention, and availability—not simply "delete the key once its cryptoperiod ends."

### 2.1. Simple Example

```text
Invoice ciphertext v1
  -> encrypted with DEK-17
      -> wrapped under KEK-2024

Production new writes now use:
  DEK-22 -> wrapped under KEK-2026

If the 2025 backup still contains DEK-17's EDK:
  KEK-2024 remains a dependency to restore that backup.
```

Pointing an alias to `KEK-2026` does not automatically rewrap old EDKs. Having the active database switched to the new key also does not prove archives and backups have migrated.

### 2.2. Destroy Has Consequences Distinct from Disable

- **Disable:** blocks certain operations via resource/provider per specific semantics; key material may persist.
- **Retire:** removes key from new-usage flows per policy.
- **Decrypt-only:** preserves ability to read historical data within permitted scope.
- **Schedule deletion:** asks provider to delete after a waiting/cancel window if applicable.
- **Destroy:** erases key material per provider or design semantics.
- **Cryptographic erasure:** renders data undecryptable by eliminating all key/recovery paths within the threat model.

Never assume these states are equivalent. Providers may use different state names and have their own rules.

## 3. Why Are Old Keys Still Needed for Decryption?

### 3.1. Encrypted Data Outlives New Write Flows

An application might write exclusively with `DEK-v5` starting today, yet still need to read:

- Invoices issued years ago.
- Files archived under retention.
- Backups taken prior to rotations.
- Object copies with old version IDs.
- CDC records or transaction logs kept for recovery.
- Data under legal hold.
- Exports retained by partners under contract.
- Records needed for investigation/audits or signature verification.

If such data depends on `key-v1`, stopping new encryption does not remove the dependency.

### 3.2. Decryption Capability Is a Requirement of Data, Not of Aliases

Readers must use the exact key material/version, nonce, AAD, algorithm, and envelope metadata of the object. A `current` alias is just a mutable pointer; it does not replace canonical historical key references.

### 3.3. Not Every Old Key Must Be Kept

A key with zero remaining dependencies can be eligible for destruction after inventory, reconciliation, and approval. The goal is not keeping every key forever; the goal is **never destroying keys still needed too early** while not keeping keys longer than policy allows.

## 4. Distinguishing Key Lifecycle and Operations

| State/operation | New encrypt/wrap | Historical decrypt/unwrap | Key material | Destroyed? |
| --- | --- | --- | --- | --- |
| **ACTIVE** | Permitted per policy | Permitted | Present | No |
| **RETIRED / no new use** | Blocked | May remain | Present | Not by default |
| **DECRYPT_ONLY** | Blocked | Permitted within scope | Present | Not yet |
| **DISABLED** | Provider/policy denies | Often also blocked, depending on semantics | May persist | Uncertain |
| **PENDING_DELETION** | Per provider state | May be blocked or usable during grace period | Not yet guaranteed erased | Not yet |
| **DESTROYED** | No | Cannot use destroyed key material | Erased per assurance | Yes |
| **COMPROMISED** | Must not continue new use | May be forbidden or kept recovery-only per incident policy | May persist | Separate decision |
| **LOST** | No | Unusable without recovery path | Inaccessible | Not necessarily destroyed |

### 4.1. Expiring Cryptoperiod Does Not Automatically Mean Destroy

A cryptoperiod may limit how long a key is used to **create new ciphertexts**. The time a key must be kept for historical decryption can be longer, driven by data retention and recovery requirements.

### 4.2. Compromised Keys Are a Different Case

If a key is compromised, keeping it decrypt-only may maintain an attack vector. Incident response may require immediate disabling and accepting temporary historical data unavailability, or using an approved isolated recovery path. Never apply a dependency gate as an excuse to automatically keep a compromised key active in production.

### 4.3. Destruction Does Not Automatically Revoke Keys Outside Control Boundaries

If raw DEKs/KEKs were exported, copied into logs, caches, memory dumps, or sent to recipients, destroying the managed copy in KMS does not delete those copies. Destruction reports must describe **scope of control and assurance**, never claiming every copy worldwide was erased.

## 5. Key Hierarchy and Dependency Graph

### 5.1. One Key Can Have Dependencies Across Multiple Data Layers

In envelope encryption:

```mermaid
flowchart TD
    K["KEK-v1"] --> E1["Wrapped DEK A"]
    K --> E2["Wrapped DEK B"]
    E1 --> D1["DEK A"]
    E2 --> D2["DEK B"]
    D1 --> C1["Invoice ciphertext versions"]
    D1 --> B1["Invoice backups / archives"]
    D2 --> C2["Customer document ciphertext"]
    D2 --> B2["DR snapshots"]
    K --> R["Recovery / replica wrappers"]
```

Destroying `KEK-v1` can lose the ability to unwrap many DEKs, taking down many ciphertexts and backups. Scope must be calculated from the **actual key hierarchy**, not just active rows.

### 5.2. DEK Dependencies vs KEK Dependencies

- **DEK:** directly encrypts data; every ciphertext using that DEK depends on it.
- **KEK:** protects DEKs; EDKs wrapped under the KEK depend on KEK usability or a valid rewrap path.
- **Recovery key:** can open backup blobs/KEKs and thus sits higher in the hierarchy.
- **Recipient private key:** can open EDKs encrypted for that recipient.
- **KDF master secret:** can derive many child keys, creating indirect dependencies.
- **Signing key:** historical verification usually needs public keys/evidence rather than the private key; yet signing private keys may still be needed for new signing if identity continuity persists.

### 5.3. Multiple Wrappers Do Not Mean Dependencies Are Gone

A DEK may have an EDK under `KEK-v1` and another EDK under `KEK-v2`. If applications/backups/partners still use wrapper `v1`, `KEK-v1` remains a dependency. Having wrapper `v2` only provides an alternative recovery path if verified with full coverage.

### 5.4. Aliases Are Not Key Identities

Inventories must distinguish:

- Logical key family.
- Canonical provider resource ID/account/region.
- Actual key material version.
- Aliases and alias target history.
- Key usage/purpose.
- Wrapped DEK references.
- Data object versions.
- Backup/recovery domains.

Pointing alias `billing-current` to a new key does not prove the old key has no remaining dependencies.

## 6. Frequently Overlooked Dependencies

| Data source/dependency | Why the key is still needed? | How to verify |
| --- | --- | --- |
| **Active database rows** | Readers still decrypt active data | Scan all partitions/tenants |
| **Historical object versions** | Old versions still carry old ciphertexts/EDKs | Object version inventory |
| **Database snapshots** | Restore points hold old EDKs/ciphertexts | Backup catalog + restore tests |
| **WAL/redo/transaction logs** | Point-in-time recovery needs replay/reading records | DB retention/CDC policies |
| **CDC streams/event archives** | Downstream consumers may retain encrypted payloads | Topic/consumer inventory |
| **Object archives/cold storage** | Multi-year retention | Storage lifecycle inventory |
| **Read replicas/DR regions** | Other regions hold old key references | Multi-region reconciliation |
| **Search/analytics exports** | Data pipelines may keep encrypted fields | Data catalog/lineage |
| **Partner/recipient copies** | Recipients may hold EDKs or unwrapped keys | Contract/distribution registers |
| **Legal holds** | Must preserve data/evidence | Legal owner confirmation |
| **Forensic/eDiscovery copies** | Investigations need to open artifacts | Case owner sign-off |
| **Offline media** | Tapes/USBs/backup appliances store ciphertexts | Physical media inventory |
| **Client/offline downloads** | Users/devices hold copies | Client/contract policies |
| **KMS/HSM recovery blobs** | Backup keys needed to open backup artifacts | Recovery domain inventory |
| **Application caches/dumps** | May hold plaintext DEKs | Runtime/observability review |
| **Test/staging datasets** | May contain production ciphertexts | Environment/data classification scans |

### 6.1. Active DB Is Not All Data

A query returning 0 rows in the primary table proves only that **that table** has no references per the query. It does not prove no backups, old object versions, partner copies, or uninventoried data remain.

### 6.2. Backup Retention and Key Retention Must Align

If backups are kept 7 years while the KEK is destroyed after 1 year, the organization may be unable to restore backups for the remaining 6 years. If keeping the KEK 7 years, restrict historical decryption and manage exposure across that entire timeframe.

### 6.3. Legal Holds Override Routine Deletion Schedules

A legal hold/eDiscovery request may require preserving ciphertext and data retrieval capability. Key owners cannot unilaterally conclude a key expired and destroy it. Confirmation from legal/data owners per organizational workflow is mandatory.

## 7. Inventory: Source of Truth for Destruction Decisions

### 7.1. Inventory Must Connect Keys to Data

A key inventory record should contain:

- Canonical key reference and material version.
- Key kind: KEK, DEK reference, private/signing/HMAC/recovery key.
- Algorithm, key size, usage/purpose, and extractability.
- Owner, custodian, environment, account, and region.
- Lifecycle state, cryptoperiod, and last new-use time.
- Dependent data assets and tenant scopes.
- EDK/wrapper versions.
- Backup/archive/replica references.
- Retention expiry and legal holds.
- Recovery method, test date, and outcome.
- Destruction eligibility, approvals, and evidence.

### 7.2. Directed Dependency Graph

```text
KEK-v1
  -> EDK-101 -> DEK-101
       -> invoice-1/current
       -> invoice-1/archive-v3
       -> backup-2025-10
  -> EDK-102 -> DEK-102
       -> invoice-2/current
       -> DR-snapshot-region-b
  -> HSM-backup-blob-v1
       -> recovery-domain-key-r
```

A key is eligible only when **every required dependent path** has been migrated, expired retention, or has an alternative recovery path verified and approved by owners.

### 7.3. Inventory Must Include Coverage and Unknowns

Reports should not record counts alone. Record:

- Scanned data stores.
- Covered partitions, regions, tenants, and accounts.
- Inventoried backup generations and object versions.
- Verified partner/recipient copies.
- Confirmed legal holds.
- Unknown/legacy assets.
- Query/scan timestamp and inventory version.
- Exceptions and accountable owners.

Never use a `no_dependencies=true` flag without proving coverage.

### 7.4. Multiple Inventory Sources Require Reconciliation

Combine data catalogs, DB/object metadata, KMS audits, backup catalogs, DR inventories, key registries, legal hold registers, and partner agreements. If sources conflict, **do not destroy** until root causes are determined or an approved risk exception exists.

## 8. Retention, Backups, and Eligibility Timing

### 8.1. Retention Clocks

| Clock | Description | Impact on key destruction |
| --- | --- | --- |
| **Data retention** | How long data must be kept | May require historical decryption |
| **Backup retention** | How long snapshots/archives are kept | May need old key for restore |
| **Legal hold** | Obligation to preserve data/evidence | Can block destruction |
| **Contract retention** | Obligations to customers/partners | May require access/recovery |
| **Audit/evidence retention** | Retention of audit records | May need verify/decrypt |
| **Key cryptoperiod** | Duration key may be used for purpose | Stops new use; does not remove dependencies |
| **Recovery window** | Window provider allows canceling deletion/restore | Limits reversibility |
| **Destruction waiting period** | Wait time before material is erased | Requires managing pending state |

### 8.2. Destruction Timing Follows the Latest Dependency

Example:

```text
KEK-v1 no longer wraps new DEKs: 2026-01-01
Active DB migration complete: 2026-03-15
Old object versions expire: 2026-12-31
Backups expire: 2027-06-30
Legal hold released: 2027-08-01
DR restore test passed: 2027-08-15

Earliest eligible destroy review:
  after 2027-08-15, subject to owner/security approval
```

This is an illustrative timeline, not a standard duration. Keys may need longer retention if other dependencies or investigations remain.

### 8.3. Retention Expiry Alone Is Insufficient If Backups Haven't Been Purged/Reconciled

A backup catalog may show expiration while object storage lifecycle has not actually deleted copies. Obtain deletion/expiry completion evidence per provider semantics and verify replicas/archives.

### 8.4. Never Assume Legal Holds Ended

Only authorized personnel/departments confirm legal hold releases. If status is unclear, treat the dependency as open and escalate to the right owner.

## 9. Options Before Destroying a Key

### 9.1. Keep Historical Decrypt-Only

Suitable when old data must still be read/restored, while new encryption is no longer needed.

Controls:
- Block new Encrypt/Wrap.
- Allow only historical Decrypt/Unwrap within scope.
- Least privilege, time-bound access, and auditing.
- Prevent service roles from using the old key outside intended purpose.
- Periodically review dependencies/retention.
- Set a re-evaluation date.

### 9.2. Rewrap DEKs Under a New KEK

If the issue is solely KEK rotation, rewrap the same DEK under a new KEK using provider-supported mechanisms.

- Data ciphertext stays unchanged.
- DEK material stays unchanged.
- New EDK/key references are stored.
- All backup/recipient dependencies must be updated per plan.
- Does not solve raw DEK compromises.

### 9.3. Re-Encrypt Data Under a New DEK

If the old DEK must retire/was compromised or crypto profiles changed:

1. Decrypt source using old key inside a trusted runtime.
2. Verify AEAD tags/AAD and source provenance.
3. Generate a fresh DEK and valid nonces.
4. Encrypt data.
5. Atomically publish new ciphertext + EDK + metadata.
6. Verify readback and backups/DR.
7. Consider destroying old keys only after all dependencies are handled.

Re-encryption does not erase ciphertext/plaintext copies held by attackers.

### 9.4. Wait for Retention Expiry

If data and backups are near retention expiration, keeping the key historical decrypt-only may carry lower risk and complexity than a massive migration. Weigh exposure, cryptoperiods, KMS costs, legal obligations, and availability.

### 9.5. No Valid Alternative Exists

If migration is impossible while dependencies remain, choosing destruction may cause **intentional data loss**. This is a senior business/legal/security decision requiring explicit owner acceptance—never label it "dependency-free."

## 10. Destruction Gate: Mandatory Conditions Before Destruction

A **destruction gate** is a set of checks evaluated before transitioning a key to pending deletion or destroy. Gates must **fail closed**: missing evidence, inventory errors, unclear owners, or uninspected data sources must never pass automatically.

### 10.1. Condition Groups

1. **Identity:** exact canonical key resource and material version, not confused by aliases.
2. **Usage:** new encrypt/wrap stopped; no workloads invoke the key for valid purposes.
3. **Data dependencies:** no active/historical ciphertexts, EDKs, or object versions need the key.
4. **Backup/DR:** snapshots, archives, replicas, and restore points expired retention or migrated/verified.
5. **Legal/contract:** no legal holds, eDiscovery, or contractual obligations require access.
6. **Recovery:** alternate recovery paths verified if required by policy.
7. **Security:** key is not tied to active incident/forensic investigations needing preservation.
8. **Approval:** key owner, data owner, custodian, security, and legal (when needed) signed off.
9. **Provider state:** deletion semantics, waiting periods, and cancellation windows understood.
10. **Audit:** evidence complete, immutable per policy, with correlation IDs.

### 10.2. Illustrative Gate Logic

```text
eligible_for_destroy =
    canonical_identity_verified
    AND new_use_stopped
    AND active_dependencies == 0
    AND historical_dependencies == 0
    AND backup_dependencies == 0
    AND replica_dependencies == 0
    AND recipient_dependencies == 0
    AND legal_holds == 0
    AND recovery_requirements_satisfied
    AND incident_hold == false
    AND owner_approval == true
    AND security_approval == true
    AND provider_deletion_semantics_verified
    AND inventory_coverage == COMPLETE
```

If any condition is unknown, the outcome must be **NOT_READY** or **REVIEW_REQUIRED**, never assumed true.

### 10.3. Zero Rows Are Insufficient to Pass

A DB query returning 0 EDK references holds only for the scanned DB/tables/partitions. Gates must demand coverage evidence for backups, archives, object versions, external recipients, and DR.

### 10.4. Approvals Must Specify Consequences

Approvers must know which key/material version is destroyed, which data and backups become undecryptable, which recipients/tenants are impacted, which recovery paths remain, whether a reversible deletion window exists, and whether an erroneous decision can be recovered.

Never use generic approvals like "approve key cleanup" lacking scope.

## 11. KMS/HSM Deletion Semantics

### 11.1. Providers Do Not Share One Deletion Model

Some KMS services use pending-deletion states; some HSMs require ceremonies or object/partition deletion; some providers manage key durability internally; imported key material may follow distinct lifecycles. Hence:

- Read the exact provider/service/version documentation.
- Determine how disable and schedule deletion differ.
- Check whether deletion can be canceled and by whom.
- Determine deletion windows, replication, and regional behavior.
- Know when key material actually becomes unusable.
- Retain provider request/response metadata and audit events.

Never apply one cloud KMS's behavior to an HSM or another provider.

### 11.2. Pending Deletion Is Not Destroyed

During the deletion waiting period:

- Key resources may still exist.
- Some operations may already be blocked.
- A cancellation window may exist.
- Replicas/aliases/grants follow distinct semantics.
- Another administrator might still cancel if authorized.

Reports must distinguish **DELETION_SCHEDULED** from **DESTROYED_VERIFIED**.

### 11.3. Destroying Imported Key Material vs Deleting Key Resources

A provider may support deleting/expiring imported material while resource metadata persists. Conversely, deleting the resource may render the key unusable per service contract. Verify **actual material state**, not merely whether the key object appears or disappears.

### 11.4. Replication and Deletion Propagation

If a key replicates across multiple regions, determine whether primary destruction propagates to replicas, whether promotion/cancellation can happen in another region, and whether any replica inadvertently holds key material past policy.

Replication improves availability yet complicates deletion scope.

### 11.5. HSM Ceremonies

Some HSM operations require multi-person control, backup domains, quorums, or physical procedures. Never substitute file deletion scripts, never self-export keys to "clean up," and never skip witnesses/audits required by policy.

## 12. Distinguishing Destroy, Cryptographic Erasure, and Media Sanitization

### 12.1. Destroy Key

Deletes key material per provider/cryptographic module semantics. Ciphertext bytes may still reside in databases, backups, archives, or attacker copies.

### 12.2. Cryptographic Erasure

Renders data undecryptable by eliminating **all required key/recovery paths** per the threat model and stated assurance.

Conditions to examine:
- DEKs and KEKs.
- Multiple wrappers/recipients.
- Backup/recovery keys.
- HSM backup blobs.
- Exported/cached raw keys.
- Key derivation secrets.
- Plaintext copies and exports.
- Provider backup/retention semantics.
- Attacker-held key copies.

If a raw DEK ever left the trust boundary, destroying the KMS-managed copy does not prove the attacker lacks the key.

### 12.3. Media Sanitization

Erasing or sanitizing media holding ciphertexts/backups/logs per policy. This differs from key destruction. A drive cleared of ciphertext may still fail media sanitization if data persists in snapshots/replicas; conversely, ciphertext on media can be retained yet stay undecryptable if all key paths are eliminated.

### 12.4. Do Not Claim Beyond Evidence

You may report:
- The provider key resource is in destroyed state.
- Organization-managed recovery paths were handled.
- Dependency inventory within checked scope shows zero references.
- Specific backups expired retention/purged per evidence.

Never claim:
- All raw key copies worldwide vanished.
- Attackers lost copied keys.
- Plaintext exports held by recipients were deleted.
- Zero dependencies exist outside uninspected inventories.

## 13. Dual Control and Destruction Ceremony

### 13.1. Role Separation

| Role | Responsibility |
| --- | --- |
| **Key owner** | Confirms purpose, lifecycle, and destruction decision |
| **Data owner** | Confirms data and retention dependencies |
| **Key custodian** | Verifies key identity, custody, and provider procedure |
| **Security approver** | Reviews threat model, compromise/incident holds, and controls |
| **Legal/compliance** | Confirms legal hold/contractual obligations when needed |
| **Operator** | Executes provider-supported deletion |
| **Witness/auditor** | Verifies dual control and preserves evidence |

Never allow one person to self-determine zero dependencies, self-approve, self-delete, and self-confirm audit.

### 13.2. Destruction Ceremony Sequence

```mermaid
sequenceDiagram
    autonumber
    participant O as Key Owner
    participant D as Data/Legal Owners
    participant S as Security Approver
    participant C as Custodian
    participant P as Provider KMS/HSM
    participant A as Audit
    O->>O: Submit scoped destruction request
    O->>D: Confirm data, backup and legal dependencies
    D-->>O: Dependency evidence / holds
    O->>S: Submit destruction gate evidence
    S->>S: Review risk, coverage and approvals
    S->>C: Authorize provider operation
    C->>P: Schedule deletion / destroy via approved procedure
    P-->>C: Provider state and operation reference
    C->>A: Record operation evidence
    A->>S: Independent verification
    S-->>O: Confirm final state or pending window
```

### 13.3. Before Execution

- Verify request ID and exact canonical key identity.
- Confirm material version/region/account.
- Review inventory snapshot, coverage, and unknowns.
- Confirm backup/DR/legal/partner dependencies.
- Confirm alternate wrappers or key recovery paths.
- Verify no new-use operations post-cutoff.
- Check incident holds and forensic requirements.
- Check provider deletion window/cancel semantics.
- Obtain approvals across required roles and quorum.
- Define stop conditions if provider responses differ from expectations.

### 13.4. After Execution

- Read back provider state via an independent channel.
- Distinguish scheduled/pending from final destroyed.
- Check replicas/aliases/grants per provider semantics.
- Store request/operation IDs, timestamps, approvers, and witnesses.
- Update key inventory/dependency graph.
- Revoke temporary administrative permissions.
- Check applications no longer call the key.
- Monitor decryption failures/restore errors.
- Notify data owners if availability is impacted.
- Retain evidence per retention.

### 13.5. If the Ceremony Fails

- Stop, preserve evidence, and avoid trying arbitrary import variants.
- Never reset/overwrite backup blobs.
- Never alter key attributes to force imports to succeed.
- Verify provider/domain/version and share integrity.
- Escalate through provider-approved support paths.
- Assess whether another approved recovery copy exists.
- If no valid path remains, document potential permanent data loss and handle per policy.

## 14. SQL: Inventory and Dependency Gate

The schemas below are design examples. They store **metadata**, not raw key material.

### 14.1. Key Registry

```sql
CREATE TABLE key_registry (
    key_ref                 TEXT PRIMARY KEY,
    logical_key_family      TEXT NOT NULL,
    material_version        TEXT NOT NULL,
    key_kind                TEXT NOT NULL,
    provider                TEXT NOT NULL,
    provider_account        TEXT NOT NULL,
    provider_region         TEXT NOT NULL,
    lifecycle_state         TEXT NOT NULL,
    allow_new_use           BOOLEAN NOT NULL,
    historical_decrypt      BOOLEAN NOT NULL,
    owner_team              TEXT NOT NULL,
    custodian_team          TEXT NOT NULL,
    last_new_use_at         TIMESTAMPTZ,
    deletion_scheduled_at   TIMESTAMPTZ,
    destroyed_verified_at   TIMESTAMPTZ,
    CHECK (key_kind IN (
        'KEK', 'DEK_REF', 'ASYMMETRIC_PRIVATE',
        'SIGNING_PRIVATE', 'HMAC', 'RECOVERY'
    )),
    CHECK (lifecycle_state IN (
        'ACTIVE', 'RETIRED', 'DECRYPT_ONLY',
        'DISABLED', 'PENDING_DELETION',
        'DESTROYED', 'COMPROMISED'
    ))
);
```

### 14.2. Dependency Catalogue

```sql
CREATE TABLE key_dependency (
    dependency_id       UUID PRIMARY KEY,
    key_ref             TEXT NOT NULL REFERENCES key_registry(key_ref),
    tenant_id           TEXT,
    asset_ref           TEXT NOT NULL,
    asset_version       TEXT,
    dependency_type     TEXT NOT NULL,
    storage_location    TEXT NOT NULL,
    retention_until     TIMESTAMPTZ,
    legal_hold          BOOLEAN NOT NULL DEFAULT FALSE,
    owner_team          TEXT NOT NULL,
    last_verified_at    TIMESTAMPTZ,
    dependency_state    TEXT NOT NULL,
    CHECK (dependency_type IN (
        'ACTIVE_CIPHERTEXT', 'HISTORICAL_VERSION',
        'WRAPPED_DEK', 'BACKUP', 'ARCHIVE',
        'REPLICA', 'WAL_CDC', 'RECIPIENT',
        'RECOVERY_BLOB', 'SIGNATURE_EVIDENCE'
    )),
    CHECK (dependency_state IN (
        'ACTIVE', 'MIGRATED', 'EXPIRED',
        'PURGED_VERIFIED', 'EXEMPTED', 'UNKNOWN'
    ))
);
```

### 14.3. Destruction Approval Journal

```sql
CREATE TABLE key_destruction_request (
    request_id               UUID PRIMARY KEY,
    key_ref                  TEXT NOT NULL REFERENCES key_registry(key_ref),
    inventory_snapshot_ref   TEXT NOT NULL,
    coverage_status          TEXT NOT NULL,
    active_dependency_count  BIGINT NOT NULL,
    backup_dependency_count  BIGINT NOT NULL,
    legal_hold_count         BIGINT NOT NULL,
    unknown_dependency_count BIGINT NOT NULL,
    owner_approved_by        TEXT,
    data_owner_approved_by   TEXT,
    security_approved_by     TEXT,
    custodian_witness        TEXT,
    provider_operation_ref   TEXT,
    request_state            TEXT NOT NULL,
    requested_at             TIMESTAMPTZ NOT NULL,
    completed_at             TIMESTAMPTZ,
    CHECK (coverage_status IN ('COMPLETE', 'PARTIAL', 'UNKNOWN')),
    CHECK (request_state IN (
        'DRAFT', 'REVIEW', 'BLOCKED', 'APPROVED',
        'SCHEDULED', 'PENDING_PROVIDER',
        'DESTROYED_VERIFIED', 'CANCELLED'
    ))
);
```

### 14.4. Query Finding Open Dependencies

```sql
SELECT dependency_type,
       dependency_state,
       COUNT(*) AS dependency_count,
       MAX(retention_until) AS latest_retention
FROM key_dependency
WHERE key_ref = :canonical_key_ref
  AND dependency_state NOT IN ('MIGRATED', 'EXPIRED', 'PURGED_VERIFIED')
GROUP BY dependency_type, dependency_state
ORDER BY dependency_type, dependency_state;
```

If any ACTIVE or UNKNOWN dependency exists, the request must not pass automatically.

### 14.5. Query Detecting Legal Holds or Unknowns

```sql
SELECT dependency_id,
       asset_ref,
       dependency_type,
       storage_location,
       retention_until,
       legal_hold,
       dependency_state,
       owner_team
FROM key_dependency
WHERE key_ref = :canonical_key_ref
  AND (
      legal_hold = TRUE
      OR dependency_state = 'UNKNOWN'
      OR (retention_until IS NOT NULL
          AND retention_until > CURRENT_TIMESTAMP)
  );
```

This query applies only to records already ingested into the catalogue. It does not replace reconciliation with external systems.

### 14.6. Do Not Use a Single `COUNT(*)` as Destruction Approval

A query can return 0 because the inventory failed to ingest archives, alias mappings were wrong, object versions were skipped, partitions went unscanned, external recipients lacked records, backup retention metadata was missing, or scan failures were recorded as empty results.

Always store **coverage status, scan errors, data sources, snapshot IDs, owners, and exceptions**.

## 15. Java 17: Policy Gate Blocking Destruction When Dependencies Remain

The example below is an abstraction illustrating separation of inventory, approvals, and provider deletion. It does not call a specific KMS/HSM.

```java
import java.security.GeneralSecurityException;
import java.util.Objects;

public final class KeyDestructionGate {
    public record KeyIdentity(
        String canonicalKeyRef,
        String materialVersion,
        String provider,
        String account,
        String region) {}

    public record DependencySummary(
        long activeCiphertexts,
        long historicalVersions,
        long wrappedDekReferences,
        long backups,
        long archives,
        long replicas,
        long recipients,
        long recoveryBlobs,
        long legalHolds,
        long unknownDependencies,
        boolean inventoryCoverageComplete) {}

    public record Approval(
        boolean keyOwnerApproved,
        boolean dataOwnerApproved,
        boolean securityApproved,
        boolean custodianWitnessed,
        String requestId) {}

    public interface Inventory {
        DependencySummary inspect(KeyIdentity key) throws Exception;
    }

    public interface ApprovalService {
        void requireValidApproval(
            KeyIdentity key, Approval approval) throws Exception;
    }

    public interface ProviderDeletion {
        String scheduleDeletion(KeyIdentity key, String requestId)
            throws Exception;
    }

    private final Inventory inventory;
    private final ApprovalService approvals;
    private final ProviderDeletion provider;

    public KeyDestructionGate(
            Inventory inventory,
            ApprovalService approvals,
            ProviderDeletion provider) {
        this.inventory = Objects.requireNonNull(inventory);
        this.approvals = Objects.requireNonNull(approvals);
        this.provider = Objects.requireNonNull(provider);
    }

    public String requestDestroy(
            KeyIdentity key, Approval approval) throws Exception {

        Objects.requireNonNull(key);
        Objects.requireNonNull(approval);

        DependencySummary d = inventory.inspect(key);
        if (d == null || !d.inventoryCoverageComplete()) {
            throw new GeneralSecurityException(
                "Inventory coverage incomplete");
        }

        boolean hasDependencies =
            d.activeCiphertexts() > 0
            || d.historicalVersions() > 0
            || d.wrappedDekReferences() > 0
            || d.backups() > 0
            || d.archives() > 0
            || d.replicas() > 0
            || d.recipients() > 0
            || d.recoveryBlobs() > 0
            || d.legalHolds() > 0
            || d.unknownDependencies() > 0;

        if (hasDependencies) {
            throw new GeneralSecurityException(
                "Key still has unresolved dependencies");
        }

        approvals.requireValidApproval(key, approval);
        return provider.scheduleDeletion(key, approval.requestId());
    }
}
```

### 15.1. Significance

- Key identity uses canonical reference/material version, not aliases.
- Inventory must assert complete coverage.
- Any remaining dependency blocks the request.
- Approvals separate key owner, data owner, security, and witness.
- Provider operations execute only after the gate.
- The returned value is an operation reference, not a declaration that the key is destroyed.

### 15.2. Production Implementation Limitations to Address

1. Inventory must scan/reconcile multiple sources, not just one DB.
2. Must check current key state and new-use cutoff prior to destruction.
3. Must prevent races: new dependencies appearing after the inventory snapshot yet before scheduling deletion. Require freeze/lease/transactional gates or re-checks right before execution.
4. Approvals must bind to exact key identity, inventory snapshot, request scope, and expiry.
5. Provider deletion may only schedule; poll/verify per contract and never mark complete prematurely.
6. Must handle cancellation windows, replication, accounts/regions, and pending states.
7. Never use this code to auto-destroy production keys; it is a policy gate design example.
8. Incident/compromise holds need a separate policy path; dependency gates must not disable incident containment.
9. Audits must be durable and must never contain key material.

### 15.3. Race Condition: Dependency Appearing After Scan

A legacy application might still write objects/EDKs under `KEK-v1` after the inventory scan finishes. If a worker destroys the key right after the scan, the newly written objects become undecryptable.

Requirements:
- Enforce new-use cutoff before inventory finalization.
- Revoke/deny old Encrypt/Wrap permissions.
- Drain in-flight operations.
- Monitor late writes.
- Re-scan after cutoff.
- Tie inventory snapshots to a consistency boundary.
- Only afterward schedule deletion.

## 16. Backup/DR: Never Destroy Before Restore Requirements Close

### 16.1. Active Data vs Recovery Data

A key may no longer be needed for production reads yet remain essential for restores:
- Pre-rotation snapshots.
- Incremental backups needing base backups.
- Point-in-time recovery/WAL.
- Cold archives.
- Lagging DR replicas.
- Offline recovery media.
- Forensic copies held per policy.

### 16.2. Three Backup Strategies

1. **Retain historical key decrypt-only:** minimal backup changes, yet maintains key exposure/operational dependency.
2. **Rewrap DEKs inside backups:** preserve data ciphertext, swap EDKs if provider/backup format supports it; check all generations.
3. **Re-encrypt backup contents:** create new backups under the new key, verify restores, wait for old backup retention to expire, then destroy the old key.

Never delete old backups or old keys until **restore tests** prove the alternative works.

### 16.3. Base Backups and Incremental Chains

If backup `B2` is an incremental depending on `B1`, you cannot migrate only `B2` and delete the key needed for `B1` while restore chains still rely on `B1`. Understand backup system dependencies and establish independent full/new base backups before retiring keys.

### 16.4. Restore Tests Must Use Real Backups

A synthetic object newly encrypted under a new key does not prove old backups restore. Pick representative samples from each backup generation/format, use exact EDKs/key contexts, and verify AEAD tags/business data.

### 16.5. Legal Holds and Forensic Retention

Never destroy keys or purge artifacts under legal hold/forensic cases without releases/approvals. If protecting the key from compromise during holds is needed, consider isolated decrypt-only paths and custody controls.

## 17. Scenarios Where Immediate Destruction Must Not Occur

- Key still unwraps EDKs of historical records.
- Backup retention has not expired and no tested migration/rewrap exists.
- Legal hold or litigation notice exists.
- DR region key material/restores have not been verified.
- Partners/recipients have not confirmed migration or retention expiry.
- Inventory missed partitions/archives/old object versions.
- A workload still invokes Encrypt/Wrap under the old key.
- Pending migration/re-encryption still has quarantine records.
- Audit/forensic systems need the key to verify evidence.
- Recovery keys/backup blobs still depend on this key.
- An incident with undetermined compromise scope exists.
- Provider deletion semantics/cancellation windows are unclear.
- Alias mappings or key material versions conflict.
- Key was disabled without assessing data restore consequences.

## 18. Case Study: Old KEK Still Needed for Invoice Backups

### 18.1. Hypothetical Context

An invoicing platform uses:
- `KEK-v1` to wrap DEKs during 2024–2025.
- `KEK-v2` for new writes starting early 2026.
- Per-invoice DEKs for data ciphertext.
- PostgreSQL active records.
- Object storage versioning.
- Monthly full backups and daily incrementals.
- A DR region holding a replica key resource.
- 5-year backup retention.

Operations observes zero EDKs under `KEK-v1` in the active database and proposes destroying the old key.

### 18.2. Inventory Findings

| Source | Hypothetical finding | Meaning |
| --- | --- | --- |
| Active DB | 0 EDK-v1 | No active dependencies in scanned tables |
| Object versions | 12,400 historical EDK-v1 | Historical dependencies still exist |
| Full backups 2025 | 12 generations containing EDK-v1 | Need old key to restore |
| Incremental backups | 31 chains depending on 2025 full bases | Cannot purge arbitrarily individually |
| DR region | `KEK-v1` replica remains | Alternative key path exists |
| Legal hold | 3 invoices | Must preserve data/key access |
| Partner archive | 1 partner confirmed rewrapping | Requires clear evidence and scope |

### 18.3. Decision

Do not destroy `KEK-v1` immediately. The team chooses:

1. Block new Encrypt/Wrap under `KEK-v1`.
2. Transition `KEK-v1` to historical decrypt-only.
3. Keep scoped, audited grants for recovery workloads.
4. Rewrap/migrate object versions per backup generation if format allows.
5. Take new full backups under `KEK-v2`; test restores.
6. Wait for old backup retention periods to expire.
7. Retain legal-hold records as required.
8. Reconcile DR replicas and partner evidence.
9. Submit a destruction request only after dependency counts reach 0 with complete coverage.

### 18.4. A Race Condition Discovered

A legacy batch worker kept using a cached `KEK-v1` to wrap new DEKs after the alias switched to `v2`. The initial inventory missed these new writes.

Remediation:
- Revoke old Encrypt/Wrap grants.
- Drain workers/in-flight operations.
- Inspect application caches and stale credentials.
- Re-scan EDKs post-cutoff.
- Alert if late writes appear.
- Never schedule deletion until the new-use gate proves zero ongoing usage.

### 18.5. Evidence Prior to Destruction Review

- New-use cutoff verified.
- Historical objects migrated or retention expired.
- Old backup chains expired/purged or replaced by a tested new recovery strategy.
- Legal holds released/retained per plan.
- DR replicas reconciled.
- Partner dependencies evidenced.
- Inventory coverage complete.
- Owner/data owner/security/custodian approvals.
- Provider pending deletion/cancel semantics confirmed.

### 18.6. Lesson

**Zero active EDK references does not mean zero dependencies.** A key is eligible for destruction review only when active, historical, backup, DR, legal, and recipient paths have all been addressed.

## 19. Anti-Patterns in Key Destruction

| Anti-pattern | Consequence | Appropriate practice |
| --- | --- | --- |
| Destroy right when cryptoperiod ends | Historical decrypt/restore breaks | Separate new-use period and historical retention |
| Rely on active DB count | Misses archives/backups | Multi-source dependency graph |
| Treat alias swap as completed migration | Old EDKs still use old key | Canonical key/material version |
| Disable and call it destroyed | Provider material may persist | Verify actual provider state |
| Rewrap yet claim DEK changed | DEK/ciphertext unchanged | Distinguish rewrap from re-encryption |
| Skip checking legal holds | Violates preservation obligations | Legal owner confirmation |
| Delete KEK while incremental chains exist | Backup restore chain breaks | Test full restore chains |
| Trust replicas as independent backups | Deletes/policy changes may replicate | Independent recovery domain |
| Fail to drain stale writers | New EDKs appear after scan | Cutoff + drain + rescan |
| One person self-approves and deletes | Insider/error risk | Dual control/separation |
| Schedule deletion yet report destroyed | Misreports state | Wait for provider verification |
| Ignore recipient wrappers | Partners still depend on it | Recipient inventory |
| Treat 0 unknowns as valid when scan failed | False confidence | Fail-closed coverage status |
| Destroy key for compromise without incident plan | Loses availability/evidence | Incident response and recovery strategy |
| Keep keys indefinitely out of backup fear | Attack surface grows | Periodic retention/dependency reviews |
| Purge ciphertext before verifying new backups | Loses data recovery | Restore tests and owner approval |
| Create new key under same alias to replace old key | Old ciphertexts fail to decrypt | Maintain accurate identity/versioning |
| Skip auditing destruction ceremonies | Cannot prove who did what | Immutable evidence |
| Fail to check app caches | Old operations continue running | Revoke grants, invalidate caches, drain |
| Fail to check key material version | Destroys wrong version | Exact identity binding |

## 20. Key Destruction Decision Checklist

| Gate | Question | Evidence |
| --- | --- | --- |
| **Identity** | Exact resource/material version? | Provider canonical ID |
| **New use** | New Encrypt/Wrap stopped? | IAM, app metrics, last-use |
| **Historical data** | Any remaining ciphertexts/object versions? | Data inventory |
| **Wrapped DEKs** | Any EDKs remaining under KEK? | Dependency scan |
| **Backups** | Any full/incremental snapshots in retention? | Backup catalog |
| **WAL/CDC** | Any recovery/log archives remaining? | DB/data pipeline inventory |
| **DR replicas** | Replicas/regions handled? | DR reconciliation |
| **Recipients** | Partners/clients still holding wrappers or keys? | Distribution/contract evidence |
| **Legal hold** | Any holds/eDiscovery? | Legal owner sign-off |
| **Incident** | Key tied to forensics/compromise? | SOC/incident review |
| **Recovery** | Alternate path tested? | Restore evidence |
| **Migration** | Rewrap/re-encrypt finished and verified? | Migration report |
| **Coverage** | All sources scanned? | Coverage snapshot |
| **Unknowns** | Unknown dependencies equal to 0? | Exception register |
| **Approvals** | Owner/data/security/custodian? | Approval records |
| **Provider semantics** | Pending deletion/cancel/destroy understood? | Provider procedure |
| **Concurrency** | Stale writers/in-flight operations stopped? | Cutoff evidence |
| **Audit** | Ceremony and provider operations logged? | Immutable audit reference |
| **Post-check** | Provider state and app behavior verified? | Independent readback |

## 21. Negative Tests and Drills

Use **test keys and synthetic data** in isolated environments. Never test-destroy production keys to prove gates.

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Active ciphertext dependency | One row still uses `DEK-v1` | Gate blocks |
| Historical object version | Active row is new, yet old version remains | Gate blocks |
| Backup dependency | Snapshot still holds `EDK-v1` | Gate blocks |
| Incremental chain | Base backup needs old key | Gate blocks |
| Legal hold | One record is on hold | Gate blocks |
| Unknown dependency | One inventory source unscanned | Coverage incomplete; blocks |
| Recipient wrapper | Partner still holds old EDK | Gate blocks or approved exception |
| Recovery blob | HSM backup blob still depends on key | Gate blocks |
| Replica lag | Region B not reconciled | Gate blocks |
| Stale writer | Worker uses cached old key past cutoff | Detect/stop; do not schedule deletion |
| Alias confusion | `current` alias points elsewhere | Exact identity mismatch |
| Material version mismatch | Requested version does not match | Reject |
| Pending deletion | Provider only scheduled | Do not report destroyed |
| Cancel window | Authorized cancellation called | State/audit updated properly |
| Provider deletion complete | Provider confirms final state | Only now mark verified |
| Backup restore | Old generation needs decryption | Restore must pass prior to destruction |
| Rewrap only | EDK changes while DEK/ciphertext stay | Do not count as data re-encryption |
| Re-encrypt | New DEK/ciphertext verified | Old dependency closes only after full reconciliation |
| Cache invalidation | App still caches DEK | Cutoff test detects |
| Dual control | Missing approver/witness | Deny |
| Approval scope mismatch | Approval for Key A, request for Key B | Deny |
| Audit unavailable | Cannot log destruction event | Halt or approved fallback |
| Race new dependency | EDK created after inventory snapshot | Final re-scan/gate blocks |
| Partial inventory | Archive region unreachable | Coverage partial; blocks |
| Key compromised | Incident hold open | Route to incident decision; no auto-destroy |
| Key lost | Key access lost while dependencies remain | Do not call dependency-free |
| Data owner missing | No owner confirmation | Review required |
| Backup retention expiry | Expiry passed yet purge unverified | Do not close dependency |
| Legal hold released | Release evidence exists | Close only specific hold |
| Post-destroy application | App keeps calling key | Alert and incident review |

### 21.1. PASS Is Not Just Provider Returning Success

Must verify:
- Final provider state.
- Replicas/aliases/material versions per semantics.
- Apps make zero new-use calls.
- Historical dependencies closed.
- Restore requirements satisfied.
- Audits/approvals complete.
- Destruction scope accurately described.

### 21.2. Drills Must Include Failure Cases

Test scenarios with unavailable inventories, unresponsive owners, emerging legal holds, pending provider deletions, cancel windows, stale writers, and replica mismatches. Gates must **fail safely**, never defaulting to pass.

## 22. Self-Check Exercises

**Q1.** Why shouldn't a key be destroyed immediately upon cryptoperiod expiry?

**Hint:** The new-use cryptoperiod can end before historical decryption/backup retention.

**Q2.** The active DB has zero `EDK-v1` remaining. Is `KEK-v1` eligible for destruction?

**Hint:** Not yet; historical versions, backups, archives, DR, legal, and recipients must be checked.

**Q3.** Does disabling a key mean key material was destroyed?

**Hint:** No; provider semantics differ.

**Q4.** Can pending deletion be reported as destroyed?

**Hint:** No; wait for final provider state and verify.

**Q5.** Why is the `current` alias insufficient to identify a key for destruction?

**Hint:** Aliases can switch targets; canonical resource/material versions are needed.

**Q6.** A KEK wraps 1 million DEKs. What consequence can destroying the KEK cause?

**Hint:** Losing ability to unwrap dependent EDKs, affecting numerous data objects/backups.

**Q7.** A DEK has two wrappers: one under `KEK-v1` and one under `KEK-v2`. Can `KEK-v1` be destroyed immediately?

**Hint:** Only once all `v1` dependencies close and wrapper `v2` is verified for all data/backup scopes.

**Q8.** Does rewrapping a DEK alter data ciphertext?

**Hint:** No; usually only the EDK/wrapping layer changes.

**Q9.** Does re-encryption automatically delete old ciphertexts in backups?

**Hint:** No; backup versions must migrate/purge per retention.

**Q10.** A legal hold is open. Can an expired-cryptoperiod key be destroyed?

**Hint:** Not automatically; legal owner confirmation of obligations and recovery needs is required.

**Q11.** Full backups and incremental chains remain. Is migrating only the newest backup enough?

**Hint:** No; base/chain dependencies must be understood and restores tested.

**Q12.** Does replication replace immutable backups?

**Hint:** Not necessarily; deletes/policy corruption can replicate.

**Q13.** Why drain stale writers before the final inventory?

**Hint:** Workers caching old keys can create new EDKs after the scan.

**Q14.** An inventory scan of one region failed. Can dependency count be recorded as 0?

**Hint:** No; partial/unknown coverage must block the gate.

**Q15.** A key is compromised yet backup dependencies remain. Should it stay active in production as decrypt-only?

**Hint:** Not by default; incident containment and an approved isolated recovery path are needed.

**Q16.** Does key destruction delete downloaded plaintext exports?

**Hint:** No; outside key resource scope.

**Q17.** How does cryptographic erasure differ from media sanitization?

**Hint:** One eliminates key paths; the other processes media storing data.

**Q18.** Why is dual control needed when destroying a KEK?

**Hint:** Reduces mistakes/insider risk and establishes independent control.

**Q19.** Is one SQL query returning 0 dependencies sufficient evidence?

**Hint:** No if the inventory does not cover all sources.

**Q20.** What must a destruction request bind to?

**Hint:** Exact key identity, inventory snapshot, scope, approvals, provider operation, and audits.

**Q21.** If the provider schedules deletion with a cancel window, what should the reported state be?

**Hint:** Pending/scheduled, not yet destroyed.

**Q22.** An HSM recovery blob still needs a backup domain key. How does that impact destruction?

**Hint:** The backup domain/key remains a dependency requiring a separate plan.

**Q23.** Why shouldn't a private signing key be retained just to verify historical signatures?

**Hint:** Historical verification generally needs public keys/certificates/timestamp evidence, not the private signing key.

**Q24.** If a partner already unwrapped a DEK, does deleting our EDK revoke their held key?

**Hint:** No; recipient/contract lifecycle and possibly re-encrypting new data are needed.

**Q25.** When can a dependency be marked `PURGED_VERIFIED`?

**Hint:** When actual deletion/expiry evidence exists per storage/provider semantics, not merely passing the expiry date.

**Q26.** Why check key material version before destroying?

**Hint:** One resource/family may hold multiple material versions; destroying the wrong version causes data loss.

**Q27.** If data cannot be migrated yet business wants the key destroyed, how is it handled?

**Hint:** This is a decision accepting loss of decryptability, requiring owner/legal/security approvals and explicit documentation of consequences.

**Q28.** Should keys be auto-destroyed whenever a dependency counter hits 0?

**Hint:** No; coverage, independent reconciliation, approvals, and provider semantics are needed.

**Q29.** An old backup remains within retention with no current users. Can it be ignored?

**Hint:** No; backups remain recovery dependencies.

**Q30.** Minimum evidence to declare key destruction complete?

**Answer:** Complete dependency inventory, zero unresolved holds, approvals, provider final state, replica/post-checks, audits, and scope limitations.

## 23. Takeaways and References

### 23.1. Ten Core Principles

1. **Never destroy a key still needed to decrypt, unwrap, verify, or restore data** per retention and business policy.
2. **End of cryptoperiod for new encryption does not automatically end historical decryption requirements.**
3. **Active DB is not the full dependency graph.** Backups, archives, object versions, WAL/CDC, DR, legal holds, and recipients may all still need old keys.
4. **KEKs and DEKs have different blast radii.** Destroying a KEK can render many wrapped DEKs unopenable.
5. **Aliases are not canonical key identities.** Always bind decisions to exact provider resource/material versions.
6. **Rewrapping does not change data ciphertext; re-encryption creates new ciphertext.** Choose the right migration and verify all backup versions.
7. **Replication is not inherently an independent backup.** Deletes/policy corruption can propagate to replicas.
8. **Destruction gates must fail closed** when coverage is incomplete, unknown dependencies exist, or legal holds/approvals are missing.
9. **Pending deletion is not destroyed.** Report complete only after provider final state and post-checks are verified.
10. **Key destruction does not erase plaintext/raw key copies outside the trust boundary.** Assurance reports must state exact scope and limits.

### 23.2. References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key states, cryptoperiods, archival, recovery, compromise, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** owners/custodians, policy, separation of duties, and procedures.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** key hierarchies, lifecycles, and CKMS dependency design.
- **NIST SP 800-88 — Guidelines for Media Sanitization:** media sanitization and destruction assurance.
- **NIST SP 800-34 — Contingency Planning Guide for Federal Information Systems:** backup/DR, recovery objectives, and continuity.
- **NIST SP 800-53 — Security and Privacy Controls:** backups, contingency, access control, auditing, separation of duties.
- **FIPS 140-3 — Security Requirements for Cryptographic Modules:** cryptographic module/key management assurance.
- **RFC 5116 — An Interface and Algorithms for Authenticated Encryption:** AEAD, nonces, and integrity.
- **RFC 3394 / RFC 5649 — AES Key Wrap:** key wrapping and KEK/DEK dependencies.
- **OWASP Key Management Cheat Sheet:** key lifecycle, backups, archival, revocation, destruction, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK, storage encryption, and key protection.
- **Java Platform SE JCA/JCE Documentation:** key APIs and provider semantics.
- **Actual KMS/HSM provider documentation:** disable, schedule deletion, cancellation windows, material versions, replication, imports, and final destruction.
- **Backup/object storage/DB provider documentation:** retention, object versioning, immutable backups, WAL/CDC, lifecycle expiry, and restore evidence.
- **Organizational legal hold/eDiscovery/business continuity documentation:** retention obligations, approvals, RTO/RPO, and destruction authorization.

**Note:** Java, SQL, figures, and diagrams in this lesson serve educational purposes. Production destruction must rely on **provider-specific semantics, key custody policies, inventory coverage, data retention, legal holds, threat models, and owner approvals**. Never execute production destruction commands based solely on a single query or alias. This represents STEP 4 content; technical QA and integration testing belong to the next phase.
