# Documenting Trade-offs Across Read Cost, Write Cost, Storage, and Complexity

## 1. Why document trade-offs when designing NoSQL?

NoSQL database design usually starts from **access patterns**: who reads the data, which keys filter it, how many records are returned, how they are sorted, and how frequently they mutate. From those queries, the team decides whether to embed or reference data, which indexes to build, whether to use one or multiple tables/collections, how to partition, and whether to maintain read replicas/views.

Every choice typically improves one dimension while raising cost along another:

- **Faster reads** may demand extra indexes, data copies, or query-specific tables.
- **Simpler writes** may force read queries to touch multiple sources or scan broad datasets.
- **Less storage** may force joins/traversals or runtime computation during reads.
- **A seemingly simple read API** may shift heavy work onto data synchronization, error handling, or operating multiple pipelines.
- **Spreading across many partitions to relieve hotspots** may force ordered list queries to read multiple partitions and merge results.

If you merely write "chose denormalization to improve performance", future readers will not know **which queries sped up, by how much, how write/storage costs shifted, what consistency risks arose, and when to revisit the choice**.

Therefore, a sound design decision must **document options, assumptions, evidence, trade-offs, acceptance criteria, and revisit triggers**. This lesson focuses on the skill of recording those trade-offs measurably so they stay actionable as the system evolves.

### Learning objectives

After this lesson, you will be able to:

1. Classify **read, write, storage, and complexity** costs in NoSQL design.
2. Compare alternatives such as **embedding, referencing, auxiliary indexes, and materialized read models** against the same workload.
3. Build trade-off tables with metrics, assumptions, and evidence confidence levels.
4. Write a verifiable, maintainable **Architecture Decision Record (ADR)**.
5. Define **revisit triggers** when traffic, query patterns, or consistency requirements change.

---

## 2. Four cost dimensions to record

### 2.1. Read cost

Read cost is more than query execution time alone. It includes:

- Number of DBMS requests and network round-trips.
- Documents, rows, partitions, index entries, or bytes read.
- CPU spent filtering, deserializing, aggregating, or sorting.
- Memory allocated for sorts, aggregations, and intermediate buffers.
- Disk I/O and cache hit/miss ratios.
- Shards/replicas involved; query fan-out.
- **p50, p95, p99** latency, timeout rate, and peak load behavior.
- Bytes returned to the application after projection or pagination.

For instance, a screen needs an order and 20 line items: if embedded cleanly in one document, the app fetches one document instead of many requests. Yet if that document holds a massive history array, one read transfers huge unnecessary payloads.

**Document this:** "Q1 reads one document at p95 = 18 ms, returning 6 KB" is far more useful than "embedding reads fast".

### 2.2. Write cost

A single business write can generate many physical or logical operations:

- Writing the source document/table.
- Updating primary and secondary indexes.
- Maintaining copies across query-specific read tables.
- Replicating to replicas per DBMS policy.
- Updating caches or emitting sync events.
- Writing audit/outbox logs or retrying failed operations.
- Handling transactions, locks, conflicts, and *idempotency*.

Consider updating a product's price. In a referenced model, the system edits only the current product document. In a model duplicating current name/price into millions of other documents, one update triggers massive record writes.

**Write amplification** is the phenomenon where one logical change creates extra write work. Specify which amplification you mean: application-updated records, indexes maintained, or internal engine/compaction I/O. These quantities are not equivalent.

### 2.3. Storage cost

You cannot count only raw JSON bytes or business row counts. Storage costs include:

- Encoded/stored primary data.
- Indexes and metadata.
- Data copies or denormalized read models.
- Replication factor and cross-region copies.
- Tombstones, old versions, write-ahead logs, or operational engine structures.
- Backups, snapshots, and historical retention policies.
- Hot/cold storage tiers and cloud per-read/write billing units.
- Temporary space spikes during compaction, migration, or index rebuilds.

100 GB of raw data at replication factor 3 **does not mean an exact 300 GB bill**: indexes, compression, snapshots, metadata, partitioning rules, backups, and service pricing all apply. Still, rough multiplication signals how cost scales with replicas.

### 2.4. Complexity cost

Complexity is hard to convert directly into dollars, yet it drives delivery time and failure probability.

Divide it into four groups:

| Category | Manifestation | Questions to document |
|---|---|---|
| **Application** | Multiple read paths, fan-out, result merging, cache invalidation | How many steps are needed to serve one API? |
| **Consistency** | Multiple copies to sync, late data handling, duplicate events | Where is the source of truth? How much drift is allowed? |
| **Operations** | Monitoring pipelines, view rebuilds, repair, backups, migrations | When a step fails, how is it detected and recovered? |
| **People / process** | Multiple technologies, specialized expertise, hard reviews/onboarding | Can on-call engineers operate this safely during incidents? |

Never collapse complexity into an unexplained "2/5" score. Scores help quick summaries only when paired with **specific causes**, such as "needs retry and reconciliation across two collections", "must merge 16 buckets", or "requires a backfill workflow on schema changes".

---

## 3. Trade-offs are multi-dimensional, not pros/cons lists

The four cost categories interact continuously:

~~~mermaid
flowchart TD
    Q["Query patterns and SLOs"] --> D["Data model choices"]
    D --> R["Read cost"]
    D --> W["Write cost"]
    D --> S["Storage cost"]
    D --> C["Complexity"]
    R --> M["Measurement and observation"]
    W --> M
    S --> M
    C --> M
    M --> A["Record decision and revisit triggers"]
~~~

Examples:

- **Embedding** shipping address inside an order cuts order-detail reads and avoids joins, while making the document slightly larger.
- **Adding indexes** for status and time filters cuts read scans, yet makes every insert and status update maintain extra index entries.
- **Dedicated read tables** make a specific API read fast, yet introduce duplicate storage and sync pipelines.
- **Hash buckets** spread write load of a large tenant, yet force timeline queries to read multiple buckets and merge.
- **Caching** cuts DBMS reads on hot keys, yet adds invalidation, TTL, stale reads, and cache-failure risks.

**No option is strictly optimal across every axis.** A sound choice satisfies all mandatory constraints at acceptable total cost for the expected workload.

### 3.1. Distinguish mandatory constraints from optimizable targets

Examples:

| Category | Requirement | How to evaluate |
|---|---|---|
| **Mandatory** | A customer must never read another tenant's orders | Verify authorization and tenant scoping |
| **Mandatory** | Never create two orders for one idempotent request | Verify idempotency keys and atomic/conditional writes |
| **Mandatory** | Finalized order totals must never be wrong | Business invariants and transactions in required scope |
| **Target** | Order-list API p95 under 120 ms at design load | Load test with representative data distribution |
| **Target** | Index growth ≤ 30% over current baseline | Measure index size at expected scale |
| **Desired** | Fewer sync pipelines for simpler ops | Count moving parts and recovery workflows |

The fastest-reading option that fails data authorization or business correctness **cannot be selected** solely for high benchmark scores.

---

## 4. Start from query and mutation tables

Before comparing architectures, define what the system must do. Use an online retail system as an example.

### 4.1. Read query patterns

| ID | Query pattern | Conditions and order | Assumed share | Requirement |
|---|---|---|---:|---|
| Q1 | View order details | `orderId = ?` | 40% of reads | p95 under 100 ms |
| Q2 | Customer's 20 newest orders | `customerId`, `createdAt DESC`, tie-breaker `orderId` | 35% | p95 under 120 ms |
| Q3 | View current product info | `productId = ?` | 20% | p95 under 80 ms |
| Q4 | Monthly revenue report | `tenantId, month`, aggregate | 5% | Can run asynchronously |

Percentages and latencies are **practice assumptions**, not benchmark baselines for any specific product or DBMS.

### 4.2. Data mutation patterns

| ID | Write operation | Impact | Characteristics |
|---|---|---|---|
| W1 | Create order | Write order, line items, and checkout shipping info | Zero data loss; needs idempotency |
| W2 | Change order status | Update `status`, `updatedAt`, possibly emit events | Concurrent contention across actors |
| W3 | Change catalog product price | Affects **current** price only | Must never alter locked prices of past orders |
| W4 | Update default address | Update customer profile | Must never alter snapshots of past orders |
| W5 | Generate monthly report | Update read model / aggregates | Bounded lag acceptable |

If you omit the **write** table, teams easily pick layouts that make Q1 and Q2 fast while making W2 or W3 prohibitively expensive, creating technical debt and consistency hazards.

### 4.3. Scale and growth are part of the contract

Record:

~~~text
Working assumptions:
- 1 million active customers
- 20 million stored orders
- 6 line items/order average
- 50 line items/order in large outlier orders
- 80% read requests, 20% write requests
- 5% of customers generate 50% of queries
- Orders and history retained for multiple years
- List reads return at most 20 orders per page
~~~

Numbers here are chosen for easy comparison. In real systems, pull them from telemetry, product forecasts, and business boundaries, noting source and measurement date. More important than averages are **skewed distributions**, growth rates, and peak loads.

---

## 5. Three order-storage options to compare

### 5.1. Option A: referencing between orders and line items

~~~text
orders
  orderId
  customerId
  status
  createdAt
  totalVnd

order_items
  itemId
  orderId
  productId
  productNameAtPurchase
  priceAtPurchase
  quantity
~~~

Example documents:

~~~json
{
  "_id": "order-1001",
  "customerId": "customer-42",
  "status": "PAID",
  "createdAt": "2026-11-14T08:15:27Z",
  "totalVnd": 1050000
}
~~~

~~~json
{
  "_id": "item-1",
  "orderId": "order-1001",
  "productId": "product-8",
  "productNameAtPurchase": "Wireless Mouse",
  "priceAtPurchase": 450000,
  "quantity": 2
}
~~~

**Read Q1:** must fetch both the order and its related items, via multiple requests or aggregation/join if the engine supports it.

**Write W1:** writes order and line items in separate documents; if all-or-nothing is required, use transactions or explicit coordination.

**Storage:** reduces oversized-document risk, fitting when line counts are huge or accessed independently; adds an index on `orderId` in items.

**Complexity:** must prevent "orders missing lines" or "orphaned lines" on mid-operation failures, plus handle pagination if line counts are large.

### 5.2. Option B: embedding line items inside the order

~~~json
{
  "_id": "order-1001",
  "customerId": "customer-42",
  "status": "PAID",
  "createdAt": "2026-11-14T08:15:27Z",
  "shippingAddress": {
    "city": "Da Nang",
    "street": "12 Nguyen Van Linh"
  },
  "items": [
    {
      "lineId": "line-1",
      "productId": "product-8",
      "productNameAtPurchase": "Wireless Mouse",
      "priceAtPurchase": 450000,
      "quantity": 2
    },
    {
      "lineId": "line-2",
      "productId": "product-21",
      "productNameAtPurchase": "Mouse Pad",
      "priceAtPurchase": 150000,
      "quantity": 1
    }
  ],
  "totalVnd": 1050000
}
~~~

**Read Q1:** typically retrieves full order details in a single document read.

**Write W1:** writes order and items in one document, leveraging document-level atomicity where guaranteed by the DBMS. Payment or inventory holds in other documents/services **do not automatically become atomic**.

**Storage:** item data sits inside the parent document, with slight nested-structure overhead. Because product names/prices are snapshots, this duplication is **intentional** to preserve transaction history, not synced from the live catalog.

**Complexity:** the application must cap item counts, monitor document size, and handle concurrent edits on one order. If items grow unboundedly, full embedding breaks down.

Note: MongoDB caps BSON documents at 16 MiB. Other document DBMSs have their own limits. Never pick arbitrary size thresholds without checking the product and workload.

### 5.3. Option C: source documents + dedicated read models

Option C keeps primary business records shaped for writes while maintaining **separate read tables/collections** for Q2 or reporting:

~~~text
orders                (authoritative business source)
  orderId, customerId, status, ...

orders_by_customer    (read model)
  customerId, createdAt, orderId, status, totalVnd

monthly_sales         (aggregated read model)
  tenantId, month, totalVnd, orderCount
~~~

Example:

~~~json
{
  "_id": "customer-42#20261114T081527Z#order-1001",
  "customerId": "customer-42",
  "orderId": "order-1001",
  "createdAt": "2026-11-14T08:15:27Z",
  "status": "PAID",
  "totalVnd": 1050000
}
~~~

**Read Q2:** reads just the matching customer and time slice in the read model if keys/indexes are designed properly.

**Write W1/W2:** every change updates both source and read model, synchronously or via async events.

**Storage:** duplicates selected fields plus read-model indexes.

**Complexity:** must define the **source of truth**, handling late data, duplicate events, dropped events, backfills/rebuilds, schema versioning, drift alerts, and recovery procedures.

Read models are not always needed. If an index on the source dataset already meets Q2's SLO, adding a synced collection adds cost with little gain.

---

## 6. Build a trade-off matrix, don't just pick a winner

A trade-off matrix must evaluate every option against **the exact same workload and constraints**.

| Criterion | A — Reference | B — Embed | C — Dedicated read model |
|---|---|---|---|
| Q1: order details | May need reading/joining order + items | Usually one document read | Depends on source design; read model doesn't necessarily help Q1 |
| Q2: order list | Needs index/table by customer and time | Needs index, possibly field projection | Can optimize dedicated keys/indexes for Q2 |
| W1: create order | Multiple documents; coordinate if atomic needed | Single document for order + items | Write source plus update projection |
| W2: update status | Write order | Write order | Write source and resync projection |
| Document size | Order and lines split | Order grows with item count | Depends on source; read model usually small |
| Total storage | Linking index between collections | Potentially lower without extra views, items still stored | Higher due to duplicated fields and indexes |
| Order + item consistency | Needs cross-document transaction evaluation | Covered by document atomicity | Source consistent; projection may lag |
| When product price changes | Keeps historical snapshot, no old-order updates | Keeps historical snapshot, no old-order updates | Does not resync historical snapshots |
| Operational complexity | Joins / coordinated writes, indexes | Document limits, concurrency | Pipelines, retries, backfills, lag monitoring |
| Notable weakness | Multiple ops for Q1 | Large documents if items grow excessively | Lagging data and duplicated info across stores |

**You cannot declare C "best" merely because Q2 is faster.** If Q2 is rarely used or demands absolute freshness, pipeline and sync costs can outweigh read gains.

### 6.1. Tabulate by workload instead of a single "performance" column

One option might:

- Cut Q1 p95 from 100 ms to 40 ms.
- Raise W2 p99 from 25 ms to 70 ms.
- Grow storage by 45% due to indexes/read models.
- Require an extra event pipeline with 2-second p99 sync lag.

These are **hypothetical numbers**. Without measured figures and acceptance thresholds, trade-off analysis stays purely subjective.

### 6.2. Separate measurements from expectations

In a decision doc, pair each claim with its evidence level:

| Statement | Evidence type | Confidence |
|---|---|---|
| "Q1 reads only one document" | Inferred from embedding model; verify in code | High for logical request count |
| "Q1 p95 will stay under 50 ms" | Unbenchmarked prediction | Low |
| "Index adds 18 GB at 20M orders" | Measured in 5M-order test env, interpolated | Medium; check growth curve |
| "Read model lags at most 2 seconds" | Measured p99 during normal hours only | Insufficient to claim upper bound |
| "Zero bad records after retries" | Fault injection, reconciliation, unique constraints | Valid within tested scenarios only |

Label **"assumed"**, **"estimated"**, and **"observed"** clearly. That prevents forecasts from morphing into false engineering promises.

---

## 7. Simple quantitative cost model

You do not need a complete financial model to start. Use a conceptual formula:

\[
C_{\text{total}}
= N_r C_r
+ N_w C_w
+ C_{\text{storage}}
+ C_{\text{operations}}
+ C_{\text{risk}}.
\]

Where:

- \(N_r\): read operations over a period.
- \(C_r\): average cost per read in that workload class.
- \(N_w\): write operations over that period.
- \(C_w\): average cost per write.
- \(C_{\text{storage}}\): data, indexes, replicas, backups, and retention cost.
- \(C_{\text{operations}}\): operations, monitoring, migrations, and engineering effort.
- \(C_{\text{risk}}\): estimated impact of incidents, inconsistency, or SLO breaches.

This formula is a **thinking framework**, not a billing formula for any cloud DBMS. Some costs may already be bundled into read/write pricing, so never double-count when budgeting real money.

### 7.1. Counting read/write operations

Suppose daily volume is:

~~~text
2,000,000 order-detail views (Q1)
  300,000 order creations (W1)
  100,000 status updates (W2)
~~~

One detail-read approach may average two DB requests, while embedding needs one. Holding assumptions fixed with no caching:

~~~text
Reference:  2,000,000 × 2 = 4,000,000 read requests/day
Embed:      2,000,000 × 1 = 2,000,000 read requests/day
Difference:                 2,000,000 requests/day
~~~

This is only a **logical request count estimate**; it does not mean I/O or billing drops by exactly 50%. One request may return larger documents; aggregations can replace multiple round-trips; caches and indexes alter costs too.

If adding a read model causes every W1 and W2 to trigger one sync update:

~~~text
300,000 + 100,000 = 400,000 projection updates/day
~~~

This figure excludes retries, indexes, replication, or schema-migration rewrites. It quantifies **sync burden**, without by itself proving whether throughput suffices.

### 7.2. Calculating extra storage from copies

Suppose a read model stores an extra **500 bytes/order** on average across 20 million orders:

~~~text
20,000,000 × 500 bytes = 10,000,000,000 bytes
                       ≈ 10 GB raw logical data
~~~

With three logical replicas holding the same copy, duplicated data alone takes roughly **30 GB** before indexes, compression, metadata, backups, and other factors.

Watch units carefully: decimal GB differs from binary GiB. Cost docs should specify exact units and measurement methods.

### 7.3. Never add p95 latencies like averages

If an API makes two sequential calls with p95 of 40 ms and 30 ms respectively, **you cannot claim API p95 is 70 ms** by simple addition. Tail latency depends on distributions, correlation, parallelism, network, and app processing.

Therefore, cost models give preliminary comparisons, while **p95/p99 latency must be measured end-to-end** under representative load and skew.

---

## 8. Trade-off 1: indexes speed up reads while raising write and storage costs

Suppose MongoDB collection `orders` runs:

~~~javascript
db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    status: "PAID"
  },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

A compound index serving this query:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

Equality fields first, sort fields after is a useful layout for this query. Yet it does not automatically serve every variant—listing all statuses of a customer sorted by time may need a different index.

### 8.1. Documenting index trade-offs

| Axis | Expected impact |
|---|---|
| Reads | Fewer scans if planner uses index; may avoid separate sort stage |
| Writes | Inserts/deletes/updates to indexed fields increase index maintenance work |
| Storage | Extra index entries and metadata; extra headroom needed for rebuilds |
| Complexity | Must monitor index usage, builds/migrations, filter-combination limits |
| Correctness | Indexes speed up queries; they never replace authorization or status checks |

Example ADR note:

> Keep the compound index on `(tenantId, customerId, status, createdAt, _id)` because status-filtered Q2 accounts for 60% of list queries. Expected to improve p95; will measure `keysExamined`, `docsExamined`, index size, and insert/update latency at peak load. Revisit removing or replacing the index if Q2 drops below 5% of traffic for three months or index cost exceeds the agreed budget.

Percentages here illustrate how to state **measurable verification criteria**, not universal thresholds.

### 8.2. Measuring via query plans

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Record during experiments:

- Index keys examined.
- Actual documents read.
- Whether an in-memory sort stage appears.
- Query p95/p99 under realistic load.
- How much index size grows.
- Impact on new inserts and `status` transitions.

Exact execution-plan field names depend on version. Never look at a query with `LIMIT 20` and assume the engine reads only 20 items.

---

## 9. Trade-off 2: embedding vs. referencing

### 9.1. When embedding usually pays off

Embedding fits if child data:

- Shares the parent document's lifecycle.
- Is usually read alongside the parent.
- Has bounded count and byte size.
- Is rarely updated independently by multiple actors.
- Benefits from single-document atomic writes.

For example, shipping address **at order placement time** and line items of small retail orders are typical embedding candidates.

### 9.2. When referencing usually pays off

Referencing fits if child data:

- Has an independent lifecycle or is shared across many parents.
- Grows unboundedly in count.
- Is paginated or queried independently.
- Sees frequent writes or has different retention from the parent.
- Needs independent authorization, indexes, or scaling.

For example, millions of comments on a post should never all live inside the post document; split comments out and keep only a small bounded preview if needed.

### 9.3. Explicitly state what kind of "duplicate data" it is

Two easily confused cases:

1. **Historical snapshot:** product name and price embedded in an order, **never edited when the catalog updates**. This is a copy with fixed historical meaning.
2. **Current-state projection:** product name copied into a list feed for fast reads, **requiring sync when the catalog renames**. This is a copy incurring consistency-maintenance cost.

Although both are denormalization, their write and complexity trade-offs differ completely. Decisions must document **which copies are immutable, which must update, and where the source of truth lives**.

---

## 10. Trade-off 3: multiple query-oriented read tables

In wide-column stores like Cassandra, key design ties tightly to queries. Example customer-orders table:

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id text,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

Querying one customer's list in a month:

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE customer_id = 'customer-42'
  AND order_month = '2026-11'
LIMIT 20;
~~~

A second table can be designed for "PAID orders in a month":

~~~sql
CREATE TABLE orders_by_customer_status_month (
    customer_id text,
    status text,
    order_month text,
    created_at timestamp,
    order_id uuid,
    total_vnd bigint,
    PRIMARY KEY (
        (customer_id, status, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This lets queries with different filter shapes hit matching partition keys. However, updating `status` may require **deleting the row from the old status group and writing to the new group**; that cannot be assumed atomic across all tables automatically.

### 10.1. Concrete trade-offs

| Axis | One table by customer | Two tables (by customer and by status) |
|---|---|---|
| Read history across all statuses | Natural within a month | Still uses first table |
| Read newest PAID orders | May need extra filtering or different layout | Queries the exact PAID group |
| Write order | One primary write path | Must maintain at least two read tables if both need updates |
| Status change | Single update per design | May require moving rows across old and new partitions |
| Storage | Fewer copies | More data/indexes and matching replicas |
| Complexity | Status read path may struggle | Harder sync, reconciliation, migrations, and recovery |

**Decision statement to record:** "We accept extra W2 write cost and storage to keep status-filtered Q2 within SLO, and accept at most X seconds of read-model lag."

### 10.2. Adding buckets is not free

If a customer places too many orders per month, you can split by day or add buckets. Yet "20 newest orders across the whole month" must then read multiple partitions and merge results.

Record the trade-off:

- **Write benefit:** shrinks per-partition size/load.
- **Read cost:** fan-out and merging, multiple cursors or paging states.
- **Storage cost:** extra metadata across many small partitions.
- **Complexity:** bucket routing must stay deterministic; changing bucket counts later needs a migration plan.

---

## 11. Trade-off 4: caching and speed vs. freshness

A cache can cut DBMS reads for Q3 (product info) when many users view the same product. Yet caching raises questions:

- Which fields are cached: price, title, stock, or description?
- What is the TTL per key?
- When the source updates, how are cache entries invalidated?
- Is displaying stale data for a few seconds acceptable?
- If the cache fails or flushes all at once, can the DBMS survive the read stampede?
- Do hot keys need cache-stampede protection?

### 11.1. Classify data by staleness tolerance

| Data | Staleness acceptable? | Considerations |
|---|---|---|
| Product description | Seconds/minutes depending on product | TTL caching relatively straightforward |
| Display price | Depends on business and disclosure rules | Needs refresh/verification policy at checkout |
| Sellable stock | Never trust stale values to oversell | Needs authoritative transactional verification |
| Display profile | Short-term acceptable | Needs invalidation on updates |
| Access permissions | Never rely on stale caches if granting unauthorized access | Enforce strict security and freshness rules |

Caching is part of **query design**, not merely an add-on optimization. If caching is used, the ADR must state **which fields may go stale, the contractual staleness bound, and fallback behavior when the cache is untrusted**.

### 11.2. Read-through and invalidation flow

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Cache as Cache
    participant DB as Source DB
    App->>Cache: Read product-8
    alt Cache hit
        Cache-->>App: Cached value
    else Cache miss
        App->>DB: Read product-8
        DB-->>App: Current value
        App->>Cache: Write cache with TTL
        App-->>App: Use value from DB
    end
~~~

The diagram shows only the read path. The write/invalidation path must be designed separately; caching once and forgetting invalidation leaves copies permanently out of sync with the source.

---

## 12. Complexity must be documented as failure scenarios

Writing "complexity +3 points" does not help an on-call engineer. Spell out concrete failure modes:

### 12.1. Two-target write: one succeeds, one fails

Suppose writing the order succeeds, yet updating `orders_by_customer` fails.

**Synchronous direct option:** may require transactions where supported by the DBMS within needed scope, or explicit retry/compensation. Never assume two writes across two systems are automatically atomic.

**Asynchronous option:** write source and outbox inside a suitable transaction, then workers publish events to update read models. Consumers must be **idempotent**, handle retries, detect failures, and support rebuilds/backfills.

### 12.2. Redelivered events

An `OrderPaid` event may be processed twice due to retries or at-least-once delivery. Updating a read model by **incrementing revenue** twice corrupts totals.

Specify:

- Event ID or version used for deduplication.
- How newer updates are distinguished from older ones.
- When an event is missed, how the pipeline detects and repairs it.
- On rebuild, which source computes authoritative state.
- Reconciliation processes for totals or row counts.

**At-least-once delivery** does not automatically yield *exactly-once business effects*. That is complexity cost that must be documented whenever choosing event-driven architectures.

### 12.3. Reading before the projection updates

If an API reads the read model right after creating an order, the new order may not appear yet. Choose a contract:

- **Read-your-writes** by reading the source after writes or coordinating client state.
- Return a "processing" state and wait for the projection within a fixed budget.
- Allow bounded eventual consistency clearly reflected in the UX.

This choice shapes both application code and user expectations. Never just write "eventually consistent" and ignore lag duration and UI behavior.

### 12.4. Migrations when keys or indexes change

If the current partition key stops fitting, you usually must:

1. Create a new table/index.
2. Backfill historical data.
3. Sync live changes occurring during cutover.
4. Reconcile completeness and data versions.
5. Switch read traffic.
6. Retire old paths once safety criteria pass.

Migration cost must enter complexity calculations **at decision time**, not only after the system hits a wall.

---

## 13. Writing an Architecture Decision Record (ADR)

An **Architecture Decision Record (ADR)** is a concise document with enough context for others to understand an architectural choice. The goal is not writing a massive essay, but preserving verifiable facts and enabling informed re-evaluation when assumptions shift.

A NoSQL ADR should contain:

1. **Title, ID, date, owner, and status**: proposed, accepted, superseded, or deprecated.
2. **Context:** current problem, data, query patterns, scale, and constraints.
3. **Goals and decision criteria:** SLOs, correctness, cost, storage bounds, and operational team.
4. **Options considered:** including the status quo and at least one serious alternative.
5. **Evidence:** benchmarks, `explain` output, index sizes, cost estimates, test dates, test configs.
6. **Read/write/storage/complexity trade-offs:** direction and magnitude of impact.
7. **Decision and rationale:** chosen option and accepted downsides.
8. **Consequences:** follow-up work, consistency guarantees, monitoring, and recovery plans.
9. **Revisit triggers:** thresholds/signals that invalidate the decision.
10. **Links to implementation docs or issues** where available; never put secrets, passwords, or sensitive data into ADRs.

### 13.1. A ready-to-use ADR template

~~~markdown
# ADR-027: Order Read Structure by Customer

- Date: 2026-11-14
- Status: Accepted
- Owner: Orders Team
- Scope: Order list API
- Supersedes: None
- Review Date: 2027-02-14

## Context

Q1: GET /orders/{id}
Q2: GET /customers/{id}/orders?status=PAID&limit=20
W1: Create order
W2: Update order status

Scale: 20M orders, growing 300k orders/day (assumed).
SLO: Q2 p95 < 120 ms at design load.
Authoritative payment status errors are unacceptable.

## Options

A. Single source collection + compound index.
B. Source collection + read model by customer/status.
C. Table by customer/status in a wide-column DB.

## Trade-offs

| Criterion | A | B | C |
|---|---|---|---|
| Q2 reads | ... | ... | ... |
| W2 writes | ... | ... | ... |
| Storage | ... | ... | ... |
| Consistency | ... | ... | ... |
| Operations | ... | ... | ... |

## Evidence

- Dataset: version, record count, tenant & status distribution.
- Config: DBMS, version, node count, replicas, indexes.
- Load: QPS, read/write ratio, warm-up duration.
- Results: p50/p95/p99, keys/docs examined, throughput.
- Cost: data/index size, write cost, estimated monthly cost.

## Decision

Choose A at this stage because ... (cite metrics).
Accept ... (downsides).
Reject B because ...
Reject C because ...

## Consequences and Risks

- New indexes to build.
- Migration/rollback and monitoring.
- Status update paths.
- Large-tenant risk as record counts grow.

## Revisit If

- Q2 p95 > 120 ms over a defined window,
- index size exceeds budget,
- status-filtered queries dominate load,
- large tenants cause hotspots,
- or API consistency requirements change.
~~~

The template is a **fill-in skeleton**; never leave ellipsis placeholders in published ADRs. The "Decision" section must give enough reasoning and evidence for others to see why rejected options lost.

### 13.2. What do ADR statuses mean?

- **Proposed:** under review; metrics and options may change.
- **Accepted:** chosen, has an owner and matching implementation.
- **Superseded:** replaced by a newer decision; history preserved.
- **Deprecated / Rejected:** no longer recommended or ruled out with reasons.

Never delete old ADRs when strategies change. Preserving history avoids rehashing settled debates or forgetting constraints that made past choices sensible at the time.

---

## 14. Complete ADR example with hypothetical empirical data

Suppose the Orders team has a source collection and considers a separate read model because status-filtered Q2 is slow.

### 14.1. Test context

Numbers below are **purely hypothetical to illustrate documenting decisions**:

~~~text
Test dataset:      5,000,000 orders
Distribution:      5% of customers drive 45% of queries
PAID status:       65% of total orders
Read/write mix:    80% / 20%
Replicas:          fixed config across runs
Q2 query:          customerId + status + createdAt DESC
Q2 SLO:            p95 < 120 ms
Financial rule:    source order status is authoritative
~~~

Options:

- **A:** source collection with compound index optimizing Q2.
- **B:** source + event-updated read model, tolerating lag.
- **C:** no extra index; app fetches customer list and filters/sorts in memory.

### 14.2. Illustrative results table

| Metric | A — Compound index | B — Read model | C — Post-read filter |
|---|---:|---:|---:|
| Q2 p95 | 55 ms | 30 ms | 310 ms |
| Q2 p99 | 95 ms | 65 ms | 780 ms |
| W2 p95 | 42 ms | 48 ms at source, excluding projection sync | 31 ms |
| Additional storage | 12 GB index | 26 GB data + index | 0 GB in target scope |
| Projection p99 lag | No separate read model | 1.8 seconds | No separate read model |
| Extra sync paths | None | Consumers, retries, backfills, reconciliation | None |
| Meets Q2 SLO | Yes under test conditions | Yes | No |

*Note on W2:* 48 ms in Option B measures acknowledgement at **the source**, not when the update appears in the read model. Never compare it as if B synced instantaneously.

### 14.3. Illustrative decision

**Choose A — compound index**, because:

- Q2 p95 of 55 ms beats the 120 ms SLO with headroom under test conditions.
- Q2 p99 of 95 ms shows tail latency remains acceptable within test budgets.
- Extra 12 GB index storage is less than Option B's 26 GB.
- Avoids operating consumers/backfills and avoids multi-second projection lag.
- Option C fails the SLO and is rejected despite faster single-order writes.

**Accepted downside:** maintaining the extra index increases write cost vs. C, requiring monitoring as data grows. If traffic surges or query shapes expand, Option B can be revisited later.

### 14.4. Revisit triggers

The ADR states:

- If Q2 p95 exceeds 100 ms continuously under normal load for a defined window, investigate before hitting the 120 ms SLO.
- If timeout rates or p99 jump noticeably for huge customers, inspect distribution and indexes.
- If multi-attribute reporting causes uncontrolled index sprawl, evaluate a dedicated read model / analytics store.
- If index write cost becomes the primary bottleneck, re-benchmark A vs. B.
- If tolerance for stale data changes, re-evaluate consistency trade-offs before shifting architecture.

This documents a decision **with living bounds and triggers**, rather than declaring "A is always better than B".

---

## 15. How to measure so evidence holds value?

A benchmark omitting configuration and workload skew is unreproducible. Compare options under **matching, comparable conditions**.

### 15.1. Representative dataset

Include:

- Scale near production forecasts, or multiple sizes for interpolation.
- Skewed tenant/customer distributions, including massive outlier customers.
- Realistic status ratios, old/new records, and optional fields.
- Varied document sizes, not only uniform tiny documents.
- Identical network latency and replica configs across compared options.
- Repeatable datasets across runs via deterministic seeds or snapshots.

Never test on 1,000 tiny documents and conclude an index stays fast at 100 million documents.

### 15.2. Realistic load profile

Example scenario:

~~~text
Phase 1: Light warm-up load.
Phase 2: Sustained average load.
Phase 3: Peak load with exact Q1/Q2/Q3/W1/W2 mix.
Phase 4: Skewed load: one tenant drives 40% of requests.
Phase 5: Continuous status transitions simulated.
Phase 6: Mixed load during index rebuild or backfill.
~~~

If caching is active, state warm vs. cold cache and how caches reset between runs. Also separate **DB latency** from **end-to-end API latency**; a fast DBMS query can still yield a slow API due to serialization, network, or fan-out.

### 15.3. Metrics to collect

| Goal | Metric | Interpretation |
|---|---|---|
| Fast reads | p50/p95/p99, errors, timeouts | Is tail latency within budget? |
| Efficient reads | index keys/docs examined, rows/partitions touched | Are we scanning far more than returned? |
| Write resilience | throughput, p95/p99 writes, conflicts/retries | Do extra indexes/views choke writes? |
| Sustainable storage | data/index bytes, replicas, backups, daily growth | What are monthly costs and remaining headroom? |
| Read-model consistency | lag p50/p95/p99, backlog, stale records | Does lag match the read contract? |
| Operations | rebuild duration, repair, recovery, failures | Can failures recover within RTO/RPO? |
| Change complexity | component/pipeline count, release/migration time | How many systems do schema changes touch? |

**Never let one metric represent everything.** Option B may have great Q2 p95 yet high read-model p99 lag; users who just placed an order might not see it immediately.

### 15.4. Do not confound measurement order

When building new indexes, caches and compaction temporarily shift performance. Testing A on a warm cache and B on a cold cache biases results. Define a repeatable protocol, run controlled repetitions, and save raw telemetry for later analysis.

---

## 16. Complexity through a long-term cost lens

### 16.1. Day-1 cost differs from year-3 cost

A design cheap on day one can grow expensive later:

- Tables without time buckets start easy, yet partitions grow unboundedly.
- A collection with a dozen indexes ships features fast, yet inserts slow down and migrations tangle.
- Dedicated read models per screen simplify single APIs, yet spawn dozens of hard-to-reconcile pipelines.
- Embedding every child item reads easily in year one, yet breaks when counts grow 100×.

ADRs need a **time horizon**: is the decision targeting three months, one year, or multi-year scale, and what are expected growth and migration timelines?

### 16.2. Evaluating vendor lock-in risk

Using specialized features like proprietary secondary indexes, multi-document transactions, materialized views, streams, or custom query languages can raise future DBMS migration effort.

You do not need to avoid every specialized feature, yet document:

- Can data be exported/imported cleanly?
- Do queries and schemas rely on vendor-exclusive features?
- If migration is needed, how many query paths must be rewritten?
- How do config constraints, quotas, and cloud pricing changes affect cost?

This is the **future optionality cost**, part of complexity and risk.

### 16.3. Avoid local optimizations that harm the whole system

An index speeding up one minor API while slowing order writes can hurt more users than it helps.

Similarly, product caching cuts DB reads, yet buggy cache invalidation showing stale prices causes severe business incidents.

Decisions must weigh **entire business flows**, not microbenchmarks of one isolated query.

---

## 17. Weighted decision matrices: how to use them properly?

Teams may score options to compare them, yet scores are only conversation aids.

Example hypothetical weights:

| Criterion | Weight |
|---|---:|
| Q2 read performance | 35% |
| W1/W2 write cost | 25% |
| Storage cost | 15% |
| Operational complexity | 25% |

Scoring from 1 (poor) to 5 (good) using **pre-declared scoring rubrics**:

| Option | Read | Write | Storage | Operations |
|---|---:|---:|---:|---:|
| A: source index | 4 | 3 | 4 | 4 |
| B: read model | 5 | 2 | 2 | 2 |
| C: app-side filter | 1 | 5 | 5 | 4 |

Formula:

\[
S = 0.35R + 0.25W + 0.15S_t + 0.25C.
\]

Where \(R\) is read score, \(W\) is write score, \(S_t\) is storage score, and \(C\) is complexity score.

With illustrative scores:

~~~text
A = 0.35×4 + 0.25×3 + 0.15×4 + 0.25×4 = 3.75
B = 0.35×5 + 0.25×2 + 0.15×2 + 0.25×2 = 3.05
C = 0.35×1 + 0.25×5 + 0.15×5 + 0.25×4 = 3.35
~~~

Option A scores highest under these assumptions. **Yet if C violates mandatory SLOs it must be disqualified first**—never leave C as a valid candidate merely because its weighted sum looks decent.

### 17.1. Limitations of scoring matrices

- Weights are subjective team choices.
- 1–5 scales can mask huge real-world gaps like 80 ms vs. 800 ms.
- Two options with identical totals may carry completely different risk profiles.
- Hard constraints like correctness, security, or legal compliance cannot be averaged away.
- Correlated criteria risk double-counting the same advantage.

Thus **weighted matrices are supplemental**, never replacing benchmarks, consistency contracts, and qualitative reasoning.

### 17.2. Sensitivity checks on decisions

Try shifting read weight from 35% to 50% while lowering others proportionally. If the winner flips over a few weight points, the decision is fragile and business priorities need deeper alignment.

Similarly, if data growth jumps 10× or the read/write ratio flips from 80/20 to 20/80, check whether measurements and conclusions still hold.

ADRs should note **which assumptions carry the highest sensitivity**—those are the metrics to watch most closely.

---

## 18. Revisit triggers

A well-documented decision tells successors **when it expires**.

Examples:

| Signal | Illustrative threshold | Action |
|---|---|---|
| Q2 reads slow down | p95 > 100 ms sustained over window | Investigate indexes, skew, and capacity before breaching SLO |
| Write path degraded | W2 p99 rises > 30% after adding index | Reweigh read gain vs. write cost; consider alternate indexes |
| Index bloat | Total indexes exceed storage budget | Audit unused indexes, retention, and alternative models |
| Read-model lag | Lag p99 exceeds contractual 3 seconds | Inspect consumers/backlog/retries; consider read-path fallback |
| Partition explosion | Partitions/request climb with bucket count | Redesign bucketing and pagination |
| Product requirements shift | API adds several new filter fields | Update access-pattern table and compare options |
| Consistency requirements tighten | "Read-your-writes" becomes mandatory | Revisit async sync vs. authoritative reads |
| Infrastructure shifts | Nodes, replicas, pricing, or DBMS version change | Re-measure rather than trusting stale benchmarks |

Thresholds above are **examples**. In production, anchor them to real SLOs, capacity plans, budgets, and team response times.

### 18.1. Ownership and review cadence

Every ADR needs an owner/team and review schedule. Without an owner, a metric can breach thresholds for months before anyone realizes the design needs revisiting.

### 18.2. Record changes based on new evidence

When a decision changes, write a new ADR with rationale and mark the old ADR **superseded**. Never silently overwrite historical decision text and erase context.

---

## 19. Short trade-off log template per query

Not every index tweak warrants a full ADR. For small changes, keep a concise log entry near architectural docs.

| Field | Example content |
|---|---|
| **Decision ID** | DM-2026-014 |
| **Date / Owner** | 2026-11-14 / Orders Team |
| **Related query** | Q2: Customer's 20 newest PAID orders |
| **Proposed change** | Add index `(tenantId, customerId, status, createdAt DESC, _id DESC)` |
| **Expected read gain** | Cuts scans and avoids large in-memory sorts |
| **Expected write cost** | Inserts, deletes, and status updates maintain index |
| **Expected storage cost** | Increases index size; measure bytes |
| **Complexity** | Track index usage, plan build and rollback |
| **Baseline metrics** | Q2 p95, docs examined, W2 p99, index bytes |
| **Success criteria** | Q2 p95 under SLO, W2 within budget |
| **Risks** | Large customers, skewed data, queries omitting status filter |
| **Rollback** | Plan to drop index once confirmed no queries rely on it |
| **Review date** | Post-rollout and agreed periodic check |

Short entries still state **benefits, costs, evidence, and feedback criteria** clearly—no need to stuff every buzzword into minor decisions.

---

## 20. Common mistakes when documenting trade-offs

| Mistake | Why it is dangerous | Better practice |
|---|---|---|
| "NoSQL is faster than SQL" | Conclusion detached from query/workload | Record query, index, dataset, version, and measurements |
| Comparing read latency only | Ignores write, index, and sync costs | Measure W1/W2, storage, and operations too |
| Using average data sizes | Hides hot tenants or giant documents | Document distributions and extreme outliers |
| Writing "fast reads / slow writes" | No threshold for acceptability | State p95/p99, throughput, and SLOs |
| Treating data copies as free | Forgets write amplification, lag, reconciliation | List every update path and source of truth |
| Omitting consistency guarantees | Causes business bugs on stale views | Document staleness budgets, fallbacks, idempotency |
| Not listing rejected options | Future teams repeat settled debates | Record specific reasons and evidence |
| Mixing measurements with guesses | Forecasts get mistaken for facts | Tag observed / estimated / assumed explicitly |
| Benchmarking on tiny data | Fails to represent production workloads | Test multiple scales, skew, and mixed traffic |
| Estimating storage from JSON size alone | Ignores replicas, indexes, backups, compaction | Budget full product-level storage footprint |
| Scoring without hard constraints | Broken options can "win" on points | Filter invariants/security before ranking |
| No owner or revisit trigger | Stale decisions linger unnoticed | Assign an owner and monitored metrics |
| Deleting old ADRs | Loses rationale history | Mark superseded and preserve history |

---

## 21. Practice exercise: designing a news feed and interaction history

A learning-focused social network has these requirements:

- **Q1:** view the 30 newest posts from followed authors, p95 under 150 ms.
- **Q2:** view all posts by one author, 20 posts per page.
- **Q3:** view one post's details and 10 newest comments.
- **W1:** an author publishes a post; may have hundreds of thousands of followers.
- **W2:** users comment; comment counts on a post can grow huge.
- **W3:** authors edit or delete posts; must satisfy data-deletion rights.
- **Retention:** posts and comments have distinct retention, deletion, and audit rules.

Three feed options:

**A — Fan-out on read:** on feed open, read posts from followed authors and merge chronologically.

**B — Fan-out on write:** when an author posts, write a feed entry into each follower's feed list.

**C — Hybrid:** use B for regular authors, and A or another path for celebrity authors with massive follower counts.

### 21.1. Build a matrix for the three options

| Criterion | A: Fan-out on read | B: Fan-out on write | C: Hybrid |
|---|---|---|---|
| Q1 read cost | Must merge many sources | User feed reads directly | Depends on celebrity count merged |
| W1 write cost | Write source post | Write post + potentially huge feed entries | Tuned per author tier |
| Storage | Fewer feed copies | Many duplicated feed entries | Intermediate, depends on celebrity share |
| Complexity | Fan-out, pagination, filtering, sorting | Queues, retries, consistency, entry cleanup | Needs two paths and merging |
| Stale data | Reads live source on query | Feed may lag / go stale | Needs unified rules |
| Extreme cases | Users following thousands of authors | Authors with millions of followers | Tiering mitigates extremes |

**No answer is universally right.** Read/write ratios, follower counts, feed lengths, deletion rules, and SLOs decide. Specifically, when a post is deleted, feed copies must be invalidated or filtered out per policy.

### 21.2. Assignment tasks

1. Put the three reads and three writes into an access-pattern table.
2. Propose filter keys and sort keys for Q1/Q2/Q3, including tie-breakers for pagination.
3. Estimate extra feed entries if an author with 200,000 followers posts 3 times/day; distinguish **logical entries** from stored bytes.
4. Show the cost when a user follows 3,000 authors under fan-out on read.
5. State the source of truth and how retried post/delete events are handled.
6. Pick an option for the initial phase and write an ADR with revisit triggers.
7. Plan benchmarks for 10× user growth and shifted read/write ratios.

### 21.3. Quantitative hints

With **200,000 followers** and **3 posts/day**, if fan-out on write inserts one entry per follower per post:

~~~text
200,000 followers × 3 posts/day
= 600,000 feed entries/day for this author alone.
~~~

That is **logical entries**, excluding physical amplification from replicas, indexes, retries, or compression. At 150 bytes per entry on average:

~~~text
600,000 × 150 bytes = 90,000,000 bytes/day
                    ≈ 90 MB/day raw entry data
~~~

Before replicas, indexes, backups, and cleanup. If a single author already creates massive copies, the architecture must explicitly handle celebrity authors via a separate path.

### 21.4. ADR hint for the exercise

For example, choosing C — Hybrid, under conditions:

- Most authors have few followers, so fan-out on write keeps Q1 cheap.
- Authors above a follower threshold use a separate path to cap write amplification.
- Explicit display-lag bounds are accepted.
- Merging two feed sources, post deletions, and duplicate events are handled cleanly.
- Track Q1 p95/p99, queue backlog, entries generated/post, feed storage, cleanup cost, and stale-recommendation rate.

In the ADR, state **the exact author classification threshold and its rationale**, rather than vaguely writing "celebrities use direct reads". Base the threshold on benchmarks and system write-throughput limits.

---

## 22. Summary

**Documenting trade-offs** is an integral part of query-driven NoSQL design, not post-launch paperwork. A useful decision record answers:

- **Which queries are optimized?** Exact filters, sorts, limits, SLOs, and frequencies.
- **How do reads change?** Request count, scanned volume, p95/p99, fan-out, and payload size.
- **What do writes pay?** Indexes, copies, transactions, retries, and write amplification.
- **How does storage grow or shrink?** Primary data, indexes, replication, backups, retention, and growth rate.
- **Where does complexity move?** Sync pipelines, source of truth, stale reads, migrations, ops, and team skills.
- **What evidence supports it?** Measurements, assumptions, estimates, test conditions, and confidence levels.
- **When do we revisit?** Degrading SLOs, shifting workloads, budget overruns, or stricter consistency needs.

When comparing options, **disqualify designs violating mandatory constraints first**, then use trade-off matrices and metrics to select the solution with sensible total cost. Keep decisions in ADRs or engineering logs with owners, test dates, rejected options, and revisit signals so successors can evolve the architecture without guessing original intent.

**Good NoSQL design is not a design with zero trade-offs; it is a design that identifies, quantifies, accepts, and monitors the exact trade-offs that serve the system's needs.**
