# Evaluating Speedup Together with Stability and Resource Consumption

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, engineering teams organize and operate testing runs from preparing environments, data, and configuration through execution, evidence collection, failure analysis, and test suite maintenance. When migrating a test suite to parallel execution, the goal is to shorten CI/CD feedback loops while keeping results reliable, reproducible, and traceable. Therefore, evaluating a parallel configuration must assess **speed**, **stability**, and **resource consumption** simultaneously.

A configuration that finishes faster but introduces intermittent failures, data contention, or runner out-of-memory errors is not a good improvement. Evaluation results must answer three questions: how much time was saved, whether result quality and repeatability were preserved, and whether the additional resource cost remains within operational limits.

## 1. Why Evaluate All Three Dimensions?

Parallel execution splits a test suite into groups and runs them across multiple workers. When groups are independent, total wall-clock wait time can drop significantly. However, increasing worker count also increases processes, containers, database connections, network requests, and temporary data areas. If tests concurrently update the same record or share directories, network ports, or accounts, different execution schedules can yield different outcomes.

The three dimensions are interrelated:

- **Speed** shows how much execution time or pipeline duration was reduced.
- **Stability** shows whether the same commit and configuration produce consistent results across multiple runs.
- **Resources** show the CPU, memory, I/O, service connections, and runner cost required to achieve that speed.

Do not collapse all three into a single composite score upfront. A high speed score can mask a rising failure rate. Use stability and resource limits as acceptance gates, then select the configuration with the best time efficiency and cost profile.

## 2. Metrics to Collect

### 2.1. Speed and Parallel Efficiency

Let $T_1$ be the test suite runtime in sequential mode, and $T_p$ be the runtime with $p$ workers. Measure the exact same test scope and timing method across all configurations.

**Speedup factor**:

S(p) = T₁ / Tₚ

S(p) = 2 means the $p$-worker configuration finishes in half the time of the sequential configuration. This factor is only meaningful when both measurements share the same work scope and comparison conditions.

**Parallel efficiency**:

E(p) = S(p) / p

Efficiency reveals whether adding workers delivers proportional speedup. If doubling workers barely changes runtime, the additional resources may be waiting on locks, database calls, or CPU contention.

You can also measure throughput, such as tests completed per minute, but avoid using raw test count alone to compare suites with widely varying test durations. In real pipelines, record both execution time and total time from job queueing to result; these two figures distinguish in-test bottlenecks from runner scarcity or CI resource wait times.

### 2.2. Stability and Reproducibility

A single passing run does not prove a configuration is stable. Repeat the exact same configuration on the same commit and record:

- **Clean pass rate**: the number of runs where the entire suite passes on the first attempt divided by the total valid runs.
- **Flaky test rate**: the proportion of tests showing inconsistent results across equivalent runs. Only label a test as flaky when there is evidence of nondeterminism; a consistently reproducible product bug is a defect, not a flaky test.
- **Duration variance**: the standard deviation or coefficient of variation of runtime. The coefficient of variation is calculated as standard deviation divided by mean runtime; a large value indicates unpredictable duration.
- **Evidence consistency**: whether logs, reports, data seeds, environment versions, and worker configurations are sufficient to reproduce and trace a run.

Always store first-attempt results and retry results separately. Retries can aid diagnosis, but displaying only the final outcome hides intermittent failures and makes the pipeline appear more stable than it is.

### 2.3. Resource Consumption

Collect both peak and sustained usage throughout the run:

| Resource group | Metrics to record | Signals requiring investigation |
| --- | --- | --- |
| CPU | Average/peak utilization, CPU time | CPU saturation, worker contention, or adding workers yields no throughput gain |
| Memory | Average/peak RAM, memory per worker | Approaching runner limits, increased swap, processes being killed |
| Disk and I/O | Temp storage usage, read/write throughput, I/O wait | Large logs or artifacts, multiple workers writing to the same location |
| Network and services | Bandwidth, latency, request count, rate-limit errors | API or test service becomes a bottleneck |
| Database | Concurrent connections, slow queries, locks, and deadlocks | Pool exhaustion, shared data, lock contention |
| CI runners | Runner count, queue wait time, runner-minutes, and cost | Job duration drops while cost or queue wait rises sharply |

Distinguish **peak usage** from **total consumption**. A job may finish faster while consuming more CPU time or RAM. When comparing costs, also record CPU core-minutes, memory-retention duration (GB-minutes), runner-minutes, or the billing unit used by your CI platform.

## 3. Designing Fair and Repeatable Measurements

A sound measurement must control factors that can skew results.

1. **Fix the test scope.** Use the same commit, test list, runtime version, dependencies, configuration, and input data. Explicitly note skipped or retried tests.
2. **Standardize the environment.** Use runners with identical CPU, RAM, and resource limits. Record cache state, supporting services, and background load. If evaluating both cold and warm caches, measure them as two separate groups.
3. **Select representative parallelism levels.** Start with p = 1 as the baseline, then test levels such as p = 2, 4, and 8 depending on core count, memory, and service limits. Do not assume more workers are always better.
4. **Repeat multiple times.** Run at least 10 iterations for initial screening; for critical suites or release decisions, increase repetitions—typically 20–30 runs or as required by your team's statistical standard. This is a reference guideline, not a substitute for defining required confidence.
5. **Mitigate time-of-day effects.** Interleave or shuffle the testing order of worker counts to avoid measuring one configuration when the system is idle while another faces background load.
6. **Preserve evidence.** Save start/end times, commit, configuration, seeds, per-test outcomes, logs, retries, worker count, resource metrics, and runner metadata. Link them under a single run identifier.

If the CI environment changes between measurements—such as a runner upgrade or a load spike on a shared database—flag that measurement and decide whether to re-run. Never silently discard an unfavorable result without documenting the reason.

## 4. Verifying Isolation Conditions Before Adding Workers

Stability under parallel execution depends directly on test independence. Before blaming the scheduler, check these potential sharing points:

| Potential conflict area | How to establish isolation |
| --- | --- |
| Database data | Provision separate namespaces, schemas, tenants, or datasets per worker; use unique identifiers and scope-bound cleanup |
| Temporary files and directories | Create separate directories per worker or test; avoid overwriting a shared filename |
| Ports and local services | Allocate dynamic ports or dedicated endpoints; do not assume every worker can bind the same port |
| Queues, topics, and buckets | Use namespaced names per run; control message consumption and cleanup |
| Accounts and session state | Assign independent accounts/sessions or reset state before each test |
| Shared fixtures and configuration | Avoid mutating global mutable objects; initialize fixtures per test or per worker with explicit lifecycles |

If a resource must be shared, clearly define the synchronization mechanism and its cost. Global locks can ensure correctness but negate parallel benefits. In such cases, consider partitioning the resource, using independent data, or serializing only the specific test group with real dependencies.

## 5. Example of Reading Benchmark Results

Suppose a test suite takes 48 minutes when run sequentially. The team measures four configurations on the same runner type; each configuration is run 20 times. The table below shows illustrative data:

| Workers | Mean duration | Speedup | Efficiency | Clean passes | Peak RAM |
|---:|---:|---:|---:|---:|---:|
| 1 | 48 min | 1.00× | 100% | 20/20 | 2.4 GB |
| 2 | 27 min | 1.78× | 89% | 20/20 | 4.2 GB |
| 4 | 16 min | 3.00× | 75% | 20/20 | 7.1 GB |
| 8 | 14 min | 3.43× | 43% | 18/20 | 13.8 GB |

At 4 workers, duration drops from 48 to 16 minutes—a 3× speedup and 75% efficiency. Moving to 8 workers saves only 2 additional minutes (about 12.5% compared to 4 workers), while peak RAM jumps from 7.1 to 13.8 GB. Two out of 20 runs at 8 workers were not clean passes; logs and retries must be analyzed to determine whether those were product defects, infrastructure errors, or flaky tests.

Based on this illustrative data, 4 workers is the better-balanced candidate for further evaluation. However, 20 clean runs do not prove zero failure probability. Before deploying to a release pipeline, the team still needs to evaluate confidence intervals, realistic CI load, RAM limits, and isolation check results. If the two unclean runs at 8 workers stemmed from a race condition, fix the root cause and re-benchmark afterward.

## 6. How to Make Configuration Decisions

Apply decision gates in the following order:

1. **Meet stability requirements.** Reject new flakiness or unexplained outcome variance. Every failure must be classified with evidence.
2. **Stay within the resource budget.** Keep headroom for background load, test suite growth, and concurrent jobs. Do not pick a configuration that barely fits RAM or connection limits.
3. **Deliver sufficient time savings.** Weigh duration reduction against runner cost and resource growth. Once speedup nears saturation, adding workers may no longer be worthwhile.
4. **Remain operable and traceable.** Logs, reports, test data, and configuration must allow identifying which worker ran which test and reproducing failures.

You can plot configurations on a chart with resource/cost on the horizontal axis and completion time on the vertical axis, annotating clean pass rates. Configurations that are both slower and more resource-intensive than another option are dominated and can be eliminated. Among remaining options, choose the point meeting organizational stability criteria and budget. Stability must never be traded off for a higher speedup number.

## 7. Analyzing Unexpected Results

**Adding workers barely reduces runtime:** inspect sequential portions, worker startup time, CPU limits, connection pools, database locks, API limits, and queue wait times. Amdahl's law reminds us that the non-parallelizable portion bounds maximum speedup. If the sequential fraction is $s$, ideal speedup is capped at $1 / (s + (1 - s) / p)$, even with zero resource contention.

**Runtime varies widely across runs:** compare background load, caches, data, test order, service wait times, and contended resources. Inspect distributions and percentiles—such as p50 and p95—rather than averages alone. A configuration with a low average but very high p95 can make the pipeline unpredictable.

**Tests fail only when run in parallel:** inspect shared data, order dependencies, mutable fixtures, duplicate resource names, system clocks, and execution-order assumptions. Re-run failing tests with the same seed, then isolate individual workers to pinpoint the failure condition. Do not use infinite retries or inflated timeouts to mask race conditions.

**Resources grow faster than speed:** inspect actual process counts, data sizes, logs/artifacts, repeated queries, caches, and lock wait times. You can reduce worker count, partition the suite into duration-balanced groups, or move dependent groups to sequential execution.

When triaging failures, distinguish at least three categories: reproducible product defects, test/isolation design bugs, and external infrastructure failures. Link defects to the test, commit, worker, logs, and reproduction conditions so the team can resolve them and verify fixes.

## 8. Operationalizing Results in CI/CD and Suite Maintenance

Once a configuration is selected, store it as versioned configuration and document the rationale. The pipeline should emit a report for every run containing commit, worker count, duration, per-test status, retries, resource metrics, and links to logs/artifacts. Use the same run identifier to correlate data across runners, test services, and reports.

Set thresholds tailored to the system—such as p95 duration limits, peak RAM, clean pass rate, and new flaky test counts. When thresholds are breached, the pipeline must retain evidence and trigger appropriate investigation signals. For flaky tests, record an owner, tracking defect, impact scope, and remediation deadline; never let retries turn a failure into green status without a trace.

Re-benchmark whenever significant changes occur: test suite growth, runner changes, runtime upgrades, database changes, test data changes, or re-sharding. Track trends over time to detect configurations that were once adequate but have become overloaded. After fixing isolation bugs, re-run the same benchmark suite to confirm improvements in speed, stability, and resource usage.

## 9. Pre-Rollout Evaluation Checklist

- [ ] Sequential baseline and fixed test scope established.
- [ ] Worker levels measured on comparable environments.
- [ ] Sufficient repetitions run for the suite's risk level, storing both first attempts and retries.
- [ ] Speedup, efficiency, duration distribution, and clean pass rate collected.
- [ ] CPU, RAM, I/O, supporting service, and runner cost metrics collected.
- [ ] Data, files, ports, queues, and test state isolated or intentionally synchronized.
- [ ] All failures classified with logs, seeds, and configuration for traceability.
- [ ] Selected configuration meets stability thresholds, resource budgets, and timing goals.
- [ ] Pipeline retains reports and has a plan to re-benchmark when the environment or suite changes.

Speedup evaluation is valuable when the team demonstrates reduced feedback time while maintaining trustworthy test results, keeping resources within limits, and preserving sufficient evidence to explain every run. This forms the foundation for sustainable parallel testing in CI/CD.
