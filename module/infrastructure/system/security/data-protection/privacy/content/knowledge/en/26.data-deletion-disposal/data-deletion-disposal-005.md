# Deletion in Backups and Archives

> **Chapter:** Data Deletion and Disposal  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — understanding privacy protection across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, rights fulfillment, Privacy by Design, sharing governance, retention, deletion, and impact assessments.  
> **Focus:** Handling personal data in **backups, snapshots, point-in-time recovery, off-site backups, and archives**, from valid deletion decisions to controlling retention, access rights, restores, legal exceptions, media deletion/disposal, and evidence. Particular focus on distinguishing **deletion from live operational systems**, **preventing reuse of copied data**, **backup expiration**, **deleting an object from an archive**, and **physical/cryptographic erasure within provable scope**.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **backups** and **archives** may still hold personal data even after profiles are deleted from the primary database.
2. Distinguish **backups, disaster recovery, snapshots, replicas, archives, PITR logs, and exports**, identifying their distinct purposes and lifecycles.
3. Identify risks from **full/incremental/differential backups, immutable snapshots, deduplication, object versioning, WORM/immutability, tapes, and cloud backups**.
4. Apply **storage limitation, purpose limitation, data minimization, access control, and erasure rights** without inventing timelines or blanket legal exemptions for backups.
5. Build a **backup/archive inventory** linking data types, sources, storage locations, owners, recipients, identifiability levels, retention, exceptions, keys, deletion capability, and restore paths.
6. Distinguish **logical deletion, snapshot expiry, index removal, physical sanitization, and cryptographic erasure**, knowing when an operation cannot justify claiming full deletion.
7. Design an end-to-end workflow: **source deletion → active copy handling → backup/archive lifecycle enforcement → restore safeguards → reconciliation**.
8. Prevent deleted data or suspended processing from **resurrecting during snapshot restores, log replays, archive rehydration, or stale dataset imports**.
9. Govern **legal holds, retention exceptions, immutable backups, vendors/subprocessors, and cross-region processing** via approvals, scopes, and review schedules.
10. Design **runbooks, state models, event/tombstone ledgers, per-destination evidence, and DR tests** truthfully reflecting completed work and technical limits.

## 1. Scenario: A Learner Was Told Data Was Deleted, Yet It Reappears

A hypothetical e-learning platform **LearningHub** offers an account deletion feature. Learner L-24 requests data erasure under a verified and validly assessed right. Operations:

- Deletes profile and non-retained events from the primary database.
- Deletes matching records from the search index.
- Sends instructions to the analytics vendor.
- Updates the dashboard to `ACCOUNT_DELETED`.
- Replies that the learner's data has been deleted.

Three weeks later, an infrastructure outage occurs. SRE restores the database from an old snapshot **predating the deletion**. Once systems reopen, L-24's profile reappears. A CDC job replays old records into the warehouse and search; data may be reused or disclosed again.

What went wrong?

- The deletion workflow inspected only **active datastores**.
- Old-data snapshots were kept without **restore-time constraints**.
- No authoritative source recorded **deletion decisions newer than the snapshot** for replay.
- The “completely deleted” notice exceeded provable scope.
- Data maps omitted backups, archives, and re-ingestion sources.

> **Key Message:** Where backups cannot be edited record-by-record, responsibility does not stop at “waiting for backups to expire.” Organizations must **evaluate erasure obligations, restrict copy usage, manage retention, guard restored data against serving stale records, and prove outcomes per destination**. If architecture fails applicable duties, that is a risk requiring remediation—not an automatic exemption.

## 2. Backups and Archives Serve Different Purposes

**Backups** exist to **recover from failures, data loss, or incidents**. **Archives** store less-frequently used data, typically for **lookup, record preservation, or fulfilling ongoing purposes/obligations**. Both can hold personal data and require governance.

| Characteristic | Backup / Disaster Recovery | Archive |
| --- | --- | --- |
| Typical purpose | Restore systems or data | Purposefully preserve records for lookup/evidence |
| Normal access path | Via restore workflow, narrow privileges | May offer APIs, queries, dashboards, retrieval requests |
| Granularity | Usually broad copy of dataset/infra | May select specific records or files per purpose |
| Per-person deletion capability | Tech-dependent; immutable snapshots may block it | Often designable per object/doc unless validly restricted |
| Retention | Tied to recovery needs and relevant duties | Tied to preservation reason, end triggers, and exceptions |
| Primary risk | Restoring resurrects deleted data | Keeping identifiable records long-term, re-querying, repurposing |
| Evidence | Snapshot lifecycles, restore drills, access logs | Record-level lifecycles, access/retrieval logs, end actions |

### 2.1. Things Frequently Mislabeled as Backups

- **Read replicas** serving live queries are operational copies, not automatically eligible for backup exemptions.
- **Warehouses** holding raw history for analysis are analytical stores, not backups merely because they copy data.
- **CSV exports** sent to partners represent data sharing and recipient copies.
- **Soft-deleted tables** still queryable in the DB are active storage, not backups.
- **Search snapshots** for index recovery are index backups, while the queried search index is an active datastore.
- **Searchable/BI-enabled archives** remain usable data; they cannot be dismissed as “static copies needing no retention.”

### 2.2. Product Names Do Not Determine Obligations

A bucket named `backup-archive` may mix snapshots, reports, logs, and legal evidence. Classify by **purpose, actual operations, and accessibility**, never folder names.

## 3. Privacy Principles: Keep Enough to Recover, Not Arbitrarily

The **storage limitation** principle in GDPR Article 5(1)(e) emphasizes not keeping personal data in identifiable form **longer than necessary for processing purposes**, subject to specific conditions for special cases. Deletion, security, transparency, and accountability duties must be evaluated together under applicable law.

### 3.1. Valid Backup Purpose Does Not Authorize Indefinite Retention

Backups serve recovery. Yet you must determine:

1. Which systems/datasets genuinely need recovery capability?
2. Acceptable data loss (RPO) and recovery time (RTO) per business need?
3. How many snapshot generations are kept, and on what schedule?
4. Is keeping raw identifiable data required?
5. Can scope be narrowed or unneeded data excluded?
6. Which copies sit in other regions/vendors?
7. When snapshots expire or purposes end, do removal mechanisms execute?
8. Upon a deletion request, how are backups handled under **law, tech, and real risk**?
9. Who holds privileges to restore and consume post-restore data?
10. What evidence proves these controls work?

### 3.2. Archives Must Have Dedicated Retention Grounds

An archive “just in case we need to look it up later” is not a specific enough purpose. Specify **preservation duties, operational needs, record scope, timeframes/criteria, and necessary access**—never copying every account attribute into archives.

### 3.3. Never Derive Years/Policies from Training Examples

Timelines for backups, archives, legal holds, or deletion depend on **law, record type, processing role, contracts, purposes, and risks**. This lesson sets no default day/month/year figures applicable across organizations or countries.

### 3.4. Never Turn Operational Constraints into Legal Exemptions

Saying “immutable backups cannot delete records immediately” states a **technical limitation**, insufficient to establish lawfulness. Perform **exception/basis evaluations, minimization, protection, time bounds, and architectural fixes** to satisfy duties.

## 4. Lifecycle Map: Where Does Personal Data Replicate?

~~~mermaid
flowchart LR
    U["Learner / DSAR"] --> API["Application API / Rights Workflow"]
    API --> DB[("Primary DB")]
    DB --> REP[("Read Replica")]
    DB --> CDC["WAL / CDC / PITR Logs"]
    DB --> BK[("Full + Incremental Backup")]
    BK --> DR[("Off-site / DR Backup")]
    BK --> SNAP[("Immutable Snapshot / WORM")]
    API --> FILE[("Object Storage / Exports")]
    API --> ARCH[("Records Archive")]
    ARCH --> AIDX[("Archive Search / Metadata Index")]
    BK --> CAT[("Backup Catalog / Restore Points")]
    DR --> VEND["Vendor / Subprocessor"]
    RULE["Retention + Deletion Policy"] --> ORCH["Deletion / Reconciliation"]
    ORCH --> DB
    ORCH --> REP
    ORCH --> FILE
    ORCH --> ARCH
    ORCH --> BK
    ORCH --> CAT
    ORCH --> LOG[("Evidence / Exception Registry")]
    BK --> RES["Restore Quarantine"]
    RULE --> RES
    RES --> GATE{"Apply newer deletion / rights state?"}
    GATE -->|"PASS"| PROD["Controlled Production Reopen"]
    GATE -->|"FAIL / UNKNOWN"| HOLD["Block + Investigate"]
~~~

This diagram shows a general architecture. **Each system must document storage locations, readers, deletion/expiry methods, and data sources generating copies.** Actual tapes, cold storage, object versioning, or vendor snapshots also belong in the data map.

### 4.1. Data Living Outside the “Database Copy”

- Backup catalog metadata: account/tenant names, object paths.
- Audit logs of backup and restore actions.
- Key material or decryption references.
- Manifests and chunk maps for deduplicated backups.
- Temporary restore volumes/disks.
- Object versions and replication targets.
- Notebooks or test environments restored from snapshots.
- Emails/tickets containing paths or exported files.
- Archive indexes/suggest/search caches.
- Search/warehouse snapshots.
- Files shared with vendors during incident troubleshooting.

### 4.2. Govern the “Copy Chain”

Knowing `learner_profile` sits in DB-A is insufficient; know **which backup service snapshots DB-A, where snapshots reside, backup versions/chunks, who holds restore rights, restore destinations, and jobs that could replay old copies**.

## 5. Backup Technologies and Their Deletion Implications

| Mechanism | Description | Deletion / Retention Impact |
| --- | --- | --- |
| **Full backup** | Complete dataset copy at a point in time | Captures all profiles then; erasing one person may need rebuilds or copy expiry per tech. |
| **Incremental backup** | Changes since prior point | Recovery needs chains; old data may sit in base backup or increments. |
| **Differential backup** | Changes since base full backup | Must govern both full base and diffs. |
| **Block-level snapshot** | Disk/volume image | Copy-on-write or equivalent may preserve old blocks. |
| **DB logical dump** | SQL/JSON/CSV dump from DB | Easy to filter pre-export, yet dump files remain sensitive copies. |
| **Continuous/PITR** | Logs/WALs and restore points over a window | Restoring pre-deletion points resurrects data. |
| **Object versioning** | Multiple object versions | Delete markers do not automatically remove old versions. |
| **WORM/immutable backup** | Blocks edits/deletes until lock expires | Evaluate design, obligations, and lifecycle before creation. |
| **Deduplicated backup** | Chunks shared across versions | Deleting one reference may not free chunks; needs GC/compaction. |
| **Tape/offline/off-site** | Offline or provider-held media | Hard to edit individually; manage inventory, media disposal, and evidence. |
| **Cold archive** | Low-access storage with slow retrieval | Still requires retention and end actions; slow access ≠ indefinite exemption. |

### 5.1. Source Deletion Does Not Rewrite Snapshot History

A snapshot taken on Day A retains content predating a Day B erasure request. Running `DELETE FROM learners` on Day B **does not rewrite Day A's snapshot**.

### 5.2. Deleting Backup Indexes Does Not Delete Underlying Data

Removing a catalog entry hides the snapshot from easy access, while storage blocks/chunks may remain depending on technology. Conversely, wiping physical data without updating catalogs leaves broken restore points. Know your platform's exact semantics and evidence.

### 5.3. Deleting One Version May Not Suffice

Versioned objects can preserve older versions behind a delete marker. Govern **noncurrent versions, delete markers, replicas, multipart uploads, caches, and bucket backups** per actual service behavior.

## 6. Logical Deletion, Physical Deletion, Sanitization, and Cryptographic Erasure

“Delete” and “destroy” carry different meanings across databases, object stores, physical media, and law.

### 6.1. Illustrative Taxonomy

| Action | Achieves | Does Not Automatically Prove |
| --- | --- | --- |
| **UI hide / deactivation** | User stops seeing or logging in | Data absent from DB/archive/backup |
| **Soft delete** | Record flagged | Bytes and copies removed |
| **Logical deletion** | Record inaccessible via processed read paths | Individual blocks/snapshots/versions overwritten/erased |
| **Object lifecycle expiration** | Configured bucket/object rule triggers | All copies, versions, or downloads removed |
| **Backup expiry** | Restore point no longer retained/recoverable per policy | All physical chunks instantly sanitized |
| **Media sanitization** | Media treated per target and suitable technique | Copies at other providers deleted |
| **Cryptographic erase** | Decryption disabled by removing keys under defined conditions | Ciphertext physically erased; zero other keys/plaintext remain |
| **Anonymization** | Identifiability reduced appropriately post-assessment | Swapping IDs/hashes alone suffices |
| **Archive restriction** | Restricts readers and purposes | Data deleted or retention duty ended |

### 6.2. Physical Deletion Depends on the Storage Layer

On SSDs, copy-on-write filesystems, cloud object storage, or snapshots, file deletes may only update **metadata/access layers**. Never claim immediate physical overwriting without suitable sanitization controls and evidence.

### 6.3. Cryptographic Erasure Has Strict Preconditions

Key destruction helps when all target data is **fully encrypted, zero recoverable keys or plaintext copies exist, keys aren't shared across retainable data, and destruction mechanisms are trustworthy**.

If one key encrypts backups for 100,000 people, deleting that key for one individual **destroys overall recoverability** and is unsuitable. Engineer key granularity upfront if planning object-level crypto-erasure.

### 6.4. Encryption at Rest Does Not Equal Deletion

Encrypted backups where the organization/vendor still holds valid keys and restore privileges **remain recoverable**. Never report “data destroyed” merely due to encryption-at-rest.

## 7. Backup Retention and Erasure Rights: No Default Blanket Exemption

Data subject erasure requests require **verification, scoping, conditions, and exceptions** under applicable law. Backups create technical hurdles for per-record removal, yet do not grant blanket exemption from erasure obligations.

### 7.1. Four Possible Outcomes After Assessment

1. **Per-record safe deletion possible:** execute via evaluated mechanism preserving integrity of backups and others' data.
2. **Data-minimized rebuild possible:** consider rebaselining/rotating so future backups omit unneeded profiles while handling legacy copies.
3. **Old backups immutable or lacking granular edits:** evaluate legal basis, governance, access restriction, secondary-use bans, bounded retention, and restore guards; **never assume keeping until expiry is automatically lawful**.
4. **Separate valid retention obligation exists:** restrict scope, purpose, and permissions; review upon expiry without keeping unnecessary copies.

### 7.2. Decision Process

| Question | Required Participants |
| --- | --- |
| Rights request or routine retention expiry? | Rights Team, Data Owner |
| Which data categories/copies are involved? | Data Engineering, SRE, Vendor Owner |
| Which laws and exceptions truly apply? | Privacy/Legal and authorized roles |
| Does backup support granular edits/deletes? | Backup Platform / Infrastructure |
| Risk to individuals if kept in backup? | Privacy + Security + Processing Owner |
| What usage limits, encryption, access, TTL needed? | SRE/Security/Operations |
| Does restore block data resurrection? | SRE, Engineering, QA |
| How far can individual response claims go? | Rights Owner + Privacy |

### 7.3. Never Invent a “Statutory Backup Retention Period”

Under GDPR where applicable, Article 17 establishes erasure rights **under defined conditions** with explicit exceptions; Article 5(1)(e) requires storage limitation. There is no universal rule stating **backups may be kept as long as desired** or **every request forces instant bit-level edits inside immutable snapshots**.

### 7.4. Technical Measures Are Part of the Legal Record

Where instant deletion is infeasible, organizations need **specific assessments, approved decisions, verifiable controls, and risk-reduction plans**. If current capabilities fail obligations, redesign or remediate gaps—never excuse them with a footnote.

## 8. “Stored Offline, Untouched” Still Requires Governance

Offline or cold backups reduce attack surfaces, yet data can still be **restored, copied, decrypted, or exfiltrated**. Retention and accountability persist.

### 8.1. Controls for Low-Access Copies

- Segregate backup/restore privileges from routine operational data access.
- Apply proper encryption and role-aligned key management.
- Forbid using backups as ad-hoc analytics or test sources.
- Restrict restore paths and target environments.
- Maintain inventories, owners, expiry schedules, and snapshot IDs.
- Track physical locations, regions, vendors, and subprocessors.
- Ensure deletion/disposal upon appropriate expiry.
- Review legal hold cases periodically.
- Test restores inside restricted environments.
- Log evidence of access, checkouts, and destruction.

### 8.2. Air-Gapped Does Not Mean Unrecoverable

Air gaps improve ransomware resilience yet do not stop reading once reconnected for recovery. **Restore gates must work even when copies were offline at creation.**

### 8.3. Data on Lost Media

Misplaced tapes, removable drives, or backup devices are not solely “availability” issues; if accessible/decryptable, they pose security and privacy risks. Manage custody, keys, and incident response.

## 9. Immutable Backups, WORM, and Object Lock

**Immutability/WORM** blocks edits or deletes for configured windows/conditions, aiding ransomware defense and evidence integrity. It also makes per-subject erasure across copies **harder**.

### 9.1. Questions to Answer Before Enabling Locks

1. Whose data and what scope does the copy hold?
2. Is immutability needed for all backups or high-risk subsets only?
3. On what purpose is lock duration/condition based?
4. Do regulations/contracts permit this approach within scope?
5. Can unnecessary/sensitive data be excluded from backups?
6. When erasure rights arise, what mechanism still fulfills obligations?
7. Who holds authority to set or extend retention/holds?
8. Are review mechanisms in place preventing indefinite locking?
9. Upon expiry, how are objects/versions/chunks disposed of?
10. How are restores from immutable copies checked against newer deletion decisions?

### 9.2. Governance Mode and Compliance Mode Differ

Some object stores offer distinct lock modes with different override/removal rules. Never guess bypass capabilities, deletions, or durations from feature names; inspect **provider version docs and configurations** alongside legal permissibility.

### 9.3. Never Extend Lock Periods Ad-Hoc from Dashboards

Extending immutability can trap expired-purpose data past deadlines. Require **retention-change approvals, rights-impact checks, evidence, and authorization**—never letting admins pick “forever.”

### 9.4. Immutability Does Not Block Unauthorized Reads

An immutable backup remains readable or restorable by privileged actors. Enforce IAM, encryption, monitoring, restore-target controls, and reuse restrictions.

## 10. Archives: Never Turn Infrequently Used Data into Permanent Storage

Archives differ from backups because records are **intentionally selected for retention with defined purposes**, such as certificates, transactions, case files, or evidence.

### 10.1. Designing Archives by Record Class

| Record Class | Illustrative Purpose | Rules to Define |
| --- | --- | --- |
| **Certificate record** | Verify certificate validity | Needed verification fields, duration, display, permissions |
| **Transaction evidence** | Financial/transaction duties | Record types, grounds, timestamps, exceptions |
| **Support dispute** | Valid investigation/dispute | Case scope, legal hold, review, release |
| **Learning completion** | Academic or contract needs | Identifiability/granularity needed, duration |
| **Security incident evidence** | Incident analysis and accountability | Need-to-know, integrity, separate retention |
| **Research dataset** | Condition-assessed research | Anonymization/minimization, access, duration/criteria |
| **Decommissioned service data** | System migration | Exit scope, deletion schedule, owner; never indefinite |

### 10.2. Do Not Copy Full Profiles into Every Archive

If preserving certificates, only fields proving **which certificate was issued to whom, when, and verification status** may be needed depending on purpose and duty. Never retain **passwords, device IDs, clickstreams, and support notes** simply because the record shares `learner_id`.

### 10.3. Archives May Still Be Searchable and Exportable

An archive with query APIs or search indexes is an **active identifiable-data access path**, not “sleeping data” exempt from authorization. Enforce tenant/record/field permissions and purpose checks.

### 10.4. Archive Expiry Requires End Actions

When retention obligations end:

- Identify expired records.
- Check active legal holds or remaining retention bases.
- Execute approved delete/anonymization/handling actions.
- Process metadata, search indexes, snapshots, and exports.
- Reconcile open destinations.
- Record minimal outcomes without re-copying content.

## 11. Object-Level Deletion in Archives and Derived Copies

Archives need not be monolithic files; they can be discrete objects/documents with dedicated metadata. Properly designed, per-subject/record-class deletion is far simpler than editing immutable full backups.

### 11.1. Object-Level Lifecycle

Each object or record group should carry:

- Non-PII `object_ref`.
- `processing_activity_id` and `purpose_id`.
- Record class and sensitivity tier.
- `retention_trigger` / `expires_at` or approved criterion.
- Legal hold reference where valid.
- Storage region and replication policy.
- Read/export permissions.
- Owner and end action.
- Index/derivative metadata.
- Evidence upon deletion or exception retention.

### 11.2. Archive Indexes Are Separate Copies

Deleting an object while its search metadata index retains `full_name`, email, or OCR text leaves personal info queryable. Clean **archive catalogs, full-text indexes, thumbnails, previews, caches, and reports** within scope.

### 11.3. Maintaining Chain of Custody for Evidence Files

For validly preserved evidence, altering files or deleting prematurely impairs evidentiary value. Separate **validly mandated preservation** from **keeping everything for convenience**, specifying authority and clear hold release.

## 12. Data in Backup Chains: Full, Incremental, and PITR

Backup chains carry dependencies. Deleting an incremental file or base snapshot can render subsequent restore points **unusable**. Deletion plans must preserve valid recovery capabilities per approved purposes.

### 12.1. Recovery Chain Example

~~~text
B0: Full backup Day A
D1: Incremental backup Day B
D2: Incremental backup Day C
L1: Transaction log Day C -> D

Deletion request L-24: Day C+1
Restoring to Day B:
  B0 + D1 -> L-24 profile may remain
Replaying old logs:
  Previously existing data can still be restored
~~~

### 12.2. Never Delete Chunks Arbitrarily

In deduplicated backups, multiple snapshots reference shared chunks. Deleting a chunk merely because it holds one expired item breaks backups serving valid recovery needs. Use **lifecycle/garbage-collection mechanisms with reliable semantics** or alternate designs rather than manual chain surgery.

### 12.3. Shortening Backup Schedules Does Not Auto-Delete Old Copies

Changing retention from policy P1 to P2 affects existing backups only if supported by service and workflow. Check **pre-change snapshots, retention locks, archival tiers, and copied snapshots**—never assume cleanup merely from updated current configs.

### 12.4. Read Logs and Exports for Backups

PITR/WALs, binlogs, and transaction archives may also capture old data, including pre-edit values. They require separate retention and access controls in data maps and restore runbooks.

## 13. Designing Backup-Independent “Deletion State”

If a deletion decision occurs **after** a snapshot timestamp, restoring that snapshot must know the decision still holds. Build a **deletion/rights ledger** or equivalent authoritative state store independent of restored snapshots.

### 13.1. Fields Needed in the Ledger

~~~json
{
  "decision_id": "PRIVACY-DECISION-EXAMPLE-771",
  "resource_scope_ref": "restricted-subject-ref-24",
  "tenant_ref": "school-a",
  "processing_activity_id": "learner_profile",
  "purpose_scope": ["account_service", "optional_analytics"],
  "decision": "DELETE_OR_RESTRICT_AS_APPROVED",
  "effective_revision": 45,
  "effective_at": "2026-11-30T03:00:00Z",
  "policy_version": "2026.11",
  "valid_exception_refs": [],
  "status": "APPROVED",
  "audit_evidence_ref": "restricted-approval-evidence"
}
~~~

Synthetic illustrative data. Ledgers **must not keep full deleted profiles**, and references/IDs themselves may constitute personal data requiring protection and appropriate retention.

### 13.2. Key Properties

- **Authoritative source:** events emitted only after valid decisions.
- **Newer than snapshot:** determines which decisions postdate a restore point.
- **Monotonic revision or sequence:** prevents late events from overwriting newer state.
- **Integrity:** narrow write grants, audits, and edit/rollback controls.
- **DR availability:** ledger must not reside solely inside the old snapshot being restored.
- **Scoping:** tenant, subject, purpose, dataset, and exceptions.
- **Minimization:** omit full profiles/tokens; apply dedicated retention.
- **Reconcilability:** reappliable across DBs, indexes, caches, and consumers.

### 13.3. Never Let Ledgers Stay Indefinite by Default

If ledgers remain linkable to individuals, specify **anti-resurrection purpose, restore/replay window, proof obligations, expiry/criteria, and end actions**. Use restricted reference codes and control metadata, without mislabeling them anonymous.

## 14. Restore-to-Quarantine: Never Put Old Snapshots Straight into Production

A prudent architecture restores backups into an **isolated environment**, checks newer rights/retention states, and opens services only after reconciliation.

~~~mermaid
sequenceDiagram
    participant OPS as SRE / DR Owner
    participant BK as Backup Catalog
    participant Q as Isolated Restore Environment
    participant LED as Authoritative Rights / Deletion Ledger
    participant REC as Reconciliation Engine
    participant SEC as Security / Privacy Gate
    participant PROD as Production Services

    OPS->>BK: Select restore point and policy version
    BK-->>OPS: Snapshot ID + timestamp + dependencies
    OPS->>Q: Restore with restricted network/access
    Q->>REC: Report dataset, source revision, location, status
    REC->>LED: Fetch deletion/restriction decisions newer than restore point
    LED-->>REC: Approved scope + revisions + exceptions
    REC->>Q: Replay delete/restrict/minimize per policy
    REC->>Q: Verify remaining data and current rights schema
    REC->>SEC: Evidence + failures + unknowns
    alt All mandatory release gates PASS
        SEC-->>OPS: Authorize controlled opening
        OPS->>PROD: Controlled cutover
    else Mismatch or missing evidence remains
        SEC-->>OPS: BLOCK / REPAIR
        OPS->>Q: Continue remediation; do not expose stale data
    end
~~~

### 14.1. Controls Needed in Quarantine

- Block user traffic.
- Block outbound events to normal vendors/analytics/email.
- Restrict IAM and network egress via strict allowlists.
- Deny default access to dashboards, BI, and support tools.
- Scope keys/secrets strictly as approved.
- Log technical audits without full PII payloads.
- Schedule cleanup for temporary restore volumes.
- Allow Privacy/Security review for high-risk scenarios.
- Preserve investigative evidence only within narrow scope and access.

### 14.2. Why Replaying SQL `DELETE` Alone Is Insufficient

Snapshots may hold:

- Profiles deleted post-backup.
- Changed consent/choice or processing restrictions.
- Updated tenant/class relationships.
- Newer data schemas or purpose policies.
- Stale queued events ready to upsert.
- Revoked vendor accounts/API keys.
- Recreated old exports and indexes.

Reconcile **current privacy state**, not just a list of deleted primary keys.

### 14.3. Emergency DR Must Not Bypass Release Gates

For rapid incident recovery, pre-test runbooks and technical mechanisms that preserve both availability and rights. Never assume “emergency skips all deletion decisions”; if duties genuinely conflict, escalate under authority with documented evidence.

## 15. State Machine for Backup/Archive Deletion and Recovery

Task states may follow:

~~~text
REQUESTED
  -> IDENTITY_SCOPE_AND_BASIS_REVIEWED
  -> APPROVED
  -> PRIMARY_APPLIED
  -> ACTIVE_COPIES_RECONCILED
  -> BACKUP_AND_ARCHIVE_INVENTORIED
  -> BACKUP_POLICY_AND_EXCEPTION_REVIEWED
  -> BACKUP_EXPIRY_OR_ALLOWED_ACTION_SCHEDULED
  -> RESTORE_GUARD_VERIFIED
  -> DESTINATIONS_RECONCILED
  -> CLOSED_WITH_VERIFIED_SCOPE

Branches:
  DENIED / OUT_OF_SCOPE
  LEGAL_HOLD_ACTIVE
  IMMUTABILITY_CONFLICT_NEEDS_REVIEW
  TECHNICAL_BLOCKER
  VENDOR_PENDING
  RESTORE_TEST_FAILED
  PARTIALLY_APPLIED
~~~

### 15.1. Commonly Confused States

| State | Accurate Meaning | Does Not Mean |
| --- | --- | --- |
| `PRIMARY_DELETED` | Primary source handled | Backups/archives expired |
| `BACKUP_CATALOG_UPDATED` | Catalog modified | All chunks sanitized |
| `RESTORE_POINT_EXPIRED` | Restore point retired per policy | All external copies vanished |
| `IMMUTABLE_UNTIL_DATE` | Locked until configured date | Holding that long is automatically lawful |
| `ARCHIVE_RECORD_DELETED` | Archive record handled | Archive indexes/previews/snapshots gone |
| `CRYPTO_ERASURE_APPLIED` | Scoped key destruction executed | Zero other keys/plaintext remain unverified |
| `RESTORE_GUARD_TEST_PASSED` | Anti-resurrection test passed in scope | Every future DR scenario guaranteed |
| `VENDOR_ACCEPTED` | Vendor accepted request | Vendor deleted all copies |
| `VERIFIED_IN_SCOPE` | Evidence meets defined criteria | Every byte everywhere destroyed |
| `EXCEPTION_APPROVED` | Conditional retention decision exists | Data usable for all purposes |

### 15.2. Per-Destination Outcomes

An object may be deleted in the DB, sit in an immutable snapshot within an assessed window, and remain in an archive under a separate duty. One global `DELETED` status fails to convey this. Store **per-source, per-copy, and per-exception states**.

## 16. Pseudocode: Controlling Data During Restore

~~~text
function restoreWithPrivacyGate(restorePointId, requestedPurpose):
    requireAuthorizedDrOperator()
    restorePoint = backupCatalog.resolve(restorePointId)

    assertApprovedRestorePurpose(requestedPurpose)
    target = provisionIsolatedRestoreTarget(
        noPublicAccess = true,
        noAutomaticVendorEgress = true,
        strictIam = true
    )

    restoreBackupInto(target, restorePoint)

    latestPolicy = loadTrustedCurrentPolicy()
    decisions = loadAuthoritativeRightsDecisionsAfter(
        restorePoint.createdAt,
        datasets = target.datasets
    )

    if policyOrDecisionSourceUnavailable():
        return BLOCK_RESTORE_RELEASE

    for decision in decisions:
        applyScopedActionIdempotently(target, decision)

    reconcileSchemaPurposesAccessAndTenantScopes(target, latestPolicy)
    verifyNoStaleConsumersOrEventsCanRecreateDeletedData(target)

    results = runPrivacyReleaseTests(
        target,
        knownDeletedSubjects = restrictedTestReferences(),
        revokedConsentAndAccess = true,
        downstreamPaused = true
    )

    if not results.allMandatoryChecksPass:
        quarantineAndEscalate(target, results)
        return BLOCK_RESTORE_RELEASE

    recordMinimalEvidence(
        restorePointId, latestPolicy.version, results
    )
    return APPROVED_FOR_CONTROLLED_CUTOVER
~~~

This pseudocode expresses **control objectives**, not actual transaction design, atomicity, idempotency, multi-service recovery, or integrity verification.

### 16.1. Critical Race-Condition Window

Between loading the ledger and cutover, new deletion decisions may arise. Implement **watermarks/cutover barriers**, ordered event sync, or equivalent so restored instances never open with stale state.

### 16.2. Post-Restore Event Replay

If an old queue holds `UPSERT revision 20` while deletion sits at revision 21, consumers must **block stale UPSERTs from recreating profiles**. Enforce source revisions, authoritative tombstones/current policies, and idempotent handlers.

### 16.3. Tests Must Cover Downstream Copies

A reconciled DB whose restarted worker pushes old full profiles to search/warehouse still fails. Keep **outbound integrations blocked** until conditions and data are verified.

## 17. Tombstones, Suppression Lists, and Anti-Resurrection Without Indefinite Retention

Minimal records of deleted items may be needed to block **re-import/reindex/restore**. Yet anti-resurrection mechanisms also require privacy protection.

### 17.1. Two Distinct Roles

- **Deletion ledger:** authoritative scoped deletion/restriction decisions.
- **Tombstone/suppression marker:** technical signal preventing stale IDs or versions from re-entering.

They may be combined or separated per architecture. Avoid indefinite raw-email lists as “deletion ledgers.”

### 17.2. Choosing Minimal Data

- Tenant/purpose-scoped reference ID.
- Authoritative revision.
- Action and effective timestamp.
- Policy/decision reference.
- Expiry/review aligned with restore/replay windows.
- Ledger integrity/authorization.
- Never retain full profiles, grades, support text, or ID documents.

### 17.3. Handling Mutable Identifiers

Emails change; learners hold multiple vendor IDs. Use permissioned mappings to propagate deletions accurately. Predictable email hashes can be reversed via guessing; never treat hashes as anonymous by default.

### 17.4. Calculating Suppression Retention

If backups can restore further back than tombstone retention, data can resurrect. **Anti-resurrection lifespans must be co-designed with real restore capabilities**, while preserving data minimization and disposal/reset criteria.

## 18. Backup Catalogs, Integrity, and Verifiability

Backup catalogs track restore points, snapshot IDs, datasets, dependency chains, storage locations, creation times, retention, and statuses—showing **which copies could still restore old personal data**.

### 18.1. Illustrative Inventory Metadata

~~~yaml
backup_record_id: BACKUP-EXAMPLE-204
protected_resource_ref: learning_database
processing_activities:
  - learner_account_service
  - course_progress
backup_type: incremental_chain
created_at: "2026-11-27T01:00:00Z"
source_revision_watermark: "trusted-revision-ref"
storage:
  location_ref: approved-backup-region
  provider_legal_entity_ref: approved-cloud-provider
  replica_locations_ref: reviewed-backup-copy-list
security:
  encryption_policy_ref: approved-backup-encryption
  key_management_ref: restricted-key-reference
  restore_access_policy_ref: dr-operator-jit-policy
retention:
  policy_ref: APPROVED_BACKUP_RETENTION_REQUIRED
  expires_at: APPROVED_EXPIRY_REQUIRED
  immutability_ref: CONDITIONAL_APPROVAL_IF_USED
  legal_hold_refs: []
restore:
  quarantine_required: true
  replay_privacy_decisions_required: true
  latest_restore_test_ref: PENDING_VERIFICATION
governance:
  accountable_owner: infrastructure_data_owner
  privacy_assessment_ref: REVIEW_REQUIRED
  evidence_ref: restricted-inventory-and-job-results
status: ACTIVE_UNDER_REVIEW
~~~

`REQUIRED`/`PENDING_VERIFICATION` values are not live configs. The sample **never stores raw personal profiles in catalogs**.

### 18.2. Integrity and Privacy Must Go Together

Checksums, signatures, and backup verification confirm copies are restorable and untampered. Yet **an intact backup may still hold expired or deleted data**. Never equate integrity PASS with privacy PASS.

### 18.3. Backup Catalogs Also Have Retention

Catalogs can contain resource paths, tenant names, or person-linking IDs. Limit fields/detail, read permissions, and metadata retention per operational/accountability needs.

## 19. Object Storage Versioning: Deleting an Object Leaves Versions Behind

Certificates, CSV exports, or attachments in object storage may involve **versioning, lifecycles, replication, and object locks**. Each feature carries specific effects.

### 19.1. Operation Timeline

~~~text
PUT object v1: certificate_learner_24.pdf
PUT object v2: certificate_learner_24.pdf (updated)
DELETE current object name
    -> May create delete marker depending on versioning behavior
Noncurrent v1/v2:
    -> May persist and remain readable by permissions/version ID
Replication target:
    -> May hold separate policies/lifecycles
Backup/archive tier:
    -> May hold yet more copies
~~~

This example illustrates **multi-version risk**, not specific provider syntax.

### 19.2. Object Checklist

- Which object versions still exist?
- Are delete markers and noncurrent versions present?
- Do lifecycle expiration rules cover each version type?
- Does replication keep copies in other buckets/regions?
- Do object locks/legal holds block deletion?
- Which previews, thumbnails, CDN caches, or exports relate?
- Are active signed URLs still permitting downloads?
- Have recipients downloaded copies, and what are recall limits?
- What is the evidence of deletion/expiry/exception?

### 19.3. Prefix Deletions Need Exact Scope

Never wipe `tenant-A/*` because one user withdrew a request if other records remain valid. Use metadata, permissions, and controlled resource/subject/purpose-scoped deletions.

## 20. Cryptographic Erasure: Powerful Option, Not “Magic”

Deleting or disabling encryption keys can render encrypted data undecipherable under specific technical conditions. Verify **which copies the key protects, whether others hold backups/keys, and whether plaintext lingers**.

### 20.1. Conditions Commonly Requiring Review

| Condition | Question |
| --- | --- |
| Encryption coverage | Were all target copies actually encrypted beforehand? |
| Key granularity | Key per person, per object, or entire backup? |
| Key copies | Do recovery copies, escrow, KMS replicas, or wrapped keys exist? |
| Caches/plaintext | Are decrypted copies in RAM, temp files, logs, or other snapshots? |
| Destruction authority | Who decides, and are destructive errors blocked? |
| Verification | What evidence proves key deletion and unrecoverability? |
| Recovery duties | Does key destruction break retainable records? |
| Vendors | Who manages keys, and can they decrypt other copies? |

### 20.2. Destroying Shared Keys Causes Unintended Data Loss

Never wipe a backup-wide master key for one erasure request if it destroys data needed by thousands of others. Subject-level crypto-erasure requires **pre-designed key hierarchies/wrapping and data partitioning**, not retroactive hacks.

### 20.3. Scope Media Sanitization Standards Accurately

NIST media sanitization guidelines serve as references for selecting media disposal methods and verification. Still, **multi-copy cloud backups, keys, and legal duties** need separate evaluation; a drive-shredding certificate does not prove another vendor erased bucket objects.

## 21. Tapes, Physical Media, and Media Disposal

Some systems keep offline backups on magnetic tapes, removable HDDs, or media shipped to vaults.

### 21.1. Inventory and Chain-of-Custody Requirements

- Media ID, version, and data sources.
- Owner, custodian, storage location.
- Creation/vault-entry timestamps.
- Retention/holds and inspection schedules.
- Encryption, key management, authorized holders.
- Transport and handoff records.
- Expiry schedules and disposal methods.
- Destruction certificates/contacts where needed.
- Clones/copies of the media if any.

### 21.2. Never Mark “Destroyed” Upon Vault Transfer

Shipping tapes off-site, tagging `expired`, or deleting from inventory **does not equal physical destruction**. Confirm execution matching technology, media, and obligations.

### 21.3. Media Destruction and Overlapping Subjects

Media often bundles data from many people and record classes. Physical destruction fits when all contents expire; otherwise, migrate or retain valid recoverability beforehand under authorized decisions.

## 22. Backup/Archive Vendors and Subprocessors

Backups may be managed by cloud providers, managed backup services, off-site vaults, or recovery vendors. Classify each link by **actual legal role and concrete processing**, never defaulting to “vendor = processor” everywhere.

### 22.1. Items for Assessments/Agreements

- Backup/archival datasets and personal data categories.
- Storage locations, processing regions, and remote support access.
- Purposes, retention, retention locks, and recovery policies.
- Encryption, KMS, key management, and restore permissions.
- Replicas/cold tiers and relevant subprocessors.
- Deletion/return mechanisms, granular deletion support, and limitations.
- DSAR/withdrawal support and anti-resurrection workflows.
- Per-destination outcomes and verification evidence.
- Incident notifications and investigation coordination.
- Return/delete upon service termination; handling residual backups.
- Audit rights or suitable assurance info without demanding others' raw data.
- Notice/terms when vendors change locations, products, or subprocessors.

### 22.2. Default Provider Retention Does Not Replace Organizational Decisions

A backup service defaulting to “keep X days” must be assessed for **alignment with purpose, law, contracts, and delete/restore capabilities**. Never treat default settings as legal justification.

### 22.3. Vendor API Statuses

`DELETE_ACCEPTED`, `DELETION_APPLIED`, `COPY_EXPIRED`, and `VERIFIED` carry distinct meanings. HTTP 202 or an “acknowledged” email proves intake only within its semantic bounds.

## 23. Cross-Border Transfers in Backups and Archives

Backups/DR commonly sit in **different regions** for resilience. Archives may likewise reside in foreign object storage or vendors.

### 23.1. Document Location per Copy

| Component | Location to Inspect |
| --- | --- |
| Primary DB | Primary storage and processing region |
| Backup store | Bucket/snapshot regions and cross-region replication |
| DR target | Recovery region and operating legal entity |
| Backup catalog / control plane | Metadata and admin tooling |
| Vendor support | Remote access scope and recipients |
| Archive system | Storage, search/index, processing compute |
| Tape / off-site vault | Physical facility and custodian entity |
| Temporary restore environment | Compute, logs, temporary copies |

### 23.2. Selecting a Storage Region Does Not Lock Every Flow

Managed backup services may run **metadata, telemetry, support, and subprocessors** outside the storage region. Inspect service docs, contracts, and configs rather than trusting datacenter labels alone.

### 23.3. Assess Transfer Obligations Separately

Foreign backups can trigger cross-border transfer rules; encrypting backups does not remove all duties. Under GDPR, Chapter V assessments may apply; for Vietnam-related data, check active regulations and specific context.

## 24. Legal Holds: Valid Preservation Must Remain Scoped

During disputes, legal orders, or valid preservation duties, certain records require holding beyond normal retention. Yet **not every profile and copy** gets locked indefinitely.

### 24.1. Minimum Hold Attributes

~~~yaml
hold_id: HOLD-EXAMPLE-015
case_ref: restricted-approved-case
authorized_owner_ref: legal-hold-authority
reason_category: SPECIFIC_BASIS_REQUIRES_APPROVAL
subject_scope_refs:
  - restricted-subject-ref
dataset_scope:
  - transaction_evidence
  - specific_support_case_attachment
storage_targets:
  - restricted_archive
  - backup_copies_requiring_review
allowed_purposes:
  - defined_case_preservation
prohibited_uses:
  - marketing
  - unrelated_analytics
state: ACTIVE_PENDING_PERIODIC_REVIEW
review_trigger_ref: APPROVED_EVENT_OR_INTERVAL
release_conditions_ref: APPROVED_LEGAL_DECISION_REQUIRED
evidence_ref: restricted-hold-record
~~~

Illustrative example only. Holds require **authority, basis, scope, review dates/triggers, data protections, and release workflows**.

### 24.2. WORM Is Not Always Suitable for Legal Holds

A hold on two documents does not justify locking full backups of millions of learners into irreversible immutability. **Partition data/copies and scope holds per object/purpose** wherever feasible.

### 24.3. When Holds Expire

Systems must **re-evaluate standard retention**, adjust access, and run end actions—never leaving `hold=true` forever due to missing automated reminders.

## 25. Delete/Return on Contract Termination and Archive Migration

When LearningHub switches backup vendors or record archives, data briefly lives in **both old and new systems**.

### 25.1. Exit Plan Coverage

1. Affected datasets and restore points.
2. Cutoff time for stopping new backups at the old vendor.
3. Export, import, and package reconciliation privileges.
4. Encryption, key transfer, or key retirement.
5. Valid retention/holds requiring keeping specific copies.
6. Deletion/return of copies and subprocessors per terms.
7. Temporary migration copies, logs, and reports.
8. IAM/API keys and hardware access post-cutover.
9. Restore capability and privacy gates at the new vendor.
10. Evidence of old-copy handling or retention; owners for exceptions.

### 25.2. “Data Migrated” Differs from “Deleted from Old Vendor”

Successful migration does not prove the old vendor wiped snapshots or cold tiers. Issue **separate end-action requests and reconcile**.

### 25.3. Do Not Delete Recovery Backups Prematurely Pre-Cutover

Wiping old backups before verifying new recovery readiness risks losing active users' data. Balance availability and storage limitation via **justified decisions**, avoiding indefinite “just-in-case” retention.

## 26. Deletion Evidence and Audits: Measure Real Outcomes

A `backup deletion complete` report is useless without specifying **which copies, sources, methods, and exceptions**.

### 26.1. Sample Outcome Record

~~~json
{
  "deletion_case_id": "PRIVACY-CASE-EXAMPLE-305",
  "tenant_ref": "school-a",
  "subject_scope_ref": "restricted-ref-24",
  "policy_version": "2026.11",
  "decision_ref": "approved-rights-decision",
  "targets": [
    {
      "target": "primary_profile_db",
      "state": "APPLIED",
      "verified_at": "2026-11-30T03:30:00Z"
    },
    {
      "target": "certificate_archive",
      "state": "APPROVED_EXCEPTION_WITH_RESTRICTED_ACCESS",
      "review_ref": "restricted-retention-decision"
    },
    {
      "target": "immutable_dr_snapshot",
      "state": "LIFECYCLE_AND_RESTORE_GUARD_IN_FORCE",
      "verification_ref": "dr-test-evidence"
    },
    {
      "target": "backup_subprocessor",
      "state": "PENDING_VENDOR_EVIDENCE"
    }
  ],
  "overall_status": "PARTIAL_WITH_OPEN_TARGETS",
  "full_personal_payload_logged": false
}
~~~

Synthetic data. `LIFECYCLE_AND_RESTORE_GUARD_IN_FORCE` **does not mean snapshots were deleted** or retained lawfully; attach assessment/condition evidence and actual expiry tracking.

### 26.2. Useful Evidence Items

- Approved rights and deletion-scope decisions.
- Data maps and restore-point/archive inventories.
- Backup lifecycle config versions and timestamps.
- Object/version deletion events.
- Scoped vendor confirmations.
- Key destruction evidence where crypto-erasure applies.
- Restore-to-quarantine tests replaying newer decisions.
- Legal hold review schedules and results.
- Cleanup jobs for temporary restore disks.
- Snapshot/copy expirations and catalog reconciliation.
- Incident findings and discrepancy remediations.

### 26.3. Never Log Full Profiles to Prove Deletion

Audit logs must omit names, emails, grades, certificates, or raw PII-bearing manifests whenever references work. Audits also need **access controls, retention, and owners**.

## 27. Internal Metrics and SLOs: Never Replace Statutory Deadlines

Metrics uncover risks yet never prove compliance alone.

| Metric | Tracks | Does Not Automatically Prove |
| --- | --- | --- |
| Snapshots past approved retention | Backup lifecycle backlog | Every subject handled per rights |
| Restore points lacking owners | Governance gap | Other copies have valid policies |
| Immutable backups nearing expiry | Cleanup/renewal needs | Extension is permitted |
| % restore drills checking deletion ledger | Anti-resurrection coverage | All DR scenarios are safe |
| Time from request to per-target outcome | Workflow latency | Universal statutory SLA met |
| Pending vendor targets | Processor reconciliation | `Accepted` equals `Applied` |
| Overdue archive records | Archive delete/anonymize backlog | All legal holds are valid |
| % crypto-erasure evidence confirmed | Key-disposal verification level | Zero plaintext/copies remain |
| Re-import incidents of deleted data | Anti-resurrection effectiveness | All sources inspected |
| Uncleaned temp restore volumes | Unmanaged staging data | Authority to keep those volumes |

### 27.1. Small Bugs Can Cause Major Harm

One unguarded snapshot exposing vulnerable-group sensitive data outweighs thousands of harmless copies delayed briefly. Prioritize by **harm to individuals and obligations**, not raw item counts.

### 27.2. SLOs Need Escalation Paths

When restore guards fail or vendors miss lifecycle confirmations, workflows need **owners, blocking states, remediation steps, and continuation decisions**, not ignored daily alerts.

## 28. RACI for Backup Deletion and Archive Disposal

| Deliverable | Illustrative A | Illustrative R | C / I |
| --- | --- | --- | --- |
| Define dataset purposes/retention | Processing / Data Owner | Data Governance | Privacy, Legal |
| Assess erasure rights and exceptions | Privacy Rights Owner | Rights Team | Legal, Service Owner |
| Design backup/DR policy | Infrastructure Owner | SRE / Backup Platform | Security, Privacy |
| Delete active/restore-state data | Service Owner | Engineering + Data Platform | Rights Team |
| Delete/restrict archive records | Archive / Records Owner | Archive Operations | Legal, Privacy |
| Manage immutable/WORM or holds | Authorized Governance Owner | Legal + Backup Admin | Privacy, Security |
| Build deletion ledger & restore barrier | Engineering / Platform Owner | SRE + Engineering | Privacy, Security |
| Run privacy-gated DR drills | DR Owner | SRE + QA | Security, Privacy |
| Track vendors/subprocessors | Vendor Relationship Owner | Vendor Operations | Legal, Privacy |
| Key management & media sanitization | Security / Infra Owner | KMS / Operations Team | Privacy, Legal |
| Audit/outcome reconciliation | Control Owner | QA + Data + Operations | Rights Team |
| Handle data resurrection incidents | Incident Owner | Security + Privacy + Engineering | Legal |

This is an **internal coordination table**, never transferring legal entities' statutory liabilities onto internal job titles.

### 28.1. Separate RESTORE Privileges from Data Viewing

DR operators do not automatically need read access across all user profiles. Restore into restricted zones, enforce dual control for sensitive cases, and apply matching audits/approvals.

### 28.2. Only Authorized Roles Approve Exceptions

SRE knows backups lack granular deletes, yet cannot unilaterally declare that a legal exemption against subject rights. Legal/Privacy must assess law, scope, and safeguards alongside engineering to choose compliant paths.

## 29. Technical and Governance Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Delete in primary DB | Conclude primary handled only; never claim all backups |
| Snapshot taken pre-deletion | Old copy inventoried; clear policy/restore guard |
| Incremental chain on full base | Do not purge chunks breaking valid restore points |
| Backup retention shortened | Existing copies reviewed separately from new configs |
| Object versioning enabled | Noncurrent versions and delete markers verified |
| Replicated object in secondary region | Replica lifecycle and access verified |
| WORM lock until date X | Authority, scope, and review decided pre-lock |
| Unauthorized staff creates legal hold | Rejected; no indefinite holding |
| Legal hold released | Retention and end action re-evaluated |
| Subject deleted from archive | Archive metadata/index/previews reconciled |
| Archive holds mandatory records | Scoped retention only; restricted access and review |
| Old snapshot restored | System enters quarantine; blocked from users |
| Deletion ledger down during restore | Block release or enforce equivalent approved safeguard |
| Old UPSERT replays after newer DELETE | Profile does not resurrect in DB/search |
| Rights decision arrives mid-restore | Watermarks/barriers enforce latest state |
| Post-restore worker emits vendor events | Outbound blocked until privacy gate passes |
| Backup catalog diverges from objects | Reconciled and discrepancies resolved |
| Shared backup key destroyed for one user | Blocked to protect needed others' data |
| Per-object crypto-erasure | Coverage, key copies, and plaintext verified |
| Temp restore files left behind | Cleanup and permissions/TTLs verified |
| Offline tape recovery | Chain of custody and privacy gate still run |
| Vendor returns HTTP 202 | Never marked deletion verified |
| Subprocessor keeps un-inventoried copy | Incident/gap review; never claim complete |
| New storage region added on DR failover | Data map and transfer review applied |
| App rollback via old snapshot | Does not revive stale rights/consent states |
| Deletion audit logs full PII | Detected and minimized per policy |
| Archive exposes search to normal roles | Enforce row/field/purpose or access limits |
| Wiping all snapshots for one user request | Blocked to protect valid other-purpose data |
| Archive file signed URL expires | Not treated as object deletion |
| Vendor exit completes | Old copies, subprocessors, keys, exceptions verified |
| DR availability test passes | Still requires privacy/rights release gate |
| Legacy backup outside inventory | Finding, owner, and remediation before coverage claims |
| DSAR answered | Response claims only evidenced scope |

### 29.1. Conditions for Test PASS

Record: synthetic dataset/tenant, restore point, policy version, relevant law/decision ref, tools/versions, environment, timestamp, actions, expected/actual, per-destination results, owner, and test limits. Never use real personal data solely for testing where synthetic fixtures and controlled decision references work.

### 29.2. Negative Tests Matter More Than One Clean Restore

Test **broken ledgers, delayed events, conflicting policies, unknown copies, unauthorized holds, or operators bypassing gates**. These defects never appear when simply restoring and logging in cleanly.

## 30. LearningHub Capstone Scenario: Deletion, Evidence Retention, and DR

### 30.1. Hypothetical Architecture

LearningHub serves `School-A` and `School-B` with:

- `learner_profile` and `course_progress`.
- Search index, cache, and warehouse.
- Managed DB with full/incremental/PITR backups.
- Versioned object storage for certificates.
- Transaction archive and select support cases.
- Analytics vendor and off-site backup provider.
- Second-region DR site.
- Dedicated Privacy Rights Workflow and deletion ledger.

### 30.2. Request from Learner L-24

L-24 requests valid data erasure and account closure. Rights Team verifies and inspects:

- Profile, progress, and events lacking retention basis.
- Certificate potentially serving separate purposes/duties needing review.
- Transaction records potentially under sector statutory retention.
- Disputed ticket potentially under a narrow approved hold.
- Analytics events and derived vendor records needing instructions/reconciliation.
- Old backups holding source-deleted data.

**Never conclude all data classes must be wiped together or kept together.**

### 30.3. Step 1 — Scope per Dataset

| Dataset / Copy | Illustrative Decision | Required Controls |
| --- | --- | --- |
| Active profile | Delete/restrict per decision | DB, replicas, cache, and index |
| Raw lesson events | Delete on end-of-purpose/eligibility | Warehouse, broker, vendors |
| Certificate file | Assess preservation/verification purpose | Archive rights, file versions, links |
| Transaction records | Retain strictly needed subset per law | Field/access limits, expiry review |
| Dispute attachment | Narrow hold if approved | Restricted archive, case reference |
| Database backups | Govern via policy and duty analysis | Snapshot inventory, expiry, restore gate |
| Backup logs / PITR | Part of restore path | Separate lifecycle, anti-resurrection guard |
| Vendor / off-site copies | Per contract/instructions | Evidence and region/subprocessor review |

### 30.4. Step 2 — Execute and Verify Active Data

Engineering deletes per decision scope at authoritative sources, updates rights, halts ended purposes, emits events to index/warehouse/vendors, and reconciles. Return **`PRIMARY_APPLIED`** only after primary completes—never `ALL_COPIES_DELETED`.

### 30.5. Step 3 — Govern Backups

SRE inventories existing snapshots:

- `BK-A`: predates deletion decision.
- `BK-B`: postdates deletion decision, yet may hold logs or other data.
- `BK-C`: off-site/immutable under evaluated policy.

For each copy, document:

1. Data/purposes and sources.
2. Valid duration/exceptions.
3. Granular deletion capability vs. lifecycle handling.
4. Encryption/permissions and usage limits.
5. Permitted restore paths.
6. Current restore-guard version.
7. Expiry or end-action evidence.
8. Owner and follow-up.

If a snapshot cannot be erased under applicable duties, open **legal/privacy/engineering remediation** rather than marking “technical limitation – done.”

### 30.6. Step 4 — DR Drill Before Authorizing Release

SRE restores `BK-A` into quarantine. L-24 appears in the restored DB—**expected in historical snapshots**. However:

- Outbound integrations stay blocked.
- Latest deletion ledger loads from trusted storage.
- L-24's deletion/restriction decision replays.
- Old class relationships and permissions reconcile.
- Search/indexes/queues update to current state.
- Tests confirm L-24 is unservable within decided scope.
- Only upon gate PASS does controlled cutover proceed.

Success is not “the snapshot lacked L-24,” but rather **assessed backup controls satisfy duties and restores cannot resurrect disallowed data**.

### 30.7. Step 5 — Hypothetical Incident

During a drill, a snapshot is restored and a warehouse job auto-runs before the privacy gate completes, re-ingesting L-24's old events into analytics.

Required actions:

1. Block re-ingestion flows and restrict warehouse permissions.
2. Identify data, subject count, destinations, and timeframe.
3. Classify privacy/security incident and applicable obligations.
4. Re-delete/restrict per decision; reconcile downstream consumers.
5. Add warehouse/ETL to **downstream paused until gate PASS**.
6. Fix runbooks and policy-as-code.
7. Test replay, concurrency, failures, and staging/DR.
8. Record evidence, owners, and root cause.
9. Audit similar restores/migrations.
10. Keep case open until vendors and targets verify.

### 30.8. Step 6 — Truthful Response

An appropriate internal report might state:

> “In-scope records were processed across verified operational datastores. Certain historical backups are governed under corresponding retention and exception reviews with restricted access and tested restore guards. Copy inventories, vendor statuses, and items lacking completion evidence are tracked separately.”

This is **illustrative phrasing**, not a universal DSAR legal template. If backup retention violates applicable obligations, never use such wording to mask gaps.

## 31. Practical Exercises

### Exercise A — Delete vs. Expiry

An admin claims: “I deleted the bucket object, so every certificate copy vanished.” The bucket uses versioning, replication, and Object Lock.

Identify:

1. What does a delete marker mean in actual configuration?
2. Can older versions still be read via other permissions?
3. Where do bucket replicas and backups sit?
4. Does Object Lock permit deletion before expiry?
5. What about files downloaded via URLs or email?
6. Which evidence items must be collected?
7. What is the accurate statement of deletion status?

### Exercise B — Designing a Restore Gate

Snapshots occur at 01:00; a valid deletion applies at 10:00. At 15:00, DR requires restoring the 01:00 snapshot.

Design:

- Where the independent deletion ledger lives.
- How post-snapshot decisions are identified.
- Quarantine access/network policies.
- Idempotent replay/ordering.
- Barriers against new pre-cutover decisions.
- Blocking stale queues/events.
- Tests confirming deleted profiles remain unserved.
- Evidence and release-approval criteria.
- Fallback if the ledger is unreachable.

### Exercise C — Evaluating a Backup Exception

A vendor claims: “All backups are immutable, so we can keep them indefinitely without handling individual deletion requests.” Analyze:

- Why technical limits do not automatically create legal exemptions?
- How backup purpose and retention are determined?
- Can data be partitioned/minimized or technology changed?
- What permissions, encryption, and restore safeguards are needed?
- In which subprocessors/regions do backups reside?
- When must you escalate instead of closing the ticket?
- What evidence proves backups expired or followed decisions?

### Exercise D — Reading a Per-Target Report

~~~json
{
  "primary_db": "APPLIED",
  "active_search": "APPLIED",
  "archive_record": "LEGAL_REVIEW_PENDING",
  "offsite_backup": "IMMUTABLE_UNTIL_APPROVED_DATE",
  "backup_vendor": "ACCEPTED",
  "restore_guard": "NOT_TESTED",
  "overall": "PARTIAL"
}
~~~

Answer:

1. Can you say “deleted everywhere”?
2. Which states are not completion proof?
3. Who must review archive and immutability?
4. Can production reopen from a pre-decision snapshot?
5. What evidence is missing before closing the task?
6. How should subject communication reflect unverifiable aspects?

### Exercise E — Choosing a Disposal Method

A system encrypts backups with **one single shared key** across all tenants. One user requests erasure. Operations suggests deleting the shared key.

Analyze: impact on others' backups, recovery needs, lingering plaintext/backup keys, future granular-key designs, risk mitigations, and authorized decisions.

## 32. Implementation Checklist for Deletion in Backups and Archives

### Scope and Obligations

- [ ] Distinguish backups, active replicas, archives, exports, and snapshots in data maps.
- [ ] Assign purpose, data category, owner, retention/criteria, and storage location per copy.
- [ ] Establish clear erasure/retention decisions per dataset, subject, and purpose.
- [ ] Evaluate laws, contracts, and retention exceptions before deciding.
- [ ] Avoid hardcoding universal statutory deadlines or default backup exemptions.
- [ ] Assess gaps when technical constraints block meeting obligations.

### Backups and Copy Disposal

- [ ] Inventory full/incremental/differential chains and PITR logs.
- [ ] List snapshots, replicas, regions, catalogs, versions, and subprocessors.
- [ ] Apply retention to old copies and restore-point generations per reality.
- [ ] Check object versioning, noncurrent versions, replication, and delete markers.
- [ ] Enforce authority, scope, and review limits on immutable/WORM/Object Lock.
- [ ] Conclude cryptographic erasure only after verifying coverage/keys/plaintext copies.
- [ ] Maintain chain of custody and suitable evidence for media sanitization/tapes.
- [ ] Never arbitrarily delete chunks/bases corrupting recoverable valid data.

### Archives and Derived Copies

- [ ] Define record classes, purposes, minimal fields, and dedicated archive lifecycles.
- [ ] Verify archive query/export permissions by tenant, case, record, and field.
- [ ] Trigger matching cleanup for metadata/indexes/previews/caches upon archive deletion.
- [ ] Scope legal holds narrowly with case IDs, authority, reviews, and releases.
- [ ] Block archive data from out-of-scope reuse.

### Recovery and Anti-Resurrection

- [ ] Restore old snapshots inside isolated environments with tight access and networks.
- [ ] Store post-snapshot rights/deletion decisions reliably for replay.
- [ ] Enforce source revisions, idempotency, and stale-event checks.
- [ ] Implement barriers/watermarks before promoting restored environments to production.
- [ ] Keep outbound integrations and consumers paused until gates pass.
- [ ] Restore tests verify current deletions, withdrawals, permissions, and tenant state.
- [ ] Temporary restored copies carry TTLs, owners, and cleanup evidence.
- [ ] Never declare systems safe if ledgers/policies are missing or tests fail.

### Vendors, Evidence, and Operations

- [ ] DPAs/instructions cover backups/archives, locations, subprocessors, and exits.
- [ ] Vendor `ACCEPTED` never confused with `APPLIED`/`VERIFIED`.
- [ ] Audits log per-target outcomes, decisions, versions, timestamps, and exceptions.
- [ ] Audits avoid duplicating full processed personal profiles.
- [ ] Monitors track overdue snapshots, overdue hold reviews, and pending vendors.
- [ ] Incident runbooks exist for restores resurrecting stale data.
- [ ] Ownership, RACI, periodic drills, and reviews trigger on vendor/policy/DR changes.
- [ ] Subject replies and internal reports claim **only evidenced scope**.

## Guiding References

- **GDPR — Regulation (EU) 2016/679:** [Official EUR-Lex text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), notably Article 5(1)(e) storage limitation, Article 5(2) accountability, Article 17 erasure under applicable conditions, Article 25 data protection by design, Article 28 processors, Article 32 security, and Article 89 specific retention safeguards.
- **European Data Protection Board (EDPB):** [Official guidance portal](https://www.edpb.europa.eu/) on data protection principles, individual rights, controller–processor relations, and GDPR governance. Always verify latest publications.
- **NIST SP 800-88 — Media Sanitization:** [NIST publication](https://csrc.nist.gov/pubs/sp/800/88/r1/final), serving as a starting point for data/media sanitization methods and verification; check **currently active revisions** and applicability limits for cloud, snapshots, and crypto-erasure.
- **NIST Privacy Framework:** [NIST documentation](https://www.nist.gov/privacy-framework) for data lifecycle governance, recipient relations, controls, and privacy risk assessment.
- **Cloud/backup vendor docs:** Product and exact version documentation on snapshot retention, object versioning/locking, replicas, backup chains, key management, expiration, and restore semantics. Docs for a different product cannot replace config evidence for your running system.
- **ISO/IEC 27001 and ISO/IEC 27701:** Reference standards on security, data, retention, media, and accountability; verify active versions and real applicability scope.
- **Vietnam:** Cross-check Personal Data Protection Law No. **91/2025/QH15**, implementing decrees, and sector-specific laws active at processing time. Erasure rights, retention duties, holding grounds, and processor responsibilities must be evaluated per activity and data class.

Sources here are educational; **no single backup guideline or DSAR answer fits every technology and jurisdiction by default**. Verify designs against real data, applicable duties, contracts, and production systems.

## Key Takeaways

**Deletion in backups and archives is a problem of copy lifecycles, rights, recovery, and evidence**, not one `DELETE` statement. **Backups serve recovery; archives serve record preservation**—both need clear retention, access limits, end actions, and owners. Immutable snapshots or backup chains may prohibit per-person edits; that is a **technical constraint needing evaluation**, never automatic permission for indefinite retention or blanket exemption from erasure. Never confuse **delete markers, snapshot expiry, catalog removal, encryption, key destruction, and physical sanitization**. Maintain inventories, reconcile copies, govern legal holds and subprocessors, and crucially engineer **restore-to-quarantine, deletion ledgers, revisions/tombstones, replay guards, and cutover barriers** so deleted data never resurrects. Finally, **report completion strictly within proven scope**, clearly stating copies bound by lifecycles, retention duties, or vendor outcomes, and continue remediating gaps failing privacy obligations.
