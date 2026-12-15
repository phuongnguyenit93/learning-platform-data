# MemoryMXBean.getTotalGcCpuTime and GC CPU Time

Garbage collection (GC) consumes CPU to find unreferenced objects, move live objects, process references, and perform collector background work. In multithreaded applications, multiple GC workers can run in parallel. Therefore, GC CPU time is not the same as the time the application is paused for GC.

Java 26 adds `MemoryMXBean.getTotalGcCpuTime()`, which returns the approximate total CPU time spent on GC activity, in nanoseconds. This API helps track GC CPU cost across the entire JVM and can be combined with `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` to estimate the share of the Java process's CPU used by GC.

`getTotalGcCpuTime()` is a standard, final API as of Java SE 26; it is not preview or incubator. It should be distinguished from `GarbageCollectorMXBean.getCollectionTime()`, which measures cumulative elapsed time per collector.

## 1. What Is GC CPU Time?

CPU time measures how long processors actually execute threads, summed across the involved threads. Wall-clock time measures real elapsed time on a clock. These two values can differ significantly when GC runs in parallel or concurrently with application threads.

For example, a GC cycle using four workers, each consuming about 250 ms of CPU within a 300 ms wall-clock interval. Total worker CPU time is roughly 1 second, even though an observer sees only about 300 ms pass. Total CPU time can exceed wall-clock time because multiple cores execute simultaneously.

```mermaid
flowchart TB
    W[300 ms wall-clock interval] --> T1[GC worker 1: 250 ms CPU]
    W --> T2[GC worker 2: 250 ms CPU]
    W --> T3[GC worker 3: 250 ms CPU]
    W --> T4[GC worker 4: 250 ms CPU]
    T1 --> S[Total GC CPU approx. 1,000 ms]
    T2 --> S
    T3 --> S
    T4 --> S
```

This is an illustrative example, not an exact calculation of worker count or timings for a specific collector. It shows why total CPU time cannot be interpreted as JVM pause time.

## 2. The getTotalGcCpuTime API in Java 26

Obtain `MemoryMXBean` via `ManagementFactory.getMemoryMXBean()` and read the value:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
long gcCpuNanos = memory.getTotalGcCpuTime();

if (gcCpuNanos >= 0) {
    double gcCpuMillis = gcCpuNanos / 1_000_000.0;
    System.out.printf("Accumulated GC CPU: %.3f ms%n", gcCpuMillis);
} else {
    System.out.println("GC CPU time is unavailable on this JVM");
}
```

`getTotalGcCpuTime()` has important characteristics:

- Returns the accumulated total CPU time for GC activity, in nanoseconds.
- The value is an approximation; actual accuracy depends on the JVM and operating system.
- Returns `-1` if the platform does not support it or data is unavailable.
- It is a default method on `MemoryMXBean`; the default implementation returns `-1`.
- The value can be non-zero even before any complete GC collection has occurred, because background activities and GC-related overhead can also consume CPU.
- In HotSpot, the calculation includes implementation details such as driver threads, GC workers, VM Operations, and string deduplication if that feature is enabled.
- The value can become `-1` when measurement is no longer available, such as during JVM shutdown.

Do not convert `-1` into `0`. `0` means the measured counter did not increase within the observed range; `-1` means no reliable measurement is available to use.

## 3. Getting Total Java Process CPU Time

The `MemoryMXBean` API reports CPU time spent on GC. To estimate the share of GC in total CPU used by the JVM process, you can also obtain process CPU time from `com.sun.management.OperatingSystemMXBean`:

```java
import java.lang.management.ManagementFactory;

var operatingSystem = ManagementFactory.getOperatingSystemMXBean();

long processCpuNanos =
        operatingSystem instanceof com.sun.management.OperatingSystemMXBean extended
                ? extended.getProcessCpuTime()
                : -1L;

if (processCpuNanos >= 0) {
    System.out.println("Process CPU ns: " + processCpuNanos);
} else {
    System.out.println("Process CPU time is unavailable");
}
```

`getProcessCpuTime()` returns the CPU time used by the process hosting the JVM, in nanoseconds; it returns `-1` if the operating system does not support it. The value has nanosecond resolution but not necessarily nanosecond precision.

`com.sun.management.OperatingSystemMXBean` is a JDK extension in the `jdk.management` module, not a portable Java SE interface. `MemoryMXBean` resides in the `java.management` module. For a modular application using both APIs, declare:

```java
module com.example.monitoring {
    requires java.management;
    requires jdk.management;
}
```

If the application needs to run on a runtime without this extension, it can still read `getTotalGcCpuTime()`; only the ratio calculation against total process CPU should be skipped when `OperatingSystemMXBean` does not support it.

## 4. Calculating the Percentage of Process CPU Spent on GC

Both `getTotalGcCpuTime()` and `getProcessCpuTime()` are cumulative counters. To measure an interval, take two snapshots and compute the difference:

\[
\text{GC CPU share (\%)} =
\frac{\Delta \text{GC CPU time}}{\Delta \text{Process CPU time}} \times 100
\]

Do not divide total GC CPU time since JVM startup by process CPU time of a short interval. Both numerator and denominator must be deltas over the same measurement window.

Example snapshot and delta implementation:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

record CpuSnapshot(
        long wallNanos,
        long gcCpuNanos,
        long processCpuNanos) {}

final class GcCpuMonitor {
    private final MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
    private final com.sun.management.OperatingSystemMXBean os;

    GcCpuMonitor() {
        var candidate = ManagementFactory.getOperatingSystemMXBean();
        this.os = candidate instanceof com.sun.management.OperatingSystemMXBean extended
                ? extended
                : null;
    }

    CpuSnapshot snapshot() {
        long wall = System.nanoTime();
        long gc = memory.getTotalGcCpuTime();
        long process = os == null ? -1L : os.getProcessCpuTime();
        return new CpuSnapshot(wall, gc, process);
    }

    static void report(CpuSnapshot before, CpuSnapshot after) {
        if (before.gcCpuNanos() < 0 || after.gcCpuNanos() < 0
                || before.processCpuNanos() < 0 || after.processCpuNanos() < 0) {
            System.out.println("CPU metrics are unsupported or unavailable");
            return;
        }

        if (after.gcCpuNanos() < before.gcCpuNanos()
                || after.processCpuNanos() < before.processCpuNanos()
                || after.wallNanos() <= before.wallNanos()) {
            System.out.println("Invalid sample window or counter reset");
            return;
        }

        long gcDelta = after.gcCpuNanos() - before.gcCpuNanos();
        long processDelta = after.processCpuNanos() - before.processCpuNanos();
        long wallDelta = after.wallNanos() - before.wallNanos();

        if (processDelta == 0) {
            System.out.println("Process CPU delta is too small to calculate a ratio");
            return;
        }

        double gcShare = 100.0 * gcDelta / processDelta;
        double gcCores = (double) gcDelta / wallDelta;

        System.out.printf("GC share of process CPU: %.2f%%%n", gcShare);
        System.out.printf("Average CPU cores used by GC: %.3f%n", gcCores);
    }
}
```

Use it by calling `snapshot()` at two different points in time within the same JVM:

```java
GcCpuMonitor monitor = new GcCpuMonitor();

CpuSnapshot before = monitor.snapshot();
// The application continues processing normal workload during the measurement window.
CpuSnapshot after = monitor.snapshot();

GcCpuMonitor.report(before, after);
```

In production, take periodic snapshots with a scheduler or metrics collector. Do not call `System.gc()` to generate measurement data; that alters the workload and can make results unrepresentative of the real application.

### 4.1. Two Ratios with Different Meanings

The code above computes two metrics:

- `GC share of process CPU`: percentage of the Java process's CPU time attributed to GC within the measurement window.
- `Average CPU cores used by GC`: total GC CPU time divided by wall-clock elapsed time, representing the average number of CPU cores consumed by GC activity.

For example, in 10 seconds of wall-clock time, GC uses a total of 2 seconds of CPU and the Java process uses a total of 8 seconds of CPU:

| Metric | Calculation | Result |
|---|---|---:|
| GC share of process | 2 / 8 × 100 | 25% |
| Average GC CPU cores | 2 / 10 | 0.2 core |

Do not confuse 25% of process CPU with 25% of total machine capacity. A process may only be allocated a fraction of the machine's CPUs; container CPU quotas also affect interpretation. If GC runs in parallel across multiple cores, `GC CPU / wall time` can be greater than 1, i.e., more than one core on average. That does not mean pause time exceeded real time.

These values are approximate and implementation-dependent. Do not clamp the ratio to 0–100% or treat a ratio exceeding 100% as proof that the API is broken; first check the sampling window, runtime, and how the implementation counts GC CPU.

## 5. Distinguishing GC CPU Time from Collection Elapsed Time

`GarbageCollectorMXBean` provides two long-standing methods:

- `getCollectionCount()`: cumulative number of collections for that collector.
- `getCollectionTime()`: cumulative elapsed collection time, in milliseconds.

JDK 26 adds `MemoryMXBean.getTotalGcCpuTime()` with a different perspective:

| Metric | API | Unit | Scope and Meaning |
|---|---|---|---|
| GC CPU time | `MemoryMXBean.getTotalGcCpuTime()` | Nanosecond | Cumulative CPU for all GC activity per the JVM implementation |
| Collection elapsed time | `GarbageCollectorMXBean.getCollectionTime()` | Millisecond | Cumulative elapsed time per collector MXBean |
| Collection count | `GarbageCollectorMXBean.getCollectionCount()` | Count | Number of collections per collector |
| Process CPU time | `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` | Nanosecond | Cumulative CPU of the entire JVM process |
| GC pause duration | GC log/JFR | Usually nanosecond or millisecond depending on source | Time the application is stopped during specific pause phases |

`getCollectionTime()` is not the sum of GC worker CPU time. Nor is it a complete metric for the time the application is stopped (*stop-the-world pause*), especially with collectors that perform concurrent work. When analyzing latency and pauses, use Unified Logging or Java Flight Recorder; do not infer pauses directly from `getTotalGcCpuTime()`.

Example reading individual collectors:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf(
            "%s: count=%d, elapsed=%d ms%n",
            gc.getName(),
            gc.getCollectionCount(),
            gc.getCollectionTime());
}
```

A `-1` value from `getCollectionCount()` or `getCollectionTime()` also indicates the collector does not provide the corresponding information. Do not sum times across multiple MXBeans and treat the result as GC CPU time; use the right metric for the measurement goal.

## 6. What Does HotSpot Include in GC CPU Time?

Java SE only guarantees this is an estimate of GC activity CPU time; details are left to the implementation. For HotSpot, JDK 26 documentation lists components that may be included:

- Driver threads used by GC to coordinate work.
- GC workers performing marking, copying, evacuation, compaction, or collector-related work.
- VM Operations related to GC activity.
- String deduplication when this feature is enabled.
- Other GC-related implementation overhead.

Because the metric includes overhead, it can increase without a complete collection event occurring. A collector with concurrent work can consume background CPU without creating a correspondingly long pause. Consequently, the metric is better suited for tracking overall GC CPU cost than diagnosing a specific pause.

Other JVM vendors may define the scope of counted activity differently. If comparing across HotSpot, OpenJ9, or a custom runtime, check the implementation documentation and do not assume measurements share identical semantics.

## 7. Monitoring via JMX

`MemoryMXBean` is a standard JVM MXBean with the ObjectName:

```text
java.lang:type=Memory
```

In JMX, the `getTotalGcCpuTime()` getter is exposed as the `TotalGcCpuTime` attribute. A remote management client can read this attribute via `MBeanServerConnection`:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;

ObjectName memoryName = new ObjectName(ManagementFactory.MEMORY_MXBEAN_NAME);
long gcCpuNanos = (Long) connection.getAttribute(
        memoryName,
        "TotalGcCpuTime");
```

Here `connection` is an `MBeanServerConnection` created by the application after connecting to a local MBeanServer or remote JMX. Check `gcCpuNanos >= 0` just as when calling the API directly. Remote monitoring must also take deltas between reads; the attribute is not the value for only the most recent scrape interval.

If enabling remote JMX in production, configure authentication and connection encryption per operational policy. Never expose an unauthenticated JMX port to a public network just to read a metric.

## 8. Integrating with Metrics and Dashboards

A metrics collector can export the following values:

| Suggested Metric | Type | Notes |
|---|---|---|
| `jvm_gc_cpu_time_seconds_total` | Counter | `getTotalGcCpuTime() / 1e9`; do not export negative values |
| `process_cpu_time_seconds_total` | Counter | `getProcessCpuTime() / 1e9`, if supported by extension |
| `jvm_gc_cpu_share` | Gauge | Computed from delta GC CPU / delta process CPU over a window |
| `jvm_gc_cpu_cores` | Gauge | Delta GC CPU / delta wall time |
| `jvm_gc_collection_time_seconds_total` | Counter per collector | From `getCollectionTime()`, converted from ms to seconds |
| `jvm_gc_collection_count_total` | Counter per collector | From `getCollectionCount()` |

If using Prometheus, keep cumulative counters as the data source and calculate rates/deltas in the metrics system. Do not emit `-1` as a valid counter value; mark the metric unsupported/absent or emit a separate availability status. When the JVM restarts, counters reset; the backend must handle resets according to counter semantics.

Do not attach high-cardinality labels such as request ID, user ID, or arbitrary object names to GC metrics. Use stable labels like collector name, service, and instance according to your system's monitoring conventions.

## 9. Interpreting Data When Optimizing Applications

High GC CPU can occur due to a high allocation rate, many short-lived objects, a large live set, a heap that is too small, or a collector doing significant concurrent work. This metric alone does not prove a memory leak. An application with high throughput and high allocation may use substantial CPU for GC while still meeting latency objectives.

Evaluate alongside other metrics:

- **GC CPU share rises, throughput drops:** inspect allocation rate, heap sizing, collector configuration, and CPU quota.
- **GC CPU rises while pauses stay low:** the collector may be doing heavy concurrent work; inspect GC phases and CPU headroom.
- **GC CPU is low while pauses are long:** there may be rare but heavy pauses; inspect the pause distribution, not just average CPU.
- **Collection count rises rapidly:** check collection frequency, heap size, and allocation pressure.
- **Post-GC heap grows continuously:** inspect the live set and potential reference retention; GC CPU time alone does not identify what is retaining objects.

Before switching collectors or increasing heap size, measure a baseline with a representative workload, keep CPU/memory limits fixed, and compare throughput, latency percentiles, GC CPU share, pause times, allocation rate, and heap after GC. Change one factor at a time to isolate impact.

## 10. When You Need Pause Times, Use GC Logs and JFR

To measure the actual time the application is stopped, enable Unified Logging during a diagnostic run:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

GC logs provide collection events, phases, and pauses; safepoint logs show stop times at safepoints. You can use JFR to record GC events and analyze them in JDK Mission Control. These are the right sources when investigating tail latency, long pauses, or specific GC phases.

Do not replace GC logs with `getTotalGcCpuTime()`: the new metric answers “how much cumulative CPU did GC consume?”, whereas GC logs/JFR answer “when did collections and pauses happen, how long did they last, and in which phases?”. Both data sources complement each other.

## 11. Limitations and Common Implementation Pitfalls

| Mistake | Why It Is Wrong | How to Handle |
|---|---|---|
| Treating `-1` as 0 | Confuses unsupported with zero CPU consumption | Check `>= 0` and track availability status |
| Dividing total GC CPU time by single-interval process CPU time | The two values do not share the same measurement window | Take two snapshots and compute deltas for both |
| Calling the metric GC pause time | CPU time can sum multiple threads running in parallel | Use GC logs/JFR to measure pauses |
| Comparing directly with `getCollectionTime()` | One is CPU time, the other is per-collector elapsed time | Keep units and semantics separate |
| Assuming GC CPU must be less than wall time | GC workers can run across multiple cores | Compute average GC cores as delta GC CPU / delta wall |
| Assuming measurements are identical across all JVMs | Scope of GC activity depends on implementation | Record vendor, version, and collector during analysis |
| Using metrics during shutdown | Measurement may become unavailable and return `-1` | Discard invalid samples instead of converting to zero |
| Concluding GC is a problem from one absolute value | Lacks a time window or control workload | Track rates/deltas alongside latency, throughput, and heap |

## 12. Compatibility and API Status

`MemoryMXBean.getTotalGcCpuTime()` has `Since: 26` in the Java SE API. Source code calling the method directly must compile with JDK 26 or later. Because it is a default method, unsupported MXBean implementations remain interface-compatible and return `-1`.

Reading process CPU time via `com.sun.management.OperatingSystemMXBean` is a JDK extension in the `jdk.management` module. If the application needs to compute the GC/process CPU ratio, check the interface and return value before calculating. The standard `MemoryMXBean` API belongs to `java.management` and can be used independently.

You do not need `--enable-preview`, `--enable-native-access`, or an incubator module to call `getTotalGcCpuTime()`. When using a non-HotSpot runtime, verify whether the implementation supports GC CPU measurement and what scope is counted before comparing against HotSpot numbers.

## 13. GC CPU Monitoring Checklist

- [ ] Obtain `MemoryMXBean` via `ManagementFactory.getMemoryMXBean()`.
- [ ] Verify `getTotalGcCpuTime()` does not return `-1` before using it.
- [ ] Record cumulative values and compute deltas between two snapshots.
- [ ] Use `System.nanoTime()` to measure sampling window length.
- [ ] If process CPU ratio is needed, check `com.sun.management.OperatingSystemMXBean` and `getProcessCpuTime()`.
- [ ] Calculate GC share as delta GC CPU / delta process CPU; do not mix cumulative counters with interval values.
- [ ] Calculate average GC cores as delta GC CPU / delta wall time when understanding parallelism is needed.
- [ ] Track `GarbageCollectorMXBean.getCollectionTime()` and `getCollectionCount()` separately.
- [ ] Use GC logs/JFR when analyzing pauses, phases, or latency.
- [ ] Compare across the same workload, JDK vendor/version, collector, and CPU quota.
- [ ] Do not treat this metric as proof of a memory leak or the sole cause of latency.

## References

- [Java SE 26 API: MemoryMXBean.getTotalGcCpuTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html#getTotalGcCpuTime())
- [Java SE 26 API: GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Java SE 26 API: com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html)
- [JDK 26 Release Notes: JDK-8368527 – Add an MXBeans method to query GC CPU time](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Java SE 26 Monitoring and Management Guide](https://docs.oracle.com/en/java/javase/26/management/java-se-monitoring-and-management-guide.pdf)
