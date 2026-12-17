# Distinguishing Microbenchmarking from End-to-End Application Testing

A faster Java method does not necessarily make the service faster. A microbenchmark may show that a parser uses 20% less CPU time, yet the actual endpoint remains slow because requests wait on connection pools, databases, networks, or executor queues. Conversely, a load test can show throughput dropping without indicating which method is consuming CPU. Both measurement types complement each other, but they have different boundaries, assumptions, and interpretations.

**Microbenchmarking** isolates a small operation such as a method, algorithm, data structure, or processing snippet to measure cost within a single JVM. **End-to-end or service-level performance testing** drives a workload through the service's actual processing path—including multiple components and dependencies—to measure latency, throughput, error rate, resources, and behavior under load. Between the two extremes lie component benchmarks, integration tests, and scoped load tests.

This lesson belongs to the **Performance Measurement** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also covers practical reading of GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize the runtime.

After this lesson, you will be able to:

- Distinguish microbenchmarks, component benchmarks, integration tests, load tests, and end-to-end performance tests.
- Select the appropriate measurement level for an engineering question.
- Understand the JVM benchmark lifecycle: warm-up, JIT, measurement, fork, and state.
- Use JMH properly and avoid dead-code elimination, constant folding, loop distortion, and profile contamination.
- Explain why a strong method benchmark does not prove the whole service is better.
- Design service tests with representative request mixes, data, dependencies, and concurrency.
- Measure latency distributions, throughput, CPU, memory, GC, and queues at the application level.
- Combine microbenchmarks with profilers, JFR, GC logs, and production telemetry.
- Evaluate noise, repeatability, and result applicability.
- Write performance reports with clear conclusion scopes and limitations.

## 1. Two measurement levels answer two different questions

A microbenchmark asks: **how much time or resources does this operation consume under isolated conditions?**

An end-to-end test asks: **what will users or calling systems observe when the entire processing path receives a real workload?**

| Aspect | Microbenchmark | End-to-end application test |
|---|---|---|
| Measurement unit | Method, operation, algorithm | Request, transaction, job, or workflow |
| Scope | Narrow, controlled | Multiple components and dependencies |
| Environment | Usually inside one JVM process | Service, container, network, and dependencies |
| Primary metrics | ns/op, ops/s, allocation/op | p50/p95/p99, throughput, errors, CPU, memory |
| Isolation capability | Higher | Lower; multiple variables interact |
| Suitable question | Is implementation A faster than B? | Does the service meet SLOs under load? |
| Risk | Results may not reflect real execution paths | Hard to attribute cause to a single method |

### Example

A JSON parsing function has two implementations. JMH can compare CPU time and allocation of both implementations on the same payload.

However, the API using that function also has to receive requests, authenticate, acquire connections, query the database, serialize responses, and send them over the network. If the database accounts for 90% of latency, a 20% faster parser may barely change endpoint p99.

### Not interchangeable

Microbenchmarks do not fully simulate queues, networks, dependencies, and concurrency. End-to-end tests cannot isolate the cost of one method when many components run concurrently. Pick the tool for the question, then connect findings across levels.

## 2. The performance measurement ladder from small to large

Measurement activities can be divided into tiers:

~~~text
Algorithm / method
       |
       v
Microbenchmark (JMH)
       |
       v
Component / library benchmark
       |
       v
Integration performance test
       |
       v
Service load / stress / soak test
       |
       v
End-to-end workflow / production telemetry
~~~

### Microbenchmark

Measures a small operation inside the JVM. Examples: parsing a payload, looking up in a map, encoding a buffer, or transforming a collection.

### Component benchmark

Measures a larger-bounded component such as a repository, serializer, cache client, or batch processor. The component may use fake dependencies or embedded services, while explicitly stating its scope.

### Integration performance test

Measures interaction between real or near-real components, such as the application with a database, broker, or cache. It exposes serialization, protocol, connection pool, and query behavior costs.

### Service load test

Drives workload into the service through a production-like interface to measure capacity, latency, queueing, resource usage, and overload behavior.

### End-to-end workflow

Measures a journey across multiple services or systems from initiation to business completion. Results reflect overall experience but are hard to attribute without tracing.

### Production measurement

Telemetry/canary testing reflects live traffic and the real environment. It adds evidence to controlled tests, but requires safe rollout and confounder control.

## 3. When should you use a microbenchmark?

Use a microbenchmark when the question is sufficiently narrow and isolatable.

Examples:

- Comparing two sort/filter algorithms on the same data.
- Measuring parse/serialize cost for a format.
- Comparing collections or data structures.
- Measuring allocation of a specific operation.
- Evaluating whether a code change reduces CPU time.
- Checking whether a method becomes a hot path after profiling.

### Suitable conditions

- The operation can be invoked repeatedly with deterministic inputs.
- Setup can be separated from the timed section.
- Uncontrolled dependencies can be avoided.
- Outputs can be observed to prevent the compiler from eliminating work.
- The JVM has enough warm-up and measurement time.
- Results are repeatable in the same environment.

### When microbenchmarks are not suitable

If the question involves queues, networks, databases, thread scheduling, autoscaling, cache clusters, or end-to-end SLOs, a method benchmark is not enough. Use appropriate component/integration/load tests.

## 4. When do you need end-to-end application testing?

Use service-level or end-to-end tests when you need to understand the behavior of the full processing path.

Typical questions:

- Do p95/p99 meet SLOs at peak traffic?
- How many successful requests per second can the service handle?
- Do queues grow continuously as arrival rate increases?
- Do CPU/memory stay within container budgets?
- Do database pools, brokers, or downstream services become bottlenecks?
- Does autoscaling keep up with bursts?
- When dependencies slow down, how do timeouts/retries/backpressure behave?
- During a soak test, do heap/RSS/threads/queues drift?

### End-to-end does not mean running all of production

You can use staging or performance environments with topologies and configurations close to production. What matters is documenting which dependencies are real, which are simulated, resource limits, and environmental differences.

### Application-wide testing requires observability

Looking only at total response time makes it hard to tell whether time is spent in the gateway, queue, application, database, or network. Traces, service metrics, JFR, GC logs, and resource metrics are needed for decomposition.

## 5. What does a microbenchmark measure?

A microbenchmark typically measures the execution time of an operation across many invocations. In the JVM, results are affected by the interpreter, JIT compilation, inlining, escape analysis, garbage collection, CPU caches, and runtime profiles.

### Latency and throughput of an operation

- Average time/op: average time per operation as computed by the harness.
- Throughput: number of operations completed per unit of time.
- Sample time: time distribution of individual invocations if supported by the benchmark mode.
- Allocation/op: amount of allocation associated with the operation.
- CPU/op: CPU time attributed to the operation when measurable by tools.

These metrics are not equivalent. Throughput mode shows ops/s; average-time mode shows average duration; sample-time mode shows sample distribution. Choose the mode based on the question.

### Operation boundary

Define precisely what falls inside the timed method. If the benchmark measures object construction, file reads, or network calls while production reuses objects/connections, the results no longer compare the intended operation.

### Setup and teardown

Setup can prepare data or state before measurement. Teardown can release resources after measurement. If production actually performs setup on every request, measure it separately or build a benchmark that includes that cost.

## 6. JMH and the benchmark lifecycle in the JVM

JMH is a harness for JVM microbenchmarks. It handles many issues that a handwritten `System.nanoTime()` loop misses: warm-up, measurement iterations, forks, state scopes, and result consumption.

A JMH benchmark typically has these phases:

1. **Setup:** prepare state and inputs.
2. **Warm-up:** run enough iterations for the JVM to collect profiles and potentially JIT-compile hot code.
3. **Measurement:** collect samples or throughput according to configuration.
4. **Fork:** run the benchmark in a fresh JVM process to isolate runtime state.
5. **Teardown:** clean up resources if needed.

### Warm-up is not just running a few times

The JVM can promote methods from the interpreter through compilation tiers, inline methods, and optimize based on profiles. Benchmarks that start measuring too early can mix different execution states.

### Fork

Forking spawns a new JVM process per run. It reduces interference from profiles/JIT/heap state left by prior benchmarks. Enough forks are needed to understand cross-process variance, rather than just repeating measurement iterations inside one JVM.

### State scope

JMH supports state per thread, benchmark, or group. Choose a scope matching the object ownership and contention you intend to measure. A shared state can introduce synchronization/false sharing inconsistent with the original goal.

## 7. Example of a properly bounded JMH benchmark

The example below measures a lookup in a pre-built map. Setup is outside the timed operation.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class LookupBenchmark {
    private Map<Integer, String> values;
    private int key;

    @Setup(Level.Trial)
    public void setup() {
        values = new HashMap<>();
        for (int i = 0; i < 10_000; i++) {
            values.put(i, "value-" + i);
        }
        key = 4_321;
    }

    @Benchmark
    public String lookup() {
        return values.get(key);
    }
}
~~~

This example returns the result so JMH observes it. If the benchmark only calls `values.get(key)` and discards the result, the compiler can eliminate the work if there are no observable side effects.

### Things to check

- Does the dataset represent the size and locality you want to measure?
- Does a fixed key create an overly specialized constant/branch profile?
- Does thread scope match production?
- Are you measuring map construction as well, or only lookup?
- Are results stable across forks?

A benchmark can be technically valid yet only represent one key, one map size, and one thread. Document that scope.

## 8. Common microbenchmark pitfalls

### Dead-code elimination

If a result is unused, JIT can eliminate computations that do not affect observable behavior. Use return values or `Blackhole` so results are consumed.

### Constant folding

If inputs are constants and expressions can be precomputed, JIT can replace computation with known values. Use controlled varying inputs/states to avoid measuring constant usage instead of the intended operation.

### Loop distortion

Writing a large manual loop inside a benchmark can alter inlining, loop optimizations, and amortization. JMH already manages invocations/iterations; do not add loops merely to extend runtime without reason.

### Profile contamination

Running multiple implementations in the same JVM or at the same method call site can turn profiles polymorphic, causing JIT to optimize differently than when each runs alone. Forks and separate benchmarks help reduce contamination.

### Setup inside the timed path

If each invocation builds a large dataset, the benchmark measures setup too. That may be right if production builds the dataset every time, but wrong if the target is lookup only.

### Single run and single number

JIT, CPU frequency, GC, and OS scheduling introduce noise. Multiple forks, repetitions, and reporting dispersion/uncertainty are needed—not just a single average.

## 9. Using Blackhole and controlling results

`Blackhole` is JMH's mechanism for consuming results without forcing the benchmark to perform artificial side effects.

~~~java
@Benchmark
public void parse(Blackhole blackhole) {
    Parsed value = parser.parse(input);
    blackhole.consume(value);
}
~~~

If a benchmark method returns an object or primitive, JMH can consume the return value as well. Use `Blackhole` when consuming multiple results or when the method returns `void`.

### Do not add distorting side effects

Logging, file writes, or updating a shared counter in every invocation can become a bottleneck. Side effects should only appear if they are real costs you intend to measure.

### Verify result correctness

Performance is meaningless if an implementation produces wrong outputs. Run separate correctness tests covering edge cases, Unicode, null/missing values, overflows, and boundary inputs. Never let benchmarks replace correctness validation.

## 10. Benchmark modes and reading JMH results

JMH offers several benchmark modes. Choose a mode based on the question, not habit.

| Mode | Primary output | Used when |
|---|---|---|
| Throughput | Operations per time unit | Comparing sustained processing rate |
| AverageTime | Average time per operation | Interested in mean cost per operation |
| SampleTime | Distribution of sample times | Inspecting variation/tail at microbenchmark scope |
| SingleShotTime | Single execution duration | Measuring one-shot operations or controlled cold-ish paths |
| All | Multiple modes | Exploring, though each result must be understood |

### Throughput is not a latency percentile

Throughput mode reports operations per time unit under benchmark conditions. It does not directly answer the p99 of a full-service API.

`SampleTime` in JMH is also not equivalent to a production latency histogram: invocation boundaries, harness, concurrency, and workloads differ greatly. Do not treat a microbenchmark's p99 as an endpoint p99 commitment.

### Units and scale

Always read output alongside units, benchmark mode, thread count, forks, warm-up, and measurement settings. `100 ns/op` and `100 ops/s` cannot be compared directly without knowing mode and concurrency.

### Error margin

JMH output typically prints a score and an error estimate. Error estimates do not replace full analysis of variance, outliers, and environment. Archive raw output to compare across runs.

## 11. State, threads, and contention in microbenchmarks

By default, microbenchmarks can accidentally measure a different state than production.

### Scope.Thread

Each benchmark thread has its own state. Suitable when production workers own separate objects or when measuring uncontended operations.

### Scope.Benchmark

Threads share a single state. Suitable when measuring shared structures, provided synchronization, cache coherence, and contention are understood.

### Group benchmarks

Can simulate multiple operations concurrently accessing shared state, such as readers/writers. Operation ratios and thread counts per group must be specified.

### False sharing

Threads updating different fields residing on the same cache line can trigger cache-line bouncing. If production has that memory layout, it is a real cost; if the benchmark creates it accidentally, results can mislead.

### Thread count

A single-threaded benchmark does not prove a data structure scales when multiple threads access it concurrently. Conversely, running many threads under a low CPU quota may measure scheduler/throttling rather than the algorithm.

## 12. Component benchmarks and integration performance tests

When an operation requires real components, expand scope incrementally.

### Component benchmark

For example, measuring a repository or serializer with in-memory fixtures. It exercises most application code while omitting networks, database servers, or brokers.

Document which components are real, which are faked, and whether setup/fixture costs lie in the timed path.

### Integration performance test

Connects the application to a real database, cache, or broker in a test environment. This introduces protocols, serialization, connection pools, query plans, and dependency scheduling.

### Embedded dependencies

Embedded databases/brokers are easy to spin up and repeat, but can differ from production systems in configuration, disk, concurrency, network, and storage engines. Do not assume embedded performance represents managed services.

### Mocks and fakes

Mocks are very useful for testing logic and injecting controlled failures. However, mocks typically return fast without real queues, disks, networks, contention, or resource limits. Use mocks to isolate application paths, not as sole proof of end-to-end capacity.

## 13. Designing end-to-end application tests

Service-level tests must send requests through the most production-like entry point and measure both outcomes and resources.

### Components

- Load generator producing workload.
- Gateway/load balancer if in the request path.
- Service JVM in a container.
- Database/cache/broker/downstream services.
- Metrics, logs, and distributed tracing.
- Dataset and state management.
- Test controller managing ramps, spikes, soaks, and stop conditions.

### Metrics to collect

| Category | Metrics |
|---|---|
| User-facing | p50/p95/p99, error rate, timeouts |
| Load | Offered/accepted/completed/successful rates |
| Queue | Queue depth, wait time, backlog |
| JVM | Heap/live set, allocation, GC pause/CPU |
| Native | RSS/PSS, direct buffers, NMT categories |
| CPU | Process/container CPU, throttling, CPU/request |
| Threads | Thread count, pool active/queued, lock wait |
| Dependency | Connection wait, query latency, broker lag |
| Lifecycle | Startup, readiness, warm-up, recovery |

### End-to-end tracing

Traces decompose time by service/span. Ensure sampling policies capture enough slow requests, or use tail-based sampling when appropriate. Low random sampling alone can miss rare but critical events.

## 14. Workload and data at the service level

Service tests must reproduce request mix, payloads, tenant/key distributions, cache states, concurrency, and arrival patterns.

### Request mix

A fast endpoint representing 90% of traffic can hide a slow endpoint if only averages are inspected. Report per route/operation as well as service-wide.

### Payload distribution

Use payload sizes and structures following percentiles. Include malformed/edge inputs if production must handle them; measure error paths separately if they are outside the main target.

### Data scale and cardinality

Small datasets can fit in memory or caches, reducing disk/network/database work. Maintain cardinality, index sizes, tenant mixes, and working sets appropriate to the question.

### Cache state

Measure cold cache, warm cache, and cache churn if all three occur in the service lifecycle. Record hit ratios, evictions, and invalidations.

### Dependency behavior

Dependencies should exhibit latency, throughput, and error behavior close to the target environment. If real dependencies cannot be used, simulate latency and failure distributions, documenting models and limitations.

## 15. Concurrency and load models in end-to-end tests

A load test can use a closed-loop user model or an open-loop arrival rate. Each answers a different question.

### Closed-loop user model

A user sends the next request after receiving a response, optionally with think time. Useful when modeling a fixed number of active users.

### Open-loop arrival model

The generator schedules requests at an arrival rate independent of responses. Useful when traffic arrives from external sources that do not slow down simply because the service slows down.

### Coordinated omission

Closed-loop or blocked generators can fail to record requests that should have been sent while the service was slow. Use tools supporting scheduled arrival/latency correction when needed and report how metrics were computed.

### Queueing

When arrival rate exceeds service rate, queues grow. Requests retain payloads, contexts, and buffers longer, increasing memory usage. Track queue depth and wait time alongside latency.

### Backpressure and overload

Tests must verify queue bounds, rejections, timeouts, retry budgets, and graceful degradation. Do not measure throughput only while the system has spare capacity.

## 16. Test environment and production parity

The test environment does not need to match production in every detail, but differences that could affect results must be documented.

### Important factors

- JDK vendor/version/build and JVM flags.
- CPU model, quota, cpuset, and throttling.
- Memory limit, cgroup version, and swap policy.
- OS/kernel, container runtime, and architecture.
- Replica count and network topology.
- Database instance class, storage, and indexes.
- Cache size, broker partitions, and replication.
- Observability/profiling agents.
- Autoscaling, readiness, and termination settings.

### Shared environments and noisy neighbors

If multiple tests or workloads share a host, CPU, disk, network, and caches may experience contention. Record host and generator resource utilization; isolate resources when necessary.

### Production-like does not require production data

Synthetic or anonymized data can be used while preserving distributions, cardinality, skew, sizes, and temporal patterns. Protect privacy and keep secrets out of artifacts.

## 17. Startup, warm-up, and steady-state at both levels

Both microbenchmarks and service tests must distinguish phases, though the state needing warm-up differs.

| Phase | Microbenchmark | Service test |
|---|---|---|
| Startup | JVM fork, class loading | Process, framework, dependency readiness |
| Warm-up | Operation JIT profile | JIT, cache, connection pool, data path |
| Measurement | Invocation/iteration samples | Request mix and system metrics |
| Recovery | Usually less relevant | Queue drain, cache rebuild, restart |
| Soak | Extended benchmark process | Leaks/drift and resource exhaustion |

### Do not ignore cold-start objectives

If an application scales to zero, is short-lived, or runs short batch jobs, startup/first-request latency may be a primary objective. Never exclude warm-up from conclusions if production actually pays that cost.

### Steady state requires multiple metrics

A service is in steady state only when throughput, latency, queues, CPU, memory, caches, and dependencies stop drifting beyond set tolerances. Stable CPU while queues grow continuously is not steady state.

## 18. Profiling and diagnostics to bridge the two measurement levels

Microbenchmarks show how small operations differ. Profiling identifies which operations matter inside the service.

### JFR

JFR can highlight CPU hot methods, allocations, GC, lock contention, thread parking, and compilation. Choose recording settings and durations according to the question.

### GC logs

GC logs verify allocation rates, pauses, collection causes, heap occupancy, and GC CPU. High allocation in a microbenchmark only matters at the service level if called often enough or if object lifetimes become significant.

### Thread dumps

Thread dumps show whether threads are running, waiting on locks, parked, or waiting on I/O. Multiple snapshots distinguish persistent states from a random instant.

### Heap dumps

Heap dumps reveal object retention, dominators, and GC roots. Use when suspecting live set growth or memory leaks; dumps can be large and contain sensitive data.

### NMT and OS metrics

NMT tracks a portion of HotSpot's native memory. Cross-check with RSS/PSS, `smaps`, cgroup memory, and `BufferPoolMXBean` when heap does not explain memory footprint.

### Choose tools by hypothesis

Do not capture every dump on every test. A parser microbenchmark may only need JMH's allocation profiler; rising service RSS needs JMX/NMT/OS metrics; a p99 spike needs tracing/JFR/GC/thread evidence.

## 19. Connecting microbenchmarks to service bottlenecks

For a microbenchmark to add value, you must prove the measured operation relates to an actual bottleneck.

### Process

1. Measure the service and identify slow or CPU-intensive request paths.
2. Use traces/JFR/profilers to find methods or operations consuming significant CPU/allocation.
3. Build a microbenchmark simulating inputs and state for that operation.
4. Compare implementations or algorithms.
5. Run correctness tests.
6. Integrate the candidate into the service.
7. Run the same end-to-end workload.
8. Verify whether gains appear in SLOs/CPU cost.

### Amdahl’s Law

If the optimized code accounts for only a small fraction of total time, overall application speedup is bounded.

\[
Speedup = \frac{1}{(1-P)+P/S}
\]

Where P is the optimizable fraction of time and S is the speedup of that part. If only 10% of total time is spent in a parser and the parser becomes twice as fast, the ideal overall speedup is only about 1.053x, roughly 5.3%.

The formula assumes the remaining portion stays unchanged and no bottlenecks shift; real systems can be more complex due to queueing and contention.

## 20. Controlling noise and repeatability

Microbenchmarks are sensitive to JIT, GC, CPU frequency, thermal state, OS scheduling, and background activity. Service tests are additionally sensitive to dependencies, networks, autoscaling, and dataset state.

### Comparison rules

- Use the same artifact/dependencies when comparing a single code path.
- Record JDK, flags, OS, CPU, and container limits.
- Run enough forks/repetitions.
- Keep dataset, seed, and workload mix constant.
- Control warm-up and cache state.
- Randomize or alternate baseline/candidate order when drift exists.
- Save raw outputs and logs.
- Never report only the best run.

### Noise and effect size

An improvement smaller than run-to-run variance is not solid evidence. Report appropriate median/mean, dispersion, confidence intervals if using statistical methods, and run counts.

### Do not arbitrarily discard outliers

Outliers can be environmental noise, or they can be real GC pauses, lock convoys, or dependency tails. Determine the cause before excluding them from analysis. If the target metric is p99, those outliers are the very data that matter.

## 21. Reporting micro and macro results separately

Reports should keep the two levels separate so readers do not extrapolate out of scope.

### Microbenchmark report

Record:

- Question and operation boundary.
- JMH version, benchmark mode, state scope.
- Warm-up, measurement, fork, and thread counts.
- Input distribution and setup.
- JDK/flags/OS/CPU.
- Score, unit, error/dispersion, and raw output.
- Correctness checks.
- Applicability scope and limitations.

### Service test report

Record:

- Service artifact/image/JDK.
- Topology and dependencies.
- Dataset/request mix/load model.
- Warm-up/steady-state gate.
- p50/p95/p99, throughput, error rate.
- CPU, memory, GC, queue, thread, and dependency metrics.
- Measurement window and sample count.
- Environment differences.
- Rollback/guardrail status.

### Scoped conclusions

You can conclude "implementation B reduces the average time of the parse operation in JMH with payload distribution X." You cannot conclude "the API is 20% faster" without measuring the API under a representative workload.

## 22. Example: optimizing a parser from microbenchmark to service test

Suppose an API receives JSON requests and calls a database. JFR shows the parser consumes a significant portion of CPU in the application span.

### Phase 1: identify the operation

Select the parse method and representative input payloads. Separate payload setup from the timed section if production receives payloads already read from the network layer.

### Phase 2: microbenchmark

Use JMH to compare parsers A and B with:

- Small/medium/large payloads following observed distributions.
- Nested objects, arrays, and Unicode.
- Consistent warm-up, measurement, and forks.
- Allocation profiler or JMH GC profiler if applicable.
- Separate correctness tests confirming identical output.

Suppose parser B reduces average time by 18% and allocation/op by 12% across tested payloads.

### Phase 3: integrate and measure component

Run the parser in the request handler or a component benchmark to verify that object mapping, validation, and serialization do not introduce greater new costs.

### Phase 4: end-to-end load test

Run the same request mix, database dataset, concurrency, and CPU/memory limits. Measure p50/p95/p99, successful throughput, CPU/request, GC, and error rate.

If p99 drops by only 2%, that can be a reasonable outcome when database/queues dominate request time. If CPU/request drops noticeably while latency stays flat, the change can still deliver cost value as long as guardrails are respected.

### Conclusion

The microbenchmark proves parser B is cheaper for the tested inputs. The service test tells you whether that gain is large enough to improve SLOs or operational cost.

## 23. Example: faster microbenchmark, slower service

A team replaces `HashMap` with a new data structure. Single-threaded JMH shows 25% faster lookups.

After canary deployment, p99 increases and CPU utilization rises.

### Hypotheses

- The new structure has contention when accessed by multiple threads.
- Allocation or resize behavior differs at production cardinality.
- Real workload cache locality differs from the microbenchmark.
- Larger object footprint increases GC or cache misses.
- Request mix includes writes/updates, whereas the benchmark measured reads only.
- JIT profiles or branch distributions differ.

### Investigation steps

1. Compare single-threaded JMH against group/multi-threaded benchmarks.
2. Use production-like dataset/cardinality.
3. Use JFR to inspect CPU, allocations, and locks.
4. Use GC logs to inspect heap/collection behavior.
5. Compare p99 by endpoint and request mix.
6. Cross-check RSS/heap and CPU/request.
7. Roll back if canary guardrails are violated.

### Lesson

A microbenchmark valid for one thread and one input may still fail to represent service concurrency and data distribution.

## 24. Example: end-to-end test reveals a bottleneck without pinpointing the method

A service load test shows throughput plateauing at 700 requests/second and p99 rising steeply above that offered load. Application CPU is only 45%, while database connection wait and queue depth rise.

### Interpretation

The service is limited by connection pool or database capacity. Increasing JVM heap, switching collectors, or optimizing a parser will likely not raise capacity.

### Next steps

- Trace requests to measure connection wait and query time.
- Inspect active/idle connections, pool wait, and database saturation.
- Use JFR/thread dumps to identify parked or blocked threads.
- Inspect query plans and indexes.
- Test load profiles with bounded concurrency and different connection pool sizes within the database budget.
- Re-run end-to-end tests to verify capacity.

### Role of microbenchmarks

Once tracing points to a query mapping or serialization method consuming substantial CPU, a microbenchmark can evaluate implementations. Yet service capacity must still be verified at integration/load levels.

## 25. Matrix for choosing test levels

| Question | Appropriate level | Required evidence |
|---|---|---|
| Does algorithm A or B use less CPU? | Microbenchmark | JMH score, allocation, correctness |
| Does the serializer create too many objects? | Micro/component benchmark | Allocation/op, CPU/op |
| How long does the repository take to query the DB? | Integration test | Query timing, pool wait, DB metrics |
| Does the API meet p99 at peak? | Service load test | Histograms, throughput, errors, queues |
| Does a cross-service workflow meet its deadline? | End-to-end test | Distributed traces and business completion |
| Does the candidate improve live traffic? | Canary/production telemetry | SLOs, resource metrics, controlled rollout |
| Why are requests slow? | Profiling/tracing/diagnostics | JFR, traces, thread dumps, GC logs |

### Choose the smallest level sufficient to answer the question

If you only need to compare an algorithm, you do not need to stand up the entire system. If you need to evaluate an API's p99, you cannot stop at JMH. Start at the smallest scope capable of testing the hypothesis, then expand to verify system impact.

## 26. Workflow combining microbenchmarks and end-to-end tests

1. **Define service goals:** SLOs, throughput, CPU cost, memory, and error guardrails.
2. **Measure service baseline:** load test/tracing/metrics to identify bottlenecks.
3. **Select an impactful operation:** based on CPU profile, allocation, or traces.
4. **Design the microbenchmark:** inputs, state, operation boundary, and JMH configuration.
5. **Verify correctness:** confirm candidate produces identical results.
6. **Measure micro:** multiple forks, warm-up, measurement, and noise analysis.
7. **Integrate candidate:** run unit/component/integration tests.
8. **Re-measure whole service:** same workload and environment; compare p99/throughput/CPU/memory.
9. **Triangulate evidence:** JFR, GC, threads, heap/NMT, and dependency metrics.
10. **Controlled rollout:** canary, guardrails, and rollback criteria.
11. **Document findings:** separate micro results from service-level results.

## 27. Anti-patterns when comparing micro and macro

| Anti-pattern | Why it is wrong | Fix |
|---|---|---|
| Using JMH to claim an API is faster | Does not measure queues/network/dependencies | Run service-level tests |
| Using load tests to conclude which method is slow | Many components interact | Profile then microbenchmark the operation |
| Benchmarking a single fixed input | JIT/cache optimize for a narrow case | Use representative input distributions |
| No warm-up or forks | Mixes JIT/runtime states | Use JMH lifecycle |
| Handwritten `nanoTime` loop | Prone to dead-code/loop distortion | Use JMH |
| Ignoring benchmark results | JIT may eliminate computation | Return values/`Blackhole` |
| Benchmarking only one thread | Misses contention/concurrency | Group/multi-thread and service tests |
| Mocking all dependencies then claiming capacity | Ignores network/DB/pool behavior | Integration/load tests with suitable dependencies |
| Looking only at averages | Hides tail latency | Percentiles/histograms |
| Not recording workload/data state | Not reproducible | Test manifests and dataset versions |
| Optimizing a non-bottleneck method | Tiny service-wide benefit | Drive changes from profiles/traces |
| Arbitrarily dropping outliers | May discard real GC/lock/dependency tails | Investigate root causes |
| Changing multiple factors at once | Unknown which change caused the result | Controlled experiments |

## 28. Practice checklist

### Before microbenchmarking

- [ ] Question is narrow enough and operation boundary is clear.
- [ ] Operation ties to an observed bottleneck.
- [ ] Input distribution and state are documented.
- [ ] Setup/teardown are properly separated from the timed section.
- [ ] JMH mode, state scope, threads, warm-up, measurement, and forks are chosen.
- [ ] Results are consumed via return value or `Blackhole`.
- [ ] Correctness is tested separately.

### Before service/end-to-end testing

- [ ] Request mix, payloads, dataset, and cache state are representative.
- [ ] Real vs. fake dependencies are documented.
- [ ] CPU/memory/container limits are verified.
- [ ] Load model, concurrency, arrival rate, and bursts are selected.
- [ ] Load generator has sufficient capacity.
- [ ] Observability covers latency, throughput, errors, queues, CPU, and memory.
- [ ] Warm-up/steady-state gates are defined.
- [ ] Canary/rollback guardrails are ready if testing in production.

### During analysis

- [ ] Micro results and service results are reported separately.
- [ ] p50/p95/p99 and sample count are inspected.
- [ ] CPU/request and peak memory are cross-checked.
- [ ] JFR/GC/threads/heap/NMT are used according to hypotheses.
- [ ] Noise and multiple runs are considered.
- [ ] Conclusions stay within the scope of the tested workload.

## 29. Self-check exercises

### Exercise 1: Choosing the right measurement level

You want to know whether two implementations of an encode function differ in CPU time and allocation.

**Question:** Which benchmark type, tool, and metrics should you choose? What inputs must be controlled?

**Hint:** JMH, appropriate mode, payload distribution, warm-up/forks, and allocation/op.

### Exercise 2: Good JMH yet unchanged API p99

JMH shows a parser is 30% faster, yet API p99 barely changes.

**Question:** Does that prove the benchmark is wrong? Analyze the parser's share of total request time.

**Hint:** Amdahl’s Law, database/network/queue, and CPU cost/request.

### Exercise 3: Strong single-thread microbenchmark, production regression

A candidate is 20% faster on a single thread, yet p99 rises during canary rollout.

**Question:** Which differences in state, contention, allocation, and data distribution need inspection?

**Hint:** Multi-thread/group benchmarks, JFR locks/CPU, GC, and request mix.

### Exercise 4: Load test with a mock database

The service reaches 2,000 requests/second in a test using a mock database, while production only reaches 500.

**Question:** Which costs did the mock omit? Which integration tests should run next?

**Hint:** Network, queries, connection pools, disk, transactions, and database capacity.

### Exercise 5: Fluctuating JMH results

Three forks yield 80, 82, and 120 ns/op respectively.

**Question:** Should 80 ns/op be reported as the conclusion? Find possible causes and design the next measurement.

**Hint:** Outliers, GC, CPU frequency, background activity, profiles, and dispersion.

### Exercise 6: Higher service throughput, worse p99

A candidate increases successful throughput by 8%, yet p99 jumps 40% and peak memory approaches the limit.

**Question:** Can the candidate be kept? Which guardrails and evidence need inspection?

**Hint:** SLOs, tail distribution, queues, GC, native memory, and container budgets.

### Exercise 7: Planning from bottleneck to microbenchmark

JFR shows a transform method uses 25% of request-path CPU. Design the microbenchmark and service validation.

**Question:** What are the inputs, state, JMH setup, correctness checks, load profile, metrics, and rollback criteria?

**Hint:** Start from evidence, isolate the method, then verify in integration/load tests.

## 30. Key takeaways for distinguishing microbenchmarking and end-to-end testing

A microbenchmark answers how much a small operation costs under controlled conditions. An end-to-end test answers how the whole service or workflow behaves under real workloads and dependencies. Component and integration tests bridge those two levels.

Use JMH to test narrow hypotheses about methods, algorithms, allocations, or data structures. Use tracing, JFR, and profiling to prove the operation relates to a bottleneck. After making changes, use integration/load/end-to-end tests to verify whether p99, successful throughput, CPU, memory, GC, and reliability improve under representative conditions.

Do not infer whole-application performance from a single microbenchmark number; nor expect a load test by itself to pinpoint which method to optimize. Trustworthy results come from choosing the right measurement boundary, controlling the workload, understanding JVM state, and connecting evidence across tiers.
