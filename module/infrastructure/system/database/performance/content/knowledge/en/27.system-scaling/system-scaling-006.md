# Data Sharding: Choosing Keys and Limits of Multi-Shard Queries

## Learning Objectives

After this lesson, you will be able to:

- Explain how sharding distributes data horizontally across nodes and how it differs from partitioning within a single DBMS.
- Choose a shard key based on query patterns, distribution, stability, routability, and data growth.
- Compare range sharding, hash sharding, and directory-based sharding.
- Design single-shard queries to leverage locality and identify queries that must fan out.
- Evaluate the limits of JOINs, aggregations, sorting, pagination, uniqueness, and transactions across multiple shards.
- Plan data rebalancing, monitor skew, and benchmark cluster-wide performance.

## 1. What Scaling Problem Does Sharding Solve?

Sharding is a technique that splits data horizontally into subsets and places those subsets on different database nodes. Each node or node group manages a portion of the data, called a shard. When the application issues an operation, a routing layer determines which shard holds the record to read or write.

For example, a system with 300 million accounts might split data across 12 shards. Each shard manages a slice of accounts and their related transactions. Total storage capacity and processing power can grow as nodes are added, provided the workload distributes relatively evenly and the application routes effectively.

Within DATABASE_PERFORMANCE, sharding is a scaling option considered after understanding the workload, access paths, I/O, memory, transaction contention, and resource limits. Sharding can increase aggregate CPU, RAM, storage, and throughput by distributing load, yet it introduces routing, fan-out, synchronization, operational, and cross-shard query costs.

Sharding does not automatically make a single query faster. A query carrying a suitable shard key can hit one shard and exploit local data. A query lacking a shard key may have to target multiple shards, wait for responses, and merge results. For such queries, adding more nodes can increase total work instead of reducing it.

## 2. How Do Partitioning and Sharding Differ?

Partitioning typically splits one logical table into partitions managed by a single DBMS or cluster. Sharding distributes datasets across independent nodes or separately scalable storage units.

| Criterion | Partitioning | Sharding |
| --- | --- | --- |
| Data placement | Partitions managed by the same DBMS/cluster | Shards placed across multiple nodes or node groups |
| Routing | Optimizer/partition manager usually handles pruning | Application, proxy, or distributed layer routes by shard key |
| Resources | Usually still shares the machine's/cluster's resources | Can add CPU, RAM, I/O, and capacity via new nodes |
| Queries missing the key | May scan multiple partitions within the same DBMS | May fan out across multiple shards and merge results |
| Transactions | Usually within a single transaction domain | Multi-shard transactions may require a coordinator or saga |
| Operations | Manage partitions, indexes, statistics, and retention | Adds shard maps, rebalancing, routing, cross-shard queries, and failure handling |

A shard can still partition tables internally on that node. The system then has two layers: shard routing selects the node, while partition pruning selects the data slice inside the node.

## 3. Sharded Data Modeling

Suppose an application has accounts and transfers tables:

```sql
CREATE TABLE accounts (
    account_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    account_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (account_id)
);

CREATE TABLE transfers (
    transfer_id BIGINT NOT NULL,
    source_account_id BIGINT NOT NULL,
    target_account_id BIGINT NOT NULL,
    amount DECIMAL(19, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

When sharding, rows of `accounts` and `transfers` are split across nodes. One design places all accounts of a tenant on the same shard, while another distributes by account ID. This choice determines:

- Whether tenant-scoped queries can execute on a single shard.
- Whether transfers between two accounts stay on one shard or must coordinate across multiple shards.
- Whether a large tenant can create a hot shard.
- How many nodes system-wide reports must fan out to.
- Whether foreign keys, uniqueness, and transactions can be enforced locally.

A shard key is therefore a data architecture and application query-contract decision, not merely a column used to split row counts evenly.

## 4. Criteria for Choosing a Shard Key

A good shard key balances multiple goals:

1. **Query locality:** most critical queries supply the shard key and route to a single shard or small subset of shards.
2. **Load distribution:** key values spread row counts, storage, CPU, and I/O fairly evenly.
3. **Write distribution:** avoids funneling most INSERTs/UPDATEs into one shard or a few hot keys.
4. **Stability:** the key rarely changes over a record's lifetime, avoiding frequent data movement.
5. **Growth headroom:** data and traffic for a single key value do not exceed one shard's capacity.
6. **Business boundaries:** records frequently joined or updated in the same transaction can be co-located.
7. **Routability:** the application can derive the target shard from the request without an expensive lookup on every operation.
8. **Security and isolation:** if sharding by tenant or region, placement aligns with data boundaries.

No shard key is optimal for every query type. Rank query patterns by request share, latency target, and cost; pick a key supporting the bulk of critical workloads, then design separate paths for exceptional queries.

## 5. Choose by Query Pattern, Not Cardinality Alone

A column with many distinct values is not automatically a good shard key. What matters is whether the application usually knows that value at query time.

Examples:

- `tenant_id` often has high cardinality and appears in most B2B APIs. It can yield strong locality for single-tenant queries.
- `created_at` appears often in time-based reporting queries, yet if new writes always land on the shard holding the latest time range, that shard can run hot.
- `account_id` may distribute well and support single-account lookups, yet tenant-wide aggregate queries may have to fan out.
- `status` has low cardinality and skewed distribution, making it poorly suited as the sole shard key.

Before deciding, build a query pattern table:

| Query Pattern | Share | Keys Typically Available | Routing Goal |
| --- | ---: | --- | --- |
| Fetch order by ID within tenant | 45% | `tenant_id`, `order_id` | Single shard |
| Tenant's order list by date | 30% | `tenant_id`, `created_at` | Single shard or local partition |
| Tenant-wide report | 15% | `tenant_id` | Single shard if tenant data is colocated |
| System-wide report | 8% | date range, no tenant | Multi-shard, aggregate results |
| System-wide lookup by email | 2% | `email` | Needs global lookup/index or secondary routing |

These percentages are examples only. Rare query patterns with strict SLAs still require deliberate design; never let an essential operational query become an uncontrolled fan-out.

## 6. Range Sharding

Range sharding divides the key space into contiguous ranges and maps each range to a shard. Example:

```text
Shard A: customer_id  1 - 1,000,000
Shard B: customer_id  1,000,001 - 2,000,000
Shard C: customer_id  2,000,001 - 3,000,000
Shard D: customer_id  3,000,001 - 4,000,000
```

Advantages:

- Key-range queries can touch only a few shards.
- Adjacent data lives together, aiding range scans and certain reports.
- A range of data can be migrated to another shard as a clear unit.

Disadvantages:

- Ranges can become uneven in size or load.
- Monotonically increasing keys can concentrate new writes on the last shard.
- A large tenant or key cluster can outgrow the capacity of its assigned shard.
- Changing range boundaries requires moving data and updating routing metadata.

Range sharding fits when range queries are common and data distribution is manageable. Monitor size and throughput per range; never assume equal key ranges contain equal row counts.

## 7. Hash Sharding

Hash sharding applies a hash function to the shard key and maps the output onto shards or buckets.

Conceptual example:

```text
bucket = hash(tenant_id) mod 16
shard  = bucket_map[bucket]
```

Advantages:

- Distributes key values fairly evenly when the hash function and key distribution fit.
- Avoids hotspots from monotonically increasing keys if hash outputs spread well.
- Equality lookups on the shard key route straightforwardly.

Disadvantages:

- Range queries on the key typically must fan out.
- Changing shard count via direct modulo can remap most keys.
- Hashing does not cure a hot key if a single key value receives disproportionate traffic.

Hash sharding suits equality-lookup workloads needing load distribution. For tenant data, hashing `tenant_id` distributes tenants across shards, though an oversized tenant still lives on a single shard without a finer split layer.

## 8. Directory-Based Sharding

Directory-based sharding uses a lookup table or routing service to map a key, tenant, or bucket to a shard.

```text
tenant_id -> directory -> shard_id
```

Advantages:

- Can move a tenant or dataset without changing a fixed hash formula.
- Supports custom placement for large tenants or tenants with special requirements.
- Allows phased mapping updates.

Disadvantages:

- Every routing decision may require a directory lookup or cached mapping.
- The directory becomes a critical component requiring HA, backups, and observability.
- Cached shard maps can go stale during rebalancing.
- Must handle mapping versions, request forwarding, and in-flight writes during migrations.

A directory fits when flexibility, uneven tenant sizing, or policy-driven placement is required. Design caching, invalidation, and behavior when the directory is unreachable.

## 9. Virtual Shards and Consistent Hashing

A system can split the key space into far more virtual shards/buckets than physical nodes—for instance, 1,024 buckets mapped onto 16 nodes. When adding a node, the system moves a subset of buckets to the new node instead of recomputing a direct mapping across all keys.

Virtual shards help:

- Decouple logical data units from physical nodes.
- Migrate one bucket at a time under control.
- Rebalance storage and load incrementally.
- Support heterogeneous node capacities by assigning different bucket counts.

Consistent hashing is a family of techniques mapping keys onto a hash ring to minimize key remapping when nodes join or leave. Virtual nodes improve node placement distribution around the ring.

Consistent hashing does not automatically balance storage or traffic. If a shard holds a massive tenant or hot key, moving positions on the ring alone will not equalize load. Measure skew and maintain a strategy to split hot tenants/buckets.

## 10. Shard Keys, Primary Keys, and Uniqueness

When data is distributed, a local unique constraint on one shard does not automatically enforce global uniqueness across the system.

For example, each shard might define `UNIQUE(email)`. If the same email is written concurrently to two different shards, both shards can accept it because each sees only local rows.

Handling strategies:

- Route all records needing email uniqueness to the same shard using an email-derived key.
- Use globally unique IDs generated by an appropriate distributed mechanism.
- Use a global directory/uniqueness service to check and reserve keys before writing.
- Keep uniqueness checks in a central data domain if cost and throughput permit.

The primary key should usually include the shard key or be structured to aid routing and per-shard uniqueness. Even with global IDs like UUIDs or distributed IDs, probabilistic/global uniqueness semantics must be understood properly; foreign keys and local indexes remain essential.

### Global Secondary Indexes

When records must be found by an attribute other than the shard key, you can maintain a global secondary index or auxiliary directory:

```text
email -> tenant_id, shard_id, customer_id
```

Look up the email first to locate the shard, then read the customer from that shard. In return, the secondary index must stay consistent with the source data, can become a bottleneck itself, and must handle stale entries, retries, deletes, and migrations.

Do not treat a global index as free. It adds a write path, storage, replication, and another component requiring high availability.

## 11. Colocation: Placing Related Data Together

Colocation designs sharding so rows frequently queried or updated together live on the same shard.

For example, if a tenant owns customers, orders, and order items, sharding all of them by `tenant_id` can allow:

- Local JOINs between customers and orders on the same shard.
- Reading orders and items within a single local transaction.
- Local foreign keys if the DBMS supports them within shard scope.
- Aggregating a tenant's orders without cluster-wide fan-out.

For colocation to work, tables must share the same mapping rule and join predicates must include the shard key. If one table shards by tenant while another shards by order ID, JOINs become cross-shard.

Colocation can bloat a single shard if one tenant grows disproportionately large. Plan mitigations for large tenants, such as sub-sharding by `tenant_id` plus account/order buckets, or isolating that tenant onto a dedicated shard via a directory.

## 12. Routing Queries to Shards

The routing layer inspects requests/queries to determine target shards. It can live in:

- A client library inside the application.
- A database proxy or gateway.
- Middleware or the data access layer.
- The query coordinator of a distributed database platform.

A query with an equality predicate on the shard key can usually route to one shard:

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE tenant_id = ?
  AND order_id = ?;
```

If `tenant_id` is the shard key and all order tables are colocated by tenant, the router selects exactly one shard.

A query without the shard key:

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE status = 'PENDING';
```

may have to hit every shard because any shard could hold `PENDING` orders. The router cannot infer placement from `status` alone without an auxiliary index/directory.

### Shard Key Must Be Present at the Application Layer

APIs should propagate explicit tenant/account/shard context rather than forcing the data access layer to search the entire cluster every time.

Example:

```java
public Order findOrder(long tenantId, long orderId) {
    Shard shard = shardRouter.forTenant(tenantId);
    return orderRepository.findById(shard, tenantId, orderId);
}
```

This is pseudocode. In a real system, shard context must be derived and verified from authenticated identity and permissions, never blindly trusting a client-supplied tenant ID. If the router receives an invalid tenant context, cross-tenant data leakage can occur.

## 13. Single-Shard vs. Multi-Shard Queries

A **single-shard query** routes to one shard. It can typically use local transactions and local indexes, achieving latency close to that single node plus routing/network overhead.

A **multi-shard query** must touch two or more shards. It can take the form of:

- A query matching a known subset of shards.
- Scatter-gather across all shards followed by merging.
- A distributed query where a coordinator pushes partial work down to each shard.
- A JOIN or aggregation requiring data from multiple shards.

Single-shard queries are far easier to tune and predict. Multi-shard queries add network round trips, fan-out, merging, timeout coordination, and tail latency.

## 14. Fan-Out and Multi-Shard Query Costs

Fan-out happens when one request dispatches work to multiple shards. If a query fans out to `N` shards, the system must manage `N` sub-requests, their responses, and the merge step.

Costs include:

- Network request/response per shard.
- Execution CPU and I/O at each shard.
- Connections and concurrency across the cluster.
- Memory to hold intermediate results.
- Waiting for the slowest shard if all results are required.
- Error handling when some shards time out or become unavailable.

If the router dispatches in parallel, completion time is usually governed by the slowest shard plus merge overhead. As shard count grows, the probability that at least one shard hits high tail latency rises too. If dispatched sequentially, latency approaches the sum of all shard times.

Fan-out also multiplies load. A request rate of 100/sec hitting 20 shards generates roughly 2,000 sub-queries/sec if every shard is queried. Concurrent fan-out requests can saturate the entire cluster.

### Bounding Fan-Out

Designs need:

- A maximum shard count per request.
- Limits on concurrent sub-requests.
- An overall deadline and per-shard timeouts.
- Cancellation when the parent request expires.
- Backpressure and bounded queues.
- Explicit partial-result policies if business rules tolerate them.
- Circuit breakers or isolation for unhealthy shards.

Never allow unbounded fan-out merely because spawning futures/threads is easy. Calculate the total sub-queries a burst can trigger.

## 15. Multi-Shard Queries with ORDER BY and LIMIT

Suppose you need the 20 newest orders system-wide across 8 shards; any shard may hold part of the global top 20.

One strategy pushes `ORDER BY created_at DESC LIMIT 20` to each shard, then merges up to 160 candidates at the coordinator and picks the global top 20.

```text
Shard 1: top 20 ----\
Shard 2: top 20 -----\
Shard 3: top 20 ------> merge/sort -> global top 20
Shard ... -----------/
Shard 8: top 20 ----/
```

Pushing `LIMIT` down reduces network payload compared to fetching all rows, yet the coordinator must still merge results. You need a deterministic sort order and a unique tie-breaker, such as `(created_at, order_id)`.

Simply taking `LIMIT 20` on each shard without enforcing identical ordering and merging properly yields incorrect global results.

### OFFSET Pagination

Deep pagination like `OFFSET 100000 LIMIT 20` is expensive even on a single shard. Across multiple shards, each shard may have to skip rows and return extra candidates for the coordinator to merge.

Global offset cannot simply send the same offset to every shard and concatenate results. The global position must be computed after merging ordered streams.

### Keyset Pagination

Keyset pagination uses the last item of the previous page as a cursor. Across multiple shards, the cursor must contain the sort key and a unique tie-breaker, such as:

```text
cursor = (created_at, order_id)
```

Each shard returns rows after the cursor in the same order; the coordinator merges the streams and selects the next page. Without a unique ordering, pages can duplicate or skip rows.

Cursors also require defined snapshot/consistency semantics. If new rows are inserted while a user pages forward, results may shift depending on isolation and cursor construction.

## 16. Multi-Shard Aggregations

For associative/combinable aggregations, each shard computes partial results and the coordinator merges them.

Example with `COUNT` and `SUM`:

```text
Shard 1: count=100, sum=2500
Shard 2: count=80,  sum=1700
Shard 3: count=50,  sum=900
Coordinator: count=230, sum=5100
```

`AVG` must never be computed by averaging per-shard `AVG` values when shards hold different row counts. Aggregate `SUM` and `COUNT` separately, then compute:

```text
global_avg = sum(all shard sums) / sum(all shard counts)
```

`COUNT DISTINCT`, exact percentiles, medians, and complex aggregations require heavy data movement or specialized structures. Approximate sketches can be used if the business tolerates error bounds and the system supports them.

### Group By

When running `GROUP BY` on an attribute other than the shard key, the same group can appear on multiple shards. Each shard returns partial groups, and the coordinator merges them by group key.

If group cardinality is huge, intermediate data can exceed the final result size. Push filters down to shards, narrow date/data ranges, and consider pre-aggregation or stream-updated summary tables.

## 17. Multi-Shard JOINs

JOINs are most efficient when both datasets reside on the same shard via a colocation key. The database node can then execute local nested loop, hash, or merge joins.

For example, if `orders` and `order_items` are both sharded by `tenant_id`, tenant-filtered queries can join locally:

```sql
SELECT o.order_id, i.product_id, i.quantity
FROM orders o
JOIN order_items i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id
WHERE o.tenant_id = ?
  AND o.order_id = ?;
```

In some schemas, `tenant_id` is denormalized into child tables to enable routing and enforce colocation; constraints and application logic must keep it consistent.

### Cross-Shard JOINs

If tables A and B live on different shards, the system may need to:

- Broadcast the smaller table to shards holding the larger table.
- Repartition/shuffle data by the join key over the network.
- Issue multiple queries and join in the application service.
- Replicate small dimension/reference data onto every shard.

Each option carries network, memory, consistency, and operational costs. Broadcasting a small table can work if it rarely changes and stays bounded in size; shuffling millions of rows is very expensive.

Avoid unbounded cross-shard JOINs on interactive request paths. For large reports, consider ETL/data warehouses or materialized aggregates instead of forcing an OLTP cluster to run cross-shard analytics.

## 18. Single-Shard vs. Multi-Shard Transactions

Transactions touching only one shard can use the database node's local ACID transactions. This is why shard key selection and colocation aim to keep related business operations on a single shard.

Multi-shard transactions require coordinating commits across nodes. A common protocol is two-phase commit (2PC): a coordinator asks participants to prepare, then commits or rolls back based on the global decision.

2PC can provide atomicity per protocol and engine support, yet adds:

- Network round trips between the coordinator and each shard.
- Prepared transaction states that can linger if the coordinator crashes.
- Dependency on coordinator and participant availability and recovery.
- Longer lock or resource hold durations.
- Higher commit latency and timeout-handling complexity.

Not all sharding platforms support distributed transactions identically. Carefully check consistency, isolation, failure recovery guarantees, and version limits.

### Sagas and Eventual Consistency

For business workflows spanning multiple shards or services, a saga breaks the workflow into local transactions paired with compensating actions if a step fails.

Example order flow:

1. Create order and reserve inventory on the inventory shard.
2. Record payment request on the payment shard.
3. If payment succeeds, confirm the order.
4. If payment fails, emit a compensating action to release inventory.

A saga is not equivalent to a global ACID transaction. Temporarily, shards reflect intermediate states; APIs and domain logic must understand those states and support retries and idempotency.

Transactional outbox, inbox/deduplication, and idempotency keys are commonly used to reliably pass events between steps.

## 19. Foreign Keys and Global Constraints

Local foreign keys work when parent and child tables share the same shard. If two tables are sharded differently, the database usually cannot enforce cross-node FK constraints directly.

The application must then manage referential integrity, check existence, or rely on a central service/metadata store. This introduces race conditions if a parent row is deleted concurrently with child row creation.

Global unique constraints face the same challenge. `UNIQUE(email)` on each shard only enforces uniqueness within that shard. System-wide uniqueness requires a global index, directory, or routing all records sharing that email to the same shard.

Do not silently drop data constraints just to make sharding easier. Document explicitly which constraints are enforced locally by the DB, which require global mechanisms, and how the system behaves if the verification service is unavailable.

## 20. Hot Shards and Data Skew

Shard skew occurs when data volume or load distributes unevenly across shards. In a 12-shard cluster, if one shard hits 90% CPU while others sit mostly idle, overall capacity is bottlenecked by that hot shard.

Common causes:

- One tenant is far larger than others.
- One account or product draws disproportionate requests.
- Monotonically increasing range keys funnel writes onto the last shard.
- A hash key distributes rows evenly, yet access patterns are skewed.
- One shard serves heavier reporting or maintenance tasks.
- Certain shards have divergent indexes, statistics, or storage health.

Measure both data skew and workload skew:

- Rows, bytes, and index size per shard.
- CPU, memory, IOPS, throughput, and latency per shard.
- Requests/s, transactions/s, and query mix per shard.
- Lock waits, queue depth, connection usage, and replication lag.
- Top keys/tenants by traffic, with security controls.

Evenly distributed row counts do not guarantee even CPU or I/O. Two shards with identical row counts can have vastly different load if one holds a hot key.

## 21. Handling Hot Tenants or Hot Keys

In multi-tenant systems, sharding by tenant gives strong locality and isolation for typical tenants. However, an extremely large tenant can outgrow a single shard.

Options:

- Place large tenants on dedicated shards via directory mapping.
- Sub-shard large tenants by account/order bucket.
- Use a composite key `(tenant_id, bucket_id)` for large tables.
- Offload read-heavy workloads to replicas or appropriate read models.
- Cache hot data when semantics allow.
- Rate-limit or throttle hot-key requests to protect the cluster.

Splitting one tenant across multiple shards turns tenant-wide queries into fan-out queries. Apply this only to tenants large enough to justify multi-shard coordination.

## 22. Rebalancing and Resharding

Rebalancing adjusts data/load distribution across existing shards or when adding/removing nodes. Resharding may change the shard key, shard count, bucket map, or data mapping scheme.

The process typically involves:

1. Defining the data slice to move.
2. Provisioning destination shards with matching schemas and indexes.
3. Copying historical data in background batches.
4. Syncing changes occurring during copy via CDC, log streams, or controlled dual-writes.
5. Verifying row counts, checksums, constraints, and replication positions.
6. Cutting over the routing map safely.
7. Handling in-flight requests and stale mapping caches.
8. Monitoring errors, latency, and load post-cutover.
9. Keeping a rollback or forward-fix plan within consistency constraints.
10. Deleting source data only after confirming zero remaining requests or dependencies.

Dual-writes can diverge if one side succeeds and the other fails. If used, require idempotency, reconciliation, and an unambiguous source of truth. CDC or log-based replication lowers divergence risk yet must handle ordering, duplicates, and lag.

Never flip routing before the destination holds consistent data. Never delete source data immediately after cutover before a verification period and recovery window have passed.

## 23. Versioning Shard Maps and Routing Caches

Shard maps can reside in a directory service, metadata database, or cached application configuration. When mappings change, multiple application instances may hold stale versions.

Designs should include:

- A mapping version or epoch.
- Cache TTLs and invalidation/push update mechanisms.
- Rules for handling requests arriving at an old shard post-cutover.
- Temporary forwarding or redirects if supported by the platform.
- Rejecting writes on the old shard once migration completes.
- Audit logs for mapping changes.

During rebalancing, define clearly which shard owns writes. If two nodes accept writes for the same key without a synchronization protocol, data can diverge.

## 24. Per-Shard Replication and Consistency

Each shard can have its own primary and replicas. Replication improves fault tolerance and can scale reads, though replica lag affects read-after-write and reporting.

Clarify:

- Can reads go to replicas or must they hit the primary?
- Is read-your-writes required?
- What is the maximum tolerable replica lag?
- On failover, how does shard routing update endpoints?
- How are active transactions impacted?
- Does a single failing shard fail an entire fan-out request?

Routing reads to replicas does not eliminate query fan-out. A multi-shard query can read from each shard's replica, yet you must define consistency across the merged result and snapshot alignment.

## 25. Limits of Multi-Shard Queries

Important constraints to factor into API design:

- **Missing shard key:** the router may have to scatter-gather cluster-wide.
- **Cross-shard JOINs:** require broadcasts, shuffles, or application-side joins.
- **Global aggregations:** must merge partial results; some operations demand heavy data transfer or approximation algorithms.
- **`ORDER BY` / `LIMIT`:** require ordered merging and deterministic tie-breakers.
- **Pagination:** deep offsets and global cursors are more complex than single-shard.
- **Uniqueness / FKs:** local constraints do not automatically enforce cluster-wide integrity.
- **Multi-shard transactions:** introduce coordinators, network hops, and failure modes.
- **Fan-out:** multiplies sub-requests, tail latency, memory, and connection pressure.
- **Partial failure:** a single shard timeout can yield incomplete results.
- **DDL / schema migrations:** must roll out compatibly or synchronously across shards.

Before permitting fan-out queries in interactive APIs, define maximum shard counts, timeouts, concurrency caps, whether partial results are acceptable, and response size limits.

## 26. Designing Queries to Minimize Fan-Out

Principles:

1. Include the shard key in predicates whenever business context provides it.
2. Route from authenticated tenant/account context rather than searching cluster-wide.
3. Push filters, projections, aggregations, and limits down to shards before returning data to the coordinator.
4. Target only required shards; never broadcast by default.
5. Colocate tables frequently joined or updated together.
6. Build deliberate global lookup indexes for queries lacking a shard key.
7. Separate global reports scanning large datasets from interactive request paths.
8. Cache or materialize aggregate results where freshness allows.
9. Cap fan-out concurrency and enforce deadlines.
10. Track the ratio of single-shard to multi-shard queries.

Example API with tenant context:

```http
GET /tenants/42/orders/9001
```

The router maps tenant 42 to its shard and queries the order directly. A system-wide admin reporting API:

```http
GET /admin/orders?status=PENDING
```

may need to fan out. Because this is an admin endpoint, use longer timeouts, rate limits, async exports, or a read warehouse instead of letting interactive requests generate unbounded load.

## 27. Observability for Sharded Clusters

Dashboards showing only cluster-wide averages can hide a hot shard. Inspect both totals and per-shard breakdowns.

| Group | Metrics |
| --- | --- |
| Routing | Single-shard ratio, fan-out count, routing lookup latency, stale map errors |
| Load | Requests/s, transactions/s, query mix per shard |
| Latency | p50/p95/p99 per shard and end-to-end, slowest shard contribution |
| Data distribution | Rows, bytes, index size, bucket/tenant size |
| Resources | CPU, memory, IOPS, throughput, storage latency, network |
| Contention | Lock waits, deadlocks, connection queues, worker saturation |
| Replication | Lag, apply throughput, failovers, and replica health |
| Reliability | Timeouts, partial failures, retries, coordinator errors, rebalance progress |

Propagate trace IDs across parent requests and sub-queries. Record shard ID, query fingerprint, and per-shard duration to pinpoint which shard drives tail latency.

Avoid putting raw tenant IDs or personal data into metric labels if cardinality or security policies forbid it. Use tenant tiers, shard IDs, and controlled top-key sampling.

## 28. Benchmarking Shard Keys and Multi-Shard Queries

Benchmarks must evaluate both distribution effectiveness and query limits.

### Preparing the Workload

- Identical total row counts, data sizes, and indexes across candidate designs.
- Both uniform and skewed tenant/key distributions to simulate hot tenants.
- Realistic mix of single-shard and multi-shard queries.
- Equality, range, aggregation, JOIN, sort, and pagination queries.
- Consistent durability, replication, and failover assumptions.
- Representative concurrency, request rates, and network latency.

### Metrics to Compare

- Total throughput and per-shard throughput.
- End-to-end p50/p95/p99 and slowest-shard duration.
- Fan-out count and sub-queries per request.
- Bytes transferred between client, coordinator, and shards.
- CPU, memory, I/O, and connection utilization per shard.
- Skew across row counts, storage size, and request rates.
- Error/timeout/partial-result rates.
- Rebalance duration, data movement, and write amplification.

### Controlled Experiments

1. Run a single-shard workload first to establish a baseline.
2. Run fan-out workloads across 2, 4, 8, and more shards.
3. Step up concurrency and observe tail latency.
4. Introduce a hot tenant/key to measure skew.
5. Compare alternative shard keys under the same workload.
6. Test queries missing the shard key to quantify scatter-gather cost.
7. Measure aggregations, JOINs, and pagination separately.
8. Simulate a slow or unavailable shard to test partial failures.
9. Run a test rebalance and measure foreground impact.
10. Verify result correctness, not just high throughput.

## 29. Example: Choosing a Shard Key for a Multi-Tenant System

Suppose a SaaS platform serves 20,000 tenants: 95% small, 4% medium, and 1% very large. Most APIs include `tenant_id`, while admin reports require system-wide aggregations.

### Option A: Hash `tenant_id`

- Tenants distribute fairly evenly across shards.
- Single-tenant requests hit one shard.
- Customer/order/item tables can colocate by tenant.
- Large tenants can still create hot shards if a shard hosts one or more huge tenants.
- System-wide reports must fan out.

### Option B: Range `tenant_id`

- Adjacent tenant groups sit on the same shard.
- Tenant-range queries can hit a subset of shards.
- If `tenant_id` increases over time, new tenants concentrate in the last range.
- Requires range splits when sizes or loads diverge.

### Option C: Directory Mapping

- Small tenants distribute across shared buckets.
- Large tenants receive dedicated shards or multiple buckets.
- The router checks a directory/cache to locate the shard.
- Requires managing mapping versions and rebalancing.

For this workload, hashing `tenant_id` or using directory mapping generally fits better than pure range sharding when APIs are tenant-scoped. Directory mapping offers greater flexibility under extreme tenant size skew, at the cost of an added routing component. Final selection should be driven by traffic distribution, not tenant count alone.

For massive tenants, a two-level model can be used: `tenant_id` selects the data group, while a `sub_key` such as an account/order bucket splits hot data. Tenant-wide queries then fan out within that tenant's shards; APIs must budget for or avoid that cost using precomputed aggregates/read models.

## 30. Architectural Patterns for Global Queries

Not every system-wide query should fan out directly across OLTP shards. Alternatives include:

- **Read replicas per shard:** offload reads, though results still need merging and lag handling.
- **Global indexes/directories:** support lookups by non-shard-key attributes.
- **Materialized aggregates:** update summaries via events or batches so reports avoid scanning all shards.
- **Search services:** index searchable fields and return document IDs/shard references.
- **Data warehouses/lakes:** serve global analytics, large joins, and long-term history.
- **Event streams:** emit events from each shard to build consolidated read models.

Each read model has its own freshness, consistency, and update cost. Define acceptable data staleness and how duplicate, late, or out-of-order events are handled.

## 31. Process for Selecting a Shard Key

1. **Collect query patterns.** Classify queries by frequency, latency target, data read, and available keys.
2. **Identify business boundaries.** Group entities routinely read/written together, such as tenant, account, or customer.
3. **Measure key distributions.** Calculate rows, storage bytes, request rates, and write rates per key value.
4. **Evaluate locality.** Measure the percentage of queries routable to a single shard.
5. **Compare range/hash/directory.** Assess skew, hotspots, range scans, mapping overhead, and scalability.
6. **Check constraints.** Review PKs, uniqueness, FKs, transactions, and global lookups.
7. **Simulate multi-shard queries.** Measure fan-out, merges, JOINs, aggregations, and pagination.
8. **Design rebalancing.** Define movable buckets/ranges, shard map versioning, and cutover steps.
9. **Benchmark with realistic loads.** Include uniform and skewed data, concurrency, networking, and failure modes.
10. **Lock down the routing contract.** Ensure APIs, repositories, and batch jobs propagate shard context consistently.

## 32. Common Mistakes

- **Choosing a key only to balance row counts.** Query locality and workload skew can still be terrible.
- **Using monotonically increasing keys with range sharding without hotspot control.** New writes hammer the final shard.
- **Hashing a shard key while needing frequent range queries.** Queries may fan out cluster-wide.
- **Sharding by tenant while ignoring mega-tenants.** One tenant can overheat a shard and cap capacity.
- **Omitting the shard key from APIs/queries.** Forces the router to scatter-gather.
- **Allowing unbounded fan-out.** A single request spawns too many sub-queries and saturates the cluster.
- **Joining non-colocated tables in OLTP requests.** Network shuffles or application joins become prohibitively expensive.
- **Averaging per-shard `AVG` values directly.** Produces wrong results whenever shard row counts differ.
- **Using deep `OFFSET` for global pagination.** Forces every shard and the coordinator to process and discard huge row sets.
- **Assuming local unique indexes enforce global uniqueness.** Duplicates can still occur on other shards.
- **Ignoring multi-shard transaction semantics.** 2PC or sagas carry failure modes and latencies very different from local transactions.
- **Rebalancing without versioning the shard map.** Requests can write to old and new nodes simultaneously.
- **Watching only cluster-wide averages.** One hot shard can stay hidden behind normal cluster averages.
- **Running large reports as OLTP fan-out.** Creates resource contention with foreground business traffic.

## 33. Pre-Sharding Checklist

- [ ] Query patterns and single-shard vs. multi-shard ratios have been measured.
- [ ] The shard key is present in most critical queries.
- [ ] Distribution of rows, bytes, CPU, and request rates by key has been checked.
- [ ] Hot tenants, hot keys, and range hotspots have been evaluated.
- [ ] Range, hash, directory, or virtual buckets were chosen with clear justification.
- [ ] Tables frequently joined or updated in transactions are colocated where possible.
- [ ] Cross-shard uniqueness and foreign key strategies are defined.
- [ ] Fan-out caps, timeouts, concurrency limits, and partial-result policies are in place.
- [ ] Global `ORDER BY`, `LIMIT`, aggregations, and pagination merge correctly.
- [ ] Cross-shard JOINs are excluded from interactive paths unless explicitly budgeted.
- [ ] Multi-shard transactions have clear semantics, recovery, and idempotency.
- [ ] Shard maps have versioning, cache invalidation, and cutover procedures.
- [ ] Rebalancing, resharding, and rollback/reconciliation plans exist.
- [ ] Dashboards report per-shard and end-to-end metrics.
- [ ] Benchmarks cover uniform load, skewed load, slow shards, and partial failures.

## Conclusion

Sharding distributes data across multiple nodes to scale aggregate capacity and processing power, yet its effectiveness hinges primarily on the shard key and query locality. Choose keys based on query patterns, data distribution, write load, business boundaries, and growth headroom; range sharding aids range scans but risks hotspots, hash sharding spreads equality lookups well but fans out range queries, and directory sharding provides flexibility at the cost of managing mappings. Multi-shard queries pay costs in fan-out, merging, JOINs, aggregations, pagination, consistency, and partial failures. Colocate related data, bound fan-out, design uniqueness and transactions explicitly, and monitor per-shard alongside end-to-end latency. Rebalancing demands versioned shard maps and safe migration workflows. Adopt sharding only after measuring workloads and single-node limits, and validate gains with realistic benchmarks.
