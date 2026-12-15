# JMH for Microbenchmarking APIs and Data Transformations

JMH (Java Microbenchmark Harness) is OpenJDK's toolset for building, running, and analyzing benchmarks for code running on the JVM. JMH is well suited when comparing the cost of an API, algorithm, or data transformation in a small scope—such as `String.indexOf()` versus a precompiled regex, loops versus the Stream API, or two ways of building a data structure.

Microbenchmarks easily produce misleading results if measured manually with a `System.nanoTime()` loop or by repeating a method call in a `for` loop and averaging. The JIT compiler, dead-code elimination, constant folding, warm-up, GC, and how the JVM allocates threads can all skew measurements. JMH addresses many of these issues via an annotation-processor-generated harness, warm-up, measurement iterations, and separate JVM forks. Even so, JMH does not automatically turn a poorly designed benchmark into reliable results: data, state, and the measurement question must still be designed properly.

## 1. When Should You Use JMH?

JMH fits when the question focuses on code running inside the JVM:

- How much does an API or library operation cost under defined conditions?
- Do two ways of performing the same data transformation differ in throughput or latency?
- How does input size affect an algorithm's cost?
- How much allocation does an implementation produce, or how much GC pressure does it cause?
- Does a code change improve performance within the same JVM environment?

Examples of benchmarkable questions:

| Question | Target measured |
|---|---|
| Literal string search with `indexOf()` vs. compiled regex | In-memory string API lookup |
| Loop vs. Stream API transforming an integer array | Transformation over identical data producing identical results |
| `HashMap` vs. `TreeMap` for lookups | Map operation with a defined key distribution |
| Object creation via two factory methods | Object creation cost and allocation |
| Formatter reusing an instance vs. creating new | Formatting cost with identical input data |

JMH does not replace load benchmarks for an entire system. If the question involves end-to-end HTTP, databases, message brokers, network latency, connection pools, or multi-service behavior under load, you need a load test or controlled system benchmark. You can use JMH for the local CPU code residing inside that system.

## 2. Creating a JMH Project Properly

JMH is not an ordinary test library. Simply adding `jmh-core` to a project and calling benchmark methods directly bypasses the annotation processor and generated harness code that JMH needs to execute accurately.

The OpenJDK project guide recommends creating a standalone Maven project using the JMH archetype. The benchmark project can depend on the JAR/module of the application under test, keeping benchmark configuration separate from the main application.

Example creating a Java benchmark project with JMH 1.37:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=org.example \
  -DartifactId=java21-benchmarks \
  -Dversion=1.0
```

`1.37` is an example version pinned in the command for reproducible builds. When creating a new project or upgrading the harness, check the version published by the JMH project and Maven Central at the time; do not assume version numbers in documentation are always the latest.

In the generated project, preserve the annotation-processing and executable-JAR packaging configuration provided by the archetype. Set Java release to 21 if the project needs to compile source targeting Java 21:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Build and run the benchmark:

```bash
cd java21-benchmarks
mvn clean verify
java -jar target/benchmarks.jar
```

The resulting JAR contains the benchmarks and required JMH infrastructure. Do not run a benchmark by calling the method directly from JUnit or using an IDE's Run button on a single method and treating the displayed time as a JMH result. You can use an IDE to edit code and build the project, but run benchmarks via the executable JAR in a controlled environment.

## 3. Minimal Structure of a Benchmark

A JMH benchmark typically consists of these elements:

| Element | Purpose |
|---|---|
| `@Benchmark` | Marks a method for JMH to measure |
| `@State` | Defines lifecycle and sharing scope of benchmark data |
| `@Setup` | Creates data or prepares fixtures before measurement |
| `@Param` | Runs the benchmark across multiple sets of input parameters |
| `@BenchmarkMode` | Selects how results are reported, e.g., latency or throughput |
| `@Warmup` | Gives the JVM and JIT time to stabilize before measurement |
| `@Measurement` | Configures iterations used to collect results |
| `@Fork` | Runs the benchmark in fresh JVM processes to reduce profile interference across runs |

Example of a small benchmark:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class SimpleBenchmark {
    private final String text = "Java 21 microbenchmark";

    @Benchmark
    public int findWord() {
        return text.indexOf("benchmark");
    }
}
```

JMH invokes `findWord()` repeatedly during the configured iterations. The method returns a result so the harness consumes it, preventing the computation from being completely eliminated as unobservable work.

## 4. API Benchmark: `String.indexOf()` vs. Precompiled Regex

When comparing two APIs, ensure they answer the same question and receive the same data. The following example compares finding the literal string `needle` inside a large string using `String.indexOf()` versus a precompiled `Pattern`.

```java
package org.example;

import org.openjdk.jmh.annotations.*;

import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class LookupBenchmark {

    @Param({"128", "4096", "65536"})
    public int prefixLength;

    private String text;
    private Pattern pattern;

    @Setup(Level.Trial)
    public void setup() {
        text = "x".repeat(prefixLength) + "needle";
        pattern = Pattern.compile(Pattern.quote("needle"));
    }

    @Benchmark
    public int indexOf() {
        return text.indexOf("needle");
    }

    @Benchmark
    public int precompiledPattern() {
        Matcher matcher = pattern.matcher(text);
        return matcher.find() ? matcher.start() : -1;
    }

    @Benchmark
    public int compileAndSearch() {
        Matcher matcher = Pattern.compile(Pattern.quote("needle"))
                .matcher(text);
        return matcher.find() ? matcher.start() : -1;
    }
}
```

`indexOf()` and `precompiledPattern()` both search for the first occurrence of the same literal string. `Pattern` is compiled in `@Setup(Level.Trial)`, outside the measured scope of `precompiledPattern()`. `compileAndSearch()` intentionally includes pattern compilation cost to answer a different question: if every call compiles a new regex, what is the total cost?

Do not merge these two questions into a single conclusion. If the real application caches `Pattern`, compare `indexOf()` against the precompiled pattern. If the application actually compiles the regex on every request, the compile-and-search benchmark may better reflect that code path.

`@Param` makes JMH run across multiple prefix lengths. Data is generated before measurement rather than inside each benchmark invocation. To test non-matching cases or matches at the start of the string, create dedicated input sets for those scenarios rather than mixing them randomly into an uncontrolled measurement.

## 5. Data Transformation Benchmark: Loop vs. Stream API

When comparing two ways to transform a collection or array, ensure they do the same work, produce results with the same meaning, and use the same inputs. The following example transforms each integer using `value * 31 + 7` and creates a new result array.

```java
package org.example;

import org.openjdk.jmh.annotations.*;

import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class TransformBenchmark {

    @Param({"128", "4096", "65536"})
    public int size;

    private int[] input;

    @Setup(Level.Trial)
    public void setup() {
        input = IntStream.range(0, size).toArray();
    }

    @Benchmark
    public int[] transformWithLoop() {
        int[] output = new int[input.length];

        for (int i = 0; i < input.length; i++) {
            output[i] = transform(input[i]);
        }

        return output;
    }

    @Benchmark
    public int[] transformWithStream() {
        return Arrays.stream(input)
                .map(TransformBenchmark::transform)
                .toArray();
    }

    private static int transform(int value) {
        return value * 31 + 7;
    }
}
```

Both methods read the same `input`, create a new array with the same element count, and apply the same transformation. The result is returned for JMH to consume; there is no need to add a static variable just to retain the result. Output array creation sits inside the measured region because it is part of the transformation being compared.

If the question is purely computation cost without output allocation, design a different benchmark that returns a checksum or sum of results. Do not compare a method that only computes a sum against a method that allocates an array and conclude which transforms data faster: they are not doing the same work.

## 6. State and Benchmark Data Lifecycle

`@State` defines how data is shared among benchmark threads:

| Scope | Sharing behavior | Use case |
|---|---|---|
| `Scope.Thread` | Each benchmark thread gets its own state instance | Mutable inputs or per-thread fixtures |
| `Scope.Benchmark` | All benchmark threads share one instance | Measuring shared data structures or services; must handle concurrent access properly |
| `Scope.Group` | Threads within the same group share state | Benchmarks coordinating multiple operation types in one group |

Common setup levels:

- `Level.Trial`: runs once per trial/fork; suitable for creating relatively stable inputs.
- `Level.Iteration`: runs before each warm-up or measurement iteration.
- `Level.Invocation`: runs before every invocation; use only when per-call state reset is truly required, since setup at this level can noticeably impact caches and GC even though setup time is excluded from the benchmark method directly.

Do not create large data or compile regexes inside the benchmark method if the question excludes that cost. Conversely, do not move a preparation step to `@Setup` if in the real application that step runs on every call and its cost needs to be measured. Setup scope must accurately mirror the benchmark question.

## 7. Benchmark Modes and Reading Results

JMH supports multiple modes, each answering a different question:

| Mode | Meaning | Common units |
|---|---|---|
| `Mode.AverageTime` | Average time per operation | ns/op, us/op, ms/op |
| `Mode.Throughput` | Operations completed per unit time | ops/s, ops/ms |
| `Mode.SampleTime` | Samples operation durations to observe distribution | ns/op, us/op |
| `Mode.SingleShotTime` | Measures time for a single execution per iteration | ns/op, ms/op |
| `Mode.All` | Runs all modes | Multiple result types |

Example running a benchmark with explicit configuration:

```bash
java -jar target/benchmarks.jar '.*LookupBenchmark.*' \
  -f 3 \
  -wi 5 \
  -i 5 \
  -bm avgt \
  -tu ns
```

In the output, pay attention to the `Mode`, `Cnt`, `Score`, `Error`, and `Units` columns. `Score` is the measured value according to the mode; `Error` indicates the error margin reported by JMH across iterations/forks. This is not a guarantee that all future runs will fall within that interval, and tiny differences should not be treated as conclusive when variance across runs is large.

Illustrative output format example (figures are not actual benchmark results):

```text
Benchmark                 Mode  Cnt   Score   Error  Units
LookupBenchmark.indexOf   avgt   15   12.4    0.3    ns/op
```

To compare concurrent operation handling capacity, use `Throughput` and configure the appropriate number of benchmark threads. If operation tail behavior matters, `SampleTime` provides distribution samples; understand how sampling works and do not treat it as end-to-end service latency.

## 8. Warm-Up, Measurement, and Forks

The JVM is a runtime with a JIT compiler and tiered optimizations. Results in early invocations can differ greatly from steady state. A basic configuration typically includes warm-up, measurement, and multiple forks:

```java
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
```

- Warm-up executes code enough for the JVM to load classes, profile, and optimize hot paths.
- Measurement collects results after the warm-up phase.
- Forks run the benchmark in separate JVM processes, reducing profile/JIT pollution or leftover state between runs.

These numbers are only starting points. Benchmarks with complex workloads, large inputs, or long JIT compilation may need longer warm-up and measurement. Do not reduce iterations just to get fast results if the goal is comparing small differences.

Do not run multiple heavy benchmarks concurrently on the same machine when comparing CPU performance. Background load, thermal throttling, CPU frequency scaling, and container CPU limits can all make results fluctuate.

## 9. Avoiding Dead-Code Elimination and Constant Folding

### Dead-Code Elimination

If a benchmark computes a result without returning it, writing it to state, or passing it to a `Blackhole`, the JIT can eliminate the computation because the result has no observable effect.

Avoid writing:

```java
@Benchmark
public void wrong() {
    int result = expensiveCalculation();
}
```

If the result can be returned, return it directly:

```java
@Benchmark
public int better() {
    return expensiveCalculation();
}
```

If the benchmark must consume multiple results or cannot return directly, use `org.openjdk.jmh.infra.Blackhole`:

```java
@Benchmark
public void consumeResults(Blackhole blackhole) {
    blackhole.consume(calculateFirst());
    blackhole.consume(calculateSecond());
}
```

Do not instantiate a `Blackhole` manually via constructor or replace JMH's result-consumption mechanism with a static variable. Use the object JMH injects into the benchmark method.

### Constant Folding

If inputs are compile-time constants, the JIT can precompute results or simplify operations. When measuring data-dependent work, use `@State`, `@Param`, and inputs prepared in `@Setup`.

For example, benchmarking `return 100 * 200;` does not represent runtime multiplication with real data. Read operands from state or parameters to keep the measurement faithful to the application.

### Avoid Hand-Rolled Loop Benchmarks

Do not wrap a small call in a `for` loop of millions of iterations and divide total time by iteration count. That approach is easily dominated by loop optimizations, hoisting, unrolling, and timer errors. Let JMH orchestrate invocations. A loop remains valid when the loop itself is the algorithm being measured, such as transforming all elements of an array in `transformWithLoop()` above.

## 10. Measuring Allocation and GC Pressure

An API may be faster in execution time yet allocate more objects. For data transformations, allocation often affects throughput and GC during long runs or concurrent execution.

JMH includes a GC profiler:

```bash
java -jar target/benchmarks.jar '.*TransformBenchmark.*' -prof gc
```

Commonly observed metrics include:

- `gc.alloc.rate`: memory allocation rate.
- `gc.alloc.rate.norm`: normalized bytes allocated per operation.
- `gc.count`: number of GC runs during measurement.
- `gc.time`: total GC time recorded by the profiler.

The GC profiler helps reveal whether one approach allocates more, though it does not replace application-wide profiling. Results depend on heap size, collector, JDK build, and workload. To compare GC behavior, keep collector, heap flags, and environment identical across variants.

## 11. Running Benchmarks and Saving Reproducible Results

Run a specific benchmark group:

```bash
java -jar target/benchmarks.jar '.*TransformBenchmark.*'
```

Run with multiple threads if the question concerns contended throughput:

```bash
java -jar target/benchmarks.jar '.*TransformBenchmark.*' -t 4 -bm thrpt
```

Measure allocation:

```bash
java -jar target/benchmarks.jar '.*TransformBenchmark.*' -prof gc
```

Export JSON results for analysis or archival with reports:

```bash
java -jar target/benchmarks.jar '.*LookupBenchmark.*' \
  -rf json \
  -rff results.json
```

When saving results, attach metadata:

- JDK version, vendor, and build number (`java -version`).
- JMH version and benchmark source commit.
- CPU model, available core count, RAM, and operating system.
- JVM flags, heap size, collector, and container CPU/RAM limits.
- Input sizes, data distribution, `@Param`, thread count, warm-up, measurement, and forks.
- Run timestamp and any other workloads active on the machine.

A JSON file without environment metadata is usually insufficient to explain why results from two days or two machines differ.

## 12. Rules for Comparing Two APIs or Two Algorithms

Before comparing, verify:

1. Do both options have the same semantics and return the same results?
2. Do they use the same input data, sizes, and data distribution?
3. Is input preparation cost included in or excluded from both options identically?
4. Are JDK build, JVM flags, heap, collector, and hardware identical?
5. Are warm-up, measurement iterations, and forks sufficient?
6. Are results free from dead-code elimination or constant folding?
7. Were allocation/GC measured when the two options create different object counts?
8. Does the difference exceed variance and matter for the real workload?

Do not compare `String.indexOf()` against per-call regex compilation if the real application caches `Pattern`, unless compilation cost is the core question. Do not compare a loop allocating a new array against a Stream returning only a checksum. Do not change algorithm, input size, thread count, and JVM flags simultaneously and attribute the result to a single cause.

## 13. Common Mistakes

| Mistake | Why results are unreliable | How to fix |
|---|---|---|
| Measuring with a `System.nanoTime()` loop | Does not control warm-up, JIT, forks, or timer error | Use the JMH harness |
| Running benchmark methods like JUnit tests | Bypasses generated harness and measurement workflow | Create a JMH project and run the executable JAR |
| Adding only `jmh-core` | Missing annotation processing/generated benchmark code | Use the archetype or configure the annotation processor properly |
| Not returning or consuming results | JIT may eliminate the computation | Return results or use `Blackhole` |
| Using compile-time constant inputs | JIT may constant-fold the computation | Use state, `@Param`, and runtime data |
| Putting all setup inside the benchmark method | Measures work outside the question | Move fixtures to `@Setup` if setup is not part of the measured cost |
| Heavy setup per invocation | Alters cache/GC and adds noise | Choose `Level.Trial` or `Level.Iteration` appropriately |
| No warm-up or forks | Measures unstabilized JVM state or polluted profiles | Configure warm-up, measurement, and forks |
| Benchmarking two approaches with different semantics | Result is not an equivalent comparison | Standardize outputs and work before measuring |
| Running benchmarks in an IDE on a busy machine | Uncontrolled environment with background noise | Run the JAR from command line on a quiet machine |
| Using JMH for end-to-end database/network latency | Results are dominated by systems outside microbenchmark scope | Use load tests or appropriate integration benchmarks |

## 14. Workflow for Conducting a Microbenchmark

1. Write down the hypothesis to test, e.g., "literal lookup costs less than compiled regex on long inputs."
2. Select two or more implementations with identical semantics.
3. Create an independent JMH project using the archetype and target JDK.
4. Put inputs into `@State`, create fixtures in `@Setup`, and use `@Param` for target sizes.
5. Write `@Benchmark` methods, returning results or using `Blackhole`.
6. Choose appropriate mode, output unit, warm-up, measurement, and forks.
7. Build with `mvn clean verify`, and run the executable JAR from the command line.
8. Run the GC profiler if allocation is part of the question.
9. Repeat in an equivalent environment and save JSON along with metadata.
10. Cross-check results against real workloads before deciding to optimize.

## Official References

- [OpenJDK JMH — Project README and usage guide](https://github.com/openjdk/jmh)
- [OpenJDK JMH — Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples)
- [Maven Central — org.openjdk.jmh:jmh-core](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core)
- [Java SE 21 — Java Virtual Machine Specification](https://docs.oracle.com/en/java/javase/specs/jvms/se21/html/index.html)
