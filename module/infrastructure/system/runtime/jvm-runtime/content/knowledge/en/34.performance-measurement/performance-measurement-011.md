# Optimizing One Hypothesis at a Time and Re-Measuring Both Gains and Costs

JVM performance optimization should start with a verifiable hypothesis. A profile shows method X consuming heavy CPU, allocation rising per request, or p99 latency climbing under high concurrency. From that observation, you predict that a concrete change will improve a defined metric. After making the change, you must re-measure under the same workload and check any newly incurred costs.

An optimization is only worthwhile when its gains are substantial under real usage conditions without degrading other critical boundaries. Cutting CPU time per request while inflating the heap sharply can trigger more frequent GC. Raising cache hit ratios can cut I/O while increasing retained heap, lock contention, and warm-up duration. Lowering average latency while worsening p99 can also be an unacceptable outcome.

Therefore, the proper workflow is: define the problem, formulate a hypothesis, record a baseline, choose a representative workload, change one factor in a controlled way, measure both gains and costs, verify correctness, and roll out incrementally. If the data does not support the hypothesis, return to observation and test another hypothesis rather than keeping a change simply because it looks faster.

This lesson belongs to the **Performance Measurement** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also covers practical reading of GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize the runtime.

After this lesson, you will be able to:

- Write a measurable and falsifiable optimization hypothesis.
- Define a representative baseline, workload, and test conditions.
- Choose appropriate latency, throughput, CPU, allocation, GC, and memory metrics.
- Distinguish real bottlenecks from symptoms or correlations.
- Use JMH to measure code-level performance and JFR/profilers to find root causes.
- Control warm-up, JIT compilation, dead-code elimination, and benchmark noise.
- Evaluate gains alongside resource costs, tail latency, and operational complexity.
- Understand Amdahl's law and bottleneck shifting after optimization.
- Design A/B experiments, canary deployments, and rollback criteria.
- Document results thoroughly enough for others to reproduce and decide whether to keep a change.

## 1. Starting from a user or system problem

Not every piece of code that can be sped up is worth optimizing. Start from observable impact:

- Request p99 violates the SLA.
- Throughput stops scaling when adding CPU.
- CPU utilization is high while completed request volume is low.
- High allocation rate causes frequent GC.
- Heap or native memory grows over time.
- Queue depth rises as load increases.
- Startup or warm-up takes too long.
- Compute cost per request rises.
- A dependency or lock forces many threads to wait.

### Distinguish symptoms from root causes

For example, rising p99 may coincide with GC pauses, yet GC may not be the sole cause. Queueing, lock contention, CPU throttling, network latency, or a slow downstream service can also drive p99 upward.

Trace the request path and measure time at each layer before editing code. Looking only at total process CPU misses threads waiting on I/O or locks.

### Choose a meaningful objective

A good objective states the outcome to improve and the limits to respect:

- Lower p99 of the search endpoint under representative load.
- Raise throughput without pushing CPU/request or error rates past thresholds.
- Reduce allocation bytes/request while keeping heap live set steady.
- Reduce startup time without degrading steady-state latency.

A goal like "make the code faster" is too vague to judge success.

## 2. Writing a verifiable optimization hypothesis

A good hypothesis links an observation, a plausible mechanism, a proposed change, and measurable outcomes.

You can use this structure:

~~~text
Observation:
  Which metric is degrading and under which workload?

Hypothesis:
  Which mechanism is generating the cost?

Change:
  Which exact factor will we modify?

Expected benefit:
  Which metric should improve and why?

Cost/risk:
  Which resources, latencies, or complexities might increase?

Decision criteria:
  What minimum gain is required and which guardrails must hold?
~~~

### Example hypothesis

Observation: JFR shows an endpoint parsing the same schemas repeatedly; CPU profile spends substantial time constructing metadata and allocation profile shows many short-lived metadata objects.

Hypothesis: caching compiled metadata by schema can reduce CPU and allocation on hot requests.

Change: add a bounded cache with explicit size limits, eviction, and invalidation rules.

Expected benefit: lower CPU/request and allocation bytes/request on workloads with repeating schemas.

Costs to measure: retained heap, cache misses, lock contention, warm-up duration, eviction overhead, and behavior as schema cardinality grows.

Decision criteria: keep only if throughput or latency improves by the pre-set threshold while heap, GC, p99, and error rates stay within guardrails.

### Hypotheses must be falsifiable

If any outcome can be spun as "better," the hypothesis is not sharp enough. State upfront what data would lead you to conclude the change is useless or harmful.

## 3. Establishing a baseline before changing code

A baseline is the set of measurements of the current version under defined conditions. Without a baseline, you cannot tell how much a change helped or whether it merely coincided with environmental variance.

A baseline should record:

- Commit/build or artifact version.
- JDK vendor, version, and JVM flags.
- Collector and heap settings.
- Machine, CPU model, core count, memory, and storage.
- Container CPU/memory limits and quotas.
- OS/kernel or runtime environment.
- Dataset and input distribution.
- Request mix, concurrency, and arrival rate.
- Warm-up duration and measurement window.
- Throughput, latency distribution, and error rate.
- CPU, allocation, GC, heap, and native memory.
- Thread/queue/lock metrics when relevant.

### Equivalent conditions are required for comparison

If the new build runs on a faster machine, gets a larger heap, or receives easier inputs, outcomes cannot be attributed solely to the code change.

Lock down the environment when possible. Where complete locking is impossible, record differences explicitly and use experimental designs that reduce their impact.

### Baselines require multiple runs

A single run can be skewed by background processes, JIT warm-up, cache states, CPU frequency, or shared-environment noise. Repeat runs and inspect variance before treating a small improvement as meaningful.

## 4. Building a representative workload

A benchmark is meaningful only within the scope of the workload it simulates. A solid microbenchmark answers a narrow question, yet cannot predict whole-service performance by itself.

Describe the workload using:

- Request shares per endpoint or operation.
- Input sizes and distributions.
- Cache hit/miss ratios.
- Success/error ratios.
- Thread count/concurrency.
- Arrival rate and bursts.
- Read/write ratios.
- Tenant/key/schema distributions.
- Warm/cold cache state.
- Data size and live set.
- Dependency behavior.

### Open-loop and closed-loop loads

In a closed-loop load test, clients send the next request after the previous completes. When the service slows down, sending rates drop too; this can mask queueing and overload.

In an open-loop test, arrival rates stay largely independent of response time. This helps simulate continuous incoming traffic, provided sending timestamps, queueing, and coordinated omission are handled properly.

Do not record merely "concurrency = 100." Describe how requests are dispatched, arrival distributions, and how the system handles backlogs.

### Normal workloads and boundary workloads

Beyond the average workload, test:

- Small and large payloads.
- Cold and warm caches.
- Peak concurrency.
- Traffic bursts.
- High cardinality.
- Slow dependencies.
- Elevated error paths.
- Long-running requests.
- Skewed data distributions compared to the benchmark.

An optimization tailored only to a narrow case can make other cases worse.

## 5. Choosing metrics to measure both gains and costs

No single metric captures performance completely.

| Category | Metrics | Question |
|---|---|---|
| User latency | p50, p95, p99, max | How long do users wait? Does the tail worsen? |
| Throughput | requests/second, operations/second | How much work does the system complete? |
| Correctness | error rate, timeouts, retries | Does the optimization introduce bugs or failures? |
| CPU | CPU time/request, utilization, throttling | Did real CPU work decrease? |
| Allocation | bytes/op, objects/op, allocation rate | Did object creation decrease? |
| GC | pauses, frequency, CPU time, reclaimed bytes | How does the optimization affect the collector? |
| Heap | used, committed, live set, retained heap | How do live memory and headroom change? |
| Native memory | direct buffers, thread stacks, NMT | Did costs shift off-heap? |
| Concurrency | lock wait, queue depth, active threads | Did contention or backlogs grow? |
| Operations | startup, warm-up, code cache, recovery | Are there costs in other lifecycle phases? |

### Measure per unit of work

Lower total CPU can simply mean the system processed fewer requests. Measure CPU/request or CPU/operation alongside utilization and throughput.

Similarly, lower heap used is not automatically better if cache hits dropped and downstream I/O rose.

### Monitor guardrails

Pick thresholds that must not be breached, for example:

- Error rate does not exceed allowable limits.
- p99 does not worsen past the threshold.
- Retained heap stays within budget.
- CPU/request does not rise significantly.
- GC pauses and allocation stay within limits.
- Queue depth does not grow continuously.

Guardrails catch trade-offs before changes roll out broadly.

## 6. Distinguishing latency, throughput, and utilization

**Latency** is the duration for an operation to complete. **Throughput** is the count of operations completed per unit of time. **Utilization** describes resource consumption levels.

The three quantities are related yet not interchangeable.

For example, raising concurrency can increase throughput up to a point, after which queueing and contention push latency up rapidly. High CPU utilization can indicate CPU-bound work, or GC/spin loops burning CPU.

### Percentiles matter more than averages in services

Average latency can conceal a cluster of very slow requests. Inspect p50, p95, and p99 alongside error rates. Never take simple averages of per-instance percentiles to compute a global percentile; merge histograms or raw distribution data properly.

### Throughput must pair with quality

A service reporting 20,000 requests/second while returning errors or timeouts delivers no useful performance. Count only operations completed correctly per desired semantics.

### Little's Law

In a stable system, the fundamental relationship is:

\[
L = \lambda W
\]

Where L is the average number of requests inside the system, λ is the average arrival/completion rate, and W is the average time spent in the system. When arrival rate holds steady and latency increases, the number of waiting or in-flight requests usually rises accordingly.

This relationship explains why concurrency and queue depth climb when a service slows down.

## 7. Finding bottlenecks before optimizing

CPU profiles, allocation profiles, thread dumps, JFR, and system metrics reveal actual costs.

### CPU-bound

Signs:

- CPU near limits.
- Hot methods dominate CPU samples.
- Throughput barely grows as concurrency increases.
- Threads are mostly RUNNABLE and consuming CPU.

Look for hot methods, high-complexity algorithms, serialization, parsing, hashing, or redundant computation.

### Allocation/GC-bound

Signs:

- High allocation rate.
- Many short-lived objects.
- Frequent GC or rising pauses/GC CPU.
- Throughput falls as heap pressure grows.

JFR allocation events, GC logs, and profilers pinpoint allocation sites. Cutting allocations can help, provided those objects truly lie on hot paths.

### Lock/contention-bound

Signs:

- Many threads BLOCKED or waiting on monitors.
- JFR records monitor contention.
- Throughput stops scaling with thread count.
- One lock or queue serializes execution.

Adding threads rarely solves contention and often makes it worse.

### I/O or dependency-bound

Signs:

- CPU is idle while latency is high.
- Threads are WAITING/TIMED_WAITING on networks, databases, or filesystems.
- Queues build at dependencies.
- Response times correlate with downstream latency.

Optimizing service CPU will not fix a slow database.

### Do not optimize on gut feeling

Without a profile or metric pointing to a bottleneck, code edits risk adding complexity without fixing the real issue.

## 8. Choosing the right tools: JMH, JFR, and profilers

Different tools answer different questions.

| Tool | Used for | Does not replace |
|---|---|---|
| JMH | Controlled microbenchmarks of Java methods/operations | Full-service load tests |
| JFR | Recording runtime events: CPU, allocation, GC, locks, compilation | Full workload/controlled benchmark setups |
| `async-profiler` or equivalent | CPU, allocation, lock, or native profiling depending on mode | User-facing metrics |
| Thread dumps | Thread states, stacks, locks at a snapshot | Detailed timelines |
| GC logs | Collections, pauses, heap occupancy | Full object graphs and allocation sources |
| Heap dump/MAT | Retained objects, dominators, and paths to roots | CPU profiles |
| Load tests | Service behavior under traffic | Pinpointing exact hot methods without profilers |

### Using JFR

JFR can record over a bounded interval:

~~~bash
jcmd <pid> JFR.start name=perf-study settings=profile duration=60s filename=perf-study.jfr
~~~

Once finished, inspect the summary:

~~~bash
jfr summary perf-study.jfr
~~~

Analyze events in JDK Mission Control or compatible tools. Recording settings determine which events are captured and at what detail; profiling adds overhead, so consider that in production.

### Using profilers

CPU sampling usually locates CPU-heavy methods. Allocation profiling pinpoints where objects are created. Lock profiling exposes contention. Sampling has lower overhead than some instrumentation modes, though you still need to understand how the profiler collects data.

### Observe before modifying

Archive baseline recordings or profiles. After making changes, collect matching data under the same workload to compare.

## 9. Designing Java microbenchmarks with JMH

JMH (Java Microbenchmark Harness) is built to avoid common pitfalls when measuring Java code.

Example:

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ParseBenchmark {
    @Param({"small", "large"})
    public String inputKind;

    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = createInput(inputKind);
    }

    @Benchmark
    public int parse() {
        return parseInput(input);
    }
}
~~~

This is an illustrative skeleton; `createInput()` and `parseInput()` represent application logic. Run benchmarks inside a properly configured JMH project and keep inputs aligned with the measurement question.

### Key components

- **State:** defines state sharing per thread, group, or benchmark.
- **Param:** runs multiple input varieties or configurations.
- **Setup:** prepares data outside the measured section if setup is not part of the target operation.
- **Warmup:** allows JIT and runtime to settle into an appropriate state.
- **Measurement:** iterations used to take measurements.
- **Fork:** runs separate JVM processes to reduce interference from prior benchmarks' state/compilation.
- **BenchmarkMode:** selects throughput, average time, sample time, or single-shot per goal.
- **OutputTimeUnit:** display unit for results.

### Avoiding dead-code elimination

If computed results are unused, the compiler can drop part or all of the work. Return results, consume via `Blackhole`, or structure the benchmark so outputs have observable effects.

### Avoiding unrepresentative constant folding

If inputs are easily predictable constants, JIT can precompute results. Use state/parameters and suitable runtime data to measure real work.

### Avoiding benchmarks that only measure setup

If a benchmark generates data, opens files, or connects to databases on every invocation, determine whether those belong to production operations or setup. Never omit real costs, yet never accidentally include unrelated setup.

### Measuring allocation with JMH

JMH includes a built-in GC profiler across many setups:

~~~bash
java -jar benchmarks.jar ParseBenchmark -prof gc
~~~

Output can provide allocation rate and bytes/op. Verify profiler compatibility with your JDK and execution environment.

## 10. Warm-up and tiered compilation

Java methods typically start in the interpreter or lower compilation tiers before receiving optimized compilation once hot. Consequently, early timings can differ from steady state.

### Why warm-up matters

Warm-up can include:

- Class loading and initialization.
- JIT compilation.
- Profile collection.
- Cache population.
- Connection pool establishment.
- Runtime initialization.

Starting measurement too early measures startup/warm-up instead of steady state. If production scales to zero frequently or runs short-lived processes, startup/warm-up itself is the cost you need to measure.

### Warm-up must be representative

Warming up with tiny inputs or a single receiver type can produce JIT profiles unlike measurement. Use a workload matching real distributions and document iteration counts, durations, and cache states.

### Do not warm up forever

Excessive warm-up wastes time and can mask startup costs. Clarify the question: are you measuring cold start, time-to-steady-state, or steady-state throughput?

## 11. Controlling benchmark noise and bias

Benchmark results are influenced by:

- CPU frequency scaling and thermal throttling.
- Background processes.
- Container CPU quotas and noisy neighbors.
- GC timing.
- JIT compilation and code cache.
- Page caches, filesystems, and networks.
- Dataset/cache states.
- Thread scheduling.
- JVM startup and fork differences.

### Noise-reduction steps

1. Use the same machine or instance class.
2. Lock down JDK, flags, and container limits.
3. Run baseline and candidate under equivalent conditions.
4. Include dedicated warm-up.
5. Use multiple forks/iterations.
6. Avoid competing workloads on the same host.
7. Archive environment details and command lines.
8. Repeat runs when results look anomalous.
9. Inspect distributions and variance rather than a single average.

### Outliers should not always be deleted

An outlier may be noise, or it may be a real GC pause, throttling, or tail behavior. Investigate causes before dropping anything, and define exclusion rules upfront.

### Never compare runs under different loads

If the candidate received fewer requests, smaller payloads, or warmer caches, lower timings do not prove better code.

## 12. Statistical analysis and meaningful gains

A 1% change may sit well inside benchmark noise. Inspect variance across forks and runs rather than trusting one run's delta.

### Comparing effect sizes

For instance, if baseline averages 100 microseconds and candidate averages 98 microseconds, the observed drop is 2%. Knowing dispersion and repetition count is essential to judge whether this delta is stable.

### Percentiles require sufficient samples

p99 is estimated from the tail of the distribution. With too few requests, p99 fluctuates wildly. Collect enough samples and use suitable histograms.

### Never aggregate percentiles by averaging

If instance A has p99 100 ms and instance B has p99 300 ms, the 200 ms average is not the overall p99. Merge histograms or raw latency observations properly.

### Define meaningful thresholds upfront

Examples:

- Latency p95 must drop by at least 5%.
- p99 must not increase by more than 2%.
- CPU/request must not rise.
- Retained heap must stay within budget.
- Error rate must not rise.

Exact thresholds must fit the system's SLAs and cost profile; no universal number fits every application.

## 13. Measuring memory and GC costs too

A CPU optimization can inflate memory footprint. Caching or object pooling reduces computation/allocations by keeping objects alive longer.

Track:

- Allocation bytes/op.
- Allocation rate over time.
- Object counts and object ages.
- Heap used/committed/max.
- Post-GC live set.
- Retained heap and dominators.
- GC frequency, pauses, and CPU time.
- Promotion rate and old-generation occupancy.
- Direct buffers/native memory.
- Cache size and eviction rate.

### Lower allocation does not guarantee lower memory

Object pooling can lower allocation rate while keeping large pools alive for the entire process lifetime. If objects are rarely reused, pooling can raise retained heap and hurt cache locality.

### Caches need both hit and cost measurement

A cache with a high hit ratio yet heavy lock contention can still reduce throughput. Unbounded cardinality caches can cause memory leaks. Measure hits/misses, size, eviction, load latency, contention, and retained heap.

### GC pauses vs. total GC CPU

Short pauses do not necessarily mean low GC cost. Concurrent collectors can burn significant CPU while keeping pauses short. Measure both pause distributions and GC CPU/throughput.

## 14. Measuring concurrency and contention costs

A change can make single-threaded code faster while slowing multi-threaded execution.

For example, a cache backed by a synchronized map can run fast in single-threaded benchmarks yet turn into a bottleneck when many threads update it concurrently.

### Metrics to inspect

- Active thread counts.
- BLOCKED/WAITING times.
- Monitor contention.
- Lock wait/hold times.
- Queue depth and queue wait.
- Context switches or CPU saturation.
- Throughput vs. concurrency scaling.
- p95/p99 as client count rises.

### Thread-local optimizations

`ThreadLocal` can cut contention on per-thread state, yet on long-lived thread pools it can retain objects across requests if not cleared. Measure both memory retention and thread counts.

### Object pooling

Pooling avoids allocation yet adds synchronization, lifecycle, and reset costs. For small objects, fresh allocation and generational GC can beat pooling. Measure on your actual JDK and collector.

## 15. Amdahl's law and bottleneck shifting

If only a fraction of a program improves, total speedup is capped by the unchanged portion.

Amdahl's law gives maximum speedup:

\[
S = \frac{1}{(1-P) + \frac{P}{N}}
\]

Where P is the improvable fraction of time and N is the speedup of that fraction.

For instance, if 20% of request time sits in one method and that method becomes twice as fast, maximum overall speedup is:

\[
S = \frac{1}{0.8 + 0.2/2} \approx 1.11
\]

Roughly 11% in a simplified model, not 50%.

### Bottlenecks shift after optimization

Initially a service is CPU-bound on JSON parsing. After cutting parse costs, database latency may dominate. Optimizing parsing further yields diminishing returns.

Re-profile after every major change. Never assume the old bottleneck remains the new bottleneck.

## 16. Assessing operational cost and complexity

Optimization costs go beyond CPU and memory. A change can make a system harder to operate.

Consider:

- Greater code complexity.
- Harder cache invalidation.
- Longer startup/warm-up.
- More configuration knobs to manage.
- New dependencies or native components.
- Higher risk of race conditions.
- Harder debugging.
- Increased disk/log/telemetry volume.
- Changed behavior on failure or overload.
- Portability impacts across JDKs/vendors.

### Performance budget

You can track resource budgets per operation:

| Resource | Baseline | After optimization | Guardrail |
|---|---:|---:|---|
| CPU/request | Measured | Measured | Stay within budget |
| Allocation/request | Measured | Measured | Do not grow unexpectedly |
| Retained heap | Measured | Measured | Stay within memory budget |
| p99 latency | Measured | Measured | Stay within SLA |
| Error rate | Measured | Measured | Do not increase |
| Startup/warm-up | Measured | Measured | Fit scaling policy |

Fill in real measured data; never use this table to invent placeholder numbers.

## 17. Practical example: adding a bounded metadata cache

Suppose profiling reveals repeated schema metadata parsing. We try caching constructed metadata.

### Before change

~~~java
Metadata parseMetadata(Schema schema) {
    return expensiveParse(schema);
}
~~~

Every call builds new metadata and executes parsing.

### After change

~~~java
final class MetadataCache {
    private final Cache<SchemaKey, Metadata> cache =
            createBoundedCache();

    Metadata get(Schema schema) {
        SchemaKey key = SchemaKey.from(schema);
        return cache.get(key, ignored -> expensiveParse(schema));
    }
}
~~~

`createBoundedCache()` represents a size/weight-bounded cache with eviction; it is not a standard Java API. Real implementations must define concurrency, expiry, and invalidation.

### Expected benefits

- Fewer metadata parses.
- Lower CPU/request on repeated schemas.
- Potentially lower allocation bytes/request.
- Higher throughput on cache-hit workloads.

### Costs that must be measured

- Higher retained heap holding metadata.
- Cache misses may add latency.
- Lock contention or concurrent loading may appear.
- Eviction and invalidation consume CPU.
- Growing schema cardinality drives memory higher.
- Cold start may lag while cache is unpopulated.
- Schema changes can serve stale metadata if invalidation is wrong.

### Experiment

Run identical workloads on baseline and candidate:

1. Warm the cache with representative schema distributions.
2. Measure cache hit/miss rates and CPU/request.
3. Measure allocation and retained heap.
4. Increase concurrency to check contention.
5. Increase cardinality to test the memory budget.
6. Trigger schema updates to verify invalidation.
7. Compare p50/p95/p99 and error rates.

Keep the cache only if actual gains outweigh memory/complexity costs and no guardrails break.

## 18. Designing A/B and production experiments

Microbenchmarks and load tests may not fully mirror production. For significant changes, verify on live traffic under strict controls.

### A/B or canary

- Assign a small instance group to the candidate.
- Keep a control group on the baseline.
- Distribute equivalent traffic.
- Monitor identical metrics over identical windows.
- Account for differences in hosts, zones, tenants, and traffic mixes.
- Ramp candidate traffic while guardrails remain green.
- Roll back if regressions occur.

### Avoiding bias

If the candidate runs on better hosts or receives easier traffic, A/B comparisons skew. Balance instances, randomize routing where appropriate, and compare matching workload slices.

### Canaries need stop criteria

Define upfront:

- Maximum error rate.
- Maximum p95/p99.
- CPU/memory budgets.
- GC pause or OOME thresholds.
- Queue depth/backlogs.
- Minimum observation window.

Never wait for the entire fleet to suffer before rolling back.

## 19. Decision process for keeping or rejecting an optimization

After measuring, classify outcomes:

| Outcome | Decision |
|---|---|
| Clear benefit, costs within guardrails, correctness intact | Safe to keep and roll out |
| Gain smaller than noise | Insufficient evidence; do not claim success |
| Better latency but memory exceeds budget | Tune or reject |
| Higher throughput but p99/error rates worsen | Evaluate against SLAs; likely reject |
| Strong microbenchmark yet unchanged service | Re-inspect service workload and overall bottlenecks |
| Non-repeatable results | Redesign the experiment |
| Correctness or data integrity changes | Roll back immediately and investigate |
| Gain applies only to rare workloads | Weigh business value before keeping complexity |

### Do not keep changes out of sunk-cost bias

Experiment results are data, not a grade on effort spent. A falsified hypothesis is still valuable if it rules out an ineffective optimization path.

### Archive negative results too

Record which changes did not help, which workloads were tested, and why they were rejected. This avoids repeating dead-end experiments and preserves institutional rationale.

## 20. Documenting experiments for reproducibility

An experiment record should include:

- Name and objective.
- Observed problem.
- Hypothesis.
- Baseline and candidate commits.
- JDK, flags, collector, and environment.
- Workload/dataset/concurrency.
- Commands and tool versions.
- Warm-up/fork/measurement settings.
- Baseline metrics.
- Candidate metrics.
- Costs and guardrails.
- Correctness results.
- Conclusion: keep, revise, reject, or inconclusive.
- Owner and timestamp.
- Links to JFRs, profiles, logs, and raw outputs.

Do not save just a screenshot of one number. Archive raw data and artifacts sufficient for re-analysis.

## 21. Common mistakes when optimizing

| Mistake | Consequence | Fix |
|---|---|---|
| Optimizing before profiling | Fixes the wrong bottleneck | Measure and find hot paths first |
| Measuring only average latency | Misses tail regressions | Inspect p50/p95/p99 and error rates |
| Running benchmarks once | Confuses noise with real gains | Multiple forks/iterations and repeats |
| Uncontrolled warm-up | Mixes startup/JIT into steady state | Separate cold-start vs. steady-state |
| Constant inputs | JIT constant-folds away work | Use representative data and proper state |
| Unused outputs | Dead-code elimination | Return values or use `Blackhole` |
| Microbenchmarks only | Misses queues/dependencies/service GC | Pair with load tests and production metrics |
| Adding threads for throughput | Can raise contention and queueing | Measure concurrency scaling |
| Unbounded caches | Retained heap and leaks | Bound size/weight, eviction, and invalidation |
| Pooling everything | Retains memory; adds lock/reset costs | Compare allocation against pooling |
| Cutting allocation while raising live set | GC/heap costs can climb | Measure both allocation and retained memory |
| Changing multiple variables at once | Unclear what caused the outcome | Change one factor per experiment |
| Skipping correctness checks | Optimizations can break behavior | Run tests and invariant checks |
| No rollback plan | Regressions spread broadly | Canary and rollback thresholds |
| Archiving only positive results | Loses lessons from failed tests | Archive negative results and conditions |

## 22. Practical checklist for an optimization hypothesis

Before editing code:

- [ ] Problem and impact are clearly defined.
- [ ] Profiles/metrics support the hypothesis.
- [ ] Hypothesis and falsification criteria are written.
- [ ] Baseline and workload are archived.
- [ ] Benefit metrics and guardrails are chosen.
- [ ] Correctness expectations are clear.

During testing:

- [ ] Only one primary factor is changed.
- [ ] JDK, flags, environment, and inputs are recorded.
- [ ] Warm-up and measurement match the question.
- [ ] Enough forks/iterations or samples are collected.
- [ ] Latency, throughput, and resources are all recorded.
- [ ] Relevant allocation, GC, memory, and contention are monitored.

Before rollout:

- [ ] Correctness tests pass.
- [ ] Gains exceed noise and meet pre-set thresholds.
- [ ] No guardrails are breached.
- [ ] Canary and rollback criteria are in place.
- [ ] Post-deploy dashboards/alerts are ready.
- [ ] Experiment record is complete enough to reproduce.

## 23. Self-check exercises

### Exercise 1: Writing a hypothesis

An endpoint has high p99; JFR shows CPU concentrated in serialization.

**Question:** Write an optimization hypothesis, proposed change, expected benefits, and at least three costs to measure.

**Hint:** Inspect CPU/request, allocation, payload size, p99, and correctness.

### Exercise 2: Unfair baseline

A candidate ran on a faster CPU and received smaller payloads than the baseline.

**Question:** Why can't you conclude the candidate is faster? Redesign the measurement.

**Hint:** Identical environment, workload, and warm-up conditions.

### Exercise 3: Strong microbenchmark, flat production

A method runs 40% faster in JMH, yet service throughput rises by only 1%.

**Question:** Use Amdahl's law to explain. What new bottleneck should be profiled?

**Hint:** The method may represent a small share of total time; bottlenecks may have shifted.

### Exercise 4: Cache cuts CPU but grows heap

A metadata cache lowers CPU/request, yet retained heap climbs sharply with tenant count.

**Question:** Which metrics and guardrails decide whether to keep the cache?

**Hint:** Size/cardinality, eviction, hit ratio, retained heap, GC, and p99.

### Exercise 5: Pooling slows down under high concurrency

An object pool is fast on one thread, yet throughput drops at 64 threads.

**Question:** Which mechanisms could cause the regression? How should lock contention and allocation be measured?

**Hint:** Shared locks, reset cost, false sharing, or pool contention.

### Exercise 6: Good average, bad p99

A candidate lowers average latency, yet p99 doubles.

**Question:** Why is the average insufficient? List potential causes and how to check them.

**Hint:** Queueing, locks, GC, cache misses, outliers, and dependency tails.

### Exercise 7: Canary rollback

An optimization raises throughput by 8%, yet error rate and CPU throttling both rise.

**Question:** Would you keep the change? Define guardrails and rollback steps.

**Hint:** Throughput must be evaluated alongside correctness, resource cost, and SLAs.

## 24. Key takeaways when optimizing a hypothesis

A trustworthy optimization decision answers four questions:

1. **What problem is being solved?** Use metrics and profiles to locate the bottleneck under a concrete workload.
2. **By what mechanism is the change expected to help?** Write a verifiable hypothesis and falsification criteria.
3. **What are the gains and costs?** Measure latency distributions, throughput, CPU, allocation, GC, heap, native memory, contention, and correctness.
4. **Are results repeatable and safe to roll out?** Use baselines, repeated runs, representative workloads, canaries, guardrails, and rollbacks.

Never optimize merely because code looks untidy or a microbenchmark produces a pretty number. Start from data, vary one factor under control, measure both benefits and costs, and document negative outcomes. An optimization should be kept only when it improves real objectives without violating system boundaries and remains reproducible under documented conditions.
