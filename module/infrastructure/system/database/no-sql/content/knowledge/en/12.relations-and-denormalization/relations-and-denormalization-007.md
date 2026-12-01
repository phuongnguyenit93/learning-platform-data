# Precomputed Aggregates and Updating When Source Data Changes

In NoSQL databases, a screen may need to display values **computed across many records**: a store's total order count, daily revenue, product counts per category, an author's post count, engagement counts, average review ratings, or top-selling product rankings. If every request reads all source records and recomputes from scratch, cost scales with data volume—even when the screen only needs a few numbers.

A common design approach is storing **precomputed aggregates** as separate documents, items, tables, or keys; whenever source data changes, the system updates those aggregates. For example, instead of computing revenue by scanning millions of orders on each request, the API reads a single **`daily_sales(tenant, store, day, currency)`** record holding the total amount, order count, and last-updated timestamp.

This is a form of **intentional data duplication**: the same information is represented in both the source data and the aggregated summary. It optimizes the read path, while introducing the obligation to keep both representations **accurate, sufficiently fresh, and recoverable**. In distributed NoSQL systems, the challenge is not merely issuing an increment command—it is handling **duplicate event delivery, status transitions, refunds, historical record edits, group key changes, late events, disconnects, and backfills**.

This lesson moves from design principles to concrete examples for revenue reporting, rating averages, and engines such as MongoDB, DynamoDB, Redis, and Cassandra. The goal is establishing a **data, update, and freshness contract**, not just a storage structure for totals.

## 1. What Is a Precomputed Aggregate?

Suppose an `orders` collection stores source records:

~~~json
[
  {
    "orderId": "O-101",
    "tenantId": "T1",
    "storeId": "S1",
    "status": "PAID",
    "paidAt": "2026-11-14T03:00:00Z",
    "currency": "VND",
    "paidAmountMinor": 120000
  },
  {
    "orderId": "O-102",
    "tenantId": "T1",
    "storeId": "S1",
    "status": "PAID",
    "paidAt": "2026-11-14T04:00:00Z",
    "currency": "VND",
    "paidAmountMinor": 80000
  }
]
~~~

A reporting API needs:

~~~text
GET /stores/S1/sales?date=2026-11-14

Result:
    paidOrderCount = 2
    totalPaidMinor = 200000
    currency = VND
~~~

There are two options:

**Compute on read:** each request finds all matching orders and performs `COUNT`/`SUM` or reads an appropriate index. This simplifies synchronization if querying the source directly meets contract guarantees, yet costs grow rapidly as order volumes and report frequencies scale.

**Compute on write or ahead of reads:** store a precomputed aggregate:

~~~json
{
  "_id": "T1:S1:2026-11-14:VND",
  "tenantId": "T1",
  "storeId": "S1",
  "day": "2026-11-14",
  "currency": "VND",
  "paidOrderCount": 2,
  "totalPaidMinor": 200000,
  "computedAt": "2026-11-14T04:00:01Z",
  "sourceWatermark": "..."
}
~~~

When the API serves the report, it looks up the aggregate key. Read latency becomes nearly independent of source order count, while writing **O-103** or editing **O-101** requires updating the aggregate.

### Four Easily Confused Concepts

| Concept | Essence | Key Point to Remember |
| --- | --- | --- |
| **Domain aggregate (DDD)** | A cluster of data forming an invariant boundary, such as an order and its line items | Not synonymous with a precomputed SUM/COUNT. |
| **Precomputed aggregate** | Pre-calculated SUM, COUNT, MIN/MAX, statistics, rankings, etc. | Needs an update or rebuild mechanism when sources change. |
| **Materialized view / read model** | A stored representation serving a specific query | Can be a detailed copy, index, or summary; not always a SUM/COUNT. |
| **Cache** | Data stored for fast reads, usually with TTL or invalidation policies | Does not necessarily carry durable maintenance guarantees like a persistent read model. |

A **materialized view** of active products is not automatically a **product count summary table**; and features named "materialized view" across NoSQL products can have vastly different capabilities. Describe precisely what result is stored and how it is maintained.

## 2. Query Families Where Precomputation Helps

| Query Family | Typical Output | Why Precomputing Helps |
| --- | --- | --- |
| **Counters** | Author post count, view count | Avoids counting every source record under heavy read load. |
| **Grouped totals** | Revenue by store/day/currency | Reads a few summary records instead of scanning many orders. |
| **Averages / ratings** | Average star rating and review count | Cuts cost of aggregating all reviews. |
| **Histograms** | Order counts by status, products per price band | Dashboards read fixed bucket sets. |
| **Top-K / rankings** | Top-selling products of the week | Avoids ranking millions of products per request. |
| **Windowed metrics** | Requests/min, errors/hour, daily active users | Serves monitoring or time-series analytics. |
| **Per-tenant usage** | Total storage used and item counts | Can assist quotas, though enforcing write limits needs stronger guarantees than analytics. |

Not every aggregate query should be precomputed. When datasets are small, queries are rare, filters vary arbitrarily, or the database has efficient indexes/aggregation engines, **computing on read** can be simpler and cheaper. Evaluate based on **read cost, update cost, acceptable drift, rebuildability, and operational complexity**.

## 3. First, Define the Business Formula

A seemingly simple aggregate can be wrong if its definition is ambiguous.

For instance, "revenue on Nov 14" leaves unanswered:

- Are **PAID** orders or **COMPLETED** orders counted?
- Is attribution by **`paidAt`**, `createdAt`, or delivery timestamp?
- Are partial refunds subtracted from the original day or the refund day?
- Is it gross revenue, net revenue, after-tax, or before-fees?
- Are multiple currencies kept separate, or converted using which exchange rate?
- Is the day computed in UTC, store timezone, or legal-entity timezone?
- Does a retried payment request count as one or two units?
- Can source records be corrected months later?
- Does the counter count **distinct orders**, **payments**, or **line items**?

### Example of a Verifiable Definition

~~~text
Metric: paidOrderCount
Group key: (tenantId, storeId, businessDay, currency)
Eligibility: each order in status PAID or another status
             confirmed by business rules as equivalent to PAID
Unit: count of distinct qualifying orderIds
Time bucket: businessDay derived from paidAt in the fixed
             timezone configured for the store
Freshness: read model may lag no more than the agreed threshold
Source of truth: committed payment orders/ledger
~~~

For **totalNetSales**, the formula is more complex when refunds and fees exist. You may choose to derive it from **a ledger of recorded financial events** rather than relying solely on current order status; this decision must align with business owners.

### Separate Currencies and Numeric Types

Never add 100 USD and 100 VND directly and store **total = 200**. Group keys must include **`currency`**, or converted totals must specify exchange rate, timestamp, and rounding rules.

For money, avoid arbitrary binary floating-point numbers. Use **integers in minor currency units** where appropriate, or fixed-precision decimals. Never assume every currency uses two decimal places.

## 4. Choosing Key Structures for Aggregates

Read paths must determine key structure before selecting technology.

### 4.1. Daily Store Revenue

~~~text
Key = SALES#tenantId#storeId#businessDay#currency

Value:
    paidOrderCount
    grossMinor
    refundMinor
    netMinor
    sourceVersion / sourceWatermark
    updatedAt
~~~

If the API frequently reads one store for one day, this key supports direct lookup. If the API also reads **tenant-wide daily totals**, you may need a separate aggregate group or sum across store groups. Do not create a **`SALES#ALL#DAY`** key that every transaction writes to and turns into a hot key without evaluating load and contention risks.

### 4.2. MongoDB Document

~~~json
{
  "_id": "T1:S1:2026-11-14:VND",
  "tenantId": "T1",
  "storeId": "S1",
  "businessDay": "2026-11-14",
  "currency": "VND",
  "paidOrderCount": 25,
  "grossMinor": 2500000,
  "refundMinor": 300000,
  "netMinor": 2200000,
  "updatedAt": "2026-11-14T10:00:00Z",
  "sourceWatermark": "..."
}
~~~

The aggregate must have a **unique key** across grouping dimensions. Across a large collection, add compound indexes for tenant/store/date queries matching actual workloads. Indexes add write cost; avoid indexing arbitrary combinations.

### 4.3. CQL Table in Wide-Column Stores

~~~sql
CREATE TABLE sales_by_store_day (
    tenant_id text,
    store_id text,
    business_day date,
    currency text,
    paid_order_count bigint,
    gross_minor bigint,
    refund_minor bigint,
    net_minor bigint,
    updated_at timestamp,
    PRIMARY KEY (
        (tenant_id, store_id),
        business_day,
        currency
    )
) WITH CLUSTERING ORDER BY (
    business_day DESC,
    currency ASC
);
~~~

This fits when frequently reading **many days** of a single store. However, partitioning by tenant/store can grow unboundedly over years; split further by **year** or time bucket when datasets grow large. More importantly: **plain `bigint` columns do not provide safe concurrent addition** under concurrent read–modify–write updates. Choose conditional updates, sync pipelines, or another pattern supported by your product/version.

### 4.4. DynamoDB Item and Redis Key

DynamoDB representation:

~~~text
PK = TENANT#T1#STORE#S1
SK = SALES#2026-11-14#VND

paidOrderCount = 25
grossMinor = 2500000
refundMinor = 300000
netMinor = 2200000
~~~

Redis hash representation:

~~~redis
HSET sales:T1:S1:2026-11-14:VND paidOrderCount 25 grossMinor 2500000 refundMinor 300000 netMinor 2200000
HGETALL sales:T1:S1:2026-11-14:VND
~~~

Choosing a structure is not just about fast reads. Clarify whether the aggregate is **durable business data** or a rebuildable cache, how writes deduplicate, TTLs, replication/failover, and which component owns the source of truth.

## 5. Three Ways to Maintain Aggregates

### 5.1. Compute on Read (*On-Demand Aggregation*)

~~~text
Client -> API -> read many source orders -> SUM/COUNT -> response
~~~

Pros: single data source, fewer auxiliary structures to sync. Cons: query cost grows with record counts and filter breadth; struggles under high-QPS dashboards. With efficient indexes/query engines and moderate dataset sizes, it can still be the cleanest option.

### 5.2. Synchronous Update With Source Operations

~~~text
Order Write Request
    -> Transaction:
         update Order
         update sales_daily
       COMMIT
    -> return success
~~~

Pros: if **the transaction genuinely spans both source and aggregate** under strong enough isolation, post-commit reads see consistent results within the engine's guarantees. Cons: every business write touches extra items/partitions, increasing write contention, latency, and abort rates. Across separate databases or services, local transactions cannot span both.

**Never treat "two sequential API writes" as an atomic synchronous update.** If the first succeeds and the second fails, the aggregate drifts unless a recovery mechanism exists.

### 5.3. Asynchronous Update via Events or CDC

~~~text
Order Write Request
    -> Source Order commits
    -> Outbox / CDC / change stream
    -> Consumer computes impact
    -> Update sales_daily
    -> API reads aggregate
~~~

Pros: keeps sync work off the request path, easily feeds multiple specialized read models, and supports rebuilds/replays. Cons: results **converge with lag**, requiring handling for duplicate events, out-of-order delivery, consumer crashes, backlogs, and historical backfills.

### 5.4. Periodic Batch Rebuild

~~~text
Hourly or end-of-day:
    read source data within clear scope
    -> recompute groups
    -> overwrite / swap aggregate version
~~~

Suited for reports tolerating scheduled lag, reconciliation checks, or repairing drifted aggregates. Never assume recomputing the entire system every minute is cheap; scope by day/store, use snapshots/watermarks, and handle concurrent mutations while rebuilding.

| Maintenance Method | Typical Freshness | Main Cost | Key Question to Settle |
| --- | --- | --- | --- |
| Compute on read | Follows source read consistency | Read/compute per request | Does query cost scale acceptably with data growth? |
| Synchronous transaction | Committed together within transaction scope | Extra writes, contention, latency | Does transaction/isolation cover everything needed? |
| Async CDC / events | Pipeline processing & replica lag | Pipeline, idempotency, replay | What maximum lag is acceptable? |
| Batch rebuild | Periodic | Source scans, compute, cutover | Can the business tolerate hourly/daily staleness? |

In practice, teams often combine: **incremental async updates for near-real-time views**, plus **periodic reconciliation** to verify and repair drift.

## 6. Incremental Updates: Deltas Instead of Re-Summing Everything

For additive metrics like `COUNT` or `SUM`, when a new record contributes value **c**, you can update the total via a delta:

\[
A_{\text{new}} = A_{\text{old}} + \Delta
\]

For example, a new paid order for 120,000 (in minor units):

~~~text
Before:
    totalPaid = 200000
    paidOrderCount = 2

New contribution:
    amount = 120000
    count = 1

After:
    totalPaid = 320000
    paidOrderCount = 3
~~~

However, blindly adding **+1, +amount** is only right if each business event contributes strictly once and is never edited or reversed.

### 6.1. Defining Contribution per Source Record

A general approach defines a function **`C(r)`** representing source record `r`'s contribution to each group:

~~~text
C(order):
    If order is unpaid:
        paidOrderCount = 0
        paidAmount = 0

    If order is paid:
        paidOrderCount = 1
        paidAmount = recorded paid amount

    If order is fully refunded:
        contribution changes per chosen reporting policy
~~~

For a transition from old state to new state, the exact delta is:

\[
\Delta = C(r_{\text{new}}) - C(r_{\text{old}})
\]

Examples:

| Order Change | Prior Contribution | New Contribution | Delta to Apply |
| --- | --- | --- | --- |
| PENDING → PAID 120,000 | count 0, amount 0 | count 1, amount 120,000 | count +1, amount +120,000 |
| PAID 120,000 → PAID 130,000 | count 1, amount 120,000 | count 1, amount 130,000 | count 0, amount +10,000 |
| PAID → CANCELLED with full refund | Per prior policy | Per new policy | Possibly count -1, amount -120,000 if metric is net eligible paid orders |
| Business date changed | Day A group | Day B group | Subtract from A, add to B |
| Store reassigned | Store X group | Store Y group | Subtract from X, add to Y |

Note: real financial policies often separate **gross sales** and **refunds** into distinct ledger events rather than retroactively altering the original day's revenue. This table illustrates **how to compute deltas when metrics track current state**, not an enforced accounting standard.

### 6.2. When the Group Key Changes

Suppose an order belonged to the 13th and is later corrected to the 14th. **You cannot just add to the new day.**

~~~text
Old group: (T1, S1, 2026-11-13, VND)
New group: (T1, S1, 2026-11-14, VND)

Logical steps:
    old group -= old contribution
    new group += new contribution
~~~

If both groups sit in different partitions or services without a shared transaction, a window exists where the two groups do not yet balance. Use a transaction with sufficient scope or a versioned workflow supporting retries/reconciliation. Never assume deltas across two distinct keys are globally atomic.

### 6.3. Not Every Aggregate Function Has a Simple Delta

| Function | Adding a Record | Editing / Deleting a Record |
| --- | --- | --- |
| COUNT | Can +1 | Can -1 if prior contribution is known |
| SUM | Can +amount | Old/new delta if both are known |
| AVG | Store **sum + count**, divide on read | Update both sum and count via old/new contributions |
| MIN / MAX | Compare and update min/max | Deleting current min/max may require lookup or recomputation |
| DISTINCT COUNT | Cannot blindly +1 if values repeat | Needs ID set/reference counts or approximate sketch |
| MEDIAN / PERCENTILE | No simple scalar delta | Needs specialized structures, sketches, or recomputation |
| TOP-K | Update candidate rankings | When an item drops out of top-K, need next candidate |
| APPROXIMATE UNIQUE | Sketches like HyperLogLog fit some cases | Deletions/edits are hard to invert directly; may require rebuild |

Choose an **internal representation** aligned with upcoming updates, not just display output. For **`averageRating`**, store both **`ratingSum`** and **`ratingCount`**; storing only the average makes edits or deletions complex and error-prone.

## 7. Example: Average Product Rating

Suppose product `P-100` has three reviews rated 5, 4, 3.

~~~text
ratingCount = 3
ratingSum   = 12
ratingAvg   = ratingSum / ratingCount = 4.0
~~~

A new 5-star review arrives:

~~~text
ratingCount += 1
ratingSum   += 5
ratingAvg    = 17 / 4 = 4.25
~~~

If user U changes their review from 5 to 2, the delta is **not +2**—it is:

~~~text
ratingCount += 0
ratingSum   += (2 - 5) = -3
~~~

If a valid review is deleted:

~~~text
ratingCount -= 1
ratingSum   -= oldRating
~~~

### Duplicate Review Problem

If business rules specify "at most one review per user per product", aggregation must be keyed on **reviews uniquely identified by `(productId, userId)`** or a properly constrained `reviewId`.

If a consumer receives a review-created event twice, adding +5 twice yields a **wrong `ratingSum` even if each +5 was atomic**. To update accurately, track the review's prior contribution/state and guard delta application by version/event ID.

### Read and Write Paths

~~~text
Source:
    reviews(productId, userId, rating, version)

Aggregate:
    product_rating(productId):
        ratingCount
        ratingSum
        updatedAt
        sourceWatermark

Read path:
    GET product_rating
    -> ratingAvg = ratingSum / ratingCount
~~~

Storing `ratingAvg` explicitly is unnecessary when sum and count exist; persisting a derived average adds risk of drift during partial updates. If caching the average for fast queries, define where and when it is computed.

## 8. The Biggest Challenge: Duplicate Events and Ambiguous Write Outcomes

An **at-least-once delivery** pipeline can deliver the same event multiple times:

~~~text
Order O-101 transitions to PAID.
Event E-101 is emitted.

Consumer:
    +1 paidOrderCount
    +120000 totalPaid
    [crashes before ACKing event]

Broker:
    redelivers E-101

Consumer:
    +1 paidOrderCount
    +120000 totalPaid a second time
~~~

Each increment may be **atomic on one key**, yet the resulting total is still wrong.

### 8.1. Why Separate Processed Markers Still Have Gaps

Unsafe pattern:

~~~text
IF eventId not in processedEvents:
    INCREMENT dailySales
    INSERT processedEvents(eventId)
~~~

Two consumers can both see the event as unprocessed. Even with one consumer, it can crash **after incrementing, before inserting `processedEvents`**, causing a retry to add again.

Reversing the order is also unsafe:

~~~text
INSERT processedEvents(eventId)
INCREMENT dailySales
~~~

Crashing after writing `processedEvents` marks the event done before updating the total. A retry skips the event and **loses the contribution**.

**You need atomicity between recording processed status and applying the effect**, or a design guaranteeing missing work can be accurately detected and recovered.

### 8.2. Deduplication Strategies

**Strategy A — Transaction spanning the aggregate and dedup record.**

~~~text
TRANSACTION:
    if eventId already exists in processedEvents:
        skip or return already-processed result
    else:
        update aggregate
        insert processedEvents(eventId)
COMMIT
~~~

Valid only if the transaction has sufficient **isolation and uniqueness** to block two concurrent consumers from processing the same event and covers all modified records. If an event affects multiple groups, the transaction must cover every group required to agree under the contract.

**Strategy B — Projection based on per-entity current contribution.**

~~~text
contributionByOrder:
    orderId -> {version, groupKey, amount, count}

Upon receiving order version v:
    read previously applied contribution
    if v <= applied version: ignore
    if v is newer:
        delta = new contribution - old contribution
        update affected groups
        write contribution version v
~~~

This works well when source records mutate over time. Still, **reading the contribution, updating groups, and saving the new version** require a transaction/coordination boundary or compensating workflow. Storing a version on a record without guarding deltas does not eliminate races.

**Strategy C — Rebuild from the canonical source.**

If exact online deltas cannot be guaranteed across all paths, periodically compare and **rewrite totals computed from the source**, using snapshots/watermarks and clean cutovers. This suits analytics and remains a necessary safety net even when transactions are used.

### 8.3. Effect-Level Idempotency

"Consumers may receive an event multiple times" must not mean "business effects multiply". Aim for:

~~~text
Same eventId + same source version
    -> identical net effect on the aggregate, regardless of redeliveries.

Event with newer version
    -> apply only the delta between new and already-applied contributions.
~~~

Two different random event IDs representing the same business mutation **cannot automatically be deduplicated** unless the system tracks a **business ID (`orderId`/`reviewId`)** tying both events to the same change. Explicitly record both event identity and business identity.

## 9. Out-of-Order Events and Version Rollbacks

Suppose order `O-101` transitions through:

~~~text
version 8: PENDING
version 9: PAID
version 10: REFUNDED
~~~

In an asynchronous system, a consumer might receive:

~~~text
v9 -> v10 -> v9 (stale message redelivered)
~~~

If each event carries only the **new status** and the consumer overwrites unconditionally, the aggregate can revert status or re-add subtracted amounts.

### Monotonic Version Rule

Persist the highest applied version per order:

~~~text
projectionState[orderId] = {
    lastAppliedVersion: 10,
    contribution: ...
}
~~~

Seeing version **9**, the consumer ignores it because version 10 is already applied. Seeing version 11, it computes the new contribution and corresponding delta.

However, **do not assume event 11 contains enough data** to compute the delta if it only carries a small relative change depending on a missing event 10. Two event styles exist:

- **Full-state event:** carries complete new state sufficient to derive contribution; allows catching up directly to the latest version if policy permits.
- **Delta event:** carries only the change, e.g., "+5"; requires strict ordering or gap detection and source reload.

If a gap from version 8 → 10 appears in a sequential delta stream, **replay v9 or read current source state**. Never blindly apply v10 without knowing its baseline state.

### Ordering Across Multiple Entities

Per-order ordering can be guaranteed without a single global total order across all orders. For daily sums, applying independent orders in arbitrary order is often fine because addition is commutative; still, **consistent reads, watermarks, group deletes/moves, and snapshots** must be explicitly modeled.

## 10. CDC, Change Streams, and Transactional Outbox

An aggregate-maintenance pipeline can consume changes from **Change Data Capture (CDC)**, change streams, or an outbox.

~~~mermaid
flowchart LR
    API[Source-mutating API] --> SRC[Order / Review source of truth]
    SRC --> CH[CDC / Outbox / Change log]
    CH --> Q[Broker or queue]
    Q --> W[Consumer computing contribution and delta]
    W --> AGG[Precomputed aggregate]
    AGG --> READ[Dashboard / Read API]
    SRC --> RECON[Rebuild / Reconciliation]
    RECON --> AGG
~~~

### 10.1. Dual-Write Risk

Common flawed pseudocode:

~~~text
UPDATE orders SET status = PAID ...
PUBLISH OrderPaid(eventId, orderId, amount) to broker
~~~

If the source update commits and the process crashes before `PUBLISH`, the event is lost. Publishing first and failing the source write updates aggregates for an uncommitted action.

### 10.2. Transactional Outbox

If the source database supports transactions covering source tables, write both the business mutation and an outbox record inside **the same local transaction**:

~~~text
TRANSACTION in Order DB:
    UPDATE order ...
    INSERT outbox(
        eventId,
        aggregateId = orderId,
        version,
        payload,
        status = NEW
    )
COMMIT

Outbox publisher:
    read NEW events
    send to broker
    record checkpoint / mark dispatched
~~~

An outbox closes the gap between source commit and recording publish intent. **It does not by itself guarantee exactly-once delivery**: the publisher can send a message and lose the ACK, triggering a resend. Consumers must still deduplicate.

### 10.3. CDC Does Not Automatically Guarantee Business Correctness

CDC observes source mutations, yet building accurate aggregates still requires:

- Identifying the log source and when a change is considered committed.
- Knowing whether *before/after images* are available.
- Having **primary keys and versions** sufficient to derive contributions.
- Handling inserts, updates, deletes, TTL expirations, and multi-record transactions.
- Managing checkpoints and per-partition/stream ordering.
- Having a snapshot/backfill plan if stream retention expires or checkpoints are lost.
- Tolerating replayed, late, and repeated updates.

CDC automates *detecting changes*, yet **never replaces COUNT/SUM definitions, rollbacks, idempotency, or consistency design**.

## 11. MongoDB Example: Batch Recomputation and Incremental Updates

### 11.1. Backfill via Aggregation Pipeline

In MongoDB, a pipeline can group paid orders by tenant, store, currency, and UTC day. Example using syntax for versions supporting **`$dateTrunc`** and **`$merge`**:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      status: "PAID",
      paidAt: { $exists: true }
    }
  },
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        storeId: "$storeId",
        currency: "$currency",
        businessDay: {
          $dateTrunc: {
            date: "$paidAt",
            unit: "day",
            timezone: "UTC"
          }
        }
      },
      paidOrderCount: { $sum: 1 },
      totalPaidMinor: { $sum: "$paidAmountMinor" }
    }
  },
  {
    $merge: {
      into: "daily_sales",
      on: "_id",
      whenMatched: "replace",
      whenNotMatched: "insert"
    }
  }
]);
~~~

Here **`$merge`** writes results to the target collection. This illustrates **a batch rebuild/refresh** over selected data; it **does not make `daily_sales` auto-update forever** after this run.

In production, add:

- Business timezones, currencies, and exact PAID eligibility definitions.
- Appropriate source indexes to reduce recomputation cost.
- Handling for groups that **no longer have any source records**: the pipeline does not automatically delete obsolete group documents.
- Coordination with live updates: snapshots/watermarks so stale batch results do not overwrite newer real-time updates.
- Versioning/cutover workflows when backfilling full aggregates.

In particular, `$merge` writing document by document does not replace the entire aggregate set as one atomic snapshot.

### 11.2. Incremental Update via `$inc`

When an event has been safely deduplicated and contributes +1 order and +120,000 currency units:

~~~javascript
db.daily_sales.updateOne(
  { _id: "T1:S1:2026-11-14:VND" },
  {
    $inc: {
      paidOrderCount: 1,
      totalPaidMinor: 120000
    },
    $set: { updatedAt: new Date() }
  },
  { upsert: true }
);
~~~

Both fields update in **a single atomic document update**. This prevents two consumers from reading the same total and overwriting each other with unconditional `SET`s.

However, **`$inc` is not idempotent**. If the event is redelivered, the total increments again. Guaranteeing accuracy requires pairing with dedup/projection state inside an appropriate transaction, or a reconciliation workflow within acceptable accuracy tolerances. Also, if orders change status, compute **old/new deltas** rather than assuming every update adds.

## 12. DynamoDB Example: Aggregate Item and Conditional Writes

DynamoDB can store a daily aggregate as an item:

~~~text
PK = TENANT#T1#STORE#S1
SK = DAY#2026-11-14#VND

paidOrderCount = 25
totalPaidMinor = 2500000
~~~

For a previously unprocessed event, **`UpdateItem`** can update two numeric attributes:

~~~text
UpdateExpression:
    SET #count = if_not_exists(#count, :zero) + :one,
        #total = if_not_exists(#total, :zero) + :amount

ExpressionAttributeNames:
    #count = paidOrderCount
    #total = totalPaidMinor

ExpressionAttributeValues:
    :zero = 0
    :one = 1
    :amount = 120000
~~~

`UpdateItem` mutates attributes within **a single item** atomically under API guarantees. When multiple events hit the same item, server-side updates avoid lost updates from client-side GET → add → PUT.

Yet **duplicate events** and **aggregates stored separately from orders** remain concerns:

- Calling `UpdateItem` twice for the same event adds twice.
- To write **a dedup record and the aggregate item** transactionally, evaluate **`TransactWriteItems`** along with item-count, region, and version-condition limits.
- If an order moves to a different day/store group, subtracting from the old group and adding to the new group may need a shared transaction or compensating workflow.
- If one store's aggregate item becomes extremely hot, a single key caps throughput and causes contention; sharding the aggregate may be necessary if business rules allow.

**A GSI is not an automatic SUM/COUNT aggregate.** A GSI is a secondary access path over existing items, not an aggregating consumer.

## 13. Redis Example: Counters and Hashes for Dashboards

Redis offers arithmetic operations on keys and hashes:

~~~redis
HINCRBY sales:T1:S1:2026-11-14:VND paidOrderCount 1
HINCRBY sales:T1:S1:2026-11-14:VND totalPaidMinor 120000
HGETALL sales:T1:S1:2026-11-14:VND
~~~

**Each `HINCRBY`** is atomic on the Redis primary. Yet two separate commands **do not form a single atomic unit**; crashing after the first leaves order count and total amount out of sync. Group both updates into a **Lua script** or scoped Redis transaction so other commands cannot interleave on the server.

Example script taking one key, count delta, and amount delta:

~~~lua
-- KEYS[1]: hash for one group
-- ARGV[1]: delta count, ARGV[2]: delta amount
local count = tonumber(ARGV[1])
local amount = tonumber(ARGV[2])
if not count or not amount then
    return redis.error_reply('invalid delta')
end

redis.call('HINCRBY', KEYS[1], 'paidOrderCount', count)
redis.call('HINCRBY', KEYS[1], 'totalPaidMinor', amount)
return 1
~~~

This script shows how to update **two fields in one key** consistently, without adding deduplication or transactions with the source database. Re-running the script after a timeout increments again. Moreover, Redis persistence/replication/failover modes affect durability; never treat a Redis hash as the sole financial ledger without matching durability guarantees.

A common architecture:

~~~text
Durable order/ledger source
    -> idempotent event pipeline
    -> durable aggregate store or snapshot
    -> Redis cache for dashboards
~~~

If Redis is strictly a cache, key expirations or cache loss must allow **rebuilding from the canonical source**. Align TTLs with retention expectations; never let keys silently expire if dashboards treat them as permanent data.

## 14. Wide-Column: Summary Tables and Caution With Counters

In Cassandra/ScyllaDB, you can build partition- and time-keyed summary tables for fast reads. However, **precomputed aggregates are not synonymous with CQL `MATERIALIZED VIEW`s**. CQL materialized views primarily re-index rows under a different access key; they are not arbitrary automatic `SUM`/`COUNT` engines like SQL analytics views.

### 14.1. Query-Driven Table

~~~sql
CREATE TABLE daily_sales_by_store (
    tenant_id text,
    store_id text,
    year_bucket int,
    business_day date,
    currency text,
    paid_order_count bigint,
    total_paid_minor bigint,
    updated_at timestamp,
    PRIMARY KEY (
        (tenant_id, store_id, year_bucket),
        business_day,
        currency
    )
);
~~~

Read path:

~~~sql
SELECT business_day, currency, paid_order_count, total_paid_minor
FROM daily_sales_by_store
WHERE tenant_id = ?
  AND store_id = ?
  AND year_bucket = ?;
~~~

**`year_bucket`** is one way to prevent unbounded partition growth. If each store has only a few days of data, overly fine buckets add overhead. If aggregating hourly, per product category, or across many dimensions, rows per partition change drastically; size buckets to the workload.

### 14.2. Counter Columns Have Specific Limitations

Cassandra provides **counter columns** with increment/decrement syntax, e.g.:

~~~sql
UPDATE page_views_by_day
SET view_count = view_count + 1
WHERE page_id = ? AND business_day = ?;
~~~

This assumes the table is modeled specifically for counters. Counters carry **distinct schema, consistency, and retry rules** in Cassandra. When a client sends an increment that executes on the server before the response is lost, a retry increments again. Never use raw counters as the sole safeguard for "record each payment once" without idempotency and reconciliation.

Achieving **exactly one contribution per event** may require a ledger/dedup model and rebuildable aggregation pipeline rather than assuming counters solve everything. CQL batches likewise do not create general rollback/isolation transactions across partitions.

## 15. Rebuild and Reconciliation Strategies

Even with delta processing, long-running systems drift due to code bugs, expired event retention, legacy data imports, or incomplete migrations. Treat **rebuild/reconciliation** as part of the design, not an emergency task performed only after numbers break.

### 15.1. Per-Group Reconciliation

~~~text
Select group:
    (tenant T1, store S1, day D, currency VND)

Compute expected from authoritative source:
    expectedCount
    expectedTotal

Read current aggregate:
    actualCount
    actualTotal

Compare:
    mismatchCount = expectedCount - actualCount
    mismatchTotal = expectedTotal - actualTotal

If mismatched:
    log and repair using a version/snapshot-safe mechanism.
~~~

Directly comparing **expected computed at T0** against **actual read at T1** raises false alarms if the source is actively mutating. Use **snapshots, watermarks, closed-period states, or concurrent-update handling rules**.

### 15.2. Rebuild Into a New Version, Then Cut Over

Safer than overwriting live groups in place while serving traffic:

~~~text
Aggregate version V1 -> currently serving API.

Rebuild:
    fix source snapshot or watermark W
    scan source and compute all groups for V2
    apply/reconcile changes occurring after W
    verify V2 has caught up
    switch reads from V1 to V2
    keep V1 for rollback for an appropriate window
~~~

Exact cutover mechanics depend on the database. Without global snapshots or consistent CDC, loading and replaying is harder: design checkpoints and deduplication so **nothing is skipped or double-counted** between backfill and real-time streams.

### 15.3. Rebuild Only Affected Groups

When modified orders can be identified, avoid recomputing every group:

1. Record affected groups marked **dirty**.
2. Batch-re-read the source for those groups.
3. Write new results with version/watermark metadata.
4. Ensure newer results are never overwritten.
5. Monitor backlog and time from dirty to repaired.

This is especially valuable for **MIN/MAX**, top-K, or exact distinct counts, where an edit may require finding new winning candidates.

## 16. Late Events, Business Days, and Time Windows

Daily/hourly aggregates involve two notions of time:

- **Event time:** when the business action occurred, e.g., `paidAt`.
- **Processing time:** when the consumer received and processed the event.

Suppose a payment occurs at 23:59 UTC on Nov 13, while the event reaches the consumer at 00:02 UTC on Nov 14. Grouping by **processing time** attributes it to Nov 14; grouping by **`paidAt`** attributes it to Nov 13. There is no universal answer; align with reporting definitions.

### Store Timezones

~~~text
paidAt UTC: 2026-11-14T17:30:00Z

At UTC+7:
    local time = 2026-11-15 00:30
    businessDay = 2026-11-15 if using that timezone.
~~~

If a store changes its timezone setting, historical attributions could shift. Define a policy: is timezone locked at transaction time or evaluated using current settings on rebuild? Retain enough context so rebuilds never unintentionally shift historical dates.

### Watermarks Are Not an Excuse to Drop All Late Events

In stream processing, watermarks estimate event-time completeness. Events arriving past the watermark need an explicit **late-event policy**: update the past group, route to a correction stream, include in an adjustment report, or drop with auditing if approved by business rules.

Never silently discard late payments or refunds just so a dashboard looks "finalized" sooner. If reporting periods move through **preliminary → final → adjusted**, clarify timing and who may modify finalized periods.

## 17. Multiple Aggregate Groups Affected by One Source Change

A single order may contribute simultaneously to:

~~~text
sales_by_store_day
sales_by_tenant_day
sales_by_product_day
paid_orders_by_customer
orders_by_status
~~~

When an order changes status or amount, one event can mutate **multiple aggregates**. When read models update asynchronously, they can be temporarily inconsistent with one another:

~~~text
10:00:00  Order O-101 commits PAID.
10:00:01  sales_by_store_day finishes updating.
10:00:03  sales_by_tenant_day finishes updating.
10:00:05  orders_by_status finishes updating.
~~~

This is valid if each API has its own **freshness SLO**. However, if one screen displays store totals alongside the tenant total and requires them to sum identically at all times, independently updated projections may fall short. Options include:

- Compute the tenant total from store groups **at a shared snapshot/watermark** on read.
- Write multiple groups in one transaction where scope/cost allows.
- Publish a **versioned snapshot** only after all groups catch up.
- Allow temporary divergence while displaying update timestamps and a "syncing" indicator.

**There is no free asynchronous model that updates instantaneously while guaranteeing cross-aggregate agreement on every read.** Decide based on business requirements.

## 18. Hot Keys and Sharded Counters

A single system-wide total can become a hotspot:

~~~text
sales:all-stores:today
     ^  ^  ^  ^  ^
   every payment updates this
~~~

Under high throughput, thousands of writers hitting one key/item create contention and cap scalability. For statistical metrics, one option is splitting the total across shards:

~~~text
sales:today:shard:0 = 120000
sales:today:shard:1 =  95000
sales:today:shard:2 = 130000
sales:today:shard:3 = 105000

Total on read = 450000
~~~

### Trade-offs

- Writes spread out, while reading the total must fetch and sum multiple shards.
- Shards may be read at slightly different instants; there is no automatic global snapshot.
- If caching the summed total, handle cache staleness and invalidation.
- Changing shard counts needs version/routing rules to avoid losing older shards.
- Retried events can still double-count even when hashed to the same shard.
- For deletes/corrections, you must know which shard received the original contribution.

Sharded counters fit statistics that tolerate **eventual convergence or rebuilds**. If a total enforces **a strict global quota limit**, independent sharding is insufficient; use **quota allocation (escrow)** or a coordinator enforcing the global invariant.

## 19. Defining Freshness and Result Status

An aggregate read API should state how fresh its data is.

Example:

~~~json
{
  "tenantId": "T1",
  "storeId": "S1",
  "businessDay": "2026-11-14",
  "currency": "VND",
  "paidOrderCount": 250,
  "totalPaidMinor": 25300000,
  "computedAt": "2026-11-14T10:00:08Z",
  "sourceWatermark": "orders-change-stream:partition-3:offset-90123",
  "completeness": "PROVISIONAL"
}
~~~

**`computedAt`** is when the record was computed/written; it does not guarantee every business event before that timestamp has been processed. **`sourceWatermark`** or reliable checkpoint metadata better describes processed source scope. When data arrives from multiple partitions/streams, a single offset does not represent completeness across all sources.

### Useful Status Values

| Status | Meaning |
| --- | --- |
| **PROVISIONAL** | Total may still change because events for the period are incomplete. |
| **UP_TO_DATE** | Source processed up to the published watermark/sync threshold. |
| **STALE** | Lag or backlog exceeds allowed thresholds. |
| **REBUILDING** | Recomputing; may serve the prior version per policy. |
| **FINALIZED** | Period closed under business rules; subsequent changes follow adjustment rules. |
| **UNKNOWN** | Freshness cannot be determined due to source/consumer errors. |

Do not mark **`UP_TO_DATE`** merely because consumers are running. Measure consumer lag and completeness per partition, alongside late-event and replica lag.

### Freshness SLIs

One definition:

~~~text
aggregationLag(event):
    = time read model accurately reflects event contribution
      - time source event committed per contract

Freshness SLO:
    p99(aggregationLag) <= agreed threshold
~~~

If an event fails to appear within the measurement window, count it as a breach/timeout rather than dropping it from samples. Alongside percentiles, track **max lag and backlog age** to catch a single partition stuck for hours while overall averages look healthy.

## 20. Idempotency Keys and Retention of Processing History

A dedup table cannot grow forever without a capacity plan. Yet deleting `eventId`s too early reopens a window where replayed messages get counted again.

When choosing retention:

- How far back can the broker replay old events?
- Are multi-year batch backfills or reprocessing runs possible?
- How long after a transaction can a payment dispute alter an old record?
- Does per-entity **projection version state** let you reject stale events even after `eventId` dedup expires?
- When deleting/restoring entities, could reused versions/tokens cause ABA bugs?
- Do snapshot/rebuilds reset `processedEvents` under a new generation?

A durable strategy stores **per-entity contribution state/version** for groups requiring exactness, though storage approaches source entity scale. If approximate stats suffice, use a lighter-state pipeline combined with periodic reconciliation. This trades **storage + write cost for exact deduplication and edit handling**.

## 21. When Aggregates Drive Business Decisions

The same `remainingQuota` field might power a dashboard and gate incoming requests. If it is only an asynchronous aggregate, two concurrent requests can both read 1 remaining quota and both succeed, overshooting the limit.

~~~text
Dashboard:
    today's usage count updated within a few seconds
    -> acceptable under contract.

Decision:
    one slot left, two requests race for it
    -> requires atomic/conditional primitives or escrow.
~~~

Never rely on a reporting metric to enforce transactional invariants unless **the aggregate write path truly has appropriate atomic and consistency boundaries**. To combine speed with quota safety, separate:

1. **Quota decision source:** conditional updates, transactions, or tokens/escrow.
2. **Display summary:** eventually consistent projection updated from source events.

Similarly, dashboard revenue must never be the sole payment ledger. Source ledgers and audit trails require their own guarantees for adjustments and reconciliation.

## 22. Avoiding Common Design Mistakes

**"For precomputed COUNT, just add one on every event."** Fails on duplicates, edits/deletes, group moves, and non-qualifying statuses. Use old/new contributions and idempotency.

**"Atomic increment means exactly-once."** Atomicity protects one individual update. Retrying after a timeout executes a second increment.

**"Write `processedEvent` first, then update the total."** Crashing in between loses the contribution. Reversing the order risks double-counting. Use transactions or recovery protocols.

**"With CDC, aggregates are always accurate."** CDC provides source changes; consumers still must define filters, grouping, deltas, versioning, deletes, and replays.

**"Same date means same key—no timezone needed."** A timestamp near midnight falls on different dates depending on store timezone; omitting timezone rules shifts numbers on rebuild.

**"For AVG, only store the average."** Adding, editing, or deleting reviews without sum and count makes updates hard to keep accurate.

**"Every NoSQL materialized view supports `GROUP BY SUM`."** Feature names differ across products; CQL materialized views, DynamoDB GSIs, and application-maintained aggregate tables are three distinct mechanisms.

**"Running `$merge` once means the aggregate collection stays auto-updated."** A one-off batch pipeline does not become a continuous subscription for future changes.

**"Separate tenant and store totals will always match."** Independent projections lag at different speeds; use versions/snapshots or a contract acknowledging lag.

**"Totals passed in small tests, so 100 consumers will work too."** Concurrency, mid-step crashes, retries, and reordering expose aggregation bugs.

**"Right after backfill finishes, cut traffic over immediately."** Ensure changes occurring during the backfill are neither missed nor double-counted, and indexes/projections have reached the required watermark.

## 23. Test Plan for Precomputed Aggregates

### 23.1. Arithmetic Correctness Tests

Prepare a small order set verifiable by hand:

~~~text
O1: PAID, 120000
O2: PAID,  80000
O3: PENDING, 50000
Expected:
    paidOrderCount = 2
    totalPaid = 200000
~~~

Next, edit O2 from 80,000 to 90,000 per policy:

~~~text
Expected:
    paidOrderCount = 2
    totalPaid = 210000
~~~

Delete/cancel O1 per metric rules and verify expected adjusts properly. Also test negative values, zeros, multiple currencies, and records with missing fields.

### 23.2. Duplicate Delivery Tests

Send the same `eventId` 10 times across parallel consumers. Afterward, the total reflects **exactly one business effect**. Verify more than HTTP 200—reconcile the aggregate record and contribution history.

### 23.3. Out-of-Order Tests

Deliver order versions 8, 10, then 9. Final state must match version 10—or the consumer must detect the gap and recover per contract—never reverting to version 9.

### 23.4. Mid-Step Failure Injection

Inject failures:

~~~text
After aggregate write, before dedup write.
After dedup write, before aggregate write.
After source commit, before publish.
After publish, before broker ACK.
After subtracting old group, before adding new group.
During rebuild while live events arrive.
~~~

Expected behavior depends on architecture: either transactions commit/abort both, or recovery workflows detect and heal drift. Never allow silent permanent drift without metrics or repair paths.

### 23.5. Time Boundary Tests

Place events right around midnight in the store's timezone. Test events delayed by hours, refunds against past periods, `businessDay` changes, and rebuilds after periods close.

### 23.6. Hot Key and Scalability Tests

Simulate one popular store generating thousands of payments/sec while others stay quiet. Measure aggregate write latency, contention, retries, hot-node CPU, consumer backlog, and sharding behavior—not just uniform aggregate RPS.

### 23.7. Rebuild and Cutover Tests

While real-time consumers remain active, rebuild a new version from a snapshot, replay deltas, and cut reads over once caught up. Verify zero lost events, zero double-counts, working rollback paths, and exact match against the canonical source.

## 24. Illustrative Acceptance Criteria Matrix

Suppose an internal daily sales screen tolerates a few seconds of lag. Numbers below are **strictly illustrative**, not fixed recommendations:

| Code | Criterion | Verification Method |
| --- | --- | --- |
| AC-01 | COUNT/SUM exact across inserts/updates/deletes/refunds | Compare against canonical source |
| AC-02 | Replaying the same event never increments totals twice | Inject duplicates and reconcile |
| AC-03 | Out-of-order events never downgrade applied versions | Test v8/v10/v9 sequence |
| AC-04 | p99 latency from source commit to accurate aggregate ≤ 5s | Tag `eventId` and measure timestamps/watermarks |
| AC-05 | Aggregate read API p95 ≤ 120 ms at target load | End-to-end load test |
| AC-06 | Sustains at least 3x peak event rate during catch-up recovery | Stress / backlog drain test |
| AC-07 | Rebuild matches source and cutover drops zero events | Snapshot + replay + reconciliation |
| AC-08 | Source–aggregate drift detected and alerted | Mismatch count, age, correction logs |
| AC-09 | Zero cross-currency mixing or timezone date errors | Boundary test suite |
| AC-10 | Hot groups do not stall the entire pipeline indefinitely | Per-group CPU, queue age, retries, throughput |

For financial metrics, **accuracy and reconcilability** are mandatory—never trade double-counted money for lower p95 latency. For long-term freshness SLOs, a short load test alone is insufficient to prove sustained compliance.

### Recommended Metrics

~~~text
aggregate_updates_total
aggregate_update_failures_total
duplicate_events_ignored_total
out_of_order_events_total
version_gaps_detected_total
consumer_backlog_messages
oldest_unprocessed_event_age_seconds
aggregation_freshness_seconds
rebuild_duration_seconds
rebuild_catchup_lag_seconds
reconciliation_mismatch_groups
reconciliation_amount_difference_minor
hot_aggregate_key_write_latency_p99
~~~

Metric names are suggestions; concrete metrics depend on your observability stack and event definitions. Tracking **`oldest_unprocessed_event_age_seconds`** exposes stuck partitions that aggregate throughput averages hide.

## 25. Project Aggregate Design Template

~~~yaml
aggregate:
  name: daily_sales_by_store
  purpose: "Display daily revenue per store"
  sourceOfTruth: "Committed Orders/Payments ledger"
  groupKey:
    - tenantId
    - storeId
    - businessDay
    - currency
  businessDayRule: "Transaction date in locked store timezone"
  metrics:
    paidOrderCount: "Eligible order count, unique by orderId"
    totalPaidMinor: "Sum of paid amounts in minor currency units"
    refundedMinor: "Sum of refunds per accounting policy"
    netMinor: "totalPaidMinor - refundedMinor"
  contributionIdentity: orderId
  sourceVersionField: version
  updateMode: "CDC/event -> consumer computes delta"
  deduplication: "eventId or contribution state/version"
  atomicityBoundary: "Specify concretely per database"
  consistency:
    mode: "Eventually consistent read model"
    freshnessSlo: "p99 <= approved threshold"
  lateEventPolicy: "Reopen/correct group per reporting rules"
  rebuild:
    sourceSnapshot: "Consistent snapshot/watermark"
    catchUp: "Replay post-watermark deltas with deduplication"
    reconciliation: "Compare against source by group"
  observability:
    - "Consumer lag"
    - "Oldest unprocessed event"
    - "Reconciliation mismatch"
    - "Aggregate write latency"
  retention:
    source: "Per data retention policy"
    dedupRecords: "Long enough for replay window and historical corrections"
    aggregate: "Per reporting retention period"
~~~

When applying this template, replace placeholders like "specify concretely" with **exact APIs, transaction scopes, topology, versions, and numeric thresholds**. This serves as a shared contract across backend, data engineering, SRE, and report consumers.

## 26. Step-by-Step Design Workflow

~~~mermaid
flowchart TD
    A[List queries and metric formulas] --> B[Choose source of truth, group key, timezone]
    B --> C{Does compute-on-read meet SLO?}
    C -->|Yes| D[Prefer direct query if cost is reasonable]
    C -->|No| E[Design precomputed aggregate]
    E --> F[Choose sync transaction, event/CDC, or batch]
    F --> G[Define old/new contribution and group moves]
    G --> H[Idempotency, ordering, versioning, error handling]
    H --> I[Backfill/rebuild and reconciliation]
    I --> J[Benchmark load, hot keys, freshness, correctness]
    J --> K[Versioned rollout and operational monitoring]
    D --> K
~~~

Concrete execution sequence:

1. **Write exact formulas:** COUNT what, SUM what, grouped by which attributes, timezone and currency, and exact record eligibility?
2. **Identify the source of truth:** which auditable, replayable source drives the aggregate?
3. **Estimate compute-on-read cost:** do dataset size, selectivity, and QPS genuinely require precomputation?
4. **Design keys/schema:** pick minimal grouping dimensions required by APIs; avoid ultra-hot global keys and unbounded partitions.
5. **Choose update mode:** synchronous transactions, CDC/outbox, or batch; document acceptable lag.
6. **Specify deltas:** how do inserts, updates, deletes, group moves, refunds, and late events behave?
7. **Design deduplication:** `eventId`, business ID, source version, co-located transactions, or recovery protocols.
8. **Define read semantics:** what counts as fresh, and when do `STALE`/`REBUILDING`/`FINALIZED` states surface?
9. **Prepare rebuilds:** snapshots, watermarks, catch-up, reconciliation, and cutovers.
10. **Test load and failures:** single hot-key contention, duplicates, out-of-order events, crashes at every boundary, and failovers.
11. **Add metrics and operations:** consumer lag, mismatch alerts, retention, ownership, and incident runbooks.

## Conclusion

**Precomputed aggregates** are an intentional data duplication technique to serve `COUNT`, `SUM`, `AVG`, rankings, or grouped statistics with predictable read costs. They are especially helpful when NoSQL schemas are optimized around access keys and scanning source data per request is prohibitive.

Yet **faster reads carry stricter update responsibilities**: separating sources from projections, defining old/new contributions, handling state or group transitions, blocking duplicate/out-of-order events, specifying consistency and freshness, and always maintaining rebuild/reconciliation paths. Never infer exactly-once from atomic increments, absolute accuracy from CDC alone, or built-in aggregation engines across all NoSQL stores from one product's materialized views.

A trustworthy design answers four questions completely: **What does the aggregate represent? From which source and via which protocol is it updated? When wrong or lagging, how is it detected and repaired? Is there proof it remains accurate under retries, concurrency, and failures?**
