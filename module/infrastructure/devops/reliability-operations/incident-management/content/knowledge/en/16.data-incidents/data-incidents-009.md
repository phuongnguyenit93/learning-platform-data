# Coordinating Backup Recovery to Meet RPO and RTO Targets

Recovering from a backup is never as simple as grabbing the newest backup file and running restore. A backup may have been taken after data was already corrupted, lack the WAL needed for replay, use an inaccessible encryption key, or capture a consistent database state that is out of sync with events, object storage, and dependent services. Even after the database finishes restoring, users are not automatically back in business: applications may be schema-incompatible, post-recovery-point transactions remain unreconciled, CDC carries backlogs, and caches still serve stale state.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to guide responders in coordinating controlled recovery: defining impact and systems of record, choosing the right recovery point, assessing RPO/RTO, validating backup chain usability, provisioning an isolated recovery target, protecting new writes, restoring and replaying per plan, verifying business correctness, shifting traffic incrementally, communicating, and handing off residual tasks.

> **Core Principle:** Recovery succeeds when the **service reliably serves the right business operations with trustworthy data** within approved RPO/RTO bounds. Existing backup files, finished restore commands, or open DB ports are merely intermediate technical milestones. Always separate **recovery point**, **data integrity**, **write authority**, **service availability**, and **user verification**.

SEV levels, timestamps, system names, and examples in this lesson are training illustrations—not SLAs, restore commands, or binding policies. Backup/PITR syntax varies by database engine, version, and provider. Every restore, failover, replay, routing change, compensating write, or data edit must follow tested runbooks, proper authority, and a decision log. PostgreSQL examples below serve read-only observation only; production-overwriting commands are omitted.

## 1. Distinguishing Backups, Snapshots, Replicas, and Recovery Sources

### 1.1. These Mechanisms Do Not Replace Each Other

| Mechanism | Purpose | Strengths | Limitations to Know |
|---|---|---|---|
| **Full backup** | Captures full dataset scope per tool definition | Independent baseline point | Large, time- and space-heavy; requires consistency and restore testing |
| **Incremental backup** | Captures changes since last backup in chain | Saves creation time and storage | Requires unbroken chain; one missing link can block restore |
| **Differential backup** | Captures changes since baseline full backup | Usually needs only full + latest differential | Grows over time; tool-dependent semantics |
| **Volume / storage snapshot** | Captures volume state at a point in time | Fast to create, supports clones/restores | Crash-consistent differs from application-consistent; hinges on storage/quiescing |
| **WAL/binlog/archive + PITR** | Recovers to a point in time or transaction log | Shrinks data-loss gap between backups | Requires valid base backup, continuous logs, right timeline, exact target |
| **Logical dump/export** | Exports schemas and data by object | Selective table/schema recovery, version moves | May omit metadata, permissions, sequences, triggers, or transactional consistency |
| **Read replica** | Serves reads or operational standby | Fast role switch | Logic bugs or wrong deletes replicate too; not an independent backup |
| **Event log / independent ledger** | Stores business intents or events for reconstruction | Aids reconciliation/replay | Cannot always rebuild every DB state or external side effect |

A synchronous replica faithfully copies **bad `DELETE`s, bad `UPDATE`s, or ransomware-encrypted data**. A good snapshot may lack subsequent WAL. A logical dump may restore tables while missing sequence states or external objects. Identify **what you are protecting against** before picking a recovery source.

### 1.2. Identifying Systems That Must Recover Together

A single user journey can span a transactional database, object storage holding files/records, queues/event logs/outboxes, search indexes/materialized views, caches/session stores, identity/secrets/certificates/KMS, schema registries/metadata/configs, and partner/payment providers.

If the DB restores to 10:00 while object storage received files until 10:15, identify which files retain metadata, which became orphaned, and how to handle them. If the DB reverts behind an event already sent to partners, reconcile external side effects. **Recovery points must be evaluated at the journey and dependency level**, not one database alone.

### 1.3. Having a Backup Does Not Equal Having the Right Source

A selected source needs evidence of:

- Timestamp and consistency point;
- State predating corruption or destructive actions;
- Database/tenant/region scope;
- Complete backup/WAL/transaction-log chain;
- Encryption keys and decryption permissions;
- Compatible schema/engine version;
- Latest restore-test results;
- Audit/manifest/checksum integrity.

If no backup can be proven known-good, mark **recovery source unknown** and escalate to the DBA/data owner. Never default to the newest backup as the best one.

## 2. Understanding RPO and RTO as Business Commitments

### 2.1. RPO — Maximum Acceptable Data Loss

**Recovery Point Objective (RPO)** is the maximum time-span of data loss an organization accepts during a disruption under policy and service agreements.

For instance, a 15-minute RPO means recovery plans aim to keep the recovered data point within 15 minutes of the incident, under defined conditions. It **does not guarantee every transaction in those 15 minutes can be reconstructed**, nor permit ignoring financial or regulated records.

Distinguish:

- **Target RPO:** designed/approved objective.
- **Achieved recovery point:** actual timestamp/position recovered.
- **Observed data-loss window:** gap between the last confirmed event on the recovery source and when data was needed, per semantics.
- **Uncertain transactions:** client-timed-out or ambiguous-ACK transactions not yet classified as lost or kept.
- **Business data loss:** business intents or records actually missing or corrupted post-reconciliation.

Never convert replication lag or backup intervals into achieved RPO without verifying commit semantics, WAL coverage, and source integrity.

### 2.2. RTO — Service Recovery Time

**Recovery Time Objective (RTO)** is the target time to restore defined service operability after disruption. Specify **where the clock starts and where it stops**. A practical definition measures from service unavailability until priority journeys recover and pass verification criteria.

RTO should not stop when file transfer ends, the DB process boots, a health endpoint returns 200, DNS flips, or one test query passes. RTO should encompass **validation, routing/cutover, write controls, queue/backlog handling, and user journey verification** per contracted service scope.

### 2.3. RPO and RTO Are Two Separate Axes

| Situation | RPO | RTO |
|---|---|---|
| Hourly backups, 20-minute restore | Risks losing nearly an hour of data without continuous logs | Can hit 20 minutes if all else is ready |
| Frequent backups, inaccessible decryption key | Recovery point looks good on paper | RTO balloons because decryption/restore is blocked |
| Fast replica that replicated bad deletes | Low lag, yet recovery point is no longer known-good | Must pull pre-fault backup and reconcile |
| DB restored, yet CDC and partners unreconciled | DB met recovery point | End-to-end service misses RTO if dependencies are in scope |

Never sacrifice correctness to claim RTO met, and never call a restore "within RPO" before verifying ACKed transactions.

## 3. Computing Actual RPO/RTO from the Timeline

### 3.1. Example RPO Gap Calculation

Suppose an incident forces recovery at 14:30 ICT. Inspection shows backups and WAL allow consistent recovery to 14:22 ICT.

```text
incident_reference_time = 14:30
latest_verified_recovery_point = 14:22

observed_recovery_point_gap = 14:30 - 14:22
                             = 8 minutes

target_RPO = 15 minutes

=> 8 minutes is within the target by time,
   provided the recovery point is valid and required commits are accounted for.
```

This is only the **time gap**. Verify that critical transactions ACKed before 14:22 are present; clock skew, commit timestamps, and PITR semantics can render timestamp subtraction insufficient. If a payment ACKed at 14:20 is absent from the recovered copy, a correctness issue remains even though 8 minutes sits inside target.

### 3.2. RPO Is Not Just Backup Frequency

A system taking daily full backups with continuous WAL archiving can recover close to incident time if base backups are valid, WAL archives are unbroken, timelines/targets are chosen cleanly, and keys/catalogs/configs/tools work.

Conversely, backups every 5 minutes that fail restore due to a broken chain yield zero usable RPO. **Real RPO depends on verified restorability**, not schedules alone.

### 3.3. Decomposing the RTO Critical Path

```mermaid
flowchart LR
    A["Detect / declare"] --> B["Decide recovery point"]
    B --> C["Provision target"]
    C --> D["Restore base + incrementals"]
    D --> E["Replay WAL / logs"]
    E --> F["Technical validation"]
    F --> G["Business reconciliation"]
    G --> H["Approve cutover"]
    H --> I["Route traffic / resume"]
    I --> J["Verify user journeys"]
```

Some steps run in parallel (e.g., provisioning infra, recovering secrets, customer comms), whereas dependent steps like replay before validation cannot be reordered arbitrarily.

RTO should account for detection/declaration and engaging owners; choosing recovery source/point; provisioning infra, space, networking, and keys; restoring base + incremental/differential chains; replaying logs to target; starting and checking schemas/permissions/indexes; reconciling transactions, objects, queues, and downstreams; approving cutover and updating routes; post-recovery monitoring and backlog draining; and communicating/handing off residual items per service definition.

### 3.4. Never Estimate RTO from File Transfer Speed Alone

A 4 TB backup might copy in 40 minutes at theoretical bandwidth, yet restore also requires decryption, decompression, random disk I/O, WAL replay, index builds, cache warming, data checks, and traffic cutover. Base estimates on **measured drill timings** by volume/dataset size and workload, plus an approved safety margin.

## 4. Choosing a Recovery Point: Newest Is Not Always Right

### 4.1. Pinpointing When Data First Went Wrong

Build a timeline covering the last known-good transaction, first fault/bad write/wrong delete, detection time, containment/freeze time, backup/snapshot timestamps, WAL/archive or binlog coverage, events/CDC and external side effects, and any prior repair attempts.

If corruption started at 09:10 and was spotted at 11:00, a 10:30 backup is **newer yet already corrupted**. The right recovery point may lie prior to 09:10, followed by reconstructing valid post-fault transactions.

### 4.2. Recovery Point Decision Matrix

| Source | Use When | Risks / Questions |
|---|---|---|
| Latest pre-incident backup | Fault is recent and backup is known-good | Data loss between backup and incident |
| PITR to just before bad transaction | Logs continuous and fault time pinpointable | Are target point and transaction boundaries exact? |
| Volume snapshot | Consistency guarantees hold and app quiesced or crash-consistent accepted | Do multiple volumes share an atomic point? |
| Replica / standby | Fast recovery needed and replica did not copy logic error | Holds ACKed commits? Truly independent? |
| Backup + event/ledger replay | Must rebuild valid post-recovery-point transactions | Are events complete, ordered, and idempotent? |
| Selective restore / repair | Single table/tenant/object affected and isolatable | Do FKs, sequences, transactions, and downstreams stay synced? |

### 4.3. Picking a Pre-Fault Point While Retaining Valid Transactions

Example: 09:00 base backup completes; 09:00–10:10 continuous WAL; 10:11 rogue script deletes customers; 10:12–10:40 other valid transactions continue; 10:40 incident declared.

You can restore to 10:10:59 (if PITR supports it and the mark is verified), then **reconcile/replay in a controlled way** valid 10:11–10:40 transactions from event logs or independent sources. You cannot simply replay all WAL past 10:10 if that WAL contains the bad delete.

### 4.4. Explicitly Document Uncertainty

When the exact faulty transaction is unknown, a conservative recovery point lowers the risk of retaining bad data while increasing transaction reconstruction effort. IC and data owners must record the chosen point and rationale; substantiated earliest/latest fault bounds; potentially excluded transactions; alternate reconstruction sources; target vs. expected achieved RPO; and who accepted the trade-off per policy.

Never pick a point just to make RPO look good.

## 5. Validating the Backup Chain Before Restoring

### 5.1. Manifests and Dependencies

For full/incremental/differential chains, verify:

- Backup ID, backup type, start/end timestamps;
- Parent/base backup and every required chain link;
- Database/schema/cluster identity, version, and extensions;
- Snapshot consistency marker or checkpoint;
- WAL/binlog/transaction-log ranges with zero gaps;
- Compression/encryption formats and decryption tooling;
- Checksums/hashes and verification results;
- Catalog/metadata, roles, grants, sequences, configs;
- Backup completion status and warning logs;
- Retention/immutability and readability from backup storage.

**File existence does not prove backup validity.** Manifests can report complete while only a restore test proves the chain works and the DB boots.

### 5.2. Verifying Log Continuity

PITR requires a base backup plus unbroken logs from base to target. Verify archived WAL/binlog segments are complete; timeline/branch is right; zero gaps or corrupt segments; archive storage and credentials accessible; target timestamp/transaction ID interpreted properly; clock/timezone/timestamp semantics aligned; and log retention won't purge segments mid-restore.

If a critical segment is missing, never assume you can skip the gap. Have a DBA find the latest valid recovery endpoint and calculate RPO impact.

### 5.3. Encryption Keys and Access Are Backup Dependencies

An encrypted backup without valid keys/permissions **is not a usable recovery source**. Verify KMS/HSM keys are active at the required versions; recovery identities hold decrypt rights; secrets/certs/credentials work in the DR environment; break-glass and audit flows; key rotation kept old versions; and access approvers plus post-incident revocation steps.

Never paste keys, passwords, tokens, or secret paths into broad incident records.

### 5.4. Immutability and Protecting Good Copies

When ransomware or malicious destruction is suspected, verify whether backups have immutability/WORM or retention locks; separate backup admin privileges from production; check if backups were altered/deleted in the attack window; preserve access logs, manifests, and checksums; and keep restored targets disconnected from production networks/credentials until cleared per security policy.

If backup compromise is suspected, engage Security/Privacy and backup platform owners.

## 6. Restore Testing: Backups Are Only Trustworthy Once Tested

### 6.1. Testing Tiers

| Tier | Checks | What It Proves |
|---|---|---|
| **Manifest / checksum** | Metadata, file completeness, checksums | Artifacts lack detectable file errors at this layer |
| **Restore smoke test** | Spin up isolated DB and open it | Basic restore chain works |
| **Technical validation** | Schemas, extensions, indexes, constraints, permissions, recovery state | DB is structurally servable |
| **Data validation** | Counts, keys, checksums, invariants, transaction sets | Data meets defined criteria |
| **Application validation** | Compatible app version, synthetic read/write journeys | System actually works end-to-end |
| **DR exercise** | Full team, permissions, comms, routing, dependencies, timings | Organization meets RPO/RTO under realistic conditions |

Testing checksums alone **never proves application recovery works**. Booting a DB **never proves data is complete**.

### 6.2. Drills Must Measure Real Time

Measure time to locate backups and pick recovery points; time to get permissions/keys and provision targets; restore/replay duration by dataset size; validation and reconciliation time; cutover and user-journey checks; time lost handling surprises; and bottlenecks across people, approvals, docs, or dependencies.

After each drill, update capacity models, achieved RPO/RTO figures, and runbooks. Never promise production RTO from a tiny staging benchmark.

## 7. Coordinating Write Freezes and Protecting Current Data

### 7.1. Why Write Paths Must Be Managed

While restoring an older copy, production may keep accepting new writes. Without a plan, users keep writing to the broken DB; the restore target holds data to 10:00 while live DB holds writes to 10:30; cutover drops valid 10:00–10:30 writes; client retries post-timeout duplicate operations; workers/CDC emit events off the old branch; or two DBs accept writes post-cutover.

Prior to cutover, choose **write freeze, durable write queuing, degraded mode, or dual-system reconciliation** per design and policy.

### 7.2. Freeze and Fencing Differ

- **Freeze admission:** reject new transactions at API/ingress.
- **Quiesce/drain:** let active transactions finish or reach safe checkpoints.
- **Fence writer:** stop old writers from committing at the protected data layer.
- **Queue durable writes:** persist business intents safely for later processing if designed.
- **Read-only mode:** permit safe reads while blocking writes, displaying clear freshness labels.

Disabling schedulers or toggling feature flags does not guarantee old workers, crons, sessions, and open connections stopped writing. Check in-flight transactions, leases/epochs, and bypasses.

### 7.3. Preserving the Incident-Struck Source

Before overwriting, reinitializing, or restoring, snapshot current volume/DB state if possible and permitted; save WAL/transaction logs, audits, and replication metadata; retain transaction IDs and request IDs in the suspect window; protect good copies/backups; log configs/roles/endpoints and timelines; and keep the old source until the data owner confirms it has no remaining investigative or recovery value.

The damaged source often holds valid post-recovery-point transactions—never destroy the ability to extract them.

## 8. Restoring in Isolation Before Cutover

### 8.1. Why Not Overwrite Production Immediately?

Overwriting production risks wiping valid post-recovery-point data; destroying investigative evidence; exposing apps to a half-replayed/unvalidated DB; triggering jobs/CDC on incomplete data; creating dual writers if old sources stay reachable; and making a second rollback much harder.

Prefer provisioning an **isolated recovery target** with controlled networking, identities, secrets, and routing. Where organizations mandate in-place restores, follow runbooks with equivalent safety gates.

### 8.2. Components to Provision

- Compute/storage capacity sized for dataset volume and I/O throughput;
- Matching DB engine, version, extensions, and configs;
- KMS/key access, credentials, certs, and RBAC;
- Network paths to backup archives/WAL and needed dependencies;
- Backup catalogs, manifests, and recovery targets;
- Observable monitoring/auditing without exposing raw data;
- Guardrails blocking production clients before approval;
- Retention/cleanup plan if validation fails.

### 8.3. Logical Restore Chain Sequence

1. Confirm backup source and manifest.
2. Provision isolated target.
3. Restore full/base backup.
4. Apply incremental/differential chain in exact order.
5. Replay WAL/binlogs/transaction logs to chosen recovery target.
6. Bring DB out of recovery per engine tooling.
7. Verify engine, schemas, extensions, and permissions.
8. Run technical and business validation.
9. Record achieved recovery point and RPO.
10. Connect apps / cut over only after formal approval.

Exact steps and semantics vary by engine—never apply one generic restore command across all DBs.

## 9. PostgreSQL: Observing Archive and Recovery State

Examples use `SELECT`/read functions only, requiring proper versions and privileges. Managed services may restrict views or alter columns. Outputs are **snapshots**, not proof a backup chain restores cleanly.

### 9.1. WAL Archiver Status on Primary

```sql
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

Inspect **deltas between timestamps**, archiver logs, and actual WAL files in storage. High cumulative `failed_count` does not prove current failures; an old `last_archived_time` is normal when no new WAL was generated.

### 9.2. Is the Node in Recovery or Promoted?

```sql
SELECT
    pg_is_in_recovery() AS is_in_recovery,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

Results reflect **the current node/connection only**. `pg_is_in_recovery() = false` does not prove it is the sole writer in the topology. Post-restore or promote, verify control plane, fencing, routing, and data contracts.

### 9.3. Viewing Replication State When Primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Missing standbys may be disconnected; `replay_lag` can be NULL. Never infer all replicas caught up or all commits are protected from this view alone.

### 9.4. What Must Be Verified Outside SQL

- Complete backup catalogs and WAL archive chains;
- Valid target timestamps and timelines;
- Decryption keys and permissions;
- Restore test results;
- Tool-specific checksum/page validation;
- Transaction IDs and business invariants;
- User journeys and downstreams.

Never force heavy queries or restore tests onto a struggling production DB just for evidence.

## 10. Post-Restore Data Validation: Technical First, Business Second

### 10.1. Technical Validation

Depending on engine and policy, DBAs verify DB starts at right version and recovery state; schemas, catalogs, extensions, roles, and grants; tablespaces, index validity, and constraint states; page/checksum or integrity checks; sequence/identity values and foreign keys; WAL replay stopped at exact target; replication/CDC reconfigured safely; zero new I/O, archive, or permission errors; and fresh post-recovery backups scheduled/taken.

A DB that opens cleanly does not prove every table, index, or grant is intact.

### 10.2. Business Validation

| Domain | Example Invariants to Verify |
|---|---|
| Orders | Valid lifecycle state totals; zero out-of-contract duplicates |
| Payments | Payment intents, ledger entries, captures/refunds, and balances match |
| Inventory | Reservations, allocations, shipments, and non-negative on-hand per policy |
| Accounts | Balances, postings, ownership, and tenant isolation |
| Files / records | Metadata points to existing objects with matching hashes/sizes |
| Events / CDC | Complete event IDs/sequences; no unintended skips/duplicates |
| Reports | Aligned cutoffs and freshness; totals reconcile to source transactions |

Matching `COUNT`s do not guarantee identical key sets; differing checksums can stem from serialization/ordering differences—compare at identical snapshots, normalization, and scope.

### 10.3. Classifying Affected and Unknown Data

Classify into:

- **Verified good:** reconciled against sources and defined criteria;
- **Confirmed bad:** proven wrong/missing/duplicated;
- **Potentially affected:** within at-risk window or scope;
- **Unknown:** lacking audits/telemetry to conclude;
- **Reconstructed:** rebuilt from events/ledgers/partners and verified.

Never label unchecked records verified good. Log exact coverage: tenants, tables, partitions, entities, time windows, and evidence sources.

### 10.4. Validation Must Include Apps and User Journeys

Verify compatible app versions read/write the restored schema; read/write paths hit right endpoints and roles; login/authorization and tenant isolation; pre-designed synthetic transactions with approved cleanup/reconciliation; retries/idempotency and side effects; caches/indexes/search and consumers; and latency, error rates, and capacity under realistic load.

Never execute ad-hoc synthetic writes on live production data; use approved test mechanisms.

## 11. Replaying and Recovering Post-Recovery-Point Transactions

### 11.1. Which Transactions Need Handling?

If restoring to 10:00 for an incident declared at 10:30, 10:00–10:30 transactions may include: commits on the old DB absent from the PITR target; client timeouts with unknown commit status; partner calls sent before local metadata committed; published events unprocessed by consumers; requests rejected pre-commit; valid transactions captured in event logs or independent ledgers; and bad transactions caused by the incident that **must not be replayed**.

Classify each group by **transaction ID, idempotency key, event ID, timestamp, and business semantics**.

### 11.2. Replay Is Not Re-Running the Whole Request Log

Before replaying:

1. Designate system of record and recovery target.
2. Build an allowlist of reconstructible transaction/event IDs.
3. Exclude or quarantine confirmed bad operations.
4. Verify ordering and dependencies across events.
5. Verify idempotency and deduplication.
6. Dry-run or test on an isolated target.
7. Check business invariants and side effects.
8. Approve, run in bounded batches, and log audits.
9. Reconcile results post-replay.

An old event can overwrite newer state without version guards. Never default to last-write-wins for financial or causally ordered states.

### 11.3. Reconciling External Side Effects

A DB restore cannot undo partner payment captures/refunds, sent emails/SMS, uploaded/deleted files, dispatched shipments, granted permissions, or fired webhooks.

Coordinate with owners and partners per policy using transaction references/idempotency, separating **reversal**, **compensation**, and **replay**. Every compensating action is an audited business decision, not an automatic script.

## 12. Cutover: Moving Users to the Recovery Target

### 12.1. Before Opening Traffic

Verify recovery target passed technical and business checks; single valid writer with old source frozen/fenced; DNS/proxies/pools/worker endpoints updated safely; secrets, credentials, and roles ready; CDC/replication/backup pipelines re-initialized per plan; queues/backlogs within retention/capacity; retry policies won't duplicate; canary and stop triggers ready; IC/approvers signed off cutover and comms ready.

### 12.2. Phased Opening

1. Run internal tests from the recovery environment.
2. Canary a small user/tenant/route cohort per policy.
3. Verify write commits, read-after-write, and business invariants.
4. Expand cohorts gradually while watching latency, errors, storage, replication, and queues.
5. Ramp load carefully to expected production levels.
6. Drain backlogs in order with concurrency caps.
7. Keep the old source isolated until the data owner authorizes disposal/repurpose.

Never flip 100% traffic just because one canary returned 200—verify **both correctness and durability**.

### 12.3. Cutover Stop Triggers

Bad/missing/duplicate writes appear; storage or I/O errors return; target fails commit durability semantics; replication/CDC backlogs breach caps; incompatible app versions surface; payment/partner side effects unreconciled; telemetry loses freshness/coverage; or old writers keep committing.

On trigger, execute pre-planned actions: halt scaling, hold degraded mode, fence, revert to proven routes, or escalate. Never run a second restore blindly without accounting for data created since cutover.

## 13. Comparing Full, Selective, and Reconstructive Recovery

| Option | Fits When | Risks |
|---|---|---|
| **Full restore** | Wide blast radius; entire DB/volume untrusted | Loses all post-point writes unless replayed/reconciled |
| **PITR** | Must revert just prior to fault with continuous logs | Wrong target time, missing WAL, wrong timeline |
| **Selective/table restore** | Localized table/tenant/object damage isolatable | FKs, sequences, triggers, relationships, overwriting new writes |
| **Logical export/import** | Targeted object recovery or migration | Missing metadata/permissions/sequences or transaction atomicity |
| **Rebuild projection/index** | Search/cache/read model wrong while source intact | Heavy load, backlogs, freshness, ordering |
| **Event/ledger reconstruction** | Complete, idempotent independent event source exists | Events may be incomplete or omit full state |

Never choose solely by execution speed. Weigh **blast radius, RPO, integrity, data relationships, downtime, and verifiability**.

## 14. Incident Command and Roles in Backup Recovery

### 14.1. Roles

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Severity/priority, recovery workstream decisions, cadence, scoped approvals, stakeholders |
| **Recovery Lead / DBA** | Recovery point selection, backup chain checks, restore/replay, engine state, technical validation |
| **Backup/Storage Owner** | Catalogs, retention, immutable storage, volumes, capacity, checksums, restore tools |
| **Security/Key Owner** | KMS/HSM, decryption rights, isolation, security tracking, audits |
| **Application Owner** | Compatibility, routing, feature flags, connection pools, user journeys |
| **Data/Business Owner** | System of record, RPO acceptance, invariants, transaction reconciliation, compensation |
| **Infrastructure/Network Owner** | Recovery environment, DNS/proxy/network, capacity, isolation |
| **Communications Lead / Scribe** | Timeline, decisions, updates, unknowns, handoffs |

The IC never picks a recovery point purely because a DBA suggested it. Data/business owners verify semantics and impact; Security/Key owners join whenever access risks or backup compromise arise.

### 14.2. Illustrative Decision Matrix

| Decision | Lead Proposer | Required Policy Approver |
|---|---|---|
| Choose recovery point and RPO trade-off | DBA + Data Owner | IC / Business Owner / designated approver |
| Provision isolated target | Recovery / Infra Lead | Environment owner and Security as needed |
| Access decryption/restore keys | Security / Key Owner | Authorized role per key-access workflow |
| Freeze / fence writers | App / DB / Platform Lead | Emergency / incident authority holder |
| Run restore / PITR on target | DBA / Recovery Lead | Change / recovery approver per policy |
| Replay transactions or repair data | Data Owner + App Lead | Business / Finance / Security per data type |
| Cut over traffic | Technical Lead | IC and service approver |
| Close incident / move to monitoring | IC | Per organization's resolution criteria |

Small incidents allow combining roles, yet proposals, executions, and verifications must remain traceable.

### 14.3. Minimum Decision Log

Record recovery source, backup ID, chain, and target point; target RPO, achieved point, and uncertainties; RTO start/stop definitions, elapsed time, and critical path; impact scope (confirmed/potential/unknown); writer freeze/fencing and in-flight work; approvers, operators, verifiers; technical/business validation results; replayed/compensated transaction IDs; and cutover/canary state, stop triggers, and residual owners.

## 15. Eight Recovery Coordination Scenarios

### Scenario A — Accidental Delete; Latest Backup Already Contains Missing State

**Observation:** Customer table wiped at 10:11; 10:30 backup already reflects missing rows. Continuous WAL/archive exists from the 09:00 base backup.

**Decision:** Pick a recovery point just before the bad transaction, restore to an isolated target checking the WAL chain; never use the 10:30 backup just because it's newer.

**Reconciliation:** Identify valid post-10:11 transactions from events/ledgers and replay carefully; verify FKs, audits, and downstreams.

**Recovery:** Proven accurate customer set, zero lost/duplicated valid transactions, achieved RPO logged.

### Scenario B — Full Backup Present, Incremental Segment Missing

**Observation:** Restore test reveals an unreadable incremental link or missing manifest.

**Decision:** Stop claiming the chain is usable; find an alternate complete chain or older valid point and escalate to the backup owner.

**Reconciliation:** Verify checksums, WAL coverage, and transaction ranges of the alternate source.

**Recovery:** Isolated restore test passes, actual RPO recalculated, and backup-pipeline remediation assigned an owner.

### Scenario C — PITR Logs Have a Gap

**Observation:** Base backup is intact, yet WAL archives lack one segment before the target time.

**Decision:** DBA identifies the last valid recovery point prior to the gap or alternate log source; never skip across segments and call it complete PITR.

**Reconciliation:** Identify post-gap transactions, reconstructible event/ledger sources, and RPO trade-offs.

**Recovery:** Candidate boots cleanly, transaction sets classified, business owner signs off on gaps.

### Scenario D — Encrypted Backup with Inaccessible Key Version

**Observation:** Files and manifests intact, yet the recovery identity lacks decrypt rights because the key version was revoked/ungranted.

**Decision:** Security/Key owner verifies KMS/HSM, break-glass privileges, and audits; never paste keys in chat or disable encryption.

**Reconciliation:** Restore decrypt access properly and run an isolated restore test.

**Recovery:** Key access verified, emergency privileges revoked per policy, restore test succeeds.

### Scenario E — DB Restored Yet Object Storage Diverges

**Observation:** DB metadata restored to 10:00 while object storage holds uploads until 10:20; some DB rows miss objects or objects lack metadata.

**Decision:** Data and storage owners build a two-sided inventory; never delete orphan objects or synthesize metadata blindly.

**Reconciliation:** Classify orphan objects, missing objects, and pending uploads by ID/hash/version.

**Recovery:** Files and metadata align with contract, users download/view right objects, and retention holds.

### Scenario F — Client Timeout; Restore Loses Committed Transaction

**Observation:** A payment request timed out before the incident; the recovery point predates it, yet the partner may have captured funds.

**Decision:** Quarantine uncertain transactions and reconcile payment intents / partner references prior to replaying or recharging.

**Reconciliation:** Apply capture/reversal/reconciliation per business flow, idempotency, and approvals.

**Recovery:** Internal ledgers, partner records, and user states align with zero double charges.

### Scenario G — RTO Nearing Breach Due to Slower Restore Than Drilled

**Observation:** 6 TB restore lags on low volume throughput with 40 minutes left on target RTO.

**Decision:** IC updates forecasts, prioritizes journeys/scopes per policy, and weighs pre-designed degraded modes—never skip validation to hit the clock.

**Reconciliation:** Track critical path, capacity, replay, and validated data scope.

**Recovery:** Service hits defined criteria or clearly reports missed RTO; capacity/runbook fixes owned.

### Scenario H — Target Running Yet CDC Replay Generates Duplicates

**Observation:** Post-cutover, consumers re-read events processed prior to the recovery point, duplicating projections or side effects.

**Decision:** Isolate affected consumers/routes under authority, preserve offsets/DLQs, and align checkpoints with the restored DB.

**Reconciliation:** Rebuild projections or replay with idempotency/version guards; inspect partner side effects.

**Recovery:** Accurate event sets, zero duplicates, downstream freshness and user journeys pass.

## 16. Communicating When RPO/RTO Are Uncertain

### 16.1. Separating Targets from Achieved Outcomes

| Misleading Statement | Evidence-Based Phrasing |
|---|---|
| "RPO is 15 minutes so we only lost 15 minutes" | "Target RPO is 15 minutes; recovery point currently verified at 14:22 while reconciling ACKed transactions in the remaining window" |
| "Latest backup exists so data is safe" | "Latest backup located; verifying it predates corruption and the chain restores cleanly" |
| "Restore complete" when DB just booted | "Database booted on isolated target; business validation and cutover remain pending" |
| "RTO met" when health checks turn green | "Technical health checks passed; end-to-end RTO confirms once priority journeys recover" |
| "Zero data loss because replicas exist" | "Replica is a candidate source; checking lag, commit semantics, and potential logic-error replication" |
| "Queue fully replayed" | "Consumer checkpoint advanced; verifying completeness, ordering, and duplicates by event ID" |

### 16.2. Internal Update Template

> **14:45 ICT — INC-BACKUP-RECOVERY-EXAMPLE — Recovering**
>
> **Confirmed:** Production DB impacted by unintended deletion starting ~10:11. Recovery target building from base backup and verified logs up to 10:10:59.
>
> **RPO:** Policy target is 15 minutes; provisional recovery point set prior to faulty transaction. Valid transactions after that mark are under reconciliation; zero-loss is not declared.
>
> **RTO:** End-to-end recovery clock remains running; DB restore alone does not complete service recovery.
>
> **Actions:** DBA completing technical validation; data owner scoping transaction replay; app owner checking compatibility; IC holding cutover gate.
>
> **Next update:** Post business invariants, transaction reconciliation, and traffic-opening approval.

### 16.3. User Notifications

State affected features, which data may be unrefreshed or under verification, business-approved retry guidance, next update time, and support channels. Never expose internal recovery points or promise RPO/RTO without proof. Messages touching financial, personal, security, or legal obligations require respective owner sign-off.

## 17. Runbook Record and Coordination Pseudocode

### 17.1. Illustrative Incident Record YAML

Training template—not a production schema:

```yaml
incident_id: INC-BACKUP-RECOVERY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: recovering

impact:
  affected_journey: customer_orders
  affected_regions: [region-a]
  first_known_bad_at: "10:11 ICT"
  incident_reference_time: "10:30 ICT"
  data_integrity_status: suspect
  peak_severity: "Per policy"

objectives:
  target_rpo: "15 minutes"
  target_rto: "Per approved SLO"
  achieved_recovery_point: "10:10:59 ICT, pending validation"
  actual_rpo: unknown
  rto_started_at: "Time service disrupted per policy"
  rto_stopped_at: pending

backup_source:
  backup_id: "backup-full-0900"
  backup_type: full
  manifest_verified: true
  checksum_verified: true
  encryption_key_access: verified
  incremental_chain: "Not applicable in example"
  wal_archive_continuity: under_review
  restore_test_reference: "Evidence ID"
  source_known_good: pending

recovery:
  target_environment: isolated-recovery-db
  restore_state: in_progress
  wal_replay_target: "Before faulty transaction"
  old_writer_fenced: pending
  production_cutover_authorized: false
  acknowledged_transactions: under_reconciliation
  external_side_effects: under_review

roles:
  incident_commander: ic-oncall
  recovery_lead: dba-oncall
  backup_owner: backup-platform
  data_owner: orders-data-owner
  application_owner: orders-oncall
  security_key_owner: security-oncall

validation:
  technical_integrity: pending
  business_invariants: pending
  transaction_reconciliation: pending
  cdc_and_downstream: pending
  user_journey: pending
  cutover_approval: not_granted
```

Preserve `unknown`, `pending`, and `not_granted` accurately—never replace missing evidence with `false` or `0`. Real records require timezone-aware timestamps, evidence IDs, access controls, and approvals.

### 17.2. Recovery Gates Pseudocode

```text
impact = assess_user_data_and_business_harm()
source = identify_known_good_backup_and_log_chain()
recovery_point = select_point_before_first_bad_change()

verify_manifest_checksum_encryption_and_log_continuity(source)
verify_rpo_tradeoff_and_authorized_decision(recovery_point)

freeze_or_fence_writers_under_approved_policy()
preserve_current_source_logs_and_uncertain_transactions()

target = provision_isolated_recovery_environment()
restore_base_and_incremental_chain(target, source)
replay_logs_to_approved_recovery_point(target, recovery_point)

if technical_validation_passes(target):
    reconcile_business_data_and_external_side_effects(target)
else:
    keep_target_isolated()
    escalate_recovery_source_or_integrity_problem()

if business_validation_and_user_journeys_pass(target):
    obtain_cutover_approval()
    route_canary_traffic()
    verify_single_writer_and_end_to_end_correctness()
else:
    do_not_open_general_traffic()

record_achieved_rpo_actual_rto_unknowns_and_residual_owners()
```

This pseudocode contains no executable restore commands, grants no privileges, and never replaces real backup/DB runbooks.

## 18. Recovery Verification Gates

### 18.1. Eight Gates to Verify

| Gate | Required Evidence | Insufficient |
|---|---|---|
| **G1 — Recovery source** | Known-good backup, valid manifest/checksums, unbroken chain, key access | Backup file exists |
| **G2 — Recovery point / RPO** | Valid target point, continuous WAL/logs, ACKed transactions classified | Backup schedule or lone lag metric |
| **G3 — Technical restore** | DB boots, schemas/roles/indexes/constraints and integrity checks pass | Process Running |
| **G4 — Business correctness** | Invariants, entity sets, transaction IDs, object references match | Matching `COUNT`s |
| **G5 — External effects** | Payment/partner/file/event side effects reconciled | DB rows restored |
| **G6 — Writer authority** | Single valid writer, old source frozen/fenced, client routes aligned | DNS flipped or green health check |
| **G7 — RTO / user journeys** | Priority journeys complete and measured per RTO definition | Restore command exited |
| **G8 — Stability / handoff** | Replication, CDC, backlogs, fresh backups, capacity, and residual work owned | One synthetic request succeeded |

### 18.2. When to Monitor or Close an Incident?

- Transition to **monitoring** once primary harm is contained and service passes baseline checks while stability/backlogs remain monitored per policy.
- Mark **resolved** only when mandatory recovery gates pass or residual risks are formally accepted and handed off.
- Record **achieved RPO** and **actual RTO** separately from targets.
- Retain **peak severity** in history if policy demands.
- Document unverified transactions/tenants/objects, owners, deadlines, and re-escalation triggers.

### 18.3. Re-Escalation Triggers

Backup chain/checksum/key errors; restore target shows corruption or replay stops early; ACKed transactions missing on target; RPO breaches target or cannot be determined; storage/volumes throw post-restore errors; client retries create duplicates; CDC/queues/object store diverge; old writer accepts commits; or RTO nears breach without an approved degraded-mode plan.

## 19. Drills and Blameless Postmortems

### 19.1. Six Tabletop Drills

**Exercise A — Latest Backup Holds Corrupted Data.** Find first bad transaction time, select PITR target, and identify valid post-point transactions needing replay.

**Exercise B — WAL Archive Missing One Segment.** Full backup intact yet PITR stops short of desired time. Determine feasible recovery point, actual RPO, and business comms.

**Exercise C — Target Restored Yet Lacks Key.** Check KMS/HSM access, emergency privileges, and audits without sharing secrets in chat.

**Exercise D — DB Restored Yet Payment Partner Captured.** Reconcile by payment intent / partner reference, handle uncertain commits, and prevent double charges.

**Exercise E — RTO Nearing Breach Due to Slow Restore I/O.** Compute critical path, prioritize journeys or policy-approved degraded modes, never dropping validation to meet time.

**Exercise F — CDC Replay Causes Duplicates Post-Cutover.** Check checkpoints, idempotency, DLQs, and downstream side effects before scaling traffic.

Grade on **recovery-point reasoning, RPO/RTO accuracy, data preservation, authority, validation, communication, and decisions under incomplete evidence**.

### 19.2. Postmortem Questions

- Why hadn't the backup chain been restore-tested recently?
- Did backup catalogs track manifests, checksums, encryption keys, and WAL continuity?
- Was RPO measured by **acknowledged commits** or backup schedules alone?
- Did RTO include validation, reconciliation, cutover, and backlogs?
- Were synchronized snapshots available across dependent volumes/services?
- Could responders pinpoint the first bad transaction and a known-good recovery point?
- Were writer freeze/fencing and uncertain-commit procedures clear?
- Did the recovery target have capacity, networking, secrets, keys, and permissions ready?
- Were post-recovery-point transactions reconstructible via event/ledger sources?
- Did payment, object, and partner flows support idempotency/side-effect reconciliation?
- Were users properly informed about unverified data?
- Who owned unknown/residual data once the incident moved to monitoring?

Outputs need **owners, due dates, and acceptance criteria**: backup restore drills, WAL archive alerts, immutable backups, key-recovery rehearsals, RPO/RTO dashboards, isolated recovery environments, business validation scripts, uncertain-commit reconciliation, runbooks, and periodic tabletops. Improve systemic conditions rather than blaming individuals when processes or permissions were under-designed.

## 20. Checklist for Coordinating Backup Recovery by RPO/RTO

- [ ] Identified **user impact, data domains, tenants/regions, first bad time, and system of record**.
- [ ] Distinguished **backups, snapshots, replicas, PITR, logical exports, and event logs**.
- [ ] Target RPO/RTO have clear **start/stop definitions and business scope**.
- [ ] Verified **backup manifests, checksums, chains, log continuity, versions, and key access**.
- [ ] Selected recovery point **before faulty data**, never defaulting to the newest backup.
- [ ] Classified transactions into **ACKed, uncertain, failed, external side effects, and replayable**.
- [ ] Computed achieved recovery point and expected actual RPO—not backup intervals alone.
- [ ] Calculated RTO critical path spanning provisioning, restore, replay, validation, cutover, and user journeys.
- [ ] Protected current source, WAL/audits, good backups, and transaction evidence.
- [ ] Write paths **frozen/quiesced/fenced** under authority, verifying in-flight work and old writers.
- [ ] Recovery target built **in isolation** and blocked from traffic before passing gates.
- [ ] Restored full/incremental/log chain accurately to target; chain errors escalated.
- [ ] Technical validation verified schemas, permissions, indexes, constraints, integrity, and engine state.
- [ ] Business validation verified keys/versions, invariants, transactions, objects, and tenant correctness.
- [ ] Reconciled external side effects with payment/partner/file/event owners.
- [ ] Replays enforce allowlists, ordering, idempotency, dry-runs, and approvals—never re-running raw request logs.
- [ ] Cutover includes single-writer checks, routing, canarying, stop triggers, and approvers.
- [ ] Post-cutover verified user journeys, achieved RPO, actual RTO, CDC/replication, and backlogs.
- [ ] Communications separate **target vs. achieved**, known-good vs. unknown, and next update time.
- [ ] Residual work has owners/deadlines/re-escalation triggers; postmortem and restore drills scheduled.

**Remember:** A backup is merely a candidate source until **chains, logs, keys, and restore tests** prove it usable. RPO measures potential data-loss span; RTO measures service recovery duration against defined criteria. Pick a pre-fault recovery point, protect the live source, restore in isolation, reconcile transactions and side effects, and cut over only when **data is right, one valid writer holds authority, and users complete their journeys**.
