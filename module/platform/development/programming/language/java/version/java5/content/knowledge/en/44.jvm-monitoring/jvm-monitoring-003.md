# MemoryMXBean and Heap/Non-Heap Metrics

## 1. What Is MemoryMXBean Used For?

The JVM manages multiple memory regions to store application objects, class metadata, compiled code, and runtime data. When an application slows down, experiences increased latency, or encounters `OutOfMemoryError`, you need to know which region is growing, whether usage is approaching its limit, and whether that trend is related to garbage collection (GC).

Java Management Extensions (JMX) provides `MemoryMXBean` to observe the memory state of a running JVM. This API belongs to `java.lang.management`, was introduced in Java 5, and remains the foundation of JVM monitoring in modern JDKs.

`MemoryMXBean` provides two overview metrics:

- `getHeapMemoryUsage()`: heap memory usage.
- `getNonHeapMemoryUsage()`: non-heap memory usage.

The result is a `MemoryUsage` object containing the values `init`, `used`, `committed`, and `max`, measured in bytes. These are point-in-time observations; they are not a consistent snapshot of the entire JVM and do not by themselves explain the cause of memory growth.

In the `JAVA_VERSION_JAVA5` module, this lesson focuses on APIs still used in modern Java: how to read metrics, distinguish heap/non-heap scopes, drill down into memory pools, set alert thresholds, and combine metrics with GC and diagnostic tools.

After this lesson, you will be able to:

1. Obtain `MemoryMXBean` from `ManagementFactory`.
2. Read and interpret the four fields of `MemoryUsage`.
3. Distinguish heap, non-heap, memory pools, and native/off-heap memory.
4. Monitor pools using `MemoryPoolMXBean`.
5. Configure usage thresholds and collection usage thresholds when supported by the provider.
6. Receive notifications and build controlled alerts.
7. Combine heap/non-heap with GC metrics to identify trends.
8. Use JMX and modern diagnostic tools to investigate memory issues.

## 2. Obtaining MemoryMXBean from ManagementFactory

`ManagementFactory` is the entry point for platform MXBeans provided by the JVM. Obtain the overview bean with a single call:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memoryBean =
        ManagementFactory.getMemoryMXBean();
```

Then read the two groups of metrics:

```java
import java.lang.management.MemoryUsage;

MemoryUsage heap = memoryBean.getHeapMemoryUsage();
MemoryUsage nonHeap = memoryBean.getNonHeapMemoryUsage();

System.out.println("Heap: " + heap);
System.out.println("Non-heap: " + nonHeap);
```

`MemoryMXBean` is also registered in the platform MBeanServer under the standard ObjectName `java.lang:type=Memory`. Therefore, JMX tools can read the same data without the application exposing its own separate endpoint.

You should obtain the bean once when initializing the monitoring component and then read metrics periodically. Do not create a new remote JMX connection for every metric or every request. If the application only needs internal observation, the local platform MBeanServer is usually sufficient.

## 3. How Do Heap and Non-Heap Differ?

**Heap** is the region the JVM primarily uses to allocate application objects and arrays. The garbage collector manages object lifecycles on the heap. The heap is usually the place to watch closely when the application creates many objects, holds large caches, or has a memory leak.

**Non-heap** is the group of memory the JVM uses outside the heap, including the method area and several runtime service regions. Specific components depend on the JVM implementation and version, typically including class metadata, the runtime constant pool, and compiled machine code.

| Group | Common contents | Monitoring question |
| --- | --- | --- |
| Heap | Application objects, arrays, and data structures | Is live data after GC steadily increasing? |
| Non-heap | Class metadata, runtime structures, JIT code cache | Are metadata or code cache approaching their limits? |
| Native/off-heap | Native allocations, direct buffers, thread stacks, and native libraries | Is process memory growing even while heap is stable? |

Do not equate non-heap with all native memory. `MemoryMXBean.getNonHeapMemoryUsage()` does not report the total RSS of the process and does not include every off-heap allocation region. For example, direct byte buffers and native allocations need to be monitored with separate appropriate MXBeans or tools.

Memory pool names and divisions vary by garbage collector, JVM vendor, and configuration. Do not write dashboards that hard-depend on a pool name like `PS Old Gen` or assume all JVMs have the same number of pools.

## 4. The Four Fields of MemoryUsage

`MemoryUsage` describes a memory region with four values:

| Field | Meaning |
| --- | --- |
| `init` | Initial amount of memory requested by the JVM when initializing that region; may be `-1` if undefined |
| `used` | Number of bytes currently in use at the time of sampling |
| `committed` | Number of bytes the JVM has committed for use; may change over time |
| `max` | Maximum usable amount if determinable; may be `-1` if undefined |

Relationships typically guaranteed in a valid `MemoryUsage`:

- `used` is non-negative.
- `committed` is greater than or equal to `used`.
- If `max` is defined, `max` is greater than or equal to `committed`.
- `init` may be undefined.

Example: heap has `used = 600 MiB`, `committed = 768 MiB`, `max = 2 GiB`. The JVM is using 600 MiB, has committed 768 MiB, and can expand up to the 2 GiB limit according to runtime policy.

`committed` is not the amount of data the application is holding. `max` also does not mean the JVM has pre-reserved that entire region in RAM. You need to read all three figures to understand the memory state.

## 5. Reading Metrics and Converting Bytes to MiB

Values in `MemoryUsage` are in bytes. When displaying on a dashboard, convert to MiB or GiB and state the unit clearly:

```java
import java.lang.management.MemoryUsage;

private static final double MIB = 1024.0 * 1024.0;

private static double toMiB(long bytes) {
    return bytes < 0 ? -1.0 : bytes / MIB;
}

private static void printUsage(
        String label,
        MemoryUsage usage) {

    System.out.printf(
            "%s: used=%.1f MiB, committed=%.1f MiB, max=%.1f MiB%n",
            label,
            toMiB(usage.getUsed()),
            toMiB(usage.getCommitted()),
            toMiB(usage.getMax()));
}
```

A value of `-1` must be displayed as undefined, not converted into negative MiB and plotted like a normal metric. In production examples, format undefined values separately rather than printing `-1.0 MiB`.

Do not mix decimal MB with binary MiB. If the dashboard uses MiB, one MiB equals 1,048,576 bytes. Keep units consistent when comparing with `-Xmx`, container memory limits, or OS metrics.

## 6. Calculating Utilization Ratios Without Invalid Division

The `used / max` ratio is useful when `max` is defined and greater than 0. However, `max` can be `-1` if the JVM does not define a limit. Never divide by `-1`, 0, or assume a missing value.

```java
private static double usedRatio(MemoryUsage usage) {
    long max = usage.getMax();

    if (max <= 0) {
        return Double.NaN;
    }

    return (double) usage.getUsed() / (double) max;
}
```

The `used / committed` ratio answers a different question: usage compared to what the JVM has currently committed. This ratio can be high while the heap still has room to expand up to `max`.

A dashboard should display simultaneously:

- Used bytes: data currently in use.
- Committed bytes: region committed by the JVM.
- Max bytes: known limit.
- Used/max: proximity to the limit, if computable.
- Used/committed: utilization of the committed portion.

Do not use a single ratio to conclude that the heap is about to run out. Look at trends over time, GC, memory pools, and container/process limits.

## 7. Heap Usage Is Not the Exact Live Object Count

`getHeapMemoryUsage().getUsed()` reflects the amount of heap in use as reported by the JVM at sampling time. It may include uncollected objects even if those objects are no longer referenced by the application; GC may not have run or completed yet, leaving the figure high.

Therefore:

- Heap used rising after each load burst does not automatically prove a memory leak.
- Heap used dropping after GC signals the amount of objects reclaimed.
- Heap used after equivalent GC cycles trending upward may be a sign requiring investigation.
- A single sample does not tell you which objects are retaining memory.

To know which objects retain heap, you need a heap dump, allocation profiling, or Java Flight Recorder (JFR) depending on the situation. `MemoryMXBean` is an overview observation tool, not an object profiler.

## 8. What Does Non-Heap Include and What Are Its Limits?

Non-heap typically contains regions related to class metadata and the runtime, such as:

- Class metadata, usually managed in Metaspace on modern HotSpot.
- Compressed class space on HotSpot configurations that use it.
- Code cache containing machine code generated by the JIT compiler.
- Other runtime areas depending on the JVM implementation.

Not every JVM exposes the same pools or the same division. `MemoryPoolMXBean` is the appropriate way to see the pools that the current runtime actually provides.

Metaspace uses native memory; Metaspace growth may relate to the number of loaded classes, retained classloaders, or dynamic class generation. Code cache growth may reflect JIT activity. However, looking only at total non-heap is not enough to identify the cause.

The `max` limit of non-heap may be undefined. Inspect individual pools, JVM flags, and native memory tools when deeper investigation is needed.

## 9. Viewing Details of Each MemoryPoolMXBean

`MemoryMXBean` provides overview figures. `MemoryPoolMXBean` reports the usage of each pool exposed by the JVM.

Retrieving the list of pools:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    MemoryUsage usage = pool.getUsage();

    System.out.println(
            pool.getName()
            + " type=" + pool.getType()
            + " usage=" + usage);
}
```

`MemoryType` typically classifies pools as `HEAP` or `NON_HEAP`. Pool names are implementation-provided information, not a stable contract across all collectors.

When exporting metrics, label them with the actual pool name and pool type. Do not hard-code the pool list from a development machine into a production dashboard without checking the deployment runtime.

## 10. Usage, Peak Usage, and Collection Usage

`MemoryPoolMXBean` can provide three perspectives:

| Method | Meaning |
| --- | --- |
| `getUsage()` | Current usage of the pool |
| `getPeakUsage()` | Highest usage since the JVM started or since the most recent peak reset |
| `getCollectionUsage()` | Usage after the most recent collection applicable to the pool, if supported |

`getPeakUsage()` is useful to see how high a pool peaked even if the current snapshot has dropped. `resetPeakUsage()` resets the peak watermark; use it only when the dashboard or operational procedure intends to, because this operation erases the old comparison baseline.

`getCollectionUsage()` may return `null` if the pool does not support it or has no applicable data yet. Do not assume every pool has collection usage.

Post-collection metrics are often useful when analyzing data remaining after GC, but their exact meaning depends on the pool and collector. Do not compare two different pool types as if they had the same lifecycle.

## 11. Setting Usage Thresholds When Supported by the Pool

Some memory pools support a usage threshold. When usage exceeds the threshold, the JVM can emit a notification for the application or monitoring tool to handle.

Before configuring, check `isUsageThresholdSupported()`. Do not call `setUsageThreshold()` on an unsupported pool:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {

    if (pool.isUsageThresholdSupported()) {
        MemoryUsage usage = pool.getUsage();
        long max = usage.getMax();

        if (max > 0) {
            long threshold = max * 80 / 100;
            pool.setUsageThreshold(threshold);
        }
    }
}
```

The example illustrates a threshold at 80% of `max`; production code needs to compute according to policy and check for overflow when multiplying large numbers. You can set an absolute threshold in bytes if operationally required.

Some pools do not have a defined `max` or do not support thresholds. Skip them deliberately and record the capability rather than treating it as a JVM error.

`isUsageThresholdExceeded()` indicates whether the pool currently exceeds the threshold; `getUsageThresholdCount()` provides the number of threshold crossings recorded under the bean's contract. This is a warning signal, not a command that automatically triggers GC.

## 12. Collection Usage Threshold

`isCollectionUsageThresholdSupported()` indicates whether the pool supports a threshold based on post-collection usage. If supported, it can be set with `setCollectionUsageThreshold(long)`.

This threshold is useful for tracking the amount of memory remaining after GC. If a pool continues to have high post-collection usage, the application may be retaining many live objects or that region is not being reclaimed as expected.

You must check the capability before setting:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {

    if (pool.isCollectionUsageThresholdSupported()) {
        pool.setCollectionUsageThreshold(256L * 1024L * 1024L);
    }
}
```

An absolute threshold of 256 MiB is just an example. A small pool may never reach that level; a large pool may need a higher threshold. Choose based on pool size, application load, and alerting goals.

`isCollectionUsageThresholdExceeded()` and `getCollectionUsageThresholdCount()` help read the status and exceedance count. A pool may support a usage threshold without supporting a collection usage threshold; the two capabilities must be checked separately.

## 13. Receiving Memory Threshold Notifications

In supporting JDK implementations, the platform `MemoryMXBean` emits notifications when a memory pool exceeds its usage threshold or collection usage threshold. A listener can be registered via `NotificationEmitter`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryNotificationInfo;
import javax.management.Notification;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

MemoryMXBean memoryBean =
        ManagementFactory.getMemoryMXBean();

NotificationEmitter emitter =
        (NotificationEmitter) memoryBean;

NotificationListener listener =
        new NotificationListener() {
    public void handleNotification(
            Notification notification,
            Object handback) {

        String type = notification.getType();

        if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
                || MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED
                        .equals(type)) {

            CompositeData data =
                    (CompositeData) notification.getUserData();

            MemoryNotificationInfo info =
                    MemoryNotificationInfo.from(data);

            System.out.println(
                    "Pool=" + info.getPoolName()
                    + ", usage=" + info.getUsage()
                    + ", count=" + info.getCount());
        }
    }
};

emitter.addNotificationListener(listener, null, null);
```

The listener should do lightweight work: record a metric, dispatch an internal event, or wake up a worker. Do not perform a heap dump, call GC, or execute heavy queries directly on the notification-dispatching thread. You can hand the event off to a bounded executor.

Notifications only occur when the pool supports thresholds, a threshold has been configured, and a crossing condition occurs. Do not rely on notifications as the sole mechanism; periodic polling remains useful to capture snapshots and recover state after listener interruptions.

## 14. Heap and GC: Looking at Trends Instead of One Snapshot

To understand the heap, combine `MemoryMXBean` with garbage collector metrics. `ManagementFactory.getGarbageCollectorMXBeans()` returns a list of `GarbageCollectorMXBean`.

Commonly used metrics:

- `getCollectionCount()`: number of collections recorded; may be `-1` if undefined.
- `getCollectionTime()`: total collection time in milliseconds; may be `-1` if undefined.
- `getMemoryPoolNames()`: pools managed by the collector.

Count/time values are cumulative since JVM startup. To compute a rate, take the difference between two samples and divide by the elapsed time. Do not sum the times of collectors and assume that is the sole wall-clock pause time; collectors may run concurrently or have different semantics depending on the implementation.

A trend worth investigating is heap used after equivalent GC cycles steadily rising while the workload is stable. That may suggest long-lived objects, unbounded caches, or retained classloaders, which must be verified via profiling/heap dumps.

## 15. Combined Example: Exporting Heap and Non-Heap Snapshots

The following example creates a simple snapshot for logs or a metric collector:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class MemorySnapshot {
    private static final double MIB = 1024.0 * 1024.0;

    public static void print() {
        MemoryMXBean bean =
                ManagementFactory.getMemoryMXBean();

        printUsage("heap", bean.getHeapMemoryUsage());
        printUsage("nonHeap", bean.getNonHeapMemoryUsage());
    }

    private static void printUsage(
            String name,
            MemoryUsage usage) {

        System.out.printf(
                "%s used=%.1fMiB committed=%.1fMiB max=%s%n",
                name,
                usage.getUsed() / MIB,
                usage.getCommitted() / MIB,
                formatMax(usage.getMax()));
    }

    private static String formatMax(long max) {
        if (max < 0) {
            return "undefined";
        }
        return String.format("%.1fMiB", max / MIB);
    }
}
```

In a real application, replace `System.out` with a metrics API or structured logger. Attach a timestamp, application instance, JVM version, and pool names so data can be compared across deployments.

Do not create an unbounded polling thread or log every few milliseconds. The sampling interval must match monitoring goals and overhead cost.

## 16. Polling, Thresholds, and Alerting

Two complementary observation approaches exist:

| Approach | Strength | Limitation |
| --- | --- | --- |
| Periodic polling | Regular snapshots, easy to build dashboards and trends | May miss short spikes between two samples |
| Threshold notification | Alerts when a pool exceeds a configured threshold | Available only on supporting pools; requires managing listeners and thresholds |

A good monitoring system usually combines both. Polling builds time series; notifications help detect threshold crossings faster.

Alerts should be based on multiple signals:

- High used/max across multiple consecutive samples.
- Heap used after GC rising over multiple cycles.
- Collection count/time rising unusually fast compared to baseline.
- Non-heap pools like Metaspace or Code Cache approaching limits.
- Process/container memory rising while heap is stable.
- Rising allocation failures or `OutOfMemoryError` rate.

Avoid alerting on a single threshold touch. Use sustained duration, hysteresis, and tiered alert levels to reduce flapping. Thresholds should be tuned to normal load and the service's SLO.

## 17. Distinguishing Heap, Direct Buffers, and Native Memory

`MemoryMXBean` does not represent every type of memory used by the process. For example:

- Direct buffers may use native memory outside the Java heap.
- Thread stacks consume native memory according to thread count and stack size.
- JNI or native libraries may allocate memory outside the heap.
- Memory-mapped files map file regions into the process's address space.
- Metaspace is non-heap yet still uses native memory in HotSpot.

Buffer pools can be observed via `BufferPoolMXBean` on supporting JDKs:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

List<BufferPoolMXBean> bufferPools =
        ManagementFactory.getPlatformMXBeans(
                BufferPoolMXBean.class);

for (BufferPoolMXBean pool : bufferPools) {
    System.out.println(
            pool.getName()
            + " count=" + pool.getCount()
            + " capacity=" + pool.getTotalCapacity()
            + " used=" + pool.getMemoryUsed());
}
```

`BufferPoolMXBean` was added after Java 5; it is the appropriate API on modern JDKs when an application needs to track direct/mapped buffer pools. `getMemoryUsed()` may be undefined per contract, so check for negative values.

When heap is stable yet RSS/container memory keeps increasing, expand the investigation to direct buffers, threads/stacks, native libraries, and memory mapping. Do not conclude a process memory leak from heap metrics alone.

## 18. JMX and Remote Metric Access

Platform MXBeans can be read via the platform MBeanServer. JMX monitoring tools can connect to read `java.lang:type=Memory` and memory pool MBeans.

In production:

- Enable remote JMX only when there is a clear operational need.
- Enable authentication and TLS per deployment policy.
- Restrict source networks allowed to access JMX.
- Grant read-only permissions to systems that only need observation.
- Do not expose an unauthenticated JMX port to the Internet.
- Monitor changes to threshold configurations or other administrative operations.

Local JMX and remote JMX have different threat models. Do not treat using an obscure port as a security measure. Protect credentials and certificates as operational secrets.

If the monitoring platform already collects platform metrics via an agent, prefer the centrally managed integration mechanism rather than opening extra unnecessary remote endpoints.

## 19. Combining MemoryMXBean with JFR and Diagnostic Tools

When overview metrics show anomalies, use specialized tools to find the cause:

- **Java Flight Recorder (JFR):** observe allocations, GC, class loading, threads, and runtime events over a time interval.
- **`jcmd`:** query JVM state and execute diagnostic operations supported by the runtime.
- **Heap dump:** analyze the object graph, retained size, and reference paths keeping objects alive.
- **Native Memory Tracking (NMT) on HotSpot:** helps track several native memory groups when enabled via JVM configuration.
- **JMX:** view snapshots, pool usage, thresholds, and GC beans.

Tools have different overheads and permission requirements. Heap dumps can contain sensitive data; storage and sharing must be controlled. JFR is often suitable for observing workloads at runtime with carefully chosen settings.

Do not use `MemoryMXBean.gc()` as a fix for memory leaks. This method requests the JVM to run garbage collection, but does not guarantee reclaiming reachable objects and can increase pauses. Use GC requests primarily for controlled diagnostics, not in the normal request-handling path.

## 20. Identifying Several Operational Scenarios

| Observation | Hypothesis to check | Investigation step |
| --- | --- | --- |
| Heap used rises then drops after GC | Workload allocates many objects that are reclaimed | Compare allocation rate, GC frequency, and latency |
| Heap used after GC rises steadily | Long-lived objects or retained data increasing | JFR, heap dump, and dominator tree |
| Heap used is low but committed is high | JVM committed a large region for load or has not shrunk | Check GC, heap policy, and workload; committed is not live data |
| Non-heap rises, heap is stable | Class metadata or code cache increasing | Inspect individual MemoryPoolMXBeans, class loading, and JIT |
| RSS rises, unexplained by heap/non-heap | Direct buffers, thread stacks, or native allocations | BufferPoolMXBean, NMT, OS/container metrics |
| Collection time rises | GC takes longer or workload changed | Compare deltas over time, collector, and latency |
| Threshold notifications repeat continuously | Threshold too low or pool oscillating around threshold | Adjust threshold, hysteresis, and alert duration |

Rows in the table are hypotheses, not guaranteed diagnoses. Always cross-check with workload, JVM version, active GC, and OS metrics.

## 21. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Treating `used` as exact live object volume | GC may not have collected unreachable data yet | Observe after GC and use heap profiling when needed |
| Treating `committed` as memory held by the application | It is the region committed by the JVM, not live object size | Display used and committed separately |
| Treating `max = -1` as 0 | `-1` indicates undefined | Handle as missing value |
| Dividing `used/max` when max is undefined | Produces meaningless ratios or invalid division | Check max greater than 0 first |
| Equating non-heap with native memory | Not all native allocations are included in this metric | Track buffers, NMT, and OS metrics separately |
| Hard-coding memory pool names | Pools depend on collector and JVM | Retrieve runtime list via MXBean |
| Calling threshold on an unsupported pool | May throw an exception or result in invalid config | Check capability first |
| Thinking notifications replace polling | May miss snapshots or pools may lack support | Combine events and polling |
| Running heavy work inside notification listener | Slows down notification-dispatching thread | Offload events to a bounded worker |
| Calling `gc()` to fix a leak | Does not reclaim reachable objects | Investigate references and allocations |
| Looking at only one snapshot | Misses trends or GC cycles | Store time series and compare over time |
| Exposing unprotected remote JMX | May leak data or JVM administrative privileges | Authentication, TLS, network restriction, and least privilege |

## 22. Self-Assessment Exercises

### Exercise 1. Four Fields of MemoryUsage

How do `used`, `committed`, and `max` differ?

**Answer:** `used` is the amount currently in use; `committed` is the amount the JVM has committed to be available; `max` is the maximum limit if determinable. `init` is the initial amount and may be undefined.

### Exercise 2. Undefined Max

Why must `used / max` not be calculated when `max` equals `-1`?

**Answer:** `-1` indicates undefined, not a limit of 0 or a meaningful negative number. The ratio should be skipped or displayed as no data.

### Exercise 3. Heap and Non-Heap

Does Metaspace belong to heap or non-heap?

**Answer:** Metaspace is non-heap in modern HotSpot. It uses native memory and requires inspecting pool/runtime metrics for investigation.

### Exercise 4. Pool Threshold

Does every `MemoryPoolMXBean` support usage thresholds?

**Answer:** No. You must check `isUsageThresholdSupported()` before setting a threshold.

### Exercise 5. Collection Usage

Does `getCollectionUsage()` always return a `MemoryUsage`?

**Answer:** No. It may return `null` when the pool does not support it or has no applicable data yet.

### Exercise 6. Notification

Why should a listener not create a heap dump directly inside the callback?

**Answer:** Heavy operations can slow down the notification-dispatching thread and add resource pressure. Dispatch the event to a bounded worker.

### Exercise 7. Stable Heap, Rising RSS

What additional data should be examined?

**Answer:** Direct/mapped buffers via BufferPoolMXBean, thread count/stacks, native allocations via NMT, and process/container metrics.

### Exercise 8. Memory Leak

Is steadily rising heap used after GC enough to prove a leak?

**Answer:** Not yet. It is a signal to investigate. You need to analyze retained objects, allocations, and workload using JFR or a heap dump.

## 23. Production Monitoring Checklist

1. Collect heap and non-heap usage on a controlled cycle.
2. Store `init`, `used`, `committed`, `max` separately with byte/MiB units.
3. Handle `-1` when max or init is undefined.
4. Do not calculate ratios if max is invalid.
5. Discover the memory pool list from the runtime instead of hard-coding names.
6. Monitor usage, peak usage, and collection usage when supported by the pool.
7. Check capabilities before configuring thresholds.
8. Register lightweight notification listeners with a clear lifecycle.
9. Combine polling with notifications and hysteresis.
10. Collect GC count/time with timestamps and compute deltas properly.
11. Compare heap used after GC across multiple cycles.
12. Monitor direct/mapped buffers when the application uses NIO.
13. Cross-check non-heap with class loading and code cache.
14. Cross-check heap/process memory with container and OS metrics.
15. Protect remote JMX with authentication, TLS, and network restrictions.
16. Control access to heap dumps, JFR recordings, and diagnostic data.
17. Test dashboards on the exact production JVM vendor, collector, and JDK.
18. Define a runbook before automated alerts trigger administrative actions.

## 24. References

- [Java SE 26 API — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap metrics and memory management operations.
- [Java SE 26 API — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): init, used, committed, and max.
- [Java SE 26 API — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): pool usage, peak, threshold, and collection threshold.
- [Java SE 26 API — MemoryNotificationInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryNotificationInfo.html): notification information when memory thresholds are exceeded.
- [Java SE 26 API — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): buffer pool metrics.
- [Java Management Extensions (JMX) Technology Overview](https://docs.oracle.com/en/java/javase/26/management/java-management-extensions-jmx-technology-overview.html): platform MBeanServer and JVM monitoring.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/): recording and analyzing runtime events.

**Key takeaway:** `MemoryMXBean` provides an overview snapshot of heap and non-heap; `MemoryUsage` reports used, committed, and max. Drill down with `MemoryPoolMXBean`, thresholds, and GC metrics to identify trends. When heap is stable but process memory rises, inspect direct buffers and native memory with appropriate tools. Metrics are signals for investigation and do not prove a memory leak on their own.
