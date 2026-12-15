# Measuring Allocation and Latency Before Concluding mapMulti Is Faster Than flatMap

`Stream.mapMulti` and `flatMap` can both transform a source element into zero, one, or many output elements. `mapMulti` often lets you write data expansion using loops and a Consumer directly; `flatMap` expresses the transformation using a nested Stream. Different syntax alone is not enough to conclude which one is faster or allocates less.

For a meaningful comparison, measure with a representative workload, keep the semantics of both pipelines equivalent, and observe both latency and allocation rate. For microbenchmarks on the JVM, `JMH (Java Microbenchmark Harness)` is far more suitable than rolling your own measurements with `System.nanoTime()`.

## 1. Why Can You Not Conclude from API Shape Alone?

`flatMap` typically creates a nested Stream per source element. `mapMulti` receives a Consumer to emit results directly inside the mapper. This can change object-creation overhead and how the pipeline is executed.

However, actual performance also depends on:

- The number of source elements.
- The number of output elements per source element (fan-out).
- The logic generating each output element.
- Data types: object Stream versus primitive Stream.
- Downstream intermediate and terminal operations.
- The JDK, JVM, garbage collector, hardware, and input data.
- JIT compiler optimizations after warmup.

A pipeline that merely constructs a Stream without a terminal operation has not performed most of the data processing work. Therefore, the benchmark must consume results with a real terminal operation such as `sum()`, `toArray()`, or `toList()`.

## 2. Use JMH Instead of Hand-Written nanoTime Measurements

Timing with a `System.nanoTime()` loop is easily skewed by factors such as:

- An un-warmed JVM where the JIT has not yet optimized code.
- Dead-code elimination if results are unused.
- Uneven garbage collection pauses.
- Data generation or setup cost mixed into the measured region.
- Fluctuating CPU frequency, background processes, and system load.
- A single run not representing steady-state performance.

JMH provides benchmark mechanics with warmup, measurement iterations, JVM forks, and result consumption to reduce common measurement biases.

You can create a benchmark project from the JMH Maven archetype or an equivalent Maven/Gradle setup. With Maven, you need the core library and annotation processor:

```xml
<dependencies>
    <dependency>
        <groupId>org.openjdk.jmh</groupId>
        <artifactId>jmh-core</artifactId>
        <version>${jmh.version}</version>
    </dependency>
    <dependency>
        <groupId>org.openjdk.jmh</groupId>
        <artifactId>jmh-generator-annprocess</artifactId>
        <version>${jmh.version}</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
```

Declare the `jmh.version` property with a stable JMH version compatible with your project's JDK and build system. Packaging configuration must produce an executable benchmark JAR with entry point `org.openjdk.jmh.Main`; a project generated from the JMH archetype already has this set up.

## 3. Principles for Keeping Two Measurements Equivalent

Before measuring, verify that both pipelines perform the exact same work:

| Factor | Requirement when comparing |
|---|---|
| Source | Same data, same order, and same element count |
| Fan-out | Each source element emits the same number of outputs |
| Values | Both produce the exact same set of values |
| Ordering | Same encounter-order requirement |
| Error handling | Same policy on invalid input |
| Terminal operation | Same consumption operation and result type |
| Execution mode | Both sequential or both parallel |
| Environment | Same JDK, JVM flags, heap, and machine |

Do not compare sequential `mapMulti` against parallel `flatMap`, or a pipeline returning primitives against one that boxes into wrappers. Changing multiple factors at once prevents telling which API caused the difference.

Also measure the exact API variant used in your application. `Stream<T>.mapMulti` and `Stream<T>.flatMap` form the comparison pair for reference Streams; `IntStream.mapMulti` and `IntStream.flatMap` form a separate pair for primitive Streams.

## 4. Reference Stream Benchmark: mapMulti vs. flatMap

The example below uses the same `List<Integer>` source. For each number, both pipelines emit values from `value` to `value + fanOut - 1`, then compute the sum as a `long`.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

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
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class MapMultiVsFlatMapBenchmark {

    @Param({"0", "1", "4", "16"})
    public int fanOut;

    private List<Integer> source;

    @Setup
    public void setup() {
        source = IntStream.range(0, 10_000)
            .boxed()
            .toList();
    }

    @Benchmark
    public long flatMapReference() {
        return source.stream()
            .flatMap(value ->
                IntStream.range(0, fanOut)
                    .mapToObj(offset -> value + offset)
            )
            .mapToLong(Integer::longValue)
            .sum();
    }

    @Benchmark
    public long mapMultiReference() {
        return source.stream()
            .<Integer>mapMulti((value, emit) -> {
                for (int offset = 0; offset < fanOut; offset++) {
                    emit.accept(value + offset);
                }
            })
            .mapToLong(Integer::longValue)
            .sum();
    }
}
```

Key points:

- `@Setup` prepares data outside the measured part of each benchmark invocation.
- `@Param` runs the same benchmark across different fan-out values.
- `@Warmup` gives the JVM time to warm up and optimize code.
- `@Measurement` specifies measurement iterations.
- `@Fork(3)` runs separate JVM forks to reduce state bias from a single process.
- Both methods return a `long` sum so results are consumed.
- Both pipelines end with `mapToLong(...).sum()`.

In this reference Stream pair, both produce `Integer` outputs. The addition `value + offset` creates an `int` that is boxed when emitted via `Consumer<Integer>` or when creating elements of the nested Stream. That boxing is part of the workload being measured and must not be ignored when interpreting results.

## 5. Benchmarking Primitive Streams Separately

If the application performs numeric arithmetic, also measure the primitive Stream pair. The example below converts the same wrapper source to `IntStream` and compares `flatMap` and `mapMulti` on `int`:

```java
@Benchmark
public long flatMapPrimitive() {
    return source.stream()
        .mapToInt(Integer::intValue)
        .flatMap(value ->
            IntStream.range(0, fanOut)
                .map(offset -> value + offset)
        )
        .asLongStream()
        .sum();
}

@Benchmark
public long mapMultiPrimitive() {
    return source.stream()
        .mapToInt(Integer::intValue)
        .mapMulti((value, emit) -> {
            for (int offset = 0; offset < fanOut; offset++) {
                emit.accept(value + offset);
            }
        })
        .asLongStream()
        .sum();
}
```

Place these two methods inside the same benchmark class from the previous section. They use the same data, the same wrapper-to-primitive conversion, and the same terminal operation `asLongStream().sum()`.

In this pair, output elements are `int` and processed in `IntStream`. There is no output boxing to `Integer` in the pipeline's element contract. The `mapToInt(Integer::intValue)` step still unboxes source data because the initial source is `List<Integer>`.

Do not merge reference and primitive results into a single blanket conclusion. They are two different workloads and can exhibit different trade-offs.

## 6. Measuring Allocation with the JMH GC Profiler

To observe allocation rate, run the benchmark with the `gc` profiler:

```bash
java -jar target/benchmarks.jar MapMultiVsFlatMapBenchmark -prof gc
```

The JMH GC profiler provides useful metrics, including:

| Metric | Meaning |
|---|---|
| `gc.alloc.rate.norm` | Normalized allocation per benchmark operation, typically displayed as bytes/op |
| `gc.alloc.rate` | Allocation rate over time, typically MB/sec |
| `gc.count` | Observed number of garbage collections |
| `gc.time` | Total garbage collection time recorded by the profiler |

When comparing allocation between two methods, `gc.alloc.rate.norm` is usually more informative than `gc.alloc.rate` because it shows bytes per operation. Allocation rate per second also depends on how many operations per second the benchmark completes.

Measured allocation covers the entire pipeline and terminal operation in the benchmark. It does not automatically break down how many bytes came from nested Streams, wrappers, buffers, or other logic. To pinpoint exact allocation sources, deeper profiling is needed using tools such as Java Flight Recorder or an allocation profiler.

## 7. Varying Fan-Out to Find the Right Workload Region

Fan-out is the number of output elements produced by one source element. It is a key variable when comparing the two APIs.

Parameter example:

```java
@Param({"0", "1", "4", "16"})
public int fanOut;
```

You can expand the sweep range to match real workloads, such as:

- `0`: mapper emits no results.
- `1`: each source element produces exactly one element.
- `4`: expansion into small groups.
- `16`: expansion into larger groups.

Do not pick parameters just to favor one API. Draw fan-out values from realistic data or meaningful edge cases in the application.

As fan-out grows, the total number of downstream elements increases as well. Observe both latency and bytes/op to understand whether cost comes from nested Stream creation, boxing, buffers, Consumer handling, or terminal operations.

If the application has an uneven fan-out distribution, build a dataset with a similar distribution rather than using only a single fixed fan-out for every element.

## 8. Running Benchmarks and Reading Results

After packaging the executable JAR, you can run all benchmarks in the class:

```bash
java -jar target/benchmarks.jar MapMultiVsFlatMapBenchmark -prof gc
```

Or run a specific pair of methods:

```bash
java -jar target/benchmarks.jar ".*(flatMapReference|mapMultiReference).*" -prof gc
```

If you need to specify fan-out values:

```bash
java -jar target/benchmarks.jar MapMultiVsFlatMapBenchmark -p fanOut=0,1,4,16 -prof gc
```

JMH prints timing results in the configured unit, such as `us/op`, along with profiler metrics if `-prof gc` is enabled.

When reading the result table:

1. Compare the two methods within the same pair and at the same fan-out value.
2. Check variance across forks and stability across iterations.
3. Read the average time along with the error/dispersion reported by JMH.
4. Compare `gc.alloc.rate.norm` in bytes/op.
5. Check GC counts and GC time to understand memory pressure.
6. Repeat on the workload and JDK that the application actually uses.

Do not look at only a single lowest number. If the difference is smaller than the variance across runs, the data is not strong enough to draw a conclusion.

## 9. Mistakes That Invalidate Benchmarks

**No terminal operation.** Streams are lazy; merely building a pipeline does not measure full element processing. Consume results as the real application does.

**No warmup.** Measuring the very first runs may reflect the interpreter or code not yet optimized by JIT. Use warmup iterations and multiple forks.

**Measuring only once.** A single run can be skewed by GC, background processes, or CPU state. Use multiple measurement iterations and forks.

**Unused results.** The JIT may eliminate work that does not affect observable output. Return the benchmark result or use `Blackhole` when needed.

**Putting setup inside the measured region.** Creating lists or reading files inside the benchmark method when that is not the workload under test distorts the comparison. Prepare fixed data in `@Setup`.

**Non-equivalent pipelines.** Different fan-out, output types, ordering, or terminal operations prevent an isolated comparison between the two APIs.

**Measuring time while ignoring allocation.** Two pipelines may have similar latency yet very different GC pressure. Use `-prof gc` when allocation rate is a question that needs answering.

**Measuring allocation while ignoring time.** Fewer allocations do not automatically mean faster execution. Computation cost, memory access, and JIT optimizations still affect latency.

**Mixing sequential and parallel.** Parallel benchmarks require sufficiently large workloads and must be measured as a separate scenario. Do not compare a sequential pipeline with a parallel pipeline and attribute the difference to `mapMulti`.

**Running on only one JDK.** Optimization behavior can change across JVM versions. Measure on the actual deployment JDK and record the version used for each result.

## 10. When Is Deeper Profiling Needed?

JMH answers which method has lower average latency or allocation in the designed benchmark. If you need to know which objects are allocated, which call paths are hot, or how GC behaves in the application, use a profiler.

Common choices:

- **Java Flight Recorder (JFR):** collects runtime events such as allocations, GC, CPU, and threads with typically low overhead when configured appropriately.
- **Java Mission Control (JMC):** analyzes JFR recordings to locate allocation hotspots, CPU hotspots, and GC behavior.
- **Async-profiler:** samples CPU, allocations, and several other runtime events when deep analysis is needed.

Profilers also have their own overhead and sampling behavior. Do not substitute numbers from a heavily instrumented profiling session for clean benchmark results without noting how they were measured.

Use JMH for controlled comparisons, then use a profiler to investigate root causes when a meaningful difference appears.

## 11. Which JDK Should You Benchmark On?

`mapMulti` was introduced in Java 16. When evaluating a modern application:

- Run benchmarks on the JDK used to deploy the application.
- If you need to compare JVM version impact, run the same benchmark across target JDKs using the same data and equivalent configurations.
- Record the JDK version, JVM flags, GC, CPU, OS, and JMH version.
- Do not extrapolate current JDK performance from old results on Java 16.

The benchmark code above uses `List.toList()` (from `Stream.toList()`), available since Java 16. If you need to run on older JDKs, adjust list creation for compatibility and note that change in the benchmark configuration.

## 12. Process for Drawing Conclusions

You can follow this process before replacing `flatMap` with `mapMulti` or vice versa:

1. Identify the real pipeline and the output count per element.
2. Write two versions with identical semantics and the same terminal operation.
3. Verify both versions produce equivalent results before benchmarking.
4. Use JMH with warmup, measurement iterations, and multiple forks.
5. Measure latency and bytes/op using the GC profiler.
6. Repeat with representative fan-out values and data sizes.
7. Run on the actual deployment JDK.
8. Use JFR or a deeper profiler when you need to find allocation and CPU causes.
9. Conclude only when differences are stable and large enough to matter to the application.

If the two methods perform closely within measurement noise, prefer the style that is easier to read and fits the shape of the data. If one method reduces allocations without improving latency, assess whether GC pressure is actually a real issue for the application.

## 13. Key Takeaways

- You cannot conclude `mapMulti` is faster than `flatMap` from API shape alone.
- Use JMH instead of a hand-written `System.nanoTime()` loop.
- Benchmarks must include a terminal operation so the pipeline actually processes data.
- Both pipelines must share the same source, fan-out, values, order, data types, and terminal operation.
- Measure reference Streams and primitive Streams as separate pairs.
- Use warmup, measurement iterations, and multiple forks to reduce variance.
- Use `-prof gc` and inspect `gc.alloc.rate.norm` to compare bytes/op.
- The allocation profiler measures the entire benchmark operation, not `mapMulti` or `flatMap` alone.
- Test multiple fan-out values and datasets matching real workload distributions.
- Record JDK, JVM flags, GC, hardware, and JMH version.
- Use JFR or deeper profilers when investigating root causes.
- Draw conclusions only from stable results on the target deployment environment.

`mapMulti` can be a fitting expression for mappers that emit multiple results directly, while `flatMap` fits when transformations naturally produce nested Streams. Measuring latency and allocation with JMH on equivalent workloads gives you empirical grounds for choosing an API rather than assuming one method is always faster.
