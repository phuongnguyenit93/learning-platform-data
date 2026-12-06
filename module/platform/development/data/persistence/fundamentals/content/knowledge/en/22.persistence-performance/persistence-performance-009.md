# Data Distribution and Access Hotspots

In the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, the core question is not only "how many rows does the database hold?" but also **which rows, keys, index pages, and partitions are serving most of the traffic?** Two systems with identical row counts, CPUs, and connection counts can show drastically different latencies if one sees relatively uniform load while the other concentrates traffic onto a tiny slice of data.

For example, an e-commerce site holds one million products, yet during a flash sale most requests read or update inventory for **a single product**. Adding indexes, adding threads, or splitting the table into 32 partitions may still fail to relieve the choke point. Worse, when many transactions `UPDATE` the same inventory row, the database must serialize them to guarantee **stock is never oversold**. That makes a hotspot both a **performance and correctness** problem.

This lesson equips Java developers to recognize **data skew** and **access hotspots**, measure load by key/tenant/shard, read PostgreSQL statistics, and select remedies across indexes, query rewrites, partitioning, caching, and load shedding. The objective is **cutting contention at the actual bottleneck layer** without quietly trading away transaction, isolation, security, or durability guarantees.

## 1. Distinguishing Data Distribution from Traffic Distribution

An `orders` table may hold 100 million rows spread fairly evenly across months, while 95% of queries target orders created today. Conversely, tenants can differ wildly in row count while being accessed rarely. Therefore examine at least three perspectives:

| Perspective | Question | Example |
| --- | --- | --- |
| **Data distribution** | Where do values, row sizes, and physical data sit? | 70% of rows belong to one tenant; one partition is unusually huge |
| **Access distribution** | Which keys are read/written, how often, and over what window? | 90% of requests read the same `product_id`, even though it is one row |
| **Cost distribution** | Which operations consume CPU, I/O, locks, memory, network, and connections? | One rare query scanning millions of rows dominates I/O |

**Large data does not automatically create a hotspot; tiny data can still run red-hot.** A `global_counter` row only a few dozen bytes long can generate worse contention than a terabyte event table appended and read evenly across keys.

### 1.1. Common Types of Skew

- **Value frequency skew:** status `ACTIVE` dominates the table while `CANCELLED` is rare.
- **Tenant skew:** one enterprise customer generates more transactions than nearly all other tenants combined.
- **Temporal skew:** all new writes hit the latest time partition, or traffic spikes sharply at certain hours.
- **Popular-key skew:** one product ID, article, account, or profile is read nonstop.
- **Operation skew:** a key may be read thousands of times yet rarely updated, while another is updated continuously.
- **Cost skew:** queries vary hugely in rows scanned, pages touched, round trips, and lock hold times.
- **Geographic skew:** one region, zone, or node absorbs most traffic.

Classifying skew prevents wrong fixes: **adding read replicas** can ease a read hotspot when replica lag is tolerable, yet does nothing to eliminate write contention on a single authoritative row.

## 2. Recognizing Hotspots Across Layers

A hotspot can live at many layers even when users observe only "the API is slow."

```mermaid
flowchart TB
    A["Request / API"] --> B["Threads, connection pool, and queues"]
    B --> C["SQL query / transaction"]
    C --> D["Hot key or row"]
    C --> E["Hot index / data page"]
    C --> F["Hot partition or shard"]
    D --> G["Lock contention, transaction waits"]
    E --> H["Buffer contention, I/O, WAL"]
    F --> I["Imbalanced node CPU, disk, network"]
    A --> J["Cache / message queue / external service"]
    J --> K["Hot cache key, stampede, or skewed partition"]
```

| Hotspot | Indicative symptoms | Possible underlying mechanism |
| --- | --- | --- |
| **Single data row** | Many transactions wait; TPS flat despite extra threads | Row-level locking, update conflicts, serialized writes protecting invariants |
| **Single application key** | High per-key request volume; slow even on cache hits | Hot key, single-key serialization, shared backend path |
| **Index leaf/page** | High CPU/internal waits during bulk writes | Sequential inserts/updates hitting adjacent index/table pages |
| **Single partition** | One partition much larger or busier than others | Unbalanced partition key, writes concentrated on latest partition |
| **Single shard/node** | One node overloaded while peers sit idle | Skewed hash traffic, whale tenant, imbalanced routing |
| **Connection pool** | Pending threads rise, acquisition timeouts | Long-held queries/transactions, undersized pool, or overloaded DB |
| **Cache key** | Cache node CPU/network spikes; DB crushed on TTL expiry | Hot key, cache stampede, mass invalidation |
| **Queue partition** | Lag builds on one partition while other consumers sit idle | Over-concentrated partition key, sequential per-key processing |

Never label an incident a "DB hotspot" solely because API p99 spiked. Pinpoint **which resource saturates first**. The DB may have spare CPU while requests stall in an exhausted connection pool, or the pool may have free slots while transactions queue behind one row lock.

### 2.1. Read Hotspots and Write Hotspots Differ

For a key read constantly yet rarely modified, caches or read replicas can absorb most traffic. For a frequently written key, the database must enforce ordering and atomicity; caches cannot replace transactions simply by cutting round trips.

Example:

```text
GET /products/101                → read-heavy, write-light
POST /products/101/reserve       → competing writes on the same inventory
```

Both endpoints touch the same ID yet require distinct optimizations. `GET` may tolerate slightly delayed display inventory; `reserve` must execute **a conditional operation against the authoritative source** to prevent overselling.

## 3. Modeling Distribution Skew

A uniform model assumes requests spread evenly over \(K\) keys:

\[
P(X = k) = \frac{1}{K}.
\]

Over \(Q\) requests in a window, each key averages \(Q/K\) requests. Yet many real systems exhibit **long-tail distributions**: a handful of keys receive heavy traffic while most are touched rarely.

A common reference is the **Zipf distribution**:

\[
P(X = k) = \frac{k^{-s}}{\sum_{i=1}^{K} i^{-s}}, \qquad s > 0,
\]

where \(k\) is **popularity rank** (1 = most popular), not the raw ID value. As \(s\) grows, frequency concentrates more sharply on top-ranked keys.

Zipf helps generate skewed benchmark workloads, **yet never assume production data strictly obeys Zipf**. Measure real distributions, including flash sales and traffic bursts that look nothing like daily averages.

### 3.1. Numerical Example

Suppose 100,000 reads hit 1,000 products in a window:

| Pattern | Hottest product | Remaining products |
| --- | ---: | --- |
| Nearly uniform | ~100 hits | Split fairly evenly |
| Skewed | 40,000 hits | 60,000 hits across 999 products |

In the skewed case, **40% of traffic lands on one key**, representing just 0.1% of products. Hashing product IDs across 16 shards still routes **all 40,000 hits** onto one shard unless the system explicitly isolates or caches hot keys.

### 3.2. Do Not Measure Averages Alone

Track at least:

- **Top-k share:** fraction of requests hitting the top 1, 10, 100 keys/tenants.
- **Max-to-mean:** busiest shard load relative to average shard load in the same window.
- **p95/p99 latency per key group or tenant:** overall p99 can mask a large tenant suffering stalls.
- **Concurrency per key:** how many transactions concurrently try modifying the same key.
- **Hot key lifespan:** whether hotspots persist for hours or spike for seconds.
- **Work per request:** pages scanned, rows updated, transaction duration, SQL count per request.

A single measurement during an "average hour" misses the riskiest traffic shapes. Keep statistic windows fine-grained enough to reveal **bursts**.

## 4. Reading PostgreSQL Statistics to Spot Skew

PostgreSQL records statistics on **data values**, **queries**, **I/O**, and **processes**. These answer different questions, and no single view answers "which key was hottest over the last 5 seconds?"

### 4.1. `pg_stats`: Which Data Values Are Common?

After `ANALYZE` collects table statistics, `pg_stats` exposes `null_frac`, `n_distinct`, `most_common_vals`, `most_common_freqs`, and histograms for eligible columns:

```sql
SELECT attname,
       null_frac,
       n_distinct,
       most_common_vals,
       most_common_freqs
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status');
```

If `most_common_vals` for `status` shows `PENDING` at high frequency, the optimizer recognizes value skew. Keep limitations in mind:

- **Statistics are sample-based estimates** at collection time, not live exact table counts.
- Negative `n_distinct` values encode estimated fractions of total rows; never read them as literal negative counts.
- Common values **in stored data** are not necessarily the values **most frequently queried**.
- `most_common_vals` can contain sensitive values; restrict access to authorized connections and environments.
- Single-column stats miss correlations across columns such as `tenant_id` and `status`.

When multi-column correlation matters, PostgreSQL supports **extended statistics** (`dependencies`, `ndistinct`, `mcv`). Choose types matching query shapes and verify via execution plans; avoid creating unnecessary stats since they add maintenance and storage cost.

### 4.2. `pg_stat_statements`: Which Query Shapes Consume Resources?

When `pg_stat_statements` is installed/configured and accessible:

```sql
SELECT queryid,
       calls,
       round(total_exec_time::numeric, 1) AS total_ms,
       round(mean_exec_time::numeric, 2) AS mean_ms,
       rows,
       shared_blks_hit,
       shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 15;
```

Columns match compatible PostgreSQL versions; verify extension version and privileges. Enabling it often requires `shared_preload_libraries` and a restart.

**Avoid a common trap:** `pg_stat_statements` aggregates by normalized SQL shape, not separating `product_id=101` from `product_id=102`. One `UPDATE inventory SET ... WHERE product_id = $1` entry hides **one hot key** inside aggregate totals. To measure per-parameter skew, use **application-level instrumentation or filtered tracing**, never full bind-parameter logging in production.

### 4.3. Distinguishing Slow Plans from Lock Contention

Analyzing a read query with test parameters:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`EXPLAIN (ANALYZE)` **actually executes the SQL statement**; on `UPDATE`, `DELETE`, or `INSERT`, it modifies data, so never run those carelessly in production. Wrapping DML in a transaction and `ROLLBACK` works in controlled test settings, yet `ROLLBACK` does not undo external side effects or sequence advances. Prefer test environments with representative data.

When reading execution plans, inspect:

- `actual rows` vs. estimated `rows`: huge gaps suggest stale stats, skew, or missing column correlations.
- `loops`: a node invoked thousands of times adds big total cost even if cheap per call.
- `Buffers`: separate shared-buffer hits from reads; run multiple times to separate warm-up effects.
- `Sort`, `Hash`, `Nested Loop`, `Seq Scan`, `Index Scan` alongside processed row counts; never declare `Seq Scan` universally bad.
- `Planning Time` and `Execution Time` are distinct; Java-side pool waits lie **outside** both.

A SQL query that is fast in isolation can still suffer huge latency when concurrent transactions update the same row and wait on **row locks**. Combine execution plans with **wait events** and **transaction duration**.

### 4.4. Spotting Lock Waits via `pg_stat_activity`

Inspecting lock-waiting backends:

```sql
SELECT pid,
       wait_event_type,
       wait_event,
       now() - query_start AS elapsed,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock'
ORDER BY elapsed DESC;
```

`pg_blocking_pids` identifies processes blocking via the lock manager without revealing which **business key** causes delays. Other waits (`LWLock`, I/O, client/network) exist too; an empty `Lock` filter does not prove the DB is free of contention.

Supplement with `pg_locks`, `pg_stat_user_tables`, version-appropriate I/O stats, and connection pool metrics. Reading raw `query` text in `pg_stat_activity` or logging bind parameters can expose sensitive data; enforce least-privilege access and data handling policies.

### 4.5. Symptoms and Measurements Matrix

| Symptom | Check first | What is not yet proven |
| --- | --- | --- |
| One very large tenant | `pg_stats`, authorized per-tenant row counts | That this tenant also drives the most QPS |
| One query dominates CPU | `pg_stat_statements` + `EXPLAIN` | That all calls are slow for the same reason |
| Writes slow under high load | `pg_stat_activity`, blocking PIDs, transaction age | That merely growing the pool will help |
| One oversized partition | Partition sizes, time distribution | That the largest partition is the bottleneck node |
| Slow p99 with good median | Step tracing, per-tenant/key grouping, wait metrics | That one SQL statement caused the failure |
| Writes slow after adding index | Write latency, index size/pages, WAL, vacuum | That the new index is the sole cause |

## 5. Java Instrumentation: Measuring Keys Without Leaking Data

The repository/service layer knows **business operation names**, **tenant**, **shard**, and **key groups**—context DB statistics often omit.

```java
public final class OrderReader {
    private final OrderRepository repository;
    private final Metrics metrics;

    public OrderReader(OrderRepository repository, Metrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public OrderView load(long tenantId, long orderId) {
        long started = System.nanoTime();
        try {
            return repository.findVisibleOrder(tenantId, orderId);
        } finally {
            long elapsed = System.nanoTime() - started;
            metrics.recordDuration(
                "load_visible_order",
                elapsed
            );
        }
    }
}
```

`Metrics`, `OrderRepository`, and `OrderView` are illustrative types. `System.nanoTime()` measures **elapsed intervals** inside one JVM, not cross-host wall timestamps. This timer covers the repository method, including connection acquisition, queues, and network. Add finer spans and trace context to pinpoint slow sub-stages.

### 5.1. Why Not Put `tenantId` and `orderId` on Every Metric Label?

High-cardinality labels explode time-series counts, exhaust memory, and leak user data. Instead of creating millions of `latency{order_id="..."}` series:

1. Aggregate metrics by **operation**, region, shard, and bounded tenant tiers.
2. Use **sampling or bounded heavy-hitter detectors** to surface top-k hot keys over short windows with capped memory.
3. Correlate via correlation IDs inside **access-controlled** log/trace systems with redaction or encryption.
4. Scope dashboards to shards/partitions and load tiers without exposing raw account/order IDs.
5. Separate **read** and **write** metrics, since the same hot key needs different remedies for reads vs. writes.

In multi-tenant SaaS, revealing "tenant A uses 70% of capacity" can itself be commercially sensitive; dashboard and log permissions belong under data security.

### 5.2. Multi-Layer Timing to Spot the First Bottleneck

```text
HTTP request elapsed
  ├── auth / validation
  ├── task executor wait
  ├── connection acquisition wait
  ├── SQL round-trip
  │     ├── DB lock wait
  │     ├── CPU + logical I/O
  │     └── physical I/O / WAL
  ├── DTO mapping / serialization
  └── response transmission
```

Never add numbers collected from clocks or metrics with different boundaries claiming a 100% exact breakdown. Requests run multiple queries, concurrent work, or overlapping spans; define start/end points and sampling consistently.

## 6. Data Row Hotspots: Update Contention and Business Invariants

Consider an inventory table holding one row per `(tenant_id, product_id)`:

```sql
CREATE TABLE inventory (
    tenant_id   BIGINT NOT NULL,
    product_id  BIGINT NOT NULL,
    available   INTEGER NOT NULL CHECK (available >= 0),
    version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, product_id)
);
```

To reserve stock atomically in PostgreSQL:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND available >= :quantity
RETURNING available, version;
```

`:` denotes named parameters in certain Java data-access layers, **not plain JDBC SQL placeholders** (standard `PreparedStatement` uses `?`). If no row returns, distinguish **insufficient stock vs. missing product** per business rules; never report reservation success.

A hotspot where thousands of requests decrement one product **cannot be eliminated purely by index tuning**: every update must coordinate around the same `available` state. Raising `maximumPoolSize` dramatically simply lets more transactions **queue on the lock**, worsening p99 and contention.

### 6.1. Application Mutex vs. DB Row Lock

Synchronizing inside one JVM reduces thread contention within **that single instance**, yet provides zero protection across multiple service instances, workers, or batch jobs writing the same table. Authoritative DB locks preserve invariants across transactions provided all write paths honor them.

Practical options:

- **Conditional update:** check and update in one SQL/transaction, verifying affected row count.
- **Optimistic locking:** read `version`, conditionally update by `version`, and run bounded conflict retries. High-contention rows see high conflict rates.
- **Pessimistic locking:** lock rows explicitly prior to dependent steps when needed; manage lock ordering, deadlocks, and hold duration.
- **Per-key concurrency caps:** application-level queues/bulkheads limiting how many contending transactions hit the DB at once (never replacing DB constraints).
- **Redesigning the business model:** pre-allocating regional/worker quota/escrow buckets, or serializing writes through an explicit actor/owner when contracts permit.

**Never "shard" a single balance or inventory row into independent rows without redefining correctness.** If the invariant is non-negative total stock, uncoordinated shard-local decisions can oversell. Pre-allocated quota designs ease contention yet require strict allocation, transfer, reclamation, and reconciliation protocols.

### 6.2. Longer Transactions Make Hotspots Worse

A harmful pattern:

```text
BEGIN
UPDATE inventory WHERE product_id=101
→ holds lock
→ calls payment API over network for 2 seconds
COMMIT
```

Every concurrent request for that product stalls while the first waits on external HTTP. Shrink transaction boundaries, push external side effects to an outbox/workflow, and track **lock wait time** alongside `UPDATE` duration.

## 7. Index and Data Page Hotspots

Not every write bottleneck stems from a single **row lock**. Workloads touching distinct rows can still collide on the same physical pages or index structures.

### 7.1. Sequential Key Inserts

Example event table with sequential IDs:

```sql
CREATE TABLE events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);
```

Sequential inserts typically target **the right-hand edge of the B-tree index**, creating hot leaf pages under extreme concurrent write rates. Still, avoid concluding sequential keys are always slow:

- Sequential keys exhibit strong **locality**, avoiding random B-tree page access seen with some distributed IDs.
- PostgreSQL sequences are optimized for generation and are non-transactional (`nextval` **does not roll back** like row updates).
- Real contention depends on insert rate, index count, page latching, bloat, WAL, storage, and DB version.
- Swapping sequential keys for random UUIDs scatters writes yet inflates index size, page splits, and random I/O. Time-ordered UUIDs carry different trade-offs.

**Profile before changing ID strategies.** Never switch to UUID v4/v7 or "key randomization" purely from theory about rightmost page contention; in many workloads, compact sequential keys outperform random ones.

### 7.2. Heavily Indexed Tables

Every insert, delete, or update touching indexed columns maintains those index structures. Read-optimized tables packed with indexes pay higher write latency, WAL volume, and disk usage.

```sql
-- Example index for tenant, status, newest orders.
CREATE INDEX orders_tenant_status_recent_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
```

This index can serve:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Verify actual utility via `EXPLAIN`, selectivity stats, and write volume. If `status` mutates frequently, indexing `status` raises update cost and restricts PostgreSQL **HOT updates** (*Heap-Only Tuple*—**distinct from "hot key"**), which depend on indexed columns staying unchanged and page space availability. **Indexes are never free on the write path.**

### 7.3. Time-Ordered Writes Hitting the Latest Partition

A monthly range-partitioned event table sends **every new insert today** into the current month's partition. Older partitions ease retention and pruning, yet **do not distribute present-day write load**.

When the current partition bottlenecks, examine read patterns, partition locks, indexes, and I/O rather than adding more historical partitions. Hash subpartitioning or physical multi-shard distribution may help if warranted, though each layer adds objects, operational complexity, and planner overhead.

### 7.4. Hot Data Does Not Guarantee Speed Just by Sitting in RAM

A tiny working set living in shared buffers can achieve a high cache hit ratio while still choking on **locks/latches, WAL, CPU, or serialization**. Conversely, a larger randomly accessed working set triggers heavy physical I/O even with zero concurrent row updates.

Never assume "high cache hit = no bottlenecks" or "high I/O = just add RAM." Inspect **access patterns**, per-query cost, and where time waits.

## 8. Choosing Partition Keys and Shard Keys

**Partitioning** splits data into defined segments. **Sharding** distributes segments across **independent storage/compute nodes** scaling resources separately. Partitioning a table inside one PostgreSQL instance **does not turn it into multiple servers**; all partitions share that instance's CPU, I/O, WAL, and connections.

A good distribution key weighs:

1. **Data balance:** rows and bytes per segment.
2. **Traffic balance:** QPS, TPS, bytes/s, and CPU per segment, especially at p99.
3. **Query alignment:** filtering by partition/shard key to prune unnecessary segments.
4. **Transaction/join locality:** keeping rows updated atomically together on the same shard.
5. **Growth and rebalancing:** moving data smoothly as nodes expand or tenants outgrow segments.
6. **Tenant isolation/security:** preventing cross-tenant leaks and noisy-neighbor bleed.

### 8.1. Time-Based Partitioning

Suits time-scoped queries and retention:

```sql
CREATE TABLE audit_events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    tenant_id BIGINT NOT NULL,
    body JSONB NOT NULL,
    PRIMARY KEY (event_id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE audit_events_2026_11
    PARTITION OF audit_events
    FOR VALUES FROM ('2026-11-01 00:00:00+00')
             TO ('2026-12-01 00:00:00+00');
```

In PostgreSQL, unique/primary keys on partitioned tables must include partition key columns—hence `occurred_at` above. This illustrative design requires creating future partitions ahead of time and handling out-of-range inserts. Matching time predicates allow **partition pruning**, which must be verified in execution plans.

**Potential hotspot:** all current events write into November's partition. Distributing writes across nodes requires physical sharding, not merely monthly partitions.

### 8.2. Hash Partitioning by Tenant

```sql
CREATE TABLE tenant_events (
    tenant_id BIGINT NOT NULL,
    event_id BIGINT NOT NULL,
    body JSONB NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
) PARTITION BY HASH (tenant_id);

CREATE TABLE tenant_events_p0 PARTITION OF tenant_events
    FOR VALUES WITH (MODULUS 4, REMAINDER 0);
CREATE TABLE tenant_events_p1 PARTITION OF tenant_events
    FOR VALUES WITH (MODULUS 4, REMAINDER 1);
CREATE TABLE tenant_events_p2 PARTITION OF tenant_events
    FOR VALUES WITH (MODULUS 4, REMAINDER 2);
CREATE TABLE tenant_events_p3 PARTITION OF tenant_events
    FOR VALUES WITH (MODULUS 4, REMAINDER 3);
```

Hash partitioning spreads **many independent tenants** across partitions by hash value. Yet **every row of a single tenant** still lands in the same partition. If one tenant drives 80% of writes, that partition still overloads.

The same holds in distributed sharding: hashing a shard key scatters **many distinct keys**, not traffic from **one giant key**. Whale tenants need explicit isolation, sub-key splitting, or adapted transaction/query architectures.

## 9. Advanced Sharding: Virtual Buckets, Salting, and Rebalancing

When data spans multiple physical servers, **shard key** selection governs load balance, cross-node fan-out, and local transactions. A "uniform hash" helps **only when input keys are diverse** and traffic per key is not overwhelmingly skewed.

### 9.1. Logical Buckets vs. Physical Shards

Mapping keys through **logical buckets** to **physical shards** decouples routing from physical hardware:

```text
entity key → hash → bucket (0..255)
                          |
                  routing configuration
                          |
                 physical shard/node

buckets 0..63    → shard A
buckets 64..127  → shard B
buckets 128..191 → shard C
buckets 192..255 → shard D
```

When adding nodes, buckets migrate incrementally and routing updates safely. Consistent hashing and virtual nodes follow related ideas, though **exact algorithms vary across products**.

These resolve **imbalances across many buckets**; they cannot split a *single hot key* into hundreds of independent write units. If one key generates 40% of traffic, whichever bucket holds it still receives ~40% of traffic regardless of node count.

### 9.2. Salting or Striping to Spread Load

One way to split a massive access group adds a **bucket/stripe** suffix to the key:

```text
Unstriped:
    event_key = tenant_id

Striped:
    event_key = (tenant_id, stripe)
    stripe = stable_hash(event_id) mod 16
```

With well-distributed event IDs, a hot tenant's events fan out across 16 stripes. Trade-offs the system must handle:

- **Tenant reads** must fan out across stripes and merge (*fan-out/fan-in*).
- **Strict per-tenant global order** disappears across stripes.
- **Unique constraints** like `(tenant_id, external_reference)` need extra global enforcement since per-stripe uniqueness cannot catch cross-stripe duplicates.
- **Cross-stripe transactions** become costly or lack atomic guarantees.
- **Resharding** from 16 to 32 stripes requires dual-read/migration across key generations.
- Randomizing stripes on retries can write the same event to two stripes; derive stripes deterministically from operation IDs or enforce durable idempotency.

**Salting is not free:** it shifts cost from writes onto **reads, aggregation, operations, and consistency**. Use it only after proving the bottleneck sits on a semantically splittable key group.

### 9.3. Splitting Out Whale Tenants

Rather than forcing every tenant into one partitioning rule, multi-tenant systems sometimes move **massive tenants onto dedicated shards** or partition them by sub-entities. This isolates noisy neighbors, requiring lossless, duplicate-free migration:

1. Define migration keys and boundaries.
2. Copy baseline data via reliable snapshots/checkpoints.
3. Sync concurrent writes during copying via change logs/CDC or tightly controlled dual writes.
4. Verify checksums, row counts, and business invariants.
5. Flip routing with versioned config/fencing so two shards never accept uncoordinated writes.
6. Retain rollback/reconciliation paths throughout validation.

Never update `tenant_id -> newShard` in one config file and call it done. Stale caches or wrong routing can split reads and writes across both shards.

### 9.4. Key-Order Hotspots

Range-sharding by sequential IDs or timestamps directs all new inserts onto the trailing shard. Hash-sharding spreads writes better yet makes time-range queries fan out across shards. Combining hash buckets with time partitioning can help, balanced against partition counts, query cost, and retention.

## 10. Relieving Write Hotspots Without Corrupting Calculations

When fitting, changing the **unit of writing** helps more than adding replicas or indexes.

### 10.1. Striped / Sharded Counters

Replace one row:

```sql
UPDATE global_counters SET value = value + 1 WHERE name = 'page_views';
```

with multiple bucketed counter rows:

```sql
CREATE TABLE counter_stripes (
    metric_name TEXT NOT NULL,
    stripe_id INTEGER NOT NULL,
    value BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (metric_name, stripe_id)
);

-- Table pre-seeded with valid stripes.
UPDATE counter_stripes
SET value = value + 1
WHERE metric_name = :metric_name
  AND stripe_id = :stripe_id;
```

Applications assign `stripe_id` from a stable event/request ID or bounded distribution:

```java
int stripeFor(UUID eventId, int stripeCount) {
    if (stripeCount <= 0) {
        throw new IllegalArgumentException("stripeCount");
    }
    return Math.floorMod(eventId.hashCode(), stripeCount);
}
```

Reading the total:

```sql
SELECT COALESCE(SUM(value), 0) AS total
FROM counter_stripes
WHERE metric_name = :metric_name;
```

Instead of every update queuing behind **one row lock**, writes spread across multiple row locks. Reading totals aggregates multiple rows; across physical shards, totals may not reflect one global snapshot unless the backend supports it. **Never replace atomically guarded account balances or inventory with eventual sharded counters**, unless using proper quota/escrow or transactional designs.

Furthermore, `UPDATE value = value + 1` is **not idempotent**: a post-commit timeout retry increments twice. Deterministic stripe selection prevents cross-stripe drift, yet **does not prevent double-counting**; deduplicate event IDs atomically alongside updates.

### 10.2. Context-Appropriate Write Batching

When independent events can be grouped into one write:

- Fewer round trips between Java and DB.
- Lower statement setup and per-event commit overhead.
- Higher throughput via batch inserts or bulk loaders.

Caveats:

- Oversized batches hold transactions/locks longer, cause WAL spikes, and inflate p99.
- Batching does not eliminate contention across multiple `UPDATE`s hitting the same row; ordering and contention controls still apply.
- Mixed valid/invalid batches require explicit partial-outcome handling and duplicate-safe retries.
- JDBC `executeBatch()` semantics for `BatchUpdateException` and update counts vary by driver/mode; design transaction and error handling explicitly.

Example:

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try (PreparedStatement ps = c.prepareStatement(
            "INSERT INTO event_log(event_id, tenant_id, body) VALUES (?, ?, ?)")) {
        for (Event event : events) {
            ps.setObject(1, event.id());
            ps.setLong(2, event.tenantId());
            ps.setString(3, event.jsonBody());
            ps.addBatch();
        }
        ps.executeBatch();
        c.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This illustrative code uses application-defined `Event`/`dataSource` types and assumes default connection state. In production, enforce batch and byte caps, handle idempotency on lost `commit()` ACKs, manage connection closing, and enforce timeouts. When a framework manages transactions, use its abstractions rather than mutating `autoCommit` directly.

### 10.3. Single-Owner Queue for a Hot Key

When all commands for an account must serialize cleanly, route them to a **partitioned queue** keyed by account ID so one owner processes sequentially. This prevents a stampede of competing DB transactions and enables controlled write batching.

Still, it moves the bottleneck into **a single bounded lane**. An account receiving traffic faster than one lane drains builds backlog. Queues do not automatically deliver exactly-once processing; enforce message IDs, deduplication, proper ACKs, and durable state. On consumer failovers, enforce fencing so two owners never issue uncoordinated concurrent writes.

### 10.4. Pre-Aggregation and Read Models

For a "today's order count" dashboard, rather than having every request run:

```sql
SELECT COUNT(*) FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :day_start
  AND created_at < :next_day;
```

you can maintain a daily/tenant summary table or async read model. Lower read cost trades off write/sync overhead, versioning, and **staleness**. For auditable reports, distinguish provisional counts from reconciled numbers and support rebuilding summaries from source records.

## 11. Read Hotspots: Caching, Replicas, and Single-Flight

Reading one viral product repeatedly loads the DB, yet many requests can **share one sufficiently fresh snapshot** if business rules permit. Caching is a standard lever for read-heavy, write-light data.

### 11.1. Cache-Aside and Cache Stampede Risk

Typical read flow:

```text
GET product:101
  → cache HIT: return snapshot
  → cache MISS: SELECT DB → PUT cache → return result
```

On ultra-hot keys, cache expiration triggers thousands of simultaneous **MISSes** slamming the DB—a *cache stampede* or *thundering herd*. A 99% average hit ratio **does not prevent** the DB from suffering massive spikes during the milliseconds following synchronized expiration.

Mitigations:

- **Single-flight / per-key coalescing:** allow one loader per key within a controlled scope while concurrent callers await its result.
- **TTL jitter:** randomize expiration times to prevent synchronized mass expiry.
- **Stale-while-revalidate:** serve slightly stale snapshots briefly while refreshing asynchronously, **only if business rules allow**.
- **Negative caching:** cache "not found" carefully with short TTLs, watching newly created records and enumeration risks.
- **Rate limits / bulkheads:** cap DB fallback traffic when caches degrade.
- **Cache warming:** pre-populate critical keys before big events without flooding the DB during warmup.

Single-flight inside one JVM **does not coordinate** across separate instances. Distributed locks cut cluster-wide stampedes yet add lock expiry, crash recovery, and wait latency. For many systems, **local single-flight + DB backpressure + short TTLs** proves simpler once load-tested.

### 11.2. Caching Cuts QPS, Not Staleness

Caches can retain old snapshots after DB commits. Running `cache.put` before commit exposes uncommitted data; post-commit `cache.evict` can be lost on crashes; stale readers can `PUT` old values back after invalidation.

When **read-your-writes** or monotonic freshness matters:

- Version cached snapshots alongside DB updates.
- Use atomic compare-and-set or version barriers to block stale overwrites.
- Route ultra-sensitive endpoints to the primary/authoritative path or enforce minimum versions.
- For reliable async invalidation, write an **outbox event** inside the DB transaction and process idempotently, accepting bounded eventual consistency.

**Never rely on cached inventory counts to authorize stock deductions.** Caches can render UI views, while the authoritative database enforces write invariants via conditional updates, constraints, and transactions.

### 11.3. Do Read Replicas Help a Hot Key?

Read replicas offload reads from the primary under specific conditions:

- Replicas have sufficient capacity and consumers tolerate replication lag.
- Routing spreads traffic across replicas rather than pinning everyone onto one node.
- Endpoints needing read-your-writes or linearizable reads **must not route to lagging replicas**.
- Writes still go through the authoritative/consensus path; adding read replicas never fixes write contention on one row.
- Extra replicas add replication I/O, storage, and operational overhead—not infinite scaling.

A read replica carrying the same 100 million rows can still overload from a few heavy reporting scans. Measure per-replica query mixes, replication lag, and read SLA impact.

## 12. Noisy Neighbors and Per-Tenant Resource Isolation

In multi-tenant services, one tenant running a huge batch can starve connection pools, CPU, I/O, locks, and caches for everyone else—the **noisy-neighbor problem**.

Countermeasures:

1. **Per-tenant concurrency limits:** cap active transactions for any single tenant.
2. **Per-tenant rate limits and quotas:** shield the platform from oversized bursts with clear throttle signals.
3. **Fair scheduling:** prevent giant tenant batches from starving small tenants' interactive requests.
4. **Workload isolation:** separate read/batch workers, pools, queues, or shards when metrics warrant.
5. **Query budgets:** timeouts, row/byte caps, and eliminating unpaginated queries.
6. **Tenant-specific tuning:** tailored indexes or dedicated isolation tiers for giant tenants when justified.

### 12.1. Backpressure Is Not a Database Failure

If a system safely serves at most 100 concurrent writes, the 101st request should **wait in a bounded queue** or fail fast with overload status. Letting 10,000 requests pile into unbounded queues bloats latency, consumes memory, and triggers cascading timeouts.

```mermaid
flowchart LR
    A["Incoming requests"] --> B["Per-key / per-tenant admission control"]
    B -->|admitted| C["Bounded executor / DB pool"]
    B -->|over limit| D["429/503 per contract"]
    C --> E["Authoritative database"]
```

When returning HTTP `429` or `503`, clearly distinguish rate limiting from service overload, include `Retry-After` if suitable, and clarify when clients may retry **safely**. For writes sent to the DB that timed out near commit, never assume "unprocessed" solely because an app layer was overloaded.

### 12.2. Per-Key Limits Do Not Replace Transactions

Limiting executor concurrency to **one task per product ID** on instance A still lets instance B modify the same product concurrently. Local limits ease **single-instance** bursts without providing distributed locks. Across multiple instances, enforce invariants inside the database or via strong ownership/fencing protocols.

Partitioned queues serialize each key within a consumer group per broker semantics. Still handle **rebalances/failovers**, duplicate deliveries, idempotency, and one hot key backing up an entire queue partition.

## 13. Connection Pools and Load Distribution

Pool size acts as a **concurrency cap**, not a magic turbocharger:

```text
Requests A..Z → 20-connection pool → DB
                         |
               many transactions all
               UPDATE one inventory row
```

When 20 transactions contend on one row lock, enlarging the pool to 100 simply lengthens the DB wait queue. Conversely, an undersized pool stalls unrelated fast queries. Find the **balance** from real load data, especially query mix and connection hold times.

By **Little's Law** in steady state:

\[
L \approx \lambda \times W,
\]

where \(L\) is average active work items, \(\lambda\) is completion rate, and \(W\) is average residence time. Measuring **connection hold time** helps estimate average borrowed connections—**never** as a direct formula for `maximumPoolSize`, given bursts, tail latencies, DB caps, lock waits, and instance counts.

**Hypothetical** quantitative example:

```text
Rate:                        200 DB operations/second
Average connection hold time: 0.050 seconds
Average borrowed connections: ≈ 10
```

Even with an average of 10, a hot-tenant burst builds backlogs and spikes p99. Inspect **active/idle/pending connections, acquisition latency, transaction duration, and DB lock waits** together before changing pool sizes.

### 13.1. Virtual Threads Do Not Change Database Limits

Java virtual threads let applications run many blocking I/O tasks with lower thread overhead than platform threads. Still, 10,000 virtual threads sharing a 20-connection pool **cannot run 10,000 concurrent JDBC transactions against the DB**.

Rather than spawning unbounded threads against hot keys, cap concurrency appropriately, shorten transactions, and resolve contention sources. Virtual threads do not turn row locks or disk bandwidth into infinite resources.

## 14. A Systematic Diagnostic Process

When latency spikes and hotspots are suspected:

1. **Define SLOs and work units.** Which endpoint, read or write, and which key/tenant tier's p95/p99, error rate, and throughput?
2. **Measure access skew.** Top-k keys/tenants, QPS/TPS per shard, using windows short enough to expose bursts.
3. **Find the saturated resource.** Pool wait, row locks, LWLock, CPU, I/O, WAL, queues, cache nodes, or network?
4. **Inspect SQL and plans.** `pg_stat_statements`, `EXPLAIN`, value stats, rows scanned, index usage, and returned payloads.
5. **Inspect partition/shard topology.** Is one tenant or shard disproportionately loaded, or is the newest partition taking all writes?
6. **Apply simple fixes first.** Remove N+1, avoid `SELECT *`, shorten transactions, add fitting indexes, paginate, batch, and cache safely.
7. **If one key still bottlenecks**, evaluate per-key admission, pre-allocated quotas, striped counters, serialized queues, or invariant-safe write redesigns.
8. **If a shard/node bottlenecks**, evaluate virtual buckets/rebalancing, tenant isolation, or read replicas where workloads fit.
9. **Re-verify with bursts, skew, and failures.** Inspect p99, retries, lock waits, bloat, WAL, and business correctness—not averages.
10. **Prepare rollbacks.** Keep safe reversal paths and post-deploy monitoring for index, routing, cache, or shard changes.

### 14.1. Optimize Queries First or Shard First?

Usually **measure and tune queries before adding nodes**: a wide-scanning query on one node becomes a **wide-scanning query across dozens of nodes** after sharding, adding network/fan-out overhead.

Still, if a shard hits storage or I/O ceilings or a tenant needs strict isolation, physical splitting may be needed alongside SQL tuning. No rigid rule dictates always doing X before Y; follow the observed bottleneck.

## 15. Designing Experiments for Skew and Hotspots

Experiments must do more than report "% speedup"—they must confirm **the root bottleneck** and prove post-change correctness. Run on an **isolated test database** matching production schemas, stats, configs, and realistic load; never blast thousands of contending transactions at live users.

### 15.1. Same Data, Varying Request Distribution

Prepare an `inventory` table with plenty of products and initial stock. Run two workloads:

| Property | Workload A: near-uniform | Workload B: hot key |
| --- | --- | --- |
| Product count | 10,000 | 10,000 |
| Target request count | Equal | Equal |
| Key distribution | Near-uniform product selection | 50% of requests target one product |
| Operation | Conditional `UPDATE inventory` | Identical SQL and transaction |
| Concurrency | Held identical when comparing | Held identical when comparing |
| Hypothesis to test | Contention spreads evenly | Hot row serializes lock waits |

This is a **synthetic workload** probing skew sensitivity, not claiming production sees 50% traffic on one key.

Steps:

1. **Reset test data and stats** between runs; keep schema/indexes, pool size, and DB configs fixed.
2. **Warm up** long enough to clear JIT, cold cache, and pool-creation noise.
3. **Sweep concurrency levels**, e.g., 4, 16, 64, 128 workers, with matching request/time bounds.
4. **Record successful throughput, p50/p95/p99**, conflicts/deadlocks, lock waits, active/pending pool counts, and CPU/I/O.
5. **Verify correctness:** every successful reservation decrements exact stock, inventory stays non-negative, retries never double-deduct.
6. **Repeat multiple times** and report variance; avoid single-run conclusions.

Look for Workload B's throughput **saturating earlier** than Workload A as concurrency rises under single-row updates. If it does not, check whether another layer (executor, pool, round trips, WAL flush) caps both first.

### 15.2. Mixing Reads and Writes on the Same Key

Another workload tests 95% GET and 5% UPDATE on one product:

```text
Scenario 1: all GETs read primary
Scenario 2: GETs via cache-aside, bounded TTL
Scenario 3: GETs via cache + single-flight + rate-limited fallback

Measure:
  - DB read QPS and p99
  - cache hits/misses and expiry stampedes
  - write p99 and display propagation delay
  - post-commit staleness window
  - behavior during cache outages
```

Never benchmark purely "more caching is faster": long-stale inventory cuts read latency while misleading buyers. State **acceptable staleness bounds** upfront and evaluate speed alongside freshness.

### 15.3. Testing Shard Skew and Rebalancing

Across multiple shards/buckets, test at least three shapes:

- **Uniform keys + uniform traffic:** baseline routing overhead.
- **Uniform key counts + skewed traffic:** balanced storage, hot keys overloading specific shards.
- **Skewed tenant sizes + skewed traffic:** many tiny tenants plus a few whales.

Track **max/mean shard throughput**, per-shard CPU/I/O, redirected requests during routing changes, fan-out query latency, and pre/post-migration integrity. During simulated node loss or tenant moves, verify zero lost/duplicated writes and zero split-brain owners accepting uncoordinated writes.

### 15.4. Comparison Reporting Template

| Metric | Before optimization | After optimization | Required explanation |
| --- | --- | --- | --- |
| Successful TPS | Measured | Measured | Matching workload and correctness |
| p95/p99 latency | Measured | Measured | Check tail, not just averages |
| DB lock waits | Measured | Measured | Did hot-row contention drop? |
| Cache stale age | Measured | Measured | Was freshness traded for speed? |
| Hottest shard CPU/I/O | Measured | Measured | Did the bottleneck shift elsewhere? |
| Pool pending/timeouts | Measured | Measured | Did admission control hold? |
| Duplicate/retry errors | Measured | Measured | Was idempotency preserved? |

Never present illustrative numbers as measured benchmarks. Any change cutting p99 while losing data or weakening isolation **is not a successful optimization**.

## 16. Two Architecture Case Studies

### 16.1. Flash Sale on One Product: 95% of Requests Hit One Row

Suppose a system sells 2,000 limited units during a sudden surge. Initial design:

```text
HTTP requests → 100 worker threads
            → borrow Connection from pool
            → SELECT available
            → UPDATE inventory on same product_id
            → call payment provider inside transaction
            → COMMIT
```

Problems that surface:

- **Read-then-write race:** unguarded updates let concurrent requests act on stale availability.
- **Hot row lock:** transactions queue sequentially on one row.
- **Long transaction:** calling payment APIs while holding locks/connections.
- **Timeouts and duplicate retries:** users re-click after stock deduction or payment when ACKs lag.
- **Pool exhaustion:** adding threads merely grows queues without speeding up single-row updates.

Risk-prioritized improvements:

1. **Enforce invariants with conditional `UPDATE`** checking affected rows; never trust cached stock.
2. **Decouple payments into a stateful workflow** with provider idempotency; never hold DB transactions over external calls.
3. **Add per-item admission control** with bounded queues and explicit overload rejections.
4. If single-row throughput still lags SLAs, evaluate **pre-allocated inventory quotas** across workers/partitions with proven total invariants, or a single serialized actor batching updates cleanly.
5. Cache display inventory with explicit staleness policies while keeping transactional writes authoritative.
6. Test lost commit ACKs, concurrent buyers, and retries sharing `request_id` to prevent duplicate orders or double charges.

No index or cache alone guarantees never selling past 2,000 units. That is a **business invariant** enforced by transactional conditional writes and adversarial testing.

### 16.2. One Tenant Generates 70% of SaaS Workload

Suppose a system serves 1,000 tenants, yet one giant tenant generates 70% of table writes. Hash-sharding by `tenant_id` across 16 logical shards leaves one shard pinned at 100% CPU/I/O while peers sit idle.

Trade-off options:

| Option | What it helps | Limitation |
| --- | --- | --- |
| SQL/index tuning and batching | Cuts per-event cost | Does not shrink the whale tenant's event volume |
| Per-tenant queues/rate limits | Protects small tenants from noisy neighbor | Builds backlog for the whale tenant |
| Dedicated shard for whale tenant | Isolates noisy neighbor | Tenant can still saturate its dedicated shard |
| Striping tenant events by event ID | Spreads write load across segments | Complicates fan-out queries and per-tenant ordering |
| Read replicas and caches | Offloads reads | Does not fix hot write paths |
| Time partitioning/schema changes | Aids retention and time-scoped reads | Current partition can remain hot |
| Rebalancing virtual buckets | Balances multiple buckets | Never splits one hot key |

Decisions depend on **the goal**: isolating small tenants from slowdowns, or **raising throughput for the giant tenant**? Both goals lead to different designs.

### 16.3. Why Mitigations Can Shift Hotspots Elsewhere

Optimizing one layer often **moves the bottleneck**:

- Larger batch inserts cut round trips yet create burstier WAL/disk writes.
- Caching hot keys relieves DB reads yet turns cache nodes/networks into hotspots.
- Adding shards spreads writes yet increases fan-out reads and aggregation cost.
- Serialized queues cut DB lock contention yet build queue lag on hot keys.
- Adding workers drains short-term queues yet saturates the DB pool.
- Adding indexes speeds reads yet slows writes and maintenance.

After any change, re-measure the full request path—especially **p99, successful throughput, errors, retries, and data freshness**.

## 17. Checklist for Designing Persistence Under Skewed Load

Before modifying indexes, partition keys, cache policies, or connection pools, verify:

1. **Measured request distribution per key/tenant/shard?** Tracked over short windows, separating reads from writes and capturing bursts.
2. **Separated data skew from access skew?** Large storage tenants are not always the highest-QPS tenants.
3. **Located the exact hotspot?** Row lock, index page, partition, shard, cache node, queue, or pool?
4. **Inspected execution plans and value statistics?** Used `pg_stats`, `pg_stat_statements`, `EXPLAIN`, and query tracing appropriately.
5. **Identified single hot keys?** If present, verify whether table-wide hash sharding actually splits their load.
6. **Protected business invariants?** Enforced balances/inventory/uniqueness atomically at the authoritative source.
7. **Checked transaction length?** Stripped HTTP calls, queue waits, file I/O, and sleeps out of DB locks/connections.
8. **Measured write impact of new indexes?** Tracked page/index growth, WAL, indexed-column updates, and bloat.
9. **Matched partition/shard keys to common queries?** Preserved join locality, bounded fan-out, and enabled pruning.
10. **Clarified isolation vs. whale-tenant throughput?** Chosen designs matching the stated objective.
11. **Addressed cache stampedes and stale reads?** Never cached uncommitted data; aligned invalidation/TTLs to SLAs.
12. **Added concurrency caps and backpressure?** Prevented unbounded queues and lock stampedes.
13. **Preserved idempotency across batching/sharding?** Verified retries never double-count, duplicate orders, or double-write events.
14. **Tested failures and rebalancing?** Tested shard moves, post-commit crashes, lost ACKs, cache outages, and duplicate deliveries.
15. **Conducted fair before/after benchmarks?** Held workloads, correctness checks, configs, and windows steady; reported p99 and throughput.
16. **Prepared rollback and repair plans?** Ensured safe recovery for routing, index, or key changes.

## 18. Self-Check Questions

**Question 1.** A table has 10 million products, yet 60% of GETs read one product. Why won't adding partitions by `product_id` necessarily reduce latency?

**Hint:** Partitioning separates distinct keys, yet every hit for that `product_id` still lands on the same partition. Read hotspots often need caches/replicas/routing after pinpointing the bottleneck.

**Question 2.** `pg_stats` shows one tenant holds 40% of rows. Can you conclude that tenant drives 40% of DB load?

**Hint:** No. `pg_stats` reflects stored data values, not QPS or per-tenant execution cost. Use application instrumentation/tracing and workload metrics.

**Question 3.** Concurrent transactions `UPDATE inventory` on one row. Why can raising the connection pool from 20 to 200 worsen p99?

**Hint:** More connections simply queue more transactions waiting on the same row lock. Critical-section throughput does not scale with pool size, while memory, overhead, and queue lengths grow.

**Question 4.** Why can hash partitioning by `tenant_id` still leave one partition hot?

**Hint:** All rows for a giant tenant still hash to one partition. Hashing spreads distinct tenants, not load from one single tenant.

**Question 5.** Why does switching sequential primary keys to random UUIDs not always speed up inserts?

**Hint:** It can ease rightmost B-tree page contention in some workloads, yet destroys locality, bloats index size, and increases random I/O. Profile and benchmark first.

**Question 6.** If a counter is split into 16 stripes updated via `UPDATE value=value+1`, do retries avoid double counting?

**Hint:** No. `UPDATE ... +1` is non-idempotent; deduplicate event/operation IDs atomically within a matching scope.

**Question 7.** A cache key has a 99% hit ratio. Can the DB still choke when its TTL expires?

**Hint:** Yes. Concurrent misses flood the DB simultaneously (*stampede*). Use single-flight, TTL jitter, and backpressure.

**Question 8.** Why shouldn't `EXPLAIN (ANALYZE, BUFFERS)` be run casually on `DELETE` or `UPDATE` in production?

**Hint:** `ANALYZE` executes the statement, modifying data and creating real side effects. Test in isolation and remember rollbacks do not undo every side effect.

**Question 9.** A SQL query takes 5 ms manually yet production requests take 3 seconds. What else should you measure?

**Hint:** Pool acquisition, queue waits, lock waits, transaction duration, queries per request, network, realistic data skew, and concurrency; an isolated 5 ms run does not represent production paths.

**Question 10.** Why can a sequential per-`product_id` queue both help and become a new hotspot?

**Hint:** It caps concurrent DB lock contention, yet a viral key can exceed one lane's drain rate and build deep backlogs; idempotency, failover, and queue limits remain essential.

**Question 11.** Does adding read replicas guarantee a `GET` right after a successful `POST` sees the new write?

**Hint:** No. Replicas can lag; route read-your-writes paths to the authoritative primary or enforce session versions.

**Question 12.** A change cuts p99 by 40% yet corrupts balances after retries. Is it a success?

**Hint:** No. Optimizations must preserve invariants, idempotency, and durability per contract; performance means nothing if correctness breaks.

**Key takeaway:** **Persistence performance is heavily shaped by access distribution, not only data size or index count.** Measure hot keys/tenants/shards alongside locks, I/O, pools, and p99; separate read hotspots from write hotspots; apply fitting partitioning, caching, batching, salting, or queues; and always verify optimizations preserve atomicity, consistency, security, and recoverability.
