# Evidence-Based Optimization Mindset and the Limits of Generic Rules of Thumb

Database performance optimization is the process of finding why a specific workload fails to meet its goals, testing an evidence-based change, and re-measuring to confirm the impact. A slow SQL statement, high CPU, or low cache hit ratio is only an initial symptom; each symptom can stem from many different root causes.

In the **DATABASE_PERFORMANCE** module, you practice optimization methods grounded in load measurement, execution plans, statistics, and data access mechanics. This methodology applies when designing indexes, improving SQL, identifying transaction contention, diagnosing I/O and memory bottlenecks, and verifying outcomes after tuning. The goal is not to make an isolated query appear faster in a single run, but to improve system behavior under real load while preserving data correctness and stability.

## 1. Start from Goals and Workload

Before changing indexes or rewriting SQL, define what the system needs to achieve. Common goals include:

- Latency: time to complete an operation, typically tracked via p50, p95, and p99.
- Throughput: number of queries or transactions completed per unit of time.
- Stability: error rates, timeouts, deadlocks, and latency jitter under rising load.
- Resource efficiency: CPU, memory, I/O, storage space, and connection usage.
- Correctness: query results, ordering, constraints, and consistency must remain intact.

No single metric represents overall performance. Average latency may drop while p99 surges; throughput may rise because the system accepts more queries while queues and timeouts also climb. Choose metrics that reflect user experience and operational objectives of the application.

Next, characterize the workload the system actually serves:

| Characteristic | Questions to Answer |
|---|---|
| Read/write ratio | What percentage of operations are SELECT, INSERT, UPDATE, or DELETE? |
| Query patterns | Which query groups run most often and which consume the most total time? |
| Data scale | How many rows does the table have, how fast does data grow, and how much space do indexes take? |
| Data distribution | Are values uniform or concentrated in specific tenants, statuses, or time ranges? |
| Concurrency | How many transactions are active concurrently? Are there sudden traffic spikes? |
| Temporal patterns | Which hours see peak load? Are weekdays different from weekends? |

A query that runs fast on a few thousand rows can become slow when the table grows to hundreds of millions of rows. An index helpful for read-heavy workloads can slow down writes if every transaction must update extra index structures. Therefore, evaluate changes in the context of specific data volumes, frequencies, and concurrency levels.

## 2. Establish a Baseline Before Optimizing

A baseline is the set of metrics describing current behavior over a defined time window and load profile. Without a baseline, you cannot distinguish genuine improvement from natural variance.

A useful baseline typically captures:

1. Timestamp and measurement window, environment, configuration version, and load level.
2. Throughput, p50, p95, p99, error rates, and timeouts.
3. Query groups by pattern or fingerprint, call counts, and total time consumed.
4. CPU, memory, disk read/write latency, and data read from buffer cache versus storage devices.
5. Lock wait time, long-running transactions, deadlocks, connection queues, and resource waits.
6. Execution plans of critical queries along with estimated and actual row counts if provided by the DBMS.

Separate query time inside the database from time the application spends waiting for connections, transferring data over the network, or processing results. If the application takes two seconds while the database executes the query in tens of milliseconds, adding an index will likely miss the actual bottleneck.

When choosing queries to investigate, do not look solely at the single slowest query. A query taking 500 ms run once a day may matter less than a 20 ms query run thousands of times per minute. Consider per-execution latency, frequency, cumulative time consumed, and impact on critical workflows.

Measure under representative conditions: realistic data size and distribution, diverse query parameters, comparable concurrency, and peak load windows. A single run with a warm cache cannot represent every scenario.

## 3. Turn Symptoms into Testable Hypotheses

A symptom is only useful when translated into a specific hypothesis. For example:

| Symptom | Hypothesis to Test | Relevant Evidence |
|---|---|---|
| A query's latency grows as the table grows | The query reads too many rows or lacks a suitable access path | Execution plan, rows read and returned, existing indexes |
| CPU spikes while I/O remains low | CPU may be spent on joins, sorts, expressions, or processing too many rows | Execution plan, per-step timing, CPU profile |
| Latency rises with concurrency | Lock contention, CPU saturation, or connection queuing may be occurring | Lock waits, wait events, connection count, queues, throughput |
| Disk reads rise and queries slow down | Working set exceeds memory, wide scans, or cache contention | Buffer reads, I/O latency, working set size, plan |
| Writes slow down after adding an index | Index maintenance cost may outweigh read gains | Write throughput, transaction duration, index size and update count |

A good hypothesis states the expected cause, affected queries or operations, metrics that should change if the hypothesis holds, and how to test it. For instance: "The query filtering by tenant, status, and timestamp reads too many rows due to lacking a suitable index; adding a properly ordered index will reduce rows read and p95 while keeping write throughput within bounds."

Test each hypothesis with data. Avoid changing multiple parameters, adding several indexes, and rewriting SQL in a single experiment. With multiple simultaneous changes, it becomes hard to tell which factor produced the gain or caused a regression.

## 4. Read the Execution Plan Instead of Guessing How a Query Runs

An execution plan reveals which data access methods the DBMS intends to use or actually used: table scan, index scan, key lookup, join, sort, aggregation, or temporary table creation. Operator names and output formats depend on the DBMS.

When reading a plan, inspect in order:

- **Access path:** is the DBMS scanning the whole table, scanning an index range, or performing a key lookup?
- **Row counts:** are estimated rows close to actual rows? Large skew can cause the optimizer to pick a poor plan.
- **Filtering:** are predicates applied directly during access, or only after reading many rows?
- **Joins:** does the join algorithm suit the sizes of both sides and input row counts?
- **Sorting and grouping:** is it sorting large datasets or spilling temporary data to disk?
- **Cost and timing:** estimates, loop counts, actual time, and I/O figures indicate which step warrants investigation.

Illustrative syntax example, which may differ across DBMSs:

~~~sql
EXPLAIN
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
ORDER BY created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

EXPLAIN typically shows the estimated plan. Some DBMSs support EXPLAIN ANALYZE or an equivalent option to execute the statement and record actual metrics. Read the documentation for your DBMS before running it: actual analysis modes execute the statement; for INSERT, UPDATE, or DELETE, this can modify data if uncontrolled. Run only on safe data and environments, or within an appropriate transaction mechanism for that DBMS.

Never conclude that a full table scan is always wrong. If a query needs most rows in a table, sequential scanning can be cheaper than scattered index lookups. Similarly, a hash join is not inherently worse than a nested loop; effectiveness depends on row counts, data distribution, memory, and concurrency.

## 5. Use Statistics to Understand Optimizer Decisions

The query optimizer relies on statistics to estimate matching row counts and plan costs. Statistics may include row counts, distinct value counts, histograms, most common values, and column correlations. Details and refresh commands vary by DBMS.

When actual rows diverge sharply from estimated rows, check:

- Have statistics grown stale after substantial data changes?
- Is data skewed, such as one status covering nearly the entire table while another status is rare?
- Are two filter columns correlated, invalidating independence assumptions?
- Are current query parameters representative of other executions?
- Does plan caching or parameter-sensitive optimization make one plan fit one parameter value poorly for another?

For example, a `status` column has three values, yet most rows have status `COMPLETED`. Looking only at distinct value count might mislead someone into thinking filtering by `status` is always selective. In practice, `status = COMPLETED` may return most of the table, whereas `status = PENDING` returns only a tiny fraction.

Updating statistics can help the optimizer estimate better, though it does not guarantee every query will speed up. After updating, compare plans and actual metrics across multiple representative parameter values. If the DBMS supports extended or expression statistics, apply them only when evidence shows specific correlations or distributions are skewing estimates.

## 6. Evaluate Indexes by Both Read Cost and Write Cost

Indexes add access paths to locate rows without scanning the entire table. However, each index requires storage space, buffer cache memory, and maintenance effort when data is inserted, updated, or deleted.

An index is worth considering when:

- Filter predicates consistently select a small fraction of data.
- Join queries need fast row lookups on join keys.
- Sort order or pagination can leverage index ordering.
- Queries repeat frequently enough for read gains to offset maintenance overhead.

When designing a multi-column index, base column order on query patterns. Columns tested with equality predicates can often precede columns used for range filters or sort order, though this is only a starting point for evaluation. Selectivity, query predicates, sort direction, index prefix usability, and DBMS-specific rules all matter.

For the example query above, a candidate index might be:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

This is a design hypothesis, not a formula for every table. Inspect before-and-after plans, rows read, index usage, added storage footprint, and impact on INSERT/UPDATE/DELETE. Some DBMSs support covering columns or partial/filtered indexes; syntax and benefits depend on the platform.

Commonly overlooked limitations:

- An index on a low-selectivity column may offer little value if queries still need most rows.
- Multiple overlapping indexes increase storage and write cost while complicating maintenance.
- An index may go unused if expressions or type casts on a column prevent predicates from matching that access path.
- A new index can compete for buffer cache space with other data and indexes.
- An index-based plan can be slower than a sequential scan under certain data distributions or load levels.

Do not add an index merely because a column appears in WHERE. Start from critical queries, inspect execution plans, determine rows read, and verify gains across both read and write workloads.

## 7. Improve SQL Based on How Data Is Accessed

Writing clear SQL clarifies intent and eases measurement and maintenance. However, shorter syntax does not necessarily run faster; many DBMSs transform equivalent expressions into the exact same plan.

Commonly useful investigation angles:

**Fetch only needed data.** Avoid selecting every column when the application needs only a few fields. This reduces network transfer, application memory, and sometimes enables covering-index usage. Still, do not mechanically strip columns if doing so yields negligible savings.

**Keep predicates index-friendly.** Wrapping a column in a function can prevent standard indexes from being used. For instance, instead of transforming a date column in the predicate, consider filtering by a time range:

~~~sql
-- Expression that may prevent using a standard index on created_at
WHERE DATE(created_at) = :target_date

-- Range predicate using precomputed boundary timestamps
WHERE created_at >= :day_start
  AND created_at < :next_day_start
~~~

The second form still needs verification against column data types, timezones, and application date semantics. If searching by expression is required, some DBMSs support expression indexes or computed columns.

**Avoid redundant reads from pagination.** Large OFFSET values can force the DBMS to walk through many rows before returning the target page. For large datasets with stable ordering, keyset pagination can be far more efficient. The continuation predicate must use matching sort keys and include a tie-breaker so ordering is unambiguous when multiple rows share values.

**Check for N+1 query loops.** If the application reads a list and then issues an extra query per item, total call count scales linearly with row count. Consider JOINs, batched queries, or prefetching, while checking result size, duplicated data, and memory consumption.

**Do not swap JOINs for subqueries or vice versa based on folklore.** Optimizers often rewrite equivalent SQL forms identically. Rewrite only when plans, metrics, or readability expose a concrete issue; afterward, verify semantic equivalence of results.

## 8. Identify Transaction and Lock Contention

When multiple transactions access shared data, wait time can exceed statement execution time. A query that looks very fast in isolation can still sit inside a slow transaction because it waits on locks.

Signals to monitor include rising lock wait times, long-open transactions, deadlocks, multiple operations updating the same row or row group, and latency spiking as concurrency increases.

Common causes:

- Transactions holding locks too long due to performing extra application work before committing.
- Multiple transactions updating the same hot record or shared counter.
- Inconsistent resource update ordering increasing deadlock risk.
- Read and write transactions using isolation levels or lock scopes misaligned with requirements.
- Wide scans holding locks or consuming resources longer than expected.

Remediation approaches to evaluate against data semantics:

- Keep transactions short and commit promptly after finishing protected work.
- Avoid waiting on user input or calling external services while holding an open transaction.
- Use consistent resource access ordering across code paths.
- Split large updates into batches when doing so does not break business-required atomicity.
- For conflict-prone updates, consider optimistic concurrency control and bounded retries.
- Design retry logic so operations are idempotent or protected against duplicate writes.

Never lower isolation levels or drop locks merely to cut wait time without evaluating risks of dirty reads, lost updates, inconsistent reads, or business-rule violations. Transaction performance must be balanced against correctness.

## 9. Distinguish I/O, Memory, and CPU Bottlenecks

Database performance is often constrained by multiple resources simultaneously. A single rising metric is insufficient to conclude that resource is the root cause.

**I/O and working set.** If data frequently accessed by the workload exceeds what fits in memory, the system may perform heavy disk reads. Inspect device latency, physical reads, random versus sequential patterns, wide scans, and cross-query contention. Reducing data read or improving access paths is usually more sustainable than blindly adding RAM without understanding the working set.

**Memory.** Memory serves data caches, plan caches, joins, sorts, and intermediate operators. Insufficient memory causes operators to spill to temporary storage; allocating too much per operator can push aggregate demand past limits under high concurrency. Observe spills, actual memory consumption, concurrency, and DBMS configuration before tuning.

**CPU.** High CPU can arise from excessive rows processed, costly expressions, joins, sorts, encryption, compression, or sheer volume of small queries. Pair CPU metrics with execution plans and query frequencies. Adding cores will not fix a query processing redundant data or a workflow serialized by contention.

**Cache hit ratio.** A high cache hit ratio does not prove queries are efficient: the system can still read millions of pages from cache just to return a few rows. Conversely, a low hit ratio is not always a problem if the workload mainly runs sequential scans or reads data once. Combine this ratio with page counts, physical I/O, latency, working set size, and execution plans.

**Connections and queues.** Too many concurrent connections increase memory usage, context switching, and contention. A connection pool bounds session count, yet setting the limit too low can create application-side queuing. Measure both connection wait time and internal database load before resizing the pool.

## 10. Why Generic Rules of Thumb Can Backfire

Optimization tips are usually distilled from a specific context. When data, DBMS, hardware, workload, or consistency requirements change, the conditions under which a tip helps also change.

| Common Rule of Thumb | When It May Help | Limits and Costs to Check |
|---|---|---|
| "Index every column in WHERE" | Selective filters with stable query patterns | Increases write cost and space; index may go unused or read too many rows |
| "Table scans are always slow" | Worth investigating when only a tiny subset of data is needed | Sequential scans can be cheaper when reading most of a table or contiguous data |
| "Always eliminate SELECT *" | Selecting fewer columns cuts data transfer and can enable covering indexes | Benefit depends on row width, row count, and actual application needs |
| "JOINs are always slower than multiple queries" | Batched queries can avoid N+1 round-trip explosions | JOINs can produce large result sets; separate queries add round-trip latency |
| "Adding memory speeds up every query" | Working set or intermediate ops are memory-starved | Per-operator memory multiplies by concurrency; bottleneck may be CPU, locks, or I/O |
| "Cache as much as possible" | Repeatedly read, rarely changing data with a clear invalidation strategy | Stale data, sync overhead, RAM pressure, and low hit rates can make caching backfire |
| "Lower isolation to eliminate lock waits" | Viable only if business logic permits weaker consistency | Risks dirty reads or lost updates; must evaluate transaction semantics |
| "Optimize the slowest query first" | That query sits on a critical path or causes timeouts | Rarely run queries may have lower overall impact than moderately slow, high-frequency queries |

The right way to use rules of thumb is as idea starters for forming hypotheses. Before applying one, answer: what condition makes the tip helpful, what evidence shows that condition exists here, what side costs may arise, and which metrics will confirm the outcome?

## 11. Example: Investigating an Order List Query

Suppose an API needs to fetch a tenant's 50 most recent orders filtered by status. When data was small, responses were fast; after table growth, p95 climbed and read I/O increased as well.

Illustrative query:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
ORDER BY created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

Investigation process:

1. **Scope the issue:** measure p50, p95, p99, and query frequency; select representative tenants and statuses, covering both common and rare cases.
2. **Capture the plan:** check whether the DBMS scans the table or an index, along with estimated rows, actual rows, loop counts, and sort steps.
3. **Check statistics:** determine whether statistics are up to date, whether status distribution is skewed, and whether row counts differ sharply across tenants.
4. **Form a hypothesis:** if the query reads many rows before taking 50 rows, a composite index on tenant, status, and timestamp may shrink the data read.
5. **Test one change:** create the candidate index in an appropriate environment, inspect the new plan, and re-measure with the same parameter set.
6. **Measure side effects:** check write duration and throughput on `orders`, index footprint, maintenance overhead, and other queries touching the same table.
7. **Decide:** keep the change when gains on critical workloads outweigh costs without breaching operational targets; otherwise revert to baseline and test another hypothesis.

If the new plan still scans many rows, re-examine selectivity, column order, statistics, and whether the query genuinely requires scanning that much data. If the query becomes faster yet writes slow down markedly, evaluate net read/write load instead of looking solely at API latency. If latency rises only when many transactions run concurrently, the root cause may be contention or resource saturation rather than a missing index.

## 12. Verify Changes Like an Experiment

An optimization is considered successful only when measured under fair comparison conditions without introducing significant regressions.

A verification workflow should include:

1. Record the baseline and hypothesis before making changes.
2. Change only one primary factor per test run, such as one index, one SQL rewrite, or one configuration setting.
3. Use the same dataset, representative parameters, concurrency level, and measurement window. Explicitly note warm- vs. cold-cache differences and timing.
4. Compare p50, p95, p99, throughput, errors, timeouts, CPU, memory, I/O, lock wait time, and write costs.
5. Verify correctness of results, constraints, ordering, and transaction behavior.
6. Observe long enough to catch impacts on background load, maintenance jobs, and related queries.
7. Save before/after execution plans and configurations so results are explainable and reproducible.

Use staged rollouts or small traffic percentages when the environment supports them. Predefine stop thresholds and rollback steps—such as p99 exceeding targets, rising error rates, sharp write-throughput drops, or newly emerging deadlocks. For indexes and configuration changes, know the rollback operation, execution duration, and load impact before broad rollout.

Never compare a cold-cache run against a warm-cache run and conclude a change improved performance. Measure multiple times, keep conditions identical, separate cache states if both matter, and examine percentiles rather than relying on averages. If workload fluctuates over time, compare periods with equivalent load profiles or run controlled experiments.

## 13. Checklist Before Starting an Optimization Task

- [ ] Performance targets and acceptable bounds are clearly defined.
- [ ] Representative workload, data, parameters, and concurrency levels are described.
- [ ] A baseline exists covering latency percentiles, throughput, errors, and resources.
- [ ] High-impact queries or operation groups have been identified.
- [ ] Execution plans, statistics, and runtime metrics have been inspected.
- [ ] Hypothesis clearly states cause, evidence, and expected metrics outcome.
- [ ] Benefits of index or SQL changes are weighed against write, memory, and storage costs.
- [ ] Lock contention, I/O, CPU, memory, and connection queues have been distinguished.
- [ ] Changes are verified under representative load and data outputs remain correct.
- [ ] Post-change metrics, stop thresholds, and a rollback plan are in place.

## 14. Principles to Remember

Database performance optimization is evidence-based work always tied to a specific workload. Measure first to locate the problem; read plans and statistics to see what the DBMS is doing; examine access paths, locks, and resources to find the root cause; test one hypothesis-driven change; and re-measure both gains and side costs.

No single index, SQL pattern, memory setting, or configuration tip is universally right for every system. A good choice must improve the defined target, preserve correctness, and remain stable under real-world load.
