# Size, Alignment, Metadata, and Per-Allocation Overhead

When a program requests memory, it usually specifies only how many bytes it needs and sometimes how it must be aligned. The *allocator* must locate a suitable region, record that the region is in use, ensure the address satisfies requirements, and manage later reclamation. Therefore, **the number of bytes the program requests is not necessarily equal to the number of bytes the allocator must set aside**.

Each allocation can incur overhead for metadata, alignment, size rounding, management-structure updates, cross-thread synchronization, and cache usage. Across millions of small objects, seemingly tiny per-allocation costs can become a significant share of total memory and execution time.

Within the **RUNTIME_FUNDAMENTALS** module, this material explains the runtime of programs and software in general, independent of any specific programming language. Examples use allocators and memory regions conceptually; exact API names or rules vary by operating system, runtime, architecture, and allocator.

## 1. What Does an Allocation Request Actually Ask For?

### 1.1. Requested Size vs. Actual Size

When a component requests an allocation, basic parameters usually include:

- **Requested size:** number of data bytes the caller intends to use.
- **Alignment requirement:** starting-address alignment constraint for the data region, if any.
- **Lifetime expectation:** how long the memory needs to persist or when it will be reclaimed, per application management conventions.
- **Allocation properties:** additional attributes such as whether the memory can be shared, DMA-capable, zero-initialized, or of a special memory type.

The allocator must find a block meeting these conditions. The managed block may be larger than the requested size due to metadata, alignment, and size-class rules.

### 1.2. Four Quantities to Distinguish

| Quantity | Meaning |
|---|---|
| **Requested bytes** | Number of bytes the program asked for and intends to use. |
| **Usable payload / usable size** | Payload capacity the allocator actually permits the caller to use inside the allocated block. May exceed requested size due to rounding. |
| **Allocated block size** | Block size managed by the allocator, potentially including headers, padding, footers, or inline metadata. |
| **Reserved / committed / resident memory** | Memory tiers the allocator or OS has set aside, backed/committed, or currently holds in RAM. These quantities are not synonymous. |

For example, a program requests 13 bytes. The allocator might set aside a 48-byte block containing metadata and padding; or it might take a 16-byte slot from a pre-reserved large page. The OS may have granted the allocator that entire page beforehand, so the 13-byte allocation does not necessarily trigger a new memory request to the OS.

### 1.3. Diagram of a Block with Accompanying Metadata

An illustrative design may place metadata immediately before the payload:

~~~text
Allocator-managed block
┌────────────────┬──────────────────────┬──────────────┐
│ Header         │ Payload              │ Padding /    │
│ size, flags,   │ bytes the caller is  │ aux metadata │
│ state...       │ permitted to use     │ if any       │
└────────────────┴──────────────────────┴──────────────┘
                  ▲
                  Address returned to caller
~~~

This is not a mandatory layout. Metadata may reside at the end of the block, in a side table, bitmap, per-page management structure, or a combination of approaches. What matters is that the allocator has enough information to know where the block belongs, its size, whether it is in use or free, and how it can be reclaimed.

## 2. Memory Alignment

### 2.1. What Is Alignment?

**Alignment** is the requirement that a data region's address lie on a boundary divisible by a specific value. With 8-byte alignment, starting addresses can be 0x1000, 0x1008, 0x1010... but not 0x1003.

Alignment requirements stem from several reasons:

- Certain CPU instructions or data types are accessed more efficiently when addresses are aligned.
- Some architectures require alignment for certain access types; misaligned accesses may be rejected or require multiple operations.
- SIMD/vector instructions may have specific alignment requirements or achieve better performance on aligned data.
- DMA and peripheral devices may require addresses or sizes to be multiples of certain values.
- Data structures shared across components must follow an ABI or binary format specifying alignment.

Not every misaligned access causes a fault. Handling depends on the CPU, instruction type, memory region, and device interface.

### 2.2. Starting Address and Region Size Are Separate Concerns

Having an aligned starting address does not mean every element inside automatically has proper alignment. Conversely, if each element's size is not a multiple of its alignment, subsequent elements may need padding.

For example, a structure containing:

~~~text
byte       : 1 byte
integer64  : 8 bytes, alignment 8
byte       : 1 byte
~~~

If fields are placed contiguously without padding, the `integer64` field could start at an address not divisible by 8. The runtime or ABI may require the compiler to insert padding between fields to preserve alignment.

### 2.3. Alignment Rounding-Up Formula

For positive alignment \(A\) and assuming size is rounded up to a multiple of \(A\):

\[
\operatorname{align\_up}(n,A)
= \left\lceil \frac{n}{A} \right\rceil \times A
\]

When \(A\) is a power of two, a common calculation on unsigned integers is:

~~~text
align_up(n, A) = (n + A - 1) & ~(A - 1)
~~~

The bitwise formula above holds only when `A` is a power of two and the addition does not overflow. When processing sizes from external inputs, overflow must be checked before adding the rounding term.

Example with 16-byte alignment:

| Input Size | Rounded Size |
|---:|---:|
| 1 byte | 16 bytes |
| 13 bytes | 16 bytes |
| 16 bytes | 16 bytes |
| 17 bytes | 32 bytes |
| 31 bytes | 32 bytes |
| 32 bytes | 32 bytes |

The difference between reserved size and requested payload size can become **internal fragmentation**.

### 2.4. Payload Alignment Can Affect the Header

If a block begins at an A-aligned address yet has a 12-byte header, the payload immediately following the header may no longer be A-aligned. The allocator can:

- Make the header an appropriate size.
- Insert padding between the header and payload.
- Store metadata elsewhere.
- Return an aligned address and store an offset to locate metadata upon release.

Therefore, one cannot merely round up the payload size while ignoring header placement. The allocator must ensure the **returned address** meets the alignment requested by the caller.

### 2.5. Over-Alignment

Some data requires larger alignment than usual, such as vector regions, DMA buffers, or device-shared structures. The allocator may then need to find a suitable offset inside a larger block and record extra information to reclaim the original block.

Over-alignment can increase padding and fragmentation. Large alignments should be requested only for clear technical reasons; over-aligning every small object can significantly increase wasted memory.

## 3. Per-Allocation Metadata

### 3.1. Why Does an Allocator Need Metadata?

An allocator must distinguish memory regions and manage their lifetimes. Metadata can record:

- Block size or size class.
- Allocated vs. free status.
- Which allocator, arena, or pool owns the block.
- Links to previous/next blocks or free lists.
- Alignment or offset needed to locate the original block.
- Guard flags, checksums, canaries, or diagnostic info.
- Statistics, allocation counts, or call sites in debug mode.

Without metadata or an equivalent mechanism, an allocator cannot easily determine which regions can be reclaimed, merged, reused, or checked for invalid frees.

### 3.2. Inline Metadata vs. Side Metadata

There are two common organizational approaches:

| Organization | Description | Trade-offs |
|---|---|---|
| **Inline metadata** | Metadata resides inside or adjacent to the allocated block, such as a header right before the payload | Easy to find block info from payload address; increases block size and can be corrupted by payload buffer overflows |
| **Side metadata** | Metadata resides in a separate structure, such as bitmaps or page/slot descriptor tables | Can reduce per-small-block overhead; requires address-to-metadata lookup and auxiliary structure management |

An allocator may use both. For example, page metadata describes the size class and page state, a bitmap tracks which slots are in use, while certain large blocks carry dedicated headers.

### 3.3. Headers, Footers, and Boundary Tags

In allocators managing variable-sized blocks, metadata may be placed at the start and/or end of a block:

~~~text
Block A                         Block B
┌──────────┬───────────┬───────┐┌──────────┬───────────┬───────┐
│ Header A │ Payload A │Footer ││ Header B │ Payload B │Footer │
└──────────┴───────────┴───────┘└──────────┴───────────┴───────┘
  size/state                  size/state
~~~

**Boundary tags** store information at block boundaries so the allocator can locate neighboring blocks and merge free blocks. When freeing a block, the allocator can check whether the preceding/following blocks are free and coalesce them into a larger region.

A footer is not mandatory on every block. Some designs store the previous block's status inside the next block's header or use other structures to cut overhead.

### 3.4. Free-List Metadata

When a block is freed, its payload no longer belongs to the caller. The allocator can repurpose part of that region to store pointers for a free list:

~~~text
Free list
  head
   │
   ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│ Free block A  │───►│ Free block B  │───►│ Free block C  │
│ next pointer  │    │ next pointer  │    │ next pointer  │
└───────────────┘    └───────────────┘    └───────────────┘
~~~

This is one reason a free block can carry different metadata than an in-use block. Some allocators use singly linked lists, doubly linked lists, balanced trees, bitmaps, or size-class-specific structures.

### 3.5. Metadata for Protection and Diagnostics

An allocator may add:

- **Canary/guard values:** check values to detect overflows or metadata corruption.
- **Redzones:** buffer zones placed around payloads to detect out-of-bounds accesses.
- **Poison patterns:** writing special patterns into freed regions to aid use-after-free detection.
- **Allocation stack traces:** recording allocation call sites in debug mode.
- **Quarantine:** delaying reuse of freed blocks to increase detection of use-after-free bugs.

These features aid diagnostics or improve safety, but increase memory and processing overhead. They are typically enabled via debug, testing, or hardening configurations, not necessarily in every production build.

## 4. Actual Cost of an Allocation

### 4.1. Conceptual Formula

For an allocator using inline metadata, block size can be visualized as:

\[
B = \operatorname{align\_up}(H + N + F, A)
\]

Where:

- \(N\): requested payload size.
- \(H\): metadata at the start of the block.
- \(F\): metadata at the end of the block or needed suffix.
- \(A\): block alignment.
- \(B\): block size the allocator must reserve.

This is only a simplified model. An allocator using size classes may round the payload to the nearest size class; a slab-style allocator may place metadata at the page level; a large-block allocator may request extra pages from the OS. There is no single universal formula for every implementation.

### 4.2. Quantitative Example

Suppose an illustrative allocator has:

- Requested payload \(N = 13\) bytes.
- Header \(H = 16\) bytes.
- Footer \(F = 8\) bytes.
- Alignment \(A = 16\) bytes.

Then:

\[
B = \operatorname{align\_up}(16 + 13 + 8, 16)
= \operatorname{align\_up}(37,16)
= 48\text{ bytes}
\]

The 48-byte breakdown can be visualized as:

| Component | Size |
|---|---:|
| Header | 16 bytes |
| Caller-requested payload | 13 bytes |
| Footer | 8 bytes |
| Padding to reach 48-byte block size | 11 bytes |
| **Total block** | **48 bytes** |

In this example, the caller requests 13 bytes while the allocator manages 48 bytes. Overhead and padding total 35 bytes. The overhead-to-payload ratio is \(35/13 \approx 269\%\). This example is intentionally constructed to illustrate the calculation, **not figures from a specific popular allocator or platform**.

### 4.3. CPU Cost

An allocation may require:

- Finding a suitable block or slot.
- Consulting a size class or free list.
- Updating bitmaps, headers, footers, or statistics structures.
- Acquiring locks or executing atomic operations if multiple threads share the allocator.
- Requesting additional memory regions from the OS when the current pool is insufficient.
- Initializing/zeroing the memory region if required by contract.

A deallocation also has costs: validating the block, updating status, returning it to a free list, coalescing blocks, or returning pages to the system. Consequently, reducing the number of allocation/deallocation calls can matter as much as reducing byte counts.

### 4.4. Cache and Locality Cost

Scattered metadata and dispersed allocations can increase the number of cache lines accessed. Conversely, allocating related objects close together can improve locality: data frequently used together resides close together in memory.

However, placing data too tightly together can also cause false sharing when multiple threads write to distinct data sharing the same cache line. Some systems require cache-line padding or alignment for concurrently updated data.

### 4.5. Synchronization Cost in Multi-Threaded Allocation

An allocator using shared structures may need locks to prevent two threads from allocating the same block or updating a free list concurrently. As thread count rises, lock contention can drive up allocation cost.

To reduce contention, an allocator may use:

- Per-thread arenas or local heaps.
- Per-thread caches of small blocks.
- Separate free lists per size class.
- Lock-free or atomic structures on certain paths.
- Mechanisms to transfer or batch blocks across threads.

These methods reduce contention in certain workloads, but can increase retained memory, create cross-arena fragmentation, or complicate freeing from another thread.

## 5. Size Classes, Pools, and Slabs

### 5.1. Size Classes

An allocator can partition sizes into *size classes*, such as 16, 32, 48, 64, 80, 96 bytes... When a caller requests 37 bytes, the allocator can serve a slot from the 48-byte class.

~~~text
Requested size = 37 bytes

Size classes:
16 | 32 | 48 | 64 | 80 | 96 ...
              ▲
              └── chosen slot

Payload capacity = 48 bytes (illustrative)
Internal waste   = 11 bytes
~~~

Size classes help the allocator locate slots quickly and manage small blocks efficiently. In return, the payload may not utilize the full slot capacity. The difference between requested size and allocated slot size is a form of internal fragmentation.

There is no universal size-class table. Some allocators use evenly spaced classes, exponential spacing, or combinations across size ranges.

### 5.2. Pool Allocator

A **pool allocator** pre-manages a memory region dedicated to objects of the same size or type. Allocation typically only takes a free slot; deallocation returns the slot to the pool.

Advantages:

- Allocation/deallocation operations can be fast and predictable.
- Metadata can be compactly kept in a bitmap or small structure.
- Reduces external fragmentation when slots are uniform in size.
- Can cap object counts for predictable resource usage.

Limitations:

- Slot size must be chosen appropriately.
- Slots larger than needed cause internal waste.
- A pool can run out of slots even when free memory exists in other pools.
- Requires managing pool lifetimes and handling invalid frees.

### 5.3. Slab Allocator

A **slab allocator** typically organizes one or more pages into slabs holding multiple slots for a single object type or size class. Metadata may be managed at the slab level, via bitmaps, or via similar structures.

~~~text
A slab (illustrative)
┌────────┬────────┬────────┬────────┬────────┬────────┐
│ Slot 0 │ Slot 1 │ Slot 2 │ Slot 3 │ Slot 4 │ Slot 5 │
│ used   │ free   │ used   │ used   │ free   │ used   │
└────────┴────────┴────────┴────────┴────────┴────────┘
      Bitmap / metadata tracking used slots
~~~

Slabs facilitate reusing objects of the same type and can reduce per-object metadata overhead. When all slots in a slab are free, the allocator can reuse the slab or return pages to a higher memory-management layer.

### 5.4. Bump Allocator and Arena

A **bump allocator** allocates by advancing a cursor to the next free space, usually with alignment. It is very fast because no free-block search is needed. However, reclaiming individual objects may not be supported; typically the entire arena is reclaimed or reset at a lifetime boundary.

~~~text
Initial arena
┌──────────────────────────────────────────┐
│                                          │
└──────────────────────────────────────────┘

After several allocations
┌──────────┬──────────┬────────────┬────────┐
│ Object A │ Object B │ Object C   │ free   │
└──────────┴──────────┴────────────┴────────┘
                                      ▲
                                      bump pointer
~~~

Arenas suit cases where many objects are created in the same phase and can be reclaimed together. If arbitrary individual object deletion is required, a different allocator may be more appropriate.

## 6. Memory Fragmentation

### 6.1. Internal Fragmentation

**Internal fragmentation** is capacity inside an allocated block or unit that is not used by the payload. Causes may include:

- Rounding up to a size class.
- Padding for alignment.
- Headers/footers or redzones inside the block.
- Allocating in fixed-size pages or slots.

For example, a 33-byte request given a 48-byte slot has 15 bytes of payload-capacity difference if the entire 48 bytes are dedicated to payload slots. If metadata also resides within the slot, actual usable capacity can be lower.

### 6.2. External Fragmentation

**External fragmentation** occurs when total free capacity is large enough, yet split into many non-contiguous pieces, failing to satisfy a request requiring a contiguous block larger than any single piece.

~~~text
Interleaved free and used memory
┌──────┬──────┬──────┬──────┬──────┬──────┐
│ free │ used │ free │ used │ free │ used │
└──────┴──────┴──────┴──────┴──────┴──────┘

Total free space may be large enough,
but no single contiguous span is big enough.
~~~

An allocator can coalesce adjacent free blocks, use a buddy system, relocate objects in runtimes that support it, or pick size classes/pools to reduce fragmentation. Not every allocator can move payloads arbitrarily because callers may hold direct addresses.

### 6.3. Page-Level and Arena-Level Fragmentation

An allocator may retain pages or arenas to serve future allocations. Even when many slots inside are free, a page may not yet be returned to the OS if a single slot remains in use or if retention policies keep it for reuse.

Thus, memory retained by the process may exceed total live payloads. This is not necessarily a leak; it may be allocator caching to avoid repeatedly requesting and returning pages.

## 7. From a Small Allocation to OS Memory

### 7.1. Not Every Allocation Calls the OS

Allocators typically request larger regions from the operating system or firmware and subdivide them to serve many requests:

~~~text
OS grants large region / pages
              │
              ▼
          Allocator
              │
      ┌───────┼────────┐
      ▼       ▼        ▼
    Slot A  Slot B   Slot C
      │       │        │
      ▼       ▼        ▼
  App Obj   App Obj  App Obj
~~~

A small request may simply pull a slot from an existing region. Only when the arena or pool runs out of space does the allocator request more memory from the underlying layer. The specific mechanism may be a system call, kernel page allocator, pre-reserved static region, or firmware allocation service.

### 7.2. Reserved, Committed, and Resident

These concepts are often confused:

- **Reserved address space:** an address range set aside or marked for use, without necessarily having corresponding physical RAM.
- **Committed memory:** the system promises suitable backing for the memory region per the OS management model; definitions vary by platform.
- **Resident memory:** content currently present in physical RAM.

A region may be reserved without being resident. Demand paging may bring pages into RAM only when accessed. Thus, the region size held by the allocator, committed capacity, and process resident set can all differ.

### 7.3. Multi-Layer Allocation and Reclamation

~~~text
Application requests 40 bytes
          │
          ▼
Allocator picks 48-byte slot in existing arena
          │
          ▼
Returns payload address to application

Application frees
          │
          ▼
Slot returns to free list / bitmap
          │
          ▼
Page may stay with allocator for reuse
          │
          ▼
When eligible, allocator returns page
to underlying memory-management layer
~~~

This explains why calling a free operation does not necessarily cause OS-reported RAM usage to drop immediately. Memory may remain cached in the allocator or pages may not yet meet return criteria.

## 8. Initialization and Zeroing Costs

### 8.1. Allocation Does Not Automatically Mean Cleared Data

An allocator may provide uninitialized memory, meaning old contents or undefined values per API contract. The caller must write data before reading.

Some allocation requests guarantee zero-initialization. In that case, the runtime or OS must ensure observed bytes are zero before returning or before allowing access.

Zeroing may require writing the entire region, creating cost proportional to allocation size. Some systems leverage pre-zeroed pages or lazy-zeroing mechanisms to defer work until pages are touched.

### 8.2. Zeroing and Security

Sensitive data left over from another process or object must not be exposed to a new consumer. When reusing memory, the allocator or OS may need to clear regions per security policy.

However, zeroing does not replace lifetime management. If a program still holds a reference to a freed block, data can still be read or overwritten improperly even if the allocator cleared contents at some point.

### 8.3. Cost of Zeroing

When a large region must be cleared, time generally scales with the amount of data written, though hardware may optimize with special instructions or mechanisms. Allocating a zeroed region can initially appear fast if it only maps a shared zero page, yet the first write may trigger copy-on-write or private page allocation.

Therefore, measure allocation time, first-touch time, and data-write time together rather than measuring only the allocator call itself.

## 9. Size and Alignment Safety

### 9.1. Integer Overflow When Computing Size

A dangerous bug is computing total size using overflowing multiplication or addition:

~~~text
total = count * element_size
total = total + header_size
~~~

If `count * element_size` exceeds the numeric type limit, the result can wrap around to a smaller number than intended. The allocator then provides an undersized region while the program writes for the original size, causing an out-of-bounds write.

Before allocating an array or composite block, verify:

- Whether `count` is within bounds.
- Whether `count * element_size` overflows.
- Whether adding metadata and padding overflows.
- Whether the final size exceeds allocator or platform limits.

### 9.2. Alignment Calculation Can Also Overflow

The rounding formula `n + A - 1` can overflow before division or bitmasking. Therefore, check `n <= MAX - (A - 1)` beforehand while verifying that `A` is valid.

### 9.3. Allocation Failure

An allocator may fail to find a suitable region due to:

- Out of memory or exceeding process limits.
- No contiguous block large enough.
- Alignment too large or unsupported.
- Fixed pool/queue out of slots.
- Resource policy denying further allocation.

The caller must handle failure explicitly. One should not assume an allocation always succeeds merely because a smaller one succeeded earlier.

### 9.4. Zero-Size Allocation

A 0-byte allocation request has API- and platform-dependent behavior. Some return a special value, some return an address that can be freed without permitting payload access, or follow other rules. Do not assume a 0-byte region can hold data.

## 10. Measuring Allocation Costs

### 10.1. Metrics to Measure

| Metric | Meaning |
|---|---|
| Requested bytes | Total payload requested by the caller |
| Allocated bytes | Total blocks or slots reserved by the allocator |
| Metadata bytes | Capacity used for headers, footers, bitmaps, or management tables |
| Padding / size-class waste | Capacity due to alignment or size rounding |
| Peak live bytes | Highest live payload or block volume during the measurement period |
| Reserved / committed bytes | Capacity held or committed by the allocator or OS |
| Resident bytes | Capacity currently in physical RAM |
| Allocation rate | Number of allocations per unit time |
| Allocation latency | Time for a single allocation |
| Free latency | Time for a single deallocation |
| Fragmentation | Capacity unusable for current demands |

Tools may define metrics slightly differently. When comparing, clarify whether they measure payloads, blocks, pages, virtual regions, or resident RAM.

### 10.2. Microbenchmarks Can Mislead

Measuring a loop that only allocates and frees same-sized blocks can cause the allocator to reuse the exact same few slots. Results may not represent applications with diverse sizes, lifetimes, and access threads.

A useful benchmark should model:

- Realistic size distributions.
- Allocation/free ratios.
- Object lifetimes.
- Concurrency levels across threads.
- Post-allocation data access patterns.
- Memory pressure and conditions where the allocator must request additional pages.

Measure throughput, average latency, and high percentiles (p95/p99) when the application is latency-sensitive. Looking only at averages can miss slow allocations when the allocator expands arenas or handles contention.

## 11. Ways to Reduce Allocation Overhead

### 11.1. Reduce Many Small Separate Allocations

If many objects share the same lifetime, allocate one large region and subdivide it or use an arena/pool. This reduces trips through the general allocator.

For example, instead of separately allocating 1,000 temporary records, a program can use one arena for the whole processing batch and reset the arena when finished. This fits when records can be reclaimed together.

### 11.2. Choose Suitable Size Classes or Pools

Objects of fixed or similar sizes can be managed via pools/slabs. Balance slot sizes so payload waste is low without creating too many small pools that cannot share capacity across each other.

### 11.3. Co-locate Related Data

Some structures can store multiple data parts in the same block or contiguous region. Co-location can reduce metadata and improve locality, provided ownership and lifetime boundaries remain clear.

### 11.4. Reuse Buffers

If a buffer can be safely reused across tasks, reuse reduces allocation/deallocation pressure. Clear or overwrite old data appropriately, avoid retaining references after handing the buffer to another task, and avoid concurrent sharing without synchronization.

### 11.5. Avoid Over-Alignment and Holding Resources Too Long

Request large alignment only when needed, and reclaim regions when lifetimes end. Keeping many free blocks in an arena speeds reuse, but also increases resident memory. Choose policies based on actual load and memory limits.

### 11.6. Do Not Optimize Solely by Byte Count

An allocator with slightly more metadata that reduces contention and improves locality can be faster in multi-threaded workloads. Conversely, an allocator with low overhead that searches slowly or causes fragmentation can perform worse overall.

Consider simultaneously:

- Payload capacity and overhead.
- Allocation/free latency.
- Throughput under concurrent load.
- Locality and cache behavior.
- Predictability of resource bounds.
- Safety and fault diagnosability.

## 12. Comprehensive Example: Many Small Objects in a Service

Suppose a service handles each request by creating:

- 1 request descriptor object, 40 bytes.
- 8 intermediate result objects, 24 bytes each.
- 1 data buffer, 700 bytes.

Total requested payload per request:

\[
40 + 8 \times 24 + 700 = 932\text{ bytes}
\]

If each allocation requires a header and size-class rounding, total block capacity reserved by the allocator can be noticeably higher. With 10,000 concurrent live requests, payloads alone amount to:

\[
932 \times 10\,000 = 9\,320\,000\text{ bytes}
\]

This figure excludes metadata, padding, partially used pages, retained buffers, and other runtime regions.

### 12.1. Individual Object Allocation

~~~text
Each request:
  allocate request object
  allocate 8 result objects
  allocate data buffer
  ...
  free objects upon completion
~~~

The advantage is flexible per-object lifetime. The cost is many allocator calls, higher metadata, and potential fragmentation if objects are freed in different orders.

### 12.2. Per-Request Arena

~~~text
When request starts:
  create or acquire arena

During processing:
  bump allocate request data
  bump allocate result data
  bump allocate temporary buffer

When request finishes:
  reset or return arena to pool
~~~

An arena can reduce individual management operations and clarify lifetimes if all objects end with the request. However, if an object needs to outlive the request, it cannot remain inside an arena about to be reset; ownership must be transferred or it must be allocated in a longer-lived region.

### 12.3. Measure Before Deciding

To choose an organization, measure:

- Allocations/frees per request.
- Requested bytes vs. allocated bytes.
- Allocator time vs. business-logic time.
- Peak memory under high concurrent requests.
- Pages/arenas retained after load drops.
- Impact on p95/p99 latency.

If the allocator accounts for only a tiny fraction of time and memory, structural changes may add complexity without meaningful gains. If allocation rates are high and metadata/padding are large, pools or arenas may be appropriate improvements.

## 13. Self-Check Questions

**Question 1.** Does requested size always equal allocated block size?

**Answer:** No. A block may include metadata, padding, and capacity rounded up to an alignment or size class.

**Question 2.** Why is alignment needed?

**Answer:** To satisfy access rules of the CPU, ABI, SIMD, DMA, or devices. Alignment can affect both payload addresses and internal field layouts of structures.

**Question 3.** What is allocator metadata used for?

**Answer:** Recording size, status, block links, owner/arena, and information needed to locate, reclaim, reuse, or validate blocks.

**Question 4.** How do inline metadata and side metadata differ?

**Answer:** Inline metadata sits inside or adjacent to the block; side metadata sits in a separate management structure such as a bitmap or page descriptor table. Each trades off overhead against lookup cost.

**Question 5.** How does internal fragmentation differ from external fragmentation?

**Answer:** Internal fragmentation is space allocated inside a block yet unused by the payload; external fragmentation is free space split into small pieces with no contiguous span fitting a contiguous block request.

**Question 6.** Does a 32-byte allocation always call the operating system?

**Answer:** No. The allocator usually takes a slot from a pre-allocated arena or page; only when suitable space is lacking must it request more from the layer below.

**Question 7.** Why does freeing a block not necessarily reduce resident RAM immediately?

**Answer:** The block may return to a free list for reuse; pages/arenas remain held by the allocator and have not yet been returned to the OS.

**Question 8.** What error can occur in the alignment rounding formula?

**Answer:** Adding the rounding offset can overflow; validate alignment and check bounds before computing.

**Question 9.** When is an arena suitable?

**Answer:** When many objects have nearly identical lifetimes and can be reclaimed together. If an object must outlive the arena, its lifetime must be separated or ownership transferred.

**Question 10.** Why should first memory touch after allocation also be measured?

**Answer:** Because zeroing, demand paging, copy-on-write, or frame allocation can be deferred until first access. Measuring only the allocation call can miss that cost.

## 14. Key Takeaways

The size requested by the caller is only the starting point. The allocator must also satisfy **alignment**, manage **metadata**, round to a **size class** or allocation unit, update management structures, and potentially request additional memory from the OS. Consequently, requested bytes, usable payload, allocated block, reserved memory, and resident memory are distinct quantities.

Metadata lets the allocator locate and reclaim blocks; alignment and padding satisfy hardware/ABI rules yet can create internal fragmentation; size classes, pools, slabs, and arenas trade management schemes to balance speed, capacity, and lifetime. Under multi-threaded allocation, synchronization and locality also affect cost.

There is no single fixed overhead figure for every allocation. Accurate evaluation requires measuring under real workloads, distinguishing payloads from blocks and system-held memory, and examining allocation time, deallocation time, and first-use time together. This is the general view of allocation overhead in the runtime of programs and software in general.
