# java.lang.management and the Platform MXBean Model

## 1. Monitoring the JVM with a Standard API

A running Java application needs to provide information to answer operational questions: how much heap remains, how the garbage collector is behaving, how many threads exist, which threads are waiting for a long time, how long the JVM has been running, and which version the runtime is using. The `java.lang.management` package provides a standard API to read many of these types of information directly inside the process.

At the center of the package is the **Platform MXBean**. These are management beans provided by the JVM, representing managed components such as memory, garbage collection, threads, class loading, runtime, and operating system. Applications obtain the beans via `ManagementFactory` instead of depending on the internal structure of a single JVM vendor.

The `java.lang.management` API and the basic Platform MXBeans were introduced in Java 5. They remain useful in modern Java for health diagnostics, metrics, troubleshooting, and JMX integration. Some extended methods and states were added in later versions; the lesson will note them where needed.

After this lesson, you will be able to:

- Obtain Platform MXBeans using `ManagementFactory`.
- Read heap, non-heap, memory pool, and garbage collector information.
- Track thread counts, thread states, and detect deadlocks.
- Read uptime, JVM information, class loading, and operating system data portably.
- Understand the Platform MBean Server and ObjectName.
- Design meaningful metrics, avoiding misinterpretation of cumulative figures or unsupported values.
- Distinguish the standard API from vendor-dependent extensions and deep profiling tools.

## 2. The Platform MXBean Model

The JVM exposes managed objects by functional group. `ManagementFactory` is the standard entry point:

```text
Java application
      |
      v
ManagementFactory
      |
      +--> MemoryMXBean
      |       +--> Heap / Non-heap MemoryUsage
      |
      +--> MemoryPoolMXBean[]
      |       +--> Usage / Peak / Collection usage
      |
      +--> GarbageCollectorMXBean[]
      |       +--> Collection count / time
      |
      +--> ThreadMXBean
      |       +--> Thread count / ThreadInfo / deadlock
      |
      +--> RuntimeMXBean
      +--> ClassLoadingMXBean
      +--> CompilationMXBean
      +--> OperatingSystemMXBean
      |
      v
Platform MBean Server (JMX)
      |
      v
JConsole / JMX client / monitoring integration
```

Some principles:

- MXBeans provide a management view, not an API to control every detail of the garbage collector or scheduler.
- Each MXBean may return data that is unsupported or meaningless on a specific runtime.
- The beans represent the same JVM; calling `ManagementFactory` does not create a new bean.
- Many beans are read-only from the application's perspective. Do not assume you can change JVM configuration through every MXBean.

## 3. ManagementFactory and the Main Beans

Commonly used accessor methods:

| Method | MXBean | Primary data |
| --- | --- | --- |
| `getMemoryMXBean()` | `MemoryMXBean` | Heap and non-heap |
| `getMemoryPoolMXBeans()` | `List<MemoryPoolMXBean>` | Individual memory pools |
| `getGarbageCollectorMXBeans()` | `List<GarbageCollectorMXBean>` | Garbage collectors |
| `getThreadMXBean()` | `ThreadMXBean` | Threads, CPU time, deadlock |
| `getRuntimeMXBean()` | `RuntimeMXBean` | Uptime, start time, JVM properties |
| `getClassLoadingMXBean()` | `ClassLoadingMXBean` | Number of loaded and unloaded classes |
| `getCompilationMXBean()` | `CompilationMXBean` | JIT compilation information if available |
| `getOperatingSystemMXBean()` | `OperatingSystemMXBean` | Operating system, architecture, available CPUs |
| `getPlatformMBeanServer()` | `MBeanServer` | Accessing platform MBeans via JMX |

Example of obtaining several beans:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();
ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();
RuntimeMXBean runtime =
        ManagementFactory.getRuntimeMXBean();
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();
```

The returned beans are entry points to the current JVM's information. You do not need to create a separate `MBeanServer` just to read the basic management APIs.

## 4. Reading Heap and Non-Heap with MemoryMXBean

`MemoryMXBean` provides two general regions:

- **Heap memory**: the region managing Java objects; the garbage collector reclaims objects that are no longer reachable.
- **Non-heap memory**: the region outside the heap according to the JVM memory management model, typically including class metadata and areas serving the runtime/JIT depending on the implementation.

Example:

```java
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.ManagementFactory;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.println("Heap used: " + heap.getUsed());
System.out.println("Heap committed: " + heap.getCommitted());
System.out.println("Heap max: " + heap.getMax());

System.out.println("Non-heap used: " + nonHeap.getUsed());
System.out.println("Non-heap committed: " + nonHeap.getCommitted());
System.out.println("Non-heap max: " + nonHeap.getMax());
```

The unit of `MemoryUsage` is bytes. In metrics or dashboards, you should convert to MiB/GiB and clearly state the unit.

### 4.1. Meaning of used, committed, and max

| Field | Meaning |
| --- | --- |
| `init` | Initial memory amount or initial hint; may be undefined |
| `used` | Capacity currently in use according to the pool's calculation |
| `committed` | Capacity the JVM has committed to be available for use |
| `max` | Maximum limit if determinable |

The fields do not have a simple relationship like `used = committed = max`. `committed` is usually greater than or equal to `used`; `max` may be greater than `committed` or undefined. A value of `-1` means the runtime does not provide the corresponding limit.

Do not use `max == -1` to conclude that the JVM has no memory limit. It only means the limit is not determined by the MXBean for the region under consideration.

### 4.2. Calculating Heap Utilization Ratio

Only calculate the ratio when `max` is a positive value:

```java
MemoryUsage heap = memory.getHeapMemoryUsage();
long max = heap.getMax();

if (max > 0L) {
    double usedPercent =
            100.0 * heap.getUsed() / (double) max;
    System.out.println("Heap used: " + usedPercent + "%");
} else {
    System.out.println("Heap max is not defined");
}
```

The ratio of heap used to max is a signal, not the sole conclusion about JVM health. You need to observe trends over time, heap growth rate, GC activity, allocation rate, and application latency.

## 5. MemoryPoolMXBean: Looking Deeper into Each Memory Region

`MemoryPoolMXBean` describes each memory pool exposed by the JVM. The names and number of pools depend on the implementation and garbage collector. A runtime may have pools for the young heap region, old heap region, metaspace, or code cache; the specific names are not a portable contract across JVMs.

Example of listing pools:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    MemoryUsage usage = pool.getUsage();
    if (usage != null) {
        System.out.println(
                pool.getName()
                + " used=" + usage.getUsed()
                + " committed=" + usage.getCommitted()
                + " max=" + usage.getMax());
    }
}
```

Notable methods:

- `getUsage()`: current usage of the pool.
- `getPeakUsage()`: highest usage since the JVM started or since the last peak reset.
- `resetPeakUsage()`: resets the peak if the pool supports it.
- `getCollectionUsage()`: usage after the most recent collection if the pool supports it and data is available.
- `isUsageThresholdSupported()`: indicates whether the pool supports a usage threshold.

Do not hard-code pool names such as `Eden Space` or `Old Gen` into critical logic. Pool names may change depending on the collector, vendor, or JDK version. Use `getName()` for display and controlled categorization.

### 5.1. Usage Thresholds and Notifications

Some pools support a usage threshold. Applications can check `isUsageThresholdSupported()` before calling `setUsageThreshold()`. A threshold is a mechanism for detecting a memory condition, not a tool to limit the heap or replace garbage collection.

Pools can emit notifications via JMX when the threshold is exceeded. Before deploying, check support, notification types, and monitoring overhead on the target collector/runtime.

Do not set a threshold too low and send an alert on every crossing. Use hysteresis, sampling, or deduplication at the monitoring layer to avoid continuous alerts when usage fluctuates around the threshold.

## 6. GarbageCollectorMXBean and GC Metrics

`GarbageCollectorMXBean` provides cumulative figures for each garbage collector:

- `getName()`: collector name.
- `getCollectionCount()`: number of collections recorded.
- `getCollectionTime()`: total collection time in milliseconds.
- `getMemoryPoolNames()`: the pools managed by the collector.

Example:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

for (GarbageCollectorMXBean gc : collectors) {
    System.out.println(
            gc.getName()
            + " count=" + gc.getCollectionCount()
            + " timeMs=" + gc.getCollectionTime());
}
```

A value of `-1` indicates the metric is unsupported or undefined. Count and time are cumulative numbers over the JVM's lifetime, not metrics for only the most recent interval.

### 6.1. Calculating GC Rate from Two Samples

To calculate GC activity over an interval, take two samples separated by a time interval:

```java
long countBefore = gc.getCollectionCount();
long timeBefore = gc.getCollectionTime();

// Chờ đến lần lấy mẫu tiếp theo ở tầng monitoring.

long countAfter = gc.getCollectionCount();
long timeAfter = gc.getCollectionTime();

if (countBefore >= 0L && countAfter >= countBefore) {
    long collectionsInInterval = countAfter - countBefore;
    System.out.println("Collections in interval: "
            + collectionsInInterval);
}

if (timeBefore >= 0L && timeAfter >= timeBefore) {
    long gcTimeInInterval = timeAfter - timeBefore;
    System.out.println("GC time in interval: "
            + gcTimeInInterval + " ms");
}
```

The waiting interval and sampling schedule are the responsibility of the metrics system. Do not put `Thread.sleep()` into business code just to measure GC.

`getCollectionTime()` is cumulative time reported by the implementation; it is not a pause-time histogram, does not fully reflect concurrent GC work, and does not replace latency data. To analyze pauses, allocation, and GC causes, use GC logs or Java Flight Recorder on a supporting JDK.

Do not call `System.gc()` as a periodic monitoring operation. A GC request may be ignored, cause a pause, or skew the behavior being observed.

## 7. ThreadMXBean: Tracking Thread Activity

`ThreadMXBean` provides JVM thread information:

- `getThreadCount()`: current number of threads.
- `getPeakThreadCount()`: highest number of threads since the JVM started or since the peak was reset.
- `getTotalStartedThreadCount()`: total number of threads created since the JVM started.
- `getDaemonThreadCount()`: current number of daemon threads.
- `getAllThreadIds()`: list of currently live thread IDs.
- `getThreadInfo()`: state information and stack traces by thread ID.

Example:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

System.out.println("Current: " + threads.getThreadCount());
System.out.println("Peak: " + threads.getPeakThreadCount());
System.out.println("Started: "
        + threads.getTotalStartedThreadCount());
System.out.println("Daemon: " + threads.getDaemonThreadCount());
```

These numbers help detect abnormal thread growth trends, thread leaks, or thread creation pressure. A large number of threads does not automatically mean a bug; it must be cross-checked against workload, thread pools, and actual states.

## 8. Reading ThreadInfo and Stack Traces

`ThreadInfo` describes a thread at the time of sampling, including its name, state, thread ID, lock being waited on, lock owner thread, and stack trace.

Example of retrieving thread information with a bounded stack depth:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();
long[] ids = threads.getAllThreadIds();
ThreadInfo[] infos = threads.getThreadInfo(ids, 20);

for (ThreadInfo info : infos) {
    if (info != null) {
        System.out.println(
                info.getThreadName()
                + " state=" + info.getThreadState());

        StackTraceElement[] stack = info.getStackTrace();
        for (int i = 0; i < stack.length; i++) {
            System.out.println("    at " + stack[i]);
        }
    }
}
```

A thread may terminate between retrieving the IDs and retrieving `ThreadInfo`; in that case, the corresponding element may be `null`. This is a point-in-time snapshot, not a continuous record of the thread's entire lifecycle.

Do not log stack traces of all threads at high frequency without evaluating the cost and volume. In production systems, you should usually sample based on events, thresholds, or controlled diagnostic actions.

## 9. Detecting Deadlocks

A deadlock occurs when threads wait on each other and none of them can make progress. `ThreadMXBean` provides deadlock detection APIs:

- `findMonitorDeadlockedThreads()` finds deadlock cycles involving intrinsic monitors (`synchronized`).
- `findDeadlockedThreads()` finds both monitors and ownable synchronizers if supported by the JVM.

Example compatible with the Java 5 API:

```java
long[] deadlocked = threads.findMonitorDeadlockedThreads();

if (deadlocked != null && deadlocked.length > 0) {
    ThreadInfo[] deadlockedInfo =
            threads.getThreadInfo(deadlocked, 20);

    for (ThreadInfo info : deadlockedInfo) {
        if (info != null) {
            System.out.println(
                    "Deadlocked: " + info.getThreadName());
        }
    }
}
```

`findDeadlockedThreads()` and the ability to inspect ownable synchronizers were added in Java 6. On modern JDKs, this API can be used to find a broader set of deadlocks; if Java 5 compatibility is required, use `findMonitorDeadlockedThreads()` and understand that it does not detect all synchronizer-based deadlocks.

Do not run deadlock scans continuously at an excessively high frequency. Run them on a diagnostic schedule or when there are signs that threads are hung.

## 10. Thread CPU Time

Some runtimes support measuring thread CPU time. Before using it, check:

- `isThreadCpuTimeSupported()`: whether the JVM supports measurement.
- `isThreadCpuTimeEnabled()`: whether the feature is currently enabled.
- `getThreadCpuTime(id)`: cumulative CPU time of the thread.

Example:

```java
if (threads.isThreadCpuTimeSupported()
        && threads.isThreadCpuTimeEnabled()) {
    long id = Thread.currentThread().getId();
    long cpuNanos = threads.getThreadCpuTime(id);

    if (cpuNanos >= 0L) {
        System.out.println("Thread CPU ns: " + cpuNanos);
    }
}
```

CPU time is not wall-clock time. A thread can exist for 10 seconds while using only 200 milliseconds of CPU because it spends most of its time waiting on I/O, locks, or the scheduler.

If CPU time is not yet enabled, the API to toggle it may require management permissions and incur overhead depending on the JVM. Do not automatically enable the feature on every request. Measure on the target runtime and enable it only when truly needed.

## 11. RuntimeMXBean: JVM Process Information

`RuntimeMXBean` provides:

- `getName()`: runtime identifier name, typically including PID and host information depending on the JVM.
- `getVmName()`, `getVmVendor()`, `getVmVersion()`: VM information.
- `getSpecName()`, `getSpecVersion()`, `getManagementSpecVersion()`: specification information.
- `getStartTime()`: JVM start time, in milliseconds since the epoch.
- `getUptime()`: how long the JVM has been running, in milliseconds.
- `getInputArguments()`: arguments passed to the JVM at startup.

Example:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.List;

RuntimeMXBean runtime =
        ManagementFactory.getRuntimeMXBean();

System.out.println("VM: " + runtime.getVmName());
System.out.println("Vendor: " + runtime.getVmVendor());
System.out.println("Version: " + runtime.getVmVersion());
System.out.println("Uptime ms: " + runtime.getUptime());
System.out.println("Start time: " + runtime.getStartTime());

List<String> vmArgs = runtime.getInputArguments();
System.out.println("JVM argument count: " + vmArgs.size());
```

Do not print all system properties or input arguments to public logs. They may contain internal paths, tokens, passwords, or sensitive configuration if the operations system passes secrets improperly.

## 12. ClassLoadingMXBean and CompilationMXBean

### 12.1. Class Loading

`ClassLoadingMXBean` reports:

- `getLoadedClassCount()`: number of classes currently loaded.
- `getTotalLoadedClassCount()`: total number of classes loaded since the JVM started.
- `getUnloadedClassCount()`: total number of classes unloaded.

Example:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

System.out.println("Loaded now: "
        + classes.getLoadedClassCount());
System.out.println("Loaded total: "
        + classes.getTotalLoadedClassCount());
System.out.println("Unloaded total: "
        + classes.getUnloadedClassCount());
```

A continuously increasing number of loaded classes can be a signal to investigate, but it is not enough to conclude a classloader leak. You need to observe classloaders, metaspace, deployment/reload behavior, and a heap dump when necessary.

### 12.2. JIT Compilation

`CompilationMXBean` provides the compiler name and total compilation time if the JVM supports time measurement:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();

if (compilation != null
        && compilation.isCompilationTimeMonitoringSupported()) {
    System.out.println(
            "Compilation time ms: "
            + compilation.getTotalCompilationTime());
}
```

Compilation time is a cumulative figure and is only provided if the implementation supports it. It is not the execution time of the entire application and does not directly tell you which method is slow.

## 13. OperatingSystemMXBean and Portability

`OperatingSystemMXBean` provides operating system information such as:

- Operating system name.
- Architecture.
- Version.
- Number of processors available to the JVM.

Example:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

OperatingSystemMXBean os =
        ManagementFactory.getOperatingSystemMXBean();

System.out.println("OS: " + os.getName());
System.out.println("Arch: " + os.getArch());
System.out.println("Version: " + os.getVersion());
System.out.println("Processors: " + os.getAvailableProcessors());
```

Do not confuse `getAvailableProcessors()` with the number of physical CPUs. The JVM may see a processor count limited by container or runtime configuration.

Metrics such as process CPU load, process CPU time, or memory footprint often reside in vendor/JDK-specific extension APIs or OS tools. Do not rely on internal `sun.*` packages or non-standard APIs as a portable foundation for an application.

## 14. Platform MBean Server and JMX

Platform MXBeans can be accessed through direct Java interfaces or through the Platform MBean Server. JMX uses `ObjectName` to identify each MBean.

Obtaining the MBean Server:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

You can query the object names of memory pools:

```java
import java.util.Set;
import javax.management.MalformedObjectNameException;
import javax.management.ObjectName;

Set<ObjectName> names;
try {
    names = server.queryNames(
            new ObjectName("java.lang:type=MemoryPool,*"),
            null);
} catch (MalformedObjectNameException e) {
    throw new IllegalStateException(e);
}

for (ObjectName name : names) {
    System.out.println(name);
}
```

Standard object names typically have the `java.lang` domain, for example:

| MXBean | Sample ObjectName |
| --- | --- |
| Memory | `java.lang:type=Memory` |
| Threading | `java.lang:type=Threading` |
| Runtime | `java.lang:type=Runtime` |
| Operating system | `java.lang:type=OperatingSystem` |
| Class loading | `java.lang:type=ClassLoading` |
| Garbage collector | `java.lang:type=GarbageCollector,name=...` |
| Memory pool | `java.lang:type=MemoryPool,name=...` |

Specific names may contain characters that require quoting or vary by pool/collector. When constructing a dynamic `ObjectName`, use the appropriate constructor or quoting API, not arbitrary string concatenation from untrusted data.

### 14.1. Local MBean Server and Remote JMX

`getPlatformMBeanServer()` provides in-process access to MBeans. It does not automatically open network ports or configure remote management.

Remote JMX requires a separate connector and configuration. If remote management is enabled in production, you must enable authentication, channel encryption, network access restrictions, and MBean read/write permission management. Do not expose an unauthenticated JMX port to a public network.

For monitoring systems, grant only the minimum required permissions. Most observation dashboards only need read access. Operations that can modify configuration or affect the runtime must be more strictly restricted.

## 15. Designing Meaningful Metrics and Alerts

MXBeans provide raw measurements. The observability system should convert them into metrics with clear names, units, labels, and semantics:

| Suggested metric | Source | Interpretation |
| --- | --- | --- |
| `jvm_memory_used_bytes` | `MemoryMXBean` / `MemoryPoolMXBean` | Memory in use |
| `jvm_memory_committed_bytes` | `MemoryUsage` | Memory committed by the JVM |
| `jvm_memory_max_bytes` | `MemoryUsage` | Limit if available; do not export negative numbers when undefined |
| `jvm_gc_collection_count_total` | `GarbageCollectorMXBean` | Cumulative counter |
| `jvm_gc_collection_time_ms_total` | `GarbageCollectorMXBean` | Cumulative time reported by the JVM |
| `jvm_threads_live` | `ThreadMXBean` | Current thread count |
| `jvm_threads_peak` | `ThreadMXBean` | Peak threads since reset or startup |
| `jvm_classes_loaded` | `ClassLoadingMXBean` | Number of loaded classes |
| `jvm_uptime_seconds` | `RuntimeMXBean` | Uptime |

Principles:

- Keep cumulative counters as counters; compute rates or deltas at the monitoring layer.
- Do not export `-1` as a real figure; mark the metric as unsupported or omit it.
- Do not use memory pool names as labels with uncontrolled cardinality if the runtime creates many distinct names.
- Use consistent units: bytes, milliseconds, or seconds.
- Alert based on trends and user impact, not just on a single sample.
- Correlate memory usage with latency, allocation, GC, and request health.

High heap usage after GC can be normal if the application holds many live objects. Conversely, low heap usage does not rule out native memory issues, thread leaks, or CPU saturation.

## 16. Safe Sampling Inside the Application

MXBeans can be read periodically by a monitoring component. Sampling should be decoupled from the request path:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;

public final class JvmMonitoring {
    public static final class JvmSnapshot {
        private final long heapUsed;
        private final long heapCommitted;
        private final int liveThreads;
        private final long uptimeMillis;

        public JvmSnapshot(
                long heapUsed,
                long heapCommitted,
                int liveThreads,
                long uptimeMillis) {
            this.heapUsed = heapUsed;
            this.heapCommitted = heapCommitted;
            this.liveThreads = liveThreads;
            this.uptimeMillis = uptimeMillis;
        }

        public long getHeapUsed() {
            return heapUsed;
        }

        public long getHeapCommitted() {
            return heapCommitted;
        }

        public int getLiveThreads() {
            return liveThreads;
        }

        public long getUptimeMillis() {
            return uptimeMillis;
        }
    }

    public static JvmSnapshot captureJvmSnapshot() {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();
        ThreadMXBean threads =
                ManagementFactory.getThreadMXBean();
        RuntimeMXBean runtime =
                ManagementFactory.getRuntimeMXBean();

        return new JvmSnapshot(
                heap.getUsed(),
                heap.getCommitted(),
                threads.getThreadCount(),
                runtime.getUptime());
    }
}
```

This is an example modeling a small snapshot. In real code, add imports and place the class/method in an appropriate service. Do not call heavy diagnostic APIs such as dumping all threads or scanning for deadlocks on every request.

MXBean reads do not produce a strictly transactionally consistent snapshot across all subsystems. Memory, threads, and uptime are read at slightly different moments. For operational dashboards, this small discrepancy is usually acceptable; do not use them as synchronization conditions for business logic.

## 17. Limitations and Overhead of Monitoring

Some operations have overhead or limitations:

- Reading a few counters is usually lightweight, but querying many threads and stack traces can incur significant cost.
- `getThreadInfo()` returns a snapshot; a thread can change state immediately after being read.
- Deadlock scans can be costly depending on the number of threads and lock structure.
- Memory pool names, pool count, and GC bean count depend on the JVM/collector.
- Some metrics return `-1`, `null`, or an unsupported state.
- Sampling too frequently can create substantial load and perturb the system.

Set the sampling interval according to your needs. General counters can be sampled more frequently; stack traces, deadlock scans, and diagnostic dumps should be triggered by thresholds or deliberate actions.

## 18. Platform MXBeans, JConsole, and Deep Tools

Platform MXBeans are suitable for metrics and basic diagnostics. Other tools can provide complementary perspectives:

- **JConsole**: observe memory, threads, class loading, and MBeans via JMX.
- **Java Flight Recorder (JFR)**: record runtime events, allocation, lock contention, GC, and CPU over time on a supporting JDK.
- **`jcmd`**: run JVM diagnostic commands to obtain deeper information during investigations.
- **GC logs**: analyze collection cycles, pauses, and collector behavior.

MXBeans do not replace a profiler or event recording. When you need to find allocation hot spots, CPU hot methods, or lock contention over time, use the appropriate specialized tool instead of inferring from a few counters.

## 19. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Treating `used` as total process memory | Heap/non-heap MXBeans do not include all native allocations | Combine OS/container metrics and native memory tools |
| Treating `max == -1` as unlimited | The value is simply undefined | Represent the metric as unsupported/unknown |
| Hard-coding memory pool names | Pool names depend on the JVM and collector | Enumerate beans and use names as metadata |
| Treating GC count/time as metrics for the current interval | They are cumulative counters | Compute the delta between two samples |
| Using GC time as exact pause time | The metric does not fully represent concurrent work and pause distribution | Use GC logs/JFR to analyze pauses |
| Concluding a thread leak solely from high thread count | Workload or pools may legitimately need many threads | Observe trends, stacks, and thread lifecycles |
| Ignoring `null` elements in ThreadInfo | A thread may terminate between two calls | Check for null before using |
| Using `findMonitorDeadlockedThreads()` to find all deadlocks | This API focuses on monitors | Use `findDeadlockedThreads()` on JDKs supporting ownable synchronizers |
| Printing all runtime arguments/properties | May expose secrets or internal information | Output only allowlisted fields |
| Assuming `getPlatformMBeanServer()` opens remote JMX | The API returns the in-process MBeanServer | Configure a separate remote connector and protect access |
| Using `sun.*` APIs or vendor extensions as portable standards | Implementation-dependent | Prefer `java.lang.management` and standard APIs |
| Taking stack traces/deadlock scans continuously | Increases overhead and perturbs the system | Sample on events or thresholds |

## 20. Self-Check Exercises

1. What is a Platform MXBean and what role does `ManagementFactory` play?
2. Distinguish `MemoryMXBean` from `MemoryPoolMXBean`.
3. Explain `used`, `committed`, `max`, and the `max == -1` case.
4. Why should memory pool names not be hard-coded?
5. What counters does `GarbageCollectorMXBean` provide?
6. Why do you need to compute the delta between two GC samples?
7. Distinguish wall-clock time from thread CPU time.
8. Write a snippet to retrieve thread count and peak thread count.
9. What information does `ThreadInfo` contain and why can it be null?
10. Distinguish `findMonitorDeadlockedThreads()` from `findDeadlockedThreads()`.
11. Name cases where JFR or GC logs should be used instead of MXBeans.
12. Does `getPlatformMBeanServer()` automatically enable remote JMX?
13. Why should all JVM input arguments not be output to logs?
14. Design heap, GC, and thread metrics with clear units and semantics.

## 21. Principles for Modern Java

- Use `ManagementFactory` and standard Platform MXBeans for basic JVM metrics.
- Monitor heap, non-heap, memory pools, GC, threads, class loading, and uptime as needed.
- Understand `used`, `committed`, `max`, cumulative counters, and unsupported values before building dashboards.
- Use deltas for GC count/time; do not confuse GC time with pause-time distribution.
- Inspect thread snapshots and deadlocks in a controlled manner; do not run heavy diagnostics on every request.
- Distinguish Java 5 APIs from APIs added later, such as ownable synchronizer deadlock detection from Java 6.
- Use the Platform MBean Server for in-process JMX access; protect the connector if remote JMX is enabled.
- Do not depend on internal packages or vendor extensions when portability is required.
- Use JFR, jcmd, and GC logs for deeper analysis beyond MXBeans.
- Do not put sensitive data from system properties or VM arguments into logs/metrics.

## References

- [Java SE 25 API – java.lang.management](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/package-summary.html) — management interface model and Platform MXBeans.
- [Java SE 25 API – ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html) — accessing platform management beans and MBean Server.
- [Java SE 25 API – MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html) — heap and non-heap memory.
- [Java SE 25 API – ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html) — thread metrics, thread info, and deadlock detection.
- [Java SE 25 API – GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html) — collection count and collection time.
- [Java SE 25 JMX Technology Documentation](https://docs.oracle.com/en/java/javase/25/jmx/) — MBean, ObjectName, and JMX management.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/) — recording and analyzing runtime events.
