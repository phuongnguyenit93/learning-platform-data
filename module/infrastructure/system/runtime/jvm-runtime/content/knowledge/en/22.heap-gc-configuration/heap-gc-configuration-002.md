# Used, Committed, Reserved, and How to Read Heap Metrics

When observing JVM memory, the three numbers `used`, `committed`, and `reserved` describe three different states of a memory region. `used` shows the portion of the heap currently in use; `committed` shows the portion of the heap the JVM has committed for potential use; `reserved` usually refers to the virtual address space the JVM reserves up front for the heap. These three values cannot be summed together as three independent blocks of memory.

This distinction is critical when reading dashboards, GC logs, JMX, Native Memory Tracking (NMT), or OS metrics. A heap may be using little memory while having committed more to be ready for allocations. The JVM can also reserve a large address range without committing all of it. Conversely, a process can consume more RAM than committed heap because of metaspace, code cache, native thread stacks, direct buffers, native libraries, and other runtime structures.

This lesson explains the meaning of each quantity, how they relate to `-Xms` and `-Xmx`, how to retrieve metrics from Java APIs and operational tools, and an analysis workflow when heap usage, committed memory, or RSS grows abnormally.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish used, committed, reserved, max, and free in the context of the heap.
2. Explain why committed can be larger than used and reserved can be larger than committed.
3. Correctly read `MemoryUsage` and `Runtime` methods.
4. Distinguish heap metrics from RSS, virtual size, and container memory.
5. Understand the relationship between `-Xms`, `-Xmx`, heap growth, and committed memory.
6. Know why `-Xmx` is not a limit on total process memory.
7. Collect metrics using JMX, `jcmd`, `jstat`, GC logs, JFR, and NMT.
8. Identify different memory growth patterns: live set growth, allocation churn, committed heap growth, and native memory growth.
9. Avoid double-counting metrics or concluding a memory leak from a single snapshot.
10. Build a workflow for monitoring heap headroom and diagnosing OOMEs.

## 1. Memory Region Model: Reserved, Committed, and Used

### 1.1. Viewing the Heap as an Address Space with Multiple States

To understand these numbers, picture the JVM reserving a virtual address space for the heap. Within that space, a portion is committed for the JVM to use. Within the committed portion, a portion currently holds objects or heap data and is counted as used.

~~~text
Reserved heap address space
+------------------------------------------------------+
|                                                      |
|  Committed region                                    |
|  +----------------------------------------------+    |
|  | Used: objects and heap data currently in use |    |
|  |----------------------------------------------|    |
|  | Free within committed region                 |    |
|  +----------------------------------------------+    |
|                                                      |
|  Reserved but not committed                          |
|                                                      |
+------------------------------------------------------+
~~~

The diagram is a conceptual model. How the JVM and operating system manage pages, backing store, heap regions, and collector-specific layouts may differ.

Three common relationships are:

- `used <= committed` — the used portion lies within the committed portion.
- `committed <= reserved` — the committed portion usually lies within the reserved address space.
- `committed <= max` — when the JVM defines a max, committed normally does not exceed that heap limit.

This is the standard way to interpret the heap in HotSpot. Some APIs or tools do not expose reserved, and the max value can be undefined.

### 1.2. Used — The Portion of Heap Currently in Use

`used` is the amount of heap memory currently reported as in use. Most of it corresponds to objects managed by the heap, though it should not be treated as an exact measurement of total business payload size.

Used can include objects that have already become garbage but have not yet been reclaimed by GC. Therefore, a single high `used` snapshot does not prove all those objects are still long-term reachable.

Example:

- The application creates many temporary objects during a request.
- Those objects are no longer used.
- GC has not run yet or has not collected the region holding them.
- Heap `used` remains high until a collection occurs.

To assess retained live data, compare used after appropriate collections, GC logs, heap dumps, and trends across multiple cycles.

### 1.3. Committed — The Portion the JVM Has Committed to Use

`committed` is the amount of memory the JVM has committed so the heap can use it. The JVM can allocate objects inside the committed portion without needing to expand the heap first.

Committed is usually larger than used because the heap needs free room to serve upcoming allocations. When heap load increases, the JVM may commit additional memory; when workload drops, some collectors/JVMs may uncommit a portion depending on policy and version.

Committed does not mean all of those bytes have become resident RAM in the process working set. How the OS provides backing, commits pages, and brings pages into RAM depends on the platform, memory mapping, page faults, and runtime policy.

### 1.4. Reserved — Virtual Address Space Reserved Up Front

`reserved` usually refers to the virtual address space that the JVM reserves up front for a memory structure. For the heap, HotSpot can reserve an address range to have space to expand the heap up to the expected limit.

Reserving virtual addresses does not mean the entire range is occupying an equivalent amount of physical RAM. Parts of a reserved region may remain uncommitted or untouched.

Reserved is a term commonly seen in internal JVM reports, NMT, or OS tools. The standard `MemoryUsage` API does not have a `reserved` field; it provides `init`, `used`, `committed`, and `max`.

### 1.5. Max — The Heap Limit the JVM Can Use

`max` is the maximum size the heap is allowed to reach according to JVM configuration/ergonomics. In HotSpot, `-Xmx` typically sets this limit.

`max` can be undefined in some memory pools/APIs; JMX represents that case with `-1`. You should not interpret `-1` as an unlimited heap.

### 1.6. Free — Free Space Inside the Committed Heap

`free` in `Runtime.freeMemory()` is an estimate of the free heap remaining within the heap currently allocated to the JVM. It can be approximated as:

\[
\text{used} \approx \text{committed} - \text{free}
\]

This is an approximate relationship from Runtime metrics. Free is not the entire remaining heap that can still grow up to `max`. Under a simplified model, the additional expandable room is roughly `max - committed` if max is defined.

Free also does not guarantee every allocation will succeed immediately. Allocation also depends on object size, reclaimability, heap structure, region limits, and other runtime conditions.

## 2. Relationships Between Quantities

### 2.1. Example Heap Metrics

Suppose a JVM reports:

| Quantity | Illustrative Value |
|---|---:|
| Reserved heap address space | 4 GiB |
| Committed heap | 2 GiB |
| Used heap | 1.2 GiB |
| Max heap | 4 GiB |

Interpretation:

- 4 GiB is the virtual heap address space reserved up front in the example.
- 2 GiB is committed and can be used by the JVM for the heap.
- 1.2 GiB is currently reported as used.
- Free space within the committed heap is approximately 0.8 GiB.
- About 2 GiB remains between committed and max that the JVM can commit further if needed and permitted by the system.

Do not add `4 + 2 + 1.2` GiB. The committed portion lies inside the reserved space; used lies inside committed. These are nested descriptive layers, not three independent regions.

### 2.2. When Used Increases While Committed Stays Constant

The heap already has enough committed space to serve new allocations. Objects created within that space increase used. If it has not hit the threshold requiring expansion, committed can stay unchanged.

~~~text
Time A: committed 2 GiB, used 0.8 GiB
Time B: committed 2 GiB, used 1.4 GiB
~~~

This is normal progression when workload grows within the already committed heap.

### 2.3. When Both Used and Committed Increase

When used approaches the usable committed portion, the JVM can expand the heap by committing additional memory, provided max has not been reached and the system allows it.

~~~text
Before: committed 2 GiB, used 1.8 GiB
After:  committed 2.5 GiB, used 2.1 GiB
~~~

Committed growth does not by itself prove a leak. The application may be handling more requests or the JVM may be adapting to allocation pressure.

### 2.4. When Used Drops While Committed Stays the Same

After GC, many unreachable objects are reclaimed. Used drops, but the JVM can retain the committed portion to serve subsequent allocations.

~~~text
Before GC: committed 2 GiB, used 1.7 GiB
After GC:  committed 2 GiB, used 0.9 GiB
~~~

This is usually normal. Do not assume the JVM must return all committed memory to the operating system after every collection.

### 2.5. When Committed Decreases

Some collectors and JVM versions can uncommit heap regions that are no longer needed according to policy. When that happens, committed can decrease while reserved address space remains unchanged.

Whether and when uncommitting occurs depends on the collector, configuration, JDK, and platform. Not all collectors shrink the heap identically or return pages to the OS as soon as used decreases.

## 3. Java APIs for Reading Heap

### 3.1. Runtime

`Runtime` provides simple methods:

- `totalMemory()`: total heap currently allocated/committed by the JVM as reported by the API.
- `freeMemory()`: estimated free portion within the allocated heap.
- `maxMemory()`: maximum heap the JVM can use.

Example:

~~~java
public final class HeapSnapshot {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long used = runtime.totalMemory() - runtime.freeMemory();
        long committed = runtime.totalMemory();
        long max = runtime.maxMemory();

        System.out.printf(
            "used=%.2f MiB, committed=%.2f MiB, max=%.2f MiB%n",
            toMiB(used),
            toMiB(committed),
            toMiB(max)
        );
    }

    private static double toMiB(long bytes) {
        return bytes / (1024.0 * 1024.0);
    }
}
~~~

`used` is computed from the difference `totalMemory() - freeMemory()`, so it is only an estimate across two reads. Values can change immediately after being retrieved.

### 3.2. MemoryMXBean and MemoryUsage

JMX provides `MemoryMXBean` to retrieve heap usage:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class JmxHeapSnapshot {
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

        double mib = bytes / (1024.0 * 1024.0);
        System.out.printf("%s=%.2f MiB%n", name, mib);
    }
}
~~~

`MemoryUsage` describes:

| Field | Meaning |
|---|---|
| `init` | Initial memory requested or used by the JVM as a starting point; may be undefined |
| `used` | Amount of memory currently used at sampling time |
| `committed` | Amount of memory committed for JVM use |
| `max` | Maximum amount; `-1` if undefined |

Values are sampled at a point in time and are not an immutable transactional snapshot. `max` does not always equal `-Xmx` in every pool or every API.

### 3.3. MemoryPoolMXBean

The heap can be divided into multiple memory pools, such as Eden, Survivor, and Old Generation in generational collectors. `MemoryPoolMXBean` lets you observe each pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class PoolUsage {
    public static void main(String[] args) {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            MemoryUsage usage = pool.getUsage();

            System.out.printf(
                "%s: used=%d, committed=%d, max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax()
            );
        }
    }
}
~~~

Pool names and pool counts depend on the collector/JDK. G1, Serial, Parallel, ZGC, and other collectors organize and expose pools differently.

Do not hard-code pool names for business logic. Inspect the pool names from the actual JVM and handle cases where `max` is undefined.

### 3.4. Heap and Non-Heap in MemoryMXBean

`MemoryMXBean.getHeapMemoryUsage()` and `getNonHeapMemoryUsage()` are two distinct groups.

Non-heap usage can include regions such as Metaspace and Compressed Class Space, along with other runtime pools reported by the JVM. Code cache is also typically observed through its corresponding memory pool.

Direct buffers, native thread stacks, and many other native allocations are not fully included in non-heap usage. Therefore, `heap + non-heap` is not total process memory.

## 4. How Does Reserved Heap Differ from RAM and OS Virtual Memory?

### 4.1. Virtual Address Space

A process has a virtual address space. The JVM can reserve one contiguous address range or multiple ranges for the heap and other runtime structures.

Reserving addresses helps the JVM manage layout and grow memory regions according to policy. It does not mean all of those addresses are mapped to physical RAM.

### 4.2. Commit and Backing

When a region is committed, the JVM/OS ensures the region has backing according to platform semantics and implementation. On some operating systems, commit relates to backing-store reservation; on other platforms, page mapping and allocation details differ.

Therefore, committed should not be interpreted as "all already in RAM". A committed page may not be resident until it is touched; the OS may page or reclaim according to policy.

### 4.3. RSS and Working Set

RSS (Resident Set Size) typically represents the amount of process pages currently resident in RAM at measurement time. On Windows, metrics like Working Set and Private Bytes have different meanings; be sure to read the exact definitions of the tool.

RSS does not equal heap used and does not necessarily equal heap committed. The process also contains:

- Java heap pages.
- Metaspace and class metadata.
- JIT code cache.
- Native thread stacks.
- Direct byte buffers and native buffers.
- JVM runtime structures.
- Native libraries and other mappings.
- Shared or file-mapped pages.

### 4.4. Container Memory

In a container, memory limits typically apply to total memory charged to the cgroup, not just the Java heap. The heap may only be part of the budget.

A process can be OOMKilled by the container even if the Java heap has not reached `-Xmx`, because native memory, direct buffers, thread stacks, or page cache fall within the container's accounting scope.

Compare heap metrics with cgroup memory usage/limits and process RSS. Do not use `-Xmx` alone to set the container limit.

### 4.5. Diagram of Memory Layers

~~~text
Container / process memory budget
+--------------------------------------------------------+
| Java heap                                              |
| +---------------------+                                |
| | Reserved address    |                                |
| | +-----------------+ |                                |
| | | Committed       | |                                |
| | | +-------------+ | |                                |
| | | | Used        | | |                                |
| | | +-------------+ | |                                |
| | +-----------------+ |                                |
| +---------------------+                                |
|                                                        |
| Metaspace / class metadata                             |
| JIT code cache                                         |
| Native thread stacks                                   |
| Direct and native buffers                              |
| JVM and native library structures                      |
| Other mapped/resident pages                            |
+--------------------------------------------------------+
~~~

The diagram illustrates conceptual relationships; not all groups have the same type of reserve/commit or are measured by the same tools.

## 5. Relationship to -Xms, -Xmx, and Ergonomics

### 5.1. -Xms — Initial Heap Size

`-Xms` sets the initial heap size. The JVM uses this value as the starting point for the heap; actual commit behavior and resizing capability also depend on the collector and implementation.

Example:

~~~bash
java -Xms512m -jar app.jar
~~~

This does not mean the process only uses 512 MiB in total. It is the initial heap configuration; native memory and other regions are accounted for separately.

### 5.2. -Xmx — Heap Maximum

`-Xmx` sets the maximum heap size:

~~~bash
java -Xmx2g -jar app.jar
~~~

The heap can start smaller and gradually grow up to max as needed. When the heap hits the limit and cannot reclaim enough space, allocation can fail and the JVM throws `OutOfMemoryError: Java heap space`.

`-Xmx` does not limit Metaspace, code cache, native stacks, direct buffers, or total process RSS.

### 5.3. When -Xms Equals -Xmx

The configuration:

~~~bash
java -Xms2g -Xmx2g -jar app.jar
~~~

sets initial and maximum heap equal. This generally reduces or eliminates the need to expand heap capacity during execution, but it does not guarantee all 2 GiB immediately become resident RAM.

If you need pages touched early to reduce page faults during the workload, HotSpot provides `-XX:+AlwaysPreTouch` on supported platforms. This flag can increase startup time and initial RAM usage; only use it when the benefit has been measured.

### 5.4. Ergonomics and Environment Limits

If `-Xmx` is not specified, HotSpot can choose a heap max based on detected resources, ergonomics, and flags such as `-XX:MaxRAMPercentage`.

In container environments, HotSpot's container memory detection support and JDK configuration affect how the JVM calculates limits. Check effective flags and startup logs; do not infer heap max from total host RAM.

### 5.5. Heap Sizing Is Not Process Sizing

A process/container budget needs to account for at least:

- Heap max and expected committed heap.
- Metaspace and class metadata.
- Code cache.
- Native thread stacks based on platform/carrier thread count and stack configuration.
- Direct buffers and native library allocations.
- GC/runtime structures.
- Headroom for the OS, agents, profilers, and workload fluctuations.

There is no fixed additive ratio that fits every application. Measure the actual process under representative load and keep headroom for peaks.

## 6. Reading Metrics from JVM Tools

### 6.1. jcmd PID GC.heap_info

The command:

~~~bash
jcmd PID GC.heap_info
~~~

provides heap information at the time of sampling. Output depends on the collector and JDK; it may display heap capacity, used, regions, or generation details.

Use this command to cross-check against JMX and GC logs. Do not assume the format or fields are identical across all versions.

### 6.2. jstat

Examples for collecting periodic GC statistics:

~~~bash
jstat -gc PID 1000 10
jstat -gcutil PID 1000 10
~~~

These are periodic sampling commands, useful for observing occupancy and collection counters. `jstat` is a sampling tool; it does not explain which objects are retaining the heap and does not replace GC logs/JFR.

### 6.3. Unified GC Logging

Logging can be enabled with:

~~~bash
-Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags
~~~

GC logs help track:

- Heap before/after collection.
- GC phases and pause durations.
- Collection causes.
- Occupancy changes across cycles.
- Concurrent phases and stop-the-world phases depending on collector.

Logs provide a time-series data source. Use them to distinguish a single high snapshot from a sustained upward trend.

### 6.4. Native Memory Tracking

If NMT is enabled at startup, you can inspect native memory:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then:

~~~bash
jcmd PID VM.native_memory summary
~~~

`detail` can be used when deeper analysis is needed, though overhead and output volume may increase.

NMT can report reserved/committed across JVM memory categories. It is useful for analyzing native memory, but it does not fully track all allocations by third-party native libraries or all OS activity. Read the notes in NMT output and cross-check with OS metrics.

NMT must be enabled at JVM startup; it cannot be retroactively enabled completely for allocations that already occurred earlier.

### 6.5. JFR

A short recording can be captured:

~~~bash
jcmd PID JFR.start name=heap-observe settings=profile duration=60s filename=heap-observe.jfr
jfr summary heap-observe.jfr
~~~

JFR can provide heap summaries, GC events, allocation events, and runtime info depending on JDK/configuration. Use recordings to correlate allocations, GC, and CPU over time.

JFR by itself does not provide the full retained object graph. When you need to determine which objects retain the heap, use a heap dump and a heap analysis tool.

### 6.6. Heap Dump

A heap dump records the object graph at the time of the dump. It can be used to find:

- Classes with many instances or large shallow sizes.
- Dominators and retained sizes.
- Paths to GC roots.
- Collections/caches retaining objects.
- Request contexts, listeners, or task results still reachable.

A heap dump does not measure reserved address space in the OS sense. It explains which objects occupy the heap and why they remain alive.

## 7. How to Read a Heap Dashboard

### 7.1. Always Inspect Used, Committed, and Max Together

A dashboard showing only heap used can mislead viewers into thinking the JVM is about to run out of RAM or is leaking. Display at least:

- Heap used.
- Heap committed.
- Heap max.
- Post-GC heap usage or an approximate live-set metric if available.
- GC pauses and collection count.
- Process RSS or working set.
- Container memory usage and limit if running in a container.

Reserved is not a metric available in every API. If a dashboard displays reserved, clearly note its source and definition.

### 7.2. Use Consistent Units and Timestamps

Do not compare used at one point in time with committed at another point in time and draw conclusions about their relationship. Metrics are often scraped at slightly skewed times; GC can happen between two samples.

Standardize MiB/GiB units, timestamps, and JVM instances. If combining multiple sources such as JMX, NMT, and OS, specify which metric comes from which source.

### 7.3. Avoid Double-Counting

Do not sum:

- Heap total and heap sub-memory pools as if they were independent.
- Used with committed.
- Reserved with committed.
- Heap committed with RSS and call the result process memory.
- JMX heap and non-heap with RSS without accounting for overlapping regions.

A good dashboard must indicate whether a metric is a total, a component, or an enclosing region.

### 7.4. Use Trends Instead of Single Snapshots

A single high `used` snapshot can reflect normal workload. Check:

- Does used rise and drop after GC, or keep rising across multiple cycles?
- Is the post-GC baseline steadily increasing?
- Does committed expand and stay constant or shrink?
- Does RSS grow alongside the heap or independently?
- Is container memory approaching the limit?
- How are allocation rate and live set changing?

## 8. Metric Analysis Examples

### 8.1. Scenario A — Used Increases, Committed Is Stable

Metrics:

| Timestamp | Used | Committed | Max |
|---|---:|---:|---:|
| T0 | 700 MiB | 2 GiB | 4 GiB |
| T1 | 1.1 GiB | 2 GiB | 4 GiB |
| T2 | 1.5 GiB | 2 GiB | 4 GiB |

Interpretation: the heap is using more of its currently committed space. There is no evidence yet that the JVM needs to expand the heap or is leaking. Check GC cycles, allocation rate, and the post-GC baseline.

### 8.2. Scenario B — Used Drops After GC, Committed Stays Constant

| Timestamp | Used | Committed | Max |
|---|---:|---:|---:|
| Before GC | 1.7 GiB | 2 GiB | 4 GiB |
| After GC | 850 MiB | 2 GiB | 4 GiB |

Interpretation: the collection reclaimed unreachable objects. The JVM keeps committed capacity to serve subsequent allocations. This is not a sign of a leak just because committed did not decrease.

### 8.3. Scenario C — Post-GC Used Gradually Increases

| Cycle | Used After GC | Committed | Max |
|---|---:|---:|---:|
| GC 1 | 600 MiB | 1 GiB | 4 GiB |
| GC 2 | 760 MiB | 1 GiB | 4 GiB |
| GC 3 | 940 MiB | 1.5 GiB | 4 GiB |
| GC 4 | 1.2 GiB | 2 GiB | 4 GiB |

Interpretation: the live set or reachable objects are trending upward. This could be a data-dependent cache growing, queue backlog, session retention, a leak, or a workload change. Take a heap dump to find dominators and paths to GC roots, and correlate with request/data volume.

### 8.4. Scenario D — Heap Is Stable but RSS Increases

Heap used and committed are nearly unchanged, yet process RSS increases. The investigation shifts to:

- Direct byte buffers.
- Native library allocations.
- Platform/carrier thread count and native stacks.
- Metaspace/code cache.
- Memory mappings and page residency.
- Agents, profilers, or JNI libraries.

NMT and OS process metrics help narrow the area. A heap dump may not reveal the cause if the memory is outside the Java heap.

### 8.5. Scenario E — Container OOM While Heap Is Still Below Max

For example, `-Xmx` is 4 GiB, yet heap used is only 2.5 GiB when the container is killed. This can still happen if the process has native memory, direct buffers, thread stacks, and other regions pushing total cgroup usage over the limit.

Cross-check current/limit container memory, RSS, NMT, direct buffer pools, and thread counts. Do not assume increasing `-Xmx` will fix the issue.

## 9. Distinguishing Heap Pressure, Memory Leak, and Allocation Churn

### 9.1. Heap Pressure

Heap pressure occurs when allocation demand is high relative to available headroom. It can cause frequent GC, longer pauses, or slower allocations.

Heap pressure can be the result of a legitimate workload and is not necessarily a leak.

### 9.2. Memory Leak

A memory leak occurs when objects are no longer needed for business logic but remain reachable because references are retained. Examples:

- Unbounded caches.
- Static collections holding requests/sessions.
- Unregistered listeners.
- Unconsumed queue backlogs.
- `ThreadLocal` retaining contexts longer than needed.
- Future/task registries not removing old results.

A key signal is a rising live set/post-GC baseline over time under an equivalent workload.

### 9.3. Allocation Churn

Allocation churn is a high rate of creating and discarding objects. Heap used may fluctuate sharply, but the post-GC baseline remains relatively stable.

Use JFR allocation profiling or a profiler to find classes/methods creating many objects. Reducing churn can improve CPU and GC overhead even when there is no leak.

### 9.4. High Committed Does Not Mean a Leak

The JVM can retain committed memory after objects are reclaimed. If used drops after GC while committed stays high, it may simply be heap capacity kept for upcoming allocations.

Check the live set, GC logs, and RSS before drawing conclusions.

## 10. Diagnostic Workflow for Abnormal Heap Metrics

### Step 1 — Identify the Metric and Source

Clarify whether the metric comes from `Runtime`, JMX `MemoryUsage`, memory pools, GC logs, NMT, or the OS. Distinguish heap vs. process/native memory.

### Step 2 — Collect at the Same Timestamp

Collect used, committed, max, RSS, container memory, GC count, and pauses within the same window. Avoid comparing unsynchronized metrics.

### Step 3 — Observe Multiple GC Cycles

Check pre-/post-collection used and the post-GC baseline. If the baseline is stable, it may be allocation churn; if it rises continuously, investigate retention.

### Step 4 — Determine Heap vs. Native

If heap committed/used is growing, analyze the heap. If the heap is stable while RSS or container usage grows, inspect native memory, direct buffers, thread stacks, and mappings.

### Step 5 — Use the Right Tool for the Question

- GC log: when did collections occur, how long were pauses, how did the heap change?
- JFR: which allocations increased, which GC events occurred, what did CPU look like?
- Heap dump: which objects retain the heap and what are the GC root paths?
- NMT: which native memory category grew in reserved/committed?
- OS/container metrics: how much is resident/charged to the process or cgroup?

### Step 6 — Check Headroom

Compare committed against max, heap used against committed, and process/container memory against limits. Leave space for peak allocations and native memory.

### Step 7 — Change One Factor and Re-Measure

You can reduce retention, bound queues/caches, address allocation churn, adjust `-Xms`/`-Xmx`, or fix native buffer lifecycles. Re-measure under the same workload and the same metrics.

## 11. Setting Up Monitoring and Alerting

### 11.1. Track Multiple Indicators

An operational dashboard should include:

| Group | Metric | Question |
|---|---|---|
| Heap | Used | How much data is currently reported as used in the heap? |
| Heap | Committed | How much capacity has the JVM committed? |
| Heap | Max | What is the heap limit? |
| GC | Pause count/duration | Is GC frequent or are pauses long? |
| GC | Post-GC used | Is the live set growing over time? |
| Process | RSS/Working Set | How much is the process holding resident? |
| Native | NMT reserved/committed | Which native category is growing? |
| Container | Memory current/limit | How much budget remains before hitting the cgroup limit? |

### 11.2. Alert on Trends and Headroom

Do not use a single heap used percentage threshold for every application. Alerts should consider:

- Used staying close to committed for a sustained period.
- Committed approaching max.
- Post-GC baseline rising steadily.
- Repeated Full GCs or allocation failures.
- RSS/container usage approaching the limit.
- GC pause p99 or total pause exceeding service targets.

Specific thresholds must be based on workload, collector, heap sizing, SLAs, and native memory baseline.

### 11.3. Separate Heap Alerts and Container Alerts

The heap may still have headroom while the container is near its limit. Conversely, heap used may be high while the container still has plenty of room due to a large limit. Create separate alerts for heap pressure and process/container memory pressure.

## 12. Common Errors and Scenarios

### 12.1. OutOfMemoryError: Java heap space

This indicates the JVM could not allocate an object on the Java heap after required reclamation attempts. Causes can be heap max too low for the live set, an allocation burst, a leak, or oversized objects.

Collect GC logs and a heap dump, and inspect post-GC used, dominators, and paths to GC roots.

### 12.2. OutOfMemoryError: GC overhead limit exceeded

The JVM may throw this error when it spends too much time in GC while reclaiming very little memory under runtime conditions. It typically suggests severe heap pressure or an overly large live set, though actual logs and configuration must be checked.

### 12.3. OutOfMemoryError: Direct buffer memory

This error relates to direct buffer/native memory limits, not necessarily that the Java heap is full. Check direct buffer pools, buffer lifecycles, NMT, and container memory.

### 12.4. OutOfMemoryError: Metaspace

This error relates to Metaspace/class metadata. Check class loading/unloading, classloader retention, and Metaspace configuration. Increasing `-Xmx` does not directly increase the Metaspace limit.

### 12.5. Container OOMKilled

A container can be killed by the OS when cgroup memory exceeds its limit before the JVM has a chance to throw a Java `OutOfMemoryError`. Use container events/metrics, process RSS, NMT, and heap metrics to identify which memory category grew.

## 13. Checklist for Reading Heap Metrics

When you see an unusual heap number, check:

- [ ] Is the metric used, committed, reserved, max, or RSS?
- [ ] Is the source JMX, Runtime, GC log, NMT, or OS?
- [ ] Do the values share the same timestamp and units?
- [ ] Does used lie within committed?
- [ ] Is committed approaching max?
- [ ] Is reserved the enclosing address space around committed?
- [ ] Is post-GC used stable or rising across multiple cycles?
- [ ] Is the heap stable while RSS/container memory is growing?
- [ ] Have direct buffers, metaspace, code cache, and thread stacks been accounted for?
- [ ] Are heap totals being double-counted with memory pools or reserved with committed?
- [ ] Has object retention been identified via heap dump when needed?
- [ ] Has native memory been cross-checked using NMT and OS metrics?

## 14. Misconceptions to Avoid

1. **Assuming used, committed, and reserved are three independent regions to add together.** They are nested states/scopes.
2. **Assuming committed is resident RAM.** Committed and RSS have different definitions.
3. **Assuming reserved address space occupies an equivalent amount of RAM.** Reserving virtual addresses does not mean the entire region is resident.
4. **Assuming used only includes reachable objects.** Uncollected garbage can still be included in used.
5. **Assuming committed must drop immediately after GC.** The JVM may retain capacity for subsequent allocations.
6. **Assuming reserved is always visible via JMX.** Standard `MemoryUsage` has no reserved field.
7. **Assuming max is always a finite number.** Some memory pools/APIs can report `-1` when undefined.
8. **Assuming `Runtime.totalMemory` is total process RAM.** It describes allocated/committed heap, excluding all native memory.
9. **Assuming `Runtime.freeMemory` is total expandable heap.** It is only the free portion within allocated heap; room to expand up to max is separate.
10. **Assuming `-Xmx` limits total process memory.** It limits the Java heap, not all native allocations.
11. **Assuming low heap used means the container cannot OOM.** Native memory and other regions can push the cgroup over its limit.
12. **Assuming high heap committed proves a memory leak.** You need to inspect post-GC live set and object retention.
13. **Assuming RSS equals heap committed.** RSS includes resident pages from many regions and can differ significantly.
14. **Assuming JMX non-heap includes all native memory.** Direct buffers and native allocations are not fully included in non-heap usage.
15. **Assuming NMT tracks every native allocation.** NMT has scope and implementation limits.
16. **Assuming one snapshot is enough to conclude a leak.** Multi-cycle trends and a heap dump are needed when warranted.
17. **Assuming you should sum heap total with sub-pools.** You may be double-counting the same memory region.
18. **Assuming increasing `-Xmx` always solves OOM.** The root cause may lie in native memory, container limits, or retention.
19. **Assuming `-Xms` equal to `-Xmx` guarantees all pages stay in RAM.** Distinguish heap capacity from residency and page touching.
20. **Assuming all collectors share the same uncommit policy.** Heap shrinking behavior depends on the collector, JDK, and platform.

## Conclusion

Used, committed, and reserved describe different layers of heap memory. Used is the portion currently reported as in use; committed is the capacity the JVM has committed for use; reserved is usually the virtual address space set aside up front. Committed typically contains used, and reserved typically encloses committed. Do not add these values as independent regions.

`Runtime` and JMX `MemoryUsage` help read used, committed, and max; reserved generally requires other reporting sources such as NMT or platform tools. RSS, working set, and container memory measure a process/OS scope distinct from the heap. `-Xmx` limits the heap, not total process memory.

When diagnosing, examine pre-/post-GC used, committed, max, RSS, and container limits within the same time window. Gradually rising post-GC used suggests live set or retention growth; dropping used while committed remains constant can be normal behavior; a stable heap with rising RSS directs the investigation toward native memory. Combine GC logs, JFR, heap dumps, NMT, and OS metrics to pinpoint which region is actually growing before changing heap sizing.
