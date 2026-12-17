# Verifying Optimization Effectiveness with Before-and-After Measurements

## 1. Why Measure Before and After?

A code change may look cleaner or reduce line count without actually making an application faster. Optimizing a loop can cut CPU per request, yet if cache misses rise or lock contention worsens, overall latency can degrade. Adding worker threads may raise throughput over one load range while saturating CPU, lengthening queues, and spiking p99 latency.

To determine whether a change truly helps, measure the system before and after under comparable conditions. Measurements must answer:

- Is work completed faster or at higher volume?
- Did CPU, memory, and runtime resource cost per unit of work decrease?
- How did latency change for typical requests as well as the tail?
- Did error rates, timeouts, retries, or dependency pressure rise?
- Are results reproducible rather than a single lucky run?

Effective optimization means observable, reproducible improvement under a representative workload while respecting operational guardrails. Never declare victory from a single figure like average CPU or mean latency.

## 2. Start with a Testable Hypothesis

Before editing code, state the problem and predict the change's effect. A strong hypothesis specifies the suspected cause, target metrics expected to improve, and invariants that must hold steady.

Example:

> The parser allocates many temporary objects per request. Updating the parser to reuse buffers should reduce allocation bytes/request and GC pressure. At identical request rates and input payloads, CPU/request must not increase, p95/p99 must not degrade, and parsed outputs must remain identical.

A hypothesis should state:

1. **Symptom:** high CPU, high allocation rate, growing queues, high latency, or long connection holds.
2. **Suspected cause:** expensive method, object churn, lock contention, redundant I/O, or suboptimal pool configuration.
3. **Change:** exact code or configuration modification being tested.
4. **Primary metrics:** e.g., CPU-seconds/request, allocation bytes/request, throughput, or p99.
5. **Guardrail metrics:** error rate, business correctness, heap usage, GC pauses, connection utilization, and other latency percentiles.
6. **Success criteria:** improvement threshold large enough to exceed measurement noise without breaching any guardrail.

Never pick success criteria after seeing results. Defining them upfront prevents cherry-picking favorable metrics while overlooking regressions.

## 3. Designing Comparable Measurements

### 3.1. Hold Workload Constant

Workloads must represent the real traffic the optimization targets. Record:

- Request types, endpoint proportions, and cache hit/miss ratios.
- Payload sizes, record counts, data distributions, and edge cases.
- Arrival rates, concurrent clients, run duration, and burst patterns.
- Error, retry, and timeout rates, plus downstream call counts.
- Cache state, database contents, and whether connections are pre-warmed.

If the baseline ran with tiny payloads and the new build ran with large payloads, results cannot prove a regression or improvement. Likewise, benchmarking only a trivial endpoint misses the heaviest production paths.

For multi-workload systems, measure each group individually alongside a blended run matching real traffic proportions. Keep exact request ratios steady across runs so workload composition shifts do not skew results.

### 3.2. Hold Environment Constant

Keep these conditions identical whenever possible:

- Same machine type, CPU model, core count, memory, storage, and network.
- Same container limits: CPU quota, cpuset, and memory limit.
- Same JDK version, JVM flags, garbage collector, and heap configuration.
- Same dependencies, database schema, indexes, dataset, and connection pool settings.
- Same thread pool, queue, timeout, cache, and logging configurations.
- Same load generator version and placement.

Record commit/build IDs, runtime configuration, and environment specs for every run. If one factor must differ, document it explicitly and assess whether it affects the compared metrics.

Avoid running CPU-heavy benchmarks alongside unrelated background jobs on the same host when accuracy matters. When strict isolation is impossible, record background CPU and other processes' usage, and repeat runs to quantify variance.

### 3.3. Pick the Right Load Model

Two common performance questions arise:

- **At fixed load:** given the same incoming request rate, does the new build reduce latency or resource usage?
- **At capacity limit:** how many requests per second can the new build sustain before latency or error rates breach thresholds?

These are distinct experiments. For fixed-load checks, keep offered load identical before and after. For maximum-capacity checks, step load upward until identifying the saturation point.

Ensure the load generator itself has plenty of capacity so it never becomes the bottleneck. Under open-loop load, the generator emits requests at a fixed schedule regardless of server slowdowns—exposing queueing and tail latency under steady pressure. Under closed-loop load, clients wait for each response before issuing the next request; when the server slows down, arrival rate drops automatically, potentially hiding real queuing delays. Pick the model matching your objective and document how load is generated.

## 4. Capturing the Baseline Before Changes

The baseline is the reference dataset representing pre-optimization behavior. Never run once and save a single number.

Baseline procedure:

1. Deploy the current build to the measurement environment.
2. Start the application and verify readiness, dependencies, and configuration.
3. Run warm-up until JIT, caches, and connection pools stabilize for the workload.
4. Apply representative load long enough for metrics to settle.
5. Collect throughput, latency, CPU, memory, GC, thread, queue, connection pool, and error metrics.
6. Repeat measurements multiple times, storing raw data with timestamps and build IDs.

Warm-up is especially critical on the JVM. Initial execution includes class loading, JIT compilation, connection setup, cache population, and initialization. Measuring immediately after startup captures startup overhead rather than steady-state performance. Conversely, if cold-start performance is the target, ensure identical cold state across runs and do not skip startup.

Never discard unfavorable runs merely because they miss expectations. Exclude a run only for a documented external anomaly—such as load generator overload or another process stealing host CPU—record the reason, and retain the raw data.

## 5. Re-Measuring After Optimization

After implementing the change, repeat the exact procedure with matching workload, settings, and telemetry collection. Validate functional correctness before comparing performance.

Practical sequence:

1. Run appropriate unit/integration tests to verify business results remain unchanged.
2. Deploy the new build and record its commit/build ID.
3. Confirm configurations, datasets, and dependencies match the baseline.
4. Warm up under identical conditions.
5. Execute matching load levels and measurement durations.
6. Collect the exact same metrics at matching resolution and definitions.
7. Repeat runs multiple times and archive raw outputs.
8. Compute deltas, variance, and guardrail compliance.

When feasible, alternate baseline and optimized runs—or use an ABBA (A-B-B-A) sequence—to minimize time-drift effects such as CPU thermal throttling, background load shifts, or cache drift. In noisier environments, run multiple paired trials and compare within-pair conditions.

## 6. Choosing the Right Metrics

### 6.1. Throughput and Latency

Throughput measures completed work units per unit time (e.g., req/s). Latency measures elapsed time across the chosen measurement boundary.

Always inspect at minimum:

- Throughput or completed operations/second.
- p50, p95, and p99 latency.
- Error, timeout, and retry rates.
- Queue depth and queue wait duration.

Mean latency can mask a slow subset of requests. For example, lower p50 paired with a sharp p99 jump often means typical requests sped up while some suffered starvation or contention. Do not treat an optimization as successful if median improves at the cost of breaching tail-latency SLOs.

Compare latencies at equal offered load. If the post-change build receives fewer requests because clients stalled longer, lower latency does not prove a faster server.

### 6.2. CPU and Cost per Request

Process-wide CPU utilization helps detect saturation, yet it can mislead when throughput changes. A new build may burn more total CPU simply because it serves more requests while consuming less CPU per request.

A reliable metric is CPU time per completed work unit:

\[
CPU/op = \frac{\Delta CPU\ time}{\text{Completed operations}}
\]

For instance, if a process consumes 2 CPU-seconds completing 1,000 requests, cost is 2 ms CPU/request. Measure CPU time over the exact same window and process boundary.

When reporting CPU core-equivalents, one core busy for one second equals one CPU-second. Document the measurement tool, core count, and formula; never conflate single-core percentages with whole-host percentages.

### 6.3. Heap, Allocations, and GC

Track:

- Post-GC heap usage and long-term growth trends.
- Allocation bytes/operation or allocation rate.
- GC frequency, total pause time, and p95/p99 pause durations.
- Object creation counts, retained heap, and cache sizes when profiled appropriately.
- RSS, direct memory, and native memory if changes affect off-heap structures.

Reducing allocation bytes/request relieves GC pressure, though heap footprint or RSS may not drop immediately. Measure at identical warm-up states, equal load, and long enough to observe trends across multiple GC cycles.

### 6.4. Threads, Locks, and Pools

For concurrency-related optimizations, collect:

- Platform thread and virtual thread counts if observable by the runtime.
- Active workers, queue depth, rejected tasks, and queue wait times.
- Lock contention, monitor waits, and lock hold durations.
- Active/idle connections, pending borrowers, acquire latency, and connection hold durations.
- Open sockets/file descriptors and held buffers where relevant.

Rising throughput accompanied by steadily growing queue depth and pending connections indicates accumulating backlog. Never judge stability from the first few seconds of a load run; observe long enough for steady state or instability to surface.

## 7. Example Improvement Calculation

Suppose two builds run under identical workload and measurement window:

| Metric | Before | After |
|---|---:|---:|
| Throughput | 1,000 req/s | 1,200 req/s |
| Average CPU | 2.0 cores | 2.1 cores |
| CPU/request | 2.00 ms | 1.75 ms |
| Latency p50 | 80 ms | 72 ms |
| Latency p95 | 180 ms | 150 ms |
| Latency p99 | 350 ms | 330 ms |
| Error rate | 0.10% | 0.10% |
| Allocation | 48 KiB/request | 32 KiB/request |

In this example, throughput rises 20% while total CPU grows only 5%. CPU/request drops from 2.00 ms to 1.75 ms—a 12.5% reduction. Allocation/request drops by one third, all latency percentiles improve, and error rate remains unchanged.

Relative change formula:

\[
\text{Change (\%)} =
\frac{\text{After} - \text{Before}}{\text{Before}} \times 100
\]

For metrics where lower is better, negative percentages indicate reduction. For throughput, positive percentages indicate gains. Always report both absolute numbers and percentages so readers keep full context.

These figures illustrate the calculation method rather than real production benchmark results. Final conclusions still depend on iteration count, variance, peak load behavior, and SLO margins.

## 8. Repeating Runs and Assessing Measurement Noise

JVM performance fluctuates with JIT decisions, GC cycles, OS scheduling, CPU frequency scaling, caches, networks, and dependency state. Any single run can look unusually fast or slow.

To control noise:

- Run multiple independent trials after warm-up.
- Keep measurement duration and operation counts consistent where appropriate.
- Keep host and container free of irregular background load.
- Record CPU throttling, GC pauses, and dependency behavior per run.
- Compare medians and dispersion rather than relying solely on a single mean.
- When rigorous proof is needed, compute confidence intervals for differences or use statistical methods suited to the data distribution.

Do not confuse "visible difference" with "statistically meaningful difference." If latency naturally varies 5–8% across runs and a change shows a 2% gain, evidence is insufficient to claim improvement. Increase repetitions, eliminate noise sources, or use a more sensitive measurement method.

Never discard outliers mechanically without checking their cause: a long GC pause might reflect environmental noise, or it might be a genuine consequence of altered allocation patterns. If an outlier represents real application behavior under realistic load, retain it in your evaluation.

## 9. Microbenchmarks vs. System Benchmarks

### 9.1. When to Use JMH

JMH (Java Microbenchmark Harness) is suited for measuring small code units such as algorithms, collection operations, parsing, or data transformations. JMH handles JVM benchmarking pitfalls including warm-up, JIT compilation, forked JVMs, and repeated iterations.

Example benchmark structure:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    private final String input = "id=42;name=runtime;active=true";

    @Benchmark
    public ParsedRecord parse() {
        return Parser.parse(input);
    }
}
```

JMH manages benchmark lifecycles and consumes return values to guard against dead-code elimination. Ensure inputs are realistic; benchmarking a single constant can let the JIT over-specialize for an unrepresentative case. For allocation measurements, attach JMH's allocation profilers to track bytes/op.

Never write custom large loops inside a benchmark method and divide elapsed time by iteration count unless you deeply understand JIT optimizations like loop unrolling, dead-code elimination, and constant folding. Follow JMH guidelines and run multiple forks to minimize JVM state bias.

### 9.2. When Integration or End-to-End Load Tests Are Required

Microbenchmarks cannot represent an entire system. They omit networks, databases, connection pools, queues, cross-request contention, realistic process GC, and container CPU quotas.

To verify application-level impact, run integration/load tests featuring:

- The exact target build and runtime configuration.
- Data volumes and dependencies approximating production.
- Representative concurrency and request rates.
- Telemetry across application, JVM, container, and dependencies.
- Enough duration to observe queues, GC behavior, and pool stability.

JMH answers "Is this code snippet faster in microbenchmark conditions?"; integration benchmarks answer "Does this change improve application behavior under realistic workloads?". Both can be necessary, and neither substitutes for the other.

## 10. Using JFR and Profilers to Explain Results

When measurements show CPU/request dropped without improving latency—or CPU rose alongside throughput—you need to see where costs shifted. JFR and profilers explain call trees, allocations, GC, lock contention, thread scheduling, and native frames.

A practical workflow:

1. Capture a short baseline recording using suitable JFR settings.
2. Identify top methods by CPU self time and allocation.
3. Implement the change.
4. Capture again under the exact same workload and recording settings.
5. Compare call trees, self times, allocations, and lock events.
6. Verify whether cost truly decreased or merely shifted to another method, thread, or dependency.

Profilers carry overhead that can skew timings. Never leave heavy profiling enabled during official benchmark runs unless the baseline carried identical overhead. Separate diagnostic profiling runs from final benchmark comparison runs.

## 11. Controlled Production Verification

Staging benchmarks can miss real data shapes, traffic patterns, and dependency behaviors. When appropriate, validate changes in production via canary or traffic splitting.

Safe rollout steps:

1. Deploy the new build to a small traffic slice or an independently observable instance group.
2. Keep routing consistent and compare against the baseline group over the exact same time window.
3. Monitor throughput, p50/p95/p99, error rate, CPU/request, memory, GC, and dependency latency.
4. Pre-define abort thresholds if errors, latency, CPU throttling, or saturation exceed limits.
5. Ramp traffic gradually once metrics prove stable.
6. Roll back immediately if guardrails fail or improvements do not hold.

Never compare two groups carrying different workloads without stratifying by endpoint, payload size, region, or user segment. If traffic splitting is non-random or instance specs differ, observed differences may not stem from code changes.

## 12. Reporting Before-and-After Results

A clear performance report tells readers what changed, where it was measured, under what conditions, and what evidence backs the conclusion.

Template table:

| Category | Metric | Before | After | Change | Assessment |
|---|---|---:|---:|---:|---|
| Load | Offered load | | | | Held constant |
| Capacity | Throughput | | | | Higher/lower |
| Latency | p50 / p95 / p99 | | | | Compare against SLO |
| CPU | CPU-seconds/operation | | | | Cost per unit |
| Memory | Allocation bytes/operation | | | | Allocation pressure |
| GC | Pause time / frequency | | | | Tail latency impact |
| Concurrency | Queue depth / active workers | | | | Detect saturation |
| Dependency | Connection acquire / latency | | | | Spot bottleneck shifts |
| Reliability | Error / timeout / retry | | | | Guardrail |

Accompany the table with:

- Build IDs and commits for both versions.
- JVM, container, and dependency configurations.
- Workload definition, offered load, warm-up time, and measurement window.
- Trial counts, aggregation method, and variance/dispersion.
- Any excluded runs and exact reasons.
- Limitations or uncontrolled factors.
- Decision: accept, measure further, or roll back.

Never write simply "15% faster." Specify which metric improved, at what load, by what measurement method, and confirm all guardrail metrics stayed within bounds.

## 13. Common Mistakes

- **Comparing differing workloads:** shifting payloads or endpoint ratios invalidates comparisons. Keep workloads and inputs identical.
- **Measuring right after startup:** JIT, class loading, and cache warm-up distort numbers. Separate cold-start tests from steady-state tests.
- **Measuring only once:** results can be skewed by GC, scheduler jitter, or background load. Repeat runs and report variance.
- **Looking only at CPU utilization:** rising throughput raises total CPU even when CPU/request dropped. Normalize per completed operation.
- **Looking only at mean latency:** p95/p99 or error rates may have worsened. Monitor percentiles and guardrails.
- **Generalizing system impact from microbenchmarks:** microbenchmarks omit networks, pools, and real dependencies. Supplement with end-to-end load tests.
- **Running heavy profilers during primary benchmarks:** uneven overhead skews numbers. Separate profiling from final benchmark runs.
- **Ignoring CPU quotas and background load:** unequal environments skew capacity. Record quotas, throttling, and host health.
- **Choosing success metrics after seeing results:** invites confirmation bias. Define hypotheses and guardrails upfront.
- **Skipping correctness checks:** faster code returning wrong outputs is not an optimization. Run functional tests before accepting.

## 14. Checklist Before Accepting an Optimization

- Have hypotheses and success criteria been defined upfront?
- Are build, JDK, JVM flags, container, and dependencies equivalent?
- Are workload, dataset, offered load, and measurement windows identical?
- Does warm-up match the cold-start or steady-state objective?
- Were enough repetitions run and variance evaluated?
- Were throughput, p50/p95/p99, and error rates measured together?
- Were CPU/request and allocation/request normalized per completed operation?
- Do queues, threads, connection pools, GC, or dependencies show signs of saturation?
- Were unexpected shifts explained with JFR/profilers where needed?
- Are canary, guardrails, and rollback plans ready for production rollout?
- Does the report document build IDs, configurations, workloads, repetition counts, and measurement limits?

## 15. Conclusion

Verifying optimizations requires controlled comparisons between baseline and candidate builds. Start with a hypothesis, hold workload and environment equivalent, warm up the JVM properly, repeat measurements, and evaluate throughput, latency, CPU, memory, GC, concurrency, and error rates together.

CPU utilization or mean latency alone proves nothing. Normalize CPU and allocations per operation, monitor percentiles and queues, use JMH for isolated code units, run load tests for end-to-end systems, and explain shifts with JFR/profilers. Accept a change only when gains exceed measurement noise, business outputs stay accurate, and operational guardrails remain intact.
