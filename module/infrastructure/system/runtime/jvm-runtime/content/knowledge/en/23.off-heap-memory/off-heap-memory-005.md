# Native Memory Tracking and Startup Enablement Requirements

## Lesson Objectives

After this lesson, you will be able to:

- Explain which types of memory Native Memory Tracking (NMT) tracks in the HotSpot JVM and which regions lie outside its scope.
- Distinguish `reserved`, `committed`, and resident memory/RSS when reading native memory reports.
- Choose between NMT `summary` and `detail` according to the investigation goal.
- Enable NMT properly at JVM startup and understand why it cannot be enabled retroactively on a running process.
- Use `jcmd VM.native_memory` to view summaries, create baselines, and compare growth over time.
- Interpret `Class`, `Thread`, `Code`, `GC`, `Compiler`, `Internal`, and other categories.
- Combine NMT with `BufferPoolMXBean`, heap dumps, JFR, and OS tools to locate sources of memory growth.
- Evaluate NMT overhead and limitations, and plan data collection in production environments.

## 1. Why Track Native Memory?

A Java process uses many memory regions outside the Java heap. When a service runs for a long time, RSS or container memory can grow even if heap occupancy does not rise proportionally. Looking only at heap dumps or heap charts risks missing the root cause.

Off-heap regions typically include:

- Metaspace and class metadata.
- Platform thread native stacks.
- JIT code cache.
- Internal GC and compiler data structures.
- Direct/mapped buffers and native regions for I/O.
- JNI libraries, allocators, memory mappings, and regions managed by native code.
- Runtime structures, symbol tables, arenas, and serviceability data.

Some regions are managed directly by HotSpot; others are allocated by JDK libraries, third-party libraries, or the operating system. Not all of them appear in the same tool or in the same statistic group.

**Native Memory Tracking (NMT)** is a HotSpot feature that records the amount of memory reserved/committed by internal JVM components by category and, at the detail level, by call site. NMT helps answer the question: "Which native memory regions is HotSpot using or holding, and which category is growing?"

NMT is neither a heap profiler nor a tool that measures total RSS. It must be combined with OS metrics, buffer pool metrics, heap analysis, and native tools for a complete process investigation.

## 2. What Does NMT Track and What Does It Not Track?

### 2.1. Tracking Scope

NMT records allocations/reservations managed and tagged by HotSpot. Reports are typically divided into categories such as:

| Common NMT category | General contents |
|---|---|
| `Java Heap` | Heap address range and memory reserved/committed by the JVM |
| `Class` | Class metadata, Metaspace, and class-loading related structures |
| `Thread` | Native thread stacks and certain thread-management structures |
| `Code` | Code cache holding JIT-generated machine code |
| `GC` | Native structures serving the garbage collector |
| `Compiler` | Memory for the compiler and compilation structures |
| `Internal` | Internal JVM allocations not classified into another specific category |
| `Symbol` | VM internal symbols and strings |
| `Native Memory Tracking` | Memory used by the NMT mechanism itself |
| `Arena Chunk` and `Other` | Other arena/structure categories depending on JDK and implementation |

Category names, classification, and displayed fields depend on the HotSpot version. Inspect the headers and categories in the output of the exact JDK running.

### 2.2. Regions NMT Does Not Fully Cover

NMT does not track every native allocation in the process. Sources that may fall outside scope or remain under-classified include:

- `malloc()`/`mmap()` called directly by JNI libraries or third-party C/C++ libraries.
- Internal allocations by certain JDK class libraries not instrumented by HotSpot NMT.
- Memory of drivers, agents, or external native libraries outside the JVM.
- File-backed mappings, shared memory, and OS-managed regions that do not pass through NMT-tracked allocation paths.
- Allocator overhead, fragmentation, or resident pages not directly reflected by NMT committed figures.

Therefore, if RSS rises sharply while total NMT stays nearly flat, you cannot conclude the OS metric is wrong. Memory growth may come from native libraries, mappings, allocator fragmentation, or regions outside NMT's scope.

### 2.3. NMT Does Not Explain Live Java Objects

NMT does not show which Java objects hold the heap or which objects reference one another. To find memory leaks in the Java heap, use heap dumps and tools like Eclipse MAT. NMT includes a `Java Heap` category reporting reserved/committed heap space, but does not replace histograms, dominator trees, or retained-size analysis.

## 3. Distinguishing Reserved, Committed, and RSS

These three concepts are easily confused when reading native memory reports.

### 3.1. Reserved Memory

`Reserved` is the virtual address range set aside by the JVM for potential use. Reserving does not mean the entire range has physical backing memory or occupies equivalent RAM.

For example, the JVM can reserve a large heap region to have contiguous address space, while committing only a portion based on demand and collector/OS policies.

### 3.2. Committed Memory

`Committed` is the amount the JVM has committed for use according to the runtime/OS memory management mechanism. Committed is generally closer to backed memory than reserved, yet still does not equal the exact number of bytes resident in RAM at every point in time.

Commit, page-in, page-out, and residency depend on the OS, paging policies, memory mappings, and how the JVM manages each region.

### 3.3. RSS / Resident Memory

RSS (Resident Set Size) reflects the process pages currently resident in RAM as measured by the OS. RSS may include:

- Resident heap and native memory pages.
- Shared libraries or file-backed mappings.
- Thread stack pages.
- Mappings and allocations outside NMT's scope.

RSS also handles shared page accounting in its own way and can vary across tools. Do not sum all NMT categories expecting an exact match to RSS.

```mermaid
flowchart TB
    A[Process virtual address space] --> B[Reserved regions]
    B --> C[Committed regions]
    C --> D[Resident pages]
    A --> E[Other mappings / shared / native allocations]
    E --> D
    B -. not all are committed .-> F[Reserved but uncommitted]
```

The diagram shows conceptual relationships. Reserved, committed, and resident are not three sets that can be simply added or subtracted on every operating system.

### 3.4. Example Reading a Line of NMT

A report may display something like:

```text
-                    Java Heap (reserved=4096MB, committed=1024MB)
                            (mmap: reserved=4096MB, committed=1024MB)
```

This is an illustrative example. You can interpret that the JVM reserved 4 GiB of address space for the heap and committed 1 GiB at report time. You cannot conclude heap RSS is exactly 1 GiB from this line alone.

## 4. Crucial Requirement: Enable NMT at JVM Startup

### 4.1. NMT Is Off by Default

Native Memory Tracking is typically `off` by default. To get NMT data, start the JVM with the appropriate option:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Or enable detail level:

```bash
java -XX:NativeMemoryTracking=detail -jar application.jar
```

Common values:

| Value | Meaning |
|---|---|
| `off` | Disables NMT; typically the default |
| `summary` | Tracks overall statistics by group/category |
| `detail` | Tracks finer detail, including allocation call sites and virtual memory map info where supported by the JDK |

### 4.2. Cannot Be Enabled Retroactively for a Running Process

NMT needs to be initialized during JVM startup to instrument and record allocations/reservations from the beginning. You cannot use `jcmd` to fully turn on NMT for an already running JVM that started without tracking enabled.

If you query a process that did not enable NMT, `VM.native_memory` will report that NMT is not enabled or lacks corresponding data. The way to handle this is to schedule a process restart with the right flag, then capture a new baseline.

This is why NMT must be decided before deploying or before restarting a service for investigation. Enabling NMT after RSS has already risen cannot recover allocation history prior to enablement.

### 4.3. Choosing the Tracking Level Upfront

- Choose `summary` when you need memory category trends with lower tracking cost.
- Choose `detail` when you need to identify HotSpot native allocation call sites or need finer information about memory regions.
- If unsure whether detail is needed, you can start with summary in a controlled restart, then use detail in a dedicated deep-dive run.

Do not assume switching from summary to detail while a process is running will reconstruct complete historical detail. Check JDK limits; typically the tracking level is selected at startup.

## 5. Overhead and Choosing Environments for NMT

NMT requires extra metadata and allocation-recording work. Therefore, it can increase memory usage and reduce performance to an extent depending on workload, JDK, and tracking level. `detail` generally has higher cost than `summary`.

Some HotSpot documentation notes performance overhead of a few percent, sometimes around 5–10% in certain workloads; this is not a fixed figure for every application. Measure on the real JDK and workload before enabling it broadly.

Selection guidance:

| Goal | Level to consider | Notes |
|---|---|---|
| Tracking native memory trends in a controlled run | `summary` | Less detail, suited for isolating a growing category |
| Investigating an abnormally growing HotSpot category | `detail` | Can provide deeper call sites; higher overhead |
| Comparing memory across load test phases | `summary` or `detail` depending on question | Keep the same tracking level across comparisons |
| Latency-sensitive production | Evaluate overhead first, controlled rollout | Do not enable detail broadly without measuring |
| Running process with NMT off | Requires restart to collect NMT | Cannot be enabled retroactively in full |

If you need to identify a native leak in a third-party library, NMT may still be insufficient even at `detail`; a native profiler, allocator profiling, or OS mapping inspection may be required.

## 6. Viewing Reports with `jcmd VM.native_memory`

`jcmd` attaches to a running JVM and sends diagnostic commands. The commands below are common examples on HotSpot; exact syntax and attach permissions depend on JDK/OS.

### 6.1. Viewing Summary

```bash
jcmd <pid> VM.native_memory summary
```

You can request readable units:

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

Reports usually include total reserved/committed and a per-category breakdown. Record the timestamp, PID, JDK, and tracking level for accurate comparisons.

### 6.2. Viewing Detail

```bash
jcmd <pid> VM.native_memory detail scale=MB
```

At `detail` level, output can contain call sites/stack traces of NMT-tracked allocations and virtual memory map details. This helps pinpoint the HotSpot component or call path creating the memory region.

Detail does not contain stack traces for every native allocation in the process. If an allocation originates from a library outside HotSpot's instrumentation scope, it may not appear.

### 6.3. Checking NMT Status

```bash
jcmd <pid> VM.native_memory
```

Output shows tracking status and NMT capabilities supported by the JVM. If unsure which commands are available, run:

```bash
jcmd <pid> help VM.native_memory
```

or list commands:

```bash
jcmd <pid> help
```

Do not target the wrong PID or run commands on a JVM without NMT enabled and conclude native memory is zero.

## 7. Baseline and Diff: Finding the Growing Category

A single snapshot only shows state at one moment. To find growth sources, create a baseline and compare after running a workload.

### 7.1. Basic Workflow

```bash
# 1. Create baseline after startup/warm-up
jcmd <pid> VM.native_memory baseline

# 2. Run a representative workload for a period of time

# 3. Compare summary against baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

`summary.diff` displays changes relative to the baseline by category. Depending on output, increases/decreases in reserved and committed are visible.

### 7.2. Detail Diff

If the JVM started with `detail`, you can view detailed changes:

```bash
jcmd <pid> VM.native_memory detail.diff scale=MB
```

Detail diff helps locate call sites or memory regions that grew during the measurement window. It is useful when summary shows `Thread`, `Class`, `Code`, or `Internal` growing without revealing the specific allocation path.

### 7.3. Measuring Across Multiple Phases

An investigation workflow can use multiple checkpoints:

1. After warm-up finishes, create baseline A.
2. Run a steady workload for 10–15 minutes, capture summary diff A.
3. Stop workload and allow cleanup/GC/runtime to settle, create baseline B if needed.
4. Run a different workload or increase concurrency, capture diff B.
5. Compare growing categories and call sites across phases.

Durations are examples only. Choose them based on workload lifetime and memory growth rate. Keep the same PID; if the JVM restarts, the old baseline is meaningless for the new process.

### 7.4. A Growing Diff Is Not Automatically a Leak

A growing category can represent normal growth:

- Increasing thread counts grow thread stacks and thread structures.
- Class loading grows Metaspace/class metadata.
- JIT warm-up grows the code cache.
- GC expands internal structures based on heap/workload.
- Native buffer pools or caches grow with concurrency.

To suspect a leak, observe trends across multiple workload cycles and after the workload finishes. If memory continues rising monotonically without a lifecycle reason, investigate deeper.

## 8. Interpreting Common Categories

### 8.1. `Class`

The `Class` category relates to class metadata and class loading structures. Growing Metaspace can be normal as an application loads more classes or generates proxies/lambdas/generated classes.

If it grows continuously across redeploys or after plugins/modules unload, check:

- Whether `ClassLoader` remains retained by threads, `ThreadLocal`, static registries, or JNI global references.
- Whether classes/proxies are generated repeatedly due to cache or framework settings.
- Whether class unloading occurs once a class loader is no longer reachable.
- How Metaspace committed/reserved and class counts change.

NMT shows memory per category; to locate specific classes/class loaders, use classloader statistics, heap dumps, or corresponding tools.

### 8.2. `Thread`

The `Thread` category can reflect native stacks and thread management structures. When platform thread counts increase, native stack reservations can grow significantly.

Investigate:

- Live platform thread count and peak thread count.
- Whether thread pools create unbounded threads.
- Whether `-Xss` is set larger than needed for call depth.
- Whether threads leak due to unclosed executors or threads waiting indefinitely.

Virtual threads do not imply a separate native stack per virtual thread. Virtual threads mount onto carrier platform threads; virtual thread stacks/chunks use a different storage model. Do not multiply virtual thread count by `-Xss` to estimate native stacks.

### 8.3. `Code`

The `Code` category generally relates to the code cache storing JIT-compiled machine code. Growth during warm-up can be normal. If the code cache nears full or hits thresholds, check code cache usage, compilation logs, and compiler activity.

Correlate NMT with code cache statistics and compiler logs/diagnostics; do not conclude a code cache leak from a single rising snapshot.

### 8.4. `GC`

The `GC` category holds native structures serving collectors, such as metadata/bitmap/remembered-set-related structures depending on the collector. Sizes can depend on heap size, region count, collector, and workload.

If `GC` increases, correlate heap capacity, collector, region size, region count, GC logs, and flags. A larger heap can entail larger GC structures without a leak.

### 8.5. `Compiler` and `Internal`

`Compiler` relates to memory for the JIT/compiler. `Internal` is a catch-all category for various HotSpot internal allocations. Use `detail` to inspect call sites if needed, keeping in mind categories are implementation classifications that can vary across JDKs.

### 8.6. `Native Memory Tracking`

NMT uses memory itself to track allocations. When tracking is enabled, this category can appear in reports. It is part of the overhead to account for when comparing a run with NMT on against a run with NMT off.

## 9. Correlating NMT with Other Tools

### 9.1. NMT and OS RSS

On Linux, process memory can be inspected with:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
```

`smaps_rollup` and `pmap` provide OS-level mapping/resident/dirty page views. On Windows, Process Explorer or VMMap can help analyze virtual memory, committed, and working set.

If NMT committed rises alongside RSS, the corresponding category is a good investigation lead. If RSS rises while NMT does not rise proportionally, examine allocations outside NMT, shared/file-backed mappings, allocator fragmentation, and native libraries.

### 9.2. Direct Buffer Metrics

NIO direct/mapped buffers can be monitored via `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s: count=%d, memoryUsed=%d, totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

Common pools may be named `direct` and `mapped`, depending on the runtime. Metrics show buffer count, memory used, and total capacity per pool. They complement NIO buffer visibility but do not report all native memory.

### 9.3. NMT and Heap Dumps

- NMT: tracks native memory regions managed by HotSpot.
- Heap dump: live Java objects, object graph, dominators, and retained sizes.
- JFR: allocations, GC, threads, CPU, and events on a timeline.
- OS memory maps: RSS, mappings, resident/dirty pages, and regions outside the JVM.

Combining tools helps separate heap leaks, native allocation growth, thread stack growth, class metadata growth, and memory mappings.

## 10. Example Investigation of Growing Native Memory

Suppose a service's RSS rises from 1.5 GiB to 3 GiB over several hours, while post-GC heap occupancy remains relatively stable.

Workflow:

1. Verify the JVM enabled NMT at startup via `jcmd <pid> VM.native_memory`.
2. Capture `summary scale=MB` to record current state.
3. Observe a representative workload and capture `summary.diff scale=MB` after an interval.
4. Identify the category growing most clearly, such as `Thread`, `Class`, `Code`, or `Internal`.
5. If needed, restart the next run with `detail` and use `detail.diff` to locate HotSpot call sites.
6. Correlate thread count, class loader statistics, code cache, GC logs, and direct buffer metrics.
7. Compare NMT committed with RSS/`smaps_rollup`.
8. If RSS grows while NMT stays flat, use native allocator profilers, OS mapping inspection, or JNI library tools to locate external sources.
9. After the workload stops, observe whether memory drops/stabilizes; distinguish intentional caching from leaks.
10. Re-verify after fixing under the same workload and the same NMT level.

### 10.1. Hypothetical Example of Category Diff

```text
Category         Reserved change     Committed change
Thread           +128 MB              +64 MB
Class             +12 MB              +10 MB
Code               +4 MB               +4 MB
GC                 +2 MB               +2 MB
Internal           +1 MB               +1 MB
```

These numbers only illustrate how to read output, not real measurements. Notable `Thread` growth suggests inspecting thread count, thread stacks, and executor lifecycles. There is not yet enough data to conclude a thread leak: compare actual thread counts and check whether threads exit after workload drops.

## 11. Operational Requirements and Security Considerations

### 11.1. NMT Must Be Planned at Startup

If NMT is needed in test/performance environments, add the flag to the right JVM launch command or container entrypoint. Inspect the actual command line after deployment, as wrapper scripts or orchestration may override `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, or other environment variables.

Do not assume NMT is enabled merely because a manifest lists the flag. Verify with `jcmd` against the running PID.

### 11.2. Attach Permissions and Production Environments

`jcmd` must attach to the process and can be restricted by user identity, container namespaces, PID visibility, or security policies. Run under the appropriate user and inside the right container/host namespace.

Do not broaden attach permissions or run diagnostic commands as privileged accounts unnecessarily. Collect NMT outputs per operational procedures and protect log files as internal system data.

### 11.3. Keep Conditions Consistent When Comparing

Comparing NMT across two builds requires consistency in:

- JDK vendor/version and NMT level.
- Heap/collector flags and CPU/memory limits.
- Workload, concurrency, warm-up, and measurement duration.
- Service state (startup, steady state, shutdown).

If NMT level, JDK, or workload changes simultaneously, memory differences cannot be attributed solely to code changes.

## 12. Common Mistakes

| Mistake | Consequence | Better practice |
|---|---|---|
| Trying to enable NMT with `jcmd` after the JVM started with NMT off | Lacks history/metadata needed for full tracking | Enable via startup flag and perform a controlled restart |
| Treating reserved as RAM in use | Overestimates actual memory usage | Distinguish reserved, committed, and RSS |
| Treating committed as equal to RSS | Misses mapping/residency and shared page differences | Correlate `/proc`, VMMap, or Process Explorer |
| Treating NMT as measuring all process native memory | Misses JNI/third-party/native library allocations | Combine native profilers and OS memory maps |
| Using heap dumps to find native allocations | Heap dumps do not fully describe native regions | Use NMT/OS/native tools; heap dumps are for the Java object graph |
| Capturing only one snapshot | Cannot tell whether a category is growing or steady | Create a baseline and use diffs across multiple phases |
| Enabling detail on all production instances unmeasured | Unnecessary overhead and log/diagnostic cost | Start with summary, test detail in a controlled manner |
| Assuming a growing category means a leak | Could be warm-up, caching, thread growth, or heap sizing | Check lifecycles and trends after load drops |
| Comparing two runs with different JDK/NMT levels | Incorrect conclusions about memory growth | Keep runtime and measurement conditions consistent |

## 13. Workflow for Enabling and Using NMT

1. **Define the question:** need a category overview or detailed call sites?
2. **Choose the level:** `summary` for scoping; `detail` for deeper investigation.
3. **Add startup flag:** `-XX:NativeMemoryTracking=summary` or `detail`.
4. **Perform a controlled restart:** NMT cannot be enabled retroactively in full.
5. **Verify:** run `jcmd <pid> VM.native_memory` and check tracking status.
6. **Capture snapshot:** `summary scale=MB` or `detail scale=MB`.
7. **Create baseline:** `VM.native_memory baseline` after warm-up or at a defined comparison point.
8. **Run workload:** keep concurrency and duration representative.
9. **Inspect diff:** `summary.diff` or `detail.diff`; identify growing categories/call sites.
10. **Correlate OS/JVM metrics:** RSS, `smaps_rollup`, `BufferPoolMXBean`, heap, thread count, JFR, and class loading.
11. **Verify leak:** monitor after workload drops and check lifecycles/retention.
12. **Re-measure after fix:** keep the same JDK, flags, workload, and NMT level.

## 14. Post-Lesson Self-Check

1. What allocations does NMT track and why does it not represent total RSS?
2. Distinguish reserved, committed, and resident memory.
3. Why must NMT be enabled at JVM startup?
4. How do `summary` and `detail` differ in level of information?
5. In what workflow are `VM.native_memory baseline` and `summary.diff` used?
6. If the `Thread` category increases, what additional information should be checked?
7. Why is an increase in the `Class` category after warm-up not enough to conclude a classloader leak?
8. How can NMT `detail` miss allocations from a third-party JNI library using `malloc`?
9. When RSS increases while NMT committed stays stable, what memory sources should be considered?
10. What data does `BufferPoolMXBean` add when investigating direct/mapped buffers?
11. Why cannot virtual thread count be multiplied directly by `-Xss` to estimate native stack memory?
12. Which conditions must remain identical when comparing two NMT measurements?

## Takeaways

Native Memory Tracking is a HotSpot tool for tracking reserved/committed memory managed by JVM components, classified by category and optionally providing call sites at the `detail` level. NMT is off by default and must be enabled at JVM startup with `-XX:NativeMemoryTracking=summary` or `detail`; it cannot be enabled retroactively in full on a process running with NMT off. `reserved` is reserved virtual address space, `committed` is space committed per runtime/OS mechanisms, and RSS is resident pages reported by the operating system; these three numbers cannot be treated as equal. Use `jcmd VM.native_memory`, create baselines, and compare `summary.diff`/`detail.diff` to find growing categories. NMT does not track every JNI/third-party allocation or every native region in the process, so combine OS memory maps, `BufferPoolMXBean`, heap dumps, JFR, and native profilers. Choose the tracking level based on your question, measure overhead on the target workload, and keep conditions consistent when comparing.
