# Java 11 — Comparing Allocation, Throughput, and Latency After Warm-Up

**Topic:** Java 11 → **Testing and Optimization**. This lesson explains how to design and execute a repeatable comparison between **heap allocation per operation (allocation, B/op)**, **throughput (ops/s)**, and **latency (ns/op; p50/p95/p99)** *after warm-up*. One approach can allocate fewer bytes per operation yet still generate **more MB/s** if throughput rises sharply. Therefore, no single number is enough to declare something "well optimized".

**Knowledge scope:** Content uses measurement methods and tools **still applicable today**: Java 11, `System.nanoTime()`, `com.sun.management.ThreadMXBean` (when supported by the JVM), JMH 1.37, JFR, Unified JVM Logging, and guarded load tests. Do not use Java APIs introduced only in newer JDKs in `--release 11` examples, and do not recommend legacy GC profiling flags/methods. JMH 1.37 is the public version verified for the example; if upgrading JMH, re-verify compatibility and re-run measurements.

**Goal:** You will learn to distinguish the three metrics, define the `op` unit, warm up both baseline and candidate, verify equivalent outputs, measure each metric appropriately, run multiple iterations/forks, interpret JMH results, recognize timer resolution and coordinated omission, build uncertainty-aware tables, and decide whether an optimization should ship based on real request impact.

## 1. Three Goals That Are Not Synonymous

Suppose a service formats ticket codes from integers 0–9999 as `TKT-0000` through `TKT-9999`. We can implement this using `String.format` or a zero-padding `StringBuilder`. Both perform **the same task**, yet allocate different numbers of objects and use different CPU cycles.

Three corresponding questions:

| Metric | Question | Common Units | Desired Direction |
| --- | --- | --- | --- |
| **Allocation per op** | How many heap bytes does each ticket cause the JVM to allocate? | `B/op` or `B/ticket`. | As low as possible without sacrificing functionality. |
| **Throughput** | After warm-up, how many tickets per second can one worker/JVM process? | `ops/s`. | Higher under identical conditions when aligned with need. |
| **Latency** | How long does creating one ticket take? What does the tail look like? | `ns/op`, `µs/op`, p50/p95/p99. | Lower, especially tail latency on real workloads. |

**Do not infer "50% lower B/op doubles throughput".** Allocation may not be the bottleneck: programs also spend time on CPU, cache misses, synchronization/locks, I/O, GC, and serialization. Likewise, higher throughput does not guarantee lower p99 if batching or queueing changed.

### 1.1. How Are Throughput and Latency Related?

In the ideal case of **a single thread executing sequentially, one operation at a time with zero waiting**, throughput approximates the reciprocal of mean operation duration:

~~~text
ideal ops/s ≈ 1_000_000_000 / mean ns/op
~~~

However, in a service with multiple threads, queues, I/O, or batching, `ops/s` does not equal `1/p99 latency`. For example, 32 threads can sustain high throughput even while each request waits 100 ms on network I/O; queueing near saturation can drive p99 upward rapidly while throughput barely moves.

### 1.2. B/op Differs from MB/s

~~~text
allocation rate (B/s) ≈ allocated bytes/op × completed ops/s
~~~

When the candidate processes **more operations/s**, total bytes allocated per second **can rise** even as bytes/op falls. To compare GC pressure fairly between A and B, distinguish two modes:
- **Fixed arrival rate/load:** identical requested operations/s; compare allocation rate/GC and latency under the same load.
- **Maximum throughput:** each variant runs flat out; compare B/op, max throughput, and MB/s **acknowledging that work/s changed**.

Never compare MB/s between two branches at max throughput and label the lower number "more efficient per ticket"; you need `B/op`.

## 2. What Is Warm-Up, Beyond "Running a Few Times for Looks"?

Java runs with a JIT compiler that goes through class loading, interpretation, profiling, tiered compilation, deoptimization, and steady state. Warm-up executes the workload **before collecting primary samples** so initial startup and compilation costs do not skew the comparison.

~~~text
JVM start
 |-- class loading --|-- interpreted/tiered code --|-- compiled hot code ------|
        warm-up iterations                          | measurement iterations |
                                                     ^ measure only after checkpoint
~~~

**Yet warm-up does not strictly guarantee the JIT/GC has reached "steady state".** The JIT can recompile later, GC heap state shifts, CPU frequency/thermal throttling fluctuates, and background load introduces noise. Never claim steady state merely because a million iterations ran; inspect per-iteration trends and run multiple independent forks.

### 2.1. Harmonizing Warm-Up Between Baseline and Candidate

- Same input volume, distribution, and checksum/response work.
- Warm up **both** variants so the candidate does not inherit different code-cache or hot-state conditions than the baseline.
- Choose warm-up count/duration long enough to stabilize on the **target JVM**, rather than forcing 5 iterations onto every workload.
- Never fold cold-start latency into "steady-state latency"; if startup/serverless matters, **measure cold-start separately**.
- Run multiple forks or reverse A/B order across experiments to reduce order bias.
- Document the warm-up protocol explicitly; never hide discarded iterations.

## 3. Defining the Operation and Equivalence Conditions

Domain example: format ticket IDs in range **0 ≤ id ≤ 9999**. Exact output is 8 characters, prefix `TKT-`, and four zero-padded digits.

Readable baseline:

~~~java
static String baseline(int id) {
    return String.format(Locale.ROOT, "TKT-%04d", id);
}
~~~

Candidate tailored to the bounded 0–9999 domain:

~~~java
static String candidate(int id) {
    StringBuilder b = new StringBuilder(8).append("TKT-");
    if (id < 1000) b.append('0');
    if (id < 100) b.append('0');
    if (id < 10) b.append('0');
    return b.append(id).toString();
}
~~~

These two are **method snippets**; the complete program is in Section 6. The candidate does not satisfy the baseline's contract for **negative values, values above 9999, other locales, other format flags, or non-int inputs**. Therefore tests must define the official domain; never replace a general public API solely from a microbenchmark.

### 3.1. Correctness Before Performance

Compare `baseline(id).equals(candidate(id))` across all 10,000 valid IDs. Never accept a speedup that comes from skipping formatting steps, producing wrong outputs, sharing mutable buffers unsafely, or truncating data. In a real service, add unit/property/integration tests covering boundary values, encoding, validation, error paths, and downstream serialization.

### 3.2. Choosing the Right Denominator

One JMH invocation in this lesson builds **one ticket** → `B/op` equals `B/ticket`. If another benchmark processes a batch of 100 tickets per invocation, `gc.alloc.rate.norm` is **B/batch**; divide by 100 to get B/ticket. Never confuse a benchmark's `B/op` with an endpoint's `B/request` when the endpoint also executes routing, DB calls, logging, and response serialization.

## 4. Setting Up a Controlled Comparison

| Factor | Baseline A | Candidate B | Rule |
| --- | --- | --- | --- |
| Work | `String.format(Locale.ROOT, "TKT-%04d", id)` | Equivalent zero-padded `StringBuilder` | Change only the implementation. |
| Input | IDs 0–9999 | Same IDs and distribution | Keep workload mix identical. |
| Output | `TKT-0000`…`TKT-9999` | Exact match for every ID | Assert before measuring. |
| JDK/VM | Same vendor/version and flags | Same | Record `java -version`. |
| Heap/GC | Same `-Xms/-Xmx`/collector when set | Same | Compare GC pressure on equal footing. |
| Warm-up | Enabled, iterations logged | Same | Exclude warm-up from main results. |
| Repetitions | Multiple windows and JVM forks | Equivalent | Estimate variance/noise. |
| Metrics | B/op, ops/s, p50/p95/p99 | Same definitions | Never change units/denominators. |
| Guardrails | Correctness, memory, CPU, p99, error rate | Same | Never sacrifice guardrails for one pretty metric. |

**Pre-register a decision gate**, for example: cut allocation by at least 15%; throughput must not drop over 5%; p99 must not rise over 5% at production load; behavior strictly equivalent. These numbers are **illustrative thresholds only**—define them from system SLOs/costs before running, and never move goalposts after seeing results.

## 5. Measuring the Metrics in Java 11

### 5.1. Allocation: `ThreadMXBean`

`com.sun.management.ThreadMXBean` in module `jdk.management` exposes `getThreadAllocatedBytes(long id)`: approximate **heap bytes allocated by the specified thread**. Take the difference of two readings:

~~~java
long threadId = Thread.currentThread().getId();
long before = meter.getThreadAllocatedBytes(threadId);
runWorkload();
long after = meter.getThreadAllocatedBytes(threadId);
long allocated = after - before;
double bytesPerOp = (double) allocated / operations;
~~~

**Illustrative snippet**: `meter` must be checked with `isThreadAllocatedMemorySupported()` and enabled via `setThreadAllocatedMemoryEnabled(true)` if needed. `getThreadAllocatedBytes` can return **-1** if unsupported, disabled, or the thread exited; report **N/A/UNSUPPORTED** instead of substituting `0 B/op`.

This measures **allocated bytes**, not heap used, live/retained heap, or process RSS. It does not automatically capture allocations on other worker threads. Do not use `Thread.currentThread().threadId()` (a newer-JDK API) in code targeting Java 11; use `getId()`.

### 5.2. Throughput: Operations / Elapsed Time

~~~java
long t0 = System.nanoTime();
long checksum = 0;
for (int i = 0; i < operations; i++) {
    checksum += compute(i).hashCode();
}
long elapsedNanos = System.nanoTime() - t0;
double opsPerSec = operations * 1_000_000_000.0 / elapsedNanos;
~~~

Illustrative snippet. `System.nanoTime()` measures **elapsed duration** within the same process—not CPU time and not a calendar timestamp. On tiny workloads, timer overhead and JIT noise dominate; measure **adequately sized batches** after warm-up.

### 5.3. Latency: Per-Operation and Percentiles

Given latency samples `l_1, ..., l_n`, we can sort and extract p50, p95, p99 per a chosen quantile rule. However, **calling `nanoTime` before/after an ultra-fast method on Windows/test JDKs can yield a 0 ns delta** due to clock granularity/quantization. A 0 reading **does not mean a ticket took 0 physical nanoseconds**.

Distinguish accordingly:
- **Custom pilot latency samples:** reveals timer granularity and tail shape, not an authoritative benchmark.
- **JMH `Mode.SampleTime`:** harness-managed sampling yielding invocation latency distributions and p95/p99, still needing sufficient samples/forks.
- **Load-test latency:** end-to-end request duration including queueing/I/O/GC/network, measured at the protocol boundary. This is the number tied to request SLOs.

**Important warning:** p99 measured by JMH for a `StringBuilder` method call **is not an HTTP endpoint's p99**. Measure at the right scope.

## 6. Standalone Java 11 Program Measuring All Three Metrics After Warm-Up

The file **`WarmupThreeMetrics.java`** runs without Maven. It checks all 10,000 outputs, warms up both variants, measures median B/op and throughput across 7 windows (40,000 operations each), then collects 4,096 latency samples per variant to illustrate percentiles. A/B order **alternates by round**; per-operation latency numbers carry the clock-granularity caveat noted above.

~~~java
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;

public final class WarmupThreeMetrics {
    private static final int MAX_ID = 10_000;
    private static final int WARMUP_ROUNDS = 4;
    private static final int MEASURE_ROUNDS = 7;
    private static final int OPERATIONS_PER_ROUND = 40_000;
    private static final int LATENCY_SAMPLES = 4_096;
    private static volatile long sink;

    private WarmupThreeMetrics() {}

    static String baseline(int id) {
        return String.format(Locale.ROOT, "TKT-%04d", id);
    }

    static String candidate(int id) {
        StringBuilder builder = new StringBuilder(8).append("TKT-");
        if (id < 1000) builder.append('0');
        if (id < 100) builder.append('0');
        if (id < 10) builder.append('0');
        return builder.append(id).toString();
    }

    private static String format(boolean optimized, int id) {
        return optimized ? candidate(id) : baseline(id);
    }

    static void verifyEquivalent() {
        for (int id = 0; id < MAX_ID; id++) {
            String a = baseline(id);
            String b = candidate(id);
            if (!a.equals(b) || a.length() != 8 ||
                    !a.startsWith("TKT-")) {
                throw new AssertionError("Mismatch for id=" + id);
            }
        }
    }

    static final class Window {
        final long bytes;
        final long nanos;
        final long checksum;
        Window(long bytes, long nanos, long checksum) {
            this.bytes = bytes;
            this.nanos = nanos;
            this.checksum = checksum;
        }
    }

    static Window runWindow(boolean optimized, int round,
                            ThreadMXBean meter, long threadId) {
        long beforeBytes = meter == null
                ? -1 : meter.getThreadAllocatedBytes(threadId);
        long start = System.nanoTime();
        long checksum = 0;
        for (int i = 0; i < OPERATIONS_PER_ROUND; i++) {
            int id = (i * 73 + round) % MAX_ID;
            checksum += format(optimized, id).hashCode();
        }
        long nanos = System.nanoTime() - start;
        long afterBytes = meter == null
                ? -1 : meter.getThreadAllocatedBytes(threadId);
        sink = checksum;
        long allocated = beforeBytes < 0 || afterBytes < beforeBytes
                ? -1 : afterBytes - beforeBytes;
        return new Window(allocated, nanos, checksum);
    }

    private static long measureOne(boolean optimized, int id) {
        long start = System.nanoTime();
        String value = format(optimized, id);
        long nanos = System.nanoTime() - start;
        sink = value.hashCode();
        return nanos;
    }

    private static double median(double[] data) {
        double[] values = data.clone();
        Arrays.sort(values);
        return values[values.length / 2];
    }

    private static long percentile(long[] values, double quantile) {
        long[] sorted = values.clone();
        Arrays.sort(sorted);
        int index = Math.max(0,
            Math.min(sorted.length - 1,
                (int) Math.ceil(quantile * sorted.length) - 1));
        return sorted[index];
    }

    private static void reportMetric(String name, double value,
                                      String unit) {
        System.out.printf(Locale.ROOT, "%s=%.2f %s%n",
            name, value, unit);
    }

    public static void main(String[] args) {
        verifyEquivalent();

        ThreadMXBean meter = null;
        java.lang.management.ThreadMXBean platform =
            ManagementFactory.getThreadMXBean();
        if (platform instanceof ThreadMXBean) {
            ThreadMXBean available = (ThreadMXBean) platform;
            if (available.isThreadAllocatedMemorySupported()) {
                if (!available.isThreadAllocatedMemoryEnabled()) {
                    try {
                        available.setThreadAllocatedMemoryEnabled(true);
                    } catch (SecurityException | UnsupportedOperationException ex) {
                        // We can still measure throughput and sampled latency.
                    }
                }
                if (available.isThreadAllocatedMemoryEnabled()) {
                    meter = available;
                }
            }
        }
        long threadId = Thread.currentThread().getId();

        for (int i = 0; i < WARMUP_ROUNDS; i++) {
            // Warm up both implementations with identical input sets.
            Window a = runWindow(false, i, meter, threadId);
            Window b = runWindow(true, i, meter, threadId);
            if (a.checksum != b.checksum) {
                throw new AssertionError("Warm-up result mismatch");
            }
        }

        double[] baseBytes = new double[MEASURE_ROUNDS];
        double[] optBytes = new double[MEASURE_ROUNDS];
        double[] baseThroughput = new double[MEASURE_ROUNDS];
        double[] optThroughput = new double[MEASURE_ROUNDS];

        for (int round = 0; round < MEASURE_ROUNDS; round++) {
            boolean optimizedFirst = (round & 1) == 1;
            Window first = runWindow(optimizedFirst, round, meter, threadId);
            Window second = runWindow(!optimizedFirst, round, meter, threadId);
            if (first.checksum != second.checksum) {
                throw new AssertionError("Measurement result mismatch");
            }
            Window base = optimizedFirst ? second : first;
            Window opt = optimizedFirst ? first : second;
            baseBytes[round] = base.bytes < 0
                ? Double.NaN : (double) base.bytes / OPERATIONS_PER_ROUND;
            optBytes[round] = opt.bytes < 0
                ? Double.NaN : (double) opt.bytes / OPERATIONS_PER_ROUND;
            baseThroughput[round] = 1_000_000_000.0 *
                OPERATIONS_PER_ROUND / base.nanos;
            optThroughput[round] = 1_000_000_000.0 *
                OPERATIONS_PER_ROUND / opt.nanos;
        }

        long[] baseLatency = new long[LATENCY_SAMPLES];
        long[] optLatency = new long[LATENCY_SAMPLES];
        for (int i = 0; i < LATENCY_SAMPLES; i++) {
            int id = (i * 73) % MAX_ID;
            if ((i & 1) == 0) {
                baseLatency[i] = measureOne(false, id);
                optLatency[i] = measureOne(true, id);
            } else {
                optLatency[i] = measureOne(true, id);
                baseLatency[i] = measureOne(false, id);
            }
        }

        System.out.println("correctness.all.10000.ids=true");
        System.out.println("warmup.rounds.per.variant=" + WARMUP_ROUNDS);
        System.out.println("measure.rounds.per.variant=" + MEASURE_ROUNDS);
        System.out.println("operations.per.round=" + OPERATIONS_PER_ROUND);
        System.out.println("latency.samples.per.variant=" + LATENCY_SAMPLES);
        System.out.println("allocation.meter.available=" + (meter != null));
        if (meter != null) {
            reportMetric("baseline.median.bytes.per.op",
                median(baseBytes), "B/op");
            reportMetric("candidate.median.bytes.per.op",
                median(optBytes), "B/op");
        }
        reportMetric("baseline.median.throughput",
            median(baseThroughput), "ops/s");
        reportMetric("candidate.median.throughput",
            median(optThroughput), "ops/s");
        System.out.println("baseline.sample.p50.ns=" +
            percentile(baseLatency, .50));
        System.out.println("baseline.sample.p95.ns=" +
            percentile(baseLatency, .95));
        System.out.println("baseline.sample.p99.ns=" +
            percentile(baseLatency, .99));
        System.out.println("candidate.sample.p50.ns=" +
            percentile(optLatency, .50));
        System.out.println("candidate.sample.p95.ns=" +
            percentile(optLatency, .95));
        System.out.println("candidate.sample.p99.ns=" +
            percentile(optLatency, .99));
        System.out.println("pilot.metrics.are.not.production.sla=true");
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 -encoding UTF-8 WarmupThreeMetrics.java
java WarmupThreeMetrics
~~~

**Actual stdout observed on Zulu OpenJDK 24.0.2:**

~~~text
correctness.all.10000.ids=true
warmup.rounds.per.variant=4
measure.rounds.per.variant=7
operations.per.round=40000
latency.samples.per.variant=4096
allocation.meter.available=true
baseline.median.bytes.per.op=461.08 B/op
candidate.median.bytes.per.op=96.00 B/op
baseline.median.throughput=7217610.97 ops/s
candidate.median.throughput=32291918.95 ops/s
baseline.sample.p50.ns=100
baseline.sample.p95.ns=400
baseline.sample.p99.ns=800
candidate.sample.p50.ns=0
candidate.sample.p95.ns=100
candidate.sample.p99.ns=200
pilot.metrics.are.not.production.sla=true
~~~

**Important:** Metric lines are **not invariant expected stdout**; numbers vary with JDK, OS, JIT, GC, CPU scheduling, clock granularity, and workload. `candidate.sample.p50.ns=0` directly demonstrates **insufficient clock resolution to time individual fast calls**, not that the real operation has zero latency. If the JVM does not support the meter, the code still measures throughput/latency and prints `allocation.meter.available=false`; the B/op lines are omitted instead of fabricating 0.

**Testing performed:** The file was compiled with `javac --release 11` and run **three times** on JDK 24. Across those three runs, median allocation stayed stable around `461.08 B/op` vs `96.00 B/op`, whereas throughput for the same variant fluctuated significantly—precisely why multiple independent forks are required and a single run must never be cited for production speed claims. An actual Java 11 runtime was not tested in this pass.

### 6.1. Why Are `volatile sink` and Checksums Used?

To prevent the benchmark from accidentally timing a method eliminated by the JIT because its result goes unused, the program consumes `String.hashCode()` and writes the sum to `volatile sink`. Checking every ID from 0 to 9999 and matching checksums across measurement windows ensures both variants did equivalent work.

Even so, this is **not an optimal benchmark harness**: `hashCode()` inside the throughput loop adds overhead and the JIT may inline/optimize differently. Treat it as a **readable, zero-dependency pilot**, and use JMH for decisive numbers.

### 6.2. Why Measure Throughput and Latency in Two Phases?

Inserting `System.nanoTime()` around **every** operation contaminates throughput with timer overhead; thus the code measures throughput over a **batch window**, followed by a per-call timestamping phase to illustrate latency distribution. The two phases carry different instrumentation overhead and **must not be multiplied/divided as though they measured the same workload**.

In apps with multiple threads, queues, or I/O, a main-thread pilot **does not capture request-level end-to-end latency**. Load test at the actual endpoint boundary.

## 7. A More Rigorous Measurement Tool: JMH

[JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh) is the OpenJDK toolkit for writing and running Java microbenchmarks with **warm-up, measurement iterations, multiple JVM forks, result consumption, benchmark modes, and profilers**. It can:
- measure `Mode.Throughput` → ops/s;
- measure `Mode.SampleTime` → time distribution of *benchmark invocations*, including percentiles;
- use `-prof gc` to report `gc.alloc.rate.norm` (B/op), `gc.alloc.rate`, and GC count/time;
- export JSON results preserving JVM/flags config, samples, and error estimates.

**JMH does not by default measure HTTP request latency.** It measures the method invocation defined in `@Benchmark`. Never call a JMH p99 an endpoint p99.

### 7.1. Distinguishing JMH Modes

| Mode | Answers What? | Caveat |
| --- | --- | --- |
| `Throughput` | Ops / time unit. | Usually `ops/s`; max throughput is not fixed-load latency. |
| `AverageTime` | Mean time per operation. | Can hide tail latency. |
| `SampleTime` | Randomly sampled elapsed times of invocations. | Reports percentiles; sampling does not record every invocation. |
| `SingleShotTime` | Time of a single invocation; useful for cold-start/init. | Different question from post-warm-up steady state. |

Per JMH docs, `SampleTime` uses dynamically adjusted sampling frequencies and does not guarantee recording every operation. On very fast cases, timer granularity can still produce a 0 ns p50. Thus **never use a single nanosecond p50/p99 reading to claim request tail latency**.

## 8. Complete JMH Source: Throughput and Sample Latency

Create the layout:

~~~text
ticket-jmh/
  pom.xml
  src/main/java/bench/TicketIdJmh.java
~~~

**File `src/main/java/bench/TicketIdJmh.java`:**

~~~java
package bench;

import java.util.Locale;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@Warmup(iterations = 4, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class TicketIdJmh {
    private int nextId;

    @Setup(Level.Iteration)
    public void reset() {
        nextId = 0;
    }

    private int id() {
        int value = nextId++;
        if (nextId == 10_000) nextId = 0;
        return value;
    }

    private String baseline() {
        return String.format(Locale.ROOT, "TKT-%04d", id());
    }

    private String candidate() {
        int value = id();
        StringBuilder b = new StringBuilder(8).append("TKT-");
        if (value < 1000) b.append('0');
        if (value < 100) b.append('0');
        if (value < 10) b.append('0');
        return b.append(value).toString();
    }

    @Benchmark
    @BenchmarkMode(Mode.Throughput)
    @OutputTimeUnit(TimeUnit.SECONDS)
    public String baselineThroughput() { return baseline(); }

    @Benchmark
    @BenchmarkMode(Mode.Throughput)
    @OutputTimeUnit(TimeUnit.SECONDS)
    public String candidateThroughput() { return candidate(); }

    @Benchmark
    @BenchmarkMode(Mode.SampleTime)
    @OutputTimeUnit(TimeUnit.NANOSECONDS)
    public String baselineLatency() { return baseline(); }

    @Benchmark
    @BenchmarkMode(Mode.SampleTime)
    @OutputTimeUnit(TimeUnit.NANOSECONDS)
    public String candidateLatency() { return candidate(); }
}
~~~

**Key points:**
- `@State(Scope.Thread)` gives each benchmark thread its own state; never share an unguarded mutable counter across threads.
- `id()` cycles 0..9999 repeatedly, matching the domain tested in the standalone example.
- `@Setup(Level.Iteration)` resets the cursor so iterations start from the same logical state.
- Methods return `String` so JMH consumes the result via the harness; avoid unobservable void methods.
- The two throughput methods use `TimeUnit.SECONDS`; the two sample-time methods use `NANOSECONDS`. Never mix `ops/s` and `ns/op` reports.
- `@Fork(3)`/`@Warmup`/`@Measurement` provide meaningful defaults, though CLI flags can override them.
- JMH includes the `id()` state cost in the benchmark. To isolate formatter cost without state overhead, add a control benchmark to measure that overhead—otherwise remember it is part of the defined measurement.

## 9. Verified Maven POM for Building JMH

**File `pom.xml`:** uses JMH 1.37 and the matching annotation processor. This is **a separate benchmark project**, not a runtime dependency of the server app.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>edu.example</groupId>
  <artifactId>ticket-jmh</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>11</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.openjdk.jmh</groupId>
      <artifactId>jmh-core</artifactId>
      <version>1.37</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
        <configuration>
          <release>11</release>
          <annotationProcessorPaths>
            <path>
              <groupId>org.openjdk.jmh</groupId>
              <artifactId>jmh-generator-annprocess</artifactId>
              <version>1.37</version>
            </path>
          </annotationProcessorPaths>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.6.2</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <finalName>benchmarks</finalName>
              <createDependencyReducedPom>false</createDependencyReducedPom>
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

**Build and run commands:**

~~~bash
mvn -q -DskipTests package
java -jar target/benchmarks.jar -l
java -jar target/benchmarks.jar 'bench.TicketIdJmh.*' \
  -f 3 -wi 5 -i 7 -w 1s -r 1s \
  -prof gc -rf json -rff results.json
~~~

After `package`, `target/benchmarks.jar` is an executable JMH JAR. The second command lists the 4 benchmarks. The last runs **multiple forks and iterations** for a more rigorous evaluation with JSON output; `-f 3 -wi 5 -i 7 -w 1s -r 1s` is only a starting config—adjust to JIT stabilization time, resources, and real noise.

**Practical QA:** `pom.xml` and `TicketIdJmh.java` were built offline with Maven (cached artifacts) with `maven-compiler-plugin` targeting `release 11`; `target/benchmarks.jar` ran and listed all 4 benchmarks. No learning repository files were modified; the build ran in a temp directory.

### 9.1. Short Smoke Test Differs from Conclusive Benchmarks

To quickly confirm the harness works:

~~~bash
java -jar target/benchmarks.jar 'bench.TicketIdJmh.*' \
  -f 1 -wi 1 -i 2 -w 200ms -r 200ms \
  -prof gc -rf json -rff quick-results.json
~~~

**Use smoke tests only to verify code/harness, never as publishable benchmark numbers.** One fork, one short warm-up iteration, and two 200 ms measurement windows cannot represent JVM/CPU/GC states. The numbers below came from a **smoke test command** on Zulu OpenJDK 24.0.2—not SLO results or cross-environment statistical proof.

## 10. JMH Smoke Test Results and Reading All Three Metrics Right

| Metric (JMH 1.37; 1 fork; 2×200ms) | Baseline `String.format` | Candidate `StringBuilder` | Interpretation |
| --- | ---: | ---: | --- |
| **Throughput** | 10,101,291 ops/s | 71,032,265 ops/s | Candidate handles more calls/s in the short run. |
| **Normalized allocation** | 437.089 B/op | 96.000 B/op | Candidate allocates fewer bytes/call. |
| **Aggregate allocation rate** | 4,206.415 MB/sec | 6,497.037 MB/sec | Candidate creates more bytes/s due to huge ops/s. |
| **SampleTime mean** | 129.878 ns/op | 68.463 ns/op | JMH sample value, not HTTP latency. |
| **SampleTime p50** | 100 ns/op | ~0 ns/op | Candidate sits near clock resolution limit, not "zero time". |
| **SampleTime p95** | 200 ns/op | 100 ns/op | Sampling carries uncertainty; not an SLO p95. |
| **SampleTime p99** | 491 ns/op | 200 ns/op | Single smoke test; never treat as product p99. |

**Two core observations:**

**(A) B/op dropped and throughput jumped — yet MB/s rose.** This is completely logical. Baseline used ~437 B/op at 10.1M ops/s; candidate used 96 B/op at 71M ops/s. Total heap bytes allocated per second by the candidate can be higher even though each ticket is far more efficient. Under a **fixed 1M ops/s arrival load**, rough allocation rate is ~437 MB/s baseline vs. ~96 MB/s candidate (decimal units), though actual GC pressure still depends on collector, object lifetimes, and heap size.

**(B) Some p50 values read 0 ns due to timer quantization.** Never write "candidate has zero latency". On ultra-fast tasks, even JMH `SampleTime` hits clock-resolution limits; evaluating API p99 requires load testing across the real boundary with adequate duration and proper measurement.

### 10.1. Why Did `B/op` in the Pilot Differ from JMH?

The pilot reported ~`461.08 B/op` for baseline, while the JMH throughput profiler reported ~`437.089 B/op`. The two harnesses did not run the exact same **instruction path**: the pilot invoked `String.hashCode()`/checksum inside batches, whereas JMH returned `String` for the harness to consume. Overhead, code shape, JIT inlining/escape analysis, method invocation, and sampling/counters differ. **Never cherry-pick the prettier number to replace the other's result**; record benchmark name, implementation, and conditions.

### 10.2. Meaning of JMH `-prof gc`

- `gc.alloc.rate.norm`: allocated bytes **normalized per benchmark invocation**, typically B/op.
- `gc.alloc.rate`: allocation rate per second at the actual invocation rate; can rise when throughput rises.
- `gc.count` and `gc.time`: observed GC counts/pause durations; never infer request p99 from them.
- Counter precision and availability depend on VM/implementation; inspect headers/metadata and errors in output.
- `SampleTime` includes `:p0.50`, `:p0.95`, `:p0.99` lines, yet sample count and resolution must still be sufficient before drawing conclusions.

On JDK 24, JMH 1.37 can print warnings related to `sun.misc.Unsafe`. In this test run the harness still built and ran; warnings are a **compatibility signal** to watch on modern runtimes, not an invitation for applications to use `Unsafe` or rely on internal APIs.

## 11. Decision Making from Allocation + Throughput + Latency

Depending on product goals, an optimization may be accepted or rejected even when B/op drops:

| Case | Allocation | Throughput | Latency | Conclusion |
| --- | --- | --- | --- | --- |
| A | B/op drops clearly | Unchanged or higher | p99 does not rise | Strong optimization candidate; run real load test. |
| B | B/op drops | Rises | p99 rises 30% | May breach SLA; not acceptable yet. |
| C | B/op unchanged | Rises 5% | p99 drops | Beneficial elsewhere, yet cannot claim allocation reduction. |
| D | B/op drops 80% | Throughput drops 40% | Unchanged | Trade-off requires re-evaluation. |
| E | B/op drops | Rises at max load | MB/s rises | Expected; compare fixed-load GC to check traffic pressure. |
| F | B/op drops | Unchanged | Memory retention/RSS rises | Watch out for caches/object pooling/leaks. |

**Rule:** report **absolute delta + relative delta** with units. If baseline is 437 B/op and candidate is 96 B/op, that is a reduction of ~341 B/op and ~78%. Never write "GC pauses dropped 78%" without measuring GC. If throughput multiplied in a smoke test, never claim that speedup for the live endpoint.

### 11.1. Load Setup to Verify Production Impact

A formatter microbenchmark excludes HTTP server, JSON, network, database, authentication, queue wait, and blocking I/O. To verify whether users see faster responses:
1. Run baseline/candidate on production-like staging.
2. Keep **arrival rate and request mix identical**, with identical connection reuse, warm-up, heap/GC.
3. Measure total endpoint latency from the exact boundary, including queue wait.
4. Monitor p50/p95/p99, error rate, throughput, saturation, CPU, RSS, GC/JFR.
5. Verify the load generator avoids **coordinated omission** (a client waiting for each response before sending the next hides latency spikes when the service stalls).
6. Repeat at low, medium, and near-saturation load; run max-throughput tests as **a separate experiment**.

## 12. Why Keep Environment and JVM Flags Identical?

Two benchmarks compare fairly only under equivalent conditions:
- JDK vendor, version, and build; optimizations differ across Java 11, 17, 21, 25, or 27.
- Heap/GC flags `-Xms`, `-Xmx`, collector, active processor count, container quotas.
- OS power plan, CPU governor, thermal state, noisy neighbors, and CPU affinity/pinning if needed.
- JFR/GC logging/profiler config: enable identically on both A and B.
- Threads/concurrency, batch sizes, string locale, input distribution, and outputs.
- Build compiler, code hash, and classpath; never leave extra debug/logging in one variant.
- Warm-up duration, measurement mode, forks, and timer units.

**Compiling `--release 11` does not mean you tested on a Java 11 runtime.** The programs here compiled targeting 11 and ran on JDK 24. For systems deployed on JDK 11, run CI/staging on a **real JDK 11 runtime** rather than extrapolating JVM 24 numbers.

## 13. Tracking Changes Across Warm-Up and Verifying Steady State

Discarding warm-up properly means measuring after preparation, not cherry-picking the fastest iteration. JMH logs each warm-up and measurement iteration so you can spot:
- Speed climbing steadily because compilation is still ongoing.
- Throughput decaying from thermal throttling or GC pressure.
- B/op shifting due to re-optimized escape analysis/inlining code shapes.
- GC heap state differing across measurement windows.
- One fork acting as a large outlier compared to other forks.

If trends have not stabilized, extend warm-up duration/trial length rather than **cherry-picking a single best window**. Use JFR/JDK Mission Control to inspect JIT compilations, GC, and allocation hotspots within your overhead budget.

### 13.1. Do Not Confuse "Warm JVM" with "Warm Application Cache"

JIT warm-up, class loading, database connection pools, HTTP/TLS handshakes, caches, and OS page cache are **different kinds of warm-up**. Warming up an ID-formatting method does not warm DB pools or networks. For service-level benchmarks, explicitly specify cache preloading, consumer startup, and traffic state synchronization.

### 13.2. Measure Cold-Start Separately When Required

Serverless functions or short-lived jobs can suffer large startup latency. Use `Mode.SingleShotTime` or end-to-end startup tests for cold-start questions; never blend cold-start into steady-state p95 when measuring warm performance, nor cite steady-state to dismiss startup problems.

## 14. Statistics: How Many Samples Are Enough?

No single iteration/fork count fits every workload. Measurements inside one JVM fork are **not fully independent**: they share JIT state, heap state, OS scheduling, and CPU temperature. Therefore:
- Run **multiple independent forks** per variant, warming up each fork.
- Save raw results per fork/iteration, not just a summary mean/score.
- Alternate A/B run order across experiments or use controlled crossover designs.
- Report effect size and uncertainty intervals (CI or cross-fork distribution), not just `% change`.
- For p99, collect **sufficient tail samples** and check timer resolution; p99 from 100 samples is very noisy.
- Never bootstrap individual operations within the same process pretending they are independent if they share contention/GC; bootstrap at the fork/trial level if appropriate.
- Pre-register **practical significance** decision gates before running; do not rely solely on p-values.

JMH reports score error estimates, yet a smoke test with 1 fork and 2 windows **yields low statistical confidence**. Re-run proper multi-fork benchmarks rather than quoting the best/worst row.

## 15. Why Microbenchmark Latency Sampling Is Not Request p99

Under light load, a fast `StringBuilder` call can take tens of nanoseconds while the timer ticks in ~100 ns quanta, making `p50≈0`. In an HTTP service, user experience also covers routing, I/O, database, queueing, JSON serialization, retries, GC, and network. Hence:
- **JMH `SampleTime` p99** is the p99 of sampled method invocations inside the harness.
- **Service p99** is end-to-end request latency at a defined protocol boundary across real/simulated requests at a given arrival rate.
- **GC pause p99** is the GC pause distribution—a different denominator.
- **Thread CPU time** omits wall-clock waiting/network I/O.
- **Latency under load** depends on queueing and cannot be inferred from peak throughput alone.

When a closed-loop load generator waits for each response before sending the next request, it naturally slows down when the server stalls, omitting delays that real users would experience—**coordinated omission**. Use open-loop/constant-arrival load or proper compensation, reporting actual arrival rate, completions, timeouts, and errors.

## 16. Measuring Allocation with JFR and GC Logs

Java 11 provides Java Flight Recorder (`jdk.jfr`) and JDK Mission Control to pinpoint allocation hotspots and GC behavior. JFR events like `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` reveal allocating classes and call stacks, yet **do not emit one event per object**. Never equate **JFR allocation event count = exact object count**.

To inspect GC in a Java 11 workload:

~~~bash
java -Xms512m -Xmx512m \
  '-Xlog:gc*:file=gc.log:time,uptime,level,tags' \
  WarmupThreeMetrics
~~~

This is an **illustrative command** requiring a HotSpot JDK supporting Unified Logging and suitable heap sizing. `-Xlog` is current since JDK 9 and works on Java 11; avoid legacy GC logging flags in new docs. Compare baseline/candidate under identical logging configs. Fewer **GC counts alone** do not prove lower B/op if heap state, collector, or load also changed.

**Limitation:** JMH `-prof gc` adds B/op and GC count/time to benchmarks, yet introduces profiler overhead. For service p99 analysis, capture JFR in short controlled windows alongside load tests rather than leaving heavy profiling on all day. Mind retention and privacy, since `.jfr` files record class/stack/thread names and potentially sensitive custom fields.

## 17. Building a Decision-Ready Results Table

This table separates **actually measured results** from **items still needing measurement**:

| Item | Status | Details |
| --- | --- | --- |
| Problem | Defined | Ticket ID 0–9999 → string `TKT-0000`…`TKT-9999`. |
| Correctness | **PASS (verified)** | All 10,000 IDs match identically across both variants. |
| Pilot B/op | **Measured on JDK 24** | ~461.08 vs. 96.00 B/op in local pilot. |
| Pilot throughput | **Measured on JDK 24** | Varied across runs; one run showed 7.22M vs. 32.29M ops/s. |
| Pilot p50/p95/p99 | **Measured, low resolution** | Candidate p50 can read 0 ns; does not mean zero latency. |
| JMH Maven build | **PASS** | `release 11`, JMH 1.37, 4 benchmarks built and runnable. |
| JMH B/op | **Measured in smoke test** | ~437.089 vs. 96.000 B/op. |
| JMH throughput | **Measured in smoke test** | ~10.10M vs. 71.03M ops/s. |
| JMH sampling | **Measured in smoke test** | p95 ~200 vs. 100 ns/op; p99 ~491 vs. 200 ns/op. |
| Credible multi-fork JMH run | **Not yet run** | Needed with full iterations/forks for performance decisions. |
| Production p99/throughput | **Not yet measured** | Needs endpoint load test under realistic traffic. |
| JVM 11 runtime test | **Not yet run** | Only compiled `--release 11` and run on JDK 24 so far. |
| Production rollout decision | **Insufficient evidence** | Strong candidate; complete guardrails first. |

**Conclusion within tested scope:** `StringBuilder` clearly lowers B/op on the tested JVM and achieved strong throughput in short runs; however, **you cannot promise** production p99, GC time, or cost will fall proportionally. Nor can a 1-fork × 200 ms JMH smoke test be called a "full benchmark".

## 18. Common Mistakes When Comparing the Three Metrics

| Mistake | Harm | Fix |
| --- | --- | --- |
| Measuring immediately after JVM startup | Class loading/JIT noise | Separate warm-up; discard warm-up samples. |
| Always running baseline before candidate | Order bias and cache/JIT state | Alternate order; independent forks. |
| Comparing code with differing outputs | "Optimization" by doing less work | Assert correctness before measuring. |
| Benchmark ignores return values | JIT dead-code elimination | Return result / Blackhole / proper `volatile` sink. |
| Using `Runtime.freeMemory` for B/op | Confuses retained heap/GC with allocation | MXBean / JMH `gc.alloc.rate.norm`. |
| Reading `getThreadAllocatedBytes` on wrong thread | Misses worker thread allocations | Scope accurately; use profilers/attribution. |
| Ignoring unsupported/-1 returns | Reports fake 0 B/op | Report N/A; check capability. |
| Using single-call `nanoTime` on fast ops | p50=0 or extreme noise | JMH `SampleTime`/batch timing; document clock limits. |
| Equating JMH p99 with HTTP p99 | Wrong measurement boundary | Load test at request boundary. |
| Comparing `B/op` with `MB/s` ignoring throughput | Inverted/wrong conclusions | `B/s = B/op × ops/s`. |
| Comparing max-throughput ops/s to infer fixed-load GC | Different workload rates | Compare at identical arrival rate. |
| Confusing `gc.alloc.rate.norm` B/batch with B/item | Wrong denominator | Document invocation scope and normalize. |
| Too-short warm-up | JIT still compiling mid-measurement | Inspect trends; extend warm-up. |
| Only 1 fork/iteration | No cross-process variance estimate | Multiple forks/trials. |
| Computing p99 from tiny samples | Unstable tail estimates | Collect sufficient samples; report uncertainty. |
| Putting un-synced mutable counter in `Scope.Benchmark` | Contention/races distort test | Use `Scope.Thread` for thread-local microbenchmarks. |
| Enabling JFR only on candidate | Skewed instrumentation overhead | Match profiler config or isolate profiling runs. |
| Lower B/op via unbounded caching | Retained heap/RSS grows or leaks | Heap/RSS/GC guardrails. |
| Using fewer GC counts as proof of lower B/op | Collector policy/heap state differs | Measure allocated bytes directly. |
| Applying JDK 24 numbers to Java 11 runtime | JIT/object layout differ | Run CI on actual JDK 11. |
| Using legacy APIs/flags in new READMEs | Hard to reproduce on current JDKs | Java 11 APIs + JMH + Unified Logging. |
| Discarding raw results/VM flags | Unreviewable and non-reproducible | Save JSON, commit SHA, JVM/OS info, scripts. |
| Ignoring endpoint load saturation | Throughput rises while tail latency breaks | Test across load levels and observe queueing. |

## 19. Practice Exercises and Analytical Questions

**Exercise 1 — Three metrics:** Baseline 400 B/op, 5M ops/s; candidate 100 B/op, 30M ops/s. By what % did B/op drop, and how did total B/s change? **Hint:** 75% B/op reduction; baseline 2B B/s vs. candidate 3B B/s — total allocation/s rose 50% at peak throughput.

**Exercise 2 — Fixed load:** At a fixed 1M requests/s with Exercise 1's numbers, estimate allocated B/s? **Hint:** 400M B/s vs. 100M B/s assuming identical code path and excluding other work.

**Exercise 3 — Warm-up:** Run `WarmupThreeMetrics` with `WARMUP_ROUNDS=0`, then 4 and 10. Why do throughput numbers shift for reasons beyond code logic? Observe individual iterations rather than a single median.

**Exercise 4 — Correctness:** Modify `candidate` to use `StringBuilder` without zero-padding. Why must `verifyEquivalent()` fail even if the candidate runs faster?

**Exercise 5 — Timer:** Pilot stdout showed `candidate.sample.p50.ns=0`. Why is this **not** a "free operation"? Design a batch or JMH `SampleTime` measurement to reduce timer call impact.

**Exercise 6 — JMH modes:** Run JMH `Throughput` and `SampleTime`, describe units and percentiles, and explain why multiplying `ops/s` by `p99` does not give thread count.

**Exercise 7 — Profiler:** Run `-prof gc`, recording `gc.alloc.rate.norm` and `gc.alloc.rate` for each variant. Explain how B/op can fall while MB/sec rises.

**Exercise 8 — Robust experiment:** Increase from 1 fork/2×200ms to 3 forks/7×1s, export JSON, and inspect dispersion. Pre-register a practical threshold beforehand.

**Exercise 9 — JVM 11:** Run on a real JDK 11 runtime (not just `--release 11`) and record B/op and ops/s without assuming JDK 24 figures.

**Exercise 10 — Batches:** Change each benchmark invocation to create 100 tickets, report `B/batch`, then normalize to `B/ticket`. Clearly note when throughput is `batches/s`.

**Exercise 11 — Concurrency:** Run with 1 and 8 JMH threads, inspecting contention/GC rate and why B/op can change. Do not rely on current-thread MXBean alone to attribute all allocations across a multi-thread request.

**Exercise 12 — Load test:** An HTTP service gains throughput while p99 rises 20% at 90% CPU. Under a gate of "p99 must not rise >5%", should the optimization be accepted? **No**, not while the gate is violated.

**Exercise 13 — Coordinated omission:** A load generator sends the next request only after receiving the previous response. During a 2-second server pause, why does it under-report latencies of requests that should have arrived during those 2 seconds?

**Exercise 14 — GC:** With a candidate having lower B/op yet much higher completed ops/s, why can GC count/time rise in a max-throughput trial?

**Exercise 15 — Report:** Build a complete table containing environment, commit SHA, JDK vendor/version, flags, warm-up, forks, input seed, B/op, ops/s, `SampleTime` p99, HTTP p99, error rate, GC and RSS, CI, and rollout decision.

## 20. Pre-Acceptance Optimization Checklist

- [ ] Clearly **define one operation**, without confusing items, batches, and requests.
- [ ] Baseline/candidate correctness verified across the full supported domain.
- [ ] Identical JDK/VM flags, heap/GC, CPU/container, data distribution, and code paths.
- [ ] Warm up both variants prior to measurement; inspect trends rather than picking the best iteration.
- [ ] Multiple independent forks and iterations, never a single smoke test.
- [ ] Measure allocation `B/op` via MXBean/JMH profiler, handling unsupported/-1.
- [ ] Measure throughput in proper `ops/s` units under identical concurrency/config.
- [ ] Measure latency with a method suited to operation scale; watch clock quantization.
- [ ] Never mistake method JMH p99 for end-to-end request p99.
- [ ] Understand that lower B/op can coincide with higher MB/s when ops/s increases.
- [ ] Run fixed-load experiments alongside max-throughput tests to compare GC pressure.
- [ ] Enforce GC/JFR/CPU/RSS/retained-heap and endpoint p95/p99 guardrails.
- [ ] Never ignore warm-up or cold-start if the workload cares about both.
- [ ] Archive raw JSON, build SHA, JVM version, flags, and units for reproducibility.
- [ ] Never claim Java 11 runtime verification solely because `javac --release 11` compiled.
- [ ] Decide rollout on correctness + effect size + uncertainty + SLOs, not a single "% faster" headline.

## 21. References and Conclusion

**Official / maintained sources:**

1. [OpenJDK — JMH Project](https://github.com/openjdk/jmh): harness introduction, project setup, and annotation processing.
2. [JMH sample — Benchmark Modes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_02_BenchmarkModes.java): `Throughput`, `AverageTime`, `SampleTime`, `SingleShotTime`.
3. [JMH sample — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java): `gc.alloc.rate.norm` and profiling overhead.
4. [JMH Mode Javadoc 1.37](https://javadoc.io/static/org.openjdk.jmh/jmh-core/1.37/org/openjdk/jmh/annotations/Mode.html): official description of benchmark modes and sampling.
5. [Maven Central — JMH Core 1.37](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core/1.37): dependency and version used in the example.
6. [Java SE 11 — `com.sun.management.ThreadMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): `getThreadAllocatedBytes`, support/enablement, and accuracy notes.
7. [Java SE 11 — `System.nanoTime`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/System.html#nanoTime()): elapsed duration source, not wall-clock time.
8. [Java SE 11 — Unified Logging, `java` tool](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xlog:gc*` and JVM options.
9. [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR in the JDK and performance observability.
10. [Java SE 11 — JFR `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR files for JVM event analysis.

**Remember:** After warm-up, compare **all three metrics with consistent denominators and workloads**: allocation (B/op), throughput (ops/s), and latency (p50/p95/p99 within a well-defined scope). A candidate can allocate **fewer B/op yet more MB/s** when throughput increases. The Java 11 pilot clarifies measurement mechanics; JMH with forks/warm-up/`-prof gc` provides more reliable microbenchmarks; and ultimately, fixed-arrival-rate load testing is still required to validate service p99, GC, and SLOs. In this test pass, the code verified full correctness and real measurements on JDK 24, while production/JVM 11 conclusions require separate experiments.