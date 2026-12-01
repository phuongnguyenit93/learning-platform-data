# Comparing Query Optimization Gains Against Architectural Change Costs

## Lesson Objectives

When a database slows down or can no longer handle load, engineering teams typically face two choices: optimize queries and current data access paths, or change the architecture by adding caches, read replicas, partitioning, sharding, or a dedicated read model. Query optimization usually has a narrower scope and is easier to verify. Architectural changes can scale capacity at large volume, yet introduce development, operational, data synchronization, error-handling, and recovery costs.

In the **System Scaling** chapter of the **DATABASE_PERFORMANCE** module, this lesson provides a framework for weighing query optimization benefits against architectural change costs. The **DATABASE_PERFORMANCE** module teaches a database performance optimization methodology based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and verifying post-tuning outcomes. Accordingly, scaling decisions must rest on bottleneck evidence, SLA targets, load growth rate, and total cost of ownership, while evaluating impacts on correctness and operability.

After this lesson, you will be able to:

- Distinguish query/execution-plan issues from architectural capacity limits.
- Build a baseline and quantify gains achievable from local optimization.
- Estimate engineering, infrastructure, and operational costs of an architectural change.
- Compare scale-up, read replicas, caching, partitioning, sharding, and read models by workload.
- Assess the impact of replication lag, cache staleness, cross-shard operations, and eventual consistency.
- Identify the threshold where query optimization is no longer enough and architectural change becomes justified.
- Design controlled experiments, rollout plans, rollback paths, and stop criteria.

## 1. Two Solution Categories and Questions to Answer

**Query optimization** improves how the current system reads, filters, joins, sorts, aggregates, or writes data. Changes typically include rewriting SQL, creating or tuning indexes, refreshing statistics, cutting round trips, shortening transactions, switching to keyset pagination, and eliminating unnecessary work.

**Architectural changes** alter how data is distributed, stored, or served across components. Examples include upgrading server resources, adding read replicas, inserting a cache on the read path, partitioning data, sharding across multiple nodes, extracting a read model, or offloading analytics to a separate engine.

The two categories can work together. A system may optimize queries first and then use read replicas to scale remaining read load. A sharded system still needs sound indexes and SQL on every shard. A new architecture never removes the need for query optimization.

Before choosing a direction, answer four questions:

1. **Where is the bottleneck?** CPU, I/O, memory, locks, connection pool, network, query plans, or load distribution limits?
2. **How much can be improved within the current architecture?** A query scanning 99% unneeded data can often be improved dramatically without adding nodes.
3. **Does remaining load exceed current capacity?** After removing wasted work, what read/write capacity, storage, or workload isolation does the system still lack?
4. **Do benefits outweigh costs and risks?** Account for engineering, migration, monitoring, synchronization, on-call operations, incidents, and cloud/infrastructure spend.

## 2. Pinpointing the Problem Before Choosing a Solution

A symptom like "the database is slow" is insufficient to justify an architectural change. Identical symptoms can stem from very different root causes.

| Symptom | Possible Causes | Initial Investigation Path |
|---|---|---|
| One endpoint is slow, others are normal | Specific SQL, missing index, plan regression, or N+1 queries | Query fingerprints, traces, `EXPLAIN (ANALYZE, BUFFERS)` |
| All queries slow down during peak hours | CPU/I/O saturation, connection exhaustion, memory pressure | Throughput, utilization, queue depth, pool pending, wait events |
| Read queries slow despite low CPU | Storage latency, cache misses, lock waits, or network | Buffer reads, I/O latency, wait events, blocking chains |
| Writes slow and sessions wait on each other | Hot rows, long transactions, deadlocks, or index maintenance | Lock graphs, transaction age, WAL rate, write latency |
| Read load scales with user count | Read capacity concentrated on primary or heavy scan queries | Read/write ratio, top queries, replica/cache suitability |
| Storage grows rapidly | Retention, duplicate data, indexes, WAL, temp, or bloat | Growth rate by relation/volume, WAL retention, temp usage |
| Slow after a recent deployment | SQL, schema, statistics, parameter, or app pattern changes | Compare plans, query counts, release diffs, and before/after metrics |

If only one query is slow, adding read replicas usually will not fix a poor access path. If every query is slow because CPU stays saturated over long periods despite sound plans, adding capacity or distributing load may be necessary.

### 2.1. Measure at Both Request and Database Layers

At the application layer, record:

- Request rate and throughput per endpoint.
- p50, p95, p99 latency, and timeout rate.
- Connection pool wait time and SQL execution time.
- SQL statements per request, round trips, and result sizes.
- Retry counts, cancellations, and connection errors.

At the database layer, record:

- Top SQL by total time, call count, and mean time.
- Estimated rows versus actual rows in execution plans.
- Buffer hits/reads, pages read, sort/hash spills, and temp bytes.
- CPU, memory, IOPS, throughput, and storage latency.
- Lock waits, deadlocks, transaction age, and active connections.
- WAL generation, commit latency, checkpoints, and replication lag if present.

Measure over the same time window to correlate application symptoms with database activity. A 2-second query called once a day may matter far less than a 30 ms query called 20,000 times per minute.

### 2.2. Establish a Comparable Baseline

A baseline is a pre-change dataset collected under representative load. Include at least:

| Group | Baseline Metrics |
|---|---|
| User Experience | p50/p95/p99, timeout, and error rates |
| Capacity | Requests/s, transactions/s, rows/s, or GB/s |
| Queries | Total time by fingerprint, calls, actual rows, buffers |
| Resources | CPU, memory, I/O latency, IOPS, queue depth |
| Concurrency | Active connections, pool pending, lock waits, deadlocks |
| Operations | Server, storage, replica, cache costs, and admin effort |

Document dataset size, cache state, client count, concurrency, software versions, and configuration. If workload or data differs between runs, comparisons become misleading.

## 3. Evaluating Query Optimization Opportunities

Before changing architecture, identify how much work can be eliminated or made cheaper within the existing system.

### 3.1. Reading Execution Plans

In PostgreSQL, inspect a representative query using:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
ORDER BY created_at DESC
LIMIT 50;
```

Observe:

- Scan type: sequential scan, index scan, bitmap scan, or partition scan.
- Estimated rows vs. actual rows: large mismatches can cause poor join orders or join algorithms.
- `Rows Removed by Filter`: how many rows the engine read and then discarded.
- `Buffers` hit/read: cache accesses vs. storage reads.
- Sort/hash: heavy memory consumption or disk spills.
- `Loops`: whether a plan node executes repeatedly.
- Planning Time vs. Execution Time: separating planning overhead from execution cost.

`EXPLAIN ANALYZE` executes the statement. For `UPDATE`, `DELETE`, or side-effecting statements, wrap inside a rolled-back transaction or run in an appropriate test environment. Never run a heavy query on production solely to inspect its plan without assessing impact.

### 3.2. Fixing SQL and Access Paths

Common opportunities:

- Select only needed columns instead of `SELECT *`.
- Push filter conditions close to the data source and avoid wrapping indexed columns in functions when an equivalent sargable predicate exists.
- Use range predicates on native data types, such as half-open timestamp intervals.
- Eliminate N+1 queries using joins or appropriate batch fetching.
- Use keyset pagination for deep sequential browsing.
- Cut redundant sorts, aggregations, or repeated joins.
- Choose batch sizes that cut round trips without holding transactions open too long.
- Skip updates when values have not actually changed.

For example, the following query applies a function to a timestamp column:

```sql
SELECT order_id
FROM orders
WHERE date(created_at) = DATE '2026-10-15';
```

A range form is typically far friendlier to a B-tree index on `created_at`:

```sql
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-10-15 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-10-16 00:00:00+00';
```

Boundaries must align with business timezone semantics. Rewriting SQL pays off only if semantics stay identical and the actual execution plan improves.

### 3.3. Indexes and Statistics

Indexes reduce rows read, support ordering, and avoid sorts. However, indexes also consume storage, increase WAL volume, and add overhead to writes.

Example composite index for customer filtering and timestamp ordering:

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC);
```

Create indexes only after reviewing query patterns, selectivity, column order, and write cost. Unused or redundant indexes slow writes and inflate storage.

Statistics matter too. When data skews or shifts rapidly and the planner uses stale stats, row estimates drift. Running `ANALYZE` or adding extended statistics can fix plans without adding any nodes.

### 3.4. Optimizing Transactions and Contention

Writes can stall due to long lock holds or contention on a hot row. Measures include:

- Shortening transactions and avoiding external service calls while holding locks.
- Locking multiple rows in a consistent order.
- Updating only rows that actually changed.
- Batching to bound transaction duration and WAL spikes.
- Sharding hot counters or summary rows if business rules allow.
- Using `NOWAIT`/`SKIP LOCKED` intentionally, never on queries needing complete datasets.

If lock contention is the root cause, adding read replicas will not speed up write transactions waiting for locks on the primary.

### 3.5. Optimization Can Eliminate Most Wasted Load

Suppose an endpoint executes 40 small queries per request averaging 10 ms each. Even though each SQL query looks fast alone, cumulative round trips and pool occupancy are large. Consolidating queries or batch fetching slashes call counts without any architectural overhaul.

Similarly, a query scanning 10 million rows to return 20 rows can be fixed with an index and selective predicate. In both cases, local changes yield larger gains than adding hardware.

## 4. When Is Query Optimization Enough?

Query optimization is typically the right choice when:

- A handful of query fingerprints dominate total database time.
- Plans show wasted scans, bad row estimates, or unnecessary sort/hash spills.
- Round trips or query counts per request are abnormally high.
- The database retains CPU/I/O headroom once access paths are fixed.
- Load growth stems mainly from one inefficient endpoint or operation.
- SLAs can be met via low-risk SQL/index/config adjustments.
- Data and workload still fit comfortably on one primary database.

A useful rule is prioritizing queries by total database time, not merely highest single-execution latency. A 5-second query running once a day can consume far fewer resources than a 20 ms query running 5,000 times per second.

### 4.1. Measuring Impact by Total Time

Estimate total time consumed by a fingerprint over a measurement window:

\[
TotalQueryTime \approx Calls \times MeanExecutionTime
\]

Example:

| Query | Calls/Minute | Mean Time | Total Time/Minute |
|---|---:|---:|---:|
| A | 60 | 1,000 ms | 60 seconds |
| B | 6,000 | 20 ms | 120 seconds |
| C | 300 | 100 ms | 30 seconds |

Query B has the lowest individual latency yet consumes the most total time in this example. The formula is a ranking heuristic; concurrent execution and instrumentation details mean cumulative query time need not equal wall-clock time.

### 4.2. Optimization Has Diminishing Limits

A query cannot be optimized indefinitely. Once redundant scans are gone, access paths are sound, round trips are minimized, and concurrency is tuned, the remaining limit is the CPU, I/O, memory bandwidth, or write capacity of a single node.

If traffic keeps growing faster than single-server capacity, local tuning only delays hitting the ceiling. At that point, evaluate scaling capacity or distributing load.

## 5. Estimating Architectural Change Costs

An architectural change usually incurs costs far beyond writing the initial code. Account for all of the following categories.

### 5.1. Engineering and Migration Costs

- Designing new schemas, data flows, APIs, and routing logic.
- Building dual-writes, backfills, or live data migrations.
- Modifying application code, repositories, and deployment pipelines.
- Handling duplicate, missing, out-of-order, or out-of-sync records.
- Building reconciliation tools and phased traffic cutovers.
- Testing failovers, restores, rebalancing, and network partitions.

### 5.2. Operational Costs

- Extra nodes, storage, networking, licenses, or managed services.
- Monitoring replication lag, cache hit rates, shard health, and queue backlogs.
- Backing up/restoring multiple components and verifying cross-component consistency.
- Additional alerts, runbooks, dashboards, and on-call incident load.
- Coordinating upgrades, patches, schema migrations, and versions across nodes.
- Higher skill requirements and longer incident triage times.

### 5.3. Correctness and User Experience Costs

A distributed architecture can alter the semantics an application relies on:

- Read replicas can return older data than the primary.
- Caches can serve stale values after source updates.
- Sharding complicates cross-shard queries, global uniqueness, and multi-shard transactions.
- Asynchronous read models introduce synchronization lag.
- Failovers can drop connections and leave clients uncertain whether transactions committed.

These shifts must be reflected in product requirements and API contracts, not treated merely as infrastructure settings.

## 6. Comparing Scaling Approaches

### 6.1. Scale-Up (Vertical Scaling)

Scale-up increases CPU, RAM, IOPS, or storage on a single database node.

**Benefits:**

- Minimal changes to application code and data models.
- Introduces no replication lag or extra routing logic just from adding hardware.
- Can improve multiple workloads simultaneously if the right resource was scarce.
- Usually simpler than sharding or CQRS.

**Costs and Limits:**

- Larger hardware is expensive and hits upper ceilings.
- A single node remains a primary failure domain without HA.
- More RAM will not fix wasteful scan plans or lock contention.
- More CPU will not fix an I/O-bound WAL volume.
- Major upgrades may require restarts, failovers, or maintenance windows.

Scale-up fits when the workload remains reasonably concentrated on one node and the bottleneck is an expandable hardware resource.

### 6.2. Read Replicas

Read replicas receive changes from the primary via replication and serve read queries. They scale read capacity and isolate reporting from the primary.

**Benefits:**

- Distributes read queries across multiple nodes.
- Isolates reporting workloads or long queries.
- Provides extra copies for HA or reads, depending on architecture.
- Lowers primary read CPU/I/O pressure when routing is sound.

**Costs and Limits:**

- Adds node, storage, network, and monitoring costs.
- Replicas can lag; post-write reads may miss recently committed changes.
- Some standby queries can conflict with WAL replay.
- Write workloads remain concentrated on the primary in standard primary/replica setups.
- The application must route queries according to consistency requirements.

Never blindly ship every read query to replicas. Queries needing read-your-writes, transactional decisions, or latest state may require the primary or a replay-wait mechanism.

### 6.3. Caching

Caching stores frequent query results or records closer to the application, cutting database calls.

**Benefits:**

- Offloads repeated queries and read-heavy datasets.
- Lowers latency by avoiding network/database round trips.
- Absorbs bursts when hit rates are strong.

**Costs and Limits:**

- Requires invalidation policies, TTLs, and miss handling.
- Can serve stale or cross-key inconsistent data.
- Cache stampedes occur when many requests miss an expired hot key together.
- Adds another system requiring monitoring, capacity planning, and security.
- High-cardinality or rarely reused data may not justify caching.

Caching fits repeatedly read data with clear staleness tolerances and reliable invalidation paths.

### 6.4. Partitioning

Partitioning divides one logical table into physical partitions by range, list, or hash. In PostgreSQL, partition pruning skips irrelevant partitions when predicates match.

**Benefits:**

- Shrinks scanned data when queries filter on the partition key.
- Simplifies retention via detaching/dropping partitions instead of deleting millions of rows.
- Aids maintenance and data organization by time or tenant.
- Manages indexes and lifecycles per partition.

**Costs and Limits:**

- Queries omitting the partition key may still touch many partitions.
- Managing partitions, indexes, constraints, and migrations adds complexity.
- Too many partitions can raise planning and operational overhead.
- Partitioning does not distribute write load across servers if all partitions sit on one instance.
- Poor partition keys create hot partitions or imbalance.

Partitioning is primarily a data-organization and lifecycle strategy; it is not the same as sharding.

### 6.5. Sharding

Sharding splits data across multiple database nodes using a shard key such as `tenant_id` or `customer_id`. Each shard owns a slice of data.

**Benefits:**

- Scales storage capacity and read/write throughput by distributing data.
- Reduces dataset size per node.
- Can isolate tenants or workloads per shard.

**Costs and Limits:**

- Requires a routing layer and shard map management.
- Cross-shard joins, aggregations, and transactions are harder.
- Global unique constraints are difficult unless keys include the shard key or use a central coordinator.
- Rebalancing when adding/removing shards consumes time and I/O.
- Skewed shard keys create hot shards; one huge tenant can outgrow its node.
- Backups, restores, schema migrations, and failovers must coordinate across shards.

Sharding fits when a single node hits sustainable limits, data has a natural partition key, and the application can absorb distributed complexity.

### 6.6. Read Models, CQRS, and Materialized Views

A read model stores data structured specifically for target queries or UI screens—such as summary tables, materialized views, search indexes, or separate databases.

**Benefits:**

- Eliminates repeated joins and aggregations.
- Separates analytical reads from transactional write paths.
- Organizes data for read access patterns instead of write normalization alone.

**Costs and Limits:**

- Read models must update whenever the source changes.
- Asynchronous syncing introduces eventual consistency.
- Must handle duplicate events, ordering, retries, replays, and rebuilds.
- Adds storage, pipelines, dashboards, and runbooks.

Materialized views can refresh on schedules or via engine mechanisms. Event-driven read models update near real time yet require idempotency and lag monitoring.

### 6.7. Offloading Analytical Workloads

When large analytical scans compete with OLTP for CPU/I/O, offload data to a data warehouse or dedicated analytical engine via ETL/ELT, CDC, or replication.

This isolates resources and unlocks columnar storage, yet adds pipelines, data delay, storage spend, and reconciliation duties. Do not spin up a separate warehouse if an index or materialized view already meets SLAs at lower cost.

## 7. Quick Comparison Table

| Solution | Best-Fit Problem | Relative Complexity | Primary Consistency Risk |
|---|---|---|---|
| SQL/index/stats tuning | Inefficient queries, excess scans, bad plans | Low to medium | Usually low if semantics stay intact |
| Scale-up | Single node lacks CPU/RAM/I/O while load stays centralized | Low to medium | Minimal semantic change; still needs HA |
| Read replicas | Read load exceeds primary capacity | Medium | Replication lag, stale reads |
| Caching | Repeated reads tolerating TTL/invalidation | Medium | Cache staleness and invalidation races |
| Partitioning | Large tables, time/key-scoped queries and retention | Medium | Usually unchanged if well designed; verify pruning |
| Materialized view/read model | Repeated joins/aggregations, dashboards with own SLAs | Medium to high | Refresh lag or eventual consistency |
| Sharding | Single node lacks long-term capacity or storage | High | Cross-shard transactions, uniqueness, and routing |
| Separate data warehouse | Heavy analytics contending with OLTP | High | Stale data, pipeline drift, or missing records |

Complexity ratings are relative. Managed cloud services reduce some operational chores for replicas, yet they never eliminate consistency trade-offs or application-level engineering.

## 8. Quantifying Benefits and Total Cost of Ownership

Never compare a few hours of SQL tuning against a new architecture using upfront build cost alone. Evaluate both benefits and costs over the same horizon, such as 12 or 24 months.

### 8.1. Technical Benefits

Measure changes in:

- Request and query p95/p99 latency.
- Throughput at identical concurrency.
- CPU seconds or I/O bytes per request/transaction.
- Connections needed to sustain target throughput.
- Timeout, deadlock, and error rates.
- Remaining headroom before hitting resource ceilings.
- Burst tolerance and post-failure recovery speed.

An optimization may cut query latency without raising throughput if the bottleneck shifts to the connection pool or network. Always evaluate the full request path.

### 8.2. Business Benefits

Translate technical gains into meaningful business impact:

- Fewer failed or timed-out requests.
- Shorter user wait times.
- Higher transaction capacity during peak hours.
- Deferred server or storage upgrades.
- Faster batch/report completion.
- Lower risk of SLA breaches or lost revenue from outages.

Do not attach dollar figures to latency improvements without a grounded model linking them to user experience, conversion, or operational savings.

### 8.3. Total Cost of Ownership (TCO)

A simple model:

\[
TCO = Infrastructure + Engineering + Operations + Migration + RiskCost
\]

Where:

- **Infrastructure:** compute, storage, network, licensing, caches, replicas, and backups.
- **Engineering:** design, coding, testing, migration, tooling, and documentation.
- **Operations:** monitoring, on-call, upgrades, backups/restores, and capacity planning.
- **Migration:** dual-writes, backfills, cutovers, reconciliation, and parallel-run costs.
- **RiskCost:** expected cost from data bugs, downtime, stale reads, rollbacks, or added complexity.

Risk costs can be estimated via probability and impact, with assumptions stated explicitly. Never omit them simply because they are hard to measure precisely.

### 8.4. The Value of Headroom

A tuning change may barely alter latency yet create substantial headroom for growth. For example, cutting CPU per request by 40% lets the same node serve much higher volume before saturating, deferring infrastructure expansion.

Conversely, adding replicas expands read capacity while adding fixed costs and lag monitoring. Compare cost per request or cost per transaction at target load.

## 9. Thresholds for Moving from Query Tuning to Architectural Change

No single fixed percentage applies everywhere. Architectural change becomes justified when most of these hold true:

1. Top queries are already tuned with sound execution plans.
2. No major wasted scans, joins, sorts, or round trips remain.
3. Indexes and statistics fit the workload, factoring in index write overhead.
4. Transactions and lock contention have been addressed at app/schema level as far as practical.
5. The database still hits CPU, I/O, memory, connection, or storage limits under normal/peak traffic.
6. Load growth outpaces vertical scale-up or local tuning within the forecast horizon.
7. A specific architectural change directly addresses that bottleneck.
8. Expected benefits outweigh total costs and risks over the system's horizon.

Examples:

- If CPU is high because one missing index forces full-table scans, fix the query/index first.
- If CPU saturates despite clean plans and read traffic scales linearly, read replicas or read offloading fit.
- If a huge historical table is always queried by date, partitioning enables pruning and retention management.
- Only when centralized writes on one node hit hard limits and data has a natural shard key should you consider sharding.
- If dashboards constantly recompute the same historical aggregates, summary tables or read models fit better than scaling up the primary.

## 10. Decision Example: Rising Load on an Order-Listing API

An e-commerce platform runs an order-listing API. As users grow, p95 climbs from 120 ms to 900 ms. Database CPU hits 85% at peak, read I/O climbs, and the connection pool queues requests.

### 10.1. Initial Diagnosis

Traces show each request runs multiple queries for orders, customers, and statuses. One list query uses a large `OFFSET`, scanning and discarding many rows. Several queries repeatedly fetch identical customer details.

Before adding replicas, the engineering team:

- Replaces deep `OFFSET` with keyset pagination using a deterministic sort order.
- Adds a composite index on tenant/customer and timestamp after checking selectivity.
- Eliminates N+1 queries with joins or batch fetching.
- Selects only displayed columns.
- Re-measures pool waits and query counts.

Suppose after these fixes, p95 drops to 250 ms and CPU drops to 55% at the same load—a huge win without any architectural change.

### 10.2. Load Continues Growing

Three months later, traffic doubles again. Top queries still have clean plans, yet primary CPU and read I/O near saturation once more. Analysis reveals most load comes from list reads and dashboards; order writes are a smaller share requiring strong consistency.

Read replicas can fit part of the read load, provided:

- The API specifies which queries tolerate stale data.
- Post-write reads stay on the primary briefly or use a read-your-writes mechanism.
- Dashboards tolerate replica lag within an explicit threshold.
- Lag metrics and primary fallback exist if replicas fall behind.
- Connections and load on replicas are bounded.

The team can move dashboards and historical queries to replicas first, then shift eligible API reads that do not need immediate latest state. The primary continues handling writes and read-your-writes queries.

### 10.3. Post-Replica Evaluation

Compare at the same request rate:

- API and dashboard p95/p99 latency.
- CPU/I/O on primary and replicas.
- Replication lag and standby query conflicts.
- Active/pending pool counts per node.
- Total compute, storage, and operational cost.
- Rate of primary fallbacks.

If replicas relieve the primary yet lag violates product expectations or routing breaks read-your-writes, adjust workload scope or choose an alternative read model.

## 11. Risks of Architectural Changes

### 11.1. Read Replicas and Stale Reads

Asynchronous replication can leave a replica behind the latest commits. A user flow may update an order and immediately read stale state from a replica.

Mitigations:

- Read from the primary on flows requiring read-your-writes.
- Attach a session consistency token or LSN and read from a replica only after it replays past that point, if supported.
- Route queries based on consistency level and business semantics.
- Explicitly accept bounded staleness for dashboards and reports.

Never assume read replicas have zero lag.

### 11.2. Cache Invalidation and Stampedes

Caching accelerates repeated reads yet requires expiration and refresh policies. When many requests miss a hot key together, they can stampede the database. Mitigate with singleflight/request coalescing, stale-while-revalidate, or bounded refresh concurrency.

When invalidation is unreliable, TTL provides a rough upper bound on staleness but does not guarantee fresh data right after updates. Flows requiring immediate accuracy must query the primary or use synchronous synchronization.

### 11.3. Sharding and Data Skew

The shard key dictates data placement. If traffic clusters around one mega-tenant or key range, one shard runs hot while others sit idle. Adding nodes does not help if routing keeps funneling traffic to that same shard.

Before sharding, verify:

- Cardinality and skew of the shard key.
- Whether queries route to one shard or routinely cross shards.
- Scope where unique keys and foreign keys must hold.
- How multi-shard transactions are handled.
- Procedures for rebalancing and changing shard keys.
- Cluster-wide backup, restore, and disaster recovery.

### 11.4. Partitioning and Planner Overhead

Partitioning reduces work only when query predicates trigger pruning. If queries omit the partition key or write predicates in ways the planner cannot prune, the engine checks many partitions. Excessive partition counts also raise planning and management overhead.

### 11.5. Read/Write Separation and Eventual Consistency

CQRS or read models produce asynchronous read stores. When pipelines lag, dashboards or APIs show stale states. Define maximum lag, missing-data detection, replays, rebuilds, and reconciliation against the source of truth.

## 12. Process for Comparing Both Options

**Step 1 — State the business problem.** Identify endpoints, users, SLAs, peak windows, and SLA-breach impact.

**Step 2 — Collect a baseline.** Measure p50/p95/p99, throughput, query time, pool waits, CPU, memory, I/O, lock waits, storage, and current cost.

**Step 3 — Rank root causes.** Find top queries by total time, bad plans, excess scans, N+1 patterns, lock contention, storage bottlenecks, and connection limits.

**Step 4 — Estimate local optimizations.** Propose SQL/index/stats/transaction/batch fixes. Estimate gains, change scope, write overhead, and semantic risks.

**Step 5 — Test optimizations in a representative environment.** Hold data, workload, concurrency, and cache state constant; re-measure with identical metrics.

**Step 6 — Identify remaining limits.** If bottlenecks shift to node resources or capacity limits despite clean queries, document what local tuning cannot fix.

**Step 7 — Propose a small set of architectural options.** For each, detail new components, data flows, consistency, failure modes, migration, TCO, and rollback capability.

**Step 8 — Compare benefits vs. costs.** Use the same analysis horizon, target load, and SLA criteria, including operational overhead and risk.

**Step 9 — Run a small pilot.** Use canary routing, shadow reads, a replica for one query group, or a partition pilot. Cross-check results against the primary source.

**Step 10 — Roll out in phases.** Use feature flags, routing controls, concurrency caps, dashboards, and rollback thresholds.

**Step 11 — Evaluate post-rollout.** Re-measure latency, throughput, error rates, resource headroom, consistency lag, cost, and operational effort.

**Step 12 — Decide to keep or revert.** Expand only when gains are durable, data stays accurate, and operations can handle failure modes.

## 13. Decision Matrix

| Observed Condition | Prioritize Evaluating | Reason |
|---|---|---|
| A few queries dominate total DB time | SQL/index/stats tuning | Eliminates wasted work with narrow scope |
| High N+1 and round-trip counts | Batch fetching, joins, or API/query redesign | Cuts call counts and pool occupancy |
| CPU/RAM/I/O scarce with clean plans, moderate growth | Scale-up | Adds capacity with minimal semantic change |
| Heavy read load, moderate write load | Read replicas | Offloads reads from the primary |
| Repeated reads tolerating TTL | Caching | Avoids repeated query execution |
| Large tables with time-based queries/retention | Partitioning | Enables pruning and lifecycle management |
| Repeated heavy joins/aggregations | Summary table/materialized view/read model | Precomputes or restructures data for reads |
| OLTP degraded by large dashboard scans | Separate analytical workload | Isolates CPU/I/O and concurrency |
| Single node at sustainable limit, natural split key | Sharding | Scales storage and throughput horizontally |

This matrix only guides investigation. Final choices must be validated against real workloads and explicit consistency requirements.

## 14. Benchmarking and Before/After Verification

A good experiment answers whether the change fixed the real bottleneck and whether it introduced new costs.

### 14.1. Hold Comparison Conditions Constant

- Same snapshot or statistically equivalent dataset.
- Same request mix and query parameters.
- Same concurrency and warm-up window.
- Documented warm/cold cache and replica states.
- Same SLAs and error thresholds.
- Long enough run to observe checkpoints, batches, or traffic peaks if relevant.

### 14.2. Compare Across Two Layers

**Query layer:** execution time, actual rows, buffers, temp spills, query call counts, lock waits.

**System layer:** request p95/p99, throughput, CPU, memory, I/O, connection pools, replication lag, cache hit rates, and cost.

Do not declare success if queries got faster while end-to-end requests remain slow due to pool waits, networking, or another downstream service.

### 14.3. Acceptance Criteria

Define pass criteria before testing, such as:

- Endpoint p95 stays below SLA at target load.
- p99 remains within bounds under concurrent read/write load.
- Throughput rises without introducing new lock waits or errors.
- Replica lag or cache staleness stays within business bounds.
- CPU/I/O retains headroom for projected growth.
- Infrastructure and operational costs stay within budget.
- Traffic can roll back or revert to the prior path within a bounded time.

Thresholds must reflect actual SLAs and system needs rather than generic defaults.

## 15. Common Misconceptions

- **"If the database is slow, we need sharding."** A single bad query or missing index may be the cause; sharding adds complexity without fixing access paths.
- **"Adding read replicas makes writes faster."** In primary/replica topologies, writes still flow through the primary; replicas mainly scale reads.
- **"Scale-up solves every bottleneck."** Adding CPU will not fix lock contention, flawed query logic, or a slow WAL volume.
- **"Partitioning is the same as sharding."** Partitioning splits relations within one database; sharding distributes data across multiple nodes.
- **"Caching always reduces load."** Misses, stampedes, and bad invalidation can amplify load or serve stale data.
- **"Read replicas always return the latest data."** Asynchronous replication lags; route according to consistency requirements.
- **"Query tuning only means cutting single-run latency."** Consider call counts, total database time, concurrency, and write overhead.
- **"More indexes are always better."** Indexes consume storage, bloat WAL, and slow down `INSERT`/`UPDATE`/`DELETE`.
- **"Separate read models need no reconciliation."** Async pipelines require replays, deduplication, lag monitoring, and drift checks.
- **"Adding nodes scales throughput linearly."** Skew, network hops, coordination, and hot keys cap scalability.
- **"Low-load benchmarks are enough to decide."** Real bottlenecks often emerge only under production-like concurrency and data sizes.
- **"Architectural cost is just server spend."** Engineering, migrations, on-call operations, backups, restores, and consistency risks are real costs too.

## 16. Checklist: Query Optimization vs. Architectural Change

- [ ] Identified target endpoints/workloads and explicit SLA requirements.
- [ ] Captured baseline p50/p95/p99, throughput, error rates, and resource utilization.
- [ ] Ranked queries by total execution time and call frequency.
- [ ] Inspected execution plans, actual rows, buffers, and sort/hash spills.
- [ ] Checked indexes, statistics, N+1 patterns, transaction duration, and lock contention.
- [ ] Tested low-risk local optimizations and re-measured.
- [ ] Confirmed whether remaining bottlenecks stem from node resources, load distribution, or capacity.
- [ ] Defined at least one architectural option addressing that exact limit.
- [ ] Estimated compute, storage, network, engineering, migration, and operational costs.
- [ ] Assessed replication lag, cache staleness, cross-shard operations, or eventual consistency impacts.
- [ ] Planned backup, restore, failover, rebalancing, and incident response workflows.
- [ ] Designed controlled experiments and explicit acceptance criteria.
- [ ] Prepared canary/feature flags, data reconciliation, and a rollback plan.
- [ ] Re-measured p95/p99, throughput, resource headroom, and TCO post-rollout.

## Conclusion

Query optimization eliminates wasted work within the current architecture; architectural changes expand or distribute capacity when remaining limits cannot be solved practically via local tuning. Sound decisions begin with a baseline, execution plans, and hard evidence across CPU, I/O, memory, locks, connections, and storage capacity. Only then should you weigh scale-up, read replicas, caching, partitioning, sharding, read models, or analytical offloading by benefit and cost.

Architectural costs encompass infrastructure, engineering, migrations, operations, and consistency risks. Replicas can lag, caches can go stale, sharding complicates cross-shard operations, and async read models require reconciliation. Test with representative workloads, define acceptance criteria and rollback plans before shifting traffic, and scale a solution only when it sustainably improves SLAs and headroom while remaining operable and recoverable by your team.
