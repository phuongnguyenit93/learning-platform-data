# Reconciling Heap, Metaspace, Direct Memory, and RSS on the Same Process

A JVM process uses multiple memory regions that are managed and measured differently. The heap stores Java objects; Metaspace stores class metadata; direct buffers and JNI libraries can allocate native memory; thread stacks, the code cache, and HotSpot internal structures also reside off-heap. Meanwhile, the operating system observes the process through metrics such as RSS and PSS. Because these metrics view the same process from different angles, reading any number in isolation or adding them together can lead to wrong conclusions.

To investigate memory pressure, collect metrics on the same PID at nearly the same point in time, understand the exact meanings of used, committed, reserved, and resident, and reconcile JVM metrics against NMT, OS mappings, and cgroup counters. Rising heap used does not imply RSS grows proportionally; rising RSS does not prove a Java heap leak; stable NMT does not rule out native allocations from third-party libraries.

This lesson belongs to the Capstone Practice section of the RUNTIME_JVM_RUNTIME module. It establishes a practical workflow to collect and reconcile heap, Metaspace, direct memory, and RSS on the same process, identify sources of memory growth, avoid double counting, and write verifiable reports.

## Objectives

After this lesson, you can:

- Distinguish Java heap, Metaspace, direct memory, native memory, and RSS/PSS.
- Read heap used, committed, and max via JVM management APIs or jcmd.
- Read Metaspace and class-space metrics and identify class loader retention.
- Track direct and mapped buffers using BufferPoolMXBean.
- Capture RSS/PSS and memory mappings for the exact process on Linux.
- Reconcile process RSS with cgroup memory in containers.
- Use NMT within its proper scope and understand which allocations it does not track.
- Collect synchronized snapshots to avoid comparing misaligned timestamps.
- Explain common metric patterns without double-counting metrics.
- Write memory accounting reports with evidence, hypotheses, and conclusion limits.

## 1. Memory Map of a JVM Process

A JVM process is more than just the Java heap. Conceptual layout:

~~~text
JVM process
|
+-- Java heap
|   +-- Java objects
|   +-- arrays
|   +-- object graphs
|
+-- Metaspace / compressed class space
|   +-- class metadata
|   +-- class loader related metadata
|
+-- Direct / mapped buffers
|   +-- direct ByteBuffer backing memory
|   +-- mapped file regions
|
+-- HotSpot native memory
|   +-- thread stacks
|   +-- code cache
|   +-- GC structures
|   +-- compiler and runtime structures
|
+-- Native libraries / JNI
|   +-- malloc/new allocations
|   +-- native allocator arenas
|   +-- library-specific caches
|
+-- OS mappings and shared pages
    +-- shared libraries
    +-- file-backed mappings
    +-- other process mappings
~~~

These regions are measured by different tools. Some metrics overlap with others; for instance, RSS is the total resident pages of the process, so it can include pages backing the heap, Metaspace, direct buffers, thread stacks, and native libraries.

### 1.1. Four Concepts to Distinguish

- **Heap:** the region managed by the JVM to store Java objects. GC tracks reachability and reclaims unreachable objects.
- **Metaspace:** native memory region used for class metadata in HotSpot. Class loaders and class unloading govern this region's lifecycle.
- **Direct memory:** backing memory outside the Java heap used by direct buffers and certain APIs. The direct buffer wrapper object still lives on the heap.
- **RSS:** the portion of the process's pages currently resident in RAM as reported by the OS. RSS does not categorize memory by Java concepts.

### 1.2. No Single Metric Answers Every Question

| Metric | Question Answered | What It Does Not Directly Answer |
|---|---|---|
| Heap used | How much Java heap is in use according to the JVM? | How much native memory a JNI library uses |
| Metaspace used | How much class metadata usage does the JVM report? | How much RSS belongs solely to Metaspace |
| Direct buffer memoryUsed | How much memory are JVM-exposed buffer pools using? | What all native allocations in the process total |
| NMT committed | How much has HotSpot committed in tracked categories? | Total resident RAM of the process |
| RSS | How many pages of the process are resident? | Which objects keep the heap alive |
| PSS | How are resident pages apportioned when sharing pages? | Breakdown of memory by JVM subsystem |
| cgroup memory.current | How much memory is billed to the cgroup? | Heap used by one specific JVM process alone |

## 2. Reading Heap Metrics

The Java heap holds objects and arrays. The JVM manages this space using the configured or automatically selected collector.

### 2.1. Used, Committed, and Max

Heap usage typically exposes three values:

- **used:** amount of heap currently occupied per JVM metrics at sampling time.
- **committed:** amount of heap memory the JVM has committed for use.
- **max:** maximum heap limit usable by the JVM per configuration/runtime; may be undefined in some cases.

Typically:

\[
\text{used} \leq \text{committed} \leq \text{max}
\]

This is the usual relationship, though you should always inspect actual reported values and collector reporting behavior.

Used is not identical to post-GC live set. Before GC, used can contain dead objects not yet reclaimed. After a GC cycle, used typically drops closer to live object volume, though exact results depend on collector, timing, and concurrent activity.

### 2.2. Getting Heap Usage with jcmd

On HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

This prints heap information specific to the active collector and JDK. Output varies across G1, Parallel, ZGC, Shenandoah, and JDK versions.

You can also inspect JVM flags:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

This identifies Xms, Xmx, collector, and heap-related flags.

### 2.3. Reading Heap via Management API

The Java Management API provides MemoryMXBean:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapSnapshot {
    public static void print() {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.printf(
                "heap used=%d committed=%d max=%d%n",
                heap.getUsed(),
                heap.getCommitted(),
                heap.getMax());
    }
}
~~~

Returned values are in bytes. If max is -1, the JVM does not expose a defined limit through that metric; never treat -1 as zero memory.

### 2.4. Is Rising Heap Used a Leak?

Not necessarily. Heap used can rise because of:

- An allocation burst before the next GC runs.
- Caches warming up.
- Rising load or concurrency.
- Actual live-set growth from object retention.
- Incomplete concurrent collector cycles.

To identify a leak, examine trends across natural GC cycles, heap histograms, heap dumps, and root paths. Do not force System.gc() in production just to make charts look clean; doing so alters the behavior under investigation and does not guarantee all objects are reclaimed.

## 3. Reading Metaspace and Class-Space Metrics

Metaspace is native memory used for class metadata in HotSpot. It is outside the Java heap. Class loading and class loader lifecycles drive Metaspace consumption.

### 3.1. Used, Committed, and Reserved

Like other memory regions, Metaspace can be viewed through usage metrics and NMT:

- Used: metadata currently in use as reported by the JVM.
- Committed: memory committed by the JVM for Metaspace.
- Reserved: virtual address space reserved for the region.

Reserved is not resident RAM. Nor does committed equal RSS.

### 3.2. Getting Metaspace via MemoryPoolMXBean

Memory pool names vary across JVMs and versions, so do not hardcode a single name:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class MetaspaceSnapshot {
    public static void print() {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            String name = pool.getName();
            if (name.toLowerCase().contains("meta")
                    || name.toLowerCase().contains("class")) {
                MemoryUsage usage = pool.getUsage();
                if (usage != null) {
                    System.out.printf(
                            "%s used=%d committed=%d max=%d%n",
                            name,
                            usage.getUsed(),
                            usage.getCommitted(),
                            usage.getMax());
                }
            }
        }
    }
}
~~~

Common pools on HotSpot include Metaspace and Compressed Class Space, though exact names and visibility depend on the runtime.

### 3.3. When Metaspace Grows

Possible causes include:

- The application legitimately loading classes during startup or warm-up.
- Frameworks generating proxies or synthetic classes.
- Plugins loaded by separate class loaders.
- Old class loaders failing to unload due to live references.
- Repeated redeployments/reloads accumulating class loaders.

If Metaspace climbs across repeated reloads, inspect class loader lifecycles, static references, thread context class loaders, JNI global references, and callback registries.

### 3.4. Metaspace Limits

You can configure limits with MaxMetaspaceSize and related class-space flags, but setting a limit too low can cause OutOfMemoryError: Metaspace or class loading failures. Do not lower limits solely to shrink RSS without understanding class metadata requirements and class unloading.

### 3.5. JVM Tools

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
~~~

Availability and syntax depend on the JDK. Class loader statistics reveal class and class loader counts; histograms show Java objects. Heap dumps and GC root analysis are needed when tracing references keeping a class loader alive.

## 4. Reading Direct Memory and Buffer Pools

A direct ByteBuffer has its wrapper object on the heap while its backing memory typically lives off-heap. A MappedByteBuffer maps to a file-backed memory region.

### 4.1. Direct Buffers Are Not All Off-Heap Memory

Direct memory metrics only reflect buffer pools exposed by the JVM. They do not capture every malloc/new call in JNI libraries, custom native allocators, or all native memory in the process.

Hence, stable direct memory does not rule out a native memory leak.

### 4.2. BufferPoolMXBean

Java provides BufferPoolMXBean to monitor buffer pools:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolSnapshot {
    public static void print() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            System.out.printf(
                    "%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Fields:

- count: number of buffers in the pool.
- totalCapacity: total capacity reported.
- memoryUsed: memory reported as used by the pool.

Common pool names are direct and mapped, though exact lists vary by JVM. Values may not capture all off-heap allocations made by the application.

### 4.3. Capacity Differs from memoryUsed

Capacity is the logical capacity exposed to the application. MemoryUsed is the memory the pool reports as allocated. The two can differ due to alignment, allocation granularity, or implementation details.

Do not equate totalCapacity with direct buffer RSS.

### 4.4. Direct Buffer Lifetime

Direct buffer backing memory can remain allocated while wrapper objects stay reachable or until the runtime's cleanup mechanism releases it. If the application retains buffers in caches or queues, direct memory can climb even when heap used stays modest.

Inspect:

- Count of direct buffers.
- Total capacity and memoryUsed.
- Object graphs retaining buffer wrappers.
- Whether buffers remain in queues after requests finish.
- Whether small buffers are allocated repeatedly instead of pooled/reused.

Do not assume backing memory is freed immediately just because a wrapper variable goes out of scope.

## 5. Reading RSS and PSS from the Operating System

RSS is the sum of process pages currently resident in RAM. It can include heap pages, Metaspace, direct buffers, thread stacks, code cache, native allocations, shared libraries, and file mappings.

### 5.1. Linux: /proc/PID/status

~~~bash
grep -E 'VmSize|VmRSS|VmPeak|VmHWM|Threads' /proc/<pid>/status
~~~

Useful fields:

- VmSize: virtual address space size.
- VmRSS: resident set size.
- VmPeak: peak virtual size.
- VmHWM: high-water mark of RSS.
- Threads: number of threads in the process.

These are process-level figures. VmRSS does not show which portion is heap or Metaspace.

### 5.2. Linux: smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

On supported kernels, this file summarizes process memory mappings, typically including:

- Rss.
- Pss.
- Shared_Clean/Dirty.
- Private_Clean/Dirty.
- Anonymous.
- Swap.

PSS apportions shared pages proportionally across sharing processes. When multiple JVMs share libraries or CDS archives, PSS can be more informative than RSS for estimating each process's own share.

### 5.3. Inspecting Individual Mappings

~~~bash
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
pmap -x <pid>
~~~

These commands help relate memory regions to shared libraries, heap mappings, file mappings, and anonymous mappings. To understand a specific region, correlate addresses and pathnames with NMT detail or library maps if available.

### 5.4. RSS Is Not Private Memory

RSS counts shared library pages in each process. Summing RSS across multiple processes can count shared pages multiple times. PSS apportions shared pages, while Private_* entries in smaps indicate pages belonging exclusively to that process as reported by the kernel.

Do not sum RSS across multiple JVMs to infer unique physical RAM usage when processes share pages.

## 6. Reading Container Memory

Inside a container, process RSS and cgroup memory are not the same metric.

### 6.1. Cgroup v2

Common files:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

- memory.current: memory currently billed to the cgroup.
- memory.max: memory limit of the cgroup.
- memory.peak: peak usage if supported by the kernel.
- memory.stat: breakdown of memory types accounted by the kernel.
- memory.events: event counters such as high/max/oom/oom_kill depending on kernel.

The container's cgroup path might not be mounted directly at root /sys/fs/cgroup. Identify the exact cgroup the process belongs to before reading.

### 6.2. A Cgroup Can Contain Multiple Processes

memory.current can include other processes in the same cgroup, file cache, and certain kernel memory per kernel accounting rules. If sidecar or helper processes share the cgroup, the figure does not belong exclusively to the JVM.

### 6.3. Distinguishing Process OOM from Cgroup OOM

A process can be killed by the OOM killer even if heap has not reached Xmx, because total memory accounted to the cgroup exceeded its limit. Check memory.events, Pod/container status, kernel logs, and exit reasons.

Never infer OOM solely from an exit code or a single RSS snapshot.

## 7. What Perspective Does NMT Add?

Native Memory Tracking tracks a subset of native memory managed by HotSpot. It breaks usage into categories such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, and others depending on the JDK.

### 7.1. Enabling NMT at Startup

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Or detail mode:

~~~bash
java -XX:NativeMemoryTracking=detail -jar application.jar
~~~

NMT must be enabled at JVM startup. You cannot enable it retroactively to track allocations that already happened.

### 7.2. Capturing Summary and Diff

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Detail mode can provide deeper call-site details for tracked allocations:

~~~bash
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

### 7.3. NMT Does Not Cover Every Native Allocation

NMT is not a whole-process native heap profiler. JNI libraries or third-party native code can call malloc/new or use custom allocators without being fully tracked by NMT. Some JDK class library allocations may also fall outside its scope.

If RSS rises while NMT stays flat, check:

- Direct/mapped buffers.
- JNI/native library allocations.
- Native allocator arenas and fragmentation.
- Memory mappings.
- Thread stacks or thread counts.
- Shared/file-backed pages.

### 7.4. Overhead and Conclusion Scope

NMT incurs CPU/memory overhead; detail mode is typically heavier than summary. Choose the mode based on your goal and measure its impact. When reporting, state the NMT mode, when it was enabled, and which categories were observed.

## 8. Collecting Snapshots on the Same Process

This is the core step of the lab. Metrics can only be reconciled when taken on the same process, within the same time window, and under the same workload state.

### 8.1. Recording Process Identity

Before sampling, record:

- PID on the host.
- PID in the container namespace if different.
- Process start time.
- JDK vendor/version/build.
- Application build/image digest.
- JVM command line and flags.
- Cgroup path.
- Key native libraries.

PIDs can be reused after a process exits. Do not rely on PID alone; record process start time or container identity to avoid mixing up two processes.

### 8.2. Synchronizing Timestamps

Record UTC timestamps for each snapshot. When measuring elapsed time within the same process or harness, use a monotonic clock; when aligning multiple tools, record wall-clock timestamps and specify the timezone.

jcmd commands, /proc reads, and cgroup reads do not happen at the exact same nanosecond. Run them sequentially within a short window, record start/end times for each command, and avoid sudden workload changes between reads.

### 8.3. Command Set for JVM Metrics

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

The NMT command only works if NMT is enabled. BufferPoolMXBean and MemoryPoolMXBean can be collected via a metrics endpoint or diagnostic code inside the application.

### 8.4. Command Set for OS Metrics on Linux

~~~bash
date -u
grep -E 'VmSize|VmRSS|VmPeak|VmHWM|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
~~~

Substitute the actual cgroup path of the process. On cgroup v1, filenames and layout differ.

### 8.5. Taking Multiple Snapshots

A single snapshot shows state at one moment. To identify trends:

1. Take a baseline after application warm-up.
2. Record JVM and OS metrics.
3. Run a defined workload.
4. Capture a snapshot under load.
5. Stop the workload and wait for idle state.
6. Capture an idle snapshot.
7. Repeat the same batch to see whether increases accumulate.

Do not force GC before every snapshot in primary measurements. If you need to test post-GC live set, run a separate controlled experiment and note that it can alter system state.

## 9. Reading Numbers Without Double Counting

Heap, Metaspace, and direct memory are subsystem metrics. RSS is an aggregate metric of resident pages. Therefore, never add:

\[
\text{heap used} + \text{Metaspace used} + \text{direct memory} + \text{RSS}
\]

to compute total process memory. RSS can already include resident pages belonging to the heap, Metaspace, and direct buffers; adding them again double-counts memory.

### 9.1. Conceptual Relationship Model

~~~text
Process RSS
|
+-- Resident heap pages
+-- Resident Metaspace pages
+-- Resident direct/mapped buffer pages
+-- Resident thread stack pages
+-- Resident code cache and JVM runtime pages
+-- Resident native library/allocator pages
+-- Resident shared libraries and file mappings

JVM metrics describe subsystem usage.
RSS describes resident pages of the entire process.
~~~

This is a conceptual model, not an exact additive formula across metrics. Shared pages, lazy allocation, reserved vs. committed memory, and kernel accounting make byte-for-byte reconciliation more complex.

### 9.2. Sample Numbers

The table below shows hypothetical values taken at the same point in time:

| Metric | Value |
|---|---:|
| Heap used | 420 MiB |
| Heap committed | 768 MiB |
| Heap max | 1,024 MiB |
| Metaspace used | 110 MiB |
| Metaspace committed | 140 MiB |
| Direct buffer memoryUsed | 160 MiB |
| NMT committed | 1,080 MiB |
| Process RSS | 1,250 MiB |
| Process PSS | 1,190 MiB |
| Cgroup memory.current | 1,410 MiB |

Do not sum these numbers. Parts of heap, Metaspace, and direct buffers are already reflected in RSS; NMT also covers categories related to these regions. Cgroup accounting may include file cache or other processes.

### 9.3. Why RSS Does Not Equal Heap Used Plus Direct Memory

- Heap used is object usage, not resident pages.
- Heap committed may include pages not yet touched/faulted in.
- Direct memoryUsed is a buffer pool metric, not necessarily RSS backing pages.
- RSS also includes Metaspace, stacks, code cache, native libraries, and mappings.
- Shared pages and page residency depend on the OS.

### 9.4. Why cgroup memory.current Can Exceed RSS

- The cgroup may contain multiple processes.
- File cache is billed to the cgroup.
- Kernel memory or socket memory may be accounted.
- Memory of sidecar/helper processes in the same cgroup.
- Cgroup counters and process RSS have different scopes.

## 10. Diagnosing by Metric Patterns

Do not conclude from a single metric. Observe which metrics move together and which stay flat.

### 10.1. Heap Used Rises and RSS Rises

Possibilities:

- Live set growing due to object retention.
- Caches or queues retaining objects.
- Rising workload/concurrency.
- Allocation burst awaiting GC.

Further evidence:

- GC logs and post-GC heap occupancy.
- Heap histogram.
- Heap dump and path to GC roots.
- Allocation profile/JFR.

If heap used drops after GC while RSS does not drop, the JVM may retain committed pages for reuse or the OS may not have reclaimed pages yet.

### 10.2. Metaspace Grows Across Reloads

Possibilities:

- Old class loaders remain reachable.
- Plugin callbacks or JNI global references retain objects/class loaders.
- Frameworks dynamically generating classes continuously.
- Class unloading not occurring or conditions not met.

Further evidence:

- VM.classloader_stats.
- Class loading/unloading logs.
- Heap dump and class loader root paths.
- Inspect thread context class loaders, static registries, and JNI global references.

### 10.3. Direct Buffer Memory Rises and RSS Rises

Possibilities:

- Direct buffer wrappers are kept alive.
- Buffer pools grow with load or caching.
- Buffer allocations are not reused.
- Mapped buffers keep file mappings open.

Further evidence:

- BufferPoolMXBean count/capacity/memoryUsed.
- Heap dump locating ByteBuffer wrappers and owners.
- Inspect queues/caches and request lifecycles.
- OS smaps to check anonymous/file-backed mappings.

### 10.4. Heap, Metaspace, and Direct Buffers Stay Flat While RSS Rises

Possibilities:

- JNI/native library malloc leak.
- Native allocator arena retention/fragmentation.
- Growing thread stacks or thread count.
- Changing file mappings or shared mappings.
- Other native runtime subsystems.

Further evidence:

- NMT summary/detail diff if enabled.
- Thread count and NMT Thread category.
- smaps/smaps_rollup and pmap.
- Native heap profiler matching the allocator.
- Source audit of malloc/free, new/delete, or create/destroy pairs.

Stable NMT does not rule out native leaks outside tracking scope.

### 10.5. RSS Stays Flat While Cgroup Memory Rises

Possibilities:

- Growing file cache or kernel memory.
- Another sidecar/worker process in the same cgroup using more memory.
- Cgroup path spanning multiple processes.

Further evidence:

- memory.stat and memory.events.
- Process list inside the cgroup.
- Per-process RSS/PSS.
- Container runtime metrics.

### 10.6. NMT Thread and RSS Rise Together

Possibilities:

- Growing platform thread count.
- Unbounded thread pools or workers not reclaimed.
- Native-created threads not detached/terminated.
- Large thread stack sizes.

Further evidence:

- Thread dumps.
- OS Threads count.
- /proc/<pid>/task on Linux.
- Executor lifecycle and native thread creation code.

## 11. Practice: Capturing Snapshots and Building a Reconciliation Table

### 11.1. Preparation

Select a JVM service running in a lab environment. Record PID, JDK, flags, container limits, and application build. If you want NMT, launch the JVM with:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

NMT cannot be enabled retroactively on an already-running process with NMT off.

### 11.2. Snapshot A: Post-Warmup

Wait for service readiness and workload warm-up to finish. Capture:

- Heap usage.
- Metaspace pools.
- Direct/mapped buffer pools.
- NMT summary.
- RSS/PSS.
- Cgroup current/max/stat.
- Thread count.

Record the UTC timestamp and workload state.

### 11.3. Snapshot B: Under Load

Run a request batch with fixed count and payload. While load is active, capture the same set of metrics. Record concurrency and duration.

### 11.4. Snapshot C: Post-Idle

Stop the batch and wait for the system to settle. Re-capture all metrics. Do not force GC during the primary measurement.

### 11.5. Repeat

Run the same batch at least a few times. If direct memory or RSS grows steadily after each batch without dropping during idle, investigate retention or native allocations. If it rises and then plateaus, it may be cache/allocator warm-up; gather further evidence before calling it a leak.

### 11.6. Recording Table

| Snapshot | Heap used | Heap committed | Metaspace used | Direct memory | NMT committed | RSS | PSS | Cgroup current |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Post-warmup | | | | | | | | |
| During batch 1 | | | | | | | | |
| Post-idle 1 | | | | | | | | |
| During batch 2 | | | | | | | | |
| Post-idle 2 | | | | | | | | |

Units must be consistent, e.g., MiB. If a metric is unavailable, write N/A rather than guessing.

## 12. Java Example for Collecting Subsystem Metrics

The snippet below prints heap, memory pools, and buffer pools. It does not retrieve RSS; RSS must be captured from OS or container metrics.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class ProcessMemorySnapshot {
    public static void printJvmMetrics() {
        long now = System.currentTimeMillis();
        System.out.println("snapshot_epoch_ms=" + now);

        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        printUsage("heap", heap);

        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            MemoryUsage usage = pool.getUsage();
            if (usage != null) {
                printUsage("pool." + pool.getName(), usage);
            }
        }

        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            System.out.printf(
                    "buffer.%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }

    private static void printUsage(String name, MemoryUsage usage) {
        System.out.printf(
                "%s used=%d committed=%d max=%d%n",
                name,
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

In a multithreaded environment, beans are read sequentially and do not produce an atomic snapshot of the entire JVM. Record timestamps and capture OS metrics immediately afterward within a short window. If higher precision is required, build a collector recording start/end times for each read.

## 13. Practice with jcmd and Linux

### 13.1. Identifying the Right JVM

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Verify the PID belongs to the right container/service and check process start time.

### 13.2. Capturing Heap and NMT

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

If NMT is not enabled, record it as unavailable. Do not treat an error message as a zero value.

### 13.3. Capturing Process RSS/PSS

~~~bash
grep -E 'VmSize|VmRSS|VmHWM|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

### 13.4. Capturing Cgroup

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

The example paths assume cgroup v2 is mounted at root. In other container runtimes, locate the exact cgroup path via process membership and mount layout.

## 14. Interpretation Limitations

### 14.1. Not an Atomic Snapshot

jcmd, MXBeans, /proc, and cgroup files are read at slightly different instants. If workload fluctuates rapidly, figures may not align perfectly. Record timestamps for each source and collect within a tight window.

### 14.2. Metrics Have Distinct Semantics

Heap used, Metaspace used, BufferPool memoryUsed, NMT committed, and RSS do not share the same definition. Never compare them directly as equivalent quantities.

### 14.3. Shared Pages

RSS reflects resident pages per OS reporting, which can include shared pages. PSS apportions shared pages. When evaluating total cost across multiple JVMs, inspect PSS and cgroup-level accounting.

### 14.4. Allocator Retention

Native allocators may retain freed pages for reuse. RSS failing to drop immediately does not prove a leak. Inspect live allocation profiles or long-term trends.

### 14.5. NMT Blind Spots

NMT tracks a subset of HotSpot allocations, not every malloc/new made by JNI libraries. When RSS climbs while NMT stays flat, switch to native allocator profilers and OS mappings.

### 14.6. JMX Metrics Can Vary Across Vendors

Pool names, detail levels, and certain metrics depend on JDK vendor and version. Record the exact runtime and avoid hardcoding assumptions from one collector across all JVMs.

## 15. Common Misconceptions

1. **"RSS is the heap size."** False. RSS covers all resident pages of the process, not only the heap.
2. **"Heap used plus Metaspace plus direct memory equals RSS."** False. RSS can include pages from those regions plus many others.
3. **"Committed equals resident."** False. Committed memory does not imply pages are resident in RAM.
4. **"Reserved is RAM currently in use."** False. Reserved is primarily virtual address space.
5. **"Metaspace lives inside the Java heap."** False. Metaspace is native memory.
6. **"Direct memory has only one source."** False. BufferPoolMXBean reflects only JVM-exposed buffer pools, not all native allocations.
7. **"Stable NMT means no native leak."** False. Allocations by JNI libraries can fall outside tracking.
8. **"Cgroup memory.current equals process RSS."** False. A cgroup can bill multiple processes, file cache, and kernel memory.
9. **"RSS staying high after freeing proves a leak."** Incomplete. Allocators may retain arenas or pages for reuse.
10. **"A single snapshot is enough to find the root cause."** Insufficient. You need trends across warm-up, load, and idle.
11. **"System.gc() produces an exact live-set snapshot."** Do not assume so. GC may not run as expected and the operation alters system state.
12. **"NMT detail shows every native allocation."** False. Detail only adds call-site info for regions tracked by NMT.
13. **"Summing RSS across multiple JVMs gives unique physical RAM."** It can double-count shared pages; inspect PSS or cgroup accounting.
14. **"Rising Metaspace always means a class loader leak."** False. Legitimate class loading, proxy generation, and warm-up also raise usage.

## 16. Memory Accounting Report Template

A useful report should record:

~~~text
Service / build:
JDK vendor/version/build:
PID / container / cgroup:
Process start time:
JVM flags:
NMT mode:
Workload state:
Snapshot timestamp (UTC):

JVM:
  Heap used / committed / max:
  Metaspace used / committed:
  Compressed class space:
  Direct buffer count / capacity / memoryUsed:
  Mapped buffer count / capacity / memoryUsed:
  NMT reserved / committed by category:

OS:
  RSS:
  PSS:
  Private / shared pages:
  Thread count:
  Relevant mappings:

Container:
  memory.current:
  memory.max:
  memory.stat:
  memory.events:

Interpretation:
  Metrics increasing:
  Metrics stable:
  Candidate memory source:
  Evidence supporting the hypothesis:
  Evidence still missing:
  Next experiment:
~~~

Specify units for every value. Do not mix MB and MiB in the same table without conversion. If a metric is unavailable, write N/A.

## 17. Lab Completion Checklist

- Identified the exact PID, process start time, and container identity.
- Recorded JDK vendor/version/build and JVM flags.
- Captured heap used/committed/max.
- Captured Metaspace and class-space metrics.
- Captured direct/mapped buffer metrics.
- Verified NMT mode and noted if NMT was disabled.
- Captured RSS/PSS and memory mappings from the OS.
- Captured cgroup memory.current/max/stat/events if running in a container.
- Synchronized timestamps and workload states.
- Collected snapshots post-warmup, under load, and post-idle.
- Repeated the workload to establish trends.
- Avoided double-counting subsystem metrics with RSS/NMT.
- Distinguished allocator retention from allocation leaks.
- Selected follow-up tools based on which metrics are climbing.
- Documented data limitations and conclusion confidence.

## Conclusion

Reconciling heap, Metaspace, direct memory, and RSS requires understanding the exact scope of each metric. Heap used describes Java object heap; Metaspace reflects class metadata; BufferPoolMXBean describes JVM-exposed direct/mapped buffer pools; RSS/PSS describes resident pages of the process as reported by the OS. NMT adds visibility into a subset of HotSpot-managed native memory, while cgroup counters reflect memory billed to the entire cgroup.

Collect metrics on the same PID within a short window, record timestamps and workload states, and compare across warm-up, load, and idle. Never add heap, Metaspace, direct memory, NMT, and RSS as independent buckets because they overlap. When heap stays flat while RSS grows, investigate native libraries, allocators, thread stacks, and mappings; when Metaspace grows, examine class loader lifecycles; when direct memory grows, trace buffer ownership. Conclusions are credible only when metrics, timelines, and supporting evidence align behind a verifiable hypothesis.
