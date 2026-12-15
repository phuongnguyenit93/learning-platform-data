# Measuring Memory, Warmup, Throughput, and Latency in the JVM

Evaluating JVM performance requires measuring multiple dimensions simultaneously. **Memory** shows how much heap is used and how fast the application allocates; **warmup** lets the JVM load classes, profile, and compile hot code; **throughput** measures completed operations per unit of time; **latency** measures how long an operation or request must wait.

No single number can represent all of these. Low heap snapshots do not prove a low allocation rate; high throughput does not guarantee good p99 latency; measurements taken before JIT stabilizes may not represent post-warmup performance. This article uses current JDK APIs, JMH for microbenchmarking, and JFR for profiling.

## 1. Four groups of metrics to distinguish

| Metric | Question to answer | Common units |
| --- | --- | --- |
| Heap usage | How much heap memory is the JVM holding at sampling time? | bytes, MiB |
| Allocation rate | How fast is the application creating new objects/arrays? | bytes/s, objects/s |
| Throughput | How many operations does the system complete per unit of time? | ops/s, requests/s |
| Latency | How long does a single operation/request take? | ns, µs, ms; p50/p95/p99 |

Heap usage is a point-in-time snapshot. Allocation rate is the rate of object creation, including short-lived objects that GC will reclaim. Throughput is the rate of work completion. Latency is the waiting time of each operation. These metrics are related, yet none can substitute for another.

## 2. Measuring heap memory

`MemoryMXBean` provides JVM heap information:

```java
MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memoryBean.getHeapMemoryUsage();
long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
```

- `used`: heap memory currently in use at the time of sampling.
- `committed`: heap memory guaranteed to be available for use by the JVM.
- `max`: maximum heap limit if known by the JVM; may be `-1` if undefined.

Values change after GC, as the heap expands/shrinks, or as the workload shifts. A single reading does not reveal peak usage or total bytes allocated over an interval.

### Heap is not the entire process memory

Heap usage does not encompass the entire process RSS. The JVM also uses metaspace, thread stacks, JIT code cache, direct byte buffers, native memory managed by JNI/native libraries, and other native runtime areas. Therefore, do not expect heap usage to equal the RAM reported by the OS or container.

To observe HotSpot native memory, enable Native Memory Tracking at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
jcmd <pid> VM.native_memory summary
```

Native Memory Tracking has overhead and must be enabled at JVM startup. Use it only when analyzing native memory; it does not replace heap measurements.

## 3. Measuring allocation rate

Heap usage and allocation rate answer two different questions. A request can create many temporary objects that GC reclaims; end-of-request heap usage can remain low even when the allocation rate is very high.

On current JDKs, the `com.sun.management.ThreadMXBean` extension can retrieve the number of bytes allocated by a thread:

```java
com.sun.management.ThreadMXBean bean =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

if (bean.isThreadAllocatedMemorySupported()) {
    bean.setThreadAllocatedMemoryEnabled(true);
    long threadId = Thread.currentThread().threadId();
    long before = bean.getThreadAllocatedBytes(threadId);
    // Run the workload to measure.
    long after = bean.getThreadAllocatedBytes(threadId);
    long allocatedBytes = after - before;
}
```

`getThreadAllocatedBytes` measures bytes allocated by the thread. Take the difference between two readings to compute allocation during the measured code section. If the API is unsupported or cannot be enabled, handle the missing metric case.

This API measures allocation per thread. For multi-threaded applications, collect metrics per thread or use JFR to observe JVM-wide allocation. Do not sum before/after heap usage to infer allocation rate.

A high allocation rate can increase young GCs, CPU spent on allocation/GC, and tail latency. However, a high allocation rate is not automatically a bug; evaluate it alongside object lifetimes, heap headroom, GC pauses, CPU, and latency.

## 4. Warmup and JIT compilation

The JVM does not necessarily execute a method the same way from the first call until the application reaches steady state. During execution, the JVM may load/initialize classes, run in the interpreter, gather call-site and branch profiles, compile hot code with JIT, and optimize or deoptimize when assumptions cease to hold.

**Warmup** is the phase of running a representative workload before taking primary measurements. Warmup helps reduce the effects of class loading, JIT compilation, and initializations.

Warmup must exercise the same code paths, data, and load pattern as the measurement phase. Merely calling a method a few times or using `Thread.sleep()` does not prove the JVM has stabilized.

Signs of incomplete warmup include throughput rising noticeably across iterations, latency percentiles shifting sharply, significant JIT compilation still occurring during measurement, or class loading/cache initialization remaining incomplete. For serious benchmarks, use JMH to separate warmup from measurement and run multiple independent JVM forks.

## 5. Measuring throughput

Throughput is the number of completed operations divided by measurement duration:

\[
\text{throughput} = \frac{\text{completed operations}}{\text{elapsed time}}
\]

If 500,000 operations complete in 2 seconds, average throughput is 250,000 ops/s.

When manually measuring elapsed time in Java, use `System.nanoTime()`:

```java
long start = System.nanoTime();
runWorkload();
long elapsedNanos = System.nanoTime() - start;
double operationsPerSecond =
    operations * 1_000_000_000.0 / elapsedNanos;
```

`nanoTime()` is suitable for measuring elapsed time because it is a monotonic clock. Do not use `System.currentTimeMillis()` to measure short durations because it reflects wall-clock time and can be adjusted.

Throughput depends on concurrency, CPU, allocation, lock contention, I/O, queueing, and resource limits. As thread count increases, throughput may rise up to a saturation point and then plateau or decline.

## 6. Measuring latency and percentiles

Latency is the duration of a single specific operation. Do not report only the average, because averages can hide very slow requests.

- **p50:** half of operations have latency not exceeding this value; this is the median.
- **p95:** 95% of operations complete at or below this value.
- **p99:** 99% of operations complete at or below this value; useful for tracking tail latency.
- **max:** largest observed latency; sensitive to outliers and sample count.

For example, p50 = 8 ms and p99 = 250 ms shows that most requests are fast while a small fraction experience significant delay. Inspect histograms and distributions instead of looking solely at averages.

### Caution when measuring very short operations

Each call to `System.nanoTime()` itself has cost. If an operation takes only tens of nanoseconds, measuring before/after each call can significantly skew results. For microbenchmarks, use JMH `SampleTime` or appropriate batching; for real requests, measure at request boundaries using application instrumentation.

In load tests, if a generator sends a new request only after the previous request finishes, when the system slows down it also reduces its sending rate and can miss tail latency (coordinated omission). For systems receiving continuous requests, measure offered load, completed throughput, queue time, and latency using an appropriate load model.

## 7. Using JMH for microbenchmarks

JMH (Java Microbenchmark Harness) is a specialized tool for measuring small Java code snippets. JMH handles warmup, measurement iterations, JVM forks, result consumption, and harness details that are easy to get wrong in hand-written loops.

Benchmark example:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class ParsingBenchmark {
    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = "user:42:active";
    }

    @Benchmark
    @BenchmarkMode(Mode.Throughput)
    @OutputTimeUnit(TimeUnit.SECONDS)
    public int parseThroughput() {
        return input.indexOf(':');
    }

    @Benchmark
    @BenchmarkMode(Mode.SampleTime)
    @OutputTimeUnit(TimeUnit.MICROSECONDS)
    public int parseLatency() {
        return input.indexOf(':');
    }
}
```

`@Warmup` configures warmup iterations; `@Measurement` configures measurement iterations; `@Fork(2)` runs the benchmark in two independent JVM forks; `@State(Scope.Thread)` creates per-thread state for each benchmark thread. JMH consumes return values to prevent the compiler from eliminating unobservable work.

Run the benchmark using the project's JMH runner:

```bash
java -jar target/benchmarks.jar ParsingBenchmark
```

JMH reports throughput or sample-time distributions according to benchmark mode. Modes can be chosen via runner options such as `-bm thrpt` or `-bm sample`. Use the project's current JMH dependency and annotation processor; do not treat a hand-written `System.nanoTime()` loop as equivalent to JMH.

JMH is suitable for in-JVM microbenchmarks. Measuring HTTP services, databases, queues, or multi-process systems requires application-level load testing and system resource monitoring.

## 8. Using JFR to observe CPU, allocation, and GC

Java Flight Recorder (JFR) is a profiler built into the JDK, suited for collecting runtime data with low overhead when configured appropriately. You can start a recording at application launch:

```bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile,dumponexit=true -jar application.jar
```

Or start a recording on a running JVM:

```bash
jcmd <pid> JFR.start name=performance settings=profile duration=60s filename=performance.jfr
```

View a recording summary and print events of interest:

```bash
jfr summary performance.jfr
jfr print --events jdk.GCPhasePause,jdk.ObjectAllocationSample performance.jfr
```

JFR enables observing CPU samples, allocation samples, GC phases, thread activity, lock contention, and many other runtime events. Java Mission Control helps view timelines, flame graphs, and event distributions more conveniently.

JFR produces profiling data; choose appropriate recording durations/settings and protect recording files since they may contain sensitive application and runtime information.

## 9. Native memory and process footprint

If heap usage is stable while process RSS grows, inspect areas outside the heap: HotSpot Native Memory Tracking, direct buffer pools, metaspace/class loading, thread count and stack sizes, JNI/native libraries, and code cache. Correlate JFR with OS/container tools to inspect RSS, CPU, and memory pressure.

Do not conclude a memory leak from a single rising RSS or heap snapshot. Track trends across multiple workload and GC cycles, distinguishing retained memory from temporary allocations.

## 10. Java 21 program measuring basic metrics

The following program runs warmup first, measures throughput over a fixed batch, samples latency to compute p50/p95/p99, reads before/after heap usage, and reads thread-allocated bytes. The workload allocates intentionally to produce observable numbers.

This is an example for learning the APIs and distinguishing metrics. Results from a hand-written loop do not replace JMH; per-operation timing also includes `nanoTime()` overhead.

```java
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.Arrays;

public class PerformanceProbe {
    private static final int WARMUP_ROUNDS = 5;
    private static final int WARMUP_OPERATIONS = 100_000;
    private static final int MEASURED_OPERATIONS = 250_000;
    private static final int LATENCY_SAMPLES = 10_000;
    private static final int RING_SIZE = 4096;
    private static final byte[][] RING = new byte[RING_SIZE][];
    private static volatile long sink;

    public static void main(String[] args) {
        MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threadBean = allocationBean();
        long threadId = Thread.currentThread().threadId();

        long checksum = 0;
        for (int round = 0; round < WARMUP_ROUNDS; round++) {
            checksum += runBatch(WARMUP_OPERATIONS);
        }
        sink = checksum;
        System.out.println("warmup complete: " + WARMUP_ROUNDS + " rounds");

        long heapBefore = heapUsed(memoryBean);
        long allocatedBefore = allocatedBytes(threadBean, threadId);

        long start = System.nanoTime();
        checksum += runBatch(MEASURED_OPERATIONS);
        long elapsed = System.nanoTime() - start;
        sink = checksum;
        double throughput = MEASURED_OPERATIONS * 1_000_000_000.0 / elapsed;
        System.out.printf("throughput: %.0f ops/s%n", throughput);

        long[] latency = new long[LATENCY_SAMPLES];
        long latencyChecksum = 0;
        for (int i = 0; i < latency.length; i++) {
            long before = System.nanoTime();
            latencyChecksum += work(i + checksum);
            latency[i] = System.nanoTime() - before;
        }
        sink = latencyChecksum;
        Arrays.sort(latency);
        System.out.printf("latency p50/p95/p99: %d/%d/%d ns%n",
            percentile(latency, 50), percentile(latency, 95), percentile(latency, 99));

        long heapAfter = heapUsed(memoryBean);
        long allocatedAfter = allocatedBytes(threadBean, threadId);
        System.out.printf("heap used before/after measurement: %d/%d bytes%n",
            heapBefore, heapAfter);
        if (allocatedBefore >= 0 && allocatedAfter >= allocatedBefore) {
            System.out.printf("thread allocated bytes during measurement: %d%n",
                allocatedAfter - allocatedBefore);
        } else {
            System.out.println("thread allocated bytes during measurement: unsupported");
        }
    }

    private static long runBatch(int operations) {
        long result = 0;
        for (int i = 0; i < operations; i++) {
            result += work(i + result);
        }
        return result;
    }

    private static long work(long value) {
        long mixed = value;
        for (int i = 0; i < 512; i++) {
            mixed = Long.rotateLeft(mixed ^ (value + i), 7) * 0x9E3779B97F4A7C15L;
        }
        byte[] data = new byte[128];
        data[0] = (byte) mixed;
        data[127] = (byte) (mixed >>> 8);
        RING[(int) value & (RING_SIZE - 1)] = data;
        return mixed + data[0] + data[127];
    }

    private static long percentile(long[] sorted, int percentile) {
        int index = (int) Math.ceil(percentile / 100.0 * sorted.length) - 1;
        return sorted[Math.max(0, Math.min(index, sorted.length - 1))];
    }

    private static long heapUsed(MemoryMXBean bean) {
        MemoryUsage usage = bean.getHeapMemoryUsage();
        return usage.getUsed();
    }

    private static ThreadMXBean allocationBean() {
        java.lang.management.ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (bean instanceof ThreadMXBean extended
                && extended.isThreadAllocatedMemorySupported()) {
            if (!extended.isThreadAllocatedMemoryEnabled()) {
                extended.setThreadAllocatedMemoryEnabled(true);
            }
            return extended;
        }
        return null;
    }

    private static long allocatedBytes(ThreadMXBean bean, long threadId) {
        return bean == null ? -1 : bean.getThreadAllocatedBytes(threadId);
    }
}
```

Save as `PerformanceProbe.java`, compile and run with JDK 21 or later:

```bash
javac --release 21 -Xlint:all PerformanceProbe.java
java PerformanceProbe
```

A sample run produces output like:

```text
warmup complete: 5 rounds
throughput: 2068798 ops/s
latency p50/p95/p99: 500/600/600 ns
heap used before/after measurement: 68272920/2343736 bytes
thread allocated bytes during measurement: 38084032
```

Throughput, latency, and memory numbers vary by CPU, JDK, GC, OS, and machine load; do not use illustrative figures as fixed performance thresholds.

In the example, heap used drops after GC reclaims temporary objects, while thread allocated bytes remains high because the counter records allocations that occurred even though objects are no longer live. `ThreadMXBean` is an extension of the JDK management API; minimal runtime images require module `jdk.management` to use it.

## 11. Benchmarking workflow and interpreting results

1. **Define the question:** whether to measure throughput, latency, allocation, heap, native memory, or CPU.
2. **Choose a representative workload:** use data, concurrency, request mix, and settings close to production.
3. **Separate setup from measurement:** initialize data, connections, and caches in setup if those are not what you are measuring.
4. **Warmup:** run enough iterations for JIT and runtime to reach steady state.
5. **Fork and repeat:** run multiple independent JVM processes; observe variance across runs.
6. **Measure multiple dimensions:** throughput, p50/p95/p99, allocation rate, heap, GC, and CPU.
7. **Correlate with load:** record offered load, concurrency, completed throughput, and queue time.
8. **Find bottlenecks:** use JFR to identify CPU hotspots, allocation, lock contention, or GC.
9. **Change one factor at a time:** avoid changing heap, GC, thread count, and workload simultaneously.
10. **Re-test in an equivalent environment:** CPU quota, container memory, JDK build, and JVM configuration affect results.

### Interpreting common scenarios

| Observation | Investigation direction |
| --- | --- |
| Throughput increases but p99 worsens | Queueing, contention, GC pauses, thread pools, and saturation. |
| Heap after GC is stable but allocation rate is high | Temporary objects, boxing, collection churn, buffer copies. |
| Heap grows across multiple GC cycles | Retained objects, unbounded caches, listener/reference leaks. |
| RSS grows while heap is stable | Direct buffers, metaspace, thread stacks, native libraries, code cache. |
| Warmup iterations get progressively faster | JIT compilation, class loading, caches, or lazy initialization. |
| Low CPU yet high latency | I/O wait, locks, queueing, network, or downstream services. |

## 12. Common mistakes

1. **Equating heap usage with allocation rate.** Heap is a snapshot of live objects; allocation is total bytes allocated over the measurement interval.
2. **Using `Runtime.freeMemory()` as the sole memory report.** Use `MemoryMXBean` to read heap usage and appropriate tools to inspect native memory/RSS.
3. **Measuring on the very first call.** Class loading and JIT warmup make early results unrepresentative of steady state.
4. **Using `Thread.sleep()` as warmup.** Elapsed wall time does not prove the workload has been JIT-optimized.
5. **Using `currentTimeMillis()` for duration.** Use `System.nanoTime()` to measure elapsed time.
6. **Reporting only average latency.** Report p50/p95/p99 and histograms to reveal tail latency.
7. **Writing custom microbenchmarks and trusting them blindly.** Harnesses can suffer from dead-code elimination, constant folding, timer overhead, or skewed JIT profiles; use JMH.
8. **Failing to separate setup from measurement.** Initializing data or opening connections inside the measured block distorts the benchmark question.
9. **Skipping JVM forks.** JIT, heap, and profile state from one JVM can bleed across runs.
10. **Measuring one thread and extrapolating production throughput.** Concurrency, queueing, lock contention, and downstream dependencies change the outcome.
11. **Ignoring coordinated omission in load tests.** Load generators must reflect the incoming request arrival rate even when the system slows down.
12. **Treating post-GC heap size as total memory footprint.** RSS also includes native memory, stacks, metaspace, code cache, and direct buffers.
13. **Concluding a leak from a single rising snapshot.** Track trends across multiple GC cycles and analyze retained objects.
14. **Comparing metrics from different machines or JDKs without recording configuration.** Document JDK build, GC, heap flags, CPU quota, and environment.

## 13. Key takeaways

1. Heap usage, allocation rate, throughput, and latency are four distinct metrics.
2. `MemoryMXBean.getHeapMemoryUsage()` provides used, committed, and max at sampling time.
3. Heap does not include total RSS; native memory, metaspace, stacks, code cache, and direct buffers must be inspected separately.
4. `ThreadMXBean.getThreadAllocatedBytes()` can measure per-thread allocation; JFR supports JVM-wide allocation profiling.
5. Warmup allows class loading, JIT compilation, and runtime profiles to stabilize before measurement.
6. `System.nanoTime()` is suited for measuring elapsed time; do not use wall-clock time for durations.
7. Throughput measures completed operations per second; latency should report p50/p95/p99.
8. Use JMH for microbenchmarks; use load tests and JFR for multi-threaded applications or services.
9. Analyze offered load, queueing, GC, CPU, allocation, and memory together to locate bottlenecks.
10. Measurements are meaningful only when workload, environment, and measurement methodology are controlled.