# NMT Limitations Regarding Native Libraries and Untracked Regions

Native Memory Tracking (NMT) is a HotSpot diagnostic tool used to track part of the native memory managed by the JVM itself. NMT is very useful when you need to know how much memory categories such as threads, class metadata, code cache, GC, or internal runtime are reserving and committing. However, NMT is not a comprehensive counter for every allocation in the process. JNI libraries, third-party C/C++ libraries, parts of the JDK class libraries, custom allocators, and OS-managed regions may not appear fully in NMT reports.

Therefore, NMT metrics cannot replace RSS/PSS, cgroup memory, direct buffer metrics, or native profilers. A process can have nearly flat NMT while RSS still grows because a native library allocates with `malloc` and never frees it. Conversely, NMT may report a large committed region while most of that region is not yet resident in RAM. To explain memory footprint, you need to understand what NMT measures, what it misses, and combine it with other perspectives.

This lesson belongs to the Off-Heap Memory chapter of the RUNTIME_JVM_RUNTIME module. It covers the scope and limitations of NMT, how to read reserved/committed, how to enable summary/detail, using baselines and diffs, correlating with OS/container metrics, monitoring direct buffers, and selecting native allocation profilers when needed.

## Objectives

After this lesson, you will be able to:

- Explain which portion of HotSpot native memory NMT tracks.
- Identify JNI/native library and JDK class library allocations that may lie outside NMT's scope.
- Distinguish reserved, committed, and resident memory.
- Enable NMT at the right time and choose summary or detail appropriately.
- Use baseline, `summary.diff`, and `detail.diff` to locate growing memory categories.
- Correlate NMT with RSS, PSS, cgroup memory, and memory mappings.
- Measure direct/mapped buffers using `BufferPoolMXBean`.
- Choose an appropriate profiler to investigate `malloc`/`new` and custom allocators.
- Identify scenarios where NMT does not grow yet process memory still grows.
- Write reports with clearly stated conclusion limits.

## 1. What Questions Does NMT Answer?

A Java process uses many memory regions outside the Java object heap. HotSpot can allocate native memory for thread stacks, class metadata, code cache, GC structures, compilers, runtime, and other internal components. When these categories grow abnormally, NMT helps answer:

- Which HotSpot native memory category is growing?
- How much address space has the JVM reserved?
- Out of the reserved space, how much has been committed?
- After a load phase, which category increased relative to the baseline?
- Which HotSpot call sites are responsible for part of the allocations, if running in detail mode?

NMT is designed to observe allocations that HotSpot instruments and tracks. It is not a tool that observes every byte the kernel charges to the process.

### 1.1. NMT Is Not Total Process Memory

The memory footprint of a JVM process can include:

- Java heap.
- Metaspace and class metadata.
- JIT code cache.
- Thread stacks and native thread structures.
- Internal GC and JVM structures.
- Direct byte buffers.
- JNI/native library allocations.
- Native allocator metadata and fragmentation.
- Memory-mapped files and shared mappings.
- Shared libraries and shared memory pages.
- Page cache or other memory charged to the cgroup per kernel policy.

NMT provides part of the map of HotSpot's internal allocations. Other regions must be observed using JVM APIs, native profilers, and operating system tools.

### 1.2. Why Know the Limitations Before Concluding?

Suppose NMT reports committed memory nearly unchanged, yet RSS grows steadily with every request batch. If you conclude "the JVM has no native memory leak" based solely on NMT, you may miss a JNI library calling `malloc` on buffers and forgetting to `free` them. NMT reports no growth because those allocations do not go through HotSpot's tracking mechanism.

Conversely, if NMT reports reserved increasing, that does not prove the process occupies an equivalent amount of physical RAM. Reserved address space and resident pages are two different concepts.

## 2. What Does NMT Track?

NMT tracks certain memory categories managed by HotSpot. Reports may display categories such as:

| Common category | General contents |
|---|---|
| Java Heap | Heap address space managed by the JVM; object usage requires heap metrics |
| Class | Class metadata and some class-related structures |
| Thread | Native thread stacks and some structures serving threads |
| Code | Code cache and regions related to compiled machine code |
| GC | Native structures serving the garbage collector |
| Compiler | Memory serving the compiler/JIT |
| Internal | Internal HotSpot structures |
| Symbol | Symbol tables and symbol data |
| NMT | Memory serving NMT itself |
| Arena Chunk | Arenas/chunks managed by HotSpot |
| Module, Safepoint, Synchronization, Serviceability | Runtime structures belonging to the corresponding subsystems |

Category names and level of detail can vary by JDK vendor/version. Inspect the output of the exact JVM running rather than assuming every version has an identical list.

### 2.1. Categories Are HotSpot Groups, Not Library Names

If a native library calls `malloc` itself, that category does not automatically appear in NMT just because the library is loaded into the JVM. NMT does not automatically instrument every `malloc`/`new` call in the process.

Some allocations performed by JDK libraries may also fall outside NMT's scope. The fact that a component belongs to the JDK does not guarantee all of its allocations are recorded by NMT.

### 2.2. NMT Is Not a Heap Profiler

NMT does not tell you which Java objects keep the heap alive, which objects produce a high allocation rate, or which reference paths cause retention. Those questions require GC logs, heap histograms, heap dumps, JFR, or Java profilers.

### 2.3. NMT Is Not an Allocator Profiler

NMT does not provide full allocation stacks for every `malloc`/`new` inside third-party C/C++ libraries. When suspecting a native leak outside HotSpot, use allocator instrumentation tools, native heap profilers, or OS memory mapping analysis.

## 3. Regions and Allocations That NMT May Not Track

This section covers the most important limitation when reading reports.

### 3.1. JNI and Third-Party Library Allocations

A C/C++ library may allocate:

~~~c
void *buffer = malloc(size);
if (buffer == NULL) {
    return ERROR_NO_MEMORY;
}

/* Use buffer in native operation. */

/* If free(buffer) is forgotten, the allocation stays retained. */
~~~

If this allocation is managed directly by the library's allocator and does not go through HotSpot's tracking mechanism, NMT does not accurately report that memory. The same limitation applies to `new`/`delete`, custom allocators, private arenas, or libraries embedding their own allocator.

Common sources:

- Custom-written JNI wrappers.
- Compression, encryption, and image/audio processing libraries.
- Device drivers or SDKs.
- Native database clients.
- Native network libraries.
- Libraries using `jemalloc`, `tcmalloc`, or custom allocators.

### 3.2. JDK Class Library Allocations

NMT focuses on HotSpot VM internal memory. Some allocations made by Java/JDK class libraries, even when backed by native memory underneath, may not be fully tracked by NMT.

An example requiring separate inspection is direct buffers and mapped buffers. `ByteBuffer` objects on the Java heap may be mere wrappers; their backing data regions can reside off-heap. `BufferPoolMXBean` provides metrics for buffer pools exposed by the JVM.

### 3.3. Direct ByteBuffer

`ByteBuffer.allocateDirect` can allocate data regions off-heap. Do not assume NMT reflects every direct-buffer byte in the application. Use `BufferPoolMXBean` to observe `count`, `totalCapacity`, and `memoryUsed` of buffer pools such as `direct` and `mapped` if provided by the JVM.

### 3.4. Memory-Mapped Files

Memory mapping maps a file into the process address space. A mapped region can have a large reserved address range while only a portion of pages are resident. The OS may account for resident pages, shared pages, and file-backed pages differently from NMT.

Use `/proc` maps, `smaps`, `pmap`, or equivalent tools to inspect mappings. For mapped buffers, also check `BufferPoolMXBean`.

### 3.5. Native Allocator Metadata and Fragmentation

The `libc` allocator or a custom allocator may hold onto arenas, metadata, and free chunks for reuse instead of returning pages immediately to the OS. As a result:

- The application may free native objects without RSS dropping immediately.
- Allocator fragmentation can make RSS higher than total live payload in use.
- NMT does not necessarily explain allocator overhead outside HotSpot.

Do not conclude a memory leak just because RSS does not drop immediately after a load burst. Observe trends, live allocations, and allocator behavior.

### 3.6. Shared Libraries and Shared Pages

Pages of loaded native libraries can be shared across multiple processes. Each process's RSS may count shared pages as well, whereas PSS apportions costs proportionally. NMT is not a tool for analyzing shared-page accounting.

## 4. Reserved, Committed, and Resident Are Three Different Concepts

A common interpretation error is treating NMT committed as equal to RSS. They measure different aspects.

### 4.1. Reserved

Reserved is virtual address space set aside by the JVM for a purpose. Reserving does not mean the entire region occupies physical RAM.

A heap may reserve a large address range so the JVM has space to expand, while only a fraction is committed or resident.

### 4.2. Committed

Committed is the portion of memory the JVM has committed according to the runtime's memory management mechanism. Committed is generally a better indicator than reserved for viewing JVM allocation levels, yet it still is not identical to the OS resident set.

Committed pages may not have been accessed yet or may not be resident. Commit, page faults, page residency, and kernel accounting depend on the OS and implementation.

### 4.3. Resident Memory

Resident Set Size (RSS) is the number of process pages currently resident in RAM as reported by the OS. RSS may include:

- Resident Java heap pages.
- Native memory pages.
- Touched thread stacks.
- Shared library pages.
- Resident file-backed mappings.
- Other process regions.

Proportional Set Size (PSS), if provided by the OS, apportions the cost of shared pages across processes. RSS and PSS are OS perspectives, not NMT categories.

### 4.4. Comparison Table

| Metric | Question answered | Cannot be inferred directly |
|---|---|---|
| NMT reserved | How much virtual address space has the JVM reserved for the category? | How much physical RAM is in use |
| NMT committed | How much has the JVM committed for the category? | Exact RSS of the category |
| RSS | How many process pages are resident? | Which objects hold memory or which allocation stack created it |
| PSS | Resident cost with shared pages apportioned | Breakdown by JVM category |
| cgroup `memory.current` | How much memory is charged to the cgroup by the kernel | Memory of the Java heap alone |
| Heap used | How much Java object heap is in use | Native allocations and total RSS |

Do not add NMT committed to RSS or cgroup memory. These are partially overlapping views, not independent quantities.

## 5. Enabling NMT Properly

NMT is typically off by default. It must be enabled when launching the JVM via a JVM option.

### 5.1. Summary Mode

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Summary mode tracks by category and provides aggregate statistics. This is usually the initial choice when observing HotSpot's memory footprint at lower cost than detail mode.

### 5.2. Detail Mode

~~~bash
java -XX:NativeMemoryTracking=detail -jar application.jar
~~~

Detail mode records additional call-site/virtual-address information for allocations tracked by NMT. It is useful when tracing a growing category down to HotSpot allocation sites.

Detail mode incurs higher CPU and memory overhead than summary mode. Only enable it when detailed investigation is needed and evaluate its impact in a suitable environment.

### 5.3. Cannot Enable Full NMT After the Process Has Started

NMT must be enabled from startup. If a JVM is running with NMT off, you cannot ask `jcmd` to retroactively track allocations that already happened.

If you need to investigate a service currently running without NMT:

1. Collect RSS/PSS, cgroup, `BufferPoolMXBean`, and other available evidence.
2. Plan a controlled restart with NMT summary or detail.
3. Compare the same workload before and after enabling to understand overhead.
4. Do not treat the new run as perfect evidence of historical allocations.

### 5.4. Verifying Status

You can inspect VM flags:

~~~bash
jcmd <pid> VM.flags -all
~~~

Or check directly:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

If NMT is not enabled, the command may report that tracking is unavailable. Preserve that exact message in your report; do not interpret it as zero.

## 6. Reading NMT Reports

Basic command:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

You can choose units:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Output typically includes total reserved/committed and a category table. Exact formatting depends on the JDK.

### 6.1. Read Total First, Categories Second

When reading:

1. Check total reserved and committed.
2. Look for categories with high committed values.
3. Compare categories against workload intent.
4. Inspect thread count, class count, code cache, and GC behavior to explain changes.
5. Switch to detail if summary is insufficient to locate call sites.

Do not assume a large category is a leak. For instance, high committed in `Thread` can result from many platform threads; `Code` can grow after warmup as the JIT compiles many methods.

### 6.2. Reserved Is Not Active Allocations

A category with large reserved but small committed may merely be holding address space for future use. Check committed, RSS, and trends over time before concluding.

### 6.3. Categories Do Not Explain Business Causes

NMT can show `Thread` increasing, but cannot tell by itself which request or component created those threads. Combine it with thread dumps, thread names, application metrics, and thread-creation code.

## 7. Baseline and Diff to Find Trends

A single snapshot shows the current state. To find categories growing over time, use baseline and diff.

### 7.1. Basic Workflow

After the application starts and warmup stabilizes, create a baseline:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

After a workload interval:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

If running detail mode:

~~~bash
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

Diff displays changes relative to the most recent baseline. Record the timestamp, workload, and application state at each capture.

### 7.2. Choosing a Meaningful Baseline

Do not necessarily create the baseline right when the process starts. Startup may still involve:

- Class loading and JIT warmup.
- Thread pool creation.
- Connection pool initialization.
- Loading native libraries.
- Cache initialization.

If you want to find steady-state memory growth, wait until warmup completes before creating the baseline.

### 7.3. Repeating the Workload

To distinguish normal growth from a leak:

1. Record a baseline after warmup.
2. Run a workload batch of fixed size.
3. Capture NMT diff and OS metrics.
4. Return the system to an idle state.
5. Repeat a similar batch.
6. Compare deltas across multiple cycles.

If the same category grows almost linearly after every batch and fails to stabilize during idle, that is a signal to investigate. However, NMT only detects allocations within its tracking scope.

### 7.4. Diff Is Not an Exact Leak Measurement

Diff depends on the baseline and allocations/frees within the measurement interval. A growing category can stem from legitimate caching or runtime warmup. A flat category does not rule out leaks outside NMT.

Document clearly:

- When was the baseline taken?
- Is it the same PID?
- Was the workload equivalent?
- Did heap, thread count, or class loading change?
- Was NMT mode summary or detail?

## 8. Using Detail Mode to Find HotSpot Call Sites

If summary shows a category growing abnormally and detail mode was enabled at startup, capture:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Detail output can include call sites, address ranges, and allocation details for regions NMT tracks. Use `detail.diff` to compare against the baseline.

### 8.1. When Is Detail Useful?

- The `Internal` category grows without clarity on subcategories.
- Thread-related native memory grows and HotSpot allocation sources must be checked.
- Certain arenas/chunks grow abnormally.
- Allocations need to be traced to runtime call sites.

### 8.2. When Does Detail Fall Short?

If a JNI library calls `malloc` directly and the allocation is not instrumented by HotSpot, detail mode cannot produce a call stack for that allocation either. Increasing NMT detail does not expand tracking scope to arbitrary native libraries.

This is a key limitation: detail mode clarifies allocations NMT already sees; it does not turn NMT into a process-wide native heap profiler.

## 9. Correlating NMT with Operating System Metrics

When NMT cannot explain RSS or container memory, turn to OS accounting.

### 9.1. Linux: status and smaps

Inspect process status:

~~~bash
cat /proc/<pid>/status
~~~

Useful fields include `VmSize`, `VmRSS`, `VmPeak`, and `Threads`. Field names and precision depend on the kernel.

Inspect mapping totals:

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

`smaps_rollup` can provide RSS, PSS, private/shared clean/dirty, and other stats. To inspect individual mappings:

~~~bash
cat /proc/<pid>/smaps
pmap -x <pid>
~~~

### 9.2. Linux: cgroup

With cgroup v2, common files are:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

`memory.current` reflects memory charged to the cgroup by the kernel. `memory.stat` breaks down components such as anonymous/file/kernel depending on the kernel. This is not a metric exclusive to the Java heap.

Containers can include memory from other processes in the same cgroup, file-backed pages, or certain kernel memory. Identify the exact cgroup path and namespace before correlating.

### 9.3. macOS

You can use `vmmap` to inspect process memory mappings and system tools to monitor resident memory. Output structure and semantics differ from Linux; do not compare category names directly between the two operating systems.

### 9.4. Windows

Process Explorer, Performance Monitor, and VMMap can help observe:

- Working Set.
- Private Bytes.
- Commit Size.
- Virtual Size.
- Memory mapped regions.
- DLL/module mappings.

Working Set is a resident-page view; Private Bytes/Commit Size have different semantics. Do not treat a Windows metric as directly equivalent to NMT committed.

### 9.5. Timeline Correlation

Do not compare an NMT capture at time A with an RSS capture at time B. Use matching time windows:

| Timestamp | NMT committed | Heap used | RSS/PSS | cgroup memory | Direct buffer |
|---|---:|---:|---:|---:|---:|
| After warmup | Point A | Point A | Point A | Point A | Point A |
| After batch 1 | Point B | Point B | Point B | Point B | Point B |
| After idle | Point C | Point C | Point C | Point C | Point C |
| After batch 2 | Point D | Point D | Point D | Point D | Point D |

The goal is to see which metrics rise, which stay flat, and at which phase divergences begin.

## 10. Monitoring Direct and Mapped Buffers

The JDK provides `BufferPoolMXBean` to observe buffer pools exposed by the JVM.

Java example:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolReport {
    public static void printPools() {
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

Values:

- `count`: number of buffers in the pool.
- `totalCapacity`: total reported capacity.
- `memoryUsed`: memory the pool reports as used.

Common pools are named `direct` and `mapped`, though the exact list depends on the JVM.

### 10.1. BufferPoolMXBean Does Not Replace NMT

`BufferPoolMXBean` provides a per-buffer-pool perspective. NMT provides a HotSpot native-memory-category perspective. OS metrics provide resident/commit accounting. These sources can complement each other, but numbers should not be summed if they reflect the same memory region.

### 10.2. Direct Buffer Retention

Direct buffers have a Java wrapper object and off-heap backing memory. If the application keeps wrappers alive, backing memory can continue to be retained. If direct buffer count increases without obvious heap object counts standing out, inspect `BufferPoolMXBean` together with heap dumps and buffer-management code.

### 10.3. Mapped Buffers

`MappedByteBuffer` is tied to a file mapping region. Memory usage can depend on touched pages, file size, and OS behavior. `BufferPoolMXBean`, OS mappings, and file metrics should be read together.

## 11. Tools to Investigate Allocations Outside NMT

When RSS grows while NMT cannot explain it, you need a tool that inspects native allocations outside HotSpot.

### 11.1. Native Heap Profilers

Options depending on platform and allocator:

| Tool | Purpose | Notes |
|---|---|---|
| heaptrack | Tracks native heap allocations/frees on Linux | Must launch or attach as supported; incurs overhead |
| Valgrind Massif | Analyzes heap usage over time | Significantly slow; suited for lab or reproduction |
| jemalloc profiling | Profiles allocations if the app uses jemalloc | Must enable and configure profiling in the allocator |
| gperftools heap profiler | Tracks heap allocations in compatible apps | Requires integrating the right allocator/runtime |
| tcmalloc tools | Analyzes allocations if the process uses tcmalloc | Not applicable to other allocators |
| AddressSanitizer | Detects certain memory safety bugs | Mainly catches issues like use-after-free/overflow; not a general production leak profiler |

Select a profiler matching the allocator the library actually uses. If a library calls `libc`'s `malloc` while another allocator is preloaded for the process, verify every allocation goes through the profiled allocator.

### 11.2. Checking Allocation/Free in Source Code

For JNI libraries owned by your engineering team, inspect pairs of:

- `malloc`/`free`.
- `calloc`/`free`.
- `realloc`/`free`.
- `new`/`delete`.
- `new[]`/`delete[]`.
- Library create/destroy APIs.
- Handle acquisition/release.

Every error path, timeout, and cancellation must release allocated resources. Use RAII in C++ to reduce the risk of missed cleanup.

### 11.3. Native Libraries Without Source

When source code is unavailable:

- Check ownership documentation and release APIs.
- Log created and destroyed handle/buffer counts if APIs permit.
- Profile the allocator in a reproduction environment.
- Compare RSS/PSS across multiple workload cycles.
- Check library versions and known vendor issues.
- Isolate the library in a separate process if blast radius must be bounded.

## 12. How Do JFR, GC Logs, and Heap Dumps Help?

NMT does not perform all memory diagnostics. Other JVM tools answer different questions.

| Tool | Primary question | Limitations |
|---|---|---|
| NMT | Which HotSpot native memory categories are growing? | Does not cover all native allocations |
| GC log | How do heap/GC change over time? | Does not categorize all native memory |
| Heap dump | Which objects are alive and held by which roots? | Does not fully contain native library `malloc`s |
| JFR | When do allocations, GC, threads, and runtime events occur? | Not a general-purpose native allocator profiler |
| BufferPoolMXBean | How much are direct/mapped buffer pools using? | Only pools exposed by the JVM |
| OS metrics | How much is the process/cgroup resident or committed? | Does not show the Java object graph |
| Native profiler | Which native allocations/frees create the footprint? | Requires setup, symbols, and incurs overhead |

### 12.1. GC Logs

GC logs show heap used, heap committed, pauses, and live set trends. If the heap is stable while RSS grows, expand investigation to native memory.

### 12.2. Heap Dumps

Heap dumps help find Java objects retaining direct buffer wrappers, callbacks, class loaders, or native handle wrappers. They do not by themselves expose all backing allocations managed by native libraries.

### 12.3. JFR

JFR helps place allocation/GC/thread events on a timeline. It adds runtime context, but cannot replace a native profiler when pinpointing a specific `malloc` inside a third-party library.

## 13. Scenario 1: NMT Is Stable While RSS Grows

An image-processing service invokes a C++ library via JNI. After every batch, RSS grows by tens of MiB. Post-GC heap used stays nearly flat and NMT committed changes very little.

### 13.1. Hypothesis

The image library may allocate native buffers with its own allocator and fail to release them on an error branch. The allocations lie outside NMT's scope.

### 13.2. Evidence to Collect

1. NMT summary and diff after warmup.
2. Heap used and GC logs.
3. `BufferPoolMXBean`.
4. RSS/PSS and `smaps`.
5. Native allocation profile in a reproduction environment.
6. Counts of created and destroyed native image handles/buffers.

### 13.3. How to Conclude

If NMT, heap, and direct buffers stay stable while RSS grows with the number of operations, and native allocator profiling shows allocations lacking corresponding frees, the native leak hypothesis is supported.

If the profiler shows allocations are freed yet RSS does not decrease, check allocator arena retention and fragmentation before concluding a leak.

## 14. Scenario 2: NMT Thread Category Grows

A service increases its platform thread count over time. NMT shows the `Thread` committed category growing alongside thread count.

### 14.1. Hypothesis

Threads are created continuously without exiting, or a pool is configured unboundedly. Native stacks and thread structures increase the footprint.

### 14.2. Evidence

- NMT summary/detail diff.
- `jcmd Thread.print`.
- Thread count from JVM metrics.
- `/proc/<pid>/status` or OS thread list.
- Thread creation code and executor lifecycles.

### 14.3. Conclusion

If thread count grows proportionally with NMT `Thread` and does not drop after the workload finishes, investigate thread lifecycles. If thread count is stable while RSS grows, there may be another memory source.

## 15. Scenario 3: Large Reserved but Low RSS

A category reports a large reserved value. An operator worries the process is about to run out of RAM.

What to check:

- Did committed increase proportionally?
- Did RSS/PSS increase?
- Is virtual address space sufficient on the running architecture?
- Is the region reserved for JVM heap expansion or mappings?

Large reserved does not mean RAM is already consumed. Evaluate memory pressure using committed, resident, cgroup limits, and trends over time.

## 16. Systematic NMT Investigation Workflow

### Step 1: Define the Scope

Record JDK vendor/version, OS, architecture, container limits, JVM flags, process ID, and loaded native libraries.

### Step 2: Identify Which Metric Is Growing

Distinguish:

- Heap used.
- NMT committed.
- RSS/PSS.
- cgroup memory.
- Direct/mapped buffer memory.
- Thread count.

Do not lump all of these metrics together as "native memory."

### Step 3: Check NMT Mode

Verify NMT was enabled at startup and whether it is `summary` or `detail`. If `off`, document the limitation and plan for the next run.

### Step 4: Create Baseline After Warmup

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Record timestamps, workload state, and OS metrics at the same time.

### Step 5: Run a Repeatable Workload

Choose batches with fixed request count, payload, concurrency, and duration. After each batch, capture NMT diff, heap, buffer pools, and OS memory.

### Step 6: Inspect Growing Categories

If an NMT category grows, use detail mode in an appropriate run to locate HotSpot call sites. If NMT stays flat while RSS grows, expand to native allocators, direct buffers, and mappings.

### Step 7: Profile Outside HotSpot

Choose `heaptrack`, Massif, allocator profiling, or suitable OS tools. Verify the exact allocator and symbols; account for tool overhead.

### Step 8: Verify the Hypothesis

Fix or disable the suspected component in a lab environment, re-run the identical workload, and compare trends. A single drop in RSS does not prove the cause if workload or cache state changed.

### Step 9: Report

Document which metrics grew, which sources are explained, which parts remain unobserved, and the confidence bounds of your conclusion.

## 17. Memory Correlation Table Template

Use the following table during each test run:

| Snapshot | NMT reserved | NMT committed | Heap used | Direct memory | RSS | PSS | cgroup current |
|---|---:|---:|---:|---:|---:|---:|---:|
| After warmup | | | | | | | |
| After batch 1 | | | | | | | |
| After idle 1 | | | | | | | |
| After batch 2 | | | | | | | |
| After idle 2 | | | | | | | |

Specify units clearly, such as MiB or MB, and use consistent units throughout the report. If a metric is unavailable, write N/A rather than guessing.

### 17.1. Example Interpretation

Suppose after every batch:

- NMT committed stays nearly stable.
- Post-GC heap used stays stable.
- Direct buffer memory stays stable.
- RSS grows steadily.

A reasonable conclusion is that the measured sources do not yet explain the RSS growth. The next step is profiling native allocations and inspecting memory mappings. There is not yet sufficient evidence to pinpoint which library is leaking.

If NMT category `Thread` grows concurrently with thread count, there is basis to investigate thread lifecycles. If NMT category `Code` grows during warmup and then stabilizes, that may be normal JIT/code cache growth.

## 18. Common Mistakes

1. **"NMT measures all native memory."** Incorrect. NMT focuses on internal HotSpot allocations it tracks.
2. **"NMT not growing means no native leak."** Incorrect. JNI libraries or custom allocators can lie outside tracking.
3. **"Detail mode shows every malloc."** Incorrect. Detail mode only adds detail for allocations within NMT's scope.
4. **"Committed equals RSS."** Incorrect. Committed is a JVM memory state; RSS is OS-reported resident pages.
5. **"Reserved is RAM in use."** Incorrect. Reserved is primarily virtual address space set aside.
6. **"Direct ByteBuffers always show up completely in NMT."** Do not assume so. Use `BufferPoolMXBean` and OS metrics.
7. **"Heap dumps show native mallocs."** Incorrect. Heap dumps describe the Java object heap and reference paths.
8. **"NMT can be enabled retroactively with jcmd."** Incorrect. It must be enabled at JVM startup.
9. **"RSS not dropping after free proves a leak."** Incorrect. Allocators can retain arenas or fragment.
10. **"Add NMT committed and RSS for total memory."** Incorrect. The two views partially overlap.
11. **"A large NMT category is definitely abnormal."** Incorrect. Compare against baselines, workloads, and runtime design.
12. **"One snapshot suffices to confirm a memory leak."** Insufficient. Trends across multiple load and idle cycles are required.
13. **"JFR replaces a native allocator profiler."** Incorrect. JFR is useful for runtime timelines but does not track every `malloc`.
14. **"OS memory metrics only count the Java process heap."** Incorrect. RSS/cgroups can include mappings, native memory, shared/file pages, and other components per OS accounting.

## 19. Checklist for Investigating NMT and Untracked Regions

- Verified JDK vendor/version and NMT startup mode.
- Distinguished NMT reserved from committed.
- Correlated NMT with RSS/PSS and cgroup memory.
- Recorded heap used/committed and GC behavior.
- Measured direct/mapped buffers via `BufferPoolMXBean` if relevant.
- Created a baseline after warmup.
- Ran repeatable workloads and captured diffs at matching timestamps.
- Inspected detail mode when a HotSpot category required deep analysis.
- Checked JNI/native libraries and custom allocators.
- Inspected memory mappings and file-backed regions.
- Selected a native profiler matching the actual allocator when NMT could not explain RSS.
- Accounted for allocator retention and fragmentation.
- Avoided summing metrics with overlapping memory scopes.
- Explicitly documented unobserved regions and conclusion confidence.

## Conclusion

NMT is an important tool for understanding native memory groups managed by HotSpot, yet its scope has limits. NMT is not a complete inventory of all allocations from JNI libraries, third-party native libraries, JDK class libraries, or custom allocators. Detail mode provides additional call-site information for tracked allocations; it does not expand tracking to the entire process.

When reading NMT, distinguish reserved, committed, and resident. Then correlate with heap metrics, `BufferPoolMXBean`, RSS/PSS, memory mappings, and cgroup counters along the same timeline. If RSS rises while NMT stays flat, investigate native allocators and JNI libraries with an appropriate profiler. Only conclude a leak when repeated trends and allocation/free or ownership evidence support the hypothesis. This approach prevents missing memory outside NMT's scope and prevents confusing virtual address space with physical RAM.
