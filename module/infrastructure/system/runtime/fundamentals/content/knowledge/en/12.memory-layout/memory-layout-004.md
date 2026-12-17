# Memory Pages, Page Tables, and the Address Translation Process

A program routinely uses addresses to fetch instructions, access data, and reference the memory regions it needs. However, the address a program sees is not necessarily a direct location in physical RAM. On systems with virtual memory management, the CPU generates a **virtual address**; memory management hardware and the operating system work together to translate that address into a **physical address**.

The common unit for organizing this process is the **page** in the virtual address space and the **page frame** in physical memory. The **page table** stores the mappings between them. The **TLB** is a specialized cache that speeds up lookups for recent mappings. When an address is unmapped, or an access violates permissions, the CPU may raise a **page fault** for the operating system to handle.

In the **RUNTIME_FUNDAMENTALS** module, this content explains the runtime of programs and software in general, independent of any specific programming language. Paging mechanisms do not depend on which language a program is written in; they are part of processor architecture, operating systems, and execution environments.

## 1. Why Are Memory Pages and Address Translation Needed?

### 1.1. The Address a Program Uses Is Not Always a RAM Address

If every program had to pick a fixed physical RAM region itself, the operating system would find it difficult to:

- Run multiple processes concurrently without letting them overwrite each other's data.
- Move a program to a different RAM location when memory layout changes.
- Load only the portions of data actually accessed.
- Share code and data between processes in a controlled manner.
- Protect code, data, and device regions with separate access permissions.
- Reclaim, swap, or distribute RAM on demand.

**Virtual memory** gives each process an address space that the program can use according to platform rules. The system maps these address regions to physical RAM, files, or other storage sources. As a result, the locations seen by a program can be independent of where data actually resides in RAM.

### 1.2. Virtual Pages and Physical Page Frames

The virtual address space is usually divided into fixed-size regions called **virtual pages**. Physical RAM, in a paged model, is divided into equal-sized regions called **page frames**.

- **Page:** unit dividing the virtual address space.
- **Page frame:** unit dividing physical RAM that can hold the contents of a page.
- **Page table:** structure mapping virtual pages to page frames or describing page state.

~~~text
Virtual address space                  Physical RAM

Page 0 ──────────────────────────────► Frame 5
Page 1 ───────────────┐
Page 2 ───────────┐   │
Page 3 ───────┐   │   │
              │   │   │
              ▼   ▼   ▼
          Page table / mapping mechanism

Pages 0, 1, 2, 3 do not need to be adjacent
in physical RAM.
~~~

A page can be mapped to any suitable frame, provided the mapping and access permissions are validly configured. A single process's pages therefore do not need to occupy contiguous frames in RAM.

### 1.3. Paging Differs from Arbitrary-Sized Region Partitioning

Paging divides space into fixed-size units. This differs from allocating a contiguous region of arbitrary size, where the system must find a sufficiently large physical gap.

Paging avoids requiring a process to have its entire memory physically contiguous. However, it can introduce waste at the end of a page-allocated region and requires extra memory for page tables.

## 2. Structure of a Virtual Address

### 2.1. Splitting Page Number and Offset Within the Page

With a fixed page size that is a power of two, a virtual address is typically split into two parts:

1. **Virtual page number (VPN):** identifies the virtual page.
2. **Page offset:** byte offset within the page.

If the page size is \(2^k\) bytes, the offset requires \(k\) bits. The remaining bits of the virtual address identify the VPN.

~~~text
Virtual address
┌─────────────────────────────┬────────────────────┐
│ Virtual Page Number (VPN)   │ Page Offset        │
│ High bits                   │ Low k bits         │
└─────────────────────────────┴────────────────────┘
              │                         │
              ▼                         │
       Page table lookup                │
              │                         │
              ▼                         ▼
        Physical Frame Number + Page Offset
~~~

The offset within the page is preserved during address translation. The system replaces the VPN portion with the corresponding physical frame number.

### 2.2. Example with 4 KiB Pages

Suppose a system uses 4 KiB pages:

- 4 KiB = 4096 bytes = \(2^{12}\) bytes.
- Page offset requires 12 bits.
- If the virtual address is 32 bits, the VPN occupies the remaining 20 bits.

~~~text
32-bit virtual address
┌────────────────────────────┬──────────────┐
│ VPN: 20 bits               │ Offset: 12   │
└────────────────────────────┴──────────────┘
~~~

For example, suppose the virtual address is `0x12345ABC`:

| Component | Value |
|---|---|
| VPN | 0x12345 |
| Offset | 0xABC |
| Page size | 0x1000 bytes (4 KiB) |

If virtual page `0x12345` is mapped to a physical frame with base address `0x00ABC000`, the corresponding physical address is:

~~~text
Physical frame base = 0x00ABC000
Page offset         = 0x00000ABC
                    ------------
Physical address    = 0x00ABCABC
~~~

This is an illustrative arithmetic example. Actual address widths, page sizes, and bit partitioning depend on CPU architecture and operating mode.

### 2.3. Address Translation Formulas

Let:

- \(P\) be the page size in bytes.
- \(VA\) be the virtual address.
- \(VPN\) be the virtual page number.
- \(offset\) be the offset within the page.
- \(PFN\) be the physical frame number.

We have:

\[
VPN = \left\lfloor \frac{VA}{P} \right\rfloor
\]

\[
offset = VA \bmod P
\]

If the page table indicates that page \(VPN\) maps to frame \(PFN\), then:

\[
PA = PFN \times P + offset
\]

where \(PA\) is the physical address. The formula conveys the basic idea; architectures may use multi-level page tables, multiple page sizes, and specialized address forms.

## 3. Page Tables and Page Table Entries

### 3.1. What Does a Page Table Do?

A **page table** is the data structure used by the MMU or memory management hardware to translate virtual addresses. The operating system creates and updates this structure when mapping, unmapping, allocating, reclaiming, or changing permissions of memory regions.

A *page table entry* (PTE) may describe:

- Which physical frame the virtual page is mapped to.
- Whether the page is present in RAM.
- Read, write, and execute permissions.
- User-mode or privileged-mode access permission.
- Whether the page has been accessed or written.
- Whether the page belongs to a shared region, copy-on-write, or special memory type.

Not every PTE has these exact bits. Structure and bit names depend on architecture; some information is stored by the OS in auxiliary structures rather than hardware bits.

### 3.2. Example of a PTE

A hypothetical PTE could be described as follows:

| Field | Illustrative value | Meaning |
|---|---|---|
| Present | 1 | Page is present per active mapping state |
| PFN | 0x00ABC | Physical frame holding page contents |
| Read | 1 | Reading permitted |
| Write | 0 | Direct writing not permitted |
| Execute | 1 | Execution permitted |
| User | 1 | Access from user mode permitted |
| Accessed | 1 | Page has been accessed per CPU tracking mechanism |
| Dirty | 0 | No modifications written per dirty bit |

These fields are illustrative only. A code page may have read and execute permissions without write; a data page typically has read and write permissions without execute. Specific policies are decided by the OS and architecture.

### 3.3. An Invalid PTE Has Many Possible Causes

If hardware cannot complete address translation, the cause is not always the same:

- The page has not been mapped.
- The page is valid, but its content has not yet been loaded into RAM.
- The page is marked not-present because it was moved to another storage source.
- The access violates permissions, such as writing to a read-only page.
- User mode is accessing a kernel-only region.
- The address lies outside the process's valid address space regions.

The CPU raises a memory exception so the OS can determine the cause. Depending on the case, the OS may fix the mapping and let the instruction continue, or report an error to the process.

## 4. Multi-Level Page Tables

### 4.1. Why Are Multiple Levels Needed?

With a large address space, a flat table with one PTE for every page can occupy huge amounts of memory, even if the process uses only a few small regions. A *multi-level page table* splits the lookup across multiple tiers.

Instead of allocating all entries in one giant table, the system only needs to create sub-tables for address regions actually in use. Upper-level entries point to lower-level tables; the final level contains the mapping to the physical frame.

~~~text
Virtual address
    │
    ▼
Level 1 index
    │
    ▼
Level 1 page table
    │
    ▼
Level 2 index
    │
    ▼
Level 2 page table
    │
    ▼
Final level index
    │
    ▼
PTE ─────────► Physical frame

Page offset is preserved throughout the process.
~~~

An architecture may use two, three, four, or more levels depending on address width and design. Do not assume all CPUs have the same number of levels or bit splits.

### 4.2. Splitting VPN Bits into Indices

With a multi-level page table, the VPN portion is divided into bit groups. Each group selects an entry in a corresponding table.

~~~text
Virtual address
┌─────────────┬─────────────┬──────────────┐
│ Index L1    │ Index L2    │ Page Offset  │
└─────────────┴─────────────┴──────────────┘
      │             │              │
      ▼             ▼              │
   Table L1 ───► Table L2 ─────► PTE
                                   │
                                   ▼
                             Frame + offset
~~~

This two-level diagram is only an example. A system may have more indices, or use tree-shaped page tables with multiple levels and different page sizes.

### 4.3. Trade-offs of Multi-Level Page Tables

Advantages:

- Sub-tables only need to be allocated for address regions currently in use.
- Well suited for *sparse address spaces*.
- Scales to manage large address spaces.

Costs:

- Lookups may need to read multiple page table levels on a TLB miss.
- The page tables themselves consume RAM.
- Creating, deleting, and updating mappings requires synchronization across the CPU and other cores.

Modern processors use the TLB and related caching mechanisms to reduce repeated lookup costs.

## 5. TLB: Address Translation Cache

### 5.1. Why Is the TLB Needed?

If every CPU memory access had to traverse multiple page table levels, address translation would add substantial latency. The **Translation Lookaside Buffer (TLB)** is a small, high-speed cache storing recently used virtual-to-physical address translations.

When the CPU needs to translate an address:

1. Look up the TLB using the VPN and address-space identifier information.
2. On a **TLB hit**, retrieve the PFN and permissions from the cached entry.
3. On a **TLB miss**, hardware performs a page-table walk or equivalent mechanism to find the PTE.
4. If the PTE is valid, the translation can be placed into the TLB and the access proceeds.
5. If the PTE is invalid or permissions disallow the access, the CPU raises a page fault or corresponding access exception.

~~~text
CPU generates virtual address
          │
          ▼
       Check TLB
       /       \
    Hit         Miss
     │            │
     ▼            ▼
 Get PFN       Page-table walk
 & perms           │
     │          ┌───┴────┐
     │       Valid PTE   Invalid /
     │          │        perm violation
     │          ▼             │
     │        Update          ▼
     │         TLB        Page fault
     └──────────┬─────────────┘
                ▼
       Access memory if valid
~~~

**A TLB miss does not mean a page fault.** A TLB miss merely means the translation is not in the cache. If the page table has a valid mapping, the page-table walk can find it and the CPU continues without OS page fault handling.

### 5.2. What Does the TLB Store?

A TLB entry typically stores part or all of the information needed for address translation:

- VPN or virtual address tag.
- Corresponding PFN.
- Access permissions.
- Page attributes or page size.
- Address space identifier, if the architecture supports ASID/PCID or equivalent.

The TLB has finite capacity. When a new entry is needed, an old entry can be evicted according to hardware replacement policy. If a program repeatedly accesses a set of pages larger than the TLB's capacity, the miss rate can rise.

### 5.3. TLB Hit and TLB Miss

| Case | What happens | Meaning |
|---|---|---|
| TLB hit | Translation and permissions found immediately in the TLB | Usually the fastest path |
| TLB miss, valid PTE | Must walk page table, then may update TLB | Adds translation overhead, but not necessarily an error |
| TLB miss, page not present | Walking page table shows page fault handling is needed | OS may load or allocate the page |
| TLB hit, insufficient permissions | TLB holds permission info and detects a violation | May raise a protection error |

### 5.4. The TLB and Page Table Changes

When the operating system modifies a mapping, an old TLB entry may become stale. If the CPU keeps using the old entry, the process could access the wrong frame or use outdated permissions. Thus the system must **invalidate/flush the TLB** or use an equivalent synchronization mechanism.

On multicore machines, a page may be cached in the TLBs of multiple CPUs. When changing a shared mapping, the OS may need to send a **TLB shootdown** request so relevant cores discard stale translations.

Architectures may support ASID or PCID to tag TLB entries with a specific address space identifier, reducing the need to flush the entire TLB on every process switch. Mechanisms and scope depend on the CPU.

## 6. The Full Address Translation Process

### 6.1. From Instruction to RAM

When an instruction reads or writes data, the CPU generates a virtual address. The MMU and TLB collaborate to find the mapping; if valid, a physical address is produced to access caches or the memory subsystem.

~~~text
Load/store or instruction fetch
               │
               ▼
       CPU generates virtual address
               │
               ▼
       TLB lookup VPN + ASID
               │
        ┌──────┴──────┐
        │             │
       Hit           Miss
        │             │
        │        Page-table walk
        │             │
        │        PTE & permissions
        └──────┬──────┘
               ▼
       Check access permissions
               │
            Valid?
           /     \
         Yes      No
         │         │
         ▼         ▼
  Form physical  Page fault /
  address        protection fault
         │
         ▼
  Cache / physical memory
~~~

This diagram generalizes the access path. Some architectures integrate permission checks across translation steps; caches may be physically indexed or use other cache organizations. Microarchitectural details do not change the principle that an address must be translated and checked before a valid access occurs.

### 6.2. Page Offset Is Preserved

Because a virtual page and a physical frame have the same size in a normal page mapping, the offset within the page does not need to change. Only the VPN is replaced with the PFN.

Example:

~~~text
Virtual address:
  VPN    = 0x12345
  Offset = 0xABC

Page table:
  VPN 0x12345 -> PFN 0x00ABC

Physical address:
  PFN base = 0x00ABC000
  Offset   = 0x00000ABC
  PA       = 0x00ABCABC
~~~

If the mapping uses a huge page or another page size, the split between VPN and offset adjusts accordingly.

## 7. Page Fault: When a Page Is Not Ready or Access Is Invalid

### 7.1. What Is a Page Fault?

A **page fault** is an exception raised by the CPU when a memory access cannot be completed under the current mapping and permission state. The operating system receives the exception, inspects the address and access context, and decides whether it can recover or must report an error.

A page fault does not by default mean a program bug. It can be a normal part of:

- Demand paging: a valid page has not yet been loaded into RAM.
- First touch: first access to an on-demand allocated region.
- Copy-on-write: a process writes to a page shared read-only.
- Memory-mapped file: a file page needs to be read into RAM.
- Stack growth: the system supports expanding the stack when accessing the next valid region.

Conversely, accessing an invalid address or violating permissions can lead to an unrecoverable error for the process.

### 7.2. Page Fault Scenarios

| Scenario | Cause | Possible OS action |
|---|---|---|
| Valid page not yet in RAM | Demand paging or page reclaimed from RAM | Read page from file/swap or allocate zero page, update PTE |
| Write to copy-on-write page | Page is currently shared and marked read-only | Allocate private frame, copy content, update mapping, and resume |
| Access to valid expandable region | Stack or dynamic region permitted to grow per policy | Allocate new page if conditions are valid |
| Write to read-only page | Write permission violation | Report protection fault or handle via special mechanism |
| Access to unmapped address | No valid region contains the address | Report access error to the process |
| Kernel region access from user mode | Privilege level violation | Reject access and handle error |

Exception names, error codes, and ways to distinguish cases depend on architecture and operating system.

### 7.3. Page Fault Handling Procedure

A generalized flow:

1. The CPU detects that the access cannot complete and transfers control to the OS handler.
2. The handler retrieves the faulting address and information about read, write, or execute access.
3. The OS checks whether the address belongs to a valid region of the process.
4. If the page is simply not present, the system locates the data source or allocates a new page.
5. If needed, the system allocates a frame, loads data, and updates the PTE.
6. Relevant TLB entries are updated or invalidated.
7. If recoverable, the CPU re-executes the faulting instruction; otherwise, the process receives an error or is terminated.

~~~text
Page fault
    │
    ▼
OS identifies address & access type
    │
    ▼
Is address in a valid region?
    │                  │
   Yes                 No
    │                  │
    ▼                  ▼
Determine cause     Report access error
    │
    ├─ File/swap page: read into frame
    ├─ Zero page: allocate cleared frame
    ├─ Copy-on-write: create private copy
    └─ Stack growth: allocate page per policy
    │
    ▼
Update page table and TLB
    │
    ▼
Resume instruction if recovery succeeds
~~~

Not every page fault leads to a disk read. Some only require allocating a zero page or copying a frame already in RAM. Costs therefore vary enormously across fault types.

### 7.4. Minor Faults and Major Faults

Some operating systems classify page faults by whether storage I/O is required:

- **Minor page fault:** can be handled without reading data from a storage device, such as setting up a mapping or copy-on-write from a page already in RAM.
- **Major page fault:** requires I/O to retrieve data from a file or swap storage area.

Exact definitions and accounting vary by OS. The key point is that raw page fault count alone is insufficient to evaluate slowdown; you must know the fault type and service latency.

## 8. Demand Paging and Memory-Mapped Files

### 8.1. Demand Paging

**Demand paging** is the mechanism of loading a page into RAM when the program actually accesses it, rather than loading the entire region upfront. When an address region is set up but pages are not yet present, the first access may cause a page fault so the OS loads the page.

Benefits:

- Reduces startup time if a program uses only part of its code or data.
- Avoids loading pages that are never accessed.
- Allows multiple processes to share RAM more efficiently.
- Supports address spaces larger than the RAM dedicated at any one time.

Costs:

- First access can be slower due to fault handling.
- Poor page-access patterns can trigger many faults.
- If the system lacks RAM, reclaiming and reloading pages can increase I/O.

### 8.2. Memory-Mapped Files

With a **memory-mapped file**, a virtual address region is associated with the contents of a file. A program can access data via addresses like a memory region; the OS is responsible for mapping file pages into RAM as needed.

~~~text
Process virtual address region
┌──────────────────────────────┐
│ Data file mapping            │
│ Page 0  Page 1  Page 2 ...   │
└──────────────┬───────────────┘
               │
               ▼
       Page fault on access
               │
               ▼
        Read corresponding page
        from file into RAM
~~~

File mapping can support sharing data between processes or updating file contents depending on mapping mode. Write-back rules, storage synchronization, and consistency depend on the API and operating system.

Do not assume every write to a mapped file region is immediately persisted durably. Systems may use the page cache and write data to the device later; applications must use appropriate synchronization mechanisms when durability is required.

## 9. Copy-on-Write and Page Sharing

### 9.1. The Copy-on-Write Idea

**Copy-on-write (COW)** allows multiple processes or address regions to reference the same page as long as nobody writes modifications. The page is typically mapped read-only to detect write operations. When one party writes, the OS creates a private copy, updates that party's mapping, and allows writing on the copy.

~~~text
Initially:
Process A ──┐
            ├──► Frame X (same contents, read-only)
Process B ──┘

Process B writes:
Process A ─────► Frame X
Process B ─────► Frame Y (private copy, writable)
~~~

Thanks to COW, the system does not have to copy every page immediately when creating a new address space or sharing a data region. Only pages that are actually written need private copies.

### 9.2. COW Is Not a Data Synchronization Mechanism

COW creates a copy on write; it does not make processes automatically see each other's changes. Once a process has its own frame, its modifications diverge from the original.

If multiple processes need to update and observe the same state, use writable shared memory with proper synchronization, IPC, or a data management service. COW fits cases where you want initial sharing but separate copies upon modification.

### 9.3. Shared Library Pages

Read-only code pages of a shared library can be mapped to the same physical frame by multiple processes. Writable data of a library typically requires per-process state or COW depending on design. Thus, sharing a library can save RAM without implying every region of the library is shared.

## 10. Access Permissions and Page Protection

### 10.1. Permissions Checked During Translation

A page table entry can contain or reference permissions:

- **Read:** reading data.
- **Write:** writing data.
- **Execute:** fetching instructions from the page for execution.
- **User / Supervisor:** determines the privilege level allowed to access.

For example, a code region can be mapped read and execute but not write; a data region can be read and write but not execute. This mechanism supports the W^X principle and reduces the chance of arbitrary data being executed as code.

### 10.2. Permission Violation Is Not a TLB Miss

If the TLB lacks a translation, the CPU can walk the page table. If the PTE indicates the page is present yet permissions disallow the operation, the CPU raises a protection exception. Finding a mapping does not mean the access is permitted.

Examples:

| Operation | Page permissions | Result |
|---|---|---|
| Reading RODATA region | Read | Permitted |
| Writing RODATA region | Read-only | Permission violation |
| Executing DATA region with NX | No Execute | Permission violation |
| User mode reading kernel-only page | Supervisor-only | Privilege violation |
| Reading valid but non-present page | Not present | May page fault and be loaded |

### 10.3. Hardware Permissions and OS Policy

The CPU/MMU enforces permissions at the hardware level; the OS decides how to set those permissions based on memory region, file, process privileges, and security policy. Some fine-grained protections may be emulated or managed in software on systems without a full MMU.

A program running directly on a microcontroller might use an MPU to partition regions and set permissions, or lack paged protection like a multitasking computer. Therefore, do not apply desktop OS page-table models blindly to every bare-metal system.

## 11. Page Size and Trade-offs

### 11.1. Small Pages vs. Large Pages

Page size affects the number of page table entries, mapping granularity, RAM wasted at region ends, and the address span each TLB entry can cover.

| Criterion | Small pages | Large pages |
|---|---|---|
| Mapping granularity | Finer, easier to manage small regions | Coarser, maps large regions in large units |
| Number of PTEs | Usually more for the same capacity | Usually fewer |
| Page table memory size | Can be larger | Can be smaller |
| Waste at region end | Usually less | Can be more |
| TLB reach | Each entry covers fewer bytes | Each entry covers more bytes |
| Paged I/O | May read less data per fault | May read more data per fault |
| Internal fragmentation | Usually lower | Can be higher |

No single size is optimal for every workload. Operating systems may support multiple page sizes and use huge pages for certain regions.

### 11.2. Huge Pages

A **huge page** is a page larger than the base page size. It can reduce the number of PTEs and increase the address range covered per TLB entry, benefiting certain workloads that use large memory regions with sequential or broad access.

In exchange, huge pages can increase waste if a program uses only a small portion of a mapped region, reduce allocation flexibility, and require stricter alignment or physical memory allocation.

Using huge pages usually requires CPU, OS, and application configuration support. Do not assume all memory regions are mapped with large pages by default.

### 11.3. Internal Fragmentation

Because pages have fixed size, an allocated region typically occupies one or more whole pages. If a region needs only 5 KiB with a 4 KiB page size, the system may have to allocate 2 pages (8 KiB), leaving the last 3 KiB unused by that region. This waste inside the allocation unit is **internal fragmentation**.

Paging removes the need to allocate arbitrary-sized contiguous physical regions, yet does not eliminate all memory waste.

## 12. Process Switching, ASID, and Mapping Synchronization

### 12.1. Each Process Can Have Its Own Page Table

In a multitasking operating system, each process usually has page table structures describing its address space. When switching the CPU from one process to another, the system must ensure subsequent accesses are translated according to the right address space.

One implementation switches the root page-table pointer on a context switch. If the TLB does not distinguish address spaces, the system may have to invalidate many stale entries. Architectures supporting **Address Space Identifier (ASID)** or **Process-Context Identifier (PCID)** can tag TLB entries with an address-space ID to retain multiple translations while keeping them separate.

### 12.2. Why Do Mapping Updates Need Synchronization?

When a page is unmapped, moved to another frame, or has permissions changed, stale translations in the TLB must no longer be used. On multicore systems, one core may still be using a cached translation while another core has updated the page table.

The OS and architecture require a synchronization sequence, which may include:

- Updating the PTE according to memory ordering rules.
- Invalidating the relevant TLB entry on the current core.
- Sending invalidation requests to other cores when required.
- Waiting for cores to acknowledge before reusing the frame or tightening sensitive permissions.

Without proper synchronization, the system might use stale translations, access a frame reassigned to another purpose, or continue using revoked permissions.

## 13. Distinguishing Closely Related Concepts

| Concept | Meaning | Do not confuse with |
|---|---|---|
| Virtual page | Unit dividing virtual address space | Page frame in RAM |
| Page frame | Unit holding a page in physical RAM | Virtual address region |
| Page table | Structure describing mappings and permissions | TLB |
| PTE | An entry describing state/mapping of a page | The entire page table |
| TLB | Cache of recent address translations | Complete mapping source of the process |
| TLB miss | Translation absent from TLB | Page fault |
| Page fault | Exception when access cannot complete under current mapping/permissions | Always a program bug |
| Demand paging | Loading pages when accessed | Loading the entire executable file |
| Copy-on-write | Share initially, copy on write | Synchronization for processes updating shared data |
| Memory-mapped file | Mapping file contents into address space | Copying the entire file into the heap |
| Huge page | Page larger than the base page size | Multiple logically adjacent small pages |

## 14. End-to-End Example: Reading a Virtual Address

Suppose a process accesses virtual address `0x12345ABC`, the page size is 4 KiB, and the page table maps VPN `0x12345` to PFN `0x00ABC`.

### 14.1. TLB Hit Case

1. CPU splits VPN `0x12345` and offset `0xABC`.
2. TLB finds the entry matching the current address space.
3. TLB returns PFN `0x00ABC` and access permissions.
4. CPU combines frame base `0x00ABC000` with offset `0xABC`.
5. Physical address `0x00ABCABC` is used to access cache/memory.

### 14.2. TLB Miss with Valid PTE Case

1. CPU does not find the translation in the TLB.
2. MMU performs a page-table walk through the page table levels.
3. The final PTE shows the page is present, mapped to PFN `0x00ABC`, with appropriate permissions.
4. The translation is inserted into the TLB per hardware policy.
5. The access proceeds with the corresponding physical address.

No storage read is needed in this case; only page-table walk overhead applies.

### 14.3. Non-Present Page Case

1. A TLB miss leads to a page-table walk.
2. The PTE indicates the page is not present, while OS metadata shows the address belongs to a valid file-backed region.
3. The CPU raises a page fault.
4. The OS finds the page's content location in the file, allocates a frame, and reads the data into RAM.
5. The PTE is updated; the TLB entry is refreshed or re-looked up.
6. The faulting instruction is re-executed and proceeds.

### 14.4. Permission Violation Case

If the PTE indicates the page is read-only while the current instruction is a write, the OS must distinguish whether this is a COW page needing a copy or an unauthorized access. If there is no valid reason to handle it, the process receives a protection error.

This example shows that **the exact same virtual address** can take different paths depending on PTE state, permissions, TLB, and region management metadata.

## 15. Diagnosing Page-Related Issues

| Symptom | Possible cause | What to inspect |
|---|---|---|
| High page faults | Large working set, scattered access, insufficient RAM, or demand paging | Distinguish minor/major faults, inspect access patterns and memory pressure |
| Frequent TLB misses | Working set exceeds TLB reach or scattered access | Check locality, page size, and access characteristics |
| Memory access error | Unmapped address or permission violation | Identify fault address, read/write/execute operation, and PTE |
| Write to read-only region | Page permissions disallow or COW needs handling | Inspect mapped region and copy-on-write mechanism |
| Unexpected data changes across processes | Shared mapping, synchronization, or ownership mismatch | Inspect shared memory, COW, and access synchronization |
| RAM rises despite small file size | BSS, heap, stack, mapped pages, or page tables consume runtime memory | Inspect resident set, mapped regions, and page tables |
| Slowdown after context switch | TLB evicted/invalidated or working set changed | Observe TLB behavior and page-walk costs |
| Error appearing after unmapping | Stale TLB not synchronized or reference still used | Inspect TLB invalidation/shootdown and region lifetime |

Do not draw conclusions solely from fault or miss counts. A TLB miss can be handled entirely in hardware; a page fault may only need a zero page; other faults must read storage and incur high latency. Observe event types, handling latency, and access patterns.

## 16. Self-Check Questions

**Question 1.** How do a page and a page frame differ?

**Answer:** A page is the unit dividing the virtual address space; a page frame is an equal-sized unit in physical RAM that can hold a page's contents.

**Question 2.** With a 4 KiB page size, how many offset bits are needed?

**Answer:** 4 KiB = 4096 bytes = 2^12, so the offset needs 12 bits.

**Question 3.** During address translation, which part is preserved?

**Answer:** The page offset is preserved; the virtual page number is replaced with the corresponding physical frame number.

**Question 4.** Does a TLB miss always cause a page fault?

**Answer:** No. If the page table has a valid mapping, the page-table walk finds the PTE and the CPU can continue after updating the TLB.

**Question 5.** Why is a page fault sometimes normal operation?

**Answer:** The page may be valid yet not loaded into RAM, need zero-fill allocation, or need a COW copy. The OS handles it and lets the instruction continue.

**Question 6.** What cost do multi-level page tables help reduce?

**Answer:** They avoid allocating a full flat table for the entire address space when only a small part is used. In exchange, a page-table walk may need to read multiple levels.

**Question 7.** Does copy-on-write make two processes automatically see each other's changes?

**Answer:** No. When one party writes, the system creates a private copy; that party's changes diverge from the original.

**Question 8.** Why does modifying a PTE require handling the TLB?

**Answer:** The TLB may retain stale translations or permissions. The system must invalidate or update relevant entries so the CPU does not keep using outdated mappings.

**Question 9.** Are huge pages always better than small pages?

**Answer:** No. Huge pages can reduce PTE count and increase TLB reach, yet can cause internal waste and reduce allocation flexibility.

## 17. Summary of Mental Model

Paging divides virtual address space into **pages** and physical RAM into **page frames**. The **page table** describes which page maps to which frame along with access permissions; the MMU uses this structure to translate addresses. The **TLB** caches recent translations to reduce page-table lookup cost.

When an address is accessed, the CPU splits VPN and offset, looks up the translation in the TLB or page table, checks permissions, and forms the physical address. If a valid page is not yet present, a **page fault** lets the OS load or allocate the page and resume the instruction. If the address or permissions are invalid, the access is rejected.

Remember that **a TLB miss does not mean a page fault**, **a page fault is not always a program error**, and **a virtual address is not a fixed RAM location**. Understanding these boundaries helps explain how runtimes and operating systems organize memory, protect processes, and serve data accesses in programs in general.
