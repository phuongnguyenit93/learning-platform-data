# Evaluating Infrequent Queries, Reports, and Administrative Operations

When designing a NoSQL database with a **query-driven** mindset, engineering teams usually focus on operations occurring thousands of times per second: reading a product by ID, fetching a cart, updating order status, or ingesting sensor telemetry. Yet a production system also has **infrequent operations**: exporting month-end accounting reports, auditing a customer's changes, looking up orders for support complaints, deleting expired records, fixing bad data, or rebuilding indexes.

These operations may be rare, yet they are **by no means unimportant**. A report running once a day can still scan tens of millions of records, saturate cluster I/O, or slow down checkout. A valid data-deletion request may be rare, yet cannot be ignored. Conversely, creating an expensive index solely for a quarterly report can make every daily write pay extra index-maintenance overhead.

This lesson presents how to **identify, classify, evaluate, and design execution strategies** for three easily overlooked workload categories:

1. **Infrequent / ad-hoc queries**: occasional lookups, investigating a case, or newly emerging filters.
2. **Reporting / analytical queries**: aggregations, data exports, reconciliations, historical analysis, or periodic metrics.
3. **Administrative / maintenance operations**: finding/editing/deleting records, migrations, backfills, reindexing, integrity checks, and incident recovery.

The goal is not to make every query as fast as a primary-key lookup. The goal is **meeting business requirements at acceptable cost without endangering higher-priority access paths**.

## 1. "Infrequent" is a load characteristic, not a priority level

Two queries that both run once a month can differ vastly:

| Scenario | Frequency | Risk if unmet | Characteristics |
| --- | --- | --- | --- |
| Revenue report for accounting close | Monthly | High | Needs complete, timely, reconcilable figures |
| Lookup order by phone number on complaint | On demand | Medium to high | Needs authorization checks, may require a few-second response |
| Exploratory query on a rarely used product field | Irregular | Low if alternatives exist | Can tolerate slow or asynchronous execution |
| Data deletion per retention policy | Scheduled or on demand | High | Needs clear scope and proof of completion |
| Rebuild search index after incident | Rare | High | Reads massive data; must avoid overwhelming transactional load |

Thus distinguish at least three axes:

- **Frequency:** how many times per second, day, month, or only during incidents?
- **Criticality:** if unavailable, how are users, operations, finances, or data obligations affected?
- **Resource consumption:** how much data does each run read/write, how long does it last, and how much CPU, I/O, network, and memory does it consume?

An operation with near-zero frequency may still require upfront design because adding access paths, permissions, or recovery mechanisms is hard once an incident has already struck.

### Example of a poor decision from looking only at request count

Suppose a collection has 50 million orders. There is only one nightly requirement: "count orders by status over the past year." We could:

1. Add multiple secondary indexes to query the transactional collection directly.
2. Run a resource-throttled nightly batch scan.
3. Update daily summary counts from order-change events.
4. Sync data to an analytics warehouse built for scanning and aggregation.

Which option fits depends on deadlines, load headroom, point-in-time accuracy needs, historical mutation rates, maintenance costs, and drill-down requirements. **There is no blanket rule saying "infrequent means scan" or "reports always get an index".**

## 2. First, add infrequent queries to the access pattern catalog

Query-driven design requires inventorying **infrequent access paths** too, not only high-traffic endpoints. Sources to survey:

- **Customer support:** look up orders by email, phone, transaction ID, address, or date range; view status-change history.
- **Finance / accounting:** revenue, refunds, taxes, invoices, payment-gateway reconciliation, prior-period exports.
- **Product analytics:** time cohorts, segments, campaigns, cohort analysis, KPI computation.
- **System administration:** anomalous tenant lists, detecting records missing fields, repairing corrupt records, policy changes.
- **Security / audit:** investigating access permissions, logging who edited what and when, verifying data-deletion requests.
- **Operations engineering:** reindexing, backfills, schema migrations, source–target verification, recovering or rebuilding projections.
- **External integrations:** partner exports, re-ingesting delayed feeds, syncing reporting warehouses.

Each requirement should be phrased as a **concrete pattern**, rather than a generic line saying "admins can query any field."

### Query specification template

An infrequent query card may include:

~~~yaml
id: FIN-R-07
name: "Monthly paid-order reconciliation"
actor: "Finance batch service"
trigger: "After monthly accounting close"
operation: "Large range read + aggregate/export"
sourceOfTruth: "Order and Payment services"
inputs:
  - tenantId
  - periodStart
  - periodEnd
filters:
  - "tenantId equality"
  - "paidAt in [periodStart, periodEnd)"
  - "payment status in accepted statuses"
sortOrGroupBy:
  - "Business date, currency, payment provider"
result:
  - "Counts, amount totals, discrepancy rows"
frequency: "Once per month, with possible reruns"
deadline: "Agreed finance close time"
consistency: "Defined accounting cut-off and late-adjustment policy"
security: "Finance-authorized, tenant-scoped"
execution: "Scheduled/asynchronous"
retry: "Idempotent output generation"
openQuestions:
  - "Are late refunds attributed to original or refund period?"
  - "Which currency and rounding rules apply?"
~~~

This is a requirements example, not an executable config file. The key is stating **authoritative sources, metric semantics, timestamps, freshness, and rerunnability**; picking an index alone does not answer those questions.

## 3. Classifying by business need and access shape

### 3.1. Operational lookup

For instance, support staff looking up an order by order ID or payment ID:

~~~text
LookupOrder(orderId = "O-1042")
LookupOrderByPayment(paymentId = "P-77")
~~~

These are two distinct operations: accessing by `orderId` may be the primary read path; accessing by `paymentId` may need a secondary index, lookup table, or payment source service.

Even if lookup by `paymentId` occurs in only a few support tickets per week, **decide upfront** whether staff may use a slower lookup tool. If dispute handling demands an answer within seconds, scanning all orders is unsuitable.

### 3.2. Analytical aggregation queries

Examples:

~~~text
RevenueByDay(tenantId, start, end)
OrdersByRegionAndStatus(period)
ConversionByCampaign(period)
~~~

These queries typically:

- Read many records or long time ranges.
- Use `COUNT`, `SUM`, `AVG`, `GROUP BY`, or equivalents.
- Return small aggregate outputs while processing massive source datasets.
- Can use **rollups**, materialized views, or an analytical store.

A 20-row output **does not mean low query cost**: the DBMS may scan millions of records to compute those 20 rows.

### 3.3. Export and audit queries

Examples:

~~~text
ExportOrders(tenantId, [2026-01-01, 2027-01-01))
FindChanges(entityId, [start, end))
ReconcilePayments(batchDate)
~~~

These queries require **completeness, stability, and resumability after errors**. For exports, pagination and checkpoints matter more than returning everything in one HTTP response. For audits, confirm whether history is truly retained; indexes cannot reconstruct overwritten or deleted records.

### 3.4. Administrative queries with write side effects

Examples:

~~~text
NormalizeLegacyPhoneNumbers(tenantId)
BackfillMissingCategory(productRange)
MarkExpiredSessions(cutoff)
RebuildSearchProjection(version)
~~~

These are not read-only `SELECT`s. They mutate many records, emit events, trigger downstream systems, or contend with online writes. Classify **data-impact risk** separately.

## 4. Evaluation matrix: rare, heavy, critical, and sensitive

A simple matrix prevents jumping to conclusions from frequency alone:

| Workload type | Example | Approach worth considering |
| --- | --- | --- |
| **Rare, light, needs fast response** | Lookup order by payment ID | Secondary index / direct lookup table if maintenance cost fits |
| **Rare, heavy, deadline-bound** | Monthly financial report | Paginated batch, pre-aggregation, or analytics warehouse |
| **Rare, heavy, non-urgent** | Inspect all records with legacy schema | Asynchronous job, rate-limited and monitored |
| **Rare, high-risk** | Delete personal data per valid request | Permission-checked workflow, dry-run, audit, reconciliation, confirmation |
| **Frequent, light** | Read cart by `cartId` | Primary key-based access path |
| **Frequent, heavy** | Multi-dimensional analytics dashboard | Derived data, analytical store, or query redesign |

Also evaluate **data mutation rate**, **cacheability**, **multi-tenant scope**, **index sync cost**, and **failure blast radius**.

### Checklist before deciding

1. When is the result required: milliseconds, seconds, within an hour, or by next morning?
2. Do inputs identify a **partition key or lookup key**?
3. How many records does the query examine vs. return?
4. Is the exact source required, or is derived data acceptable?
5. Will historical data still exist within retention limits to answer it?
6. Is execution permitted on the transactional cluster?
7. If the query/job fails midway, is rerunning safe?
8. Who is authorized to run it and view results?

From these answers, pick indexes, data models, or workload isolation strategies.

## 5. Why can an infrequent query still wreck online performance?

One request pulling tens of millions of records can saturate I/O, CPU, and memory for minutes. On a shared cluster serving checkout, impacts include:

- **Evicting hot data from caches**, forcing normal requests to read more from disk.
- **Compaction and online writes competing for I/O** against scan queries.
- **Coordinators/workers hitting too many partitions**, inflating queues and tail latency.
- **Network traffic spikes**, especially when pulling large sets into the app to aggregate.
- **Heavy garbage collection or large allocations**, slowing down unrelated requests.
- **Long-lived update locks/transactions** if a batch job holds locks per DBMS behavior.
- **Building indexes on large datasets** creates heavy background load, even if the query runs rarely afterward.

Never approve a query merely because "it only runs once a day."

### Intuitive cost model

Suppose a collection holds **20 million orders**, and an admin query returns **1,000 orders** while scanning the entire collection for lack of an access path.

~~~text
Rows scanned   ≈ 20,000,000
Rows returned  =      1,000
Scan / return  ≈     20,000
~~~

A high scan/return ratio is a red flag. Yet it **does not automatically prove a new index is better**: if a job runs sequentially once overnight, a throttled, isolated scan might be reasonable. If support staff need the same query within 2 seconds, another access path is essential.

Cost is not just scanned rows: document size, filter predicates, compression, indexes, network latency, partition count, and contention all matter.

## 6. Should you create a secondary index for a rarely run query?

**Secondary indexes** speed up reads at the cost of extra work on every insert or update to indexed fields. For an infrequent query, weigh **read benefit** against **continuous maintenance cost**.

Example:

~~~text
Collection products:
  5,000,000 documents
  10,000 updates/hour to product fields

Admin query:
  Once/month search products by deprecatedField
~~~

Creating an index on `deprecatedField` keeps it alive and maintained all month long even though it is queried for only a few minutes.

### Decision criteria

| Question | If the answer is "yes" | Direction to consider |
| --- | --- | --- |
| Needs fast interactive response? | Staff work live and wait seconds | Index / read model may be worthwhile |
| Critical during incidents? | Needs rapid diagnosis to restore service | Cannot rely on multi-hour scans |
| High filter selectivity? | Only a few records match out of millions | Index strongly cuts reads |
| Indexed attribute mutates often? | Many updates per second | Higher index write overhead |
| Dataset growing steadily? | Today's 5-min scan becomes hours next year | Evaluate future scale |
| Can move to batch/analytics? | Real-time response not needed | Avoid adding transactional indexes unnecessarily |
| Index bounded by partition? | Query lacks partition key | Understand fan-out and real index mechanics |

Conclusions must rest on the **overall workload**. An index for a rare yet mission-critical lookup can make total sense. An index solely for occasional ad-hoc convenience may not.

### MongoDB example: lookup by payment reference

Suppose staff need to find an order by payment reference code:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  paymentReference: 1
});

db.orders.find({
  tenantId: "T17",
  paymentReference: "PAY-8821"
}, {
  _id: 1,
  orderId: 1,
  status: 1,
  paymentReference: 1
}).limit(10);
~~~

An index on `tenantId + paymentReference` supports this lookup and scopes queries to a tenant. Before deploying in production, verify whether `paymentReference` is unique per tenant, nullable/missing, mutable over time, and what uniqueness guarantees apply.

In MongoDB you can inspect the query plan:

~~~javascript
db.orders.find({
  tenantId: "T17",
  paymentReference: "PAY-8821"
}).explain("executionStats");
~~~

`executionStats` reports keys/documents examined and execution time under current conditions. **A current query plan does not guarantee performance across all data volumes, versions, or loads.** Index creation also carries build, storage, and write costs; manage it like any system change.

## 7. Infrequent queries in wide-column stores: what if the partition key is missing?

In Cassandra and query-driven wide-column layouts, tables are tuned for knowing the **partition key** and reading along **clustering columns**. Example:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_month text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This table serves:

> "Get the newest orders of customer C42 in November."

Yet an admin sometimes wants:

> "Find all orders in FAILED status on Nov 14 for tenant T17."

This query lacks `customer_id`. You cannot expect the DBMS to search every partition efficiently merely because a `status` column exists. Using `ALLOW FILTERING` as a design shortcut triggers wide scans and unpredictable latency at scale.

Options commonly considered:

1. **A read table by status/day/tenant** with an appropriate partition key and bounded buckets.
2. **Secondary indexing** per the real capabilities and trade-offs of the deployed Cassandra version.
3. **A search/analytics store** for flexible filters and reporting.
4. **Controlled batch scans** when the query is genuinely rare and can run off the online path.

Example dedicated admin read model:

~~~text
orders_by_tenant_status_day
  partition key: (tenant_id, status, day_bucket[, optional shard])
  clustering: created_at, order_id
  query: Find orders of status X in one day
~~~

This is a **sketch**, not a complete table. In production, control partition size/heat, status transitions, bucket/shard fan-out, and consistency with source orders. When an order moves from `FAILED` to `RETRIED`, the read table must update or delete the old entry cleanly to prevent stale admin results.

### Do not duplicate the whole dataset for one rare query

A new table adds writes, storage, sync risk, and error handling. If the `FAILED` query runs once a quarter with no interactive urgency, a daily analytics job may be preferable. If support relies on it during every payment incident, priority and response SLAs can justify a dedicated access path.

## 8. How do reports differ from transactional queries?

**OLTP** (*online transaction processing*) and **OLAP** (*online analytical processing*) are two workload styles, not rigid labels for every DBMS.

| Aspect | Transactional / OLTP | Reporting / analytical / OLAP |
| --- | --- | --- |
| Question | "What is order O-1042's current status?" | "Daily revenue by shop and channel this quarter?" |
| Dataset read | Usually one or a few records | Potentially millions of records |
| Operations | Point reads, conditional updates, transactions | Scans, filters, grouping, joins/aggregations |
| Latency requirement | Usually low, synchronous | Batch or interactive, per business need |
| Freshness | May need read-after-write or authoritative source | Lag acceptable; must be explicitly defined |
| Storage optimization | By key, partition, point updates | Columnar scans, compression, partition pruning, materialization |
| Main risk | Violating invariants, write contention | Resource exhaustion, inaccurate metrics, broad scans |

This explains why a DBMS optimized for keyed order-status reads is often not ideal for running every aggregate report.

### Example: daily revenue report

A report expressed in illustrative SQL:

~~~sql
SELECT CAST(paid_at AS DATE) AS business_date,
       currency,
       COUNT(*) AS paid_order_count,
       SUM(paid_amount) AS paid_total
FROM payments
WHERE tenant_id = 'T17'
  AND paid_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND paid_at <  TIMESTAMP '2026-12-01 00:00:00'
  AND status = 'SUCCEEDED'
GROUP BY CAST(paid_at AS DATE), currency
ORDER BY business_date, currency;
~~~

This is a **reporting query shape**, not a guarantee every NoSQL DBMS runs SQL or `GROUP BY` identically. In practice, define:

- Is `paid_at` payment success time or payment creation time?
- Are report dates in UTC or accounting timezone?
- Is `paid_amount` in minor units, decimal, or rounded?
- Are refunded orders deducted on the payment date or the refund date?
- Could duplicate payment callbacks be double-counted?
- Can late payments or adjustments arrive after the report closes?
- Must results freeze at a published cut-off?

A fast report that violates these business rules **fails requirements**. Choosing an analytical store and indexes is only part of the solution.

## 9. Five options for serving reports

### Option A — Query the transactional source directly

**Fits when:** data is small, reports are light and infrequent, DBMS supports them, and online load tolerates them.

**Pros:** fewer moving parts, reads live source immediately, no separate reporting sync pipeline.

**Cons:** large reports contend with transactions, cost scales with data; aggregation support depends on DBMS.

### Option B — Paginated or partitioned batch jobs

**Fits when:** reports do not need synchronous request execution, follow a schedule, and process big datasets in chunks.

**Pros:** rate-limiting, checkpoints, retries, and off-peak scheduling.

**Cons:** results are not real-time; must handle skips/duplicates across retries and concurrent mutations during scans.

### Option C — Summary tables / materialized views

**Fits when:** the same metrics are read repeatedly, aggregations are stable, and update rules are clear.

~~~text
OrderPaid / OrderRefunded events
            │
            ▼
    Projection consumer
            │
            ▼
 daily_revenue_by_tenant
   (tenant_id, business_date, currency)
            │
            ▼
      Dashboard / Report
~~~

**Pros:** fast report reads without scanning detailed sources every time.

**Cons:** must handle duplicate events, late events, refunds, aggregation-rule changes, lag, and rebuilds. Never treat an async projection as an authoritative transactional ledger unless business rules permit.

### Option D — Sync to a dedicated analytical warehouse

**Fits when:** heavy scan queries, multi-dimensional aggregations, large datasets, flexible ad-hoc analytics, or broad historical analysis exist.

The system streams data via CDC, event streams, or batch exports into an analytical store tuned for such workloads.

**Pros:** isolates analytics from transactional paths, supports BI tools, scales independently.

**Cons:** extra pipeline, sync lag, storage cost, schema management, authorization, sensitive-data governance, and source–target reconciliation.

### Option E — Export snapshots for offline analysis

**Fits when:** requests are very rare, longer turnaround is acceptable, and standing analytical infra is unwarranted.

For example, periodically export a window into an appropriate format, record the snapshot watermark, and analyze the export inside a controlled environment.

**Cons:** snapshots go stale; must manage personal/sensitive data, completeness, export lifetime, and post-use deletion.

| Criterion | Direct | Batch | Rollup | Analytics store | Offline export |
| --- | --- | --- | --- | --- | --- |
| Moving parts | Low | Medium | Medium | Higher | Varies by process |
| Load on source DB | Potentially high | Can be throttled | Projection writes/updates | Via sync pipeline | High during export |
| Freshness | Live source | Per job run | Per update lag | Per pipeline lag | Per snapshot |
| Query flexibility | Per source DBMS | Per job logic | Pre-aggregated dimensions | Usually higher | Per offline tools |
| Operations | Initially simple | Needs checkpoints/retries | Needs reconciliation/rebuild | Needs pipeline ops & auth | Needs file & security governance |

## 10. Reports must be accurate in time, not just by key

Common timestamps:

- **Event time:** when the business event actually occurred.
- **Ingestion time:** when the system received the data.
- **Processing time:** when the job processed it.
- **Business date:** accounting/business date, potentially differing from UTC date.
- **Cut-off / watermark:** boundary defining which data is considered processed or closed by policy.

Suppose a payment succeeds at 23:55 on Nov 30, yet the `PaymentSucceeded` event is processed by a consumer at 00:10 on Dec 1:

~~~text
Event time:      2026-11-30T23:55:00Z
Processing time: 2026-12-01T00:10:00Z
~~~

By **event time**, the transaction belongs to Nov 30; by **processing time**, it lands in Dec 1. No single choice fits every business; reports must state the rule and handle late arrivals explicitly.

### Reconciling source data against reports

An aggregated projection can drift because:

- Consumers processed an event twice.
- Events were dropped during downtime.
- A refund arrived after report finalization.
- Schema changes caused the pipeline to misread a field.
- A backfill job re-ran and double-counted totals.

To prevent this, design:

1. **Event IDs or deduplication business keys** at the required scope.
2. **Meaningful progress watermarks** (offsets, checkpoints, watermarks).
3. **Update/recompute rules** when source data changes.
4. **Periodic reconciliation** of counts and amounts between source and output at matching cut-offs.
5. **Rebuildability** of projections from a source with sufficient retention.

"Eventual consistency" never means permanent financial inaccuracy. It merely acknowledges lag; the system still needs guaranteed convergence, drift detection, and repair.

## 11. Large data exports: pagination, checkpoints, and consistency

Exporting millions of records **must never** buffer the entire result in RAM or return everything in one synchronous HTTP response. Design it as a **stateful job**.

~~~text
Admin requests export
          │
          ▼
Authenticate permissions, verify tenant scope
          │
          ▼
Create export job + timestamp/cut-off
          │
          ▼
Worker reads data by page/bucket
          │
          ├── Write output chunk
          ├── Save checkpoint
          ├── Enforce resource limits
          └── Retry on error
          │
          ▼
Verify record counts, job status
          │
          ▼
Deliver output via authorized channel
          │
          ▼
Delete temporary files upon expiration
~~~

### Export-friendly pagination

Use a deterministic order, such as `(createdAt, orderId)`, and a cursor or partition/bucket reader resumable after failure.

~~~text
Input:
  tenantId = T17
  createdAt in [start, end)
  jobCutoff = time or snapshot identifier

Checkpoint:
  lastCreatedAt
  lastOrderId
  processedCount
  outputChunkNumber

Each batch:
  Read next N rows
  Write one output chunk safely
  Persist checkpoint after successful chunk write
~~~

This is **design pseudocode**, not a cross-DBMS snapshot guarantee.

If records can be inserted or edited during export:

- Sort-key cursors resume cleanly yet do not guarantee an immutable snapshot.
- A simple cut-off timestamp bounds time only if write rules uphold its semantics.
- Snapshot/consistent-read transactions, versioned data, or dataset freezing may be required for strict financial exports.
- Batches may rerun; outputs need job IDs and idempotent chunk writes to prevent duplicate rows.

Financial exports require knowing **"as of what exact time is this data closed"** and how late updates are handled. That matters just as much as indexes.

### MongoDB example: paginated range read

Illustrative syntax on an `orders` collection with an index matching the filter/sort pattern:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: 1,
  _id: 1
});

const cursor = db.orders.find(
  {
    tenantId: "T17",
    createdAt: {
      $gte: ISODate("2026-11-01T00:00:00Z"),
      $lt: ISODate("2026-12-01T00:00:00Z")
    }
  },
  {
    _id: 1,
    orderId: 1,
    createdAt: 1,
    status: 1,
    totalVnd: 1
  }
).sort({ createdAt: 1, _id: 1 }).batchSize(500);

while (cursor.hasNext()) {
  const order = cursor.next();
  // Write one line to checkpointed output at the job layer.
  // Never buffer all orders in an in-memory array.
}
~~~

`batchSize` tunes how the driver/shell fetches batches; it **does not create durable checkpoints**, guarantee exactly-once runs, or replace API pagination. On large datasets, holding one cursor open for long periods has operational limits; production jobs often split key ranges or issue bounded page queries, checkpointing after each page.

The sample intentionally omits exporting sensitive data or running deletes. In production, exported artifacts require access control, encryption, retention, and auditing.

## 12. How to isolate reporting queries from online traffic?

Not every project needs a dedicated analytics cluster. Pick isolation levels matching scale and needs:

1. **Off-peak scheduling:** simplest, yet offers no protection when real traffic spikes or multiple jobs overlap.
2. **Concurrency caps and read rate-limiting:** lowers resource saturation risk in exchange for longer runtimes.
3. **Run on read replicas** when supported by DBMS and topology, mindful of replication lag and infra impact.
4. **Reporting tables/projections:** cuts source reads at the cost of sync work.
5. **Stream to an analytics warehouse:** separates OLTP and OLAP cleanly.
6. **Export snapshots offline** when queries are very rare and lack urgency.

### Are read replicas free?

No. Replicas still apply incoming writes and consume CPU, I/O, network, memory, and disk. A heavy scan on a replica can inflate replication lag or contend for resources. In distributed stores with tunable consistency, replica reads can lag the primary.

**Separating execution location** is only one piece. Define **acceptable staleness**, priority under contention, and safeguards preventing reports from violating user-facing SLOs.

### Job governance example

~~~text
Job policy:
  concurrency: maximum 2 report jobs per tenant (illustrative)
  batchSize: bounded and configurable
  rateLimit: adjust by observed system load
  timeout: finite, with safe resume
  checkpoint: persisted after committed output chunk
  retry: bounded with backoff
  scheduling: outside peak when possible
  cancellation: supported and audited
  observability: rows scanned, rows written, lag, error
~~~

Values are illustrative, not universal limits across all systems. Real quotas must come from testing and operational metrics.

## 13. Administrative operations: distinguish read-only observation from mutating writes

An admin task may read one record—or update an entire tenant's data. Classify by **impact level**:

| Category | Example | Main risk |
| --- | --- | --- |
| **Read-only inspection** | Find records failing schema checks, inspect status | Overly broad query, data leakage |
| **Investigation / reconciliation** | Compare source–target, find payments missing orders | Unsynced data, false positives |
| **Single-entity fix** | Approved order-status correction | Violating business rules, missing audit trail |
| **Bulk fix** | Normalize phone area codes | Overwriting concurrent updates, wrong tenant scope |
| **Migration** | Upgrade schema v1 to v2 | Old clients breaking, concurrent writes |
| **Rebuild derived data** | Rebuild search index | Double-writes, lag, missing results during swap |
| **Deletion / retention** | Purge sessions, delete data on request | Over-deletion, leftovers in backups/indexes |
| **Recovery** | Restore from replica/backup | Losing recent changes, post-restore inconsistency |

**Rare operations never get a pass on safety.** On the contrary, because they run rarely, they are far less battle-tested than daily paths.

### Safe administrative workflow

A sound workflow for mutating admin tasks:

~~~text
1. Identify ticket, purpose, requester, and approver (if required).
2. Authenticate operator and authorize tenant/resource scope.
3. Define record selection predicates and preconditions.
4. Dry-run/preview: verify count + sample + blast radius.
5. Take backup/snapshot or verify recovery plan where appropriate.
6. Execute in bounded batches with safe conditional writes.
7. Record audit log: who, when, why, how many changed.
8. Reconcile counts and states post-run.
9. Record errors, unfinished work, checkpoints, and retry strategy.
10. Close job only after verification evidence is complete.
~~~

**A dry-run alone does not guarantee safety** if data mutates between preview and execution. Evaluate concurrency, locking/versioning, transaction boundaries, and conditional writes at apply time.

## 14. Admin example: conditional migration of legacy documents

Suppose some MongoDB products still carry `schemaVersion = 1` with price under `priceVnd`. The new app uses:

~~~json
{
  "schemaVersion": 2,
  "price": {
    "amount": 150000,
    "currency": "VND"
  }
}
~~~

We must migrate data without overwriting a document edited by staff while the batch runs.

### First: inspect and scope the target set

~~~javascript
db.products.countDocuments({
  tenantId: "T17",
  schemaVersion: 1,
  priceVnd: { $type: "number" }
});

db.products.find({
  tenantId: "T17",
  schemaVersion: 1
}, {
  _id: 1,
  schemaVersion: 1,
  priceVnd: 1,
  revision: 1
}).limit(20);
~~~

The goal is measuring counts and surfacing edge cases: missing prices, invalid negative prices, strings instead of numbers, or differing versions. Never default unreadable prices to `0` just to force a job to finish.

### Next: conditionally update each record

Pseudocode:

~~~text
For each eligible product:
  Read product with _id, tenantId, schemaVersion, revision, priceVnd
  Validate priceVnd and business rules
  Compute new price object
  Update only if:
       _id matches
       tenantId matches
       schemaVersion is still 1
       revision is still the expected revision
  Set new price and schemaVersion = 2
  Increment revision
  Record outcome and checkpoint
~~~

In MongoDB, a single-document conditional update:

~~~javascript
db.products.updateOne(
  {
    _id: "P-1001",
    tenantId: "T17",
    schemaVersion: 1,
    revision: 7,
    priceVnd: 150000
  },
  {
    $set: {
      price: { amount: 150000, currency: "VND" },
      schemaVersion: 2
    },
    $inc: {
      revision: 1
    },
    $unset: {
      priceVnd: ""
    }
  }
);
~~~

**This example uses hardcoded values**, not a full-dataset migration script. The app must read `priceVnd` from each document and validate it before issuing the update. `matchedCount = 0` means the record no longer matches preconditions—version changed, deleted, or data differed; log it for handling rather than assuming success.

If v1 readers are still live, `$unset priceVnd` immediately can break them. Rollouts usually require readers supporting v1/v2, switching writers, backfilling, and only then dropping legacy fields.

### Why not run a single global update command by default?

A single mass update makes per-record error handling hard, triggers huge write bursts, and lacks per-batch checkpoints. For multi-million-record migrations, plan:

- Throughput throttling.
- Progress checkpoints to resume after stops.
- Handling conflicts with online writes.
- Detecting and repairing invalid documents.
- Rollback capability using prepared state.
- Impact on secondary indexes, CDC, and downstream consumers.

Not every bulk update is bad; small, controlled tasks can use suitable bulk APIs. What matters is **evaluating safety and operability before running**.

## 15. Data deletion and retention are distinct access patterns

A system may keep sessions for 30 minutes, technical logs for 30 days, orders per statutory rules, and reports long-term. Cleanup paths must be designed upfront.

### TTL does not mean "delete every copy"

A DBMS may support TTL to expire records over time. Yet data can still linger in:

- Read replicas per DBMS mechanics.
- Search indexes, caches, or derived read models.
- Event pipelines and analytical warehouses.
- Snapshots, backups, and exported files.

Therefore, a "delete user data" request **cannot simply mean running `DELETE` on one document**. Map the data flow, permission scopes, and retention/deletion policies across derived stores and backups too.

### Deletion in wide-column stores has specific costs

In systems like Cassandra, deletes and TTLs create **tombstones** and rely on compaction rather than reclaiming disk immediately. Scanning across tombstones degrades query performance unless retention, partitioning, and compaction align.

**Time-bucketed** data makes identifying historical scopes easier, yet buckets **do not delete data by themselves**. Actual deletion, recovery, and retention guarantees depend on the DBMS and configuration.

### Deletion requires an identifying query

For example, deleting all data of one tenant must locate:

~~~text
Authoritative store: orders, customers, addresses
Derived stores: search index, cached read models
Event/log systems: subject to retention and legal policy
Backups: deletion/expiration policy as applicable
Exports: previously generated files and access paths
~~~

Finding all records belonging to a tenant can be **a critical access pattern**, even if it never appears in end-user UI. If the initial design cannot locate a tenant's data, administrative cleanup and deletion become very risky.

## 16. Reindexing and backfills: read-heavy, write-heavy, rerunnable

**Rebuilding a search index** typically involves:

~~~text
Authoritative source
       │
       ├── Read initial snapshot / record list
       │          │
       │          ▼
       │    Build new index
       │
       └── Capture changes occurring during backfill
                  │
                  ▼
          Catch up on live updates
                  │
                  ▼
          Reconcile and switch readers
~~~

Questions to answer:

1. In what order does the job read data to support checkpointing?
2. When a document updates **after snapshot yet before index finish**, could the index overwrite new values with old ones?
3. Do record IDs and versions enable idempotent reprocessing?
4. Once built, how do we verify the index caught up with live changes?
5. Can readers switch to the new index controllably and roll back on errors?
6. Does the job degrade online read/write latency?

**Never** simply scan all data and declare the index complete while the source receives continuous writes. You need a live sync mechanism during backfill, such as CDC, an event log, or versioned conditional writes.

A rarely executed index-rebuild requirement still belongs in the access-pattern inventory because it heavily impacts partition scans, throughput, and cross-store consistency.

## 17. Administrative queries require strict authorization and scoping

Permissions for support agents, accountants, data admins, and batch services should differ. One account allowed to query every tenant's data just to handle rare cases creates severe risk.

Principles to enforce:

- **Least privilege:** read-only accounts for read-only tasks; mutations use separate narrowly scoped roles.
- **Tenant and purpose scoping:** never rely solely on key prefixes or client-supplied parameters.
- **Omit unnecessary sensitive fields:** mask or drop fields the task does not need.
- **Auditing:** record who ran the task, when, data scope, results, reason, and approvals if required.
- **Quotas:** cap row counts, rates, runtime, concurrent jobs, and export sizes.
- **Protect exported artifacts:** storage location, encryption, access control, retention, and temp-file cleanup.
- **Environment separation:** debug scripts and staging tools should never hold production access by default.

When an admin tool accepts filter inputs, **whitelist allowed fields/operators** and use parameterized DBMS APIs. Never concatenate raw queries from user input or expose an endpoint executing arbitrary queries with admin privileges.

### Example: three operations with different scopes

~~~text
Customer:
  GetOrder(orderId)
  Scope: own orders within authenticated tenant

SupportAgent:
  FindOrdersByContact(phoneNumber, dateRange)
  Scope: assigned tenant, authorized support purpose
  Audit: search reason and operator

FinanceJob:
  ExportPaidOrders(tenantId, month)
  Scope: approved financial dataset and cut-off
  Output: protected export artifact
~~~

Never collapse these three into one broad `searchOrders(query)` API and treat authorization as an afterthought.

## 18. When data is tiny yet queries are complex

Query-driven design does not mean spinning up analytical infrastructure for every feature. If a shop has a few thousand orders, a weekly stats query may run fine directly with simple indexes and resource limits.

Avoid **over-engineering with the heaviest stack upfront** or conversely **assuming data stays tiny forever**. Design an evolutionary path:

~~~text
Early stage:
  Primary DBMS + essential indexes + simple batches

As scale grows:
  Measure p95/p99, scan volume, report runtime, write cost
      │
      ├── If healthy → keep current approach
      ├── If reports repeat → try rollups / materialized views
      └── If broad scans contend with OLTP → split out analytics
~~~

The prerequisite is **migrability**: stable IDs, exportable data, versioned schemas or clear contracts, and rebuildable pipelines.

## 19. Prioritizing rare tasks by risk and deadline

One classification scheme:

| Level | Characteristics | Example |
| --- | --- | --- |
| **Critical** | Failure or inaccuracy severely harms finances, security, or operations | Payment reconciliation, data recovery, scoped deletion |
| **Time-bound** | Must finish before a hard deadline | Month-end accounting close, pre-audit export |
| **Interactive** | Human operator awaits direct response | Support lookup by transaction ID |
| **Flexible** | Can run offline/slower without impacting core services | Exploratory analysis, investigative export |

One task can carry multiple labels: **month-end close reports** are both critical and time-bound. These are **additive tags**, not mutually exclusive buckets.

Evaluate along axes:

~~~text
Business risk         → What happens if incorrect or unavailable?
Deadline              → How soon must it finish?
Interactive latency   → How fast must a user receive the answer?
Data volume           → How many rows/bytes are touched?
Online interference   → Can it slow normal operations?
Security scope        → Who may run it and see outputs?
Recovery              → Can it safely resume or rerun?
~~~

This determines how much to invest in indexes, pipelines, observability, and safeguards.

## 20. Complete inventory example for an e-commerce system

Suppose primary sources include orders, products, payments, and customers, plus a search index and revenue reports.

| ID | Access pattern | Frequency | Access shape | Special requirements | Direction to explore |
| --- | --- | --- | --- | --- | --- |
| **SUP-R-01** | Lookup order by payment ID | Low | Exact lookup + tenant | Fast response, auth check | Secondary index or payment lookup |
| **SUP-R-02** | Lookup order by phone and date | Low | Secondary lookup + date range | Restrict personal data access | Admin read model / search |
| **FIN-R-01** | Daily/monthly revenue | Daily/monthly | Group/aggregate on large data | Cut-off, refunds, currencies | Rollup or analytics |
| **FIN-R-02** | Payment–order reconciliation | Daily | Match two datasets | Accurate, rerunnable | Checkpointed batch job |
| **AUD-R-01** | Status change history | On audit | Entity ID + time | Complete history & audit trail | Indexed event history / snapshots |
| **OPS-R-01** | Export orders by tenant/year | Low | Full range scan | Pagination, snapshots, file security | Rate-limited export batch |
| **OPS-W-01** | Schema migration v1→v2 | Batched | Scan + conditional update | OCC, retries, preserve live edits | Batch migration |
| **OPS-W-02** | Rebuild search index | On demand | Full scan + derived writes | Live catch-up, cutover | Backfill + CDC/events |
| **OPS-W-03** | Delete expired data | Scheduled | Range lookup + delete/expire | Retention, replicas, indexes, audit | TTL/partition lifecycle + workflow |
| **ANL-R-01** | Behavioral customer cohort analysis | Periodic/exploratory | Multi-dimensional scan/aggregate | Must not slow checkout | Analytical store |

### Analysis of three representative requirements

**SUP-R-01 — Rare yet interactive:** A secondary index on `tenantId + paymentId` can be worthwhile because support staff must locate orders quickly during complaints. Do not force staff to wait hours for a batch just because the query is infrequent.

**FIN-R-01 — Rare yet heavy:** If a daily report reads 50 million transactions each run, evaluate pre-aggregation or analytics even without millisecond interactive SLOs.

**OPS-W-02 — Rare yet cluster-wide impact:** Reindexing may happen only during schema upgrades or incident recovery. Still, you need rerunnability and safeguards so source scans do not degrade customer traffic.

## 21. Architecture decision sheet per access pattern

After inventorying, use a decision table:

| Condition | What to explore first? | What to verify |
| --- | --- | --- |
| Lookup one entity by ID | Primary access path | Is ID canonical/unique and properly authorized? |
| Rare secondary lookup needing few-second response | Secondary index / lookup | Index write cost and selectivity |
| Very rare, non-urgent, read-heavy query | Batch / async export | Throttling, checkpoints, deadlines |
| Same metric report viewed repeatedly | Rollup / materialized view | Lag, accuracy, refunds, rebuilds |
| Arbitrary multi-dimensional reporting on big data | Separate analytical warehouse | Sync pipeline, sensitive data, cost |
| Admin bulk edits | Batched conditional updates | Preview, OCC, audit, retries |
| Tenant/time-based deletions | Retention / deletion workflow | Exact scope and all replicas |
| Recovering indexes after failures | Backfill + catch-up | Idempotency, consistency, cutover |

No row decides itself solely from the word "rare". Validate proposed directions against **data scale, business rules, and specific DBMS capabilities**.

### If unsure between SQL, document, wide-column, or graph

Guiding questions:

- **Key–value:** does the query know the key? If not, is there an auxiliary lookup or safe export path?
- **Document:** do indexes fit rare filters, are fields inside nested arrays, is schema consistent?
- **Wide-column:** is the partition key known, does the query force multi-partition/bucket fan-out, is a read model needed?
- **Graph:** do admin queries search nodes by property or traverse deep relationship networks, and what is the branching factor?
- **RDBMS:** can indexes/JOINs/aggregates and replicas serve it without overloading transactions?
- **Analytics/search:** does the query match full-text/columnar aggregation features and sync lag tolerances?

These are **access-pattern questions**, not rigid one-to-one mappings from workload labels to specific products.

## 22. Observability and testing for infrequent queries

For a query running once a month, daily traffic graphs reveal little about its performance. **Pre-test on realistically shaped datasets** and monitor live runs closely.

### Useful metrics

| Metric | What it reveals |
| --- | --- |
| Rows/documents examined | Volume of data inspected |
| Rows returned | Useful result count |
| Partitions/shards touched | Distributed fan-out scope |
| Bytes read/written | I/O and network cost |
| p95/p99 latency for interactive tasks | User-experienced latency |
| Job elapsed time | Batch completion duration |
| CPU, disk, memory, network during job | Resources consumed |
| Online request latency during job | Interference with transactional paths |
| Retry count, failures, checkpoint progress | Reliability and resumability |
| Reconciliation mismatch count | Accuracy of reports or projections |
| Replica/consumer lag | Sync freshness |

### Pre-deployment evaluation workflow

~~~text
1. Pick query shape and representative dataset.
2. Document target: interactive latency or batch deadline.
3. Inspect query plan/trace on the target DBMS.
4. Measure records/partitions read and I/O volume.
5. Measure impact on online requests while the job runs.
6. Test under data growth and skewed distributions.
7. Test failures, pauses, retries, and safe cancellation.
8. Lock in execution path and operational guardrails.
~~~

`EXPLAIN`, profilers, and traces show how the DBMS plans/executes a query under a specific configuration. Never run ad-hoc mutating commands or write-heavy profiling in production just to measure; use staging environments, anonymized data, and proper approvals.

## 23. Misconceptions that lead to mistakes

**"This query runs rarely, so it doesn't need design."** False: it can scan the whole cluster or be mandatory for incident recovery.

**"Any index that speeds up a query should be added."** False: indexes add storage, write, update, and operational costs. Weigh against frequency and criticality.

**"With a read replica, reports running there never affect online traffic."** Not guaranteed: replicas still contend for resources and can accumulate replication lag.

**"The report returns only 10 rows, so it's lightweight."** Not necessarily: computing 10 summary rows may scan millions of records.

**"Running a one-off bulk update script is no big deal."** False: rare bulk mutations can cause severe data corruption without proper conditions, concurrency guards, and checkpoints.

**"Just add ALLOW FILTERING and Cassandra finds anything efficiently."** Incorrect: making a query execute does not guarantee acceptable complexity or latency at scale.

**"Setting TTL deletes all related data."** No: check replicas, caches, search indexes, exports, backups, and retention policies.

**"Materialized views are always exact at source commit time."** Never assume this: sync mechanics and lag depend on architecture/DBMS.

**"Once a batch job finishes, the numbers are guaranteed right."** No: verify business semantics, duplicate handling, late arrivals, and cut-off boundaries.

**"Admins have elevated access, so per-tenant checks aren't needed."** False: admin access requires stricter monitoring, purpose limits, and auditing than normal operations.

## 24. Practice exercises

### Exercise 1 — Should an infrequent query get an index?

A collection has 8 million product documents. Daily price updates total 50,000 writes. Once a month, admins query all products with `legacyCode = 'X'` and accept waiting up to 30 minutes.

List what information to gather before creating a secondary index and propose at least two alternatives.

**Hint:** check matching record count, update frequency of `legacyCode`, current scan time, online impact, growth rate, latency needs, and whether batch/analytics tools already exist. Evaluate an index vs. a rate-limited batch; never decide from frequency alone.

### Exercise 2 — Duplicate-free revenue reporting

A system receives `OrderPaid` events with at-least-once replayable delivery. Reports currently add `amount` on every received event. After a restart, replayed events inflated revenue.

Explain the root cause and propose a safe projection-update mechanism.

**Hint:** require event/transaction identifiers and idempotent processing; track progress, deduplicate within an appropriate atomic scope, reconcile against authoritative data, and preserve rebuildability.

### Exercise 3 — Admin query missing partition key

Cassandra table `orders_by_customer_month` is partitioned by `tenantId + customerId + month`. Staff need all `FAILED` orders for one tenant on a given day.

Why won't this query run efficiently merely because a `status` column exists? Name at least three solutions and their trade-offs.

**Hint:** query lacks the partition key; consider a tenant–status–day read table, a compatible secondary index, or batch/search/analytics, weighing sync cost and fan-out.

### Exercise 4 — Exporting while writes occur

An export paginates a month's orders. Mid-run, backdated orders arrive and existing orders change status. Is a `createdAt` cursor alone enough to guarantee an immutable snapshot export?

**Hint:** not necessarily. Define snapshot/cut-off rules, handling of backdated writes, versioned data, and reconciliation or re-export capabilities for strict financial requirements.

### Exercise 5 — Migration during live user edits

A migration reads a document at `revision = 7` and plans to write `schemaVersion = 2`. Before it writes, a user updates the document to `revision = 8`. What should the migration do?

**Hint:** conditionally update by `revision`, detect conflict, re-read and reapply rules or route to retry queue; never overwrite blindly from an old snapshot.

### Exercise 6 — Classifying criticality

Rank these scenarios by **frequency, resource footprint, risk, and deadline**:

~~~text
A. Support looks up an order by payment ID.
B. Month-end payment reconciliation report.
C. Total-revenue dashboard updating every minute.
D. Full product reindex after an incident.
E. Customer data deletion upon valid request.
~~~

**Hint:** A is rare and interactive; B is infrequent yet critical/time-bound; C is frequent and projection-friendly; D is rare and heavy; E may be rare yet high-risk requiring exact audit and scoping.

### Exercise 7 — Protecting the checkout path

An analytics job runs at 1:00 AM, yet during promo campaigns checkout traffic stays high. The job spikes disk I/O and degrades checkout p99. Propose throttling mechanisms, impact measurements, and conditions to pause the job.

**Hint:** concurrency/rate limits, flexible scheduling, small pages, moving to read replicas/analytics if suitable, monitoring p99 and queue depth, supporting pause/resume/cancel.

## 25. Specification template for an infrequent query or admin job

A team can standardize on a template:

~~~yaml
id: OPS-W-09
name: "Rebuild product search index"
purpose: "Recover or upgrade search projection"
requester: "Search operations team"
approvalPolicy: "According to environment and data risk"
frequency: "On demand"
operationType: "Bulk read + derived writes"
sourceOfTruth: "Product service"
scope:
  tenant: "One tenant or authorized all-tenant scope"
  dataRange: "Explicitly selected"
dataVolume:
  estimatedRows: "TBD"
  peakSize: "TBD"
consistency:
  sourceCutoff: "Defined by job"
  catchUpChanges: "Required before cutover"
idempotency:
  key: "Stable entity ID and source version"
execution:
  mode: "Async job"
  concurrencyLimit: "Set from workload tests"
  checkpoint: "Persisted"
  cancellation: "Supported"
  retry: "Bounded and resumable"
security:
  role: "Restricted operator/service"
  audit: "Job ID, actor, scope, start/end, outcome"
validation:
  compareCounts: true
  compareRepresentativeRecords: true
  checkConsumerLag: true
rollback:
  approach: "Switch readers back to previous valid index if possible"
impactMonitoring:
  - online_p95_p99
  - bytes_read
  - database_cpu_io
  - search_index_lag
  - job_error_rate
~~~

This is an **illustrative specification**, not an auto-run config. `TBD` fields must be verified; never ship a job to production while critical operational constraints remain unknown.

## 26. Conclusion: optimize proportionally, protect what matters

When evaluating infrequent queries, reports, and administrative operations in query-driven NoSQL design, keep three principles in mind:

1. **Low frequency does not mean low value.** Support lookups, reconciliations, data recovery, and deletions may run rarely yet carry immense business, legal, or operational importance.
2. **Never optimize one query in isolation from the whole workload.** Secondary indexes, auxiliary read tables, and analytics warehouses carry ongoing maintenance cost; batch scans can starve transactional paths.
3. **Ensure correctness and recoverability before tuning speed.** Reports need explicit cut-offs, duplicate/late-data handling, refund rules, and reconciliation; admin tasks need scope limits, authorization, dry-runs, audits, checkpoints, and error recovery.

A sound design decision documents **access pattern, authoritative data source, latency/deadline, resource budget, freshness/consistency, authorization, and failure recovery**. Only once those requirements are clear can you choose properly among **direct queries, secondary indexes, batches, read models, rollups, or separate analytical warehouses** at the right investment level for the whole system.
