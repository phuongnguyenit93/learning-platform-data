# Measuring a Baseline Before Fault Injection for Comparison

## Objective

A test result alone only tells you what happened under one specific condition. To know how much fault injection or failover degraded the system, the team needs to know how the system behaved before the fault appeared. A baseline is a reference set of measurements collected under defined normal conditions, used for comparison against the fault phase and the recovery phase.

Without a reliable baseline, it is difficult to distinguish the impact of a fault from inherent variations in the workload, environment, or measurement pipeline. For example, p99 latency rising from 500 ms to 900 ms might be caused by a slow database, or it might stem from higher incoming load, a cold cache, or a batch job starting simultaneously. A baseline establishes the starting point and the conditions that must be kept equivalent.

This lesson belongs to the **Workloads and Baselines** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers how to scope a baseline, select metrics, standardize workloads, collect pre-fault data, assess variability, and use the results for comparison when testing dependency failures, overload, long-running stability, failover, and recovery against RTO/RPO.

## 1. What Is a Baseline and What Questions Does It Answer?

A baseline is a reference dataset measured when the system is in normal operating condition under a specified workload, configuration, dataset, and time window. A baseline is not a permanent fixed number; it is tied to the application version, environment, configuration, load characteristics, and measurement time.

A baseline helps answer:

- At what rate does the system complete requests, tasks, and journeys before a fault?
- Within what range do normal latency and throughput fall?
- How do CPU, memory, connection pools, queues, and replication lag normally fluctuate?
- Which metrics are already close to their limits even before injecting a fault?
- When a fault occurs, which metric changes first and by how much?
- After the fault is removed, did the system return to its baseline level or settle into a stable degraded state?
- Can a new run be compared with a previous one, or have conditions changed?

Distinguish baseline from SLO:

- **Baseline** describes observed behavior under specific measurement conditions.
- **SLI** is a metric measuring a service attribute according to an agreed definition.
- **SLO** is the target set for an SLI within a defined scope and window.

A baseline may meet or fail an SLO. If the system already exhibits a high error ratio before a fault, it should not be treated as a healthy reference state merely because the numbers are steady. Reports must explicitly note whether the baseline meets targets.

### A Baseline Is Not a Single Metric Snapshot

A snapshot at one point in time can miss fluctuations, load cycles, and rare errors. A baseline should consist of a sufficiently long series of observations to understand distributions and normal variance. For latency, histograms or data sufficient to compute percentiles are needed; for queues, depth, age, and enqueue/completion rates are needed; for data, state and reconcilable invariants are needed.

A useful baseline contains at minimum:

1. Objective and business scope.
2. Workload and input data.
3. Version, configuration, and topology.
4. Warm-up duration and measurement window.
5. SLIs and resource metrics.
6. Sample count and telemetry completeness.
7. Results, variance, and comparison limitations.

## 2. Defining Test Questions Before Choosing a Baseline

Do not collect every possible metric first and try to interpret them afterward. Start from the hypothesis and the type of fault to be tested.

For example:

- To test database fail-slow, the baseline needs query latency, connection pool wait, API latency, timeouts, throughput, and queue age.
- To test worker fail-stop, the baseline needs task completion rate, queue age, worker count, retries, dead-letter counts, and task states.
- To test database failover, the baseline needs replication lag, write rate, acknowledged transactions, read/write latency, and primary/replica states.
- To test overload, the baseline needs realistic workload, throughput, latency, saturation, and dependency headroom.
- To test long-running stability, the baseline needs trends for memory, connections, file descriptors, queues, log growth, and scheduled tasks.

Every measurement should tie back to a specific question. For example, CPU can help explain saturation, but it is insufficient to determine whether users are completing payments. If the goal is protecting the payment journey, business outcomes and transaction states must be measured alongside infrastructure metrics.

### Writing a Comparative Hypothesis

A good hypothesis states the condition and expected signals:

> When controlled latency is added to the database, p99 latency of the order-creation API will increase, connection pool wait may rise, and task completion rate may drop; after the fault is removed, metrics must return to the baseline range and test transactions must be fully reconciled.

From this hypothesis, the team knows what to measure before, during, and after the fault. Unrelated metrics are unnecessary if they do not help verify or diagnose the hypothesis.

## 3. Defining Baseline Scope and Conditions

A baseline is only meaningful when readers know which part of the system it represents. Before running, clearly define:

| Dimension | What to Record | Example |
|---|---|---|
| Journey | Business objective measured | Order creation and payment confirmation |
| Components | Services and dependencies in the flow | Gateway, order service, database, broker, worker |
| Measurement unit | Request, task, or journey | Logical order-creation request and confirmation task |
| Environment | Topology and resource limits | 4 instances, single zone, database replica |
| Versions | Application and dependencies | Build ID, schema version, configuration |
| Data | Volume and distribution | Test order count, tenants, hot/cold records |
| Workload | Rate, concurrency, read/write ratio | 300 requests/second, 40% read, 60% write |
| Timing | Warm-up and measurement window | 10-minute warm-up, 20-minute baseline |
| Background conditions | Batches, backups, autoscaling | No backups running or exact timestamps noted |
| Observability | Metric/log/trace sources | Dashboards, histograms, events, and audits |

Do not describe a workload solely with a requests/second figure. The same 300 requests/second with different endpoint mixes, payloads, tenant skew, cache hit ratios, and concurrency can impose vastly different load.

### Distinguishing Fixed and Variable Conditions

Fixed conditions should remain identical between baseline and fault runs if the goal is isolating fault impact:

- Application and schema versions.
- Timeout, retry, and pool configurations.
- Dataset and defined cache state.
- Workload profile and load generator.
- Topology, resource limits, and instance counts.
- Measurement window and SLI calculation rules.

Some conditions may fluctuate naturally, such as background traffic or OS activity. Measure and record them to determine whether runs can be compared directly or require normalization or a rerun.

## 4. Designing a Representative Baseline Workload

The baseline workload must reflect the activities under test. If the workload is overly simplistic, the baseline may look good yet fail to explain incidents under realistic conditions.

### Workload Components

- **Arrival rate:** number of requests or tasks generated per unit of time.
- **Concurrency:** number of simultaneous operations.
- **Think time:** pause between actions of a user or client.
- **Request mix:** ratio among endpoints and transaction types.
- **Payload distribution:** size and structure of sent/received data.
- **Read/write mix:** ratio of reads, creates, updates, and deletes.
- **Tenant/key distribution:** how load distributes across tenants, accounts, or partitions.
- **Burst pattern:** sudden load surges or periodic load.
- **Background work:** batches, schedulers, backups, consumers, and recurring jobs.
- **Retry behavior:** normal client or service retries under standard conditions.

Record both the target workload and the actually achieved workload. If the load generator fails to emit enough requests, the baseline reflects generator capacity rather than the system under test.

### Closed Workload vs. Open Workload

The two common load generation models behave differently:

- **Closed workload:** a fixed number of clients send a new request after the previous one completes. When the system slows down, the request emission rate may drop automatically.
- **Open workload:** requests are emitted at a configured rate, largely independent of previous response times. When the system slows down, the number of pending requests can rise.

A closed workload suits certain concurrent-user models; an open workload is useful when simulating an arrival rate independent of latency. If the objective is measuring resilience at a fixed input rate, avoid coordinated omission: a slowing system causing the generator to send fewer requests, making observed latency appear lower than reality.

Explicitly record the workload model and how the generator handles slow requests. Do not compare closed-loop and open-loop results directly as if they shared the same semantics.

### Preserving Data Characteristics in the Workload

For instance, an order-lookup API can be very fast when all orders reside in cache. If the fault run uses a cold cache while the baseline uses a warm cache, the latency increase is not solely due to the fault. Decide which cache state to measure:

- Cold-cache baseline.
- Warm-cache steady-state baseline.
- Separate cache eviction or cache dependency failure baseline.

If the target system exhibits tenant skew or hot keys, test data must preserve appropriate skew. A dataset with uniformly distributed keys may miss contention found in production.

## 5. Preparing the Environment and Initial State

Before measuring a baseline, confirm the environment is in an evaluable state.

### Pre-Run Checks

- Required services and dependencies are ready.
- Versions and configurations match the plan.
- Instance, worker, broker, and replica counts match the declared topology.
- Health checks show no unexplained errors.
- Database migrations and schemas are in the expected state.
- Queues contain no out-of-scope old backlog.
- No fault rules, network proxies, or mock behaviors remain from previous experiments.
- Caches are warmed or cleared according to design.
- Test datasets are generated and validated.
- Metric, log, trace, and alert pipelines are collecting data.
- Clocks and timestamps are sufficiently synchronized to build a timeline.
- Load generators have adequate capacity and verified connectivity.

If an incorrect condition is found, fix it or document its effect before running. Do not begin a baseline while the environment still carries faults from a prior run or unresolved tasks.

### Baseline Control

A control run is a measurement without faults, using the same workload and conditions as an experimental run. Controls can be run before and after a set of experiments to detect environmental drift.

If the pre-fault baseline and post-fault control differ significantly despite having no fault in the control, the environment may have changed, data may have warmed up, dependencies may carry background load, or the measurement pipeline may have drifted. In such cases, simple before/after comparison is insufficient to attribute causation.

## 6. Selecting Multi-Layer Baseline Metrics

A trustworthy baseline combines service outcomes, performance, resources, dependencies, queues, and data.

### SLIs and Business Outcomes

| Metric | Definition to Lock In | Role in Baseline |
|---|---|---|
| Request success ratio | Good logical requests / eligible logical requests | Pre-fault request completion level |
| Task completion ratio | Tasks reaching terminal state / eligible tasks | Reliability of background processing |
| Journey success ratio | Journeys achieving business outcome / eligible journeys | Actual outcome delivered to users |
| Error ratio | Bad events / eligible events | Normal error level |
| Timeout rate | Logical operations exceeding deadline / eligible operations | Inherent timeout rate |
| Data invariant violations | Confirmed violation count | Data correctness |
| Duplicate effect count | Duplicate business side-effect count | Idempotency verification |

Definitions of good and eligible must be unambiguous. Do not exclude timeouts or dependency errors from the denominator if users were genuinely affected within the SLI scope.

### Latency and Throughput

- p50, p95, and p99 for each critical journey or endpoint.
- Successful throughput, not merely emitted requests.
- Queue wait time and end-to-end task duration.
- Dependency latency per call.
- Journey completion time from start to final outcome.

Store histograms or observed distributions so percentiles can be recomputed. Do not average per-instance p95 values to derive a system-wide p95.

### Resources and Saturation

Track CPU, throttling, memory, heap, GC pauses, connection pools, threads, file descriptors, disk I/O, and network. Contextualize every metric: current value, configured limit, headroom, and trend over time.

An 80% CPU utilization means something very different when a service has 20% remaining headroom versus a container already being throttled. Record both limits and saturation signals rather than percentages alone.

### Queues and Dependencies

For queues, record depth, oldest message age, enqueue rate, completion rate, retries, dead-letter counts, and worker counts. For dependencies, record success ratio, latency, timeouts, connection errors, circuit breaker state, and rate limits.

For databases/replicas, add replication lag, transaction rate, lock wait, query latency, and committed transaction count during the baseline window.

### Data Quality and Telemetry

Record test record counts, transaction states, versions, checksums, or reconcilable invariants. Verify telemetry has no significant gaps; do not treat missing samples as zero errors.

## 7. Collecting the Baseline by Phase

Do not begin calculating the baseline the moment the load generator starts. Separate startup, warm-up, and measurement.

~~~text
Prepare environment
       |
       v
Check health and telemetry
       |
       v
Start workload
       |
       v
Warm-up / stabilize caches and pools
       |
       v
Mark baseline window
       |
       v
Collect SLIs, latency, resources, queues, dependencies
       |
       v
Verify data quality
       |
       v
Save baseline and run configuration
       |
       v
Begin fault injection
~~~

### Startup and Warm-Up

Startup includes process initialization, configuration loading, and connecting to dependencies. Warm-up brings caches, JIT, connection pools, and workers into a representative state.

Warm-up completion conditions should be signal-based, for example:

- Instance count has stabilized.
- Cache hit ratio sits within the expected range.
- Connection pools are no longer growing rapidly.
- Throughput and latency are no longer fluctuating solely from initialization.
- Pre-existing queues have been drained.
- No unplanned migrations or background tasks are running.

Warm-up must not be extended indefinitely merely to produce a clean chart. If the system cannot stabilize within the allotted time, that itself is a finding to record.

### Baseline Window

The baseline window is the time interval used to aggregate reference data. Choose duration based on:

- Request/task volume needed to compute ratios and percentiles.
- Workload cycles.
- Natural variance levels.
- Background tasks that need coverage.
- Objective of the upcoming fault.

A 5-minute window may suffice to observe latency under high load, yet be too short to evaluate cumulative errors or hourly backup cycles. Document the window and rationale.

### Repeating Baselines

A single run can be affected by noise or random conditions. For experiments requiring quantitative comparisons, conduct multiple baseline or control runs to estimate natural variance.

Repeating the same test many times is not always necessary. If costs are high, a longer window supplemented by planned control runs may be used. Reports must note run counts and comparison confidence.

## 8. Evaluating Variance and Defining the Baseline Range

A baseline should be expressed as a range or distribution rather than just a single mean value.

### Central Tendency and Percentiles

For latency, store median/p50, p95, p99, and sample count. For throughput, store windowed averages, min/max, and variance. For resources, store median, peak, percentiles, and trends.

Example:

| Metric | Baseline Median | Baseline p95 | Baseline Peak | Notes |
|---|---:|---:|---:|---|
| API latency | 180 ms | 420 ms | 900 ms | 100,000 logical requests |
| CPU | 48% | 62% | 76% | 4 application instances |
| Memory | 2.1 GB | 2.3 GB | 2.5 GB | Post warm-up |
| Queue age | 4 s | 12 s | 18 s | Task processing |
| DB query latency | 12 ms | 35 ms | 90 ms | Same test dataset |

These figures only illustrate formatting. Peaks are highly sensitive to outliers; retain raw data or histograms for investigation and avoid drawing conclusions from an isolated peak.

### Inter-Window Variance

Split the baseline into smaller sub-windows to see whether metrics are steady or drifting. For example, compare per-minute p95 latency, per-minute queue age, and 5-minute memory intervals.

If the baseline already exhibits a clear upward or downward trend, find the cause before using it as a comparison reference. Causes may include incomplete cache warming, ongoing autoscaling changes, starting batch jobs, or data ingestion.

### Reference Range

A reference range can be built from multiple runs or multiple sub-windows under identical conditions. When comparing a fault run, check whether results fall outside normal variance.

Do not pick an arbitrary percentage margin after seeing the results. Define the calculation method beforehand—such as control-run percentiles, confidence intervals, or practical thresholds grounded in SLOs and impact. For metrics with skewed distributions or small samples, use appropriate methods rather than assuming a normal distribution.

## 9. Comparing Baseline Against Fault and Recovery Phases

Once a fault begins, the baseline serves as the reference to quantify changes. Analyze three phases separately:

1. **Before fault:** normal conditions and baseline.
2. **During fault:** direct impact and degradation magnitude.
3. **After fault:** recovery speed, backlog, and remaining data.

### Absolute vs. Relative Comparison

For example, p95 rises from 400 ms to 800 ms:

- Absolute difference: +400 ms.
- Relative difference: +100%.

Both perspectives are useful. A 100% increase from 20 ms to 40 ms may be less severe than a 20% increase from 2 seconds to 2.4 seconds if the deadline is 2 seconds. Always evaluate against SLO thresholds and business impact.

Calculations:

\[
\Delta_{\text{absolute}} = M_{\text{fault}} - M_{\text{baseline}}
\]

\[
\Delta_{\text{relative}} =
\frac{M_{\text{fault}} - M_{\text{baseline}}}
{M_{\text{baseline}}} \times 100\%
\]

The relative formula is unsuitable when the baseline is 0 or very close to 0; in such cases, report the absolute difference and event counts.

### Do Not Compare Two Windows with Different Conditions

If the fault run carries higher load than the baseline, the entire difference cannot be attributed to the fault. Keep workloads equivalent or normalize by measurable conditions.

Common confounding factors:

- Different arrival rates and concurrency.
- Different warm/cold cache states.
- Different datasets or tenant skew.
- Autoscaling changing instance counts.
- Concurrent backups, compaction, or batch jobs.
- Fluctuations in external dependencies.
- Version or configuration changes.
- Constrained load generators or telemetry pipelines.

If identical conditions cannot be maintained, explicitly state the differences and scope limits of the conclusion. Control runs or reruns may be needed to isolate the effect.

### Recovery vs. Baseline

Do not ask only whether metrics dropped from their peak. Verify:

- Have SLIs returned to target?
- Has latency returned within the baseline range?
- Is throughput keeping up with the workload?
- Have queue backlog and oldest task age drained?
- Are resources still climbing or exhausted?
- Are replication lag and data synchronized?
- Are transactions from the fault window complete and duplicate-free?

A system might return to baseline p95 while queues still hold old tasks. In that case, the API has recovered, but background tasks or the overall journey have not yet recovered.

## 10. Measuring Baselines for Different Reliability Test Types

### Dependency Failure and Fail-Slow

Before the fault, measure dependency latency and success ratio, timeout rate, retry rate, connection pool wait, and latency of journeys calling the dependency. Also record the share of requests traversing each branch if fan-out exists.

When the fault is injected, compare the timestamp when the dependency slows down with the timestamp when journey SLIs degrade. This reveals propagation delay and the effectiveness of timeouts, circuit breakers, or fallbacks.

### Overload and Stress Tests

The baseline should establish normal-load capacity, headroom, and where resources begin saturating. Increase load in controlled steps and compare successful throughput, p95/p99, error ratio, queue age, and resource saturation.

If throughput stops rising as input load increases, locate the bottleneck. A baseline at a single load level is insufficient to extrapolate maximum capacity.

### Soak/Endurance Tests

Use the post-warm-up baseline as the initial reference, then compare periodic windows against it. Track memory, connections, file descriptors, threads, log growth, queue age, replication lag, and tail latency.

If the initial baseline diverges sharply from later windows, determine whether warm-up was incomplete, the workload shifted, or cumulative degradation occurred. Record both the trend and the time drift began.

### Failover and Recovery

Before failover, record primary/replica states, replication lag, transaction rate, acknowledged data, and read/write transaction latency. After switchover, measure time to the first successful business transaction and reconcile pre-fault acknowledged transactions.

The baseline establishes normal data and performance; it does not replace RTO/RPO measurement. RTO requires clear start/end milestones, while RPO requires reconciling data against acknowledgment timestamps.

## 11. Baseline Data Quality and Telemetry Completeness

A baseline is only useful when measurements are accurate and have adequate coverage. A telemetry gap can make the error ratio appear lower than reality or omit the slowest requests from latency distributions.

Before locking in a baseline, verify:

- Request counts across the load generator, gateway, and application align per defined rules.
- Logical requests are not double-counted as multiple retry attempts.
- Accepted, in-flight, and completed tasks are reconcilable.
- Histograms have sufficient buckets and sample counts.
- Metric counter resets are handled properly.
- Log/trace sampling rates are documented.
- Timestamps across sources allow reconstructing a timeline.
- Test data includes IDs for reconciliation.
- Dashboards do not accidentally merge tenants, regions, or endpoints.
- No-data is distinguished from zero values.

### Identifiers and Correlation

Use request IDs, task IDs, journey IDs, trace IDs, or transaction IDs to link events. Do not use unique IDs as high-cardinality metric labels; keep them in logs/traces or an appropriate evidence store.

For write transactions, store the list of IDs and states prior to the fault. After the fault and recovery, reconcile persisting records, duplicates, indeterminate states, and side effects such as payments or inventory deductions.

### Instrumentation Overhead

Telemetry also consumes resources. Trace sampling, log volume, and metric cardinality can alter performance. Record observability settings in both the baseline and fault runs. If instrumentation changes between runs, results may no longer be directly comparable.

Do not disable critical telemetry merely to boost throughput. If overhead needs assessment, design a separate controlled experiment.

## 12. Saving the Baseline as a Reusable Artifact

A baseline should not exist solely inside a dashboard or screenshot. Store sufficient metadata so others know under what conditions the data was produced and can reproduce it.

### Baseline Record Contents

| Category | Fields to Store |
|---|---|
| Identification | Experiment ID, baseline ID, owner, timestamp |
| Objective | Hypothesis, requirements, and related SLIs/SLOs |
| Environment | Environment, topology, region, resource limits |
| Software | Build, schema, dependency, and config versions |
| Workload | Arrival rate, concurrency, request mix, payloads, tenant distribution |
| Data | Dataset ID, volume, distribution, and cache state |
| Timing | Startup, warm-up, baseline window, run count |
| Metrics | Success/error, latency, throughput, saturation, queues, dependencies |
| Measurement quality | Sample count, missing data, sampling, and clock skew |
| Results | Median, percentiles, variance range, SLO status |
| Limitations | Environmental differences, assumptions, and confounding factors |

Store configurations and data under access control. Do not include secrets, tokens, or personal data in artifacts. Use reference IDs pointing to configurations and datasets instead of copying sensitive information.

### Baseline Versioning

Baselines must be tied to application versions and configurations. After changing schemas, runtimes, instance types, retry policies, or topology, old baselines may no longer serve as valid references.

Consider maintaining:
- Baselines per release version.
- Baselines per environment.
- Baselines per workload profile.
- Baselines per experiment or fault type.
- Recent control runs close to test execution time.

Do not automatically overwrite an old baseline with a new run if that run included a fault or invalid conditions. Preserve history and reasons for creating new baselines.

## 13. Practical Example: Baseline for an Order Placement Journey

Suppose a team wants to test database fail-slow in the order creation flow. Before injecting the fault, the team establishes a baseline in staging with fixed configuration and workload.

### Baseline Conditions

- 4 application instances and one primary database.
- One queue and 3 workers processing confirmation tasks.
- Test dataset comprising synthetic orders and accounts with a recorded tenant distribution.
- Workload of 300 logical order-creation requests/second, concurrency bounded per plan.
- 10-minute warm-up and 20-minute baseline measurement.
- No unplanned backups or batch jobs during the measurement window.
- Metrics, logs, traces, and reconciliation data verified.

### Illustrative Baseline Results

| Metric | Reference Value |
|---|---:|
| Request success ratio | 99.95% |
| Journey success ratio | 99.9% |
| API p95 latency | 420 ms |
| API p99 latency | 850 ms |
| Database query p95 | 28 ms |
| Connection pool wait p95 | 4 ms |
| Worker completion rate | 300 tasks/second |
| Queue age p95 | 8 seconds |
| Replication lag p95 | 120 ms |
| Post-warm-up memory | Fluctuates within recorded range |

These are hypothetical numbers to illustrate presentation, not standard thresholds for every system.

### Comparison After Fault Injection

The team introduces controlled database latency and observes:

- Query p95 rises from 28 ms to 220 ms.
- Connection pool wait rises from 4 ms to 180 ms.
- API p99 rises from 850 ms to 2.4 seconds.
- Worker completion rate drops to 210 tasks/second.
- Queue age climbs steadily.
- Request success ratio drops.

The baseline lets the team see the sequence of degradation: database latency increased first, connection pool wait rose next, and then the API and workers were impacted. Looking only at a final post-run dashboard makes this temporal relationship hard to pinpoint.

### Post-Recovery Evaluation

After removing the fault, the team monitors until:

- Database query latency returns to the baseline range.
- Connection pool wait drops.
- API SLIs meet targets.
- Worker completion rate is high enough to drain the backlog.
- Queue age returns to an acceptable level.
- Order IDs and payment references are reconciled.
- No indeterminate-outcome transactions remain.

If API p95 returns to 420 ms while the queue still holds old tasks exceeding deadlines, do not conclude the entire journey has recovered. Record service recovery and task/backlog recovery separately.

## 14. Common Mistakes

**Recording only a single mean value.** Averages hide tail latency and variance. Store distributions, percentiles, and sample counts.

**Failing to keep workloads equivalent.** Different concurrency, request mixes, or tenant skew make before/after comparisons unfair. Record actual workloads and check for deviations.

**Measuring the baseline before warm-up completes.** Changing caches, JIT, and pools create an unstable reference. Use warm-up completion signals.

**Ignoring data state.** API latency may look good while records are missing or duplicated. Save IDs and reconcile business invariants.

**Ignoring background load.** Backups, compaction, or batch jobs may overlap with faults. Record background activity and decide whether to keep, control, or exclude it from the test.

**Using an old baseline for a new configuration.** Version, topology, or dataset changes can invalidate baseline comparability. Version baselines and run controls as needed.

**Treating missing metric samples as zero.** Telemetry gaps can hide errors. Verify freshness and completeness.

**Omitting generator configuration.** Actual load may differ from planned load, or coordinated omission may produce artificially low latency. Record the load model and generator metrics.

**Concluding recovery as soon as metrics drop from their peak.** Metrics may improve yet remain outside the baseline range or leave an undrained backlog. Define recovery criteria before running.

**Extrapolating from a single run.** A single run may reflect noise or favorable conditions. Repeat or add controls and record variance.

## 15. Pre-Fault Baseline Checklist

- [ ] Test questions and hypotheses are defined.
- [ ] Journey, service, dependency scope, and measurement units are clearly stated.
- [ ] Versions, configuration, topology, and resource limits are recorded.
- [ ] Workload includes arrival rate, concurrency, request mix, payloads, and tenant distribution.
- [ ] Load generator has sufficient capacity and open/closed model is documented.
- [ ] Dataset, distribution, cache state, and reconciliation IDs are defined.
- [ ] Environmental conditions and background activities are checked.
- [ ] Startup, warm-up, and baseline window are separated.
- [ ] Business SLIs, latency, throughput, resources, queues, and dependencies are chosen per hypothesis.
- [ ] Sample counts, distributions, and variance are stored.
- [ ] Telemetry completeness, timestamps, and counter resets are verified.
- [ ] Baseline is tagged with Experiment ID and configuration version.
- [ ] Comparison criteria for fault and recovery runs are pre-defined.
- [ ] Any workload or environmental differences are documented as limitations.
- [ ] Baseline is checked to confirm whether it meets SLOs or was already degraded before the fault.

Measuring a baseline before fault injection provides the reference needed to separate fault impact from normal variation. When workload, data, configuration, measurement windows, and telemetry quality are clearly documented, the team can rigorously compare before/during/after states, quantify actual degradation, and prove the system recovered to its expected state.
