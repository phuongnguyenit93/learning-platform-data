# Recovering Derived Stores via Replay or Rebuild

## 1. Opening Scenario: Elasticsearch Lost Data, MongoDB Is Intact

A Java application has the following architecture:

```text
                  Source of truth (authoritative source)
                             MongoDB Orders
                                   |
                              Change Stream
                                   |
                                   v
                              Kafka topic
                                   |
                  +----------------+----------------+
                  |                                 |
                  v                                 v
          Elasticsearch Search                Analytics Store
                  |
                  v
             Search API
```

One morning, the `orders-search-v7` index is accidentally deleted. The order lookup API returns errors, yet the `Orders` collection in MongoDB is still healthy and confirmed transactions are intact. The operations team must decide:

1. **Restore an Elasticsearch backup** if a suitable snapshot is still usable.
2. **Replay the event log** from Kafka if the log contains sufficient events and remains within retention.
3. **Rebuild** by scanning MongoDB and regenerating all search documents.
4. **Combine snapshot/backfill + tail events** to catch new writes occurring during reconstruction.
5. Temporarily route the API to a source query fallback, degrade features, or report status during recovery.

The challenge is not merely "pushing 20 million documents again." During rebuild, orders continue being created, modified, canceled, or deleted. Deleted data must never come back to life, the same event may be redelivered multiple times, consumers may crash after a successful write but before checkpointing, and the search index must receive traffic only after correctness is verified.

This lesson belongs to the **Backup and Recovery** chapter of **Database No SQL**. Its goal is designing a recovery process for **derived stores via replay or rebuild**, with clear guarantees on data sources, freshness, correctness, availability, repeatability, and traffic cutover.

## 2. What Is a Derived Store?

A **derived store** holds state computed, copied, transformed, or indexed from one or more other data sources. It makes a particular access pattern faster and more convenient, yet normally **is not the final arbiter of business data**.

Examples:

| Derived Store | Authoritative Source | Purpose |
|---|---|---|
| Elasticsearch/OpenSearch index | MongoDB or Cassandra | Full-text/filter/sort/search |
| Redis cache | PostgreSQL/NoSQL source | Fast key reads or session projections |
| Product read model | Orders/Inventory/Price source | Optimize UI queries |
| Application-managed materialized view | Base tables/source events | Serve an alternate access path |
| OLAP/analytics warehouse | Transactional databases + events | Reporting, analytics |
| Vector index | Original content + embedding model | Semantic search |
| Graph projection | Entities/relationships from source | Traversal, recommendations |
| CQRS read side | Write model + domain events | Queries decoupled from write model |
| Denormalized customer summary | Multiple collections/services | Optimize summary views |
| CDC-driven audit projection | Change feed + other sources | Policy-based change investigation |

### 2.1. Not Everything in Redis Is Disposable

If Redis merely caches product catalogs, it can be flushed and rebuilt from source. But if Redis is the **sole store** holding essential sessions, queues, counters, or business state, it cannot simply be treated as a disposable derived store.

### 2.2. Can a Search Index Hold Data Missing from the Source?

For instance, manually curated search enrichments that were never written back to the source. In that case the index holds **non-reconstructible data**. Before deleting or rebuilding, identify what serves as authority for that enrichment.

### 2.3. Dependencies Can Span Multiple Sources

A `ProductSearchDocument` may combine Product, Inventory, Price, Seller, and Category. Accurate recovery must pin versions/temporal snapshots of **all** required sources, not merely copy Product.

## 3. Distinguishing Source of Truth, Log, and Projection

Three layers frequently get conflated:

```text
Authoritative State             Change History              Derived State
-------------------             --------------              -------------
Order DB                       OrderChanged event          OrderSearchIndex
Payment ledger                 PaymentCaptured event       Revenue summary
Inventory DB                   StockAdjusted event         AvailableStockView
```

- **Source of truth:** where the business defines the final valid outcome.
- **Event log/CDC stream:** change history or notification stream, which may or may not be complete depending on retention and event contract.
- **Projection/derived store:** state reconstructed by applying changes or recomputing from sources.

### 3.1. Kafka Does Not Automatically Become the Source of Truth

A Kafka topic can serve as an authoritative event log if the system was built with event sourcing using proper retention, backups, ordering, schemas, and governance. However, a CDC topic with 7-day retention cannot reconstruct three years of full history simply because "Kafka exists."

### 3.2. Projections Also Depend on Transformation Logic

Rebuilding identically requires the mapping code, `schemaVersion`, business rules, enrichment sources, model versions, and index settings. Raw events alone may not reproduce the exact same document.

### 3.3. Never Back-Populate Source from a Projection Without a Plan

A search index may hold lagged, incomplete, tokenized, or field-stripped data; **do not push it backward to overwrite the authoritative source** merely because the source failed, unless doing so follows an explicitly designed and validated recovery procedure.

## 4. "Rebuildable" Is a Hypothesis That Must Be Proven

A derived store is truly rebuildable only when all of these hold:

1. **Complete source:** required current state or event history still exists.
2. **Deterministic logic:** transformation into the projection—including schemas and versions—is known.
3. **Deletion visibility:** deleted, expired, and revoked records are identifiable.
4. **Ordering/versioning:** duplicate or out-of-order updates are handled properly.
5. **Secrets/keys/configs:** access permissions, encryption keys, tokenizers, and embedding models are available.
6. **Resources:** sufficient time, CPU, I/O, network, and capacity exist to rebuild.
7. **Data cut boundary:** snapshot points and concurrent changes during rebuild are accounted for.
8. **Acceptance test:** checks exist to prove the projection is sufficiently accurate.
9. **Cutover plan:** users never read an unready index.

### 4.1. Protect Business Truth First

If the only place recording `lastViewedAt` is Redis cache, that field vanishes on cache flush. To make it rebuildable, turn it into a source event or explicitly accept losing non-critical data per policy.

### 4.2. Do Not Confuse Recomputable with Cheap

A vector index can be recomputed with an embedding model, yet require days of GPU compute and money. Logical rebuildability does not imply an **acceptable RTO**.

### 4.3. Rebuild Code Itself Is a Recovery Dependency

If transform logic lived in deleted code, retired container images, or lost model artifacts, raw source data still cannot guarantee restoring the prior projection.

## 5. Recovery Goals: Correct, Complete, Fresh, and Timely

Recovery has at least four objectives:

| Property | Question |
|---|---|
| Correctness | Does the projection reflect valid business rules and access controls? |
| Completeness | Were any keys, deletes, versions, or tenants dropped? |
| Freshness | How far behind the authoritative source does it lag? |
| Availability/RTO | How long until users regain a valid read path? |

### 5.1. What Does RPO Mean for a Derived Store?

Traditional **RPO (Recovery Point Objective)** measures acceptable data loss at a recovery point. For derived stores, temporary staleness can be tolerated provided **the source loses no data and a catch-up path exists**. Still, a search index used for compliance checks may carry tight freshness requirements.

### 5.2. RTO Is More Than Copying Data

RTO covers incident detection, provisioning new clusters/indexes, loading data, replaying lag, validation, cutover, cache warmup, and post-cutover verification.

### 5.3. Functional Recovery SLOs

Example:

```text
Order source:
  no confirmed writes lost

Order Search:
  restore searchable read path within 60 minutes
  stale results <= 2 minutes after cutover
  deleted orders must not appear
  tenant visibility invariants preserved
```

This is an illustrative policy, not a universal SLO standard.

## 6. Two Core Strategies: Replay and Rebuild

### 6.1. Replay — Replaying Events/Changes

```text
Durable event / CDC log
        |
        v
Read from checkpoint / replay boundary
        |
        v
Projector with schema/version logic
        |
        v
Derived Store
```

Appropriate when the event log retains sufficient history, events contain enough data to reconstruct state, and consumers can apply them idempotently.

### 6.2. Rebuild — Reconstructing from Source State

```text
Authoritative Source
        |
        v
Consistent snapshot / bounded scan
        |
        v
Transform/enrich
        |
        v
Fresh derived index
```

Appropriate when current source state is complete, event logs lack history or expired retention, projection logic changed, or a brand-new index schema is desired.

### 6.3. Hybrid — Snapshot + Tail

```text
Source snapshot --------------> Backfill -----------+
        |                                            |
        +---- Change stream after boundary ---------+--> Catch up
                                                         |
                                                         v
                                                   Verify/cutover
```

This is usually the practical option when the source keeps receiving writes and data volume is large.

## 7. Strategy Selection Table

| Condition | Replay | Rebuild | Hybrid |
|---|---|---|---|
| Log is complete from origin | Very suitable | Possible | Possible |
| Short log retention, store wiped | Usually insufficient | Suitable if source intact | Suitable |
| Only missing 10 minutes of events | Can replay gap | Unnecessary | Scope-dependent |
| Major mapping/index schema change | Must re-transform history | Suitable | Usually suitable |
| Zero-downtime v2 index build | Replay into new index if log intact | Snapshot into new index | Usually suitable |
| Source data lost, full event sourcing intact | Can be primary path | Cannot use lost source | Needs custom design |
| Must honor historical deletes/corrections | Only if events complete | Current source reflects state | Snapshot + tail + reconcile |
| Embedding model changed | Cannot copy old vectors | Recompute | Recompute + tail |
| Derived store is pure cache | Often unneeded | Lazy warmup | Prefill + live updates |
| Huge workload, tight RTO | Replay may be slow | Rebuild may be slow | Prebuilt snapshots + tail |

### 7.1. Do Not Choose Based on Estimated Speed Alone

Replay is faster for 100,000 events; rebuild can be faster if a log holds 10 billion updates over just 1 million live keys. Account for data size, event churn, transformation cost, and available throughput.

### 7.2. Make Correctness a Prerequisite

A "10-minute recovery" that drops `DELETE` operations fails security requirements regardless of raw throughput.

## 8. Rough Recovery Time Estimation

Suppose a derived index has 24 million documents. Source sustains 20,000 docs/s reads, while sink sustains 12,000 docs/s writes after overhead.

Useful throughput is bottlenecked by the slower stage at roughly 12,000 docs/s:

\[
T_{\text{backfill}}\approx
\frac{24,000,000}{12,000}
=2,000\ \text{s}\approx33.3\ \text{minutes}
\]

This is the **ideal backfill time**, excluding API rate limits, document-size variance, index builds, retries, concurrent source mutations, validation, and cutover.

### 8.1. Catch-Up Takes Additional Time

If the source emits 5,000 events/s during the 2,000-second backfill, roughly 10 million events accumulate. If the consumer replays at 15,000 events/s, draining the initial backlog alone would take ~11.1 minutes with zero incoming traffic; while the source keeps generating 5,000/s, net drain rate is only 10,000/s, taking closer to 16.7 minutes under steady assumptions.

### 8.2. Catch-Up Condition

If source produces \(r_{\text{in}}\) events/s and projector drains \(r_{\text{out}}\) events/s:

\[
\frac{dB}{dt}\approx r_{\text{in}}-r_{\text{out}}
\]

Whenever \(r_{\text{out}}\le r_{\text{in}}\) continuously, the backlog cannot reach 0 merely by waiting.

### 8.3. Bytes and Documents Are Different Denominators

12,000 docs/s at 1 KiB per doc differs vastly from 12,000 docs/s at 1 MiB per doc. Track bytes/s, CPU cost, external embedding calls, and DB request units.

## 9. Log Replay Helps Only If the Log Is Actually Complete

Any event log considered for recovery must answer:

- When does the log start?
- What are time, size, and segment retention limits?
- Does compaction or purging remove older records?
- Does the log hold **full state**, **deltas**, or **domain events**?
- Are deletes and TTL expirations captured?
- Are events from before/after schema upgrades readable?
- Is ordering guaranteed per key/partition or globally?
- Are there gaps from connector downtime or source log rollover?
- Are snapshots/checkpoints available to avoid replaying from day zero?
- Are encryption keys, credentials, topic ACLs, and log backups accessible?
- Is there an event ID or source version for deduplication?
- Is sufficient context present to recompute enrichments?

### 9.1. Retention Is Part of the Recovery Plan

For example, DynamoDB Streams has a bounded retention window; never design a multi-day rebuild assuming infinite stream history. Kafka topics also have explicit retention and cleanup policies; record actual settings.

### 9.2. Log Compaction Does Not Mean Complete Event History

A compacted Kafka topic may retain the latest state per key (subject to tombstone/retention rules), useful for certain state reconstructions, yet **does not retain every historical domain event**. Projections requiring total revenue summed per transaction may not be recomputable from latest-state snapshots alone.

### 9.3. CDC Is Not Event Sourcing

CDC usually records **storage mutations**; event sourcing records domain events crafted as meaningful business history. They differ in completeness, ordering, retention, and semantics.

## 10. Event Sourcing vs. CDC: How Rebuild Differs

| Property | Event-Sourced Log | CDC Feed |
|---|---|---|
| Event meaning | Domain action/event | Row/document mutation |
| Authoritative source | Potentially the event store itself | Usually the database |
| Retention | Often audit/replay-driven, though config-dependent | Often bounded by log/oplog/stream |
| Payload | Domain intent or state transition | Before/after/delta/key |
| Replay | Can reconstruct aggregate/projection if events complete | Can recover projections within retention/snapshot |
| Delete | Requires valid event | Delete/tombstone mutation |
| Schema evolution | Event version migration | Source schema/connector converter changes |
| Gap handling | Event log integrity/sequence number | Change feed cursor/retention/checkpoint |

### 10.1. Never Assume CDC Is a Complete Backup

If source data was wiped and CDC keeps only recent changes, CDC cannot recreate untouched records from before the retention window.

### 10.2. Never Assume Event-Sourcing Replay Cannot Lose Data

If the event log was truncated, old schemas fail to decode, or side effects are non-idempotent, replay can still go wrong.

## 11. Full-State Events vs. Delta Mutations

A **full-state** event:

```json
{
  "eventId": "evt-17",
  "entityId": "O100",
  "version": 7,
  "type": "ORDER_UPSERT",
  "after": {
    "status": "PAID",
    "amountMinor": 250000,
    "customerId": "U42"
  }
}
```

A **delta** event:

```json
{
  "eventId": "evt-17",
  "entityId": "O100",
  "version": 7,
  "type": "ORDER_STATUS_CHANGED",
  "status": "PAID"
}
```

### 11.1. Full-State Upsert

With a `sourceVersion` guard, a projector can write the latest document without requiring every intermediate event, provided deletes and multi-source fields are handled.

### 11.2. Deltas Require a Baseline

You cannot apply `+5 availableStock` onto an empty store without knowing the initial value or holding all events from creation. Missing one event corrupts the sum.

### 11.3. `Set` and `Increment` Differ in Idempotency

Applying `set stock=10,version=3` twice can be safe. Applying `increment stock by +10` twice doubles the adjustment. Hence the need for idempotency keys, deduplication, or transactions.

## 12. Versions and Event Identity

A useful event envelope:

```json
{
  "eventId": "01J...opaque",
  "source": "OrderService",
  "aggregateType": "Order",
  "aggregateId": "O100",
  "aggregateVersion": 42,
  "schemaVersion": 3,
  "operation": "UPSERT",
  "occurredAt": "2026-11-14T09:00:00Z",
  "payload": {
    "status": "PAID"
  }
}
```

### 12.1. Distinction Between Event ID and Aggregate Version

- **Event ID:** uniquely identifies an event for deduplication.
- **Aggregate version:** logical ordering of changes on the same entity.
- **Partition offset:** position inside a shard/log partition.
- **Wall-clock timestamp:** helpful for audits, insufficient for total ordering.
- **Projection version:** version of transformer logic/index format.

Never use one field to replace all the others.

### 12.2. Event IDs May Not Exist Natively in CDC

Some change feeds provide resume tokens, sequence numbers, or source transaction metadata. Adapters must construct deterministic dedupe identities rather than generating a fresh random UUID on every read across retries.

### 12.3. Timestamps Are Not Always Monotonic

Clock skew, backfills, delivery delays, and multi-region writes allow older timestamps to arrive after newer ones. Prefer source versions/sequences and verifiable domain conflict rules.

## 13. Ordering: Per Key, Partition, Transaction, and Cluster-Wide

Many streaming systems guarantee ordering **within one partition/shard**—or per entity if all its events route to the same partition—rather than cluster-wide total order.

Example:

```text
Partition 0: O100 v1 -> O100 v2 -> O100 v3
Partition 1: O200 v1 -> O200 v2
```

### 13.1. Partition by Aggregate ID

A commonly useful rule is choosing `aggregateId` as the message key to keep an entity's mutations in order within a partition over time. Topic resizing/resharding, transaction boundaries, and source-specific rules still need evaluation.

### 13.2. Multi-Entity Projections

A `CustomerSummary` combining Orders and Payments from two streams may lack a global total order. Use ID joins, version vectors, event-time watermarks, or reconciliation per required guarantee.

### 13.3. Gap Detection

If `O100 v8` arrives right after `v6`, do not apply `v8` as a continuous delta while `v7` is missing. Buffer within bounds, fetch authoritative state from source, or quarantine/retry.

### 13.4. Do Not Rely on Arrival Order Alone

Networking and consumer rebalances reorder delivery timing; ordering must follow the source contract.

## 14. Idempotency: Duplicate Events Must Not Create Duplicate Data

Consumers typically experience **at-least-once** delivery: after a crash, applied events may be read again. The system must accept replays without corrupting the projection.

### 14.1. Key-and-Version Upsert

```text
apply(event):
  if event.version <= stored.sourceVersion:
      skip
  else:
      replace projection with event state
      set sourceVersion = event.version
```

This rule fits **full-state snapshots** with monotonic versions; do not apply it blindly to deltas when intermediate events are missing.

### 14.2. Dedupe Records

You can persist `processedEventIds` or per-aggregate watermarks. Storing every event ID forever consumes storage; match retention strategy to the replay window and semantics.

### 14.3. Scoped Idempotency

If handling an event both updates a search index **and** sends an email, replay must never resend emails to customers. Recovery projectors should isolate side-effecting actions from pure projections or enforce separate idempotency.

### 14.4. Exactly-Once Claims Must Consider Both Systems

Broker transactions only span a narrow boundary; they do not magically create atomic transactions between Kafka offsets and Elasticsearch/Redis/graph stores. In practice, systems rely on at-least-once delivery + idempotent sinks + post-commit checkpoints.

## 15. Checkpoints: Recording What Has Been Applied Successfully

A consumer maintains a checkpoint/offset:

```text
Read event 100
  |
  v
Transform
  |
  v
Write derived store
  |
  v
Confirm persistence/visibility contract
  |
  v
Commit checkpoint 100
```

### 15.1. Wrong Order Causes Data Loss

```text
Commit checkpoint 100
  |
  v
Crash before sink write
```

Restarting from 101 can **permanently drop** event 100 from the projection.

### 15.2. Write First, Checkpoint Second

```text
Sink write event 100 succeeds
  |
  v
Crash before checkpoint
  |
  v
Replay event 100 again
```

This creates a **duplicate**, which idempotency handles safely. With a properly designed sink, this is generally safer than dropping events.

### 15.3. Checkpointing Does Not Guarantee Search Visibility

Elasticsearch has a refresh/visibility lifecycle; a bulk write ACK does not prove queries see the new version yet. Define checkpoints around sink durability and test query visibility explicitly before cutover.

## 16. When Is Atomic Apply + Checkpoint Needed?

If sink and checkpoint reside inside the **same transactional store**, data and position can commit atomically. When checkpoints live in Kafka while the index lives in Elasticsearch, adding `@Transactional` in Java does not create a cross-system distributed transaction.

### 16.1. Reliable At-Least-Once Pattern

- Read event.
- Validate schema and source version.
- Apply idempotently to sink.
- Wait for ACK per contract.
- Commit/checkpoint source position.
- Retry transient failures.
- Quarantine deterministic data errors.
- Monitor sink lag and duplicate attempts.

### 16.2. Sink Succeeds While ACK Is Lost

The client sees a timeout even though the index persisted the write. Retrying with the same event ID/version and upsert semantics avoids creating duplicates.

### 16.3. Long-Running Batches

If a 1,000-record batch has 10 failures, never commit the checkpoint past failed records when full processing is required without a durable retry ledger. Inspect per-item API outcomes cleanly.

## 17. Deletes, Tombstones, and Resurrected Data

Deletes are where broken rebuilds inflict the worst damage.

Scenario:

```text
T0: snapshot contains User U42
T1: source deletes U42
T2: CDC emits DELETE U42
T3: projector deletes U42 from new index
T4: slow snapshot worker writes old U42 again
```

Without ordering/version protocols, **deleted data comes back to life**.

### 17.1. Tombstones in Projections

One approach stores a tombstone/version marker:

```json
{
  "id": "U42",
  "sourceVersion": 18,
  "deleted": true
}
```

Read paths filter tombstones out. Physical purging after retention must account for old events/snapshots that might still replay.

### 17.2. Snapshot Overtaking Events

When tailing and backfilling concurrently, use **version-gated writes** or apply the tail strictly after backfill under a clean snapshot boundary; never let stale snapshots overwrite newer `DELETE`s.

### 17.3. Delete Events Often Lack Full Payloads

CDC typically sends the delete key and metadata without an `after` document. Projectors must branch on operation type instead of treating `after=null` as a parse error.

### 17.4. Data Removal & Privacy

Privacy/compliance deletions cannot wait for "compaction later" while queries keep exposing the data. Recovery must honor deletion ledgers and retention rules, never recreating erased PII from old backups against policy.

## 18. TTL and Expired Data During Rebuild

TTLs may apply at the source, cache, or derived store. Options differ:

```text
Source expires item at expiresAt
Derived store follows source expiration
```

### 18.1. Do Not Accidentally Reset Expiry

If a record was created at T0 with a 24-hour TTL, rebuilt at T0+23 hours, and assigned a fresh 24-hour TTL from rebuild time, it survives 23 hours longer than source policy allows. When absolute expiration matters, rebuild using source `expiresAt`.

### 18.2. Expired Keys Missing from Snapshots

When rebuilding from current source state, expired items may already be gone. If the event log still contains old creation events, the projector must not recreate them in violation of expiry policy.

### 18.3. Async TTL Deletions

Some databases execute TTL cleanups asynchronously; do not assume a delete event fires at the exact expiration second on every engine/stream. Rely on `expiresAt` plus policy-aware reads or reconciliation.

### 18.4. Search Freshness

An expired item can linger in a search index until its delete/invalidation runs. Where visibility carries security/business impact, enforce expiry/authorization filters at query time alongside a verified cleanup mechanism.

## 19. Replaying After Schema and Projection Logic Changes

Event v1:

```json
{
  "schemaVersion": 1,
  "total": "123.45",
  "currency": "USD"
}
```

Event v3:

```json
{
  "schemaVersion": 3,
  "totalMinor": 12345,
  "currencyCode": "USD"
}
```

### 19.1. Readers Must Support Historical Versions

Any projector replaying history must decode **every event version present in retained logs or snapshots**, not solely the latest version.

### 19.2. Upcasters

Older payloads can be transformed into a common logical model:

```text
Event v1 --upcast--> Canonical Event v3
Event v2 --upcast--> Canonical Event v3
Event v3 ------------> Canonical Event v3
```

Maintain versions, tests, and stable conversion code.

### 19.3. Changed Business Rules

If discount logic changed since last year, replaying old events through today's rules can produce results that differ from history. Decide explicitly whether to **reproduce the old projection** or **recompute with current business semantics**, and document the choice.

### 19.4. External Enrichments

If an old event omitted product name and the projector queries today's Product Service, it fetches the new name. Historical views need as-of data/versions, or must explicitly be declared a **current-state projection**.

## 20. Multi-Source Projections and Non-Atomic Joins

An example search document:

```json
{
  "orderId": "O100",
  "customerName": "Lan",
  "paymentState": "CAPTURED",
  "warehouse": "HCM-1"
}
```

It joins Orders, Customers, Payments, and Warehouses.

### 20.1. Multiple Sources Lack a Shared Snapshot Cut

If Orders snapshots at T0 while Payments snapshots at T1, projections can briefly reflect a state that never existed atomically. Define temporal consistency rules or accept eventual joins paired with reconciliation.

### 20.2. Version Vectors

Documents can store:

```text
orderVersion: 12
paymentVersion: 7
customerVersion: 3
warehouseVersion: 9
projectionVersion: 4
```

This pinpoints which source streams lag; never assume a single timestamp suffices.

### 20.3. Missing Dependencies

If an Order event arrives before the Customer record, the projector can apply bounded pending joins, look up authoritative source state, or write a partial document with status flags per policy—make this explicit during recovery.

### 20.4. Correct Reconstruction Does Not Mean Byte-for-Byte Identical

Search tokenization, field ordering, or internal metadata may differ while business semantics match. Design verification around projection semantics.

## 21. Choosing Recovery Scope: Whole Store or Subset?

Recovery can target multiple granularities:

- An entire search index.
- One tenant.
- One collection/table.
- One Kafka partition.
- One token range/shard.
- One aggregate ID.
- A time window.
- A set of keys with version mismatches.
- A specific materialized view.

### 21.1. Targeted Rebuilds Are Fast With Caveats

If only one tenant is corrupted, rebuilding solely that tenant shrinks RTO. Verify input scope completeness, accurate target queries/ACLs, and zero missed cross-tenant dependencies.

### 21.2. Per-Key Reprojection

For missing search keys, fetching current source state and upserting/deleting by key handles small repairs, though it does not replace full reconciliation when the full error count is unknown.

### 21.3. Time-Range Scans Are Not Always Enough

An indexing bug between T0 and T1 can affect records **deleted afterward**, records with inaccurate `updatedAt`, or late events. Determine scope via authoritative offsets/changelogs rather than `updatedAt` alone when completeness guarantees are absent.

## 22. Recovery Decision Flow by Data Loss Severity

```text
Derived store unhealthy?
          |
          v
Can restore verified backup and replay retained tail?
          |
      yes +--> Restore + catch up + validate
          |
         no
          |
          v
Is full event history available and sufficient?
          |
      yes +--> Replay from origin/checkpoint
          |
         no
          |
          v
Is authoritative current state available?
          |
      yes +--> Snapshot/backfill + tail + reconcile
          |
         no
          |
          v
Escalate authoritative data recovery;
do not invent missing business state
```

### 22.1. Restoring Backups Can Save Time

A verified search-index snapshot needing only 15 minutes of tail replay is typically much faster than a full rebuild, provided formats, versions, and permissions align.

### 22.2. Old Backups May Hold Deleted Records

Restores must **replay deletes** or reconcile with the source before declaring recovery complete. Be especially careful with sensitive data.

### 22.3. Restore Is Not Always Cheaper Than Rebuild

If snapshot/index formats are incompatible with the target cluster version, a fresh rebuild from source is safer than forcing an unsupported restore.

## 23. Event Replay: General Algorithm

```text
Input:
  source stream + persisted checkpoint
  projection transformation version
  target index/bucket/schema

for each source partition:
  load checkpoint and source retention boundary
  verify checkpoint is still recoverable

  while events available:
    read next event batch
    validate event schema / operation
    transform into derived mutation
    apply idempotently to target
    inspect partial failures
    persist checkpoint after successful apply

  report lag, blocked events and verification status
```

### 23.1. Mistake: Committing Offsets Before Handling Errors

If a batch contains failed documents yet the consumer commits the final offset, missing records may never be automatically replayed.

### 23.2. Bound In-Flight Work

Bound batch size, bytes, in-flight operations, retries, queue memory, and deadlines. Replaying billions of events requires backpressure.

### 23.3. Watermarks Differ from Wall Clocks

Durable log positions—partition+offset, resume tokens, or shard sequences—enable exact replay far better than application `updatedAt` timestamps when clocks/ordering lack strict guarantees.

### 23.4. Never Measure "100% Finished" Against a Live Stream

While the source keeps writing, the target chases a moving bar; completion means **lag below threshold with zero gaps**, not permanently zero incoming events.

## 24. Snapshot Rebuilds: Consistency Requirements

A source copy can take several forms:

1. **Consistent point-in-time snapshot:** dataset state at one well-defined logical point.
2. **Paginated scan over live mutating data:** different pages reflect different instants.
3. **Database-created backup/snapshot file:** carries engine-specific metadata and consistency guarantees.
4. **API export:** may transform, tenant-filter, or strip fields.
5. **Full database cursor:** efficient for streaming, yet does not necessarily provide collection-wide snapshot isolation.

### 24.1. Choose Snapshot Consistency Explicitly

Requesting "scan all records" does not guarantee every record reflects the same point in time. Inserts/deletes mid-scan can cause duplicates or skips depending on query/pagination semantics.

### 24.2. Never Rely on Total Count Alone

While the source changes, `count=20M` at T0 and `20M` at T1 do not prove both sets contain the same keys.

### 24.3. Consistency Guarantees Vary by Product

MongoDB, Cassandra, DynamoDB, and managed services offer distinct point-in-time snapshot, transactional read, or export semantics. Pick an **API that actually guarantees** your needed boundary instead of trusting the word "snapshot."

### 24.4. Do Not Hold Huge Read Transactions Blindly

Holding a snapshot read transaction open for hours can pin MVCC versions, bloat logs/storage, and degrade the source. Use native backup/export tools or a version/cursor-aware backfill design.

## 25. Gapless Snapshot + Tail Workflow

Goal: ingest existing data while catching up with live writes.

Any safe pattern must link **snapshot state** cleanly to **where the change stream starts**.

```text
t0: Start durable change capture / record valid stream boundary
     |
     +-------------------+
     |                   |
     v                   v
Take consistent       Persist stream cursor/log position
source snapshot       (for changes during and after snapshot)
     |
     v
Backfill snapshot -> New index, no public traffic
     |
     v
Replay/tail captured changes in correct order
     |
     v
Catch up to near-live source
     |
     v
Verify source/index parity + ACL/deletes
     |
     v
Atomic/controlled cutover of read alias
```

**Critical requirement:** stream cursor and snapshot must form a gap-free handoff. If the source snapshot sits at timestamp/version S, the stream must replay all mutations after S without missing any. Do not simply save "scan start timestamp" as a token unless the engine's API actually honors it.

### 25.1. Capture-Before-Scan Without an Atomic Snapshot+Cursor API

One approach starts durable capture before scanning, buffers all changes across the backfill, then applies changes with version/gap handling. This lowers miss risk, yet **does not turn a non-isolated scan into a consistent snapshot**; you still need race-handling protocols and reconciliation.

### 25.2. Never Let Snapshots Overwrite Applied Tail Events

If a projector applies `DELETE` after T0 and a slow snapshot page subsequently writes `UPSERT`, the record resurrects. Either apply the tail strictly **after** backfill finishes in reliable order, or enforce per-key version/tombstone guards rejecting stale writes.

### 25.3. Boundaries Across Multiple Sources

When a projection reads multiple sources, snapshot cuts and stream cursors differ per source. Track vector checkpoints and join rules rather than inventing one global timestamp unsupported by the sources.

## 26. Watermarks: Tracking Progress Precisely

There are multiple watermarks:

```text
Source latest committed position:  P_source
CDC connector published position:  P_capture
Consumer read position:            P_read
Sink applied position:             P_applied
Sink query-visible position:       P_visible (if tracked)
```

### 26.1. Lag Across Distinct Stages

- Source → capture lag.
- Capture → consumer lag.
- Consumer → sink apply lag.
- Apply → visible lag.
- End-to-end data freshness lag.

### 26.2. Never Take Max Partition Offset as a Global Offset

Partitions do not share a single sequence space. Record a checkpoint map:

```json
{
  "topic": "orders-events",
  "partitions": {
    "0": 125000,
    "1": 99200,
    "2": 130012
  }
}
```

This is just one offset-vector example. Shard splits/merges or topic repartitioning require extra identity/generation metadata.

### 26.3. Application Cutover Watermark

For cutover, record a **cutover barrier**—the source position right after backfill completes—then require every sink partition to reach the barrier and pass correctness checks. Where cross-partition atomic barriers do not exist, state the limitation and enforce a bounded freshness SLO.

### 26.4. Never Equate "Zero Lag" with Valid Data

A consumer could route invalid events to a DLQ and commit offsets; lag drops to 0 while the projection drops records. Track gaps and failed records separately.

## 27. Backfill Should Avoid Arbitrary Offset Pagination

Example:

```text
SELECT ... OFFSET 500000 LIMIT 1000
```

Against a mutating source, deep offsets scan heavily, while inserts/deletes before the current page cause duplicates or skips.

### 27.1. Keyset / Continuation Pagination

Prefer stable keyset pagination or engine-supplied continuation tokens:

```text
after = lastProcessedKey
page = scan(after, pageSize)
persist lastProcessedKey
```

### 27.2. The Key Must Actually Be Stable

Sorting by mutable `updatedAt` lets rows shift between pages; keyset scans remain sound only when ordering/scan consistency satisfies policy. A unique immutable key or source-native cursor is usually safer.

### 27.3. Range Partitioning

For huge datasets, shard work by partition keys, hash ranges, token ranges, or shard exports. Persist worker assignments and range checkpoints so restarts avoid rescanning everything.

### 27.4. Never Drop Deletes

A key deleted mid-scan disappears from the snapshot. Either the tail must carry its `DELETE` or reconciliation must purge it from the target, rather than loading only live records.

### 27.5. Rate Limits

A page size of 1,000 items does not guarantee every page stays under 1 MiB. Bound response bytes, concurrency, and memory buffers.

## 28. Can Snapshot Workers and Tail Workers Run Concurrently?

Yes, with proper coordination. Three common patterns exist.

### 28.1. Pattern A: Backfill First, Tail Second

```text
Capture buffered events from valid boundary
       |
       v
Backfill source snapshot fully
       |
       v
Replay buffered events in source order
       |
       v
Cutover
```

Easy to reason about ordering, though retention/buffering must hold all mutations during backfill and handle snapshot cut boundaries cleanly.

### 28.2. Pattern B: Concurrent with Version Fencing

```text
Backfill row with sourceVersion=20
Tail event with sourceVersion=21
Sink applies only if incomingVersion > currentVersion
```

Can shrink catch-up time, provided the sink supports **atomic compare-and-set/update** or per-key serialization. If `read version -> check -> write` is non-atomic, workers still race.

### 28.3. Pattern C: Per-Key Barrier/Ownership

Each key/range has its own snapshot and tail phase. Workers mark a range backfill complete and hand write ownership over to the stream consumer for that range. Useful for snapshot-streaming protocols, yet complex in coordination and checkpointing.

### 28.4. Never Use Client Timestamps as Versions

If `updatedAt` comes from clients, a newer event can arrive with an older timestamp. Rely on authority-assigned versions or verifiable conflict-resolution policies.

## 29. Building a New Index and Cutting Over via Alias

While an existing search index still serves traffic, avoid dropping and reloading in place whenever a **versioned index** can be built alongside it.

```text
orders-search-v6  <-- public read alias: orders-search
orders-search-v7  <-- backfill, replay, validate (hidden)
```

Once v7 passes checks:

```text
Alias orders-search
    remove v6
    add    v7
```

### 29.1. Atomic Alias Switch

Elasticsearch/OpenSearch supports updating aliases cleanly in one cluster metadata call via supported APIs and preconditions. For other caches/read models, use routing config, feature flags, or app-managed pointers.

### 29.2. Before Cutover

- New index mappings/analyzers verified.
- Source-to-index key/version parity verified.
- Deletes/tombstones confirmed not resurrected.
- Query results/projection ACLs verified.
- CDC tail lag within threshold.
- Cluster capacity sized for production reads.
- Refresh/visibility behavior verified.
- Retries/errors/DLQ free of unresolved critical records.

### 29.3. After Cutover

Retain the old index for a rollback window if policy/PII retention permits, yet **never roll back to an old index if it continued going stale** without reverse sync. Test live queries and measure SLOs immediately after switching.

### 29.4. Do Not Delete the Old Index Too Early

A query-mapping bug spotted 10 minutes later might require reverting the alias—though rolling back is valid only if old data stayed tail-synced or fits freshness/security rules. Serving stale data in breach of security controls is unacceptable.

## 30. Shadow Reads and Result Comparison Before Cutover

Instead of switching users straight to the new index, shadow a slice of reads **in parallel** against both old and new indexes:

```text
Client query
     |
     v
Primary read -> old index -> response
     |
     +--> shadow read -> new index -> compare; no user response
```

### 30.1. What to Compare

- Missing/extra document IDs.
- Status, price, and tenant visibility.
- Sort order and page token validity.
- Search relevance/top-K overlap.
- Query latency and error rates.
- Data version/freshness.

### 30.2. Compare Appropriate Result Semantics

Full-text relevance and ANN vector search can be mildly non-deterministic; choose fitting metrics such as `recall@K`, click/business relevance, and deterministic filter/invariant parity.

### 30.3. Shadow Traffic Adds Load

Do not shadow 100% of production QPS onto an under-provisioned target. Sample and rate-limit, and never duplicate side-effecting writes.

### 30.4. PII and Authorization

Shadow queries must carry identical tenant/ACL scopes, never log sensitive raw search hits, and avoid granting excessive runner permissions.

## 31. Recovering While the Source Keeps Serving Traffic

A sound recovery plan protects both source and sink:

- Prevent backfill scans from saturating source CPU/disk.
- Use read replicas or snapshot exports when consistency/availability permit.
- Keep ample CDC retention headroom.
- Prioritize foreground user transactions.
- Ramp sink bulk throughput gradually.
- Track lag and backlog drain rate.
- Support pausing/throttling workers if SLOs degrade.
- Never freeze business writes without an approved plan.

### 31.1. Steady-State Catch-Up Condition

If source generates 10k events/s and sink sustains 11k/s, draining a 100-million-event backlog takes a very long time. You may need extra capacity, faster transforms, or a fresh snapshot rather than replaying forever.

### 31.2. Parallelism Must Respect Key Ordering

Adding worker concurrency boosts throughput, yet events for the same key must still serialize or use version guards. Never trade correctness of ordering for speed.

### 31.3. Network and Data-Transfer Costs

Rebuilding 20 TiB cross-region can get costly and saturate WAN links. Budget recovery region, topology, and bandwidth upfront.

## 32. Backpressure, Batching, and Partial Failures

Pipeline:

```text
Source scan/stream
        |
        v
Bounded in-memory queue
        |
        v
Transformer / enrichment workers
        |
        v
Batch writer
        |
        v
NoSQL derived sink
```

### 32.1. Bounded Queues

If ingress outpaces the sink, queues must be bounded. When full, slow/pause source readers or spill safely—never let an unbounded `List` grow until OOM.

### 32.2. Batch Sizing

Cap by **both** item count and bytes:

```text
maxItemsPerBatch: 500
maxBytesPerBatch: 4 MiB
maxInFlightBatches: 8
```

Illustrative values. Oversized documents must be handled separately, rejected cleanly, or routed to an appropriate path.

### 32.3. Partial Successes

Many bulk APIs return per-item statuses. Batch HTTP 200 does not guarantee every item succeeded. Commit checkpoints only after critical items succeed or enter a durable retry ledger.

### 32.4. Retry Storms

Raising concurrency while the sink returns 429/503 amplifies failures. Use exponential backoff, jitter, quotas, and retry budgets.

### 32.5. Poison Items

A malformed document violating index mappings will fail permanently. Separate transient infrastructure faults from deterministic schema/data errors so infinite retries do not wedge the whole stream.

## 33. Recovering by Tenant or Partition to Limit Blast Radius

A multi-tenant derived store can phase recovery:

```text
Tenant A -> backfill + tail -> verify -> cutover
Tenant B -> backfill + tail -> verify -> cutover
Tenant C -> backfill + tail -> verify -> cutover
```

### 33.1. Benefits

- Restores service incrementally.
- Avoids spiking load on the source all at once.
- Simplifies per-tenant correctness checks.
- Contains any mapping bug to a smaller scope.

### 33.2. Risks

- A shared index carries cluster-wide mappings/aliases.
- Cross-tenant relationships may exist in data.
- Partition placements shift during rebalances.
- Skewed traffic/data volume across tenants.
- SLA/contract obligations may dictate tenant priority order.

### 33.3. Cutover State Machine

Each tenant tracks state:

```text
NOT_STARTED -> SNAPSHOTTING -> REPLAYING
             -> VALIDATING -> SERVING
             -> FAILED/PAUSED
```

Never route a tenant to the new target until its guardrails pass.

## 34. Recovering Graph Projections

Graph projections can be rebuilt from source entities and relationships:

```text
Users -----> Follow edges
Products --> Similarity edges
Orders ----> PurchasedBy edges
```

### 34.1. Nodes and Edges Have Two-Phase Dependencies

Creating edges before nodes can trigger dangling references or write failures depending on the graph DB. A clean pattern:

1. Create nodes/entities with stable IDs.
2. Create relationships after endpoints exist.
3. Replay edge additions and deletions.
4. Reconcile orphan edges and property versions.

### 34.2. Deletes and Cascades

Deleting a User may require deleting incident edges and derived recommendations, not solely the node. Never recreate erased relationships from stale logs.

### 34.3. Business Correctness

Graph recommendations can be approximate, yet graph ACLs/ownership must be exact. Shadow comparisons should verify connectivity invariants, reachability, and restricted edges.

### 34.4. Version Mapping

If node key formats changed across schema versions, enforce deterministic migration so two nodes never represent the same entity.

## 35. Recovering Vector Indexes and Embeddings

A semantic-search index pipeline typically spans:

```text
Source document
    |
    v
Chunking / normalization
    |
    v
Embedding model
    |
    v
Vector metadata + ANN index
```

### 35.1. More Than Just Restoring Vectors

Reproducing results accurately requires:

- Source content version.
- Chunking algorithm/version.
- Embedding model ID/version.
- Vector dimensions.
- Normalization and distance metric.
- Metadata filters and ACLs.
- ANN index parameters.
- Delete propagation.

### 35.2. Model Drift

A newer embedding model yields different vectors for identical text. For an **exact restore**, preserve model artifacts and preprocessing versions; for **rebuilding with a new model**, treat it as a migration requiring relevance evaluation.

### 35.3. Chunk Identities

Choose deterministic IDs like `(documentId, contentVersion, chunkIndex, modelVersion)` for upserts/dedup. If chunking changes, purge obsolete prior chunks.

### 35.4. Rebuild Cost

GPU/API inference can bottleneck far harder than DB writes. Budget model calls, rate limits, failure retries, data privacy, and RTO upfront.

### 35.5. Retrieval Correctness

Beyond vector counts, verify exact metadata filters, tenant ACLs, `recall@K`, top-K overlap, and latency.

## 36. Recovering Redis Cache

For a **purely derived cache**, recovery options include:

1. Cold-start/lazy repopulation from the authoritative source.
2. Pre-fetching hot keys prior to cutover.
3. Rebuilding cache from a snapshot/source scan.
4. Reapplying invalidation/update events.
5. Running dual namespaces (`cache:v1`/`cache:v2`) during migrations.

### 36.1. No Need to Restore Every Cache Key

Cache is a performance layer; if keys reload cleanly from source and miss-latency RTO fits SLOs, selective warmup is often cheaper than bulk restoration.

### 36.2. Cache Stampedes

An empty cache sends thousands of concurrent misses straight to source for hot keys. Use request coalescing, bounded concurrency, TTL jitter, read-through controls, or hot-key prewarming.

### 36.3. Original TTL

Never give an item about to expire a fresh multi-day lease upon rebuild. Use `expiresAt`/source validity rules.

### 36.4. Cache Invalidation

A snapshot-populated cache must catch up on updates and deletes; otherwise it serves stale values right after cutover.

### 36.5. Never Label Authoritative Redis Data "Cache"

Redis may serve as primary storage for sessions, counters, or queues. Flush/reset only after verifying it holds strictly derived state or policy permits loss.

## 37. Recovering Elasticsearch/OpenSearch Search Indexes

A recovery plan:

```text
Create orders-v8 with mapping/settings
     |
Bulk index authoritative source snapshot
     |
Tail CDC / application events
     |
Refresh / verify
     |
Switch read alias from orders-v7 to orders-v8
     |
Monitor after cutover
```

### 37.1. Version Mappings and Analyzers

A new index may change tokenization, `keyword`/`text` fields, date formats, or vector dimensions. Broken mappings cannot be fixed merely by replaying data.

### 37.2. Stable Document `_id`

Derive deterministic IDs from the authoritative source—such as `tenantId:orderId` if order IDs are not globally unique—so replay never creates duplicates.

### 37.3. Version-Aware Writes

If snapshot and CDC race, use optimistic/external versioning supported by the engine matching source version semantics, or serialize writers per key in the app. Never run non-atomic read-`_source`-version-then-write.

### 37.4. Bulk Retries

Inspect per-item outcomes for mapping conflicts, 429s, and 5xxs. Keep batches bounded, retry only transient failures, and send malformed documents to a dead-letter store for investigation.

### 37.5. Visibility

Search indexes use refresh lifecycles. A bulk ACK does not mean queries see documents yet; verify via target queries after refresh per policy.

### 37.6. Snapshot Restore vs. Reindex

If a verified Elasticsearch snapshot matches target cluster/index compatibility, restoring and tail-replaying is fast. Otherwise, clean source reindexing gives clearer semantics than forcing an incompatible snapshot load.

## 38. Recovering Analytics / Aggregated Read Models

An analytical store does not map 1:1 to source keys. It may hold:

```text
RevenueByDay
OrdersByStatusByRegion
TopProducts
CustomerLifetimeValue
InventoryTrend
```

### 38.1. Computations Are Not Always Idempotent

If a consumer receives `OrderPaid` twice and runs `totalRevenue += amount` twice, revenue doubles. Deduplicate events or recompute from authoritative facts.

### 38.2. Rebuilding from Raw Facts

A robust pattern aggregates from versioned snapshots/facts grouped by dimensions and time windows, then tails events past the barrier.

### 38.3. Retractions and Corrections

Refunds, reversals, and cancellations introduce **negative contributions** or bucket recomputations; replaying only positive increments without corrections skews totals.

### 38.4. Event Time vs. Processing Time

Daily transaction reports must honor business event time and timezones. Aggregating by consumer replay timestamp shifts historical revenue onto today—incorrect.

### 38.5. Reconciliation

Compare totals against ledgers/source queries at matching watermarks, currencies, and regions—checking sums, counts, unique IDs, and refund corrections, not row counts alone.

## 39. Recovering Materialized Views and Denormalized Tables

NoSQL systems frequently denormalize by access pattern, e.g.:

```text
orders_by_id
orders_by_customer
orders_by_status
```

### 39.1. Which Table Is Authoritative?

If `orders_by_id` is authoritative and the others are read models, rebuild the views from it. If tables were written independently without outbox/CDC and one holds unique attributes, full reconstruction from one table may fail.

### 39.2. Native Materialized Views vs. App-Managed Projections

Engine-managed materialized views/secondary indexes behave differently from custom app workers. Follow exact vendor docs for rebuild/drop/recreate procedures and guarantees; never assume dropping a native view is harmless.

### 39.3. Preserving Key/Query Access Paths

Read-model tables depend on partition/sort keys matched to queries. Restoring the right records under broken keys ruins performance and cost.

### 39.4. Post-Snapshot Source Updates

Every denormalized table must track fresh source mutations, or it immediately goes stale after rebuild. Wire up CDC/outbox streams or verified parallel updates with reconciliation.

## 40. MongoDB Change Streams and Index Recovery

MongoDB Change Streams can update derived read models/search indexes subject to deployment topology, resume tokens, oplog retention, and API version.

### 40.1. Resume Tokens

Consumers typically persist resume tokens after successful sink writes and use them upon restart while still within retention.

### 40.2. Oplog Retention

Change Streams do not store infinite history. If a rebuild outlasts oplog retention, tokens expire and become unresumable; detect this and fall back to fresh snapshot + reconcile.

### 40.3. Full Documents vs. Update Deltas

Change events may carry only update descriptions/deltas, or `fullDocument` lookups with specific consistency semantics depending on options. Do not assume `fullDocument` lookup reflects an exact snapshot frozen at event time in all scenarios.

### 40.4. Snapshot Handoff

Coordinating a point-in-time snapshot with a change stream start boundary requires documented MongoDB-version mechanisms. Never save an arbitrary client timestamp and assume full coverage.

### 40.5. Deletes

Delete events require document keys to purge search entries. Where index IDs encode tenant scopes, align index ID generation with source delete metadata.

### 40.6. Sharded Sources

Streams merge events from multiple shards; ordering and resume logic must follow official driver/server API semantics rather than assuming a single integer global offset.

## 41. DynamoDB Streams and Recovering GSIs/External Read Models

DynamoDB Streams exposes an item-level change feed useful for search, cache, and analytics updates, subject to retention limits and view types.

### 41.1. View Types

Depending on stream config, records contain keys only, new image, old image, or both. When projectors need full state yet the stream emits keys/deltas, query the source or pair with compatible snapshots.

### 41.2. Short Retention

DynamoDB Streams retain records for a bounded window (commonly 24 hours per service spec). Never rely solely on Streams for multi-day recovery; combine exports/snapshots/PITR or durable external logs.

### 41.3. Shard Sequences

Checkpoint per shard with lineage tracking; cross-shard sequence numbers are not globally comparable integers. As stream shards split or evolve parent-child relationships, coordinate workers per service semantics.

### 41.4. Export / PITR

Exports/backups provide backfill inputs per service features, provided you lock down the **snapshot point and stream-tail join boundary**; exports alone omit mutations after the snapshot.

### 41.5. Native GSIs vs. External Indexes

DynamoDB GSIs are managed by the service, unlike a custom Elasticsearch index built from Streams. Never apply ad-hoc drop/rebuild routines meant for external indexes to native GSIs.

### 41.6. Throttling and Cost

Backfill scans consume RCU/RU/dollars and compete with foreground traffic. Monitor capacity burn, 429 throttling, and hot partitions.

## 42. Cassandra CDC and Anti-Entropy Serve Different Purposes

Apache Cassandra offers commitlog/CDC features depending on version/distribution, while Cassandra replicas rely on repair and hinted handoff to converge internal copies.

### 42.1. CDC Pipeline

A CDC connector tails commitlog/change segments, emits events, and updates sinks. Replay depth depends on CDC retention, segment cleanup, and connector reliability.

### 42.2. Anti-Entropy Repair Does Not Rebuild Search

`nodetool repair` synchronizes Cassandra replicas within scope; **it never rebuilds external Elasticsearch/Redis projections**.

### 42.3. Aligning Snapshots and Logs

Cassandra backfills traverse token ranges/partitions and need a clear handoff design with CDC; do not assume every CDC integration exposes a global snapshot cursor.

### 42.4. Deletes and Tombstones

Cassandra tombstone and TTL mechanics affect CDC payloads and read visibility. Projections must prevent deleted records from resurrecting.

### 42.5. Native Materialized Views and Secondary Indexes

Internal indexes/materialized views follow engine-specific repair/rebuild steps distinct from application-managed read models.

## 43. Kafka: Where to Replay From, and For How Long?

When Kafka feeds events to sinks:

```text
Source -> Connector/Outbox -> Kafka partitions
                                   |
                                   v
                               Projector
                                   |
                                   v
                           Derived NoSQL store
```

### 43.1. Consumer Group Offsets

When provisioning a new consumer group, choosing `earliest` vs. `latest` **must match the recovery boundary**. `latest` skips every historical event needing recovery.

### 43.2. Earliest Does Not Mean Day One

Kafka `earliest` starts at the oldest offset **still kept by topic retention/cleanup policy**, not immutable infinite history.

### 43.3. Per-Partition Offsets

Committed checkpoints must pair topic, partition, and generation identity. When log retention drops needed offsets, trigger source-based recovery.

### 43.4. Tombstones and Compaction

Log-compacted topics prune tombstones per cleanup policies. When rebuilding from compacted topics, guard against older snapshots/replays recreating keys whose tombstones already expired.

### 43.5. Exactly-Once Scope

Kafka transactional consumer-producer flows cover Kafka-to-Kafka pipelines; **they do not magically span MongoDB/Elasticsearch/Redis**. Pair idempotent sinks with proper checkpoint ordering.

## 44. Other Stores: Couchbase, Cosmos DB, Firestore, Graphs

### 44.1. Couchbase DCP

Couchbase DCP streams changes by vBucket and checkpoints, subject to SDK/connector rollback and retention rules. If stream history falls short, rebuild from bucket/source and reconcile.

### 44.2. Azure Cosmos DB Change Feed

Consumers track feed-range leases/checkpoints across partition splits, ownership shifts, and feed modes with distinct semantics. Search rebuilds require a feed mode capturing deletes (or explicit soft-delete/TTL markers plus source reconciliation).

### 44.3. Firestore Documents and Indexes

Firestore native indexes are service-managed; external projections rebuild from documents or event triggers subject to ordering and at-least-once caveats. Managed index backfill progress differs from source-to-external-index replay.

### 44.4. Neo4j Graph Projections

Rebuilding from source entities/relationships demands consistent keys and referential invariants. When Neo4j itself is the source feeding search/analytics projections, scan graph snapshots or consume change events compatible with your version.

### 44.5. Recognize API Boundaries

If a managed database exposes no deep historical time-travel API, never invent offset semantics; rely on backups/exports and separate durable event logs matched to recovery goals.

## 45. Java: Designing Event Envelopes and Projection Contracts

A simple Java 17 event record:

```java
import java.time.Instant;

public record ProjectionEvent(
        String eventId,
        String aggregateId,
        long aggregateVersion,
        int schemaVersion,
        Operation operation,
        Instant occurredAt,
        String payloadJson
) {
    public enum Operation {
        UPSERT,
        DELETE
    }
}
```

### 45.1. Use Typed Payloads Once Schemas Stabilize

`payloadJson` here decouples from vendor SDKs. In production, parse against allowlisted `schemaVersion`/`eventType` definitions with size/depth caps, avoiding unrestricted polymorphic JSON deserialization.

### 45.2. `aggregateVersion` Must Originate from Authority

If consumers increment versions upon receipt, replays alter ordering. Deterministic versions must come from or derive reliably from the authority.

### 45.3. Define Explicit Delete Semantics

`DELETE` must carry a stable key and version. Depending on soft-delete/retention policy, the sink writes a tombstone marker or removes the public document.

### 45.4. Never Use Event ID as the Document ID

Search document IDs must come from aggregate ID plus tenant scope (when applicable); event ID identifies a change, not the entity.

## 46. Java: Applying Projections with CAS/Version Guards

A vendor-neutral interface capturing proper preconditions:

```java
import java.util.Optional;

public interface ProjectionSink {

    enum ApplyResult {
        APPLIED,
        STALE_IGNORED,
        RETRYABLE_FAILURE,
        PERMANENT_FAILURE
    }

    ApplyResult upsertIfNewer(
            String aggregateId,
            long sourceVersion,
            String canonicalDocument
    );

    ApplyResult deleteIfNewer(
            String aggregateId,
            long sourceVersion
    );

    Optional<Long> currentVersion(
            String aggregateId
    );
}
```

### 46.1. Do Not Implement via Unprotected Read-Then-Write

Logic like:

```text
current = read version
if incoming > current:
    write incoming
```

races whenever two workers touch the same entity. Implementations need atomic conditional updates, engine-native external versioning, or fenced per-key serialization.

### 46.2. With Elasticsearch

Use supported concurrency/versioning mechanisms or a single-writer-per-key pipeline. Never confuse Elasticsearch's internal `if_seq_no`/`if_primary_term` with domain `aggregateVersion` unless you understand the semantics.

### 46.3. With Redis

Atomicity can use transactions/Lua scripts scoped to keys; Redis Cluster restricts multi-key ops across slots. Pure caches can often use simpler replace+invalidate where consistency allows.

### 46.4. Tombstone Retention

If the sink physically strips all version metadata on delete, an old `UPSERT` replay recreates the document. Retain deletion versions/fencing longer than the replay window or back it with a deletion ledger.

## 47. Java: Event Processor and Checkpoint Ordering

A logical skeleton:

```java
import java.util.List;

public final class ProjectionConsumer {

    private final ProjectionSink sink;
    private final CheckpointStore checkpoints;
    private final EventDecoder decoder;

    public ProjectionConsumer(
            ProjectionSink sink,
            CheckpointStore checkpoints,
            EventDecoder decoder
    ) {
        this.sink = sink;
        this.checkpoints = checkpoints;
        this.decoder = decoder;
    }

    public void processBatch(
            String partition,
            List<RawEvent> batch
    ) throws Exception {

        for (RawEvent raw : batch) {
            ProjectionEvent event = decoder.decode(raw);

            ProjectionSink.ApplyResult result =
                    switch (event.operation()) {
                        case UPSERT -> sink.upsertIfNewer(
                                event.aggregateId(),
                                event.aggregateVersion(),
                                event.payloadJson()
                        );
                        case DELETE -> sink.deleteIfNewer(
                                event.aggregateId(),
                                event.aggregateVersion()
                        );
                    };

            if (result == ProjectionSink.ApplyResult
                    .PERMANENT_FAILURE) {
                throw new IllegalStateException(
                        "Permanent projection error; quarantine"
                );
            }

            if (result == ProjectionSink.ApplyResult
                    .RETRYABLE_FAILURE) {
                throw new IllegalStateException(
                        "Retryable sink error"
                );
            }

            // The write is confirmed, or the version is stale.
            checkpoints.saveAfterApply(
                    partition,
                    raw.sourcePosition()
            );
        }
    }

    public interface CheckpointStore {
        void saveAfterApply(
                String partition,
                String sourcePosition
        );
    }

    public interface EventDecoder {
        ProjectionEvent decode(RawEvent raw);
    }

    public record RawEvent(
            String sourcePosition,
            byte[] value
    ) {}
}
```

### 47.1. This Skeleton Is Not an Exactly-Once Consumer

`saveAfterApply` runs after the sink ACK outside any shared transaction. Crashing between them replays duplicates—requiring idempotency. Production code also handles partition assignments, ordered commits, cancellation, retry policies, DLQs, schema security, and lag metrics.

### 47.2. What About Permanent Failures?

Never commit past failing events without approved handling. Record a durable quarantine entry with failure cause and inspect out-of-band; whether skipping is legal depends on data rules.

### 47.3. Avoid CPU Spin Loops When the Sink Fails

Use backoff with jitter, bounded retries, and circuit breakers so recovering sinks are not slammed.

## 48. Java: Checkpointed, Memory-Bounded Backfill

A source reader must never load an entire collection into a `List`. Reader interface:

```java
import java.util.List;

public interface SourcePageReader {

    Page readPage(
            String nextCursor,
            int maxRecords
    );

    record SourceRow(
            String key,
            long sourceVersion,
            String canonicalDocument,
            boolean deleted
    ) {}

    record Page(
            List<SourceRow> rows,
            String nextCursor,
            boolean hasMore
    ) {}
}
```

A backfill skeleton:

```java
public final class BackfillWorker {

    private final SourcePageReader source;
    private final ProjectionSink sink;
    private final BackfillCheckpointStore checkpoints;

    public BackfillWorker(
            SourcePageReader source,
            ProjectionSink sink,
            BackfillCheckpointStore checkpoints
    ) {
        this.source = source;
        this.sink = sink;
        this.checkpoints = checkpoints;
    }

    public void run(String rangeId) {
        String cursor = checkpoints.loadCursor(rangeId);

        while (true) {
            SourcePageReader.Page page =
                    source.readPage(cursor, 200);

            for (SourcePageReader.SourceRow row : page.rows()) {
                ProjectionSink.ApplyResult outcome =
                        row.deleted()
                        ? sink.deleteIfNewer(
                                row.key(), row.sourceVersion())
                        : sink.upsertIfNewer(
                                row.key(),
                                row.sourceVersion(),
                                row.canonicalDocument());

                if (outcome != ProjectionSink.ApplyResult
                        .APPLIED
                        && outcome != ProjectionSink.ApplyResult
                        .STALE_IGNORED) {
                    throw new IllegalStateException(
                            "Stop backfill; do not checkpoint"
                    );
                }
            }

            checkpoints.saveCursor(
                    rangeId,
                    page.nextCursor()
            );

            if (!page.hasMore()) {
                break;
            }

            cursor = page.nextCursor();
        }
    }

    public interface BackfillCheckpointStore {
        String loadCursor(String rangeId);
        void saveCursor(
                String rangeId,
                String nextCursor
        );
    }
}
```

### 48.1. This Is a Model, Not Production-Complete Code

It assumes the source reader provides consistent contract-compliant paging and the sink enforces atomic version guards. Production code adds retries/backoff, batch partial-failure handling, cancellation, empty-page edge cases, end-of-range markers, metrics, and durable worker leases.

### 48.2. Cursor Semantics Must Be Clear

When APIs return opaque continuation tokens, clients must never mutate them or reuse invalidated tokens after topology changes. Store them alongside source snapshot ID, range, and query fingerprint.

### 48.3. Never Checkpoint a Failed Page

If a row fails to apply and the worker still persists `nextCursor`, that record drops. If writes succeed yet `saveCursor` fails, the page replays and version guards deduplicate it.

### 48.4. Even Small Batches Impact Source SLOs

Coding `200` rows/page is not enough; add byte/request-unit quotas and measure latency. Numbers here are purely illustrative.

## 49. Java: Orchestrating Snapshot + Tail

Separate phases explicitly:

```java
public enum RebuildPhase {
    PREPARE,
    CAPTURE_BOUNDARY,
    BACKFILL,
    REPLAY,
    CATCH_UP,
    VALIDATE,
    CUTOVER,
    MONITOR,
    COMPLETED,
    PAUSED,
    FAILED
}
```

Lifecycle flow:

```text
PREPARE
    -> CAPTURE_BOUNDARY (durable source cursor)
    -> BACKFILL (snapshot/range checkpoints)
    -> REPLAY (events from boundary)
    -> CATCH_UP (all partitions meet barrier/freshness)
    -> VALIDATE (counts, keys, samples, ACL, deletes)
    -> CUTOVER (alias/router)
    -> MONITOR (post-cutover guards)
    -> COMPLETED
```

### 49.1. State Persistence

Persist orchestration state in a durable control store holding job ID, target index version, snapshot ID, source cursors, worker leases, retry counts, and timestamps. Restarts resume cleanly.

### 49.2. Never Advance Phases on Elapsed Time Alone

`BACKFILL` does not turn into `REPLAY` after 10 minutes; transitions require completed source ranges and verified boundary checks.

### 49.3. Out-of-Scope Side Effects

Where live event handling sends emails or charges payments, rebuild projectors must run **pure read-model logic**, never re-invoking side-effect handlers.

### 49.4. Never Blindly Share Consumer Groups with Live Traffic

Rebuild consumers require dedicated group/offset ownership; sharing a live consumer group can assign only a subset of partitions instead of replaying full history. Design consumer topology intentionally.

## 50. Error Handling: Separate Failure Categories

| Failure Type | Examples | Response |
|---|---|---|
| Transient infrastructure | 429/503, network timeout, connector restart | Backoff, retry same event/version |
| Deterministic payload/schema | Unparseable new field, mismatched vector dimensions | Pause/quarantine, fix converter/mapping |
| Data correctness gap | Missing events, incomplete snapshot, wrong tenant ACL | Halt cutover, reconcile/rebuild source |
| Capacity bottleneck | Growing backlog, source/sink saturation | Throttle, scale, reschedule |
| Unknown write outcome | Sink committed but ACK lost | Idempotent retry; query `sourceVersion` |
| Target corruption | Broken index, mixed schema docs | Build fresh target, never overwrite authority |
| Security/PII breach | Wrong tenant deleted, data exposed | Incident response, access controls, remediation |

### 50.1. Never Retry Deterministic Payload Errors Forever

An event with `embeddingDimension=1536` into an index expecting `768` will not heal after 10,000 retries. Fix schema/model compatibility or quarantine.

### 50.2. Retry Budgets

Cap attempt counts, total duration, backoff, and exhaust actions. Never let hundreds of failing workers hammer a recovering sink into outage.

### 50.3. Never Silently Drop

For projections governing access control, payments, or data deletion, skipping an event must be an audited decision, never a default `catch` handler.

## 51. What If the Log Has a Gap or Exhausted Retention?

Recovery may resume at checkpoint T0 while the stream only keeps events starting at T1.

```text
Checkpoint ------ missing log gap ------- earliest available
   T0                                         T1
```

**You cannot faithfully replay lost segments by advancing the offset to T1.**

### 51.1. Detecting Gaps

- Checkpoint is invalid.
- Source reports resume token expired.
- Sequence/aggregate version discontinuity.
- CDC connector stayed paused longer than history retention.
- Kafka partition log start offset moved past checkpoint.
- Projection state diverges from authoritative source.

### 51.2. Remediation Steps

1. **Halt cutover** whenever coverage is incomplete.
2. Record suspected missing ranges, keys, and time windows.
3. If a recent consistent snapshot exists, rebuild from snapshot and tail from a valid boundary.
4. If only a subset of keys is affected, fetch authoritative current state, reproject, and reconcile the full scope.
5. If source itself is lost, invoke authoritative backup/restore plans; projections never fabricate missing history.
6. Expand retention and monitoring before the next run.

### 51.3. Log Retention vs. Rebuild Duration

A 12-hour backfill on a stream keeping 2 hours of history risks gaps without suitable buffering or durable staging. Provision **retention > worst-case backfill + interruptions + retries + safety margin**, or use vendor-supported snapshot handoff.

### 51.4. Do Not Recover Historical Aggregates from Current State Alone

A current order state of `REFUNDED` does not reveal every prior partial capture and refund. If event/ledger history is lost, reconstructing historical aggregates from current snapshots alone can miscalculate.

## 52. Verification and Reconciliation Rigor

Derived stores can be checked at multiple levels:

| Level | Check |
|---|---|
| Basic counts | Document/item counts per tenant/time |
| Key-set parity | Which keys are missing/extra between source and sink |
| Version parity | Does sink `sourceVersion` match source version |
| Content parity | Key business fields match per transform spec |
| Delete parity | Deleted/expired/revoked keys do not appear |
| Referential integrity | Graph edges/nodes, foreign references |
| Aggregate consistency | Sums/counts/grouped totals match |
| Security scope | ACL/tenant filtering accurate |
| Search behavior | Query results, filters, sorting, relevance |
| Freshness | Source commit → visible at sink within SLO |
| Audit completeness | No dropped event IDs or retention-critical facts |

### 52.1. Count Parity Alone Is Insufficient

Two sets of 10 million documents with one missing key and one extra key yield identical counts. Use ID/version checks or chunked hash reconciliation.

### 52.2. Chunked Checksums

Partition by source ranges/tenants and hash canonical key+value+version. Align snapshot/read boundaries first; when both stores mutate live, raw hash differences can reflect normal lag.

### 52.3. Source-to-Sink Equivalence Is Not Byte Equality

Elasticsearch tokenization, Redis TTL metadata, ANN vector layouts, and MongoDB BSON encoding differ. Compare **canonical business representations**, not raw JSON string bytes.

### 52.4. Source Version Drift

When the sink reaches barrier B, compare samples/keys against the source snapshot/barrier B. Never compare source live at T1 against sink at T0 and label every difference corruption.

## 53. Proactive Reconciliation in Routine Operations

Do not wait until disaster recovery strikes to discover projections cannot rebuild.

A sample schedule:

```text
Daily:
  sample source/sink key+version parity

Weekly:
  compare counts/checksums by tenant/range

After index mapping changes:
  run full query/ACL verification

After incident:
  reproject affected keys and verify deletes

Periodically:
  rehearse full rebuild in isolated environment
```

### 53.1. Bounded Self-Healing

A reconciliation worker can fetch authoritative current state to repair drift. Enforce rate quotas, audit logs, and scope bounds so repairs cannot overload or corrupt data.

### 53.2. Never Repair Authoritative Source from Sink

If sink `sourceVersion` looks higher due to a bug, never copy sink documents back into source. Flag the mismatch, inspect lineage, and fix only the projection from the authority.

### 53.3. Coverage Reporting

Record how many ranges/tenants/keys were verified and when. `sampled=1%` does not prove zero missing keys, though it tracks drift well.

## 54. Observability: Essential Metrics

| Metric | Question Answered |
|---|---|
| `rebuild_active_jobs` | Are any jobs currently running? |
| `rebuild_phase` | Is the job scanning, replaying, or validating? |
| `backfill_records_total` | How many records read/written? |
| `backfill_bytes_total` | Useful throughput in bytes? |
| `backfill_ranges_completed` | Which ranges finished? |
| `source_latest_position` | Where does source currently stand? |
| `sink_applied_position` | How far has the projector written? |
| `projection_lag_seconds` | How stale is derived data? |
| `pending_records`/`oldest_pending_age` | Is the backlog growing? |
| `sink_bulk_failures_total` | How many write failures occurred? |
| `dlq_records_total` | Are failed events quarantined? |
| `rebuild_retry_total` | Is there a retry storm? |
| `reconciliation_mismatch_total` | Do source and sink diverge? |
| `delete_mismatch_total` | Do deleted records still appear? |
| `alias_cutover_status` | Is traffic routed to the right index? |
| `search_request_p99` | Is the user API healthy? |
| `source_cpu_disk_network` | Is rebuild overloading the source? |

**Metric names above follow observability naming conventions**, not standard APIs built into NoSQL engines.

### 54.1. Metric Cardinality

Never put every `documentId`/UUID/offset into Prometheus labels; stick to bounded labels like `job`, `phase`, `cluster`, `collection`, and `result`. Store document IDs in access-controlled logs or reconciliation tables.

### 54.2. Multi-Partition Lag

Do not subtract raw offsets across different partitions and call the difference seconds. Use source-native lag metrics or timestamp watermarks aware of provenance and clock skew.

### 54.3. Missing Metrics

A downed exporter does not mean backlog=0. Monitor sample freshness and target health; cutover gates must `PAUSE` whenever telemetry is missing.

## 55. What Should a Recovery Dashboard Look Like?

```text
+-------------------------------------------------------------+
| Rebuild job: orders-search-v8    Phase: CATCH_UP             |
| Status: RUNNING   Source healthy: yes   Sink healthy: yes     |
+-------------------------------------------------------------+
| Snapshot ranges  120/120     Backfill records 23.8M / ~24M   |
| Replay progress  per-partition vector watermark             |
+-------------------------------------------------------------+
| Useful throughput | Backlog age | Retried events | DLQ       |
| 16k docs/s        | 42 seconds | 0.3%           | 0         |
+-------------------------------------------------------------+
| Source CPU/Disk | Sink disk/CPU | API p99 | Delete mismatches |
+-------------------------------------------------------------+
| Validation: keys 99.99% checked, ACL PASS, deletes PASS       |
| Cutover gate: HOLD (freshness must be < 30s)                 |
+-------------------------------------------------------------+
```

### 55.1. When Are Percentages Meaningful?

Only when total records/bytes/ranges are clearly bounded—never divide completed docs by a live-growing `source count` and promise an exact ETA.

### 55.2. Percentiles and Error Rates

A bulk worker hitting 20k docs/s while search API p99 spikes 10x needs throttling. Pair recovery metrics directly with foreground SLOs.

### 55.3. Recovery States Go Beyond RUNNING

Jobs enter `PAUSED`, `BLOCKED`, `RETRYING`, `FAILED`, `VALIDATING`, and `SERVING`. Even when a job shows `SUCCESS`, users still see errors until the index alias cuts over.

## 56. Tiered RPO/RTO and Recovery Planning

Not every derived store shares the same urgency.

| Tier | Example | Recovery Policy |
|---|---|---|
| Critical read path | Search for active in-flight orders | Snapshot/alias, short RTO, strict correctness |
| High-value read model | Customer order history | Rebuild with catch-up, paginated source fallback |
| Best-effort cache | Redis product cache | Cold start + warm hot keys |
| Daily analytics | OLAP aggregates | Multi-hour delay acceptable if business agrees |
| Vector recommendations | ANN index | Batch rebuild, keyword search fallback |
| Audit/compliance | Regulatory logs/read models | Zero dropped records, strict retention & reconcile |

### 56.1. Fallbacks Must Stay Within Contract

If search goes down, the UI can fall back to point lookups by `orderId` in MongoDB, yet must never route free-text searches into unindexed full scans on production MongoDB.

### 56.2. Graceful Degradation

Communicate temporarily limited functionality, serve cached last-known results where freshness/security allow, bound request queues with deadlines, or return clean errors. Never expose revoked data.

### 56.3. Recovery Budget

With a 20-minute RTO and a 10-hour full rebuild, design ready snapshots, dual indexes, standby replicas, or parallel pipelines *before* an outage strikes. Runbooks cannot bend physics.

## 57. Runbook A: Full Search Index Recovery

Assume source Orders remain healthy while the target index is completely lost/corrupted.

### Step 1 — Declare Incident and Isolate Faulty Index

Protect authoritative writes, disable or gate the broken query path, and switch to an approved fallback. Stop serving wrong results.

### Step 2 — Verify Source Data

Check source DB quorum/health, snapshot/export availability, change-feed retention, schemas, and `DELETE` coverage. Confirm the projection held no unrecoverable unique data.

### Step 3 — Choose Strategy

If a verified compatible Elasticsearch snapshot and intact CDC tail exist, restore + replay. If snapshots are missing or index/schema changes apply, provision a fresh index and rebuild from source + tail.

### Step 4 — Create New Versioned Target

Build `orders-search-v8` with target settings, mappings, analyzers, and capacity. Keep `orders-search-v7` intact as forensic evidence unless storage demands otherwise.

### Step 5 — Pin Change Feed Source

Establish a valid cursor/watermark aligned with or preceding the snapshot. Record retention deadlines and alert before lag approaches expiry.

### Step 6 — Checkpointed Backfill

Partition ranges/tenants, enforce bounded pagination, issue idempotent bulk writes, and checkpoint progress cleanly without violating source/sink SLOs.

### Step 7 — Tail and Catch Up

Replay mutations from the boundary, honoring deletes and out-of-order rules. Catch up to the cutover watermark or freshness gate.

### Step 8 — Verify

Verify key/version parity, counts, sampled content, ACLs, deletes, queries, relevance, and latency. Resolve any gaps or DLQ entries per policy.

### Step 9 — Cut Over

Switch the read alias/routing to the target via supported cluster APIs and verify live traffic behavior immediately.

### Step 10 — Monitor and Close Incident

Track user SLOs, source-to-visible lag, indexing failures, and disk pressure. Retain old index/snapshots per rollback and privacy rules; update runbooks and retention configs.

## 58. Runbook B: Replaying a Missed Event Window

**Scenario:** A consumer disconnects for 25 minutes; the source still retains events from before downtime.

1. Identify the last checkpoint committed **after successful sink apply**.
2. Confirm earliest available source log position and prove zero gap.
3. Stop broken consumers or fence ownership so two workers never clash.
4. Launch a replay job with a durable job ID and exact start position.
5. Deploy matching projector code and schema versions.
6. Apply events respecting per-key ordering or version guards.
7. Retry transient faults within budget; quarantine deterministic errors.
8. Monitor lag, throughput, source/sink CPU, and retention headroom.
9. Reconcile affected key ranges/tenants.
10. Hand back to live consumers once caught up, avoiding ownership loss or uncontrolled double writes.
11. Verify deletes, permissions, and business invariants.
12. Document root cause and adjust alert/retention budgets.

### 58.1. Never Blindly Reset Offsets to Earliest

Replaying the entire log into an existing projection wastes compute and causes duplicates if the sink is non-idempotent. Seek to the exact checkpoint, or build a fresh target if existing semantics are uncertain.

### 58.2. When Replaying from `latest` Is Unacceptable

Where missing deletes or payment adjustments matter, skipping a window leaves projections corrupt indefinitely. If a log gap exists, switch to rebuild/reconcile.

## 59. Runbook C: Deleted Data Reappeared

**Scenario:** After rebuild, a product deleted at source shows up in search.

### 59.1. Prioritize Containment

If it constitutes a PII/ACL breach, block access immediately, invalidate affected cache/index entries, and trigger severity-appropriate incident response.

### 59.2. Trace Lineage

Inspect source key, source deletion version, snapshot `sourceVersion`, CDC delete event, projector logs, and index update metadata.

### 59.3. Common Root Causes

- A slow snapshot page wrote after `DELETE`.
- Replay lacked a version guard.
- Physical deletion erased tombstone version metadata, letting an old upsert recreate the record.
- The CDC connector dropped delete events.
- Wrong schema/tenant filter mapping.
- Restoring an old backup without tailing subsequent deletes.
- Resetting TTL during backfill.

### 59.4. Fix and Prove

Repair consumer/version fencing, replay missed deletes or rebuild affected scope, run delete-parity reconciliation, reproduce the race test in staging, and monitor post-fix.

### 59.5. Do Not Only Manually Delete One Key

Removing one symptom document fails to verify whether other keys remain broken or old workers are still recreating them.

## 60. Runbook D: Vector Index Switching Embedding Models

**Scenario:** Semantic search uses 768-dimension model M1 and needs to migrate to 1536-dimension model M2.

### 60.1. Why Requires Full Rebuild?

Vectors inhabit incompatible spaces; you cannot simply edit a metadata field. Recompute embeddings from source text using M2 and its exact preprocessing.

### 60.2. Plan

1. Keep vector index M1 serving live users.
2. Provision new M2 index with updated dimensions and distance settings.
3. Backfill content using stable document/chunk IDs.
4. Store model ID and `contentVersion` on every chunk.
5. Tail content edits and deletes while M2 builds.
6. Reconcile chunk counts and deleted chunks.
7. Test relevance/`recall@K`, ACLs, and latency.
8. Run canary queries/shadow reads if cost allows.
9. Cut over routing/alias per policy.
10. Keep a valid M1 rollback window without dropping delete propagation.

### 60.3. Cost and Reproducibility

Persist model artifacts, configs, versions, and chunking rules. For external embedding APIs, plan for rate limits, model deprecation, and data residency.

## 61. Access Control and Data Security During Rebuild

Recovery often reads far broader datasets than normal APIs—making PII leakage and privilege escalation prime risks.

### 61.1. Least Privilege

Workers need only read access to source scope and write access to the target scope; keep whole-collection deletion and cross-tenant admin rights separate.

### 61.2. Audit Trail

Log job owner, reason, scope, data categories, approvals, start/end times, artifact versions, secret usage, and cutover signoffs.

### 61.3. Data Minimization

Index only fields needed for search; never copy password hashes, access tokens, full payment details, or unnecessary sensitive attributes.

### 61.4. Backups and Right-to-Delete

Snapshots containing subsequently erased PII must undergo tail deletion/reconciliation before going public. Enforce retention and erasure duties across old indexes, backups, and logs per policy/law.

### 61.5. Production Logs

Never dump raw event bodies or full documents while debugging. Log event IDs, `sourceVersion`, error classes, hashed/stable key references, and correlation IDs.

## 62. Fault-Injection Testing Before Real Incidents Strike

A staging fault-injection test matrix using synthetic data:

| Test | Simulated Fault | Expected Outcome |
|---|---|---|
| T1 | Consumer crashes after sink ACK before checkpoint | Replayed event causes zero duplicates |
| T2 | Checkpoint store times out | Retries drop zero events |
| T3 | CDC retention gap | Job detects gap and blocks cutover |
| T4 | Snapshot worker lags behind tail worker | Stale rows never overwrite newer events |
| T5 | `DELETE` arrives mid-backfill | Deleted keys never resurrect |
| T6 | TTL expires mid-rebuild | `expiresAt` remains accurate |
| T7 | Kafka partition rebalance | Ownership and offsets stay intact |
| T8 | Sink returns 429/503 errors | Backoff/jitter and bounded queues activate |
| T9 | Partial batch bulk failures | Failed items are not checkpointed past |
| T10 | Index mapping mismatch | Quarantine/pause rather than silent skip |
| T11 | Legacy source schema version | Upcaster/decoder processes cleanly |
| T12 | Out-of-order event versions | `sourceVersion` guard retains latest state |
| T13 | Duplicated increment event | Aggregate increments once |
| T14 | Missing join dependency | Holds/fetches/reconciles per policy |
| T15 | Multi-tenant key collision attempt | ACL isolation holds |
| T16 | Search index refresh delay | Cutover gate verifies query visibility |
| T17 | In-flight source writes at cutover | Watermarks/lag leave zero gaps |
| T18 | Telemetry exporter goes down | Gate turns `UNKNOWN`, never false green |
| T19 | Target index runs out of disk | Pauses cleanly keeping recovery state |
| T20 | Worker autoscaling up/down | Range checkpoints and worker leases hold |
| T21 | Embedding model artifact missing | Vector rebuild halts cleanly |
| T22 | Alias rollback to old index | Old index meets delete/freshness guardrails |
| T23 | Cache stampede on empty store | Source load bounded, p99 controlled |
| T24 | Source slows down during backfill | Worker throttles, foreground SLO holds |
| T25 | Reconciliation mismatch | Cutover blocked; bounded repair invoked |

### 62.1. Never Run Destructive Replay Tests on Production Blindly

Replaying side-effecting business events can resend emails/payments or mutate authorities. Run isolated recovery projectors only, never non-idempotent business command handlers.

### 62.2. Only Trust a Backup After Restoring It

A backup showing "success" does not prove it restores onto your target version with index settings, encryption keys, and log boundaries intact. Restore drills are mandatory proof.

## 63. Misconceptions That Break Recovery

**"Derived stores can be dropped anytime."** Not if they hold user-curated fields or lack a complete source.

**"Having Kafka means replaying from day one."** False; retention/compaction trims history.

**"CDC is event sourcing."** False; storage mutations differ from domain events.

**"Reading `earliest` retrieves all historical records."** False; only retained records remain.

**"Zero consumer lag proves the index is accurate."** False; events may have gone to DLQ or mis-mapped.

**"Multi-page scans always return a consistent snapshot."** False; mutations happen between pages.

**"Starting CDC after scanning finishes drops nothing."** Wrong whenever writes occur in between.

**"Replaying the tail before snapshotting is always safe."** It can resurrect deletes or overwrite newer state.

**"Event ID equals document ID."** False; one entity generates many events.

**"Newer timestamp means newer version."** False under clock skew or backdated events.

**"A `sourceVersion` guard makes all deltas safe."** Not when intermediate deltas go missing.

**"At-least-once means no duplicates."** On the contrary, duplicates must be engineered for.

**"Committing offsets before writing the sink is faster and safe."** It risks silent data loss.

**"`@Transactional` in Java makes Kafka + Elasticsearch atomic."** No cross-system distributed transaction happens automatically.

**"Bulk HTTP 200 means 100% of items persisted."** Inspect per-item outcomes.

**"Deletes just remove the document immediately."** Without version fencing, old replays recreate it.

**"Resetting TTL from rebuild time matches source."** False; it illegally extends retention.

**"Restoring an old search backup finishes recovery."** Post-snapshot deletes and updates still need replay.

**"Equal counts prove identical datasets."** False; verify key/version parity.

**"Switching an index alias reconciles inner data."** False; aliases only change routing.

**"A/B shadow results must match exact order with ANN."** Not necessarily; verify recall and relevance.

**"Adding concurrency guarantees catch-up."** Not if sink throughput falls behind source arrival rate.

**"Redis caches never hold valuable state."** False if used as authority for sessions, queues, or counters.

**"DynamoDB Streams handles multi-month replay."** False; retention is short.

**"Cassandra repair also rebuilds external search indexes."** False; repair covers internal replicas only.

**"Vector indexes can just reuse old vectors with a new model."** False; vector spaces differ across models.

**"Skipping poison events to reach zero lag finishes recovery."** That sacrifices correctness.

**"Successful rebuild means disabling monitoring."** Regressions surface under peak traffic or cold caches.

**"Rolling back to the old index is always safe."** False if the old index grew stale or missed deletes.

## 64. Practice Exercises

### Exercise 1 — Which Store Is Derived?

Redis only caches `ProductById` sourced from MongoDB.

**Question:** Can Redis cache be rebuilt from MongoDB?

**Hint:** Yes, provided all needed fields reside at source and TTL/ACL policies hold.

### Exercise 2 — Unrecoverable Data

A search index holds `manualQualityScore` stored nowhere else.

**Question:** Can you safely drop the entire index and rebuild?

**Hint:** No; locate an authority or backup for that score first.

### Exercise 3 — Event Log Retention

Kafka retains 3 days of changes while the search index lost 6 months of data.

**Question:** Is replaying Kafka enough?

**Hint:** Not without a matching snapshot or authoritative source.

### Exercise 4 — Replay vs. Rebuild

Source MongoDB retains all documents while the CDC resume token expired.

**Question:** Which strategy is viable?

**Hint:** Source snapshot/backfill + fresh stream boundary + reconciliation.

### Exercise 5 — Ideal RTO

24 million docs, sink writes 12,000 docs/s.

**Question:** Roughly how long is ideal backfill?

**Hint:** 2,000 seconds, or 33.3 minutes, excluding tail replay and validation.

### Exercise 6 — Backlog Growth

Source produces 10,000 events/s while sink handles 8,000 events/s.

**Question:** Will the backlog drain on its own?

**Hint:** No; it grows by ~2,000 events/s while rates stay constant.

### Exercise 7 — Net Catch-Up Rate

Source emits 4,000/s, sink drains 12,000/s, backlog stands at 800,000 events.

**Question:** What is ideal drain time?

**Hint:** 800,000 / (12,000−4,000) = 100 seconds.

### Exercise 8 — Snapshot Race

A key is deleted after snapshot reads it yet before the index applies it.

**Question:** What is the risk?

**Hint:** Data resurrection; enforce tail deletes and version fencing.

### Exercise 9 — Checkpoint Ordering

The consumer checkpoints an event before writing to the sink.

**Question:** What can a crash cause?

**Hint:** Permanently losing events from the projection.

### Exercise 10 — Duplicate Events

The consumer writes successfully and crashes prior to checkpointing.

**Question:** What solves this?

**Hint:** At-least-once replay paired with versions/idempotent sinks.

### Exercise 11 — Increment Events

Event `stock += 3` replays twice.

**Question:** Why is this unsafe?

**Hint:** Produces +6 instead of +3 without deduplication.

### Exercise 12 — Version Ordering

Sink has `O100 v12` and receives `O100 v10`.

**Question:** How should it respond?

**Hint:** Skip stale full-state events via version guards.

### Exercise 13 — Missing Deltas

Sink has v8 and receives delta v10 without v9.

**Question:** Can it apply immediately?

**Hint:** Not safely by default; handle gaps or fetch source state.

### Exercise 14 — Multi-Partition Offsets

Kafka partition 0 sits at offset 500, partition 1 at offset 1000.

**Question:** Is there a global offset 1000?

**Hint:** No; store a per-partition vector checkpoint.

### Exercise 15 — Snapshot Consistency

Using offset pagination over a source receiving continuous inserts/deletes.

**Question:** Can records be skipped?

**Hint:** Yes; use snapshot isolation, keyset pagination, and boundary protocols.

### Exercise 16 — Cutover

Search bulk load returns ACKs before index refresh makes docs visible.

**Question:** Should user queries route immediately?

**Hint:** Not yet if the contract requires query visibility.

### Exercise 17 — Native GSIs vs. External Indexes

A DynamoDB native GSI is building.

**Question:** Does it behave identically to an external Elasticsearch index built from Streams?

**Hint:** No; native GSIs are service-managed with distinct semantics.

### Exercise 18 — CDC Retention

DynamoDB Streams does not retain history across a multi-day rebuild.

**Question:** What else is needed?

**Hint:** Exports/snapshots plus durable long-retention logs or clean handoffs.

### Exercise 19 — Cassandra

Node replicas diverge and `nodetool repair` runs.

**Question:** Does that rebuild Redis cache?

**Hint:** No; repair handles internal Cassandra replication scope only.

### Exercise 20 — TTL

Original record expires after 1 hour; rebuild runs at minute 50.

**Question:** Is setting a fresh 1-hour TTL correct?

**Hint:** No if absolute expiration rules apply.

### Exercise 21 — Multi-Source Joins

Order v5 and Payment v10 come from two independent sources.

**Question:** Can you slap one shared timestamp on both and declare a consistent snapshot?

**Hint:** Not without temporal or transactional boundary guarantees.

### Exercise 22 — Graphs

Edges rebuilt before nodes, including edges pointing to deleted users.

**Question:** What is needed?

**Hint:** Build nodes first, validate endpoints, propagate deletes, reconcile orphan edges.

### Exercise 23 — Vector Models

Index M1 has 768 dimensions; M2 has 1536 dimensions.

**Question:** Can you just tweak index settings and reuse old vectors?

**Hint:** No; recompute embeddings using M2.

### Exercise 24 — Redis Stampedes

Cache loses all keys; 20,000 requests/s hit the source.

**Question:** What mitigations apply?

**Hint:** Hot-key prefetching, request coalescing, concurrency caps, safe fallbacks.

### Exercise 25 — Bulk Partial Failures

A batch of 500 items gets 20 failures with HTTP 429.

**Question:** Can you advance the checkpoint past all 500?

**Hint:** No unless failed items are retried or durably tracked.

### Exercise 26 — Poison Events

A record introduces an unparseable type and the consumer retries infinitely.

**Question:** What design fixes this?

**Hint:** Schema compatibility, quarantine/DLQ, alerting, and corrective replay.

### Exercise 27 — Key Parity

Source and sink both have 10,000 keys, yet do not contain identical sets.

**Question:** Does count parity prove correctness?

**Hint:** No; compare key sets, source versions, and checksums.

### Exercise 28 — Alias Rollback

The old index holds revoked customer records while the new index already processed `DELETE`.

**Question:** Can you flip the alias back to the old index to ease latency?

**Hint:** Not if it exposes revoked data; enforce delete parity.

### Exercise 29 — Backup Privacy

Last month's search snapshot contains PII erased this week.

**Question:** What critical step precedes public cutover?

**Hint:** Replay deletes and reconcile privacy retention/ACLs.

### Exercise 30 — End-to-End Architecture Design

A Java/Spring Boot platform stores Orders in MongoDB, streams via Kafka Change Streams, powers Elasticsearch search, Redis cache, and vector search over product descriptions.

**Requirements:** Design a recovery plan when both search and Redis fail: select source authority, backup/replay/rebuild choices, retention sizing, boundary capture, snapshot scans, checkpointing, version/tombstone handling, Java workers, index alias cutover, source RPO/RTO, validation, and chaos tests.

**Hint:** Keep MongoDB authority untouched; build a fresh search index via snapshot + tail with replay/version guards, delete/ACL checks, and alias cutover; warm Redis hot keys within source-load budgets; version vector indexes by model and chunking rules. Post-recovery, test unknown write outcomes, CDC gaps, and source-to-visible freshness.

## 65. Implementation and Operations Checklist

- [ ] Identified the authoritative source for every field in derived stores.
- [ ] Distinguished truly rebuildable stores from unique-state authorities.
- [ ] Defined functional RPO/RTO/freshness/correctness SLOs.
- [ ] Verified available backups, snapshots, CDC logs, and retention windows.
- [ ] Distinguished event-sourced logs, CDC feeds, and compacted topics.
- [ ] Ensured event payloads contain enough info to replay or have full baselines.
- [ ] Enforced valid event IDs, aggregate versions, and source positions.
- [ ] Never trusted client timestamps as ordering authority.
- [ ] Maintained `schemaVersion`/upcasters and reproducible transforms.
- [ ] Designed gap-free snapshot + change-stream handoffs.
- [ ] Avoided inconsistent offset scans on mutating sources.
- [ ] Implemented bounded keyset pagination/streaming and worker range checkpoints.
- [ ] Tracked per-partition vector watermarks instead of a single global offset.
- [ ] Committed checkpoints only after confirmed sink writes.
- [ ] Implemented idempotent retries and atomic version guards/per-key serialization.
- [ ] Guarded deletes/tombstones/TTLs against resurrection or accidental extension.
- [ ] Enforced source retention margins and gap-abort guards.
- [ ] Addressed full-state vs. delta mutations and missing intermediate events.
- [ ] Specified version/freshness join policies for multi-source projections.
- [ ] Preserved mapping/index/analyzer/embedding model/ACL artifacts.
- [ ] Budgeted capacity/CPU/I/O/cost for source scans and bulk sink writes.
- [ ] Added per-item partial-failure checks, retry budgets, and DLQs.
- [ ] Prevented recovery projectors from re-firing business emails/payments.
- [ ] Built new versioned targets and safe router/alias cutovers.
- [ ] Gated cutovers on target query visibility, correctness, and freshness.
- [ ] Planned shadow/canary queries and data-freshness rollback policies.
- [ ] Built key/content/version/count/delete/ACL reconciliation.
- [ ] Instrumented lag, backlog, throughput, errors, and retries.
- [ ] Prevented missing/unknown telemetry from registering as complete progress.
- [ ] Persisted recovery orchestration state, worker leases, attempts, and ownership.
- [ ] Handled invalid checkpoints, log gaps, and snapshot failures.
- [ ] Tested races across snapshots, deletes, and out-of-order events.
- [ ] Tested consumer crashes pre/post checkpoint, 429s, and schema poison pills.
- [ ] Enforced PII redaction and least-privilege recovery credentials.
- [ ] Executed backup restore drills meeting target RTOs.
- [ ] Prepared dashboards, incident owners, audit logs, and post-cutover verification.
- [ ] Rehearsed recovery against synthetic data in a safe environment.

## 66. Summary

Derived stores such as **Elasticsearch indexes, Redis caches, CQRS read models, analytical aggregates, graph projections, and vector indexes** can be recovered without losing the source of truth—but only when they are genuinely **reproducible from complete sources and preserved transform rules**.

There are three primary recovery paths:

1. **Replay:** replaying event/CDC logs when history covers the needed window, schemas stay readable, and ordering plus idempotency are designed in.
2. **Rebuild:** reading authoritative state via consistent snapshots/exports/scans, recomputing projections, and populating a new target.
3. **Snapshot + tail:** combining backfill with live stream mutations across a valid handoff boundary so ongoing writes and deletes are never lost.

Safety hinges on more than raw copy throughput:

- **Coverage:** snapshots and streams stitch together without gaps.
- **Ordering:** per-key versions, event identities, and checkpoints are honored properly.
- **Correctness:** deltas, deletes, tombstones, TTLs, schema evolution, and ACLs remain accurate.
- **Operational safety:** bounded load, retries, capacity, quorums, retained logs, and source SLOs are respected.
- **Cutover:** new targets earn traffic only after proving key/version parity, source-to-visible freshness, and business invariants.

**Core principle:** *Recovering a derived store is never "recopy the data and turn the API back on." It means reconstructing a traceable read state covering every critical change, safely replayable after failures, guarding against resurrected deletes, and serving traffic only once proven against the authoritative source.*
