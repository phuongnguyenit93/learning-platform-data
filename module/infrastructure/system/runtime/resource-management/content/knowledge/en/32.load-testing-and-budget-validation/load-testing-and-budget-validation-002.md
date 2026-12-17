# Measuring Baselines After Warm-Up and Fixing Comparison Conditions

A baseline is a set of measurements representing an application's behavior under a well-defined workload and environment. It serves as a reference point for comparing code changes, JVM flags, container limits, connection pools, queues, or dependencies. A reliable baseline must be measured after warm-up, once the system has remained in a steady state long enough, and comparison conditions must stay consistent across runs.

If measured immediately after startup, metrics may reflect class loading, JIT compilation, cold caches, connection creation, and initial allocations rather than steady-state behavior. If a subsequent run uses a different dataset, concurrency, CPU quota, or dependency, result differences cannot be attributed solely to the change under test. Therefore, workload, environment, warm-up criteria, measurement window, metrics, and repeatability procedures must be defined in advance.

## 1. What Questions Does a Baseline Answer?

A good baseline answers:
- For a specific workload, how much throughput does the service achieve?
- What are p50/p95/p99 latency and the error ratio?
- How are CPU, heap, allocation, GC, direct memory, and threads utilized?
- Do connection pools, executors, and queues experience saturation?
- What is the resource usage per request or per transaction?
- How much do results vary between runs?
- Which metrics does a new change improve or degrade, and with what confidence?

A baseline is not a fixed number across all environments. It is tied to the application version, configuration, dataset, traffic mix, topology, and measurement time. When any of these factors change significantly, a new baseline must be recorded or the comparison marked as non-equivalent.

### 1.1. Baseline vs. Capacity Test

| Test type | Objective | Key output |
| --- | --- | --- |
| Baseline | Record behavior under selected standard conditions | Throughput, latency, errors, and resource footprint |
| Load test | Verify application at an expected load level | SLOs and resource behavior under load |
| Stress test | Find limits when pushing load past expected levels | Saturation point, failure mode, recovery |
| Capacity test | Find maximum load meeting SLOs and resource budgets | Sustainable throughput/capacity |
| Soak test | Run load long enough to uncover cumulative trends | Leaks, drift, pool/queue growth, degradation |

A baseline can be measured at a representative load level and then used as a reference point for load/capacity tests. Do not confuse a baseline at a modest workload with the system's maximum capacity.

## 2. Fixing Comparison Conditions Before Running

Before running a benchmark, record a test manifest. The manifest describes which factors must remain constant and which are allowed to change.

### 2.1. Application Version and Runtime

Fix:
- Git commit or artifact digest.
- Build profile and compiler options.
- JDK vendor, version, and build number.
- JVM flags: heap, GC, JIT, container support, direct memory, stack size.
- Framework/library versions.
- Native libraries, agents, and profilers.
- Feature flags and application configuration.
- Logging level and telemetry instrumentation.

Do not compare two builds if one has heavier debug logging or profiling enabled without explicitly noting it. Instrumentation changes alone can alter the baseline.

### 2.2. Infrastructure and Resource Limits

Record:
- CPU model/architecture and available core count.
- Container CPU requests/limits and cgroup quota.
- Container memory requests/limits.
- JVM heap max and key native caps.
- OS/kernel and cgroup version.
- Pod/VM instance type, node class, and storage.
- Network path, bandwidth, and latency.
- Number of replicas and autoscaling policy.
- File descriptor/PID limits.
- Placement/affinity and co-location with other workloads.

CPU quota, noisy neighbors, or node memory pressure can change results even when code is unchanged. When running on Kubernetes, fix resource requests/limits and replica count during comparisons; if autoscaling is intentionally enabled, explicitly document the policy and observe replica count over time.

### 2.3. Dataset and Data State

Fix:
- Dataset snapshot/version.
- Table/index/cache sizes.
- Key distribution and payload sizes.
- Read/write/update/delete ratio.
- Data skew and hot keys.
- Cache state: cold, warm, or preloaded.
- Database schema, indexes, and statistics.
- Message backlog and partition assignment.
- File size/distribution if the workload uses files.

The same row count does not guarantee the same workload if key distribution, index selectivity, or cache hit ratio differs. Use reproducible snapshots or fixtures.

### 2.4. Workload and Traffic Mix

Record:
- Request/operation mix.
- Payload size distribution.
- Arrival rate or concurrency.
- Think time if applicable.
- Burst pattern and ramp profile.
- Read/write ratio.
- Authentication/session behavior.
- Retry policy.
- Connection reuse/keep-alive.
- Tenant/partition distribution.

Use the same workload script and seed. Do not modify the load generator between two runs without creating a new test version.

### 2.5. Dependencies and Network

Record:
- Database version, pool size, query plans, and dataset.
- HTTP dependency version/configuration.
- Broker version, partition count, consumer group, and prefetch.
- Cache configuration and hit ratio.
- DNS/TLS/connect behavior.
- Network latency and packet loss.
- Dependency rate limits or quotas.
- Test doubles/stubs if any.

If dependencies are shared with other workloads, results can be noisy. Prefer isolated environments or measure background load to understand interference levels.

## 3. Test Manifest: Saving Conditions for Reproducibility

A manifest enables others to repeat the exact measurement. Example:

~~~yaml
run_id: baseline-api-2026-12-05-a
application:
  artifact: sha256:example-digest
  commit: 4f8c2a1
  jdk: "21.0.x"
  flags_profile: "prod-baseline-v3"
infrastructure:
  cpu_limit: "2"
  memory_limit: "2Gi"
  replicas: 2
  node_class: "compute-standard"
dataset:
  snapshot: "orders-fixture-v7"
  records: 500000
  cache_state: "warm"
workload:
  profile: "checkout-mix-v4"
  arrival_rate_per_second: 120
  duration: "15m"
  payload_profile: "p50-2KiB-p95-16KiB"
warmup:
  minimum_duration: "5m"
  steady_state_window: "2m"
measurement:
  duration: "15m"
  repetitions: 5
~~~

The values above are illustrative only. An actual manifest should also include dependency versions, query mix, load generator version, clock/timezone, scrape interval, measurement labels, and test operator.

### 3.1. Do Not Store Secrets in the Manifest

The manifest should store secret reference names or version identifiers—never passwords, tokens, private keys, or connection strings containing credentials. You can store a config digest to confirm identical configuration without exposing sensitive values.

### 3.2. Versioning the Workload

Version the load scenarios, data, and scripts. A small change in request mix or payload size can significantly alter CPU, allocation, and database work.

## 4. What Is Warm-Up?

Warm-up is the phase of running the workload before starting measurement so the system completes startup activities and reaches a near-steady state.

In Java, startup/warm-up may include:
- Class loading and verification.
- JIT compilation and code cache population.
- Framework initialization and dependency injection.
- Connection pool creation.
- DNS/TLS/session establishment.
- Cache population.
- Lazy initialization.
- Allocator arena/chunk growth.
- GC adaptation to allocation patterns.
- Loading configuration and metadata.

If measured too early, latency and CPU may be higher or lower than steady state depending on startup activities. Define warm-up using both a minimum duration and stability criteria, rather than just waiting a fixed amount of time.

### 4.1. Warm-Up Duration Is Not a Universal Number

A small application may stabilize within a few minutes; an application with many routes, JIT-heavy code, large caches, or large connection pools may take longer. Warm-up duration must be determined through observation and kept consistent across comparisons.

### 4.2. Warm-Up Must Use a Representative Workload

If only the health endpoint is called, JIT and caches for the main execution paths will not be warmed up. Use the same request mix or a warm-up profile close to the measured workload. If there are rare but important routes, include them in warm-up in a controlled manner.

### 4.3. Do Not Include Warm-Up in Measurements

Clearly separate:
1. Startup.
2. Warm-up.
3. Steady-state validation.
4. Measurement.
5. Cooldown/cleanup.

Retain metrics throughout the entire process to understand when warm-up ended, but mark the measurement window separately. Do not delete warm-up data from the record; simply exclude it from steady-state baseline results.

## 5. Determining Steady State After Warm-Up

Steady state is the period during which key metrics fluctuate within a normal range without continuous upward or downward trends, and the workload has reached the target level.

No single metric defines steady state. Monitor multiple signals:
- Stable throughput/arrival rate.
- Stable request mix and payload distribution.
- Latency no longer showing a downward trend from JIT/cache warm-up.
- Stable CPU usage and throttling.
- Allocation rate stable relative to the workload.
- Post-GC heap occupancy not steadily increasing.
- GC frequency/pause showing no drift trend.
- Connection pool active/idle and pending counts stable.
- Executor queue depth/age not continuously growing.
- Stable cache hit ratio.
- Stable dependency latency and error rate.

### 5.1. Using Stability Windows

You can divide time into windows, such as 1–2 minutes each, and compare:
- Mean/median throughput.
- p95 latency.
- CPU cores consumed.
- Allocation bytes/second.
- Post-GC heap occupancy.
- Queue depth/oldest age.
- Connection acquire p95.

If values vary slightly around the baseline with no significant slope across several consecutive windows, measurement can begin.

Stability thresholds must be defined per workload. For example, requiring throughput across three consecutive windows to stay within ±3% and p95 to show no significant downward trend. This is an example policy, not a rule applicable to every service.

### 5.2. Do Not Wait for Queues to Reach Zero if Steady Backlog Is Valid

In streaming systems or continuous consumers, queues may maintain a normal backlog. What must be checked is that queue depth/age does not grow uncontrollably and arrival rate balances completion rate. Steady state does not mean all queues must be empty.

### 5.3. GC Should Stabilize Across Cycles

It is not strictly necessary to force a Full GC before measuring. A Full GC alters heap state, pauses, and cache locality, making conditions unlike production. Instead:
- Run long enough to observe multiple representative GC cycles.
- Compare post-GC live sets.
- Track allocation and promotion.
- Record the collector and flags.
- Do not call `System.gc()` merely to make heap usage look low before a baseline.

### 5.4. When Steady State Is Not Reached

If throughput, queue age, memory, or latency continues to drift:
- Check whether the load generator is ramping steadily.
- Check whether caches are still warming up.
- Check GC or compilation activity.
- Check dependency throttling.
- Check autoscaling/replica changes.
- Check for memory leaks or queue backlog.
- Stop the run and document that steady state was not reached; do not cherry-pick a favorable slice as the baseline.

## 6. Open Workload vs. Closed Workload

How load is generated affects latency and saturation results.

### 6.1. Closed Workload

A closed workload maintains a fixed number of clients/concurrency. A client typically sends a request, waits for a response, and then sends the next request.

Advantages:
- Easy to simulate concurrent user counts.
- Easy to control concurrency.
- Suitable for certain interactive workloads.

Limitations:
- When the service slows down, clients automatically reduce their request sending rate.
- Arrival rate drops with response time.
- Can mask saturation and cause coordinated omission.

### 6.2. Open Workload

An open workload emits requests according to an arrival rate independent of server response time, e.g., 100 requests/second.

Advantages:
- Simulates incoming traffic at a predetermined rate.
- Detects backlog and saturation when the service cannot keep up.
- Suitable for testing capacity by arrival rate.

Limitations:
- Requires bounding pending requests and load generator memory.
- When the service slows down, client-side backlog can grow.
- Requires a policy for when the generator cannot maintain the exact arrival rate.

### 6.3. Choosing the Appropriate Model

| Question | Suggested model |
| --- | --- |
| How many concurrent users with think time? | Closed workload |
| Can the system handle 500 requests/second? | Open workload |
| Do queues grow when arrival exceeds service rate? | Open workload |
| Session-based interaction where users wait for responses? | Closed workload or hybrid |
| Need to test overload behavior? | Open workload with rate ramp |

Explicitly state the model in the manifest. Do not compare open-load and closed-load results as equivalent conditions.

### 6.4. Avoiding Coordinated Omission

Coordinated omission occurs when a load generator sends the next request only after the previous request completes. When the server slows down, the generator also sends fewer requests, causing the histogram to miss the period during which requests should have arrived and waited.

Mitigations:
- Use open-loop/`constant-arrival-rate` when the goal is to test arrival rate.
- Choose tools with coordinated omission correction if using closed-loop.
- Record scheduled time and actual start time.
- Separate client-side queue delay inside the load generator from service latency.
- Verify whether the generator maintained the target arrival rate.

Do not trust latency histograms alone if the generator was bottlenecked or failed to emit full load.

## 7. Fixing Load and the Load Generator

The load generator is also a system with CPU, memory, network, and connection limits.

Monitor:
- CPU utilization and throttling.
- Memory and GC.
- Network throughput.
- Open sockets and ephemeral ports.
- Active/pending virtual users.
- Requests scheduled vs. actually sent.
- Client-side queue.
- Client errors/timeouts.
- Connection reuse.
- DNS/TLS behavior.

If the generator hits 100% CPU or network saturation, the server may appear to be handling less load than targeted. Use dedicated generators or multiple verified-capacity generators.

### 7.1. Do Not Co-Locate the Generator on the Same Node if It Causes Interference

If the load generator and server share a node, they compete for CPU, memory, network, and disk. Use separate topology or fixed placement to reduce noise. If the goal is to test node-level contention as well, explicitly record that as part of the scenario.

### 7.2. Verifying Actual Target Arrival Rate

Compare:
- Target scheduled rate.
- Actual request start rate.
- Server received rate.
- Completed rate.
- Error/retry rate.
- In-flight requests.

If the actual start rate is lower than the target, the results do not represent the intended load. Do not treat low completed request counts as the server's throughput limit if the generator did not send enough load.

## 8. Baseline Metric Set for Runtime Resources

A baseline should capture both performance and resource footprint. At minimum, the following groups are needed.

### 8.1. Throughput and Latency

- Requests/operations per second.
- Completed throughput.
- p50/p90/p95/p99 latency.
- Error ratio by error type.
- Timeout/retry ratio.
- Queue wait and dependency latency.
- Payload size distribution.

Do not save only average latency. Tail latency often reflects pool wait, GC pauses, lock contention, and queue saturation.

### 8.2. CPU

- Process/container CPU seconds and cores consumed.
- CPU quota utilization.
- Throttled periods/time.
- Runnable thread count.
- CPU profile/hot methods when needed.
- CPU per request/transaction.

CPU per operation:

~~~text
CPU cost per operation
    = CPU seconds consumed / completed operations
~~~

Compare within the same measurement window and under the same workload. If completed operations are near 0 or retry amplification occurs, the ratio must be interpreted carefully.

### 8.3. Heap and GC

- Heap used/committed/max.
- Post-GC live set.
- Allocation bytes/second.
- GC count and pause duration.
- Full/concurrent cycle counts by collector.
- Promotion rate.
- GC CPU or mutator utilization if available.

Do not use instantaneous heap used to conclude a leak. Record both post-GC trends and allocation rates.

### 8.4. Off-Heap and Native

- Direct/mapped buffer pool bytes.
- Native Memory Tracking categories if enabled.
- Process RSS.
- Container cgroup memory usage/limit.
- Native allocation failures.
- Netty allocator active/reserved metrics if used.
- Memory headroom.

Heap can remain stable while direct/native memory grows. The baseline must store both JVM and cgroup views.

### 8.5. Threads, Executors, and Queues

- Live platform thread count.
- Virtual thread count if applicable.
- Executor active/max workers.
- Queue depth/remaining capacity.
- Queue wait p95/p99 and oldest age.
- Rejected tasks.
- Blocked/runnable/waiting threads.
- Semaphore waiters.
- Task completion rate.

### 8.6. Files, Sockets, and Connection Pools

- Open file descriptor count/limit.
- Socket count and state distribution.
- Connection pool active/idle/max.
- Pending acquisitions.
- Acquire latency p95/p99.
- Connection lease duration.
- Connect/reset/timeout errors.
- FD/socket growth rate.

### 8.7. Dependencies and Data Plane

- Database query latency and throughput.
- Connection pool wait.
- HTTP dependency latency/errors.
- Broker lag/unacked/prefetch.
- Cache hit/miss/eviction.
- Storage/network throughput.
- Retry rate and circuit breaker state.

If a dependency is the bottleneck, the application CPU baseline may be low even while end-to-end latency is high.

## 9. Measurement Windows and Repeated Runs

Once steady state is confirmed, begin a measurement window of fixed duration.

Example:
- Minimum warm-up of 5 minutes.
- Steady-state confirmation across 3 consecutive windows.
- Measurement for 15 minutes.
- Cooldown for 2 minutes.
- Repeat 5 times.

This is only a template. Choose durations long enough to cover GC cycles, periodic tasks, cache behavior, and workload patterns.

### 9.1. Why Are Repetitions Needed?

A single run can be affected by:
- Node noisy neighbors.
- Remaining JIT compilation.
- Background compaction/backups.
- Network jitter.
- GC timing.
- Cache variation.
- Dependency contention.
- Scheduler placement.

Running multiple times helps estimate variance. If results shift sharply across runs, either the baseline is not yet stable enough or the environment is not sufficiently controlled.

### 9.2. Number of Runs

You can start with at least 3–5 independent runs for standard benchmarks. For results close to SLO thresholds or with high variance, more runs are needed. No fixed number guarantees statistical confidence; decide based on variability and the minimum change you need to detect.

### 9.3. Resting Between Runs

After a run:
- Stop the load generator.
- Wait for background queues/cleanup to return to the defined state.
- Restore cache/data state according to the test plan.
- Check that processes/Pods have no lingering drift.
- Ensure databases/brokers have no leftover backlog from the previous run.
- Record cooldown duration.

Do not clear caches or restart between runs if the production scenario requires continuously warm caches. What matters is applying the same policy across all runs.

### 9.4. A/B Execution Order

When comparing builds A and B, run them in alternating or randomized order to reduce time and environment bias, such as A-B-B-A or random order. Do not always run A in the morning and B when shared dependencies are busier.

If possible, run on two equivalent environments or use canary/paired runs with the same fixture.

## 10. Statistical Aggregation and Quantifying Variability

Do not store just a single mean value. For each metric, record:
- Median across runs.
- Min/max or range.
- Standard deviation or coefficient of variation.
- Confidence intervals when appropriate.
- p50/p95/p99 within each run.
- Actual request/sample count.
- Outliers and known causes.

### 10.1. Coefficient of Variation

CV is the standard deviation divided by the mean:

~~~text
CV = standard deviation / mean
~~~

A low CV indicates relatively low variability; a high CV indicates substantial run-to-run noise. CV is unsuitable when the mean is near 0 or the distribution has unusual properties; in such cases use median, IQR, or robust statistics.

### 10.2. Do Not Average p99s

Per-run p99 values should not be summed and divided to produce an overall p99. If raw observations or compatible histogram buckets are available, aggregate distributions according to proper semantics. If only per-run quantiles exist, report the median/range of per-run p99s and explicitly state that it is an inter-run statistic, not a pooled p99.

### 10.3. Confidence Intervals and Sample Size

p99 latency requires enough requests to be meaningful. With 100 requests, p99 depends almost entirely on a single tail observation and is highly unstable. Increase measurement duration or traffic sample so tail percentiles have sufficient data.

You can bootstrap confidence intervals for median/mean or use statistical methods suited to the distribution. Do not report false precision when sample size is low.

### 10.4. Comparing Relative Changes

Example:
~~~text
relative change
    = (candidate - baseline) / baseline × 100%
~~~

For latency where lower is better, a negative value is an improvement. For throughput where higher is better, a positive value is an improvement. Always state the favorable/unfavorable direction of the metric.

## 11. Controlling Factors That Invalidate Comparisons

### 11.1. Autoscaling and Replica Count

Scale-out increases total capacity and can lower latency; scale-in increases load per replica. If the baseline is meant to compare a single instance, fix the replica count. If you want to test autoscaling, treat the policy, trigger, stabilization window, and max replicas as part of the workload scenario.

### 11.2. CPU Throttling and Node Contention

Record quotas and throttled time. A run with higher throttling than another cannot have its CPU efficiency directly compared without normalizing or explaining the difference.

### 11.3. GC and Heap State

Fix the JDK, collector, heap flags, and warm-up. Do not force `System.gc()` between runs to create an empty heap if production does not do so. Record post-GC live set and GC events to understand state.

### 11.4. Cache State

Clearly distinguish:
- Cold cache: empty cache after restart/flush.
- Warm cache: cache populated via warm-up workload.
- Production-like cache: state built from snapshots or traffic replay.

Never compare a cold-cache baseline against a warm-cache candidate.

### 11.5. Database Plans and Background Jobs

Query plans can change due to statistics, parameter distributions, or indexes. Background vacuum/compaction/backup jobs can alter latency. Record DB version, plan hashes, and background activity if they affect the workload.

### 11.6. Telemetry Overhead

JFR, profilers, verbose logging, high-cardinality metrics, and tracing can increase CPU/memory usage. Fix the instrumentation profile across runs. If measuring telemetry overhead, treat that as a separate experiment.

## 12. Baselines by Workload Type

### 12.1. CPU-Bound

- Warm up code paths so JIT reaches steady state.
- Fix CPU quota and core placement if applicable.
- Use identical inputs/data.
- Measure operations/second and CPU seconds/operation.
- Monitor allocation and GC so the benchmark does not end up measuring only GC.
- Verify the load generator does not become the bottleneck.

### 12.2. I/O-Bound

- Fix dependencies, network path, and connection pools.
- Warm up connections/TLS/DNS according to the exact scenario.
- Measure acquire wait, remote latency, and local queue wait separately.
- Maintain identical concurrency/arrival rate.
- Monitor connection reuse and retries.

### 12.3. Memory/GC-Bound

- Use identical dataset/payload distributions.
- Run long enough across multiple GC cycles.
- Record allocation rate and post-GC live set.
- Monitor direct/native and cgroup memory.
- Do not measure only heap used at the end of the run.

### 12.4. Queue/Streaming Workload

- Fix partition count, prefetch, consumer count, and initial backlog.
- Measure arrival rate, completion rate, lag, oldest age, and bytes.
- Run long enough to observe backlog equilibrium.
- Do not require queue depth of 0 if a steady backlog is normal.

### 12.5. Mixed Workload

- Fix request class proportions.
- Fix tenant/key distribution.
- Measure latency per operation class.
- Monitor resource contention across CPU, DB, HTTP, and background tasks.
- Measure fairness and starvation, not only total throughput.

## 13. Baseline Report

A baseline report should follow a consistent structure:

| Group | Content |
| --- | --- |
| Identity | Run ID, commit, artifact digest, date and time |
| Runtime | JDK, JVM flags, framework, collector |
| Infrastructure | CPU/memory quota, node, replicas, OS/cgroup |
| Dataset | Snapshot, size, cache state, key/payload distribution |
| Workload | Model, arrival rate/concurrency, mix, duration |
| Warm-up | Duration, steady-state criteria, and time reached |
| Measurement | Start/end, repetitions, sample count |
| Performance | Throughput, p50/p95/p99, error/retry ratio |
| CPU | Cores consumed, throttling, CPU/op |
| Memory | Heap, post-GC live set, direct/native, RSS/cgroup |
| Runtime resources | Threads, FDs, sockets, pools, queues |
| Dependencies | DB/HTTP/broker/cache latency and saturation |
| Variability | Median, range, CV/CI, and outliers |
| Decision | Baseline accepted/rejected and rationale |

### 13.1. Example Baseline Results

| Metric | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Throughput (req/s) | 118 | 121 | 119 | 119 |
| p95 latency (ms) | 142 | 139 | 145 | 142 |
| p99 latency (ms) | 280 | 271 | 291 | 280 |
| CPU cores consumed | 1.32 | 1.35 | 1.34 | 1.34 |
| Allocation (MiB/s) | 84 | 86 | 83 | 84 |
| Post-GC heap (MiB) | 410 | 414 | 412 | 412 |
| Pool pending (avg) | 0 | 0 | 1 | 0 |

Figures are illustrative examples. Do not infer statistical significance from just three runs; consider sample count, variance, and the magnitude of change to detect.

## 14. Baseline Acceptance Criteria

A baseline can be accepted when:
- The manifest is complete and reproducible.
- Warm-up finished according to defined criteria.
- No deployment/config changes occurred during the measurement window.
- Target load was fully delivered.
- The load generator was not saturated.
- Replica count and dependency state matched the scenario.
- Metrics have no significant missing intervals.
- No known background incidents caused interference.
- Run-to-run variance is within acceptable thresholds or explained.
- Sample size is sufficient for the percentiles/SLOs being evaluated.

If criteria are not met, mark the run invalid or inconclusive and record the reason. Do not exclude outliers solely because the result looks bad; exclude only when a proven, documented out-of-scope cause occurred.

## 15. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Measuring right after startup | JIT/cache/connection warm-up skews the baseline | Separate warm-up and measurement |
| Warming up only with the health endpoint | Main code paths remain cold | Use a representative workload |
| Waiting only a fixed number of minutes | Metrics may still be drifting | Check steady-state metrics |
| Using different datasets | Cache/query selectivity changes | Use versioned snapshots/fixtures |
| Changing CPU quota or replica count | Capacity differs | Fix them or record as a separate scenario |
| Comparing open and closed workloads | Arrival behavior differs | Use the same load model |
| Bottlenecked load generator | Server receives insufficient load | Measure generator and actual arrival rate |
| Coordinated omission | Tail latency is underestimated | Open-loop or correction |
| Running only once | Environmental noise dominates | Repeated runs |
| Averaging p99s | Incorrect quantile aggregation | Merge histograms or report per-run distribution |
| Forcing Full GC before measurement | Heap state is not production-like | Measure natural post-GC trends |
| Ignoring telemetry overhead | Compares different instrumentation profiles | Fix profiling/metrics profiles |
| Cherry-picking outlier removal | Biased results | Predefined run-exclusion rules |
| Not saving the manifest | Cannot reproduce | Version test conditions |

## 16. Post-Warm-Up Baseline Measurement Checklist

- [ ] Record commit/artifact digest and JDK/runtime versions.
- [ ] Record JVM flags, GC, heap, and native caps.
- [ ] Fix CPU/memory requests-limits, replicas, and node class.
- [ ] Fix dataset, cache state, and dependency configuration.
- [ ] Version workload script, seed, and payload distribution.
- [ ] Choose open/closed workload matching the objective.
- [ ] Verify load generator has sufficient capacity.
- [ ] Define warm-up workload and minimum duration.
- [ ] Define steady-state criteria across multiple metrics.
- [ ] Separate startup, warm-up, measurement, and cooldown.
- [ ] Measure throughput, latency percentiles, and error/retry ratio.
- [ ] Measure CPU/quota/throttling and CPU per operation.
- [ ] Measure heap, post-GC live set, allocation, GC, and native memory.
- [ ] Measure threads, executors, queues, FDs, sockets, and connection pools.
- [ ] Fix telemetry/profiling and scrape settings.
- [ ] Run sufficient repetitions and record variance.
- [ ] Save raw results, manifest, and measurement window.
- [ ] Predefine invalid/outlier criteria.
- [ ] Accept baseline only when steady state and target load are confirmed.

A reliable baseline starts with reproducible conditions, not a pretty chart. Warm up with a representative workload, confirm steady state using throughput, latency, allocation, GC, queue, and dependency metrics, and only then open the measurement window. Keep code, runtime, resources, dataset, cache, load model, and telemetry fixed; repeat runs and report both medians and variability. That way, performance changes can be evaluated on the same footing, and environmental differences will not be mistaken for application improvements or regressions.
