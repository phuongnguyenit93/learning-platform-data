# JMH: Startup, Warm-Up, Multiple Measurement Iterations, and Multiple Processes

## Learning objectives

After this lesson, you will be able to:

- Distinguish **JVM startup time**, **warm-up**, **relatively steady-state measurement**, and **end-to-end application measurement**.
- Explain the roles of the **interpreter, tiered compilation, JIT, class loading, garbage collector (GC)**, and cache hierarchy in Java benchmark results.
- Read and configure **JMH (Java Microbenchmark Harness)** using **@Benchmark, @Warmup, @Measurement, @Fork, @State, @Setup**, and benchmark modes.
- Understand why **multiple measurement iterations** do not equate to **multiple independent JVM processes**, and why forks differ from threads.
- Write a **Java 17** benchmark comparing traversal over primitive arrays, row-oriented records, and boxed wrappers, with result verification, consistent input data, and consistent measurement units.
- Spot measurements prone to error due to **dead-code elimination, constant folding, compiler optimizations, insufficient warm-up, allocation in the wrong phase, GC, cache, CPU scaling, or I/O**.
- Interpret **Score, Error, Units, forks, threads, iteration counts**, and the difference between throughput and time per operation.
- Design fair experiments for **DATA_ORIENTED_PROGRAMMING** decisions such as AoS/SoA, batching, locality, ECS, and SIMD, while knowing when to measure the entire system instead of only a microbenchmark.

This lesson belongs to the **Performance Measurement** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The module focuses on data and processing contracts: reducing hard-to-control mutable state, separating computation from models, and weighing memory layout, cache locality, ECS, batching, and SIMD. JMH helps test hypotheses about Java/JVM processing paths, yet **a valid benchmark does not mean blindly picking whichever code has the lowest nanoseconds**. Results are only useful when variants preserve semantics, measurement conditions fit the goal, and conclusions stay within experimental bounds.

## 1. Problem: a loop fast on a dev machine, slow in production

A team writes two ways to sum learner progress:

~~~java
long sumPrimitive(int[] progress) {
    long sum = 0L;
    for (int value : progress) {
        sum += value;
    }
    return sum;
}
~~~

~~~java
long sumWrapped(java.util.List<Integer> progress) {
    long sum = 0L;
    for (Integer value : progress) {
        sum += value;
    }
    return sum;
}
~~~

A developer times each method once with **System.nanoTime()**, observes the second option is faster, and concludes **List<Integer> is more efficient than int[]**.

That conclusion can be wrong because:

- The method run first may pay class-loading, compilation, or initialization costs.
- The method run second may benefit from the JIT already optimizing shared code.
- Too small a sample fits entirely in cache and does not represent real workloads.
- The JVM may eliminate some computations if results go unused.
- Garbage collection, OS scheduler, or other threads may slow down one measurement.
- The two datasets may not be equivalent in values, element counts, or creation path.
- Summing in RAM does not reflect the system's **database reads, parsing, SoA loading, and output writes**.

**JMH** is designed to mitigate many common JVM microbenchmarking pitfalls. It provides warm-up rounds, measurement rounds, multiple forks, multiple measurement modes, result consumption, and mechanisms limiting optimizations that drop measured work.

However, JMH cannot automatically fix a flawed hypothesis or non-equivalent data models. The benchmark author remains responsible for defining the operation and test conditions properly.

## 2. Microbenchmarks, component benchmarks, and end-to-end measurements

Not every measurement named "benchmark" answers the same question.

| Level | Typical question | Example | Limitation |
|---|---|---|---|
| **Microbenchmark** | What does one function/operation cost? | Scanning **int[]** vs. **List<Integer>** | Does not reflect the full pipeline |
| **Component benchmark** | How long does one component take on a batch of real input? | Decoding 65,536 rows then aggregating | May omit DB/network |
| **End-to-end benchmark** | How long does a full request/job take in the system? | SQL read → convert → process → write | More sources of noise |
| **Load test** | How does the system behave under concurrent requests/threads? | p95 latency at 2,000 requests/s | Does not isolate a small computation |
| **Startup benchmark** | How long from process launch until ready? | JVM startup → application ready | Not equivalent to warm steady-state |

A microbenchmark can show that **a kernel with data already loaded in RAM** behaves differently across two layouts. It is not enough to claim the entire application serves queries faster if every call must still convert ORM entities into arrays.

In DOP, it is usually best to separate:

~~~text
Data source
    |
    v
Load / deserialize / validate
    |
    v
Build data layout (AoS or SoA)
    |
    v
Hot kernel [JMH can measure separately]
    |
    v
Publish / serialize / write
~~~

After measuring each step separately, measure **the full realistic path** to see if an optimization is worth keeping.

## 3. Why does the JVM not have the same performance at all times?

Java source compiles to bytecode; at runtime, the JVM uses multiple mechanisms to decide how it executes. A method called for the first time can behave very differently from one called millions of times.

### 3.1. Startup

When launching a new Java process, the JVM and application may need to:

- Initialize the runtime and load classes.
- Link/initialize classes and static data as needed.
- Initialize libraries, loggers, dependency injection, or connection pools.
- Allocate initial objects, spawn threads, and configure GC.
- Execute bytecode before profile-guided optimizations kick in.

These costs can be critical for **one-shot CLIs**, **serverless functions**, **frequently restarted apps**, or **cold-start latency** requirements.

But if the goal is measuring throughput of a long-running service, mixing startup into a hot-kernel measurement distorts the answer.

### 3.2. Interpreter and JIT

A common JVM like HotSpot can begin executing bytecode while collecting profiles, then use **Just-In-Time compilation (JIT)** to emit more optimized machine code for methods called often enough.

Some optimizations may include:

- **Inlining:** folding a method call directly into the caller when appropriate.
- **Loop optimizations:** removing redundant computation or optimizing access patterns.
- **Escape analysis / scalar replacement:** eliminating certain object allocations that do not escape scope.
- **Bounds-check elimination:** omitting array bounds checks proven unnecessary inside loops.
- **Auto-vectorization:** using vector/SIMD instructions on suitable loops.
- **Deoptimization:** falling back to another execution path when optimization assumptions no longer hold.

There is no guarantee that every JVM, JDK version, or dataset applies all of these optimizations.

### 3.3. Tiered compilation

Some JVMs, including common HotSpot configurations, use multiple execution and compilation tiers. A method can be recompiled as the runtime gathers richer profile information.

As a result, the duration of:

~~~text
Call 1
    differs from
Call 1,000
    may differ from
Call 1,000,000
~~~

Never draw conclusions from a single pass right after JVM startup.

### 3.4. GC and the memory subsystem

During measurement:

- GC may run and pause or shift CPU resources.
- Allocation/heap layout may change across iterations.
- CPU caches and TLB may retain data from a previous round.
- The OS may migrate threads across cores.
- CPU frequency/thermal state may shift.

JMH does not eliminate all these effects. JMH provides a disciplined measurement protocol, while stabilizing the environment and interpreting noise remain the experimenter's responsibility.

## 4. What units does JMH measure?

To understand JMH configuration, distinguish these levels:

~~~text
Benchmark suite
    |
    +--> Benchmark method A, parameter set X
    |      |
    |      +--> Fork 1: new JVM process
    |      |      +--> Trial setup
    |      |      +--> Warmup iteration 1 ... W
    |      |      +--> Measurement iteration 1 ... M
    |      |      +--> Trial teardown
    |      |
    |      +--> Fork 2: new JVM process
    |      |      +--> Warmup + Measurement ...
    |      |
    |      +--> Fork 3: new JVM process
    |
    +--> Benchmark method B, parameter set X
    +--> Benchmark method A, parameter set Y
~~~

This is a conceptual diagram. Scheduling, setup/teardown, and warm-up mode details vary by runner/annotation/configuration.

### 4.1. Benchmark method

A method annotated with **@Benchmark** defines an operation called repeatedly by JMH to measure.

~~~java
@Benchmark
public long sumArray() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
~~~

If the method sums **an entire array**, one benchmark **operation** defaults to **one invocation of the method**, not one array element.

Therefore **ns/op** for the method above should be understood as nanoseconds per **full array scan**, not automatically extrapolated as nanoseconds per element.

### 4.2. Trial

A trial in JMH is one benchmark run session with a specific parameter set and runner configuration. **@Setup(Level.Trial)** typically builds data used throughout that session.

A trial can include multiple warm-up and measurement iterations. Never call every single operation a trial.

### 4.3. Iteration

JMH typically calls the benchmark method many times **within one iteration of configured duration**, then aggregates the result for that iteration.

With the configuration:

~~~text
@Measurement(iterations = 5, time = 1s)
~~~

there are **five measurement windows**, each requested to last roughly one second; **not merely calling the method exactly five times**.

### 4.4. Invocation and operation

An **Invocation** is a single call by JMH to the benchmark method. That method may process many elements, records, or bytes.

An **Operation** is the unit JMH uses to report scores; normally one invocation, unless the benchmark explicitly configures logical operations per invocation.

Do not report **ns/element** from an **ns/op** score without dividing by the exact data size and defining the logical unit.

### 4.5. Thread

One or more threads inside the **same JVM fork** can execute the benchmark concurrently to test concurrent performance.

**@Threads(1)** configures a single-threaded benchmark. Increasing threads can change throughput and contention, yet **increasing threads does not spawn additional independent JVM processes**.

## 5. Warmup: heating up before measuring

**Warmup** consists of iterations running the benchmark so the runtime reaches a state better suited to the measurement goal. Warm-up iteration results **are excluded from the main measurement score**.

Example:

~~~java
@Warmup(
    iterations = 5,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

This means JMH requests five warm-up iterations, each lasting roughly one second for the configured benchmark.

### 5.1. What does warmup help with?

Warm-up creates opportunities to:

- Load classes frequently used by the benchmark.
- Let the JIT optimize hot methods and call paths.
- Relatively stabilize branch/access profiles for the test data.
- Prime caches and runtime states suited to the workload.
- Keep part of startup costs out of steady-state measurements.

### 5.2. Warmup does not guarantee steady state

Five warm-up iterations **do not prove** the JIT has finished optimizing or that no noise remains. For complex workloads, benchmark scores can keep shifting across rounds due to compilation, GC, cache, or CPU temperature.

If scores show a clear upward or downward trend across measurement iterations:

1. Re-examine warm-up and measurement durations.
2. Check GC/allocation effects.
3. Verify whether data state is drifting gradually.
4. Check for CPU throttling or external workloads.
5. Repeat across independent forks.

Never simply crank warm-up indefinitely to force desired numbers.

### 5.3. Warmup differs from preloading data

You may need to read data from a file or database before timing a kernel. That is **input preparation** and normally belongs in **@Setup(Level.Trial)** when measuring only the kernel.

Warm-up **invokes the benchmark kernel** repeatedly on already-prepared data. Never use warm-up to silently replace an ETL step that the real pipeline must pay on every run.

### 5.4. Warmup alters caches

Continuously scanning the same array in JMH can measure data residing repeatedly in CPU cache, unlike a real app scanning fresh chunks from disk or database.

This matters especially in DOP: **AoS/SoA can behave differently when the working set fits inside L1/L2/L3 versus spilling out to RAM**.

Design data and access sequences to reflect the case under test. Never assume “five warm-up iterations” automatically represents real memory behavior.

## 6. Measurement: multiple iterations to reveal distribution and variance

**Measurement iterations** are the windows during which JMH collects data to compute scores and variation.

~~~java
@Measurement(
    iterations = 10,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

In this example, the runner runs ten measurement iterations per fork under the corresponding configuration.

### 6.1. Why multiple iterations?

A very short single measurement can coincide with:

- A GC cycle.
- JIT compilation.
- A context switch.
- A page fault.
- CPU frequency fluctuation.
- A background process consuming resources.

Multiple iterations provide insight into **measurement stability** rather than a single isolated number.

### 6.2. Long or short measurements?

Too-short iterations suffer significant measurement noise relative to useful work. Too-long iterations waste resources and increase exposure to thermal drift, GC, or gradual state shifts.

There is no single optimal **iterations/time** pair for every problem. Start with several warm-up and measurement rounds long enough for many invocations, then inspect stability. Values shown below are illustrative and should be tuned per workload.

### 6.3. Iterations are not strictly independent

Multiple iterations inside the **same JVM** share JIT profiles, heap, code cache, data caches, and many runtime states. Measurements can be correlated.

**10 measurement iterations in one fork are not equivalent to 10 independent JVM processes.** This is why **forks** play a separate role.

### 6.4. Never pick the best iteration

If iterations report:

~~~text
152, 147, 149, 210, 151 ns/op
~~~

do not cherry-pick **147 ns/op** and report “fastest function 147 ns”. A 210 reading may be noise or a sign of GC/unstable latency. Examine the entire distribution, root causes, and real requirements.

Never automatically discard slow iterations just to make a report look clean.

### 6.5. When to measure tail latency?

**Mode.AverageTime** estimates average time per operation in the benchmark environment. If the goal is p99 latency, consider JMH's sampling mode or an application-level load test.

A method's timing distribution in JMH **does not automatically match production request p99**, because production includes queues, I/O, networking, locks, and additional layers.

## 7. Fork: each measurement in a fresh JVM

**@Fork(n)** instructs JMH to run the benchmark in **n separate JVM processes** according to the harness forking mode.

~~~java
@Fork(3)
~~~

Each fork gets its own:

- JVM startup.
- JIT/compiler state.
- Java heap and garbage collector.
- Class loading and profiles.
- Warm-up/measurement iterations of the benchmark within that fork.

### 7.1. Why are multiple forks needed?

With only one JVM, results can be skewed by an accidental runtime state:

- A method JIT-compiled under an earlier profile.
- A specific heap/GC layout.
- Earlier benchmark order warming shared code paths.
- A random OS or thermal event during that single fork.

Multiple forks expose **cross-JVM-run variation** and reduce dependence on one specific runtime state.

### 7.2. Forking does not mean parallel execution speedup

Forks are **process-isolation units**, not a switch to add CPU workers or parallel speedup. Benchmark forks are scheduled by the harness; the purpose is **repeating trials on isolated JVMs**.

Never say “@Fork(3) makes the algorithm run on three cores to go three times faster”.

### 7.3. Forks vs. threads

| Parameter | Controls | Purpose |
|---|---|---|
| **@Fork(3)** or **-f 3** | Number of forked JVM processes | Repeat benchmark with isolated runtime state |
| **@Threads(4)** or **-t 4** | Number of benchmark worker threads | Measure throughput/contention under concurrent access |
| **@Warmup(iterations=...)** | Number of warm-up rounds | Prepare runtime before measurement |
| **@Measurement(iterations=...)** | Number of scoring rounds | Collect repeated measurements |

One fork with four threads is still **one JVM process**.

### 7.4. When to use -f 0?

JMH allows running without forking in some cases, where the benchmark shares the runner's process and loses isolation benefits. This is useful for **quick debugging**, not for publishing performance conclusions.

### 7.5. Forks still share resources outside the JVM

Forks share physical CPUs, RAM, OS page cache, and potentially external databases/services. Thus multiple forks do not eliminate environmental noise or external side effects.

If a benchmark inserts rows into a real database during warm-up, running multiple forks can **mutate the source dataset**, making runs non-equivalent. Reset or use immutable/idempotent test data per fork.

## 8. Benchmark modes and units in JMH

JMH supports multiple benchmark modes; common ones are:

| Mode | Question | Typical score interpretation |
|---|---|---|
| **Mode.Throughput** | How many operations complete per unit time? | ops/s or ops per configured unit |
| **Mode.AverageTime** | How long does one operation take on average? | ns/op, us/op, ms/op |
| **Mode.SampleTime** | What is the sampled timing distribution of operations? | Sample statistics, percentiles |
| **Mode.SingleShotTime** | How long does a single operation/call take? | Time per invocation/operation per setup |
| **Mode.All** | Requests multiple modes | Incurs additional measurements/overhead |

### 8.1. AverageTime

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
~~~

For example, a report of **150 ns/op** means one call to the benchmark method is estimated at 150 ns under the test conditions. If the method scans 1,024 elements, do not report **150 ns/element**.

### 8.2. Throughput

In **Mode.Throughput**, higher scores are usually better when semantics and conditions match:

~~~text
7,000,000 ops/s
~~~

In **Mode.AverageTime**, lower scores are usually better.

Do not directly compare a number in **ops/s** against **ns/op** without properly converting for operation definition, thread count, and measurement conditions.

### 8.3. Mode.SampleTime

Sampling can provide percentiles. However:

- Enough samples are needed for meaningful p99/p99.9.
- Sampling policy and noise affect results.
- p99 of a primitive operation does not equal p99 of a real HTTP API.

### 8.4. SingleShotTime does not automatically measure JVM startup

**Mode.SingleShotTime** can be helpful for unrepeatable or large operations, yet the JMH runner still starts the JVM/harness and runs setup phases. If the question is **process launch → ready**, measure it with an external process-launching harness.

Never label SingleShotTime as “JVM cold startup measurement” unless full startup is actually inside the timed boundary.

### 8.5. Units must match the operation

Suppose a benchmark sums N integers per invocation, reporting:

\[
T_{\mathrm{invocation}}=200\,000\ \text{ns},\qquad N=10\,000.
\]

To obtain a normalized metric for comparing array sizes:

\[
T_{\mathrm{element}}=\frac{200\,000}{10\,000}=20\ \text{ns/element}.
\]

This is an **average converted value per element across the whole scan**, not meaning each individual access literally takes 20 ns or isolating a single CPU load.

Across different N, fixed overhead and cache effects vary; per-element ratios do not completely isolate those costs.

## 9. Measurement contract: what is inside the operation and what is outside?

Before writing a benchmark, fill out this table:

| Task | Included in score? | Example |
|---|---|---|
| Generating source data | No, if measuring hot kernel only | Generate 65,536 numbers in **@Setup(Level.Trial)** |
| Converting List → SoA | Yes or no depending on hypothesis | If every request converts, measure end-to-end |
| Scanning/aggregating | Yes | `for` loop inside **@Benchmark** |
| Writing results to DB/file | No for pure kernel; yes for pipeline test | Sink, transaction, and serialization |
| JMH warmup | Not included in measurement score | Warm-up iterations |
| JVM startup | Usually not included in steady-state score | Measure startup separately if needed |
| GC occurring during measurement | Can affect score | Cannot assume GC is always absent |

### 9.1. Do not mix costs when asking about layout

If you want to know whether **scanning `int[]` is faster than `List<Integer>` once data is in RAM**, build both in setup and benchmark the scan.

If you want to know **the total cost of loading one million rows from ORM and summing them**, measure loading and conversion too. Never substitute a hot-kernel-only result for that question.

### 9.2. Results must be observable

The JIT can remove a computation whose result cannot affect observable behavior. JMH provides mechanisms to consume results, yet benchmark code must still use them properly.

A safe approach is to **return the result** from the **@Benchmark** method:

~~~java
@Benchmark
public long sum() {
    long result = 0L;
    for (int value : values) {
        result += value;
    }
    return result;
}
~~~

JMH consumes the benchmark's return value via the harness, reducing the risk of the computation being completely eliminated.

### 9.3. Blackhole when there are multiple outputs

~~~java
@Benchmark
public void transform(Blackhole blackhole) {
    int a = computeA();
    int b = computeB();
    blackhole.consume(a);
    blackhole.consume(b);
}
~~~

**Blackhole** is JMH's tool for consuming values when needed, **not** a magic shield making a program completely immune to misleading optimizations. Do not needlessly call Blackhole on every element if consumption overhead alters the operation you intend to measure.

### 9.4. Never print or log inside a hot loop

~~~java
for (int value : values) {
    System.out.println(value);  // Measures I/O/console, no longer a numeric kernel.
}
~~~

Logging/`println` has far higher cost and side effects than simple addition. To verify correctness, check in setup or separate tests; never print a line per benchmark operation.

### 9.5. Input data must be representative

A loop adding only zeros may optimize differently from varying data; a branch that is always true behaves differently from one true 50% of the time under realistic distributions.

In DOP, test the sizes and distributions your system actually faces: sparse/dense, row counts, component counts, record widths, selectivity, and data exceeding cache.

## 10. Java 17 example: same data, three representations, one computation

We will compare three ways of storing **a sequence of integer progress values**:

1. **SoA primitive:** a contiguous **int[]**.
2. **AoS/object records:** a **ProgressRecord[]** holding references to records with `progress` and `courseId`.
3. **Boxed list:** an **ArrayList<Integer>** holding references to `Integer` objects.

All three use **the same element count, the same progress sequence, and the same `long` summation**. Data is constructed **outside the timed section**; the specific goal is **scan time**, not allocation cost when building the structures.

### 10.1. Maven directory structure

~~~text
jmh-training/
  pom.xml
  src/
    main/
      java/
        example/
          jmh/
            ProgressScanBenchmark.java
~~~

Place benchmarks in a **named package**, not the default package. JMH projects typically use annotation processing to generate benchmark metadata and harness code.

### 10.2. Complete source code

File **src/main/java/example/jmh/ProgressScanBenchmark.java**:

~~~java
package example.jmh;

import java.util.ArrayList;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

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
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
@Threads(1)
public class ProgressScanBenchmark {

    public record ProgressRecord(int courseId, int progress) {}

    @Param({"1024", "65536"})
    public int size;

    private int[] soaProgress;
    private ProgressRecord[] aosRows;
    private ArrayList<Integer> boxedValues;
    private long expectedSum;

    @Setup(Level.Trial)
    public void prepare() {
        soaProgress = new int[size];
        aosRows = new ProgressRecord[size];
        boxedValues = new ArrayList<>(size);
        expectedSum = 0L;

        // Every fork uses the same seed and thus gets the same value sequence.
        SplittableRandom random = new SplittableRandom(12345L);

        for (int i = 0; i < size; i++) {
            int progress = 1000 + random.nextInt(10_000);
            soaProgress[i] = progress;
            aosRows[i] = new ProgressRecord(i % 16, progress);
            boxedValues.add(progress);
            expectedSum += progress;
        }

        // Verify all three representations hold the same logical data.
        long soaCheck = 0L;
        long aosCheck = 0L;
        long boxedCheck = 0L;
        for (int i = 0; i < size; i++) {
            soaCheck += soaProgress[i];
            aosCheck += aosRows[i].progress();
            boxedCheck += boxedValues.get(i).intValue();
        }
        if (soaCheck != expectedSum
                || aosCheck != expectedSum
                || boxedCheck != expectedSum) {
            throw new AssertionError("Inconsistent input data");
        }
    }

    @Benchmark
    public long sumSoaPrimitive() {
        long sum = 0L;
        for (int i = 0; i < soaProgress.length; i++) {
            sum += soaProgress[i];
        }
        return sum;
    }

    @Benchmark
    public long sumAosRecord() {
        long sum = 0L;
        for (int i = 0; i < aosRows.length; i++) {
            sum += aosRows[i].progress();
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedList() {
        long sum = 0L;
        for (int i = 0; i < boxedValues.size(); i++) {
            sum += boxedValues.get(i).intValue();
        }
        return sum;
    }
}
~~~

### 10.3. Explanation of each part

**@State(Scope.Thread)**: each benchmark worker thread gets its own state instance; the three data structures live in that state. It does not share arrays across forks—each fork is a separate JVM process.

**@Param({"1024","65536"})**: the runner tests two sizes to compare a smaller and a larger case. These two numbers are **examples**, not substitutes for representative production data.

**@Setup(Level.Trial)**: creates data before the timed benchmark phase. Costs of allocating records, `ArrayList`, and `Integer` objects are excluded from scan scores in this example.

**SplittableRandom with fixed seed**: ensures all representations receive the exact same values in each preparation, removing one source of variance. It **does not make timing results deterministic**.

**ProgressRecord[]**: each element is a reference to a record object in Java 17, not an inline C struct array. This compares **primitive SoA** against **a simple object graph**, without proving every C/C++ AoS layout has the same cost.

**ArrayList<Integer>**: holds wrapper references; values are kept outside the small `Integer` cache range to make wrapper behavior clearer. Caches and JIT still affect execution per JVM.

**long sum**: prevents `int` overflow when summing many values; all branches use the same accumulator type.

**return sum**: JMH consumes the result so the loop does not merely compute an unused local variable.

### 10.4. What is measured and what is not?

Measured: **each full scan of n values and summation** over structures already in RAM.

Not directly measured:

- Time to create `ArrayList`, records, or primitive arrays.
- Cost of reading from ORM, JDBC, CSV, or Parquet.
- Cost of converting AoS → SoA.
- GC incurred during preparation before measurement.
- HTTP response or network time.

**This does not make the benchmark useless.** It simply bounds what may be concluded: which kernel is faster given data already prepared in this manner.

## 11. Maven configuration to run JMH

A minimal **pom.xml** example for Java 17 and JMH:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>jmh-training</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-core</artifactId>
            <version>1.37</version>
        </dependency>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-generator-annprocess</artifactId>
            <version>1.37</version>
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
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.5.2</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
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

**Version note:** JMH **1.37**, Maven Compiler Plugin **3.13.0**, and Maven Shade Plugin **3.5.2** here are **illustrative example versions**, not claims that they are the latest releases when you read this. Real projects must check library compatibility, dependencies, and version policies.

The **annotation processor** generates metadata and helper code for JMH, so do not just add annotations and run **java ProgressScanBenchmark** like a regular program. Benchmarks are executed through the JMH runner.

### 11.1. Illustrative build and run commands

With JDK 17, Maven, and proper dependencies installed:

~~~text
mvn -q -DskipTests package
java -jar target/jmh-training-1.0-SNAPSHOT.jar
~~~

JMH lists/runs benchmarks that have been properly compiled and generated. These commands were not run while authoring this lesson; they are instructions for learners to practice in a suitable environment.

### 11.2. Running a specified benchmark with explicit options

Example command written on a single line for cross-shell compatibility:

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -bm avgt -tu ns -wi 5 -w 1s -i 8 -r 1s -f 3 -t 1 -rf json -rff target/jmh-results.json
~~~

| Option | Meaning |
|---|---|
| **-bm avgt** | Benchmark mode AverageTime |
| **-tu ns** | Time unit nanoseconds |
| **-wi 5** | Number of warm-up iterations |
| **-w 1s** | Duration of each warm-up iteration |
| **-i 8** | Number of measurement iterations |
| **-r 1s** | Duration of each measurement iteration |
| **-f 3** | Three separate JVM forks |
| **-t 1** | One worker benchmark thread |
| **-rf json** | JSON report format |
| **-rff ...** | Report output file path |

CLI options normally **override corresponding annotation settings**. This is convenient for testing different configurations without editing source code every time.

### 11.3. Selecting benchmarks by name

JMH uses a pattern to select benchmarks matching the runner. You can run just one branch:

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.sumSoaPrimitive" -f 3
~~~

If you want to compare all three branches together, select all three benchmarks with a matching pattern and verify method names/parameters printed in the report.

### 11.4. Running a single parameter value

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -p size=65536 -f 3
~~~

**-p size=65536** selects one `@Param` value. If omitted, the runner tests all declared values.

### 11.5. Recording environment details alongside results

A JSON report is great for saving scores and metadata, and should be accompanied by:

~~~text
Java: vendor + JDK version + JVM flags
JMH version:
CPU model, cores, clock policy:
OS/kernel:
RAM / container limit:
Benchmark commit/revision:
Dataset size + distribution:
Forks / warmup / measurements / threads:
GC configuration:
Timestamp and background load conditions:
~~~

Two reports with different scores cannot be compared fairly if JDK, CPU, input size, or measurement rules changed simultaneously without being recorded.

## 12. Reading JMH results properly

A JMH report typically displays columns like:

~~~text
Benchmark                      (size)  Mode  Cnt   Score    Error  Units
ProgressScanBenchmark.sum...      1024  avgt   ..   ...      ...   ns/op
ProgressScanBenchmark.sum...     65536  avgt   ..   ...      ...   ns/op
~~~

This is only a **column layout**, not actual benchmark results; the ellipses represent numbers you obtain when running it yourself.

### 12.1. Benchmark and parameters

The method name indicates which processing path was measured. The **size** value indicates how many elements each invocation scanned. Inspect both before comparing scores.

### 12.2. Mode and Units

**Mode = avgt**, **Units = ns/op** means average time per operation as configured. For a method summing an entire array, one operation is one scan of the array.

Never compare `ns/op` at `size=1024` against `ns/op` at `size=65536` and conclude the smaller size “has a better algorithm”. They process different amounts of work.

### 12.3. Score

**Score** is the estimate for the chosen mode:

- AverageTime: lower is usually better for the same operation.
- Throughput: higher is usually better for the same operation.
- SingleShot/Sample: must be read according to mode and statistics.

Scores are not guaranteed to match identically on re-runs.

### 12.4. Error

JMH may display a margin of error/statistical uncertainty based on observed iteration results and harness calculations. **Error is not the exact deviation from a “true value”**, nor a guarantee that future runs on every machine will fall within that range.

If two options have very close scores with high variability, do not declare a definite winner solely from the ordering of averages.

### 12.5. Cnt

The **Cnt** column generally reflects the count of iteration/sample results JMH aggregated for that mode. **Do not assume Cnt = element count or benchmark method call count**.

Because each measurement iteration invokes the method many times, actual invocations can vastly exceed iteration count.

### 12.6. Illustrative data on percentage improvement

Suppose in a **purely hypothetical example**, not real measured data:

~~~text
Kernel A: 200 ns/op
Kernel B: 160 ns/op
~~~

If semantics and conditions match, the reduction in **time per operation** is:

\[
\frac{200-160}{200}\times100\%=20\%.
\]

With the same operation definition, ideal corresponding throughput rises by the ratio:

\[
\frac{200}{160}=1.25,
\]

or a **25% increase in operations per unit time** under simple inversion. Hence “20% faster” can be ambiguous: does it mean **20% less time** or **25% more throughput**?

Always report **quantity, units, baseline**, and measurement method.

### 12.7. Drawing conclusions when errors are large

If results show:

~~~text
A: 200 ± 30 ns/op
B: 195 ± 28 ns/op
~~~

you should not claim **B is definitely 2.5% faster**. These hypothetical numbers show a gap noticeably smaller than reported dispersion; increase experimental precision, inspect individual forks, and measure end-to-end.

Do not treat overlapping error margins as a complete formal statistical test; choose proper comparison methods for rigorous quantitative claims.

## 13. Common benchmark pitfalls from JIT and test data

### 13.1. Dead-code elimination

~~~java
@Benchmark
public void wrong() {
    int x = 5 * 9;
    // x is neither returned nor consumed.
}
~~~

The JIT can eliminate the work because it causes no observable effect. Replace with a value-returning method or use `Blackhole` as appropriate.

### 13.2. Constant folding

~~~java
@Benchmark
public int trivialConstant() {
    return 123 * 456;
}
~~~

This is a constant expression and can be precomputed, failing to measure multiplication over varying data.

**@Param** and **@Setup** turn inputs into runtime state, yet you must still verify the calculation represents the workload. The JIT has many other optimizations; annotations alone do not make a benchmark immune.

### 13.3. Hoisting and loop optimizations

If the same value is computed repeatedly without changing, the JIT can hoist it out of the loop.

Never sprinkle `volatile` indiscriminately to “defeat the JIT”, because `volatile` carries distinct memory costs and changes the algorithm being measured.

### 13.4. Wrong results from different processing logic

~~~text
A: sum all progress values.
B: filter progress >= 40 then sum.
~~~

Even if B is faster, the two operations are not equivalent. Performance benchmarks only make sense after verifying **identical result contracts**.

### 13.5. Boxing and allocation

A benchmark:

~~~java
@Benchmark
public Integer boxValue() {
    return Integer.valueOf(value);
}
~~~

cannot simply be interpreted as “each operation allocates a new `Integer`”. **Integer.valueOf** caches certain values, and the JIT can optimize away allocations where legal.

To study allocations, use appropriate values/data paths, inspect **-prof gc** or profilers, and read **B/op** and live allocations with their respective caveats.

### 13.6. Benchmarking a tiny array repeatedly

With `size = 16`, the array may sit permanently in cache; performance may be dominated by loop overhead rather than memory bandwidth. A system scanning 20 million records from RAM behaves differently.

Measure multiple sizes and inspect transitions as the working set crosses cache levels.

### 13.7. Benchmarking immutable data instead of updated data

A real system may write batches, rebuild indexes, or move entities across ECS archetypes; if a benchmark only reads the same immutable array, it never tests write amplification, cache invalidation, GC, or ownership.

Choose measurements matching the **actual operations**, not an easy scan tailored to favor a preferred design.

### 13.8. State-accumulating benchmarks

~~~java
@Benchmark
public void wrongMutating() {
    values.add(42);  // List grows on every invocation.
}
~~~

Input length grows across invocations, shifting cost, heap usage, GC, and test conditions over time. If the benchmark genuinely measures append, design state/reset/capacity bounds so data stays interpretable, or measure growth explicitly and document it.

### 13.9. @Setup(Level.Invocation) is not free

JMH has common setup levels:

- **Level.Trial:** prepared once per benchmark session.
- **Level.Iteration:** prepared per iteration.
- **Level.Invocation:** prepared before every invocation.

Setup at `Level.Invocation` introduces overhead and can disturb the measured path, especially for very short operations. Avoid using it as an expensive reset without analyzing its side effects.

If an operation mutates data, consider splitting across multiple states or making mutation **part of the measured operation** instead of silently hiding reset costs.

### 13.10. Measuring an inlined method unlike production call paths

In a benchmark, the JIT can inline a helper in a monomorphic context. In production, that helper may be invoked via interfaces, polymorphism, or framework layers with different profiles.

You cannot infer whole-application absolute speed from an ideal call site alone. Use microbenchmarks to probe mechanisms, and component/end-to-end benchmarks to verify.

### 13.11. Using unrepresentative data distributions

A branch-based filter:

~~~java
if (progress < 40) {
    behind++;
}
~~~

can behave differently when **99% of progress < 40** versus **50%**. If all values are pre-sorted, branch predictors and locality differ from random distributions.

Never replace an all-zero sequence with random data and treat both runs as the same workload.

### 13.12. Benchmarks with mismatched units

Two methods:

~~~text
Method A: processes one learner per invocation.
Method B: processes one batch of 1,024 learners per invocation.
~~~

cannot compare **ns/op** directly when operation scope differs. Report both **ns/invocation** and normalized **ns/row**, along with fixed overhead and batch limits.

## 14. Measuring allocations and GC with JMH

In DOP, reducing allocations, wrappers, and object graphs is often a key performance hypothesis. JMH can attach supporting profilers.

### 14.1. Example -prof gc

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -f 3 -wi 5 -i 8 -prof gc
~~~

Depending on the JVM and JMH version, the GC profiler can report metrics such as:

- **gc.alloc.rate.norm**: normalized bytes allocated per operation.
- **gc.alloc.rate**: allocation rate over time.
- **gc.count** or similar metrics: observed GC counts.

Available names and metrics depend on runtime. If a profiler does not support a metric, never assume its value is zero.

### 14.2. Setup allocations are outside the measured kernel

In section 10's benchmark, arrays, records, and wrappers are built inside **@Setup(Level.Trial)**. Consequently:

- The **List<Integer>** path holds more live objects.
- Yet **B/op during the scan** can be very low if no new wrappers are allocated per invocation.

Do not conclude “List<Integer> allocates no objects” just because **gc.alloc.rate.norm ~ 0 B/op** in a scan-only benchmark. Measure **structure construction** separately if your hypothesis concerns heap footprint or initial allocation.

### 14.3. Allocation rate differs from live heap

Two programs can allocate the same bytes/second yet differ in **object lifetime**. Long-lived objects impact GC and heap pressure differently from short-lived ones.

Separate these metrics:

~~~text
Allocated bytes/op
Allocated bytes/second
Live heap after GC
GC pause time/count
Peak RSS
CPU/memory-bandwidth cost
~~~

Never equate **lower allocation** with **lower end-to-end latency** if other costs increase.

### 14.4. Profilers can alter the measurement

A profiler can add overhead or alter timing. For rigorous timing scores:

1. Measure baseline without a profiler.
2. Run separately with a profiler to investigate causes.
3. Never mix timed scores from two different instrumentation modes into an absolute comparison.

Some profilers such as **perfasm**, JFR, or async-profiler also require OS permissions, JVM flags, or external plugins. Do not assume they are always available.

### 14.5. Do not interpret zero GC count as zero memory management cost

If data is built during setup and nothing new allocates afterward, measurement may show little or no GC. That says nothing about data construction cost or keeping live objects in memory.

If the goal is **latency of realistic batches with ongoing allocation**, create another measurement with allocation inside the operation or across the full end-to-end path.

## 15. Properly evaluating @Fork and @Warmup effects

To learn how JMH behaves, run the same benchmark under comparative configurations.

| Configuration | Warmup | Measurement | Forks | Purpose |
|---|---|---|---|---|
| A: quick check | 0–1 rounds | A few short rounds | 1 | Observe unstable behavior; **never use for final conclusions** |
| B: baseline with warmup | 5 rounds | 8 rounds | 1 | Observe steady-state within a single JVM |
| C: multiple forks | 5 rounds | 8 rounds | 3 | Observe variation across JVM processes |
| D: longer warmup | 10 rounds | 8 rounds | 3 | Check whether scores still drift with extra warmup |

These numbers are **experimental scenarios**, not mandatory defaults.

### 15.1. How to interpret

Suppose A differs sharply from B: warmup/JIT likely contributed, though CPU cache, GC, and environment can also play a role.

If B and C have similar averages yet high cross-fork variance, do not ignore that instability just because one fork has a good score.

If C and D are close with low variance, that is a **supporting signal** that warm-up suffices for this workload—not absolute proof that every runtime state is permanently settled.

### 15.2. Do not change too many variables at once

An experiment changing simultaneously:

~~~text
JDK 17 -> JDK 22
G1 GC -> another GC
@Fork(1) -> @Fork(5)
size 1,024 -> 65,536
List<Integer> -> int[]
~~~

cannot attribute the difference to data layout. Fix conditions or use an intentional factorial design to separate effects.

### 15.3. Multiple forks can expose instability

A single fork with an unusually low score may stem from JIT profile, GC, or OS scheduling. Inspect fork-by-fork output when available, and check for systematic trends over time.

Never discard a “bad fork” just because it spoils the conclusion you hoped for. If ruined by a clear incident, document it and re-run both variants under identical rules.

### 15.4. Warmup applies per benchmark, not once for the whole suite

Never assume running Benchmark A leaves Benchmark B in the same optimal state, since each method, dataset, and branch profile differs.

JMH scopes warm-up per benchmark/trial/fork and runner configuration. When customizing warm-up modes or shared state, read the exact active configuration.

## 16. Environmental influences outside JMH

JMH runs in a real process on real hardware. The following factors can still skew measurements:

### 16.1. CPU governor, turbo, and temperature

CPUs boost or throttle clock speeds based on load and heat. A benchmark run after the CPU heats up or throttles can measure slower.

Record machine and test conditions, minimize background load; for high precision, consider CPU affinity/frequency policies when supported and understood.

### 16.2. Running in VMs or containers

VMs and containers share physical CPUs, enforce quotas, limit RAM, or suffer noisy neighbors. Independent forks still share those limits.

Core counts visible to the JVM may differ from physical cores or actual CPU quota. That is one reason to record **container resources** in reports.

### 16.3. JDK and JVM flags

Differences that can affect results:

- JDK vendor, version, and build.
- Heap, GC, tiered compilation, or vectorization flags.
- Compressed references and object layout.
- Thread count and contention.
- Native libraries and CPU architecture.

A microbenchmark on JDK 17 is insufficient to claim absolute speeds across all JDK versions.

### 16.4. OS page cache and input files

A benchmark reading files during warm-up can cause later iterations to measure the OS page cache rather than cold disk access.

To evaluate I/O, explicitly define **cold/warm cache**, file sizes, filesystem, run counts, and cache-clearing scope. Never run cache-drop tricks on production hosts.

### 16.5. Noise and multi-session repetition

Multiple forks are necessary but not always sufficient. For very small changes, run across multiple independent sessions, alternate A/B order, and verify effect stability.

Never cherry-pick one favorable run out of dozens and report it as fact.

### 16.6. Hyper-threading and concurrency levels

A machine with 16 logical CPUs does not necessarily have 16 independent physical cores. With 16 threads, caches, execution units, and bandwidth may be shared.

When reporting scaling, record **threads, physical/logical cores, CPU quota**, and overall system throughput; never assume doubling threads doubles capacity.

## 17. Designing benchmarks for Data-Oriented Programming

JMH shines when hypotheses are narrow enough to specify data and operations clearly. DOP questions fit this well.

### 17.1. AoS vs. SoA

Hypothesis:

> For a kernel that only reads and sums the `progress` field, a contiguous `int[]` array may reduce pointer indirection and unused bytes compared to an array of record objects.

To measure:

- Generate the same N progress values in both layouts.
- Exclude dataset creation from scan timings.
- Use the exact same `long` summation and element count.
- Measure across multiple N from cache-resident to cache-exceeding.
- Record allocations/live heap separately if evaluating footprint.

**Limitation:** Java `Record[]` results do not represent all AoS layouts in C++ or all row-oriented databases.

### 17.2. Batching

Hypothesis:

> Processing 512 records per batch may reduce scheduling or API call overhead compared to 1 record at a time, though overly large batches may raise latency and memory pressure.

To measure fairly:

- **Same total record count** across defined operations.
- Measure setup/scheduling if that is the cost you intend to reduce.
- Test multiple batch sizes and record bytes/batch.
- Never compare `ns/op` for 1 record directly against `ns/op` for a 512-record batch.
- If involving databases or networks, also run component/end-to-end benchmarks.

### 17.3. ECS and chunks

Hypothesis:

> A system reading Position+Velocity by chunk can avoid repeated individual entity/component lookups.

Must preserve:

- Same valid entity IDs.
- Same selected component set.
- Same position update results and overflow/precision rules.
- No accidental processing of entities missing a component.
- Same update schedule and write ownership when testing single-thread or multi-thread.

If the chunked version omits ID mapping that production requires, the benchmark proves only **the post-chunk-selection kernel**, not that the whole ECS is faster.

### 17.4. SIMD and vectorization

Hypothesis:

> Arithmetic loops over `float[]`/`int[]` may be auto-vectorized by the JIT, or a Vector API implementation can process multiple lanes if data permits.

Variables to control:

- Numeric types (`float`/`double`/`int`) and allowed result tolerance.
- Whether dataset size is divisible by vector width; how is the tail handled?
- Alignment, bounds, masks, branches, and random accesses.
- Whether the JDK/CPU supports the API or corresponding intrinsics.
- Whether RAM bandwidth is already saturated.

Never assume primitive arrays or the Vector API always beat a `for` loop; **the JIT already auto-vectorizes some loops**, and mask/tail overhead can slow down vector code on small inputs.

### 17.5. Compute-bound or memory-bound?

A kernel doing few arithmetic operations per byte, such as summing a large array, may be limited by **memory bandwidth** rather than ALU throughput.

In that case, SIMD or adding threads may yield small gains once bandwidth saturates.

Measure multiple sizes, bytes/operation, and use CPU/cache/memory profilers when available; never extrapolate from one isolated `ns/op` number.

### 17.6. Read-only vs. write-heavy workloads

Read-only SoA scans can look great, yet a real system that spawns/destroys entities, migrates archetypes, or maintains indexes faces different costs.

When making architectural decisions, beyond scan microbenchmarks, measure:

- Data allocation and deallocation.
- Entity updates and moves.
- Snapshot visibility and synchronization.
- Index rebuilds.
- GC time and peak memory.

### 17.7. Hot data and cold data

If a kernel only needs **progressPercent**, keeping **displayName**, **notes**, and **metadata** inside the same object inflates the working set.

You can compare:

~~~text
Record objects -> read record.progress
Primitive SoA  -> read progress[]
~~~

However, if the app routinely needs all fields of a record together, AoS may fit better. Benchmarks must mirror **which columns are actually accessed together**.

## 18. Concurrency benchmarks and how they differ from multiple forks

Measuring concurrency differs from JVM forks:

~~~text
Fork 1: JVM A
  thread 1 -> operation
  thread 2 -> operation
  thread 3 -> operation
  thread 4 -> operation

Fork 2: JVM B
  thread 1 ... thread 4
~~~

Within one fork, threads can share state, CPU caches, memory bandwidth, and locks. They experience concurrency effects; across forks is **repeating the experiment on isolated runtimes**.

### 18.1. Scope.Thread and Scope.Benchmark

**Scope.Thread**: separate state per benchmark thread, suited to measuring independent kernels or avoiding unintended shared mutable state.

**Scope.Benchmark**: shared state across benchmark threads per runner scope; useful when deliberately measuring real sharing and contention.

**Scope.Group** can also help construct reader/writer group benchmarks, though design must account for per-group thread counts and state sharing rules.

### 18.2. Do not measure “scaling threads” by merely increasing forks

~~~text
-f 4 -t 1
~~~

does not measure four-thread throughput in one JVM. To inspect single-JVM scaling:

~~~text
-f 3 -t 1
-f 3 -t 2
-f 3 -t 4
~~~

Run these configurations as separate experiments, keeping data and operations equivalent. With multiple threads, distinguish **total throughput** from **time per invocation**.

### 18.3. False sharing

Two workers updating distinct variables on the same cache line can trigger **false sharing**, increasing cache-coherence traffic.

When studying false sharing, control state layout, padding, thread affinity, thread count, and compiler optimizations. Do not pad every structure just because an oversimplified microbenchmark looks nicer.

### 18.4. Data races are not valid optimizations

An implementation incrementing a shared **`int counter++`** without synchronization can be faster than an atomic counter, yet yields **wrong results** from lost updates.

A “faster” benchmark that breaks the counting contract is worthless. Verify correctness under concurrency first.

### 18.5. Partitioning data

To compare independent workers:

- Each worker writes to its own disjoint array slice or chunk.
- Multiple readers read stable phase data.
- Upon completion, aggregate local results by clear rules.
- If readers read snapshots, enforce proper barriers/publication.

**Multiple threads only help when work is sufficiently independent and hardware resources have headroom.** JMH helps measure part of the effect, not replace concurrency design.

## 19. Reading anomalies and forming new hypotheses

A benchmark can yield surprising results. Good practice is not to dismiss them immediately, but to test possible explanations.

### 19.1. When SoA is not faster

Hypotheses:

- N is too small; all data fits in cache.
- The JIT already optimized the AoS path effectively.
- The benchmark has non-memory overhead.
- SoA code performs redundant checks or copies.
- Inputs do not reflect realistic hot fields.
- Noise exceeds the difference.

Test across more N, profile CPU/cache and operation details, and compare end-to-end.

### 19.2. When fewer allocations do not reduce latency

Possible reasons:

- GC was not the bottleneck.
- Reducing allocations increased bytes read/written.
- Synchronization or layout conversion was added.
- Database/network/sink dominates request time.

Watching allocations alone is insufficient; measure **latency, throughput, heap, GC, and I/O** per layer.

### 19.3. When benchmarks are vastly faster than production

The benchmark may have excluded:

- Data conversion, ORM loading, parsing, or serialization.
- Locks, async queues, and scheduler effects.
- RAM bandwidth shared with other services.
- Real-world branch distributions and cache misses.
- Startup or cold-cache requests.

Never multiply a microbenchmark score by a guessed fudge factor to predict production.

### 19.4. When one fork is slower than the rest

Inspect:

- Execution time and background load.
- GC/JIT events.
- CPU throttling.
- Whether initialized data was truly identical.
- Whether JVM flags changed.

If re-running, apply the exact same procedure to control variants, and document any excluded noisy run with explicit justification.

## 20. Reproducible benchmark workflow

Here is a practical workflow for a real-world JMH experiment.

### Step 1. Formulate a narrow hypothesis

Example:

> Once data is loaded into RAM and the kernel only sums progress, primitive SoA yields lower scan time per invocation than `List<Integer>` for N ≥ 65,536.

Avoid sweeping claims like “DOP is ten times faster than OOP”.

### Step 2. Define the operation and contract

Record:

- Input N and value distribution.
- Arithmetic types and overflow policy.
- Mutable vs. read-only state.
- Accessed columns.
- Expected output and floating-point tolerance.
- Whether one operation is a whole-array scan or one element.

### Step 3. Verify correctness first

Write tests or setup checks ensuring every variant receives identical input and produces identical output.

If two summations differ in `int` vs. `long` or one drops `null`, performance cannot be compared directly.

### Step 4. Isolate the work to measure

Build data in **@Setup(Level.Trial)** when measuring only the kernel. If measuring layout conversion, build a separate benchmark including conversion; never shift boundaries unconsciously between variants.

### Step 5. Configure JMH with warmup, measurement, and forks

Starting example:

~~~text
Warmup:      5 iterations, 1s each
Measurement: 8 iterations, 1s each
Forks:       3 JVM processes
Threads:     1 for a single-threaded kernel
~~~

This is **not a universal rule for all workloads**. Adjust if data shows instability or the experiment needs higher confidence.

### Step 6. Stabilize the environment

Record machine, OS, JDK, JVM flags, heap/GC, CPU quota, thread count, and background load. Never compare a low-battery laptop run to a production server to claim absolute speed factors.

### Step 7. Run across multiple data sizes

Test both small and large working sets. For SoA, sweeping size can reveal transition points where data spills out of cache.

### Step 8. Save results for all variants

Keep scores, errors, units, JMH settings, and per-fork outputs where available. Never select the “best run” as the headline figure.

### Step 9. Profile for root causes

When meaningful differences appear, inspect allocations, CPU hotspots, GC, or cache behavior with appropriate tools. Never guess causes solely from score gaps.

### Step 10. Measure the realistic pipeline

Example:

~~~text
JDBC result rows
       |
       v
Build SoA / record data
       |
       v
Run kernel
       |
       v
Write report
~~~

An SoA kernel may be very fast while conversion increases total time. Pipeline benchmarks show whether conversion cost is amortized across reuses.

### Step 11. Draw conditional conclusions

State only:

> Under JDK/CPU/configuration X, with N and distribution Y, hot-kernel benchmark Z showed variant A scored lower than variant B in `avgt` mode; real-pipeline verification is still required.

Without sufficient evidence, conclude **insufficient basis**, rather than claiming “both approaches are identical”.

### Step 12. Keep benchmarks as repeatable checks

When JDK, algorithms, compiler flags, object layouts, or datasets change, re-run benchmarks. Decision docs should record assumptions and what threshold counts as meaningful.

## 21. Experiment records and decision rules

A benchmark can finish and print scores yet remain insufficient to justify a design change. Keep a verifiable record.

### 21.1. Report template

| Component | What to record |
|---|---|
| **Hypothesis** | SoA loop scans progress faster than record references at large N |
| **Benchmark source** | Commit/revision of the JMH class |
| **Semantics** | Same number sequence, same row count, same `long` sum, no mutation |
| **Input** | Seed, distribution, size, null policy, byte footprint |
| **JVM/OS/CPU** | JDK/vendor, JVM flags, GC, CPU, cores/quota, OS |
| **JMH** | Version, mode, unit, threads, warmup, measurement, forks |
| **Results** | Score/error by method and N, per-fork observations |
| **Supplemental** | GC allocation, live heap, cache/CPU if measured |
| **Limitations** | Excludes conversion/DB/network or write path |
| **Conclusion** | Applies strictly within verified workload scope |
| **Next steps** | Measure pipeline or keep current design |

### 21.2. Is the improvement worth the design cost?

For instance, a custom-managed SoA buffer might speed up a microkernel by a few percent while making the system:

- Need synchronization across multiple columns.
- Maintain ID mappings and validity flags.
- Pay layout conversion costs at API boundaries.
- More complex when adding or removing entities.
- Require additional thread-safety and ownership tests.

If the hot kernel accounts for only 2% of total system time, a 20% kernel speedup yields very little end-to-end gain.

### 21.3. Reasoning with Amdahl's law

Suppose a portion of work takes fraction **p** of initial time and speeds up by factor **s**. Theoretical overall speedup under Amdahl's model:

\[
S_{\mathrm{total}}=
\frac{1}{(1-p)+\frac{p}{s}}.
\]

Example: only 20% of system time is in the kernel, and the kernel speeds up 2×:

\[
S_{\mathrm{total}}=
\frac{1}{0{,}8+\frac{0{,}2}{2}}
=\frac{1}{0{,}9}\approx1{,}11.
\]

In this simple model, the entire system speeds up only **~1.11×**, not 2×. Moreover, conversion overhead or added resource costs can shrink the net benefit further.

Amdahl is only a model assuming remaining work stays constant; real systems can shift interactions, cache, I/O, and concurrency.

### 21.4. Do not make claims beyond what was measured

Properly scoped claims:

> In Java 17 JMH with `n = 65,536` already in RAM, scanning `int[]` produced lower measured time per invocation than `List<Integer>` under the recorded configuration.

Claims never justified from that experiment:

> DOP is always faster than OOP on every JVM, and every system cuts latency by 50% with SoA.

A benchmark is **evidence for a specific case**, not a universal law.

## 22. Checklist before trusting a JMH result

1. Is **one operation** clearly defined?
2. Do variants share identical data, outputs, and null/overflow rules?
3. Are results consumed by JMH via return or appropriate `Blackhole`?
4. Do inputs prevent mere constant folding or dead-code elimination?
5. Does state accumulate/drift across invocations?
6. Are setup costs placed correctly inside or outside the timed boundary?
7. Is **@Warmup** sufficient so scores no longer drift markedly?
8. Are there **multiple measurement iterations** long enough to reduce noise?
9. Are **multiple separate JVM forks** used before drawing performance conclusions?
10. Are forks properly distinguished from benchmark threads?
11. Are mode, score, error, and units all recorded completely?
12. For loops over N elements, are **ns/op** and **ns/element** distinguished?
13. Were sizes both within and exceeding cache tested?
14. Do inputs reflect realistic distributions, branches, and accessed fields?
15. Are JDK, CPU, JVM flags, GC, OS, and container limits recorded?
16. Were CPU scaling, background load, and thermal noise observed?
17. Are timed runs separated from profiler runs?
18. Is it clear that **B/op** excludes Setup data creation when measuring kernel-only?
19. For concurrent comparisons, were data races and ownership verified?
20. Were layout conversion, data loading, and sinks checked in end-to-end benchmarks?
21. Were GC, RSS, bytes read/written, and p95/p99 latency examined when relevant?
22. Were all fork results retained, or any noisy exclusion justified?
23. Did you avoid cherry-picking the best run as the primary result?
24. Did you define how much gain justifies trading away readability/maintainability?
25. Did you report **insufficient evidence** when scores were close and variance was high?

## 23. Practice exercises

### Exercise 1. How does startup differ from warmup?

A new Java program takes 400 ms on its first run, while later calls to a method take only microseconds.

**Question:** Why cannot 400 ms be treated as one call to the hot kernel?

**Hint:** 400 ms can include JVM/application startup, class loading, and initialization. JMH warm-up prepares the measured method; steady-state kernel cost is a different question.

### Exercise 2. Is a warmup iteration a measurement sample?

A benchmark specifies:

~~~java
@Warmup(iterations = 5)
@Measurement(iterations = 8)
~~~

**Question:** Are there 13 measurement iterations in total?

**Answer:** No. There are five warm-up iterations used to prepare before measuring, and eight measurement iterations according to the configured durations.

### Exercise 3. Forks and threads

~~~text
@Fork(3)
@Threads(4)
~~~

**Question:** Does this mean one JVM with 12 benchmark threads?

**Answer:** No. Conceptually, each fork is a separate JVM; inside each fork, four benchmark worker threads run as configured.

### Exercise 4. Why is one fork not enough?

A benchmark uses only one JVM and yields very stable scores across five measurement iterations.

**Question:** Can you confirm there is no JIT state or GC variation across JVM runs?

**Hint:** No. Iterations within one fork share the same JVM state. Multiple forks reveal variation across independent runtime states.

### Exercise 5. Iteration duration

Configuration:

~~~text
-wi 5 -w 1s -i 8 -r 1s -f 3
~~~

**Question:** Within one fork, how many warm-up/measurement iterations run, and does the benchmark method execute only 13 times?

**Answer:** There are 5 warm-up and 8 measurement iterations per fork as configured; the method can be invoked very many times inside each iteration, not just 13 times.

### Exercise 6. Reading units

JMH reports:

~~~text
Mode = avgt
Score = 120
Units = ns/op
~~~

One operation scans 1,000 elements.

**Question:** Is 120 ns per element or per scan?

**Answer:** By the benchmark's operation definition, it is normally one method call scanning the whole array. Mathematical conversion averages to 0.12 ns/element, not an independently measurable time per single memory read.

### Exercise 7. Throughput and AverageTime

Option A scores **2 million ops/s**; Option B scores **400 ns/op**.

**Question:** Can you compare the two numbers with nothing else?

**Hint:** Verify identical operation definitions, threads, and conditions; convert units carefully if assumptions hold. Higher `ops/s` is better while lower `ns/op` is better.

### Exercise 8. Time reduction vs. throughput increase

Time per invocation drops from 100 ns to 80 ns in an ideal example.

**Question:** Compute percentage time reduction and throughput factor.

**Answer:** 20% time reduction; ideal throughput increases by a factor of 100/80 = 1.25, or 25% if all else stays equal.

### Exercise 9. Dead-code elimination

~~~java
@Benchmark
public void calculate() {
    long total = 0;
    for (int x : values) {
        total += x;
    }
}
~~~

**Question:** Why is this dangerous?

**Hint:** `total` produces no observable effect; the JIT can eliminate the work. Return `total` or use `Blackhole`.

### Exercise 10. Constant folding

~~~java
@Benchmark
public int multiply() {
    return 16 * 32;
}
~~~

**Question:** What can happen?

**Answer:** The JIT can precompute the constant 512. The benchmark does not measure multiplication over varying runtime data.

### Exercise 11. @Setup vs. measuring allocations

A benchmark creates 100,000 `Integer` objects in **@Setup(Level.Trial)** and only reads them in **@Benchmark**.

**Question:** If `-prof gc` reports ~0 B/op during measurement, does `List<Integer>` take zero RAM?

**Answer:** No. Objects were allocated and kept live from setup; `B/op` only reflects allocations normalized per measured operation.

### Exercise 12. @Setup(Level.Invocation)

A benchmark adds just two `int`s, yet before every invocation runs a huge array reset function.

**Question:** What is the risk of invocation-level setup?

**Hint:** Setup adds overhead and affects caches/state under measurement; benchmark scope becomes obscured. Redesign state or include mutation in the operation if that is the real work.

### Exercise 13. Mutable benchmark state

Every invocation appends one element to a shared `ArrayList`.

**Question:** Why may iterations become incomparable?

**Hint:** Data size, allocations, GC, and operation complexity drift over time.

### Exercise 14. Measuring only a tiny array

JMH measures AoS/SoA at N = 16 and concludes that layout is optimal for 20 million elements.

**Question:** What is missing?

**Hint:** Cache hierarchy, working set, memory bandwidth, and access distribution; multiple representative N values are needed.

### Exercise 15. Non-equivalent results

Kernel A aggregates all enrollments; Kernel B skips enrollments with `progress = 0`.

**Question:** Can you conclude B is faster than A?

**Answer:** Not for the same business requirement, because the two algorithms do not process the same data. Define a shared contract and re-measure.

### Exercise 16. Comparing AoS and SoA

A computation reads only **progressPercent**, while AoS also holds `studentId`, `displayName`, and metadata.

**Question:** What is a reasonable performance hypothesis?

**Hint:** Primitive SoA may reduce wasted bytes and indirection; measure with identical N, values, results, and multiple working-set sizes.

### Exercise 17. Layout conversion cost

An SoA kernel is 2× faster, yet every request must convert `List<Enrollment>` to SoA and convert results back to `List`.

**Question:** Can you claim request latency drops 2×?

**Answer:** No. Measure conversion + kernel + output end-to-end; layout conversion can erase kernel savings.

### Exercise 18. Batch operations and measurement units

Method A processes 1 row per invocation; Method B processes 512 rows per invocation.

**Question:** Can you compare their `ns/op` directly?

**Hint:** Not when work per operation differs. Compare equal total data and report `ns/row`, `ns/batch`, or proper throughput.

### Exercise 19. Multiple workers and a shared counter

Two threads increment a shared **`int counter`** without synchronization. It runs faster than `AtomicLong`.

**Question:** Is this a valid optimization?

**Answer:** No if accurate counting is required. Data races and lost updates break the contract; benchmark only correct implementations.

### Exercise 20. Forks not isolating the database

JMH runs three forks, each updating the same production table.

**Question:** What can go wrong?

**Hint:** Workloads and source data mutate across forks; side effects and locks skew results. Use isolated/restorable test sources or immutable read-only data.

### Exercise 21. Large error

Illustrative result:

~~~text
A = 100 ± 20 ns/op
B = 98 ± 19 ns/op
~~~

**Question:** Can you claim B is definitely faster?

**Hint:** Not enough strong evidence. Check dispersion, more forks, environment, and precision; never pick the best single run.

### Exercise 22. Unstable warmup

Measurement scores keep dropping: 200, 190, 180, 170, 160 ns/op.

**Question:** What should be checked?

**Hint:** Insufficient warm-up, ongoing JIT changes, shifting data/caches, or thermal/noise effects. Never take only the final score as the main result.

### Exercise 23. Measuring GC separately

A team enables a heavy profiler and gets slower time scores than an unprofiled benchmark.

**Question:** Should you compare one profiled score against one unprofiled score in A/B?

**Hint:** Unfair. Measure baseline in the same mode, and run profiling separately to diagnose causes.

### Exercise 24. SIMD does not speed up automatically

A vectorized implementation runs slower than a `for` loop on 12 elements.

**Question:** What causes are worth considering?

**Hint:** Setup, masks/tails, branches, invocation overhead, and the JIT already optimizing the scalar loop; test larger N and profile execution.

### Exercise 25. Amdahl

A kernel takes 20% of application time and is sped up 2×.

**Question:** Under Amdahl's law, how much does overall speed increase?

**Answer:** \(1/(0{,}8+0{,}2/2)=1/0{,}9\approx1{,}11\times\), assuming everything else stays constant.

### Exercise 26. True cold startup

A CLI runs once to transform a small file, yet the team only runs **Mode.AverageTime** with long warm-up.

**Question:** Have they measured the real user experience?

**Hint:** Likely not. For short-lived CLIs, benchmark process launch through completion, including class loading/setup/I/O; steady-state is only one piece.

### Exercise 27. CPU scaling

A laptop benchmark runs plugged in for A and on battery with CPU throttling for B.

**Question:** Can the difference be attributed to code changes?

**Answer:** No if the environment was uncontrolled. Record CPU/OS/power policy and rerun.

### Exercise 28. Publishing conclusions properly

Design a report for migrating from `List<Integer>` to `int[]` in a batch processing system.

**Hint:** State hypothesis, equivalence contract, multiple N, JMH warmup/measurement/forks, score/error/units, GC/live heap, layout conversion time, end-to-end result, maintenance risks, and a conditional decision.

## 24. Capstone lab: building an experiment matrix

Suppose a progress processing module must choose among:

- **A:** `List<Integer>` built once and read 10,000 times.
- **B:** `int[]` built once and read 10,000 times.
- **C:** data remains in `List<Integer>`, converted to `int[]` per request and read once.

### 24.1. Input data

Pick three sizes:

~~~text
N1 = 1,024
N2 = 65,536
N3 = 1,048,576
~~~

For each N, generate identical integer values matching the contract. Record seed, range, distribution, and byte footprint per representation if measuring memory.

### 24.2. Separating experiments

| Experiment | Measured path | Question answered |
|---|---|---|
| K1 | Scan prebuilt `List<Integer>` | Kernel cost on boxed data |
| K2 | Scan prebuilt `int[]` | Kernel cost on primitive data |
| C1 | Build `List<Integer>` from source | Cost of building boxed representation |
| C2 | Build `int[]` from `List<Integer>` | Layout conversion cost |
| E1 | Build/convert → scan 10,000 times | Net benefit over many reuses |
| E2 | Convert → scan once | Net benefit for single-use paths |

**K1 and K2** fit the benchmark in section 10. **C1/C2/E1/E2** require separate benchmarks with explicit boundaries and data/GC checks.

### 24.3. Hypothesis and criteria

A possible hypothesis:

> If `int[]` is reused many times, layout conversion cost can be amortized; if used only once, conversion cost may outweigh scan gains.

Run multiple forks with adequate warm-up, record scores/errors, and check memory budgets. Then evaluate actual system needs:

- Convert once, scan 10,000 times?
- Or scan once per request?
- Are nullable values or generic APIs required?
- Who owns the arrays and when are they freed?

### 24.4. Deliverables

1. JMH source code and operation description.
2. Results table by N and variant.
3. JVM/CPU/configuration plus fork and iteration counts.
4. Correctness test suite on the same data sequences.
5. One measurement combining conversion + kernel cost.
6. Conditional conclusion and scenarios where migrating to `int[]` should be avoided.

Never fabricate “X% faster” numbers without actually running the benchmarks on a real environment.

## Summary

**JMH brings discipline to Java microbenchmarking** by separating **runtime startup, warm-up, and measurement** phases, and repeating trials across **multiple JVM forks**. **Warmup iterations** reduce startup/JIT impact on steady-state scores, without guaranteeing all noise disappears. **Measurement iterations** provide repeated readings within one runtime; **forks** launch fresh JVM processes to observe cross-run variance. **Threads** represent concurrency, distinct from forks.

For meaningful benchmarks, clearly define an **operation**, consume outputs to prevent dead-code elimination, prepare representative inputs, maintain correctness, and compare within matching modes and units. An **ns/op** score for scanning a whole array is not `ns/element`. **@Setup**, allocations, GC, caches, CPU scaling, profilers, and input distributions can all shift results; differences smaller than noise do not justify declaring a clear winner.

In **DATA_ORIENTED_PROGRAMMING**, JMH helps test focused hypotheses on **AoS/SoA, wrappers vs. primitives, chunk sizes, ECS, or SIMD**. Yet layout conversion, parsing, ORM/JDBC, I/O, synchronization, and publication can dominate end-to-end cost. **Measure the right work, warm up adequately, repeat across rounds and JVM forks, record conditions, interpret uncertainty, and adopt optimizations only when the full pipeline stays correct and genuinely improves.**
