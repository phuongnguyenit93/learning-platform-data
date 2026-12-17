# Heap capacity, heap used, committed memory, and live set

When observing JVM memory, four numbers often appear together: heap capacity, heap used, committed memory, and live set. They describe different aspects of the heap. If treated as a single metric, operations teams may wrongly conclude that an application has a memory leak simply because heap used increases, or assume the application still has plenty of memory available while the live set is already approaching the heap limit.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, understanding these metrics helps control heap and off-heap memory, object lifecycles, garbage collection (GC) pressure, container limits, and OutOfMemoryError conditions. The goal is to know how much heap the JVM is currently using, how much it has committed, how far it can still expand, and how the amount of data actually retained after GC is changing.

## 1. Four concepts describing four different perspectives

A basic reading is:

- **Heap used:** the amount of heap currently in use at the sampling moment. This value may include objects that are no longer referenced but have not yet been reclaimed by GC.
- **Committed memory:** the amount of heap the JVM has committed and can use immediately according to the JVM's memory management.
- **Heap max/capacity:** the maximum heap limit that the JVM can use if this value is defined.
- **Live set:** the amount of live object data, meaning objects that are still reachable after GC reclaims unreferenced objects. In operations, the post-GC heap level is commonly used as an approximate proxy.

The three values from `MemoryUsage` have the usual relationship:

```
used <= committed <= max
```

The relationship with `max` is only meaningful when the JVM reports a valid max value. According to the `MemoryUsage` API, `max = -1` means the limit is undefined. `-1` should not be interpreted as an unlimited heap.

| Metric | Question answered | Changes over time? |
|---|---|---|
| Heap used | How much heap is currently occupied? | Yes; changes with allocation and GC |
| Committed | How much heap has the JVM committed for use? | Can increase or decrease depending on collector and configuration |
| Max | Up to how much can the heap grow? | Usually stable per configuration/runtime, but the actual reported value should be read |
| Live set | After reclaiming garbage, how many objects remain retained? | Yes; depends on live data, caches, sessions, and application state |

Example at a point in time:

- Heap used: 5.2 GiB.
- Committed: 8 GiB.
- Max: 10 GiB.
- Post-GC heap level from the most recent GC: 3.1 GiB.

This can be interpreted as: the JVM is using 5.2 GiB at the time of capture; part of that may be unreclaimed garbage. The JVM has committed 8 GiB and can expand further within the 10 GiB maximum limit. After the most recent GC, about 3.1 GiB remains retained by live objects. The 3.1 GiB figure is an approximate live set indicator, not an exact measurement for every collector.

## 2. Heap capacity is not always a single number

In documentation and dashboards, the term *heap capacity* is sometimes used to mean max heap, and sometimes committed heap. The specific metric must be identified before making comparisons.

### Initial heap: -Xms

`-Xms` sets the initial heap size requested by the JVM at startup. It affects the initial committed heap level and how the JVM expands the heap during execution.

Example:

```bash
java -Xms2g -Xmx8g -jar app.jar
```

The JVM starts with an initial heap of 2 GiB and can expand up to the 8 GiB limit, according to the collector and runtime management.

### Maximum heap: -Xmx

`-Xmx` sets the maximum heap limit of the JVM. This is the ceiling for the Java heap, not the total memory limit of the process or container.

If the live set and allocation demand cause the heap to need to exceed this limit without enough objects being reclaimable, the application may encounter `OutOfMemoryError: Java heap space`.

### Committed heap

Committed is the portion of the heap the JVM has committed so it can be used. It can be lower than max if the JVM has not yet needed to expand to the limit, or change when the collector adjusts committed heap regions.

Committed is not synonymous with the amount of physical RAM guaranteed to be resident in memory. Reserving, committing, and residency of memory regions are different concepts at the JVM and operating system levels. Therefore, committed heap should not be taken as the process RSS measurement.

### Reading configuration alongside runtime metrics

The `-Xms` and `-Xmx` configuration indicates the initial intent; runtime metrics show what the JVM is actually reporting. Container limits, JVM version, collector, and other options can affect the effective configuration.

Read runtime values rather than relying solely on configuration files or deployment manifests. In particular, when an application runs in a container, verify whether the JVM is aware of the container's CPU and memory limits.

## 3. Heap used can contain unreclaimed garbage

An object becomes garbage when there is no longer a strong reference path from GC roots, but it is not necessarily reclaimed the instant it stops being used.

Example:

1. A request creates many intermediate objects to parse JSON.
2. The request completes and the intermediate objects are no longer referenced.
3. The JVM has not yet run GC to reclaim them.
4. Heap used still reflects the allocated space until GC processes it.

Therefore, an increase in heap used over a period of time does not automatically prove a memory leak. It may reflect normal allocation between two GC cycles.

Conversely, heap used dropping after GC does not prove the application has no issues. If a cache retains data without bounds, the post-GC live set can still grow across cycles. A leak usually manifests as an upward trend in live objects or retained heap over time, rather than just a single high heap used reading.

When analyzing, observe all of the following:

- Heap used before GC.
- Heap used after GC or occupancy after a collection cycle.
- Allocation rate.
- Reclamation rate and GC time.
- Live set trend across multiple cycles.
- Size and age of retained object groups.

## 4. What is the live set and why observe it?

The live set is the set of objects still reachable from GC roots after garbage has been reclaimed. It can include:

- Singletons and objects held in static fields.
- Shared caches, maps, and collections.
- Active sessions, in-flight requests, and retained user data.
- Queues holding tasks waiting to be processed.
- Objects held by listeners, callbacks, or thread-locals.
- Framework buffers and data structures.
- Objects currently being processed or referenced by running threads.

Live set is not synonymous with useful business data. An object may still be reachable while no longer needed. For example, a cache without eviction retains old data indefinitely; from the GC's perspective, those objects remain alive and belong to the live set even though business logic no longer uses them.

### Estimating the live set from post-GC metrics

In many systems, the heap used level immediately after an appropriate GC cycle is a useful operational indicator for the live set. However, its limitations must be understood:

- Collectors may run concurrently, incrementally, or generationally; not every cycle produces a measurement point equivalent to a full collection.
- Metrics may be sampled mid-cycle or before GC completes.
- The heap may have empty regions, committed regions, or collector-specific region structures.
- Some collectors may retain memory regions or delay returning memory to the operating system.

Therefore, compare equivalent post-GC points for the same collector and the same GC event type. Do not force a full GC just to obtain a live set number in production.

### Live set and retained heap

The live set answers the total amount of objects that remain reachable. The retained heap of an object or group of objects answers how much memory could be freed if the references holding them were removed.

For example, a cache map may occupy only 300 MiB directly while holding references to thousands of other objects with a total retained heap of 2 GiB. Heap dumps and dominator tree analysis help find the reference paths holding large objects.

## 5. Reading heap ratios properly

Several ratios are commonly used:

**Usage relative to committed**

```
used / committed
```

This ratio indicates how much of the committed heap is currently in use. If it is close to 100%, the JVM has little free space within the committed portion at the time of sampling. The JVM can expand committed if there is headroom up to max and the collector allows it.

**Usage relative to max**

```
used / max
```

This ratio indicates current usage relative to the heap ceiling. When max is valid, this provides one view of remaining maximum headroom. It does not tell you whether the JVM can immediately allocate the entire difference without GC or changing committed.

**Live set relative to max**

```
post-GC used / max
```

This ratio helps evaluate the amount of live data relative to the heap ceiling. If post-GC occupancy is already high and continues to rise, expansion headroom diminishes.

Example with a 10 GiB max:

- Pre-GC used: 7 GiB, equivalent to 70% of max.
- Post-GC used: 3 GiB, equivalent to 30% of max.
- Committed: 8 GiB, so committed headroom at that time is about 1 GiB.
- Max headroom relative to used is about 3 GiB.

If a dashboard only displays used/max, the operations team might see 70% and think the application is nearly full. If it only displays post-GC, they might miss temporary allocation spikes. Both should be observed alongside GC timing.

Do not set a single alert threshold for every application. Thresholds need to consider the collector, GC latency, allocation rate, heap expansion time, container memory limit, and service SLOs.

## 6. Allocation rate and live set are two different signals

Allocation rate is the rate at which new objects are created, usually measured in bytes/second or MiB/second. Live set is the amount of objects still retained. An application can have a high allocation rate while maintaining a stable live set if objects are short-lived and regularly reclaimed by GC.

Example:

- An API creates 1 GiB of temporary objects per minute, most of which are reclaimed after the request.
- Heap used rises during batch processing, then drops after GC.
- Post-GC occupancy stays around 2 GiB for hours.

This can be a high-allocation workload without an upward retention trend. Investigation is needed when the allocation rate causes overly frequent GC, pauses, or high CPU overhead; a memory leak cannot be concluded from allocation rate alone.

Conversely, a moderate allocation rate with a steadily rising live set can be caused by caches, collections, listeners, or queues holding references. In that case, reducing temporary allocations may not resolve the root cause.

Metrics that should be paired together:

| Metric | Meaning | Used to detect |
|---|---|---|
| Allocation rate | Rate of object creation | Allocation and GC pressure |
| Heap used | Occupancy at sampling time | Current utilization |
| Post-GC occupancy | Occupancy after an equivalent GC event | Trend of retained data |
| GC frequency | Frequency of GC runs | Overly frequent collections |
| GC pause/time | Pause duration or CPU time spent on GC | Impact on latency and CPU |
| Promotion rate | Rate at which objects move to longer-lived regions | Long-lived objects or generational lifecycle |
| Old-generation occupancy | Utilization of the region holding long-lived objects | Pressure on the old-generation heap |

Specific metric names and calculation methods vary by collector and JVM version. Read the metric descriptions for the runtime in use before comparing across environments.

## 7. Young generation, old generation, and object lifecycle

Many collectors divide the heap into regions or generations to optimize object reclamation. In a typical generational model:

- New objects are usually allocated in the young generation.
- Objects that survive multiple collection cycles may be promoted to the old generation.
- Long-lived objects such as caches, sessions, or shared structures often account for a significant share of the long-lived region.

Not every collector represents the heap the same way. G1 uses regions and can have humongous objects; ZGC and Shenandoah have different organizations and metrics. Therefore, young/old is a useful model for understanding lifecycles, but one should not assume every collector has the exact same layout.

### Temporary allocations

Temporary objects are created and unreferenced quickly. They can cause heap used to spike between GC runs without necessarily increasing the live set.

### Promoted objects

Objects surviving multiple collections can move into the region managing long-lived objects. If the promotion rate rises, check object retention durations, caches, queues, sessions, and whether the workload is creating more long-lived objects.

### Humongous or large objects

With collectors that have special regions for large objects, certain large allocations can put pressure on heap regions and cause fragmentation or difficulty placing suitable regions. If the system handles large payloads or arrays, check collector-specific metrics and inspect object sizes.

## 8. Reading heap metrics from the Java Management API

Heap usage can be read via `MemoryMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

static void printHeapUsage() {
    MemoryUsage heap = ManagementFactory
            .getMemoryMXBean()
            .getHeapMemoryUsage();

    long used = heap.getUsed();
    long committed = heap.getCommitted();
    long max = heap.getMax();

    System.out.printf(
            "heap used=%.1f MiB, committed=%.1f MiB, max=%s%n",
            toMiB(used),
            toMiB(committed),
            max < 0 ? "undefined" : String.format("%.1f MiB", toMiB(max))
    );
}

static double toMiB(long bytes) {
    return bytes / (1024.0 * 1024.0);
}
```

These values are snapshots at the time of invocation. They are not post-GC live set measurements. To track trends, sample periodically and correlate with GC events or post-GC metrics provided by the collector.

Individual memory pools can also be inspected:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;

static void printHeapPools() {
    for (MemoryPoolMXBean pool :
            ManagementFactory.getMemoryPoolMXBeans()) {
        if (!pool.getType().equals(MemoryType.HEAP)) {
            continue;
        }

        MemoryUsage usage = pool.getUsage();
        if (usage == null) {
            continue;
        }

        System.out.printf(
                "%s: used=%d, committed=%d, max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax()
        );
    }
}
```

Pool names and pool counts depend on the collector and JVM version. Avoid hardcoding names such as `PS Eden Space` or `G1 Old Gen` if the application may run with different collectors.

To gather more useful metrics, combine:

- `MemoryMXBean` and `MemoryPoolMXBean` for heap/pool usage.
- GarbageCollectorMXBean for tracking overall GC counts and times.
- GC logs for pre/post-GC occupancy and collector behavior.
- Java Flight Recorder (JFR) for analyzing allocations, objects, GC, and threads.
- Heap dumps when needing to find retained objects and reference paths.

Collecting a heap dump or class histogram can add overhead, consume disk space, and affect the process. Choose appropriate timing, storage limits, and data protection measures for heap dumps based on the environment.

## 9. Observing GC without distorting metrics

GC logs help link heap used points to collection events. On modern Java supporting unified logging, GC logging can be enabled with a configuration similar to:

```bash
-Xlog:gc*,gc+heap=info
```

Syntax and detail levels should be checked against the JVM version. Overly verbose logs can generate large log volumes; configure log rotation and retention.

When reading GC logs, look for:

- Heap occupancy before and after GC events.
- GC event type and affected heap regions.
- Pause duration and concurrent cycle duration if applicable to the collector.
- Allocation failures or humongous allocations if present.
- Promotions and old-generation occupancy.
- Full GC events and their trigger causes.

Do not call `System.gc()` in the application to create periodic live set measurement points. The JVM may ignore the request or execute a GC cycle causing a large pause, altering the very behavior being observed. Rely on logs, JFR, and collector metrics.

## 10. Distinguishing heap pressure, leaks, and insufficient capacity

These three issues can produce similar heap used charts over a short window, but their causes and remedies differ.

| Condition | Common signs | Investigation direction |
|---|---|---|
| Allocation pressure | Used rises between GCs then drops; high allocation rate; post-GC relatively stable | Optimize allocations, reduce temporary objects, review GC cost |
| Rising live set / retention leak | Post-GC occupancy climbs steadily over cycles; reachable objects increase | Heap dump, dominator tree, caches, queues, listeners, ThreadLocal |
| Insufficient heap capacity | Live set is stable but close to max; normal workload still causes frequent GC or OOM | Verify sizing, required retained data, container limits, and heap config |
| Valid spike | Used climbs rapidly with concurrency then drops after load subsides/GC | Check peak concurrency, buffer/request sizes, and headroom |
| Native/off-heap pressure | Heap is stable while process/container memory grows | Direct buffers, metaspace, thread stacks, JNI, code cache, and native memory |

### Example 1: Used rises while live set is stable

A batch processes many records and creates intermediate objects. Heap used climbs from 2 GiB to 6 GiB. After GC, occupancy returns to around 2.2 GiB and remains stable across runs.

This may be an allocation burst. Check whether GC CPU and pauses affect SLOs; do not conclude a leak solely from a high used peak.

### Example 2: Post-GC occupancy rises steadily

After each GC cycle, heap occupancy is 2.0 GiB, 2.4 GiB, 2.9 GiB, and 3.5 GiB respectively under similar load. If this trend continues, search for retained objects. Common sources include caches lacking eviction, maps storing per-request data, unregistered listeners, queue backlogs, and ThreadLocals holding references.

### Example 3: Live set is stable but close to max

Post-GC occupancy stabilizes at 7.5 GiB while max heap is 8 GiB. The system has little room for allocation bursts and workload fluctuations. If GC must run continuously to maintain the heap, review capacity, data structures, and load handling. Increasing Xmx is only justified if the container has enough memory for non-heap/native needs and there is evidence that the live set represents required data.

### Example 4: Heap does not grow but container hits OOM

Heap used remains around 3 GiB, while container memory climbs close to the limit. This suggests pressure lies outside the heap or in total process memory. Inspect direct memory, metaspace, thread stacks, native libraries, memory-mapped files, and other memory areas. Heap max does not represent total container memory.

## 11. Heap sizing must fit within the container budget

Container memory limits apply to total process/container memory per runtime mechanisms, not just the Java heap. The total budget may include:

- Java heap.
- Metaspace and class metadata.
- Code cache.
- Platform thread stacks.
- Direct/off-heap buffers.
- Native memory of the JVM, GC, and JNI libraries.
- Memory-mapped files and other memory regions.
- Auxiliary components in the same container, if any.

Therefore, do not set `-Xmx` to the entire container memory limit. Leave room for non-heap, native, thread stacks, load fluctuations, and auxiliary processes. The reserve ratio depends on workload, collector, thread count, native libraries, and deployment configuration; measure rather than using a fixed ratio for every service.

One budgeting approach:

1. Measure RSS/container memory in steady-state and at peak.
2. Measure committed, max, and post-GC heap occupancy.
3. Measure metaspace, direct memory, thread count, and native memory when supported by tools.
4. Calculate headroom to the container limit at peak.
5. Run spike and soak tests to check if total memory stabilizes.
6. Adjust Xmx and concurrency based on both heap and container memory.

If Xmx is increased, the application might delay heap OOM while reducing headroom for native memory. When a container hits its memory limit, the OS or orchestrator may terminate the process before the JVM throws `OutOfMemoryError: Java heap space`.

## 12. Choosing alerts based on trends and SLOs

A good alert should combine ratios, trends, and user impact. Alerting solely when heap used crosses a static threshold can cause noise because used fluctuates with GC cycles.

Signals to combine:

- Heap used/max and committed/max.
- Post-GC occupancy or old-gen occupancy after equivalent GCs.
- Live set growth rate over a time window.
- Allocation rate and GC overhead.
- Full GC counts, long pauses, or allocation failures.
- Container memory/RSS relative to limit.
- OutOfMemoryError and allocation errors.
- Request latency, throughput, and error rate.

For example, an investigation alert could fire when post-GC occupancy rises continuously over multiple cycles while approaching max, or when GC overhead increases while p99 latency breaches the SLO. Specific thresholds must be calibrated using real data.

For systems with seasonal loads or batch jobs, compare the same time windows, workload types, and warm-up phases. A rising live set during an active batch may be valid; what needs verification is whether it drops or stabilizes after the batch finishes.

## 13. Diagnostic workflow when heap rises

When dashboards report rising heap, follow this sequence:

1. **Verify the metric:** is the dashboard showing used, committed, max, or post-GC occupancy? Check units and pool scope.
2. **Correlate timing:** check whether heap rises before, during, or after GC; compare against traffic, batch jobs, and deployments.
3. **Measure allocation:** determine whether the allocation rate increased due to workload or a new code path.
4. **Read GC logs:** inspect post-GC occupancy, GC frequency, pauses, promotions, and collector events.
5. **Inspect the live set:** if post-GC rises continuously, use JFR or a heap dump to find object types and the reference paths retaining them.
6. **Inspect the container:** if heap is stable while total memory grows, investigate off-heap/native memory.
7. **Correlate with SLOs:** check whether latency, throughput, errors, and GC CPU are degrading.
8. **Run controlled experiments:** change one factor such as cache bounds, queue capacity, batch size, or Xmx, then re-measure under the same workload.

Avoid changing Xmx, collector, concurrency, and cache size simultaneously because it becomes hard to tell what caused the chart to change. Record the configuration, workload, and experiment timing for comparison.

## 14. Review and operations checklist

- [ ] Dashboards clearly distinguish heap used, committed, and max.
- [ ] Undefined max metrics are handled properly; -1 is not interpreted as unlimited.
- [ ] Post-GC metrics or collector-appropriate live set indicators are available.
- [ ] Allocation rate is tracked alongside post-GC occupancy.
- [ ] Allocation pressure is distinguished from growing retained objects.
- [ ] GC logs/JFR are read when explaining heap trends.
- [ ] `System.gc()` is not used as a periodic way to measure the live set.
- [ ] Xmx fits within the container's total memory budget.
- [ ] Off-heap/native, metaspace, and thread stack metrics exist when diagnosing process memory.
- [ ] Alerts combine heap trends, GC overhead, container memory, and SLOs.
- [ ] Heap dumps and class histograms are collected in a controlled manner.
- [ ] Steady-state, spike, and soak tests verify headroom.

Heap used shows utilization at a point in time; committed shows how much heap the JVM has committed; max shows the heap ceiling; live set shows how much data remains retained after collection. When read alongside allocation rate, GC, and container memory, operations teams can distinguish normal allocation spikes, growing retention, insufficient heap capacity, and off-heap memory pressure. This forms the basis for setting Xmx, load limits, and alerts aligned with the application's actual lifecycle.
