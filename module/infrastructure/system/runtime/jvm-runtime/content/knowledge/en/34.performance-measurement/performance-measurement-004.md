# JMH, Warm-Up, Measurement, and Independent Forked Processes

Measuring Java performance with a handwritten loop and `System.nanoTime()` often yields unreliable results. JIT may optimize differently across runs; code may be eliminated because it produces no observable output; data and caches change over time; and a single run can be skewed by compilation, garbage collection, OS scheduling, or CPU frequency scaling.

**Java Microbenchmark Harness (JMH)** is a toolkit designed to measure Java code snippets at the microbenchmark level. JMH provides warm-up iterations, measurement iterations, forked JVM processes, thread groups, state scopes, `Blackhole`, and result aggregation mechanisms. These components reduce common biases and make measurements repeatable.

This lesson focuses on configuring JMH properly: understanding benchmark modes, warm-up, measurement, and forks; preparing state; avoiding dead-code elimination and constant folding; reading results; running profilers; and building experiments comparable across code versions or JVM configurations.

## 1. What is a microbenchmark and when should it be used?

A microbenchmark measures a small operation or isolated code snippet, for example:

- Comparing two ways to parse a string.
- Measuring object creation or collection conversion costs.
- Comparing search algorithms on the same input.
- Measuring throughput of a CPU-bound encode/decode function.
- Checking the allocation of a piece of code.

Microbenchmarks are suited for answering narrow questions about code paths. They do not by themselves represent whole-service performance, because a live service also involves request distributions, concurrency, networks, databases, queueing, caches, GC, and container limits.

### 1.1. Why not just use System.nanoTime()?

A simple measurement:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

can suffer from several issues:

- The JVM may be warming up or compiling methods during measurement.
- Results can be dead-code eliminated if unused.
- The compiler can constant-fold calculations if inputs are constants.
- An outer loop can cause the compiler to optimize differently than individual real invocations.
- A single run does not reveal variance across processes.
- Startup, class loading, and GC can distort the measurement.
- Timers and logging inside the measured region can introduce substantial overhead.

JMH handles most common harness pitfalls, though it cannot fix a benchmark with the wrong workload or an unrepresentative design.

### 1.2. Distinguishing three levels of measurement

| Level | Question | Appropriate tool |
|---|---|---|
| Microbenchmark | Which small operation is faster or allocates less? | JMH |
| Component benchmark | How does a component handle a realistic workload? | Harness/load generator, profiler, JFR |
| End-to-end/load test | How does the service handle real load, dependencies, and latency? | Load testing, application metrics, JFR, GC/thread diagnostics |

Never take a JMH result for a single method and extrapolate directly to production requests/second.

## 2. How JMH organizes a benchmark

JMH uses annotations to describe the workload while the harness controls the execution lifecycle.

Key components:

- **Benchmark method:** the method being measured, annotated with `@Benchmark`.
- **State:** data and objects used by the benchmark, declared with `@State`.
- **Setup/teardown:** preparing and cleaning up data at defined lifecycle stages.
- **Mode:** defines the measured quantity such as throughput or time per operation.
- **Warm-up:** preliminary iterations whose results are excluded from measurement scores.
- **Measurement:** iterations used to compute results.
- **Fork:** a separate JVM process used to run a benchmark trial.
- **Thread configuration:** number of threads and how state is shared.

~~~mermaid
flowchart TD
    A["JMH launcher"] --> B["Fork JVM process"]
    B --> C["Trial setup"]
    C --> D["Warm-up iterations"]
    D --> E["Measurement iterations"]
    E --> F["Trial teardown"]
    F --> G["Fork result"]
    G --> H["Aggregate across forks"]
~~~

This diagram shows the high-level lifecycle. A JMH run may include multiple benchmark methods, parameter combinations, and forks; each trial is driven by the harness configuration.

## 3. Creating a JMH project

JMH is typically integrated into a Maven or Gradle project. The example below uses Maven and JMH 1.37 as an illustrative version. Choose a version compatible with your project's JDK and build system.

### 3.1. Minimal Maven configuration

A basic `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>jmh-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <version>3.13.0</version>
                <configuration>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>org.openjdk.jmh</groupId>
                            <artifactId>jmh-generator-annprocess</artifactId>
                            <version>${jmh.version}</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
                            <finalName>benchmarks</finalName>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.openjdk.jmh.Main</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In the example, `maven.compiler.release` is set to 17 as an illustrative baseline project. You can choose another JDK release suited to the APIs and runtime under test. JMH requires the annotation processor to generate benchmark metadata and harness code.

### 3.2. Building and running

Place benchmark sources in `src/main/java`, then:

~~~bash
mvn clean package
java -jar target/benchmarks.jar
~~~

Filter for a specific benchmark:

~~~bash
java -jar target/benchmarks.jar '.*ArrayBenchmark.*'
~~~

Do not run benchmarks by calling methods directly from an IDE or writing a `main()` that times them manually. Run through the JMH harness to get proper warm-up, measurement, and fork behavior.

## 4. Benchmark method and State

The first example measures the time to sum an integer array.

~~~java
package com.example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class ArrayBenchmark {
    @Param({"64", "1024", "16384"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < values.length; i++) {
            values[i] = (i * 31) ^ (i >>> 2);
        }
    }

    @Benchmark
    public long sumArray() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
~~~

### 4.1. @Benchmark

A method annotated with `@Benchmark` is the operation JMH invokes and measures. JMH generates harness code to call the method according to mode, iteration, and thread configuration.

The method should represent the operation to measure, without containing:

- Per-invocation logging.
- Manual timers around each call.
- Reading input from files/network on every call if the goal is measuring a pure algorithm.
- Handwritten warm-up loops replacing the harness.

If I/O is the primary thing being measured, design a dedicated benchmark and control the server, data, connections, and environment.

### 4.2. @State

`@State` declares the sharing scope of state:

| Scope | Lifecycle/sharing | When appropriate |
|---|---|---|
| `Scope.Thread` | Each benchmark thread gets its own state instance | Avoid state contention; measure independent operations |
| `Scope.Benchmark` | One state instance shared across the benchmark | Measure shared structures or intentional contention |
| `Scope.Group` | State shared within a thread group | Producer/consumer models or coordinated operation groups |

Scope affects semantics and contention. To measure access cost on a shared map, use `Scope.Benchmark`; to measure an independent algorithm on private data, `Scope.Thread` is usually appropriate.

### 4.3. @Param

`@Param` creates multiple trials across different input values. In the example, JMH runs the benchmark with sizes 64, 1024, and 16384.

Parameters are useful for answering:

- Does the algorithm's complexity change as input grows?
- How does allocation scale with payload size?
- At what size does one data structure overtake another?

Do not add too many parameter combinations if the trial/fork count becomes excessive. Record parameter values in results so different workloads are never confused.

## 5. Setup and teardown

JMH has three commonly used lifecycle levels:

| Level | Timing | Purpose |
|---|---|---|
| `Level.Trial` | Once per state instance per fork trial (depending on Scope) | Create data, structures, or fixtures used across iterations |
| `Level.Iteration` | Before/after each iteration | Reset state needed between iterations |
| `Level.Invocation` | Before/after each invocation | Prepare/clean up per operation when truly required |

### 5.1. Level.Trial

Use for relatively stable data whose setup cost does not belong to the measured operation:

~~~java
@Setup(Level.Trial)
public void setupTrial() {
    values = createDataset();
}
~~~

Trial setup is excluded from the benchmark method score. However, setup can still influence process state such as heap, class loading, and caches. If setup allocates a massive volume of objects, GC during measurement may be affected.

### 5.2. Level.Iteration

Use when state needs resetting between iterations:

~~~java
@Setup(Level.Iteration)
public void resetIteration() {
    cursor = 0;
}
~~~

Iteration setup/teardown cost is usually outside timed invocation measurements, though it can affect runtime and cache state. Design resets so the next iteration starts in a well-defined state.

### 5.3. Level.Invocation

Invocation setup/teardown runs very frequently. If an operation takes only a few nanoseconds, invocation management and state reset overhead can exceed the operation itself.

Use it only when each invocation strictly requires fresh state or a deterministic starting condition. Do not use invocation setup to blindly reset objects without accounting for cache, GC, and memory distribution effects.

### 5.4. Avoid letting setup distort the workload

If the goal is measuring object creation cost, do not create objects in setup and only measure a getter. If the goal is measuring lookup in a populated collection, build the collection in trial setup to exclude initialization cost from the operation.

Explicitly document:

- Which costs are inside the benchmark method?
- Which costs are prepared beforehand?
- Is state mutated across invocations?
- Does the operation see the same input distribution across iterations?

## 6. Benchmark modes

JMH provides common modes:

| Mode | Measured quantity | How to read |
|---|---|---|
| `Throughput` | Operations per unit of time | Higher score is usually better |
| `AverageTime` | Average time per operation | Lower score is usually better |
| `SampleTime` | Distribution of sampled operation times | Inspect percentiles and tail behavior |
| `SingleShotTime` | Single execution duration | Useful for initialization or special batch operations |
| `All` | Runs all modes | Useful for broad inspection; takes longer |

Configuration example:

~~~java
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
public class ThroughputBenchmark {
    @Benchmark
    public int calculate() {
        return 17 * 31;
    }
}
~~~

This is merely a syntax example. This constant calculation is not a good workload for comparing algorithms; the compiler can simplify it heavily. Real benchmarks need appropriate inputs/state.

### 6.1. Throughput

Throughput measures completed operations per unit of time. It fits when comparing operation capacity under controlled thread counts and state.

As benchmark thread count increases, throughput may scale up to a saturation point and then fall due to contention, CPU saturation, or memory bandwidth. Always record thread count when reporting results.

### 6.2. AverageTime

AverageTime measures average time per operation. Use when the question is the mean latency of an isolated operation.

AverageTime does not replace service p99. Microbenchmarks generally have lower variance than production because there is no network, queueing, or external noise.

### 6.3. SampleTime

SampleTime samples operation durations to inspect the distribution. It is useful for spotting tails inside microbenchmarks, though sampling also adds overhead and is not a production histogram.

### 6.4. SingleShotTime

SingleShotTime suits initialization-heavy or one-off operations, such as parsing a large structure from a fresh state. Configure forks/iterations carefully and avoid reusing state in ways that change conditions for later runs.

## 7. Warm-up iterations

Warm-up consists of iterations run before measurement. The goal is to bring the JVM and code paths to a more representative post-startup state:

- Classes are loaded and initialized.
- Methods are called enough times to gather profiles.
- JIT has the chance to compile hot methods.
- Runtime caches may be initialized.
- Initial allocation/GC behavior settles.

Warm-up does not mean "wait five seconds and the JVM is stable." The required iterations and time depend on workload, JDK, compiler policy, inputs, and hardware.

### 7.1. Configuring warm-up

~~~java
@Warmup(
    iterations = 5,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

JMH runs five warm-up iterations, each lasting roughly one second as configured. Warm-up results are excluded from the measurement score.

### 7.2. Checking signs that warm-up is sufficient

Do not pick warm-up counts by habit. Inspect:

- Have scores across warm-up iterations stabilized?
- Is compilation activity still shifting significantly?
- Are allocation rates and GC fluctuating wildly?
- Does the workload exercise the same code paths as measurement?
- Are any methods only invoked after several iterations?

If scores still trend clearly upward or downward across iterations, warm-up may be insufficient or the workload unstable.

### 7.3. Warm-up and steady state

JMH warm-up aims to reduce startup/JIT effects on measurement. It does not necessarily model the full lifecycle of a production service. A real service has caches, connection pools, dynamic class loading, request mixes, and complex traffic patterns.

If the goal is measuring startup performance, do not skip startup via warm-up. Create a separate benchmark or integration experiment for startup time.

### 7.4. Warm-up must be representative

Warming up with inputs different from measurement can build an unrepresentative profile. For example, warming up with ASCII-only strings while measuring diverse Unicode can cause the compiler to observe different type/value distributions.

Use the same input distribution, state shapes, and call paths between warm-up and measurement unless intentionally testing a profile transition.

## 8. Measurement iterations

Measurement iterations are the iterations used to compute the score.

~~~java
@Measurement(
    iterations = 8,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

The example measures eight iterations of roughly one second each. Nominal measurement duration per trial is around eight seconds, excluding setup, warm-up, and teardown.

### 8.1. Choosing duration

Measurements that are too short can be distorted by:

- Ongoing JIT compilation.
- Timer granularity and harness overhead.
- OS scheduling/noise.
- Uneven GC cycle occurrence across iterations.
- Too few operations.

Measurements that are too long can:

- Consume excessive time with many parameters/forks.
- Induce thermal throttling or CPU frequency shifts.
- Push the workload into a different memory/GC regime.
- Mask drift over time if only one aggregate score is viewed.

Pick a duration long enough to capture many operations and stable iterations while remaining practical for the experiment.

### 8.2. Iteration variance

Compare scores across individual iterations to spot:

- Upward/downward trends.
- Outliers.
- GC spikes.
- Compilation activity.
- CPU load or thermal state changes.

Do not arbitrarily discard outliers just because they make results look messy. If excluded, there must be a measurable cause and documented criteria.

## 9. Fork — independent JVM processes

A fork is a separate JVM process launched by JMH to run a benchmark trial. This mechanism prevents JVM state from an earlier benchmark from polluting a later benchmark.

~~~java
@Fork(3)
public class ArrayBenchmark {
    // benchmark methods
}
~~~

Or via command line:

~~~bash
java -jar target/benchmarks.jar -f 3
~~~

With three forks, JMH runs the benchmark in three independent JVM processes. Each fork executes its own warm-up and measurement according to configuration.

### 9.1. Why forks are needed

A JVM process retains many forms of state that affect measurements:

- JIT profiles and compiled code.
- Code cache contents.
- Class loading/initialization state.
- Heap layout and GC history.
- Static state and runtime caches.
- Runtime flags and compiler decisions.

Running multiple benchmarks in the same process without forking lets later benchmarks inherit profiles or state created by earlier ones. A fresh fork provides a cleaner JVM environment for each trial.

### 9.2. Forks do not remove all noise sources

Forking creates a new JVM process, not a new physical machine. Factors that may still be shared include:

- CPU caches and memory controllers.
- OS page cache.
- Host CPU frequency/thermal state.
- Container CPU quota.
- Background processes.
- Filesystem and network.
- Databases or remote services.

Forks reduce contamination from JVM state; they do not replace environment control and repetition.

### 9.3. Why avoid `-f 0`?

`-f 0` runs the benchmark in the current JVM instead of forking a new process. This can be convenient for debugging or quick experiments, but is susceptible to class loading, profiles, state, and previously executed benchmarks.

Do not use `-f 0` for comparable or published benchmark results unless there is an explicit reason and process state is controlled.

### 9.4. Fork count and reliability

More forks help reveal cross-process variance. However:

- A single fork shows no cross-JVM stability.
- Too few forks make results sensitive to host state.
- Too many forks inflate experiment runtime substantially.
- Fork count must balance variance, runtime, and parameter combinations.

Start with a few forks (e.g., three), inspect cross-fork variance, and increase if necessary. There is no single optimal fork count for every workload.

## 10. Combining warm-up, measurement, and forks

Complete configuration example:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3)
@State(Scope.Thread)
public class ParseBenchmark {
    // @Setup and @Benchmark methods
}
~~~

High-level execution order:

1. JMH launches a JVM fork.
2. Initializes benchmark state for the trial.
3. Runs warm-up iterations.
4. Runs measurement iterations.
5. Cleans up state and ends the trial.
6. Repeats across remaining forks.
7. Aggregates results.

### 10.1. Expected runtime

With 5 warm-up iterations × 1 second, 8 measurement iterations × 1 second, and 3 forks, nominal iteration time is roughly:

~~~text
3 forks × (5 s warm-up + 8 s measurement) = 39 s
~~~

Actual wall-clock time is longer due to JVM startup, compilation, setup/teardown, process launches, and shutdown. With multiple benchmark methods or parameters, total time grows with the number of trials.

### 10.2. Annotations and command line

Settings can be configured in annotations or overridden from the command line:

~~~bash
java -jar target/benchmarks.jar \
  '.*ArrayBenchmark.*' \
  -wi 5 -w 1s \
  -i 8 -r 1s \
  -f 3 -t 1
~~~

Meaning:

- `-wi`: number of warm-up iterations.
- `-w`: duration of each warm-up iteration.
- `-i`: number of measurement iterations.
- `-r`: duration of each measurement iteration.
- `-f`: number of forked processes.
- `-t`: number of benchmark threads.

Options can be overridden according to JMH rules. Save the full command line alongside results so others can reproduce them.

## 11. Preventing dead-code elimination and constant folding

JIT optimizes code based on observable behavior. If a benchmark result is unused, the compiler can eliminate computation. If inputs are constants, the compiler can precompute results.

### 11.1. Dead-code elimination

Poor example:

~~~java
@Benchmark
public void badBenchmark() {
    long result = expensiveCalculation();
}
~~~

If `result` is never observed and the method has no side effects that must be preserved, the computation may be eliminated or simplified.

The simple fix is returning the result:

~~~java
@Benchmark
public long calculation() {
    return expensiveCalculation();
}
~~~

JMH consumes the return value so the result becomes observable.

### 11.2. Blackhole

If the benchmark produces multiple results or the method returns `void`, use `Blackhole`:

~~~java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void consumeResults(Blackhole blackhole) {
    blackhole.consume(calculateA());
    blackhole.consume(calculateB());
}
~~~

`Blackhole` prevents the compiler from eliminating computation merely because the result goes unused. Do not build a custom `Blackhole` or call `consumeCPU()` as a substitute without understanding its semantics; use the mechanism JMH provides.

### 11.3. Constant folding

Poor example:

~~~java
@Benchmark
public int constantInput() {
    return 12345 * 67890;
}
~~~

The compiler can evaluate this at compile time. Supply inputs from runtime-initialized state instead:

~~~java
@State(Scope.Thread)
public class InputState {
    int left;
    int right;

    @Setup
    public void setup() {
        left = Integer.parseInt(System.getProperty("bench.left", "12345"));
        right = Integer.parseInt(System.getProperty("bench.right", "67890"));
    }

    @Benchmark
    public int multiply() {
        return left * right;
    }
}
~~~

This only illustrates runtime inputs; if values stay constant throughout a trial, the compiler might still deduce things depending on code and profile. For real algorithms, use a representative dataset and avoid making the whole outcome look constant to the compiler.

## 12. Loops inside benchmarks

Do not manually write a large loop calling an operation millions of times and divide total time by iteration count without accounting for optimizations. JMH already has a harness controlling invocations.

Error-prone example:

~~~java
@Benchmark
public long looped() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += operation(i);
    }
    return sum;
}
~~~

The compiler may optimize the entire loop differently from an independent operation. Harness overhead is amortized, but the measurement becomes a large batch rather than individual invocation latency.

Loops inside a benchmark still make sense if the real operation is batch processing or a vectorized loop. In that case, clearly label which batch the benchmark measures, which inputs it uses, and interpret the score per batch rather than calling it single-item latency.

## 13. Thread count and state contention

JMH can run benchmarks with multiple threads:

~~~bash
java -jar target/benchmarks.jar -t 1
java -jar target/benchmarks.jar -t 4
java -jar target/benchmarks.jar -t 8
~~~

Thread count affects:

- CPU utilization and parallelism.
- Shared-state contention.
- Lock queues and cache-line bouncing.
- Allocation and GC.
- Throughput and latency.

### 13.1. Scope.Thread

Each benchmark thread gets its own state. Good when measuring independent operations without wanting shared state to introduce contention.

### 13.2. Scope.Benchmark

State is shared across all benchmark threads. Useful when measuring concurrent access to a shared map, queue, or counter.

### 13.3. Group threads

`@Group` and `@GroupThreads` define distinct operation groups running concurrently on shared state, such as two readers and one writer.

~~~java
@State(Scope.Group)
public class SharedState {
    private final java.util.concurrent.atomic.AtomicInteger value =
            new java.util.concurrent.atomic.AtomicInteger();

    @Group("readWrite")
    @GroupThreads(2)
    @Benchmark
    public int read() {
        return value.get();
    }

    @Group("readWrite")
    @GroupThreads(1)
    @Benchmark
    public void write() {
        value.incrementAndGet();
    }
}
~~~

This example measures shared atomic access within a group. To measure other data structures, use the exact synchronization semantics of those structures; benchmark scores do not replace concurrency testing and do not prove the absence of data races.

## 14. Reading JMH results

Output typically includes:

- Benchmark name.
- Mode.
- Cnt: number of aggregated measurement results.
- Score: measured value.
- Error: error margin reported by JMH per statistical configuration.
- Units: measurement unit.
- Parameters: `@Param` values.

Illustrative output example:

~~~text
Benchmark                 Mode  Cnt   Score   Error  Units
ArrayBenchmark.sumArray   avgt   24  12.450 ± 0.310  us/op
~~~

This is synthetic data to explain the format, not a real measurement.

### 14.1. Score

Scores must be read alongside Mode and Units:

- `thrpt`: operations/second; higher is generally better.
- `avgt`: time/operation; lower is generally better.
- `sample`: distribution of sample times; inspect percentiles.
- `ss`: single-shot time; read alongside iteration/fork configuration.

Do not compare scores across different benchmark modes or units without proper conversion.

### 14.2. Error and variance

`Error` is a statistical uncertainty interval printed by JMH for the score, not an absolute error bound for every individual invocation. Its width depends on sample/fork variation and harness statistics.

If the difference between two scores is smaller than the variance, there is not enough evidence to claim one implementation is faster. Check fork-level results, iteration behavior, and repeat in a stable environment.

### 14.3. Comparing ratios

If benchmark A is 10 us/op and B is 8 us/op:

```text
speedup = 10 / 8 = 1.25x
relative time reduction = (10 - 8) / 10 = 20%
```

Only conclude B is faster within the measured workload and environment. Do not extrapolate to all input sizes, concurrency levels, or production traffic.

## 15. Profiling inside JMH

JMH can run profilers to gather supporting evidence:

~~~bash
java -jar target/benchmarks.jar -prof gc
~~~

`-prof gc` helps observe allocation rates and GC-related metrics such as bytes/op, allocation rate, or GC count/time depending on profiler/runtime.

Other profilers depend on OS, JDK, and installed tools. Check available profilers with:

~~~bash
java -jar target/benchmarks.jar -lprof
~~~

### 15.1. Allocation

If two implementations have similar scores while one allocates much more, under heavy load it can generate different GC pressure. Inspect:

- Bytes allocated per operation.
- Allocation rate.
- GC count/time.
- Heap size and collector.

### 15.2. CPU profiling

CPU profilers help pinpoint methods consuming CPU in the benchmark. Watch for sampling overhead and profiler compatibility. Compare a baseline benchmark without the profiler against the profiled run if overhead is significant.

### 15.3. JFR

JFR can inspect compilation, execution samples, GC, and thread activity during a benchmark. JMH supports JFR profilers depending on version/distribution; if invoking JFR outside the harness, record the launch method and ensure the recording covers the target fork.

Do not enable multiple heavy profilers in the same run and treat that score as a baseline.

## 16. Controlling JVM flags and environment

JMH forks allow passing JVM arguments:

~~~bash
java -jar target/benchmarks.jar \
  -f 3 \
  -jvmArgsAppend "-Xms2g -Xmx2g -XX:+UseG1GC"
~~~

Record:

- JDK vendor/version/build.
- Complete JVM flags.
- Heap min/max.
- GC collector.
- CPU model/cores and CPU quota.
- OS/kernel.
- RAM and memory limit.
- JMH version.
- Benchmark parameters, mode, threads, warm-up, measurement, and forks.

### 16.1. CPU frequency and thermal throttling

CPUs can adjust frequency based on temperature and power policy. A long benchmark may start fast and slow down as the machine heats up. Keep the environment stable, avoid background workloads, and monitor thermal/CPU frequency if needed.

### 16.2. Container CPU quota

A container may see many CPUs yet receive only a small quota. JVM ergonomics and scheduler behavior can depend on the available processor count perceived by the runtime. Record quotas and check CPU throttling when benchmarking inside containers.

### 16.3. Do not compare across different machines without context

Two scores measured on different CPUs/JDKs cannot be treated as a direct code comparison. If comparing environments, run the same benchmark on each machine with full metadata and interpret it as a system measurement, not a pure code measurement.

## 17. Properly comparing two implementations

Example comparing two ways to sum an array:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SumImplementations {
    @Param({"128", "4096", "65536"})
    public int size;

    int[] values;

    @Setup
    public void setup() {
        values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = i * 17 + 3;
        }
    }

    @Benchmark
    public long loopSum() {
        long sum = 0;
        for (int i = 0; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    @Benchmark
    public long enhancedForSum() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
~~~

JMH runs both methods with the same state/parameters and configuration. Results can vary by size, JDK, and CPU. Do not assume an enhanced for-loop or indexed loop is always faster; the compiler can optimize them similarly.

### 17.1. One variable at a time

When comparing implementations:

- Keep inputs and state equivalent.
- Keep JDK, flags, mode, and thread count identical.
- Change one factor at a time.
- Use multiple forks.
- Verify results are correct and semantically equivalent.
- Run profilers when needed to explain differences.

If implementation A does less work or skips validation that B performs, the score is not a fair comparison.

## 18. Warm-up, forks, and benchmark state in practice

Several scenarios require careful choices:

### 18.1. Benchmarks with caches

If an operation reads a cache:

- Warm-up can heat the cache.
- Trial setup can pre-populate the cache.
- Measurement might only measure cache hits.
- Cache miss paths need separate benchmarks.

Decide whether you are measuring cold cache, warm cache, or a realistic hit/miss ratio. Do not let results depend accidentally on benchmark execution order.

### 18.2. Benchmarking allocation

When measuring allocation:

- Create objects inside the benchmark method if that is the operation being measured.
- Do not retain all objects in a collection if the goal is short-lived allocation.
- Use `-prof gc` to inspect bytes/op.
- Monitor GC to understand allocation rate impact.

Do not force manual GC on every invocation to get "clean" results; that turns the workload into a GC benchmark.

### 18.3. Benchmarking synchronization

When measuring contention:

- Choose `Scope.Benchmark` so threads share state.
- Configure `-t` or `@Threads`.
- Keep the workload long enough for contention to manifest.
- Use profilers/JFR to inspect locks and CPU.

Using `Scope.Thread` gives each thread private state and can accidentally eliminate the very contention you meant to measure.

### 18.4. Benchmarking class-loading-dependent code

JMH warm-up typically loads classes before measurement. If the goal is measuring class loading/startup, design a suitable process-level or single-shot experiment instead of measuring warmed-up methods.

## 19. Common benchmark mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No warm-up | Score impacted by startup/JIT | Configure adequate warm-up and check iteration trends |
| No forking | JVM state shared between benchmarks | Use independent forked processes |
| Using a single fork | Cross-process variance invisible | Use multiple forks |
| Not consuming results | Compiler may eliminate computation | Return value or `Blackhole` |
| Constant inputs | Constant folding | Use representative runtime state/inputs |
| Wrong setup level | Measures wrong cost or skewed state | Choose Trial/Iteration/Invocation per goal |
| Writing overly large manual loops | Compiler optimizes batch unlike single operation | Measure individual invocations or explicitly define batch |
| Logging inside benchmark method | Measures I/O/logging instead of operation | Remove logging from hot path |
| Comparing scores across modes | Misinterpreted units | Keep mode/unit consistent |
| Changing multiple JVM flags at once | Unknown which variable caused difference | Change one variable per experiment |
| Running only once | Vulnerable to host noise | Repeat multiple forks and check variance |
| Treating microbenchmarks as service capacity | Ignores queues, I/O, dependencies | Run separate load tests |
| Ignoring GC/allocation | Misinterprets score cause | Run profilers and inspect allocation |
| Warm-up input differs from measurement | Unrepresentative JIT profile | Use the same input distribution |
| Arbitrarily dropping outliers | Biased reporting | Record exclusion criteria and causes |

## 20. Reproducible benchmark workflow

A practical workflow:

1. Write a concrete measurement question and define the operation.
2. Verify both implementations have equivalent semantics.
3. Choose state scope, input distribution, and parameters.
4. Choose benchmark mode and output unit.
5. Choose warm-up iterations based on convergence.
6. Choose measurement iterations with sufficient duration and samples.
7. Choose fork count to observe process variance.
8. Record JDK, JVM flags, JMH version, and hardware/container details.
9. Run baseline without profilers.
10. Run profilers separately when needed to explain allocation/CPU/GC.
11. Save command lines and raw output.
12. Compare scores alongside error/variance, not just means.
13. Repeat when changing one variable.
14. Verify findings with component benchmarks or load tests before extrapolating to the service.

### 20.1. Example reproducible command

~~~bash
java -jar target/benchmarks.jar \
  '.*SumImplementations.*' \
  -p size=128,4096,65536 \
  -bm avgt \
  -tu us \
  -wi 5 -w 1s \
  -i 8 -r 1s \
  -f 3 \
  -t 1
~~~

Save output to a file along with metadata:

~~~bash
java -jar target/benchmarks.jar '.*SumImplementations.*' -f 3 > result.txt
~~~

On PowerShell you can use similar redirection. Make sure to capture stderr as well if compiler warnings or startup diagnostics are needed.

## 21. Result report template

### Context

- Benchmark question:
- Application/source revision:
- JMH version:
- JDK vendor/version/build:
- OS/CPU:
- Container quota:
- Heap/GC/JVM flags:
- Benchmark mode/unit:
- State scope:
- Parameters:
- Threads:
- Warm-up:
- Measurement:
- Forks:

### Results

| Implementation | Mode/unit | Fork count | Score | Error/variance | Allocation |
|---|---|---:|---:|---:|---:|
| A | | | | | |
| B | | | | | |

### Interpretation

- Score difference:
- Cross-fork variance:
- Iteration trend:
- GC/allocation evidence:
- CPU profile:
- Input sizes with crossover:
- Experiment limitations:

### Conclusion

State which implementation is better under the measured conditions, the magnitude of difference, variability, and untested workloads. If error intervals overlap or variance is large, state that the data is insufficient to conclude.

## 22. Checklist before trusting results

- [ ] Benchmark method performs the exact operation under test.
- [ ] Both implementations have equivalent semantics.
- [ ] Inputs/state are representative and not accidentally constant-folded.
- [ ] Results are returned or consumed via `Blackhole`.
- [ ] Setup/teardown are at the right Level.
- [ ] State Scope matches the contention being measured.
- [ ] Benchmark mode and units are clearly recorded.
- [ ] Warm-up is sufficient for scores to stop drifting noticeably.
- [ ] Measurement has sufficient iterations and duration.
- [ ] Multiple independent forked processes are used.
- [ ] `-f 0` is not used for serious comparative results.
- [ ] JVM flags, JDK, and machine/container details are recorded.
- [ ] No out-of-scope logging or I/O occurs in the hot path.
- [ ] Allocation/GC are checked when relevant.
- [ ] Raw output and command lines are archived.
- [ ] Conclusions are not extrapolated from microbenchmarks to production without load tests.

## Key takeaways

JMH is a harness built for Java microbenchmarks. Benchmark methods are marked with `@Benchmark`, state is managed via `@State`, and setup/teardown have Trial, Iteration, and Invocation levels. Mode determines whether throughput, average time, sample time, or single-shot time is measured. Return values or `Blackhole` keep computation observable and avoid dead-code elimination.

Warm-up iterations give the JVM a chance to load classes, collect profiles, and compile hot methods before measurement. Measurement iterations produce the score; inspect iteration trends to detect drift. Forks spawn independent JVM processes, preventing profiles, code caches, heaps, and static state from prior trials from polluting later trials. Forks do not remove host noise, CPU throttling, or OS caches; multiple forks and documented environments are still necessary.

A trustworthy benchmark keeps inputs, semantics, mode, JDK, flags, and environment equivalent; uses appropriate warm-up/measurement/forks; checks variance, allocation, and GC; and archives raw output alongside command lines. JMH answers questions about isolated operations. To draw conclusions about components or services, higher-level benchmarks and load tests with realistic traffic, dependencies, and resource limits are required.
