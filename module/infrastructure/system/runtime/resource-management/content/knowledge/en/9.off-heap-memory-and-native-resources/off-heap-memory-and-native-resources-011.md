# Reconciling Heap Used, RSS, Virtual Memory, and Page Cache

A JVM may report only 1.5 GiB of heap used while the Java process consumes 4 GiB of resident RAM; a container can even OOM when the heap is nowhere near Xmx. The reason is that the heap is only one portion of process memory. Java also uses metaspace, code cache, thread stacks, direct buffers, native allocations, and memory-mapped regions. The operating system also maintains the page cache for file I/O, while containers enforce their own memory limits covering multiple memory types that heap metrics do not show.

To diagnose properly, distinguish four perspectives:

- **Heap used:** the amount of heap the JVM currently marks as used for objects.
- **RSS (Resident Set Size):** the process's memory pages currently resident in RAM.
- **Virtual memory (VmSize/VSS):** the virtual address space the process has mapped or reserved.
- **Page cache:** kernel memory used to cache file contents, which can be charged to cgroup memory even though it is not in the Java heap.

These metrics can overlap in scope. Do not sum them into a single RAM total. This lesson explains how to interpret each metric, the relationships among them, and a reconciliation workflow for JVMs running on Linux/containers.

Within **RUNTIME_RESOURCE_MANAGEMENT**, the goal is to pinpoint whether memory sits in heap, native/off-heap, mappings, or page cache; explain why RSS or cgroup usage exceeds heap; and set a runtime memory budget aligned with container limits.

## Learning Objectives

After this lesson, learners can:

- Distinguish heap used, heap committed, heap max, and live set.
- Explain RSS, PSS, virtual size, and memory mappings.
- Identify native/off-heap components that cause RSS to grow.
- Explain page cache, file-backed mappings, and shmem.
- Distinguish JVM, process, OS, and cgroup metrics.
- Read /proc and cgroup v2 files to reconcile memory.
- Understand why RSS, page cache, and cgroup memory cannot be summed arbitrarily.
- Diagnose container OOMs when heap used is still low.
- Build a memory budget covering heap, native memory, and safety margin.

## 1. Four memory perspectives

| Metric | Scope | Question Answered |
|---|---|---|
| Heap used | JVM Java heap | How much heap are objects occupying from the JVM's perspective? |
| RSS | Resident memory pages of one process | How many pages of this process are currently in RAM? |
| Virtual memory / VmSize | Virtual address space of a process | How much address space has the process mapped or reserved? |
| Page cache | Kernel memory used for file data | How much file data is the kernel holding in RAM? |

The metrics do not measure the exact same set of bytes:

- Heap used is one part of JVM memory and may not reflect native memory.
- RSS can contain resident heap, native, stack, library, and file-mapped pages.
- Virtual memory includes untouched mappings and reserved address regions.
- Page cache may not appear in a process's RSS if files are not mapped into the process, yet can still be charged to the cgroup's memory.

Thus, a question like "How much RAM is Java using?" must clarify whether it asks about heap, process resident memory, or total memory charged to the container.

## 2. Heap used, committed, and max

The Java heap is the memory region the JVM uses to store most objects allocated with `new`. Heap metrics are typically exposed via MemoryMXBean, JMX, or metrics frameworks.

### 2.1. Heap used

**Heap used** is the amount of heap the JVM currently considers in use. This value includes live objects and may include objects no longer reachable that GC has not yet reclaimed. Therefore, pre-GC heap used does not equal the live set.

After an appropriate collection, heap used can drop closer to the retained object volume. However, post-GC values still do not necessarily equal the exact live set because the collector may not have collected every region, floating garbage may exist, or the heap may be region-managed.

### 2.2. Heap committed

**Heap committed** is the amount of heap the JVM has committed for use in its current runtime state. It is not synonymous with physical RAM currently resident. The OS may back or bring pages into RAM via demand paging only when the JVM actually touches them.

Committed heap is typically greater than or equal to used heap. The JVM can grow or shrink committed heap within heap limits and collector policies.

### 2.3. Heap max

**Heap max** is the maximum heap limit the JVM may use per configuration and runtime. On HotSpot, the `-Xmx` option typically sets this maximum; `-Xms` sets the initial heap size.

Heap max is not a commitment that all corresponding RAM is immediately consumed. The JVM can reserve a large virtual address range for the heap, commit incrementally, and make specific pages resident only when touched.

### 2.4. Example

Suppose a JVM has:

| Metric | Illustrative Value |
|---|---:|
| Heap used | 1.6 GiB |
| Heap committed | 3.0 GiB |
| Heap max | 4.0 GiB |

We can say the JVM is using 1.6 GiB of heap by the used metric and has committed 3.0 GiB. You cannot conclude process RSS is 3.0 GiB or 4.0 GiB from these numbers. RSS also depends on which heap pages were touched, native memory, thread stacks, mappings, and other regions.

### 2.5. Heap pools and collectors

MemoryPoolMXBean can provide metrics per pool such as Eden, Survivor, and Old Gen for generational collectors. Pool names and partitioning vary by collector/JDK. Do not assume all JVMs have identical pools.

When analyzing, inspect:

- Total heap used, committed, and max.
- Used/committed per pool if available.
- Post-GC heap or estimated live set.
- Allocation rate and GC pauses.
- Heap dump or dominator tree when hunting object retention.

## 3. What is RSS?

**RSS (Resident Set Size)** is the total size of a process's memory pages currently resident in RAM. On Linux, RSS can be viewed via /proc/PID/status, ps, top, or smaps.

RSS can include:

- Touched Java heap pages.
- Metaspace, code cache, and internal JVM structures.
- Thread stacks and related guards/mappings, where only resident portions count toward RSS.
- Direct ByteBuffers, allocator arenas, and native allocations.
- Resident native libraries and shared libraries.
- File-backed mapped pages such as files mapped with mmap.

RSS is not "heap in use." A Java process with low heap used can still have high RSS due to native memory, direct buffers, many threads, or file mappings.

### 3.1. RSS and shared pages

A process's RSS typically counts all shared pages that the process maps and keeps resident. If multiple processes map the same library or shared memory region, summing individual process RSS figures can count the same pages multiple times.

To apportion shared memory, Linux provides **PSS (Proportional Set Size)**: each shared page is divided proportionally across processes using that page. PSS is generally more helpful than RSS when estimating physical RAM attributable to one process, though aggregation still requires matching timestamps and scopes.

### 3.2. RSS can exceed committed heap

Example:

- Heap committed: 2.5 GiB.
- Resident heap pages: 2.0 GiB.
- Metaspace, code cache, stacks, direct buffers, and native resident: 1.1 GiB.
- Shared/file-backed resident pages mapped by the process: 0.4 GiB.

RSS may be roughly 3.5 GiB in this example. These components are illustrative only and may overlap depending on measurement method; do not sum separate metrics if they already account for the same pages.

### 3.3. RSS does not equal total RAM charged to the container

RSS is a per-process metric. A container can contain multiple processes, sidecars, and kernel memory charged to the cgroup. Unmapped page cache can also be charged to the cgroup. Therefore, JVM RSS does not necessarily equal the container's memory.current.

## 4. Virtual memory: VmSize, VSS, and mappings

**Virtual memory** is the virtual address space a process uses. VSS (Virtual Set Size) is a common term in system tools; on Linux, VmSize in /proc/PID/status typically represents the total size of mapped virtual memory regions.

Virtual memory can include:

- Reserved JVM heap regions.
- Thread stacks and guard pages.
- Shared libraries.
- Metaspace, code cache, and internal mappings.
- Direct/native allocations.
- Files mapped via mmap.
- Address ranges reserved yet uncommitted or non-resident.

A large virtual size does not mean the process occupies an equivalent amount of physical RAM. A JVM reserving address space for heap max can have a VmSize much larger than RSS.

### 4.1. Demand paging

The OS manages mappings in pages. An address range may be mapped while physical pages are only allocated or loaded into RAM when the process accesses them. That triggers a page fault; a page fault may be a minor fault if the page is already in RAM or a major fault if storage I/O is needed.

Therefore:

- Virtual size can grow ahead of RSS.
- RSS grows as the process touches additional pages.
- RSS can shrink when pages are reclaimed or mappings are removed.
- A large file mapping does not mean the entire file has been read into RAM.

### 4.2. Reserved, committed, and resident

Three commonly confused concepts:

- **Reserved:** the JVM or runtime sets aside a virtual address range for intended use.
- **Committed:** the JVM considers a portion of heap ready for object allocation.
- **Resident:** the corresponding pages are actually in RAM at the time of measurement.

These concepts are related but do not map one-to-one. Actual behavior also depends on the JVM, OS, page size, transparent huge pages, and runtime flags.

## 5. What is the page cache?

**Page cache** is kernel memory used to hold file data recently read or staged for writing, avoiding re-reading from storage on subsequent accesses. Page cache is not Java heap and usually does not show up in heap used.

For example, a service reads many log files or sequential data:

1. The process calls read() or accesses a file mapping.
2. The kernel reads required blocks from storage.
3. File data is kept in the page cache.
4. Subsequent reads can fetch data from RAM instead of storage.
5. When the system needs RAM, clean cache pages can be reclaimed and re-read later if needed.

Page cache is useful memory, not a memory leak by default. However, page cache can still contribute to a container hitting its memory limit depending on kernel cgroup charging and reclaimability at that moment.

### 5.1. Page cache and RSS

If a file is only read with read() and cache pages are not mapped into the process address space, page cache does not necessarily appear in process RSS. Yet the cgroup may still charge those cache pages to container usage.

If a file is mapped via mmap, file-backed pages touched by the process that are currently resident can appear in process RSS. They simultaneously belong to file-backed memory in kernel/cgroup statistics. Do not add RSS and page cache as two independent numbers if the same pages already appear in both metrics.

### 5.2. Clean, dirty, and writeback pages

- **Clean page:** cached data matches the file on storage; the kernel can typically reclaim it and re-read if needed.
- **Dirty page:** data has been modified and not yet written back to storage.
- **Writeback:** the kernel is actively writing dirty pages out to storage.

Clean pages are generally easier to reclaim. Dirty pages may require writeback before reclaim. A heavy file-writing workload can raise page cache and dirty/writeback memory; monitor file_dirty and file_writeback if exposed by the cgroup/kernel.

### 5.3. Page cache and shmem/tmpfs

tmpfs, shared memory, and certain memory-backed file regions can appear under the shmem category. Shmem is accounted alongside file in certain cgroup v2 counters and deserves separate attention because it lacks normal file backing to re-read from disk. Do not add shmem on top of file if the file metric already includes it per kernel definition.

## 6. JVM off-heap and native memory

Heap used measures only the Java heap. Many other components can drive up process RSS and container memory.

| Component | Examples | Metric or Inspection Method |
|---|---|---|
| Direct buffers | ByteBuffer.allocateDirect, NIO | BufferPoolMXBean, JMX |
| Native allocators | malloc, native libraries, JNI | NMT within supported scope, profiler/OS tools |
| Thread stacks | Platform thread stacks | Thread count, -Xss, /proc/PID/smaps |
| Metaspace | Class metadata | MemoryPoolMXBean, NMT |
| Code cache | JIT compiled code | Code cache metrics, NMT |
| GC structures | Region tables, marking bitmaps, remembered sets | GC logs, NMT, collector metrics |
| Memory mappings | FileChannel.map, mmap libraries | smaps, pmap, file-backed RSS |
| Native libraries | TLS, compression, database drivers | NMT if tracked; OS profiler otherwise |

### 6.1. Direct ByteBuffer

ByteBuffer.allocateDirect() allocates memory outside the Java heap to support I/O or share data with native code. The wrapper object stays on the heap, while the payload is allocated off-heap.

What to monitor:

- Total capacity of direct buffers.
- Memory used reported by the buffer pool.
- Buffer count and reference retention lifetimes.
- Direct memory limit if configured.
- RSS/cgroup usage when buffers are touched.

BufferPoolMXBean can provide count, totalCapacity, and memoryUsed for buffer pools such as direct and mapped. totalCapacity and memoryUsed are distinct metrics; do not assume they are equal.

### 6.2. Native Memory Tracking (NMT)

HotSpot has Native Memory Tracking to tally several internal JVM memory categories. It can be enabled at startup:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Then run:

~~~shell
jcmd PID VM.native_memory summary scale=MB
~~~

You can use `detail` instead of `summary` when higher detail is needed, weighing the overhead. NMT only tracks regions HotSpot instruments; it is not a tool for measuring all native allocations from every third-party library or all page cache. Cross-reference NMT with RSS, BufferPoolMXBean, and OS tools.

### 6.3. Thread stacks

Each platform thread usually has its own stack whose size is influenced by -Xss and implementation. Increasing thread counts can increase virtual memory reserved for stacks; only actually touched stack pages contribute to RSS.

Do not multiply thread count by -Xss and treat that as actual RSS. That multiplication only estimates maximum/configured stack space in certain models. Check thread counts, stack mappings, and resident pages to understand actual usage.

## 7. Linux process perspective: /proc

The examples below apply to Linux. Paths and permissions may differ in containers or restricted environments.

### 7.1. /proc/PID/status

~~~shell
cat /proc/PID/status
~~~

Commonly useful fields:

| Field | Meaning |
|---|---|
| VmSize | Virtual memory size |
| VmPeak | Peak virtual memory |
| VmRSS | Current RSS |
| VmHWM | RSS high-water mark |
| RssAnon | Resident anonymous memory |
| RssFile | Resident file-backed memory |
| RssShmem | Resident shared memory |
| VmData | Data segment/anonymous data mapping as reported by the kernel |
| VmStk | Stack mapping |
| VmSwap | Swap used by the process |

Values in status can be approximate and updated per kernel mechanisms. For detailed analysis, use smaps or smaps_rollup.

### 7.2. /proc/PID/smaps_rollup

~~~shell
cat /proc/PID/smaps_rollup
~~~

This file aggregates memory mapping information, typically including RSS, PSS, shared/private clean/dirty, anonymous, and swap. It is helpful for separating resident anonymous pages from file-backed/shared pages.

When needing to locate specific mappings, inspect /proc/PID/smaps or run pmap -x PID. These operations can be slow for processes with huge numbers of mappings.

### 7.3. PSS and shared memory

Suppose two processes both map a 4 MiB shared page:

- Each process's RSS may count the full 4 MiB.
- Summing both processes' RSS would count that page as 8 MiB.
- Each process's PSS apportions roughly 2 MiB for the shared page.

PSS does not always match cgroup usage exactly, because the cgroup also counts other memory types and applies its own charging rules.

## 8. Linux host perspective: page cache and memory pressure

Host-level metrics show how much RAM the kernel is using for anonymous memory, file cache, slab, and other purposes.

### 8.1. /proc/meminfo

~~~shell
cat /proc/meminfo
~~~

Fields commonly checked:

- MemTotal, MemFree, MemAvailable.
- Cached, Buffers.
- Active(file), Inactive(file).
- Dirty, Writeback.
- Slab, SReclaimable, SUnreclaim.
- Shmem.

MemAvailable is generally more useful than MemFree for estimating RAM available for allocation without heavy swapping, since the kernel can reclaim part of cache and slab. Do not sum Cached, Buffers, and related fields as completely separate parts if they overlap by kernel definition.

### 8.2. free

~~~shell
free -h
~~~

The available column estimates memory usable for new workloads without significant swapping. The buff/cache column represents RAM used for buffers/cache and reclaimable to varying degrees. Page cache is actively useful memory; do not view all buff/cache as lost RAM.

### 8.3. Host memory and container memory differ

In Kubernetes or Docker, processes see part of the host yet are constrained by cgroups. The host may have plenty of RAM while one container has hit memory.max. Conversely, a large host page cache does not mean every container is charged for all of that cache.

Always read metrics from the container's exact cgroup and verify host/container namespaces before comparing.

## 9. Cgroup v2 perspective: memory.current and memory.stat

Cgroup v2 is the standard Linux mechanism for limiting and accounting container resources. In many environments, cgroups are mounted at /sys/fs/cgroup, though actual paths may be nested by pod/container.

### 9.1. Key files

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

| File | Meaning |
|---|---|
| memory.current | Total memory currently charged to the cgroup |
| memory.max | Hard memory limit; `max` means no limit set at this level |
| memory.swap.current | Amount of swap currently charged to the cgroup |
| memory.swap.max | Cgroup swap limit; `max` means no limit set at this level |
| memory.stat | Memory breakdown by type such as anon, file, kernel, and detailed fields |
| memory.events | Event counters such as high, max, oom, and oom_kill |
| memory.pressure | PSI information on task stall time due to memory pressure |

memory.current tracks memory charges, while swap is tracked separately via memory.swap.current and memory.swap.max. Do not add swap into RSS or memory.current when the goal is measuring resident/charged memory; report swap separately when analyzing overall pressure. memory.pressure may be unavailable if the kernel or cgroup config does not enable PSI.

### 9.2. Fields in memory.stat

Commonly useful fields, depending on the kernel:

- anon: anonymous memory, typically including heap, stacks, and many native allocations.
- file: file-backed memory/page cache charged to the cgroup.
- shmem: shared memory/tmpfs portion, usually a subset of file.
- file_mapped: file pages currently mapped.
- file_dirty, file_writeback: dirty or currently writing-back file pages.
- inactive_file, active_file: file pages by active/reclaim state.
- kernel, kernel_stack, pagetables, sock, slab: kernel memory categories if provided by the kernel.

Do not sum all fields in memory.stat. Many fields are breakdowns or subsets of other fields. For example, shmem is usually already included in file; file_mapped is a subset of file pages rather than an independent item to add on top.

### 9.3. Why does memory.current differ from RSS?

memory.current measures memory charged to the entire cgroup, which can include:

- Anonymous pages of all processes in the cgroup.
- File cache created or used by the cgroup.
- Charged kernel memory such as socket buffers, page tables, or slab depending on kernel/configuration.
- Shared memory and other memory types per cgroup rules.

RSS is only the resident pages of a single process. Hence, memory.current can exceed JVM RSS when a container has sidecars, multiple processes, unmapped page cache, or kernel memory. It can also differ from total RSS due to shared pages and cgroup charging rules.

If the environment uses cgroup v1, filenames and breakdowns differ, typically residing under the memory controller such as memory.usage_in_bytes and memory.stat. Do not apply v2 paths or counter meanings to v1; verify the mounted cgroup version first.

### 9.4. Memory pressure and OOM

As memory.current approaches memory.max, the cgroup can reclaim cache or reclaimable pages. If insufficient, allocations may stall or fail and the kernel may invoke the OOM killer inside the cgroup.

memory.events helps inspect max, oom, and oom_kill events. memory.pressure helps detect workloads stalling due to memory pressure even before an OOM occurs.

## 10. Why can container OOM happen when heap used is low?

A common scenario:

| Metric | Illustrative Value |
|---|---:|
| Heap used | 1.2 GiB |
| Heap committed | 2.0 GiB |
| Heap max | 4.0 GiB |
| JVM RSS | 3.6 GiB |
| Container memory.current | 4.7 GiB |
| Container memory.max | 4.8 GiB |

There can be several causes:

1. Direct buffers or native allocators consume large anonymous memory.
2. Metaspace, code cache, and thread stacks raise RSS.
3. The process reads or writes large files, causing page cache to be charged to the cgroup.
4. The container runs sidecars or auxiliary processes.
5. Kernel memory, socket buffers, or page tables contribute to cgroup usage.

The figures above are examples only and RSS should not be mechanically added to page cache or memory.stat. Analyze the breakdown and determine whether byte sets overlap.

## 11. Diagnostic reconciliation table

| Observation | Possible Interpretation | Next Inspection Step |
|---|---|---|
| Heap used grows, RSS grows proportionally | More heap pages touched or object retention growing | GC logs, live set, heap dump, smaps |
| Heap used stable, RSS grows | Native/direct, threads, mappings, or allocator retention growing | NMT, BufferPoolMXBean, thread count, smaps_rollup |
| Heap committed grows, RSS grows little | JVM committed more heap yet few pages touched | Heap pool metrics, VmSize, page residency |
| VmSize jumps sharply, RSS nearly flat | Large address range reserved/mapped yet non-resident | /proc/PID/maps, JVM heap reservation, mmap |
| RSS stable, memory.current grows | Page cache, auxiliary process, or kernel memory growing | memory.stat, memory.events, process list |
| file grows, anon stable | File cache or mmap files growing | file_mapped, active/inactive file, file I/O workload |
| anon grows, heap used stable | Native/direct, stacks, or anonymous mappings growing | NMT, BufferPoolMXBean, smaps, thread count |
| Heap used low yet OOMKilled | Container limit exceeded by total charged memory | memory.current, memory.stat, memory.events |
| RSS much higher than PSS | Many shared pages mapped by the process | smaps_rollup, mappings, and shared libraries |

These are initial hypotheses, not automatic conclusions. Measure at the same timestamps and verify with detailed breakdowns.

## 12. Example analyzing a JVM in a container

Suppose a dashboard shows:

- Post-GC heap used stays around 1.4 GiB and fairly stable.
- JVM RSS grows from 2.8 to 3.7 GiB.
- memory.current grows from 3.4 to 4.5 GiB.
- memory.stat shows anon grew by 700 MiB and file grew by 400 MiB.

Do not conclude a heap leak since post-GC heap did not grow correspondingly. Split the investigation:

**Anonymous memory branch:** inspect direct buffer pools, NMT, thread counts, native libraries, allocator arenas, and anonymous mappings. If BufferPoolMXBean rises alongside anon, direct buffers are a candidate to inspect.

**File memory branch:** inspect file read/write workloads, file_mapped, file_dirty, file_writeback, and page cache. If the service writes many temp files or logs, file cache can grow even if JVM RSS does not rise identically.

**Cgroup branch:** inspect sidecars/auxiliary processes, memory.events, and memory pressure. Determine whether memory.current grew due to the JVM, file cache, or kernel memory before changing Xmx.

When re-measuring after load subsides, observe whether file cache gets reclaimed, whether native allocators return pages to the OS or hold them in arenas, and whether RSS/cgroup drops accordingly. Memory freed at the application level does not necessarily lower RSS instantaneously.

## 13. Measurement and reconciliation workflow

**1. Identify scope.** Record JVM PID, container/cgroup, host, timestamp, and JDK version. Ensure you are reading the right process and right cgroup.

**2. Collect JVM metrics.** Gather heap used/committed/max, pool metrics, GC, and BufferPoolMXBean.

**3. Collect process metrics.** Read /proc/PID/status and smaps_rollup for VmSize, RSS, PSS, anonymous/file-backed, and swap.

**4. Collect cgroup metrics.** Read memory.current, memory.max, memory.stat, memory.events, and PSI.

**5. Collect host metrics.** Read /proc/meminfo, free -h, and check node-wide memory pressure.

**6. Build a same-timestamp table.** Record values, units, scopes, and timestamps; avoid summing overlapping metrics.

**7. Isolate the growth.** If heap grows, inspect objects/GC; if anon grows, inspect native/direct/stacks; if file grows, inspect page cache/mmap; if VmSize grows alone, inspect reservations and mappings.

**8. Form hypotheses and verify.** Use NMT, JFR, BufferPoolMXBean, heap dumps, or detailed smaps along the relevant investigation branch.

**9. Compare before/after.** Keep workload, throughput, concurrency, and file I/O comparable; re-measure after changes.

**10. Record conclusions.** Document which metrics grew, which scope received the charge, what was verified, and what remains unclear.

## 14. Building a memory budget for JVM/container

Do not set the container memory limit simply as Xmx plus an arbitrary percentage. Measure memory categories under representative load and add appropriate headroom:

**Container budget ≈ Java heap resident/working set + native/off-heap + thread stacks + metaspace/code cache + charged file cache + kernel/sidecar + headroom**

This is a conceptual budget model. Categories must represent non-overlapping byte sets; do not take RSS plus page cache if file-backed pages are already inside RSS.

### 14.1. Heap

Choose Xmx based on live set, allocation bursts, concurrency, and collector headroom. Xmx must leave sufficient room for non-heap/native and other container memory.

### 14.2. Native and direct memory

Set direct memory limits where appropriate, monitor direct buffer pools and allocators. When using JNI or native libraries, determine how they allocate and free memory. NMT is only one observation source, not a replacement for OS figures.

### 14.3. Threads

Bound thread concurrency and pool sizes. Increasing threads can increase stack reservations, resident stack pages, and related native structures.

### 14.4. File cache and I/O

Limit queues, temp file sizes, and write rates if the workload can create large page caches. Avoid assuming page cache is always reclaimed instantaneously; dirty pages need writeback and shmem behaves differently from clean file cache.

### 14.5. Headroom and OOM

Track memory.current / memory.max, memory pressure, memory.events, and RSS over time. Leave headroom for bursts, GC, rollouts, and auxiliary processes. Set alerts before the container nears its hard limit rather than alerting only after OOM occurs.

## 15. Common mistakes

- **Equating heap used with RAM:** misses native/off-heap and file cache.
- **Equating committed heap with RSS:** committed does not mean all pages are resident.
- **Equating VmSize with RAM consumption:** virtual mappings may remain untouched.
- **Adding RSS and page cache:** file-backed pages can appear in both views.
- **Summing RSS across multiple processes to get real RAM:** shared pages can be counted multiple times; use PSS as a reference for apportionment.
- **Checking only JVM metrics on container OOM:** cgroups also account for file cache and kernel memory.
- **Treating all page cache as a leak:** cache is reclaimable and speeds up I/O.
- **Ignoring dirty/writeback and shmem:** not all file/shmem pages reclaim like clean page cache.
- **Using NMT as a complete native memory meter:** NMT does not track all third-party library allocations or all kernel/page-cache memory.
- **Multiplying thread count by Xss to conclude RSS:** stack reservation differs from resident stack pages.
- **Comparing metrics from different timestamps or cgroups:** leads to wrong conclusions from inconsistent scopes.
- **Increasing Xmx when RSS is high without finding the source:** can cause the container to OOM sooner.

## 16. Memory reconciliation checklist

- [ ] Identified PID, container/cgroup, and measurement timestamps.
- [ ] Recorded heap used, committed, max, and post-GC live set.
- [ ] Measured RSS, PSS, VmSize, and mapping types.
- [ ] Distinguished anonymous pages from file-backed pages.
- [ ] Checked direct buffers and BufferPoolMXBean.
- [ ] Checked thread counts, stacks, metaspace, and code cache.
- [ ] Inspected NMT and noted its tracking scope limits.
- [ ] Read memory.current, memory.max, and memory.stat.
- [ ] Understood relationships among file, shmem, file_mapped, and subfields.
- [ ] Checked memory.events and memory pressure when near OOM.
- [ ] Cross-referenced page cache, dirty/writeback, and file I/O.
- [ ] Avoided summing metrics with overlapping scopes.
- [ ] Built a budget for heap, native, stacks, file cache, kernel, and headroom.
- [ ] Verified under normal load, bursts, and after load subsides.

Heap used shows how much Java heap objects occupy; RSS shows which process pages are resident; virtual memory shows mapped/reserved address space; page cache shows file data held by the kernel. Reconciling metrics across exact JVM, process, host, and cgroup scopes helps locate sources of memory growth, explain container OOMs, and establish an evidence-based runtime budget.
