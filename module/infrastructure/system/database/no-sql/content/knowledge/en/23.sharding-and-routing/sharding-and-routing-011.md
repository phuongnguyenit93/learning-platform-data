# Tenant-Based Sharding and Heavily Skewed Tenant Sizes

A multi-tenant SaaS application often starts with a simple model: every record carries a `tenantId` field, and the system partitions data by `tenantId`. This is convenient because most queries stay within a single customer, keeping related data together and reducing cross-shard queries.

However, as scale grows, tenants rarely have uniform sizes or traffic. One business stores only a few hundred invoices per month; another generates hundreds of millions of events, thousands of concurrent users, and bursty batch writes. If each `tenantId` is placed whole inside one partition/shard, **a massive tenant can consume too much storage or create a hot partition**, even if total tenant count is distributed evenly.

The design problem is therefore not merely “which shard to hash `tenantId` onto”, but:

- Which units need to be placed together to read and write efficiently?
- How should **small, medium, and massive tenants** be allocated resources differently?
- As a tenant grows, can we **split data inside the tenant** without breaking security boundaries and correctness?
- How does the router find the right location when a tenant moves clusters, changes regions, or adds buckets?
- How are transactions, unique constraints, time-based queries, and tenant-wide counts affected?
- How should migrations run without losing or duplicating acknowledged writes?

This lesson belongs to the **Sharding and Routing** chapter of Database No SQL. We will cover skewed load models, partition-key selection, virtual buckets, tenant directories, and large-tenant isolation strategies, followed by NoSQL examples, Java code, online migration workflows, and operational testing.

> **Note:** `partition`, `shard`, `partition key`, `tenant database`, and `routing` do not mean the exact same thing in every product. MongoDB, DynamoDB, Cosmos DB for NoSQL, Cassandra/ScyllaDB, and other systems differ in how they form logical/physical partitions, size limits, transaction scopes, rebalancing, and adaptive capacity. The numbers and schemas below are illustrative; before deploying, verify the exact version, topology, SKU, quotas, and contract of your chosen product.

## 1. Clarifying the Concepts

A **tenant** is a customer or organizational unit with its own data boundary, access controls, configuration, lifecycle, and sometimes storage region. It may represent a company, workspace, or enterprise account.

A **multi-tenant data model** is how multiple tenants share infrastructure while remaining logically separated and, when needed, resource- or physically isolated.

A **partition key** is the value the database or application uses to identify a data group / storage unit and distribute load.

A **logical partition** is a group of records sharing a logical key in systems that use this concept. One logical partition does not necessarily equal one physical partition.

A **shard/physical partition** is the infrastructure unit storing data and serving load; one shard can hold many tenants or many logical buckets.

**Tenant routing** is locating the right cluster, database, shard, and bucket for a request belonging to a given tenant.

A **whale tenant** is an unusually large tenant compared to the rest; distinguish “large in storage” from “hot in traffic”.

**Noisy neighbor** is the condition where one tenant consumes excessive CPU, IO, memory, connections, or capacity, degrading other tenants despite logical data separation.

### 1.1. Three Routing Layers That Must Not Be Mixed

~~~mermaid
flowchart TD
    REQ["Request with authenticated tenant"] --> DIR["Tenant Directory / Placement policy"]
    DIR --> POOL["Select cluster or shard pool"]
    POOL --> BUCKET["Compute bucket/partition by entity"]
    BUCKET --> DB["Read/write on authoritative owner"]
~~~

A tenant directory may pick the **cluster or region**; a bucket function picks **the slice inside the tenant**; the database partitioner picks **physical placement**. Folding all three responsibilities into `hash(tenantId) % N` makes future scaling or migration much harder.

### 1.2. Separated Data Does Not Mean Isolated Resources

Two tenants may reside in two distinct logical partitions while still sharing the same physical node, CPU, IO, or quota. “Already sharded” does not prove “each tenant is guaranteed independent performance”.

### 1.3. Tenant Boundaries Need Not Equal Transaction Boundaries

An enterprise's full dataset can span millions of orders. You rarely need—and usually cannot sustain—one transaction spanning the entire enterprise. The right transaction boundary is usually a **small aggregate** like an Order, Wallet, or Inventory reservation; the tenant is merely an **authorization and routing** layer.

## 2. Why Are Tenant Distributions Usually Skewed?

Example platform with 10,000 tenants:

| Tier | Tenant Count | Data per Tenant | Average Load per Tenant |
|---|---:|---:|---:|
| Small | 9,950 | 0.1 GiB | 2 requests/s |
| Medium | 49 | 20 GiB | 200 requests/s |
| Whale | 1 | 2,048 GiB | 10,000 requests/s |

These numbers are **illustrative assumptions**, not stats from any real product. Even as a single whale, it holds over 2 TiB of data and generates 10,000 requests/s—on par with many medium tenants combined. Distributing solely by tenant count can overload the shard hosting the whale while shards holding small tenants sit idle.

### 2.1. Size and Heat Are Two Independent Axes

A tenant with **3 TiB of rarely accessed historical data** differs from a tenant with **20 GiB yet 50,000 writes/s**. Optimization differs:

| Axis | How to Measure? | Limits Potentially Hit |
|---|---|---|
| Data size | GiB/TiB, document/item counts | Capacity, compaction, backup/restore |
| Read rate | Reads/s, throughput, cache hit rate | CPU, IO, connections |
| Write rate | Writes/s, write bytes/s | WAL, replication, hot partitions |
| Peak/burst | p95/p99 load over time windows | Throttling, retry storms |
| Hot-key share | % traffic hitting hottest key | Single-key contention |
| Growth rate | GiB/day, documents/day | Early partition-limit exhaustion |
| Query fan-out | Buckets/shards per query | Latency and cost |
| Recovery cost | Backfill, reindex, failover duration | RTO, redundancy |

A “large but cold” whale may need storage/retention tiering. A “small but hot” whale needs write-traffic dispersion or per-entity hotspot handling.

### 2.2. Do Not Look Only at Averages

Evaluating tenants by average QPS misses a tenant submitting a giant import file or running a 15-minute flash sale. Measure **per-tenant peaks, top-N tenants, write share on hot keys, and inter-shard skew**.

### 2.3. Data-Size Skew Differs from Key Skew

A tenant with 100 million evenly spread Orders can partition by `OrderId`. Yet if every Order updates a shared `TenantTotalCounter`, that counter remains a hotspot. **Sharding child records does not automatically shard shared invariants or shared state.**

## 3. Simple Model: One Tenant Routed to One Shard

A familiar formula:

~~~text
shard = hash(tenantId) modulo shardCount
~~~

Example:

~~~text
Tenant A -> Shard 1
Tenant B -> Shard 3
Tenant C -> Shard 2
Tenant WHALE -> Shard 1
Tenant D -> Shard 4
~~~

Pros:

- Fast lookup from `tenantId`.
- Queries filtering by `tenantId` route easily to one place.
- Certain tenant-local calculations/transactions can leverage locality if supported by the API.
- Per-tenant data isolation and operations are relatively clean.

Cons:

- If a whale sits on Shard 1, all its data and writes concentrate on one shard.
- Small tenants sharing that shard suffer noisy neighbors.
- Increasing `shardCount` in modulo forces moving many tenants.
- One physical shard's capacity/throughput becomes the ceiling on any tenant's size.

### 3.1. Evenly Hashing `tenantId` Does Not Mean Even Load

Suppose 100 tenants hash across 10 shards. Tenant counts per shard match closely, yet if one tenant drives 60% of write throughput, its shard still overloads.

Hashing distributes **keys** fairly evenly; it never equalizes **key weights** when weights are heavily skewed.

### 3.2. Consistent Hashing Does Not Automatically Cure Whales

Consistent hashing shrinks the number of **tenants changing shards when nodes join/leave** compared to direct modulo hashing. Yet if each tenant remains an indivisible unit, a whale still sits on one owner and exceeds that node's capacity.

The fix is finer placement granularity: **virtual buckets inside a tenant**, or moving large tenants onto dedicated resources.

### 3.3. When One-Tenant–One-Shard Works Well

If most tenants are small, all stay well below one shard's size/load ceiling, tenant-local queries dominate, and whales are rare, this model is simple, cheap, and fitting. Do not introduce multi-bucket fan-out before it is needed.

## 4. Separating Tenant Placement from Entity Partitioning

A flexible architecture separates:

1. **Placement:** which pool/cluster does this tenant belong to?
2. **Partitioning:** into how many buckets is the tenant's data split, and which bucket holds a given entity?
3. **Physical mapping:** which physical shard/partition hosts each bucket?

~~~mermaid
flowchart TD
    A["Small tenant A"] --> P["Shared Pool"]
    B["Medium tenant B"] --> P
    C["Whale tenant C"] --> D["Dedicated Pool"]
    P --> S1["Shard 1"]
    P --> S2["Shard 2"]
    D --> C0["C/Bucket 0..15"]
    D --> C1["C/Bucket 16..31"]
    D --> C2["C/Bucket 32..63"]
~~~

Moving a large tenant to a dedicated pool and splitting it into buckets are **two distinct decisions**. Moving a whale onto a beefier server cures noisy-neighbor interference yet still hits single-partition limits; splitting into buckets spreads data distribution without isolating resources if buckets share nodes.

### 4.1. Routing Granularity

| Routing Unit | What You Gain | What You Lose |
|---|---|---|
| `tenantId` | Simple tenant-local queries | Cannot split a whale internally |
| `(tenantId, timeBucket)` | Time-based management and retention | Multi-month queries fan out |
| `(tenantId, entityBucket)` | Spreads entities inside a tenant | Tenant-wide lists must fan out and merge |
| `(tenantId, aggregateId)` | Great spread when IDs vary | Tenant queries need indexes/read models |
| Dedicated cluster per whale | Cost and operational isolation | Base infrastructure cost and migrations |
| Hybrid | Tier-by-tier flexibility | More complex router/control plane |

## 5. Choosing Partition Keys from Access Paths

Never pick shard keys for pretty key strings. List primary queries:

~~~text
1. GET Order by (tenantId, orderId).
2. LIST tenant's Orders by createdAt, newest first.
3. GET Invoice by (tenantId, invoiceId).
4. Find all Orders of one customer within a tenant.
5. Aggregate daily tenant revenue.
6. Purge data past retention.
7. System-wide queries for internal dashboards.
~~~

Each partitioning choice optimizes some queries while penalizing others.

### 5.1. `tenantId` as a Mandatory Prefix

Putting `tenantId` in identifiers/queries protects boundaries and aids routing:

~~~text
Order key:
    (tenantId, orderId)

Invoice key:
    (tenantId, invoiceId)
~~~

However, including `tenantId` in the ID does not mean the database shards within a tenant automatically. Know **which fields are actually hashed or range-partitioned**.

### 5.2. Avoid Concentration on a Monotonically Increasing Field

If all Orders write with ascending `createdAt` and the partitioner puts newest values onto one trailing range/physical owner, write traffic piles onto one spot. Combine time bucketing with hashing/salting as needed while accepting multi-bucket read costs.

### 5.3. `EntityId` Must Be Immutable

Pick an Order's bucket from `orderId` or a stable `aggregateId`. Never use mutable fields like `status` or changeable timestamps to compute buckets, or every update becomes a cross-partition move.

### 5.4. Invariants Are the Key to Design

If an Order has 20 line items whose total must commit together, keep them in one aggregate/document or an appropriately scoped transaction. Never scatter line items randomly across 20 buckets and expect single-partition transactions to still hold.

## 6. Strategy 1: Keep Small Tenants in Shared Shards

For the “long tail” of many small tenants, pooled storage saves resources:

~~~text
Shared Cluster
  Shard 1: Tenant A, D, F, H...
  Shard 2: Tenant B, E, G...
  Shard 3: Tenant C, I, J...
~~~

A small tenant can live in **one logical bucket**. The system uses tenant-aware routing to send all of that tenant's requests to its owner.

### 6.1. Pros

- Lowers fixed infrastructure cost per tenant.
- Fast provisioning for new tenants.
- Easy tier-based quotas, retention, and baseline SLOs.
- Requires less metadata than multi-bucket-per-tenant models.

### 6.2. Risks

- A fast-growing tenant unexpectedly hits a single-shard threshold.
- One tenant's bulk import triggers compaction/IO pressure on neighbors.
- One shard failure impacts multiple tenants at once.
- May fall short of hard isolation required by strict compliance rules.

### 6.3. When to Promote Tiers?

Base promotion triggers on **storage, throughput, growth rate, hot-key ratios, isolation needs, and forecasts**, not user count alone.

~~~text
Example policy (illustrative):
    if sustained throughput is high,
    or storage approaches safe shard headroom,
    or residency/security requires isolation:
        evaluate dedicated placement or internal bucketing.
~~~

No single GiB/QPS threshold fits all NoSQL systems. Measure and tie policies to your live cluster's quotas and headroom.

## 7. Strategy 2: Isolate Whales to Dedicated Placement

Very large tenants should be separated:

~~~text
Tenant Directory
  small tenant -> shared cluster A
  medium tenant -> shared cluster B
  whale tenant -> dedicated cluster W
~~~

**Dedicated** can mean a separate database, cluster, shard group, or more isolated resource pool depending on the product.

### 7.1. Why Not Isolate Every Tenant?

Giving thousands of tiny tenants each their own cluster drives prohibitive baseline costs for monitoring, backups, security patching, and upgrades.

### 7.2. Dedicated Clusters Do Not Disperse a Single Hot Key

A whale writing every request to `TenantBalanceCounter` or one Inventory SKU still bottlenecks on that hot key even in a dedicated cluster. Reduce contention or alter the write protocol on that key.

### 7.3. Avoid “Fix the Whale Later” Debt

If you know upfront a tenant holds hundreds of millions of records, starting on a single partition guarantees a risky, massive migration later. Provision by projected scale, not only post-overload firefighting.

### 7.4. Dedicated Placement and Legal Requirements

A tenant may require dedicated regions, encryption keys, retention, or audit rules. Place by **residency/compliance** first, then optimize load; never relocate data to cheaper regions in violation of contracts.

## 8. Strategy 3: Split One Tenant into Virtual Buckets

For whale tenants, add internal buckets:

~~~text
tenantId = enterprise-900
bucketCount = 64

Order O-100 -> bucket 07
Order O-101 -> bucket 29
Order O-102 -> bucket 07
Order O-103 -> bucket 41
...
~~~

Illustrative formula:

\[
\operatorname{bucket}(tenantId, entityId)
=\operatorname{hash}(tenantId \Vert entityId)\bmod B
\]

where \(B\) is virtual bucket count and \(\Vert\) denotes unambiguous multi-field encoding. Choose a hash function **stable across languages and app versions**, avoiding per-process randomized hash seeds.

### 8.1. Virtual Buckets Need Not Equal Physical Shards

~~~text
Tenant enterprise-900:
    logical buckets 00..15 -> Physical Shard A
    logical buckets 16..31 -> Physical Shard B
    logical buckets 32..47 -> Physical Shard C
    logical buckets 48..63 -> Physical Shard D
~~~

When adding Shard E, **move a subset of buckets** to E without altering how an Order computes its bucket. That is why **entity-to-bucket mapping** should be decoupled from **bucket-to-shard placement**.

### 8.2. Benefits

- Spreads reads/writes of a whale's independent entities.
- Moves smaller slices of data than an entire tenant.
- Prevents one logical partition from growing without bound.
- Allocates more physical shards to a whale as needed.

### 8.3. Trade-Offs

- Tenant-wide queries must fan out across buckets.
- Cross-bucket aggregates are no longer single-partition transactions.
- Tenant-wide unique keys need a registry/authority.
- Cross-bucket joins or aggregations incur extra network/latency.
- Router/control plane and migrations are more complex.

### 8.4. Never Bump `bucketCount` by Casually Changing Modulo

If previously:

~~~text
bucket = hash(orderId) mod 16
~~~

and you suddenly swap to:

~~~text
bucket = hash(orderId) mod 64
~~~

many old Orders compute a new bucket different from where their bytes sit. Clients get false 404s, create duplicates, or misread data.

**Safe options:** pick a fixed virtual bucket count with enough headroom upfront; use versioned mappings with protocol-compliant data migration; or retain old generations with lookup/forwarding for unmigrated data. Never change modulo and expect the database to rehash records automatically.

## 9. Picking a Bucketing Scheme: ID, Time, or Hybrid

### 9.1. Hash by Aggregate ID

~~~text
bucket = stableHash(tenantId, orderId) % bucketCount
~~~

Fits GET/UPDATE by `orderId` with independent Orders and spread traffic. “List all newest Orders” queries must fan out/merge or use a dedicated read model.

### 9.2. Time Buckets

~~~text
partitionKey = (tenantId, yyyyMM)
~~~

Fits time-series, logs, events, and audit records:

- Convenient monthly purges/archiving.
- Recent-month queries route straight to matching buckets.
- Multi-year data does not pile into one partition.

However, the **current month** can become a hot partition if a whale emits massive events. Add hash/salts for write dispersion when needed.

### 9.3. Time × Hash Buckets

~~~text
partitionKey = (tenantId, month, hashBucket)
~~~

For instance, a whale gets 16 hash buckets for `2026-11`. Monthly queries fan out 16 buckets; single-event lookups with a stable `eventId` hit one bucket directly.

### 9.4. Bucket by Customer/Subaccount

~~~text
partitionKey = (tenantId, customerId)
~~~

Helpful when queries center on customers. Yet a giant customer still creates a hot partition; measure skew **inside the tenant** too.

### 9.5. Bucket by Business Ownership

A booking platform might partition by `(tenantId, propertyId)` to keep all reservations of a property under one owner. This fits when invariants/transactions stay per property, though whale properties may need further splitting.

### 9.6. Never Bucket by Mutable Fields

`status`, `currentAssignee`, or `lastUpdatedAt` change constantly. Using them as ownership keys turns simple updates into data moves, cross-partition transactions, or risky delete+insert pairs.

## 10. Capacity Math and Skew Factors

Placement evaluation must track at least:

~~~text
capacity budget per shard:
    storage usable headroom
    sustainable read/write throughput
    peak CPU / IO / memory
    connections / transactions
    recovery time
~~~

For shard \(s\), a simple indicator:

\[
\operatorname{loadRatio}(s)
=\max\left(
\frac{\operatorname{bytes}(s)}{\operatorname{safeBytes}(s)},
\frac{\operatorname{writeOps}(s)}{\operatorname{safeWriteOps}(s)},
\frac{\operatorname{readOps}(s)}{\operatorname{safeReadOps}(s)}
\right).
\]

This is illustrative; in reality, IO size, read/write amplification, query complexity, contention, and working-set RAM can matter more than raw ops/s.

### 10.1. Why Not Balance by Storage Bytes Alone?

Shard A holds 500 GiB of cold data at 100 QPS; Shard B holds 50 GiB at 20,000 QPS on hot indexes. Balancing solely by bytes still leaves B saturated. Use workload-aware placement.

### 10.2. Hot Tenants vs. Hot Keys

A whale has 64 buckets, yet 80% of requests update one `tenantQuota` record. Orders buckets look balanced while the quota key chokes. Separate **tenant aggregate traffic** from **shared control-record traffic** when measuring.

### 10.3. Headroom for Failovers and Migrations

If shards run at 95% sustained capacity, losing a node or backfilling a large tenant leaves zero headroom. Placement policies must budget for failure survival and migration overhead, not maximum steady-state utilization.

## 11. Tenant Directory: The Data-Location Control Plane

A directory maps tenants and buckets to storage:

~~~json
{
  "tenantId": "enterprise-900",
  "routingEpoch": 17,
  "region": "region-A",
  "placement": "dedicated-cluster-W",
  "bucketCount": 64,
  "hashFunctionVersion": 2,
  "state": "ACTIVE",
  "bucketOwners": {
    "00-15": "shard-A",
    "16-31": "shard-B",
    "32-47": "shard-C",
    "48-63": "shard-D"
  }
}
~~~

This JSON **illustrates the architecture**; real implementations need machine-readable `bucketOwners` and matching transactions/consistency. Avoid stuffing unbounded metadata into one giant document.

### 11.1. Data Plane and Control Plane

~~~mermaid
flowchart LR
    AUTH["Auth / tenant context"] --> ROUTER["Tenant-aware router"]
    ROUTER --> DIR["Tenant Directory (control plane)"]
    DIR --> ROUTER
    ROUTER --> A["Data Shard A"]
    ROUTER --> B["Data Shard B"]
    ROUTER --> C["Dedicated Cluster"]
~~~

The **control plane** manages placement, policies, migration state, and versions. The **data plane** runs queries/writes along resolved routes. Both require explicit availability/durability contracts; a directory outage breaks requests even if data shards are healthy.

### 11.2. Routing Epochs

On every ownership change, monotonically increment `routingEpoch` or generation:

~~~text
epoch 17: tenant A writes to shard X
epoch 18: tenant A writes to shard Y
~~~

A router holding cached epoch 17 must not keep writing to X once epoch 18 is active if that creates dual owners. Enforce fencing or server-side ownership checks.

### 11.3. The Directory Is the Authoritative Source

Never let services maintain separate manual maps. If Service 1 routes Tenant A to X while Service 2 routes to Y post-migration, reads/writes diverge or duplicate. Maintain one consistent, versioned directory contract with invalidation.

### 11.4. Tenant Routing vs. Entity Routing

Two distinct steps:

~~~text
resolveTenant(tenantId) -> placement, bucket scheme, epoch
resolveEntity(tenantId, orderId) -> bucket, physical owner
~~~

A `LIST Orders` command lacking `orderId` needs a **different query planner** than GET-by-ID: fanning out across relevant buckets or reading a read model. Never force point-lookup routing onto list queries.

### 11.5. Safe Route Caching

Querying the directory on every request adds latency. Cache routing metadata with TTLs/notifications, remembering **TTLs are not fencing**. Old servers must reject writes carrying stale epochs, or clients must redirect/refresh per protocol when owners shift.

## 12. Designing Routing Where Long-Tail and Whales Coexist

A tiered policy:

~~~text
Tier SMALL:
    cluster = shared-A
    bucket scheme = ONE

Tier MEDIUM:
    cluster = shared-B
    bucket scheme = 8 virtual buckets

Tier WHALE:
    cluster = dedicated-W
    bucket scheme = 64 virtual buckets
~~~

This is illustrative only. Never assume `8`/`64` are universally optimal or that every engine needs multiple physical partitions per tenant.

### 12.1. Tier Promotion Rules Must Forecast Ahead

If a tenant hits the maximum logical partition limit before migration starts, moving becomes slow and risks downtime. Use growth forecasts, headroom thresholds, and proactive migration schedules ahead of critical limits.

### 12.2. Do Not Treat “Medium” as One Rigid Size

A 100 GiB tenant at low QPS fits a high-storage shared cluster; a 5 GiB tenant with blistering writes needs dedicated throughput. Tier across multiple dimensions.

### 12.3. One Tenant Can Use Different Partitioning per Collection

Orders, clickstreams, analytics, settings, and audit logs have distinct access patterns:

~~~text
Tenant configuration:
    small bounded document keyed by tenantId.

Orders:
    bucket by stable orderId.

Events:
    bucket by time × hash.

Analytics:
    pre-aggregated read model.
~~~

Never force one identical shard key onto every collection merely because they belong to the same tenant.

## 13. Cross-Bucket Queries and Pagination

A whale tenant has 64 buckets. API:

~~~text
GET /tenants/{tenantId}/orders?sort=createdAt_desc&limit=50
~~~

If Orders shard by `hash(OrderId)`, the newest items can sit in any bucket. The query must:

1. Select buckets belonging to the tenant and filter scope.
2. Fetch ordered top-N from each bucket.
3. Merge the sorted streams.
4. Return the top 50 alongside a stable cursor.

~~~mermaid
flowchart LR
    Q["List Orders"] --> B1["Bucket 1: top-N"]
    Q --> B2["Bucket 2: top-N"]
    Q --> B3["Bucket 3: top-N"]
    B1 --> M["Merge by createdAt, orderId"]
    B2 --> M
    B3 --> M
    M --> RES["Page + composite cursor"]
~~~

### 13.1. Never Use Global `OFFSET` Naively

`OFFSET 100000` across shards forces reading and sorting massive volumes. Cursor/keyset pagination is usually far better:

~~~text
sortKey = (createdAt DESC, orderId DESC)
cursor per bucket = last examined sortKey
~~~

Handle ties, concurrent inserts during pagination, and consistent snapshots if the API promises zero skips/duplicates.

### 13.2. Fan-Out Increases Tail Latency

If one page awaits 64 shard calls, the odds of hitting a slow shard jump. Apply bounded concurrency, sensible timeouts, adaptive query planning, and read models for hot read paths. Never accept unbounded GET fan-out just because write hashing looks clean.

### 13.3. Small-Tenant Queries Need Not Fan Out

A small tenant may use only 1 bucket. Routers should inspect the tenant's scheme and avoid firing 64 wasted calls just because whales use 64 buckets.

### 13.4. Cross-Tenant Analytics Belong on Separate Pipelines

“Total revenue across all tenants” dashboards must not fan out synchronously across tens of thousands of tenants on user request paths. Use CDC/events, stream processing, OLAP warehouses, or materialized aggregates.

## 14. Tenant-Wide Unique Constraints and Identity

Constraint:

~~~text
Each tenant has at most one user with canonicalUsername=an123.
~~~

If Users scatter across 64 buckets by `userId`, two requests can create `an123` in two different buckets. A per-bucket unique index **does not enforce tenant-wide uniqueness**.

### 14.1. Unique Registry with Clear Ownership

~~~text
UsernameRegistry key:
    (tenantId, canonicalUsername)

Atomic conditional create:
    only if key does not exist
~~~

All requests contesting the same username must race on that single authoritative key.

### 14.2. Registry and User Profile May Live in Different Partitions

Without a shared transaction, the registry claim can succeed while profile creation fails. Use:

- Multi-item transactions where supported.
- A `RESERVED -> ACTIVE` workflow with idempotency, deadlines, and reconciliation.
- Treating the registry as source of truth with an appropriate profile projection.

Never make two independent writes in one method and pretend they are atomic.

### 14.3. Tenant-Wide Quotas

A whale has 64 buckets and a quota of 100,000 active tasks. Checking `COUNT(*)` across buckets and summing outside a transaction before inserting into one bucket **does not enforce the quota under concurrency**.

Use a central conditionally decremented quota guard, or allocate sub-quotas across buckets:

~~~text
totalQuota = 100000
bucketQuota[0..63] with sum <= totalQuota
~~~

Rebalancing quota across buckets needs a durable protocol preventing double allocation. Splitting counters across shards arbitrarily never proves the sum stays under limit.

### 14.4. Order/Invoice Numbering

Sequential gapless invoice numbers per tenant create a hot sequence owner. If gaps or block allocations are acceptable, pre-allocate ID ranges to buckets. If legally required to be strictly serial/gapless, weigh coordination overhead and abort behavior—hashing cannot remove a global ordering constraint.

## 15. Transaction and Aggregate Boundaries When Splitting a Tenant

Before splitting a tenant, one transaction might update:

~~~text
Order O-100
OrderLine O-100/I-1
Outbox OrderConfirmed:O-100
~~~

When all live in one aggregate or DB-supported transactional partition, updates are atomic. Moving `OrderLine`s to different buckets puts the “total matches items” invariant out of scope.

### 15.1. Keep an Aggregate in the Same Bucket

A solid rule:

~~~text
bucket(Order O-100)
    = bucket(OrderLine of O-100)
    = bucket(OrderOutboxEvent for O-100)
~~~

All compute buckets from the same stable `orderId`. Data needing joint commits stays in one partition/transaction scope, **when schema and product support it**.

### 15.2. Same Bucket Does Not Automatically Mean One Transaction

Even with matching `bucketId` across two collections, if the DB requires same logical partition or lacks cross-collection transactions, updates remain non-atomic. Verify exact API contracts.

### 15.3. Cross-Order Invariants

“At most 100 open Orders across the entire tenant” cannot be enforced inside a single Order bucket's transaction. Use a central guard, preallocated quotas, supported serializable transactions, or a reservation state machine.

### 15.4. Read Models Never Govern Commit Decisions

An asynchronously updated tenant-wide materialized counter suits dashboards, never check-then-create Order guards when strict invariants apply.

## 16. MongoDB Example: Tenant-Aware Shard Keys

In MongoDB, the shard key governs document distribution in a sharded collection per version and configuration. Having a `tenantId` field in documents **does not mean it is sharded by tenant**; verify the actual shard key.

Example document:

~~~json
{
  "_id": "O-100",
  "tenantId": "enterprise-900",
  "orderId": "O-100",
  "bucketId": 7,
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "CONFIRMED",
  "items": [
    {"sku": "SKU-A", "quantity": 2, "unitPriceMinor": 12000}
  ],
  "version": 3
}
~~~

### 16.1. Sharding Solely by Tenant

A `tenantId`-only shard key keeps/routes a tenant's data together depending on sharding mode. For a whale, however, documents sharing one shard-key value do not spread automatically by `orderId`; check product chunk-splitting/balancing behavior.

### 16.2. Keys Including Bucket or Entity

Apps can compute `bucketId` from `orderId`, then design a shard key/index supporting `(tenantId, bucketId, ...)` or a **MongoDB-version-supported** hashed compound key.

Never assume every compound/hashed shard key distributes evenly automatically; field order, cardinality, chunk behavior, and query patterns dictate outcomes.

### 16.3. Tenant-Scoped Queries

~~~javascript
db.orders.find({
  tenantId: "enterprise-900",
  bucketId: 7,
  orderId: "O-100"
});
~~~

Queries carrying sufficient shard-key predicates enable targeted routing as supported by config. Queries omitting `bucketId` in a multi-bucket design may scatter/gather.

### 16.4. Unique Indexes

Unique constraints on sharded collections follow rules on shard-key prefixes and supported scopes. Never create unique `orderId` and assume it enforces tenant-wide or cross-shard uniqueness under arbitrary schemas. Design IDs, unique indexes, or registries within documented constraints.

### 16.5. Moving a Tenant Is More Than Changing the Shard Key

Resharding, moving chunks, and migrating a tenant to another cluster are distinct operations with separate tools and limits. Application tenant directories must coordinate, especially for data residency or dedicated clusters.

## 17. DynamoDB Example: Partition Keys Containing Tenant

In DynamoDB, a single-table pattern:

~~~text
PK = TENANT#enterprise-900
SK = ORDER#O-100
~~~

supports per-tenant item-collection queries very conveniently. Yet a whale drives heavy load onto one partition-key value and hits service partition limits/behavior despite DynamoDB's internal capacity and storage management.

### 17.1. Write Sharding by Bucket

~~~text
PK = TENANT#enterprise-900#BUCKET#07
SK = ORDER#O-100
~~~

When placing Order `O-100`, the app computes a deterministic `bucketId`. GETs knowing `orderId` route straight to the bucket; tenant-wide LISTs query multiple PKs and merge.

### 17.2. Adaptive Capacity Does Not Replace Data Modeling

Managed services apply adaptive/partition-splitting optimizations conditionally, yet never treat them as proof that a hot key or unbounded item collection scales infinitely. Check per-key/partition/index throughput limits and schema rules like LSI item-collection caps.

### 17.3. GSIs Have Separate Access Paths and Consistency

A GSI serving `customerId` queries updates asynchronously and has separate limits/consistency from the base table. Never rely solely on lagging GSI reads to enforce quotas or uniqueness.

### 17.4. Multi-Item Transactions

`TransactWriteItems` has explicit API scope and item/size quotas; it does not turn a 64-bucket fan-out into an unbounded transaction. When splitting aggregates, keep co-committed mutations inside supported scopes.

### 17.5. Using `commandId` When Moving Buckets

When migrating an Order from an old bucket to a new bucket, timeout retries must never create two Orders. Use routing generations and check unique business IDs at the authoritative owner.

## 18. Azure Cosmos DB for NoSQL Example: Logical Partitions and Hierarchical Keys

Cosmos DB for NoSQL centers on partition keys. Picking only:

~~~text
/tenantId
~~~

can create oversized or hot logical partitions for whales. Certain modes/versions support hierarchical partition keys, modeling multiple levels such as tenant plus a finer unit.

### 18.1. Key Sketch

~~~text
tenantId = enterprise-900
bucketId = 07

Hierarchical key concept:
    (tenantId, bucketId, aggregateId or category)
~~~

Verify supported depth, paths, prefix query routing, logical partition size limits, and HPK support on your exact target resource.

### 18.2. Transaction Scope

Transactional batch/stored procedures in Cosmos DB for NoSQL are scoped to a **logical partition key** per the API. Do not confuse prefix queries on `tenantId` with all of a tenant's data living in one logical partition if the actual key includes a bucket or another level.

For example, if an Order and Outbox need to share a transaction, they must genuinely share the exact full logical partition key within the proper scope, not merely have the same `tenantId`.

### 18.3. A Massive Logical Partition Is a Design Limit

Do not wait until approaching storage or request-throughput limits to change the partition key. For whales, the ability to subdivide from initial schema design—or having a migration protocol—is essential.

### 18.4. Multi-Region and Consistency

Moving a tenant across regions is not just moving a partition; it also involves account/region topology, replication, consistency, read/write routing, residency, and handling unsynchronized data. “Cosmos has multi-region” is not enough to prove a tenant cutover loses no writes.

## 19. Cassandra/ScyllaDB Example: Avoiding Oversized Partitions

In wide-column stores, the partition key directly governs which rows are stored and read together. If:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    created_at timestamp,
    order_id text,
    payload text,
    PRIMARY KEY ((tenant_id), created_at, order_id)
);
~~~

all Orders of a whale may sit inside **one enormous partition**, causing size, compaction, tombstone, latency, and hot-partition issues.

### 19.1. Splitting by Month and Bucket

~~~sql
CREATE TABLE orders_by_tenant_bucket (
    tenant_id text,
    month_bucket text,
    hash_bucket int,
    created_at timestamp,
    order_id text,
    payload text,
    PRIMARY KEY (
        (tenant_id, month_bucket, hash_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

This is an illustrative schema; check data types, key widths, TTL/tombstones, query limitations, partition sizes, and options for your running version.

### 19.2. Querying by Time

~~~sql
SELECT created_at, order_id, payload
FROM orders_by_tenant_bucket
WHERE tenant_id = 'enterprise-900'
  AND month_bucket = '202611'
  AND hash_bucket = 7
LIMIT 50;
~~~

To LIST a whole month, you must query the relevant `hash_bucket` values and merge; there is no free cross-partition `ORDER BY`.

### 19.3. LWT and Transaction Scope

Conditional statements/LWT have their own scope; a logged batch is not automatically a serializable transaction across arbitrary partitions. Never split data across many partitions and then use a batch to claim a tenant-wide invariant is committed atomically.

### 19.4. Bucketing Must Fit the Read Path

If 95% of queries filter by customer, partitioning by month × hash(OrderId) can cause massive customer-query fan-out. You can build a customer-centric query table (materialized/denormalized) with explicitly managed update semantics.

## 20. Tenant Routing in Java: Stable Buckets and Versioned Placement

An adapter can separate **bucket assignment** from **physical shard lookup**. Java 17+:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Map;

public record TenantRoute(
    String tenantId,
    String region,
    String clusterId,
    long routingEpoch,
    int virtualBucketCount,
    int hashFunctionVersion,
    Map<Integer, String> shardByBucket
) {}

public record ShardTarget(
    String region,
    String clusterId,
    String shardId,
    int bucketId,
    long routingEpoch
) {}

public interface TenantDirectory {
    TenantRoute resolve(String authorizedTenantId);
}

public final class StableBucketAssigner {
    private StableBucketAssigner() {}

    public static int assign(
        String tenantId, String entityId, int bucketCount
    ) {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount <= 0");
        }
        try {
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            // Length-prefix to avoid ambiguous field concatenations.
            byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
            byte[] entity = entityId.getBytes(StandardCharsets.UTF_8);
            sha.update(ByteBuffer.allocate(4).putInt(tenant.length).array());
            sha.update(tenant);
            sha.update(ByteBuffer.allocate(4).putInt(entity.length).array());
            sha.update(entity);
            long hash = ByteBuffer.wrap(sha.digest()).getLong();
            return (int) Long.remainderUnsigned(hash, bucketCount);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

This illustrative code uses SHA-256 for a stable definition across instances; that does not mean SHA-256 is optimal in speed/cost for every workload. Hash inputs, encoding, and version must form a **tested contract**, never changed casually when implementing in another language.

### 20.1. Directory-Backed Router

~~~java
public final class TenantRouter {
    private final TenantDirectory directory;

    public TenantRouter(TenantDirectory directory) {
        this.directory = directory;
    }

    public ShardTarget targetFor(
        String authorizedTenantId, String aggregateId
    ) {
        TenantRoute route = directory.resolve(authorizedTenantId);
        if (!authorizedTenantId.equals(route.tenantId())) {
            throw new IllegalStateException("wrong tenant route");
        }
        if (route.hashFunctionVersion() != 2) {
            throw new IllegalStateException("unsupported hash version");
        }
        int bucket = StableBucketAssigner.assign(
            route.tenantId(), aggregateId, route.virtualBucketCount()
        );
        String shard = route.shardByBucket().get(bucket);
        if (shard == null) {
            throw new IllegalStateException("unmapped bucket");
        }
        return new ShardTarget(
            route.region(),
            route.clusterId(),
            shard,
            bucket,
            route.routingEpoch()
        );
    }
}
~~~

This snippet omits I/O, epoch fencing, migration redirects, caching, authorization, region enforcement, and retries; it is a **routing skeleton**, not a production client. In practice, adapters must also verify that the shard still owns the bucket at that epoch before accepting writes.

### 20.2. Hash Function Versioning

If you change the hash implementation, even with the same `bucketCount`, an entity can move buckets. Record `hashFunctionVersion` and switch versions only via controlled migration; never deploy two services concurrently using incompatible algorithms without a routing bridge.

### 20.3. Stable Bucket Count Is a Location Invariant

For a small tenant with `bucketCount=1`, every entity sits in bucket 0. When a whale expands to 64 buckets, **never modify only the directory**, because existing records still live in bucket 0. You need data migration or a versioned scheme supporting legacy data.

### 20.4. `tenantId` Must Come from an Authenticated Context

In the example, `authorizedTenantId` is the tenant determined/permitted by authentication/authorization, not a free-form URL parameter. The router must never use a request-supplied `tenantId` to access another tenant arbitrarily.

## 21. Moving a Large Tenant Between Clusters

Suppose Tenant T is moved from Shared Cluster A to Dedicated Cluster W. The wrong approach:

~~~text
Copy old data.
Change routing table.
Done.
~~~

While copying, writes continue on A. Copying only an initial snapshot and swapping routes can lose writes arriving after the snapshot or leave them absent on W.

A sound process handles **backfill, changes arriving during the copy, ownership, and in-flight requests**.

### 21.1. Migration State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> BACKFILLING: Prepare target + capture change stream
    BACKFILLING --> CATCHING_UP: Bulk copy completed
    CATCHING_UP --> FENCING: Replica lag below safe boundary
    FENCING --> CUTOVER: Old writer frozen / epoch advanced
    CUTOVER --> VERIFYING: New owner accepting writes
    VERIFYING --> COMPLETED: Reconcile and retire old copy
    VERIFYING --> RECOVERING: Mismatch or stale writes
    RECOVERING --> VERIFYING: Repair under a single authority
~~~

These state names are design patterns, not built-in features of every database.

### 21.2. Step 1 — Prepare and Record Checkpoints

Create compatible target collections, indexes, and configuration. Record the tenant migration ID, source/target, old routing epoch, target schema version, and starting position in the change stream/log as a checkpoint.

### 21.3. Step 2 — Backfill

Copy historical data in checkpointed chunks/pages. Every record carries `tenantId`, a stable primary key, and a version. Copy operations should be idempotent so restarting from a checkpoint creates no duplicates.

### 21.4. Step 3 — Change Capture / Catch-Up

During backfill, the source still accepts writes. Capture changes via CDC/change streams or an adequately reliable mechanism, applying them to the target in **per-entity order/version**.

Never assume an out-of-the-box stream guarantees exactly-once delivery; duplicates, retries, out-of-order events, or retention expiry can occur. You need idempotency and gap detection.

### 21.5. Step 4 — Fencing the Source Writer

Once nearly caught up, establish a durable cutover boundary. You can briefly pause **writes for tenant T**, wait for in-flight commands to reach clear outcomes, flush/apply all changes up to the boundary, and then advance the owner epoch.

If choosing live dual-write instead of a freeze, you need a **protocol preventing partial dual-writes**. Calling two APIs sequentially on A and W does not create an atomic dual-write simply because code invokes both.

### 21.6. Step 5 — Atomic Directory Cutover

Switch the directory mapping:

~~~text
Tenant T:
    epoch 17, owner=A
  ->
    epoch 18, owner=W
~~~

Cutover should use a conditional/CAS update on the version, with a single authoritative owner; shard A subsequently rejects mutations carrying epoch 17 or asks the router to refresh. If both A and W independently accept writes, migration can suffer split brain.

### 21.7. Step 6 — Read Verification

Reconcile record counts by bucket, sampled/full key checksums against targets, high-watermarks, event/version continuity, unique constraints, tenant quotas, and key business invariants. Never compare total byte counts alone.

### 21.8. Step 7 — Controlled Source Cleanup

Keep the source read-only/tombstoned for an appropriate retention window. Delete only after the new route stabilizes, data is verified, legal retention checks pass, and a clear rollback/failback policy exists.

### 21.9. Do Not Delete the Old Tenant Immediately After Cutover

In-flight readers, stale caches, pending background jobs, compaction, or CDC checkpoints may still reference the source. Immediate deletion makes recovery very hard if missing records surface.

## 22. One Bucket to Many Buckets: Harder Than Moving Shards

Two distinct operations exist:

**Physical relocation:** keep an entity's `bucketId` unchanged while moving the bucket from shard A to shard B.

**Repartitioning:** change how entities map into buckets (e.g., 1 -> 64 buckets), so **entity IDs can change logical partitions**.

### 22.1. Relocation

If bucket 07 remains bucket 07, the router simply updates `bucket07 -> newOwner` via epoch and migration. Primary keys and bucket logic stay intact.

### 22.2. Repartitioning

When `bucketCount` changes, reads must resolve legacy vs. target locations by migration generation:

~~~text
old:
    bucket scheme v1: single bucket 0.

new:
    bucket scheme v2: hash(orderId) % 64.
~~~

During transition, you can:

- Briefly freeze writes to backfill and cut over.
- Maintain a versioned `entityLocation`/forwarding index.
- Use explicit dual-read with owner precedence and version checks.
- Migrate per range/per entity with checkpoints and fencing.

Never let clients casually fall back to “not found on W, so read A and rewrite to W”, because absence can reflect consistency lag or changed ownership, potentially resurrecting deleted data.

### 22.3. Tombstones and Deletes During Migration

If a record was deleted on the source after the snapshot but the tombstone is not replayed, the target can **resurrect a deleted record**. Change capture must preserve deletes, ordering, expiry/TTL semantics, and sufficient retention.

### 22.4. In-Flight Transactions During Ownership Transfers

An Order transaction might read from A, and before committing, the directory flips to W. You need commit-time epoch fencing, safe abort/retry, or a mechanism to drain in-flight transactions. Never let a half-transaction commit on the old owner after cutover.

### 22.5. Outbox and CDC Checkpoints

If Orders and Outbox move together with a tenant, never replay business events in a way that triggers uncontrolled duplicate side effects. Deduplicate by `eventId`, preserve aggregate versions, and ensure the event stream catches up to the cutover boundary.

## 23. Dual-Write Is a Double-Edged Sword

A tempting strategy:

~~~text
On every write:
    write source A
    write target W
~~~

Yet suppose A succeeds and W times out. Or W succeeds and A returns an error. Or both succeed but the response drops. **Running two commands does not make a cross-database atomic transaction.**

### 23.1. Better Alternatives

- **Single authoritative source + CDC:** during migration, only A accepts writes; target W consumes ordered, checkpointed changes.
- **Quiesce + replay:** briefly pause writes for one tenant, drain remaining changes, then cut over.
- **Durable write intent/outbox:** persist an intent alongside the source mutation when transaction scope allows, then apply idempotently to W.
- **True transactional replication protocol:** if the product offers native capabilities, follow its exact contract.

### 23.2. If Dual-Write Is Unavoidable

You must define:

~~~text
Which copy is authoritative?
How are partial successes detected?
Which version wins?
How are retries deduplicated?
How is cutover fenced?
How are deletions and TTL propagated?
What happens if CDC retention expires?
~~~

Never claim exactly-once or zero-loss from a `try/catch` followed by a retry.

### 23.3. Never Let Reads Mix Two Sources Arbitrarily

If reading A returns Order v8 and reading W returns v7, the application must never blindly pick v7 just because W is closer. Define owner and version precedence; during migration, you may serve reads solely from A until W is confirmed caught up.

## 24. Handling Stale Requests After a Tenant Moves

Router caches:

~~~text
Service 1: tenant T -> shard A, epoch 17.
Service 2: tenant T -> shard W, epoch 18.
~~~

If both shards accept mutations, T's data diverges.

### 24.1. Data-Plane Fencing

Storage adapters or ownership services must confirm the epoch is still valid before committing writes. Shard A can return `MOVED`/`STALE_EPOCH` with verified redirect metadata, prompting clients to refresh the directory.

### 24.2. Never Blindly Retry an Ambiguous Command

Suppose a request to A committed, yet the response was lost right as the epoch flipped. If Service 1 retries on W with a new `commandId`, it can create duplicates. Use a **stable `commandId`** and a lookup/reconciliation path across the cutover.

### 24.3. In-Flight Background Jobs

A job queue holds old messages referencing shard A. A worker may process them hours after migration. Payloads should carry only **`tenantId` + stable entity ID + `commandId`**, resolving the owner at execution time—or carry an epoch rejected when stale.

### 24.4. Router-Only Fencing Is Not Enough

A service bypassing the router, a legacy cron job, or a retry over an old connection pool can still write to A. The data plane needs proper enforcement; otherwise updating the directory never guarantees a single owner.

### 24.5. Route Not Found Differs from Entity Not Found

If the directory lacks a mapping or a shard returns `STALE_ROUTE`, do not return HTTP 404 “Order does not exist” to users. Separate routing, unavailable, unauthorized, and not-found error classes clearly.

## 25. Tenant Isolation Is More Than a Partition Key

Putting `tenantId` on records is a starting point, not a complete security model.

### 25.1. Tenant Context from Authentication

A request:

~~~http
GET /tenants/enterprise-900/orders/O-100
Authorization: Bearer <token>
~~~

Never treat the URL path `enterprise-900` as proof the user has access. Verify the principal is authorized for that tenant, then build a context applied consistently in routing and queries.

### 25.2. Queries Must Include the Tenant Predicate

~~~javascript
db.orders.findOne({
  tenantId: authorizedTenantId,
  orderId: requestedOrderId
});
~~~

Depending on the ID model, `orderId` alone might be globally unique, yet ownership checks remain mandatory. Never let a convenient admin helper omit `tenantId` and accidentally return another tenant's data.

### 25.3. Physical Isolation and Blast Radius

Dedicated clusters can limit how load incidents propagate, yet still require access controls, secrets, encryption, backups, network segmentation, and operational boundaries. Shared databases can protect logical data well if properly controlled; the two models address different threat models.

### 25.4. Tenant Data Residency

Directories should carry placement constraints like `allowedRegions`, `dataClass`, and `encryptionPolicy` when required. Migrations must validate them before copying; cross-region backups/replication also constitute **data movement** subject to contracts.

### 25.5. Deleting a Tenant

Offboarding/erasure is never simply deleting one `tenantId` key. Data may reside in 64 buckets, search indexes, backups, CDC logs, caches, object storage, and analytics projections. You need checkpointed lifecycle jobs, retention/legal-hold checks, policy-compliant proof of erasure, and anti-resurrection safeguards against old copies.

## 26. Noisy Neighbors and Resource Fairness

Even with sound sharding, resource contention can still arise in shared clusters:

- One tenant scans 1 TiB, saturating IO for other tenants.
- One tenant imports millions of documents, spiking compaction and replica lag.
- One tenant opens excessive connection pools or long-running transactions.
- One tenant runs queries missing partition predicates, causing scatter/gather.
- One tenant hammers ultra-hot keys, triggering sustained throttling.

### 26.1. Per-Tenant Admission Control

One design:

~~~text
tenantBudget:
    max concurrent operations
    max read/write rate
    burst allowance
    max background scan slots
    max query fanout
~~~

When limits are exceeded, the system can queue or rate-limit per contract rather than letting one tenant exhaust shared resources.

### 26.2. Fair Scheduling

Separate pools/queues for interactive reads, writes, backfills, and analytics. A whale migration must never starve IO so badly that small-tenant checkouts breach SLOs.

### 26.3. Per-Tenant Retry Budgets

If a whale is throttled, unbounded retries trigger retry storms hurting the whole pool. Use bounded exponential backoff with jitter, concurrency limits, and failure-mode circuit breakers.

### 26.4. Cost Isolation

Tenant placement policies can tie into service tiers, dedicated capacity, usage accounting, and billing. Yet **billing estimates never replace placement engineering**: a high-paying tenant creating a single hot key still cannot scale merely by adding CPUs.

## 27. Special Case: Tenants with Internal Hot Keys

A whale spreads Orders evenly across 64 buckets. Yet every Order executes:

~~~text
UPDATE TenantSummary
SET totalOrders = totalOrders + 1
~~~

`TenantSummary` remains a single hot item. If only an eventual dashboard is needed:

~~~text
Order committed
    -> outbox event
    -> stream processor
    -> aggregate shards/projection
~~~

The read model can update asynchronously; deduplicate by `eventId` and handle event ordering.

If `totalOrders` must be immediately accurate to enforce quotas, you cannot simply swap to an eventual counter and preserve the invariant.

### 27.1. Quota Allocation Across Buckets

Example quota of 100 active jobs for a whale:

~~~text
Bucket 0 quota 15
Bucket 1 quota 10
...
Sum bucket quota <= 100
~~~

Each bucket grants jobs within its local quota via atomic conditional updates. Raising a bucket's quota requires transferring allowance from an unallocated pool or another bucket via a protocol preventing double allocation. Splitting counters arbitrarily across shards never proves the sum stays under limit.

### 27.2. Single-Writer per Entity

If all writes contend on one Order or Account, hashing millions of Orders does not help **one ultra-hot Order**. Consider per-aggregate queues/actors, CAS, batching, or domain protocols that reduce contention.

### 27.3. Bucketing and Financial Accuracy

A ledger can partition event streams to raise throughput, yet available balances and anti-double-spend guarantees require an explicit authority/transaction model. Never treat eventual distributed counters as a substitute for ledger correctness.

## 28. Tenant-Wide Indexes and Queries After Bucketing

A tenant-centric index:

~~~text
(tenantId, status, createdAt)
~~~

can help tenant/status queries, yet if physical data is split by `bucketId`, you still must understand whether the index has partitioned or global semantics, its cross-shard scatter, and its consistency guarantees.

### 28.1. Secondary Indexes Do Not Change Data Placement Automatically

A global secondary index can serve a query yet carries latency, write-amplification costs, and propagation lag. If the index is eventual, never rely on it to enforce uniqueness or immediate quotas.

### 28.2. Query Fan-Out by API

Example:

| API | Placement Key Known Upfront? | Approach |
|---|---|---|
| GET Order by orderId | Yes, hash(orderId) | Point lookup on exact bucket |
| GET OrderLines by orderId | Yes, same aggregate bucket | Local aggregate query |
| LIST newest Orders | No | Fan-out/merge or materialized view |
| GET Customer Orders | Potentially by customerId if modeled | Customer-centric index/read model |
| SUM revenue by day | Usually many buckets | Stream aggregate/OLAP |
| Delete all tenant data | Must enumerate buckets | Managed lifecycle job |

### 28.3. Denormalizing for Read Queries

A `orders_by_customer` read model can be updated via events/CDC for fast lists. Source Orders remain authoritative for status/invariants; projections need idempotency, versions, lag monitoring, and a rebuild path.

### 28.4. Pagination Consistency

Querying 64 buckets across multiple round trips can observe inserts/deletes at different points in time. If the API promises a consistent tenant-wide snapshot, you need distributed snapshot/query support or a dedicated read architecture—not a homemade cursor token.

## 29. Backup, Restore, TTL, and Retention per Tenant

When a tenant spans multiple shards:

- Full-tenant backups require knowing the **bucket list and owners at a consistent epoch**.
- Restoring one tenant must avoid mixing snapshots from mismatched timestamps if invariants span buckets.
- Collection/partition TTLs may differ from individual tenant retention contracts.
- Tombstones/deletions must persist long enough across migrations/CDC to avoid resurrecting data.
- Indexes/projections must also be rebuildable.

### 29.1. Cluster Backups Do Not Equal Tenant Backups

A cluster backup can hold hundreds of tenants. Restoring a single tenant requires tooling to filter the right tenant/buckets and validate permissions/scope; you cannot simply restore a whole cluster and overwrite other tenants' data.

### 29.2. Whale Restore Time

A 2 TiB tenant has vastly different restore/backfill times than a 1 GiB tenant. If low RTO is required, whales may need dedicated replication, incremental backups, and dedicated restore drills.

### 29.3. Region Migrations and Backups

If a tenant moves to a new region for residency rules, backups in the old region may still exist. Data-movement plans must account for backup retention and compliant deletion/isolation of old copies.

## 30. Case Study: Multi-Tenant Booking Management System

An enterprise app manages properties and bookings with:

~~~text
Tenant
Property
Room
Reservation
Invoice
AuditEvent
~~~

Small tenants own a handful of properties; a huge hotel chain runs thousands of properties and millions of reservations per month.

### 30.1. Initial Design

~~~text
PK = tenantId
~~~

Pros: simple queries for all tenant bookings. Con: whale tenants produce a massive/hot partition.

### 30.2. Evolved Design

~~~text
Tenant small:
    shared pool, one bucket

Tenant whale:
    dedicated pool
    placement by propertyId
    additional time bucketing for audit events
~~~

The reservation invariant “a room cannot be double-booked for overlapping time slots” belongs to **Property/Room authority**, not the entire tenant. All reservations for a room (or an appropriate time slice) can be colocated to execute conditional writes/transactions guarding overlaps per contract.

### 30.3. Never Partition Blindly by Random `ReservationId`

If two concurrent requests book Room R1 for overlapping dates, hashing `ReservationId` can send them to two separate buckets. An overlap query over a snapshot will not reliably block both. Use an owner/lock/guard per room/time slot or properly scoped serializable transactions.

### 30.4. Read Paths

- Search available rooms: read model may lag slightly, but checkout must re-verify.
- GET reservation by ID: route via deterministic bucket/locator.
- LIST bookings by property/date: query bounded partitions.
- Tenant monthly analytics: streaming aggregate.

### 30.5. Migrating a Whale

Migrate property buckets one by one to a dedicated cluster using epochs/fencing and CDC. While a property is moving, route its writes to exactly one authority; never let two owners accept bookings simultaneously.

## 31. Case Study: Event Platform with Bursty Tenants

A normally quiet tenant launches an online event, generating 1 million registrations in a short burst.

### 31.1. The Problem

Even with little historical data, the write burst can trigger:

~~~text
hot tenantId partition
connection pool exhaustion
write throttling
replica lag
CDC backlog
impact to neighboring tenants
~~~

### 31.2. Approach

- Partition registrations by stable `eventId`/`registrationId` or time × hash when workload permits.
- Keep seat quotas/inventory at an authoritative source using atomic reservations.
- Use async ingestion for non-critical downstream work.
- Apply per-tenant concurrency/rate budgets and dedicated capacity when needed.
- Monitor backlog and never return “REGISTERED” when work has only been queued.

### 31.3. Avoid Losing Semantics Behind Queues

A `202 ACCEPTED` response means the command is pending; only after durable registration/seat allocation commits should business status `CONFIRMED` be returned. Idempotency keys prevent duplicates on client retries.

## 32. Observability: Measure Skew and Routing, Not Just Cluster CPU

| Metric | Purpose |
|---|---|
| Top tenants by storage | Identify storage whales |
| Top tenants by read/write rate | Identify traffic whales |
| Tenant peak/burst factor | Detect abnormal events/imports |
| Per-shard bytes and QPS | Evaluate balance |
| Hot-key concentration | Distinguish tenant skew from entity skew |
| p95/p99 latency per tenant tier | Verify long-tail SLOs |
| Throttle/retry per tenant | Detect noisy neighbors and retry storms |
| Bucket count/fan-out per query | Track bucketing overhead |
| Routing lookup/cache hit | Directory overhead |
| Stale epoch / MOVED responses | Spot outdated routes during migration |
| Migration backlog and CDC lag | Monitor catch-up |
| Missing/duplicate record reconciliation | Prove accurate data movement |
| Cross-region routing violations | Alert on residency breaches |
| Tenant restore time | Estimate RTO |

### 32.1. Avoid Unbounded Metric Cardinality

Using `tenantId` as a label across millions of time series can overwhelm monitoring systems. Use top-K tenants, sampling, tier labels, protected tenant-context logs/traces, and suitable analytics systems for tenant-level investigations.

### 32.2. Monitor the Long Tail Too

Measuring only a whale's p99 might hide that the whale is isolated while 9,000 small tenants suffer slowdowns from a shared database/index. Track SLOs by **tier and meaningful percentiles**, plus the count of affected tenants when a shard overloads.

### 32.3. Treat Migration as an SLO-Governed Operation

Track `bytesCopied`, `cdcLag`, `lastAppliedVersion`, `routingEpoch`, `reconciliationMismatches`, `inFlightWrites`, `cutoverDuration`, and `rollback/repair state`. A migration lacking checkpoints/tracing is hard to recover after a crash.

## 33. Testing Sharding Under Skewed Loads

### 33.1. Generate Zipf-Like Workloads

Do not test solely with 10,000 uniform tenants at 100 QPS each. Simulate:

~~~text
many tiny tenants
some medium tenants
one giant storage tenant
one bursty hot tenant
one tenant with a single extremely hot key
~~~

Measure each placement option on peak load, p99 latency, read/write amplification, and headroom.

### 33.2. Test Deterministic Routing

Identical `(tenantId, entityId, hashVersion, bucketCount)` inputs must produce the exact same bucket across all instances and languages. Test Unicode, delimiters, empty strings, very long IDs, and varying bucket counts. Never treat `String.hashCode()` as a cross-language contract without an explicit compatibility spec.

### 33.3. Test Increasing Bucket Count

Start a tenant with one bucket, then migrate to 64 buckets. Verify GETs for old and new IDs never throw false 404s, UPDATEs create no duplicates, DELETEs do not resurrect, and list queries omit nothing.

### 33.4. Test Stale Routing Caches

Service A caches epoch 17; Service B uses epoch 18. Post-cutover, send writes through A. Expect the old owner to reject/redirect per protocol—**never** commit diverging state.

### 33.5. Test Mid-Write Migrations

Have clients submit updates right as the epoch transitions, dropping the network right at commit/ACK. Post-recovery, use `commandId` to verify updates applied **once or resolved to a valid outcome**, with zero loss or duplication.

### 33.6. Test CDC Gaps and Deletes

Pause CDC until close to retention expiry. Confirm the system detects the gap and **refuses to declare the target synchronized**. Delete records during backfill, verifying tombstones apply and records never resurrect.

### 33.7. Test Query Fan-Out

With a 64-bucket tenant, LIST top-50 by `createdAt`. Inject one slow bucket and measure p99, timeouts, partial-results policies, and cursor correctness. Never silently drop results while returning an ostensibly complete page.

### 33.8. Test Tenant Isolation

Create identical `orderId` values in two tenants, then invoke the API with tenant A's token targeting tenant B's route/ID. Verify zero data leakage. Audit cache keys, projections, background jobs, and admin endpoints as well.

### 33.9. Test Quotas Under Concurrency

Have two buckets create jobs concurrently past the tenant-wide quota. If using preallocated quotas, verify total allocation remains valid across quota transfers, crashes, and retries.

### 33.10. Test Failover and Routing

Kill an owner shard or make the directory unavailable. Define which requests may safely use cached routes, which must fail closed, and whether strong writes may reroute to eligible replicas.

## 34. JUnit Example: Testing Bucket Mapping Stability

Sample using the `StableBucketAssigner` class above:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.util.HashSet;
import java.util.Set;

class StableBucketAssignerTest {

    @Test
    void sameTenantAndAggregateAlwaysMapToSameBucket() {
        int expected = StableBucketAssigner.assign(
            "enterprise-900", "O-100", 64
        );
        for (int i = 0; i < 100; i++) {
            assertEquals(
                expected,
                StableBucketAssigner.assign(
                    "enterprise-900", "O-100", 64
                )
            );
        }
    }

    @Test
    void bucketsAreInConfiguredRange() {
        for (int i = 0; i < 2000; i++) {
            int bucket = StableBucketAssigner.assign(
                "enterprise-900", "O-" + i, 64
            );
            assertTrue(bucket >= 0 && bucket < 64);
        }
    }

    @Test
    void sampleEntitiesUseMoreThanOneBucket() {
        Set<Integer> buckets = new HashSet<>();
        for (int i = 0; i < 2000; i++) {
            buckets.add(StableBucketAssigner.assign(
                "enterprise-900", "O-" + i, 64
            ));
        }
        assertTrue(buckets.size() > 1);
    }
}
~~~

These tests **only verify the bucket function** inside one JVM; they do not prove cluster balance or migration correctness. You also need cross-language golden vectors and integration tests across the directory and physical placement.

### 34.1. Golden Vectors

Store tested `(tenantId, entityId, hashVersion, bucketCount, expectedBucket)` tuples shared across Java, Go, Node.js, and batch workers. If two languages encode Unicode or composite fields differently, routing can diverge despite sharing the same hash algorithm name.

### 34.2. Testing Directory Epoch Transitions

Adapter tests must ensure requests carrying a stale epoch are rejected by the old owner. A `STALE_EPOCH` result signals retrying the route **only after resolving the outcome of the prior attempt** if it could have committed.

### 34.3. Do Not Use Distribution Tests to Prove Security

Two tenants landing on the same shard or same bucket number do not leak across tenants if keys/predicates are enforced; conversely, sitting on separate shards does not prove authorization is enforced.

## 35. Common Pitfalls

### “Hashing `tenantId` balances load automatically”

No. Hashing balances key counts relatively evenly, yet tenants carry vastly different weights. A whale still creates a hot shard.

### “One tenant must sit on one shard for easier management”

Not necessarily. Large tenants may need virtual buckets while small tenants stay on one shard. Balance query locality against throughput.

### “Dedicated clusters fix all hot keys”

No. A single hot aggregate still suffers contention even on an isolated cluster.

### “Splitting Orders by random ID protects tenant-wide quotas”

No. Cross-bucket invariants require an explicit authority, transaction, or quota protocol.

### “Just change modulo 16 to 64 and data moves automatically”

No. Entity buckets change while old bytes stay put; you need migration or versioned routing.

### “Consistent hashing solves whale tenants”

No, if the whale remains an indivisible placement unit.

### “Seeing `tenantId` in documents guarantees proper sharding”

No. Verify the actual shard/partition key and routing behavior.

### “One shard key fits every collection”

No. Orders, events, configuration, and analytics have different access paths and lifecycles.

### “More buckets always improves performance”

No. Query fan-out, index overhead, coordination, and hot keys can worsen p99 latency.

### “Buckets of the same tenant share a transaction automatically”

No. Transaction scope is a database contract, not a business property of `tenantId`.

### “Reading every bucket and summing `COUNT` safely enforces quotas”

No, under concurrent writes without commit-time predicate/authority protection.

### “A unique index per bucket guarantees tenant-wide uniqueness”

No. Two buckets can hold the same username; you need the proper uniqueness scope.

### “Updating the directory route means the data has moved”

No. You must backfill, catch up, fence writes, cut over, and verify.

### “Cache TTLs suffice to stop old-owner writes”

No. Stale router caches require server-side fencing and version checks.

### “Dual-writing source and target is a transaction”

No. Two independent writes can succeed on one side and fail on the other.

### “If missing on the new shard, read the old shard and recreate it”

Dangerous: this can resurrect deleted data or bypass consistency/epochs.

### “Separate shards means tenants are secure”

No. Authentication, authorization, query predicates, admin tools, and cache keys still require tenant isolation.

### “Evenly distributed storage means no noisy neighbors”

No. CPU, IO, query fan-out, background compaction, and connection pools can still be shared.

### “A migration is complete once both sides have equal record counts”

No. Reconcile versions, deletes, CDC offsets, invariants, and in-flight writes.

### “Cluster backups make single-tenant restores trivial”

No. A tenant may span multiple buckets/regions and share backups with other tenants.

### “Moving a whale to a cheaper region is just a DNS change”

No. You must respect residency rules, durability/catch-up, routing epochs, and failure recovery.

## 36. Decision Checklist

1. **Classify workloads:** small/medium/whale tenants by storage, QPS, burstiness, and growth.
2. **List invariants:** what must commit together within a tenant, property, Order, or Inventory?
3. **Map access patterns:** point lookups, tenant lists, time ranges, customer queries, global analytics.
4. **Identify the actual partition key:** not merely fields present in the schema.
5. **Measure skew and hot keys:** inspect top tenants, top entities, and per-shard metrics.
6. **Select placement tiers:** pooled, dedicated, hybrid with failover headroom.
7. **Choose a bucket scheme:** stable entity hash, time, property, or an appropriate hybrid.
8. **Define the route registry:** cluster, region, bucket owners, epoch, hash version, and state.
9. **Enforce tenant auth:** validate `tenantId` on every read, write, and background job.
10. **Evaluate cross-bucket queries:** fan-out, pagination, indexes/read models, and cost.
11. **Evaluate transaction scope:** are aggregate/Outbox/uniqueness/quotas still protected?
12. **Design migration:** backfill, CDC, fencing, owner cutover, deletes, and reconciliation.
13. **Design retry/idempotency:** stable `commandId` across timeouts and route transitions.
14. **Enforce locality/residency:** including backups, CDC, and logs.
15. **Set per-tenant quotas:** concurrency, throughput, query fan-out, and background work.
16. **Test skew:** whale QPS, hot keys, lag, failovers, and stale directories.
17. **Set SLOs:** p99 by tier, throughput, migration duration, RPO/RTO, and tenant isolation.
18. **Plan growth headroom:** start splitting before tenants hit hard limits.

### 36.1. Technical Decision Template

~~~yaml
feature: tenant-order-storage
tenantId: enterprise-900
tenantClass: whale

workload:
  storage: "<measured GiB>"
  sustainedWritesPerSecond: "<measured>"
  peakWritesPerSecond: "<measured>"
  hotKeyConcentration: "<measured>"

placement:
  region: "<allowed region>"
  cluster: "<target cluster>"
  isolationTier: "<pooled/dedicated>"
  routingEpoch: "<control-plane version>"

partitioning:
  aggregate: "Order"
  bucketStrategy: "stable hash(tenantId, orderId)"
  bucketCount: "<versioned count>"
  hashVersion: "<stable contract>"

correctness:
  tenantAuthorization: "required"
  transactionBoundary: "Order plus related outbox intent"
  tenantWideQuota: "<authority/escrow design>"
  idempotencyKey: "stable commandId"

migration:
  source: "<old placement>"
  target: "<new placement>"
  changeCapture: "<documented mechanism>"
  fencing: "epoch-based owner enforcement"
  verification: "per-key versions, deletes, checksums, CDC watermark"

evidence:
  databaseProductVersion: "<exact version>"
  partitionLimits: "<verified docs>"
  loadTest: "<run ID>"
  migrationDrill: "<run ID>"
~~~

This is a review record template, not a validated production configuration. Never fill in limit values by guessing.

## 37. Practice Exercises

### Exercise 1 — Tenant Skew

A system has 1,000 tenants, one of which drives 70% of write QPS. With `hash(tenantId)` and one shard per tenant, explain why scaling from 4 to 8 shards does not necessarily eliminate the whale hotspot.

### Exercise 2 — Large but Cold Tenants

Tenant A holds 3 TiB of audit logs at only 10 QPS; Tenant B holds 5 GiB at 30,000 writes/s. Compare strategies for storage placement, time bucketing, hot-key mitigation, and dedicated throughput.

### Exercise 3 — Choosing a Partition Key

Design keys for Orders with three queries: GET by `orderId`, LIST newest Orders per tenant, and LIST a customer's Orders. State trade-offs for `(tenantId, orderId)`, `(tenantId, timeBucket, hashBucket)`, and `(tenantId, customerId)`.

### Exercise 4 — Virtual Buckets

A whale has 64 virtual buckets across 4 shards. When adding a fifth shard, propose how to move 8 buckets to the new shard without changing `bucket(orderId)` for existing Orders.

### Exercise 5 — Changing Modulo

An app switches `hash(orderId) % 16` to `% 64` in one deploy. Explain why GETs can return false 404s, and propose a safe versioned/migration/forwarding scheme.

### Exercise 6 — Tenant Directory

Design a directory record containing `tenantId`, cluster, region, buckets, `hashVersion`, `routingEpoch`, and migration state. How do you stop a service with a stale cached epoch from writing to the old owner?

### Exercise 7 — Migrating Under Live Writes

Copy a 500 GiB tenant from A to B over 3 hours while the source continues receiving updates. Design backfill + CDC + cutover, covering checkpoints, delete tombstones, in-flight transactions, and reconciliation.

### Exercise 8 — Dual-Write Partial Failure

An app writes to A successfully, then B times out. The client retries and both may hold partial state. Build a state machine or a single-authority + CDC design to prevent diverging source versions.

### Exercise 9 — Cross-Bucket Quota

A whale has 32 buckets and a ceiling of 1,000 active tasks. Two buckets create jobs simultaneously. Design a quota authority or preallocated quota scheme so the invariant holds under high concurrency.

### Exercise 10 — Unique Username per Tenant

Users are hashed by `userId` into 64 buckets. Two clients concurrently register username `an123`. Why is a per-bucket unique index insufficient? Design a canonical key registry and lifecycle when profile creation fails.

### Exercise 11 — Cassandra

Given a schema partitioned solely by `(tenantId)` holding 100 million events for a whale, design a `tenantId + month + hashBucket` model and describe time queries plus fan-out cost.

### Exercise 12 — DynamoDB

Compare `PK=TENANT#X` with `PK=TENANT#X#BUCKET#07`. Explain the implications for reading item collections, hot partitions, GSIs, transactional writes, and testing adaptive capacity.

### Exercise 13 — Cosmos DB

An HPK design combines tenant and bucket. Examine the logical partition key of a transactional batch, and the difference between tenant-prefix queries and transactions scoped to a full partition key.

### Exercise 14 — MongoDB

A sharded collection uses a `tenantId`-only shard key while one whale writes heavily. Propose a bucket/compound key or dedicated placement and identify which queries/indexes must be re-evaluated.

### Exercise 15 — Cross-Tenant Leak

A GET Order API accepts `tenantId` in the URL and `orderId` in the query, then looks up solely by `orderId`. Design a test with two tenants sharing an `orderId`, plus defenses across router, repository, and authorization.

### Exercise 16 — Room Reservation

A whale has thousands of properties. Partitioning Reservations by `hash(reservationId)` balances write load, yet how do you prevent double-booking the same Room/time slot? Design an authority/guard with a clear transaction scope.

### Exercise 17 — List Newest Orders

A tenant has 64 buckets, each returning top-50 Orders. Design a k-way merge and composite cursor `(createdAt, orderId)`; analyze new inserts, duplicate/skipped pages, and p99 when one bucket is slow.

### Exercise 18 — Noisy Neighbor

One tenant runs an analytics scan that quadruples p99 for 500 others. Propose per-tenant admission control, job-queue isolation, dedicated tiers, and verification metrics.

### Exercise 19 — Region Residency

A tenant must stay in Region A, yet a router might shift traffic to an idle cluster in Region B. Propose placement constraints, migration validation, backup/CDC policies, and routing-violation alerts.

### Exercise 20 — Migration Crash

A migration worker crashes after backfill but before CDC completes. Design idempotent checkpoints to resume; explain why the directory must never switch to the target without a high-watermark and reconciliation.

### Exercise 21 — Hot Counter

Orders spread across 128 buckets, yet every Order increments one tenant-wide counter. Analyze contention and choose among eventual projection, batching, a guard/counter authority, or escrow quotas depending on invariants.

### Exercise 22 — Architecture Review

A proposal claims: “We hash `tenantId`, so every tenant is balanced; if a whale grows too large we just add shards, update the modulo, and during migration dual-write source/target then flip DNS.” Identify every dangerous assumption regarding skew, routing, legacy data, ACKs, dual-writes, fencing, query fan-out, and security.

---

**Conclusion:** Tenant-based sharding is a natural fit for multi-tenant NoSQL systems, yet **tenants rarely share uniform size or load**. Hashing `tenantId` can spread many small tenants well while still causing severe bottlenecks when one whale dominates storage or QPS. Mature architectures **separate tenant placement from entity bucketing**, keep the long tail in shared pools, isolate massive tenants onto dedicated resources, and subdivide whale data via **stable virtual buckets** when needed. Load-distribution gains come with costs across **query fan-out, indexes, uniqueness, transactions, and cross-bucket quotas**—invariants requiring an authoritative source rather than mere hashing. Finally, changing a tenant's location is a **stateful data migration workflow** requiring backfill, CDC/catch-up, routing-epoch fencing, idempotency, delete verification, and safe cutover. A sound design simultaneously protects **performance, scalability, tenant isolation, data residency, and the correctness of acknowledged writes**.
