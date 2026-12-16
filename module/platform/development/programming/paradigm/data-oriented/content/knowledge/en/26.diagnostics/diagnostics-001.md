# Distinguishing CPU Time, Wait Time, and Garbage Collection Time

## Learning Objectives

After this lesson, you can:

1. Distinguish **wall-clock/elapsed time**, **CPU time**, **off-CPU time**, **I/O/lock/queue wait time**, and **garbage collection (GC) time**.
2. Understand why a 300 ms request does not necessarily consume 300 ms of CPU, while total CPU across multiple threads can exceed elapsed time.
3. Build a timeline for a request or batch job, identify the **critical path**, and avoid double-counting time across parallel stages.
4. Use Java 17's `System.nanoTime()`, `ThreadMXBean`, and `GarbageCollectorMXBean` to observe basic metrics, while recognizing **what those APIs cannot measure**.
5. Distinguish **GC pause** affecting latency from **GC work** that may run concurrently, allocation rate, heap occupancy, and other safepoint types.
6. Know when to use **Java Flight Recorder (JFR)**, GC logging, Java Mission Control (JMC), thread dumps, CPU/off-CPU profilers, and operating system metrics.
7. Identify CPU-bound, I/O-bound, lock contention, queueing, CPU throttling, and GC pressure using **multiple consistent sources of evidence**, rather than concluding from a single metric.
8. Measure performance reproducibly: define workload, warm-up, identical input, identical correctness, p50/p95/p99, concurrency, and JVM environment.
9. Interpret diagnostics through Data-Oriented Programming (DOP) and Data-Oriented Design (DOD): reduce object allocations, improve locality, and apply batch/SoA/SIMD **when they actually address a measured bottleneck**.
10. Design an investigation and improvement-verification plan with acceptance thresholds, rollback, and sufficient data reporting for others to reproduce.

---

## 1. The First Problem: "Slow" Has Many Different Causes

A service receives 1,000 requests/s. The dashboard shows:

- p95 latency: **420 ms**, exceeding the 200 ms target.
- Average process CPU: **35%** according to existing operational metrics.
- Heap memory fluctuates up and down.
- GC runs, and the database also has slow queries.

Should we switch from an object graph to `double[]`? Increase the thread pool? Increase the heap? Optimize SQL? Enable SIMD?

**We cannot choose yet.** The observations above do not show where requests spend their time. If 300 ms is spent waiting on the database, a 10x faster SIMD addition loop might improve response time by only a few milliseconds. Conversely, if most CPU is spent allocating/decoding millions of objects and GC runs frequently, changing the representation or using batch processing may be worth trying.

This lesson, **"Distinguishing CPU Time, Wait Time, and Garbage Collection Time"**, belongs to the **Diagnostics** chapter of the **DATA_ORIENTED_PROGRAMMING** module. In DOP, we prioritize data with explicit contracts, separate processing from storage structure, and manage state explicitly; DOD helps us reason about memory layout, locality, ECS, batching, and SIMD. However, every performance optimization must begin with **accurate measurement and time classification**.

### 1.1. Example of Two Requests with the Same Elapsed Time

| Request | Elapsed | CPU in processing | Wait |
|---|---:|---:|---:|
| A — Heavy numeric computation | 200 ms | ~185 ms | ~15 ms |
| B — External service call | 200 ms | ~12 ms | ~188 ms |

Both requests have the **same latency**, yet their solutions are completely different:

- For A, inspect CPU hot paths, allocations, cache misses, vectorization, or the algorithm.
- For B, investigate the network, dependencies, timeouts/retries, connection pools, queueing, and potential lock waiting.

These numbers are illustrative only; CPU time does not always equal elapsed minus wait due to scheduling, preemption, async execution, and CPU usage on other threads.

### 1.2. A Hypothesis Must Have Falsifiable Measurements

Instead of:

> "The system is slow because of GC."

Write:

> "During the 15-minute window when p99 increased, GC pause occurrences correlated in time with the delayed requests; allocation rate doubled, and JFR recorded large allocation sites along the DTO transformation path. We plan to reduce allocations and compare pauses, CPU, and p99 under the same workload."

Any conclusion must separate:

- **Observed facts**: metrics, logs, traces, profiles.
- **Causal inference**: why time increased.
- **Proposed change**: what to optimize.
- **Verification**: what must decrease without breaking the correctness contract.

## 2. Time Vocabulary to Distinguish

### 2.1. Wall-clock / elapsed time

*Elapsed time* is the duration from start to finish of an operation, measured with an appropriate **monotonic** clock.

Java example:

```java
long start = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - start;
double elapsedMillis = elapsedNanos / 1_000_000.0;
```

`System.nanoTime()` is useful for computing **differences**, not absolute timestamps or time-zone wall times. Do not log its return value as a UNIX timestamp. `System.currentTimeMillis()` can be used to record calendar timestamps, but the system clock can be adjusted and is therefore not the default choice for measuring accurate durations.

### 2.2. CPU time

*CPU time* is the time the processor **actually spends executing** work on a thread or process as defined by the metric source.

A Java thread:

- May take 100 ms elapsed.
- Spend about 20 ms actually executing on the CPU.
- Spend the remainder waiting on sleep, I/O, locks, scheduling, or other conditions.

On the JVM, `ThreadMXBean.getCurrentThreadCpuTime()` can provide CPU time for the **current thread** if supported and enabled by the JVM. This is a different metric from the operation's elapsed time.

### 2.3. On-CPU, off-CPU, and wall time

```text
Single-thread timeline (illustrative):

0 ms       20        70       90         150
|==========|.........|========|..........|
    CPU       WAIT      CPU      WAIT

Wall elapsed: 150 ms
On-CPU:        40 ms
Off-CPU:      110 ms
```

The `=` segments represent the thread running on a CPU; the `.` segments represent the thread not executing on a CPU. However, **off-CPU is not completely synonymous with waiting on the database**. It can include:

- Intentional sleep.
- Waiting on I/O or network.
- Waiting on a monitor/lock or condition.
- Waiting on a future, latch, or queue.
- Being runnable but not yet scheduled onto a CPU.
- Being throttled by container CPU quota, depending on the measurement mechanism.

**Do not call `elapsed - threadCpu` "I/O time"** without corroborating evidence.

### 2.4. User CPU and system CPU

On an operating system and with appropriate tools, CPU time can be split into:

- **User CPU**: time spent executing code in user mode.
- **System/kernel CPU**: CPU time spent working inside the kernel on behalf of the process/thread, such as system calls.

CPU metrics across different tools may account for kernel time, GC threads, or other components differently. Always record the **unit, scope, and definition** of the source.

### 2.5. GC time

"GC time" has several meanings:

1. **GC pause elapsed time**: stop/safepoint intervals affecting application threads, which can directly impact tail latency.
2. **GC threads' CPU time**: actual CPU consumed by garbage collection, including concurrent phases depending on the collector.
3. **GC MXBeans collection time**: an accumulated metric per MBean/collector with semantics reported by the JVM/collector; **not by default the total STW pause of a request**.
4. **GC wall-clock interval**: time from start to end of a GC cycle, which may include concurrent activity.

A concurrent cycle running for 500 ms **does not mean** the application stopped for 500 ms. Conversely, a 30 ms pause can raise p99 significantly if it overlaps the critical path of requests.

### 2.6. Queue wait time vs. I/O wait time

A request may wait in:

- **Queue before worker thread**: already arrived at the service but not yet picked up for processing.
- **Connection pool**: waiting to borrow a connection, before running SQL.
- **Database query execution**: query executing on the DB while the application uses no CPU.
- **Network transfer**: waiting to transmit bytes or receive a response.
- **Lock**: waiting for the owner to release a monitor/mutex.
- **Scheduler**: runnable but not yet given CPU time.

If you only measure a span named `dbCall` from borrowing a connection to returning the result, that span can include **pool wait + network + DB + decode**, rather than being purely "DB CPU".

## 3. Classifying Metrics by Scope: Thread, Process, Host, Request

A common measurement mistake is combining numbers from **different scopes** and adding them directly.

| Metric | Typical scope | Value for investigation |
|---|---|---|
| `System.nanoTime` diff | Wrapped code block | Elapsed duration of that specific block |
| `ThreadMXBean` CPU | One platform thread | CPU consumed by that thread |
| `OperatingSystemMXBean` / OS process CPU | Java process | Total CPU across threads, depending on API |
| `top/ps` CPU% | Process/host | CPU capacity being used |
| cgroup/container CPU usage | Container | CPU consumed within quota |
| CPU throttling | Container/scheduler | CPU-quota throttling |
| GC pauses | JVM and affected application threads | Pauses causing latency |
| JFR allocation samples | JVM/thread allocation sites | Finding where objects are created |
| Trace span latency | Request/operation | Business-level critical path |
| DB server CPU | Database process/host | DB-side bottleneck |
| DB pool waiting | Pool inside the application | Waiting on connection resources |
| Queue depth/age | One pipeline stage | Backpressure and backlog |

**Questions to ask before comparing two numbers:**

1. Are they over the same measurement window?
2. Are they for the same process, container, host, or request?
3. Are they in the same units: ms, ns, CPU-seconds, percent, or bytes/s?
4. Is it a cumulative total (*counter*) or current value (*gauge*)?
5. Is it cumulative time or a single event's duration?
6. Is there sampling or delay when exporting the metric?
7. Is there overlap due to concurrency?

## 4. Adding Time Correctly: Critical Path Matters More Than Total Thread Time

### 4.1. A sequential request

Example:

```text
[HTTP decode 8 ms] -> [CPU calculate 40 ms]
                    -> [DB wait 100 ms]
                    -> [serialize 12 ms]

Elapsed is approximately 160 ms if there is no other overhead.
```

When stages are sequential and measurements cleanly wrap non-overlapping boundaries, elapsed time approximates the sum of stage durations.

### 4.2. A request with two parallel branches

```text
              +--> Service A: 100 ms --+
Request  ---> |                        +--> merge 10 ms
              +--> Service B: 150 ms --+
```

Elapsed is approximately:

\[
T_{\mathrm{request}}\approx
\max(100,150)+10=160\ \text{ms},
\]

not `100+150+10=260 ms`.

Trace spans can be **nested or overlapping**. The sum of all span durations is not the request elapsed time.

### 4.3. Total CPU across threads can exceed wall time

Suppose four workers compute for 100 ms concurrently on four cores, each consuming about 95 ms of CPU:

\[
\sum T_{\mathrm{threadCPU}}
\approx4\times95=380\ \text{ms}.
\]

The elapsed time of the parallel step can be around 100 ms. There is no contradiction: **CPU time sums across multiple cores**, while wall time is real calendar duration.

### 4.4. GC can also overlap with waiting

A request is waiting on the network for 120 ms while the JVM has a 20 ms GC pause. You cannot immediately add `120+20` and claim the request slowed down by 140 ms; if the request had no Java work ready to run during the pause, the direct impact may be small.

Conversely, a GC pause coinciding with the request about to write the response can extend the critical path. You need to **align timestamps onto the same timebase** or use traces/JFR to check correlation.

### 4.5. Decomposition principle

For one thread within a measurement interval:

\[
T_\mathrm{elapsed}
\approx T_\mathrm{onCPU}+T_\mathrm{offCPU}.
\]

This is a conceptual partitioning of thread state, though measurements from different APIs differ in overhead, granularity, support conditions, and timestamps. Do not infer from it that:

\[
T_\mathrm{elapsed}
= T_\mathrm{businessCPU}+T_\mathrm{DBwait}
+ T_\mathrm{GCpause}
\]

in every application: there are concurrency, other threads, overlapping pauses, and uninstrumented portions.

---

## 5. CPU-Bound: Slow Because of Instruction Execution

A piece of code is **CPU-bound** when its time is primarily limited by the speed of executing computation/algorithms, rather than waiting on I/O.

Common signs:

- High thread CPU time relative to elapsed time in a sequential section.
- High process/container CPU usage relative to allocated CPU capacity.
- On-CPU profile shows hot stacks concentrated in loops, parsing, hashing, serialization, or object transformation.
- Improving the algorithm/vectorization/locality reduces CPU time/op on the same input.
- Adding more workers beyond a point may not help because cores or memory bandwidth are already saturated.

### 5.1. High CPU usage does not have only one cause

CPU can be consumed by:

- Business computation loops.
- JSON parsing/serialization.
- Compression/decompression.
- Hashing/group-by/sorting.
- Garbage collector (part of GC work).
- JIT compilation.
- TLS/network processing.
- Kernel/system calls.
- Excessive logging.
- Spin loops/busy-wait lock contention.

**100% process CPU does not mean business code is running 100%.** You must use CPU profiling to see the stacks/work.

### 5.2. DOP/DOD example when CPU is truly the bottleneck

A system processes 10 million entities:

```java
// AoS / object graph (illustrative):
for (Entity entity : entities) {
    if (entity.enabled()) {
        total += entity.position().x();
    }
}
```

If profiling confirms dereferencing, allocation, or cache locality is hot, you can try:

```java
// SoA primitive arrays (illustrative):
for (int i = 0; i < x.length; i++) {
    if (enabled[i]) {
        total += x[i];
    }
}
```

However, changing layout must preserve:

- The same entities and enabled state.
- The same sum, overflow, and null/absent semantics.
- The same snapshot/ownership guarantees when writers exist.
- The same golden results from reference tests.
- The same workload in benchmarks.

Do not conclude SoA is faster just because the loop syntax looks shorter.

## 6. Wait-Bound: Slow Because of Waiting on a Condition or Resource

A request with high elapsed time but low thread CPU **may** be waiting. Different wait types require different treatments.

### 6.1. I/O wait

Examples:

- Reading files over network storage.
- SQL queries over JDBC.
- HTTP requests to another service.
- Synchronous log writes to disk.
- Waiting on message queue responses.

Measure **duration at the boundary**, not just CPU time. A `socket.read` call can consume very little CPU yet take a long time because of the network/peer.

### 6.2. Lock contention

If multiple threads contend on the same monitor to mutate a shared `Map`:

```java
synchronized (sharedState) {
    updateManyFields();
}
```

Requests may wait a long time before entering the critical section. JFR can record monitor-enter contention depending on event configuration; thread dumps can suggest where threads are `BLOCKED`. However, a single stack snapshot does not tell you total lock wait time.

Techniques to consider if profiling shows locks are the bottleneck:

- Narrow the critical section **after protecting invariants**.
- Reduce shared state via owner/chunk partitioning.
- Batch writes to reduce lock acquisition frequency.
- Use immutable snapshots for readers.
- Avoid slow I/O while holding a lock.
- Consider lock-free/atomics when backed by evidence and rigorous concurrency testing.

**Never remove a lock merely because elapsed time is high**: doing so can break all-or-nothing guarantees, visibility, and ownership.

### 6.3. Queueing

When arrival rate approaches or exceeds service capacity, queue wait time can rise sharply even if each individual request does not take longer to process.

Example:

```text
Arrival: 1000 requests/s
Service capacity: 900 requests/s
Backlog: +100 requests/s while that load persists.

Without backpressure/limits:
  queue age and memory continue to grow.
```

Adding workers helps if resources remain; however, if server CPU is already saturated or the DB pool has a fixed connection count, adding workers may only increase contention and queue depth.

### 6.4. CPU starvation and throttling

A thread can be in Java's **RUNNABLE** state yet not be executed immediately by the OS because:

- Too many runnable threads compared to available cores.
- Cgroup CPU quota is exhausted/limited.
- The host is contended by other workloads.
- CPU affinity or scheduling priority.

In that case thread CPU time is lower than elapsed time, yet the cause is not network/I/O. Check the **run queue, CPU pressure, cgroup throttling**, and scheduler info if supported by the environment.

### 6.5. Do not call every wait "blocked"

In Java, `Thread.State.BLOCKED` has a very specific meaning: a thread waiting to enter a monitor lock. I/O waiting or `LockSupport.park` typically appear under other states, and `RUNNABLE` does not guarantee the thread is running on a CPU at the instant of sampling. See the thread-state section below.

## 7. GC: Garbage Collection Work and Application Pauses Are Two Different Questions

Java manages heap memory through a garbage collector, but different collectors use different strategies. You cannot look at a single "GC time" number and declare it the cause of every slow request.

### 7.1. Three questions to separate

1. **Is GC consuming significant CPU?** It may reduce CPU available to business threads.
2. **Is GC pausing application threads for long durations?** It may contribute to p95/p99 latency.
3. **Why does GC have to work so hard?** It may be due to high allocation rate, large heap/live set, promotion, churn, reference processing, or environmental pressure.

A concurrent collector can spend CPU collecting while the application keeps running. A stop-the-world collector pauses application threads for a certain duration. Many collectors have mixed phases; details depend on JDK, GC implementation, and configuration.

### 7.2. Visualizing a GC cycle

```text
Application threads:  [run][pause][run.............][pause][run]
GC threads:                |    concurrent work   |
                             GC cycle elapsed
```

Do not infer that `GC cycle elapsed` equals `stop-the-world pause`. To know pause duration, inspect events/logs reporting the appropriate **pause phases**.

### 7.3. Allocation rate and live set

- **Allocation rate (B/s):** bytes allocated by the application over time, depending on how the metric/profiler counts.
- **Live set:** objects still reachable/kept alive after GC.
- **Heap occupancy:** heap memory currently in use, not necessarily all recently created objects.
- **GC frequency:** number of collections or cycles per time interval.
- **GC pause distribution:** median, p95, p99, max of observed pauses.

A system with a high allocation rate whose objects are very short-lived and whose heap is appropriately sized may still meet its SLA. Another system with a low allocation rate but a large live set and an unsuitable collector/configuration can still experience significant pauses.

### 7.4. Rising GC frequency does not by itself prove a leak

If requests/s double, allocations/s can also increase and GC will run more frequently **even with no leak**. A leak requires evidence of **unwanted retained objects**, such as old/live heap rising continuously across comparable intervals after accounting for cache warm-up, load, and GC cycles.

Conversely, a cache intentionally growing during warm-up is not automatically a leak either.

### 7.5. GC pauses and tail latency

Some requests may miss a pause while others overlap with one. If a pause occurs mid-response, it can create the tail of the latency distribution.

Illustrative example:

```text
Request A: start ---- CPU 10ms ---- GC pause 40ms ---- CPU 10ms -> end
Request B: start ---- HTTP remote wait 200ms -------------- -> end
```

You cannot say "every request increases by 40 ms" just because the JVM had a 40 ms GC pause. You must inspect **overlap on the timeline** and the request critical path.

### 7.6. Young GC, old GC, mixed GC, concurrent phases

Terms such as young/old/mixed, concurrent mark, remark, and evacuation depend on the specific collector. The count of "young collections" is not equivalent to the number of full-heap stops.

When interpreting GC logs/JFR, record:

- JDK and update build.
- Collector in use.
- Heap size/configuration.
- Container memory/CPU limits.
- Event/phase labels.
- Measurement scope and when the application was under load.

Do not apply a blanket threshold like "GC must be under X%" to every JVM/workload without knowing the SLA and collector.

## 8. Built-in JVM Measurements: Using Their Capabilities and Limits Correctly

### 8.1. Java timing APIs

| API | What it measures | Caveats |
|---|---|---|
| `System.nanoTime()` | Monotonic elapsed time | Use differences; not an epoch timestamp |
| `System.currentTimeMillis()` | Calendar wall time | Not the default for timing when system clock can adjust |
| `ThreadMXBean.getCurrentThreadCpuTime()` | Current thread's CPU time | Only if supported/enabled by JVM; may return -1 |
| `ThreadMXBean.getThreadCpuTime(id)` | Thread CPU time by ID | Support/enablement and thread state affect results |
| `ThreadMXBean.getThreadUserTime(id)` | Thread user-mode CPU time | Excludes definitions of system CPU |
| `ThreadMXBean.getThreadInfo(...)` | Thread state, some wait/block stats | Snapshot, not a continuous profiler |
| `GarbageCollectorMXBean` | Count/time reported by collector | Cumulative, may return -1, not per-request GC pause |
| `MemoryMXBean` | Heap/non-heap memory usage | Heap used is not total RSS |
| `OperatingSystemMXBean` | OS-level stats per implementation | Platform/VM-specific fields and units |

In particular, Java Management API's `ThreadMXBean` measures **thread CPU**, not the duration of an "SQL query" running in another process.

### 8.2. Units

- `System.nanoTime()` returns a `long` in **nanosecond units** for computing differences.
- `ThreadMXBean` CPU time returns **nanoseconds** per API docs or -1 if unavailable.
- `GarbageCollectorMXBean.getCollectionTime()` returns a value typically in **milliseconds** as reported by the MXBean, or -1 if undefined.
- `getCollectionCount()` returns a **count** or -1.
- CPU utilization is typically a **ratio**, not milliseconds.

Convert ns to ms via `/1_000_000.0`. Avoid mistakenly dividing by `/1000` and labeling it "ms", and never add `cpu_ns` directly to `gc_ms`.

### 8.3. Cumulative counters must use deltas

If a GC MXBean reports count=500 before and count=507 after:

\[
\Delta count = 507-500 = 7.
\]

Do not interpret this as "507 GCs happened during the request." The number 507 is the cumulative total since metric initialization.

Similarly, if the process CPU counter is 10,000 CPU-seconds at the start and 10,025 CPU-seconds at the end of 10 wall seconds, average CPU usage is about **2.5 CPU cores** over that window. Any conversion to a percentage must state the CPU capacity/quota denominator used.

### 8.4. GC MXBean does not by itself prove GC delayed a request

`getCollectionTime()` is JVM-level information that can:

- Include GC work not caused by the current request.
- Overlap with other threads.
- Be counted differently across collectors/beans.
- Fail to reflect individual pauses or concurrent phases in the exact way you expect.

Therefore, a `GC_collection_ms_delta` taken around a request is an **overall JVM signal over the measurement window**, not "this request's own GC millis."

### 8.5. Sampling has overhead and observer effects

Fetching thread CPU time or querying MXBeans once per record inside a hot loop can itself slow down the hot path. Prefer:

- Instrumenting at meaningful boundaries: request, batch, stage.
- Controlled sampling/profiling.
- Comparing baselines before and after enabling instrumentation.
- Never logging synchronously per entity inside a multi-million-element scan.

## 9. Java 17 Example: Measuring Elapsed, Thread CPU, and GC Counters Together

The self-contained example below in **a single file `RuntimeTimeDemo.java`** requires no libraries outside JDK 17. It runs three illustrative stages:

1. CPU computation on a platform thread.
2. `Thread.sleep` wait (simulating wait time, **not real I/O**).
3. Allocating arrays (illustrating allocation; **does not guarantee GC will occur**).

The goal is learning how to read the numbers, **not benchmarking hardware CPU/GC throughput**.

### 9.1. Imports and snapshot types

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class RuntimeTimeDemo {
    private RuntimeTimeDemo() {}

    // Forces a computed result to be observed after execution.
    private static volatile long sink;

    private static final ThreadMXBean THREADS =
        ManagementFactory.getThreadMXBean();

    private record GcCounters(
        long collections,
        long collectorTimeMillis,
        boolean available
    ) {}

    @FunctionalInterface
    private interface MeasuredTask {
        void run() throws Exception;
    }

    private static long currentThreadCpuNanos() {
        if (!THREADS.isCurrentThreadCpuTimeSupported()
            || !THREADS.isThreadCpuTimeEnabled()) {
            return -1L;
        }
        return THREADS.getCurrentThreadCpuTime();
    }
```

**Contract:** if CPU time is unsupported or disabled, the helper returns `-1`, and reporting must print **N/A** rather than turning it into `0 ms`.

### 9.2. Reading JVM-wide GC counters

```java
    private static GcCounters gcCounters() {
        long count = 0L;
        long millis = 0L;
        boolean known = true;

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long c = gc.getCollectionCount();
            long t = gc.getCollectionTime();

            if (c < 0 || t < 0) {
                known = false;
                continue;
            }

            count = Math.addExact(count, c);
            millis = Math.addExact(millis, t);
        }

        return new GcCounters(count, millis, known);
    }
```

**Important caveat:** summing metrics across multiple GC beans is a coarse JVM-wide observation and does not necessarily mean "exact total STW time" across different phases/collectors. Some JVMs may not fully support it and return negative values. Do not treat it as proof of how many milliseconds GC directly cost a single request.

### 9.3. Measuring a stage

```java
    private static void measure(
        String label,
        MeasuredTask task
    ) throws Exception {
        long cpuBefore = currentThreadCpuNanos();
        GcCounters gcBefore = gcCounters();
        long startNanos = System.nanoTime();

        try {
            task.run();
        } finally {
            long elapsedNanos =
                System.nanoTime() - startNanos;
            long cpuAfter = currentThreadCpuNanos();
            GcCounters gcAfter = gcCounters();

            String cpuText =
                cpuBefore >= 0 && cpuAfter >= cpuBefore
                    ? String.format(
                        Locale.ROOT,
                        "%.3f ms",
                        (cpuAfter - cpuBefore) / 1_000_000.0
                    )
                    : "N/A";

            String gcCountText =
                gcBefore.available() && gcAfter.available()
                    ? Long.toString(
                        gcAfter.collections()
                        - gcBefore.collections()
                    )
                    : "N/A";

            String gcMillisText =
                gcBefore.available() && gcAfter.available()
                    ? Long.toString(
                        gcAfter.collectorTimeMillis()
                        - gcBefore.collectorTimeMillis()
                    ) + " ms"
                    : "N/A";

            System.out.printf(
                Locale.ROOT,
                "%-12s elapsed=%8.3f ms"
                    + " threadCPU=%s"
                    + " gcCountDelta=%s"
                    + " gcCollectionTimeDelta=%s%n",
                label,
                elapsedNanos / 1_000_000.0,
                cpuText,
                gcCountText,
                gcMillisText
            );
        }
    }
```

Here:

- `elapsed` is the wall duration of `task.run()`.
- `threadCPU` is the CPU of the **thread calling `measure`**, not automatically including CPU of additional workers spawned by the task.
- GC figures are **JVM-wide deltas** over the measurement interval, which may be caused by other activity.
- `finally` ensures metrics print even if the task throws an exception; however, on error, the measured values are **up to the failure point**, not a completed successful operation.
- Calling MXBeans and formatting also has overhead; measuring at coarse boundaries reduces the measurement-cost ratio.

### 9.4. Three stages and `main`

```java
    private static void cpuWork() {
        long value = 0x1234_5678_9ABCL;

        for (int i = 0; i < 12_000_000; i++) {
            value = Long.rotateLeft(value ^ i, 7)
                * 6_364_136_223_846_793_005L;
        }

        sink = value;
    }

    private static void allocationWork() {
        List<byte[]> retained = new ArrayList<>(512);
        long checksum = 0L;

        for (int i = 0; i < 512; i++) {
            byte[] bytes = new byte[8192];
            bytes[0] = (byte) i;
            retained.add(bytes);
        }

        for (byte[] bytes : retained) {
            checksum += bytes[0] & 0xFF;
        }

        // Use the data so the example does not merely allocate
        // without ever observing the result.
        sink = checksum;
    }

    public static void main(String[] args)
        throws Exception {
        System.out.println(
            "CPU supported: "
                + THREADS.isCurrentThreadCpuTimeSupported()
        );
        System.out.println(
            "CPU enabled: "
                + THREADS.isThreadCpuTimeEnabled()
        );

        // Do not treat the first run as a stable benchmark:
        // JVM/JIT has warm-up and many variable factors.
        measure("cpu", RuntimeTimeDemo::cpuWork);

        measure("sleep", () -> Thread.sleep(100L));

        measure(
            "allocation",
            RuntimeTimeDemo::allocationWork
        );

        System.out.println("sink=" + sink);
    }
}
```

Place sections `9.1–9.4` in order into `RuntimeTimeDemo.java` and try it yourself on JDK 17+:

```bash
javac --release 17 RuntimeTimeDemo.java
java RuntimeTimeDemo
```

This is illustrative code, **not compilation or execution output verified by the lesson author**. Output numbers depend on CPU/JVM/OS/heap, JIT warm-up, system load, and GC.

### 9.5. How to read the output

Assume a **purely hypothetical** output:

```text
cpu          elapsed= 22.0 ms threadCPU= 21.2 ms gcCountDelta=0 ...
sleep        elapsed=102.1 ms threadCPU=  0.2 ms gcCountDelta=0 ...
allocation   elapsed=  6.4 ms threadCPU=  5.7 ms gcCountDelta=0 ...
```

Interpretation:

- `cpu`: on-CPU accounts for most of the time, consistent with a CPU-heavy stage.
- `sleep`: elapsed is high while thread CPU is low; we **already know** the code called `Thread.sleep`, so we can call it sleep wait. Without knowing the cause, this gap alone does not identify DB/network.
- `allocation`: GC count may be 0; **this is not proof that allocation did not happen**. The stage created arrays, and GC simply may not have needed to run yet.

### 9.6. What the demo does not measure

- CPU of GC threads or other separate workers.
- Request queue wait before the method is called.
- Request-specific GC pause latency on an exact timeline.
- Network latency or DB execution time.
- Exact allocated bytes.
- Container CPU throttling.
- Cache misses/branch misses or vectorization.
- Framework/HTTP serialization overhead.

Production diagnostics also require traces, JFR, GC logs, OS/container metrics, and profiling.

### 9.7. Why not call `System.gc()` to "guarantee GC appears"?

`System.gc()` is a request/hint subject to environment and flags, not a measurement of allocation rate or a way to produce a representative GC pause. Forcing GC in a test can make benchmarks unrealistic.

To measure GC impact, generate a representative workload matching traffic, heap size, and target collector; record real events/pauses instead of forcing one GC and extrapolating to production.

## 10. When Multiple Threads Participate, CPU Measurement Must Specify Which Thread

Suppose an API receives a request on thread A, offloads computation to thread pool B, and waits on a `Future`.

If you only measure:

```java
long startCpu = threadMxBean.getCurrentThreadCpuTime();

CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(this::compute, pool);

Result result = future.join();

long threadCpu =
    threadMxBean.getCurrentThreadCpuTime() - startCpu;
```

then `threadCpu` measures **thread A's** CPU, which may be very low even though worker B did heavy computation. Therefore:

- Measure request elapsed time with a monotonic clock.
- Measure worker CPU on the right thread/task when needed.
- Use a process-wide profiler to see all workers/GC/JIT.
- Propagate trace context across async boundaries.
- Never assume "request CPU = initiating thread's CPU" in an async pipeline.

### 10.1. Thread pools and worker reuse

A worker thread can process many requests over time. Its CPU counter accumulates over the thread's lifetime and **does not automatically split per request**. To attribute CPU to a task, you must measure deltas at task start/end on the same thread and account for callbacks/reentrant work; many complex systems require sampling profilers or additional instrumentation.

### 10.2. CPU time is not energy cost

1 CPU-second does not mean a fixed number of joules consumed: frequency, turbo, core architecture, memory stalls, and power depend on hardware. When optimizing energy or cloud cost, measure appropriate metrics, not just CPU milliseconds.

### 10.3. CPU of GC/JIT threads

In a JVM, besides application threads, there are GC workers, JIT/compiler threads, and runtime background threads. Process CPU can rise even while a request thread is waiting.

Combine CPU profilers, JFR, and GC logs to identify where CPU goes instead of applying the formula "process CPU = business CPU."

## 11. Thread States: Viewing One Snapshot Is Not Measuring Wait Time

Java provides `Thread.State`, but a state only shows where a thread is at one instant, not total duration across a request.

### 11.1. Basic Java thread state table

| `Thread.State` | General meaning | What not to infer |
|---|---|---|
| `NEW` | Thread has not started running | Not immediately related to CPU bottlenecks |
| `RUNNABLE` | Eligible to run / possibly executing in the JVM | Does not guarantee the thread holds a CPU at the sample instant |
| `BLOCKED` | Waiting to acquire a monitor lock | Not synonymous with all forms of I/O wait |
| `WAITING` | Waiting indefinitely in a synchronous API | Insufficient to tell pool, task, or lock wait without a stack |
| `TIMED_WAITING` | Waiting with a timeout such as sleep/wait/park | Does not prove it actually waited the full timeout |
| `TERMINATED` | Thread has finished | Does not indicate prior CPU usage |

`RUNNABLE` in Java does not map one-to-one with "currently running on a core" in the OS scheduler. A thread placed on the OS run queue may still not be executing on a CPU.

### 11.2. When is a thread dump useful?

When p99 spikes and many threads are stuck, a thread dump can show:

- Threads waiting on the same monitor.
- Many threads waiting on `Future.get` or `CompletableFuture.join`.
- Workers stuck in the same I/O call.
- Thread pools idle/busy status.
- Monitor deadlocks that the JVM can detect.

Example diagnostic command in an appropriate JDK environment:

```bash
jcmd <PID> Thread.print
```

`<PID>` is only a placeholder: replace it with the PID of an authorized Java process. Thread dumps can contain stack traces, thread names, class/method names, and indirect sensitive data; store and restrict access per operational policy.

### 11.3. A single dump can mislead

If you capture a dump right when all threads happen to be idle, you cannot conclude the service was idle over the preceding 15 minutes. If you see one thread `RUNNABLE` in `HashMap.get`, you also have not proved `HashMap.get` consumes 80% of CPU.

To quantify:

- Capture multiple samples over time under load.
- Use CPU/lock/I/O profilers or JFR events.
- Correlate with request traces and concurrency metrics.
- Do not take thousands of high-frequency thread dumps in production without assessing overhead.

### 11.4. Deadlock vs. contention

- **Contention:** multiple threads wait on the same lock yet make progress, raising latency.
- **Deadlock:** threads wait on each other in a dependency cycle, making no progress without intervention.
- **Starvation:** some threads rarely get serviced even though the system as a whole progresses.
- **Livelock:** threads stay active without making useful progress.

These issues have different symptoms and remedies. Never try to fix a deadlock by "adding threads."

## 12. Java Flight Recorder: Seeing CPU, Allocation, Locks, and GC in One Context

**Java Flight Recorder (JFR)** is a JVM event recording tool included in suitable JDKs, including JDK 17. Depending on configuration, it can record event classes such as:

- CPU execution samples.
- Thread scheduling, parks, and monitor contention.
- Garbage collection, pauses/phases, and allocation samples.
- Certain file/socket I/O events.
- Class loading, compilation, safepoints, and VM-level activity.
- Custom events if instrumented by the application.

**Not all event types are always enabled** or sampled at the same rate across all profile settings/JDKs; always verify recording settings and event availability.

### 12.1. Recording a controlled JFR window

Example command line for an environment with permission to attach to the Java process:

```bash
jcmd <PID> JFR.start name=diag settings=profile duration=60s filename=diag.jfr
```

Meaning:

- `name=diag` names the recording for management.
- `settings=profile` selects JFR's profiling configuration, which has higher overhead than default settings in some scenarios.
- `duration=60s` bounds the recording duration.
- `filename=diag.jfr` specifies where the recording is saved upon completion as supported by the configuration.

Depending on the JDK and setup, you can use:

```bash
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=diag filename=diag-snapshot.jfr
jcmd <PID> JFR.stop name=diag
```

Dump/stop commands are only valid while the recording still exists/is running and with appropriate attach permissions. Do not blindly run them concurrently if `duration` has already expired. Read `jcmd` output messages instead of assuming every command succeeded.

### 12.2. Inspecting a recording

You can open the `.jfr` file with **Java Mission Control (JMC)** or the `jfr` CLI tool bundled with the JDK:

```bash
jfr summary diag.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection,jdk.GCPhasePause diag.jfr
```

Event names and configurations vary by JDK, collector, and profile. If an event was not enabled/recorded, its absence **does not prove the event never occurred**.

### 12.3. CPU method profiling via sampling

Execution samples show which stack frames appear frequently when the JVM samples. If `decodeEvent` accounts for most on-CPU samples, it is a candidate for investigation.

However:

- Sampling is an estimate, not an exact instruction count.
- Stack inlining/compilation can affect representation.
- A method appearing on the stack is not necessarily where CPU itself spends the most time; distinguish **inclusive** and **self/exclusive**.
- You cannot conclude "the method uses 30% CPU" solely from "30% wall time" in a trace.
- Sampling intervals and overhead must be considered.

### 12.4. Allocation profiling

If the program creates DTO objects per record, JFR allocation events can indicate:

- Which classes/types are allocated frequently.
- Stacks/call sites where allocations originate.
- Allocation size patterns according to the sampling method.
- Which paths drive GC pressure.

This is where DOP/DOD can help: typed projections, SoA, batching, avoiding unnecessary temporaries, or streaming selective decoding. Always **measure correctness and CPU/GC after changes**, rather than only reducing allocation counts.

### 12.5. Monitor contention and thread park

JFR includes events such as `jdk.JavaMonitorEnter` and `jdk.ThreadPark` (subject to enablement and thresholds) to help locate lock/park wait time. Correlate them with:

- Stack trace.
- Thread name/ID.
- Duration.
- Timestamp.
- Request/operation if correlation context exists.

**Not every I/O wait is recorded under a park label**, and not every monitor wait is recorded if the event is disabled or below threshold.

### 12.6. JFR overhead and security

- Run recordings deliberately and measure overhead when enabling heavy settings.
- Cap file size/duration for the environment.
- JFR files can contain class names, stack traces, thread names, URLs, paths, or other application details. Do not share publicly without security review.
- Store JDK version/config alongside the recording for reproducibility.
- In high-traffic production, start with an appropriate low-overhead configuration and increase detail only as needed.

## 13. GC Logs: Collector Timeline Instead of a Vague Total

Unified JVM logging in JDK 17 can record GC and safepoint events depending on configuration. Illustrative example:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

This command **starts a new Java process** with logging; in production, verify actual configuration, file location, write permissions, rotation, size limits, and overhead before applying.

### 13.1. What to read from the log

- GC collector/type and phase.
- Uptime/timestamps aligned with request spikes.
- Pause elapsed duration.
- Heap usage before/after if included in the log.
- Frequency/interval between GCs.
- Concurrent phases and safepoints.
- Anomalous events such as evacuation failure or full GC if logged by the collector.

Do not assume every line containing `GC` is a pause; classify by event/phase.

### 13.2. GC pauses are not the only safepoints

The JVM can enter a safepoint for reasons other than GC. If a response is delayed by a safepoint, a "GC pause total" metric may miss that event. When needed, inspect safepoint logs/JFR events and time-to-safepoint.

This is why deep diagnosis requires checking **both GC and JVM runtime**, not a single metric.

### 13.3. GC logs do not prove allocation sites

A GC log can show heap dropping from 1 GB to 400 MB after a collection, but it does not pinpoint which application allocations created the pressure. Combine with allocation profiling, heap analysis, and workload traces.

### 13.4. Larger heap size is not always an optimization

Increasing heap can reduce the frequency of some GC types, but:

- It can increase the live set that needs scanning.
- It increases memory/RSS footprint and pressure on container limits.
- It alters pause characteristics depending on the collector.
- It does not fix memory leaks or unbounded queues.
- It can shift the problem to the OOM killer if container memory limits are exceeded.

Heap sizing decisions must be based on **allocation/live set/collector/latency SLA**, not a gut reaction of "lots of GC, so add RAM."

### 13.5. Collector-specific metrics

G1, Parallel, ZGC, Shenandoah, and other collectors behave and report differently. Thresholds and tuning details can change across JDK versions and flags. Record **JDK vendor/version, GC flags, heap settings, and OS/container constraints** when comparing before/after.

## 14. OS and Container Observability: CPU Used, CPU Wanted, and CPU Throttled

### 14.1. "100% CPU" lacks a denominator

A process runs on a 16-core host, yet its container has a quota equivalent to 2 cores. Tool A might show 200% (on a 1-core = 100% scale), Tool B 100% of quota, and Tool C 12.5% of the host.

To compare, specify:

- Physical/logical CPU cores permitted.
- Affinity/cpuset/quota.
- CPU usage in **core-seconds/s**.
- Runnable tasks/threads count.
- Process vs. container vs. host scope.
- Sampling interval.

### 14.2. CPU time counters and core usage

If over 10 elapsed seconds a process uses 18 CPU-seconds:

\[
\mathrm{averageCoresUsed}
=\frac{18\ \mathrm{CPU\,s}}{10\ \mathrm{wall\,s}}
=1.8\ \mathrm{cores}.
\]

If the quota allows the equivalent of 2 cores, average usage was roughly 90% of quota (simplified, ignoring bursts/scheduling). On a 16-core host, that is only about 11.25% of total host core capacity.

**Do not directly compare "90% container" with "11% host" and conclude the two metric sources contradict each other.**

### 14.3. Cgroup throttling

In a container, if a process tries to consume more CPU than its quota, the kernel can throttle it for the remainder of a period even when host cores are idle. When that happens:

- Request elapsed time rises.
- Thread CPU may not rise proportionally.
- CPU usage relative to quota may approach saturation.
- Throttle counters/time increase.

Exact metrics depend on cgroup version/runtime/monitoring stack. In Kubernetes or similar environments, inspect CPU usage and throttling alongside p99 and run-queue/pressure when provided by the infrastructure.

If throttling is the cause, switching AoS to SoA may reduce CPU demand and help; increasing thread count will not create more CPU quota.

### 14.4. Memory pressure, paging, and RSS

A task with high elapsed time and low CPU may be experiencing I/O from paging, remote storage, or memory pressure. Distinguish:

- **JVM heap used**: application/GC heap memory per the JVM.
- **RSS/working set**: resident memory of the process/container, including non-heap regions.
- **Direct/off-heap buffers**.
- **Thread stacks, JIT/code cache, metaspace**.
- **Page faults/paging and kernel reclaim**.

If heap used is low while RSS is high, do not automatically blame a "GC leak." Inspect native memory/direct buffers/threads and memory pressure.

### 14.5. Steal time and noisy neighbors

In virtualized environments, host contention can affect scheduled CPU availability. CPU steal metrics (if available) or scheduling delay can explain rising latency even when application code has not changed.

Comparing benchmarks across days/machines requires recording tenancy/capacity and load conditions rather than inferring a performance regression from a single run on a noisy host.

## 15. Distributed Tracing and Stage Timing: Which Action Accounts for Wall Time?

A slow request can span multiple processes. JFR on service A does not measure CPU in database B or service C. **Distributed tracing** reveals which dependencies sit on the critical path.

### 15.1. Observable sequence

```mermaid
flowchart TD
    A["Ingress<br/>request received"] --> B["Queue / admission"]
    B --> C["HTTP decode + validation"]
    C --> D["Business compute"]
    D --> E["Connection pool acquisition"]
    E --> F["SQL request / database"]
    F --> G["Response transform"]
    G --> H["Serialize + network write"]
```

Each span has start/end, trace ID, and attributes sufficient for correlation. Avoid **creating a span per entity** in a hot loop if overhead or log cardinality becomes excessive.

### 15.2. Pool wait is not SQL execution time

A 200 ms JDBC span may break down as:

```text
Pool acquire wait: 120 ms
Network + DB execution:  65 ms
Decode result:           15 ms
------------------------------
Total wall:             200 ms
```

Optimizing SQL from 65 ms down to 30 ms still leaves ~165 ms total if other parts stay unchanged. If pool wait dominates, investigate pool saturation, transaction duration, long-held connections, and concurrency.

### 15.3. Traces do not measure CPU

A 400 ms span reports duration, not whether the thread used 400 ms of CPU. Combine with:

- JFR/CPU profiles on the service.
- OS/container CPU/throttling.
- Dependency metrics.
- Queue/lock events.
- GC timeline.

Watch trace sampling: some slow requests may not be sampled if the policy is unsuitable. Do not use sampled span frequencies to infer error rates when sampling is unrepresentative.

### 15.4. Async and overlapping spans

A fan-out request calls two backends concurrently:

```text
A:     |----------- 100 ms ------------|
B:     |---------------- 150 ms ----------------|
merge:                                      |--10--|
```

Sum of child durations is 250 ms, yet fan-out elapsed is around 150 ms. Use the **critical path** or interval union when partitioning wall time, rather than naively summing every span.

### 15.5. Correlating GC pauses with traces by time

When p99 rises alongside GC, verify:

- Which pauses and durations did the JVM actually have?
- Which request spans were affected, and at which stage?
- Were CPU throttling, a deployment, or a dependency outage happening at the same time?
- Did the slow requests differ in input/size/tenant?
- After reducing allocations, did both pauses and p99 drop under equivalent load?

**Correlation alone does not prove causation.** Rule out competing hypotheses and measure before/after.

## 16. Metric Design: Naming Metrics to Avoid Self-Inflicted Confusion

A good dashboard should tell you **what each metric measures**, rather than giving everything a generic name like `time`.

### 16.1. Example metric taxonomy

| Conceptual name | Type | Unit | Scope |
|---|---|---|---|
| `http_request_duration_seconds` | Histogram | seconds | Request ingress to response |
| `app_compute_duration_seconds` | Histogram | seconds | Elapsed duration of a compute stage |
| `db_pool_acquire_seconds` | Histogram | seconds | Waiting for a connection |
| `db_query_duration_seconds` | Histogram | seconds | DB span per instrumented boundary |
| `process_cpu_seconds_total` | Counter | CPU-seconds | Process |
| `jvm_gc_pause_seconds` | Histogram/event | seconds | GC pauses per exporter/collector |
| `jvm_gc_collection_seconds_total` | Counter | seconds | Per instrumentation definition, if present |
| `jvm_gc_allocated_bytes_total` | Counter | bytes | Allocation per source |
| `work_queue_depth` | Gauge | items | Queue/stage |
| `work_queue_wait_seconds` | Histogram | seconds | Queue entry to start of processing |
| `container_cpu_throttling_seconds_total` | Counter | seconds | Container (name depends on exporter) |
| `heap_used_bytes` | Gauge | bytes | JVM heap |

These are **illustrative names**; actual metrics in Micrometer/OpenTelemetry/Prometheus/cAdvisor/JMX exporters may differ in naming, labels, and semantics. Do not copy example names and assume your metrics endpoint exports them.

### 16.2. Counter, gauge, histogram

- **Counter:** cumulative; usually viewed as rate of increase with `rate(...)` over an interval.
- **Gauge:** current value, e.g., queue depth or heap used.
- **Histogram:** sample distribution enabling percentiles/quantiles if supported by instrumentation and aggregation.
- **Trace event:** timestamp/duration of a specific occurrence.

Do not take a single CPU% gauge reading and extrapolate an entire hour. Do not add stage p95s to get request p95: **percentiles do not add linearly**.

### 16.3. Align time windows and cardinality

Comparing a 5-minute p99 against a 24-hour GC total easily misleads. Match time ranges and label filters, and also:

- Split by endpoint/workload where meaningful.
- Avoid unbounded-cardinality labels like raw request ID or user ID in metrics.
- Keep trace IDs in tracing rather than turning them into labels on every metric.
- Record release version, region/instance, and config when investigating.
- Never log verbatim customer input just to find slow requests.

### 16.4. Histogram percentiles and sample size

A p99 over 20 requests is not as stable as a p99 over millions of requests at comparable traffic. With histogram buckets, p99 has approximation/resolution error determined by bucket boundaries and aggregation rules.

Reports should always record **request count, measurement duration, error rate, load profile, bucket/sampling configuration**, and percentile calculation method rather than an uncontextualized p99 number.

## 17. Queues and Little's Law: Slow Even When Per-Request Processing Is Unchanged

Often p99 increases not because any function suddenly runs slower, but because **the same service capacity receives too much work**.

### 17.1. Little's Law

In a stable system under appropriate applicability conditions:

\[
L = \lambda W,
\]

where:

- \(L\): average number of jobs currently in the system.
- \(\lambda\): steady throughput/arrival rate, in jobs/s.
- \(W\): average time each job spends in the system, in seconds.

Example: a system completes an average of 800 requests/s and has an average of 160 requests waiting/in-process:

\[
W=\frac{L}{\lambda}=\frac{160}{800}=0.2\text{ s}.
\]

This is an **approximate mean response time of 200 ms** under the law's assumptions, **not p95/p99**.

### 17.2. Applying Little's Law with consistent boundaries

You must define where the "system" begins and ends:

- If \(L\) counts only queue depth, \(W\) corresponds to **queue waiting time**.
- If \(L\) counts in-flight requests (queue + processing), \(W\) corresponds to **end-to-end time within that boundary**.
- Do not take queue length from pool A and throughput from backend B and apply the formula arbitrarily.
- When backlog is growing continuously and not in steady state, do not apply steady-state averages directly.

### 17.3. Utilization and tail latency

When a resource nears capacity, queueing delay can rise steeply and tail distributions degrade. However, there is no universal rule like "at 70% CPU usage, p99 will be X" because it also depends on:

- Service time distribution.
- Number of workers/servers.
- Arrival burstiness.
- Critical section length.
- Memory bandwidth/cache/GC.
- Throttling/quota and context switching.
- Timeout, retry, and admission policies.

Measure a dedicated **queue wait histogram**, rather than taking one point-in-time queue length and guessing latency.

### 17.4. Adding workers can make things worse

Suppose 100 workers contend for a 20-connection pool. Increasing to 300 workers does not give the database extra processing capacity. It can:

- Grow the pool's internal queue.
- Increase heap/stack and scheduler overhead.
- Trigger timeout/retry storms.
- Worsen p99 via contention.

Solutions may include intentional concurrency limits, backpressure, optimizing query/transaction duration, caching, or scaling dependencies **after measuring**.

## 18. An Evidence-Based Diagnostic Model: CPU, Wait, or GC?

Not every latency issue can be classified by one metric, but you can use a **set of testable hypotheses**.

| Observation | Initial hypothesis | Additional evidence needed |
|---|---|---|
| High request elapsed, thread CPU close to elapsed | On-CPU bottleneck | JFR CPU stack samples, profiler, load |
| High request elapsed, very low thread CPU | Off-CPU | I/O traces, lock/park, queue, throttling |
| High process CPU but low request-thread CPU | Other workers/GC/JIT/threads | Process-wide profiling, GC/JIT events |
| CPU usage near quota, throttled time rising | CPU throttling | Cgroup counters, run queue, per-instance p99 |
| Pool acquire p99 rising, DB query time normal | Pool contention | Active/idle connections, leaks/long transactions |
| High JFR lock wait | Contention | Monitor owner, critical-section duration, thread dumps |
| GC pause events coincide with latency spikes | GC pauses contributing to tail | Timestamp correlation, pause duration, request critical path |
| Allocation rate rising, more frequent GC cycles | Allocation pressure | Allocation stacks, heap/live-set trend |
| Heap used rising continuously after GC | Possible retention/leak | Heap histogram/dump, load, GC phases, object graph |
| Low CPU, high DB-side I/O wait | Storage/database bottleneck | DB metrics, query plans, I/O counters |
| p99 rising while p50 stays roughly flat | Tail outliers | GC pauses, queue bursts, retries, lock waits |
| All requests slowed together after deploy | Regression or infrastructure | Version diff, JIT/warm-up, dependency and quota metrics |

This is a **guide matrix**, not rigid classification rules. For example, high CPU time near elapsed time could still be a spin loop waiting on a lock; high CPU does not automatically mean useful work.

### 18.1. Ask "which operations are slow?" before "what causes the slowness?"

- One API or the whole service?
- One tenant/partition or all?
- One data size or all data sizes?
- Only peak hours or also when idle?
- After a deploy, JVM flag change, or database plan change?
- Waiting in a queue before CPU or inside a dependency?

If only one endpoint with huge JSON metadata is slow, investigating parsing/serialization may be far more effective than optimizing every ECS module.

### 18.2. Ask "do the numbers cover the same time window?"

A p99 spike at 10:03 and a GC log from 10:45 cannot prove a relationship. Align timestamps/traces, preserve timezones/offsets, and match time windows.

If machines have clock skew, synchronize host times with reliable tracing/monitoring tooling; within a single process, measure elapsed intervals using a monotonic clock so system wall-clock shifts do not distort them.

### 18.3. Ask "have we measured the critical path?"

If a request fans out in parallel, optimizing the fastest branch has less latency impact than optimizing the slowest branch, unless the fast branch causes contention or memory pressure. Before fixing, determine which branch governs when the response finishes.

## 19. Eight-Step Investigation Workflow

### Step 1 — Define symptom, workload, and criteria

Record:

- API/job and code version.
- p50/p95/p99 latency, throughput, error rate.
- Data size/distribution, concurrency, and payload size.
- JDK/GC/heap/CPU quota/host.
- Target SLA/SLO.
- Recent changes.

Example:

> "Endpoint `/report` at 500 requests/s, 2 MB payload, p99 750 ms over 10 minutes; before deploy p99 was 300 ms, error rate 0.2%. CPU quota 2 cores/container, heap 1 GiB."

Do not generalize from a single outlier request.

### Step 2 — Build a request wall-clock timeline

Instrument stages with clear boundaries:

```text
Ingress -> queue -> parse -> business transform
        -> pool wait -> database -> serialize -> response
```

Note what runs in parallel versus sequentially. Separate queue wait time from task execution time.

### Step 3 — Observe process/container CPU and JVM

- Process/container CPU core-seconds/s.
- CPU throttling and run queue/pressure if available.
- Heap, allocation rate, and GC pauses.
- Runnable/waiting threads.
- Input/output bytes and dependency metrics.

Do not look solely at host CPU% when a process has a low CPU quota.

### Step 4 — Capture the right kind of profile

- Suspect CPU-bound -> on-CPU sampling.
- Suspect lock/park -> JFR wait/monitor events.
- Suspect I/O -> traced durations + socket/file/DB metrics.
- Suspect GC -> GC logs/JFR pauses + allocation profiling.
- Suspect memory leak -> heap/live-set analysis and object retention.

Do not enable every heavy profiler simultaneously without assessing overhead and production safety.

### Step 5 — Separate root cause from symptom

Example:

```text
Full object binding creates many DTOs
       |
       v
High allocation rate
       |
       v
Increased GC work/pauses
       |
       v
Extra CPU capacity consumed, request p99 rises
```

Increasing the heap may reduce some GC without **eliminating unnecessary allocations**. If profiling confirms it, improving parsing projection/batching targets the root cause.

Another case:

```text
High pool wait
       ^
       |
Connections held while slow SQL runs
       ^
       |
Query plan misses an index
```

Increasing connection pool size does not fix the query plan and can overload the database further.

### Step 6 — Make one scoped change and test correctness

If planning an AoS->SoA change:

- Preserve typed APIs and domain contracts.
- Establish golden/reference results.
- Verify lookup/scan/update/version/snapshot behavior.
- Test N=0, 1, and chunk/SIMD tails.
- Verify overflow and concurrency.
- Never alter semantics without versioning.

Evaluate performance only after correctness PASSES.

### Step 7 — Measure before/after under equivalent conditions

Compare:

- Latency distribution (p50/p95/p99).
- Throughput/error rate.
- CPU time/op and core usage.
- Allocation rate/GC pauses.
- Heap/RSS/bandwidth.
- Dependency time, queue wait, lock time.
- Resource cost and regressions on other endpoints.

Keep input, load, JDK/GC flags, and environment equivalent, or disclose differences.

### Step 8 — Decide on rollout and monitoring

- Define clear acceptance criteria.
- Use canary/feature flags where appropriate.
- Monitor correctness and target metrics.
- Have a rollback plan if p99 or error rate degrades.
- Archive traces/recordings/reproducers per security policy.
- Re-measure after rollout because production workloads can differ from benchmarks.

## 20. Optimization Tradeoffs: Amdahl's Law and Improvement Ceilings

If CPU work is only a small fraction of a request, aggressively optimizing that part yields limited end-to-end gains.

### 20.1. Amdahl example for a sequential request

Suppose total request time is 200 ms, of which:

- CPU transform is 30 ms.
- Remaining stages are 170 ms.

If transform becomes 3x faster:

\[
T_{\mathrm{new}}
=170+\frac{30}{3}
=180\ \mathrm{ms}.
\]

Improvement:

\[
\frac{200-180}{200}=10\%.
\]

Cutting CPU transform down to 10 ms is very helpful for **CPU capacity/throughput**, yet on an isolated request elapsed time drops by only 20 ms under this model.

### 20.2. Ratio formula

If the optimizable time fraction is \(p\) and that part speeds up by factor \(s\), total speedup in a simple sequential model is bounded by:

\[
S = \frac{1}{(1-p)+p/s}.
\]

With \(p=0.15\), \(s=3\):

\[
S=\frac{1}{0.85+0.05}\approx1.111.
\]

That is about an 11.1% overall speedup, corresponding to a 10% latency reduction if all assumptions hold.

### 20.3. Model limitations

Do not apply Amdahl's formula directly to queueing/distributed systems that have:

- Parallel/overlapping branches.
- Changing concurrency/CPU utilization.
- Interacting GC and allocation behavior.
- Cache/warm-up effects.
- Retries and timeouts.
- Load-dependent lock contention and queue wait.

Saving 20 ms/op of CPU can reduce queue wait by **more than 20 ms** if CPU was previously saturated; conversely, it may not reduce latency at all if requests mostly wait on the network and CPU is off the critical path.

### 20.4. Optimize for the actual goal

- If the goal is **p99 latency**, prioritize the critical path and tail contributors.
- If the goal is **CPU cost/request**, reducing CPU-seconds/op can be worthwhile even if elapsed barely changes.
- If the goal is **throughput**, measure capacity before saturation and backpressure.
- If the goal is **memory quota/GC**, examine allocation/live set/heap/RSS.
- If the goal is **battery/energy**, add proper power measurement.

Do not equate an improvement in one metric with overall system quality.

## 21. JVM Benchmarking: Diagnosing and Measuring Are Different Activities

**Diagnostics** answers "where is time currently going?". **Benchmarking** answers "under controlled conditions, how many resources does an option use and how fast does it run?".

### 21.1. Why a single `System.nanoTime` measurement is insufficient

The JVM involves:

- JIT compilation and warm-up.
- Inlining/escape analysis.
- Class loading.
- Garbage collection.
- Scheduler preemption.
- CPU frequency scaling.
- Cold/warm caches.
- Changing background activity.

A single 3 ms timing of a short loop can be dominated by noise. Use **JMH** for JVM microbenchmarks when appropriate, with proper forks/iterations/warm-up and result consumption. Never write a DIY benchmark where the JVM can eliminate all work because the output is unobserved.

### 21.2. JMH does not replace load testing

JMH can measure throughput of `sumSequential`, `sumRowObjects`, or `parseProjected`. Production requests also involve:

- Network/DB.
- Thread pools and queues.
- Serialization.
- GC under concurrent requests.
- CPU quota/p99.
- Data skew and schema variation.

A microbenchmark that is 40% faster does not mean API p99 drops by 40%.

### 21.3. Allocation benchmarks can alter GC

If two implementations have different allocations/op, running them at the same throughput can produce different GC dynamics. If a benchmark runs them at different concurrency/rates, GC counts cannot be compared directly.

Observe:

- Allocated bytes/op and allocated bytes/s.
- GC count/pauses over time.
- Heap size and GC flags.
- Steady throughput.
- Peak memory/RSS.

### 21.4. Closed-loop load tests and coordinated omission

A **closed-loop** load generator that waits for the previous request to finish before sending the next can throttle its own arrival rate when the server slows down, underreporting latency spikes.

To evaluate SLAs under a target arrival rate, consider **open-loop or fixed-rate load generation** capable of tracking deadlines and coordinated omission, using suitable tools and methods.

This does not make all closed-loop tests useless: closed-loop models certain user/concurrency behaviors well. What matters is **knowing what load model you are simulating**.

### 21.5. Distributions and confidence

When comparing two results:

- Collect multiple samples/runs.
- Use bootstrap/confidence intervals or suitable statistical methods when needed.
- Keep warm-up separate from measurement.
- Report request/op counts, error rates, and test duration.
- Do not claim a 1% improvement is significant when natural variance is 10%.
- Use identical hardware/VM/quota configurations, or explicitly account for differences.

### 21.6. Beware optimizations that alter results

DOP/DOD may move from object graphs to primitive arrays or ECS chunks. Before reporting results:

- Compare identical inputs and behavior.
- Check overflow/rounding/NaN/NULL.
- Preserve output ordering if promised by the contract.
- Verify batch success/failure and snapshot behavior.
- Never omit validation, authorization, or required logging and count it as a speedup.

Doing less work **is not an equivalent optimization** unless the contract was intentionally changed.

## 22. Analyzing CPU/Wall Relationships Under Multi-Level Parallelism

### 22.1. Typical patterns

| Measurement pattern | Possible explanation | Does not by itself prove |
|---|---|---|
| Thread CPU ≈ elapsed | Thread ran on CPU for most of interval | Algorithm is useful or already optimal |
| Thread CPU ≪ elapsed | Thread waited or was not scheduled | All of it was I/O |
| Total worker CPU > elapsed | Multiple cores worked simultaneously | Timer is broken |
| Process CPU > request thread CPU | GC/JIT/other tasks | Request caused no load |
| GC cycle wall high, pause low | Concurrent GC work | Request was STW for the entire cycle |
| High p99, low CPU% | Wait/queue/scheduling or another resource | Adding CPU always helps |
| High CPU usage, low throughput | Spinning, GC, locks, low work efficiency | More cores are definitely needed |

### 22.2. Measure over the same time window

Suppose request A runs from 10:00:00.000 to 10:00:00.200, while a process CPU metric is the average from 10:00:00 to 10:00:30. Those two numbers have different scopes/windows; you cannot attribute the 30-second average CPU directly to request A.

To attribute impact, you need:

- Span data or task-level instrumentation.
- Matching samples/timestamps.
- Request ID correlation where permitted.
- Comparison across many representative requests of the same type.
- Awareness of sampling bias.

### 22.3. Context-switching overhead

Creating too many small threads can increase context switches, kernel time, and scheduler delay. Sometimes batch processing and worker partitioning reduce overhead. Yet if a task is I/O-bound, reasonable concurrency is still necessary to hide latency.

Do not set a rigid formula like "workers = cores" for every workload: distinguish CPU-bound from I/O-bound, and measure queue wait, quota, and dependency limits.

## 23. Case Study: Reporting Service Slow After a Data Change

Suppose a Java application runs an endpoint that aggregates metrics over a large dataset. Two versions exist:

- The old version parses JSON, builds many `Event` objects, and converts them to another DTO.
- The new version plans to use **streaming selective decoding**, hold primitive columns in batches, and compute aggregates.

After a traffic increase, the dashboard shows p99 rising from 250 ms to 600 ms. The team wants to "switch to SoA immediately."

### 23.1. First step: hypothetical timeline of a slow request

These numbers are **illustrative, not production measurements**:

| Sequential stage | Wall duration |
|---|---:|
| Admission/queue | 40 ms |
| Decode JSON | 65 ms |
| Transform and aggregate | 80 ms |
| Connection pool wait | 110 ms |
| DB call | 155 ms |
| Serialize response | 25 ms |
| **Total illustrative stage wall** | **475 ms** |

For comparison, this request measured ~105 ms of thread CPU, and process/GC metrics in the same window showed a 20 ms GC pause. **Do not automatically add 20 ms to 475 ms**, because the pause may overlap a stage whose elapsed time was already measured or occur while the request was waiting.

A 600 ms p99 is a percentile over **many requests** and cannot be computed from a single 475 ms request.

### 23.2. Measure further to pinpoint the bottleneck

Check:

1. How many JFR CPU samples concentrate in JSON decode/aggregate?
2. Do allocation stacks show high `Event`/DTO churn?
3. Did the 20 ms GC pause actually overlap the critical path, or did it overlap DB wait?
4. Is the 110 ms pool acquisition due to too few connections or long-running DB transactions?
5. Is the 155 ms DB call network, query execution, or server contention?
6. Does the 40 ms queue grow with arrival rate or CPU quota?
7. Is the process/container hitting CPU throttling at peak?
8. Do slow requests share a specific payload size/data distribution?

If 110+155 ms in database-related stages dominates, optimizing the 80 ms aggregate alone will not resolve the full problem.

### 23.3. Two independent improvement tracks

**Track A — compute/allocation:**

- Stream-parse and materialize only needed fields.
- Use typed projections and reduce DTO copies.
- Use primitive arrays or chunked aggregates when measurements show benefit.
- Measure allocations/op, CPU/op, GC pauses, and output correctness.

**Track B — dependency waiting:**

- Measure pool acquire separately.
- Check for long transactions/connection leaks.
- Profile SQL and query plans.
- Optimize indexes, batch queries, caching, or concurrency policy where appropriate.
- Measure pool wait, DB latency, error rate, and request p99.

Both may be worth doing, but order them by **expected impact, risk, and critical path**.

### 23.4. A hypothetical controlled experiment

Suppose after optimizing the decoder:

- Decode drops from 65 to 35 ms.
- Transform drops from 80 to 55 ms.
- Other stages remain unchanged in this simple calculation.

Projected total stage wall drops from 475 to:

\[
40+35+55+110+155+25=420\ \text{ms}.
\]

A 55 ms saving, about 11.6% of 475 ms. **This is a hypothetical projection**, not an 11.6% p99 reduction: concurrency and queueing can shift.

If pool wait also drops from 110 to 30 ms and DB call from 155 to 100 ms, the new total is roughly:

\[
40+35+55+30+100+25=285\ \text{ms}.
\]

However, improvements can interact; do not blindly sum percentages from separate experiments.

### 23.5. Case study takeaway

There is no single binary choice between "GC", "CPU", or "I/O". A request can have multiple bottlenecks. DOP/DOD should only be applied as **optimization hypotheses measured before/after**, alongside investigating dependencies, queueing, and GC; all changes must preserve the **data contract**.

## 24. Common Mistakes When Diagnosing CPU, Wait, and GC

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `currentTimeMillis` to benchmark short durations | Clock can jump; unsuitable resolution | Use `nanoTime` for elapsed diffs |
| Treating `nanoTime()` as a Unix timestamp | Wrong event timestamps logged | Separate monotonic duration from wall timestamps |
| Treating 200 ms elapsed as 200 ms CPU | Optimizing the wrong bottleneck | Measure thread/process CPU and waits |
| Treating `elapsed - CPU` as DB wait | Conflates sleep, lock, scheduler, throttling | Instrument each wait type |
| Summing CPU across threads and comparing to request elapsed | "CPU exceeds wall" treated as a bug | Note multi-core/parallel scope |
| Summing all child span durations | Double-counts parallel branches | Compute critical path/union of intervals |
| Adding GC pause onto already measured elapsed | Double-counts part of latency | Align GC timeline with request |
| Treating GC cycle elapsed as STW pause | Overstates how long requests stopped | Check GC pause events/phases |
| Treating rising GC count as a memory leak | Confuses allocation rate with retained objects | Check live set/heap trend/profiler |
| Treating `GC MXBean time` as "this request's GC" | Misattributes CPU/latency | Interpret as JVM-level delta |
| Treating 1-core CPU% as host CPU% | Compares metrics with different denominators | Record cores/quota/host |
| Ignoring cgroup CPU throttling | Mistakes scheduler wait for network wait | Measure throttling, quota/run queue |
| Looking only at `Thread.State.RUNNABLE` | Assumes thread is definitely running on CPU | Use CPU profiler and OS sampling |
| Taking only one thread dump | Over-concludes from a single snapshot | Multiple samples/JFR/trace correlation |
| Adding workers when DB pool is saturated | Queue and contention grow | Measure pool acquire, dependency capacity |
| Increasing heap immediately when GC runs often | Masks allocations/leaks or causes off-heap OOM | Profile allocations/live set |
| Removing locks to "reduce wait time" | Data races, partial commits | Protect invariants/ownership |
| Capturing JFR at a different hour than the spike | No correlation | Match time window and load |
| Summing stage p99s into total p99 | Percentiles do not add linearly | Measure end-to-end distribution |
| Using CPU microbenchmarks to predict HTTP p99 | Ignores I/O/queue/GC | Run end-to-end load tests |
| Measuring once without warm-up | JIT/GC/scheduling noise | Use JMH/multiple runs |
| Running a "fast" variant that skips validation | Speedup from doing less work | Golden/contract tests first |
| Inferring SIMD from a primitive `for` loop | JVM does not guarantee auto-vectorization | Profile/measure on target JDK/CPU |
| Reducing allocations but raising lock tail | Optimizing the wrong criterion | Measure CPU, GC, p99, and contention |
| Logging raw payloads to find slow requests | Data exposure, added overhead | Redacted traces and sampling |
| Enabling too many events/profilers | Measurement alters the system | Benchmark instrumentation overhead |
| Sampling only successful requests | Survivorship bias | Include errors/timeouts/cancelled requests |
| Setting one GC% threshold for all collectors | Miscompares JVMs/workloads | Base on JDK, GC, SLA, and pauses |
| Skipping DB query plan checks | Optimizing cache while SQL is slow | Trace -> DB metrics -> EXPLAIN/profile |
| Looking only at p50 | Misses outliers/GC pauses | Check p95/p99/max and error rate |
| Changing multiple things at once | Cannot tell what caused improvement | Controlled experiments with rollback |

### 24.1. Warning signs of unreliable data

Pause inference when you see:

- Time recorded in seconds while the dashboard labels it milliseconds.
- A metric labeled CPU% without knowing the quota/host denominator.
- A "500 ms" request span whose child spans sum to 2 seconds without accounting for overlap.
- p99 reported without request count or sampling rate.
- GC logs and traces from hosts with unaddressed clock skew.
- A newly deployed un-warmed JVM compared directly against a JVM running for hours.
- Before/after differences smaller than run-to-run noise.
- High process CPU from a background task attributed to an endpoint.
- JVM-wide GC count/time increases attributed to a single request.

**Fix measurement quality before fixing the program.** A sound decision based on bad data can still cause a regression.

## 25. Practice Exercises

### Exercise 1 — Distinguishing two clocks

A method takes 250 ms by `nanoTime`, while `ThreadMXBean` for the current thread increases by only 18 ms.

**Task:** Can you conclude that 232 ms is DB wait? Name at least four other possibilities.

**Hint:** sleep, lock/park, queue/scheduler, CPU throttling; even if I/O is involved, traces are needed to attribute it.

### Exercise 2 — Thread CPU larger than elapsed

Four workers run concurrently for 100 ms, each using 90 ms of CPU.

**Task:** Compute total CPU and explain why it exceeds elapsed time.

**Hint:** 360 CPU-ms across multiple cores; elapsed is about 100 ms.

### Exercise 3 — Wrongly summing spans

A request fans out to A=100 ms and B=150 ms concurrently, then merge=10 ms.

**Task:** Find the ideal elapsed time; explain why it is not 260 ms.

**Hint:** About 160 ms; critical path runs through B.

### Exercise 4 — GC pause vs. cycle

GC cycle elapsed=800 ms, of which application pause phases total about 12 ms.

**Task:** Can you say requests paused for 800 ms? What else should you measure if p99 rises?

**Hint:** No; inspect pause timestamps and correlation with requests.

### Exercise 5 — GC inside a measurement window

A request waits on the network for 120 ms while the JVM experiences a 20 ms GC pause.

**Task:** Can you add them to get request=140 ms? Describe two different timelines.

**Hint:** The pause may fall entirely inside the network wait, or delay post-response processing after bytes arrive.

### Exercise 6 — CPU quota

In 10 seconds, a container consumes 18 CPU-seconds with a quota equivalent to 2 cores.

**Task:** Calculate average cores used and approximate share of quota. On a 16-core host, what share of the whole host is this?

**Hint:** 1.8 cores; roughly 90% of quota and 11.25% of host capacity under the simple model.

### Exercise 7 — Identifying CPU-bound behavior

A service has 75% of on-CPU samples in JSON parsing and hash aggregation, and p95 rises as data size grows. GC pauses are small and DB latency is stable.

**Task:** Formulate an improvement hypothesis, specify how to measure it, and identify correctness pitfalls with selective decoding/batching.

**Hint:** Profile allocation/CPU, preserve schema/filter/aggregation, measure bytes/op, CPU/op, p95, and GC.

### Exercise 8 — Identifying pool wait

A JDBC span is 190 ms, consisting of 130 ms pool acquire and 60 ms execute/fetch.

**Task:** If SQL is optimized from 60 to 20 ms while pool wait stays constant, what is the minimum sequential elapsed time? How should you investigate pool wait?

**Hint:** 150 ms; inspect long transactions, active connections, leaks, queue, and capacity.

### Exercise 9 — GC count is not a leak

After traffic triples, GC count/min doubles while post-GC live heap remains stable.

**Task:** Is there sufficient evidence of a memory leak? Why or why not?

**Hint:** No; higher throughput/allocation rate can explain more frequent GCs.

### Exercise 10 — Heap and RSS

JVM heap used=700 MB, container RSS=1.6 GB.

**Task:** List at least five off-heap components that can contribute to RSS and which tools to inspect.

**Hint:** Direct buffers, thread stacks, metaspace, code cache/JIT, native allocations, mapped pages.

### Exercise 11 — Java `Thread.State`

A thread is `RUNNABLE` in a thread dump.

**Task:** Can you conclude that thread used 100% CPU over the last minute? Which tools should you use?

**Hint:** No; JFR/on-CPU profile/OS scheduler metrics over time.

### Exercise 12 — JFR sampling

A CPU JFR profile records many samples in `transformEvent`.

**Task:** Explain self vs. inclusive time and why you cannot infer "one sample = 1 ms CPU" across all configs.

**Hint:** Sampling has rate/overhead, stack depth, and inlining; check event settings.

### Exercise 13 — GC MXBean

Before a request, `collectionCount=300` and `collectionTime=4500 ms`; afterward, they are 302 and 4535 ms.

**Task:** What is the delta? Can you attribute these 35 ms of GC directly to the request?

**Hint:** 2 collections, 35 ms per metric; that is a JVM-wide interval, not per-request attribution.

### Exercise 14 — CPU throttling

An endpoint has thread CPU=20 ms, elapsed=150 ms, and cgroup throttling spikes sharply at peak.

**Task:** Describe next investigation steps; why should you not assume the 130 ms is remote I/O?

**Hint:** Runnable without CPU due to quota; check scheduler/run queue and dependency spans.

### Exercise 15 — Growing queue

Producers arrive at 1,000 jobs/s while the system completes only 900 jobs/s.

**Task:** How much does backlog grow after 60 seconds without dropping or backpressure? Does adding workers always solve this?

**Hint:** 6,000 jobs; no if CPU/DB is already saturated.

### Exercise 16 — Little's Law

A stable system processes 800 req/s with an average of 160 req waiting/in-process.

**Task:** Compute mean response time. Can you infer p99 from it?

**Hint:** 200 ms; p99 cannot be determined from the mean alone.

### Exercise 17 — Amdahl's Law

A 200 ms request spends 30 ms on CPU transform and 170 ms elsewhere. Transform is sped up 3x.

**Task:** Find the new total, percentage latency reduction, and overall speedup.

**Hint:** 180 ms; 10% reduction, 1.111x speedup in the model.

### Exercise 18 — p99 does not add linearly

Stage A p99=50 ms, stage B p99=70 ms.

**Task:** Can you claim request p99=120 ms? Why or why not?

**Hint:** No; correlation between the distributions and concurrency govern the combined tail.

### Exercise 19 — Benchmarks doing unequal work

The AoS version checks overflow, version, and null; the SoA version skips them and runs faster.

**Task:** Is the comparison valid? Design a correctness gate.

**Hint:** Must enforce identical golden outputs, error semantics, snapshot/ownership, and concurrency contracts before timing.

### Exercise 20 — SIMD will not rescue DB-bound work

A 250 ms request spends 5 ms in CPU transform and the rest mostly on DB/queue. SIMD speeds up transform 5x.

**Task:** What is the minimum latency in the sequential model? What is the percentage improvement?

**Hint:** CPU drops to 1 ms, total 246 ms; 1.6% reduction.

### Exercise 21 — Allocation churn

A pipeline creates three temporary DTOs per record; JFR allocation samples cluster in the mapper, and GC pauses grow under high load.

**Task:** Propose two DOP/DOD changes, correctness tests, and metrics to track.

**Hint:** Typed projection or batched primitives; compare schema/validation/identity, allocations/op, GC, CPU, and p99.

### Exercise 22 — Reading Java demo output

The `RuntimeTimeDemo` demo shows `sleep` elapsed ~100 ms while thread CPU is near 0.

**Task:** Why do we know the cause is sleep in this code, whereas in a production API you cannot infer the cause from the difference between the two clocks?

**Hint:** In the demo we know the implementation; production also has locks/I/O/scheduling/async.

### Exercise 23 — Profiling security

A JFR recording contains stack traces, file paths, and thread names. The team plans to post it in a public group.

**Task:** Propose a review, data minimization, and access-control procedure before sharing.

**Hint:** Record minimal scope, inspect sensitive fields, store in authorized locations.

### Exercise 24 — Multi-thread coordination

Thread A submits CPU-heavy work to thread pool B and calls `join`. Only A's `ThreadMXBean` is measured.

**Task:** Does that CPU number include B? Design a properly scoped measurement.

**Hint:** No; use process-wide profiling or worker/task-level CPU measurement.

### Exercise 25 — Integrated case study

A service has p99=600 ms, and on a typical request:

```text
queue:       40 ms
decode:      65 ms
transform:   80 ms
pool wait:  110 ms
DB call:   155 ms
serialize:  25 ms
```

**Task:** Compute the sum of stage wall times for that request; if decode is reduced by 30 ms and transform by 25 ms, what is the projected new sum holding other stages fixed? Can you conclude the new p99?

**Hint:** 475 ms -> 420 ms; p99 must be measured over the post-change request distribution.

### Exercise 26 — Challenging a proposal

A team wants to increase heap from 1 GiB to 4 GiB solely because a chart shows rising GC count.

**Task:** List the metrics needed before changing heap size and the risks inside a memory-limited container.

**Hint:** Allocations, live set, pauses, RSS, collector, cgroup OOM, latency, throughput.

### Exercise 27 — Testing an SoA optimization

A test shows CPU time/op dropped 25%, GC pauses barely changed, and p99 rose 10%.

**Task:** Should this ship immediately? List hypotheses explaining why p99 worsened.

**Hint:** Lock contention, queueing, conversion cost, memory pressure, output creation, workload skew, or sampling noise.

### Exercise 28 — Avoiding coordinated omission

A closed-loop load test runs 100 concurrent requests, and slow requests reduce the send rate.

**Task:** Why might the test underestimate latency under a fixed arrival rate? Propose an alternative measurement approach.

**Hint:** Match the load model to real user behavior/SLO, e.g., open-loop fixed-rate generation tracking missed deadlines.

## 26. Performance Diagnostics and Verification Checklist

### 26.1. Measurement contract

- [ ] Clearly defined the problem: endpoint/job, latency SLO, throughput, error rate.
- [ ] Distinguished **wall elapsed, thread CPU, process CPU, off-CPU, GC pause**.
- [ ] Every metric has units and scope: thread/process/container/host/request.
- [ ] Distinguished cumulative counters, gauges, histograms, and events.
- [ ] Recorded time window and appropriate correlation IDs/timestamps.
- [ ] Did not sum overlapping child spans or per-stage p99s.
- [ ] Did not label `elapsed - CPU` as I/O time without proof.

### 26.2. Evidence sources

- [ ] Collected stage timings for queue, parse, compute, pool, DB, serialize.
- [ ] Collected process/container CPU and core quota/throttling if running in a container.
- [ ] Collected allocation rate, heap occupancy, GC pause distribution/GC logs when needed.
- [ ] Collected JFR/on-CPU profiles for CPU hotspots.
- [ ] Collected JFR wait/monitor/thread dumps when suspecting locks/parks.
- [ ] Collected dependency/DB metrics when suspecting I/O.
- [ ] Collected queue depth/age and worker/connection/in-flight counts.
- [ ] Recorded data size/distribution and JDK/collector/flags versions.

### 26.3. Hypothesis testing

- [ ] Identified at least one critical path and a falsifiable hypothesis.
- [ ] Ruled out competing causes such as GC, DB, CPU quota, or deployment changes.
- [ ] Identified which stage the planned change targets, avoiding aimless optimization.
- [ ] For SoA/ECS/SIMD/batching, verified golden/reference tests and invariants.
- [ ] Checked null, overflow, ordering, snapshot, version, and concurrency semantics.
- [ ] Kept workload/validation/input equivalent between before and after.
- [ ] Measured build/conversion, CPU, memory, GC, throughput, and p99 as appropriate.
- [ ] Checked noise/confidence and sufficient sample count before concluding.
- [ ] Evaluated profiling/instrumentation overhead.

### 26.4. Operations

- [ ] Recordings/logs do not contain or leak sensitive data outside policy.
- [ ] CPU/heap/disk limits are set for profiling and logs.
- [ ] Post-rollout monitoring dashboard and regression stop criteria are in place.
- [ ] Rollback/feature flag or safe recovery path is ready.
- [ ] Report documents conclusions, evidence, conditions, and limitations.

## 27. Glossary Summary

| Term | Brief definition |
|---|---|
| **Elapsed/wall time** | Real time interval from start to end of an operation |
| **On-CPU time** | Interval executing on CPU per the measurement source |
| **Off-CPU time** | Interval not executing on CPU; multiple possible causes |
| **Thread CPU time** | CPU accumulated by a single thread |
| **Process CPU time** | Total process CPU (across threads/cores) |
| **CPU utilization** | Ratio of CPU used against a specified capacity denominator |
| **CPU throttling** | CPU restriction caused by quota/scheduler policy |
| **GC pause** | Application thread pause interval per collector event |
| **GC cycle elapsed** | Duration of a GC cycle, potentially including concurrent phases |
| **Allocation rate** | Bytes allocated per unit time |
| **Live set** | Objects still kept alive at a given time/GC phase |
| **Heap occupancy** | Heap memory currently in use |
| **Safepoint** | Point where the JVM coordinates threads for certain runtime operations |
| **CPU profile** | Sampling where CPU is executing |
| **Off-CPU profile** | Sampling/measuring where threads are not running on CPU |
| **JFR** | Java Flight Recorder, records JVM events |
| **JMC** | Java Mission Control, UI for analyzing JFR |
| **Thread dump** | Point-in-time snapshot of thread stacks/states |
| **Trace span** | Time interval of an operation in a trace |
| **Critical path** | Dependency chain governing total elapsed time |
| **Queue wait** | Time work spends waiting to be serviced |
| **Backpressure** | Throttling upstream sources when downstream cannot keep up |
| **p95/p99 latency** | Percentiles of the observed latency distribution |
| **Amdahl's Law** | Upper bound on improvement when optimizing only part of a program |
| **Little's Law** | Relation \(L=\lambda W\) under appropriate steady-state conditions |
| **JMH** | Java Microbenchmark Harness |
| **AoS/SoA** | Two ways of laying out records vs. primitive columns |
| **ECS** | Entity–Component–System, separating entities, components, and systems |
| **SIMD** | Single instruction processing multiple data elements across lanes |

## 28. Key Takeaways

- **Elapsed is not CPU.** A slow request may result from computation, network, locks, queues, scheduling, or CPU throttling.
- **Off-CPU is not automatically I/O.** Specific instrumentation is needed to distinguish pool wait, thread park, socket read, and unscheduled wait time.
- **Total CPU across threads can exceed wall elapsed** because threads run concurrently across multiple cores.
- **GC collection time/cycle elapsed is not automatically GC pause.** Inspect actual pause events/phases and correlate with the critical path.
- **Frequent GC does not by itself prove a leak.** Check allocation rate, live set, heap trends, and retention analysis.
- **JFR, GC logs, thread dumps, and OS/container metrics complement one another**; no single source explains the whole system.
- **Percentiles and overlapping spans do not add linearly.** Measure end-to-end p95/p99 and the true critical path.
- **CPU% requires a denominator**: host, container quota, process, or core count.
- **Optimize for measured bottlenecks.** DOP/DOD techniques like SoA, ECS, batching, selective decoding, and SIMD pay off when they meaningfully target CPU/allocation/locality while preserving contracts.
- **Correctness comes first.** A faster implementation with wrong IDs, overflow, broken state/snapshots, or incorrect numeric results is not an improvement.
- **Benchmarks must match work and conditions**; report latency distribution, throughput, CPU, GC, memory, and variance.
- **Define acceptance thresholds and rollback**, and re-measure after rollout because production workloads can shift.

When diagnosing performance in a data-oriented system, start with **"Where is time actually going, at what scope is it measured, and is it on the critical path?"**, rather than **"Should we switch to primitive arrays or increase the heap?"**. Separating CPU time, wait time, and GC activity accurately lets you choose the right optimization — from queries and resource waits to concurrency control, memory layout, and batch processing — and then **verify effectiveness without compromising data correctness**.
