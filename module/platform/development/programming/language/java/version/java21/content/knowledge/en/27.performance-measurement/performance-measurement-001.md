# Building a Baseline Before Changing Language Constructs, Executors, or Collectors

## 1. What Is a Performance Baseline?

A baseline is a set of metrics measured from an application version under a clearly defined environment and workload. It serves as the reference point for comparison after changing Java code, task execution strategy, or the garbage collector.

For example, before migrating a service from a platform thread pool to virtual threads, you need to know how many requests per second the current system handles, what the p95/p99 latency is, how CPU and heap are used, whether queues grow, and how the database is handling load. After the change, measure again under the same workload and environment to determine whether the result actually improved or merely shifted the bottleneck elsewhere.

A baseline is not a single number. A valuable baseline should record:

- Application version, commit, and build configuration.
- JDK vendor, version/update, JVM arguments, and operating system.
- CPU, RAM, container quota/limit, and host machine configuration.
- Input data, request distribution, and concurrency level.
- How the benchmark/load test was run, warm-up duration, and measurement duration.
- Throughput, latency distribution, error rate, CPU, memory, allocation, and GC.

Without this information, two measurement results may not be comparable even if both report "requests/second" or "average latency".

## 2. Define Questions and Hypotheses Before Measuring

Before making a change, clearly state what needs improvement and why you predict the change will help. For example:

| Change type | Question to answer | Testable hypothesis |
|---|---|---|
| Java language construct | Does the new syntax reduce allocation or CPU work? | The new data representation reduces intermediate objects without changing semantics |
| Executor | Are tasks limited by worker threads, queues, or I/O wait time? | Virtual threads increase concurrency for blocking I/O workloads |
| Garbage collector | Does GC significantly impact latency or CPU? | Generational ZGC reduces GC overhead/pauses in workloads with many short-lived objects |

Do not assume that newer Java syntax is faster than older syntax, that virtual threads are always faster than a pool, or that ZGC is always better than G1. Each change affects a different part of the system and must be measured using appropriate metrics.

Set success criteria before running trials. For example: p99 latency decreases by at least 10% while throughput does not drop, error rate does not increase, and CPU/RSS stay within budget. Specific thresholds must come from the service's SLA and operational limits.

## 3. Choose the Right Measurement Level

A change may require multiple benchmark levels. Do not use a microbenchmark to directly conclude production performance if the change also depends on I/O, queues, network, or databases.

| Level | Goal | Appropriate tools/measurement approach |
|---|---|---|
| Microbenchmark | Measure a method, algorithm, parser, or collection operation | JMH |
| Component benchmark | Measure a component with an executor, serialization, cache, or mocked client | JMH with appropriate fixtures or a controlled integration harness |
| Load test | Measure the service under concurrent workload with queues and dependencies | Load generator, test environment, and application metrics |
| End-to-end test | Measure user latency across the entire system | Distributed tracing, service metrics, and a representative load test |

A microbenchmark answers narrow questions such as "does implementation A or B use less CPU for a single parse?". A load test answers system-level questions such as "with 500 concurrent requests, how do p99 latency and error rate change?". Both are useful, but they do not replace each other.

## 4. Record the Measurement Environment

Java performance depends heavily on the runtime and environment. Before each measurement run, record at least:

```bash
java -version
javac -version
java -XshowSettings:system -version
```

Information to save in the report:

| Category | Information to record |
|---|---|
| JDK | Vendor, full version, build/update, and architecture (x64/ARM64) |
| Compiler/runtime | `javac` version, `--release`, JVM mode, and JVM flags |
| Hardware | CPU model, core/logical CPU count, RAM, storage, and machine type |
| Container | CPU quota, memory limit, cpuset, throttling, and runtime/container version |
| Operating system | OS, kernel, power plan/governor if controllable |
| Application | Commit, build profile, dependency versions, feature flags |
| Workload | Dataset, request mix, concurrency, think time, payload size, and test duration |

In a container, the number of CPUs visible to the JVM can be affected by quota/cpuset. Do not record only the host's physical core count; record the actual CPU limit the process is allowed to use. CPU throttling can increase latency even when the host still has spare CPU.

Keep the same JDK and hardware when the goal is to compare code/executors/collectors. If you are evaluating a JDK upgrade, that is another independent variable; document it clearly and design a separate test matrix.

## 5. Build a Representative Workload

The workload must reflect real application behavior. An endpoint that only receives small payloads does not represent a service with large uploads, complex queries, and requests depending on remote APIs.

Describe the workload using repeatable properties:

- Proportion of each request or task type.
- Payload sizes and data distribution (small, medium, large).
- Number of concurrent requests and request sending rate.
- Cache hit/miss ratio.
- Success, error, timeout, and retry rates.
- I/O wait time, CPU work, and connection/lock hold duration.
- Input data and random seed if randomness is involved.

Use the same dataset or the same seed across A/B runs. If the data changes—for example, if the cache is warm in the second run but cold in the first—the results may reflect data differences rather than code differences.

For services with a database or upstream services, dependencies must also be controlled. Use the same database snapshot, indexes, connection pool, quota, and cache state; if that is not possible, document the differences and avoid comparing them directly as a fair A/B experiment.

### 5.1. Choose a Load Model: Closed-Loop or Open-Loop

- **Closed-loop**: clients send the next request after the previous request completes. This model is suitable for simulating a set of users with bounded concurrent requests, but when the service slows down, the request emission rate automatically drops accordingly.
- **Open-loop**: the load generator emits requests according to a predetermined arrival rate, independent of the completion time of previous requests. This model is useful when you need to test the system at a fixed arrival rate and observe queues/backlogs when the service cannot keep up.

If you only use closed-loop to test an overloaded service, the request rate can drop along with latency and hide queueing delay. This is a form of coordinated omission. For workloads with a fixed arrival rate, use a load generator that can record the scheduled time of each request and measure latency from that point, while also tracking dropped requests or requests not emitted on schedule. Ensure the load generator itself does not become the bottleneck.

## 6. Choose Metrics: Do Not Look Only at the Average

A baseline should include multiple metrics because throughput, latency, and resources can trade off against one another.

| Metric | Meaning | Question answered |
|---|---|---|
| Throughput | Number of requests/tasks completed per unit time | How much work does the system process? |
| p50 latency | Median completion time | What is the typical experience? |
| p95/p99 latency | Latency of slow requests | Does tail latency improve? |
| Error/timeout rate | Percentage of failed or timed-out requests | Does higher throughput reduce reliability? |
| CPU utilization/time | CPU consumed during the measurement interval | How much compute capacity is needed? |
| Heap/RSS | Java heap and process memory | Does it exceed container/machine limits? |
| Allocation rate | Bytes of objects allocated over time or per operation | Does the code create many intermediate objects? |
| GC pause/CPU | Pause duration and CPU spent on GC | How does GC affect latency and throughput? |
| Queue wait/depth | Wait time and number of queued tasks | Is the bottleneck at admission control or workers/resources? |
| Context switches/thread count | Scheduler activity and thread count | Are too many platform threads created or is there contention? |

Average latency can hide a small group of very slow requests. For services with SLAs, p95/p99 are usually more important than reporting only the mean. At the same time, look at throughput and error rate: a system can reduce latency simply by rejecting more requests.

## 7. Java Microbenchmarking with JMH

The JVM has a JIT compiler, class loading, profile collection, and many runtime optimizations. Measuring a method with a hand-written `System.nanoTime()` loop is easily skewed by dead-code elimination, constant folding, loop optimization, warm-up, and non-independent runs.

JMH (Java Microbenchmark Harness) is designed for microbenchmarking on the JVM. It supports warm-up, measurement iterations, forks, benchmark modes, and profilers. Do not use a simple `main` method with a loop as sole evidence for small differences between two implementations.

OpenJDK recommends initializing benchmarks in a standalone JMH project using the Maven archetype so the annotation/bytecode processor generates the benchmark harness properly and reduces distortion from project or IDE settings. It can be integrated into an existing project, but annotation processing and benchmark execution must be verified.

Example benchmarking two ways to check a string:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class StringCheckBenchmark {
    @Param({"java", "", "  ", "a longer input value"})
    public String input;

    private String normalized;

    @Setup
    public void setup() {
        normalized = input.trim();
    }

    @Benchmark
    public boolean trimThenCheck() {
        return !input.trim().isEmpty();
    }

    @Benchmark
    public boolean preNormalizedCheck() {
        return !normalized.isEmpty();
    }
}
```

JMH consumes the benchmark's return value to prevent the compiler from eliminating unobservable work. `@Param` helps test multiple inputs; `@Warmup`, `@Measurement`, and `@Fork` separate warm-up, measurement, and independent JVM processes.

Both methods in the example return the same result for an immutable `input`: the first method calls `trim()` on every operation, while the second uses the value trimmed once during setup. Thus, this benchmark measures a preprocessing and result-reuse strategy, not a pure syntax comparison. Only use preprocessing if the data lifecycle allows reusing that value; if the input changes, it must be recomputed. In real benchmarks, always verify equivalent outputs and side effects before comparing.

### 7.1. Choosing a Benchmark Mode

| Mode | What it measures | When to use |
|---|---|---|
| `Throughput` | Operations per unit time | Compare method processing capacity |
| `AverageTime` | Average time per operation | Measure average cost of an operation |
| `SampleTime` | Sample time of individual operations to see distribution | Observe percentiles in a microbenchmark |
| `SingleShotTime` | Time of a single benchmark execution | Measure a one-shot code path, paying attention to setup/JIT and fork |

Do not mix units when comparing. Clearly record the mode, output unit, fork count, warm-up, and measurement settings in the report. For service-wide tail latency, use a load test and a histogram with appropriate resolution; do not extrapolate production p99 from a single microbenchmark.

### 7.2. Measuring Allocation and Profilers

JMH can run the GC profiler to observe allocation:

```bash
java -jar target/benchmarks.jar StringCheckBenchmark -prof gc
```

The `gc` profiler can report allocation rate, bytes/op, and GC-related metrics. These figures help distinguish whether a method is faster due to reduced allocation or simply due to other JIT/runtime differences.

Do not enable a profiler for one run and compare it directly against a run without a profiler if the profiler alters overhead. Use the profiler to explain behavior, then rerun the primary measurement under identical conditions.

## 8. Controlling JIT Warm-Up and Stability

Java does not necessarily execute code the same way from the first invocation. The JVM may interpret bytecode first, collect profiles, and compile hot methods into native code later.

To reduce bias:

- Use a warm-up long enough for the code to reach a steady state appropriate for the workload.
- Use multiple independent forks to reduce accumulated profile/JIT effects across measurements.
- Do not treat JVM startup time as steady-state time if the goal is post-warm-up performance.
- If startup latency is a requirement, measure startup separately as an independent metric.
- Do not run benchmarks competing for CPU with builds, tests, or other workloads.
- Keep JVM configuration identical across variants, except for the variable being evaluated.

There is no single warm-up iteration count that fits every program. A CPU-only method may stabilize faster than a service involving class loading, cache warm-up, connection setup, and JIT compilation across many code paths.

## 9. Baseline Before Changing Java Language Constructs

When migrating from one Java coding style to a new construct, first ensure both versions have identical semantics:

- Same input/output and processing order.
- Same exception behavior and validation.
- Same null handling, mutability, and side effects.
- Same concurrency guarantees and thread safety.
- Same resource allocation or ownership if that is part of the requirements.

For example, when replacing an `instanceof` + cast chain with pattern matching, or replacing a data class with a record, inspect bytecode/JIT and measure the actual task. Records can make code clearer, but they do not automatically make algorithms faster. Pattern matching can reduce boilerplate, yet performance benefits depend on branch counts, profiles, and how the JVM optimizes them.

Comparison workflow:

1. Create a dedicated benchmark for the changed code snippet.
2. Provide representative inputs via `@Param` or fixtures.
3. Verify that both implementations return equivalent results.
4. Run JMH with the same JDK, flags, forks, warm-up, and measurement settings.
5. Measure throughput/average time and allocation if relevant.
6. If the code lies on the request path, confirm with an end-to-end load test.

Do not conclude a language construct is "faster" from a non-equivalent benchmark or from a single run's measurement.

## 10. Baseline Before Changing Executors

Changing an executor can alter thread count, queueing behavior, backpressure, scheduling, context propagation, and cancellation handling. Therefore, you must measure both performance and operational behavior.

### 10.1. Variables to Control

| Variable | What to record |
|---|---|
| Executor type | Fixed thread pool, work-stealing pool, virtual-thread-per-task executor, or current executor |
| Worker/thread count | Number of platform threads or virtual thread creation policy |
| Queue | Queue type, capacity, rejection policy, and queue depth |
| In-flight limit | Number of concurrent tasks/requests allowed to execute |
| Task mix | Ratio of CPU-bound vs. blocking I/O and duration of each |
| Downstream limits | DB connection pool, HTTP pool, quotas, and semaphores |
| Context | Trace ID, security context, `ThreadLocal`/`InheritableThreadLocal`, and logging context |
| Shutdown/cancellation | How tasks stop, timeouts, interrupts, and executor shutdown |

### 10.2. Comparing Platform Thread Pools and Virtual Threads

Virtual threads in Java 21 fit workloads with many blocking I/O tasks. `Executors.newVirtualThreadPerTaskExecutor()` creates a new virtual thread for each task; it is not a fixed-worker pool and does not bound concurrency on its own.

Executor example:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Response>> futures = requests.stream()
            .map(request -> executor.submit(() -> callBlockingService(request)))
            .toList();

    for (Future<Response> future : futures) {
        process(future.get());
    }
}
```

This example illustrates the thread-per-task model; production code needs an admission policy limiting accepted requests and explicit error/cancellation handling. Do not submit unbounded tasks just because virtual threads have lower overhead than platform threads.

When comparing against the old pool, keep the same allowed concurrency level and the same downstream limits. If the virtual-thread version sends ten times as many concurrent requests to the database, worse latency may be caused by database overload rather than proving virtual threads are slower.

### 10.3. Executor-Specific Metrics

Track:

- Tasks submitted, started, completed, and rejected.
- Queue depth and queue wait time.
- Task execution time and total I/O wait time.
- Number of platform threads, active/waiting virtual threads, and in-flight tasks.
- Semaphore wait time and permits currently in use.
- Downstream pool utilization, timeouts, and retries.
- CPU, memory, and context switching.

An executor with high throughput whose queue wait grows continuously may be accumulating a backlog. Look at both completion time and queue stability, not just submitted task counts.

## 11. Baseline Before Changing the Garbage Collector

The collector can impact pause times, CPU overhead, allocation headroom, footprint, and throughput. When comparing collectors, keep the workload and memory limits equivalent, and record the exact JVM flags.

Example configurations on Java 21:

```bash
# G1 GC
java -Xms4g -Xmx4g -XX:+UseG1GC -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags -jar application.jar

# Generational ZGC on Java 21
java -Xms4g -Xmx4g -XX:+UseZGC -XX:+ZGenerational -Xlog:gc*,safepoint:file=zgc-gc.log:time,uptime,level,tags -jar application.jar
```

In Java 21, `-XX:+ZGenerational` enables generational mode for ZGC. Do not confuse this with newer JDKs where the default state of Generational ZGC may have changed. Verify flags on the exact JDK being benchmarked.

The `4g` heap in the example only illustrates keeping `Xms`/`Xmx` identical; it is not a configuration suitable for every collector or workload. Ensure the container has enough off-heap memory for metaspace, thread stacks, direct buffers, native libraries, and JVM overhead.

### 11.1. GC Metrics to Collect

| Metric | Meaning |
|---|---|
| Pause duration distribution | Application pause levels and tail pauses |
| GC CPU time | CPU consumed by the collector |
| Allocation rate | Rate of object creation |
| Live set/heap after GC | Amount of live objects remaining after collection |
| Heap occupancy/headroom | Remaining space available for allocation while GC runs |
| Promotion/old-generation growth | Trend of long-lived objects and old-generation pressure |
| Allocation stall | Situations where allocation must wait for GC to free enough capacity |
| Process RSS/native memory | Overall footprint beyond the Java heap |

Do not compare only max pause or average pause. A collector with shorter pauses that uses more CPU or pushes RSS past the container limit may not be suitable. For latency-sensitive services, examine p95/p99 request latency alongside GC pauses.

### 11.2. Using JFR to Supplement GC Logs

You can record JFR during a measurement interval:

```bash
jcmd <pid> JFR.start name=performance settings=profile duration=5m filename=performance.jfr
jfr summary performance.jfr
```

JFR helps inspect allocation, GC, CPU sampling, thread scheduling, and runtime events. Use GC logs to track collector cycles and JFR to correlate GC events with application activity. Ensure recording configurations are equivalent across compared runs.

## 12. Designing a Fair A/B Measurement Run

A measurement workflow can proceed as follows:

1. **Lock down variants A and B**: record commit, configuration, and the exact single group of changes to evaluate.
2. **Hold the environment constant**: same machine, CPU quota, memory limit, JDK build, dataset, and dependency state.
3. **Warm up**: run until JIT, caches, and connections reach a state appropriate for the measurement goal.
4. **Measure multiple independent runs**: run multiple forks or multiple load test runs; do not draw conclusions from a single run.
5. **Alternate test order**: if possible, interleave A/B or randomize the order to avoid thermal effects, background load, and time drift.
6. **Collect metrics concurrently**: latency histogram, throughput, error rate, CPU, RSS, allocation, GC, queues, and downstreams.
7. **Validate run integrity**: was the workload identical, were there abnormal timeouts/retries, and were caches in the same state?
8. **Compute the magnitude of change**: compare the median across runs and the result distribution; inspect variance rather than picking only the best number.
9. **Rerun if noise is high**: investigate causes such as CPU throttling, background jobs, GC warm-up, or slow dependencies.
10. **Save artifacts**: command lines, logs, JFR, JMH reports, dataset versions, and commits.

Example calculation for percentage throughput improvement:

\[
\text{Improvement}(\%) = \frac{T_B - T_A}{T_A} \times 100
\]

For latency, lower is better, so you can calculate:

\[
\text{Latency reduction}(\%) = \frac{L_A - L_B}{L_A} \times 100
\]

Do not compare A's throughput with B's p99 latency, or compare runs with different concurrency levels without explanation. Place metrics in a table with identical units and workloads.

## 13. Sample Baseline Table

| Property | Baseline A | Candidate B |
|---|---:|---:|
| Commit/configuration | `abc123` | `def456` |
| JDK | Java 21.x vendor/build | Same build |
| Executor | Fixed pool, 32 workers | Virtual thread per task + same in-flight limit |
| Collector | G1 | G1 (kept unchanged to isolate executor change) |
| Heap | `-Xms4g -Xmx4g` | Same heap limit |
| Request concurrency | 200 | 200 |
| Throughput | 1,000 req/s | 1,120 req/s |
| p50 latency | 45 ms | 42 ms |
| p95 latency | 110 ms | 98 ms |
| p99 latency | 240 ms | 205 ms |
| Error/timeout rate | 0.10% | 0.08% |
| CPU average | 68% | 74% |
| Process RSS | 5.2 GB | 5.8 GB |
| GC CPU | 7% | 9% |

The numbers in the table are illustrative data to demonstrate how to record a baseline, not actual Java 21 benchmark results or performance recommendations. In a real report, replace them with measured figures and state duration, run count, variance, and environment.

Candidate B in the example only changes the executor; the collector is kept constant to isolate the effect. If you want to evaluate Generational ZGC, run a separate A/B test keeping the executor constant and changing the collector. Candidate B increases throughput and reduces latency, yet consumes more CPU/RSS. Deployment decisions must consider resource budgets and SLAs, not merely pick the column with more favorable numbers.

## 14. Common Mistakes That Invalidate a Baseline

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Running the benchmark only once | Skewed by JIT, OS scheduling, and background load | Use warm-up, multiple forks, and multiple measurement runs |
| Measuring a method with a simple `nanoTime()` loop | Can be distorted by dead-code elimination, constant folding, or loop optimization | Use JMH for microbenchmarks |
| Comparing two implementations with different semantics | Measures two different pieces of work | Verify outputs, exceptions, and side effects before measuring |
| Reporting only average latency | Hides tail latency | Report p50/p95/p99 and histograms |
| Increasing concurrency in one variant | Changes the workload | Keep the same arrival rate/in-flight limit or explicitly declare a different goal |
| Changing executor and collector at the same time | Cannot tell which variable caused the change | Change one factor at a time, then measure interactions if needed |
| Running A and B on two different machines | Hardware, quotas, and noise differ | Use the same machine or tightly control the environment |
| Ignoring error rate and retries | Throughput may appear artificially higher due to wrong handling or retries | Measure errors, timeouts, and successfully completed requests |
| Comparing GC only by max pause | Does not reflect CPU, allocation, and footprint | Combine GC logs, JFR, and application latency |
| Using virtual threads without downstream limits | Overloads databases/APIs | Keep the same concurrency cap, use semaphores/backpressure |
| Simply increasing heap to make GC look better | May exceed memory limits or hide a memory leak | Stay within memory budget and monitor RSS/live set |

## 15. Checklist Before Accepting a Performance Change

Before concluding a change is beneficial, confirm:

1. Baseline and candidate ran with the same workload, data, and environment.
2. JDK vendor/build and JVM arguments are recorded.
3. Code semantics did not change unintentionally.
4. Warm-up, multiple forks/runs, and sufficiently stable measurement duration were used.
5. Throughput, p50/p95/p99, and error rate are evaluated together.
6. CPU, heap, RSS, allocation, and GC overhead are within budget.
7. Executor queues, in-flight limits, and downstream capacity are controlled.
8. For collectors, GC logs/JFR and application latency are cross-checked.
9. Results are stable; improvement exceeds measurement noise.
10. Sufficient artifacts exist for others to reproduce and verify the results.

## 16. Official References

- [OpenJDK JMH](https://github.com/openjdk/jmh): standard framework for JVM microbenchmarks, annotations, and profilers.
- [JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples): examples of dead-code elimination, constant folding, state, forks, warm-up, and benchmark design.
- [Java SE 21 — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle and task management.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread model in Java 21 and usage guidelines.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): design of Generational ZGC introduced in Java 21.
- [Java 21 Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/): collector configuration, logging, and evaluation.
- [Java 21 `jcmd` documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): recording JFR and collecting runtime information.

A reliable baseline helps separate the true impact of a change from noise caused by JIT, workload, hardware, or JVM configuration. Define your hypothesis and metrics first, use JMH for microbenchmarks when the question is at the method level, use load/end-to-end tests when the question is at the service level, and keep conditions identical when comparing code, executors, or collectors. Accept a change only when results are repeatable and meet the target improvement without exceeding latency, error rate, CPU, or memory budgets.
