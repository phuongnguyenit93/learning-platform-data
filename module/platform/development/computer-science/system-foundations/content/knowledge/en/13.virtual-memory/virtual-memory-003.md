# Multi-Level Page Tables and Address Space Management Overhead

Each process sees a large, contiguous virtual address space, yet physical RAM does not necessarily have a corresponding contiguous region. The operating system and memory management hardware must map each virtual page to a physical page, enforce access permissions, and handle cases where a page is not yet in RAM.

If a flat mapping table were used for every possible page in the address space, the mapping metadata alone could consume a massive amount of memory, even when the process only uses a few small regions. A **multi-level page table** solves this problem by splitting the mapping table into multiple levels: only the needed branches have to be allocated. In return, when looking up an address not present in the TLB, hardware may have to traverse multiple page table levels; the operating system must also manage the allocation, reclamation, protection, and synchronization of these structures.

This lesson analyzes how virtual addresses are split across page table levels, the role of the TLB and page walk, the memory and time costs of address translation, and the trade-offs of using huge pages or modifying mappings. This is an important link for understanding CPU performance, memory, processes, virtualization, and systems running multiple applications concurrently.

## Learning objectives

After this lesson, you can:

1. Explain why the operating system needs page tables to map virtual addresses to physical addresses.
2. Describe how a multi-level page table splits an address into indices and an offset.
3. Calculate the number of index bits, number of entries, and metadata size in a concrete architecture example.
4. Distinguish a TLB miss from a page fault and explain the role of a page-table walk.
5. Analyze memory overhead, latency, and management work when an address space is large or sparse.
6. Explain the impact of context switches, TLB invalidation, and mapping modifications.
7. Compare base pages with huge pages, identifying the benefits and costs of each choice.
8. Use Linux tools to observe a process's memory usage and page table metadata.

## 1. Why are page tables needed?

### 1.1. Virtual addresses and physical addresses

The CPU typically generates a **virtual address** when executing load or store instructions. This address belongs to the running process's address space. The memory management unit (MMU) works with the operating system to translate the virtual address into a **physical address** in RAM.

Address translation enables:

- Each process to have its own address space, isolating memory.
- Contiguous virtual address regions to map to scattered physical pages.
- Multiple processes to map the same physical page when sharing is needed.
- The operating system to relocate pages, reclaim pages, or move pages to storage without requiring applications to manage physical addresses themselves.
- Read, write, and execute permissions to be enforced at page granularity.

The virtual address space is a logical model. A process can have a reserved address region that does not yet have corresponding physical pages; pages may be allocated only when the process actually accesses them.

### 1.2. Pages and offsets

Virtual memory is typically divided into fixed-size **pages**. Physical RAM is divided into **page frames** of matching size.

If the page size is \(4\ \text{KiB} = 4096\) bytes, the number of bits needed to identify a byte position within a page is:

\[
\log_2(4096)=12\ \text{bits}
\]

Therefore, a virtual address can be split into:

- **Virtual page number (VPN):** the virtual page index.
- **Page offset:** the byte offset within the page.

~~~text
Example virtual address with 4 KiB page:

┌───────────────────────────────┬────────────────┐
│ Virtual Page Number (VPN)     │ Page offset    │
│ upper address bits            │ low 12 bits    │
└───────────────────────────────┴────────────────┘
                                        0..4095
~~~

The page table maps the VPN to a physical frame number (PFN). The offset is preserved during translation:

\[
\text{Physical Address}
=
\text{PFN}\times\text{Page Size}+\text{Offset}
\]

For example, if a virtual page is mapped to physical frame 0x12345 and the offset is 0x078, the physical address is formed from the frame number and the offset according to the page size. Hardware performs the translation according to the architecture's page table format.

### 1.3. Page table entry (PTE)

Each entry in a page table is called a **page table entry (PTE)**. A PTE typically contains:

- The physical page frame number or the address of a lower-level page table.
- A present/valid bit indicating whether the entry has a valid mapping.
- Read/write/execute permissions or corresponding protection flags.
- A user/supervisor bit to distinguish user and kernel access rights.
- An NX (no-execute) bit on supporting architectures to prohibit execution from data pages.
- Accessed and dirty bits or equivalent status information.
- A few bits reserved for software or architecture-specific features.

PTE format, bit count, and flag meanings depend on the CPU architecture. The operating system uses these bits to implement memory protection, demand paging, copy-on-write, and page state tracking.

## 2. Single-level page tables and their limitations

### 2.1. Flat page table

The simplest approach is a table containing one entry for every representable virtual page. The CPU uses the VPN as a direct index into the table.

If the virtual address space has \(V\) bits and the page size is \(2^p\) bytes, the number of possible virtual pages is:

\[
N_{\text{pages}}=2^{V-p}
\]

If each PTE occupies \(E\) bytes, the size of a flat page table is:

\[
M_{\text{page table}}=2^{V-p}\times E
\]

### 2.2. Example: 48-bit virtual address space

Suppose:

- Virtual addresses are 48 bits wide.
- Page size is 4 KiB, corresponding to a 12-bit offset.
- Each PTE is 8 bytes.

Number of VPN bits:

\[
48-12=36\ \text{bits}
\]

Number of possible virtual pages:

\[
2^{36}=68,719,476,736\ \text{pages}
\]

Flat table size:

\[
2^{36}\times 8 = 2^{39}\ \text{bytes}=512\ \text{GiB}
\]

This calculation assumes a full 48-bit virtual address space, meaning \(2^{48}\) mappable addresses. On x86-64 using four-level paging, 48-bit addresses are canonical addresses: they lie in a low half and a high half with a non-canonical address gap in between; operating systems typically reserve the low half for user space. Thus, 512 GiB is a theoretical example for a flat table covering the entire 48-bit range, not the amount of page tables a typical Linux process actually allocates. Multi-level page tables also allocate only the needed branches, so actual metadata is much smaller.

Such a table would be far too large if fully allocated for every process, whereas a typical application uses only a tiny fraction of the address space.

### 2.3. Address spaces are usually sparse

A process might have:

- A program code region in one address range.
- A heap in another range.
- A stack near the top of the address space.
- Shared libraries mapped at separate locations.
- `mmap` regions for files, shared memory, or reserved space.
- Large gaps between regions.

These empty regions do not need PTEs pointing to physical pages. If a flat page table still allocated entries for every possible page, most of the metadata would be wasted.

This is the main motivation for multi-level page tables: **only create lower-level tables for address regions that actually need mappings**.

## 3. How do multi-level page tables work?

### 3.1. The hierarchical idea

Instead of one large table, the system splits the VPN into multiple parts. Upper levels point to lower-level tables; the lowest-level table contains mappings to physical page frames.

~~~text
Virtual address
    │
    ▼
┌───────────────────┐
│ Level 1 page table│
└─────────┬─────────┘
          │ select branch
          ▼
┌───────────────────┐
│ Level 2 page table│
└─────────┬─────────┘
          │ select branch
          ▼
┌───────────────────┐
│ Level 3 page table│
└─────────┬─────────┘
          │ select branch
          ▼
┌───────────────────┐
│ Level 4 page table│
└─────────┬─────────┘
          │ PTE
          ▼
   Physical page frame
          │
          ▼
     Byte in page
~~~

Each level uses a portion of the address bits to select the corresponding entry. Upper-level entries can point to a lower-level table; the final-level entry can hold the physical frame number and protection flags.

If an address region is unused, the operating system can omit allocating lower-level tables for that region. As a result, metadata grows with mapped regions rather than the entire potential address space.

### 3.2. Four-level x86-64 example

On x86-64 with four-level paging and 48-bit canonical virtual addresses, a virtual address is divided as follows when using 4 KiB base pages:

| Field | Bits | Bit count | Role |
| --- | --- | ---: | --- |
| PML4 index | 47–39 | 9 | Selects entry in level 4 table |
| PDPT index | 38–30 | 9 | Selects entry in Page Directory Pointer Table |
| PD index | 29–21 | 9 | Selects entry in Page Directory |
| PT index | 20–12 | 9 | Selects entry in Page Table |
| Page offset | 11–0 | 12 | Selects byte within the 4 KiB page |

~~~text
48-bit virtual address (4-level paging, 4 KiB page)

  47       39 38       30 29       21 20       12 11        0
┌────────────┬────────────┬────────────┬────────────┬──────────┐
│ PML4 index │ PDPT index │  PD index  │  PT index  │  Offset  │
│   9 bits   │   9 bits   │   9 bits   │   9 bits   │ 12 bits  │
└────────────┴────────────┴────────────┴────────────┴──────────┘
~~~

Each table has 512 entries because:

\[
2^9=512
\]

If each entry is 8 bytes long, the size of one table is:

\[
512\times 8=4096\ \text{bytes}=4\ \text{KiB}
\]

Thus, each page table fits exactly in one 4 KiB page in this example. An entry in PML4 points to a PDPT table; a PDPT entry points to a PD table; a PD entry points to a PT table; a PT entry maps a virtual page to a physical frame.

Names and number of levels depend on the paging mode. The x86-64 architecture can support five levels (LA57) to expand the virtual address space; ARM, RISC-V, and other modes have their own bit splits, level counts, and page sizes.

### 3.3. Looking up an address

Suppose the CPU accesses a virtual address VA. With four levels on x86-64:

1. Use the PML4 index to select an entry from the root table.
2. Read the PDPT table address from the level 1 entry.
3. Use the PDPT index to select the level 2 entry.
4. Continue to PD and PT.
5. The final entry provides the physical frame number along with permission flags.
6. Combine the PFN with the page offset to form the physical address.

~~~mermaid
flowchart TD
    A["Virtual address"] --> B["PML4 index"]
    B --> C["PDPT entry"]
    C --> D["PD index"]
    D --> E["PD entry"]
    E --> F["PT index"]
    F --> G["PTE: PFN + flags"]
    G --> H["PFN + offset = physical address"]
~~~

Hardware typically has a page-table walker to read these entries when needed. Entries can also be cached in specialized structures, so a translation does not necessarily require reading physical RAM at every level.

### 3.4. Large pages can terminate a page walk early

In some architectures, an entry at a higher level can directly map a large page instead of pointing to a lower-level table. For example, on x86-64:

- An entry at the PD level can map a 2 MiB page.
- An entry at the PDPT level can map a 1 GiB page if hardware and configuration support it.

When a large-page mapping entry is encountered, translation finishes earlier and the offset has more bits. This is the hardware foundation for huge pages.

## 4. TLB and page-table walk

### 4.1. Why is a TLB needed?

If every CPU data access had to read four page table levels, translation overhead would be enormous. The **TLB (Translation Lookaside Buffer)** is a dedicated cache storing recent virtual-to-physical address translations along with permission information.

High-level flow:

~~~text
CPU issues virtual address
        │
        ▼
      TLB lookup
        │
   ┌────┴────┐
   │         │
TLB hit   TLB miss
   │         │
   ▼         ▼
Get PFN   Page-table walk
from TLB     │
   │         ▼
   │     Check PTE
   │         │
   └────┬────┘
        ▼
Check permissions and access memory
~~~

- **TLB hit:** matching translation found; the CPU can use the PFN without traversing the page tables.
- **TLB miss:** translation not in TLB; hardware or software must perform a page-table walk to locate the mapping.
- **Page fault:** exception raised when the mapping is not present, permissions are violated, or special handling is required. A TLB miss is not the same as a page fault.

### 4.2. TLB miss vs. page fault

This is an important distinction:

| Event | Meaning | Typical action |
| --- | --- | --- |
| **TLB hit** | TLB has the mapping and valid permissions | Use cached translation result |
| **TLB miss, valid PTE** | Mapping exists but is not yet in TLB | Page-table walker reads page tables, then updates TLB |
| **Page fault due to non-present page** | Page has no present mapping in RAM or requires demand paging handling | Kernel allocates page, reads from file/swap, or raises error if invalid |
| **Page fault due to permission violation** | Disallowed access, e.g., writing to a read-only page | Kernel may handle valid cases like COW, or terminate process on illegal access |

On Linux, page faults can be classified into minor and major depending on whether I/O is needed to bring data in. Minor faults are typically resolved without reading data from a storage device; major faults require I/O, such as reading a file-backed or swapped page. Exact classification depends on the operating system and context.

A successfully handled TLB miss can be very cheap compared to a major page fault. You should not use page fault counts as a direct proxy for TLB misses.

### 4.3. Cost of a page-table walk

With a four-level page table, a TLB miss can require checking up to four entry levels for a base page if there are no page-structure caches and no large-page mappings. These reads may be assisted by CPU caches and page-walk caches.

Actual latency depends on:

- Number of page table levels.
- Whether entries are present in cache.
- Memory load and RAM latency.
- TLB hit/miss rate.
- Page size and workload locality.
- Hardware support such as page-walk caches, nested translation, and CPU optimizations.

Therefore, you cannot simply multiply the number of levels by RAM latency to derive actual page walk time. That is only a paper model that ignores caches and parallelism.

## 5. Memory cost of multi-level page tables

### 5.1. Page tables are allocated only for used branches

With a flat page table, metadata size is tied to the total number of representable virtual pages. With a multi-level table, a sparse address range only needs tables along the paths to mapped regions.

For example, a process with three regions:

~~~text
Virtual address space
┌────────────────────────────────────┐
│ Large gap                          │
├────────────────────────────────────┤
│ Stack: some pages mapped           │
├────────────────────────────────────┤
│ Large gap                          │
├────────────────────────────────────┤
│ Shared library: some regions       │
├────────────────────────────────────┤
│ Gap                                │
├────────────────────────────────────┤
│ Code + Data + Heap                 │
└────────────────────────────────────┘
~~~

The operating system only needs to allocate PT tables for the branches containing code, data, heap, stack, or libraries. Large empty gaps do not require creating millions of empty leaf PTEs.

### 5.2. Calculating page table count in an example

In the illustrative four-level x86-64 configuration:

- Each table level has 512 entries.
- Each entry points to up to 512 entries at the next level.
- One PT table maps 512 4 KiB pages.
- One PT table therefore covers \(512\times 4\ \text{KiB}=2\ \text{MiB}\) of virtual space.

Suppose a process contiguously maps 1 GiB using 4 KiB pages:

\[
\frac{1\ \text{GiB}}{4\ \text{KiB}} = 262,144\ \text{pages}
\]

Number of PT tables needed at the final level:

\[
\frac{262,144}{512}=512\ \text{PT tables}
\]

Each PT table is 4 KiB:

\[
512\times 4\ \text{KiB}=2\ \text{MiB}
\]

In addition, upper-level tables are needed to point to those 512 PT tables. For a contiguous and favorably aligned 1 GiB region, the upper-level metadata adds only a handful of table pages, roughly a few KiB. Thus, the leaf PT tables alone occupy around 2 MiB for the 1 GiB data region.

This calculation is for 4 KiB pages, a contiguous region, and favorable alignment; the actual number of upper-level tables depends on the region's start/end positions and other regions in the process.

### 5.3. Sparse address regions can save much more

Suppose a process reserves a 1 TiB address region but touches only one 4 KiB page at a few locations. Reserving a virtual address range does not mean every page has been backed by RAM or even has leaf PTEs. A multi-level page table only needs to allocate branches corresponding to regions actually mapped/committed under operating system semantics.

However, if used pages are scattered across many widely separated large regions, the operating system may have to create many intermediate tables even if the actual data byte count is small. Therefore, **page table overhead depends on both page count and address distribution**, not just total data size.

### 5.4. Cost is not just PTE bytes

Beyond page table bytes, the operating system incurs costs for:

- Allocating and freeing pages holding table structures.
- Initializing or duplicating tables during process creation.
- Updating PTEs on `mmap`, `munmap`, page faults, or permission changes.
- Synchronizing page tables across CPUs and handling TLB invalidation.
- Tracking page states, reverse mappings, and other memory metadata.
- Walking multiple levels when a page walk is not served by TLB/caches.

Page tables are one part of virtual memory management cost; total metadata also includes memory region structures, frame allocators, reverse mappings, allocator data, and kernel state.

## 6. Time cost and TLB locality

### 6.1. TLB reach

**TLB reach** is the total amount of virtual memory the TLB can cover with its available entries, assuming a given page size.

If a TLB has 64 entries for 4 KiB pages, its theoretical mapping coverage is:

\[
64\times 4\ \text{KiB}=256\ \text{KiB}
\]

If a workload regularly accesses a much larger dataset, mappings may be continuously evicted, increasing TLB misses. Real TLBs typically have multiple levels, multiple entry types, and separate instruction/data structures; entry counts and replacement policies depend on the CPU.

### 6.2. Locality and working set

A program with good **locality** typically accesses a small set of pages over a period of time before moving to another set. If the working set fits within the TLB's coverage, the TLB hit rate can be high.

For example, traversing a contiguous array generally has good spatial locality: many consecutive elements reside in the same page or adjacent pages. Conversely, random accesses across millions of scattered objects can increase TLB misses.

This connects to the memory hierarchy:

- CPU caches store cache lines containing data.
- The TLB caches page mappings.
- Page tables hold the full mapping structures.
- RAM holds physical pages.
- Storage devices may hold contents of non-resident pages.

A cache hit does not automatically guarantee a TLB hit; an access may need address translation before identifying a physical cache line, depending on the architecture and cache design.

### 6.3. Page-walk caches

Some CPUs have dedicated caches for intermediate page table entries. If many addresses share upper-level branches, these entries can be reused to reduce the number of memory reads during a page walk.

For instance, many pages within the same 2 MiB region share the same PML4, PDPT, and PD entries; only the PT index differs. Translation caches can exploit this sharing. Specific mechanisms and names depend on the microarchitecture.

## 7. Context switches and page table changes

### 7.1. Switching between processes

When the CPU switches from process A to process B, the operating system must restore execution state and ensure the CPU uses B's address space. On x86, the CR3 register relates to the root address of the page table structure (and may contain PCID information depending on mode).

If each process has its own page tables, switching may require changing the root page table. This can affect the TLB: mappings from the previous process must not be mistakenly used for the next process.

Some CPUs support **ASID (Address Space Identifier)** or **PCID (Process-Context Identifier)** to tag TLB entries by address space. As a result, some process switches can retain valid TLB entries instead of flushing everything. However, when mappings change or pages are reclaimed, the operating system must still ensure stale entries are not misused.

### 7.2. TLB invalidation and shootdown

When the kernel modifies a PTE, another CPU may still hold the old mapping in its TLB. Continuing to use that entry could cause the CPU to access the wrong frame or bypass new permissions.

Therefore, the operating system must **invalidate** the relevant entries. If multiple cores could be using the same address space, the kernel may have to send invalidation requests to other cores, commonly called a **TLB shootdown**.

A mapping change may involve:

1. Updating the PTE or page table structure.
2. Identifying which CPUs might hold the stale entry.
3. Sending invalidation requests or using an appropriate synchronization mechanism.
4. Waiting for involved CPUs to acknowledge when needed.
5. Only after ensuring safety, reusing the physical page or continuing dependent operations.

TLB shootdowns can be costly due to inter-core messaging and synchronization waits. Thus, systems with many threads and frequent mapping changes can incur significant overhead.

### 7.3. Process creation and copy-on-write

When forking a process on Unix/Linux systems, the kernel can create a child address space with independent semantics while initially sharing physical pages via copy-on-write. The kernel still needs to create or adjust page table metadata for the child process, set appropriate permissions, and handle the TLB as needed.

COW avoids copying all data immediately, yet **it does not make fork cost zero**. A process with many mapped regions and many PTEs can require substantial work to copy/update page tables. When either side writes, the kernel handles a COW page fault, allocates a new page, copies the contents, and updates the mapping.

This explains why forking a process with a large address space and many mappings can take noticeable time even though most data pages have not been copied yet.

## 8. Huge pages: reducing page table and TLB overhead

### 8.1. What is a large page?

A **huge page** is a page larger than the base page size. On common x86-64 systems, sizes may include:

- 4 KiB base pages.
- 2 MiB large pages.
- 1 GiB large pages if supported/configured by the CPU and kernel.

Names and supported sizes vary by architecture.

A 2 MiB page contains:

\[
\frac{2\ \text{MiB}}{4\ \text{KiB}}=512
\]

base pages. A single TLB entry for 2 MiB can cover as much data as 512 4 KiB entries, given the same entry count and supporting configuration.

### 8.2. Benefits

Huge pages can:

- Reduce the number of PTEs needed for the same amount of data.
- Reduce the number of lower-level page tables that must be allocated.
- Increase TLB reach and reduce TLB misses.
- Reduce the number of translation steps/overhead in suitable workloads.
- Reduce part of the mapping management overhead for large contiguous data regions.

Example of mapping 1 GiB:

| Mapping approach | Pages needed |
| --- | ---: |
| 4 KiB pages | 262,144 |
| 2 MiB pages | 512 |
| 1 GiB page | 1 |

The table shows a sharp drop in mapping count. In practice, using 1 GiB pages depends on the CPU, kernel, address alignment, and suitable RAM regions.

### 8.3. Costs and trade-offs

Huge pages are not always better:

- **Internal fragmentation:** an application uses only part of a large page yet still occupies the entire large unit.
- **Alignment requirements:** virtual and physical regions must satisfy alignment/size constraints.
- **Contiguous allocation:** large pages may require large contiguous physical regions, which are harder to allocate when RAM is fragmented.
- **Memory pressure:** holding huge pages can reduce flexibility in reclaiming/allocating small pages.
- **COW and copying:** writing to a huge page region can trigger larger copies or mapping splits, depending on the kernel.
- **Administration:** static huge page configurations may require pre-reserving memory, making RAM unavailable to other workloads.

### 8.4. Transparent Huge Pages

Linux has **Transparent Huge Pages (THP)**, which lets the kernel automatically attempt to use large pages for certain regions without requiring applications to manage them directly. The kernel can collapse base pages into a huge page or split a huge page back into small pages when necessary.

THP reduces configuration effort but does not guarantee every region will be backed by huge pages. Outcomes depend on kernel policy, fragmentation level, workload, region size, and allocation availability. Some latency-sensitive workloads must measure carefully because compaction or split/merge operations can introduce latency spikes.

## 9. Types of page faults related to mapping management

A page fault is an exception raised by the CPU when a memory operation cannot complete under the current mapping/permissions. The kernel checks the cause and decides whether it can handle it or must report an error.

| Case | Cause | Possible action |
| --- | --- | --- |
| **Demand-zero fault** | Page is logically valid but has no physical page yet | Allocate new page, typically zero-initialized |
| **File-backed fault** | File page is not yet resident in RAM | Read file data into page cache/corresponding page |
| **Swap-in fault** | Page was previously paged out to swap | Read page from swap back into RAM |
| **Copy-on-write fault** | Page is shared read-only, process needs to write | Allocate private page, copy data, update PTE |
| **Protection fault** | Access violates permissions | Send signal/error to process or handle valid special case |
| **Invalid address fault** | Address does not belong to any valid region of the process | Typically report a memory access error |

Not every page fault is a program bug. Demand paging and COW are normal mechanisms. Conversely, dereferencing a bad pointer or writing to a read-only region can lead to errors such as a segmentation fault on Linux.

### 9.1. From page fault to page table update

For example, a process reading a page in a file-backed region for the first time:

1. CPU generates a virtual address.
2. Page table indicates the page is not present.
3. CPU raises a page fault and transfers control to the kernel.
4. Kernel checks whether the address belongs to a valid mapping region.
5. If valid, kernel locates or loads the page contents from page cache/storage device.
6. Kernel updates the PTE to map the physical page.
7. The faulting instruction is resumed.

If the address is invalid or permissions are violated, the kernel can send a signal to the process instead of resuming execution.

## 10. Observing page table overhead on Linux

The commands below help observe page size, address space, resident memory, and page table metadata. Output depends on kernel version, permissions, and configuration.

~~~sh
# System base page size
getconf PAGE_SIZE

# PID of a process, e.g. 1234
cat /proc/1234/status | grep -E 'VmSize|VmRSS|VmPTE|Threads'

# Summary details of mapped regions
cat /proc/1234/smaps_rollup

# View mapped regions and access permissions
cat /proc/1234/maps
~~~

Meaning of several fields in `/proc/PID/status`:

- **VmSize:** total virtual address space size reported for the process.
- **VmRSS:** amount of pages currently resident in RAM as reported by the kernel.
- **VmPTE:** memory used for page table entries according to kernel accounting.
- **Threads:** number of threads in the process.

These values are not directly equivalent. `VmSize` can be much larger than `VmRSS` because many address regions are not resident. `VmPTE` shows part of the page table metadata, not all memory management overhead.

### 10.1. Reading results carefully

If a process has a very large `VmSize` but a small `VmRSS`, that is not necessarily a bug: the process may have reserved large address regions, mapped files, or have untouched regions.

If `VmPTE` rises sharply when a workload touches many scattered pages, it may indicate an increase in the number of page tables being managed. However, mapping sizes, address distribution, huge pages, and other structures must be inspected before drawing conclusions.

You should not compare `VmPTE` across two different kernels or architectures without considering accounting methods and page table layouts. It is a diagnostic metric, not a direct measure of performance.

## 11. Factors determining address space management cost

| Factor | Cost impact | Analysis direction |
| --- | --- | --- |
| **Mapped address space size** | More mapping regions can require more page tables | Distinguish reserved regions from actually mapped/touched pages |
| **Mapping dispersion** | Widely separated branches can require extra intermediate tables | Inspect number and placement of mapping regions |
| **Page size** | Small pages increase PTE count; large pages reduce metadata but increase fragmentation | Evaluate working set and data sizes |
| **TLB reach and locality** | Working sets exceeding coverage can increase TLB misses | Measure TLB misses and access patterns |
| **Threads/cores sharing address space** | Mapping changes may require TLB sync across cores | Measure shootdown cost and mapping change frequency |
| **Fork/COW** | Many mappings can increase metadata and COW handling costs | Check fork rate and pages written after fork |
| **Huge pages** | Can reduce PTEs/TLB misses but increase allocation requirements and fragmentation | Measure both throughput and tail latency |
| **Virtualization** | Can add a guest-to-host address translation layer | Inspect EPT/NPT, nested TLB, and hypervisor configuration |

### 11.1. Address translation in virtual machines

In a virtual machine, a guest process uses process virtual addresses; the guest OS translates them to guest physical addresses. The hypervisor and hardware must also translate guest physical addresses to host machine physical addresses.

~~~text
Guest virtual address
        │
        ▼
Guest page tables
        │
        ▼
Guest physical address
        │
        ▼
Nested page tables (EPT/NPT)
        │
        ▼
Host machine physical address
~~~

Mechanisms like Intel EPT or AMD NPT provide hardware support for two-stage translation. Without appropriate caching, a single translation can require many more page-table accesses than in a non-virtualized environment. Modern CPUs include TLBs and nested translation optimizations to reduce this cost; actual overhead depends on the workload and hardware.

## 12. Process for analyzing a page-table-related performance issue

When an application is slow or uses a lot of memory, do not assume page tables are the cause by default. Walk through these questions:

1. **Is the application really using many pages?** Distinguish `VmSize`, `VmRSS`, page cache, and reserved memory.
2. **Does the working set have good locality?** Sequential or random access; does the page set exceed TLB reach?
3. **Are there many TLB misses?** Use appropriate performance counters if supported by the platform.
4. **What kinds of page faults occur?** Minor, major, demand-zero, COW, or protection faults?
5. **Do mappings change frequently?** `mmap`/`munmap`, `fork`, COW, allocation, and reclamation can add overhead.
6. **Are huge pages appropriate?** Weigh TLB/PTE savings against fragmentation and compaction latency.
7. **Is there impact from virtualization/NUMA?** Nested translation and RAM placement can increase access costs.

A good measurement uses a representative workload, repeats enough times, and checks latency percentiles. Optimizing a single metric such as TLB misses without checking application runtime may yield no real benefit.

## 13. Self-check exercises

### Exercise 1: calculating offset bits

A system uses 16 KiB pages. How many bits are needed to represent the offset within a page?

**Hint:**

\[
16\ \text{KiB}=16,384=2^{14}\ \text{bytes}
\]

Therefore, the offset needs 14 bits.

### Exercise 2: flat page table size

A virtual address space has 40 bits, 4 KiB pages, and 8-byte PTEs. If a flat table is used, what is the table size?

**Hint:**

\[
N=2^{40-12}=2^{28}\ \text{entries}
\]

\[
M=2^{28}\times 8=2^{31}\ \text{bytes}=2\ \text{GiB}
\]

### Exercise 3: number of PT tables for 1 GiB

With 4 KiB pages, each PT table has 512 entries. How many PT tables are needed to map 1 GiB using base pages?

**Hint:**

\[
\frac{1\ \text{GiB}}{4\ \text{KiB}}=262,144\ \text{pages}
\]

\[
\frac{262,144}{512}=512\ \text{PT tables}
\]

The leaf PT tables alone take 512 × 4 KiB = 2 MiB.

### Exercise 4: TLB reach

A TLB has 128 entries, each mapping a 4 KiB page. What is the theoretical TLB reach?

**Hint:**

\[
128\times 4\ \text{KiB}=512\ \text{KiB}
\]

Actual reach also depends on multi-level TLBs, page types, and entry partitioning.

### Exercise 5: distinguishing TLB miss and page fault

The CPU accesses a page whose PTE is present with valid permissions, but the translation is not yet in the TLB. What event is this?

**Hint:** A TLB miss. The page-table walker can read the PTE, load the mapping into the TLB, and resume the instruction. A page fault does not necessarily occur.

### Exercise 6: huge pages

A workload frequently performs random accesses across an 8 GiB memory region. What benefits and risks can huge pages bring?

**Hint:** They can increase TLB reach, reduce PTE count, and reduce page-table walks. Risks include fragmentation, alignment/large-page allocation requirements, internal fragmentation, and split/compaction costs. Measure in practice.

### Exercise 7: context switch and TLB

Two processes use separate page tables. Why must the operating system manage the TLB when switching the CPU from process A to process B?

**Hint:** The TLB may contain mappings from A. Using those mappings erroneously while B runs could access the wrong pages or permissions. ASID/PCID tags entries; when mappings change, appropriate invalidation is still required.

### Exercise 8: Linux observation

A process has `VmSize` 20 GiB, `VmRSS` 300 MiB, and `VmPTE` 5 MiB. Can you conclude the process is occupying 20 GiB of RAM?

**Hint:** No. `VmSize` describes the virtual address space; `VmRSS` is closer to the resident page total. `VmPTE` is part of page table metadata. Analyze mappings, page cache, and memory states to understand actual usage.

## 14. Core terminology

| Term | Meaning |
| --- | --- |
| **Virtual address / physical address** | Process virtual address / address in physical memory |
| **Page / page frame** | Virtual page / physical page frame |
| **VPN / PFN** | Virtual page number / physical frame number |
| **Page table** | Structure mapping virtual addresses to physical addresses and permissions |
| **PTE** | Entry in a page table containing a PFN or lower-level table address plus flags |
| **Multi-level page table** | Hierarchical page table with multiple levels |
| **Page-table walk** | Process of reading page table levels to locate a mapping |
| **TLB** | Cache of virtual-to-physical address translations |
| **TLB miss** | Mapping not found in TLB |
| **Page fault** | Exception when a memory mapping/access requires kernel handling |
| **TLB shootdown** | Request to invalidate TLB entries on CPUs that may hold stale mappings |
| **ASID / PCID** | Address space identifier attached to translation cache entries |
| **Huge page** | Page larger than the base page size |
| **THP** | Linux mechanism managing transparent huge pages |
| **COW** | Copy-on-write; copies a page only when a side needs to modify it |
| **NUMA** | Memory architecture where access cost depends on CPU location |
| **EPT / NPT** | Nested address translation mechanism in hardware virtualization |
| **VmPTE** | Process page-table memory usage statistic on Linux |

Multi-level page tables make it possible to manage large, sparse address spaces without allocating a giant flat table. In return, the system must maintain metadata levels, handle page walks on TLB misses, and synchronize translations when mappings change. When analyzing performance, consider **page table size, TLB reach, locality, page faults, huge pages, and invalidation cost** together; an optimization only matters if it improves the real workload while preserving access permissions and process isolation.
