# ManagementFactory and MXBeans for Memory, Threads, Classes, Compilation, and GC

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of `java.lang.management` and `ManagementFactory` in observing a running JVM.
- Distinguish platform MXBeans, MBean servers, and JMX clients; access MXBeans locally or via remote management connections.
- Read heap/non-heap usage, memory pools, peak usage, and collection usage.
- Configure memory thresholds when supported by a pool and receive notifications when thresholds are exceeded.
- Monitor thread counts, CPU time, stack snapshots, and detect deadlocks using `ThreadMXBean`.
- Track class loading/unloading and JIT compilation time with their respective MXBeans.
- Read collection count/time for each garbage collector and understand the limitations of those counters.
- Design a safe snapshot/metrics collector, avoiding overly aggressive polling or heavy overhead.
- Combine MXBeans with GC logs, JFR, heap dumps, thread dumps, and OS/container metrics to investigate runtime issues.

## 1. Management APIs in the JVM

Java provides the `java.lang.management` package so applications and management tools can query the state of the JVM. Standard management interfaces are called **platform MXBeans**. An MXBean is a type of MBean designed to represent Java data following JMX compatibility rules.

`ManagementFactory` is the factory class for obtaining the platform MXBeans and platform MBean server provided by the JVM.

Commonly used interfaces:

| MXBean | Primary Data |
|---|---|
| `MemoryMXBean` | Heap and non-heap memory usage, pending finalization count in JDKs that still have this API |
| `MemoryPoolMXBean` | Usage, peak, collection usage, and thresholds of individual memory pools |
| `MemoryManagerMXBean` | Memory managers and the pools they manage |
| `GarbageCollectorMXBean` | Collection count and collection time per collector |
| `ThreadMXBean` | Thread count, peak count, thread info, CPU time, contention, and deadlock detection |
| `ClassLoadingMXBean` | Currently loaded class count, total loaded classes, and unloaded class count |
| `CompilationMXBean` | Compiler name and total compilation time if supported by runtime |
| `RuntimeMXBean` | Uptime, start time, input arguments, and runtime properties |
| `OperatingSystemMXBean` | Available processors and system load average if supported by OS |

Some MXBeans represent a single instance in the JVM, such as `MemoryMXBean`, `ThreadMXBean`, and `ClassLoadingMXBean`. Others have multiple instances, such as `MemoryPoolMXBean` and `GarbageCollectorMXBean`.

### 1.1. Obtaining MXBeans via ManagementFactory

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.CompilationMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.ThreadMXBean;

public final class RuntimeOverview {
    public static void print() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();
        CompilationMXBean compiler = ManagementFactory.getCompilationMXBean();

        System.out.println("Heap: " + memory.getHeapMemoryUsage());
        System.out.println("Threads: " + threads.getThreadCount());
        System.out.println("Loaded classes: " + classes.getLoadedClassCount());
        System.out.println("Total loaded: " + classes.getTotalLoadedClassCount());

        if (compiler != null && compiler.isCompilationTimeMonitoringSupported()) {
            System.out.println("Compilation ms: " + compiler.getTotalCompilationTime());
        }

        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            System.out.println("Pool " + pool.getName() + ": " + pool.getUsage());
        }

        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC %s: count=%d, timeMs=%d%n",
                    gc.getName(), gc.getCollectionCount(), gc.getCollectionTime());
        }
    }
}
```

This is a simple snapshot. MXBeans return data at query time; different values are read at slightly different instants and do not form a JVM-wide consistent transaction.

### 1.2. Singletons and multiple instances

For singleton MXBeans, use the corresponding getter such as `getMemoryMXBean()` or `getThreadMXBean()`. For multi-instance MXBeans, use the list getters:

```java
ManagementFactory.getMemoryPoolMXBeans();
ManagementFactory.getMemoryManagerMXBeans();
ManagementFactory.getGarbageCollectorMXBeans();
```

Do not assume fixed pool or collector names across collectors/JDKs. For instance, G1 memory pool names may differ from Serial GC, Parallel GC, ZGC, or Shenandoah.

## 2. Platform MBean Server and ObjectName

MXBeans can be accessed directly through Java interfaces or via the JMX MBean server.

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
```

The platform MBean server registers platform MXBeans using `ObjectName`. Common standard ObjectNames:

| MXBean | Sample ObjectName |
|---|---|
| Memory | `java.lang:type=Memory` |
| Threading | `java.lang:type=Threading` |
| Class loading | `java.lang:type=ClassLoading` |
| Compilation | `java.lang:type=Compilation` |
| Garbage collector | `java.lang:type=GarbageCollector,name=...` |
| Memory pool | `java.lang:type=MemoryPool,name=...` |

Specific instance names are supplied by the runtime. When querying multiple collectors/pools, query using an `ObjectName` pattern or fetch names from MXBeans rather than manually assembling assumed collector name strings.

### 2.1. Querying local MBeans

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName pattern = new ObjectName("java.lang:type=GarbageCollector,name=*");

for (ObjectName name : server.queryNames(pattern, null)) {
    System.out.println(name);
}
```

The MBean server is useful when querying attributes, invoking operations, or building a generic management layer. For typical Java code, fetching the MXBean interface directly is usually cleaner and more type-safe.

### 2.2. Remote access

JMX remote allows a management tool to connect to another process's MBean server. The client can use `JMXConnector` and `ManagementFactory.newPlatformMXBeanProxy()` to create a proxy for a singleton platform MXBean.

Client-side example once a configured connection exists:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import javax.management.MBeanServerConnection;

MBeanServerConnection connection = /* obtained from JMXConnector */ null;
MemoryMXBean memory = ManagementFactory.newPlatformMXBeanProxy(
        connection,
        ManagementFactory.MEMORY_MXBEAN_NAME,
        MemoryMXBean.class);

System.out.println(memory.getHeapMemoryUsage());
```

The snippet above only illustrates creating a proxy; in real applications, `connection` must come from an active `JMXConnector` closed according to its lifecycle. For multi-instance MXBeans, the client must query `ObjectName` and create proxies for each matching instance.

Never expose a JMX remote endpoint to a public network without authentication, authorization, and transport encryption. JMX can allow reading sensitive runtime details or invoking operations that alter process state. Protect credentials, restrict network access, and grant least privilege.

## 3. MemoryMXBean: Heap and Non-Heap

`MemoryMXBean` provides two primary snapshots:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = bean.getHeapMemoryUsage();
MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

System.out.printf("Heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf("Non-heap used=%d committed=%d max=%d%n",
        nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
```

### 3.1. Meaning of MemoryUsage fields

| Field | Meaning |
|---|---|
| `init` | Initial size requested for the memory area; may be undefined |
| `used` | Amount of memory currently in use as defined by the memory pool/heap |
| `committed` | Amount of memory committed by the JVM and available for use |
| `max` | Maximum usable limit; may be undefined |

A value of `-1` means the runtime does not define or support that field. Do not convert `-1` to zero, as doing so distorts dashboards and calculations.

`used` is not the byte count of live objects surviving a full GC. Heap usage may include uncollected objects, allocated regions, and collector-specific differences. To evaluate the live set, observe after an appropriate collection or use heap analysis.

### 3.2. Heap and non-heap do not equal total process memory

Non-heap usage typically includes Metaspace, code cache, and certain runtime-managed regions as reported by the JVM. It does not fully account for all native allocations, direct buffers, JNI libraries, or RSS.

To investigate container memory, combine `MemoryMXBean` with NMT, `BufferPoolMXBean`, OS process metrics, and cgroup metrics.

### 3.3. Requesting GC

`MemoryMXBean.gc()` requests the JVM to perform garbage collection similarly to `System.gc()`. This is a best-effort request, does not guarantee a full collection or immediate reclamation of specific objects, and should not be called inside periodic monitoring loops.

## 4. MemoryPoolMXBean: Tracking Individual Pools

`MemoryPoolMXBean` represents a memory pool managed by the JVM. Pools may belong to heap or non-heap; pool counts and names depend on the collector, JDK, and implementation.

```java
for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    System.out.printf("name=%s type=%s usage=%s peak=%s collection=%s%n",
            pool.getName(),
            pool.getType(),
            pool.getUsage(),
            pool.getPeakUsage(),
            pool.getCollectionUsage());
}
```

Key methods:

- `getUsage()`: current pool usage.
- `getPeakUsage()`: peak usage since startup or last peak reset.
- `resetPeakUsage()`: resets peak if the pool supports this operation.
- `getCollectionUsage()`: usage after the most recent relevant collection for the pool, if supported.
- `getMemoryManagerNames()`: memory managers managing the pool.
- `isUsageThresholdSupported()` and `isCollectionUsageThresholdSupported()`: checks threshold support.

`getCollectionUsage()` may return `null` if the pool does not support it or has no data yet. Do not assume every pool supports collection usage or thresholds.

### 4.1. Usage threshold

A usage threshold is evaluated against a pool's current usage. If supported by the pool, a threshold can be set:

```java
for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        long thresholdBytes = 256L * 1024 * 1024;
        pool.setUsageThreshold(thresholdBytes);
        System.out.printf("Threshold enabled for %s%n", pool.getName());
    }
}
```

The threshold value must match the pool type and memory budget. A pool with `max == -1` may still support thresholds; set thresholds based on application policy rather than always computing from `max`.

When usage exceeds the threshold, the JVM may emit a memory notification. A notification is not a guarantee that `OutOfMemoryError` is imminent; it is a signal for monitoring systems to evaluate trends.

### 4.2. Collection usage threshold

A collection usage threshold checks usage after the most recent collection. It is useful for observing memory remaining after the collector has reclaimed what it could in that phase.

Only set it if `isCollectionUsageThresholdSupported()` returns `true`. This differs from the current usage threshold: a pool might hold high memory before GC and drop sharply afterward; or collection usage might remain high across many collections, suggesting a large live set.

## 5. Memory Notifications

`MemoryMXBean` is a notification emitter. When a supported threshold is exceeded, the JVM can emit notifications of types such as:

- `MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED`
- `MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED`

Example registering a listener:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryNotificationInfo;
import javax.management.Notification;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
NotificationEmitter emitter = (NotificationEmitter) memory;

NotificationListener listener = (Notification notification, Object handback) -> {
    String type = notification.getType();
    if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
            || MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
        CompositeData data = (CompositeData) notification.getUserData();
        MemoryNotificationInfo info = MemoryNotificationInfo.from(data);
        System.out.printf("Memory threshold: pool=%s usage=%s count=%d%n",
                info.getPoolName(), info.getUsage(), info.getCount());
    }
};

emitter.addNotificationListener(listener, null, null);
```

Registering a listener does not automatically set thresholds. The application must check pool capabilities and call `setUsageThreshold()` or `setCollectionUsageThreshold()` first.

In long-running applications, retain a reference to the listener so it can be properly removed when the component shuts down:

```java
emitter.removeNotificationListener(listener);
```

Notifications should be used to trigger alerts or capture additional snapshots. Avoid running heavy operations, heap dumps, or synchronous network calls directly inside the listener callback; offload work to a bounded executor.

## 6. ThreadMXBean: Thread Count, CPU Time, and Deadlocks

`ThreadMXBean` provides snapshots and measurements of threads managed by the JVM.

### 6.1. Thread counts

```java
ThreadMXBean threads = ManagementFactory.getThreadMXBean();

System.out.println("Current: " + threads.getThreadCount());
System.out.println("Peak: " + threads.getPeakThreadCount());
System.out.println("Started total: " + threads.getTotalStartedThreadCount());
```

- `getThreadCount()`: number of live threads managed by the JVM.
- `getPeakThreadCount()`: highest live thread count since JVM startup or peak reset.
- `getTotalStartedThreadCount()`: total number of threads created since JVM startup.
- `getDaemonThreadCount()`: number of live daemon threads.

These values help identify thread growth, but they do not count every OS thread in the process. Native libraries may create OS threads unattached to the JVM, which will not appear as Java threads in `ThreadMXBean`.

### 6.2. Thread IDs and ThreadInfo

```java
long[] ids = threads.getAllThreadIds();
ThreadInfo[] infos = threads.getThreadInfo(ids, 20);

for (ThreadInfo info : infos) {
    if (info != null) {
        System.out.printf("%s state=%s lock=%s owner=%s%n",
                info.getThreadName(),
                info.getThreadState(),
                info.getLockInfo(),
                info.getLockOwnerName());
    }
}
```

`ThreadInfo` is a snapshot at query time. A thread may terminate right afterward; a `null` element can indicate a thread ID no longer exists or has no info. `maxDepth` limits stack frames to reduce data volume.

### 6.3. CPU time

CPU time indicates the CPU time consumed by a thread, distinct from wall-clock time. Support and enablement of CPU-time monitoring depend on the JVM:

```java
if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    for (long id : threads.getAllThreadIds()) {
        long cpuNanos = threads.getThreadCpuTime(id);
        long userNanos = threads.getThreadUserTime(id);
        if (cpuNanos >= 0) {
            System.out.printf("thread=%d cpuMs=%.3f userMs=%.3f%n",
                    id, cpuNanos / 1_000_000.0, userNanos / 1_000_000.0);
        }
    }
}
```

`-1` means no data is available for that thread or measurement is unavailable. Enabling CPU-time monitoring may require appropriate permissions and incurs overhead; handle `SecurityException`/`UnsupportedOperationException` in restricted environments.

To compute CPU rate, take two snapshots for the same thread ID separated by an interval and divide the delta CPU time by the wall-clock interval. Do not compare cumulative values across two threads as if they were instantaneous CPU utilization.

### 6.4. Thread contention monitoring

`ThreadMXBean` can support contention monitoring to measure time threads spend blocked or waiting on monitors/synchronizers. Before enabling, check:

```java
if (threads.isThreadContentionMonitoringSupported()) {
    threads.setThreadContentionMonitoringEnabled(true);
}
```

Contended time/count can help locate lock contention, but it does not replace a profiler or method-level tracing. Enabling monitoring can increase overhead, especially when polled frequently on workloads with many threads.

### 6.5. Deadlock detection

```java
long[] deadlocked = threads.findDeadlockedThreads();
if (deadlocked != null) {
    ThreadInfo[] info = threads.getThreadInfo(deadlocked, true, true);
    for (ThreadInfo thread : info) {
        if (thread != null) {
            System.out.println(thread);
        }
    }
}
```

`findDeadlockedThreads()` detects deadlocks involving object monitors and ownable synchronizers if supported by the JVM. `findMonitorDeadlockedThreads()` checks only monitor deadlocks. A `null` result means no deadlock was detected at that snapshot; it does not prove the application cannot deadlock in the future.

## 7. ClassLoadingMXBean: Class Loading and Unloading

Rising class loading during startup and warm-up is normal. However, if loaded classes keep growing after every deploy, proxy generation, or plugin load, check class-loader lifecycles.

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();

System.out.println("Currently loaded: " + classes.getLoadedClassCount());
System.out.println("Total loaded: " + classes.getTotalLoadedClassCount());
System.out.println("Total unloaded: " + classes.getUnloadedClassCount());
```

Meaning:

- `getLoadedClassCount()`: number of classes currently considered loaded by the JVM.
- `getTotalLoadedClassCount()`: total classes loaded since the JVM started.
- `getUnloadedClassCount()`: total classes unloaded since the JVM started.
- `setVerbose(true)`: requests the VM to enable verbose class loading output if supported by the runtime.

An increasing loaded class count does not automatically mean a classloader leak. Track unloaded counts, class-loader counts, Metaspace, and heap roots together. Classes can only be unloaded when their corresponding class loader becomes reclaimable and runtime conditions allow it.

### 7.1. Signs of classloader retention

- `getLoadedClassCount()` increases across multiple deploy cycles and does not drop.
- `getUnloadedClassCount()` barely rises in workloads with plugin/class-loader lifecycles.
- Committed Metaspace grows continuously.
- Heap dumps show class loaders retained by static fields, thread context class loaders, `ThreadLocal`, or registries.

MXBeans provide high-level counters; identifying specific class loaders requires classloader statistics, heap dumps, or JFR/class-loading events.

## 8. CompilationMXBean: Tracking JIT Compilation

`CompilationMXBean` reports the compiler name and total compilation time if the JVM supports time monitoring.

```java
CompilationMXBean compilation = ManagementFactory.getCompilationMXBean();

if (compilation != null) {
    System.out.println("Compiler: " + compilation.getName());
    if (compilation.isCompilationTimeMonitoringSupported()) {
        System.out.println("Total compilation ms: " +
                compilation.getTotalCompilationTime());
    }
}
```

This is a cumulative counter. Take two snapshots to calculate the delta over a measurement window. It does not indicate which methods were compiled, which compilation levels were used, or whether the compilation queue is backed up.

For deeper JIT analysis, use JFR compiler events, appropriate compilation logs, or tools such as JITWatch depending on JDK/workflow. Do not leave verbose logging enabled permanently without assessing overhead and log volume.

## 9. GarbageCollectorMXBean: Collection Count and Time

Each `GarbageCollectorMXBean` represents a collector/GC manager exposed by the runtime.

```java
for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf("name=%s count=%d timeMs=%d pools=%s%n",
            gc.getName(),
            gc.getCollectionCount(),
            gc.getCollectionTime(),
            java.util.Arrays.toString(gc.getMemoryPoolNames()));
}
```

Key fields:

- `getName()`: collector name per runtime.
- `getCollectionCount()`: recorded collection count; may return `-1` if undefined.
- `getCollectionTime()`: total collection time in milliseconds; may return `-1` if undefined.
- `getMemoryPoolNames()`: names of the pools managed by this collector.

Counters are cumulative since JVM startup. To compute frequency, divide delta count by elapsed time. To estimate collection time ratio, divide delta collection time by the wall-clock interval, keeping in mind how the collector reports time and avoiding interpreting it as exact total pause time for every collector.

### 9.1. Why GC MXBeans do not replace GC logs

MXBeans provide summary figures; they do not provide full phase breakdowns, pause causes, before/after heap sizes, evacuation failures, or concurrent phase details.

A collector may have multiple phases or multiple MXBeans. Names and groupings differ across G1, Parallel, Serial, ZGC, Shenandoah, and JDK versions. Do not hard-code names like `G1 Young Generation` or `G1 Old Generation` as a universal contract.

### 9.2. `getLastGcInfo()` is an extension

Some HotSpot JDKs provide `com.sun.management.GarbageCollectorMXBean` in the `jdk.management` module, which adds `getLastGcInfo()` and extended GC details. This is not a method of the standard `java.lang.management.GarbageCollectorMXBean` interface; code using it depends on the extension/JDK.

If portability is required, use standard interfaces plus GC logging/JFR for deep data. If using extensions, check module, vendor, and runtime support before calling.

## 10. OperatingSystemMXBean and Process Data

`OperatingSystemMXBean` provides certain operating system details:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

OperatingSystemMXBean os = ManagementFactory.getOperatingSystemMXBean();
System.out.println("OS: " + os.getName());
System.out.println("Available processors: " + os.getAvailableProcessors());
System.out.println("System load average: " + os.getSystemLoadAverage());
```

`getSystemLoadAverage()` may return a negative value if unavailable. It is the platform's system load average, not the JVM's own CPU utilization.

Some JDKs provide the `com.sun.management.OperatingSystemMXBean` extension to read process CPU load, process CPU time, physical memory, and swap. These extensions are not part of the portable standard interface; check the target JDK before using them.

In containers, cross-check against cgroup CPU/memory metrics. `getAvailableProcessors()` may reflect CPUs detected by the JVM, but does not replace checking container runtime quotas/throttling.

## 11. RuntimeMXBean: JVM Process Information

`RuntimeMXBean` provides:

- `getStartTime()` and `getUptime()`.
- `getVmName()`, `getVmVendor()`, `getVmVersion()`.
- `getInputArguments()`.
- `getSystemProperties()`.

Example:

```java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
System.out.println("VM: " + runtime.getVmName() + " " + runtime.getVmVersion());
System.out.println("Uptime ms: " + runtime.getUptime());
System.out.println("Start time: " + runtime.getStartTime());
System.out.println("Input args: " + runtime.getInputArguments());
```

Input arguments and system properties may contain paths, tokens, or sensitive data if secrets were passed improperly. Never expose this entire output to logs or public monitoring endpoints. Export only needed fields and filter sensitive data.

## 12. Building a Combined Snapshot

In practice, applications export MXBean data as metrics for monitoring systems to scrape. Use stable metric names, keep units explicit, and avoid high-cardinality labels such as thread IDs or arbitrary class names.

Minimal snapshot example:

```java
import java.lang.management.*;
import java.util.List;

public final class JvmSnapshot {
    public static void print() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = memory.getHeapMemoryUsage();
        MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();

        System.out.printf("jvm_memory_heap_used_bytes %d%n", heap.getUsed());
        System.out.printf("jvm_memory_heap_committed_bytes %d%n", heap.getCommitted());
        System.out.printf("jvm_memory_nonheap_used_bytes %d%n", nonHeap.getUsed());
        System.out.printf("jvm_threads_live %d%n", threads.getThreadCount());
        System.out.printf("jvm_threads_peak %d%n", threads.getPeakThreadCount());
        System.out.printf("jvm_classes_loaded %d%n", classes.getLoadedClassCount());
        System.out.printf("jvm_classes_unloaded_total %d%n", classes.getUnloadedClassCount());

        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        for (GarbageCollectorMXBean gc : collectors) {
            System.out.printf("jvm_gc_collection_count{collector=\"%s\"} %d%n",
                    gc.getName(), gc.getCollectionCount());
            System.out.printf("jvm_gc_collection_time_ms_total{collector=\"%s\"} %d%n",
                    gc.getName(), gc.getCollectionTime());
        }
    }
}
```

This example only illustrates metric mapping; a production exporter must escape labels per format, handle `-1` values, control cardinality, and ensure outputs do not interleave across scrapes.

### 12.1. Counters and gauges

- Gauge: values that can rise or fall, such as heap used, live thread count, or currently loaded class count.
- Counter: cumulative values such as total started threads, total loaded/unloaded classes, or GC collection count/time.

Do not expose cumulative counters as gauges if the metrics backend needs rate calculations. For counters, the backend can compute `rate()`/deltas over time.

### 12.2. Units and undefined values

Use clear suffixes such as `_bytes`, `_seconds`, `_milliseconds`, or `_total`. Normalize units before exporting. If an MXBean returns `-1`, emit an unsupported/missing state or omit the metric per exporter convention; do not emit zero because zero means measured with zero activity.

## 13. Polling Frequency and Overhead

MXBeans are convenient, not free. Cost depends on the method, JDK, thread/pool counts, and snapshot depth.

Recommendations:

- Poll memory, thread counts, class counts, and GC counters at a moderate interval, e.g., a few seconds to tens of seconds depending on need.
- Do not call `getThreadInfo()` for all threads with full stacks too frequently.
- Enable CPU-time or contention monitoring only when needed and after measuring overhead.
- Do not call `MemoryMXBean.gc()` inside a metrics scraper.
- Do not spawn a new thread per scrape; use a scheduler with a clear lifecycle.
- Do not run heap dumps or heavy diagnostic commands inside MXBean notification listeners.
- Use JFR or profilers for deep analysis instead of continuously polling every API.

MXBean snapshots are not consistent transactions. When precise correlation is required, attach timestamps to each snapshot and cross-check with JFR/GC logs.

## 14. Security and Access Control

Local MXBean access can typically be used directly within the process. Remote JMX requires configuring endpoints, authentication, authorization, and transport security per deployment.

Principles:

- Never open unauthenticated remote JMX ports to the Internet or untrusted networks.
- Use TLS and credential rotation per organizational policy.
- Restrict read/invoke privileges by operational role.
- Do not expose unfiltered system properties/input arguments.
- Protect JFR recordings, thread dumps, and heap dumps because they may contain sensitive data.
- Close `JMXConnector` and remove notification listeners when components shut down.

## 15. Combining MXBeans with Diagnostic Tools

| Signal from MXBean | Complementary Tool | Investigation Question |
|---|---|---|
| High heap used or collection usage | GC log, heap dump, JFR | Large live set, allocation churn, or leak? |
| Non-heap/Metaspace growing | NMT, class loading stats, heap dump | Which class loaders are being retained? |
| Thread count rising steadily | Thread dump, JFR, OS thread metrics | Unbounded thread pool, thread leak, or native threads? |
| CPU time concentrated in a few threads | JFR, async/native profiler | Which methods or native calls consume CPU? |
| Deadlock detected | Thread dump and lock graph | Which threads hold which locks and wait on which locks? |
| Loaded classes rising, unloaded flat | Classloader statistics, heap dump | Where are class loaders still reachable from? |
| Compilation time surging | JFR compiler events, compilation log | Warm-up, deoptimization, or compile churn? |
| GC collection time rising | GC log, safepoint log, JFR | Which pauses are long, what concurrent work consumes CPU? |

### 15.1. MXBeans and JFR

MXBeans suit high-level metrics and periodic snapshots. JFR suits event timelines, allocations, thread scheduling, CPU samples, GC phases, and compiler activity. Both complement each other:

- MXBeans show state/counters at scrape time.
- JFR explains activity occurring over a time interval.
- GC logs provide collection sequences and phase details.
- Thread dumps provide stack/lock snapshots.
- Heap dumps provide the object graph and retention.

## 16. Workflow for Building JVM Monitoring with MXBeans

1. **Choose the operational questions:** memory pressure, thread growth, classloader retention, JIT warm-up, or GC overhead.
2. **Select appropriate MXBeans:** Memory/Pool, Thread, ClassLoading, Compilation, or GarbageCollector.
3. **Verify capabilities:** threshold support, CPU-time support, contention support, and `-1`/`null` values.
4. **Choose metric types:** gauge or counter; define stable names and units.
5. **Choose scrape interval:** frequent enough to catch trends without creating noticeable overhead.
6. **Set thresholds deliberately:** only on supporting pools with a clear notification-handling policy.
7. **Secure JMX:** restrict privileges and secure remote endpoints.
8. **Attach timestamps/runtime identity:** JDK version, collector, and process start time ensure proper comparison.
9. **Create dashboards/alerts:** alert on trends and multiple signals, avoiding single isolated snapshots.
10. **Investigate deeply when needed:** use GC logs, JFR, thread dumps, heap dumps, NMT, or OS metrics.
11. **Measure overhead:** check CPU, allocations, and scrape latency after enabling the exporter.
12. **Manage lifecycle closure:** stop schedulers, remove listeners, and close remote connectors on application shutdown.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| MXBean is a full profiler | MXBeans provide snapshots/counters; profilers/JFR explain deeper execution behavior |
| `MemoryMXBean` heap usage is the live set | Usage may include uncollected objects; GC context or heap analysis is needed |
| Non-heap equals total native memory | Non-heap does not cover all direct buffers/JNI/native allocations/RSS |
| Every memory pool supports thresholds | Must check `isUsageThresholdSupported()` and collection-threshold support |
| `max == -1` means the pool uses no memory | `-1` means the maximum value is undefined |
| GC count/time are always non-negative | The runtime may return `-1` when undefined or unsupported |
| GC MXBeans show per-phase pauses | Use GC logs/JFR to inspect phases and pause details |
| Thread count covers every OS thread | Unattached native threads may not appear in ThreadMXBean |
| A `RUNNABLE` thread is definitely using CPU | It may be in a native call or waiting on the OS; cross-check CPU/stacks |
| `getThreadCpuTime()` is instantaneous CPU utilization | It is a cumulative counter; take deltas over time |
| Rising loaded classes definitely indicates a leak | Cross-check unload counts, class loader lifecycles, and Metaspace |
| Compilation time tells which methods were JIT-compiled | It is total time only; use JFR/compiler logs for method-level analysis |
| Calling `MemoryMXBean.gc()` is how to take a clean snapshot | It is a best-effort GC request that can impact the workload |
| Remote JMX is just a read-only metrics endpoint | JMX can expose sensitive data and management operations; it must be secured |

## 18. Post-Lesson Self-Check

1. What categories of platform MXBeans does `ManagementFactory` provide?
2. Distinguish singleton MXBeans from multi-instance MXBeans.
3. What fields does `MemoryUsage` have, and what does `-1` indicate?
4. Why is heap usage not synonymous with live set, and non-heap not synonymous with total native memory?
5. How does a usage threshold differ from a collection usage threshold?
6. When does `MemoryPoolMXBean` disallow setting a threshold?
7. What metrics can `ThreadMXBean` provide regarding threads and CPU time?
8. Why must you compute deltas of CPU time instead of reading a single snapshot to infer utilization?
9. How does `findDeadlockedThreads()` differ from `findMonitorDeadlockedThreads()`?
10. How does `ClassLoadingMXBean` help identify classloader retention?
11. What detailed JIT information can `CompilationMXBean` not provide?
12. Why does `GarbageCollectorMXBean` not replace GC logs and JFR?
13. When should `com.sun.management` extensions be used instead of standard interfaces?
14. What precautions are required before opening remote JMX?
15. Why should you avoid capturing full stacks for all threads at high frequency?

## References

- [Java SE 27 API: `ManagementFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE 27 API: `MemoryMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 27 API: `MemoryPoolMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Java SE 27 API: `ThreadMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 27 API: `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Java Management Extensions (JMX) Technology](https://docs.oracle.com/en/java/javase/27/management/java-management-extensions-jmx-technology.html)

## Key Takeaways

`ManagementFactory` exposes platform MXBeans to observe the JVM via standard interfaces: `MemoryMXBean`/`MemoryPoolMXBean` for heap, non-heap, and pool thresholds; `ThreadMXBean` for threads, CPU time, contention, and deadlocks; `ClassLoadingMXBean` for loaded/unloaded classes; `CompilationMXBean` for total compilation time; and `GarbageCollectorMXBean` for collection counts/times. MXBeans return snapshots/counters and may yield `-1`, `null`, or unsupported capabilities; pool/collector names depend on JDK and collector. Check capabilities before using thresholds or CPU monitoring, compute deltas for counters, keep units and cardinality stable, poll at moderate frequencies, and secure remote JMX. Use MXBeans for high-level monitoring, then combine GC logs, JFR, thread dumps, heap dumps, NMT, and OS/container metrics when deeper root-cause analysis is needed.
