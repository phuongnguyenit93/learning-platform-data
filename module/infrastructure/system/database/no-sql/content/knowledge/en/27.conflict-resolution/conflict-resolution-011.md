# Periodic Reconciliation When Applications Maintain Replicated Data

In a **NoSQL Database** system, applications often intentionally copy a subset of data across multiple read models: source documents in MongoDB, Search indexes, Redis caches, tenant-scoped query tables, summary reports, or read models of another service. This is **denormalization**. It speeds up critical access patterns, but introduces a challenge: when the source changes, copies may lag behind or be updated incorrectly.

An event may be lost, a consumer may crash, a queue may replay old events, an indexer may be down, a snapshot migration may have an incomplete backfill, or a record deleted at the source may still exist in Search. Therefore, many systems need **periodic reconciliation**: scanning, comparing, and repairing derived data against an authoritative source while preserving evidence of unresolved discrepancies.

This lesson belongs to the **Conflict Resolution and Synchronization** chapter of **NoSQL Database**. The focus is on designing a reconciliation loop that can run repeatedly without **overwriting newer data**, turning temporary read errors into mass deletions, or mistaking valid historical snapshots for stale current copies.

> **Proper reconciliation does not merely make two documents look alike; it must know who owns the data, which state is considered authoritative, which version to repair against, and how to prove the repair process has converged.**

## 1. Why Do Applications Need Replicated Data?

An e-commerce system might use:

~~~text
Catalog:
  Product(id, title, categoryId, status, version)

Pricing:
  CurrentPrice(productId, amountMinor, currency, version)

Inventory:
  Stock(sku, available, version)

Search:
  ProductCard(id, title, price, available, sourceVersions)

Redis:
  product-card:{id} -> cached ProductCard

Order:
  OrderLine(productId, titleAtPurchase, unitPriceAtPurchase)

Reporting:
  DailyCategoryRevenue(day, categoryId, amount, dataAsOf)
~~~

These copies serve different purposes: Search for filtering products, Redis for fast page responses, OrderLine for proving the purchase price, and Reporting for aggregation. Even fields named **price** do not necessarily share the same lifecycle.

Therefore, before building a reconciliation job, you must classify **current mirrors, transformed projections, caches, historical snapshots, and aggregates**.

## 2. Four Types of Replicated Data to Distinguish

| Type | Meaning | Reconciliation Rule |
|---|---|---|
| Exact mirror | Copies current fields from a single owner | Compare keys, versions, and canonical values |
| Derived projection | Combines/transforms multiple sources | Recompute according to transformation and source versions |
| Cache | Copy with TTL or invalidation | Evict, refresh, or wait for expiration per SLO |
| Historical snapshot | Stores a value accepted at a business point in time | Reconcile against historical transaction sources, not current prices |
| Aggregate | Summarizes multiple entities/events | Recompute against a data watermark or contribution ledger |

For example, if a Product today costs 1,300,000 VND, while an OrderLine from last week's order records `unitPriceAtPurchase=1.000.000`, this is **not drift** to be repaired. Reconciling it against the current price would corrupt historical records.

## 3. Authoritative Source and Field Ownership

A **source of truth** is the authority that decides a piece of business information. A Search document may be assembled from multiple owners:

| Field on Search Card | Source Owner | Can Repair Back to Source? |
|---|---|---|
| `title` | Catalog Service | No |
| `priceMinor` | Pricing Service | No |
| `isAvailable` | Inventory Service | No |
| `ratingAverage` | Review Aggregator | No |
| `sourceVersions` | Projection pipeline | No, metadata only |
| `indexedAt` | Search indexer | No, internal metadata |

If the application allows users to edit `displayLabel` directly in Search while Catalog also syncs `title`, you must design two separate fields or clear precedence rules. A job cannot decide "which version wins" if **ownership remains ambiguous**.

## 4. A Dual-Path Synchronization Architecture

~~~mermaid
flowchart TD
    A["Business command"] --> B["Source of truth"]
    B --> C["Transactional outbox / CDC"]
    C --> D["Event bus"]
    D --> E["Projection updater"]
    E --> F["Search / Cache / Read model"]
    B --> G["Scheduled reconciler"]
    F --> G
    G --> H["Compare, classify, guard"]
    H -->|"Safe repair"| F
    H --> I["Metrics, checkpoint, audit"]
~~~

- **Event pipeline** reduces normal synchronization latency.
- **Reconciliation** detects skipped events, consumer bugs, out-of-band target modifications, or incomplete migrations.
- **Write-time source validation** protects critical invariants such as inventory stock and ordering eligibility.

The reconciler does not replace the other two layers; it serves as a **recovery and convergence verification mechanism**.

## 5. Why Can Replicas Diverge?

Practical causes include:

1. Source transaction commits, but event publishing fails.
2. Event is published, but the consumer crashes before applying it.
3. Consumer applies successfully, but queue ACK is lost and the event is redelivered.
4. Event v12 arrives after event v13.
5. Search index is temporarily unavailable, and retries/DLQ are neglected.
6. Cache invalidation does not reach all regions.
7. Mapping code changes schema without rebuilding old data.
8. A backfill stops halfway through.
9. Cron job is disabled or checkpointing fails.
10. Source record is deleted, but the delete event is lost.
11. Incorrect ID/tenant mapping after a migration.
12. A replica is modified directly outside the owner service.
13. Source read replica is lagging.
14. Currency, decimal, timezone, or Unicode conversion bugs.
15. Data permissions change, but the access control projection updates slowly.

Each cause requires **classification** rather than blindly applying an overwrite command.

## 6. From Eventual Lag to Out-of-Threshold Drift

A copy may be a few seconds behind due to an asynchronous pipeline while still meeting the freshness SLO. A copy stale by several hours may indicate an incident.

You should define:

- **Expected lag:** normal synchronization time.
- **Grace window:** interval before flagging discrepancies as drift needing repair.
- **Detection delay:** time from when divergence occurs until it is detected.
- **Repair delay:** time from detection until repair completes.
- **Visibility delay:** time from when the target is repaired until read APIs observe it.
- **Maximum tolerated staleness:** only treat as a hard bound if the infrastructure genuinely guarantees it.

A nightly cron job cannot by itself promise all new Search Cards within one minute. Conversely, a Read API using stale Search data may be acceptable on a discovery page, but unsafe for payment confirmation.

## 7. Reconciliation States

| Status | Indicator | Appropriate Action |
|---|---|---|
| `IN_SYNC` | Version/schema/payload match contract | Record |
| `MISSING_TARGET` | Present in source, absent in target | Conditional create |
| `STALE_TARGET` | Target `sourceVersion` is lower | Rebuild with version guard |
| `SAME_VERSION_MISMATCH` | Same version, but canonical payload differs | Audit, investigate mapping/corruption |
| `SCHEMA_MISMATCH` | Projection was built with an older transformation | Schema-aware rebuild |
| `AHEAD_TARGET` | Target version is higher than observed source | Do not downgrade; re-read source |
| `ORPHAN_TARGET` | Record remains in target after authoritative deletion/invalidation | Delete/tombstone with evidence |
| `DEFERRED_LAG` | Difference is still within grace window | Defer and recheck |
| `UNKNOWN` | Insufficient data to conclude due to timeout/permission/migration | Do not repair blindly; retry/escalate |

These statuses are **application conventions**, not a universal built-in enum across every database.

## 8. Designing Metadata for Comparison

Source document:

~~~json
{
  "tenantId": "t-17",
  "productId": "p-101",
  "title": "Mechanical keyboard",
  "status": "ACTIVE",
  "version": 42,
  "generation": 1
}
~~~

Projection:

~~~json
{
  "_id": "t-17#p-101",
  "title": "Mechanical keyboard",
  "status": "ACTIVE",
  "sourceVersion": 42,
  "generation": 1,
  "projectionSchemaVersion": 3,
  "digestAlgorithm": "sha256-canonical-v1",
  "contentDigest": "illustrative-value"
}
~~~

Useful metadata:

- **Stable key**: tenant + entity ID.
- **Source version**: monotonically increasing per entity or defined scope.
- **Generation/epoch**: distinguishes an ID that was deleted and recreated.
- **Projection schema version**: indicates which transformation produced the target.
- **Content digest**: verifies the normalized payload.
- **Delete/tombstone marker**: prevents old events from resurrecting a record.
- **Checkpoints/watermarks**: tracks which data ranges have been scanned.

A timestamp such as `lastProjectedAt` is useful for operations, but **does not replace versions**.

## 9. Scoped Versions

Product v42 and Inventory v900 do not mean Inventory is "newer than Product"; they belong to two different streams. To synchronize a multi-source Search Card, you can store:

~~~json
{
  "productVersion": 42,
  "pricingVersion": 18,
  "inventoryVersion": 900,
  "ratingVersion": 137,
  "projectionSchemaVersion": 4
}
~~~

When receiving Product event v43, compare it against **productVersion=42**, not against the max of all versions (900). A global version is meaningful only if a protocol genuinely defines that global ordering.

## 10. Versions Differ from Timestamps

Do not use `now - updatedAt` as the default drift metric:

- A record unchanged for three years may still be the latest version.
- A recently re-cached target may still hold stale state if read from a lagging follower.
- Client-supplied event time differs from commit time.
- Clocks across regions experience clock skew.
- Index refresh has its own latency separate from commits.

Use **source commit version/sequence**, and when measuring time-based lag, specify exactly which two timestamps are being compared.

## 11. Canonical Projection and Digest

The source contains fields outside the projection:

~~~json
{
  "productId": "p-101",
  "title": "Mechanical keyboard",
  "status": "ACTIVE",
  "auditNote": "changed by admin",
  "updatedAt": "2026-11-14T09:00:00Z"
}
~~~

Search only needs:

~~~json
{
  "id": "p-101",
  "label": "Mechanical keyboard",
  "status": "ACTIVE"
}
~~~

Define a pure transformation:

~~~text
project(source):
    return {
        id: source.productId,
        label: normalizeText(source.title),
        status: source.status
    }

digest = SHA256(canonicalJson(project(source)))
~~~

The canonical form must define key ordering, monetary precision, datetime formatting, Unicode normalization, null vs. missing fields, whether array order is significant, and which fields may be excluded. A hash shows that payloads differ; **it does not by itself tell you which version is correct**.

## 12. Same-Version Mismatch Is Not Normal Lag

Suppose source and target are both at v42, and projection schema is at v3, yet their digests differ. Possible causes include:

- A mapping bug or code change without bumping the schema version.
- A source field changed without incrementing the version.
- The target was modified by an ad-hoc script.
- Inconsistent decimal serialization.
- A data corruption or data loss incident.

You should emit a dedicated metric `sameVersionMismatch`, record fingerprint/schema metadata, and triage it. Rebuilding from the source may fix the state, but **you must not automatically erase evidence of the systemic cause**.

## 13. Avoiding Downgrades When Target Is Ahead

~~~text
Source read: v42
Target:      v43
~~~

Do not force the target back to v42. The source read might have hit a lagging replica, or the event processor might have received v43 earlier. It could also be an ID reuse, generation mismatch, or migration bug.

How to handle:

1. Verify key/tenant/generation.
2. Read the authoritative source with appropriate consistency.
3. If still mismatched, inspect the event/commit sequence.
4. Record `AHEAD_TARGET` or quarantine the item.
5. Repair only after establishing the correct baseline.

## 14. Only Overwrite Fields Owned by the Projection

A Search document may contain:

~~~json
{
  "productId": "p-101",
  "sourceTitle": "Mechanical keyboard",
  "customDisplayLabel": "Favorite keyboard",
  "effectiveLabel": "Favorite keyboard"
}
~~~

If Catalog changes `sourceTitle`, the job must not wipe out the user-configured `customDisplayLabel` if that field has another owner. The right approach is to separate fields and define rules for computing `effectiveLabel`, or use a transformation with explicit ownership.

## 15. Why Is Bidirectional Scanning Needed?

**Source → Target**:

- Entity exists in source but is missing in target.
- Target version is stale.
- Projection schema is outdated.
- Digest differs.

**Target → Source**:

- Target retains ghosts of records deleted at the source.
- Target has duplicate keys or old generations.
- Target carries incorrect tenant mapping.
- Target holds data left invalid by a migration.

If you only scan the source, a hard-deleted source record will vanish from all source scans while remaining in Search indefinitely.

## 16. Delete Events Are a Hard Case

Timeline:

~~~text
t0: Source Product ACTIVE v20
t1: Source delete, tombstone v21
t2: Delete event v21 is lost
t3: Target remains ACTIVE v20
~~~

With tombstone v21, the job knows the delete is newer than v20. However, if the record is hard-deleted immediately without a deletion log, `source.get()` returning null could mean:

- The entity was deleted.
- The wrong tenant was read.
- A replica has not caught up yet.
- A migration is in progress.
- The source path is temporarily unavailable.
- The entity never existed.

**Do not mass-delete targets just because a source API times out**. You need an authoritative absence/deletion manifest, a verification policy, and an appropriate grace period.

## 17. Tombstones and ID Generation

Tombstone:

~~~json
{
  "tenantId": "t-17",
  "productId": "p-101",
  "generation": 2,
  "deleted": true,
  "sourceVersion": 43,
  "deletedAt": "2026-11-14T09:30:00Z"
}
~~~

If an old event `ProductUpdated(v42)` arrives after delete v43, the target must reject it so it does not **resurrect** the record.

Retention of tombstones/version markers must account for:

- How long a consumer may stay offline.
- Retention of message queues and retries/DLQ.
- Restoring old backups.
- ID reuse policies.
- Privacy/PII deletion requirements.
- The cost of storing minimal non-sensitive metadata.

Do not retain PII payloads indefinitely by default merely to prevent replay.

## 18. Conditional Repairs to Avoid Introducing New Drift

A classic race condition:

~~~text
Reconciler reads Source v42
Source changes to v43
Event Worker writes Target v43
Reconciler proceeds to write Target v42
~~~

If the job updates the target unconditionally, it **regresses the data**. A guard at the target is required:

\[
targetVersion_{after} \ge targetVersion_{before}
\]

for the same entity/generation and the same version semantics. A version check **before** writing in the worker is insufficient, because the target can change between the check and the write.

## 19. The reconcileOne Algorithm

~~~text
reconcileOne(key):
    source = readAuthoritativeSource(key)
    if source unavailable:
        return UNKNOWN

    target = readTarget(key)
    if target unavailable:
        return UNKNOWN

    if source is verified tombstone:
        return deleteTargetConditionally(key, source, target)

    if source absent without verified deletion:
        return DEFER_ORPHAN_VERIFICATION

    expected = project(source, currentSchema)

    if target missing:
        return createIfAbsent(key, expected)

    if target.generation > expected.generation:
        return AHEAD_TARGET

    if same generation and target.sourceVersion > expected.sourceVersion:
        return AHEAD_TARGET

    if target.sourceVersion == expected.sourceVersion
       and target.schemaVersion == expected.schemaVersion
       and target.digest == expected.digest:
        return IN_SYNC

    if same version but different digest:
        recordIntegrityMismatch(key)

    return compareAndReplaceAtTarget(
        key,
        expectedTargetGeneration=target.generation,
        expectedTargetVersion=target.sourceVersion,
        newValue=expected
    )
~~~

After a CAS failure, the job must re-read or skip with a race status; **never retry unconditionally with the old expected payload**.

## 20. CAS and Convergence

A valid version-application operation should produce these outcomes:

~~~text
Target v40 + incoming v42 -> apply v42
Target v42 + incoming v42 -> no-op or verify digest
Target v43 + incoming v42 -> reject stale
Target tombstone v44 + incoming v42 -> reject resurrection
Target missing + incoming v42 -> conditional create
~~~

Depending on the engine, a guarded upsert/insert-if-absent may return a duplicate key error when another writer races ahead. This is usually a **race requiring a re-read**, not a reason to delete and re-insert.

## 21. MongoDB Example: Guarded Update

Suppose the target is also MongoDB:

~~~javascript
// The job read the target with sourceVersion=40.
const result = db.productCards.updateOne(
  {
    _id: "t-17#p-101",
    sourceVersion: NumberLong("40")
  },
  {
    $set: {
      sourceVersion: NumberLong("42"),
      projectionSchemaVersion: 3,
      title: "Mechanical keyboard",
      status: "ACTIVE"
    }
  }
);
~~~

When `matchedCount=0`, v43 may already have been applied or the target may have been deleted; re-read instead of forcing `upsert` to cause a duplicate error.

**Caution:** `upsert` with a filter like `sourceVersion: {$lt: 42}` may fail to match a current v43 record and then attempt to insert the same `_id`, raising a duplicate-key error. Do not assume it is a seamless atomic monotonic upsert without handling that branch.

## 22. Redis Example: Caches Should Usually Be Invalidated

Redis cache:

~~~text
key=product:t-17:p-101
sourceVersion=40
TTL=120s
~~~

The source is already at v42. Repair options:

- Evict the cache so the next read loads from the authoritative source.
- Or refresh using a version guard.
- If still within allowed staleness, defer.
- Throttle refresh traffic to avoid cache stampedes.

Pseudo logic:

~~~text
observed = GET(key)
if observed.sourceVersion < source.version:
    compareAndDelete(key, observed.version)
~~~

`compareAndDelete` is an application-level abstraction, not a built-in Redis command name. You can implement it with Lua scripts or appropriate transaction primitives. An unguarded `DEL` after the cache was just refreshed could wipe out a fresh entry and cause unnecessary misses.

## 23. Search Indexes Have Separate Visibility

With Elasticsearch/OpenSearch or similar systems, distinguish among:

- Index request acknowledged.
- Document written to the index.
- Search refresh has made the document visible to queries.
- Search shard replicas have caught up.
- Whether the applied `sourceVersion` is correct.

A GET/search not seeing a document immediately after indexing does not prove a permanent write failure. The reconciler should use source versions or the engine's optimistic/external versioning mechanisms; if no suitable guard exists, route through an ordered single writer or queue.

A stale Search Card must never be the final decision source for checkout or sensitive access checks.

## 24. Multi-Source Consolidated Projections

Search Card:

~~~json
{
  "productId": "p-101",
  "title": "Mechanical keyboard",
  "priceMinor": 1290000,
  "isAvailable": true,
  "productVersion": 42,
  "priceVersion": 18,
  "inventoryVersion": 900
}
~~~

A Product event v43 must be compared against `productVersion=42`, not `inventoryVersion=900`. There is no total ordering across versions of two different owners.

With multiple sources, you must define the consistency contract of the join: is an eventual snapshot across different points in time acceptable, or does the business require a coordinated transactional snapshot? Sequential reads across three services do not automatically yield a global atomic snapshot.

## 25. Schema Migrations Also Require Reconciliation

If `sourceVersion` remains 42 while the projection schema changes from 3 to 4, the target must be rebuilt under the new transformation. Plan:

1. Version the projection schema.
2. Deploy new consumers with schema generation guards.
3. Backfill old targets from the source.
4. Block old consumers from writing schema 3 over v4 records.
5. Track the percentage of targets migrated to the new schema.
6. Cut over the read path.
7. Maintain rollback and generation-based re-reconciliation procedures.

Do not treat matching `sourceVersion` as always `IN_SYNC` when the payload schema has changed.

## 26. Incremental Paths Do Not Replace Full Coverage

You can combine:

~~~text
Write source -> outbox/CDC -> consumer -> target

Every few minutes:
  scan recently changed keys / lagging partitions

Every day or week:
  source-to-target sweep
  target-to-source sweep

After schema change or incident:
  focused rebuild + verification
~~~

These intervals are illustrative. Schedules should reflect freshness SLOs, data volume, read scan capacity, and the risk of consumer failures.

An incremental sweep may miss a key if a source event was lost and the source lacks a complete change history. Full scans uncover long-lived errors.

## 27. Pagination and Keyset Scans

You cannot load millions of documents into RAM to compare them at once. A pseudo scan:

~~~text
cursor = loadCheckpoint(bucket)

while true:
    page = source.scanAfter(cursor, batchSize=500)
    if page.empty:
        markBucketComplete()
        break

    for entity in page:
        compareAndQueueRepair(entity)

    persistCheckpoint(page.lastCompletedKey)
~~~

Use **engine-supported cursor/pagination**. MongoDB can use indexed keyset scans; DynamoDB provides `LastEvaluatedKey`; Cassandra uses paging state or partition-range strategies.

Do not assume deep `skip/offset` is optimal for large datasets. Likewise, keyset scans over mutating data still require handling snapshots and concurrent updates.

## 28. Checkpoints Must Reflect Completed Work

Example:

~~~json
{
  "jobName": "product-search-reconcile",
  "runId": "run-2026-11-14",
  "bucket": "bucket-07",
  "lastCompletedKey": "t-17#p-100",
  "schemaVersion": 4,
  "snapshotOrWatermark": "supported-value-if-any"
}
~~~

Advance the checkpoint only after records have been compared/repaired successfully or work items have been durably enqueued per policy. If an item fails, do not mark the "entire bucket clean".

Distinguish `SCANNED`, `COMPARED`, `REPAIRED`, `DEFERRED`, and `VERIFIED`. Resuming after a crash may reprocess an earlier page, so **repairs must be idempotent**.

## 29. Sources Continue Changing During a Scan

~~~text
Scan has already passed key K050
A writer updates K050
Scan continues to K051...
~~~

If the scan lacks proper snapshot/watermark semantics, the update to K050 may not be checked during this pass.

Mitigations:

- Snapshot reads using database-supported semantics.
- Record a high-watermark of the source change log, scan, and replay events after that watermark.
- Run periodic repeated sweeps.
- Use overlap windows and version guards.
- Track coverage by partition/snapshot.
- Never claim that a live scan automatically covers all concurrent writes.

**A full scan measures the coverage of a reading process; it is not by default a globally consistent database snapshot.**

## 30. A Watermark Is Not Just One Node's Latest Timestamp

A pipeline has three partitions, each at a different offset:

~~~text
P1 applied through 150
P2 applied through 147
P3 applied through 160
~~~

You cannot simply state "processed up to offset 160 system-wide" if offsets belong to separate namespaces. You must store per-partition checkpoints or a global watermark with well-defined semantics.

Distinguish source commit time, event time, ingest time, replica applied time, and search refresh time. `dataAsOf` must accurately describe the covered watermark, not when the dashboard was rendered.

## 31. Partitioning Work by Bucket and Tenant

A large reconciler can shard work by:

- Tenant.
- Hash bucket of the entity ID.
- Shard/partition token range.
- Time, for records with a time key.
- Projection type.
- Urgency level.

However, each bucket requires its own checkpoint and coverage plan. If the source rebalances or migrates chunks, relying on shifting shard ownership may skip records. Maintain a **stable partitioning plan** or an appropriate traversal mechanism.

Avoid having two workers repair the same key concurrently without proper CAS, idempotency, leases, or fencing.

## 32. Optimizing with Bucket Digests

For very large datasets:

1. Assign keys deterministically into buckets.
2. Compute digests over canonical source records at a given point.
3. Compute digests under the same schema/point for the target.
4. If bucket hashes match, skip detailed key-by-key comparison within the confidence bounds of the hash algorithm.
5. If bucket hashes mismatch, drill down to individual keys.
6. Repair with guards and re-verify.

~~~text
Bucket 00: sourceHash=A, targetHash=A -> no detail scan
Bucket 01: sourceHash=B, targetHash=C -> inspect keys
Bucket 02: sourceHash=D, targetHash=D -> no detail scan
~~~

If both sides compute digests on different snapshots or normalize differently, hash mismatches may be false alarms. Conversely, equal hashes do not prove all fields match if normalization omits an important field.

## 33. Reconciling Aggregates Is Harder Than Mirrors

Example DailyRevenue:

~~~text
DailyRevenue(day,category).total
  = SUM(committed OrderLine amount for that day/category)
~~~

If expected=1,000,000 and target=900,000, a job running `INCREMENT 100000` without idempotency could add it a second time after a crash.

Two approaches:

- **Recompute-and-replace** the total from the source against a stable snapshot/watermark, with a version guard.
- **Contribution ledger** storing each applied OrderLine/event ID so each item is added or subtracted exactly once.

Retrying deltas without knowing which contributions were applied easily causes double counting. Aggregate reconciliation must also account for **retroactive update rules** such as refunds or late events.

## 34. Illustrative Java Worker

Java pseudocode (not a directly buildable SDK):

~~~java
enum DriftType {
    IN_SYNC, MISSING_TARGET, STALE_TARGET,
    SAME_VERSION_MISMATCH, SCHEMA_MISMATCH,
    AHEAD_TARGET, ORPHAN_TARGET, UNKNOWN
}

ReconcileResult reconcileOne(EntityKey key) {
    SourceRead source = sourceRepo.readAuthoritatively(key);
    if (!source.isKnown()) {
        return ReconcileResult.defer(DriftType.UNKNOWN);
    }

    TargetRead target = targetRepo.read(key);
    if (!target.isKnown()) {
        return ReconcileResult.defer(DriftType.UNKNOWN);
    }

    if (source.isVerifiedDeleted()) {
        return deletionPolicy.deleteConditionally(
            key, source.tombstone(), target
        );
    }

    if (source.isAbsentWithoutDeletionEvidence()) {
        return ReconcileResult.defer(DriftType.UNKNOWN);
    }

    ExpectedProjection expected =
        projectionFactory.build(source.record());

    if (target.isMissing()) {
        boolean created = targetRepo.insertIfAbsent(expected);
        return created ? ReconcileResult.created()
                       : ReconcileResult.retryableRace();
    }

    if (target.record().isNewerThan(expected)) {
        return ReconcileResult.defer(DriftType.AHEAD_TARGET);
    }

    if (target.record().matches(expected)) {
        return ReconcileResult.inSync();
    }

    auditDriftWithoutSensitivePayload(key, expected, target);

    boolean applied = targetRepo.compareAndReplace(
        key,
        target.record().generation(),
        target.record().sourceVersion(),
        expected
    );

    return applied ? ReconcileResult.repaired()
                   : ReconcileResult.retryableRace();
}
~~~

To use this in a real application, you must map `readAuthoritatively`, `compareAndReplace`, error handling, timeouts, schema generations, and delete semantics to specific DB/SDK APIs.

**Key properties:** pure transformation from the source, never modifying the source from the target, guarded repairs, and auditing.

## 35. Event Workers and Reconcilers Must Share Ordering Rules

If the event handler ignores older events while the reconciler overwrites unconditionally, the two paths will fight each other.

Standardize a single apply contract:

~~~text
apply(targetKey, incomingGeneration, incomingVersion, payload):
    reject if incoming generation older than target generation
    reject if same generation and incoming version older
    if same version:
        compare schema/digest and apply specific migration rules
    otherwise:
        atomic conditional replace
~~~

This rule applies across event projections, manual repairs, and periodic jobs. When multiple source versions exist, guard per source component or use an appropriate single-writer owner.

## 36. Repairs Must Be Idempotent

A job may run again due to:

- Worker crash.
- Checkpoint replay.
- Overlapping job runs.
- Queue redelivery.
- Manual repair colliding with auto-repair.
- Retry after a timeout with unknown outcome.

For the same version/generation, re-applying should become a no-op or verification—never duplicating counters, events, emails, or payments.

For a target delete, retries must also be safe: an already-applied delete must not fail spuriously or allow a stale update to resurrect the entity.

## 37. Do Not Emit Business Events as If the Source Just Changed

Detecting a stale Search Card and repairing it does not mean a user just updated the Product. If the reconciler publishes `ProductChanged` as if it were the source, downstream services may misinterpret it and trigger loops.

If an event is needed, emit a distinct type such as `ProjectionRepaired` carrying `sourceVersion`, `operationId`, and consumer idempotency metadata. Authoritative business changes must originate from the source owner.

## 38. Reconciliation Does Not Replace Business Invariants

Search might still show a product as ACTIVE even though Inventory/source marked it INACTIVE. If Checkout trusts the Search Card to confirm a purchase, tomorrow's reconciliation job cannot undo today's invalid sale.

For critical operations:

- Check the authoritative source at commit time.
- Use conditional updates/transactions or invariant enforcement.
- Use idempotency keys for retries.
- Never treat caches/Search as the authority for permissions or money.
- Allow UX to display stale data only where the business permits, clearly documenting its limits.

**Projection convergence is distinct from write-path correctness.**

## 39. Reconciliation Does Not Mean Bidirectional Repair

If the target is a pure read model, the repair direction is typically **source → target**. If two systems allow users to edit the same field, you need a dedicated domain merge policy, conflict resolution strategy, or coordination mechanism.

Do not apply "largest timestamp wins" across all fields when clocks differ or field ownership is undefined.

## 40. Do Not Auto-Repair Cases Without Sufficient Evidence

Route items to quarantine or manual review when:

- Two sources both claim ownership.
- An ahead target version cannot be explained.
- Source reads are stale/unavailable.
- Same-version payloads differ without a known mapping bug.
- Tenant keys/generations conflict.
- Projection schema is changing with two writers running concurrently.
- Legal retention/privacy policies are unclear.
- The projection contains user-edited fields.
- A mismatch affects financial ledgers and requires separate auditing.

Auto-repair must have clear eligibility criteria, not just a "make source and target equal" button.

## 41. Frequency and Priority

An illustrative operational cadence:

| Path | Example Frequency | Goal |
|---|---|---|
| Outbox/CDC | On source commit | Fast updates |
| Targeted drift check | When API detects a mismatch | Fast repair of specific keys |
| Incremental sweep | Every few minutes | Catch delayed/skipped events |
| Full source scan | Daily/weekly | Cover missing/stale records |
| Full reverse scan | Periodically | Detect orphans |
| PII deletion verification | Per policy deadline | Ensure required deletions are completed |
| Schema backfill | Per migration | Upgrade projection generation |

These are examples; actual schedules depend on SLOs, data volume, load, and the risk profile of each replica.

## 42. Throttling and Backpressure

Scanning 100 million records can impact production:

- Increased source read QPS.
- Increased cross-region network traffic.
- Heavy Search indexing/refreshes.
- Cache evictions causing higher miss rates.
- Disk I/O and compaction overload.
- Queued repair jobs increasing lag.

You need:

- Per-shard/tenant rate limiting.
- Adaptive concurrency based on latency/errors.
- Engine-appropriate batching.
- Retries with exponential backoff + jitter.
- Timeouts and deadlines.
- Queue capacity limits/backpressure.
- Dry-runs/canaries before mass repairs.
- A kill switch if production impact spikes.
- Priority for business read/write traffic.

A "data repair" job must never cause an outage by scanning or writing too aggressively.

## 43. Fairness for Large Tenants

One tenant has 5 million products while others have only a few hundred. If scanning sequentially by tenant, one large tenant can monopolize the entire job window.

Recommended practices:

- Split large tenants into hash buckets.
- Use round-robin or weighted fairness scheduling.
- Checkpoint per bucket.
- Monitor starvation and max-unreconciled-age.
- Cap QPS/concurrency per tenant.
- Prioritize discrepancies with high privacy/security impact.

Do not assume uniform tenant cardinality.

## 44. Coverage Is Not "Many Records Processed"

A dashboard showing:

~~~text
scanned = 10,000,000
repaired = 100,000
~~~

is not enough. You need to know:

- What is the expected denominator?
- Did both source and target reverse scans finish?
- How many keys timed out or were deferred?
- Are any buckets unscanned?
- Which snapshot/window does coverage reflect?
- Have repairs been verified in visible state?
- Did new orphans appear during the scan?
- Were any records filtered out of the report?

Do not discard 100,000 timeout errors and claim "100% in sync" on the remaining records.

## 45. Metrics to Monitor

| Metric | Meaning |
|---|---|
| `runsStarted / runsCompleted` | Job executions started and finished |
| `partitionsCompleted` | Per-bucket coverage |
| `keysScanned / keysCompared` | Actual work processed |
| `missingTargetCount` | Present in source, missing in target |
| `staleTargetCount` | Target behind `sourceVersion` |
| `orphanTargetCount` | Ghosts left after deletion |
| `sameVersionMismatchCount` | Integrity/mapping bugs |
| `aheadTargetCount` | Target ahead of source baseline |
| `schemaMismatchCount` | Outdated projection schema |
| `repairSuccess / repairFailure` | Repair success vs. failure counts |
| `guardRejectedCount` | CAS rejections preventing stale overwrites |
| `deferred / unknownCount` | Insufficient evidence |
| `maxUnreconciledAge` | Oldest unresolved discrepancy |
| `eventToProjectionLag` | Event pipeline lag |
| `sourceReadQps / targetWriteQps` | Resource impact cost |
| `repairQueueBacklog` | Remaining repair work |
| `targetVisibilityDelay` | Time until repaired state is visible to reads |

Metrics should be segmented by projection, tenant, shard/region, schema generation, and severity.

## 46. Freshness SLOs and Repair SLOs Differ

For example, a product might specify:

- 99.9% of Search Cards updated within 30 seconds via the normal pipeline.
- Mismatches older than 10 minutes routed to a priority queue.
- Full coverage scan completed per operational schedule.
- PII deletions verified within the policy deadline.

Do not confuse:

1. Detection delay.
2. Queue wait.
3. Repair execution.
4. Search refresh visibility.
5. Verification.

A worker reporting "repair success" does not mean Search queries see the updated document yet if the refresh has not completed.

## 47. Privacy and Tenant Isolation

A reconciler is often granted broad read permissions. Ensure:

- Keys include the tenant namespace.
- One tenant's records are never modified due to colliding entity IDs.
- Credentials follow least privilege.
- Full PII, passwords, or payment data are never logged in drift reports.
- Only necessary digests, versions, and audit metadata are stored.
- Deletion manifests and tombstone retention comply with regulations.
- Data is never exported to unauthorized regions.
- Operators/jobs performing mass repairs are audited.
- Broad auto-repairs have rollback and stop plans.

For PII deletion requests, stale copies lingering in Search are a serious compliance issue. Inventory all projections and backups against retention policies and **prevent old events from recreating deleted payloads**.

## 48. Key Test Scenarios

| Scenario | What to Verify |
|---|---|
| Lost update event | Job detects stale target and repairs it |
| Lost create event | Missing target is created |
| Lost delete event | Tombstone/reverse scan detects orphan |
| Old event replay | No resurrection after tombstone |
| Event worker writes v43, reconciler holds v42 | Guard prevents downgrade |
| Same version, different digest | Not falsely reported as in-sync |
| Source read timeout | Target is not deleted |
| Target ahead | Not forced back to a lower version |
| Worker crashes mid-page | Resumes without skipping keys |
| Live scan with concurrent writes | Coverage contract is upheld |
| Schema migration | Old writer cannot write old schema over new |
| Whale tenant | Job does not starve other tenants |
| Two workers repair same key | Idempotency/CAS protects consistency |
| Privacy deletion | Payload erased, old events cannot recreate |
| Search refresh delayed | Metrics distinguish ACK from visibility |

Run fault injection/chaos tests in authorized environments with proper isolation and recovery procedures.

## 49. Exercise A — Historical Snapshot

OrderLine stores price 1,000,000, while Product is currently 1,300,000. The reconciler wants to "repair" OrderLine to 1,300,000.

**Question:** Is this right?

**Solution approach:** No. This is a valid historical snapshot; it must be reconciled against the transaction price at purchase time, not the current catalog price.

## 50. Exercise B — Source-Only Scan

Source hard-deleted Product X, while Search still holds X. The job only scans Products currently existing in the source.

**Question:** Will it find the error?

**Solution approach:** Unlikely; X does not appear in a source scan. You need a reverse scan or a deletion manifest/tombstone.

## 51. Exercise C — Stale Repair

The reconciler reads source v12; the event worker writes target v13; the reconciler attempts to write v12.

**Question:** What must happen?

**Solution approach:** CAS/external version guards must reject the downgrade; the job can re-read the authoritative source.

## 52. Exercise D — Same Version, Different Digest

Source and target are both v7, schema v3, but their canonical payloads differ.

**Question:** Can this be marked in-sync?

**Solution approach:** No. Investigate mapping/integrity issues and perform a supervised rebuild if warranted.

## 53. Exercise E — Clock and Age

A Product has not changed for two years; `updatedAt` is very old.

**Question:** Is the record stale?

**Solution approach:** Not automatically; if no newer writes are missing, it is still the latest state.

## 54. Exercise F — Source Timeout

Target has the Product, while the source GET times out.

**Question:** Delete the target because the source lookup did not return it?

**Solution approach:** No. A timeout is `UNKNOWN`, not authoritative absence.

## 55. Exercise G — Double-Adding Aggregates

The reconciler sees Revenue is short by 100,000, runs `INCREMENT 100000`, crashes before checkpointing, and runs again.

**Question:** How can this go wrong?

**Solution approach:** Double increment. Use recompute-and-replace against a watermark or a contribution ledger with deduplication.

## 56. Exercise H — Multi-Source

Search Card has Product v20 and Inventory v900. Product event v21 arrives.

**Question:** Should v21 be dropped because 21 is less than 900?

**Solution approach:** No; Product v21 must be compared against Product v20, not Inventory.

## 57. Exercise I — Live Scan

The job scanned key A; A changes immediately afterward; the job scans all the way through Z.

**Question:** Can we conclude all updates were checked?

**Solution approach:** No, not without snapshot/watermark replay or an appropriate coverage loop.

## 58. Exercise J — Old Event After Delete

Source has tombstone v31 and target is deleted; Update event v30 is replayed.

**Question:** What is needed to prevent recreating the target?

**Solution approach:** A version/generation marker or consumer guard that preserves tombstone logic even after the payload is deleted.

## 59. Exercise K — Mismatch After Schema Change

Source is v42 and Target is v42, but target `projectionSchemaVersion=3` while the new code is at 4.

**Question:** Does `sourceVersion` have to increase before rebuilding?

**Solution approach:** No; schema generation is an independent reason to rebuild. Guard against old writers.

## 60. Exercise L — 100% Coverage Claim

A job scans one million keys, 50,000 source reads time out, and the job omits them from the report and declares 100% clean.

**Question:** What is wrong here?

**Solution approach:** Missing denominator and deferred errors; full coverage was not achieved, so unchecked records must be reported.

## 61. Exercise M — Stale Access Permissions

Redis caches a user as ACTIVE while the source is DISABLED. A job refreshes the cache nightly.

**Question:** Should a sensitive API trust the cache to authorize transactions?

**Solution approach:** No, if business/security requires current authorization; verify against the source at action time.

## 62. Exercise N — Bucket Hash

A bucket shows `sourceHash` different from `targetHash`.

**Question:** Should every entity in the bucket be overwritten?

**Solution approach:** No; drill down by key and version, applying guarded repairs only to mismatched records to avoid write amplification.

## 63. Checklist for Implementing Periodic Reconciliation

1. Is the copy a mirror, projection, cache, snapshot, or aggregate?
2. Are field owners and sources of truth clearly defined?
3. Do keys include tenant namespaces and generations?
4. Does `sourceVersion` have reliable ordering semantics?
5. Are `projectionSchemaVersion` and canonical digests in place?
6. Is data normalized under the same rules before comparison?
7. Is there a grace window for normal lag?
8. Is there a source-to-target scan for missing/stale records?
9. Is there a target-to-source scan for orphans?
10. Do deletes have tombstones/deletion evidence?
11. Is there protection against old events resurrecting deleted data?
12. Do repairs and deletes halt when the source is unavailable?
13. Are target-ahead records protected against downgrades?
14. Do repairs enforce CAS/guards at write time?
15. Are same-version digest mismatches handled separately?
16. Do schema migrations block old writers?
17. Do paginated scans use durable checkpoints?
18. Do live scans use snapshots/watermarks or replay windows?
19. Are crash retries idempotent?
20. Are workers partitioned with per-tenant fairness?
21. Do background rate limits protect production SLOs?
22. Are dry-runs, canaries, and a kill switch available?
23. Are audits PII-safe, tenant-isolated, and least-privilege?
24. Are drift, repair, deferred, and age metrics tracked?
25. Are fault tests run for lost events, deletes, races, and restarts?
26. Are detection, repair, and visibility latency targets clear?

## 64. Reconciliation Job Design Template

~~~yaml
job: ProductSearchReconcile
sourceOfTruth:
  owner: CatalogService
  identity: tenantIdAndProductId
  version: monotonicPerEntity
target:
  type: SearchReadModel
  identity: tenantIdAndProductId
  projectionSchemaVersion: 4
contract:
  fields:
    - title
    - status
    - categoryId
  compare:
    - entityGeneration
    - sourceVersion
    - projectionSchemaVersion
    - canonicalDigest
  historicalSnapshotsExcluded: true
scan:
  sourceToTarget: periodic
  targetToSource: periodic
  incremental: changeLogWatermark
  checkpoint: perBucket
  pagination: stableKeyOrSupportedCursor
repair:
  create: insertIfAbsent
  update: compareAndSwapByTargetVersion
  delete: verifiedTombstoneOrAuthoritativeAbsence
  aheadTarget: quarantine
  equalVersionDigestMismatch: investigate
  retries: boundedWithExponentialBackoffAndJitter
operations:
  rateLimit: perShardAndTenant
  dryRun: supported
  piiLogging: prohibited
  audit: metadataOnly
observability:
  - coverageCompleted
  - missingTarget
  - staleTarget
  - orphanTarget
  - sameVersionMismatch
  - guardRejected
  - repairSuccess
  - deferredUnknown
  - maxUnreconciledAge
tests:
  - lostUpdateEvent
  - lostDeleteEvent
  - staleEventReplay
  - raceWithNewerProjection
  - crashAndResume
  - sourceUnavailable
~~~

This is an **architecture documentation template**, not a configuration that MongoDB, Redis, or a Search engine executes automatically. Each part must be implemented using the actual system's APIs/SDKs and consistency contracts.

## 65. Conclusion

**Replicated data in NoSQL is a deliberate trade-off, not a design flaw.** However, a replica can lose events, become stale, drift across schema changes, retain ghosts after deletions, or be overwritten by older updates. Therefore, systems need both a **fast update path** and a **periodic reconciliation loop**.

A reliable reconciliation design must:

- Distinguish sources of truth from caches, read projections, and historical snapshots.
- Compare using stable keys, properly scoped versions/generations, schemas, and canonical payloads.
- Scan in both directions to detect missing, stale, and orphaned records.
- Require tombstones or deletion evidence before deleting records.
- Use guarded repairs so newer updates are never overwritten.
- Maintain checkpoints, snapshots/watermarks, and idempotency for safe crash recovery.
- Throttle load, protect tenants/PII, and measure genuine coverage.
- Never treat stale projections as the authority for critical business commits.

> **The goal of reconciliation is not to "copy until equal" at any cost, but to establish a repeatable detect–repair–verify process with bounded write authority that never regresses system state.**

When the authoritative source, acceptable staleness, and safe version application rules are clearly defined, applications can reap the benefits of denormalization while staying resilient against distributed failures, lost events, and partial deployments.
