# Verifying Changes with Metrics and Identifying Bottleneck Migration

## 1. Why must optimizations be verified with metrics?

A change that looks faster in code does not necessarily make the running system faster. Eliminating a loop may cut CPU while increasing database queries. Adding a cache may lower one endpoint's latency while raising memory pressure and triggering more frequent garbage collection. Adding workers may raise throughput initially, then sharply increase lock contention, context switching, or queueing.

Performance optimization should therefore be treated as a testable hypothesis: which change is expected to improve which metric, under which workload, and at what trade-off? Measure a baseline before the change, measure the candidate afterward under equivalent conditions, then verify whether the gain is stable and whether the bottleneck migrated elsewhere.

**Bottleneck migration** is the phenomenon where the performance-limiting bottleneck shifts after an earlier bottleneck is alleviated. A service initially limited by its database may become limited by CPU serialization once queries are optimized. Once CPU is optimized further, network or lock contention may dominate. This is normal: optimizing a system is an iterative process of identifying and addressing the current constraint.

This lesson belongs to the **Performance** chapter of the **RUNTIME_FUNDAMENTALS — Understanding runtimes independent of programming languages** module. Runtime here means program and software runtime in general, not belonging to a specific programming language. These methods apply to native executables, interpreters, VMs, JIT/AOT runtimes, services, workers, desktop/mobile applications, and distributed systems.

After this lesson, learners can:

- Formulate optimization hypotheses and choose suitable metrics.
- Establish repeatable baseline/candidate benchmarks.
- Select representative workloads and control confounding variables.
- Read latency distributions, throughput, resource utilization, and saturation.
- Distinguish real bottlenecks from symptoms or correlations.
- Use profilers, traces, counters, and queue metrics to find root causes.
- Apply Amdahl's Law, Little's Law, and queueing thinking.
- Recognize bottleneck migration after each optimization pass.
- Evaluate trade-offs, regressions, and practical significance.
- Write clear performance reports with metrics, limitations, and decisions.

## 2. Performance optimization is an empirical cycle

A repeatable performance workflow comprises:

1. Define product goals or SLOs.
2. Choose a representative workload and execution conditions.
3. Measure the baseline and verify data quality.
4. Form a bottleneck hypothesis.
5. Apply one testable change.
6. Measure the candidate under identical conditions.
7. Compare multiple metrics, not just a single number.
8. Identify new bottlenecks and trade-offs.
9. Keep, tune, or roll back the change.
10. Store results for a reliable future baseline.

~~~mermaid
flowchart TD
    A["Goal and SLO"]
    B["Representative workload"]
    C["Measure baseline"]
    D["Form bottleneck hypothesis"]
    E["Make one controlled change"]
    F["Measure candidate"]
    G["Compare and validate"]
    H{"Improvement and no unacceptable regression?"}
    I["Keep change and update baseline"]
    J["Adjust or rollback"]
    K["Find next bottleneck"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|"Yes"| I --> K
    H -->|"No"| J --> D
    K --> D
~~~

Without a baseline, you cannot tell whether a change improved or degraded the system. If the workload shifts between two runs, observed differences may stem from the workload rather than the code.

## 3. Start from goals, not from a single number

Performance has multiple dimensions:

- Users need faster responses.
- The system needs to process more requests.
- The service needs lower CPU or memory to cut costs.
- Workers need to finish batches within a time window.
- Devices need lower power consumption.
- The runtime needs shorter startup time or pauses.

A change can improve one dimension while hurting another. For example, precomputation and caching can cut latency while increasing memory footprint; raising concurrency can boost throughput while worsening p99.

Before measuring, define the primary metric and non-negotiable guardrails—for instance, lowering p95 latency while keeping error rate, memory, and CPU cost within budgets.

## 4. Turn goals into falsifiable hypotheses

A good hypothesis states explicitly:

- **Suspected cause:** which operation or resource is limiting.
- **Change:** what will be modified.
- **Expected impact:** which metric moves and in which direction.
- **Scope:** which endpoints, workloads, runtime modes, or configs are affected.
- **Risks:** which metrics might degrade.

Example:

> Hypothesis: Search endpoint p95 is high because each request executes multiple sequential queries. Combining independent queries into a single batch will reduce p95 on multi-result workloads while keeping database CPU and memory within budget.

This hypothesis can be refuted if query time does not dominate latency, or if batching increases lock/connection contention.

## 5. Choose a representative workload

Benchmarks are meaningful only when workloads resemble what the system actually processes. Specify:

- Request/operation type mix.
- Input and output sizes.
- Data distributions, cache hits/misses, and locality.
- Concurrency and arrival rate.
- Error, timeout, and retry rates.
- Run duration and burst patterns.
- Initial system state before starting.

A benchmark using tiny inputs, warm caches, and a single thread fails to represent production with large payloads, cache misses, and concurrent requests.

## 6. Workload profiles and workload mix

A system usually serves multiple operation types with differing costs. Workload mix defines their proportions.

Example:

| Operation | Assumed share | Characteristics |
| --- | ---: | --- |
| Read/cache hit | 70% | Minimal I/O, mostly memory operations. |
| Read/cache miss | 20% | Hits database or storage. |
| Write/update | 8% | Includes validation and transactions. |
| Report/export | 2% | High CPU and I/O, large payloads. |

These shares are illustrative. If a benchmark raises report share from 2% to 30%, throughput and latency change even with zero code changes. Keep workload mix fixed when comparing and document every change.

## 7. Baselines must describe both code and environment

A baseline is the reference measurement of a defined version/configuration. Record:

- Source revision or binary build ID.
- Runtime version and execution mode.
- Compiler/JIT options.
- OS/kernel and CPU architecture.
- CPU/memory quotas, container/VM, and power mode.
- Dependency versions and service configuration.
- Dataset, seed, and workload generator.
- Warm-up policy and cache state.
- Repetition count, duration, and run timestamp.

Latency numbers without metadata are hard to reproduce and easy to misinterpret.

## 8. Measure baseline and candidate fairly

To compare fairly:

1. Use the same workload, inputs, and dataset.
2. Use identical hardware or equivalent environments.
3. Keep runtime, dependencies, and settings constant outside the tested change.
4. Apply identical warm-up and cache policies.
5. Run long enough to exclude startup transients if targeting steady state.
6. Repeat multiple times.
7. Where possible, interleave or randomize baseline/candidate order to reduce bias from thermals, background load, or environmental drift.

Never run the baseline during off-peak hours and the candidate during peak hours and compare them directly. In shared environments, record noisy neighbors and background load.

## 9. Change one interpretable factor at a time

If a release changes an algorithm, runtime version, database index, worker count, and cache policy simultaneously, improved numbers cannot tell you which factor caused the gain.

Change one factor independently whenever possible. For interacting factors, use structured designs such as factorial experiments or compare combinations incrementally. Record the commit/config for each candidate.

Changing a single factor is not always possible; nevertheless, know exactly which factors changed together to avoid over-claiming causation.

## 10. Latency: measure distributions rather than averages alone

Latency is the time an operation takes to finish. Latency distributions generally matter more than single averages:

- **Mean:** arithmetic average.
- **Median/p50:** half of observations fall at or below this value.
- **p90/p95/p99:** percentiles capturing the tail of the distribution.
- **Max:** largest observation, highly sensitive to outliers and measurement duration.

The mean can drop while p99 rises. This happens when most requests speed up while a small group hits queueing, GC pauses, or slow dependencies.

Choose percentiles tied to product/SLO goals and always record sample counts. p99 from dozens of requests lacks the stability of p99 from millions of requests.

## 11. Throughput and goodput

**Throughput** is completed operations per unit time, such as requests/second or jobs/minute.

**Goodput** is useful work completed successfully, excluding errors, retries, or invalid data as defined by the system.

High throughput is not necessarily good if error rates climb or results are wrong. In benchmarks, record attempted, completed, successful, failed, and retried requests.

If a system accepts 10,000 requests/second yet completes only 7,000 successfully, looking at ingress rate alone misrepresents real capacity.

## 12. Resource utilization and saturation

Commonly tracked resource metrics:

- CPU utilization and CPU time.
- Memory working set, RSS, heap, and allocation rate.
- GC frequency/pauses or allocator activity.
- Disk IOPS, throughput, and queue depth.
- Network throughput, retransmissions, and connection count.
- Lock contention, context switches, and thread scheduling.
- Queue depth, worker utilization, and connection pool occupancy.

Utilization shows how much resource is actively used; saturation shows whether demand exceeds serving capability, typically visible as queues, wait time, or throttling.

90% CPU may mean the workload uses CPU efficiently; 30% CPU can still come with high latency if requests wait on a database connection or exclusive lock.

## 13. Do not confuse correlation with a bottleneck

A metric rising alongside latency does not prove causation. Examples:

- Rising memory may simply reflect higher traffic, not a leak.
- Rising CPU may result from a retry storm triggered by a slow dependency.
- Rising queue depth may stem from producer bursts rather than slower consumers.
- GC pauses may coincide with latency spikes without being the sole cause.

Seek evidence along the request path: trace/span durations, profiles, queue wait, lock owners, I/O waits, or controlled experiments. A credible bottleneck has an explainable mechanism and shifts measurably when targeted directly.

## 14. Use profilers to locate where resources are spent

Profilers help pinpoint:

- CPU hot spots.
- Allocation hot spots.
- Heap retention.
- Lock contention.
- Blocking and I/O waits.
- Native versus managed execution.
- Call frequency and cost per call.

A CPU profiler alone does not explain all latency. If requests mostly wait on the network, CPU profiles may look quiet. Combine CPU profiles with traces, scheduler data, and resource metrics.

Profilers carry overhead too; use matching settings between baseline and candidate, or quantify the observer effect before comparing.

## 15. CPU-bound, I/O-bound, and wait-bound

A workload can be constrained by:

- **CPU-bound:** requires more instructions than the CPU can supply.
- **I/O-bound:** waiting on disk, network, or storage.
- **Wait/coordination-bound:** waiting on locks, semaphores, queues, workers, or other services.
- **Memory-bound:** constrained by bandwidth, latency, cache misses, or memory capacity.

Optimizing CPU loops helps little if requests mostly wait on a database. Adding threads helps little if storage is already saturated; it can worsen contention and queueing.

Determine where operations spend time before choosing an optimization technique.

## 16. Amdahl's Law and overall improvement limits

Amdahl's Law bounds total speedup when optimizing only part of a workload. If the optimized portion accounts for fraction \(P\) of total time and is sped up by a factor of \(S\), the ideal overall speedup is:

\[
Speedup = \frac{1}{(1-P)+\frac{P}{S}}
\]

For example, if a step accounts for 40% of total time and becomes 4x faster:

\[
Speedup = \frac{1}{0.6+\frac{0.4}{4}} \approx 1.43
\]

The overall program is only about 1.43x faster in the ideal model. The remaining 60% becomes a larger share after optimization.

This explains why resolving one bottleneck brings another into prominence. In practice, queueing, parallelism, contention, and side costs also apply, so outcomes can differ from the simple formula.

## 17. Little's Law and concurrency, throughput, and latency

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items inside the system.
- \(\lambda\): average throughput/arrival rate within the same scope.
- \(W\): average time a work item spends in the system.

If throughput holds steady while latency rises, in-flight work in the system tends to rise. Queues and in-flight requests accumulate, consuming memory and driving up timeouts.

Little's Law does not say raising concurrency always raises throughput. Once resources saturate, adding concurrent requests may only lengthen queues and increase latency.

## 18. Queueing and saturation

When the arrival rate nears service capacity, queueing delay can jump rapidly. A service may handle moderate load smoothly yet see p99 spike sharply near saturation.

~~~mermaid
flowchart LR
    A["Incoming work"]
    B["Queue"]
    C["Workers / service capacity"]
    D["Completed work"]
    E["Queue grows when arrival exceeds service"]
    A --> B --> C --> D
    B -.-> E
~~~

To diagnose, measure separately:

- Queue wait time.
- Service/processing time.
- End-to-end latency.
- Arrival rate and completion rate.
- Active workers and queued work.

If service time stays flat while end-to-end latency grows, queueing or upstream waits are likely causes. If service time grows, check internal resources and dependencies.

## 19. Why do bottlenecks migrate?

A request traverses multiple phases. Total time may include parsing, computation, lock wait, database, network, serialization, and response writes.

Initially, the database might consume 70% of latency. After queries are cached or tuned, database time falls to 15%; CPU serialization, previously 10%, becomes a larger fraction. If serialization is optimized next, network or queueing may become the next constraint.

~~~mermaid
flowchart TD
    A["Initial system"]
    B["Database dominates"]
    C["Optimize database"]
    D["CPU / serialization becomes visible"]
    E["Optimize CPU path"]
    F["Network / queue / lock becomes limiting"]
    A --> B --> C --> D --> E --> F
~~~

Bottleneck migration does not necessarily mean the system got slower. It typically indicates an earlier limit was relaxed and the next constraint now governs total performance.

## 20. Quantitative example of bottleneck migration

Suppose initial request latency is broken down as:

| Phase | Before optimization | After database optimization |
| --- | ---: | ---: |
| Database | 70 ms | 15 ms |
| CPU/serialization | 10 ms | 10 ms |
| Network/other | 20 ms | 20 ms |
| Total | 100 ms | 45 ms |

The database no longer dominates total time. CPU/serialization now accounts for roughly 22% of total latency—a larger share even though its absolute time stayed unchanged. Network/other likewise grew as a proportion.

Do not keep optimizing the database purely because it used to be the bottleneck. Re-profile and re-trace the candidate to pick the next target.

## 21. Bottlenecks can shift between resources

Common migration chains include:

- CPU optimization increases memory allocations or cache footprint.
- Caching cuts I/O yet increases memory pressure and GC.
- Raising concurrency increases throughput up to a point, then lock contention rises.
- Batching cuts network round-trips yet raises payloads, memory, and tail latency.
- Compression reduces network bytes yet raises CPU.
- Async I/O cuts thread blocking yet increases queues, callbacks, and state management.
- Connection pooling cuts handshakes yet can introduce pool contention or overly long holds.

Every technique reshapes the cost profile. Measure both the saved resource and any resources that may grow.

## 22. Cache optimization and new bottlenecks

Caching cuts latency on hits, though check:

- Hit ratio and miss ratio.
- Cache lookup cost.
- Memory footprint and eviction.
- Warm-up time.
- Invalidation and stale data.
- Lock contention inside the cache.
- Network cost if distributed.

If hit ratio is high, database load falls yet CPU may rise from serialization/deserialization or cache key hashing. If the cache relies on a global lock, threads can contend on it. Caching does not eliminate cost; it moves cost elsewhere.

## 23. Limits of parallelism and concurrency

Adding workers can utilize more CPU or hide I/O latency, while also increasing:

- Context switching.
- Lock contention.
- Per-worker memory.
- Queues and in-flight requests.
- Connection pool demand.
- Cache-line bouncing.
- Scheduling overhead.

Optimization means finding the concurrency sweet spot for the resources and workload. Optimal concurrency for CPU-bound work differs from I/O-bound work.

Never blindly set worker count equal to core count or keep raising threads until throughput stops rising. Measure saturation and tail latency.

## 24. CPU optimization can expose memory bottlenecks

After reducing instruction counts, a program processes work faster and drives more concurrent requests. Memory bandwidth, cache misses, or allocators can become the new limits.

Signs:

- High CPU utilization alongside low IPC.
- Rising cache misses.
- Memory bandwidth near saturation.
- Rising allocation rate and GC.
- Working set exceeding LLC/cache capacity.

An algorithm with fewer arithmetic operations yet scattered memory accesses can run slower due to poor cache locality. Inspect profiles and hardware counters where available instead of counting lines of code or operations alone.

## 25. I/O optimization can expose CPU or network bottlenecks

Batching, compression, buffering, and asynchronous I/O reduce syscalls or disk accesses. As I/O wait drops, CPU can become the new bottleneck.

Examples:

- Compressing responses shrinks wire bytes while increasing CPU.
- Batching file writes cuts syscalls while enlarging memory buffers.
- Prefetching reduces disk waits while adding cache pressure.
- Async I/O raises concurrency while potentially overloading remote services.

After optimizing I/O, re-measure CPU, memory, queues, and end-to-end latency.

## 26. Database and remote dependency bottlenecks

A service may be constrained by:

- Query plans or indexes.
- Connection pools.
- Lock/transaction contention.
- Network RTT.
- Remote service capacity.
- Rate limits or retries.
- Serialization and protocol overhead.

Do not inspect only total database duration. Split connection wait, query execution, lock wait, result transfer, and client-side decoding if instrumentation supports it.

If an external dependency is the bottleneck, optimizing caller code yields limited gains. Caching, batching, concurrency limits, protocol changes, or coordinated dependency fixes may be needed.

## 27. Tail latency and rare bottlenecks

A good p50 does not guarantee a good p99. Tail latency can be dominated by:

- GC pauses or allocator slow paths.
- Lock convoys.
- Queue bursts.
- Page faults or disk flushes.
- Network retransmissions.
- Retries or timeouts.
- Cold caches and lazy initialization.
- Noisy neighbors in containers/VMs.

An optimization can lower the mean while worsening p99 if it creates bursts or increases contention. Inspect latency by percentile and cohort, not a single aggregate.

## 28. Warm-up and system state

Runtimes may require warm-up for JIT compilation, class/module loading, cache population, connection setup, or lazy initialization.

Steady-state benchmarks must specify warm-up policies clearly. Startup or first-request benchmarks must retain cold-start costs. Never discard warm-up if real deployments restart frequently or run short-lived jobs.

When comparing candidates, apply identical warm-up duration/criteria and cache state. If a candidate warms up slower, measure startup and steady state separately so trade-offs stay visible.

## 29. Noise and variance in benchmarks

Results fluctuate due to:

- CPU frequency scaling and thermal throttling.
- Background processes.
- VM/container noisy neighbors.
- Network variability.
- Disk cache and page cache.
- GC timing and JIT compilation.
- Randomized workloads/data.
- Scheduler and interrupt activity.

One run is insufficient for conclusions. Repeat runs, examine inter-run distributions, and record environmental conditions. If variance exceeds the observed improvement, evidence is not yet strong enough to decide.

## 30. Sample size, confidence, and effect size

Sample counts must suffice to estimate metrics within acceptable uncertainty. p99 needs far more observations than p50 because it captures the tail.

When comparing:

- Report run count and request/operation count.
- Report inter-run medians or means consistently.
- Use confidence intervals or suitable bootstrapping if needed.
- Report both absolute and relative effect sizes.
- Distinguish statistically significant gains from operationally meaningful gains.

Cutting p50 from 10.0 ms to 9.9 ms may be negligible if the SLO is 200 ms and variance is high. Conversely, cutting p99 from 1,000 ms to 700 ms can matter greatly even if the mean barely moves.

## 31. Percentage improvement and reporting conventions

When lower is better:

\[
Improvement(\%) = \frac{Baseline-Candidate}{Baseline}\times100
\]

When higher is better:

\[
Improvement(\%) = \frac{Candidate-Baseline}{Baseline}\times100
\]

For example, latency dropping from 120 ms to 90 ms:

\[
\frac{120-90}{120}\times100 = 25\%
\]

Always state units, workload scope, and metric. Do not mix "1.25x speedup", "25% latency reduction", and "25% throughput increase" as if they were the same quantity.

## 32. Closed-loop vs. open-loop benchmarks

Closed-loop generators issue the next request after the previous one completes. When the server slows, the generator slows send rate automatically, masking queueing and tail latency under overload.

Open-loop generators issue requests at a predetermined arrival rate independent of response times. This exposes behavior under steady incoming load, while requiring coordinated omission awareness and bounded generator queues.

Select a load model matching production behavior. If real users interact sequentially, closed-loop can be useful; if the system receives independent event streams or traffic arrivals, open-loop is usually necessary.

## 33. Coordinated omission and missing latency samples

If a benchmark waits for each request to finish before sending the next, a stalled server pauses the generator too. Requests that would have arrived during the stall are unmeasured, making tail latency look better than reality.

This is coordinated omission. Reduce it with open-loop arrival schedules and latency accounting that tracks delayed or missed scheduled sends.

Never compare results across different load models without explicit disclosure. One benchmark may report lower p99 simply because its generator failed to emit enough load during stalls.

## 34. Keep warm-up, cold-start, and steady-state separate

Three distinct measurement targets:

- **Cold-start:** time from process/runtime launch to readiness or first result.
- **First-use:** cost of first invoking a module, connection, cache, or code path.
- **Steady-state:** performance once the system reaches stable operating behavior.

Never combine them into a single benchmark. A change can slow cold-start while speeding up steady-state; the choice depends on product priorities.

## 35. Controlled experiments and run ordering

When environments drift, interleave baseline and candidate runs:

~~~text
baseline -> candidate -> candidate -> baseline
baseline -> candidate -> baseline -> candidate
~~~

Or randomize order in blocks to reduce thermal, background-load, and cache biases. For expensive benchmarks, keep seeds and workloads fixed and log any excluded runs alongside clear reasons.

Never drop outliers simply because they look bad. Exclude runs only for clear external causes, such as host updates or generator failures.

## 36. Confirm bottlenecks through multi-layer evidence

A bottleneck conclusion should have both a mechanism and verification:

1. Metrics show which resource or phase consumes cost.
2. Profiles/traces pinpoint the relevant call path or wait state.
3. A controlled change targets that exact mechanism.
4. Expected metrics shift in the predicted direction.
5. Guardrails do not degrade beyond limits.

For example: queue wait is high, worker utilization is maxed out, and service time is steady. Adding workers under control reduces queue wait while CPU remains unsaturated—evidence that worker capacity was the bottleneck at that load. If adding workers drives CPU saturation and worsens p99, the optimum has been passed.

## 37. Do not optimize local metrics by pushing costs outward

An endpoint can look faster while:

- Generating more downstream requests.
- Holding larger caches in memory.
- Offloading work to background queues, lengthening true completion time.
- Returning early while background work continues.
- Cutting latency by weakening validation or durability.

Evaluate against user-visible completion and whole-system cost. If an API returns early before a job completes, distinguish response latency from end-to-end task latency.

## 38. Performance budgets and guardrails

Set budgets according to system type:

- p50/p95/p99 latency.
- Throughput/goodput.
- Error/timeout rate.
- CPU and memory per request.
- Allocations or GC pauses.
- Queue depth and wait time.
- Startup/readiness time.
- Storage/network cost.

Guardrails catch candidates that improve the primary metric while harming other critical metrics. For instance, reject a 5% p95 gain if memory doubles or error rates breach limits.

Budgets should align with SLOs, cost, and real user experience—not picked merely because a metric is easy to measure.

## 39. Performance regression testing

Performance regression tests can run in CI or dedicated benchmark environments. To avoid false positives:

- Use stable runners or monitor runner characteristics.
- Enforce consistent warm-up and repetitions.
- Compare against baselines from the same environment.
- Set thresholds with variance-aware tolerance.
- Track multiple metrics and guardrails.
- Store raw results for analysis.
- Do not fail builds on a single isolated outlier when noise is uncontrolled.

Microbenchmarks suit isolated operations yet cannot replace system-wide load/integration benchmarks. Use both when changes have broad impact.

## 40. Micro, component, and end-to-end benchmarks

| Level | Scope | Excels at detecting | Blind spots |
| --- | --- | --- | --- |
| Microbenchmark | Single function/operation | Instruction, allocation, or algorithm cost. | Lacks real queues/dependencies. |
| Component benchmark | Single runtime/service/module | Internal interactions, pools, caches, and I/O. | May miss network/system integration. |
| End-to-end benchmark | Complete flow | User-visible latency and throughput. | Harder to isolate causes, noisier. |

Avoid relying on a single level. Microbenchmarks reveal mechanisms; component benchmarks confirm interactions; end-to-end benchmarks validate real-world benefit.

## 41. Cost and return on optimization

An optimization can cut CPU while increasing:

- Memory footprint.
- Complexity and maintenance burden.
- Startup time.
- Build/package size.
- Operational risk.
- Dependency or consistency burdens.

Evaluate both benefits and costs. A 2% speedup on a rare path may not justify heavy complexity; a tiny gain on a hot path executed billions of times may be well worth it.

## 42. Runtime and execution mode bottlenecks

Runtime modes shape profiles:

- Interpreters may spend CPU on dispatch and type handling.
- JIT may incur warm-up and compilation overhead.
- AOT can cut startup yet depends on native targets.
- GC can introduce pauses or background CPU.
- Runtime schedulers can limit concurrency.
- FFI/native boundaries add marshalling and transition costs.

When comparing runtimes or execution modes, separate startup, warm-up, and steady state while holding workloads and dependencies constant. Never declare JIT or AOT faster from a short benchmark that ignores compilation state.

## 43. Example: optimizing an API service across three rounds

Suppose an API initially has a p95 latency of 240 ms:

**Round 1 — Database.** Traces show the database takes 150 ms. Adding indexes and batching queries cuts database time to 45 ms; overall p95 drops to 130 ms.

**Round 2 — Serialization.** With database time reduced, CPU profiles highlight JSON serialization and object allocations. Using projections and avoiding intermediate objects lowers p95 to 105 ms, while memory allocations require continued monitoring.

**Round 3 — Queueing.** As load grows, p95 climbs back to 180 ms even though service time stays around 100 ms. Queue wait rises and the worker pool saturates. Further database tuning will not help; concurrency, backpressure, or capacity adjustments are needed.

Numbers are illustrative. The key lesson is using fresh evidence in every round to target the active bottleneck.

## 44. Interpreting conflicting metrics

| Result | Possible interpretations |
| --- | --- |
| p50 drops, p99 rises | Most requests speed up, yet tail cohorts degrade. |
| Throughput rises, error rate rises | System accepts more work, yet goodput may stay flat. |
| CPU drops, latency unchanged | CPU was not the bottleneck, or queues/dependencies dominate. |
| Memory drops, CPU rises | Cache/buffer trade-off shifted or recomputation increased. |
| Mean drops, max rises | Larger outliers appeared; inspect tail distribution and sample count. |
| Service time drops, end-to-end unchanged | Queue/upstream/downstream waits dominate. |
| Worker count rises, throughput flat | Another resource is saturated or contention grew. |

Never force every metric to improve simultaneously. Return to goals and guardrails to judge whether trade-offs are acceptable.

## 45. Performance experiment report

A report detailed enough for peer review should include:

| Field | Contents |
| --- | --- |
| Objective | Goal and related SLOs. |
| Hypothesis | Suspected bottleneck and proposed change. |
| Baseline/candidate | Commit, build, runtime, and configuration. |
| Workload | Mix, inputs, arrival rate, concurrency, and duration. |
| Environment | CPU, memory, OS, container/VM, dependencies. |
| Method | Warm-up, repetitions, load model, and sampling. |
| Results | Latency percentiles, throughput, errors, resource metrics. |
| Uncertainty | Variance, sample size, confidence intervals, and outlier policy. |
| Trade-offs | Improved metrics and degraded metrics. |
| Bottleneck migration | Previous limit and new limit. |
| Decision | Keep, tune, roll back, or measure further. |

Attach raw data or artifact links with appropriate access. Avoid saving only dashboard screenshots that prevent re-analysis.

## 46. Common misconceptions

**"Fewer lines of code run faster."** No. Performance depends on instructions, memory accesses, allocations, I/O, and runtime behavior.

**"High CPU utilization is always a bottleneck."** No. CPU may simply be utilized efficiently; check saturation, queues, and latency.

**"Higher throughput means a better system."** Not if error rates, tail latency, or goodput degrade.

**"Mean latency is enough to compare."** No. Inspect distributions and tails.

**"One benchmark run is conclusive."** No. Noise and environmental drift can outweigh real effects.

**"Optimizing the database makes the whole system optimized."** No. CPU, serialization, network, queues, or locks can become the new bottleneck.

**"Adding workers always increases throughput."** No. Once resources saturate, higher concurrency can only grow queues and contention.

**"Caching eliminates cost."** No. Caching shifts cost to memory, lookups, invalidation, and GC.

**"Profilers directly identify the root cause."** No. Profilers supply evidence; controlled experiments verify causation.

**"Better candidate p95 means ready to release."** Not if errors, memory, cost, or p99 breach guardrails.

**"Closed-loop benchmarks always reveal overload."** No. Generators slow down automatically and can mask coordinated omission.

**"Bottleneck migration means optimization failed."** No. It usually shows the prior constraint was relaxed and the next constraint now dominates.

## 47. Self-check scenarios

**Scenario A — No baseline.** A new build is claimed to be 20% faster based on intuition. Can you conclude that? **No.** Baseline/candidate measurements under equivalent workloads and environments are required.

**Scenario B — p50 and p99.** p50 drops 10% while p99 rises 30%. What should you inspect? **Cohort distributions, queues, locks, GC, retries, and dependency tails; you cannot declare an overall win.**

**Scenario C — Low CPU.** A service runs at 25% CPU yet has high latency. Where might the bottleneck sit? **Database/network waits, locks, queues, connection pools, or worker scheduling.**

**Scenario D — Database tuned.** Database time plunges yet total latency barely drops. What explains this? **Other phases such as serialization, queueing, or networking now dominate total latency.**

**Scenario E — Adding workers.** Throughput climbs at 8 workers, flattens at 32, and p99 worsens. What should you inspect? **CPU/memory saturation, lock contention, context switches, connection pools, and queues.**

**Scenario F — Caching.** Cache hit ratio rises while memory and GC pauses rise. Is the cache automatically a success? **Not yet.** Evaluate latency/goodput alongside memory budgets, eviction, and GC.

**Scenario G — Benchmark variance.** Candidate is 2% faster while runs vary by 5%. Is evidence sufficient? **No.** Reduce noise, add samples, or improve measurement design.

**Scenario H — Amdahl.** A phase representing 20% of total time is sped up 10x. What is the ideal maximum overall speedup? **About 1.22x**, since the remaining 80% is unchanged.

**Scenario I — Little's Law.** Throughput holds steady while average latency rises. How does in-flight work change? **It rises**, assuming identical scope and steady state.

**Scenario J — Closed-loop.** The server stalls 5 seconds while the generator waits for each response before sending the next. Why might p99 be understated? **Requests that should have arrived during the stall were never sent/measured; this is coordinated omission.**

**Scenario K — CPU optimization.** After cutting CPU time, memory bandwidth and cache misses become limiting. Is this abnormal? **No.** The bottleneck migrated to the memory subsystem.

**Scenario L — Release decision.** Candidate cuts p95 by 8% yet doubles error rate and exceeds memory budget. Should it be kept? **No under current guardrails; investigate root causes or adjust before accepting.**

## 48. Takeaways

Performance optimization is an empirical cycle: define goals, choose representative workloads, measure baselines, form hypotheses, apply controlled changes, measure candidates, and check both gains and trade-offs. View latency as a distribution; pair throughput with goodput and error rates; read utilization alongside saturation, queues, and wait times. No single metric proves a bottleneck.

As one bottleneck eases, another's share or impact grows. Amdahl's Law bounds overall speedup; Little's Law and queueing connect throughput, latency, and concurrency. Caching, batching, parallelism, and async I/O shift costs across CPU, memory, network, locks, and queues. Re-measure after every change, confirm via profiles/traces and controlled experiments, enforce performance budgets/guardrails, and report sample sizes, variance, environments, and newly exposed bottlenecks. An optimization is credible only when results are reproducible and meaningful on real workloads.
