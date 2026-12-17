# Internal Fragmentation, External Fragmentation, and Coalescing

When a program requests a memory allocation, the allocator must find a suitable region among those it manages. The allocated region's size does not always match the requested size; moreover, after many allocations and deallocations, free regions can split into many small pieces. Consequently, a system may still have plenty of free memory yet struggle to satisfy a large allocation request.

Two important phenomena are **internal fragmentation** and **external fragmentation**. When adjacent blocks are freed, an allocator can perform **coalescing** to form a larger free block. Understanding these phenomena helps explain why memory is wasted, why allocations fail, and how to select suitable memory-management strategies.

This lesson belongs to the **Memory Allocation** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to a single programming language. Examples describe allocators managing memory in a heap or pool; real-world details vary by operating system, runtime, allocator, and resource type.

## 1. Memory Allocation Always Has Management Units

An application can request a memory region of any size, such as 13 bytes, 70 bytes, or 1,000 bytes. However, allocators typically manage memory in structured units:

- **Block/chunk:** the unit an allocator grants or reclaims for one request.
- **Size class:** block-size groups supported by the allocator.
- **Alignment:** address alignment constraints along specific boundaries.
- **Metadata:** information the allocator needs to know which blocks are used, which are free, their sizes, and their links.
- **Arena/pool/region:** larger areas managed by the allocator and divided into smaller blocks.

Because of alignment, metadata, or size classes, a 13-byte request may be served with a 16-, 24-, or 32-byte block depending on the allocator. The difference can be **internal fragmentation**.

On the other hand, after an interleaved sequence of allocations and frees, free blocks may lie scattered among in-use blocks. Total free space may be large enough, yet no single contiguous block is large enough. This is **external fragmentation**.

## 2. Internal Fragmentation

**Internal fragmentation** is capacity inside an allocated region that was not requested for use, caused by the allocator granting a larger block than needed or by layout/alignment/allocation-unit rules.

For example, the application requests 13 bytes yet the allocator grants a 16-byte block:

```text
Allocated block: 16 bytes
+-----------------------+
| 13 bytes used | 3 B   |
+-----------------------+
                ^^^^^^^
           internal leftover
```

In this simple example, 3 bytes are wasted inside the block. The application cannot arbitrarily allocate that leftover to an independent request because the allocator treats the whole block as belonging to the first request.

### 2.1. Common Causes

- **Alignment:** starting addresses must be divisible by a certain multiple; block sizes may be rounded to keep subsequent blocks aligned.
- **Size classes:** the allocator groups requests into standard size tiers to speed up finding and reusing blocks.
- **Fixed allocation units:** a pool or slab may split a region into uniform-size slots, even when actual objects are smaller.
- **Metadata and headers:** the allocator may reserve extra space for size, status, checksums, or free-list links.
- **Page or block rounding:** some large-allocation mechanisms allocate in pages or extents, leaving the tail of the region unused by the application.

Not every metadata byte is counted as internal fragmentation under the same definition. When measuring, state clearly whether you count intra-block slack, headers, padding, or total allocator overhead.

### 2.2. Internal Fragmentation Calculation Example

Suppose an allocator uses size classes in multiples of 16 bytes and rounds requests up to the nearest class:

| Requested Size | Allocated Block | Internal Slack |
| ---: | ---: | ---: |
| 13 bytes | 16 bytes | 3 bytes |
| 17 bytes | 32 bytes | 15 bytes |
| 31 bytes | 32 bytes | 1 byte |
| 33 bytes | 48 bytes | 15 bytes |

For these four requests:

- Total application-requested data: `13+17+31+33=94` bytes.
- Total allocated block capacity: `16+32+32+48=128` bytes.
- Internal slack: `128-94=34` bytes.

Ratio of slack to allocated block capacity in the example:

```text
34 / 128 * 100% ≈ 26.6%
```

This is merely an example with hypothetical size classes. Real ratios depend on the request size distribution and allocator strategy.

### 2.3. When Does Internal Fragmentation Rise?

Internal fragmentation can increase when:

- Request sizes frequently land just above a size-class boundary.
- A pool uses large slots to hold multiple kinds of small objects.
- Alignment exceeds what the data actually requires.
- Large blocks are held for small objects over long periods.
- The allocator uses coarse allocation units to reduce management overhead.

Internal fragmentation is not necessarily a bug. Size-class allocation can cut lookup, metadata, and synchronization overhead; the slack is a trade-off for speed or simpler management.

## 3. External Fragmentation

**External fragmentation** occurs when total free space suffices to meet a request, yet that space is split into non-contiguous regions that cannot immediately combine into a single sufficiently large block.

For example, a heap region of 100 units:

```text
After several allocations:
+----------+------+----------+------+----------+
| In use   | Free | In use   | Free | In use   |
|   20     |  10  |    25    |  15  |    30    |
+----------+------+----------+------+----------+

Total free space = 10 + 15 = 25
New request = 20
```

Total free capacity is 25, exceeding the 20-unit request. Yet the largest free block is only 15 units, so an allocator requiring a contiguous 20-unit block cannot serve it from the current layout.

### 3.1. Common Causes

- Allocating blocks of varying sizes within the same region.
- Freeing blocks in a different order than they were allocated.
- Live blocks sitting interspersed among freed blocks.
- Objects with vastly different lifetimes placed close together.
- Allocators holding free regions across separate arenas or pools that cannot share freely right away.

External fragmentation is commonly discussed with contiguous memory allocation. At the heap allocator level, a large block request must find a sufficiently large contiguous virtual address span within the arena or extent managed by the allocator. At the physical page allocation level, the system may struggle to find contiguous physical frames if a mechanism requires physically contiguous pages.

### 3.2. Total Free Space Does Not Reveal the Largest Block

Two layouts can share the same total free capacity yet have vastly different allocation capability:

```text
Layout A:
+--------------------+--------------------+
|       Free 40      |       In use       |
+--------------------+--------------------+
Largest free block = 40

Layout B:
+-----+-----+-----+-----+-----+-----+
|Free |Used |Free |Used |Free |Used |
|  10 |  10 |  10 |  10 |  10 |  10 |
+-----+-----+-----+-----+-----+-----+
Total free space = 30
Largest free block = 10
```

If a request needs 20 contiguous units, Layout A can satisfy it; Layout B cannot even though total free space sums to 30. When analyzing external fragmentation, inspect the **largest free block size**, free block count, and size distribution, not just total free bytes.

## 4. Distinguishing the Two Types of Fragmentation

| Criterion | Internal Fragmentation | External Fragmentation |
| --- | --- | --- |
| Where is wasted space? | Inside allocated blocks | Between in-use blocks, as scattered free regions |
| Typical cause | Size rounding, alignment, size classes | Interleaved allocations/frees splitting free space |
| Example | Requesting 13 bytes and receiving a 16-byte block | 25 free bytes total yet largest block is 15 bytes |
| How to observe | Compare requested size with allocated size | Compare total free space with largest free block and block distribution |
| Common mitigations | Pick suitable size classes, cut padding, use right-sized pools | Coalescing, compaction, placement policies, separate pools by lifetime |
| Can both coexist? | Yes | Yes |

Both phenomena can occur together in one allocator. For instance, each allocated block has rounding slack (internal), while freed blocks sit scattered (external).

## 5. Splitting: Dividing a Large Free Block

When an allocator finds a free block larger than requested, it can **split** that block into an allocated portion and a remainder that stays a free block.

Example with a 100-byte free block and a 36-byte request:

```text
Before:
+--------------------------------------------------+
|                 Free block 100                   |
+--------------------------------------------------+

After splitting:
+------------------+-------------------------------+
| Allocated 36     | Free remainder 64             |
+------------------+-------------------------------+
```

The allocator may need to reserve space for headers/metadata and alignment, so the remainder is not necessarily a simple subtraction. If the remainder is too small to form a valid block, the allocator may grant the entire larger block to the request; the remainder then becomes internal fragmentation.

Splitting enables reusing large blocks for small requests. However, if split too aggressively or if remainders are tiny, the free list may accumulate unusable tiny fragments.

## 6. Coalescing: Merging Adjacent Free Blocks

**Coalescing** is merging two or more adjacent free blocks within the same managed region into a single larger free block.

Example:

```text
Before coalescing:
+------------+------------+------------+
| Free 16    | Free 24    | Allocated  |
+------------+------------+------------+

After coalescing adjacent free blocks:
+------------------------+------------+
|       Free 40          | Allocated  |
+------------------------+------------+
```

If the next request needs 32 bytes, the 40-byte free block can be split to serve it. Coalescing thus restores the ability to allocate larger blocks after neighboring objects are freed.

```mermaid
flowchart TD
    A["Allocator receives allocation request"] --> B{"Free block large enough?"}
    B -->|Yes, exact fit| C["Mark block in use"]
    B -->|Yes, larger than needed| D["Split block"]
    D --> E["Grant needed portion"]
    D --> F["Insert remainder into free list"]
    B -->|No| G["Search elsewhere / request more memory / fail"]
    H["Block is freed"] --> I{"Neighboring block free and adjacent?"}
    I -->|Yes| J["Coalesce blocks"]
    I -->|No| K["Keep free block separate"]
    J --> L["Update free list"]
    K --> L
```

### 6.1. Conditions for Coalescing

Normally, two blocks can coalesce only if:

- They are adjacent in address within the same region/arena managed by the allocator.
- Both have been freed and are no longer allocated to the application.
- Metadata allows determining the size and status of the neighboring block.
- No management boundary or backing-type boundary prevents the allocator from merging them.

Two free blocks separated by an in-use block **cannot be coalesced directly**. Two blocks in independent arenas may also not be coalesced even if their virtual addresses happen to be adjacent.

### 6.2. Eager Coalescing vs. Deferred Coalescing

- **Immediate/eager coalescing:** merges adjacent free blocks immediately upon free or as soon as merging becomes possible. This surfaces large free blocks early, at the cost of extra work on the free path.
- **Deferred/lazy coalescing:** delays merging; small blocks stay in caches or free lists for fast reuse. Only when a large block is needed or during maintenance does the allocator coalesce.

Deferred coalescing can speed up allocating/freeing frequently reused small objects, yet during the deferral window total free space may remain divided into small blocks unable to satisfy large requests.

### 6.3. Coalescing Is Not Compaction

Coalescing merges free blocks that are **already adjacent**. It does not relocate in-use blocks to bring distant free gaps together.

**Compaction** is the process of moving live data/objects to consolidate free space into larger spans. Compaction requires knowing and updating every reference to moved objects; it is feasible only when the runtime or environment supports it safely.

## 7. Block Placement Strategies and Impact on Fragmentation

When allocating, the allocator must select a suitable free block. Conceptual strategies include:

| Strategy | Selection Method | Potential Advantages | Risks / Trade-Offs |
| --- | --- | --- | --- |
| First fit | Picks first block large enough in search order | Simple, can search fast | Can leave many tiny fragments near start of region |
| Next fit | Resumes search from previous position | Avoids always starting at list head | Does not guarantee better fragmentation distribution |
| Best fit | Picks smallest block that still fits | Can reduce remainder on that allocation | Higher search cost; can create many unusable tiny slivers |
| Worst fit | Picks largest free block | Leaves larger remainder after allocation | Can break up useful large blocks without reliably reducing fragmentation |
| Segregated free lists | Uses separate lists per size class | Fast lookup per size class | Can have internal slack or cross-class imbalance |

No strategy eliminates all fragmentation. Outcomes depend on request sequences, free order, size distributions, and how the allocator divides regions.

## 8. Buddy Allocator: Tiered Splitting and Coalescing

A **buddy system** is a memory-management strategy where regions are divided into tiered block sizes, typically powers of two. When a larger block is needed, the allocator can coalesce two same-sized "buddy" blocks if both are free and satisfy positional rules.

Example with a 128-unit region:

```text
128
├── 64
│   ├── 32
│   │   ├── 16
│   │   └── 16
│   └── 32
└── 64
```

If 20 units are requested, the system can grant a 32-unit block. If a 16-unit block is freed, it can coalesce only with its matching 16-unit buddy if that buddy is also free. Any two arbitrary 16-unit blocks are not necessarily buddies.

### 8.1. Advantages

- Identifying buddies and coalescing blocks can be done efficiently via size/position rules.
- Can split large blocks into small blocks and merge back up when buddies become free.
- Well suited to page management or tiered region sizes.

### 8.2. Trade-Offs

- Rounding up to the next size tier can create internal fragmentation.
- A free block cannot merge yet if its matching buddy remains in use.
- Power-of-two sizes do not match every request distribution cleanly.

Buddy systems show that coalescing requires specific structural rules; sufficient total free space alone does not permit arbitrary merging.

## 9. Slabs and Size-Class Allocators

For many small objects of the same size or type, an allocator can use **slabs** or size-class pools:

- A large region is divided into fixed-size slots.
- Each slot holds one object of the same group.
- When an object is freed, its slot returns to the group's free list.
- When every slot in a slab is free, the slab may be returned to a higher-level pool or the OS depending on design.

This model cuts arbitrary block-search overhead and speeds object reuse. In return, slots may exceed actual data sizes; a slab with only a few remaining in-use slots may still hold onto an entire large region, causing slab-level waste.

Because slots in a slab occupy fixed positions, allocators generally cannot merge small slots into an arbitrarily large object. When a large block is needed, it may have to request another region from a lower-level allocator.

## 10. Fragmentation in the Heap vs. at Physical Page Level

The term "external fragmentation" can be used across multiple layers:

### 10.1. Heap Allocator

The allocator needs a sufficiently large contiguous virtual address block inside its arena or extent. Live allocated blocks can divide free space into fragments. Coalescing merges adjacent free blocks.

### 10.2. Physical Page Allocation

Certain system requests require contiguous physical frames, such as specific devices or DMA regions. Even when total free frames are plentiful, they may be scattered with no sufficiently long contiguous run.

The OS may use a buddy allocator, compaction, or dedicated allocation mechanisms to satisfy certain requests. However, most ordinary memory accesses use virtual addresses and do not require physical pages to be contiguous.

### 10.3. Paging Changes the Problem Without Eliminating All Fragmentation

With paged virtual memory, a contiguous virtual address range can map to non-contiguous physical frames. Thus, ordinary programs can obtain contiguous virtual address space without needing contiguous physical RAM.

That reduces physical contiguity requirements for many cases, yet does not eliminate:

- Internal fragmentation in the trailing page of a region or inside allocator blocks.
- External fragmentation inside the heap allocator or for contiguous physical frame requests.
- Overhead from page tables, alignment, and size classes.
- Memory pressure when the working set is large.

## 11. Why Does Coalescing Sometimes Fail to Happen?

A program calls free, yet total free space does not turn into one larger block because:

- Neighboring blocks remain in use.
- The block is retained in a thread cache or local free list and has not returned to the central allocator.
- Regions belong to different arenas/pools and cannot coalesce directly.
- The allocator defers coalescing to speed up reuse.
- Metadata or management structures do not permit merging those regions.
- Pages were returned to the OS or mapped regions have separate boundaries.
- Small blocks are slots in a slab; they are reclaimed only at slab granularity when eligible.

Thus, **free from the application's perspective does not necessarily mean the block immediately becomes a large free region available for any request**. Distinguish a block freed in the allocator, a region returned to an upper allocator, and a page returned to the OS.

## 12. Measuring and Identifying Fragmentation

No single metric captures all forms of fragmentation completely. Useful measurements include:

| Metric | Interpretation | Limitations |
| --- | --- | --- |
| Requested bytes | Total capacity requested by the application | Excludes allocator overhead |
| Allocated bytes | Total block capacity granted by the allocator | Clarify whether metadata/padding is included |
| Internal waste | Allocated bytes minus requested bytes per definition | Some allocators cannot attribute all overhead per object |
| Total free bytes | Total free block capacity known to the allocator | Does not reveal the largest block size |
| Largest free block | Size of the largest free block | May omit free space in other arenas |
| Free block count/distribution | Count and size distribution of free blocks | Requires a consistent snapshot and understanding of allocator layout |
| Reclaimable bytes | Capacity returnable or reclaimable per policy | Not always immediately returned to the OS |

One reference ratio for external fragmentation within a managed region is:

```text
F_ext = 1 - (L / T)
```

Where:

- `T` is total free block capacity in the examined region.
- `L` is the largest free block size in the same region.

If all free space sits in one block, `L = T` and the ratio equals 0. If free space is divided into many small pieces, `L` is small relative to `T` and the ratio rises.

This is only an **approximate indicator**, not a universal standard. When `T = 0`, the ratio is undefined; if the allocator has multiple arenas or size classes, compute separately over appropriate scopes. A high ratio alone does not prove allocation failure: small requests can still succeed.

### Example

Suppose an arena has 64 MB free and the largest block is 8 MB:

```text
F_ext = 1 - (8 / 64) = 0.875 = 87.5%
```

This ratio indicates free space is split into many regions relative to the largest block. If the application needs a 16 MB contiguous block in that arena, the request may fail despite 64 MB of total free space.

## 13. Measures to Reduce Fragmentation

### 13.1. Reducing Internal Fragmentation

- Choose size classes tailored to real size distributions.
- Avoid granting oversized blocks for small objects without clear reuse benefits.
- Set alignment based on actual requirements rather than over-aligning.
- Group objects of matching size/lifetime into appropriate pools.
- Measure requested size vs. allocated size instead of measuring RSS alone.

### 13.2. Reducing External Fragmentation

- Use coalescing when adjacent blocks are freed.
- Pick a placement strategy suited to the workload.
- Separate groups of objects with similar lifetimes so they are freed around the same time.
- Use dedicated arenas/pools for matching size groups or object types.
- Avoid holding scattered small blocks in caches too long when large regions are needed.
- Use compaction when the runtime can move objects and update references safely.

### 13.3. Intentional Lifetime Management

If many objects are created together and expire together, allocating them in an arena or region allows reclaiming the entire region when the group finishes. This avoids scattered per-block freeing.

Examples:

- A request creates many temporary objects; when the request finishes, the entire request arena resets.
- A processing batch creates many intermediate records; when the batch ends, the scratch region is freed together.
- A worker uses a fixed-size object pool to reuse slots.

These approaches do not eliminate all overhead, yet make memory lifetimes much more predictable.

## 14. End-to-End Example: Order Processing Service

Suppose a service creates multiple objects per request: customer info, line items, validation results, response payloads, and log data.

### 14.1. Internal Fragmentation

The allocator uses a 64-byte size class. An object requesting 49 bytes gets a 64-byte block; 15 bytes are internal slack. If the service creates millions of such objects, cumulative slack can be significant.

### 14.2. External Fragmentation

Requests have differing lifetimes. Request A frees several blocks while Request B still retains interspersed blocks. The allocator's heap region may contain many small gaps yet lack a block large enough for a new buffer.

### 14.3. Coalescing and Pools

When adjacent free blocks are freed, the allocator can coalesce them into larger blocks. For uniform-sized objects, pools or slabs reuse slots rapidly. For temporary data scoped to a single request, a request arena reclaims the whole group at once.

### 14.4. How to Investigate

Monitor:

- Requested bytes / allocated bytes ratio to estimate internal waste.
- Total free bytes and largest free block in relevant arenas.
- Free block counts per size class.
- Number of regions/arenas retained per worker.
- Coalescing frequency and post-merge block sizes.
- RSS and allocator-held space vs. space returned to the OS.

If RSS is high while requested bytes are low, there may be caches, arenas not yet returned to the OS, or fragmentation. Distinguish what can be reused internally from what can actually be reclaimed; do not jump to conclusions from a single number.

## 15. Common Confusions

**"If total free memory is enough, every request can be allocated."** Incorrect when the allocator needs a contiguous block and free space is split into fragments.

**"Coalescing merges every free block in the heap."** Incorrect. It merges only adjacent and compatible blocks within the same managed region.

**"Coalescing and compaction are the same."** Incorrect. Coalescing merges adjacent free regions; compaction moves live data to consolidate free space.

**"Internal fragmentation is caused by scattered free blocks."** Incorrect. Internal fragmentation is slack inside allocated blocks; scattered free blocks are external fragmentation.

**"Buddy allocators have no fragmentation."** Incorrect. Buddy systems support structured splitting/merging, yet rounding up to size tiers causes internal fragmentation.

**"Freeing a block makes the OS reclaim RAM immediately."** Not necessarily. Blocks may merely return to the allocator or thread cache; the allocator may hold regions for reuse.

**"Paging completely eliminates external fragmentation."** Incorrect. Paging removes contiguous physical RAM needs for most ordinary accesses, yet heap allocators and certain contiguous frame requests can still fragment.

## 16. Self-Check

**Question 1.** An application requests 29 bytes yet the allocator grants a 32-byte block. How many internal slack bytes exist in this simplified example?

**Answer:** 3 bytes, excluding any external headers or metadata outside the block.

**Question 2.** An arena has 80 MB of total free space yet the largest free block is 12 MB. Is a request for a contiguous 20 MB block guaranteed to succeed?

**Answer:** No. Total free space exceeds the request, yet the largest block is smaller than 20 MB; coalescing, compaction, or another suitable region is needed.

**Question 3.** Two free blocks of 16 MB and 24 MB are separated by an in-use block. Can they coalesce directly into 40 MB?

**Answer:** No. They are not adjacent; the in-use block prevents direct merging.

**Question 4.** An allocator defers coalescing to reuse small blocks faster. Is this always a bug?

**Answer:** No. It is a performance trade-off. However, when a large block is needed, the allocator may have to trigger coalescing or may struggle if blocks have not returned to the shared region.

**Question 5.** Why can a buddy allocator have internal fragmentation?

**Answer:** Because requests are rounded up to the matching block tier, usually powers of two; unused space inside the granted block is internal slack.

**Question 6.** A process calls free yet RSS does not drop immediately. How can this be explained?

**Answer:** Blocks may simply return to the allocator for reuse; arenas, caches, or pages remain resident. Freeing at the application level does not necessarily return pages immediately to the OS.

**Key takeaway:** **Internal fragmentation** is slack inside allocated blocks; **external fragmentation** is free space split into disjoint regions causing a shortage of sufficiently large contiguous blocks. **Splitting** divides large blocks for smaller allocations; **coalescing** merges adjacent free blocks; **compaction** relocates live data to consolidate free space. Sound evaluation requires inspecting requested size, allocated blocks, total free space, largest block, and object lifetimes in the runtime of programs/software in general.
