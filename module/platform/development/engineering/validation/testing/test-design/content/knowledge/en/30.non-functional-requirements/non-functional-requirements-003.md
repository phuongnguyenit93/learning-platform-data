# Selecting Thresholds, Durations, and Environments by Objective

## Objective

A non-functional test result is meaningful only when the team knows what it is measuring, which conditions count as passing, and how closely the measurement represents real-world usage. The same system might achieve target median latency while remaining slow for requests in the distribution tail; handle short bursts well while degrading after hours; or reach high throughput against a powerful load generator yet fail on production infrastructure.

Three decisions must be designed together:

1. **Measurement threshold:** which value separates pass from fail, for which metric, and at what load level.
2. **Measurement duration:** how long to run warm-up, steady-state measurement, degradation observation, or recovery verification.
3. **Measurement environment:** what hardware, software, data, network, dependency, and background load configurations fit the objective.

Getting any one of the three wrong can yield false conclusions even when measurement tools work accurately. For instance, a latency threshold without an accompanying load cannot be properly interpreted; too short a duration misses memory leaks; an environment smaller than production can shift bottlenecks. Therefore, each test case must specify its objective, workload, metric, threshold, duration, environment, and decision rules.

Within VALIDATION_TESTING_TEST_DESIGN, this lesson explains how to turn non-functional requirements into measurable criteria; select percentiles, throughput, error rates, and resource metrics; design durations for benchmark, load, stress, spike, soak, and capacity tests; choose representative environments; control measurement noise and reliability; and provide examples and traceability templates so results are repeatable and explainable.

## 1. Starting from Quality Objectives

Do not pick thresholds before defining the objective. A metric suitable for one objective may be insufficient for another.

### 1.1. Distinguishing Objective, Metric, and Threshold

- **Objective:** what users or the system must achieve, e.g., the search page responds quickly during peak hours.
- **Metric:** the observed quantity, e.g., p95 latency of search requests.
- **Threshold:** the acceptance condition, e.g., p95 does not exceed 500 ms at 300 requests/second.
- **Measurement conditions:** workload, environment, data, duration, and collection method.
- **Decision rules:** how to handle missing samples, measurement errors, warm-up, confidence intervals, and threshold breaches.

A sentence like "the system must be fast" is not a test criterion. A measurable statement is: "At 300 requests/second with a representative query distribution, the p95 response time of the search endpoint does not exceed 500 ms over a 20-minute steady-state window, with an error rate below 0.5%."

The numbers in this example merely illustrate phrasing. Actual thresholds must come from requirements, SLOs, production data, or product owner decisions.

### 1.2. Identifying Who Needs the Measurement Results

Thresholds can inform different decisions:

- Product owners verify user experience.
- SREs evaluate SLOs, error budgets, and operability.
- Engineering verifies a change does not regress performance.
- Security evaluates anti-abuse limits or response times.
- Capacity planning forecasts infrastructure sizing.
- Release owners decide whether release criteria are met.

Each decision requires different metrics and levels of evidence. Internal benchmarks can detect relative regressions; release gates generally require clearer load, environment, and reliability conditions.

### 1.3. Distinguishing Target, Limit, and Alert Thresholds

- **Target:** the desired quality goal to achieve.
- **Limit:** a hard boundary beyond which errors or contract violations may occur.
- **Alert threshold:** the level that triggers operational alerts.
- **Test pass threshold:** the rule used to pass or fail a test run.

These values can differ. Alert thresholds may be set earlier than hard limits to give operations teams time to respond. Test pass thresholds may include margins to account for measurement noise.

## 2. Turning Non-Functional Requirements into Measurable Criteria

A measurable requirement must specify the subject, conditions, metric, threshold, and time interval.

### 2.1. Requirement Sentence Structure

You can use this structure:

~~~text
Under [workload and environment conditions],
[subject/journey] must achieve [metric] <= [threshold]
over [measurement window], with [additional conditions].
~~~

Example:

~~~text
In a staging environment with production-equivalent configuration,
the order creation API must keep p95 latency <= 700 ms at 120 requests/second,
with error rate < 0.2% over a 15-minute steady state.
~~~

### 2.2. Fields to Clarify

- Component or journey being measured.
- Request type or user group.
- Concurrent load, arrival rate, or target throughput.
- Metric and unit.
- Threshold, comparison operator, and whether boundaries are inclusive.
- Warm-up duration and measurement window.
- Environment, configuration, and dependencies.
- Input data and size distribution.
- Error, retry, and timeout conditions.
- How outliers are excluded or handled.
- Number of runs and aggregation rules.

### 2.3. Do Not Use One Threshold for All Request Groups

Cache-read APIs, large report queries, and transaction writes have different costs. Lumping them into one aggregate metric can allow slow requests to be masked by high volumes of fast requests.

Group by journey, endpoint, payload size, tenant, query type, or priority tier. Thresholds must tie to business-meaningful groups.

### 2.4. Defining Exact Start and End Points

Latency can be measured from when:

- Client begins sending the request.
- Gateway receives the full request.
- Application begins processing.
- Database query begins.

End points can also be when the server sends the first byte, sends the last byte, or when the client receives and parses the response. These measurements are not equivalent.

Explicitly document the measurement boundary to enable fair comparisons across tools, environments, and versions.

## 3. Selecting Metrics Aligned with Objectives

No single metric represents non-functional quality.

### 3.1. Latency

Latency is the time an operation takes to complete within the chosen boundary. For user experience, end-to-end latency may be needed. For diagnosis, measure gateway, application, database, and dependencies separately.

Record units, start/end points, and timeout handling. Timed-out requests must not be omitted from latency statistics as if they never happened.

### 3.2. Percentiles

Percentiles describe quantiles of the latency distribution:

- p50 is the median.
- p90 is the level not exceeded by 90% of samples.
- p95 is the level not exceeded by 95% of samples.
- p99 reflects the slower tail.
- p99.9 can be useful for very high-volume systems, provided sample counts are sufficient.

Do not substitute averages for percentiles when the goal is tail experience. A small number of very slow requests can be masked by the mean.

### 3.3. Throughput and Arrival Rate

- **Throughput:** number of completed operations per unit time.
- **Arrival rate:** rate at which requests enter the system.
- **Concurrency:** number of operations active simultaneously.

These three quantities are related but not interchangeable. When the system slows down, throughput can fall while arrival rate stays flat and queued requests climb.

### 3.4. Error Rate

Error rate requires defining which errors count:

- HTTP 4xx or only 5xx.
- Client-side timeouts.
- Valid business rejections.
- Dependency failures.
- Dropped or unaccepted requests.
- Retries that eventually succeed after failed attempts.

Do not merge valid business rejections into system errors if measuring service reliability. Report each category separately if needed.

### 3.5. Resource Metrics

Resource metrics can include:

- CPU utilization and throttling.
- Resident memory, heap, allocation, and garbage collection.
- Disk IOPS, throughput, and latency.
- Network bandwidth, retransmissions, and connection counts.
- Threads, workers, queue depth, and pool saturation.
- Database connection pools, lock waits, and cache hit ratios.

Resource metrics explain bottlenecks and headroom. Low CPU alone does not prove remaining capacity if blocked by a database or external dependency.

### 3.6. Reliability and Availability

For reliability, measure operation success rates, errors per total operations, recovery time, and invariant preservation after faults. Availability requires defining whether the service is considered usable under each condition.

One short test cannot prove long-term availability. Combine fault, failover, and recovery tests with operational data.

## 4. Choosing Percentiles and Sample Sizes

Tail percentiles require sufficiently large sample sizes. With only a few hundred requests, p99 is essentially determined by the last few observations and fluctuates heavily.

### 4.1. Sample Size Affects Interpretation

With N samples, p99 leaves roughly 1% of samples in the upper tail. When N is small, tail samples are scarce. For example, 1,000 requests yield only around 10 samples above p99; that may be insufficient to stably evaluate a strict threshold.

Choose sample size based on:

- Percentile to evaluate.
- System variance.
- Difference magnitude to detect.
- Desired confidence level.
- Execution cost and time.

### 4.2. Always Report Sample Counts

Each percentile result should include:

- Valid request count.
- Timeout and error counts.
- Measurement window.
- Load profile.
- System version and environment configuration.

Never report p99 alone without N and measurement conditions.

### 4.3. Confidence Intervals and Variance

When release decisions hinge on small differences, examine confidence intervals or run multiple independent trials. Do not declare a regression from minor fluctuations within normal noise.

Bootstrap or appropriate statistical methods can estimate confidence intervals for percentiles. Methods must be chosen and documented beforehand; do not switch methods after seeing results.

### 4.4. Avoid Comparing Percentiles Across Different Sample Groups

Comparing p95 from a 10,000-request run with p95 from a 300-request run can be misleading. Keep workloads, sample counts, and measurement windows comparable. If impossible, state the limitation explicitly.

### 4.5. Do Not Discard Outliers Arbitrarily

Outliers may be environmental noise, or they may be real product issues needing detection. Exclude samples only under predefined measurement rules, such as load-generator faults. Report excluded sample counts and reasons.

## 5. Selecting Thresholds by Objective and Risk

Thresholds can come from multiple sources, but authoritative sources must be clear.

### 5.1. Threshold Sources

- Requirements or acceptance criteria.
- Approved SLOs/SLAs.
- Production baselines.
- User research or UX budgets.
- Capacity planning.
- Dependency contracts.
- Applicable regulations or standards.
- Internal targets for regression detection.

If no authoritative threshold exists, label it as a proposed baseline requiring confirmation rather than presenting it as an agreed commitment.

### 5.2. Absolute vs. Relative Thresholds

**Absolute thresholds** set concrete bounds, e.g., p95 under 500 ms. They fit when product goals or SLOs exist.

**Relative thresholds** compare against a baseline, e.g., throughput drops no more than 5% from the baseline in the same environment. They fit regression detection when no absolute target exists yet.

Relative thresholds require stable baselines and identical measurement conditions. If the baseline is already slow or buggy, maintaining baseline performance does not mean the product meets quality standards.

### 5.3. Using Sensible Margins

If the target is p95 at most 500 ms, a team may set an internal warning at 450 ms to preserve buffer. Margins should reflect variance, headroom, and risk; do not arbitrarily loosen targets just to make tests pass.

### 5.4. Combined Thresholds

A system passes only when multiple conditions hold simultaneously:

~~~text
p95 latency <= 500 ms
AND error rate < 0.5%
AND throughput >= 300 requests/second
AND no invariant violation
~~~

Do not let attractive latency mask high error rates or low throughput. Specify which conditions are hard gates and which are diagnostic only.

### 5.5. Load-Bound Thresholds

Latency must be tied to load level. p95 of 300 ms at 20 requests/second does not prove the system achieves p95 of 300 ms at 500 requests/second.

Design multiple load points if the goal is to map a capacity curve or saturation zone. Select load levels based on production profiles and projected growth.

## 6. Choosing Durations: Warm-Up, Steady State, and Observation Windows

Run durations must match the phenomena being observed.

### 6.1. Warm-Up

Warm-up brings the system to a representative state before measurement. It may cover:

- JIT compilation.
- Cache population.
- Connection pool initialization.
- Database buffer/cache warm-up.
- Autoscaling and service discovery.
- Load generator connection initialization.

Exclude warm-up from the measurement window when the goal is steady-state performance. However, if cold start is a requirement to test, measure cold-start behavior separately rather than ignoring it.

### 6.2. Steady-State Window

After warm-up, measure over a period long enough to gather sufficient samples and observe variance. The window should exceed relevant operational cycles, such as batch jobs, cache refreshes, or autoscaling if they affect metrics.

### 6.3. Duration Depends on Objective

| Objective | Test Type | Typical Duration Considerations |
|---|---|---|
| Comparing small function speeds | Microbenchmark | Multiple iterations after warm-up |
| Checking latency/throughput at expected load | Load test | Warm-up plus steady state with sufficient samples |
| Finding saturation points | Stress/capacity test | Step load upward, holding each step until stable |
| Checking sudden load surges | Spike test | Pre-spike, during spike, and recovery |
| Detecting leaks or cumulative degradation | Soak test | Multiple hours or longer per resource cycles |
| Checking failover and recovery | Resilience test | Pre-fault, incident, switchover, and recovery |

Durations are design guidelines, not rigid constants. Base choices on objectives, system cycles, and execution costs.

### 6.4. Do Not Pick Durations by Habit Alone

Running every performance test for 5 minutes may be excessive for a microbenchmark yet far too short for memory leaks, cache churn, or token/session expiration. Identify the phenomena to surface and their time scales.

## 7. Choosing Performance and Endurance Test Types

### 7.1. Microbenchmark

Measures a small piece of code or narrow operation. Must control JIT, allocation, warm-up, dead-code elimination, CPU frequency, and interference from other processes. Microbenchmark results do not directly represent end-to-end latency.

### 7.2. Load Test

Runs a representative workload at expected load to verify latency, throughput, error rates, and resource utilization. The load profile must specify arrival rate or concurrency, ramp-up, and request distribution.

### 7.3. Stress Test

Increases load beyond normal levels to find saturation points, degradation patterns, and protective behaviors. Expected results are not necessarily keeping all requests succeeding; they may include controlled rejections, bounded queues, and recovery after load drops.

### 7.4. Spike Test

Creates sudden load changes to evaluate autoscaling, queues, caches, and recovery. Measure reaction time, degradation during the spike, and time to return to baseline.

### 7.5. Soak Test

Holds steady or cyclic load for a long duration to detect:

- Memory leaks.
- Connection leaks.
- Gradually growing queues or backlogs.
- Unbounded thread or file descriptor growth.
- Cache churn.
- Disk growth.
- Degradation from logs, compaction, or background maintenance.

Soak tests must monitor trends over time, not just summary p95 at the end.

### 7.6. Capacity Test

Steps load upward to find the maximum level still meeting criteria. Capacity must define "passing" across multiple metrics, not merely completed requests.

### 7.7. Resilience and Recovery Test

Intentionally breaks dependencies, nodes, or network paths in controlled scenarios. Measure detection, failover, recovery time, and affected data volume.

## 8. Designing Representative Workloads

Thresholds and durations are meaningful only when workloads reflect real usage behavior.

### 8.1. Arrival Rate and Closed-Loop Load

- **Closed-loop:** each virtual user sends the next request after the previous completes. When the system slows, sending rates automatically drop.
- **Open-loop:** requests are emitted on a predefined arrival schedule, largely independent of response time. This reveals queue growth and latency under overload.

Choose the model by objective. Closed-loop can hide saturation because load drops as latency rises. Open-loop can build huge queues if rate exceeds processing capacity; bound and monitor it.

### 8.2. Request Distribution

Workloads should reflect journey ratios:

- Read/write.
- Cache hit/cache miss.
- Small/large payloads.
- Simple/complex queries.
- New users/existing-session users.
- Small/large tenants.
- Successful requests/validation rejections.

Do not test only the easiest endpoint and extrapolate to the whole service.

### 8.3. Think Time and User Behavior

For multi-step journeys, think time between actions affects concurrency. If real users read results before sending the next request, continuous back-to-back sending creates unrepresentative load.

### 8.4. Data and Cardinality

Dataset size, tenant counts, key counts, hot-key distributions, and cache hit levels can substantially shift results. Use data representative in size and distribution while protecting sensitive data.

### 8.5. The Load Generator Must Not Become the Bottleneck

Monitor CPU, memory, network, and event loops on the load generator. If the generator saturates before the system, measured throughput does not reflect product capacity.

Multiple generators or distributed load can be used, but record node counts and aggregation methods.

## 9. Selecting an Appropriate Measurement Environment

The closer the environment to target conditions, the higher the validity of conclusions, yet not every test requires a production-like environment.

### 9.1. Environmental Factors

- CPU model, core count, clock speed, and architecture.
- Memory capacity, limits, and garbage collector.
- Disk type, IOPS, and filesystem.
- Network latency, bandwidth, packet loss, and topology.
- OS, kernel, runtime, and container configuration.
- Replica count, autoscaling, and resource quotas.
- Database engine, schema, indexes, and dataset.
- Caches, brokers, and external dependencies.
- TLS, authentication, observability agents, and sidecars.
- Background jobs and baseline background load.

### 9.2. Levels of Fidelity

| Environment | Suitable For | Limitations |
|---|---|---|
| Developer machine | Preliminary microbenchmarks, quick regressions | Noise and configuration differ from production |
| Shared CI runner | Quick relatively controlled comparisons | Shared resources, variable background load |
| Dedicated CI runner | Repeatable regression benchmarks | May lack real topology and dependencies |
| Production-like staging | Load, soak, and integration performance | Data/background load may differ from production |
| Production canary | Verifying behavior under limited real traffic | Requires risk control and zero user impact |
| Production observation | Real SLOs and actual capacity | Active load testing is not always permitted |

### 9.3. Choosing Fidelity by Question

- Measuring algorithms: isolated environment with stable runtime may suffice.
- Measuring database queries: database engine, indexes, and dataset must match target.
- Measuring network latency: topology, TLS, and dependency paths must be representative.
- Measuring autoscaling: requires an environment with real autoscalers and matching quotas.
- Measuring failover: requires multi-node topology and real switchover mechanisms.
- Measuring user journeys: requires dependencies and processing steps with meaningful impact.

### 9.4. Do Not Assume Staging Equals Production

Explicitly document differences:

- Fewer replicas.
- Smaller dataset.
- No background traffic.
- Pre-warmed caches.
- TLS or tracing disabled.
- Different CPU/memory limits.
- Dependencies using sandboxes or mocks.

When differences can impact metrics, constrain the scope of conclusions or supplement with tests in a higher-fidelity environment.

## 10. Controlling Noise and Measurement Reliability

Measurement noise can stem from the system, environment, tools, or workload.

### 10.1. Common Noise Sources

- CPU frequency scaling and thermal throttling.
- Other processes competing for CPU, memory, or disk.
- Network jitter.
- Autoscaling or rescheduling.
- Garbage collection.
- Differing cache states.
- Database maintenance, compaction, or checkpoints.
- Logging and tracing overhead.
- Constrained load generators.
- Parallel test runners.

### 10.2. Standardizing Conditions

Keep versions, configurations, data, workloads, warm-up, and measurement windows stable across comparisons. If a factor must change, document it and assess its impact.

### 10.3. Independent Repetitions

Run multiple trials to assess variance. Do not cherry-pick the best run. Report the median across runs, range, or confidence intervals depending on agreed rules.

If a run has a clear environmental failure, mark it invalid per predefined rules and retain evidence. Do not silently drop bad runs.

### 10.4. Calibrating Clocks and Measurement Points

When measuring end-to-end across multiple machines, clock skew can make timestamps inconsistent. Prefer measuring durations with monotonic clocks inside the same process or use tracing with proper synchronization. Do not subtract two wall-clock timestamps from different nodes without accounting for skew.

### 10.5. Instrumentation Overhead

Profilers, tracing, debug logging, and packet captures can alter latency or CPU. Measure a baseline without heavy tools enabled, then enable selective instrumentation for diagnosis. Record instrumentation settings in results.

## 11. Setting Durations by Phenomenon to Observe

### 11.1. Short-Term Performance

For latency/throughput, allow enough time for warm-up and stable sample collection. If the workload has cycles, the measurement window should span relevant cycles.

### 11.2. Memory and Resource Leaks

Small leaks may not surface within a few minutes. Choose durations long enough for upward trends to rise above noise. Record memory at intervals and inspect after GC or checkpoints as appropriate, without forcing unnatural GC if production does not do so.

### 11.3. Queue Buildup

Monitor queue depth, arrival rate, and completion rate over time. If arrival rate exceeds completion rate, backlog can grow steadily even when initial error rates look low.

### 11.4. Token, Session, and Lease Expiration

Duration must cover expiration boundaries and refresh/renew behaviors. Tests should observe before, right at, and after expiration, plus any asynchronous processing time.

### 11.5. Failover and Recovery

Include:

- Pre-incident baseline.
- Fault injection timestamp.
- Detection window.
- Failover or degradation period.
- Recovery window.
- Post-recovery stabilization period.

Measuring only node restart time is insufficient if the service cannot yet process requests successfully.

### 11.6. Choosing Duration by Operational Cycles

If the system runs hourly batches, a 10-minute test misses batch effects. If caches refresh every 30 minutes, soak tests must cover multiple refresh cycles to catch churn or stampedes.

## 12. Defining Pass/Fail and Stop Rules

Tests need predefined decision rules before execution to avoid interpreting data toward desired outcomes.

### 12.1. Hard Gates and Diagnostic Metrics

**Hard gates** determine pass/fail, for example:

- p95 latency stays within target.
- Error rate below limit.
- Zero invariant violations.
- Recovery time within limits.

**Diagnostic metrics** help explain causes, for example:

- CPU utilization.
- GC pauses.
- Queue depth.
- Cache hit ratio.
- DB lock waits.

Diagnostic metrics can reveal root causes but should not automatically become hard gates unless requirements specify them.

### 12.2. Early Stop Conditions

Stop the test when:

- Out-of-scope systems or data are at risk.
- Error rate exceeds defined safety levels.
- Queues or resources grow out of control.
- Load generator or dependencies saturate.
- Invariant violations or data corruption occur.
- Cost or time limits are reached.

Stop rules must be designed in advance, especially for stress and capacity tests.

### 12.3. Do Not Abort Early Over a Single Bad Sample

An isolated spike may be noise. When targeting window percentiles, apply appropriate statistical rules and confirmation durations. However, critical faults such as data corruption or security invariant violations demand immediate stoppage per policy.

### 12.4. Handling Invalid Runs

Define invalid run conditions:

- Generator failed to achieve the load profile.
- Monitoring lost data.
- Environment changed mid-run.
- Test dependencies failed outside scope.
- Warm-up or sample count not met.

An invalid run is not a pass. Record the reason and re-run according to procedure.

## 13. Example: Selecting Thresholds and Duration for a Search API

Suppose the objective is keeping search experience stable during peak hours.

### 13.1. Illustrative Requirements

| Attribute | Example Value |
|---|---|
| Endpoint | Search API |
| Workload | Popular queries, cache hit/miss per production mix |
| Arrival rate | 300 requests/second |
| Latency gate | p95 <= 500 ms |
| Error gate | Error rate < 0.5% |
| Throughput gate | >= 300 responses/second in steady state |
| Warm-up | 5 minutes |
| Measurement window | 20 minutes |
| Repetitions | 3 independent runs |
| Environment | Production-like staging |

These numbers are illustrative examples only.

### 13.2. Test Case

**Precondition**

- Application version and configuration are pinned.
- Dataset has representative size and query distribution.
- Cache is initialized per defined scenario.
- Load generator has sufficient capacity.
- Monitoring records latency, errors, throughput, CPU, memory, and DB metrics.

**Execution**

1. Start workload with the defined ramp-up.
2. Wait 5 minutes for warm-up.
3. Maintain arrival rate of 300 requests/second for 20 minutes.
4. Collect latency histograms, errors, and throughput per window.
5. Repeat three runs with the same configuration.

**Expected result**

- Every run passes hard gates.
- No continuous queue growth.
- No sustained resource saturation.
- Zero data integrity issues.
- Variance across runs stays within agreed bounds.

### 13.3. Interpretation

If p95 passes yet throughput is only 250 responses/second, the test fails. If throughput passes yet error rate exceeds threshold, the test also fails. If the generator fails to send 300 requests/second, the run is invalid for concluding the system handles the target load.

## 14. Example: Selecting Duration for a Soak Test

Suppose a system processes background jobs and a memory or connection leak is suspected.

### 14.1. Objective

Check whether memory, connection counts, and queue depth grow unboundedly under steady workload across multiple batch cycles.

### 14.2. Design

- Maintain workload representative of normal load.
- Warm up so caches and connection pools reach operating state.
- Run long enough to cover multiple batch and maintenance cycles.
- Capture resource snapshots at fixed intervals.
- Track incoming jobs, completed jobs, backlogs, and errors.
- Check cleanup after completion.

### 14.3. Expected Result

- Memory may fluctuate but shows no continuous upward trend past thresholds.
- Connection counts return to a stable range after each cycle.
- Queue depth does not grow continuously when arrival and completion rates balance.
- No unbounded thread or file descriptor growth.
- No gradually rising errors over time.

### 14.4. Choosing Duration

Duration must span enough cycles of batches, cache refreshes, token renewals, and background maintenance. If cycles are unknown, measure operational baselines or run exploratory observation before finalizing duration.

## 15. Example: Capacity Test and Saturation Point

The goal of a capacity test is determining the highest load at which the system still meets criteria.

### 15.1. Stepped Ramp

| Step | Example Arrival Rate | Purpose |
|---|---:|---|
| 1 | 100 req/s | Baseline |
| 2 | 200 req/s | Check rising-load region |
| 3 | 300 req/s | Target level |
| 4 | 400 req/s | Locate near-saturation region |
| 5 | 500 req/s | Verify controlled degradation |

Hold each step long enough for queues and latency to stabilize or reveal trends. Do not step too quickly such that results reflect ramp transients rather than sustained capacity.

### 15.2. Defining Passing Capacity

Passing capacity can simultaneously require:

- p95/p99 below thresholds.
- Error rate below limit.
- Completed throughput close to arrival rate.
- Queue depth not growing continuously.
- CPU, memory, disk, and connection pools retain headroom.
- No data invariant violations.

### 15.3. Distinguishing Saturation and Overload Protection

Under overload, a system may perform controlled shedding or return 429/503. If overload protection works properly, some requests are rejected while core functions remain protected and recover once load drops.

Do not judge overload tests solely by request success rate. Verify degradation, backpressure, queue bounds, and recovery.

## 16. Choosing Environments and Data by Objective

### 16.1. Objective and Environment Matrix

| Objective | Preferred Environment | Components That Must Match |
|---|---|---|
| Algorithm microbenchmark | Isolated machine/runner | CPU architecture, runtime, and compiler |
| API latency | Production-like staging | Replicas, gateway, network, TLS, and dependencies |
| Database performance | Staging with equivalent DB | Engine, indexes, schema, dataset, and connection pools |
| Autoscaling | Environment with real autoscaler | Quotas, metrics, node groups, and policies |
| Soak/resource leaks | Stable, fully monitored environment | Runtime, limits, workload, and background cycles |
| Failover | Multi-node topology | Replication, routing, and health checks |
| Security rate limits | Safe environment with matching policies | Gateway, identity, quotas, and network paths |

### 16.2. Representative Datasets

Datasets should reflect:

- Record counts.
- Record sizes.
- Cardinality and key distribution.
- Hot/cold data ratios.
- Cache hit/miss ratios.
- Read/write ratios.
- Tenant skew.
- Index selectivity.

Significantly smaller datasets can inflate cache hit rates, alter query plans, and hide bottlenecks.

### 16.3. Data Safety

Do not copy sensitive production data into test environments without proper protection and approval. Synthetic data preserving distribution, cardinality, and size can be used.

### 16.4. Real vs. Simulated Dependencies

Mock dependencies isolate a component, yet they fail to measure latency, throughput, retries, or limits of real dependencies. Use mocks for logic and contract checks; use sandboxes or equivalent dependencies when measuring integration performance.

## 17. Baselines, Regressions, and Version Comparisons

A baseline is a reference result under defined conditions.

### 17.1. Baselines Need Metadata

- Commit/build ID.
- Runtime and dependency versions.
- Hardware/instance type.
- OS/container limits.
- Dataset version.
- Load profile.
- Warm-up and measurement windows.
- Tool version and configuration.
- Instrumentation state.

Never use baselines missing metadata to declare regressions.

### 17.2. Comparing Under Equal Conditions

Keep workloads, environments, and durations equivalent. If infrastructure changes, a new baseline or justified normalization may be needed.

### 17.3. Regression Thresholds

For example, p95 must not increase by more than 5% over baseline. Define:

- Comparing medians across runs or single runs?
- Absolute or relative difference?
- Is a minimum sample count required?
- What is the natural noise level?
- When the baseline updates, who approves?

### 17.4. Do Not Confuse Relative Improvement with Meeting Targets

A 20% latency reduction over baseline can still miss SLOs. Conversely, a slight p99 increase may remain within target yet warrant monitoring if the trend erodes headroom.

## 18. Reporting Measurement Results

A good report lets readers understand results without guessing conditions.

### 18.1. Minimum Information

- Objective and requirement ID.
- Metrics, units, and boundaries.
- Pass/fail thresholds.
- Workload and load profile.
- Warm-up, measurement window, and repetitions.
- Environment and configuration.
- Dataset and dependencies.
- Measurement tools and versions.
- Sample counts, errors, and excluded samples.
- Per-run results and aggregated results.
- Deviations, noise, and limitations.
- Pass/fail/invalid verdict.

### 18.2. Reporting Per-Run Results

Do not present only an aggregated number. A per-run table exposes variance and anomalous runs.

| Run | p95 Latency | Throughput | Error Rate | Validity |
|---|---:|---:|---:|---|
| 1 | 430 ms | 305 req/s | 0.12% | Valid |
| 2 | 445 ms | 302 req/s | 0.15% | Valid |
| 3 | 438 ms | 304 req/s | 0.10% | Valid |

Figures are illustrative. Actual reports require accompanying sample counts and conditions.

### 18.3. Stating Limitations Explicitly

Examples:

- Staging has fewer replicas than production.
- Dataset represents only 70% of production cardinality.
- Dependencies use sandboxes.
- Load generator runs in the same network segment.
- Tracing adds overhead.

Stating limitations helps readers bound conclusions without diminishing the measurement's value.

## 19. Non-Functional Measurement Test Case Template

~~~text
Test ID:
Requirement ID:
Quality objective:
Target component / user journey:

Metric:
Measurement boundary:
Unit:
Threshold and comparison operator:
Secondary gates:

Workload:
Arrival rate / concurrency:
Request distribution:
Dataset:
Warm-up:
Measurement duration:
Repetitions:
Stop conditions:

Environment:
Hardware / runtime:
Topology / replicas:
Dependency:
Resource limits:
Instrumentation:

Preconditions:
Execution steps:
Expected result:
Invalid-run conditions:
Evidence to retain:
Known limitations:
Traceability:
~~~

This template helps reviewers verify that thresholds, durations, and environments align with objectives.

## 20. Process for Selecting Thresholds, Durations, and Environments

1. **Define the objective:** performance, capacity, reliability, scalability, resilience, or resource stability.
2. **Identify the journey:** endpoints, operations, or user groups to protect.
3. **Select metrics:** latency, percentiles, throughput, errors, resources, or recovery.
4. **Lock measurement boundaries:** start/end points and units.
5. **Obtain threshold sources:** requirements, SLOs, baselines, UX, or capacity plans.
6. **Define load conditions:** arrival rates, concurrency, mix, and dataset.
7. **Select durations:** warm-up, steady state, observation windows, and repetitions.
8. **Select the environment:** fidelity level needed for the measurement question.
9. **Check the load generator:** ensure tools have headroom.
10. **Define pass/fail and stop conditions:** hard gates, diagnostic metrics, and invalid run rules.
11. **Pilot and check stability:** confirm adequate samples and absence of severe noise.
12. **Retain evidence:** metadata, raw samples/histograms, configs, and per-run results.
13. **Interpret within scope:** state conclusions and limitations clearly.
14. **Maintain baselines:** update with governance when workloads or environments change.

## 21. Anti-Patterns to Avoid

| Anti-Pattern | Problem | Adjustment |
|---|---|---|
| Reporting only average latency | Hides slow tail | Report p50/p95/p99 and sample counts |
| Thresholds untied to load | Cannot compare fairly | Tie thresholds to workloads |
| Running too briefly | Misses warm-up, leaks, or background cycles | Match duration to phenomena |
| Staging much smaller than production | Different bottlenecks | Note fidelity and supplement environments |
| Load generator saturated | Underestimates product capacity | Monitor and distribute generators |
| Running only once | Hides variance | Use repetitions and aggregation rules |
| Dropping outliers after seeing results | Biases conclusions | Define invalid sample rules beforehand |
| Mocking dependencies for end-to-end tests | Misses integration costs | Use appropriate dependencies/sandboxes |
| Warm cache when testing cold starts | Misses startup behavior | Measure cold and warm separately |
| Checking only latency | Ignores errors, throughput, and resources | Use combined hard gates |
| Aborting on a single minor spike | Mistakes noise for regression | Use window-based confirmation rules |
| Baselines missing metadata | Non-reproducible comparisons | Record build, env, data, and tool versions |
| Using stress test results as SLOs | Different goals and conditions | Separate overload behavior from normal-load targets |

## 22. Pre-Approval Measurement Checklist

- [ ] Non-functional objective and requirements are defined.
- [ ] Metrics have clear units and measurement boundaries.
- [ ] Thresholds have documented sources and approval.
- [ ] Hard gates are separated from diagnostic metrics.
- [ ] Percentiles match objectives with adequate sample counts.
- [ ] Error rate clearly defines which error types count.
- [ ] Throughput, arrival rate, and concurrency are not confused.
- [ ] Workloads reflect request ratios, data, and user behavior.
- [ ] Warm-up and measurement windows are defined.
- [ ] Durations cover cycles requiring observation.
- [ ] Test type fits: microbenchmark, load, stress, spike, soak, capacity, or resilience.
- [ ] Environment has appropriate fidelity for the question.
- [ ] Staging/production differences are documented.
- [ ] Datasets have representative size, cardinality, and distribution.
- [ ] Load generator has sufficient headroom.
- [ ] Noise and instrumentation overhead are controlled.
- [ ] Repetitions and aggregation rules are defined.
- [ ] Sample exclusion and invalid-run rules are set beforehand.
- [ ] Stop conditions protect systems and data.
- [ ] Reports retain metadata, per-run results, and limitations.
- [ ] Conclusions apply strictly within the measured environment and workload scope.

Selecting thresholds, durations, and environments is integral to test design, not a secondary configuration step added after writing test cases. Thresholds must tie to objectives and load; durations must be long enough to observe target phenomena; environments must represent dependencies and bottlenecks under evaluation. Documenting workloads, measurement boundaries, sample counts, execution conditions, and result limitations enables teams to repeat measurements, compare versions, and make evidence-based quality decisions.
