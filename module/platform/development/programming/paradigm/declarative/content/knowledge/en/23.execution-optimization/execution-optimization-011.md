# Measuring Latency, Throughput, and Resources to Verify Plans

An execution plan assumed equivalent to a specification still requires evaluation under realistic operating conditions. An optimizer may pick a valid physical plan that turns out slow, memory-hungry, I/O-heavy, or unable to sustain concurrent load. Conversely, a benchmark showing a plan runs faster never proves it preserves semantics.

Verifying a plan requires measuring at least three metric groups: **latency** tells how long one unit of work takes; **throughput** tells how much work completes per unit time; **resource usage** shows how CPU, memory, storage, and network are consumed. Collect these metrics on representative workloads in a repeatable environment and methodology.

This lesson focuses on designing measurements, reading execution plans, comparing baselines with candidate plans, and interpreting results without mistaking performance benchmarks for proofs of correctness.

## 1. Three questions measurements must answer

When evaluating an execution plan, define clearly:

1. **How fast does it respond?** Measure duration from receiving work to completion, including distribution and tail latency.
2. **How much work does it finish?** Measure requests, queries, records, or tasks completed per unit time.
3. **How many resources does it consume?** Measure CPU, memory, I/O, network, thread counts, connections, and related infrastructure costs.

For example, a new join plan may cut single-query latency from 800 ms down to 300 ms while raising memory from 200 MB to 3 GB. If the system runs one query at a time, that may be fine; if hundreds run concurrently, memory becomes the limiting factor.

No single metric proves one plan superior. Evaluate metrics together against workload goals.

## 2. Latency: look beyond averages

Latency is the time required to complete one unit of work. Depending on measurement boundaries, it may include:

- Queue wait time.
- Parsing and validating the specification.
- Planning or fetching a cached plan.
- Reading data and executing operators.
- Transmitting results back to the caller.
- Serializing or writing output.

Define start and end boundaries explicitly. Measuring only operator runtime while omitting queue time fails to reflect end-to-end request experience.

### 2.1. Mean, median, and percentiles

Common summary statistics:

| Metric | Meaning |
| --- | --- |
| Mean | Arithmetic average across samples. |
| Median / p50 | Half of samples finish at or below this latency. |
| p90 | 90% of samples finish no slower than this value. |
| p95 | 95% of samples finish no slower than this value. |
| p99 | 99% of samples finish no slower than this value. |
| Max | Slowest sample observed; sensitive to outliers and sample size. |

Example:

<text color="secondary" size="sm">Illustrative workload latency over a measurement window</text>

| Metric | Baseline | Candidate plan |
| --- | ---: | ---: |
| p50 | 80 ms | 55 ms |
| p95 | 240 ms | 110 ms |
| p99 | 900 ms | 650 ms |
| Mean | 125 ms | 82 ms |

The new plan improves median and p95 markedly, yet p99 stays high. A subset of requests may hit large partitions, cache misses, or resource contention. Looking only at the mean hides tail-latency issues.

### 2.2. Tail latency

Tail latency is the slow upper tail of the distribution, typically monitored at p95, p99, or higher percentiles. It is often driven by:

- Garbage collection or memory pressure.
- Slow I/O, cache misses, or page faults.
- Data skew making one partition larger than others.
- Lock contention, or exhausted thread or connection pools.
- Retries, timeouts, or slow downstream dependencies.
- Queue buildup as the system nears saturation.

A system with crisp p50 yet terrible p99 can still violate user SLOs. Inspect the full latency distribution rather than a single aggregate number.

### 2.3. Histograms and percentiles

Histograms group latencies into buckets. They are useful when aggregating across multiple instances or processes. Never average individual p99 values to compute a fleet-wide p99; use histograms with compatible buckets or proper raw sample aggregation to recompute percentiles.

When comparing, keep units, bucket boundaries, and time windows identical. For long-tailed workloads, log-scale charts help reveal both low-latency behavior and high outliers.

## 3. Throughput: work completed per unit time

Throughput can be expressed as:

- Requests per second (req/s).
- Queries per second (QPS).
- Transactions per second (TPS).
- Rows or records per second.
- Bytes per second.
- Jobs completed per minute.

Units must fit the work. A query returning one row and a query scanning billions of rows cannot be treated as equivalent units when reporting raw QPS alone.

### 3.1. Offered load vs. achieved throughput

- **Offered load:** volume of work clients attempt to send into the system.
- **Achieved throughput:** volume of work the system actually completes.

At low offered load, the system completes nearly all requests. As load passes capacity, queues lengthen, latency climbs, and achieved throughput plateaus or drops.

Do not confuse requests sent with requests completed successfully. Reports must separate completed, failed, rejected, timed out, and still-queued requests.

### 3.2. Throughput must be paired with service quality

A system can artificially sustain throughput by queuing more requests. If latency exceeds SLOs, that is not a meaningful win.

When reporting throughput, include:

- p50/p95/p99 latency.
- Error and timeout rates.
- Queued request counts.
- Resource utilization.
- Concurrency and dataset size conditions.

### 3.3. Sustained throughput vs. peak throughput

Short bursts lasting seconds can exceed what a system sustains long term. Benchmarks must run long enough to expose queue growth, GC, cache churn, compaction, checkpointing, or background tasks.

## 4. Resource utilization and efficiency

Measured resources depend on architecture, typically including:

| Resource | Suggested metrics | What to watch |
| --- | --- | --- |
| CPU | CPU time, utilization, cycles, instructions | Computation, serialization, locks, or busy waiting. |
| Memory | Heap, RSS, allocation rate, peak memory | Buffers, caches, object churn, spills, and GC. |
| Storage | Read/write bytes, IOPS, queue depth, latency | Full scans, random I/O, temp files, spills. |
| Network | Bytes/s, packets, round-trip latency | Shuffles, remote scans, inter-service transfers. |
| Threads | Active/blocked threads, context switches | Thread pool saturation and contention. |
| Connections | Pool usage, wait time, timeouts | Saturated databases or remote services. |
| Accelerator | GPU utilization, transfers, device memory | Data-copy overhead and device occupancy. |

### 4.1. Peak memory matters more than average in many workloads

A hash join may allocate memory proportional to its build-side rows. Low average memory does not rule out sharp spikes on large partitions.

Measure peak or high-water marks per query/task alongside disk spill counts. Spilling prevents out-of-memory errors yet commonly spikes latency and I/O.

### 4.2. High CPU utilization is not automatically bad

90% CPU can mean the system utilizes hardware efficiently if throughput is high and latency stays steady. It can also signal an overly expensive query or a wasteful loop.

Pair utilization with throughput, latency, CPU per request, and profiles. The goal is rarely minimal CPU usage; the goal is finishing valid work within cost and SLO targets.

### 4.3. Normalizing resources per unit of work

Comparing raw total CPU across runs misleads when throughput differs. Compute:

\[
CPU\ per\ request = \frac{Total\ CPU\ time}{Completed\ requests}
\]

Similarly:

- Bytes read per query.
- MB peak memory per concurrent task.
- Compute cost per million records.
- Network bytes per returned result.

Normalized metrics reveal efficiency across shifting workloads or throughput levels.

## 5. Relationship between concurrency, latency, and throughput

As concurrency rises, throughput usually climbs until a resource bottlenecks. Past that point, extra concurrency mostly grows queues and latency.

A useful relation is Little's Law:

\[
L = \lambda W
\]

where:

- `L`: average number of work items in the system, both executing and queued.
- `λ`: average throughput in items completed per second.
- `W`: average time an item spends in the system.

For example, if the system completes 200 requests/second with 1,000 requests in flight on average, average residency time is roughly 5 seconds in steady state. If latency rises without throughput rising, queued requests are likely accumulating.

### 5.1. Saturation point

The saturation point is the load region where a resource or component approaches its limit. Symptoms include:

- CPU pinned near maximum while throughput flattens.
- Queue depth or wait time climbing sharply.
- Connection pools running empty frequently.
- Storage latency spiking as IOPS saturate.
- Memory pressure triggering constant GC or spills.
- Error/timeout rates climbing with offered load.

Benchmarks should locate the saturation region, not measure just one arbitrary concurrency level.

### 5.2. Amdahl's Law and speedup limits

If part of a job is strictly sequential, adding workers cannot accelerate the whole program indefinitely.

\[
Speedup(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

where `P` is the parallelizable fraction and `N` is worker count. If 80% of work parallelizes, the sequential 20% caps ideal speedup at 5x.

Real coordination, synchronization, and data-transfer overhead lower speedup further.

## 6. Designing representative workloads

A benchmark is meaningful only when its workload reflects reality or the specific hypothesis under test.

Specify:

- Input size distributions.
- Row counts, column counts, data types, and null rates.
- Data skew, cardinality, and duplicates.
- Cache hit/miss ratios.
- Read/write ratios.
- Short/long query ratios.
- Concurrency and burst patterns.
- Error rates or malformed data rates.
- Frequency of schema, partition, or statistics changes.

### 6.1. Do not benchmark only a small dataset

A tiny dataset fits completely in cache, failing to represent production workloads hitting disk or remote storage. Larger datasets expose memory pressure, spills, shuffles, and data skew.

Use multiple sizes—such as small, typical, and large—and document dataset sizes and generation rules.

### 6.2. Data skew

If a single key covers 70% of records, certain partitions or aggregate groups dwarf others. Uniform workloads hide this pathology.

Include both balanced and skewed datasets when skew can occur in production.

### 6.3. Sensitive data

Never copy production PII or secrets into benchmarks. Synthesize fixtures preserving size distributions, cardinality, skew, and null rates without copying sensitive values.

## 7. Load models: closed-loop vs. open-loop

How the load generator dispatches work strongly shapes measurements.

### 7.1. Closed-loop load

Each client sends a request, waits for completion, then sends the next. With multiple virtual users, each maintains a fixed concurrency of in-flight requests.

Strengths:

- Naturally models clients waiting for responses before continuing.
- Easy to bound in-flight concurrency.

Limitations:

- When the server slows down, clients slow their send rate automatically.
- Can mask latency spikes under heavy load because offered load drops with response slowdown.

### 7.2. Open-loop load

The load generator emits requests on a schedule or target arrival rate independent of prior response times.

Strengths:

- Fits event-driven systems or traffic with external arrival rates.
- Exposes queue buildup when the server falls behind offered load.

Limitations:

- Requires queue bounds and tracking incomplete requests.
- The load generator itself must sustain target rates.

### 7.3. Coordinated omission

Coordinated omission happens when a load generator fails to record requests that should have been sent while the system stalled, because it waited for earlier requests to finish. Reported latencies look deceptively healthy.

Mitigations:

- Pick the load model matching real traffic.
- In open-loop tests, measure latency from scheduled send time to completion.
- Use tools with documented coordinated-omission handling.
- Report offered load, achieved throughput, and queued/dropped counts.

## 8. Inspecting execution plans instead of only total runtime

When tuning SQL or pipelines, identify which operators spend time and where intermediate data builds up.

Useful execution plan details:

- Estimated rows vs. actual rows.
- Operator invocation/loop counts.
- Rows entering and exiting each operator.
- Actual time or elapsed time per node.
- Buffer/cache hits, disk reads, or bytes scanned where reported.
- Peak memory, spills, and temporary data.
- Network/shuffle bytes.
- Join and aggregate strategies.
- Wait times or blocking operators.

### 8.1. Estimated cardinality vs. actual cardinality

Optimizers rely on statistics to estimate row counts. When estimated rows miss actual rows by orders of magnitude, join orders or memory grants can fail badly.

Example:

| Operator | Estimated rows | Actual rows |
| --- | ---: | ---: |
| Scan orders | 1,000,000 | 980,000 |
| Filter status = PAID | 10,000 | 420,000 |
| Join customers | 12,000 | 510,000 |

Severe underestimates at the filter can lead the optimizer to choose nested loop or undersize memory. Check statistics, histograms, column correlations, or parameter sensitivity.

### 8.2. Operator times do not always sum directly

In parallel or pipelined plans, operator timings can overlap. Summing every node's elapsed time can exceed total wall-clock duration. Understand how your engine defines each field before comparing.

### 8.3. EXPLAIN and EXPLAIN ANALYZE

Many databases offer `EXPLAIN` to view estimated plans and `EXPLAIN ANALYZE` (or equivalents) to run queries and collect actual metrics.

Common conceptual syntax, varying by DBMS:

```sql
EXPLAIN ANALYZE
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

`EXPLAIN ANALYZE` typically executes the query. For mutating statements, side-effecting functions, or heavy queries, assess the environment and impact beforehand. Syntax, detail level, and semantics differ across PostgreSQL, MySQL, SQL Server, Oracle, and analytical engines.

## 9. Verifying SQL plans with a controlled procedure

Example query:

```sql
SELECT c.region, SUM(o.amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region;
```

Measurement workflow:

1. Run `EXPLAIN` to record the chosen plan.
2. Run actual-plan analysis in a safe test environment.
3. Record estimated/actual rows at every operator.
4. Identify the scan, join, aggregate, or sort driving major cost.
5. Record CPU, I/O, memory, and spills if available.
6. Change one variable—such as an index or statistics—and re-measure.
7. Verify query results and semantics match before and after.

### 9.1. Indexes can cut I/O yet raise write cost

An index accelerates read queries while consuming storage and adding maintenance on inserts, updates, and deletes. Read-only benchmarks miss write amplification.

If workloads mix reads and writes, benchmark mixed operations and index maintenance costs.

### 9.2. Warm cache vs. cold cache

The first run may hit disk; later runs read from buffer cache. Decide whether your benchmark targets cold-start, warm steady-state, or both.

Never compare a cold-cache baseline against a warm-cache candidate. If testing cold caches, use a valid reset procedure and note environmental effects.

### 9.3. Parameter sensitivity

A query may run rapidly for parameters matching few rows yet crawl for parameters matching most of the table. Benchmark across multiple representative parameter classes rather than one favorable input.

## 10. Measuring Java and Java Stream reliably

Java runs on the JVM with JIT compilation, garbage collection, and runtime optimizations. Wrapping a tiny method in `System.nanoTime()` once is rarely reliable.

Key considerations:

- Warmup so the JVM compiles hot paths.
- Process forks to isolate runtime state across benchmarks.
- Sufficient iterations and sample sizes.
- Consuming results to prevent dead-code elimination.
- Excluding setup or unrelated allocations from measured scopes.
- Controlling data, GC, heap, and thread counts.

### 10.1. Using JMH for microbenchmarks

JMH is widely used for JVM benchmarking. Illustrative example:

```java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class StreamBenchmark {
    private List<Integer> values;

    @Setup
    public void setup() {
        values = IntStream.range(0, 100_000)
            .boxed()
            .toList();
    }

    @Benchmark
    public long sequentialStream() {
        return values.stream()
            .filter(value -> (value & 1) == 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return values.parallelStream()
            .filter(value -> (value & 1) == 0)
            .mapToLong(Integer::longValue)
            .sum();
    }
}
```

This benchmark compares two pipelines over a prebuilt list. It does not generalize to every workload: data sits in memory, work is trivial, and there is no I/O. Run inside a properly configured JMH harness and inspect allocations, GC, CPU, and cross-fork variance.

### 10.2. Avoiding dead-code elimination and unwanted constant folding

If a result goes unused, the compiler/JIT can delete the computation. JMH provides return-value sinks and `Blackhole` to ensure results are consumed.

Avoid single constant inputs when measuring general work; the JIT may specialize constants away. Use representative state/parameters and verify what is actually being measured.

### 10.3. Microbenchmarks vs. application benchmarks

JMH suits isolated method or computation comparisons. It does not automatically capture database latency, HTTP overhead, serialization, queuing, or whole-system dynamics.

For end-to-end applications, run load tests or integration benchmarks in production-like environments covering every layer.

## 11. Profiling to explain why a plan is slow

Benchmarks tell what happened; profiling uncovers why.

Common techniques:

- CPU sampling or flame graphs to pinpoint CPU hotspots.
- Allocation profiling to locate object churn.
- Heap analysis to spot retained objects or leaks.
- GC logs to inspect pauses, allocation rates, and promotion.
- I/O profiling to identify slow files or block devices.
- Network tracing to measure transfer and round trips.
- Lock profiling to expose contention.
- Query plan analysis to spot costly operators and misestimated cardinalities.

### 11.1. CPU-bound vs. I/O-bound

Low CPU paired with high latency often means tasks wait on disk, network, locks, or remote services. Adding CPU workers will not clear that bottleneck and can pile more queue onto dependencies.

High CPU concentrated inside an expression suggests optimizing that expression or pruning data earlier rather than adding concurrency blindly.

### 11.2. Flame graphs are not wall-clock timelines

Flame graphs typically display stack-sample proportions by CPU time or a specific sampled event. They spotlight hot paths, provided you read the right profile type. A CPU flame graph omits time requests spend blocked waiting on I/O.

### 11.3. Profiling adds overhead

Instrumentation, tracing, or sampling can perturb timing. Tune profiler overhead appropriately and avoid comparing heavily profiled runs directly against unprofiled runs as if conditions matched.

## 12. Designing A/B comparisons between two plans

When comparing baseline and candidate, change as few variables as possible so results stay interpretable.

Basic procedure:

1. Fix the workload and fixtures.
2. Verify both plans return equivalent results.
3. Warm up identically.
4. Measure baseline and candidate under matching conditions.
5. Repeat across multiple runs or forks.
6. Record latency distributions, throughput, and resource usage.
7. Report variance and confidence intervals where appropriate.
8. Repeat across varied dataset sizes and concurrency levels.

### 12.1. Avoid environmental drift between runs

CPU frequency scaling, thermal throttling, background jobs, network traffic, cache state, database stats, and GC can skew results. Stabilize the environment or alternate execution order to reduce bias.

Running all baseline iterations first and all candidate iterations second can bias results if machine load shifts mid-test. Interleave or randomize run order where setup permits.

### 12.2. Repeat and report uncertainty

A single run 3% faster may be pure noise. Inspect distributions across runs, standard deviations, confidence intervals, or bootstrap bounds. Never cherry-pick the fastest run.

### 12.3. Match stopping conditions

Both plans need matching work completed or matching measurement windows, identical warmup rules, and identical outlier policies. If one candidate times out heavily, comparing latency across only successful requests is invalid.

## 13. Choosing metrics by system type

Different workloads prioritize different targets.

| Workload type | Key metrics |
| --- | --- |
| Interactive APIs | p50/p95/p99 latency, error rate, req/s, queue time |
| Batch processing | Total completion time, records/s, CPU-hours, peak memory, spill |
| SQL analytics | Query latency, rows scanned, bytes read, shuffle, memory, spill |
| Stream processing | Event throughput, end-to-end lag, checkpoint time, backpressure |
| Build/compiler | Build time, incremental time, CPU, peak RSS, cache hit rate |
| Java Stream in-process | Time/op, throughput, allocation/op, GC, CPU utilization |
| Desired-state controller | Reconcile duration, queue depth, API calls, convergence time, retries |

### 13.1. Batch workloads

In batch jobs, total job completion time often outweighs per-record latency. Measure sustained throughput, peak memory, and recovery under retries.

### 13.2. Interactive workloads

For APIs or interactive queries, p95/p99 latency and error rates are paramount. High throughput with SLO-violating tail latency is still a failure.

### 13.3. Streaming workloads

In streams, average throughput can match ingestion rate while lag climbs during traffic bursts if consumers fall behind peak arrival rates. Track end-to-end lag and backlog, not just events/s.

## 14. SLOs and acceptance thresholds

Benchmarks should be judged against Service Level Objectives (SLOs) or product thresholds.

Example:

```text
Workload: Report read API
Load: 250 requests/second for 30 minutes
SLO: p95 < 300 ms
SLO: p99 < 900 ms
SLO: error rate < 0.1%
Resource budget: peak RSS < 4 GB per instance
```

These numbers are illustrative; real thresholds derive from product requirements and infrastructure capacity.

A candidate may beat the baseline yet still miss the SLO. Conversely, if both pass the SLO, the candidate consuming less CPU and memory can lower cost or expand capacity.

### 14.1. Error budgets and measurement errors

Include failed and timed-out requests in comparisons. Measuring latency only over succeeded requests can make a flaky candidate look fast because slow requests timed out.

### 14.2. Capacity headroom

Do not size only for average load. Reserve headroom for traffic bursts, data growth, failover, and background maintenance. Benchmarks should probe expected peak load and degraded-resource scenarios.

## 15. Cost and efficiency per unit of work

Optimizations often target cost reduction rather than raw latency alone.

Example metrics:

- CPU milliseconds per query.
- Memory GB-hours per batch.
- Storage I/O bytes per million records.
- Compute cost per report.
- Network bytes per shuffled partition.
- Energy or accelerator cost where measurable.

If a candidate raises latency 5% while cutting CPU 40% and still satisfying SLOs, it can be the superior choice for batch workloads. Decisions depend on objectives; no single metric dominates universally.

## 16. Common benchmarking pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Measuring once | Results dominated by random noise | Repeat runs and report distributions. |
| Reporting only the mean | Hides tail latency | Report p50/p95/p99 and histograms. |
| Dataset too small | Everything stays cached in RAM | Use representative scale and skew. |
| Cold cache vs. warm cache | Unfair comparison | Control and document cache state. |
| Load generator throttles itself | Hides latency under saturation | Choose open/closed loops deliberately; report offered load. |
| Ignoring failed requests | Candidates with many timeouts look fast | Report successes, failures, timeouts, and rejections. |
| JMH without warmup/fork | JVM unstabilized | Configure warmup, measurement, and forks properly. |
| Unused benchmark output | JIT deletes computation | Return results or use Blackhole. |
| Microbenchmarks only | Misses I/O and queuing | Pair with integration/load tests. |
| CPU metrics only | Ignores memory and I/O | Profile across all key resources. |
| Uncontrolled background load | Cross-run interference | Isolate hosts or record background load. |
| Benchmarking without checking output | Optimizations may break semantics | Verify equivalence before and after. |

## 17. Reproducible benchmark reporting

A benchmark report should record:

- Goals and hypotheses.
- Engine, runtime, compiler, and connector versions.
- Hardware, OS, JVM flags, database config, and network topology.
- Dataset, schema, cardinality, skew, and fixture generation method.
- Query/specification and execution plan.
- Warmup, measurement duration, iterations, and forks.
- Load model, offered load, and concurrency.
- Latency distributions, throughput, and error rates.
- CPU, memory, I/O, network, GC, and spills.
- How result equivalence was verified.
- Limitations, noise sources, and reproduction instructions.

### 17.1. Store plans and configs alongside metrics

Recording latency numbers without queries, plans, engine versions, and datasets makes reproduction hard. Attach workload IDs and run artifacts to every benchmark run.

### 17.2. Keep sensitive data out of artifacts

Execution plans, logs, and benchmark fixtures can expose literals, table names, or values. Scrub secrets and sensitive fields before sharing reports.

## 18. Example: comparing two aggregation plans

Suppose we compute revenue by region across 100 million orders.

**Plan A:** full table scan, filter status, then hash aggregate.

**Plan B:** index/partition pruning to read paid orders only, then partial aggregate per partition and combine.

Illustrative benchmark:

| Metric | Plan A | Plan B |
| --- | ---: | ---: |
| Elapsed time | 42 s | 19 s |
| Rows scanned | 100 million | 28 million |
| CPU time | 95 CPU-s | 52 CPU-s |
| Peak memory | 2.1 GB | 1.4 GB |
| Spill to disk | 8 GB | 0 GB |
| Output rows | 120 | 120 |

Plan B looks stronger on latency and resources. Before accepting it:

1. Verify all 120 output rows match in value and multiplicity.
2. Check nulls, duplicates, and decimal precision.
3. Ensure fixtures test empty partitions and skewed partitions.
4. Repeat across controlled cache states.
5. Test expected concurrency to verify aggregate memory.
6. Compare actual vs. estimated rows and check plan stability across parameters.

If results match and gains reproduce on representative workloads, adopting Plan B is well founded. A single fast run is insufficient.

## 19. End-to-end plan verification process

1. **Set goals:** latency, throughput, resources, cost, or capacity?
2. **Choose workloads:** representative scale, skew, nulls, concurrency, and request mix.
3. **Verify semantics:** outputs, duplicates, order, errors, and side effects must hold.
4. **Capture baseline:** save plans, latency distributions, throughput, and resource metrics.
5. **Inspect plans:** check estimated/actual cardinalities, costly operators, and waits/spills.
6. **Change one factor:** index, rewrite, parallelism, partitioning, or config.
7. **Measure candidate:** keep environment, fixtures, load model, and duration constant.
8. **Analyze tail and saturation:** inspect p95/p99, queues, errors, and resource ceilings.
9. **Profile bottlenecks:** CPU, allocations, GC, I/O, network, or lock contention.
10. **Repeat for confidence:** multiple iterations, forks, and dataset scales.
11. **Check SLO/cost:** does the candidate meet goals with adequate headroom?
12. **Archive report:** retain artifacts for reproduction and regression tracking.

## 20. Connection to declarative programming

In declarative programming, logical specifications state what to achieve; the engine decides how to execute. Users need not dictate whether the engine chooses index scans, hash joins, vectorized execution, or parallel reduction. Yet they do need rigorous ways to verify that chosen plans perform well on real workloads.

Measurement complements semantic verification:

- **Correctness checks** confirm plans preserve promised outputs and behaviors.
- **Performance measurements** quantify duration and resource consumption.
- **Profiling** explains where costs originate.
- **Load/capacity tests** establish sustainable load within SLOs.

Each activity answers a distinct question. Benchmarks never substitute for equivalence tests; equivalence tests never prove a plan meets performance requirements.

## Conclusion

Verifying an execution plan requires measuring latency distributions, throughput, and CPU, memory, storage, and network consumption on representative workloads. Percentiles and histograms expose tail latency; offered load, achieved throughput, and queues reveal saturation; normalized resource metrics compare efficiency per unit of work.

Execution plans and actual metrics pinpoint expensive operators, while profiling uncovers root causes. JMH suits JVM microbenchmarks; load and integration tests are essential for whole-system evaluation. Verify semantics first, compare baseline and candidate fairly and repeatedly, evaluate against SLOs and cost targets, and preserve full artifacts for reproducibility. A plan deserves adoption only when it honors both its semantic contract and operational goals.
