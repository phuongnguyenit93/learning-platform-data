# GarbageCollectorMXBean and GC Counts and Timings

## 1. Garbage Collection Can Be Observed via JMX

The JVM manages the heap automatically and performs garbage collection (GC) when it needs to reclaim unused memory. An application should not rely on a specific GC call to control collection activity; instead, it can observe GC counts and timings published by the JVM via Java Management Extensions (JMX).

Java provides the `java.lang.management.GarbageCollectorMXBean` interface to read basic metrics for each garbage collector:

- Number of collections recorded.
- Cumulative total collection time, in milliseconds and approximate.
- The memory pools managed by the collector.
- Validity status of the MXBean.

These are low-query-cost management metrics, useful for tracking trends. They do not replace GC event logs or detailed pause analysis tools.

## 2. Position of GarbageCollectorMXBean in the Management API

`GarbageCollectorMXBean` belongs to the `java.lang.management` package and extends `MemoryManagerMXBean`. You can retrieve the active instances in the JVM with:

~~~java
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();
~~~

Related APIs:

| API | Role |
| --- | --- |
| `ManagementFactory` | Access the MXBeans of the current JVM |
| `GarbageCollectorMXBean` | GC count and time of a collector |
| `MemoryManagerMXBean` | General information about a memory manager |
| `MemoryPoolMXBean` | Information about individual memory pools |
| `RuntimeMXBean` | Runtime information such as JVM start time |

The Management API and GarbageCollectorMXBean have existed since Java 5, fitting the module scope and remaining maintained in modern Java.

## 3. Each MXBean Represents a Collector

A JVM may expose one or more GarbageCollectorMXBeans. Names and counts depend on the garbage collector, configuration, and JVM implementation.

Some runtimes separate collectors for different regions or heap generations. Other runtimes may expose collectors differently. Do not assume there are always exactly two MXBeans, and do not hard-code a vendor's collector names.

Iterate over the returned list instead of looking up a fixed name:

~~~java
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

for (GarbageCollectorMXBean collector : collectors) {
    System.out.println(collector.getName());
}
~~~

Collector names are useful for dashboards and logs, but they are implementation-dependent labels. When changing JDKs, GC configurations, or JVM vendors, names may change.

## 4. getCollectionCount(): Cumulative Collection Count

`getCollectionCount()` returns the total number of collections recorded by the collector. The value typically increases over the lifetime of the collector/JVM.

Special values:

- Zero means no collections have been recorded yet.
- A positive number is the number of collections recorded.
- `-1` means the implementation cannot determine or does not provide the metric.

Do not interpret `-1` as zero. Zero is a valid value; `-1` indicates the metric is unavailable.

Count does not tell you how many objects were freed, how many bytes were reclaimed, or how long the application paused. It is only the number of collections reported by the MXBean.

## 5. getCollectionTime(): Cumulative Collection Time

`getCollectionTime()` returns the approximate cumulative collection time, in milliseconds, recorded by the collector.

Special values:

- Zero can be valid, such as when duration is too short relative to millisecond resolution.
- A positive number represents the cumulative time reported by the implementation.
- `-1` indicates the time is undefined or unsupported.

This is an approximate time per the MXBean definition. Do not treat it as an exact measurement of application stop-the-world time, total CPU consumed by GC, or per-request latency.

## 6. Reading Count and Time Together

A basic snapshot should record the collector name, collection count, and cumulative time:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public final class GcMetrics {
    public static void printCurrent() {
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();

        for (GarbageCollectorMXBean collector : collectors) {
            String name = collector.getName();
            long count = collector.getCollectionCount();
            long timeMillis = collector.getCollectionTime();

            System.out.println(
                    "collector=" + name
                    + ", count=" + count
                    + ", timeMs=" + timeMillis);
        }
    }
}
~~~

Each call fetches the current figures of the MXBeans. If trends are needed, store timestamped snapshots and compute the difference between two samples rather than only printing cumulative values.

Do not assume the collector list always has the same number of elements throughout the JVM's lifetime. Monitoring code must accept an empty list or collectors appearing/disappearing according to the runtime.

## 7. Checking for Unavailable Metrics

Both count and time can return `-1`. Check each metric individually:

~~~java
long count = collector.getCollectionCount();
long timeMillis = collector.getCollectionTime();

if (count >= 0L) {
    reportCount(count);
} else {
    reportMetricUnavailable("collectionCount");
}

if (timeMillis >= 0L) {
    reportCollectionTime(timeMillis);
} else {
    reportMetricUnavailable("collectionTime");
}
~~~

One metric may be available while the other is unavailable. Do not infer the availability of time from count or vice versa.

When exporting to a metrics system, represent unavailable values with a missing/unknown state. Do not turn `-1` into zero because the dashboard will wrongly conclude that the collector has never run or took no time.

## 8. getMemoryPoolNames(): Which Pools Does a Collector Manage?

`getMemoryPoolNames()` returns the names of the memory pools managed by the memory manager/collector. This information helps relate collectors to pools on dashboards.

~~~java
for (GarbageCollectorMXBean collector :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println("collector=" + collector.getName());

    String[] poolNames = collector.getMemoryPoolNames();
    for (int i = 0; i < poolNames.length; i++) {
        System.out.println("  pool=" + poolNames[i]);
    }
}
~~~

Pool names are also implementation-dependent. Do not reliably infer heap generations or GC algorithms from string names alone. Use `MemoryPoolMXBean` to read pool usage when correlation is needed.

## 9. MXBeans Report Cumulative Figures, Not Interval Figures

Count and time are cumulative counters. For example, if at the first sample count is 40 and at the next it is 44, 4 new collections were recorded during that interval.

Similarly, if time increases from 320 ms to 390 ms, the collector recorded approximately 70 ms more collection time in the sampling interval.

To calculate a rate, at least two snapshots are needed. An absolute value like count=44 cannot tell how many GCs occurred in the past 10 seconds; you must take the difference between two timestamps.

## 10. Calculating Delta Count and Delta Time

Given two valid snapshots:

\[
\Delta count = count_{current} - count_{previous}
\]

\[
\Delta time = time_{current} - time_{previous}
\]

Only compute a delta when both values are non-negative and the current value is not less than the previous value. If a metric transitions from unavailable to available, or drops unexpectedly, take the current snapshot as the new baseline.

Do not emit negative deltas. Counters can reset due to a JVM restart or bean replacement; the monitor must detect such cases instead of reporting a negative GC rate.

## 11. Using System.nanoTime to Measure Sampling Intervals

Sampling timestamps should use `System.nanoTime()` to measure elapsed time. This clock is suitable for measuring durations because it is not affected by system clock adjustments like wall-clock time.

`System.nanoTime()` has existed since Java 5:

~~~java
long startedAt = System.nanoTime();

// Lấy snapshot đầu tiên, chờ khoảng giám sát, lấy snapshot tiếp theo.

long elapsedNanos = System.nanoTime() - startedAt;
double elapsedMillis = elapsedNanos / 1000000.0;
~~~

Do not use `System.currentTimeMillis()` to compute durations if avoidable; calendar time can jump when the system clock is synchronized or adjusted manually.

For remote monitors, capture the monotonic timestamp in the monitor process itself upon receiving each snapshot. Do not subtract nanoTime values from two different JVMs because the origin of nanoTime is not shared across processes.

## 12. Snapshot Model with Monotonic Timestamps

A snapshot object can hold values at the same point in time:

~~~java
final class GcSample {
    final String collectorName;
    final long collectionCount;
    final long collectionTimeMillis;
    final long sampledAtNanos;

    GcSample(String name, long count, long timeMillis,
             long sampledAtNanos) {
        this.collectorName = name;
        this.collectionCount = count;
        this.collectionTimeMillis = timeMillis;
        this.sampledAtNanos = sampledAtNanos;
    }
}

static List<GcSample> captureGcSamples() {
    long now = System.nanoTime();
    List<GcSample> samples = new ArrayList<GcSample>();

    for (GarbageCollectorMXBean collector :
            ManagementFactory.getGarbageCollectorMXBeans()) {
        if (collector.isValid()) {
            samples.add(new GcSample(
                    collector.getName(),
                    collector.getCollectionCount(),
                    collector.getCollectionTime(),
                    now));
        }
    }
    return samples;
}
~~~

This is a simple snapshot keyed by collector name. In a long-running monitor, if the name or set of beans changes, treat the new bean as a new baseline. If the runtime provides a stable bean identifier via JMX ObjectName, you can use that identifier to match snapshots; do not rely solely on display names when exact distinction is needed.

## 13. Calculating Average Collections per Minute

If the sampling interval is $T$ milliseconds long and the delta count is $C$, the reported rate is:

\[
collectionsPerMinute = \frac{C \times 60000}{T}
\]

For example: 6 collections in 30 seconds corresponds to about 12 collections per minute.

This is the rate over the observation interval, not a fixed forecast. The rate can vary with allocation rate, heap pressure, workload, collector configuration, and application state.

If the sampling interval is too short, figures can fluctuate sharply. Choose a window long enough for dashboard purposes while keeping raw data if spike analysis is needed.

## 14. Calculating Average Reported Time per Collection

If delta count is greater than zero and delta time is valid:

\[
averageReportedTime = \frac{\Delta time}{\Delta count}
\]

The result is the average collection time reported by the MXBean within the sampling window, in milliseconds/collection.

Do not compute it when delta count equals zero because division is meaningless. If delta time is unavailable, do not report a fake average of zero.

This is not application request latency and not necessarily average pause time. The metric name on the dashboard should clearly show that it is collector-reported time.

## 15. Handling Counter Decreases or Collector Changes

A monitor should not assume every snapshot can always be subtracted directly. Cases requiring a baseline reset:

- The JVM restarted so counters start over.
- A collector bean was replaced when configuration/runtime changed.
- Collector names or the set of collectors changed.
- Either the previous or current value is `-1`.
- The current counter is less than the previous counter.
- The sampling interval is invalid.

When such a case is detected, skip the delta for that window, record a rebaseline event, and start comparing from the new snapshot.

If the monitor connects to multiple JVMs, tag each snapshot with a process identity/instance ID. Do not mix counters from two processes just because they share the same collector name.

## 16. Do Not Mechanically Sum All Collectors

A JVM may have multiple collector MXBeans, such as collectors responsible for different heap regions. The sum of their counts is the sum of counts reported by each bean, which does not necessarily equal the number of JVM-wide GC cycles as operators understand it.

Similarly, summing the collection times of all beans does not automatically yield the total time the application was paused. How collectors measure time and the degree of overlap between activities depend on the implementation.

Recommendations:

- Display count/time per collector first.
- Explicitly document rules if a dashboard requires aggregation.
- Do not label an aggregate as "total pause" without an appropriate measurement definition.
- Cross-check with GC logs or event-level telemetry when actual pause times are needed.

## 17. Collection Time Is Not Exact Pause Time

`getCollectionTime()` is the approximate cumulative collection time reported by the collector. There is no guarantee that this metric equals the total time all application threads were stopped.

This is important for collectors with concurrent or parallel activity:

- Part of the GC work can run concurrently with the application.
- Processing phases may be implemented differently across JVMs.
- Reported time may not directly reflect user-perceived latency.
- Millisecond resolution can lose detail on very short collections.

To investigate latency spikes, use GC logs or per-event telemetry appropriate for the running JDK/collector. MXBeans are a trend signal, not a high-resolution pause measurement tool.

## 18. Example of Safe Delta Calculation

The following function illustrates checking counters and the sampling interval before computing rates:

~~~java
static void reportDelta(GcSample previous, GcSample current) {
    if (!previous.collectorName.equals(current.collectorName)) {
        reportRebaseline(current.collectorName);
        return;
    }

    long elapsedNanos =
            current.sampledAtNanos - previous.sampledAtNanos;
    if (elapsedNanos <= 0L) {
        reportInvalidSampleWindow();
        return;
    }

    long oldCount = previous.collectionCount;
    long newCount = current.collectionCount;
    if (oldCount < 0L || newCount < 0L || newCount < oldCount) {
        reportCountUnavailableOrReset();
        return;
    }

    long deltaCount = newCount - oldCount;
    double collectionsPerMinute =
            deltaCount * 60000000000.0 / elapsedNanos;

    long oldTime = previous.collectionTimeMillis;
    long newTime = current.collectionTimeMillis;
    if (oldTime >= 0L && newTime >= oldTime) {
        long deltaTime = newTime - oldTime;
        if (deltaCount > 0L) {
            double averageMs = (double) deltaTime / deltaCount;
            reportGcRate(collectionsPerMinute, averageMs);
        } else {
            reportGcRateWithoutAverage(collectionsPerMinute);
        }
    } else {
        reportGcRateWithoutTime(collectionsPerMinute);
    }
}
~~~

The `report...` functions are application dashboard/log integration points. The example intentionally avoids turning unavailable metrics into zero. In a real system, distinguish counter resets from unsupported metrics and attach process identity to avoid mismatching snapshots.

## 19. Polling and Monitoring Overhead

Periodic MXBean reads are generally lighter than collecting and parsing detailed logs, yet an appropriate cadence should still be maintained:

- Choose the sampling interval based on operational needs.
- Do not poll excessively just to make charts look smooth.
- Capture metrics in the same snapshot close together in time.
- Retain timestamp, process identity, and collector name.
- Avoid creating a new thread on every poll.
- Avoid logging a line for every query if it has no diagnostic value.

A monitor can use ScheduledExecutorService for periodic sampling. This API has existed since Java 5. Manage shutdown and handle exceptions so that a single error does not stop the entire sampling task.

## 20. Local JMX and Remote JMX

`ManagementFactory.getGarbageCollectorMXBeans()` reads MXBeans of the current JVM. When operating from a separate monitoring process, you can use JMX Remote to query the target JVM's MBean server if remote management has been configured.

With remote JMX:

- Clearly identify the JVM/instance being queried.
- Enable authentication and TLS for the remote JMX channel per supported runtime configuration.
- Restrict network access using bind addresses/firewalls.
- Grant read-only permission only for the MBeans needed by the monitor.
- Do not expose unauthenticated JMX ports on untrusted networks.

Do not send administrative credentials over unencrypted networks. Store credentials in the monitoring system's secret store, rotate them per policy, and do not put usernames/passwords in URLs or logs.

Do not enable remote JMX by opening arbitrary ports in production. Configuration and startup property names may vary by JDK; follow the deployed runtime's documentation and verify security policies before enabling.

## 21. Combining with Other Metrics to Find Root Causes

GC count/time alone is not enough to conclude a memory leak or insufficient heap. Cross-check with:

- Heap usage and memory pool usage.
- Object allocation rate if appropriate telemetry is available.
- Collection count and time per collector.
- GC logs according to the JDK version.
- Application throughput and latency.
- Request count, background load, and deployment/configuration change timestamps.

For example, rapidly rising count may come from a workload allocating many short-lived objects. If heap after GC rises continuously and does not return to a stable level, investigate retention/object references. Do not conclude a memory leak solely from increased GC counts.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `-1` as zero | Dashboard reports inaccurate metrics | Represent unavailable separately |
| Treating collection time as exact pause time | Misjudging latency | Use GC events/logs for pauses |
| Reading only one fixed-name collector | Missing other collectors | Iterate over the MXBean list |
| Summing counts of all collectors and calling it GC cycles | Wrong aggregate semantics | Report per bean, define aggregate rules |
| Summing times and calling it total application pause | May miscount concurrent/overlapping activity | Do not interpret as pause without basis |
| Comparing cumulative values between two JVMs | Mixing two different process counters | Attach process identity |
| Computing delta when counter decreases | Produces negative or meaningless rates | Rebaseline on counter reset |
| Dividing delta time by zero delta count | NaN/Infinity or wrong reporting | Compute average only when delta count > 0 |
| Using currentTimeMillis to measure intervals | Clock adjustments distort duration | Use nanoTime |
| Assuming count is number of objects freed | Wrong metric meaning | Count is only reported collections |
| Polling too aggressively | Increases overhead and noise | Choose cadence per need |
| Opening unprotected remote JMX | Exposes JVM management information | Authentication, TLS, and network restrictions |

## 23. Practice Exercises

**Exercise 1 — List collectors.** Call `ManagementFactory.getGarbageCollectorMXBeans()`, print name, count, time, and memory pool names. Run on two different JVM configurations and compare bean names/counts.

**Exercise 2 — Unavailable metrics.** Design a count/time export function that handles `-1` separately. Verify the dashboard does not turn unavailable into zero.

**Exercise 3 — Snapshot.** Create a snapshot class with collector name, count, time, and `System.nanoTime()`. Take two snapshots separated by an interval and compute the delta.

**Exercise 4 — Rate.** Calculate collections per minute from delta count and elapsed monotonic time. Test a window with zero collections and a window with multiple collections.

**Exercise 5 — Average time.** Calculate delta time/delta count when count increases. Handle zero delta count and unavailable collection time separately.

**Exercise 6 — Counter reset.** Simulate a JVM restart or counter decrease. Verify the monitor rebaselines instead of emitting a negative delta.

**Exercise 7 — Multiple collectors.** Run a JVM with multiple GC MXBeans. Display metrics per bean and explain why not to mechanically sum them into total pause.

**Exercise 8 — Remote monitoring.** Connect JMX from a monitor process to a secured test JVM. Verify only the monitor account has permission to read the required MBeans.

**Exercise 9 — Latency correlation.** Create an object-allocating workload, collect GC count/time along with heap usage and latency. Compare signals and avoid concluding a memory leak from a single metric.

## 24. Key Takeaways

- `GarbageCollectorMXBean` provides collection counts and timings per collector.
- `getCollectionCount()` is a cumulative collection counter; `-1` means undefined/unsupported.
- `getCollectionTime()` is an approximate cumulative collection time, in milliseconds; `-1` means the metric is unavailable.
- Zero is a valid value and differs from unavailable.
- Use two snapshots to calculate deltas; use `System.nanoTime()` to measure sampling intervals.
- Calculate rates only when counters are valid, non-decreasing, and the sampling duration is positive.
- Calculate average reported collection time only when delta count is greater than zero and delta time is valid.
- Collector names, counts, and memory pools depend on the implementation; do not hard-code specific names.
- Do not sum collectors and assume that equals GC cycles or total application pause.
- Collection time is not an exact measurement of stop-the-world pause or CPU time.
- Combine MXBeans with memory pool usage, GC logs, and latency to investigate issues.
- The JMX Management API and GarbageCollectorMXBean have existed since Java 5 and remain applicable in modern Java.
