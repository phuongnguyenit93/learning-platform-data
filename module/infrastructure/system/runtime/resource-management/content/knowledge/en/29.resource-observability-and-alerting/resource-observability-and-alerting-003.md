# Measuring CPU, Heap, Non-Heap, RSS, and Allocation Rate

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation lifecycles, set timeouts, and bound load; and monitor JVM/container metrics to resolve bottlenecks or leaks. To understand where a service is consuming resources, you need to observe multiple layers simultaneously: process and container CPU, JVM heap, non-heap regions, process resident memory (RSS), cgroup memory, and object allocation rate.

No single metric represents all memory or CPU pressure. Free heap does not mean the container has free memory; rising RSS does not necessarily mean a heap leak; low host CPU does not mean the container is not throttled. This lesson explains what each metric means, how to collect it, how to combine them into dashboards, and how to use trends to detect saturation or leaks.

## 1. Why Measure Multiple Layers?

The JVM runs inside an OS process and typically inside a container. Each layer has a different measurement scope:

```text
Host / node
  |-- CPU, memory, kernel, file handles
  |
  +-- Container / cgroup
  |     |-- CPU quota and throttling
  |     |-- memory.current / memory.max
  |     |-- pids and other cgroup limits
  |
  +-- JVM process
        |-- CPU time and RSS
        |-- Heap pools and GC
        |-- Non-heap pools
        |-- Direct buffers / native memory
        |-- Allocation rate and threads
```

For example, `-Xmx2g` caps Java heap at 2 GiB, but the process also needs metaspace, code cache, thread stacks, direct buffers, native libraries, and memory mappings. If the container memory limit is 2.5 GiB, setting heap max to 2 GiB is not necessarily safe.

## 2. Distinguishing Memory Concepts

| Metric/Concept | Meaning | Scope |
|---|---|---|
| Heap used | Heap currently reported as used by the JVM | JVM heap pools |
| Heap committed | Heap committed by the JVM / usable without expanding | JVM heap |
| Heap max | Maximum heap the JVM can use per config/runtime | JVM heap |
| Non-heap used | Non-heap memory pools such as Metaspace and Code Cache | JVM management pools |
| Direct buffer capacity | Capacity of direct buffers managed via buffer pools | Buffer pools; not all native memory |
| RSS | Memory pages of the process currently resident in RAM | OS process |
| cgroup `memory.current` | Memory currently charged to the cgroup | Container/cgroup |
| Allocation rate | Object bytes allocated per unit of time | JVM/application |

Do not directly add heap used, non-heap used, direct buffer capacity, and RSS into a single total: they can overlap or measure different concepts. RSS counts resident pages of the process, while heap/pool metrics reflect the JVM's management view.

## 3. Measuring CPU: Process Time vs. System CPU

CPU utilization can be observed at multiple scopes:

- Host CPU: how busy the entire node is.
- Container CPU: CPU time consumed by the cgroup compared to quota or period.
- Process CPU: cumulative CPU time consumed by the JVM process.
- Thread CPU: per-thread CPU time if supported by the JVM/OS.

Process CPU time is the actual CPU time granted to the process's threads; it is not elapsed wall-clock time. If a process uses an average of 2 cores for 10 seconds, it accumulates roughly 20 CPU-seconds.

### Calculating CPU Utilization from Process CPU Time

Take two samples separated by a wall-time interval:

\[
CPU_{cores} = \frac{\Delta processCpuTime}{\Delta wallTime}
\]

This is the average number of cores used by the process during the interval. For percentage relative to `N` logical processors:

\[
CPU_{machine}\% = 100 \times \frac{CPU_{cores}}{N}
\]

For example, a process using 1.5 CPU-seconds in one second consumes an average of 1.5 cores. On a machine with 8 logical processors, the machine-normalized ratio is roughly 18.75%.

### Java Sample: Process CPU

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

OperatingSystemMXBean os = ManagementFactory.getPlatformMXBean(
    OperatingSystemMXBean.class);

if (os != null) {
    // Both previous* variables are sampler state, initialized to -1.
    long cpuNow = os.getProcessCpuTime();
    long wallNow = System.nanoTime();

    if (previousCpu >= 0 && cpuNow >= previousCpu
            && wallNow > previousWall) {
        double cpuCores = (cpuNow - previousCpu)
            / (double) (wallNow - previousWall);
        int processors = os.getAvailableProcessors();
        double machinePercent = 100.0 * cpuCores / processors;
        System.out.printf("process_cpu_cores=%.3f machine_percent=%.1f%%%n",
            cpuCores, machinePercent);
    }
    previousCpu = cpuNow;
    previousWall = wallNow;
}
```

`com.sun.management.OperatingSystemMXBean` is a HotSpot/OpenJDK extension; not every method is portable across all JVMs. `getProcessCpuTime()` may return a negative value if unsupported. `getAvailableProcessors()` may reflect container quota depending on JDK/runtime version and configuration; verify in the deployment environment before using it as a denominator.

This snippet is the body of a sampler holding two state fields, `previousCpu` and `previousWall`, invoked periodically by a scheduler/metrics library. Initialize both to `-1`; the first call only stores the sample, and subsequent calls compute the delta. Do not sleep on request threads. Use `System.nanoTime()` to compute the elapsed interval.

## 4. Container CPU and Throttling

In containers, CPU quota can limit how much CPU the process is allowed to use even when the host has many free cores. Inspect cgroup metrics instead of looking only at host CPU.

On cgroup v2, common files are:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
```

`cpu.max` has the format `quota period`; the value `max` in the quota field indicates no quota is set at that level. The quota core count is approximately `quota / period` when quota is finite.

`cpu.stat` typically contains `usage_usec`, `user_usec`, `system_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec`. These are cumulative counters, so take deltas between scrapes.

CPU cores from cgroup:

\[
CPU_{cores} = \frac{\Delta usage_{usec}}{\Delta wall_{usec}}
\]

Percentage relative to quota:

\[
CPU_{quota}\% = 100 \times \frac{CPU_{cores}}{quota/period}
\]

On cgroup v1, corresponding files are typically `cpuacct.usage`, `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat`; paths depend on hierarchy/mounts.

### Recognizing Throttling

Rising `nr_throttled` means CPU scheduling periods were throttled due to quota. Rising `throttled_usec` reports throttled duration as accounted by the kernel. Track deltas and throttled-period ratios alongside CPU usage, run queue, request latency, and throughput.

CPU utilization at 60% of quota can still suffer throttling if load arrives in bursts within individual periods. Do not alert only when average utilization reaches 100%.

## 5. Load Average and Runnable Threads

Linux load average is a system load metric combining runnable tasks and certain uninterruptible sleep tasks; it is not synonymous with CPU utilization. A service with high load average might be experiencing CPU contention or I/O wait.

Combine:

- CPU cores/process CPU time.
- Container CPU throttling.
- Runnable thread count and run queue.
- Thread dumps to find CPU-bound or blocked threads.
- Endpoint latency/throughput.

Host load average cannot replace container CPU metrics. On a multi-workload node, host average can be high while the JVM container still has quota, or vice versa.

## 6. Heap: Used, Committed, and Max

The Java heap is where the JVM allocates objects. Three values are commonly observed:

- `used`: amount of heap currently in use per JVM pool accounting.
- `committed`: amount of heap committed by the JVM for use.
- `max`: maximum allowed by the JVM; may be undefined (`-1`) depending on pool/runtime.

Normally `used <= committed <= max` when max is defined, though values can change with GC, heap ergonomics, and pools. `committed` does not equal RSS: part of committed memory may not be resident or may be reclaimed by the OS under runtime mechanisms.

### Java MemoryMXBean

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.printf("heap_used=%d heap_committed=%d heap_max=%d%n",
    heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf("nonheap_used=%d nonheap_committed=%d nonheap_max=%d%n",
    nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
```

Returned values are in bytes. `getMax()` can be `-1` if undefined; do not divide or compute utilization using max when max is negative or zero.

## 7. Tracking Each Heap Memory Pool

`MemoryPoolMXBean` provides per-pool metrics. Pool names depend on the GC and JVM:

| Collector/Runtime | Typical Pool Names |
|---|---|
| G1 | G1 Eden Space, G1 Survivor Space, G1 Old Gen |
| Parallel GC | PS Eden Space, PS Survivor Space, PS Old Gen |
| Serial GC | Eden Space, Survivor Space, Tenured Gen |
| ZGC/Shenandoah | Pool layout and names depend on JDK/version |

Do not hardcode dashboards for a single collector if the service might switch GCs or JDKs. Export pool names as a bounded-cardinality label, while dashboards should group by heap area/generation where possible.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null) continue;
    System.out.printf("pool=%s used=%d committed=%d max=%d%n",
        pool.getName(), usage.getUsed(),
        usage.getCommitted(), usage.getMax());
}
```

Pool `getUsage()` can return `null` when usage is not supported. `getPeakUsage()` is helpful to inspect peak usage since peak reset; resets should not be triggered arbitrarily by monitoring code.

## 8. Pre-GC and Post-GC Heap Occupancy

Heap used right before GC typically rises from allocations; after GC, it drops when unreachable objects are reclaimed. Hence, a single snapshot cannot reveal a leak.

Observe:

- Pre-GC occupancy: allocation pressure prior to collection.
- Post-GC occupancy: surviving objects after an appropriate collection cycle.
- Post-GC old-generation occupancy: retained live-set trend.
- GC frequency, pause time, and concurrent cycle duration.
- Allocation rate and promotion rate.

If the post-GC live set grows continuously over multiple cycles under similar workloads, there may be retention/leaks or unbounded caches. If used rises rapidly and drops sharply after GC, it may be allocation churn rather than a leak.

Do not compare pre/post-GC pools without considering collector semantics: concurrent collectors may not have a simple single "post-GC" point like stop-the-world collectors.

## 9. Heap Utilization and Headroom

When max heap is defined:

\[
HeapUtilization = \frac{heapUsed}{heapMax}
\]

\[
HeapHeadroom = heapMax - heapUsed
\]

Heap headroom is not all remaining memory in the container. The JVM needs off-heap memory; containers may also host sidecars and file cache. Do not set heap max equal to the entire container memory limit.

Heap utilization alerts should combine GC pauses, post-GC occupancy, allocation rate, and cgroup memory headroom. A brief spike before a young GC is usually less dangerous than a continuously rising old-gen live set.

## 10. What Is Non-Heap?

Non-heap in `MemoryMXBean` refers to memory pools outside the Java heap. Common regions:

- **Metaspace:** metadata for loaded classes, in native memory.
- **Compressed Class Space:** region for class metadata when compressed class pointers are used, depending on configuration.
- **Code Cache:** JIT-compiled native machine code.
- Other JVM-specific non-heap pools.

Non-heap is not one monolithic block of memory. Metaspace growth can relate to classloaders/class metadata; Code Cache pressure can affect JIT compilation. Monitor pool-level metrics.

### Metaspace and Classloader Leaks

Metaspace typically grows when new classes are loaded. In applications with dynamic class loading, plugins, hot reload, or redeploys, old classloaders may stay reachable so class metadata cannot be reclaimed.

Signs:

- Metaspace used grows across redeploys or plugin reloads.
- Loaded class count increases without dropping after unload opportunities.
- Classloader instances retained by static references, thread context classloaders, `ThreadLocal`, or caches.
- `OutOfMemoryError: Metaspace` or compressed class space exhaustion.

Heap dumps can help locate objects retaining classloaders; `jcmd <pid> VM.classloader_stats` can assist investigations on HotSpot. Use commands appropriate to your JDK version.

## 11. Code Cache

Code Cache stores native code produced by the JIT compiler. Track:

- Used/committed/max of the Code Cache pool.
- JIT compilation activity.
- Code cache full or compiler disabled/sweeping events if reported in runtime logs.

A full Code Cache can cause JIT compilation to become throttled or disabled depending on JVM behavior. Do not enlarge Code Cache based on a single snapshot; check workload, compilation logs, and JDK flags.

## 12. Direct Buffers and Native Memory

Direct `ByteBuffer` allocates memory outside the Java heap for I/O or native libraries. Netty and other frameworks maintain their own allocators/pools, so direct memory usage is not necessarily fully reflected in `MemoryMXBean.getNonHeapMemoryUsage()`.

`BufferPoolMXBean` can provide:

- `getCount()`: number of buffers in the pool.
- `getTotalCapacity()`: total buffer capacity.
- `getMemoryUsed()`: estimated memory used by the pool; may be `-1` if undefined.

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf("buffer_pool=%s count=%d capacity=%d memory_used=%d%n",
        pool.getName(), pool.getCount(),
        pool.getTotalCapacity(), pool.getMemoryUsed());
}
```

Buffer pool metrics only describe pools exposed by the JVM via MXBeans. They do not cover all native allocations, JNI libraries, allocator arenas, or memory mappings.

## 13. What Is RSS and Where Is It Measured?

RSS (Resident Set Size) is the amount of process memory pages currently resident in RAM. It can include:

- Resident Java heap pages.
- Metaspace, Code Cache, and direct/native allocations.
- Thread stacks.
- Shared libraries and file-backed mappings with resident pages.
- Other memory-mapped regions.

RSS is neither Java heap used nor the container's total memory limit. Shared pages can be counted in the RSS of multiple processes; therefore, summing RSS across processes can double-count shared memory.

On Linux:

```bash
grep -E 'VmRSS|VmSize|VmPeak|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
ps -o pid,rss,vsz,nlwp,cmd -p <pid>
```

`VmRSS` is an approximate snapshot; `smaps_rollup` provides a more detailed breakdown but can be expensive to read. `VSZ`/`VmSize` is virtual address space, not resident physical memory.

## 14. RSS vs. Cgroup Memory

In a container, `memory.current` (cgroup v2) is the memory charged to the cgroup. It can include anonymous memory, file cache, and certain kernel memory charges depending on kernel/cgroup configuration. It does not necessarily equal the JVM's RSS alone.

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

`memory.max` is the limit or `max`; `memory.events` can record events such as `high`, `max`, `oom`, and `oom_kill`. Actual paths depend on cgroup mounts and container runtime. On cgroup v1, corresponding files are typically `memory.usage_in_bytes`, `memory.limit_in_bytes`, `memory.stat`, and `memory.failcnt`.

Read both process RSS and cgroup memory together to determine whether memory is growing inside the JVM or another component in the cgroup. If the cgroup contains multiple processes, `memory.current` is the total cgroup charge, not just the JVM's.

## 15. Memory Composition: Modeling Instead of Blindly Summing Metrics

A conceptual model for a container:

```text
Container memory charge
  |
  +-- JVM process resident pages
  |     +-- Java heap pages
  |     +-- Metaspace / Code Cache
  |     +-- Direct buffers / native allocations
  |     +-- Thread stacks
  |     +-- Shared libraries / mapped files
  |
  +-- Other processes / sidecars
  +-- Charged file cache
  +-- Kernel memory charges (depending on cgroup/kernel)
```

This is a classification model, not an exact additive formula. Committed heap may not be fully resident; RSS includes shared pages; direct buffer capacity does not cover all native allocations; cgroups may charge file cache and kernel memory. Use each metric to answer questions within its own scope.

## 16. What Is Allocation Rate?

Allocation rate is the amount of newly allocated memory over a time interval, typically measured in bytes/second:

\[
AllocationRate = \frac{allocatedBytes(t_2)-allocatedBytes(t_1)}{t_2-t_1}
\]

A high allocation rate does not mean a memory leak. It can be allocation churn: many temporary objects are created and quickly become garbage. However, a high allocation rate causes GC to run more often, increases CPU usage, and can degrade tail latency.

Distinguish:

- **Allocation rate:** newly allocated bytes over time.
- **Live set:** objects still reachable after an appropriate GC.
- **Retained heap:** memory kept alive by the object graph/root references.
- **Promotion rate:** objects moved to the old generation/long-lived region depending on collector.

A rising allocation rate with a stable post-GC live set usually points to churn. Rising allocation rate and rising post-GC live set together can indicate workload growth, cache retention, or a leak.

## 17. Measuring Allocation via ThreadMXBean Extension

HotSpot exposes `com.sun.management.ThreadMXBean` to read per-thread allocated bytes when supported:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean platformBean = ManagementFactory.getThreadMXBean();
if (platformBean instanceof com.sun.management.ThreadMXBean) {
    com.sun.management.ThreadMXBean bean =
        (com.sun.management.ThreadMXBean) platformBean;
    if (bean.isThreadAllocatedMemorySupported()) {
        try {
            if (!bean.isThreadAllocatedMemoryEnabled()) {
                bean.setThreadAllocatedMemoryEnabled(true);
            }
            long threadId = Thread.currentThread().threadId();
            long before = bean.getThreadAllocatedBytes(threadId);
            runMeasuredWork();
            long after = bean.getThreadAllocatedBytes(threadId);
            if (before >= 0 && after >= before) {
                long allocated = after - before;
                System.out.println("allocated_bytes=" + allocated);
            }
        } catch (UnsupportedOperationException | SecurityException unavailable) {
            // Allocation accounting is not supported or not permitted to be enabled.
        }
    }
}
```

This example uses `Thread.threadId()` from JDK 19+; on older JDKs use `getId()`. The code checks the extension before casting and handles cases where accounting cannot be enabled. This API is a HotSpot extension; values are approximate and may incur overhead. Measuring one platform thread does not represent total request allocation if work is handed off to executors or child threads; do not use it as a complete counter for virtual threads. To measure the whole application, use an appropriate profiler/JFR.

## 18. Java Flight Recorder for Allocation Analysis

JFR collects runtime events such as allocation samples, GC, thread scheduling, lock contention, and I/O. You can start a recording on a running JVM using `jcmd` if permitted by the JDK/runtime:

```bash
jcmd <pid> JFR.start name=resource-profile settings=profile duration=5m filename=/tmp/resource-profile.jfr
```

Or configure recordings at startup per deployment policy. Open the file in Java Mission Control to inspect allocation hot spots, classes, stack traces, GC, and thread behavior.

JFR allocation events are typically sampled/thresholded and do not necessarily capture every single object allocation. Choose appropriate settings and consider overhead, disk quota, retention, and recording file access permissions. Do not record sensitive payloads or personal data in events/custom events.

## 19. GC Logs Help Explain Allocation and Live Set

On JDK 9+, unified logging enables GC logs:

```bash
java -Xlog:gc*,gc+heap=debug:file=/var/log/app/gc.log:time,uptime,level,tags -jar app.jar
```

GC logs help observe:

- Frequency and types of GC events.
- Pre/post-collection heap occupancy per collector.
- Pause durations and concurrent phases.
- Humongous allocation/region behavior with G1 when logged.
- Metaspace/heap expansion and certain memory pressure signals.

GC logs do not replace an allocation profiler. You can estimate allocation from occupancy changes/GC behavior, but you must account for promotion, concurrent collectors, and object lifetimes. Use JFR or an allocation profiler to pinpoint classes/stacks creating many objects.

## 20. Non-Heap and Native Memory with NMT

HotSpot Native Memory Tracking (NMT) categorizes a portion of native memory managed by the JVM. Enable at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Inspect:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT incurs overhead and does not track all allocations from third-party native libraries or the kernel. Use it alongside RSS, cgroup memory, `BufferPoolMXBean`, thread counts, and allocator-specific metrics. NMT is not a measurement of total RSS.

## 21. Metric Model: Gauge, Counter, and Rate

Choose the right metric type to avoid misinterpretation:

| Type | Used for | Example |
|---|---|---|
| Gauge | Value at scrape time | Heap used, RSS, active threads, direct buffer capacity |
| Counter | Monotonically increasing cumulative value | Process CPU time, allocated bytes if exporter provides counter, GC count/time |
| Rate | Rate of change of a counter | CPU cores, allocation bytes/sec, GC events/sec |
| Histogram | Distribution of durations/sizes | GC pauses, request latency, pool acquire wait |

Counters can reset on JVM restart; metrics systems must handle counter resets. Do not compute rates from two gauge snapshots if the metric is actually a cumulative counter.

## 22. Standardizing Units and Semantics

To prevent dashboards and alerts from misleading operators:

- Export memory in bytes; do not mix bytes and MiB in the same metric.
- Export durations consistently in seconds or milliseconds and document the unit.
- CPU cores are average core counts; CPU percentages must state the denominator (host, quota, or one core).
- Unknown/`-1` heap max must be represented as unknown, not converted to `0`.
- Pool names and GC names depend on the JVM/collector; keep labels stable and bounded.
- Record JDK version, GC name, container CPU/memory limits, and replica metadata.

Do not compare raw RSS across replicas with different memory limits or heap configurations without normalizing by capacity.

## 23. JVM/Container Resource Dashboards

A useful dashboard typically has these rows:

1. **Capacity:** CPU quota, memory limit, heap max, FD/pids limits.
2. **CPU:** process CPU cores, cgroup usage, throttled periods/time, runnable threads.
3. **Heap:** used/committed/max, per-pool usage, post-GC occupancy, GC pauses.
4. **Non-heap:** Metaspace, Compressed Class Space, Code Cache.
5. **Native/off-heap:** direct buffer count/capacity/memory, NMT categories if enabled.
6. **Process/container memory:** RSS, cgroup `memory.current`/`max`, memory events.
7. **Allocation:** bytes/sec, allocation hot classes/stacks from JFR, promotion/GC rates.
8. **Workload:** request rate, throughput, p95/p99, active workers, queue bytes and age.

Place CPU, allocation rate, GC, post-GC heap, RSS, and cgroup memory on the same time axis to see causal order.

## 24. Heap and GC Alerting

Avoid alerting simply because heap used crosses an instantaneous threshold. Combine:

- Continuously rising post-GC old/live occupancy.
- Sustained low heap headroom.
- Increasing GC pause p95/p99 or total GC time.
- Abnormally rising allocation rate.
- Repeated Full GCs or allocation failures.
- Degrading request latency and error rate.

Example policy: emit a warning when post-collection old-gen occupancy exceeds a threshold across multiple cycles, and critical when headroom continues shrinking alongside rising GC overhead/latency. Thresholds must reflect the collector, heap size, SLO, and response time; do not apply one percentage to every service.

## 25. Native/RSS/Container Memory Alerting

Container OOM can occur even when heap is not full. Track:

- JVM process RSS.
- cgroup `memory.current` versus `memory.max`.
- `memory.events` `high`, `max`, `oom`, `oom_kill`.
- Direct buffer usage and NMT categories.
- Thread count/stack growth.
- File cache or sidecar usage if the cgroup has multiple processes.

Warnings should fire far enough ahead of `memory.max` to reduce concurrency, stop bulk work, or capture diagnostics. Critical alerts can rely on cgroup memory pressure/oom events and very low headroom. Do not wait for `OOMKilled` before alerting.

## 26. CPU and Throttling Alerting

CPU alerts should combine:

- Process CPU cores and CPU quota utilization.
- Cgroup `nr_throttled`/`throttled_usec` deltas.
- Runnable thread count and executor queue age.
- Request throughput, service time, and p95/p99.
- GC CPU and allocation rate.

Short periods of high CPU quota utilization can be normal bursts. Sustained throttling combined with rising latency is a stronger signal. If CPU is low while latency is high, inspect blocked threads, connection pool waits, disk/network I/O, and downstreams.

## 27. High Allocation Rate or Memory Leak?

Distinguish using these patterns:

| Observation | Likelihood | Next Investigation |
|---|---|---|
| High allocation rate, stable post-GC live set | Allocation churn | JFR allocation hot spots, temporary objects, serialization |
| Moderate allocation rate, rising post-GC live set | Object retention/leak or cache growth | Heap dump, dominator tree, GC roots |
| Stable heap, rising RSS | Native/direct/thread/mapped memory or page residency | NMT, BufferPoolMXBean, thread stacks, smaps |
| Stable JVM RSS, rising cgroup memory | Sidecar, file cache, or other memory charge | cgroup `memory.stat`, process list |
| High CPU with high allocation rate/GC | Allocation/GC pressure or CPU-heavy workload | JFR, GC logs, CPU profile |
| Low CPU, high latency, rising pool pending | Resource wait/dependency saturation | Pool metrics, thread dump, downstream traces |

Do not call every RSS growth a Java heap leak. Identify the memory region and object/resource owner first.

## 28. Heap Dumps and Object Retention

When the post-GC live set rises, a heap dump can show which objects are retaining memory:

- Class histogram to find types consuming many instances/bytes.
- Dominator tree to identify objects holding large retained heap.
- GC roots to locate static fields, `ThreadLocal`s, threads, classloaders, or caches holding references.
- Comparing two heap dumps at equivalent workload states when looking for growth.

Heap dumps can be very large, cause pauses, consume disk, and contain sensitive data. Capture them only per runbook with sufficient disk headroom and restricted access permissions. Use `jcmd <pid> GC.heap_dump <file>` appropriate to the JDK; do not run it ad hoc during an incident without weighing the impact.

## 29. Allocation Profiling by Workload

Measuring allocation by class/stack and endpoint/workload class helps identify churn sources:

- JSON serialization/deserialization.
- String concatenation/formatting and regex.
- Collection growth/copying.
- Buffer allocations/copies between network stages.
- ORM/entity mapping.
- Compression/decompression.
- Logging constructing messages/objects even when log level is disabled if interpolation is not lazy.

Do not attach request IDs or raw tenant IDs as metric labels. Use JFR stack traces or access-controlled trace exemplars to correlate workloads without creating unbounded cardinality.

## 30. Sampling Interval and Scrape Cost

Intervals that are too short increase scrape/metrics overhead and noise; too long can miss short bursts. Choose intervals based on:

- Resource rate of change.
- Time from soft threshold to hard failure.
- Cardinality of pool/thread/tenant metrics.
- Cost of reading `smaps`, heap histograms, thread dumps, or NMT.

Lightweight metrics like heap gauges and process CPU can be scraped more frequently than heavy diagnostics. Heap dumps, detailed JFR recordings, and `smaps` should be triggered by runbooks or sampling policies, not run continuously without bound.

## 31. Cardinality and Metric Hygiene

Avoid putting unbounded values into labels:

- Request ID, user ID, or raw tenant ID.
- Full URLs/paths with dynamic IDs.
- Class names/stack traces from every allocation event as metric labels.
- Arbitrary file paths, socket addresses, or free-form exception messages.

Pool name, GC name, area (`heap`/`nonheap`), and workload class usually have controlled cardinality. Top-N tenants or classes should be aggregated at the profiling/reporting layer rather than creating a new time series for every identity.

## 32. Example: Diagnosing a Memory Spike

A JVM runs inside a container with a 3 GiB memory limit and 1.5 GiB heap max. After a deploy, cgroup `memory.current` climbs close to the limit, yet heap used is only about 900 MiB.

Workflow:

1. Compare heap used/committed/max and post-GC occupancy; if stable, do not jump to a heap leak conclusion.
2. Check JVM RSS and cgroup `memory.stat` to see if growth is in anonymous memory or file cache.
3. Check `BufferPoolMXBean`/Netty allocator metrics; is direct buffer capacity increasing?
4. Check NMT summary/diff if enabled to inspect thread, class, code, arena, and native categories.
5. Check platform thread count and `-Xss`; thread growth can increase native stack reservations.
6. Check sidecars/other processes in the same cgroup.
7. Correlate CPU, allocation rate, GC, and request concurrency to find the workload causing the spike.
8. Reduce admission/concurrency or payload size if native/direct memory is growing.
9. After remediation, verify RSS/cgroup headroom stays stable over a long load test.

Do not increase `-Xmx` when container memory is already near max; doing so can shrink headroom for native memory.

## 33. Example: Diagnosing a CPU Spike

CPU quota is 2 cores. The dashboard shows average process CPU at 1.9 cores, rising cgroup throttling, and rising p99 latency.

1. Check `cpu.stat` deltas to measure throttled periods/time.
2. Check JFR CPU profiles or thread dumps to find CPU-consuming methods/threads.
3. Correlate allocation rate and GC CPU to see if churn is contributing.
4. Check batch sizes, fan-out, and compression/decompression concurrency.
5. Reduce CPU-heavy background concurrency or load-shed best-effort work.
6. Verify useful throughput and latency after the change.

If process CPU appears low while throttling is high, check sampling windows, quota hierarchy, and cgroup paths; do not infer from a single metric alone.

## 34. Data Collection Runbook

During an incident, collect with matching timestamps:

```bash
# Process identity and limits
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup

# Cgroup v2 CPU and memory
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events

# JVM diagnostics
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
jcmd <pid> VM.native_memory summary
```

Cgroup paths may differ by namespace/mount; determine the process's exact cgroup before reading. Some `jcmd` commands work only if supported by the JVM/version or if NMT was enabled.

## 35. Key Takeaways

- Process CPU time, host CPU, and container CPU quota are different measurement scopes.
- Use deltas of process CPU time or cgroup `usage_usec` to calculate cores; clearly document whether percentages are normalized to host or quota.
- CPU throttling can degrade latency even when the host has spare CPU; monitor `cpu.stat` alongside queues and latency.
- Heap used, committed, and max have distinct semantics; max can be unknown.
- Pool-level metrics and post-GC occupancy are more informative than a single heap-used snapshot.
- Non-heap includes pools like Metaspace and Code Cache; direct buffers/native memory are not fully reflected in non-heap MXBeans.
- RSS measures resident process pages; cgroup `memory.current` measures the cgroup's memory charge and can include file cache, sidecars, and kernel charges.
- Allocation rate measures bytes allocated per second, not live set or memory leaks.
- JFR/profilers locate allocation hot spots; GC logs illuminate collections; NMT categorizes a subset of native memory.
- Align CPU, heap, non-heap, RSS, cgroup, allocation rate, GC, and workload metrics on a shared timeline.
- Alert on trends, headroom, throttling, and SLOs; avoid single-point thresholds that trigger false positives.
- Heavy diagnostics such as heap dumps, `smaps`, and detailed profiling require runbooks, disk headroom, and access controls.

Measuring CPU, heap, non-heap, RSS, and allocation rate within their exact scopes separates CPU saturation, allocation churn, heap retention, native memory growth, and container pressure. Combining JMX, JFR, GC logs, NMT, and cgroup metrics lets operations teams identify which resource is growing, which workload drives it, and when to shed load before the JVM or container hits a hard limit.
