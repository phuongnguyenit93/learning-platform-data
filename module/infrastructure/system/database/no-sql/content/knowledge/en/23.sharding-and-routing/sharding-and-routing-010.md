# Data Colocation vs. Load Distribution Trade-Offs

In a sharded (*partitioned*) NoSQL system, a single business flow may need multiple records: a customer profile, the 20 latest orders, order details, line items, and delivery statuses. When all data required by a request sits in a **directly routable group**, the application sends fewer requests, transfers less data, and controls latency more easily. Yet packing **too much data for one customer or a giant tenant** into an unsplittable partition turns that group into a hotspot that chokes an entire shard.

This is a trade-off among:

- **Data locality / colocation:** data frequently accessed together is placed in the same document, partition, shard, or close together on the network.
- **Load distribution:** data and traffic spread evenly enough to utilize multiple nodes, boost throughput, and limit hot partitions.
- **Routing efficiency:** queries pinpoint where to read, avoiding broadcasts across all shards.
- **Correctness and availability:** read/write boundaries and placement must preserve required business invariants, durability, and fault tolerance.

No single shard key optimizes every query. **The right key handles the most critical queries and updates well within size, load-distribution, and data-growth bounds.**

This lesson belongs to the **Sharding and Routing** chapter of **Database No SQL**. We will move from realistic workloads to choosing partition keys, detecting hot keys, applying bucketing/salting, building read models, comparing MongoDB, Cassandra, DynamoDB, and Redis Cluster, and designing evaluation experiments.

---

## 1. Which Data Is “Related Data”?

Two records are considered related when an operation routinely **needs them together**, for example:

- An order and its line items.
- A customer and their 20 newest orders.
- A chat room and its recent messages.
- An IoT device and readings over a time window.
- A tenant and its tenant-wide settings.
- An account and the checks needed to authorize a transaction.

Yet relatedness **depends on the query**.

One order can simultaneously relate to:

1. A customer viewing purchase history.
2. A merchant viewing orders pending fulfillment.
3. A carrier viewing orders by delivery status.
4. Accounting aggregating daily revenue.
5. A tenant admin filtering orders by date range.

Storing only one canonical copy of each order cannot simultaneously keep it close to every one of those access axes.

### 1.1. Workloads Dictate Relatedness

| Request | Routing/Filter Fields | Needed Data | Assumed Frequency |
| --- | --- | --- | --- |
| Q1. Customer's 20 newest orders | `tenantId`, `customerId` | Summary order list | Very high |
| Q2. Single order details | `tenantId`, `orderId` | Order + line items | High |
| Q3. Merchant's pending orders | `tenantId`, `merchantId`, `status` | Multiple orders | High |
| Q4. Update an order | `tenantId`, `orderId` | Status, version | High |
| Q5. Daily revenue | `tenantId`, time | Multi-order aggregation | Medium |
| Q6. Lookup order by email | `tenantId`, email | Customer + order lookup | Low |

Frequencies in this table are **analytical examples**, not measurements from a live system. In real designs, substitute measured queries, ratios, and latency SLOs.

**Never pick a shard key intuitively from an entity name.** Start from the queries and update paths with the highest cost or strictest sensitivity.

---

## 2. Locality Exists at Many Different Layers

When someone says “place records close together”, ask **close at which layer?**

| Layer | Example | What It Achieves | Limits |
| --- | --- | --- | --- |
| **Same document** | Order embedding line-item array | Single-document read; atomic document update per engine | Document size limits; arrays cannot grow unboundedly |
| **Same partition key** | All orders of a customer in one bucket | Single logical-partition access | Can run hot or grow oversized |
| **Same shard** | Related partitions route to one shard | Fewer cross-shard hops | Not permanent across resharding/rebalancing |
| **Same node/host** | Data sits on one machine | Less inter-node networking | Larger blast radius on host failure |
| **Same AZ/region** | Service and data in one zone | Lower WAN latency | May not survive regional outages |
| **Same cache/read model** | Profile + 20 orders pre-assembled | Fast single read | Duplicated data, async sync, and staleness |
| **Same transaction boundary** | Records updated in one atomic op | Simplifies correctness | Does not equate to permanent physical colocation |

**Same partition key does not mean same physical host forever** across all products. Managed services split or move partitions internally. Applications usually need **queryability by a logical routing key** and a consistency contract, not assumptions about fixed physical hosts.

### 2.1. Logical Locality Differs from Physical Locality

A system can deliver efficient `Query(PK=...)` lookups even while the provider silently moves those records across storage nodes.

Conversely, two collections both having `tenantId` do not automatically sit on the same shard, even when both shard by tenant. Placement and routing can remain independent.

### 2.2. Proximity Does Not Mean Dropping Redundant Replicas

If all orders of a customer sit in one logical partition, that partition still needs **replicas across independent failure domains** per availability design. Query locality must never be bought by putting every physical copy on one host.

---

## 3. Where Does a Distributed Request Spend Cost?

Suppose the app must return details for the 20 newest orders.

### 3.1. When Data Shares One Logical Partition

```text
Client
   |
   v
Router -> Shard 2
             |
             +-- customer c42, month 2026-11
             +-- read orders in chronological order
             |
             v
         Return 20 results
```

Depending on the database, the router computes the partition owner directly from the key. Pros:

- Fewer nodes contacted.
- Fewer connections and round trips.
- Easy to use intra-partition clustering/index order.
- Reduces global merging and sorting.

### 3.2. When Data Scatters Across Multiple Shards

```text
                  Router
               /    |    \
              v     v     v
           Shard 1 Shard 2 Shard 3
              |     |     |
              +-----+-----+
                    |
             Merge + sort + limit
                    |
                    v
                Client
```

Costs incurred:

- Fan-out requests to multiple shards.
- Each shard may read more than 20 records for global top-K.
- Router/coordinator must merge, sort, aggregate, or deduplicate.
- Latency depends on slower shards.
- One failing shard can impact the whole request depending on error policy.

### 3.3. Why Can p99 Look Worse Than p50?

When a query requires answers from multiple shards, total time is typically governed by the **slowest responding shard**, not the average.

In an approximate model:

\[
T_{\text{fanout}} \approx T_{\text{dispatch}}+
\max(T_1,T_2,\ldots,T_n)+T_{\text{merge}}.
\]

Not every system awaits every shard on every query, yet the formula highlights a real risk: **more parallel branches raise the odds of hitting one slow branch**. Reading one shard is not universally faster than parallel execution, yet it usually cuts overhead and variance when the workload fits.

---

## 4. Sharding and Routing: Keys Dictate the Path

A sharded NoSQL system typically includes:

- **Partition/shard key:** field or tuple determining logical placement.
- **Router/coordinator:** component finding target shards/partitions.
- **Partition mapping/metadata:** maps keys or ranges to owners.
- **Replica group:** multiple copies of a logical partition/shard.
- **Rebalancer:** moves data/ownership when load or topology shifts.

Terms do not always carry identical meanings across MongoDB, Cassandra, DynamoDB, and Redis Cluster.

### 4.1. Point Queries: Easiest to Route

```text
GET order by (tenantId, orderId)
```

If the shard key derives from those fields, the router targets the right shard directly per product semantics.

### 4.2. Queries Omitting the Shard Key

```text
GET all PENDING orders across every tenant
```

Without a global status index/routing mechanism, the system queries many shards—**scatter-gather**.

Adding a local index on every shard does not turn a global query into a single-shard query: indexes speed up **intra-shard execution**, while the router still must know which shards hold matches.

### 4.3. Key Prefixes Do Not Always Guarantee One Shard

With compound shard key `(tenantId, customerId)`, queries specifying only `tenantId` narrow key ranges, yet **a large tenant can still span many chunks/shards**.

Never assume “filtering by `tenantId`” guarantees hitting a single shard when the layout/engine splits that tenant's ranges.

---

## 5. Load Distribution: A Different Goal from Optimizing One Query

A good partition key must distribute:

- Storage capacity.
- Read frequency.
- Write frequency.
- CPU and I/O.
- Network traffic.
- Compaction/flush/index maintenance overhead.
- Rebalancing/restore load.

A high-cardinality key **does not automatically distribute load evenly**. If one value is wildly popular, it still creates a hot key.

### 5.1. Load-Skew Example

Suppose 3 shards handle 60,000 requests/s total. Ideal average is:

\[
60,000/3 = 20,000 \text{ requests/s per shard}.
\]

Yet if Shard 1 takes 48,000 requests/s and the other two take 6,000 each:

| Shard | Load | vs. Average |
| --- | ---: | ---: |
| Shard 1 | 48,000 req/s | 2.4× |
| Shard 2 | 6,000 req/s | 0.3× |
| Shard 3 | 6,000 req/s | 0.3× |

Adding a fourth shard **does not automatically help** if all hot requests force into one unsplittable partition.

### 5.2. Skew Ratio

A simple gauge:

\[
\text{SkewRatio} =
\frac{\max_i(\text{load of shard } i)}
     {\operatorname{avg}_i(\text{load of shard } i)}.
\]

Higher `SkewRatio` warrants investigation, though no universal threshold applies to every cluster. Also measure **the hot shard's real ceiling**, p99 latency, per-key load, and partition mobility.

### 5.3. Hot Partitions Differ from Large Partitions

- **Hot partition:** high request rate or I/O at a point in time.
- **Large partition:** large byte footprint; may not be hot.
- **Hot tenant:** one tenant driving heavy traffic, though traffic may span many partitions.
- **Hot time range:** most writes hitting the newest time bucket.

Identify **which bottleneck** you face before picking salting, bucketing, or resharding.

---

## 6. Colocation: Practical Benefits

### 6.1. Fewer Network Hops

Reading a group takes one routed query instead of multiple calls to separate shards.

### 6.2. Avoid Distributed Joins on Hot Read Paths

Some NoSQL stores lack RDBMS-style distributed joins, or cross-shard joins are costly. Embedding fitting data or building query-specific read models avoids calling elsewhere.

### 6.3. Bounded Batching and Aggregation

Counting or sorting within one partition can exploit index/clustering order. Never assume every intra-partition batch has full SQL ACID transactions; semantics depend on the engine.

### 6.4. Minimize Transaction Coordination

If an invariant fits inside one atomic document or item, managing conflicts and retries is simpler than multi-shard transactions.

### 6.5. More Predictable Latency

A query with fewer branches is less exposed to random slow shards. However, if the target partition itself is **super hot**, packing data together makes latency worse than fanning out across nodes.

---

## 7. Colocation: Less Obvious Costs

| Locality Benefit | Common Accompanying Trade-Off |
| --- | --- |
| One key routes to a group | Group can grow oversized or hot |
| Read many records in one partition | Partition write throughput hits a ceiling |
| Avoids fan-out | Queries along another axis fan out |
| Fewer network hops | Misses multi-shard parallelism |
| Easy single-document atomic updates | Document bloats and suffers write contention |
| All tenant items colocated | Large tenant becomes a noisy neighbor |
| Fast query-specific read models | Duplicated data, sync overhead, eventual consistency |
| Regional placement | Cross-region writes/moves incur WAN latency and cost |

**There is no universal optimum**: if Q1 dominates traffic, optimizing Q1 pays off; if Q3 drives revenue with strict latency SLOs, a different partitioning may win.

---

## 8. Worked Example: Multi-Tenant E-Commerce

Each order has:

```json
{
  "orderId": "o-2048",
  "tenantId": "t-01",
  "customerId": "c-42",
  "merchantId": "m-08",
  "createdAt": "2026-11-14T09:15:00Z",
  "status": "PENDING",
  "total": 250000,
  "items": [
    {
      "sku": "book-1",
      "quantity": 2,
      "priceAtPurchase": 125000
    }
  ]
}
```

Business queries:

| Code | Query | Example Priority |
| --- | --- | --- |
| Q1 | 20 newest orders by customer | Very high |
| Q2 | Order details | High |
| Q3 | Merchant's 50 pending orders | High |
| Q4 | Update an order's status | High |
| Q5 | Daily revenue report by merchant | Medium |
| Q6 | Tenant-wide aggregate stats | Low on live request path |

This is a hypothetical workload for analysis. Real sizing needs measured requests/s, tenant counts, customer counts, order sizes, and hot-key distributions.

### 8.1. One Order Has Many Relational Axes

```mermaid
flowchart LR
    O[Order o-2048] --> C[Customer c-42]
    O --> M[Merchant m-08]
    O --> T[Tenant t-01]
    O --> D[Created day]
    O --> S[Status PENDING]
```

Partitioning by customer helps Q1 while forcing merchant Q3 to fan out. Partitioning by merchant helps Q3 while forcing Q1 to read many places.

**This is the fundamental trade-off between one canonical copy and multiple access patterns.**

---

## 9. Option A: Partition by Tenant

Logical key example:

```text
Partition key: tenantId

t-01 -> all orders in tenant t-01
t-02 -> all orders in tenant t-02
t-03 -> all orders in tenant t-03
```

### 9.1. When Does It Help?

- Tenants are small with bounded data/traffic.
- Queries generally stay within a tenant.
- Tenant-level isolation or data residency is needed.
- The engine/product supports per-tenant placement management.

### 9.2. When Does It Fail?

A giant tenant with millions of orders or heavy traffic—without any splittable sub-key—becomes a hot partition.

In engines that split ranges inside a tenant via compound keys, that tenant spreads across shards, meaning **not all tenant data shares one physical shard anymore**.

### 9.3. Tenant Isolation Tiers

- **Small tenants:** shared logical data model, sharing multiple shards.
- **Large tenants:** split into buckets/subkeys, or assigned dedicated resources.
- **Residency-bound tenants:** use fitting policy/zone/region placement.
- **Ultra-hot tenants:** may need workload separation and dedicated read models.

There is no reason to force tiny tenants and mega-tenants into one identical placement strategy.

---

## 10. Option B: Partition by Customer

```text
Partition key = (tenantId, customerId)
```

Pros:

- Customer Q1 fits one logical partition.
- Customer-history queries stay simple.
- With many evenly active customers, load spreads across many partitions.

Cons:

- “Mega-customers” can run hot or grow oversized partitions.
- Merchant Q3 must gather across many customer partitions.
- Bare `orderId` lookups lacking `customerId` need a prior lookup to route.
- Tenant-wide or time-based reports scan many partitions.

### 10.1. Do Not Forget Routing Q2

If an API accepts only:

```text
GET /orders/o-2048
```

while the shard key is `(tenantId, customerId)`, the router cannot deduce the partition from `orderId` without a mapping index/service.

You can adjust the API to carry full routing context:

```text
GET /tenants/t-01/customers/c-42/orders/o-2048
```

Or maintain a compact lookup:

```text
orderId -> (tenantId, customerId)
```

Lookups add a hop and need consistent updates/reconciliation. Never carelessly embed `customerId` inside `orderId` if security, predictability, or ID governance forbids it.

---

## 11. Option C: Partition by Order

```text
Partition key = (tenantId, orderId)
```

Pros:

- Point lookups and updates (Q2/Q4) route cleanly.
- `orderId`s have high cardinality and spread well when well-formed.
- Each order has a clear, bounded size.

Cons:

- Q1 (customer's 20 newest) fans out or needs a secondary index/read model.
- Q3 (by merchant) also fans out.
- Orders of the same customer are no longer colocated.

This fits well when most traffic manipulates individual orders by ID while list views are served by **dedicated indexes/read models**.

### 11.1. Fast Point Lookups Do Not Make Lists Fast

Two queries:

```text
GET order o-2048
GET latest 20 orders for c-42
```

have conflicting routing needs. Picking a shard key for the first does not automatically optimize the second.

---

## 12. Option D: Combine Customer with Time Buckets

A balanced strategy:

```text
Partition key = (tenantId, customerId, monthBucket)

Example:
t-01 | c-42 | 2026-11
t-01 | c-42 | 2026-10
t-01 | c-42 | 2026-09
```

### 12.1. Why Does It Help?

Instead of a customer's entire history growing indefinitely in one partition, each month sits in its own partition.

Pros:

- Bounds size per time window when write rates are predictable.
- Simplifies TTL/archival of older buckets.
- Increases partition count so engines can spread load.
- Latest Q1 usually touches only the current bucket and maybe the prior one.

Cons:

- Q1 may query multiple buckets if the current month has few orders.
- An ultra-hot customer can still overheat the current month's bucket.
- Multi-year history queries fan out across buckets.
- Requires consistent timezone and month definitions.
- Mutating order dates/timestamps may require moving items between buckets.

### 12.2. Derive Buckets from an Immutable Timestamp

Derive buckets from an immutable event timestamp such as UTC `createdAt` using a standardized formatter.

Never compute buckets from **each server's local clock**, as differing timezones or daylight saving transitions drop the same event into different buckets.

### 12.3. Daily vs. Monthly Buckets?

| Bucket | Pros | Trade-Offs |
| --- | --- | --- |
| Year | Few partitions | Easily grows large/hot |
| Month | Balanced for moderate customer histories | Queries spanning multiple months |
| Day | Smaller partitions | Higher metadata and query fan-out |
| Hour | Stronger temporal write dispersion | Many partitions; multi-hour queries |
| Fixed-size | Keeps target size predictable | Needs allocator/metadata and routing logic |

Pick bucket granularity from **largest datasets and hottest customers**, not averages.

---

## 13. Hot Partitions: Why Workloads Are Rarely Uniform

In reality, operations per customer, merchant, tenant, or device follow a **heavy tail**: a small minority drives most requests.

Hypothetical examples:

- 1% of customers generate 50% of all orders.
- 10 large merchants generate most status updates.
- 1% of IoT devices report every second, while others report every minute.
- A livestream spikes message traffic during an event.

If all data for one ultra-hot customer sits in one partition, even in a 100-node cluster that partition hits the ceiling of **one owner/replica group or serialization point**.

### 13.1. Skew Breaks the “Hashing Spreads Evenly” Assumption

Hashing spreads **distinct key values**; it cannot split traffic of **a single key value** just by adding nodes.

```text
hash(customerId):
  c-01 -> shard A
  c-02 -> shard B
  c-03 -> shard C
  ...
  c-hot -> shard A (40% of total requests)
```

Even if other keys distribute nicely, `c-hot` dominates load.

### 13.2. Thundering Herd

A viral post or flash sale sends tens of thousands of clients querying one key. Even for tiny payloads, high read QPS heats up the partition.

Fixes often live in **caches, CDNs, read-replica fan-out, rate limiting, or precomputation**, rather than changing the canonical shard key.

---

## 14. Salting and Hash Bucketing to Split a Hot Group

Append a dispersing suffix:

```text
Partition key = (tenantId, customerId, salt)

salt = stableHash(orderId) mod 8
```

One customer's orders spread across 8 logical partitions.

### 14.1. Pros

- Writes of a hot customer route through multiple partitions if the engine places them on distinct shards.
- No single partition holds all orders.
- Shrinks size and write rate per bucket.

### 14.2. Costs

To fetch **the customer's 20 newest orders**, the app must query up to 8 partitions, then merge-sort and take top 20.

```text
Q1 for customer c-hot
          |
          v
   +------+------+------+ ... +------+
   | salt0| salt1| salt2|     | salt7|
   +------+------+------+     +------+
          \      |       ...   /
             merge top-20
```

Raising the salt count shrinks each hot partition while raising fan-out on customer reads.

### 14.3. Salts Must Be Recomputable on Lookup

With `salt = stableHash(orderId) mod 8`, knowing `orderId` lets you recompute the suffix and hit one partition.

If you pick a random salt at insert time without storing a mapping, point lookups by `orderId` must probe every bucket.

### 14.4. Salting Does Not Enforce Group-Wide Uniqueness

If business rules dictate **at most one `ACTIVE` subscription per customer**, spreading subscriptions across 8 salts lets two writers check two different buckets and both see “no subscription yet”.

You need a unique guard, atomic owner/counter, or transaction at the **invariant's true scope**, rather than trusting per-bucket checks.

### 14.5. Salts vs. Time Buckets

| Technique | Primary Goal | Typical Weakness |
| --- | --- | --- |
| Time bucket | Bound size and query scope by time | Current bucket still runs hot |
| Hash salt | Spread concurrent writes within one logical group | Fan-out when reading whole group |
| Hybrid `month + salt` | Bound size and spread hot writes | Extra routing dimensions and merging |
| Dedicated shard/tenant | Isolate resources for large groups | Placement management and cost |

---

## 15. Bucketing Is Not the Only Solution

Before splitting a group, pinpoint the bottleneck.

### 15.1. Hot Reads with Light Writes

Fitting options:

- Caches keyed by `(tenantId, customerId, viewVersion)`.
- Materialized read model holding the 20 newest orders.
- Read replicas if supported and freshness SLOs permit.
- Keyset cursor pagination.
- Trimming payloads or field projections.

Salting canonical write data just to fix **hot reads** often complicates queries needlessly.

### 15.2. Hot Writes on One Counter

If every write increments one shared counter, salting it into multiple keys spreads increments, yet reading the total requires aggregating; strict quota invariants break without escrow/guards.

Alternatives:

- Single-writer actor/allocator.
- Batching increments if eventual totals are acceptable.
- Bounded/escrow counters for quotas.
- Event logs with consumer aggregation.
- Resource-level rate limiting/queuing.

### 15.3. Hot Documents from Growing Arrays

A document embedding hundreds of thousands of messages or order events risks hitting document-size caps and heavy write contention. Moving to **bucketed documents or partitioned records** beats adding replicas of the same bloated document.

---

## 16. Embedding vs. Referencing: Intra-Document Locality

Document NoSQL databases offer a dedicated tool: **embedding related data inside one document**.

### 16.1. When Embedding Pays Off

An order and its line items are usually read together:

```json
{
  "_id": "o-2048",
  "tenantId": "t-01",
  "customerId": "c-42",
  "status": "PENDING",
  "items": [
    { "sku": "book-1", "qty": 2, "price": 125000 },
    { "sku": "pen-2", "qty": 1, "price": 20000 }
  ]
}
```

When item counts are reasonably bounded, embedding:

- Returns order details in one document read.
- Avoids joins/lookups to a line-item collection.
- Leverages MongoDB single-document atomicity.
- Snapshots prices at purchase time, decoupling from live product catalog edits.

### 16.2. When Embedding Backfires

Never embed a customer's **entire order history** inside the customer document when orders grow unboundedly:

```json
{
  "_id": "c-42",
  "orders": ["order-1", "order-2", "..."]
}
```

Risks:

- Document grows endlessly.
- Contended updates on the same document.
- Reading a profile drags huge unnecessary payloads.
- Hits document size caps (e.g., MongoDB's 16 MiB BSON limit).
- Partial updates amplify write and index-maintenance cost.

### 16.3. A Balanced Pattern

- **Canonical order document:** order fields plus bounded line items.
- **Customer recent-orders view:** bounded list of newest order summaries.
- **Order events:** separate collection/buckets since events grow indefinitely.
- **Analytics:** separate aggregations/projections by tenant/time.

Colocate what is **routinely read together and bounded in size**—never pack unbounded relationships together.

---

## 17. Canonical Data and Read Models Can Use Different Partition Keys

One clean way to resolve conflicting access patterns is **clean canonical write storage** paired with **query-specific read models**.

```text
Canonical orders (key by orderId)
       |
       +---- change events / outbox / CDC ----+
                                              |
                                              v
                             CustomerRecentOrders
                             key by customerId
                                              |
                                              +--> Q1
       |
       +------------------------------------> MerchantPendingOrders
                                              key by merchantId
                                              |
                                              +--> Q3
```

### 17.1. Benefits

- Q2/Q4 point lookups by `orderId` stay simple.
- Q1 reads the customer view directly.
- Q3 reads the merchant view directly.
- Each projection picks its own key and retention.

### 17.2. Costs

- One canonical mutation triggers multiple projection writes.
- Introduces update lag, duplicate events, and ordering issues.
- Corrupt projections need backfills/replays.
- Consumes extra storage, indexes, and monitoring.
- Must define whether read models tolerate staleness.

### 17.3. Never Use Eventual Projections for Resource Allocation

For example, the merchant pending-orders view can lag. When transitioning order status to prevent double-processing, the write API must verify **canonical state and version**.

Read models speed up **reads**—they never become authoritative commit sources.

### 17.4. Bound View Size

A `customer_recent` view might keep only the 20–100 newest order summaries instead of full history. For deeper history, fall back to the canonical store with a cursor.

Bounding shrinks storage and hot-group update cost.

---

## 18. Cross-Partition Joins and Aggregations: When Is Fan-Out Acceptable?

Not every query needs absolute locality.

### 18.1. Periodic Reporting Queries

Daily/tenant revenue reports can scan partitions and aggregate in batch jobs. Running nightly, there is no reason to cram every order onto one shard just for a daily sum.

### 18.2. Interactive Queries with Tight SLOs

An endpoint with a sub-few-hundred-millisecond p99 called many times per second is sensitive to wide fan-out. Use secondary indexes, read models, or precomputed aggregates.

### 18.3. Fan-Out Can Sometimes Help

A heavy full-dataset aggregation **can finish faster when parallelized** across shards if merging is cheap and cluster headroom exists.

The goal is **eliminating needless fan-out on hot paths**, not outlawing all multi-shard queries.

### 18.4. Mixing OLTP and OLAP Causes Contention

If the same cluster serves order writes and full-scan reports, reporting induces cache churn, disk I/O spikes, and OLTP tail latency.

Dedicated reporting replicas, materialized aggregates, or separate OLAP stores beat warping canonical shard keys for reports.

---

## 19. MongoDB: Shard-Key Example for Customer Locality

MongoDB distributes collections across shards and routes queries via `mongos`. Having a matching shard key **does not guarantee different collections colocate on the same shard**.

> **Lab note:** run sharding commands on a configured test MongoDB sharded cluster. Never reshard or swap shard keys on production collections without a migration plan.

### 19.1. Illustrative Collection

```javascript
const lab = db.getSiblingDB("commerce_locality_lab");

lab.orders.insertMany([
  {
    _id: "o1",
    tenantId: "t1",
    customerId: "c42",
    merchantId: "m1",
    status: "PENDING",
    createdAt: ISODate("2026-11-01T10:00:00Z"),
    total: 100000
  },
  {
    _id: "o2",
    tenantId: "t1",
    customerId: "c42",
    merchantId: "m2",
    status: "PAID",
    createdAt: ISODate("2026-11-02T10:00:00Z"),
    total: 250000
  },
  {
    _id: "o3",
    tenantId: "t1",
    customerId: "c99",
    merchantId: "m1",
    status: "PENDING",
    createdAt: ISODate("2026-11-03T10:00:00Z"),
    total: 50000
  }
]);
```

`ISODate` is a `mongosh` helper, not pure JSON syntax.

### 19.2. Illustrative Index and Shard Key

```javascript
lab.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: 1
});

// Run only on a properly configured sharded cluster
// prepared in the lab for collection sharding.
sh.shardCollection(
  "commerce_locality_lab.orders",
  { tenantId: 1, customerId: 1 }
);
```

In this design, all orders sharing **`(tenantId, customerId)`** share one routing value in the sharded collection. Queries carrying equality predicates on both keys target the matching shard per router metadata.

**Critical limitation:** one customer with massive data under a single shard-key value creates an unsplittable group because the key has no further field to split on. Range sharding cannot split documents sharing the exact full shard key across shards.

### 19.3. Targeted Query Using the Shard Key

```javascript
const q1 = lab.orders
  .find({
    tenantId: "t1",
    customerId: "c42"
  })
  .sort({ createdAt: -1, _id: 1 })
  .limit(20);

printjson(q1.toArray());
```

The compound index supports filtering and ordering, though real plans depend on indexes, cardinality, and version.

### 19.4. Inspecting the Query Plan

```javascript
const plan = lab.orders
  .find({
    tenantId: "t1",
    customerId: "c42"
  })
  .sort({ createdAt: -1, _id: 1 })
  .limit(20)
  .explain("executionStats");

printjson(plan);
```

In `explain`, inspect:

- Whether the query routed to **one or multiple shards**.
- `nReturned` and keys/docs examined where reported.
- Whether an index was used without expensive blocking sorts.
- Whether a cross-shard merge stage ran.
- Latency and efficiency under representative data.

Never guess exact stage names from theory diagrams; `explain` output varies by MongoDB version and plan shape.

### 19.5. Merchant Q3 May Not Target One Shard

```javascript
lab.orders.find({
  tenantId: "t1",
  merchantId: "m1",
  status: "PENDING"
});
```

Because `merchantId` is absent from the shard key, this may query many shards. A per-shard merchant index cuts intra-shard scanning without eliminating fan-out.

### 19.6. Same `tenantId` Across Two Collections Does Not Auto-Colocate

Even if `customers` also shards by `(tenantId, customerId)`, MongoDB **does not guarantee** documents with matching field values across **two different collections** sit on the same physical shard. Chunk placement and migration operate independently per collection.

To avoid cross-collection hops on one request, use embedding, read models, or explicit zone/placement mechanisms with matching guarantees rather than relying on identical shard-key names.

---

## 20. MongoDB: Hashed Sharding and Zone Placement

### 20.1. What Does a Hashed Key Distribute?

A hashed shard key disperses **distinct key values** across shards, reducing risks of sequential growth piling onto a monotonic range.

Conceptual example:

```javascript
sh.shardCollection(
  "commerce_locality_lab.events",
  { eventId: "hashed" }
);
```

Yet hashed sharding by `eventId` scatters one customer's events across many shards; customer queries then need another targeting strategy.

**Hashing balances many distinct keys; it never splits traffic of one hot key if the key stays unchanged.**

### 20.2. Compound Keys and Targetability

You can design compound shard keys containing `tenantId`, `customerId`, `bucket`, or hashed components per product support.

Queries supplying only part of a compound key may target a **subset of shards**, not always one shard. Verify empirically with `explain`.

### 20.3. Zone Sharding: Geographic/Tenant Locality

MongoDB lets you bind **zones** to key ranges and allocate data onto shards tagged with those zones.

Use cases:

- EU tenants requiring data within permitted regions.
- VIP tenants needing dedicated capacity.
- Business lines needing locality control.

Still, zone sharding depends on shard-key ranges, shard assignments, and migrations. It neither turns cross-collection joins into local joins nor replaces transactions, backups, or replica fault tolerance.

### 20.4. Shard Keys Have Long-Lived Impact

A poor shard key yields bad distribution, `scatter-gather`, and rigid schemas/APIs. Some MongoDB versions support **resharding**, yet it is a heavy live migration under load—not an excuse to skip workload analysis.

---

## 21. Cassandra: Co-Partitioning via Partition Keys

Cassandra stores wide-column tables using a **partition key** and **clustering columns**.

The partition key selects the logical partition; clustering columns order rows inside that partition.

### 21.1. Orders by Customer and Bucket

```sql
CREATE TABLE orders_by_customer_bucket (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

Breakdown:

- `(tenant_id, customer_id, month_bucket)` is the **composite partition key**.
- `created_at` and `order_id` are clustering columns.
- Rows inside one partition follow clustering order.
- Queries specifying the full partition key target that partition.

### 21.2. Querying Latest Orders

```sql
SELECT order_id, status, total, created_at
FROM orders_by_customer_bucket
WHERE tenant_id = 't1'
  AND customer_id = 'c42'
  AND month_bucket = '2026-11'
LIMIT 20;
```

If the current month's bucket holds fewer than 20 orders, the app queries the previous month and merges chronologically—**bounded, intentional fan-out**.

### 21.3. Never Arbitrarily Query Merchants Using This Table

A query providing only `merchant_id` lacks the required partition key. Never treat Cassandra like a relational store running arbitrary `ALLOW FILTERING` queries under heavy loads.

Instead, build a second query table:

```sql
CREATE TABLE pending_orders_by_merchant_bucket (
    tenant_id text,
    merchant_id text,
    day_bucket text,
    created_at timestamp,
    order_id uuid,
    customer_id text,
    PRIMARY KEY (
        (tenant_id, merchant_id, day_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

Then the app synchronizes both access-pattern tables, handles retries and idempotency, and cleans up orders once no longer `PENDING`.

### 21.4. Cassandra Batches Do Not Replace Multi-Partition Serializable Transactions

Maintaining two query tables does not give updates across two partitions a SQL-style serializable transaction. Understand Cassandra batch semantics, LWTs/conditionals, and failure/retry behavior within supported scopes.

**Sharing a partition gives query locality, not automatic atomicity or serializability across multiple records.**

### 21.5. Partition Size and Repairs

Oversized partitions hurt reads, compaction, tombstones, and repair/streaming during node failures. Cassandra schemas must bound partition size from day one.

---

## 22. DynamoDB: Item Collections and Single-Table Access Patterns

In DynamoDB, tables use a **partition key** (and optional **sort key**). `Query` shines when the partition key is known alongside appropriate sort-key conditions.

### 22.1. Modeling Around Customer

Example items:

```json
{
  "PK": "TENANT#t1#CUSTOMER#c42",
  "SK": "PROFILE",
  "displayName": "Lan"
}
```

```json
{
  "PK": "TENANT#t1#CUSTOMER#c42",
  "SK": "ORDER#2026-11-14T10:00:00Z#o2048",
  "status": "PAID",
  "total": 250000
}
```

Goal: read a customer's profile and order summaries via access patterns sharing the same `PK`.

### 22.2. Querying Newest Orders

Conceptual `Query` API:

```text
PK = TENANT#t1#CUSTOMER#c42
SK begins_with ORDER#
ScanIndexForward = false
Limit = 20
```

With ISO UTC sort keys ordered chronologically under a shared prefix, reverse order returns newest items first.

**`Limit` bounds items evaluated per API call**; never assume a filtered `Query` always returns 20 items on the first page. Handle pagination and filter semantics properly.

### 22.3. Logical Locality vs. Partition Splits

Sharing `PK` enables item-collection `Query` calls, while the managed service adjusts physical partitions and adaptive capacity internally. Never build correctness on assuming items sharing a `PK` stay on the exact same physical machine forever.

### 22.4. Hot Partition Keys

If one customer generates tens of thousands of writes/s, a bare PK bottlenecks against service/workload limits. Bucket or write-shard:

```text
PK = TENANT#t1#CUSTOMER#c42#BUCKET#2026-11#SALT#3
```

In return, reading all orders for that customer queries multiple keys and merges.

### 22.5. GSIs Solve Alternate Queries at a Cost

A Global Secondary Index serves merchant/status access patterns. Still, weigh GSI consistency, write amplification, projections, capacity, and separate hot keys.

**Indexes are not free**, and GSI results do not guarantee read-your-writes or full transaction consistency like base-table point reads.

---

## 23. Redis Cluster: Shared Hash Tags for the Same Slot

Redis Cluster divides the keyspace into **hash slots**. Keys sharing identical `{...}` substrings hash to the same slot per Redis Cluster rules.

Example:

```redis
HSET order:{t1-c42}:o2048 status PAID
HSET order:{t1-c42}:o2049 status PENDING
SET profile:{t1-c42} "Lan"
```

All keys with hash tag `{t1-c42}` share one slot.

### 23.1. How Does This Locality Help?

- Multi-key commands restricted to one slot in Redis Cluster work cleanly across related keys.
- Routing to the slot owner is straightforward.
- Multi-key scripts/transactions requiring same-slot keys satisfy API rules.

### 23.2. The Cost

If a tenant/customer is super hot, every key sharing that tag **overloads one slot owner**. Adding Redis nodes cannot split **one hot slot** into multiple slots.

### 23.3. Splitting by Bucket/Salt

```redis
HSET order:{t1-c42-b0}:o2048 status PAID
HSET order:{t1-c42-b1}:o2049 status PENDING
```

This lets keys spread across slots, though multi-key commands spanning both buckets lose same-slot support in Redis Cluster.

**Redis hash tags clearly exemplify trading multi-key locality for load dispersion.**

---

## 24. Indexes, Routing Metadata, and Lookup Tables

When an API lacks the shard key, several options exist:

### 24.1. Require the Shard Key in the API

Example:

```text
GET /tenants/t1/customers/c42/orders/o2048
```

Easy to route, yet exposes structure and demands authorization checks; never trust a client-supplied `customerId` without verifying tenant ownership.

### 24.2. Store a Mapping from Global ID to Routing Key

```text
orderId -> tenantId + customerId + bucket
```

Pros: point lookups route cleanly without broadcasting.

Trade-offs:

- Lookup service/index adds latency.
- Mapping must stay consistent with orders.
- Data moves may need redirects/versions.
- Can become a hot mapping or SPOF if poorly built.

### 24.3. Secondary Indexes

Merchant/status indexes accelerate queries. Distinguish:

- **Local secondary indexes:** managed within each shard/partition scope per engine.
- **Global secondary indexes:** alternate access axes that may be re-partitioned.
- **Index replicas / read models:** potentially updated asynchronously.

Names and guarantees differ across products. MongoDB, DynamoDB, and Cassandra do not share identical GSI semantics.

### 24.4. Observe Actual Query Routing

Never see an index and assume the query targets one shard. Verify **actual shards/partitions queried** and bytes merged.

---

## 25. Does Sharing a Shard Simplify Transactions?

Sometimes, not automatically.

### 25.1. Single Document

MongoDB guarantees single-document atomicity. If an invariant fits inside one document with a conditional update, avoid multi-document transactions.

Example:

```javascript
db.inventory.updateOne(
  {
    _id: "sku-1",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1 }
  }
);
```

### 25.2. Multiple Documents on the Same Shard

Some engines support multi-document transactions within supported scopes, yet **merely sharing a shard does not turn them into a single atomic document update**.

Check commit protocols, isolation, read/write concerns, and retries.

### 25.3. Multiple Partitions in One Group

Cassandra, Redis Cluster, and DynamoDB carry distinct transaction semantics. “Same partition key” cuts cost without automatically giving general SQL ACID transactions across arbitrary items.

### 25.4. Write Skew

Two transactions both reading a set of on-call doctors and updating different records can violate “at least one doctor on duty” under snapshot isolation.

Colocation cuts network cost; **it does not upgrade isolation to serializable**. Use shared guards, conditional writes, serializable transactions where supported, or remodel the invariant.

---

## 26. Rebalancing: Moving Partitions vs. Splitting a Hot Partition

### 26.1. What Does Rebalancing Help?

When Shard A holds more partitions than B, a rebalancer moves some partitions/chunks to B:

```text
Before:
  Shard A: P1 P2 P3 P4
  Shard B: P5

After:
  Shard A: P1 P2
  Shard B: P3 P4 P5
```

This reduces skew when load spans **many independent partitions**.

### 26.2. Rebalancing Does Not Fix an Unsplittable Hot Key

```text
Shard A: P_hot = 80% of total traffic
Shard B: small partitions
```

Moving `P_hot` to B only **relocates the bottleneck from A to B** without removing the 80% load.

You must change the data model, salt/bucket, cache, queue, or scale the owner's capacity.

### 26.3. Live Resharding Carries Real Cost

Changing shard keys can require:

- Creating/copying data under the new key.
- Capturing and replaying mutations during copy.
- Versioned route cutovers.
- Integrity and uniqueness verification.
- Handling coexisting old/new keys.
- Temporary storage/network spikes.
- Rollback planning.

This is a major migration, never a free metadata edit.

---

## 27. Locality and Failure Domains: Never Pack All Physical Replicas Together

A common misunderstanding:

> “Orders and customers need to stay close, so put everything on one machine.”

In replicated NoSQL, logical data can share one shard/partition while maintaining **multiple replicas across distinct AZs**.

```text
Logical partition:
  tenant=t1, customer=c42
             |
             v
       Replica group
       /     |      \
      v      v       v
    AZ-A   AZ-B     AZ-C
```

Clients or coordinators pick replicas per read concern, locality, and cluster health.

### 27.1. Which Region to Read From?

If a customer is in Asia while the canonical write owner is in Europe:

- Read replicas in Asia cut read latency.
- “Immediate latest” reads may still route to Europe or wait on session versions.
- Transactional writes may round-trip to the European authority.
- Active-active writes introduce conflicts and global-invariant challenges.

### 27.2. Tenant Data Residency

If a tenant must store data inside one country/region, placement, backups, and read models must all obey that boundary.

Keeping **only the canonical document** in the right region fails if search indexes, logs, backups, or caches leak elsewhere.

### 27.3. Failure Domains and Load Distribution Can Clash

Pinning a very hot group to a dedicated shard/AZ for isolation can overload that zone. Size capacity and scaling headroom within allowed regions rather than chasing low latency across prohibited locations.

---

## 28. Quantifying Fan-Out, Skew, and Read-Model Cost

### 28.1. Fan-Out Ratio

A practical gauge:

\[
F = \text{shards/partitions contacted per request}.
\]

Track the full distribution of \(F\), not just the mean: high p95/p99 fan-out highlights problematic queries.

Hypothetical comparison:

| Query | Customer-Partition Option | `orderId`-Partition Option |
| --- | --- | --- |
| Q1: latest orders by customer | ~1 logical partition if unbucketed | Potentially many shards or needs a view |
| Q2: order by ID | Needs customer routing lookup | ~1 with full shard key |
| Q3: merchant pending | May fan out | May fan out |
| Q5: daily revenue | Many partitions | Many partitions |

These descriptions are directional; measure actual shards contacted.

### 28.2. Merge Cost

To get the 20 newest records from 8 salted partitions, a simple strategy pulls up to 20 per partition and merges.

Without complex filters, the app may receive up to \(8\times20=160\) candidate records to pick the top 20. That is an **upper bound for the illustrated simple strategy**, not a universal number every system sends.

Use deterministic tie-breakers like `(createdAt, orderId)` to avoid pagination skips/duplicates.

### 28.3. Projection Write Amplification

Suppose each order mutation also updates:

1. Canonical orders.
2. Customer recent view.
3. Merchant pending view.
4. Analytics event stream.

One logical operation triggers multiple writes with varying network/storage costs. Avoid assuming a literal 4× factor: batching, status-conditional updates, index maintenance, and retries all shift real amplification.

**Faster reads via materialization usually trade off write amplification and eventual consistency.**

### 28.4. Tail Latency and Overloaded Shards

Measure:

- p50/p95/p99 per query.
- QPS and throughput per shard.
- CPU, memory, disk IOPS, and network per shard.
- Load on the top 1% of partition keys.
- Slow-query ratio and fan-out width.
- Migration/compaction/write stalls.
- Replication lag and write concerns.
- Cost per successful request.

Never judge a shard key healthy solely from aggregate cluster throughput.

---

## 29. Experiments Comparing Strategies

Design evaluations should use **representative workloads and data distributions**.

### 29.1. Three Options

- **A — Customer-local:** key `(tenantId, customerId)`.
- **B — Customer-time bucket:** key `(tenantId, customerId, monthBucket)`.
- **C — Order-global + projections:** canonical key `(tenantId, orderId)`; separate Q1/Q3 views.

### 29.2. Test Dataset

Must include:

- Many small tenants and a few giant ones.
- Ultra-hot customers and merchants.
- Uneven hourly/daily order rates.
- A few customers with millions of historical orders.
- Varying line-item sizes across new and old orders.
- Continuous status updates, deletes/TTLs if applicable.
- Flash-sale bursts.
- Enough volume to span many real partitions/shards.

Never seed 1,000 uniform orders and assume production won't run hot.

### 29.3. Trial Workload

| Query | What to Measure |
| --- | --- |
| Q1 latest 20 | p95/p99, fan-out, records scanned/returned |
| Q2 by ID | Hops, lookup latency, targeting success |
| Q3 merchant pending | Shards touched, sort/merge cost |
| Q4 status update | Contention, write latency, projection impact |
| Q5 aggregation | Shuffle/scan cost, workload isolation |
| Burst hot customer | Max per-shard load, write stalls |
| Failover/rebalance | Recovery time, routing errors, consistency |

### 29.4. Result Matrix

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Q1 latency p99 | Measure | Measure | Measure |
| Q2 latency p99 | Measure | Measure | Measure |
| Q3 latency p99 | Measure | Measure | Measure |
| Max hot-partition load | Measure | Measure | Measure |
| Largest partition size | Measure | Measure | Measure |
| Shards touched per request | Measure | Measure | Measure |
| Projection lag | N/A if absent | N/A if absent | Measure |
| Write amplification | Measure | Measure | Measure |
| Disk/index/network cost | Measure | Measure | Measure |
| Recovery/rebalance impact | Measure | Measure | Measure |

Never fill in fake numbers before benchmarking. Results also depend on hardware, versions, compression, indexes, SLOs, and shard counts.

---

## 30. Deciding with a Weighted Scorecard

Suppose Q1 is 55% of requests, Q2 25%, Q3 15%, Q5 5%—**illustrative weights**.

A simple model:

\[
C_{\text{read}}
=
0.55 C_{Q1}
+
0.25 C_{Q2}
+
0.15 C_{Q3}
+
0.05 C_{Q5}.
\]

where \(C_{Qi}\) can be normalized latency, compute cost, or network hops—using **one consistent unit**.

Never pick the lowest score **while violating hard constraints**:

- Q1 p99 must stay under its SLO.
- No logical partition may exceed size limits.
- Zero duplicate confirmed seats.
- Tenant data stays in its designated region.
- Cluster survives one AZ failure per contract.
- Projection lag stays within authorization bounds.

Good choices **satisfy every mandatory constraint first**, then optimize cost/latency within the feasible space.

### 30.1. Conclusions Can Differ by Tenant

For small tenants, Option A works nicely. For huge tenants, B or C balances better.

A **tiered routing strategy** can help:

```text
Small tenant -> customer-local partition
Large tenant -> customer + bucket
Hot merchant -> dedicated read model / capacity
```

Yet multi-tier strategies add migration, routing-metadata, and operational complexity. Tier only when measured gains justify it.

---

## 31. Migrating from Locality to Dispersion on Live Systems

Suppose `c42`'s orders initially shared one partition, and now `c42` runs too hot. We want to bucket them.

### 31.1. Never Just Swap the Hash Function in Code

If the router switches from:

```text
oldKey = (tenantId, customerId)
```

to:

```text
newKey = (tenantId, customerId, monthBucket, salt)
```

older data still sits in the old layout. New requests using only the new key **fail to find historical records**.

### 31.2. Conceptual Migration Workflow

1. Define the new key layout and affected queries.
2. Create versioned routing metadata for the new schema.
3. Provision new collections/tables/partitions/indexes.
4. Snapshot/backfill existing data at a consistent point.
5. Capture deltas during backfill via CDC/outbox/logs or native engine mechanisms.
6. Use stable operation IDs to prevent duplicate writes.
7. Verify counts, checksums, or reconciliations against the same snapshot.
8. Canary read routing gradually by version.
9. Flip write authority at a controlled cutover point.
10. Keep a rollback/dual-read window if supported.
11. Confirm zero requests still hit the old layout.
12. Purge old data only after backups and validation pass.

### 31.3. Dual Writes Are Not Automatically Atomic

Writing to both old and new layouts can produce:

```text
Write old: SUCCESS
Write new: TIMEOUT
```

Without a system-wide transaction, you need outbox/CDC, log replays, idempotency, and reconciliation. **Never issue two consecutive `updateOne` calls and call it a safe transactional migration.**

### 31.4. Cutovers Must Enforce Versioning

Some requests still hold old routing metadata while others use the new layout. Without versions/fencing or redirects, writes split across two places.

Use a cutover protocol aligned with the engine and app, never an instant uncoordinated config flip.

---

## 32. Common Design Mistakes

### 32.1. “Using `tenantId` guarantees locality and even load.”

No. Large tenants run hot; compound keys can spread one tenant across shards; verify queries and placement.

### 32.2. “Hashing the key eliminates hot partitions.”

No. Hashing spreads distinct keys; one hot key stays hot.

### 32.3. “A large tenant must fit entirely on one shard.”

Not necessarily. Evaluate bucketing, subpartitioning, dedicated resources, and actual locality needs.

### 32.4. “Same shard key in two collections puts them on the same shard.”

Not universally true. In MongoDB, collection placement is managed independently.

### 32.5. “Proximity means one host—no cross-AZ replicas needed.”

Wrong. Logical locality and physical fault tolerance are independent goals.

### 32.6. “Indexes stop queries from doing scatter-gather.”

Not always. Local indexes speed intra-shard work, while routers still pick shards.

### 32.7. “Bigger documents are always better because they avoid joins.”

Wrong. Bloated documents hit size limits, write contention, and read overhead.

### 32.8. “Time bucketing always fixes hot writes.”

Not when all new writes hammer the current bucket. Salting, queues, or batching may still be needed.

### 32.9. “Salting has zero read cost.”

Wrong. Whole-group queries must fan out across salts and merge.

### 32.10. “Colocation automatically makes multi-record transactions right.”

No. Atomicity/isolation scopes depend on the database; write skew and duplicate operations still need guards.

### 32.11. “Materialized views always return the latest value.”

Not when updated asynchronously; enforce freshness SLOs and source revalidation for critical decisions.

### 32.12. “Rebalancers automatically split an unsplittable hot partition.”

No. Moving a hot partition merely relocates the bottleneck unless layout changes.

### 32.13. “Even record counts mean even load.”

No. A customer with 10 records and 30,000 reads/s runs hotter than one with a million rarely read records.

### 32.14. “Q1 is fast, so the whole system is optimal.”

No. Q2, Q3, writes, background jobs, and repairs/rebalances may suffer.

### 32.15. “You can change shard keys without migrating.”

No. Key changes affect physical data, API routing, indexes, and read-model consistency.

### 32.16. “Adding replicas raises write throughput for one partition.”

Not automatically. Replication adds copies and potentially read capacity; writes to one logical partition still obey the engine's authority/consensus/owner ceiling.

### 32.17. “Multi-node clusters have no noisy neighbors.”

No. A hot tenant can saturate a shard, network link, cache, or shared service.

### 32.18. “Same-region data guarantees read-after-write.”

No. Intra-region replicas can still lag; pick session/read consistency explicitly.

---

## 33. Practice Exercises

### Exercise 1: Identify Access Patterns

70% of requests fetch a customer's 20 newest orders, 20% fetch order details, and 10% run tenant-wide reports.

**Question:** Which locality axis should be evaluated first?

**Hint:** Customer access patterns dominate, yet check customer load skew and Q2 requirements.

### Exercise 2: Pick a Partition Key

With order fields `tenantId`, `customerId`, `orderId`, `createdAt`, propose two shard keys and state trade-offs for Q1/Q2.

**Hint:** `(tenantId, customerId)` vs. `(tenantId, orderId)`.

### Exercise 3: Hot Tenant

One tenant generates 60% of write traffic, and all its orders sit in one unsplittable partition.

**Question:** Does scaling the cluster from 3 to 10 nodes solve this completely?

**Hint:** Not if the hot partition still funnels through one owner/serialization point.

### Exercise 4: Split by Bucket

A customer accumulates orders over 5 years. Compare partitioning by customer vs. `(customer, month)`.

**Hint:** Month bounds partition size at the cost of historical fan-out.

### Exercise 5: Hot Current Bucket

The current month's bucket receives 90% of a customer's writes. What can you do?

**Hint:** Salt by `orderId`, shrink time buckets, batch/queue, or split workloads as needed.

### Exercise 6: Fan-Out

A latest-20 query across 8 salts pulls up to 20 candidates per salt. What is the maximum candidate count in the simple strategy?

**Hint:** 160 before merging/deduplicating.

### Exercise 7: Calculate Skew

Three shards take 48,000, 6,000, and 6,000 req/s. Compute mean load and `SkewRatio`.

**Hint:** Mean 20,000; `max/avg = 2.4`.

### Exercise 8: Same Shard Key, Different Collections

Both `orders` and `customers` use `(tenantId, customerId)`. Does MongoDB guarantee documents for the same customer sit on the same shard across both collections?

**Hint:** No. Per-collection placement is not linked merely by sharing key names.

### Exercise 9: MongoDB Query Targeting

A collection shards on `(tenantId, customerId)`. Compare a query supplying both fields vs. one supplying only `merchantId`.

**Hint:** Queries with full shard keys route narrowly; merchant-only queries scatter.

### Exercise 10: Cassandra

Table `orders_by_customer_bucket` uses `PK ((tenant, customer, month), createdAt, orderId)`. To find all `PENDING` orders of a merchant, what should you do?

**Hint:** Build a merchant/status table or read model rather than querying without the partition key.

### Exercise 11: Redis Cluster

Two keys share hash tag `{c42}` and sit in the same slot. If `c42` runs super hot, what is the risk?

**Hint:** Hot slot owner; splitting tags disperses load while complicating cross-slot multi-key commands.

### Exercise 12: DynamoDB

Partitioning by customer makes querying latest orders efficient. Why must you not assume all items of a customer live on one physical host forever?

**Hint:** The service manages internal partitions and adaptive capacity; build around API semantics, not fixed hosts.

### Exercise 13: Eventual Read Models

A merchant pending view lags by 5 seconds. Can you use that view as proof an order hasn't been processed before transitioning its status again?

**Hint:** No. Revalidate canonical state with conditional writes/versions.

### Exercise 14: Business Invariants

Two subscriptions for one customer hit two different salted partitions. Each transaction sees no `ACTIVE` subscription in its own bucket.

**Question:** What must be guarded?

**Hint:** Enforce uniqueness/guards across the entire logical customer, not per salt.

### Exercise 15: Resharding

Switching from `(tenantId, customerId)` to `(tenantId, customerId, monthBucket)` by updating routers before backfilling—what are the risks?

**Hint:** Old records vanish from lookups, dual-write/routing split-brain; use versioned migrations and cutovers.

### Exercise 16: Locality and Failover

All related orders sit in one logical shard with 3 replicas across 3 AZs. Why can you get both locality and AZ fault tolerance?

**Hint:** The logical partition shares routing while physical replicas spread across failure domains.

### Exercise 17: Tenant-Wide Reports

Revenue reports run nightly and scan many partitions. Must you force all canonical orders onto one tenant shard?

**Hint:** No. Batch/OLAP/aggregate projections fit better.

### Exercise 18: Embedding Limits

A customer document embeds millions of order objects and updates continuously. What are the risks?

**Hint:** Size caps, contention, write amplification, and bloated reads. Switch to bounded views + separate order records.

### Exercise 19: Testing Three Options

Propose 5 metrics to compare customer-local, customer-bucket, and `orderId` + projections.

**Hint:** Q1/Q2 p99, fan-out, hot-shard load, partition size, projection lag/cost.

### Exercise 20: Real-World Design

A chat system has 100,000 rooms, yet one livestream room generates 60% of messages. Design two tiers:
- Normal rooms keep messages in a single room partition.
- Hot rooms split messages by time bucket and salt.

**Hint:** Analyze message ordering, pagination, read fan-out, merge logic, idempotency, and per-room load.

---

## 34. Design Workflow and Implementation Checklist

### Phase A — Define the Workload

1. List actual query and write paths.
2. Attach frequencies, latency SLOs, return shapes, and consistency levels.
3. Identify which entity relationships must be read together.
4. Check whether queries carry full routing keys.
5. Measure tenant/customer/merchant distributions and hot keys—never rely on averages alone.

### Phase B — Choose Logical Partitions

6. Pick one or a few candidate partition keys.
7. Estimate maximum sizes and read/write QPS per partition.
8. Check whether logical groups can split into time buckets/salts.
9. Bound fan-out width for every access pattern.
10. Weigh embedding/bounded documents against referencing.
11. Add read models and secondary indexes for secondary query axes.

### Phase C — Protect Correctness

12. Document business invariants and authoritative write sources.
13. Verify the engine's real atomicity/isolation scopes.
14. Use unique/conditional writes, guards, or transactions where needed.
15. Handle retries, idempotency, and projection event ordering.
16. Verify multi-tenant data never leaks across scopes/permissions.
17. Ensure failure-domain placement and replica consistency meet SLOs.

### Phase D — Measure and Operate

18. Seed datasets with heavy tails/hot keys across multiple days/months.
19. Run Q1–Q6 alongside representative writes and background jobs.
20. Measure p50/p95/p99, fan-out, partitions touched, load imbalance, and storage cost.
21. Monitor read-model lag, CDC backlogs, and index readiness.
22. Test controlled failovers, rebalancing, and resharding.
23. Prepare migration paths for when a tenant outgrows initial sizing.
24. Ship an option only when it **upholds invariants and SLOs** with growth headroom.

### Final Decision Table

| Workload Trait | Worth Considering | Watch Out For |
| --- | --- | --- |
| Small records always read together | Embed / bounded document | Prevent unbounded document growth |
| Customers read history heavily | Customer partition or bucket | Hot customers, partition size |
| Hot writer on one customer | Salts/hybrid buckets, queues, or dedicated capacity | Read fan-out, global invariants |
| Point lookups mostly by `orderId` | Partition by `orderId` | Customer/merchant lists need indexes/views |
| Queries along many conflicting axes | Canonical + query-specific projections | Eventual lag, write amplification |
| System-wide batch queries | Distributed aggregations / OLAP | Never block OLTP |
| Tenant needs residency or dedicated tier | Aligned zone/region placement | Cost, failover, and workload skew |
| Atomic single-object updates | Single document/item + condition | Retries and idempotency |
| Multi-partition uniqueness | Global guards / unique authorities / supported txns | Locality alone does not enforce uniqueness |
| Adding shards to fix a hot key | Check partition limits first | Rebalancing may just move the hotspot |

**Conclusion:** Colocating related data speeds up reads, simplifies routing, and reduces fan-out. Yet that same concentration risks **hot partitions, noisy neighbors, and scaling ceilings**. Choose locality around **critical access patterns**, bound per-partition size and load, and apply **bucketing, salting, read models, and placement** whenever dispersion is needed. Never equate **same shard** with **domain-correct transactions**, nor **same logical key** with **permanent physical host**. A resilient sharding design **routes intentionally, measures skew, preserves invariants, and migrates layouts safely as workloads grow**.
