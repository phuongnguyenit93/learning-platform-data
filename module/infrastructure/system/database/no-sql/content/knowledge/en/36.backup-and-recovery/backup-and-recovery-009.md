# Full-Cluster, Single-Dataset, or Record-Group Recovery

A NoSQL cluster storing bookings encounters an incident. In one case, the entire cluster cannot serve because storage configuration is corrupted. In another case, a single collection was accidentally dropped while the rest of the cluster remains healthy. In a third case, only 37 bookings for one tenant had their prices overwritten wrongly while all new writes continue arriving normally.

All three are called **data recovery**, yet they cannot be solved with the same operation. Restoring the whole cluster from an old backup wipes valid writes committed after the backup time. Restoring a collection directly into the live environment can wipe indexes, triggers, or metadata, or cause version conflicts. Overwriting 37 records with historical data can erase valid post-error changes, resurrect deleted records, or trigger business events twice.

This lesson belongs to **NoSQL Database -> Backup and Recovery**, focusing on selecting and executing three recovery scopes:

1. **Full-cluster recovery:** rebuild the entire cluster/deployment or its affected fault domain, typically from physical snapshots paired with change logs if supported.
2. **Single-dataset recovery:** restore a clearly bounded database, keyspace, collection, table, index, or partition set without replacing unrelated data.
3. **Record-group recovery:** pinpoint the keys/documents/rows needing correction or restoration, typically via **staging restore + reconciliation + conditional writes**, never blindly overwriting from an old snapshot.

Decisions must be guided by **business objectives, recovery point, corruption scope, RPO/RTO, backup/PITR capabilities, and data consistency**.

> **Principle:** A backup is a **data source for recovery**, not a safe automatic "undo" button. Determine **which point-in-time state to recreate, which writes to preserve, which deletes must stay unresurrected, and which derived systems must resynchronize**. For selective recovery, restore into an isolated environment to inspect first, then apply changes through a conditional, auditable workflow.

> **Note:** Different NoSQL products have different snapshot, PITR, oplog/WAL, backup export, region failover, and restore semantics. Operation names in this lesson represent conceptual patterns; before executing, verify the documentation and exact engine/provider version in use, execution permissions, quotas, encryption keys, read/write guarantees, and rollback plans.

## 1. Recovery Means Returning to a **Correct State**, Not Merely Restarting

Four distinct objectives exist:

- **Availability recovery:** restore read/write serving, e.g., leader failover or replacing a failed node.
- **Data recovery:** reconstruct lost/corrupted source data from backups, logs, or another authoritative source.
- **Logical correction:** data remains present yet holds wrong values, requiring selective business repair.
- **Projection rebuilding:** read models, search indexes, or caches broke while the source of truth stayed intact.

If one replica dies while quorum/source remains intact, adding a fresh replica and syncing is **replica recovery**, not restoring the whole cluster from yesterday's backup.

If a Redis cache empties while the source remains accurate, cache warm-up beats restoring a stale cache snapshot.

If a search index drifts, **reindexing from source** beats restoring an outdated index snapshot.

### 1.1. First Questions to Ask

1. **Which source of truth is affected?** Primary cluster, collection, table, keyspace, cache, or projection?
2. **Is data genuinely lost or merely unreachable?** Does any node/replica/region still hold a clean copy?
3. **Physical or logical failure?** Storage corruption, ransomware, dropped table, mass update, stale replica, schema migration?
4. **When was the data last known good?** Pinpoint in UTC, operation IDs, and commit/version boundaries.
5. **Must newer data after that point be preserved?** In most selective-recovery cases, yes.
6. **Do verified backups exist, or only "job succeeded" statuses?**
7. **Does PITR/log history suffice to recover between two snapshots?**
8. **What are the RPO/RTO/SLOs and retention/deletion obligations?**

## 2. Three Recovery Scopes

| Criterion | Full Cluster | Single Dataset | Record Group |
| --- | --- | --- | --- |
| Example | Cluster loses all storage | `bookings` collection dropped | 37 bookings edited wrongly |
| Data source | Physical/logical backups + logs, replicas per contract | Namespace/table export/backup/PITR | Staging snapshot, audit/event logs, authoritative source |
| Blast radius | Broadest; may alter endpoints/topology | Medium; depends on metadata/indexes | Narrow by key, yet high business risk |
| Duration | Usually long; requires topology coordination | Depends on size and dependencies | Depends on locating keys and resolving conflicts |
| Primary risk | Losing post-restore writes; replacing whole system | Divergence from other datasets | Overwriting newer writes, resurrection, side effects |
| Verification | Cluster health, data, quorum, end-to-end invariants | Counts, schemas/indexes, referential invariants | Per-key versions/hashes, permissions, auditing |
| Cutover | DNS/routing/app endpoints or replace deployment | Namespace/alias switch, app routing | Conditional updates and per-key checks |
| Rollback | Keep old cluster / failback procedure | Keep old namespace copy | Reversal/operation ledger, version-aware corrections |

**Smaller scope is not automatically safer:** A set of 37 payment records may demand stricter verification than rebuilding millions of cache keys.

### 2.1. "Dataset" Must Be Explicitly Defined

Depending on the product, a "dataset" may be:
- A MongoDB database/collection.
- A DynamoDB table or partition-key item set.
- A Cassandra keyspace/table.
- An HBase table/column family/range.
- A Redis database, namespace/key prefix, or hash-slot range.
- A search index/alias.
- A tenant or business entity group spanning multiple stores.

Never assume an engine's native backup automatically supports selective restores at that exact boundary.

## 3. RPO, RTO, and Recovery Points

**RPO (Recovery Point Objective):** maximum acceptable data loss measured in time, relative to writes acknowledged per contract.

**RTO (Recovery Time Objective):** maximum target duration to restore a function/service to an acceptable state.

Example:
- RPO = 5 minutes.
- RTO = 60 minutes.
- Snapshots every 6 hours.
- No log replay/PITR.

If the last snapshot before an incident is 4 hours old, relying on that snapshot alone **fails the 5-minute RPO**, even if restoring completes in 20 minutes.

### 3.1. Calculating Actual RPO

Suppose:
- Incident starts at 14:00 UTC.
- Backup/PITR restores consistently to 13:57 UTC.
- Loss of access begins at 14:00 UTC.

The 3-minute gap estimates the **time-based** recovery window, yet does not confirm every write during those three minutes was lost. Cross-check operation ledgers and commit guarantees.

### 3.2. RTO Spans Multiple Phases

A model:

\[
RTO_{\text{actual}} =
T_{\text{detect}} + T_{\text{decide}} + T_{\text{provision}} +
T_{\text{restore}} + T_{\text{verify}} + T_{\text{cutover}}
\]

Omitting time for retrieving encryption keys, provisioning storage, building indexes, and validating data produces an overly optimistic RTO on paper.

### 3.3. "Point in Time" Is More Than a Timestamp

A system across shards/regions/partitions may lack a **single global total order**. Valid boundaries can be:
- Provider-supplied consistent snapshot timestamps.
- Transaction commit sequences.
- Oplog/WAL positions.
- Per-partition checkpoint vectors.
- Snapshot IDs + log chains.

Never treat a raw UTC timestamp as proof that all shards captured an atomic state unless tooling guarantees it.

### 3.4. Rolling Back to the Past Differs from Fixing a Logic Error

If a faulty operation ran at 12:00 while other writes from 12:00 to 14:00 were valid:
- A **full-cluster** restore to 11:59 erases all valid subsequent writes.
- Recovering **only the 37 affected records** from clean state reconciled with post-12:00 changes fits far better.

## 4. Backups Are Not Replication

Replication delivers availability and node recovery, yet:
- A faulty `DELETE` replicates to all replicas.
- Ransomware or compromised credentials can wipe online copies.
- Logical corruption replicates.
- Replica lag is not long-term history.

Backups need:
- Consistency boundaries.
- Retention.
- Isolation from production write/delete privileges.
- Encryption/key recovery.
- Integrity and restore verification.
- Offsite/off-account copies per threat model.
- Immutable/versioned copies where appropriate.

### 4.1. Physical Snapshots

Capture storage/files/blocks per engine/provider mechanics:
- Often faster for large clusters.
- Restores typically require topology/engine compatibility.
- May embed internal metadata.
- Do not natively support cherry-picking a few records.

A volume snapshot not quiesced/checkpointed per engine contract can be **inconsistent**, even if storage reports snapshot success.

### 4.2. Logical Exports

Export documents/rows and optionally schemas/metadata:
- Easy to filter a namespace or subset.
- Easy to load into staging environments.
- Must handle data types, indexes, TTLs, versions, and consistency boundaries.
- Full scans impose heavy I/O.
- Do not guarantee transactional snapshots if a scanner reads pages at shifting points in time.

### 4.3. Incremental Backups and Logs

- Full snapshots form the baseline.
- Incremental snapshots/logs record subsequent changes.
- PITR needs complete chains, matching ordering/epochs, and zero retention gaps.
- Restores must verify all segments/checksums/metadata.

**Having WAL/oplog files does not mean you have an engine-guaranteed PITR workflow.**

### 4.4. Snapshotting a Replica

When snapshotting a secondary:
- It may lag behind the primary.
- It may lack writes just ACKed per contract.
- Consistency restrictions may apply.
- Record source replica, last applied position, and snapshot boundary.

## 5. Scope Decision Diagram

~~~~mermaid
flowchart TD
    I["Incident: data unavailable / wrong"] --> A{"Authoritative source intact?"}
    A -->|Yes| P{"Only derived view/cache broken?"}
    P -->|Yes| REBUILD["Rebuild projection/cache from source"]
    P -->|No| LOGIC{"Small known key set affected?"}
    LOGIC -->|Yes| SELECT["Isolated restore + selective repair"]
    LOGIC -->|No| DATA["Restore affected dataset to staging"]
    A -->|No| EXTENT{"Whole cluster lost?"}
    EXTENT -->|Yes| CLUSTER["Cluster recovery from verified backups/logs"]
    EXTENT -->|No| DATA
    SELECT --> VERIFY["Consistency + business verification"]
    DATA --> VERIFY
    CLUSTER --> VERIFY
    REBUILD --> VERIFY
    VERIFY --> CUTOVER["Controlled cutover and monitoring"]
~~~~

### 5.1. Do Not Decide Solely by Record Count

One faulty logical update can affect:
- Certain source records.
- Derived search indexes.
- CDC consumers.
- Caches.
- Financial ledgers.
- Notification history.

"Only 37 records" does not mean only 37 writes during recovery: inspect **dependencies and derived systems**.

## 6. Map Dependencies Before Restoring

One booking may appear across:

~~~~mermaid
flowchart LR
    API["Booking API"] --> MAIN[("NoSQL source")]
    MAIN --> CDC["CDC/outbox"]
    CDC --> INDEX[("Search index")]
    CDC --> COUNTS[("Aggregated counters")]
    MAIN --> CACHE[("Redis/cache")]
    MAIN --> AUDIT[("Audit/operation ledger")]
    MAIN --> BACKUP[("Backup/PITR")]
    PAY["Payment provider"] --> AUDIT
    RECON["Recovery coordinator"] -.-> MAIN
    RECON -.-> INDEX
    RECON -.-> COUNTS
    RECON -.-> CACHE
~~~~

Ask:
- Which store is authoritative for each field?
- Can projections rebuild from source?
- Must historical events be preserved?
- If writing recovered records back, will CDC emit fresh events?
- Will emails, payments, or webhooks fire again unintentionally?
- Must personally deleted data stay deleted?

**Never restore caches/search from old backups when the current source has moved on and can rebuild projections more accurately.**

## 7. Full-Cluster Recovery: When Is It Appropriate?

Consider whole-cluster recovery when:
- Cluster/storage holds no valid authoritative copy left.
- Multiple shards/tables are corrupted without a narrow boundary.
- Disaster recovery requires standing up a new cluster in another region.
- Quorum loss accompanies substantial data loss.
- Widespread corruption makes collection-level recovery untrustworthy.
- A full consistency boundary must be restored across mutually dependent namespaces.

Whole-cluster restore is usually unnecessary when:
- One node failed while replicas remain intact.
- Only search indexes need rebuilding.
- One collection dropped while backups support selective recovery.
- A small group of records needs logical repair.

### 7.1. What Does Whole-Cluster Recovery Include?

More than copying database files:
- Cluster/topology metadata.
- Shard/partition/replica memberships.
- Schemas, indexes, constraints/validators.
- Encryption keys and certificates.
- Users/roles/ACLs per policy.
- Application configurations/endpoints.
- CDC connector states/checkpoints.
- Backups, logs, and recovery timestamps.
- Capacity/storage/networking.
- Read/write consistency.
- Data correctness verification.

### 7.2. Recovery Environment Must Be Isolated

Prefer standing up a separate **recovery cluster**:
- Do not use production DNS/credentials by default.
- Block ordinary application writes.
- Prevent CDC/replay consumers from causing unintended side effects.
- Enforce restricted networking and IAM.
- Access backups read-only.
- Apply resource tags, TTLs, and auditing.

Restoring directly over the old cluster increases blast radius and weakens rollback options.

## 8. Full-Cluster Recovery: General Procedure

### Step 1 — Freeze Scope and Evidence

- Log the incident ID.
- Determine incident time and last known good time.
- Capture accessible logs, checkpoints, and topology metadata.
- Protect unaffected backups.
- Avoid accidentally destroying forensic evidence.

### Step 2 — Select the Backup Chain

Select:
- A valid full snapshot.
- Contiguous incremental/log segments if PITR is required.
- Matching backup revision and encryption keys.
- Region/account able to read the copies.
- Version compatibility.
- Integrity manifests/checksums.

Never rely solely on a "backup job succeeded" dashboard.

### Step 3 — Provision the Target Cluster

- Sufficient storage for data + indexes + compaction + catch-up headroom.
- Compatible engine version/configuration available.
- Networking, TLS, IAM/ACLs.
- Shard/partition layout matching the restore plan.
- IOPS/throughput sized for restore and post-cutover workloads.

### Step 4 — Restore and Replay

- Apply snapshots via official tooling.
- Replay incremental logs to the selected boundary if supported.
- Never skip missing segments.
- Respect epoch/partition ordering.
- Keep application writers off the cluster mid-restore.

### Step 5 — Verify

- Cluster membership/quorum/replication.
- Data counts/ranges/checksums.
- Schemas/indexes/TTLs.
- Business invariants.
- Synthetic read/write queries.
- Data freshness and version checks.
- Security/permissions.

### Step 6 — Cutover

- Execute freeze/dual-write/routing per runbook.
- Prevent split-brain between old and new authoritative clusters.
- Switch service discovery/connection strings properly.
- Fence old write owners.
- Monitor errors/rates/latency and data drift.

### Step 7 — Post-Recovery

- Record actual recovery point and RPO/RTO.
- Reconcile writes at risk of loss.
- Rebuild caches/search/projections if needed.
- Plan failback.
- Retain evidence and backups per policy.

## 9. Newer Post-Backup Data: Risks of Whole-Cluster Restore

A timeline:

~~~~text
11:00 Snapshot S
11:30 Booking A created
11:45 Booking B cancelled
11:50 User privilege revoked
12:00 Cluster damaged
~~~~

Restoring the whole cluster from the 11:00 snapshot:
- Booking A vanishes from the restored copy.
- Booking B may revert to its prior state.
- The revoked privilege may reappear as active.
- Downstream systems may still remember post-11:00 events.

In transactional systems, the issue is not merely "losing an hour of data" but **causal and security desynchronization**.

### 9.1. Use PITR When Available

With an 11:00 snapshot plus logs replayable cleanly through 11:59, effective RPO shrinks. Still verify:
- Complete log segments.
- Commit ordering.
- Supported recovery semantics.
- Cross-shard transactions.
- Last durable position.
- External side effects occurring after the cutoff.

### 9.2. Recovery Cannot Undo External Actions

A sent email, captured payment, or processed webhook does not "roll back" when the database reverts. You need:
- Operation ledgers.
- Provider reconciliation.
- Idempotency keys.
- Compensating workflows per policy.
- Audits of irreversible events.

### 9.3. Revoked Privileges Must Be Reconciled

When restoring an older snapshot, access permissions and privacy deletions must reapply post-snapshot revocations/deletions; otherwise revoked access or deleted PII resurrects.

## 10. Single-Dataset Recovery: Defining the Exact Namespace

A dataset typically means:
- A collection/database.
- A keyspace/table.
- An index.
- A partition/tenant group.
- A namespaced set of cache keys.

Questions:
- Do backups natively support selective restore?
- If not, can the full cluster restore into staging to export the needed namespace?
- Does the namespace depend on external schemas/indexes/ACLs or data?
- Must newer post-backup writes be preserved?
- Which consumers/CDC pipelines write to this namespace?
- Should aliases/routes switch instead of overwriting in place?

### 10.1. Restoring a Collection Is More Than Documents

Account for:
- Indexes/unique constraints.
- Validators.
- TTL indexes.
- Collations.
- Sharding/partition metadata.
- Triggers/change streams.
- Roles/privileges.
- Downstream search/CDC.
- Application schema/serializer versions.

A logical export missing indexes restores documents while making every query crawl.

### 10.2. Namespace Naming and Tenant Isolation

Never import source namespace A into production B without explicit mappings. Use explicit source -> target maps—avoid broad wildcards or mixing tenants.

### 10.3. Cross-Dataset Reconciliation

NoSQL frequently stores denormalized data:
- `Bookings`.
- `BookingByUser`.
- `BookingByDay`.
- `InventoryCounters`.
- `Payments`.

Restoring only `Bookings` to an older time leaves the other tables out of sync. Identify:
- Authoritative stores.
- Derived copies.
- Cross-table invariants.
- Repair/rebuild procedures.

## 11. Safe Dataset Recovery via Staging

Typical workflow:

~~~~mermaid
flowchart TD
    B["Verified backup at time T"] --> S["Isolated staging restore"]
    S --> X["Extract target namespace and metadata"]
    X --> D["Diff against live dataset"]
    D --> P["Choose replace vs merge vs correction"]
    P --> W["Fence writers / guard versions"]
    W --> A["Apply bounded restore plan"]
    A --> V{"Counts, hashes and invariants pass?"}
    V -->|No| Q["Quarantine and repair"]
    Q --> A
    V -->|Yes| C["Controlled routing/alias cutover"]
    C --> M["Monitor and record RPO/RTO"]
~~~~

### 11.1. Staging Restores Are a Crucial Safeguard

Never overwrite production just to inspect a backup:
- Inspect keys/versions/TTLs.
- Run diffs.
- Check schemas/indexes.
- Extract the exact subset.
- Test upgrades/migrations.
- Decide to cut over or abort without losing live data.

### 11.2. Replace vs. Merge Differ

**Replace namespace:** target mirrors the dataset at the selected boundary. Fits full namespace recovery once newer writes are handled.

**Merge/selective update:** repairs specific keys guarded by expected live versions; fits when many valid newer writes exist.

Never call a bulk upsert onto an existing target "exact snapshot restore," as old keys absent from the snapshot remain on the target.

### 11.3. Datasets Receiving Active Writes

If the source continues mutating:
- Restore scans may read mixed timestamps.
- Live writes may overwrite staging work.
- Old backfills may clobber newer versions.
- Deletes may be skipped.
- A snapshot+CDC boundary or maintenance/fencing window is required.

## 12. Choosing Between In-Place Restore and Clone/Cutover

| Approach | Advantages | Risks |
| --- | --- | --- |
| In-place restore | Simple access path | Mixes old/new, hard to roll back, partial visibility |
| Clone table/collection then cut over | Pre-verified; easier rollback | Needs extra storage and routing/cutover logic |
| Targeted conditional repair | Narrow; preserves other records | Requires exact key/conflict identification |
| Rebuild derived view from source | Independent of old backups | Requires capacity and intact source |
| Whole-cluster restore to new cluster | Isolates blast radius | High time/capacity cost and topology changes |

### 12.1. Cutover Is Not Automatically Atomic Across Systems

Swapping a search alias may be atomic within the engine's index routing. It is not atomic across:
- NoSQL source writes.
- CDC checkpoints.
- Redis cache invalidation.
- External service calls.

Design migration barriers, fencing, versioning, and monitoring.

### 12.2. Rolling Back to the Old Target Is Not Always Safe

Post-cutover, the old target misses newer writes. Before rolling back:
- Verify the old target is fresh enough.
- Have a plan for tail changes or rebuilding.
- Never silently send traffic back to a stale snapshot ignoring RPO.
- Enforce source-of-truth authority.

## 13. Record-Group Recovery: Choosing the Right Keys and Versions

Example: 37 bookings of tenant T-42 got bad `amountMinor` updates at 12:00. Since then:
- 8 bookings received valid status changes.
- 3 bookings were deleted.
- 2 bookings were refunded.
- 24 bookings saw no further changes.

Taking the 11:59 documents and replacing all 37 whole objects:
- Erases 8 valid status updates.
- Resurrects 3 deletes.
- Risks losing track of 2 refunds.
- Rewinds versions, desyncing downstream CDC/indexes.

You need **field- and business-level recovery**, not blind object replacement.

### 13.1. Identify the Affected Key Set

Sources include:
- Operation/audit ledgers.
- Request IDs and batch job logs.
- CDC event logs within retention.
- Versioned backup snapshots.
- Delta manifests.
- Query fingerprints and tenant scope.
- Database queries on change markers if trustworthy.

Knowing only "all records updated within an hour" with unreliable timestamps leaves scope incomplete. Never assume all affected keys were found without proof.

### 13.2. Separate Old State from Current State

For each key:
- Snapshot state at the recovery point.
- Live authoritative state.
- Valid post-incident changes.
- Faulty changes needing reversal.
- Delete/TTL/version state.
- Domain invariants.
- External side effects.

### 13.3. Each Record May Need a Different Decision

| Key | State in Snapshot | Current Live State | Decision |
| --- | --- | --- | --- |
| A | `amount=100`, `status=PENDING`, v7 | `amount=999` wrong, `status=PENDING`, v8 | Fix amount if no newer writes |
| B | `amount=200`, `status=PENDING`, v4 | `amount=999` wrong, `status=CONFIRMED`, v6 | Keep new status; fix amount per policy |
| C | `amount=300`, `status=CONFIRMED`, v9 | Deleted at v10 | Do not resurrect if delete was valid |
| D | `amount=400`, `status=CONFIRMED`, v11 | Refund completed, amount metadata differs | Reconcile ledger before correction |
| E | `amount=500`, `status=PENDING`, v2 | `amount=500`, v2 | No change needed |

Decisions must rest on **authority and business history**, not raw version numbers alone.

## 14. Selective Repair Strategies

### 14.1. Replace Whole Document

May fit when:
- The record received zero writes after the recovery point.
- The entire document is confirmed corrupted.
- Version/conditional updates guard the write.
- Restoring triggers no side effects.
- Restore policy allows full replacement.

Watch out for schemas, indexes, TTLs, and newer fields absent from the snapshot.

### 14.2. Patch Specific Faulty Fields

Often better for logical corruption:
- Faulty data is isolated to specific fields.
- Other fields hold valid newer updates.
- Correct values are verifiable from backups/ledgers.
- Conditional checks guard the live version.
- Domain validation applies.

### 14.3. Reconstruct from Event Ledger

With complete operation history, you can:
- Read pre-incident state.
- Exclude faulty operations per policy.
- Replay valid post-incident operations.
- Emit a **new correction event** at the current version.

Never assume an event log keeps full history or that replay is safe for external side effects.

### 14.4. Restoring Deleted Records

Distinguish:
- Accidental delete needing recovery.
- Valid post-snapshot delete.
- Privacy/legal-retention erasure.
- Natural TTL expiration.
- Soft delete/tombstone.

Restoring a record from backup may violate policy if it was validly deleted.

## 15. Deletes, Tombstones, and Resurrection

A timeline:

~~~~text
11:59 B-901 exists, version 18
12:05 B-901 deleted, version 19
13:00 Restore from 11:59 without checking live state
13:01 B-901 exists again -> resurrection
~~~~

If the deletion was valid, this is a serious bug.

### 15.1. Do Not Process Only Keys Present in the Snapshot

Old snapshots contain records deleted later. Restore logic must check:
- Does the live source still hold the record?
- Is there a delete tombstone/version?
- Under which policy did deletion occur?
- Was an erasure request submitted?
- Has TTL expired?

### 15.2. Tombstone Retention

Once tombstones are garbage-collected, record absence does not show *when* deletion occurred. Sometimes you need:
- A deletion ledger.
- Audits.
- Backup lineage.
- Authoritative current state.
- Full target rebuild from current source.

### 15.3. Prevent Late Events from Resurrecting Data

If a projector applies `DELETE v20` and a delayed `UPSERT v19` arrives, version-aware apply or tombstones/watermarks are needed. Selective restores must never blindly write snapshot v19 as an unconditional v21 event.

### 15.4. Privacy Erasure

Restoring old backups can recreate PII deleted on request. You must:
- Consult the erasure ledger/policy.
- Reapply deletions before opening traffic.
- Block search/caches from re-indexing deleted data.
- Follow backup retention/erasure workflows per applicable law and policy.
- Ensure staging environments do not retain PII past limits.

## 16. TTL, Expiration, and Recovery Time

A snapshot captures a key with 5 minutes of TTL remaining at capture time. Three days later, restoring the key with a fresh 5-minute TTL alters semantics; uncontrolled restores can extend data lifespan past policy.

Record:
- Absolute expiry instant where available.
- TTL policy/version.
- Snapshot time.
- Restore time.
- Source clock and timezone semantics.
- Logical expiry vs. physical reclaim.

### 16.1. Illustrative Expiry Policy

If a record has `expiresAt=2026-11-14T12:00Z` while restoring on `2026-11-15`:
- A policy may choose **not to recreate** already-expired records.
- If audits require retention, store audit data under a separate policy.
- Never blindly "reset TTL" for every record.

### 16.2. Redis TTL Differs from Source Expiry

Restoring Redis cache from an old RDB may diverge from source state. Cached data may be stale and require:
- Controlled namespace flushing.
- Rewarming from source.
- Version/invalidation generations.
- TTL re-evaluation.

### 16.3. TTL and Deletion Are Not Always Identical

In many engines, logical expiry hides records from queries before background compaction reclaims bytes. Never use disk-reclaim timing as proof of logical state at a recovery point.

## 17. Consistency When Snapshotting Multiple Shards/Tables

A common mistake: reading collection A at 10:00, collection B at 10:05, and calling it "a 10:00 full-system snapshot."

During those 5 minutes:
- A booking was created.
- Inventory was decremented.
- Payment metadata changed.

Combining snapshots from two different times violates invariants.

### 17.1. Consistent Snapshot Boundaries

If engine/provider supports:
- A shared snapshot timestamp H.
- Transactionally consistent exports.
- Snapshots plus log watermarks.
- A coordinator managing consistent cuts.

Use that mechanism and record its metadata.

### 17.2. Without Cross-Table Snapshots

Design one of:
- Quiescing writes in a controlled window.
- App-level checkpoints/barriers.
- Event sourcing/log snapshots with clear guarantees.
- Cross-store reconciliation after restore.
- Accepting and documenting consistency limitations.

Never claim strong consistency if tooling merely copies individual files/partitions at different times.

### 17.3. Replication and Quorum

A follower/secondary snapshot may omit ACKed writes depending on read/write consistency contracts. Record replica lag and commit watermarks—not just wall-clock snapshot times.

### 17.4. Multi-Region Backups

Each region maintains its own logs/tokens/epochs. Never add offsets or pick one global latest timestamp if multi-region writes lack total ordering. Define authority and conflict-resolution policies.

## 18. PITR: Snapshots Paired with Change Logs

An ideal PITR workflow:

~~~~text
Full snapshot S at H0
   |
   +-- continuous valid log records after H0
   |
   +-- selected recovery frontier H1
   |
   +-- replay supported changes to H1
   |
   v
State consistent at H1
~~~~

Requirements:
- Complete log chain.
- Correct ordering/transactions.
- No missing or expired segments.
- Matching source lineage/topology.
- Compatible schemas/engine versions.
- Sufficient retention.
- Integrity checks.
- Provider-supported replay protocol.

### 18.1. PITR Does Not Automatically Undo a Single Bad Operation

To remove a bad mass update while preserving later valid updates, pure PITR prior to the mistake drops those later updates. A better strategy:
- Restore staging to just before the error.
- Extract correct values.
- Compare against live state.
- Apply selective corrections via conditional writes.
- Reconcile domain events.

### 18.2. Log Retention

A consumer/backup job offline past log retention cannot replay to the desired point. Never seek `latest` and pretend missing history was restored.

### 18.3. Unknown Commits

If an incident hits while a write timed out, never assume rollback. Use `operationId`/idempotency ledgers and authoritative reads at the recovery boundary.

## 19. Java 21: Selective Restore Plan Model

Before writing to the database, generate an **inspectable and auditable plan**.

~~~~java
import java.time.Instant;

public record SnapshotRecord(
        String tenantId,
        String bookingId,
        long backupVersion,
        boolean deletedAtBackup,
        Long amountMinor,
        String status,
        Instant snapshotTime
) {}

public record LiveRecord(
        String tenantId,
        String bookingId,
        long currentVersion,
        boolean deletedNow,
        Long amountMinor,
        String status
) {}

public enum RestoreAction {
    NO_CHANGE,
    REVIEW_MANUALLY,
    PATCH_APPROVED_FIELDS,
    KEEP_DELETED,
    RESTORE_DELETED_WITH_APPROVAL
}

public record RestoreProposal(
        String bookingId,
        RestoreAction action,
        long expectedLiveVersion,
        String reason
) {}
~~~~

### 19.1. Planning Rules (No Direct Writes)

~~~~java
public final class RestorePlanner {
    private RestorePlanner() {}

    public static RestoreProposal propose(
            SnapshotRecord oldState,
            LiveRecord liveState,
            boolean amountWasCorrupted
    ) {
        if (oldState == null || liveState == null) {
            return new RestoreProposal(
                    oldState == null ? "unknown" : oldState.bookingId(),
                    RestoreAction.REVIEW_MANUALLY,
                    -1,
                    "Missing comparison state"
            );
        }

        if (!oldState.tenantId().equals(liveState.tenantId())
                || !oldState.bookingId().equals(liveState.bookingId())) {
            return new RestoreProposal(
                    liveState.bookingId(),
                    RestoreAction.REVIEW_MANUALLY,
                    liveState.currentVersion(),
                    "Identity or tenant mismatch"
            );
        }

        if (liveState.deletedNow()) {
            return new RestoreProposal(
                    liveState.bookingId(),
                    RestoreAction.KEEP_DELETED,
                    liveState.currentVersion(),
                    "Do not resurrect without explicit approval"
            );
        }

        if (!amountWasCorrupted) {
            return new RestoreProposal(
                    liveState.bookingId(),
                    RestoreAction.NO_CHANGE,
                    liveState.currentVersion(),
                    "No approved corrective field"
            );
        }

        return new RestoreProposal(
                liveState.bookingId(),
                RestoreAction.PATCH_APPROVED_FIELDS,
                liveState.currentVersion(),
                "Amount correction requires finance validation"
        );
    }
}
~~~~

**This snippet does not verify that the backup amount is the right value.** It only performs preliminary classification, never replacing audit/ledger review and post-snapshot valid updates.

### 19.2. What Should Be Logged in the Restore Plan?

- `RecoveryId`.
- `IncidentId`.
- Backup ID and snapshot time.
- Live read boundary.
- Tenant/key.
- Old version and current version.
- Desired changed fields.
- Domain approval.
- Source evidence reference.
- Idempotency operation ID.
- Expected live version.
- Outcome and audit timestamp.
- Replay/CDC handling.
- Rollback/compensation reference.

Omit raw PII or secrets from logs whenever unnecessary.

## 20. Conditional Patch Instead of Blind Replace

A MongoDB idea:

~~~~java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

public final class ApprovedBookingRepair {
    public static boolean repairAmount(
            MongoCollection<Document> collection,
            String tenantIdFromTrustedRecoveryScope,
            String bookingId,
            long expectedCurrentVersion,
            long approvedAmountMinor
    ) {
        if (approvedAmountMinor < 0) {
            throw new IllegalArgumentException("negative amount");
        }

        // Caller must have approved this key, amount, and operationId.
        UpdateResult result = collection.updateOne(
                and(
                        eq("tenantId", tenantIdFromTrustedRecoveryScope),
                        eq("bookingId", bookingId),
                        eq("version", expectedCurrentVersion),
                        ne("deleted", true)
                ),
                combine(
                        set("amountMinor", approvedAmountMinor),
                        inc("version", 1L)
                )
        );

        return result.getMatchedCount() == 1L;
    }
}
~~~~

### 20.1. What Is Protected

- Tenant comes from a trusted scope, not an untrusted client.
- Only approved fields change.
- Compare-and-set guards against current version.
- Newer status values stay untouched.
- Deleted documents are not resurrected.
- Increments version per convention rather than rewinding to `backupVersion`.

### 20.2. What Is Still Missing

- OperationId/idempotency ledger atomic with the write.
- Audit events and domain approvals.
- Verifying `approvedAmountMinor` against the authoritative ledger.
- Recovery permissions and 4-eyes review.
- Protection for hard-deleted records lacking a `deleted` flag.
- Distinguishing `matchedCount=0` due to conflict vs. absence vs. permissions.
- Unknown commit outcomes on timeouts.
- Downstream impact on CDC/projections.
- Schema migrations.
- Transaction boundaries if repairing multiple records sharing an invariant.

**Never run the snippet above on production as a live repair utility.** It illustrates the conditional patch pattern.

## 21. Idempotency, Retries, and Batched Recovery

A restore batch might encounter:
- 100 keys committed.
- 20 keys timed out.
- 5 keys conflicted.
- Process restarted.

If re-running the whole batch:
- Already-committed writes must never emit duplicate side effects.
- Conflicts must be reviewed.
- Unknown commits must be reconciled.
- Never blindly mark the whole batch DONE.

### 21.1. Operation Ledger

A record:

~~~~json
{
  "recoveryId":"REC-517",
  "operationId":"REC-517:T42:B901:amount",
  "key":"T42#B901",
  "requestedChange":"amountMinor-correction",
  "expectedVersion":21,
  "state":"COMMITTED",
  "resultingVersion":22
}
~~~~

The ledger should carry consistency/transaction guarantees matching the target, or handle reconciling unknown outcomes.

### 21.2. Retry Only While Preconditions Still Hold

If `expectedVersion=21` and live moved to v23 due to a user update:
- Do not force a retry by blindly updating `expectedVersion` to the new value.
- Re-read and check whether the newer change is valid.
- Recalculate the correction.
- Require manual approval where appropriate.

### 21.3. Bulk Upsert Is Not an Atomic Multi-Record Transaction

A batch can partially succeed. Never checkpoint a whole batch as done if any entries failed. Track counts:
- Planned.
- Applied.
- Skipped.
- Conflicted.
- Unknown.
- Failed.
- Verified.

### 21.4. External Side Effects

Restore operations can trigger event listeners. Distinguish:
- State corrections.
- Business commands.
- Historical replay.
- Notifications/payments.

Never replay history as if the user confirmed or canceled a booking a second time.

## 22. Reconciliation: Proving Restored Data Is Accurate

Minimum checks:
- **Membership:** right keys present/absent per authority.
- **Version:** states did not regress against policy.
- **Field values:** values restored or preserved accurately.
- **Schema:** valid types/codecs.
- **Index/query paths:** queries observe target state per freshness contract.
- **Cross-store invariants:** counters, references, constraints.
- **Security:** tenant/role/privacy effects intact.
- **Completeness:** affected key set fully covered.

### 22.1. Do Not Compare Row Counts Alone

Source and target may both hold 1 million rows while one holds A and the other holds B. Counts match while membership diverges.

### 22.2. Canonical Digests

Compute digests over authoritative fields after normalizing:
- Field ordering.
- Numeric types/precision.
- `null` vs. absent.
- Timestamps/timezones.
- Unicode.
- Schema/transform versions.
- Delete semantics.

Compare source and target at the same boundary and policy; raw JSON hashes can differ even when business state matches.

### 22.3. A Higher Version Is Not Automatically Right

Record v30 may result from a faulty mass update while v29 was right. Never pick max version as the winner when undoing a bad operation. **Version guards protect concurrency**, while business correctness relies on sources of truth and audits.

### 22.4. Snapshot Boundaries

When the source keeps writing during verification:
- Source at v31 at T1.
- Projection at v30 at T2.
- The mismatch may simply be legitimate lag.

Use consistent read boundaries, versioned comparisons, or grace windows rather than raising false corruption alarms.

## 23. MongoDB: Cluster, Collection, and Document Restores

Mechanisms include:
- Tool/managed-backup consistent snapshots.
- Physical backups.
- Logical dumps/exports.
- Oplog/change-stream history within valid backup/PITR workflows.
- Restoring into staging deployments.
- Exporting/importing a namespace.
- Selective document reconciliation.

### 23.1. Cluster/Sharded Deployments

For sharded MongoDB, never copy separate shard snapshots independently and call them a consistent cluster backup without a supported coordinator. Account for:
- Topology/config server metadata.
- Consistency boundaries.
- Shard identities.
- Transactions/chunk migrations.
- Index definitions.
- Authentication/encryption metadata.
- Restore version compatibility.

### 23.2. Logical Namespace Restores

A logical dump may capture documents and index metadata depending on tools/options. When restoring one collection:
- Target the namespace explicitly.
- Avoid overwriting the production collection unverified.
- Restore into a staging namespace.
- Verify unique indexes, validators, TTLs, and collations.
- Compare BSON types.
- Cut over or selectively repair.

### 23.3. Document-Level

If only 37 documents are needed:
- Extract historical copies from an isolated restore.
- Enforce authoritative keys and tenant scope.
- Verify versions and target fields.
- Apply conditional patches.
- Check CDC/search/caches.

Never blindly run `replaceMany`/`replaceOne` from raw document dumps.

### 23.4. Oplog/PITR Caveats

Arbitrarily pairing a logical snapshot with oplog entries may fail PITR across topology changes, transactions, balancer activity, or log gaps. Follow vendor-verified procedures—never manually parse resume tokens to guess recovery points.

### 23.5. Change Streams

A restore may force change stream consumers to rebootstrap or switch token lineages. Never treat old resume tokens as portable to a new cluster. Plan checkpoint resets/rebuilds and side-effect controls.

## 24. DynamoDB: Table Backups/PITR and Selective Items

In DynamoDB, backup/PITR procedures operate per table and service-supported time windows. A key operational fact: restores typically **create a new table** rather than overwriting the active table in place.

### 24.1. Table-Level Restores

- Select a supported backup or recovery timestamp.
- Restore to a new table.
- Inspect resulting schemas, indexes, encryption, capacity, and settings.
- Reapply configurations not automatically restored.
- Review IAM, streams, TTLs, alarms, autoscaling, and integrations.
- Execute controlled application routing/cutover.

Never assume all table settings, stream configurations, global-table replication, or resource policies copy verbatim: verify docs for your exact restore mode.

### 24.2. Item-Level Restores

To fix a handful of items:
- Restore the source table backup to a staging table.
- Query/scan target keys with consistent reads where supported.
- Reconcile against the live table.
- Use conditional `PutItem`/`UpdateItem` on the live table.
- Avoid unconditional batch imports overwriting newer state.
- Handle retries, idempotency, and delete semantics.

### 24.3. PITR and Global Tables

Tables in a global-table deployment follow region replication and conflict semantics. Identify:
- Region/table authority.
- Recovery point per region.
- Separate resource created by restore.
- How to rejoin global tables post-restore.
- Replication/stream side effects.
- Write conflicts and ordering.

Never assume restoring in region A restores transactionally consistent state across all regions.

### 24.4. DynamoDB Streams

Streams retain finite history; never assume they can replay days of changes from an old backup. For current-state projections, staging table restore + rebuild often beats replaying missing events.

## 25. Cassandra: Keyspace/Table Snapshots and Cluster Consistency

Cassandra offers SSTable snapshots/backups and commitlogs depending on deployment. Restore cases include:
- Full cluster / new nodes.
- Keyspace/table snapshots.
- Selected partitions/rows queried/exported from staging.
- Replica repair/rebuild when only one node fails.

### 25.1. Never Copy SSTables Unconditionally

SSTables are bound to:
- Table schemas/IDs.
- Token ranges/ownership.
- Compression/format versions.
- Tombstone/TTL state.
- Compaction/repair history.

Follow supported restore procedures/tooling. Never assume dropping files into a running cluster's data directory is safe or sufficient.

### 25.2. Per-Node Snapshots Lack Global Atomicity

Each replica/node may sit at a different watermark. For clusters:
- Pick consistency boundaries.
- Ensure compatible schemas/topology.
- Check commitlog retention.
- Verify replica synchronization.
- Repair/rebuild per policy.

### 25.3. TTLs/Tombstones

Snapshots holding old SSTables carry tombstones and TTLs that evolve over time. Never let older imports resurrect deleted records or restart TTL clocks unexpectedly.

### 25.4. Selective Partition/Row

When only a few partitions are corrupted:
- Restore the table/keyspace into staging.
- Extract authoritative rows.
- Apply app-level conditional restores if semantics permit.
- Check wide partitions, clustering orders, and timestamps/TTLs.
- Avoid writing back with timestamps that let stale writes win unexpectedly.

## 26. HBase: Table Snapshots, Clones, and Row-Level Repair

HBase offers table/region snapshots, clones/restores, and WAL/replication mechanisms per version and deployment.

### 26.1. Table-Level

- Identify the table snapshot ID.
- Clone the snapshot to a new table for staging when needed.
- Verify column families, compression, versions/TTLs, and region assignments.
- Restore using supported admin procedures.
- Reconcile application indexes/read models.
- Cut over with proper permissions and endpoints.

### 26.2. Row-Level

A row can hold multiple cell versions and delete markers. Pulling a row from a snapshot fails if:
- Column-family TTL already expired the data.
- A valid delete marker occurred post-snapshot.
- Cell timestamps govern visibility.
- Application-level versions carry different semantics from HBase timestamps.

Inspect full history and domain rules before issuing `Put`/`Delete`.

### 26.3. Region Splits/Merges

Never blindly drop a region snapshot/token from an old topology onto a new region layout. Follow supported restore/clone workflows.

## 27. Redis: RDB/AOF Typically Scope an Instance/Dataset

Redis RDB/AOF recovers persistent Redis state per config and durability contract, yet is not equivalent to selective restoration of a few keys.

### 27.1. If Redis Is Purely a Cache

Prefer:
- Keeping the source of truth intact.
- Rebuilding/warming the cache.
- Rate-limiting origin load.
- Invalidating namespaces/generations.
- Never restoring stale RDB entries that contradict live source state.

### 27.2. If Redis Holds Authoritative Data

Verify:
- RDB/AOF persistence configs.
- Last fsync/ACK guarantees.
- Replication/failover.
- Cluster shards/hash slots.
- Memory/eviction policies.
- TTL/expiry state.
- Lua/stream consumer groups.
- Key ACLs/namespaces.

Never treat Redis replication as a backup.

### 27.3. Selective Keys

One approach:
- Restore the snapshot into a separate staging Redis.
- Extract keys matching allowlists/namespaces.
- Check types, TTLs, owners/tenants, and live state.
- Apply conditionally or rebuild from authoritative sources.
- Never blindly overwrite live keys with raw `RESTORE` commands.

### 27.4. Redis Streams

If Streams act as an event log, trimming/retention may have evicted older history. An old RDB snapshot does not guarantee exactly-once consumer recovery. Use event IDs, consumer checkpoints, and idempotency/reconciliation.

## 28. Search Indexes: Restore or Rebuild?

Elasticsearch/OpenSearch provide index snapshots/restores and alias/index routing. However, search indexes are usually **derived data**.

If the NoSQL source remains accurate:
- Reindexing from source often beats restoring an old search snapshot.
- Protect the source against backfill overload.
- Use a staging index.
- Reapply CDC tails for post-snapshot writes.
- Verify membership/versions/digests.
- Switch aliases under control.

If the source is lost while search survives:
- Search projections may lack fields or transactions.
- Never treat a search index as authoritative by default.
- It may serve as supplemental evidence, with limitations explicitly documented.

### 28.1. Alias Cutover and Ongoing CDC

Swapping an alias does not automatically synchronize source commits and consumer checkpoints. Capture boundaries, version guards, and active tails post-cutover.

### 28.2. Search Visibility

An indexed write is not visible to queries until a refresh occurs. Verification must respect visibility semantics—never report corruption just because search hasn't refreshed yet.

## 29. Recovery Security: Backups Are Sensitive Data Too

Backups can contain:
- Personal data.
- Credentials/hashes/tokens.
- Payment metadata.
- Internal identifiers.
- Business secrets.
- Audit trails.

Require:
- Encryption at rest and in transit.
- KMS/key vaults and key recovery.
- Least-privilege separation between backup readers and restore writers.
- Immutable/off-account copies where appropriate.
- Access auditing.
- Retention/deletion governance.
- Quarantined staging networks.
- Blocking staging from sending emails/payments.
- Never uploading raw backups into code repos or tickets.
- Redaction/synthetic fixtures for dev/test.

### 29.1. 4-Eyes Approval

For selective restores affecting money or permissions:
- Diff author.
- Approver.
- Executor.
- Audit evidence.
- Independent verifier.

A script able to modify 37 bookings requires tighter privileges than routine log viewers.

### 29.2. Backup Keys Must Also Recover

An encrypted backup whose key was deleted, revoked, or locked in an unavailable KMS region cannot restore within RTO. Disaster drills must exercise decryption with real permissions and procedures.

### 29.3. Offsite and Immutability

Keeping backups in the same cluster/account where attackers can delete them fails ransomware threat models. Versioned/immutable/off-account/off-region copies may be needed per policy and provider capabilities.

## 30. Cutover, Fencing, and Avoiding Split-Brain

When standing up a new cluster:
- The old cluster might revive and resume accepting writes.
- A service may hold open connections to the old endpoint.
- A CDC connector may write to the old target.
- Two regions may accept writes concurrently if routing/fencing fails.

Enforce:
- Write-owner election/fencing.
- Explicit authority epochs.
- Routing config reviews.
- Connection pool refreshes.
- Producer/consumer checkpoints.
- Rollback conditions.
- Monitoring writes hitting the old endpoint.

**Never switch DNS alone and assume clients migrate immediately**, because DNS caches and existing pooled connections stay open.

### 30.1. Recovery Epochs

A new generation/epoch helps:
- Tag the authoritative source.
- Block stale workers from writing.
- Distinguish old vs. new checkpoints.
- Log audit trails.

The mechanism must be enforced by engines/apps—never tack on an epoch number assuming components check it automatically.

### 30.2. Post-Cutover Rollbacks

Rolling back can lose writes committed on the new cluster if the old cluster missed them. Plan failback/reconciliation rather than treating routing reversals as free.

## 31. Backup Integrity and Restore Verification

A `SUCCESS` backup job is insufficient. Verify:
- Manifest lists all required files/segments.
- Checksums/integrity.
- Decryption works.
- Engine versions are compatible.
- Snapshot/log boundaries are valid.
- Schemas/indexes/ACLs.
- Restores execute cleanly on a new cluster.
- Counts and canonical digests.
- Query correctness.
- Domain invariants.
- Actual measured RPO/RTO.

### 31.1. Never Compare Row Counts Alone

Two datasets of 1 million rows can still hold different key memberships. Compare:
- Key sets.
- Per-key versions.
- Canonical payload digests.
- Delete markers.
- Aggregate sums/invariants.

### 31.2. Backup Checksums Are Not Business Correctness

Checksums prove bytes did not change since hashing. If the source was already corrupted prior to backup, checksums still pass on bad data.

### 31.3. Sampling vs. Full Verification

- Full verification is preferable for financial/critical data when feasible.
- Sampling helps gain fast confidence on massive datasets, without offering absolute proof.
- Buckets/Merkle digests help isolate differences.
- Include hot partitions and deletes in scope.

### 31.4. Recovery Success Is an Evidenced Conclusion

Never mark COMPLETE simply because a restore command returned exit code 0. Require:
- Data state matches the intended contract.
- Zero unresolved critical conflicts.
- Accurate access controls.
- Applications reading/writing cleanly.
- Zero stale side effects.
- Stable performance.
- Active monitoring.

## 32. Metrics Before and During Recovery

| Metric | Meaning |
| --- | --- |
| Backup age | How old the latest backup is |
| Last verified restore | When a restore test last succeeded |
| Backup bytes / throughput | Expected backup durations |
| Restore bytes/s | Achievable RTO |
| Snapshot/log gaps | Whether PITR chains are complete |
| Available retention horizon | How far back recovery reaches |
| Actual recovery point | Realized RPO |
| Restore phase durations | Detect/provision/apply/verify/cutover |
| Data checksum mismatches | Storage integrity |
| Missing/phantom keys | Membership errors |
| Version conflicts | Live writes colliding with repairs |
| Unresolved unknown commits | Operations with uncertain commit outcomes |
| CDC/index lag | Whether read models caught up |
| TTL/tombstone anomalies | Resurrection risks |
| Auth/tenant mismatches | Data leakage risks |
| Error rate / p99 / source load | Service quality post-cutover |
| Old-cluster writes after cutover | Split-brain / stale connections |
| Security/erasure reconciliation | Whether valid deletes stayed deleted |

### 32.1. Store Drill Results

Every restore drill should record:
- Recovery scenario.
- Backup ID.
- Snapshot timestamp.
- Source/target versions.
- Per-phase durations.
- Integrity/consistency results.
- Executor/approver.
- Gaps and blockers.
- Runbook updates.

## 33. DR Drills: Recommended Scenarios

| Scenario | Objective |
| --- | --- |
| Single replica loss | Confirm repair/rebuild needs no whole-cluster restore |
| Full cluster storage loss | Test full backup + log restore |
| Latest backup 6 hours old | Measure real RPO without PITR |
| Single collection dropped | Dataset-level staging restore |
| Table updated wrongly | Selective correction preserving newer writes |
| Record group hard-deleted | Verify tombstone/erasure semantics |
| Restore snapshot predating privilege revocation | Prevent privilege resurrection |
| Backup encryption key unavailable | Validate DR key dependency |
| Missing log segment in PITR chain | Fail clearly; never skip and claim recovered |
| Multi-region failover | Zero split-brain or misrouting |
| Invalid CDC consumer token post-restore | Safe rebootstrap/reindex |
| Search index lost | Rebuild from source and cut over |
| Redis cache lost | Cache warm-up without overloading origin |
| Schema/driver version change | Compatibility/migration checks |
| Huge dataset and slow storage | Measure real RTO |
| 100 selective updates, 20 timeouts | Idempotent/resumable repair |
| Source corrupted before backup | Do not confuse backup checksums with correctness |
| Partial batch restore | Track successes/conflicts/unknowns |
| TTL expired during staging | Never extend data lifespan beyond policy |
| Concurrent live writes during repair | Conditional version guards |
| Restore triggers notifications | Zero duplicate external side effects |
| Restore privacy-deleted records | Erasure ledger prevents resurrection |

### 33.1. Bounded Fault Injection

Never lose real data or impact customers just to test. Use:
- Isolated test clusters.
- Synthetic tenants.
- Approved backup copies.
- Bounded workloads.
- Kill switches.
- Clear recovery ownership.

### 33.2. Tests Need Explicit Assertions

- RPO <= objective (or incident flagged as breached).
- RTO <= objective (or slated for remediation).
- Zero lost acknowledged writes beyond contract.
- Zero unauthorized resurrections.
- Zero cross-tenant leakage.
- Zero duplicate external business effects.
- Invariants hold.
- Search/cache/CDC align properly.
- Recovery records remain traceable and repeatable.

## 34. Runbook: Full-Cluster Recovery

### Step 1 — Establish Authority

Confirm whether the old cluster still accepts writes, quorum status, and split-brain risk. Fence old writers per supported protocol if necessary.

### Step 2 — Pick the Recovery Point

- Verify full snapshot.
- Verify incremental/log chain.
- Compute estimated RPO.
- Lock recovery boundary.
- Document writes at risk of loss.

### Step 3 — Acquire Keys and Provision Environment

- KMS/access.
- Engine version.
- Cluster capacity.
- Networking/TLS.
- Backup manifest.
- Disk/IO headroom.

### Step 4 — Restore

Execute supported cluster restores; never mix arbitrary file copies across shards or regions.

### Step 5 — Verify

- Cluster health.
- Schemas/indexes.
- Data counts/membership.
- Business invariants.
- Security/permissions.
- Synthetic reads/writes.
- RPO/unknown transactions.

### Step 6 — Cutover

- Route applications.
- Fence old endpoints.
- Reconfigure CDC/projections.
- Monitor.
- Prepare failback.

### Step 7 — Post-Incident

- Incident report.
- Actual RPO/RTO.
- Reconcile lost-write candidates.
- Remediate backup retention/key issues.
- Update DR drills.

## 35. Runbook: Single-Dataset Recovery

### Step 1 — Confirm Scope

Which collection/table/keyspace/index, which schema, which tenant? What cross-table/CDC dependencies exist?

### Step 2 — Restore to Staging

Restore the backup to an isolated namespace or cluster; never overwrite production immediately.

### Step 3 — Choose Strategy

- Full namespace replace.
- Clone + alias/routing cutover.
- Conditional merge.
- Rebuild from authoritative source if it is a projection.

### Step 4 — Protect Newer Updates

- Snapshot/CDC boundary or maintenance window.
- Version guards.
- Fencing writers.
- Tombstone/delete handling.
- Schema/index/permission checks.

### Step 5 — Apply, Verify, Cut Over

- Counts/key sets/hashes.
- Business invariants.
- Tenant permissions.
- Index visibility/CDC lag.
- Controlled routing.
- Rollback readiness.

## 36. Runbook: Record-Group Recovery

### Step 1 — Build the Affected Key Set

Use reliable audits/CDC/logs/backup diffs. Record completeness/confidence. Never grab a few IDs from a ticket and assume that is the whole set.

### Step 2 — Retrieve Historical State Safely

Restore backups into staging to read exact backup versions/timestamps. Record schemas/types/TTLs.

### Step 3 — Read Live Authoritative State

Same tenant scope, proper consistency, versions, deleted status, valid post-incident writes, and external ledgers.

### Step 4 — Generate Diff and Approvals

For each record specify:
- `ExpectedLiveVersion`.
- Desired fields.
- Preservation of newer writes.
- Side-effect policy.
- Delete/privacy decision.
- Owner/approver.

### Step 5 — Conditional Patch

No blind replacements. Use operation IDs, bounded batches, version guards, and tracking for conflicts/unknown commits.

### Step 6 — Reconcile

- Per-key source state.
- Untouched fields.
- Cross-store views.
- Audit/financial ledgers.
- Cache/CDC/index freshness.
- Tenant/erasure compliance.

### Step 7 — Close Out

Record applied/skipped/conflicted/unknown/failed counts, verification outcomes, actual RPO/RTO for the scope, and any remaining records needing attention.

## 37. Common Misconceptions

1. **"Replicas are backups."** Deletes/corruption replicate.
2. **"Backup SUCCESS means restorable."** Restore drills are required.
3. **"Physical volume snapshots are always transactionally consistent."** Needs engine-supported boundaries.
4. **"A UTC timestamp is a global snapshot."** Multi-shard setups may need checkpoint vectors.
5. **"Full-cluster restore is always safest."** It can wipe valid newer writes.
6. **"Restoring from a snapshot only costs time, never alters newer data."** False.
7. **"PITR is always available if WAL/oplog exists."** Requires complete chains and protocols.
8. **"If a log chain has a gap, just skip and keep replaying."** Fails to guarantee valid state.
9. **"Scheduled snapshot RPO equals real RPO."** Verify actual backup/log frontiers.
10. **"RTO is just restore command duration."** Includes detection, provisioning, verification, and cutover.
11. **"Restoring a collection only needs documents."** Needs indexes, TTLs, ACLs, and schemas.
12. **"Importing a backup namespace straight to live is low risk."** Risks partial visibility and overwrites.
13. **"Bulk upsert equals exact restore."** Phantom keys may linger.
14. **"A record in an old backup is always right over live."** Live holds valid updates.
15. **"Overwrite `currentVersion` with `backupVersion`."** Regresses versions.
16. **"Version guards automatically confirm business correctness."** No.
17. **"If a document was hard-deleted, just resurrect it from backup."** Violates delete/privacy policies.
18. **"TTLs can be arbitrarily reset on restore."** Extends retention improperly.
19. **"Search indexes act as authority if the source is lost."** May be incomplete or stale.
20. **"Restore cache snapshots even when current source is fine."** Risks stale data.
21. **"DynamoDB table restore overwrites the old table."** Typically creates a new table.
22. **"All table settings copy automatically after restore."** Must be verified.
23. **"Copying arbitrary SSTable files is a Cassandra restore."** Needs supported procedures.
24. **"HBase row versions match app `sourceVersion`."** Not automatically aligned.
25. **"Redis RDB/AOF natively restores a few chosen keys."** Never assume so.
26. **"Backing up from a secondary always holds every ACKed write."** Depends on consistency/lag.
27. **"Restoring one collection keeps other collections consistent."** Cross-table invariants exist.
28. **"CDC safely replays automatically post-restore."** Token and side-effect pitfalls apply.
29. **"Restoring events can resend emails/payments."** Risk of duplicate side effects.
30. **"Restore write timeout means it didn't commit."** Outcome is UNKNOWN.
31. **"Batch retries don't need `operationId`."** Risks double application.
32. **"`MatchedCount=0` means the record doesn't exist."** Could be a version conflict.
33. **"One count comparison proves verification."** Membership or values may diverge.
34. **"Backup checksums prove source correctness."** Only byte integrity since hashing.
35. **"An alias switch syncs checkpoints automatically."** No.
36. **"DNS cutover moves all connections instantly."** Caches and pooled connections linger.
37. **"Routing rollback cannot lose writes."** The old cluster may be stale.
38. **"Whole-cluster restore doesn't affect security."** Affects ACLs, PII, and revocations.
39. **"Backup encryption keys are always ready in DR."** Must be tested.
40. **"Old snapshots holding deleted users can be reopened freely."** Privacy risk.
41. **"DR drills can use production data casually."** Needs permissions and isolation.
42. **"Restore success doesn't need business invariants."** It does.
43. **"No need to benchmark restores at full dataset size."** RTO estimates will be wrong.
44. **"Replicating region A gives PITR in every region."** Different semantics.
45. **"Record-level restore is always a single write."** Involves domain consistency and projections.
46. **"Once source is fixed, search/caches fix themselves instantly."** Eventual lag applies.
47. **"A logical mass-update bug means restore the whole cluster right away."** Often destroys valid writes.
48. **"No need to store a recovery ledger."** Hinders retries and audits.
49. **"Exit code 0 means COMPLETE."** Unverified.
50. **"Recovery plans can be written after disaster strikes."** Cannot meet RPO/RTO.

## 38. Scenario Exercise: Recovering Bookings Across Three Scopes

System:
- Java 21 services, primary MongoDB source.
- DynamoDB table for a per-tenant read model.
- Redis cache.
- OpenSearch search index.
- CDC/outbox events.
- Multi-region replication.
- Daily snapshots at 00:00 UTC.
- PITR when log chains remain intact.
- 5-minute target RPO, 60-minute target RTO.
- Recently ACKed writes may leave `UNKNOWN` client outcomes.
- Data holds PII with valid deletion requests.

### A. Full-Cluster Recovery

The cluster becomes unreachable at 12:00; last snapshot at 00:00, contiguous logs through 11:57.

1. Which recovery point is viable if PITR is valid?
2. Estimated time-based RPO?
3. Why does restoring to 00:00 violate RPO?
4. Which steps count toward RTO?
5. How do you ensure the old cluster receives no writes after cutover?
6. What data/ACLs/indexes/CDC must be verified?

### B. Single Collection Dropped

The `bookings` collection was dropped while other collections remain accurate.

1. Should you restore the whole cluster to 00:00?
2. How do you restore the collection to staging?
3. What must happen to indexes, validators, TTLs, and sharding metadata?
4. How do you preserve newer writes in related collections?
5. When do you choose namespace cutover vs. selective merge?

### C. 37 Records Updated Wrongly

A batch job overwrote `amountMinor` on 37 bookings at 12:00; 8 records later received valid status updates, 3 were deleted, and 2 were refunded.

1. Why is blind document replacement wrong?
2. Design a per-key diff specifying needed fields/versions.
3. Should the deleted group be restored?
4. Against which sources should the refunded group be reconciled?
5. What roles do conditional patches and `operationId` play?
6. If `currentVersion` changes between read and write, how should it be handled?

### D. PITR

Snapshot S0 exists at 00:00, yet a log segment at 11:20 is missing.

1. Can you claim an accurate restored state at 11:57?
2. With only current source data, can you rebuild all historical events?
3. Which alternate archives/event ledgers might help?
4. What status should the recovery coordinator report?

### E. TTL and Tombstones

One record expired via TTL at 10:00; another was deleted under a privacy request at 11:00.

1. Can TTL be reset when restoring at 13:00?
2. How do you prevent privacy-deleted records from resurrecting?
3. How must tombstone/erasure ledgers be handled?
4. Should Redis caches rebuild from the current source?

### F. DynamoDB

Restoring a table from PITR:
1. How does the new target table affect routing?
2. How should indexes, TTLs, IAM, streams, and capacity be checked?
3. If only a few items need repair, how should it be done?
4. What caveats apply to multi-region global tables?
5. What do conditional writes achieve during imports?

### G. Cassandra/HBase

1. Why aren't SSTable snapshots automatically global atomic cluster snapshots?
2. Why do token/region assignments matter?
3. How can TTLs/tombstones cause resurrection?
4. Should files ever be copied directly into a live running cluster?
5. What app versions and source policies does row-level restore require?

### H. Redis/Search

1. When Redis is purely a cache, restore an old snapshot or rewarm from source?
2. If the search index is lost, how can it reindex from MongoDB?
3. How are staging indexes and alias switches used?
4. Why doesn't alias cutover automatically align CDC checkpoints?
5. How do you avoid overloading the source during rebuilds?

### I. Security and Governance

1. Who is allowed to read production backups containing PII?
2. How are backup keys/KMS recovered?
3. Is 4-eyes approval needed for price corrections?
4. How does the evidence store track `recoveryId`/manifests?
5. How are retention and privacy erasure preserved?

### J. Fault Injection

Design at least 12 tests:
- Single replica death.
- Whole-cluster storage loss.
- Missing PITR log segment.
- Backup key unavailable.
- Collection drop.
- 37-record mass update.
- Concurrent writes during restore.
- Delete/TTL resurrection attempt.
- Invalid CDC token post-cutover.
- Search reindex lag.
- Redis cold-start cache stampede.
- Batch timeouts/partial success.
- Multi-region split-brain.
- Stale clients writing to old cluster after DNS switch.
- Schema mismatch.
- Pre-snapshot backup corruption.

For each test record:
- Recovery scope.
- Backup/log selection.
- Expected boundary.
- Conditional write/rollback strategy.
- RPO/RTO.
- Verification evidence.
- Pass/fail criteria.

### K. Critiquing a Flawed Proposal

A colleague says:

> "We have daily backups. Just restore the whole cluster to 00:00 whenever data goes wrong. If only a few bookings are wrong, grab documents from backup and overwrite. No need to check live versions because backup data is definitely right. Restore deleted records too so nothing is missing. Once index counts match source, we're done. Switch DNS and DR is finished."

Critique across:
- RPO/RTO.
- Post-snapshot writes.
- Scope and cost.
- Concurrency/version guards.
- Deletes/TTLs/privacy.
- Audit/financial side effects.
- Counts vs. membership/hashes.
- CDC/index lag.
- Split-brain/fencing.
- Backup restore verification.

### Solution Direction

A sound plan should:
1. Identify authority, error scope, and recovery boundaries.
2. Select full cluster, dataset, or record group based on impact and dependencies.
3. Verify backup/PITR chains, encryption keys, and restore compatibility.
4. Restore into isolated staging whenever feasible.
5. Compare historical and live state, identifying valid writes to preserve.
6. Use version-aware, idempotent conditional patches for selective repairs.
7. Never resurrect deletes/TTLs/PII against policy.
8. Rebuild/verify caches, search, and CDC.
9. Fence old write owners and execute controlled cutover.
10. Verify counts, key membership, digests, domain invariants, and auth.
11. Measure actual RPO/RTO and record recovery ledgers and postmortems.
12. Drill periodically to uncover blockers before incidents hit.

## 39. Operational Readiness Checklist

1. **Are RPO/RTO defined per application and dataset?**
2. **Is the authoritative source known for every entity/field?**
3. **Are replica failovers clearly distinguished from data restores?**
4. **Are full/incremental/log backups and retention inventoried?**
5. **Do backup chains have checksums and integrity manifests?**
6. **Have restores/decryptions been tested with real keys?**
7. **Do offsite/immutable copies match the threat model?**
8. **Are consistent snapshot/PITR boundaries defined?**
9. **Are multi-shard snapshots at different times prevented from arbitrary mixing?**
10. **Are topology/schema/index/TTL/ACL metadata preserved?**
11. **Is a recovery environment isolated from production?**
12. **Are full-cluster provisioning and storage capacity planned?**
13. **Are old writers fenced to prevent split-brain?**
14. **Are region/DNS/service-routing cutovers planned?**
15. **Are stale connections and caches handled?**
16. **Is it verified whether post-backup data is lost or replayed?**
17. **Does an operation ledger track unknown commit outcomes?**
18. **Are exact namespaces/datasets scoped for partial restores?**
19. **Are cross-dataset invariants checked after restore?**
20. **Are staging clones/cutovers or merge policies defined?**
21. **Is there a reliable affected key set for selective repairs?**
22. **Are per-key historical vs. live diffs generated?**
23. **Are conditional version guards enforced?**
24. **Are idempotent operation IDs and batch checkpoints used?**
25. **Is manual approval required when modifying financial/security state?**
26. **Are hard-deleted and privacy-erased records kept unresurrected?**
27. **Are TTL/tombstone retention semantics respected?**
28. **Are valid post-incident writes preserved?**
29. **Are arbitrary payment/email side-effect replays blocked?**
30. **Is there a CDC reconnect/rebootstrap plan when tokens invalidate?**
31. **Are search/caches rebuilt rather than restoring stale copies when appropriate?**
32. **Are schema/index/driver compatibilities tested?**
33. **Are membership, versions, and canonical digests verified?**
34. **Are queries, authorization, and tenant invariants verified?**
35. **Are backfill/reindex rate limits set to protect the source?**
36. **Are restore phase durations and actual RPO/RTO measured?**
37. **Is there a rollback/failback strategy that avoids losing writes?**
38. **Are logs, audits, `recoveryId`, and 4-eyes approvals recorded?**
39. **Are full-scale DR drills and fault injections run?**
40. **Is `RECOVERED` declared only after verified state, never exit code 0 alone?**

**Conclusion:** NoSQL recovery requires choosing the right **scope** and **consistency boundary**. When total authority is lost, execute a cluster restore from verified backup/PITR chains, rebuild topology, verify data, and shift traffic with fencing. When only one dataset is corrupted, restore the namespace into staging, protect valid writes in other datasets, verify schemas/indexes/TTLs, and cut over under control. When only a group of records is wrong, the overriding priority is **not overwriting valid post-snapshot changes**: build an affected-key manifest, reconcile historical vs. live state, apply selective field repairs with conditional version guards, and enforce idempotency. In all three cases, safeguard deletes/erasures, external business side effects, tenant permissions, and CDC/cache/search projections. Backups carry real value only when **restored, verified, and measured for RPO/RTO in rehearsal scenarios**.
