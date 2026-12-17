# Understanding totalMemory(), freeMemory(), and maxMemory()

`Runtime.totalMemory()`, `Runtime.freeMemory()`, and `Runtime.maxMemory()` are three fundamental methods for observing heap memory reported by the JVM. They respectively report the amount of heap currently allocated/available for use, the free amount within that heap, and the maximum heap limit the JVM will attempt to use. Together, these three values give an application or monitoring tool a quick snapshot of the heap, but they are not a measurement of total process RAM and are insufficient to conclude a memory leak.

The most important point is understanding the exact scope and relationship among these values. Under common HotSpot interpretation, estimated used heap can be calculated as `totalMemory() - freeMemory()`. The `freeMemory()` portion is only the free space within the currently allocated heap; the JVM may still expand the heap up to `maxMemory()` if configuration, collector, and operating system permit. Return values can change between calls, and individual calls do not form an atomic snapshot.

This lesson explains the contract of these three APIs, how to calculate and display metrics safely, their relationship with `-Xms`/`-Xmx`, how to cross-check with JMX and GC logs, and a workflow for reading heap trends to distinguish allocation pressure, live-set growth, and memory leaks.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of `totalMemory()`, `freeMemory()`, and `maxMemory()`.
2. Distinguish current heap capacity, free space within that capacity, and heap expansion potential.
3. Compute estimated used heap and headroom from Runtime values.
4. Understand why values can change over time and do not form an atomic snapshot.
5. Relate the APIs to `-Xms`, `-Xmx`, and heap ergonomics.
6. Distinguish heap metrics from RSS, native memory, and container memory.
7. Cross-check Runtime APIs with `MemoryMXBean` and `MemoryUsage`.
8. Collect metrics using Java code, JMX, `jcmd`, GC logs, and JFR.
9. Recognize common heap fluctuation patterns.
10. Avoid false conclusions when monitoring or diagnosing OutOfMemoryError.

## 1. Runtime and Scope of the Memory Methods

### 1.1. Obtaining the Runtime instance

`Runtime` represents the runtime environment of a Java application. An application obtains the current instance via:

~~~java
Runtime runtime = Runtime.getRuntime();
~~~

The three memory methods are:

- `totalMemory()`: total memory currently reserved by the JVM for objects on the heap, as reported by the API.
- `freeMemory()`: estimate of free memory within the currently allocated heap.
- `maxMemory()`: maximum amount of memory the JVM will attempt to use for the heap.

Values are returned in bytes as `long`. When displaying, convert to MiB or GiB for readability; when computing, keep bytes intact to avoid precision loss.

### 1.2. These APIs describe the heap

These methods are used to observe memory for object allocation on the Java heap. They do not fully report total process memory.

A JVM process may also use:

- Metaspace and class metadata.
- JIT code cache.
- Native thread stacks.
- Direct byte buffers and native buffers.
- Memory allocated by JNI or native libraries.
- JVM runtime structures, memory mappings, and other regions.

Therefore, do not use `totalMemory()` or `maxMemory()` to infer RSS or container memory budgets.

### 1.3. Not an exact measurement of live objects

`freeMemory()` is an estimate. The heap may contain uncollected garbage; thus, the inferred used portion does not mean all objects are reachable and business-critical.

A high heap snapshot can be a normal state between two GC cycles. To understand the live set, observe after an appropriate collection and track trends over multiple cycles.

## 2. totalMemory() — Current Heap Capacity

### 2.1. Meaning

`totalMemory()` returns the total memory currently reserved by the JVM for the heap to serve object allocation. In HotSpot, this value is typically interpreted close to the current committed heap capacity.

It is not the amount of space occupied by objects. It describes the heap capacity currently available for use, including both used and free portions.

Example:

- `totalMemory()` = 1,024 MiB.
- `freeMemory()` = 400 MiB.
- Estimated used heap is approximately 624 MiB.

### 2.2. totalMemory() can grow

The JVM may start with a heap smaller than the maximum limit and expand as allocation demand increases. In that case, `totalMemory()` can grow over time.

Illustrative example:

| Time | totalMemory() | freeMemory() | Estimated Used |
|---|---:|---:|---:|
| T0 | 512 MiB | 300 MiB | 212 MiB |
| T1 | 768 MiB | 250 MiB | 518 MiB |
| T2 | 1,024 MiB | 410 MiB | 614 MiB |

The JVM increased capacity between samples. This is not automatically a memory leak; the application may be experiencing higher load or the heap may be adapting to allocation pressure.

### 2.3. totalMemory() can remain unchanged after GC

After a collection, used may drop sharply while total stays unchanged. The JVM may retain capacity to serve subsequent allocations rather than immediately returning committed heap back to the operating system.

Therefore, high committed/total after GC does not by itself prove the heap is leaking.

### 2.4. totalMemory() does not necessarily equal -Xms

`-Xms` configures the initial heap size. `totalMemory()` is the value at call time. After the JVM starts and runs, the value may change according to heap policy, collector, and runtime.

Do not use `totalMemory()` as a way to directly read the `-Xms` command-line argument.

## 3. freeMemory() — Free Space in the Current Heap

### 3.1. Meaning

`freeMemory()` returns an estimate of free heap space available for object allocation within the heap currently reserved by the JVM.

Example:

- `totalMemory()` = 1,024 MiB.
- `freeMemory()` = 256 MiB.
- Estimated heap used = 768 MiB.

This free space can be used for new allocations without expanding heap capacity first, depending on object size and allocation conditions.

### 3.2. freeMemory() is not total heap headroom

If `maxMemory()` is greater than `totalMemory()`, the JVM may still have room to expand the heap. That potential expansion is not counted in `freeMemory()`.

In a simple model:

- Current free space: `freeMemory()`.
- Additional expandable capacity: `maxMemory() - totalMemory()` when max is defined and greater than total.
- Theoretical total headroom to max: approximately `maxMemory() - usedEstimate`.

These calculations are only estimates. The JVM might fail to expand due to OS/container limits, native memory pressure, collector constraints, or allocation shape.

### 3.3. freeMemory() can increase after GC

When GC reclaims unreachable objects, heap used can decrease and free memory can increase.

~~~text
Before GC:
totalMemory = 1,024 MiB
freeMemory  =   120 MiB
used        ≈   904 MiB

After GC:
totalMemory = 1,024 MiB
freeMemory  =   620 MiB
used        ≈   404 MiB
~~~

This is an illustrative example. Capacity stays the same, but free space increases because objects were reclaimed.

### 3.4. freeMemory() does not guarantee a specific allocation succeeds

A large object, an allocation needing a contiguous region, or a specific heap condition might not be satisfied simply because total free memory looks sufficient. The collector may need to run, the heap may need to expand, or the allocation may fail.

With collectors that partition the heap into regions or use specialized allocation mechanisms, total free bytes do not fully describe the ability to satisfy individual allocations.

### 3.5. Do not call System.gc() to beautify metrics

`System.gc()` only requests the JVM to consider performing garbage collection; the JVM may ignore it or handle it according to configuration and collector. Calling it before reading `freeMemory()` does not produce a stable measurement, does not guarantee reclaiming all garbage, and can introduce pauses or overhead.

In monitoring, observe natural GC via logs/JFR instead of actively forcing GC to make metrics drop.

## 4. maxMemory() — Maximum Heap Limit

### 4.1. Meaning

`maxMemory()` returns the maximum amount of memory that the JVM will attempt to use for the heap. In HotSpot, it usually corresponds to the heap maximum set by `-Xmx` or chosen via ergonomics.

Example:

~~~bash
java -Xms512m -Xmx2g -jar app.jar
~~~

In this configuration, the heap has an initial size of 512 MiB and a maximum size of 2 GiB. `maxMemory()` typically reports approximately the 2 GiB limit, with possible differences due to JVM rounding, alignment, or platform limits.

### 4.2. maxMemory() is not free physical RAM on the machine

If `maxMemory()` reports 2 GiB, that does not mean the machine has 2 GiB of RAM available or that the process is allowed to use 2 GiB in total.

This is the heap limit. The process still needs memory for metaspace, code cache, thread stacks, direct buffers, native libraries, and other regions.

### 4.3. maxMemory() can be undefined

By API contract, if there is no inherent maximum limit defined, `maxMemory()` may return `-1`.

When processing the result, check for negative values before calculating headroom. Do not print `-1` as a valid byte count and do not subtract directly and display a negative result as capacity.

~~~java
long max = Runtime.getRuntime().maxMemory();

if (max < 0) {
    System.out.println("Heap maximum is undefined");
} else {
    System.out.println("Heap maximum is known");
}
~~~

In many modern HotSpot configurations, max is usually defined, but monitoring code should follow the API contract.

### 4.4. maxMemory() does not guarantee the JVM can use it all

Even when max is defined, the process must still operate within OS/container limits. If native memory grows or the container memory limit is too low, the process may be killed before the Java heap reaches max.

Max is a limit the runtime will attempt to respect, not a guarantee that the system always provides enough physical RAM for the entire heap.

## 5. Relationship Between the Three Values

### 5.1. Estimated used heap formula

At closely spaced sampling times:

\[
\text{usedEstimate} \approx
\text{totalMemory()} - \text{freeMemory()}
\]

Example:

- total = 1,536 MiB.
- free = 384 MiB.
- estimated used = 1,152 MiB.

This must be called an estimate because the two methods are invoked separately, heap state can change between calls, and free memory is approximate.

### 5.2. Expandable heap headroom

When max is defined:

\[
\text{expandableHeadroom} \approx
\max(0,\text{maxMemory()}-\text{totalMemory()})
\]

This is the additional heap capacity that can still grow within the reported limit. It is not currently free heap space.

### 5.3. Theoretical total headroom

One can estimate:

\[
\text{heapHeadroomEstimate} \approx
\text{maxMemory()}-\text{usedEstimate}
\]

This calculation is only meaningful when max is valid and the values are read closely together. It does not guarantee any arbitrary object will allocate successfully, nor does it account for native/process memory constraints.

### 5.4. Relationship diagram

~~~text
Heap maximum (maxMemory)
+---------------------------------------------------+
|                                                   |
|  Current capacity (totalMemory)                   |
|  +--------------------------------------------+   |
|  | Used estimate                              |   |
|  |--------------------------------------------|   |
|  | Current free (freeMemory)                  |   |
|  +--------------------------------------------+   |
|                                                   |
|  Headroom the JVM can still expand the heap       |
|                                                   |
+---------------------------------------------------+
~~~

The diagram is a conceptual model. It illustrates the relationship between capacity and limit, not every detail of page allocation or collector layout.

### 5.5. Calculation table example

Suppose the Runtime API returns:

| Value | Bytes | Approx. MiB |
|---|---:|---:|
| totalMemory() | 1,610,612,736 | 1,536 |
| freeMemory() | 402,653,184 | 384 |
| maxMemory() | 4,294,967,296 | 4,096 |
| used estimate | 1,207,959,552 | 1,152 |
| expandable headroom | 2,684,354,560 | 2,560 |
| total headroom estimate | 3,087,007,744 | 2,944 |

Used estimate = total - free. Expandable headroom = max - total. Total headroom estimate = max - used.

Do not add used, free, total, and max as independent memory regions. They are quantities with containment relationships.

## 6. Java Examples for Reading and Displaying Metrics

### 6.1. Basic snapshot

~~~java
public final class RuntimeMemorySnapshot {
    private static final long MIB = 1024L * 1024L;

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long total = runtime.totalMemory();
        long free = runtime.freeMemory();
        long max = runtime.maxMemory();

        long usedEstimate = total - free;

        System.out.printf("total: %d MiB%n", total / MIB);
        System.out.printf("free:  %d MiB%n", free / MIB);
        System.out.printf("used:  %d MiB%n", usedEstimate / MIB);

        if (max >= 0) {
            System.out.printf("max:   %d MiB%n", max / MIB);
            System.out.printf(
                "expandable headroom: %d MiB%n",
                Math.max(0L, max - total) / MIB
            );
            System.out.printf(
                "heap headroom estimate: %d MiB%n",
                Math.max(0L, max - usedEstimate) / MIB
            );
        } else {
            System.out.println("max: undefined");
        }
    }
}
~~~

The example uses integer division to display MiB. If fractional precision is needed, convert to `double` when formatting, while keeping byte counts as `long` in calculations.

### 6.2. Formatting helper handling undefined values

~~~java
private static String formatMiB(long bytes) {
    if (bytes < 0) {
        return "undefined";
    }

    return String.format("%.2f MiB", bytes / (1024.0 * 1024.0));
}
~~~

Do not pass `maxMemory()` to a positive-only formatter without checking for `-1`.

### 6.3. Sampling with timestamps

~~~java
import java.time.Instant;

public final class HeapSampler {
    public static void sample() {
        Runtime runtime = Runtime.getRuntime();

        long total = runtime.totalMemory();
        long free = runtime.freeMemory();
        long max = runtime.maxMemory();
        long used = total - free;

        System.out.printf(
            "%s total=%d free=%d used~=%d max=%d%n",
            Instant.now(),
            total,
            free,
            used,
            max
        );
    }
}
~~~

Timestamps help correlate with GC logs, request metrics, and JFR. For continuous monitoring, use a scheduler with an appropriate interval and avoid excessively noisy logging.

### 6.4. Why is the snapshot not atomic?

The three methods are called sequentially. Meanwhile:

- Another application thread may allocate objects.
- GC may start or complete.
- The JVM may expand the heap.
- Some objects may be reclaimed.

Therefore, total/free/max values in a single log line are closely spaced readings, not a transactional snapshot. When more consistent administrative data is needed, use the appropriate memory management APIs while recognizing that they also reflect state at sample time.

## 7. Relationship with -Xms, -Xmx, and Heap Ergonomics

### 7.1. -Xms

`-Xms` sets the initial heap size. It influences the starting point and heap policy, but does not mean `totalMemory()` always stays at that value throughout the JVM lifecycle.

Example:

~~~bash
java -Xms512m -jar app.jar
~~~

The JVM may start with heap capacity near the initial level and then expand based on demand, depending on configuration and collector.

### 7.2. -Xmx

`-Xmx` sets the heap maximum:

~~~bash
java -Xmx4g -jar app.jar
~~~

In standard HotSpot configurations, `maxMemory()` will report approximately this limit. If the application approaches max and GC cannot reclaim enough objects, allocation may fail with `OutOfMemoryError: Java heap space`.

### 7.3. Fixed heap size

If configured with:

~~~bash
java -Xms2g -Xmx2g -jar app.jar
~~~

then initial and maximum heap are equal. `totalMemory()` may be near that level from the start, though page residency in RAM still depends on the OS and page touching. Do not infer that all 2 GiB are resident solely from the total value.

### 7.4. Ergonomics

If `-Xmx` is not specified, the JVM may select heap maximum based on machine/container resources, version, and ergonomics flags such as `-XX:MaxRAMPercentage`.

Check the actual effective configuration:

~~~bash
jcmd PID VM.flags
~~~

And inspect startup properties/settings when needed. Do not infer max solely from host total RAM, especially when the application runs in a container.

### 7.5. Do not set heap max to the entire container limit

The container limit applies to process/cgroup memory, not just the Java heap. Budget must be left for:

- Metaspace and class metadata.
- JIT code cache.
- Native thread stacks.
- Direct buffers and native libraries.
- GC metadata and runtime structures.
- Agents, profilers, memory mappings, and operational headroom.

A JVM can be OOMKilled by the container before the heap reaches `maxMemory()` if other regions push total memory past the limit.

## 8. Cross-Checking with MemoryMXBean and MemoryUsage

### 8.1. Why use JMX?

The Runtime API is suitable for simple examples or quick diagnostics. JMX provides a more standardized observation interface and adds fields such as init, committed, and max.

Example:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class HeapUsageMXBean {
    public static void main(String[] args) {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage usage = bean.getHeapMemoryUsage();

        print("init", usage.getInit());
        print("used", usage.getUsed());
        print("committed", usage.getCommitted());
        print("max", usage.getMax());
    }

    private static void print(String name, long bytes) {
        if (bytes < 0) {
            System.out.println(name + "=undefined");
            return;
        }

        System.out.printf(
            "%s=%.2f MiB%n",
            name,
            bytes / (1024.0 * 1024.0)
        );
    }
}
~~~

### 8.2. MemoryUsage fields

| Field | Meaning |
|---|---|
| `init` | Initial amount requested or used by the JVM; may be undefined |
| `used` | Amount of memory reported as used at sample time |
| `committed` | Amount of memory committed for JVM use |
| `max` | Maximum limit; `-1` if undefined |

In HotSpot, `Runtime.totalMemory()` is typically close to heap `MemoryUsage.getCommitted()`; `Runtime.maxMemory()` is typically close to `MemoryUsage.getMax()`. This is a common practical correlation, not a guarantee that every vendor/JDK/pool must produce identical values.

### 8.3. MemoryPoolMXBean

JMX also allows inspecting individual pools:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();

    System.out.printf(
        "%s used=%d committed=%d max=%d%n",
        pool.getName(),
        usage.getUsed(),
        usage.getCommitted(),
        usage.getMax()
    );
}
~~~

Pool names and counts depend on the collector. Do not hard-code a fixed set of pool names and assume it holds for Serial, Parallel, G1, ZGC, and Shenandoah.

### 8.4. Heap usage and non-heap usage

`MemoryMXBean.getHeapMemoryUsage()` reports the heap. `getNonHeapMemoryUsage()` reports JVM-managed non-heap memory pools, such as Metaspace and certain other runtime areas.

Non-heap does not fully include all native allocations, direct buffers, or OS memory. Thus, even the sum of JMX heap + non-heap does not equal total process RSS in all cases.

## 9. Observing Metrics with JVM Tools

### 9.1. jcmd

Retrieve heap information:

~~~bash
jcmd PID GC.heap_info
~~~

This command displays collector- and JDK-dependent heap information. Use it to cross-check the Runtime API and JMX at closely aligned times.

View effective flags:

~~~bash
jcmd PID VM.flags
~~~

### 9.2. jstat

GC statistics can be sampled via:

~~~bash
jstat -gcutil PID 1000 10
~~~

This example takes 10 samples, one per second. Columns and pools depend on JDK version. `jstat` is useful for trends, but does not explain which objects retain heap.

### 9.3. Unified GC logging

On JDK 9 and above:

~~~bash
-Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags
~~~

GC logs help correlate:

- Heap before/after collection.
- Pause duration.
- Young/full/mixed collections or collector-specific phases.
- Heap occupancy.
- Collection cause.
- GC frequency and post-collection trend.

Do not use a single Runtime API reading as a substitute for logs over time.

### 9.4. JFR

JFR can be recorded during an investigation window:

~~~bash
jcmd PID JFR.start name=heap-observe settings=profile duration=60s filename=heap-observe.jfr
jfr summary heap-observe.jfr
~~~

JFR can provide GC events, heap summaries, allocation events, CPU, and thread activity depending on JDK/recording configuration. It helps connect heap fluctuations with allocation and workload.

### 9.5. Heap dump

When post-GC used memory rises steadily over multiple cycles, a heap dump helps locate objects retaining heap:

- Dominator tree and retained size.
- Path to GC roots.
- Caches, queues, or static collections growing unboundedly.
- Retained sessions, listeners, or task results.
- Classes with abnormally high instance counts.

The Runtime API only gives aggregate numbers; a heap dump explains the object graph and reachability causes.

### 9.6. OS and container metrics

Track RSS/working set, cgroup memory current/limit, CPU quota, and throttling. These metrics are essential because the Java heap is only part of process memory.

If heap metrics are stable while RSS increases, investigate direct buffers, native allocations, thread stacks, metaspace, code cache, and memory mappings.

## 10. Reading Trends and Distinguishing Scenarios

### 10.1. Used rises, total stays constant

Example:

| Time | Total | Free | Estimated Used |
|---|---:|---:|---:|
| T0 | 2 GiB | 1.2 GiB | 0.8 GiB |
| T1 | 2 GiB | 800 MiB | 1.2 GiB |
| T2 | 2 GiB | 400 MiB | 1.6 GiB |

The application is consuming more of the already committed heap. A leak cannot be concluded yet. Wait to observe GC and inspect used after collection.

### 10.2. Used drops after GC

If free increases and used estimate drops after a collection, GC reclaimed a number of objects. If total remains unchanged, the JVM may be keeping capacity for future allocations.

This is common behavior and does not by itself indicate improper heap sizing.

### 10.3. Total rises, max stays constant

The JVM expanded heap capacity within the maximum limit. This can be a normal response to allocation pressure.

Watch whether total continues approaching max or stabilizes after workload drops. Cross-check container memory to ensure budget remains.

### 10.4. Post-GC used grows over multiple cycles

This is a signal to investigate retention. If workload is comparable while the post-GC baseline rises steadily, objects may be retained by a cache, queue, session, static field, or unintended reference path.

Use a heap dump and paths to GC roots to identify the retaining objects. Switching collectors does not resolve reachable objects.

### 10.5. Free is low while total is far from max

The JVM can still expand the heap. Low free only indicates current capacity is nearly full, not that max has been reached.

However, expansion depends on configuration, collector, and OS/container resources. If the process is already near its memory limit, the JVM may fail to expand.

### 10.6. Heap is low while process memory is high

If total/used/max are low while RSS or container memory is high, shift the investigation to native memory and non-heap regions. Check direct buffers, thread count, stack size, metaspace, code cache, JNI, and native libraries.

Do not increase heap max when the issue lies outside the heap.

## 11. Practical Diagnostic Examples

### 11.1. Application with hourly traffic surges

Metrics show used increasing during peak hours, total rising alongside it, and max remaining stable. After peak hours, GC reclaims many objects and used drops, yet total remains high.

Interpretation:

- The JVM expanded capacity to serve peak load.
- Temporary objects were reclaimed.
- Committed heap may have been retained.
- There is no evidence of a memory leak solely from total not shrinking.

Inspect the post-GC baseline and RSS before changing heap sizing.

### 11.2. Unbounded cache growth

Post-GC used increases over several hours even though request rate and input data are relatively stable. Free gradually decreases and total approaches max.

Resolution steps:

1. Collect GC logs to determine the post-collection baseline.
2. Capture a heap dump at an appropriate point.
3. Locate dominators with large retained sizes.
4. Check cache eviction, key cardinality, and TTL.
5. Fix the retention policy and measure again.

### 11.3. High allocation churn

Used increases rapidly between GCs and drops sharply after collections. The post-GC baseline is stable, but GC occurs frequently.

This may be allocation churn rather than a leak. Use JFR allocation profiling to identify classes/methods creating many objects. Reduce unnecessary allocations if metrics show significant CPU/GC cost.

### 11.4. Container OOMKilled

The Runtime API reports heap used significantly below max, yet the process is killed. This can happen when native memory, direct buffers, thread stacks, or other areas push cgroup memory past its limit.

Cross-check heap, RSS, NMT, direct buffer pools, thread count, and container memory. Never treat `maxMemory()` as the entire process budget.

## 12. Building Metrics and Alerts

### 12.1. Metrics to record

| Metric | Source | Meaning |
|---|---|---|
| Heap total/committed | Runtime/JMX | Currently available capacity |
| Heap free | Runtime | Free space in current capacity |
| Heap used estimate | total - free | Estimated used portion |
| Heap max | Runtime/JMX | Heap limit |
| Post-GC used | GC log/JFR/JMX | Approximation of live-set trend |
| GC pause/count | GC log/JFR | Collection cost and frequency |
| Allocation rate | JFR/profiler | Rate of object creation |
| RSS/working set | OS | Resident process pages |
| Container memory | cgroup/container runtime | Usage relative to limit |

Record source, units, and timestamps explicitly. If scraping metrics from different sources, they may not align to the exact same instant.

### 12.2. Trend-based alerting

Do not use a single absolute free memory threshold for every application. Alert when:

- Used approaches max over a sustained window.
- Total rises continuously and approaches max.
- Post-GC baseline rises persistently.
- Repeated Full GCs or allocation failures occur.
- GC pause p99 exceeds target.
- RSS/container memory approaches limit.

Thresholds must be determined from workload, SLA, collector, and memory budget.

### 12.3. Avoiding false alerts

A single low free memory reading may simply occur right before a GC. A single total increase may be normal heap growth. Use multiple samples, GC events, and post-GC baselines to establish trends.

## 13. Pitfalls to Avoid

1. **Assuming totalMemory() is heap used.** It is current capacity, not space occupied by objects.
2. **Assuming freeMemory() is all expandable heap headroom.** It only estimates free space within current capacity.
3. **Assuming maxMemory() is free physical RAM.** It is the heap limit the JVM will attempt to use.
4. **Assuming totalMemory() always equals -Xms.** Heap capacity can change after startup.
5. **Assuming maxMemory() always equals the exact -Xmx string.** Values may be affected by alignment, ergonomics, and implementation.
6. **Assuming maxMemory() is never negative.** The API may return -1 if max is undefined.
7. **Assuming total/free/max are an atomic snapshot.** Methods are called separately and the heap can change between reads.
8. **Assuming total - free is exact reachable objects.** It is a used estimate; uncollected garbage may still be included.
9. **Assuming low free always leads to OutOfMemoryError.** The JVM may GC or expand the heap if possible.
10. **Assuming high free guarantees every allocation succeeds.** Object size, heap layout, and runtime conditions still apply.
11. **Assuming calling System.gc() always increases freeMemory.** It is only a request, not a guarantee.
12. **Assuming GC must reduce totalMemory.** The JVM may keep capacity after collection.
13. **Assuming maxMemory limits total process memory.** Native memory and non-heap have separate budgets.
14. **Assuming a container cannot OOM if heap hasn't reached max.** Cgroups account for areas outside the Java heap as well.
15. **Assuming Runtime API replaces JMX and GC logs.** Additional sources provide pools, phases, and detailed trends.
16. **Assuming a single high used snapshot proves a leak.** Compare post-GC baselines over multiple cycles and inspect object retention.
17. **Assuming used dropping after GC proves the application has no leak.** A leak can still exist in the remaining baseline and grow gradually.
18. **Assuming changing the collector fixes object retention.** A collector cannot reclaim objects that remain reachable.
19. **Assuming MB and MiB are the same units.** 1 MiB = 1,048,576 bytes; 1 MB = 1,000,000 bytes.
20. **Assuming an int can hold byte counts.** Large heaps exceed `int` range; use `long`.

## 14. Checklist for Using the Runtime Memory API

- [ ] Obtain a Runtime instance via `Runtime.getRuntime()`.
- [ ] Read total, free, and max in bytes as `long`.
- [ ] Compute used estimate as total - free.
- [ ] Check `max < 0` before computing headroom.
- [ ] Record timestamps and consistent units.
- [ ] Do not treat readings as an atomic snapshot.
- [ ] Do not call `System.gc()` merely to make metrics look cleaner.
- [ ] Cross-check with `MemoryMXBean`/`MemoryUsage` when needed.
- [ ] Enable GC logging to inspect pre/post-collection trends.
- [ ] Use JFR when tracking allocation churn.
- [ ] Use heap dumps when post-GC baseline rises and object retention must be found.
- [ ] Monitor RSS/container memory to detect native memory pressure.
- [ ] Do not set heap max equal to total container memory.
- [ ] Base alerts on trends and SLAs, not a single snapshot.

## Conclusion

`Runtime.totalMemory()` reports current heap capacity; `Runtime.freeMemory()` estimates free space within that capacity; `Runtime.maxMemory()` reports the maximum heap limit the JVM will attempt to use. Used can be estimated as total minus free, and expandable capacity as max minus total when max is defined.

These metrics vary with workload, GC, and heap ergonomics. They are not an atomic snapshot, do not measure reachable objects precisely, and do not represent total process RAM. `-Xms` affects initial heap size; `-Xmx` sets the heap limit, while native memory and container budgets must still be accounted for separately.

In operations, record total/free/max with timestamps, cross-check against JMX, GC logs, and JFR, and observe post-GC baselines across multiple cycles. If the baseline rises, use heap dumps to find object retention; if the heap is stable while RSS grows, investigate native memory. Interpreting these three methods accurately helps distinguish heap capacity, allocation pressure, and memory limits before tuning.
