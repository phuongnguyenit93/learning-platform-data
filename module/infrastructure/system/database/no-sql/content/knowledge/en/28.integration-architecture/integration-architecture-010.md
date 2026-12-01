# Isolating Administrative or Reporting Queries from Transactional Load

An e-commerce application uses NoSQL to process orders, reserve inventory, and update payment statuses. Transactional APIs typically read a few records by key and respond in tens of milliseconds. At month-end, an administrator opens a report of "all orders over the past 18 months," grouped by product and status. The reporting query scans millions of records, decodes huge volumes of data, sorts, and aggregates; soon the payment API starts timing out even without a spike in shoppers.

This problem appears whenever **administrative or analytical workloads** share critical resources with **online transactional/operational workloads**. In NoSQL, a wide scan can consume read capacity, CPU, disk I/O, cache, connection pools, coordinator threads, and replication bandwidth. Consequently, "putting reports on a separate endpoint" is not enough; you need **isolation at the right resource layers and data contracts**.

This lesson belongs to the **Integration and Architecture** chapter of **Database No SQL**. It walks from identifying workloads, choosing read/reporting architectures, CDC and read models, consistency and freshness boundaries, security authorization, and load limits, to engine-specific designs across NoSQL families and verifying that reporting never violates transactional SLOs.

**Scope of examples:** throughput figures, latencies, sizes, prices, and limits shown here **are not product guarantees**. Read replicas, change streams, exports, scans, query consistency, and workload management depend on the exact engine, release, configuration, managed service, and topology. Always measure and verify documentation for your deployed system.

## 1. Why Do Transactions and Reporting Have Conflicting Characteristics?

Typical transactional load:

- Many small requests, usually reading/writing one key, one aggregate, or a few partitions.
- Demands low p95/p99 latency and fresh enough results for accurate business decisions.
- Must enforce invariants: an Order cannot transition state arbitrarily; inventory never goes negative; an idempotency key never applies twice.
- Runs continuously, sensitive to contention and tail latency.

Typical administrative/reporting load:

- Fewer users, yet each request may read massive volumes of data.
- Filters by time, groups, aggregates, computes statistics, or exports CSV/Parquet.
- Usually tolerates refresh lag of seconds, minutes, or hours depending on purpose.
- Can use snapshots or materialized views rather than reading the transactional source directly.
- Includes scheduled batch jobs alongside repeated interactive dashboards.

| Attribute | Online transactions | Admin / reporting |
|---|---|---|
| Data access | Point lookups, bounded ranges, conditional writes | Wide scans/ranges, joins/aggregations |
| Desired latency | Typically low with strict p99 SLO | Often seconds or async jobs |
| Consistency | Tied to invariants and operations | Typically needs snapshots / declared freshness |
| Load shape | Many small calls | Fewer calls with heavy per-call work |
| Predictability | Relatively bounded by API contracts | Varies widely by filters and ad hoc queries |
| Overload impact | Breaks checkout, access control, reservations | Reports run slow or lag |
| Service priority | Typically the critical path | Can be deferred, batched, or degraded |
| Data layout | Modeled around aggregates and write paths | Modeled around analytics and multi-dimensional reads |

Not every "admin" endpoint is heavy. An admin looking up an Order by ID is still a point read. Conversely, a customer-facing "export 5-year history" endpoint is a reporting workload. **Classify by query behavior and impact**, not solely by caller role.

## 2. How Can One Report Cause Bottlenecks?

Suppose a 12-node NoSQL cluster has one hot shard and live business APIs. A report runs:

~~~text
Admin UI
  -> GET /admin/report?from=...
  -> scan all orders
  -> group by status/product
  -> sort + export 2 GiB CSV
~~~

It can contend with transactions across:

1. **CPU:** decoding, filtering, aggregating, serializing outputs.
2. **Disk I/O:** reading cold data, triggering page faults, starving background compaction.
3. **Memory/cache:** scans evict hot pages needed by point reads.
4. **Network:** shipping millions of documents between nodes or back to the app.
5. **Read capacity / quotas:** throttling a table or partition.
6. **Thread/connection pools:** reports holding connections open for minutes.
7. **Coordinators / shard leaders:** fan-out across partitions overloading coordinating nodes.
8. **Indexes:** unindexed queries triggering massive record scans.
9. **Replication:** heavy reads/exports/snapshots affecting log retention, replica replay, or shared disks.
10. **Cloud spend:** inflated read units, data transfer, projection storage, and CPU.

A "read-only" report can still slow down writes: CPU, disk, and cache are shared resources, and some engines also maintain coordinator/lock metadata or transaction snapshots for queries. **Read-only does not mean zero impact.**

## 3. Define Isolation Goals Before Picking Technology

Express the goal as a measurable contract:

> While one or more reports execute concurrently, the Checkout API continues meeting its p99 latency SLO and target success rate; reports may slow down or queue, yet must never starve the transactional path of resources.

Questions to answer:

- Which APIs/operations hold absolute priority?
- How many reports can run concurrently?
- How large is the dataset, and how fast does it grow daily?
- Do reports need 1-second, 1-minute, or T+1 day freshness?
- Do reports need snapshots consistent with multi-record transactions?
- Are outputs driving money/inventory decisions or merely showing trends?
- How are transactional p95/p99 targets measured while reports run?
- If the cluster loses a node or AZ, must reports keep running?
- Who is authorized to query, and can they view sensitive or multi-tenant data?
- Is "report queued" or downloading a file after job completion acceptable?

**"Do not affect transactional load" is a resource and SLO objective, not just a neat architecture diagram.**

## 4. Different Levels of Isolation

Isolation can be applied across multiple layers:

| Layer | Mechanism | Benefits | Limitations |
|---|---|---|---|
| API | Dedicated endpoints/worker pools | Easy concurrency and deadline control | Still shares the DB |
| Query | Filters, indexes, limits, bounded scans | Cuts per-request work | Does not eliminate shared resources |
| Connection | Separate pool with quotas | Reports cannot exhaust transaction connections | DB CPU/I/O still shared |
| Scheduling | Job queues and priorities | Prevents overlapping reports; allows deferral | Multiple heavy jobs still strain DB |
| Replica | Read from secondary/read replicas | Offloads part of primary read work | Replication, storage, network may still overlap |
| Node/cluster | Dedicated analytics nodes/replica group/DC | Stronger CPU/disk/memory isolation | Replication lag, cost, failover nuances |
| Data | CDC → reporting store | Query-matched schema; separates read compute | Event pipeline, lag, reconciliation |
| Warehouse/lake | Batch/stream load + columnar compute | Large analytics, joins, BI | Freshness lag and ETL operations |
| Organizational | RBAC, tenant quotas, audits, cost attribution | Governs users and queries | Does not replace physical isolation |

Layers can combine. Even **CDC to a warehouse** needs concurrent SQL job limits, tenant access controls, and cost quotas. Even a **dedicated read replica** needs timeouts and lag monitoring.

## 5. Three-Path Read Architecture: Commands, Operational Queries, and Analytics

A reference diagram:

~~~mermaid
flowchart LR
    U["Client app"] --> A["Transaction API"]
    A --> P["NoSQL source / write model"]
    P --> E["CDC / Outbox / Export"]
    E --> R["Reporting projection"]
    E --> W["Warehouse / Data lake"]
    M["Admin console"] --> Q["Admin API / Job queue"]
    Q --> R
    Q --> W
    Q -. "Controlled point lookup" .-> P
~~~

Three paths:

1. **Command/write path** enforces invariants and writes at the authoritative source.
2. **Operational query path** reads narrow access patterns serving live workflows.
3. **Reporting/analytics path** uses a separate model, often updated asynchronously.

The point is not "CQRS is mandatory," but that **each path has explicit performance, freshness, consistency, and access contracts**. You do not need a warehouse for a few simple counters; nor should a transactional cluster serve massive ad hoc reports forever.

## 6. When Can Reports Still Read Directly from the Source?

Reading from the primary/transactional source is acceptable when queries are **genuinely small and tightly controlled**:

- Looking up one record by key for customer support.
- Reading one recent page of an audit log via index/partition.
- Reading small pre-aggregated counters stored in the source.
- Running immediate checks whose consistency demands cannot tolerate replica lag.
- Low frequency, bounded by partition/time, with strict deadlines and quotas.

Example admin API:

~~~text
GET /admin/orders/O1001
  -> keyed lookup
  -> record-level authorization
  -> bounded response
~~~

Contrast:

~~~text
GET /admin/orders?from=2024-01-01
  -> unrestricted collection/table scan
  -> group + sort millions of documents
  -> long synchronous CSV stream
~~~

For the second case, instead of holding HTTP and DB connections open, move to a **report job** or **read model**. If an exception forces running at the source, document it explicitly, bound ranges, cap concurrency, and abort before SLOs breach.

## 7. Dedicated Read Replicas: Benefits and Common Misconceptions

An admin-dedicated read replica offloads reads from the primary:

~~~mermaid
flowchart LR
    T["Transaction API"] --> P["Primary / authoritative owner"]
    P --> S["Replica for operational reads"]
    P --> R["Replica for admin/reports"]
    AD["Admin API"] --> R
~~~

Pros:

- Offloads part of reporting CPU and read I/O from the primary.
- Lets you size instances specifically for query workloads.
- Routes reads by application role / read preference.
- Prevents reports from exhausting transaction service connection pools.

Yet it does not automatically give full isolation:

- The replica still must **receive and apply mutations** from the source.
- Heavy reports can induce replica lag, stretch log retention, or build backlogs depending on the engine.
- If replica and primary share hosts, volumes, or networks, physical isolation is weak.
- Read replicas can lag; reports must tolerate bounded staleness.
- Failovers may promote the replica, suddenly co-locating admin load with the new primary owner.
- If the replica fails, **never fail heavy reports back to the primary** if protecting transactional SLOs is the goal.
- Snapshots and long reads can still affect storage-engine internals.

**Measure shared dependencies** rather than stopping at `readPreference = secondary`.

## 8. Dedicated Analytics Nodes, Replica Groups, or Data Centers

At scale with frequent reporting, allocate **dedicated analytics nodes, replica groups, or clusters**. For instance, a NoSQL topology can replicate into an analytics data center so reports never execute on low-latency transactional nodes.

A layout:

~~~text
DC-OLTP:
  nodes serving transaction APIs
  commit/read policies prioritize correctness + latency

DC-REPORT:
  nodes holding copies for reporting
  separate connections / jobs / query quotas

Replication:
  progress, lag, and failure behavior monitored
~~~

Isolation improves via separate CPU, memory, disks, and pools. However:

- Storage costs scale with replica count.
- Cross-region/DC networking, replication, and log retention grow.
- Reads in the reporting DC may not yet see writes just committed in the OLTP DC.
- Failover topologies may shift ownership between DCs—understand the rules clearly.
- If reports need multi-dimensional joins, group-bys, or ad hoc scans, a **copy with the same OLTP document layout** may still fit poorly.
- The reporting DC needs its own backups, access controls, and lifecycle rules.

Node isolation delivers **resource isolation**; great reporting also requires **fit-for-purpose storage schemas and indexes**.

## 9. CDC: Offloading Data to a Dedicated Read System

**Change Data Capture (CDC)** captures committed changes from a source via supported mechanisms and ships them to a read model, warehouse, or search index.

~~~mermaid
flowchart LR
    P["NoSQL source"] --> C["CDC/Change stream"]
    C --> B["Event bus / Durable queue"]
    B --> X["Transform / Normalize"]
    X --> R["Reporting store"]
    X --> W["Data lake / Warehouse"]
    X --> S["Search index"]
~~~

Pros:

- Reporting queries run on **separate compute and storage**.
- Enables denormalized schemas, custom indexes, or columnar layouts tuned for reports.
- Reports stop re-scanning the primary.
- Multiple downstream products share one change log with independent SLAs.

Limits:

- Replication/CDC introduces lag requiring **freshness** metrics.
- Event redelivery and reordering can happen.
- Transforming and joining data across collections requires explicit contracts.
- Source schema changes can break consumers.
- Insufficient log retention during consumer lag forces backfills.
- CDC capture, networking, and source logs still consume some source resources.

**CDC eliminates heavy source reads, yet is not free for the source.** Size connectors, checkpoints, backpressure, and alerts properly.

## 10. Transactional Outbox When Reports Need Business Events

When a source writes an Order and must emit `OrderConfirmed`, a **transactional outbox** ensures publish intent commits within the same atomic boundary:

~~~text
Within source transaction:
  update Order O1001 -> CONFIRMED
  insert Outbox event E1001
commit

Relay:
  read outbox or CDC
  publish E1001 to broker
  mark/checkpoint published

Consumer:
  upsert reporting projection with idempotency
~~~

Because the relay can crash after publishing yet before checkpointing, **messages can be delivered twice**. Consumers must be idempotent:

~~~text
if eventId has already been applied:
    skip duplicate
else:
    apply projection update
    record eventId as processed atomically if possible
~~~

Persisting `eventId` separately from the projection without an atomic boundary opens a crash gap. Pick a sound mechanism: unique event keys, transactions in the reporting store, version-guarded upserts, or reconciliation.

**Outboxes do not automatically give exactly-once delivery**; the practical target is *at-least-once delivery + exactly-once business effect* via scoped idempotency.

## 11. Initial Snapshot Plus CDC: Never Lose the Handoff Window

A new read model must **backfill historical data** and then ingest live changes. Doing this in the wrong order:

~~~text
T0: Start scanning all orders.
T1: Order O42 updates.
T2: Scan either missed O42 or already passed O42.
T3: Enable CDC too late.
~~~

can drop updates between snapshot and CDC.

A safe workflow per **engine-specific protocol**:

1. Establish a valid snapshot/checkpoint or change-stream join position.
2. Ensure changes **after that position** remain replayable with sufficient log retention.
3. Backfill snapshot records carrying keys and versions.
4. Stream changes from the aligned position, applying idempotently per ordering/version rules.
5. Track progress per shard/partition/stream.
6. Reconcile counts, business IDs, and digests between source and projection.
7. Declare the report "complete" only after backfill + stream converge to the published watermark.
8. On a log gap, execute repair/re-snapshot rather than pretending sync succeeded.

No single "snapshot first, then listen to CDC" recipe fits every connector. Some engines support consistent snapshot+stream handoffs; others require custom protocols. **Protect the snapshot/CDC boundary**, rather than blindly adding two streams together.

## 12. CDC Delivery: Duplicates, Ordering, and Deletes

Illustrative event:

~~~json
{
  "eventId": "order-O1001-version-9",
  "entityId": "O1001",
  "entityVersion": 9,
  "operation": "STATUS_CHANGED",
  "occurredAt": "2026-11-14T09:00:00Z",
  "payload": {
    "status": "CONFIRMED"
  }
}
~~~

When report consumers ingest events:

- **Duplicates:** same `eventId` redelivered after retries; deduplicate.
- **Out-of-order:** version 9 arrives before version 8; never overwrite with older snapshots.
- **Deletes/tombstones:** remove or mark records in read models per policy.
- **Schema evolution:** old event versions and new fields coexist.
- **Partial failures:** consumer applies to one projection yet crashes before checkpointing.
- **Poison events:** malformed payloads route to DLQ/quarantine without stalling pipelines forever.
- **Replays:** reprocessing must be safe and track snapshots/offsets.

For **full-state upsert events**, applying only when `incomingVersion > storedVersion` works cleanly. For **delta events**, skipping version 8 and applying version 9 drops effect 8. Always distinguish **state snapshots** from **operation deltas**.

## 13. Reporting Read Models Need Different Schemas Than Write Models

An operational NoSQL source designed for write access patterns:

~~~json
{
  "orderId": "O1001",
  "customerId": "u42",
  "items": [
    {"sku": "SKU-A", "quantity": 2, "unitPrice": 120000},
    {"sku": "SKU-B", "quantity": 1, "unitPrice": 80000}
  ],
  "status": "CONFIRMED",
  "createdAt": "2026-11-14T09:00:00Z"
}
~~~

A "daily revenue by SKU" report would otherwise loop over items across millions of Orders. A reporting model can flatten into facts:

~~~text
order_line_facts:
  orderId
  lineId
  sku
  dateUTC
  quantity
  amount
  statusAtAccountingCutoff
  tenantId
  version
~~~

and materialized aggregates:

~~~text
daily_revenue_by_sku:
  dateUTC, tenantId, sku
  confirmedRevenue
  refundedRevenue
  netRevenue
  orderCount
  dataWatermark
~~~

With report data materialized, dashboards no longer scan millions of Order documents on every load.

Define business semantics explicitly: does `createdAt` or `paidAt` govern the accounting day? Which day does next-day refund reduce? Do status changes adjust aggregates? **A reporting schema is not just a data copy; it is a data contract.**

## 14. Materialized Aggregations: Fast, Yet Must Prevent Double-Counting

Suppose Order `O1001` is `CONFIRMED` and the event delivers twice. If the handler runs:

~~~text
dailyRevenue += 320000
~~~

on every delivery, reported revenue doubles.

Sound approaches depending on your model:

- Persist event idempotency keys and apply each effect once.
- Use versioned state: read the order's prior contribution, compute the delta from old to new state, and update atomically.
- Use an immutable fact ledger and aggregate over deduplicated facts.
- Recompute periodically from authoritative facts to fix drift.
- For approximate aggregates, state exact semantics and error bounds.

Transitions complicate things further:

~~~text
PENDING -> CONFIRMED -> REFUNDED
~~~

You cannot simply add values on every event as if all three were new revenue. Enforce event semantics, monotonic versions, and accurate recognition/reversal rules.

## 15. Warehouses or Data Lakes: When Queries Outgrow OLTP Models

When reports join multiple huge datasets, group across many dimensions, keep multi-year histories, compute cohorts/funnels/percentiles, run ad hoc BI, or blend external data with NoSQL, a **warehouse/analytical engine** or **data lakehouse** usually beats a replica sharing OLTP's document layout.

~~~mermaid
flowchart LR
    A["NoSQL transactional source"] --> C["CDC + incremental ETL"]
    A --> S["Snapshot / scheduled export"]
    C --> W["Warehouse tables"]
    S --> W
    W --> BI["BI dashboards"]
    W --> B["Scheduled heavy reports"]
    W --> Q["Data quality checks"]
~~~

Desirable properties:

- Columnar storage and vectorized scans where workloads benefit.
- Partition pruning by date, tenant, and key dimensions.
- Dedicated compute for reporting jobs.
- Materialized views/aggregations where supported.
- Data lineage, governance, auditing, and retention.
- Ability to recompute reports when business rules evolve.

Trade-offs include pipeline costs, schema/versioning, and freshness governance. Analytical reports remain **projections**; placing orders and reserving stock still depend on the authoritative **transactional source**.

## 16. Search Indexes Are Not General-Purpose Analytics Stores

Search engines like OpenSearch or Elasticsearch excel at full-text search, multi-dimensional filters, faceting, and properly scoped index aggregations. However, search indexes carry refresh/indexing lag, reindex costs, shard fan-out, heap pressure, and limits on high-cardinality aggregations or deep pagination.

When search serves live customers, **heavy admin aggregations must also be isolated from production search** via query budgets, dedicated worker pools, separate indexes/clusters, or warehouses. Moving reports from a transactional DB onto a shared search cluster does not remove contention—it just moves the bottleneck.

## 17. Large Reports Should Be Jobs, Not Long HTTP Requests

An endpoint exporting millions of rows should never keep an HTTP/DB connection alive for hours. Pattern:

~~~mermaid
flowchart TD
    A["Admin clicks Export"] --> B["POST /reports/jobs"]
    B --> C["Validate permissions and query scope"]
    C --> D["Persist job metadata / enqueue"]
    D --> E["Worker with dedicated quota"]
    E --> F["Read reporting store in batches"]
    F --> G["Write artifact to object storage"]
    G --> H["Mark SUCCEEDED + checksum"]
    H --> I["GET status / short-lived download URL"]
~~~

Example:

~~~http
POST /reports/jobs
Content-Type: application/json

{
  "type": "orders-by-sku",
  "tenantId": "t01",
  "from": "2026-10-01T00:00:00Z",
  "to": "2026-11-01T00:00:00Z",
  "format": "csv"
}
~~~

Respond once **durable intent** is recorded:

~~~json
{
  "jobId": "report-921",
  "status": "QUEUED",
  "requestedAt": "2026-11-14T10:00:00Z"
}
~~~

Never mark `COMPLETED` before writing and verifying the artifact. Job queues need quotas, retention, artifact cleanup, and safe retry/cancel support.

### 17.1. Report job lifecycle

~~~text
QUEUED -> RUNNING -> SUCCEEDED
               \-> FAILED_RETRYABLE -> RETRYING
               \-> FAILED_FINAL
QUEUED/RUNNING -> CANCEL_REQUESTED -> CANCELLED
SUCCEEDED -> EXPIRED/DELETED per retention
~~~

Ensure: idempotency keys when users click repeatedly; batch checkpoints; retries never produce duplicate successful artifacts; limits on runtime, queue wait, and attempts; tenant concurrency quotas; download authorization; and explicit cutoffs/watermarks.

A report job is **not a long-running business transaction**: it reads at a snapshot/cutoff and emits an artifact stamped with time and source metadata.

## 18. Admin Queries Must Be Bounded Even on the Reporting Store

Even with a dedicated cluster, unbounded ad hoc queries can render reporting unusable for every other team.

Practical limits:

- Mandatory `tenantId` and bounded time ranges.
- Page size caps and total result caps.
- Max buckets/shards per query.
- Query timeouts and job deadlines.
- Per-tenant concurrency and queue depth caps.
- Bytes-scanned, bytes-returned, and cost budgets.
- Approved report templates only when accessing sensitive datasets.
- Query cancellation and orphan-job cleanup.
- Banning unbounded regexes, wildcards, and high-cardinality group-bys.
- Bounded export sizes and retention.

Limits do more than save money: they protect availability for other critical reports.

## 19. Keyset Pagination and Streaming for Admin Tables

An admin screen showing "100 newest orders" must never full-scan and sort everything.

Illustrative NoSQL projection:

~~~text
PK = TENANT#t01#ORDER_DAY#2026-11-14
SK = CREATED_AT#2026-11-14T10:00:00Z#ORDER#O1001
~~~

Or use a reporting index on `(tenant, status, createdAt)`. When paginating:

- Use engine continuation tokens or keysets.
- Keep filters and sort order fixed.
- Include `orderId` as a tie-breaker for equal timestamps.
- Issue opaque cursors with TTL, tenant/user scope, and query hash.
- Avoid huge offset/`skip` values if the engine scans and discards skipped records.
- Document whether newly arriving items may appear between pages.
- Across multiple buckets/shards, merge cursors using the composite sort key.

Long export jobs can use **checkpointed batch scans**, whereas UI pages must never turn into unbounded scans.

## 20. Report-Oriented Indexes Also Carry Write Costs

An index on `(createdAt, status, sku)` speeds up reports, yet every write to the source must update the index per engine semantics. Before adding an index to the transactional source:

1. Will the query genuinely use the index with strong selectivity?
2. Does the index amplify writes on hot partitions?
3. Do storage and index footprints fit budget?
4. Will building/rebuilding the index strain production CPU/I/O?
5. Will the query still scatter across hundreds of partitions?
6. Are index updates synchronous or asynchronous?
7. Does it require indexing sensitive fields?
8. Can the index live **only on the reporting store**?

If an index serves one rare report while taxing millions of writes, **splitting out a projection** is usually cleaner.

### 20.1. Filter early, project few fields

Example MongoDB aggregation on a reporting collection:

~~~javascript
db.reportingOrders.aggregate([
  {
    $match: {
      tenantId: "t01",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 },
      amount: { $sum: "$totalAmount" }
    }
  },
  { $sort: { orderCount: -1 } }
]);
~~~

This is a **query shape**, not a promise of speed. The range may still cover millions of documents. You still need proper indexes, explain plans, bounded date ranges, and reporting resources. Cross-shard aggregations or disk spills remain costly even when returning only a few rows.

## 21. Multi-Layer Admission Control and Quotas

~~~text
Admin Gateway
  -> RBAC + tenant scope
  -> Validate report query
  -> Per-user/tenant quota
  -> Job scheduler
  -> Bounded worker pool
  -> Reporting DB pool
  -> Server-side query timeout/scan cap if supported
~~~

| Safeguard | Protects against | Does not automatically protect against |
|---|---|---|
| Jobs/user | One user spamming jobs | One ultra-heavy job |
| Concurrent jobs | Many parallel jobs | One wide fan-out query |
| Bytes-scanned quota | Huge read costs | Heavy CPU regex/aggregations |
| Query deadline | Long resource holds | Burst work before timeout |
| Pool cap | Connection exhaustion | Shared CPU/disk contention |
| Tenant fairness | Hot tenant starving others | All tenants overloading together |
| Job priority | Deferring reports under load | DBs lacking native priority lanes |
| Separate cluster | Most compute/storage contention | CDC, shared networks, source logs |

No universal "low priority" button exists across all NoSQL engines. When an engine lacks native workload groups/priorities, applications can still bound jobs and rates while measuring real impact.

## 22. Dedicated Pools and Bulkheads: Isolating Connections

A frequent failure mode:

~~~text
Max DB connections in application: 100

100 admin scans acquire connections and hold them long
=> Checkout requests wait with zero connections available
=> Checkout times out before ever reaching DB
~~~

When reports and transactions share a process, split pools:

~~~text
transactionPool:
  maxConnections: 80
  acquireTimeout: 30ms

adminPool:
  maxConnections: 8
  acquireTimeout: 100ms
  maxConcurrentReports: 4
~~~

Numbers are illustrative. Separate pools create a **bulkhead** so admin jobs cannot exhaust transaction connections. Yet if both pools hit the primary, admin queries still contend on disk, CPU, and network. Effective bulkheads require **connection + query + resource-ownership isolation**.

When reports hit a separate cluster, use separate pools and credentials—never give reporting workers write privileges on transactional databases.

## 23. Timeouts and Deadlines Across the Whole Report Job

A large report spans multiple time horizons:

- POST API deadline to accept request: e.g. under 1 second.
- Queue wait budget: e.g. max 10 minutes.
- Job execution deadline: e.g. 30 minutes.
- Per-batch DB read timeout: e.g. 10 seconds.
- Retry budget for transient failures.
- Artifact retention: e.g. 7 days.

These milestones **are distinct**. Closing the HTTP connection after returning 202 must not cancel the report job. A batch timeout can retry from its checkpoint inside the **job deadline** without restarting from scratch.

~~~text
Report intent accepted durably
  -> QUEUED within queue budget
  -> RUNNING within job deadline
       -> Batch 1 with bounded read timeout
       -> Batch 2 with bounded read timeout
       -> ...
       -> finalize artifact + checksum
~~~

Reports claiming "cut off at 00:00" require a snapshot/cutoff contract; raising timeouts does not freeze live data at a point in time.

## 24. Freshness SLOs: How Far May Reports Lag?

Once separated from the source, reports have **update lag**. Distinguish:

- **Event time:** when the business event occurred.
- **Commit time:** when the source accepted the change per commit semantics.
- **Ingestion time:** when CDC/connectors received it.
- **Applied time:** when the projection applied it.
- **Visible time:** when queries actually observe the update.
- **Watermark:** verified progress accounting for late-arriving data.

Example dashboard label:

~~~text
Orders report
Data current through: 2026-11-14 09:58 UTC
Report generated at:  2026-11-14 10:00 UTC
Observed lag:          approximately 2 minutes
~~~

Never promise "real-time" when pipelines lag by minutes. Labeling **"Data current through 09:58 UTC"** helps users tell live transaction state apart from reporting snapshots.

### 24.1. Freshness by business need

| Query | Example freshness | Handling when lagging |
|---|---|---|
| Traffic dashboard | 5–15 minutes | Show watermark / stale banner |
| Intraday sales trend | 1–5 minutes | Serve older view with notice |
| Daily settlement | Period close + full reconciliation | Never mark `FINAL` while incomplete |
| Fraud event triage | Often near-real-time | Use stream processing / operational lookups |
| Sellable inventory | Authoritative revalidation | Never use warehouse to reserve stock |
| Admin GET Order by ID | May need read-your-writes | Controlled keyed lookup at source |

These durations are **illustrative categories**, not defaults. Choose based on the business cost of stale reports.

## 25. Watermarks Need Explicit Scope and Semantics

A pipeline processes 20 partitions. If 19 partitions reached 10:00 while partition P7 is at 09:40, you cannot advertise "data complete through 10:00" globally if P7 contributes to the report.

Example metadata:

~~~json
{
  "dataset": "orders_reporting",
  "sourcePositions": {
    "partition-0": "offset-12000",
    "partition-1": "offset-11500",
    "partition-7": "offset-9900"
  },
  "completeThrough": "2026-11-14T09:40:00Z",
  "calculatedAt": "2026-11-14T10:00:00Z"
}
~~~

A watermark is meaningful only when the pipeline knows **no valid events prior to that mark remain unprocessed** under producer, ordering, and late-event contracts. Idle partitions whose offsets stay unchanged are not necessarily lagging—use heartbeats or idle-partition semantics.

**Max observed event timestamp is not automatically a complete-through watermark.** Seeing a 10:00 event does not prove a 09:50 event from another source has arrived.

## 26. Snapshot Consistency: A Report Can Skew Across Sources

Suppose Order and Inventory reside in two stores:

~~~text
09:00:00  Order O42 -> CONFIRMED
09:00:01  StockPool decrements available
09:00:02  Reporting ETL reads new Order
09:00:03  Reporting ETL reads old StockPool
~~~

The report shows Order `CONFIRMED` before Stock decremented. That can be **transient skew**, not necessarily corrupted source data.

Options:

1. **Best-effort eventual:** tolerate brief skew; disclose freshness.
2. **Single-datastore consistent snapshot:** use engine-supported read timestamps/snapshots within scope.
3. **Cross-source reconciliation:** align per-source cutoffs/watermarks and close rules.
4. **Business fact ledger:** compute strictly from committed accounting facts.
5. **Finalized period:** publish final numbers only after reconciliation and close.

Never call data pulled from two sources at the same wall-clock timestamp a **global consistent snapshot**. Without shared transactions or snapshots, define a reconciliation protocol.

## 27. Reconciling Report Data Against Sources

A pipeline can look "healthy" while dropping or doubling events across retries. Reconcile:

- Counts per partition, day, tenant, and status.
- Sums/checksums for facts with stable IDs.
- Max applied version per entity.
- Missing/duplicate events at identical cutoffs.
- Validity of state transitions.
- Whether poison events/DLQs were resolved.
- Gaps in replay/backfill checkpoints.
- Whether watermarks match actual progress.
- Policy rules for amount diffs from refunds, currencies, and rounding.

Example:

~~~text
Source confirmed IDs at cutoff: {O1,O2,O3,O4}
Reporting confirmed IDs at cutoff: {O1,O2,O4}

Missing in projection: {O3}
Unexpected in projection: {}
~~~

Comparison is valid only when both sides use **the same snapshot/cutoff and revenue/status definitions**. A new `O5` committed after cutoff is not data loss.

### 27.1. Reconciliation is an operational path

Support:

1. Selecting divergent time windows or partitions.
2. Querying authoritative sources in quota-bounded batches.
3. Comparing event IDs, versions, and fingerprints.
4. Filling or fixing projections via **idempotent upserts**.
5. Auditing every repair action.
6. Updating watermarks upon completion.
7. Alerting when drift breaches thresholds or repairs repeat endlessly.

Repairs must also avoid running massive production scans at peak hours; treat them as bounded admin/maintenance workloads just like reports.

## 28. Security: Reports Can Be More Sensitive Than Individual APIs

A transactional API returns one user's Order; a report worker may read **all Orders across many tenants**, including addresses, emails, revenues, and payment data. Resource isolation must pair with **privilege isolation**:

1. **Least privilege:** reporting credentials read only the reporting store, never write the transactional source.
2. **RBAC/ABAC:** restrict admin/report access by role and tenant/org scope.
3. **Server-side tenant filtering:** never trust UI or caller-supplied filters alone.
4. **Field masking:** export only strictly necessary fields.
5. **PII minimization:** avoid copying unneeded sensitive fields to the warehouse.
6. **Auditing:** log who ran which report, scope, and downloads.
7. **Encryption:** at rest and in transit, with key management and retention.
8. **Time-limited signed URLs:** stop report files from living forever at public URLs.
9. **Deletion / legal retention:** propagate source deletions to projections and exports per policy.
10. **Tenant isolation tests:** verify callers cannot swap `tenantId` to view other tenants' data.

A broadly privileged reporting store holding long-lived exports becomes a **major security exposure** without governance.

## 29. CSV/Excel Exports Must Prevent Formula Injection

Admin reports often export CSV for Excel or spreadsheet apps. If a user-supplied field begins with characters interpreted as formulas (such as equals, plus, minus, or at-sign depending on the software), opening the file can trigger unintended formula execution.

A safe export pipeline:

- Know who consumes the file and how they open it.
- Escape or force untrusted values as literal text per exporter/consumer rules.
- Never assume wrapping CSV fields in double quotes blocks formula injection.
- Handle Unicode, newlines, delimiters, nulls, and encodings consistently.
- Test unusual inputs from users authorized to enter free-form text.
- Deliver files via object storage with explicit content types, filenames, and download policies.
- Never embed private access tokens or secrets inside report artifacts.

Isolating reporting is not only about performance. A file-export pipeline introduces data exfiltration and spreadsheet injection surfaces absent from the original transaction API.

## 30. Tenant Isolation and Noisy Neighbors

One large tenant running heavy reports can slow every other tenant on the reporting store. A quota scheme:

~~~text
Global report concurrency = 12

Tenant A: max 2 concurrent jobs
Tenant B: max 2 concurrent jobs
Tenant C: max 4 concurrent jobs, dedicated contractual quota
Shared overflow pool: controlled and fair
~~~

Numbers are illustrative. Mechanisms:

- Per-tenant concurrency and rate quotas.
- Weighted fair queues or business priority lanes.
- Per-tenant accounting of bytes scanned, compute seconds, and storage.
- Limits on dataset ranges and export sizes.
- Cancellation privileges and expirations.
- Dedicated compute groups or warehouses for very large tenants.
- Alerts when any tenant spikes queue age or reporting p99.

**Report cost attribution** separates reports that cost more due to genuine data volume from reports costing more due to missing indexes or pruning.

## 31. When Reporting Fails, Never Reroute Heavy Load to Primary

An anti-pattern:

~~~text
Report cluster unavailable
  -> Admin API automatically reroutes all reports to OLTP primary
  -> OLTP primary receives large scans
  -> Transaction API starts timing out
~~~

Isolation collapses right when an outage strikes. Classify fallbacks instead:

- **Critical point lookups:** may fall back to primary with bounded concurrency, keyed access, and tight deadlines.
- **Heavy analytical queries:** return queued/unavailable status—never scan the primary.
- **Existing snapshot exports:** serve prior artifact with clear timestamp.
- **Pipeline lag:** display watermark/notice, or block final period close.
- **Admin operational emergencies:** allow gated special queries under explicit credentials, quotas, and audits.

If an AZ or region fails, a reporting replica may be promoted to primary depending on topology. Automatically **halt or sharply throttle reporting traffic** to protect the new primary's transactional load.

## 32. Recovery and Rebuilding Reports After Failures

A reporting store is a **rebuildable projection** if the authoritative source and event logs remain intact. Yet "rebuildable" does not mean instant or free.

Requirements:

- Starting snapshot or export.
- CDC/outbox retention long enough to replay past the snapshot.
- Persisted schema and transform versions.
- Index mappings and partitioning definitions.
- Retryable, idempotent backfills.
- Throttling to avoid overloading production sources.
- Per-shard checkpoints and DLQ/poison-event handling.
- Post-rebuild watermarks and data-quality checks.
- Plan for serving stale/unavailable dashboards within RTO.
- Dedicated backups/restores for finalized artifacts/reports per regulations.

If source logs retain only 24 hours while the projection was down for 48 hours, you cannot replay everything from the log. You must **re-snapshot/reconcile** or rely on durable archive storage.

## 33. When Do You Need a "Frozen Finalized Report Snapshot"?

Some reports must never change after delivery to accounting or partners, such as settled revenue summaries. Real-time dashboards are **evolving views**, whereas finalized reports require:

- Cutoff period and timezone.
- Source data versions and watermarks.
- Business definition and rule versions.
- FX conversion and rounding assumptions where applicable.
- Reconciled totals and line details.
- Artifact checksum and immutable report ID.
- Approval metadata: who, when, and under which version.
- Correction workflow: issue adjustment addenda rather than silently editing signed/sent files.

Re-running a query a week later may return different figures due to refunds, late events, or rule updates. That is not necessarily a bug; **report contracts must separate live recomputation from finalized snapshots**.

## 34. Sample Data Contract for a Reporting Dataset

~~~yaml
dataset: orders_reporting_daily
owner: data-platform
sourceOfTruth: order-service
purpose: "Daily order and revenue reporting"
grain: "tenantId, dateUTC, sku"
freshness:
  healthyTargetMinutes: 5
  exposeWatermark: true
consistency:
  provisional: "eventual projection"
  final: "reconciled after period close"
delivery:
  mode: "snapshot + CDC"
  duplicateHandling: "idempotent by eventId/version"
  deleteHandling: "tombstones and retention policy"
security:
  tenantScoped: true
  maskPii: true
  access: "report-read-only role"
operations:
  backfill: "checkpointed and rate-limited"
  dlq: "manual/automatic reconciliation"
  maxConcurrentHeavyQueries: 4
validation:
  - "reconcile by source IDs and cutoff"
  - "freshness lag p95/p99"
  - "no measurable regression of OLTP p99"
~~~

This is **illustrative YAML for architecture documentation**, not product config. Every field needs a clear owner. "Provisional eventual" is not enough for close-of-period financial statements when final numbers are needed; the data contract must define finalization.

## 35. MongoDB: Secondary/Reporting Nodes Are Not an Absolute Sandbox

One approach routes admin reads to secondaries or analytics-designated nodes via MongoDB deployment mechanisms. Keep in mind:

- **Read preference** selects routing, without guaranteeing snapshots consistent with the primary.
- Replicas can lag; newly committed Orders may not yet appear on secondaries.
- Heavy scans can slow replication-log application on secondaries.
- Topologies can designate reporting nodes using tags/priorities/hidden configs, carrying election and read-routing implications.
- If a reporting replica fails, never fall heavy scans back to the primary.
- Indexes, long-running queries, and snapshots interact with storage-engine internals.
- On sharded clusters, untargeted report queries scatter-gather across shards.

Example query on a **reporting collection**:

~~~javascript
db.reportingOrders.aggregate([
  {
    $match: {
      tenantId: "t01",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 }
    }
  }
]);
~~~

This is only a query shape; inspect indexes, explain plans, data bounds, timeouts, and resources. A read replica keeping OLTP's schema may still handle complex aggregations poorly. Streaming via CDC/change streams to a reporting cluster or warehouse isolates compute better, while requiring lag and log-retention monitoring.

## 36. Cassandra/ScyllaDB: Analytics DCs and Consistency Scope

In Cassandra-family systems, you can dedicate a reporting data center **if replication strategy, driver routing, and consistency levels fit**:

~~~text
DC-OLTP:
  low-latency reads/writes
  transaction-facing APIs

DC-REPORT:
  replicas routed for admin
  bounded scans/jobs and query quotas
~~~

Key questions:

1. What are the per-DC replication factors and rack/AZ placements?
2. Does the admin driver genuinely route exclusively to `DC-REPORT`?
3. Given `LOCAL_QUORUM` writes in `DC-OLTP`, what guarantees hold in `DC-REPORT`?
4. Do token-range scans in the reporting DC slow coordinators or cause tombstone/compaction backlogs?
5. Do reports query valid partition keys and clustering order?
6. How do repairs, anti-entropy, and replication lag affect SLOs?
7. When `DC-REPORT` fails, do you enforce **never falling scans back to OLTP**?
8. Is ETL to an analytical engine needed for multi-dimensional joins and group-bys?

Example valid partition-key query **assuming matching schema**:

~~~sql
SELECT event_id, event_time, event_type
FROM events_by_tenant_day
WHERE tenant_id = 't01'
  AND day_bucket = '2026-11-14'
LIMIT 100;
~~~

Never run unbounded `ALLOW FILTERING` or full scans against transactional clusters simply because "the query returns only a few rows" post-filter.

## 37. DynamoDB: Scans, Parallel Scans, and Read Capacity

In DynamoDB, keyed `GetItem`/`Query` suits operational lookups; `Scan` over a large table consumes read capacity and can throttle transactional traffic sharing capacity.

- Parallel `Scan` accelerates exports yet **increases concurrent load spike**.
- Read capacity/quotas exist at multiple levels; never assume one fixed limit across all table modes.
- GSIs support alternate queries while adding write/storage cost and distinct freshness semantics.
- DynamoDB Streams/CDC or S3 table exports can feed pipelines and warehouses per requirements.
- Eventually consistent reads work only if reports accept staleness; never use eventual counts for final stock reservations.

Pattern for heavy exports:

~~~text
Admin request
  -> durable job
  -> exported snapshot/reporting copy
  -> bounded workers
  -> checkpointed query/scan
  -> object-storage artifact
~~~

If source scans are ever needed for backfills, enforce **rate limits and abort thresholds tied to OLTP health**. Never unleash max parallel scans on production merely for faster exports.

## 38. Redis: Full-Keyspace Scans Contend on the Event Loop

Redis handles keyed lookups and counters well in many designs, yet a report scanning millions of keys or running high-complexity commands can block the event loop, exhaust memory, and saturate network.

Anti-pattern:

~~~text
KEYS *
GET every key synchronously
aggregate inside one HTTP request
~~~

`SCAN` iterates incrementally without creating a full-keyspace snapshot, so keys can duplicate or drift under churn per Redis semantics. Total work stays high; Redis Cluster also involves slots/nodes, while replicas carry lag and failover limits.

When Redis serves as a cache, never treat it as the final authority for audit or financial reports. Materialize counters from event logs into a reporting store or warehouse, leaving Redis for hot operational access.

## 39. Picking Reporting Models by NoSQL Query Type

| Query | Better-suited model |
|---|---|
| Daily Order counts | Daily aggregates or columnar facts |
| Multi-dimensional document filtering | Indexed reporting projection or search index |
| Time-series event trends | Time-partitioned analytical store |
| Multi-step customer journeys | Warehouse events or graph analytics |
| Very wide graph traversals | Graph analytics job / dedicated copy |
| Top-K product popularity | Materialized rankings |
| Immutable audit trails | Append-only audit store |
| Admin point lookups | Quota-bounded keyed operational reads |

Do not force every report into the transactional model merely because the source is a document, graph, or key-value store. **Access patterns** and **freshness semantics** dictate the right analytical engine.

## 40. Shared Dependencies Remain Reverse-Impact Channels

Even two separate clusters may still share:

- The CDC message broker.
- Network ingress/egress and logging/storage services.
- Account-level quotas, KMS, or control planes.
- Source oplog / change stream throughput and retention.
- Authentication / API gateways.
- Scheduler/worker nodes.
- Object storage policies and costs.

For example:

~~~text
OLTP -> CDC broker -> Reporting cluster

Reporting consumers lag
  -> broker backlog grows
  -> connector retries aggressively
  -> source network/log retention pressure rises
  -> OLTP p99 degrades
~~~

**Isolation must inspect the full dependency graph.** A separate reporting cluster removes read CPU/disk contention, yet cannot eliminate indirect impact via log capture, networking, or shared services.

## 41. CDC Backpressure: Protect the Source Without Losing Events

When reporting consumers lag:

1. Are durable queues and log retention long enough for the outage window?
2. Can connectors pause/resume without dropping mutations?
3. Does throttling consumers exert backpressure onto the source?
4. When the broker fills, does the system error, pause, drop, or backfill—and at what cost?
5. Are alerts set on oldest unprocessed event age and per-partition lag?
6. Are post-outage replays rate-limited to prevent retry storms?
7. Are DLQs/quarantines monitored and resolved?
8. At what lag threshold do reports switch to stale/unavailable?

A business may tolerate dashboards lagging 20 minutes during a reporting outage, yet never tolerate slowing Order transactions system-wide. **Never silently drop CDC events while still reporting numbers as complete**; on log gaps, re-snapshot and reconcile.

## 42. Priority Lanes for Administration

~~~mermaid
flowchart TD
    A["Admin users / scheduled jobs"] --> B["AuthN/AuthZ + tenant scope"]
    B --> C["Query templates + cost limits"]
    C --> D["Fair queue / priorities"]
    D --> E["Bounded reporting workers"]
    E --> F["Reporting data store"]
    F --> G["CSV / BI / dashboard"]
    H["OLTP health"] --> D
    I["CDC freshness"] --> D
~~~

Two priority classes:

- **Operational support lookups:** small keyed queries needing fast answers.
- **Heavy BI/exports:** deferrable background jobs with strict concurrency and cost caps.

When reporting still shares dependencies with OLTP, use OLTP health signals to throttle reporting concurrency. Add cooldowns/hysteresis so schedulers do not oscillate rapidly and trigger thundering herds.

## 43. Decision Matrix for Choosing Isolation Level

| Option | Freshness | OLTP isolation | Best fit | Trade-off |
|---|---|---|---|---|
| Small keyed queries on primary | Per read policy | Low | Admin keyed lookups | Risk if queries grow |
| Dedicated read replica | May lag | Medium depending on shared resources | Reads matching source schema | Lag, replication/election nuances |
| Analytics DC / group | May lag | Higher if nodes independent | Workloads fitting OLTP model | Replication and infra cost |
| CDC → reporting NoSQL | Eventual per pipeline | High | Operational dashboards | Consumers, dedup, repair |
| Export → warehouse/lake | Batch/stream | High with separate compute | BI, joins, history | ETL, storage, query costs |
| Materialized aggregates | Per update contract | High for shaped queries | Top-K, sums, trends | Consistency, rebuilds |
| Background report jobs | Depends on store | Avoids long HTTP scans | Large exports | Queues, quotas, artifacts |

Reports on a dedicated replica still need query caps; warehouses still need accurate cutoffs; critical operational lookups may hit primary by key if total cost stays tiny.

## 44. Isolation Goals Must Be Measured via Transactional p99

A reporting design succeeds only if protected SLOs hold. Example **illustrative** criteria set beforehand:

~~~text
OLTP:
  Checkout p99 <= 350 ms
  Successful commits >= 99.9% in healthy mode
  No oversells / no duplicate payment effects

Reporting:
  Interactive dashboard p95 <= 2 s
  Heavy exports queued as background jobs
  Data freshness <= 5 min when pipeline healthy
  Jobs defer when OLTP degrades

Isolation criterion:
  OLTP p99 and error rates under active reporting
  remain within agreed thresholds.
~~~

**Never treat a single point-in-time p99 reading as proof.** Compare across load windows, accounting for noise, caches, node placement, background compaction, warm-up, autoscaling, peak hours, and query mixes.

A helpful metric is the **regression ratio**:

\[
R_{\mathrm{p99}} =
\frac{p99_{\mathrm{OLTP,\ with\ reports}}}
{p99_{\mathrm{OLTP,\ without\ reports}}}.
\]

If baseline is 200 ms and concurrent reporting pushes it to 320 ms, the ratio is 1.6. Even if still under a 350 ms SLO, a 60% jump warns of insufficient peak headroom. Acceptable thresholds must come from business budgets prior to testing—no universal ratio fits every system.

## 45. Isolation Benchmarking: With vs. Without Reports

Run identical data, topology, and transaction volume in a production-like test environment:

| Scenario | Transaction load | Reporting load | What to observe |
|---|---|---|---|
| A — Baseline | 1× normal | None | p50/p95/p99, throughput |
| B — Single report | 1× normal | 1 heavy report | Regression and resource sharing |
| C — Concurrent reports | 1× normal | 5–10 reports | Quotas, queues, max fan-out |
| D — Peak traffic | 2× modeled peak | None | Real OLTP headroom |
| E — Peak + reports | 2× modeled peak | 5 reports | Does report throttling protect OLTP? |
| F — Report store lag | 1× normal | 15-min CDC lag | Staleness and fallback |
| G — Report store down | 1× normal | Reports unavailable | Zero fallback scans to primary |
| H — Rebuild/backfill | 1× normal | Replay/backfill | Source log / CDC pressure |
| I — Failover | 1× normal | Report node/replica lost | Routing, promotion, bulkheads |

All multipliers are **test-design templates**, not a mandate for every team to run 2×. Test the real peak and fault envelopes your system faces.

### 45.1. Metrics to collect simultaneously

- End-to-end transaction p50/p95/p99 and success/error/timeout rates.
- Per-key/per-node DB CPU, read IOPS, disk queues, memory/cache misses.
- Read/write throttling, queue waits, and connection pool saturation.
- Replication/CDC log lag and oldest unprocessed event age.
- Report query duration, bytes scanned, partitions touched, fan-out.
- Report worker concurrency and queue length/age.
- Materialized projection freshness and watermarks.
- Duplicate/missing events and reconciliation drift.
- Network, storage, read-capacity, and compute costs.
- Affected users/tenants and business severity.

If reports speed up while checkout p99 climbs, you optimized **the wrong target**. If OLTP stays flat while reports perpetually time out, quotas may be overly tight or reporting capacity insufficient. Both **separate contracts** must pass.

## 46. Experiments to Isolate Bottleneck Root Causes

A benchmark shows checkout p99 jumping whenever admins open dashboards. Do not immediately blame database CPU.

Investigate layer by layer:

1. Inspect **HTTP traces**: is checkout stalling on auth, pool wait, DB execution, or response serialization?
2. Inspect report **query plans**: how many records and indexes are scanned?
3. Inspect **nodes/shards**: which owner is hot; is there key skew?
4. Measure **replica lag**: are reports delaying log application?
5. Measure **CDC broker**: is backlog growing and causing aggressive connector retries?
6. Measure **connection pools**: do reports and transactions share pools?
7. Disable **report load cleanly** in tests: does p99 recover?
8. **Rate-limit** reports: how does p99 scale with report concurrency?
9. Move reports to a dedicated replica/store: which shared resources remain?
10. Verify **correctness/freshness** after changes: did reports lose data?

If the bottleneck is connection pools, bulkheads help immediately. If the bottleneck is primary disk scans, separate pools alone fail. If the bottleneck is cross-region CDC bandwidth, placing a reporting cluster in another region may raise network costs further. **Diagnose from evidence before re-architecting.**

## 47. Fault Injection: Isolation Must Hold Even When One Branch Breaks

Lab scenario:

~~~text
T0: OLTP and reporting normal.
T1: Reports begin large scans/exports.
T2: Stop reporting store / inject controlled replica lag.
T3: Observe Admin API behavior.
T4: Verify OLTP p99 and accepted writes.
T5: Recover reporting store.
T6: Replay CDC/backfill within quotas.
T7: Reconcile watermarks and business IDs.
~~~

Acceptance criteria:

- Heavy admin requests must never auto-reroute to scan the primary.
- Reporting workers pause/retry with bounded backoff rather than storming.
- Report jobs never exhaust the OLTP connection pool.
- Pipeline lag is surfaced honestly—never display fake "data current" labels.
- Zero unrecoverable event loss after replay.
- Failed export jobs resume cleanly or report failure clearly.
- Tenants never read another tenant's data across failovers.
- While repairs/backfills run, OLTP stays within SLO or repair pauses automatically.

**Inject faults only in authorized test environments.** Never kill production nodes or sever live links to prove a theory; production game days follow strict risk-governance protocols.

## 48. Migrating from Direct Reporting to Isolated Reporting

Legacy systems often look like:

~~~text
Admin UI -> API -> Production NoSQL
                     (scan/group/sort)
~~~

Migrate step by step:

1. **Inventory** report endpoints: inputs, query plans, frequency, users, cost, data sensitivity.
2. **Classify** small keyed lookups vs. wide scans / ad hoc queries.
3. **Define SLOs and freshness contracts** per group.
4. **Cut risk immediately** via limits, deadlines, concurrency quotas, and separate pools.
5. **Design reporting schemas** around access patterns—never blindly mirror the source schema.
6. **Build CDC/outbox/export pipelines** with checkpoints, DLQs, and observability.
7. **Backfill** history via gap-free snapshot+CDC handoffs.
8. **Reconcile** counts, IDs, and amounts at identical cutoffs.
9. **Shadow-read**: run reports on both sources and compare without changing user responses.
10. **Canary rollout** for selected tenants/reports.
11. **Measure OLTP p99 and report cost**, freshness, and correctness under load.
12. **Block old heavy scan paths** once evidence holds.
13. **Drill report-store outages**, confirming zero harmful fallback to OLTP.
14. **Update runbooks**, permissions, data lineage, retention, and audits.

**Shadow comparisons require matching cutoffs.** If the source mutates continuously and reporting lags 2 minutes, comparing two snapshots from different instants creates false alarms.

### 48.1. Rollback must not blindly re-enable primary full scans

If a projection breaks, rollback can mean:

- Pausing heavy reports and returning queued/unavailable.
- Serving the last finalized artifact with its watermark.
- Permitting only tight-quota keyed operational lookups on the source.
- Temporarily enabling lightweight report templates.
- Repairing/rebuilding the projection and republishing.

Never define "rollback" as "route all heavy reports back onto the production primary," which destroys isolation right when systems are fragile.

## 49. Capacity and Cost: Separated Reads Can Be Cheaper Overall

An isolated setup adds storage/compute, yet often reduces:

- Extra CPU/IOPS overprovisioned on primary to absorb report spikes.
- Checkout timeout rates and incident response hours.
- Ops burn from full scans and bulk exports.
- Write overhead from analytics-only indexes on the source.
- Repeatedly recomputing unmaterialized aggregates.
- User/admin wait times.

A simple cost comparison:

\[
C_{\mathrm{total}} =
C_{\mathrm{OLTP}} +
C_{\mathrm{replication/CDC}} +
C_{\mathrm{report\ storage}} +
C_{\mathrm{report\ compute}} +
C_{\mathrm{network}} +
C_{\mathrm{operations}}.
\]

versus:

\[
C_{\mathrm{shared}} =
C_{\mathrm{larger\ OLTP\ cluster}} +
C_{\mathrm{report\ queries}} +
C_{\mathrm{incidents}} +
C_{\mathrm{maintenance}}.
\]

Neither side is universally cheaper without measuring workload, storage growth, egress, and downtime costs. **Never sacrifice correctness or transactional SLOs to save one reporting replica**; conversely, never spin up an expensive warehouse for two tiny point lookups.

### 49.1. Estimating fan-out and read workload

Suppose one report scans 5 million records, 2 KiB logical size each:

\[
5.000.000 \times 2\ \mathrm{KiB}
\approx 9{,}54\ \mathrm{GiB}.
\]

This is logical payload before compression or index overhead. Ten such reports per hour generate massive read load even if each outputs only 100 summary rows. A materialized aggregate cuts reads on **the dashboard path**, while ETL pays once to maintain the aggregate and process updates.

Never convert GiB of payload straight into read capacity units or cloud bills without factoring in rounding, item sizes, consistency modes, and exact pricing rules.

## 50. Runbook When Reports Slow Down Transactions

Suppose alerts fire:

~~~text
Checkout p99:        180 ms -> 900 ms
Order write timeout: 0.2% -> 5%
Admin scan requests: 2 -> 60 concurrent
OLTP CPU average:    40% -> 85%
Replica lag:         1s -> 90s
~~~

Procedure:

1. **Confirm scope:** which endpoints, tenants, and partitions are slow?
2. **Protect business safety:** never weaken write consistency or drop idempotency.
3. **Stop admitting new heavy reports:** pause queues or lower concurrency.
4. **Cancel/throttle running jobs** safely; track partial artifacts.
5. **Block fallbacks** of heavy scans onto the transactional primary or source replicas.
6. **Pinpoint the bottleneck:** query plans, shared pools, CPU, disk, IOPS, or network.
7. **Assess replication/CDC lag:** can projections still serve validly?
8. **Update report status:** stale/queued/degraded; communicate honestly to users.
9. **Reconcile job outcomes:** prevent duplicate exports or dropped events.
10. **Recover under tight quotas**, ramping up slowly as transactional p99 stabilizes.
11. **Postmortem:** add guardrails, dashboards, and fault tests.
12. **Validate architectural fixes:** dedicated replicas, ETL, or materialization if root causes recur.

A quick fix like "scale up primary CPU" buys time yet hides broken isolation; distinguish immediate mitigation from long-term isolation.

## 51. Common Misconceptions

| Misconception | Why it fails | Better approach |
|---|---|---|
| "Read-only queries never affect writes" | They share CPU, I/O, cache, connections | Measure shared resources |
| "Separate admin endpoint means isolated" | Still shares DB and pools | Separate resource ownership |
| "Read replicas use zero primary resources" | Replication, logs, and network still couple | Inspect shared dependencies |
| "Replicas are always as fresh as primary" | Replication can lag | Freshness contracts and watermarks |
| "If report replica fails, fail over to primary" | Can destroy transactional SLAs | Fail or defer heavy reports |
| "Adding a reporting index is free" | Write amplification and storage cost | Cost models and index plans |
| "A query returning 5 rows is cheap" | May scan millions of docs first | Explain plans and bytes scanned |
| "Warehouse scans are always safe" | Can starve other report users | Quotas and cost admission |
| "CDC guarantees exactly-once" | Redeliveries, reordering, crash gaps | Idempotent consumers |
| "Snapshot then enable CDC afterward loses nothing" | Creates a handoff gap | Checkpoints and retention protocols |
| "Max timestamp equals complete watermark" | Multiple partitions and late events | Proven complete-through semantics |
| "Any T+1 report works for checkout" | Checkout needs authoritative decisions | Revalidate at source |
| "Read models are a second source of truth" | Projections lag and diverge | Explicit source ownership |
| "A report accurate today repeats identically later" | Refunds, late events, rule edits shift it | Finalized snapshots and versions |
| "Two sources at same timestamp form a global snapshot" | No shared transaction | Cross-source reconciliation |
| "UI RBAC is sufficient security" | APIs can be called directly | Server-side authorization |
| "Quoting CSV prevents formula injection" | Spreadsheets still evaluate formulas | Escape/text-prefix export policies |
| "Dedicated clusters mean zero shared risk" | Brokers, networks, quotas may overlap | Dependency analysis |
| "Increasing timeouts protects OLTP" | Queries hold resources longer | Rate and concurrency budgets |
| "Turning off failing reports keeps data accurate" | CDC backlogs/gaps still need work | Replay and reconciliation |
| "Every admin scan needs a warehouse" | Small keyed lookups are safe | Classify access patterns |
| "Reports may be wrong because eventual" | Provisional differs from final accounting | Data contracts and finalization |

## 52. Exercise A — Choosing Architecture for a Retail System

Given:

~~~text
NoSQL Orders source:
  100,000 new Orders per day
  Transaction read/write p99 SLO: 300 ms

Admin:
  GET Order by ID: 2,000/day
  Dashboard by status/SKU: 20,000/day
  Export 18 months of Orders: 15/month
~~~

Tasks:

1. Classify the three read workloads as operational, aggregate, or heavy export.
2. Propose read paths for each using primary, replicas, projections, or warehouses.
3. Explain why a single read replica may be insufficient for 18-month exports.
4. Pick freshness SLOs and consistency levels per workload.
5. Design the report-job API with statuses and expiration.
6. Define the daily aggregate data model and duplicate-event protection.
7. Set query quotas and tenant-level access controls.
8. If the report cluster goes down, how does the system respond without harming checkout?
9. Propose 5 metrics proving isolation.
10. Write a test scenario for peak traffic + 10 concurrent exports.

## 53. Exercise B — CDC and Reconciliation

Order source holds:

~~~text
O1: version=3 CONFIRMED
O2: version=2 PENDING
O3: version=5 REFUNDED
O4: version=1 CONFIRMED
~~~

Reporting projection after replay holds:

~~~text
O1: version=3 CONFIRMED
O2: version=2 PENDING
O3: version=4 CONFIRMED
O4: missing
~~~

Tasks:

1. Classify `O3` as stale and `O4` as missing relative to the cutoff.
2. Explain why matching snapshots/cutoffs are needed for reconciliation.
3. Show how to replay `O3` v5 and `O4` v1 idempotently.
4. If duplicate event `O1` v3 arrives, how does the consumer handle it?
5. If delta `O3` v5 arrives before v4, can it apply directly?
6. Design per-stream checkpoints and DLQs.
7. Define a meaningful watermark for the report.
8. How do you backfill if CDC retention already dropped `O4`?
9. How do you throttle backfill load on production?
10. State when the report period may be marked `FINALIZED`.

## 54. Exercise C — Reports Spiking p99

In the lab, you observe:

| Metric | Without reports | With reports running |
|---|---|---:|
| Checkout p99 | 180 ms | 630 ms |
| OLTP CPU | 45% | 78% |
| Checkout pool wait p99 | 5 ms | 280 ms |
| Replica lag | 1 s | 70 s |
| Report concurrency | 0 | 32 |

Suppose the checkout SLO is 350 ms. Tasks:

1. Compute the p99 regression ratio.
2. Separate pool-wait impact from DB execution impact.
3. Explain why secondary lag can correlate with reports.
4. Propose immediate mitigations without lowering checkout consistency.
5. Does splitting connection pools solve the whole problem? Why or why not?
6. When cutting report concurrency from 32 to 4, what must you observe?
7. Should reports automatically fail back to primary if a secondary goes down?
8. Which resource isolation gains come from a separate reporting store?
9. Which shared dependencies still need monitoring?
10. Define PASS/FAIL criteria for a post-migration peak + report benchmark.

## 55. Self-Check Questions

1. How do OLTP and reporting differ in access patterns and SLOs?
2. Why can "read-only" reports still slow down writes?
3. How does API isolation differ from database-resource isolation?
4. When may a keyed admin lookup read from the transactional source?
5. Why does a read replica not guarantee full physical isolation?
6. How does replication lag affect report read freshness?
7. What does an analytics DC solve that a co-located read replica does not?
8. Why is an OLTP schema rarely ideal for arbitrary group-bys?
9. How can CDC lose events during a poorly designed snapshot handoff?
10. At which boundary does an outbox protect source change events?
11. Why does at-least-once delivery require idempotency to stop double-counting?
12. How do full-state events differ from delta events when arriving out of order?
13. How must materialized daily revenue handle refunds?
14. When is a warehouse/lake better than a document replica?
15. Can a search index become a hot spot from admin reports?
16. Which states, timeouts, and quotas should a report job maintain?
17. Why must you avoid holding export HTTP requests open for hours?
18. What advantages does keyset pagination have over large offsets?
19. Does a small query output prove the query did little work?
20. Why can adding indexes to the source worsen write p99?
21. Which contention class do separate connection pools / bulkheads stop?
22. When are per-tenant quotas insufficient to stop one heavy query?
23. How does a watermark differ from max observed timestamp?
24. How do you achieve or approximate snapshot consistency across two sources?
25. When may data be labeled `FINAL` instead of provisional?
26. Why must projection reconciliation compare at the same cutoff?
27. If source log retention expires, what recovery is required?
28. Why must report-cluster outages never auto-failback to primary?
29. Which shared dependencies exist between a source and a warehouse?
30. Where must RBAC, field masking, and tenant filtering be enforced?
31. How do CSV exports risk formula injection?
32. Which metrics prove reporting does not break checkout p99?
33. May a report projection have different RPO/RTO than transactional sources?
34. Which failure scenarios belong in a report-heavy benchmark?
35. Why roll out with shadow comparisons and canaries?

## 56. Summary: Isolate Load, Preserve One Business Truth

**Isolating administrative or reporting queries from transactional load** is more than pointing queries at a different hostname. It requires identifying which transactional paths must be protected, which resources are shared, how fresh and consistent reports actually need to be, and how the system behaves when reporting pipelines or replicas fail.

A practical workflow:

~~~text
1. Inventory transactional and reporting access patterns.
2. Set p95/p99, availability, and freshness contracts.
3. Bound queries, pools, and jobs before major optimization.
4. Pick keyed source reads, replicas, projections, or warehouses.
5. When splitting data, build sound CDC/outbox/snapshot handoffs.
6. Design reporting schemas and idempotent aggregates.
7. Attach watermarks, cutoffs, and reconciliation.
8. Enforce access controls, tenant quotas, and artifact retention.
9. Never fail heavy reports back onto the transactional primary.
10. Benchmark peak OLTP + concurrent reports + failure modes.
11. Monitor p99, read costs, lag, errors, and business correctness.
12. Publish finalized reports only after full reconciliation.
~~~

A well-run NoSQL platform lets both transactions and analytics scale—without letting a long-running report break reservations, payments, or critical lookups. **The ultimate goal is protecting transactions with strict SLOs and invariants while serving reports backed by clear provenance, freshness, and verified accuracy—within controlled resources and costs.**





