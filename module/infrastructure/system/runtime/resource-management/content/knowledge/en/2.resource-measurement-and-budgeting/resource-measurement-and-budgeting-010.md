# Establishing Baselines and Acceptance Criteria Before Optimization

A change counts as an optimization only when it improves a measurable outcome while keeping the service within agreed quality and resource limits. Without pre-change measurements, engineering teams cannot tell whether improvements came from code, data, load, configuration, or the environment. Without upfront acceptance criteria, a change might cut CPU yet drive up p99 latency, hold heap longer, or cause connection pools to exhaust frequently.

Within **RUNTIME_RESOURCE_MANAGEMENT**, a baseline is a reference dataset describing service behavior under a specific workload and environment. A baseline answers how much CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers the service currently consumes; how metrics shift with load; and which bounds must hold during optimization.

This lesson covers building repeatable baselines, setting performance and resource acceptance criteria, comparing before/after optimization results, and archiving evidence so subsequent changes remain verifiable.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish baselines, optimization targets, resource budgets, and guardrails.
- Standardize environments, datasets, and workloads so measurements are comparable.
- Select representative metrics for CPU, heap, off-heap memory, GC, threads, files, sockets, pools, and queues.
- Design measurement runs with warm-up, steady-state windows, repetitions, and data quality checks.
- Write acceptance criteria specifying load conditions, improvement thresholds, and regression bounds.
- Interpret before/after optimization results and separate real changes from measurement noise.
- Archive baselines alongside configs, versions, and evidence for long-term operations.

## 1. What Is a Baseline and What Is It Used For?

A **baseline** is a collection of metrics and measurement context captured while a service runs under defined conditions. A standalone "60% CPU" figure is not a useful baseline. Interpreting it requires knowing application version, instance count, CPU limit, container type, workload, arrival rate, work mix, measurement duration, and system state.

A good baseline is reproducible and answers:

1. Which types of work is the service handling, at what rate and concurrency?
2. Under those conditions, how much resource does each unit of work consume?
3. Do latency, error rate, and backlog satisfy service objectives?
4. How much spare capacity remains before hitting limits or degrading?
5. After a change, which metrics improved, which regressed, and is the delta large enough to trust?

A baseline is not permanent. It shifts whenever workloads, datasets, JVM versions, hardware, container limits, external dependencies, or service objectives change. When context shifts substantially, capture a new baseline and record its relationship to the prior one.

### 1.1. Distinguishing Four Reference Points

These concepts are often used together yet play distinct roles:

| Concept | Meaning | Example |
|---|---|---|
| Baseline | Observed metrics under documented conditions | 180 requests/second, p95 140 ms, CPU 1.8 cores |
| Target | Outcome you aim to achieve | p95 under 120 ms at 180 requests/second |
| Budget | Allowed resource or latency allocation | Average CPU not exceeding 2.5 cores in the standard load test |
| Guardrail | Limit a change must never violate | No OOMs, no rising timeouts, no continuously growing queues, no pool exhaustion |

The baseline describes current state; the target describes improvement direction; the budget allocates bounds; guardrails protect critical properties. Never force a single number to play all four roles.

### 1.2. Baselines Must Bind to Conditions

A baseline record should include at a minimum:

- Service name, environment, region, and measured instance scope.
- Commit, artifact version, app configuration, and runtime version.
- Machine or node type, vCPU, RAM, container limits and requests.
- Key JVM settings: heap min/max, collector, processors visible to the JVM, and relevant runtime flags.
- Replica count, workers, thread pools, connection pools, queues, and concurrency limits.
- Versions and configurations of primary dependencies if they materially impact results.
- Dataset, data size, and cache state.
- Workload, arrival rate, work-type mix, concurrency, payloads, and duration.
- Measurement timestamps, warm-up, sampling window, repetition count, and run-exclusion rules.
- Result metrics, units, collection sources, and notes on anomalies.

If two runs differ in replica count, CPU limit, or workload mix, lower consumption cannot be attributed to code optimization. Document differences and compare directly only when conditions match or are explicitly normalized.

## 2. Selecting Metrics for a Runtime Resource Baseline

Metrics should cover **processing cost**, **retained resources**, **saturation**, and **service quality**. Every metric needs a consistent definition, unit, scope, and aggregation method.

### 2.1. CPU

Collect:

- CPU time or CPU-seconds per work group and per completed unit.
- CPU utilization per instance/container, in percentage or cores.
- CPU throttling and time restricted by container quota.
- Run queue or CPU wait signals if provided by OS and platform.
- Throughput, latency, and errors in the same measurement window.

Low CPU utilization does not always mean high efficiency. The service may be waiting on the DB or constrained by locks, pools, or I/O. Conversely, high CPU can be acceptable if throughput meets targets, latency stays within SLOs, and headroom satisfies policy.

When evaluating optimizations, CPU time per unit of work is usually more informative than CPU percentage alone. For instance, if CPU drops 20% while throughput drops 30%, CPU cost per unit of work actually increased.

### 2.2. Heap and Garbage Collection

For the JVM, distinguish:

- Committed/allocated heap versus used heap.
- Post-GC heap, especially trends across equivalent collection cycles.
- Object allocation rate.
- Size and trend of the live object set.
- GC count, pause times, total pause duration, and pause distribution.
- Share of application time spent in GC, when reliable data is available.

Point-in-time heap used depends on allocation and GC phase. When comparing baselines, span multiple cycles and compare post-GC heap under identical workloads. If post-GC heap climbs steadily across cycles or long runs, investigate excessive reference retention or leaks.

Allocation rate may drop after optimization, yet max heap must still accommodate the live set, bursts, and workload variance. Do not treat total bytes allocated over an interval as required heap capacity.

### 2.3. Off-Heap and Native Memory

Track off-heap consumers when used by the application:

- Active direct buffers, total direct buffer capacity, and allocation counts.
- Native memory broken down by category if suitable tracking tools exist.
- Metaspace, code cache, and JVM native regions.
- Process and container resident/working set memory.
- Container memory relative to memory limit, including non-heap portions.

Low heap does not guarantee container safety. Thread stacks, direct buffers, metaspace, native libraries, memory-mapped files, and auxiliary processes can push total memory past the container limit. Thus, baselines must cover both heap and process/container memory.

### 2.4. Threads and Concurrent Tasks

Record:

- Total threads, active threads, and trends over time.
- Running tasks, waiting tasks, and executor queue depth.
- Wait time, run time, and thread hold time by work type.
- Blocked threads, lock wait states, and deadlocks if any.
- Task rejection rate when executors or queues hit limits.

Stable thread counts paired with steadily growing queues still signal insufficient processing capacity. Uncontrolled thread growth inflates stack memory, context switching, and scheduler pressure. Measure both thread counts and waiting work.

### 2.5. Files, Sockets, and Connection Pools

For files and sockets, track open descriptors, peak counts, open errors, lifetimes, and active connections. For networking, capture bytes in/out, connection counts, errors, retransmissions, or timeouts if the platform exposes them.

For connection pools, measure:

- Active, idle, and total connections.
- Borrow counts, connection acquisition wait time, and hold duration.
- Timeouts, rejections, or failures when borrowing connections.
- Fraction of time the pool hits max capacity and duration spent there.

A pool can exhibit rising wait times before reaching complete exhaustion. Hence, checking current connection counts alone is insufficient.

### 2.6. Buffers and Queues

Record item count, byte count, oldest item age, enqueue/dequeue rates, wait times, and rejection counts. If queues grow without matching throughput growth, the service is accumulating backlog—leading to higher heap, latency, and post-burst recovery time.

Bounded queues must measure limit hits and full-state behavior: blocking, backpressure, rejection, dropping, or routing to a dead-letter queue. That behavior is part of the acceptance criteria.

### 2.7. Service Quality Metrics

Never evaluate resources in isolation from quality. At minimum include:

- Arrival rate, completion throughput, and per-group shares.
- Latency p50, p95, p99 per endpoint or work type.
- Error, timeout, retry, rejection, and cancellation rates.
- Queue depth, queue wait time, and work item age.
- Relevant SLOs or business metrics.

Service-wide aggregates can mask a degraded endpoint. Break metrics down whenever work types have distinct costs or SLOs.

## 3. Standardizing Workloads and Measurement Environments

Before/after comparisons are meaningful only when the load that produced the results is known. Workloads must mirror real behavior and be specified in enough detail to replay.

### 3.1. Defining a Standard Workload

For each work group, specify:

- Unit of work and start/end boundaries.
- Arrival rate or concurrent workers/clients.
- Group share in total load.
- Input/output sizes and payload distributions.
- Cache hit/miss ratios or cache state.
- External dependency call rates and response profiles.
- Timeouts, retries, transactions, batch sizes, and backpressure policies.

Use the exact same standard workload across comparisons. To assess load tolerance, add baseline, peak, burst, and sustained-load levels. Never merge runs taken under different conditions into a single baseline.

### 3.2. Controlling the Environment

Before running, verify:

1. Identical machine type or node pool, vCPU, RAM, and container limits.
2. Identical replica count and per-replica resource configs.
3. Identical JVM version, collector, and key runtime flags.
4. Identical dataset or one equivalent in size, distribution, and state.
5. Identical cache state, or deliberately separate cold-cache and warm-cache runs.
6. No competing batch jobs, backups, deployments, or unexpected background tasks.
7. Stable external dependencies monitored over the same window.
8. Synchronized system clocks and timestamps across metric sources for correlation.

In shared environments, record other active workloads. Noisy neighbors can elevate CPU, I/O, or network independently of the change under test.

### 3.3. Distinguishing Load Tests from Production Observation

**Controlled testing** enables repeatable workloads, variable isolation, and pushing to limits. It is ideal for comparing two builds or determining capacity.

**Production observation** reveals real workloads, data distributions, and external dependency behavior. It validates whether lab baselines represent reality.

Both complement one another. Do not treat one synthetic benchmark as representative of all production conditions; equally, do not compare two production windows with different traffic mixes as if they were a controlled A/B test.

## 4. Designing a Repeatable Measurement Workflow

A standard run needs predefined phases so results capture steady operational behavior rather than startup transients or random noise.

### 4.1. Pre-Run Checks

Before every run:

- Confirm exact artifact, commit, and target configuration.
- Confirm the workload generator produces the intended rate and mix.
- Verify exporters, profilers, and dashboards are collecting data.
- Check error logs, health checks, and external dependencies.
- Record starting states for CPU, heap, native memory, threads, pools, and queues.
- Predefine abort conditions for OOM, error spikes, or breached safety limits.

Do not start a measurement if the load generator or monitoring stack is unhealthy. Mid-run telemetry gaps render results hard to interpret even if the app keeps returning responses.

### 4.2. Warm-Up

Warm-up lets the JVM finish JIT compilation, populate caches, initialize pools, and reach steady-state code paths. Warm-up duration should reflect observed stabilization, not an arbitrary fixed constant applied to every service.

Consider the system warmed up once key metrics—throughput, latency, CPU time per unit, and allocation rate—no longer drift due to startup effects. If measuring cold starts, design a separate test that preserves startup.

### 4.3. Steady-State Measurement Window

After warm-up, run the workload long enough to gather ample samples and relevant GC cycles. The window should outlast short application jitter without stretching so long that environmental conditions drift uncontrollably.

Record:

- Start and end timestamps.
- Actual arrival rate and throughput inside the window.
- Metric sample counts and sampling resolution.
- Observed GC cycles.
- Anomalies, deployments, or external dependency shifts.

For batches or long-running tasks, a window may need to span complete batches or sessions to avoid comparing mismatched processing phases.

### 4.4. Repetition

Run multiple independent trials under equivalent conditions. Interleave build order (`A-B-B-A` or randomized) to mitigate thermal drift, cache effects, background load, or time-of-day shifts.

Never cherry-pick the best run. Report run counts, medians or suitable summary statistics, variance/spread, and every excluded run with its reason. If spread is wide, diagnose the cause before concluding.

Run counts must be sufficient to reveal measurement noise. Systems with unstable background load or wide metric dispersion require more repetitions and potentially longer windows. No single run count fits every workload.

## 5. Computing Normalized Metrics for Comparison

Totals describe scale, whereas per-unit values allow fair efficiency comparisons when throughput differs. Normalize only across compatible boundaries and units.

### 5.1. CPU per Unit of Work

If a window consumes `C` total CPU-seconds and completes `N` units of work, average CPU cost is:

**CPU time/work = C / N**

For example, over 10 minutes a service uses 900 CPU-seconds and completes 150,000 requests:

900 / 150,000 = **0.006 CPU-seconds**, or **6 ms of CPU per request**.

When comparing, use identical CPU time calculation methods, matching work groups, and only completed units within the corresponding scope. If retries occur, report cost both per logical unit and per execution attempt.

### 5.2. Memory and Allocation

For heap, record at least:

- Steady-state post-GC heap.
- Peak occupancy inside the measurement window.
- Allocation bytes per unit of work.
- Live set and trend across multiple GC cycles.

Allocation per unit:

**Allocation/work = total allocated bytes / completed work units**

For off-heap and container memory, record baseline, peak, and trend versus concurrency. You can normalize incremental memory by concurrent work items or payload size, provided formulas and boundaries are explicitly stated.

### 5.3. Concurrency and Resource Hold Time

Little's Law, L = λ × W, links average held resources to usage rate and hold duration. For example, 40 connection borrows per second with a 50 ms average hold time yields roughly 2 active connections on average.

To evaluate pools, measure p95/p99 hold times, peak concurrent connections, wait times, and max-pool hits in addition to averages. Average values are not pool-size configurations.

### 5.4. Percentage Change

For metrics where lower is better, relative change is:

**Change (%) = (After − Before) / Before × 100%**

For example, CPU time per request drops from 8 ms to 6 ms:

(6 − 8) / 8 × 100% = **−25%**.

A negative sign denotes a reduction. For metrics where higher is better—such as throughput at fixed resources and quality—define improvement direction explicitly. Do not apply one sign convention blindly to every metric.

## 6. Establishing Acceptance Criteria

Write acceptance criteria before running measurements. Strong criteria specify workload conditions, metrics, thresholds, evaluation windows, repetition counts, and regression bounds. Saying "faster and uses fewer resources" is insufficient for decisions.

### 6.1. Three Criteria Layers

Combine three layers:

**Service Quality Conditions**

- Minimum throughput sustained at the specified arrival rate.
- p95/p99 within SLOs or approved thresholds.
- Error, timeout, retry, and rejection rates within bounds.
- Queues do not grow steadily and return to baseline after bursts.

**Resource Budget Conditions**

- CPU time per unit or CPU cores stay within budget.
- Post-GC heap, live set, and container memory preserve headroom.
- GC pauses and GC time stay below thresholds.
- Off-heap/native memory, threads, file descriptors, sockets, and pools do not breach policy limits.
- No upward resource accumulation trend over time.

**Improvement Conditions**

- Target metric improves by at least the agreed minimum margin.
- Improvement exceeds typical measurement noise.
- Guardrail metrics do not regress past allowed bounds.
- Results repeat consistently across independent runs and representative workloads.

### 6.2. Writing Verifiable Criteria

Example of complete criteria:

> Under the standard workload of 70% lookups and 30% writes at 180 requests/second, with payloads and container settings locked to the benchmark profile, the change must reduce CPU time per completed request by at least 15% compared to baseline. Across valid runs, throughput must stay at or above 180 requests/second; p95 and p99 must stay within SLOs; error rate must not rise by more than 0.1 percentage points; post-GC heap and container memory must remain within budget; and no OOMs, pool timeouts, or continuously growing queues may occur.

Numbers in this example illustrate structure only. The 15% reduction, 180 requests/second rate, and error margin must be replaced by real service targets.

A usable criteria table:

| Group | Metric | Evaluation condition | Acceptance criterion |
|---|---|---|---|
| Workload | Arrival rate and mix | Standard measurement window | Achieves target rate and share |
| Throughput | Completed items/second | Same scope as arrival rate | Not below required floor |
| Latency | p95, p99 per group | Within steady window | Meets SLO |
| CPU | CPU time/work or cores | Same work type | Achieves minimum improvement |
| Heap | Post-GC live set, peak heap | Across multiple GC cycles | Within budget with no upward trend |
| Native/container | RSS, working set, direct memory | Same memory limit | Preserves policy headroom |
| GC | Pauses and total GC time | Same collector and workload | Within guardrails |
| Threads/pools | Queue wait, pool wait, concurrency | Same pool/worker caps | No pool exhaustion or prolonged backlogs |
| Stability | OOM, leaks, queue growth, errors | Sustained load | Zero incidents or accumulation trends |

### 6.3. Setting Thresholds to Match Service Objectives

No universal CPU, heap, or GC threshold fits every application. Acceptable levels depend on SLOs, scaling speed, workload traits, platform caps, and recovery time.

For example, 85% CPU may be fine for a scheduled batch job if it finishes before its deadline without disrupting interactive workloads and keeps headroom where needed. That same CPU level may be unsafe for an API facing unpredictable bursts and strict latency targets.

For memory, do not rely solely on a heap percentage threshold. Factor in live set, allocation rate, GC duration, container memory limit, and native usage. For pools, evaluate wait times and burst absorption rather than just max connection counts.

### 6.4. Alert Thresholds vs. Stop Conditions

**Alert thresholds** signal that a resource is nearing its budget or a metric is drifting. They trigger investigation before users are impacted.

**Stop conditions** mandate halting a test or rolling back due to operational risk, such as OOMs, error spikes above bounds, widespread pool timeouts, runaway queue growth, or severe latency breaches.

Define both over identical time windows with concrete actions. An alert triggered on a single transient CPU spike creates noise; waiting too long as memory nears its limit risks getting killed before operators react.

## 7. Example: Comparing Before and After Optimization

Suppose a team optimizes an API's JSON processing path. Standard workload is 100 requests/second with identical payloads and container configs. After warm-up, each run uses a 10-minute measurement window repeated multiple times.

| Metric | Before | After | Interpretation |
|---|---:|---:|---|
| Completion throughput | 100 requests/second | 100 requests/second | Equivalent load sustained |
| CPU time per request | 8 ms | 6 ms | 25% reduction |
| p95 latency | 120 ms | 112 ms | Improved |
| p99 latency | 260 ms | 255 ms | Slightly improved |
| Allocation per request | 42 KB | 30 KB | ~28.6% reduction |
| Post-GC heap | 620 MB | 610 MB | Nearly equivalent |
| Container working set | 1.1 GB | 1.08 GB | No increase |
| Error rate | 0.02% | 0.02% | Unchanged |

These figures are hypothetical examples. If independent runs confirm stability and deltas exceed measurement noise, you can conclude the change lowers CPU and allocation under the tested workload while honoring guardrails.

Suppose another trial reduces CPU time from 8 ms to 5 ms while p99 jumps from 260 ms to 420 ms, pool timeouts climb, and queue waits lengthen. Do not accept solely on CPU savings. The optimization may have lengthened connection hold times, introduced contention, or shifted cost onto another resource.

### 7.1. Reading Results in Context

When results diverge from baseline, verify in order:

1. Were arrival rate and workload mix truly equivalent?
2. Did completion throughput match or approach arrival rate in steady state?
3. Which work group and percentile saw latency shifts?
4. Did CPU time/work change or only CPU utilization?
5. How did post-GC heap, allocation rate, and live set change?
6. Did another resource become the bottleneck: native memory, threads, pools, sockets, I/O, or queues?
7. Are results repeatable across trials?

If CPU drops while throughput also drops, recompute CPU time per completed unit. If heap drops while container memory rises, check off-heap memory, thread stacks, and native allocations. If latency rises while CPU is low, inspect external dependency waits or pools.

## 8. Distinguishing Real Improvements from Measurement Noise

Every measurement exhibits variance. CPU thermals, background tasks, JIT, GC, caches, networks, DBs, and load generators all introduce jitter.

### 8.1. Using Distributions Instead of Single Samples

For each run, store time-series samples and suitable summary statistics: median, p95/p99, meaningful min/max, and spread/variance across runs. Never merge samples across trials if merging hides inter-run or inter-phase shifts.

For latency, store histograms or properly aggregated percentile structures. Never average per-instance p95 values and call that service-wide p95. Use compatible histogram buckets or appropriate raw data to aggregate percentiles accurately.

### 8.2. Requiring Improvements Larger Than Noise

If CPU time/work fluctuates by roughly 3% across runs, a 1% drop is insufficient to claim optimization. Increase repetitions, tighten environmental controls, or pick a less noisy metric.

Set minimum improvement bars based on observed baseline variance. For high-stakes benchmarks, apply confidence intervals or appropriate statistical tests. Complex statistics are not required for every metric, yet uncertainty must remain visible.

### 8.3. Never Discarding Unfavorable Runs Arbitrarily

Discard a run only for pre-defined or well-documented valid causes, such as load generator disconnects, node replacements, missing telemetry, or unscheduled background jobs stealing CPU. If a run surfaces OOMs, timeouts, or queue growth triggered by the change under test, that is evidence to preserve—not an outlier to delete.

### 8.4. Pairing Comparisons Whenever Possible

When environments drift over time, run baseline and candidate close together, alternating execution order on identical datasets. This dampens time-of-day, cache, and background-load effects. If comparing two instance groups in parallel, confirm identical nodes, quotas, dependency versions, and traffic.

## 9. Baselines for Sustained Load and Stability

Short runs miss leaks, queue buildup, or gradual resource growth. Long-running services require soak tests or extended production observation to inspect trends.

During sustained load, monitor:

- Post-GC heap and live set across many cycles.
- Direct/native memory and container working set.
- Open threads, file descriptors, and sockets.
- Connection pool leases, hold durations, and timeouts.
- Queue depth, oldest item age, and backlog drain time.
- GC pauses, throughput, and latency across time windows.

A stable system oscillates around a steady level. Watch for upward trends that fail to return after workload drops. After bursts end, record recovery time: do queues return to baseline, pools release connections, post-GC heap stabilize, and latency return within SLOs?

For leaks, do not rely on heap climbing inside one window. Compare live sets across equivalent GC cycles and inspect retained objects. For native leaks, heap can remain flat while RSS or container memory climbs; collect dedicated native telemetry.

## 10. Workflow for Establishing and Maintaining Baselines

Apply this workflow per service or workload group:

**1. Define the decision to support.** Clarify whether the baseline guides CPU tuning, heap reduction, throughput scaling, p99 protection, or capacity planning. Pick primary metrics and guardrails accordingly.

**2. Lock unit of work and workload.** Standardize definitions for logical work, attempts, completion status, arrival rate, mix, payloads, and concurrency.

**3. Lock measurement context.** Record app version, runtime, JVM flags, node/container specs, replicas, pools, dataset, and external dependency states.

**4. Select the metric suite.** Cover service quality and relevant resources. Each metric requires unit, scope, source, and aggregation rule.

**5. Write criteria before running.** Set targets, budgets, guardrails, minimum improvement thresholds, measurement windows, and abort conditions.

**6. Execute and validate data quality.** Warm up, measure steady state, and repeat; confirm real load, complete telemetry, and absence of unplanned events.

**7. Compute normalized metrics.** Calculate CPU/work, allocation/work, throughput, latency percentiles, resource utilization, and accumulation trends.

**8. Evaluate before/after.** Verify equivalent workloads, variance, improvement margins, and all guardrails. Inspect resources that might have become new bottlenecks.

**9. Archive the baseline record.** Save configs, workload scripts, versions, individual run results, aggregate statistics, dashboards, and sign-off decisions.

**10. Update when context shifts.** Create a new baseline whenever hardware, runtime, architecture, workload mix, or SLOs invalidate direct comparison with the old one.

## 11. Baseline and Optimization Result Template

A concise record can follow this structure:

| Field | What to record |
|---|---|
| Service/scope | Service name, endpoint or task group, environment |
| Measurement goal | Engineering question and decision supported |
| Versions | Commit, artifact, JVM, and configs |
| Infrastructure | Node type, vCPU, RAM, CPU/memory limits, replicas |
| Workload | Unit, rate, mix, concurrency, payloads, dataset |
| Procedure | Warm-up, measurement window, repetitions, abort conditions |
| Baseline | Throughput, latency, errors, CPU, heap, native, GC, threads, pools, queues |
| Criteria | Target, budget, guardrail, minimum improvement |
| Candidate results | Matching metrics and conditions as baseline |
| Assessment | PASS/FAIL, deltas, variance, limitations, and risks |
| Evidence | Dashboards, logs, profiles, scripts, and run timestamps |

Example verdict format:

> **PASS under defined workload:** CPU time per request dropped 18%, beating the 12% target; throughput held steady; p95 and p99 stayed within SLOs; post-GC heap, native memory, and error rate stayed within guardrails. Results repeated across three valid sessions. Conclusions apply strictly to the workload and configuration recorded in this profile.

If any guardrail is breached, the verdict must be FAIL or trigger further investigation per agreed rules. Never rewrite acceptance criteria after seeing results just to justify a change.

## 12. Common Mistakes

- **Recording only CPU and RAM:** omits latency, throughput, GC, native memory, pools, and queues.
- **Omitting workload details:** compares two runs with different rates or work mixes.
- **Using CPU percentage as the sole efficiency metric:** ignores throughput and CPU time per unit.
- **Measuring too soon after startup:** JIT, caches, and pools have not stabilized.
- **Picking the single best run:** conceals variance and produces unreliable conclusions.
- **Using instantaneous heap used:** confuses allocation cycles with post-GC live set.
- **Ignoring container memory:** low heap yet high native memory or thread stacks push the container past its limit.
- **Setting only average thresholds:** p99, bursts, or pool wait times can degrade severely.
- **Skipping sustained-load checks:** misses leaks, growing queues, and unclosed resources.
- **Failing to archive configs and scripts:** makes baselines irreproducible weeks or months later.
- **Changing criteria post-run:** introduces bias and undermines auditability.

## 13. Pre-Approval Checklist for an Optimization

- [ ] Baseline records application version, runtime configuration, and infrastructure clearly.
- [ ] Unit of work, workload mix, arrival rate, concurrency, and payloads are documented.
- [ ] Environments and datasets match between baseline and candidate.
- [ ] Proper warm-up and steady-state measurement windows are applied.
- [ ] Sufficient repetitions are run with variance recorded.
- [ ] Throughput, latency percentiles, errors, and retries are measured alongside resource metrics.
- [ ] CPU is evaluated by both overall utilization and per-unit cost.
- [ ] Post-GC heap, allocation, live set, native memory, and container memory are inspected.
- [ ] Relevant threads, files, sockets, connection pools, buffers, and queues are monitored.
- [ ] Targets, budgets, guardrails, and abort thresholds were agreed before measurement.
- [ ] Improvement exceeds measurement noise and is repeatable.
- [ ] No regressions exceed bounds across latency, errors, memory, pools, or recovery capability.
- [ ] Records, scripts, dashboards, and individual run results are archived for reuse.

Baselines and acceptance criteria give development and operations teams a shared reference point. When workloads, environments, and measurement methods are controlled, teams can pinpoint which changes genuinely cut runtime cost, which merely shift pressure to another resource, and when an improvement is safe to ship.
