# Live-Source Migration and Incremental Data Synchronization

An ordering platform uses MongoDB as its primary database and needs to migrate order data to a new cluster without taking the API offline for hours. The database holds hundreds of millions of documents, and users continue creating, updating, and cancelling orders throughout the migration. The operations team starts copying document by document; after six hours, the copy job reports completion. However, an order transitioned from `CREATED` to `PAID` during the copy, another order was deleted, and a new collection had an index added. If the team only compares record counts or flips traffic as soon as the final batch finishes, target data may miss changes, retain deleted records, or return incorrect query results.

This challenge is **live-source migration** (*online/live migration*) with **incremental data synchronization**. The core difficulty does not lie mainly in copying large files: it lies in establishing **a consistent cutover point**, capturing **every change since that point**, applying them **in the right order without duplicate effects**, and promoting the target to authoritative source only once proper evidence is in place.

This lesson belongs to the chapter **Migration and Evolution**, module **Database NoSQL**. We will design snapshot + Change Data Capture (CDC), checkpointed backfill, delete/TTL and version preservation, late-arriving event handling, data reconciliation, shadow reads, cutover, rollback, and engine-specific constraints for MongoDB, DynamoDB, Cassandra, Redis, CouchDB, and search/index stores. Command names and numbers are illustrative; for a real product, always verify the exact version, deployment mode, and API consistency guarantees in use.

> **Principle:** You cannot conclude the target has caught up merely because snapshot/backfill finished. You must prove that **all valid changes up to a verification barrier (barrier/watermark) have been applied and verified**, and then strictly control the single place allowed to accept subsequent writes.

## 1. "Live-Writing Source" Changes the Nature of Migration

Offline migration:

~~~text
Stop writes -> Take snapshot -> Copy -> Verify -> Switch -> Resume writes.
~~~

Online migration:

~~~text
Source continues accepting writes.
  |                |
  +-> Snapshot ----+----> Target backfill.
  |
  +-> CDC/log ----------> Target incremental apply.
                                      |
                                      v
                              Reconciliation.
                                      |
                                      v
                         Controlled source cutover.
~~~

In the online model, users can simultaneously:
- Create new records after the copy job has already scanned past that range.
- Update a record while it is being backfilled.
- Delete a record before or after it is copied.
- Modify multiple records inside a transaction.
- Change TTLs, indexes, or schemas.
- Retry a write after a timeout without knowing whether the commit succeeded.

**The source data keeps evolving, so there is no "finished copy" based solely on the initial scan.**

## 2. Two Frequently Conflicting Goals: Availability and Consistency

Operators want:
- Minimal write downtime.
- Zero lost acknowledged writes.
- Zero duplicate business operations.
- API latency within SLOs.
- Fast migration to minimize parallel operating costs.
- A viable rollback path.

Yet:
- Fast scanning drives I/O, cache pollution, and compaction.
- CDC continuously emits changes while backfill runs.
- An inconsistent snapshot can copy data from different points in time.
- Full data verification takes time.
- Once the target accepts writes, rolling back to the source is no longer a simple DNS flip.

Define **completion criteria grounded in business requirements**, rather than labeling every plan "zero downtime, zero data loss" without mechanisms to prove it.

## 3. Distinguishing Migration Approaches

| Approach | Source Takes Writes During Copy? | Syncing Incremental Delta | Hardest Part |
|---|---|---|---|
| Offline snapshot | No | Unneeded if source is truly frozen | Downtime |
| Snapshot + CDC | Yes | Change stream / log | Fencing, ordering, deletes, replay |
| Backfill + application outbox | Yes | Domain events/outbox | Coverage of every write path |
| Temporary dual-write | Yes | Application writes both stores | Partial failures, conflicts, ordering |
| Source replication / managed migration | Yes per capability | Engine/service mechanism | Compatibility, cutover semantics |
| Rebuild derived index | Yes | Snapshot + stream replay | Lag, mappings, and index cutover |

**Dual-write is not automatically stronger than CDC.** It creates two independent commit outcomes and many cases where one side succeeds while the other fails. If the engine offers suitable streaming or replication, snapshot + CDC usually reduces the number of write paths that must be modified.

## 4. A Single Principle for Designating the Authoritative Source

In most safe plans, initially:

~~~text
Source S: authoritative for all business writes.
Target T: replica/migration destination, accepting no business writes yet.
~~~

The application can shadow-read T for verification, but does not use T as the business commit authority. Once cutover succeeds:

~~~text
Target T: authoritative for new writes.
Source S: read-only/frozen or following a defined rollback protocol.
~~~

If both S and T accept independent writes without conflict-resolution or transaction protocols, they can diverge. **A request ACKed by T does not automatically exist in S** if CDC only runs S → T.

## 5. System Map to Build Before Copying

An inventory should cover:
- Datasets, collections/tables/keyspaces/indexes.
- Record counts, sizes, and hot-key distributions.
- Read/write/update/delete/TTL rates.
- Partition/shard keys, replication, consistency, and durability.
- Client SDKs/drivers and applications accessing the source directly.
- Cron/batch/import/ETL jobs that write directly.
- Backup/PITR and log/CDC retention.
- Workflows using multi-document/partition transactions.
- Triggers, secondary indexes, materialized views, search indexes.
- Cache invalidation, CDC sinks, outbox consumers.
- Security/IAM, TLS, encryption, data residency.
- RPO/RTO targets and SLOs during the migration window.

A source having "no remaining writers" must be proven across **every write path**, not just the main web API.

## 6. Pre-Migration GO/NO-GO Conditions

Key questions:
1. Has a source backup been test-restored?
2. Can CDC start early enough without losing events?
3. Is log retention long enough to cover backfill plus an incident buffer?
4. Does the target have matching schemas, indexes, uniqueness, TTL, and authorization settings?
5. Are application versions compatible with both S and T?
6. Are network, disk, IOPS, partition capacity, and write amplification headroom sufficient?
7. Is there a reconciliation and discrepancy-handling plan?
8. Can the target be isolated from business writes until cutover?
9. Is an owner designated for STOP, rollback/rollforward, and incident response?
10. Can we measure lag, queue depth, failure counts, and last successfully applied cursor?

**Never declare GO merely because migrating 1,000 sample records succeeded** without testing concurrent writes, deletes, network faults, and tail latency.

## 7. Snapshot Consistency Is the Starting Point

If the source supports a consistent snapshot at point $T_0$:

~~~text
T0: Source state has a consistent view.
Snapshot: reflects state at T0 within guaranteed scope.
CDC: provides committed changes after T0.
~~~

When the target applies the snapshot and then all post-$T_0$ events with proper semantics, the target advances to the source state at a newer point.

However, "snapshots at the same timestamp" may not mean a global transactional boundary across shards or datacenters. Verify **at what scope the engine supports consistent snapshots**: a partition, a collection, a database, or an entire cluster.

## 8. CDC: What Is Change Data Capture Really?

CDC tracks source changes after a reference point:
- INSERT/CREATE.
- UPDATE/PATCH.
- REPLACE.
- DELETE.
- Certain DDL/schema/transaction events depending on the product.
- Certain TTL expirations or background deletions depending on the product.

Sources may include:
- Database change streams/oplogs.
- Transaction/commit logs.
- DynamoDB Streams.
- Logical decoding/binlog equivalents.
- Application transactional outboxes.
- Business event logs with sufficient coverage.

**Not every change feed is durable, replayable, or captures all mutation types.** In particular, cache invalidation or keyspace notifications generally cannot substitute for authoritative source CDC without retention and replay guarantees.

## 9. The CDC Start Point Is Critical

Suppose:

~~~text
10:00  Start copying snapshot.
10:01  Order 7 updates its status.
10:30  Backfill reaches order 7 with data read at 10:00.
11:00  Start CDC from 11:00.
~~~

The change at 10:01 **fell into the gap**. It cannot be detected automatically from record counts alone.

Two viable designs depending on the engine:

**A. Snapshot bound to log position:**
- Database creates a consistent snapshot and exposes the corresponding cursor/LSN/token $L_0$.
- Backfill state as of $L_0$.
- Replay changes after $L_0$.

**B. Capture first, then backfill:**
- Start the stream at $L_0$ before scanning data.
- Retain/buffer/replay events throughout backfill.
- Use versioning/ordering or a consistency barrier to resolve overlap.
- Avoid dropping events when stream backlog grows.

**$L_0$ must have a strict contract with the snapshot**; recording two close wall-clock timestamps does not prove zero gaps.

## 10. Migration Diagram with a Change Barrier

~~~mermaid
flowchart LR
    W["Writers"] --> S["Authoritative Source S"]
    S -->|"Consistent state at L0"| SNAP["Snapshot / Backfill"]
    S -->|"Committed changes after L0"| CDC["CDC reader + checkpoint"]
    SNAP --> APPLY["Target apply pipeline"]
    CDC --> APPLY
    APPLY --> T["Target T, not yet accepting business writes"]
    T --> REC["Validation + reconciliation"]
    S --> BAR["Cutover barrier Lc"]
    BAR --> CHECK["All changes through Lc applied?"]
    REC --> CHECK
    CHECK -->|"Yes and safe"| CUT["Switch write ownership"]
    CHECK -->|"No"| WAIT["Remain on S / repair"]
~~~

`L0` and `Lc` are **logical barrier** names, not necessarily integers or timestamps. For example, MongoDB change stream resume tokens are **opaque**; never compare them like linear counters unless the API defines such ordering.

## 11. Backfill: Copying Initial State in Batches

A basic pipeline:

~~~text
Enumerate stable source key ranges or snapshot partitions.
Read a bounded batch.
Transform schema.
Apply to target with safe write semantics.
Persist checkpoint only when batch is durable.
Repeat until all ranges complete.
~~~

Requirements:
- Per-range/partition resume checkpoints.
- Avoid offset pagination on mutating data where it can skip or duplicate rows.
- Prefer stable key ranges, snapshot cursors, or engine-supported scan segmentation.
- Bound batch bytes, concurrency, and QPS.
- Balance hotspots rather than hammering a single target partition.
- Separate read/transform/write/verify metrics.
- Track progress by **bytes and keyspace coverage**, not just record counts.

Copying the first few million hot keys does not represent the entire dataset even if throughput looks high.

## 12. Reading from a Live Source: Avoid Mixed-State Scans

A scan reading documents at staggered times might see:
~~~text
Key A at version 3.
Key B at version 8.
Key C newly created after range C was already scanned.
~~~

That is not a consistent point-in-time snapshot.

If the engine lacks point-in-time snapshots at the required scope:
- Start stream capture early enough.
- Give each document a monotonic source version/commit metadata if feasible.
- Make backfill and CDC idempotent with safe version comparisons.
- Use supplementary scans / anti-entropy reconciliation.
- Apply a short write gate to verify final state before cutover.

Never claim a `scan()` running concurrently with writes is a consistent snapshot on its own.

## 13. Dangerous Race: Snapshot Overwrites Newer Updates

Timeline:

~~~text
T0: Backfill reads product P version=10.
T1: Source updates P -> version=11.
T2: CDC applies P version=11 to target.
T3: Backfill inserts/replaces P version=10 in target.
~~~

If T3 performs an unconditional overwrite, target **regresses to version 10**.

One safeguard when the source provides reliable per-key ordered versions:

~~~text
apply(incoming):
  current = target.version(incoming.key)
  if incoming.version > current:
      target.conditionalWrite(incoming)
  else:
      ignore_as_stale_or_duplicate
~~~

When storage lacks atomic conditional writes, you can **finish backfill before replaying ordered CDC**, or enforce a single writer per key/partition. Never implement non-atomic "read-compare-write in the application" when multiple workers write to the same key.

## 14. Integer Versions and CDC Offsets Are Two Different Concepts

Per-document version:
~~~json
{"_id":"p-7","price":2000,"version":11}
~~~

CDC cursor:
~~~text
opaque-source-resume-token
~~~

Versions tell which record is newer **within an entity** if incremented atomically by the source without resets. Cursors let consumers **resume the stream** from a valid position.

Never assume:
- Cursors are comparable timestamps.
- Versions are global across shards.
- A record with a newer `updatedAt` is always newer under clock skew.
- A later-arriving event was committed later.

Choose ordering primitives per engine contract, avoiding wall-clock substitutes when strict accuracy is needed.

## 15. More Dangerous Race: Deleted Records Resurrected

~~~text
T0: Backfill reads existing account A, version=4.
T1: Source DELETES account A.
T2: CDC DELETE reaches target; target deletes A.
T3: Backfill UPSERTS A version=4.
~~~

Result: deleted data **comes back to life** on target.

When applying CDC concurrently with backfill, store a **tombstone with delete version or a barrier** long enough to reject stale writes:

~~~text
Target key A:
  state = DELETED
  sourceVersion = 5

Backfill UPSERT A version=4:
  reject because 4 <= 5.
~~~

If the source does not attach versions to deletes, you may need backfill to finish before replaying all CDC from a guaranteed fence in exact order, or use another snapshot/cutover/reconciliation strategy. **Purging tombstones too early allows stale backfill writes to resurrect records.**

## 16. DELETE, Soft Delete, TTL, and Physical Purge Differ

| Behavior | Meaning | Target Guarantee Required |
|---|---|---|
| Hard DELETE | Record no longer exists per source semantics | Must not be recreated by backfill |
| Soft delete | Record carries `deleted=true`/status | Preserve state and query filters |
| TTL expiry | Record expires per time/policy | Must not accidentally extend lifetime |
| Physical purge/compaction | Bytes reclaimed from storage | Not equivalent to business delete |
| GDPR/privacy deletion workflow | Delete/restrict per policy | Must not resurrect from backups/CDC |

Not every engine emits CDC events for TTL cleanup the same way as user-initiated DELETEs. Verify **what CDC captures versus what requires separate scanning/reconciliation**.

## 17. TTL: Copy Expiration Time, Never Reset the Clock

Example:
~~~text
Source key created 10:00, TTL 2 hours.
Migrated at 11:30.
~~~

If the target sets `TTL = 2 hours` **from copy time**, the key survives until 13:30 instead of 12:00.

A sound design when business semantics allow:
- Store absolute `expiresAt` in metadata.
- Compute remaining TTL at apply time.
- If already expired, do not create it.
- Account for clock drift and engine TTL semantics.
- Preserve legal erasure policies.

If source data lacks sufficiently accurate expiry metadata, build a fallback protocol rather than assuming source TTL is always exposed via API.

## 18. At-Least-Once Delivery Is the Norm

A CDC relay can:
~~~text
Read event e1.
Apply e1 to target.
Crash before checkpoint.
Restart from previous cursor.
Apply e1 again.
~~~

Consumers need **idempotent effects**. Full-state UPDATEs with version guards replay cleanly:
~~~text
SET status="PAID" IF sourceVersion < 12.
~~~

An increment operation:
~~~text
INCREMENT counter by 1.
~~~

applied twice produces +2. For non-idempotent mutations:
- Use a stable `eventId` and an inbox/dedup table in the same atomic boundary as the effect where possible.
- Or convert events into absolute state values guarded by version.
- Or use an engine-supported transactional stream-to-sink protocol.
- Build reconciliation to detect real discrepancies.

Never claim **exactly-once delivery** solely because a connector has auto-checkpointing.

## 19. Checkpoints: Persist Only After Target Has Durably Accepted Changes

Wrong:
~~~text
Read CDC e42.
Commit cursor=42.
Attempt target write, timeout.
Restart from 43 -> e42 lost.
~~~

Conceptually right:
~~~text
Read e42.
Apply e42 durably to target (or stage durably).
Commit cursor after effect is safe.
~~~

Yet if target commits and the consumer crashes before checkpointing, e42 will be re-read. Hence idempotency is mandatory.

A strong pattern inside a transactional sink:
~~~text
transaction:
  check processedEventId not present
  apply mutation
  insert processedEventId
  update checkpoint (if supported with semantics)
commit
~~~

When target and checkpoint live in separate stores, cross-system atomicity may not exist. Rely on explicit dedup/version checks and documented recovery semantics instead of assuming two writes commit together.

## 20. Idempotency Keys and Event Identities

IDs to distinguish:
- `commandId`: a business intent.
- `eventId`: a committed change.
- `deliveryAttemptId`: each relay send attempt.
- `sourcePosition`: CDC log position.
- `snapshotPartition`: backfill range.
- `targetVersion`: applied version.

If a business command retries after a timeout, it may generate multiple HTTP attempts yet must yield only one business effect per idempotency contract.

If a committed change event is delivered twice, consumers must treat it as **one fact with multiple deliveries**, never incrementing counters twice.

## 21. Per-Key Ordering Differs from Cluster-Wide Ordering

Many NoSQL clusters guarantee ordering only within a narrow scope:
- One document/partition/aggregate.
- One shard or stream shard.
- One transaction log.
- One CDC partition.

Do not assume a global order across shards.

Example:
~~~text
S1: order A -> PAID.
S2: inventory B -> RESERVED.
~~~

Not all backends emit these two events in a single globally meaningful business order. If a workflow needs atomic multi-key invariants, use a transaction boundary or separate reconciliation.

A sink worker can partition by stable aggregate ID to preserve ordering for **the same entity** when source semantics and connectors allow it.

## 22. Multi-Document Transactions and Atomicity

A source transaction might:
~~~text
Decrease inventory.
Create order.
Record payment intent.
Commit.
~~~

If a CDC consumer applies each mutation independently:
~~~text
Target sees order before inventory updates.
~~~

If the target serves requests before full synchronization, a read can observe an inconsistent intermediate state.

Strategies depending on engine and requirements:
- Group changes by source transaction metadata if available and apply atomically on target if supported.
- Serve target reads only behind a barrier where entire transactions have applied.
- Design read models tolerant of eventual consistency and never use them for hard invariants.
- Reconcile by business operation/ledger.
- Keep the source as authority for business constraints until cutover.

**Per-key version guards do not automatically guarantee atomic multi-key transaction semantics.**

## 23. Schema Transformation During Live Migration

A plan may transform document shapes:
~~~json
// Source
{"price": 1250.75, "currency": "VND"}

// Target
{"priceMinorUnits": 125075, "currency": "VND", "schemaVersion": 2}
~~~

This is a hypothetical example; in practice VND typically lacks fractional decimal subunits, so **currency unit conversion rules must come from business rules and currency standards**, not field names.

Requirements:
- Deterministic transformations.
- Handle null/missing/wrong types.
- Zero precision loss on money/timestamps.
- Preserve source version and event ID.
- Include migration schema version.
- Test before/after on sample data.
- Both backfill and CDC share **the exact same transform contract**.
- Define unconvertible error handling: quarantine/dead-letter and cutover policies.

Never transform snapshot data with v1 logic while streaming changes with v2 logic without a compatibility gate.

## 24. "Patch" Events Are Sometimes Insufficient to Rebuild Target Schema

Source:
~~~json
{"customer": {"email":"person@example.com","status":"ACTIVE"}}
~~~

CDC:
~~~text
SET customer.status = "PAUSED"
~~~

The new target schema might merge multiple fields into `customerSummary`. A partial PATCH alone may lack prior context to construct the new document.

You may need:
- Full document after-images where supported and configured.
- Event enrichment reading the source with version guards.
- Recomputing projections from source state per invariants.
- Outbox/domain events carrying sufficient business payload.
- Idempotent reprocessing.

Never blindly "fetch the latest record" without version checks and attach it to an old event: the latest state may no longer correspond to that event.

## 25. Key/ID Mappings Must Be Stable

Translating old keys to new keys:
~~~text
sourceKey = "tenant-7/order-101"
targetKey = hash(tenant) + ":" + orderId
~~~

Requirements:
- Deterministic mapping.
- Collision-free.
- Independent of backfill order.
- Sufficient info to handle legacy DELETE/UPDATE events.
- Stable across retries and process restarts.
- Enforces tenant isolation.
- Watch for hotspots created by new keys.

Generating a fresh random UUID on every event delivery turns one source entity into multiple target records. An immutable mapping table with uniqueness and proper retention can be used instead.

## 26. Relationships and Denormalization

A source may store:
~~~text
orders
orderItems
customers
~~~

The target may embed items and customer summaries into an order document.

While the source keeps accepting writes:
- Items update before/after the order.
- Customer name changes.
- An event arrives after backfill.
- Deleting a customer must affect summaries.
- Two collections have distinct transaction orderings.

Define a **projection contract**, event ordering, rebuild strategy, and consistency window. Without global transactions, design eventual convergence and verify business invariants before cutover.

## 27. Backfill Load Must Be Throttled

Backfill can trigger:
- Increased source disk scans.
- Eviction of hot cache pages.
- Rising read latency.
- Heavy replica lag.
- Target compaction/backpressure.
- Rising network/egress costs.
- CPU starvation on CDC queues.

Limits to monitor:
- Source p95/p99 and error rates.
- Source read IOPS and disk latency.
- Target write latency/throughput.
- Source replication/CDC lag.
- Target compaction/index backlogs.
- Network utilization.
- Queue oldest-item age.
- Migrator CPU/memory.

Never hardcode a fixed backfill QPS and walk away; use rate/concurrency controls that throttle back when SLOs or lag degrade.

## 28. Backlog Rate Determines Catch-Up Feasibility

Let:
- $\lambda$: rate of new events from source (events/s).
- $\mu$: rate of CDC apply to target (events/s).

If $\lambda > \mu$, backlog generally grows. If $\mu > \lambda$, the pipeline can catch up, provided read/replay capacity holds and no logs are lost.

Hypothetical example:
~~~text
Source CDC: 8,000 events/s.
Target apply: 6,000 events/s.
Backlog grows by roughly 2,000 events/s.
~~~

Over one hour:
\[
B_{\text{added}}\approx2{,}000\times3{,}600=7{,}200{,}000\ \text{events}
\]

This is a simple average model. Varying event sizes/shapes, retries, batch effects, and diurnal traffic cause real backlogs to fluctuate. Measure **events, bytes, and the age of the oldest unprocessed event**.

## 29. Log Retention Must Cover Both Backfill and Incidents

Example:
~~~text
CDC history retained for only 24 hours.
Backfill expected to take 20 hours.
If the migrator stalls for 6 hours -> cursor may become stale.
~~~

A design with "barely 24 hours" carries severe risk.

Build a capacity model:
- Worst-case backfill duration.
- Change volume/bytes during that window.
- Outage/retry buffer.
- Peak write rates.
- Log retention per shard/partition.
- Consumer lag and oldest unread cursor.
- Post-backfill CDC catch-up rate.
- Ability to extend retention or add durable staging.
- Resnapshot plan if cursors expire.

If the source already purged logs needed by the consumer, **never jump to `latest` and claim sync is healthy**. Resnapshot/reconcile per protocol.

## 30. Never Judge Lag Solely by "Consumer Lag Seconds"

Metrics might display:
~~~text
consumer lag = 0s
~~~

while:
- The source stopped emitting events because the stream was disabled.
- A shard is no longer subscribed.
- The connector checkpointed erroneously.
- The target is rejecting certain records.
- Events are missing unbeknownst to the consumer.

Also track:
- Source event production/capture rates.
- Last durable source position.
- Per-shard checkpoints.
- Applied event counts and failure counts.
- Snapshot coverage.
- Checksums/anti-entropy results.
- Target `sourceVersion` watermark.
- End-to-end synthetic mutation probes.

**Lag = 0 is meaningful only when the pipeline and telemetry themselves are proven healthy.**

## 31. Checking Snapshot Coverage

Multi-partition backfill:
~~~text
Range A: complete.
Range B: complete.
Range C: pending.
Range D: failed at key K.
~~~

A dashboard saying "99% bytes copied" does not prove the remaining entities are unimportant. Track:
- List of ranges/shards.
- Begin/end keys of each range.
- Snapshot watermark.
- Checkpoint key/page/cursor.
- Applied counts and bucket checksums.
- Status, retry history, error types.
- Owner/attempt ID.

Confirm snapshot completion only when **every inventoried range is processed or has an approved, reconciled exception**.

## 32. Validation Must Compare at the Same Logical Cut

Wrong:
~~~text
Count source at 12:00.
Count target at 12:10.
Source continues taking writes.
Difference of 100,000 records -> conclude copy failed.
~~~

It may simply be natural data growth.

Requirements:
- Freeze/read barrier $L_c$ or consistent snapshots at the same point.
- Ensure CDC applied through the barrier.
- Compare counts/checksums when both reflect the same state.
- Or use per-key versioned reconciliation, excluding actively mutating keys cleanly.
- Repeat across multiple windows to verify eventual convergence.

**Comparing two moving systems at two different times is not an equivalence check.**

## 33. Counting Alone Is Not Enough

Two datasets can both have 1 million documents yet:
- 10,000 documents hold the wrong status.
- Some DELETEs resurrected.
- Monetary values were rounded.
- Tenant IDs were mis-mapped.
- TTLs drifted.
- Unique/index semantics differ.
- Users can access another tenant's data.

Validation needs multiple layers:
1. Record counts by table/collection/partition.
2. Sampled per-key comparisons.
3. Deterministic canonical hashes across buckets.
4. Aggregate business invariants.
5. Referential and denormalized projection checks.
6. Delete/tombstone/TTL behavior.
7. Index, query-plan, and access-control verification.
8. Differential API read tests on equivalent state.

## 34. Canonicalize Data Before Hashing for Reconciliation

Do not hash raw JSON bytes if:
- Field ordering differs.
- `1` and `1.0` are semantically identical to the business.
- Timestamp timezone formatting differs.
- Array ordering may or may not matter.
- Metadata such as `_id` or `migrationVersion` differs.
- The target intentionally evolves schema.

Design:
~~~text
canonicalBusinessState(record):
  select relevant business fields
  normalize types/precision/timezones
  sort object keys
  preserve meaningful array order
  exclude approved derived metadata
  return stable serialization
~~~

Then hash by keys/buckets and inspect mismatches in a controlled manner. Take care not to log plaintext PII in diff reports.

## 35. Bucketed Reconciliation

For large keysets:
~~~text
Bucket = hash(stableLogicalKey) mod N.
Count + hash of normalized records per bucket.
~~~

When a bucket differs:
- Drill down into smaller ranges.
- Compare per-key versions.
- Classify missing, extra, stale, and transform errors.
- Run an idempotent repair job.
- Re-verify after repair.

Bucketed hashes do not prove every record is right unless hashing and canonicalization are well-designed; avoid simple XOR/additive checksums where collision risk is unacceptable. Keyed digests or cryptographic digests over canonical sorted records may be preferable depending on threat model and cost.

## 36. Shadow Reads and Differential Testing

Once the target holds sufficient data:
~~~text
User requests continue returning from source S.
A percentage of requests also reads from target T.
Compare normalized business responses.
Record mismatch counts; never return T's data to users.
~~~

Benefits:
- Validates query compatibility.
- Surfaces missing indexes.
- Measures target latency.
- Catches serialization/projection bugs.

Drawbacks:
- Increases read load.
- State changing between the two reads causes false mismatches.
- Shadow requests must trigger zero side effects.
- Must protect PII, tenant scope, and credentials.

Compare by **version/watermark**, or restrict comparisons to sufficiently stable entities, rather than labeling every transient lag diff a migration bug.

## 37. Canary Reads Differ from Canary Writes

**Canary reads:** A fraction of users read from target while writes still hit source. If target lags, users may see stale data; enable only if the contract permits and fallback exists.

**Canary writes:** One cohort writes to target as its source of truth. Far more complex because:
- Two stores become authoritative for different keys.
- Cross-cohort transactions and conflicts are hard to manage.
- Rollback requires reverse-syncing target → source.
- Requests must route deterministically by tenant/partition.

Never treat canary writes as low-risk like shadow reads.

## 38. Dual-Write: Failure Matrix

A service writing both S and T:
| S | T | Consequence |
|---|---|---|
| Success | Success | Both stores synced for this operation |
| Success | Fail | Source has the change; target lacks it |
| Fail | Success | Target has a change the source rejected |
| Timeout/unknown | Success | Uncertain whether source committed |
| Success | Timeout/unknown | Uncertain whether target committed |

If source remains authoritative:
- ACK business commands based on the source contract.
- Target writes are an async replication/repair obligation.
- Maintain a durable outbox for changes.
- Never let target success advance a workflow when the source fails.

If both must commit atomically, two independent databases **do not become one transaction** via `Promise.all` or consecutive awaits.

## 39. Simplifying Dual-Write with a Transactional Outbox

A source transaction can:
~~~text
UPDATE order in S
INSERT outbox event with stable eventId and version
COMMIT atomically
~~~

A relay reads the outbox and writes to target:
~~~text
Outbox event -> transform -> idempotent target write -> ack.
~~~

Benefits:
- Events are not lost on post-commit app crashes when the outbox shares the atomic boundary.
- Provides stable event IDs.
- Enables retries and backlog tracking.

Limitations:
- Must ensure **every write path** goes through the outbox.
- Transaction boundaries may be limited to one document/partition or unsupported across records depending on engine.
- Events must carry enough data to reconstruct state.
- Relay/consumers remain at-least-once.
- Outbox retention and cleanup must be coordinated.

## 40. Who Else Writes Directly Outside the Application?

Possible writers:
- Data repair scripts.
- Manual DBA updates.
- ETL/batch jobs.
- Scheduled TTL cleanup.
- Imports.
- Background migrations.
- Third-party connectors.
- Other microservices.
- Admin consoles.
- Triggers/stored procedures if supported by the engine.

If using an application outbox while a script writes directly to the database, the target misses those changes.

Before cutover:
1. Inventory all write principals.
2. Block or migrate unauthorized bypass paths.
3. Use storage-layer CDC where broader coverage is required.
4. Audit direct writes and run reconciliation.
5. Enforce detection for source writes after write-freeze.

**Updating the main application cleanly does not guarantee the entire source stopped mutating.**

## 41. Cutover Protocol with a Final Barrier

Model where source S remains authoritative until cutover:

~~~text
1. Preflight: target health, indexes, schema, access, lag, backups.
2. Gate/coordinate new writes into S at a common choke point.
3. Wait for in-flight commands to settle/resolve outcomes.
4. Record final source barrier Lc.
5. Apply CDC completely through Lc, including deletes and transactions.
6. Reconcile data and business invariants up to Lc.
7. Switch write routing/ownership to T.
8. Open writes, canary and ramp traffic.
9. Monitor correctness, p99, errors, lag, and source-write violations.
~~~

This is a conceptual protocol. Some platforms support atomic routing/leadership handoff with near-zero write pauses; others need a **short write gate**. Never claim "zero downtime" when a write freeze is required unless the product contract explicitly defines and measures that pause.

## 42. Cutover Barrier Is More Than "Lag Near Zero"

Final checklist:
- All backfill ranges complete.
- All CDC partitions/shards applied up to watermark $L_c$.
- Zero unresolved error/dead-letter events.
- Every in-flight pre-gate source write has a verified outcome.
- Zero unauthorized direct writers bypassed the gate.
- Target indexes, validators, TTLs, and security match.
- Counts, checksums, and business reconciliation pass.
- Target service is healthy with sufficient capacity.
- Drivers, clients, retries, and idempotency tested.
- Rollback/rollforward decision prepared.

**One stream shard catching up does not mean all other shards have caught up.** Define the barrier at the full scope required for cutover.

## 43. Never Rely on DNS TTL to Switch Write Owners

Applications may:
- Hold old database connections in pools.
- Cache DNS or service discovery entries.
- Have lagging batch/worker deployments.
- Retry requests against old endpoints.
- Maintain direct connections bypassing proxies.

Enforce routing and fencing:
- Block writes on S after cutover.
- Use routing/epoch versions.
- Identify stale clients and timeouts.
- Monitor for write attempts to the old source.
- Rotate/update secrets, permissions, and endpoints.
- Drain in-flight requests cleanly.

If the old source still accepts writes, changing DNS alone cannot prevent diverging writes.

## 44. Fencing Tokens and Epochs

Conceptual pattern:
~~~text
currentWriteEpoch = 8
Source S accepts writes only epoch <= 8 before cutover.
At cutover:
  routing authority advances to epoch 9.
  Source S rejects new business writes.
  Target T accepts epoch 9 writes.
~~~

This assumes real fencing enforcement at the gateway/application/database layer—not just a local variable in one Java instance. If clients can bypass the gate or epochs are not checked atomically, both stores can still take writes.

**Epochs do not replace distributed coordination on their own**; they are a tool inside a write-ownership protocol.

## 45. Read-Path Cutover

Once writes move to T, reads can transition:
- Simultaneously at the barrier if T meets consistency needs.
- By client cohort if routing is sticky.
- With a short shadow fallback if business rules permit.

Do not read from frozen S when users expect read-your-writes from T; results will be stale. If read fallback is enabled, define:
- When fallback is permitted.
- Which source version is trustworthy.
- Which operations must never fall back.
- Whether privacy-deleted records could be exposed.
- Cache invalidation against the new endpoint.

## 46. Post-Cutover "Dual-Run" Phase

A plan may keep S read-only for a period to:
- Compare business metrics.
- Reconcile state at cutover.
- Investigate mismatches.
- Retain forensic recovery options.

However, once T takes new writes:
- S becomes stale without reverse sync.
- You cannot simply point writes back to S on rollback.
- S still requires retention and data-privacy policies.
- Dual-cluster operating costs continue.

Define **S's post-cutover state** explicitly: archived, read-only, reverse-replicated, or scheduled for retirement.

## 47. Pre-Cutover Rollback Is Far Simpler Than Post-Cutover Rollback

**Before cutover:**
- S is still authoritative.
- Backfill/CDC can simply be stopped.
- No writes need to be merged from T back to S if T took no business writes.

**After cutover:**
- T has accepted writes.
- Returning to S requires reverse-syncing T → S mutations or executing a recovery/compensation plan.
- New schemas may not be reversible.
- External side effects already triggered cannot automatically roll back.

Therefore define the **point of no return** and "rollback window." Never call `switch connection string back` a rollback plan once S has missed new writes.

## 48. Is Reverse CDC Actually Feasible?

Reverse sync from T back to S requires:
- Target emits change events with sufficient coverage.
- Schema transforms are reversible or have business mappings.
- Compatible DELETE/TTL semantics.
- Stable source/target identities.
- Idempotency and ordering.
- Handling transaction boundaries.
- Loop prevention if S ↔ T sync bidirectionally.
- Conflict policies if S and T diverged.
- Sufficient log retention and capacity.

Transforming many fields into a summary can lose information and be **irreversible**. In that case, rollback may require a write gate, manual reconciliation, or rolling forward with a fix on T.

## 49. Change Stream Retention and the Rollback Window Are Coupled

If rollback must remain possible post-cutover:
- Reverse CDC must run and be tested.
- S must be able to accept/apply the new schema.
- Old source retention ceases to matter; target retention becomes critical.
- Every post-switch mutation must be reconstructible.
- Parity must be verified before reversing routing.

Never leave S read-only for a week and assume you can point traffic back without losing a week of writes.

## 50. RPO and RTO in Live Migration

**RPO** measures acceptable data loss at recovery/cutover; "zero lost acknowledged writes" requires proper protocols and validation, not merely low lag.

**RTO** includes the time to restore service to contract after failure/cutover, covering app reconnects, cache warm-up, and projection catch-up.

During migration, also measure:
- Write-gate duration.
- Source-to-target CDC lag.
- Time to safe cutover.
- Post-cutover error/p99 spikes.
- Time-to-SLO.
- Rollback execution time and data-loss exposure.

A dashboard showing `copy 100%` answers none of these metrics.

## 51. MongoDB: Change Streams and Resume Tokens

MongoDB provides Change Streams in supported deployments and configurations based on the change log. For incremental sync:
- Confirm replica set/sharded deployment support.
- Persist **opaque resume tokens** durably.
- Check whether cursors/history still exist when consumers pause.
- Handle insert, update, replace, delete, and related system events.
- Choose `updateDescription` or full-document lookup appropriately.
- Understand the difference between the document right after an event and the **latest document at lookup time** under continuous updates.
- Handle collection rename/drop, invalidate events, and resnapshot semantics.
- Verify transaction ordering and cluster-level stream behavior per version.
- Never log raw documents or PII into telemetry.

A `resumeToken` must not be modified or treated as a numeric counter. If resume fails because history rolled off, recover/rebaseline instead of skipping.

## 52. MongoDB: Consumer Skeleton Without Assuming Exactly-Once

Java-like pseudocode:

~~~java
while (running) {
    ChangeEvent e = stream.next(); // from durable resume token
    MigrationMutation m = transform(e);

    // Target apply must be idempotent or version-conditional.
    applyDurablyWithDedupOrVersionGuard(m);

    // Checkpoint cursor only after the effect is safe.
    saveCheckpointSafely(e.resumeToken());

    metrics.recordApplied(e.operationType());
}
~~~

This is a conceptual sketch, not ready-to-run Java SDK code. If `applyDurably...` and `saveCheckpoint...` are not atomic, retries replay events after crashes; apply logic must tolerate duplicates. For DELETEs, use tombstones/ordering. For `fullDocument` lookups, verify version semantics; never assume `latest` equals the commit-time after-image.

## 53. MongoDB: Consistent Snapshot Reads and Sharding

When copying collections or shards:
- Use an engine-supported consistent snapshot/backup mechanism for your version.
- Capture the matching resume point (if the API exposes a valid way to establish it).
- Never assume independent per-shard scans form a cluster-wide snapshot.
- Account for changes during shard chunk migrations and resharding.
- Define target indexes, validators, shard keys, and collations.
- Verify write concerns, read concerns, and read preferences during scans.
- For transactions, ensure consumers do not expose partial business state to read paths.

Managed database migration tools may be used, yet you must verify their **exact coverage and cutover contract**, not merely the "online" label.

## 54. DynamoDB: Streams and Data Retention Limits

DynamoDB Streams emit item changes per `StreamViewType` with service-defined retention and ordering semantics. Note:
- Streams may need to be enabled ahead of backfill.
- Choose keys-only/new/old images based on transform and delete needs.
- Checkpoint per stream shard/sequence semantics.
- Use stable item keys and idempotent applies.
- Streams have finite retention (often shorter than large data copies); verify current limits and outage budgets.
- TTL-driven deletions have API/region/version-specific metadata; never assume all TTL expirations are tagged identically to user deletes.
- Global Tables and replication can originate changes across multiple regions; understand origin/conflict contracts.
- Never treat a scan running alongside writes as a table-wide consistent snapshot unless guaranteed.

If a stream cursor expires before backfill completes, use another capture/staging/snapshot approach or resync.

## 55. DynamoDB: Conditional Updates for Idempotent Apply

A target item may store:
~~~json
{
  "pk": "ORDER#101",
  "status": "PAID",
  "sourceVersion": 12
}
~~~

Idea:
~~~text
SET fields from event version 12
ONLY IF sourceVersion is absent OR sourceVersion < 12
~~~

DynamoDB offers conditional expressions and transactional APIs, yet requires checking capacity, conflicts, and key/attribute type semantics. If the source lacks a monotonic per-item version, never compare a stream sequence from shard A against shard B or a snapshot record to infer total order.

DELETEs require tombstones or sequencing to prevent stale snapshot upserts from recreating items.

## 56. Cassandra: CDC and Logical Data Model

Cassandra offers CDC/commit-log-based capture mechanisms depending on version, configuration, and tooling, but differs from MongoDB Change Streams and DynamoDB Streams in API and operational contracts.

When migrating keyspaces/tables:
- Preserve replication strategies, token/partition layouts, and table schemas.
- Define how writes are collected across all nodes/replicas without double-counting or omissions.
- Handle tombstones, TTLs, and timestamp semantics.
- Account for multiple denormalized rows/tables updated by a single business operation.
- Monitor CDC segment/commit-log retention, disk headroom, and connector failures.
- Never treat `nodetool snapshot` as capturing subsequent updates.
- Avoid overloading clusters with full-table scans; use token ranges and rate limits.
- Reconcile by partition/row business state.

**Cassandra has no single cluster-wide leader emitting globally ordered CDC events** like a single centralized log.

## 57. Cassandra: Timestamps and Last-Write-Wins Are Not a Universal Solution

Storage conflicts may be resolved by engine timestamp logic, yet:
- Clock skew can make older writes win.
- Tombstone timestamps must be handled accurately.
- Business versions do not automatically match storage timestamps.
- Cross-partition ordering is not guaranteed.
- Client-supplied timestamps can cause surprises.

If a migration uses target "last write wins" based on wall-clock arrival time, late-arriving events can overwrite newer state.

Design source-authoritative versions/ordering where needed and preserve **tombstone semantics**; never conflate engine-level LWW with business entity versions.

## 58. Redis: Keyspace Notifications Are Not Durable CDC

In Redis, mechanisms observing key changes or commands do not guarantee durable storage and replay like a database transaction log.

Therefore:
- Never treat keyspace notifications or `MONITOR` as durable incremental sync for authoritative data.
- Distinguish Redis acting purely as cache (rebuildable) from Redis holding authoritative business state requiring exact migration.
- In Redis Cluster, verify hash slots, multi-key commands, failovers, and client redirects.
- Watch absolute TTL expiry, eviction, and memory pressure.
- Use engine-supported replication, persistence, or an application outbox/protocol with coverage where required.
- Verify ACL/TLS, key naming/serialization, and module/script dependencies.
- Measure cache-miss surges if choosing rebuild over copy.

`SCAN` returns keys across iterations rather than a consistent snapshot; concurrent writes alter results.

## 59. CouchDB: `_changes` Feed and Revisions

CouchDB provides a `_changes` feed tracking mutations per database semantics, alongside replication/checkpoints and revision conflicts.

Key considerations:
- Choose an appropriate starting sequence.
- Durable checkpoints and replay.
- Conflicting revisions and winning-revision policies.
- Deletes/tombstones and purge semantics.
- Design documents/views.
- Permission-scoped replication/filters.
- Never treat a sequence token as a global business timestamp or cross-database `sourceVersion`.
- Reconcile conflict states, not merely document counts.

A complete `_changes` feed does not resolve application-level identity mapping or business conflict policies on its own.

## 60. Search and Derived Read Models: Rebuilding Can Be a Great Option

If the target is only a search index or cache:
~~~text
Authoritative NoSQL S -> snapshot -> search index T
                        -> CDC after snapshot -> T
~~~

The target can be eventually consistent, yet:
- Mapping/analyzer versions must match.
- Deletes/TTLs must propagate.
- Index building/replay may exceed RTO.
- Alias cutover must prevent queries from hitting half-built indexes.
- Never write authoritative business mutations directly to the search index.
- Validation must compare normalized business outputs, not internal index documents.

Never conflate "search projection ready" with "transactional source replaced" when their consistency contracts differ.

## 61. Security and Permissions During Data Migration

Migration pipelines typically read broad sensitive data and write to the target:
- Use a dedicated service identity with least privilege.
- Enforce IAM/network allowlists and TLS/encryption.
- Enforce target tenant isolation per policy.
- Never log raw PII in reconciliation mismatches.
- Encrypt checkpoint, outbox, and quarantine files.
- Enforce retention/cleanup on staging and temporary copies.
- Restrict who can trigger backfills or change routing.
- Audit cutover, config changes, source freezes, and target grants.
- Review data residency/region rules before copying.
- Revoke migration privileges once complete.

**A data migration is never an excuse to grant unlimited admin access or bypass privacy safeguards.**

## 62. Target Must Not Be Weaker in Schema or Security

A target holding all records can still fail because of:
- Missing unique constraints.
- Different TTL cleanup behavior.
- Unbuilt critical query indexes.
- Lower read/write consistency.
- Overly broad user roles.
- Broken tenant isolation.
- Misconfigured encryption/KMS/TLS.
- Disabled backup policies.
- Out-of-date downstream CDC consumers.

Pre-cutover gates must verify **schemas, indexes, configs, roles, and backups**, not just `rowCount` and `consumer lag`.

## 63. Sample Migration Manifest

~~~yaml
migration:
  id: "orders-live-migrate-2026-11"
  owner: "data-platform"
  source:
    engine: mongodb
    clusterAlias: orders-source
    authority: true
    snapshotReference: "snapshot-ref-opaque"
    captureFence: "L0-opaque-cursor"
  target:
    engine: mongodb
    clusterAlias: orders-target
    acceptsBusinessWrites: false
    schemaRevision: "schema-v8"
    indexRevision: "index-v12"
  workload:
    estimatedDocuments: 100000000
    writeEventsPerSecond: 8000
    maxAllowedSourceP99Ms: 200
  backfill:
    rangeManifest: "snapshot-ranges-v2"
    batchMaxBytes: 4000000
    parallelWorkers: 8
  incremental:
    transport: "change-stream"
    checkpointStore: "durable-migration-checkpoint"
    applyMode: "idempotent-version-guarded"
    deleteMode: "versioned-tombstone"
  gates:
    requireAllRangesComplete: true
    requireCDCThroughCutoverBarrier: true
    requireNoUnresolvedDeadLetters: true
    requireReconciliation: true
    requireApplicationAndSecurityChecks: true
  rollback:
    beforeCutover: "retain source authority"
    afterCutover: "requires reverse sync or documented recovery"
~~~

This is an **informational schema**, not an executable product config. Never store raw credentials, full customer records, or exploitable key material in manifests.

## 64. Phases and Deliverables

| Phase | Tasks | Exit Evidence |
|---|---|---|
| 0. Plan | Inventory, RPO/RTO, risks, permissions | Signed migration plan |
| 1. Prepare | Target schema/indexes/ACLs, backup/restore | Schema diff, recovery drill |
| 2. Capture | CDC/outbox from valid position | Durable cursor, stream health |
| 3. Backfill | Scan source by ranges | Complete range checkpoints |
| 4. Catch-up | Apply incremental changes | Per-shard watermarks, zero gaps |
| 5. Validate | Counts, hashes, business invariants | Reconciliation report |
| 6. Shadow | API/query equivalence, performance | Mismatch classification, SLO |
| 7. Cutover | Gate writes, final barrier, route switch | Approved GO/NO-GO record |
| 8. Observe | Post-cutover errors, data, security | Stable SLO and consistency |
| 9. Retire | Clean up old source, staging, access | Retention-approved disposal |

Never skip permission, backup, or rollback phases simply because data looks mostly synced.

## 65. Migration Dashboards

| Metric | Question |
|---|---|
| `snapshot_ranges_completed` | Is full range coverage done? |
| `snapshot_bytes_copied` | How much data remains? |
| `backfill_read_qps` | How much load is on the source? |
| `target_apply_qps` | What is the actual target write rate? |
| `cdc_events_captured` | Is capture still running? |
| `cdc_events_applied` | Are effects durable on target? |
| `cdc_oldest_unapplied_age` | How old is the backlog? |
| `cdc_shard_checkpoint` | Which partitions are lagging? |
| `cdc_out_of_order_count` | Are versions arriving out of order? |
| `duplicate_events_skipped` | Are replay/dedup working? |
| `stale_upserts_rejected` | Are snapshot/CDC races blocked? |
| `delete_tombstones_applied` | Are deletes covered? |
| `dead_letter_count` | Are any records unconvertible? |
| `reconciliation_mismatch_count` | Are business states diverging? |
| `source_write_after_gate_count` | Are writers bypassing cutover? |
| `api_error_rate/p99` | Are SLOs breached? |
| `target_compaction_backlog` | Is sink sustaining durable writes? |

Never attach raw `orderId` or `customerId` as metric labels due to cardinality and sensitivity. Use restricted logs/diff stores with short retention for per-key debugging.

## 66. Classify Discrepancies Before Repairing

A mismatch may be:
- **Missing target:** present in source, absent in target.
- **Extra target:** present in target, absent in source; possibly a resurrected delete.
- **Stale version:** target version is lower.
- **Incorrect transform:** equal versions, differing content.
- **TTL difference:** differs due to expiry timing.
- **Out-of-window comparison:** read two states at different points in time.
- **Index/read-model mismatch:** underlying state matches, query output differs.
- **Authorization mismatch:** data present, permissions differ.
- **Unknown/source corruption:** source data itself contains errors.
- **Approved exception:** field intentionally transformed by schema policy.

Never bulk-run "overwrite target with latest source" without confirming whether source is still authoritative and checking per-key versions.

## 67. Runbook: Growing CDC Lag

1. Check source change rate $\lambda$ vs. target apply rate $\mu$.
2. Inspect consumer/exporter queues, retries, and errors.
3. Inspect target CPU/disk/IOPS/compaction/backpressure.
4. Check partition skew and worker saturation.
5. Throttle down backfill load to free capacity for CDC.
6. Increase apply concurrency **only while preserving per-key ordering**.
7. Verify remaining source log retention.
8. Never skip errored events to drive lag to zero.
9. Evaluate scaling the target or fixing transform bottlenecks.
10. If catch-up cannot beat log expiry, STOP, revise strategy, or run a controlled resnapshot.

## 68. Runbook: Snapshot Finished, Yet Target Data Is Wrong

1. Pick a proper barrier/watermark rather than comparing live mutating state arbitrarily.
2. Verify all ranges completed and checkpointed accurately.
3. Verify CDC from $L_0$ to $L_c$ has zero gaps.
4. Classify missing, extra, stale, transform, and TTL errors.
5. Check tombstone handling and backfill races.
6. Verify event idempotency and checkpoint-after-apply.
7. Check for writer bypasses or outbox coverage gaps.
8. Verify schemas, indexes, and serialization.
9. Repair using source versions and atomic conditional applies.
10. Re-reconcile before cutover.

## 69. Runbook: CDC Cursor Expired

1. **Halt cutover** because full stream evidence is broken.
2. Identify affected shards/collections and the lost position.
3. Check whether backups/archived logs can recover the missing segment.
4. If yes, perform verified replay from a suitable durable source.
5. If no, establish a consistent new snapshot/capture fence.
6. Rescan affected ranges or the full dataset per protocol.
7. Reconcile business state and deletes/TTLs.
8. Ensure sufficient retention and capacity for the new pass.
9. Document the incident, root cause, and plan updates.
10. Never force the checkpoint to `latest` and declare success.

## 70. Runbook: Source Still Receiving Writes After Cutover

1. Block unmigrated writers immediately so the two sources stop diverging.
2. Freeze or reroute traffic per official authority.
3. Preserve source/target logs and audit records.
4. Extract operations/versions on S and T occurring after the barrier.
5. Determine each command's outcome and side effects.
6. Create a reconciliation/merge plan with business owners.
7. Never apply blind wall-clock LWW to financial or inventory data.
8. Execute audited, idempotent corrections.
9. Verify end-to-end invariants.
10. Strengthen fencing, access controls, and client rollout processes.

## 71. Runbook: Target Writes Succeed, Yet Authorization Fails

A migration may succeed at the data layer while application reads on target hit `AccessDenied` or read the wrong tenant.

Steps:
- Inspect effective principals, resource policies, DB roles, IAM, and network rules.
- Verify tenant mappings on the target.
- Check KMS key access, TLS/truststores, and secret rotation.
- Diff source-vs.-target permission matrices.
- Run positive and negative authorization tests.
- Never grant global admin merely to push cutover through.
- Revoke temporary migration credentials.
- Classify authorization defects as NO-GO when security contracts are affected.

## 72. Common Misconceptions

| Misconception | Why It Fails | Right Approach |
|---|---|---|
| Copy finished means synced | Writes keep arriving | CDC + barrier |
| Starting CDC after snapshot suffices | Leaves a gap between points | Coordinated fence |
| `updatedAt` determines ordering | Clock skew and simultaneous writes | Source version/order |
| Lag = 0 means no lost events | Connector may miss a shard | Coverage and reconciliation |
| Snapshot overwrite is always safe | Overwrites newer versions | Conditional apply or sequential phases |
| Deletes need no tombstones | Backfill can resurrect records | Versioned deletes/barriers |
| CDC events are always exactly-once | Retries and crashes create duplicates | Idempotent effects |
| Checkpoint before write is faster | Loses events if sink fails | Checkpoint after durable apply |
| Retrying INCREMENT is harmless | Counters double-count | Event dedup/absolute state |
| One stream has cluster-wide total order | Multiple shards/partitions | Proper ordering scope |
| Per-key order suffices for multi-key tx | Exposes intermediate states | Transactions/reconciliation |
| Equal counts mean correctness | Field values/TTLs may differ | Hashes/invariants |
| Compare source/target anytime | Source keeps mutating | Comparable watermark |
| Scan is a consistent snapshot | Concurrent updates skew data | Engine snapshot/capture |
| 2-hour TTL from copy time is fine | Extends data lifetime | Absolute expiry semantics |
| Consumers can stay offline indefinitely | Source log retention is finite | Retention/headroom planning |
| Keyspace notifications are durable CDC | Can drop/lack replay | Reliable source capture |
| Dual-write is atomic | Two independent commits | Outbox/failure matrix |
| Target success equals command success | Source may have failed | Single authority |
| DNS cutover stops old writes | Stale pools/clients persist | Fencing/write gates |
| Post-cutover rollback just flips URL | T already took new writes | Reverse sync/recovery |
| Shadow reads can mutate | Causes side effects | Read-only shadow |
| CDC fixes all schema differences | Transforms can lose data | Deterministic mapping/tests |
| Search rebuild equals DB migration | Read models differ from source | Separate contract |
| No backups needed because CDC exists | Streams do not replace snapshots | Backups + log chain |
| Retries need no event IDs | Duplicate logical effects | Stable IDs |
| Target indexes can build after switch | Breaks p99/uniqueness | Pre-cutover gates |
| Closing main API makes source safe | Direct writers bypass API | Inventory/fencing/audit |
| Technical monitoring alone suffices | Business invariants/tenant leaks | Functional/security validation |
| More workers always runs faster | Hot partitions/order bottlenecks | Bounded parallelism |
| Zero downtime means no coordination | May require brief write gate | Measure and disclose |
| Matching doc counts mean recovery done | Permissions/CDC/projections missing | End-to-end postflight |

## 73. Practice Exercises

### Exercise 1 — Online vs. Offline

Compare offline migration and snapshot + CDC for 100 million documents with continuous write traffic. Detail downtime costs, risks, and required evidence.

### Exercise 2 — CDC Gap

Snapshot starts at 10:00, an order changes status at 10:01, and CDC starts at 11:00. Why is the change missed? Propose two fence-coordination methods.

### Exercise 3 — Consistent Snapshots

A MongoDB scan runs for three hours while writes continue. Why can't it automatically count as a point-in-time snapshot? What API/strategy is needed?

### Exercise 4 — Update Race

Backfill reads version 10, CDC applies version 11, then backfill writes version 10. Design a version-guarded apply or pipeline ordering to prevent regression.

### Exercise 5 — Resurrected Delete

CDC deletes key version 5, then snapshot upserts version 4. Design tombstones and retention duration during migration.

### Exercise 6 — TTL

A key has a 2-hour TTL starting at 10:00 and is copied at 11:30. If the target resets TTL to 2 hours, what goes wrong? Propose an `expiresAt` or remaining-TTL policy.

### Exercise 7 — Duplicate Events

A consumer applies an UPDATE and crashes before checkpointing. How do you ensure retry does not apply the business effect twice?

### Exercise 8 — Counters

CDC event `INCREMENT stockViewCount by 1` is delivered twice. Why can't you simply apply it twice? Design idempotent delta processing.

### Exercise 9 — Out-of-Order Checkpoint

A consumer commits its offset before the target write, which then times out. Identify the data loss and fix the checkpoint/effect protocol.

### Exercise 10 — Multi-Key Transactions

Source commits order + inventory atomically; target applies individual events. When can intermediate state become visible? Propose mitigations.

### Exercise 11 — Event Ordering

Two shards emit events to the same service. Why can't you infer total order from collector arrival time? Define the true ordering scope needed.

### Exercise 12 — Schema Transforms

Convert order documents from nested items to a denormalized summary. Design a shared deterministic transform for snapshot and CDC that handles partial updates.

### Exercise 13 — Key Mapping

Source key is `tenant/order`, target key is a new UUID. How do you keep mappings stable across retries and DELETEs?

### Exercise 14 — Source QPS

Backfill pushes source read p99 from 50 ms to 600 ms. Design SLO-based throttling and metrics to shed load automatically.

### Exercise 15 — Backlog Math

Source emits 8,000 events/s while target applies 6,000/s. Compute backlog growth after one hour and state assumptions.

### Exercise 16 — Log Retention

Stream retains only one day, backfill takes 20 hours, and an incident lasts 6 hours. Explain the NO-GO decision and strategies to protect logs or adjust migration.

### Exercise 17 — Point-in-Time Validation

Source count at 12:00 and target count at 12:10 differ while the source keeps taking writes. Design watermark-based validation.

### Exercise 18 — Checksum Canonicalization

Source JSON field order differs from target, and decimal/timezone representations differ. Write canonicalization rules to compare business state.

### Exercise 19 — Reconciliation

A bucket has 100 missing keys, 50 extra keys, and 20 stale versions. Design a repair flow with source-version guards and re-verification.

### Exercise 20 — Shadow Reads

How do you compare source/target APIs without false mismatches when data mutates between the two reads? State privacy and side-effect constraints.

### Exercise 21 — Dual-Write Failures

Draw the outcome matrix when S and T each experience success/fail/timeout. Pick the authoritative store and explain how to recover missing target changes.

### Exercise 22 — Transactional Outbox

Write pseudocode updating business state and audit/outbox in one atomic unit; describe an idempotent relay and the direct-writer gap.

### Exercise 23 — Source Writer Inventory

An ETL writes directly to Cassandra outside the Java API. Why does an application outbox miss it? Propose coverage safeguards.

### Exercise 24 — Final Cutover Barrier

Write a concise runbook: gate writes → drain in-flight → record $L_c$ → apply all changes → validate → switch routing → reopen writes.

### Exercise 25 — DNS and Stale Clients

A batch job holds a connection pool to S after cutover. How do you detect and block misrouted writes?

### Exercise 26 — Post-Cutover Rollback

Target accepted 100,000 writes over two hours. Why can't you just point DNS back to the source? Design reverse-sync or remediation.

### Exercise 27 — MongoDB Change Streams

Explain resume tokens, `updateDescription`, full-document lookups, and limits under rapid source changes. Why doesn't `lookup latest` equal state at event time?

### Exercise 28 — DynamoDB Streams

Scan a large table with continuous writes and finite Streams retention. Design capture, checkpoints, and safety margins; explain why TTL deletes need semantic checks.

### Exercise 29 — Cassandra CDC

A keyspace has RF=3 and multiple denormalized tables. Explain how to avoid duplicate replica events and preserve tombstones/TTLs.

### Exercise 30 — Redis Keyspace Notifications

Why are Redis `SCAN` + keyspace notifications insufficient to prove accurate migration for an authoritative key-value store? Propose a safer approach.

### Exercise 31 — CouchDB `_changes`

A source has conflict revisions and purges. Design a strategy for checkpoints, deletes/conflicts, and target comparisons.

### Exercise 32 — Target Indexes and Security

Record counts match, yet a unique index is missing and a service account can read across tenants. Why must this be NO-GO? Build a validation matrix.

### Exercise 33 — Failure Drills

Test crashing the migrator after target commit before checkpoint, CDC cursor expiry, target disk full, source failover, direct writer bypass, and TTL expiry. Specify the expected safe behavior for each fault.

### Exercise 34 — End-to-End Migration Design

A system has a Java API, MongoDB orders, Cassandra events, Redis cache, DynamoDB preferences, and a search index. Design:

1. Source of truth and scope per dataset.
2. Snapshot consistency and CDC start fences.
3. Backfill ranges, throttling, and checkpoints.
4. Versioning, ordering, idempotency, tombstones, and TTLs.
5. Schema/index/key mappings.
6. At-least-once apply and log retention.
7. Reconciliation counts/checksums/business invariants.
8. Shadow/canary reads, security, and performance.
9. Final cutover barrier, routing, and fencing.
10. Post-cutover monitoring, rollback/rollforward, and retirement.

### Exercise 35 — Critiquing a Flawed Plan

A team proposes:

~~~text
Run full SELECT/SCAN while source keeps taking writes.
Turn on CDC only after the copy finishes.
Apply INCREMENT directly on every received CDC event.
On DELETE, just delete the key with no tombstone/version.
Switch immediately as soon as CDC lag hits 0.
Compare 9:00 source count with 10:00 target count.
Change only DNS without blocking old writes.
After cutover, if errors occur, point back to the old source.
Skip backups because both source and target exist.
~~~

Identify every flaw and its consequence, then rewrite the protocol with **snapshot/CDC fences, idempotent applies, delete safety, checkpoints, comparable validation, authoritative write ownership, and provable rollback**.

---

**Conclusion:** When migrating NoSQL data while the source continues accepting writes, **snapshot/backfill only establishes the initial state; incremental changes must be captured and replayed completely around a strictly defined fence**. The target must handle **duplicate delivery, backfill-vs.-CDC races, out-of-order updates, DELETEs/tombstones, TTLs, schema transforms, and transaction boundaries**—not merely copy matching record counts. Before cutover, verify that **all ranges completed, all CDC partitions reached the final barrier, discrepancies are reconciled, indexes/permissions/configs match, and SLOs hold**. The source relinquishes authority only once **write gates/fencing and routing block old write paths**; afterward, rollback must account for new target writes rather than merely swapping endpoints. A solid plan uses **durable checkpoints, idempotency, security, lag/retention monitoring, failure drills, and GO/NO-GO runbooks** to minimize downtime while safeguarding data correctness.
