# Free Lists, Size Classes, and Memory Reuse

## 1. How Does an Allocator Manage Memory Regions?

When software needs to store data generated at runtime, it requests a memory region of an appropriate size. When the data is no longer needed, that region can be returned to serve later requests. A memory allocator must track regions currently in use, regions still free, sizes, alignment, and how to find a suitable region for each request.

If the system had to request a brand-new region from the operating system or hardware every time memory was needed, overhead could be high and hard to control. Therefore, allocators typically retain previously allocated regions that were subsequently freed for **reuse**. Free regions can be organized into lists, size-based groups, pools, or other management structures.

This lesson belongs to the **Memory Allocation** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages** module. Runtime here refers to the runtime of programs and software in general, not belonging to any single programming language. Allocators may reside in runtime libraries, operating systems, application components, firmware, or specialized memory-management layers.

After this lesson, learners will be able to:

- Explain free lists and how an allocator tracks unused memory.
- Describe splitting and coalescing of free blocks.
- Compare first-fit, best-fit, next-fit, and size-class organization.
- Understand size classes, slabs, pools, and buddy allocators.
- Distinguish reusing memory regions from requesting additional memory from the operating system.
- Analyze internal fragmentation, external fragmentation, and management overhead.
- Identify risks when reusing memory, including stale references, use-after-free, and stale data.

## 2. In-Use Memory vs. Free Memory

An allocator typically manages one or more larger memory regions and divides them into smaller blocks to satisfy requests. Each block is either currently allocated to an object or free.

~~~text
A hypothetical managed region:

+----------+----------+----------+----------+----------+
| In use   |   Free   | In use   |   Free   |   Free   |
| 32 bytes | 16 bytes | 64 bytes | 32 bytes | 16 bytes |
+----------+----------+----------+----------+----------+

The allocator needs to know:
- Which blocks are currently allocated.
- Which blocks can be reused.
- The size and boundaries of each block.
- How to find a suitable block for the next request.
~~~

Free regions may be adjacent or scattered. A 40-byte request may fail even when total free space exceeds 40 bytes, if no single contiguous block is large enough and the allocator cannot merge suitable blocks.

### 2.1. Allocator Metadata

An allocator needs metadata to manage blocks. This information can include:

- Block size and in-use/free status.
- Links to the previous or next block in a free list.
- Size class or bin to which the block belongs.
- Alignment and owning region info.
- Verification, protection, or statistics state.

Metadata may be stored directly inside the managed region, in a header preceding the payload, in a footer, in a separate table, or via a combination of methods. Not every allocator puts a fixed header before every object.

When metadata lives inside a freed block, the allocator can repurpose the old payload space to store free-list links. That saves auxiliary memory, but also means the object's old contents are not preserved and may be overwritten as soon as the block becomes free.

## 3. What Is a Free List?

A **free list** is a structure recording currently free memory blocks so the allocator can locate and reallocate them upon new requests. A simple free list can be a linked list where each element represents one free block.

~~~mermaid
flowchart LR
    H["Head"] --> A["Free block A<br/>64 bytes"]
    A --> B["Free block B<br/>128 bytes"]
    B --> C["Free block C<br/>32 bytes"]
    C --> N["NULL / end of list"]
~~~

Each block may carry size info and a link to the next block. When the allocator needs to grant a region, it traverses the list to find a block meeting the request. When a region is freed, the allocator puts that block back into the free-space management structure.

### 3.1. Single Free List vs. Segregated Free Lists

A single free list can hold blocks of varying sizes. This approach is easy to understand, but finding a suitable block may require scanning many elements.

Another allocator may maintain multiple lists, each dedicated to a size range. Small requests can then search among small blocks while large requests go to another group. This is the idea behind **segregated free lists**.

| Organization | Characteristics | Trade-offs |
| --- | --- | --- |
| Single free list | One list containing free blocks of varied sizes. | Simple, but searching can be costly as the list grows long. |
| Size-segregated free lists | Multiple lists for different sizes or size ranges. | Faster lookup in many cases, but requires managing multiple groups. |
| Tree/bitmap structures | Uses index structures to locate suitable blocks or groups. | Can cut lookup cost, at the expense of more complex metadata and algorithms. |

A free list is just one way to organize free space. Allocators can combine free lists with bitmaps, balanced trees, size tables, or custom structures.

## 4. Finding a Suitable Block: First-Fit, Best-Fit, and Next-Fit

Given an allocation request of size R, the allocator must select a free block capable of meeting the request after accounting for alignment and metadata.

### 4.1. First-Fit

**First-fit** scans the list from the beginning and selects the first free block that is large enough. If the block exceeds the requirement, the allocator can split off the remainder as a new free block.

The advantage is stopping early once a suitable block is found. The drawback is that blocks near the head of the list may be repeatedly split, creating many small fragments under certain workload patterns.

### 4.2. Best-Fit

**Best-fit** searches for the smallest block that is still large enough for the request. The idea is to minimize leftover space after allocation.

The advantage is leaving smaller remainders inside the chosen block for certain requests. The drawback is needing more searching without suitable indexing; tiny remainders can also create fragments hard to use for future requests.

### 4.3. Next-Fit

**Next-fit** resembles first-fit but starts searching from the position after the previous allocation rather than always from the list head. Upon reaching the end, it can wrap around to the beginning.

The goal is spreading search positions out and avoiding concentrating operations at the head of the list. Actual effectiveness depends on allocation/free patterns.

### 4.4. Comparison Example

Suppose a free list in order contains blocks of 40, 100, 60, and 120 bytes. A request asks for 55 bytes:

| Strategy | Chosen Block | Remainder Before Metadata |
| --- | ---: | ---: |
| First-fit | 100 bytes | 45 bytes |
| Best-fit | 60 bytes | 5 bytes |
| Next-fit | Depends on search starting position | Depends on the first large-enough block after that position |

In the example, first-fit skips the 40-byte block and picks 100 bytes. Best-fit must identify the smallest sufficient block, so it picks 60 bytes. Next-fit cannot be determined without knowing the current search cursor.

No strategy is always optimal. Results depend on request size distributions, lifetime ordering, search cost, splitting/coalescing rules, and how the allocator manages groups.

## 5. Splitting a Free Block

If a free block is larger than requested, the allocator can divide it into an allocated block and a remaining portion that stays free.

Example: a 128-byte free block, 48-byte payload request, with metadata/alignment needing 64 bytes total. The allocator can split:

~~~text
Before:
+------------------------------------------------+
|               128-byte free block              |
+------------------------------------------------+

After:
+------------------------+-----------------------+
| 64-byte allocated blk  | 64-byte free block    |
+------------------------+-----------------------+
~~~

The remainder can become an independent block only if it is large enough to hold metadata and meet minimum alignment. If the remainder is too small, the allocator may keep it inside the allocated block, increasing internal fragmentation.

Splitting requires updating metadata and free lists consistently. Updating sizes or boundaries incorrectly can cause later allocations/frees to overwrite neighbors or corrupt management structures.

## 6. Coalescing Adjacent Free Blocks

When a block is freed, if the block immediately before or after it is also free, the allocator can merge them into a larger block. This process is called **coalescing**.

~~~mermaid
flowchart TD
    A["Two or more adjacent free blocks"]
    B["Check status of neighboring blocks"]
    C["Remove old blocks from free list"]
    D["Merge boundaries and update size"]
    E["Insert larger block into appropriate free list"]
    A --> B --> C --> D --> E
~~~

Example:

~~~text
Before coalescing:
+------------+------------+------------+
| Free 32 B  | Free 48 B  | In use     |
+------------+------------+------------+

After coalescing:
+------------------------+------------+
|       Free 80 B        | In use     |
+------------------------+------------+
~~~

Coalescing creates larger contiguous regions, improving the ability to serve large requests. However, the allocator must know the boundaries and states of adjacent blocks. Boundary tags, bitmaps, or other metadata can be used to find neighbors.

Not every allocator coalesces immediately upon free. Some keep blocks in caches or bins for quick reuse; coalescing may occur when moving blocks to another management tier or when handling memory pressure.

## 7. Boundary Tags and Locating Neighboring Blocks

A common heap-allocator organization stores metadata at the beginning and/or end of a block. **Boundary tags** enable the allocator to determine block size and adjacent block status without scanning the entire region.

~~~text
+----------+--------------------+----------+
| Header   | Payload / memory   | Footer   |
| size,    |                    | size,    |
| flags    |                    | flags    |
+----------+--------------------+----------+
~~~

A footer is not required in every allocator. Some designs use headers only, bitmaps, or external metadata outside payload regions. The common idea is needing a way to identify block boundaries for splitting, coalescing, and consistency checks.

Metadata can also become a target of memory bugs. Buffer overflows can corrupt headers or free-list links; the corruption may only surface during the next allocation, or damage the structure further. Consequently, allocators may add canaries, consistency checks, pointer encoding/mangling, or guard regions depending on the environment.

## 8. Size Classes

Rather than finding an arbitrarily sized block for every request, an allocator can group requests into **size classes**. Each class represents a fixed size or size range. Requests are rounded up to the matching class and served from the corresponding list or pool.

Illustrative example:

| Requested Size | Selected Size Class |
| ---: | ---: |
| 9 bytes | 16 bytes |
| 17 bytes | 24 bytes |
| 25 bytes | 32 bytes |
| 49 bytes | 64 bytes |
| 90 bytes | 96 bytes |

The values above illustrate a hypothetical classification; real allocators may use uniform spacing, powers of two, denser classes at small sizes, or other policies.

### 8.1. Why Do Size Classes Speed Up Allocation?

Once a request maps to a size class, the allocator can take a block directly from that class's free list. It does not need to compare against every free block of arbitrary sizes. If a class has available blocks, allocation can run in near-constant time under favorable conditions.

Freed blocks can also return to the exact same class to be reused for similar requests. This is especially useful when an application repeatedly creates and destroys many objects of similar sizes.

### 8.2. Trade-Off: Internal Fragmentation

Rounding sizes up means the allocated block can exceed the requested payload. The leftover space inside an allocated block is **internal fragmentation**.

For example, a 49-byte request placed in a 64-byte size class:

\[
64 - 49 = 15\ \text{bytes}
\]

The remaining 15 bytes reside inside the allocated block yet are not part of the needed payload. In exchange, the allocator manages and reuses uniform blocks faster.

Coarser size classes can yield larger maximum waste per class. Finer size classes increase the number of classes and management metadata. Designs must balance speed, leftover memory, and complexity.

## 9. Segregated Free Lists and Bins

**Segregated free lists** maintain multiple free lists, one per size class or size range. Some allocators call these groups **bins**.

~~~mermaid
flowchart TD
    R["Allocation request"]
    M["Compute needed size<br/>including alignment/metadata"]
    S{"Choose size class / bin"}
    B1["Small bin<br/>16-32 bytes"]
    B2["Medium bin<br/>40-128 bytes"]
    B3["Large bin<br/>over 128 bytes"]
    F["Take free block or request more memory"]
    R --> M --> S
    S --> B1
    S --> B2
    S --> B3
    B1 --> F
    B2 --> F
    B3 --> F
~~~

Small bins typically serve small, high-frequency objects; large requests may use a general free list or a different search structure. The allocator may hold multiple regions (arenas/pages/spans) for a size class and hand out slots within those regions.

Advantages:

- Fast block lookup within the matching bin.
- Easy reuse of same-sized objects.
- Reduces searching and splitting per request.
- Can improve locality if same-class objects are placed near each other.

Trade-offs:

- Leftover space from size rounding.
- One bin may run out of blocks while another bin still holds plenty of memory.
- Requires balancing or acquiring additional regions from the system.
- Managing multiple bins and transitioning blocks across states adds complexity.

## 10. Slab Allocators and Object Pools

A **slab allocator** typically acquires a large region (a page or group of pages) and divides it into fixed-size slots to store objects of the same type or size class. When an object is freed, its slot returns to the slab's free-slot list.

~~~text
A slab dedicated to objects of the same class:

+------+------+------+------+------+------+
| slot | slot | slot | slot | slot | slot |
+------+------+------+------+------+------+
| used | free | used | free | used | free |
+------+------+------+------+------+------+
~~~

An **object pool** also pre-holds a set of objects or slots for reuse, typically fitting when an application repeatedly creates and destroys structurally similar objects. A pool can be an application, runtime, or OS mechanism; not every pool is a slab allocator.

Advantages:

- Fast allocation/deallocation for fixed-size objects.
- Reduces frequent calls to the general allocator.
- Can reduce fragmentation when slots are uniform.
- Allows bounding object counts for resource control.

Disadvantages:

- Free slots cannot easily be used for different object types.
- If the pool holds too many slots, memory stays retained even when load drops.
- Requires accurate slot-state and lifetime management.
- A reused object must be properly re-initialized before use.

### 10.1. When a Pool Runs Out

If a pool is bounded and all slots are in use, the system must have a policy:

- Wait for a slot to be returned.
- Reject the new request.
- Grow the pool if the design allows.
- Fall back to the general allocator for extra space.
- Apply backpressure or shed load.

One should not automatically grow a pool without limit. Pool bounds exist to control memory, and are useful only if the system has explicit behavior when slots run out.

## 11. Buddy Allocator

A **buddy allocator** divides a memory region into blocks whose sizes follow powers of two or fixed tiers. When a request arrives, the allocator selects the smallest sufficient block; if the block is much larger, it splits into two buddy blocks until reaching a suitable size.

Example with a 128-unit region:

~~~text
128
 |
 +-- 64 + 64
       |
       +-- 32 + 32
              |
              +-- 16 + 16
~~~

When a block is freed, if its matching buddy is also free and the two can merge by rule, they coalesce into a larger block. This structure makes finding and merging blocks systematic, often useful in system-level memory management.

The main trade-off is rounding up to tier sizes. A 33-unit request may receive a 64-unit block in a basic buddy system, causing internal fragmentation. Variants use multiple tiers or combine with size classes to cut waste.

## 12. How Does Memory Reuse Happen?

When an object is no longer used and its region is returned to the allocator, that region can be handed out to a later request. Physically, old bytes may still remain; freeing does not automatically erase data.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant M as Allocator
    participant F as Free list / pool
    A->>M: Request memory region
    M->>F: Find suitable block
    F-->>M: Return free slot/block
    M-->>A: Grant memory region
    A->>A: Use data
    A->>M: Free region
    M->>F: Return block to free group
    F-->>M: Block ready for reuse
~~~

Reuse avoids requesting extra memory from the OS or hardware. However, a freed region may be reused only once the allocator confirms the object's lifetime has ended and no valid references remain under the management model.

### 12.1. Old Data May Remain in the Region

After freeing, old bytes may linger until overwritten. A later request can receive that exact region and see old data if it fails to initialize before reading. Therefore:

- Do not read uninitialized contents merely because a region was allocated.
- Components handling sensitive data must clear/overwrite it per policy before reuse or returning memory to untrusted parties.
- Do not assume all allocators automatically zero memory.
- Distinguish allocated-but-uninitialized regions from regions initialized to default values.

Some APIs or OS mechanisms guarantee zeroed regions; that guarantee depends on the API and memory source. Do not generalize it to all allocation operations.

## 13. Reuse and Object Lifetimes

The allocator manages memory at the block level; the application or runtime manages the meaning and lifetime of objects inside those blocks. Both layers must coordinate.

For instance, a worker creates a request object, finishes processing, and returns the region to a pool. If another component still holds a pointer to the old object, once the slot is given to a new object, the stale reference can accidentally read or overwrite the new object's data.

Common errors:

| Error | Description |
| --- | --- |
| **Use-after-free** | Continuing to access a region after it was freed. |
| **Double free** | Freeing the same region multiple times when the allocator requires a single release. |
| **Stale reference** | An old reference kept after the region was reused or relocated. |
| **Memory leak** | A region no longer needed is never returned. |
| **Wrong-size free** | Returning a region with a size or metadata mismatch against the allocator contract. |
| **Data exposure** | Old sensitive data remains and is read by a new consumer. |

Some allocators implement double-free detection, canary checks, quarantine, or delayed reuse to aid bug detection. These measures increase safety in certain cases but can raise memory and CPU overhead.

## 14. Fragmentation: Free Memory That Cannot Be Used Efficiently

Two types of fragmentation are commonly distinguished:

- **Internal fragmentation:** capacity inside an allocated block that is not part of the requested payload, typically from size-class rounding, alignment, or metadata.
- **External fragmentation:** free space split into scattered gaps; total free capacity may suffice, yet no single contiguous block is large enough for the request.

External fragmentation example:

~~~text
Total region:
+----------+----------+----------+----------+----------+
| In use   | Free 16  | In use   | Free 16  | In use   |
+----------+----------+----------+----------+----------+

Total free = 32 bytes
New request = 24 contiguous bytes

No single block is large enough unless coalesced.
~~~

If two free blocks sit side by side and the allocator can coalesce them, they can become a 32-byte block. If separated by an in-use block, they cannot merge directly.

### 14.1. Why Can Size Classes Still Fragment?

Size classes cut lookup cost and support fast reuse, yet each class may hold its own pages/arenas. One class may have many free slots while another lacks slots; free memory in one class does not automatically transfer immediately to another. This is a trade-off between speed, locality, and flexible utilization of all memory.

### 14.2. Ways to Reduce Fragmentation

- Choose size classes suited to actual size distributions.
- Coalesce adjacent free blocks when appropriate.
- Use pools for objects with similar sizes and lifetimes.
- Avoid allocation/free patterns that interleave long-lived and short-lived blocks.
- Use arenas/regions for data freed together.
- Use chunked structures if a single large contiguous region is not strictly required.
- Monitor the ratio of payload bytes to allocator-held capacity.

No technique eliminates all forms of fragmentation. Choose based on workload and system limits.

## 15. Multi-Threaded Allocators and Local Caches

When many threads allocate/free concurrently, locking a single global free list for every operation can create a bottleneck. Some allocators use **thread-local caches**, per-thread arenas, or partitioned structures to reduce contention.

### 15.1. Thread-Local Cache

Each thread can hold a set of free blocks for commonly used size classes. When the thread needs a small block, it takes from its local cache; when freeing, the block may return to that thread's cache. This reduces how often global structures must be locked.

In return, memory can remain scattered across multiple threads' caches. Another thread may need blocks while the first thread's cache still holds plenty of free blocks. Allocators need policies for transferring blocks, capping caches, or periodic reclamation.

### 15.2. Remote Free

An object may be allocated by thread A yet freed by thread B. This is a **remote free**. The allocator must identify which arena/cache the region belongs to and route the block back to the proper manager.

Some designs send blocks to the owning thread's queue, some use shared structures, or other mechanisms. If transfers are not synchronized properly, blocks can be lost, double-allocated, or corrupt the free list.

### 15.3. Balancing Speed and Retained Memory

| Organization | Benefit | Cost / Trade-off |
| --- | --- | --- |
| Single global free list | Easy to share free blocks across threads. | Can suffer lock contention under high load. |
| Per-thread cache | Fast small allocations, reduces lock contention. | Keeps memory dispersed and needs balancing mechanisms. |
| Per-thread/per-CPU arena | Reduces contention within dedicated regions. | Can fragment across arenas. |
| Remote-free queue | Routes blocks back to owner without directly locking its cache on every op. | Requires queue handling, synchronization, and collection timing. |

## 16. Memory Requests Between Allocator and Operating System

An allocator can retain large regions acquired from the OS or platform and subdivide them for the application. When an object is freed, the allocator typically just marks the block free and keeps it in the heap/pool for reuse.

Therefore, distinguish:

- **Free in the allocator:** the block is no longer used by the application and can be reallocated within the allocator's scope.
- **Return region to the OS:** the allocator reclaims a large region and asks the OS to unmap/reclaim resources per platform mechanism.
- **RSS / working set:** physical or resident memory the process uses as measured by the OS.
- **Virtual address space:** address space mapped or reserved for the process; not identical to RAM in use.

An application freeing many objects may see free space inside the allocator rise while process RSS does not drop immediately. The allocator may retain pages for future requests, or a region cannot be returned to the OS because live objects still reside in the same page/arena.

Some allocators can return empty pages when conditions are met, trim the heap, or unmap large regions. Behavior and timing depend on the OS, allocator, region size, and configuration.

## 17. Memory Allocation in Embedded Environments

Embedded devices typically have limited RAM and predictable response-time requirements. Consequently, many systems prefer **fixed-size pools**, slabs, or bounded allocators instead of allowing an unbounded heap.

| Management Approach | Suitable Cases | Key Considerations |
| --- | --- | --- |
| Fixed-size pool | Many objects of identical size, maximum count known in advance. | Requires an explicit policy when the pool exhausts. |
| Slab/size class | Many recurring object types grouped by size. | Leftover waste and per-class retained memory. |
| Buddy allocator | Managing tiered block sizes requiring systematic split/merge. | Internal fragmentation from tier rounding. |
| General heap | Data with varied sizes requiring flexibility. | Allocation latency and fragmentation can be unpredictable. |
| Static allocation | Region counts and sizes known before runtime. | Low flexibility, but memory analysis is straightforward. |

In real-time systems, not only average speed matters, but also **worst-case time**. An allocator may be fast on average yet occasionally scan a long list, merge many blocks, or request a new region, making allocation latency unpredictable.

Some embedded designs avoid dynamic allocation on real-time paths; they pre-allocate before entering the operational phase or use pools with bounded operation times. Decisions depend on device requirements and allocator capabilities.

## 18. Diagnosing Allocation and Reuse Issues

When an application slows down, runs out of memory, or hits data corruption after region reuse, observe:

| Metric / Signal | What It Can Reveal |
| --- | --- |
| Allocation/free counts | Frequency of allocator calls and object lifetimes. |
| Request size distribution | Which size classes are heavily used and which cause high waste. |
| Payload / reserved bytes ratio | Internal fragmentation or capacity retained by the allocator. |
| Free block count and sizes | External fragmentation and ability to satisfy large requests. |
| Split/coalesce counts | Block-structure activity and management overhead. |
| Allocator cache hit/miss | Reuse rate from thread-local caches or pools. |
| Lock wait and allocation time | Cross-thread contention and allocator latency. |
| RSS, virtual size, and heap committed | Distinguishing allocator-held memory from OS-granted/mapped memory. |
| Use-after-free / double-free errors | Ownership and object-lifetime issues. |

### Common Symptoms

- **Small allocations are slow:** long free lists, lock contention, ineffective allocator caches, or excessive metadata checks.
- **Memory grows despite frees:** allocator retaining regions for reuse, local caches, fragmentation, or live references remaining.
- **Large request fails despite enough total free bytes:** external fragmentation or contiguous region limits.
- **One size class retains too much memory:** poor size-class fit or free slots not being reclaimed/reassigned.
- **Old data appears in new objects:** region reused without required initialization/clearing.
- **Crash after free:** potentially use-after-free, double free, or allocator metadata corrupted earlier.

## 19. End-to-End Example: Allocator Handling Small Requests

Suppose an application frequently creates records with payloads around 20 to 28 bytes. The allocator has size classes of 16, 24, 32, and 48 bytes:

1. The application requests 25 bytes.
2. The allocator maps the request to the 32-byte size class.
3. If the 32-byte bin has a free slot, the allocator takes one and returns its address to the application.
4. The application uses 25 bytes of payload; the remainder in the slot is internal fragmentation in this example.
5. When the application finishes and frees it, the slot returns to the 32-byte bin or local cache.
6. A subsequent 27-byte request can reuse that slot without asking the OS for a new region.
7. When a slab has many free slots, the allocator may keep or reclaim the slab depending on policy.

~~~text
32-byte bin:

+--------+--------+--------+--------+
| Slot 1 | Slot 2 | Slot 3 | Slot 4 |
+--------+--------+--------+--------+
|  used  |  free  |  used  |  free  |
+--------+--------+--------+--------+

Free Slot 1:
+--------+--------+--------+--------+
|  free  |  free  |  used  |  free  |
+--------+--------+--------+--------+

The next 27-byte request can take Slot 1.
~~~

This example illustrates reuse within a size class. In real allocators, slots may live inside slabs, pages, or arenas; thread caches and reclamation policies can alter the exact path.

## 20. Common Confusions

**"The free list holds every unused byte on the machine."** No. It typically manages blocks within the scope of a specific allocator/heap/arena; OS memory and other allocators may be managed separately.

**"Freeing a block immediately returns RAM to the OS."** No. The block may merely return to a free list or pool for reuse.

**"If total free memory is enough, any request can be satisfied."** No. A request may need a contiguous region, specific alignment, or matching size class; fragmentation and address limits can still cause failure.

**"Best-fit always reduces fragmentation the best."** No. It can leave many tiny fragments and take longer to search; results depend on workload and management rules.

**"Size classes cause no waste because they reuse fast."** No. Size rounding can cause internal fragmentation and retained memory across bins.

**"Freed regions contain zeros inside."** No. Old contents may persist or be overwritten with allocator metadata; use data only after initializing per contract.

**"A pool is always better than a general-purpose allocator."** No. Pools suit predictable sizes/lifetimes; poorly designed pools can hold unneeded memory or exhaust while free space exists elsewhere.

**"A multi-threaded allocator only needs one mutex."** One mutex can protect correctness yet cause contention; high-performance allocators may need local caches, arenas, or suitable block-transfer mechanisms.

## 21. Self-Check Scenarios

**Scenario A — First-fit.** A free list in order contains blocks of 24, 80, 48, and 128 bytes. A request asks for 40 bytes. Which block does first-fit pick? **The 80-byte block**, as it is the first block large enough.

**Scenario B — Best-fit.** With the same list and a 40-byte request, which block does best-fit pick? **The 48-byte block**, as it is the smallest block still large enough.

**Scenario C — Coalescing.** Two adjacent free blocks of 32 and 48 bytes have no in-use block between them. If the allocator supports coalescing, what is the base size of the merged block? **80 bytes**, before considering metadata and alignment.

**Scenario D — Size class.** A 49-byte request is rounded up to the 64-byte class. What is the payload internal fragmentation? **15 bytes.**

**Scenario E — Pool exhaustion.** A pool has 100 slots and all 100 slots are held. A new request arrives. Can a 101st slot be granted if the pool is fixed? **No.** The system must wait, reject, use a fallback source, or apply another designed policy.

**Scenario F — RSS does not drop.** An application frees many objects yet RSS does not drop immediately. Is it necessarily a memory leak? **No.** The allocator may keep empty pages for reuse; inspect live object counts, heap/arenas, and OS memory.

**Scenario G — Stale data.** A slot is freed and granted to a new object. The new object reads an uninitialized field and sees old data. What is the likely cause? **The allocator reused the region without guaranteeing zeroing; the new object must initialize fields before reading.**

**Scenario H — Scattered memory.** Total free bytes are 128 bytes, yet the largest free block is only 32 bytes. Can a request for a contiguous 64-byte block fail? **Yes**, if the allocator cannot coalesce or obtain a suitable region.

## 22. Key Takeaways

**Free lists** help allocators track and reuse free blocks. Search algorithms such as first-fit, best-fit, and next-fit choose blocks by different criteria; splitting and coalescing adjust block sizes. **Size classes, segregated bins, slabs, and pools** accelerate recurring allocations by grouping suitably sized blocks, trading off potential internal fragmentation or per-group retained memory.

When analyzing an allocator, determine its managed scope, metadata storage, block-lookup method, split/coalesce policy, size classes, behavior upon free, and conditions for returning memory to the OS. Also verify ownership, lifetimes, data initialization, and cross-thread synchronization. These mechanisms form the foundation of runtimes for programs and software in general, independent of programming language.
