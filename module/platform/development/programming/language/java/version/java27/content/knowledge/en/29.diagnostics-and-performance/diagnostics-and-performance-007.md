# Optimizing CPU, Allocation, and I/O Based on Measured Data

A Java 27 application can respond slowly due to **CPU saturation**, **excessive temporary object allocation**, **I/O waits**, or a combination of all three. Without measuring first, changes such as adding threads, switching garbage collectors, making every call asynchronous, or adding caches may fail to solve the issue and can even make the application worse.

The core principle of **Optimizing CPU, Allocation, and I/O Based on Measured Data**, in the **Diagnostics and Performance** chapter of the Java 27 module, is:

> **Define the problem → record a baseline → measure the right resource → form a hypothesis → apply a controlled change → re-measure → keep or revert.**

This lesson uses tools appropriate for Java 27: **Java Flight Recorder (JFR)**, **JDK Mission Control (JMC)**, **`jcmd`**, **`jfr`**, **Unified JVM Logging**, **`ThreadMXBean`**, **`System.nanoTime()`**, and **Native Memory Tracking (NMT)**. For method-level microbenchmarks, it explains OpenJDK's **JMH**, which is an external toolkit rather than a built-in JDK package.

## 1. Performance Is a Problem with Measurable Targets

Performance optimization is not making a loop look shorter. It is improving **one or more meaningful metrics** under defined conditions while preserving functional correctness.

Common metrics:

| Metric | Question answered | Key caveats |
|---|---|---|
| **Throughput** | How many requests or jobs complete per second? | Excessively high load can spike latency |
| **Latency** | How long does a request take end-to-end? | Inspect percentiles rather than just the mean |
| **p50 / p95 / p99** | What latency do 50%, 95%, and 99% of requests stay under? | Exposes the distribution tail and queuing bottlenecks |
| **CPU utilization** | How busy is the CPU relative to usable quota? | 100% of one core differs from 100% of the host |
| **CPU time** | How much CPU execution time did code actually consume? | Differs from **wall-clock time** |
| **Allocation rate** | How many bytes of new objects are allocated per second / per request? | High does not necessarily mean a leak |
| **Live heap / retained size** | How much memory must remain live after GC? | Differs from cumulative bytes allocated |
| **GC pause / GC overhead** | How do GC pauses and CPU cost affect latency and CPU? | Do not look solely at GC count |
| **I/O latency** | How long do network, DB, or file operations take? | Includes connection waits, queues, and transfer |
| **Error / timeout rate** | How many operations fail or require retries? | Faster responses with more errors may fail targets |

### 1.1. Choose success criteria before changing code

Suppose an order-processing API has:

~~~text
Throughput:       200 requests/s
p50 latency:       80 ms
p95 latency:      650 ms
p99 latency:     1500 ms
Error rate:       0.3%
CPU utilization:  45% quota
~~~

These numbers are **hypothetical examples**, not real measurements from a project.

A good target might be:

~~~text
At 200 requests/s load:
- p95 reduced below 350 ms
- p99 reduced below 800 ms
- error rate does not increase
- CPU and memory remain within budget
~~~

If an optimization cuts p50 by 10 ms while doubling p99, that change may **fail user goals**.

### 1.2. Never optimize for a single number alone

Reducing allocations can trade off for higher CPU usage. Larger buffers reduce read syscalls at the expense of higher per-connection memory. Caching can reduce I/O while retaining more objects on the heap.

Every change involves **trade-offs**; monitor related metrics together.

## 2. Identifying CPU-Bound, Allocation-Heavy, and I/O-Bound Work

These three categories are rarely completely isolated. A single request can wait on the network, allocate heavily while parsing JSON, and then burn CPU computing results.

| Bottleneck type | Indicative signals | Measure first |
|---|---|---|
| **CPU-bound** | CPU near quota, hot methods in profiler, more concurrency does not raise throughput | CPU profiles, CPU time, hotspots, and contention |
| **Allocation-heavy** | High allocation rate, frequent GC, many short-lived objects | JFR allocations, GC logs, bytes/request |
| **I/O-bound** | Spare CPU available while requests wait on sockets, databases, or filesystems | End-to-end spans, `SocketRead`/`Write`, file events, connection pools |
| **Lock contention** | Threads waiting on locks; CPU may be low or high depending on the case | JFR monitor/park events, thread dumps |
| **Memory retention** | Post-GC heap climbs over time | Live set, heap dumps, retaining paths |
| **Native memory** | RSS climbs while heap stays relatively steady | NMT, OS metrics, direct/native allocations |
| **Mixed workload** | Dominant cost shifts by stage | Split spans/timers per stage |

**Low CPU utilization does not prove the application has spare capacity to handle more requests.** The connection pool may be full, the database slow, or every request queued behind a single lock.

**High CPU utilization does not prove you merely need more CPU cores either**: most CPU might be consumed by GC, redundant encoding, or a retry storm.

## 3. Distinguishing Wall Time from CPU Time

**Wall time** is the actual elapsed time from start to finish of an operation.

**CPU time** is the total time a thread actually spent executing on a CPU during that interval as measured by the JVM/OS.

Hypothetical examples:

| Task | Wall time | CPU time | Interpretation |
|---|---:|---:|---|
| Prime calculation | 300 ms | 280 ms | Primarily CPU-bound |
| Waiting on an HTTP response | 300 ms | 8 ms | Primarily waiting |
| Parsing a large JSON response | 300 ms | 230 ms | Likely CPU-heavy |
| Waiting for a connection from a pool | 300 ms | 2 ms | Resource contention, not CPU |

**Wall time is not simply total CPU time.** In multi-threaded programs, total CPU time summed across threads can exceed the wall time of a request.

### 3.1. Measuring duration with `System.nanoTime()`

~~~java
long started = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - started;
double elapsedMillis = elapsedNanos / 1_000_000.0;

System.out.printf("Elapsed: %.3f ms%n", elapsedMillis);
~~~

`doWork()` is a placeholder application method. **`System.nanoTime()`** is intended for measuring **elapsed intervals** within the same process, not calendar timestamps.

Do not use **`Instant.now()`**, **`LocalDateTime.now()`**, or **`System.currentTimeMillis()`** for precise benchmark timing: wall-clock system time can be adjusted.

### 3.2. `ThreadMXBean` and its limitations

**`java.lang.management.ThreadMXBean`** can provide per-thread CPU time when supported and enabled by the JVM.

Complete example **`CpuVsWaitDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public class CpuVsWaitDemo {

    @FunctionalInterface
    interface Task {
        void run() throws Exception;
    }

    private static volatile long result;

    static long countPrimes(int max) {
        long count = 0;

        for (int n = 2; n <= max; n++) {
            boolean prime = true;

            for (int d = 2; d <= n / d; d++) {
                if (n % d == 0) {
                    prime = false;
                    break;
                }
            }

            if (prime) {
                count++;
            }
        }

        return count;
    }

    static void measure(String label, Task task) throws Exception {
        ThreadMXBean bean =
            ManagementFactory.getThreadMXBean();

        boolean canReadCpu =
            bean.isCurrentThreadCpuTimeSupported()
                && bean.isThreadCpuTimeEnabled();

        long wallBefore = System.nanoTime();

        long cpuBefore = canReadCpu
            ? bean.getCurrentThreadCpuTime()
            : -1L;

        task.run();

        long cpuAfter = canReadCpu
            ? bean.getCurrentThreadCpuTime()
            : -1L;

        long wallAfter = System.nanoTime();

        double wallMs =
            (wallAfter - wallBefore) / 1_000_000.0;

        System.out.printf("%s: wall=%.3f ms", label, wallMs);

        if (cpuBefore >= 0 && cpuAfter >= 0) {
            double cpuMs =
                (cpuAfter - cpuBefore) / 1_000_000.0;

            System.out.printf(", cpu=%.3f ms", cpuMs);
        } else {
            System.out.print(", cpu=n/a");
        }

        System.out.println();
    }

    public static void main(String[] args) throws Exception {
        measure("CPU", () -> {
            result = countPrimes(150_000);
        });

        measure("WAIT (simulated)", () -> {
            Thread.sleep(300);
        });

        System.out.println("Primes: " + result);
    }
}
~~~

Run:

~~~bash
javac CpuVsWaitDemo.java
java CpuVsWaitDemo
~~~

**WAIT** uses **`Thread.sleep(300)`** purely to simulate waiting, **not as a real I/O benchmark**. `ThreadMXBean` may not support CPU time in every environment, may return **`-1`**, and CPU-time behavior for virtual threads differs from platform threads. The example deliberately measures the **platform main thread**, and makes no claim that this gives exact CPU time for every virtual thread.

Running the program once illustrates measurement mechanics, not a conclusive performance benchmark. JIT warm-up, scheduling, and background load vary timings.

## 4. Evidence-Based Optimization Workflow

~~~mermaid
flowchart TD
    A["Define goals and workload"]
    B["Record baseline: throughput, latency, errors, CPU, memory"]
    C["Isolate CPU / allocation / I-O / contention"]
    D["Profiler and traces: locate hot paths"]
    E["Testable change hypothesis"]
    F["Change one primary factor"]
    G["Re-run identical workload"]
    H{"Goals met with no regressions?"}
    I["Keep change, record evidence"]
    J["Revert or form a new hypothesis"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No| J --> C
~~~

### 4.1. What makes a good baseline?

- **JDK:** version, build, vendor, JVM flags, collector.
- **Host:** available CPUs, container CPU quota, RAM limit.
- **Application:** commit/build, connection pool settings, caches, logging.
- **Workload:** endpoints, request mix, payload sizes, concurrent users.
- **Timing:** warm-up, steady-state, total duration, sampling period.
- **Dependencies:** database, external caches, network, rate limits, response times.
- **Results:** p50/p95/p99, throughput, errors, CPU, allocations, GC, I/O.
- **Anomalies:** deploys, autoscaling, GC spikes, network errors, noisy neighbors.

If you measure the baseline with a 1 KB payload and measure post-optimization with a 2 MB payload, the comparison is meaningless.

### 4.2. User-level vs. JVM-level measurement

**Black-box metrics:** how long users wait, how many requests succeed, what p99 looks like.

**White-box diagnostics:** CPU samples, allocations, GC pauses, socket waits, locks, thread states.

Both layers complement each other. A profile showing a hot method does not tell you whether that method drives p99 latency; correlate it with the request path.

## 5. Current Diagnostic Tools in Java 27

| Tool | Purpose | Notes |
|---|---|---|
| **Java Flight Recorder (JFR)** | Records JVM and app events: CPU samples, allocations, GC, I/O, locks | API in module **`jdk.jfr`**; settings affect overhead |
| **JDK Mission Control (JMC)** | Inspect and analyze JFR recordings | Standalone tool/app; not always bundled with JDK |
| **`jcmd`** | Sends diagnostic commands to a running JVM | Includes **`JFR.start`**, **`JFR.dump`**, **`Thread.print`**, **`GC.heap_info`** |
| **`jfr`** | Views summaries and contents of **`.jfr`** files | E.g., **`summary`**, **`print`** |
| **Unified Logging** | Captures GC, safepoint, class loading, and JVM events | Configured via **`-Xlog`** |
| **`ThreadMXBean`** | CPU time / thread diagnostics where supported by JVM | Not a comprehensive profiler |
| **JMH** | Microbenchmarks with proper warm-up and statistics | OpenJDK project outside standard JDK APIs |
| **Native Memory Tracking** | Tracks HotSpot-managed native memory allocations | Must be enabled at JVM startup; adds overhead |
| **APM / tracing / metrics** | Measures end-to-end latency and dependency calls | Understand sampling method and instrumentation cost |
| **OS/container metrics** | CPU quota/throttling, RSS, network, disk | Separates JVM bottlenecks from environment limits |

### 5.1. JFR is not a "commercial feature requiring unlocking"

Very old guides referencing **`VM.unlock_commercial_features`** or requiring **`-XX:+FlightRecorder`** are outdated for Java 27. In current JDKs, JFR is built in; use **`-XX:StartFlightRecording`** or **`jcmd JFR.start`**.

### 5.2. Do not assume which events were recorded

JFR provides **`default.jfc`** and **`profile.jfc`** configurations:

- **`default.jfc`** targets low-overhead continuous observation over longer periods.
- **`profile.jfc`** records more events for deeper analysis within bounded windows.

An event may be disabled or subject to thresholds/sampling that omit short occurrences. **Not seeing an event in a recording does not prove it never happened.**

## 6. Recording JFR at Java Startup

Example with main class **`MyApplication`**:

~~~bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile,dumponexit=true MyApplication
~~~

For long-running programs, bound the recording window or retention per storage policy:

~~~bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile,duration=60s MyApplication
~~~

These are **illustrative commands** for operators, not commands executed during authoring.

Open `.jfr` files in JDK Mission Control or inspect with the CLI:

~~~bash
jfr summary app.jfr
~~~

~~~bash
jfr print --events jdk.SocketRead,jdk.SocketWrite app.jfr
~~~

**`jfr print`** prints only events already present in the file. Event names and enabled/threshold states appear in the recording configuration and metadata. Never dump millions of events straight to a production terminal; filter and analyze within an appropriate time window.

### 6.1. Attaching JFR to a running JVM

Identify an authorized Java PID, then run:

~~~bash
jcmd <pid> JFR.start name=perf-check settings=profile duration=60s filename=perf-check.jfr
~~~

Check recording status:

~~~bash
jcmd <pid> JFR.check
~~~

To extract data from a running recording:

~~~bash
jcmd <pid> JFR.dump name=perf-check filename=perf-snapshot.jfr
~~~

**`JFR.dump`** writes a file **without stopping the recording**. Use **`JFR.stop`** when you want to stop a running recording:

~~~bash
jcmd <pid> JFR.stop name=perf-check
~~~

Replace **`<pid>`** with a valid PID and verify where files are written; write permissions, disk space, container mounts, and JVM attach policy all affect execution.

### 6.2. Pick a representative capture window

Do not pick a random 60 seconds when traffic has dropped near zero. Capture while the symptom is occurring, or replay a workload with the **same request mix and load level** as the baseline.

For an issue appearing 2 minutes after warm-up, a recording taken earlier misses the cause.

## 7. Reading JFR: CPU Samples, Allocations, I/O, and Locks

### 7.1. CPU samples

In JFR/JMC, inspect **execution samples**, call trees, and heavily represented stack traces.

Questions to ask:

1. Which methods/packages dominate samples?
2. Is CPU spent in business logic, JSON parsing, compression, crypto, GC, or framework code?
3. Does the hot method actually lie on the critical path of slow requests?
4. Does CPU time scale with input size or request count?
5. Is there CPU throttling or core contention on the host/container?

**Sampling is not exact instruction counting.** Sampling rate, JIT inlining, stack unwinding, and recording duration affect accuracy. Never treat a 0.1% difference between two stacks as conclusive proof.

### 7.2. Allocation profiling

Allocation-related JFR events include **`jdk.ObjectAllocationSample`**, **`jdk.ObjectAllocationInNewTLAB`**, and **`jdk.ObjectAllocationOutsideTLAB`**; which appear depends on JDK version and configuration.

Focus on:

- Which object types are allocated most?
- Which stack traces allocate large byte volumes?
- How many bytes per request?
- Are temporary `byte[]` or `String` instances created inside hot loops?
- Does the allocation rate correlate with GC pauses or GC CPU time?

Allocation samples **are not a complete inventory of every allocated object**. Use them to spot patterns and prioritize investigation rather than treating event counts as exact byte totals unless you understand the sampling scheme.

### 7.3. I/O and contention

Events like **`jdk.SocketRead`**, **`jdk.SocketWrite`**, **`jdk.FileRead`**, **`jdk.FileWrite`**, **`jdk.JavaMonitorEnter`**, and **`jdk.ThreadPark`** help isolate waits.

Inspect **durations**, endpoints, threads, stack traces, and occurrence counts in context. A long **`SocketRead`** may reflect waiting on a remote server rather than slow JVM CPU.

In particular, **JFR thread events do not capture every waiting cause with absolute precision**; combine them with application traces, connection pool timers, and downstream metrics.

### 7.4. Flame graphs and call trees

A flame graph uses horizontal width to represent sample proportions across an observation set—it is **not a timeline** and does not automatically equal exact milliseconds per method.

For a hot path:

- Read from the request/service package down through callers and callees.
- Separate CPU-burning code from I/O-blocked code.
- Look higher up the stack: a hot parser method might simply be called **20 unnecessary times** rather than the parser itself being slow.

## 8. CPU: Prioritize Algorithms and Work Reduction

Before micro-optimizing small arithmetic, ask:

- Are we processing the exact same data repeatedly?
- Is there a high-complexity algorithm?
- Are we hitting the database once per item (N+1 queries)?
- Can we filter earlier at the source instead of processing everything?
- Is JSON serialization or logging eating significant CPU?

**Doing less work usually yields larger gains than tweaking Java syntax.**

### 8.1. Example: Lookup in a `List` vs. a `Set`

Testing membership of many keys against a large list with **`List.contains`** inside a loop yields roughly **O(n × m)** complexity.

Building a **`HashSet`** once before running many queries costs roughly **O(n)** up front, then averages near **O(1)** per lookup given reasonable hash distribution.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

List<Integer> allowed = new ArrayList<>();

for (int i = 0; i < 20_000; i++) {
    allowed.add(i);
}

List<Integer> queries = List.of(4, 100, 45_000);

// Simple, yet scans the list for every query.
long listHits = queries.stream()
    .filter(allowed::contains)
    .count();

// Build an indexed set and reuse it.
Set<Integer> lookup = new HashSet<>(allowed);

long setHits = queries.stream()
    .filter(lookup::contains)
    .count();

System.out.println(listHits == setHits);
~~~

**Do not conclude `HashSet` is always faster**: for tiny lists, very few lookups, or when hashing/allocation overhead outweighs lookup savings, a `List` can be better. Measure with real sizes and distributions.

### 8.2. Standalone example with correctness checks

Create **`MembershipComparisonDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class MembershipComparisonDemo {

    private static volatile long observed;

    static long countHits(
        List<Integer> queries,
        java.util.function.Predicate<Integer> contains
    ) {
        long hits = 0;

        for (Integer query : queries) {
            if (contains.test(query)) {
                hits++;
            }
        }

        return hits;
    }

    static long timed(
        String label,
        List<Integer> queries,
        java.util.function.Predicate<Integer> contains
    ) {
        long start = System.nanoTime();

        long hits = countHits(queries, contains);
        observed = hits;

        double elapsedMs =
            (System.nanoTime() - start) / 1_000_000.0;

        System.out.printf(
            "%s: hits=%d, %.3f ms%n",
            label, hits, elapsedMs
        );

        return hits;
    }

    public static void main(String[] args) {
        List<Integer> allowed = new ArrayList<>();
        List<Integer> queries = new ArrayList<>();

        for (int i = 0; i < 20_000; i++) {
            allowed.add(i);
        }

        for (int i = 0; i < 5_000; i++) {
            queries.add(i * 3);
        }

        for (int i = 0; i < 5_000; i++) {
            queries.add(i + 20_000);
        }

        Set<Integer> lookup = new HashSet<>(allowed);

        long slow = timed("List", queries, allowed::contains);
        long indexed = timed("HashSet", queries, lookup::contains);

        if (slow != indexed) {
            throw new AssertionError("Mismatched results");
        }

        System.out.println("Observed: " + observed);
    }
}
~~~

Run:

~~~bash
javac MembershipComparisonDemo.java
java MembershipComparisonDemo
~~~

This example teaches **comparing identical inputs and checking correctness**, **not reliable microbenchmarking**. Execution order, warm-up, data, and JIT behavior can shift timings on a single run.

**The cost of constructing `HashSet`** lies outside the timed membership call here; in real systems, include that build cost if you construct a new set per request.

### 8.3. Do not confuse more threads with CPU optimization

If CPU is already near quota, adding concurrency can increase context switches, cache misses, and p99 latency.

For CPU-heavy independent tasks, bound parallelism to core counts/quotas and measured evidence. **Virtual threads** help many I/O-waiting tasks; they **do not make a single CPU calculation run faster**.

## 9. CPU Profiling: A Hot Method May Not Be the Root Cause

Suppose a profiler shows:

~~~text
OrderController.handle
  └─ OrderService.create
       └─ PriceService.calculate
            └─ CurrencyConverter.convert    35% samples
~~~

Two hypotheses:

1. **`CurrencyConverter.convert`** uses a slow algorithm.
2. **`PriceService.calculate`** calls `convert` **100 times unnecessarily** when once would suffice.

Optimizing `convert` without fixing the call count may yield small savings. Pair CPU samples with **operation counts**, input sizes, and call-path context.

### 9.1. When suspecting lock contention

If JFR highlights long monitor enter or park events:

- Identify which lock is held longest, who owns it, and why critical sections take long.
- Move slow I/O out of critical sections if contracts permit.
- Reduce shared mutable state or lock hold duration.
- Do not rewrite `synchronized` into complex lock-free code without measurements.

In Java 27, **JEP 491** changed virtual-thread pinning behavior for `synchronized` back in JDK 24; do not optimize based on outdated pinning assumptions without checking your current runtime.

## 10. Allocation: High Object Creation Does Not Equal a Memory Leak

**Allocation rate** is the rate at which new objects are allocated; **retained heap** is the memory that remains reachable.

| State | Interpretation |
|---|---|
| High allocation, stable live heap | Many short-lived objects; may add GC load |
| Low allocation, rising live heap | Data likely retained long-term; investigate retention |
| High allocation, rising live heap | Both heavy churn and retention; inspect both |
| Low heap, rising RSS | Likely native/direct memory, thread stacks, or off-heap regions |

The JVM allocates short-lived objects very efficiently. **The goal is not zero allocation**, but trimming unnecessary allocation when it measurably hurts CPU, GC, or latency.

### 10.1. Units to track

- **bytes/request:** how many bytes are allocated per request?
- **MB/s or GB/s:** allocation rate during steady state.
- **top allocating types / stacks:** where objects are created.
- **post-GC occupancy:** how much data survives GC.
- **GC pause distribution:** application stop times.
- **GC CPU time:** fraction of CPU spent on GC.

For example, if a service averages **2 MB/request** at **500 requests/s**, total allocation is roughly **1 GB/s**. That does **not** mean the heap grows by 1 GB every second, because GC reclaims short-lived objects.

### 10.2. Common allocation sources

- Creating **`String`** and **`byte[]`** via repeated encoding conversions.
- Allocating intermediate collections per record.
- Unnecessary string splitting or regex compilation inside hot loops.
- Boxing primitives into wrapper objects across large datasets.
- Repeatedly parsing or serializing identical payloads.
- Materializing entire response bodies in RAM when streaming works.
- Constructing exceptions and stack traces on hot paths where errors occur routinely.

**There is no rule banning `String`, `Stream`, or `Optional`.** They often make code cleaner; change them only when profiles show a meaningful cost on your workload.

## 11. Selective Allocation Optimization

### 11.1. Avoid materializing entire structures just to get a size

Suppose a request only needs the total byte size of a file.

An approach that creates memory pressure:

~~~java
byte[] allBytes = java.nio.file.Files.readAllBytes(path);

long size = allBytes.length;
~~~

For huge files, **`readAllBytes`** allocates a massive heap array. When only the file size is needed:

~~~java
long size = java.nio.file.Files.size(path);
~~~

These two have **different semantics**:

- **`Files.size`** returns filesystem size metadata at call time; it does not inspect contents and can race with concurrent writers.
- **`readAllBytes`** loads file contents into RAM; use it when you actually need to process all bytes.

Do not swap blindly if business logic requires reading and validating contents. This illustrates **eliminating unnecessary work**, not a syntax trick.

### 11.2. Reducing boxing on large data paths

~~~java
long total = 0;

for (int i = 0; i < values.length; i++) {
    total += values[i];
}
~~~

With **`values`** as **`int[]`**, the loop operates directly on primitives; using **`List<Integer>`** adds boxing/unboxing and object overhead.

Do not blindly turn every collection into a raw array. Measure throughput, allocation, and API complexity first.

### 11.3. Reusing buffers responsibly

Reusing a single byte buffer in a sequential read loop avoids allocating a fresh buffer on every read:

~~~java
byte[] buffer = new byte[64 * 1024];

int read;

while ((read = input.read(buffer)) != -1) {
    output.write(buffer, 0, read);
}
~~~

**`input`** and **`output`** must be streams opened and managed in the proper scope. This does not make a buffer thread-safe if shared across concurrent requests.

Never share a **static mutable buffer** across threads without a synchronization contract; cutting allocations at the cost of data races and corruption is a failure.

### 11.4. When can lower allocation perform worse?

A custom object pool may reduce allocations while increasing:

- Live object count and old-generation occupancy.
- Lock contention.
- Reset overhead and bugs from stale object state.
- Security risks if prior request data lingers in pooled buffers.

Modern JVM/GCs handle small Java objects well; object pooling is not a default recommendation. Use it only when **measured**, with clear ownership and thorough testing.

## 12. GC: Read Measurements Before Tuning the Collector

Unified Logging is the current JVM logging mechanism; do not use obsolete GC logging flags as default advice.

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags MyApplication
~~~

You can bound output via log rotation:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M MyApplication
~~~

Check which tags/levels your JVM supports:

~~~bash
java -Xlog:help
~~~

### 12.1. What to examine in a GC log

- Pre- and post-GC heap usage: flat or climbing?
- Pause history and tail pause distribution, not just averages.
- Is GC running often because allocation rate is high or because heap is too small?
- How much CPU does GC consume under load?
- Are there anomalies like allocation failures, humongous allocations, or promotion pressure?
- Does rising post-GC occupancy correlate with caches or retention?

**GC logs cannot identify which objects are kept alive.** If you suspect a memory leak, inspect class histograms, heap dumps, or paths to GC roots.

### 12.2. When should you tune `-Xmx` or the collector?

Only after capturing a baseline and identifying the cause. For example:

- A heap too small for the true live set triggers excessive GC.
- A heap too large can breach container memory budgets.
- Different collectors trade off throughput, pause times, and CPU overhead.
- Concurrent collectors can cut pauses while consuming significant concurrent CPU.

Modern options such as **G1**, **ZGC**, or **Shenandoah** (depending on JDK build/distribution) have distinct profiles. Never declare one collector universally optimal for all Java 27 applications.

**Never change collector, heap size, and application code in the same test**: you will not know which change caused the outcome.

## 13. Distinguishing High Allocation from Retention Leaks

When post-GC heap keeps growing across cycles:

1. Confirm traffic or working-set data has not grown proportionally.
2. Inspect class histograms and top growing types.
3. When authorized, take a heap dump in a secure environment.
4. Trace retaining paths (**GC roots → large objects**).
5. Check static caches, listeners, `ThreadLocal`s, `Future`s, queues, and class loaders.
6. Fix lifecycles/eviction, then re-measure post-GC heap and p99.

Example diagnostic commands:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

For deeper investigation:

~~~bash
jcmd <pid> GC.heap_dump heap.hprof
~~~

**Warning:** heap dumps can cause pauses, consume disk, and contain **tokens, passwords, and personal data**. Never run them on production without authorization, security planning, and impact assessment. Some diagnostic commands carry far higher cost than sampled JFR recordings.

## 14. Native Memory Does Not Live Entirely in the Heap

A JVM process includes:

- Java heap.
- Metaspace/class metadata.
- JIT code cache.
- Thread stacks and runtime structures.
- Direct buffers/native allocations.
- Memory-mapped regions.
- JNI/foreign-code libraries.

Hence process **RSS** can exceed **`-Xmx`**. Never diagnose a Java heap leak from RSS alone.

### 14.1. Native Memory Tracking

To inspect native memory **managed by HotSpot JVM itself**, enable NMT at startup:

~~~bash
java -XX:NativeMemoryTracking=summary MyApplication
~~~

Once the JVM is running:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
~~~

Run the workload for an interval, then:

~~~bash
jcmd <pid> VM.native_memory summary.diff
~~~

**NMT must be enabled at JVM startup**; there is no simple way to turn full tracking on after launch.

NMT carries performance and memory overhead, so weigh carefully before enabling in production. It **does not track native allocations made directly by third-party/JNI libraries**, so OS or native tools are still needed if leaks live outside the JVM.

## 15. I/O-Bound Work: Measure Wait Locations Before Adding Threads

A request may be bottlenecked by:

- Waiting for a connection from a database pool.
- Slow database query execution.
- Network RTT, DNS, or TLS handshakes.
- Waiting on an upstream/downstream HTTP server.
- Reading files on slow volumes or shared filesystems.
- Serialization/deserialization after receiving data.
- Queuing behind a service concurrency limit.

Each cause requires a **different remedy**. Spawning 1,000 virtual threads makes waiting cheaper per thread, yet does not speed up the database or increase available connections.

### 15.1. Breaking request time into stages

Example:

~~~text
Total:                  450 ms
- Acquire DB connection: 180 ms
- Database query:        35 ms
- HTTP downstream:      150 ms
- Parse/transform:       70 ms
- Other:                 15 ms
~~~

These numbers are **illustrative placeholders**.

If acquiring a connection takes **180 ms**, optimizing the **70 ms** parse step down to zero CPU saves at most ~70 ms in a simple sequential flow. More importantly, the immediate issue may be connection pool capacity or queuing.

### 15.2. Using per-stage tracing and metrics

When instrumenting:

- Propagate **`request-id`/`trace-id`** to correlate spans.
- Time **connection acquisition** separately from **query execution**.
- For HTTP, separate DNS/connect/TLS/time-to-first-byte/body-receive when supported by your client.
- Record status codes, timeouts, retry counts, and payload sizes.
- Distinguish client-side queuing time from server processing time.
- Never log sensitive bodies, tokens, or query parameters solely for tracing.

With pooled HTTP clients, waiting for a pooled connection can be the real bottleneck even when the remote endpoint responds quickly once called.

## 16. Optimizing I/O: Reduce Work Instead of Just Raising Concurrency

Changes that can help, each requiring measurement:

| Measured cause | Candidate change | Verification metrics |
|---|---|---|
| DB N+1 queries | Batching or consolidated queries | Queries/request, DB time, p95 |
| Oversized HTTP payloads | Pagination, field projection, or agreed compression | Bytes/request, encode/decode CPU, latency |
| Reading huge files into RAM | Stream with bounded buffers | Peak heap, allocations, throughput |
| Repeatedly opening connections | Reuse **`HttpClient`** / proper connection pools | Handshake count, connection latency |
| Too many concurrent DB calls | Bound in-flight calls via pools/semaphores | Queue wait, timeouts, DB saturation |
| Excessive synchronous logging | Adjust log levels/safe batching | Disk I/O, CPU, dropped logs |
| Retry storms | Backoff, jitter, circuit breaking per contract | Retry rate, error rate, downstream load |
| Saturated bandwidth | Trim payloads, apply appropriate caching | Network bytes, throughput |
| Sequential file reads with excessive syscalls | Proper buffering or copy APIs | File read count, I/O latency |

**Do not assume batching, compression, or caching always cuts latency.** Compression costs CPU; large batches increase wait time while accumulating items; caches introduce staleness risk and memory consumption.

## 17. Example: Streaming a File and Measuring Real Elapsed Time

To compute the SHA-256 checksum of a large file, you do not need to read the entire file into a single `byte[]`.

Create **`StreamingDigestDemo.java`**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public class StreamingDigestDemo {

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                "Usage: java StreamingDigestDemo <file>"
            );
            return;
        }

        Path path = Path.of(args[0]);
        MessageDigest digest =
            MessageDigest.getInstance("SHA-256");

        byte[] buffer = new byte[64 * 1024];
        long totalBytes = 0;
        long started = System.nanoTime();

        try (InputStream input = Files.newInputStream(path)) {
            int read;

            while ((read = input.read(buffer)) != -1) {
                digest.update(buffer, 0, read);
                totalBytes += read;
            }
        }

        long elapsed = System.nanoTime() - started;

        System.out.println("Bytes: " + totalBytes);
        System.out.println(
            "SHA-256: " + HexFormat.of().formatHex(digest.digest())
        );
        System.out.printf(
            "Elapsed: %.3f ms%n",
            elapsed / 1_000_000.0
        );
    }
}
~~~

Run on a file **you control**:

~~~bash
javac StreamingDigestDemo.java
java StreamingDigestDemo data.bin
~~~

Advantages:

- Uses a fixed-size buffer.
- Never allocates an array holding the entire file.
- Processes huge files without scaling heap proportionally to file size.
- Outputs the SHA-256 digest to verify correctness after changes.

**Measurement limits:** elapsed time includes both disk reads and digest hashing; OS page cache, drive speed, cache warmth, and crypto acceleration strongly influence timings. Never declare one I/O approach faster from a single run.

### 17.1. When is `Files.readAllBytes` appropriate?

If files are small, their full contents must be processed repeatedly, and memory constraints are guaranteed, **`Files.readAllBytes`** can be simpler and well suited.

Choose streaming to **bound memory footprint and handle large files**, not under the assumption that streaming is always faster across every workload.

## 18. Little's Law and Concurrency Bounds

A stable system obeys the approximate relation:

\[
L = \lambda \times W
\]

Where:

- **L**: average number of requests currently in the system.
- **λ**: throughput (requests/second).
- **W**: average time a request stays in the system (seconds).

Hypothetical example:

~~~text
Steady-state throughput: 400 requests/s
Average residence time:  0.25 s
In-flight requests:      400 × 0.25 = 100
~~~

If latency climbs from **0.25 s** to **1 s** at the same throughput, average in-flight requests rise to **400**. That increases memory holding request state, queue lengths, and pressure on connection pools.

**Little's Law does not guarantee** that opening 400 threads yields 400 requests/s; it describes an average identity for stable systems.

### 18.1. `Semaphore` and concurrency limits

For an external service with finite capacity:

~~~java
import java.util.concurrent.Semaphore;

final class LimitedRemoteClient {
    private final Semaphore permits = new Semaphore(20);

    String call() throws Exception {
        permits.acquire();

        try {
            return performRemoteCall();
        } finally {
            permits.release();
        }
    }

    private String performRemoteCall() {
        // Replace with real synchronous HTTP/JDBC call.
        return "OK";
    }
}
~~~

**`Semaphore(20)`** illustrates a bound, not a universal magic number. Tune limits based on throughput, queue wait, error/timeout rates, and downstream saturation.

### 18.2. Virtual threads and CPU-bound tasks

Virtual threads excel at large numbers of blocking I/O calls in Java 27. However, they do not add CPU cores. When tasks compute continuously, throughput remains capped by CPU capacity and contention.

When I/O is the bottleneck, higher wait concurrency helps until downstream saturates. When CPU is the bottleneck, adding virtual threads will not fix it.

## 19. Using Custom JFR Events to Time Business Phases

Built-in JFR events show JVM activity, while applications can add **custom events** to attach business phase names.

Standalone example **`JfrPhaseDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public class JfrPhaseDemo {

    @Name("demo.BusinessPhase")
    @Label("Business phase")
    static class BusinessPhase extends Event {
        @Label("Phase")
        String phase;

        @Label("Items")
        int items;
    }

    private static volatile long sink;

    static void process(String phase, int items) {
        BusinessPhase event = new BusinessPhase();
        event.phase = phase;
        event.items = items;
        event.begin();

        try {
            long sum = 0;

            for (int i = 0; i < items; i++) {
                sum += (long) i * i;
            }

            sink = sum;
        } finally {
            event.commit();
        }
    }

    public static void main(String[] args) {
        for (int i = 0; i < 100; i++) {
            process("calculate", 200_000);
        }

        System.out.println("Sink: " + sink);
    }
}
~~~

Run:

~~~bash
javac JfrPhaseDemo.java
java -XX:StartFlightRecording=filename=demo.jfr,settings=profile,dumponexit=true JfrPhaseDemo
~~~

Then:

~~~bash
jfr summary demo.jfr
jfr print --events demo.BusinessPhase demo.jfr
~~~

Notes:

- **`@Name("demo.BusinessPhase")`** defines the event name.
- **`begin`/`commit`** bracket the measured phase without printing logs on every iteration.
- The event must be **enabled** in JFR configuration; thresholds, sampling, and short program runtimes affect the recorded file.
- This is a compute example, not a model of a real production CPU flow.
- In modular Java projects, you may need **`requires jdk.jfr`** in your project's module descriptor.

**Never put sensitive values** such as tokens, passwords, or customer data into JFR event fields.

## 20. JMH: Benchmarking Methods Without Writing Ad-Hoc Timing Loops

To answer narrow questions such as:

> **Is `HashSet.contains` faster than `List.contains` for 10,000 keys and 1,000 queries?**

a **`System.nanoTime()`** loop around a method is usually untrustworthy due to:

- JIT compilation and warm-up.
- Dead-code elimination.
- Constant folding.
- Escape analysis and scalar replacement.
- GC interference.
- CPU frequency scaling or background load.
- Execution ordering effects between A and B.

OpenJDK's **JMH (Java Microbenchmark Harness)** is built for method-level benchmarking with warm-up, iterations, forks, and proper result consumption.

**JMH is not included in `java.base` or the JDK installation.** To compile code using **`org.openjdk.jmh.annotations`**, configure JMH dependencies and its annotation processor in your build.

### 20.1. JMH benchmark example

The snippet below is a **JMH template**, not a standalone Java file runnable directly with **`javac`** without adding JMH dependencies:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class MembershipBenchmark {

    @Param({"1000", "10000"})
    public int size;

    private List<Integer> list;
    private Set<Integer> set;
    private Integer needle;

    @Setup(Level.Trial)
    public void setup() {
        list = new ArrayList<>();
        for (int i = 0; i < size; i++) {
            list.add(i);
        }
        set = new HashSet<>(list);
        needle = size - 1;
    }

    @Benchmark
    public boolean listLookup() {
        return list.contains(needle);
    }

    @Benchmark
    public boolean setLookup() {
        return set.contains(needle);
    }
}
~~~

Key takeaways:

- **`@Param`** sweeps multiple input sizes.
- **`@Setup(Level.Trial)`** keeps dataset construction out of timed code.
- **`@Benchmark`** defines the two membership checks.
- Returning the `boolean` lets JMH consume the result so the JIT cannot discard the lookup.
- If production rebuilds the set on every request, **measure set construction cost** in a separate benchmark or combined workflow rather than benchmarking `contains` alone.
- Testing only **one fixed `needle`** does not represent real hit/miss ratios or query distributions. Broaden inputs to match reality.

### 20.2. Never substitute microbenchmarks for load tests

A 20% faster method does not mean a 20% faster API. If that method accounts for 5% of total request time, end-to-end improvement will be tiny.

Therefore, follow this workflow:

1. **JFR/tracing** identifies impactful methods.
2. **JMH** answers micro-level implementation questions.
3. **End-to-end load tests** verify results under real dependencies and concurrency.
4. **Production metrics** monitor behavior after rollout.

## 21. Amdahl's Law: Limits of Local Optimization

If a component represents fraction **p** of total processing time and you speed it up by factor **s**, the simple theoretical maximum overall speedup is:

\[
\text{Speedup} = \frac{1}{(1-p)+p/s}
\]

For instance, if **JSON parsing** takes **20%** of request time (p = 0.2) and you double its speed (s = 2):

\[
\text{Speedup} = \frac{1}{0.8 + 0.1}
\approx 1.11
\]

Overall speedup is only about **11%**, not 100%.

This simplified model assumes stable work proportions without queuing effects. In loaded servers, shortening hold time on a saturated resource can have **nonlinear** effects on queue wait and p99. Measure end-to-end instead of treating Amdahl's Law as an exact prediction.

## 22. Running Valid A/B Comparisons

Reliable comparisons require:

### 22.1. Hold experimental variables steady

- Same JDK, JVM flags, GC, and memory quota.
- Same hardware or equivalent controlled test environment.
- Same traffic mix, data sizes, and DB state as far as possible.
- Same warm-up and steady-state durations.
- Never change cache, connection pool, collector, and algorithm simultaneously.
- Repeat runs multiple times rather than cherry-picking the best run.

### 22.2. Avoid always running A then B in fixed order

If A runs on an idle cool host and B runs when the host is warm or busy, conclusions can invert. Alternate or interleave runs when appropriate while maintaining proper isolation.

### 22.3. Inspect full distributions

Compare:

- Throughput at the **same error/latency budget**, or latency at the **same throughput**.
- p50, p95, p99, and sample counts.
- CPU time/request and CPU utilization.
- Allocated bytes/request and GC pauses.
- Network bytes/request, DB time, and queue wait.
- Confidence intervals or run-to-run variance where available.

A p99 shift from **800 ms** to **790 ms** amid ±100 ms noise is not strong evidence.

### 22.4. Compute improvements with meaningful formulas

For latency (lower is better):

\[
\text{Latency reduction (\%)} =
\frac{L_{\text{before}}-L_{\text{after}}}{L_{\text{before}}}\times100
\]

For throughput (higher is better):

\[
\text{Throughput gain (\%)} =
\frac{T_{\text{after}}-T_{\text{before}}}{T_{\text{before}}}\times100
\]

Do not conflate these two percentages or claim a 20% latency drop guarantees 20% higher throughput; the actual relationship depends on bottlenecks and load.

## 23. Case Study: Thumbnail Generation API

Suppose an endpoint receives an image and returns a thumbnail. Pipeline:

~~~mermaid
flowchart LR
    A["Receive request"] --> B["Read upload over network"]
    B --> C["Decode image"]
    C --> D["Resize thumbnail"]
    D --> E["Encode JPEG/WebP"]
    E --> F["Save to object storage"]
    F --> G["Return response"]
~~~

Potential bottlenecks:

- **I/O:** reading the upload, writing to object storage.
- **CPU:** decode, resize, encode.
- **Allocation:** pixel arrays, intermediate images, buffers, response serialization.

### 23.1. Hypothetical baseline

~~~text
p95 latency:                  1200 ms
CPU utilization:               92% quota
Allocation:                    12 MB/request
Top CPU:                       image encoding
Slow external storage call:    60 ms
~~~

These figures are **hypothetical**.

**Analysis:** CPU is near saturation and encoding dominates CPU samples. Adding more I/O concurrency or enlarging connection pools is unlikely to help and may pile more requests onto the CPU queue.

### 23.2. Hypothesis-driven changes

Examples:

- Downscale earlier before steps that do not need full resolution, if quality/contract allows.
- Avoid decoding the same image twice.
- Eliminate unnecessary intermediate image copies.
- Evaluate encoder settings/quality and output correctness.

**Apply one clearly measurable change group.** Then capture JFR and re-run the load test with identical images and load.

### 23.3. Interpreting hypothetical results

~~~text
p95 latency:                  850 ms
CPU utilization:              70% quota
Allocation:                   8 MB/request
Error rate:                   unchanged
Output quality:               passes validation checks
~~~

Evidence supports keeping the change if results repeat consistently without violating image quality requirements.

If allocations drop while latency stays flat, revisit your hypothesis: the bottleneck may have shifted to I/O or another stage.

## 24. Data-Driven Prioritization Model

Optimization backlogs accumulate many ideas. Prioritize by:

1. **Impact** on p95/p99, throughput, or cost.
2. **Confidence in evidence** from profiles/traces.
3. **Implementation cost and risk**.
4. **Verifiability and rollback ease**.
5. **Compatibility and correctness**.

| Measured symptom | Strong hypothesis | Priority action |
|---|---|---|
| CPU 95%, encoder takes 60% of samples | Encoder is the hot path | Profile deeply, cut redundant work or improve algorithm |
| CPU 30%, 300 ms waiting on DB pool | Pool/DB is the bottleneck | Measure query vs. queue wait, tune capacity/load |
| Allocation 1 GB/s, high GC CPU | Heavy temporary allocation on hot path | Inspect allocation stacks, eliminate intermediate objects |
| Post-GC heap climbs over hours | Retention leak | Heap dump/retaining paths, fix lifecycle |
| RSS rises while heap is stable | Native/direct memory | NMT + OS tools, check NMT scope |
| p99 spikes after retry storm | Retries amplify downstream load | Backoff, retry caps, rate limits |
| Huge log lines per request | Logging costs CPU/I/O | Measure log volume, trim unnecessary logging |
| Issues appear only on large payloads | Size-dependent complexity/buffering | Bucket measurements by payload size |

**Do not treat this table as a rulebook replacing profilers.** Use it only to form initial hypotheses.

## 25. Diagnostic and Optimization Anti-Patterns

| Mistake | Why it is dangerous | Right approach |
|---|---|---|
| Optimizing by intuition | Wastes effort off the critical path | Measure and target hot paths |
| Relying on average latency | Masks p95/p99 and queuing | Track percentiles, errors, throughput |
| Running `System.nanoTime` once and concluding | Skewed by JIT/warm-up/background load | Use JMH and repeated measurements |
| Ignoring container CPU quotas | Misinterprets CPU utilization | Measure against quota and throttling |
| Raising thread count when CPU is high | Worsens contention and p99 | Profile and bound concurrency |
| Switching GC immediately on frequent GC | Ignores allocation/retention source | Read allocation stacks and GC logs first |
| Treating allocation rate as live heap | Two distinct metrics | Measure both bytes/request and retained heap |
| Cutting allocations via shared mutable buffers | Races and data corruption | Reuse only under clear ownership |
| Pooling every small object | Grows live set and complexity | Pool only when profiles prove benefit |
| Calling `System.gc()` inside requests | Doesn't fix root retention; causes pauses | Fix retaining references |
| Using legacy `-Xloggc` flags | Replaced by Unified Logging | Use **`-Xlog:gc`** |
| Leaving heavy JFR `profile` on unboundedly | Overhead and disk exhaustion | Pick proper settings and time windows |
| Dumping raw JFR/HPROF into logs | Data exposure, disk waste, hard to parse | Restrict access, store, and sanitize safely |
| Treating JFR samples as exact CPU milliseconds | Sampling/thresholds have variance | Combine with CPU metrics and repeated runs |
| Assuming clean NMT means no native leak | NMT misses non-JVM native libraries | Combine with OS/native profilers |
| Optimizing I/O with unlimited retries | Creates retry storms | Timeouts, backoff, cancellation, idempotency |
| Adding unbounded caches | Cuts I/O at the cost of memory leaks | TTLs, max weight, and invalidation |
| Changing multiple factors at once | Impossible to attribute gains/regressions | Controlled A/B experiments |
| Benchmarking unrepresentative workloads | Optimizes for unrealistic inputs | Match real mix, sizes, and concurrency |
| Trading correctness/errors for latency | Erodes system reliability | Enforce regression checks |

## 26. Checklist for an Optimization Cycle

Before starting:

- [ ] Define latency, throughput, error, and memory SLOs/criteria.
- [ ] Record commit/build, Java 27 vendor/build, JVM flags, and environment config.
- [ ] Confirm CPU quota, heap limit, and database/network resources.
- [ ] Prepare representative workloads, inputs, and warm-up duration.
- [ ] Measure baseline using the exact methodology you will use post-change.

During analysis:

- [ ] Have JFR/traces or CPU/allocation/I/O data supporting your hypothesis.
- [ ] Distinguish CPU time from wall time, and allocation from retained heap.
- [ ] Identify the exact method/stage and input sizes triggering the bottleneck.
- [ ] Inspect GC, queue wait, retries, and lock contention where relevant.
- [ ] Assess diagnostic overhead and data sensitivity risks.

After changing code:

- [ ] Verify functional tests, output values, and business rules remain intact.
- [ ] Introduce only one primary change per comparison.
- [ ] Run sufficient iterations with matching warm-up, load mix, and conditions.
- [ ] Compare p50/p95/p99, throughput, errors, CPU, allocations, GC, and I/O.
- [ ] Document evidence, variance, trade-offs, and keep/revert decision.
- [ ] Monitor after deployment with a rollback plan ready.

## 27. Hands-On Exercises

### Exercise 1 — CPU and work measurement

1. Run **`MembershipComparisonDemo`** with `List` and `HashSet`.
2. Vary **`allowed`** sizes to 100, 1,000, and 20,000.
3. Vary query hit/miss ratios.
4. Measure `HashSet` construction cost as well if the app would rebuild it per call.
5. Record a hypothesis and compare across multiple runs.
6. Rewrite the benchmark in **JMH** if your dependency environment supports it.
7. Verify both variants always produce identical results.

### Exercise 2 — Allocation and GC

1. Measure the baseline of a text- or JSON-processing service.
2. Run a JFR `profile` capture during a controlled load window.
3. Locate top allocating types and their call stacks.
4. Pick one unnecessary intermediate object creation site.
5. Reduce allocations while preserving exact output data.
6. Compare bytes/request, CPU time, p95/p99, and GC logs.
7. Explain why latency might stay unchanged even after allocations drop.

### Exercise 3 — I/O streaming

1. Generate a large data file in an isolated test environment.
2. Run **`StreamingDigestDemo`** and record checksum and elapsed time.
3. Test 4 KiB, 64 KiB, and 1 MiB buffers on the same file.
4. Account for OS page cache effects and repeat runs.
5. Measure heap/GC and throughput.
6. Verify the checksum remains identical.
7. Analyze whether the fastest buffer size holds consistently.

### Exercise 4 — Production case study

An API shows:

~~~text
p99 latency:               2.0 s
CPU:                       25%
Allocation rate:           300 MB/s
DB connection wait p95:    1.2 s
DB query p95:              80 ms
Retry rate:                12%
~~~

Form a prioritized hypothesis, propose follow-up measurements, and sketch an A/B test.

Hint: investigate **connection wait times, downstream saturation, and retries** first—do not start by switching GCs merely because allocation rate is 300 MB/s.

## 28. Self-Check Questions

1. Why might optimizing a hot method fail to lower end-to-end p99?
2. How do wall time and CPU time differ when a thread waits on I/O?
3. When allocation rate is high while post-GC heap is flat, is there necessarily a leak?
4. Why do GC logs not directly show retaining paths?
5. What causes RSS to grow even when the Java heap stays flat?
6. How do JFR **`default.jfc`** and **`profile.jfc`** differ in purpose?
7. Why does an absent event in JFR not prove the event never occurred?
8. Which issues does JMH solve compared to a single `System.nanoTime` timing loop?
9. Why must you measure `HashSet` construction cost, not just `contains`?
10. When CPU is low but DB wait is high, what do you check first?
11. How does bounded concurrency differ from spawning unlimited virtual threads?
12. How does Amdahl's Law set realistic expectations?
13. Why must you verify correctness after performance optimizations?
14. What security and operational risks does a heap dump pose?
15. Under what criteria would you revert a change even if a microbenchmark scored faster?

## 29. Key Takeaways

- **Optimize based on measured data and clear success criteria**, never gut feelings.
- Measure **latency percentiles, throughput, and errors** alongside CPU, allocation, heap, GC, and I/O.
- **CPU time** differs from **wall time**; network/DB waits push wall time up while CPU stays low.
- **JFR/JMC** excel at observing CPU samples, allocations, GC, I/O, and contention on Java 27.
- **`jcmd`** and **`jfr`** capture, inspect, and analyze JFR; use appropriate settings and windows to control overhead.
- For CPU, prioritize **reducing work and improving algorithms** before adding threads.
- For allocations, separate **bytes allocated** from **objects retained**; cut allocations when they genuinely burden GC, CPU, or latency.
- For GC, use **`-Xlog`**, measure pauses and live sets before changing collectors or heap flags.
- For I/O, measure **queue wait, network/database latency, connection pools, and retries**, rather than blindly raising concurrency.
- **JMH** is an external microbenchmarking toolkit; end-to-end load tests remain essential.
- **NMT** observes JVM-managed native memory, yet does not replace OS profilers.
- Use identical workloads, hold variables steady, repeat measurements, and verify correctness.
- Every solid optimization comes with **before/after evidence, known scope limits, and a rollback path**.

## References

- [Oracle Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 — The `java` Command / Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle Java SE 27 — JFR Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Oracle Java SE 27 — Creating and Recording Your First Event](https://docs.oracle.com/en/java/javase/27/jfapi/creating-recording-your-first-event.html)
- [Oracle Java SE 27 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java SE 27 API — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Oracle Java SE 27 API — Flight Recorder `Event`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Oracle Java SE 27 API — `System.nanoTime`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime())
- [Oracle Java SE 27 API — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [Oracle Java SE 27 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/)
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/)
- [OpenJDK — JDK Mission Control](https://openjdk.org/projects/jmc/)
