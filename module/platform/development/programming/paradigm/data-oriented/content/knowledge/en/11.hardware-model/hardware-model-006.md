# Virtual Addresses, Memory Pages, and the Role of the TLB

In **DATA_ORIENTED_PROGRAMMING**, performance depends not only on the number of arithmetic operations but also on how data is placed in memory and how the CPU accesses it. When a program reads an array element, the CPU does not necessarily use a physical RAM address directly: most modern operating systems and processors provide **virtual memory**, divide the address space into **pages**, and use a **TLB** to accelerate address translation. Understanding this mechanism helps explain why two algorithms with the same computational complexity can still differ significantly in execution time.

This lesson belongs to the **Hardware Model** chapter in the **DATA_ORIENTED_PROGRAMMING** module: expressing data contracts and ownership clearly, reducing unnecessary mutable state, separating processing from data representation, and evaluating memory layout, locality, ECS, batch processing, and SIMD with real measurements. The focus here is how **virtual address → page → page table → TLB → physical address** connects to those data design decisions.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish a process's **virtual address**, **physical address**, **page frame**, and **memory page**.
- Split an address into a **virtual page number (VPN)** and a **page offset**, performing calculations with an illustrative page size.
- Explain the **page table** and the role of the **MMU (Memory Management Unit)** in mapping and access protection.
- Describe the **TLB (Translation Lookaside Buffer)** as a cache for address translation information, and distinguish **TLB miss**, **cache miss**, and **page fault**.
- Explain why sequential access, large-stride jumps, random access, and *working set* size can affect the TLB.
- Evaluate solutions such as batching, improving locality, contiguous indices, large pages, and AoS/SoA layouts in real contexts, rather than claiming one organization is always faster.

## 2. Why Do Virtual Addresses Exist?

A program sees a coherent logical address space comprising code, stack, heap, and memory-mapped file regions. It generally does not need to know the physical location of every byte in RAM. A **virtual address** is the address the CPU uses within the context of an address space; the operating system and hardware manage the mapping to physical pages or to an unmapped state.

For example, two processes can both use the numeric virtual address `0x1000` while mapping to different physical pages. One process cannot arbitrarily read another process's private memory simply by knowing the same virtual address; **access permissions** are enforced according to mapping configuration and system protection mechanisms.

Key benefits:

1. **Isolation and protection:** pages can have read, write, execute, or no-access permissions; details depend on architecture and OS.
2. **Flexible placement:** a contiguous virtual address range does not have to be backed by contiguous physical frames; the OS can place physical pages independently.
3. **Controlled sharing:** multiple processes can map the same physical region when permitted by OS protocols, such as shared libraries or shared memory mappings.
4. **Demand-based memory management:** an address range can be reserved first and backed by physical pages only when accessed; some systems can also move page contents to secondary storage under memory management policies.

**Not every virtual address has a valid physical page at all times.** Accessing an unmapped address, violating permissions, or needing the OS to allocate or restore a page can trigger a **page fault**. Depending on the cause, the OS may resolve it and resume the instruction, or raise an error to the program.

## 3. Memory Pages and Page Frames: Dividing the Address Space

Imagine the virtual address space divided into fixed-size blocks called **virtual pages**; RAM is viewed as **physical frames** of corresponding size. In this example, we assume each page holds **4 KiB = 4096 bytes**, a common size though **not a universal constant across all platforms or all mappings**.

Given a virtual address `VA` and page size `P`:

```text
VPN    = floor(VA / P)
offset = VA mod P
```

When `P = 4096 = 2^12`, the offset within the page uses the lowest 12 bits of the address. The page table maps `VPN` to a **physical frame number (PFN)**; the physical address can be described as:

```text
PA = PFN × P + offset
```

In a uniform-page-size model, the **offset remains unchanged** when translating from virtual page to physical frame; only the frame selector changes.

### Numeric Example

Suppose an instruction wants to read virtual address `VA = 0x12345`, with page size `0x1000` (4096 bytes):

- `VPN = 0x12` (18 in decimal).
- `offset = 0x345` (837 bytes).
- Assume the page table maps `VPN = 0x12` to `PFN = 0x9A`.
- The corresponding physical address is `PA = 0x9A000 + 0x345 = 0x9A345`.

```text
Virtual address VA  0x12345
                   ┌──────────┬───────────┐
                   │ VPN=0x12 │ off=0x345 │
                   └────┬─────┴─────┬─────┘
                        │           │
                    page table      │ preserved
                        ▼           │
                   PFN=0x9A         │
                        └──────┬────┘
                               ▼
Physical address PA         0x9A345
```

This is an illustrative calculation, **not a real address read from JavaScript or an OS**. On real CPUs, address spaces can use multi-level page tables, multiple page sizes, and additional translation stages under virtualization.

## 4. What Do the Page Table and MMU Do?

The **page table** is the data structure describing page mappings and attributes. The **MMU** is the hardware unit participating in address translation and enforcing permission checks. A mapping entry may hold information such as:

| Information | Meaning | Example |
| --- | --- | --- |
| Virtual page / lookup path | Identifies the accessed virtual address region | Page `VPN = 0x12` |
| Physical page frame | Indicates where data resides if the mapping is valid and resident | `PFN = 0x9A` |
| Valid / present status | Indicates whether the mapping can be used immediately | Present page or requires handling |
| Access permissions | Allows or denies read, write, or execute | Code pages typically do not need write permission |
| Additional attributes | Bits for tracking, management, or architectural policies | Accessed, dirty, memory type attributes... |

A flat page table with one entry for every virtual page would be huge if the address space is wide and sparse. Therefore, many architectures use **multi-level page tables**: each step selects an entry leading to the next level; only the needed portions of the structure must be allocated. Some systems/architectures also support other table models. **Do not infer the number of page-table levels from a programming language's name**; it depends on hardware, addressing mode, and the OS.

Walking a page table to find a mapping can require **multiple memory accesses**. If the CPU had to do this for every load/store instruction, the cost would be enormous. That is why the **TLB** plays such an important role.

## 5. What Is the TLB, What Does It Cache, and How Does It Work?

The **Translation Lookaside Buffer (TLB)** is a small, specialized cache for **address translation information**; it is not a cache holding the entire application data itself. In a simplified model, the TLB stores entries of the form:

```text
(address-space context, VPN, page size) -> (PFN, permissions, attributes)
```

"Context" matters: the same VPN in two processes does not necessarily map to the same PFN. Hardware and the OS use mechanisms such as address-space identifiers (*ASID/PCID*, depending on architecture) and invalidation of stale entries so mappings are not confused across processes.

```mermaid
flowchart TD
    A["CPU generates virtual address"] --> B["Look up TLB by page/context"]
    B -->|"TLB hit"| C["Mapping and permissions available"]
    B -->|"TLB miss"| D["Look up page table<br/>page-table walk"]
    D -->|"Valid mapping"| E["Install translation into TLB"]
    D -->|"No usable mapping<br/>or permission violation"| F["Page fault / exception handling"]
    E --> C
    C --> G["Determine physical address<br/>and perform access"]
```

This is a **conceptual** diagram. On real hardware, data cache lookups and TLB lookups can overlap; TLB levels and *page walk* mechanisms vary by CPU. On many common architectures, hardware walks the page table on a TLB miss while the OS manages the tables; on others, software may handle the miss. Do not assume every CPU follows a strictly sequential path identical to the diagram.

**TLB hit:** a matching translation is already present, avoiding a full page-table lookup just to resolve this mapping. Afterward, the data itself may still need to be located in the caches or RAM.

**TLB miss:** the TLB lacks the needed translation. If the page has a valid mapping, the CPU can perform a *page-table walk*, load the translation, and continue. **A TLB miss is not a page fault**, and still less does it automatically mean reading data from disk.

**Page fault:** an access requires OS or exception handling because mapping state or permissions prevent normal completion along the current translation path. Handled cases may include allocating a new page, copy-on-write, or restoring a page paged out to storage; it may also be a permission violation or invalid address leading to a program error. **Not every page fault requires disk I/O.**

## 6. How Do TLB, Data Cache, and Page Fault Differ?

Three concepts are frequently conflated when describing a program as "memory-slow":

| Mechanism | Primary Unit / Object | Miss or Fault Condition | Consequence |
| --- | --- | --- | --- |
| **TLB** | Virtual page → physical frame translation (with context/permissions) | No matching translation in the TLB | Requires a page-table walk or appropriate handler |
| **CPU data cache** | Cache line holding data and metadata | Requested data line is absent from the queried cache level | Searches lower cache levels or memory |
| **Page fault** | Page mapping and protection status | Access cannot complete normally under current mapping/permissions | Requires exception handling; may resume or fail |

For instance, a program scans a large array sequentially. The TLB may **hit** across many elements within the same page, while the CPU data cache still **misses** when moving to a new cache line. Conversely, touching a new page can cause a **TLB miss** while data at another address remains cached. Address translation and data lookup interact at the microarchitectural level, yet they solve **two different kinds of information**.

We must also distinguish:

- **TLB miss without page fault:** the translation exists in the page table and the physical page is resident.
- **Minor page fault** (in OS terminology): the OS resolves it without fetching page contents from a storage device, such as allocating a fresh page or wiring up an existing mapping.
- **Major page fault** (in common OS usage): requires I/O to retrieve page contents from storage. Exact accounting details vary across operating systems.
- **Protection fault:** the page is mapped, but the access (such as writing to a read-only region) is forbidden; this is not a "cache miss" error.

A measurement recording only **cache miss counts** cannot prove a TLB bottleneck; a measurement counting only **page faults** does not capture all address-translation overhead either.

## 7. TLB Reach: How Much Data Can Be Mapped Simultaneously?

A simple estimate is **TLB reach**: the memory span that the TLB entries under consideration can cover if each entry uses the same page size. Model formula:

```text
TLB reach = number of translation entries × page size
```

Suppose an illustrative data TLB has **64 entries**, and each translates a **4 KiB** page:

```text
64 × 4 KiB = 256 KiB
```

With the same 64 entries using **2 MiB** pages:

```text
64 × 2 MiB = 128 MiB
```

These numbers are strictly for **illustrating the calculation**, not guaranteed specifications of your machine. Real CPUs can have multi-level TLBs, entry sets supporting mixed page sizes, *set associativity*, and replacement policies. Consequently, the effective translated span depends on both access patterns and TLB organization; a single multiplication does not accurately predict miss rates.

The **page working set** is the set of pages an execution phase touches frequently. If that phase continuously accesses data spread across more pages than the TLB can effectively hold translations for, the program may walk page tables frequently. Conversely, processing many elements within **the same page before moving to the next** allows the same translation to be reused.

### Example with a Numeric Array

In a `Float64Array`, each element is 8 bytes. **If** we assume the data region starts on a 4096-byte page boundary and consider only the array payload:

- One page holds `4096 / 8 = 512` elements.
- `1,048,576` elements occupy `8,388,608` bytes = **8 MiB** = **2048 pages**.
- Sequentially scanning 512 elements within a page can reuse the page translation and consecutive cache lines.
- Stepping through indices `512` elements apart jumps roughly **one page** per step; if an access loop cycles repeatedly across thousands of pages, TLB pressure may increase.

In real programs, the payload start may **not align to a page boundary**, and the runtime may add management metadata outside the payload. Thus, this is a theoretical model for understanding access patterns, not an actual JavaScript TLB miss count.

## 8. Hands-On Page Calculations in TypeScript

JavaScript and TypeScript do not expose actual virtual/physical addresses of array elements to ordinary application code. Still, we can write a mathematical model over a **simulated** memory region to compute VPNs, offsets, and how many pages an access pattern touches.

### 8.1. Splitting an Address into Page and Offset

Use `bigint` to avoid losing precision when representing addresses larger than `number`'s safe integer range. The following code is an **address simulation** and requires no physical memory access:

```ts
type AddressParts = Readonly<{
  vpn: bigint;
  offset: bigint;
}>;

function splitVirtualAddress(
  virtualAddress: bigint,
  pageSize: bigint
): AddressParts {
  if (virtualAddress < 0n) {
    throw new RangeError("Virtual address must be non-negative");
  }
  if (pageSize <= 0n || (pageSize & (pageSize - 1n)) !== 0n) {
    throw new RangeError("Page size must be a power of 2");
  }
  return {
    vpn: virtualAddress / pageSize,
    offset: virtualAddress % pageSize,
  };
}

const pageSize = 4096n;
const parts = splitVirtualAddress(0x12345n, pageSize);
console.log(parts.vpn.toString(16));    // "12"
console.log(parts.offset.toString(16)); // "345"

const simulatedPfn = 0x9An;
const physicalAddress = simulatedPfn * pageSize + parts.offset;
console.log(physicalAddress.toString(16)); // "9a345"
```

We are only doing integer arithmetic. The mapping `0x12 → 0x9A` is **assumed** available; the code does not read a real page table. In virtualized environments, there can also be an extra translation stage from guest physical addresses to host physical addresses; this example intentionally omits that layer.

### 8.2. Comparing Pages Touched by Two Access Patterns

```ts
function pagesTouched(
  firstAddress: bigint,
  elementSize: bigint,
  indices: readonly number[],
  pageSize: bigint
): bigint[] {
  if (elementSize <= 0n) throw new RangeError("elementSize must be positive");

  const pages = new Set<bigint>();
  for (const index of indices) {
    if (!Number.isSafeInteger(index) || index < 0) {
      throw new RangeError("index must be a non-negative integer");
    }
    const address = firstAddress + BigInt(index) * elementSize;
    pages.add(splitVirtualAddress(address, pageSize).vpn);
  }
  return [...pages].sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
}

// Simulated page-aligned region, 8-byte elements.
const sequential = Array.from({ length: 512 }, (_, i) => i);
const strided = Array.from({ length: 512 }, (_, i) => i * 512);

const pagesSequential = pagesTouched(0n, 8n, sequential, 4096n);
const pagesStrided = pagesTouched(0n, 8n, strided, 4096n);

console.log(pagesSequential.length); // 1 page
console.log(pagesStrided.length);    // 512 pages
```

Both access patterns read **512 elements**, yet in the model above one touches **1 page** and the other touches **512 pages**. This is a difference in **pages touched**, **not a measurement of TLB misses**. A cache or TLB may already hold the translations; moreover, reuse frequency and loop iteration order determine actual pressure.

The model assumes each element is 8 bytes and does not cross a page boundary. When elements are larger or accesses span multiple bytes, counting touched pages must account for the full **accessed byte range**, not just the element's starting address.

## 9. From Hardware Mechanisms to Data Design

**Spatial locality** means accessing nearby addresses within a short time interval; **temporal locality** means re-accessing recently used data. Both ideas benefit data caches **and** TLB translation reuse, though neither guarantees a speedup if the algorithm and runtime are constrained elsewhere.

Consider a collection of sensor readings:

```ts
type Reading = Readonly<{
  sensorId: string;
  temperature: number;
  humidity: number;
  timestampMs: number;
}>;

// AoS: each element is an object containing all fields.
const readings: readonly Reading[] = [
  { sensorId: "S-1", temperature: 21.5, humidity: 65, timestampMs: 1 },
  { sensorId: "S-2", temperature: 22.0, humidity: 61, timestampMs: 2 },
];

// SoA: group frequently scanned numeric columns separately.
const temperatures = new Float64Array([21.5, 22.0]);
```

If a processing step only computes average temperature across millions of records, a `Float64Array` column has a contiguous numeric payload, often improving cache usage, avoiding unrelated object reads, and stepping sequentially through fewer memory regions. A JavaScript array of objects may consist of references to scattered objects; **never assume** all fields of all objects sit contiguously in array order.

However, **SoA does not automatically reduce the number of pages used in every task**. If each operation needs `sensorId`, `humidity`, `temperature`, and `timestampMs` together, scanning multiple columns may increase the number of cache lines or pages touched. Converting AoS → SoA also incurs allocation and copy overhead. Design must be grounded in **the genuinely hot operations** and measurements.

### Three Strategies to Distinguish

| Strategy | Potential Effect | Trade-offs and Conditions |
| --- | --- | --- |
| **Sequential scans, blocked processing (*blocking/tiling*)** | Increases reuse of data and translations for the active region | Block size depends on cache, TLB, algorithm, and parallelism |
| **Field-oriented layout** | Reduces reading unrelated fields; improves loop contiguity | Incurs conversion cost, index synchronization, and can slow other query shapes |
| **Shrinking active page working set** | Can reduce TLB misses under repeated working-set accesses | Avoid shrinking page count at the cost of higher compute or other I/O |

**ECS (Entity Component System).** Many ECS designs store entity components in groups or contiguous arrays so systems scan `Position` and `Velocity` faster. This is a way of choosing memory layout around operations. Benefits may come from caches and reduced scattered accesses, **not just from the TLB**. If a system continually follows pointers to objects on other pages, TLB/cache costs can rise depending on working-set size.

**Batch processing.** When processing a batch, related records can be grouped and thoroughly processed within the same block before moving to the next. Yet if data is shared/mutable across workers, ownership contracts or synchronization are still needed; better locality does not replace data safety.

**SIMD.** Vector operations on contiguous numeric arrays can reduce per-element overhead when supported by the execution engine. SIMD and the TLB solve different problems: SIMD performs multiple operations with fewer instructions, whereas the TLB reduces address-translation overhead. A SIMD loop can still be slow if it continually accesses data on scattered pages.

## 10. Do Huge Pages Solve All TLB Misses?

Many systems support **pages larger than the base page size**, such as 2 MiB instead of 4 KiB on certain x86-64 configurations. For the same data volume, larger pages can **reduce the number of page translations needed** and expand TLB coverage. This is particularly worth considering when working over a large, frequently accessed memory region.

However, huge pages carry costs and conditions:

- They can cause **internal memory waste within a page** when allocations are small or fragmented, limiting partial allocation/reclamation.
- The OS, runtime, privilege configuration, and allocator determine whether huge pages are actually used; applications do not always control this directly.
- Allocating, reclaiming, migrating, or coalescing/splitting huge pages can add overhead; in some environments, automatic large-page policies involve latency trade-offs.
- TLBs for different page sizes can have different capacities and levels; **you cannot** simply replace 4 KiB with 2 MiB in a formula and claim speed will scale proportionally.

Do not enable huge pages solely because an array looks large. First verify that the workload suffers from address-translation pressure, measure before and after, and check effects on memory footprint, page faults, allocation time, and tail latency.

## 11. Context Switches, Mapping Changes, and TLB Coherence

The OS can switch the CPU from one process to another. Since the same virtual address in two processes may refer to different data, TLB translations must never be used across the wrong context. Mechanisms like **ASID/PCID** (platform-dependent) attach an address-space identifier to translation entries to reduce the need to flush the entire TLB on context switches, though entries still do not stay valid forever.

When the OS modifies page mappings or permissions, cached translations can become **stale**. The system must perform appropriate TLB invalidation or synchronization; on multi-CPU systems, other cores must sometimes be asked to invalidate affected translations (*TLB shootdown*). This is a memory-management overhead distinct from an application's own TLB misses.

From an algorithm author's perspective:

- Do not assume the CPU keeps stable translations just because an object stays at the same virtual address; the OS/runtime manages mappings under its own policies.
- Do not toggle memory permissions or mappings repeatedly just to optimize a loop without measuring the corresponding system cost.
- **A stable virtual address does not mean a stable physical address**, and a GC-managed program has additional object ownership and layout boundaries controlled by the runtime.

For Java/JVM or JavaScript code, improving locality usually starts with **data shape and access patterns**, not from attempting to inspect or manipulate OS page tables directly.

## 12. Measure the True Bottleneck Instead of Guessing

Warning signs worth checking include: small datasets run very fast but latency jumps sharply once data exceeds cache/TLB; random loops run slower than sequential scans; or data access dominates total runtime despite simple arithmetic.

To verify, follow these steps:

1. **Define the workload:** data size, read/write ratio, access order, element repetition rate, and active worker count.
2. **Build two semantically equivalent variants:** for example, summing contiguous data versus page-strided indices. Keep operation count and useful data volume identical.
3. **Iterate and warm up appropriately:** separate initialization/decoding time from the timed loop; account for JIT, GC, prefetching, and OS scheduling variance.
4. **Measure multiple metrics:** time per run, throughput, p95/p99 where relevant, CPU cycles, cache misses, DTLB/ITLB misses, or *page walks* **if hardware counters and permissions allow**.
5. **Measure page faults and I/O too:** if major page faults or disk reads occur, the bottleneck may not be the TLB. When pages are touched for the first time, minor faults can also skew conclusions.
6. **Verify correctness:** memory layout optimizations must never alter data contracts, result ordering, or concurrency safety.

Profiling tools and counter names vary across OSes and CPUs. Do not interpret every counter labeled "TLB miss" as the exact same event; some counters count misses at one TLB level, page walks, or closely related events. Tools may require elevated privileges, and counters may be restricted in virtualized environments.

**A benchmark requiring caution:** comparing two `Float64Array` access loops in JavaScript. The runtime does not expose physical pages, the JIT may optimize loops differently, and GC/OS scheduling can introduce noise. Timing numbers alone tell you **the performance of the measured configuration**, not directly the TLB miss count if corresponding counters are absent.

## 13. Check Understanding with Concrete Scenarios

| Scenario | Correct Interpretation |
| --- | --- |
| CPU lacks a translation in TLB, but the page table has a valid mapping | TLB miss, may trigger a page-table walk; **not necessarily a page fault** |
| First access to a demand-allocated page | May trigger a page fault for the OS to allocate a page; typically no disk read needed |
| Writing to a read-only region | May raise a protection fault; not explained as a cache miss |
| Reading multiple elements inside the same page | Opportunity to reuse that page's translation |
| Repeatedly accessing thousands of pages randomly | May increase TLB pressure depending on TLB capacity and organization |
| An array with an 8 MiB payload | Number of 4 KiB base pages in a page-aligned model is 2048; actual misses depend on access pattern |
| Enabling huge pages | Can increase TLB reach, but does not guarantee speedup for every workload |
| `Float64Array` with contiguous elements | Contiguous numeric payload, but JavaScript gives no direct access to physical mappings or TLB miss counts |
| Two processes using the same VA `0x1000` | Does not mean the same PFN; the mapping context decides |
| Data cache hit | Cannot automatically conclude "TLB always hit"; the two caches serve different roles and structures |

Test yourself with these short questions:

1. With 4 KiB pages, what are the VPN and offset of address `0x2F123`?
2. Why does a TLB miss **not** necessarily require reading from disk?
3. What is the illustrative TLB reach of a cache holding 64 translations for 4 KiB pages?
4. If a loop reads only one numeric column from a large record, what layout change would you consider before trying huge pages?
5. Why does a correct page table still require invalidating TLB translations when access permissions change?

**Quick answer hints:** (1) `VPN = 0x2F`, `offset = 0x123`; (2) a valid translation may already exist in the page table; (3) 256 KiB; (4) consider scanning a contiguous column, reducing scattered accesses, and measuring; (5) stale cached translations must not continue granting invalid permissions.

## 14. Applied Exercise: Choosing a Layout for an Analytics System

A service processes **2 million data points**, each containing `timestampMs`, `sensorId`, `temperature`, and `humidity`. Most queries only compute the average and threshold checks of `temperature`, while occasionally aggregating by `sensorId`. The system requires auditable results and must not accidentally mutate source data.

1. Describe two data representations: AoS with full records and SoA with `Float64Array` for numeric fields. Specify index mapping rules and data ownership.
2. Compute the payload size of a `Float64Array` column holding 2 million temperatures. With 4 KiB pages and assuming page-aligned payload start, how many pages does this column touch at minimum? If unaligned, how much can the count differ?
3. Compare sequential traversal against stepping every 512 elements over a large batch. Explain how **pages touched** differs from **TLB misses**.
4. Propose a chunking scheme for temperature aggregation that favors cache/TLB locality while preserving the contract not to mutate input data.
5. Choose benchmark metrics to evaluate whether to migrate from AoS to SoA. State how to separate JIT, GC, cache, TLB, and I/O effects on a given environment.
6. If asked to use huge pages, state expected benefits, potential costs, and criteria for deciding whether to keep or drop them.

**Verification hint:** `2,000,000 × 8 = 16,000,000` bytes for one `Float64Array` column. With `4096` bytes/page and assumed page alignment, it requires `ceil(16,000,000 / 4096) = 3907` pages. If the payload is unaligned, the number of pages touched can be at most one more page than the aligned calculation. Total pages touched is **not** the number of TLB misses; a single translation can be reused many times.

**Key takeaway:** virtual addresses provide address spaces and protection boundaries; page tables map virtual pages to physical frames; **the TLB caches address translations** to reduce page-table walk overhead. A TLB miss differs from both a cache miss and a page fault. When designing data, prioritize clear contracts, controlled ownership, and local access patterns; draw conclusions about caches, TLBs, huge pages, ECS, or SIMD only after measuring on realistic workloads.
