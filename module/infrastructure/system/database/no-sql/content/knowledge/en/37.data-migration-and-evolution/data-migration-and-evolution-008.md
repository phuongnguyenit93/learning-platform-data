# Data Backfilling and Limiting Impact on Live Serving Traffic

In **Database NoSQL**, *backfilling* is the process of reading existing historical data and populating, transforming, or rebuilding it where needed. It arises during schema changes, new read-model creation, partition-key changes, cross-database migrations, specialized index/projection builds, computed field additions, or pre-cutover preparation.

The hard part is that **production is still taking reads and writes**. A job scanning 100 million documents does not just consume time—it competes for CPU, cache, disk I/O, throughput, and network bandwidth with customer-facing requests. While the job runs, source data continues mutating or getting deleted, so an older record read from a snapshot can **overwrite a newer update** without an ordering mechanism.

Example:

~~~text
10:00:00 Backfill reads Order O-100, status=PENDING, version=7.
10:00:01 API receives payment, updates status=PAID, version=8.
10:00:02 CDC consumer updates read model to PAID/v8.
10:00:03 Backfill writes snapshot PENDING/v7 back into read model.
~~~

A backfill relying solely on unconditional overwrites caused the read model to **regress**. If at another moment an operator scales concurrency from 10 to 500 workers to finish faster, it can spike checkout p99, throttle DynamoDB, or accumulate MongoDB secondary lag.

This lesson belongs to the chapter **Migration and Evolution** in **Database NoSQL**, covering both goals:

1. **Data correctness:** zero lost records, zero resurrected deletes, zero missed changes under live traffic, and zero duplicate side effects.
2. **Zero disruption to serving traffic:** bounding bandwidth/IO/CPU/RCU/WCU/connections, controlling queues, protecting SLOs, and supporting safe pause/resume.

The content covers snapshot + CDC, version guards, idempotency, checkpoints, shadow reads, cutover/rollback, rate limiting, and adaptive throttling; with Java, MongoDB, DynamoDB, Cassandra, and Redis examples, plus runbooks and exercises. Illustrative numbers are **problem assumptions**, not fixed benchmarks or API commitments for any vendor.

> **A good backfill is not the fastest one; it is the backfill that finishes in the right state, proves coverage, and never pushes the live service outside SLOs.**

---

## 1. How Does Backfill Differ from Migration and Rebuild?

| Concept | Goal | Example |
|---|---|---|
| **Schema migration** | Change data structure/contract | Add `normalizedEmail` field |
| **Backfill** | Populate historical data for new structure | Compute `normalizedEmail` for 10M users |
| **Data migration** | Move data across models/clusters/engines | MongoDB → DynamoDB |
| **Projection rebuild** | Reconstruct read model from source | Orders → Search |
| **Reindex** | Rebuild index structures | Build a secondary index on a collection |
| **Reshard/repartition** | Change key/partition distribution | `tenantId` → `tenantId#bucket` |
| **CDC catch-up** | Apply changes occurring during backfill | Change Stream → target |
| **Cutover** | Switch read/write traffic to target | API reads projection v2 |

A migration project often combines multiple activities. Backfill is **one stage of transition**, never automatically synonymous with cutover completion.

## 2. Why Must Backfill Run Alongside Live Traffic?

Many systems cannot pause writes for hours to copy data because:

- Checkout/order APIs continue processing transactions.
- Users update profiles continuously.
- CDC consumers actively update projections.
- Scheduled jobs and TTL cleanups continue running.
- Source DBs must maintain uptime SLOs.
- Backups, compaction, and replication never stop.
- New data must still appear on the post-migration system.

Planned maintenance windows work for some systems, yet zero/low-downtime migrations must solve **concurrent mutation**, not merely snapshot copying.

## 3. First Four Design Questions

Before writing a `scan -> save` loop, establish:

1. **Where is the source of truth?** Which collection/table/event log defines correctness?
2. **What is the target for?** Cache, analytics, search, read model, or new write authority?
3. **Who modifies the source during backfill?** APIs, batch jobs, TTLs, transactions, CDC?
4. **What does "correct" mean?** Matching current version, consistent snapshot at time T, or complete up to a specific commit watermark?

Without answering the fourth question, checking "target count equals source count" proves very little.

## 4. Overall Flow

~~~mermaid
flowchart TD
  API["Production API traffic"] --> Source["Source NoSQL - source of truth"]
  Source --> Scan["Bounded historical scan"]
  Source --> CDC["CDC / Outbox / Change Stream"]
  Scan --> Transform["Deterministic transform + version"]
  CDC --> Apply["Version-aware idempotent applier"]
  Transform --> Apply
  Apply --> Target["Target model / database"]
  Target --> Verify["Reconcile coverage + correctness"]
  Verify --> Gate{"SLO and data gates pass?"}
  Gate -->|Yes| Cutover["Gradual read cutover"]
  Gate -->|No| Pause["Throttle / pause / repair"]
~~~

A pipeline might not require a broker or CDC if writes are paused and the snapshot is truly immutable. Whenever the source continues taking writes, however, you need a **change-capture mechanism** with clear ordering and replay semantics.

## 5. Key Risks

| Risk | Consequence | Core Mitigation |
|---|---|---|
| Full scan exceeds I/O budget | API p99 spikes | Rate limiting + adaptive throttling |
| Scan causes cache eviction | Read hit rate drops | Small batches, scheduling, resource isolation |
| Too many target writes | Throttling/replica lag | Destination write quotas |
| Backfill overwrites newer state | Lost updates | Source version/CAS |
| Deletes occur mid-scan | Zombie records appear | Tombstones/deletion versions |
| Scan interrupted | Gaps/duplicates | Durable checkpoints + idempotency |
| CDC retention expires | Unreplayable gap | Lag monitoring + rebuild strategy |
| Premature cutover | Stale/missing reads | Watermark/coverage validation |
| Two writers without rules | Data divergence | Single authority/transaction protocol |
| Rollback lacks return path | Prolonged outage | Expand–migrate–contract + rollback rehearsal |

Evaluate **both data correctness and resource impact** up front rather than waiting until the target is almost full to think about live consistency.

## 6. Static Scans vs. Consistent Snapshots

A scan can read data at staggered instants:

~~~text
Scan shard A at 10:00
Scan shard B at 10:20
Scan shard C at 10:40
```

That produces a **fuzzy snapshot** unless the engine provides appropriate snapshot isolation. Data across three shards may not represent one single logical point in time.

A *consistent snapshot* offers a view at a well-defined boundary within supported engine scope. Yet a migration-grade snapshot typically requires:

- A defined point-in-time or log watermark.
- Gapless CDC starting relative to the snapshot.
- Log retention/recovery lasting long enough.
- Avoiding holding snapshots open so long that source storage/transaction overhead explodes.

Never assume `find()` or `Scan()` defaults to a database-wide consistent snapshot.

## 7. Why Is a Single Copy Pass Not Enough?

Suppose the source holds 10 million users and the job runs for three hours. During those three hours:

- New users register.
- Users are deleted.
- Phone numbers change.
- Accounts move tenants.
- States roll back or get corrected.
- TTLs expire.
- Other batch jobs mutate records.

Even if every record seen during the scan copied cleanly, the target may **not match the source's current state**.

You need **change capture** or **write-path transitions** during the overlap.

## 8. Two Primary Strategies

**Strategy A — Pause writes, snapshot, and import**

~~~text
Stop source writes
Take consistent backup/snapshot
Import target
Verify
Switch reads and writes
Resume traffic
```

Simpler concurrency model, though downtime and cutover risk may be high. Best suited when maintenance windows exist and data size fits.

**Strategy B — Snapshot/backfill combined with CDC**

~~~text
Start reliable change capture at boundary
Backfill historical data
Apply historical + new changes with ordering rule
Catch up CDC to chosen watermark
Verify target
Gradual cutover
```

Fits low-downtime needs yet demands far more rigor: versioning, replay, deletes, idempotency, CDC retention, and checkpoints.

## 9. Expand–Migrate–Contract

A generally safer sequence:

1. **Expand:** update schemas/APIs to read both old and new formats; prepare target and instrumentation.
2. **Establish change capture:** ensure new mutations reach the target under a defined contract.
3. **Migrate/backfill:** populate historical data in small, checkpointed batches.
4. **Catch up and verify:** apply incremental changes, measure coverage and correctness.
5. **Cut over:** shift a fraction of read traffic and ramp gradually.
6. **Stabilize:** monitor SLOs and divergences.
7. **Contract:** drop old schemas/paths only after the rollback window closes.

Never drop old fields or collections right after a job hits 100% scan progress if the target has not reached its consistency watermark.

## 10. Source Scope Must Be Explicit

Saying "copy `users` from old DB to new DB" is insufficient. Specify:

- Database, cluster, and namespace.
- Collections/tables and partition keys.
- Read consistency/read concern.
- Version/schema generation.
- Read permissions and data classification.
- Retention/TTLs.
- Permitted fields for transfer.
- Deletion and anonymization workflows.
- CDC source and change-log retention.
- Business state invariants.

When the target is a search/read model, **never copy PII or secrets** that the projection does not require.

## 11. Expected Outcomes Must Be Quantifiable

Example:

~~~yaml
migrationGoal:
  source: OrdersV1
  target: OrdersProjectionV2
  coverage: allEligibleOrders
  correctness:
    - noMissingEligibleRecords
    - noResurrectedDeletes
    - noStaleOverwriteOfNewerSourceVersion
    - noCrossTenantLeakage
  freshnessSlo:
    maxAppliedLagSeconds: 30
  productionGuardrails:
    checkoutP99Ms: belowDefinedSlo
    errorRate: belowDefinedSlo
    replicationLag: bounded
  cutover: stagedAndRollbackable
~~~

This is an **illustrative specification**, not an auto-run config.

## 12. Source Keys, Target Keys, and Stability

If source uses `userId` while target uses `tenantId#userId`, moving a tenant changes the target key.

Decide:

- Are keys immutable?
- Is a rename/move treated as delete old + insert new?
- Are there uniqueness constraints or collision risks?
- Is there a mapping version?
- On retry, does the transformer yield the exact same target key?
- Are old keys cleaned up?

A non-deterministic transformer can create two records for one source entity when jobs retry.

## 13. Deterministic Transformations

A transform function should satisfy:

~~~text
transform(sourceRecord, schemaVersion)
    -> same canonical target state
```

given identical inputs.

Avoid:

~~~text
targetId = randomUUID()
createdAt = Instant.now()
```

on retries if those act as record identity or business timestamps. Instead:

- Preserve stable source identities.
- Use source business timestamps and versions.
- Put `migrationRunId` in metadata without altering business state.
- Apply consistent string/number/timezone normalization.
- Version the transformer.

If backfilling a **newly computed timestamp**, name it `migrationComputedAt` rather than fabricating historical `createdAt`.

## 14. A Useful Target Envelope

~~~json
{
  "pk": "TENANT#17#ORDER#100",
  "status": "PAID",
  "totalMinorUnits": 250000,
  "sourceVersion": 8,
  "sourceGeneration": 1,
  "schemaVersion": 2,
  "isDeleted": false,
  "lastAppliedEventId": "evt-1008",
  "migrationRunId": "run-2026-11"
}
~~~

Here:

- `sourceVersion` orders updates per **source entity**.
- `sourceGeneration` distinguishes lifetimes/generations if IDs can be reused.
- `schemaVersion` identifies the representation.
- `lastAppliedEventId` supports deduplication within designed scope.
- `migrationRunId` is strictly observational metadata.

Never let a newer `migrationRunId` overwrite a higher `sourceVersion`.

## 15. Backfill Must Not Overwrite Newer Events

Illustrative apply:

~~~text
incoming = {
  key: O-100,
  state: PENDING,
  sourceVersion: 7
}

target = {
  key: O-100,
  state: PAID,
  sourceVersion: 8
}
```

Condition:

\[
\text{apply only if }V_{\text{incoming}}>V_{\text{target}}
\]

If incoming is version 7, **skip**. For equal versions, verify replay/idempotency vs. conflict divergence—never overwrite blindly by ingestion timestamp.

**A higher numeric version alone suffices only when the source guarantees monotonic increments with ordering semantics for that key/generation.**

## 16. Version Guards Must Be Checked Atomically

Wrong:

~~~text
current = target.get(key)
if current.version < incoming.version:
    target.put(key, incoming)   // Race
```

Two workers can both read version 5, then v8 writes first and v7 writes second and wins.

Better:

~~~text
conditionalUpsert(
  key,
  if target missing OR target.version < incoming.version,
  newValue = incoming
)
```

Both condition and write must execute as an **atomic operation/transaction** within the NoSQL engine's supported scope. Depending on the database, conditional upserts carry edge cases when documents are absent or use composite keys.

## 17. Equal Versions with Differing Payloads

Two events both carrying `sourceVersion=8` yet differing data:

~~~text
Event A: status=PAID, version=8
Event B: status=CANCELLED, version=8
```

Never resolve this via "last arrival wins." Causes may include:

- Source version generation reset.
- Buggy event producer.
- Two sources issuing versions without a single owner.
- Different transformer/version formats.
- A non-deterministically computed field.

**Quarantine/raise a conflict alert** and reconcile against the authoritative source. Version guards cannot cure corrupt source data.

## 18. Deletes Are Versioned Mutations

A delete occurs between scan and CDC:

~~~text
10:00 Snapshot source: User U1 version=9, active.
10:01 Source deletes U1, event version=10.
10:02 CDC applies tombstone version=10.
10:03 Backfill writes snapshot U1 version=9.
```

If target hard-deletes U1 at 10:02 and forgets version 10, step 10:03 recreates U1. **Deletes must leave an ordering signal** throughout the replay/backfill window.

One pattern is a tombstone:

~~~json
{
  "pk": "U1",
  "sourceVersion": 10,
  "isDeleted": true
}
~~~

This ensures backfill v9 is rejected. Only once the entire pipeline passes the safe watermark can tombstones be garbage-collected per retention rules.

## 19. TTL Expiration Does Not Always Equal Explicit Delete

Engines differ in TTL semantics:

- Database TTL cleanup may run asynchronously.
- CDC may represent expirations uniquely—or omit them.
- Expiry may be enforced at read time.
- Snapshots may hold items not yet physically purged yet past business expiry.

Backfill must decide:

- Migrate already-expired records or drop them?
- Preserve remaining TTL or reset?
- If target TTL starts from now, does data survive too long?
- If source tombstones rolled off the stream, how are deletes detected?
- Absolute expiry timestamp vs. duration?

**Never reset a session's TTL from 5 minutes remaining to 30 days** merely because it was re-imported.

## 20. Preserve Expiration Semantics

Source example:

~~~json
{
  "sessionId": "S1",
  "createdAt": "2026-11-14T08:00:00Z",
  "expiresAt": "2026-11-14T09:00:00Z"
}
~~~

Backfilling at 08:45 must preserve `expiresAt=09:00` if the contract specifies fixed absolute expiry. Never run:

~~~text
target.ttl = 3600 seconds from backfill write
```

because that keeps the session alive until 09:45.

If the target engine expects epoch-second TTLs, convert `expiresAt` to the exact target unit rather than anchoring to import time.

## 21. Backfilling When the Source Has Multiple Writers

If a document can be updated across multiple regions or processes without a linear `sourceVersion`, checking `incoming.version > target.version` may not suffice.

Options needed:

- Single authoritative writer / aggregate ownership; or
- Defined causal/CRDT merge policies; or
- Consensus transaction versions; or
- Source-ordered change streams with conflict reconciliation; or
- Scoped generation/epoch + sequence.

Never compare `updatedAt` from two client clocks as a global version when strong correctness is required.

## 22. Event-Log Replay Approach

When the source maintains full event history:

~~~text
OrderCreated v1
OrderItemAdded v2
OrderConfirmed v3
OrderPaid v4
```

Target state can be rebuilt by **replaying** events in aggregate order idempotently.

Check:

- Is initial event retention still intact?
- Do events hold enough fields to construct current state?
- Are schema evolution and upcasting handled?
- Were any events deleted under retention/privacy policies?
- Are state snapshots available to speed up replay?
- Do we need exactly-once business effects or merely at-least-once delivery?

Event-sourcing replay and **database state backfill** are distinct models—not blindly interchangeable.

## 23. Snapshot + CDC: Where Does the Boundary Start?

An ideal pipeline:

~~~text
Source consistent snapshot at checkpoint C
CDC stream begins at (or safely before) C
Backfill snapshot state
Apply CDC entries > C in correct order
Catch up to target watermark W
```

The hazard is a **gap**:

~~~text
Snapshot at 10:00
CDC subscription begins 10:05
Writes from 10:00 to 10:05 are lost
```

You need an engine API emitting synchronized snapshot + log positions, or an **overlap capture** design with idempotent replay to miss nothing.

## 24. Start CDC Early, Then Backfill

A common strategy:

1. Open the CDC stream and persist the supported token/log position.
2. Start capturing incoming mutations into a durable buffer.
3. Read/backfill historical data.
4. Apply CDC with ordering and conditional version guards.
5. Once scanning finishes, drain CDC until target lag drops below SLO.
6. Verify coverage and invariants.
7. Shift traffic per cutover plan.

**Never assume every engine provides a token aligned to a consistent snapshot boundary**; correctness must be proven against actual engine capabilities and concurrency semantics.

## 25. Should CDC Be Buffered in a Separate Queue?

Backfills can run for tens of hours while change streams have finite retention. A durable broker/outbox helps:

- Retain mutations for replay.
- Decouple backfill throughput from live change throughput.
- Track offsets/checkpoints per partition.
- Prevent event loss across worker restarts.
- Absorb temporary target overload.

Yet brokers also introduce:

- Retention and capacity limits.
- Consumer lag and DLQs.
- Partition ordering semantics.
- At-least-once replay.
- Operational and network overhead.

A broker alone does not provide **end-to-end exactly-once state** if the sink is not idempotent.

## 26. Overly Long Snapshots Strain Retention

A long-running snapshot forces the database to retain:

- MVCC versions.
- Oplog/WAL/CDC history.
- Uncompacted leftovers.
- Transaction metadata.
- Disk space.
- Backup snapshot state.

Some engines cannot hold consistent snapshots for hours without steep overhead. If stable long snapshots are infeasible, design **incremental scans + overlapping CDC + version reconciliation** with a no-gap proof.

## 27. Anchor Checkpoints to Data Positions

A checkpoint is more than "read 1 million rows."

Example:

~~~json
{
  "runId": "bf-2026-11",
  "shardId": "range-04",
  "lastCommittedKey": "TENANT#17#ORDER#102039",
  "sourceGeneration": "snapshot-001",
  "targetSchemaVersion": 2,
  "completed": false
}
~~~

Checkpoints may store:

- Range/shard/partition assignment.
- Key/cursor/resume token.
- Snapshot or stream generation.
- Transformer version.
- Last **durably applied** boundary.
- Retry/failed-keys queue.
- Source/target cluster identities.
- Success/skip/conflict counters.

**Advancing checkpoints before target writes are durable** causes data loss on worker crashes.

## 28. Checkpoint After Commit, Never After Read

Wrong:

~~~text
Read page P
Persist checkpoint "P completed"
Write page P to target
Crash halfway
Resume after P
```

The unwritten half of the page is silently dropped.

Safer:

~~~text
Read page P
Write each item idempotently
Verify required durable result
Persist checkpoint after all required work from P settled
```

If updating the checkpoint fails after target commit, retrying the page is normal **because apply is idempotent**. When checkpoints and targets live in separate systems without a shared transaction, design explicitly for at-least-once replay.

## 29. Partial Failures Within a Batch

A batch of 100 items:

~~~text
70 success
15 transient throttled
10 version skipped
5 validation failed
```

Never mark all 100 "done" simply because the batch API returned HTTP 200 or partially succeeded.

Requirements:

- Classify per-item outcomes.
- Retry throttled items with backoff and budgets.
- Count version-skips as settled outcomes per policy.
- Route invalid items to quarantine/repair queues.
- Advance coverage checkpoints only once every item has a **durable disposition**.
- Never trap poison records in infinite retry loops.

For DynamoDB `BatchWriteItem` specifically, inspect `UnprocessedItems` per API contract rather than assuming the batch request wrote every item.

## 30. Resume Tokens and Cursors Can Expire

A source cursor or CDC resume token can become invalid due to:

- Too-short retention windows.
- Shard splits/merges or topology changes.
- Storage engine limits.
- Session timeouts.
- Revoked snapshot generations.
- Collection recreation.
- Schema/partition-key migrations.

When a cursor expires, never blindly resume from "record index 10,000" under unstable ordering. Use **replay, overlap scans, a fresh snapshot, or a full restart** per correctness proof.

## 31. Splitting Ranges for Parallel Execution

A large backfill can split keyspaces:

~~~text
Range A: keys 0000...1FFF
Range B: keys 2000...3FFF
Range C: keys 4000...5FFF
...
```

Each range tracks:

- Stable ID.
- Assigned worker.
- Cursor/checkpoint.
- Completion/failure state.
- Fair work allocation.
- Rate limits/quotas.
- Reassignment mechanism.

Ensure **gapless coverage** even as partitions or keys mutate during scans. Fixed key ranges and token ranges carry engine-specific tradeoffs.

## 32. Offset/Skip Pagination Is a Risky Choice

A loop:

~~~text
find().skip(0).limit(1000)
find().skip(1000).limit(1000)
...
```

can:

- Grow prohibitively expensive at deep offsets.
- Skip or duplicate records when inserts/deletes shift order.
- Depend on unguaranteed ordering.
- Drive escalating CPU/IO scan costs.

Where access patterns fit, **keyset/range pagination** on a stable indexed key is usually cheaper and more reliable. Still pair it with CDC and key-mutation handling on live sources.

## 33. Keyset Pagination

Conceptual query:

~~~text
SELECT records WHERE stableKey > lastKey
ORDER BY stableKey ASC
LIMIT batchSize
```

After successfully processing a batch, update `lastKey`.

Conditions:

- `stableKey` establishes a total order over the scan scope.
- Keys do not mutate mid-scan (or key changes are handled explicitly).
- Queries hit an appropriate index/key range.
- Account for inserts with keys **smaller than `lastKey`**.
- Cover live mutations via CDC or dual-writes.
- Checkpoint `lastKey` only after durable target commits.

Never claim keyset pagination provides snapshot consistency on its own.

## 34. Scanning Skewed Partitions and Ranges

Some tenants or partitions hold millions of items while most are tiny. Equal key-range counts do not equalize work.

Techniques:

- Partition/token-range ownership.
- Cardinality-based range splitting.
- Dynamic work stealing with checkpoints.
- Prioritizing by lag/remaining size.
- Per-shard adaptive concurrency.
- Isolating heavy tenants.
- Fairness guarantees so small partitions are not starved.

Splits and reassignments must preserve **at-least-once processing and gapless coverage**. Never let two workers update the same range's checkpoint without generations/fencing.

## 35. Checkpoint Ownership Needs Fencing Too

Two workers handling range R:

~~~text
Worker A owns range R, generation=5
A pauses
Coordinator assigns R to B, generation=6
A resumes and writes checkpoint from an old cursor
```

If A writes checkpoints unconditionally, it regresses progress or skips B's unfinished work.

Enforce conditional updates on:

~~~text
rangeId, expectedAssignmentGeneration, expectedCheckpointVersion
```

allowing only the valid generation owner to update. Likewise, idempotent target applies and checkpoints must withstand **stale in-flight writes from the prior owner**.

## 36. Percentage Progress Creates Illusions

`processedCount / estimatedTotalCount` misleads because:

- Source counts change mid-scan.
- Record sizes vary widely.
- Retries and version skips inflate `processedCount`.
- Counts ignore CDC catch-up.
- Ranges may stall while totals read 99.9%.
- Written target records are not yet validated.

Report alongside it:

- Scan ranges completed / total.
- Records with durable disposition.
- Bytes read/written.
- Failed/poison records.
- CDC lag by partition.
- Reconciliation mismatch counts.
- ETA with confidence bounds and throughput trends.
- SLO impact.

**100% scan progress does not equal 100% migration complete.**

## 37. Backfills Can Run for Days

With $N = 100{,}000{,}000$ records and a **sustained successful rate** of 2,000 records/s:

\[
T=\frac{100\,000\,000}{2\,000}=50\,000\text{ s}
\]

That is roughly 13.9 hours **before accounting for failures, retries, pauses, and catch-up**.

At 2 KiB average payload, logical volume is ~190.7 GiB; actual network and storage bytes are higher due to indexes, metadata, encryption, retries, and replication.

Never extrapolate completion times for hundreds of millions of records from a 30-second warm-cache benchmark.

## 38. Data Size and Write Amplification

One target write can trigger:

~~~text
Data write
+ secondary index maintenance
+ WAL/commitlog
+ replica propagation
+ compaction
+ CDC event
+ cache invalidation
```

Thus 1 GiB of logical backfill generates far more than 1 GiB of storage I/O and network traffic. Measure **physical write bytes, disk queues, compaction backlogs, and replication lag**, not payload bytes alone.

## 39. Source Query Shape Dictates Load

A scan hitting a covering index or partition range behaves completely differently from an unbounded collection scan or scatter-gather query.

Inspect:

- Index/partition keys used.
- Keys/docs examined.
- Full-document fetches.
- Result/projection sizes.
- Cursor batch sizes.
- Read preferences and consistency levels.
- Page cache hit/miss rates.
- Chunk/range distribution.
- Connection pool occupancy.

Backfilling from a secondary replica can reduce primary read load **where consistency and topology permit**, yet still competes with replication apply and risks reading stale data.

## 40. Secondary Reads Require Checking Skew

When backfilling from a MongoDB secondary, data may lag behind the primary. Primary CDC emits v8 to target; later the secondary scan returns v7.

With a target version guard, v7 is skipped safely. Without one, secondary reads **corrupt the projection**.

Also:

- Secondary reads do not form a point-in-time snapshot on their own.
- Replica apply lag can climb under heavy scan pressure.
- Read preference and read concern govern semantics.
- Never pin scans onto an overloaded secondary merely to "spare the primary."

## 41. Production Read/Write SLOs Need Hard Thresholds

Illustrative config:

~~~yaml
productionSlo:
  checkoutP99Ms: 250
  searchP99Ms: 500
  http5xxPercent: 0.2
  durableWriteTimeoutPercent: 0.1
  replicationLagSeconds: 10
  cdcOldestAgeSeconds: 30
backfillPolicy:
  pauseIfAnyCriticalSloBreached: true
  resumeOnlyAfterHysteresis: true
~~~

These thresholds are **examples**; real values come from SLOs and error budgets. Never use "CPU < 80%" alone as permission to keep migrating.

## 42. Guardrails Must Separate Source and Target

A job reads from source and writes to target:

| Location | Signals to Measure |
|---|---|
| **Source** | Read p99, CPU, disk cache, egress bytes, replication lag |
| **Target** | Write p99, throttling, capacity, compaction/index backlog |
| **Java worker** | In-flight ops, heap/GC, pool waits, retries, batch queues |
| **CDC/broker** | Per-partition lag, oldest age, retention margin |
| **Production API** | p99/p95, errors, timeouts, goodput |
| **Network** | Cross-AZ/region traffic, egress caps, packet loss |

If source is healthy while target throttles, faster scanning only balloons queues. If target is healthy while source p99 degrades, reduce scan rate/concurrency or change read paths.

## 43. An Explicit Load Budget

Never just write "low-priority backfill" without enforcement mechanisms.

Example hypothetical budget:

~~~text
Source read budget:  5% of measured sustainable read capacity
Target write budget: 10% of measured safe write capacity
Worker concurrency:  8 processes x 4 requests in-flight
Per-shard cap:       limited independently
Priority:            production > CDC catch-up > historical backfill
```

A rate fine at midnight may break during daytime spikes. **Throttle dynamically against real headroom** with clear stop triggers.

Never add percentages mechanically when operations carry different unit costs.

## 44. Token Buckets for Rate Limiting

A **token bucket** refills at rate $r$ up to burst capacity $B$.

Example:

~~~text
refill rate r = 500 write units/s
bucket capacity B = 1,000 units
each operation consumes estimated cost units
```

When tokens run dry, workers wait or defer rather than sending. Burst capacity absorbs brief headroom yet can cause unwanted spikes.

When items vary in cost, **cost-weighted tokens by bytes/RCU/WCU/estimated IO** outperform raw request counts.

## 45. Rate Limits Do Not Replace Concurrency Limits

- **Rate limit:** caps operations/bytes per second.
- **Concurrency limit:** caps simultaneous in-flight requests.
- **Batch-size limit:** caps items/bytes per batch.
- **Pending queue limit:** caps queued backlog.
- **Deadline:** caps wait/attempt duration.
- **Retry budget:** caps retry amplification.

1,000 ops/s when each query takes 10 seconds builds 10,000 in-flight calls. Combine **rate and concurrency caps** so driver pools are never exhausted.

## 46. Java Workers and Semaphores

Illustrative concurrency-bounded skeleton:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedBackfillWorker {
    private final Semaphore permits = new Semaphore(8);
    private final TargetRepository target;

    public BoundedBackfillWorker(TargetRepository target) {
        this.target = target;
    }

    public ApplyResult apply(BackfillRecord record)
            throws InterruptedException {

        boolean acquired = permits.tryAcquire(
            100, TimeUnit.MILLISECONDS
        );
        if (!acquired) {
            return ApplyResult.DEFERRED_OVER_CAPACITY;
        }

        try {
            return target.applyIfNewer(record);
        } finally {
            permits.release();
        }
    }
}
~~~

`TargetRepository`, `BackfillRecord`, and `ApplyResult` are illustrative domain types. `applyIfNewer` **must** enforce conditions atomically at the target; a semaphore only bounds concurrency inside one JVM and **does not guarantee idempotency or consistency**.

## 47. Aggregate Concurrency Across Multiple Pods

With 12 workers, each holding 16 in-flight requests:

\[
C_{\text{global max}}=12\times16=192
\]

That is the **application-side upper bound** if all workers run flat out—excluding SDK retries, non-backfill traffic, or driver multiplexing.

Manage global caps via:

- Worker count × per-worker permits.
- Shared token buckets or central quotas where needed.
- Per-shard caps.
- Per-tenant fairness.
- Autoscaling awareness.
- Downstream quotas.

Autoscaling replicas from 4 to 20 silently multiplies backfill traffic 5× if limits are purely local.

## 48. Adaptive Throttling

An **adaptive controller** throttles down when:

- Production p99 rises.
- API error rates exceed thresholds.
- Target throttling climbs.
- DB CPU/IO/replication lag nears caps.
- CDC backlog age grows.
- Client pool wait times spike.
- Background compaction debt accumulates.

Once metrics recover, ramp back up **in small increments** rather than jumping straight to max and oscillating.

Add hysteresis/cooldown because metrics carry noise and reporting lag.

## 49. AIMD-Style Control

A simple model:

~~~text
Every control interval:
  if SLO threatened or throttling:
      rate = max(minRate, rate * 0.5)
  else if stable for cooldown:
      rate = min(maxRate, rate + smallStep)
```

This illustrates **Additive Increase, Multiplicative Decrease** conceptually, not a universal optimal controller. Tune thresholds, intervals, and stage limits to prevent oscillation.

On **critical correctness errors**, throttling is insufficient: **pause/fail closed**, preserve checkpoints, and investigate.

## 50. Protecting Production with Workload Priorities

One priority policy:

~~~text
Priority 1: authoritative user writes
Priority 2: correctness-critical CDC catch-up
Priority 3: interactive reads
Priority 4: historical backfill
Priority 5: optional analytics refresh
```

This ranking is illustrative. No single order fits all systems; read-heavy apps with tight read SLOs may rank interactive reads above background writes.

Implementation tools:

- Separate concurrency pools.
- Per-collection/table quotas.
- Admission control.
- Pausable schedulers.
- Off-peak windows where suitable.
- Per-tenant/shard fairness.
- Isolating bulk writes from latency-critical paths.

**Low priority does not permit a job to hold unbounded connections idle while waiting.**

## 51. Backfill Must Yield When Servers Near Saturation

Suppose the source sustains 10,000 read units/s. Normal production uses 7,500 units/s, but peak hours climb to 9,700 units/s.

A backfill insisting on 2,000 units/s pushes demand to 11,700 units/s, causing queueing and timeouts.

Never hardcode 10% or 20% of "nominal capacity" without checking **live headroom and reliability margins**. Compute available budget as:

\[
B_{\text{backfill}}\le\max(0,C_{\text{safe}}-L_{\text{production}}-H)
\]

Where:

- $C_{\text{safe}}$: sustainable throughput within SLOs.
- $L_{\text{production}}$: current serving load.
- $H$: reserve for bursts, failovers, and repairs.

This is a conceptual model, not a fixed CPU-derived constant.

## 52. Measuring Cost in Work Units

Two items:

~~~text
Record A: 1 KiB, point read + small indexed update
Record B: 3 MiB, large arrays + multiple index updates
```

Both count as one "record," yet B consumes far more network, I/O, and CPU. Rate-limiting strictly to 100 records/s causes wild load swings.

Measure by:

- Estimated read/write capacity units.
- Bytes read/written.
- Query/scan work.
- Index entries modified.
- CPU/disk milliseconds.
- Empirically measured cost per operation class.

You do not need a perfect cost model before throttling; **combine token budgets, concurrency caps, and live SLO feedback**.

## 53. Cache Pollution

A full scan pulls vast cold data through caches:

~~~text
Hot production read set = 20 GiB
Cache memory = 30 GiB
Backfill sequential scan = 300 GiB
```

If scanning evicts the hot working set, production reads hit disk and p99 degrades even when CPU stays below 100%.

Mitigations:

- Limit scan concurrency and batch sizes.
- Use suitable replicas/read paths.
- Pace across time windows.
- Avoid repeated full scans.
- Project only required fields.
- Monitor cache evictions and page faults.
- Read from offline/snapshot exports when correctness permits.

Never assume "secondary reads are free": secondaries still need cache and I/O to apply replication.

## 54. Full Scans Impact Disk I/O and Compaction

In LSM-tree storage engines, backfill writes generate SSTables and compaction pressure. In page/index-oriented engines, scans and index updates still stress page caches and disks.

Signals:

- Growing disk read/write queues.
- Growing compaction backlogs.
- Rising CPU from serialization/merging.
- Increasing replication lag.
- Slower checkpoint/WAL flushes.
- Read amplification.
- Rising tail latency despite steady averages.

Measure **sustained steady-state** and catch-up phases; continuously growing compaction debt signals an unsustainable pace.

## 55. Bounding Batch Sizes

An overly large batch:

- Pins memory longer.
- Sends huge network payloads.
- Triggers GC pauses and heap spikes.
- Extends transaction durations.
- Risks breaching API size/count limits.
- Causes whole-batch retries or messy partial failures.
- Creates bursty disk/replica traffic.

An overly small batch:

- Increases request and round-trip overhead.
- Wastes metadata, HTTP, and TLS framing.
- Underutilizes bulk APIs.

Benchmark multiple `batchSize` settings on **realistic data shapes**, measuring p99, throughput, memory, and error outcomes. No single number fits all engines.

## 56. Bounded Queues in Java Workers

Design:

~~~text
Scan workers -> bounded transform queue -> bounded target writers
```

When the target slows and the queue fills, **scanners must block or slow down** rather than buffering millions of documents in RAM.

Tools:

- `ArrayBlockingQueue` with explicit capacity.
- `Semaphore` for in-flight writes.
- Demand/backpressure in reactive streams.
- Batching bounded by max bytes and max wait.
- Durable brokers if backlogs must survive process restarts.
- Queue depth and oldest-queued-age metrics.

An in-memory queue **is not a durable checkpoint**; crashes lose buffered items, so resume must re-read from the durable progress boundary.

## 57. When the Target Becomes Unavailable

A backfill should:

1. Pause sending new writes.
2. Bound retries with exponential backoff and jitter.
3. Preserve durable checkpoints at completed boundaries.
4. Wait for target recovery or operator intervention.
5. Never ACK checkpoints for unwritten items.
6. Monitor CDC lag and retention during the pause.
7. Switch to a resnapshot/reconcile plan if retention nears expiry.

Never run infinite retry loops just because "the migration must finish."

## 58. Retry Budgets

Example:

~~~text
Per-item max attempts = 5
Total retry time = bounded by deadline
Throttle retries separately from new work
Transient errors only
Poison records -> quarantine after policy
```

`version conflict` may be a **legitimate skip because incoming is stale**, not a transient fault. `validation error` needs transform/schema fixes, not retries. `unknown write outcome` needs read/reconciliation by key/version/idempotency before resending.

If the SDK retries internally, account for **total combined attempts** to avoid nested retry storms.

## 59. Jitter Prevents Thundering Herds

After target throttling, 1,000 workers sleeping exactly 1 second and retrying together create a **thundering herd**.

Backoff + jitter spreads attempts:

~~~text
retry delay = random(0, min(maxBackoff, base * 2^attempt))
```

This illustrates *full jitter* conceptually, not a mandatory rule for all errors. Pair with global budgets, stop conditions, concurrent-request caps, and deadlines.

## 60. Dynamic Pause Differs from Killing Jobs

**Safe pausing** typically means:

- Stop claiming new ranges/pages.
- Drain or cancel in-flight ops cleanly.
- Record durable dispositions.
- Flush/checkpoint exact boundaries.
- Stop target writes.
- Keep CDC capture running or protect replay windows.
- Allow resuming under the same `runId` and transform version.

Killing processes may stay safe if all applies are idempotent and checkpoints follow commits, yet it **inflates replay work** and should not replace proper operator pause controls.

## 61. Kill Switches Must Exist Before Cutover

Critical migrations need:

~~~yaml
backfillControl:
  enabled: true
  pauseOnCriticalSlo: true
  maxConcurrentWrites: configured
  maxReadRate: configured
  maxWriteRate: configured
  maxOldestCdcLagSeconds: configured
  maxErrorBudgetUsage: configured
  emergencyStop: operatorControlled
~~~

Fields are illustrative. Operators must be able to **throttle or halt immediately** without redeploying services or touching source-of-truth data.

## 62. Hysteresis Prevents Flapping

If a controller acts like:

~~~text
p99 > 250ms -> pause
p99 <= 250ms -> resume immediately
```

metrics hovering near 250 ms cause rapid pause/resume oscillation.

A sound policy:

- Pause promptly when critical thresholds trip.
- Wait for stability across multiple measurement windows.
- Resume at a reduced rate.
- Ramp gradually while healthy.
- Enforce cooldown after every adjustment.
- Require manual gates for correctness incidents.

Separate **backfill-induced SLO hits** from **unrelated incidents** where feasible, always prioritizing production safety under severe degradation.

## 63. Rate Limits by Tenant, Collection, and Shard

A global quota can hide hot spots:

~~~text
Total source usage: 60%
Shard 7 usage: 100%
Other shards: 40%
```

Scope backfill limits by:

- Source shard/partition.
- Tenant workload.
- Target partition.
- Operation class.
- Read/write capacity.
- Region/network path.

One hot partition can saturate while cluster averages look fine. Cluster-wide rate caps alone are insufficient.

## 64. Fairness and Prioritization

One tenant holding 70% of data can starve small tenants indefinitely, delaying per-tenant cutover sign-offs.

Options:

- Weighted fair scheduling.
- Per-tenant parallelism caps.
- Splitting huge tenants into smaller ranges.
- Tracking coverage per tenant.
- Prioritizing critical cohorts without starving others.
- Monitoring the oldest unfinished range.
- Setting per-phase deadlines and exit gates.

**99% overall progress is invalid if the remaining 1% is an entire critical tenant left unmigrated.**

## 65. Financial Cost Caps

Backfilling into managed NoSQL increases:

- Read/write capacity consumption.
- On-demand API requests.
- GSI write capacity.
- Replicated storage.
- Cross-region transfers.
- Backup/snapshot sizes.
- CDC/stream read charges.
- KMS encryption calls.
- Worker CPU/instance costs.

Throttling may need to satisfy **both SLOs and cost budgets**, e.g., daily cross-region egress GB caps. Never run at max speed if it blows past unapproved budgets.

---

## 66. MongoDB: Scanning by Indexed Key

When a collection has a stable `_id`, keyset pagination works as:

~~~javascript
const page = db.orders
  .find(
    { _id: { $gt: lastId } },
    { projection: { _id: 1, status: 1, version: 1, tenantId: 1 } }
  )
  .sort({ _id: 1 })
  .limit(500)
  .toArray();
~~~

Notes:

- `lastId` must match the exact BSON type (ObjectId/string).
- Document `_id` rarely changes, yet inserts with `_id` **smaller than the cursor** are missed; cover with CDC overlap.
- Queries must hit proper indexes/shard targeting.
- Choose read concern and read preference per source semantics.
- Individual pages do not form a cluster-wide consistent snapshot.

This is an illustrative shell snippet, not a turnkey production migration command.

## 67. MongoDB: Replace `skip` with Keyset on Large Datasets

`skip(5_000_000).limit(500)` forces the engine to walk past millions of documents before the offset, making every subsequent page progressively slower.

Keyset:

~~~text
Read page where _id > checkpointId
Order by _id ascending
Checkpoint last _id after durable target applies
```

avoids deep-offset costs across many access patterns. Still, **snapshot consistency and live mutations** require pairing with change capture.

## 68. MongoDB: Change Streams in Backfill

MongoDB Change Streams (on supported deployments) emit mutations after a resume token or operation time per contract.

For backfill use:

- Establish subscriptions with durable resume state.
- Understand full-document lookup semantics.
- Handle inserts, updates, deletes, and `invalidate` events.
- Keep lag inside retention windows.
- Deduplicate replays via event identity/version.
- Keep stream checkpoints separate from scan checkpoints.
- Have a tested recovery path if resume tokens expire.

`fullDocument: updateLookup` can return **the document state at lookup time**, not necessarily the exact post-mutation image under concurrent races; enforce explicit versions and ordering.

## 69. MongoDB: Version-Aware Target Updates

Pseudocode concept:

~~~javascript
db.orders_v2.updateOne(
  {
    _id: "order-100",
    sourceVersion: { $lt: incoming.sourceVersion }
  },
  {
    $set: incoming
  }
);
~~~

This condition fails to match when the target document does not yet exist and must also handle missing version fields; naively enabling `upsert:true` with that predicate triggers duplicate-key errors on `_id` whenever the target already exists with `version >= incoming`.

Real implementations need **atomic conditional create-or-advance** matching your schema—such as update pipelines, transactions, or duplicate-key/compare-on-retry handling per engine capabilities.

Never copy a bare `updateOne` snippet assuming it handles all upsert races.

## 70. MongoDB Java: Cursors and Batches

Java sync driver example:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.types.ObjectId;

public void scanPage(
        MongoCollection<Document> source,
        ObjectId lastSeenId,
        int pageSize) {

    try (MongoCursor<Document> cursor = source
            .find(Filters.gt("_id", lastSeenId))
            .sort(Sorts.ascending("_id"))
            .limit(pageSize)
            .batchSize(Math.min(pageSize, 200))
            .iterator()) {

        while (cursor.hasNext()) {
            Document doc = cursor.next();
            // Transform; apply idempotently; persist checkpoint.
            // This snippet does NOT implement durability/CDC/rate limit.
        }
    }
}
~~~

Types/APIs illustrate the MongoDB Java Sync Driver. When `lastSeenId` starts null, use an initial query without `gt`; this code shows one page after a valid `ObjectId` checkpoint. Never open a new `MongoClient` per page.

## 71. MongoDB BulkWrite: Partial Errors and Ordering

Bulk writes cut round trips, yet:

- Ordered vs. unordered modes differ in error semantics.
- Duplicate-key and validation errors need classification.
- Retryable writes and transactions have specific boundaries.
- Inspect per-item outcomes/counters per API.
- Network failures do not guarantee uniform outcomes across operations.
- Write concerns govern ACKs and durability.

Never checkpoint an entire batch until target outcomes are verified. Under `unordered`, **apply order** does not reflect source version order; rely on conditional guards.

## 72. MongoDB Secondary Lag and Throttling

A backfill using `readPreference=secondary` can:

- Consume secondary read capacity.
- Spike secondary lag via I/O and cache pressure.
- Degrade production reads routed to secondaries.
- Read stale data.
- Shift load abruptly if a secondary becomes primary.

Monitor **per-member replication lag, read latency, CPU/IO, and cursor timeouts**. Throttle or switch read paths before lag threatens CDC retention or freshness.

## 73. MongoDB Index Builds and Backfill

When the target needs new indexes:

~~~text
Create collection/schema
Build indexes
Backfill writes
CDC catch-up
Cutover
```

Creating indexes up front makes every backfill write costlier, yet skipping indexes slows verification and cutover queries. Building indexes afterward requires heavy scans and maintenance planning.

**Benchmark both schedules** and verify unique indexes, migration constraints, and version-specific index build resource/locking behavior. Never drop business-critical unique constraints merely to speed up imports.

---

## 74. DynamoDB: Scans Lack Table-Wide Consistent Snapshots

DynamoDB `Scan` paginates per API limits. `ConsistentRead=true` strengthens individual page reads where supported, yet **does not turn a multi-page Scan into a point-in-time snapshot**.

Under live writes:

- Items change between pages.
- New items may land ahead of or behind the cursor.
- Deletes and updates occur mid-scan.
- Parallel Scan segments have no global order.
- `LastEvaluatedKey` is a pagination token, not a CDC watermark.

Use **DynamoDB Streams, dual-write/outbox, or supported point-in-time exports**, paired with version guards and reconciliation.

## 75. DynamoDB: Parallel Scan

DynamoDB supports `Segment` and `TotalSegments` for parallel scans, each maintaining an independent cursor concurrently.

Example:

~~~text
TotalSegments = 8
Workers:
  segment 0 -> LastEvaluatedKey 0
  segment 1 -> LastEvaluatedKey 1
  ...
  segment 7 -> LastEvaluatedKey 7
```

Persist:

- Segment ID.
- `TotalSegments`.
- `LastEvaluatedKey`.
- Durable last-applied page/record state.
- Worker assignment generation.
- Result counts and failed items.

Never change `TotalSegments` mid-run without a planned repartition/restart strategy, or you break segment coverage.

## 76. DynamoDB: Consumed Capacity and Throttling

Measure:

- Consumed ReadCapacityUnits/WriteCapacityUnits.
- Provisioned/on-demand limits.
- Throttled requests and reasons.
- Hot partition-key traffic.
- GSI capacity.
- SDK retry counts.
- Source/target latency.
- Stream lag/freshness.

A `Scan` consumes capacity based on item sizes and read mode—not just returned item counts. Enforce **read budgets** and throttle back when production consumption rises.

## 77. DynamoDB: `Limit` Does Not Equal Returned Items

When Query/Scan uses filter expressions, **evaluated** items differ from post-filter returned items. DynamoDB `Limit` and page/response size caps follow specific API semantics.

Measuring only returned record counts makes a heavy scan look light while burning huge read capacity. Monitor **`ScannedCount`, `Count`, and `ConsumedCapacity`** where exposed by the API.

## 78. DynamoDB: Java SDK v2 Scan Pagination

Skeleton example:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

public void scanOneSegment(
        DynamoDbClient client, String table,
        int segment, int totalSegments) {

    Map<String, AttributeValue> nextKey = null;

    do {
        ScanRequest request = ScanRequest.builder()
            .tableName(table)
            .segment(segment)
            .totalSegments(totalSegments)
            .exclusiveStartKey(nextKey)
            .limit(100)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
            .build();

        ScanResponse response = client.scan(request);

        for (var item : response.items()) {
            // Transform + conditional apply with retry/classification.
        }

        // Persist checkpoint only after all page items have
        // a durable disposition.
        nextKey = response.lastEvaluatedKey();
    } while (nextKey != null && !nextKey.isEmpty());
}
~~~

This illustrates control flow only, not a production worker: it omits persisted cursors, credentials, interruption handling, TTLs, retries, rate/concurrency limits, and idempotent sinks. Check SDK builder null handling for your version; typically set `exclusiveStartKey` only when non-null.

## 79. DynamoDB: Conditional Upserts by `sourceVersion`

A target item holds `sourceVersion`. Use a `ConditionExpression`:

~~~text
attribute_not_exists(pk)
OR sourceVersion < :incomingVersion
```

On an item with a known primary key, conditional `PutItem`/`UpdateItem` prevents overwriting newer versions when expressions and schemas align.

Verify:

- Composite partition/sort keys if present.
- Behavior when `sourceVersion` is missing.
- Equality/replay handling.
- Generation and tenant accuracy.
- Source version monotonicity.
- Classifying `ConditionalCheckFailed` as **stale/duplicate** vs. conflict.
- Transaction scopes when touching multiple items/GSIs/ledgers.
- Global Tables / multi-region conflict semantics.

Never infinitely retry `ConditionalCheckFailedException`.

## 80. DynamoDB `BatchWriteItem` Lacks Per-Write Conditions

`BatchWriteItem` suits bulk ingestion within API limits, yet cannot enforce **per-item `sourceVersion` conditions** like conditional `PutItem`/`UpdateItem`.

Using unguarded batch writes for speed risks overwriting newer CDC state. Where CAS is required for correctness, choose **conditional operations/transactions or an ordered ingestion architecture** and size the cost.

This is a key tradeoff: **bulk throughput is never a reason to drop version safety**.

## 81. DynamoDB Streams and Replay Limits

DynamoDB Streams emit change records per stream/shard semantics when enabled and configured. Requirements:

- Enable streams prior to the mutation boundary you need to capture.
- Monitor retention and consumer lag.
- Checkpoint sequence numbers per shard.
- Handle shard lifecycles and splits.
- Prevent duplicates across retries.
- Never infer global total order across shards.
- Handle deletes and TTL events per service semantics.
- If backlog exceeds retention, re-export and reconcile.

When suitable, PITR exports to S3 serve as a great snapshot source; align export timestamps cleanly with stream events to avoid gaps.

## 82. DynamoDB PITR Exports Reduce Scan Pressure

Managed point-in-time exports (where supported) let workers read exported files in object storage rather than scanning the live production table, relieving source API read pressure.

However:

- Exports incur latency and cost.
- File formats, splitting, and ordering must be handled.
- Export timestamps must bridge cleanly to CDC.
- Data access, PII, IAM, and encryption need protection.
- Target writes can still overload the destination.
- Never assume an export file includes stream mutations occurring after the export point.

**Snapshot-export + change-stream catch-up** still requires versions, CAS, and reconciliation.

---

## 83. Cassandra: Design Backfills Around Partition Keys

Cassandra/wide-column models optimize for partition and clustering keys, not arbitrary full-table scans across all nodes in one query.

When backfilling, account for:

- Partition keys and table schemas.
- Token ranges.
- Data locality.
- Replica placement.
- Consistency levels.
- Coordinator selection.
- Large partitions and tombstones.
- Compaction and repair load.

A CQL query **lacking a partition key** or using `ALLOW FILTERING` on large tables generates heavy cluster load. Never use it as a default backfill mechanism.

## 84. Cassandra: Token-Range Scanning

Some tools/deployments support token-range scans, Spark connectors, or backup exports.

Idea:

~~~text
Assign token range [A,B) to worker W1
Assign token range [B,C) to worker W2
...
```

Caveats:

- Token ranges do not align with business key ranges.
- Partition counts and sizes skew unevenly.
- Topology changes and resharding shift ownership.
- Pagination and continuation state are intricate.
- Token-range scans alone do not provide a global snapshot.
- Repairs, compaction, and consistency levels affect completeness and latency.

Supported database-aware tools are often safer than hand-rolling CQL `token(...)` loops at large scale.

## 85. Cassandra: Consistency Levels for Scans

Read consistency level (e.g., `ONE`, `LOCAL_ONE`, `LOCAL_QUORUM` per config) affects:

- How many replicas must respond.
- Freshness and read-repair behavior.
- Read latency.
- Availability during node failures.
- Coordinator and replica resource usage.

Lower levels cut load yet return stale rows; higher levels raise pressure and still do not create multi-partition snapshots.

If the target maintains a trustworthy `sourceVersion`, stale scanned rows get blocked by newer CDC versions. Note that Cassandra CDC has **deployment-specific capabilities and limits**—never assume it works like MongoDB Change Streams.

## 86. Cassandra: Timestamp-Based LWW and Backfill

If source or target reconciles by write timestamp, a backfill writing with "now" timestamps can beat an earlier valid business write even though the backfill carries stale data.

Conversely, reusing source client timestamps exposes you to clock skew or stray future timestamps. Rules:

- Distinguish **business versions** from Cassandra cell timestamps.
- Define an explicit write-timestamp policy on import.
- Align conflict and TTL semantics.
- Never let backfill override live writes.
- Use LWT/conditional patterns where atomic checks are required.
- Test tombstones and resurrection.

Never try fixing this by setting arbitrarily low or high write timestamps without understanding storage internals.

## 87. Cassandra: TTLs, Tombstones, and Migration

A near-expired row on source can be rewritten on target and live longer than intended. Deletes/tombstones get missed if only live rows are exported.

Requirements:

- Preserve intended expiration semantics.
- Capture explicit deletes.
- Reconcile tombstone visibility.
- Test reinserted keys and generations.
- Monitor tombstone scanning and compaction.
- Never disable `gc_grace_seconds` or repairs merely to speed up backfill.

**Stale backfills must never resurrect recent deletes.**

## 88. Cassandra: CDC Capabilities Vary Across Versions

Apache Cassandra offers commit-log-based CDC per table in supported versions, yet its architecture, throughput, retention, and tooling differ from Change Streams or DynamoDB Streams.

Never assume:

- A single durable globally ordered log exists.
- Infinite stream retention.
- Complete delete snapshots.
- Exactly-once sink application.
- Global transaction timestamps.

Verify the exact connector/tooling, backpressure handling, and replay path when lag exceeds retention.

---

## 89. Redis: `SCAN` Is Not a Stable Snapshot

Redis `SCAN` iterates incrementally over the keyspace—far safer than `KEYS *` operationally—yet **does not provide a consistent snapshot** of a mutating keyspace.

It can:

- Return duplicate keys.
- Lack total key ordering.
- Exhibit complex visibility for keys added/deleted mid-scan.
- Miss keys expiring via TTL.
- Treat `COUNT` strictly as a hint, not an exact page size.

Redis backfills need **dedup/idempotency** plus an external change-capture strategy or another source of truth; never treat one `SCAN` pass as complete proof over a live keyspace.

## 90. Redis: Avoid Long Blocking Commands

Avoid running:

~~~text
KEYS *
GET each key, SET target
```

on a large Redis instance without assessing event-loop blocking, network, connection, and client-queue impact.

Better alternatives:

- Incremental `SCAN`.
- Small bounded batches.
- Bounded pipelining.
- Per-key TTL preservation.
- Stop/retry controls.
- Avoid unbounded keyspace-scanning Lua scripts.
- Monitor Redis event-loop latency, CPU, memory, network, and evictions.

Redis being fast for point ops does not make unbounded full-keyspace scans cheap.

## 91. Redis: Preserve Remaining TTL

Suppose a source key has 20 seconds of TTL left:

~~~text
PTTL session:S1 -> 20000 ms
```

Running `SET EX 3600` on target keeps the session alive for an hour instead of 20 seconds. Preserve expiration semantics:

- Read remaining TTL right before copying.
- Subtract elapsed copy time and clock uncertainty where needed.
- Handle keys expiring between read and write.
- For business expiries, store absolute expiry checked at read time.
- Skip migrating already-expired keys.
- Ensure idempotent retries never accidentally reset expirations.

Distinguish `PTTL` return codes for missing keys vs. keys with no TTL per Redis semantics.

## 92. Redis Replication/Failover and Writes

If the Redis target uses asynchronous replicas, a `SET` ACK on the primary does not guarantee durability on every replica. A failover mid-backfill can lose acknowledged writes depending on topology.

Align checkpoint and durability policies:

- Verify persisted target outcomes per contract.
- Reconcile after failovers.
- Support idempotent reapply.
- Maintain snapshot/replication safety.
- Handle key conflicts explicitly.

Never treat transient Redis caches as the sole authoritative migration ledger unless durability is explicitly engineered.

---

## 93. Elasticsearch/OpenSearch as a Target Read Model

A NoSQL system may backfill MongoDB → a search index. Even though the search engine is not the source of truth, migration impacts:

- Indexing thread pools and queues.
- Refresh/merge CPU and I/O.
- Shard sizes and hotspots.
- Bulk indexing latency.
- Replica apply overhead.
- Disk watermarks.
- Search query p99.
- Mapping conflicts.
- Eventual visibility.

Instead of tracking only `bulk indexed count`, measure **source commit-to-search-visible lag** and full read-model accuracy.

## 94. Search Index Versioning

When historical backfill v7 and CDC v8 both index document O-100, an **external versioning / CAS-compatible indexing strategy** or guarded application projector stops v7 from overwriting v8 per engine capabilities.

Consider:

- External versioning semantics.
- Delete/tombstone version retention.
- Index re-creation and alias cutovers.
- Partial update behavior.
- Retries and duplicate requests.
- When bulk writes become search-visible.
- Version overflow and generation shifts.

Never rely on bulk request order across two workers as a proxy for source order.

## 95. Reindex Alias Cutover

Building Search v2:

~~~text
orders_v1 (live index)
orders_v2 (building)
    <- historical backfill
    <- CDC after boundary
Verify coverage, query results and lag
Switch read alias / traffic gradually
Keep v1 for rollback window
```

Alias switches can be atomic in search engine metadata within supported API scope, yet **application query caches, clients, and in-flight operations** still require coordination.

Never delete v1 right after switching the alias; rollback may need it.

---

## 96. Caution with Dual Writes

An application writing both source and target in one request:

~~~text
write source
write target
```

risks **partial success**:

- Source succeeds, target fails.
- Source fails, target succeeds.
- Timeouts leave outcomes unknown.
- Target writes before source rolls back.
- Two systems share no distributed transaction.

Without a cross-system atomic transaction, dual writes are safe under contract only with **outbox/event capture, idempotency, and compensation/reconciliation**. Never treat two sequential SDK calls as an atomic dual commit.

## 97. Transactional Outbox

A pattern worth considering:

~~~text
Within authoritative source transaction:
  update Order version=42
  insert Outbox event version=42
  commit

Background publisher:
  read durable Outbox
  deliver event at least once
  target applies iff version newer
  mark/checkpoint published appropriately
```

Benefit: narrows the gap between source mutation and event emission when the source supports **atomic state + outbox writes** within scope. Cost: outbox retention/cleanup, publisher retries, and monitoring.

Never assume every NoSQL engine shares identical multi-item transaction semantics; design aggregates accordingly.

## 98. Dual-Write Source of Truth

When migrating writes from old DB to new DB, enforce **exactly one authority per stage** or a conflict-resolution protocol.

A plan:

~~~text
Phase 1: old authoritative, new follows.
Phase 2: cutover write authority after gate.
Phase 3: new authoritative, old retained read-only / replicated for rollback.
```

To roll back writes to the old DB after cutover, you need **reverse CDC/replay** or a synchronously guarded write path. Keeping the old DB alive does not make rolling back new data automatic.

## 99. Read Migration and Write Migration Differ in Difficulty

**Read cutover**:

- Switches read routing to target.
- Can canary a slice of requests/users.
- Can fall back to source if consistency policy allows.
- Source retains write authority.

**Write cutover**:

- Moves transactional decision authority.
- Must handle unknown commits and idempotency.
- Must prevent concurrent dual write authorities.
- Requires complex rollback/reconciliation.
- Must safeguard ordering and durability.

Separate these two phases whenever feasible rather than flipping reads and writes together in one minute merely for deployment convenience.

## 100. Shadow Reads and Diffing

Before cutover, APIs can return source responses while **additionally querying target for comparison**:

~~~text
Client request -> authoritative source -> return response
                          |
                          +-> asynchronous target shadow read
                                  -> compare normalized results
                                  -> metric differences
```

Cap shadow-read sampling to prevent **doubling read load** or inflating client latency. Never let shadow results alter business decisions prior to cutover.

Diffing must account for:

- Eventual consistency lag.
- Field normalization/formatting changes.
- TTL expirations.
- Intentional projection differences.
- Security/PII filters.
- Version boundaries.

Transient diffs caused by target catch-up lag may stay within SLOs; diffs at the **exact same source version** signal a serious defect.



## 101. Canary Reads

A canary can shift 0.1% of read traffic to target, then step up to 1%, 5%, 25%, and 100% as metrics pass.

Measure:

- Correctness/diff rates.
- p95/p99.
- Missing records.
- User-visible errors.
- Cache behavior.
- Target resource saturation.
- Regional/tenant breakdowns.
- CDC lag and retention.

**A clean canary pass rate does not prove all tenants and rare access patterns work.** Use stratified sampling, representative queries, and full validation before reaching 100%.

## 102. Cutover Gates

Never cut over merely because the scanner finished. Gates may require:

~~~text
All assigned ranges: durable disposition achieved
No unresolved critical transform errors
CDC coverage continuous from snapshot boundary
CDC applied watermark >= chosen target
No expired retention / event gaps
Source-target diff within contract
No resurrection of deleted state
Production SLO within guardrail
Target capacity headroom validated
Rollback plan rehearsed
```

If even one key metric is missing, report **uncertainty/risk** rather than assuming a pass.

## 103. Choosing a Cutover Watermark

No universal `now()` timestamp works across all engines. Use:

- Source log positions per shard.
- CDC sequences/LSNs/resume tokens.
- Aggregate `sourceVersion`.
- Broker offsets per partition.
- API-supported transaction commit watermarks.

One partition hitting offset 1000 does not mean other partitions caught up. Store a **per-partition vector/high-water map** aligned with snapshot boundary semantics.

## 104. Verifying Full Coverage

Never rely solely on:

~~~text
sourceCount == targetCount
```

because:

- Both sides can hold different keys with identical counts.
- TTLs may remove expired records.
- Target may intentionally filter records.
- Source continues mutating.
- Duplicates and omissions cancel out.
- Backfill/CDC may lag.

Methods:

- Key-range reconciliation.
- Source-target key-set checks at stable boundaries.
- Digests/hashes of normalized canonical projections.
- Sampled deep comparisons.
- Version watermark coverage.
- Missing-key / extra-key counts.
- Delete/tombstone consistency.
- Aggregate business totals.

## 105. Hash Reconciliation Requires Canonicalization

JSON examples:

~~~json
{"a":1,"b":"x"}
```

and:

~~~json
{"b":"x","a":1}
```

are business-equivalent despite differing serialized bytes. Digests work only when:

- Field order is canonicalized.
- Numbers and dates are normalized.
- Unicode normalization is defined.
- Null vs. missing is distinguished per contract.
- Excluded fields (migration metadata) are documented.
- Encryption/nonce fields are handled properly.
- Projection transforms are deterministic.

Never hash raw BSON/JSON bytes arbitrarily to claim divergence while ignoring schema semantics.

## 106. Reconciling While the Source Still Mutates

A diff running between 10:00 and 11:00 may read source O-100 at v8 and target O-100 at v9, flagging a "diff" even though the target is newer.

Reconcile using:

- Source version/snapshot watermarks.
- Target applied versions.
- Live source re-reads with bounded catch-up.
- Event coverage logs.
- Per-key normalized canonical values.
- Explicit classification of target-newer vs. source-newer.
- Re-sampling after CDC catch-up.

**Never treat comparisons across staggered snapshots as absolute diffs.** Without cross-store snapshots, validation must account for and explain transient states.

## 107. Confirming Deleted Data

Delete reconciliation is the hardest part of backfill:

~~~text
Source no longer contains key K.
Target still has K.
```

Causes include:

- Target delete apply lagging.
- Source TTL expired without stream capture.
- Key moved/renamed.
- Scan/verify race.
- Target record intentionally retained as archive.
- Stale backfill resurrected K.

Define a **lifecycle contract** and deletion authority. Some designs must keep tombstones/versions in target until all old historical mutations can no longer replay.

## 108. When Full Tombstones Are Unavailable

A source purges data completely and lacks long CDC retention. You cannot tell:

~~~text
Key K never existed
Key K existed and was deleted last week
```

just by reading current source state.

Options:

- Build a fresh full snapshot to establish an authoritative key set at a clear cut.
- Reconcile target orphan keys under controlled rules.
- Consult earlier audits, outboxes, or deletion ledgers.
- Use a planned read-only cutover window if feasible.
- Add tombstones to future schemas.
- Introduce data generations/revisions.

Never claim lossless incremental sync if **delete events were lost with no way to detect deletions**.

## 109. Target Indexes and Migration Mapping

Choose an execution order during backfill:

~~~text
Create target storage
Install correctness-critical constraints
Import/backfill
Build optional heavy indexes
Verify and catch up
Cut over
```

However, if target serves production reads or shadow reads mid-backfill, certain indexes must exist early.

A unique index is a **correctness guardrail**; never skip it just because building slows imports when business invariants demand uniqueness. Measure bulk write overhead, index-build I/O, and target query p99 to schedule safely.

## 110. Schema Evolution During Backfill

A 3-day job sees v2/v3 deployments mid-flight:

~~~text
Day 1 transformer schema v2
Day 2 API starts writing schema v3
Day 3 worker resumes from old checkpoint
```

This creates mixed formats unreadable by targets. Safeguards:

- Versioned transformers.
- Source/target schema generations.
- Backward-compatible readers.
- Checkpoints recording transformer version.
- Upcast or rescan plans for older outputs.
- Run-owner sign-off for version switches.

Never silently alter transform logic mid-run if checkpoints cannot identify which version processed which slice.

## 111. Malformed Data and Poison Records

A record might have:

- Missing required fields.
- Malformed dates.
- Dangling foreign references.
- Document sizes exceeding target limits.
- Prohibited PII for the target.
- Target key collisions.
- Undecryptable legacy keys.
- Malformed byte streams.
- Retired source schemas.

Never retry infinitely. Persist a **durable error disposition** storing source key, reason code, migration run, attempt count, schema version, and log reference—**never logging plaintext PII**.

Once the transformer is fixed, provide a dedicated **replay path for failed records**.

## 112. Quarantine Does Not Mean "Succeeded"

A batch of 1,000 records:

~~~text
950 applied
30 stale-version skipped legitimately
15 transient retries pending
5 malformed quarantined
```

Never report "100% migrated" while 15 lack final dispositions and 5 quarantined items await policy approval.

Distinguish:

- `APPLIED`.
- `ALREADY_UP_TO_DATE`.
- `STALE_SKIPPED`.
- `DELETED_SKIPPED`.
- `RETRY_PENDING`.
- `QUARANTINED`.
- `FAILED_FATAL`.
- `UNKNOWN_RESULT`.

Cutover gates decide which errors are tolerable and which block launch.

## 113. Quarantine Must Retain Enough Info for Recovery

An error record:

~~~json
{
  "runId": "bf-2026-11",
  "rangeId": "shard-04",
  "sourceKeyHash": "masked-hash-for-triage",
  "errorCode": "TARGET_SCHEMA_VALIDATION",
  "sourceVersion": 18,
  "transformVersion": 3,
  "attempts": 4,
  "quarantineAt": "2026-11-14T08:00:00Z"
}
~~~

Never leak full PII in exception messages or trace tags. On replay, resolve the source key with proper authorization and fetch the **current authoritative source state** when latest is required, rather than blindly re-using a stale failed payload.

## 114. Backfills Must Never Send Emails or Trigger Payments

A transformer reusing API domain code can accidentally:

- Send emails.
- Charge cards.
- Issue invoices.
- Emit fresh business events.
- Trigger push notifications.
- Update external ledgers.

Separate **state reconstruction** from **new domain events**:

~~~text
Backfill mutation:
  "Represent existing history in new model"
Live command:
  "Perform a new business action"
```

If target writes trigger CDC, attach `changeReason=BACKFILL` or equivalent metadata so downstream consumers do not treat it as a new payment. Never use uncontrolled security/authorization bypass flags.

## 115. Retrying Bulk Requests Can Multiply Side Effects

If target applies 70/100 items and drops the connection before responding, retrying the whole batch can:

- Overwrite newer versions.
- Create duplicate inserts.
- Amplify index/storage load.
- Emit duplicate CDC events.
- Trigger duplicate downstream side effects.

Use conditional version guards, stable operation IDs, and **idempotent sinks**. Plain `insertMany` or `BatchWriteItem` retries alone do not guarantee correctness for every workload.

## 116. Deduplication by Event ID

A CDC sink may maintain an inbox:

~~~text
if eventId not processed:
    apply state transition
    remember eventId
```

For correctness, **applying and marking processed** must share an atomic boundary or equivalent protocol. Marking before apply loses events on crash; marking after apply risks duplicate application.

For state updates carrying `sourceVersion`, compare-and-set achieves idempotency without storing infinite event IDs depending on semantics; `increment`/payment side effects still require dedicated dedup.

## 117. When Delta Events Arrive Out of Order

Example:

~~~text
v10: balance += 10
v11: balance -= 5
```

If v11 arrives before v10 and a naive "higher version only" rule drops v10, the final balance is wrong because **deltas** differ from **full-state replacements**.

Solutions:

- Versioned full-state snapshots; or
- Buffer events missing predecessors.
- Track expected sequence `vNext`.
- Re-read authoritative source state on gaps.
- Rebuild from baseline + contiguous event logs.

Version guards suffice for **latest full-state overwrites** under contract; they do not automatically suffice for delta streams.

## 118. Partial Updates Differ from Full Images

A CDC event:

~~~json
{
  "entityId": "O100",
  "version": 12,
  "patch": { "status": "PAID" }
}
~~~

lacks `total`, `tenantId`, and `items`. If the target lacks a baseline because backfill has not reached O100 yet, applying the patch yields an incomplete record.

Options:

- Backfill baselines before patch sequences; or
- Fetch current full source image at matching version; or
- Replay complete event logs from initial state; or
- Buffer patches until baseline exists.

Never substitute patch events for unconditional full-state upserts.

## 119. Backfill-vs.-CDC Races at Target

If backfill workers and CDC consumers write concurrently:

~~~text
Backfill writes O100 version 10
CDC writes O100 version 11
```

**Sink-side ordering** must guarantee v11 wins even if network responses reorder. Never rely on "the CDC queue has higher priority" because async execution can still let backfill v10 commit later.

Atomic version guards handle this cleanly in single-source per-key ordering models.

## 120. Separate Checkpoints for Scan and CDC

A migration typically needs at least:

~~~yaml
scan:
  rangeId: range-04
  lastDurablyAppliedKey: ...
  complete: false
cdc:
  partition: p-07
  lastDurablyAppliedPosition: ...
  running: true
~~~

Scan and CDC checkpoints are non-interchangeable because:

- Scan cursors track key ranges.
- CDC offsets track change-log partitions.
- They have distinct ordering and retention.
- Scanning may finish while CDC still lags.
- CDC may be caught up while scanning still misses old keys.

Cutover gates require both.

## 121. Dual Checkpoints Without Global Transactions

When scan/CDC checkpointers live in database X and target lives in database Y, target writes and checkpoint saves do not share an atomic transaction unless specially engineered.

Standard pattern:

~~~text
At least once read/retry
+
Idempotent version-aware target apply
+
Checkpoint only after durable outcome
```

Accept replays after crashes in exchange for **zero omissions**. If business rules demand strict exactly-once external effects, engineer explicit scoped guarantees.

---

## 122. Formula for Estimating Backfill Duration

Let:

- $N$: records to process.
- $\mu$: sustained successful processing rate (records/s).
- $p$: fraction of records needing extra retry work (simplified).
- $T_{\text{pause}}$: total pause duration.

Rough estimate:

\[
T_{\text{nominal}}\approx \frac{N}{\mu}+T_{\text{pause}}
\]

Here $\mu$ must be the **observed steady committed/disposition rate**, already factoring in observed retries and throttling. Do not multiply by another retry factor if $\mu$ already reflects post-retry throughput.

If scanning runs at 30,000 items/s while target applies only 5,000 items/s, pipeline throughput equals the **bottleneck**, and queues grow without backpressure.

## 123. Example Completion Time with Pause Windows

With 36 million records, 1,500 effective successful records/s during permitted hours, and an 8-hour/day run window:

\[
36\,000\,000/1\,500=24\,000\text{ s}\approx 6.67\text{ h}
\]

If real conditions match assumptions, the job fits inside one 8-hour workday. Retries, skewed record sizes, and source pressure can easily push it into a second day.

Assess **schedule feasibility** from sustained throughput and allowed windows, never peak bursts.

## 124. Estimating Bytes and Network Volume

100 million records at 2 KiB/record:

\[
B_{\text{logical}}\approx 100\,000\,000\times2\text{ KiB}
\approx190.7\text{ GiB}
\]

If source reads full documents, target rewrites fields, and engines replicate, index, and retry, physical I/O and network traffic are much higher.

Account for:

- Serialization/metadata overhead.
- Compression ratios.
- Source read amplification.
- Cross-region egress.
- Target indexes.
- Replication fan-out.
- CDC duplicates/replays.
- Backups and checkpoints.

## 125. Capacity Planning Around the Weakest Link

A pipeline:

~~~text
Source scan capacity allowed: 20,000 records/s
Transform capacity:           8,000 records/s
Target sustained apply:       5,000 records/s
CDC live flow:                1,000 records/s
```

If safe total target capacity is 5,000 writes/s and live CDC needs 1,000, historical backfill budget is at most **4,000 writes/s** before additional headroom.

Never dump 20,000/s into an unbounded worker queue hoping daily averages balance out. Rate-limit to the **bottleneck** and reserve capacity for live changes.

## 126. Catch-Up May Never Finish If Target Is Slower Than Source

When source emits 10,000 mutations/s while target CDC applies at most 8,000/s, backlog grows:

\[
\Delta Q\approx(10\,000-8\,000)t
\]

Even after the historical scan ends, target **cannot catch up** at this rate.

Remedies:

- Increase target sustainable throughput.
- Reduce mutation work per event.
- Optimize batching/bulk calls while preserving idempotency.
- Scale partitions/workers if target has headroom.
- Pause optional historical backfill load.
- Adjust data models/partitioning.
- Schedule a valid quiescence/cutover window if feasible.

Never cut over while backlog grows unboundedly.

## 127. CDC Retention Is a Countdown Clock

Suppose the change log retains 24 hours and the oldest unapplied event is already 20 hours old. Another 5-hour outage or backfill pause makes required events vanish.

Alert on:

- Oldest unprocessed age.
- Log retention horizon.
- Margin before retention expiry.
- Per-partition lag.
- Replay failures and invalid cursors.
- Target apply throughput.

When margins get tight, **pause historical scans to dedicate capacity to CDC** or pivot to a fresh snapshot plan—never push blindly ahead with backfill.

## 128. Pause Historical Scans While Keeping CDC Running

A useful policy:

~~~text
Production traffic high:
  historical backfill paused
  CDC consumer still processes live writes
```

Benefit: the target stays fresh if CDC throughput suffices. Since CDC also uses source/target capacity, safeguard **production SLOs, CDC retention, and target capacity**. If the target degrades severely, isolate/circuit-break the whole pipeline with a recovery plan.

## 129. Consumer Lag Reaching Zero Does Not Prove Completeness

A consumer can report `lag=0` because:

- Offsets were reset, skipping records.
- Events were ACKed before target commit.
- Broker retention purged old events.
- A partition is unsubscribed.
- Log positions compared across wrong generations.
- Transformer accidentally dropped delete events.
- Consumer wrote v11 before v10 on a delta stream missing v10.

Require **coverage evidence + reconciliation** rather than a single lag gauge.

---

## 130. Java: Resumable Worker Architecture

A worker should separate:

~~~java
public interface BackfillSource {
    Page readNext(RangeAssignment assignment, Cursor cursor);
}

public interface BackfillTransformer {
    TargetMutation transform(SourceRecord source);
}

public interface TargetApplier {
    ApplyOutcome applyIfNewer(TargetMutation mutation);
}

public interface CheckpointStore {
    Checkpoint load(String rangeId);

    boolean advanceIfOwner(
        String rangeId,
        long assignmentGeneration,
        Cursor durablyAppliedCursor);
}
~~~

Interfaces/types are illustrative and not a full compilable app. The aim is decoupling:

- Source scanning.
- Deterministic transformation.
- Atomic/version-aware target application.
- Durable range checkpoints.
- Worker assignment ownership.
- Rate and concurrency controls.
- Error classification.

## 131. Java: Checkpointed Scan Loop Skeleton

~~~java
public void processRange(
        RangeAssignment assignment,
        BackfillSource source,
        BackfillTransformer transformer,
        TargetApplier target,
        CheckpointStore checkpoints,
        BackfillController controller) {

    Checkpoint cp = checkpoints.load(assignment.rangeId());
    Cursor cursor = cp.cursor();

    while (!cp.completed()) {
        controller.awaitBudget();    // bounded wait / pause-aware
        Page page = source.readNext(assignment, cursor);

        if (page.items().isEmpty() && page.endOfRange()) {
            checkpoints.markCompleteIfOwner(
                assignment.rangeId(),
                assignment.generation(),
                cursor
            );
            break;
        }

        boolean allSettled = true;
        for (SourceRecord record : page.items()) {
            TargetMutation mutation = transformer.transform(record);
            ApplyOutcome outcome = target.applyIfNewer(mutation);

            if (!outcome.isDurablySettled()) {
                allSettled = false;
                controller.recordPendingOrFailed(record, outcome);
            }
        }

        if (!allSettled) {
            // Retry/reconcile page before passing the cursor;
            // do not silently skip failed records.
            controller.pauseOrScheduleRetry(assignment, page);
            return;
        }

        Cursor next = page.nextCursor();
        if (!checkpoints.advanceIfOwner(
                assignment.rangeId(),
                assignment.generation(),
                next)) {
            throw new OwnershipLostException();
        }

        cursor = next;
        cp = checkpoints.load(assignment.rangeId());
    }
}
~~~

This is **Java pseudocode**: domain types/methods are omitted. The `isDurablySettled` contract must distinguish `APPLIED`, `ALREADY_UP_TO_DATE`, `STALE_SKIPPED`, and `QUARANTINED` per migration policy; `unknown result` requires reconciliation. If a page is empty before range end, continue with the next cursor rather than assuming EOF.

## 132. Java: Adaptive Rate Controller Loop

Pseudocode:

~~~java
public void adjust(ProductionMetrics m) {
    if (m.correctnessIncident()) {
        paused = true;
        return;
    }

    if (m.checkoutP99TooHigh()
            || m.targetThrottlingHigh()
            || m.replicaLagTooHigh()) {
        currentRate = Math.max(minRate, currentRate * 0.5);
        cooldownUntil = monotonicNowPlusCooldown();
    } else if (m.stableSloForMultipleWindows()
            && cooldownElapsed()) {
        currentRate = Math.min(maxRate, currentRate + increment);
    }

    rateLimiter.updateRate(currentRate);
}
~~~

This assumes monitoring instrumentation. Never use `Instant.now()` for elapsed cooldowns inside one JVM; use monotonic durations. Enforce rates **globally across workers** where needed, not merely locally.

## 133. Java: Transient vs. Permanent Error Classifier

An outcome enum:

~~~java
public enum ApplyOutcome {
    APPLIED,
    ALREADY_UP_TO_DATE,
    STALE_SKIPPED,
    VERSION_CONFLICT,
    RETRYABLE_THROTTLED,
    RETRYABLE_NETWORK_FAILURE,
    UNKNOWN_COMMIT,
    INVALID_SOURCE_RECORD,
    UNAUTHORIZED,
    FATAL_SCHEMA_MISMATCH
}
~~~

Each outcome has a policy:

- `APPLIED`/`ALREADY_UP_TO_DATE`: settled.
- `STALE_SKIPPED`: settled if version ordering is proven.
- `VERSION_CONFLICT`: reread and reconcile.
- Throttle/network: bounded retry.
- `UNKNOWN_COMMIT`: query/reconcile target outcome.
- Invalid record: quarantine/repair queue.
- Unauthorized/schema mismatch: pause/fail, never retry endlessly.

Never write a blanket `catch (Exception) { sleep(); retry(); }`.

## 134. Java: Never Log Sensitive Plaintext

A record failing due to invalid BSON/JSON may hold PII.

Log instead:

~~~text
runId, rangeId, maskedSourceKey, sourceVersion
transformVersion, errorCode, elapsedMs
```

Never log full `SourceRecord`/`TargetMutation` payloads, credentials, encryption keys, customer emails, or raw API responses "for easy debugging."

Ensure quarantine/error storage also enforces encryption, access control, and retention.

---

## 135. Minimum Backfill Telemetry

| Category | Metrics |
|---|---|
| Scan | records/bytes read, page latency, cursor errors |
| Apply | success/stale/duplicate/conflict, write RTT, bytes |
| Rate | offered RPS, allowed RPS, actual completed RPS |
| Queue | pending depth, oldest age, worker in-flight |
| Error | throttles, timeouts, unknown commits, poison records |
| Data correctness | missing/extra keys, mismatched versions, delete resurrection |
| CDC | per-shard lag, oldest unapplied age, retention margin |
| Source | CPU, cache, disk I/O, replica lag, p99 |
| Target | write latency, capacity, compaction, index backlog |
| API | p95/p99, 5xx, goodput, timeouts |
| Cost | RCU/WCU, bytes, egress, worker spend |
| Progress | ranges done, settled keys, remaining ranges |
| Control | rate-limit state, pauses, resumes, operator actions |

Some managed services omit host CPU metrics; use service capacity and throttling metrics instead of inventing numbers.

## 136. Suggested Prometheus Metrics

Illustrative application-defined metric names:

~~~text
backfill_records_total{runId,phase,outcome}
backfill_bytes_total{runId,direction}
backfill_page_duration_seconds_bucket{source,le}
backfill_target_apply_duration_seconds_bucket{target,le}
backfill_inflight_requests{stage}
backfill_pending_queue_depth{stage}
backfill_oldest_pending_age_seconds{stage}
backfill_rate_limit_units_per_second{stage}
backfill_throttle_total{sourceOrTarget,reason}
backfill_checkpoint_age_seconds{rangeClass}
backfill_reconciliation_mismatch_total{type}
backfill_cdc_oldest_age_seconds{pipeline}
backfill_paused{reasonClass}
```

Never put raw user/tenant keys in high-cardinality labels. Even tens of thousands of old `runId` values can bloat label sets if uncleaned; manage metric retention and lifecycles.

## 137. PromQL: Production p99

With classic histograms:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      route=~"/checkout|/orders"
    }[5m])
  )
)
~~~

Metric names are illustrative; buckets, labels, and units must match real instrumentation. Never average per-pod p99s to estimate service-wide p99.

## 138. PromQL: Backfill Settled Rate

~~~promql
sum by (outcome) (
  rate(backfill_records_total{
    phase="apply"
  }[5m])
)
~~~

Do not lump every outcome together as migrated writes. `STALE_SKIPPED` may be valid yet makes no target change; `RETRY_PENDING` is not settled.

Maintain a distinct counter or explicit outcome filter for **successful durable disposition rate**.

## 139. PromQL: CDC Age Lag

~~~promql
max by (pipeline) (
  backfill_cdc_oldest_age_seconds
)
~~~

Use `max` so stuck partitions are never masked. Also alert when **retention margin** shrinks too far, not just on high record counts.

## 140. PromQL: Counting Throttling Events

~~~promql
sum by (sourceOrTarget,reason) (
  rate(backfill_throttle_total[5m])
)
~~~

Correlate throttles with production p99 and target capacity. Intentional controller waits differ from managed-service throttle rejections; separate them in labels.

## 141. Success Is More Than Completion Rate

Under overload, a job can inflate `processed records/s` by skipping errors. Dashboards must show:

- Records read.
- Records transformed.
- Records durably applied.
- Records confirmed already up-to-date.
- Records skipped legitimately.
- Records quarantined/failed.
- Unknown outcomes.
- Remaining coverage ranges.

"Throughput 100,000/s" without an outcome breakdown is useless for cutover decisions.

## 142. SLO Guardrails and Canaries

A staged rollout:

~~~text
Canary range: 0.1% data
Measure 30 min under representative load
Then: 1%, 5%, 25%, 100% of allowed backfill budget
```

Percentages are **illustrative**, not standard. A 0.1% random sample can miss large tenants or hot partitions, so use stratified ranges and dedicated tests on worst-case cohorts.

## 143. Stop Thresholds

Pause the job if:

- Production p99 breaches critical SLOs per policy.
- Error budget burns too fast.
- Source replication lag climbs steadily.
- Target throttling persists.
- CDC retention nears exhaustion.
- Unknown commit outcomes rise.
- Fencing/checkpoint ownership becomes unreliable.
- Serious data correctness mismatches appear.
- Encryption, key, or security policies are violated.

Throttling cures resource overload; **correctness failures require an immediate stop** rather than merely slowing down.

## 144. Controlled Load Experiment

To verify backfill will not break production:

1. Measure baseline live traffic on representative staging or an approved production canary.
2. Record read/write mix, cache hit ratios, p95/p99, CPU/IO, and cost.
3. Start backfill at a very low rate.
4. Step up gradually, holding each step long enough to observe compaction and lag.
5. Track production p99 and goodput.
6. Monitor target writes, retries, and CDC age.
7. Test throttling down/pausing: does the system recover cleanly?
8. Select a sustainable rate with ample headroom.
9. Test shard failure and target throttling.
10. Document config, version, and rollback gates.

Never inject faults in production without explicit authorization and an active kill switch.

## 145. Open-Loop vs. Closed-Loop Tests

**Closed-loop** load generators send the next request only after the previous response finishes, so when the system slows down, offered load drops—masking saturation.

**Open-loop** generators emit on a fixed arrival schedule, exposing queue growth under saturation while requiring checks against client backlog and **coordinated omission**.

When measuring backfill impact, verify whether tests maintained **real offered RPS** rather than dropping load silently and falsely declaring the API healthy.

## 146. Cold Caches and Compaction Debt

A tiny canary may stay entirely inside warm cache. Five hours later, sequential scanning churns caches and builds compaction debt, degrading p99.

Test across:

- Cold caches.
- Warm production caches.
- Long soak runs.
- Index builds.
- Secondary catch-up.
- Post-pause recovery.
- Repeated retry bursts.
- Target near storage/capacity watermarks.

Never pick steady-state speeds from the first 10 minutes while ignoring background maintenance.

## 147. Incident Scenario: Healthy Source, Slow Target

Symptoms:

~~~text
Source scan 10,000 items/s
Target applies 2,000 items/s
Worker queue grows
CDC lag increases
```

Actions:

- Throttle source reads down near the sustainable apply rate.
- Prioritize live CDC over historical scans.
- Optimize target key distributions and indexes.
- Inspect throttling, I/O, and compaction.
- Never scale workers endlessly.
- Monitor oldest queue age and retention.

Scanning the source faster cannot **make the target faster**.

## 148. Incident Scenario: Production p99 Spikes

Symptoms:

~~~text
Checkout p99: 120ms -> 700ms
Database CPU: 55% -> 95%
Backfill scan started 5 minutes earlier
```

Actions:

1. Pause/throttle backfill per guardrails.
2. Verify whether p99/CPU/IO recover.
3. Isolate source reads, write amplification, and index/cache evictions.
4. Check for full scans or secondary spills from new queries.
5. Restart at a lower rate once stable and approved.
6. Record the incident and updated limits.

This is a **correlation hypothesis**; do not overlook concurrent traffic spikes or unrelated deploys.

## 149. Incident Scenario: Checkpoint Written Too Early

~~~text
Worker reads page P.
Worker checkpoints P as done.
Only half the page reaches target.
Worker crashes.
Resume starts after P.
```

Consequence: **missing records**. Fix ordering to checkpoint-after-durable-disposition and run **reconciliation/replay** over potentially skipped ranges—never just restart with the stale cursor.

## 150. Incident Scenario: CDC Token Expired

Backfill finishes after 30 hours, the stream retains 24 hours, and the consumer fell behind retention.

You cannot claim zero gaps once the token is gone. Actions:

- Halt cutover.
- Inventory affected time windows and partitions.
- Rebuild/reconcile from a fresh snapshot or alternate event history.
- Redesign capacity and retention margins.
- Re-verify full coverage.

"Consumer lag 0 after offset reset" **does not recover lost events**.

## 151. Incident Scenario: Tombstone Purged Too Early

A deleted item at version 50 has a tombstone. TTL cleans up the tombstone while a backfill for version 49 is still pending.

Backfill can resurrect version 49 because the target no longer holds a record/version to block it.

Fixes:

- Retain tombstones beyond the full replay horizon.
- Add generation/epoch IDs to block identity reuse.
- Quarantine stale mutations if history expired.
- Reconcile target orphan keys.
- Never let TTL cleanup erase ordering history prematurely.

## 152. Incident Scenario: Background Job Triggers New Business Events

Backfill writes 10 million orders into target; a consumer sees 10 million `OrderCreated` events and sends emails.

Root cause: failing to separate **state reconstruction** from **business commands**.

Solutions:

- Event contracts distinguish `BACKFILL_REPRESENTATION` from domain events.
- Downstream deduplication via stable operation IDs.
- Controlled migration mode suppressing external side effects.
- Never emit customer notifications from import paths.
- Test the full event chain in staging.

## 153. Incident Scenario: Partial Target Writes

DynamoDB `BatchWriteItem` returns `UnprocessedItems`, yet the worker checkpoints the entire page.

Consequence: missing items. Retry unprocessed items with bounded backoff, durable dispositions, idempotency, and post-success checkpoints.

If `sourceVersion` conditions are required, **never switch to unconditional `BatchWriteItem` merely for speed**.

## 154. Incident Scenario: Schema Changed Mid-Run

Worker v1 writes target schema 2, then worker v2 deploys and writes schema 3. Validation detects mixed-format records.

Fixes:

- Stop and version-pin the run.
- Build a mixed-format upgrade/backfill plan.
- Tie checkpoints to transformer versions.
- Deploy versioned decoders.
- Re-run affected ranges if necessary.
- Never unconditionally rewrite target records after live writes reach newer versions.

## 155. Incident Scenario: Source Key Changed

Record `tenantA#U1` moves to `tenantB#U1`, yet the historical scan copied the old key and CDC created only the new key.

Ensure event contracts represent **delete old + create new** or a move mapping. Prevent users from seeing duplicate or cross-tenant data after cutover.

Tenant migration is an **authorization/data isolation boundary**, not just a key rename.

---

## 156. Pre-Backfill Runbook

~~~text
PREPARE
  Define source of truth, target and correctness invariants.
  Document schema/key mapping and transformer version.
  Define snapshot/CDC overlap boundary and no-gap proof.
  Capture live traffic and backend SLO baseline.
  Record index/replication/consistency configuration.
  Estimate data volumes, RCU/WCU/IO and cost.
  Configure concurrency, rate, queue and retry budgets.
  Set per-shard/tenant limits and CDC retention alerts.
  Prepare durable checkpoints and failure quarantine.
  Verify idempotent target apply and tombstones.
  Test crash, pause, retry and malformed records.
  Ensure pause/kill switch and rollback operators.
  Obtain required approvals and change window.

START
  Enable change capture with persistent checkpoint.
  Start small canary ranges.
  Observe production p99/CPU/IO and target capacity.
  Increase only within validated headroom.
~~~

Never start a table-wide scan without a stop mechanism and measured live traffic baselines.

## 157. Runbook When Production Breaches SLOs

~~~text
TRIGGER
  Production p99/error rate crosses backfill guardrail.

IMMEDIATE
  Pause new historical scan / target writes as designed.
  Preserve durable checkpoints, CDC capture and event logs.
  Identify affected shards, collection, operation classes.
  Check source CPU/IO/cache and target throttle/compaction.
  Check CDC oldest event age and retention margin.

RECOVER
  Restore production headroom; reduce background load.
  Verify in-flight/unknown outcomes.
  Reconcile any partial page and stale writes.
  Restart at lower bounded rate if approved.
  Observe steady-state and gradual rate increase.

CLOSE
  Record root cause, safe rate, changes and evidence.
  Update guardrails, alerts and runbook.
~~~

Never keep importing just to hit a migration deadline when availability or correctness is severely degraded.

## 158. Runbook When Backfill Corrupts Data

~~~text
TRIGGER
  Missing record, stale overwrite, delete resurrection,
  version conflict, schema mismatch or cross-tenant leak.

CONTAIN
  Stop affected range / target writes and cutover.
  Preserve source truth, checkpoints and change logs.
  Stop downstream effects caused by imported records.
  Revoke unsafe read routing if necessary.

DIAGNOSE
  Compare authoritative source version and target version.
  Check snapshot/CDC boundary, missing events and ordering.
  Check tombstone retention and source ID generation.
  Examine transform version, concurrency and checkpoint.
  Identify affected tenants/ranges.

REPAIR
  Rebuild/replay affected scope from trusted source.
  Use conditional/idempotent apply, not blind overwrite.
  Re-run reconciliation and business invariant checks.
  Verify no event gaps or side effects remain.

RESUME
  Resume only after correction and signoff.
  Record rollback/cutover decision.
~~~

A mismatch may indicate a privacy/authorization breach—not just a count discrepancy.

---

## 159. Exercise A — Scan Duration Estimate

100 million records, sustained **durable processing** rate of 2,000 records/s.

**Question:** Minimum idealized time under this model?

**Solution Outline:** $100\,000\,000/2000 = 50\,000$ seconds, roughly 13.9 hours—excluding pauses, catch-up, retries, and verification.

## 160. Exercise B — Resource Budget

Source handles 10,000 read units/s within SLO; production currently consumes 9,700 units/s, with a 200 units/s reserve.

**Question:** Preliminary maximum budget for backfill?

**Solution Outline:** $10\,000 - 9\,700 - 200 = 100$ units/s, not 2,000 units/s just because a static quota looked fine off-peak.

## 161. Exercise C — Multi-Pod Concurrency

12 worker pods, each allowing up to 16 in-flight target requests.

**Question:** Global maximum from local limits?

**Solution Outline:** 192 in-flight requests, excluding other traffic and retries. Monitor total concurrency during autoscaling.

## 162. Exercise D — Historical Overwrite

Backfill reads Order v7 `PENDING`; CDC already applied v8 `PAID`.

**Question:** What must the target do upon receiving backfill v7?

**Solution Outline:** Skip via atomic version guard rather than overwriting v8. Delta events require additional contiguous-sequence logic.

## 163. Exercise E — Non-Atomic Version Guard

Two workers both read target v5; one writes v8 and then the other writes v7.

**Question:** What failure occurs if version checks happen in Java followed by unconditional `save`?

**Solution Outline:** Lost update / stale overwrite. Enforce conditional mutations at the target.

## 164. Exercise F — Delete Resurrection

CDC applies tombstone v10 and immediately hard-deletes the target record; backfill v9 arrives later.

**Question:** What is the risk?

**Solution Outline:** v9 recreates the deleted record because no tombstone/version remains to fence it. Retain deletion versions across the replay horizon.

## 165. Exercise G — Resetting TTL

A source session expires in 15 minutes. Target backfill writes a fresh 1-hour TTL.

**Question:** Is this right?

**Solution Outline:** No, if the contract preserves original absolute expiry. Retain `expiresAt` and convert units properly.

## 166. Exercise H — `skip` Pagination

A MongoDB scan runs `skip(5_000_000)` on a collection taking inserts/deletes.

**Question:** What are the issues?

**Solution Outline:** Deep offsets burn work, concurrent mutations cause duplicates/omissions, and there is no snapshot guarantee. Use stable keyset/range scans + CDC.

## 167. Exercise I — Stable Keyset Is Not Enough

A new item is inserted with a key **smaller than** the last scanned key.

**Question:** Will the keyset scan see it automatically?

**Solution Outline:** Not reliably; pair with overlapping CDC or another gapless snapshot boundary.

## 168. Exercise J — Checkpoint Before Target Write

A worker saves the cursor past page P before writing to target, then crashes 30% into the batch.

**Question:** What happens?

**Solution Outline:** Resuming skips 70% of P. Checkpoint only after durable dispositions, and ensure idempotent replay.

## 169. Exercise K — Partial Batch

Batch of 100 items: 60 applied, 20 `UnprocessedItems`, 20 condition-skipped for newer versions.

**Question:** Can the page be checkpointed yet?

**Solution Outline:** No; the 20 unprocessed items must retry/reconcile. Condition-skips count as settled only if policy proves incoming items were stale/duplicates.

## 170. Exercise L — CDC Overlap

Snapshot at 10:00, CDC starts at 10:05.

**Question:** Can you guarantee zero lost writes between 10:00 and 10:05?

**Solution Outline:** Not from this setup; use a synchronized snapshot-log boundary or start capture earlier and replay overlapping events.

## 171. Exercise M — Expired CDC Retention

Stream retains 24 hours; consumer paused for 30 hours.

**Question:** Can you simply resume from the old token?

**Solution Outline:** The token may be invalid and events gone. Rebuild/reconcile/resnapshot per API with a no-gap proof.

## 172. Exercise N — Reordered CDC Deltas

Target holds baseline v10; receives delta v12 then v11.

**Question:** Does "apply higher version only" suffice for deltas?

**Solution Outline:** No. Enforce contiguous sequencing or re-read full state; never drop v11 if v12 depends on it.

## 173. Exercise O — Same Version, Different Payload

Two records share `sourceVersion=8` with differing payloads.

**Question:** Should you simply pick whichever arrived last?

**Solution Outline:** Never automatically; quarantine the divergence and inspect source versions, transformers, and generations.

## 174. Exercise P — Replica Lag

Production primary is healthy, while the secondary used for backfill sees apply lag climb from 1 to 600 seconds.

**Question:** Can you say the source is unaffected?

**Solution Outline:** No. Secondary lag hurts read freshness, failover safety, and retention; throttle/stop and check member health.

## 175. Exercise Q — Cache Pollution

Backfill scans 300 GiB through a 30 GiB cache while the production hot set is 20 GiB.

**Question:** Can read p99 degrade even if CPU is not saturated?

**Solution Outline:** Yes; cache evictions turn hits into disk reads. Monitor page faults, cache hits, and disk I/O.

## 176. Exercise R — Rate and Concurrency

A job is capped at 1,000 requests/s, yet each request takes 10 seconds.

**Question:** Does the rate limit alone cap in-flight work?

**Solution Outline:** No; concurrency can grow to 10,000. Enforce max in-flight caps, bounded queues, and deadlines.

## 177. Exercise S — Hysteresis

A controller pauses when `p99 > 250 ms` and resumes immediately when `p99 <= 250 ms`.

**Question:** What is the risk?

**Solution Outline:** Continuous oscillation/flapping. Require stability across multiple windows plus cooldowns.

## 178. Exercise T — DynamoDB Scan

`ConsistentRead=true` on a multi-page DynamoDB Scan.

**Question:** Does it produce a table-wide point-in-time snapshot?

**Solution Outline:** No. Use PITR exports/boundaries or CDC reconciliation per supported service semantics.

## 179. Exercise U — DynamoDB `Limit`

A filtered Scan returns 10 items yet evaluates thousands of items.

**Question:** Can you estimate capacity from just the 10 returned items?

**Solution Outline:** No. Inspect `ScannedCount`, `ConsumedCapacity`, and item sizes.

## 180. Exercise V — DynamoDB `BatchWriteItem`

Target must reject stale incoming versions; the team adopts `BatchWriteItem` for throughput.

**Question:** Does it support suitable per-item conditions?

**Solution Outline:** `BatchWriteItem` has no per-write conditions; use conditional operations/transactions or an alternative architecture protecting versions.

## 181. Exercise W — MongoDB `updateLookup`

Change Stream emits an update; consumer uses `fullDocument` lookup.

**Question:** Is `fullDocument` guaranteed to reflect the exact state at mutation commit time?

**Solution Outline:** Not by default under concurrent updates; understand lookup semantics and apply version guards.

## 182. Exercise X — Cassandra Timestamps

A backfill writes stale state with a write timestamp newer than live writes.

**Question:** What is the risk?

**Solution Outline:** LWW reconciliation favors the stale backfill. Establish proper write-timestamp policies and authoritative business versions.

## 183. Exercise Y — Cassandra Partition Scans

A scan uses CQL `ALLOW FILTERING` across a multi-billion-row table.

**Question:** Should this be the default?

**Solution Outline:** No. Use token/partition ranges, dedicated connectors/export tools, and proper throttling.

## 184. Exercise Z — Redis `SCAN`

Redis `SCAN` returns the same key twice in one iteration.

**Question:** Is that a script bug?

**Solution Outline:** No; `SCAN` does not guarantee zero duplicates. Sinks must be idempotent, and `SCAN` is not a consistent snapshot.

## 185. Exercise AA — Redis TTL

Source Redis `PTTL` is 20,000 ms; target worker executes `SET EX 3600`.

**Question:** Is the target lifetime correct?

**Solution Outline:** No, if preserving original expiry. Preserve remaining or absolute expiration per contract.

## 186. Exercise AB — Backfill Triggers Duplicate Emails

Target document inserts trigger `OrderCreated`; the job imports 1 million legacy orders.

**Question:** What happens?

**Solution Outline:** Downstream sends duplicate emails/notifications. Separate state rebuilds from new domain events with idempotency and designed side-effect suppression.

## 187. Exercise AC — Full Scan Complete, CDC Lag Growing

Scanner hits 100%, yet target CDC oldest age keeps climbing.

**Question:** Can you cut over?

**Solution Outline:** Not yet; live mutations remain unapplied and retention limits may be approaching.

## 188. Exercise AD — Equal Counts

Source and target both hold 1 million records, yet 100 IDs differ.

**Question:** Is the migration accurate?

**Solution Outline:** No; equal counts do not prove matching key sets or canonical state. Run per-key/range reconciliation.

## 189. Exercise AE — JSON Field Ordering in Hashes

Two JSON objects share identical fields and values in different key orders.

**Question:** Are raw serialized hashes guaranteed to match?

**Solution Outline:** No; apply canonical encoding/normalization before hashing.

## 190. Exercise AF — Renaming Tenant Keys

A user moves from tenant A to B; CDC creates the new target key without deleting the old key.

**Question:** What is the risk?

**Solution Outline:** Duplicate records and cross-tenant data exposure. Implement move semantics deleting the old key with version and authorization checks.

## 191. Exercise AG — Dual-Write Partial Success

API writes source successfully; target times out.

**Question:** Is data guaranteed consistent?

**Solution Outline:** No. Use outbox/retry/reconciliation rather than treating two calls as atomic.

## 192. Exercise AH — Shifting Source Authority

Moving from old DB to new DB, the team shifts writes immediately and plans rollback by pointing the endpoint back to old DB.

**Question:** What is missing?

**Solution Outline:** Old DB does not automatically receive new writes. You need reverse CDC/replay, a consistent dual-write protocol, or proven controlled failback.

## 193. Exercise AI — Shadow Reads

Shadow reading the target adds an extra query per request while the source nears capacity.

**Question:** How do you reduce impact?

**Solution Outline:** Sample/bound asynchronous shadow reads, enforce quotas, isolate failures, and never make user responses wait on shadow reads.

## 194. Exercise AJ — Poison Records

One malformed record retries infinitely and stalls the entire range.

**Question:** Is this right?

**Solution Outline:** No. Quarantine with reason codes and masked metadata, replay after fixing, and advance checkpoints per policy.

## 195. Exercise AK — Worker Generations

Worker A handles range R (generation 5) and pauses; B takes over (generation 6). A wakes up and writes an old checkpoint.

**Question:** What is needed?

**Solution Outline:** Conditional checkpoint updates checked against owner/generation so A cannot regress or skip progress.

## 196. Exercise AL — Migration Schema Versions

A job transitions from schema v2 to v3 mid-run without storing transformer versions in checkpoints.

**Question:** What goes wrong?

**Solution Outline:** You cannot tell which records used which transformer; pin versions/checkpoints and define upcast or re-run plans.

## 197. Exercise AM — Unknown Commits

A target write times out after sending the request.

**Question:** Can you be sure the record was not written?

**Solution Outline:** No. Use idempotency, state queries, or reconciliation before retrying side effects.

## 198. Exercise AN — Production p99 Breaches SLO

After raising backfill from 500 to 5,000 writes/s, checkout p99 breaches SLO.

**Question:** What takes priority?

**Solution Outline:** Pause/throttle immediately per guardrails, inspect resource metrics and retries; never keep high speed merely for a deadline.

## 199. Exercise AO — Target Cannot Catch Up

Source emits 10,000 live mutations/s; target applies at most 8,000/s.

**Question:** Can you simply wait longer for lag to reach 0?

**Solution Outline:** No, if rates stay constant; backlog grows 2,000/s. Increase capacity, reduce per-event work, or plan controlled quiescence.

## 200. Exercise AP — Per-Shard Overload

Cluster CPU averages 40%, yet one partition receives all write traffic and throttles.

**Question:** Is a global rate limit enough?

**Solution Outline:** Unlikely; add per-partition/tenant caps and redesign key distribution.

## 201. Exercise AQ — Target Search Visibility

Bulk indexing returns success, yet search queries do not immediately return the documents.

**Question:** Is that a failed write?

**Solution Outline:** Not necessarily; search engines have refresh/visibility semantics. Measure commit-to-search-visible lag.

## 202. Exercise AR — Cron Backfill Without Checkpoints

A job restarts from scratch after an outage when the target already holds 50% of data.

**Question:** Is re-running safe?

**Solution Outline:** Only if applies are idempotent and version-guarded; missing checkpoints waste time and load—persist durable checkpoints.

---

## 203. Pre-Backfill Checklist

**Data Contracts and Concurrency**

1. Is the source of truth identified?
2. Are target read/write responsibilities defined?
3. Are stable source/target keys defined?
4. Are data classification, tenant isolation, and privacy filters in place?
5. Is the transformer deterministic and versioned?
6. Are business timestamps immutable and migration metadata kept separate?
7. Are `sourceVersion`/generations defined per aggregate?
8. Does the target enforce atomic version guards?
9. Are equal-version differing-payload conflicts handled?
10. Do delete/tombstone versions retain long enough?
11. Are TTLs and absolute expiries preserved?
12. Do schema migrations support both old and new formats?
13. Are moved/renamed keys handled?
14. Are transaction scopes and partial commits verified?
15. Is backfill prevented from triggering external business side effects?

**Snapshots, CDC, and Scans**

16. Does the snapshot provide a genuine consistency boundary?
17. Does CDC start seamlessly from the snapshot without gaps?
18. Does CDC retention cover runtime plus recovery?
19. Are per-partition stream watermarks tracked?
20. Are CDC duplicates and out-of-order deliveries handled?
21. Are full-state, patch, and delta event types distinguished?
22. Are delete/TTL mutations captured in change streams?
23. Is there a recovery path if resume tokens expire?
24. Does the scan use a stable range/paging model?
25. Are deep offset/skip scans avoided?
26. Is it understood that keyset scans miss live inserts behind the cursor?
27. Do ranges guarantee gapless, non-overlapping coverage?
28. Are hot partitions/ranges split?
29. Are durable per-range checkpoints stored?
30. Do checkpoints advance only after durable target dispositions?
31. Is worker ownership/generation fenced?
32. Have crashes right before and right after checkpoints been tested?
33. Are replay dedup and idempotency verified?
34. Is quarantine/replay ready for malformed records?

**Protecting Live Serving Load**

35. Are baseline production p95/p99, error rates, and goodput recorded?
36. Are source CPU, I/O, cache, and replica lag monitored?
37. Are target write latency, throttling, and compaction monitored?
38. Are CDC oldest age and retention margins monitored?
39. Are token/rate limits weighted by work cost?
40. Are max in-flight concurrency and bounded queues enforced?
41. Are per-shard and per-tenant quotas enforced?
42. Are global caps computed across worker autoscaling?
43. Are production, CDC, and historical priorities separated?
44. Is a controlled pause/kill switch available?
45. Are adaptive throttling and hysteresis/cooldowns configured?
46. Do guardrails halt on SLO breaches?
47. Are batch sizes tuned to byte and API limits?
48. Are retries, backoff, and jitter budgeted?
49. Are unknown commits and legitimate version skips classified properly?
50. Are write amplification, index overhead, and replication costs accounted for?
51. Are cache pollution and compaction debt monitored?
52. Are time/cost estimates grounded in sustained successful throughput?
53. Has testing run under peak production-like load?
54. Have you ensured load generators/driver pools do not become bottlenecks?

**Validation, Cutover, and Rollback**

55. Is key-range coverage verification in place?
56. Are normalized value/version digest checks running?
57. Are target-lag diffs separated from same-version diffs?
58. Are tombstone and TTL correctness validated?
59. Is cross-tenant isolation validated?
60. Are all error/quarantine dispositions resolved before cutover?
61. Is the CDC catch-up watermark met across all partitions?
62. Are shadow reads and canary routing load-bounded?
63. Are rollback triggers and operator sign-offs defined?
64. Are old schemas/collections kept through the rollback window?
65. If write authority shifts, is a reverse-sync/failback plan ready?
66. Are user-facing errors monitored post-cutover?
67. Is cleanup/deletion scheduled after the rollback window closes?
68. Are backups and restores verified?
69. Are migration runs, permissions, and data provenance audited?
70. Can operations stop immediately on correctness or security violations?

## 204. Sample Backfill Contract

~~~yaml
migration:
  runId: orders-v2-2026-11
  ownerTeam: DataPlatform
  source:
    engine: MongoDB
    namespace: orders_v1
    authoritative: true
    readConsistency: documented
    snapshot:
      capability: verifyForDeployment
      boundary: recorded
    changeCapture:
      mechanism: ChangeStreamOrOutbox
      checkpointPerPartition: true
      retentionMarginAlert: true
  target:
    engine: DynamoDB
    table: OrdersProjectionV2
    schemaVersion: 2
    sourceVersionAttribute: sourceVersion
    keyMapping: deterministic
    conditionalApply: required
    tombstoneRetention: throughReplayHorizon
  transform:
    version: 3
    deterministic: true
    preserveBusinessTimestamps: true
    preserveExpiry: true
    piiMinimization: required
  execution:
    ranges: explicitAndCheckpointed
    workerOwnershipGeneration: required
    batchSize: tunedFromLoadTest
    maxInflightPerWorker: bounded
    globalRateBudget: configured
    perShardAndTenantLimits: enabled
    pauseOnProductionSloViolation: true
    resumeWithCooldown: true
    retries: boundedWithJitter
    unknownCommit: reconcile
    poisonRecords: durableQuarantine
  correctness:
    noGapBetweenSnapshotAndCdc: required
    noStaleOverwrite: required
    noDeletedRecordResurrection: required
    noCrossTenantLeak: required
    sourceTargetVersionDiff: monitor
    fullCoverageCheck: required
    cdcCatchUpWatermark: required
  productionGuardrails:
    apiP99: existingSlo
    apiErrorRate: existingSlo
    sourceReplicaLag: bounded
    targetThrottling: bounded
    cdcOldestAge: belowRetentionMargin
    criticalIncident: immediatePause
  cutover:
    shadowReads: sampled
    canary: staged
    gateOwner: designated
    readSwitch: afterDataGatesPass
    writeSwitch: separatelyApproved
    rollback:
      oldSchemaRetained: true
      reverseSyncIfNeeded: planned
  evidence:
    - scanRangeCheckpoints
    - applyOutcomeBreakdown
    - cdcPositionPerPartition
    - validationReports
    - productionSloTimeline
    - rollbackDrill
~~~

This is a **requirements YAML**, not an out-of-the-box runnable config for MongoDB, DynamoDB, or Java. Map fields to actual APIs, versions, and operational policies.

## 205. Operational Decision Matrix Template

| Observed Situation | Default Decision to Consider | Post-Action Evidence |
|---|---|---|
| Production p99 spikes after backfill starts | Pause/throttle | p99 and headroom recover |
| Target throttles | Lower target writes + backoff | Throttle rate/queue age drop |
| CDC lag nears retention | Prioritize catch-up, reduce scan | Retention margin grows |
| Stale backfill writes skipped | Record as legitimate outcome | Target version always >= incoming |
| Same-version payload conflict | Quarantine/pause affected scope | Root cause and source truth clear |
| Tombstone resurrection | Halt affected range | Zero stale writes still applying |
| Resume token invalid | New snapshot/reconciliation | Gapless coverage re-proven |
| Shadow diffs exceed threshold | Hold canary ramp | Normalized diffs/vectors pass |
| Cutover fails | Roll back per authority contract | Zero post-cutover writes lost |
| Unknown commits climb | Cap retries, reconcile | Zero duplicate business effects |

This table guides hypothesis selection; actual policies depend on SLOs, criticality, and live incident context.

## 206. End-to-End Example: Orders v1 → Orders v2

Suppose a Java system accepts Orders in MongoDB and needs a DynamoDB read model for lookups by tenant and status.

**Source design:**

~~~text
orders_v1:
  _id
  tenantId
  status
  totalMinorUnits
  sourceVersion
  expiresAt
```

**Target design:**

~~~text
OrdersProjectionV2:
  pk = TENANT#{tenantId}
  sk = ORDER#{orderId}
  status
  totalMinorUnits
  sourceVersion
  isDeleted
```

**Phase 1 — Prepare**

- Java API continues writing to MongoDB.
- Source updates increment `sourceVersion` atomically.
- Outbox/Change Stream configured with replay checkpoints.
- DynamoDB target provisioned with key/index design and least privilege.
- Source/target concurrency caps, p99 guardrails, and tracing enabled.

**Phase 2 — Historical Backfill**

- Partition MongoDB key ranges.
- Read pages projecting required fields.
- Run deterministic transforms.
- Conditional Put/Update target only if incoming version is newer.
- Checkpoint after durable dispositions.
- Throttle when checkout p99 or replica lag degrades.
- Quarantine malformed documents rather than silently dropping them.

**Phase 3 — Catch-Up**

- CDC consumer applies inserts/updates/deletes in version order.
- Write tombstones for deletes.
- Track per-partition applied watermarks.
- Monitor oldest event age and retention margins.

**Phase 4 — Verification**

- Key-range coverage checks.
- Sampled deep diffs at matching source versions.
- Zero cross-tenant key collisions.
- Zero resurrected deleted records.
- Zero unresolved critical quarantines.
- Production SLO headroom intact.

**Phase 5 — Cutover**

- Shadow reads and canary read routing.
- Ramp read traffic in stages as gates pass.
- Source remains write authority unless a dedicated write migration runs.
- Maintain the rollback window and monitor CDC lag.

This is a **reference architecture**. Exact consistency guarantees between MongoDB snapshots and Change Streams depend on supported deployment semantics—never treat two Java-generated timestamps as a guarantee.

## 207. Conclusion

Backfilling inside a **Database NoSQL** cluster serving live traffic is **concurrent data movement paired with load control**.

A trustworthy solution must:

- Define the **source of truth**, target semantics, and data correctness criteria.
- Combine **historical scans** with a **gapless change-capture mechanism** or a controlled write-freeze window.
- Use **stable keys, deterministic transforms, source versions, and atomic conditional applies** so historical writes never overwrite newer state.
- Handle **deletes/tombstones, TTLs, delta events, and generations** rather than copying only active records.
- Enforce **post-commit durable checkpoints**, idempotent retries, quarantine, and recovery for expired cursors/tokens.
- Bound **rate, concurrency, batch sizes, queues, and per-shard/per-tenant load**; throttle against real production and target health.
- Use **production SLOs as hard guardrails**, with pause/kill switches, cooldowns, and clear operator authority.
- Monitor **CDC lag/retention, replica apply lag, compaction, cost, and errors** until backlogs drain durably.
- Verify via **key coverage, normalized state/version diffs, delete checks, and canary shadow reads**, not record counts alone.
- Separate **read cutover** from **write authority transfer** and prepare rollback/reverse-sync plans before retiring legacy paths.

> **Correctness and safety matter more than raw speed. A backfill that finishes early while timing out checkout, dropping mutations, or resurrecting deleted data is a failed migration.**

While operating a backfill, keep answering four questions: **How far has backfill filled? Are live changes keeping up? Is target data verified accurate? And is serving traffic still within SLOs?** Only when all four have clear evidence should you proceed to cut over and retire the old model.
