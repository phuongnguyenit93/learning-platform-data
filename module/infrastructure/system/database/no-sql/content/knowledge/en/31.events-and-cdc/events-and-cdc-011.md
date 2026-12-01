# Replay, Rebuilding Derived Data, and Rate Control

An order management system stores transactional data in NoSQL while maintaining a **search index**, **revenue dashboard**, **aggregated cache**, and **read model** for operations staff. One day, the team discovers a bug in the revenue calculation logic or needs to update the search index mapping. Simply deploying fixed consumer code and waiting for new orders is not enough: millions of records were already processed by old logic, and historical records do not re-emit themselves.

The solution is to **replay** historical data/events and **rebuild** derived data. Yet replaying a million events can trigger a million reads, writes, index updates, and network calls in a short window. Without rate control, the very job meant to repair analytics can overwhelm the transactional NoSQL source, causing checkout APIs to slow down or time out.

In the **Events and CDC** chapter of the **Database No SQL** module, this lesson covers the full lifecycle from identifying data sources, snapshot + CDC, replay/idempotency, projection versioning, checkpointing, validation, and cutover to **rate limiting/backpressure**. The core focus is **rebuilding data accurately, resuming safely on failure, losing zero live updates, and avoiding overload on the operational source**.

> **Core principle:** Replay re-executes existing data under an explicit contract; rebuild constructs a derived state anew. Pushing events onto a queue does not guarantee projection correctness, nor does spinning up many more workers make a rebuild safer.

Latency, throughput, retention, and size numbers used in this lesson are **illustrative assumptions**, not guarantees of any specific NoSQL product or broker version. In production operations, always consult the semantics of your connector, source log, snapshot, transaction boundary, and configuration.

## 1. What do replay and rebuild mean?

**Replay** means re-reading historical data from an accessible source and passing it through one or more processing steps. Sources may include:

- An append-only event log or event store.
- A CDC log/change stream whose retention window still covers the target range.
- A database snapshot/export paired with a continuous CDC tail.
- A collection of immutable fact files in object storage.
- A queue/topic allowing consumers to seek and re-read from older offsets.
- A source table scanned sequentially with checkpoints, when a suitable consistency contract exists.

**Rebuild** means reconstructing one or more derived data representations from a source, such as:

- An Elasticsearch/OpenSearch search index.
- A MongoDB reporting collection or document projection.
- Daily/SKU revenue summary tables.
- A recommendation feature store, rankings, or top-K lists.
- Graph edges or materialized relationship views.
- A warm cache set when it must be repopulated after a deploy or outage.

Replay describes the **process of reading/reprocessing history**; rebuild describes the **goal of constructing a new derived state**. A system may replay solely for an audit check without writing a projection, or rebuild from a source snapshot without requiring a full event-sourcing log.

## 2. Source of truth vs. derived data

Suppose the source stores an Order:

~~~json
{
  "orderId": "O1001",
  "customerId": "u42",
  "status": "CONFIRMED",
  "items": [
    {"sku": "SKU-A", "quantity": 2, "unitPriceMinor": 120000}
  ],
  "sourceVersion": 8
}
~~~

Derived representations might include:

~~~text
Transactional NoSQL source:
  orders/O1001 -> version 8, CONFIRMED

Search projection:
  order_search/O1001 -> searchable fields

Reporting projection:
  sales_fact/O1001/SKU-A -> quantity, amount, date

Materialized aggregate:
  revenue_by_day/2026-11-14 -> total net amount
~~~

Data in search, indexes, and reports can be **recomputed** from the source, but only if the source and business rules preserve enough information. For example, a current record with `status=REFUNDED` may not suffice to reconstruct the timeline `PENDING → CONFIRMED → REFUNDED` if the business needs the timestamp of each transition; that requires persisted facts or event history.

**Never assume “having CDC” means all historical events still exist.** CDC typically transports changes over a bounded retention window, unlike a long-term event store.

## 3. Comparing CDC, event sourcing, and outbox

| Concept | What data does it produce? | Replayable from the start? | Notes |
|---|---|---|---|
| **CDC** | Database-recorded mutations via a capture mechanism | Only within available retention/archives | May provide before/after images or operation envelopes |
| **Event sourcing** | Business events serving as the primary source of state | Yes, if the log is complete, retained, and interpretable | Replay rules and versioning are core concerns |
| **Transactional outbox** | Intent to emit business/integration events written in a matching transaction | Depends on outbox/broker/archive retention | Relay may deliver duplicates |
| **Snapshot/export** | State at a defined point in time | Can bootstrap a current-state projection | Does not inherently contain full transition history |
| **Message broker** | Transport/storage channel per retention policy | While offsets or archived topics remain | Not every broker/queue supports arbitrary seek/replay |

For example, MongoDB change streams or DynamoDB Streams provide CDC over a finite window. If a rebuild spans multiple years beyond stream retention, you must rely on snapshots/exports, an event archive, or a source scan under an appropriate consistency protocol.

When choosing a pipeline, document explicitly: **who detects changes**, **where history is stored**, **the earliest replayable point**, **how committed writes are identified**, and **how to recover from log gaps**.

## 4. When do you need replay/rebuild?

Common triggers include:

1. **Bug fix:** previous code miscalculated totals, counts, or field mappings.
2. **Schema evolution:** adding a search index field or changing a projection field type.
3. **New read model:** building a denormalized table for a new access pattern.
4. **Data corruption:** a subset of projection records is corrupted or missing.
5. **Consumer downtime:** a consumer stayed down long enough to accumulate backlog.
6. **Lost offsets:** a consumer must reinitialize checkpoints after verifying source state.
7. **Algorithm change:** recomputing rankings or segmentation under a new model version.
8. **Privacy/deletion:** propagating valid deletions into projections and exports.
9. **Region migration:** constructing derived replicas in a new cluster.
10. **Disaster recovery:** reconstructing read models after losing a reporting cluster.

Risk varies widely across cases. Rebuilding a search index from a complete product snapshot can be relatively straightforward; rebuilding a **financial ledger** from incomplete event history can be invalid. Before running a job, determine **whether it is rebuildable, from what source, and whether temporary skew is acceptable**.

## 5. Reference architecture: source, capture, log, consumers, and projections

~~~mermaid
flowchart LR
    API["Transactions"] --> DB["NoSQL source of truth"]
    DB --> CDC["CDC / Outbox capture"]
    CDC --> LOG["Durable event log / archive"]
    LOG --> LIVE["Live projection consumer"]
    LOG --> REPLAY["Replay / rebuild workers"]
    LIVE --> P1["Current projection v1"]
    REPLAY --> P2["New projection v2"]
    P1 --> R["Read API"]
    P2 -. "Cutover after verification" .-> R
~~~

The design separates two pipelines:

- **Live pipeline:** updates the user-facing derived projection with incoming changes.
- **Rebuild pipeline:** processes large historical volumes under rate limits, writing into a **separate target namespace** so the live version stays intact.

The rebuild path may read the same event log but must use a **separate consumer group, offsets/checkpoints, and concurrency settings**. Sharing a consumer group with the live pipeline and resetting offsets recklessly disrupts live tracking.

## 6. Correctness before speed

A rebuild is trustworthy only when it is:

- **Complete:** covers all required entities/events within scope.
- **Duplicate-safe in effect:** duplicate deliveries never inflate counts, charges, or duplicate records.
- **Properly ordered where required:** newer versions are never overwritten by stale events.
- **Deletion-accurate:** tombstones and deletes are reflected.
- **Semantically consistent:** computed using documented business rules and schema versions.
- **Progress-trackable:** exact checkpoints and watermarks are known at all times.
- **Recoverable:** mid-flight crashes resume without losing data.
- **Isolated:** rebuild load never degrades OLTP SLOs or live projections.
- **Auditable:** records the source, time range, code version, and operator.
- **Cutover-safe:** readers see the new projection only after validation passes.

**“The consumer processed all messages” does not prove the projection is right**: it may have started past expired retention, ignored poison events, or applied updates out of order.

## 7. Two main rebuild patterns: current state vs. event history

**Current-state projection rebuild:** reads each entity's current state (often via snapshot) and transforms it into the new schema. Fits product search over current documents, user profile views, or dashboards querying latest state only.

~~~text
Source snapshot at checkpoint S
  -> transform every current product
  -> write index product_v2
  -> replay changes after S
~~~

**History-based projection rebuild:** requires historical events/facts and computation rules. Fits revenue movements, ledger balances, funnels/cohorts, and audits.

~~~text
Event/fact log from business start
  -> consume in valid order
  -> apply business reducer v2
  -> build daily revenue facts
~~~

If you only have current state `REFUNDED`, you may not know when the order originally recognized revenue before being refunded. **Choose the replay source based on what information the projection needs**, not whichever store is easiest to scan.

## 8. Source data contract for replay

Illustrative event envelope:

~~~json
{
  "eventId": "evt-order-O1001-v8",
  "source": "orders-service",
  "aggregateType": "Order",
  "aggregateId": "O1001",
  "aggregateVersion": 8,
  "eventType": "ORDER_STATUS_CHANGED",
  "eventSchemaVersion": 2,
  "occurredAt": "2026-11-14T09:20:00Z",
  "committedAt": "2026-11-14T09:20:00.120Z",
  "payload": {
    "fromStatus": "PENDING",
    "toStatus": "CONFIRMED"
  }
}
~~~

Each field serves a distinct role:

- `eventId`: prevents applying the same event twice.
- `aggregateId`: scopes ordering and concurrency per business entity.
- `aggregateVersion`: identifies entity revision and enables gap detection when contiguous numbering is guaranteed by protocol.
- `eventSchemaVersion`: selects the matching parser/upcaster.
- `occurredAt`: business time, not necessarily commit order.
- `committedAt`: commit timestamp per source semantics; not automatically a global total order.
- `payload`: snapshot or delta? Does it hold enough fields to reconstruct target state?

Never assume `eventId` is always unique or `aggregateVersion` is always contiguous unless the producer contract guarantees it. **Rebuild correctness begins with the source contract**, not the number of consumers.

## 9. Full-state events vs. delta events must be handled differently

**Full-state event:**

~~~json
{
  "aggregateId": "O1001",
  "aggregateVersion": 8,
  "kind": "ORDER_SNAPSHOT",
  "value": {"status": "CONFIRMED", "totalMinor": 240000}
}
~~~

If the projection only tracks current state, you can **upsert whenever the incoming version is newer than stored**, provided the event holds all required fields and delete/tombstone semantics are explicit.

**Delta event:**

~~~json
{
  "aggregateId": "O1001",
  "aggregateVersion": 8,
  "kind": "ORDER_INCREMENT",
  "deltaMinor": 240000
}
~~~

Never skip v7 just because v8 arrived first: v8 may depend on state produced by v7. Delta processing requires **per-aggregate ordering, deduplication, and gap handling**, or a proven commutative and idempotent reducer.

A higher version number alone never proves lower versions can be skipped. Always know **whether the payload is a state snapshot or a history-dependent operation**.

## 10. Retention: how far back can you replay?

Before starting a job, verify:

~~~text
Required history:        since 2024-01-01
Earliest broker offset:  2026-11-10
Earliest CDC log:        2026-11-13
Old snapshot available:  2026-11-01
Business event archive:  2024-01-01 to present
~~~

If CDC retention spans only a few days while the rebuild requires data back to 2024, resetting consumer offsets accomplishes nothing. Options include:

- Replaying from a durable event archive.
- Bootstrapping from a valid snapshot, then replaying subsequent CDC events.
- Scanning the current source if the projection only needs current state.
- Reading historical fact tables/exports that still hold sufficient detail.
- Reconciling against the source and marking unrecoverable intervals explicitly.

If historical sources are missing and cannot be derived from current state, declare an **incomplete rebuild**. Never label a dashboard “final” when underlying history is missing.

## 11. Snapshot + CDC handoff: the hardest part of bootstrapping

Suppose a snapshot begins at T0 and takes 3 hours while live writes continue hitting the source. If you finish scanning first and **enable CDC afterward**, updates from those 3 hours can be lost.

~~~text
T0: Snapshot scan starts
T1: Order O42 changes from PENDING to CONFIRMED
T2: Snapshot reaches O42 (before or after write depending order)
T3: Snapshot completes
T4: Consumer starts CDC too late
~~~

You need an **overlap handoff anchor** between snapshot and change stream:

~~~mermaid
flowchart TD
    A["Capture checkpoint / log position S"] --> B["Establish snapshot semantics at S"]
    B --> C["Backfill rows/documents"]
    C --> D["Replay changes since S"]
    D --> E["Catch up to moving head"]
    E --> F["Validate and expose projection"]
~~~

Note: this diagram shows the **logical goal**, not a procedure applicable verbatim to every NoSQL engine. A globally consistent snapshot at S requires read-snapshot support or connector features. When scanning live data without point-in-time snapshot consistency, you need a versioning, offset, and merge protocol to avoid gaps or stale overwrites.

## 12. Snapshot/stream overlap window: four cases to test

| Scenario | What does the snapshot capture? | What does CDC contain? | Expected outcome |
|---|---|---|---|
| Unchanged entity | Stable state | No related event | One accurate record |
| Update before snapshot reads key | Possibly already new state | Update event replayed | Zero double-application |
| Update after snapshot reads key | Old state | New update event | Final state matches new version |
| Delete during snapshot | Present or absent | Tombstone/delete | Record is not resurrected |
| Insert after checkpoint | May or may not appear in scan | Create event | Exactly one entity exists |
| Multiple updates on same key | Snapshot sees one point | Multiple versions | No version regression, no lost delta |

**Overlap** situations can emit duplicate logical state. Projections built on full-state versioned upserts absorb duplicates far more easily than aggregates that “add on every event arrival.” Delta pipelines require explicit anti-double-counting logic.

## 13. Checkpoints and offsets: knowing how far you have progressed

A consumer typically tracks stream partition positions:

~~~json
{
  "rebuildId": "rebuild-order-v2-20261114",
  "source": "orders-cdc",
  "projectionVersion": "v2",
  "checkpoints": {
    "partition-0": 120045,
    "partition-1": 99234,
    "partition-2": 107115
  },
  "updatedAt": "2026-11-14T11:00:00Z"
}
~~~

**The checkpoint must reflect data durably applied to the projection**, not merely offsets polled or messages parsed. If checkpoints advance ahead of target writes, a process crash permanently drops events.

Safe execution order:

~~~text
Read event batch
  -> validate/order/dedup
  -> apply updates durably to projection
  -> commit processed IDs/version if needed
  -> only then advance checkpoint
~~~

When projection writes and checkpoints live in **two separate stores**, there is no automatic atomic transaction spanning both. Design for **at-least-once replay + idempotent consumers** so crashing after applying writes and before advancing checkpoints safely replays the batch without duplicate effects.

## 14. Crash matrix: where failure strikes vs. how replay behaves

Consider a consumer handling event E with ID `evt-1001`:

| Crash point | Projection updated? | Checkpoint advanced? | On restart |
|---|---|---|---|
| Before reading E | No | No | Reads E for the first time |
| After reading, before writing | No | No | Re-reads E |
| Projection written, checkpoint pending | Yes | No | E re-read; deduplication required |
| After write and checkpoint | Yes | Yes | Resumes at offset after E |
| Checkpoint before write | No | Yes | **Risk of permanently losing E's effect** |
| After updating one of two projections | Partial | Depends | Separate checkpoints/recovery needed |

A pipeline writing both Search and Reporting should never share a single “processed” checkpoint if Search can succeed while Reporting fails, unless an overarching protocol guarantees atomicity across both. Each projection should own an **independent rebuild job and checkpoint**.

### 14.1. At-least-once + idempotent effects

A broker may provide delivery guarantees within its own boundaries, yet the consumer writes to external databases or storage. Rebuilds must tolerate **the same event being replayed multiple times** without corrupting final state:

\[
\operatorname{apply}(\operatorname{apply}(S,E),E)
=
\operatorname{apply}(S,E).
\]

A version-checked `SET currentStatus=CONFIRMED` can be idempotent; `dailyRevenue += 100` is **not idempotent** without a deduplication ledger.

## 15. Idempotent projections using source versions

With full-state upserts, target record:

~~~json
{
  "orderId": "O1001",
  "status": "CONFIRMED",
  "totalMinor": 240000,
  "sourceVersion": 8,
  "projectionSchema": 2
}
~~~

Conceptual logic:

~~~text
if projection absent:
    insert subject to generation/tombstone protocol
else if incoming.sourceVersion > stored.sourceVersion:
    atomically replace projection fields + sourceVersion
else:
    ignore duplicate or stale update
~~~

The compare-and-replace check must execute **atomically within the consistency boundary** or sequentially per key. A naive `read version → compare → unconditional write` sequence still suffers race conditions under concurrent workers.

Explicit assumptions to state: source-assigned versions are monotonic and collision-free per aggregate, full-state events include all projection fields, and tombstones prevent old data resurrection. Scalar versions **do not capture concurrent forks** across independent writers; those require dedicated causal protocols.

## 16. Rebuilding aggregates: never double-count revenue

Suppose each `OrderConfirmed` event carries an amount of 240,000. If E arrives twice:

~~~text
dailyRevenue += 240000
dailyRevenue += 240000
~~~

Reports double-count revenue. Safer patterns include:

**A. Immutable facts keyed by unique event ID**

~~~text
confirmed_order_facts:
  eventId unique
  orderId
  amountMinor
  businessDate

Aggregate from:
  SUM(facts.amountMinor)
~~~

**B. Per-order contribution with delta computation**

~~~text
Before: O1001 contributes 0
After:  O1001 contributes 240000
Delta: +240000

On refund:
Before: contributes 240000
After:  contributes 0
Delta: -240000
~~~

Updating per-order contribution and aggregate totals requires **atomicity or reconciliation** if stored separately; a partial failure leaves totals skewed.

**C. Recompute from deduplicated facts:** rebuild the deduplicated fact table first, then compute aggregates in batch. More compute-intensive, yet cleanly decouples correctness from online increments.

Replaying `OrderConfirmed` **never implies calling the payment gateway a second time**. Rebuilds write only derived projections and must never trigger external business side effects by default.

## 17. Ordering, partitioning, and parallelism

Adding workers is unsafe if events require sequential execution:

~~~text
Partition P0: Order O1 versions 1,2,3,4
Partition P1: Order O2 versions 1,2,3
~~~

P0 and P1 can run in parallel when aggregates are independent. However, executing O1 v3 after v4 without a version guard regresses state.

- Partition by `aggregateId` when per-aggregate ordering is needed.
- Assign one active consumer per partition per broker semantics.
- Full-state snapshots can supersede older versions **if** the snapshot is complete.
- Delta events require strict gap detection and ordering.
- Scale partitions/consumers only within sink and source capacity limits.
- Cross-aggregate operations may still require separate transactions or reconciliation.

**Safe parallelism depends on conflict domains and reducer commutativity/idempotency**, not just CPU count.

### 17.1. Event time is not commit order

An event with an earlier `occurredAt` is not guaranteed to have committed earlier on another machine. Clock skew and delayed deliveries make event time unsuitable for establishing total order. Use per-aggregate sequences, source log positions, or causal metadata per contract when order matters. Broker partition ordering does not guarantee global ordering across partitions.

## 18. Deletes, TTLs, and tombstones must appear in replay

If snapshot S contains O3 and the source later deletes O3, the new projection must not retain O3 forever.

~~~json
{
  "eventId": "evt-delete-O3-v10",
  "aggregateId": "O3",
  "aggregateVersion": 10,
  "eventType": "ORDER_DELETED",
  "payload": {"deleted": true}
}
~~~

A versioned tombstone:

~~~text
O3 -> {deleted:true, sourceVersion:10}
~~~

blocks an older v8 snapshot from resurrecting the record. Before garbage-collecting tombstones, verify whether stale snapshot/replay records can still arrive late.

- Source deletes must map cleanly to sink deletes.
- TTL expiration has engine-specific CDC behavior; never assume it always emits a delete event.
- Privacy deletions must propagate to indexes, warehouses, and exports within policy scope.
- Soft deletes and hard deletes carry distinct semantics.
- Deletes occurring after a snapshot must appear in CDC replay.
- Replaying old archives must never unlawfully resurrect scrubbed PII.

## 19. Event schema evolution and business rule versions

Multi-year archives hold varying formats:

~~~json
{
  "eventSchemaVersion": 1,
  "eventType": "ORDER_CONFIRMED",
  "payload": {"total": "120.00", "currency": "USD"}
}
~~~

Newer format:

~~~json
{
  "eventSchemaVersion": 3,
  "eventType": "ORDER_CONFIRMED",
  "payload": {"totalMinor": 12000, "currency": "USD"}
}
~~~

Consumers need a clear pipeline:

~~~text
historical event
  -> identify schema version
  -> matching decoder
  -> upcast/normalize
  -> reducer version v3
  -> projection write
~~~

Use explicit decimal arithmetic instead of unchecked floating-point money conversions. Even if a schema stays unchanged, **revenue or refund rules** may evolve; projections should record the business rule/algorithm version to explain why a rebuild produces updated figures.

## 20. Poison events and whether skipping is ever allowed

An event with an unfamiliar schema or malformed payload can block processing. Options include:

1. **Halt the partition and alert** if the event is mandatory for correctness.
2. **Quarantine/DLQ** recording event ID, position, error class, and a safe payload reference.
3. **Fix the upcaster and replay** from the exact offset.
4. **Repair via source lookup** if the projection only needs current state and direct lookup supplies enough data.
5. **Intentional skip**, strictly when the contract permits gaps and results are explicitly tagged incomplete.

Never write `catch(Exception) {commitOffset();}` for critical data. On delta streams, skipping v7 and applying v8 corrupts final numbers.

**A DLQ only indicates unresolved work**—it does not make a projection complete. Never mark a reporting period FINAL while unresolved DLQ items fall within its closing scope.

## 21. Blue–green rebuilds: building the new projection side-by-side

Never drop a search index serving thousands of live users to rebuild it from scratch in place.

~~~text
orders_search_v1    <- current read traffic
orders_search_v2    <- rebuild workers

Rebuild v2:
  snapshot/backfill
  replay CDC to catch up
  compare/reconcile
  switch alias/routing
  continue live updates to v2
  keep v1 temporarily for rollback
~~~

Routing illustration:

~~~text
orders_search_current -> orders_search_v1
orders_search_next    -> orders_search_v2

After validation:
orders_search_current -> orders_search_v2
~~~

Benefits:

- Live reads stay on the proven version.
- Rebuild jobs can pause/retry without impacting v1.
- Shadow comparisons run at identical cutoffs.
- Routing rolls back cleanly while v1 continues receiving updates.

Trade-offs: storage headroom for two copies, transient double processing, and engine-specific alias/switch mechanics.

Switching an alias may be atomic inside a single engine, yet **it does not automatically make the whole distributed system atomic**: cached clients, pagination cursors, background jobs, or hard-coded index callers may continue hitting v1.

## 22. When is an in-place rebuild acceptable?

A small projection may be cleared and recreated in place when:

- Scheduled downtime exists or the API explicitly returns `REBUILDING`.
- Data volume is small and rebuild duration is verified in testing.
- No downstream consumers assume continuous completeness.
- Rollback, checkpoints, and idempotent replay exist.
- No live business invariants depend on the projection during rebuild.

For large projections, in-place rebuilds are dangerous:

~~~text
Delete derived collection.
Backfill 20%.
Admin API queries incomplete data as if complete.
~~~

If an in-place rebuild is unavoidable, **disable read serving or expose explicit incomplete status/watermarks**. Never let a “total revenue” dashboard present 20% partial figures without warning.

## 23. Cutover: criteria for shifting read traffic

Checklist:

1. v2 has completed full snapshot/backfill within scope.
2. CDC replayed from the handoff checkpoint up to the target watermark.
3. Zero unresolved gaps or DLQ items affect required scope.
4. Counts, sums, and fingerprints match the source at the **exact same cutoff**.
5. Query semantics, tenant scoping, authorization, and latency are verified.
6. Clients, cursors, and APIs are compatible with the new schema.
7. Post-switch, v2 continues ingesting live updates.
8. Routers/aliases switch cleanly per engine mechanics.
9. Monitor divergence, lag, p95/p99 latency, and errors post-cutover.
10. Retain v1 long enough to support policy rollback.

**Lag=0 alone never proves correctness:** a consumer can skip 100 poison events and still sit at the log head. Require **data reconciliation**, not offsets alone.

### 23.1. Watermark and cutover are distinct concepts

A watermark states up to what point data has been processed under a contract. Cutover is the **operational decision of which projection serves traffic**. A projection can catch up completely yet still fail authorization or aggregation checks; never cut over automatically just because a watermark advanced.

## 24. Rolling back a projection is not rolling back transactions

If v2 exhibits a bug, reverting traffic to v1 is safe only when:

- v1 remains healthy and up to date with live changes.
- No schema-breaking clients already depend on v2-only fields.
- Caches and cursors use generation tags so versions never mix.
- Source operational writes remain intact.
- Runbooks exist to resume/rebuild v2/v3 from a valid checkpoint.
- Faults are caught and rolled back before deleting v1.

A failed rebuild normally calls for **building projection v3 or fixing transforms**, not rewriting source transactional history arbitrarily.

## 25. Rebuild metadata and audit trails

Governance record example:

~~~json
{
  "rebuildId": "orders-search-v2-20261114",
  "projection": "orders_search_v2",
  "source": "orders-service",
  "scope": {"tenant": "t01", "from": "2025-01-01T00:00:00Z"},
  "algorithmVersion": "search-transform-2.3",
  "schemaVersion": 2,
  "snapshotId": "snapshot-20261114-01",
  "startingSourcePosition": {"p0": "12345", "p1": "9912"},
  "state": "RUNNING",
  "createdAt": "2026-11-14T10:00:00Z"
}
~~~

Record:

- Requester/approver and tenant scope.
- Source retention baseline, checkpoint, and snapshot ID.
- Code/reducer/schema versions and immutable build hash.
- Throttle/concurrency settings and capacity budget.
- Counts of processed, skipped, duplicate, retried, and quarantined events.
- Progress checkpoints, completeness, and watermark.
- Reconciliation outcome, cutover time, and rollback decisions.
- OLTP cost/impact observed during execution.

**Metadata proves execution progress**, not data correctness on its own.

## 26. Partial rebuilds: repairing only the affected slice

Not every bug demands replaying billions of events.

Examples:

- Revenue miscalculated for one SKU over 3 days: rebuild only affected facts and aggregates.
- Search mapping changed for all products: full reindex is appropriate.
- One projection shard missing keys: repair missing key ranges/partitions.
- Tenant migration: rebuild a single tenant with its own cutoff.
- Ranking model weight change: recompute features/rankings without re-copying raw events.

Partial rebuilds require **dependency closure**: updating SKU-B can shift top-20 rankings of other SKUs; fixing a revenue event must update related daily and monthly rollups. When an entity feeds multiple denormalized views, repair all affected views so they stay aligned.

Track scope explicitly and verify untouched slices; the goal is not minimal replay at any cost, but **replaying enough to satisfy the projection contract**.

## 27. Replaying an event log vs. scanning the source

**Log replay** works well when state transitions depend on events, offsets are seekable, and ordering matters. Its limits are retention and log completeness.

**Scanning the current source** fits current-state projections, yet carries risks:

- Scans consume read capacity, CPU, and disk I/O.
- Concurrent writes during the scan yield inconsistent views.
- Lost historical transitions cannot be reconstructed.
- Pagination/continuation tokens are not necessarily snapshot-consistent.
- Tombstones, TTLs, and deleted records are hard to infer from current state alone.
- Source scaling and partition skew can overheat specific shards.

In practice, **snapshot + CDC** combines both strengths: bootstrap current state, then catch up on recent changes—provided handoff anchors, versioning, and reconciliation are explicit.

## 28. Why must replay be rate-controlled?

The operational NoSQL store continues serving live traffic. An unthrottled rebuild can unleash tens of thousands of scans and index writes per second, saturating cluster CPU, disk I/O, memory, network, connection pools, or write capacity. Checkout APIs breach p99 SLOs even though the rebuild only reads past orders.

Throttle **source reads/s, bytes/s, CDC polling, sink writes/s, in-flight requests, retries, and fan-out**. A single `maxWorkers` knob protects none of these alone: each worker may issue hundreds of operations, and item sizes vary sharply.

## 29. Rate limits, concurrency limits, and deadlines differ

| Limit | Protects against | Does not automatically protect |
|---|---|---|
| 500 events/s | Event intake rate | Variable item sizes or write fan-out |
| 50 MiB/s | Network/disk bandwidth | Per-event CPU transform cost |
| 8 DB requests in-flight | Concurrency saturation | High QPS when calls return very fast |
| 5% retry budget | Retry storm amplification | Cost of a single expensive retry |
| 2 seconds/request | Individual attempt duration | Total CPU consumed within 2 seconds |
| 4 workers/partition | Excess thread parallelism | Ordering if same key updates concurrently |

Combine **rate + concurrency + timeouts** to bound work started, work running simultaneously, and resource hold duration.

In a stable system, Little's Law states:

\[
L=\lambda W.
\]

At 1,000 writes/s averaging 20 ms each, average in-flight requests are roughly `1,000 × 0.02 = 20`. This is not a p99 guarantee or exact connection limit: queueing, bursts, and retries alter dynamics.

## 30. Token bucket: a rate-limiting primitive

A token bucket holds capacity `B` and refills at `r` tokens/s; each operation consumes `c` tokens. When tokens run short, workers wait cancellably, reject, or pause. The bucket allows bursts up to `B`.

Example:

~~~text
Source request tokens:
  rate = 500 GETs/s
  burst capacity = 1000 GETs

Source byte tokens:
  rate = 20 MiB/s
  burst capacity = 40 MiB
~~~

A single source read may have to pass **both quotas**. With DynamoDB, token costs can track consumed read capacity units; with search indexes, track downstream writes generated per event.

Pseudocode:

~~~text
while running:
    if source or sink unhealthy:
        reduce rate / pause for cooldown
    else if tokens and concurrency slot available:
        read bounded batch
        apply idempotently
        checkpoint only after durable write
    else:
        wait with cancellation
~~~

Never advance offsets just to drain queues while the sink has not durably applied updates.

## 31. Multi-dimensional limits: one event can trigger many writes

One Order event may trigger a search index update, four line-item facts, two aggregates, and an activity log entry: **8 sink operations from 1 source event**.

Track source GET/s, bytes scanned, events parsed/s, transform CPU, sink writes/s, write capacity, fan-out ratio, retry attempts, throttling responses, in-flight calls, and queued bytes. Capping intake at 1,000 events/s fails if each expands into 8,000 writes/s.

## 32. Batching: amortize overhead without creating spikes

Tiny batches incur excessive round trips; oversized batches consume RAM, hold connections long, exceed payload caps, cause indexing spikes, amplify retry costs, and delay checkpoints.

Enforce simultaneously:

~~~text
maxRecordsPerBatch
maxBytesPerBatch
maxBatchBuildTime
maxConcurrentBatches
maxSourceRate
maxSinkRate
~~~

A batch of just 10 items can still hold a 100 MiB payload; therefore **both bytes and record counts** require upper bounds.

If 99 of 100 events succeed and 1 fails, retry the failed item or replay the entire batch **idempotently**; never advance checkpoints past a failing event if skipping corrupts a reducer. A sink “accepted” response does not guarantee durability or immediate search visibility across all APIs.

## 33. Backpressure: slow sink must slow down the poller

Suppose intake arrives at 10,000 events/s while the sink handles only 3,000/s. Without stopping the poller, queues grow by 7,000/s—reaching **25.2 million queued events in one hour**.

~~~mermaid
flowchart LR
    L["Durable log"] --> P["Bounded poller"]
    P --> Q["Bounded queue"]
    Q --> W["Bounded workers"]
    W --> S["Projection sink"]
    S -. "Throttling / latency" .-> W
    W -. "Pause / reduce intake" .-> P
~~~

When the queue nears capacity:

- Pause polling using connector/broker pause controls.
- Keep checkpoints at durably applied positions, never polled ones.
- Wait on slots/tokens with cancellation support.
- Never drop mandatory events just to free memory.
- Alert if source retention risks expiring before catch-up finishes.
- Switch to repair/snapshot recovery if log gaps occur.

**Backpressure prevents overload; it does not eliminate backlog on its own.** Draining backlog requires effective processing capacity greater than arrival rate.

## 34. Calculating backlog catch-up time

Suppose live traffic emits continuously:

\[
\lambda_{\mathrm{live}}=1.000\ \mathrm{events/s}.
\]

The rebuild consumer safely sustains:

\[
\mu_{\mathrm{rebuild}}=4.000\ \mathrm{events/s}.
\]

With an initial backlog `B=12,000,000` events, net drain rate under steady arrivals is:

\[
\mu_{\mathrm{rebuild}}-\lambda_{\mathrm{live}}
=3.000\ \mathrm{events/s}.
\]

\[
T_{\mathrm{catchup}}\approx
\frac{12.000.000}{3.000}=4.000\ \mathrm{s}
\approx66{,}7\ \mathrm{minutes}.
\]

Do not divide `12 million / 4,000` because **new events keep arriving during replay**. This simplified model omits retries, stalls, backfill overhead, and rate fluctuations.

If `\mu_{\mathrm{rebuild}}\leq\lambda_{\mathrm{live}}`, the backlog will never reach zero under steady load. Waiting longer will not help; you must safely add capacity, optimize reducers, change bootstrap strategy, or renegotiate acceptable lag.

### 34.1. Live and rebuild pipelines have separate capacity budgets

Live consumer v1 and rebuild v2 may share a broker while targeting different sinks. Never add v1's throughput to v2's capacity. Measure **effective apply throughput of projection v2**, alongside shared broker, source, and network limits plus incoming stream changes v2 must absorb.

## 35. Adaptive throttling based on OLTP health

A static rate of 2,000 reads/s may be harmless overnight yet harmful during peak checkout traffic or a node failover. Adapt rates based on:

- Transactional API p95/p99 latency and error rates.
- NoSQL source CPU, disk queues, read capacity, and throttling.
- Replica/CDC lag and source log retention headroom.
- Hot partitions and read pool wait times.
- Sink write p99, indexing queues, and compaction pressure.
- Replay retry amplification and queue depth.

Conceptual policy:

~~~text
if OLTP latency exceeds warning threshold:
    lower rebuild rate gradually
    hold reduction for cooldown period
else if source and sink healthy for several windows:
    increase rebuild rate slowly up to hard maximum

if hard source safety limit exceeded:
    pause rebuild intake, preserve checkpoints
~~~

Set thresholds from load tests. Apply **hysteresis, cooldowns, and smoothing** so workers do not oscillate synchronously up and down.

Never increase speed solely because lag grew large if the source is already overloaded; that worsens congestion.

## 36. Prioritizing transactional traffic and fair sharing

On multi-tenant or sharded NoSQL stores, cluster-wide caps alone are insufficient. Driving 1,000 reads/s against a **single hot partition** can still break traffic even with ample idle cluster headroom.

Layered throttling tiers:

1. Global cap protecting overall cluster budget.
2. Per-node/partition cap protecting hot owners.
3. Per-tenant cap preventing noisy neighbors.
4. Per-job cap preventing one rebuild from starving others.
5. Retry cap preventing error storms.
6. Concurrency cap limiting long-running simultaneous calls.
7. Dynamic cap responding to live health telemetry.

When multiple rebuild jobs run together, use weighted-fair scheduling so large backfills do not starve smaller critical jobs. Yet priority lanes must still honor quotas and cost tracking: a high-priority report must not scan primaries unboundedly.

## 37. Java: concurrency and rate limiter skeleton

An illustrative Java 17 example using a `Semaphore` to cap concurrent sink writes. QPS limiting is modeled via `TokenPermit`, which can wrap a token bucket or distributed rate limiter.

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;

public final class BoundedReplay {
    public interface TokenPermit {
        void acquire(long costUnits, Duration waitCap)
                throws InterruptedException;
    }

    public interface ProjectionWriter {
        void applyIdempotently(Event event) throws Exception;
    }

    public record Event(
        String eventId,
        String aggregateId,
        long version,
        byte[] payload
    ) {}

    private final Semaphore inFlight;
    private final TokenPermit sourceOrSinkRate;
    private final ProjectionWriter writer;

    public BoundedReplay(
            int maxConcurrentWrites,
            TokenPermit sourceOrSinkRate,
            ProjectionWriter writer) {
        if (maxConcurrentWrites < 1) {
            throw new IllegalArgumentException("maxConcurrentWrites");
        }
        this.inFlight = new Semaphore(maxConcurrentWrites);
        this.sourceOrSinkRate = sourceOrSinkRate;
        this.writer = writer;
    }

    public void process(Event event) throws Exception {
        // Cost=1 is illustrative only. Production requires bytes/WCU...
        sourceOrSinkRate.acquire(1L, Duration.ofSeconds(2));
        inFlight.acquire();
        try {
            writer.applyIdempotently(event);
        } finally {
            inFlight.release();
        }
    }
}
~~~

**Limitations:** calling `process` sequentially on one thread means the semaphore does not add parallelism. Across multiple workers, you must preserve per-aggregate ordering, checkpoint strictly after durable apply, support timeouts/cancellation, and release permits reliably on all exceptions. Acquiring a token before failing to secure a slot can waste quota; a production scheduler needs proper budget allocation and queueing.

This snippet demonstrates only two bounding mechanisms. **Do not treat it as a complete consumer**: it lacks source offset management, DLQ handling, retry policies, deduplication ledgers, and transactional projection commits.

## 38. Java: event version guard via conditional writes

A sink abstraction can provide:

~~~java
public interface VersionedProjectionStore {
    // Atomic: update only when stored version is lower.
    // Return false for stale/duplicate events.
    boolean upsertIfNewer(
            String aggregateId,
            long incomingVersion,
            byte[] canonicalView
    ) throws Exception;
}
~~~

Handler outline:

~~~java
public final class StateProjectionConsumer {
    private final VersionedProjectionStore store;

    public StateProjectionConsumer(VersionedProjectionStore store) {
        this.store = store;
    }

    public void onFullStateEvent(BoundedReplay.Event event)
            throws Exception {
        store.upsertIfNewer(
            event.aggregateId(),
            event.version(),
            event.payload()
        );
        // Advance offset only after the conditional write
        // has committed according to sink semantics.
    }
}
~~~

Use this only when the payload carries the **full projection state** and source versions are authoritative. If an event represents `IncrementRevenue(+100)`, never skip v7 and apply v8 as a snapshot. Instead, enforce sequential reducers, event ID deduplication, and gap detection.

### 38.1. Sink-side implementations

Engine-specific options include:

- MongoDB: conditional update/replace filtering on `version < incoming` or insert/upsert protocols handling unique-key races.
- DynamoDB: conditional writes `attribute_not_exists(version) OR version < :incoming` scoped to the item.
- Cassandra/ScyllaDB: LWT/CAS only where conditional overwrites are genuinely warranted under driver/consistency-level semantics.
- Search indexes: external versioning or optimistic concurrency control where the engine API supports them.
- Redis: atomic version checks via Lua scripts or transactions honoring key/slot semantics.

Never translate a SQL predicate mechanically across NoSQL engines; each engine differs in syntax, retry errors, and atomicity boundaries.

## 39. Pause/resume controls must preserve progress

An operator may trigger PAUSE during an OLTP p99 spike. Define exact behavior for:

- Events already polled and sitting in internal queues.
- Sink writes currently in flight.
- Partially committed batches.
- Unpersisted in-memory offsets.
- Temporary files/artifacts mid-write.
- Distributed leases and locks.
- Workers sleeping in retry backoff.
- Multi-node worker coordination.

State machine:

~~~mermaid
flowchart TD
    Q["QUEUED"] --> R["RUNNING"]
    R --> P["PAUSE_REQUESTED"]
    P --> D["DRAIN_INFLIGHT"]
    D --> S["PAUSED / durable checkpoint"]
    S --> R
    R --> F["FAILED_RETRYABLE"]
    F --> R
    R --> C["COMPLETED / validated"]
    S --> X["CANCELLED"]
~~~

**PAUSED does not mean checkpoints are safe** if uncommitted batches sit solely in memory. Either drain in-flight batches cleanly or discard uncommitted work and replay on resume; both are safe when idempotency and checkpoints hold.

## 40. Throttling source scans differs from throttling CDC replay

**Snapshot/backfill scans** compete directly with live reads for source CPU, IOPS, and RCUs. Rate limiters should govern source reads, bytes, and per-partition hot spots.

**CDC replay from a broker archive** mainly consumes broker egress, transform CPU, and sink writes. Direct source impact may be smaller, though shared connectors, network bandwidth, retention, or enrichment lookups can still contend.

| Phase | Resources typically requiring protection |
|---|---|
| Export source snapshot | DB read units, CPU/disk, network, snapshot retention |
| Download snapshot files | Object storage egress, workers, network |
| Parse/transform | CPU, memory, file descriptors |
| Consume historical log | Broker read throughput and retention |
| Write new projection | Sink writes, compaction, indexing |
| Catch up recent changes | Sink, broker, and any enrichment source lookups |
| Reconciliation lookups | DB reads, per-tenant/partition quotas |

Each phase warrants its own rate profile. Never treat an index-write limiter as proof that snapshot reads are gentle on the source.

## 41. Retries and exponential backoff with jitter

Transient errors—connection resets, throttling, leader elections, timeouts explicitly safe to retry—can be retried. Still:

- Never retry validation or schema errors indefinitely.
- Never reset overall job deadlines on each attempt.
- Never allow SDK auto-retries and application retries to multiply attempts exponentially.
- Never retry non-idempotent business side effects blindly.
- Preserve event ID and aggregate ID across attempts.
- Ensure checkpoints still reflect durable apply.
- Use backoff with jitter, bounded attempt counts, time budgets, and global retry tokens.

Example:

~~~text
Event evt-1001 write sink fails transiently.

attempt1 -> transient failure
wait 70 ms (jitter)
attempt2 -> throttle
wait 180 ms (jitter)
attempt3 -> success, then advance checkpoint

If budget exhausted -> pause/quarantine/alert.
~~~

Client-library permission to retry **does not guarantee** business safety. If post-timeout write status is UNKNOWN, sink idempotency and version guards must block duplicate effects.

## 42. Stop conditions based on resources and correctness

A rebuild should automatically throttle down or halt when:

- Source transactional p99 crosses safety limits.
- DB throttling, CPU, or disk pressure exceeds budget.
- CDC source retention headroom drops critically low.
- Sink rate-limiting persists while backlog grows uncontrollably.
- Queues or memory approach hard bounds.
- Schema/poison event rates exceed thresholds.
- Data validation divergence rises.
- Tenant or privacy policy violations appear.
- Operators cancel the job or the maintenance window closes.

Stop rules must record the **reason, last durable checkpoint, freshness impact, and resume steps**. Do not delete partially built v2 state on pause unless explicit cleanup is requested.

## 43. Phase-by-phase rate plan

Illustrative plan for building v2:

| Phase | Goal | Limits |
|---|---|---|
| Bootstrap | Read historical snapshot | Source read cap + per-shard limit |
| Bulk load | Load snapshot into sink | Sink bytes/s + worker concurrency |
| Catch-up | Replay CDC from checkpoint | Broker poll cap + sink write cap |
| Validation | Reconcile against source at cutoff | Bounded sampling/scans |
| Cutover | Shift readers | Prevent sudden source read spikes |
| Stabilization | Monitor live v2 | Standard consumer policy |
| Cleanup | Retire v1 and old artifacts | Storage/retention/access policies |

Optimal bulk-load settings differ from live catch-up: bulk loading may benefit from specialized ingest modes while live serving demands low latency. Changing modes depends on your engine and requires understanding recovery and visibility semantics.

## 44. MongoDB: change streams, resume tokens, and collection rebuilds

In MongoDB, change streams track mutations subject to cluster capabilities and configuration. A projection pipeline:

~~~text
MongoDB source collection
  -> snapshot/export for bootstrap
  -> change stream with resume position
  -> transformer
  -> reporting collection v2 / search index v2
~~~

Keep clear distinctions:

- **Resume tokens** resume streams within contract bounds; they do not replace an infinite historical archive.
- Resume capability depends on oplog/history retention and cluster topology.
- Full documents appear in change events only per specific lookup/configuration options; do not assume every event carries a complete snapshot.
- If live writes occur during scanning, use a consistent snapshot/stream handoff protocol.
- Collection drops/renames, invalidate events, or topology shifts require explicit driver-specific handling.
- Replaying into a MongoDB sink should use conditional version updates or unique keys for idempotency.
- Heavy index builds or aggregations on primaries slow OLTP; isolate heavy reporting onto dedicated clusters or projections.

Conceptual sink upsert **example** (not copy-paste complete for every schema):

~~~javascript
db.orders_projection_v2.updateOne(
  {
    _id: "O1001",
    sourceVersion: { $lt: 8 }
  },
  {
    $set: {
      status: "CONFIRMED",
      sourceVersion: 8,
      projectionSchema: 2
    }
  }
);
~~~

**Note:** this matches only when a document already exists with a lower version. Missing records, tombstones, unique keys, and concurrent workers require **explicit insert/upsert branches, transactions, or appropriate protocols**; do not treat this snippet as a full handler. On sharded collections, design shard keys and atomicity boundaries carefully.

## 45. DynamoDB: snapshots/exports, Streams, and derived replicas

In DynamoDB, rebuild paths depend on enabled features and table design:

- Table export/snapshot to S3 or controlled source scans.
- DynamoDB Streams for recent mutations within retention and stream view type.
- A durable event archive or outbox for multi-year history.
- Projections stored in separate tables, search engines, or warehouses.
- Conditional writes keyed on versions/idempotency to block regressions.

Model:

~~~text
DynamoDB Orders source
  -> snapshot/export at compatible point
  -> stream/archive changes after checkpoint
  -> process by item identity/version
  -> reporting sink with conditional update
~~~

Key considerations:

1. **Streams retention is finite**, never assuming coverage for months-long replay.
2. Snapshot exports and stream checkpoints need contract-compliant handoffs; identical wall-clock timestamps do not imply global atomic cutoffs.
3. GSIs carry distinct eventual/update semantics and are not equivalent to a full history log.
4. Direct parallel scans on production tables consume RCUs and risk starving live transactions.
5. Condition check failures caused by older incoming versions often indicate duplicate/stale events, not transient errors to retry forever.
6. Throttle hot tenants and partitions individually.

Conceptual conditional logic for a **full-state projection** with authoritative versions:

~~~text
Put item if no stored version or stored version < incoming version.
On duplicate:
  do not increment aggregate again.
On old version:
  skip after confirming source ordering semantics.
On gap in delta event:
  stop/buffer/reconcile.
~~~

Exact APIs, condition expressions, and transaction semantics depend on your SDK, table schema, and sink.

## 46. Cassandra/ScyllaDB: CDC is not a single universal API

The Cassandra/ScyllaDB family uses wide-partition models with CDC mechanisms varying across products, versions, connectors, and configurations. Never assume “enabling CDC gives a complete day-one replayable event store.”

Verify:

- How changes are captured from commit logs or engine-specific CDC paths.
- Whether records can be lost if connectors stay down too long.
- Retention and storage budgets for CDC artifacts.
- Partition-key routing and read/write consistency levels at source and sink.
- How updates, tombstones, and TTL expirations are represented.
- Whether duplicate captures occur and whether event IDs/versions suffice for deduplication.
- Whether token-range source scans are needed for bootstrapping.
- Whether backfills trigger heavy tombstone scans or compaction pressure.

Queries scoped to partition keys are efficient, whereas full-table reprocessing is heavy. Token-range scans throttled per node can feed separate read models or analytics stores. Where reliable historical replay is unsupported natively, design an **application outbox/event log** upfront or recover from durable snapshots and facts.

## 47. Redis: do not treat cache notifications as a durable replay log

Redis commonly serves as a **derived data target**: hot product views, leaderboards, or counters. If Redis flushes, external sources, outboxes, or streams must be capable of repopulating it whenever rebuildability is expected.

Never rely on keyspace notifications as a durable event log for post-outage replay. Pub/sub notifications drop when consumers disconnect; TTL expirations and failovers cannot substitute for persisted history.

Cache rebuild pattern:

~~~text
Durable source / event archive
  -> bounded backfill
  -> Redis keys with generation prefix + TTL
  -> health/coverage checks
  -> switch application cache namespace
~~~

Namespace example:

~~~text
hot-products:g1:t01:SKU-A
hot-products:g2:t01:SKU-A

Before cutover:
  readers use generation g1
Rebuild:
  fill g2 with selected hot keys
After cutover:
  readers use g2, retire g1 by TTL
~~~

Avoid prewarming an entire database into Redis if the working set is small; guard source reads and Redis memory/eviction limits. Never rely on cached inventory counts as final stock confirmation.

## 48. Search indexes: reindexing, aliases, and visibility lag

A search engine typically distinguishes:

- Write/indexing acknowledgment.
- Refresh/visibility intervals occurring later than write acknowledgment.
- Bulk indexing APIs and per-item errors.
- Mapping/analyzer changes requiring a brand-new index generation.
- Alias/routing swaps for blue–green cutover where supported.
- Shard routing, heap pressure, indexing queues, and segment merges.

Plan:

~~~text
orders_v1 -> serves traffic
orders_v2 -> receives backfill
orders_v2 -> catches up CDC
orders_v2 -> refresh/validate visibility
alias switch: orders_current -> orders_v2
orders_v1 retained for rollback
~~~

Never cut over solely on “100% bulk requests accepted”; verify **search visibility, representative queries, delete propagation, tenant filters, and document counts at the same cutoff**. Bulk responses can contain partial failures that require per-item handling.

When one source record maps into multiple search documents, use deterministic document IDs so replays never generate duplicates.

## 49. Multiple sinks receiving the same event: never share checkpoints recklessly

A single event may feed:

~~~text
Order event E
  -> search index
  -> reporting facts
  -> recommendation features
  -> cache invalidation
~~~

Each consumer runs different logic, speed, code versions, and failure modes. Updating Search successfully says nothing about whether Reporting or the Feature Store succeeded.

Design practices:

- Independent consumer groups and checkpoints per projection.
- Separate versioned transformations.
- Per-sink lag, watermarks, and DLQs.
- Source retention/archive sized for the slowest required consumer.
- Combined fan-out cost budgets when multiple projections rebuild concurrently.
- Ability to pause non-critical consumers without halting core transactions, per durability contracts.

Guaranteeing **atomic multi-sink updates** for a single event is substantially harder and usually demands explicit protocols and reconciliation rather than assuming broker ACKs solve it.

## 50. Security, tenant isolation, and deleted data

Replaying old archives can resurface data deleted upstream for privacy or retention compliance. Rebuilds must enforce:

1. Tenant isolation across sources, archives, and sinks.
2. Operator authorization for accessing historical payloads.
3. Encryption, secret management, and access audit logs.
4. PII masking/redaction in derived outputs.
5. Delete/tombstone propagation even when older snapshots still contain deleted items.
6. Retention, consent, and legal-hold rules.
7. Never writing sensitive raw payloads into plaintext DLQs or logs.
8. Applying retention rules to artifact exports and index backups as well.
9. Ensuring single-tenant rebuilds never leak cross-tenant rows via partition scans.
10. Verifying search filters and row-level permissions prior to cutover.

**A technically “complete” rebuild can still violate law or security policy if it resurrects prohibited data.** Projection correctness includes deletions and access boundaries.

## 51. Metrics: progress, throughput, lag, and correctness

A dashboard showing only `eventsProcessed/s` is blind: jobs can run fast while silently dropping poison events or overloading the source.

| Metric | Question answered |
|---|---|
| Source records/s, bytes/s | How fast are we reading the source? |
| Sink writes/s, applied records/s | Actual durable target write progress |
| Backlog count, oldest unprocessed event age | How far behind head are we? |
| Per-partition durable checkpoint | Where can we resume safely? |
| Snapshot keys/pages done | How far has backfill progressed? |
| Duplicate/skipped events | Are we reprocessing duplicates or dropping data? |
| Out-of-order/gap count | Are sequences and ordering intact? |
| Retry, DLQ, and schema errors | Which slice is failing? |
| Missing IDs/totals/fingerprints | Does the projection match the source? |
| Watermark per source/scope | Up to what point is data safe to expose? |
| OLTP p95/p99, throttling, pool wait | Is the rebuild hurting live transactions? |
| Sink p99, queue, compaction | Is the target overloaded? |
| Worker CPU/RAM, in-flight, queue bytes | Are workers risking OOM? |
| Cost/read units/egress | What resources are being consumed? |
| PII/privacy violations | Any authorization breach or resurrected deletions? |

**Lag count differs from lag time:** two partitions both holding 10,000 events could lag by 3 hours or 2 seconds. Monitor counts, event ages, and watermarks together.

Net-drain-rate ETAs are **conditional estimates**, never promises.

## 52. Reconciliation at the exact same cutoff

Select a well-defined cutoff C:

~~~text
Source confirmed IDs at cutoff C:
  O1, O2, O3, O4

Projection v2 IDs at cutoff C:
  O1, O2, O4

Missing: O3
Unexpected: none
~~~

Validation checks:

- Counts grouped by tenant, day, and partition.
- Unique IDs and source versions.
- Hashes/fingerprints over critical fields.
- Amount and quantity sums under exact business rules.
- Tombstone and deletion coverage.
- Valid state transitions.
- Key query comparisons across v1, v2, and source.
- DLQ items and gaps within publication scope.
- Tenant filters, masking, and permissions.

If the source already created O5 after C while v2 has not received it yet, do not flag “missing” across mismatched cutoffs. Conversely, if O3 before C disappeared, lag=0 cannot fix the data loss.

### 52.1. Sampling vs. full reconciliation

- Full key comparisons provide strong coverage at higher read cost.
- Sampling accelerates canary verification while potentially missing rare defects.
- Chunked checksums cut transfer size but require canonical normalization and clear collision assumptions.
- Aggregate sums can match even if offsetting IDs are missing and duplicated.
- Period-end financial closes demand stricter validation than operational dashboards.

Reconciliation itself is a **source read workload** and must be throttled.

## 53. Fault injection: proving safe restarts

Test strictly in authorized non-production environments:

~~~text
T0: Start rebuild from snapshot S.
T1: Apply event E.
T2: Kill worker after sink commit, before checkpoint.
T3: Restart and reread E.
T4: Verify idempotent effect.
T5: Inject sink throttling.
T6: Verify poller backpressure and bounded memory.
T7: Pause with in-flight batch.
T8: Resume from durable checkpoint.
T9: Inject out-of-order event and delete.
T10: Reconcile at cutoff C.
~~~

Acceptance criteria:

1. Zero lost event effects after crashes.
2. Duplicates never double-count.
3. Checkpoints never outpace durably applied positions.
4. Stale full-state events never overwrite newer versions.
5. Delta gaps are detected.
6. Deleted records are never resurrected by old snapshots.
7. Throttling reduces intake rather than letting queues grow unboundedly.
8. Pause/resume preserves ordering guarantees.
9. OLTP p99 remains within safety budgets.
10. Log gaps or exhausted retention raise explicit errors/recovery workflows.
11. Tenant and privacy boundaries hold.
12. Read routing rolls back cleanly if v2 breaks contract.

Never kill production nodes arbitrarily during drills without approved procedures and risk controls.

## 54. Exercise A — Bootstrapping snapshot and CDC

Snapshot S:

~~~text
O1 v4 CONFIRMED
O2 v7 PENDING
O3 v2 CONFIRMED

CDC after S:
O1 v5 REFUNDED
O4 v1 CREATED
O2 v8 CONFIRMED
O3 v3 DELETED
~~~

Tasks:

1. Initialize the projection from S.
2. Design `sourceVersion`/idempotency for each record.
3. Replay CDC preserving per-Order order.
4. Determine final states for O1, O2, O3, O4.
5. Handle O1 v5 arriving twice.
6. Prevent snapshot O2 v7 from overwriting O2 v8.
7. Prevent O3 tombstone from being resurrected by old snapshots.
8. If offsets are lost, identify which source/handoff enables recovery.
9. Define a cutoff to reconcile the `CONFIRMED` count.
10. Design progress/duplicates/errors/watermark reporting.

Under valid full-state versioned protocols: O1 is REFUNDED v5, O2 is CONFIRMED v8, O3 is deleted v3, and O4 is CREATED v1. For delta events, use sequential reducers and gap handling rather than jumping directly to higher versions.

## 55. Exercise B — Calculating quotas and catch-up time

~~~text
Live events:               1.500/s
Backlog at start:       9.000.000
Sink processing cap:        6.000 events/s
Source replay cap:          4.500 events/s
Worker pool cap:             32 concurrent calls
~~~

Tasks:

1. Identify upper-bound throughput when the source cap is below the sink cap.
2. Compute the net backlog drain rate.
3. Compute ETA assuming constant rates.
4. During peak hours, if replay cap drops to 2,000/s, what is the net drain rate?
5. What happens if live arrivals rise to 2,500/s?
6. If each event generates 3 writes on average, recalculate required sink QPS.
7. When p99 event size reaches 1 MiB, why is events/s insufficient?
8. Choose token bucket burst capacity and explain the trade-off.
9. Add per-tenant quotas to the design.
10. Explain why scaling workers unboundedly fails when lag is large.

This is an idealized arithmetic model. Effective rates may be lower due to retries, fan-out, CPU, and shared-resource contention.

## 56. Exercise C — Crash between write and checkpoint

~~~text
Offset=100: event E100
Consumer applies +100 to dailyRevenue
Worker crashes
Checkpoint remains at offset=99
Restart reads E100 again
~~~

Tasks:

1. Explain why revenue can be added twice.
2. Design an `eventId` ledger with uniqueness guarantees.
3. Propose a transaction updating ledger + aggregate where the sink supports it.
4. Without multi-record transactions, explain how immutable facts + recomputation work.
5. Handle sink ACK timeouts where the write actually committed.
6. Determine when checkpoint offset=100 may safely persist.
7. Explain how to handle E101 arriving before E100 for the same aggregate.
8. If E100 fails schema validation, is routing to DLQ enough?
9. Write a repeated-restart test verifying zero double-counting.
10. Identify a metric detecting when checkpoints outpace durably applied facts.

## 57. Exercise D — Protecting OLTP while rebuilding a search index

A NoSQL system has:

~~~text
OLTP checkout p99 SLO:             300 ms
Baseline checkout p99:             180 ms
Source read capacity usable:   12.000 operations/s
Transaction read load:           8.000 operations/s

Rebuild job:
  wants 20.000 source reads/s
  emits 3 sink writes/source read
  has 48 worker threads
~~~

Tasks:

1. Explain why running uncapped at 20,000 reads/s overloads the system.
2. Set a source read budget leaving headroom rather than consuming 100% of remaining capacity.
3. Cap sink writes/s accounting for write fan-out.
4. Select per-partition rate and worker concurrency caps.
5. Design adaptive rate reduction when checkout p99 crosses warning thresholds.
6. Decide whether the rebuild should pause or continue during a source node failover.
7. Prioritize actions if replay backlog grows during peak traffic.
8. Design snapshot/CDC handoff so no fresh updates are dropped.
9. Choose cutover criteria for index v2.
10. Plan rollback if v2 query latency degrades compared to v1 after switching.
11. Identify metrics verifying deleted privacy records are not rewritten.
12. If source read quotas block catch-up, propose alternative bootstrap strategies.

Success is not maximum rebuild speed, but **a complete projection meeting accuracy and cost targets while checkout stays within SLO**.

## 58. Runbook: when replay triggers timeouts or corrupted v2 data

Incident snapshot:

~~~text
Checkout p99:          180 ms -> 950 ms
Source read throttle:  0.2% -> 18%
Rebuild scan QPS:      0 -> 16.000
Sink batch retry:      1.1 -> 3.8 attempts/item
CDC oldest lag:        2 min -> 45 min
~~~

Procedure:

1. **Identify scope:** which source table/shard, tenants, rebuild job, and versions?
2. **Protect live transactions first:** throttle down or pause replay source reads; never weaken consistency to rescue throughput.
3. **Preserve checkpoints:** stop intake or drain in-flight batches safely; never advance offsets prior to durable apply.
4. **Stop retry storms:** inspect SDK/application retry multipliers and backoff/jitter.
5. **Pinpoint bottlenecks:** check source IOPS/CPU, connection pool waits, hot partitions, sink indexing backlog, and broker egress.
6. **Check data correctness:** determine if mismatches stem from different cutoffs, schema bugs, duplicates, or gaps.
7. **Isolate broken projections:** abort cutover; if already switched, roll back routing while v1 stays valid.
8. **Address poison/DLQ items:** fix decoders/transforms and replay from proper checkpoints; never skip silently.
9. **Check retention headroom:** if CDC logs approach expiry, prepare snapshot/archive recovery rather than merely retrying faster.
10. **Ramp up gradually:** restore rate step-by-step using metrics and cooldowns instead of maxing workers immediately.
11. **Reconcile at cutoff:** verify key counts, versions, sums, and tombstones.
12. **Document incident:** capture root cause, data impact, checkpoint state, remediation work, and added guardrails.

Distinguish **short-term mitigations** (pausing, rate limiting, lowering concurrency) from **structural fixes** (offloading snapshots to isolated replicas/clusters, extending event retention, idempotent sinks, or refining data models). Never simply raise timeouts and hope the rebuild finishes.

### 58.1. When source retention expires before catch-up finishes

If the earliest available CDC position moves past the consumer checkpoint:

- Stop declaring the projection complete.
- Mark the exact gap and impacted scope.
- Locate archived logs or fact stores holding complete data.
- For current-state projections, take a fresh snapshot and re-bootstrap via valid handoff.
- For history-based projections needing lost events, determine whether external authoritative sources can recover them; otherwise declare the limitation clearly.
- Never jump offsets silently to “latest” and pretend prior history was processed.

This represents **loss of replayability**, not merely a transient timeout.

## 59. Common misconceptions

| Misconception | Why it fails | Correct approach |
|---|---|---|
| “CDC stores all history forever” | Capture scope and retention are bounded | Event archive or snapshot+CDC |
| “Replay means re-running business side effects” | Double charges, duplicate emails, holds | Update read models only; enforce idempotency |
| “Resetting offsets finishes a rebuild” | Data older than retention may be gone | Check earliest retained position |
| “Scan first, enable CDC afterward” | Creates a window of lost updates | Snapshot/stream handoff protocol |
| “Event ID uniqueness needs no checking” | Producers can bug out or collide | Explicit contract + dedup constraints |
| “Broker exactly-once covers every sink” | External DB boundaries differ | Idempotent writes and durable checkpoints |
| “Higher event versions supersede all lower ones” | Deltas need intermediate effects | Separate full-state from delta handling |
| “Timestamps establish total event order” | Clock skew and partition differences | Per-aggregate versions / causality |
| “Write ACK means safe to advance checkpoint” | Sink durability/visibility may lag | Clear ACK semantics |
| “Committing offsets before writes is faster” | Crashes permanently drop effects | Apply durably first, then checkpoint |
| “Moving to DLQ means data is handled” | Failed events remain unprocessed | Repair, replay, or mark incomplete |
| “Deleting records eliminates need for tombstones” | Old snapshots can resurrect records | Versioned deletion markers |
| “Matching document counts proves accuracy” | Records can be stale or duplicated | Verify IDs, versions, sums at cutoff |
| “Lag=0 means everything is right” | Poison events might have been skipped | Data reconciliation |
| “Backfilling directly into live index is fine” | Readers observe 20%-complete results | Blue–green or explicit unavailable state |
| “Switching aliases clears every client cache” | Multiple layers hold stale state | Cache generations and invalidation |
| “Adding more workers always speeds things up” | Breaks ordering, hits throttles/contention | Bounded rate + concurrency |
| “Capping events/s protects the sink” | Payload sizes and fan-out vary widely | Limit bytes/s, writes/s, read units |
| “Concurrency limits replace rate limits” | Fast calls still spike QPS | Enforce both together |
| “Larger batches are always better” | RAM spikes and costly partial retries | Cap both record counts and bytes |
| “Drop queued events when full for speed” | Produces incomplete projections | Backpressure and durable backlog |
| “One static rate works at all hours” | Live OLTP load shifts constantly | Adaptive safety throttling |
| “Waiting longer clears any backlog” | Net drain rate can be ≤ 0 | Add safe capacity or change strategy |
| “Broker lag only concerns the consumer” | Retention expiry destroys replayability | Monitor oldest event age/headroom |
| “Source snapshots are always globally consistent” | Engines have snapshot limits | Explicit handoff protocol |
| “Analytics can scan any tenant freely” | Violates privacy and isolation | Enforce RBAC, tenant scope, audits |
| “Old archives can always be replayed freely” | May hold deleted user records | Honor deletions and retention policies |
| “Rolling back a projection rolls back orders” | Operational writes already committed | Switch read routing; leave source intact |
| “Empty sink? Just start at latest offset” | Skips all required historical records | Bootstrap full history first |

## 60. Self-check questions

1. How do replay and rebuild differ conceptually?
2. What kinds of derived data exist in a system?
3. Why is CDC different from event sourcing?
4. Across which boundary does the transactional outbox solve integration issues?
5. How does short log retention affect historical replay?
6. When is a current-state snapshot sufficient for rebuilding a projection?
7. When is full event history required instead of latest documents?
8. Why do snapshot and CDC require a handoff checkpoint?
9. What breaks if updates occur between a snapshot scan and CDC subscription?
10. How do full-state and delta events behave differently when arriving out of order?
11. What roles do `eventId`, `aggregateVersion`, and `eventSchemaVersion` each play?
12. Should checkpoints be persisted before or after durable projection applies?
13. Why does at-least-once delivery require an idempotent sink?
14. What happens if a worker crashes after writing the sink but before checkpointing?
15. Is an incremental revenue update idempotent without a deduplication ledger?
16. When replaying `OrderConfirmed`, should the payment provider be called again?
17. How does per-aggregate ordering differ from global ordering?
18. What do tombstones prevent?
19. Does TTL expiration always emit a CDC delete event?
20. How should a schema upcaster handle legacy events?
21. How should poison events be quarantined?
22. Do unresolved DLQ items prevent labeling a period FINAL?
23. How does a blue–green rebuild differ from an in-place rebuild?
24. Beyond `lag=0`, what checks must pass before cutover?
25. Does rolling back read routing alter transactional source records?
26. Why must partial rebuilds account for dependency closure?
27. How do rate limiting and concurrency limiting differ?
28. What are the two main configuration parameters of a token bucket?
29. Why is events/s insufficient to protect a sink?
30. Why must batch limits bound both record counts and bytes?
31. What should backpressure do when queues fill up?
32. What condition is required for backlog to shrink?
33. Why must live arrival rate be subtracted from rebuild throughput when estimating catch-up?
34. Which telemetry signals drive adaptive throttling?
35. When OLTP p99 rises, should you add more replay workers?
36. How should pause requests handle in-flight batches?
37. How does throttling source scans differ from throttling CDC replay?
38. What problems do per-tenant and per-partition throttles prevent?
39. Does a MongoDB resume token replace a long-term event archive?
40. Does DynamoDB Streams retain history indefinitely by default?
41. Are Redis keyspace notifications a durable event log?
42. Once Search acknowledges a bulk write, is new data guaranteed visible to queries immediately?
43. Why should Search and Reporting maintain separate checkpoints?
44. What error does reconciling at the exact same cutoff prevent?
45. How must teams respond when source CDC retention expires before catch-up completes?

## 61. Summary: accurate data first, throughput within budget second

**Replay** reprocesses persisted data or events; **rebuild** constructs a fresh derived state from an authoritative source. In CDC-backed NoSQL architectures, both must be engineered as **checkpointed, versioned, access-controlled, budget-bounded data workflows**—never ad-hoc scripts scanning everything and blasting writes as fast as possible.

Operational sequence:

~~~text
1. Identify the target projection, authoritative source, and true history required.
2. Distinguish event stores, CDC retention, snapshots, and long-term archives.
3. Construct gap-free snapshot+stream handoffs.
4. Design eventId, versions, schema upcasting, and tombstones.
5. Apply projections idempotently; advance checkpoints only after durable writes.
6. Preserve per-aggregate ordering and handle delta gaps.
7. Build v2 in an isolated namespace whenever live traffic must stay uninterrupted.
8. Bound source reads, sink writes, bytes/s, in-flight calls, and retries.
9. Implement backpressure, pause/resume, and OLTP-aware adaptive throttling.
10. Monitor net backlog drain, retention headroom, DLQs, and watermarks.
11. Reconcile at identical cutoffs and verify access controls and deletions.
12. Cut over safely, retain rollback paths, and retire legacy artifacts per retention rules.
~~~

A successful rebuild meets **three conditions together**: derived data is **complete and accurate**, pipelines **recover cleanly across crashes and retries**, and processing load **keeps transactional sources inside safety budgets**. Prioritizing correctness, adapting load to live capacity, and recording reconciliation evidence make replay a dependable operational discipline rather than a production hazard.









