# Distinguishing Logical Deallocation, Internal Reuse, and Returning Memory to the OS

When a program stops using an object, we often say its memory has been freed. Yet in a real runtime, "freed" may only mean the object is no longer alive according to application logic, or the block was returned to the allocator for reuse. Virtual address regions and RAM pages managed by the allocator may still be retained to serve subsequent allocations.

Therefore, three milestones must be distinguished:

1. **Logical deallocation:** the program determines data/an object is no longer needed or no longer permitted to be used.
2. **Internal reuse:** the allocator takes back the block and can assign it to another request.
3. **Returning memory to the OS:** the allocator or runtime releases/shrinks mappings or backing resources so the OS can reclaim the corresponding resources.

These milestones can occur close together or far apart. Understanding them clearly explains why an application has freed many objects yet RSS has not fallen, why allocators retain memory for speed, and when memory can genuinely be used by another process.

This lesson belongs to the **Memory Lifecycle** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to program and software runtimes in general, not tied to any specific programming language. Examples apply to manual allocators, garbage-collected runtimes, pools, arenas, and multi-tier memory management systems.

## 1. Three Layers of the Memory Lifecycle

A memory region typically passes through multiple management layers. At the application layer, the program creates and uses data. At the allocator layer, a block is allocated to a request and later returned to internal management structures. At the OS layer, virtual address ranges and backing pages are allocated, mapped, reclaimed, or returned according to system policy.

| Layer | Key Question | State When "Freed" |
| --- | --- | --- |
| Application logic | Is the object still used? | No valid references remain or lifecycle ended |
| Allocator/runtime | Does the block still belong to an active request? | Block becomes free in pool/arena/cache |
| OS/hardware | Are mappings and backing pages still retained? | May stay resident, retained, reclaimed, or unmapped/decommitted |

An object may already be dead at the logic layer while not yet reclaimed at the allocator layer. A block may already be free inside the allocator while the page holding that block stays within the process heap. Even when a page is no longer resident, its virtual address range may remain reserved for reuse.

## 2. Logical Deallocation: Data Is No Longer Needed for Work

**Logical deallocation** is the milestone when the program establishes that an object or data region no longer belongs to active work. How this milestone is reached depends on the memory management model:

- With explicit management, the owning component calls a release operation or ends the resource's lifecycle.
- With reference counting, the reference count can hit 0 and the object becomes eligible for reclamation.
- With tracing garbage collectors, the object becomes unreachable from roots and can be collected during an appropriate cycle.
- With scope-based arenas/pools, an entire group of data can end its lifecycle together when the work scope exits.
- With shared memory, one process may stop using a region while the region is destroyed only when no owners or participants still need it.

Key point to note: **no longer needed in business logic does not always mean memory was immediately returned**. The runtime may defer reclamation to reduce overhead, wait for safe points, batch objects, or keep data in caches.

### 2.1. Object Lifecycle and Block Lifecycle Are Different

An object can be created inside a larger block. When the object ends its lifecycle, the allocator may:

- Mark the block containing it as free.
- Keep the block on a free list for reuse.
- Keep the entire page/arena intact because other live objects reside in the same region.
- Return a separate region to the OS if it is large enough and independently managed.

Conversely, a memory region may stay retained even after the business object finishes because a cache or pool still owns that block. This can be intentional optimization behavior, not necessarily a memory leak.

## 3. Internal Reuse: Free Blocks Still Belong to Allocator-Managed Regions

When an application returns a block to the allocator, the allocator usually records that block as reusable. This operation does not necessarily lower the amount of memory the OS has allocated to the process.

Allocators can retain blocks in:

- **Free lists:** lists of free blocks available for reassignment.
- **Thread caches:** per-thread caches for small blocks to reduce synchronization contention.
- **Size-class caches:** blocks grouped by size for fast lookup.
- **Arenas or pools:** large regions holding many blocks; the allocator keeps the region to serve future requests.
- **Central free structures:** shared structures receiving blocks from caches or arenas.

When a matching new request arrives, the allocator can draw a block from these structures without requesting additional memory from the OS.

```mermaid
flowchart TD
    A["Application requests block"] --> B["Allocator supplies block from pool/arena"]
    B --> C["Application uses data"]
    C --> D["End of lifecycle / free"]
    D --> E["Block returned to allocator"]
    E --> F{"Reusable internally?"}
    F -->|Yes| G["Free list / cache / pool"]
    G --> H{"New matching request?"}
    H -->|Yes| I["Reassign block"]
    I --> C
    H -->|Not yet| G
    F -->|No or shrink needed| J["Allocator considers region reclamation"]
    J --> K["Decommit / unmap / return region to OS"]
```

### 3.1. Why Do Allocators Retain Memory?

Retaining memory received from the OS brings advantages:

- Next allocation can reuse an existing block, avoiding system calls or new mapping operations.
- Per-thread caches reduce locks and contention among multiple workers.
- Arenas preserve structures tailored to object size classes or lifecycles.
- Allocators can pack many small requests into one large region, lowering management overhead.
- Reserve capacity lets applications handle load bursts without repeatedly requesting and returning regions.

In return, the memory the OS observes on the process may stay high after the application frees many objects. Part of that capacity is **free yet held by the allocator for reuse**.

### 3.2. Free Does Not Mean the Block Is Instantly Usable Everywhere

A block freed in a thread cache may not yet be ready for another arena or another thread. The allocator may need to transfer blocks back to a central structure, coalesce adjacent blocks, or synchronize before reassigning.

Similarly, a pool may supply blocks only for a single object type or size class. Free space inside that pool is not necessarily usable for arbitrary other requests.

## 4. Returning Memory to the OS: Unmap, Decommit, and Page Reclaim

For the OS to reuse resources, the allocator/runtime may need to return or change the state of regions it acquired. Common mechanisms include:

- **Unmap/release mapping:** removes mappings and frees virtual address ranges managed by the allocator per platform APIs.
- **Decommit/discard backing:** keeps or frees part of an address space while releasing committed backing or page contents per system rules.
- **Page reclaim:** OS reclaims resident pages; mappings may remain while physical frames are taken back.
- **Shrink heap/arena:** allocator shrinks trailing regions or returns unneeded extents.
- **Return dedicated allocation:** large independently managed allocations can be returned relatively independently of small blocks.

Naming and semantics vary across operating systems. Unmap usually removes mappings from the address space; decommit can keep a reservation while dropping backing; page reclaim can make pages non-resident while mappings still exist. Never treat these three terms as if they always mean the exact same operation.

### 4.1. Returning Physical Pages While Keeping Virtual Addresses

An allocator may retain a virtual address range for later reuse while the OS reclaims backing pages or removes them from resident state. When the application touches that region again, the runtime/OS may need to allocate or fault pages back in.

Hence, this situation can occur:

- Virtual size stays nearly constant.
- RSS drops because some pages are no longer resident.
- The virtual address range remains reserved for allocator reuse.

### 4.2. Dropping Mappings Completely

If the allocator returns a dedicated mapping completely to the OS, the corresponding virtual address range can become invalid in the process. Future allocations may need to establish new mappings.

Large regions allocated individually via mapping mechanisms are typically easier to return independently than small blocks sitting in an arena alongside many live blocks. Specifics depend on the allocator and platform.

## 5. Why Might Free Blocks Fail to Return Pages to the OS?

Operating systems generally manage backing at page granularity, whereas allocators manage smaller blocks. A single page can contain multiple blocks:

```text
One 4 KiB page (illustrative example):
+----------+----------+----------+----------+
| Block A  | Block B  | Block C  | Block D  |
| in use   | free     | in use   | free     |
+----------+----------+----------+----------+

Blocks B and D are free, yet the page still contains live A and C.
The allocator cannot return the whole page while A and C must remain.
```

This is a common reason an allocator retains memory even after many blocks have been freed.

A page can usually be safely returned or discarded only when no live data remains to be preserved on that page, or when the allocator can relocate live data elsewhere. If free blocks are scattered across many pages, reclamation is harder than when live blocks are clustered together.

### 5.1. Relationship to Fragmentation

External fragmentation can scatter free space into tiny gaps while active blocks keep many pages partially occupied. The allocator can reuse those free blocks, yet struggles to return full pages to the OS.

Coalescing merges adjacent free blocks within the same region. Compaction or relocation packs live objects together to produce completely empty pages, though this can be done only when the runtime can safely update references.

## 6. State Progression from Allocation to OS Return

A conceptual lifecycle:

```mermaid
stateDiagram-v2
    [*] --> AvailableToAllocator: Region managed by allocator
    AvailableToAllocator --> Allocated: Assign block to application
    Allocated --> LogicallyDead: Object reaches end of lifecycle
    LogicallyDead --> FreeInAllocator: Runtime/allocator reclaims block
    FreeInAllocator --> AvailableToAllocator: Retained for reuse
    FreeInAllocator --> ReclaimCandidate: Selected for shrinking
    ReclaimCandidate --> AvailableToAllocator: Discard backing only, keep reservation
    ReclaimCandidate --> ReleasedToOS: Unmap/release region
    ReleasedToOS --> [*]
```

This is a simplified model. In garbage-collected systems, objects may stay unreachable before being collected. With page-based allocators, multiple blocks must be freed before a page becomes a reclaim candidate. With shared memory, a region may be destroyed only when no participating processes remain.

### 6.1. Three Milestones Can Be Far Apart in Time

Suppose a request creates 10 MB of temporary data:

1. Request completes, data is no longer needed: logical deallocation.
2. Runtime/allocator marks blocks free: ready for internal reuse.
3. Allocator retains the 10 MB arena anticipating new requests.
4. After an idle period, the allocator merges and returns some pages or mappings to the OS.

If step 4 does not happen, that does not by itself prove a leak. Check whether the allocator intentionally keeps caches/arenas or whether live blocks pin the region.

## 7. Memory Management Models and Reclamation Timing

| Model | When Is Data Considered Dead? | When Is Block/Region Reused? | When Can the OS Reclaim Resources? |
| --- | --- | --- | --- |
| Explicit allocate/free | When owner calls free/release per contract | When allocator receives block and inserts into free structure | When allocator returns matching region/page/mapping |
| Reference counting | When reference count hits 0 (absent mutual cycles) | After destructor/cleanup and allocator reclaims block | When region holding objects can shrink or return |
| Tracing garbage collection | When object is unreachable and collector processes it | After collector sweeps and runtime turns region into free space | When collector/allocator can return pages or heap segments |
| Arena/region allocation | When whole region or scope ends lifecycle | Whole region can be reset and reused | When region is released/decommitted with no mappings needing retention |
| Object pool | When object returns slot to pool | Slot is assigned to same type/group object | When pool shrinks or destroys empty slabs/regions |
| Shared memory | When ownership protocol and all participants allow destruction | Region can be reused when shared state resets | When mapping/segment detaches from all parties and backing object is destroyed |

There is no universal rule that garbage collectors always return RAM to the OS or that explicit `free` always drops RSS immediately. Both may return blocks to the allocator first, and then the allocator decides when to shrink.

## 8. Garbage Collection: Unreachable Does Not Equal RAM Returned

In a runtime with a tracing garbage collector, when an object becomes unreachable from roots, it becomes a candidate for collection. Yet the moment of detection and collection can differ from when the object lost logical utility.

After the collector runs:

- Regions containing objects can become free space inside the runtime's heap.
- The runtime can reuse those regions for new objects.
- The heap may keep its size unchanged to reduce repeated grow/shrink overhead.
- Completely empty segments or pages may be returned to the OS.

Thus, after a GC pass, live object counts can plummet without RSS dropping proportionally. This can be normal behavior when the heap retains free space for reuse.

### 8.1. Finalization and Cleanup

Some runtimes provide finalizers or callbacks when objects are collected. Never rely on finalizers as deterministic resource-release timing, because collection schedules do not necessarily run immediately. OS resources such as file handles, sockets, or locks generally need explicit close/cleanup mechanisms or scope management.

### 8.2. Heap Growth and Heap Shrink

Runtimes can expand the heap when more space is needed for objects. After collection, the runtime may:

- Retain the expanded heap to serve future allocations.
- Return completely empty segments.
- Decommit part of the pages while keeping reservations.
- Shrink the heap based on thresholds or intervals.

This policy trades memory footprint against expand/shrink overhead. Shrinking too aggressively can cause thrashing and slow subsequent allocations.

## 9. When Can an Allocator Return Memory to the OS?

Conditions that usually make returning memory feasible:

- A region or mapping is independently managed, containing no other live blocks.
- A contiguous span of pages has completely no data needing retention.
- Free blocks have been coalesced into a sufficiently large extent.
- Thread caches or arenas have flushed blocks back to shrinkable structures.
- Allocator policy permits releasing at that size and time.
- The OS supports matching decommit, discard, unmap, or shrink operations.

Some allocators return large regions immediately upon `free`; some hold them for reuse; some return only past thresholds or under memory pressure. You cannot infer the policy solely from the application-level free function name.

### 9.1. Large Allocations vs. Small Allocations

Large allocations are sometimes managed with dedicated mappings. When freed, the allocator can unmap them directly without affecting small blocks.

Small allocations are usually packed into arenas or slabs. One freed small block only opens one empty slot; the containing page or arena may still hold other objects.

This explains why the same `free` API can noticeably lower RSS for large buffers yet leave RSS virtually unchanged for many small blocks.

## 10. Measurement: Distinguishing Live, Free, and Resident Memory

To understand memory state, measure at the right layer:

| Metric | What It Shows | What Cannot Be Concluded Directly |
| --- | --- | --- |
| Live bytes / live objects | Live data/objects per runtime or application | Physical RAM occupied |
| Requested bytes | Total size requested by application | Actual blocks/metadata held by allocator |
| Allocator allocated/committed bytes | Volume managed or allocated by allocator per tool definition | All capacity is resident |
| Allocator free bytes | Free blocks available for internal reuse | Returned to OS |
| Heap/arena reserved | Virtual range or allocator-managed space reserved | All pages backed by physical RAM |
| RSS | Resident pages charged to process | Pure private memory; may include shared pages |
| PSS | Proportional share of shared resident pages, if supported | Total space allocator can reuse |
| Swap usage | Page contents kept in swap per tool | Free blocks inside allocator |
| Virtual size | Virtual address space used/reserved per tool | Actual physical RAM used |

### 10.1. Example After Freeing a Group of Objects

Suppose before freeing, a process has:

- 500 MB live object data.
- 650 MB blocks/segments held by the allocator.
- 600 MB RSS.

After a batch ends:

- Live object data drops to 200 MB.
- The allocator marks 300 MB of blocks free for reuse.
- The allocator keeps the 650 MB of segments because pages still hold live objects and it expects the next batch.
- RSS may remain roughly 600 MB.

This is not necessarily a leak. The gap can be allocator free space, metadata, caches, and retained resident pages. If the allocator later shrinks regions, RSS or virtual size can fall depending on the operation and measurement tool.

## 11. Why Does RSS Not Drop Immediately After Free or GC?

Common reasons include:

1. **Allocator keeps blocks for reuse:** blocks are free yet sit inside arenas or free lists.
2. **Pages still hold live objects:** a few active blocks prevent an entire page from being returned.
3. **Thread caches not flushed:** free blocks sit in local caches rather than central structures.
4. **Deferred coalescing:** allocator delays merging blocks to lower free-path latency.
5. **Heap policy:** runtime shrinks heap only past thresholds or during maintenance cycles.
6. **Mappings retained:** virtual address ranges remain reserved even when backing is decommitted or pages are non-resident.
7. **Shared pages:** pages remain mapped by other processes or charged to RSS per tool conventions.
8. **Intentional caching:** application or runtime caches data to accelerate future work.

Conversely, a drop in RSS does not prove the application freed live objects in the same proportion. The OS may have reclaimed or swapped out pages while logical state must still be preserved.

## 12. Memory Leaks, Cache Retention, and Allocator Retention

Three easily confused situations:

| Phenomenon | Nature | Signs to Look For |
| --- | --- | --- |
| **Memory leak** | Unneeded data stays retained due to lost references/unreclaimed memory or faulty ownership logic | Live objects or allocated bytes climb over time with no matching release path |
| **Cache retention** | Data intentionally retained to accelerate work or avoid recomputation | Has bounds/eviction policies; shrinks when cache trims or load shifts |
| **Allocator retention** | Blocks are free yet allocator keeps regions for reuse | Live bytes drop, allocator free bytes rise, RSS may not drop yet |

A system can exhibit all three simultaneously. For example, an application has an unbounded cache (cache retention driving growth), one code path forgets to free buffers (memory leak), and the allocator holds idle arenas (allocator retention).

To tell them apart, combine heap profiles/object graphs, allocator metrics, RSS/PSS, and trends over time. High RSS alone cannot establish a memory leak.

## 13. End-to-End Example: Batch Order-Processing Service

Suppose a service receives a batch of 50,000 orders. Each order allocates temporary objects to parse, validate, and sum totals. Once the batch completes, temporary objects are no longer needed.

### 13.1. What Happens Across the Three Layers

1. **Logic:** the batch finishes; temporary objects are no longer referenced by active work.
2. **Runtime/allocator:** GC or free operations reclaim blocks; blocks return to pools/arenas and are marked free.
3. **Operating system:** the allocator inspects empty pages/segments; if feasible, it decommits or unmaps part of the region so the OS reclaims resources.

If batch objects are interspersed with caches or long-lived objects on the same pages, the allocator may be unable to return those pages. If the service uses a dedicated request arena and destroys the entire arena when the batch finishes, bulk reclamation can be much easier.

### 13.2. Illustrative Metrics

| Point in Time | Live Objects | Allocator Free Space | RSS |
| --- | ---: | ---: | ---: |
| Before batch | 200 MB | 50 MB | 350 MB |
| During batch | 500 MB | 20 MB | 650 MB |
| After logical free & block reclamation | 200 MB | 320 MB | 650 MB |
| After allocator trim/release | 200 MB | 80 MB | 410 MB |

Hypothetical numbers for illustration. On the "after logical free" row, live objects fall yet RSS stays unchanged because the allocator keeps pages for reuse. After trim/release, part of the region can be returned and RSS drops.

### 13.3. When Should You Worry?

- Live objects climb continuously even after load returns to normal: investigate memory leaks or unbounded caches.
- Live objects fall, allocator free bytes rise, and RSS stays steady: likely retention for reuse; verify bounds and trim policies.
- Live objects stay flat while RSS grows over time: examine fragmentation, arenas/thread caches, mappings, and caches.
- RSS drops while swap/page faults spike: the system may be reclaiming or swapping pages rather than workload actually reducing live data.

## 14. How to Reduce Unnecessarily Retained Memory

Measures to consider:

- Set bounds and eviction policies for caches.
- Use arenas/regions for short-lived data ending together.
- Group objects with similar lifetimes so one long-lived object does not pin an entire page.
- Reduce buffer copies and queue sizes.
- Flush thread caches or trim allocators at suitable moments, if supported by the runtime.
- Return large standalone mappings promptly when no longer needed if recreation cost is acceptable.
- Use pools capable of shrinking or destroying empty slabs.
- Set heap/allocator limits and test behavior near thresholds.
- Monitor live bytes, allocator free bytes, and RSS together.

Do not call trim after every single free. Constant shrinking and expanding increases system calls, page faults, fragmentation, and allocation latency. Aim for a balance between retained memory and reallocation cost.

## 15. Diagnosing Issues at the Right Layer

| Symptom | Layer to Inspect | Inspection Direction |
| --- | --- | --- |
| Objects ended lifecycle yet live bytes do not drop | Logic/runtime/GC | Retaining references, roots, cycles, finalizers, or GC cycles |
| Live bytes drop yet allocator usage does not | Allocator | Free lists, arenas, pools, size classes, thread caches |
| Allocator free bytes rise yet RSS does not drop | Allocator and OS | Pages pinned by live objects, arena retention, deferred coalescing, page release policy |
| RSS drops while virtual size remains unchanged | Mapping/OS | Decommit or reclaimed backing while reservations persist |
| Many free blocks yet large allocations still fail | Allocator/fragmentation | Largest free block, coalescing, arena boundaries, compaction |
| RSS grows with worker count | Thread caches/arenas | Does each worker have a private cache or arena? Are there limits and reclamation? |
| Memory cycles up and down periodically | Cache/GC/allocator | Correlate with batches, GC, trim, and workload |
| App hits OOM despite freeing many blocks | Allocator/OS/quota | Are blocks returned to OS? How are commit, RSS, limits, and fragmentation? |

### Diagnostic Workflow

1. Identify which objects ended lifecycle per application logic.
2. Measure live objects/live bytes or heap profiles to see if the runtime reclaimed them.
3. Measure allocator allocated/free/reserved bytes to confirm blocks returned to the allocator.
4. Check free lists, arenas, pools, thread caches, and block coalescing ability.
5. Measure RSS/PSS, virtual size, page residency, and mappings to see what the OS reclaimed.
6. Check process/container limits, commit limits, and swap if applicable.
7. Compare before/after a load or trim cycle to distinguish intentional retention from uncontrolled growth.

Measuring across multiple layers pinpoints exactly where the lifecycle stopped: object not dead, block not freed, allocator retaining region, or OS not yet reclaiming pages.

## 16. Common Misconceptions

**"Freeing an object means RSS must drop immediately."** Incorrect. The block may just return to the allocator; pages may still hold other live data or be retained for reuse.

**"Once GC finishes, the heap returns everything to the OS."** Incorrect. Collectors may create internal free space and hold the heap for subsequent allocations.

**"Allocator retaining memory means a memory leak."** Not necessarily. This may be intentional cache/arena retention. Check live bytes, limits, and trends.

**"Free blocks can be used for any request."** Not always true. Blocks may belong to specific size classes, pools, arenas, or scoped thread caches.

**"RSS dropping means objects were logically freed."** Incorrect. The OS may reclaim or swap out pages while logical state still needs preservation.

**"Unmap, decommit, and page reclaim are the exact same operation."** Incorrect. They may respectively drop mappings, drop backing while retaining reservations, or reclaim resident pages while mappings persist.

**"Trimming the allocator as often as possible is always better."** Incorrect. Trimming carries overhead and can slow subsequent allocations; balance against memory limits.

## 17. Self-Check

**Question 1.** An object is no longer used by the application yet has not been collected by GC. Has it been returned to the allocator?

**Answer:** Not necessarily. It may only be unreachable; the collector must run and process the object before its storage becomes free space.

**Question 2.** The application calls `free` and the allocator inserts the block onto a free list. Must RSS decrease?

**Answer:** No. The allocator may retain pages/arenas for reuse; the OS does not have to reclaim resources yet.

**Question 3.** A 4 KiB page contains two in-use blocks and two freed blocks. Can the entire page be returned to the OS?

**Answer:** Usually not, if the two in-use blocks still need data on that page. Live data must be relocated or finish before returning the whole page.

**Question 4.** Virtual size stays constant while RSS drops after a decommit operation. How can this be explained?

**Answer:** The virtual address range may remain reserved while backing/resident pages were discarded or reclaimed.

**Question 5.** Live bytes drop sharply, allocator free bytes climb, and RSS stays flat. Could this be a leak?

**Answer:** Insufficient evidence. This may be allocator retention for reuse. Observe trends, trim policies, and page-return capability.

**Question 6.** Why can a large standalone mapping be returned to the OS more easily than a small block inside an arena?

**Answer:** A standalone mapping can be unmapped independently; small blocks usually share pages/arenas with other blocks so the whole region cannot be returned while live data remains.

**Key Takeaway:** **Logical deallocation** ends usage demand for an object; **internal reuse** returns blocks to the allocator's free lists, caches, or pools; **returning memory to the OS** actually allows the system to reclaim mappings, backing, or pages. These three milestones are not necessarily simultaneous. To analyze memory accurately, observe live data, allocator free/reserved space, RSS/PSS, and mapping state across every layer of software runtimes in general.
