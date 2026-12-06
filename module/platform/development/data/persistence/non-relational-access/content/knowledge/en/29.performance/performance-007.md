# Detecting Hot Keys, Oversized Partitions, and Distributed Queries

## 1. Objectives and Context

A Java system can add more MongoDB, Redis, Cassandra, or Neo4j nodes and still suffer steep latency spikes during peak hours. The cause is not necessarily a cluster-wide resource shortage: sometimes one key receives most of the traffic, one partition grows too large, or one query must gather data from many places before returning results.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we examine how Java uses drivers to read/write document, key-value, wide-column, and graph models; here the focus is on **detecting with metrics and query plans** three performance issues:

- **Hot key:** a logical key or object receiving far more requests in a time window than the rest, or than its host node can serve.
- **Oversized/large partition:** a storage unit or access unit holding too much data, making reads, writes, compaction, transfer, or recovery expensive. What counts as "too large" depends on the storage model and workload.
- **Distributed query / fan-out:** a request that touches multiple shards, nodes, partitions, or relationship branches and then merges results. The degree and execution location differ across databases.

These three phenomena **can occur together**, yet they are not synonymous. A tiny key can be hot due to extreme request rates; a giant partition may receive little traffic; a distributed query can be slow even when no individual shard is hot. Before optimizing, pinpoint the exact cost type and bottleneck.

### Introductory Scenario

An ordering service uses four data stores:

- **Redis:** caches promotion lists and counts promo code usages.
- **MongoDB:** stores orders, sharded by a business key.
- **Cassandra:** stores order status event history by tenant and time.
- **Neo4j:** queries relationships across customers, products, and user groups.

During a flash sale, `GET /campaigns/current` jumps from 10 ms to 400 ms p99, with one Redis node hitting high CPU while other nodes sit idle. Meanwhile, order reports run slowly because they read across many shards; timeline queries for one large tenant trigger partition-size warnings in Cassandra. These are three distinct incidents requiring different diagnostics and fixes.

## 2. Distinguishing Data Units Across Each NoSQL Store

| System | Unit that can get "hot" | Unit that can get too large | Common fan-out pattern |
| --- | --- | --- | --- |
| **Redis / Redis Cluster** | One key, hash slot, slot primary node; ops on a big key | Very large string, hash/list/set/zset, or key structure | Client reads many keys across slots/nodes; many round trips |
| **MongoDB sharded cluster** | Frequently updated document, shard-key range, chunk/shard | Document near BSON size limit, data clustered on one shard or indivisible chunk; partition differs from Cassandra | `mongos` routes queries to multiple shards, then merges/sorts/limits |
| **Cassandra** | Partition key / token range and nodes holding replicas | Partition with too many rows, tombstones, or bytes, causing heavy scans/compactions | Reading multiple partitions or replicas; app/coordinator fan-out and consistency levels |
| **Neo4j** | High-degree node, starting node set, or heavy repeated queries | Node/relationship or edge sets too large for traversal workloads; no Cassandra-style partitions in standard Cypher | Expanding many graph paths, joins, sorts; multi-graph/remote queries where architecture supports them |

**Terminology note:** "partition" does not mean the same thing across Redis Cluster (hash slot), Cassandra (partition key), and MongoDB (chunk/shard). In Neo4j, traversing many relationship branches in one query is **computational fan-out**, not necessarily a cross-machine query. Never infer network scatter-gather merely because a Neo4j cluster has multiple members.

## 3. Recognizing Symptoms via Metrics Before Optimizing

### 3.1. What Should You Measure?

Looking only at cluster-wide average CPU easily hides load skew. Measure **by endpoint, query type, and node/shard**:

| Metric group | Practical indicators | Diagnostic questions |
| --- | --- | --- |
| Latency | p50, p95, p99, timeouts, queue wait | When did tail latency spike, and on which call path? |
| Load and distribution | Requests/s, operations/s, bytes/s, estimated top keys or top partitions, max/avg per node | Is a tiny subset of keys or nodes taking most of the load? |
| Resources | CPU, memory, disk I/O, network, connection pools, threads/queues | Is the hot node bottlenecked on CPU, disk, network, or connection limits? |
| Size and structure | Key size, document size, partition size, row/tombstone count, relationship count | Does a single entity hold too much data or too many edges to traverse? |
| Query cost | Documents examined/returned, keys scanned, partitions touched, shard count, plan operators | How much data does the query read to return one result page? |
| Contention | Concurrent writes to one object, retries, contention, locks, or CAS conflicts | Is latency caused by update contention on the same key? |

Useful ratios:

```text
hot_key_share      = operations_on_key / total_operations
node_skew          = max(node_ops_per_sec) / average(node_ops_per_sec)
read_amplification = records_or_rows_examined / records_returned
fanout             = number of shards / partitions / remote calls touched per request
```

Example: an 8-node cluster handles 12,000 operations/s total. Evenly distributed, that is ~1,500 operations/s per node. Yet if one key receives 8,000 operations/s and routes to one node, that node's load is at least ~5.3× the average; simply adding nodes will not split that key. These ratios are **investigation signals**, not universal failure thresholds; weigh them against each node's actual capacity and the observation window.

### 3.2. Observing Over Time and by Access Group

A performance dashboard should let you correlate:

1. **Timing:** mark when p99 rose, deployments, traffic shifts, failovers, imports, or campaigns.
2. **Operation type:** distinguish `GET` vs `SET`, reads vs writes, key lookups vs scans, transactions vs batches.
3. **Component:** inspect per-node, per-shard, and per-partition metrics rather than cluster averages alone.
4. **Query characteristics:** group by normalized operation/query shape; never attach user IDs or full keys as labels.
5. **Impact:** compare throughput, p95/p99, error rates, CPU, and fan-out before and after changes.

Counting top keys needs an affordable measurement strategy: sampling, application telemetry, LFU statistics, or rate-limited tracing. **Never** store raw keys, tenant IDs, or order IDs as unbounded metric labels; that risks exploding observability storage and leaking data. When identifying specific keys, record protected samples with short retention.

## 4. Hot Keys: Symptoms, Causes, and How to Distinguish Them

A key can be hot from **reads**, **writes**, or mixed operations:

- **Hot read:** `campaign:current` is fetched on every request; mass cache misses trigger simultaneous backend source queries.
- **Hot write:** `inventory:sku-123` or `global:request-count` is incremented on every transaction, funneling load onto one node/object.
- **Hot slot/range:** distinct keys share one Redis hash slot or MongoDB shard-key range; one node gets hot without a single dominant key.
- **Hot tenant:** one tenant holds far more records and traffic than others; sharding by tenant alone concentrates all that big tenant's work in one place.
- **Skewed time distribution:** monotonically increasing timestamp keys concentrate all fresh writes at the tail range, causing hotspots despite high key counts.

Typical symptoms are p99 climbing sharply with throughput, one node showing far higher CPU/network than peers, queues/latency clustering on specific operations, and small returned payloads alongside heavy processing costs.

### 4.1. Choosing Remedies by Hotspot Type

| Phenomenon | Mitigation approach | Trade-offs to account for |
| --- | --- | --- |
| One **hot-read** key, rarely changing | Short-TTL local cache, request coalescing/singleflight, jittered TTLs, prewarming | Stale reads possible; needs invalidation rules; higher app memory |
| One **hot-write** key | Sharded counters/buckets with aggregation, write batching, debounced updates | May require eventual consistency, multi-bucket reads, added complexity |
| Hot tenant on single-dimension shard key | Split by high-cardinality secondary key, isolate large tenant workloads, appropriate bucketing | Tenant-wide aggregate queries may require fan-out |
| Group of keys sharing one slot/node | Rebalance keyspace/slots or shard key; avoid unnecessary hash tags | Rebalancing uses network and carries operational impact |
| Cache stampede | Per-key locks/singleflight, stale-while-revalidate if allowed, TTL jitter | Must control lock hold time and data freshness |

**Never arbitrarily shard an object requiring strong atomicity.** For inventory counts, balances, quotas, or idempotency keys, splitting into multiple keys can break consistency. Define business invariants and reconciliation mechanisms before picking sharded counters.

## 5. Oversized Partitions: More Than Just Running Out of Disk

Large partitions usually stem from key designs that group too many records or lack retention bounds:

- Cassandra partition keyed by `tenant_id` with no time bucket; years of tenant events pile into one partition.
- A MongoDB document accumulating an unbounded history array, raising read/update costs and approaching the BSON document limit.
- Redis storing an entire tenant's activity in one unbounded hash/list; accessing many elements or deleting the huge key triggers spikes.
- A graph with one "hub" node connected to millions of edges; expanding from that node produces massive intermediate sets.

Oversized partitions manifest differently: reading huge sets, memory allocations, GC, compaction, tombstone scans, network transfers, or load-balancing difficulty. Distinguish **physical size**, **row/element count**, **single-read breadth**, and **access frequency**. A huge partition read in tiny slices may still meet SLAs, whereas a small partition updated tens of thousands of times per second still runs hot.

### 5.1. Redesigning with Controlled Bucketing

Instead of storing all events under one tenant:

```text
Old partition key:
  tenant_id

New partition key (example):
  (tenant_id, day_bucket, bucket_id)
```

`day_bucket` bounds data time span inside one partition; `bucket_id` subdivides further when a single tenant still generates too many events per day. For instance, picking `bucket_id = hash(event_id) mod 8` spreads writes; pick bucket count from real traffic, because timeline queries must read up to 8 partitions per day and merge them.

The design trade-off pulls in two opposite directions:

- **Smaller partitions:** improve write/storage spread, shrink single-partition size, and ease maintenance.
- **More partitions to read:** increase fan-out, round trips, merge/sort logic, consistency complexity, and latency.

Set a **max partitions per request** budget, bound time ranges, pagination, and retention, then validate bucket sizes on production-like data distributions. There is no single "standard partition size" across all NoSQL stores.

## 6. Distributed Queries and Fan-Out: Why Small Result Sets Can Still Be Slow

A query returning 20 records may touch thousands of records or multiple nodes:

```mermaid
flowchart LR
    A[Java API: fetch 20 newest orders] --> B[Coordinator / router]
    B --> C[Shard or partition 1]
    B --> D[Shard or partition 2]
    B --> E[Shard or partition 3]
    C --> F[Merge + sort + limit]
    D --> F
    E --> F
    F --> G[20 results returned]
```

In a MongoDB sharded cluster, `mongos` may broadcast queries to many shards if filters cannot target specific shards, then merge results. In Redis Cluster, multi-key operations face hash-slot constraints, and clients may fan out independent requests across nodes. In Cassandra, multi-partition reads must be planned around the data model and coordinator/driver; never assume the DB executes arbitrary distributed scans efficiently. In Neo4j, multi-branch graph traversals, joins, and sorts can create massive computational fan-out **on a single server**; multi-graph/remote queries apply only where architecture and features are configured for them.

Fan-out latency can be governed by the slowest leg, alongside network, merge, and queuing:

```text
approximate_request_latency
  ≈ routing_overhead
  + max(latency_of_parallel_subrequests)
  + merge_or_sort_cost
  + response_transfer
```

This is a qualitative model for **parallel** fan-out; with tight concurrency limits or sequential page reads, total latency can be higher. Do not mechanically sum all node latencies when subrequests truly execute in parallel.

### 6.1. Distinguishing Targeted Queries from Scatter-Gather

- **Targeted:** supplies enough shard/partition key information to hit one or a few relevant nodes.
- **Scatter-gather:** lacks routing predicates or needs data across many locations; must scan and merge multiple sources.
- **Intentional fan-out:** the system genuinely needs tenant-, region-, or time-wide reports; the right fix is usually batching, materialized views, offline jobs, or paginated APIs—you cannot "force" data onto one shard if it inherently spans all shards.

Inspect **actual execution plans**, touched node/shard counts, rows read, and per-stage timings rather than guessing from query text or cluster node counts.

## 7. MongoDB: Detecting Shard Hotspots and Scatter-Gather

### 7.1. Signals and Metrics to Check

On a MongoDB sharded cluster, watch for:

- Uneven read/write throughput and CPU/I/O across shards.
- One shard-key value range receiving most new writes or queries.
- `explain("executionStats")` showing `totalDocsExamined` far exceeding `nReturned`, or hitting multiple shards with a merge/sort stage.
- Common queries missing the shard key (or lacking enough fields for selective routing).
- Imbalanced chunks/balancer/resharding and storage; one key range may hold heavy data or heavy workload even when byte counts look balanced.

Example API querying a tenant's newest orders:

```javascript
db.orders.find({
  tenantId: "tenant-A",
  status: "PENDING"
})
.sort({ createdAt: -1, _id: -1 })
.limit(50)
.explain("executionStats")
```

Inspect `winningPlan`, shard-level stages (when run through `mongos`), `totalKeysExamined`, `totalDocsExamined`, `nReturned`, and execution time. Output varies by MongoDB version and topology; a single explain measures one execution and can behave differently under concurrent load.

### 7.2. Tuning Queries and Shard Keys

A candidate index matching **this filter/sort pattern**:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
```

This is an example to verify with explain and realistic traffic, not a mandatory index for every collection. Indexes add write and storage costs. Adding an index reduces scanned records, **yet does not guarantee targeting a single shard**; routing is governed by the shard key and query predicates.

When choosing a shard key, evaluate:

1. **Cardinality and frequency distribution:** does the shard key offer enough diversity to spread data and load? Does one large tenant dominating traffic create a hotspot?
2. **Query shapes:** do latency-sensitive queries supply enough of the shard key for router targeting?
3. **Sequential writes:** do monotonically increasing keys create write hotspots? Using a hashed shard key spreads equality lookups yet can hurt range queries.
4. **Changeability:** changing shard keys / resharding carries operational cost and depends on version; benchmark workloads before switching.
5. **Data size vs load distribution:** distinguish a shard holding many bytes from one serving many ops/s; balancing bytes via the balancer does not guarantee balanced application load.

If `tenantId` is the sole shard key, one massive tenant cannot split **that single `tenantId` value** merely by hashing it. Consider compound keys or business-level data partitioning strategies, while expecting tenant-wide aggregations to touch multiple shards.

### 7.3. Avoid Deep Offset Pagination

```javascript
// Avoid as the default strategy for very deep pages:
db.orders.find({ tenantId: "tenant-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(200000)
  .limit(20)
```

`skip` forces the server to read/skip many records. For lists ordered by `(createdAt, _id)`, consider **keyset pagination** using the previous page's cursor, matching seek predicates, and a supporting index. When consistent snapshots under concurrent writes are needed, add snapshot/cursor semantics suited to the business. Pagination does not replace shard keys or tenant authorization.

## 8. Redis: Finding Hot Keys, Big Keys, and Hot Slots

### 8.1. Observing Redis Properly

Start by comparing **per-node** metrics in Redis Cluster: CPU, commands/s, network, latency, eviction, memory, connected clients, and Java client queues. Diagnostic commands include:

```bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli SLOWLOG GET 20
redis-cli LATENCY DOCTOR
```

In Redis Cluster, run diagnostic commands against each node under investigation; querying one node does not represent the cluster. `SLOWLOG` records server command execution time, **excluding network and client queuing**; a slow API can still have an empty slowlog due to network issues, connection pools, or excessive round trips.

To inspect big keys in a controlled manner:

```bash
redis-cli --bigkeys
```

`--bigkeys` scans the keyspace and adds load; run with throttling in appropriate windows, avoiding peak hours. `MEMORY USAGE key` estimates memory for a specific key, though byte size alone does not capture the cost of every operation.

Some Redis CLI versions support `--hotkeys` using LFU stats; availability and meaning depend on version and configured LFU eviction policies. Otherwise, use application telemetry or access sampling instead of assuming the CLI always reports exact hot keys.

**Never run `MONITOR` for extended periods on production Redis** just to hunt hot keys; it adds heavy overhead and exposes sensitive commands and values.

### 8.2. Hash Slots and Hash Tags in Redis Cluster

Redis Cluster divides the keyspace into hash slots mapped to nodes. Matching hash tags intentionally pin keys to the same slot:

```text
cart:{user-42}:items
cart:{user-42}:total

campaign:{global}:view-1
campaign:{global}:view-2
```

Co-locating related keys enables same-slot multi-key operations. However, putting `{global}` on too many hot read/write keys funnels load onto one slot/node. Conversely, `MGET` across keys in **different slots** in Redis Cluster is normally rejected with `CROSSSLOT`; clients must design slot-compatible multi-key access or execute independent commands and aggregate results.

If a read-hot key rarely changes, consider an in-process cache with a short TTL and proper invalidation. For write-hot keys, sharded counters distribute `INCR` across multiple keys, though reading totals costs more and introduces update lag; financial or inventory data requires strict consistency controls.

### 8.3. Big Keys Differ from Hot Keys

A Redis hash with millions of fields may be **large** yet rarely accessed. A 1 KB string read via `GET` 100,000 times/s is **hot**. Do not delete or split a key solely because it is large if queries efficiently access small slices; conversely, never dismiss a hot key just because its `MEMORY USAGE` is tiny.

When deleting a big key, weigh `UNLINK` (asynchronous memory reclamation) versus `DEL` per version and workload. For large collections, prefer incremental access (such as `HSCAN`, `SSCAN`, `ZSCAN` where appropriate) with bounded counts; scan commands also carry cost and do not provide consistent snapshots.

## 9. Cassandra: Detecting Large Partitions, Hot Partitions, and Fan-Out

### 9.1. Why Cassandra Is Sensitive to Partition Keys

Cassandra places data via **partition keys** and tokens, ordering rows inside each partition by clustering columns. Using:

```sql
CREATE TABLE events_by_tenant (
    tenant_id text,
    occurred_at timestamp,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

accumulates every event for a tenant into **one logical partition** over years. For large tenants, the partition strains reads, repairs, compactions, and tombstone handling; heavy traffic to that tenant also makes its replica nodes hot.

Spot symptoms via per-table/per-node read/write latencies, timeouts, pending compactions, tombstone scans, token distributions, and version-appropriate admin tools. In many deployments, `nodetool tablestats` and `nodetool tablehistograms` provide helpful metrics. Use your cluster's exact tooling/version to confirm large partitions and sizes; table-level histograms do not immediately identify the specific key.

### 9.2. Time Bucketing and Bucket Counts

A schema can partition by day, adding sub-buckets for huge tenants:

```sql
CREATE TABLE events_by_tenant_bucket (
    tenant_id text,
    day_bucket date,
    bucket_id tinyint,
    occurred_at timestamp,
    event_id timeuuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, day_bucket, bucket_id),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Java-side logic:

```java
LocalDate day = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();

// Fixed bucket function, consistent across producers/versions.
int bucket = Math.floorMod(eventId.hashCode(), bucketCount);

// Write to partition (tenantId, day, bucket).
// Reading a full day's timeline may require bounded parallel
// reads across buckets, then merging by occurredAt/eventId.
```

Explicit assumptions to document:

- `bucketCount` may be 1 for normal tenants and larger for high-volume tenants; if it changes over time, store versioned mappings so old data remains readable. Avoid arbitrary hash rule changes.
- `eventId.hashCode()` only illustrates bucket selection; across multiple languages and services, define a cross-platform, well-distributed, stable hash function per data contract.
- Reading a full day's timeline may fan out across `bucketCount` partitions, merging and paginating with matching cursors. Enforce concurrency caps and time-range limits.
- Avoid `ALLOW FILTERING` as a permanent fix for latency-sensitive queries lacking partition keys; design query-aligned tables or materialized read models instead.
- TTLs and deletes generate tombstones; test retention, compaction strategies, and real read volumes together.

### 9.3. Coordinators and Replicas

A Cassandra query goes to a coordinator, which communicates with replicas holding the partition based on consistency level. Driver **token-aware routing** picks an optimal coordinator when the partition key is known; it does not fix an oversized or hot partition fundamentally.

Multi-partition reads and cross-partition aggregations create fan-out at coordinators or in the application. Never run `SELECT *` over broad sets expecting the cluster to aggregate quickly; measure touched partitions, per-partition bytes, and client request counts.

## 10. Neo4j: Graph Traversal Fan-Out and High-Degree Nodes

### 10.1. A Query Can Explode Intermediate Sets

Example fetching user orders via relationships:

```cypher
PROFILE
MATCH (t:Tenant {id: $tenantId})<-[:BELONGS_TO]-(u:User)-[:CREATED]->(o:Order)
WHERE o.createdAt >= $from
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 50;
```

If `Tenant` connects to millions of `User`s and each user has many `Order`s, expansion and sorting can process a massive intermediate set before returning 50 rows. `LIMIT 50` **does not guarantee** the query touches only 50 relationships, especially when sorting or filtering post-traversal.

Inspect `PROFILE` / `EXPLAIN`: row counts per operator, `DbHits`, index seeks/scans, expansions, sorts, eager/materialization steps, and memory. `PROFILE` **executes the query**, so exercise caution with write queries or expensive queries.

### 10.2. Changing the Query Starting Point

If the use case only needs a tenant's orders by time, consider a model and index starting directly from `Order`:

```cypher
CREATE RANGE INDEX order_tenant_created IF NOT EXISTS
FOR (o:Order) ON (o.tenantId, o.createdAt);
```

```cypher
PROFILE
MATCH (o:Order {tenantId: $tenantId})
WHERE o.createdAt >= $from
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 50;
```

The second query can bypass traversing edges from a hub if orders store `tenantId` directly with a fitting index. **Never assume** the planner uses an index optimally in every version; inspect plans/`DbHits` on real data and parameters. Tenant authorization, order visibility, and consistency between node properties and graph edges must still be enforced in service/data rules.

For depth-bounded traversals, constrain path lengths and relationship types:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS*1..3]->(v:User)
RETURN DISTINCT v.id AS id
LIMIT 100;
```

Capping depth at 3 shrinks search space relative to unbounded paths yet can still produce many paths around high-degree nodes. `LIMIT` after traversal does not replace fan-out limits and better starting points; check the actual plan.

## 11. Measure Latency from the Java Application, Not Just the Database

Drivers add connection pools, retries, backpressure, timeouts, batches, and queues; therefore **database execution time** differs from **end-to-end API latency**. Track application-side metrics too:

- Connection acquisition wait, active connections, queues, and timeouts.
- Requests/round trips per logical operation; alert on N+1 queries and excessive service fan-out.
- Payload parse/serialize time, mapping `Document`/`Row`/`Record` to DTOs, and result merge/sort duration.
- Retries, backoff, and error rates by operation type; heavy retries amplify hot partitions.
- Latency split by reads, writes, batches, cache hits/misses, and query shapes.

Micrometer example timing an operation. Attach only **low-cardinality** tags such as store and operation type:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ObservedOrderQuery {
    private final MeterRegistry registry;
    private final OrderRepository orders;

    public ObservedOrderQuery(MeterRegistry registry, OrderRepository orders) {
        this.registry = registry;
        this.orders = orders;
    }

    public List<OrderView> listForTenant(String trustedTenantId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            // Repository must filter by tenant and bound page size.
            return orders.findRecentForTenant(trustedTenantId, 50);
        } finally {
            sample.stop(Timer.builder("nosql.operation.duration")
                .tag("store", "mongodb")
                .tag("operation", "orders.list_recent")
                .register(registry));
        }
    }
}
```

`OrderRepository`, `OrderView`, and `findRecentForTenant` are application contracts to implement for your model; the snippet illustrates measurement, not a drop-in repository. Never use `trustedTenantId`, `orderId`, raw queries, or raw cache keys as metric tags.

The timer captures client-side operation duration; to separate queues, transport, and DB time, correlate driver metrics with sampled tracing. Do not log full payloads or commands in production by default due to overhead and sensitive data.

### 11.1. Setting an Endpoint Fan-Out Budget

Suppose an endpoint displays a 7-day Cassandra timeline using 8 buckets/day. One request can generate `7 × 8 = 56` partition reads. At 100 concurrent requests all firing 56 reads immediately, burst load can be huge.

Practical mitigations:

1. Query only the time range/context the user actually needs.
2. Cap partition count, per-partition limits, and total returned items.
3. Enforce bounded concurrency for fan-out, with controlled timeouts and cancellation.
4. Merge on a global sort key and paginate with explicit cursors.
5. For recurring needs, consider pre-aggregated read models instead of repeating fan-out on every request.

Caution: lowering concurrency alone relieves database pressure yet can raise application latency/queuing. Monitor p99, throughput, and error rates together.

## 12. Incident Investigation Workflow

### Step 1 — Pin Down Symptoms and Scope

Frame the issue as a testable statement, e.g., "From 14:05 to 14:30, p99 of `GET /orders/recent` exceeded 800 ms at 2,000 rps with 2% timeout errors, concentrated on tenant A."

Capture baselines before altering settings: latency distributions, request rates, node resources, query shapes, cache hit rates, and grouped traffic by tenant/operation.

### Step 2 — Classify the Anomaly

| Observation | Priority hypothesis | Next verification |
| --- | --- | --- |
| One Redis node hot; one logical key dominates GET/INCR | Hot key or hot slot | Sample top keys/slots, commandstats, LFU, or service telemetry |
| One Cassandra table slow; high partition sizes/tombstones | Large partition / tombstone scan | Partition distributions, schema, tracing, read path, TTL |
| MongoDB query returns 50 rows with huge `docsExamined`, hits many shards | Missing index or scatter-gather | `explain` via `mongos`, shard key, and filters |
| Neo4j query shows heavy `Expand`/`DbHits` and large sorts | Graph fan-out / hub node | `PROFILE`, degree distribution, and start node |
| DB latency normal while app p99 is high | Pools, queues, network, GC, or retries | Client pool metrics, traces, RTT, GC, timeouts/retries |

### Step 3 — Reproduce with Realistic Skew

Test datasets must reflect **production skew**, such as one tenant generating 50% of traffic, very hot keys, multi-year time spans, and high-degree graph hubs. Uniformly random test data can mask the entire root cause.

Run controlled replays or isolated load tests; never add load to production during an active outage. Distinguish overall traffic growth from traffic concentrating on the **same** key.

### Step 4 — Test One Change at a Time, Watch for Shifted Costs

- Adding an index: measure drop in read amplification versus added write and memory costs.
- Changing a shard/partition key: measure reduced load skew versus increased read fan-out.
- Adding a local cache: measure hit ratio and staleness without violating freshness policies.
- Adding buckets: measure max partition size versus partitions read per request.
- Precomputing a read model: measure sync lag, consistency, and update resources.

Declare an optimization successful only when **user SLOs and total system load both improve**, not simply because one CPU chart looks cleaner.

## 13. Comparing Before and After with a Measurement Table

Illustrative **sample** test results after fixing a MongoDB query and caching repeated reads. Numbers are not MongoDB/Redis benchmarks:

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| API p95 | 180 ms | 75 ms | Latency drops for most requests. |
| API p99 | 920 ms | 210 ms | Tail latency drops. |
| MongoDB documents examined / returned | 120,000 / 50 | 120 / 50 | Far fewer records scanned. |
| Shards touched / request | 6 | 1 | Query routes selectively. |
| Max/avg ops across nodes | 3.8 | 1.5 | Better load balance. |
| Timeout errors | 1.8% | 0.2% | Keep monitoring over longer peaks. |

Another change might cut `max/avg` while worsening p99 because it merges 16 buckets. Never declare victory from a single metric. Keep request mix, concurrency, dataset, warm-up, cache state, and run duration constant across comparisons.

## 14. Fixes That Can Make the System Worse

1. **Adding nodes while keeping a single hot key:** extra nodes do not automatically split one Redis object or one fixed-key Cassandra partition.
2. **Adding buckets unboundedly:** writes spread more evenly, yet reads must fan out widely and merge complexly.
3. **Putting all Redis keys under one hash tag:** enables multi-key commands while concentrating load onto one slot.
4. **Indexing every MongoDB filter variation:** inflates write cost, index storage, and maintenance; indexes do not fix bad shard keys.
5. **Paginating solely via deep offsets:** the database still scans/skips most entries even when returning dozens of rows.
6. **Leaving full-payload tracing/slow logging on too long:** observability itself adds overhead and risks logging sensitive data.
7. **Aggressive retries against an already overloaded node:** retries amplify hotspots; enforce timeouts, backoff with jitter, concurrency caps, and retryable error classification.
8. **Ignoring consistency when caching or precomputing:** speed improves while data violates business rules.
9. **Cramming everything into one document or graph hub:** creates CPU/memory bottlenecks and blocks horizontal scaling.
10. **Evaluating with uniform load:** misses problems caused by unusually large tenants or hot keys in production.

## 15. Hands-On Exercise

**Context:** a Java system writes order events to Cassandra, stores orders in a sharded MongoDB cluster, caches promo codes in Redis Cluster, and queries customer relationships in Neo4j. One tenant generates 45% of new orders, `campaign:current` is read heavily, and the timeline endpoint slows down when spanning multiple days.

Produce a concise, evidence-backed diagnostic report:

1. Build a dashboard with p50/p95/p99, throughput, error rate, per-node CPU, hot-key share or equivalent stats, partition sizes, and touched shards/partitions per request. Explain why cluster-wide averages are insufficient.
2. On Redis, distinguish hot keys from big keys; describe safe sampling and read-load mitigation strategies. Note how hash tags affect hash slots.
3. On MongoDB, run `explain("executionStats")` on the per-tenant order list query; identify a supporting index and how to check whether the query targets one or multiple shards.
4. On Cassandra, propose a `tenant + day + bucket` partition key, pick bucket counts from metrics, and compute the fan-out budget for a 7-day timeline.
5. On Neo4j, run `PROFILE` on a hub traversal versus a query starting from an indexed node; compare rows/`DbHits` and pinpoint excessive relationship expansion.
6. Run a skewed load scenario (one hot tenant/hot key) and a uniform load scenario; record p95/p99, max/avg node load, timeouts, and read amplification before and after testing changes.

**Passing criteria:** accurately pinpoint hot keys, large partitions, and fan-out using metrics; clearly distinguish how Redis, MongoDB, Cassandra, and Neo4j handle data units; propose cause-specific fixes while documenting trade-offs across write distribution, read cost, latency, operations, and consistency.
