# Using Native Memory Tracking and Scoped Tracking Boundaries

In **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management**, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeout, and load-limit lifecycles; and monitor JVM/container metrics to resolve bottlenecks or leaks. When process or container memory rises while the Java heap does not explain it, **Native Memory Tracking (NMT)** is a key data source for observing several native memory categories managed by the HotSpot JVM.

NMT helps answer which native memory categories the JVM is allocating into, which categories grow over time, and which call sites show notable changes when using `detail` mode. However, NMT is not a measurement of total RSS, does not replace heap dumps, and does not see every allocation made by third-party native libraries. To conclude a leak, define tracking boundaries carefully and correlate NMT with heap metrics, direct buffers, process memory, cgroup stats, and load behavior.

## 1. What Is Native Memory Tracking?

**Native Memory Tracking (NMT)** is a HotSpot JVM feature that tracks certain native allocations and memory regions managed by the JVM itself. NMT categorizes data into groups such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol, Native Memory Tracking, and others depending on JDK version.

NMT is useful when investigating:

- Unusual growth in thread stacks or thread count.
- Metaspace/class metadata growing over time.
- Code cache, compiler, or GC structures growing during warm-up/high load.
- HotSpot-managed native memory increasing while heap used stays steady.
- A JVM allocation category growing between two baseline points.

NMT records data by category and can provide call-site details in `detail` mode. This is diagnostic data, not an exhaustive inventory of every native memory block and its business owner.

### What Scope Does NMT Track?

NMT focuses on memory managed and instrumented by the HotSpot JVM. It does not guarantee coverage of:

- Direct allocations via `malloc`, `mmap`, or custom allocators in application JNI/native libraries.
- Memory managed internally by third-party C/C++ libraries bypassing NMT-tracked paths.
- Total page cache, kernel memory, socket buffers, or container memory accounting.
- Individual Java objects and reference chains retaining heap objects.
- Every direct/mapped region across every JDK version and allocation path.

For direct buffers, cross-check `BufferPoolMXBean`; for custom native code, use library allocator metrics/instrumentation or native tooling. For Java object leaks, use heap histograms, heap dumps, JFR, and GC root analysis.

## 2. Distinguishing Memory Scopes

A common diagnostic error is treating NMT, heap used, RSS, and container memory as interchangeable numbers. They measure different scopes.

| Source | Scope | Question Answered |
|---|---|---|
| JVM heap metrics | JVM-managed object heap | How much object heap is used/committed/max? |
| NMT | HotSpot-tracked native memory categories | In which categories has the JVM reserved/committed native memory? |
| BufferPoolMXBean | JVM-exposed direct/mapped buffer pools | What are the count, capacity, and memory used of direct/mapped buffers? |
| Process RSS/PSS | Resident pages mapped into the process as reported by the kernel | How many resident pages does the process hold, and how much is shared? |
| Cgroup memory | Memory accounted to a cgroup by the kernel | How much memory is the container/Pod using per cgroup accounting? |
| Host memory | Machine-wide memory | How much memory remains on the host, and is there host-wide pressure? |

Metrics can overlap. For instance, the Java heap is part of process memory; NMT reports Java Heap reserved/committed; RSS reflects actually resident pages; cgroups can include file cache and certain kernel memory. Never sum all columns from these sources into a single total.

## 3. Enabling NMT at JVM Startup

NMT must be enabled at JVM startup using `-XX:NativeMemoryTracking`. By default, NMT is off.

Two common modes exist:

- `summary`: tracks aggregate figures by category, suitable for periodic observation and trend comparisons.
- `detail`: tracks finer detail, including call-site/allocation-site information for NMT-instrumented regions; useful when narrowing down an abnormally growing category.

Example enabling summary:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Example enabling detail:

```bash
java -XX:NativeMemoryTracking=detail -jar service.jar
```

NMT cannot be enabled via a `jcmd` command after the JVM has already started with NMT disabled. If NMT is needed on a process where it was disabled, plan a restart with the appropriate option.

### Choosing Summary vs. Detail

| Mode | When to Use | Advantages | Trade-offs |
|---|---|---|---|
| Off | When NMT data is unnecessary or overhead is unacceptable | Zero NMT tracking cost | Cannot query NMT on that process |
| `summary` | Baseline monitoring and category trend tracking | Compact output, easy to compare | Limited call-site info for tracing |
| `detail` | Investigating a category growing from an unknown source | Adds detailed breakdown/call sites | Extra memory/CPU cost and larger output; evaluate overhead |

NMT incurs performance and memory overhead. Impact depends on JDK, workload, mode, and allocation intensity; benchmark in a production-equivalent environment. Use `detail` for targeted investigation windows and evaluate cost before leaving it enabled long-term.

## 4. Basic jcmd Commands

`jcmd` is a diagnostic utility bundled with the JDK. The target process must permit attach; typically, the command must run on the matching host/container namespace under a user with access to the process.

View summary report:

```bash
jcmd <PID> VM.native_memory summary scale=MB
```

View detail report if the JVM started in detail mode:

```bash
jcmd <PID> VM.native_memory detail scale=MB
```

You can pick `KB`, `MB`, or `GB` for display scaling. Changing units alters presentation only, not actual allocations.

A short sampling workflow:

```bash
# 1. Inspect current summary report
jcmd <PID> VM.native_memory summary scale=MB

# 2. Set baseline at the chosen point
jcmd <PID> VM.native_memory baseline

# 3. After a representative load interval, inspect the diff
jcmd <PID> VM.native_memory summary.diff scale=MB
```

Commands must target the exact JVM PID. If a container uses its own PID namespace, the PID visible from the host may differ from the PID inside the container. Verify the target process before running commands and avoid attaching to the wrong JVM.

## 5. Baseline and Diff: Finding Growing Memory Categories

NMT supports setting a baseline mark and viewing deltas against that mark. This is a helpful way to separate startup memory from growth occurring during a workload interval.

### Meaningful Baseline Procedure

1. Start the JVM with NMT `summary` or `detail`.
2. Wait for startup, JIT warm-up, and baseline pool/cache initialization to finish.
3. Record load, request counts, thread counts, connection counts, and relevant config.
4. Run `jcmd <PID> VM.native_memory baseline` to set the mark.
5. Run a representative workload for a defined duration.
6. Run `summary.diff` or `detail.diff` to see which categories grew or shrank.
7. Return load to idle, wait for tasks to finish, and take another sample.
8. Repeat with the same workload to test whether the trend reproduces.

Example viewing summary diff:

```bash
jcmd <PID> VM.native_memory summary.diff scale=MB
```

Example viewing detail diff:

```bash
jcmd <PID> VM.native_memory detail.diff scale=MB
```

Diff values can be positive or negative. Positive values mean the tracked region grew relative to baseline; negative values mean part of the region was freed or shrank. A single increase does not prove a leak: the JVM may be warming up, loading classes, expanding pools, spawning threads, or growing caches with load.

### Picking the Right Baseline Time

If you set the baseline right as the JVM starts, subsequent growth may simply reflect normal startup, class loading, JIT compilation, TLS initialization, connection pools, or caches. If you set the baseline right after a peak load burst, the diff may show memory dropping as pools shrink or work ends.

To investigate leaks, compare multiple cycles with identical characteristics:

- Same application and JDK version.
- Same heap, collector, NMT, and container configuration.
- Same request rate, payload types, concurrency, and load duration.
- Same replica count or equivalent per-process comparison.
- Include an idle or cleanup phase to see if memory stabilizes or drops.

Record the baseline timestamp and workload metadata alongside diff outputs; otherwise, deltas can be misread.

## 6. Understanding Reserved vs. Committed

NMT commonly reports two key metrics:

- **Reserved:** virtual address space the JVM has set aside for a purpose. Reserving address space does not mean the entire region occupies physical RAM.
- **Committed:** space the JVM has committed for use under runtime/OS memory management mechanisms. Committed does not mean all pages are resident in RAM at measurement time.

For example, a region might reserve 2 GiB while committing only 512 MiB. This does not mean the process uses 2 GiB of resident RAM. To understand physical memory impact, correlate with RSS/PSS and cgroup memory.

### Do Not Equate Distinct Metrics

| Metric | Should Not Be Read As |
|---|---|
| NMT reserved | Physical RAM currently occupied |
| NMT committed | Exact process RSS |
| Heap committed | Heap used or live object size |
| Process RSS | Total memory reserved in address space |
| Cgroup `memory.current` | Java heap used |

A committed region may not have all pages resident yet; a resident page may be shared or accounted under another scope. Therefore, differences between NMT committed and RSS do not automatically prove a leak or measurement error.

## 7. Reading Common NMT Categories

Category names and groupings can vary across JDK versions. Use the report from the exact running JVM rather than assuming every version shares the same list or subcategory layout.

| Common Category | Potentially Related Contents | Where to Investigate When Growing |
|---|---|---|
| Java Heap | JVM reserved/committed heap region | Correlate with heap used, committed, max, and GC; NMT does not show live objects |
| Class / Metaspace | Class metadata, class space, and related structures | Class loading, classloaders, dynamic proxy/generation, hot deploy |
| Thread | Thread stacks and thread management structures | Thread count, thread pools, thread leaks, `-Xss`, and native threads |
| Code | Code cache and JIT-related regions | JIT warm-up, code cache usage, compiled methods, and JVM flags |
| GC | Structures supporting the garbage collector | Collector, heap size, region/remembered-set, or collector-specific metadata |
| Compiler | Compiler/JIT-related memory | Warm-up, compiler threads, and compilation workload |
| Internal / Other | Internal allocations or uncategorized groups | Use `detail.diff` and cross-check JDK/libraries; do not conclude from category name alone |
| Symbol | JVM internal symbol/string metadata | Class loading, class/method names, and runtime activity |
| Native Memory Tracking | Memory used by NMT itself | Remember to factor tool overhead into comparisons |

Categories such as `Arena Chunk`, `Logging`, `Module`, `Safepoint`, `Synchronization`, `Serviceability`, `Metaspace`, or `Object Monitors` may appear depending on version/configuration. Do not treat this table as exhaustive or immutable.

### Thread Category Growing

If NMT shows Thread reserved/committed growing, check platform thread count, thread pools, and stack configuration. Each new thread adds stack reservation; committed/resident amounts depend on stack touch activity and OS behavior. Correlate with `jcmd <PID> Thread.print`, thread count metrics, and active worker counts.

If thread counts rise after each batch or request burst without returning to baseline, threads may be created without terminating, executors may be recreated repeatedly, or schedulers may never be shut down. However, the JVM may also keep some runtime threads long-term; compare against a steady baseline and expected configuration.

### Class/Metaspace Category Growing

Class metadata can grow when an application loads additional classes during warm-up or frameworks generate proxies. If it grows continuously across redeploys/plugin reloads, investigate old classloaders still reachable via threads, `ThreadLocal`s, static registries, or drivers.

Correlate NMT with class loading/unloading metrics and:

```bash
jcmd <PID> VM.classloader_stats
```

Exact commands and output details depend on the JDK. NMT shows memory by category; classloader statistics show class/loader counts. To determine retention paths, use a heap dump and GC root analysis.

### Code/Compiler Category Growing

Code cache or compiler memory can grow during JIT warm-up and then stabilize. Do not conclude a leak from a single diff taken right after traffic ramps up. Check code cache usage, compilation activity, and uptime since startup.

### GC Category Growing

Collectors may expand internal structures with heap size, region count, thread count, or workload. Growth can be normal behavior. Cross-check collector type, GC logs, heap configuration, and runtime duration before concluding an anomaly.

## 8. Detail Mode and Call Sites

When the JVM starts with `-XX:NativeMemoryTracking=detail`, NMT can provide finer detail on allocation sites/call sites within instrumented categories.

```bash
jcmd <PID> VM.native_memory detail scale=MB
```

And view changes from baseline:

```bash
jcmd <PID> VM.native_memory detail.diff scale=MB
```

Detail mode helps narrow down which call sites correspond to rising reserved/committed amounts. However, a call site is not necessarily the business method directly causing a leak; it may be a shared allocator/runtime path used by many components. Connect it with stack traces, workload, and code paths.

Detail output can be huge and hard to read. Start with summary to pick a category, then use detail to inspect that category. Do not export full detail reports at high frequency without evaluating overhead and storage cost.

## 9. NMT Does Not Replace Other Memory Tools

Each tool has its own scope. Combining them helps avoid false conclusions.

| Tool | Best Scope | Does Not Replace |
|---|---|---|
| NMT | HotSpot-managed native memory categories; baseline/diff and call sites | Heap dumps, native allocator profilers, or RSS/cgroup |
| Heap histogram/dump | Java objects, instance counts, retained heap, paths to GC roots | Third-party library native memory |
| JFR | Allocation samples, GC, threads, locks, runtime events | Complete measurement of all native allocations or dangling pointers |
| `BufferPoolMXBean` | JVM-exposed direct/mapped buffer pools | All JNI/native allocations |
| Native allocator instrumentation | Allocations/frees in the instrumented allocator or library | Memory from uninstrumented allocators |
| ASan/Valgrind | Lifetime and allocation bugs in instrumented/hosted native code | Production memory accounting |
| `/proc`, `smaps`, RSS/PSS | Process-level resident memory and mappings | Precise breakdown by JVM category |
| cgroup memory metrics | Container/Pod memory accounting | Distinguishing Java objects or specific native call sites |

If heap used rises and a heap dump shows growing retained objects, NMT is not the primary tool to find the retaining objects. If RSS grows while NMT stays nearly flat, investigate allocations outside NMT's scope, mapped files, direct buffers, JNI/native libraries, and kernel/cgroup accounting.

## 10. Correlating NMT with Process RSS/PSS

On Linux, process RSS and PSS can be inspected via procfs:

```bash
# Summary RSS and process memory info
grep -E 'VmRSS|VmSize|VmData|VmStk' /proc/<PID>/status

# Aggregated RSS/PSS by mapping if kernel supports it
cat /proc/<PID>/smaps_rollup

# Detailed mappings
cat /proc/<PID>/smaps
```

- **RSS (Resident Set Size):** total resident pages mapped into the process; shared pages can be counted in the RSS of multiple processes.
- **PSS (Proportional Set Size):** splits shared pages proportionally across processes mapping them, helping estimate resident memory attributable to the process.
- **VmSize:** process virtual address space; not physical RAM currently used.

NMT committed can differ from RSS because committed and resident are distinct concepts. RSS can also include native libraries, file mappings, mapped page cache, stacks, and regions NMT does not track.

### Combined Interpretation Guide

| NMT | RSS/PSS | Hypothesis to Test |
|---|---|---|
| Rising | Rising | Tracked HotSpot categories may contribute to growth; inspect categories/call sites |
| Rising | Stable | Reserved/committed may have grown without matching residency yet; check region type and timing |
| Stable | Rising | Likely allocations outside NMT scope, rising page residency, mapped files, native libraries, or other accounting |
| Dropping | Rising | Old regions may have been released while other regions became resident; check mappings and workload |

These are investigative leads, not automatic conclusions. Sample at the same timestamps and on the same process for comparison.

## 11. Correlating with Cgroup/Container Memory

Container memory is commonly monitored at the cgroup level. With cgroup v2, common files include:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

`memory.current` is current memory per cgroup accounting; `memory.max` is the hard limit or `max`; `memory.stat` breaks down groups such as anonymous/file/kernel depending on kernel; `memory.events` provides counters like `high`, `max`, `oom`, or `oom_kill` depending on kernel.

Inside a container namespace, paths may differ or `/sys/fs/cgroup` may reflect a private cgroup namespace. Identify the process's actual cgroup rather than assuming host and container paths match.

### Why Is Cgroup Memory Larger Than Heap and NMT?

Cgroups can account for:

- Anonymous memory from heap and native allocations.
- File-backed memory and page cache per kernel accounting.
- Certain kernel memory, socket buffers, or cgroup structures depending on kernel/config.
- Memory of helper processes or multiple processes sharing the same cgroup.

Thus, cgroup memory does not equal `heap used + NMT committed`. Numbers can diverge due to scope, accounting, and residency.

### Correlation Example

A JVM has 1.8 GiB heap used, NMT committed native/heap categories totaling ~2.6 GiB per report, process RSS of 3.4 GiB, and cgroup `memory.current` of 4.1 GiB. You cannot subtract 2.6 from 4.1 and conclude a 1.5 GiB leak. Inspect heap committed/reserved, RSS/PSS mappings, direct buffers, thread stacks, native libraries, page cache, file mappings, and other processes in the cgroup. These figures are solely an illustration showing how measurement scopes differ.

## 12. Monitoring Direct Buffers and Native Libraries Outside NMT

### BufferPoolMXBean

The JVM can expose buffer pool metrics via `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

`memoryUsed` and `totalCapacity` are distinct metrics; exact accounting depends on the implementation. Track `direct` and `mapped` pools if provided by the JVM. Compare alongside heap, RSS, and cgroup to spot direct/mapped memory growth.

### JNI and Custom Allocators

If a JNI library calls `malloc`/`free` directly, NMT may not record those allocations. Instrument the allocator or wrapper managing native resources, e.g., tracking outstanding bytes by component/pool and allocation/free counts. If the library exposes allocator statistics or diagnostic APIs, use them alongside RSS/PSS.

For C/C++ code, ASan/LSan, Valgrind Massif/Memcheck, or native profilers can be used in test/staging environments. Which tool fits depends on the allocator, platform, instrumentation support, and acceptable overhead.

## 13. Workflow for Detecting Native Memory Leaks Using NMT

A repeatable workflow:

1. **Enable NMT:** start the JVM with `summary`; use `detail` if call sites are needed and overhead is acceptable.
2. **Record steady baseline:** wait for startup, warm-up, and pools/caches to reach normal state.
3. **Record workload:** request rate, concurrency, thread count, connection count, batch size, runtime duration, and app version.
4. **Set baseline:** run `jcmd <PID> VM.native_memory baseline`.
5. **Apply representative load:** run the same workload long enough to observe trends, not just a short burst.
6. **Capture diff:** use `summary.diff`; pick significantly growing categories and then inspect `detail.diff` if `detail` is enabled.
7. **Return to idle:** wait for requests, tasks, and pool cleanup; re-collect NMT, RSS/PSS, cgroup, and JVM metrics.
8. **Repeat cycles:** verify whether the increase keeps climbing across rounds under identical conditions or stabilizes at a new level.
9. **Isolate the owner:** for Thread/Class/Code/GC, cross-check corresponding metrics; for Internal/Other, use `detail` and profilers; for increases NMT cannot explain, investigate native libraries/direct/mapped memory.
10. **Verify experimentally:** reduce load, disable a component, or fix lifecycle in a test environment; verify outstanding memory stops growing or returns toward baseline.

Do not call a growing category a leak based on a single diff. Growth can be legitimate from cache/pool expansion, class loading, JIT, thread counts, or regions reserved/committed on demand.

## 14. Example: RSS Grows While NMT Remains Nearly Flat

A Java service runs in a container with a 4 GiB memory limit. Over several hours, RSS climbs from 2.2 GiB to 3.3 GiB. Post-GC heap used stays steady around 1.1 GiB. NMT `summary.diff` shows HotSpot categories increasing only slightly.

Do not conclude the JVM has no issue simply because NMT is flat. Investigators should check:

- Direct/mapped buffers via `BufferPoolMXBean`.
- JNI or C/C++ library native allocations untracked by NMT.
- Memory mappings and file-backed pages in `/proc/<PID>/smaps_rollup`/`smaps`.
- Thread count and native stacks if threads grow unexpectedly.
- `memory.stat` and `memory.current` for anonymous, file, and kernel accounting.
- Other processes in the same cgroup if metric scope spans multiple processes.

Suppose direct buffer memory grows alongside RSS and fails to drop after requests complete. That points toward buffer lifecycle/pool retention. If RSS rises primarily in file-backed mappings, review how the application maps/reads files and page cache behavior. If anonymous memory climbs without NMT explanation, focus on JNI/native libraries or allocators outside HotSpot.

## 15. Example: NMT Thread Grows with Each Load Batch

A JVM runs with NMT summary enabled. After warm-up, operations sets a baseline. After each file-processing batch, NMT Thread committed rises and the process's native thread count rises too. After load ends, thread count does not drop.

Hypotheses include:

- Each job creates a new executor without shutting it down.
- A native library spawns background threads without lifecycle cleanup.
- A thread pool scales up with load and retains workers long-term per idle timeout policy.
- Threads are blocked and cannot exit.

Correlate `jcmd <PID> Thread.print`, thread count metrics, thread dumps over time, and the NMT Thread category. If thread count climbs alongside per-request/job executors, move the executor to an appropriate scope and shut it down per lifecycle. If thread count is stable while reserved/committed changes due to stack activity, analyze further before concluding.

## 16. Limitations to Keep in Mind When Using NMT

- NMT must be enabled at JVM startup; it cannot be turned on retroactively for a running process where it was disabled.
- NMT tracks HotSpot-instrumented regions, not every JNI/third-party native library allocation or all kernel memory.
- `reserved` is not resident RAM; `committed` does not equate to RSS.
- NMT does not show which Java objects retain the heap; use heap dumps/GC roots for that.
- NMT `detail` generates large output and higher overhead; use it purposefully.
- Categories and subcategories can change between JDK versions; read the actual runtime's report.
- A positive diff does not prove a leak by itself; you need a steady baseline, comparable workload, and multi-cycle trends.
- NMT is per-JVM-process data; cgroups/Pods can contain additional processes and different memory accounting.
- `BufferPoolMXBean`, allocator metrics, RSS/PSS, and cgroup metrics cover gaps NMT does not explain.
- Diagnostic commands can consume CPU, memory, or generate large output; choose frequency and timing wisely.

## 17. Operational Checklist

Before enabling or using NMT in an investigation, verify:

1. Exact PID and exact JVM/container experiencing the issue.
2. NMT was enabled at startup and whether the active mode is `summary` or `detail`.
3. JDK version, collector, and JVM flags are recorded.
4. Baseline is set after startup/warm-up in a comparable state.
5. Workload and elapsed duration between diffs are clearly documented.
6. NMT reserved/committed are distinguished from RSS/PSS and cgroup memory.
7. Heap metrics and GC logs are correlated to separate Java heap from native memory.
8. Direct buffers, threads, classloaders, and native libraries have appropriate complementary metrics.
9. Growing categories are verified across multiple cycles rather than concluded from one snapshot.
10. If using `detail` or heap/native dumps, overhead, storage space, and sensitive data are managed.

## 18. Key Takeaways

- Native Memory Tracking is a mechanism for tracking several HotSpot JVM-managed native memory categories.
- Enable NMT at startup with `-XX:NativeMemoryTracking=summary` or `detail`; it is off by default.
- Use `jcmd <PID> VM.native_memory baseline` and `summary.diff`/`detail.diff` to compare changes over time.
- `reserved` is pre-reserved virtual address space; `committed` is committed space; neither equates to RSS.
- NMT categories help isolate Thread, Class/Metaspace, Code, GC, and internal groups; exact category names depend on the JDK.
- NMT does not replace heap dumps, `BufferPoolMXBean`, native allocator metrics, RSS/PSS, or cgroup memory.
- If RSS climbs while NMT stays flat, investigate direct/native allocations outside NMT scope, memory mappings, kernel accounting, and other processes.
- If a category grows, compare steady baselines across equivalent workloads and verify with specialized metrics/tools before concluding a leak.

Using NMT within its proper scope clarifies which HotSpot native memory groups are shifting and signals when to switch to other tools. Combining NMT with heap metrics, direct buffers, RSS/PSS, and cgroup data yields a clear enough memory picture to distinguish valid growth, GC/heap pressure, and native memory leaks.
