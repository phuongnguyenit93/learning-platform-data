# Monitoring Overhead and Per-JVM Measurement Limitations

## 1. JVM Monitoring Always Has a Cost

JVM monitoring helps operations understand whether the heap is rising or falling, how garbage collection is behaving, whether thread counts are abnormal, and whether the process remains healthy. Java provides JMX and standard MXBeans to read many metrics for each JVM. These metrics are useful, yet collecting them is not free and cannot describe every detail of an application.

Every metric read can consume CPU, allocate objects, acquire internal locks, walk lists or thread stacks, transfer data via JMX, and serialize results. When scraping too frequently or collecting too much detail, the monitoring system itself can increase load, latency, and data volume.

The practical goal is to select a set of metrics sufficient to detect important changes, sample at an appropriate frequency, and understand the limits of each measurement. No single API or single number fully reflects the state of the JVM.

This lesson focuses on foundations that still apply in modern Java:

- The JMX platform MBean server and standard MXBeans.
- Gauges, counters, deltas, and calculating rates.
- Polling overhead, stack traces, JMX serialization, and exporting.
- Limitations of heap, non-heap, GC, and thread metrics.
- Differences between JVM, process, host, and container metrics.
- Thread CPU time and contention monitoring when supported by the runtime.
- JDK Flight Recorder on modern runtimes.
- Sampling frequency, cardinality, security, and verifying overhead.

The core management APIs have existed since earlier Java versions and remain present in modern JDKs. Vendor- or JDK-dependent extensions are clearly identified and are not treated as portable contracts.

## 2. What to Measure and at What Scope?

Before choosing MXBeans, define the operational question. A metric is only useful when you know what scope it represents:

| Scope | Examples | What the metric can answer |
| --- | --- | --- |
| JVM instance | Heap usage, GC count, thread count | How is a single Java process using resources? |
| OS process | Process CPU time, RSS | How much CPU or physical memory does the Java process occupy? |
| Host | CPU load, physical memory, disk I/O | What overall load is the machine running the JVM experiencing? |
| Container | CPU quota, memory limit, throttling | Under what container limits is the JVM operating? |
| Application | Request rate, latency, error rate, queue depth | What are users and business workflows experiencing? |
| Cluster/service | Availability, saturation, SLO | Is the entire service meeting operational targets? |

Standard MXBeans typically describe the JVM or managed aspects of the runtime. They do not automatically supply complete process, container, application, or cluster telemetry.

For example, free heap does not mean the process has plenty of RAM left; low process CPU does not mean request latency is good; low GC time does not prove the application is not I/O-bound. Pair JVM metrics with OS metrics and business metrics to explain causes.

## 3. JMX and Platform MXBeans

Java Management Extensions (JMX) provides a mechanism to manage and observe objects registered in an MBean server. `ManagementFactory` provides the standard MXBeans of the running JVM:

- `MemoryMXBean`: heap and non-heap memory usage.
- `MemoryPoolMXBean`: usage by memory pool.
- `GarbageCollectorMXBean`: reported collection counts and timings.
- `ThreadMXBean`: thread counts and certain thread measurements.
- `RuntimeMXBean`: runtime info, start time, and uptime.
- `ClassLoadingMXBean`: loaded, currently loaded, and unloaded class counts.
- `CompilationMXBean`: JIT compilation info if supported by the runtime.

Example of obtaining the MXBeans:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;
import java.lang.management.GarbageCollectorMXBean;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

System.out.println(
        "Heap used: " + memory.getHeapMemoryUsage().getUsed());

System.out.println(
        "Live threads: " + threads.getThreadCount());

for (int i = 0; i < collectors.size(); i++) {
    GarbageCollectorMXBean gc = collectors.get(i);
    System.out.println(
            gc.getName() + ": " + gc.getCollectionCount());
}
~~~

These calls read snapshots or counters from the JVM. Do not call all MXBeans repeatedly inside a business request. Create a controlled collection cycle, gather the needed values, and export them.

## 4. Gauges and Counters Have Different Interpretations

Gauge metrics describe a value at sampling time. For example:

- Current heap used.
- Current thread count.
- Currently loaded classes.
- Queue size at observation time.

Counter metrics typically increase cumulatively over the process lifetime. For example:

- Total reported GC collections.
- Total reported GC time.
- Total created threads.
- Uptime or total CPU time if provided by an extension.

Do not compute rates by mechanically dividing the current counter by uptime when you need the rate over the most recent interval. Store two snapshots with the same process identity and calculate the delta over time:

\[
rate = \frac{counter_{new} - counter_{old}}{time_{new} - time_{old}}
\]

If a counter decreases, the process may have restarted, JVM identity changed, or the counter no longer belongs to the same lifecycle. Discard that delta and initialize a new baseline. If the value is `-1`, the API is reporting undefined or unsupported; do not interpret it as an actual negative number.

## 5. Polling Overhead Depends on the Metric Type

Not all MXBean calls have the same cost. Reading a simple gauge is usually cheaper than fetching info for all threads along with stack traces. Cost also depends on the JVM, number of threads, number of memory pools, provider, call frequency, and export method.

Common sources of overhead:

1. Calling management APIs and capturing snapshots.
2. Iterating over bean, memory pool, or thread lists.
3. Allocating objects, maps, strings, and metric labels.
4. Capturing thread stack traces or lock information.
5. Serializing metrics into JMX responses, JSON, or exporter formats.
6. Sending metrics over the network and processing at the collector.
7. Generating additional logs or traces to explain metrics.
8. Contending for CPU, allocations, and locks with the application.

The more frequently you poll, the larger the cumulative cost. Choose a cadence based on incident detection goals and actual load; general heap metrics usually do not need to be sampled at the same frequency as short-term diagnostic events.

## 6. Separating Always-On Metrics from Deep Diagnostics

An easy-to-operate design has two tiers:

| Tier | Content | Frequency |
| --- | --- | --- |
| Always-on metrics | Heap, non-heap, GC counters, thread count, class count, uptime | Periodic, at an interval suited to load and SLOs |
| On-demand diagnostics | Thread dumps, stack traces, lock details, deep JFR recordings | When anomalies appear or during targeted investigations |

Do not capture a full thread dump or stack traces for every thread on every scrape. A JVM with thousands of threads can generate huge data volumes, costing CPU, allocations, serialization, and bandwidth.

Start with lightweight metrics to detect trends. When root-cause analysis is needed, trigger time-bounded diagnostics with controlled access permissions and record start/end timestamps to correlate with load.

## 7. Heap Usage Is Not Total Process Memory

`MemoryMXBean.getHeapMemoryUsage()` returns `MemoryUsage` for the heap:

- `init`: initial capacity requested or reported.
- `used`: amount of heap currently in use per runtime definition.
- `committed`: amount of heap memory the JVM has committed for use.
- `max`: maximum limit if determinable by the runtime; may be `-1`.

`used` is not the committed heap size. `committed` is also not the entire physical RAM occupied by the process. The heap is one region in process memory; the process also contains native memory, thread stacks, code cache, direct buffers, native libraries, and other runtime structures.

Example of reading heap and non-heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.println("Heap used/committed/max: "
        + heap.getUsed() + "/"
        + heap.getCommitted() + "/"
        + heap.getMax());

System.out.println("Non-heap used/committed/max: "
        + nonHeap.getUsed() + "/"
        + nonHeap.getCommitted() + "/"
        + nonHeap.getMax());
~~~

Do not add heap used and non-heap used together and call that RSS or process memory. Those two figures do not cover all native regions and do not have the same meaning as the OS resident set size.

## 8. Memory Pools Help Narrow Scope but Are Still Snapshots

`MemoryPoolMXBean` lets you inspect usage by pool provided by the JVM. Pool names and counts can change by collector, JDK, and heap configuration.

You can read the pool list:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (int i = 0; i < pools.size(); i++) {
    MemoryPoolMXBean pool = pools.get(i);
    MemoryUsage usage = pool.getUsage();

    if (usage != null) {
        System.out.println(
                pool.getName() + " used=" + usage.getUsed()
                + " committed=" + usage.getCommitted());
    }
}
~~~

A pool may not provide usage at certain times or may not support every threshold. Do not hardcode pool names as a stable contract across all collectors. Use bean names for display/identification in the current runtime, without tying business logic to a fixed pool list.

A pool snapshot is not an allocation history. It does not tell you which objects were allocated, which call sites hold objects, or which retention paths prevent GC reclamation.

## 9. Memory Thresholds and Notifications Have Limitations

Some `MemoryPoolMXBean` instances support usage thresholds or collection usage thresholds. Applications can check capabilities via the corresponding support methods and register notification listeners on `MemoryMXBean`.

Thresholds are useful for detecting a pool approaching its limit, but are not an exact predictor of when memory will run out:

- Not every pool supports thresholds.
- Thresholds are checked according to runtime/collector behavior and timing.
- Notifications may arrive after state has already changed.
- Thresholds do not prevent allocations from exceeding limits.
- Notification listeners also have overhead and require lifecycle management.

Do not enable thresholds on every pool by default. Choose meaningful pools, verify capabilities, set appropriate thresholds, and test with the actual collector. Handle errors when the runtime does not support the requested operation.

## 10. GC Count and GC Time Are Not Individual GC Latency

`GarbageCollectorMXBean` provides `getCollectionCount()` and `getCollectionTime()`:

- Collection count is the number of collections reported by the bean.
- Collection time is the estimated cumulative time for the collections managed by the bean.

These methods may return `-1` when the information is undefined. Collection time is typically a cumulative millisecond figure and may only be an estimate. It is not a pause-time histogram, does not tell when each pause started, and does not fully measure all concurrent collector work.

Example of computing deltas:

~~~java
long countNow = gc.getCollectionCount();
long timeNow = gc.getCollectionTime();

if (countPrevious >= 0 && countNow >= countPrevious
        && timeNow >= timePrevious) {

    long collections = countNow - countPrevious;
    long elapsedGcMillis = timeNow - timePrevious;

    System.out.println("Collections in interval: " + collections);
    System.out.println("Reported GC time delta: " + elapsedGcMillis);
}
~~~

Do not sum collection times of multiple beans and call the result the application's total pause time. Collectors may manage different phases or regions; meaning and reporting depend on the implementation. Use GC logs or JFR when analyzing pauses, concurrent phases, and detailed causes.

## 11. GC Metrics Do Not Explain Allocation or Retention Causes

Rapidly rising GC count may relate to high allocation rate, small heap, workload shifts, or collector behavior. However, looking only at count/time does not point to the object type or call site causing allocations.

Different questions require different tools:

- Allocation rate: measure object creation over time using appropriate events/profiling.
- Object retention: analyze heap dumps or object graphs when needed.
- Pause distribution: use GC events/logs or JFR.
- Promotion/old generation pressure: inspect collector-specific metrics and events.
- Leaks: observe trends across multiple load cycles and analyze reachable objects.

Heap dumps can be very large, causing significant I/O and pauses while containing sensitive data. Capture them only under diagnostic procedures with proper permissions, disk space, and secure storage.

## 12. Thread Count Is Cheaper Than Full Thread Inspection

`ThreadMXBean` provides gauges such as:

- `getThreadCount()`: number of live threads.
- `getPeakThreadCount()`: highest number of live threads since JVM startup or peak reset.
- `getDaemonThreadCount()`: number of live daemon threads.
- `getTotalStartedThreadCount()`: total number of threads created per the JVM counter.

These metrics are useful for tracking thread leaks, abnormal pool growth, or changing load. However, thread count does not tell what threads are doing, which resources they are waiting on, or how many requests are stalled.

Do not call `getAllThreadIds()` and fetch stack traces for all threads on every always-on metric cycle. When investigation is needed, bound frequency, stack depth, and thread scope; consider JDK diagnostic tools suited to the runtime.

## 13. Thread CPU Time Is an Optional Capability

`ThreadMXBean` may support measuring per-thread CPU time. Not every runtime supports it or enables it by default. Check capability first:

~~~java
ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    long threadId = Thread.currentThread().getId();
    long cpuNanos = threads.getThreadCpuTime(threadId);

    System.out.println("Thread CPU nanos: " + cpuNanos);
}
~~~

Enabling CPU-time monitoring can incur overhead and depends on runtime management permissions. Values may be `-1` if unavailable or unmeasurable. Check support status, measure cost before/after enabling, and avoid querying CPU time for every thread too frequently when thread counts are large.

A thread's CPU time is the CPU time charged to that thread, not wall-clock latency. A thread waiting on I/O for a long time can have high wall time yet low CPU time.

If multiple threads must be tracked, obtain the ID list and bound measurement scope. Do not call the method for every ID on every scrape without measuring cost:

~~~java
long[] ids = threads.getAllThreadIds();

for (int i = 0; i < ids.length; i++) {
    long cpuNanos = threads.getThreadCpuTime(ids[i]);

    if (cpuNanos >= 0) {
        // Ghi nhận theo thread trong một lần chẩn đoán có giới hạn.
    }
}
~~~

This snippet illustrates iterating over thread IDs; it does not recommend exporting every thread as an always-on metric. Thread IDs change across thread lifecycles and create many series if history is retained without bounds.

## 14. Thread Contention Monitoring and Lock Details

`ThreadMXBean` can support contention monitoring to measure time threads wait on monitors or synchronizers according to runtime capabilities. Before enabling, check `isThreadContentionMonitoringSupported()` and current status.

Contention measurements help find synchronization bottlenecks, yet enabling tracking can increase overhead. Furthermore, `ThreadInfo` and stack traces can be much more expensive than simple gauges. Do not pull full lock information at high frequency merely to build a detailed dashboard.

When investigating contention:

1. Record thread count, CPU, and application latency.
2. Capture a bounded ThreadInfo snapshot once signs appear.
3. Cross-check lock owners, waiting threads, and stack traces.
4. Repeat controlled snapshots to distinguish transient waiting from sustained bottlenecks.
5. Disable measurement mode if no longer needed and allowed by the runtime.

A thread dump is a point-in-time photograph. One snapshot does not prove a persistent deadlock; combine multiple data sources and timestamps.

## 15. Class Loading Metrics Do Not Measure Full Class Footprint

`ClassLoadingMXBean` provides the number of currently loaded classes, total loaded classes, and unloaded classes. These are trend indicators, useful when suspecting classloader leaks or abnormal dynamic class generation.

However, class count is not exact metadata size. The same number of classes can have different footprints depending on classes, constant pools, method metadata, classloaders, and the runtime. Do not infer how much Metaspace remains solely from class counts.

To investigate non-heap or Metaspace growth, combine memory pool metrics, classloader lifecycles, JFR, and appropriate diagnostic tools. Avoid attaching high-cardinality class names or classloader identities to metric labels.

Example of reading class loading counters:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

long loadedNow = classes.getLoadedClassCount();
long totalLoaded = classes.getTotalLoadedClassCount();
long unloaded = classes.getUnloadedClassCount();

System.out.println("Loaded now: " + loadedNow);
System.out.println("Total loaded: " + totalLoaded);
System.out.println("Unloaded: " + unloaded);
~~~

`getLoadedClassCount()` is a gauge; the other two values are cumulative counters over the JVM lifetime. Use deltas for counters and reset baselines when the process restarts.

## 16. CPU Metrics: Distinguishing Host Load from JVM CPU

Standard `OperatingSystemMXBean` provides some OS information, but capabilities and metric meanings depend on the platform. For example, system load average, when present, usually reflects OS load rather than the CPU percentage of the Java process alone.

Some JDKs provide extensions such as `com.sun.management.OperatingSystemMXBean` with process CPU time/load or memory information. This is not a portable Java SE API; methods, units, unavailable values, and behavior can change by JDK/vendor.

When using extensions:

- Verify the interface and methods exist on the target runtime.
- Explicitly document the metric source and unit.
- Handle unsupported or sentinel values.
- Do not treat system load average as process CPU.
- Cross-check with OS process/container metrics.

Do not calculate CPU percentage from a single snapshot. If cumulative process CPU time counters exist, compute deltas over time and normalize by logical CPUs or granted quota per the measurement platform's definition.

## 17. Containers Change How Resource Limits Are Understood

In container environments, a JVM may run under CPU quotas and memory limits. Visible logical CPUs, heap limits, native memory, and RSS can be influenced by runtime version, container awareness, and configuration.

A host-level metric may show the machine has plenty of free CPU while the container is already being throttled. Low heap usage also does not guarantee the process will not hit its memory limit because native memory and page cache can contribute toward container limits.

Collect separately:

- JVM heap/non-heap and GC.
- Process CPU time, RSS, and thread count from appropriate OS/container sources.
- Container CPU quota, throttling, and memory limit/current usage.
- Application latency, throughput, and error rate.

JMX MXBeans do not replace cgroup/container telemetry. Read each metric within its proper source scope to avoid wrongly concluding that the JVM "still has spare resources".

## 18. Sampling Creates Blind Spots

Metric polling only observes the instants when samples are taken. An event that occurs and finishes between two scrapes may never appear in gauges. For example, heap spikes and is reclaimed by GC before the next poll; a thread pool stalls for a few hundred milliseconds; a short pause occurs between two snapshots.

Sampling intervals must fit the question:

- Resource trend metrics: can use coarser intervals.
- Alerts needing fast detection: require shorter intervals while evaluating overhead.
- Short events and latency distributions: use appropriate events/histograms or tracing, not just polling gauges.
- Incident investigations: temporarily raise observability level and then revert to normal config.

Do not increase polling rates indefinitely to eliminate blind spots. Choose an appropriate event source if you need exact timestamps and distributions of a phenomenon.

## 19. Averages Hide Peaks and Distributions

A dashboard showing only averages can obscure tail latency, spikes, or a single misbehaving group of threads. For example, 20% average CPU over one minute does not rule out one core being saturated or a brief burst reaching 100%.

For distribution metrics, prefer histograms/percentiles produced from appropriate instrumentation. A single JMX gauge does not automatically produce request latency histograms. For GC pauses, use events/logs or JFR instead of inferring percentiles from cumulative collection time.

Do not compute percentiles from pre-aggregated averages. Retain histogram buckets or raw observations per telemetry design while controlling storage volume and cardinality.

## 20. JFR Adds Event-Level Diagnostics on Modern JDKs

Java Flight Recorder (JFR) provides event recording to investigate allocations, GC, thread scheduling, lock contention, I/O, and many other runtime activities depending on JDK version and recording configuration.

JFR fits when you need to understand what happened between MXBean polls. It can provide timelines and event details that gauges/counters lack. However, recording is not free: event volume, stack traces, thresholds, duration, and recording settings affect overhead and file size.

Controlled usage:

- Start with a recording configuration matched to the goal; avoid enabling every event at maximum detail.
- Use bounded duration and size.
- Enable stack traces only for events truly needing call-site attribution.
- Measure overhead on representative workloads.
- Protect recording files because they can contain class names, paths, request details, or sensitive data.
- Verify JFR availability and events on the target JDK/provider.

JFR is available in supported modern JDKs, though event capabilities and controls depend on the version. It is an event-based diagnostic tool, does not replace always-on metrics, and is not a Java 5 API.

## 21. Remote JMX Carries Operational and Security Risks

The platform MBean server can be accessed in-process; opening remote JMX adds an administrative surface. A client with permission to invoke MBean operations can read sensitive info or trigger actions impacting the runtime.

When remote management is needed:

- Expose only on a management network or controlled private endpoint.
- Enable authentication and TLS per JDK configuration.
- Use least-privilege accounts/permissions and separate read-only from mutating permissions.
- Restrict connection sources using network policies/firewalls.
- Do not open unauthenticated JMX on public interfaces.
- Manage credentials, certificates, and rotation.
- Audit administrative operations and monitor for anomalous access.

Do not put JMX passwords on the command line or in logs. Remote JMX configuration varies by JDK and deployment environment; consult target runtime documentation rather than copying outdated configurations that are no longer suitable.

## 22. Cardinality and Telemetry Data Volume

Metrics with labels like `jvm_id`, `pool`, and `collector` usually have moderate cardinality if the value set is controlled. Attaching user IDs, request IDs, session IDs, full URLs, or exception messages can cause time-series counts to explode.

High cardinality causes:

- Increased memory and CPU usage in agents, collectors, and backends.
- Increased network traffic and storage costs.
- Slower queries and harder-to-find key signals.
- Risk of putting personal data or secrets into telemetry.

Use stable labels with bounded value sets and put detailed IDs into controlled traces/logs instead of metric labels. Do not create a new time series for every request or every object.

## 23. Exporters Also Consume JVM Resources

A JMX exporter or telemetry agent running inside the JVM reads beans, converts ObjectNames to metrics, builds labels, serializes, and ships data. Cost depends on rule count, bean count, scrape frequency, label count, and how the exporter processes objects.

To reduce overhead:

- Collect only beans/attributes answering operational questions.
- Avoid overly broad wildcard rules and querying the entire MBean server.
- Limit stack traces, per-thread, and per-pool detail in always-on scrapes.
- Cache stable metadata if safely supported by the exporter.
- Set timeouts and backpressure on exports.
- Monitor the agent/exporter itself as part of the workload.
- Compare load with the exporter enabled vs. disabled in a test environment.

Do not run multiple agents collecting the same metric set without reason. Duplicate scrapes raise cost and can produce two data sources differing in names, units, or aggregation.

## 24. Measuring the Overhead of the Monitoring System Itself

To know whether monitoring causes impact, measure on a representative workload and compare under identical conditions:

1. Run a baseline without the collection mechanism under evaluation.
2. Enable basic metrics while keeping load and observation duration constant.
3. Incrementally enable costlier metric groups step by step.
4. Compare CPU, allocations, GC, throughput, and latency.
5. Increase thread/connection counts to test how cost scales.
6. Also check exporter, network, and backend costs if applicable.
7. Repeat enough times to avoid conclusions from random noise.

Do not look only at average CPU. Monitoring can increase allocations or tail latency while average CPU barely changes. Also do not assume zero overhead without measuring; impact depends on the JVM, collector, workload, and collection method.

## 25. Designing Collection Cadence by Risk Level

A practical setup can divide metrics into three groups:

| Group | Examples | Principle |
| --- | --- | --- |
| Basic | Heap/non-heap, GC counters, thread count, class count, uptime | Periodic collection, few labels, minimal object detail |
| Light diagnostics | Memory pools, thread CPU time if supported, process CPU extension | Selectively enabled, verify capability and overhead |
| Deep diagnostics | Thread stacks, contention details, JFR events, heap dumps | Incident-triggered, time- and permission-bounded |

Specific frequencies must be verified against the workload. A latency-sensitive service may require different intervals and tools than an hours-long batch job. Deep diagnostic metrics should not run continuously if cost and collected data are disproportionate to their benefit.

## 26. Interpreting Metrics by Trends and Correlation

A single number is rarely enough to conclude anything. For example:

- Heap used rising continuously after GC may suggest retention, though workload phase and heap dump/JFR comparison are needed before concluding a leak.
- Rising GC count with unchanged latency may be normal collector behavior.
- Rising thread count alongside queue depth and latency may suggest thread pool expansion or a thread leak.
- Low CPU with high latency may point to I/O, locks, or external dependencies.
- Rising non-heap alongside rising class count may relate to dynamic class loading, though it does not prove a classloader leak.

Correlate over time across JVM, process, container, and application metrics. Retain process start time or instance identity to distinguish restarts from counter resets. Clearly document units, metric types, sources, and scopes in dashboards.

## 27. Limitations to Document Clearly in Dashboards

Every metric should have a description so operators do not over-interpret it:

| Metric | Interpretation limit |
| --- | --- |
| Heap used | Heap snapshot, not RSS or total process memory |
| Non-heap used | Does not cover all native memory |
| GC collection count | May be unsupported; not pause latency counts |
| GC collection time | Approximate cumulative counter, not a pause histogram |
| Thread count | Does not indicate what threads are doing |
| Thread CPU time | May be unsupported; differs from wall-clock time |
| System load average | Usually host load, not process-specific CPU |
| Memory pool usage | Pool names/counts depend on JVM and collector |
| Class count | Not exact Metaspace size |
| JFR events | Depends on JDK, recording settings, and overhead |

Metrics lacking clear units or semantics easily lead to false alerts. Name metrics by unit—such as bytes, milliseconds, nanoseconds, count, or ratio—and clearly mark gauge/counter and bean source.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Polling all MXBeans at very high frequency | Increases overhead and data volume | Pick metrics by goal, measure cost |
| Capturing full thread dumps on every scrape | CPU, allocations, and network increase | Run diagnostics only on signals |
| Treating heap used as process memory | Misjudging container OOM risk | Measure RSS/native/container memory too |
| Treating GC time as pause time | Wrong conclusions about latency | Use GC events/logs or JFR |
| Dividing counter by uptime to infer current rate | Loses recent fluctuations | Compute deltas over intervals |
| Not handling counter resets | Produces negative rates or fake spikes | Use process identity and reset baseline |
| Treating `-1` as a valid figure | Wrong metric | Mark as unavailable |
| Treating system load as process CPU | Misdiagnosing scope | Use process metrics from appropriate sources |
| Hardcoding memory pool names | Breaks when changing collector/JDK | Discover runtime pools and handle dynamically |
| Enabling thread CPU/contention without measuring | Increases cost | Check capability, benchmark, enable only when needed |
| Attaching request IDs to metric labels | Cardinality explodes | Use traces/logs for detailed IDs |
| Opening unprotected remote JMX | Leaks info and admin control | Authentication, TLS, network isolation |
| Enabling all JFR events continuously | Increases file size and overhead | Targeted, duration- and size-bounded recordings |
| Treating monitoring as exact measurement | Ignores sampling blind spots | Combine events, traces, logs, and metrics |

## 29. Practice Exercise

A Java service running in a container has low heap usage, yet the process is repeatedly killed for hitting its memory limit. The dashboard only collects `MemoryMXBean.getHeapMemoryUsage()`, `GarbageCollectorMXBean.getCollectionTime()`, and `ThreadMXBean.getThreadCount()` every minute. The operations team concludes the JVM is not short on memory and GC has no issues.

**Questions:**

1. Why does low heap usage not prove the process has enough memory?
2. Which regions outside the heap can contribute to process memory?
3. Why are RSS and container memory limit/current usage metrics needed?
4. Is GC collection time total pause time?
5. What value can `getCollectionCount()` or `getCollectionTime()` return when unsupported?
6. Why should counter deltas be calculated per interval?
7. Can thread count explain contention?
8. When should ThreadInfo or stack traces be captured?
9. Why does thread CPU time require checking capability?
10. How does system load average differ from process CPU?
11. What information can JFR add that MXBean polling lacks?
12. Why must exporter overhead be measured?
13. What can a one-minute polling interval miss?
14. What measures must protect remote JMX?
15. Why must request IDs not be attached to metric labels?

### Guided Answers

1. Heap is only part of memory; native memory, thread stacks, direct buffers, and code/runtime data still consume resources.
2. Thread stacks, direct buffers, native libraries, code cache, and runtime metadata.
3. Containers can cap total process memory; host and JVM heap metrics do not fully describe those limits.
4. No. It is a reported/estimated cumulative time, not a pause histogram.
5. They can return `-1` when information is undefined or unsupported.
6. Deltas reflect changes within the measurement window and help detect growth rates.
7. No. Thread count does not indicate which monitors or locks threads are waiting on.
8. When always-on metrics suggest a bottleneck or targeted investigation is needed, with bounded frequency and depth.
9. The runtime may not support or enable it, and enabling measurement can incur overhead.
10. Load average usually reflects the host; process CPU measures the process's CPU time.
11. Event timelines such as GC, allocations, lock contention, and thread scheduling depending on JDK/config.
12. Exporters also read beans, build labels, serialize, and ship data, so they can affect workloads.
13. Heap spikes, short pauses, transient contention, or events finishing between two scrapes.
14. Authentication, TLS, network isolation, least privilege, and auditing.
15. Each request creates a new time series, rapidly inflating cardinality and backend cost.

## 30. JVM Monitoring Design Checklist

Before deploying dashboards and alerts, verify:

1. **Scope:** does the metric belong to JVM, process, host, container, or application?
2. **Source:** standard MXBean or vendor/JDK-dependent extension?
3. **Semantics:** gauge, counter, snapshot, or event?
4. **Unit:** bytes, milliseconds, nanoseconds, count, or ratio?
5. **Unavailable:** are `-1`, null, and unsupported capabilities handled?
6. **Counter reset:** are process identity and baseline resets handled after restarts?
7. **Memory:** are heap, non-heap, native, RSS, and container limits distinguished?
8. **GC:** is collection time avoided as a substitute for pause histograms?
9. **Threads:** is thread count distinguished from stack/lock inspection?
10. **Optional metrics:** are thread CPU/contention checked for support and overhead?
11. **Sampling:** is the interval suited to detection goals and load?
12. **Deep diagnostics:** are thread dumps/JFR/heap dumps triggered in a controlled manner?
13. **Cardinality:** are labels stable and bounded?
14. **Exporter:** is overhead measured and duplicate scraping avoided?
15. **Security:** does remote JMX have authentication, TLS, and network restrictions?
16. **Correlation:** do dashboards pair JVM with process/container/application metrics?
17. **Validation:** is monitoring benchmarked enabled vs. disabled on a representative workload?
18. **Operations:** is there a procedure to dial monitoring up/down during investigations and clean up afterward?

Per-JVM monitoring is an observation mechanism with limitations and costs. JMX/MXBeans provide a portable foundation for heap, GC, threads, class loading, and runtime, yet many values are snapshots or cumulative counters; some deeper measurements are only conditionally available and can be costly. Distinguish the JVM from the process/host/container, compute rates from deltas, use JFR or event tools for deep diagnostics, secure remote JMX, and measure the overhead of the monitoring system itself. The goal is data trustworthy enough for decisions without turning monitoring into a new source of load.
