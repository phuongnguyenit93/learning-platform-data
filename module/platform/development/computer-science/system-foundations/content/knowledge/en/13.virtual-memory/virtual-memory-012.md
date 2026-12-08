# Heap Allocation, Internal Fragmentation, External Fragmentation, and Returning Memory

A program rarely knows in advance all the data it will need throughout its runtime. It may receive user requests, read a file of varying size, create thousands of objects, or handle many connections simultaneously. Therefore, programs need a mechanism to request additional memory when needed and return regions no longer in use. Common dynamic allocation mechanisms in many languages are built on top of the heap memory region.

This lesson belongs to the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, where learners connect how memory, the operating system, and system components operate to explain performance and reliability issues. We will examine how heap allocators manage memory blocks, why *internal fragmentation* and *external fragmentation* arise, how allocators reuse or coalesce freed blocks, and when memory can be returned to the operating system.

After this lesson, learners can:

- Describe the dynamic allocation flow from program request to allocator and operating system.
- Distinguish requested size, allocator block size, and operating-system mapped memory.
- Explain the causes, signs, and consequences of internal and external fragmentation.
- Describe how block splitting, coalescing, free lists, size classes, and buddy allocators support heap management.
- Distinguish freeing an object to the allocator from returning memory pages to the operating system.
- Identify memory leaks, use-after-free bugs, and ways to measure and reduce memory waste.

## 1. Where does the heap reside in a process's address space?

A process typically has its own virtual address space. This space can contain program code, global data, the heap region, the stack region, mapped libraries, and other mappings. Exact layout depends on the operating system, architecture, loader, and runtime allocation mechanisms.

The **heap** is a region or collection of address regions used by a program for dynamically managed data lifetimes. Unlike local variables typically managed by function call scopes on the stack, heap objects can outlive the function that created them. The program or runtime must determine when an object is no longer needed so its region can be reclaimed.

In C, functions like `malloc`, `calloc`, `realloc`, and `free` provide a dynamic allocation interface. In C++, `new`/`delete` and resource-management types such as smart pointers are commonly used. Garbage-collected languages automatically determine which objects are no longer reachable. Regardless of interface, these mechanisms all rely on an allocator or memory manager to satisfy allocation requests.

Do not picture the heap as always being a single contiguous address range sitting between the stack and global data. Modern allocators can obtain memory from multiple mapped regions, create multiple arenas or per-thread heaps, and use dedicated mappings for large requests. From the program's perspective, those regions still serve dynamic allocation.

### From an allocation request to memory pages

An allocation request typically passes through these layers:

```text
Program
    |
    | malloc / new / runtime allocation
    v
Heap allocator
    |  find free block, split block, update metadata
    |
    +---- Suitable block available -----------> Return address to program
    |
    +---- No suitable block available
              |
              v
       Request more address space / pages
              |
              v
       Operating system and virtual memory manager
              |
              v
       Map virtual pages to physical pages when needed
```

Allocators typically retain part of the memory obtained from the operating system to serve future allocations. A successful `malloc` call does not mean the operating system must immediately assign a dedicated physical RAM frame for each object. Operating systems manage mappings at page granularity; pages may only receive physical frames when the program actually touches them, depending on platform policies and mechanisms.

Therefore, distinguish three levels:

| Level | Meaning |
|---|---|
| Requested size | Number of bytes the program wants to use, e.g., 37 bytes. |
| Allocator block size | Number of bytes reserved by the allocator, potentially larger than requested due to alignment, metadata, or size classes. |
| OS-managed memory | Virtual regions/pages the allocator has received or mapped; the number of physical pages actually resident in RAM can change over time. |

The difference among these three levels is fundamental to understanding fragmentation and why `free` does not always immediately reduce a process's memory footprint.

## 2. How do allocators manage memory blocks?

An allocator must track which memory is in use, which parts are free, the sizes and locations of blocks, and how to find a block matching a new request. This management information is usually called **metadata**. Metadata may sit adjacent to data blocks, in separate tables, or in other data structures.

A basic organization maintains a list of free blocks (*free list*). Upon receiving a request, the allocator finds a sufficiently large block. If the block is much larger than requested, the allocator can split it into an allocated part and a remaining free part. When the program frees a block, the allocator marks it free and can merge it with adjacent free blocks.

For example, a 256-byte heap region can be illustrated simply as:

```text
Initially:
+---------------------------------------------------------------+
|                         256 bytes free                        |
+---------------------------------------------------------------+

After allocating 48 bytes and 64 bytes:
+----------------+--------------------+--------------------------+
| In use 48 B    | In use 64 B        |       Free 144 B         |
+----------------+--------------------+--------------------------+

After freeing the 48-byte block:
+----------------+--------------------+--------------------------+
|    Free 48 B   | In use 64 B        |       Free 144 B         |
+----------------+--------------------+--------------------------+
```

This is an illustrative model omitting metadata and alignment. In real allocators, each block may have headers, footers, or status info encoded in separate structures. Metadata itself consumes memory and can influence coalescing capability.

### Finding free blocks

Common block-search strategies include:

| Strategy | Block selection rule | Strengths and limitations |
|---|---|---|
| First fit | Pick the first free block large enough. | Fast search if suitable blocks sit near the start; can leave many small fragments in scanned regions. |
| Next fit | Continue searching from the previous search position. | Can reduce repeated scanning from the start; behavior depends on allocation history. |
| Best fit | Pick the smallest free block that is large enough. | Can reduce leftover waste on one allocation; search takes effort and can leave tiny unusable slivers. |
| Segregated free lists | Group free blocks by size ranges or size classes. | Fast lookup for common sizes; can introduce waste inside each size class. |

No single strategy is always best for every workload. Results depend on request size distributions, allocation/free order, thread count, and optimization goals such as latency, throughput, or memory footprint.

### Alignment and block sizes

CPUs and ABIs typically require certain data types to reside at addresses satisfying **alignment** constraints. For instance, an allocator may round a 13-byte request up to a 16- or 24-byte block depending on architecture and implementation. Allocators may also round up to a size class for faster lookup and reuse.

The difference between the allocated block size and the bytes actually needed by the program is one source of **internal fragmentation**. Metadata is separate management overhead; padding or unused space inside an allocated block may be counted as internal fragmentation, depending on how the allocator lays out blocks.

## 3. Internal fragmentation

**Internal fragmentation** occurs when an allocated memory block is larger than the data requested by the program, leaving unused capacity inside the block that cannot be independently allocated to another request.

For example, a program requests 37 bytes. The allocator uses a 48-byte size class and dedicates a 48-byte block to that request. Ignoring external metadata, 11 bytes inside the block go unused by the program:

Unused leftover capacity inside the block: **48 - 37 = 11 bytes**.

```text
Allocator-provided block: 48 bytes
+-----------------------------------------------+
|         Payload 37 B         |  Unused 11 B   |
+-----------------------------------------------+
                                Internal fragmentation
```

Common causes include:

- Address alignment required by the CPU, ABI, or data types.
- Rounding requests up to an available size class for fast allocation.
- Fixed-unit allocation, such as blocks or slots in a pool.
- Alignment gaps or padding inside the block; metadata is separate management overhead and is not always counted as internal fragmentation.

Internal fragmentation is usually more predictable because it can be estimated from request sizes and size class definitions. In return, some allocators accept this waste to reduce search overhead, reduce metadata accesses, and increase reuse of same-sized blocks.

### Size class example

Suppose an allocator provides classes of 16, 32, 64, and 128 bytes. Each request is rounded up to the smallest class large enough to hold it:

| Request | Allocated class | Unused capacity in block |
|---:|---:|---:|
| 12 B | 16 B | 4 B |
| 29 B | 32 B | 3 B |
| 37 B | 64 B | 27 B |
| 65 B | 128 B | 63 B |

Requests just above a class boundary can produce relatively large leftovers. Allocators can reduce this impact by defining finer size classes, using tight classes for common objects, or using separate allocation paths for large blocks. Those choices in turn increase complexity and metadata.

## 4. External fragmentation

**External fragmentation** occurs when total free capacity is large enough for a request, yet that capacity is split into multiple non-contiguous regions with no single contiguous free block large enough to satisfy the request.

Suppose an allocator manages a 256-byte region. After many allocations and frees, the layout might be:

```text
+--------+----------+--------+----------+--------+----------+
| Free   | In use   | Free   | In use   | Free   | In use   |
| 32 B   | 64 B     | 40 B   | 48 B     | 24 B   | 48 B     |
+--------+----------+--------+----------+--------+----------+
```

Total free space is 32 + 40 + 24 = 96 bytes. However, if a new request requires a contiguous 80-byte block, the allocator cannot satisfy it from these fragments even though total free capacity exceeds 80 bytes.

External fragmentation typically emerges when objects of different sizes and lifetimes are allocated and freed in an interleaved order. Live blocks sit between freed regions, preventing the allocator from merging free spaces into one large block.

### Comparing the two types of fragmentation

| Criterion | Internal fragmentation | External fragmentation |
|---|---|---|
| Location of wasted capacity | Inside allocated blocks. | Between active blocks, due to split free regions. |
| Common causes | Alignment, size-class rounding, fixed-unit allocation. | Allocation/free patterns leaving scattered free regions. |
| Symptoms | Allocated block size exceeds payload. | Total free space is sufficient yet no contiguous region is large enough. |
| Mitigation | Adjust size classes, alignment, or pool sizes. | Coalesce adjacent blocks, change allocator strategy, group objects by lifetime. |

Both types can coexist in a single process. Optimizing an allocator heavily for one type can increase the other, so measurement on real workloads is essential.

### Measuring external fragmentation

One simple way to observe it compares total free space against the largest free block. Let:

- `F` be the total number of free bytes.
- `L` be the size of the largest contiguous free block.

When `F > 0`, the ratio `1 - L/F` can serve as an intuitive indicator of free-space dispersion in a simple allocator. If there is only one contiguous free region, `L = F` and the indicator is 0. If free space is broken into many small pieces, `L` shrinks relative to `F`.

This is only an indicator for a single block-management model; it is not a universal standard applicable to every allocator. Some allocators use multiple arenas, size classes, or separate mappings and therefore have no single free list to compute this directly.

## 5. Block splitting and coalescing

To make good use of free space, allocators typically combine two operations:

- **Splitting**: dividing a large free block into an allocated block for the request and a leftover block managed as free, provided the remainder is large enough to form a valid block.
- **Coalescing**: merging adjacent free blocks into a larger block.

For example, a 128-byte free region serves a 40-byte request. If the allocator can split at a suitable boundary, the remainder stays available for allocation:

```text
Before allocation:
+------------------------------------------------+
|                  Free 128 B                    |
+------------------------------------------------+

After splitting:
+------------------+-----------------------------+
| In use 40 B      |         Free 88 B           |
+------------------+-----------------------------+

After the 40 B block is freed:
+------------------+-----------------------------+
|    Free 40 B     |         Free 88 B           |
+------------------+-----------------------------+

After coalescing adjacent blocks:
+------------------------------------------------+
|                  Free 128 B                    |
+------------------------------------------------+
```

Coalescing reduces external fragmentation when free blocks sit next to each other. Allocators can locate adjacent blocks via metadata, footers, or structures tracking block addresses and sizes. Coalescing cannot merge two free regions separated by a block that is still in use.

### Buddy allocator

A buddy allocator manages memory in power-of-two block sizes, such as 16, 32, 64, and 128 bytes. When a smaller block is needed, the allocator splits a block into two equal halves called buddies. When both buddies are free, they can be merged back into the parent block.

For example, a 128-byte block can be split into two 64-byte blocks. One 64-byte block can be split into two 32-byte blocks. When both 32-byte blocks are free and are true buddies, the allocator can coalesce them into 64 bytes; if the other 64-byte buddy is also free, it can coalesce further into 128 bytes.

The advantage of a buddy allocator is that locating buddies and coalescing can be done efficiently through size and address relationships. The drawback is that requests must be rounded up to powers of two, which can create substantial internal fragmentation. Buddy allocators are often well suited to block management at certain system layers; not every general-purpose heap allocator uses them for all objects.

## 6. Common allocator techniques

Real allocators combine multiple techniques to balance allocation speed, fragmentation, and concurrency.

### Size classes and slabs/pools

For many small objects of similar size, an allocator can carve a large region into fixed-size slots. Each slot group belongs to a size class; freed slots return to a list for reuse. Slabs or pools make small-object allocation fast and reduce arbitrary block searching.

For example, a pool of 64-byte slots quickly serves requests in that class. If an object uses only 40 bytes, the remaining 24 bytes in the slot are internal fragmentation. If one pool runs out of free slots while other size-class pools hold plenty of free space, the allocator needs rebalancing or additional memory regions.

### Arenas and region-based allocation

An arena is a memory region managed by an allocator as a unit. Some programs allocate many objects during a single phase and free the entire region when the phase ends. This works well when object lifetimes are closely tied.

When all objects in an arena cease to be needed together, reclaiming the whole region avoids freeing objects one by one and reduces per-block tracking. Conversely, if one long-lived object pins an entire arena, other unused regions within that arena may not be returned.

### Multiple arenas and per-thread caches

In multi-threaded programs, an allocator using a single global lock for every request can suffer heavy contention. Some allocators create separate arenas or per-thread free-block caches to reduce synchronization. This boosts throughput, though free memory sitting in another thread's arena or cache may not be immediately available for the current request. Some allocators migrate blocks across arenas or flush caches above thresholds.

Consequently, the amount of memory retained by a process can grow as thread or arena counts rise, even if the program's total active payload changes little.

## 7. Does freeing an object return memory to the operating system?

When a program calls `free(p)` in C or `delete p` in C++, the allocator typically marks the corresponding block reusable. It may place the block on a free list, coalesce it with adjacent blocks, or retain it in a cache/arena. This does not necessarily shrink the process's virtual address space or RAM usage right away.

Allocators often hold onto memory obtained from the operating system because requesting and returning pages incurs overhead. If a new request arrives soon, reusing an existing block can be much faster than asking the OS for new pages.

We can distinguish these states:

1. **Freed object:** the program no longer has the right to use pointers to that object; the block is marked reusable by the allocator.
2. **Free block in the allocator:** the allocator can reuse the block for another request, yet its containing region remains under allocator management.
3. **Returned or unmapped page:** the allocator can ask the operating system to reclaim, unmap, or mark empty pages reusable depending on platform mechanisms.
4. **Reclaimed physical frame:** the operating system can return physical frames to the shared pool once no mappings or references require retaining them.

These are distinct management layers. A free block in the allocator may sit inside a page containing other live objects, preventing the allocator from returning that entire page to the operating system.

### When can an allocator return pages?

The ability to return pages depends on location, size, and how allocation regions are organized. If one or more pages contain no live blocks at all, the allocator may have an opportunity to unmap or return them. If a page holds both free blocks and live objects, the page generally must be kept.

On some systems, allocators can reduce physical residency by advising the OS that empty pages no longer need their contents preserved, even while keeping the virtual address range for reuse. For large dedicated mappings created for a single request, freeing allows unmapping the entire region. Exact behavior depends on the allocator and operating system.

Thus, after `free`, metrics can evolve differently:

- **Heap/virtual size** may stay unchanged because the allocator keeps the virtual address range.
- **RSS** (*resident set size*) may not drop immediately, or may drop as pages are reclaimed from the resident set.
- **Allocator-retained memory** may remain high even when many blocks are free and reusable.
- **Application live memory** drops immediately when objects are logically freed.

Do not rely on a single metric to conclude a program has a memory leak or that an allocator refuses to return memory. Understand which layer each metric measures and observe trends over time.

## 8. Allocation lifecycle in C and common bugs

The following example illustrates a simple allocation and deallocation lifecycle:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 100;
    int *values = malloc(count * sizeof *values);
    if (values == NULL) {
        return 1;
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)i;
    }

    printf("Gia tri cuoi: %d\n", values[count - 1]);
    free(values);
    values = NULL;
    return 0;
}
```

The program checks the allocation result, accesses only elements within the allocated region, calls `free` when done, and clears the local pointer to reduce the risk of accidental reuse. Assigning `NULL` does not free extra memory on its own and does not clear other copies of the pointer pointing to the freed region.

Common bugs include:

- **Memory leak:** the program loses all ways to reach a block without freeing it, or keeps references to unneeded objects too long. Memory cannot be reused promptly and usage can grow over time.
- **Use-after-free:** continuing to read or write through a pointer after the block was freed. The allocator may already have reassigned that region to another object, causing data corruption or security vulnerabilities.
- **Double free:** freeing the same block more than once. This is invalid and can corrupt allocator metadata.
- **Invalid free:** passing `free` a pointer not returned by the matching allocation function, or a pointer shifted away from the start of the block.
- **Allocation overflow:** a size calculation like `count * sizeof(T)` overflows, causing the program to request a smaller region than needed and write past bounds. Check calculations before allocating.
- **Lifetime mismatch:** an object lives longer or shorter than expected, causing memory to be held unnecessarily or accessed after its lifetime ends.

In C++, RAII and smart pointers such as `std::unique_ptr` tie deallocation timing to object lifetime. For arrays or containers, standard library types typically manage allocation and reclamation instead of manual `new`/`delete`.

## 9. Reducing fragmentation and using the heap effectively

No single technique completely eliminates every form of fragmentation. Impact can be reduced by adjusting data layout and allocation lifetimes.

**Group objects with similar lifetimes.** When many objects are created and destroyed within the same phase, placing them in the same arena or pool enables bulk reclamation. This keeps long-lived objects from sitting scattered among short-lived regions.

**Reuse objects.** For frequently created/destroyed objects of identical size, pools or object caches reduce trips through the general allocator. Bound pool size and apply eviction policies, otherwise pools can hoard memory too long.

**Choose suitable data structures.** Containers may grow capacity in steps and retain excess capacity to avoid repeated reallocations. If expected capacity is known, reserving reasonable capacity reduces reallocations and copies. Conversely, overly large capacities inflate retained memory.

**Free according to true lifetimes.** Reclaim objects as soon as they are no longer needed so the allocator can reuse blocks. In garbage-collected runtimes, drop unintended references so the collector can reclaim them.

**Measure before swapping allocators.** Track allocation counts, request sizes, allocator-retained bytes, RSS, mapped pages, and allocation time. Workload analysis clarifies whether the problem is fragmentation, leaks, per-thread caches, or simply growing real data demand.

### Compaction and limits on moving objects

One way to reduce external fragmentation is moving live objects to pack free space together. This technique is called **compaction**. Garbage collectors in some runtimes can relocate objects and update references, creating larger contiguous free regions.

In general C/C++ programs, an allocator usually cannot freely move a live block because the program may hold raw pointers directly to that block's address. Moving without updating every related pointer would invalidate pointers. Thus, compaction requires a runtime capable of tracking and updating references, or a design using handles/offsets instead of stable direct pointers.

## 10. Distinguishing heap fragmentation from physical page fragmentation

Heap fragmentation describes how an allocator arranges allocated blocks within a process's virtual address space. Physical memory fragmentation describes how free RAM frames are distributed in the physical address space. The two relate to memory management yet are not the same.

A heap object typically requires a contiguous virtual address range per allocator demands, yet the physical pages backing that virtual range do not have to be contiguous. The MMU and page tables map each virtual page to a physical frame page by page. Thus, a contiguous virtual heap region can be backed by scattered physical RAM frames.

Conversely, the operating system may struggle to find a contiguous physical region for a device or special mechanism, even when a process still has ample free virtual address space. Such situations involve physical fragmentation and may require dedicated mechanisms such as zoned allocation, page compaction, or IOMMU/DMA mappings depending on the platform.

Distinguishing the two layers prevents misdiagnosis when inspecting memory: a failed `malloc` may stem from lacking a suitable virtual address range, process limits, resource exhaustion, or allocator limits; it does not necessarily mean physical RAM is exhausted or fragmented in one particular way.

## 11. Workflow for analyzing a memory problem

When a program's memory usage grows or an allocation fails, analyze in order:

1. **Identify the layer being measured.** Separate application payload, allocator block size, virtual address space, RSS, and physical memory.
2. **Inspect object lifetimes.** Look for still-referenced objects, unneeded objects not yet freed, and error-handling paths.
3. **Profile allocation patterns.** Measure sizes, frequencies, lifetimes, and allocation/free ordering.
4. **Look for internal fragmentation.** Compare requested sizes against actual allocator classes or block sizes.
5. **Look for external fragmentation.** If allocator stats are available, compare total free space against the largest free block and fragment count.
6. **Check page retention/return behavior.** See whether the allocator retains regions for reuse or can return empty pages to the OS.
7. **Change only after gathering data.** Test pools, arenas, size-class tuning, or lifetime adjustments, then re-measure latency and memory usage.

A rising RSS graph alone does not prove a memory leak. If RSS rises with load and then plateaus, it may reflect legitimate memory demand or allocator caching. If live object counts rise continuously even under steady load, check for leaks or unintended retained references.

## 12. Self-check

**Question 1.** A program requests 37 bytes, but the allocator reserves a 48-byte block. Which type of fragmentation does the difference belong to?

**Hint:** This is internal fragmentation because the unused capacity resides inside an allocated block and cannot be independently allocated to another request.

**Question 2.** An allocator has 96 free bytes total, yet the largest free block is only 40 bytes. Why can a contiguous 80-byte request fail?

**Hint:** Free capacity is split into scattered pieces. This is external fragmentation; total free capacity does not satisfy a requirement for a single contiguous block.

**Question 3.** Why does coalescing fail to solve external fragmentation between two non-adjacent free blocks?

**Hint:** An in-use block sits between them, so the allocator cannot form a contiguous address region from those two fragments without moving objects.

**Question 4.** After calling `free`, why might a process's RSS not drop immediately?

**Hint:** The allocator may keep the free block for reuse; the page containing that block may still hold other live objects or may not yet have been returned/unmapped to the OS.

**Question 5.** Why is it difficult for ordinary C/C++ allocators to compact live objects automatically?

**Hint:** Programs can hold direct pointers to object addresses. Moving objects without updating all references would leave pointers invalid.

**Question 6.** Must a contiguous virtual heap region be mapped to contiguous physical RAM frames?

**Hint:** No. Page tables map each virtual page to a physical frame individually; physical frames can be scattered.

## Conclusion

Heap allocators satisfy dynamic allocation requests by managing active blocks and free blocks. Internal fragmentation arises when an allocated block exceeds the payload; external fragmentation arises when free space is broken into pieces unable to satisfy a contiguous request. Splitting, coalescing, size classes, pools, and arenas help allocators balance speed with memory usage. When a program frees an object, the allocator may reuse that block without immediately returning pages to the operating system. Understanding the layers from objects and allocators down to virtual addresses and physical pages makes it possible to accurately analyze performance and memory issues in systems.
