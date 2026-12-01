# Repeating Measurements, Observing Variance, and Identifying Noise

## 1. Why Is a Single Measurement Not Enough?

Database performance optimization is the process of testing a change, measuring the results, and deciding whether to keep that change. A single benchmark run may show a query running faster, yet that result is insufficient to prove the change improved the system. Query execution time is also influenced by cache state, concurrent load, background job schedules, storage state, the OS scheduler, and many other factors.

If you run the exact same scenario multiple times, the results are rarely identical. The difference between runs is called variance. Part of variance is natural system fluctuation; another part comes from noise such as checkpoints, maintenance tasks, other queries contending for resources, or flaws in metric collection.

Therefore, when evaluating a change to indexes, SQL statements, memory configuration, connection pools, or transactions, you must repeat measurements, record variance, and investigate the cause of anomalous runs. The goal is to determine whether an improvement is repeatable under equivalent conditions or merely appeared by chance in a single run.

## 2. Distinguishing Variance from Noise

**Variance** describes how much results change across runs or within a single run. For example, the same query completes in 48 ms, 51 ms, 49 ms, and 53 ms respectively. The values are not strictly identical, but they fluctuate around a relatively stable level.

**Measurement noise** is an external effect outside what is being investigated that skews or fluctuates the results. Noise can be random—such as another process suddenly consuming CPU—or systematic—such as every run of the new version executing after the cache is warm while the old version always ran on a cold cache.

These two concepts are related but not synonymous. Variance is what is observed in the data; noise is one group of causes that can create or amplify variance. Not every fluctuation is a measurement tool error, and a steady measurement can still be inaccurate if systematic bias exists.

In database performance measurement, distinguish at least three situations:

- **Natural fluctuation:** background load and execution scheduling vary slightly even when the environment is relatively well controlled.
- **Identifiable noise:** a run coincides with a checkpoint, backup, autovacuum, ETL job, another heavy query, or an unusual I/O event.
- **Experimental design bias:** run ordering, cache state, data, execution plans, or concurrency levels differ between two options.

Repeating measurements helps estimate variance, but does not automatically eliminate bias. If all runs are flawed in the same systematic way, more repetitions only make a wrong result appear more certain.

## 3. Sources of Variance in Database Systems

Before running tests, list the factors that can alter outcomes. This helps select which data to record and explain anomalous runs.

| Factor Group | Examples | Observable Impact |
|---|---|---|
| Workload | User count, read/write ratio, batch size, key access distribution | Throughput and latency shift with concurrency or contention levels |
| Cache and memory | Buffer pool, OS page cache, plan cache, recently read data | Subsequent runs may incur fewer disk reads or reuse compiled plans |
| Data state | Table size, fragmentation, statistics, hot/cold data | Execution plans, pages read, and total work change |
| Database background tasks | Checkpoints, vacuum, statistics analysis, backups, replication, log writes | CPU, I/O, locks, or write latency rise during certain intervals |
| Concurrency contention | Other transactions, row/table locks, latches, connection pool | Wait times rise even when the SQL statement itself has not changed |
| Infrastructure | Shared CPU, IOPS limits, storage queues, network, shared VM hosts | Execution times fluctuate across runs |
| Measurement tools | Unsuitable clocks, coarse sampling, synchronous logging, overloaded load generator | Missing metrics, poor resolution, or the tool itself adding load |

For example, a query reading many pages may run noticeably faster on the second run because the data is already in the buffer pool. That is a cache effect, not necessarily an improvement from an SQL change. If you want to evaluate a warm-cache state, warm the cache using an identical procedure for both options. If you want to evaluate cold access, use a repeatable cold-initialization procedure and document test environment limitations.

Similarly, if one option is measured while the server is idle and the other during a backup, that comparison fails to isolate the impact of the change. Record background tasks and server state during every run.

## 4. Designing Repeatable Measurements

A good test starts by clearly defining the question. For instance: "Does the new index reduce query duration for looking up orders by customer under a mixed read load?" A specific question defines the scenario, metrics, and conditions that must stay steady.

### 4.1. Fixing Scenarios and Data

Before each run, record:

- Application, database, and driver versions along with relevant configurations.
- Schema, indexes, statistics, data size, and test data generation method.
- Statement set, parameters, read/write ratio, batch size, and access distribution.
- Client count, connection count, concurrency level, and run duration.
- Cache conditions, warm-up state, transaction mode, and isolation level.
- Server, CPU, memory, storage type, I/O limits, and relevant background load.

Keep these factors identical across options except for the variable being tested. If you simultaneously alter the SQL statement, indexes, and pool configuration, results might improve, yet you will not know which factor made the difference.

### 4.2. Separating Warm-Up and Measurement Phases

The initial run may include connection initialization, class or driver loading, plan compilation, data page loading, and cache warming. If the goal is measuring steady-state performance, run warm-up first and then record only the defined measurement window. Never include warm-up time in one option's results while excluding it from the other's.

If the goal is evaluating cold start or cold data access, measure that scenario separately. Never use warm-cache results to represent a cold cache or vice versa. In some environments, not all cache layers can be cleared; in such cases, describe actual conditions and test limitations.

### 4.3. Repeating and Alternating Run Order

Run multiple independent iterations using the same scenario. There is no single iteration count suited to every test. You can start with an exploratory batch to estimate variance, then decide the number of repetitions based on desired precision, run cost, and the magnitude of improvement you want to detect. If results still fluctuate heavily, add more runs or control the source of variance before concluding.

When comparing options A and B, do not always run all of A first and then all of B. Servers can warm up, caches shift, or background load trend upward over time. Consider pairing and alternating order, such as A-B, B-A, A-B, B-A. This ensures each option is measured across adjacent time intervals and reduces environmental drift effects.

Whenever possible, use the same dataset and the same data generation seed. For stateful tests that mutate data, restore a snapshot or recreate an equivalent starting state before each run. If restoration is impossible, explicitly document how data state changed and consider an alternative test design.

### 4.4. Choosing Measurement Windows and Steady Load

Do not take the first few seconds while the system is still ramping up as representative of full steady-state load. Define warm-up duration, measurement duration, and stopping criteria upfront. For prolonged runs, split results into time slices to detect drift, checkpoints, or growing queues.

Also monitor both request arrival rate and completion rate. If the load generator fails to issue enough requests because it is overloaded itself, observed throughput no longer represents database capacity. If queues grow continuously, the system may not be in steady state; do not interpret a short window as sustainable performance.

## 5. Collecting Metrics at Run Level and Request Level

Each run should have an identifier linking configuration, logs, metrics, and occurring events. At a minimum, record:

| Metric Group | Metrics to Track |
|---|---|
| Work outcomes | Completed requests, throughput, errors, timeouts, and retries |
| Latency | Mean, median, p95, p99, and response time distribution |
| Concurrency and queues | Active running queries, open transactions, pool wait time, and queue depth |
| Resources | CPU, memory, I/O reads/writes, IOPS, storage throughput, device latency, and network |
| Database | Execution plans, page reads, cache hits, wait events, locks, and log write time |
| Test conditions | Run ID, timestamp, configuration, cache state, warm-up, background load, and event notes |

Retain raw per-run data. Reports showing only a single aggregate number mask slow bursts or abnormal runs. When possible, store fine-grained time series as well to correlate latency spikes with CPU, I/O, locks, checkpoints, or load-generator activity.

Do not confuse request sample count with independent run count. A single benchmark run may contain hundreds of thousands of requests, yet requests within the same window share cache state, background load, and queues; they are not necessarily hundreds of thousands of independent observations. When comparing two options, examine variance across independent runs while using request-level distributions to understand latency behavior within each run.

## 6. Measuring and Interpreting Variance

No single statistic fits every distribution. Choose summary statistics matching the shape of the data and the question being answered.

### 6.1. Mean, Median, and Standard Deviation

- **Mean** is useful when you want average duration or throughput across all work. It is sensitive to extreme runs.
- **Median** is the middle value after sorting. It is much less skewed by a few very slow runs.
- **Standard deviation** describes dispersion around the mean. A large standard deviation indicates wider variance, though it must be read alongside the unit and scale of the mean.
- **Interquartile range (IQR)** is the difference between the 75th and 25th percentiles, describing the spread of the middle half of the distribution.

The coefficient of variation (CV) expresses standard deviation relative to the mean:

\[
CV = \frac{s}{\bar{x}} \times 100\%
\]

Where \(s\) is the sample standard deviation and \(\bar{x}\) is the sample mean. CV is convenient for comparing relative spread across metrics with different means, though it should not be applied mechanically when the mean is near zero or the data follows an unusual distribution.

### 6.2. Example Comparing Two Options

Suppose you measure the average response time of the same query across five independent runs. The runs use identical data, load, and warm-up procedures:

| Run | Option A (ms) | Option B (ms) |
|---:|---:|---:|
| 1 | 100 | 92 |
| 2 | 102 | 94 |
| 3 | 98 | 91 |
| 4 | 101 | 93 |
| 5 | 99 | 90 |
| **Mean** | **100** | **92** |
| **Median** | **100** | **92** |

In this example, Option B has an 8 ms lower average duration, corresponding to an 8% reduction compared to A. The runs are also tightly clustered. This is a positive signal, though five runs are merely an illustrative example; to draw conclusions in a real project, examine observed variance, desired precision, and workload representativeness.

Suppose one run of A suddenly spikes to 150 ms due to a checkpoint. Do not silently delete that data point to make results look cleaner. Keep the data, inspect logs and time series, document the event, and decide according to pre-defined exclusion rules. If checkpoints are part of normal operation, their impact may be something you need to evaluate rather than useless data.

### 6.3. Percentiles and Latency Tails

The mean can hide a group of very slow requests. p95 is the threshold that roughly 95% of observations do not exceed; p99 describes an even slower tail. For user-facing systems, track p95/p99 alongside the mean to see whether a change improves both typical experience and slow requests.

Compute percentiles over the same request type, same window, and same sampling method. If different runs have markedly different loads or request counts, pooling all raw samples can let high-volume runs dominate the outcome. Report per-run percentiles first, then compare corresponding runs or clearly state how aggregation was performed.

### 6.4. Uncertainty and Meaningful Improvement

A difference smaller than run-to-run jitter may not provide enough evidence to claim a change produced an improvement. You can use confidence intervals for the mean or median, bootstrapping for appropriate statistics, or paired A/B difference analysis. The method should fit the distribution and experimental design.

When pairing, compute the difference between A and B within each temporally adjacent pair, then inspect the distribution of differences. This typically reduces the effect of shared environmental drift. If metrics exhibit temporal autocorrelation, do not treat consecutive requests as independent samples, which would produce overly narrow confidence intervals.

Distinguish **statistical significance** from **operational significance**. A tiny change may be statistically detectable with huge sample sizes yet not worthwhile enough to justify the cost of creating and maintaining an index. Conversely, lowering p99 or reducing timeouts can be highly valuable even if the mean barely moves. Define meaningful improvement thresholds for your system upfront and consider uncertainty before deciding.

## 7. Identifying and Handling Noisy Runs

When a run deviates markedly, investigate before discarding it. You can follow this process:

1. Cross-check the run ID, start/end timestamps, and actual configuration against the test plan.
2. Inspect time series to see whether latency rose throughout the entire run or only during a brief spike.
3. Cross-check CPU, memory, I/O, network, queues, locks, and wait events at that exact timestamp.
4. Check logs for background tasks such as checkpoints, backups, vacuum, statistics updates, replication, or batch jobs.
5. Check whether the load generator or monitoring tools were overloaded, dropped samples, or generated extra I/O.
6. Record the confirmed cause, confidence level, and handling rule; if no cause is found, retain the run in the dataset and report its impact.

Do not discard every value above an arbitrary threshold simply because it makes results look worse. Exclusion rules must be defined in advance, grounded in technical reasoning, and applied consistently to both options. If an operational event occurs routinely in real production, measure that event's impact in a dedicated scenario or within a representative test.

Another mistake is looking only at whole-run averages. For example, a query might be fast most of the time yet spike sharply whenever a checkpoint runs. Time-series charts and event logs reveal this pattern; a single average hides the problem.

## 8. Practical Workflow When Evaluating a Change

You can follow this workflow when evaluating a new index, an SQL rewrite, or a configuration adjustment:

1. **Formulate a hypothesis.** State which part the change is expected to impact, such as reducing pages read or lock wait time.
2. **Select primary and guardrail metrics.** For example, query duration and throughput as primary metrics; p99, errors, CPU, I/O, and write latency as guardrail metrics.
3. **Standardize the environment.** Fix data, scripts, configuration, and cache conditions; record uncontrollable differences.
4. **Run an exploratory trial.** Confirm the load generator works properly, the system enters steady state, and metrics are collected completely.
5. **Repeat with pairing or alternating order.** Run enough iterations to assess variance and avoid ordering bias from always running one option first.
6. **Keep raw data and tag events.** Assign IDs to each run and save logs, execution plans, and resource metrics.
7. **Analyze distributions and uncertainty.** Compare means, medians, spread, p95/p99, and paired differences; investigate anomalous runs.
8. **Evaluate overall impact.** Verify whether benefits are repeatable, meet operational thresholds, and avoid degrading other metrics.
9. **Repeat under representative conditions.** Validate results under mixed loads, peak hours, or realistic cache states before broad rollout.

For example, adding an index may speed up `SELECT` queries while slowing down `INSERT`/`UPDATE` operations and increasing storage usage. Therefore, benchmarks must include representative read and write queries. Measuring a lone `SELECT` statement may look favorable for that query while failing to assess the index's impact on the entire system.

A results report should state both conclusions and limitations: run counts, pairing scheme, cache state, load levels, statistics used, confirmed noise events, which runs were excluded under what rule, and untested conditions. Others need enough detail to reproduce the measurement.

## 9. Common Mistakes

- **Running only once:** results may coincide with a particular cache state or background load. Repeat runs and inspect spread.
- **Running A and then B over long periods:** load trends, temperature, caches, or background jobs can introduce ordering bias. Alternate order or pair runs.
- **Skipping warm-up on one option:** the two options are not measured under equal conditions. Define warm vs. cold cache targets upfront and apply consistently.
- **Deleting outliers without rules:** doing so can erase the exact incidents users experience. Keep raw data and investigate events before deciding.
- **Treating millions of requests as millions of independent runs:** requests within one run share state and exhibit autocorrelation. Analyze variance across independent runs as well.
- **Reporting only the mean:** latency tails and abnormal runs can be hidden. Include median, p95/p99, and dispersion.
- **Looking only at query duration:** a change may increase CPU, I/O, write time, or contention under mixed load. Track guardrail metrics.
- **Changing multiple factors at once:** makes it impossible to attribute causation to a specific change. Isolate variables or use proper experimental design.
- **Confusing stability with accuracy:** tightly clustered repeatable results can still be biased by wrong configuration or flawed measurement.
- **Picking arbitrary repetition counts:** too few runs miss variance; too many runs under the same flawed setup cannot fix bias. Choose counts based on variance and target effect size.

## 10. Self-Check Exercises

**Exercise 1.** A query is measured five times with results 40 ms, 42 ms, 41 ms, 39 ms, and 68 ms. Which metrics would you report, and what should you check before concluding?

*Hint:* Report mean, median, and dispersion; inspect logs and time series for the 68 ms run to check for checkpoints, background load, cache misses, locks, or load generator issues. Do not arbitrarily delete that data point.

**Exercise 2.** An engineering team always runs the old version first and then runs the new version. Why can this design create bias, and how should it be changed?

*Hint:* Server state can drift over time. Pairing temporally adjacent runs and alternating A-B/B-A order reduces the impact of environmental trends.

**Exercise 3.** A change reduces average duration by 3%, but p99 rises by 25% and timeouts increase. Should this be considered a performance improvement?

*Hint:* It cannot yet be concluded as an overall improvement. Examine operational targets, latency distributions, timeouts, mixed workloads, and root causes of the slow tail. A slightly better average does not compensate for severe degradation on slow requests if they impact users.

## 11. Key Takeaways for Performance Measurement

Reliable measurements require clear scenarios, equivalent conditions, multiple runs, and sufficient data to explain variance. Separate warm-up from the measurement window, record cache state and background load, alternate run order when comparing options, and retain raw per-run data.

During analysis, use the mean alongside the median and dispersion; track p95/p99 to understand latency tails; weigh uncertainty and operational impact before accepting a change. A result is trustworthy only when it is repeatable under representative conditions and does not trade away another critical metric that went unmeasured.

In database performance optimization, measurement is the basis for decisions on indexes, SQL, transactions, memory, and I/O. Repeating measurements and identifying noise helps distinguish the true effect of an adjustment from environmental fluctuations, enabling evidence-based, verifiable decisions.
