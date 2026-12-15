# Delete backup – Safe, Verifiable Backup Deletion Without Data Resurrection

**Delete backup** is the execution of **disposition for data copies created for recovery purposes**, such as database backups, volume snapshots, object versions, archives, off-site copies, cross-region replicas, or SaaS application backups. The goal is to **avoid keeping backups longer than approved**, reduce the number of places where sensitive data can be accessed, and at the same time **avoid destroying required recovery capability** or violating valid record-retention conditions.

Suppose a customer requests deletion of information from a retail application. The source record is validly deleted, yet the night before, the database was backed up. A month later, operations restores from the old backup to recover from an incident. If the system opens service immediately after restore without **reapplying current deletion decisions and restrictions**, the deleted profile may reappear. Conversely, deleting an **entire** backup set immediately because of one customer could destroy many records that must be retained or eliminate disaster recovery capability.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Data deletion** chapter, the **Delete backup** lesson connects deletion decisions with **inventory, sensitivity classification, data minimization, retention purposes, masking, retention, access control, copies, test data, logs, and deletion effectiveness across the full lifecycle**. The lesson centers on one principle: **you cannot prove data has been deleted if you do not know which copies remain and by what paths they can be restored or read**.

> **Core principle:** Separate three questions: **(1) is the backup eligible for destruction; (2) how can and should a specific record inside the backup be handled; (3) if the backup is still kept, does restore ensure current deletion decisions are not reversed?** Each answer requires concrete policy, an owner, evidence, and execution status. Never equate "scheduled for deletion," "no longer accessible," "current version deleted," and "all readable copies destroyed."

## 1. Why Are Backups a Special Scope for Data Deletion?

Backups are created to preserve past state, so they can **carry data from prior to an update or deletion**. Fulfilling backup recovery goals can conflict with wanting to remove data from everywhere immediately. Proper design must govern both requirements rather than assuming one side always wins.

| Backup Characteristic | Consequence for Deletion |
| --- | --- |
| **Point-in-time copy** | May contain data deleted at source after capture time. |
| **Packages many records together** | Deleting one individual does not mean deleting a file without impacting others. |
| **Full + incremental chain** | Deleting part of a chain can invalidate multiple restore points. |
| **Immutable/WORM** | May prohibit physical modification/deletion before lock expiry; requires access limits and approved lifecycle. |
| **Cross-region/cross-account copies** | Deleting in the primary repository does not auto-delete off-site/DR copies. |
| **Object versioning and replication** | Involves noncurrent versions, delete markers, delayed replication, unsynced copies. |
| **TDE or envelope encryption** | Ciphertext remains readable if keys/grants persist; destroying wrong-scope keys breaks valid data. |
| **Separate retention and legal holds** | Backups may have different retention obligations/restrictions than live data. |
| **Restore into isolated environments** | Deleted records can return if decisions are not reapplied before serving. |

**Backups are not a governance-exempt zone.** Every policy must state retention reasons, durations/triggers, authorized restorers, existing copies, and handling once retention expires. At the same time, never assume one fixed legal obligation or deletion deadline applies universally across all jurisdictions and data types.

## 2. Distinguishing Deleting a Backup from Deleting Data Inside a Backup

| Concept | Target Affected | Actual Impact |
| --- | --- | --- |
| **Delete backup set** | A defined full/differential/incremental set | May lose one or more restore points; dependencies must be checked. |
| **Expire backup** | Access/lifecycle deadline of the backup | Marks eligible for disposition; does not prove bytes were erased. |
| **Physical deletion** | File/object/volume/version in a repository | Removes specific storage artifact per platform capability; other copies may exist. |
| **Logical deletion / tombstone** | Metadata marking record deleted or unservable | Helps block resurrection on restore; data may remain in old backups. |
| **Selective record removal** | Specific record inside a backup | May be unsupported by backup format; check reconstruct/rebase feasibility. |
| **Crypto-erasure** | Irreplaceable key required to decrypt data | Can make ciphertext unreadable under assumptions; does not handle plaintext or other key copies. |
| **Revoke restore/read permission** | Principal, role, KMS grant, or link | Reduces future reads; does not destroy bytes or decrypted copies. |
| **Backup rotation/aging out** | Retention-scheduled storage set | Handled cyclically, depending on copies and hold state. |
| **Reapply deletion after restore** | Data recovered from an earlier point in time | Prevents deleted records from reappearing in active environments. |

For example, an object store supporting versioning can create a **delete marker** when deleting an object name: the current version disappears from ordinary listings, yet **noncurrent versions may remain and be accessible by version ID**. Thus, "Delete API returned success" is insufficient to prove all versions were handled.

## 3. Threat Model: How Can Backup Data Be Exposed?

A Delete backup program must protect **confidentiality, integrity, availability**, and data processing boundaries simultaneously.

| Scenario | Risk | What Must Be Assessed |
| --- | --- | --- |
| Backup repository read access leaked | Files contain bulk raw data | IAM, KMS, object ACLs, storage regions, key ownership. |
| Operator restores into test | Production data returns to weakly protected environment | Restore approval, isolation, masking/synthetic data, log hygiene. |
| Expired snapshot not deleted | Over-retained data, untracked copies outside inventory | Catalog, retention eligibility, cleanup reconciliation. |
| Deleted record gets restored | Violates active deletion decision or processing restriction | Deletion ledger, tombstones, and restore gate. |
| Attacker mass-deletes backups | Loss of recovery, worsening ransomware impact | Separation of duties, appropriate immutability, protected recovery. |
| Operator deletes wrong incremental chain | Unable to recover to required timestamps | Backup dependency graph and restore testing. |
| Destroying shared KEK to delete one record | Breaks readability of data required to be retained | Key-scope inventory, hold/retention dependencies. |
| Backup copied to partner/other region | Primary delete misses out-of-scope copies | Copy lineage, recipient contracts, regional inventory. |
| Restore contains old credentials | Restores revoked roles/secrets | Secret rotation, ACL/label/decision reconciliation. |

**"Nobody has permission to view backups"** is not proof of deletion; administrative privileges can change, key material may persist, and restore services can produce plaintext. Conversely, **deleting backups prematurely** creates severe risk when an incident requires recovery.

## 4. Mandatory Data Inventory for Backup Deletion

You cannot confirm deletion scope if the backup list consists solely of filenames and creation dates. You need a catalog linking **source assets, record classes, versions, storage locations, keys, retention, and recoverability**.

### Recommended Catalog Attributes

- **backupSetRef/backupArtifactRef:** stable identifiers for the set and each artifact.
- **sourceSystemRef/sourceDatasetRef:** SoR, database, bucket, tenant, or service that produced it.
- **backupType:** full, differential, incremental, log backup, snapshot, PITR segment, archive.
- **createdAt, coverageStart, coverageEnd:** creation time and data/restore-point coverage window.
- **chainDependencies:** parent/base backup, transaction log range, required restore order.
- **storageLocationRef/region/account:** primary, DR, off-site, vendor, or cold tier.
- **objectGeneration/version:** physical copies that may need independent handling.
- **encryptionKeyRef/keyVersion/cryptoScope:** key types and dependent objects.
- **classification/recordClass:** sensitivity level, record types, and corresponding constraints.
- **retentionPolicyRef/eligibleAfter:** rule and timestamp when disposal can be evaluated.
- **legalHoldRefs/exceptionRefs:** active restrictions, issuer, and review timing.
- **restoreCapabilityState:** what points can be restored, latest recovery test.
- **copyLineageRef:** replicated, exported, downloaded, vendored, or offline media copies.
- **custodian/owner/approvalRefs:** accountability and decisions.
- **deletionState/evidenceRef:** per-location outcome, not just "requested."

**Backup catalogs may also contain personally linkable info or secrets in paths**. Use opaque references, least privilege, and separate retention; never put plaintext into catalogs to aid search.

## 5. Distinguishing Backups, Replication, Archives, and Exports

| Copy Type | Primary Purpose | Deletion Considerations |
| --- | --- | --- |
| **Backup** | Recovery from failure or data loss | Restore points, retention, chains, immutability. |
| **Replica/DR mirror** | High availability / rapid recovery | Replication may or may not propagate deletes depending on design; verify. |
| **Archive** | Retaining infrequently accessed records per recordkeeping | May carry distinct retention obligations, usually not treated as short-term backups. |
| **Export CSV/SQL dump** | Transferring/importing data for tasks | Often plaintext and unmanaged by backup schedulers. |
| **Snapshot** | Point-in-time capture of volume/object/DB | Copy-on-write and reference sharing affect when bytes are freed. |
| **Object noncurrent version** | Object version history | Deleting object name may leave prior versions untouched. |
| **Log/PITR segment** | Transaction/time-chain recovery | May retain deleted values until overwritten; depends on recovery window. |
| **Test fixture/QA restore** | Testing | Not an official backup, yet still a copy requiring deletion/governance. |

A **SQL dump file downloaded to a laptop** may fall outside the system's backup catalog. Therefore, **copy lineage must include exports, test restores, incident artifacts, and side channels**, not solely jobs created by backup software.

### System of Record Remains the Authoritative Source of Deletion Decisions

If a record in the SoR reached end of purpose or has a valid deletion request, resolve **record class, trigger, holds, and authoritative decision** at the SoR. Backups must never create an implicit decision that "customer data may remain saved" merely because they hold an older snapshot.

## 6. Retention Policy: Eligibility Is Not Immediate Deletion

A scheduled expired backup may become **eligible to enter the deletion workflow**, yet still require checks on dependencies, restore objectives, holds, or copies.

| Condition | Verification Question |
| --- | --- |
| **Purpose** | Does the backup still serve approved recovery/recordkeeping? |
| **Retention trigger** | Measured from creation, business event, or specific milestone? |
| **Retention schedule** | When is the backup eligible for deletion review; which policy version? |
| **Legal/regulatory hold** | Does a valid hold block disposition for relevant scope? |
| **Disaster recovery objectives** | Does deleting the backup break active recovery requirements? |
| **Chain dependencies** | Is the backup still a required base for other restore points? |
| **Alternate copies** | Do other regions, accounts, media, vendors, or versions exist? |
| **Exceptions** | Is there a special retention decision with owner/expiry/review? |
| **Deletion method** | Does the platform support physical deletion, lifecycle expiration, or archive only? |
| **Evidence** | How is final state verified on each actual copy? |

**Retention is not merely a TTL configured in an object store.** Object TTLs often count from object creation, whereas record-class triggers may count from case completion or obligation end. Map timestamps accurately from authoritative rules rather than resetting retention clocks whenever backups are copied elsewhere.

### Pre-Decision Check Example

~~~text
backupSet = support-db-full-2026-10-01
scheduledEligibility = 2026-11-01
hasActiveHold = true
requiredByUnexpiredIncrementalChain = false

Result:
  eligible by schedule: yes
  permitted to delete now: no
  reasonCode: ACTIVE_HOLD
  nextAction: review hold scope and owner
~~~

Never bypass a hold arbitrarily to "meet deletion deadlines." Equally, reject vague holds lacking owners or review processes that cause copies to persist forever.

## 7. Legal Holds and Retention Obligations Must Be Verified by Scope

A **legal hold** is a constraint preserving data within a specific scope/circumstance. Never assume all data in an entire backup must be retained forever just because one case is held; conversely, never delete a copy containing data under a valid hold without assessing impact.

### Decision Matrix

| State | Approach |
| --- | --- |
| No hold, retention expired, no dependencies | Candidate for deletion per workflow. |
| Hold applies to specific records in shared backup | Assess separation feasibility, backup scope, and safe preservation; never delete blindly. |
| Hold applies to entire backup set | Block physical deletion until authorized decision. |
| Hold expired | Re-evaluate retention/dependencies; do not default to permanent retention. |
| Source record validly deleted while backup holds another item | Restrict access/use; reconcile deletion request with retention obligation per authority. |
| Unclear "hold" notice lacking clear source | Do not treat as immutable approval; verify authority and handle UNKNOWN per process. |

**Architectural lesson:** retention/holds are **data handling rules** requiring provenance, scope, approval, and audit. They are not an arbitrary flag any API user can toggle to disable all deletion.

## 8. Full, Incremental, Differential, and Transaction-Log Backups

### Distinguishing Dependency Mechanisms

| Type | Practical Meaning | Impact If Deleted |
| --- | --- | --- |
| **Full backup** | Base copy for one or more chains | Deletion can invalidate all dependent restore points. |
| **Differential backup** | Changes relative to full base per product | Typically requires corresponding full base to restore. |
| **Incremental backup** | Changes relative to previous backup/reference state | May require every link; missing one breaks the chain. |
| **Transaction/WAL log backup** | Log sequence for PITR | May lose ability to recover across a time range. |
| **Synthetic full/merged backup** | Reconstructed set from blocks or old backups | Must verify validity before deleting originals. |
| **Block-based snapshot** | Blocks shared/copy-on-write | Deleting a snapshot may not free all blocks or may alter reference graphs. |

### Dependency Diagram

~~~mermaid
flowchart LR
    F0["Full backup F0"] --> I1["Incremental I1"]
    I1 --> I2["Incremental I2"]
    I2 --> I3["Incremental I3"]
    F0 --> D2["Differential D2"]
    D2 --> R2["Restore point R2"]
    I3 --> R3["Restore point R3"]
    F0 --> R1["Restore point R1"]
~~~

This is a conceptual example; specific backup algorithms vary. If `I2` is deleted while `R3` requires `I2`, **`R3` may become unrecoverable**. If `F0` is deleted while both `I3` and `D2` depend on `F0`, multiple restore points are invalidated.

**Do not delete individual files simply because they are older than N days** if the backup chain still requires them. Use the backup tool's dependency graph and **restore tests** as required, rather than only checking that a delete operation returned a success code.

## 9. Deleting a Backup Set vs. Selective Record Deletion

### Deleting an Entire Backup Set

Appropriate when the entire set has passed its purpose/retention, is free of holds, and has no dependencies impacting recovery. The job can delete **each artifact, object version, replica, or media** per manifest.

### Deleting a Single Individual/Record Inside a Backup

Usually harder because backups are packaged and compressed; one person's data may span multiple pages, transaction logs, indexes, versions, and derived copies. **Not every backup engine supports selectively deleting one record while preserving recoverability.**

Options to evaluate:

1. **Avoid creating excess raw copies from the start:** minimize collection and retention to reduce data entering backups.
2. **Natively supported selective purge:** if the engine has a proven mechanism, verify integrity and recoverability.
3. **Rebuild/sanitize backup:** restore in isolation, apply approved deletions/masking, create replacement backup, verify, and then consider disposing of the old one; high cost and risk.
4. **Retention aging out:** retain old copies within short backup windows, isolate permissions, and auto-expire when permitted; avoid direct serving use.
5. **Appropriately narrow cryptographic erasure:** only when dedicated key dependencies exist and no alternate copies/plaintext remain; never treat as the default solution.
6. **Restore-time deletion reapplication:** prevent deleted records from reappearing when old backups must persist for recovery.

**Never patch binary backup files with regex or raw SQL DELETE** assuming checksums and recovery chains remain valid. Use vendor/format-supported methods, testing, and safeguards against harming other records.

## 10. Data Deletion Ledger, Tombstones, and Suppression Rules

When live data is validly deleted while old backups remain retained, the system must **know which deletion decisions must be reapplied upon restore**. A **deletion ledger** or versioned/timestamped scoped deletion events can serve this role; they must be governed so they do not become an overly broad new personal profile store.

### Attributes Worth Recording

| Attribute | Why Needed |
| --- | --- |
| **deletionRequestRef** | References the verified request/decision. |
| **subjectScopeRef / recordRefs** | Scope of assets to process; prefer opaque IDs and minimization principles. |
| **dataCategory / recordClass** | Decisions may differ between contact data and transaction records. |
| **decisionRef + policyVersion** | Processing basis, authority, and rule at approval time. |
| **effectiveAt / sourceRevision** | Reconciles old backup state with post-snapshot changes. |
| **action / purpose restrictions** | Delete, restrict-use, suppress, anonymize, or time-bound retain per obligation. |
| **exception/hold refs** | Which decisions are excluded or validly deferred. |
| **copyLineageRef** | Which copies/recipients must be handled or evaluated. |
| **propagationState** | Enforcement status at each target. |
| **evidenceRefs** | Execution and verification proof. |

### Illustrative Event

~~~json
{
  "deletionDecisionRef": "dd-opaque-208",
  "subjectScopeRef": "subject-opaque-17",
  "recordClassRef": "SUPPORT_CONTACT_DETAIL",
  "sourceSystemRef": "support-service",
  "sourceRevision": 53,
  "effectiveAt": "2026-11-30T08:00:00Z",
  "decision": "DELETE_WHEN_ELIGIBLE",
  "policyRef": "CONTACT_DISPOSITION@3.0",
  "legalHoldScopeRef": null,
  "lineageRef": "support-contact-copies",
  "restoreReapplyRequired": true
}
~~~

**The ledger is personally linkable data.** Do not record names, emails, or phone numbers merely for easy search. Ledgers need separate access controls, retention, and integrity mechanisms; **do not delete the ledger so early that anti-resurrection protection fails**, yet do not keep it indefinitely once valid need/conditions expire.

### Tombstones Are Not Physical Byte Erasure

A **tombstone** can mark a record deleted or unservable. It informs queries/replication/restores of state, yet **old backups may still hold old plaintext**. Never report "backup physical deletion = PASS" based solely on a tombstone's existence.

## 11. Restore Reconciliation: Preventing Resurrection of Deleted Data

When restoring from an older snapshot, restore **current business correctness**, not merely the database's physical integrity at backup time.

### Safe Workflow

~~~mermaid
flowchart TD
    A["Recovery request + approval"] --> B["Restore backup to isolated environment"]
    B --> C["Verify integrity, key access and backup chain"]
    C --> D["Load trusted deletion/hold/correction ledger"]
    D --> E["Compare snapshot cutoff against current decisions"]
    E --> F["Reapply eligible deletions + restrictions"]
    F --> G["Reapply ACLs, labels, secrets, account state"]
    G --> H["Reconcile derived copies, indexes, caches, queues"]
    H --> I["Test absence/authorization + data quality"]
    I --> J{"Recovery gate PASS?"}
    J -->|No| K["Keep isolated; investigate without production serving"]
    J -->|Yes| L["Promote approved recovered state"]
    L --> M["Audit recovery evidence + resume controlled processing"]
~~~

### Special Restore Scenarios

- **Deleted after snapshot:** record may reappear in backup; deletion decision must be applied.
- **Created after snapshot:** data may be missing from backup; recovery requires dedicated business procedures rather than fabricating missing records.
- **Permissions revoked after snapshot:** restore can bring back old roles/tokens/grants; apply current IAM/credentials.
- **Label upgraded after snapshot:** do not serve data under the old label.
- **Legal hold placed after snapshot:** do not delete held records during reconciliation.
- **Schema changes:** policy/ledger needs version mapping to apply to older data.
- **Copies outside the DB:** search indexes, CDNs, Redis caches, exports, analytics, and vendor storage may need independent handling.

**A technically successful restore is insufficient to go live in production.** Release gates must verify active **deletions, corrections, access, purposes, classification, and retention**.

## 12. Immutable Backups, WORM, and Object Locks

**Immutability** helps protect backups against ransomware or malicious deletion, yet can prevent physical deletion prior to deadline. Identify exact modes and administrative permissions of your storage product.

| Mechanism | What Must Be Assessed |
| --- | --- |
| **Time-bound immutability** | Objects cannot be modified/deleted before policy/storage-enforced date; afterward requires lifecycle disposition. |
| **WORM** | Write once/read many; modification/deletion constrained by retention mode. |
| **Object lock/retention** | Is retention version-level, and which special permissions can alter dates? |
| **Governance-like mode** | Certain privileged permissions may bypass, depending on product; review separation of duties. |
| **Compliance-like mode** | May forbid shortening retention early; do not build workflows relying on early deletion if prohibited. |
| **Separate legal hold** | Can operate independently of retention date and be lifted only by authorized roles. |
| **Air-gapped/offline media** | Cannot immediately delete individual records; requires inventory/rotation/certified physical disposal. |

**Do not try to bypass immutability or legal holds** just to close a deletion ticket. If per-record deletion is currently impossible, manage limitations: restrict access, prohibit routine business use of backups, apply deletions on restore, and prove expiration dates/disposition paths.

### Distinguishing Technical Constraints from Legal Constraints

A system may be unable to delete due to **storage lock configuration**, rather than a legal mandate to retain. Report the true reason. If retention was configured too long, update **policy for new backups** per approved decisions; never promise that previously locked objects can vanish immediately.

## 13. Backup Encryption and Crypto-Erasure: Conditions, Risks, and Limits

Encrypting backups reduces risk if someone obtains raw bytes without keys. **Crypto-erasure** can render encrypted data undecryptable by destroying the **sole key material still required** within a properly designed scope, but does not prove all copies of the data have become inaccessible.

### Checks Before Proposing Key Destruction

1. Which ciphertexts depend on this KEK/DEK?
2. Do **other backups or other wrapped DEKs** exist for the same plaintext?
3. Do **plaintext dumps, file exports, restore copies, caches, or vendor copies** exist outside that encryption?
4. Do **key backups, replicated KMS keys, HSM recovery material, or grants/credentials** remain unhandled?
5. Is the key still needed for records under legal holds or retention obligations?
6. Is key destruction genuinely **irreversible** per product and lifecycle state, or merely scheduled disabling?
7. Does the backup chain lose recoverability for other data if the key is lost?
8. What evidence proves relevant parties can no longer decrypt within the stated scope?

### Dangerous Example with Shared Keys

~~~text
KEK-1 protects DEKs of:
  backup-A: contains contact record eligible for deletion
  backup-B: needed to recover active orders
  backup-C: under scoped legal hold

Destroying KEK-1 just to delete contact record in backup-A:
  can render both B and C unrecoverable.

Do not treat "destroying a key" as a per-record operation
when the key scope exceeds the record and multiple copies depend on it.
~~~

**Deleting a KEK and rewrapping DEKs does not mean deleting the DEK.** If DEKs/plaintext were ever extracted or alternate wrapped keys exist, ciphertext may still be decrypted elsewhere. Distinguish **revocation, disable, rotate, rewrap, and destroy**, assessing each action's impact on data and recoverability.

## 14. Backup Sharing with Vendors, Off-Site, and Multi-Region

Backups may exist in multiple places: primary cloud regions, DR regions, vendor-managed vaults, cross-account object storage, offline tapes, forensic copies, and test restores. **A Delete API in one location does not automatically propagate to all copies.**

| Target | Challenge | Control |
| --- | --- | --- |
| **DR replica region** | Replication lag, differing rules, or region-specific retention | Copy registry, replication status, per-target deletion verification. |
| **Cross-account backup vault** | Key grants, IAM, and owners differ from production | Per-account inventory, allowlisted actions, scoped approvals. |
| **Third-party backup vendor** | No direct access to verify bytes | Contracts, attestations, lifecycle evidence, and exception management. |
| **Offline media/tape** | Slow access, hard-to-reconcile catalogs/versions | Media inventory, scheduled secure disposal, custody evidence. |
| **Forensic/incident copy** | May be retained under a separate purpose/scope | Incident/hold owner, retention limit, and separate access. |
| **Dev/test restore** | Raw backup becomes live database | Isolation, synthetic/masking, never grant access to production secrets. |
| **Local administrator export** | Absent from backup software | Egress reviews, restrictions, and copy lineage. |

**A backup transferred to a third party can still be protected data** if decryptable or personally linkable. Encryption, NDAs, and trusted providers do not replace **data minimization, retention, recipient scoping, and deletion/revocation rights when eligible**.

### Cross-Region and Residency

Never assume backups can be copied to any geographic region solely for DR. Data owners must evaluate **purpose, storage region, applicable requirements, access controls, key custody, and deletion paths** across every region/recipient. Do not invent universal legal timeframes; put jurisdiction/record-class obligations into an approved registry.

## 15. Deletion States: More Accurate Than a Boolean `deleted=true`

| State | Meaning | What Can Be Claimed? |
| --- | --- | --- |
| **DISCOVERED** | Artifact and location identified | Existence known; deletion not yet assessed. |
| **NOT_ELIGIBLE** | Active retention/hold/dependency | Not deleted. |
| **ELIGIBLE_FOR_REVIEW** | Preliminary criteria met | Not approved; no bytes deleted. |
| **APPROVED_FOR_DELETE** | Scope and method approved by authority | Not yet executed. |
| **DELETION_SCHEDULED** | Job/lifecycle rule created | Outcome unverified. |
| **DELETE_REQUEST_SENT** | API/action invoked | Does not prove replicas/versions gone. |
| **PENDING_LOCK_EXPIRY** | Immutable/WORM blocks immediate physical deletion | Restrict access and track schedule. |
| **PARTIAL_DELETE** | Some artifacts/copies handled | Do not report full completion. |
| **PHYSICALLY_DELETED_VERIFIED** | Artifact verified absent per appropriate semantics | Claim strictly within clear scope/checkpoint. |
| **CRYPTO_ERASE_VERIFIED** | Scoped key material handled and verified under assumptions | Does not prove plaintext/other copies vanished. |
| **RESTORE_SUPPRESSED** | Old data blocked from serving after restore | Physical backup may still exist. |
| **EXCEPTION_OR_HOLD** | Valid reason not deleted with accountable owner | Needs expiry/review; no baseless indefinite hold. |
| **CLOSED_WITH_LIMITATIONS** | Feasible scope handled; limits transparently declared | Do not claim all physical copies erased. |

**States must attach to specific artifacts, copies, versions, and verification methods**, not a single row "customer deleted = true." Operators need to know **what was deleted, what was not, why, and what comes next**.

## 16. State Machine Managing Backup Deletion Lifecycles

A backup deletion job should pass through auditable states rather than letting a scheduler call a Delete API and record "SUCCESS."

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> BLOCKED_HOLD: Active hold
    ELIGIBILITY_CHECK --> BLOCKED_DEPENDENCY: Required by restore chain
    ELIGIBILITY_CHECK --> BLOCKED_RETENTION: Not yet eligible
    ELIGIBILITY_CHECK --> APPROVAL_PENDING: Eligible candidate
    BLOCKED_HOLD --> ELIGIBILITY_CHECK: Authorized hold release
    BLOCKED_DEPENDENCY --> ELIGIBILITY_CHECK: Dependency resolved
    BLOCKED_RETENTION --> ELIGIBILITY_CHECK: Eligibility trigger
    APPROVAL_PENDING --> APPROVED: Scoped approval
    APPROVAL_PENDING --> REJECTED: Incomplete or unsafe request
    APPROVED --> EXECUTING
    EXECUTING --> VERIFYING: All requested actions returned
    EXECUTING --> PARTIAL_FAILURE: Some copies failed
    PARTIAL_FAILURE --> EXECUTING: Retry after remediation
    VERIFYING --> VERIFIED: Evidence matches scoped manifest
    VERIFYING --> PARTIAL_FAILURE: Residual accessible artifact
    VERIFIED --> CLOSED: Restore coverage and report updated
    REJECTED --> [*]
    CLOSED --> [*]
~~~

BLOCKED states must carry **reasonCode, owner, next-review trigger, and next review timestamp**, rather than dropping out of queues or being marked COMPLETED. Once a copy is physically deleted, deletion cannot be "rolled back" by flipping a state; recovery is only possible if another valid copy exists.

### Separating Request-Level and Artifact-Level Statuses

A request covering 10 copies across 3 regions might have **8 VERIFIED, 1 PENDING_LOCK_EXPIRY, and 1 RETRY_REQUIRED**. The request-level outcome is **PARTIAL**, not completed=8/10 closed without recording exceptions. Define completion explicitly against approved scope and documented technical/legal limits.

## 17. Safe Backup Deletion Runbook: 10 Steps

The following workflow is an **operational template**, not a command to execute directly in production. Every step must align with the organization's confirmed backup platform, permissions, and retention.

1. **Receive justified request:** `deletionRequestRef`, target data/backup set, owner, reason, purpose, and applicable rules.
2. **Resolve scope:** identify backup sets, file/object versions, logs, differential/incremental parents, snapshots, replicas, vendors, and offline media.
3. **Check authorization and eligibility:** retention triggers, legal holds, exceptions, record classes, jurisdictions/contracts if applicable.
4. **Check recoverability:** dependency graph, recovery objectives, which restore points will be lost, valid alternative recovery points.
5. **Plan method:** physical delete, lifecycle expiration, vendor disposition, reviewed crypto-erasure, or defer until lock expiry.
6. **Approve within scope:** separate requester/decider/executor where needed; never assume backup operators may shorten retention unilaterally.
7. **Restrict access prior to execution:** block reading/exporting out-of-purpose backups once justified; isolate temporarily if deletion is deferred.
8. **Execute per manifest:** invoke official APIs or workflows for exact artifacts/versions; handle retries/idempotency and error states.
9. **Verify and reconcile:** list/get/version inventory per product semantics; verify remaining copies, key dependencies, restore catalogs, and recovery chains.
10. **Close with evidence:** record outcomes, limits, exceptions, owners, next actions; update data map and retention metrics.

### Segregated Plan Example

~~~text
deletionRequestRef = bdel-opaque-41
requestedOperation  = DELETE_EXPIRED_BACKUP_SET
backupSetRef        = support-full-2026-09
scope               = primary + DR + noncurrent versions

preflight:
  holdState          = NONE_CONFIRMED
  retentionEligible  = TRUE
  dependencyCheck    = PASS
  recoveryImpact     = APPROVED
  copyInventory      = COMPLETE_FOR_REQUEST_SCOPE

authorization:
  dataOwner          = APPROVED
  recoveryOwner      = APPROVED
  securityReview     = APPROVED

execution:
  primary            = VERIFIED_DELETED
  DR                = PENDING_PROVIDER_CONFIRMATION
  offlineMedia       = NOT_APPLICABLE

overall:
  status             = PARTIAL
  nextAction         = VERIFY_DR_COPY
~~~

Never record fake PASS statuses. Only transition statuses based on authoritative sources or executed verification checks.

## 18. Preflight: Identifying Dependencies Before a Destructive Action

**Backup deletion can cause irreversible data loss.** Before execution, know whether the backup remains a link in any required recovery chain.

| Check | Minimal Evidence |
| --- | --- |
| **Target identity** | `BackupSetRef`, `artifactRef`, version, region/account, checksum/manifest if present. |
| **Storage coverage** | List of physical/logical locations and external copies per inventory. |
| **Retention eligibility** | Rule, trigger, effective date, owner, and policy version. |
| **Hold/exceptions** | Current status from authoritative registry. |
| **Backup chain graph** | Parent/base, log ranges, synthetic fulls, required descendants. |
| **Available restore points** | Remaining recovery points after deletion, scope, and timeframes. |
| **RPO/RTO impact** | Do recovery point/recovery time objectives still hold if required? |
| **Recovery test evidence** | Latest verified test, matching restore version/key scope. |
| **Key dependencies** | Which artifacts need which KEKs/DEKs and key versions. |
| **Downstream data decisions** | Deletes/corrections/suppressions/holds to reapply after restore. |
| **Responsible approvers** | Data, recovery ops, security, or legal per policy. |
| **Fallback/exception handling** | What happens if a copy cannot delete now or verification fails? |

### Do Not Use Backup Quotas as the Sole Reason

Running low on capacity does not authorize deleting backups under obligation or serving recovery objectives. Consider **reducing frequency, tiering lifecycle appropriately, adjusting retention for new backups, eliminating excess source data**, or adding capacity via governance decisions.

## 19. Copy Lineage and Cross-Region Reconciliation

Reliable backup deletion requires a **copy graph**; a single artifact can have multiple destinations and lifecycles.

~~~mermaid
flowchart TD
    S["Support database SoR"] --> F["Full backup F0"]
    S --> W["WAL/PITR segments"]
    F --> V["Primary vault artifact + versions"]
    F --> R["DR region copy"]
    F --> O["Offline tape/media"]
    F --> T["Isolated test restore"]
    V --> A["Archive tier"]
    R --> VR["DR noncurrent versions"]
    T --> E["QA exports / temp / logs"]
    W --> P["PITR restore points"]
    F -.->|KMS key dependency| K["Backup encryption keyRef"]
    R -.->|Key dependency| K
~~~

### How to Reconcile

1. Obtain the **source manifest** of the backup set and parent–child chain.
2. List **primary + DR + archive + versioned objects** with appropriate read-only permissions.
3. Cross-check inventory against **replication jobs, lifecycle rules, restore/test records, media catalogs, and vendor attestations**.
4. Match by **artifact/version IDs**, not merely filename.
5. Inspect **dangling copies**: files outside backup sets, temp files, manual SQL dumps.
6. Upon deletion, record results **per locator** and verification type.
7. Repeat reconciliation or wait for provider convergence per service behavior where needed.

**Object listings and catalogs may be eventually consistent or miss out-of-band copies** depending on platform. State evidence certainty accurately and re-verify as needed, never treating one empty listing as proof that data across the whole organization is gone.

## 20. Policy-as-Data for Backup Deletion

The YAML below is a **governance template**, not a valid ready-to-run config for any cloud provider or backup engine. Values and states depend on authoritative registry approvals/updates.

~~~yaml
backupDeletionPolicy:
  policyId: BACKUP_DISPOSITION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  dataGovernanceOwnerRole: data_protection_owner
  recoveryOwnerRole: disaster_recovery_owner
  securityReviewerRole: security_engineering
  legalHoldRegistryRef: APPROVED_HOLD_REGISTRY
  retentionRegistryRef: APPROVED_RETENTION_POLICIES
  sourceClassificationRegistryRef: DATA_LABELS@2.0

  scope:
    sourceSystemRefs: [support-service, order-service]
    requireBackupSetAndArtifactRefs: true
    includeVersionedObjects: true
    includeCrossRegionReplicas: true
    includeOffsiteAndVendorCopies: true
    includeSnapshotAndPitrDependencies: true
    requireCopyLineageEvidence: true

  eligibility:
    requireValidRecordClassAndPurpose: true
    requireRetentionTriggerReview: true
    denyOnActiveLegalHold: true
    denyOnUnresolvedException: true
    denyOnRequiredBackupDependency: true
    requireRemainingRestorePointCoverage: true
    unknownEligibilityAction: BLOCK_AND_REVIEW

  methods:
    - methodRef: PROVIDER_VERSION_AWARE_DELETE
      allowedWhen: ELIGIBLE_AND_APPROVED
      requirePhysicalVersionVerification: true
    - methodRef: PROVIDER_LIFECYCLE_EXPIRATION
      allowedWhen: ELIGIBLE_AND_APPROVED
      requireScheduledAndCompletedEvidence: true
    - methodRef: CRYPTO_ERASURE
      allowedWhen: STRICT_KEY_SCOPE_AND_COPY_DEPENDENCIES_VERIFIED
      requireKeyLifecycleAndHoldApproval: true
      prohibitForSharedKeyWithoutReview: true
    - methodRef: DEFER_UNTIL_IMMUTABILITY_EXPIRY
      allowedWhen: CURRENTLY_LOCKED
      requireAccessRestrictionAndNextReview: true

  authorization:
    requireDistinctDataAndRecoveryApproval: true
    deletionExecutorRoleRef: BACKUP_DISPOSITION_WORKLOAD
    prohibitDirectBroadAdministratorDelete: true
    requireChangeReference: true
    requireScopedResourceAndAction: true

  execution:
    idempotencyKeyScopeRef: REQUEST_ARTIFACT_VERSION
    denyUnknownObjectVersion: true
    prohibitSilentFallbackToKeyDestruction: true
    requirePerCopyOutcome: true
    requireReconciliationAfterAction: true
    requireSafeRetryAndErrorStates: true
    protectAuditFromRawPayload: true

  restoreSafety:
    restorationIsolationRequired: true
    deletionLedgerRef: TRUSTED_DATA_DISPOSITION_LEDGER
    correctionLedgerRef: TRUSTED_DATA_CORRECTION_LEDGER
    reapplyCurrentLabelsAndPermissions: true
    preventServiceBeforeReconciliation: true
    verifyDerivedIndexesAndCaches: true

  completion:
    requireCopyLevelVerification: true
    requireRemainingRecoverabilityReport: true
    prohibitCompletedWhenPartial: true
    supportClosedWithDocumentedLimitations: true

  reapprovalTriggers:
    - new_backup_type_or_dependency_chain
    - new_region_vendor_or_offline_media
    - new_data_category_or_sensitive_field
    - new_hold_or_retention_obligation
    - kms_key_scope_or_rotation_change
    - backup_object_lock_policy_change
    - restore_process_or_dr_objective_change
    - incident_confirming_residual_copy
~~~

**Policy YAML alone does not guarantee platform enforcement.** Test every API path, object version, role, key, immutability mode, and restore. If a backup has UNKNOWN classification or lacks an owner/retention, default to neither blind deletion nor broad access; verify per workflow.

## 21. SQL Catalog and Deletion Manifest Model

The PostgreSQL example below constructs only a **governance catalog** and contains no SQL for deleting real backups. Each artifact and physical copy has its own status; sensitive data should be represented via opaque references.

~~~sql
CREATE TABLE backup_artifact_catalog (
    backup_artifact_ref    text PRIMARY KEY,
    backup_set_ref         text NOT NULL,
    source_dataset_ref     text NOT NULL,
    backup_type            text NOT NULL,
    created_at             timestamptz NOT NULL,
    coverage_start         timestamptz,
    coverage_end           timestamptz,
    retention_policy_ref   text NOT NULL,
    eligible_after         timestamptz,
    classification_ref     text NOT NULL,
    key_ref                text,
    manifest_version       bigint NOT NULL
);

CREATE TABLE backup_dependency (
    backup_artifact_ref    text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    required_base_ref      text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    dependency_type        text NOT NULL,
    PRIMARY KEY (backup_artifact_ref, required_base_ref)
);

CREATE TABLE backup_physical_copy (
    copy_ref               text PRIMARY KEY,
    backup_artifact_ref    text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    storage_ref            text NOT NULL,
    region_ref             text NOT NULL,
    object_version_ref     text,
    retention_lock_state   text NOT NULL,
    hold_state             text NOT NULL,
    deletion_state         text NOT NULL,
    last_verified_at       timestamptz,
    evidence_ref           text
);

CREATE TABLE backup_deletion_request (
    deletion_request_ref   text PRIMARY KEY,
    backup_set_ref         text NOT NULL,
    policy_ref             text NOT NULL,
    decision_ref           text,
    request_state          text NOT NULL,
    requested_at           timestamptz NOT NULL
);
~~~

### Checking Candidates Without Yet Deciding Deletion

~~~sql
-- Identify artifacts due per catalog timestamps;
-- hold, dependency, and approval conditions must still be evaluated
-- via authoritative registries/workflows.
SELECT a.backup_artifact_ref,
       a.backup_set_ref,
       a.retention_policy_ref,
       count(c.copy_ref) AS known_copy_count
FROM backup_artifact_catalog AS a
LEFT JOIN backup_physical_copy AS c
  ON c.backup_artifact_ref = a.backup_artifact_ref
WHERE a.eligible_after IS NOT NULL
  AND a.eligible_after <= now()
GROUP BY a.backup_artifact_ref, a.backup_set_ref,
         a.retention_policy_ref;

-- Dependency report: which bases are still required.
SELECT d.required_base_ref,
       count(*) AS dependent_artifact_count
FROM backup_dependency AS d
GROUP BY d.required_base_ref;

-- Find artifacts with copies not yet verified deleted.
SELECT a.backup_set_ref,
       c.copy_ref,
       c.storage_ref,
       c.deletion_state,
       c.retention_lock_state
FROM backup_artifact_catalog AS a
JOIN backup_physical_copy AS c
  ON c.backup_artifact_ref = a.backup_artifact_ref
WHERE c.deletion_state <> 'PHYSICALLY_DELETED_VERIFIED';
~~~

**Note:** the last query returns copies not yet due or still active; its purpose is inventory, **not a delete list**. Nor does it prove the latest hold state. An internal table older than live cloud state is insufficient for irreversible decisions.

## 22. Pseudocode: Evaluating Eligibility Before Deleting Backups

~~~text
function evaluateBackupDeletion(request, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_BACKUP_DELETE", request.backupSetRef)

    policy = trustedPolicyRegistry.getActiveApprovedBackupDeletionPolicy()
    if policy is null:
        return BLOCKED("UNKNOWN_POLICY")

    artifacts = trustedBackupCatalog.resolveAllArtifactsAndDependencies(
        request.backupSetRef
    )
    copies = trustedCopyRegistry.resolveCurrentPhysicalCopies(artifacts)

    if artifacts.incomplete or copies.unknownLocationsExist:
        return BLOCKED("INCOMPLETE_COPY_INVENTORY")

    for artifact in artifacts:
        retention = trustedRetentionRegistry.evaluate(
            artifact.recordClasses,
            artifact.retentionPolicyRef,
            artifact.eligibilityTrigger
        )
        holds = trustedHoldRegistry.resolveActiveScopedHolds(artifact)

        if retention.unknown:
            return BLOCKED("RETENTION_UNKNOWN")
        if not retention.eligible:
            return BLOCKED("RETENTION_NOT_EXPIRED")
        if holds.anyActiveOrUnresolved:
            return BLOCKED("ACTIVE_OR_UNKNOWN_HOLD")

    impact = trustedRecoveryPlanner.simulateDeletionImpact(
        artifacts, copies, existingRecoveryObjectives
    )
    if impact.unapprovedDataLossOrBrokenRestorePoint:
        return BLOCKED("RECOVERY_DEPENDENCY")

    method = approvedMethodSelector.choosePerPhysicalCopy(
        copies, currentStorageLockStates, keyDependencies
    )
    if method.anyUnsupported:
        return REVIEW("METHOD_UNAVAILABLE_OR_LOCKED")

    plan = immutablePlanBuilder.create(
        requestRef = request.reference,
        artifactVersions = artifacts.exactVersions,
        copyLocations = copies.exactLocators,
        methodPerCopy = method,
        recoveryImpact = impact,
        policyVersion = policy.version
    )
    return PENDING_APPROVAL(plan)
~~~

**Pseudocode expresses check logic only; it performs no deletion.** If an artifact covers multiple sources/record classes with differing retention, policy must resolve the rule for the **actual artifact scope**, not simply pick the earliest date to delete. Registry sources must guard against stale data and include timestamps/versions.

## 23. Pseudocode: Scoped Execution, Idempotency, and Verification

~~~text
function executeApprovedBackupDeletion(planRef, executor):
    assertAuthorized(executor, "EXECUTE_BACKUP_DELETE", planRef)
    plan = trustedPlans.loadApprovedAndUnexpired(planRef)
    if not plan:
        return BLOCKED("PLAN_NOT_APPROVED")

    assertExactManifestStillMatchesProviderInventory(plan)
    assertNoNewHoldOrChangedRetentionDecision(plan)
    assertRecoveryDependenciesStillSafe(plan)
    assertApprovedExecutionIdentityIsScopedToPlan(executor, plan)

    outcomes = []
    for copy in plan.physicalCopies:
        key = stableIdempotencyRef(plan.reference, copy.ref, copy.version)

        if copy.currentLockState == "LOCKED":
            outcomes.add(PENDING_LOCK_EXPIRY(copy.ref))
            continue

        if copy.deletionMethod == "PHYSICAL_DELETE":
            response = trustedBackupProvider.deleteExactVersion(
                copy.storageRef, copy.artifactRef, copy.version,
                idempotencyRef = key
            )
            outcomes.add(verifyProviderDeletionState(
                copy, response, providerVersionSemantics
            ))
        else if copy.deletionMethod == "CRYPTO_ERASURE":
            outcomes.add(
                executeOnlySeparatelyApprovedKeyDisposition(copy)
            )
        else:
            outcomes.add(REVIEW("UNSUPPORTED_OR_CHANGED_METHOD"))

    trustedCatalog.recordAllPerCopyOutcomes(plan, outcomes)
    trustedCopyRegistry.reconcilePlanScopeWithProviders(plan)
    trustedRecoveryPlanner.revalidateRemainingRecoveryCoverage(plan)

    if not allRequiredCopiesVerified(outcomes):
        return PARTIAL_WITH_EXCEPTIONS(outcomes)
    if not allRequiredEvidenceComplete(plan):
        return VERIFYING("EVIDENCE_INCOMPLETE")
    return CLOSED_WITH_SCOPED_EVIDENCE(plan.reference)
~~~

### Why Recheck Immediately Before Execution?

Between approval and execution, **legal holds may be applied, new backups may depend on the artifact, restore objectives may change, or object versions may shift**. Never treat an old plan as an unlimited deletion pass. All live operations must target exact approved versions/locators.

### Idempotency Does Not Guarantee Every Delete Is Safe

Retrying the same request may be appropriate when supported by the provider, yet must avoid:

- Freeing an **object path reused** by a newer copy.
- Using `ALREADY_NOT_FOUND` to conclude **all versions/copies are deleted**.
- Repeating broad **key destruction** without matching approvals.
- Duplicating evidence or reporting success while DR replicas remain unverified.

## 24. Post-Restore Deletion Ledger: Illustrative Technical SQL

To stop restores from old backups from bringing back validly deleted data, maintain a scoped, time-effective ledger. After restoring into an isolated zone, a reconciliation step applies appropriate decisions.

~~~sql
-- Illustrative schema for record-level suppression;
-- contains no user names/emails/phones.
CREATE TABLE data_disposition_ledger (
    decision_ref          text PRIMARY KEY,
    subject_scope_ref     text NOT NULL,
    record_class_ref      text NOT NULL,
    target_resource_ref   text NOT NULL,
    effective_at          timestamptz NOT NULL,
    source_revision       bigint NOT NULL,
    decision_type         text NOT NULL,
    policy_ref            text NOT NULL,
    hold_exception_ref    text,
    approved_state        text NOT NULL
);

-- List decisions effective AFTER snapshot cutoff,
-- used solely as reconciliation input for the isolated restore zone.
SELECT decision_ref, target_resource_ref, decision_type,
       effective_at, source_revision, policy_ref
FROM data_disposition_ledger
WHERE effective_at > :restored_snapshot_cutoff
  AND approved_state = 'APPROVED';
~~~

### Why Not Run Arbitrary SQL DELETE Statements?

Decisions may be **DELETE, SUPPRESS_USE, RESTRICT_SHARE, APPLY_HOLD, CORRECT_VALUE, or RETAIN_WITH_LIMITED_ACCESS**. An indiscriminate `DELETE` by `targetResourceRef` could violate holds or erase an object holding other profiles. Use a **record-class rule-based decision interpreter**, applied idempotently with transactions/rollbacks where appropriate and verified afterward.

Additionally, **decisions effective prior to the cutoff must also be reconciled** if the backup missed expected states due to eventual consistency or pipeline lag; never rely solely on timestamps to skip data that should already have been removed before the snapshot.

## 25. Restore-Time Deletion: Blocking Old Copies from Becoming Active Data

A restore runbook should separate two phases:

**Technical phase:** verify backup integrity, keys, dependencies, transaction consistency, schema compatibility, and restore to an isolated zone.

**Governance phase:** apply current deletion/correction/label/access/retention decisions; verify permissions, tokens, secrets, indexes, search caches, event queues, and derived copies before serving users.

### Promotion Gate Pseudocode

~~~text
function promoteRestoredEnvironment(restored, recoveryRequest):
    assertRestoredEnvironmentIsIsolated(restored)
    assertAuthorizedRecoveryChange(recoveryRequest)

    snapshotTime = trustedBackupCatalog.getCoveragePoint(restored.backupRef)
    decisions = trustedLedger.getAllDecisionsRelevantToRestoredState(
        restored.sourceDatasetRef,
        snapshotTime,
        trustedCurrentStateRevision
    )

    for decision in decisions:
        if decision.isUnresolved:
            blockProductionPromotion("UNKNOWN_DECISION")
        if decision.hasLegalHoldConflict:
            escalateForAuthorizedResolution(decision)
        trustedReconciliation.applyByRecordClassAndPolicy(
            restored, decision
        )

    trustedAccessRegistry.reapplyCurrentPermissions(restored)
    trustedLabels.reapplyCurrentClassifications(restored)
    trustedSecrets.invalidateOldCredentials(restored)
    trustedDerivedStoreReconciler.rebuildOrInvalidateAsNeeded(restored)

    evidence = trustedVerifier.runRestoreSafetyChecks(restored)
    if not evidence.mandatoryChecksPass:
        blockProductionPromotion("RESTORE_POLICY_GATE_FAILED")
    return approveScopedPromotionWithEvidence(evidence)
~~~

### Decisions Must Live Outside the Restored Backup

If the deletion ledger sits only inside the **same old database backup**, restoring rolls back deletion decisions made after the snapshot. Keep the ledger or reconciliation feed in a **trusted, independent source suited to the recovery scenario**, with backups and integrity protection—never rely solely on the state just restored.

**Never run per-record deletion scripts directly against live serving production during recovery testing.** Use an isolated environment, testing schemas, hold scopes, idempotency, and observable results before opening traffic.

## 26. Deletion Semantics That Must Not Be Confused

### Object Storage Versioning

In versioned stores, deleting by key may create a **delete marker** or alter the current version. Noncurrent versions and replicated copies may remain. When eligible, perform **version-specific deletion** and inspect the **version inventory** per API, permissions, and product policy.

### Database Backups and Logical Dumps

Database `DROP TABLE` or `DELETE` rows do not change an **already-exported SQL dump**. Physical backups/transaction logs may retain old values; selective deletion may require engine support, backup reconstruction, or policy aging out. Never use `VACUUM` in the primary database as evidence that backups were deleted.

### Snapshots and Copy-on-Write

Deleting a snapshot may remove a block reference while bytes are **garbage-collected** later by storage backend mechanisms or shared with other snapshots. Distinguish "snapshot ID no longer accessible" from "media sanitized" per product assurances.

### Archive / Cold Storage Tiers

Objects transitioned to an archive tier are still **existing copies**, not deleted. Some tiers carry long retrieval times or early-deletion fees; policies must account for this without letting cost constraints bypass retention checks.

### SSDs, Tapes, and Physical Media Disposal

Logical file deletion does not mean every bit in flash cells was overwritten. **Media sanitization** may require dedicated mechanisms such as cryptographic erasure or secure disposal per device type. Never claim backup software guarantees NIST-level purge across every SSD/tape without product and procedural evidence.

### CDNs, Caches, and Temporary Restores

Even when backups are deleted, **test restores, export files, or cached previews** may remain. Those are separate copies with their own lifecycles and owners, untouched by backup retention jobs.

## 27. Backup Deletion in SaaS and Managed Services

When backups are managed by SaaS/DBaaS providers, organizations may **lack permissions to delete individual internal snapshots** or inspect every storage artifact in their infrastructure. Never report physical deletion when the provider only returns primary account/record deletion status.

### Questions to Clarify in Contracts/Design

- Backup retention window and how triggers are computed?
- Are selective deletion, account-level deletion, or backup-set hard deletion supported?
- Do backup logs, PITR, and replicated regions share the same schedule?
- Is there **logical deletion suppression on restore** or an equivalent commitment?
- Can tenants disable restores/accounts for deleted data?
- Who manages immutability and legal holds, and until when are they binding?
- When deleting data/accounts, what does the provider confirm and at what evidence tier?
- Do subprocessors/off-site copies, encryption, key custody, and separate deletion timelines exist?
- Is a **deletion attestation** available, and how are unsupported cases handled?
- Could service recovery expose deleted customer data in another tenant?

### Truthful Reporting Without Infrastructure Access

If only "backups will expire per retention schedule" is confirmed, status should be **SCHEDULED_FOR_EXPIRATION or PROVIDER_ATTESTED_SCOPE**, never upgraded to **PHYSICALLY_DELETED_VERIFIED** without basis. For an individual's request, clearly communicate technical/contractual limits and active protections rather than making unverifiable promises.

## 28. IAM, Separation of Duties, and Safety Against Destructive Deletion

Backup deletion is an **availability-sensitive** operation. An account permitted to delete all restore points and all KMS keys can turn an incident into permanent data loss.

| Role | Appropriate Permissions | Should Not Have by Default |
| --- | --- | --- |
| **Data owner** | Confirms purpose/record class, in-scope eligibility | Permission to invoke delete on entire vault. |
| **Retention/legal reviewer** | Confirms holds, exceptions, and applicable rules | Permission to bypass locks without additional approval. |
| **Recovery owner** | Evaluates chains, RPO/RTO, restore viability | Permission to read all raw personal data. |
| **Security reviewer** | Evaluates IAM/KMS, blast radius, auditable change | Unilateral permission to delete any data. |
| **Deletion executor** | Deletes exact approved artifacts/versions | Wildcard delete across account/region or broad KMS admin. |
| **Verifier** | Lists/describes/checks outcomes and scoped restore tests | Unnecessary production decryption/keys. |
| **Auditor** | Views manifests/evidence/exceptions | Raw backup contents or secrets. |

### Stronger Controls for Destructive Operations

- **Least privilege** scoped by vault, `backupSetRef`, object version, and action where supported.
- **Two-person approval / separation of duties** aligned with risk and organizational process.
- **Just-in-time credentials/grants** where feasible, time-bounded for execution.
- **Immutable/audit evidence** independent of the executor and target system.
- **Change windows, rate limits, blast-radius reviews**, alerts on abnormal deletion volume.
- **Protected recovery copies** per anti-ransomware requirements, inaccessible to routine production deletion jobs.
- **Dry-run/list-only** and exact manifest verification before execution.
- **Never log plaintext keys, signed restore URLs, or credentials** in tickets, logs, or approvals.

**A policy demanding both "auto-delete all backups on demand" and "nobody can delete backups during retention" can conflict.** Clarify precedence, scope, and approved handling rather than dropping a control under operational pressure.

## 29. Deletion Evidence: Verify Actions Instead of Trusting Success Flags

A backup file vanishing from an admin console does not prove all bytes, versions, replicas, and derivatives were handled. Evidence must **state exact verification scope and limits**.

| Evidence | What It Supports | What It Does Not Prove Alone |
| --- | --- | --- |
| **Provider delete response** | API accepted or processed request for specific locator | Replicas, versions, and bytes outside the API are gone. |
| **Version-aware list/describe** | Artifact/version absent at checked locator | Other backups, exports, or offline media may remain. |
| **Backup catalog reconciliation** | Inventory synced after action | Catalog completeness if shadow copies exist outside pipeline. |
| **Object lock/hold state** | Explains why immediate deletion was blocked | Processing after lock expiry. |
| **Key lifecycle attestation** | Key disabled/scheduled/destroyed per product | All plaintext/alternate DEKs are gone. |
| **Vendor deletion attestation** | Provider confirmed handling within committed scope | Right to verify individual storage blocks without extra proof. |
| **Restore test** | Recovery remains usable and/or deletions reapplied | Specific physical artifact vanished. |
| **Negative access check** | Identity unable to read/download at check time | Nobody previously downloaded or other keys/copies don't exist. |
| **Media disposal certificate** | Physical media disposed per stated procedure | Cloud/other replica copies covered. |
| **Audit log + approval** | Who decided/executed, version, and reason | Completeness of technical output. |

### Per-Copy Evidence Record

~~~json
{
  "deletionRequestRef": "bdel-opaque-41",
  "backupArtifactRef": "support-full-opaque-10",
  "copyRef": "dr-copy-opaque-2",
  "storageRef": "dr-vault-region-b",
  "objectVersionRef": "ver-opaque-18",
  "methodRef": "PROVIDER_VERSION_AWARE_DELETE",
  "executionState": "VERIFYING",
  "providerRequestRef": "provider-operation-opaque",
  "verificationState": "PENDING_CONFIRMATION",
  "verifiedAt": null,
  "retentionDecisionRef": "retention-eligibility-31",
  "holdDecisionRef": "no-active-hold-check-31",
  "recoveryImpactRef": "restore-coverage-check-31",
  "policyRef": "BACKUP_DISPOSITION_BASELINE@3.0"
}
~~~

A record with `executionState=VERIFYING` **is not fully deleted**. Change `verificationState` only upon receiving results from the corresponding source. `providerRequestRef` is an opaque reference, not a path carrying credentials or backup download tokens.

### Scope of Confirmation Statements

Instead of writing "all customer data deleted from the system," a report can state cleanly: **"Backup artifacts A and B in primary/DR were verified absent via authoritative versioned interfaces; archive C is locked until the defined date with restricted read access and restore-gate ledger enforcement; vendor copy D awaits attestation."** This phrasing is truthful, verifiable, and supports follow-up.

## 30. Backup Deletion and an Individual's Data Request

When receiving a deletion or restriction request, workflows typically begin with **authenticating the subject/request, data scope, and processing conditions**, then identifying sources, derived copies, and backups. Never jump straight to destroying vaults.

### Evaluation Process

1. **Authenticate request and authority** without collecting unnecessary extra verification data.
2. **Resolve record classes and purposes:** which data is handled, which must be retained under obligations or valid holds.
3. **Handle SoR and active serving data** per decision: delete, restrict, correct, anonymize, or retain conditionally.
4. **Locate accessible copies:** replicas, caches, exports, indexes, analytics, QA, vendors.
5. **Assess backup scope:** is selective removal supported; if not, how do retention/immutability/restore suppression apply?
6. **Reduce interim risk:** prohibit using backups for daily lookups; restrict restores/exports and decryption permissions.
7. **Prevent post-restore resurrection:** protect ledger outside snapshots; reapply decisions before opening service.
8. **Track lifecycle** of old backups until disposition is allowed, with evidence and exceptions.
9. **Communicate outcome per applicable rules:** distinguish live data handled, restricted backups, expected timelines, and verified vs. unverified scope.

**There is no single processing deadline valid across all laws, customers, and record classes.** Grounds, exceptions, and timelines require governance/legal owner confirmation per applicable rules. Engineering must not make unenforceable promises.

### When a Request Arrives Before the Next Backup

Minimize risk of appearing in new backups by handling source data or applying restrictions promptly after decision approval. However, copies already in current WAL/snapshots may remain until retention cycles complete; govern those separately.

## 31. Security Incidents, Ransomware, and Recovery Backup Retention

Backup deletion must balance **privacy minimization** and **resilience**. Ransomware actively targets backups; a system that deletes all copies whenever an application account requests it can severely amplify data loss risk.

### Pre-Delete Controls for Sensitive Operations

- Separate backup administration, restore, and retention/hold roles.
- Gate key destruction and deletion rights via independent policies and approvals.
- Keep protected recovery copies aligned with RPO/RTO and anti-tampering policies.
- Alert on anomalous deletion volume, object-lock disabling, or key policy changes.
- Define authorized emergency procedures during incidents; never use routine app/service accounts to bypass guardrails.
- Test restores periodically in isolation, **including deletion reconciliation**, not just checking that the DB starts.
- Never place test restores containing raw production data into weakly protected networks/roles.
- Reconcile recently restored backups and forensic exports.

### Distinguishing Deleted Content from Investigation Backups

A forensic copy created for an incident has its own purpose/owner/hold. That does not permit using it as test fixtures or product analytics. When the investigation/hold ends, assess retention and disposition of the forensic copy rather than leaving it forever in an incident bucket.

## 32. Monitoring and Effectiveness Metrics

| Metric | Meaning | Signal Requiring Investigation |
| --- | --- | --- |
| **Backup inventory completeness** | Share of backup sets/copies/versions with owners and locations | Off-site/media missing from catalog. |
| **Retention policy coverage** | Artifacts with valid rules/triggers | Orphan backups lacking an end state. |
| **Expired but not disposed count** | Overdue backups still present | Unclear holds, failing jobs, policy drift. |
| **Pending lock expiry count** | Immutable objects awaiting unlock | Locks configured longer than policy needs. |
| **Active hold/exception age** | Long-lived holds lacking review | Indefinite retention without an owner. |
| **Recovery dependency conflicts** | Deletions blocked by backup chains | Misaligned backup/retention cycles. |
| **Physical copy deletion completion** | Share of verified deleted copies/versions | Primary deleted while DR remains. |
| **Partial/failed deletion requests** | Requests incomplete across scope | API errors, missing vendor confirmations, permissions. |
| **Provider attestation backlog** | SaaS/vendor copies lacking outcomes | Insufficient contract/verification channels. |
| **Unknown copy locations** | Copies without complete locators | Manual exports, shadow backups. |
| **Key dependency conflicts** | Shared keys blocking safe crypto-erasure | Overly broad DEK/KEK scope. |
| **Restore tests with current decisions** | Share of restore drills reapplying deletes/corrections/ACLs | Recovery could resurrect deleted records. |
| **Restored deleted-record findings** | Deleted data served in restore test | Missing or bypassed release gate. |
| **Data subject request backup exceptions** | Erasure requests touching backups not immediately purgeable | Needs transparency and next-review trigger. |
| **Unauthorized delete attempts** | Unauthorized actors trying to delete vaults/keys | Ransomware indicator or IAM drift. |
| **Recoverability after deletion** | Restore points still meeting objectives | Deletion jobs breaking recoverability. |

**Do not use "total backups deleted this week" as the success metric.** High deletion counts can be harmful if they break recovery or holds; zero deletions can also be wrong if hundreds of expired backups sit around needlessly.

### SLOs Aligned with Approved Objectives

Internal objectives can address **inventoried coverage, processing time after eligibility, cross-region verification time, and restore gate PASS rate**. Do not invent universal legal SLAs across all data. An immutable copy may validly carry status **awaiting lock expiry with restricted permissions and scheduled auto-reconciliation**.

## 33. Delete Backup Test Suite from Policy to Restore

| Test Scenario | Expected Outcome |
| --- | --- |
| Backup past `eligibleAfter` with active hold | DELETE BLOCKED; clear `reasonCode` and owner. |
| Backup not yet past retention | No physical deletion executed. |
| Retention registry unavailable | Fail-safe/REVIEW; do not infer eligibility. |
| Delete full backup with dependent incrementals | Preflight reports dependency; unapproved restore points preserved. |
| Differential needs older full base | Caught by dependency graph. |
| PITR log segment selected for deletion | Checks whether recovery interval would break. |
| Synthetic full created without restore test | Not treated as safe replacement lacking verification. |
| Object store has noncurrent versions | Deleting one current key does not report full backup deleted. |
| DR region replica responds slowly | Request marked PARTIAL/VERIFYING, with retry and reconciliation. |
| Secondary account holds manual export | Copy discovery flags gap; does not report 100% coverage. |
| Immutable lock unexpired | `PENDING_LOCK_EXPIRY`; no unauthorized/unsupported bypass. |
| New hold placed after approval | Execution recheck blocks deletion. |
| Target object path reused | Does not delete an object generation outside approval. |
| Duplicate deletion job retried | Idempotent; does not broaden scope or falsify outcome. |
| Provider returns 404 for one locator | Verifies version/copy registry; does not assume all data gone. |
| Key disabled instead of destroyed | Status not mistaken for completed crypto-erasure. |
| Shared KEK protects retained backup | Crypto-erasure blocked on unresolved dependency. |
| Backup encrypted while plaintext logical dump remains | Evidence catches out-of-encryption-scope copy. |
| Deletion ledger stored only inside old backup | Restore gate catches missing current decisions. |
| Restore predating a record's deletion | Reapplies deletion decision before serving. |
| Restore predating account lock | Does not re-enable account against policy. |
| Restore has old policy label version | Reapplies current classification/handling. |
| Restore contains revoked secret | Secret unusable; IAM reconciled. |
| Restore to QA for testing | Isolated permissions, masking/synthetic data where needed, no raw exports. |
| Search index/cache built from old snapshot | Rebuilt/invalidated; deleted records hidden. |
| Legal hold on one record in shared backup | Entire set not destroyed without scope-splitting evaluation. |
| Vendor provides expiry schedule only | Reported accurately as scheduled/attested, not verified physical deletion. |
| Offline tape awaiting disposal cycle | Inventory/custody and planned disposition evidence present. |
| Backup deletion breaks RPO/RTO | Test must FAIL and alert recovery ops before marking complete. |
| Catalog changes while job runs | Execution fails safe if scope/version no longer matches. |
| Job log accidentally contains customer name/key | Caught by audit safety test; no unneeded raw refs/secrets logged. |
| Expired backup on unsanitized media | Clearly states logical vs. physical/cryptographic status. |

### Special Test: Recovery Drill After Deletion

Create a **synthetic dataset** of fake records and run full + incremental backups in a sandbox. After creating a backup point, **delete or restrict one record in the test system** with a decision ledger; restore to the old snapshot in an isolated network. Tests must prove **the record subject to the deletion decision is no longer served**, while validly retained records and required recovery points restore successfully.

Never use real customer data for delete/restore tests or delete production backups without approval and dependency evaluation. **Testing negative cases is more important than running one happy path.**

## 34. Scenario Exercise: Deletion Request and Immutable Backups

An e-commerce platform has the architecture:

~~~text
customer-service:
  customerRef, name, contact, address, accountPreferences

order-service:
  orderRef, customerRef, shipmentStatus, transactionRecords
  some transaction record classes have retention obligations

support-service:
  ticketRef, customerRef, freeText, attachmentRefs

database backup:
  weekly full backup F0
  daily incremental I1 ... I6
  hourly WAL/PITR segments
  backup vault with immutable objects for a defined period

storage copies:
  primary backup vault in region A
  replicated vault in region B
  monthly cold archive snapshot in account C
  older SQL logical dump on vendor-managed storage
  occasional test restores into QA

key management:
  one customer-data KEK shared by several backup sets
  KMS key also used for transaction records with active obligations

restore:
  infrastructure team restores DB and immediately opens support APIs
  current account deletion events are stored only in the live database

new request:
  customer C-17 has a verified deletion request
  eligible contact/profile data may be deleted
  transaction documents associated with the customer remain subject
  to separate retention and a scoped active hold

incident:
  support export from last month contains raw phone and ticket text
  previous QA restore still holds a copy of production data

proposal from developer:
  delete full backup F0 and destroy shared KEK now
  mark request COMPLETED because customer row disappears in live DB
~~~

### Exercise Tasks

1. Draw the **data map and copy lineage** for primary, DR, archive, vendor, WAL, QA, and exports.
2. Distinguish **live deletion, backup set deletion, selective record purge, crypto-erasure, and restore suppression**.
3. Explain why **F0** must not be arbitrarily deleted and **shared KEK** must not be destroyed.
4. Design **retention + hold eligibility**, specifying which record classes keep retention obligations.
5. Design moving the **deletion ledger outside snapshots needing recovery**, bound to policy versions and source revisions.
6. Build a **restore gate** blocking support access before reapplying deletions/corrections/permissions.
7. State the approach while vaults are **immutable** and lack per-record deletion.
8. Build a manifest of **physical copies** and how to obtain evidence from vendor/offline/DR.
9. Propose scoped **IAM, KMS, approvals, break-glass, and audits**.
10. Build a **test matrix/metrics** proving the customer does not resurrect on restore while recovery remains functional.

## 35. Guided Solution for the Scenario

### Step 1 – Define Exact Scope and Record Classes

The customer's contact/profile details may be eligible, yet **transaction records or documents under valid holds must not be deleted unconditionally**. Data owners evaluate each record class, purpose, legal/contractual obligations, and related restriction/correction decisions.

### Step 2 – Do Not Break Backup Chains or Shared Keys

`F0` is the base for `I1–I6` and may support WAL/PITR. Destroying `F0` breaks multiple restore points. The KEK protects transaction records and other backups, so destroying it for one contact loses data that must be kept. Recovery owners must simulate impact/restore; key administrators map full dependencies before proposing any crypto-erasure.

### Step 3 – Narrow Active Data and Readable Copies

Execute the approved SoR disposition; update account/service permissions, search indexes/caches/analytics within scope; check whether **raw support exports and QA clones** are eligible for deletion/minimization and handle them separately. Never use immutable snapshots as an excuse to leave broad-access QA copies open.

### Step 4 – Backups Unable to Selective-Purge Immediately

Assess whether the engine safely supports selective removal; if not, keep backups for their defined retention/immutability window with **restricted access, purpose-limited restores, and scheduled aging out**. If part must stay due to a hold, document the clear exception and review upon hold release; do not use a "privacy deleted" flag to conceal data remaining in vaults.

### Step 5 – Restore Gate

Move deletion/correction/hold decisions to a **trusted registry independent of old backups**. Restore into an isolated environment, verify chains/keys; apply the decision ledger by record class; reapply IAM/secrets/classifications; verify absence of deleted contacts and retention of transaction records; promote only after PASS.

### Step 6 – Per-Copy Evidence

Record statuses for regions A and B, account C, vendor dump, WAL, and QA; track lock expiries, vendor confirmations, and access restrictions. Never report everything deleted while DR still holds objects or the vendor merely promised to handle it. As each copy becomes eligible, execute per exact version/manifest and re-verify.

### Step 7 – Reportable Outcome

A valid internal notice can separate: **live contact records processed; QA export processed with evidence; old backups remain under retention/holds with restricted permissions and tested restore gates; per-backup-copy disposition schedules assigned owners**. Depending on applicable obligations, communicate authoritative limits accurately to the requester rather than promising "not a single byte remains" when unverified.

### Step 8 – Test with Synthetic Data

Verify deleted synthetic subject `C-17` from old snapshots is properly suppressed while held transaction records stay intact; verify incremental chain integrity and RPO/RTO. Test ledger unavailability: **restored production must never open for serving** as if no deletion decisions existed.

## 36. Common Anti-Patterns in Backup Deletion

| Anti-Pattern | Why Wrong or Dangerous | Improvement |
| --- | --- | --- |
| Deleting customer row in primary completes everything | Backups/indexes/exports/vendors remain | Copy lineage and scoped disposition evidence. |
| Backups are not personal data because only for restore | Readable and hold historical profiles | Classification, IAM, retention, and access restrictions. |
| One Delete API success means all versions deleted | Noncurrent versions/replicas remain | Version-aware verification and inventory. |
| Marking completed when job is merely scheduled | No outcome/evidence yet | Distinguish SCHEDULED/EXECUTED/VERIFIED. |
| Deleting full base by creation date | Breaks incremental/differential/PITR chains | Dependency graph and recovery impact tests. |
| Deleting all backups for one record deletion request | Destroys others' data and violates holds | Scoped eligibility and selective/reapply alternatives. |
| Editing binary backup with regex assuming restorable | Corruption, invalid checksums and chains | Vendor-supported methods or rebuild/validate. |
| Destroying shared KEK to crypto-erase one person | Loses many valid backups/records | Key dependency/scope review. |
| Revoking key grant equals erasing bytes | Ciphertext and alternate access remain | Report `access-revoked`, not `physically-deleted`. |
| Rewrapping DEK solves all key compromises | Old DEKs may still work | Incident/key-specific re-encryption and scope review. |
| Immutable backups need no retention review | Locks may exceed need without an owner | Design retention/exceptions/reviews upfront. |
| Bypassing WORM/holds to close tickets | May violate rules or break resilience | Block, escalate, document limits and lifecycle plan. |
| Leaving holds forever due to unclear owner | Causes indefinite retention | Hold authority, scope, and review triggers. |
| Deleting primary and forgetting DR/vendors | Off-site copies persist | Reconcile every physical locator. |
| Checking only current object | Noncurrent versions stay readable | Version-aware listing/deletion/verification. |
| Treating snapshot delete as secure media purge | Backend GC/flash semantics differ | Distinguish assurance levels and provider evidence. |
| Moving backup to archive equals deletion | Readable copy still retained conditionally | Archive catalog retention and disposition. |
| Opening traffic immediately after restore | Deleted data/old ACLs reappear | Isolated restore + decision reconciliation gate. |
| Storing deletion ledger inside old backups | Old snapshots lose newer deletions | Independent trusted ledger/replay feed. |
| Forgetting caches/search/queues after restore | Stale data continues serving | Derived copy reconciliation. |
| Concluding clean when vendor only promises action | Lacks execution proof | Provider-attested/scheduled status with next review. |
| Letting test restores access raw backups | Creates a new sensitive store | Isolation, synthetic/masking, TTL, owner. |
| Shortening retention solely due to storage shortage | Can break holds/recovery | Governance review and capacity planning. |
| Putting email/PII in deletion evidence | Audit becomes a new copy | Opaque refs and metadata-only logs. |
| Letting one admin delete both vaults and KMS keys | Easy total recovery destruction, ransomware risk | Separation of duties and least privilege. |
| Counting deleted backups while ignoring restore viability | Succeeds on space while failing recovery | Track RPO/RTO and restore drills. |

## 37. Self-Assessment Checklist

- Do I distinguish **deleting a backup set** from **deleting a record inside a backup**?
- Do I understand how **logical deletion, delete markers, physical deletion, crypto-erasure, access revocation, and restore suppression** differ?
- Do I know why backups can retain data after the SoR has validly deleted it?
- Does the backup catalog cover **owner, source, record class, labels, versions, regions, policies, keys, and dependencies**?
- Are **full/incremental/differential/PITR, replicas, archives, offline media, vendors, and QA copies** inventoried?
- Did I verify **purpose, retention trigger, legal holds, exceptions, and eligibility** before proposing deletion?
- Do holds have **authority, scope, and review triggers**, not arbitrary flags?
- Is there a **dependency graph** evaluating how deletion affects restore points and RPO/RTO?
- Do I avoid deleting a **full base** while incrementals/PITR still depend on it?
- Do I recognize that **selective removal is not a default feature** of every backup engine?
- When selective removal is unavailable, is there a plan for **restricted backup retention and restore-time suppression** per decision?
- Did I design a **deletion ledger/tombstone** storing newer decisions **outside old backups**?
- Do restores run in an **isolated environment**, never serving production until reconciliation PASSES?
- Are **deletions, corrections, ACLs, classification, secret revocations, and retention** reapplied after restore?
- Are search indexes/caches/exports/OCR/QA copies treated as separate copies needing disposition?
- Are object versioning and replication handled by **exact version/generation**, not path alone?
- Do we distinguish **API delete accepted, job scheduled, verified physical deletion, and provider attested**?
- Do I understand **immutable/WORM/object locks** and restrictions on early deletion?
- Does any crypto-erasure proposal evaluate **DEKs/KEKs, key backups, alternate wraps, plaintext copies, and key scope**?
- Do I avoid destroying **shared KEKs** that would break records under retention or holds?
- Are permissions separated for **request, approve, execute, verify, and audit**?
- Are **idempotency, pre-execution rechecks, and partial failure states** implemented per backup/copy?
- Do vendors/offline media have **attestations, owners, and disposal schedules**, rather than being left out of scope?
- Does evidence state **what was verified and what was not**, without overclaiming?
- Do retention or lock expiries have **reconciliation schedules** so deferred copies do not persist forever?
- Do tests prove **deleted records do not resurrect on restore**, while retained data stays valid?
- Are **recovery availability, cross-region, old policies, new holds, key dependencies, and tenant isolation** tested?
- Do metrics reflect **expired backups, partial deletions, copy coverage, restore suppression, and remaining recoverability**?
- Can I explain to stakeholders why **backup deletion is both data-rights protection and recovery governance**, not merely a file remove command?

## 38. Short Implementation Memo

For a **Delete backup** initiative, implementation teams should maintain **four governance artifacts**:

1. **Backup inventory & dependency manifest:** sets, versions, regions, keys, copies, and restore dependencies.
2. **Eligibility & approval decision:** retention/hold basis, purpose, recovery impact, and approvers.
3. **Execution & verification ledger:** what happened to each copy, exact state, evidence sources, and exceptions.
4. **Restore reconciliation plan:** how current deletions/corrections/permissions are applied if old backups are used before lifecycle end.

Without any one of these four, a claim that "backups were safely deleted" lacks sufficient basis: either **needed data is deleted wrongly**, **unknown copies remain**, or **data is restored past a deletion decision**.

**Expected learning outcome:** learners can design **Delete backup** workflows aligned with data inventories, classification, and retention; evaluate full-set deletion vs. selective per-record removal; protect backup chains and legal holds; understand limits of immutability, object versioning, crypto-erasure, and SaaS providers; execute deletions with approvals, least privilege, idempotency, and per-copy evidence; and establish deletion ledgers and restore reconciliation so **validly deleted data never resurrects and recovery capability is never traded away recklessly**.
