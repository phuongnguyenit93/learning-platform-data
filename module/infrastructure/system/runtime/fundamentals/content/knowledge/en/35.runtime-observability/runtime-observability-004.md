# Allocated Memory, Live Memory, and Resident Memory

When observing a program's memory, you may see three very different numbers: the amount of memory the program has allocated, the amount of data still being retained, and the number of memory pages currently resident in RAM. They describe different aspects of the memory lifecycle.

**Allocated memory** refers to memory regions requested from an allocator or runtime. It is important to distinguish the total volume of allocations that have occurred, the allocation rate, and the amount of allocations currently outstanding. **Live memory** describes data or allocations still retained under the system's memory management model. **Resident memory** describes the virtual address pages currently present in physical memory as measured by the operating system.

These three quantities do not necessarily rise and fall together. A program can allocate huge numbers of short-lived objects while live memory stays stable. A small object can retain a large object graph. A process may free objects while the allocator keeps the pages obtained from the OS, causing RSS not to drop immediately. Conversely, a large virtual memory region may not have been touched yet and therefore does not consume a corresponding amount of RAM.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding language-agnostic runtime behavior**. Here, runtime refers to the runtime of programs and software in general, not belonging to a specific language. The concepts apply to managed heaps, native allocators, processes, services, containers, and operating systems; exact metric names and calculation methods depend on the runtime, allocator, OS, and platform version.

## 1. Three Perspectives on Memory

The three concepts in this lesson answer three different questions:

| Quantity | Question | Example |
| --- | --- | --- |
| Allocated memory | How much memory has the program requested? | Total allocations of 2 GB in one minute |
| Live memory | How much data/allocations are still retained? | Live heap after GC is 300 MB |
| Resident memory | How many of the process's pages are present in RAM? | RSS is around 500 MB |

You must clarify whether an "allocated" metric refers to total allocated volume, allocation rate, or outstanding bytes at the time of measurement. Otherwise, charts with the same name may represent different quantities.

~~~mermaid
flowchart TD
    A["Allocation requests"]
    A --> B["Allocated volume / rate"]
    A --> C["Outstanding allocations"]
    C --> D["Live / retained data"]
    D --> E["Virtual memory pages"]
    E --> F["Resident pages in RAM"]
    C --> G["Freed allocations"]
    G --> H["Allocator reuse / cache / release"]
    H --> F
~~~

This diagram is a conceptual model. An allocation does not map one-to-one to a physical page; the allocator, runtime, and OS can pack multiple allocations into the same memory region or retain freed regions for reuse.

## 2. Allocation Is an Event in the Memory Lifecycle

An allocation occurs when a program requests a memory region from an allocator, runtime, or operating system. The request can come from:

- Creating an object or collection.
- Creating a buffer for I/O or networking.
- Allocating native memory for a library.
- Expanding an arena or heap segment.
- Mapping a virtual address region.
- Creating a stack or thread-private data region.
- Allocating memory for a GPU or device via a dedicated API.

An allocation may be served from an existing free list or arena without invoking the kernel. When the allocator runs out of suitable regions, it may request more memory from the OS or expand the heap/mapping.

Thus, the number of allocation calls does not equal the number of OS page allocations. A program with millions of small objects might use only a handful of heap segments previously acquired by the allocator.

## 3. Total Allocated Volume, Allocation Rate, and Outstanding Bytes

Three allocation metrics are frequently confused:

- **Cumulative allocated bytes:** total bytes allocated over an interval or since process start. Usually increases monotonically unless the counter resets.
- **Allocation rate:** bytes allocated per unit of time, e.g., MB/s.
- **Outstanding allocated bytes:** bytes allocated but not yet freed at the time of measurement, according to allocator/runtime accounting.

For example, a worker allocates 100 MB per second and frees nearly all of it after each batch. Cumulative allocated bytes rise rapidly, allocation rate is high, yet outstanding bytes may fluctuate around just 20 MB.

~~~text
interval       allocated       freed       outstanding
t0             100 MB          80 MB       20 MB
t1             200 MB          180 MB      20 MB
t2             300 MB          280 MB      20 MB
~~~

These numbers are illustrative examples. They show that cumulative allocation can rise continuously while the amount currently retained does not grow. When diagnosing a memory leak, you cannot look only at cumulative allocation totals.

## 4. Allocation Rate and Pressure on the Runtime

A high allocation rate can incur costs even if every object is eventually freed.

Costs can include:

- Allocator work to locate suitable blocks.
- Initialization and zero-filling per API contracts.
- Memory bandwidth consumption and cache pollution.
- More frequent garbage collection in managed runtimes.
- Increased resizing/copying of collections or buffers.
- Higher pressure on native heaps or memory pools.
- More page faults when touching newly mapped memory regions.

A high allocation rate is not inherently a bug. A workload handling heavy request traffic or large data may need to allocate extensively. The important questions are whether allocation cost is proportional to throughput, and whether objects are freed or reused in a timely manner.

## 5. Live Memory

Live memory describes memory still retained according to the runtime or allocator's model.

In a managed runtime with a garbage collector, the live heap is typically estimated after GC completes: objects still reachable from GC roots are considered live. Roots may include thread stacks/registers, global/static references, handles, and runtime-managed regions.

In native memory, the allocator may report outstanding allocations: blocks that have been allocated and not yet freed. This is not strictly identical to "reachable" in the GC sense. An allocation may have lost its pointer yet still not be freed; it is a leak in accounting even though the program no longer has a valid way to access that block.

Therefore, when using the term live memory, specify whether you mean managed live objects, native outstanding allocations, live bytes per a profiler, or another definition.

## 6. Reachable, Retained, and Memory Leaks

A **reachable object** is an object accessible from a root via references under the memory management model. **Retained memory** is the amount of memory that could be freed if a specific reference or owner stopped holding it, according to a tool's analysis.

A small object can keep a large graph alive:

~~~text
Global cache
    -> one cache entry
        -> response object
            -> large byte buffer
            -> parsed document
                -> many child objects
~~~

If a cache retains entries longer than expected, a tiny reference can keep hundreds of MBs of data alive. This is a retention issue even without a high allocation rate.

In managed runtimes, objects that remain reachable will not be reclaimed by GC simply because the application "no longer needs" them in business logic. In native code, objects or buffers must be released according to their ownership contract. A memory leak can manifest as growing retained objects, growing outstanding native allocations, or unreturned resources.

## 7. Live Heap After Garbage Collection

A heap snapshot taken before GC may contain objects that are no longer reachable but have not yet been reclaimed. Therefore, the live heap is usually analyzed after an appropriate collection or according to a runtime-defined metric.

Keep in mind:

- Not every runtime allows forcing a full GC safely in production.
- A full GC can cause pauses and alter the state being observed.
- Concurrent/incremental GCs can complicate snapshot timing and collection semantics.
- Finalizers or cleanup queues can delay deallocation.
- Native memory tied to managed objects may be released later.
- Weak references, pinning, and handles have specific semantics.

You should not force GC just to make a heap chart drop and conclude the issue is solved. Instead, observe live data trends, allocation rates, GC frequency, and retention paths.

## 8. Heap Used, Committed, and Reserved

Managed runtimes typically distinguish heap concepts:

- **Used:** the portion of the heap currently accounted by the runtime as used for objects or allocations.
- **Committed:** the heap region the runtime has committed to using, typically corresponding to regions backed via OS/runtime mechanisms.
- **Reserved:** virtual address space the runtime sets aside in advance to allow heap expansion.
- **Free within heap:** free space inside the already reserved/committed heap according to runtime semantics.
- **Live after collection:** the data remaining live after collection as measured by the runtime.

Exact names and semantics differ across runtimes. You should not compare a "heap used" metric from two different runtimes as if they used the same calculation.

Reserved virtual address space does not mean RAM is consumed. Committed memory does not necessarily reside entirely in RAM at the time of reading either.

## 9. Native Memory and Off-Heap Memory

A process can use memory outside the managed heap:

- Native library allocations.
- Direct/off-heap buffers.
- Memory-mapped files.
- Thread stacks.
- JIT code caches.
- Runtime metadata and internal structures.
- GPU/device memory.
- Shared memory or IPC regions.

A heap profiler inspecting only managed objects may miss most of these regions. For example, an application might have a stable managed heap while direct buffers or native library allocations grow continuously.

Determine the scope of each tool: managed heap, native allocator, process address space, mapped files, or device memory. Do not sum metrics from different accounting domains without checking for overlap.

## 10. Virtual Memory and Resident Memory

Processes operate with virtual addresses. The OS and hardware map virtual address pages to physical pages, file-backed pages, or other backing mechanisms.

- **Virtual address space:** the address range a process can reference or has reserved/mapped.
- **Resident memory:** pages currently resident in RAM according to OS metric definitions.
- **Non-resident pages:** pages not currently in RAM, which may need to be loaded from file/swap or backed upon access.
- **Committed/backed memory:** memory with backing under OS management mechanisms; does not mean every byte is currently resident.

A 4 GB virtual memory region might have only a few MBs touched and resident. Conversely, a process can have high RSS due to page cache or mapped files even when the live object heap is small.

## 11. RSS, Working Set, PSS, and USS

Operating systems and tools use different metric names.

| Metric | General Meaning | Key Notes |
| --- | --- | --- |
| RSS (Resident Set Size) | Process pages currently resident | Shared pages are typically counted in full toward each process's RSS |
| Working Set | Set of resident pages per OS definition, common on Windows | May include private and shareable pages; semantics depend on the API |
| PSS (Proportional Set Size) | Distributes shared pages proportionally by the number of sharing processes | Useful when estimating a process's proportional resident contribution |
| USS (Unique Set Size) | Resident pages belonging solely to the process | Excludes shared portions; tool names and calculations may vary |
| VMS/VSZ | Size of virtual address space or mapped regions | Not actual physical RAM |

No single metric answers every question. RSS is suitable for observing a process's resident footprint as reported by the OS; PSS is useful when multiple processes share libraries/pages; USS helps estimate the private resident portion. On platforms without these exact metrics, use equivalents and state their definitions clearly.

## 12. Shared Pages and Avoiding Double Counting Memory

Two processes can map the same shared library or file-backed page. Each process's RSS may count those shared pages in its own total. Summing the RSS of all processes can double-count shared physical RAM.

PSS divides shared pages by the number of processes sharing that page, according to tool semantics. USS counts only private pages. These metrics answer different questions:

- RSS: how many resident pages does each process have mapped?
- PSS: what is the proportional resident share attributed to the process?
- USS: how much resident memory belongs exclusively to that process?

Copy-on-write can turn a previously shared page into a private page after a process writes to it. When that happens, RSS/PSS/USS can change even without the application allocating new objects.

## 13. File-Backed Memory and Page Cache

Memory-mapped files allow a process to access file contents via its address space. File pages may be brought into RAM by the OS when accessed. Some systems also count page cache into memory accounting at the host or cgroup level.

This can cause the resident footprint to grow when an application reads large files, even if the managed heap does not grow proportionally. Some pages can be reclaimed when the system needs RAM; that does not necessarily mean the application freed an object.

When analyzing memory, distinguish anonymous memory, file-backed mappings, shared memory, and page cache if the OS provides a breakdown. Do not treat every RSS increase as a heap leak.

## 14. Stacks, Threads, and Other Memory Mappings

Process memory does not consist only of the heap. It also includes:

- Each thread's stack.
- Thread-local storage.
- Shared libraries and executable mappings.
- JIT code and runtime metadata.
- Memory-mapped files.
- Shared memory.
- Guard pages and reserved address regions.
- Kernel-accounted resources depending on measurement method.

Increasing thread counts can increase virtual memory due to stack reservations, even if stacks are not fully used and resident footprint grows less. Conversely, deeply nested thread execution or large stack usage can increase resident memory.

Observe thread counts, stack sizes, mappings, and process memory together rather than looking only at the heap.

## 15. Allocators Can Retain Memory After Free

When a program frees a block, the allocator may keep that block in an arena, cache, or free list to serve future allocations. It does not necessarily return those pages to the OS immediately.

Consequently:

- Outstanding allocations may drop.
- Live heap may drop.
- RSS may remain high.
- Subsequent allocations can reuse blocks without requesting more memory.
- Some allocators only release pages when specific conditions are met or according to internal policies.

This is not automatically a leak. Distinguish memory still retained by the application from memory held by the allocator for reuse. However, excessive or unbounded retention can still put pressure on the process or container.

## 16. Fragmentation and Memory Overhead

**Internal fragmentation** occurs when an allocated block is larger than the data actually stored. **External fragmentation** occurs when free memory is split into non-contiguous chunks, making it difficult to satisfy a large allocation even if total free space is sufficient.

Beyond payload, each allocation may require metadata, alignment padding, size-class rounding, or guard regions. Therefore, total allocated bytes as seen by the application can be lower than the memory managed by the allocator.

Fragmentation can keep heap size or RSS high after workload drops. Inspect allocator statistics and block size distributions if available; looking only at object counts or live bytes is insufficient.

## 17. High Allocation with Stable Live Memory

A workload can create and discard many short-lived objects. In that case:

- Cumulative allocated bytes increase steadily.
- Allocation rate is high.
- Live heap after GC remains stable.
- GC frequency or allocator activity increases.
- CPU and memory bandwidth may be heavily consumed.

This is an allocation churn issue, not necessarily a memory leak. The investigation path is to find call paths creating short-lived objects, examine buffer reuse/batching, reduce copies, or use more compact representations. Benchmark before and after, because object pooling can increase retained memory and lock contention.

## 18. Live Memory Growing Over Time

If live memory grows across multiple equivalent workload cycles and does not return to a stable baseline, there may be retention or a leak.

Hypotheses:

- Unbounded caches or broken eviction.
- Collections holding unnecessary references.
- Listeners, callbacks, or subscriptions not unregistered.
- Queue backlogs holding payloads.
- Request contexts stored in global state.
- Unfreed native allocations.
- Handles or buffers retained across cancellation/error paths.
- Backlogged runtime finalizers/cleanup.

To confirm, compare heap snapshots at multiple points under equivalent workloads, inspecting object counts, retained sizes, dominator/retention paths, and native allocation trackers. A single snapshot is insufficient to prove a leak.

## 19. RSS Growing While Live Heap Stays Flat

This pattern usually suggests memory outside the live managed heap or backing/allocator mechanics:

- Growing native/off-heap allocations.
- Growing direct buffers or memory mappings.
- Allocator retaining free pages in arenas.
- File-backed pages or page cache being touched.
- Increasing stack/thread counts.
- Growing JIT code cache or runtime metadata.
- Copy-on-write converting shared pages to private.
- Committed/reserved heap changing per runtime policy.

Compare process maps, native allocator stats, thread counts, mapped files, runtime heap metrics, and OS memory breakdowns. Do not conclude a managed object leak from RSS alone.

## 20. Heap Growing Without Proportional RSS Growth

Heap used or committed can increase while RSS changes little if:

- The runtime reserves virtual addresses in advance.
- Pages have not been touched yet and are therefore not resident.
- Heap metrics count free/committed regions in ways not equivalent to residency.
- Pages were recently reclaimed or swapped.
- Metric sampling occurred at different timestamps.

This does not mean heap growth is harmless. It simply shows that heap metrics and resident metrics measure different layers. Check live data, committed/reserved sizes, page faults, and memory pressure to understand the actual impact.

## 21. Garbage Collection, Allocators, and Resident Footprint

GC can reclaim unreachable objects without immediately returning all heap segments to the OS. A runtime may keep heap committed for reuse, or release it only under specific conditions.

Similarly, a native allocator may hold arenas after free. Thus, a live heap graph can drop after GC while RSS drops only slightly or not at all.

Do not force periodic GCs merely to push RSS down if doing so increases pauses or CPU usage. Evaluate the full trade-off: allocation rate, live heap, GC time, committed heap, RSS, and throughput.

## 22. Container Memory and Cgroup Limits

In containers, memory limits may be enforced at the cgroup level or an equivalent mechanism. Container metrics may include components beyond a single process's RSS, such as anonymous memory, file cache, and certain kernel-accounted memory depending on version/configuration.

Therefore, the sum of process RSS inside a container may not equal the memory usage reported by the container runtime or cgroup. Shared pages may be counted multiple times in total RSS; page cache and kernel memory may be charged to the cgroup without appearing as process heap.

When investigating containers:

- Determine the memory limit and usage per cgroup.
- View the anonymous/file/kernel breakdown if provided by the platform.
- Check for OOM events and memory pressure.
- Identify which processes consume memory.
- Inspect sidecars, helpers, and child processes.
- Distinguish memory limits from requests/reservations.
- Document the cgroup version and metric source.

Do not raise limits based on a single RSS snapshot without identifying which component is consuming memory.

## 23. Peaks, High-Water Marks, and Trends

Memory can fluctuate sharply with workload. A snapshot at the current instant does not reveal past peaks.

Useful metrics:

- Current allocated/outstanding bytes.
- Current live heap.
- Current RSS/working set/PSS/USS.
- Peak RSS or high-water mark.
- Committed/reserved heap.
- Allocation rate.
- GC count/time and pause duration.
- Native allocation bytes.
- Thread count and stack footprint.
- Container/cgroup current, peak, and limit memory.

Record timestamps and windows for each metric. Peaks may reset on process restart or according to OS semantics. Comparing two processes requires knowing process age and workload phase.

## 24. Taking Snapshots and Measurement Tool Impact

Heap dumps, memory snapshots, and allocation tracing can consume memory, CPU, and time. Some runtimes must pause or synchronize threads to create a consistent snapshot; dump files can be nearly as large as the heap or larger depending on the format.

Before collecting:

- Choose a meaningful process and time.
- Check free disk space and memory headroom.
- Estimate pause/overhead for the tool.
- Use sampling or triggers where possible.
- Protect dumps because they may contain secrets and user data.
- Restrict access permissions and retention.
- Do not trigger simultaneous dumps across the entire fleet when the system is overloaded.

A snapshot is a point-in-time picture. To establish trends or leaks, multiple snapshots collected under equivalent conditions are usually required.

## 25. Tools and Data Sources by Memory Layer

| Question | Appropriate Data Source |
| --- | --- |
| Which allocation call paths create the most bytes? | Allocation profiler or runtime allocation events |
| Which objects remain live after GC? | Managed heap snapshot/profile |
| Which native allocations have not been freed? | Native allocator profiler, heap tracker |
| How many resident pages does the process have? | OS process memory metrics |
| How is shared memory distributed? | PSS/USS or equivalent tools |
| Which memory regions are mapped? | Process memory map |
| Is the container approaching its limit? | Cgroup/container memory metrics |
| Is there memory pressure or paging? | OS pressure, page fault, swap metrics |
| Are threads/stacks growing? | Thread inventory and process mappings |

On Linux, **/proc/PID/status**, **smaps**, or **smaps_rollup** can provide process memory details; the **pmap** tool displays mappings depending on system capabilities. On Windows, Process/Performance counters and system tools can report working set, private bytes, or commit. On macOS, tools like Activity Monitor and **vmmap** provide different views. Names, permissions, and semantics vary by OS version.

Always record the metric name and collection source. Do not relabel RSS as "heap" or treat private bytes as live objects.

## 26. Workflow for Investigating Memory Growth

1. Identify the process, container/instance, build, and runtime version.
2. Record the workload, concurrency, uptime, and measurement timestamp.
3. Collect allocation rate, outstanding bytes, and live heap if available.
4. Collect RSS/working set, PSS/USS, or equivalent OS metrics.
5. Record heap used/committed/reserved and native/off-heap usage.
6. Observe GC/allocator activity, thread count, stacks, and memory mappings.
7. Compare snapshots at multiple timestamps under equivalent workloads.
8. Inspect retention paths, caches, queues, callbacks, and resource lifecycles.
9. Check file-backed memory, page cache, and cgroup accounting.
10. Re-measure after changes and confirm both live memory and resident footprint.
11. Save build IDs, profiler settings, symbols, and metric definitions for re-analysis.

## 27. Security and Privacy When Collecting Memory Data

Heap dumps and process memory snapshots can contain:

- Passwords, tokens, and private keys.
- Request/response payloads.
- Personal data or tenant information.
- Queries, URLs, and credentials.
- Internal paths, topology, and configuration.
- Contents of files or messages being processed.

Restrict who can generate and read dumps, encrypt them in transit and at rest, store them in access-controlled locations, enforce short appropriate retention, and securely delete them per policy. Do not attach dumps to public tickets or shared systems.

Native profilers or tools reading process memory may require elevated privileges. Grant only necessary permissions and audit collection operations.

## 28. Pitfalls to Avoid

**"Increasing allocated bytes means a memory leak."** No. Cumulative allocations and allocation rates can rise even when objects are freed regularly.

**"Live heap equals RSS."** No. RSS also includes native memory, stacks, mapped files, shared pages, and other regions.

**"When objects become unreachable, RSS drops immediately."** No. GC, allocators, and the OS can retain memory regions for reuse.

**"Free means returning RAM to the OS."** No. Allocators may keep blocks or pages in arenas/caches.

**"A large virtual memory region means the process is using that much RAM."** No. Many regions may be non-resident or merely reserved.

**"Summing the RSS of processes equals actual RAM used."** Not necessarily. Shared pages can be double-counted; cgroups may also account for other memory types.

**"A pre-GC heap snapshot shows exact live objects."** No. Snapshot and GC semantics must be understood; unreclaimed objects may already be unreachable.

**"RSS growth is definitely caused by the managed heap."** No. Native allocations, mappings, stacks, page cache, or thread counts may be responsible.

**"Frequent GC always fixes memory growth."** No. If objects remain reachable or native memory grows, GC will not fix the root cause.

**"One snapshot proves a leak."** No. Trends across multiple timestamps and equivalent workloads are required.

**"Container memory equals the main process's RSS."** No. Sidecars, page cache, and cgroup accounting can cause numbers to differ.

## 29. Key Takeaways

Allocated memory, live memory, and resident memory describe three distinct layers of memory behavior:

1. **Allocated:** the volume of allocations that have occurred, the allocation rate, or currently outstanding allocations; the metric type must be stated clearly.
2. **Live:** objects/allocations still retained under the memory management model; in managed runtimes this typically considers reachability after GC, whereas native allocations rely on ownership/free accounting.
3. **Resident:** process address pages currently present in RAM per OS metrics; this can include heap, native memory, stacks, mappings, and shared pages.

When reading metrics, distinguish cumulative allocation from outstanding bytes, live heap from retained memory, reserved/committed from resident, RSS from PSS/USS, and process metrics from cgroup accounting. Combine profilers, heap snapshots, native allocator stats, and OS memory metrics to find root causes.

The goal is not simply to force a single memory number as low as possible. The goal is to understand which data is being retained, which memory regions occupy RAM, which allocations create pressure, and which component is responsible. These principles apply to program and software runtimes in general, independent of programming language.
