# Verifying GC Configuration Changes with Representative Load

## 1. Why verify with realistic workloads?

Changing the garbage collector (GC), heap size, or JVM parameters can alter pause times, throughput, CPU consumption, and memory footprint. A configuration that cuts pauses in a microbenchmark may fail to improve service p99 latency; a configuration that boosts throughput may push CPU or RSS past container budgets during sustained load.

Therefore, GC configuration decisions should rely on controlled experiments using representative workloads. The goal is answering three questions:

1. Does the new configuration improve the targeted service metric?
2. Is that improvement achieved within CPU, heap, native memory, and container limits?
3. Are the results reproducible when re-run under identical conditions?

Within `RUNTIME_RESOURCE_MANAGEMENT`, GC is one part of managing runtime CPU and memory. Verification must observe GC alongside the application, dependencies, and container. GC logs alone cannot reveal full request experience or system load capacity.

## 2. Start with a hypothesis and acceptance criteria

Do not begin by randomly tweaking JVM flags. First describe the observed problem and why you believe GC settings affect it.

Example hypotheses:

- p99 latency rises because stop-the-world pauses overlap critical requests; testing another collector could lower tail latency.
- GC consumes heavy CPU, starving application threads; tuning heap or collector could reduce total CPU cost.
- Heap occupancy climbs rapidly and allocation stalls appear during bursts; verify heap budget, allocation rate, and reclamation capacity before switching collectors.
- Concurrent GC raises CPU throttling in low-quota containers; another collector or higher CPU budget could improve stability.

A solid hypothesis specifies current metrics, suspected cause, planned change, and falsification criteria.

| Element | Question to define |
|---|---|
| Problem | Are p99 latency, throughput, GC pauses, CPU, or memory missing targets? |
| Scope | Endpoint, batch job, service, or entire process? |
| Hypothesis | Through what mechanism will the GC change have an impact? |
| Primary metric | Which metric defines success? |
| Guardrails | What thresholds must CPU, RSS, error rate, timeouts, or memory headroom never breach? |
| Stop condition | When must the test halt or roll back? |

Acceptance criteria must be defined before running tests. Picking favorable metrics after inspecting results invites confirmation bias.

## 3. Building a representative workload

A representative workload simulates characteristics affecting allocation, live set, GC, and response times in production. Raising requests per second while using payloads and execution paths unlike production does not yield a trustworthy comparison.

### 3.1. Business mix and request distribution

Collect or specify:

- Request proportions by endpoint and operation type.
- Read/write ratios, cache hit/miss rates, and key business branches.
- Mean, p95, p99, and maximum allowed payload sizes.
- Data type distributions, collection element counts, and object graph depth.
- Success, error, retry, and cancellation rates.
- Frequency of background tasks, schedulers, batches, and async processing.

If production serves diverse request types, a load test hitting only the lightest endpoint underestimates allocations and misses contention across workflows.

### 3.2. Data and application state

Test datasets must match real scale and distributions. Too small a dataset can fit entirely in caches, masking I/O and shifting allocations. Too simple a dataset can also let JIT optimize an unrepresentative execution path.

Clarify for each run whether it will:

- Start with cold or warmed-up caches.
- Reuse or create fresh sessions, objects, and connections.
- Read existing data or write new records.
- Use the same dataset or a freshly reset dataset.
- Coincide with background jobs or periodic schedules during measurement.

If cache warm-up is normal operation, place it in a dedicated warm-up phase. Never let cache states differ accidentally between baseline and candidate.

### 3.3. Concurrency and object retention duration

Concurrency governs how many requests, payloads, and object graphs coexist on the heap. A workload matching production throughput at lower concurrency can exhibit a substantially lower peak live set.

Measure or estimate:

- In-flight request count.
- Active workers and queued tasks.
- Processing times and dependency wait times.
- Data sizes retained throughout each request.
- Connection, buffer, and context retention durations.

Reproduce both normal load and bursts. If the service routinely sees brief spikes, testing steady-state alone misses conditions that trigger allocation bursts and GC pressure.

## 4. Selecting an appropriate load-generation model

Two common models are open workloads and closed workloads. They simulate different traffic sources.

### 4.1. Open workload

An open workload emits requests at a predetermined arrival rate independent of system response time. For instance, the load generator sends 2,000 requests/second whether the service responds fast or slowly.

This model fits requests arriving from users, queues, or external systems whose arrival rate does not immediately throttle down when the service slows. It exposes backlogs, queue growth, and whether the system sustains throughput under fixed arrival rates.

If the system falls behind, queues grow and latency/rejections climb. This is an essential signal when validating GC under overload.

### 4.2. Closed workload

A closed workload uses a fixed pool of virtual clients. Each client sends its next request only after the prior request finishes, optionally plus think time. As response time rises, request submission rate drops automatically.

This fits interactive user groups with bounded concurrent sessions. However, if used to simulate an independent traffic source, request rate drops precisely when the system slows down, masking overload severity.

### 4.3. Using both when needed

If production mixes interactive users and continuous event producers, test both models. Record arrival rate, virtual users, think time, and how the load generator handles slow requests.

Load generators themselves must have ample capacity. Monitor generator CPU, memory, network, and queues; if the generator saturates, application throughput numbers become unreliable.

## 5. Fixing the comparison environment

To isolate effects of GC configuration, hold other conditions consistent between baseline and candidate.

| Factor | Keep fixed or record |
|---|---|
| JVM | Same vendor, JDK version, and build |
| Runtime flags | Record all flags; change only the target group under test |
| CPU | Same node type, core topology, quota, and CPU limit |
| Memory | Same container memory limit and overall budget |
| Heap | Keep `-Xms`/`-Xmx` equivalent when comparing collectors if appropriate; note explicitly if changed |
| Application | Same artifact, dependencies, and business configuration |
| Data | Same dataset, distribution, and initial state |
| Dependencies | Same database, cache, network path, and downstream limits |
| Load generator | Same machine, version, script, and configuration |
| Observability | Same collection setup for GC logs, JFR, metrics, and traces |

When comparing two collectors, holding heap budgets and container limits equal avoids mistaking extra memory given to the candidate for algorithmic superiority. Some collectors have different memory needs or trade-offs; if a candidate requires a different heap, document it as part of the test configuration and evaluate total memory footprint.

Do not change collector, heap size, thread pools, connection pools, and workload simultaneously. When multiple factors shift together, attribution becomes impossible.

### 5.1. Recording full configuration

For every run, archive:

- Commit or artifact version.
- JDK vendor/version and JVM flags.
- Collector name and heap settings.
- Container CPU/memory requests, limits, or quotas.
- Image, node, and OS versions.
- Dataset, workload script, arrival rate, and concurrency.
- Warm-up, measurement, and soak durations.
- Dependency versions and cache state.

GC flags can change across JDKs or vendors. Never copy a flag from an old blog post without verifying support in your active runtime.

## 6. Establishing a baseline before making changes

The baseline is the measurement of the current configuration under defined conditions. Do not use a single run as a baseline if the system exhibits notable variance.

Baseline workflow:

1. Start a fresh JVM process with the current configuration.
2. Wait until the app is ready and completes warm-up per defined criteria.
3. Run the representative workload at target load.
4. Measure throughput, latency percentiles, error rate, CPU, memory, and GC.
5. Run bursts or soak tests if included in verification goals.
6. Repeat across multiple independent processes/forks.
7. Record result distributions and run-to-run variance.

Separate cold-start, warm-up, and steady-state. If startup time is an SLO, measure it in its own dedicated test; never blend startup with steady-state throughput.

The baseline must reach comparable stability across runs. If caching, JIT compilation, or background tasks still swing wildly, investigate before locking baseline metrics.

## 7. Designing GC change experiments

Each test should answer a clear question. For example: "Under identical workload and memory limits, does the candidate cut p99 latency while keeping CPU and RSS inside guardrails?"

A test sequence may include:

1. **Baseline:** currently deployed configuration.
2. **Candidate A:** change collector while holding all else fixed.
3. **Candidate B:** if needed, change one targeted heap or GC parameter.
4. **Repeat:** re-run configurations in varied order where feasible to minimize time, node, and dependency drift.
5. **Compare:** evaluate primary metrics and every guardrail.

You do not need to test every collector listed in JVM docs. Test only candidates suited to your latency/throughput goals, JDK version, and CPU/memory budgets.

### 7.1. Changing the collector

When comparing collectors, hold workload, JDK, heap budget, CPU quota, and container limits constant if possible. Record defaults or required flags for each collector. Collectors can differ in concurrent work and memory overhead; those differences are part of the measured outcome.

### 7.2. Changing heap size

If suspecting an undersized or oversized heap, test heap resizing in a separate experiment. A larger heap can reduce collection frequency yet increase memory commitment or shift phase costs/durations. A smaller heap can shrink footprint yet raise allocation pressure and GC frequency.

Do not conclude a larger heap is better merely because GC count falls. Inspect pauses, throughput, CPU, RSS, and memory headroom.

### 7.3. Changing pause goals or collector flags

Settings like pause-time goals are control/heuristic targets, not guarantees every pause stays below the configured value. Pushing for tighter pauses can drive higher collector CPU or alter throughput. Change only one parameter group once you understand its purpose and semantics for your JDK version.

## 8. Load phases to verify

A thorough verification goes beyond steady-state alone.

| Phase | Purpose | What to observe |
|---|---|---|
| Smoke | Confirm app starts and serves requests | Config errors, startup, readiness |
| Warm-up | Warm JIT, caches, and pools | Compilation, allocation, GC, and latency trends |
| Ramp-up | Step up load incrementally | Saturation onset, queues, and throughput |
| Steady-state | Hold target load long enough | Throughput, latency, GC CPU, live set |
| Burst | Short-term load spike | Allocation bursts, pauses, queue growth, recovery |
| Stress | Controlled overload beyond target | Rejections, timeouts, OOM risk, degradation behavior |
| Soak | Sustained long-duration load | Heap trend, leaks, native memory, GC cycles |
| Recovery | Drop load after burst/stress | Queue drain, heap/live set, latency recovery |

Not every environment requires stressing to the point of OOM. The goal is understanding limits and controlled rejection behavior without harming shared dependencies or other environments.

## 9. Measuring application and GC metrics together

### 9.1. Application metrics

- Successful throughput: requests or tasks completed successfully per second.
- Response time: p50, p95, p99, and p99.9 if needed.
- Error rate: application errors, timeouts, rejections, and retries.
- Queue depth and age of oldest queued work.
- In-flight requests and actual concurrency.

Measure completed requests, not just submitted requests. If the system returns many errors or triggers retries, submitted rate can climb while useful business throughput drops.

### 9.2. GC and heap metrics

- GC count, collection type, cause, and duration.
- STW pause distribution, max pause, and total pause time.
- Concurrent cycle duration and CPU consumed by GC if separable.
- Heap used, committed, max, and occupancy.
- Post-collection live-set estimate.
- Allocation rate and allocations by class/site.
- Promotion, evacuation failures, or allocation stalls depending on collector.

A high GC count is not automatically bad. Inspect how much each cycle reclaims, how long pauses last, and whether throughput/latency suffer.

### 9.3. CPU and container metrics

- Process/container CPU usage.
- CPU time of application threads vs. GC/compiler threads if supported by tools.
- CPU throttling and throttled duration.
- RSS/working set, memory limit, and OOM events.
- Direct buffers, native memory, thread counts, and related pools.

Concurrent GC can cut pauses while consuming CPU alongside the application. In low-quota containers, this can starve application threads or trigger throttling.

### 9.4. Metric interpretation table

| Metric | Meaning | Do not conclude from this metric alone |
|---|---|---|
| GC pause p99 | Tail of GC event pause distribution | Does not equal request p99 response time |
| Total GC time | Time spent on GC in the window | Does not tell which requests were impacted |
| Heap after GC | Estimate of surviving objects | Does not represent total RSS/native memory |
| Allocation rate | Object creation speed | Does not prove a memory leak |
| Process CPU | Total CPU of the process | Does not separate application from GC without profiling |
| RSS/container memory | Resident/working-set memory per environment | Does not replace heap used/committed |
| Throughput | Completed work count | Must be read alongside error rate and latency |
| p99 latency | Tail request latency | Must be tied to GC pauses, dependencies, and queues |

## 10. Computing comparison metrics

### 10.1. Percentage change

For a metric with baseline value \(B\) and candidate value \(C\):

\[
\text{Change (\%)} = \frac{C-B}{B}\times 100
\]

For lower-is-better metrics like p99 latency or CPU time/op, negative values mean reduction. For throughput, positive values generally mean improvement. Always document the good/bad direction for every metric.

### 10.2. Pause time ratio

You can estimate the fraction of measurement time paused by GC pauses via:

\[
\text{Pause ratio} = \frac{\text{Total STW pause time}}{\text{Elapsed measurement time}}\times 100\%
\]

This is the logged total pause fraction, not a substitute for pause distribution or request latency. A few brief pauses hitting critical requests can still skew p99.

### 10.3. CPU cost per request

Given process CPU time during the measurement window and successfully completed requests:

\[
\text{CPU seconds/request} =
\frac{\Delta \text{Process CPU time}}{\text{Successful completed requests}}
\]

This reflects total process CPU, potentially including GC, JIT, and background tasks. To isolate GC CPU, use tools reporting per-thread or event CPU; never substitute total GC pause duration for GC CPU time.

### 10.4. Memory headroom

\[
\text{Memory headroom} =
\text{Container memory limit} - \text{Observed peak memory}
\]

Measure peaks during bursts and soak tests, not just averages. Headroom must cover fluctuations, native allocations, thread stacks, and off-heap runtime activity.

## 11. Repeating runs and handling measurement noise

GC and JVM performance fluctuate due to JIT profiles, caches, CPU frequency, background tasks, node contention, and dependency state. One good run never proves a candidate is better.

Practices to cut noise:

- Use a fresh JVM process per run so prior profiles and heap states do not bleed into the next run.
- Run multiple independent trials; trial count depends on variance and testing cost.
- Alternate baseline/candidate run order where possible to minimize time-based drift.
- Keep warm-up and measurement durations, workload, and dataset identical.
- Record CPU throttling, node contention, and load-generator health.
- Report medians, percentiles, or variance ranges across runs, not just a single mean.
- Never discard outliers without identifying their cause and defining exclusion rules before analysis.

If the gap between two configurations is smaller than run-to-run variance, evidence is insufficient to adopt the new setting. Add more runs or lengthen the measurement window.

## 12. Example: latency drops while CPU and memory rise

Suppose a service has an SLO of p99 response time under 150 ms, target throughput of at least 4,900 requests/second, CPU under 85%, and RSS under 3.6 GiB. Two configurations are measured under identical workload and container limits.

| Metric | Baseline: G1 | Candidate: ZGC |
|---|---:|---:|
| Successful throughput | 5,000 req/s | 4,950 req/s |
| p99 response time | 180 ms | 125 ms |
| p99 STW pause | 42 ms | 1.8 ms |
| Process CPU | 72% | 79% |
| Peak RSS | 3.1 GiB | 3.4 GiB |
| Error rate | 0.08% | 0.09% |

Percentage change in p99 response time:

\[
\frac{125-180}{180}\times100 \approx -30.6\%
\]

Throughput dipped roughly 1%, CPU rose 7 percentage points, and peak RSS climbed 0.3 GiB. The candidate improves p99 and stays within the assumed guardrails, though memory headroom shrinks to around 0.2 GiB below the 3.6 GiB RSS threshold.

Do not conclude from this table alone. Also check:

- Do results repeat across multiple JVM processes?
- Does the candidate sustain p99 during soak and burst phases?
- Does RSS/native memory keep creeping upward over time?
- Does CPU throttling rise during peak traffic?
- Do errors, retries, and queues shift meaningfully?
- Do critical endpoints show the same improvement?

If the candidate shines only in steady-state while losing headroom under bursts, it is not ready for operations. You may need to tune heap budget, concurrency, or load limits and re-verify as a new candidate.

## 13. Interpreting outcomes by scenario

| Observation | Hypothesis to verify | Next step |
|---|---|---|
| Pauses drop, p99 unchanged | Requests wait on dependencies, queues, or locks | Use traces and thread profiling to locate waits |
| Pauses drop, CPU spikes | Concurrent GC consumes extra CPU or quota is tight | Inspect GC thread CPU and throttling; review CPU headroom |
| Throughput rises, p99 worsens | System nears saturation or tail requests stretch | Lower target load, inspect queues and service times |
| GC count drops, peak heap rises | Fewer cycles yet higher per-cycle occupancy | Inspect live set, allocation stalls, and RSS |
| Heap after GC climbs during soak | Object retention, cache/queue growth, or rising load | Heap histogram, dump, dominator tree, and paths to GC roots |
| RSS climbs while heap stays steady | Native/direct memory, thread stacks, or mappings growing | NMT, direct buffer metrics, and container memory |
| Candidate looks good in short test, degrades in soak | Leaks, cache growth, fragmentation, or thermal/CPU contention | Extend run duration and compare time-series trends |
| Throughput drops alongside rising throttling | CPU quota too small for application plus GC | Measure CPU demand, reduce contention, or review quota |

This table proposes hypotheses to test, not automatic conclusions. One symptom can have multiple simultaneous causes.

## 14. Production verification via canary

Once a candidate passes test-environment criteria, deploy a canary to a small slice of traffic or an observable, rollback-ready subset of instances.

Canary workflow:

1. Select instance groups with load and dependencies matching the baseline group.
2. Deploy the candidate with documented settings and fast rollback capability.
3. Compare over matching time windows and workload mixes.
4. Watch p95/p99, successful throughput, error rate, GC pauses, CPU, throttling, RSS, and OOMs.
5. Ramp traffic share incrementally while guardrails hold.
6. Roll back if primary metrics or guardrails breach defined thresholds.

Do not compare an off-peak canary against a peak-hour baseline and attribute differences to GC. If traffic cannot be split evenly, normalize by request type, arrival rate, and dependency state.

### 14.1. Rollback triggers

Pre-define conditions such as:

- p99 or error rate breaches SLO for a specified interval.
- Successful throughput drops below threshold.
- CPU throttling exceeds budget.
- RSS approaches the memory limit or OOM events occur.
- Queues fail to drain after bursts or recovery drags.
- GC pauses or allocation stalls spike abnormally.

Rollback must restore instances to the known-stable configuration. Record timestamps, versions, and before/after metrics for post-analysis.

## 15. Experiment report template

Reports can follow this structure:

| Item | Details to record |
|---|---|
| Objective | Problem statement and hypothesis to test |
| Candidate | Collector, heap sizes, and modified flags |
| Runtime | JDK vendor/version, artifact, and container image |
| Environment | CPU/memory limits, nodes, dependencies, and load generator |
| Workload | Request mix, dataset, arrival rate, concurrency, and payloads |
| Procedure | Warm-up, ramp-up, steady-state, burst, soak, and iteration counts |
| Application results | Throughput, p50/p95/p99, errors, retries, and queues |
| GC results | Pause distribution, total pause, cycle durations, allocations, and live set |
| Resources | CPU, throttling, RSS, native memory, and headroom |
| Conclusion | Pass/fail against criteria, trade-offs, and remaining limits |
| Decision | Keep baseline, test new candidate, canary, or roll back |

Save both exact configurations and workload scripts so others can reproduce results. Never archive only dashboard screenshots or a single final p99 figure.

## 16. Common mistakes

- Running only tiny benchmarks or unrepresentative synthetic workloads.
- Changing multiple JVM flags and application settings simultaneously.
- Comparing runs across different JDKs, CPU quotas, datasets, or dependencies.
- Measuring immediately after startup without isolating JIT/warm-up.
- Looking only at GC pauses while ignoring request latency and throughput.
- Looking only at heap while ignoring RSS, direct/native memory, and container limits.
- Using closed workloads to simulate open traffic without noticing submission rate drops on slowdowns.
- Drawing conclusions from a single run or single average value.
- Ignoring CPU throttling and load-generator saturation.
- Picking a candidate with better latency even when error rates or memory headroom fail.
- Skipping burst, soak, and recovery verification.
- Launching a canary without guardrails and a rollback plan.

## 17. Pre-acceptance checklist for GC changes

- [ ] Hypothesis and primary metrics defined upfront.
- [ ] Workload, dataset, request mix, and concurrency represent production.
- [ ] Open/closed model matches the real traffic source.
- [ ] JDK, artifact, CPU quota, memory limit, and dependencies kept consistent.
- [ ] Warm-up isolated from measurement.
- [ ] Baseline established across multiple independent runs.
- [ ] Measured successful throughput, latency percentiles, errors, and queues.
- [ ] Measured GC pauses, cycles, allocation rate, live set, and GC CPU if available.
- [ ] Measured process/container CPU, throttling, RSS, and native memory.
- [ ] Candidate meets SLOs and all guardrails across steady-state, burst, and soak.
- [ ] Results are reproducible with variance reported.
- [ ] Canary has explicit rollback conditions.

## 18. Operational principles

- Every GC configuration change is a hypothesis requiring validation under representative load.
- Keep environment, workload, and resource budgets consistent so comparisons remain valid.
- Evaluate GC together with throughput, latency, CPU, memory, and error rates.
- Separate cold-start, warm-up, steady-state, burst, soak, and recovery phases.
- Run multiple independent trials and report variance.
- Pick settings against overall SLOs and guardrails, never optimizing one metric in isolation.
- Canary rollouts and rollback plans are essential parts of validation before broad deployment.

A GC configuration is worth adopting only when it improves service objectives under representative load, stays within CPU and memory budgets, and yields reproducible results. Controlled testing separates real gains from measurement noise while exposing the operational trade-offs the system will carry in production.