# Observing Boxing, Allocation, GC, and the Common Pool in Java

## 1. Objective: measure where the JVM actually spends resources

When optimizing Java, the execution time of a code snippet is only part of the picture. A slow request can stem from CPU usage, excessive object allocation, garbage collection (GC), threads waiting on locks/I/O, or tasks queued in `ForkJoinPool`. You need to observe these signals under the same workload to find the real root cause.

This lesson shows how to observe four categories:

- **Boxing:** conversions between primitives (`int`, `long`, `double`) and wrappers (`Integer`, `Long`, `Double`), generic collections, and primitive streams.
- **Allocation:** bytes/objects allocated, allocation rate, object types, and allocation stack traces.
- **GC:** collection counts, collection time, heap occupancy, pauses, and clues separating allocation churn from memory leaks.
- **Common pool:** parallelism, workers, active tasks, queues, work stealing, and Java APIs that commonly use this pool.

The code examples run standalone and are Java 8+ compatible when using application APIs only; the `ThreadMXBean.getCurrentThreadAllocatedBytes()` measurement requires JDK 14+, and the observation examples were run on JDK 24. JFR is built into modern JDKs; JDK Mission Control (JMC) is a separate analysis tool for recordings. This article uses only actively supported tools and APIs, avoiding legacy GC flags or optimization tricks tied to obsolete implementations.

**Principle:** measure first, form a hypothesis, verify with a profiler, change one factor, and re-measure under the same workload. Never optimize merely because a line of code looks allocation-heavy.

## 2. Distinguishing four signal types

| Signal | Question to answer | Appropriate tools |
| --- | --- | --- |
| Boxing | Are primitives converted to wrappers inside loops or pipelines? | Code review, JFR allocation samples, profiler |
| Allocation | Which classes/methods/threads allocate the most bytes? | JFR, JMC, `ThreadMXBean`, profiler |
| GC | How often does GC run, how long are pauses, and what remains on the heap afterward? | GC unified logs, JFR, GC MXBeans |
| Common pool | How many tasks are running/queued, and is the pool saturated or blocked? | `ForkJoinPool` metrics, JMX, JFR, thread dumps |

Separate three memory concepts:

- **Allocation rate:** rate of allocation, e.g. MB/s. High allocation can cause frequent GC even when objects are very short-lived.
- **Heap occupancy:** amount of heap currently in use at a given moment.
- **Retained/live set:** objects still reachable and kept alive after GC. This is a key signal when hunting memory leaks.

High allocation does not by itself prove a memory leak. Conversely, heap occupancy climbing steadily after consecutive GCs instead of settling to a stable baseline suggests objects are being retained unexpectedly.

## 3. Observing boxing and unboxing

### 3.1. What is boxing?

Boxing converts a primitive into a wrapper:

```java
int count = 42;
Integer boxed = count; // Autoboxing

Integer input = 100;
int value = input;     // Unboxing
```

The compiler emits conversions equivalent to methods like `Integer.valueOf(...)` and `intValue()`. Unboxing a `null` reference throws `NullPointerException`.

Boxing commonly occurs when:

- Putting numbers into `List<Integer>`, `Map<Long, ...>`, or generic APIs.
- Assigning a primitive to a wrapper variable or passing it to a wrapper parameter.
- Using `Stream<Integer>` instead of `IntStream`.
- Using `Optional<Integer>` where `OptionalInt` fits better.
- Passing primitives through `Object...` varargs or `Object` parameters.
- Using a wrapper as a loop accumulator variable.

Loop example:

```java
// May box/unbox on every iteration.
Integer total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}
```

The `+=` here unboxes `total`, adds the integer, and boxes the result back into an `Integer`. The JIT may optimize away some allocations after analyzing the code, yet you should not assume all temporary wrappers are eliminated.

If a variable only holds numbers during computation, use a primitive:

```java
int total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}

Integer result = total; // Box only when actually needed.
```

### 3.2. Wrapper caches and equality bugs with ==

Some wrappers cache a range of values. When boxing integer constants in the range -128 to 127, Java guarantees identity under boxing rules. Outside that range, never rely on whether two wrappers share a reference.

```java
Integer a = 127;
Integer b = 127;

Integer x = 1000;
Integer y = 1000;

System.out.println(a == b);       // true per boxing guarantee
System.out.println(x.equals(y)); // true: equal values
// Do not use x == y to compare numbers.
```

Use `equals()` to compare wrapper values; use primitives when object identity is not needed. Cache implementation and extended cache ranges may depend on the runtime, so never use `==` to infer allocation costs.

### 3.3. Primitive streams avoid wrappers in numeric pipelines

`IntStream`, `LongStream`, and `DoubleStream` are primitive specializations. For numeric operations, prefer them over creating `Stream<Integer>`/`Stream<Long>` when objects are not needed.

```java
int primitiveSum = IntStream.range(0, 1000).sum();

int boxedSum = IntStream.range(0, 1000)
    .boxed()
    .mapToInt(Integer::intValue)
    .sum();
```

Both produce the same sum, yet the second pipeline boxes elements into `Integer` to pass through `Stream<Integer>`. The JIT may optimize some cases; measure on the actual pipeline rather than inferring object counts from source code alone.

Choose data types matching API requirements:

| Need | Consider preferring |
| --- | --- |
| Internal counter variable | `int` or `long` |
| Integer stream | `IntStream` |
| Long stream | `LongStream` |
| Optional primitive | `OptionalInt`, `OptionalLong`, `OptionalDouble` |
| Required generic collection | `List<Integer>`/`Map<Long, ...>` per API contract |
| Concurrent counter | `LongAdder` or `AtomicLong` per semantics |

Do not replace wrappers with primitives if business logic requires `null`, generic types, or the API contract. Proper optimization eliminates **unnecessary** boxing, not wrappers everywhere.

## 4. Measuring allocation instead of counting objects by eye

### 4.1. Why new counts do not equal guaranteed heap objects

The JIT can inline methods, eliminate unobserved allocations, or scalar-replace objects that do not escape their scope. Conversely, a short line of code can allocate many objects via boxing, iterators, lambda captures, collection resizing, formatters, or serialization.

Therefore:

- Source code reveals allocation **risks**.
- Allocation profilers show where the **actual runtime** allocates.
- Heap dump/retained-size analysis shows **which objects remain retained**.
- Benchmarks show whether **changes actually improve the workload**.

### 4.2. Measuring per-thread allocated bytes with ThreadMXBean

HotSpot and certain JVMs expose the `com.sun.management.ThreadMXBean` extension. `getCurrentThreadAllocatedBytes()` returns an **estimate** of total heap bytes allocated by the current thread. This API is not portable across all JVMs; it may be unsupported or disabled.

The example below compares `int[]` and `Integer[]`. Arrays are assigned to a `volatile` field so results are not eliminated as unused computation. Values start at `1000` to avoid the default `Integer` cache range in the demo run.

**BoxingAllocationDemo.java**

```java
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.stream.IntStream;

public class BoxingAllocationDemo {
    private static volatile Object sink;

    private static int[] primitiveArray(int size) {
        int[] values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = 1000 + i;
        }
        return values;
    }

    private static Integer[] boxedArray(int size) {
        Integer[] values = new Integer[size];
        for (int i = 0; i < size; i++) {
            values[i] = Integer.valueOf(1000 + i);
        }
        return values;
    }

    public static void main(String[] args) {
        Integer smallA = 127;
        Integer smallB = 127;
        Integer largeA = 1000;
        Integer largeB = 1000;

        System.out.println(
            "smallCacheIdentity=" + (smallA == smallB)
        );
        System.out.println(
            "largeValueEquality=" + largeA.equals(largeB)
        );

        int primitiveSum = IntStream.range(0, 1000).sum();
        int boxedSum = IntStream.range(0, 1000)
            .boxed()
            .mapToInt(Integer::intValue)
            .sum();

        System.out.println("primitiveSum=" + primitiveSum);
        System.out.println("boxedStreamSum=" + boxedSum);

        ThreadMXBean bean =
            (ThreadMXBean) ManagementFactory.getThreadMXBean();

        if (!bean.isThreadAllocatedMemorySupported()) {
            System.out.println("allocationCounterSupported=false");
            return;
        }

        try {
            if (!bean.isThreadAllocatedMemoryEnabled()) {
                bean.setThreadAllocatedMemoryEnabled(true);
            }
        } catch (SecurityException denied) {
            System.out.println("allocationCounterSupported=false");
            return;
        }

        int size = 200_000;

        // Warm up class initialization and both allocation paths.
        sink = primitiveArray(1000);
        sink = boxedArray(1000);

        long beforePrimitive =
            bean.getCurrentThreadAllocatedBytes();

        sink = primitiveArray(size);

        long primitiveBytes =
            bean.getCurrentThreadAllocatedBytes() - beforePrimitive;

        long beforeBoxed =
            bean.getCurrentThreadAllocatedBytes();

        sink = boxedArray(size);

        long boxedBytes =
            bean.getCurrentThreadAllocatedBytes() - beforeBoxed;

        System.out.println("allocationCounterSupported=true");
        System.out.println(
            "primitiveBytesPositive=" + (primitiveBytes > 0)
        );
        System.out.println(
            "boxedBytesGreaterThanPrimitive=" +
            (boxedBytes > primitiveBytes)
        );
        System.out.println("primitiveBytes=" + primitiveBytes);
        System.out.println("boxedBytes=" + boxedBytes);
    }
}
```

Run with JDK 14+:

```bash
javac BoxingAllocationDemo.java
java BoxingAllocationDemo
```

One run on JDK 24 produced:

```text
smallCacheIdentity=true
largeValueEquality=true
primitiveSum=499500
boxedStreamSum=499500
allocationCounterSupported=true
primitiveBytesPositive=true
boxedBytesGreaterThanPrimitive=true
primitiveBytes=800408
boxedBytes=4000016
```

Byte counts vary by JVM, JIT, wrapper cache settings, and environment. This is a single-thread measurement, not a full benchmark, and does not represent process-wide allocation. `getCurrentThreadAllocatedBytes()` is also an estimate; do not draw production performance conclusions from one short run.

### 4.3. Measuring allocation rate and locating allocation sites

A total figure like MB/s reveals allocation pressure without showing **which method** caused it. Profile to determine:

- Which classes allocate the most objects?
- Which methods/stack traces allocate the most bytes?
- Is allocation concentrated in request threads, workers, or schedulers?
- Are objects short-lived or retained?
- Does allocation scale with request count or over time?
- After reducing allocation, do GC pauses and latency actually drop?

JFR (Java Flight Recorder) captures timestamped events. `jdk.ObjectAllocationSample` is a **weighted sample**, not a log of every allocated object. Use JMC to inspect allocations by class, thread, and stack trace, and correlate samples with source code.

JFR can be started with the application:

```bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile com.example.Main
```

Or attached to a running JVM:

```bash
jcmd <pid> JFR.start name=perf settings=profile duration=60s filename=perf.jfr
jfr summary perf.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection perf.jfr
```

Replace `<pid>` with the actual process ID. `jcmd` and `jfr` reside in the JDK's `bin` directory. JMC is a standalone tool for opening recordings and analyzing allocations, methods, threads, locks, and GC.

`default.jfc` suits continuous low-overhead recording but does not capture full allocation profiling. `profile.jfc` records more data and can add overhead. Choose templates based on the question at hand and recording duration; test under production-like workloads.

### 4.4. Use JMH for microbenchmarks

Do not use hand-written `System.nanoTime()` loops to compare two small code snippets. JIT warmup, dead-code elimination, constant folding, escape analysis, GC, and execution order can skew results.

Use JMH with appropriate warmup, measurement iterations, forks, and `Blackhole`. Benchmarks must preserve meaningful inputs/outputs and reflect real workloads. Microbenchmark results do not replace profiling a running application.

## 5. Observing Garbage Collection

### 5.1. GC count, time, and heap usage

The JVM exposes management beans:

- `GarbageCollectorMXBean.getCollectionCount()`: number of collections reported by the collector.
- `GarbageCollectorMXBean.getCollectionTime()`: cumulative collection time in milliseconds.
- `Runtime.totalMemory() - Runtime.freeMemory()`: approximate used heap within memory currently allocated to the JVM.
- `MemoryMXBean` and `MemoryPoolMXBean`: heap/non-heap status and individual memory pools.

`getCollectionCount()` or `getCollectionTime()` can return `-1` if the JVM does not support the metric. Counts and times are cumulative since JVM startup; taking deltas between two readings shows activity over a workload window.

### 5.2. Example 2 — GcObservationDemo.java

This example allocates short-lived objects and inspects counters before and after. The program **does not call `System.gc()`** because requesting GC does not guarantee immediate collection and distorts measurements.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

public class GcObservationDemo {
    static long total(
        List<GarbageCollectorMXBean> beans,
        boolean count
    ) {
        long total = 0;
        boolean available = false;

        for (GarbageCollectorMXBean bean : beans) {
            long value = count
                ? bean.getCollectionCount()
                : bean.getCollectionTime();

            if (value >= 0) {
                total += value;
                available = true;
            }
        }

        return available ? total : -1;
    }

    static long usedHeap() {
        Runtime runtime = Runtime.getRuntime();
        return runtime.totalMemory() - runtime.freeMemory();
    }

    public static void main(String[] args) {
        List<GarbageCollectorMXBean> collectors =
            ManagementFactory.getGarbageCollectorMXBeans();

        long countBefore = total(collectors, true);
        long timeBefore = total(collectors, false);
        long heapBefore = usedHeap();

        List<byte[]> temporary = new ArrayList<>();

        for (int i = 0; i < 64; i++) {
            temporary.add(new byte[256 * 1024]);

            if (temporary.size() == 8) {
                temporary.clear();
            }
        }

        temporary.clear();

        long countAfter = total(collectors, true);
        long timeAfter = total(collectors, false);
        long heapAfter = usedHeap();

        System.out.println(
            "collectorBeansAvailable=" + !collectors.isEmpty()
        );
        System.out.println(
            "gcCounterAvailable=" +
            (countBefore >= 0 && countAfter >= 0)
        );
        System.out.println(
            "gcTimeAvailable=" +
            (timeBefore >= 0 && timeAfter >= 0)
        );
        System.out.println(
            "heapUsageAvailable=" +
            (heapBefore >= 0 && heapAfter >= 0)
        );
        System.out.println(
            "gcCountDelta=" +
            (countBefore < 0 || countAfter < 0
                ? "unavailable"
                : countAfter - countBefore)
        );
        System.out.println(
            "gcTimeDeltaMs=" +
            (timeBefore < 0 || timeAfter < 0
                ? "unavailable"
                : timeAfter - timeBefore)
        );
    }
}
```

Run:

```bash
javac GcObservationDemo.java
java GcObservationDemo
```

One run on JDK 24:

```text
collectorBeansAvailable=true
gcCounterAvailable=true
gcTimeAvailable=true
heapUsageAvailable=true
gcCountDelta=0
gcTimeDeltaMs=0
```

A delta of `0` in this run means the short workload did not trigger a collection during the measured window. It **does not** prove GC is inactive or that no allocations occurred. If collection triggers, deltas depend on the collector and workload.

### 5.3. Enabling GC unified logging on modern JDKs

On JDK 9+, unified logging captures GC logs with `-Xlog`:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags com.example.Main
```

Start with `gc*`, then enable extra detail only if needed. Logs reveal the collector, young/old collections, pauses, before/after heap sizes, and phases. Avoid enabling verbose debug logging long-term without evaluating log volume and overhead.

### 5.4. Read GC by trends, not counts alone

| Observation | May suggest | What to inspect next |
| --- | --- | --- |
| Rising allocation, frequent GC, stable post-GC heap | Lots of short-lived objects | Allocation sites, bytes/request, object lifetimes |
| Post-GC old-gen climbs across cycles | Objects being retained | Heap dump, retained paths, caches/lists/static refs |
| Long pauses or p99 latency spikes matching GC pauses | GC impacting latency | JFR GC phases, heap pressure, collector configuration |
| Low heap yet high CPU | Likely CPU/locks/serialization | JFR execution samples, thread CPU, lock events |
| High heap occupancy not climbing over time | Potentially steady workload | Post-GC live set, headroom, heap limits |

A high GC count does not automatically prove the collector is misconfigured. Likewise, short GC pauses do not prove an application has no memory leak. Inspect allocation rate, post-collection live set, pause distributions, and request latencies over the same time window.

Never call `System.gc()` to "clean up" before each measurement. It is only a hint; the JVM may ignore or handle it per configuration, and forced collections alter the behavior under study.

## 6. Observing the common ForkJoinPool

### 6.1. What is the common pool?

`ForkJoinPool.commonPool()` is a JVM-wide shared pool based on work stealing. Workers can execute directly submitted tasks or tasks forked by other workers.

Common APIs:

- `CompletableFuture.supplyAsync(...)`, `runAsync(...)`, and async stages **without an `Executor`** typically run on `ForkJoinPool.commonPool()`.
- Parallel streams in OpenJDK/HotSpot typically use fork/join execution; when launched from a thread outside a `ForkJoinPool`, the common pool usually participates. Never treat thread names as a contract of the Stream API.
- `ForkJoinTask`s not submitted to a dedicated pool can use the common pool.

There is an exception worth knowing: if the common pool does not support a parallelism of at least 2, `CompletableFuture` async methods without an executor may spawn a new thread per task. Check `getParallelism()` and observe the actual runtime.

`CompletableFuture` stages **without the Async suffix** may run on the thread completing the prior stage or the thread invoking completion. Never assume every callback runs on the common pool.

### 6.2. Key metrics

| Metric | Meaning | How to interpret |
| --- | --- | --- |
| `getParallelism()` | Target parallelism | Level of parallelism the pool targets |
| `getPoolSize()` | Current worker count | Number of threads maintained by the pool |
| `getActiveThreadCount()` | Estimated workers running/stealing tasks | Snapshot near read time |
| `getRunningThreadCount()` | Estimated workers not blocked on join/synchronization | Not exact busy CPU count |
| `getQueuedTaskCount()` | Estimated tasks in worker queues | Excludes unstarted external submissions |
| `getQueuedSubmissionCount()` | Estimated waiting external submissions | Can take time to estimate |
| `getStealCount()` | Estimated tasks executed by a thread other than submitter | Work-stealing metric, not throughput |
| `isQuiescent()` | Pool appears idle | State may lag slightly |

Active, queued, and steal values are **estimates** that can shift while being read. `getStealCount()` may undercount while the pool is non-quiescent. `getQueuedTaskCount()` excludes unstarted external submissions; check `getQueuedSubmissionCount()` for those.

Do not declare a pool saturated from a single queue snapshot. Sample over time and correlate with task latency, throughput, CPU usage, thread dumps, and JFR.

### 6.3. Example 3 — observing CompletableFuture and parallel streams

**CommonPoolObservationDemo.java**

```java
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class CommonPoolObservationDemo {
    public static void main(String[] args) {
        ForkJoinPool pool = ForkJoinPool.commonPool();
        int taskCount = 200;

        AtomicInteger completed = new AtomicInteger();
        Set<String> workerNames = ConcurrentHashMap.newKeySet();

        CompletableFuture<?>[] futures =
            IntStream.range(0, taskCount)
                .mapToObj(i -> CompletableFuture.runAsync(() -> {
                    workerNames.add(
                        Thread.currentThread().getName()
                    );
                    completed.incrementAndGet();
                }))
                .toArray(CompletableFuture[]::new);

        CompletableFuture.allOf(futures).join();

        Set<String> streamThreads =
            IntStream.range(0, 1000)
                .parallel()
                .mapToObj(i -> Thread.currentThread().getName())
                .collect(
                    java.util.stream.Collectors.toSet()
                );

        boolean commonWorkerSeen = workerNames.stream()
            .anyMatch(name ->
                name.startsWith("ForkJoinPool.commonPool-worker-")
            );

        boolean streamCommonWorkerSeen = streamThreads.stream()
            .anyMatch(name ->
                name.startsWith("ForkJoinPool.commonPool-worker-")
            );

        System.out.println("tasksCompleted=" + completed.get());
        System.out.println("expectedTasks=" + taskCount);
        System.out.println(
            "commonPoolWorkerObserved=" + commonWorkerSeen
        );
        System.out.println(
            "parallelStreamWorkerObserved=" +
            streamCommonWorkerSeen
        );
        System.out.println(
            "parallelismPositive=" + (pool.getParallelism() > 0)
        );
        System.out.println(
            "activeCountNonNegative=" +
            (pool.getActiveThreadCount() >= 0)
        );
        System.out.println(
            "queuedTaskCountNonNegative=" +
            (pool.getQueuedTaskCount() >= 0)
        );
        System.out.println(
            "queuedSubmissionCountNonNegative=" +
            (pool.getQueuedSubmissionCount() >= 0)
        );
        System.out.println(
            "stealCountNonNegative=" + (pool.getStealCount() >= 0)
        );
    }
}
```

Run:

```bash
javac CommonPoolObservationDemo.java
java CommonPoolObservationDemo
```

One run on JDK 24:

```text
tasksCompleted=200
expectedTasks=200
commonPoolWorkerObserved=true
parallelStreamWorkerObserved=true
parallelismPositive=true
activeCountNonNegative=true
queuedTaskCountNonNegative=true
queuedSubmissionCountNonNegative=true
stealCountNonNegative=true
```

Worker names are used only to illustrate observing threads in the demo; production applications should record pool metrics and trace tasks rather than parsing thread names as a stable API.

### 6.4. When the common pool becomes congested

Symptoms worth investigating:

- Queued submissions climb steadily alongside rising task latency.
- Active worker count stays persistently high without throughput gains.
- Many workers appear blocked/parked on I/O or locks.
- A group of long-running tasks leaves small tasks waiting.
- High CPU with JFR pointing to hot methods or heavy allocation.
- Low CPU with workers waiting on sockets/monitors, indicating I/O or synchronization bottlenecks.

The common pool fits fork/join and small CPU-bound tasks. Unmanaged blocking I/O can degrade progress; `ForkJoinPool` does not guarantee compensating with enough threads for all blocked I/O or unmanaged synchronization.

For I/O with long waits, a dedicated `Executor` is usually better to isolate load:

```java
ExecutorService ioExecutor =
    Executors.newFixedThreadPool(16);

try {
    CompletableFuture<String> response =
        CompletableFuture.supplyAsync(
            () -> callRemoteService(),
            ioExecutor
        );

    System.out.println(response.join());
} finally {
    ioExecutor.shutdown();
}
```

`callRemoteService()` is an illustrative method. Size the pool according to connection limits, latency, and real load; add timeouts, cancellation, and appropriate queue bounds. Never call `shutdown()` on `ForkJoinPool.commonPool()` because it is JVM-wide and is not shut down in the normal way.

If a fork/join task must block, look into `ForkJoinPool.ManagedBlocker`; for most service applications, a dedicated executor for blocking work is simpler to manage.

## 7. Combining JFR, GC logs, and common pool metrics

A practical observation workflow:

1. **Establish a baseline:** record throughput, p50/p95/p99 latency, CPU, heap, allocation rate, and pool metrics.
2. **Run a repeatable workload:** identical request counts, data, concurrency, and duration.
3. **Capture JFR:** use an appropriate template, observing `jdk.ObjectAllocationSample`, `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.ThreadPark`, `jdk.JavaMonitorWait`, `jdk.CPULoad`, and `jdk.ThreadCPULoad` as needed.
4. **Enable GC logs:** use unified logging to observe collectors and pauses over the same time span.
5. **Sample common pool metrics periodically:** parallelism, active/running, queued tasks, queued submissions, steal count.
6. **Correlate timelines:** do allocation spikes precede GC pauses? Do GC pauses line up with p99 latency? Does queue growth coincide with blocked workers?
7. **Inspect stack traces:** identify methods creating wrappers/objects, holding locks, or blocking.
8. **Change one factor:** primitive pipelines, fewer intermediate objects, adjusted task granularity, or a separate blocking executor.
9. **Re-run the same workload:** compare throughput, latency, allocation rate, GC pauses, and pool queues; verify correctness and peak load.

JFR shows where allocations happened and when events occurred; GC logs show what the collector did; common pool metrics show task scheduling health. No single tool answers every question.

### 7.1. Commonly useful JFR events

| Event | Observes |
| --- | --- |
| `jdk.ObjectAllocationSample` | Sampled allocation classes and stack traces |
| `jdk.GarbageCollection` | Individual collections and durations |
| `jdk.GCPhasePause` | GC pause phases |
| `jdk.GCHeapSummary` | Heap usage around collections |
| `jdk.ThreadPark` | Parked/waiting threads |
| `jdk.JavaMonitorWait` | Monitor waits |
| `jdk.ThreadCPULoad` | Per-thread CPU load |
| `jdk.CPULoad` | JVM and host CPU load |

JFR sampling is not guaranteed to record every event or every allocation. A missing event might simply reflect template settings, thresholds, or sampling. Check recording settings before concluding that activity never occurred.

### 7.2. Signs of allocation pressure vs. memory leaks

**Allocation pressure:** many short-lived objects, high allocated bytes/request, frequent GC, yet a relatively stable post-collection live set. Focus on reducing temporary objects, unnecessary boxing, repeated serialization, and intermediate collections.

**Memory leak / retention:** objects remain reachable across many collections, live set steadily grows, caches/maps/lists expand without bound, or listeners/references are never released. Use heap dumps and retained paths to locate holding references; GC counts alone are insufficient.

## 8. Common mistakes when observing and optimizing

1. **Using `==` to compare `Integer`:** wrapper identity is not numeric value; use `equals()` or controlled unboxing.
2. **Boxing in accumulators:** repeatedly updating an `Integer` variable can allocate wrappers; use `int`/`long` where appropriate.
3. **Using `Stream<Integer>` for numeric arithmetic:** consider `IntStream`/`LongStream`.
4. **Assuming every boxing site always allocates:** caches and the JIT can change actual object counts; measure at runtime.
5. **Assuming every `new` stays on the heap:** the JIT can eliminate non-escaping allocations; use a profiler.
6. **Measuring once and concluding:** warmup, GC, and JIT make numbers fluctuate; repeat and use JMH.
7. **Treating `ThreadMXBean` as a portable API:** extensions may be unsupported or disabled; check capabilities.
8. **Measuring one thread's allocation and extrapolating to the whole process:** measure worker threads too and use JFR.
9. **Treating high allocation rate as a memory leak:** distinguish short-lived objects from the retained live set.
10. **Assuming used heap not dropping immediately is a leak:** GC may not have run yet; observe across multiple cycles.
11. **Calling `System.gc()` before every measurement:** alters the workload and does not guarantee collection.
12. **Looking only at total GC count:** inspect pause time, live set, allocation rate, and request latency.
13. **Enabling JFR `profile` and ignoring overhead:** the profile template collects more data; choose appropriate durations.
14. **Treating allocation samples as a count of every object:** events are weighted and sampled.
15. **Treating `getQueuedTaskCount()` as exact total pool backlog:** the metric is an estimate and excludes unstarted external submissions.
16. **Treating steal count as throughput:** it estimates work stealing; measure task completion and latency instead.
17. **Using the common pool for all I/O:** blocking can degrade progress; isolate with an appropriate executor.
18. **Assuming every `CompletableFuture` callback runs on the common pool:** non-async stages can run on the thread completing the stage.
19. **Assuming parallel streams always use the same threads:** scheduling depends on runtime and context; never rely on thread names.
20. **Tuning the global common pool to fix one library:** can impact the entire JVM; pass an explicit `Executor` for isolation.
21. **Optimizing allocations at the cost of readability:** change code only when measurements prove benefit and correctness holds.
22. **Benchmarking only on a developer laptop:** test on JDK, CPU, heap, and concurrency matching deployment.

## 9. Performance review checklist

- Are there wrappers inside arithmetic loops or accumulators?
- Are `Integer`/`Long` used where primitives would suffice?
- Are primitive streams used for numeric operations?
- Are wrappers compared with `equals()` instead of `==`?
- Has an allocation profiler identified classes/methods creating the most bytes?
- Have allocation rate and retained heap been distinguished?
- Were `ThreadMXBean` capabilities checked and thread scope understood?
- Does the JFR recording enable events suited to the investigation?
- Do GC logs cover the same time window as the workload?
- Have GC pauses and post-collection heap been examined?
- Have heap dumps/retained paths been inspected if a memory leak is suspected?
- Have common pool parallelism/active/queue/steal metrics been sampled over time?
- Have blocking I/O and lock waits in workers been checked?
- Do `CompletableFuture` async tasks need a dedicated `Executor`?
- Is task granularity large enough to offset scheduling overhead?
- Have JMH or repeatable integration workloads been benchmarked?
- Were throughput and p95/p99 latency compared before and after the change?
- Are correctness, timeouts, cancellation, and backpressure preserved?

## 10. Review questions

**1.** What is boxing?

**Answer:** Converting a primitive into a wrapper object, such as `int` into `Integer`.

**2.** What happens when unboxing a `null` `Integer`?

**Answer:** `NullPointerException`.

**3.** Why not use `==` to compare two `Integer`s?

**Answer:** `==` compares references; caching can make some references match, while identity outside the guaranteed range must never be assumed.

**4.** Which primitive stream is for integers?

**Answer:** `IntStream`.

**5.** How does allocation rate differ from retained heap?

**Answer:** Allocation rate is the speed of object creation; retained heap is the amount of objects still kept alive.

**6.** What can the JIT do with non-escaping allocations?

**Answer:** It can eliminate or scalar-replace certain allocations; measure at runtime.

**7.** What does `ThreadMXBean` measure?

**Answer:** Estimated heap bytes allocated by a thread, if supported by the JVM and enabled.

**8.** Can `getCollectionCount()` return -1?

**Answer:** Yes, if the collector does not support the metric.

**9.** Does a GC count of 0 in a sample mean zero allocations occurred?

**Answer:** No; allocations can happen without triggering a collection yet.

**10.** Why avoid calling `System.gc()` before each measurement?

**Answer:** It does not guarantee collection and alters the behavior being observed.

**11.** Does JFR `ObjectAllocationSample` record every single object?

**Answer:** No, it is a weighted sampling event.

**12.** What is JMC used for?

**Answer:** Opening and analyzing JFR recordings, allocations, methods, threads, locks, and GC.

**13.** Does a high GC count prove a memory leak?

**Answer:** No; distinguish allocation churn from objects retained after GC.

**14.** Which pool does `CompletableFuture.supplyAsync()` without an `Executor` normally use?

**Answer:** `ForkJoinPool.commonPool()`; if parallelism is too low, the runtime may spawn new threads per API policy.

**15.** Does parallel stream have an API to pass an `Executor` directly?

**Answer:** No, the Stream API has no `Executor` parameter; execution depends on runtime and context.

**16.** Is `getQueuedTaskCount()` completely exact?

**Answer:** No, it is an estimate of worker queues and excludes unstarted external submissions.

**17.** What does `getStealCount()` tell you?

**Answer:** An estimate of tasks executed by a thread other than the submitter; it is not throughput.

**18.** Why can blocking I/O slow down the common pool?

**Answer:** Blocked workers cannot run other tasks; the pool does not guarantee enough compensating threads for all blocking or unmanaged synchronization.

**19.** When should a dedicated `Executor` be passed to `CompletableFuture`?

**Answer:** When workload isolation is needed, especially for blocking I/O or separate resource limits.

**20.** How do you verify an optimization actually worked?

**Answer:** Run the same workload, compare allocation, GC, pool metrics, throughput, and p95/p99 latency, and verify correctness.

## 11. Official documentation and tools

- [Oracle Java SE 25 — ThreadMXBean (com.sun.management)](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): per-thread allocation bytes and capability checks.
- [Oracle Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): object streams and primitive specializations.
- [Oracle Java SE 25 — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool, work stealing, and monitoring metrics.
- [Oracle Java SE 25 — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async methods, common pool, and `Executor`-taking overloads.
- [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, JMC, and diagnostic tooling.
- [Oracle Java SE 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): allocation, GC, CPU, thread stalls, and JFR analysis.
- [Oracle Java SE 25 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): collectors, heap, and GC tuning approach.
- [Oracle Java SE 26 — Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html): GC logs and signs of retained memory.
- [OpenJDK JMH](https://github.com/openjdk/jmh): harness for Java microbenchmarks.

**Takeaway:** Boxing is an avoidable allocation source when primitives fit, though only a profiler reveals how many objects the JIT actually allocates. JFR and GC logs expose allocation sites, collections, and pauses; common pool metrics expose scheduling health, though most are estimates. Measure the same workload, correlate signals along a timeline, and verify latency/throughput before concluding a change is an optimization.
