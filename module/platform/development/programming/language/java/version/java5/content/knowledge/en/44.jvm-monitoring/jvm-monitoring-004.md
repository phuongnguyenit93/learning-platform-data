# MemoryPoolMXBean and Memory Pools

`MemoryPoolMXBean` is a JVM management API that allows observing each memory pool: a heap or non-heap region managed by the JVM. It provides current usage, peak usage, usage after the most recent garbage collection, and alert thresholds if supported by the pool. When reading metrics, distinguish memory pools from the internal heap layout of individual garbage collectors, and keep in mind that direct buffers and many native memory regions do not necessarily appear as a `MemoryPoolMXBean` pool.

In modern Java, `MemoryPoolMXBean` remains the standard API in `java.lang.management`, introduced in Java 5. It is useful for JMX monitoring, dashboards, memory pressure alerts, and investigating memory growth trends. Pool names, pool counts, and region divisions depend on the JVM, garbage collector, and runtime configuration; applications should discover pools at runtime instead of assuming a fixed list.

This lesson belongs to the **JVM Monitoring** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations that remain practical today, such as collections, concurrency, JMX, and JVM management APIs. The content focuses on properly understanding heap/non-heap pools, interpreting `MemoryUsage`, configuring thresholds, observing regions outside the heap, and avoiding wrong conclusions when diagnosing memory pressure.

## 1. The JVM Memory Picture

The JVM uses multiple types of memory to execute a program. At the monitoring level, you can start with two broad groups:

| Group | Role | Examples |
| --- | --- | --- |
| Heap | Stores objects and arrays allocated by the application | Eden, Survivor, Old Generation, or a combined heap pool |
| Non-heap | Stores class metadata, compiled machine code, and internal JVM data | Metaspace, Compressed Class Space, Code Cache |

Heap and non-heap are the categorization used in the memory management API. Do not assume that all process memory is represented by these two groups. Thread stacks, native allocations, direct buffers, native libraries, and some runtime areas may fall outside the heap/non-heap metrics provided by `MemoryMXBean`.

## 2. What Is a Memory Pool?

A memory pool is a memory region managed by the JVM and exposed through the management API. A pool may be managed by one or more memory managers. A garbage collector is typically a memory manager and may manage multiple pools.

For example, a JVM using a generational garbage collector may expose pools corresponding to the region for newly allocated objects, the region for objects surviving several GC cycles, and the region for long-lived objects. Another JVM may expose one large heap pool or pools with different names.

A memory pool is an observation unit of the management API. It is not a Java object, not a fixed partition that an application can allocate from directly, and does not necessarily map one-to-one to the collector's internal region concepts.

## 3. MemoryPoolMXBean and Related APIs

`ManagementFactory.getMemoryPoolMXBeans()` returns the list of `MemoryPoolMXBean` instances currently provided by the JVM:

```java
List<MemoryPoolMXBean> pools =
    ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    System.out.println(pool.getName());
    System.out.println(pool.getType());
}
```

Related management APIs:

| API | Role |
| --- | --- |
| `MemoryPoolMXBean` | Metrics and thresholds for each memory pool |
| `MemoryMXBean` | Heap/non-heap overview and memory threshold notifications |
| `MemoryManagerMXBean` | Relationship between memory managers and managed pools |
| `GarbageCollectorMXBean` | Collection count/time information and pools managed by the collector |
| `BufferPoolMXBean` | Metrics for buffer pools such as direct and mapped buffers |

These interfaces are all standard management APIs. Use them instead of depending on internal class names of a specific JVM.

`MemoryPoolMXBean`, `MemoryUsage`, `MemoryMXBean`, and GC management MXBeans belong to the JMX/management platform introduced in Java 5. `BufferPoolMXBean` is a standard API added in Java 7. Metaspace is HotSpot's class metadata management region since Java 8; NMT tools are described separately because they are HotSpot-specific.

## 4. Heap Pools and Non-Heap Pools

`MemoryPoolMXBean.getType()` returns `MemoryType.HEAP` or `MemoryType.NON_HEAP`.

- **HEAP**: a pool belonging to the heap, where objects and arrays are allocated.
- **NON_HEAP**: a pool belonging to the non-heap group, typically including class metadata and code cache.

Examples of pool names you may encounter on some HotSpot builds:

| Common name | Common group | Meaning |
| --- | --- | --- |
| `G1 Eden Space` | HEAP | Region for new objects in G1 |
| `G1 Survivor Space` | HEAP | Region for objects surviving collection |
| `G1 Old Gen` | HEAP | Pool for objects belonging to the old region |
| `Metaspace` | NON_HEAP | Class metadata |
| `Compressed Class Space` | NON_HEAP | Class pointer metadata when compressed class pointers are enabled |
| `CodeHeap 'profiled nmethods'` | NON_HEAP | A portion of the code cache |

These are only implementation-specific examples. Names, counts, and pool divisions can differ across HotSpot, OpenJ9, collectors, and JDK versions. Do not hardcode `G1 Eden Space` or `Metaspace` as a mandatory Java contract.

## 5. A Memory Pool Is Not Synonymous with a Heap Region

A garbage collector may divide the heap into internal regions and then classify or reuse them by state. `MemoryPoolMXBean` exposes pools in the way the JVM chooses for observation. For example with G1, the Eden, Survivor, and Old pools reflect region groups by role, while physical regions can change roles across cycles.

Other collectors organize memory differently. ZGC and Shenandoah have heap management mechanisms different from traditional generational collectors; do not infer internal structure solely from the number of exposed pools.

When a dashboard displays a pool named Eden, treat it as a JVM management view, not a guarantee that the physical region has a fixed address and capacity throughout the process lifetime.

## 6. What Fields Does MemoryUsage Have?

`getUsage()`, `getPeakUsage()`, and `getCollectionUsage()` return `MemoryUsage`, or `null` if the metric is undefined. `MemoryUsage` has four fields:

| Field | Meaning |
| --- | --- |
| `init` | Initial memory requested by the JVM when initializing the pool; may be `-1` if undefined |
| `used` | Estimated amount of memory currently in use at sampling time |
| `committed` | Amount of memory the JVM commits for use by the pool |
| `max` | Maximum limit of the pool if determinable; may be `-1` if undefined |

Values are measured in bytes. `used`, `committed`, and `max` are not always fixed numbers; they can change as the JVM allocates, reclaims, or expands memory regions.

## 7. Distinguishing used, committed, and max

Three metrics that are frequently misread:

- `used`: current usage in the present snapshot. For heap, this value can be high before GC and drop after GC.
- `committed`: amount of memory the JVM has committed for the pool and can use. It is not synonymous with the amount of physical RAM resident in the process.
- `max`: maximum limit the JVM can use for the pool if a limit is defined. A value of `-1` means undefined, not zero.

For example, `used = 600 MiB`, `committed = 1 GiB`, `max = 2 GiB` indicates the pool is using around 600 MiB out of 1 GiB committed and the reported limit is 2 GiB. It does not prove that the process is occupying exactly 1 GiB of physical RAM.

Do not calculate the `used / max` ratio if `max < 0` or `max == 0`. For pools without a defined max, monitor `used`, `committed`, growth trends, and other signals.

## 8. Reading Current Usage, Peak, and Collection Usage

Three main perspectives:

| Method | Meaning | Usage |
| --- | --- | --- |
| `getUsage()` | Estimated current usage | Dashboards and immediate alerts |
| `getPeakUsage()` | Highest level since JVM start or most recent peak reset | Observing load peaks |
| `getCollectionUsage()` | Pool usage after the most recent collection if supported by the JVM | Tracking memory remaining after GC |

`getCollectionUsage()` may return `null` if the pool does not provide post-collection metrics. It does not mean the pool is using zero bytes. For pools not managed by a garbage collector or when the collector does not provide the corresponding metric, there is no collection usage to report.

## 9. Example of Listing Memory Pools

The following example uses only standard management APIs and basic Java syntax:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.Arrays;
import java.util.List;

public final class MemoryPoolReport {
    public static void main(String[] args) {
        List<MemoryPoolMXBean> pools =
            ManagementFactory.getMemoryPoolMXBeans();

        for (MemoryPoolMXBean pool : pools) {
            System.out.println("Pool: " + pool.getName());
            System.out.println("Type: " + pool.getType());
            System.out.println("Valid: " + pool.isValid());
            System.out.println("Managers: "
                + Arrays.toString(pool.getMemoryManagerNames()));

            printUsage("Current", pool.getUsage());
            printUsage("Peak", pool.getPeakUsage());
            printUsage("After collection", pool.getCollectionUsage());
            System.out.println();
        }
    }

    private static void printUsage(String label, MemoryUsage usage) {
        if (usage == null) {
            System.out.println(label + ": unavailable");
            return;
        }

        System.out.println(label
            + ": init=" + usage.getInit()
            + ", used=" + usage.getUsed()
            + ", committed=" + usage.getCommitted()
            + ", max=" + usage.getMax());
    }
}
```

The code makes no assumption that any specific pool must exist. It also handles the case where `MemoryUsage` is `null` and prints byte values to avoid precision loss during conversion.

For an overview perspective, `MemoryMXBean` provides heap usage and non-heap usage:

```java
MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
printUsage("Heap total", memory.getHeapMemoryUsage());
printUsage("Non-heap total", memory.getNonHeapMemoryUsage());
```

These two metrics are suitable for an overview dashboard; `MemoryPoolMXBean` provides the breakdown by pool. Sampling individual pools and total heap/non-heap is not an atomic snapshot, so you should not require the sum of pools to match the aggregate figures strictly at every moment.

## 10. Peak Usage and resetPeakUsage()

`getPeakUsage()` returns the highest usage since the pool was created or since the most recent `resetPeakUsage()` call:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage peak = pool.getPeakUsage();
    if (peak != null) {
        System.out.println(pool.getName()
            + " peak used=" + peak.getUsed());
    }
}
```

`resetPeakUsage()` is useful when you want to measure the peak within a new observation window. However, resetting is a shared operation on the JVM pool; if multiple monitoring systems use it simultaneously, one may reset the watermark that another is tracking. Reset only when ownership and the meaning of the measurement window are clear.

## 11. Relating Pools to Memory Managers

`MemoryPoolMXBean.getMemoryManagerNames()` indicates which memory managers manage that pool. Conversely, `MemoryManagerMXBean.getMemoryPoolNames()` lists the pools managed by a manager.

```java
for (MemoryManagerMXBean manager :
        ManagementFactory.getMemoryManagerMXBeans()) {
    System.out.println("Manager: " + manager.getName());
    System.out.println("Valid: " + manager.isValid());
    System.out.println("Pools: "
        + Arrays.toString(manager.getMemoryPoolNames()));
}
```

`GarbageCollectorMXBean` is a type of memory manager. A pool can be associated with multiple managers; therefore, do not assume every pool belongs to exactly one GC.

## 12. Observing Garbage Collectors Alongside Memory Pools

`GarbageCollectorMXBean` provides `getCollectionCount()` and `getCollectionTime()`:

```java
for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(gc.getName()
        + ": count=" + gc.getCollectionCount()
        + ", timeMs=" + gc.getCollectionTime()
        + ", pools=" + Arrays.toString(gc.getMemoryPoolNames()));
}
```

The counters are typically cumulative since JVM startup and may return `-1` if unsupported. Pairing GC count/time trends with `getCollectionUsage()` helps distinguish allocation pressure from data remaining alive after collection. Do not conclude a memory leak from a single slow GC or a single pool snapshot.

## 13. What Is a Usage Threshold?

Some pools support setting a usage threshold. When the JVM detects usage exceeding the threshold, the management API can report the threshold-exceeded state and emit a notification.

Main methods:

| Method | Meaning |
| --- | --- |
| `isUsageThresholdSupported()` | Whether the pool supports a usage threshold |
| `setUsageThreshold(long)` | Sets the threshold in bytes |
| `getUsageThreshold()` | Reads the configured threshold |
| `isUsageThresholdExceeded()` | Checks whether current usage exceeds the threshold |
| `getUsageThresholdCount()` | Number of times the threshold has been recorded as exceeded |

Not every pool supports thresholds. Always check `isUsageThresholdSupported()` before configuring; do not assume every heap or non-heap pool has this capability.

When the JVM checks the usage threshold is implementation-defined and often tied to memory check points such as garbage collection. Therefore, a threshold notification is not a synchronous callback right at the allocation instruction that causes usage to cross the threshold.

## 14. Setting a Usage Threshold

Example of setting a 256 MiB threshold for supporting pools:

```java
long thresholdBytes = 256L * 1024L * 1024L;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage current = pool.getUsage();
    if (pool.isUsageThresholdSupported()
            && current != null
            && (current.getMax() < 0
                || thresholdBytes <= current.getMax())) {
        pool.setUsageThreshold(thresholdBytes);
        System.out.println("Threshold set for " + pool.getName()
            + ": " + pool.getUsageThreshold());
    }
}
```

In a real application, thresholds should be configured per pool and environment limits. An identical absolute threshold for every pool may be unreasonable because pool sizes differ. Handle `IllegalArgumentException` if the value is invalid for the pool or exceeds the supported limit.

## 15. Collection Usage Threshold

Some pools support a threshold based on post-collection usage:

- `isCollectionUsageThresholdSupported()` checks support capability.
- `setCollectionUsageThreshold(long)` sets the byte threshold.
- `getCollectionUsageThreshold()` reads the threshold.
- `isCollectionUsageThresholdExceeded()` checks whether post-collection usage exceeds the threshold.
- `getCollectionUsageThresholdCount()` reads the number of recorded threshold crossings.

This threshold is useful for GC-managed pools: if memory remaining after collection stays high, the application may be holding many live objects or approaching capacity limits. Even so, this is an observational signal, not conclusive proof of a memory leak.

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage current = pool.getUsage();
    long thresholdBytes = 400L * 1024L * 1024L;
    if (pool.isCollectionUsageThresholdSupported()
            && current != null
            && (current.getMax() < 0
                || thresholdBytes <= current.getMax())) {
        pool.setCollectionUsageThreshold(thresholdBytes);
    }
}
```

Choose thresholds based on the pool's actual capacity. If `getCollectionUsage()` returns `null`, do not display it as zero and do not compute ratios based on a missing value.

## 16. Receiving Memory Threshold Notifications

`MemoryMXBean` emits notifications when a usage threshold or collection usage threshold is exceeded on a supporting pool. The notification contains the pool name, notification type, exceedance count, and `MemoryUsage` at the time of notification.

```java
MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
NotificationEmitter emitter = (NotificationEmitter) memoryBean;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        String type = notification.getType();

        if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
                || MemoryNotificationInfo
                    .MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
            CompositeData data =
                (CompositeData) notification.getUserData();
            MemoryNotificationInfo info =
                MemoryNotificationInfo.from(data);

            System.out.println("Pool: " + info.getPoolName());
            System.out.println("Count: " + info.getCount());
            System.out.println("Used: " + info.getUsage().getUsed());
        }
    }
};

emitter.addNotificationListener(listener, null, null);
```

The example uses the standard JMX notification API. In an application with a clear lifecycle, keep a reference to `listener` so you can call `removeNotificationListener()` when the monitoring component stops.

## 17. Lightweight and Controlled Notification Handling

Do not run heavy tasks inside `handleNotification()`. The listener may be invoked on the notification dispatcher thread; if the callback performs slow queries, sends emails synchronously, or calls external services, it can block notification delivery.

You should:

- Quickly read `poolName`, `type`, `count`, and required usage.
- Push the event to a bounded queue or dedicated executor.
- Coalesce repeated notifications per pool and time window.
- Record recovery state when usage drops below the threshold.
- Have a backpressure policy when the system receives too many events.

A notification is a signal to trigger observation/investigation, not a mechanism to automatically free memory. Do not call `System.gc()` as a default reaction whenever a threshold is exceeded.

## 18. Thresholds Are Not a Guarantee Against OutOfMemoryError

A threshold only notifies when the JVM detects a crossing condition according to the pool's mechanism. It does not block allocations, does not reserve memory to process alerts, and does not guarantee the callback runs before the application hits `OutOfMemoryError`.

Therefore:

- Set thresholds early enough to allow time for observation, but do not use them as an absolute safety limit.
- Combine with heap usage, collection usage, GC time, allocation rate, and process metrics.
- Do not treat the notification count as the number of failed allocations.
- Do not assume notifications are always emitted at the exact moment an object pushes usage over the threshold.

## 19. Metaspace and Class Metadata

Metaspace stores metadata used for class loading. Since Java 8, HotSpot uses Metaspace instead of PermGen; in modern applications, monitor the Metaspace pool if the JVM exposes it.

Metaspace typically resides in non-heap and uses native memory. Usage can grow when the application loads many classes, creates proxies/dynamic classes, or continuously creates new class loaders that cannot be reclaimed.

A sign worth investigating is Metaspace growing over time alongside a continuously rising loaded class count, especially after redeploys or dynamic class loader creation. However, a single high snapshot is not enough to conclude a leak; check class unloading trends, class loader lifecycles, and configured limits.

Do not carry PermGen-era flags into new configurations. That mechanism was removed; use tools and configurations appropriate for the current runtime's Metaspace.

## 20. Code Cache and Compiled Machine Code

Code Cache is a non-heap region used to store machine code generated by the JIT compiler and related structures. Some JVMs expose one or more code cache pools via `MemoryPoolMXBean`.

A full Code Cache can affect optimizing compilation or cause the JVM to fall back to less efficient execution modes. When monitoring:

- Observe `used`, `committed`, and `max` of code cache pools if present.
- Check individual code heap pools if the JVM splits them.
- Cross-check with compiler/JIT logs and throughput behavior.
- Do not assume code cache pool names or counts are the same across all JVMs.

## 21. Direct Buffers Are Not Necessarily in MemoryPoolMXBean

`ByteBuffer.allocateDirect()` allocates regions outside the heap for I/O or native interaction. Direct buffer capacity is not necessarily counted in heap pools; thus low heap does not mean the process is free from memory pressure.

Java provides `BufferPoolMXBean` to observe buffer pools exposed by the JVM. Example:

```java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println("Buffer pool: " + pool.getName());
    System.out.println("Count: " + pool.getCount());
    System.out.println("Capacity: " + pool.getTotalCapacity());
    System.out.println("Memory used: " + pool.getMemoryUsed());
}
```

Metrics typically include buffer count, total capacity, and estimated memory. `getMemoryUsed()` may return `-1` if the JVM cannot determine the memory amount; `getTotalCapacity()` is the total capacity of the buffers, not necessarily equal to actual native memory. `BufferPoolMXBean` was added in Java 7; it is a standard API still applicable in modern Java. Direct buffer pools and mapped buffer pools may be exposed separately.

## 22. Native Memory and Native Memory Tracking

Not every native allocation is represented by `MemoryPoolMXBean` or `BufferPoolMXBean`. On HotSpot, Native Memory Tracking (NMT) can assist in investigating native memory categories:

```text
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT is a HotSpot-specific tool, not a portable Java API. NMT must be enabled at JVM startup; it cannot be enabled retroactively on a running process. NMT has overhead, so weigh the tracking level and deployment environment.

When heap is stable yet RSS/process memory rises, check direct buffers, thread stacks, metaspace, code cache, JNI/native libraries, and NMT if supported by the runtime. Do not attribute the entire difference between RSS and heap to a single memory pool.

## 23. Analyzing Memory Leaks via Post-GC Trends

A useful approach is observing `getCollectionUsage()` over time for supporting pools:

1. Sample current usage and collection usage periodically.
2. Record along with timestamp, pool name, type, and GC count.
3. Compare post-collection usage under comparable load.
4. Look for an upward trend in retained usage over multiple cycles.
5. Cross-check with class histograms, heap dumps, or profilers when you need to identify reference-holding objects.

If pre-GC usage rises yet post-GC usage returns to a stable level, it may be normal allocation churn. If post-GC usage rises steadily under comparable load, that is a signal to investigate retained objects or unbounded caches.

Do not use a short-term rising curve to conclude a leak. Load, cache warm-up, batch jobs, and workload shifts can all legitimately cause usage curves to rise.

## 24. Building Per-Pool Dashboards

A practical dashboard should display metrics per pool:

| Metric | Meaning | Display suggestion |
| --- | --- | --- |
| `memory_pool_used_bytes` | Current usage | Line chart per pool |
| `memory_pool_committed_bytes` | Committed capacity | Compare with used |
| `memory_pool_max_bytes` | Limit if defined | Display unavailable if `-1` |
| `memory_pool_peak_used_bytes` | Peak level | Per observation window |
| `memory_pool_collection_used_bytes` | Usage after GC | Display only when data is available |
| `memory_pool_usage_threshold_exceeded_total` | Threshold exceedance count | Counter |
| `gc_collection_time_ms_total` | Cumulative GC time | Per GC manager |

Label with `pool`, `type`, `JVM instance`, and collector when possible. Pool names depend on the runtime; dashboards must tolerate new pools appearing or old pools becoming invalid after configuration/JDK changes.

## 25. Periodic Sampling and Cost Limits

The Management API is useful for periodic monitoring, but should not be queried excessively without reason. An interval of a few seconds or per operational need is usually sufficient for dashboards; deep profilers use separate tools.

When sampling:

- Fetch all pools in a single pass and attach the same timestamp.
- Explicitly record `null` or `-1` as unavailable/undefined.
- Do not assume snapshots across pools are atomic at the exact same instant.
- Do not call `resetPeakUsage()` on every poll.
- Keep metric cardinality stable by controlling labels.
- Handle pools where `isValid() == false` when the runtime changes.

## 26. JMX and Securing Monitoring Endpoints

MXBeans can be accessed locally or via a JMX connector depending on deployment. If remote JMX is opened:

- Enable authentication and TLS per platform configuration.
- Restrict network access using firewalls or network policies.
- Use least-privilege accounts and manage credentials securely.
- Do not expose unauthenticated JMX ports to the Internet.
- Audit who has permission to read or invoke management operations.

Memory metrics can reveal workload characteristics and operational state. Some management operations can also impact the JVM; therefore, monitoring endpoints must be protected like an administrative interface.

## 27. Limitations When Interpreting Metrics

- `used` is an estimate at query time, not an exact measurement of every resident byte.
- `committed` does not equal RSS and does not prove physical RAM has been touched.
- `max == -1` means undefined, not guaranteed unlimited.
- `getCollectionUsage()` may be unsupported or return `null`.
- Pool names and structures depend on the JVM/collector.
- Direct/native memory may fall outside `MemoryPoolMXBean`.
- A threshold notification does not reliably predict the exact timing of an `OutOfMemoryError`.

Reading metrics according to the exact scope of each API avoids false comparisons between heap, non-heap, direct buffers, and process memory.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming all JVMs have the same pool names | Monitoring breaks when changing JDK/collector | Discover pools dynamically |
| Treating `max = -1` as zero or infinite | Wrong ratio calculations | Mark as undefined |
| Treating `committed` as RSS | Misestimating process RAM | Use OS/process metrics separately |
| Assuming non-heap includes all native memory | Missing direct buffers and native allocations | Supplement with BufferPoolMXBean/NMT |
| Calling `getCollectionUsage()` and defaulting null to zero | Dashboard reports inaccurate values | Display unavailable |
| Looking only at pre-GC usage to conclude a leak | Confusing allocation churn with retained objects | Track post-collection usage |
| Setting a threshold on an unsupported pool | Runtime exception or no alerts | Check capability first |
| Doing heavy work inside notification listener | Blocks notification dispatcher | Enqueue events and process asynchronously |
| Resetting peak from multiple monitoring collectors | Destroys another system's peak baseline | Designate a single reset owner |
| Using unprotected remote JMX | Exposes information and JVM admin rights | Authentication, TLS, network restriction |
| Using old PermGen flags | Configuration has no effect | Monitor Metaspace on modern runtimes |

## 29. Practice Exercises

### Exercise 1: Pool Classification

**Question:** What do `HEAP` and `NON_HEAP` returned by `MemoryPoolMXBean.getType()` mean?

**Answer:** It classifies whether a pool belongs to heap or non-heap according to the management API. It does not describe all native memory of the process.

### Exercise 2: Interpreting max

**Question:** A pool has `max = -1`. What should a dashboard display?

**Answer:** Undefined limit or unavailable; do not convert to zero and do not divide used by max.

### Exercise 3: Collection Usage

**Question:** `getCollectionUsage()` returns `null`. Can you conclude the pool is using 0 bytes?

**Answer:** No. Post-collection metrics are not provided or are undefined.

### Exercise 4: Thresholds

**Question:** Why must you check `isUsageThresholdSupported()` before calling `setUsageThreshold()`?

**Answer:** Not every pool supports thresholds; checking capability avoids calling an unsupported operation.

### Exercise 5: Low Heap Yet High Process Memory

**Question:** What additional regions should be observed?

**Answer:** Direct/mapped buffers via BufferPoolMXBean, Metaspace, Code Cache, thread stacks, and native allocations; NMT can help on HotSpot.

### Exercise 6: Suspected Memory Leak

**Question:** What signal is more valuable than a single high heap usage snapshot?

**Answer:** An upward trend in collection usage/retained usage over multiple GC cycles under comparable workload, followed by verification with a heap dump or profiler.

## 30. Rules for Modern Java

1. Use `ManagementFactory.getMemoryPoolMXBeans()` to discover pools dynamically.
2. Classify using `MemoryType.HEAP` and `MemoryType.NON_HEAP`.
3. Properly understand `init`, `used`, `committed`, `max`; preserve the unavailable meaning of `-1`.
4. Compare current, peak, and collection usage; do not treat `null` as zero.
5. Relate pools to memory managers and garbage collectors instead of hardcoding pool names.
6. Check `isUsageThresholdSupported()` or `isCollectionUsageThresholdSupported()` before setting thresholds.
7. Use MemoryMXBean notifications to detect threshold crossings, keeping callbacks lightweight with backpressure.
8. Monitor Metaspace and Code Cache as important non-heap regions.
9. Use BufferPoolMXBean for direct/mapped buffers; use NMT when analyzing native memory on HotSpot.
10. Diagnose leaks via post-GC trends and verify with heap dumps/profilers.
11. Combine JMX metrics with process/OS metrics; do not equate committed with RSS.
12. Protect remote JMX with authentication, TLS, and network restrictions.

`MemoryPoolMXBean` provides a standard, automatable, vendor-tool-independent view for each pool exposed by the JVM. When properly combined with `MemoryMXBean`, `GarbageCollectorMXBean`, `BufferPoolMXBean`, and appropriate native-memory tools, operations teams can distinguish heap pressure, non-heap growth, direct-buffer usage, and native-memory pressure without extrapolating beyond the meaning of each metric.

## API Reference Documentation

- [MemoryPoolMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [MemoryUsage — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [MemoryMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [MemoryNotificationInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryNotificationInfo.html)
- [BufferPoolMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [ManagementFactory — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html)
