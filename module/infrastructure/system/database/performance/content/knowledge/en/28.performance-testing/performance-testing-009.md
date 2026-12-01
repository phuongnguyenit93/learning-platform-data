# Performance Regression Testing After SQL, Index, Configuration, or Version Changes

## Lesson Objectives

A change is considered correct when business outputs remain accurate, yet correctness alone is not enough to declare a change safe for production. A new SQL query may shorten one query's runtime while increasing write cost; a new index may speed up lookups while slowing INSERT/UPDATEs; a configuration parameter may help a test workload while starving memory under higher concurrency; a new database version may pick different execution plans.

In the **Performance Testing** chapter of the **DATABASE_PERFORMANCE** module, this lesson guides performance regression testing after changing SQL, indexes, configurations, or versions. The **DATABASE_PERFORMANCE** module teaches database performance optimization based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Accordingly, every change must be evaluated on a representative workload against a trustworthy baseline, measuring both gains and induced costs against pre-defined acceptance criteria before rollout.

After this lesson, you will be able to:

- Explain the purpose and scope of performance regression testing.
- Build a reproducible pre-change baseline.
- Prepare sufficiently representative data, configurations, and workloads.
- Compare execution plans, latency, throughput, and resource consumption.
- Spot side effects when adding/dropping indexes, rewriting SQL, tuning parameters, or upgrading databases.
- Design regression thresholds based on SLAs and measurement variance.
- Automate benchmarks in CI/staging and monitor post-deployment canaries.
- Make evidence-based decisions to accept, investigate further, or roll back.

## 1. What Is Performance Regression Testing?

**Performance regression testing** is the process of measuring and comparing a system's performance behavior before and after a change to determine whether the change slows down queries, lowers throughput, increases resource consumption, or degrades load resilience.

Test scope goes beyond the single SQL statement modified. A database change can ripple across multiple workloads:

- Adding an index speeds up reads while increasing WAL and write time.
- Changing a predicate helps one parameter value while worsening plans for another.
- Raising `work_mem` eliminates sort spills for one query while inflating total memory when many queries run concurrently.
- Upgrading database versions can alter the planner, statistics, executor, or I/O behavior.
- Adjusting fillfactor can increase HOT updates while enlarging the heap.
- Enabling a new feature may lower average latency while worsening p99 under heavy load.

Regression testing must examine the **read path**, the **write path**, and the **system as a whole**. Good results on an isolated query do not guarantee good results on a mixed workload.

### 1.1. Questions Testing Must Answer

1. Do result sets and returned row counts remain accurate?
2. How do p50, p95, and p99 latencies change?
3. Does throughput at identical concurrency rise or fall?
4. How do CPU, memory, I/O, WAL, temp space, and connection usage change?
5. Did execution plans change, and are the new plans sound for the data and parameters?
6. Did optimizing one query group slow down another group?
7. Does the system still meet SLAs at peak load and over sustained runs?
8. Can regressions be caught pre-release and rolled back within allowed recovery windows?

### 1.2. Distinguishing Correctness Tests from Performance Tests

Correctness tests verify accurate data and business outcomes. Performance tests verify timing, throughput, and resource targets. Both must run together because an optimization can inadvertently alter semantics or drop records.

For instance, adding a `LIMIT` clause makes a query faster while returning incomplete data. Altering a join may reduce intermediate rows while excluding unmatched records. A partial index may not cover values outside its predicate. Never treat faster execution as a success if results are no longer equivalent.

## 2. Building a Pre-Change Baseline

A baseline is a reference dataset measured under repeatable conditions. A weak baseline leads to false conclusions: a system may look faster simply because caches were warm, data was smaller, or client counts were lower.

### 2.1. Metrics to Record

| Group | Metrics | Significance |
|---|---|---|
| Latency | p50, p95, p99, max, and timeout rate | Response time and distribution tail |
| Throughput | Requests/s, transactions/s, rows/s, MB/s | Volume of completed work |
| SQL | Calls, total time, mean time, rows, query fingerprint | Which queries consume resources |
| Plan | Scans, joins, sorts, aggregates, estimated/actual rows | How the database executes work |
| Buffer/I/O | Shared hits/reads, temp reads/writes, read/write latency | Memory and storage access volume |
| CPU | CPU utilization, CPU time, run queues | Compute consumption |
| Memory | RSS, caches, work memory, peak memory, swap | Memory pressure and spill risk |
| Concurrency | Active sessions, pool pending, lock waits, deadlocks | Concurrent processing capacity |
| Write path | WAL bytes, commit latency, checkpoints, write throughput | Write and durability cost |
| Operations | Database size, index size, replication lag, cost | Long-term impact and cost |

You do not need every metric for every test. Pick metrics tied to the change hypothesis plus a set of guardrail metrics to catch side effects.

### 2.2. Baselines by Query Fingerprint

Query fingerprinting groups statements sharing the same structure despite differing literal values. Rather than tracking every query with distinct IDs or timestamps, rank by fingerprint to identify which SQL groups dominate total time.

In PostgreSQL, the `pg_stat_statements` extension provides aggregated statistics per normalized query. Example on versions using current execution-time columns:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written,
    left(query, 300) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Column names may vary across PostgreSQL and extension versions; check your actual schema before building dashboards. Counters are typically cumulative since reset or startup, so take two timed snapshots and compute deltas.

Do not rank solely by `mean_exec_time`. A 10 ms query called hundreds of thousands of times can consume far more resources than a rare 2-second query. Inspect `calls`, `total_exec_time`, percentile latency from tracing, and endpoint criticality together.

### 2.3. Recording the Baseline Environment

For every run, record:

- Database engine, version, extensions, and drivers.
- CPU, RAM, storage type, IOPS/throughput limits, and filesystem.
- Database parameters affecting queries and concurrency.
- Schema, indexes, partitions, and data sizes.
- Statistics freshness and timestamp of the latest `ANALYZE`.
- Connection pools, client counts, workers, and concurrency.
- Application version, SQL text/fingerprints, and input datasets.
- Cache state, warm-up duration, and run timestamp.

When comparing two versions, hold these factors constant or document differences explicitly. You cannot credit an SQL rewrite for faster queries if the subsequent run had more RAM or a smaller dataset.

## 3. Preparing Representative Data and Workloads

A small, clean, uniformly distributed test dataset rarely mirrors production behavior. The planner and storage engine can pick vastly different strategies when data is large, skewed, or contains many duplicates.

### 3.1. Data Characteristics to Preserve

- Row counts and table sizes close to target scale.
- Cardinality, skew, and NULL rates on filter/join columns.
- Ratio of recent, historical, and frequently updated records.
- Row size, JSON/TOAST, or large payload distributions.
- Index counts and sizes.
- Partition counts and row distributions across partitions.
- Bloat levels and vacuum state matching production.
- Foreign keys, unique constraints, and triggers impacting the write path.

If production data cannot be used, generate synthetic data with matching distributions. Matching row counts alone is insufficient; reproduce skew and column correlations whenever they affect selectivity or join cardinality.

### 3.2. Protecting Sensitive Data

When cloning data for benchmarks, follow organizational security and access policies. Apply masking, tokenization, or synthetic generation. Masking must preserve distributions needed for benchmarking without exposing personal data or business secrets.

### 3.3. Workload Mix

Workloads should reflect real proportions of operations:

| Group | Example | Impact to Observe |
|---|---|---|
| Point lookup | Find order by ID | Index lookup, cache hit, latency |
| Range scan | Read events over a time window | Pages read, partition pruning, I/O |
| Join/report | Multi-table join and aggregation | Join order, hash/sort memory, temp spills |
| Insert | Ingest events or orders | WAL, index maintenance, commit latency |
| Update | Change status, update balances | Row locks, HOT updates, WAL, and bloat |
| Delete/retention | Purge old records | Dead tuples, vacuum, WAL, lock duration |
| Concurrent mixed | Simultaneous reads and writes | p95/p99, locks, CPU/I/O contention |

If you benchmark only SELECTs while production executes heavy UPDATEs, adding an index will look great yet slow down total workload throughput. Keep read/write ratios and concurrency aligned with target scenarios.

### 3.4. Query Parameters Must Be Diverse

A prepared statement can receive parameter values with vastly different selectivities. For instance, `tenant_id = ?` may return 10 rows for a small tenant yet millions of rows for a large tenant. A plan ideal for small tenants can perform poorly for large ones.

The test suite should cover:

- Frequent and rare values.
- Short and long time ranges.
- Largest tenants or data groups.
- Valid NULL or boundary values.
- Early and deep pages if using pagination.
- Low-row-count and high-row-count cases.

Never benchmark a single favorable parameter and generalize to all requests.

## 4. Designing Test Types

No single test catches every regression. Choose test tiers matching cost and change scope.

### 4.1. Single-Query Microbenchmarks

Microbenchmarks isolate a specific query or operation, usually repeating it on a fixed dataset and parameter set. They excel at screening SQL rewrites, indexes, or plans.

Limitation: microbenchmarks miss full-system contention, connection pools, background jobs, and competing I/O. Use them to screen changes, then validate under mixed workloads.

### 4.2. Load Tests

Load tests run the system at expected or peak load to verify SLAs and throughput. Step load across defined tiers, holding each long enough to stabilize and measure latency percentiles.

### 4.3. Stress Tests

Stress tests push past expected load to locate saturation and overload behavior. Goals include finding maximum throughput, where p99 spikes sharply, where queues accumulate, and how the system recovers as load drops.

### 4.4. Soak Tests

Soak tests sustain steady load over long durations to expose cumulative issues such as memory leaks, connection leaks, bloat, WAL retention, cache churn, autovacuum backlogs, or creeping queues.

### 4.5. Spike Tests

Spike tests apply sudden load surges to observe how connection pools, caches, autoscaling, queues, and the database respond. They fit systems facing peak hours, campaigns, or synchronized batch launches.

### 4.6. Mixed Workload and Concurrency Tests

Mixed workloads run diverse read and write queries concurrently. This is typically essential before approving index or config changes because the cost of one operation can degrade another.

## 5. Comparing Before and After Execution Plans

Execution plans reveal how the database intends to read data. Regression testing must save plans before and after changes to catch access path shifts, cardinality estimate changes, and resource costs.

### 5.1. Capturing Plans in PostgreSQL

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
ORDER BY created_at DESC
LIMIT 50;
```

On supported versions, add `WAL` to inspect WAL statistics for write statements where applicable. Options and output fields vary by version.

For every plan, record:

- Node types and join order.
- Estimated rows and actual rows.
- Loops per node.
- Buffers hit/read/dirtied/written.
- Sort methods, memory, and disk spills.
- Hash batches and memory usage.
- Planning time and execution time.
- Relevant displayed settings.

### 5.2. Estimated Rows vs. Actual Rows

If the planner estimates 100 rows when 1 million actually match, it may pick nested loops or poor join orders. Misestimates stem from stale statistics, skew, column correlations, or parameter-sensitive plans.

After a change, do not stop checking merely because `Index Scan` appears. Check total buffers, actual rows, loops, and latency. An index scan can still be slow if it hits the heap millions of times or fetches most of the table.

### 5.3. Plan Text Is Not the Sole Optimization Goal

Plans can change without hurting performance; planner cost is not wall-clock time and varies across environments. Conversely, an identical plan text can still run slower if storage latency or concurrency shifts.

Always pair execution plans with runtime execution metrics. Avoid rigid CI gates requiring exact line-by-line plan text equality unless strictly justified and tightly version-pinned.

### 5.4. EXPLAIN ANALYZE Has Execution Cost

`EXPLAIN ANALYZE` executes the statement and times it on the server. It alters cache states, adds load, and triggers side effects on write statements. To inspect DML, use clones/staging or rollbackable transactions while ensuring all side effects stay transactional. Never run risky queries on production solely to grab plans.

Timing inside `EXPLAIN ANALYZE` also excludes network result transfer to the application. For large result sets, measure end-to-end from the client.

## 6. Regression Testing After SQL Changes

SQL rewrites can alter join order, cardinality, filter pushdown, round trips, or index usage.

### 6.1. Verifying Equivalence

Before comparing speed, confirm both SQL statements return identical results under business semantics:

- Identical filter conditions and time boundaries.
- Identical NULL handling.
- Identical duplicate rules and join cardinality.
- Identical ordering if the application relies on order; enforce explicit `ORDER BY`.
- Identical timezones and precision.
- Identical behavior when related records are absent.

For aggregate queries, compare counts, sums, min/max, and grouped checksums. For large result sets, compare via stable keys or partitioned hashes to detect discrepancies.

### 6.2. Testing Multiple Parameter Sets

Run both queries across representative parameters: high/low selectivity, small/large tenants, short/long time spans, and empty results. If the application uses prepared statements, inspect driver and database plan-cache behavior.

### 6.3. Measuring End-to-End

Time from when the application dispatches the query until all results are read, covering:

- Pool acquisition and network round trips.
- Parse/prepare overhead if any.
- Server execution.
- Result-set transfer.
- Driver/ORM decoding and mapping.
- Returned row and column counts.

SQL that runs faster on the server yet returns wider columns can make the overall request slower due to network and mapping overhead.

## 7. Regression Testing After Index Changes

Indexes affect both reads and writes. A new index can cut pages read for target queries while inflating storage, WAL, cache pressure, and INSERT/UPDATE/DELETE costs.

### 7.1. Measuring Read Gains

- Query latency and throughput of queries using the index.
- Actual rows, buffers read, and heap fetches.
- Whether sorts were eliminated.
- Cache hit ratios and index size.
- Behavior across parameters with varying selectivity.

### 7.2. Measuring Write Costs

- INSERT/UPDATE/DELETE throughput.
- WAL bytes and commit latency.
- Index size and growth rate.
- HOT update ratio where relevant.
- Vacuum/index maintenance and replication lag.
- Buffer cache pressure from large indexes.

### 7.3. Verifying the Index Is Actually Used

In PostgreSQL, per-table index statistics reveal scan counts and buffer usage:

```sql
SELECT
    schemaname,
    relname,
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

These are cumulative counters and must be read alongside `stats_reset`, observation duration, and workload. Low `idx_scan` does not automatically prove an index is useless: it may enforce constraints, serve rare yet critical queries, or have been created recently.

### 7.4. A New Index Can Slow Other Queries Down

Indexes consume cache and storage; more indexes amplify write costs. They also give the planner extra options that may shift plans when statistics or parameters change. Check top queries before and after—not solely the query the index was built for.

When testing index creation, use clones or canaries. In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces DML blocking compared to regular index builds, yet executes in multiple phases, consumes I/O, requires extra space, and cannot run inside a transaction block. Concurrent builds do not replace benchmarking.

## 8. Regression Testing After Configuration Changes

Configuration parameters alter behavior across an entire instance or database. A value optimal for one query is not necessarily optimal when many queries run concurrently.

### 8.1. Configuration Categories

| Category | PostgreSQL Examples | Impacts to Verify |
|---|---|---|
| Memory | `shared_buffers`, `work_mem`, `maintenance_work_mem` | Caching, sorts/hashes, total memory at high concurrency |
| Planner | `random_page_cost`, `effective_cache_size`, statistics target | Scan/join choices and estimated costs |
| Parallelism | `max_parallel_workers`, `max_parallel_workers_per_gather` | CPU concurrency, memory, and I/O |
| WAL/checkpoint | `max_wal_size`, `checkpoint_timeout`, `checkpoint_completion_target` | WAL retention, checkpoint I/O, recovery time |
| Connection | `max_connections`, app-side pool size | Backend memory, context switching, queueing |
| Vacuum | autovacuum thresholds, workers, cost settings | Dead tuples, I/O, and freeze capacity |

Parameter names and behavior vary across versions. Before testing, record current values, reload/restart context, config source, and dependent parameters.

### 8.2. Changing One Group at a Time with a Hypothesis

Changing multiple parameters at once makes it nearly impossible to tell which setting caused gains or regressions. Write concrete hypotheses, for instance:

- "Raising `work_mem` will eliminate temp spills in report X; check peak memory when running 20 reports concurrently."
- "Raising `max_wal_size` will reduce WAL-driven checkpoints; check WAL disk usage and crash recovery time."
- "Lowering `random_page_cost` may shift index scan choices; check multiple query fingerprints and actual storage."

Vary one variable or tightly coupled group, measure, record findings, then proceed. If testing interacting parameters, use a controlled test matrix and keep the baseline intact.

### 8.3. Testing Memory Under Concurrency

Certain memory settings apply per operation or per backend rather than as one server-wide cap. For instance, `work_mem` can be allocated by multiple sort/hash nodes inside a single query across many concurrent sessions. Raising it may stop spills for one query while inducing memory pressure under high concurrency.

Never benchmark only a single session. Run concurrent workloads and measure RSS, peak memory, swap, temp files, and affected queries.

### 8.4. Testing I/O and Checkpoint Configurations

When altering checkpoint or write parameters, measure:

- Checkpoint frequency and duration.
- Buffers written and write/sync times.
- WAL bytes, FPIs, and WAL flush latency.
- Storage read/write latency and queue depth.
- Commit p95/p99 and write throughput.
- WAL directory size, archive backlog, and replication lag.
- Crash recovery time in appropriate tests.

Never judge checkpoint settings solely by single-query latency or checkpoint counts.

## 9. Regression Testing After Database Version Upgrades

Version upgrades can alter the planner, executor, statistics, index formats, extensions, driver compatibility, WAL behavior, and default configurations. Queries may switch plans even when SQL and schemas remain unchanged.

### 9.1. Preparing the Comparison Environment

- Clone data with equivalent scale and distributions.
- Use identical schemas, indexes, and compatible extensions.
- Document parameter settings and default changes between versions.
- Run `ANALYZE` consistently after restore/upgrade where required.
- Preserve identical workloads, parameter sets, and concurrency.
- Separate upgrade overhead, warm-up, and steady-state windows.

Never compare an already cache-warmed old database against a freshly booted new database and conclude the upgrade is slower. Run controlled warm-ups, and run separate cold-cache tests if cold start is an operational requirement.

### 9.2. Comparing Plans and Statistics

Archive top-query plans before upgrading. Afterward, inspect significant shifts:

- Changed join orders or join algorithms.
- Index scans flipping to sequential scans or vice versa.
- Large swings in estimated rows.
- Sorts/hashes starting to spill.
- Parallel plans appearing or disappearing.
- Altered partition pruning.
- Rising planning time or increased parameter sensitivity.

Do not demand identical plans everywhere. Focus on changes with real performance impact and understand why they happened.

### 9.3. Checking Extensions and Drivers

Verify compatibility of extensions, collations, locales, drivers, and ORMs with the new version. Collation or data-type changes can affect sort ordering and index integrity. Unsupported extensions may drop functionality or require rebuilding objects.

### 9.4. Verifying Recovery and Operations Too

Beyond query benchmarks, test backup/restore, replication, failover, monitoring, vacuuming, index maintenance, log formats, and migration workflows. A version with faster queries that breaks replication stability or slows backups still fails production requirements.

## 10. Reliable Measurement Methodology

Performance fluctuates naturally due to caches, schedulers, I/O, checkpoints, autovacuum, background jobs, and competing clients. One faster run does not prove improvement.

### 10.1. Warm-Up and Cold Runs

Warm-up loads code, plans, and hot data into caches. Cold runs measure behavior when caches are cold or right after restarts. Both answer different questions:

- Warm workloads reflect steady state when active working sets sit in cache.
- Cold workloads reflect restarts, failovers, cache misses, or infrequently accessed data.

Document cache states explicitly and run comparable comparisons. Never flush production caches to run cold tests.

### 10.2. Repeating Runs and Using Percentiles

Run multiple independent iterations after warm-up. Report medians and p95/p99 rather than means alone. For very short queries, time batches of executions to minimize timer and scheduling noise.

If variance is high, add repetitions or investigate noise sources before setting regression thresholds. Never discard outliers merely because they look ugly; exclude points only for clear, documented measurement incidents.

### 10.3. A/B or Paired Runs

Where feasible, interleave baseline and candidate runs on the same environment to cancel time-based drift. For example:

```text
Run 1: baseline
Run 2: candidate
Run 3: candidate
Run 4: baseline
Run 5: baseline
Run 6: candidate
```

Ordering can be randomized. Across each pair, preserve identical inputs, concurrency, and warm-up durations. This prevents the candidate from always running during quieter periods.

### 10.4. Statistical Significance vs. Effect Size

Do not ask merely whether a difference exists; ask whether it is large enough to affect SLAs or cost. If p95 naturally fluctuates ±8%, a 2% shift is inconclusive. If p99 jumps 40% and breaches the SLA, investigate even if the mean only rose 3%.

Thresholds can combine percentage and absolute criteria:

```text
Regression if:
  candidate_p95 > baseline_p95 * 1.10
  AND candidate_p95 exceeds SLA
```

This is an example only. Critical transactions may need tighter gates, while batch workloads may tolerate looser ones. Lock thresholds before running to avoid moving goalposts afterward.

## 11. Analyzing Regressions by Change Type

### 11.1. After SQL Changes

Check semantics, parameter sensitivity, execution plans, rows, buffers, temp spills, network bytes, and client-side processing. If a query runs faster yet returns more rows or columns, end-to-end requests may still slow down.

### 11.2. After Adding or Dropping Indexes

Check beneficiary queries, other top queries, write throughput, WAL, index sizes, cache pressure, and vacuuming. Dropping an index saves write cost yet can cripple a rarely called query; weigh business criticality and total time rather than scan count alone.

### 11.3. After Configuration Changes

Test both single sessions and realistic concurrency. Memory, parallelism, and connection parameters often interact. Document whether parameters require reload or restart, actual active values afterward, and exact rollback steps.

### 11.4. After Version Upgrades

Inspect top queries, plan shifts, extensions, collations, drivers, statistics, replication, backup/restore, and operational procedures. Separate warm-up and migration overhead so startup costs are never misread as steady-state regressions.

## 12. Automating Regression Testing

Not every benchmark needs to run on every commit. Organize tests into tiers balancing CI speed and confidence.

### 12.1. Fast Pull-Request Tier

- Run correctness tests on modified queries.
- Run brief microbenchmarks on a fixed dataset.
- Compare query plans or key execution metrics.
- Flag abnormal spikes in query counts, result rows, or buffer reads.

This tier screens obvious regressions but does not replace full load tests.

### 12.2. Periodic Benchmark Tier

- Run mixed workloads on production-like staging environments.
- Drive concurrency matching realistic traffic profiles.
- Store latency distributions, throughput, and resource metrics.
- Compare against versioned baselines.
- Archive plans and query fingerprints for triage.

### 12.3. Major Pre-Release Tier

For broad index changes, instance sizing changes, or database upgrades, run load/stress/soak tests alongside backup/restore and failover drills. Use sufficiently large datasets and representative workloads in dedicated test windows.

### 12.4. Archiving Benchmark Artifacts

Every result should attach:

- Commit or release identifier.
- Database version and configuration.
- Dataset version/size.
- Workload scripts and seeds.
- Machine/storage profiles.
- Warm-up and test durations.
- Concurrency and request mix.
- Baseline reference.
- Raw metrics and summaries.
- Conclusions, thresholds, and sign-offs per organizational process.

Never save only dashboard screenshots without raw data or configs; screenshots alone make reproduction and future comparisons difficult.

## 13. Canaries and Post-Deployment Monitoring

Staging benchmarks cannot perfectly mirror production. Certain regressions surface only under real data, traffic skew, live cache states, or concurrent workloads.

### 13.1. Canary Rollouts

Canaries expose a small traffic slice or subset of instances to the change first. Compare candidate against control simultaneously whenever possible.

Monitor:

- Per-endpoint p95/p99 and error rates.
- Query fingerprints and database time.
- CPU, I/O, memory, and connection pools.
- Lock waits, deadlocks, WAL, and replication lag.
- Cache hit rates or temp spills where relevant.
- Business outcomes and data reconciliation.

### 13.2. Stop Thresholds and Rollback

Pre-define abort triggers, such as:

- p99 breaching SLA continuously over a defined window.
- Error/timeout rates exceeding error budgets.
- Throughput dropping at identical request rates.
- Saturation in CPU, memory, I/O, or connection pools.
- Abnormal surges in lock waits, deadlocks, WAL backlogs, or replica lag.
- Data discrepancies or business errors appearing.

Rollbacks must be feasible and rehearsed beforehand. For indexes, rollback may mean dropping the index after checking query impacts; for configs, restoring prior values; for SQL, reverting to the previous code path; for major upgrades, rollback can be complex due to on-disk formats and migrations. Never assume every database upgrade can simply downgrade binaries.

## 14. Practical Example: Adding an Index to Speed Up an Order Search API

Suppose an order search API filtering by `customer_id` and a time range has a p95 of 450 ms. Engineering proposes a composite index:

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC);
```

### Step 1 — Baseline

Record:

- API p50/p95/p99.
- Query calls and total fingerprint time.
- Plans, actual rows, and buffers.
- INSERT/UPDATE throughput on `orders`.
- Current WAL bytes, commit latency, and index sizes.
- CPU/I/O and concurrency.

### Step 2 — Generate Representative Test Data

Preserve order-per-customer skew across small and large customers. Span enough historical time so range queries select both small and large slices. Match production index counts and write rates closely.

### Step 3 — Evaluate Candidate

Build the index on a clone or test environment and run identical queries and parameter sets. Check whether the index is used, how much buffer reads drop, whether sorting is eliminated, and how p95/p99 shift.

### Step 4 — Measure Write Cost

Run identical INSERT/UPDATE workloads. Compare throughput, WAL, commit latency, index size, and cache pressure. If read APIs speed up 35% while write throughput drops 20% on a write-heavy system, re-evaluate net benefit.

### Step 5 — Run Mixed-Load Validation

Run the read API concurrently with ingestion and updates. Watch pool pending counts, CPU, I/O, p99, and lock waits. Confirm the candidate wins in mixed workloads rather than read-only benchmarks alone.

### Step 6 — Canary and Decide

Roll out the new index or SQL to a small scope per plan, monitor identical metrics, and keep rollback ready. Expand only when read SLAs improve, the write path stays within budget, and storage cost is acceptable.

## 15. Performance Regression Report Template

A concise, verifiable report should follow this structure:

| Section | Details to Record |
|---|---|
| Change | SQL/index/config/version change and rationale |
| Hypothesis | Expected bottleneck resolved |
| Environment | Engine/version, CPU/RAM/storage, configs |
| Data | Scale, distributions, indexes, statistics |
| Workload | Query mix, parameter set, concurrency, duration |
| Baseline | p50/p95/p99, throughput, CPU/I/O, plans |
| Candidate | Same metrics as baseline |
| Regressions | Degraded metrics, magnitude, confidence, and scope |
| Side effects | Write cost, WAL, storage, replication, memory |
| Correctness results | Row counts, aggregates, checksums, or reconciliation |
| Decision | Accept, investigate, tune further, or roll back |
| Monitoring | Canary metrics, alerts, and observation window |

Example conclusion:

```text
Candidate improved order-search p95 by 28% and reduced shared buffer
reads by 41% across tested small and large tenants. INSERT throughput
dropped 4%, WAL rose 6%, and the index added 3.2 GB. Mixed workloads
still met SLAs with no added lock waits and replication lag within bounds.
Outputs reconciled cleanly. Recommend 10% canary traffic with defined
rollback thresholds.
```

Figures above are illustrative examples only, not default thresholds.

## 16. Common Mistakes

- **Measuring only once:** caches, schedulers, and I/O introduce noise; repeat runs.
- **Measuring only the mean:** p95/p99 can degrade even as mean improves.
- **Benchmarking only one query:** an index or config change can slow down other workloads.
- **Using tiny datasets:** fails to expose skew, bloat, I/O, and large-scale planner behavior.
- **Ignoring cache state:** comparing cold runs against warm runs yields false conclusions.
- **Checking only plan text:** identical plans can still slow down due to I/O; different plans are not automatically bad.
- **Trusting planner cost alone:** planner cost is a relative estimate, not milliseconds.
- **Skipping write-path tests after adding indexes:** ignores WAL, storage, and index maintenance overhead.
- **Raising `work_mem` and testing only one session:** ignores total memory under high concurrency.
- **Comparing immediately after an upgrade restart:** candidates may lack warmed caches or updated statistics per procedure.
- **Setting thresholds after seeing results:** rationalizes regressions; lock criteria upfront.
- **Testing staging only once:** production has different traffic skew and background tasks.
- **Lacking a rollback plan:** detects regressions without a fast recovery path.
- **Optimizing speed without checking correctness:** faster queries returning wrong data are failures.

## 17. Performance Regression Testing Checklist

- [ ] Documented the change, hypothesis, and impacted queries/workloads.
- [ ] Saved baseline with configuration, versions, schema, and data.
- [ ] Dataset matches representative scale, cardinality, skew, and read/write ratio.
- [ ] Workload covers common, rare, small, and large parameter sets.
- [ ] Measured p50/p95/p99, throughput, timeouts, and error rates.
- [ ] Archived execution plans and compared actual rows, loops, buffers, and sort/hash/temp usage.
- [ ] Measured CPU, memory, I/O, WAL, connections, lock waits, and replication where applicable.
- [ ] Verified result equivalence for rewritten SQL.
- [ ] Evaluated both read gains and write/storage costs for new indexes.
- [ ] Tested new configs under realistic concurrency with rollback values ready.
- [ ] Verified plans, extensions, drivers, backup/restore, and replication for new versions.
- [ ] Warmed up, repeated runs, and compared under equivalent conditions.
- [ ] Defined regression thresholds and acceptance criteria prior to running.
- [ ] Confirmed mixed workload/load tests show no major side effects.
- [ ] Prepared canary rollout, dashboards, alerts, and rollback plan.
- [ ] Archived results, raw metrics, workload scripts, and environment details for reproducibility.

## Conclusion

Performance regression testing turns an SQL, index, configuration, or version change into an evidence-based decision. Baselines must be reproducible; datasets and workloads must be representative; measurements must cover percentile latencies, throughput, execution plans, and resources. Index evaluations must include the write path, memory changes must test concurrency, and version upgrades must validate plans, extensions, and operational workflows.

Repeat measurements, control cache and environmental state, lock thresholds before running, and validate mixed workloads. Once staging passes, use canaries to catch production differences and expand rollout only when data correctness holds, SLAs stay met, resource headroom remains, and rollback is viable. A change should be accepted only when its benefits hold across the entire workload without shifting cost onto another path.
