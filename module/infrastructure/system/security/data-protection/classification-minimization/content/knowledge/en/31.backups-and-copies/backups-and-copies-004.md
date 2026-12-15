# Backup retention

## Learning objectives

After this lesson, learners can:

- Explain **backup retention** (the retention period of backup copies), distinguishing it from **business-data retention**, **RPO**, **RTO**, archives, replication, high availability, legal hold, and deletion.
- Design backup retention periods aligned with **recovery purpose, operational needs, data classification, retention obligations, urgency, cost, and copy controllability**.
- Distinguish **full, incremental, differential, snapshot, continuous/PITR, transaction log/WAL, cross-region/offsite, and immutable backups**; recognize inter-copy dependencies during deletion.
- Build a **backup inventory** and lineage diagram to locate copies across databases, object storage, filesystems, SaaS, exports, CI/test, OCR/AI/RAG, and processor systems.
- Create **versioned and owned backup retention policies**, expiry schedules, hold checks, cleanup methods, retention locks, permissions, encryption keys, and disposition evidence.
- Explain why **deleting at the primary does not immediately erase data from immutable backups**, how to restrict backup usage, and how to reapply deletion policies on restore.
- Assess risks of **restoring deleted data, snapshots leaking PII/secrets, out-of-region copies, over-privileged backup accounts, ransomware, lost encryption keys, and indefinite retention**.
- Design **automated workflows, YAML policies, metadata/schemas, illustrative Python/SQL code, Mermaid diagrams, evidence matrices, synthetic tests, and operational metrics**.
- Reason accurately about **valid exceptions, legal holds, processor ACKs, immutability, backup chains, verification, and audits** without overclaiming.
- Apply the principle of **right data, right purpose, right duration, right storage location, and right recovery permissions** across the entire data lifecycle.

This lesson belongs to the **Backups and copies** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing classification and data minimization policies from inventory and sensitivity labeling to defining purpose/sharing scope, masking, collection limitation, retention, deletion, and protecting logs, copies, and test data. **Backup retention** brings these principles to the recovery layer: data may need backups for incident recovery, yet that **is not a license to retain every snapshot, version, and copy indefinitely or reuse them for arbitrary purposes**.

## 1. What is backup retention?

**Backup retention** is the policy defining **which backup copies are created and until when they are retained, based on what event/anchor, stored where, by whom, for which recovery purpose, under what conditions retention may be extended or deletion restricted**, and how the system enforces and verifies expiration.

A complete policy must answer:

1. **Scope:** which databases/tables, object stores/buckets/prefixes, filesystems, VMs, applications, SaaS, tenants, backup sets, and versions?
2. **Basis:** recovery from accidental deletion, ransomware, disaster, or a justified retention obligation?
3. **Classification:** does the backup contain public, internal, restricted, regulated, secret, or mixed data?
4. **Duration:** measured from creation time, backup cycle, workflow event, or legal/contractual anchor?
5. **Recoverability:** how far back are recovery points required, and at what RPO/RTO?
6. **Dependencies:** would deleting a given backup break restoration of any still-valid recovery point?
7. **Locations and copies:** which local/offsite/regional/air-gapped/immutable/processor copies exist?
8. **Protection:** encryption, keys, read/restore permissions, separation of duties, monitoring?
9. **Exceptions:** legal holds, incident preservation, immutable retention locks, outages?
10. **Disposition:** which copies are expired, eligible, delete-requested, purge-verified, or pending?
11. **Restoration:** are current deletions/ACLs/classifications reapplied before serving?
12. **Evidence:** which system records decisions, actions, outcomes, and remaining limitations?

### A scenario

An application receives ID document images, OCR text, and support cases. Images/OCR may only need to exist for a narrow purpose, while database backups for incident recovery follow a different retention policy. An older snapshot may contain images **already deleted from the primary** after the snapshot was taken.

This creates a **manageable tension**: one must not destroy backups required for a valid recovery obligation/design, yet one also must not open an old snapshot to **keep serving or reusing images whose purpose has ended**.

The solution requires **finite backup retention, restricted usage permissions, a deletion ledger, restore quarantine/reconciliation, and disposition evidence**, rather than claiming "primary deleted, therefore backup deleted too".

## 2. Distinguishing source-data retention from backup retention

| Concept | Core question | Example |
| --- | --- | --- |
| **Business-data retention** | For what purpose/obligation may a record exist/be served, and until when? | Verification image must be disposed once purpose and basis end |
| **Backup retention** | Which recovery copies/snapshots are kept and for how long for recovery? | Recovery points on an approved schedule |
| **Archive retention** | Which long-term records may be looked up for a specific purpose? | Evidentiary documents needing bounded retention |
| **Log retention** | Which operational/audit events are kept? | Authz decision metadata with its own expiry |
| **Export/copy retention** | How long do CSV/PDFs, share links, and recipient copies persist? | Temporary report file expiring per workflow |
| **Processor retention** | How do vendors retain inputs/outputs/backups? | OCR service per contract |
| **Retention hold** | Which subset must be temporarily preserved for an approved reason? | An evidence set in a dispute |
| **Deletion** | Which scope no longer has a retention basis, and how is it handled? | Primary delete, derived cleanup, backup lifecycle |

**One cannot derive a fixed backup retention period solely from the business retention of a record.** Conversely, a long backup schedule **does not grant permission to keep using source data whose purpose has ended**.

### Two distinct tests

- **Restore test:** from valid retained backups, can the service be recovered within technical targets?
- **Privacy lifecycle test:** after recovery, do deleted/revoked assets remain restricted or properly handled per policy?

A backup can **succeed technically on restore yet fail the data lifecycle** if it reopens deleted records.

## 3. RPO, RTO, and retention window: three independent axes

**Recovery Point Objective (RPO):** maximum acceptable data loss measured as the time interval between the recovered state and the failure, per established targets.

**Recovery Time Objective (RTO):** target duration for restoring a function/service after an incident.

**Retention window:** how long a backup/recovery point is retained so it remains selectable during recovery.

| Attribute | Governs | Does not automatically guarantee |
| --- | --- | --- |
| RPO | Capture frequency/mechanism, replication/log shipping | Long retention of historical recovery points |
| RTO | Restore process, data throughput, automation, dependencies | Permission to retain all old data |
| Retention | Maximum age/lifecycle of backup/recovery points | Fast restore or small RPO |
| Restore verification | Recovery point actually works | Recovered copy satisfies privacy/current ACLs |
| Privacy deletion reconciliation | Deleted data is not re-served | Fast recovery if restore workflow is poorly designed |

### Illustrative example, not a default standard

A system may target an RPO of 15 minutes, RTO of 2 hours, and 14-day recovery retention. That does not mean taking a **full backup every 15 minutes** or keeping every copy with identical structure; snapshots plus transaction logs/PITR can be used. Design must ensure real, auditable recovery points rather than just three numbers in documentation.

Do not confuse **backup retention** with **replica lag**: near-real-time replication aids availability, yet accidental deletion or ransomware can replicate immediately. Replicas generally do not replace isolated recovery copies where required.

## 4. Copy types and retention implications

| Type | Primary purpose | Risk when setting retention |
| --- | --- | --- |
| **Full backup** | Complete dataset at a point in time | Large volume, may contain raw/secrets |
| **Incremental backup** | Changes since an identified checkpoint | Chain dependencies, needs complete base/segments |
| **Differential backup** | Changes relative to full baseline | Restore requires matching full + differential |
| **DB snapshot** | Storage state at a point | Snapshot metadata/COW layers, delete semantics differ from full copies |
| **PITR/continuous backup** | Recover to any supported time point | Needs intact, time-aligned base + logs/WAL |
| **Transaction log/WAL backup** | Supports recovery/replication/PITR | Contains before/after data, has separate retention |
| **VM/image backup** | Host/environment recovery | May hold disks, secrets, caches, even other backups |
| **Filesystem backup** | File/folder recovery | Symlinks, permissions, metadata, and file versions |
| **Object versioning** | Retrieve earlier object versions | Delete markers do not remove all versions |
| **Cross-region/offsite copy** | Regional/disaster resilience | Data residency, recipients, keys, costs |
| **Immutable/locked backup** | Reduces unauthorized edit/delete risk | Lock periods hinder selective record deletion |
| **Air-gapped/offline copy** | Reduces online attack exposure | Inventory, state updates, and expiry lag |
| **SaaS-native backup/export** | Protects third-party app data | Requires verifying provider contract/restore/deletion capabilities |

Backups can **mix multiple tenants and classifications**. If a policy is set to the highest-risk dataset in the backup set, document the rationale and impact; never label a snapshot holding restricted documents as "internal".

## 5. Snapshots and backups are not always identical copies

A **snapshot** may be a copy-on-write, redirect-on-write, metadata layer, or logical volume image depending on the product. It usually creates fast recovery points yet may depend on underlying blocks/volumes and platform retention.

A **backup** usually implies a recovery copy created, stored, and managed on an independent schedule/workflow, often residing in a separate failure domain.

One cannot conclude from the word "snapshot" alone that it:

- Is independent of the source disk or region.
- Can restore if the source is completely lost.
- Has a finite configured retention.
- Excludes data deleted at the source.
- Can delete a single internal record.
- Is encrypted under an independent key.
- Cannot be deleted by production admin accounts.

### Questions to evaluate snapshots

1. Does the snapshot share the same failure domain as the source?
2. Which copy is the base, and what metadata references shared blocks?
3. When deleting a snapshot, are blocks freed immediately or pending refcount/GC?
4. Are there object locks, cross-region copies, or separate snapshot schedules?
5. Are there APIs to list snapshots/versions by asset, tenant, owner, and policy?
6. How do source keys, snapshot keys, and restore keys relate?
7. Does a new snapshot reflect transformed plaintext while logs still hold old versions?
8. Has restorability been verified in an isolated environment?

**Names are insufficient; rely on documentation and verified runtime behavior of the deployed technology.**

## 6. Backup chains: never mistakenly delete parts still needed for recovery

A **full + incremental chain** typically carries dependencies. For example:

```text
F0 (full, Sunday)
   -> I1 (incremental, Monday)
   -> I2 (incremental, Tuesday)
   -> I3 (incremental, Wednesday)
   -> I4 (incremental, Thursday)

Restoring Thursday requires F0 and the incrementals per that chain's mechanism.
```

Keeping only I4 while deleting F0 or I2 can render the corresponding recovery point **unrestorable**. For differentials:

```text
F0 (full)
   -> D1 (diff day 1, relative to F0)
   -> D2 (diff day 2, relative to F0)
   -> D3 (diff day 3, relative to F0)

Restoring D3 typically requires F0 + D3.
```

This is a conceptual model; backup products may use synthetic fulls, forever incrementals, block-level dedup, restructured chains, or other snapshot dependencies.

### Safe expiration rules

- Identify recovery points still guaranteed by policy.
- Build a **dependency graph** for each recovery point.
- Do not delete bases/segments required by retained recovery points unless a verified compact/rebase mechanism exists.
- Check log/WAL windows if PITR is supported.
- Wait for required copy/verification completion before deleting old sources.
- Check object locks and snapshot dependencies.
- Record evidence of recovery points removed or superseded during pruning.
- Test restoring a sample recovery point after cleanup.

**Backup retention is preserving verified recoverability**, not merely retaining files whose timestamps have not expired.

## 7. PITR, WAL, and log retention

**Point-in-time recovery (PITR)** typically requires an appropriate base backup and a sequence of transaction logs/WAL to replay up to a target timestamp. Therefore:

- A base backup may need retention past its "due" timestamp if still-valid recovery points depend on it.
- Log segments must not be pruned in ways that punch holes in the required recovery window.
- Log shipping/replication lag and archive completeness require monitoring.
- Logs can hold sensitive contents, before/after edits, or linkable references.
- WAL and traces differ; **transaction logs** must not be lumped into operational logs subject to ad-hoc deletion.
- Restores must verify engine/schema version compatibility, not just file existence.
- When restoring from an older point, reapply current deletion, restriction, revocation, and policy decisions before serving.

### Example PITR window logic

```text
Full backup F0: 2026-11-01 00:00
Archived logs: 2026-11-01 00:00 → 2026-11-08 00:00
Target restore: 2026-11-06 11:45

Timeline feasibility holds only if F0 + all needed logs
exist, are consistent, and are verified replayable.
```

A **gap in the middle of the log sequence** can defeat PITR even though the full backup still appears in inventory.

## 8. Retention schedules: rolling, tiered, and GFS

An organization may maintain multiple recovery-point tiers:

- Recent points at high granularity for operator errors.
- Sparser points for late-detected incidents.
- Offsite/isolated copies for disasters.
- Copies held for specific obligations, where justified.

**Grandfather-Father-Son (GFS)** commonly organizes retention tiers around daily/weekly/monthly checkpoints. It is a **scheduling pattern**, not a requirement to keep five copies or enforce fixed day counts.

### Illustrative policy example

| Tier | Recovery point selection | Illustrative retention | Purpose |
| --- | --- | --- | --- |
| Near-term | Daily or continuous | 14 days | Recover recent errors |
| Weekly | One point per week | 8 weeks | Late-detected defects |
| Monthly | One point per month | 6 months | Long-horizon incident assessment |
| Isolated | Per dedicated risk schedule | Per approved policy | Resilience if primary environment compromised |

**All numbers are illustrative assumptions only.** Actual settings require analyzing recovery goals, risk, sensitive data, cost, contracts, laws, and protection capability. Never assume six months suits every ID image or credential type.

### Avoid "accidental long retention"

A daily backup dropped from the daily tier may still be retained because it was promoted to weekly/monthly or cloned offsite. Check the **effective expiry of all physical and derivative copies**, not just the UI schedule.

## 9. Retention and RPO/RTO in a data classification model

| Data class/asset | Recovery scenario | Risk to evaluate |
| --- | --- | --- |
| Public assets | Easy content redeployment | May not need repeated raw backups |
| Internal config | Config recovery | Secrets may live in files if unseparated |
| Customer profile | Service continuity | PII and tenant boundaries |
| Restricted identity docs | Sensitive workflow handling | Backups hold images/scans, narrow purpose and holds |
| Payment-related records | Transaction recovery | Retention obligations and specialized access limits |
| Credentials/tokens | Config recovery | Rotated secrets linger in snapshots |
| Logs/traces | Investigation/observability | Raw requests, prompts, PII logged accidentally |
| AI/RAG index | Rebuild search results | Indexes hold linkable chunks/metadata |
| Synthetic test fixtures | Reproduce edge cases | Prefer easy regeneration, avoid production copies |
| Audit metadata | Explain decisions | User-linked evidence, separate retention |

### Do not classify solely by system name

A `logs` bucket may contain raw documents due to a logging bug. An aggregate dashboard may allow small-group personal inference. Backup policies must reflect **actual contents or worst-case in scope**, monitor drift, and apply corresponding protection.

## 10. Backup inventory: finding every copy

An adequate inventory tracks more than backup job names. Record:

| Field | Meaning |
| --- | --- |
| `backup_set_ref` | Backup set and management authority |
| `source_asset_ref` | Source and version/scope |
| `tenant_scope_ref` | Single tenant, multi-tenant, shared infrastructure |
| `classification_ref` | Justified highest label/compartment |
| `processing_activity_ref` | Purpose requiring the backup |
| `backup_type` | Full/incremental/diff/PITR/snapshot |
| `recovery_point_ref` | Guaranteed recovery point |
| `base_and_dependency_refs` | Required base/segments |
| `created_at` / `capture_window` | Point or capture window |
| `effective_expiry_at` | Expiry per policy/hold/copy tier |
| `policy_ref` / `version` | Approved rules |
| `storage_location_ref` | Account, region, vault/volume, media |
| `offsite_replica_refs` | Copies in other locations |
| `immutability_ref` | Retention lock/legal hold and status |
| `encryption_key_scope_ref` | Key hierarchy; no secrets stored |
| `restore_workload_ref` | Test/recovery mechanism |
| `verification_refs` | Backup integrity/restore tests |
| `deletion_ledger_ref` | Deletion state to replay on restore |
| `owner_ref` | Accountable owner |
| `processor_refs` | Third parties managing copies |
| `lifecycle_state` | Active/expired/hold/pending/purged... |

### Commonly overlooked places

- Backups operated in **another cloud account** managed by the DR team.
- Automatic snapshots taken prior to migrations/upgrades.
- Database clones for BI/debugging not registered as formal backups.
- Restore drills leaving test VMs/volumes behind.
- Exports to SFTP, email, reports, or laptops.
- KMS key backups and encrypted vault copies.
- SaaS provider backups, audit archives, and subprocessor copies.
- Log/trace servers holding raw requests, and backups of log collectors.
- Object versions, multipart remnants, temporary restore files.
- Backup metadata containing filenames, object paths, emails, or identifiers.

**Without an inventory, one cannot promise an expired backup has been cleared from every place actually storing it.**

## 11. Backup lineage and copy graph

```mermaid
flowchart TD
  SRC["Primary data: tenant/asset/classification"] --> JOB["Backup jobs + policy version"]
  JOB --> FULL["Full/snapshot base"]
  JOB --> INC["Incremental/differential segments"]
  JOB --> WAL["PITR/WAL archive"]
  FULL --> VAULT["Local backup vault"]
  INC --> VAULT
  WAL --> VAULT
  VAULT --> OFF["Offsite/cross-region vault"]
  VAULT --> IMM["Immutable/air-gapped retention"]
  VAULT --> DR["Restore test environment"]
  DR --> TEMP["Temporary DB, cache, indexes, logs"]
  OFF --> VEN["Provider-managed copies"]
  IMM --> HOLD["Retention lock/hold"]
  SRC --> DEL["Current deletion ledger + revoked grants"]
  DEL --> GATE["Restore reconciliation gate"]
  DR --> GATE
  GATE --> SERVE["Authorized serving only after verification"]
```

A single copy can spawn many child copies. For each node ask: **what data does it hold, why was it created, where does it currently live, what locks/holds apply, on what schedule is it cleaned up, and who verifies it?**

### "Deleted in vault A" does not prove vault B deleted it

Cross-region replication, archive tiering, immutable backups, DR test clones, and vendors can create **independent lifecycles**. Each copy needs evidence and an owner; if unverifiable, mark **UNKNOWN/PENDING** rather than assuming inheritance from primary.

## 12. Retention policies must have clear sources of truth

Policies should declare:

- **Owner/approver** and processing activity.
- Data assets/tenants/classification and recovery purpose.
- Target RPO/RTO alongside retention windows.
- Backup schedule and backup types.
- Chain/PITR dependencies, synthetic fulls/compaction if applicable.
- Offsite/region/provider, encryption, access controls.
- Immutable/locked retention and hold conditions.
- Approved restore destinations and current deletion ledger checks.
- Cleanup/expiry mechanisms and evidence.
- Exceptions, review cadence, version/effective date.
- Residual risks and cases where provider APIs lack selective deletion.

### Do not rely solely on policy names

Two backup jobs both labeled "30-day-retention" can behave differently because one vault applies a 90-day retention lock, a cross-region copy lacks expiry, or a snapshot is under a hold. **Effective retention** must be reconciled from actual configurations and copy states, not job names alone.

## 13. Immutable backups and tension with deletion

**Immutable backups** are built to block modification/deletion for a protection window, valuable against ransomware and admin mistakes. However, they can retain data deleted at the source post-snapshot.

### Distinguish three types of "cannot delete"

1. **Cannot delete due to valid retention lock:** the backup persists until the configured deadline or eligible condition.
2. **Cannot delete due to legal hold/obligation:** requires an owner/contract/valid basis and periodic review.
3. **Cannot delete due to technical error or missing permission:** treat as an issue to resolve, not labeled a "hold".

### Design principles

- Choose lock durations based on recovery need and obligations, avoiding habitually excessive spans.
- Check the product's actual **modes and ability to extend/shorten/remove retention locks**.
- Never promise immediate deletion of a copy under an unalterable immutable retention lock.
- Separate backup vaults/roles so users or production admins cannot easily mass-edit or delete.
- Maintain **restricted serving rights**, never using snapshots as a data lake for new operations.
- Record `backup_copy_pending` and policy expiry dates rather than marking "all copies deleted" without evidence.
- **Quarantine restores** and apply deletion ledgers to prevent old data re-emergence.
- Never copy held data into test environments merely for easier access.

### A paradox to balance properly

Setting a retention lock too short lets ransomware destroy backups before detection; setting it too long retains sensitive data and cost excessively. There is no universal default number: decide via **threat model, recoverability tests, classification, and obligations**, documenting the rationale.

## 14. Legal holds, incident investigations, and exceptions

Backups may fall under retention for an investigation, audit, or defined obligation. Yet a valid hold should record:

| Field | Purpose |
| --- | --- |
| `hold_ref` | Decision identifier |
| `authorized_owner_ref` | Authorized issuer |
| `reason_category` | Governed basis category |
| `backup_set_scope` | Backup IDs, time windows, assets/tenants |
| `effective_at` | When it begins |
| `next_review_at` | Next review checkpoint |
| `release_criteria` | When the hold may be lifted |
| `access_mode` | How permissions are restricted |
| `retention_exception_ref` | Relationship to original policy |
| `release_evidence_ref` | Release proof |
| `onward_copy_restrictions` | Prohibition on secondary use |

### Scoped holds, not indefinite

A hold covering one evidence set does not automatically hold every backup company-wide. When backups bundle multiple tenants, selective deletion may be impossible: evaluate **retaining the whole physical backup under tight controls**, adjusting future capture/segmentation schedules, and recording scoped exceptions. Equally, never actively destroy evidence still under preservation obligations just to run automated cleanup.

## 15. Data minimization at backup creation time

The easiest way to avoid retaining unnecessary raw data in backups is **not putting it into backups in the first place**, whenever consistent with recovery needs.

### Approaches

- Avoid writing raw PII into logs, as logs are backed up too.
- Separate ephemeral uploads, OCR scratch, and export staging from long-retention recovery data.
- Use dedicated object lifecycles for temporary files.
- Back up only fields/collections needed for valid functional recovery where supported.
- Place non-sensitive and restricted datasets into appropriate vaults/tiers.
- Separate keys and tenant boundaries to enable small-scope deletion/recovery.
- For BI/test, prefer synthetic or aggregated data over raw production backups.
- Exclude easily rebuildable caches from long-term backups unless justified.
- Scrub secrets: config backups should not hold unnecessary active tokens.
- Design trace/log allowlists so events do not copy request bodies.

### Caution: do not strip data required for consistent recovery

Minimization does not mean **dropping files/transaction logs the database needs to restore**. Test recovery; if information is mandatory for consistency, choose different retention, split data architectures, or compensating protections rather than producing unrecoverable backups.

## 16. Backup retention by tenant and compartment

Multi-tenant databases often back up as a whole cluster or shared volume. Challenges:

- One tenant has a short policy, another has a long one.
- One asset is under legal hold while others' purpose ended.
- One customer terminates a contract, yet snapshots mix multiple customers.
- Restoring for tenant A can leak tenant B's data without permission checks.
- Backup admins can read all tenants' data despite app-level row-level security.
- Cross-tenant incremental chains carry complex dependencies.

### How to design

1. Map **logical tenants/data classes** to **physical backup sets**.
2. Choose physical separation matching risk/cost—per-tenant, per-database, per-bucket, per-key, or shared with strict controls.
3. Explicitly document limitations if shared snapshots cannot selectively delete a tenant.
4. Enforce tenant/source authorization on restore and when serving restored data.
5. Never let tenant A select a restore containing tenant B into an environment A controls.
6. Use compartmented encryption/keys where beneficial and feasible.
7. Design post-contract-termination deletion/recovery workflows.
8. Test cross-tenant leakage across backups, restores, exports, logs, and indexes.

**Application row-level security does not constrain DBA/backup operator privileges.** Require separation of duties, audited access, and isolated restore environments.

## 17. Deleting primary data while backups still hold old copies

This is the core backup retention challenge in systems handling personal, confidential, or restricted data.

Suppose:

```text
T0: backup B0 is created, containing document DOC-X revision=7
T1: purpose of DOC-X ends, eligible for deletion per policy
T2: primary deletes DOC-X and writes deletion ledger revision=8
T3: B0 remains within retention window for incident recovery
T4: uncontrolled disaster restore from B0 → DOC-X reappears
```

**Primary deletion does not erase B0's contents.** If B0 lies within approved retention or an immutable lock, mitigations may include:

- Keep B0 **isolated** for legitimate recovery only, never as a routine query source.
- Restrict restore/read permissions and audit every access.
- Block serving or exporting from restored copies until **the deletion ledger and current access policies** are applied.
- Track `backup_copy_pending_expiry` and expire per schedule/holds.
- Consider backup architectures separating data/keys by asset for use cases requiring selective deletion.
- Claim **primary deleted, backup lifecycle pending** only within accurate scope.
- Verify recipient/offsite/processor copies individually; do not let B0's status represent all copies.

### Not every deletion right is absolute

Deletion, retention, and legal hold requirements may depend on laws, contracts, preservation duties, or competing subject rights. This lesson presents technical design; **it does not prescribe statutory retention periods** or authorize destroying evidence required to be preserved.

## 18. Restore gate: stopping old backups from resurrecting deleted data

A **restore gate** is the set of conditions verified before a recovered environment may serve data or send data outward.

```mermaid
flowchart TD
  B["Old backup/snapshot"] --> ISO["Restore in isolated zone"]
  ISO --> MAN["Load manifest + snapshot time + source revisions"]
  MAN --> LED["Fetch authoritative deletion ledger + hold + current labels"]
  LED --> APPLY["Reapply delete/restrict, grants revoke, tenant ACL"]
  APPLY --> REBUILD["Rebuild cache/search/BI/RAG and rotate secrets as needed"]
  REBUILD --> V{"Per asset/tenant/target verification passes?"}
  V -- "No / unknown" --> BLOCK["Keep serving closed; review/retry/incident"]
  V -- "Yes" --> APPROVE["Owner approves scoped release"]
  APPROVE --> LIVE["Open API/download/egress per permissions"]
  V -. "Evidence" .-> AUD["Audit metadata / restore run"]
  APPROVE -. "Approval" .-> AUD
```

### Critical sequence

1. Restore into an **isolated environment**, without public endpoints or unsanctioned outbound access.
2. Bind **backup set, recovery point, policy, tenant, and source revision**.
3. Fetch deletions, corrections, reclassifications, and grant revocations occurring after the snapshot from an authoritative source **not solely dependent on that snapshot**.
4. Apply these decisions before activating read APIs, file shares, data pipelines, or AI retrieval.
5. Rebuild or invalidate caches, materialized views, search indexes, and RAG chunks.
6. Re-verify authorization, tenant isolation, required retention holds, and secrets requiring rotation.
7. Run tests with synthetic tombstones and real authorized asset refs within review scope.
8. Record results/unknowns; open serving only when gate criteria are approved.
9. Monitor post-release state because delayed CDC/replay can re-introduce stale data.

### A critical mistake

If the **deletion ledger lives only inside the database being restored**, restoring an older snapshot erases deletion records created after the snapshot. Therefore maintain an **authoritative, durable, and appropriately protected ledger** or equivalent mechanism external to the rollback scope, with matching retention/integrity policies.

## 19. Deletion ledger and preventing stale replay

A deletion ledger may hold minimal metadata:

| Field | Role |
| --- | --- |
| `deletion_ref` | Approved decision |
| `tenant_ref`, `asset_ref` | Exact scope |
| `source_revision` | Version blocking stale updates |
| `decision_at` / `effective_at` | Decision and effective timestamps |
| `policy_ref` / `policy_version` | Governing basis |
| `hold_review_ref` | Evidence of retention obligation check |
| `target_scope_ref` | Primary, derived, export, backup restore |
| `replay_guard_ref` | Tombstone/current revision gating |
| `verification_refs` | Evidence of target outcomes |
| `ledger_retention_ref` | Metadata also has a lifecycle |

### Why revisions are needed

- Old snapshot holds `DOC-X revision=7`.
- Current deletion decision creates tombstone `revision=8`.
- Post-incident, a CDC consumer receives update `revision=7`.
- If the indexer picks "last event to arrive wins" without checking revisions, old data **resurrects**.
- If the indexer enforces monotonic revisions and tombstones are not pruned prematurely, the `revision=7` update is rejected.

**Never assume a larger timestamp means a newer version**, because clock skew, queue delays, or replays can invert event order across systems.

### Classifying restore states

| State | Conclusion |
| --- | --- |
| `RESTORE_STARTED` | Snapshot is being stood up |
| `ISOLATED_RESTORE_COMPLETE` | Recovery environment built, not yet released |
| `LEDGER_RECONCILIATION_PENDING` | Reconciling source/tenant/deletions |
| `RECONCILIATION_FAILED` | Serving blocked |
| `VERIFICATION_PASSED_WITH_SCOPE` | Target checks passed within scope |
| `RELEASE_APPROVED` | Authorized to serve data per permissions |
| `POST_RESTORE_MONITORING` | Monitoring stale replay and new copies |

Never use `RESTORED_SUCCESSFULLY` as proof of both recoverability and privacy. A backup can **restore successfully** while still prohibited from serving data.

## 20. Backup expiry vs. physical purge

A backup can pass through multiple states:

```mermaid
stateDiagram-v2
  [*] --> CAPTURE_REQUESTED
  CAPTURE_REQUESTED --> CAPTURED
  CAPTURED --> VERIFIED_USABLE
  CAPTURED --> FAILED_CHECK
  VERIFIED_USABLE --> ACTIVE_RETENTION
  ACTIVE_RETENTION --> EXPIRY_ELIGIBLE: Retention due
  ACTIVE_RETENTION --> HOLD_REVIEW: Hold/exception
  HOLD_REVIEW --> ACTIVE_RETENTION: Review keeps copy
  HOLD_REVIEW --> EXPIRY_ELIGIBLE: Released and due
  EXPIRY_ELIGIBLE --> DEPENDENCY_CHECK
  DEPENDENCY_CHECK --> BLOCKED_BY_CHAIN: Needed by retained points
  BLOCKED_BY_CHAIN --> DEPENDENCY_CHECK: Rebase/expire dependents
  DEPENDENCY_CHECK --> PURGE_REQUESTED: Dependencies clear
  PURGE_REQUESTED --> PROVIDER_PROCESSING
  PROVIDER_PROCESSING --> PURGE_VERIFIED: Verified per target
  PROVIDER_PROCESSING --> RETRY_PENDING: Error/unknown
  RETRY_PENDING --> PROVIDER_PROCESSING
  PURGE_VERIFIED --> [*]
  FAILED_CHECK --> [*]
```

### Terminology

- **Expiry due:** policy deadline reached; no action yet.
- **Eligible for purge:** no holds, chain dependencies checked.
- **Purge requested:** API/lifecycle mechanism invoked.
- **Deleted from listing:** current version hidden; underlying storage unknown.
- **Purge verified:** checked per target's method and semantics.
- **Physical media sanitization:** separate criterion; cannot be inferred from API success.
- **Backup retired:** no longer used for recovery; may remain pending archive/lock.
- **Exception/pending:** insufficient evidence to claim complete deletion.

Where providers use **garbage collection/dedup/compaction**, bytes may still be referenced by other copies even after one backup ID is deleted. Policies must define **verification objectives** without promising observation of every physical byte.

## 21. Retention tiers and effective expiration

A backup may simultaneously be tagged as a daily, weekly, or monthly restore point; furthermore, it may carry **lock_until**, holds, and offsite copies.

### Conceptual formula

```text
Effective expiry of a physical copy
  = the latest valid timestamp among:
    - applicable retention tiers,
    - lock/immutability constraints,
    - approved holds or preservation obligations,
    - dependencies of recovery points that must persist,
    - separate policies of offsite/processor copies (if any).

Actual purge completion
  != effective expiry timestamp
  (still involves scheduler, API, retries, GC, and verification).
```

Do not treat this expression as a formal function for every system. It highlights that **a copy can carry multiple constraints**, and real deletion must account for all of them.

### Tier overlap scenario

Backup B0, created 11/01, is tagged both weekly and monthly. The daily tier expired on 11/15, yet the monthly tier stays valid until another policy anchor. Daily cleanup **must not break the monthly recovery point** while the organization still has an obligation/need to retain it; equally, copies must not persist forever simply because no mechanism clears expired monthly tags.

## 22. Encryption, KMS, and backup key lifecycles

Backups often hold sensitive data retained inadvertently: PII, user profiles, tokens, database credentials, private keys, OCR text, or logs. Backup encryption is an essential layer, yet requires governing **keys, decryption rights, and recoverability**.

### Components

- Encryption at rest and in transit per environment/provider.
- Workload identities and least-privilege service roles.
- Key vault/KMS/HSM, key hierarchy, and unwrap permissions.
- Key rotation, key backup/recovery.
- Access logging for restores/decrypts.
- Separation of duties among production admins, backup retention, and key admins.
- Cross-region keys, replicas, and regional/contractual boundaries.
- Recovery mechanisms when keys are lost/rotated.
- Plans for handling keys when backups are purged.

### Crypto-erasure is not as simple as deleting one key string

**Cryptographic erasure** can render ciphertext undecryptable if associated keys can genuinely no longer be used/recovered and **no secondary plaintext/key copies exist**. However:

1. A key shared across multiple backups may still be needed by valid recovery points.
2. Key backups, wrapped keys, and old key versions can still allow recovery.
3. Applications/restore drills/processors may have produced plaintext exports.
4. Deleting keys prematurely destroys recoverability of data that must be retained.
5. Destroying a DEK does not erase physical ciphertext bytes.
6. Evidence of method, key scope, and outcome commensurate with the threat model is needed.

Never treat `key_disabled=true` as proof all data is erased; and **never destroy keys under active holds or recovery obligations without proper approval**.

## 23. Ransomware and retention: recovering without over-retaining

Common ransomware impacts on backups:

- Attackers delete backups using overly broad credentials.
- Automated snapshots capture **data already encrypted by ransomware**, while earlier clean recovery points have expired.
- Same account/role administers production and backup vaults.
- Backups fail to restore due to lost keys.
- Offsite copies replicate deletions or corruption.
- Misconfigured retention locks.
- Backup jobs fail while dashboards stay "green" by checking only schedule runs.
- DR tests create plaintext copies left uncleaned.

### Risk-based controls

- Separate failure domains and administrative privileges.
- Use appropriate immutable/offline copies and test them empirically.
- Monitor incident detection latency to size recovery windows.
- Keep enough recovery points to span corruption detection delays.
- Combine backup validation **with restore drills**.
- Test backup key recovery in a secure environment.
- Design finite retention locks with owners and reviews.
- Watch for unauthorized deletes/retention-policy edits.
- Clean up DR/test copies and log/credential exposures after drills.

**Long retention alone does not stop ransomware** if an attacker can wipe the vault or backups are already poisoned. Likewise, **immutability does not prove snapshots lack expired-purpose PII**; privacy lifecycles still apply.

## 24. Offsite, cross-region, and data residency

Copying backups to another region/provider can introduce:

- Data crossing geographic or accountability boundaries.
- Keys and control planes sitting in another account/region.
- Retention policies differing from the source.
- New processors/subprocessors.
- High transfer/deletion/restore costs.
- Differences in object locks, versioning, or restore semantics.
- Snapshot replicas persisting after source purge.
- Backup logs containing resource names/identifiers.

### Pre-copy checklist

1. Have recipient/processor and location been approved?
2. Does backup content have proper classification and tenant scope?
3. How are transport encryption and key control structured?
4. Does the offsite policy mirror duration or follow a **separate retention contract**?
5. Is the partner permitted to forward to other regions/subprocessors?
6. Are purge/expiry APIs, ACKs, and target evidence available?
7. On source deletion, how are offsite/processor copies reconciled?
8. When restoring elsewhere, do permissions/laws/contracts allow processing there?
9. How long do test/restore copies persist offsite?
10. Can drift be detected if providers or regions change?

A bucket inside a "company account" can still cross a **processing boundary**. Data residency and transfers must be reviewed by owners/privacy/legal under applicable rules, not inferred from service names.

## 25. Managed backups, SaaS, and processor responsibilities

SaaS and managed database providers may keep internal backups **that customers cannot directly view or selectively delete**. Avoid overpromising control.

### Questions for contract/architecture review

- How does the provider define backups, snapshots, restore points, and retention?
- Who sets retention, and can it be shortened/extended?
- Are there cross-region copies, support exports, incident backups, or subprocessors?
- Does the provider enforce immutable locks or backups disallowing selective deletion?
- When customer data is deleted at source, does it stay in backups until lifecycle expiry?
- Can it be evidenced that **backups are not used for other purposes**?
- Do restores apply current deletion/access controls and tenant isolation?
- At what point does API "deleted" reflect receipt, queue, primary, or all scoped targets?
- What do contracts specify for data return/deletion, retention exceptions, incidents, and attestations?
- Upon contract termination, how are remaining backups handled and tracked?

### An ACK is not comprehensive proof

```text
DELETE /resources/DOC-EXAMPLE-104 -> HTTP 204
```

This response **does not automatically** prove older versions, immutable copies, subprocessor logs, or restore snapshots are erased. Reconcile endpoint semantics and contractual evidence packages.

## 26. Backups of logs, traces, and audit evidence

A backup layer may capture all operational logs. If the application ever logged raw requests, OAuth tokens, SQL bind values, or AI prompts, log backups become a **second sensitive datastore**.

### Principles

- **Prevent raw data from entering logs at source**: structured allowlists, PII redaction, secret scrubbing.
- Audit events record **decisions/metadata**, never copying user dossiers.
- Classify log storage and backups by actual content, not merely the label "telemetry".
- Maintain separate owned log retention and backup retention.
- Upon finding raw data in logs, treat as an incident/data inventory drift.
- Inspect trace/span attributes, crash reports, APM vendors, log exports, and search indexes.
- Maintain policy for immutable audit evidence; **never delete evidence still under preservation obligations**, yet never use audit retention as an excuse to hoard full raw payloads indefinitely.
- Backups of log collectors must also be inventoried, protected, and expired.

### Safer logging example

```json
{
  "event": "backup_restore_failed",
  "restoreRunRef": "RESTORE-EXAMPLE-104",
  "backupSetRef": "BACKUP-SET-EXAMPLE-A",
  "reasonCode": "MISSING_REQUIRED_SEGMENT",
  "failureStage": "CHAIN_VERIFICATION",
  "rawPayloadLogged": false
}
```

Never log paths containing real emails/names, full connection strings, or secrets just to "debug easily". Use opaque refs with appropriately scoped mapping permissions.

## 27. Test/staging copies from backups: an easily forgotten spot

A restore drill can duplicate a production snapshot into:

- Test VMs/servers.
- Temporary DBs and object buckets.
- Search index caches.
- CI artifact storage.
- Developer workstations.
- QA CSV exports.
- Test environment logs/APMs.
- AI/RAG test pipelines or vendor sandboxes.

**These are new copies**, carrying their own purposes, permissions, classifications, retention, processing locations, and costs.

### Controlled test runbook

1. Use synthetic datasets for unit/integration tests whenever possible.
2. When a production-derived restore drill is necessary, obtain owner approval and a specific use case.
3. Restore in an isolated zone; grant no public endpoints or real recipient emails.
4. Reapply current deletion ledger, ACLs, and secret rotations.
5. Block raw production logging and unapproved test AI egress.
6. Record test copy inventory, owner, `expires_at`, and cleanup jobs.
7. Verify exact test results for consistency/RPO/RTO, privacy, and authz.
8. Destroy/govern test snapshots, caches, logs, and exports post-test.
9. Reconcile backups of the test environment itself.
10. Keep bounded metadata evidence, never raw datasets as proof.

A "PASS" restore drill **fails overall** if it leaves a server holding PII in an unmanaged tenant/tool for months.

## 28. Distinguishing backup, archive, export, replication, and deduplication

Concepts often grouped loosely as "copies" have different purposes:

| Mechanism | Use case | Key consideration |
| --- | --- | --- |
| **Backup** | Recovery from errors/incidents | Retention and restore chains |
| **Archive** | Justified historical storage, queryable | Controlled access, distinct purpose |
| **Replication** | Availability/synchronization | Errors/deletions can replicate |
| **Export** | Sharing/reporting/external processing | Recipient, field minimization, TTL |
| **Snapshot** | Point-in-time state capture | Platform-specific dependencies/retention |
| **Deduplication** | Reduce duplicate blocks | Logical deletion vs. shared physical blocks |
| **Cache** | Accelerate queries | TTL/invalidation, not a reliable backup |
| **Legal evidence** | Justified evidence preservation | Holds, chain of custody, special access |
| **Test fixture** | Software verification | Synthetic/isolated, cleanup |

A "30-day backup retention" policy **does not automatically cover** email attachments, CSV exports, vendor copies, or test clones. Governing them requires **their own copy inventories and lifecycle policies**.

## 29. Backup metadata and illustrative SQL inventory table

A metadata catalog may be maintained:

```sql
CREATE TABLE backup_copy_inventory (
    backup_ref            VARCHAR(80) PRIMARY KEY,
    source_asset_ref      VARCHAR(80) NOT NULL,
    tenant_scope_ref      VARCHAR(80) NOT NULL,
    classification_ref    VARCHAR(80) NOT NULL,
    policy_ref            VARCHAR(80) NOT NULL,
    policy_version        INTEGER NOT NULL,
    backup_type           VARCHAR(32) NOT NULL,
    storage_location_ref  VARCHAR(120) NOT NULL,
    base_backup_ref       VARCHAR(80),
    created_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    scheduled_expiry_at   TIMESTAMP WITH TIME ZONE,
    lock_until            TIMESTAMP WITH TIME ZONE,
    hold_ref              VARCHAR(80),
    lifecycle_state       VARCHAR(40) NOT NULL,
    last_verified_at      TIMESTAMP WITH TIME ZONE,
    owner_ref             VARCHAR(80) NOT NULL
);
```

This is an **illustrative schema**, lacking full RBAC, row-level security, dependency graphs, provider sync, normalization, indexes, FK/cycle checks, retention engines, or recovery points. `source_asset_ref` and `tenant_scope_ref` remain metadata potentially linkable to individuals.

### Querying candidates for review, not direct deletion

```sql
SELECT backup_ref, policy_ref, storage_location_ref,
       scheduled_expiry_at, lifecycle_state
FROM backup_copy_inventory
WHERE scheduled_expiry_at IS NOT NULL
  AND scheduled_expiry_at <= :approved_cutoff
  AND lifecycle_state = 'ACTIVE'
  AND tenant_scope_ref = :authorized_scope_ref;
```

**Warning:** these results list only **candidates per inventory columns**. They have not yet checked:

- Active external hold registries.
- Backup chain dependencies.
- Actual provider locks/immutability.
- Offsite/processor copies.
- Policy version changes.
- Concurrency with restores or cleanups.
- Missing metadata/schema drift.

Never wire this query straight into a `DELETE` command against the backup provider.

## 30. State machine for expiration and purge

A sound workflow:

1. **DISCOVER:** sync catalog with provider source of truth.
2. **EVALUATE:** retention policy and effective expiry.
3. **HOLD_CHECK:** preservation basis, exceptions, approver.
4. **CHAIN_CHECK:** restorability of still-valid recovery points.
5. **LOCK_CHECK:** provider immutability and snapshot versions.
6. **ELIGIBLE:** candidate cleared preconditions.
7. **PURGE_REQUESTED:** operation dispatched; outcome unproven.
8. **TARGET_RECONCILING:** local/offsite/version/key/processor checks.
9. **VERIFYING:** inspect target state per approved method.
10. **PURGED_WITH_SCOPE:** sufficient scoped evidence collected.
11. **RETRY/PENDING/EXCEPTION:** errors or limits remain; do not treat as success.

### Never break recoverability

An almost-expired backup that remains the sole base for a still-valid recovery point is **not immediately eligible for deletion**. It may need rebasing/synthetic full, waiting for dependents' retention to expire, or an authorized policy decision.

### Never allow low-privilege actors to force deletion

Only a **service/workload identity scoped by backup set, tenant, and operation** may enqueue purges after a policy decision. A user passing `forceDelete=true` must never bypass locks/holds.

## 31. Illustrative backup retention policy YAML

The configuration below is a **design blueprint for review**, not a file ready to drop verbatim into a backup product or cloud provider.

```yaml
backup_retention_policy:
  policy_id: BACKUP-RESTRICTED-CASE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: data-lifecycle-owner
  processing_activity_ref: ACT-CASE-RECOVERY
  classification_ref: RESTRICTED
  tenant_scope: authorized_tenant_sets_only

  purpose:
    - operational_recovery
    - approved_disaster_recovery
  prohibited_uses:
    - unsanctioned_analytics
    - developer_debug_raw_export
    - training_unapproved_ai_models

  targets:
    source_type: production_case_database
    backup_catalog_ref: CATALOG-CASE-DB
    include_test_snapshots: false
    source_schema_version_review: required

  recovery:
    rpo_target_ref: CASE-DB-RPO
    rto_target_ref: CASE-DB-RTO
    restore_test_policy_ref: RESTORE-TEST-CASE-DB
    require_chain_integrity: true
    require_pitr_continuity_when_configured: true

  tiers:
    - name: recent
      example_period: P14D
      selection: daily_recovery_points
    - name: weekly
      example_period: P8W
      selection: weekly_recovery_points
    - name: monthly
      example_period: P6M
      selection: monthly_recovery_points

  location:
    allowed_vault_refs:
      - VAULT-PRIMARY-APPROVED
      - VAULT-DR-APPROVED
    cross_region_review_required: true
    processor_contract_required: true

  protection:
    encryption_required: true
    kms_key_scope_ref: KEY-SCOPE-CASE-DB
    separate_backup_and_production_roles: true
    least_privilege_restore: true
    immutable_retention_ref: LOCK-CASE-DB-APPROVED
    lock_changes_require_owner_review: true

  expiry:
    inventory_sync_required: true
    hold_review_required: true
    check_dependency_graph: true
    check_provider_lock: true
    purge_provider_copies_individually: true
    require_target_verification: true
    fail_closed_on_missing_metadata: true

  restore:
    quarantine_required: true
    authoritative_deletion_ledger_required: true
    current_acl_and_label_reconciliation: true
    cache_search_rag_rebuild_check: true
    release_approval_required: true

  audit:
    metadata_only: true
    no_raw_data_or_credentials: true
    audit_retention_ref: BACKUP-EVIDENCE-RETENTION

  governance:
    reviewer_role: privacy-security-and-recovery
    approved_at: null
    approval_ref: null
    last_restore_test_ref: null
```

### Explanation

- `P14D`, `P8W`, `P6M` are **illustrative periods**, not legal answers or recommended defaults for all systems. Duration expressions like `P8W` vary in parser support across systems; **verify against real parsers and products** before deployment.
- `RPO/RTO` are **reference targets**, not proof that restores meet them.
- `hold_review_required` must reference an authoritative hold service, never trusting client flags.
- `check_dependency_graph` must evaluate full/incremental/PITR chains.
- `quarantine_required` prevents serving stale data before reapplying deletions.
- `approval_ref: null` shows the policy is **not yet approved**.
- Valid YAML alone executes nothing; it must be realized via **provider APIs, IAM, schedulers, checkers, and monitoring**.

## 32. Algorithm to evaluate backup expiration eligibility

A `PURGE` decision requires at least these checks:

```text
Input: backup_ref and authoritative inventory version

1. Verify actor/service authorization for this backup set.
2. Resolve policy version and processing purpose.
3. Confirm inventory/source/provider metadata are fresh.
4. Determine required recovery points/tier windows.
5. Resolve backup chain and dependent recovery points.
6. Check effective expiry, hold, and immutable lock.
7. Check in-flight restore/test/DR operations.
8. Resolve local, offsite, versioned, and processor copies.
9. Produce signed/approved purge plan with target references.
10. Execute via least-privilege provider APIs.
11. Collect provider receipts and verify per-target outcome.
12. Reconcile current inventory/recovery capabilities.
13. Report VERIFIED/PENDING/EXCEPTION with evidence.
```

### What must happen if a check fails?

- **Unreliable inventory:** do not purge blindly; review and sync catalog.
- **Hold service unreachable:** never assume no holds exist.
- **Recovery point still depends on it:** do not purge base; recompute chain.
- **Lock still active:** record `LOCKED_UNTIL` with evidence.
- **Restore in flight:** inspect active operation state; do not delete dependencies mid-run.
- **Offsite copy status unreadable:** record `UNKNOWN/PENDING`, never declare all copies deleted.
- **Provider timeout:** operation may have been accepted; perform **idempotent check/retry**, never blindly issue differing commands.
- **Current policy recently changed:** re-evaluate under active version; do not use stale cached approvals.

Fail-safe cleanup does not mean holding data forever on errors. **Pending items need owners, escalation, and resolution deadlines**, without destroying needed backups while unverified.

## 33. Python eligibility simulation: evaluate only, never delete data

The Python snippet below uses **simulated metadata** to verify basic retention and dependency logic. It does not connect to clouds, delete real backups, or replace legal hold reviews.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class ExpiryResult(str, Enum):
    KEEP = "KEEP"
    HOLD_REVIEW = "HOLD_REVIEW"
    LOCKED = "LOCKED"
    DEPENDENCY_BLOCKED = "DEPENDENCY_BLOCKED"
    ELIGIBLE_FOR_PROVIDER_REVIEW = "ELIGIBLE_FOR_PROVIDER_REVIEW"

@dataclass(frozen=True)
class BackupCopy:
    backup_ref: str
    policy_ref: str
    scheduled_expiry: datetime
    lock_until: datetime | None
    legal_hold_active: bool
    needed_by_active_recovery_point: bool
    inventory_fresh: bool

def decide_purge_candidate(
    b: BackupCopy,
    now: datetime,
) -> ExpiryResult:
    if now.tzinfo is None or b.scheduled_expiry.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")
    if not b.inventory_fresh:
        return ExpiryResult.HOLD_REVIEW
    if b.legal_hold_active:
        return ExpiryResult.HOLD_REVIEW
    if now < b.scheduled_expiry:
        return ExpiryResult.KEEP
    if b.lock_until is not None:
        if b.lock_until.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
        if now < b.lock_until:
            return ExpiryResult.LOCKED
    if b.needed_by_active_recovery_point:
        return ExpiryResult.DEPENDENCY_BLOCKED
    return ExpiryResult.ELIGIBLE_FOR_PROVIDER_REVIEW

t = datetime(2026, 11, 30, tzinfo=timezone.utc)

synthetic = BackupCopy(
    backup_ref="BACKUP-TEST-001",
    policy_ref="BACKUP-POLICY-TEST",
    scheduled_expiry=datetime(2026, 11, 20, tzinfo=timezone.utc),
    lock_until=None,
    legal_hold_active=False,
    needed_by_active_recovery_point=True,
    inventory_fresh=True,
)

assert decide_purge_candidate(
    synthetic, t
) == ExpiryResult.DEPENDENCY_BLOCKED
```

### Limitations to state clearly

- `inventory_fresh` is a demo input; production must verify consistently from catalog/provider.
- `legal_hold_active` must never come from a client; fetch a versioned authoritative hold decision.
- Boolean `needed_by_active_recovery_point` stands in for **dependency graph analysis** in this small example.
- Does not check provider object lock modes, target versions, in-flight jobs, offsite clones, or policy supersession.
- `ELIGIBLE_FOR_PROVIDER_REVIEW` **is not PURGED**, nor authorization for unattended deletion.
- Using UTC in demo code does not mean every business trigger uses UTC; align event-time/timezone semantics with policy.
- Do not treat this code as a production scheduler or claim it verifies all backup chains.

## 34. Java/Spring Boot: retention decisions and event orchestration

A Spring Boot application can separate three layers: **policy evaluation**, **durable purge requests**, and **target verification**.

```java
package example.backup;

import java.time.Instant;

public record AuthorizedBackupCandidate(
    String backupRef,
    String tenantScopeRef,
    String policyRef,
    int policyVersion,
    Instant scheduledExpiry,
    long inventoryRevision
) {}

public enum BackupRetentionDecision {
    KEEP,
    HOLD_REVIEW,
    LOCKED,
    CHAIN_DEPENDENCY,
    ELIGIBLE_FOR_PURGE_PLAN
}
```

Illustrative service:

```java
package example.backup;

public final class BackupRetentionService {
    private final BackupPolicyEngine policy;
    private final BackupPurgePlanRepository plans;
    private final BackupEventOutbox outbox;

    public BackupRetentionService(
        BackupPolicyEngine policy,
        BackupPurgePlanRepository plans,
        BackupEventOutbox outbox
    ) {
        this.policy = policy;
        this.plans = plans;
        this.outbox = outbox;
    }

    public String evaluateAndPlan(
        VerifiedWorkload actor,
        AuthorizedBackupCandidate candidate
    ) {
        // Policy engine must verify permissions, inventory, retention,
        // authoritative holds, locks, and recovery graph.
        BackupRetentionDecision decision =
            policy.evaluate(actor, candidate);

        if (decision !=
                BackupRetentionDecision.ELIGIBLE_FOR_PURGE_PLAN) {
            return plans.recordReviewDecision(
                actor, candidate, decision);
        }

        // In production: transaction and outbox must be consistent,
        // idempotency key bound to backup+policy+inventory revision.
        String planRef = plans.upsertIdempotentPlan(
            actor, candidate);
        outbox.enqueuePurgePlanCreated(
            planRef,
            candidate.backupRef(),
            candidate.inventoryRevision());
        return planRef;  // Plan created; not yet PURGED.
    }
}
```

Interfaces/classes are undefined; this code **does not compile standalone**. It illustrates boundaries:

- Do not let a controller accept `forcePurge=true` to bypass holds/locks.
- Do not call provider delete immediately before verifying permissions and dependencies.
- Do not claim deletion finished simply upon writing the plan/outbox.
- Execute under a **workload role scoped to backup set, tenant, and operation**.
- Recheck policy/locks/recovery dependencies at execution time against races.
- Audit metadata only; never serialize keys, DB dumps, or full provider responses.
- Use durable outcome handling, idempotency, and per-target verifiers.

## 35. Backup retention evidence: intent, execution, and verification

A YAML declaring `retention: P14D` is **intent**, not proof that backups expired or were purged.

### Evidence layers

| Layer | Example | Limitation |
| --- | --- | --- |
| **Policy/decision** | Policy V3, data owner approval, retention due, hold check | Action not yet performed |
| **Execution** | Provider delete request, response, retry/outbox event | May only be accepted/pending |
| **Verification** | Provider inventory/recovery-point checks, object-version status, restore test | Conclusion bounded by target, method, and timestamp |
| **Processor attestation** | Vendor confirmation per backup set, contract, copies | Must inspect scope/exceptions |
| **Reconciliation** | Local/offsite/lock/processor matrix | May retain pending/unknown entries |

### Illustrative audit metadata YAML

```yaml
backup_retention_audit:
  evidence_ref: BACKUP-EVID-EXAMPLE-104
  event_type: backup_retention_eligibility_checked
  event_occurred_at: "2026-11-30T10:00:00+07:00"

  asset:
    backup_ref: BACKUP-EXAMPLE-104
    source_asset_ref: CASE-DB-EXAMPLE-A
    tenant_scope_ref: TENANT-SCOPE-EXAMPLE-A
    classification_ref: RESTRICTED
    backup_type: incremental
    inventory_revision: 12

  policy:
    policy_ref: BACKUP-RESTRICTED-CASE-V1
    policy_version: 1
    retention_due_ref: DUE-EXAMPLE-104
    hold_review_ref: HOLD-CHECK-EXAMPLE-104

  checks:
    chain_dependency_state: BLOCKED_BY_ACTIVE_RECOVERY_POINT
    provider_lock_state: NOT_LOCKED
    remote_copy_state: NOT_ASSESSED

  outcome:
    decision: DEFER_PURGE
    reason_code: REQUIRED_BY_RECOVERY_CHAIN
    execution_state: NOT_STARTED
    verification_state: NOT_ASSESSED

  privacy:
    raw_backup_content_logged: false
    customer_identifier_logged: false
    credential_logged: false
    audit_retention_ref: BACKUP-EVIDENCE-RETENTION
```

**Never store raw backup bytes, root credentials, key material, identity documents, or object paths containing PII in audit logs.** Metadata and opaque refs can still link to subjects/tenants and need their own classification, permissions, and retention.

### An honest status statement

> "Incremental copy B104 reached policy expiry, but is ineligible for purge because recovery point R109 still depends on it. The offsite copy status has not been inspected. There is no basis to confirm data destruction."

That is far more useful than `allBackupsDeleted=true` inferred solely from expiry dates.

## 36. JSON Schema for backup outcome events

A contract can block producers from dumping full provider responses or raw datasets into the registry.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BackupRetentionEvidenceV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "evidenceRef", "eventType",
    "backupRef", "policyRef", "policyVersion",
    "decision", "executionState", "verificationState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "evidenceRef": {"type": "string", "maxLength": 80},
    "eventType": {"const": "backup_retention_evaluated"},
    "backupRef": {"type": "string", "maxLength": 80},
    "policyRef": {"type": "string", "maxLength": 80},
    "policyVersion": {"type": "integer", "minimum": 1},
    "inventoryRevision": {"type": "integer", "minimum": 0},
    "decision": {
      "enum": [
        "KEEP", "HOLD_REVIEW", "LOCKED",
        "CHAIN_DEPENDENCY", "ELIGIBLE_FOR_PURGE_PLAN"
      ]
    },
    "executionState": {
      "enum": ["NOT_STARTED", "REQUESTED", "PENDING", "EXECUTED"]
    },
    "verificationState": {
      "enum": ["NOT_ASSESSED", "PENDING", "VERIFIED", "FAILED", "UNKNOWN"]
    },
    "reasonCode": {"type": "string", "maxLength": 80},
    "targetRef": {"type": "string", "maxLength": 80}
  }
}
```

**`additionalProperties: false` only works if the validator is invoked and reject/strip behavior is enforced per policy.** This schema does not check source IDs or authorization, nor replace producer/workload authentication. On invalid events, do not log raw events or backup content; log bounded reason codes/filtered field names.

## 37. Restore verification: usability and permission correctness

A valid backup in inventory may still fail to restore or restore under improper conditions.

### Two sets of criteria

**A. Recoverability**

- Recovery points/chains hold complete segments.
- Data maintains integrity per the backup mechanism.
- Decryption keys are recoverable under proper permissions.
- Schema/app/runtime compatible or migration runbook available.
- Actual RPO/RTO measured in tests.
- Appropriate checksum/checkpoint/restore log evidence exists.
- Downstream dependencies and networking properly established.
- Multi-service backups share compatible consistency points.

**B. Post-restore data protection**

- Restore executes inside an isolated zone where needed.
- Current deletion ledger, holds, corrections, classification, and revocations are reapplied.
- Services do not restore with revoked credentials/tokens.
- Tenant access/assignments are validated against current state.
- Caches/search/RAG/BI rebuild from reconciled sources.
- Logs/traces do not automatically copy raw PII on restore errors.
- Test environment copies carry TTLs, owners, and audits.
- Egress/export opens only after approval.

### Do not turn restore drills into leak events

A restore test dropping production profiles onto a developer laptop proves the DB "can start" while creating a privacy incident. Run tests using **synthetic data or authorized isolated zones**, enforcing test-copy retention.

## 38. Metrics and monitoring for backup retention

| Metric | Meaning |
| --- | --- |
| `backup_inventory_coverage` | Assets with backups inventoried with valid owners? |
| `backup_policy_version_drift` | Jobs/vaults not running approved versions? |
| `recovery_point_coverage` | Sufficient recovery points across expected window? |
| `restore_success_rate_by_tier` | Restore tests passing by backup type/tier? |
| `restore_rpo_rto_deviation` | Gap between targets and observed metrics? |
| `backup_chain_integrity_failures` | Missing/corrupt segments/bases/logs? |
| `backup_expired_but_not_purged` | Copies eligible yet unprocessed? |
| `purge_pending_by_reason` | Hold, lock, chain, provider, unknown? |
| `cross_region_copy_drift` | Offsite copies in wrong region/retention/owner? |
| `immutable_lock_expiry_gaps` | Locks too long/short vs. policy? |
| `backup_key_access_anomalies` | Abnormal decrypt/restore access? |
| `unapproved_restore_operations` | Restores lacking approval/scope? |
| `restore_deletion_reconciliation_failures` | Deleted data re-served on restore? |
| `backup_processor_ack_pending` | Vendors lacking disposition evidence? |
| `unmanaged_backup_copies` | Snapshots/exports lacking owner/policy? |
| `temporary_restore_copy_overdue` | Test/DR clones living past deadline? |
| `raw_sensitive_data_in_backup_logs` | Backup telemetry holding raw data/secrets? |
| `backup_retention_exception_age` | Holds/exceptions not reviewed on schedule? |
| `backup_storage_cost_by_purpose` | Cost mapped to purpose/retention tier? |

### Measuring the denominator accurately

```text
Expired-but-not-purged rate =
  eligible copies not yet purge-verified
  ------------------------------------------------------
  total eligible copies in reporting scope
```

Do not count every copy past `scheduled_expiry_at` as a "violation" when it sits under a **valid hold/lock/dependency**; categorize clearly and report the count **lacking valid justification or follow-up**.

A dashboard showing `backup jobs succeeded=100%` does not prove recovery points are usable or retention/purges comply with policy.

## 39. Sizing, cost, and risks of over-retention

Backup retention affects storage, restore duration, network egress, provider fees, key costs, and data exposure risk.

### Rough estimates for comparing options

For independent daily fulls without compression or dedup, raw capacity approximates:

\[
S_{\mathrm{raw}} \approx N \times S_{\mathrm{dataset}}
\]

For incremental/log-based backups:

\[
S_{\mathrm{raw}} \approx S_{\mathrm{base}} +
\sum_{i=1}^{N} S_{\mathrm{changed},i}
\]

These formulas are **conceptual estimates only**. Reality involves compression, dedup, change rates, versioning, storage overhead, indexes, object locks, and multi-site copies. **Never use cost formulas to decide which data is permitted to be retained**; cost is one factor and does not override policy and obligations.

### Illustrative example

A 100 GiB dataset with 30 recovery points does not require 3,000 GiB of physical storage. Snapshots/dedup/incrementals shrink footprint, yet **logical backup copies can still persist until expiry**. Conversely, multiple offsite vaults and retention locks can drive total cost higher than expected.

### Proper optimization

- Minimize **unnecessary data at the source**.
- Separate caches/ephemeral/test data from long-term backups.
- Choose retention tiers serving defined recovery scenarios.
- Audit retention of clones, logs, staging, and vendors.
- Keep backup chains recoverable; avoid reckless deletion just to cut bills.
- Evaluate restore tests and privacy gates after policy changes.

## 40. Retention policy changes and safe migration

Scenarios:

- Shortening a retention window to a narrower span.
- Adding immutable copies or changing regions.
- Splitting tenant databases into separate backup sets.
- Migrating from daily fulls to incremental/PITR.
- Changing providers or encryption/key hierarchies.
- Upgrading a dataset's label to restricted.
- Dropping a data type whose purpose ended.
- Increasing/decreasing restore drill cadence.

### Change management checklist

1. Identify affected backup sets, versions, recovery points, and offsite copies.
2. Compare old/new policies and retained dependencies.
3. Check legal holds, retention obligations, and change approvers.
4. Simulate impact on recovery windows, RPO/RTO, and data exposure.
5. Check whether providers permit shortening existing retention locks.
6. If not, distinguish **old locked copies** from **new copies** under the new policy.
7. Test backups and restores (including privacy reconciliation).
8. Roll out in phases, with catalog versioning and monitoring.
9. Dispose of old snapshots/clones once eligible; avoid mass blind purges.
10. Document audits and rollback plans where feasible.
11. Re-verify processor/cross-region policies and keys.
12. Never treat editing a console setting as proof migration completed.

### Changing policy does not retroactively change all historical copies

Copies under retention locks or earlier policy/contract versions may not immediately shift expiry. Document **effective windows, affected assets, and unchanged items** rather than declaring all backups "down to 14 days" simply because the new job carries that label.

## 41. Incident response: wrong backup retention or inability to delete

Three incident classes:

**A. Backups deleted prematurely**, losing needed recovery points.

**B. Backups retained past expiry without basis**, leaving sensitive data beyond purpose.

**C. Backups/restores exposing or resurrecting data** restricted/deleted at the source.

### Runbook

1. Identify **backup_ref, tenant, source asset, policy version, target vaults, time window**.
2. Halt/limit the faulty ongoing operation per authority; do not delete randomly to "clean up".
3. Preserve minimal metadata evidence and integrity; avoid logging raw backup bytes.
4. Determine root cause: retention drift, chain, scheduler, lock, admin action, vendor bug, restore clone.
5. For premature deletion: assess surviving recovery points, RPO/RTO impact, and valid recovery options.
6. For over-retention: inspect holds/locks/obligations, prioritize cleaning eligible copies and restricting access.
7. For restore data resurrection: quarantine environment, apply current deletion ledger/ACLs, check caches/indexes/egress.
8. Inspect cross-region, offsite, test clones, logs, and processor copies.
9. Assess notification/response duties per data and applicable law with authorized roles.
10. Fix policy engine, jobs, IAM, evidence collectors, or backup architecture; regression test.
11. Report **handled scope, pending/unknown items, and impact on restorability**.

An out-of-policy restore threatens privacy; yet hastily deleting locked or held backups risks destroying evidence/recoverability. **Data owners, security, privacy, SRE, and retention/legal reviewers** must decide jointly within scope.

## 42. Backup retention test matrix

All tests use **synthetic fixtures, test vaults, and test workload identities**; never delete production backups just to verify rules.

| Scenario | Expected outcome |
| --- | --- |
| Backup not yet due | `KEEP`, do not enqueue purge |
| Backup due, no hold/lock/dependency | Routed to reviewed purge plan |
| Full base still needed by active incremental | `DEPENDENCY_BLOCKED` |
| PITR within recovery window yet missing log segment | Restore readiness test fails |
| Weekly copy also belongs to monthly tier | Not purged while monthly remains valid |
| Active legal hold | `HOLD_REVIEW` / restrict, no deletion |
| Hold service timeout | Never assume no hold |
| Immutable lock unexpired | `LOCKED`, record timestamp and evidence |
| Locked copy past scheduled expiry | Record pending/exception, do not fake purge |
| Provider returns 202/204 on purge | Record request/target outcome per semantics; do not claim physical wipe |
| Provider timeout after submit | Idempotent state check/retry; no out-of-scope double-delete |
| Inventory omits offsite backup | Coverage gap detected |
| Out-of-policy cross-region copy | Review/incident and remediation |
| Backup holds another tenant's data | Cannot restore where tenant A can view |
| Backup admin uses unapproved account | Denied and audited |
| Key rotated while old backups need old key | Restore test and key scope remain valid |
| Crypto-erase a shared key | Policy blocks if breaking other obligated data |
| Source deletes DOC-X post-snapshot | Backup may stay per retention; restore ledger must apply |
| Old restore opens API prior to reconciliation | Release gate test fails |
| Stale CDC update arrives after tombstone | No reinsertion |
| RAG index rebuilt from old snapshot | Apply current deletion/ACL before retrieval |
| Search cache returns old record | Verification fails |
| Restore drill creates temp DB past TTL | Cleanup alert, never leave raw indefinitely |
| Production data lands in CI artifact from restore test | DLP/log/test control fails |
| AI provider receives unapproved raw test copy | Egress policy fails |
| Backup logs contain secrets | Incident/privacy finding |
| Deletion audit logs raw document | Schema/logging test fails |
| Processor ACK receives request while backup pending | Do not mark all copies erased |
| Locked backup expired yet cleanup job offline | Pending + alert |
| Backup job "success" yet restore unreadable | Integrity/restore test fails |
| Console retention changed while old copy unchanged | Drift evidence/report |
| Object delete marker hides old version | Version validation fails |
| Replication propagates accidental delete offsite | Recovery design test catches |
| Offsite copy deleted while local remains | Target reconciliation incomplete |
| Backup metadata `asset_ref` collides across tenants | Scope validation catches error |
| Backup lacks owner/policy | Inventory review, no arbitrary purge |
| Deleted source restored then exported by old service | Privacy restore gate blocks |
| Audit evidence expires | Apply separate retention/hold, do not keep forever |
| Backup purge verified while physical GC unmeasurable | Report accurate scope; do not claim byte overwrite |

### Test groups

1. **Policy/authorization:** ownership, classification, tenant, purpose, holds.
2. **Retention selection:** tier windows, effective expiry, locks/exceptions.
3. **Recovery dependency:** full/incremental/diff/PITR/logs.
4. **Provider execution:** API semantics, retries, idempotency, offsite.
5. **Restore/verification:** RPO/RTO, integrity, deletion ledger, ACLs.
6. **Privacy lifecycle:** logs, BI/RAG, test clones, processors, backup versions.
7. **Evidence/reporting:** pending, unknown, authorization, per-target receipts.

## 43. Synthetic canary and permission-accurate restore testing

Create synthetic test data:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 5,
  "fakeContact": "synthetic-backup@example.test",
  "fakeDocumentText": "SYNTHETIC_BACKUP_CANARY_9Q5",
  "fakeToken": "FAKE_BACKUP_TOKEN_9Q5",
  "classification": "RESTRICTED_TEST"
}
```

### Tests

```text
GIVEN full F0 + incremental I1,I2,I3
 AND valid restore point R3 requires all F0..I3
WHEN retention job wants to purge F0 due to old timestamp
THEN decision is DEPENDENCY_BLOCKED
 AND restore point R3 remains restorable

GIVEN backup B0 taken before DOC-TEST-104 was deleted
 AND deletion ledger has tombstone revision=6
WHEN B0 is restored in an isolated zone
THEN apply deletion ledger and current ACL before serving
 AND DOC-TEST-104 cannot be read via API/search/RAG

GIVEN a versioned object store with older backup versions
WHEN current marker is deleted
THEN verifier does NOT conclude all versions purged
 AND marks target pending if old versions remain

GIVEN processor confirms only RECEIVED deletion request
WHEN reporting job aggregates copies
THEN processorState=PENDING
 AND all_copies_deleted != true

GIVEN synthetic backup contains fakeToken
WHEN restore drill runs
THEN logs, APM, evidence, and CI artifacts
 must not emit fakeToken to out-of-contract sinks
```

**Limitation:** Not seeing the canary in checked sinks does not prove every production system or offline device is clean. Each test must record backup policy/version, source revision, target, verifier, and specific implementation technology.

## 44. Backup retention rollout roadmap

### Phase 1 — Inventory and recovery requirements

1. Enumerate primary assets, derived data, backup sets, copies, processors.
2. Attach classification, purpose, owner, tenant, and retention obligations.
3. Document recovery scenarios, RPO/RTO targets, and required windows.
4. Categorize full/incremental/PITR/snapshot/immutable/offsite.
5. Identify current gaps: unknown copies, retention lock drift, raw logs.

### Phase 2 — Policy and architecture

6. Approve retention tiers by risk and cost rather than arbitrary day counts.
7. Map logical assets to physical backup sets/dependency graphs.
8. Design keys, IAM, vault separation, DR/offsite/processor constraints.
9. Version policies, hold registries, lifecycle state machines, and catalogs.
10. Design purge plans, schedulers, retries, per-target evidence.
11. Build authoritative deletion ledgers and restore quarantine/reconciliation.
12. Restrict/log backup operations using structured metadata, no raw data.

### Phase 3 — Verification and operations

13. Test chain/PITR integrity with synthetic data.
14. Test restores for both recoverability and privacy lifecycle.
15. Roll out retention jobs with dry-runs and owner approval for high-risk sets.
16. Reconcile inventory against provider copy listings and offsite vaults.
17. Clean up test/DR clones and eligible historical copies.
18. Track pending/hold/lock/dependency items with accountable assignees.
19. Review whenever datasets, purposes, classifications, regions, vendors, or keys change.
20. Drill ransomware incidents and restores from older snapshots.
21. Report metrics with exact outcome semantics.
22. Never leave "temporary backups" around forever for lack of an owner.

### Avoid deploying age-based cron deletion scripts

A script saying "delete every file older than N days" can shatter incremental/PITR chains, ignore holds, retention locks, and other copies, or wipe the wrong tenant. Cron can be the **trigger for policy evaluation**, not the entire decision logic.

## 45. Common design errors

1. **Using RPO as backup retention** even though they differ.
2. **Using RTO as a data retention period**, which is unrelated.
3. **Treating replicas as independent backups**; deletes/corruption still propagate.
4. **Treating snapshots as offsite full copies**, ignoring failure domains.
5. **Setting retention by job name**, ignoring actual provider state.
6. **Deleting full bases while incrementals still depend on them**, breaking chains.
7. **Pruning WALs before the PITR window ends**, losing restorability.
8. **Counting backup files without testing restores**, creating false security.
9. **Equating backup job SUCCESS with recoverability PASS**.
10. **Keeping only one recovery point**, failing against late-detected corruption.
11. **Keeping all backups forever "just in case"**, violating minimization.
12. **Promoting dailies to monthly without tracking tier overlap**.
13. **Omitting owner, purpose, and classification on backup sets**.
14. **Failing to inventory offsite/cross-region copies**.
15. **Ignoring migration/upgrade VM snapshots as backup copies**.
16. **Restoring production onto uncontrolled laptops/CI**.
17. **Failing to clean up test restore environments**, retaining raw past expiry.
18. **Assuming app row-level authz constrains backup admin privileges**.
19. **Ignoring tenant boundaries when restoring shared snapshots**.
20. **Encrypting backups under one shared key then destroying it to delete one record**.
21. **Treating key disablement as physical erasure** while key backups/plaintext survive.
22. **Setting overly long unreviewed immutable locks**, causing over-retention.
23. **Force-purging past-due items despite active valid holds**, breaking preservation duties.
24. **Holding the whole system indefinitely for one case**, lacking scope/review.
25. **Deleting primary then reporting all copies deleted** while backups hold raw data.
26. **Restoring pre-deletion snapshots without applying the ledger**, resurrecting data.
27. **Storing the ledger inside the same old snapshot**, losing recent deletions.
28. **Rebuilding search/RAG from old snapshots**, exposing revoked data.
29. **Allowing downloads/exports before the restore gate**, too late to block.
30. **CDC replaying stale updates**, recreating deleted records.
31. **Treating HTTP 204 purge as physical block overwrite**.
32. **Deleting object markers while older versions remain**.
33. **Forgetting provider GC/dedup**, misunderstanding space/data reclamation timing.
34. **Treating backup encryption as sufficient without authorization/recipient controls**.
35. **Forgetting recovery keys**, rendering backups unrestorable.
36. **Letting one production admin control both backups and keys**, creating huge blast radius.
37. **Not auditing key access logs**, missing anomalous restores.
38. **Using backups for analytics/dev**, shifting purpose without approval.
39. **Logging raw tokens/requests in backup logs**, multiplying risk.
40. **Ignoring processor backup retention**, missing ACKs/contracts.
41. **Omitting PENDING/UNKNOWN statuses**, producing falsely green dashboards.
42. **Treating expiry trigger as purge complete**, ignoring schedulers/verification.
43. **Assuming new policy edits alter locked old copies**, ignoring retention locks.
44. **Not governing purge IAM**, letting actors `forceDelete`.
45. **Omitting idempotency/retries**, hitting wrong targets.
46. **Omitting source revisions/policy versions**, making recovery and audits ambiguous.
47. **Ignoring test/DR copy footprints**, making real retention exceed policy.
48. **Failing to separate backup retention from audit-evidence retention**.
49. **Measuring only storage cost**, ignoring recoverability/privacy.
50. **Reporting 100% deleted without checking offline/vendor copies**, lacking accuracy.

## 46. Capstone exercise: Backup retention for a verification platform

A support and verification platform manages these assets:

- **A — Customer profile:** email, phone, account ref, and internal/restricted field classifications.
- **B — Support case:** ticket, assignment, tenant, status.
- **C — Identity document:** restricted ID image used for a single verification purpose.
- **D — OCR text:** derived from C, potentially holding PII.
- **E — Verification result:** status used in another workflow with separate retention.
- **F — Transactional DB:** stores A/B/E, occasionally references to C/D.
- **G — Object storage:** images and documents, versioned bucket.
- **H — Search/RAG/BI:** indexes, chunks, aggregates, raw extracts.
- **I — Logs/APM:** request traces, error logs, audits.
- **J — Backups:** weekly fulls, daily incrementals, and PITR archived logs.
- **K — DR/offsite vault:** an immutable cross-region copy.
- **L — Processors:** OCR vendor, AI provider, and subcontractors.
- **M — Test/restore:** VM/DB clones left from restore drills.
- **N — Governance:** retention policies, holds, deletion ledgers, approvals, and evidence.

### Scenarios

1. F has full backup F0 and incrementals I1–I6; still-valid recovery point R6 requires F0 and segments.
2. Console reports F0 "expired daily retention", yet it serves as R6's base.
3. K keeps a copy of F0 with an immutable lock longer than current policy.
4. C/D reached end of purpose and are eligible for primary deletion; E has an independent purpose/retention.
5. G holds object versions of C; primary deletion creates only a delete marker.
6. Backup F0 contains C/D, while the deletion ledger holds decisions at a revision newer than F0.
7. The DR team plans to restore F0 into M and immediately open the app to users.
8. H contains raw OCR due to a logging bug and has its own backup in L.
9. The OCR processor returns `RECEIVED` for the deletion request without confirming backups.
10. Developers want to cut bills by deleting all backups older than 14 days.
11. A BI export from H sits on a shared drive with no expiry.
12. Security wants immutability against ransomware, while privacy demands minimizing excess data retention.

### Tasks

1. Build an **inventory/lineage** across A–N, backup sets, source/derived assets, locations, and owners.
2. Distinguish retention of A/B/C/D/E from retention of J/K/M/I.
3. Define distinct recovery scenarios, RPO/RTO, and windows.
4. Diagram full/incremental/PITR dependencies for F0/I1–I6.
5. Decide whether F0 may be deleted under the daily tier; cite evidence.
6. Describe handling K while its immutable lock remains active: protection, evidence, and review dates.
7. Design a backup retention YAML for F/G with policy owner, holds, copies, and restore gate.
8. Propose deletion ledger/copy reconciliation for C/D without losing purpose-valid E.
9. Write a restore runbook from F0 to M without re-serving deleted C/D.
10. Design tests for object versions, CDC, caches, RAG, and offsite processor copies.
11. Address raw logs in H and log backups while preserving valid audits.
12. Write at least three positive tests, eight negative tests, one restore test, and one canary.
13. Propose metrics and evidence proving backups remain recoverable after pruning.
14. Write an honest status report avoiding claiming everything is gone while K/L remain pending.

### Reference guidance

| Issue | Right direction | Rationale |
| --- | --- | --- |
| F0 past daily expiry yet base for R6 | `DEPENDENCY_BLOCKED` | Deleting F0 breaks R6 unless rebased/verified |
| K still under immutable lock | `LOCKED/CONTROLLED_PENDING_EXPIRY` | Never falsely claim purge |
| C/D purpose ended | Process primary/derived; manage backup lifecycle | Source deletion and backup retention differ |
| E still in purpose | Retain per E's policy | Do not auto-delete valid results when C/D expire |
| G holds old object versions | Inspect eligible versions and locks | Delete markers do not remove versions |
| F0 restore | Quarantine + apply authoritative ledger | Prevent resurrecting C/D |
| H holds raw OCR logs | Incident/data inventory; restrict and clean per policy | Logs/backups are copies |
| L only `RECEIVED` | `PROCESSOR_ACK_PENDING` | Does not prove backup/subprocessor disposition |
| M restore clone | TTL, owner, no public egress, cleanup | Tests create new copies |
| BI export lacks expiry | Copy inventory, recipient, scope, and retention review | Not auto-covered by backup retention |
| Security wants immutability | Approved lock duration by risk + recovery | Balances recovery and minimization |
| Dev wants to delete all old copies | **Disallow blanket purge** | Chains, holds, locks, and differing policies exist |

**Three positive tests:** Still-valid recovery points restore after cleanup; source C/D delete within scope while E stays valid; F0 restore gate reapplies deletions and ACLs before serving.

**Eight negative tests:** F0 base purged; missing PITR segment; deleting wrong tenant; provider lock treated as purge success; delete marker on G treated as all versions erased; raw OCR in restored logs exported; RAG rebuild returns C/D; K offsite copy missing from inventory; L request receipt marked completed; M clone past TTL; audit attaches raw document; restore opens endpoint before gate.

**Canary test:** Synthetic document/token appears in test source and test backup yet must **never** leak via telemetry, test recipients, or serving after the deletion ledger properly applies.

### Sample report

```text
Policy scope: RESTRICTED_CASE_RECOVERY
Backup sets reviewed: F0, I1..I6, PITR segments, K offsite
Policy version: BACKUP-RESTRICTED-CASE-V1 (example)

Verified:
- Recovery dependency of R6 includes F0.
- F0 purge deferred under chain requirement.
- Primary C/D deletion decision and source revision recorded.
- Restore gate design requires current deletion ledger.

Pending/unknown:
- K immutable copy expiry and provider verification.
- G old object versions.
- Processor OCR backup/subprocessor confirmation.
- M test clone cleanup evidence.
- H legacy raw log copies.

Conclusion: BACKUP_RETENTION_RECONCILING.
No basis to claim ALL_BACKUP_COPIES_PURGED.
```

These are **hypothetical data and reporting**, not proof any real system achieved compliance.

## 47. Self-check questions

1. Does a 15-minute RPO mean backup retention must be exactly 15 minutes?
2. Does a snapshot in the same storage automatically survive storage loss?
3. Can a full backup past its daily tier be deleted if recovery points still depend on it?
4. Does a backup job reporting SUCCESS prove restore works?
5. Is a synchronous replica enough to replace recovery copies against accidental deletion?
6. Does editing a console policy immediately change expiry on all old locked copies?
7. Does deleting a row from primary automatically delete earlier backups?
8. Does a delete marker in an object store prove old versions are gone?
9. Does disabling a KMS key prove all plaintext copies are deleted?
10. Does a processor returning 204 automatically prove subprocessors and immutable backups are deleted?
11. Must backup restores reconcile the current deletion ledger and ACLs prior to serving?
12. Do isolated restore tests with synthetic canaries evaluate both recovery and privacy?
13. Can minimal audit metadata be retained under its own retention without keeping raw backup content?
14. Does a backup copy under an approved legal hold require separate scope and expiry reviews?
15. Is a `PURGE_REQUESTED` event proof of `PURGED_WITH_SCOPE`?
16. Does keeping backups longer automatically reduce all security risks?

**Answers:** Questions 1–10, 15, and 16 are **no**; questions 11–14 are **yes**. What matters is distinguishing **recovery targets, retention periods, deletion feasibility, and post-verification evidence**.

## Key takeaways

**Backup retention is a lifecycle decision over recovery copies**, not an arbitrary number of days, not synonymous with RPO/RTO, and not an automatic solution to end-of-purpose deletion. Start from **inventory, classification, purpose, owner, tenant scope, recovery scenarios, policy versions, and chain/PITR dependencies**; then design **retention tiers, offsite/immutable copies, legal holds, encryption/key lifecycles, least-privilege access, and target-level verification**. **Expired** copies are not always **eligible for purge** due to dependencies/holds/locks, and an **accepted purge API** does not prove copies vanished everywhere. **Primary deletion does not erase history in backups**; restores must **isolate, reapply deletion ledgers, classifications, ACLs, grant revocations, rebuild caches/search/RAG, and verify before serving**. Govern **logs, test clones, object versions, offsite/processor copies, and audit evidence** under their own retention; report **PENDING/UNKNOWN/EXCEPTION** honestly instead of claiming "all copies deleted". The goal is to **preserve needed recoverability with the minimum approved data and duration, while preventing backups from becoming a bypass to keep using out-of-purpose information**.
