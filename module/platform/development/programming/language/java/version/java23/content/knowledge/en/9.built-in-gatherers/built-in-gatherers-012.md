# Measuring Memory and Performance on Realistic Data

When introducing a Gatherer into a Stream pipeline, two cost categories must be measured: **processing time** and **memory allocated or retained by the pipeline**. One transformation may run faster while creating more temporary objects; conversely, reducing allocations may increase CPU time. Therefore, measure on the same workload and interpret metrics according to their true meaning.

The `Gatherers` class, `Gatherer` interface, and `Stream.gather(...)` are stable APIs as of **JDK 24** under JEP 485. This article uses JDK 24 and later and the Java SE 26 documentation. Gatherers in JDK 23 were preview; do not use legacy preview flags when benchmarking on modern JDKs.

## 1. Define Exactly What Needs to Be Measured

Before writing a benchmark, describe the workload with testable questions:

- How many elements does the source have: a few hundred, a few thousand, millions, or a long continuous stream?
- Are the elements primitives, small objects, or objects containing many fields and references?
- What is the data distribution: uniform, heavily skewed, containing duplicates, missing elements, or variable-sized items?
- Which Gatherer does the pipeline use: `windowFixed`, `windowSliding`, `fold`, `scan`, or `mapConcurrent`?
- Are results processed immediately downstream or collected into a `List`?
- Does the application run sequentially, handle many concurrent requests, or perform many waiting I/O tasks?
- Is the goal to reduce single-run latency, increase requests per second, lower allocation, or reduce retained heap?

Separate three kinds of workloads:

| Workload Kind | Scope Measured | Example |
|---|---|---|
| Microbenchmark | CPU and allocation cost of a small transformation segment | Batching loop vs. `windowFixed` |
| Pipeline benchmark | Entire Stream chain, including steps before and after Gatherer | `filter → gather(windowSliding) → map → sum` |
| End-to-end/load test | Application behavior with requests, I/O, concurrency, and real data | A batch job or transaction-processing API |

A microbenchmark helps uncover small differences between implementations. It does not replace a load test when the bottleneck lies in the database, network, locks, external service limits, or pressure from many concurrent requests.

## 2. Design a Fair Comparison

When comparing a Gatherer against a loop or an existing pipeline, both branches must perform the same work and produce equivalent results.

For example, if you need to split transactions into batches and sum each batch, compare:

- A loop splitting data into chunks and summing the elements in each chunk.
- `windowFixed(size)`, followed by summing the elements in each window.

If one branch collects all windows with `toList()` while the other processes each batch immediately, the benchmark is also measuring differences in result storage. That may be valid if it matches the application, but it must be stated explicitly in the measurement goal.

Important principles:

1. Use the same dataset, the same element order, the same window size, and the same output logic.
2. Create or load data during benchmark setup if you want to measure only the transformation. If the real application must read files or parse JSON, create an additional end-to-end benchmark to measure that portion.
3. Do not let the JVM eliminate computations because results go unused. Return the result from the benchmark method or pass it into JMH's `Blackhole`.
4. Perform warm-up so the JIT compiles the code before the measurement phase.
5. Use multiple measurement iterations and multiple forks to reduce variance from JVM state, JIT compilation, and prior runs.
6. Keep JDK, JVM arguments, heap, garbage collector, OS, and hardware consistent across comparisons.

Do not write ad-hoc `System.nanoTime()` loops to measure very short code segments. Timer noise, JIT effects, dead-code elimination, and loop unrolling can skew results. JMH is designed to handle these issues.

## 3. Using JMH to Measure Time and Allocation

**Java Microbenchmark Harness (JMH)** is the benchmarking tool for the JVM. The OpenJDK project recommends creating a standalone benchmark project using the Maven archetype, building an executable JAR, and running from the command line. Running benchmarks directly inside an IDE often makes the environment harder to control.

### Example: Loop vs. `windowFixed` and `scan`

The following example creates a deterministic dataset in `@Setup`, outside the measured region. Two benchmark pairs perform the same computation:

- `loopBatchSum` and `gatherWindowFixedBatchSum`: split data into batches and compute the sum.
- `loopPrefixTotal` and `gatherScanPrefixTotal`: compute the sum of all running totals.

~~~java
package benchmark;

import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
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
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class GathererBenchmark {

    @Param({"1000", "100000"})
    public int elementCount;

    @Param({"32", "128"})
    public int windowSize;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, elementCount)
                .boxed()
                .toList();
    }

    @Benchmark
    public long loopBatchSum() {
        long total = 0;

        for (int from = 0; from < values.size(); from += windowSize) {
            int end = Math.min(from + windowSize, values.size());
            long batchSum = 0;

            for (int i = from; i < end; i++) {
                batchSum += values.get(i);
            }

            total += batchSum;
        }

        return total;
    }

    @Benchmark
    public long gatherWindowFixedBatchSum() {
        return values.stream()
                .gather(Gatherers.windowFixed(windowSize))
                .mapToLong(batch -> batch.stream()
                        .mapToLong(Integer::longValue)
                        .sum())
                .sum();
    }

    @Benchmark
    public long loopPrefixTotal() {
        long running = 0;
        long total = 0;

        for (int value : values) {
            running += value;
            total += running;
        }

        return total;
    }

    @Benchmark
    public long gatherScanPrefixTotal() {
        return values.stream()
                .gather(Gatherers.scan(
                        () -> 0L,
                        (running, value) -> running + value
                ))
                .mapToLong(Long::longValue)
                .sum();
    }
}
~~~

`@Param` lets you run the same benchmark across multiple source sizes and window sizes. `@Setup(Level.Trial)` prepares data once per trial, so list creation time is excluded from the measured region of the benchmark methods. The methods return their results so JMH observes the computation.

Increasing integer data here merely provides a reproducible baseline. When applying this to your application, replace this data with records or objects close to real data, keeping distributions and sizes identical across branches. You can add cases with skewed data, many duplicates, large payloads, or variable-sized sources.

### Building and Running the Benchmark

Create a benchmark project following the JMH guide, add the benchmark class and the application dependencies to be measured. After building an executable JAR, run:

~~~shell
mvn clean verify
java -jar target/benchmarks.jar GathererBenchmark
~~~

To additionally measure allocation cost and GC activity:

~~~shell
java -jar target/benchmarks.jar GathererBenchmark -prof gc
~~~

You can save results for comparison across runs:

~~~shell
java -jar target/benchmarks.jar GathererBenchmark -prof gc -rf json -rff gatherer-results.json
~~~

The warm-up, measurement, and fork counts in the example are starting points, not optimal configurations for every workload. If a transformation takes a long time or fluctuates heavily, adjust iteration duration and fork count to stabilize results.

## 4. Reading JMH Metrics

Choose the benchmark mode based on your question:

| Mode | Primary Metric | When to Use |
|---|---|---|
| `AverageTime` | Average time per operation | Comparing processing time of a batch or a pipeline |
| `Throughput` | Operations per unit of time | Measuring capacity to handle many batches/requests |
| `SampleTime` | Distribution of sampled operation times | Observing variance and percentiles in the benchmark |

When using `-prof gc`, metrics commonly observed include:

| Metric | Meaning | How to Interpret |
|---|---|---|
| `gc.alloc.rate.norm` | Normalized allocation per operation, typically in B/op | Useful for comparing bytes/objects created for the same work |
| `gc.alloc.rate` | Allocation rate over time, typically in MB/s | Reflects total allocation pressure; can increase when throughput increases |
| `gc.count` | Number of GC cycles during measurement | View alongside total work and run duration |
| `gc.time` | Total GC time during measurement | Helps identify time spent in garbage collection |

For example, if a Gatherer's `gc.alloc.rate.norm` is lower while its `gc.alloc.rate` is higher, its throughput may also be higher. Therefore, do not read allocation rate per second in isolation from completed operations.

`gc.alloc.rate.norm` measures allocation, **not live heap retained after GC**. One pipeline may create many temporary objects that are freed quickly; another pipeline may allocate less while retaining a large collection for a long time. These two situations require different measurements.

## 5. Observing Allocation and GC with JFR

**Java Flight Recorder (JFR)** is built into the JDK to collect JVM and application events over time. You can use JDK Mission Control (JMC) to analyze recordings and inspect CPU, allocation, garbage collection, thread, lock, and I/O regions.

While the application is running, use `jcmd` to start a recording with the profiling configuration for a bounded duration:

~~~shell
jcmd <pid> JFR.start name=GathererProfile settings=profile duration=60s filename=gatherer-profile.jfr
~~~

Replace `<pid>` with the process ID of the target JVM. Once the recording finishes, open `gatherer-profile.jfr` in JMC.

In JMC, focus on:

- **Allocation:** which classes are allocated most, which stack traces create them, and which threads allocate them.
- **Garbage Collections:** GC frequency, pause times, collection types, and heap changes.
- **CPU Usage / Method Profiling:** which methods consume the most CPU; confirm whether cost lies in the Gatherer or downstream.
- **Threads and Locks:** whether threads are blocked or waiting on locks in mappers, callbacks, or subsequent processing steps.
- **I/O:** whether wait time on files, sockets, or external services overshadows Gatherer cost.

JFR may use sampled allocation events to estimate allocation pressure. Read them as weighted profiling data rather than treating each sample as an exact count of every object created.

The `default` configuration suits continuous recording with low event volume and overhead. The `profile` configuration collects more data and suits short profiling intervals when hunting bottlenecks. When comparing two versions, use the same recording configuration and observation duration.

## 6. Monitoring GC with Unified Logging

When you need to know the timing and duration of GC events during an application run, enable Unified JVM Logging:

~~~shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

The `gc.log` file contains GC events with timestamps and related details. When comparing two processing approaches, use the same heap size, collector, JVM flags, and workload.

Read the log to look for:

- Frequency of young/old/full collections.
- Pause times and prolonged GC phases.
- Heap before and after collection.
- Signs of continuously growing heap or frequent large collections.

Unified Logging with `-Xlog:gc*` is the current mechanism. Legacy GC logging flags such as `-XX:+PrintGCDetails` and `-XX:+PrintGC` should not be used in new guides.

The GC log shows collection pressure and time. It does not by itself reveal which objects hold references preventing the heap from shrinking; JFR or a heap dump is needed for deeper investigation.

## 7. Distinguishing Allocation from Retained Heap

These two concepts answer two different questions:

- **Allocation:** how many objects and bytes does the application create over a period of time or per operation?
- **Retained heap:** after unreferenced objects can be collected, which objects remain alive and why?

JMH `-prof gc` is suitable for comparing allocation across implementations. JFR helps locate allocation stack traces and heap trends. When you need to find live objects or suspect a reference leak, you can take a heap dump and analyze the object graph in an HPROF-capable tool.

Example of taking a heap dump from a running JVM:

~~~shell
jcmd <pid> GC.heap_dump filename=gatherer-heap.hprof
~~~

This command has high impact and by default triggers a full GC before dumping. It should be run in staging or a controlled maintenance window, especially when the heap is large. During analysis, inspect the dominator tree, retained size, and paths to GC roots to determine which collection or object is holding data longer than expected.

Do not use heap dumps as a routine timing step. It is a tool for investigating memory state at a point in time and can cause significant pauses.

## 8. Specific Points to Measure for Each Gatherer

### `windowFixed`

`windowFixed(size)` creates groups in encounter order; the final window may be smaller than the requested size. Each returned window is an unmodifiable list.

The API explicitly states that windows may be allocated contiguously and eagerly for performance optimization. Consequently, an overly large window can increase memory usage during evaluation. Measure multiple `size` values as well as sources shorter than the window size.

If downstream processes each batch immediately, measure the pipeline ending at the batch-processing step. If the application stores all windows with `toList()`, separately measure the retained output volume.

### `windowSliding`

`windowSliding(size)` creates overlapping windows; each new window drops the oldest element and adds the next element. For sources shorter than the window size, only one window containing all elements is produced. Window lists are also unmodifiable.

The number of emitted windows can grow nearly linearly with the number of input elements when the window size is small compared to the source. If downstream collects every window, total references in the result can be significantly larger than the size of a single active window. Do not assume lists share backing storage or have a specific implementation type.

When benchmarking, test representative window sizes and evaluate both immediate window processing and collecting all results.

### `fold`

`fold(initial, folder)` accumulates in order and emits at most one result upon normal completion. The supplier creates a fresh initial state for each evaluation. For an empty source, the initial value is the result of the fold.

If using a mutable accumulator such as `StringBuilder`, use that object only within the scope of the current execution. Measure both result size and the cost of the folder function. For large string concatenations, compare a mutable accumulator with immutable string construction to observe allocation costs.

`fold` is intended for ordered accumulation or cases where a combiner cannot be provided. Do not treat it as a parallel reduction equivalent to `Stream.reduce`.

### `scan`

`scan(initial, scanner)` emits the accumulated value after each input element; the initial value serves only as a seed and is not emitted as a separate result on its own. For an empty source, no prefixes are emitted.

If downstream collects all prefixes into `toList()`, the result grows with the number of elements. When the accumulator is a large object or each step creates a new structure, allocation can grow substantially. Measure both sequential consumption and retaining all prefixes if your real application uses both patterns.

### `mapConcurrent`

`mapConcurrent(maxConcurrency, mapper)` executes the mapper concurrently using virtual threads with the configured concurrency limit and preserves encounter order in the output.

When measuring, separate two scenarios:

- **CPU-bound mapper:** measure actual CPU work; higher concurrency does not necessarily increase throughput if the CPU is already busy.
- **I/O-bound mapper:** use a test service or representative load profile with latency, errors, and connection limits close to the real environment. Measure end-to-end, including wait time, completed requests, timeouts, and target service load.

Do not use a fixed `Thread.sleep` as a stand-in for every real service. If simulation is needed, state clearly that it is a synthetic workload and test multiple latency levels, variance, and error rates. Increasing `maxConcurrency` can increase in-flight requests, memory pressure, connections, and load on downstream services.

## 9. A Workflow for Measuring on Realistic Data

You can follow this sequence so results are reproducible:

1. **Select representative data:** take a sanitized sample with sensitive data masked or generate synthetic data with the same distribution, size, and edge-case ratio. Record element count, payload size, and distribution characteristics.
2. **Lock down behavior:** verify that implementations produce the same results, the same encounter order, and the same handling of empty sources, final windows, or mapper errors.
3. **Run microbenchmarks:** use JMH to compare implementations of the specific step being optimized. Keep data outside the timed region if not measuring data loading.
4. **Measure allocation:** run with `-prof gc`; record B/op, allocation rate, GC count, and GC time.
5. **Measure the full pipeline:** include upstream/downstream steps that the application actually uses, including how results are consumed or stored.
6. **Profile with JFR:** run a representative workload long enough to observe CPU, allocation, GC, threads, locks, and I/O.
7. **Load test:** run many concurrent requests or batches in a deployment-like environment to check throughput, latency distribution, timeouts, queueing, and pressure on dependent services.
8. **Repeat and record the environment:** record JDK build, JVM flags, heap, collector, CPU, OS, dataset, window size, concurrency, and profiler configuration.

A result log table should preserve both configuration and measurements:

| Field | Value to Record |
|---|---|
| Implementation | Loop / Stream / Gatherer |
| JDK and JVM flags | Build version, heap, GC, relevant flags |
| Dataset | Element count, distribution, payload size |
| Gatherer | Type and parameters such as window size or maxConcurrency |
| Benchmark mode | AverageTime, Throughput, or SampleTime |
| Time | Score and error/confidence interval from JMH |
| Allocation | B/op, MB/s |
| GC | Count, time, pause |
| End-to-end | Throughput, latency distribution, error/timeout rate |
| Notes | Environment, profiler, anomalous conditions |

Do not fill in hypothetical measurements in reports. Only conclude that an implementation is faster or more memory-efficient after results are repeated under identical conditions and the difference is substantially larger than measurement variance.

## 10. Common Mistakes That Skew Results

- **Measuring once and concluding:** JVM results are affected by JIT, GC, CPU frequency, and background tasks. Use warm-up, forks, and multiple iterations.
- **Unintentionally preparing data inside the benchmark:** generating data inside the measured region can cause the benchmark to mostly measure data generation. Use `@Setup` if the goal is measuring the transformation.
- **Not observing results:** JIT may eliminate computations that produce no observable side effect. Return results or use `Blackhole`.
- **Comparing different semantics:** one branch creates all windows while the other only sums; one branch keeps output while the other discards output. Make the work equivalent.
- **Looking only at time:** a faster pipeline may create more objects and increase GC. Read time, allocation, and GC together.
- **Confusing allocation with retained heap:** B/op is not retained heap. Use a heap dump when looking for long-lived objects.
- **Confusing mapper throughput with application throughput:** `mapConcurrent` can push load onto dependent services. Measure the entire path and error rate.
- **Using overly small or overly clean data:** a dataset of a few dozen elements does not represent large batches, real payloads, or skewed data.
- **Enabling heavy profiling during timing comparisons:** profilers add overhead. Measure the baseline without a profiler, then profile separately to find root causes.
- **Running in an IDE or on a machine with uncontrolled load:** noisy environments make results hard to reproduce. Prefer a JMH executable JAR and a stable benchmark machine.

## 11. Pre-Conclusion Checklist

- [ ] Using the stable Gatherer API from JDK 24 or later, without enabling preview.
- [ ] Described data size, distribution, and shape.
- [ ] Implementations perform the same work and produce equivalent results.
- [ ] Data is prepared outside the timed region if not measuring data loading.
- [ ] JMH has appropriate warm-up, measurement iterations, and multiple forks.
- [ ] Benchmark results are observed to avoid dead-code elimination.
- [ ] Recorded time, allocation, and GC metrics together.
- [ ] Distinguished allocation rate from retained heap.
- [ ] Checked JFR when searching for CPU/allocation/GC/thread bottlenecks.
- [ ] Checked load tests when mappers call external services or workloads run concurrently.
- [ ] Saved JDK, JVM flags, heap, GC, hardware, and dataset alongside results.

## References

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://openjdk.org/projects/code-tools/jmh/)
- [JMH Repository and Usage Guide](https://github.com/openjdk/jmh)
- [JMH Sample 35 — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java)
- [Diagnostic Tools — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [The jcmd Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [The java Command and Unified Logging — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Troubleshoot Memory Leaks — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
