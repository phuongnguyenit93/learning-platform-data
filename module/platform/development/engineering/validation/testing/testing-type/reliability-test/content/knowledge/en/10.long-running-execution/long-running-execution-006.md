# Checking Gradually Increasing Latency or Error Rates Over Time

A service may pass a short load test yet degrade after hours of operation. p95 latency may creep upward, timeout rates may edge up across measurement windows, queues may accumulate, connection pools may grow increasingly busy, or memory may increase after each processing cycle. These shifts are hard to spot when viewing only a single metric snapshot or evaluating averages across the entire run.

Long-running tests (soak tests or endurance tests) uncover cumulative problems and time-based degradation trends. The focus is on observing a representative workload long enough, recording metrics over consistent windows, separating genuine trends from random variance, and identifying root causes before the system breaches SLOs.

This lesson belongs to the **Long-Running Execution** chapter of the **reliability testing** module. Its goal is to design tests capable of detecting gradually rising latency or error rates, identify signals to track, analyze trends, and preserve evidence for reproduction and remediation.

## 1. Why Must Trends Over Time Be Tested?

A cumulative defect may not cause immediate failure. Initially the service responds well, yet every request or cycle leaves behind a small amount of unreleased resources. After some time, remaining resources are no longer sufficient to sustain performance.

Examples include:

- **Memory leaks:** memory climbs gradually after each request or batch; upon reaching a threshold, garbage collection drags or the process is OOM-killed.
- **Connection leaks:** connections are not returned to the pool; active connections rise steadily until requests wait or time out.
- **Queue accumulation:** message arrival rate exceeds processing rate over long intervals; backlogs and message age climb even without instantaneous overload.
- **Retry accumulation:** slow dependencies trigger repeated retries; internal traffic rises, driving up latency and error rates.
- **Cache growth or churn:** caches grow in size, evictions happen more frequently, or hit ratios steadily drop as the working set shifts.
- **Storage degradation:** growing logs, temporary files, test data, or indexes bring disks near capacity and slow down I/O.
- **Database contention:** long transactions, lingering locks, or occupied connection pools increase wait times as data grows.
- **Resource fragmentation:** fragmented heaps, memory, or storage increase allocation and processing overhead.
- **Credential or session lifecycles:** periodically expiring tokens, sessions, certificates, or leases trigger errors after a set duration.
- **Clock, scheduler, or background tasks:** overlapping periodic jobs create recurring load surges.

A short test can end before these conditions accumulate enough to surface. Test duration must therefore be chosen from operational cycles and failure mechanisms to detect, not merely convenient run lengths.

## 2. Distinguishing Gradual Drift from Spikes, Step Changes, and Cycles

Before concluding a time-based regression, identify the shape of the data.

| Fluctuation type | Symptoms | Example causes | How to investigate |
|---|---|---|---|
| Gradual trend | Metric climbs or drops steadily across multiple windows | Leaks, backlog, cache churn, pool exhaustion | Analyze slope and correlate with resources |
| Spike | Sharp short-term jump followed by return | Batch jobs, traffic bursts, GC pauses, dependency hiccups | Cross-check events and metrics within the spike window |
| Step change | Metric shifts to a new level and stays there | Deployments, config, quota, or topology changes | Locate change events near the transition time |
| Periodic pattern | Cyclic rises and falls | Cron jobs, backups, token refreshes, batch schedules | Compare across cycles and job schedules |
| Load-driven change | Metric rises alongside arrival rate or concurrency | Real demand increase | Normalize by load and compare identical profiles |
| Noise | Directionless fluctuations | Sampling, traffic mix, low sample counts | Widen windows or sample size; use robust statistics |

Not every upward latency trend is a cumulative bug. If arrival rates increase over time or the operation mix shifts toward heavier write transactions, latency can rise because the workload changed. Record incoming load and request composition to distinguish causes.

A notable red flag is **metrics degrading while input load remains steady**. For instance, arrival rate and operation mix stay virtually constant while p95, queue age, and connection wait climb steadily. This signals the need to investigate resource leaks, backlogs, caches, or dependencies.

## 3. Designing a Long-Running Workload

A soak test must simulate meaningful activity long enough for cumulative issues to emerge.

### 3.1. Choosing a Representative Load Profile

Workloads should reflect:

- Arrival rates or concurrency typical of production operations.
- Read/write ratios and key business journeys.
- Payload sizes and data distributions.
- Call frequencies to databases, caches, queues, and external dependencies.
- Retry behaviors of clients and workers.
- Session durations, think times, and background operations.
- Periodic tasks scheduled to run during the test window.

Do not hammer only one lightweight endpoint if the goal is evaluating an entire user journey. For instance, an order flow may involve product reads, inventory checks, order creation, database writes, message emission, and status updates. Each step exerts different pressure on the system.

### 3.2. Keeping Load Controlled and Steady

A long-running test typically comprises these phases:

1. **Warm-up:** bring caches, connection pools, and background components to representative operating state.
2. **Baseline window:** record metrics once workload stabilizes before starting the main measurement window.
3. **Sustained execution:** sustain the workload per the defined profile.
4. **Observation checkpoints:** inspect trends and status at fixed intervals.
5. **Recovery/ramp-down:** reduce load in a controlled manner and observe whether backlogs and resources return to normal levels.
6. **Final reconciliation:** reconcile transactions, messages, data, and remaining resources.

Warm-up and baseline should not be folded into the main measurement window if their state differs from steady state. Record timestamps for every phase to analyze accurately.

### 3.3. Choosing Test Duration

Duration depends on the failure mechanism:

- Memory leaks may require hours or multiple processing cycles to stand out.
- Queue accumulation can surface quickly if consumption lags arrival.
- Session/token expiration must span at least one relevant expiration cycle.
- Batch or backup interactions must cover scheduled job execution times.
- Cache growth needs enough time for working sets to shift and evictions to occur.
- Database growth or index degradation may require larger datasets and longer runs.

There is no rule that every soak test must run for 24 or 72 hours. Base duration on hypotheses, operational cycles, and expected accumulation rates. When cycles are unknown, pilot runs and operational data help estimate an initial duration.

## 4. Defining Metrics and Measurement Windows

To detect trends, measurements must share consistent definitions. Every metric needs a name, unit, scope, source, and aggregation method.

### 4.1. Latency

Track at least:

- p50: median latency.
- p95: threshold at or below which 95% of requests complete.
- p99: reveals the distribution tail and very slow requests.
- Timeout rate and dependency wait times.
- Latency by endpoint, tenant, or critical journey.

Do not store only average latency. Averages can hide a cluster of very slow requests. Windowed histograms or percentile data track distribution tails far better.

Maintain consistent latency definitions across windows: client end-to-end, ingress, service processing, or dependency duration. Never compare client-side p95 with internal p95 as though they measure the same thing.

### 4.2. Error Rates

Error rate needs a clear denominator:

\[
Error\ Rate = \frac{Failed\ Requests}{Eligible\ Requests}\times 100\%
\]

Teams must define which requests count as `Eligible Requests`. For example, invalid client requests may be separated out, while dependency timeouts or server errors fall within reliability scope. Never alter the denominator between windows, as that creates artificial trends.

Categorize errors:

- Server errors and application exceptions.
- Timeouts and deadline exceeded errors.
- Dependency errors.
- Rate limiting or load shedding.
- Client cancellations.
- Data validation or invariant violations.
- Retry exhaustion and dead-letter events.

An aggregate error rate can mask a rising error category. For instance, HTTP 5xx rates may stay flat while dependency timeouts climb, or requests succeed while unreconciled pending transactions grow.

### 4.3. Resource and Queue Signals

| Category | Suggested metrics | Signs of accumulation |
|---|---|---|
| Memory | Heap, RSS, allocation rate, GC pauses | Baseline memory climbs across cycles; GC lengthens |
| CPU | Utilization, throttling, run queue | CPU rises without throughput gains |
| Connections | Active/idle, wait time, pool exhaustion | Active connections grow, idle drops, waits rise |
| Threads/workers | Active threads, queue wait, worker count | Threads stay held or workers fail to release |
| Queues | Depth, oldest message age, consumer lag | Backlogs and message ages grow continuously |
| Database | Lock wait, slow queries, connections, replication lag | Transactions wait longer or replicas fall further behind |
| Caches | Hit ratio, evictions, size, miss rate | Hit ratio drops or evictions rise |
| Storage | Disk usage, IOPS, latency, temp files | Usage grows and I/O slows down |
| Network | Retransmissions, packet loss, connection resets | Connection errors or retries rise over time |

Resource metrics help explain causes, while user-facing SLIs reveal actual impact. Correlate both layers using matching timestamps and Run IDs.

## 5. Building Comparable Time Series

A time series is a sequence of observations for the same metric over time. For soak tests, record metrics at fixed windows—such as every minute or every five minutes—depending on rates of change and required resolution.

Each data point should carry:

- UTC timestamp or timestamp with explicit offset.
- Run ID and experiment ID.
- Metric name, unit, and aggregation window.
- Service, endpoint, tenant, or failure domain.
- Corresponding load profile, arrival rate, and operation mix.
- Application version and configuration.
- Data source and quality status.

Example observation table:

| Time | Arrival rate | p95 latency | Error rate | Queue depth | Post-GC heap |
|---|---:|---:|---:|---:|---:|
| 00:10 | 500 RPS | 180 ms | 0.10% | 120 | 1.8 GiB |
| 00:30 | 500 RPS | 185 ms | 0.11% | 125 | 1.9 GiB |
| 00:50 | 502 RPS | 205 ms | 0.14% | 180 | 2.1 GiB |
| 01:10 | 498 RPS | 230 ms | 0.20% | 310 | 2.4 GiB |
| 01:30 | 501 RPS | 275 ms | 0.32% | 520 | 2.8 GiB |

This data is illustrative. Input load remains nearly constant while latency, error rate, queue depth, and heap climb. This combination suggests a cumulative issue needing investigation. From the table alone, a memory leak cannot yet be concluded; inspect post-GC heap, allocations, connections, traces, and background events.

## 6. Analyzing Trends Rather Than Isolated Points

A single elevated metric point does not prove a regression. Examine trends across multiple windows and assess whether the increase is operationally meaningful.

### 6.1. Comparing Windows

Divide the test into equal-length windows, such as 10 minutes:

- Baseline: stable window before measurement begins.
- Early: initial portion of sustained execution.
- Middle: middle phase.
- Late: final phase.

Compare median, p95, error rate, queue age, and resource metrics across windows. Keep load, operation mix, and environment conditions consistent. If metrics climb steadily across multiple windows, a cumulative trend is more likely than a single spike.

A simple calculation is relative change:

\[
Relative\ Change = \frac{Late-Baseline}{Baseline}\times100\%
\]

This formula works when baseline is positive and proportional comparison makes sense. For metrics with baselines near zero, use absolute differences or business thresholds rather than percentages that exaggerate tiny numbers.

### 6.2. Estimating Slope

Estimate trends using linear regression over timestamped points:

\[
y_t = \beta_0 + \beta_1t + \epsilon_t
\]

Where:
- \(y_t\) is the metric at time t.
- \(\beta_0\) is the estimated baseline level.
- \(\beta_1\) is the slope, i.e., rate of change per unit time.
- \(\epsilon_t\) is unexplained variation.

If the slope is positive for latency or error rate, the metric trends upward. However, slope is useful only when conditions are relatively stable and a linear model fits. Nonlinear trends, spikes, or periodic cycles can make linear regression misleading.

When data contains outliers, use per-window medians or robust estimators like Theil–Sen to estimate slopes less sensitive to anomalies. Specify the method and units used, such as milliseconds per hour or percentage points per hour.

### 6.3. Distinguishing Percent and Percentage Points

If an error rate increases from 0.1% to 0.2%, that is:
- An increase of 0.1 percentage points.
- A 100% relative increase.

These two expressions differ significantly. Reports must state explicitly whether describing absolute differences or relative changes to avoid exaggerating or downplaying impact.

## 7. Detecting Trends Using Statistical Methods

Complex models are not mandatory. Choose methods based on goals, noise levels, and data volume.

### 7.1. Moving Average and Moving Median

A moving average smooths short-term fluctuations by averaging over a sliding window. A moving median takes the middle value, making it less sensitive to isolated spikes.

For example, with p95 latency recorded per minute, a 10-minute moving median reveals the recent baseline level. Too short a window reacts to noise; too long a window slows detection. Choose window size based on required reaction speed and system cycles.

### 7.2. EWMA

Exponentially Weighted Moving Average (EWMA) assigns greater weight to recent observations:

\[
EWMA_t = \alpha x_t + (1-\alpha)EWMA_{t-1}
\]

Where \(0<\alpha\leq1\). Larger alpha reacts faster to new shifts yet is sensitive to noise; smaller alpha smooths more heavily yet detects drift slower. Tune alpha via pilot runs and validate against historical data.

### 7.3. CUSUM

Cumulative Sum (CUSUM) accumulates deviations from a reference level to catch small yet persistent shifts. This method is useful when individual points do not cross thresholds yet errors drift consistently in one direction.

CUSUM requires appropriate reference parameters and alert thresholds. Avoid taking defaults without checking false positive rates and detection delays on the service's actual data.

### 7.4. Threshold Combined with Duration

An intuitive operational rule alerts when a metric breaches a threshold across multiple consecutive windows. For example: p95 exceeds target for 5 consecutive 1-minute windows while error rate or queue age also worsens.

This cuts alerts from brief spikes. However, overly long windows delay detection. Balance detection speed, noise tolerance, and user impact.

Do not apply a single threshold across every workload. Baseline, peak, near-limit, and degraded/failover states may need distinct predefined thresholds.

## 8. Normalizing by Load and Controlling Confounders

Gradually rising latency may simply result from rising load. To isolate cumulative issues, compare windows with equivalent load and operation mix, or normalize by load.

Track concurrently:
- Arrival rate and concurrency.
- Completed throughput.
- Operation mix and payload size.
- Cache hit/miss ratio.
- Background jobs and batch schedules.
- Autoscaling events and replica counts.
- Versions, configuration, and dependency health.

If arrival rate climbs 20% and p95 climbs 15%, a leak cannot yet be concluded. If arrival rate stays flat yet p95 climbs 50% alongside rising queue age and connection waits, investigate further.

You can use a control group or run the same workload in a baseline environment for comparison. Without a control, record a pre-test baseline and log confounding events. Never change configuration mid-run without marking it; if diagnostic changes are needed, split into separate phases or runs.

## 9. Linking Latency and Error Rates to Cumulative Causes

Latency and error rates are often coupled. When requests wait longer, deadlines expire, clients retry, and error rates climb. Conversely, error rates can rise ahead of latency—for instance, when an exhausted connection pool causes fast rejections.

Common patterns include:

| Observation | Possible cause | Evidence to inspect |
|---|---|---|
| p95 rises, post-GC heap rises | Memory leak or growing working set | Heap trend, allocation profiles, object retention |
| p95 rises, active connections rise, idle drops | Connection leak or pool sizing | Pool metrics, connection lifecycles, stack traces |
| Error rate and queue age rise together | Slow consumer or congested downstream | Arrival/completion rates, consumer lag, dependency latency |
| Retries climb before error rate | Slow dependency, timeouts, or overly broad retry policies | Retry counts, traces, timeout budgets |
| p99 spikes periodically | GC, batch jobs, backups, or scheduled tasks | GC logs, scheduler events, disk/network metrics |
| Cache hits drop, DB latency rises | Cache churn, shifting working set, or invalidation | Hit ratio, evictions, query rates |
| Latency rises while CPU stays low | Lock waits, network, storage, or dependency waits | DB locks, network retransmissions, I/O wait, traces |
| Error rate rises without latency rise | Fast failure, rate limiting, or circuit breaker | Error classes, breaker state, rejected requests |

These are diagnostic hypotheses, not automatic conclusions. One cause can produce multiple symptoms, and one metric can rise from multiple distinct causes.

## 10. Designing Checkpoints and Stop Conditions

A long-running test needs periodic checkpoints to detect dangerous trends early.

Each checkpoint may record:
- SLIs and latency percentiles.
- Error rates by error category.
- Resource utilization and post-GC trends.
- Queue depth, oldest message age, and consumer lag.
- Connection/thread pool utilization.
- Dependency latency and retries.
- Data invariants and pending transaction counts.
- New events since the last checkpoint.

Stop conditions should be defined in advance. For example:

- Critical SLIs breach safety limits for a defined duration.
- Error rates exceed approved thresholds.
- Queue age or backlog continues climbing with no sign of stabilizing.
- Memory, disk, or connections approach limits that jeopardize environment safety.
- Data is duplicated, lost, or violates invariants.
- Faults or workloads escape tenant/environment boundaries.
- Monitoring loses observability or faults cannot be cleared.

Do not wait until a process crashes to stop. The objective is capturing evidence of trends safely, not destroying the environment to prove a limit.

## 11. Analysis Example: Gradually Rising Latency and Error Rates

Suppose a soak test holds arrival rate near 500 RPS with a stable operation mix. Across 20-minute windows, the team observes:

| Window | p95 latency | Error rate | Queue oldest age | Active DB connections |
|---|---:|---:|---:|---:|
| 0–20 min | 180 ms | 0.10% | 0.4 s | 45 |
| 20–40 min | 190 ms | 0.11% | 0.6 s | 52 |
| 40–60 min | 215 ms | 0.15% | 1.2 s | 61 |
| 60–80 min | 250 ms | 0.22% | 2.8 s | 72 |
| 80–100 min | 310 ms | 0.38% | 6.5 s | 86 |

Arrival rate and operation mix remain steady, while p95, error rate, queue age, and active connections all climb. This indicates cumulative degradation.

Investigation procedure:

1. Check whether completed throughput keeps pace with arrival rate.
2. Inspect connection pools: active, idle, wait times, timeouts, and returned connections.
3. Correlate traces to see whether requests wait on the database, locks, or dependencies.
4. Check whether transaction duration and query plans shift as data grows.
5. Check whether retries and timeouts amplify internal call counts.
6. Inspect post-GC heap, thread counts, and background jobs to rule out other causes.
7. Compare against a baseline run or control environment if available.

If connection waits rise and connections are not returned after requests complete, suspect a connection leak. If connections climb due to long transactions from lock contention, both root cause and fix differ. Aggregate metrics alone cannot distinguish these two cases.

## 12. Recording Results Per Run

Every soak test requires a Run ID, configuration, load details, and time-series metrics—not just start and end values.

A manifest may contain:

~~~yaml
experiment_id: REL-SOAK-TREND-006
run_id: REL-SOAK-TREND-006-R01
scenario: sustained-load-latency-drift
environment:
  application_version: "3.4.2"
  topology: "3 replicas across 3 hosts"
  dataset_version: "orders-seed-v5"
  load_profile: "normal-mix-500rps"
  arrival_rate_target_rps: 500
  operation_mix_version: "checkout-mix-v2"

schedule:
  warmup_minutes: 15
  baseline_minutes: 10
  sustained_minutes: 120
  checkpoint_interval_minutes: 10
  rampdown_minutes: 5

metrics:
  latency:
    - request_p50
    - request_p95
    - request_p99
  errors:
    - eligible_request_count
    - failed_request_count
    - error_rate
    - timeout_rate
  resources:
    - heap_after_gc
    - active_db_connections
    - connection_wait_time
    - cpu_utilization
  queues:
    - queue_depth
    - oldest_message_age
    - consumer_lag

trend_rules:
  p95_increase_percent: 30
  error_rate_absolute_limit_percent: 1.0
  consecutive_breaching_windows: 3
  require_load_stability: true

stop_conditions:
  - critical_slo_breach
  - data_invariant_violation
  - resource_safety_threshold
  - test_scope_escape

evidence:
  metrics_run_id: REL-SOAK-TREND-006-R01
  logs_run_id: REL-SOAK-TREND-006-R01
  traces_run_id: REL-SOAK-TREND-006-R01
  checkpoint_report: soak-checkpoints/R01
  reconciliation_report: reconciliation/R01

result:
  trend_detected: null
  suspected_cause: []
  hypothesis_status: pending-review
~~~

Threshold values in the template only illustrate structure. Projects must derive thresholds from SLOs, baselines, risk tolerance, and metric characteristics. Never adopt 30% or 1% as universal thresholds across services.

## 13. Result Analysis and Conclusions

Upon completion, answer in order:

1. **Was the workload valid?** Did arrival rate, concurrency, operation mix, and duration match the plan?
2. **Was the baseline stable?** Were there unexpected events or changes before the measurement window?
3. **Does a trend exist?** Did metrics climb across multiple windows, or were there only spikes/step changes?
4. **What is the user impact?** Did SLIs, latencies, errors, or business journeys degrade?
5. **Which root cause is supported by evidence?** Are resource metrics, traces, logs, events, and data consistent?
6. **After ramp-down, did the system recover?** Did queues, memory, connections, caches, and SLIs return to stable bands?
7. **What limitations remain?** Did the test cover enough cycles, data, load, and dependencies?

Conclusions can be categorized as:

- **No sustained trend observed:** no persistent upward trend detected within tested scope and duration.
- **Trend detected:** a meaningful upward trend exists; identify root cause and impact.
- **Inconclusive:** workload, telemetry, or duration was insufficient to separate trends from noise.
- **Test invalid:** preconditions or load profile failed, so results cannot evaluate the hypothesis.

Do not conclude "no leak" merely because the final metric stayed under a hard limit. If heap rises steadily without hitting OOM during the test window, results still reveal a trend requiring investigation or longer runs.

## 14. Common Mistakes

- **Comparing only start and end metrics:** misses spikes, cycles, step changes, and when trends began.
- **Tracking only average latency:** distribution tails can degrade while averages remain nearly flat.
- **Failing to keep input load stable:** workload shifts get mistaken for time-based degradation.
- **Using error rates without a clear denominator:** shifting request volumes or filtering breaks comparability across windows.
- **Ignoring queue age:** queue depth can stay flat while older messages sit delayed.
- **Watching only CPU and memory:** bottlenecks may reside in locks, network, storage, connections, or dependencies.
- **Setting windows too short:** noise triggers false positives.
- **Setting windows too long:** trends are caught late and distinct phases blur together.
- **Removing outliers:** a severe degradation episode may be a critical failure mode.
- **Not monitoring after ramp-down:** lingering backlogs and retries can keep degrading the service.
- **Overgeneralizing from one run:** one test does not prove safety across all loads, datasets, or operational cycles.
- **Omitting Run ID and configuration:** renders results untraceable and irreproducible.

## 15. Trend-Checking Checklist for Long-Running Tests

- [ ] Hypothesis states which metrics may grow and the expected accumulation mechanism.
- [ ] Workload, operation mix, data, and duration are representative.
- [ ] Warm-up, baseline window, sustained execution, and ramp-down phases are defined.
- [ ] Arrival rate, concurrency, and completed throughput are recorded separately.
- [ ] Latency p50/p95/p99 are recorded over consistent windows.
- [ ] Error rate has a defined denominator, error breakdown, and minimum sample threshold.
- [ ] Queue depth, oldest message age, and consumer lag are monitored.
- [ ] Post-GC memory, connection pools, threads, databases, and storage are observed.
- [ ] Metrics are tagged with timestamps, Run ID, version, and topology.
- [ ] Trend analysis spans multiple windows rather than comparing just two points.
- [ ] Load, operation mix, deployments, and background jobs are controlled.
- [ ] Thresholds and stop conditions are defined upfront.
- [ ] Outliers are investigated and raw data is preserved.
- [ ] Backlogs, data, and recovery state are verified after ramp-down.
- [ ] Conclusions state scope, duration, limitations, and evidence clearly.

## 16. Key Takeaways

Testing for gradually increasing latency or error rates requires a steady workload, a duration matched to the accumulation mechanism, and metrics recorded across consistent windows. Distinguish gradual trends from spikes, step changes, cycles, and load-driven fluctuations; track latency percentiles, denominator-defined error rates, queue age, resources, and business signals.

When a trend is detected, use metrics, logs, traces, and system events to isolate the cause. After reducing load or clearing faults, continue verifying whether backlogs, connections, caches, data, and SLIs recover. Conclusions apply strictly to the workload, duration, and environment tested; when evidence is insufficient, state what remains unknown and what requires follow-up verification.
