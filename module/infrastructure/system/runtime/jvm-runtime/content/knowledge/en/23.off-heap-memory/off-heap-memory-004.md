# Reserved, Committed, Resident, and Operating System RSS Metrics

When operating a Java application, a dashboard might show only a few gigabytes of heap used while process RSS is several times higher. In another case, heap used drops sharply after GC while RSS remains nearly unchanged. These observations are not necessarily contradictory: they measure different aspects of memory.

To understand them properly, distinguish four concepts:

- **Reserved:** the JVM or a runtime component has set aside a virtual address range for potential later use.
- **Committed:** a portion of the reserved range has been marked by the JVM or subsystem as ready for use according to its management model.
- **Resident:** memory pages currently present in physical RAM.
- **RSS (Resident Set Size):** total size of resident pages mapped into a process's address space as reported by the operating system.

These concepts are related but not interchangeable. Reserved does not mean occupying the same amount of physical RAM. Committed does not guarantee all pages are resident. RSS also does not contain only the Java heap: it can include metaspace, code cache, thread stacks, direct buffers, native allocations, memory-mapped files, and library pages.

This lesson belongs to the **Off-Heap Memory** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management; it also covers reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize the runtime.

After this lesson, you will be able to:

- Distinguish virtual address space, reserved, committed, resident, and RSS.
- Understand why heap used, heap committed, and process RSS can differ.
- Identify off-heap regions that contribute to RSS.
- Read JMX `MemoryUsage` and `BufferPoolMXBean` metrics.
- Enable and interpret Native Memory Tracking (NMT).
- Correlate NMT with `/proc`, `smaps`, and cgroup metrics on Linux.
- Distinguish RSS, PSS, private memory, and shared memory.
- Understand why GC does not necessarily reduce RSS immediately.
- Investigate cases where RSS grows while the Java heap stays stable.
- Plan a JVM memory budget in containers and design a diagnostic workflow.

## 1. Process Memory Starts with Virtual Address Space

Every process has its own virtual address space. Addresses used by the JVM in code do not necessarily map directly to fixed physical RAM locations.

The operating system and virtual memory hardware map virtual addresses to physical pages or other backing states. Mappings may be created at process startup, upon allocation, or when the process first touches a page.

~~~text
Process virtual address space
+--------------------------------------+
| Reserved range for Java heap         |
| Reserved range for metaspace         |
| Code cache                           |
| Thread stack mappings                |
| Direct/native allocations            |
| Shared libraries and mapped files    |
+--------------------------------------+
                 |
                 v
        OS virtual memory mappings
                 |
                 v
       Physical pages / file-backed pages
                 |
                 v
              RAM
~~~

This diagram is a conceptual model. Actual layouts depend on the OS, architecture, JVM build, allocator, and configuration.

### Why Is Virtual Address Space Needed?

The JVM may need a large contiguous address range for the heap or a region that can expand. Reserving an address range upfront helps the runtime manage space and keep addresses within a predictable range.

A reserved address range may not yet have corresponding physical pages. Only when the application accesses a page may the operating system supply a backing page or bring the page into RAM via demand paging.

### Virtual Size Is Not RAM in Use

On Linux, `VmSize` in `/proc/<pid>/status` reflects the size of virtual address space mapped/accounted for the process. It can be much larger than RSS.

A JVM that reserves a large heap can have a very high virtual size even when only a small fraction of the heap is committed or resident. Therefore, do not use `VmSize` as the physical RAM consumed by the process.

## 2. Reserved: Setting Aside Address Space

**Reserved memory** is a virtual address range set aside by the JVM or a subsystem for use. Reservation mainly describes an address range, not the actual amount of data sitting in RAM.

For example, a JVM starts with an 8 GiB max heap. Depending on the collector and implementation, the JVM may reserve a virtual address range large enough for the heap right at the start, even though the heap currently uses only a small portion.

~~~text
Reserved heap address range: 8 GiB
+--------------------------------------------------+
|                                                  |
|                                                  |
+--------------------------------------------------+

Only part of the range is currently committed.
Only touched pages may be resident in RAM.
~~~

### Reserved Can Exceed Committed

A reserved region does not have to be fully committed. The JVM holds space aside to expand later without having to find a different address range or alter its layout.

### Reserved Is Not a Commitment of Physical RAM

Do not read the Reserved figure in NMT and conclude the process occupies that much RAM. It describes address space managed by the JVM. Whether the OS allocates physical pages still depends on commit, page faults, memory mappings, overcommit policy, and how the runtime uses the region.

### Reserved of Native Subsystems

Not only the heap has reserved regions. Code cache, metaspace, or internal JVM regions can also reserve virtual address ranges. How they are displayed depends on the HotSpot version and NMT detail.

## 3. Committed: Memory Ready for JVM Use

**Committed memory** in JVM reports generally refers to the portion of memory that a subsystem has brought into a usable state for its purpose. For the Java heap, this is the portion of heap the JVM has committed to allocate objects.

Illustrative example:

~~~text
Maximum / reserved heap: 8 GiB
Committed heap:           4 GiB
Used heap:                2.5 GiB
Resident heap pages:      2.1 GiB
~~~

These numbers only illustrate possible relationships; they are not a mandatory formula across metrics.

### Committed Does Not Equal Resident

Committed indicates the JVM has expanded its usable region according to the runtime's management mechanism. Some pages in that region may remain untouched, may have been reclaimed or swapped depending on the OS, or may not appear resident at the measurement moment.

On Linux, JVM committed is not identical to every kernel commit-accounting concept. NMT committed is how HotSpot categorizes memory that the JVM has committed for a subsystem. Interpret it within the NMT/JVM context.

### Committed Does Not Equal Used

Heap committed can be larger than heap used. The difference is the available headroom within the committed heap for the JVM to keep allocating objects before needing to expand the heap or run GC.

### Committed Can Change Over Time

The JVM can commit more heap when needed. Some collectors/runtimes can uncommit part of the heap when conditions permit. This behavior depends on the collector, JDK, flags, and workload state.

## 4. What Are Resident and RSS?

**Resident memory** refers to pages currently present in physical RAM. **RSS** is the total size of resident pages attributed to the process according to OS rules.

RSS typically includes:

- Touched and currently resident Java heap pages.
- Metaspace and compressed class space pages.
- JIT code cache.
- Committed/touched platform thread stacks.
- Direct byte buffers and native allocations.
- Native library mappings.
- Memory-mapped files and file-backed pages.
- Shared mappings accounted per OS RSS rules.

### RSS Is Not the Java Heap

A JVM process can have a large RSS despite low heap used because off-heap memory occupies many resident pages.

Conversely, high heap used does not guarantee all of heap used is reflected one-to-one in RSS at the moment of measurement, because page residency, swap, and OS mapping accounting can differ.

### RSS Is a Point-in-Time Snapshot

RSS changes when:

- The application touches new pages.
- An allocator requests additional memory.
- GC frees objects while the JVM retains the committed region.
- The OS reclaims or swaps pages.
- File mappings are read.
- Threads are created or terminated.
- Native libraries allocate or free memory.

Therefore, inspect RSS as a time series alongside workload and JVM metrics, rather than drawing conclusions from a single snapshot.

## 5. Comparing Reserved, Committed, Used, and RSS

These terms often appear side by side but belong to different perspectives.

| Metric | Source/meaning | Question answered |
|---|---|---|
| Reserved | Virtual address range held by the JVM | What address range has the runtime set aside? |
| Committed | Region prepared by the JVM/subsystem for use | How much memory has the JVM prepared for the subsystem? |
| Used | Data/objects actively used by the subsystem per its metric | How much space is currently in use? |
| Resident | Pages currently in RAM | Which pages are in RAM at measurement time? |
| RSS | Total resident pages of the process per OS | How many resident pages are attributed to the process in RSS? |
| PSS | Shared pages divided proportionally across processes | What is the process's proportional resident share? |
| Virtual size | Virtual address space of the process | How much address space is mapped/recorded for the process? |

### Do Not Arbitrarily Sum Columns

NMT, JMX, and the OS have different measurement scopes. Some categories may be hierarchical or represented in ways not equivalent to OS mappings. Do not sum all Reserved, Committed, heap used, and RSS numbers into a single total memory figure.

Verify the source, definition, units, and scope before placing metrics on a dashboard.

## 6. Heap Used, Heap Committed, and Process RSS

JMX `MemoryUsage` of a heap memory pool typically provides:

- **init:** initial amount requested or used by the JVM for the pool, if defined.
- **used:** amount of memory currently in use in the pool per the JVM definition.
- **committed:** amount guaranteed available for the JVM to use for the pool.
- **max:** maximum limit if defined; may be `-1` if undefined.

These values describe memory pools, not total process RSS.

### Example Reading Metrics

Suppose a dashboard shows:

| Metric | Illustrative value |
|---|---:|
| Heap used | 2.4 GiB |
| Heap committed | 4.0 GiB |
| Heap max | 8.0 GiB |
| Process RSS | 6.2 GiB |

You cannot conclude that the 1.8 GiB difference between RSS and heap committed belongs to one specific memory type. RSS may include metaspace, code cache, thread stacks, direct buffers, native allocators, mapped files, and shared libraries; resident heap pages also do not necessarily equal heap committed.

### Heap After GC

After GC, heap used can drop while heap committed does not. The JVM may retain committed heap to serve subsequent allocations, avoiding having to request memory back from the OS.

RSS may stay unchanged because pages remain resident, allocators keep arenas, or off-heap regions remain unchanged.

## 7. Off-Heap Regions That Contribute to RSS

A JVM process uses many types of memory outside the object heap.

| Component | Purpose | Observation source |
|---|---|---|
| Metaspace | Class metadata | JMX memory pools, NMT |
| Compressed class space | Class metadata pointers/space in supported configs | JMX/NMT |
| Code cache | JIT compiled code and runtime stubs | Code cache metrics, NMT |
| Thread stacks | Stacks for platform/native threads | Thread count, NMT, OS mappings |
| Direct buffers | Buffers outside the Java heap | BufferPoolMXBean, NMT if tracked |
| JNI/native allocations | Memory requested by native code | NMT partially, OS tools |
| Memory-mapped files | Files mapped into address space | smaps, pmap, application metrics |
| GC/JIT structures | JVM internal metadata and structures | NMT |
| Shared libraries | Mapped library code/data | OS mapping tools |

### Metaspace

Metaspace stores class metadata outside the Java heap. Retained class loaders or applications continuously generating classes can make Metaspace grow. RSS can grow along with touched metaspace pages.

### Code Cache

The JIT compiler stores machine code in the code cache. Applications with many hot methods or different code cache sizing can change committed/resident code cache.

### Thread Stacks

Each platform thread typically needs a native stack. Growing thread counts can increase reserved/committed/resident memory. Do not multiply `Xss` by thread count and treat it as exact RSS: stacks may be reserved at the configured size while only a subset of pages are touched, and OS/JVM management varies.

### Direct Buffers

`DirectByteBuffer` keeps a metadata object on the heap while backing memory resides off-heap. Heap histograms may only show wrapper objects, hiding the full native backing store size.

### Memory-Mapped Files

`MappedByteBuffer` or native mappings can change virtual size and RSS as file pages are accessed. File-backed pages can be counted in RSS; portions can also be shared with other processes.

## 8. BufferPoolMXBean: Tracking Direct and Mapped Buffers

Java provides `BufferPoolMXBean` to observe buffer pools such as `direct` and `mapped` when supported by the JVM implementation.

Common properties:

- **name:** buffer pool name.
- **count:** number of buffers managed.
- **totalCapacity:** total capacity of buffers in the pool.
- **memoryUsed:** estimated memory used by the pool.

### Capacity Does Not Necessarily Equal memoryUsed

Capacity is the total buffer space accessible to the application. `MemoryUsed` is the memory reported by the pool as used. The two values can differ due to alignment, allocation granularity, and how the implementation manages backing memory.

### Example Reading Pools

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

This is an example of observing metrics, not a tool for freeing buffers.

### Direct Memory Limit

Depending on the JDK, direct buffer allocations may be subject to limits related to `MaxDirectMemorySize` and runtime policies. This limit is not a total cap for all native allocations in the process. JNI libraries, thread stacks, metaspace, and memory mappings can consume native memory outside that direct-buffer limit.

### Direct Buffer Lifecycle

Backing memory is managed according to the direct buffer lifecycle and the implementation's cleanup mechanism. Avoid holding buffers longer than needed or creating unbounded allocations. Cleaners/GC may participate in freeing in some implementations, so direct memory pressure can appear before cleanup completes.

## 9. NMT: Native Memory Tracking

Native Memory Tracking is a HotSpot feature that tracks part of JVM-managed native memory allocations. It classifies memory into groups such as Java heap, class, thread, code, GC, compiler, internal, and other categories.

NMT is useful when you need to understand why JVM native memory grows even though the Java heap does not grow proportionally.

### Enabling NMT at JVM Startup

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Or higher detail:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

NMT must be enabled when the JVM starts; it cannot be fully enabled on an already running process if it was not initialized with the appropriate option.

### Viewing the Summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

### Creating a Baseline and Viewing Deltas

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

You can use `detail.diff` when deeper tracing is needed and supported by the JDK. Check exact output details and syntax for your JDK version.

### Reading Reserved and Committed in NMT

A category can display Reserved and Committed:

- Reserved describes the virtual address range held by the category.
- Committed describes the portion committed by the category as tracked by HotSpot.
- These figures are not RSS.
- Category totals and subcategories have a hierarchical relationship; avoid double counting.

### NMT Limitations

NMT tracks allocations that HotSpot knows about and instruments. It is not guaranteed to cover all allocations from third-party native libraries, custom allocators, drivers, or memory mappings created by application/native code. NMT also has overhead; the overhead level depends on mode and workload.

Therefore, NMT must be correlated with OS metrics rather than treated as an exact mirror of RSS.

## 10. Reading RSS on Linux via /proc

On Linux, process information can be read from `/proc`.

~~~bash
cat /proc/<pid>/status
~~~

Notable fields:

- **VmSize:** virtual memory size.
- **VmRSS:** resident set size.
- **RssAnon:** resident anonymous memory.
- **RssFile:** resident file-backed memory.
- **RssShmem:** resident shared memory.

Fields and calculation methods can vary by kernel version; `/proc/status` provides a convenient snapshot, though some values are estimates.

### smaps and smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

`smaps_rollup` aggregates mapping information, typically including RSS, PSS, shared/private clean/dirty, and swap. `/proc/<pid>/smaps` provides per-mapping details but is much larger.

### pmap

~~~bash
pmap -x <pid>
~~~

`pmap` helps identify large mappings, shared libraries, anonymous mappings, and file-backed mappings. Output depends on distro/tool version.

### Do Not Read /proc Without Appropriate Permissions

Processes may be restricted from reading information about other processes by user permissions, ptrace policies, or container namespaces. Run tools in the right host/container context with least-privilege permissions.

## 11. RSS, PSS, USS, and Shared Pages

RSS has an important limitation: shared pages may be counted in full toward the RSS of every process mapping those pages. Summing RSS across multiple processes can double-count shared pages.

### PSS

Proportional Set Size splits the cost of shared pages across the number of processes sharing the mapping. PSS is often more useful when apportioning memory footprint across multiple processes.

### USS / Private Memory

USS is commonly used to describe a process's private memory—regions not shared with other processes per the tool's measurement. Terminology and aggregation depend on the tool.

| Metric | General meaning | Notes |
|---|---|---|
| RSS | Total resident pages mapped into the process | Shared pages are typically counted in full |
| PSS | Proportional share of shared pages | Useful when apportioning across multiple processes |
| USS | Private resident/private portion of the process | Definition varies by tool |
| Private Dirty | Private pages written to and requiring private backing | Can be anonymous memory |
| Shared Clean | Non-dirty shared pages | Typically shareable/reclaimable depending on mapping |
| Swap | Process pages swapped out of RAM | Not included in current RSS |

### When to Use PSS?

When multiple JVMs or processes share libraries and file mappings, PSS avoids charging the entire shared page to each process. However, to know a container's memory limit status, you still must check cgroup accounting because cgroups can include file cache and kernel memory.

## 12. Cgroup Memory and Container Limits

In containers, memory limits are usually enforced at the cgroup level. A process's RSS does not always equal the memory charged to the cgroup.

Cgroup accounting can include:

- Process anonymous memory.
- File-backed pages and page cache charged to the cgroup.
- Shared memory/tmpfs.
- Certain types of kernel memory and related structures.
- Other processes residing in the same cgroup.

### Cgroup v2

Common files:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

- `memory.current`: current cgroup usage.
- `memory.max`: cgroup limit, or `max` if no finite limit is set.
- `memory.stat`: breakdown of memory types.
- `memory.events`: counts of events such as `high`/`max`/`oom`/`oom_kill`.
- `memory.pressure`: pressure stall information if supported by the kernel.

Paths can differ when processes run in nested cgroups or when the container runtime uses its own hierarchy. Determine the actual cgroup path before reading.

### Cgroup v1

Cgroup v1 uses different files and controllers, such as `memory.usage_in_bytes`, `memory.limit_in_bytes`, and `memory.stat`. Do not apply v2 paths/syntax to a v1 environment.

### Why Is Container Memory Higher Than Process RSS?

There may be multiple processes in the same cgroup, or file cache, tmpfs, or kernel memory charged to the cgroup. Always compare within matching scopes: process to process, cgroup to cgroup.

### OOM Kill

A container can be OOM-killed when the cgroup exceeds its limit or the host faces memory pressure according to policy. The JVM may not throw a Java `OutOfMemoryError` and may produce no heap dump. Check `memory.events`, container termination reasons, and kernel/runtime logs.

## 13. Windows: Working Set and Private Bytes

On Windows, metric names differ from Linux:

- **Working Set:** pages currently resident in RAM for the process, including shared pages.
- **Private Bytes:** virtual memory committed privately for the process as reported by Windows.
- **Virtual Size:** virtual address range of the process.

Working Set is close to the resident footprint concept but is not an identical mirror of Linux RSS. Private Bytes is also not synonymous with Java heap committed.

You can observe them via Task Manager, Resource Monitor, Performance Monitor, or tools like VMMap. Read metric definitions in the exact tool/version being used.

### Why Does Working Set Drop?

Windows can trim working sets when memory pressure rises. A process may retain committed virtual memory while its working set drops because pages are removed from the resident set. On subsequent access, page faults can bring pages back into RAM.

### Correlating JVM with OS

JMX/NMT describe the JVM/subsystems; Working Set/Private Bytes describe the process per the Windows memory manager. Use both to identify which memory region is growing, rather than comparing two numbers as if they shared a single conceptual unit.

## 14. Why Does GC Lower Heap Used Without Lowering RSS?

GC reclaims unreachable objects in the Java heap. That does not mean the JVM immediately returns heap pages to the OS.

There are several reasons:

- Committed heap is retained for reuse.
- Pages remain resident even after objects are reclaimed.
- Collectors only uncommit heap regions under certain conditions.
- Off-heap native memory has not changed.
- Thread stacks, code cache, metaspace, or direct buffers remain.
- Native allocators retain arenas to serve future allocations.
- File-backed pages remain cached by the OS.

### Heap Used, Committed, and RSS Over Time

~~~text
Time ---------------------------------------------------->

Heap used:       /\____/\____
Heap committed:  _________\___   (may remain high)
Process RSS:     _________\___   (may remain high)
~~~

This diagram illustrates one scenario: used drops after GC while committed/RSS do not drop proportionally. Actual behavior depends on the collector, JDK, and OS.

### Does Unreduced RSS Mean a Memory Leak?

Not necessarily. A process can retain committed pages for reuse, allocators can keep arenas, or the OS continues counting file cache. To confirm a leak, inspect upward trends over time and evidence of retained objects/native allocations.

### Do Not Call System.gc() to Force RSS Down

`System.gc()` does not guarantee the heap is uncommitted or RSS drops. Nor does it free direct/native memory held by references or native libraries. Using it to force the OS to reclaim RAM is a flawed assumption.

## 15. Common Causes of Off-Heap RSS Growth

| Cause | Symptom | Evidence to inspect |
|---|---|---|
| Direct buffer growth | Buffer pool `memoryUsed`/`capacity` rises | `BufferPoolMXBean`, NMT, app metrics |
| Thread growth | Thread count and stack mappings rise | `ThreadMXBean`, thread dump, NMT |
| Metaspace growth | Metaspace committed rises | JMX, NMT Class category, class loader stats |
| Code cache growth | Code cache used/committed rises | Code cache metrics, NMT |
| JNI/native leak | RSS rises while heap is stable; NMT may not fully explain it | Native library metrics, ASAN/Valgrind in suitable environments, OS maps |
| Memory-mapped files | File-backed RSS rises with file access | `smaps`, `pmap`, application mapping lifecycle |
| Allocator fragmentation/retention | High native committed/arenas after free | NMT, allocator stats, `smaps` |
| Page cache/tmpfs | Cgroup memory rises without full explanation from process RSS | cgroup `memory.stat` |
| Shared libraries/shared mappings | Summed RSS across processes looks huge | PSS, `smaps` |

### Native Allocators Retain Memory After Free

A native allocator can hold arenas or pages obtained from the OS to serve subsequent allocations instead of returning them to the kernel immediately. RSS can remain elevated after the application frees objects/native blocks.

### Memory Leak vs. High-Water Mark

- **Leak:** memory keeps rising because objects/pages/resources are unintentionally retained.
- **High-water mark:** the process previously needed more memory and the allocator/runtime retains that space for reuse.
- **Fragmentation:** free space exists but cannot be reused efficiently due to block layout.

All three phenomena can produce similar RSS charts in the short term; trends, snapshots, and allocation lifecycle analysis are needed to tell them apart.

## 16. Reading NMT Together with JMX and OS Metrics

No single tool covers all process memory.

### JMX for Java-Managed Pools

Use `MemoryMXBean`/`MemoryPoolMXBean` to inspect heap and non-heap pools like metaspace and code cache if exposed by the implementation.

Use `BufferPoolMXBean` to inspect direct/mapped buffer pools.

Use `ThreadMXBean` or thread dumps to check thread counts and states.

### NMT for HotSpot Native Categories

Enable NMT at startup, capture a baseline, and compare diffs after a workload interval. If the `Thread` or `Class` category grows, that provides a lead for deeper investigation.

### OS for Resident Mappings

On Linux, use `/proc/<pid>/status`, `smaps_rollup`, `smaps`, or `pmap`. On Windows, use Working Set/Private Bytes and appropriate memory mapping tools.

### Cgroup for Container Budgets

Use `memory.current`, `memory.stat`, and `memory.events` to determine whether the memory limit is consumed by processes, page cache, or other cgroup components.

### A Correlation Matrix

| Observation | Possibility to check next |
|---|---|
| Heap used rises, RSS rises | Heap retention/allocation pressure |
| Heap used stable, direct pool rises, RSS rises | Direct buffer growth |
| Heap stable, thread count and NMT Thread rise | Thread/stack growth |
| Heap stable, NMT does not explain RSS | Native libraries, allocators, mappings, shared/file pages |
| RSS stable, cgroup memory rises | File cache, tmpfs, other processes, kernel memory |
| Heap used drops after GC, RSS unchanged | Retained heap committed, allocators, native/mapped memory |
| VmSize surges while RSS is low | Non-resident virtual address reservations/mappings |

## 17. Investigation Workflow: High RSS with Low Heap

Suppose a JVM process has 7 GiB RSS, 2 GiB heap used, and 3 GiB heap committed. Do not rush to conclude a heap leak.

### Step 1: Confirm the Exact Process and Scope

- Are the PID/container correct?
- Is RSS read from the host or container namespace?
- Are there multiple processes in the cgroup?
- Are MiB/GiB units consistent?
- Were snapshots taken at the same time?

### Step 2: Collect JVM Metrics

Gather:

- Heap used/committed/max.
- Non-heap memory pools.
- Direct/mapped buffer pools.
- Thread count.
- Code cache and metaspace.
- GC activity and allocation rate.

### Step 3: Collect NMT

If NMT is enabled, capture a baseline or `summary`/`diff`. Look for categories with growing Reserved/Committed.

If NMT is not enabled, do not assume it can be fully turned on for the current process. Note the limitation and consider enabling it on the next restart if investigation requires it.

### Step 4: Collect OS Mappings

On Linux, inspect `status`, `smaps_rollup`, and `pmap`. Look for large anonymous mappings, file-backed mappings, stack mappings, and private dirty pages.

### Step 5: Correlate Cgroup

Check `memory.current`, `memory.stat`, and `memory.events`. Determine whether page cache, `anon`, `shmem`, and kernel accounting contribute.

### Step 6: Observe Trends

Repeat snapshots under the same workload. If thread count rises alongside RSS, investigate thread leaks. If `BufferPool` memory rises, locate where direct buffers are allocated. If file mappings rise, check unmap/close lifecycles.

### Step 7: Conclude Based on Evidence

Only call it a leak when there is evidence of unreleased resources/objects or memory continuously growing with workload without a reuse/reduction mechanism. If data is insufficient, document open hypotheses explicitly.

## 18. An Example Correlating Metrics

Suppose during a measurement, a dashboard shows:

| Source | Metric | Illustrative value |
|---|---|---:|
| JMX | Heap used | 2.0 GiB |
| JMX | Heap committed | 3.0 GiB |
| JMX | Metaspace used | 180 MiB |
| BufferPoolMXBean | Direct memory used | 900 MiB |
| NMT | Thread committed | 420 MiB |
| NMT | Code committed | 120 MiB |
| Linux | RSS | 5.6 GiB |
| Cgroup v2 | memory.current | 6.4 GiB |

Do not sum JMX/NMT rows expecting an exact match to RSS. They have different scopes and can have hierarchical categories; RSS also includes shared/file-backed pages and native allocations not tracked by NMT. Cgroup `memory.current` can also include file cache, tmpfs, and kernel memory.

### Reasonable Hypotheses

- Direct buffers may contribute significantly to RSS.
- Thread stacks or growing thread counts may explain a portion.
- There may be native allocators or libraries not tracked by NMT.
- File cache or shared memory may explain the gap between cgroup and RSS.
- Heap committed can exceed heap used, but cannot by itself explain all of RSS.

### Next Steps

Correlate trends in `BufferPoolMXBean`, `ThreadMXBean`, NMT diff, and `smaps`. If the direct pool grows per request without dropping after requests finish, inspect buffer ownership/cleanup. If NMT `Thread` rises alongside thread count, inspect thread lifecycles and executors.

## 19. Memory Budget for the JVM in Containers

When setting a container memory limit, the heap is not the entire budget.

~~~text
Container memory budget
+------------------------------------------+
| Java heap                                |
| Metaspace + compressed class space       |
| Code cache + compiler/GC native data     |
| Platform thread stacks                   |
| Direct buffers                           |
| JNI / native libraries / allocators      |
| Memory-mapped files / shared memory      |
| File cache / tmpfs / kernel accounting   |
| Safety headroom                          |
+------------------------------------------+
~~~

Not every item belongs to the same accounting type or is counted identically across all cgroups/OSes. The diagram reminds us that `Xmx` must leave headroom for off-heap regions and container memory accounting.

### Choosing Xmx

Do not set `Xmx` equal to `memory.max`. The heap needs to share the limit with metaspace, code cache, thread stacks, direct memory, native libraries, and other components.

### Monitor Peaks, Not Only Averages

OOM kills happen when peaks exceed limits, not when averages exceed them. Monitor high-water marks, burst allocations, thread creation, and file cache during peak workloads.

### Headroom

Keep headroom for GC, JIT, request bursts, class loading, and native allocations. Headroom ratios should be grounded in measurements of the application and environment; there is no single percentage that fits every JVM.

## 20. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Reserved is RAM already occupied | Reserved is primarily virtual address space held aside |
| Committed is always resident | JVM committed does not guarantee every page is in RAM |
| Heap committed equals RSS | RSS includes resident heap plus many off-heap/shared/file mappings |
| Low heap used means the process uses little memory | Direct buffers, metaspace, stacks, native libraries, and mappings can be large |
| After GC, RSS must drop | The JVM/allocator may retain memory regions for reuse |
| Summing RSS across processes gives exact total RAM | Shared pages can be double-counted; check PSS/cgroup |
| NMT equals RSS | NMT tracks part of JVM native memory; scope differs from OS |
| `MaxDirectMemorySize` caps all native memory | It does not cover all JNI/native/mapped allocations |
| `Xss` times thread count equals stack RSS | Stack reserve/commit/residency differ; that can only be a rough estimate |
| Container `memory.current` must equal the Java PID's RSS | Cgroups can include file cache, kernel memory, and other processes |
| High RSS is always a leak | It can be high-water mark, allocator retention, shared/file pages, or mappings |
| `System.gc()` forces the OS to reclaim RAM | There is no guarantee of uncommit or RSS reduction |

## 21. Operational and Monitoring Checklist

### When Deploying a JVM

- [ ] Record JDK vendor/version, collector, and JVM flags.
- [ ] Record `Xms`/`Xmx`, `MaxDirectMemorySize`, and `Xss` if configured.
- [ ] Identify container `memory.max`/limit and PID limit.
- [ ] Decide whether to enable NMT `summary`/`detail`.
- [ ] Set up JMX metrics for heap/non-heap pools.
- [ ] Monitor `BufferPoolMXBean`.
- [ ] Record thread count and code cache/metaspace metrics.
- [ ] Set up RSS/PSS and cgroup memory dashboards.

### When RSS Increases

- [ ] Verify PID, container, namespace, units, and measurement timestamps.
- [ ] Correlate heap used/committed/max.
- [ ] Check metaspace, code cache, and thread count.
- [ ] Check direct/mapped buffer pools.
- [ ] Inspect NMT summary/diff if enabled.
- [ ] Inspect `/proc` status, `smaps_rollup`, or `pmap`.
- [ ] Check cgroup `memory.stat` and `memory.events`.
- [ ] Distinguish anonymous, file-backed, shared, and private pages.
- [ ] Track trends before concluding a leak.
- [ ] Save artifacts and workload conditions for reproducibility.

## 22. Self-Check Exercises

### Exercise 1: Low Heap, High RSS

A JVM has 1.8 GiB heap used, 3 GiB heap committed, yet 6 GiB RSS.

**Question:** List at least five regions that can contribute to RSS. Which metrics would you use to distinguish them?

**Hint:** Metaspace, code cache, thread stacks, direct buffers, JNI/native, mapped files, and shared libraries.

### Exercise 2: Large Reserved but Low RSS

NMT shows heap Reserved 12 GiB, Committed 3 GiB; the OS reports RSS 2.4 GiB.

**Question:** Why are these numbers not contradictory? What do reserved and committed describe?

**Hint:** Reserved is the address range; committed is what the JVM prepared; resident is the pages currently in RAM.

### Exercise 3: RSS Does Not Drop After GC

Heap used drops from 5 GiB to 2 GiB after a Full GC, while RSS remains nearly unchanged.

**Question:** Can you conclude a leak? State alternative causes and data to inspect.

**Hint:** Retained heap committed, allocator arenas, native memory, and page residency.

### Exercise 4: Growing Direct Buffers

`BufferPoolMXBean` shows direct `memoryUsed` rising continuously while heap used stays stable.

**Question:** Which allocation sources and lifecycles should be checked? Why might a heap dump not show the full backing memory?

**Hint:** `DirectByteBuffer` wrappers, ownership, cleanup, `MaxDirectMemorySize`, and native backing allocations.

### Exercise 5: Process RSS Lower Than Cgroup Memory

The Java PID has 4 GiB RSS while cgroup `memory.current` is 5.5 GiB.

**Question:** Where can the difference come from? Which files in cgroup v2 would you read?

**Hint:** File cache, tmpfs, kernel memory, other processes; inspect `memory.stat` and `memory.events`.

### Exercise 6: NMT Does Not Explain RSS

NMT summary is nearly stable while RSS rises by 1 GiB in one hour.

**Question:** Which sources might NMT not cover? Combine `smaps`, allocator/native library metrics, and workload timeline.

**Hint:** Third-party native allocations, custom allocators, file mappings, and shared/file-backed pages.

### Exercise 7: Identifying a Leak vs. High-Water Mark

RSS rises rapidly during warm-up and then stabilizes at a high level. Heap used fluctuates with GC, and NMT stops growing.

**Question:** What data helps distinguish a memory leak from an allocator/runtime retaining memory regions for reuse?

**Hint:** Long-term trends, allocation/release lifecycle, NMT diff, PSS, `smaps`, and repeated workloads.

## 23. Things to Remember When Reading Memory Metrics

When looking at a JVM dashboard, always ask:

1. **What is the measurement source?** JMX, NMT, `/proc`, Windows Working Set, or cgroup?
2. **What does the metric describe?** Virtual addresses, committed capacity, used object memory, or resident pages?
3. **What scope is included?** A heap pool, JVM native categories, a single process, or the entire cgroup?
4. **How are shared/file-backed pages counted?** RSS, PSS, and cgroup accounting have different rules.
5. **What does the trend show?** Continuous growth, growth then stabilization, or drop after the workload ends?

Reserved, committed, resident, and RSS are complementary perspectives. Reserved shows what address space the JVM set aside; committed shows how much space a subsystem prepared for use; resident/RSS shows which pages are currently in RAM per OS accounting. Combine JMX, NMT, OS mappings, and cgroup metrics at matching timestamps and workloads. Only by clearly understanding each source's scope can you explain why the heap is small yet RSS is large, why GC does not lower RSS, and whether a process is leaking memory or merely retaining allocated regions for reuse.
