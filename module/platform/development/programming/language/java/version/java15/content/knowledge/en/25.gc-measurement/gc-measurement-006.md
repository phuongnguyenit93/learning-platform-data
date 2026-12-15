# Measuring Heap, Metaspace, RSS, and CPU When Evaluating Garbage Collection (Java 15+)

## 1. Objective: Measure the Right Quantities

When a Java application experiences **long GC pauses, rising memory, high CPU, or container OOMKilled**, at least four quantities must be separated:

1. **Java heap:** the JVM memory region used primarily to store Java objects/arrays; managed by the garbage collector.
2. **Metaspace:** memory for class metadata in HotSpot; part of JVM **non-heap** memory, not the regular object heap.
3. **RSS (Resident Set Size):** the physical memory pages currently resident and accounted by the OS to the **process**, which can include Java heap, code, thread stacks, native memory, and other mapped pages.
4. **CPU:** the amount of CPU time used by the process/threads over an interval; distinguish **JVM process CPU**, **system/container-wide CPU**, and **GC pause time**.

These four metrics answer **different questions**. For example, **heap used** may stay flat while **RSS** keeps rising due to direct buffers, native allocations, or many threads. Low **GC pauses** do not guarantee good API p99 if GC workers or application threads are contending for CPU.

This lesson belongs to the **GC Measurement** topic in Java 15, using APIs still supported in modern Java: `MemoryMXBean`, `MemoryPoolMXBean`, `OperatingSystemMXBean`, `GarbageCollectorMXBean`, `jcmd`, Native Memory Tracking (NMT), JFR, and OS tools. The complete example is compiled targeting **Java 17** and verified on **Azul Zulu JDK 24**.

**Key rule:** always record **JDK build, vendor, GC, OS/container, heap size, timestamps, and workload** alongside measurements. Do not compare measurements from different times or scopes and conclude a cause for memory/CPU growth.

## 2. Comparison Table of Metrics

| Metric | Scope | Typical unit | How to obtain | What it is NOT |
| --- | --- | --- | --- | --- |
| **Heap used** | Java heap in use at snapshot time | bytes / MiB | `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Not total process RAM |
| **Heap committed** | Heap guaranteed ready by JVM | bytes / MiB | `getCommitted()` | Not RSS and not live object size |
| **Heap max** | Heap management ceiling known to JVM | bytes / MiB or `-1` | `getMax()`, `-Xmx` setting | Not container total memory limit |
| **Non-heap used** | JVM pools outside Java heap | bytes / MiB | `getNonHeapMemoryUsage()` | Does not include all native allocations |
| **Metaspace used** | HotSpot class metadata pool | bytes / MiB | `MemoryPoolMXBean` named `Metaspace` | Not total non-heap size |
| **RSS** | Process resident physical memory per OS | KiB / MiB | `ps`, `/proc`, OS process tools | Not equal to heap used/committed |
| **Process CPU time** | Total CPU time of JVM process (across threads) | nanoseconds | `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` | Not wall-clock duration |
| **Process CPU load** | Recent CPU activity of the process | ratio 0–1 or negative if unsupported | `getProcessCpuLoad()` | Not GC-only CPU share |
| **GC pause** | Time application threads are paused for GC | ms / histogram | `-Xlog:gc*`, JFR | Not process CPU time |

**Scope note:** NMT (HotSpot) reports **reserved/committed** memory by JVM subsystem; **NMT is not an RSS meter** and does not cover all third-party native libraries. For containers, cgroup v2 `memory.current` is **also not single-process RSS**: it reflects cgroup-charged memory usage, which may include page cache and multiple processes.

## 3. Understanding `MemoryUsage`: used, committed, max, init

The `java.lang.management.MemoryUsage` API exposes four measures:

```text
init       : initial size requested by JVM (may be undefined)
used       : amount currently used
committed  : amount guaranteed available for JVM use
max        : memory management limit (may be undefined)
```

By API contract, `used <= committed`, and when `max` is defined, `committed <= max`. `init` or `max` **may be `-1`**, meaning undefined; **do not divide `-1` by MiB and print negative memory**.

These values are scoped to the **reported JVM memory region**. Never apply `RSS = heap committed + non-heap committed`: physical memory differs from committed memory due to page residency, shared pages, stacks, direct buffers, and various native allocations.

### 3.1. Heap Usage Does Not Necessarily Equal "Live Objects"

`heap.used` is a snapshot of occupied space in the heap. It can include objects **not yet reclaimed at sample time**, including dead objects that a future GC cycle will collect.

Do not claim `heap.used` is the exact "live set" without an appropriate measurement definition. To inspect live-set trends, compare heap used **after equivalent collections**, combined with GC logs, allocation rate, and load profile. **Do not force `System.gc()` in production just to make a clean chart**: explicit GC impacts performance and may not reflect real behavior.

### 3.2. Heap Committed and Heap Max

- `-Xms` affects initial/minimum heap according to VM configuration.
- `-Xmx` configures maximum heap limit for HotSpot.
- `heap.max` generally reflects the heap ceiling used by the running VM configuration.
- `heap.committed` can expand or shrink depending on collector, flags, and memory pressure.

For example, in a process launched with `-Xms64m -Xmx128m`, observed `heap.max` is around **128 MiB**. Yet a **256 MiB container memory limit does not mean `-Xmx256m` is safe**, because non-heap and native memory still require space.

## 4. Measuring Heap and Non-Heap via Standard Java APIs

`MemoryMXBean` belongs to the `java.management` module and is a standard Java SE API. Inside a Java method:

```java
MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

long heapUsedBytes = heap.getUsed();
long heapCommittedBytes = heap.getCommitted();
long heapMaxBytes = heap.getMax();
long nonHeapUsedBytes = nonHeap.getUsed();
```

Imports:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
```

This is a **snippet**; the full runnable program is in Section 8.

To print in MiB:

```java
double usedMiB = heapUsedBytes / 1024.0 / 1024.0;
```

**1 MiB = 1,048,576 bytes**; do not confuse it with decimal MB (1,000,000 bytes). In reports, write **MiB/KiB** or **MB/kB** explicitly instead of unitless numbers like `256`.

### 4.1. Why Is Non-Heap Not All Native Memory?

`MemoryMXBean.getNonHeapMemoryUsage()` sums the non-heap memory pools exposed by the JVM. On HotSpot, pools can include Metaspace, Compressed Class Space, and CodeHeap/Code Cache areas.

Many other native allocations (such as direct buffers, JNI/native libraries, native thread stacks, or GC structures) are not necessarily included in this figure. Therefore, a situation with **heap used = 100 MiB, non-heap used = 30 MiB, RSS = 500 MiB** does not automatically mean "the JVM is misreporting". It indicates you must measure components outside the heap/non-heap pools.

## 5. Measuring Metaspace Accurately

### 5.1. What Is Metaspace?

In modern HotSpot, **Metaspace** manages metadata tied to classes and classloaders. Unlike regular Java objects, class metadata resides in memory managed outside the Java object heap. Metaspace pressure can rise when:

- Loading many classes in one process.
- Dynamically generating classes, proxies, or runtime bytecode.
- Having many long-lived classloaders.
- Retaining references to a classloader, causing a **classloader leak** and preventing unloading.
- Expanding the application, increasing class/classloader counts by design.

**Do not immediately infer a "Metaspace leak" from a few increases.** The JVM may cache metadata and grow the pool during warm-up. Check steady trends in class counts, class unloading, classloader lifecycles, and memory levels under repeated load.

### 5.2. Use `MemoryPoolMXBean` Instead of Guessing Totals

`MemoryPoolMXBean` describes individual heap or non-heap pools. On **HotSpot**, look for the pool named `Metaspace`:

```java
for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.getType() == MemoryType.NON_HEAP
            && pool.getName().equals("Metaspace")) {
        MemoryUsage usage = pool.getUsage();
        if (usage != null) {
            System.out.println("Metaspace used bytes = " + usage.getUsed());
        }
    }
}
```

This is a snippet inside a method with appropriate imports and handling.

**Pool names are implementation-specific:** if a runtime has no pool named `Metaspace` (e.g., another VM), do not fabricate `0` or treat the absence of Metaspace as a data error. Report **not available for this VM** and consult that runtime's management tools.

### 5.3. Distinguishing Metaspace from Compressed Class Space

HotSpot can report `Metaspace` and `Compressed Class Space` separately. They are not the same pool and must not be double-counted in reports. To observe **total class-related native memory**, additionally use `jcmd <PID> VM.metaspace` or NMT's `Class` category (when enabled), rather than summing metrics of unclear scope.

`MaxMetaspaceSize` is a supported HotSpot option, yet **is not a default fix for every leak**. Too tight a cap can trigger `OutOfMemoryError: Metaspace`; fixing a leak requires fixing classloader lifecycles or metadata allocation causes.

## 6. RSS: Physical Process Memory, Not JVM Heap

### 6.1. What Does RSS Measure?

**Resident Set Size (RSS)** is the amount of resident memory pages charged by the OS to a process at measurement time. It differs from:

- **Heap used:** object footprint reported by the JVM.
- **Heap committed:** heap capacity committed by the JVM.
- **Virtual memory size (VSZ/VIRT):** virtual address space, which can be much larger than RSS.
- **NMT reserved:** address space reserved by the JVM; not all of it necessarily resides in RAM.
- **Container memory usage:** cgroup accounting, not necessarily identical to one PID's RSS.

RSS can include parts invisible to `MemoryMXBean`: native allocations, thread stacks, direct buffers, JIT-compiled code, GC metadata, loaded libraries, and file mappings. Shared pages can be accounted according to OS policy; do not mechanically sum RSS across processes to deduce unique physical RAM used.

### 6.2. Measuring RSS on Linux

With the actual PID from `ProcessHandle.current().pid()` or `ps`, in a Linux shell:

```bash
ps -o pid,rss,%cpu -p 12345
```

On many Linux `ps` implementations, the `RSS` column is in **KiB**; `ps`'s `%CPU` column is typically a process-lifetime average or tool-defined metric, **not automatically instantaneous 1-second CPU**.

You can also inspect:

```bash
grep -E 'VmRSS|VmHWM|VmSize' /proc/12345/status
```

- `VmRSS`: RSS reported by the kernel for the process, typically displayed in kB/KiB per Linux interface.
- `VmHWM`: peak resident size (*high-water mark*) if reported by the kernel.
- `VmSize`: virtual address space size; **not** RSS.

When finer detail is needed and permissions allow, Linux may provide `/proc/12345/smaps_rollup` with `Rss:`, though reading it can be costlier and depends on kernel/permissions. Do not poll `smaps_rollup` at high frequency in production without evaluating overhead.

**PIDs change on every run.** Do not copy `12345` literally; it is solely a syntax placeholder.

### 6.3. Measuring Working Set on Windows

With PowerShell and the Java process's actual PID:

```powershell
Get-Process -Id 12345 | Select-Object Id, ProcessName, WorkingSet64, PrivateMemorySize64
```

- `WorkingSet64` reports working set size in bytes, a concept analogous to resident memory on Windows.
- `PrivateMemorySize64` reports **private memory** in Windows terminology; it is **not** Java heap used and does not replace working set.
- Any comparison between Linux RSS and Windows Working Set must state tools/definitions explicitly and not assume exact cross-OS equivalence.

For quick visual inspection, Task Manager/Process Explorer shows process memory, while multi-sample analysis should record timestamped data with explicit units.

### 6.4. Measuring on macOS

One option for observing a process:

```bash
ps -o pid,rss,%cpu -p 12345
```

Check units/formatting in macOS `man ps`; do not assume tools across all operating systems share identical definitions with Linux.

## 7. CPU: Do Not Confuse Elapsed Time with CPU Time

### 7.1. JVM Process CPU Time

`com.sun.management.OperatingSystemMXBean` (module **`jdk.management`**, a management extension provided in modern OpenJDK/HotSpot JDKs) offers:

```java
long cpuNanoseconds = osBean.getProcessCpuTime();
double recentProcessCpuLoad = osBean.getProcessCpuLoad();
```

`getProcessCpuTime()` returns total CPU time consumed by the process in **nanoseconds**, or `-1` if unsupported by the platform. Nanosecond unit representation **does not imply 1 ns precision**. Process CPU includes **application threads and JVM internal threads**, including GC/JIT threads.

`getProcessCpuLoad()` reflects recent process CPU usage as defined by the implementation, and may return a **negative value** when no data is available yet. In particular, the first call or very short intervals may not be representative. Do not interpret a single `0.00` as "GC uses zero CPU".

### 7.2. Computing CPU from Two Snapshots

Capture two timestamps:

```text
wallDeltaNs = wallEndNs - wallStartNs
cpuDeltaNs  = processCpuEndNs - processCpuStartNs

cpuCoreEquivalents = cpuDeltaNs / wallDeltaNs
cpuPercentOfAvailable = 100 * cpuCoreEquivalents / availableProcessors
```

Requires `wallDeltaNs > 0`, non-negative CPU times, and a valid CPU delta. **`cpuCoreEquivalents` can exceed 1** if the process uses multiple cores in parallel. For example, if in 1 second of wall time a process consumes 2 total seconds of CPU time across threads, the value is near **2 core-equivalents**.

`cpuPercentOfAvailable` is a **reference normalization** against `OperatingSystemMXBean.getAvailableProcessors()`, not necessarily identical to `top`'s `%CPU`, Task Manager, or container CPU quota percentage. HotSpot has container-awareness in supported configurations, yet CPU quota/cpuset behavior can vary across JVM builds, cgroups, and flags.

### 7.3. Process CPU Is Not GC CPU

Even if process CPU hits 80%, you cannot conclude **GC consumes 80%**. CPU may come from:

- Application threads handling requests.
- GC worker threads.
- JIT compiler.
- Framework/background workers.
- Native libraries/JNI.

To isolate GC's specific share, use **unified GC logging**, **JFR**, and CPU profiling when appropriate. Avoid guessing from a single process-wide CPU total.

## 8. Runnable Java 17+ Program: Heap, Non-Heap, Metaspace, and CPU

This example uses only supported public APIs. `java.management` is standard Java SE API; `com.sun.management.OperatingSystemMXBean` is a **JDK extension API**, so the program checks `instanceof` and handles VMs that do not provide it.

**Note:** there is no standard `MemoryMXBean.getRSS()` call in Java SE; the program **intentionally prints `rss=OS_TOOL_REQUIRED`** as a reminder to measure RSS via OS/cgroup monitoring. It does not fake RSS by summing heap and non-heap.

Create **`MemoryCpuProbe.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;
import java.lang.management.OperatingSystemMXBean;
import java.util.Locale;

public class MemoryCpuProbe {
    static double mib(long bytes) {
        return bytes / 1024.0 / 1024.0;
    }

    static void showUsage(String name, MemoryUsage usage) {
        System.out.printf(Locale.ROOT,
                "%s.usedMiB=%.2f committedMiB=%.2f maxMiB=%s%n",
                name, mib(usage.getUsed()), mib(usage.getCommitted()),
                usage.getMax() < 0 ? "undefined"
                        : String.format(Locale.ROOT, "%.2f", mib(usage.getMax())));
    }

    public static void main(String[] args) throws InterruptedException {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        showUsage("heap", memory.getHeapMemoryUsage());
        showUsage("nonHeap", memory.getNonHeapMemoryUsage());

        boolean metaspaceFound = false;
        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getType() == MemoryType.NON_HEAP
                    && pool.getName().equals("Metaspace")) {
                MemoryUsage usage = pool.getUsage();
                if (usage != null) {
                    showUsage("metaspace", usage);
                    metaspaceFound = true;
                }
            }
        }
        System.out.println("metaspaceFound=" + metaspaceFound);

        OperatingSystemMXBean baseOs = ManagementFactory.getOperatingSystemMXBean();
        System.out.println("availableProcessors=" + baseOs.getAvailableProcessors());
        System.out.println("pid=" + ProcessHandle.current().pid());

        if (baseOs instanceof com.sun.management.OperatingSystemMXBean os) {
            long wallStart = System.nanoTime();
            long cpuStart = os.getProcessCpuTime();
            Thread.sleep(250);
            long cpuEnd = os.getProcessCpuTime();
            long wallEnd = System.nanoTime();
            if (cpuStart >= 0 && cpuEnd >= cpuStart && wallEnd > wallStart) {
                double cpuCores = (double) (cpuEnd - cpuStart)
                        / (wallEnd - wallStart);
                System.out.printf(Locale.ROOT, "cpuCoreEquivalents=%.4f%n", cpuCores);
                System.out.printf(Locale.ROOT, "cpuPercentOfAvailable=%.2f%%%n",
                        cpuCores * 100.0 / baseOs.getAvailableProcessors());
            } else {
                System.out.println("processCpuTime=unavailable");
            }
            double processLoad = os.getProcessCpuLoad();
            System.out.println("processCpuLoadAvailable=" + (processLoad >= 0.0));
        } else {
            System.out.println("processCpuTime=unavailable");
            System.out.println("processCpuLoadAvailable=false");
        }

        System.out.println("gcBeanCount="
                + ManagementFactory.getGarbageCollectorMXBeans().size());
        System.out.println("rss=OS_TOOL_REQUIRED");

        if (args.length == 1 && "--hold".equals(args[0])) {
            System.out.println("holdingSeconds=20");
            Thread.sleep(20_000);
        }
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 MemoryCpuProbe.java
java -Xms64m -Xmx128m MemoryCpuProbe
```

### 8.1. Stdout from a Verified Run

The code was **compiled with `javac --release 17` and run on Azul Zulu JDK 24**. This is the **exact stdout of one run**, not fixed values expected to match on every machine:

```text
heap.usedMiB=2.11 committedMiB=66.00 maxMiB=128.00
nonHeap.usedMiB=2.42 committedMiB=8.13 maxMiB=undefined
metaspace.usedMiB=0.64 committedMiB=0.81 maxMiB=undefined
metaspaceFound=true
availableProcessors=28
pid=49856
cpuCoreEquivalents=0.0000
cpuPercentOfAvailable=0.00%
processCpuLoadAvailable=true
gcBeanCount=3
rss=OS_TOOL_REQUIRED
```

On another run, **heap, metaspace, CPU, GC beans, PID, processors, and non-heap values can all change** depending on JDK, GC, platform, cgroup, capture timing, and background work. The example runs very briefly and calls `Thread.sleep(250)`, so a CPU time delta near 0 is normal; **do not use this output to benchmark CPU under real load**.

Specifically:
- `maxMiB=undefined` appears because some memory pools report `getMax() == -1`, which **does not mean max = 0**.
- `metaspaceFound=true` is a HotSpot observation in this example; another VM may use different pool names.
- `rss=OS_TOOL_REQUIRED` is an intentional reminder: these Java APIs do not directly report process RSS.
- `gcBeanCount=3` depends on collector; **it is not the number of GC runs executed**. To count collections, query `GarbageCollectorMXBean` instances and understand their counters.

### 8.2. Keeping the Process Alive to Measure RSS via OS Tools

The program supports `--hold` to keep the process alive for **20 seconds**, enough for a quick OS inspection in typical environments:

```bash
java -Xms64m -Xmx128m MemoryCpuProbe --hold
```

When `pid=...` appears, use that PID in a **second terminal**:

Linux:

```bash
ps -o pid,rss,%cpu -p 12345
grep -E 'VmRSS|VmHWM' /proc/12345/status
```

Windows PowerShell:

```powershell
Get-Process -Id 12345 | Select-Object Id, WorkingSet64, PrivateMemorySize64
```

Replace `12345` with the PID printed by the program. Every run has a different PID. If the process exits before measurement, re-run with `--hold` or measure a long-running service process; never query a stale PID from another process.

**Permission note:** some containers/sandboxes disallow reading `/proc/<pid>/status` or querying another user's processes. In that case, use available process/container monitoring rather than relaxing production system permissions.

## 9. Measuring a Running JVM with `jcmd`

With a **HotSpot JDK providing `jcmd` and attach permissions**, run:

```text
jcmd <PID> GC.heap_info
jcmd <PID> VM.metaspace
jcmd <PID> VM.flags
jcmd <PID> VM.command_line
```

- `GC.heap_info`: overview of heap and GC layout by collector.
- `VM.metaspace`: HotSpot-specific Metaspace details, useful when investigating class metadata.
- `VM.flags` and `VM.command_line`: verifies effective runtime and startup JVM flags.
- Output detail varies by JDK/GC; check `jcmd <PID> help` for available commands.

**Do not run `GC.class_histogram` or heap dumps continuously as lightweight metrics**: they can consume significant resources, impact latency, and capture sensitive data. For continuous metrics, prefer MXBeans/JMX, JFR, or a properly operated exporter.

## 10. Native Memory Tracking: When RSS Rises While Heap Stays Flat

### 10.1. Enabling NMT at HotSpot Startup

Native Memory Tracking (NMT) remains a diagnostic tool in modern HotSpot. It must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -Xms256m -Xmx512m -jar app.jar
```

Main levels:

- `off`: no tracking (default if omitted).
- `summary`: summarizes JVM native memory by subsystem such as Java Heap, Class, Thread, Code, and GC.
- `detail`: adds region/call-site details (more detail and higher overhead).

NMT incurs overhead; enable only the necessary level and verify operational impact, especially on CPU/latency-sensitive services.

### 10.2. Capturing a Baseline and Diffing Changes

After application warm-up, run:

```text
jcmd <PID> VM.native_memory summary
jcmd <PID> VM.native_memory baseline
jcmd <PID> VM.native_memory summary.diff
```

Take `baseline` once at a known point, then invoke `summary.diff` later to see **changes since the baseline**. If `detail` is enabled, you can use `detail` or `detail.diff` accordingly. Do not compare a pre-warm-up snapshot with full load and automatically conclude a leak.

**Important NMT limitations:**

- `reserved`: virtual address space reserved by the JVM.
- `committed`: space committed by the JVM; **not equal to RSS**.
- NMT tracks memory managed by HotSpot/JVM; it may **not track all allocations made by external native libraries**.
- Output may not fully reflect shared mappings, file-backed pages, and everything accounted by the OS/cgroup.

Therefore, if **RSS continues to grow while NMT categories stay relatively stable**, investigate `/proc`, direct buffers, JNI, native libraries, threads, memory mappings, or OS tools. **Do not compute `RSS - heap.used` and declare it an exact "native leak".**

## 11. Measuring Container Memory and CPU: Do Not Confuse Process with Cgroup

In Linux Docker/Kubernetes environments, there are at least **three metric layers**:

1. **JVM metrics:** heap, metaspace, GC pauses, Java threads.
2. **Process metrics:** RSS, process CPU time, file descriptors, process memory maps.
3. **Cgroup/container metrics:** total memory/CPU charged to the cgroup, quotas, throttling; may include multiple processes and page cache.

With **cgroups v2**, in environments where these paths correspond to the process's cgroup, you can inspect:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
```

Meaning:

- `memory.current`: memory currently used by the cgroup in **bytes**; not JVM-only RSS.
- `memory.max`: cgroup hard memory limit, or `max` if unlimited at this level.
- `memory.events`: threshold and OOM counters.
- `cpu.stat`: CPU usage in microseconds and other counters; when the controller is active, includes throttle stats.
- `cpu.max`: quota/period, or `max` if unlimited at that cgroup.

Paths and readability vary between cgroups v1/v2, nested cgroups, and container runtimes. **Do not assume** `/sys/fs/cgroup/` is always the Java process's cgroup on every host. On Kubernetes, use official metrics collectors/container monitoring aligned in time with JMX/JFR.

A container with high `memory.current` while process RSS is modest may be explained by page cache or other processes in the cgroup. Conversely, rising RSS alongside `memory.events` and OOMKilled while heap used stays flat points toward **native memory**, not simply tuning Java heap GC.

### 11.1. CPU in Containers

Process CPU can be expressed as **core-equivalents** over an interval, while cgroup metrics report CPU usage and throttling against limits/quotas. A JVM on a 32-core host with a 2-CPU quota should not conclude "30 cores are still free" just because host utilization is low.

When measuring, record separate columns:

```text
process_cpu_cores
container_cpu_usage_cores
container_cpu_limit_cores
container_cpu_throttled_periods_or_time
host_cpu_utilization
```

Do not mix `getProcessCpuLoad()` with `%CPU` from `ps` or `cpu.stat` without normalizing units, CPU counts, and measurement windows.

## 12. Correlating GC Metrics to Find Root Causes

### 12.1. Case A — Heap Used Keeps Growing

If heap used after equivalent GC cycles keeps rising over time, combine:

- Allocation rate.
- GC pause/cycle counts.
- Class histogram/heap dump **when authorized and appropriate**.
- Reference retention, cache growth, queue/buffer backlog.
- Time-aligned plots of heap used and heap committed.

Do not look at heap used once and call it a memory leak. Some caches grow up to a bounded steady size by design.

### 12.2. Case B — Heap Is Flat, Metaspace Grows

Inspect:

- Metaspace pool used/committed.
- Loaded/unloaded class counts (`ClassLoadingMXBean`).
- Classloader lifecycles and dynamic class-generating frameworks.
- `jcmd VM.metaspace` and NMT `Class` category when enabled.
- Trends across warm-up, high load, and after load subsides.

If metadata grows because a framework loads more classes during startup, that may be normal. A **classloader leak** requires evidence that classloaders are not reclaimed and their associated objects remain referenced.

### 12.3. Case C — RSS Grows While Heap/Metaspace Stay Flat

Look for components outside the object heap:

- Direct/native buffers.
- JNI/native libraries.
- Thread count and native stack reservation/commit.
- JVM code cache, GC structures, allocator fragmentation.
- File mappings, shared libraries, and OS-specific page accounting.
- NMT `Thread`, `Code`, `GC`, and other categories; `/proc/<pid>/smaps_rollup` if permitted.

Do not rush to raise `-Xmx`: heap is not necessarily the cause. Likewise, do not assume every RSS gap is a leak; allocators may retain memory for reuse.

### 12.4. Case D — High CPU, Low GC Pauses

Inspect process CPU, container CPU throttling, app profiling, JFR GC events, and GC threads. With concurrent GCs such as ZGC/Shenandoah, **part of GC work runs concurrently**, so CPU overhead can rise even when GC pauses stay short.

Compare **p99 request latency**, throughput, CPU, RSS, and allocation stalls before judging a new collector better or worse.

### 12.5. Case E — Container OOMKilled Despite `heap.max < memory.limit`

Container memory limits encompass more than Java heap: Metaspace, code cache, direct buffers, thread stacks, native allocations, and page cache may all contribute. A `heap.max` below the limit **does not guarantee** the process/container will not OOM.

Investigate on a shared timeline: heap/non-heap pools, process RSS, cgroup `memory.current`, `memory.events`, NMT if available, and thread/direct buffer counts under workload. Check `-Xmx` sizing against the **entire** container memory budget.

## 13. Sampling and Alerting Practices

A single snapshot helps debugging, yet **is insufficient** to prove a root cause. A dashboard should include at least:

| Metric | Scope | Period / data type |
| --- | --- | --- |
| JVM heap used/committed/max | JVM | Gauge, periodic |
| Metaspace used/committed | JVM pool | Gauge, periodic |
| Process RSS / working set | OS process | Gauge, periodic |
| Container memory current/limit | Cgroup | Gauge |
| Process CPU time | OS/JVM | **Cumulative counter**; compute rate from delta |
| Container CPU usage + throttling | Cgroup | Counter; compute rate/delta |
| GC pause durations | JVM GC | Event/histogram |
| GC collection count/time | JVM GC beans | Counter, collector-dependent semantics |
| Class count, live threads | JVM | Gauge |
| Request p95/p99/p99.9 latency | Application | Histogram/summary |

**Synchronize sampling timestamps** and record versions/GC flags. Do not compare RSS during a spike against a heap snapshot taken 10 minutes earlier and claim causation.

For alerting:

- Alert on **memory headroom** using container usage/limit and RSS trends, not just heap used%.
- Alert on **CPU throttling** alongside request p99 and process CPU rate.
- Alert on **long-term Metaspace growth** alongside classloader/class counts, not a single threshold crossing.
- For concurrent collectors, monitor **allocation stalls** and GC cycle metrics, not only pause duration.
- Control label cardinality; do not attach PID or request ID to every long-term time series if it causes series explosion.

### 13.1. Using Tools at Appropriate Levels

- **JMX/MXBeans:** lightweight APIs suitable for periodic metrics.
- **JFR:** observes GC, allocation, CPU/JVM activity distributions under current profiles.
- **`jcmd`:** inspects heap/metaspace/NMT during controlled investigations.
- **OS process tools:** RSS/working set, process CPU, memory maps.
- **Container monitoring:** cgroup memory/CPU/throttling, OOM metrics.
- **Application telemetry:** p99 latency, throughput, and error rate.

Do not run heap dumps, detailed class histograms, or NMT `detail` at high frequency in production without evaluating overhead and sensitive-data risk.

## 14. Common Misconceptions

1. **"`-Xmx` is the RAM limit for the entire process."** False: it is the JVM heap ceiling; native memory and non-heap still exist.
2. **"Heap used equals RSS."** False: different scopes and accounting.
3. **"NMT committed equals RSS."** False: committed does not mean pages are resident.
4. **"Non-heap used equals all native memory."** False: many allocations do not live inside `MemoryMXBean` pools.
5. **"Rising Metaspace definitely means a classloader leak."** False: it may be normal class loading; lifecycle evidence is needed.
6. **"`getMax() == -1` means -1 bytes in use."** False: it means undefined.
7. **"Heap used drops after every GC, so RSS must drop immediately."** False: the JVM/allocator/OS may keep committed/resident pages for reuse.
8. **"`getProcessCpuTime()` is wall time."** False: it is cumulative CPU time, which can exceed wall delta when multiple threads run in parallel.
9. **"Negative `getProcessCpuLoad()` means negative CPU."** False: data is not yet available or unsupported.
10. **"High process CPU is definitely caused by GC."** False: app threads, JIT, and native code also consume CPU.
11. **"Cgroup `memory.current` is JVM RSS."** False: it is cgroup-charged memory, which may include cache and other processes.
12. **"`ps %CPU` always equals the Java CPU ratio."** False: sampling windows and normalization differ.
13. **"RSS rising at one point in time proves a memory leak."** False: trends, mappings, and workload context are required.
14. **"Continuous heap dumps do not affect production."** False: they can cost time, I/O, and contain secrets.
15. **"A GC with low pauses always gives low request p99."** False: you must measure CPU, throughput, stalls, and contention.
16. **"A single measurement on a laptop suffices for production containers."** False: you need the same JDK build, OS, limits, and workload.

## 15. Practical Checklist Before Drawing GC/Memory Conclusions

- [ ] Identified the exact **JDK version/build, vendor, GC, OS, PID, container image, and heap flags**.
- [ ] Measured heap **used/committed/max** and handled `max == -1`?
- [ ] Measured non-heap and isolated **Metaspace** on HotSpot?
- [ ] Obtained **process RSS or Windows Working Set**, rather than guessing from heap?
- [ ] Obtained container `memory.current`, limit, and OOM events if running in a cgroup?
- [ ] Measured CPU time across at least two snapshots with an appropriate **wall-time delta**?
- [ ] Distinguished process CPU, GC CPU, host CPU, and container throttling?
- [ ] Aligned metric timestamps, workload, and warm-up timing?
- [ ] Inspected GC pauses, allocation stalls, and request p99/p99.9?
- [ ] When RSS is high while heap is flat, checked NMT/native buffers/thread stacks?
- [ ] When Metaspace grows, checked class counts and classloader lifecycles?
- [ ] Avoided running heavy tools in production without a plan?
- [ ] Explicitly recorded **MiB/bytes**, PID, CPU ratios, and measurement windows?
- [ ] Based conclusions on **time-series measurements** rather than a single snapshot?

**Conclusion:** Effective GC measurement is more than reading `heap.used`. You must observe **heap, metaspace, RSS, and CPU** together with accurate scopes and units, correlating GC logs, NMT/JFR, and cgroup metrics when needed. **Never treat committed memory or container memory usage as JVM RSS**, never treat process CPU time as GC CPU, and never diagnose a leak from a single isolated snapshot. These principles remain applicable to Java 15+ and modern JDKs.

## 16. Current Official Documentation

- [Oracle Java SE 27 — MemoryMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html): `getHeapMemoryUsage()`, `getNonHeapMemoryUsage()`.
- [Oracle Java SE 27 — MemoryUsage](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryUsage.html): `init`, `used`, `committed`, `max`, `-1` values.
- [Oracle Java SE 27 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): per-pool monitoring and peak usage.
- [Oracle Java SE 27 — OperatingSystemMXBean extension](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): `getProcessCpuTime()`, `getProcessCpuLoad()`, and OS/JVM metric scopes.
- [Oracle JDK 27 — jcmd reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.heap_info`, `VM.metaspace`, `VM.native_memory`.
- [Oracle JDK 27 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/27/vm/native-memory-tracking.html): tracking scope, baselines, categories, and NMT limitations.
- [Oracle JDK 27 — Troubleshooting Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): analyzing JVM/native memory and diagnostic tools.
- [Oracle JDK 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:NativeMemoryTracking`, `-Xms`, `-Xmx`, logging, and JVM settings.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.current`, `memory.max`, `cpu.stat`, `cpu.max`, and units.
- [Docker — Container runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): memory/CPU metrics and cgroup differences.

This lesson uses only official Java APIs and supported tools, clearly distinguishing Java SE APIs from JDK extensions and OS-dependent metrics; it avoids legacy mechanisms and obsolete GC approaches.
