# Benchmarking with JMH, Controlling Warmup, and Analyzing GC Instead of Reasoning from Syntax

## 1. New Syntax Is a Hypothesis to Measure

A newer Java version may offer clearer ways to express work. That alone is not enough to conclude that a program runs faster, allocates less, or has steadier latency.

For instance, Stream Gatherers appeared in Java 22 and became a permanent API in Java 24. When considering replacing manual grouping code with `Gatherers.windowFixed`, compare both on identical data and output contracts. Current documentation specifies API behavior; it does not promise a universal performance ranking across all idioms. See [Gatherers in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html).

This lesson uses JMH to build measurements over APIs still applicable in modern Java. Examples compile and run on JDK 27, using finalized Gatherers with no preview flag needed.

A testable statement looks like this:

> Given a null-free list, single-threaded processing, and output fully materialized as unmodifiable lists, which windowing approach has better execution time and allocation behavior on the chosen JDK, heap, and collector?

Claims such as “streams are always slow” or “new APIs are always fast” fail to specify enough conditions to test.

## 2. Define the Measurement Before Writing the Benchmark

| Question | Quantity to Observe | Interpretation Limits |
| --- | --- | --- |
| How long does one execution take? | `AverageTime`, e.g., `us/op` | One operation must represent meaningful work |
| How much work completes? | `Throughput`, e.g., `ops/s` | Depends on worker count and contention |
| How much does each unit of work allocate? | `gc.alloc.rate.norm`, in `B/op` when supported | Not the live heap retained after GC |
| How fast is allocation occurring? | `gc.alloc.rate`, in profiler-reported units | Influenced by operation execution speed |
| How does the collector behave? | GC count/time and GC logs | Must examine collector and specific phases |
| How long do users wait in the service? | Latency distribution under realistic load | Microbenchmarks do not replace end-to-end service testing |

In this lesson's example, **one operation partitions the entire input list into windows and produces the complete output**. It is not processing a single element or building a single window in isolation.

If you change the list size, each operation performs a different amount of work. Always compare the two approaches under identical parameters before interpreting differences.

## 3. Creating a Reproducible JMH Environment

JMH requires generated harness code derived from benchmarks. Simply placing `jmh-core` on the classpath and calling a `@Benchmark` method directly does not produce a valid JMH measurement.

The JMH project recommends a dedicated benchmark module and provides a Maven archetype for standard setup. See the [JMH usage guide](https://github.com/openjdk/jmh#usage).

The example below is a standalone Maven project configured to generate the harness and package an executable JAR. Versions are pinned so builds can be recorded alongside results; do not read them as a requirement to always pick the newest releases.

Directory layout:

```text
jmh-window-study/
  pom.xml
  src/
    main/
      java/
        bench/
          WindowBenchmark.java
```

### 3.1. Maven Configuration

Use JDK 27 and a Maven version supporting the selected plugins. Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>learning.java</groupId>
    <artifactId>jmh-window-study</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>27</maven.compiler.release>
        <jmh.version>1.37</jmh.version>
    </properties>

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

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <annotationProcessors>
                        <annotationProcessor>org.openjdk.jmh.generators.BenchmarkProcessor</annotationProcessor>
                    </annotationProcessors>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <finalName>benchmarks</finalName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.openjdk.jmh.Main</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

The annotation processor is declared explicitly. This aligns with modern JDKs, where relying on implicit classpath processor discovery should be avoided. This setup also matches [JMH's Maven archetype template](https://github.com/openjdk/jmh/blob/master/jmh-archetypes/jmh-java-benchmark-archetype/src/main/resources/archetype-resources/pom.xml).

Version references: [JMH 1.37](https://javadoc.io/doc/org.openjdk.jmh/jmh-core/1.37/index.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/summary.html), and [Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/summary.html).

### 3.2. Recording the Tools Actually Used

Before building or measuring:

```shell
java --version
javac --version
mvn --version
```

Record the JDK paths and versions used for the compiler, launcher, and forked JVMs. When toolchains or custom IDE settings exist, what the shell reports may not match every process.

## 4. Complete Benchmark: Windowing Under the Same Output Contract

File `src/main/java/bench/WindowBenchmark.java`:

```java
package bench;

import java.util.ArrayList;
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
import org.openjdk.jmh.annotations.Threads;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
@Threads(1)
public class WindowBenchmark {

    @Param({"8", "1024", "65537"})
    public int size;

    @Param({"16", "128"})
    public int windowSize;

    private List<Integer> input;

    @Setup(Level.Trial)
    public void setup() {
        input = IntStream.range(0, size).boxed().toList();

        // Verify data contract before the measurement phase.
        if (!manualWindows().equals(gathererWindows())) {
            throw new IllegalStateException(
                    "The two approaches produce different results");
        }
    }

    @Benchmark
    public List<List<Integer>> manual() {
        return manualWindows();
    }

    @Benchmark
    public List<List<Integer>> gatherer() {
        return gathererWindows();
    }

    private List<List<Integer>> manualWindows() {
        int windowCount =
                (input.size() + windowSize - 1) / windowSize;

        List<List<Integer>> windows =
                new ArrayList<>(windowCount);

        for (int start = 0;
             start < input.size();
             start += windowSize) {

            int end = Math.min(
                    start + windowSize,
                    input.size());

            windows.add(List.copyOf(input.subList(start, end)));
        }

        return List.copyOf(windows);
    }

    private List<List<Integer>> gathererWindows() {
        return input.stream()
                .gather(Gatherers.windowFixed(windowSize))
                .toList();
    }
}
```

### 4.1. Why Are These Two Approaches Comparable?

Within the benchmark's input domain, both approaches:

- Preserve element order.
- Produce non-overlapping windows.
- Keep the final partial window when size is not evenly divisible.
- Produce unmodifiable outer and inner window lists.
- Materialize the entire output during each operation.

Inputs are null-free, unmutated, and prepared prior to measurement. Creating the input `Integer` instances happens inside setup, so the benchmark isolates the cost of partitioning an existing list into windows.

The sizes are intentional: 8 elements when the window exceeds data length; 1024 for a moderate input; 65537 for a trailing partial window.

The manual approach knows the input size and pre-sizes the outer list. That is a property of the variant under comparison and should be noted when reporting results.

### 4.2. This Measurement Does Not Cover Every Usage Pattern

The returned result from each invocation leaves the benchmark method and is not retained long-term by a sample application. If a real system keeps windows in a cache or queue, object lifetimes and GC behavior can differ.

If real business logic only needs to aggregate a single number, do not force both approaches to allocate lists merely to write an easy benchmark. Measure the actual output consumption pattern of your workload.

## 5. Warmup, Measurement, and Fork Are Three Separate Concepts

| Component | Role in the Example |
| --- | --- |
| `@Setup(Level.Trial)` | Prepares trial data before iterations begin |
| `@Warmup` | Runs work so the JVM builds up state prior to scoring |
| `@Measurement` | Iterations used to produce measured scores |
| `@Fork(3)` | Executes the benchmark across multiple fresh JVMs |
| `@State(Scope.Thread)` | Each worker gets its own state |
| `@Threads(1)` | One worker executes the benchmark in the example's default config |

An iteration duration is the time window over which JMH repeatedly invokes the benchmark method, not the duration of a single call.

### 5.1. What Does Warmup Address?

During early runs, the JVM may still be loading classes, gathering profiles, JIT-compiling, and recompiling optimized code. Caches and heap state may also differ from steady-state execution.

Warmup separates this phase from scored iterations. However, setting five iterations does not guarantee every benchmark has stabilized. The iteration counts and durations in the example are an experimental starting point.

Inspect the per-iteration time series:

- If times still trend downward once measurement begins, investigate startup/JIT behavior and try longer warmup.
- If sudden spikes appear, cross-check GC, machine load, and OS activity.
- If forks diverge significantly, inspect the environment, profiles, and independent repetition counts.

Warmup and measurement parameters are documented in [the Warmup annotation](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/annotations/Warmup.java) and [Measurement](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/annotations/Measurement.java).

If your goal is application startup time, a warmed-up benchmark answers a different question. Design a process-startup or cold-start experiment instead; measuring one method in single-shot mode also does not capture full service startup.

### 5.2. A Fork Is Not a Thread

Each fork spawns a fresh JVM, reducing cross-benchmark contamination via accumulated optimization profiles within the same process. The effect of shared profiles is illustrated in [JMH Sample 12: Forking](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java).

Forking does not reset OS state, CPU thermals, or background machine load. Thus, multiple forks still require a controlled measurement environment.

Do not use `-f 0` as a conclusive configuration just to shorten runtime. Non-forked runs help with debugging, but compromise isolation between the harness and benchmark environment.

## 6. Building, Verifying the Harness, and Running Measurements

From the sample project directory:

```shell
mvn clean verify
java -jar target/benchmarks.jar -l
java -jar target/benchmarks.jar -h
```

The benchmark list must include `bench.WindowBenchmark.manual` and `bench.WindowBenchmark.gatherer`. If generated benchmark metadata is missing, check annotation processing and packaged artifact contents.

You can run a quick smoke check with one parameter set to validate setup:

```shell
java -jar target/benchmarks.jar 'bench.WindowBenchmark.*' -p size=1024 -p windowSize=16 -f 1 -wi 1 -i 1 -w 1s -r 1s
```

This trial only catches configuration and runtime errors. Never use it to make optimization decisions.

### 6.1. Measuring Time

Example experiment configuration with one worker, three forks, and G1 selected explicitly:

```shell
java -jar target/benchmarks.jar 'bench.WindowBenchmark.*' -f 3 -wi 5 -i 8 -w 1s -r 1s -t 1 -jvmArgsAppend "-Xms1g -Xmx1g -XX:+UseG1GC" -rf json -rff jmh-time.json
```

A 1 GiB heap and G1 are example conditions, not universal optimal settings for every application. Pick settings matching your machine's memory and experimental question, and hold them identical across compared variants.

Because the command runs all parameter combinations, it may take several minutes. When investigating one case, specify `-p size=...` and `-p windowSize=...`.

### 6.2. Measuring Allocation and GC Alongside

Run a separate pass with the same configuration plus the GC profiler:

```shell
java -jar target/benchmarks.jar 'bench.WindowBenchmark.*' -f 3 -wi 5 -i 8 -w 1s -r 1s -t 1 -jvmArgsAppend "-Xms1g -Xmx1g -XX:+UseG1GC" -prof gc -rf json -rff jmh-gc.json
```

Profiler data explains underlying causes. When comparing timings, only compare runs with identical instrumentation levels; profilers can perturb measurements.

CLI options can override annotations. Therefore, save the benchmark source, exact command line, and JMH header output. Flags such as `-jvm`, `-jvmArgsAppend`, `-rf`, and `-rff` are defined in [JMH CommandLineOptions](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/runner/options/CommandLineOptions.java).

The newly forked JVM is what executes the payload. Pass heap, GC, or module flags to that forked JVM and verify what JMH prints, rather than assuming launcher flags suffice.

## 7. Keeping the Benchmark from Being Optimized Into Different Work

### 7.1. Results Must Be Consumed

If code computes a value and discards it, the JIT may eliminate work with no observable effect. Returning the output from the `@Benchmark` method lets JMH consume it.

This mechanism is explained in [JMH Sample 08: Dead Code](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java).

When multiple outputs must be retained, use JMH's `Blackhole`. Do not consume individual elements with a Blackhole if the business behavior being measured simply builds and returns the whole list; doing so alters the payload.

### 7.2. Avoid Computations Based Solely on Constants

Small expressions over constant inputs can be constant-folded ahead of time. `@State` and `@Param` feed experimental data into benchmarks, though they do not automatically guarantee immunity against every optimization.

Inspect data sources and verify real work remains whenever results look suspiciously fast. See [JMH Sample 10: Constant Folding](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java).

### 7.3. Do Not Add Manual Loops Just to “Run Long Enough”

JMH already loops over your benchmark method. Adding an artificial inner loop can create different optimization opportunities and skew averaged timings.

The loop inside `manualWindows` is real work to partition the list and belongs there. What to avoid is wrapping thousands of artificial repetitions around the work just to divide elapsed time afterward. See [JMH Sample 11: Loops](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java).

### 7.4. Do Not Mutate Input State Across Calls

If a benchmark sorts an array in place, the first call sees unsorted data while subsequent calls see an already-sorted array. The workload has changed.

This lesson's example never mutates inputs. For mutating operations, decide clearly where copy/restore overhead belongs. `@Setup(Level.Invocation)` carries its own cost and distortion and is not a default cure-all for setup overhead. See [JMH Sample 38: Per-Invocation Setup](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_38_PerInvokeSetup.java).

Do not log, generate random numbers, or perform network I/O inside the payload unless those operations belong to the question under measurement.

## 8. Reading Allocation and GC Metrics Accurately

When the GC profiler and JVM support the relevant counters, you can observe:

| Metric | Meaning | What Not to Infer |
| --- | --- | --- |
| `gc.alloc.rate.norm` | Bytes allocated per operation as recorded by the profiler | Total heap size or long-lived retained memory |
| `gc.alloc.rate` | Allocation rate during the profiled window | That a lower-rate variant allocates less per unit of work |
| `gc.count` | Delta in GC collection count | Number of application pauses of equal duration |
| `gc.time` | Delta in GC time from GC counters | Request p99 latency or total standalone pause time |

Metric formulas and units can be checked in [JMH 1.37 GCProfiler](https://github.com/openjdk/jmh/blob/1.37/jmh-core/src/main/java/org/openjdk/jmh/profile/GCProfiler.java).

### 8.1. Distinguishing B/op from Allocation Rate

A variant executing more operations per second can have a higher allocation rate even if its per-operation allocation equals the other variant's.

When asking “how much data does each list-partitioning operation create”, focus on `B/op`. When asking “how heavy an allocation load does this place on the allocator”, inspect operation throughput alongside allocation rate.

JMH samples illustrate how unnormalized metrics depend on benchmark throughput in [Sample 35: Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java).

### 8.2. Allocation Does Not Equal Retained Memory

Allocated objects may die quickly and be collected cheaply. Another design might allocate less yet hold references to large structures for a long time.

Therefore, fewer `B/op` alone does not prove lower memory footprint in services with caches, queues, or long-lived outputs. You must also inspect live object sets and reference lifetimes.

A `subList` view also does not share the same contract as a copied window. Do not replace a copy with a view on only one side and call it an equivalent syntax optimization.

### 8.3. Zero GC Count Does Not Prove Zero GC Cost

Within a short measurement window or large heap, a collection may not yet occur. Allocation still happens and creates downstream pressure.

Conversely, increased GC time does not automatically blame the collector for the entire runtime gap. Cross-check allocation volume, executed work, live object sets, and GC logs.

Do not divide `gc.time` by operation count and claim the quotient is the pause latency experienced by every request. GC counters, concurrent phase durations, and application pause times are different quantities.

### 8.4. Verify the Profiler Sees the Work

Metric support depends on the JVM, JMH version, and collection mechanism. Missing fields or unavailable metrics do not mean zero.

In particular, when a benchmark spawns/destroys threads, uses virtual threads, or offloads work to an executor, verify whether the counters cover allocations on the actual execution threads. You may need JFR or other observability tools for confirmation.

This lesson keeps the payload on the JMH worker thread to avoid introducing that extra variable.

## 9. Using GC Logs to Test Root-Cause Hypotheses

When examining GC behavior, run a scoped diagnostic experiment:

```shell
java -jar target/benchmarks.jar 'bench.WindowBenchmark.*' -p size=65537 -p windowSize=16 -f 1 -wi 5 -i 5 -jvmArgsAppend "-Xms1g -Xmx1g -XX:+UseG1GC -Xlog:gc*:file=gc-%p.log:time,uptime,level,tags"
```

`%p` separates log files by forked process ID. Flags pass through JMH to the measured JVM. `-Xlog` syntax belongs to Unified Logging; see [java command and GC logging docs](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework).

Questions to cross-check against iteration timestamps:

- Do collections or pauses coincide with slow spikes?
- Does post-collection heap trend upward across iterations?
- Are concurrent phases or non-payload activities occurring that warrant separate inspection?
- Does collector behavior shift as data size or heap size changes?

Logging itself adds overhead. Use this run to investigate, then confirm timing conclusions under a uniform measurement configuration.

Do not insert `System.gc()` between calls as a default “cleanup”. That alters the workload and does not guarantee reproducing production state.

## 10. Reading Score, Error, and Practical Differences

In `AverageTime` mode, a lower score means lower average time under the measured configuration. Always read the unit alongside the score.

`Cnt` is the number of samples aggregated by JMH, not how many times the business method was called. Within a single iteration, the method may run very many times.

For mean results, JMH computes an error margin and statistical confidence interval; `Error` is neither p99 nor the maximum observed value. Calculation details appear in [JMH's Result class](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/results/Result.java).

The table below uses **hypothetical numbers for practicing interpretation**, not actual benchmark measurements from this lesson:

| Variant | AverageTime | Normalized Allocation |
| --- | --- | --- |
| Manual | 82 ± 3 us/op | 131072 B/op |
| Gatherer | 78 ± 4 us/op | 196608 B/op |

Responsible reading:

- Gatherer's mean score is lower in this hypothetical example.
- The error intervals overlap; looking at two scores alone does not prove a stable difference.
- Higher allocation per operation is a separate characteristic to evaluate under appropriate load.
- Inspect per-fork results, data distributions, and whether the magnitude of difference matters in practice.

Confidence-interval overlap is not a complete statistical test for every case. Avoid turning it into a rigid rule like “overlap guarantees equality” or “no overlap justifies shipping”.

If an optimization saves only a tiny amount of time inside a negligible part of a request, overall benefit may not justify added complexity. Validate with application-level measurements.

## 11. Controlling Variables When Upgrading JDKs

When moving from Java 22 to a modern JDK, at least two distinct questions arise:

| Question | How to Structure Measurement |
| --- | --- |
| How does the new runtime affect things? | Keep workload and compatible artifact identical when possible; vary runtime by experimental design |
| How does rewriting with a new API affect things? | Compare both implementations on the same target JDK |
| How does a new GC configuration affect things? | Hold code and load constant; vary collector/heap settings deliberately |
| What does the overall upgrade deliver? | Measure before/after configurations, then isolate experiments to explain sources of change |

The Gatherers example in this lesson uses finalized APIs and classes targeting Java 27. You cannot run that same JAR on Java 22 and call it an equivalent runtime comparison.

With preview artifacts, switching JDKs also carries per-version constraints; recompile for the target JDK and document API changes. When keeping a single artifact is impossible, state the limitation explicitly: results reflect both code/build changes and runtime differences under the chosen conditions.

During a measurement campaign, fix or record:

- JDK vendor, exact update build, and JVM flags.
- JMH version, source commit, and build configuration.
- Collector, heap, worker count, data parameters, and relevant hardware capabilities.
- CPU, RAM, OS, and container CPU/memory limits if applicable.
- Background load, power profile, and machine operating state.

If comparing runtimes with the same collector, specify the collector explicitly. If comparing each environment's defaults, keep defaults intentionally and record which collector was actually chosen.

## 12. Signs of an Unfair Comparison

| Symptom | What to Check |
| --- | --- |
| One side returns a stream, the other returns a list | One side has not executed the full pipeline |
| One side returns a view, the other copies data | Different ownership and data-lifetime contracts |
| One side starts with boxed data, the other boxes inside payload | Different data-preparation boundaries |
| One side runs sequentially, the other in parallel | Different resource usage and execution models |
| One side logs or performs extra I/O | Measuring unrelated extra work |
| Benchmark returns suspiciously fast for the expected work | Work may have been dead-code eliminated or constant-folded |
| Results keep getting faster throughout measurement | Warmup or data state is unsuitable |
| Increasing threads while using unintended state | May introduce artificial contention or unrepresentative sharing |
| Unusually low allocations when using extra threads | Check profiler thread coverage |
| Changing code, JDK, and heap simultaneously | Cannot isolate causes of differences |

`Scope.Thread` provides per-worker state; `Scope.Benchmark` shares state across workers. Choose scope to match how data is shared in the real workload, not simply to get prettier numbers. See [the State annotation](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/annotations/State.java).

Increasing `-t` does not accurately simulate concurrent service requests. You must still account for I/O, queues, connection limits, shared resources, and load generation patterns.

## 13. From JMH Results to Project Decisions

A practical workflow:

1. Write down the question and output contract before writing the benchmark.
2. Verify both variants perform identical work.
3. Run a short trial to verify the harness, parameters, and business outputs.
4. Inspect warmup, then choose measurement duration and fork count adequate for the question.
5. Measure time and allocation under recorded conditions.
6. Use profilers/GC logs to explain anomalies.
7. Repeat experiments when new hypotheses or uncontrolled variables emerge.
8. Confirm benefits on an application-level workload before deciding to deploy.

Result recording template:

```text
Question:
Commit and two variants:
Output contract:
JDK / JMH / build config:
CPU / RAM / OS / resource limits:
Collector / heap / worker count:
Data and parameters:
Warmup / measurement / forks:
Command line:
JSON result file:
Time and error margin:
Allocation per operation:
GC behavior:
Measurement limitations:
Application verification result:
```

The final decision should tie to concrete goals such as reducing processing time, lowering allocation pressure, or staying within resource budgets. Readability and maintainability also count; JMH numbers provide evidence strictly within the documented scope of the experiment.
