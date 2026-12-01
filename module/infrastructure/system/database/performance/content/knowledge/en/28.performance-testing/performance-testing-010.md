# Writing Result Reports Covering Objectives, Conditions, Metrics, and Limitations

A database performance test only holds value when its results can be explained, compared, and reproduced. A figure like "query is 30% faster" is insufficient to decide whether a change should ship to production. Readers need to know which queries were measured, how load was generated, what scale and distribution the dataset had, under what conditions the system ran, how metrics were collected, and what limitations remain.

A performance test result report is a technical record documenting objectives, hypotheses, scope, environment, workload, measurement methodology, metrics, analysis, limitations, and recommendations. The report must help readers answer three questions: whether measurements represent the target workload, whether results are trustworthy enough for decision-making, and what actions should follow.

Within the scope of DATABASE_PERFORMANCE, reports must connect load metrics with execution plans, optimizer statistics, indexes, read/write paths, transaction contention, memory, I/O, and replication. The goal is to turn measured data into verifiable optimization decisions rather than merely pasting a latency table or dashboard screenshot.

## 1. The Role of a Performance Report

The report bridges testing and engineering decisions. It can be used to:

- Confirm that an SQL, index, schema, or configuration change improves the target workload.
- Compare two design alternatives under identical conditions.
- Identify current capacity limits and saturation points.
- Evaluate the impact of read/write load, transaction contention, I/O, and memory.
- Confirm the system meets agreed SLOs/SLAs.
- Document risks, applicability conditions, and follow-up measurements needed.
- Provide evidence for reviews, rollouts, capacity planning, or rollbacks.

A good report does not only showcase positive outcomes. Even when a test fails, results fluctuate, or a change yields no improvement, the report remains valuable when it clearly documents conditions, metrics, and probable causes.

### Distinguishing Measurements from Conclusions

**Measurements** are observed data: p95 latency, throughput, CPU, I/O waits, lock waits, error counts, transactions/second, or rows read.

**Conclusions** interpret measurements relative to objectives: the query achieved p95 under 100 ms at 250 requests/second; throughput stopped scaling as CPU neared saturation; or the new index reduced logical reads while increasing write latency.

**Recommendations** are actions grounded in conclusions: conditional rollout, batch-size adjustment, statistics refresh, predicate rewrite, concurrency reduction, or running a follow-up experiment.

Never present speculation as measured fact. When root cause is unconfirmed, state "root cause not yet confirmed" and specify the follow-up measurement required.

## 2. Defining Objectives and Test Questions

Before running benchmarks, state objectives as testable questions. Specific objectives make workload and metric selection straightforward.

Examples:

- After adding an index on `(tenant_id, created_at)`, does history-query p95 drop below 120 ms at 300 requests/second?
- When raising writers from 8 to 16, does write throughput climb while lock waits and p99 stay within SLO?
- Does changing batch size from 500 to 2,000 shorten ingestion time without pushing replica lag past 5 seconds?
- With a cold cache, can the database sustain p95 under 250 ms at 150 requests/second?
- After updating statistics, does the optimizer pick a better plan for the updated data distribution?

### Quantitative Targets

An objective should specify:

| Component | Example |
|---|---|
| Target | Query searching orders by tenant and date range |
| Load | 300 requests/second, 70% reads and 30% writes |
| Conditions | 20 million rows, warm cache, 16 concurrent clients |
| Primary metrics | p95 latency and successful throughput |
| Pass thresholds | p95 under 120 ms, errors under 0.1% |
| Constraints | CPU under 80%, replica lag under 5 seconds |

Thresholds must originate from SLOs, product requirements, or capacity targets. Never invent thresholds after seeing results just to make a test appear to pass.

### Hypothesis

A hypothesis describes the expected mechanism behind a change. For example:

"A composite index `(tenant_id, created_at)` will cut rows and pages read because the workload always filters tenant by equality and time by range. Logical reads and p95 are expected to drop; insert cost may rise slightly from maintaining an extra index."

A strong hypothesis states both expected gains and potential costs. That enables the report to evaluate trade-offs instead of hunting for a single improved metric.

## 3. Defining Scope and Measurement Target

Specify exactly what the test encompasses:

- A single SQL statement, a transaction, or a business API.
- A single table or a group of joined tables with foreign keys.
- A single database instance or a full primary/replica topology.
- Reads, writes, upserts, batches, reports, or a mixed workload.
- Application tier, connection pools, proxies, caches, and database.
- A single query fingerprint or a weighted full workload.

If measuring an API end-to-end, latency includes network, application processing, connection acquisition, proxy, and DB. If running SQL directly against the DB, latency does not represent full request latency. Reports must explicitly define measurement boundaries.

### Choosing a Representative Workload

Do not pick only easy queries or queries showing flattering numbers. Use query fingerprints, normalized logs, traces, or workload statistics to select operations dominating:

- Total request volume.
- Total DB time or CPU time.
- I/O and rows read.
- Transaction log generation.
- Lock waits or deadlocks.
- High-percentile latency.

An infrequent query consuming most of DB time can matter more than a frequent, cheap query. Document how the workload was selected so readers understand its representativeness.

### Mixed Workloads

If production executes multiple query types concurrently, a read-only SELECT benchmark can misjudge capacity. Reproduce realistic read/write mixes, transactions, batches, reports, and background jobs. When full reproduction is infeasible, state which groups were simulated and which were omitted.

## 4. Documenting Environmental Conditions

Benchmark results are comparable only when environmental conditions are thoroughly recorded and equivalent. Minimum details include:

| Category | Information to Record |
|---|---|
| DBMS | Product, version, edition, engine, and patch level |
| Infrastructure | CPU/vCPU, RAM, storage, IOPS/throughput, network |
| Topology | Primary, replicas, cluster, shards, proxies, and caches |
| OS/runtime | Operating system, kernel, or relevant runtime |
| DB configuration | Memory, connection limits, parallelism, durability, isolation |
| Pool/proxy | Pool size, timeouts, pooling mode, routing |
| Application | Driver, ORM, version, instance count, and workers |
| Schema | DDL, indexes, constraints, partitions, and triggers |
| Data | Row counts, sizes, distributions, and skew |
| Cache state | Cold, warm, hit ratio, or warming procedure |
| Background load | Backups, replication, vacuum, ETL, batches, and other tasks |
| Timing | Date/time, timezone, execution window, and system state |

Do not list only an instance type name. Two databases of the same product with different RAM, storage classes, durability settings, or replica counts can yield vastly different results.

### Recording Key Configuration Parameters

You do not need to dump every DB parameter into the main body, but record all settings capable of influencing measurements. For example:

- PostgreSQL: `shared_buffers`, `work_mem`, `effective_cache_size`, `max_connections`, `synchronous_commit`, `autovacuum`, and parallel worker settings.
- MySQL/InnoDB: `innodb_buffer_pool_size`, redo capacity, isolation level, flush policy, thread/concurrency, and binlog settings.
- SQL Server: `max server memory`, `MAXDOP`, cost threshold, recovery model, `tempdb`, and Query Store settings.
- Oracle: SGA/PGA, optimizer settings, parallelism, undo, and redo configuration.

Parameter names above are DBMS-specific examples. Reports must record actual values from the system under test and highlight any configuration changes between runs.

### Distinguishing Test Environments from Production

If benchmarks run on a smaller environment than production, record exact CPU/RAM/storage ratios, node counts, dataset scale, and workload scale. Never linearly extrapolate from a small single machine to claim large-cluster capacity without proving scaling behavior.

## 5. Describing Test Data

Data volume directly affects plans, caches, indexes, and I/O. Reports should document:

- Total row counts and table sizes.
- Index sizes and index counts.
- Value distributions of filter/join columns.
- NULL rates, duplicates, and skew.
- Ratio of hot data to cold data.
- Queried time ranges.
- Insert/update/delete rates and late-arriving data.
- Partitioning state and statistics state.

### Synthetic Data Can Introduce Bias

Uniformly random generated data may fail to mirror production. For example, tenants vary widely in size; a small set of customers drives most orders; recent statuses dominate; recent timestamps are queried far more often.

If test data is uniform while production is heavily skewed, the optimizer picks different plans and hot-key contention differs. Use anonymized production data or generate synthetic data matching real distributions, and document the generation method clearly.

### Statistics and Histograms

The optimizer relies on statistics to estimate row counts. Reports must note when statistics were updated, sampling rates, or histograms if they affect plans. When data changes substantially while statistics remain stale, results may reflect suboptimal plans caused by misestimation.

When comparing indexes or SQL, keep statistics and datasets equivalent across runs. If one run updates statistics and the other does not, treat that as a separate variable or re-run under uniform conditions.

## 6. Describing the Workload and Load Model

Workload descriptions must cover both operation types and how requests arrive at the system.

### Workload Components

| Attribute | What to Record |
|---|---|
| Operation shares | Reads, inserts, updates, deletes, upserts, reports |
| Transactions | Statements per transaction and commit boundaries |
| Arrival rate | Requests/transactions per second or user model |
| Concurrency | Concurrent clients, workers, threads, and connections |
| Think time | Pause interval between actions when simulating users |
| Payloads | Request sizes, returned row counts, and written row counts |
| Key distribution | Uniform, skewed, hot keys, or per-tenant |
| Parameter distribution | Common, rare, and boundary values |
| Duration | Warm-up, steady-state, and total runtime |
| Retries | Retry policies, timeouts, and backoff |

### Closed Workload vs. Open Workload

In a closed workload, a fixed number of clients send a new request only after the previous request completes. When the system slows down, arrival rate drops automatically because clients wait. This can mask overload.

In an open workload, requests fire at a pre-set arrival rate independent of previous completion times. This better simulates external incoming traffic, provided the generator can sustain the rate without becoming a bottleneck itself.

State clearly which model was used. If the load generator fails to sustain the planned arrival rate, results do not represent the target load.

### Read/Write Ratios

Example workload:

- 60% reading order details.
- 20% searching by tenant and time range.
- 10% updating statuses.
- 5% inserting events.
- 5% summary reporting.

Ratios must be measured per request or per transaction with the calculation method stated. Do not mix SQL statement shares with transaction shares when a transaction executes multiple statements.

### Key Distribution and Hot Keys

Write benchmarks must simulate both spread-out keys and hot keys. If production has multiple workers updating the same account, counter, or status, a uniform workload underestimates contention.

Document request shares hitting the top 1% and top 10% of keys, tenant counts, and key-selection logic. For sensitive data, save statistical distributions instead of real values.

## 7. Test Types and Purposes

Do not use a single load test to answer every question. Choose test types to match objectives:

| Test Type | Objective | Results to Record |
|---|---|---|
| Smoke | Verify workload and tools run cleanly | Config, connection, and data errors |
| Baseline | Record current performance | Latency, throughput, resources, and errors |
| Load | Measure at expected load | SLOs, stability, and headroom |
| Stress | Ramp load until degradation | Saturation point, error modes, and recovery |
| Spike | Apply sudden load surge | Burst absorption and stabilization time |
| Soak | Sustain load long-term | Leaks, bloat, memory growth, queues, and lag |
| Capacity | Find maximum load meeting SLOs | Maximum throughput and matching resources |
| Regression | Compare before/after a change | Deltas and run-to-run variance |
| Failover/recovery | Test node switchover and recovery | Outage window, errors, retries, and consistency |

### Baseline

A baseline is the pre-change reference measurement. Record the corresponding commit, schema, configuration, and dataset. If the baseline is old or came from a different environment, state comparison caveats explicitly.

### Load and Stress

Load tests verify targets at expected load. Stress tests exceed target load to understand degradation behavior. Never cite stress test outcomes to claim a load-test SLO passed.

### Soak

Soak tests uncover issues that surface only over time, such as long transactions, connection leaks, table/index bloat, memory pressure, replication backlogs, or maintenance jobs falling behind.

## 8. Designing a Reproducible Measurement Procedure

A comparison procedure must hold all non-experimental variables constant.

1. Lock objectives, workload, dataset, and pass thresholds before running.
2. Prepare schema, indexes, statistics, and data.
3. Verify load generator, network, and connection pools.
4. Capture baseline under defined conditions.
5. Execute warm-up using explicit rules.
6. Measure steady-state over a sufficiently long window.
7. Repeat multiple iterations if results exhibit variance.
8. Collect time-synchronized DB, OS, application, and generator metrics.
9. Archive execution plans and query fingerprints for key workloads.
10. Vary one primary factor at a time when establishing causal impact.
11. Re-run with identical data and workload.
12. Reconcile outputs, verify data integrity, and document limitations.

### Warm-Up and Steady-State

Warm-up lets buffer pools, plan caches, connection pools, and JIT/compiled paths reach normal operating state. Exclude warm-up from steady-state metrics when measuring steady state.

However, if production frequently sees cold starts or cache misses, run a dedicated cold-cache test. Never ignore cold starts merely because steady-state numbers look good.

Document clearly:

- Warm-up duration.
- Warm-up completion criteria.
- Whether caches were cleared between runs.
- Whether plan caches were preserved or reset.
- Which metrics verified buffer/cache state.

### Duration and Repetitions

An overly short run may lack samples for percentiles or miss checkpoints, autovacuum, purges, and replication cycles. An overly long run may experience shifting background loads.

Choose durations long enough to:

- Accumulate sufficient completed requests.
- Span relevant processing cycles.
- Observe steady-state and variance.
- Catch queues or memory creeping upward over time.

Repeating runs under identical conditions reveals variance. Reports should state repetition counts and medians/ranges or per-run distributions rather than cherry-picking the best run.

### Execution Ordering

When comparing A and B, running A once followed by B once can be skewed by warming caches, background load, or storage thermal/state shifts. Interleave runs (e.g., A-B-B-A) or repeat multiple iterations to reduce order bias, balanced against environment reset cost.

## 9. Selecting Appropriate Metrics

No single metric captures database performance. Reports must select and correlate metrics aligned with objectives.

### Latency

- p50: midpoint of the distribution.
- p90/p95: durations within which 90%/95% of requests complete.
- p99/p99.9: tail behavior where slow requests cause disproportionate impact.
- Mean: useful for average total cost yet sensitive to outliers.
- Max: flags isolated incidents but does not represent steady behavior.

Always specify units, sample counts, and measurement boundaries. Server-side SQL execution p95 differs from end-to-end API p95. Never compare percentiles gathered with different scopes or sampling rules.

### Throughput

Report requests/second, transactions/second, queries/second, or rows/second. Define units explicitly. One transaction may run multiple statements; one batch may write many rows. Do not label everything TPS without defining transaction boundaries.

Throughput must appear alongside latency and error rate. Raising throughput by letting requests queue indefinitely or failing fast with errors is not a valid gain.

### Errors and Timeouts

Record:

- Error counts and error rates.
- Timeouts across application, pool, proxy, or DB.
- Deadlocks, serialization failures, and lock timeouts.
- Constraint violations and data errors.
- Connection resets, failovers, and retries.
- Rejected or load-shed requests.

Separate expected test errors from system errors. Never strip failed requests from latency samples silently; measuring latency solely on succeeded requests creates artificially flattering numbers when the slowest requests time out.

### Concurrency and Queues

Record active clients, active connections, pool waits, request queue depth, open transactions, and connection hold durations. Concurrency is work currently in flight; arrival rate is incoming work speed. The two are related yet not interchangeable.

## 10. Database-Layer Metrics

To connect latency to root causes, gather DBMS metrics:

| Group | Example Metrics |
|---|---|
| Query | Calls, total time, mean time, rows, shared/local blocks |
| Plan | Scan types, join types, estimated/actual rows, sort/hash spills |
| CPU | DB CPU, host CPU, runnable queues |
| Memory | Buffer hits, cache evictions, work memory, memory grants |
| I/O | Read/write bytes, IOPS, latency, queue depth |
| Locks | Lock waits, blockers, deadlocks, transaction age |
| Logs | WAL/redo/undo/log bytes, flush latency, log reuse |
| Replication | Send/receive/apply lag, queues/backlogs |
| Maintenance | Vacuum/purge, checkpoints, statistics updates |
| Connections | Active/idle, pool waits, connect/auth times |

Metrics must share the same time window as the load test. If a dashboard averages 5-minute buckets while the test ran 60 seconds, brief spikes get smoothed away. Synchronize timestamps across load generator, application, proxy, DB, and host.

### CPU and I/O

High CPU can stem from high query volume, CPU-heavy plans, parse/plan overhead, sorts/hashes, or contention. High I/O can stem from large scans, cache misses, checkpoints, or log flushes. Raw CPU/I/O figures alone do not prove causality; link them to query fingerprints, execution plans, and timelines.

### Lock and Transaction Contention

Record waiting transactions, lock types, blockers, deadlocks, wait durations, and contended keys/tables. A workload with good average throughput yet high p99 due to a few hot keys can still breach SLOs.

### Memory and Spills

Record buffer/cache hits, memory grants, disk spills from sorts/hashes, temporary storage, and evictions. A plan may run fast when the dataset fits in RAM yet degrade sharply under memory pressure.

## 11. Tying Results to Execution Plans and Statistics

For SQL or index changes, reports must save before-and-after plans:

- Access paths: sequential/table scan, index seek/scan, bitmap, or partition scan.
- Join strategies: nested loop, hash join, merge join.
- Estimated rows and actual rows.
- Loop counts, rows removed by filters, and rows returned.
- Buffer reads/hits, physical reads, and I/O.
- Sort/hash memory and spills.
- Parallel workers or degree of parallelism.
- Partition pruning and predicate pushdown.

### Estimated Rows vs. Actual Rows

Large gaps between estimated and actual rows can push the optimizer into poor join orders or access paths. Reports should identify which node misestimated, the magnitude of error, and related statistics.

Example:

| Node | Estimated Rows | Actual Rows | Observation |
|---|---:|---:|---|
| Index scan | 100 | 95,000 | Underestimated by nearly 950x |
| Join output | 500 | 88,000 | Error propagates to parent nodes |
| Sort input | 600 | 87,500 | Risk of insufficient memory grant |

Numbers above are illustrative. Capture actual plan outputs and check how your DBMS reports actual rows, loops, and timings.

### Do Not Save Only Plan Screenshots

Store raw plans in text/JSON/XML format per DBMS, normalized SQL, parameter classes, and capture timestamps. Plans shift with parameters, statistics, schemas, caches, versions, and configs. A single plan screenshot does not prove every execution uses the same plan.

### EXPLAIN ANALYZE and Side Effects

Tools like `EXPLAIN ANALYZE` execute the statement to measure actual rows and timings. For SELECTs data risk is low, though it still consumes CPU/I/O. For DML, it mutates data or fires triggers. Execute only in safe environments or inside transactions with verified rollback behavior; never assume every side effect rolls back cleanly.

## 12. Data Analysis and Confidence

A report must explain variance rather than presenting a single number.

### Do Not Cherry-Pick the Best Run

If five benchmark runs yield p95s of 90, 94, 92, 140, and 97 ms, never report only 90 ms. The 140 ms run may reflect checkpoints, background load, or real variance. Report all runs, median, and range, and investigate outliers.

### Comparing Percentiles Properly

Percentiles do not add or average linearly like means. Never average batch-level p95 values as a substitute for overall p95 if reporting combined quantiles. Compute from raw samples or properly mergeable histograms.

When relying solely on histograms, state bucket widths and approximation error. If the tool applies coordinated-omission correction, state it explicitly because it alters how delayed requests during generator stalls are counted.

### Sample Size

Small sample counts make p99 unstable. For example, 100 samples contain roughly one sample in the 1% tail; p99 hinges on a single request. State sample counts and avoid over-interpreting tail percentiles when sample sizes are small.

### Confidence Intervals and Variance

When strict conclusions are required, report confidence intervals for throughput/latency or compare across multiple runs. Because latency distributions are skewed, bootstrapping raw samples or analyzing across runs often fits better than naive normal-distribution assumptions.

You do not need complex statistical formulas in every report, yet you must clearly state whether results stayed stable across runs and how confident the conclusion is.

### Outliers

Never discard outliers automatically. First investigate:

- Did a deploy, backup, checkpoint, or failover occur?
- Did the load generator hit a CPU/network bottleneck?
- Did the DB experience lock waits, plan flips, or cache misses?
- Was there a measurement bug, clock skew, or dropped telemetry?

If excluding a run, document explicit criteria and justification. If an outlier reflects plausible production behavior, keep it in conclusions or report it separately.

## 13. Identifying Saturation Points and Bottlenecks

As load increases, throughput usually climbs up to a band and then slows or plateaus while latency and queues grow. Saturation is the region where throughput stops scaling with incoming load and resources contend heavily.

Indicators:

- Throughput flattens while arrival rate keeps climbing.
- p95/p99 spike rapidly.
- Connection pool waits and active sessions climb.
- CPU nears saturation or runnable queues grow.
- I/O latency/queue depth climbs.
- Lock waits/deadlocks climb.
- Log flushes or replication apply become the bottleneck.
- Application/proxy queues grow steadily.

### Pinpointing the Bottleneck

Do not conclude "DB lacks CPU" merely because CPU is high. Inspect query fingerprints and plans; if CPU concentrates in one query doing massive scans or sorts, tuning the query may beat adding vCPUs.

If I/O latency is high while read bytes are modest, check storage queues or random I/O. If log writes/flushes rise with batch commits, examine transaction batching or the durability path.

If lock waits dominate, adding connections or CPU increases waiters without lifting throughput. Inspect hot keys, transaction durations, and resource access order.

### Separating DB Bottlenecks from Load Generator Bottlenecks

Load generators also have CPU, network, socket, and connection limits. If the generator cannot emit enough requests, measured throughput reflects generator limits rather than DB limits. Monitor generator CPU, event loops/thread pools, network throughput, dropped requests, and achieved arrival rate.

## 14. Before-and-After Comparisons

Comparisons should hold constant:

- DBMS version and configuration.
- Dataset and distributions.
- Workload, concurrency, and arrival rate.
- Warm-up/cache state.
- Duration and measurement windows.
- Background load and topology.
- Metric definitions and tool versions.

If any factor cannot remain identical, document it clearly and treat the comparison as conditional.

### Delta Table

| Metric | Baseline | Candidate | Change | Meets Threshold? |
|---|---:|---:|---:|---|
| p50 latency | 42 ms | 35 ms | -16.7% | Yes |
| p95 latency | 180 ms | 112 ms | -37.8% | Yes |
| p99 latency | 520 ms | 460 ms | -11.5% | Check SLO |
| Throughput | 240 TPS | 285 TPS | +18.8% | Yes |
| CPU | 62% | 74% | +12 percentage pts | Within limit |
| Logical reads/request | 18,000 | 5,200 | -71.1% | Yes |
| Write latency | 28 ms | 36 ms | +28.6% | Trade-off |

Values above are illustrative examples, not real measurements. When reporting percentage changes, state formulas and units clearly. For CPU, "+12 percentage points" differs from "+12% relative".

### Improving One Metric Can Degrade Another

A new index cuts read latency while raising write amplification, storage footprint, and backup time. Large batches lift rows/sec while inflating lock durations and replica lag. Parallel queries speed up one query while competing for CPU against other workloads.

Reports must document trade-offs and evaluate against overall SLOs rather than picking a single flattering metric.

## 15. Report Format and Structure

A review-friendly report leads with a concise summary before presenting detailed methodology and raw data.

### 15.1. General Information

- Test name and run ID.
- Date/time, operator, and reviewers.
- System/database and environment.
- Commit or application/schema version.
- Objectives and scope.
- Status: pass, fail, or inconclusive.

### 15.2. Executive Summary

Keep concise:

- Questions to answer.
- Key results and thresholds.
- Significant positive/negative impacts.
- Conclusions and recommendations.
- Most critical limitations.

Readers should grasp the decision even before opening the appendix.

### 15.3. Test Conditions

Describe topology, resources, configuration, schema, indexes, dataset, statistics, cache state, background load, workload, arrival model, concurrency, and durations.

### 15.4. Methodology

Record tools, versions, load generation method, metric collection, warm-up, steady-state, repetitions, run-exclusion rules, and percentile calculation methods.

### 15.5. Results

Present latency, throughput, error rates, concurrency, resource utilization, lock waits, I/O, memory, logs, replication, and plans. Use tables/charts with clear units, axes, time windows, and legends.

### 15.6. Analysis

Connect results to execution plans, statistics, query fingerprints, and resources. Explain what changed, what stayed unchanged, and which root causes were confirmed.

### 15.7. Limitations and Risks

State environmental differences, omitted workloads, synthetic data caveats, short durations, sample counts, cache states, background noise, missing metrics, or unverified assumptions.

### 15.8. Recommendations and Next Steps

Each recommendation should state:

- Concrete action.
- Supporting evidence.
- Expected impact.
- Risks/trade-offs.
- Deployment conditions.
- Post-deployment checks and rollback criteria.

### 15.9. Appendix

Attach raw results, query fingerprints, execution plans, configs, workload scripts, sanitized logs, dashboard snapshots, and commit IDs. Never include secrets, passwords, tokens, or personal data in reports.

## 16. Reusable Report Template

Use the following template for each benchmark run:

```markdown
# Performance Test Report: <name>

## Status
- Result: PASS / FAIL / INCONCLUSIVE
- Run ID:
- Timestamp:
- Operator:
- Commit/schema version:

## 1. Objectives
- Question:
- Hypothesis:
- SLO/pass thresholds:
- Scope:

## 2. Test Conditions
- DBMS/version:
- Infrastructure/topology:
- Relevant configuration:
- Schema/indexes:
- Dataset/distribution:
- Statistics:
- Cache state:
- Background load:

## 3. Workload
- Query/transaction mix:
- Arrival model/rate:
- Concurrency:
- Key/parameter distribution:
- Duration/warm-up:
- Retry/timeout:

## 4. Methodology
- Tool/version:
- Metric source:
- Latency boundaries:
- Repetitions:
- Percentile method:
- Run exclusion criteria:

## 5. Results
| Metric | Baseline | Candidate | Delta | Threshold |
|---|---:|---:|---:|---:|

## 6. Analysis
- Throughput/latency:
- Execution plans/statistics:
- CPU/memory/I/O:
- Locks/transactions:
- Logs/replication:
- Errors/retries:

## 7. Limitations
- Environmental differences:
- Unmodeled workloads:
- Missing samples/metrics:
- Unverified assumptions:

## 8. Conclusions and Recommendations
- Conclusion:
- Trade-offs:
- Actions:
- Rollout conditions:
- Rollback trigger:
- Follow-up measurements:

## Appendix
- Scripts/configs:
- Query fingerprints/plans:
- Raw results/dashboards:
- Commits and artifacts:
```

This template represents a minimum structure. For small experiments, sections can be condensed; for capacity tests or high-impact changes, preserve complete evidence and appendices.

## 17. Example: Evaluating a New Index for History Queries

An order management system runs queries filtered by tenant and time range:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC
LIMIT 100;
```

Hypothesis: a composite index `(tenant_id, created_at DESC)` reduces rows read. The test uses 30 million rows, 2,000 skewed tenants, 16 clients, 70% history reads, and 30% status updates. Baseline and candidate run on identical machine types, DBMS version, dataset snapshot, and warm-up.

### Illustrative Results

| Metric | Baseline | Candidate |
|---|---:|---:|
| p50 | 58 ms | 31 ms |
| p95 | 210 ms | 96 ms |
| p99 | 640 ms | 410 ms |
| Successful throughput | 220 TPS | 270 TPS |
| Logical reads/query | 24,000 | 3,800 |
| DB CPU | 68% | 72% |
| Insert/update p95 latency | 44 ms | 51 ms |
| Index storage | 0 | +8.5 GB |

The pre-change plan scanned many rows before filtering tenant/time. The post-change plan uses an index range scan and reads roughly the 100 needed rows. Logical reads drop sharply and read p95 improves. However, write latency increases and the index adds storage overhead.

### Conditional Conclusion

Within the tested workload and environment, the new index speeds up history queries and raises overall throughput. The candidate fits if this read workload is critical and write/storage costs remain within limits. Before broad rollout, verify:

- p99 under bursts and for the largest tenants.
- Peak-hour insert/update throughput.
- Backup, restore, and replication traffic while maintaining the index.
- Plans across parameters with differing selectivities.
- Storage headroom and index build time on production-scale data.

Never conclude "the index made the DB 50% faster" from a single query. The accurate conclusion is that measured queries and workloads improved on specific metrics with documented trade-offs.

## 18. Example: Testing Write Batching and Replica Lag

An import job writes 5 million rows. The team tests three batch sizes: 200, 1,000, and 5,000. Each run uses the same snapshot, worker count, and log/replication settings.

| Batch Size | Rows/s | Transaction p95 | Peak Replica Lag | Log Bytes |
|---:|---:|---:|---:|---:|
| 200 | 18,000 | 90 ms | 1.2 s | 4.1 GB |
| 1,000 | 27,000 | 310 ms | 4.8 s | 4.0 GB |
| 5,000 | 29,000 | 1,650 ms | 22 s | 4.2 GB |

Figures are illustrative. A batch size of 5,000 boosts throughput by only ~7.4% over 1,000 while transaction p95 and replica lag jump dramatically. If the replica lag SLO is under 5 seconds, batch 5,000 fails despite having the highest rows/s. Batch 1,000 may offer a more balanced choice after verifying online workloads and multi-run stability.

The report must explain why log bytes are nearly equal while lag differs: large batches produce log bursts and longer transactions, causing replicas to apply in big waves. Verify using log generation rates, apply queues, commit durations, and background load.

## 19. Result Limitations and Risks of Misinterpretation

Every test has limitations. Stating limitations does not weaken a report; it clarifies where conclusions apply.

### Environmental Differences

CPU, storage, network, RAM, topology, DBMS version, or durability differences from production alter plans and throughput. State differences explicitly and avoid extrapolating without evidence.

### Unrepresentative Datasets

Small datasets may fit completely in memory while production hits disk. Uniform distributions miss hot tenants. Datasets lacking updates/deletes omit index maintenance and vacuum/purge overhead.

### Cache State

A warm-cache test does not prove cold-cache behavior, and a cold-cache test does not represent steady state. Separate both results in the report if both matter.

### Incomplete Workloads

Omitting reports, batches, backups, replication, or background jobs produces overly optimistic benchmarks. Altered read/write ratios and concurrency shift contention patterns.

### Overly Short Durations

Short tests miss checkpoints, autovacuum, purges, log backups, cache eviction, and memory leaks. Never use them to conclude soak behavior.

### Load Generator Limits

If the generator fails to issue enough requests, measured throughput reflects generator limits rather than DB limits. Reports must include achieved arrival rates and generator metrics.

### Insufficient Percentile Samples

p99 over a few hundred samples carries high variance. Record sample counts and calculation methods; avoid strong claims about p99 when sample sizes are inadequate.

### Measurement Overhead

Tracing, query logging, execution plan capture, and metric polling add overhead. Reports should note instrumentation levels and run control checks when overhead is significant.

### Parameter-Dependent Plan Changes

One parameter value may pick a different plan from another. Testing a small tenant does not represent a large tenant. Cover critical selectivity classes and parameter skew.

### Avoid Linear Extrapolation

Doubling CPU does not guarantee double throughput. Locks, I/O, memory bandwidth, network, log flushes, and coordination become new ceilings. Base capacity projections on multi-load-point measurements and bottleneck modeling.

## 20. Evidence, Reproducibility, and Artifact Management

Reports should provide enough detail for another engineer to re-run or audit results:

- Unique run ID.
- Application commit and schema version.
- DBMS version and active configuration.
- Dataset snapshot or generation method.
- Workload scripts and parameter distributions.
- Tool/version and exact execution commands.
- Warm-up, duration, arrival rate, and concurrency.
- Raw latency samples or histograms.
- Query fingerprints and execution plans.
- Timestamped dashboard/metric exports.
- Sanitized error logs.
- Metric calculation/transformation scripts.

### Protecting Sensitive Data

Never store passwords, connection strings with secrets, access tokens, personal data, or raw business payloads unnecessarily. Use anonymized data, hashed keys, or aggregated statistics. Restrict artifact access proportionally to data sensitivity.

### Versioning Reports

If results are updated after changing conditions or fixing calculations, create a new version or maintain a changelog. Never silently alter raw data or delete failed runs. Link reports, run IDs, and commits for traceability.

## 21. Recommendations and Deployment Decisions

Recommendations must tie directly to evidence:

| Evidence | Likely Appropriate Recommendation |
|---|---|
| Large gap between estimated and actual rows | Check statistics, histograms, and column correlations |
| High logical reads with selective predicates | Evaluate indexes/access paths |
| Sort/hash spills | Inspect memory grants, cardinality, and ways to reduce intermediate rows |
| Lock waits on the same keys | Shorten transactions, reduce hot-key updates, or adjust write pattern |
| Log flushes dominate latency | Measure commit frequency, durability path, and batching |
| Replica lag climbs with batch size | Reduce batch size/concurrency or throttle ingestion rate |
| High pool waits while DB CPU stays low | Inspect pool/proxy limits, connection hold times, and routing |
| High CPU concentrated on specific query fingerprints | Tune SQL/plans before scaling hardware |
| p99 climbs while p50 stays steady | Investigate queues, locks, outliers, skew, and tail latency |

### Decision Classifications

- **PASS:** all mandatory thresholds met with no unacceptable trade-offs.
- **FAIL:** one or more mandatory thresholds missed.
- **INCONCLUSIVE:** test lacks data, conditions were non-equivalent, or unexplained variance prevents certainty.
- **PASS WITH CONDITIONS:** passed within tested scope, requiring deployment guards, load caps, or extra monitoring.

Never assign PASS if primary metrics pass while error rates, data correctness, or replica consistency violate mandatory criteria.

### Post-Deployment Plan

For production changes, define:

- Canary metrics to watch.
- Baselines and alert thresholds.
- Observation window duration.
- Phased traffic ramp percentages.
- Stop/rollback conditions.
- Plan and data-correctness verification checks.
- Decision owner.

Benchmark reports do not replace canary/production monitoring. Live traffic can carry distributions and behaviors absent from test environments.

## 22. Common Mistakes

- **Reporting a single latency number:** omits percentiles, throughput, error rates, and sample counts.
- **Omitting measurement boundaries:** confuses SQL execution latency with end-to-end API latency.
- **Reporting only the best run:** hides variance and outliers.
- **Omitting workload details:** readers cannot tell read/write ratios, concurrency, or key distributions.
- **Using tiny datasets:** buffer caches yield overly optimistic numbers.
- **Skipping warm-up or omitting cache state:** runs cannot be compared fairly.
- **Omitting DB configuration:** changes in memory, parallelism, or durability may be the true cause.
- **Checking only CPU:** misses locks, I/O, logs, memory spills, and pool waits.
- **Saving only execution plan screenshots:** lacks raw plans, parameter classes, or actual rows.
- **Running EXPLAIN ANALYZE on production DML without assessing side effects:** measurements can mutate live data.
- **Ignoring the load generator:** blames the DB when the generator was bottlenecked.
- **Silently excluding failed requests from latency:** makes results look cleaner than reality.
- **Averaging per-batch percentiles:** does not equal the true percentile of combined samples.
- **Claiming doubling resources doubles throughput:** ignores bottlenecks and non-linear scaling.
- **Making recommendations without evidence:** hard to review and verify post-deployment.
- **Omitting limitations:** causes results to be applied beyond tested boundaries.

## 23. Pre-Release Report Checklist

| Item | Verification Question |
|---|---|
| Objectives | Were questions, hypotheses, and pass thresholds locked beforehand? |
| Scope | Are targets and measurement boundaries explicit? |
| Environment | Are DBMS, infrastructure, configs, and topology recorded? |
| Data | Are scale, distribution, skew, and statistics documented? |
| Workload | Are mix, arrival model, concurrency, key distribution, and retries clear? |
| Methodology | Are warm-up, steady-state, duration, repetitions, and tools documented? |
| Metrics | Do latency percentiles, throughput, errors, and resources include units? |
| Plans | Are before/after plans, estimated/actual rows, and query fingerprints attached? |
| Bottlenecks | Is there evidence for CPU, I/O, locks, memory, logs, or replication? |
| Comparison | Were A/B conditions equivalent? |
| Statistics | Are sample counts, variance, and outlier handling transparent? |
| Limitations | Are environment gaps and unmodeled workloads stated? |
| Recommendations | Does every action cite evidence, trade-offs, and conditions? |
| Reproducibility | Are run IDs, commits, scripts, configs, and raw artifacts saved? |
| Security | Are artifacts free of secrets and unnecessary sensitive data? |
| Decision | Does PASS/FAIL/INCONCLUSIVE reflect every mandatory threshold? |

## 24. Decision-Making Principles

A performance test report must answer what objective was tested, under what conditions, using which workload and measurement method, what results emerged, and where applicability boundaries lie. Every figure needs units, sample counts, measurement boundaries, and data sources. Every conclusion must connect back to execution plans, statistics, CPU, memory, I/O, locks, logs, and replication whenever those factors affect the workload.

When comparing before and after, maintain equivalent conditions and report latency percentiles, throughput, error rates, and trade-offs together. When results fluctuate or evidence is incomplete, state explicitly that conclusions cannot yet be drawn and propose the next measurement. A reproducible report that is honest about limitations and anchors recommendations in data empowers database optimization teams to make safe, verifiable decisions and sustain SLO performance as load evolves.
