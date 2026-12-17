# Page Cache, Mapped Memory, and Environment Memory Accounting

A Java process can maintain a nearly flat heap while container memory usage keeps climbing until OOM. One frequently overlooked cause is the operating system's page cache and memory-mapped files. When an application reads files, Linux can retain file pages in the page cache to speed up subsequent reads. When an application uses `mmap`, accessed file pages can appear simultaneously in the process's working set and in the file-backed memory charged by the cgroup.

To understand this accurately, separate three perspectives:

- **JVM:** heap, metaspace, code cache, direct buffers, thread stacks, and native allocations tracked by the JVM.
- **Process:** virtual address space, resident memory, private/shared pages, and process mappings.
- **Container/cgroup:** total memory charged to the cgroup, including anonymous memory, file cache, and certain kernel memory depending on configuration/kernel.

These figures overlap. Do not add RSS to heap, or RSS to page cache, and treat the result as total memory. Understand which metrics are subsets, which represent shared memory, and which define the container's actual limit.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU and memory, threads, files, sockets, connection pools, and buffers. Learners control allocation lifecycles, set timeouts, bound loads, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus here is separating heap from file-backed memory, understanding how page cache and mapped memory are accounted in processes/containers, and sizing memory budgets properly for the runtime environment.

## 1. Three Memory Layers to Distinguish

~~~text
Container / cgroup memory
|
+-- Anonymous memory
|   +-- Java heap pages
|   +-- Thread stacks
|   +-- Native malloc / runtime allocations
|   +-- Private copy-on-write pages
|
+-- File-backed memory
|   +-- Page cache for ordinary file I/O
|   +-- Pages touched through mmap
|   +-- Shared memory / tmpfs (accounting details vary)
|
+-- Kernel memory
    +-- Page tables
    +-- Socket buffers
    +-- Kernel stacks and slab

Process RSS/PSS: resident pages mapped into that process
JVM metrics: only selected JVM-managed or JVM-observed regions
~~~

This is a conceptual diagram, not an exact arithmetic sum. A file page mapped into a process can appear simultaneously in the process's RSS and in the cgroup's file memory. Resident heap also appears in RSS. Avoid summing overlapping metrics.

### 1.1. JVM Memory

JVM metrics typically show:

- Heap used: portion of the heap currently occupied by objects.
- Heap committed: heap space the JVM has committed for use.
- Heap max: upper bound of the heap.
- Metaspace and compressed class space.
- Code cache.
- Direct buffer pools if the application uses NIO.
- Thread counts and selected runtime statistics.

These numbers do not represent the entire process or container. For example, page cache is not the Java heap; socket buffers and many kernel allocations also sit outside the heap.

Heap committed also does not mean every byte is resident in RAM. Some pages may be untouched, reclaimed, or managed in JVM/OS-dependent ways. Heap used counts live object usage per the JVM, not RSS.

### 1.2. Process Memory

A process has a virtual address space. It contains mapped or reserved regions, though not all reside in RAM.

- **VSZ/VIRT:** size of the virtual address space.
- **RSS:** pages currently resident and mapped into the process.
- **PSS:** RSS divided proportionally across processes mapping shared pages.
- **USS:** private resident portion of the process, typically derived from private clean + private dirty.

RSS can count the entirety of shared pages for each process. If three processes map the same 100 MiB file page, each process's RSS can reflect that 100 MiB; summing RSS across all three counts the shared pages three times. PSS divides the shared portion by the number of mappings/processes to estimate resident memory attributable to each process.

PSS is helpful when analyzing processes sharing memory, yet is still not total cgroup usage. It does not replace `memory.current`.

### 1.3. Container/Cgroup Memory

Containers are constrained by cgroup limits, not by an individual JVM's heap. On Linux cgroup v2:

- `memory.current`: memory currently charged to the cgroup and descendants.
- `memory.max`: hard limit; `max` means no hard limit is set at that level.
- `memory.high`: pressure threshold; exceeding it can trigger throttling/reclaim on tasks.
- `memory.stat`: breakdown of memory categories such as `anon`, `file`, `kernel`, and detailed counters.
- `memory.events`: event counters such as `high`, `max`, `oom`, and `oom_kill`.
- `memory.swap.current` / `memory.swap.max`: swap in use and swap limit if the controller is enabled.

Cgroups account for memory outside the heap, including file cache and kernel memory per the memory controller. Shared-page charging rules and exact field details depend on kernel/cgroup configuration; rely on the environment's actual cgroup numbers rather than deriving them from individual process RSS.

## 2. What Is Page Cache?

The page cache is kernel cache holding file contents read from or written to a filesystem. When an application reads a file, the kernel can load data from storage into the page cache and then copy it into a user buffer. Subsequent reads can be served from RAM instead of hitting storage.

~~~text
Application read()
       |
       v
Kernel filesystem
       |
       +---- page cache hit ----> copy data to user buffer
       |
       +---- page cache miss ---> storage read
                                  |
                                  v
                              page cache
                                  |
                                  v
                           copy to user buffer
~~~

Page cache improves I/O performance and reduces storage reads. Growing after file reads does not make it a memory leak. Linux routinely uses spare RAM to cache data and can reclaim many clean pages when needed.

However, in a memory-limited container, file cache can still be charged to cgroup usage. If cache grows alongside anonymous or kernel memory, the cgroup can hit `memory.max`. The kernel must then reclaim memory; if reclamation falls behind or pressure spikes too quickly, processes can be OOM-killed.

### 2.1. Clean Pages and Dirty Pages

- **Clean page:** RAM contents match the backing store file; can be dropped from cache and re-read from storage when needed.
- **Dirty page:** modified and not yet written back completely; the kernel must flush data to storage before safely discarding it.

Clean file cache is usually easier to reclaim. Dirty cache requires writeback; if storage is slow, writeback backlogs can hold memory longer and increase I/O latency.

Some pages cannot be reclaimed immediately because they are pinned, locked, or in special memory states. `mlock`, native pinning, and special I/O APIs must be budgeted separately.

### 2.2. Page Cache Can Grow While Heap Does Not

Suppose an application streams a 4 GiB log file:

1. Java reads chunks via `FileChannel` or `InputStream`.
2. The kernel brings file pages into the page cache.
3. The application finishes processing each chunk and releases byte arrays.
4. Heap returns to baseline, yet cgroup file memory remains high because the kernel keeps cached pages.
5. Under memory pressure, clean pages can be reclaimed.

Thus, a stable heap does not suffice to prove container memory is stable. Inspect `memory.stat` and `memory.current`.

## 3. How Do Memory-Mapped Files Work?

Memory mapping binds a file region into a process's virtual address space. The application accesses file contents like memory; the kernel loads pages on demand via page faults.

~~~text
Process virtual address space
       |
       +---- VMA: file mapping
                    |
                    | first access -> page fault
                    v
               file page
                    |
                    v
                page cache
                    |
                    v
             physical RAM page
~~~

Merely creating a mapping does not read the entire file into RAM immediately. When the process touches regions, page faults prompt the kernel to load the corresponding pages. Those resident pages appear in the process's RSS/PSS and are charged by the memory controller per cgroup rules.

### 3.1. Virtual Size Differs from Resident Size

Suppose an application maps an 8 GiB file yet reads only the first 100 MiB:

- Virtual address space may show a mapping near 8 GiB.
- RSS grows mainly for the pages actually resident and mapped.
- Page cache may retain read file pages after the process stops touching a region.
- Cgroup file memory can grow with cache pages charged to the cgroup.

Do not conclude a process is using 8 GiB of RAM merely because `VSZ`/`VIRT` jumped by 8 GiB. Nor assume mapping is free merely because the heap stays flat.

### 3.2. `MAP_SHARED` and `MAP_PRIVATE`

| Mapping type | On write to mapped region | Memory consequence |
|---|---|---|
| Shared | Changes reflect into the file-backed mapping per filesystem semantics | Pages can become dirty file cache requiring writeback |
| Private | Writes trigger copy-on-write private pages | Can increase anonymous/private memory of the process |

With private mappings, initial reads can share file-backed pages. On writes, the kernel allocates private pages for the process; copy-on-write can sharply increase anonymous memory. This explains why a program that maps a file and then mutates data can drive up RSS/private dirty pages.

Do not use private mappings as a free way to create mutable copies. If mutating large datasets, budget for copy-on-write pages.

## 4. Where Are Mapped Pages Counted?

A file-backed page mapped and touched by a process can appear across multiple layers:

- Process RSS: resident pages mapped into the process.
- Process PSS: proportional share of shared/private pages.
- Cgroup `memory.stat`: `file`/`file_mapped` and related fields depending on kernel.
- Cgroup `memory.current`: total memory charged to the cgroup.

These numbers describe different views of the same physical page. Do not add `RSS + file_mapped + memory.current`.

### 4.1. Example: Two Processes Mapping the Same File

Suppose two processes read the same 64 MiB file region:

| Illustrative metric | Process A | Process B |
|---|---:|---:|
| Shared mapped resident pages | 64 MiB | 64 MiB |
| RSS including shared pages | +64 MiB | +64 MiB |
| PSS splitting shared portion in half | +32 MiB | +32 MiB |

Combined RSS across the two processes reports 128 MiB for that shared region even though only about 64 MiB of physical shared pages exist. Combined PSS across the two processes apportions roughly 64 MiB.

This is a simplified example assuming both processes share every page with no private copies. Cgroup charging still requires reading `memory.current`/`memory.stat`; PSS is not a cgroup counter.

### 4.2. Do Not Sum Overlapping Metrics

Incorrect example:

\[
\text{Total}=\text{RSS}+\text{Heap used}+\text{Page cache}
\]

Resident heap is already included in RSS. Mapped file pages can appear in both RSS and file cache. Summing them double-counts.

Instead use:

- JVM metrics to understand heap and JVM-managed regions.
- PSS/RSS to understand process resident mappings.
- Cgroup `memory.current` to compare against the container limit.
- `memory.stat` to locate which memory category is growing.

## 5. Java `MappedByteBuffer` and Mapping Lifecycles

Java's `FileChannel.map()` creates a `MappedByteBuffer` over a file region. File contents are accessed through the mapping; file bytes are not copied wholesale into the Java heap simply by calling `map()`.

~~~java
Path path = Path.of("/data/index.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    long size = channel.size();
    if (size > 0) {
        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size);

        byte first = mapped.get(0);
        processHeader(first);
    }
}
~~~

This example reads only the first byte for illustration; real applications must control file size, offset/length, and concurrent file modifications. `MappedByteBuffer` is a small wrapper object on the heap, while the mapping and file pages reside off-heap.

### 5.1. Closing `FileChannel` Does Not Immediately Unmap

Mappings have their own lifetime. Closing `FileChannel` does not necessarily unmap the `MappedByteBuffer` region right away. With the traditional mapping API, unmapping can depend on the buffer becoming unreachable and JVM/GC cleanup; GC timing is not guaranteed.

This can cause:

- Old mappings continuing to occupy virtual address space.
- File handles or mappings retaining resources longer than expected depending on OS/JDK.
- Difficulty replacing or deleting files on certain operating systems.
- Mapped pages remaining resident/page-cached until reclaimed.

Do not use reflection into internal cleaner APIs as a default solution; that relies on implementation details that can change across JDKs. If deterministic lifetimes are required, select APIs/JDKs offering publicly supported scope/unmap mechanisms and verify the exact version's contract.

### 5.2. Do Not Map Large Files Merely Because Mapping Is Convenient

Before using memory mapping, weigh:

- Maximum file size and number of concurrently mapped files.
- Mapping count and virtual address/VMA limits.
- Sequential vs. random access patterns.
- Number of processes mapping the same file.
- Lifetimes and how mappings are closed.
- Container memory limit and file cache.
- Behavior if files are truncated or modified while mapped.

For sequential streaming, chunked `FileChannel`/`InputStream` reads can make memory easier to bound. Mapping suits measured access patterns and workloads, not every large file by default.

## 6. Reading Cgroup v2 Memory Metrics

In Linux containers using cgroup v2, the following files are typically mounted under `/sys/fs/cgroup` or the process's cgroup path:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

If the process sits in a nested cgroup, locate its exact cgroup path from `/proc/<pid>/cgroup` and read files at that path. In some container environments, mount namespaces place the current cgroup at `/sys/fs/cgroup` root.

### 6.1. `memory.current`, `memory.high`, and `memory.max`

| File | Meaning |
|---|---|
| `memory.current` | Total memory currently charged to the cgroup and descendants |
| `memory.high` | Pressure/throttling threshold; exceeding it can trigger reclaim/throttling on tasks |
| `memory.max` | Hard memory limit; failing to reclaim enough can trigger cgroup OOM |
| `memory.swap.current` | Swap currently used by the cgroup if present |
| `memory.swap.max` | Swap limit of the cgroup if configured |

`memory.high` is not a hard cap like `memory.max`. Exceeding `high` typically triggers reclaim pressure and can raise latency; exceeding `max` can lead to OOM if the kernel cannot reclaim enough.

### 6.2. Important Fields in `memory.stat`

Common fields on cgroup v2:

| Field | Interpretation |
|---|---|
| `anon` | Anonymous memory, e.g., resident heap, stacks, and anonymous allocations |
| `file` | File-backed cache, including certain `shmem`/`tmpfs` per kernel accounting |
| `kernel` | Kernel memory charged to the cgroup |
| `kernel_stack` | Kernel stack memory |
| `pagetables` | Page table memory |
| `sock` | Socket buffer memory |
| `file_mapped` | Mapped file-backed pages |
| `file_dirty` | Dirty file-backed pages |
| `file_writeback` | File pages undergoing writeback |
| `inactive_file` | File pages on the inactive LRU list |
| `active_file` | File pages on the active LRU list |
| `shmem` | Shared memory/`tmpfs`-related pages; typically a subset of `file` accounting |

Field lists can change across kernels. Some fields are subsets or detailed breakdowns of others; do not sum every line in `memory.stat` to produce a total. `file_mapped` is likewise not an independent pool to add on top of `file`.

`inactive_file` is useful for gauging file cache reclaimability, yet do not assume all `inactive_file` can be freed instantly. Dirty, pinned, mapped/active, or system-constrained pages complicate reclamation.

### 6.3. `memory.events` and `memory.pressure`

`memory.events` provides per-cgroup event counters, typically including:

- `low`: times the cgroup underwent reclaim past the `memory.low` protection threshold.
- `high`: tasks throttled or put into direct reclaim for exceeding `high`.
- `max`: times usage approached `memory.max`.
- `oom`: times an allocation pushed the cgroup toward OOM.
- `oom_kill`: number of processes in the cgroup terminated by an OOM killer.

`memory.pressure` provides Pressure Stall Information (PSI) for memory. PSI shows the time tasks are stalled waiting on memory/reclaim. Inspect trends over time windows; a single absolute counter reading does not reveal severity.

If `memory.events` shows `high` climbing continuously without `oom_kill`, the container may already be slowed down by reclaim. This still warrants investigation rather than waiting for a process kill.

### 6.4. If the Environment Uses Cgroup v1

Older systems may use cgroup v1. Common files in the memory controller include:

- `memory.usage_in_bytes`: current usage per controller.
- `memory.limit_in_bytes`: memory limit.
- `memory.stat`: statistics including fields like `cache`, `rss`, `mapped_file`, `dirty`, and `writeback` depending on kernel.
- `memory.failcnt`: count of limit hits per controller semantics.

Field names and calculations differ from cgroup v2; do not apply v2 formulas/interpretations directly to v1. Before building dashboards or alerts, verify the running cgroup version and kernel.

## 7. Reading Process Memory on Linux

For a Java process with PID `PID`, you can inspect:

~~~bash
cat /proc/$PID/status
cat /proc/$PID/smaps_rollup
~~~

In `smaps_rollup`, commonly useful fields include:

~~~text
Rss
Pss
Shared_Clean
Shared_Dirty
Private_Clean
Private_Dirty
Anonymous
Swap
~~~

Meanings:

- `Rss`: total resident pages mapped into the process.
- `Pss`: resident portion divided proportionally for shared pages.
- `Shared_Clean`/`Shared_Dirty`: clean/dirty shared pages.
- `Private_Clean`/`Private_Dirty`: clean/dirty private pages.
- `Anonymous`: resident anonymous memory.
- `Swap`: swapped-out process pages if swap accounting is enabled.

`/proc/<pid>/status` contains `VmRSS`, `VmSize`, and general fields. `VmRSS` can be an approximate figure; when detailed analysis is required, inspect `smaps`/`smaps_rollup` and appropriate system tools.

### 7.1. Finding Which Mapping Occupies Resident Memory

`/proc/<pid>/smaps` lists each memory mapping along with size, RSS, PSS, and page states. It helps distinguish:

- Anonymous mappings.
- Java heap mappings.
- Shared libraries.
- Application file-backed mappings.
- Direct/native allocation mappings.

Reading `smaps` can be expensive on large processes; check `smaps_rollup` first for totals before reading detailed mappings when needed. Do not poll excessively in production if collection introduces noticeable overhead.

## 8. Combining JVM, Process, and Cgroup Metrics

No single metric explains all memory. Combine sources:

| Source | Question |
|---|---|
| JVM heap used/committed/max | Is the object heap growing? |
| Direct buffer pool | Are NIO direct buffers growing? |
| NMT summary | Which JVM native categories are growing? |
| Process RSS/PSS | How many resident mappings does the process hold? |
| `smaps_rollup` | Is resident memory private or shared? |
| Cgroup `memory.current` | How much is the container consuming per the memory controller? |
| Cgroup `memory.stat` | Is `anon`, `file` cache, `kernel`, or `sock` growing? |
| `memory.events`/PSI | Is there reclaim pressure or OOM events? |

### 8.1. Native Memory Tracking

If the JVM starts with Native Memory Tracking (NMT), you can run:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT categorizes certain JVM-managed native memory such as threads, classes, code, GC, and internal. NMT must be enabled at JVM startup, carries overhead, and does not track all allocations from third-party native libraries or kernel page cache. Do not treat NMT as total container memory.

### 8.2. Direct Buffers

Java NIO direct buffers use memory outside the heap. Direct buffer pool metrics help catch growth, yet an application's native memory has many other sources. A proper direct memory limit does not automatically bound page cache, socket buffers, or all native allocations.

If heap is stable and direct buffers are stable yet cgroup file memory grows, investigate file I/O, memory mappings, `tmpfs`, and filesystem caches.

## 9. Example Container Budget Calculation

Suppose a container has a 4 GiB hard limit. An illustrative initial budget might include:

| Item | Reference budget |
|---|---:|
| Target JVM heap resident working set | 2.0 GiB |
| Metaspace, code cache, and JVM native (excluding direct buffers) | 350 MiB |
| Thread stacks and other runtime native | 300 MiB |
| Direct buffers and third-party native libraries | 350 MiB |
| File cache/mapped working set | 500 MiB |
| Kernel/sockets/page tables and overhead | 200 MiB |
| Safety headroom | approx. 348 MiB |

This is an example dividing a budget into expected cost categories, not a direct addition of JVM/RSS/cgroup metrics. Categories in a capacity plan must be defined without overlap; resident heap and file-backed pages can still appear in RSS, while file cache is reflected in cgroups. Do not add RSS or heap metrics a second time into the table. Measure actual working sets and headroom via load testing.

### 9.1. `Xmx` Should Not Equal `memory.max`

If `Xmx` is set equal to the entire container memory limit, the JVM may still need:

- Metaspace and code cache.
- GC structures and native runtime.
- Thread stacks.
- Direct buffers.
- Native library allocations.
- File-backed working set/page cache.
- Kernel memory and socket buffers.

The container can then OOM before the heap even reaches `Xmx`. `MaxRAMPercentage` lets the JVM compute a heap target from memory detected via the JDK's container awareness, yet does not know how much direct memory, mapping, thread stack, or page cache the workload actually needs. Keep headroom and measure in practice.

### 9.2. `tmpfs` Also Consumes Memory

Files in `tmpfs` or memory-backed volumes can be charged to the memory cgroup rather than consuming only disk. `tmpfs`/`shmem` pages hold memory-backed data; they cannot simply be dropped like clean cache of regular files without losing contents. If swap is enabled, some pages may be swapped per kernel policy, yet they still carry costs and separate limits. If an application writes temporary files, upload buffers, or caches to `tmpfs`, memory usage can climb even if the heap stays flat.

Check mount types and `tmpfs` capacity. Bound sizes, file counts, and lifetimes; delete temporary files upon completion. Do not assume `/tmp` always resides on physical disk.

## 10. When Is Page Cache Reclaimed?

The kernel manages caches according to page states and memory pressure. Key principles:

- Clean file cache can generally be dropped and re-read when needed.
- Dirty file cache requires writeback before reclamation.
- Mapped yet clean pages can still be reclaimed; subsequent accesses can trigger page faults and re-reads.
- Pinned/locked pages or non-reclaimable states are hard to reclaim.
- Anonymous memory may require swap or OOM handling if RAM runs short.

Do not rely on page cache being "reclaimable" as an excuse to ignore container limits. Reclaim has I/O and CPU costs; direct reclaim can stall request threads. If the file working set is large and continuously accessed, reclaim followed by re-faulting can trigger thrashing.

### 10.1. Reclaim Pressure and Thrashing

When a cgroup persistently exceeds `memory.high`, the kernel can reclaim file cache and/or process anonymous memory per policy. If the application immediately re-accesses recently reclaimed pages, page faults and I/O spike. The system may stay below the hard limit yet suffer severe latency increases.

Watch:

- Increasing `memory.events` `high`.
- Increasing PSI memory `some`/`full`.
- Increasing major page faults or storage reads.
- Rising request latency despite relatively flat heap.
- Heavy file cache oscillation and rising I/O queues.

These signal that the working set does not fit within the memory budget or file access is too random relative to cache capacity.

## 11. Distinguishing Memory Leaks from Page Cache Growth

Page cache can grow with the volume of files read and shrink under pressure; that is typically normal cache behavior. Memory leaks typically manifest as allocations or references that fail to release according to expected lifetimes.

| Observation | Possibilities to check |
|---|---|
| Heap used rises across multiple GC cycles | Heap retention/leak or workload holding objects long-term |
| Heap flat, `anon` rises | Native allocations, thread stacks, private COW, or heap resident changes |
| Heap flat, `file` rises | Page cache, `mmap`, `tmpfs`, or file-backed workloads |
| `file_mapped` rises | Many file-backed pages actively mapped |
| `file_dirty`/`file_writeback` rises | Write-heavy workload or slow storage |
| RSS rises, PSS rises proportionally | Process holds more resident pages |
| Total RSS across processes rises while PSS barely changes | Shared mappings double-counted in RSS |
| `memory.current` rises while process RSS stays flat | File cache/kernel memory or another process in the same cgroup |

Do not diagnose from a single snapshot. Collect time series before, during, and after workloads; compare after file reads/writes stop and after memory pressure occurs.

## 12. Procedure for Investigating Rising Container Memory with Flat Heap

1. Confirm the exact cgroup and container hard limit.
2. Record `memory.current`, `memory.max`, `memory.high`, and `memory.events`.
3. Read `memory.stat`, comparing `anon`, `file`, `kernel`, `file_mapped`, `file_dirty`, and `file_writeback`.
4. Measure JVM heap used/committed/max and direct buffer pools.
5. Measure process RSS/PSS via `smaps_rollup`.
6. If RSS grew, inspect `smaps` to find file mappings, anonymous mappings, or shared libraries.
7. Check whether the application reads large files, `mmap`s indexes/databases, writes to `tmpfs`, or creates many temp files.
8. Check file descriptors, mapping counts, and `MappedByteBuffer` lifetimes.
9. Inspect PSI, page faults, and disk I/O to identify reclaim pressure/thrashing.
10. Compare memory after the workload stops and after a reclaim window.
11. Tune `Xmx`, direct memory, mapping windows, concurrency, and file cache working sets.
12. Confirm cgroup usage retains headroom and `memory.events` stops climbing abnormally during load tests.

If `memory.current` rises while `file` does not, widen inspection to `anon`, `kernel`, `sock`, `pagetables`, other processes in the same cgroup, and native allocations. If `file` rises sharply, identify which file cache belongs to the workload rather than manually flushing caches immediately.

## 13. Sample Diagnostic Commands on Linux

### 13.1. Cgroup v2

~~~bash
printf 'current: '; cat /sys/fs/cgroup/memory.current
printf 'high:    '; cat /sys/fs/cgroup/memory.high
printf 'max:     '; cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
grep -E '^(anon|file|kernel|sock|pagetables|file_mapped|file_dirty|file_writeback|inactive_file|active_file|shmem) ' /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

Commands assume the current cgroup is mounted at `/sys/fs/cgroup`. If the process resides in a nested cgroup, read the exact path from `/proc/<pid>/cgroup`.

### 13.2. Process

~~~bash
grep -E '^(VmSize|VmRSS|VmData|VmStk|VmSwap):' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

To inspect individual mappings:

~~~bash
less /proc/<pid>/smaps
~~~

Check regions with file pathnames, `Rss`, `Pss`, `Private_Dirty`, `Shared_Clean`, `Anonymous`, and `VmFlags`. Do not conclude a mapping occupies its entire `Size` from `Size` alone; compare resident pages.

### 13.3. JVM

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

NMT commands yield useful data only if the JVM started with Native Memory Tracking enabled. If disabled, do not estimate native memory by subtracting heap from RSS; the difference also includes mappings and shared memory.

### 13.4. Docker and Container Runtimes

`docker stats` helps check trends quickly, yet how cache/working set is presented can differ across CLI, API, and runtime. When investigating close to hard limits, cross-check raw cgroup numbers and verify the exact cgroup path. Do not compare two dashboards directly if they use different definitions.

## 14. Managing Mapped Memory and Page Cache in Applications

Operational principles:

- Choose chunked streaming if random access across the entire file is unnecessary.
- Bound the number of concurrent file mappings and mapped region sizes.
- Keep mapping lifetimes short and explicit; use APIs with deterministic cleanup scopes where supported by the platform/JDK.
- Do not retain `MappedByteBuffer`s indefinitely in static caches.
- Avoid copy-on-write on large file regions without a byte budget.
- Bound temporary files, `tmpfs`, and upload buffers.
- Apply backpressure so reads do not outpace processing/writes.
- Measure file cache and mapped resident memory under the same workload alongside heap/direct memory.
- Leave headroom for kernel, socket buffers, page tables, and native allocations.

Do not use `drop_caches` as a production remedy for memory leaks. That action affects the entire host, evicts useful caches, and can slow workloads down due to storage re-reads. Use it only in controlled test environments when comparing cold-cache vs. warm-cache behavior.

## 15. Load Tests and Fault Tests

Design tests to isolate heap, page cache, and mappings:

1. Read files sequentially with a small heap buffer; measure heap/RSS/cgroup `file`.
2. Read the same file a second time to observe cache hits.
3. Map a large file while touching only a small slice; compare `VIRT` and `RSS`.
4. Scan an entire mapped file; measure file cache and PSS.
5. Map the same file from two processes; compare combined RSS vs. PSS.
6. Write through a shared mapping and observe dirty/writeback pages.
7. Write to a private mapping to observe copy-on-write/anonymous memory.
8. Write temp files to `tmpfs` and observe cgroup usage.
9. Run below `memory.high` to observe reclaim/throttling.
10. Set `memory.max` near the working set to test OOM behavior in a test environment.
11. Stop the workload and observe cache reclaim/mapping lifetimes.
12. Re-run with varying `Xmx`, mapping windows, and concurrency.

Measure heap used/committed, direct buffers, RSS/PSS, `memory.current`, `memory.stat`, PSI, major page faults, storage I/O, and request latency. After tests, confirm no mappings or buffers outlive expected lifetimes and the container retains proper headroom.

## 16. Common Pitfalls

1. **Treating the heap as all memory:** page cache, native allocations, thread stacks, and kernel memory still consume container capacity.
2. **Treating VSZ as RAM in use:** virtual mappings do not equal resident pages.
3. **Adding RSS and heap used:** resident heap is already part of RSS.
4. **Adding RSS and file cache:** mapped file-backed pages can appear in both views.
5. **Summing RSS across multiple processes:** shared pages can be double-counted; use PSS to apportion.
6. **Treating page cache as a leak:** cache can grow to utilize RAM and reclaim when needed, yet still counts against cgroups.
7. **Assuming all file cache reclaims instantly:** dirty, pinned, or special-state pages make reclaim slower/harder.
8. **Assuming `mmap` is free file reading:** page faults, I/O, resident pages, and virtual mappings all carry costs.
9. **Assuming closing `FileChannel` immediately unmaps:** mappings have independent lifetimes.
10. **Ignoring `tmpfs`:** temp files on `tmpfs` can consume memory cgroups.
11. **Setting `Xmx` equal to `memory.max`:** leaves no headroom for native, cache, and kernel memory.
12. **Relying on NMT as total container memory:** NMT excludes third-party native libraries/kernel/page cache.
13. **Looking only at `docker stats`:** verify definitions and cross-check raw cgroup metrics.
14. **Waiting for OOM to investigate:** `memory.high`, PSI, and reclaim stalls signal pressure early.
15. **Manually flushing caches to fix leaks:** hurts performance without fixing allocation sources.

## 17. Checklist for Container JVM Memory Accounting

- Know whether the container uses cgroup v1 or v2 and read the exact cgroup path.
- Monitor `memory.current`, `memory.high`, `memory.max`, and `memory.events`.
- Distinguish heap used/committed/max.
- Monitor direct buffers, threads, and JVM native categories.
- Read RSS/PSS to understand private/shared resident pages.
- Use `memory.stat` to separate `anon`, `file`, `kernel`, `sock`, and mapped file pages.
- Do not add metrics covering overlapping memory regions.
- Understand clean/dirty page cache and reclamation behavior.
- Bound the count, size, and lifetime of file mappings.
- Bound `tmpfs`, temp files, and file descriptors.
- Set `Xmx` and direct memory with headroom for other memory groups.
- Monitor PSI, page faults, I/O, and latency under memory pressure.
- Load test with cold/warm caches, `mmap`, shared mappings, and `memory.high`/`max`.
- Confirm the container retains headroom and shows no abnormal rise in OOM/reclaim events.

Page cache and mapped memory are part of the actual working set even though they sit outside the Java heap. By reading JVM metrics, process RSS/PSS, and cgroup `memory.current`/`memory.stat` properly, operations teams can distinguish heap retention from file cache, mappings, and kernel memory. Container budgets must therefore cover anonymous memory, file-backed working sets, native allocations, and headroom rather than pushing heap right up against the container limit.
