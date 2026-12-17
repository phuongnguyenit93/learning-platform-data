# Freeing Data Does Not Mean Resident Memory Drops Immediately

## 1. Why Does Memory Not Drop Immediately After Freeing Data?

A program has just finished processing a large dataset. It drops references to objects, calls a deallocation function, or completes a batch. However, the resident memory reported by the operating system (RSS or working set) remains nearly unchanged. This often leads operators to suspect a memory leak.

That diagnosis might be true, yet it cannot be concluded from RSS alone. Releasing data at the application layer, reclaiming memory regions in the allocator/runtime, and returning memory pages to the operating system are separate steps. A block may be marked unused yet remain inside an arena or heap segment so the next allocation can reuse it. A garbage-collected runtime may reclaim objects while retaining heap segments. The operating system may also keep pages resident until memory pressure or a reclaim mechanism triggers.

Therefore, **freeing data does not mean RSS must drop immediately**. Distinguish:

- Whether the data/objects are still used by the program.
- Whether the allocator/runtime can reuse that memory region yet.
- Whether the virtual address range has been decommitted/unmapped.
- Whether physical pages remain resident in the working set/RSS or have been reclaimed.
- Whether reported memory is private to the process, shared, or accounted to a container/cgroup.

This lesson belongs to the **Common Misconceptions** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. Here, runtime refers to the runtime of programs and software in general, not belonging to any single programming language. Examples apply to native processes, managed runtimes, interpreters, VMs, services, workers, and cross-platform applications.

After this lesson, learners will be able to:

- Distinguish logical release, allocator free, decommit/unmap, and OS page reclaim.
- Understand virtual address space, committed memory, resident memory, RSS, and working set.
- Explain why allocators retain memory regions for reuse.
- Distinguish GC reclaiming objects from the runtime returning heap segments to the OS.
- Identify fragmentation, caches, pools, and high-water marks.
- Understand the effects of memory mapping, shared pages, and file-backed pages.
- Distinguish memory leaks from memory retention or allocator caching.
- Read memory metrics according to their exact scope and semantics.
- Design pre/post-workload measurements to determine whether memory is genuinely retained.

## 2. Four Layers of a Deallocation Operation

When a program discards a memory region, examine at least four layers:

1. **Application/object lifetime:** the program no longer needs that data or object.
2. **Allocator/runtime ownership:** the allocator or runtime marks the block free/unreachable and reusable.
3. **Virtual memory management:** the allocator may retain mappings, partially decommit, or unmap the address range.
4. **Physical residency:** the OS manages resident physical pages, which it may keep, reclaim, page out, or trim from the working set.

~~~mermaid
flowchart TD
    A["Application no longer needs data"]
    B["Allocator / runtime reclaims block"]
    C["Block may be reused internally"]
    D["Allocator may decommit / unmap pages"]
    E["OS updates resident working set"]
    F["RSS / working set may decrease"]
    A --> B
    B --> C
    B --> D --> E --> F
    C -.-> G["RSS can remain unchanged"]
~~~

The reuse branch explains why RSS can stay flat even after the program frees many blocks. Subsequent allocations can reuse old memory without requesting new pages from the OS.

## 3. Logical Release Is Not Physical Release

**Logical release** means the program no longer considers the data in use. For instance, an object has no live references, a block is returned to the allocator, or a buffer is marked reusable.

**Physical release** in operations typically refers to memory pages no longer being resident in the working set/RSS or having been returned to the OS. That happens at a different layer and can occur later under separate policies.

A freed block may:

- Sit in an allocator free list.
- Be retained in a thread cache or arena.
- Belong to a heap segment that still holds live blocks.
- Still have an existing virtual address mapping.
- Still have resident physical pages.

These states do not contradict one another. Retaining memory in an allocator is often a performance strategy: reusing a block is faster than calling the OS to unmap and remap pages.

## 4. Distinguishing Virtual Memory, Committed Memory, and Resident Memory

OS tools report many different quantities:

| Metric | General meaning | Should not be misread as |
| --- | --- | --- |
| Virtual address space / VAS | Virtual address range where the process has mappings or reservations. | Amount of physical RAM in use. |
| Committed memory | Memory backed by OS/runtime commitments per platform semantics. | All pages currently resident. |
| RSS / resident set | Resident pages accounted to the process as reported by the OS. | Total live objects. |
| Working set | Set of pages currently resident in a Windows process working set. | Total reserved/committed memory. |
| Private bytes / private commit | Process-private committed memory per platform/tool definition. | RSS or live heap size. |
| Heap live bytes | Estimated live data/objects inside the runtime/allocator heap. | Total process memory or RSS. |

Naming and accounting differ across Linux, Windows, macOS, runtimes, and tools. When reading dashboards, verify where the metric comes from and its exact definition.

## 5. Why Can RSS Stay Unchanged?

Common reasons include:

- The allocator retains freed blocks for reuse.
- A heap segment still contains live blocks, so the entire segment cannot be returned.
- The runtime retains GC heap segments after collection.
- Free pages are interleaved with live pages, preventing the allocator from unmapping contiguous regions.
- Caches or object pools intentionally hold data.
- Thread caches/arenas have not returned blocks to the central allocator.
- Memory mappings or file-backed pages remain in the working set.
- The OS has no need to reclaim pages yet.
- The RSS metric has sampling delays, polling intervals, or specific semantics.

Steady RSS after a load burst does not prove a leak. Inspect trends across repeated workload cycles and compare live heap, allocator statistics, mappings, and memory pressure.

## 6. Allocators Retain Memory for Reuse

An allocator manages allocating and freeing memory blocks for a program. When a block is freed, the allocator typically does not need to return that page to the OS immediately. It may:

- Place the block on a size-classed free list or bin.
- Hold the block in a per-thread cache.
- Maintain an arena to reduce cross-thread contention.
- Coalesce adjacent free blocks when possible.
- Serve the block to the next allocation.
- Return pages/segments to the OS when thresholds are met or requested.

Retaining memory reduces syscalls, reduces map/unmap cost, and speeds up allocations. The trade-off is that RSS or committed memory can exceed the application's active live data.

## 7. Heap Segments and Arenas

Allocators typically manage memory in large regions (segments, arenas, slabs, page runs, or similar terms) and carve them into smaller blocks.

If a segment holds 1,000 blocks and only 1 block remains live, the allocator may be unable to return the whole segment to the OS. It must preserve the valid live block; the remaining free blocks can be reused.

Many allocators use multiple arenas or per-thread caches to scale under high thread counts. This cuts lock contention yet can scatter memory across places and delay immediate reclamation after bursts.

## 8. Fragmentation: Freed Yet Hard to Return Pages

**Fragmentation** occurs when free memory is split into pieces or positioned unfavorably to satisfy allocation or reclamation needs.

Two forms are commonly distinguished:

- **Internal fragmentation:** an allocated block is larger than needed, leaving unused padding inside the block unavailable to other allocations.
- **External fragmentation:** total free memory is sizable, yet fragmented into small gaps unable to form a suitable contiguous region.

For example, a heap segment has pages interleaving live and free blocks. Free blocks can be reused by the allocator, yet pages cannot be unmapped because they still hold live data.

~~~mermaid
flowchart TD
    A["Heap segment"]
    B["Live block"]
    C["Free block"]
    D["Live block"]
    E["Free block"]
    F["Segment still contains live data"]
    G["Whole pages cannot be returned yet"]
    A --> B
    A --> C
    A --> D
    A --> E
    B --> F
    D --> F
    F --> G
~~~

Fragmentation can keep RSS high even while allocator free bytes are also high. Heap free bytes and RSS answer two different questions.

## 9. Why Does an Allocator Not Return Memory After Every Free?

Returning memory to the OS carries overhead:

- Invoking virtual memory management APIs.
- Potentially modifying page tables/mappings.
- Future allocations may have to request pages again.
- Increasing system calls and lock contention.
- Potentially fragmenting the heap or hurting locality.
- Introducing latency jitter.

Allocators typically balance retaining memory for reuse against returning memory to lower footprint. Policies depend on block size, page layout, fragmentation level, thread count, idle time, and implementation.

Therefore, RSS dropping immediately after every free is not a universal contract of allocators.

## 10. Garbage Collection Reclaims Objects Yet the Heap Retains Memory

In managed runtimes, the garbage collector identifies objects no longer reachable under the runtime's reference/liveness model and reclaims the heap space those objects occupied.

After collection:

- Dead objects no longer count toward live heap.
- Freed gaps can hold new objects.
- The runtime may retain heap segments to avoid re-allocating from the OS.
- Some segments may be returned/decommitted when conditions are met.
- RSS may drop, stay flat, or change differently.

Thus, "GC ran" does not mean "RSS must drop." Distinguish live bytes, heap committed/reserved, heap capacity, and process resident memory.

## 11. GC Can Reclaim Logical Objects Without Returning Pages

GC often operates by regions or segments. A collection can turn many objects into garbage, yet segments still contain live objects or empty regions kept ready for upcoming allocations.

Some collectors prioritize throughput and keep expanded heaps to avoid re-expanding in the next cycle. Some collectors decommit or unmap empty regions when memory pressure rises or per policy. Exact behavior depends on the runtime, collector, configuration, and workload.

## 12. Finalizers, Resource Cleanup, and Object Lifetimes

When an application drops references to an object, external resources are not guaranteed to be released immediately. The runtime may run finalization or cleanup asynchronously.

Distinguish:

- Object becomes unreachable.
- Finalizer/cleanup callback has run.
- Native allocation or OS handle has been released.
- Allocator has reused the block.
- OS has reclaimed pages.

File handles, sockets, GPU buffers, memory mappings, or native allocations can have independent lifetimes. Do not rely on GC timing to release resources that require deterministic closing.

## 13. Live References Prevent Objects from Being Reclaimed

If an object remains reachable from a root, GC must consider it alive. Roots can include:

- Stack/local variables still considered live by the runtime.
- Static/global references.
- Caches or registries.
- Callbacks/subscriptions.
- Pending tasks/futures.
- Thread-local storage.
- Native handles/references held via interop.

An unbounded cache, un-removed event subscription, or closure capturing large objects can cause real memory growth. This is retention at the object layer, distinct from an allocator holding freed blocks.

## 14. Native Allocations Sit Outside the Managed Heap

A process using a managed runtime can also hold memory from:

- Native libraries.
- Direct/off-heap buffers.
- Memory-mapped files.
- GPU/accelerator resources.
- Thread stacks.
- JIT code caches.
- Runtime metadata and internal allocators.
- Shared libraries and shared memory.

A shrinking GC heap does not guarantee falling RSS if native allocations or other memory regions keep growing. Measure both managed heap and native/process memory.

## 15. Caches and Object Pools Intentionally Retain Memory

Caches retain data to avoid slow lookups; object pools retain objects/buffers for reuse and to avoid repeated allocations.

These mechanisms can keep memory steady at a high level after load subsides. This can be intentional behavior if backed by:

- Capacity limits.
- Eviction/expiration policies.
- Pool maximum sizes.
- Idle cleanup.
- Metrics on entry counts and retained bytes.

Without bounds or cleanup, caches/pools become sources of memory growth. "Held for reuse" is only a valid explanation when policies and metrics confirm it.

## 16. High-Water Mark and Memory Plateau

A **high-water mark** is the peak memory usage reached during a period. After a heavy workload finishes, the allocator/runtime may retain requested capacity for future bursts.

Across repeated workloads:

- The first run spikes memory sharply.
- After data is freed, RSS drops partially or stays steady.
- Subsequent similar runs do not increase RSS significantly.
- Live heap returns near baseline.

This may be a memory plateau from allocator/cache/runtime capacity retention, not necessarily a leak.

Conversely, if each workload cycle steadily raises live bytes or retained memory without stabilizing, investigate retention/leaks.

## 17. Distinguishing Leaks, Retention, Fragmentation, and Caching

| Phenomenon | Primary indicator | What to inspect |
| --- | --- | --- |
| **Memory leak** | Unneeded memory remains retained/unreclaimable; upward trend across repeated workloads. | Retaining references, native allocations, ownership/lifetimes. |
| **Memory retention** | Objects stay reachable via caches, registries, callbacks, or roots. | Reference paths, cache policies, subscription/task lifetimes. |
| **Allocator caching** | Blocks are freed yet retained by the allocator for reuse; live bytes drop while RSS may hold. | Allocator stats, free bytes, arenas/thread caches. |
| **Fragmentation** | Plenty of free bytes yet pages/segments cannot be returned or large blocks fail to allocate. | Heap layout, size classes, page occupancy. |
| **High-water mark** | RSS climbs to a level then plateaus on repeated workloads. | Live heap and RSS across equivalent cycles. |
| **Cache growth** | Entries/retained bytes grow with traffic or key diversity. | Entry counts, eviction, TTL, and size limits. |

These phenomena can occur together. A genuine memory leak can be masked by allocator caching; an intentional cache retains memory yet is not a leak if bounded.

## 18. Virtual Address Space Is Not RAM

A process can reserve a large virtual address range without using it or backing it with physical pages. Address space gives a process convenient layout; it does not mean every byte consumes RAM.

Similarly, a mapping can have virtual addresses whose pages materialize only on access (demand paging). Thus:

- Large VAS does not mean large RSS.
- Large RSS does not reveal total live heap bytes.
- Large commit does not mean all pages are resident.
- Unmapping a region can shrink VAS/commit and free resident pages, depending on OS/API semantics.

## 19. OS Page Reclaim and Working Sets

The operating system manages resident pages and can adjust a process's working set. Under memory pressure, the OS can:

- Evict clean file-backed pages from RAM since they can be re-read from disk.
- Page out or swap certain anonymous pages per policy.
- Reclaim shared or cached pages where appropriate.
- Shrink the working set without altering all virtual mappings of the process.

Therefore, RSS/working set can drop even if the application calls no extra frees. Conversely, RSS may not drop right after freeing because the OS sees no need to reclaim or the allocator retains mappings.

## 20. File-Backed Pages, Page Cache, and Shared Memory

Memory-mapping files or shared libraries can cause part of RSS to be charged to the process when pages are touched. Those pages may be shared with other processes or backed by files.

Keep in mind:

- RSS may include shared pages according to OS-specific accounting.
- Summing RSS across multiple processes can double-count shared pages.
- PSS (proportional set size) apportions a fraction of shared pages to each process on tools supporting it.
- Clean file-backed pages can be reclaimed and re-read from disk.
- Shared memory may remain resident because another process still uses it.

Do not sum RSS across all processes and treat that as unique physical RAM consumed; shared memory can be counted multiple times.

## 21. Linux: RSS, PSS, VSS, and cgroup Memory

On Linux, tools may report:

- **VmSize/VSS:** address space size reported per procfs/tool conventions.
- **VmRSS/RSS:** resident pages attributed to the process.
- **PSS:** proportionally divided shared pages across mappings/processes.
- **Private clean/dirty:** private pages broken down by clean/dirty status in certain reports.
- **cgroup memory.current:** memory charged to the cgroup per kernel/configuration, potentially including anonymous memory, page cache, and certain kernel memory.

`/proc/<pid>/status`, `smaps`/`smaps_rollup`, `pmap`, and cgroup files offer different perspectives. Do not treat a single field as "the true total memory" for every purpose.

## 22. Windows: Working Set, Private Bytes, and Commit

On Windows, tools commonly display:

- **Working Set:** pages currently resident in the process's working set.
- **Private Working Set:** the unshared portion of the working set as calculated by the tool.
- **Private Bytes:** process-private committed memory per common performance counters.
- **Virtual Size:** reported virtual address range.
- **Commit Size:** associated commit charge per system semantics.

Working set can shrink when the OS trims the process working set while Private Bytes stay constant. This does not mean the allocator returned virtual memory; pages may simply have left the working set and be paged back in upon access.

Column names in Task Manager, Process Explorer, Performance Monitor, and APIs can vary. Check metric definitions instead of equating similarly named numbers.

## 23. macOS and Memory Metrics

macOS exposes multiple views such as resident size, physical footprint, compressed memory, virtual size, and memory pressure. These metrics are not interchangeable.

Memory compression can keep page contents in RAM in compressed form, altering the relationship between logical data and physical footprint. System-wide memory pressure reflects overall state better than looking at a single process RSS value.

When comparing across OSes, use metrics with closely matching semantics and document tools/versions.

## 24. Decommit, Unmap, and Release-to-OS

Allocators/runtimes can use distinct operations:

- **Free block:** return a block to the allocator for reuse.
- **Decommit:** keep/reserve virtual addresses while dropping backing/commit for a region per OS semantics.
- **Unmap/release:** remove mappings or return virtual address ranges.
- **Advise/reclaim hint:** inform the OS that certain pages can be discarded/reclaimed or need not stay resident.

These operations are distinct, and not every allocator executes them after every free. An allocator may return pages only when a segment becomes sufficiently empty, exceeds a cache threshold, or receives memory pressure.

## 25. API Examples Across Platforms

API names and semantics differ:

- On POSIX, `free()` returns blocks to the allocator; `munmap()` removes mappings; `madvise()` issues page hints or requests depending on advice type and OS.
- On Windows, `HeapFree()` returns blocks to the heap manager; `VirtualFree()` with suitable flags can decommit or release virtual memory regions.
- Managed runtimes may offer GC/heap policy APIs, yet do not always provide an API guaranteeing instantaneous RSS drops.

Do not call low-level APIs to force RSS down without understanding heap ownership, mappings, and latency impacts. Trimming can slow subsequent allocations or cause fragmentation/commit churn.

## 26. Example: Linux Allocator Retaining Memory

A native allocator acquires pages from the OS, splits them into blocks, and holds freed blocks in arenas or thread caches. When the program calls `free()`, blocks become available for subsequent allocations.

Some allocators have trimming or page-return mechanisms when regions are empty enough; for example, glibc provides mechanisms like `malloc_trim()` in certain situations. This is an implementation detail, not a universal contract of `free()`, and does not guarantee RSS drops byte-for-byte with freed memory.

Other allocators use different arena, span, slab, or decay strategies. Behavior depends on allocator version, allocation size patterns, thread count, and workload.

## 27. Memory Pressure and Memory-Return Behavior

An allocator/runtime may retain memory when the system has ample headroom for fast reuse. When receiving memory-pressure signals or hitting internal thresholds, it may:

- Shrink caches or pools.
- Return certain pages/segments.
- Decommit or unmap empty regions.
- Run GC/compaction per policy.
- Lower target heap size.

Not all runtimes react identically. Some have automatic policies; some require configuration; some return only partial memory; some cannot compact regions due to pinning or native pointers.

## 28. Container Memory Accounting

Inside a container, reported memory may be more than one process's heap. Cgroup/container accounting can count:

- Process anonymous memory.
- Associated file cache/page cache.
- Shared memory.
- Portions of kernel memory or socket buffers depending on kernel/configuration.
- Memory across all processes in the cgroup.

Consequently, the main process's RSS can drop while container memory stays high due to page cache or child processes. Conversely, cgroup memory does not necessarily equal the sum of process RSS values.

When a container hits its limit, inspect `memory.current`, `memory.stat`, process RSS/PSS, page cache, and OOM events per kernel/cgroup version.

## 29. When a Process Exits, How Is Memory Handled?

When a process terminates normally or is killed, the OS reclaims the address space and resources bound to that process according to system mechanisms. This does not mean all data is written to disk or all shared resources vanish:

- Written files must be flushed per appropriate semantics.
- Shared memory may remain in use by another process.
- File mappings held by other processes still persist.
- External resources may need separate protocol cleanup.
- Data in remote services is not deleted merely because the client process exited.

For child processes, daemons, or service workers, check each process's lifecycle rather than watching only the parent.

## 30. Measuring Memory Across Multiple Layers

A useful measurement should capture at least several of these layers:

| Layer | Example metrics | Question |
| --- | --- | --- |
| Application | Record/object counts, cache entries, buffer capacity | What data does the application still hold? |
| Managed heap | Live bytes, heap size, GC count/pause | Which objects remain reachable? |
| Native allocator | Allocated/free bytes, arenas, fragmentation | Are freed blocks held by the allocator? |
| Process/OS | RSS, PSS, working set, private bytes, commit | How much has the process mapped/committed/made resident? |
| Container/host | cgroup memory, page cache, memory pressure | How is the workload consuming system resources? |

Not every runtime/OS exposes all metrics. Record the source and semantics of each indicator.

## 31. Verification Workflow After a Workload Ends

To determine whether memory is genuinely reclaimed:

1. Measure baseline while the process is idle.
2. Run a workload of defined size and duration.
3. Record live heap, allocator stats, and process/OS memory.
4. End the workload and wait for cleanup/GC per defined policy.
5. Re-measure repeatedly at consistent intervals.
6. Repeat an equivalent workload to see whether RSS keeps climbing or plateaus.
7. Compare live bytes, retained objects, allocator free bytes, and RSS.
8. Inspect caches/pools, threads, mappings, and native allocations.

~~~mermaid
flowchart TD
    A["Measure idle baseline"]
    B["Run representative workload"]
    C["Measure peak memory"]
    D["Release workload data / cleanup"]
    E["Wait for defined GC / allocator settling"]
    F["Measure live heap + allocator + RSS"]
    G{"Memory grows on repeated cycles?"}
    H["Plateau: inspect caches / allocator retention"]
    I["Growth: inspect retained objects / native leaks"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"No, stabilizes"| H
    G -->|"Yes, keeps rising"| I
~~~

Do not force GC or allocator trimming upfront if the goal is to observe natural production behavior. You can run a supplemental measurement with explicit collection/trim to separate causes, while clearly noting it as a distinct experimental condition.

## 32. Distinguishing Memory Leaks from High-Water Marks

Indicators pointing toward high-water mark / allocator reuse:

- Live heap drops after the workload.
- The allocator reports high free/reusable bytes.
- RSS stays high yet stabilizes across identical cycles.
- Subsequent workloads reuse memory without significantly increasing RSS.
- Caches/pools have explicit capacity bounds.

Indicators pointing toward leaks/retention:

- Live objects or retained bytes rise across every equivalent cycle.
- Reference paths lead to unreleased caches/registries/tasks.
- Native allocated bytes grow without matching frees.
- RSS or private commit keeps climbing without plateauing.
- After workload stops and cleanup finishes, memory fails to return toward baseline over the long-term trend.

No single threshold suffices to conclude. Combine heap profiles, allocation/free tracking, allocator stats, and OS metrics.

## 33. Heap Snapshots and Allocation Profiles

Heap snapshots answer which objects remain alive and why they stay reachable. Allocation profiles reveal where allocations produce excessive memory or objects.

For native allocators, use tools capable of tracking allocation/free sites or allocator statistics. For managed runtimes, use the corresponding heap profiler or runtime diagnostics.

A single snapshot does not show how long objects have existed or whether they grow over time. Compare snapshots at equivalent checkpoints and inspect retaining paths.

## 34. Object Pooling and Buffer Reuse

Object pools or buffer pools retain objects after requests finish for reuse. This reduces allocation churn while increasing retained memory.

A safe pool needs:

- Maximum item count/bytes.
- Per-item size caps.
- Idle expiration or trimming policies.
- Clearing sensitive data before reuse when required.
- Metrics on in-use, available, and evicted items.
- Handling when the pool is exhausted.

An unbounded pool can grow forever to match peak concurrency or the largest request ever seen.

## 35. Caches and Eviction

Caches keep reusable data. Without eviction or size limits, memory can grow with the number of distinct keys.

Common policies:

- LRU/LFU or frequency-based policies.
- TTL/expiration.
- Maximum entry count.
- Maximum byte size.
- Per-tenant quotas.
- Admission policies to avoid caching rarely used data.

When investigating memory, measure cache size/bytes and eviction rates. High RSS from a cache can be intentional design, yet hit ratios and memory budgets must still be evaluated.

## 36. Thread Stacks, Code Cache, and Runtime Metadata

Not all process memory is application heap. Other regions include:

- Per-thread stacks.
- JIT code caches and executable pages.
- Runtime metadata, type tables, and symbol structures.
- Native library heaps.
- Thread-local buffers.
- Direct I/O/network buffers.
- Memory mappings and shared memory.

Increasing thread count increases stack reservation/commit. JIT may retain code caches after methods cool down. A runtime may keep metadata to avoid reloading/recompiling. Inspect memory maps and runtime-specific counters when live heap bytes do not explain RSS.

## 37. Should Explicit GC or Trim Be Used?

Invoking explicit GC or allocator trimming can help in specific situations, yet should not be treated as the default fix for high RSS.

Trade-offs can include:

- Pauses or CPU spikes.
- Slower allocations in subsequent workloads.
- More system calls and page faults.
- Fragmentation or altered locality.
- Releasing only eligible regions.
- No effect on native leaks or other memory mappings.

Before using it, define whether the target is reducing live objects, allocator-retained bytes, commit, or RSS. Each target involves different mechanisms.

## 38. Example: Batch Worker After Processing a Large File

A worker reads a 2 GB file, parses it into many objects, finishes processing, and drops the object list:

1. The application no longer references the list.
2. GC reclaims unreachable objects.
3. The heap has ample free space, yet the runtime retains segments for reuse.
4. RSS remains near the peak.
5. The next batch reuses those heap segments and RSS barely grows.

If live heap returns to baseline and RSS plateaus across similar batches, this may be a high-water mark. If retained objects grow each batch because a cache holds results or callbacks hold references, inspect retaining paths.

## 39. Example: Native Service Calls Free Yet RSS Does Not Drop

A native service allocates many buffers and then calls `free()`:

- Blocks return to the allocator.
- The allocator holds blocks in arenas or caches.
- Segments still contain other live blocks.
- Pages are ineligible for decommit/unmap.
- RSS stays high, yet future allocations can reuse those blocks.

To investigate, compare allocator allocated/free stats, heap mappings, and RSS. Do not conclude `free()` failed solely because RSS stayed flat.

## 40. Example: Managed Heap Shrinks Yet Container Memory Stays High

A containerized service runs GC and live heap drops noticeably. However, cgroup `memory.current` remains high.

Possible causes:

- Native buffers still exist.
- File/page cache is charged to the cgroup.
- Sidecars or auxiliary processes in the same cgroup use memory.
- Thread stacks or JIT code caches remain resident.
- The allocator retains native heap segments.

Check process RSS/PSS, runtime heap metrics, and cgroup `memory.stat`; never infer solely from GC heap metrics.

## 41. Diagnosing by Symptom

| Symptom | Investigation direction |
| --- | --- |
| Live heap drops, RSS stays flat | Allocator caching, GC segment retention, fragmentation, mappings. |
| Live heap climbs steadily | Retaining references, cache growth, task/callback lifetimes. |
| Managed heap stable, RSS climbs | Native allocations, thread stacks, JIT code, mappings, page cache. |
| Allocator free bytes high, RSS high | Arena/segment retention or fragmentation. |
| RSS drops under OS memory pressure | Working set trim/page reclaim; not necessarily extra allocator frees. |
| Container memory high, process RSS low | Page cache, shared memory, child/sidecar, or cgroup accounting. |
| High peak then plateau | High-water mark, pool/cache capacity, or allocator retention. |
| RSS keeps climbing after every batch | Inspect retained objects, native allocations, caches, and fragmentation. |

## 42. Common Misconceptions

**"Calling free() must drop RSS immediately."** False. Blocks can be retained by the allocator for reuse.

**"Once GC finishes, the OS gets all memory back."** False. GC reclaims objects per the runtime model; heap segments may still be retained.

**"RSS equals the amount of live objects."** False. RSS reflects resident pages, including many mapping types, not only live heap.

**"Large virtual size means large RAM usage."** False. Address space can be reserved/mapped without being resident.

**"Free memory in the allocator means memory returned to the OS."** False. Free blocks can remain inside arenas/segments.

**"RSS not dropping means a memory leak."** False. It could be allocator caching, fragmentation, a high-water mark, or un-reclaimed OS pages.

**"RSS dropping means the application freed objects."** False. The OS can trim the working set or page out pages even while objects remain logically live.

**"Managed heap is all of a process's memory."** False. Native heaps, stacks, mappings, code caches, and runtime metadata sit outside the managed heap.

**"Container memory equals the main process's RSS."** False. Cgroups can count multiple processes plus certain page/kernel memory.

**"Forcing GC/trim always solves memory pressure."** False. It can raise pauses, CPU, and allocation latency; nor does it fix leaks or other mappings.

**"Caches holding memory are always leaks."** False. Caches can intentionally retain memory if governed by capacity/eviction policies within budget.

## 43. Self-Check Scenarios

**Scenario A — RSS does not drop.** An application drops references to many objects, GC reclaims them, yet RSS stays unchanged. How can this be explained? **The runtime may retain heap segments for reuse; inspect live heap and committed/resident metrics separately.**

**Scenario B — Allocator free.** Native code calls `free()` on a 100 MB block, yet RSS barely changes. Could `free()` have worked? **Yes.** The block may have returned to the allocator while pages/segments remain retained.

**Scenario C — Repeated workload.** The first batch spikes RSS sharply; subsequent batches do not raise RSS further, and live heap returns to baseline. What does this suggest? **High-water mark or allocator/runtime reuse; no leak evidence from RSS alone.**

**Scenario D — Live heap grows.** After every identical batch, live bytes climb continuously. What should be inspected? **Retaining paths, caches, registries, tasks/callbacks, and object lifetimes.**

**Scenario E — Native memory.** Managed heap is stable, yet RSS grows. Which regions should be checked? **Native allocations, direct buffers, thread stacks, JIT code, memory mappings, and shared memory.**

**Scenario F — Fragmentation.** The allocator reports high free bytes yet still requests new pages. Why? **Free blocks may be scattered; pages holding live blocks cannot be returned as whole regions.**

**Scenario G — Working set trim.** Windows working set drops while Private Bytes stay nearly unchanged. What may have happened? **The OS trimmed resident pages; committed private memory remains allocated and can page back in.**

**Scenario H — Container.** Process RSS drops while cgroup memory stays high. What should be inspected? **Page cache, shared memory, other processes, kernel accounting, and `memory.stat`.**

**Scenario I — Cache.** RSS plateaus high and a cache has a 4 GB limit. Is that acceptable? **Possibly**, if cache policy is clear, hit ratio is beneficial, and total memory fits within budget; still monitor eviction and pressure.

**Scenario J — Explicit GC.** Invoking GC reduces live heap, yet RSS does not change. Did GC fail? **No.** GC may have reclaimed objects; the runtime simply has not returned segments to the OS.

**Scenario K — File mapping.** The process drops objects, yet RSS still holds file-backed pages. Why? **Mappings/page cache have their own lifecycle and reclaim policies; object lifetimes do not dictate all mappings.**

**Scenario L — Concluding a leak.** A single RSS snapshot shows 8 GB. Is that enough to conclude a memory leak? **No.** Baseline, trend across workloads, live/retained heap, allocator stats, and OS metrics are needed.

## 44. Takeaways

Releasing data at the application layer, returning blocks to the allocator, decommitting/unmapping virtual memory, and OS reclaiming resident pages are separate operations. Allocators can keep freed blocks in arenas/caches for reuse; managed runtimes can reclaim objects while retaining heap segments; fragmentation can block returning pages; caches and pools can intentionally hold data. Therefore, RSS/working set need not drop immediately after `free()`, cleanup, or garbage collection.

To distinguish leaks from high-water marks, measure across layers: live/retained heap, allocator allocated/free bytes, virtual/committed memory, RSS/PSS/working set, and container accounting. Repeat equivalent workloads to observe whether memory plateaus or keeps growing; inspect reference paths, native allocations, caches, thread stacks, JIT code, and memory mappings. Always interpret metrics by OS/runtime semantics. Conclude a leak only with evidence that unneeded memory continues to be held or grows over time—not merely because one RSS number remains high.
