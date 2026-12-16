# Defining Steady State Using Observable Metrics

## Objectives

In a reliability testing experiment, a system rarely reaches a representative state immediately upon startup. Applications need to initialize, caches need to warm up, workers need to pick up jobs, connections need to be established, and queues may need time to reach a normal processing rhythm. Measuring right from the start can capture startup behavior rather than steady-state system behavior.

Conversely, a system that looks stable for a few minutes may still be accumulating risk: memory steadily creeping up, queue backlogs growing, replica lag stretching out, or p99 latency deteriorating. Therefore, steady state must be defined using observable metrics and pre-established conditions before running an experiment.

This lesson belongs to the **Experiment Design** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers how to:

- Distinguish startup, warm-up, steady state, degradation, and recovery.
- Select metrics reflecting both business outcomes and resource health.
- Define entry and exit conditions for steady state using measurement windows, thresholds, and trends.
- Design baselines and workloads so results are comparable.
- Detect cumulative degradation in long-running tests.
- Use telemetry as evidence in fault injection, failover, and recovery validation.

## 1. What Does Steady State Mean?

In reliability testing, **steady state** is the period during which a system operates under defined conditions, with key metrics fluctuating within an expected range and showing no degradation trend outside acceptable limits.

Stability does not mean every value stays frozen. CPU, latency, request count, and queue depth always fluctuate with load. What needs to be determined is whether those fluctuations stay within reasonable bounds and whether metrics maintain expected behavior over time.

For example, an API receiving steady load might exhibit:

- Throughput fluctuating around the target load level.
- p95 latency oscillating within a narrow band.
- Low error ratio that does not increase over time.
- CPU and memory varying with load without rising continuously.
- Connection counts and thread pools not trending toward limits.
- Queue backlog not growing persistently; processing rate roughly balancing arrival rate.

A system with CPU steady at 95% is not necessarily in a good steady state. It may be operating near saturation with no capacity left to absorb bursts or tolerate faults. Similarly, a queue depth holding flat at a very high level may represent an equilibrium, yet still fail business deadlines.

Therefore, distinguish among:

- **Operational steady state:** metrics vary little outside normal fluctuations.
- **Compliant steady state:** the system is both stable and meets defined SLI/SLO thresholds and resource limits.
- **Degraded steady state:** the system has stabilized in a degraded mode, e.g., serving only partial functionality or with latency above target. This state is useful for analysis, but must not be considered SLO-compliant when thresholds are unmet.

An experiment must specify which steady state it is looking for. Never conclude a system is healthy simply because a graph looks flat.

## 2. Distinguishing Phases Within a Single Run

A test run typically progresses through multiple phases. Each phase answers a different question and must be marked in the data.

~~~text
Startup
   |
   v
Warm-up
   |
   v
Steady-state evaluation
   |
   v
Steady state / Baseline
   |
   +----> Fault injection
   |          |
   |          v
   |       Degraded state
   |          |
   |          v
   |       Fault removal
   |          |
   |          v
   +------> Recovery
              |
              v
        New steady state
~~~

### Startup

This is the phase where processes and infrastructure begin running: containers are created, applications load configuration, dependencies are connected, workers register consumers, and health checks execute.

Metrics can swing sharply during this phase. Do not include startup in the steady-state measurement window if the test goal is to evaluate processing capacity once the system is ready. However, if business requirements include startup or recovery time targets, startup must be measured as a dedicated metric.

### Warm-up

Warm-up is the phase where the system receives initial workload to bring components into representative operating conditions. For example:

- Caches are populated.
- JIT compilation and hot code paths execute.
- Connection pools establish the required number of connections.
- Database buffer pools and indexes see representative access activity.
- Workers process several tasks to clear initial setup overhead.
- Autoscaling finishes adding capacity if required by the scenario.

Warm-up has no fixed duration across all systems. You can use a minimum duration, but it should be confirmed by metrics: cache hit ratio has reached the expected band, instance count has stabilized, connection pools are no longer growing rapidly, and throughput/latency are no longer shifting solely due to initialization.

### Steady-State Measurement

This is the window used to evaluate the system under defined workload conditions. Metrics are collected continuously and compared against stability criteria and pass/fail thresholds.

The measurement window must be long enough to observe normal fluctuations, processing cycles, and the required number of events. A handful of data points is insufficient to represent meaningful p95/p99 values or error rates.

### Fault and Degraded State

When a fault is activated, the system may leave its normal state. Accurately mark the exact start time, scope, and intensity of the fault. Measuring degradation separately helps identify which components the fault affected and how users were impacted.

A degraded state can also appear numerically stable. For instance, after losing a worker, throughput drops and backlog rises steadily. Graphs may look smooth, yet the system is failing to meet requirements.

### Recovery

After a fault is removed or failover completes, the system needs time to recover. Components may need to restart, re-establish connections, synchronize data, drain backlogs, or close circuit breakers.

Recovery is complete only when service and data conditions are verified. A process reporting healthy or a fault injection tool reporting stopped is not enough to conclude recovery succeeded.

## 3. Selecting Metrics to Observe Steady State

No single metric proves a system is stable. Combine metrics for business outcomes, performance, resources, queues, dependencies, and data correctness.

### Service Outcome Metrics

| Metric | Meaning | Signs to Watch |
|---|---|---|
| Success ratio | Proportion of requests or tasks achieving the defined outcome | Ratio drops or fluctuates over time |
| Error ratio | Proportion of bad events over total eligible events | Sudden spikes or gradual upward drift |
| Throughput | Requests/tasks completed per unit of time | Lower than target load or declining despite constant input |
| p50/p95/p99 latency | Distribution of completion times | Tail latency rises while average barely changes |
| Timeout rate | Proportion of operations failing to complete within deadline | Increases over time or concentrates on a dependency |
| Journey completion | Proportion of user journeys reaching the final outcome | Requests succeed while end-to-end journeys fail |

Measure both event counts and ratios. At very low traffic, an error ratio can swing wildly due to just a few requests; at high traffic, a ratio may look small even when the absolute error count is very large. Interpretation requires both the denominator and the bad-event count.

### Resource and Saturation Metrics

| Metric | Question to Answer |
|---|---|
| CPU utilization | Is processing load within expected capacity with headroom remaining? |
| Memory / heap | Does memory grow steadily after warm-up or fail to return to baseline after cycles? |
| Garbage collection | Do GC pauses and frequency increase tail latency? |
| Connection pool | Are active, waiting, and timed-out connections approaching limits? |
| Thread/worker | Are busy threads and wait queues growing persistently? |
| File descriptor / socket | Are OS resources climbing or nearing limits? |
| Disk I/O | Are storage latency, queue depth, and throughput changing abnormally? |
| Network | Are packet loss, retransmissions, bandwidth, and connection resets increasing? |

Utilization must be interpreted alongside saturation and performance. Low CPU may mean the system is blocked on a database or network; high CPU may be normal if throughput meets target and headroom remains. Avoid setting a single CPU threshold to represent every type of service.

### Queue and Background Processing Metrics

For asynchronous architectures, track:

- Queue depth or number of pending tasks.
- Age of the oldest message/task.
- Enqueue rate and completion rate.
- Retry rate and dead-letter queue count.
- Active worker count and worker utilization.
- Wait time before a task starts executing.
- Time to drain backlog after load or a fault ends.

A non-increasing queue depth is not automatically good. If the queue is already at a high level where enqueue and completion rates match, the backlog may stop growing while users still wait past their deadlines. Therefore, queue age and end-to-end task latency are often just as important as message count.

### Dependency and Data Metrics

For each critical dependency, measure:

- Success/error ratio and latency.
- Timeouts, retries, and connection failures.
- Circuit breaker state.
- Replication lag or synchronization delay.
- Rate of invalid responses.
- Validation or invariant check failure count.
- Number of transactions with unknown outcomes or requiring reconciliation.

A system may achieve target throughput while reading stale data or creating duplicate business side effects. Data correctness must be treated as part of service state.

## 4. Defining Steady-State Criteria Before Execution

Do not look at graphs after a run and pick a segment that looks flat. Criteria must be defined beforehand based on business goals and system characteristics.

A definition may include:

1. Workload has reached the target level and remains within the allowed range.
2. Success ratio and latency meet defined thresholds.
3. Throughput matches the incoming work rate.
4. Resource metrics show no upward trend or approach toward limits.
5. Queue backlog and queue age stay within acceptable bands.
6. Dependencies show no out-of-scope degradation.
7. Telemetry is complete, with no data gaps skewing conclusions.
8. The above conditions hold across multiple consecutive windows over sufficient observation time.

### Example Criteria Table

The following numbers illustrate how to define criteria and must be adjusted to your actual system and SLOs.

| Group | Example Condition | Verification Method |
|---|---|---|
| Workload | Load reaches 400 requests/second, within ±5% | Metrics from load generator and gateway |
| Success | Success ratio at least 99.9% | Count good events and eligible events |
| Latency | p95 at most 500 ms, p99 at most 1 second | Per-window histograms |
| Throughput | Completion rate keeps pace with arrival rate | Compare received vs. completed requests/tasks |
| Memory | No continuous upward trend post warm-up | Time series and per-window slope |
| Queue | Backlog does not grow persistently; queue age under deadline | Queue metrics |
| Capacity | CPU, pools, and workers retain headroom per chosen thresholds | Saturation metrics |
| Telemetry | No critical data gaps | Check scrapes, event counts, and pipeline |

Criteria must reflect both hard limits and normal variance. A p99 value can fluctuate when sample counts are small; therefore, define the minimum number of observations before evaluating percentiles. For low workloads, you may need longer windows or another suitable metric.

### Using Multiple Conditions Instead of a Single Metric

For example, steady CPU and steady throughput accompanied by rising queue age signals that the system has not reached a useful steady state. Conversely, memory rising slightly during warm-up and then flattening while latency and queues meet targets can be normal behavior.

A composite condition should include:

- Performance and service quality thresholds.
- Resource limits.
- Time-trend conditions.
- Sustained duration.
- Telemetry completeness conditions.

## 5. Using Time Windows and Trends to Determine Stability

A metric at a single point in time is just a snapshot. Determining state requires examining a time series of observations.

### Measurement Windows

A measurement window is the time interval used to aggregate a group of observations, such as 1 minute, 5 minutes, or 15 minutes. Window choice depends on:

- Event frequency.
- Reaction latency needing observation.
- Workload cycles.
- Natural metric noise level.
- Total experiment duration.

Too short a window reacts easily to noise and triggers false alarms. Too long a window can mask a brief but severe degradation. You can use short windows for fast detection and longer windows for trend evaluation.

For request latency, use histograms and compute percentiles over a sufficiently large sample size. For slow-completing tasks, use windows or cohorts long enough for tasks to reach terminal states. Do not count tasks that have not yet reached their deadline as failures.

### Amplitude and Variability

You can observe quantities such as:

- Per-window mean or median.
- Per-window p95/p99.
- Min/max to spot spikes, though never rely on min/max alone as criteria.
- Standard deviation or interquartile range.
- Percentage of events within threshold.
- Number of consecutive windows meeting conditions.

Not every metric has a symmetric distribution. Latency is typically right-skewed; medians and percentiles are usually easier to interpret than mean and standard deviation. Choose statistics suited to the nature of the data.

### Trends

Trends help detect cumulative degradation. For example:

- Memory increases by a small amount every 10 minutes.
- Queue age rises steadily despite constant throughput.
- Replication lag grows progressively larger.
- Retry rate increases across phases.
- p99 latency rises while p50 stays nearly unchanged.

You can use the slope of a windowed metric series, compare the start and end of a phase, or inspect trend lines. What matters is defining beforehand what degree of increase is significant within the test duration. A nearly flat line over 10 minutes does not prove memory will not leak over 8 hours.

### Multiple Consecutive Windows

To avoid transitioning states just because one window happens to meet a threshold, require conditions to be met for N consecutive windows and over a minimum duration.

Illustrative example: the system is marked steady state only after workload stays in the target band, SLIs meet thresholds, and backlog/resource metrics meet conditions across 5 consecutive 1-minute windows. This figure works only if workload and event rates permit; long-running tests may need larger windows.

Use hysteresis to avoid rapid state flapping: entry conditions for steady state can be stricter than retention conditions, or vice versa depending on goals. When a critical threshold is severely breached, the system must exit the state immediately; do not wait for multiple windows when safety or data is at risk.

## 6. Distinguishing Stability from Unacceptable Load Equilibrium

A system can reach equilibrium without meeting its objectives.

For example, a workload generates 500 tasks per minute while workers complete only 400 tasks per minute. The queue grows by 100 tasks per minute. After a while, completion rate holds steady at 400 tasks/minute and CPU also stabilizes. These metrics may create an illusion of stability, yet backlog is growing steadily and tasks will miss deadlines.

Another example: after losing a replica, the system keeps running with a p99 latency of 4 seconds while the SLO requires under 1 second. Latency may be steady at 4 seconds, but this is a degraded steady state and fails the objective.

Therefore, always check two separate questions:

1. Are metrics stable over time?
2. Are metric values within the acceptable range?

Examine both inputs and outputs. If the load generator fails to send sufficient load, low throughput and good latency do not prove processing capacity. If queue depth is flat because the system is rejecting most requests, that is also not a passing outcome.

### Queue Equilibrium

For a simple queue:

\[
\Delta B = \text{Enqueue rate} - \text{Completion rate}
\]

Where \(B\) is the backlog. If the enqueue rate exceeds the completion rate over an extended period, the backlog grows. If the completion rate exceeds the enqueue rate, the backlog shrinks. When the two rates are close, backlog may stay constant, yet you still must check queue age and deadlines.

A constant queue depth can still hold very old tasks if the system processes newer tasks ahead of older ones or if a partition is stuck. Track task age percentiles, the oldest task, and per-partition progress when needed.

## 7. Designing Representative Baselines and Workloads

A baseline is a reference measurement under normal conditions used for comparison against fault phases or configuration changes.

A reliable baseline must record:

- Application version and configuration.
- Topology and instance count.
- Data types and dataset size.
- Workload, concurrency, read/write ratio, and request distribution.
- Warm-up duration and measurement window.
- SLIs and resource metrics.
- Number of runs and run-to-run variability.

### Workloads Must Be Representative

Identical aggregate load does not mean identical workload. Two tests both running at 400 requests/second can differ significantly if one only reads from cache while the other writes to a database, emits events, calls a payment service, and updates inventory.

Consider:

- Endpoint distribution and transaction types.
- Small/large payloads and data sizes.
- Cache hit/miss ratios.
- Tenant or partition distribution skew.
- Concurrency levels and user think time.
- Bursts, spikes, and low-load intervals.
- Background tasks, batch jobs, and scheduled jobs.
- Inherent input error rates or retries in the workload.

If the workload is synthesized from operational data, use only sanitized data and follow data policies. Document the transformation steps so others can reproduce the load set.

### Baselines Before and After Changes

When comparing configurations or versions:

- Keep workload, data, and environment identical where possible.
- Run the baseline under equivalent conditions.
- Change one primary factor or clearly document every factor changed.
- Repeat enough times to understand natural variability.
- Compare distributions and trends, not just a single average point.
- Document differences that prevent direct comparison.

If you change instance count, CPU limits, and retry policies simultaneously, you cannot easily attribute the effect to any single factor. Design experiments to minimize confounding or explicitly state inference limits.

## 8. Defining Steady State in Long-Running Tests

Soak or endurance tests aim to detect issues that accumulate over time. Steady state in long-running tests must be evaluated across multiple cycles, not just a single short window.

### Signs of Cumulative Degradation

- Heap or RSS rising continuously after each load cycle.
- Connection pools failing to release connections.
- Thread, file descriptor, or socket counts climbing steadily.
- Queue age and backlog increasing despite constant input load.
- Logs or temporary files growing faster than cleanup rates.
- Cache eviction or miss rates shifting abnormally.
- Replication lag failing to return to baseline after bursts.
- p99 latency rising while p50 remains unchanged.
- Task retries and dead-letter counts increasing over time.

Not every upward trend is a bug. A cache may grow to its limit and stabilize; heap may oscillate with garbage collection; stored data volume may grow with workload. Compare against design and resource limits, and check whether the trend continues while load remains constant.

### Choosing Duration

Soak test duration should be based on:

- Accumulation rate of the issue you want to detect.
- Periodic task schedules.
- Frequency of backups, compaction, rotation, or cleanup.
- Data growth rate.
- Time needed for queues or caches to reach representative states.
- Risk and cost of the test environment.

If a job runs daily, a 2-hour test does not cover that job. To evaluate behavior across multiple log rotations or backups, run across enough cycles or design a dedicated scenario. Clearly note any uncovered cycles.

### Window-by-Window Tracking

You can divide an 8-hour run into 15-minute windows to compare:

- Throughput and success ratio.
- p95/p99 latency.
- Memory after warm-up and after GC.
- Queue age and completion rate.
- Connection pools and thread counts.
- Replication lag.
- Retry and dead-letter counts.

Comparing window by window reveals trends. However, 15-minute windows can mask short spikes; retain higher-resolution data for investigation and use aggregated windows for long-term evaluation.

## 9. Defining Steady State in Fault Injection and Failover

When testing faults, the goal is not always to maintain normal steady state. You need to know which states the system transitions through and which criteria define each transition.

An experiment may include:

1. Baseline steady state before the fault.
2. Fault onset when the fault is triggered.
3. Detection when the system recognizes or suspects a fault.
4. Degraded operation during fallback or failover.
5. Recovery after the dependency or node recovers.
6. New steady state once workload and metrics stabilize again.

### Event Marking

Record timestamps using a common time reference for:

- Load generation start.
- Warm-up end.
- Baseline window start.
- Fault start and end.
- Fault detection time.
- Failover decision time.
- Time traffic shifts to the new node/zone.
- Time of the first successful business transaction after failover.
- Time backlog returns to acceptable levels.
- Time SLIs return within thresholds.

If clocks drift across systems, the timeline can be wrong. Use an appropriate timestamp source, record clock skew, and prefer durations measured with a monotonic clock within each process.

### Recovery Criteria

Do not define recovery as "pod is running" or "health check is green." Verify:

- Valid requests complete at rates and latencies meeting thresholds.
- New tasks are accepted and old tasks are processed.
- Queue backlog and queue age drop to acceptable levels.
- Replicas or data are synchronized according to policy.
- No duplicate, lost, or unknown-state transactions exceed limits.
- Circuit breakers, connection pools, and workers return to normal operating states.
- Business journeys execute end to end.

Recovery time may include detection, failover, reconnection, synchronization, and backlog draining. Specify start/end milestones according to the system's RTO definition.

### Degraded Steady State

A system may remain stable when a node is lost, albeit at reduced capacity. Record:

- Which functions remain operational.
- Which functions are throttled or paused.
- Which SLIs still pass and which do not.
- Whether remaining capacity suffices for current load.
- How long the degraded mode can be sustained.
- Conditions required to recover or provision additional capacity.

This distinguishes "the system did not crash" from "the system meets its commitments."

## 10. Designing a Metric-Based State Determination Workflow

A practical workflow can follow these steps:

### Step 1: Select Objectives and SLIs

Identify the journey or task to protect. Choose metrics for success, latency, throughput, resources, backlog, and data correctness.

### Step 2: Set Workload and Environmental Conditions

Document configuration, data, target load, read/write ratio, concurrency, duration, and cycles to cover.

### Step 3: Define Warm-Up

Define warm-up exit conditions using observable signals, such as cache hit ratio reaching the target band, instances ready, and connection pools no longer rising rapidly.

### Step 4: Define Steady-State Entry Conditions

Set thresholds for SLIs, throughput, resources, and backlog. Choose measurement window size, consecutive window count, and minimum duration.

### Step 5: Collect Baseline

Run the workload without faults. Confirm telemetry completeness and that metrics meet conditions. Save configuration and data snapshots.

### Step 6: Observe Faults or Changes

Mark events accurately. Monitor metrics at sufficient resolution to see when degradation starts and differences across dependency branches.

### Step 7: Evaluate Recovery

Remove the fault or perform the planned failover. Check SLIs, data, backlog, and business journeys.

### Step 8: Conclude Based on Evidence

Record time spent in each state, pass/fail criteria, variability, assumptions, and limitations. Do not collapse the entire run into a single ratio if phases have different objectives.

## 11. Example: Defining Steady State for an API and Worker

Suppose an order-processing service has a synchronous API and a background worker. The experiment aims to determine steady state under representative load before inducing a database fault.

### Test Conditions

- Order creation load: 300 valid requests/second.
- Worker processes confirmation tasks and emits events.
- Warm-up: minimum 10 minutes, followed by metric-based condition checks.
- Steady-state window: 5 minutes.
- Fault: increase database latency for a controlled duration.
- Recovery: remove fault and observe until SLIs and backlog return within thresholds.

These values only illustrate design approach and must be adjusted to actual workload and SLOs.

### Steady-State Entry Conditions

| Metric | Example Condition |
|---|---|
| Workload | 300 requests/second, within ±5% |
| API success ratio | At least 99.9% |
| API p95 latency | At most 500 ms |
| API p99 latency | At most 1 second |
| Worker completion rate | Keeps pace with task creation rate |
| Queue age | Oldest task under 30 seconds |
| Memory | No continuous upward trend across windows |
| Connection pool | No prolonged wait times or pool exhaustion |
| Telemetry | Metrics and events complete across the entire window |

Mark steady state only when all critical conditions are met across the planned consecutive windows. If the API meets latency targets while queue age climbs, the overall journey has not reached steady state.

### Observations When the Database Slows Down

During the fault window, the team observes:

- Database query p95/p99 increases.
- Connection pool wait time rises.
- API p99 rises and timeout rate begins climbing.
- Worker completion rate drops.
- Queue age increases even though the API still accepts some requests.

This shows the fault propagated from the database to both the API and the worker. Looking only at application CPU might miss the cause because the application is waiting on I/O.

### Recovery Observations

After removing the fault:

- Query latency returns to baseline.
- Connection pool wait drops.
- API success ratio and p95/p99 meet thresholds.
- Worker completion rate exceeds enqueue rate temporarily to drain backlog.
- Queue age falls back below threshold.
- Test orders are reconciled with no duplicates or losses.

The recovery milestone is recorded only once both business and operational conditions are met. If the API looks normal while the queue still holds overdue tasks, the journey has not fully recovered.

## 12. Verifying Measurement Data Quality

A system can appear stable because the telemetry pipeline is dropping data. Before concluding, verify measurement quality.

Questions to answer:

- Did the load generator send the expected load?
- Are there discrepancies among request counts at the generator, gateway, and application?
- Were there metric scrape gaps or counter resets?
- Do histograms have adequate buckets and sample counts?
- Were logs sampled or dropped during overload?
- Did trace sampling miss rare failing requests?
- Were task events duplicated or delayed?
- Are timestamps synchronized closely enough across sources to build a timeline?
- Do dashboards aggregate properly by instance, zone, and request type?

### Counter Metrics and Rates

Counters normally increase monotonically and can reset when a process restarts. When computing rates, handle resets properly and avoid interpreting a reset as negative throughput or data loss. Comparing counts at multiple points in the pipeline helps detect dropped requests.

### Histograms and Percentiles

To evaluate system-wide p95/p99, aggregate histogram buckets across instances and then compute percentiles over the combined observations. Do not average per-instance percentiles, as that can produce inaccurate results.

At low traffic, p99 may rely on very few observations. Record sample counts and confidence levels; consider longer windows or another appropriate metric.

### Logs and Traces

Metrics provide aggregate trends; logs and traces help investigate specific requests or tasks. Use correlation IDs to link steps, but do not put unique IDs into high-cardinality metric labels.

If logs are sampled, document the sampling policy and do not use sampled log counts as the event denominator. Metrics or events used to compute SLIs must have their completeness verified independently.

## 13. Common Mistakes

**Measuring immediately after startup.** Caches, JIT, connection pools, and autoscaling have not stabilized. Separate startup and warm-up from the steady-state measurement window, unless the primary goal is testing startup time.

**Choosing warm-up solely by fixed duration.** Ten minutes may suffice for one service but not for a system with large caches or background tasks. Combine observable signals with a minimum duration.

**Relying on a single metric.** Flat CPU does not prove journeys complete. Combine SLIs, latency, throughput, saturation, backlog, and data correctness.

**Confusing a flat state with a compliant state.** A system can stabilize at a high error rate or large backlog. Evaluate stability and target compliance separately.

**Ignoring long-term trends.** Memory or replication lag may rise slowly. Compare windows across the entire run duration.

**Using overly short windows.** Percentiles and error ratios can be noisy due to small sample sizes. Choose window size based on event frequency and minimum observation count.

**Failing to mark fault timestamps.** Makes it impossible to pinpoint when latency and errors started shifting. Record event markers for each phase.

**Treating health checks as proof of recovery.** Nodes may report healthy while tasks remain unprocessed, data is unsynchronized, or journeys still fail. Use business transactions and reconciliation.

**Ignoring telemetry quality.** Missing metrics or logs can create an artificially flat graph. Verify completeness before concluding.

**Comparing two runs with different workloads.** Differences in data, caches, concurrency, or configuration make results non-equivalent. Record configurations and conditions to control confounders.

## 14. Steady-State Verification Checklist

- [ ] Experiment objective and target state to evaluate are defined.
- [ ] Startup, warm-up, steady state, degraded state, and recovery are distinguished.
- [ ] Workload, data, configuration, and environment are documented.
- [ ] Baseline is collected before introducing faults or changes.
- [ ] SLIs for success, error, latency, and throughput are defined.
- [ ] Resources, saturation, dependencies, and queues are monitored.
- [ ] Thresholds, window size, consecutive window count, and minimum duration are set.
- [ ] Upward/downward trends are checked in long-running tests.
- [ ] Degraded steady state is distinguished from compliant steady state.
- [ ] Fault markers and timestamps for each phase are recorded.
- [ ] Recovery is verified via business journeys, backlog, and data.
- [ ] Telemetry quality, sample counts, and data gaps are checked.
- [ ] Conclusions state scope, conditions, limitations, and evidence.

Defining steady state with observable metrics ensures experiments measure true system behavior rather than startup transients or prolonged degraded states. When steady-state conditions are defined upfront, baselines are repeatable, and recovery is verified with both SLIs and business data, the team has a solid basis for evaluating reliability across load tests, soak runs, and fault injection.
