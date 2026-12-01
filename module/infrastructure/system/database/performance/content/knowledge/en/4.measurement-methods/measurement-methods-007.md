# Distinguishing Correlation from Causation When Reading Performance Metrics

## Why Distinguish Correlation from Causation?

When a database system slows down, dashboards often show multiple metrics shifting together: CPU rises, active sessions rise, I/O rises, cache hits drop, connection queues grow longer, and p95 latency increases. These simultaneous movements are important clues, yet they do not prove which metric caused the slowdown.

**Correlation** describes two quantities varying in relation to each other within observed data. **Causation** describes how changing one factor produces a change in an outcome under defined conditions. Two metrics can correlate because a third factor drives both; one metric can be a consequence of the incident; or a relationship can appear merely due to how data is sampled and aggregated.

For example, CPU and query latency rise together during peak hours. Saturated CPU might be slowing queries down. Or rising traffic could be a common cause driving both CPU and latency up. Or a new query reading too many rows consumes CPU while lengthening response time. Looking at two chart lines alone is not enough to choose a conclusion.

In database performance optimization, mistaking correlation for causation can lead to wrong changes: enlarging the connection pool when the database is already overloaded, adding an index when the bottleneck is lock contention, increasing memory when a query is reading too much data, or tuning SQL when background load was actually what shifted the numbers. Sound methodology combines load measurement, query statistics, execution plans, transaction state, and post-change verification.

## Key Concepts to Understand

### Correlation Does Not Imply Causation

If two metrics generally rise and fall together, we can say they have a positive correlation. If one rises while the other falls, they may have a negative correlation. If no steady relationship appears, correlation may be weak or negligible.

Pearson's correlation coefficient, commonly denoted as r, ranges from -1 to 1. Values near 1 indicate a strong positive linear relationship; near -1 indicate a strong negative linear relationship; near 0 indicate no clear linear relationship. However, r does not prove causation, does not detect nonlinear relationships well, and can be skewed by outliers or temporal trends.

A simple example: connection count and latency can rise together. That does not mean connection count itself always causes slowness. Connection count may simply indicate that many concurrent requests are active. Increasing the connection limit while CPU, memory, or I/O is already saturated can allow more concurrent sessions to run and make latency worse.

### Common Causes and Confounders

A **confounder** is a factor related to both the factor under inspection and the outcome, making the observed relationship easy to misinterpret.

For example:

- Traffic increases, causing query count to rise.
- Query count rises, causing CPU usage to rise.
- Query count rising also causes latency to rise as the system nears processing capacity.

Here CPU and latency correlate, yet traffic and workload characteristics may be the common cause. CPU may still contribute to a bottleneck, but you must measure per-process CPU usage, wait times, queues, and query types before concluding.

Common confounders in databases include:

- Request traffic, concurrent transaction count, and read/write ratio.
- Data size, key distribution, data skew, and returned row count.
- Timing of reports, backups, vacuum, checkpoints, replication, or maintenance tasks.
- Changes in application version, SQL statements, schema, indexes, or configuration.
- Warm/cold cache state, statistics freshness, and execution plan changes.
- Differences across nodes, shards, tenants, geographic regions, or hardware types.
- Network incidents, shared storage contention, or dependent services.

Without recording these factors, comparing two time periods may no longer be fair.

### Reverse Causation and Mediating Relationships

A metric treated as a cause does not always precede the outcome. Sometimes high latency itself causes active sessions to climb because requests stay in-flight longer. In that case, high active session counts are partly a consequence of slow queries.

A mediating relationship occurs when factor A affects B, and B affects C. For instance, a query scanning many rows increases I/O; I/O builds queues; queues increase latency. Looking only at I/O and latency may miss the query and its execution plan as the starting point of the causal chain.

Distinguish between:

- **Root cause:** the initial change that shifts the system away from its normal state.
- **Mediating mechanism:** the pathway through which the cause affects the outcome.
- **Indicator metric:** a signal showing the system is experiencing an impact.
- **Consequence:** what happens after service quality has already degraded.

A single metric can play multiple roles depending on the question under analysis. For example, an I/O queue can act as a mediating mechanism between a multi-page scan query and latency; yet when analyzing application response time, the I/O queue is also an indicator metric of a storage bottleneck.

## Modeling Causal Pathways

Before querying more data or changing configuration, write down a hypothesis about the pathway that could lead to latency. A simple diagram helps the team see which factors are inputs, which are intermediates, and which outcome needs explaining.

Example when load increases:

~~~mermaid
flowchart TD
    A[Request traffic increases] --> B[Concurrent queries increase]
    B --> C[CPU and queues increase]
    B --> D[Lock contention increases]
    C --> E[Query latency increases]
    D --> E
    E --> F[Requests remain in-flight longer]
    F --> B
~~~

This diagram shows a possible feedback loop: rising load slows queries; slow queries keep sessions open longer; concurrent sessions keep climbing. The diagram is only an initial hypothesis, not proof. Time-series data, traces, query statistics, and experiments must confirm which arrows actually exert impact in the system under study.

You can start with concrete questions:

- What changed right before latency increased?
- Which metric rose first, and which rose afterward?
- Does that change directly affect the query execution path?
- Could a third factor explain both movements?
- If the suspected factor is reduced or removed, does latency improve under equivalent conditions?
- Did any other metric degrade after applying that measure?

You do not need to model the entire system. You only need a model small enough to measure and test.

## Analysis Workflow from Symptoms to Hypotheses

### 1. Define the Outcome to Explain

Start with a concrete measurement result, such as:

- Read query p95 rose from 40 ms to 180 ms.
- Percentage of operations completing within 100 ms dropped from 99.5% to 96%.
- Transaction commit time increased while error rate remained steady.
- API requests timed out even though server-side SQL execution time did not rise proportionately.

Clearly state scope, time window, operation group, node or partition, units, and data source. Avoid starting with a vague statement like "the database is slow."

Distinguish application-observed time from server-side execution time. A request may take 300 ms while SQL runs for only 40 ms; the remainder may sit in connection pool waits, network transit, lock waits, result transfer, or application processing. Measuring the wrong boundary yields a flawed root-cause hypothesis from the start.

### 2. Establish a Timeline

Place key milestones onto a single timeline:

- When latency began rising.
- When traffic or read/write ratio shifted.
- When application deployments, configuration changes, or schema changes occurred.
- When backups, reports, checkpoints, or background tasks ran.
- When query plans or statistics changed.
- When connection errors, lock waits, or storage latency increased.

Use the same time zone and check clock skew across the application, database server, and monitoring system. Choose resolution suited to the phenomenon: a 5-minute chart can hide a 20-second bottleneck; a 1-second chart may be too noisy to evaluate long trends.

One metric appearing before an outcome is a necessary condition for certain causal hypotheses, but insufficient to prove them. Data ingestion delays, clock skew, or unobserved causes may exist.

### 3. Compare Equivalent Time Periods

When comparing before and after, keep important conditions as identical as possible:

- Same time of day and day of week.
- Same query group or fingerprint.
- Nearly equivalent traffic, concurrency, and read/write ratio.
- Same node, hardware tier, and configuration.
- Same cache state or documented warm/cold cache differences.
- Same percentile, histogram, timeout, and denominator definitions.
- No significantly different background jobs.

If the workload shifted, segment by group before comparing. For example, overall system-wide p95 can increase because the share of long reporting queries increased, even though p95 for each individual query group stayed unchanged. Conversely, overall p95 can drop due to more short queries arriving, while an important transaction group actually slowed down.

This is a form of Simpson's paradox: trends in aggregated data can differ from trends inside individual groups. When aggregated metrics look surprising, break them down by workload, tenant, node, query type, and criticality.

### 4. Formulate Falsifiable Hypotheses

A useful hypothesis must predict observable signs and conditions under which the hypothesis is refuted.

Examples:

| Observation | Hypothesis to Test | Supporting or Refuting Evidence |
|---|---|---|
| p95 rises, CPU near 100% | CPU is the bottleneck | Sustained CPU saturation, rising runnable queue, high-CPU queries; if CPU is low and sessions mostly wait on locks, the hypothesis weakens |
| Latency rises alongside I/O latency | Storage is throttling load | I/O queue and read/write wait times rise on the same node; check for multi-page scan queries or background jobs |
| Active sessions rise | Concurrency increases contention | Lock waits, pool waits, or queues increase; if sessions rise with no waits and steady throughput, evidence is insufficient |
| Cache hits drop | Insufficient cache or working set shifted | Physical reads rise, memory pressure rises, hot data is evicted; rule out workload shifting to a different dataset |
| One fingerprint slows after deployment | SQL or plan change caused regression | Compare statements, parameters, plans, estimated vs. actual row counts before/after |

Avoid untestable hypotheses like "the database seems overloaded." Specify which metric must change, in which direction, and over which timeframe if the hypothesis is true.

### 5. Verify Across Multiple Data Sources

A single metric source usually reflects only part of the problem. Combine observation layers:

- **Application and traces:** pool wait time, SQL call duration, result retrieval time, timeouts, and retries.
- **Query statistics:** call count, total time, average time, rows read/returned, physical reads, and fingerprints.
- **Execution plans:** scans, joins, sorts, estimated rows, actual rows, and index usage.
- **Transactions and locks:** lock wait times, deadlocks, long transactions, blocking sessions, and blocking chains.
- **Resources:** CPU, memory, cache, IOPS, throughput, storage latency, and I/O queues.
- **Traffic:** QPS/TPS, concurrency, read/write ratio, transaction size, and parameter distributions.

If query statistics show a fingerprint has very high total time, that may be because each execution is slow or because it is called extremely often. Separate the two factors by inspecting call count and per-call duration. If the execution plan shows scanning many rows, cross-check actual row counts and filter predicates. If the query looks efficient yet real-world duration is high, inspect lock waits, I/O, and result transmission.

## Reading Commonly Misinterpreted Metric Pairs

### CPU and Query Latency

High CPU alongside high latency is a signal to investigate, not an automatic conclusion. Check:

- Is CPU saturated continuously or only spiking briefly?
- Are active sessions running on CPU or mostly waiting?
- Which queries contribute the most CPU time?
- Did rows processed increase due to a workload or plan change?
- Are background jobs, backups, compression, index builds, or maintenance running concurrently?
- Does throughput scale with CPU, or does CPU climb while throughput drops?

If CPU is high, throughput rises proportionally, and latency remains within targets, the system may simply be handling heavy load normally. If CPU climbs while throughput stalls and queues and latency surge, you may have hit a processing ceiling or encountered an abnormally resource-hungry query.

Low CPU does not rule out a bottleneck either. Sessions can be waiting on I/O, locks, network, or connections. A system at 20% CPU can still respond very slowly if all critical transactions are waiting on the same lock.

### I/O and Cache Hits

High I/O can be a direct cause slowing queries down, yet it can also be a consequence of queries scanning too much data. Examine I/O latency, queue depth, throughput, pages read, and operation types.

High cache hits do not mean there is no memory issue. Hit ratios may be computed over a specific access type or page range; a query can still read huge numbers of cached pages and consume substantial CPU. Nor does a falling hit ratio automatically mean insufficient memory: the workload may have shifted toward less-accessed data, or caches may have just begun warming up after a restart.

Combine cache hits with physical reads, working set, memory pressure, page evictions, I/O latency, and per-query statistics. Never increase memory solely because a cache hit chart dipped without identifying which data was evicted and how it impacted latency.

### Connections, Active Sessions, and Lock Waits

Connection count is the number of open connection channels; active sessions reflect sessions processing or waiting on work depending on the DBMS's definition. These two numbers are not synonymous.

If connections increase while most remain idle, the issue may lie in connection pooling or connection lifecycle management. If active sessions rise alongside lock waits and long transactions, inspect blocking chains, resource update ordering, and transaction scope. If enlarging the pool lets more statements run concurrently, it can amplify contention and drive latency higher.

Inspect connection-acquisition wait time separately from lock wait time. High pool wait with low lock wait may point to pool sizing or intentional concurrency limits. High lock wait calls for inspecting lock-holding transactions, blocking statements, and open transaction durations.

### Throughput and Latency

Throughput is the number of operations completed per unit time; latency is the time one operation takes to finish. The two quantities are often related, yet neither replaces the other.

At low load, raising concurrency can boost throughput while barely shifting latency. As resources near saturation, throughput can plateau while latency climbs rapidly due to queueing. If throughput drops while latency rises, look for failures, contention, or workload shifts. If throughput rises and latency rises slightly, compare against service targets and headroom before declaring a regression.

Never evaluate throughput in isolation. A system completing more queries by returning less data, skipping work, or increasing errors is not improving service quality.

## Verifying Causation

### Predict What Should Happen If the Hypothesis Is True

A causal hypothesis must generate concrete predictions. For example:

**Hypothesis:** the order list query is slow because its plan scans too many rows.

Predictions:

- That fingerprint has a high ratio of rows read to rows returned.
- The plan performs a broad scan or a sort over a large dataset.
- Execution time accounts for most of the call duration.
- An appropriate index or more selective query predicate will reduce the rows read.
- After the change, query duration and in-SLO operation rate improve under the same workload; write overhead and index size may increase.

If data shows query duration is mostly lock wait, adding an index may not solve the problem. A refuted prediction is valuable information that steers you toward another hypothesis.

### Controlled Experiments

Whenever possible, change one factor in a test environment or a controlled small cohort. Basic workflow:

1. Record the hypothesis, primary outcome metrics, and guardrail metrics.
2. Generate representative load with realistic data, parameter distributions, and concurrency.
3. Measure the baseline multiple times to observe natural variance.
4. Change one primary factor while holding other conditions steady.
5. Re-run the exact same workload and measurement method.
6. Compare primary results, secondary metrics, and impacts on other workload groups.
7. Repeat to verify stability; roll back if results worsen or pose risks.

For example, to test the impact of a new index, run the exact same query set before and after on equivalent data. Compare rows read, execution time, p95/p99, CPU, I/O, and write latency. An index can speed up reads while increasing `INSERT`/`UPDATE` overhead, storage space, and maintenance time. A test measuring only read queries will miss these impacts.

Do not change multiple parameters simultaneously if the goal is determining causation. If you simultaneously raise memory, enlarge the pool, and add an index, even if results improve, it is hard to tell which change produced the gain or which caused side effects.

### Control Groups and Canaries

If you cannot build a test environment identical to production, you can roll out changes via a canary or control group:

- Apply the change to a small subset of nodes, tenants, or traffic.
- Keep an equivalent group unchanged over the same time window.
- Compare before/after trends between the two groups.
- Verify that both groups share similar workloads and data characteristics.
- Expand gradually once primary metrics improve and guardrail metrics stay stable.

This approach reduces the effect of shared fluctuations such as system-wide traffic shifts. However, it is trustworthy only when the control group is truly comparable and free from spillover from the test group. In shared databases, a change for one tenant can affect CPU, cache, or I/O for another tenant; account for cross-group interference.

### Before-and-After Comparison Without a Control Group

In some cases, you can only observe a before/after change. In that situation:

- Choose windows long enough to cover load fluctuations.
- Compare identical times of day and workload types.
- Record deployments, background tasks, and data changes.
- Use multiple metrics to verify the expected mechanism.
- Repeat observations if possible.
- Phrase conclusions proportionally: "results are consistent with the hypothesis" rather than "conclusively proven."

If data exists for an unchanged group, you can apply difference-in-differences: compare the before/after change in the test group against the change over the same period in the control group. This method still assumes equivalent pre-intervention trends for both groups and no separate change affecting only one group.

### Using Statistical Models Within Their Limits

Regression can help control for factors such as QPS, write ratio, result size, hour of day, or node. However, a model controls only for variables that were measured and properly included. Omitted variables, nonlinear relationships, time-dependent data, or sampling bias can still yield wrong conclusions.

Lag correlation analysis can indicate how far in advance one variable tends to move before another. This is a hypothesis-generating tool, not causal proof: two variables may both respond to a third event, or the data may share a common cycle.

When analyzing time series, watch for long-term trends, seasonality, autocorrelation, and operational regime shifts. Two series trending upward together over time can exhibit high correlation despite having no direct connection. You can analyze deviations around a baseline or detrend appropriately, yet results still require validation via mechanism and experiment.

## Real-World Example: Latency Rising Alongside Active Sessions

A transaction service logs update operation p95 rising from 70 ms to 260 ms. At the same time, active sessions double. The team initially suspects the connection pool is too small and proposes raising the connection limit.

Before making changes, the team breaks down latency into components:

| Metric | Before Incident | During Incident |
|---|---:|---:|
| Update operation p95 | 70 ms | 260 ms |
| Active sessions | 80 | 165 |
| Pool wait p95 | 8 ms | 10 ms |
| Lock wait p95 | 2 ms | 145 ms |
| Average CPU | 55% | 61% |
| Write throughput | 1,200/s | 1,180/s |

Pool wait time rose only slightly, whereas lock wait surged sharply and throughput barely changed. This evidence weakens the "pool too small" hypothesis. The rise in active sessions may be a consequence of transactions being held open while waiting on locks.

The team inspects traces and discovers a batch update job holding locks on the same group of records for a long duration. An online update flow had to wait behind this job. After breaking the batch into smaller chunks and shortening transaction duration, the team re-runs the same load:

| Metric | During Incident | After Adjustment |
|---|---:|---:|
| Update operation p95 | 260 ms | 82 ms |
| Active sessions | 165 | 92 |
| Lock wait p95 | 145 ms | 7 ms |
| Write throughput | 1,180/s | 1,230/s |

The results align with lock contention being the primary cause. Still, the team continues monitoring other transactions, deadlocks, data consistency, and batch processing cost. This example shows active sessions correlated with latency, yet were not necessarily the setting that needed increasing.

## Another Example: I/O Rising After a Slow Query

A reporting query's execution time rises from 1 second to 8 seconds; simultaneously, read I/O and storage queues increase. There are at least two possible explanations:

- The query is reading more pages because its execution plan changed, driving I/O up and slowing the query.
- Another task is saturating the storage device, forcing the query to wait on I/O even though pages read stayed constant.

To distinguish them, the team compares query fingerprints, pages read, execution plans, per-session I/O wait times, and background tasks. If pages read by the query jumped alongside a plan change, the query hypothesis has stronger grounding. If pages read remained steady while per-read latency and device queues spiked across many queries simultaneously, investigate shared storage load.

The team can test running the report on a replica or during a window without background tasks while keeping parameters and plan steady if possible. Moving the report to a different time window may improve user experience, yet does not prove the query itself was optimized; resource costs and report completion requirements still need separate evaluation.

## Common Mistakes

- **Concluding from two charts rising together:** ignoring confounders such as traffic, workload mix, or background tasks.
- **Treating an earlier-appearing metric as the cause:** temporal order helps rule out some hypotheses, but cannot prove causation alone.
- **Tuning the most visible metric:** enlarging pools, CPU, or memory without identifying where time is actually spent.
- **Comparing aggregated data:** masking differences across queries, tenants, nodes, and read/write ratios.
- **Changing multiple variables at once:** making it impossible to determine which factor produced the outcome.
- **Measuring only the target metric:** overlooking write cost, index size, errors, deadlocks, or impacts on other workloads.
- **Ignoring measurement lag:** joining data from systems with clock skew or mismatched sampling windows.
- **Treating statistical correlation as proof:** a high coefficient or small p-value does not by itself prove a causal mechanism.
- **Not repeating measurements:** a single run can be skewed by caches, checkpoints, background load, or random noise.
- **Failing to state confidence level:** turning a plausible hypothesis into an absolute claim without control verification.

## Pre-Change Analysis Checklist

- [ ] Clearly defined the outcome metric, scope, units, and time window.
- [ ] Separated application-observed time from server-side SQL execution time.
- [ ] Recorded deployment events, configuration changes, and background tasks.
- [ ] Compared identical workloads, traffic rates, concurrency, and query groups.
- [ ] Checked for confounders, reverse causation, and co-occurring factors.
- [ ] Wrote a hypothesis with concrete predictions and refutation criteria.
- [ ] Cross-checked traces, query statistics, execution plans, locks, and resources.
- [ ] Tested one primary change under comparable conditions.
- [ ] Monitored both target metrics and guardrail metrics.
- [ ] Repeated measurements, documented limitations, and phrased conclusions proportionally to evidence.

## Presenting Technical Conclusions

A solid analysis report should clearly separate observations, hypotheses, evidence, and conclusions:

- **Observation:** what changed, within what scope and timeframe?
- **Hypothesis:** what mechanism might explain the shift?
- **Evidence:** which metrics support or weaken the hypothesis?
- **Verification:** what intervention or control comparison was performed?
- **Results:** which metrics changed, were they repeatable, and what were the side effects?
- **Limitations:** which factors went unmeasured or which assumptions remain untested?

Example well-grounded statement: "Within the same query group and equivalent load level, lock waits rose before update p95 increased. Traces identified online transactions waiting behind a batch update job. After splitting the batch smaller, both lock waits and p95 dropped across three representative load runs; results support lock contention as the primary cause in this scenario."

This phrasing tells readers what was observed, which mechanism was tested, and the boundaries of the conclusion. Where no experiment or control group exists yet, clearly state that it remains a hypothesis with supporting evidence requiring further verification.

Distinguishing correlation from causation is the cornerstone of responsible performance measurement. By connecting metrics to workloads, execution plans, transaction statistics, and resource mechanics, teams can target the right lever to adjust, avoid misguided tuning, and prove that changes genuinely improve service quality.
