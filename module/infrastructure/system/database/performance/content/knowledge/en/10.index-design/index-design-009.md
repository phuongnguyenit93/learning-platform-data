# Verifying New Indexes with Actual Execution Plans and Mixed Read-Write Workloads

Creating a new index does not guarantee improved system performance. An index may allow a `SELECT` query to read fewer pages while simultaneously adding CPU, I/O, log, and memory overhead to `INSERT`, `UPDATE`, and `DELETE` operations. A query may run fast in an isolated test yet slow down under concurrent transactions; an execution plan showing an Index Scan is not automatically faster than an earlier plan using a sequential scan.

In the **Index Design** chapter, this lesson presents how to verify a new index using actual execution plans and mixed read-write workloads. This is an essential step in the **DATABASE_PERFORMANCE** module's optimization methodology: using workload measurement, execution plans, statistics, and knowledge of data access mechanics to validate changes. We will establish a baseline, inspect actual plans, measure read query improvements, measure write amplification, simulate concurrency, and assess impact across the entire workload.

The objective is to answer three questions before accepting an index: did the target query actually improve, how are writes and other queries affected, and do results hold steady under a representative workload?

## Learning Objectives

After completing this lesson, you will be able to:

- Establish a repeatable baseline before creating an index.
- Distinguish estimated execution plans from actual execution plans and understand the limits of each.
- Read actual rows, loops, buffer reads, I/O, sorts, spills, and execution times to evaluate index impact.
- Measure read performance, write performance, and combined transactions separately.
- Explain write amplification and the cost sources incurred while maintaining indexes.
- Design benchmarks with representative data, parameters, cache states, and concurrency.
- Compare p50/p95/p99 latency, throughput, CPU, I/O, lock waits, and commit latency before and after.
- Verify that query results remain unchanged and define criteria for accepting, monitoring, or rolling back an index.

## 1. Why Verify an Index After Creating It?

Adding an index alters the storage structures available to the optimizer. Once the index exists, the DBMS gains another access path. However, the optimizer selects it only if its estimated cost is lower than competing options. Even when the index is chosen, the query may still visit many table pages, perform a sort, filter out many rows, or wait on resources.

Indexes also affect write operations. For each inserted or modified row, the DBMS must maintain affected indexes. A heavily indexed table can read faster yet write slower. Under a mixed workload, read savings from `SELECT`s can be offset by added write overhead.

For example, an e-commerce application may concurrently run:

- `SELECT` order status by tenant and `order_id`.
- `SELECT` order history by tenant, status, and timestamp.
- `INSERT` new orders.
- `INSERT` order line items.
- `UPDATE` inventory and order status.
- `DELETE` or batch-archive old records.

If you benchmark only the history query, a new index might look phenomenal. Yet if the index spans many columns or changes frequently, write throughput can drop. You must test on a representative workload encompassing both reads and writes.

### 1.1. Three Levels of Evidence

| Level | Evidence | Question Answered |
|---|---|---|
| Plan | Estimated/actual execution plan | Which access path did the DBMS choose, and how many rows did it process? |
| Query | Latency, CPU, buffers/I/O, rows read | Did the target query actually perform better? |
| Full workload | Throughput, latency percentiles, writes, locks, and resources | Did the overall system improve under concurrent reads and writes? |

Reliable validation requires all three levels. Looking at plans alone does not prove a better user experience; measuring one query's latency alone does not reveal whether write throughput degraded.

## 2. Preparing Measurements Before Creating an Index

### 2.1. Selecting the Workload to Verify

Start with ranked query fingerprints or business transactions. For each group, record:

- Execution frequency and total execution time.
- p50, p95, and p99 if histogram or tracing data is available.
- Normalized SQL, parameter types, and representative value groups.
- `WHERE`, `JOIN`, `ORDER BY`, `GROUP BY`, and projected columns.
- Estimated rows and actual rows.
- Buffer hits/reads, physical I/O, and temporary data.
- Frequency of `INSERT`/`UPDATE`/`DELETE` on the table and indexed columns.
- Concurrency level and read/write ratio in the workload.

Every proposed index must map to at least one concrete query or constraint. If you cannot state which query needs improvement and which metrics will prove improvement, you do not yet have enough justification to create the index.

### 2.2. Capturing the Baseline

The baseline is the pre-change measurement set. Keep conditions explicit enough to repeat identically after index creation.

| Metric Category | Details to Record |
|---|---|
| Environment | DBMS, version, CPU, RAM, storage, relevant configuration |
| Data | Row count, table size, value distributions, partitions, existing indexes |
| Queries | SQL/fingerprint, parameters, call counts, latency |
| Execution plan | Full plan, estimated rows, actual rows if available |
| Reads | Logical/buffer reads, physical reads, rows examined, bytes |
| Writes | Rows inserted/updated/deleted, log bytes, commit latency |
| Concurrency | Active sessions, connection pool, lock waits, deadlocks |
| System load | Throughput, p50/p95/p99, CPU, memory, I/O, and queue depth |

Record snapshot timestamps and counter reset times. Statistics counters typically accumulate since DBMS startup or the last reset. Comparing cumulative figures from two snapshots is invalid if time windows or reset states differ.

### 2.3. Keeping Data and Parameters Representative

Benchmark data must mirror production scale and distribution. A small, uniform test table can make an index look far better than it performs in production. Include:

- Tenants or customers with small data volumes and very large data volumes.
- Common and rare status values.
- Short and long time ranges.
- Frequently accessed keys and rarely accessed keys.
- Rows with wide payloads, `NULL`s, or varying data lengths.
- `INSERT`/`UPDATE`/`DELETE` ratios close to live traffic.

If a query is parameterized, test multiple parameter groups instead of one favorable value. Skew can cause the optimizer to pick different plans or produce huge differences in actual rows processed.

### 2.4. Controlling Cache State

The first run may read data from storage; subsequent runs may read from buffer cache or OS page cache. Comparing a cold-cache run before creating an index against a warm-cache run afterward leads to false conclusions.

Evaluate separately:

- **Cold-cache behavior:** the working set is not yet cached, reflecting startup states or rarely accessed data.
- **Warm-cache behavior:** frequently used data is already cached, reflecting steady-state load as the working set is reused.
- **Mixed-cache behavior:** part of the data is hot and part must be fetched from storage; often closest to real operations.

Never flush production caches solely to set up a benchmark. Cooling caches can severely disrupt active sessions. Use a test environment or controlled measurement methods instead.

## 3. Estimated Plans vs. Actual Execution Plans

### 3.1. Estimated Plans

An estimated plan shows how the optimizer intends to execute a query based on statistics and its cost model. It can display:

- Scan type and chosen index.
- Join order and join algorithms.
- Estimated rows and estimated cost.
- Sort, aggregate, filter, and intermediate operators.
- Partitions expected to be accessed.

An estimated plan is useful for seeing whether the optimizer recognizes the new index and considers it in plan selection. However, estimated rows are predictions; if statistics are stale or data is skewed, actual row counts can diverge sharply.

### 3.2. Actual Execution Plans

An actual plan adds runtime telemetry from executing the query, which depending on the DBMS can include actual rows, loops, timing, pages read, worker counts, and temporary spills. It shows what the query actually did during the measured execution.

Key metrics:

- **Actual rows:** actual rows flowing through or emitted by an operator.
- **Estimated rows:** rows predicted by the optimizer.
- **Loops:** number of times the operator executed.
- **Actual time/elapsed:** execution timing as defined by the DBMS.
- **Buffers/reads:** cache page accesses or reads into buffers.
- **Temp I/O:** temporary data read/written when sorts or hashes exceed memory.
- **Rows removed by filter:** rows discarded after being read or passed to an operator.
- **Workers/parallelism:** actual worker count and work distribution balance.

Do not simply sum timings across every node in a plan to derive total query time when nodes execute in pipelines or in parallel. Understand how your DBMS reports node timing and loops.

### 3.3. Comparing Estimated Rows with Actual Rows

If the optimizer estimates a predicate returns 100 rows while actual rows are 200,000, the plan may have been chosen on faulty assumptions. Large discrepancies can stem from:

- Outdated statistics.
- Skewed data distributions or multi-column correlations.
- Non-representative parameter values.
- Expressions or data types degrading estimation accuracy.
- Heavy data changes since the last statistics collection.

A new index does not automatically fix estimation problems. After creating an index, inspect statistics and actual rows. If statistics need refreshing, follow your DBMS mechanism and operational procedures.

## 4. Reading Execution Plans to Confirm Index Effectiveness

### 4.1. Did the Chosen Index Provide the Right Access Path?

After index creation, the plan may show Index Seek, Index Scan, Index Only Scan, or equivalent operator names. Inspect:

- Which index is used?
- Which columns participate in the seek or index condition?
- Which predicates still remain as residual filters?
- Must the query visit the table to fetch extra columns?
- By how much do actual rows and pages read drop?
- Does any extra sort remain?

A plan that uses an index is not automatically better. If a query needs 70% of the table's rows, an index scan paired with massive table lookups can cost more than a sequential scan. The goal is lowering total cost, not forcing the optimizer to pick an index.

### 4.2. Index Seek vs. Index Scan

An index seek typically locates a specific key range; an index scan reads part or all of the leaf entries. Exact names and semantics vary by DBMS. An index scan can be completely reasonable if most of the index must be read or the index is much smaller than the table.

Compare entries traversed, rows returned, table accesses, and I/O. Never treat seek/scan labels as the sole criterion.

### 4.3. Covering and Table Accesses

If a query needs columns absent from the index, the DBMS may have to visit the table to fetch missing values. In SQL Server, plans may show Key Lookup or RID Lookup; in other DBMSs, plans may show table access or heap fetches.

Covering indexes reduce those accesses at the expense of larger index size and higher write overhead. After adding `INCLUDE` or covering columns, measure:

- By how much do table lookups drop?
- How do buffer reads and physical reads change?
- By how much does index size grow?
- Do `INSERT`/`UPDATE` operations slow down?
- Does cache pressure increase?

In PostgreSQL, an Index Only Scan also depends on the visibility map and vacuum state; the node may still perform heap fetches. Therefore, seeing the label `Index Only Scan` does not automatically guarantee zero heap accesses.

### 4.4. Sorting and Index Order

An appropriately ordered index can let the DBMS emit rows in `ORDER BY` sequence without a separate sort. Check the plan to see whether the Sort node disappears or sorts fewer rows.

For multi-column `ORDER BY`, `ASC`/`DESC` directions, `NULL` ordering, and tie-breakers must align with index order. An index matching only a prefix may still require sorting the remainder. When `LIMIT` is present, an index can allow stopping early after retrieving enough rows—often a huge win for recent-item lists.

### 4.5. Joins and Access Order

An index on a join key can cut inner-side lookup costs in a nested loop join. Yet when the outer input is large, repeated lookups can become very expensive. Hash join or merge join can outperform on large datasets.

When a new index changes a join plan, inspect:

- Input row counts on each side of the join.
- Actual `loops` on nested loops.
- Lookups into indexes and tables.
- Whether hash tables spill to disk.
- Whether large sorts occur to feed a merge join.
- Total query duration and I/O.

### 4.6. Partition Pruning and Access Scope

If a table is partitioned, local indexes within each partition can help find rows after the DBMS eliminates irrelevant partitions. Check the plan to see how many partitions are touched, whether partition pruning occurs, and whether indexes are used inside those partitions.

Per-partition indexes can multiply storage and maintenance costs. Benchmarks must reflect the number of partitions typically accessed and data distribution across partitions.

## 5. Examples of Checking Actual Plans

### 5.1. PostgreSQL

In PostgreSQL, you can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

Fields to examine:

- `Planning Time`: time spent planning.
- `Execution Time`: execution time as measured by PostgreSQL.
- `actual rows` and `loops`: actual row counts and loop iterations.
- `Buffers`: shared/local/temp blocks hit, read, dirtied, or written.
- `Index Cond`: predicates used to traverse the index.
- `Filter` and `Rows Removed by Filter`: residual filtering applied after the access path.
- `Heap Fetches`: heap page visits required in certain Index Only Scans.

`EXPLAIN ANALYZE` actually executes the statement. For heavy `SELECT`s, it generates real load; for `INSERT`/`UPDATE`/`DELETE`, it modifies data. Run it only in an appropriate environment with a safe plan. You can add the `WAL` option on supporting versions to view WAL activity for writes, though this does not substitute for full production-like workload testing.

### 5.2. MySQL

On MySQL 8.0.18 and later, `EXPLAIN ANALYZE` provides actual timings and row counts for `SELECT` queries:

~~~sql
EXPLAIN ANALYZE
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

The output uses an iterator tree. Inspect actual row counts, loop counts, iterator timings, and deviations from estimates. To inspect index choices and access types, use traditional `EXPLAIN` or JSON format depending on version.

Do not assume every MySQL version supports identical syntax or metrics. Check documentation for your deployed version; `EXPLAIN ANALYZE` executes the query and consumes resources comparable to running the `SELECT`.

### 5.3. SQL Server

In SQL Server, the Actual Execution Plan displays actual row counts, execution counts, lookups, scans, seeks, sorts, spills, and warnings. You can pair it with:

~~~sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT order_id, created_at, total
FROM dbo.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
OFFSET 0 ROWS FETCH NEXT 50 ROWS ONLY;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
~~~

These statistics settings apply to the current session. Correlate results with the actual plan and application measurements. Do not look only at estimated subtree cost or operator percentages in graphical plans, as those are relative estimates rather than actual runtime.

## 6. Measuring Read Workload Benefits

### 6.1. Selecting Read Metrics

For each query fingerprint, measure under identical conditions before and after:

- Calls or executions within the window.
- p50/p95/p99 latency.
- Mean and total execution time.
- Rows examined/read and rows returned.
- Logical/buffer reads.
- Physical reads and storage latency.
- CPU time.
- Sorts, temp reads/writes, and spills.
- Bytes returned and time to last row if clients fetch large result sets.

If an index targets a rare yet critical query, still measure completion time and business SLA compliance rather than relying solely on execution counts.

### 6.2. Measuring Both Queries and Transactions

An individual query may get faster without speeding up the overall transaction if other steps dominate total duration. For example, an order-placement transaction reads products, checks inventory, inserts the order, updates stock, and commits. A new index may speed up a `SELECT` while slowing down an `UPDATE`.

Measure end-to-end transaction duration, lock hold times, commit latency, and retry rates. This reflects application behavior much more accurately than measuring one SQL statement in isolation.

### 6.3. Evaluating Work Reduction

Hypothetical before/after example:

| History Query Metric | Before Index | After Index |
|---|---:|---:|
| Mean latency | 180 ms | 32 ms |
| p95 latency | 420 ms | 75 ms |
| Shared buffer reads | 18,000 | 1,900 |
| Actual rows read in scan | 120,000 | 1,100 |
| Sort rows | 120,000 | 0 |
| Rows returned | 50 | 50 |

These numbers illustrate the evaluation method, not results from a specific DBMS. Confidence grows when the plan confirms a narrower scan scope, sort elimination, and fewer buffer reads. Even so, write costs and the full workload must still be evaluated.

## 7. Measuring Write Amplification and Index Maintenance Cost

### 7.1. What Is Write Amplification?

Write amplification describes the amount of write work generated at the storage or DBMS layer relative to the logical change requested by the application. In the context of indexes, inserting one row can trigger updates to the table and multiple index structures; an update can modify entries across one or more indexes; and all of these can generate logs and page splits.

It can be measured in multiple ways depending on the layer:

- Blocks or pages written.
- Bytes of transaction log / WAL generated.
- Storage write I/O operations.
- CPU time spent on writes.
- Index entries inserted, deleted, or updated.
- Commit latency and replication traffic.

There is no single uniform write-amplification counter across all DBMSs. Pick the metrics your system actually exposes and compare across equivalent load windows.

### 7.2. Write Operations to Test

Do not benchmark `INSERT` alone. A new index can affect different write patterns differently:

- Inserting new rows.
- Updating unindexed columns.
- Updating index key columns.
- Updating `INCLUDE` columns or columns stored in the index.
- Single-row `DELETE`s.
- Large-range `DELETE`/`UPDATE` operations.
- `UPSERT`s or operations checking unique constraints.
- Batch inserts and multi-row transactions.

If an index has a filter predicate, rows can enter or leave the index when state columns change. That still constitutes maintenance overhead that must be measured.

### 7.3. Index Count and Index Width

Each additional index can increase:

- Database and backup sizes.
- Pages competing for buffer cache space.
- CPU and I/O on writes.
- WAL / transaction log volume.
- Build and maintenance duration.
- Likelihood of page splits and contention.

A wide composite or covering index can expand footprint substantially. Measure before/after sizes and watch cache hits, evictions, and I/O—never look solely at the target query.

### 7.4. Indexes and Updates That Do Not Modify Key Columns

Some DBMSs can skip updating an index when neither its key columns nor its included columns change; exact behavior depends on the engine. PostgreSQL supports HOT updates under certain conditions, yet a new index on a frequently updated column can reduce HOT eligibility for affected rows. SQL Server, MySQL/InnoDB, and other engines have their own maintenance mechanics.

Therefore, when measuring `UPDATE`s, simulate modifications to the exact columns the application actually updates. A benchmark updating only an unrelated column can severely underestimate the true cost of a new index.

### 7.5. Page Splits and Contention

Indexes with monotonically increasing keys can concentrate inserts at the trailing edge; random keys spread write locations across pages while increasing random accesses and page splits. Some DBMSs expose wait events, page-split counters, or index statistics for diagnosis. Examine concurrency, key layout, and actual wait statistics before drawing conclusions.

## 8. Benchmarking Mixed Read-Write Workloads

### 8.1. Why Isolated Benchmarks Are Insufficient

A `SELECT`-only benchmark answers whether the index helps one read query. An `INSERT`-only benchmark reveals write cost for one pattern. Yet production runs multiple streams concurrently: reading history, placing orders, updating inventory, and executing background tasks.

Under concurrent execution, threads share CPU, RAM, buffer cache, storage bandwidth, connection pools, and locks. A new index can lower read I/O while increasing write I/O; these two effects interact. Only a mixed workload reveals the net result.

### 8.2. Defining the Read/Write Ratio

Start by measuring actual statement or transaction ratios. For example, a test workload might comprise:

- 70% read transactions.
- 20% insert transactions.
- 10% update transactions.

These percentages are illustrative only. Use production ratios or a load profile validated by the business. Beyond ratios, preserve realistic transaction sizes and operation distributions.

### 8.3. Simulating Concurrency

Run benchmarks across multiple concurrency levels—such as 1, 8, 16, 32, and 64 clients if test hardware permits. The goal is to find where throughput saturates and observe how p95/p99 latency climbs.

Do not simply ramp up clients and report peak throughput. Observe:

- Separate read and write throughput.
- Aggregate transaction throughput.
- Transaction p95/p99 latency.
- CPU utilization and run queue depth.
- Storage latency, IOPS, throughput, and queue depth.
- Connection pool waits.
- Lock waits, deadlocks, and retries.
- Buffer cache pressure and temporary I/O.

If raising concurrency yields virtually flat throughput while latency spikes sharply, the system may have hit saturation.

### 8.4. Bursts and Run Duration

If production experiences peak hours or batch jobs, simulate bursts rather than running purely steady-state load. Run long enough for caches and background maintenance to reach steady state. A 30-second test can miss checkpoints, vacuum, purge, log flushes, or other background tasks.

Never run heavy benchmarks against production without an approved plan. Use staging with comparable data and resources, or rate-limited replay tools with strict impact controls.

### 8.5. Measuring by Group and System-Wide

Break down benchmark results by category:

| Group | Primary Metrics |
|---|---|
| Read queries | p50/p95/p99, rows read, buffer reads |
| Inserts | rows/sec, latency, log bytes |
| Updates | latency, lock waits, index maintenance |
| Deletes/batches | completion time, log volume, lock duration |
| Mixed transactions | transactions/sec, p95/p99, errors/retries |
| Full DBMS | CPU, RAM, I/O, cache, connections |

Separating groups shows which workloads gain and which pay a cost. With only aggregate throughput, big read gains can mask serious write regressions.

## 9. End-to-End Example: Index for Order History

Suppose an API fetches the 50 most recent `PAID` orders for a tenant:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

A proposed index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

Covering columns may be added depending on the DBMS and measurement results. Before accepting, design the verification test as follows.

### 9.1. Read Query Baseline

Run the query for small, medium, and very large tenants. Record estimated/actual rows, plans, buffer reads, sorts, latency, and rows returned. Capture both warm-cache runs and runs at representative concurrency.

### 9.2. Verifying Actual Plans After Indexing

After creating the index and updating statistics per standard procedure, re-run with the same parameters. Verify that the optimizer uses the index, cuts rows scanned, eliminates the sort, and reduces table lookups.

If the plan still performs a full table scan, check predicates, statistics, selectivity, and optimizer cost estimates. Do not force index usage just to see the index name appear in the plan.

### 9.3. Measuring Writes on the Same Table

Alongside the read workload, simulate writes:

~~~sql
INSERT INTO orders
    (order_id, tenant_id, status, created_at, total)
VALUES
    (990001, 42, 'PENDING', CURRENT_TIMESTAMP, 125.00);

UPDATE orders
SET status = 'PAID'
WHERE order_id = 990001;

DELETE FROM orders
WHERE order_id = 990001;
~~~

This illustrates the operations, not a complete benchmark script. A real benchmark needs varied keys, proper transactions, and safe cleanup of test data. Because `status` is in the index, updating `status` may have to modify index entries. Measure timing, log bytes, I/O, throughput, and lock waits.

### 9.4. Running the Mixed Workload

Run the history read API concurrently with order-creation and status-update transactions. Compare before and after:

- Does read p95/p99 drop?
- Does insert/update throughput drop?
- Does commit latency rise?
- Do CPU and storage queues change?
- Do lock waits and deadlocks increase?
- Do other queries on `orders` suffer plan regressions?

Accept the index only if read gains substantially outweigh write costs and system-wide SLAs continue to be met.

## 10. Ensuring Correctness and Fairness in Tests

### 10.1. Results Must Remain Identical

An index must never alter logical query results. Compare row counts, values, duplicates, `NULL`s, and row order when `ORDER BY` is specified. Pay special attention to edge cases such as tenants with zero orders, `NULL` statuses, tied timestamps, and range boundary values.

### 10.2. Comparing Under Identical Conditions

Before and after runs must use:

- The exact same snapshot or dataset.
- The exact same parameters and parameter distributions.
- The same concurrency level and read/write ratio.
- The same cache state, or separate measurements for each cache state.
- The same warm-up and measurement durations.
- The same resource configuration and background activity.
- The same DBMS and driver versions.

If multiple factors change simultaneously, you cannot isolate how much benefit came from the index.

### 10.3. Repeating Runs and Using Percentiles

Execute multiple iterations, exclude warm-up periods if outside the measurement scope, and compare p50/p95/p99. A single unusually fast run proves nothing. Record run-to-run variance as well.

If the system uses a connection pool, keep an equivalent pool configuration. Opening a fresh connection per query in a benchmark when production uses pooling yields unrepresentative results.

### 10.4. Avoiding Warm-Cache-Only Benchmarks

Repeating queries on a tiny subset keeps the working set entirely in RAM. A new index may look blazingly fast without reflecting broad access distributions. Use realistic parameter and key distributions, including less-frequently accessed data regions.

## 11. Post-Deployment Index Monitoring

An index that helps initially can fall out of use as workloads evolve. Monitor:

- Number of index scans or seeks.
- Tuples/rows read via the index.
- Index size and growth rate.
- Write counts and maintenance overhead.
- Buffer hits/reads and cache residency where available.
- Page splits, fragmentation, or bloat per DBMS mechanics.
- Query plans and latency of related fingerprints.
- Impact on replicas, backups, and replication lag.

Index usage counters can reset on restarts or manual resets. An index unused over a short observation window is not automatically redundant; the query might run monthly or seasonally. Use a sufficiently long observation window and check scheduled jobs.

## 12. Safe Deployment and Rollback Plans

### 12.1. Building Indexes Safely

Building an index on a large table can consume heavy I/O, CPU, temporary storage, and impact concurrency. Some DBMSs support online or concurrent index builds with specific caveats. PostgreSQL offers `CREATE INDEX CONCURRENTLY`, which has operational constraints and can leave an invalid index if interrupted. SQL Server and MySQL provide online/in-place DDL options depending on version, engine, and change type.

Before deploying, verify:

- Estimated build time and extra disk space required.
- Whether DDL locks the table or blocks writes.
- Whether concurrent/online mode is supported for the specific index type.
- Impact on replication and backups.
- How to detect failed builds or invalid indexes.
- Procedures to cancel, retry, or clean up failed indexes.
- Deployment window and abort criteria.

Never assume `ONLINE` or `CONCURRENTLY` shares identical semantics across DBMSs.

### 12.2. Defining Acceptance Criteria Upfront

Example criteria for an API-serving index:

- Target query p95 drops by at least the agreed threshold.
- p99 does not degrade significantly for large tenants.
- Insert/update throughput does not drop beyond the allowed budget.
- Commit latency and lock waits remain within SLOs.
- CPU and storage queues do not approach saturation.
- SQL output correctness remains intact.
- Other critical query fingerprints experience no plan regressions.

Specific thresholds must come from service requirements and baselines, not a single universal percentage across all systems.

### 12.3. Monitoring After Production Traffic Goes Live

Post-deployment, observe both off-peak and peak hours. Compare matching time windows or matching business cycles. Track target query latency alongside write throughput, replication lag, cache health, and errors.

### 12.4. Rollback

If the index degrades the system, you may need to drop it or adjust the design. Before dropping, check which queries now rely on the index, whether any uniqueness/constraint depends on it, and what locks or duration the DBMS requires. Dropping an index is also a DDL operation that needs planning.

Never drop an index over a single poor benchmark run. Verify whether the issue stems from the index itself or from cache state, statistics, parameters, concurrency, or environment differences before rolling back.

## 13. Interpreting Results and Making Decisions

The table below illustrates how to interpret common outcomes:

| Outcome After Index Creation | Possible Interpretation | Next Action |
|---|---|---|
| Query latency drops, reads drop, writes nearly unchanged | Index enables an efficient access path at low cost | Confirm on mixed workload and monitor |
| Query latency drops, but write throughput drops sharply | Index introduces substantial write amplification | Consider narrower index, partial index, or dropping it |
| Plan uses index, yet latency does not improve | Heavy table lookups, low selectivity, or high cache/I/O/wait overhead | Inspect actual rows, loops, buffers, and waits |
| Estimated rows diverge sharply from actual rows | Statistics or skew are poorly represented | Check/refresh statistics and test parameters |
| Reads speed up, yet transaction p99 worsens | Writes, locks, or shared resources are impacted | Analyze transactions, locks, and mixed load |
| Index is not selected | Unfavorable cost, predicate mismatch, or stale stats | Inspect query pattern and plan; do not force mechanically |
| Buffer reads drop, yet storage I/O stays flat | Data was already cached or cached at another layer | Cross-check OS/storage metrics and cache state |
| Index size grows large with low usage | Index may be overly wide or misaligned with workload | Observe across full cycle and re-evaluate design |

No single signal determines the conclusion. Correlate plans, query metrics, system metrics, and transaction behavior over the same measurement window.

## 14. Common Mistakes When Verifying Indexes

**Checking only whether the index appears in the plan.** A plan using an index can still perform thousands of lookups or read many pages. Check actual rows, loops, buffers, and latency.

**Measuring only SELECTs.** Indexes raise write overhead. Mixed load reveals true net benefit.

**Using small, uniform datasets.** Results fail to reflect production skew, working set, or cardinality.

**Comparing warm cache against cold cache.** Cache discrepancies distort conclusions.

**Looking only at average latency.** Means hide p95/p99 spikes and tail-latency parameter groups.

**Increasing concurrency without measuring throughput.** Latency rising at saturation can be mistaken for a poor index.

**Ignoring write amplification.** Log bytes, I/O, page splits, and index maintenance can degrade system-wide performance.

**Resetting statistics right before taking a baseline without saving a snapshot.** Losing historical data hinders comparison and investigation.

**Accepting results from a single run.** Caching, checkpoints, background jobs, and concurrent load introduce variance.

**Lacking a rollback plan.** A new index can trigger regressions when workloads shift or traffic exceeds forecasts.

## 15. New Index Verification Checklist

- [ ] Identified target query fingerprints and business workloads to improve.
- [ ] Saved baseline plans, latency, rows, buffers, CPU, and I/O.
- [ ] Prepared data and parameters with representative distributions.
- [ ] Controlled cache state and warm-up duration.
- [ ] Captured actual execution plans after creating the index.
- [ ] Compared estimated rows against actual rows and loops.
- [ ] Verified index conditions, table lookups, sorts, and partition pruning.
- [ ] Measured p50/p95/p99 and throughput for read queries.
- [ ] Measured `INSERT`, `UPDATE`, `DELETE`, log bytes, and commit latency.
- [ ] Executed concurrent read/write workloads across multiple concurrency levels.
- [ ] Checked CPU, memory, I/O, lock waits, deadlocks, and connection pools.
- [ ] Verified identical logical query results before and after.
- [ ] Evaluated impact on other query fingerprints.
- [ ] Defined acceptance criteria and a rollback plan.
- [ ] Established post-deployment monitoring.

## Conclusion

Verifying a new index must combine actual execution plans with mixed read and write workload measurements. Actual plans show how the DBMS used the index, how many rows were processed, and whether table lookups, sorts, or spills occurred. Read benchmarks verify whether target queries sped up; write benchmarks quantify index maintenance cost; mixed workloads reveal the net gain when concurrent transactions share system resources.

An index should be accepted only when SQL results remain preserved, critical queries improve across representative parameters, write costs stay within budget, and system-wide objectives hold. Preserve baselines, compare under equivalent conditions, measure percentiles and throughput, and keep monitoring post-deployment. That is how you turn a new index into an evidence-backed performance improvement.
